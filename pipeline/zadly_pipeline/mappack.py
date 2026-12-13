"""Offline country map packs (map-<cc>) from the Protomaps daily basemap.

The basemap (https://docs.protomaps.com/basemaps/downloads) is a planet
PMTiles archive built from OpenStreetMap: a Produced Work under the ODbL,
credited as "Protomaps © OpenStreetMap". Protomaps asks not to hotlink their
build server from apps, so the workflow cuts one archive per country with
`pmtiles extract` (go-pmtiles) and the app downloads it from our release.

    python -m zadly_pipeline.mappack region --osm filtered.osm.pbf --country TR --out region.geojson
    python -m zadly_pipeline.mappack region-poly --poly spain.poly --out region.geojson
    python -m zadly_pipeline.mappack latest-build            # e.g. 20261212
    python -m zadly_pipeline.mappack pack --country TR --pmtiles map.pmtiles \\
        --build 20261212 --maxzoom 14 --out ../generated
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil

from . import i18n

BUILDS_URL = "https://build-metadata.protomaps.dev/builds.json"
BUILD_URL = "https://build.protomaps.com/{key}"

MAP_WORD = {"ar": "خريطة بدون نت", "de": "Offline-Karte", "en": "Offline map",
            "fr": "Carte hors ligne", "tr": "Çevrimdışı harita"}
MAP_DESC = {
    "ar": "شوارع، أحياء، مدن وحدود، تعمل بدون إنترنت. البيانات: OpenStreetMap.",
    "de": "Straßen, Viertel, Orte und Grenzen, ohne Internet nutzbar. Daten: OpenStreetMap.",
    "en": "Streets, neighbourhoods, towns and borders, usable without internet. Data: OpenStreetMap.",
    "fr": "Rues, quartiers, villes et frontières, utilisables sans internet. Données : OpenStreetMap.",
    "tr": "Sokaklar, mahalleler, şehirler ve sınırlar; internetsiz kullanılır. Veri: OpenStreetMap.",
}


def latest_build(builds: list[dict]) -> str:
    """Newest archive key ("20261212.pmtiles") from the builds list."""
    keys = sorted(b["key"] for b in builds if str(b.get("key", "")).endswith(".pmtiles"))
    if not keys:
        raise LookupError("no Protomaps builds listed")
    return keys[-1]


def region_geojson(rings: list[list[tuple[float, float]]]) -> dict:
    """The country's outer rings as a MultiPolygon, for `pmtiles extract --region`."""
    polys = []
    for r in rings:
        ring = [list(p) for p in r]
        if ring and ring[0] != ring[-1]:
            ring.append(ring[0])
        if len(ring) >= 4:
            polys.append([ring])
    if not polys:
        raise ValueError("empty boundary")
    return {"type": "Feature", "properties": {},
            "geometry": {"type": "MultiPolygon", "coordinates": polys}}


def poly_rings(text: str) -> list[list[tuple[float, float]]]:
    """Outer rings of an Osmosis .poly file (Geofabrik publishes one per
    extract); hole sections ("!name") are skipped, so the region is at most
    slightly larger. Used when the extract's own country boundary is
    incomplete (maritime parts cut off), e.g. ES and MY in 2026-12."""
    lines = [ln.strip() for ln in text.splitlines()]
    rings: list[list[tuple[float, float]]] = []
    i = 1  # line 0 is the file's name
    while i < len(lines):
        name = lines[i]
        i += 1
        if not name or name == "END":
            continue
        ring: list[tuple[float, float]] = []
        while i < len(lines) and lines[i] != "END":
            parts = lines[i].split()
            if len(parts) >= 2:
                ring.append((float(parts[0]), float(parts[1])))
            i += 1
        i += 1  # the section's END
        if not name.startswith("!") and ring:
            rings.append(ring)
    return rings


def country_names(countries_json: pathlib.Path, iso2: str) -> dict[str, str]:
    d = json.loads(countries_json.read_text(encoding="utf-8"))
    for c in d["countries"]:
        if c["iso2"] == iso2:
            names = c.get("names", {})
            return {l: names.get(l) or names.get("en") or iso2 for l in i18n.LANGS}
    raise LookupError(iso2)


def write_pack(iso2: str, pmtiles: pathlib.Path, build_key: str, maxzoom: int,
               names: dict[str, str], out_root: pathlib.Path) -> pathlib.Path:
    date = build_key.split(".")[0]
    date = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
    pack_id = f"map-{iso2.lower()}"
    d = out_root / pack_id
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    shutil.copyfile(pmtiles, d / "map.pmtiles")
    title = {l: f"{MAP_WORD[l]}{' :' if l == 'fr' else ':'} {names[l]}" for l in i18n.LANGS}
    (d / "index.json").write_text(json.dumps({"items": [
        {"id": "map", "type": "map", "file": "map.pmtiles", "title": title},
    ]}, ensure_ascii=False, indent=1), encoding="utf-8")
    meta = {
        "id": pack_id,
        "version": date,
        "category": "map",
        "country": iso2,
        "title": title,
        "description": {l: f"{MAP_DESC[l]} (z0–{maxzoom}, {date})" for l in i18n.LANGS},
        "license": "ODbL 1.0 (OpenStreetMap, Protomaps basemap)",
        "attribution": "Protomaps © OpenStreetMap contributors",
        "source": BUILD_URL.format(key=build_key),
    }
    (d / "pack-meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="mappack")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("region")
    r.add_argument("--osm", required=True)
    r.add_argument("--country", required=True)
    r.add_argument("--out", required=True)
    rp = sub.add_parser("region-poly")
    rp.add_argument("--poly", required=True)
    rp.add_argument("--out", required=True)
    sub.add_parser("latest-build")
    pk = sub.add_parser("pack")
    pk.add_argument("--country", required=True)
    pk.add_argument("--pmtiles", required=True)
    pk.add_argument("--build", required=True)
    pk.add_argument("--maxzoom", type=int, required=True)
    pk.add_argument("--countries", default=str(pathlib.Path(__file__).parents[2] / "data/countries.json"))
    pk.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "region":
        from . import osm
        rings = osm.country_boundary(a.osm, a.country.upper())
        pathlib.Path(a.out).write_text(json.dumps(region_geojson(rings)), encoding="utf-8")
    elif a.cmd == "region-poly":
        rings = poly_rings(pathlib.Path(a.poly).read_text(encoding="utf-8"))
        pathlib.Path(a.out).write_text(json.dumps(region_geojson(rings)), encoding="utf-8")
    elif a.cmd == "latest-build":
        from .http import Client
        print(latest_build(Client().get_json(BUILDS_URL, {})))
    else:
        iso2 = a.country.upper()
        d = write_pack(iso2, pathlib.Path(a.pmtiles), a.build, a.maxzoom,
                       country_names(pathlib.Path(a.countries), iso2), pathlib.Path(a.out))
        print(d, (d / "map.pmtiles").stat().st_size, "bytes")


if __name__ == "__main__":
    main()
