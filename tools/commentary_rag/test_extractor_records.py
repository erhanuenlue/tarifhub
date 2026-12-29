"""Offline tests of the next build of the Z3 records (``extractor_records.py``, issue #257).

One invented edition carries every known cause of a wrong label: three workbooks of a few rows, two
amendment documents and one commentary of three pages, none of it from the BAG. The fixture builds it
twice, with the vendored scripts behind V1 and V2 and with the new module, so each test shows the wrong
record of today's build beside the right one. As in ``test_probe_records.py`` a stub ``pdftotext``
passes text files through. No real document, no records file and no network are touched.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "probe_records"))

import build_records as br
import change_extractor as ce
import extractor_dataset as ds
import extractor_records as er
import test_probe_records as tpr
from test_probe_records import stub_pdftotext  # noqa: F401

EDITION = "2024-07-01"
HEADERS = {
    "Deutsch": ["Kapitel", "Pos.-Nr.", "TP", "Bezeichnung", "Limitationen", "Kumulierbarkeit"],
    "Français": ["Chapitre", "No. pos.", "TP", "Désignation", "Limitations", "Cumulabilité"],
    "Italiano": ["Capitolo", "No. pos.", "TP", "Designazione", "Limitazioni", "Cumulabilità"],
}
# code -> TP and texts in the older and the newer list, the same in every sheet but for ITALIAN
ROWS = {
    "1234.56": ((10, "Alpha", "", ""), (20, "Alpha", "", "")),
    "2222.01": ((5, "Beta", "alt", ""), (5, "Beta", "neu", "")),
    "2222.02": ((5, "Gamma", "", "ja"), (5, "Gamma", "", "ja")),
    "2222.03": ((5, "Delta", "befristet", ""), (5, "Delta", "befristet bis 2027", "")),
    "2222.04": (None, (43.7, "Epsilon", "", "")),
    "2222.05": ((5, "Zeta", "alt", ""), (5, "Zeta", "neu", "")),
    "8888.01": ((5, "Eta", "alt", ""), (5, "Eta", "neu", "")),
}
ITALIAN = {"2222.02": (5, "Gamma", "", "un cultura")}  # the older list only
LONG_TITLE = "Position 2222.01 «" + " ".join(["Lange Bezeichnung"] * 8) + "»"
HIDDEN = "Verborgener Satz zu 8888.01."
PAGES = [
    "1 Einleitung\n\nDie Liste gilt neu.\n\n2 Änderungen\n\n2.1 Position 1234.56\n\n"
    "Die Position 1234.56 wird angepasst, weil die Methode nicht dem Stand der Wissenschaft und\n\n1\n",
    "Technik entspricht. Für die Position 1234.56 gilt eine Übergangsfrist.\n\n2.2\n"
    f"{LONG_TITLE}\nDie Limitation wird geändert.\n\n"
    "2.3 Weitere Positionen\n\nDie Position 2222.02 wird im italienischen Text korrigiert. "
    "Die Position 2222.03 wurde per 1. Juli 2021 befristet aufgenommen, da Daten fehlten. "
    "Die seit dem 1. Juli 2021 geltende Limitation der Position 2222.05 wird geändert, da sie veraltet ist. "
    "Neu ist die Position 2222.04 mit\n2 Analysen je Jahr.\n\n2\n",
    f"2.4 Verborgenes\n\n{HIDDEN} Noch ein {HIDDEN}\n\n3 Schluss\n\nDie Position 1234.56 bleibt.\n\n3\n",
    "Inhaltsverzeichnis\n\n1 Einleitung\n\n2 Änderungen\n\n2.1 Position\n\n2.2\n\nLange Bezeichnung\n\n"
    "2.3 Weitere Positionen\n\n2.4 Verborgenes\n\n3 Schluss\n",
]
AMENDMENTS = [
    "Pos. Nr. 1234.56 TP 20 Limitationen keine\n",
    "Pos. Nr. 2222.01 TP 5 Limitationen neu\n",
    "Pos. Nr. 2222.03 TP 5 Limitationen neu\n",
    "Pos. Nr. TP Bezeichnung FB AG 2222.04 43.7 Epsilon Limitationen keine\n",
    "Pos. Nr. 2222.05 TP 5 Limitationen neu\n",
    "Pos. Nr. 8888.01 TP 5 Limitationen neu\n",
]
SPLIT = {
    "families": [
        {
            "role": "test",
            "sections": [f"{EDITION}|2.4 Verborgenes"],
            "pages": [f"{EDITION} p.3"],
            "sentence_ids": [f"{EDITION}/p3/n1"],
            "codes": ["8888.01"],
        },
        {
            "role": "train",
            "sections": [f"{EDITION}|2.1 Position 1234.56", f"{EDITION}|2.9 Ohne Position"],
            "pages": [f"{EDITION} p.1"],
            "sentence_ids": [f"{EDITION}/p1/n2"],
            "codes": ["1234.56"],
        },
    ]
}


def write_list(path: Path, which: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    book.remove(book.active)
    for name, header in HEADERS.items():
        sheet = book.create_sheet(name)
        sheet.append(header)
        for code, states in ROWS.items():
            row = states[which]
            if name == "Italiano" and which == 0:
                row = ITALIAN.get(code, row)
            if row is not None:
                sheet.append(["A", code, *row])
    book.save(path)


def invented_plan(raw: Path) -> dict:
    write_list(raw / "2024-01-01" / "alt.xlsx", 0)
    write_list(raw / EDITION / "neu.xlsx", 1)
    tpr.write_pages(raw / EDITION / "aenderungen.pdf", AMENDMENTS)
    tpr.write_pages(raw / EDITION / "kommentar.pdf", PAGES)

    def entry(edition: str, name: str, **more: str) -> dict:
        return {"edition": edition, "name": name, "sha256": tpr.sha(raw / edition / name), **more}

    return {
        "full_lists": [entry("2024-01-01", "alt.xlsx"), entry(EDITION, "neu.xlsx")],
        "amendments": [entry(EDITION, "aenderungen.pdf")],
        "commentaries": [entry(EDITION, "kommentar.pdf", pair_to=EDITION)],
    }


@pytest.fixture
def both(tmp_path: Path, stub_pdftotext: None) -> tuple[list[dict], list[dict], dict]:  # noqa: F811
    """The records of today's build and of the new one, and the new one's report."""

    plan = invented_plan(tmp_path / "raw-in")
    br.build(plan, raw=[tmp_path / "raw-in"], out=tmp_path / "today")
    report = er.build(plan, [tmp_path / "raw-in"], SPLIT, [], tmp_path / "next")
    today, new = (
        json.loads((tmp_path / folder / "records.json").read_text(encoding="utf-8"))
        for folder in ("today", "next")
    )
    return today, new, report


def of(records: list[dict], code: str) -> list[dict]:
    return [r for r in records if r["code"] == code]


def test_a_sentence_over_a_page_break_is_whole_and_holds_no_page_number(both: tuple) -> None:
    today, new, _ = both
    cut = "weil die Methode nicht dem Stand der Wissenschaft und 1"

    assert [r["sentence"].endswith(cut) for r in of(today, "1234.56")].count(True) == 1
    whole = "weil die Methode nicht dem Stand der Wissenschaft und Technik entspricht."
    assert [r["page"] for r in of(new, "1234.56") if r["sentence"].endswith(whole)] == [1]
    assert not [r for r in new if re.search(r"Wissenschaft und \d", r["sentence"])]


def test_a_heading_whose_number_stands_alone_ends_the_sentence_before_it(both: tuple) -> None:
    today, new, _ = both

    joined = [r for r in today if "Übergangsfrist. 2.2 Position" in r["sentence"]]
    assert {r["code"] for r in joined} == {"1234.56", "2222.01"}
    before = next(r for r in new if "Übergangsfrist" in r["sentence"])
    after = next(r for r in new if "Lange Bezeichnung" in r["sentence"])
    assert (before["code"], before["codes_in_sentence"], before["section"]) == ("1234.56", 1, "2.1")
    assert (after["code"], after["codes_in_sentence"], after["section"]) == ("2222.01", 1, "2.2")


def test_a_wrapped_line_that_begins_with_a_number_is_no_heading(both: tuple) -> None:
    _, new, _ = both

    assert [(r["sentence"], r["section"]) for r in of(new, "2222.04")] == [
        ("Neu ist die Position 2222.04 mit 2 Analysen je Jahr.", "2.3")
    ]


def test_page_numbers_footnotes_with_a_link_and_the_contents_page_are_no_text() -> None:
    pages = [
        "Kommentar zu den Änderungen\n(Stand 2024)\n",
        "Inhaltsverzeichnis\n\n1.\n\nEinleitung\n\n2 Tarife\n\nSeite 2 von 5\n",
        "1.\n\nEinleitung\n\nDie Liste nennt die\n\n1\n\nSiehe www.example.org > Tarife\n\nSeite 3 von 5\n",
        "Position 1234.56 neu.\n2 Tarife\nSie gilt für\n\n4/5\n",
        "12 Monate.\n\n5\n",
    ]

    whole, _ = er.sentences(pages)
    assert [(s.page, s.section, s.text) for s in whole] == [
        (1, "0", "Kommentar zu den Änderungen (Stand 2024)"),
        (3, "1", "1. Einleitung Die Liste nennt die Position 1234.56 neu."),
        (4, "2", "2 Tarife Sie gilt für 12 Monate."),
    ]


def test_a_heading_whose_position_is_printed_with_a_colon_is_a_heading() -> None:
    whole, _ = er.sentences(["2.1 Eins\n\nDas gilt.\n\n2.2. 1234:56 «Alpha»: Neu\nSie gilt.\n"])

    assert [(s.section, s.text) for s in whole] == [
        ("2.1", "2.1 Eins Das gilt."),
        ("2.2", "2.2. 1234:56 «Alpha»: Neu Sie gilt."),
    ]


def test_a_position_printed_with_a_colon_is_the_position() -> None:
    header = ["Kapitel", "Pos.-Nr.", "TP"]
    books = {
        e: {s: {"header": header, "rows": {"1234.56": [["A", "1234.56", tp]]}} for s in HEADERS}
        for e, tp in (("alt", "5"), ("neu", "6"))
    }
    whole, _ = er.sentences(["2.2. 1234:56 «Alpha»: Neu\nSie gilt.\n"])

    built, _ = er.records("2024-07-01", ("alt", "neu"), whole, books, {"2024-07-01": {"1234.56": ["6"]}})
    assert [(r["code"], r["labels"]) for r in built] == [("1234.56", [["tp_change", "5", "6"]])]
    assert built[0]["sentence"].startswith("2.2. 1234:56 «Alpha»")  # as it is printed
    test = er.Withheld(frozenset(), frozenset({"1234.56"}))
    assert er.sentences(["1 Eins\n\nDie 1234:56 gilt.\n"], test) == ([], 1)


@pytest.mark.parametrize(
    ("sentence", "joined"),
    [
        ("Der Stand von Wissenschaft und Seite 3 von 5", True),
        ("Sie gilt ab dem 1. Januar 2024. 2.3. 1234:56 «Alpha»: Neu", True),
        ("Sie gilt. 2.6 Änderung der Position 1234.56", True),
        ("Position 1234.56: Fälle, die verrechnet werden 2.3 Da sie veraltet ist", True),
        ("2.6 Änderung der Position 1234.56", False),
        ("Der Tarif steigt von 2.5 TP auf 3.5 Taxpunkte und um 1.2 Prozent.", False),
        ("Sie gilt gemäss Kapitel 2.3 der Liste.", False),
    ],
)
def test_a_sentence_that_holds_a_footer_or_a_heading_inside_is_joined(
    sentence: str, joined: bool
) -> None:
    assert er.joined(sentence) is joined


@pytest.mark.parametrize("sentence", ["Position 1234:56. 2 Tarife", "Position 1234:56. 2. Tarife Sie gilt."])
def test_a_chapter_heading_inside_a_sentence_is_known_by_its_title_on_the_contents_page(
    sentence: str,
) -> None:
    pages = ["Inhaltsverzeichnis\n\n1.\n\nEins ..... 3\n\n2 Tarife ..... 4\n", f"1 Eins\n\n{sentence}\n"]

    assert er.joined(sentence, er._chapters(pages))
    assert not er.joined("Es gilt: 2 Positionen werden neu. 2 Tarife", er._chapters(pages[1:]))
    # the title is in the middle of the line here, so it is no heading for the build either: it says so
    whole, _ = er.sentences(pages)
    assert [s.joined for s in whole] == [False] * (len(whole) - 1) + [True]


def test_the_title_page_does_not_run_into_the_text_behind_the_contents_page() -> None:
    """A commentary without a numbered heading, as those of February and July 2021."""

    pages = [
        "Kommentar zu den Änderungen\n",
        "Inhaltsverzeichnis\n\nNeue Positionen\n\n3\n",
        "Neue Positionen\n\nDie Position 1234.56 ist neu.\n",
    ]

    whole, _ = er.sentences(pages)
    assert [(s.page, s.section, s.text) for s in whole] == [
        (1, "0", "Kommentar zu den Änderungen"),
        (3, "0", "Neue Positionen Die Position 1234.56 ist neu."),
    ]


def test_a_heading_whose_number_is_read_after_its_title_begins_with_the_title() -> None:
    title = "Position 1234.56 Alpha: Änderung der Fälle, in denen\nverrechnet werden darf"
    page = f"2.1\n\nPosition 1111.11 Eins\n\nDas gilt.\n\n{title}\n\n2.2\n\nDa sie veraltet ist, wird sie ersetzt.\n"

    whole, _ = er.sentences([page])
    assert [(s.section, s.text) for s in whole] == [
        ("2.1", "2.1 Position 1111.11 Eins Das gilt."),
        ("2.2", f"2.2 {er.norm(title)} Da sie veraltet ist, wird sie ersetzt."),
    ]
    # a title behind its own number keeps it, also where no sentence follows
    whole, _ = er.sentences(["2.1\n\nPosition 1111.11 Eins\n\n2.2\n\nPosition 1234.56 Zwei\n\nDas gilt.\n"])
    assert [(s.section, s.text) for s in whole] == [
        ("2.1", "2.1 Position 1111.11 Eins"),
        ("2.2", "2.2 Position 1234.56 Zwei Das gilt."),
    ]


def test_a_heading_that_was_not_seen_is_named_in_the_report(
    tmp_path: Path,
    stub_pdftotext: None,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """One the count of the numbers leaves out, and two only the contents page knows of, however it prints
    their numbers. One the text alone has is named as well."""

    contents = (
        "Inhaltsverzeichnis\n\n1.\n\nEinleitung\n\n3\n\n2 Änderungen\n\n2.1 Position\n\n2.4 Verborgenes\n\n"
        "3.\n\nSchluss\n\n3.1\n\nEnde\n\n4 Anhang\n\nStand\n\n1. Juli 2024\n"
    )
    pages = [contents, PAGES[0], PAGES[1].replace("2.2\n", ""), PAGES[2]]
    monkeypatch.setitem(globals(), "PAGES", pages)
    raw = tmp_path / "in"

    split = {"families": [f for f in SPLIT["families"] if f["role"] != "test"]}
    report = er.build(invented_plan(raw), [raw], split, [], tmp_path / "next")
    assert report["ueberschriften_nicht_gefunden"] == [f"{EDITION} {n}" for n in ("2.2", "3.1", "4")]
    assert report["ueberschriften_nicht_im_inhaltsverzeichnis"] == [f"{EDITION} 2.3"]


def test_a_text_that_changed_in_the_italian_sheet_alone_is_a_change_and_says_so(
    both: tuple,
) -> None:
    today, new, report = both

    assert [r["labels"] for r in of(today, "2222.02")] == [[]]
    assert [(r["labels"], r["sprachen"], r["own_sheet"]) for r in of(new, "2222.02")] == [
        ([["text_other", None, None]], {"text_other": ["Italiano"]}, False)
    ]
    assert "ohne_aenderungsblatt" not in report["ausgelassen"]
    assert [r["sprachen"] for r in of(new, "2222.03")] == [
        {"text_limitationen": ["Deutsch", "Français", "Italiano"]}
    ]
    assert report["text_nur_in_anderer_sprache"] == 1
    assert report["sprachen_nicht_verglichen"] == {}
    assert report["ueberschriften_nicht_gefunden"] == []
    assert report["ueberschriften_nicht_im_inhaltsverzeichnis"] == []
    assert report["verbundene_saetze"] == []


def test_a_change_the_german_document_cannot_print_is_not_given_to_one_of_two_editions() -> None:
    """Two commentaries share one pair of lists. No document prints the Italian change; the document that
    prints its position, for a German text or the tariff, still says whose the position is."""

    header = ["Kapitel", "Pos.-Nr.", "TP", "Kumulierbarkeit"]
    books = {
        e: {s: {"header": header, "rows": {"1234.56": [["A", "1234.56", "5", t]]}} for s, t in texts}
        for e, texts in {
            "alt": [("Deutsch", "ja"), ("Français", "oui"), ("Italiano", "un cultura")],
            "neu": [("Deutsch", "ja"), ("Français", "oui"), ("Italiano", "una cultura")],
        }.items()
    }
    whole = [er.Sentence(3, "2.1", "Die Position 1234.56 wird sprachlich korrigiert.")]

    def label(source: str, sheets: dict) -> list:
        return er.records(source, ("alt", "neu"), whole, books, sheets)[0][0]["labels"][0]

    own, other = {"2023-01-01": {"1234.56": ["5"]}}, {"2023-01-01-urgent": {"1234.56": ["5"]}}
    assert label("2024-07-01", {}) == ["text_other", None, None]
    assert label("2023-01-01", {})[3:] == ["nicht trennbar"]
    assert label("2022-08-01", {})[3:] == ["nicht trennbar"]  # shares its pair with 2022-07-01
    assert label("2023-01-01", own)[3:] == []
    assert label("2023-01-01", own | other)[3:] == ["nicht trennbar"]


def test_a_list_printed_in_german_alone_is_compared_in_german_and_the_report_says_so(
    tmp_path: Path,
    stub_pdftotext: None,  # noqa: F811
) -> None:
    """The full list of 1 January 2021 has no French and no Italian sheet."""

    raw = tmp_path / "in"
    plan = invented_plan(raw)
    old = raw / "2024-01-01" / "alt.xlsx"
    book = load_workbook(old)
    del book["Français"], book["Italiano"]
    book.save(old)
    plan["full_lists"][0]["sha256"] = tpr.sha(old)

    report = er.build(plan, [raw], SPLIT, [], tmp_path / "next")

    built = json.loads((tmp_path / "next" / "records.json").read_text(encoding="utf-8"))
    assert [(r["labels"], r["sprachen"]) for r in of(built, "2222.03")] == [
        ([["text_limitationen", None, None]], {"text_limitationen": ["Deutsch"]})
    ]
    assert [r["labels"] for r in of(built, "2222.02")] == [[]]  # Italian alone: not to be seen
    assert report["sprachen_nicht_verglichen"] == {
        f"2024-01-01->{EDITION}": ["Français", "Italiano"]
    }


def test_an_amendment_sheet_with_its_column_heads_before_the_code_is_read(both: tuple) -> None:
    today, new, report = both

    assert [(r["labels"], r["own_sheet"]) for r in of(today, "2222.04")] == [([], False)]
    assert [(r["labels"], r["own_sheet"]) for r in of(new, "2222.04")] == [
        ([["new_position", None, "43.7"]], True)
    ]
    assert "ohne_aenderungsblatt" not in report["ausgelassen"]


def test_a_reason_of_an_earlier_decision_is_no_reason_of_this_change(both: tuple) -> None:
    _, new, report = both
    (earlier,), (current,) = of(new, "2222.03"), of(new, "2222.05")

    assert ds.reason_span(earlier["sentence"]) is not None  # today it becomes a label
    assert (earlier["grund"], earlier["grund_frueher"]) == (None, True)
    start, end = current["grund"]
    assert current["sentence"][start:end] == "da sie veraltet ist."
    assert current["grund_frueher"] is False
    assert report["grund_eines_frueheren_entscheids"] == 1
    assert report["grund_neben_frueherem_datum"] == 1  # kept: "wird geändert" speaks of this change


@pytest.mark.parametrize(
    ("sentence", "kept"),
    [
        ("Die Position 1.1 wird per 1. Juli 2024 gestrichen, weil sie veraltet ist.", True),
        ("Die Position 1.1 wird gestrichen, weil sie veraltet ist.", True),
        ("Sie trat am 01.01.2023 in Kraft, da der Bund die Kosten bis dahin trug.", False),
        ("Sie wurde im Juni 2024 befristet, da Daten fehlten.", False),
        ("Sie wurde 2021 befristet, da Daten fehlten.", False),
        ("Da Daten fehlten, wurde sie 2021 befristet.", False),
        (
            "Sie gilt seit 2021 und wird neu per 1. Juli 2024 gestrichen, weil sie veraltet ist.",
            True,
        ),
        ("Sie gilt ab dem Jahr 2024, da Daten fehlten.", True),
        ("Die Position 2021.50 wurde angepasst, weil sie veraltet ist.", True),
    ],
)
def test_the_date_beside_a_reason_says_whose_reason_it_is(sentence: str, kept: bool) -> None:
    span, earlier = er.reason(sentence, EDITION)

    assert ds.reason_span(sentence) is not None
    assert (span is not None, earlier) == (kept, not kept)


@pytest.mark.parametrize(
    ("sentence", "reason"),
    [
        (
            "4.1 Position 1234.56 «Alpha»: Korrektur der Technik in der deutschen Version "
            "Der Begriff «Dosierung» der Position 1234.56 ist nicht gebräuchlich.",
            "Der Begriff «Dosierung» der Position 1234.56 ist nicht gebräuchlich.",
        ),
        (
            "4.2 Position 1234.56 «Alpha»: Korrektur in der italienischen Version "
            "In der italienischen Fassung ist der Teil «un cultura» nicht korrekt.",
            "In der italienischen Fassung ist der Teil «un cultura» nicht korrekt.",
        ),
        (
            "Somit konnte der Nutzen der Position 1234.56 nicht bis zum 30. Juni 2024 geprüft werden "
            "und das EDI hat beschlossen, die Frist bis zum 30. Juni 2025 zu verlängern.",
            "Somit konnte der Nutzen der Position 1234.56 nicht bis zum 30. Juni 2024 geprüft werden",
        ),
        ("Die Position 1234.56 konnte nicht verrechnet werden.", None),  # nothing follows from it
    ],
)
def test_a_statement_that_something_is_wrong_or_failed_is_a_reason_without_a_causal_word(
    sentence: str, reason: str | None
) -> None:
    span, earlier = er.reason(sentence, EDITION)

    assert ds.reason_span(sentence) is None  # the rule of V1 and V2 finds none
    assert (span and sentence[slice(*span)], earlier) == (reason, False)


def test_no_sentence_of_a_test_family_is_cut_and_its_neighbours_on_the_page_stay(
    tmp_path: Path,
    stub_pdftotext: None,  # noqa: F811
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cut = ce.split_sentences

    def unread(text: str) -> list[tuple[int, int]]:
        assert "Verborgen" not in text, "a sentence of a test family was read"
        return cut(text)

    monkeypatch.setattr(ce, "split_sentences", unread)
    raw = tmp_path / "in"
    report = er.build(invented_plan(raw), [raw], SPLIT, [], tmp_path / "next")

    built = json.loads((tmp_path / "next" / "records.json").read_text(encoding="utf-8"))
    assert not of(built, "8888.01")
    assert report["abschnitte_des_splits_ohne_eintrag"] == [f"{EDITION} 2.9"]
    assert [r["sentence"] for r in built if r["page"] == 3] == [
        "3 Schluss Die Position 1234.56 bleibt."
    ]


def test_a_test_section_reaches_to_the_next_heading_the_split_knows_or_the_next_chapter() -> None:
    """The build behind the split missed a heading longer than a line, so its text stands under the
    section before it: here 2.2 under 2.1, and 4.1 under 4."""

    split = {
        "families": [
            {
                "role": role,
                "sections": [f"{EDITION}|{title}" for title in titles],
                "pages": [f"{EDITION} p.1"],
                "codes": [],
            }
            for role, titles in {"test": ["2.1 Eins", "4 Vier"], "train": ["2.3 Drei"]}.items()
        ]
    }
    numbers = ("1", "2", "2.1", "2.2", "2.3", "2.4", "3", "4", "4.1", "5")
    page = "".join(f"{number} Abschnitt\n\nSatz aus {number}.\n\n" for number in numbers)
    contents = "Inhaltsverzeichnis\n\n" + "\n\n".join(f"{number} Abschnitt" for number in numbers)

    test = er.Withheld.of(EDITION, split)
    kept, _ = er.sentences([contents, page], test)
    assert [s.section for s in kept] == ["1", "2", "2.3", "2.4", "3", "5"]


def test_a_test_section_without_its_heading_stops_the_build(tmp_path: Path) -> None:
    pages = [*PAGES[:2], PAGES[2].replace("2.4 Verborgenes", "Verborgenes")]

    with pytest.raises(ds.RoleRefused, match=rf"{EDITION}: no heading .*2\.4.*'3'"):
        er.sentences(pages, er.Withheld.of(EDITION, SPLIT))


def test_a_position_of_a_test_family_on_its_page_is_left_out_under_any_heading() -> None:
    test = er.Withheld(frozenset(), frozenset({"8888.01"}))

    kept, left = er.sentences(
        ["1 Eins\n\nDie Position 8888.01 gilt. Die Position 1234.56 gilt.\n"], test
    )
    assert ([s.text for s in kept], left) == (["Die Position 1234.56 gilt."], 1)


def test_a_numbered_list_in_a_test_section_is_read_as_a_list_and_no_sentence_of_it_is_cut(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Item 3 looks like the heading of chapter 3. It runs over a page and also names other positions. The
    title on the contents page tells them apart; without that page nothing is cut."""

    pages = [
        "Inhaltsverzeichnis\n\n2.1 Verborgenes\n\n3.\n\nSchluss\n\n2\n",
        "2.1 Verborgenes\n\nEs gilt:\n\n1. Alpha.\n\n2. beta.\n\n3. Verborgene Positionen gelten:\n\n1\n",
        "8888.01, 1234.56. Verborgen bleibt auch 1234.56.\n\n3 Schluss\n\nDie Position 1234.56 bleibt.\n\n2\n",
    ]
    cut = ce.split_sentences

    def unread(text: str) -> list[tuple[int, int]]:
        assert "erborgen" not in text, "a sentence of a test family was read"
        return cut(text)

    monkeypatch.setattr(ce, "split_sentences", unread)
    test = er.Withheld(frozenset({"2.1"}), frozenset({"8888.01"}))
    with pytest.raises(ds.RoleRefused, match="contents page"):
        er.sentences(pages[1:], test)
    kept, left = er.sentences(pages, test)
    assert ([(s.section, s.text) for s in kept], left) == (
        [("3", "3 Schluss Die Position 1234.56 bleibt.")],
        0,
    )


