import json
import pathlib

from zadly_pipeline import build, osm, wikidata
from zadly_pipeline.wikivoyage import Article, Section

FIX = pathlib.Path(__file__).parent / "fixtures"


class Upper:
    def __init__(self):
        self.seen = []

    def translate_lines(self, lines, target):
        self.seen.extend(lines)
        return [f"[{target}] {s}" for s in lines]


def egypt():
    d = json.loads((FIX / "wikidata_EG.json").read_text(encoding="utf-8"))
    return wikidata.parse_facts("EG", d["facts"]["results"]["bindings"],
                                wikidata.parse_labels(d["labels"]["results"]["bindings"]))


def sources(places=None):
    en = Article("en", "Egypt", 111, "2026-11-30T10:00:00Z", {
        "stay_safe": Section("stay_safe", "Stay safe", "Beware of fake guides. Agree prices first.\n## Scams\n- Papyrus shops."),
        "eat": Section("eat", "Eat", "Try koshari."),
    })
    de = Article("de", "Ägypten", 222, "2026-10-01T08:00:00Z", {
        "eat": Section("eat", "Küche", "Probiere Koshari."),
    })
    return build.Sources(egypt(), {"en": en, "de": de}, places, "2026-12-11", "egypt-latest.osm.pbf")


def read(d, name):
    return (d / name).read_text(encoding="utf-8")


def test_arabic_pack_is_machine_translated_with_sources(tmp_path):
    tr = Upper()
    d = build.build_pack(sources(), "ar", tmp_path, "2026.12.12", tr)
    assert d.name == "guide-eg-ar"
    meta = json.loads(read(d, "pack-meta.json"))
    assert meta["id"] == "guide-eg-ar" and meta["version"] == "2026.12.12"
    assert meta["category"] == "guide" and meta["country"] == "EG"
    assert meta["title"]["ar"] == "دليل: مصر (العربية)"
    assert meta["title"]["fr"] == "Guide : Égypte (arabe)"
    assert meta["description"]["ar"] == "معلومات أساسية، الطعام، الأمان والاحتيال"
    assert "CC BY-SA 4.0" in meta["license"] and "OPUS-MT" in meta["attribution"]
    ids = [i["id"] for i in json.loads(read(d, "index.json"))["items"]]
    assert ids == ["facts", "eat", "stay_safe"]  # SECTION_KEYS order

    safe = read(d, "stay_safe.txt")
    assert "[ar] Beware of fake guides." in safe and "## [ar] Scams" in safe
    assert "ترجمة آلية" in safe
    assert "https://en.wikivoyage.org/w/index.php?oldid=111" in safe
    assert "2026-11-30" in safe and "CC BY-SA 4.0" in safe

    facts = read(d, "facts.txt")
    assert "أرقام الطوارئ: 122 (" in facts and "; 123 (" in facts
    assert "المقابس الكهربائية: Schuko، " in facts  # Arabic comma
    assert "جنيه مصري (EGP)" in facts
    assert "220 V" in facts and "UTC+02:00" in facts
    assert "ويكي بيانات (Q79)" in facts

    guide = json.loads(read(d, "guide.json"))
    eat = next(s for s in guide["sections"] if s["id"] == "eat")
    assert eat["machineTranslated"] is True and eat["translationModel"].startswith("Helsinki-NLP/")


def test_native_edition_wins_and_no_mt_drops_missing(tmp_path):
    d = build.build_pack(sources(), "de", tmp_path, "v", None)
    ids = [i["id"] for i in json.loads(read(d, "index.json"))["items"]]
    assert ids == ["facts", "eat"]  # stay_safe exists only in English; no translator
    eat = read(d, "eat.txt")
    assert eat.startswith("Probiere Koshari.")
    assert "Maschinell" not in eat and "oldid=222" in eat


def test_english_pack_never_translates(tmp_path):
    tr = Upper()
    d = build.build_pack(sources(), "en", tmp_path, "v", tr)
    assert tr.seen == []
    assert "Licence: CC BY-SA 4.0" in read(d, "eat.txt")


def test_places_and_odbl_notice(tmp_path):
    places = [osm.Place("hospital", 31.2, 30.0, "n1", {"name": "Kasr", "name:ar": "القصر العيني"}),
              osm.Place("food", 31.3, 30.1, "n2", {"name": "Market"})]
    d = build.build_pack(sources(places), "ar", tmp_path, "v", Upper())
    gj = json.loads(read(d, "places.geojson"))
    assert gj["license"] == "ODbL-1.0" and len(gj["features"]) == 2
    hosp = read(d, "places-hospital.txt")
    assert "القصر العيني — 30.00000, 31.20000" in hosp
    assert "OpenStreetMap" in hosp and "ODbL" in hosp
    meta = json.loads(read(d, "pack-meta.json"))
    assert "ODbL 1.0" in meta["license"]
    assert not (d / "places-pharmacy.txt").exists()  # no pharmacies → no item


def test_translation_cache(tmp_path):
    inner = Upper()
    c = build.CachedTranslator(inner, tmp_path / "mt.json")
    assert c.translate_lines(["A.", "B.", "A."], "ar") == ["[ar] A.", "[ar] B.", "[ar] A."]
    c.save()
    inner2 = Upper()
    c2 = build.CachedTranslator(inner2, tmp_path / "mt.json")
    assert c2.translate_lines(["B.", "C."], "ar") == ["[ar] B.", "[ar] C."]
    assert inner2.seen == ["C."]


def test_rebuild_removes_stale_files(tmp_path):
    places = [osm.Place("pharmacy", 1, 1, "n1", {})]
    d = build.build_pack(sources(places), "en", tmp_path, "v", None)
    assert (d / "places-pharmacy.txt").exists()
    build.build_pack(sources(), "en", tmp_path, "v", None)
    assert not (d / "places-pharmacy.txt").exists()


def test_phrasebook_goes_into_every_language_pack(tmp_path):
    from zadly_pipeline.phrasebook import Phrase, Phrasebook
    src = sources()
    src.phrasebooks = [Phrasebook("", "Arabic phrasebook", 5226910, "2026-03-12T00:44:52Z", {
        "help": Phrase("help", "Help!", "مساعدة", "musaa`adah!")})]
    for lang in ("en", "de"):
        d = build.build_pack(src, lang, tmp_path, "v", Upper())
        j = json.loads(read(d, "phrases.json"))
        pb = j["phrasebooks"][0]
        assert pb["license"] == "CC-BY-SA-4.0" and pb["date"] == "2026-03-12"
        assert pb["url"].endswith("oldid=5226910")
        assert pb["phrases"]["help"] == {"prompt": "Help!", "text": "مساعدة", "pronunciation": "musaa`adah!"}
        guide = json.loads(read(d, "guide.json"))
        assert any(s["id"] == "phrases" for s in guide["sections"])


def test_emergency_numbers_as_data(tmp_path):
    d = build.build_pack(sources(), "ar", tmp_path, "v", Upper())
    j = json.loads(read(d, "emergency.json"))
    assert j["country"] == "EG" and j["license"] == "CC0-1.0" and j["url"].startswith("https://www.wikidata.org/wiki/Q")
    assert j["numbers"] and all(n["number"] for n in j["numbers"])
    assert [n["number"] for n in j["numbers"]] == [e.number for e in egypt().emergency]
