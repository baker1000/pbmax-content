"""Useful places from OpenStreetMap country extracts (ODbL 1.0).

Input is a Geofabrik `.osm.pbf` extract, downloaded once per build (the
method OSM and Overpass recommend for bulk data; no Overpass queries).
Output is a GeoJSON FeatureCollection, a derivative database that must be
distributed under the ODbL with attribution "© OpenStreetMap contributors".

Categories (from OSM tags only; nothing is guessed):
- hospital:   amenity=hospital
- pharmacy:   amenity=pharmacy
- free_wifi:  internet_access=wlan|yes|wifi and internet_access:fee=no
              (the OSM tag for free WiFi; a plain fee=no is about entry,
              not WiFi)
- food:       amenity=fast_food | amenity=food_court | amenity=marketplace
              | shop=supermarket — typically low-cost places to eat or buy
              food; OSM has no "budget" tag, so we do not call them cheap
- transit:    railway=station|halt, public_transport=station,
              amenity=bus_station, aeroway=aerodrome with an IATA code
"""
from __future__ import annotations

import dataclasses
import json

import osmium

LANGS = ["ar", "de", "en", "fr", "tr"]
KINDS = ["hospital", "pharmacy", "free_wifi", "food", "transit"]
_KEEP_TAGS = ["opening_hours", "phone", "emergency", "iata", "wheelchair"]
_UNNAMED_OK = {"hospital", "pharmacy", "free_wifi"}


def classify(tags: dict[str, str]) -> str | None:
    amenity, shop = tags.get("amenity"), tags.get("shop")
    if amenity == "hospital":
        return "hospital"
    if amenity == "pharmacy":
        return "pharmacy"
    if tags.get("internet_access") in ("wlan", "yes", "wifi") and tags.get("internet_access:fee") == "no":
        return "free_wifi"
    if amenity in ("fast_food", "food_court", "marketplace") or shop == "supermarket":
        return "food"
    if (tags.get("railway") in ("station", "halt") or tags.get("public_transport") == "station"
            or amenity == "bus_station" or (tags.get("aeroway") == "aerodrome" and tags.get("iata"))):
        return "transit"
    return None


@dataclasses.dataclass
class Place:
    kind: str
    lon: float
    lat: float
    osm: str  # "n123", "w45", "r6"
    tags: dict[str, str]

    def feature(self) -> dict:
        props = {"kind": self.kind, "osm": self.osm}
        if "name" in self.tags:
            props["name"] = self.tags["name"]
        for l in LANGS:
            if f"name:{l}" in self.tags:
                props[f"name:{l}"] = self.tags[f"name:{l}"]
        for k in _KEEP_TAGS:
            if k in self.tags:
                props[k] = self.tags[k]
        return {"type": "Feature", "properties": props,
                "geometry": {"type": "Point", "coordinates": [round(self.lon, 6), round(self.lat, 6)]}}


_FILTER_KEYS = ("amenity", "shop", "railway", "public_transport", "aeroway", "internet_access")


def _centroid(area) -> tuple[float, float] | None:
    xs, ys = [], []
    for ring in area.outer_rings():
        for n in ring:
            if n.location.valid():
                xs.append(n.location.lon)
                ys.append(n.location.lat)
    if not xs:
        return None
    return sum(xs) / len(xs), sum(ys) / len(ys)


def extract_places(path: str, boundary: list[list[tuple[float, float]]] | None = None) -> list[Place]:
    """Places in the extract at [path]; with [boundary] (outer rings of the
    country), only those inside it (for multi-country extracts)."""
    places: list[Place] = []
    fp = (osmium.FileProcessor(path)
          .with_areas(osmium.filter.KeyFilter(*_FILTER_KEYS))
          .with_filter(osmium.filter.KeyFilter(*_FILTER_KEYS)))
    for obj in fp:
        if obj.is_node():
            tags = dict(obj.tags)
            kind = classify(tags)
            if not kind or not obj.location.valid():
                continue
            lon, lat, ref = obj.location.lon, obj.location.lat, f"n{obj.id}"
        elif obj.is_area():
            tags = dict(obj.tags)
            kind = classify(tags)
            c = _centroid(obj) if kind else None
            if not c:
                continue
            lon, lat = c
            ref = f"{'w' if obj.from_way() else 'r'}{obj.orig_id()}"
        else:
            continue
        if "name" not in tags and kind not in _UNNAMED_OK:
            continue
        if boundary and not inside(lon, lat, boundary):
            continue
        places.append(Place(kind, lon, lat, ref, tags))
    places.sort(key=lambda p: (KINDS.index(p.kind), p.osm))
    return places


def country_boundary(path: str, iso2: str, max_points: int = 4000) -> list[list[tuple[float, float]]]:
    """Outer rings of the admin_level=2 boundary with ISO3166-1=[iso2],
    thinned to about [max_points] vertices in total."""
    rings: list[list[tuple[float, float]]] = []
    fp = osmium.FileProcessor(path).with_areas(osmium.filter.TagFilter(("boundary", "administrative")))
    for obj in fp:
        if not obj.is_area():
            continue
        t = obj.tags
        if t.get("admin_level") == "2" and iso2 in (t.get("ISO3166-1"), t.get("ISO3166-1:alpha2")):
            for ring in obj.outer_rings():
                rings.append([(n.location.lon, n.location.lat) for n in ring if n.location.valid()])
    if not rings:
        raise LookupError(f"no admin_level=2 boundary for {iso2} in {path}")
    total = sum(len(r) for r in rings)
    step = max(1, total // max_points)
    return [r[::step] if len(r) > 3 * step else r for r in rings]


def inside(lon: float, lat: float, rings: list[list[tuple[float, float]]]) -> bool:
    """Even-odd point-in-polygon over all outer rings."""
    hit = False
    for ring in rings:
        n = len(ring)
        j = n - 1
        for i in range(n):
            xi, yi = ring[i]
            xj, yj = ring[j]
            if (yi > lat) != (yj > lat) and lon < (xj - xi) * (lat - yi) / (yj - yi) + xi:
                hit = not hit
            j = i
    return hit


def to_geojson(places: list[Place], *, source: str, date: str) -> str:
    return json.dumps({
        "type": "FeatureCollection",
        "license": "ODbL-1.0",
        "attribution": "© OpenStreetMap contributors",
        "licenseUrl": "https://www.openstreetmap.org/copyright",
        "source": source,
        "date": date,
        "features": [p.feature() for p in places],
    }, ensure_ascii=False, separators=(",", ":"))


def data_date(path: str) -> str | None:
    """Date of the data in an extract (the replication timestamp Geofabrik
    writes into the file header), e.g. "2026-12-11"."""
    r = osmium.io.Reader(path, osmium.osm.osm_entity_bits.NOTHING)
    try:
        ts = r.header().get("osmosis_replication_timestamp")
    finally:
        r.close()
    return ts[:10] if ts else None


def counts(places: list[Place]) -> dict[str, int]:
    return {k: sum(1 for p in places if p.kind == k) for k in KINDS}
