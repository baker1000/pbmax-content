from zadly_pipeline.visa import clean_notes, map_status, parse_table, rows_to_rules, stay_days

HTML = """
<p>Intro</p>
<table class="wikitable sortable sticky-header"><tbody>
<tr><th>Country</th><th>Visa requirement</th><th>Allowed stay</th><th>Notes (excluding departure fees)</th></tr>
<tr><td><span class="flagicon"><img src="f.png"></span> <a href="/wiki/Albania" title="Albania">Albania</a></td>
<td class="table-yes2">eVisa<sup class="reference"><a href="#c1">[1]</a></sup></td><td></td>
<td><ul><li>Not required for holders of a Schengen residence permit.<sup class="reference">[2]</sup></li>
<li>Second note.</li></ul></td></tr>
<tr><td><a href="/wiki/Malaysia" title="Malaysia">Malaysia</a></td><td>Visa not required</td><td>90 days</td><td></td></tr>
<tr><td><a href="/wiki/Turkey" title="Turkey">Turkey</a></td><td>Visa required</td><td>3&#160;months</td>
<td><table><tr><td>nested</td><td>table</td><td>ignored</td></tr></table>Note after nested.</td></tr>
<tr><td><a href="/wiki/Atlantis" title="Atlantis">Atlantis</a></td><td>Visa required</td><td></td><td></td></tr>
<tr><td><a href="/wiki/Seychelles" title="Seychelles">Seychelles</a></td><td>Electronic Border System</td><td>3 months</td><td></td></tr>
<tr><td><a href="/wiki/Syria" title="Syria">Syria</a></td><td>Freedom of movement</td><td></td><td></td></tr>
</tbody></table>
<table class="wikitable"><tr><th>Territory</th><th>Visa requirement</th><th>Stay</th></tr>
<tr><td><a title="Elsewhere">Elsewhere</a></td><td>Visa required</td><td></td></tr></table>
"""

ISO = {"Albania": "AL", "Malaysia": "MY", "Turkey": "TR", "Seychelles": "SC", "Syria": "SY"}


def test_status_mapping():
    assert map_status("Visa not required") == "visaFree"
    assert map_status("Freedom of movement") == "visaFree"
    assert map_status("eVisa / Visa on arrival") == "visaOnArrival"
    assert map_status("Electronic Travel Authorisation") == "eta"
    assert map_status("eTA") == "eta"
    assert map_status("eVisa") == "eVisa"
    assert map_status("Online Visa") == "eVisa"
    assert map_status("Visa required") == "visaRequired"
    assert map_status("Admission refused") == "noAdmission"
    assert map_status("Electronic Border System") == "unknown"
    assert map_status("Visa Waiver Program") == "unknown"


def test_days_only_when_stated_in_days():
    assert stay_days("90 days") == 90
    assert stay_days("1 day") == 1
    assert stay_days("3 months") is None
    assert stay_days("") is None


def test_first_table_rows_without_references():
    rows = parse_table(HTML)
    assert [link for link, _ in rows] == ["Albania", "Malaysia", "Turkey", "Atlantis", "Seychelles", "Syria"]
    al = rows[0][1]
    assert al[1] == "eVisa"
    assert "[2]" not in al[3] and "Schengen residence permit." in al[3]
    assert rows[2][1][3] == "Note after nested."


def test_rules():
    rules = rows_to_rules(parse_table(HTML), ISO, "SY")
    by = {r["to"]: r for r in rules}
    assert list(by) == ["AL", "MY", "SC", "TR"]  # sorted; own country and unknown links dropped
    assert by["AL"] == {"to": "AL", "status": "eVisa", "requirement": "eVisa",
                        "notes": "• Not required for holders of a Schengen residence permit.\n• Second note."}
    assert by["MY"]["days"] == 90 and by["MY"]["stay"] == "90 days"
    assert "days" not in by["TR"] and by["TR"]["stay"] == "3 months"
    assert by["SC"]["status"] == "unknown" and by["SC"]["requirement"] == "Electronic Border System"


def test_clean_notes():
    assert clean_notes("Visa Exemptions:\n\n- Holders of\n\n\n-\n- More") == "Visa Exemptions:\n• Holders of\n• More"
