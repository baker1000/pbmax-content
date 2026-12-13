"""Country list bundled with the app (Wikidata, CC0).

    python -m zadly_pipeline.countries --out ../mobile/assets/data/countries.json

For every current item with an ISO 3166-1 alpha-2 code (P297): names in the
app languages, official languages (ISO 639-1 via P218), the ISO alpha-3 code
(P298, used in passports' machine-readable zone) and the website of the
country's foreign affairs ministry (instance of Q20901295, P856), which
"Can I enter?" shows as the official link. Countries without such a website
in Wikidata get none; the app then says the official link is missing.
"""
from __future__ import annotations

import argparse
import datetime
import json
import pathlib
import re

from .http import Client
from .wikidata import ENDPOINT, LANGS

COUNTRIES_QUERY = """
SELECT ?c ?iso ?links ?lang ?label WHERE {
  ?c wdt:P297 ?iso; wikibase:sitelinks ?links.
  FILTER NOT EXISTS { ?c wdt:P576 ?end }
  ?c rdfs:label ?label. FILTER(LANG(?label) IN (%s))
  BIND(LANG(?label) AS ?lang)
}""" % ", ".join(f'"{l}"' for l in LANGS)

LANGUAGES_QUERY = """
SELECT ?c ?code WHERE {
  ?c wdt:P297 ?iso; wdt:P37 ?l. ?l wdt:P218 ?code.
}"""

ALPHA3_QUERY = """
SELECT ?c ?iso ?a3 WHERE { ?c wdt:P297 ?iso; wdt:P298 ?a3. }"""

MFA_QUERY = """
SELECT ?m ?iso ?url ?end WHERE {
  ?m wdt:P31 wd:Q20901295; wdt:P17 ?c. ?c wdt:P297 ?iso.
  OPTIONAL { ?m wdt:P856 ?url }
  OPTIONAL { ?m wdt:P576 ?end }
}"""


def _qid(uri: str) -> str:
    return uri.rsplit("/", 1)[-1]


def pick_items(rows: list[dict]) -> dict[str, dict]:
    """ISO code → {qid, names}; when several items share a code (e.g. a
    kingdom and its constituent country), the most linked item wins."""
    items: dict[str, dict] = {}
    for b in rows:
        iso = b["iso"]["value"]
        if not re.fullmatch(r"[A-Z]{2}", iso):
            continue
        q, links = _qid(b["c"]["value"]), int(b["links"]["value"])
        cur = items.get(iso)
        if cur is None or links > cur["links"]:
            items[iso] = cur = {"qid": q, "links": links, "names": {}}
        if cur["qid"] == q:
            cur["names"][b["lang"]["value"]] = b["label"]["value"]
    return items


def https_first(urls: set[str]) -> list[str]:
    """Official links, https before http, shortest (home page) first."""
    return sorted(urls, key=lambda u: (not u.startswith("https://"), len(u), u))


def build(country_rows, language_rows, mfa_rows, date: str, alpha3_rows=()) -> dict:
    items = pick_items(country_rows)
    by_qid = {v["qid"]: iso for iso, v in items.items()}
    langs: dict[str, set] = {}
    for b in language_rows:
        iso = by_qid.get(_qid(b["c"]["value"]))
        if iso and re.fullmatch(r"[a-z]{2}", b["code"]["value"]):
            langs.setdefault(iso, set()).add(b["code"]["value"])
    # The chosen item's own code first; else one from another item with the
    # same alpha-2 (NL: the kingdom item carries NLD).
    alpha3: dict[str, str] = {}
    for own in (True, False):
        for b in alpha3_rows:
            a3 = b["a3"]["value"]
            iso = by_qid.get(_qid(b["c"]["value"])) if own else b.get("iso", {}).get("value")
            if iso in items and iso not in alpha3 and re.fullmatch(r"[A-Z]{3}", a3):
                alpha3[iso] = a3
    mfa: dict[str, set] = {}
    for b in mfa_rows:
        if "end" in b or "url" not in b:
            continue
        mfa.setdefault(b["iso"]["value"], set()).add(b["url"]["value"])
    out = []
    for iso in sorted(items):
        v = items[iso]
        if "en" not in v["names"]:
            continue
        out.append({
            "iso2": iso,
            **({"iso3": alpha3[iso]} if iso in alpha3 else {}),
            "wikidata": v["qid"],
            "names": dict(sorted(v["names"].items())),
            "languages": sorted(langs.get(iso, [])),
            "officialLinks": https_first(mfa.get(iso, set()))[:3],
        })
    return {
        "schema": 1,
        "source": "Wikidata",
        "license": "CC0-1.0",
        "date": date,
        "countries": out,
    }


def main(argv=None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    c = Client()

    def q(query):
        return c.get_json(ENDPOINT, {"query": query, "format": "json"})["results"]["bindings"]

    data = build(q(COUNTRIES_QUERY), q(LANGUAGES_QUERY), q(MFA_QUERY), datetime.date.today().isoformat(),
                 q(ALPHA3_QUERY))
    p = pathlib.Path(a.out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    n = len(data["countries"])
    linked = sum(1 for x in data["countries"] if x["officialLinks"])
    print(f"{n} countries, {linked} with an official link → {p}")


if __name__ == "__main__":
    main()
