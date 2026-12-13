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


POLY = """spain
1
   -9.5  43.8
   3.4   43.8
   3.4   36.0
   -9.5  36.0
END
!hole
   0.0   40.0
   0.1   40.0
   0.1   40.1
END
canarias
   -18.2 29.5
   -13.3 29.5
   -13.3 27.6
END
END
"""


def test_poly_rings_reads_outer_sections_and_skips_holes():
    rings = mappack.poly_rings(POLY)
    assert len(rings) == 2
    assert rings[0][0] == (-9.5, 43.8) and len(rings[0]) == 4
    assert rings[1][-1] == (-13.3, 27.6)
    g = mappack.region_geojson(rings)
    assert len(g["geometry"]["coordinates"]) == 2
