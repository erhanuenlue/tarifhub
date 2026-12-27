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
<i class="balken" data-beleg="s1" data-wert="73" data-max="76"></i>
<footer><span>Folie 1</span><!-- gen:arc42 --><!-- /gen --></footer></section>
<section class="slide" id="folie-2" data-nr="2" data-zeit="2:00-12:00" data-arc42="">
<h2>Code</h2><pre data-beleg="c2">a = 1
…
c = 3</pre><p class="ort"><!-- gen:code:c2 --><!-- /gen --></p><footer>Folie 2 <!-- gen:journey --><!-- /gen --></footer></section>
<section class="slide" id="folie-15" data-nr="A1" data-zeit="" data-arc42=""><h2>Hilfsmittel</h2>
<div><!-- gen:tools --><!-- /gen --></div><footer>A1</footer></section>
</body></html>
"""
SCRIPT = """# Drehbuch

## Folie 1 · 0:00 bis 2:00 · Suche

> Bei 73 Fragen war alles da.

## Folie 2 · 2:00 bis 12:00 · Code

### Schritt 1 · 2:00 bis 5:00 · Anfang

### Schritt 2 · 5:00 bis 12:00 · Schluss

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
    code = {"path": "tools/a.py", "line": 1, "end": 3, "quote": "a = 1\n…\nc = 3", "sha256": check.sha(tmp_path / "tools/a.py")}
    ledger = {
        "allow": {"1": ["25. Dezember"]},
        "entries": [
            {"id": "s1", "slide": "1", "text": "73 von 76 Fragen", "sources": [source], "reread_after": "freeze"},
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
        ("praesentation/folien.html", "c = 3</pre>", "c = 4</pre>", "c2"),
        ("tools/a.py", "c  =  3", "c = 5", "tools/a.py"),
        ("praesentation/drehbuch.md", "2:00 bis 12:00", "2:00 bis 12:10", "12:10"),
        ("praesentation/drehbuch.md", "5:00 bis 12:00", "6:00 bis 12:00", "Schritt"),
        ("praesentation/drehbuch.md", "## Folie 2", "## Folie 3", "Folie"),
        ("praesentation/drehbuch.md", "Bei 73 Fragen", "Bei 99 Fragen", "99"),
        ("praesentation/fragenliste.md", "Bei 73 von 76", "Bei 73 von 80", "80"),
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
    change(deck, "praesentation/belege.json", '"reread_after"', '"derived": {"39": "counted"}, "reread_after"')
    assert run(deck) == 0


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


def test_slide_15_holds_the_ids_of_the_declaration_and_no_other(deck, capsys):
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
