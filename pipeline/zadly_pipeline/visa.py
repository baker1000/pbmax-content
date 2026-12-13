"""Visa requirements per passport from English Wikipedia (CC BY-SA 4.0).

    python -m zadly_pipeline.visa --passport SY --out ../generated
    python -m zadly_pipeline.visa --all --out ../generated

Source: the "Visa requirements for <nationality> citizens" articles, found
through Wikidata (instance of Q28739943, P2360 = the country), read via the
MediaWiki Action API (`action=parse`). From the first table we keep, per
destination: the requirement as written, a status mapped from it, the
allowed stay as written (and in days only when the source gives days), and
the notes (English). Rows whose requirement we cannot map keep status
"unknown"; nothing is guessed.

One pack per passport: visa-<cc>/ with visa.json (for "Can I enter?") and
visa.txt (readable and searchable offline).
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
from html.parser import HTMLParser

from . import i18n
from .http import Client

WIKIDATA = "https://query.wikidata.org/sparql"
API = "https://en.wikipedia.org/w/api.php"

ARTICLES_QUERY = """
SELECT ?iso ?title WHERE {
  ?a wdt:P31 wd:Q28739943; wdt:P2360 ?c. ?c wdt:P297 ?iso.
  ?s schema:about ?a; schema:isPartOf <https://en.wikipedia.org/>; schema:name ?title.
}"""

STATUSES = ["visaFree", "visaOnArrival", "eta", "eVisa", "visaRequired", "noAdmission", "unknown"]


def map_status(text: str) -> str:
    """Status from the requirement cell, by the wording Wikipedia uses."""
    t = re.sub(r"\s+", " ", text.lower())
    if any(w in t for w in ("admission refused", "entry refused", "travel banned", "entry ban", "not allowed")):
        return "noAdmission"
    if "not required" in t or "freedom of movement" in t or t.startswith("visa free"):
        return "visaFree"
    if "on arrival" in t:
        return "visaOnArrival"
    if re.search(r"\b(eta|esta|etias|k-eta|nzeta|evisitor)\b", t) or "travel authori" in t:
        return "eta"
    if re.search(r"\be-?visa\b", t) or "electronic visa" in t or "online visa" in t:
        return "eVisa"
    if "visa required" in t or t == "required":
        return "visaRequired"
    return "unknown"


def stay_days(text: str) -> int | None:
    """Days of stay, only when the source states days ("90 days")."""
    m = re.fullmatch(r"\s*(\d{1,3})\s*days?\s*", text, re.I)
    return int(m.group(1)) if m else None


class _TableParser(HTMLParser):
    """Rows of the first wikitable whose header mentions "Visa requirement":
    [(country link title, [cell texts])]."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[tuple[str | None, list[str]]] = []
        self._depth = 0  # table nesting while inside the target table
        self._done = False
        self._in_target = False
        self._candidate: list[str] = []  # header texts of the current table
        self._row: list[str] | None = None
        self._cell: list[str] | None = None
        self._link: str | None = None
        self._skip = 0
        self._li = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self._done:
            return
        if tag == "table":
            if self._in_target:
                self._depth += 1
            elif "wikitable" in (a.get("class") or ""):
                self._in_target, self._depth, self._candidate = True, 1, []
            return
        if not self._in_target or self._depth != 1:
            return
        if tag in ("sup", "style") or "reference" in (a.get("class") or ""):
            self._skip += 1
            return
        if tag == "tr":
            self._row, self._link = [], None
        elif tag in ("td", "th") and self._row is not None:
            self._cell = []
        elif tag == "a" and self._cell is not None and self._row is not None and not self._row and self._link is None:
            self._link = a.get("title")
        elif tag == "li" and self._cell is not None:
            self._cell.append("\n- ")
        elif tag == "br" and self._cell is not None:
            self._cell.append(" ")

    def handle_endtag(self, tag):
        if self._done or not self._in_target:
            return
        if tag == "table":
            self._depth -= 1
            if self._depth == 0:
                self._in_target = False
                if self.rows:
                    self._done = True
            return
        if self._depth != 1:
            return
        if tag in ("sup", "style") and self._skip:
            self._skip -= 1
            return
        if tag in ("td", "th") and self._cell is not None and self._row is not None:
            text = re.sub(r"[ \t\xa0]+", " ", "".join(self._cell))
            text = "\n".join(line.strip() for line in text.split("\n")).strip()
            self._row.append(text)
            self._cell = None
        elif tag == "tr" and self._row is not None:
            row = self._row
            self._row = None
            if row and all(not c for c in row[1:]) and not self._link:
                return
            if self._link is None and any("visa requirement" in c.lower() for c in row):
                self._candidate = row  # header row
                return
            if self._candidate and len(row) >= 3:
                self.rows.append((self._link, row))

    def handle_data(self, data):
        if self._cell is not None and not self._skip and self._depth == 1:
            self._cell.append(data)


