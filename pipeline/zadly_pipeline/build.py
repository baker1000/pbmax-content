"""Assembles one content pack per country and language.

    python -m zadly_pipeline.build --country TR --out ../content/generated \
        [--osm turkey-latest.osm.pbf] [--clip] [--langs ar,de,en,fr,tr] [--no-mt]

A pack folder holds pack-meta.json, index.json and text files the app
already understands (type "text"), plus places.geojson for the offline map
(M6) and guide.json, a machine-readable list of every section's source.
tools/make_packs.py then zips the folders and writes the manifest.

Every text ends with its source, licence and last-edit date. A section a
language edition lacks is taken from English and marked machine-translated;
without a translator (--no-mt) it is left out instead.
"""
from __future__ import annotations

import argparse
import dataclasses
import datetime
import hashlib
import json
import pathlib

from . import i18n, osm, phrasebook, translate, wikidata, wikivoyage
from .http import Client

PIPELINE_VERSION = 1


@dataclasses.dataclass
class Sources:
    facts: wikidata.CountryFacts
    articles: dict[str, wikivoyage.Article]  # by edition language
    places: list[osm.Place] | None = None
    osm_date: str = ""
    osm_source: str = ""
    phrasebooks: list = dataclasses.field(default_factory=list)


class CachedTranslator:
    """Wraps a translator with a JSON cache keyed by model and sentence, so
    weekly rebuilds only translate text that changed."""

    def __init__(self, inner: translate.Translator, path: pathlib.Path | None) -> None:
        self.inner, self.path = inner, path
        self.cache: dict[str, str] = {}
        if path and path.is_file():
            self.cache = json.loads(path.read_text(encoding="utf-8"))

    @staticmethod
    def key(target: str, s: str) -> str:
        return hashlib.sha1(f"{translate.MODELS[target][0]}\n{s}".encode()).hexdigest()

    def translate_lines(self, lines: list[str], target: str) -> list[str]:
        todo = sorted({s for s in lines if self.key(target, s) not in self.cache})
        if todo:
            for s, t in zip(todo, self.inner.translate_lines(todo, target)):
                self.cache[self.key(target, s)] = t
        return [self.cache[self.key(target, s)] for s in lines]

    def save(self) -> None:
        if self.path:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")


def _date(iso: str) -> str:
    return iso[:10]


def _sep(lang: str) -> str:
    return "، " if lang == "ar" else ", "


def _join(labels: list[dict], lang: str) -> str:
    return _sep(lang).join(x.get(lang) or x.get("en") or next(iter(x.values()), "") for x in labels if x)


def facts_text(f: wikidata.CountryFacts, lang: str) -> str:
    L = i18n.FACT_LABELS
    missing = i18n.MISSING[lang]
    rows: list[tuple[str, str]] = []

    def add(key: str, value: str) -> None:
        rows.append((L[key][lang], value or missing))

    add("capital", _join(f.capital, lang))
    add("currency", _sep(lang).join(
        f"{lab.get(lang) or lab.get('en', '')} ({code})" if code else (lab.get(lang) or lab.get("en", ""))
        for code, lab in f.currency))
    em = []
    for e in f.emergency:
        uses = _join(e.uses, lang)
        em.append(f"{e.number} ({uses})" if uses else e.number)
    add("emergency", "; ".join(em))
    add("plugs", _join(f.plugs, lang))
    add("voltage", _sep(lang).join(f"{v} V" for v in f.voltage))
    if f.frequency:
        add("frequency", _sep(lang).join(f"{v} Hz" for v in f.frequency))
    add("time", _sep(lang).join(f.utc_offsets or f.iana_zones))
    add("driving", _join(f.driving_side, lang))
    add("languages", _join(f.languages, lang))
    add("calling", _sep(lang).join(f.calling_codes))
    body = "\n".join(f"{k}: {v}" for k, v in rows)
    return (f"{body}\n\n{i18n.facts_disclaimer(lang)}\n\n"
            f"{i18n.wikidata_source(lang, f.qid, f.modified, f.url)}\n")


