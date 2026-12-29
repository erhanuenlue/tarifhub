"""The prepared data: the sentences stand in the pinned documents, and the known judgement fits them."""

import ast
import hashlib
import json
import subprocess
import unicodedata
from collections import Counter

import pytest

from reason_review import cases, config, judgement, request

DOCUMENTS = cases.load()["documents"]
PRESENT = all((config.REPO / d["path"]).is_file() for d in DOCUMENTS.values())


def letters(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFKC", text).lower() if c.isalnum())


def match(sentence: str, pages: list[str], page: int) -> str | None:
    """How a sentence stands on its page: whole, over the break to the next page, or without its digits."""
    here, after = pages[page - 1], pages[page] if page < len(pages) else ""
    if sentence in here:
        return "exact"
    if any(sentence[:cut] in here and sentence[cut:] in after for cut in range(10, len(sentence) - 9)):
        return "over the page break"
    wordless = str.maketrans("", "", "0123456789")
    return "without digits" if sentence.translate(wordless) in here.translate(wordless) else None


@pytest.mark.skipif(not PRESENT, reason="the BAG commentaries are not in Git: they lie below data/raw/ on the author's machine")
def test_every_sentence_stands_on_its_page_of_the_pinned_document():
    found, lost = Counter(), []
    for edition, document in DOCUMENTS.items():
        data = (config.REPO / document["path"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == document["sha256"], edition
        ways = []
        for mode in ([], ["-raw"], ["-layout"]):
            text = subprocess.run(["pdftotext", *mode, "-", "-"], input=data, capture_output=True, check=True).stdout.decode()
            ways.append([letters(page) for page in text.split("\f")])
        for (section_edition, number), section in cases.sections().items():
            if section_edition != edition:
                continue
            for s in section["sentences"]:
                hits = {match(letters(s["text"]), pages, s["page"]) for pages in ways} - {None}
                best = next((h for h in ("exact", "over the page break", "without digits") if h in hits), None)
                found[best] += 1
                if best is None:
                    lost.append((edition, number, s["sid"]))  # never the text
    assert not lost
    assert found == {"exact": 298, "over the page break": 2, "without digits": 1}


def test_the_groups_are_the_prepared_ones_and_sections_stay_whole():
    changes = cases.changes().values()
    assert Counter(c["group"] for c in changes) == {"learn": 24, "select": 12, "untouched": 30}
    assert Counter(c["certainty"] for c in changes if c["group"] == "untouched") == {"clear": 21, "borderline": 9}
    groups: dict = {}
    for c in changes:
        groups.setdefault((c["edition"], c["section"]), set()).add(c["group"])
    assert all(len(g) == 1 for g in groups.values()) and len(groups) == 42


def test_the_ten_known_changes_have_the_sentences_that_were_judged():
    known = config.KNOWN_JUDGEMENT.parent / "reading.json"
    reading = json.loads(known.read_text(encoding="utf-8"))
    for task in reading["tasks"]:
        ours = {s["sid"]: letters(s["text"]) for s in cases.section_of(task["task"])["sentences"]}
        assert list(ours) == task["sids"]
        theirs = {s["sid"]: letters(s["text"]) for s in reading["sentences"][task["section"]] if s["sid"] in ours}
        # the prepared cut moves the rest of a printed heading from the first sentence to the title
        assert all(ours[sid] == theirs[sid] or theirs[sid].endswith(ours[sid]) for sid in ours), task["task"]
        assert set(judgement.known()[task["task"]]) <= set(ours)
    assert len(judgement.known()) == 10


def test_the_product_instruction_is_todays_original():
    source = ast.parse((config.REPO / "tools/commentary_rag/section_reader.py").read_text(encoding="utf-8"))
    today = next(
        ast.literal_eval(node.value)
        for node in source.body
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name) and node.targets[0].id == "_INSTRUCTIONS"
    )
    assert (config.DATA / "leser-produkt-original.txt").read_text(encoding="utf-8") == today


@pytest.mark.parametrize(
    ("text", "named"),
    [
        ("Die Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte", ["4707.10", "4707.20"]),
        ("Die Positionen 1901.00 - 1901.40 und 1006.00", ["1901.00 bis 1901.40", "1006.00"]),
        ("Die Positionen 1774, 1775 und 1776", ["1774", "1775", "1776"]),
        ("Von 2019 bis 2023 stieg die Menge der Position 1006.00", ["1006.00"]),
        ("Per 1.7.2026, SR 832.112.31, 1200 Proben", []),
        ("die Position 1006.00 und nochmals 1006.00.", ["1006.00"]),
    ],
)
def test_code_names_positions_by_number_or_range(text, named):
    assert cases.positions_named(text) == named


def test_the_request_holds_what_the_sheet_shows_and_nothing_else():
    text = request.reader_text("ANWEISUNG", "A07")
    assert text.startswith("ANWEISUNG\n\nÄNDERUNG: ")
    assert "\nBETRIFFT: 4707.10, 4707.20\nGÜLTIG AB: 1. Juli 2026\n\nABSCHNITT 2.4: " in text
    assert "\nS6 (Seite 5): Aufgrund der Tarifkürzung" in text or "\nS6 (Seite 4): Aufgrund der Tarifkürzung" in text
    assert text.endswith("Gib für jeden der 16 Sätze (S1 bis S16) genau einen Eintrag an, der Reihe nach.")
    again = request.reader_text("ANWEISUNG", "A07", ["S3", "S9"])
    assert again.startswith(text + "\n") and again.count("\n") == text.count("\n") + 1 and again.endswith("S3, S9. Lies noch einmal.")


def test_the_critic_sees_three_sentences_before_and_two_after():
    text = request.critic_text("ANWEISUNG", "A07", "S6")
    sentences = [s["text"] for s in cases.section_of("A07")["sentences"]]
    assert f">>> {sentences[5]}\n" in text and text.count(">>>") == 1
    assert [s in text for s in sentences[:10]] == [False, False, True, True, True, True, True, True, False, False]
    assert text.endswith("Dieser Satz nennt: 4707.10, 4707.20\nDie Änderung betrifft: 4707.10, 4707.20")
    assert "Dieser Satz nennt" not in request.critic_text("ANWEISUNG", "A07", "S6", code_line=False)