def parse_table(article_html: str) -> list[tuple[str | None, list[str]]]:
    p = _TableParser()
    p.feed(article_html)
    p.close()
    return p.rows


def clean_notes(text: str) -> str:
    """List items become "• " lines; blank and dash-only lines go."""
    lines = []
    for line in text.replace("\n- ", "\n• ").split("\n"):
        line = line.strip()
        if line.startswith("- "):
            line = "• " + line[2:]
        if line and line not in ("-", "•"):
            lines.append(line)
    return "\n".join(lines)


def rows_to_rules(rows, title_to_iso: dict[str, str], passport: str) -> list[dict]:
    out: dict[str, dict] = {}
    for link, cells in rows:
        iso = title_to_iso.get(link or "")
        if not iso or iso == passport or iso in out:
            continue
        req = cells[1] if len(cells) > 1 else ""
        stay = cells[2] if len(cells) > 2 else ""
        notes = cells[3].strip() if len(cells) > 3 else ""
        rule = {"to": iso, "status": map_status(req), "requirement": req.replace("\n", " ").strip()}
        if stay:
            rule["stay"] = stay.replace("\n", " ").strip()
        d = stay_days(stay)
        if d:
            rule["days"] = d
        notes = clean_notes(notes)
        if notes:
            rule["notes"] = notes
        out[iso] = rule
    return [out[k] for k in sorted(out)]


def article_titles(client: Client) -> dict[str, str]:
    """ISO → article title (the "… citizens" one when there are several)."""
    rows = client.get_json(WIKIDATA, {"query": ARTICLES_QUERY, "format": "json"})["results"]["bindings"]
    by: dict[str, list[str]] = {}
    for b in rows:
        by.setdefault(b["iso"]["value"], []).append(b["title"]["value"])
    return {iso: sorted(ts, key=lambda t: (not t.endswith(" citizens"), "non-citizens" in t, t))[0]
            for iso, ts in by.items()}


def resolve_titles(client: Client, titles: list[str], qid_to_iso: dict[str, str],
                   cache: dict[str, str | None] | None = None) -> dict[str, str]:
    """Wikipedia link titles → ISO, through each page's Wikidata item.
    [cache] (title → ISO or None) is shared between passports."""
    cache = {} if cache is None else cache
    uniq = sorted(set(t for t in titles if t and t not in cache))
    out: dict[str, str] = {}
    for i in range(0, len(uniq), 50):
        r = client.get_json(API, {"action": "query", "titles": "|".join(uniq[i:i + 50]), "prop": "pageprops",
                                  "ppprop": "wikibase_item", "redirects": 1, "format": "json",
                                  "formatversion": 2, "maxlag": 5})
        q = r["query"]
        alias = {}
        for n in q.get("normalized", []) + q.get("redirects", []):
            alias.setdefault(n["to"], []).append(n["from"])
        for pg in q.get("pages", []):
            iso = qid_to_iso.get(pg.get("pageprops", {}).get("wikibase_item", ""))
            if not iso:
                continue
            names = [pg["title"]]
            k = 0
            while k < len(names):  # follow normalized → redirect chains back
                names += alias.get(names[k], [])
                k += 1
            for n in names:
                out[n] = iso
        for t in uniq[i:i + 50]:
            cache[t] = out.get(t)
    cache.update(out)
    return {t: cache[t] for t in titles if t and cache.get(t)}


