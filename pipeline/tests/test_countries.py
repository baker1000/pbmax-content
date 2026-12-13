from zadly_pipeline.countries import build, https_first


def lit(v, lang=None):
    d = {"type": "literal", "value": v}
    if lang:
        d["xml:lang"] = lang
    return d


def uri(q):
    return {"type": "uri", "value": f"http://www.wikidata.org/entity/{q}"}


def row(q, iso, links, lang, label):
    return {"c": uri(q), "iso": lit(iso), "links": lit(str(links)), "lang": lit(lang), "label": lit(label, lang)}


def test_most_linked_item_wins_and_links_are_cleaned():
    countries = [
        row("Q55", "NL", 300, "en", "Netherlands"), row("Q55", "NL", 300, "ar", "هولندا"),
        row("Q29999", "NL", 100, "en", "Kingdom of the Netherlands"),
        row("Q1", "XX", 5, "de", "Nur Deutsch"),  # no English name → dropped
        row("Q2", "abc", 5, "en", "Bad code"),
    ]
    langs = [{"c": uri("Q55"), "code": lit("nl")}, {"c": uri("Q29999"), "code": lit("fy")}]
    mfa = [
        {"iso": lit("NL"), "url": lit("http://old.example.nl/")},
        {"iso": lit("NL"), "url": lit("https://www.government.nl/mfa")},
        {"iso": lit("NL"), "url": lit("https://gone.example"), "end": lit("2000-01-01")},
    ]
    out = build(countries, langs, mfa, "2026-12-12", [{"c": uri("Q29999"), "iso": lit("NL"), "a3": lit("NLD")}])
    assert out["license"] == "CC0-1.0" and out["date"] == "2026-12-12"
    assert out["countries"] == [{
        "iso2": "NL", "iso3": "NLD", "wikidata": "Q55", "names": {"ar": "هولندا", "en": "Netherlands"},
        "languages": ["nl"], "officialLinks": ["https://www.government.nl/mfa", "http://old.example.nl/"],
    }]


def test_https_first():
    assert https_first({"http://a.b", "https://a.b/en", "https://a.b"}) == ["https://a.b", "https://a.b/en", "http://a.b"]
