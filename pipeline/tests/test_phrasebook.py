from zadly_pipeline.phrasebook import parse_phrases

HTML = """
<h2>Basics<span class="mw-editsection">[edit]</span></h2>
<dl><dt>Hello.</dt><dd>Merhaba. (<i>mehr hah bah</i>)</dd>
<dt>I don't understand.</dt><dd>Anlamıyorum (<i>An-la-muh</i>), Anlamadım (<i>An la</i>)</dd>
<dt>Help!</dt><dd>مساعدة musaa`adah!</dd>
<dt>Help!</dt><dd>second variant ignored</dd>
<dt>Take me to _____, please.</dt><dd>Take me to _____, please.</dd>
<dt>I need a doctor.</dt><dd>doktor mixâham (<i>دکتر می‌خواهم</i>)</dd>
<dt>It's an emergency.</dt><dd>Je (<i>x</i>)</dd>
<dt>Where is the toilet?</dt><dd>Tuvalet nerede?<sup>[1]</sup></dd>
<dt>Unrelated</dt><dd>skip</dd></dl>
"""


def test_fixed_prompts_word_for_word():
    p = parse_phrases(HTML)
    assert p["hello"].text == "Merhaba." and p["hello"].pronunciation == "mehr hah bah"
    assert p["dont_understand"].text == "Anlamıyorum"
    assert p["dont_understand"].pronunciation == "An-la-muh"
    assert (p["help"].text, p["help"].pronunciation) == ("مساعدة", "musaa`adah!")
    assert p["doctor"].text == "دکتر می‌خواهم"  # transliteration first → swapped
    assert p["toilet"].text == "Tuvalet nerede?"
    assert "taxi_to" not in p  # untranslated row
    assert "emergency" not in p  # cut short
    assert len(p) == 5
