from zadly_pipeline.translate import MAX_CHARS, MODELS, model_credit, split_sentences, tidy, translate_markdown


class Upper:
    """Stand-in translator: records calls and upper-cases."""

    def __init__(self):
        self.calls = []

    def translate_lines(self, lines, target):
        self.calls.append((list(lines), target))
        return [s.upper() for s in lines]


def test_sentence_split():
    assert split_sentences("Dial 112. Police come fast! Ok? yes.") == [
        "Dial 112.", "Police come fast!", "Ok? yes."]
    assert split_sentences("Costs approx. 5 TL.") == ["Costs approx. 5 TL."]  # lower-case after dot
    long = ", ".join(["word"] * 200)
    parts = split_sentences(long)
    assert all(len(p) <= MAX_CHARS for p in parts)
    assert ", ".join(parts).replace(",,", ",") .count("word") == 200


def test_markdown_structure_is_kept():
    text = "Intro one. Intro two.\n\n## Scams\n- Shoe trick.\n- Fake taxi. Be careful."
    t = Upper()
    out = translate_markdown(text, "ar", t)
    assert out == "INTRO ONE. INTRO TWO.\n\n## SCAMS\n- SHOE TRICK.\n- FAKE TAXI. BE CAREFUL."
    assert len(t.calls) == 1 and t.calls[0][1] == "ar"  # one batch for the section


def test_models_and_credits():
    assert set(MODELS) == {"ar", "tr", "de", "fr"}
    assert MODELS["ar"][1] == ">>ara<< "
    assert model_credit("fr") == "Helsinki-NLP/opus-mt-en-fr (Apache-2.0)"


def test_tidy_arabic_punctuation():
    assert tidy("ar", "مجانًا ، من أي هاتف ؛ حسنًا .") == "مجانًا، من أي هاتف؛ حسنًا."
    assert tidy("fr", "Attention : arnaque !") == "Attention : arnaque !"
