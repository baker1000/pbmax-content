import json
import pathlib

import pytest

from zadly_pipeline import wikidata as wd

FIX = pathlib.Path(__file__).parent / "fixtures"


def load(iso2):
    d = json.loads((FIX / f"wikidata_{iso2}.json").read_text(encoding="utf-8"))
    b = d["facts"]["results"]["bindings"]
    return wd.parse_facts(iso2, b, wd.parse_labels(d["labels"]["results"]["bindings"]))


def test_egypt_facts():  # recorded from the live query service, Dec 2026
    f = load("EG")
    assert f.qid == "Q79"
    assert f.url == "https://www.wikidata.org/wiki/Q79"
    assert f.names["ar"] == "مصر" and f.names["tr"] == "Mısır"
    assert f.wikivoyage == {"de": "Ägypten", "en": "Egypt", "tr": "Mısır", "fr": "Égypte"}
    assert "ar" not in f.wikivoyage  # there is no Arabic Wikivoyage
    assert f.currency == [("EGP", f.currency[0][1])]
    assert f.currency[0][1]["ar"] == "جنيه مصري"
    assert sorted(p["en"] for p in f.plugs) == ["Europlug", "Schuko"]
    assert f.voltage == ["220"] and f.frequency == []
    assert f.utc_offsets == ["UTC+02:00", "UTC+03:00"]
    assert f.iana_zones == ["Africa/Cairo"]  # shown only when no UTC offset exists
    assert f.calling_codes == ["+20"]
    assert [(e.number, [u["en"] for u in e.uses]) for e in f.emergency] == [
        ("122", ["police"]), ("123", ["emergency medical services"]), ("180", ["fire department"])]


def test_turkey_emergency_number_with_many_uses():
    f = load("TR")
    first = f.emergency[0]
    assert first.number == "112"
    assert "police" in [u["en"] for u in first.uses]
    assert f.modified == "2026-12-12"


def test_query_rejects_bad_codes():
    with pytest.raises(ValueError):
        wd.facts_query('TR" } DROP')
    assert '"DE"' in wd.facts_query("DE")


def test_unknown_country():
    with pytest.raises(LookupError):
        wd.parse_facts("XX", [], {})
