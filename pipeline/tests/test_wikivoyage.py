from zadly_pipeline.wikivoyage import MIN_SECTION_CHARS, html_to_sections, pick_sections

LONG = "Long enough text. " * 20

# Mirrors the structure of MediaWiki's rendered article HTML.
HTML = f"""
<div class="mw-parser-output">
<p>Intro before the first heading is ignored.</p>
<div class="mw-heading mw-heading2"><h2 id="Stay_safe">Stay safe</h2><span class="mw-editsection">[edit]</span></div>
<style>.x{{color:red}}</style>
<div class="pp_cautionbox"><table><tbody><tr>
<td><span typeof="mw:File"><img alt="Caution" src="x.png"></span></td>
<td><b>Note:</b> Do not travel within 10&#160;km of the border.</td>
</tr></tbody></table></div>
<p>Dial <b>112</b> for all emergencies.<sup class="reference"><a href="#c1">[1]</a></sup></p>
<figure class="mw-default-size"><img src="y.jpg"><figcaption>A photo caption</figcaption></figure>
<div class="mw-heading mw-heading3"><h3 id="Scams">Scams</h3></div>
<ul><li>Shoe-shine trick: a brush is dropped.</li><li>Fake <a href="/wiki/Taxi">taxi</a> meters.</li></ul>
<p>{LONG}</p>
<div class="mw-heading mw-heading2"><h2 id="Respect">Respect</h2></div>
<p>Too short.</p>
<div class="mw-heading mw-heading2"><h2 id="Eat">Eat</h2></div>
<p>Kebab costs about <span class="currency">₺250</span>.<br>Halal food is common.</p>
<p>{LONG}</p>
</div>
"""


def test_splits_at_h2_and_cleans_markup():
    pairs = html_to_sections(HTML)
    assert [h for h, _ in pairs] == ["Stay safe", "Respect", "Eat"]
    safe = dict(pairs)["Stay safe"]
    assert "Note: Do not travel within 10 km of the border." in safe  # caution box kept; nbsp → space
    assert "Dial 112 for all emergencies." in safe
    assert "[1]" not in safe and "[edit]" not in safe  # references, edit links
    assert "color:red" not in safe and "caption" not in safe  # styles, figures
    assert "## Scams" in safe
    assert "- Shoe-shine trick: a brush is dropped." in safe
    assert "- Fake taxi meters." in safe


def test_br_becomes_space_and_entities_decoded():
    eat = dict(html_to_sections(HTML))["Eat"]
    assert "Kebab costs about ₺250. Halal food is common." in eat


def test_pick_sections_maps_headings_and_drops_stubs():
    secs = pick_sections("en", html_to_sections(HTML))
    assert set(secs) == {"stay_safe", "eat"}  # "Respect" is a stub
    assert secs["stay_safe"].heading == "Stay safe"
    assert len(secs["eat"].text) >= MIN_SECTION_CHARS


def test_headings_of_other_editions():
    html = f'<h2>Sicherheit</h2><p>{LONG}</p><h2>Regeln und Respekt</h2><p>{LONG}</p>'
    assert set(pick_sections("de", html_to_sections(html))) == {"stay_safe", "respect"}
    html = f'<h2>Sécurité</h2><p>{LONG}</p>'
    assert set(pick_sections("fr", html_to_sections(html))) == {"stay_safe"}
    # An edition without a heading map yields nothing (→ machine translation).
    assert pick_sections("ar", html_to_sections(html)) == {}
