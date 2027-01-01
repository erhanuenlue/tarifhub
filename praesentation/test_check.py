"""Tests of check.py on a small deck in a temporary folder. Run: python3 -m pytest -q praesentation/test_check.py"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check

SLIDES = """<!DOCTYPE html><html lang="de"><head><title>T</title><style>.a{width:12px}</style></head><body>
<section class="slide" id="folie-1" data-nr="1" data-zeit="0:00-2:00" data-arc42="10">
<h2>Suche</h2><p>Bei 73 von 76 Fragen, am 25.&nbsp;Dezember.</p>
<svg viewBox="0 0 1280 456" role="img" aria-label="73 von 76"><g class="skala" data-null="100" data-voll="860" data-max="76">
<rect class="balken" data-beleg="s1" data-wert="73" x="100" y="10" width="730" height="20"/><line data-beleg="s1" data-wert="38" x1="480" x2="480" y1="0" y2="40"/><circle data-beleg="s1" data-wert="76" cx="860" cy="15" r="3"/>
<text x="900" y="27">Suche eins</text><text x="900" y="207">Suche zwei 38</text>
<rect class="balken" data-beleg="t1" data-wert="38" x="100" y="190" width="380" height="20"/></g>
<g class="punkte" data-beleg="s1" data-form="punkt" data-lage="10 10 20 12 12 5"><!-- gen:punkte:s1 --><!-- /gen --></g>
<g class="punkte" data-beleg="r1" data-form="zehner" data-lage="10 100 20 8 8"><!-- gen:punkte:r1 --><!-- /gen --></g>
<g class="punkte" data-beleg="r2" data-form="strich" data-lage="10 200 2 20 20 16 8"><!-- gen:punkte:r2 --><!-- /gen --></g>
</svg><p>Runde A: 1 von 2 und 1 von 1</p>
<footer><span>TarifHub</span><!-- gen:arc42 --><!-- /gen --><span class="nr">1 / 2</span></footer></section>
<section class="slide" id="folie-2" data-nr="2" data-zeit="2:00-11:45" data-arc42="">
<h2>Code</h2><img src="bilder/a.png" alt="Bild"><pre data-beleg="c2">a = 1
…
c = 3</pre><p class="ort"><!-- gen:code:c2 --><!-- /gen --></p><footer><!-- gen:journey --><!-- /gen --><span class="nr">2 / 2</span></footer></section>
<section class="slide" id="folie-A1" data-nr="A1" data-zeit="" data-arc42=""><h2>Hilfsmittel</h2>
<div><!-- gen:tools --><!-- /gen --></div><footer><span class="nr">A1</span></footer></section>
</body></html>
"""
SCRIPT = """# Drehbuch

## Folie 1 · 0:00 bis 2:00 · Suche

> Bei 73 Fragen war alles da.

## Folie 2 · 2:00 bis 11:45 · Code

### Schritt 1 · 2:00 bis 5:00 · Anfang

### Schritt 2 · 5:00 bis 11:45 · Schluss

> Das zeige ich.
"""
QUESTIONS = """# Fragen

## F1 · Wie gut?

Bei 73 von 76.

Quelle: docs/e.md
"""
README = """## Declaration of AI use

| Tool | Model ID | Purpose | Where |
|---|---|---|---|
| Claude Code (Anthropic) | `claude-x-1` until May, `claude-x-2` since (`.claude/settings.json`) | wrote code | all |
| Eraser | the service's own | drew | - |

