"""Offline tests for number_guard: every number of a statement has a place it comes from (#182, B).

The passages are verbatim commentary sentences of July 2026 and August 2022 as the recorded runs
cite them; the positions are the console fixture's real briefs (test_brief_confirmation).
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import number_guard
from test_brief_confirmation import MICROARRAY, SCREENING, TAXE, _check

JUL = "2026-07-01"


def passage(text: str, context: str = "", edition: str = JUL, pid: str = "2026-07-01/p4/s2.4/3"):
    """One record as the index gives it (generation._passage reads every field of it)."""
    _, page, section, _ = pid.split("/")
    return {
        "passage_id": pid,
        "edition": edition,
        "document_title": "Kommentar",
        "page": int(page[1:]),
        "page_label": None,
        "section": section[1:],
        "section_title": "Titel",
        "text": text,
        "context": context,
    }


SAVINGS = passage(
    "Der Runde Tisch empfiehlt, die Auftragstaxe zu senken. Dadurch sollen jährlich rund CHF 85 "
    "Millionen eingespart werden, davon 42,5 Mio. im ersten Halbjahr. Rund 20 % der 86’000 Aufträge "
    "lösen heute Kosten von CHF 8 bis 10 aus."
)
TABLE = passage("1368.00 59.4 64.4", context="Pos.-Nr. | TP 2025 | TP 2026 | Anteil 12 %")


def missing(text: str, *cited, positions=(), confirmed=None):
    """The guard on a statement the code confirmed for ``positions``, unless told otherwise."""
    by = [p["bag_code"] for p in positions] if confirmed is None else confirmed
    return number_guard.missing(text, list(cited) or [SAVINGS], list(positions), confirmed=by)


@pytest.mark.parametrize(
    "text",
    [
        "Es sollen jährlich CHF 85 Millionen eingespart werden, davon 42.5 Mio. im ersten Halbjahr.",
        "Rund 20% der 86'000 Aufträge lösen Kosten von CHF 8.- bis 10.- aus.",
        "Die Kosten liegen zwischen CHF 8.00 und CHF 10.–.",
        "Die Auftragstaxe soll gemäss dem Runden Tisch gesenkt werden.",
    ],
)
def test_a_number_of_the_cited_passage_is_accounted_for(text):
    assert missing(text) == ()


@pytest.mark.parametrize(
    ("text", "date"),
    [
        ("Per 1. Juli 2026 sollen CHF 85 Millionen eingespart werden.", "1. Juli 2026"),
        ("Im Juli 2026 sollen CHF 85 Millionen eingespart werden.", "Juli 2026"),
        ("Im Jahr 2026 sollen CHF 85 Millionen eingespart werden.", "2026"),
        ("Laut der Ausgabe 2026-07-01 sollen CHF 85 Millionen eingespart werden.", "2026-07-01"),
    ],
)
def test_a_date_counts_only_where_the_passage_s_text_prints_it(text, date):
    """The edition and the document's title are the passage's header: an address, no evidence."""
    dated = passage("Diese Änderungen treten per 1. Juli 2026 in Kraft.", pid="2026-07-01/p5/s2.4/3")
    earlier = passage("Der Tarif ist per 1. Juli 2025 in Kraft getreten.", pid="2026-07-01/p6/s2.5/5")

    assert missing(text) == missing(text, SAVINGS, earlier) == (date,)
    assert missing(text, SAVINGS, dated) == ()


@pytest.mark.parametrize(
    ("text", "numbers"),
    [  # acceptance 5: one changed number each
        ("Davon 52,5 Mio. im ersten Halbjahr.", ("52,5",)),
        ("Die Kosten liegen bei CHF 12 bis 15.", ("12", "15")),
        ("Rund 25 % der Aufträge lösen Kosten aus.", ("25",)),
        ("Es gibt 96'000 Aufträge.", ("96'000",)),
        ("Per 1. Januar 2026 sollen CHF 85 Millionen eingespart werden.", ("1. Januar 2026",)),
        ("Im Jahr 2025 sollen CHF 85 Millionen eingespart werden.", ("2025",)),
        ("Laut der Ausgabe 2025-07-01 sollen CHF 85 Millionen eingespart werden.", ("2025-07-01",)),
        ("CHF 85 Millionen, siehe S. 7.", ("7",)),
        ("CHF 850 Millionen sollen eingespart werden.", ("850",)),
        ("CHF 8 Millionen und CHF 5 Millionen.", ("5",)),
        ("Die Position 4700.00 bringt CHF 85 Millionen.", ("4700.00",)),
    ],
)
def test_a_number_without_a_place_is_named_as_written(text, numbers):
    assert missing(text) == numbers


@pytest.mark.parametrize("minus", ["-", "−", "–"])
def test_a_number_with_a_minus_is_another_number(minus):
    assert missing(f"Die Veränderung beträgt {minus}20 %.") == (f"{minus}20",)
    assert missing(f"Die Veränderung beträgt {minus}42,5 Mio.") == (f"{minus}42,5",)
    assert missing(f"Die Veränderung beträgt CHF {minus}85 Millionen.") == (f"{minus}85",)
    assert missing(f"Die Veränderung beträgt {minus}CHF 85 Millionen.") == (f"{minus}CHF 85",)
    # printed so in the passage, or the verified step of the position goes down by as much
    assert missing(f"Es sind {minus}20 %.", passage("Veränderung: −20 %")) == ()
    assert missing("Es sind 20 % weniger.", passage("Veränderung: −20 %")) == ()
    assert missing(f"Auftragstaxe: {minus}5 TP.", positions=[TAXE]) == ()
    assert missing(f"1368.00: {minus}5 TP.", positions=[SCREENING]) == (f"{minus}5",)


@pytest.mark.parametrize("minus", ["− ", "-\N{NARROW NO-BREAK SPACE}", "\N{NON-BREAKING HYPHEN}", "minus "])
def test_a_spaced_or_spelled_minus_is_a_minus_too(minus):
    assert missing(f"Die Veränderung beträgt {minus}20 %.") == (f"{minus}20",)
    assert missing(f"Die Veränderung beträgt {minus}CHF 85 Millionen.") == (f"{minus}CHF 85",)


@pytest.mark.parametrize("currency", ["CHF", "Fr.", "Franken"])
@pytest.mark.parametrize("minus", ["-", "−", "–"])
def test_a_minus_directly_after_the_currency_is_a_minus(currency, minus):
    assert missing(f"Die Veränderung beträgt {currency}{minus}85 Millionen.") == (f"{minus}85",)
    assert missing(f"1368.00: {currency}{minus}5", positions=[SCREENING]) == (f"{minus}5",)


@pytest.mark.parametrize("before", ["TP", "Taxpunkte", "um", "(Neugeborenen-Screening)"])
@pytest.mark.parametrize("minus", ["−", "–"])
def test_a_minus_directly_after_a_unit_a_word_or_a_bracket_is_a_minus(before, minus):
    assert missing(f"1368.00: {before}{minus}5", positions=[SCREENING]) == (f"{minus}5",)
    assert missing(f"4700.00: {before}{minus}5", positions=[TAXE]) == ()


@pytest.mark.parametrize("amount", ["CHF −4700.00", "CHF−4700.00", "−CHF 4700.00", "−4700.00"])
def test_a_negative_amount_is_no_position_number(amount):
    written = amount.removeprefix("CHF").strip()

    assert missing(f"Die Veränderung beträgt {amount}.", positions=[TAXE]) == (written,)
    assert missing("Die Auftragstaxe kostet CHF 4700.00.", positions=[TAXE]) == ("4700.00",)


def test_a_dash_before_a_listed_position_is_no_minus():
    assert missing("Betroffen: - 4700.00 Auftragstaxe, – 1368.00", positions=[TAXE, SCREENING]) == ()
    assert missing("Die Positionen 4700.00–1368.00.", positions=[TAXE, SCREENING]) == ()


def test_a_range_and_a_price_s_dash_are_no_minus():
    assert missing("Zwischen 8−10 CHF.") == ()
    assert missing("Kosten von CHF 8-10, also CHF 8.- bis 10.–.") == ()
    assert missing("In Rund-20-Fällen.") == ()


def test_a_designation_the_code_matched_brings_its_own_numbers_only():
    text = "Der Tarif der Position 1749.00 (Vitamin B12) sinkt. Es sind 12 Labors."

    assert number_guard.missing("(Vitamin B12)", [], [], names=["Vitamin B12"]) == ()
    assert number_guard.missing(text, [passage("1749.00")], [], names=["Vitamin B12"]) == ("12",)


def test_the_table_header_beside_a_passage_is_no_evidence():
    assert missing("Der Tarif beträgt 64.4 TP.", TABLE) == ()
    assert missing("Der Anteil beträgt 12 %.", TABLE) == ("12",)


def test_numbers_are_taken_from_every_cited_passage_and_from_no_other():
    text = "CHF 85 Millionen bei 59.4 TP."

    assert missing(text, SAVINGS, TABLE) == ()
    assert missing(text, SAVINGS) == ("59.4",)
    assert number_guard.missing("CHF 85 Millionen.", [], []) == ("85",)


def test_an_official_fact_counts_only_where_the_code_confirmed_the_statement():
    stated = "Position 4700.00: 21.6 -> 16.6 TP ab 1. Juli 2026"
    both = [TAXE, SCREENING]

    assert missing(stated, positions=both, confirmed=["4700.00"]) == ()
    assert missing(stated, positions=both, confirmed=[]) == (
        "4700.00",
        "21.6",
        "16.6",
        "1. Juli 2026",
    )
    assert missing("Position 4700.00: 59.4 TP.", positions=both, confirmed=["4700.00"]) == ("59.4",)
    assert missing("Position 6107.35 behält 1620 TP.", positions=[MICROARRAY]) == ()


def test_a_brief_fact_that_is_not_officially_confirmed_does_not_count():
    disputed = _check(TAXE, "official_amendment", status="conflict")

    stated = "Die Position 4700.00 sinkt auf 16.6 TP."

    assert missing(stated, positions=[disputed]) == ("4700.00", "16.6")


def test_a_position_number_is_no_amount_and_an_amount_no_position_number():
    priced = passage("Der Tarif beträgt 1620 TP.")

    assert missing("Der Tarif beträgt 1620.00 TP.", priced) == ()
    assert missing("Die Position 1620.00 wird geändert.", priced) == ("1620.00",)


def test_a_passage_id_is_accounted_for_only_where_the_passage_is_cited():
    assert missing("CHF 85 Millionen (2026-07-01/p4/s2.4/3).") == ()
    assert missing("CHF 85 Millionen (2026-07-01/p5/s2.4/3).") != ()
