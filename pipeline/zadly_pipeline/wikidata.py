"""Country facts from Wikidata (CC0) via the Wikidata Query Service.

Facts: currency (+ ISO 4217 code), plug types, mains voltage and frequency,
UTC offsets, driving side, emergency numbers with their purpose, official
languages, calling code, capital; plus the country's name and its Wikivoyage
article titles in every pack language. Nothing is filled in by hand: a fact
Wikidata does not have is simply absent.
"""
from __future__ import annotations

import dataclasses
import re

from .http import Client

ENDPOINT = "https://query.wikidata.org/sparql"
LANGS = ["ar", "de", "en", "fr", "tr"]

_PROPS = {
    "P38": "currency", "P2853": "plug", "P2884": "voltage", "P2144": "frequency",
    "P421": "timezone", "P1622": "driving_side", "P37": "language",
    "P474": "calling_code", "P36": "capital",
}

Labels = dict  # lang → text


@dataclasses.dataclass
class EmergencyNumber:
    number: str
    uses: list[Labels]


@dataclasses.dataclass
class CountryFacts:
    iso2: str
    qid: str
    modified: str  # ISO date of the item's last edit
    names: Labels
    wikivoyage: dict[str, str]  # lang → article title
    currency: list[tuple[str, Labels]]  # (ISO 4217 code or "", labels)
    plugs: list[Labels]
    voltage: list[str]
    frequency: list[str]
    utc_offsets: list[str]
    iana_zones: list[str]  # e.g. "Europe/London", used when no UTC offset is given
    driving_side: list[Labels]
    emergency: list[EmergencyNumber]
    languages: list[Labels]
    calling_codes: list[str]
    capital: list[Labels]

    @property
    def url(self) -> str:
        return f"https://www.wikidata.org/wiki/{self.qid}"


def facts_query(iso2: str) -> str:
    if not re.fullmatch(r"[A-Z]{2}", iso2):
        raise ValueError(f"bad ISO code {iso2!r}")
    props = " ".join(f"wdt:{p}" for p in _PROPS)
    sites = " ".join(f"<https://{l}.wikivoyage.org/>" for l in LANGS)
    return f"""
SELECT ?c ?mod ?kind ?p ?v ?code ?use ?site ?title WHERE {{
  ?c wdt:P297 "{iso2}"; schema:dateModified ?mod.
  {{ VALUES ?p {{ {props} }} ?c ?p ?v. OPTIONAL {{ ?v wdt:P498 ?code }} BIND("prop" AS ?kind) }}
  UNION {{ ?c p:P2852 ?st. ?st ps:P2852 ?v. OPTIONAL {{ ?st pq:P366 ?use }} BIND("emergency" AS ?kind) }}
  UNION {{ VALUES ?site {{ {sites} }} ?a schema:about ?c; schema:isPartOf ?site; schema:name ?title. BIND("site" AS ?kind) }}
}}"""


def labels_query(qids: list[str]) -> str:
    values = " ".join(f"wd:{q}" for q in sorted(set(qids)))
    langs = ", ".join(f'"{l}"' for l in LANGS)
    return f"""
SELECT ?item ?label WHERE {{
  VALUES ?item {{ {values} }}
  ?item rdfs:label ?label. FILTER(LANG(?label) IN ({langs}))
}}"""


def _qid(uri: str) -> str | None:
    m = re.search(r"/entity/(Q\d+)$", uri)
    return m.group(1) if m else None


def parse_labels(bindings: list[dict]) -> dict[str, Labels]:
    out: dict[str, Labels] = {}
    for b in bindings:
        q = _qid(b["item"]["value"])
        lab = b["label"]
        if q:
            out.setdefault(q, {})[lab.get("xml:lang", "")] = lab["value"]
    return out