## Project structure
| Other | Model ID |
|---|---|
| no | `not-1` |
"""
# a stand-in for the copy tool: the real patterns are joined there and spelled nowhere here
WORDS = "def names_course(t):\n    return 'oldname' in t\n\ndef tool_hits(t):\n    return [i for i in [t.find('boxtool')] if i >= 0]\n"


def verdict(ok):
    return {"korrekt": "ja", "vollstaendig": "ja" if ok else "teilweise", "brauchbar": "ja"}


ROUNDS = [{"a": verdict(True), "b": verdict(False)}, {"a": verdict(True), "b": verdict(True), "c": verdict(True)}, {"c": verdict(True)}]


def write(root: Path, rel: str, text: str) -> None:
    (root / rel).parent.mkdir(parents=True, exist_ok=True)
    (root / rel).write_text(text, encoding="utf-8")


@pytest.fixture
def deck(tmp_path):
    write(tmp_path, "docs/e.md", "x\nToday's search: 73 of 76 questions.\n")
    write(tmp_path, "tools/a.py", "a = 1\nb = 2\nc  =  3\n")
    write(tmp_path, "tools/ffhs_copy.py", WORDS)
    write(tmp_path, "README.md", README)
    write(tmp_path, "praesentation/folien.html", SLIDES)
    write(tmp_path, "praesentation/drehbuch.md", SCRIPT)
    write(tmp_path, "praesentation/fragenliste.md", QUESTIONS)
    source = {"path": "docs/e.md", "line": 2, "quote": "73 of 76 questions", "sha256": check.sha(tmp_path / "docs/e.md")}
    for n, answers in enumerate(ROUNDS, 1):
        write(tmp_path, f"docs/r/round-{n}/export.json", json.dumps({"answers": answers}))
    write(tmp_path, "praesentation/bilder/a.png", "a picture")
    code = {"path": "tools/a.py", "line": 1, "end": 3, "quote": "a = 1\n…\nc = 3", "sha256": check.sha(tmp_path / "tools/a.py")}
    ledger = {
        "allow": {"1": ["25. Dezember"]},
        "entries": [
            {"id": "s1", "slide": "1", "text": "73 von 76 Fragen", "dots": [73, 76], "bar": {"values": ["73", "38", "76"], "most": "76", "label": "Suche eins"}, "derived": {"38": "the half of 76"}, "sources": [source], "reread_after": "freeze"},
            {"id": "t1", "slide": "1", "text": "Suche zwei 38", "bar": {"values": ["38"], "most": "76", "label": "Suche zwei"}, "derived": {"38": "the half of 76"}, "sources": [dict(source)], "reread_after": "freeze"},
            {"id": "r1", "slide": "1", "text": "1 von 2", "dots": [1, 2], "round": [1, "alt", "docs/r"], "derived": {"1": "x", "2": "x"}, "sources": [dict(source)], "reread_after": "freeze"},
            {"id": "r2", "slide": "1", "text": "1 von 1", "dots": [1, 1], "round": [2, "neu", "docs/r"], "derived": {"1": "x"}, "sources": [dict(source)], "reread_after": "freeze"},
            {"id": "b2", "slide": "2", "picture": "bilder/a.png", "picture_sha256": check.sha(tmp_path / "praesentation/bilder/a.png"), "shows": "73", "sources": [dict(source)], "reread_after": "freeze"},
            {"id": "c2", "slide": "2", "kind": "code", "sources": [code], "reread_after": "freeze"},
            {"id": "f1", "slide": "F1", "sources": [dict(source)], "reread_after": "freeze"},
        ],
    }
    write(tmp_path, "praesentation/belege.json", json.dumps(ledger, ensure_ascii=False))
    check.renew(tmp_path)
    return tmp_path


def run(root, *args):
    return check.main([*args, "--root", str(root)])


def change(root, rel, old, new):
    path = root / rel
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def ledger(root):
    return json.loads((root / "praesentation/belege.json").read_text(encoding="utf-8"))


def test_a_sound_deck_passes_and_prints_the_allow_list(deck, capsys):
    assert run(deck) == 0
    assert "25. Dezember" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("rel", "old", "new", "message"),
    [
        ("praesentation/belege.json", '"73 von 76 Fragen"', '"74 von 76 Fragen"', "s1"),
        ("praesentation/belege.json", '"73 of 76 questions"', '"74 of 76 questions"', "docs/e.md:2"),
        ("praesentation/folien.html", "<h2>Suche</h2>", "<h2>Suche 41</h2>", "41"),
        ("praesentation/folien.html", "<h2>Hilfsmittel</h2>", "<h2>Hilfsmittel 8</h2>", "8"),
        ("praesentation/folien.html", "Bei 73 von 76", "Bei 173 von 76", "173"),
        ("praesentation/folien.html", 'data-wert="73"', 'data-wert="75"', "75"),
        ("praesentation/folien.html", 'data-max="76"', 'data-max="70"', "70"),
        ("praesentation/folien.html", 'width="730"', 'width="700"', "s1"),
        ("praesentation/folien.html", 'x="100" y="10"', 'x="120" y="10"', "s1"),
        ("praesentation/folien.html", 'x1="480" x2="480"', 'x1="500" x2="500"', "s1"),
        ("praesentation/folien.html", 'cx="860"', 'cx="800"', "s1"),
        ("praesentation/folien.html", '<rect class="balken" data-beleg="s1"', '<rect class="balken" transform="scale(2)" data-beleg="s1"', "transform"),
        ("praesentation/folien.html", '<rect class="balken" data-beleg="s1" data-wert="73"', '<rect class="balken"', "bar"),
        # another number of the same source line, drawn at the right length for it
        ("praesentation/folien.html", 'data-wert="73" x="100" y="10" width="730"', 'data-wert="76" x="100" y="10" width="760"', "s1"),
        ("praesentation/folien.html", 'data-wert="38" x="100" y="190"', 'data-wert="38" x="100" y="40"', "t1"),
        ("praesentation/folien.html", '<g class="skala"', '<g class="skala" transform="translate(70 0)"', "transform"),
        ("praesentation/folien.html", '<svg viewBox', '<svg style="transform: scale(2)" viewBox', "transform"),
        ("praesentation/folien.html", '<!-- gen:punkte:s1 -->', '<circle cx="1" cy="1" r="5"/><!-- gen:punkte:s1 -->', "s1"),
        ("praesentation/folien.html", '<!-- gen:punkte:s1 -->', '<path d="M0 0h9"/><!-- gen:punkte:s1 -->', "s1"),
        ("praesentation/folien.html", '<pre data-beleg="c2">', '<pre data-beleg="c2">b = 92</pre><pre data-beleg="c2">', "c2"),
        ("praesentation/folien.html", 'aria-label="73 von 76"', 'aria-label="38 von 76"', "38 von 76"),
        ("praesentation/folien.html", '<circle class="voll"', '<circle class="leer"', "s1"),
        ("praesentation/folien.html", '<circle class="leer"', '<g class="x"', "s1"),
        ("praesentation/belege.json", '"dots": [73, 76]', '"dots": [72, 76]', "s1"),
        ("praesentation/belege.json", '"dots": [73, 76]', '"dots": [38, 76]', "s1"),
        ("docs/r/round-1/export.json", '"brauchbar": "ja"', '"brauchbar": "nein"', "r1"),
        ("praesentation/folien.html", 'aria-label="73 von 76"', 'aria-label="92 von 76"', "92"),
        ("praesentation/folien.html", "<span>TarifHub</span>", "<span>TarifHub 92 von 100</span>", "92"),
        ("praesentation/folien.html", "1 / 2</span>", "3 / 2</span>", "3 / 2"),
        ("praesentation/folien.html", '<pre data-beleg="c2">', '<pre data-beleg="neu">b = 92</pre><pre data-beleg="c2">', "neu"),
        ("praesentation/folien.html", "<h2>Code</h2>", "<h2>Code</h2><pre>b = 92</pre>", "pre"),
        ("praesentation/folien.html", "bilder/a.png", "bilder/b.png", "b.png"),
        ("praesentation/drehbuch.md", "# Drehbuch", "# Drehbuch\n\nDas dauert 34 s.", "34"),
        ("praesentation/folien.html", "c = 3</pre>", "c = 4</pre>", "c2"),
        ("tools/a.py", "c  =  3", "c = 5", "tools/a.py"),
        ("praesentation/drehbuch.md", "2:00 bis 11:45", "2:00 bis 11:25", "11:25"),
        ("praesentation/drehbuch.md", "5:00 bis 11:45", "6:00 bis 11:45", "Schritt"),
        ("praesentation/drehbuch.md", "## Folie 2", "## Folie 3", "Folie"),
        ("praesentation/drehbuch.md", "Bei 73 Fragen", "Bei 99 Fragen", "99"),
        ("praesentation/fragenliste.md", "Bei 73 von 76", "Bei 73 von 80", "80"),
        ("praesentation/fragenliste.md", "Bei 73 von 76.", "Bei 73 von 76, siehe Folie 7.", "slide 7"),
        ("praesentation/folien.html", "<h2>Hilfsmittel</h2>", "<h2>Hilfsmittel, siehe A2.1</h2>", "A2.1"),
        ("praesentation/fragenliste.md", "Wie gut?", "Wie gut ist oldname?", "fragenliste.md"),
        ("praesentation/drehbuch.md", "Das zeige ich.", "Das zeige ich im boxtool.", "drehbuch.md"),
        ("praesentation/drehbuch.md", "Das zeige ich.", "Das zeige ich \u2014 gleich.", "drehbuch.md"),
    ],
)
def test_a_wrong_deck_fails(deck, capsys, rel, old, new, message):
    change(deck, rel, old, new)
    assert run(deck) == 1
    assert message in capsys.readouterr().out


def test_a_number_the_source_does_not_hold_needs_a_reason(deck, capsys):
    change(deck, "praesentation/folien.html", "Bei 73 von 76 Fragen", "Bei 73 von 76 Fragen in 39 Abschnitten")
    change(deck, "praesentation/belege.json", "73 von 76 Fragen", "73 von 76 Fragen in 39 Abschnitten")
    assert run(deck) == 1
    assert "39" in capsys.readouterr().out
    change(deck, "praesentation/belege.json", '"derived": {"38"', '"derived": {"39": "counted", "38"')
    assert run(deck) == 0


@pytest.mark.parametrize(
    ("quote", "line", "end", "names"),
    [
        ("a = 1\n…\nc = 3", 1, 3, "Zeilen 1 und 3"),
        ("a = 1\n…\nc = 3\nd = 4", 1, 4, "Zeilen 1 und 3 bis 4"),
        ("a = 1\n…\nc = 3\n…\ne = 5", 1, 5, "Zeilen 1, 3 und 5"),
        ("a = 1\nb = 2\nc = 3", 1, 3, "Zeilen 1 bis 3"),
        ("b = 2", 2, 2, "Zeile 2"),
        ("gone = 0\n…\nc = 3", 1, 3, "Zeilen 1 bis 3"),
    ],
)
def test_the_generator_names_every_part_of_an_excerpt(tmp_path, quote, line, end, names):
    write(tmp_path, "tools/a.py", "a = 1\nb = 2\nc  =  3\nd = 4\ne = 5\n")
    source = {"path": "tools/a.py", "line": line, "end": end, "quote": quote}
    books = {"entries": [{"id": "c2", "sources": [source]}]}
    assert check.generated(tmp_path, "code:c2", {}, books) == f"tools/a.py, {names}"


def test_a_changed_source_with_the_figure_in_place_only_warns(deck, capsys):
    with (deck / "docs/e.md").open("a") as f:
        f.write("more\n")
    assert run(deck) == 0
    assert "changed: docs/e.md" in capsys.readouterr().out


def test_reanchor_repairs_a_moved_line_and_leaves_the_rest_to_a_person(deck, capsys):
    change(deck, "docs/e.md", "x\n", "x\ny\nz\n")
    change(deck, "tools/a.py", "a = 1", "z = 0\na = 1")
    assert run(deck) == 1
    assert run(deck, "--reanchor") == 0
    entries = {e["id"]: e for e in ledger(deck)["entries"]}
    assert entries["s1"]["sources"][0]["line"] == 4
    assert (entries["c2"]["sources"][0]["line"], entries["c2"]["sources"][0]["end"]) == (2, 4)
    check.renew(deck)
    assert run(deck) == 0
    change(deck, "docs/e.md", "z\n", "z\n73 of 76 questions\n")
    before = ledger(deck)
    capsys.readouterr()
    assert run(deck, "--reanchor") == 1
    assert "s1" in capsys.readouterr().out and ledger(deck) == before


@pytest.mark.parametrize(
    ("quote", "source", "stands"),
    [
        ("521", "all parts: 5210", False),
        ("521", "all parts: 1521", False),
        ("0.45", "kappa 0.451", False),
        ("5", "17.5 percent", False),
        ("45", "0.45", False),
        ("521 parts", "1521 parts", False),
        ("521", "It counted 521.", True),
        ("521", '"all": 521,', True),
        ("0.45", "kappa 0.45, and more", True),
        ("5", "5 of 5210", True),
    ],
)
def test_a_quote_ends_where_its_number_ends(deck, quote, source, stands):
    write(deck, "docs/q.md", f"x\n{source}\n")
    assert check.places((deck / "docs/q.md").read_text().split("\n"), quote) == ([(2, 2)] if stands else [])
    entry = {"id": "q", "slide": "1", "sources": [{"path": "docs/q.md", "line": 2, "quote": quote, "sha256": ""}]}
    assert bool(check.check_sources(deck, [entry])[0]) is not stands
    assert bool(check.reanchor(deck, {"entries": [entry]})) is not stands


def test_the_rounds_are_counted_from_their_exports(tmp_path):
    good, bad = verdict(True), verdict(False)
    old = {f"o{i}": good if i != 3 else bad for i in range(5)}
    second = {k: bad if k in ("o0", "o2") else good for k in old} | {"n1": bad, "n2": bad}
    for n, answers in enumerate([old, second, {k: good for k in ("o0", "o1", "o2", "n1", "n2", "later")}], 1):
        write(tmp_path, f"r/round-{n}/export.json", json.dumps({"answers": answers}))
    asked = [(1, "alt"), (2, "alt"), (2, "neu"), (3, "alle")]
    assert [check.round_counts(tmp_path, *a, "r") for a in asked] == [[4, 5], [3, 5], [0, 2], [4, 4]]


def test_the_rounds_of_the_project_give_the_figures_of_the_slide():
    root = Path(__file__).resolve().parents[1]
    if not (root / check.ROUNDS).is_dir():
        pytest.skip("the exports are not here")
    asked = [(1, "alt"), (2, "alt"), (2, "neu"), (3, "alt"), (3, "neu"), (3, "alle")]
    assert [check.round_counts(root, *a) for a in asked] == [[12, 20], [15, 20], [0, 5], [5, 5], [5, 5], [10, 10]]


def test_the_dots_stand_in_blocks_of_ten():
    drawn = check.dots_svg({"dots": [11, 12]}, {"form": "zehner", "place": "10 20 5 3 2"})
    assert drawn.count('class="voll"') == 11 and drawn.count('class="leer"') == 1
    assert 'cx="15.0" cy="40.0"' in drawn and 'cx="23.0" cy="20.0"' in drawn and 'cx="28.0" cy="20.0" r="0.75"' in drawn


def test_final_asks_for_chapter_journey_and_the_declaration(deck, capsys):
    assert run(deck) == 0
    out = capsys.readouterr().out
    assert "Folie 1" in out and "Folie 2" in out
    assert run(deck, "--final") == 1
    write(deck, "docs/architecture/10-quality.md", "# 10\n")
    write(deck, "docs/journey.md", "# J\n")
    assert run(deck, "--final") == 1  # the parts are not renewed yet
    check.renew(deck)
    assert run(deck, "--final") == 0
    assert "../docs/architecture/10-quality.md" in (deck / "praesentation/folien.html").read_text()
    (deck / "docs/architecture/10-quality.md").unlink()
    assert run(deck, "--final") == 1


def test_words_of_the_slide_may_come_before_its_first_step(deck, capsys):
    change(deck, "praesentation/drehbuch.md", "### Schritt 1 · 2:00 bis 5:00", "### Schritt 1 · 3:00 bis 5:00")
    assert run(deck) == 1
    assert "no spoken line stands before them" in capsys.readouterr().out
    change(deck, "praesentation/drehbuch.md", "### Schritt 1", "> Zuerst das Bild.\n\n### Schritt 1")
    assert run(deck) == 0
    change(deck, "praesentation/drehbuch.md", "3:00 bis 5:00", "1:00 bis 5:00")
    assert run(deck) == 1


def test_the_last_slide_holds_the_ids_of_the_declaration_and_no_other(deck, capsys):
    text = (deck / "praesentation/folien.html").read_text()
    assert "claude-x-1" in text and "claude-x-2" in text and "not-1" not in text and "settings" not in text
    change(deck, "README.md", "`claude-x-2` since", "`claude-x-2` then `gem-9` since")
    assert run(deck) == 0
    assert "gem-9" in capsys.readouterr().out
    assert run(deck, "--final") == 1
    check.renew(deck)
    capsys.readouterr()
    assert run(deck) == 0
    assert "gem-9" not in capsys.readouterr().out


def test_without_the_copy_tool_only_the_word_check_is_left_out(deck, capsys):
    (deck / "tools/ffhs_copy.py").unlink()
    assert run(deck) == 0
    assert "word check did not run" in capsys.readouterr().out
    change(deck, "praesentation/folien.html", "<h2>Suche</h2>", "<h2>Suche 41</h2>")
    assert run(deck) == 1


@pytest.mark.skipif(not (shutil.which("rsvg-convert") and shutil.which("pdftoppm") and shutil.which("pdfunite")), reason="needs librsvg and poppler")
def test_pages_names_the_pages_that_look_different(deck, tmp_path, capsys):
    def pdf(name, *marks):
        parts = []
        for i, mark in enumerate(marks):
            svg = tmp_path / f"{name}{i}.svg"
            svg.write_text(f'<svg xmlns="http://www.w3.org/2000/svg" width="96" height="54"><rect width="{mark}" height="20"/></svg>')
            subprocess.run(["rsvg-convert", "-f", "pdf", "-o", svg.with_suffix(".pdf"), svg], check=True)
            parts.append(svg.with_suffix(".pdf"))
        subprocess.run(["pdfunite", *parts, tmp_path / name], check=True)
        return tmp_path / name

    old = pdf("old.pdf", 10, 20, 30)
    shutil.copy(pdf("new.pdf", 10, 40, 30), deck / "praesentation" / check.PDF)
    assert run(deck, "--pages", str(old)) == 0
    assert "pages that differ: 2" in capsys.readouterr().out
    shutil.copy(pdf("four.pdf", 10, 20, 30, 40), deck / "praesentation" / check.PDF)
    assert run(deck, "--pages", str(old)) == 0
    assert "pages that differ: 4" in capsys.readouterr().out


def one_slide(body: str) -> dict:
    return check.Deck(f'<section class="slide" data-nr="3" data-zeit="" data-arc42="">{body}</section>').slides[0]


def entry(name: str, **fields) -> dict:
    return {"id": name, "slide": "3", "sources": [{"quote": "0.36 0.69 1 2 3 4 6 31"}], **fields}


SPAN = '<svg><g class="skala" data-null="100" data-voll="600" data-max="1"><line class="spanne" data-beleg="a" data-von="0.36" data-bis="0.69" x1="280" x2="445" y1="10" y2="10"/></g></svg>'


@pytest.mark.parametrize("old, new, message", [
    ("", "", None),
    ('x2="445"', 'x2="470"', "a span ends at 470"),
    ('data-bis="0.69"', 'data-bis="0.7"', "which its entry does not hold"),
    ('data-beleg="a"', 'data-beleg="b"', "a span without entry or scale"),
])
def test_a_span_ends_where_its_values_say(old, new, message):
    found = check.check_drawings(one_slide(SPAN.replace(old, new)), {"a": entry("a")})
    assert (found == []) if message is None else any(message in f for f in found), found


TICKS = ('<svg><g class="punkte" data-beleg="t"><rect class="leer" x="0" y="0" width="2" height="9"/>'
         '<rect class="neu" x="4" y="0" width="2" height="9"/><rect class="leer" x="8" y="0" width="2" height="9"/></g></svg>')


@pytest.mark.parametrize("fields, message", [
    ({"dots": [1, 3], "neu": 1, "at": [2]}, None),
    ({"dots": [1, 3], "at": [2]}, "1 dots marked as new, the ledger says 0"),
    ({"dots": [1, 3], "neu": 1, "at": [3]}, "filled at the places [2], the ledger says [3]"),
    ({"dots": [2, 3], "neu": 1}, "1 filled of 3 dots"),
])
def test_marks_hold_their_counts_their_new_ones_and_their_places(fields, message):
    found = check.check_drawings(one_slide(TICKS), {"t": entry("t", **fields)})
    assert (found == []) if message is None else any(message in f for f in found), found


def test_a_mark_that_is_full_and_open_is_refused():
    found = check.check_drawings(one_slide(TICKS.replace('class="neu"', 'class="neu leer"')), {"t": entry("t", dots=[0, 2])})
    assert any("neither full nor empty" in f for f in found), found


def test_the_generator_puts_the_new_marks_last():
    shapes = check.dots_svg({"dots": [3, 4], "neu": 1}, {"form": "kachel", "place": "0 0 4 30 0 20 20", "entry": "k"})
    assert [s.split('"')[1] for s in shapes.split("<rect ")[1:]] == ["voll", "voll", "neu", "leer"]
    assert 'x="91.0" y="1.0" width="18" height="18"' in shapes  # an open square keeps its outline inside


def stored_run(root: Path) -> None:
    write(root, check.PASSAGES, 'NAMES = ["p1/a", "p1/b", "p2/c"]\n')
    run = {
        "passages": [{"passage_id": "2026-07-01/p1/b"}, {"passage_id": "2026-07-01/p2/c"}],
        "searches": [{"record": {"returned": [{"passage_id": "2026-07-01/p2/c"}]}}],
        "verification": {"statements": 2, "not_released": [{"name": "Aussage 2"}]},
        "answer": {"claims": [{"name": "Aussage 1", "citations": ["2026-07-01/p2/c"]}]},
    }
    write(root, f"{check.RUNS}/V.json", json.dumps(run))


RUN = ('<svg><g class="punkte" data-beleg="alle"><rect class="leer" x="0" y="9" width="8" height="2"/>'
       '<rect class="voll" x="0" y="19" width="8" height="2"/><rect class="neu" x="0" y="29" width="8" height="2"/></g>'
       '<g class="punkte" data-beleg="aussagen"><circle class="voll" cx="50" cy="12" r="3"/><circle class="leer" cx="50" cy="24" r="3"/></g>'
       '<path class="kante" data-beleg="belege" data-von="3" data-nach="1" d="M9 30C20 30 30 12 45 12"/></svg>')
RUN_ENTRIES = {name: entry(name, lauf="V", zeigt=shows, **extra) for name, shows, extra in (
    ("alle", "alle", {"dots": [2, 3], "neu": 1}), ("aussagen", "aussagen", {"dots": [1, 2]}), ("belege", "belege", {}))}


@pytest.mark.parametrize("old, new, message", [
    ("", "", None),
    ('class="voll" x="0" y="19"', 'class="leer" x="0" y="19"', "its marks are not those of the run"),
    ('data-von="3"', 'data-von="2"', "its lines are not those of the run"),
    ("30 12 45 12", "30 24 45 24", "does not end in the rows it names"),
    ("M9 30C20 30", "M9 20C20 20", "does not end in the rows it names"),
    ('data-beleg="belege"', 'data-beleg="x"', "a line without the entry of a run"),
])
def test_the_drawing_of_a_stored_run_is_what_the_run_records(tmp_path, old, new, message):
    stored_run(tmp_path)
    found = check.check_run(tmp_path, one_slide(RUN.replace(old, new)), RUN_ENTRIES)
    assert (found == []) if message is None else any(message in f for f in found), found


def test_the_drawing_of_the_demo_run_reads_the_run_of_the_project():
    marks = check.run_marks(Path(__file__).resolve().parents[1], "V02")
    assert (marks["whole"], marks["first"], marks["new"]) == (31, [16, 19, 20, 23, 24], [10, 11, 13, 15, 21])
    assert (marks["n"], marks["held"]) == (15, [3, 9, 11])


def said(root, capsys, *args) -> str:
    capsys.readouterr()
    run(root, *args)
    return capsys.readouterr().out


def test_final_asks_for_the_heading_an_anchor_names(deck, capsys):
    write(deck, "docs/architecture/10-quality.md", "# Quality\n\n## LoRA experiment, 3 December\n")
    change(deck, "praesentation/folien.html", 'data-arc42="10"', 'data-arc42="10#lora-experiment-3-december"')
    run(deck, "--renew")
    assert '<a href="../docs/architecture/10-quality.md#lora-experiment-3-december">10</a>' in (deck / "praesentation/folien.html").read_text(encoding="utf-8")
    assert "has no heading with the anchor" not in said(deck, capsys, "--final")
    change(deck, "docs/architecture/10-quality.md", "## LoRA experiment, 3 December", "## Another heading")
    assert "10-quality.md has no heading with the anchor #lora-experiment-3-december" in said(deck, capsys, "--final")
