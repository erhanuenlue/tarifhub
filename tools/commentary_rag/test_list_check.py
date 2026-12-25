"""The comparison of the BAG's workbook with its PDF of the list, position by position, and the one general change.

The rule is tried on short texts first. The entries come from recorded pages of the July list (list_check_pages.json: the words
of a page with their boxes, as pdftotext prints them, and the rows of the workbook, public BAG material), so CI needs no
original. What each recorded position has to give stands here by name, taken from the printed page. CI cannot see the other
1280 positions: docs/evidence/2026-12-25-list-notices/scripts/check.py reads the originals.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import list_check as lc

# --- the rule ---------------------------------------------------------------------------------------------


@pytest.mark.parametrize(("one", "other"), [
    ("Nur bei Verdacht auf Malaria", "nur  bei\nVERDACHT auf\u00a0Malaria"),  # case and whitespace
    ("Blutgruppe", "Blut\u00adgruppe"),  # a soft hyphen
    ("Blut-\ngruppe, quantitativ", "Blutgruppe quantitativ"),  # punctuation, also at a line's end
    ("siehe https://www.bag.admin.ch", "siehe http://www.bag.admin.ch"),
    ("siehe www.bag.admin.ch", "siehe https://www.bag.admin.ch"),
    ("«ql»", '"ql"'), ("„ql“", "‚ql‘"), ("´ql´", "'ql'"),  # quotation marks
    ("1. Serum; 2. Plasma.", "1 Serum 2 Plasma"),
    ("• Osteoporose", "- Osteoporose"),
    ("m²", "m2"), ("ﬁbrin", "fibrin"), ("Zu\u0308rich", "Zürich"),  # NFKC
    ("Kapitel 1-\n10", "Kapitel 1-10"),  # the line break after the dash of a range
    ("Kapitel 1 - 10", "Kapitel 1 10"),  # a dash that stands apart is punctuation
    ("Kapitel 1\u201310", "Kapitel 1-10"),  # a dash is a dash, whatever its length
    ("", " \n"),
])
def test_what_does_not_count(one, other) -> None:
    assert lc.differing(one, other) is None and lc.differing(other, one) is None


@pytest.mark.parametrize(("one", "other", "mine", "others"), [
    ("maximal 5 Mal", "maximal Mal", ["5"], []),
    ("negativ", "ql", ["negativ"], ["ql"]),
    ("Spezies", "Spezien", ["Spezies"], ["Spezien"]),  # one letter
    ("1285.00", "128500", ["1285.00"], ["128500"]),  # a mark directly between two digits
    ("Kapitel 1-10", "Kapitel 110", ["1-10"], ["110"]),
    ("Kapitel 1-10", "Kapitel 1 10", ["1-10"], ["1", "10"]),
    ("Kapitel 1-\n10", "Kapitel 1/10", ["1-", "10"], ["1/10"]),
    ("3,5 g", "3.5 g", ["3,5"], ["3.5"]),
    ("≥ 65 Jahre", "65 Jahre", ["≥"], []),
    ("> 65", "< 65", [">"], ["<"]),
    ("10 %", "10", ["%"], []), ("und/oder", "und oder", ["und/oder"], ["und", "oder"]),
    ("± 2", "2", ["±"], []), ("a+b", "ab", ["a+b"], ["ab"]), ("a=b", "ab", ["a=b"], ["ab"]), ("Test*", "Test", ["Test*"], ["Test"]),
    ("≤ 3", "≥ 3", ["≤"], ["≥"]),
    ("37 °C", "37 C", ["°C"], ["C"]),  # any other sign counts as well: rather a notice than silence
    ("", "ql", [], ["ql"]),
])
def test_what_counts_and_which_words_differ(one, other, mine, others) -> None:
    for a, b, wanted in ((one, other, (mine, others)), (other, one, (others, mine))):
        found = lc.differing(a, b)
        assert found is not None
        assert tuple([text[s:e] for s, e in spans] for text, spans in zip((a, b), found.words, strict=True)) == wanted


def test_a_word_split_otherwise_is_no_differing_word_beside_a_real_one() -> None:
    found = lc.differing("25-Hydroxy-Vitamin-D (25-\nOH-D3 und D2) im Blut", "25-Hydroxy-Vitamin-D (25-OH-D3 und D2) im Serum")
    assert [["Blut"], ["Serum"]] == [
        [t[s:e] for s, e in spans]
        for t, spans in zip(("25-Hydroxy-Vitamin-D (25-\nOH-D3 und D2) im Blut", "25-Hydroxy-Vitamin-D (25-OH-D3 und D2) im Serum"), found.words, strict=True)
    ]


def shown(text: str, spans, at) -> str:
    """The place as the page draws it: its windows with the cuts between them."""
    place = lc.place(text, spans, at)
    held = " … ".join("".join(p.text for p in window) for window in place.windows)
    return ("… " if place.cut_before else "") + held + (" …" if place.cut_after else "")


def test_the_place_holds_the_differing_words_with_up_to_eight_around_them() -> None:
    long = "eins zwei drei vier fünf sechs sieben acht neun zehn elf zwölf"
    found = lc.differing(long, long.replace("sieben", "SIEBZEHN"))
    assert shown(long, found.words[0], found.places[0]) == "… drei vier fünf sechs sieben acht neun zehn elf …"
    assert "".join(p.text for w in lc.place(long, found.words[0], found.places[0]).windows for p in w if p.differs) == "sieben"
    first = lc.differing(long, "null" + long)  # nothing stands before it: the words after it take the room
    assert shown(long, first.words[0], first.places[0]) == "eins zwei drei vier fünf sechs sieben acht neun …"
    gone = lc.differing(long, long.replace("sieben ", ""))  # words only the other text holds: the same place, nothing marked
    other = long.replace("sieben ", "")
    assert shown(other, gone.words[1], gone.places[1]) == "… drei vier fünf sechs acht neun zehn elf …"
    assert not any(p.differs for w in lc.place(other, gone.words[1], gone.places[1]).windows for p in w)


def test_two_places_of_one_text_are_two_windows_and_near_ones_are_one() -> None:
    words = [f"w{chr(97 + i)}" for i in range(26)]
    text = " ".join(words)
    far = lc.differing(text, text.replace("wb ", "xx ").replace("wy", "yy"))
    assert shown(text, far.words[0], far.places[0]) == "wa wb wc wd we wf wg wh wi … wr ws wt wu wv ww wx wy wz"
    near = lc.differing(text, text.replace("wj", "xx").replace("wm", "yy"))
    assert len(lc.place(text, near.words[0], near.places[0]).windows) == 1


def test_the_whole_text_in_parts_is_the_text_itself() -> None:
    text = "Nur bei\n- Verdacht, maximal 5 Mal.\n"
    found = lc.differing(text, text.replace(" 5", ""))
    parts = lc.parts(text, found.words[0])
    assert "".join(p.text for p in parts) == text and [p.text for p in parts if p.differs] == ["5"]
