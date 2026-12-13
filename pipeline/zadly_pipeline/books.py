"""Free-books catalogue (books-gutenberg pack) from Project Gutenberg's RDF feed.

Uses only Gutenberg's offline catalogue (public domain, the route Gutenberg
asks automated users to take instead of crawling the site):
https://www.gutenberg.org/cache/epub/feeds/rdf-files.tar.bz2

A book is listed only if it is free nearly everywhere, not just in the USA:
- Gutenberg marks it "Public domain in the USA." (copyrighted items are left out),
- it is text with an EPUB (no images) file,
- every person credited (author, translator, editor, illustrator, …) has a
  known death year at least 71 years ago (life + 70, the EU and most
  countries' term). Unknown dates and "Anonymous"/"Various" are left out.

The app downloads a book, when the user picks it, from the official Gutenberg
mirror gutenberg.pglaf.org (see MIRROR below); this pack is the catalogue only.

    python -m zadly_pipeline.books --rdf rdf-files.tar.bz2 --out ../generated
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re
import tarfile
import xml.etree.ElementTree as ET

from . import i18n

NS = {
    "rdf": "http://www.w3.org/1999/02/22-rdf-syntax-ns#",
    "dcterms": "http://purl.org/dc/terms/",
    "pgterms": "http://www.gutenberg.org/2009/pgterms/",
    "marcrel": "http://id.loc.gov/vocabulary/relators/",
}
RDF_ABOUT = f"{{{NS['rdf']}}}about"
RDF_RESOURCE = f"{{{NS['rdf']}}}resource"
PD_USA = "Public domain in the USA."
MIRROR = "https://gutenberg.pglaf.org/cache/epub/{id}/pg{id}.epub"
LANDING = "https://www.gutenberg.org/ebooks/{id}"
PACK_ID = "books-gutenberg"
_FILE_ID = re.compile(r"ebooks/(\d+)\.epub\.noimages$")


def _text(el, path: str) -> str | None:
    found = el.find(path, NS)
    return found.text.strip() if found is not None and found.text else None


def parse_rdf(xml: bytes) -> dict | None:
    """One book from its pg<id>.rdf, or None if it is not a text book."""
    root = ET.fromstring(xml)
    ebook = root.find("pgterms:ebook", NS)
    if ebook is None:
        return None
    m = re.search(r"ebooks/(\d+)$", ebook.get(RDF_ABOUT, ""))
    if not m:
        return None
    types = [_text(t, "rdf:Description/rdf:value") for t in ebook.findall("dcterms:type", NS)]
    if "Text" not in types:
        return None
    people = []
    for child in ebook:
        ns, _, tag = child.tag[1:].partition("}")
        if not (ns == NS["marcrel"] or (ns == NS["dcterms"] and tag == "creator")):
            continue
        agent = child.find("pgterms:agent", NS)
        if agent is None:
            continue
        death = _text(agent, "pgterms:deathdate")
        people.append({"name": _text(agent, "pgterms:name") or "",
                       "role": "aut" if tag == "creator" else tag,
                       "death": int(death) if death and death.lstrip("-").isdigit() else None})
    size = None
    for f in ebook.findall("dcterms:hasFormat/pgterms:file", NS):
        if _FILE_ID.search(f.get(RDF_ABOUT, "")):
            ext = _text(f, "dcterms:extent")
            size = int(ext) if ext and ext.isdigit() else None
    downloads = _text(ebook, "pgterms:downloads")
    langs = [_text(l, "rdf:Description/rdf:value") for l in ebook.findall("dcterms:language", NS)]
    shelves = [_text(b, "rdf:Description/rdf:value") or "" for b in ebook.findall("pgterms:bookshelf", NS)]
    title = _text(ebook, "dcterms:title") or ""
    return {
        "id": int(m.group(1)),
        "title": " ".join(title.split()),
        "rights": _text(ebook, "dcterms:rights"),
        "people": people,
        "languages": [l for l in langs if l],
        "categories": sorted({s.removeprefix("Category: ") for s in shelves if s.startswith("Category: ")}),
        "downloads": int(downloads) if downloads and downloads.isdigit() else 0,
        "epub_bytes": size,
    }


def free_everywhere(book: dict, year: int) -> bool:
    """True if the book may be offered in every country we target (see module doc)."""
    if book["rights"] != PD_USA or not book["epub_bytes"] or not book["title"]:
        return False
    if not book["people"] or EXCLUDED & set(book["categories"]):
        return False
    return all(p["death"] is not None and p["death"] <= year - 71 for p in book["people"])


# Gutenberg's "Category: …" bookshelves grouped into the few topics the app
# offers as filters (labels are translated in the app).
GROUPS = {
    "literature": ["Novels", "Historical Novels", "Romance", "Classics of Literature", "Short Stories",
                   "British Literature", "American Literature", "French Literature", "German Literature",
                   "Russian Literature", "Literature - Other"],
    "adventure": ["Adventure"],
    "crime": ["Crime, Thrillers and Mystery"],
    "scifi": ["Science-Fiction & Fantasy"],
    "children": ["Children & Young Adult Reading"],
    "poetry": ["Poetry"],
    "drama": ["Plays/Films/Dramas"],
    "humour": ["Humour"],
    "history": ["Archaeology & Anthropology"],  # plus every "History - …"
    "biography": ["Biographies", "Journals"],
    "travel": ["Travel Writing"],
    "religion": ["Religion/Spirituality", "Philosophy & Ethics", "Mythology, Legends & Folklore"],
    "science": ["Mathematics", "Engineering & Technology", "Nature/Gardening/Animals", "Health & Medicine",
                "Nutrition", "Psychiatry/Psychology", "Environmental Issues", "Drugs/Alcohol/Pharmacology"],
    "society": ["Politics", "Sociology", "Economics", "Law & Criminology", "Gender & Sexuality Studies",
                "Teaching & Education", "Business/Management", "Journalism/Media/Writing",
                "Language & Communication", "Essays, Letters & Speeches", "Parenthood & Family Relations",
                "Old Age & the Elderly"],
    "arts": ["Art", "Music", "Architecture", "Fashion", "Cooking & Drinking", "Sports/Hobbies", "How To ..."],
    "reference": ["Encyclopedias/Dictionaries/Reference", "Reports & Conference Proceedings",
                  "Research Methods/Statistics/Information Sys"],
}
_GROUP_OF = {c: g for g, cats in GROUPS.items() for c in cats}
# Left out of the catalogue: the app is rated for a general audience.
EXCLUDED = {"Sexuality & Erotica"}


def groups(categories: list[str]) -> list[str]:
    out = set()
    for c in categories:
        if c.startswith("History - "):
            out.add("history")
        elif c.startswith("Science - "):
            out.add("science")
        elif c in _GROUP_OF:
            out.add(_GROUP_OF[c])
    return sorted(out)


def catalog_entry(book: dict) -> dict:
    authors = [p["name"] for p in book["people"] if p["role"] == "aut"]
    return {"i": book["id"], "t": book["title"], "a": authors, "l": book["languages"],
            "g": groups(book["categories"]), "d": book["downloads"], "z": book["epub_bytes"]}


def iter_rdf(tar_path: pathlib.Path):
    with tarfile.open(tar_path, "r:*") as t:
        for m in t:
            if m.isfile() and m.name.endswith(".rdf"):
                f = t.extractfile(m)
                if f is not None:
                    yield f.read()


TITLE = {"ar": "مكتبة الكتب المجانية", "de": "Kostenlose Bücher", "en": "Free books",
         "fr": "Livres gratuits", "tr": "Ücretsiz kitaplar"}
DESC = {
    "ar": "فهرس {n} كتاب مجاني من مشروع غوتنبرغ. اختر الكتاب وحمّله واقرأه بدون إنترنت.",
    "de": "Katalog mit {n} kostenlosen Büchern von Project Gutenberg. Buch wählen, laden, offline lesen.",
    "en": "Catalogue of {n} free books from Project Gutenberg. Pick a book, download it, read it offline.",
    "fr": "Catalogue de {n} livres gratuits du Projet Gutenberg. Choisissez, téléchargez, lisez hors ligne.",
    "tr": "Project Gutenberg'den {n} ücretsiz kitap kataloğu. Kitabı seç, indir, internetsiz oku.",
}


def write_pack(entries: list[dict], out_root: pathlib.Path, version: str, catalog_date: str) -> pathlib.Path:
    d = out_root / PACK_ID
    d.mkdir(parents=True, exist_ok=True)
    for old in d.iterdir():
        old.unlink()
    entries = sorted(entries, key=lambda e: (-e["d"], e["i"]))
    (d / "books.json").write_text(json.dumps({
        "schema": 1, "source": "Project Gutenberg", "catalogDate": catalog_date,
        "catalogLicense": "Public domain (Project Gutenberg catalogue data)",
        "download": MIRROR, "landing": LANDING, "books": entries,
    }, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    (d / "about.txt").write_text(
        "Free books from Project Gutenberg (https://www.gutenberg.org).\n\n"
        f"This catalogue lists {len(entries)} books that are in the public domain in the USA "
        "and whose authors and translators all died at least 71 years ago. "
        "Books are downloaded from the official Project Gutenberg mirror gutenberg.pglaf.org "
        "when you choose them, and keep the Project Gutenberg licence inside.\n"
        f"Catalogue data: Project Gutenberg, {catalog_date} (public domain).\n", encoding="utf-8")
    items = [{"id": "about", "type": "text", "title": TITLE, "file": "about.txt"}]
    (d / "index.json").write_text(json.dumps({"items": items}, ensure_ascii=False, indent=1), encoding="utf-8")
    n = f"{len(entries):,}"
    (d / "pack-meta.json").write_text(json.dumps({
        "id": PACK_ID, "version": version, "category": "books", "title": TITLE,
        "description": {l: DESC[l].format(n=n) for l in i18n.LANGS},
        "license": "Public domain (catalogue data)", "attribution": "Project Gutenberg",
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return d


def main(argv: list[str] | None = None) -> None:
    ap = argparse.ArgumentParser(prog="books")
    ap.add_argument("--rdf", required=True, help="rdf-files.tar.bz2 from Gutenberg's feeds")
    ap.add_argument("--out", required=True)
    ap.add_argument("--year", type=int, default=datetime.date.today().year)
    a = ap.parse_args(argv)
    path = pathlib.Path(a.rdf)
    entries, seen = [], 0
    for xml in iter_rdf(path):
        book = parse_rdf(xml)
        if book is None:
            continue
        seen += 1
        if free_everywhere(book, a.year):
            entries.append(catalog_entry(book))
    catalog_date = datetime.datetime.fromtimestamp(path.stat().st_mtime, datetime.UTC).date().isoformat()
    version = datetime.date.today().strftime("%Y.%m.%d")
    d = write_pack(entries, pathlib.Path(a.out), version, catalog_date)
    print(f"{len(entries)} of {seen} text books listed: {d}")


if __name__ == "__main__":
    main()
