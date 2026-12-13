import json

from zadly_pipeline import osm

# A tiny OSM file: a square "country" boundary (0..1, 0..1), places inside
# and outside it, as nodes and as closed ways.
XML = """<?xml version='1.0' encoding='UTF-8'?>
<osm version="0.6" generator="test">
  <node id="1" lat="0" lon="0"/><node id="2" lat="0" lon="1"/>
  <node id="3" lat="1" lon="1"/><node id="4" lat="1" lon="0"/>
  <node id="10" lat="0.5" lon="0.5"><tag k="amenity" v="pharmacy"/></node>
  <node id="11" lat="0.2" lon="0.2"><tag k="amenity" v="cafe"/><tag k="name" v="Free"/>
    <tag k="internet_access" v="wlan"/><tag k="internet_access:fee" v="no"/></node>
  <node id="12" lat="0.3" lon="0.3"><tag k="amenity" v="cafe"/><tag k="name" v="Paid"/>
    <tag k="internet_access" v="wlan"/><tag k="fee" v="no"/></node>
  <node id="13" lat="0.4" lon="0.4"><tag k="amenity" v="fast_food"/></node>
  <node id="14" lat="0.6" lon="0.6"><tag k="shop" v="supermarket"/><tag k="name" v="Market"/>
    <tag k="name:ar" v="سوق"/><tag k="opening_hours" v="Mo-Sa 08:00-20:00"/></node>
  <node id="15" lat="5" lon="5"><tag k="amenity" v="pharmacy"/><tag k="name" v="Abroad"/></node>
  <node id="16" lat="0.7" lon="0.7"><tag k="aeroway" v="aerodrome"/><tag k="name" v="Small strip"/></node>
  <node id="17" lat="0.8" lon="0.8"><tag k="aeroway" v="aerodrome"/><tag k="iata" v="XXX"/><tag k="name" v="Airport"/></node>
  <node id="20" lat="0.1" lon="0.1"/><node id="21" lat="0.1" lon="0.3"/>
  <node id="22" lat="0.3" lon="0.3"/><node id="23" lat="0.3" lon="0.1"/>
  <way id="100"><nd ref="20"/><nd ref="21"/><nd ref="22"/><nd ref="23"/><nd ref="20"/>
    <tag k="amenity" v="hospital"/><tag k="name" v="General Hospital"/><tag k="emergency" v="yes"/></way>
  <way id="200"><nd ref="1"/><nd ref="2"/><nd ref="3"/><nd ref="4"/><nd ref="1"/></way>
  <relation id="300"><member type="way" ref="200" role="outer"/>
    <tag k="type" v="boundary"/><tag k="boundary" v="administrative"/>
    <tag k="admin_level" v="2"/><tag k="ISO3166-1" v="QQ"/><tag k="name" v="Testland"/></relation>
</osm>
"""


def write(tmp_path):
    p = tmp_path / "test.osm"
    p.write_text(XML, encoding="utf-8")
    return str(p)


def test_classify():
    assert osm.classify({"amenity": "hospital"}) == "hospital"
    assert osm.classify({"internet_access": "wlan", "internet_access:fee": "no"}) == "free_wifi"
    assert osm.classify({"internet_access": "wlan", "fee": "no"}) is None
    assert osm.classify({"shop": "supermarket"}) == "food"
    assert osm.classify({"aeroway": "aerodrome"}) is None
    assert osm.classify({"aeroway": "aerodrome", "iata": "IST"}) == "transit"
    assert osm.classify({"railway": "halt"}) == "transit"
    assert osm.classify({"amenity": "bench"}) is None


def test_extract_nodes_and_areas(tmp_path):
    places = osm.extract_places(write(tmp_path))
    got = {(p.kind, p.osm) for p in places}
    assert ("hospital", "w100") in got  # closed way → area → centroid
    assert ("pharmacy", "n10") in got  # unnamed pharmacy kept
    assert ("free_wifi", "n11") in got
    assert ("food", "n13") not in got  # unnamed fast food dropped
    assert ("food", "n14") in got
    assert ("transit", "n17") in got and ("transit", "n16") not in got
    assert all(p.osm != "n12" for p in places)  # fee=no is not free WiFi
    hospital = next(p for p in places if p.osm == "w100")
    assert abs(hospital.lon - 0.2) < 0.06 and abs(hospital.lat - 0.2) < 0.06


def test_boundary_clipping(tmp_path):
    path = write(tmp_path)
    rings = osm.country_boundary(path, "QQ")
    assert osm.inside(0.5, 0.5, rings) and not osm.inside(5, 5, rings)
    places = osm.extract_places(path, boundary=rings)
    assert all(p.osm != "n15" for p in places)
    assert any(p.osm == "n15" for p in osm.extract_places(path))


def test_geojson_output(tmp_path):
    places = osm.extract_places(write(tmp_path))
    gj = json.loads(osm.to_geojson(places, source="test.osm", date="2026-12-12"))
    assert gj["license"] == "ODbL-1.0"
    assert gj["attribution"] == "© OpenStreetMap contributors"
    market = next(f for f in gj["features"] if f["properties"]["osm"] == "n14")
    assert market["properties"] == {"kind": "food", "osm": "n14", "name": "Market",
                                    "name:ar": "سوق", "opening_hours": "Mo-Sa 08:00-20:00"}
    assert market["geometry"] == {"type": "Point", "coordinates": [0.6, 0.6]}
    assert osm.counts(places)["pharmacy"] == 2


def test_data_date_missing_in_plain_xml(tmp_path):
    assert osm.data_date(write(tmp_path)) is None
