"""Wikivoyage country articles → plain-text sections.

Uses the MediaWiki Action API (`action=parse`) of each language edition, i.e.
the HTML Wikimedia renders itself, so templates (prices, units, listings,
warning boxes) come out as the text readers see. No scraping of web pages.

Licence: Wikivoyage text is CC BY-SA 4.0. Every section we output carries the
article URL, revision id and last-edit date for attribution.
"""
from __future__ import annotations

import dataclasses
import html
import re
from html.parser import HTMLParser

from .http import Client

# Canonical section keys we put into packs, in display order.
SECTION_KEYS = [
    "get_in", "get_around", "see", "buy", "eat", "sleep",
    "stay_safe", "stay_healthy", "respect", "connect",
]

# Level-2 headings per Wikivoyage edition (as seen in country articles,
# e.g. en:Egypt, de:Ägypten, fr:Égypte, tr:Türkiye). Unknown headings are
# ignored; a missing section is taken from English and machine-translated.
HEADINGS: dict[str, dict[str, list[str]]] = {
    "en": {
        "get_in": ["Get in"], "get_around": ["Get around"], "see": ["See"],
        "buy": ["Buy"], "eat": ["Eat"], "sleep": ["Sleep"],
        "stay_safe": ["Stay safe"], "stay_healthy": ["Stay healthy"],
        "respect": ["Respect"], "connect": ["Connect"],
    },
    "de": {
        "get_in": ["Anreise"], "get_around": ["Mobilität"],
        "see": ["Sehenswürdigkeiten"], "buy": ["Einkaufen"], "eat": ["Küche"],
        "sleep": ["Unterkunft"], "stay_safe": ["Sicherheit"],
        "stay_healthy": ["Gesundheit"], "respect": ["Regeln und Respekt", "Respekt"],
        "connect": ["Post und Telekommunikation"],
    },
    "fr": {
        "get_in": ["Aller"], "get_around": ["Circuler"], "see": ["Voir"],
        "buy": ["Acheter"], "eat": ["Manger"], "sleep": ["Se loger"],
        "stay_safe": ["Sécurité"], "stay_healthy": ["Santé"],
        "respect": ["Respecter"], "connect": ["Communiquer"],
    },
    "tr": {
        "eat": ["Yiyin"],
    },
}

# A native section shorter than this is treated as missing (stub editions).
MIN_SECTION_CHARS = 200

_SKIP_TAGS = {"style", "script", "figure", "sup", "img", "noscript", "audio", "video"}
_SKIP_CLASSES = {
    "mw-editsection", "noprint", "navbox", "metadata", "thumb", "mw-empty-elt",
    "reference", "references", "mw-kartographer-maplink", "mw-kartographer-map",
    "pagebanner", "wpb-banner", "mw-references-wrap",
}
_BLOCK = {"p", "li", "dd", "dt", "td", "th", "h3", "h4", "h5", "div", "tr", "caption", "blockquote"}
_VOID = {"br", "hr", "img", "link", "meta", "input", "wbr", "source", "col", "area", "base"}


@dataclasses.dataclass
class Section:
    key: str
    heading: str
    text: str  # light markdown: "## sub-heading", "- list item", paragraphs


@dataclasses.dataclass
class Article:
    lang: str
    title: str
    revid: int
    timestamp: str  # ISO 8601 of the last edit
    sections: dict[str, Section]

    @property
    def url(self) -> str:
        return f"https://{self.lang}.wikivoyage.org/wiki/{self.title.replace(' ', '_')}"

    @property
    def permalink(self) -> str:
        return f"https://{self.lang}.wikivoyage.org/w/index.php?oldid={self.revid}"


