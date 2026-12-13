#!/usr/bin/env python3
"""Builds content packs and the manifest the app reads.

    python tools/make_packs.py --base-url https://github.com/baker1000/pbmax-content/releases/download/packs-2026-12-11

For every folder in content/packs/<id>/ (pack-meta.json + index.json + files)
this writes dist/<id>-<version>.zip and a dist/manifest.json with each pack's
size and SHA-256. Upload everything in dist/ as assets of one GitHub release
whose tag matches --base-url, and mark it "latest": the app downloads
https://github.com/baker1000/pbmax-content/releases/latest/download/manifest.json.
"""
import argparse
import datetime
import hashlib
import json
import pathlib
import re
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
FIXED_TIME = (2020, 1, 1, 0, 0, 0)  # reproducible zips: same input → same hash
ID = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
TYPES = {"text", "doc", "image", "video", "web", "map"}


def build_pack(src: pathlib.Path, dist: pathlib.Path, base_url: str) -> dict:
    meta = json.loads((src / "pack-meta.json").read_text(encoding="utf-8"))
    index = json.loads((src / "index.json").read_text(encoding="utf-8"))
    pack_id, version = meta["id"], meta["version"]
    if pack_id != src.name or not ID.match(pack_id):
        raise SystemExit(f"{src}: id must match the folder name and [a-z0-9-]")
    for item in index["items"]:
        if item["type"] not in TYPES:
            raise SystemExit(f"{pack_id}: unknown item type {item['type']}")
        if not (src / item["file"]).is_file():
            raise SystemExit(f"{pack_id}: missing file {item['file']}")

    files = sorted(p for p in src.rglob("*") if p.is_file() and p.name != "pack-meta.json")
    zip_path = dist / f"{pack_id}-{version}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in files:
            info = zipfile.ZipInfo(f.relative_to(src).as_posix(), FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, f.read_bytes())

    data = zip_path.read_bytes()
    entry = dict(meta)
    entry.update(
        url=f"{base_url.rstrip('/')}/{zip_path.name}",
        sizeBytes=len(data),
        sha256=hashlib.sha256(data).hexdigest(),
    )
    return entry


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True, help="https URL of the release download folder")
    ap.add_argument("--src", default=str(ROOT / "content" / "packs"))
    ap.add_argument("--dist", default=str(ROOT / "dist"))
    args = ap.parse_args()
    if not args.base_url.startswith("https://"):
        raise SystemExit("--base-url must be https")

    src, dist = pathlib.Path(args.src), pathlib.Path(args.dist)
    dist.mkdir(parents=True, exist_ok=True)
    packs = [build_pack(d, dist, args.base_url) for d in sorted(src.iterdir()) if d.is_dir()]
    manifest = {"schema": 1, "updated": datetime.date.today().isoformat(), "packs": packs}
    (dist / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    for p in packs:
        print(f"{p['id']} {p['version']}  {p['sizeBytes']} bytes  sha256 {p['sha256']}")
    print(f"wrote {dist / 'manifest.json'}")


if __name__ == "__main__":
    main()
