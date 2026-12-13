import json
import pathlib

from zadly_pipeline.geofabrik import pick_extract

INDEX = json.loads((pathlib.Path(__file__).parent / "fixtures" / "geofabrik_index.json").read_text(encoding="utf-8"))


def test_own_extract_is_used_whole():
    url, clip = pick_extract(INDEX, "tr")
    assert url == "https://download.geofabrik.de/europe/turkey/turkey-latest.osm.pbf" and not clip


def test_georgia_country_not_us_state():
    url, clip = pick_extract(INDEX, "GE")
    assert url.endswith("/europe/georgia/georgia-latest.osm.pbf") and not clip


def test_shared_extracts_are_clipped():
    assert pick_extract(INDEX, "AE") == (
        "https://download.geofabrik.de/asia/gcc-states/gcc-states-latest.osm.pbf", True)
    assert pick_extract(INDEX, "SA")[1] is True  # override: untagged in the index
    assert pick_extract(INDEX, "MY")[0].endswith("malaysia-singapore-brunei-latest.osm.pbf")


def test_unknown_country():
    assert pick_extract(INDEX, "ZZ") is None
