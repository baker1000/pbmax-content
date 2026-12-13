"""A few fixed phrases from English Wikivoyage phrasebooks (CC BY-SA 4.0).

Phrasebooks follow one template, so the English prompts are the same in
each: "Take me to _____, please.", "Help!", "I need a doctor." … Only these
are taken, word for word, with their pronunciation guide. The app uses them
on the address card (taxi) and the emergency screen; it labels each phrase
in the user's language itself, the phrase stays as the phrasebook gives it.
"""
from __future__ import annotations

import dataclasses
import html.parser
import re

from .http import Client
API_EN = "https://en.wikivoyage.org/w/api.php"

# key → accepted English prompts (compared without case, spaces, blanks'
# length and final punctuation).
PROMPTS: dict[str, list[str]] = {
    "hello": ["Hello."],
    "thanks": ["Thank you."],
    "dont_understand": ["I don't understand."],
    "toilet": ["Where is the toilet?"],
    "taxi_to": ["Take me to _____, please."],
    "help": ["Help!"],
    "emergency": ["It's an emergency."],
    "doctor": ["I need a doctor."],
    "police": ["Call the police!", "Police!"],
    "lost": ["I'm lost."],
}


def _norm(s: str) -> str:
    s = s.replace("’", "'").lower()
    s = re.sub(r"_+", "_", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s.rstrip(".!? ")


_LOOKUP = {_norm(p): key for key, ps in PROMPTS.items() for p in ps}


@dataclasses.dataclass
class Phrase:
    key: str
    prompt: str
    text: str
    pronunciation: str | None


class _DlParser(html.parser.HTMLParser):
    """Collects (dt, dd text, first italic run inside dd) triples."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.pairs: list[tuple[str, str, str | None]] = []
        self._in: str | None = None
        self._dt = ""
        self._dd = ""
        self._italic: str | None = None
        self._italic_closed = False
        self._i_depth = 0
        self._skip = 0

    def handle_starttag(self, tag, attrs):
        if tag in ("sup", "style"):
            self._skip += 1
        elif tag == "dt":
            self._in, self._dt = "dt", ""
        elif tag == "dd":
            self._in, self._dd, self._italic, self._italic_closed = "dd", "", None, False
        elif tag == "i" and self._in == "dd":
            self._i_depth += 1
            if self._italic is None:
                self._italic = ""

    def handle_endtag(self, tag):
        if tag in ("sup", "style") and self._skip:
            self._skip -= 1
        elif tag == "i" and self._i_depth:
            self._i_depth -= 1
            if not self._i_depth:
                self._italic_closed = True
        elif tag == "dd" and self._in == "dd":
            self.pairs.append((self._dt.strip(), self._dd.strip(), self._italic))
            self._in = None
        elif tag == "dt" and self._in == "dt":
            self._in = None

    def handle_data(self, data):
        if self._skip:
            return
        if self._in == "dt":
            self._dt += data
        elif self._in == "dd":
            self._dd += data
            if self._i_depth and self._italic is not None and not self._italic_closed:
                self._italic += data


def _first_alternative(dd: str, pron: str | None) -> tuple[str, str | None]:
    """The phrase as written and its pronunciation guide.

    "Anlamıyorum (An-la-…), Anlamadım (…)" → ("Anlamıyorum", "An-la-…");
    non-Latin scripts often put the transliteration right after the phrase:
    "مساعدة musaa`adah!" → ("مساعدة", "musaa`adah!").
    """
    text = re.sub(r"\s+", " ", dd).strip()
    if "(" in text and text.find("(") > 0:
        inner = re.match(r"[^(]*\(([^)]*)\)", text)
        text = text[:text.find("(")].strip()
        if not pron and inner:
            pron = inner.group(1)
    if text and not re.match(r"[A-Za-zÀ-ɏ]", text):
        m = re.match(r"^([^A-Za-z]*[^A-Za-z\s])\s+([A-Za-z].*)$", text)
        if m:
            text, pron = m.group(1).strip(), m.group(2).strip()
    text = text.strip().rstrip(",;")
    pron = re.sub(r"\s+", " ", pron).strip() if pron else None
    # Some phrasebooks (Persian) put the transliteration first.
    if pron and _latin_only(text) and _has_other_letters(pron):
        text, pron = pron, text
    return text, pron or None


def _latin_only(s: str) -> bool:
    return all(not c.isalpha() or c.isascii() or "À" <= c <= "ɏ" for c in s)


def _has_other_letters(s: str) -> bool:
    return any(c.isalpha() and not (c.isascii() or "À" <= c <= "ɏ") for c in s)


def parse_phrases(html_text: str) -> dict[str, Phrase]:
    p = _DlParser()
    p.feed(html_text)
    out: dict[str, Phrase] = {}
    for dt, dd, italic in p.pairs:
        key = _LOOKUP.get(_norm(dt))
        if not key or key in out or not dd:
            continue
        text, pron = _first_alternative(dd, italic)
        # Untranslated rows and fragments cut short by odd markup are skipped.
        if text and _norm(text) != _norm(dt) and len(text) >= 0.3 * len(dt):
            out[key] = Phrase(key, dt, text, pron)
    return out


@dataclasses.dataclass
class Phrasebook:
    language: str  # ISO 639-1 of the phrasebook's language, when known
    title: str
    revid: int
    timestamp: str
    phrases: dict[str, Phrase]

    @property
    def permalink(self) -> str:
        return f"https://en.wikivoyage.org/w/index.php?oldid={self.revid}"

    def to_json(self) -> dict:
        return {
            "schema": 1,
            "language": self.language,
            "source": "Wikivoyage",
            "article": self.title,
            "url": self.permalink,
            "license": "CC-BY-SA-4.0",
            "date": self.timestamp[:10],
            "phrases": {k: {"prompt": v.prompt, "text": v.text,
                            **({"pronunciation": v.pronunciation} if v.pronunciation else {})}
                        for k, v in self.phrases.items()},
        }


def fetch_phrasebook(client: Client, language_name: str, language: str) -> Phrasebook | None:
    """English Wikivoyage "<Language> phrasebook", or None if there is none."""
    title = f"{language_name} phrasebook"
    j = client.get_json(API_EN, {
        "action": "parse", "page": title, "prop": "text|revid", "redirects": 1,
        "format": "json", "formatversion": "2",
    })
    if "error" in j:
        return None
    parse = j["parse"]
    rev = client.get_json(API_EN, {
        "action": "query", "revids": parse["revid"], "prop": "revisions",
        "rvprop": "timestamp", "format": "json", "formatversion": "2",
    })
    ts = rev["query"]["pages"][0]["revisions"][0]["timestamp"]
    phrases = parse_phrases(parse["text"])
    if not phrases:
        return None
    return Phrasebook(language, parse["title"], parse["revid"], ts, phrases)