def parse_facts(iso2: str, bindings: list[dict], labels: dict[str, Labels]) -> CountryFacts:
    """Builds CountryFacts from the bindings of [facts_query] and the labels
    of every item it references."""
    if not bindings:
        raise LookupError(f"no Wikidata item with ISO 3166-1 code {iso2}")
    qids = {_qid(b["c"]["value"]) for b in bindings}
    if len(qids) != 1:
        raise LookupError(f"{iso2}: ambiguous Wikidata items {sorted(qids)}")
    qid = qids.pop()

    def lab(uri: str) -> Labels:
        q = _qid(uri)
        return labels.get(q, {}) if q else {"en": uri}

    def literal_or_label(v: dict) -> str:
        if v["type"] == "uri":
            return lab(v["value"]).get("en", "")
        return v["value"]

    f = CountryFacts(
        iso2=iso2, qid=qid, modified=bindings[0]["mod"]["value"][:10],
        names=labels.get(qid, {}), wikivoyage={}, currency=[], plugs=[], voltage=[],
        frequency=[], utc_offsets=[], iana_zones=[], driving_side=[], emergency=[], languages=[],
        calling_codes=[], capital=[],
    )
    seen: set[tuple] = set()
    numbers: dict[str, EmergencyNumber] = {}
    for b in bindings:
        kind = b["kind"]["value"]
        if kind == "site":
            lang = re.match(r"https://(\w+)\.wikivoyage", b["site"]["value"]).group(1)
            f.wikivoyage[lang] = b["title"]["value"]
            continue
        v = b["v"]
        if kind == "emergency":
            number = literal_or_label(v)
            if not number:
                continue
            e = numbers.setdefault(number, EmergencyNumber(number, []))
            use = b.get("use")
            if use and lab(use["value"]) not in e.uses:
                e.uses.append(lab(use["value"]))
            continue
        prop = _PROPS[b["p"]["value"].rsplit("/", 1)[-1]]
        key = (prop, v["value"])
        if key in seen:
            continue
        seen.add(key)
        if prop == "currency":
            f.currency.append((b.get("code", {}).get("value", ""), lab(v["value"])))
        elif prop == "plug":
            f.plugs.append(lab(v["value"]))
        elif prop == "voltage":
            f.voltage.append(literal_or_label(v))
        elif prop == "frequency":
            f.frequency.append(literal_or_label(v))
        elif prop == "timezone":
            name = literal_or_label(v)
            if re.fullmatch(r"UTC[+−-]\d{2}:\d{2}|UTC", name):
                f.utc_offsets.append(name.replace("−", "-"))
            elif re.fullmatch(r"[A-Z][A-Za-z_]+(/[A-Za-z_+-]+)+", name):
                f.iana_zones.append(name)
        elif prop == "driving_side":
            f.driving_side.append(lab(v["value"]))
        elif prop == "language":
            f.languages.append(lab(v["value"]))
        elif prop == "calling_code":
            f.calling_codes.append(literal_or_label(v))
        elif prop == "capital":
            f.capital.append(lab(v["value"]))
    f.emergency = sorted(numbers.values(), key=lambda e: (len(e.number), e.number))
    f.utc_offsets.sort()
    f.iana_zones.sort()
    return f


def referenced_items(bindings: list[dict]) -> list[str]:
    out = []
    for b in bindings:
        for k in ("c", "v", "use"):
            if k in b and b[k]["type"] == "uri":
                q = _qid(b[k]["value"])
                if q:
                    out.append(q)
    return out


def fetch_facts(client: Client, iso2: str) -> CountryFacts:
    data = client.get_json(ENDPOINT, {"query": facts_query(iso2), "format": "json"})
    bindings = data["results"]["bindings"]
    refs = referenced_items(bindings)
    labels = {}
    if refs:
        lab = client.get_json(ENDPOINT, {"query": labels_query(refs), "format": "json"})
        labels = parse_labels(lab["results"]["bindings"])
    return parse_facts(iso2, bindings, labels)
