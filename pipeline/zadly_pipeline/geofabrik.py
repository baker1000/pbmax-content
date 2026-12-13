"""Picks the Geofabrik extract that covers a country.

Uses Geofabrik's own index (https://download.geofabrik.de/index-v1-nogeom.json).
A country with its own extract is used as is; a country inside a shared
extract (e.g. AE in "gcc-states") must be clipped to its boundary.

    python -m zadly_pipeline.geofabrik AE   →  prints "<pbf url> clip"
"""
from __future__ import annotations

import sys

INDEX_URL = "https://download.geofabrik.de/index-v1-nogeom.json"

# Countries the index does not tag on the extract that contains them
# (checked Dec 2026: Saudi Arabia is part of "gcc-states" but not tagged).
OVERRIDES = {"SA": "gcc-states"}


def pick_extract(index: dict, iso2: str) -> tuple[str, bool] | None:
    """(pbf url, needs clipping) or None if no extract covers [iso2]."""
    iso2 = iso2.upper()
    props = [f["properties"] for f in index["features"]]
    if iso2 in OVERRIDES:
        p = next(p for p in props if p["id"] == OVERRIDES[iso2])
        return p["urls"]["pbf"], True
    hits = [p for p in props if iso2 in (p.get("iso3166-1:alpha2") or [])]
    if not hits:
        return None
    best = min(hits, key=lambda p: (len(p["iso3166-1:alpha2"]), p["id"]))
    return best["urls"]["pbf"], best["iso3166-1:alpha2"] != [iso2]


if __name__ == "__main__":
    from .http import Client

    got = pick_extract(Client().get_json(INDEX_URL), sys.argv[1])
    if not got:
        print(f"no Geofabrik extract for {sys.argv[1]}", file=sys.stderr)
        sys.exit(2)  # the workflow builds without places; other errors fail it
    print(got[0], "clip" if got[1] else "whole")