class _SectionParser(HTMLParser):
    """Splits article HTML at <h2> and turns each part into text blocks."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.sections: list[tuple[str, list[tuple[str, str]]]] = []
        self._skip_depth = 0
        self._stack: list[tuple[str, bool]] = []  # (tag, starts skip)
        self._in_h2 = False
        self._h2 = ""
        self._block_kind: str | None = None
        self._buf: list[str] = []

    # -- helpers
    def _flush(self) -> None:
        text = re.sub(r"\s+", " ", "".join(self._buf)).strip()
        self._buf = []
        if text and self.sections:
            self.sections[-1][1].append((self._block_kind or "p", text))

    def handle_starttag(self, tag, attrs):
        if tag in _VOID:
            if tag == "br" and not self._skip_depth:
                self._buf.append(" ")
            return
        classes = set((dict(attrs).get("class") or "").split())
        skip = tag in _SKIP_TAGS or bool(classes & _SKIP_CLASSES)
        self._stack.append((tag, skip))
        if skip:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "h2":
            self._flush()
            self._in_h2, self._h2 = True, ""
        elif tag in _BLOCK:
            self._flush()
            self._block_kind = {"li": "li", "dd": "li", "h3": "h3", "h4": "h3", "h5": "h3"}.get(tag, "p")

    def handle_endtag(self, tag):
        if tag in _VOID:
            return
        # Pop to the matching tag (HTML from MediaWiki is well-formed).
        while self._stack:
            t, skip = self._stack.pop()
            if skip:
                self._skip_depth -= 1
            if t == tag:
                break
        if self._skip_depth:
            return
        if tag == "h2" and self._in_h2:
            self._in_h2 = False
            self.sections.append((self._h2.strip(), []))
        elif tag in _BLOCK:
            self._flush()
            self._block_kind = None

    def handle_data(self, data):
        if self._skip_depth:
            return
        if self._in_h2:
            self._h2 += data
        else:
            self._buf.append(data)

    def close(self):
        super().close()
        self._flush()


def html_to_sections(article_html: str) -> list[tuple[str, str]]:
    """(level-2 heading, text) pairs in article order."""
    p = _SectionParser()
    p.feed(article_html)
    p.close()
    out = []
    for heading, blocks in p.sections:
        lines: list[str] = []
        for kind, text in blocks:
            if kind == "h3":
                lines.append(f"\n## {text}")
            elif kind == "li":
                lines.append(f"- {text}")
            else:
                lines.append(f"\n{text}")
        out.append((html.unescape(heading), "\n".join(lines).strip()))
    return out


def pick_sections(lang: str, pairs: list[tuple[str, str]]) -> dict[str, Section]:
    """Maps headings of edition [lang] to canonical keys; drops stubs."""
    wanted = HEADINGS.get(lang, {})
    by_heading = {h.casefold(): (h, t) for h, t in pairs}
    out: dict[str, Section] = {}
    for key in SECTION_KEYS:
        for name in wanted.get(key, []):
            hit = by_heading.get(name.casefold())
            if hit and len(hit[1]) >= MIN_SECTION_CHARS:
                out[key] = Section(key, hit[0], hit[1])
                break
    return out


def fetch_article(client: Client, lang: str, title: str) -> Article | None:
    """Downloads and splits one article; None if the page does not exist."""
    api = f"https://{lang}.wikivoyage.org/w/api.php"
    parsed = client.get_json(api, {
        "action": "parse", "page": title, "prop": "text|revid", "redirects": "1",
        "disableeditsection": "1", "disablelimitreport": "1", "disabletoc": "1",
        "format": "json", "formatversion": "2", "maxlag": "5",
    })
    if "error" in parsed:
        if parsed["error"].get("code") == "missingtitle":
            return None
        raise RuntimeError(f"{lang}:{title}: {parsed['error']}")
    p = parsed["parse"]
    revs = client.get_json(api, {
        "action": "query", "prop": "revisions", "revids": str(p["revid"]),
        "rvprop": "timestamp", "format": "json", "formatversion": "2", "maxlag": "5",
    })
    ts = revs["query"]["pages"][0]["revisions"][0]["timestamp"]
    sections = pick_sections(lang, html_to_sections(p["text"]))
    return Article(lang, p["title"], int(p["revid"]), ts, sections)