def write_pack(out_root: pathlib.Path, passport: str, title: str, revid: int, timestamp: str,
               rules: list[dict], names: dict[str, dict], version: str) -> pathlib.Path:
    cc = passport.lower()
    d = out_root / f"visa-{cc}"
    d.mkdir(parents=True, exist_ok=True)
    for old in d.iterdir():
        old.unlink()
    url = f"https://en.wikipedia.org/w/index.php?oldid={revid}"
    date = timestamp[:10]
    (d / "visa.json").write_text(json.dumps({
        "schema": 1, "passport": passport, "source": "Wikipedia", "article": title, "url": url,
        "license": "CC BY-SA 4.0", "date": date, "rules": rules,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    lines = [f"{title}\n"]
    for r in rules:
        name = names.get(r["to"], {}).get("en", r["to"])
        line = f"{name}: {r['requirement']}" + (f" ({r['stay']})" if r.get("stay") else "")
        lines.append(line)
    lines.append(f"\nSource: Wikipedia, “{title}”, last edited {date}. Licence: CC BY-SA 4.0. {url}")
    (d / "visa.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    pname = names.get(passport, {})
    title_tpl = {"ar": "قواعد الفيزا لجواز {}", "de": "Visaregeln für Pass: {}", "en": "Visa rules for {} passports",
                 "fr": "Règles de visa, passeport : {}", "tr": "Vize kuralları, pasaport: {}"}
    desc = {"ar": "نوع الفيزا ومدة الإقامة لكل بلد، من ويكيبيديا (بالإنجليزي).",
            "de": "Visumart und Aufenthaltsdauer je Land, aus Wikipedia (Englisch).",
            "en": "Visa type and allowed stay for every country, from Wikipedia (English).",
            "fr": "Type de visa et durée de séjour par pays, d’après Wikipédia (en anglais).",
            "tr": "Ülke bazında vize türü ve kalış süresi, Wikipedia’dan (İngilizce)."}
    items = [{"id": "visa", "type": "text",
              "title": {l: title_tpl[l].format(pname.get(l) or pname.get("en", passport)) for l in i18n.LANGS},
              "file": "visa.txt"}]
    (d / "index.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    (d / "pack-meta.json").write_text(json.dumps({
        "id": f"visa-{cc}", "version": version, "category": "visa", "passport": passport,
        "title": items[0]["title"], "description": desc,
        "license": "CC BY-SA 4.0 (Wikipedia)", "attribution": "Wikipedia contributors",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def build_passport(client: Client, passport: str, title: str, countries: dict, out_root: pathlib.Path,
                   version: str, cache: dict | None = None) -> tuple[pathlib.Path, list[dict]]:
    p = client.get_json(API, {"action": "parse", "page": title, "prop": "text|revid", "redirects": 1,
                              "disableeditsection": 1, "disablelimitreport": 1, "format": "json",
                              "formatversion": 2, "maxlag": 5})["parse"]
    rev = client.get_json(API, {"action": "query", "prop": "revisions", "revids": p["revid"],
                                "rvprop": "timestamp", "format": "json", "formatversion": 2})
    ts = rev["query"]["pages"][0]["revisions"][0]["timestamp"]
    rows = parse_table(p["text"])
    qid_to_iso = {c["wikidata"]: iso for iso, c in countries.items()}
    t2i = resolve_titles(client, [link for link, _ in rows if link], qid_to_iso, cache)
    rules = rows_to_rules(rows, t2i, passport)
    names = {iso: c["names"] for iso, c in countries.items()}
    return write_pack(out_root, passport, p["title"], int(p["revid"]), ts, rules, names, version), rules


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--passport", help="ISO code(s), comma-separated")
    g.add_argument("--all", action="store_true")
    ap.add_argument("--out", required=True)
    ap.add_argument("--countries", default=str(pathlib.Path(__file__).resolve().parents[2]
                                               / "mobile/assets/data/countries.json"))
    ap.add_argument("--version", default=datetime.date.today().strftime("%Y.%m.%d"))
    a = ap.parse_args(argv)
    countries = {c["iso2"]: c for c in json.loads(pathlib.Path(a.countries).read_text(encoding="utf-8"))["countries"]}
    client = Client()
    titles = article_titles(client)
    cache: dict[str, str | None] = {}
    wanted = sorted(titles) if a.all else [x.strip().upper() for x in a.passport.split(",")]
    for iso in wanted:
        if iso not in titles:
            print(f"{iso}: no Wikipedia article")
            continue
        try:
            d, rules = build_passport(client, iso, titles[iso], countries, pathlib.Path(a.out), a.version, cache)
        except Exception as e:  # one bad article must not stop the others
            print(f"{iso}: FAILED {e}")
            continue
        unknown = sum(1 for r in rules if r["status"] == "unknown")
        print(f"{d.name}: {len(rules)} destinations, {unknown} unmapped", flush=True)


if __name__ == "__main__":
    main()
