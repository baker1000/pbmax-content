import json

from zadly_pipeline import mappack


def test_latest_build_picks_newest_archive():
    assert mappack.latest_build([{"key": "20261211.pmtiles"}, {"key": "20261212.pmtiles"},
                                 {"key": "notes.txt"}]) == "20261212.pmtiles"


def test_region_closes_rings_and_drops_slivers():
    g = mappack.region_geojson([[(26.0, 36.0), (45.0, 36.0), (45.0, 42.0)], [(1.0, 1.0), (2.0, 2.0)]])
    assert g["geometry"]["type"] == "MultiPolygon"
    (poly,) = g["geometry"]["coordinates"]
    assert poly[0][0] == poly[0][-1] and len(poly[0]) == 4


def test_pack_layout_and_attribution(tmp_path):
    src = tmp_path / "x.pmtiles"
    src.write_bytes(b"PMTiles\x03")
    names = {"ar": "تركيا", "de": "Türkei", "en": "Türkiye", "fr": "Turquie", "tr": "Türkiye"}
    d = mappack.write_pack("TR", src, "20261212.pmtiles", 14, names, tmp_path / "out")
    meta = json.loads((d / "pack-meta.json").read_text(encoding="utf-8"))
    assert meta["id"] == "map-tr" and meta["version"] == "2026-12-12" and meta["category"] == "map"
    assert meta["attribution"] == "Protomaps © OpenStreetMap contributors"
    assert "ODbL" in meta["license"]
    assert meta["title"]["ar"] == "خريطة بدون نت: تركيا"
    (item,) = json.loads((d / "index.json").read_text(encoding="utf-8"))["items"]
    assert item == {"id": "map", "type": "map", "file": "map.pmtiles", "title": meta["title"]}
    assert (d / "map.pmtiles").read_bytes() == b"PMTiles\x03"
