"""Build-time machine translation from English with OPUS-MT (Helsinki-NLP).

Used only for sections a language edition of Wikivoyage does not have (and
for Arabic, which has no Wikivoyage edition). Every translated section is
marked as machine-translated in the pack.

Model licences (Hugging Face model cards, checked Dec 2026):
  ar  Helsinki-NLP/opus-mt-tc-big-en-ar  CC BY 4.0   (needs ">>ara<<")
  tr  Helsinki-NLP/opus-mt-tc-big-en-tr  CC BY 4.0
  de  Helsinki-NLP/opus-mt-en-de         CC BY 4.0
  fr  Helsinki-NLP/opus-mt-en-fr         Apache-2.0
The translated text stays CC BY-SA 4.0 (it adapts Wikivoyage text).
"""
from __future__ import annotations

import re
from typing import Protocol

MODELS = {
    "ar": ("Helsinki-NLP/opus-mt-tc-big-en-ar", ">>ara<< ", "CC BY 4.0"),
    "tr": ("Helsinki-NLP/opus-mt-tc-big-en-tr", "", "CC BY 4.0"),
    "de": ("Helsinki-NLP/opus-mt-en-de", "", "CC BY 4.0"),
    "fr": ("Helsinki-NLP/opus-mt-en-fr", "", "Apache-2.0"),
}

_SENTENCE = re.compile(r"(?<=[.!?])\s+(?=[A-Z\"'(“])")
MAX_CHARS = 400  # per model input; longer sentences are split at commas


class Translator(Protocol):
    def translate_lines(self, lines: list[str], target: str) -> list[str]: ...


def split_sentences(text: str) -> list[str]:
    out: list[str] = []
    for s in _SENTENCE.split(text.strip()):
        while len(s) > MAX_CHARS:
            cut = s.rfind(", ", 0, MAX_CHARS)
            cut = cut + 1 if cut > 0 else MAX_CHARS
            out.append(s[:cut].strip())
            s = s[cut:].strip()
        if s:
            out.append(s)
    return out


def tidy(target: str, s: str) -> str:
    """Fixes spacing the models add before punctuation ("مجانًا ، و" → "مجانًا، و";
    French keeps its spaces before : ; ! ?)."""
    if target == "ar":
        s = re.sub(r"\s+([،؛؟!.:])", r"\1", s)
    return s.strip()


def translate_markdown(text: str, target: str, tr: Translator) -> str:
    """Translates the light markdown of a section line by line, keeping
    "## " headings, "- " list items and blank lines."""
    units: list[str] = []  # sentences to translate, in order
    plan: list[tuple[str, int, int] | str] = []  # (prefix, start, end) or a literal line
    for line in text.split("\n"):
        if not line.strip():
            plan.append("")
            continue
        prefix = ""
        body = line
        for p in ("## ", "- "):
            if line.startswith(p):
                prefix, body = p, line[len(p):]
                break
        sents = split_sentences(body)
        plan.append((prefix, len(units), len(units) + len(sents)))
        units.extend(sents)
    done = tr.translate_lines(units, target) if units else []
    out = []
    for item in plan:
        if isinstance(item, str):
            out.append(item)
        else:
            prefix, a, b = item
            out.append(prefix + " ".join(done[a:b]))
    return "\n".join(out)


class OpusMt:
    """OPUS-MT through Hugging Face transformers (CPU is fine for a weekly
    build). Imported lazily: only the build machine needs torch."""

    def __init__(self, batch_size: int = 16) -> None:
        self.batch_size = batch_size
        self._loaded: dict[str, tuple] = {}

    def _model(self, target: str):
        if target not in self._loaded:
            from transformers import MarianMTModel, MarianTokenizer  # noqa: PLC0415

            name = MODELS[target][0]
            self._loaded[target] = (MarianTokenizer.from_pretrained(name),
                                    MarianMTModel.from_pretrained(name).eval())
        return self._loaded[target]

    def translate_lines(self, lines: list[str], target: str) -> list[str]:
        import torch  # noqa: PLC0415

        tok, model = self._model(target)
        prefix = MODELS[target][1]
        out: list[str] = []
        for i in range(0, len(lines), self.batch_size):
            batch = [prefix + s for s in lines[i:i + self.batch_size]]
            enc = tok(batch, return_tensors="pt", padding=True, truncation=True, max_length=512)
            with torch.no_grad():
                gen = model.generate(**enc, num_beams=4, max_new_tokens=512)
            out.extend(tidy(target, t) for t in tok.batch_decode(gen, skip_special_tokens=True))
        return out


def model_credit(target: str) -> str:
    name, _, lic = MODELS[target]
    return f"{name} ({lic})"