@pytest.mark.parametrize(
    "before", ["1. Erster Punkt.\n\n2. Zweiter Punkt.\n\n", "1. Juli 2026.\n\n2. Es gilt mehr.\n\n"]
)
@pytest.mark.parametrize("contents", ["Inhaltsverzeichnis\n\n2 Zwei\n\n3. Anhang\n", ""])
def test_a_chapter_behind_a_list_is_a_chapter(before: str, contents: str) -> None:
    pages = [page for page in (contents, f"2 Zwei\n\n{before}3. Anhang\n\nDas gilt.\n") if page]

    whole, _ = er.sentences(pages)
    assert [s.text for s in whole if s.section == "3"] == ["3. Anhang Das gilt."]


CONTENTS = "Inhaltsverzeichnis\n\n1.\n\nEins\n\n3\n\n1.1 Verborgenes\n\n2 Zwei\n"


@pytest.mark.parametrize("body", ["1 Eins\n\n1.1 Verborgenes\n\nA.\n", "1 Eins\n\n1.1 Verborgenes\n\nA.\n\n1.2 Neu\n\nB.\n\n2 Zwei\n"])
def test_a_commentary_with_a_test_section_is_not_cut_when_its_headings_are_not_those_of_the_contents_page(
    body: str,
) -> None:
    """One that is missed, or one too many, and it is not certain where the test section ends."""

    test = er.Withheld(frozenset({"1.1"}), source=EDITION)

    with pytest.raises(ds.RoleRefused, match=rf"{EDITION}: .*contents page"):
        er.sentences([CONTENTS, body], test)
    whole, _ = er.sentences([CONTENTS, "1 Eins\n\n1.1 Verborgenes\n\nA.\n\n2 Zwei\n\nB.\n"], test)
    assert [s.text for s in whole] == ["1 Eins", "2 Zwei B."]


