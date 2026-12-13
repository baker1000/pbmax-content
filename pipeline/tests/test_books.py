import json
import pathlib

from zadly_pipeline import books

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "gutenberg_1342.rdf"


def austen():
    return books.parse_rdf(FIXTURE.read_bytes())


def test_parse_real_rdf():
    b = austen()
    assert b["id"] == 1342
    assert b["title"] == "Pride and Prejudice"
    assert b["rights"] == books.PD_USA
    assert b["people"] == [{"name": "Austen, Jane", "role": "aut", "death": 1817}]
    assert b["languages"] == ["en"]
    assert b["epub_bytes"] == 561102  # the epub.noimages file
    assert b["downloads"] > 0
    assert "Romance" in b["categories"] and "Novels" in b["categories"]


def test_free_everywhere_rules():
    b = austen()
    assert books.free_everywhere(b, 2026)
    assert not books.free_everywhere({**b, "rights": "Copyrighted."}, 2026)
    assert not books.free_everywhere({**b, "epub_bytes": None}, 2026)
    assert not books.free_everywhere({**b, "people": []}, 2026)
    # A translator who died 1960 is still protected in 2026 (life + 70).
    trl = {"name": "X", "role": "trl", "death": 1960}
    assert not books.free_everywhere({**b, "people": b["people"] + [trl]}, 2026)
    # Unknown death year: left out.
    assert not books.free_everywhere({**b, "people": [{"name": "Y", "role": "aut", "death": None}]}, 2026)
    # Died 1955: free from 2026 on.
    assert books.free_everywhere({**b, "people": [{"name": "Z", "role": "aut", "death": 1955}]}, 2026)
    assert not books.free_everywhere({**b, "people": [{"name": "Z", "role": "aut", "death": 1955}]}, 2025)
    assert not books.free_everywhere({**b, "categories": ["Sexuality & Erotica"]}, 2026)


def test_groups():
    assert books.groups(["Novels", "History - British", "Science - Physics", "Unknown"]) == \
        ["history", "literature", "science"]


def test_non_text_is_skipped():
    xml = FIXTURE.read_bytes().replace(b"<rdf:value>Text</rdf:value>", b"<rdf:value>Sound</rdf:value>")
    assert books.parse_rdf(xml) is None


def test_write_pack(tmp_path):
    entry = books.catalog_entry(austen())
    assert entry["a"] == ["Austen, Jane"] and "literature" in entry["g"]
    d = books.write_pack([entry], tmp_path, "2026.12.13", "2026-12-07")
    meta = json.loads((d / "pack-meta.json").read_text(encoding="utf-8"))
    assert meta["id"] == "books-gutenberg" and meta["category"] == "books"
    data = json.loads((d / "books.json").read_text(encoding="utf-8"))
    assert data["download"].format(id=1342) == "https://gutenberg.pglaf.org/cache/epub/1342/pg1342.epub"
    assert data["books"][0]["i"] == 1342
    index = json.loads((d / "index.json").read_text(encoding="utf-8"))
    assert index["items"][0]["file"] == "about.txt"