def places_text(places: list[osm.Place], kind: str, lang: str, date: str) -> str:
    lines = []
    for p in sorted(places, key=lambda p: (p.tags.get(f"name:{lang}") or p.tags.get("name") or "~", p.osm)):
        if p.kind != kind:
            continue
        name = p.tags.get(f"name:{lang}") or p.tags.get("name") or "—"
        extra = " · ".join(x for x in (p.tags.get("opening_hours"), p.tags.get("phone")) if x)
        lines.append(f"- {name} — {p.lat:.5f}, {p.lon:.5f}" + (f" · {extra}" if extra else ""))
    return "\n".join(lines) + f"\n\n{i18n.osm_source(lang, date)}\n"


def build_pack(src: Sources, lang: str, out_root: pathlib.Path, version: str,
               translator: translate.Translator | None) -> pathlib.Path | None:
    f = src.facts
    iso = f.iso2.lower()
    pack_id = f"guide-{iso}-{lang}"
    d = out_root / pack_id
    if d.exists():
        for old in d.iterdir():
            old.unlink()
    d.mkdir(parents=True, exist_ok=True)

    items: list[dict] = []
    guide: list[dict] = []

    def write(item_id: str, title: str, text: str) -> None:
        (d / f"{item_id}.txt").write_text(text, encoding="utf-8")
        items.append({"id": item_id, "type": "text", "title": {lang: title}, "file": f"{item_id}.txt"})

    write("facts", i18n.SECTION_TITLES["facts"][lang], facts_text(f, lang))
    guide.append({"id": "facts", "source": "wikidata", "url": f.url, "license": "CC0-1.0",
                  "updated": f.modified, "machineTranslated": False})

    native = src.articles.get(lang)
    english = src.articles.get("en")
    for key in wikivoyage.SECTION_KEYS:
        art, sec, mt = None, None, False
        if native and key in native.sections:
            art, sec = native, native.sections[key]
        elif english and key in english.sections and lang != "en" and translator:
            art, sec, mt = english, english.sections[key], True
        if not sec:
            continue
        text = translate.translate_markdown(sec.text, lang, translator) if mt else sec.text
        footer = i18n.wikivoyage_source(lang, art.lang, art.title, _date(art.timestamp), art.permalink)
        if mt:
            footer = i18n.machine_translated(lang, translate.model_credit(lang)) + "\n" + footer
        write(key, i18n.SECTION_TITLES[key][lang], f"{text}\n\n{footer}\n")
        guide.append({"id": key, "source": "wikivoyage", "edition": art.lang, "article": art.title,
                      "url": art.permalink, "license": "CC-BY-SA-4.0", "updated": _date(art.timestamp),
                      "machineTranslated": mt,
                      **({"translationModel": translate.MODELS[lang][0]} if mt else {})})

    if len(items) == 1 and not src.places:
        # Facts only: still useful, but say so in the log.
        print(f"{pack_id}: no Wikivoyage sections available")

    if src.places:
        (d / "places.geojson").write_text(
            osm.to_geojson(src.places, source=src.osm_source, date=src.osm_date), encoding="utf-8")
        counts = osm.counts(src.places)
        for kind in ("hospital", "pharmacy", "free_wifi"):
            if counts[kind]:
                write(f"places-{kind}", i18n.PLACE_KINDS[kind][lang],
                      places_text(src.places, kind, lang, src.osm_date))
        guide.append({"id": "places", "source": "openstreetmap", "url": "https://www.openstreetmap.org/copyright",
                      "license": "ODbL-1.0", "updated": src.osm_date, "via": src.osm_source,
                      "counts": counts, "machineTranslated": False})

    # Emergency numbers for the dial buttons, with what each is for; same in
    # every UI language. Only what Wikidata has; nothing is filled in.
    (d / "emergency.json").write_text(json.dumps({
        "schema": 1, "country": f.iso2, "source": "Wikidata", "url": f.url,
        "license": "CC0-1.0", "date": f.modified,
        "numbers": [{"number": e.number, "uses": [{l: u[l] for l in i18n.LANGS if u.get(l)} for u in e.uses]}
                    for e in f.emergency],
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    if src.phrasebooks:
        # Phrases of the destination's languages, word for word (address card,
        # emergency screen). Same in every UI language.
        books = [pb.to_json() for pb in src.phrasebooks]
        (d / "phrases.json").write_text(json.dumps({"schema": 1, "phrasebooks": books},
                                                   ensure_ascii=False, indent=1), encoding="utf-8")
        for b in books:
            guide.append({"id": "phrases", "source": "wikivoyage", "edition": "en", "article": b["article"],
                          "url": b["url"], "license": "CC-BY-SA-4.0", "updated": b["date"],
                          "machineTranslated": False})

    (d / "index.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "guide.json").write_text(json.dumps({
        "schema": 1, "country": f.iso2, "language": lang, "wikidata": f.qid,
        "names": f.names, "built": version, "pipeline": PIPELINE_VERSION, "sections": guide,
    }, ensure_ascii=False, indent=1), encoding="utf-8")

    licences = ["CC BY-SA 4.0 (Wikivoyage)", "CC0 (Wikidata)"]
    attribution = ["Wikivoyage contributors", "Wikidata"]
    if src.places:
        licences.append("ODbL 1.0 (OpenStreetMap)")
        attribution.append("© OpenStreetMap contributors")
    if any(g.get("machineTranslated") for g in guide):
        licences.append(f"{translate.MODELS[lang][2]} (OPUS-MT model)")
        attribution.append("OPUS-MT, Helsinki-NLP")
    name = {l: f.names.get(l) or f.names.get("en", f.iso2) for l in i18n.LANGS}
    lang_name = i18n.LANG_NAMES[lang]
    meta = {
        "id": pack_id,
        "version": version,
        "category": "guide",
        "country": f.iso2,
        "language": lang,
        "title": {l: f"{i18n.GUIDE_WORD[l]}{' :' if l == 'fr' else ':'} {name[l]} ({lang_name[l]})"
                  for l in i18n.LANGS},
        "description": {l: _sep(l).join(
            [i18n.SECTION_TITLES[g["id"]][l] for g in guide if g["id"] in i18n.SECTION_TITLES]
            + ([i18n.PLACES_WORD[l]] if src.places else [])) for l in i18n.LANGS},
        "license": " + ".join(licences),
        "attribution": "; ".join(attribution),
    }
    (d / "pack-meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def load_sources(client: Client, iso2: str, osm_path: str | None, clip: bool) -> Sources:
    facts = wikidata.fetch_facts(client, iso2)
    articles = {}
    for lang, title in sorted(facts.wikivoyage.items()):
        if lang in wikivoyage.HEADINGS:
            art = wikivoyage.fetch_article(client, lang, title)
            if art:
                articles[lang] = art
    src = Sources(facts, articles)
    for labels in facts.languages:
        name = labels.get("en")
        if name:
            pb = phrasebook.fetch_phrasebook(client, name, "")
            if pb:
                src.phrasebooks.append(pb)
    if osm_path:
        boundary = osm.country_boundary(osm_path, iso2) if clip else None
        src.places = osm.extract_places(osm_path, boundary)
        src.osm_source = pathlib.Path(osm_path).name
        src.osm_date = osm.data_date(osm_path) or datetime.date.fromtimestamp(
            pathlib.Path(osm_path).stat().st_mtime).isoformat()
    return src


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--country", required=True, help="ISO 3166-1 alpha-2, e.g. TR")
    ap.add_argument("--out", required=True)
    ap.add_argument("--langs", default=",".join(i18n.LANGS))
    ap.add_argument("--osm", help="Geofabrik .osm.pbf extract")
    ap.add_argument("--osm-date", help="data date of the extract (default: file time)")
    ap.add_argument("--clip", action="store_true", help="clip to the country (shared extracts)")
    ap.add_argument("--no-mt", action="store_true", help="skip machine translation")
    ap.add_argument("--mt-cache", help="JSON file caching translations between runs")
    ap.add_argument("--version", default=datetime.date.today().strftime("%Y.%m.%d"))
    a = ap.parse_args(argv)

    iso2 = a.country.upper()
    client = Client()
    src = load_sources(client, iso2, a.osm, a.clip)
    if a.osm_date:
        src.osm_date = a.osm_date
    translator = None if a.no_mt else CachedTranslator(translate.OpusMt(), pathlib.Path(a.mt_cache) if a.mt_cache else None)
    out = pathlib.Path(a.out)
    try:
        for lang in a.langs.split(","):
            d = build_pack(src, lang, out, a.version, translator)
            n = len(json.loads((d / "index.json").read_text(encoding="utf-8"))["items"])
            print(f"{d.name}: {n} items")
    finally:
        if translator:
            translator.save()


if __name__ == "__main__":
    main()