def test_the_records_go_outside_the_repository_and_an_old_folder_stays(
    tmp_path: Path,
    stub_pdftotext: None,  # noqa: F811
) -> None:
    plan, raw = invented_plan(tmp_path / "in"), [tmp_path / "in"]

    with pytest.raises(br.OutputInsideRepository):
        er.build(plan, raw, SPLIT, [], er.HERE / "records-out")
    with pytest.raises(br.OutputInsideRepository):
        er.build(plan, raw, SPLIT, [], tmp_path / "in")
    plan["commentaries"][0]["edition"] = "2027-01-01"
    with pytest.raises(br.SealedEdition):
        er.build(plan, raw, SPLIT, [], tmp_path / "next")
    assert not (tmp_path / "next").exists()


def test_the_records_are_held_against_the_authors_judgements_by_row_number_alone() -> None:
    def made(sentence: str, code: str, page: int = 1, **more: object) -> dict:
        base = {"source": EDITION, "page": page, "sentence": sentence, "code": code, "verbunden": False}
        return base | {"labels": [], "grund": None, "grund_frueher": False} | more

    def judged(row: int, sentence: str, code: str, v2: dict | None, page: int = 1) -> dict:
        place = {"zeile": row, "satz_id": f"{EDITION}/p{page}/n1", "position": code}
        return place | {"satz_sha256": er._sha(sentence), "v2": v2}

    text = {"geaendert": True, "art": ["text"], "begruendung": None}
    label = {"labels": [["text_other", None, None]]}
    rows = [
        judged(1, "Eins 1111.11.", "1111.11", text),
        judged(2, "Eins 1111.11.", "1111.12", text | {"begruendung": [0, 4]}),
        judged(3, "Zwei.", "1111.13", {"geaendert": False, "art": None, "begruendung": None}),
        judged(4, "Drei 1111.14. 3", "1111.14", text),
        judged(5, "Vier.", "1111.15", None),
        judged(6, "Fünf und 3", "1111.16", None),
        judged(7, "Sechs. 3", "1111.17", text),
        judged(8, "Sieben. 3", "1111.18", text),
        judged(9, "Acht 1111.19 und", "1111.19", text | {"begruendung": [0, 4]}, page=1),
        judged(10, "der Rest 1111.19.", "1111.19", text, page=2),
        judged(11, "Neun. 2.2 Zehn", "1111.20", text),
        judged(12, "Elf und 3", "1111.20", text),
        judged(13, "Zwölf und Seite 3 von 5", "1111.21", text),
    ]
    built = [
        made("Eins 1111.11.", "1111.11", grund_frueher=True, **label),
        made("Eins 1111.11.", "1111.12", labels=[["tp_change", "1", "2"]]),
        made("Zwei.", "1111.13"),
        made("Drei 1111.14.", "1111.14", grund=(0, 4), **label),
        made("Vier.", "1111.15"),
        made("Fünf und Technik.", "1111.16"),
        made("Sechs.", "1111.17", page=2, **label),
        made("Sieben.", "1111.18", **label),
        made("Noch einmal 1111.18.", "1111.18", **label),
        made("Acht 1111.19 und der Rest 1111.19.", "1111.19", grund=(0, 4), **label),
        made("2.2 Zehn", "1111.20", **label),
        made("Elf und Technik.", "1111.20", **label),
        made("Zwölf. 2.3 Position 1111.21", "1111.21", verbunden=True, **label),  # joined again
    ]

    assert er.against_v2(rows, built) == {
        "zeilen": 13,
        # 9 and 10 are one sentence over a page now, judged together; 11 and 12 follow one another
        "satz_anders_geschnitten": [4, 6, 9, 10, 11, 12, 13],
        "satz_verbunden": [13],
        "satz_nicht_gefunden": [7, 8],  # on another page, and two that may be meant
        "verworfener_satz_noch_da": [5],
        "aenderung_anders": [2],
        "grund_fehlt": [2],
        "grund_zu_viel": [4],
        "grund_zurueckgestellt": [1],
    }


def test_the_shared_editions_are_those_of_the_count_script() -> None:
    script = (er.HERE / "probe_records" / "count_records.py").read_text(encoding="utf-8")
    tables = {
        name: ast.literal_eval(re.search(rf"^{name} = (\{{.*?^\}})", script, re.M | re.S)[1])
        for name in ("AMEND", "SHARED")
    }

    assert {e: tuple(d) for e, d in tables["AMEND"].items() if d != [e]} == er.AMENDMENTS
    assert {e: tuple(d) for e, d in tables["SHARED"].items()} == er.SHARED
