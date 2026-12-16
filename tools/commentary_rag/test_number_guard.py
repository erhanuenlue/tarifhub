"""Offline tests for number_guard: every number of a statement has a place it comes from (#182, B).

The passages are verbatim commentary sentences of July 2026 and August 2022 as the recorded runs
cite them; the positions are the console fixture's real briefs (test_brief_confirmation).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import guard_replay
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


# --- addresses: a section, a page, an edition, a passage named in the statement (#189) -----------

RECORDS = guard_replay.passage_replay.inputs()["after"]
JAN = "2026-01-01"
S24, S25 = f"{JUL}/p5/s2.4/3", f"{JUL}/p6/s2.5/4"
HEADING = f"{JUL}/p4/s2.4/1"  # its text prints the heading "2.4 Tarifanpassung ..."
IN_FORCE = "Die Änderungen nach {} treten per 1. Juli 2026 in Kraft."


def on(text: str, *cited: str) -> number_guard.Check:
    """The guard on a statement left to the judges, over the real passages."""
    return number_guard.check(text, [RECORDS[pid] for pid in cited], [])


@pytest.mark.parametrize(
    ("text", "cited"), guard_replay.NEGATIVE.values(), ids=list(guard_replay.NEGATIVE)
)
def test_a_wrong_or_unprinted_number_stays_withheld_whatever_the_judges_say(text, cited):
    assert guard_replay.missing(text, cited) != ()
    row = guard_replay.supported(text, cited)
    assert not row["released"] and row["reason"]


@pytest.mark.parametrize(
    ("text", "cited"), guard_replay.KNOWN_GAPS.values(), ids=list(guard_replay.KNOWN_GAPS)
)
def test_a_known_gap_is_one_the_guard_does_not_see(text, cited):
    """Listed on the evidence page: every number is printed, so only the judges can refuse it."""
    assert guard_replay.missing(text, cited) == ()


@pytest.mark.parametrize("named", ["Abschnitt 2.4", "Abschnitt 2.4 des Kommentars"])
def test_the_section_of_every_cited_passage_is_an_address(named):
    assert not on(IN_FORCE.format(named), S24)
    other = on(IN_FORCE.format(named.replace("2.4", "2.5")), S24)
    assert [(p.kind, p.named, p.cited) for p in other.misplaced] == [("section", ("2.5",), ("2.4",))]


OTHER_FORMS = [
    "Abschn. 2.4",
    "Kapitel 2.4",
    "Ziffer 2.4",
    "Ziff. 2.4",
    "den Abschnitten 2.4",
    "Abschnitt: 2.4",
    "Abschnitt «2.4»",
    "Abschnitt 2.4 (Tarifanpassung)",
    "dem gleichen Abschnitt 2.4",
    "diesem Abschnitt 2.4",
]


@pytest.mark.parametrize("named", OTHER_FORMS)
def test_a_section_in_any_other_form_is_read_as_every_number(named):
    """As number-guard/4 read it: printed in a cited text, here in the heading of p4/s2.4/1, or not."""
    assert on(IN_FORCE.format(named), S24).missing == ("2.4",)
    assert not on(IN_FORCE.format(named), S24, HEADING)
    assert on(IN_FORCE.format(named.replace("2.4", "2.5")), S24).misplaced


def test_one_section_is_named_for_all_cited_passages():
    assert on(IN_FORCE.format("Abschnitt 2.4"), S24, S25).misplaced  # 2.5 is cited, not named
    assert on(IN_FORCE.format("Abschnitt 2.4 und in Abschnitt 2.5"), S24, S25).missing == ("2.5",)
    assert on(IN_FORCE.format("den Abschnitten 2.4 und 2.5"), S24, S25).missing == ("2.5",)
    assert on(IN_FORCE.format("Abschnitt 2.4.1"), S24).misplaced


@pytest.mark.parametrize(
    "text",
    [
        "Die Änderungen aus Abschnitt 2.4, 5 und 6 treten per 1. Juli 2026 in Kraft.",
        "Die Änderungen aus Abschnitt 2.4 bis 2.6 treten per 1. Juli 2026 in Kraft.",
        "Die Änderungen aus Abschnitt 2.4 ff. treten per 1. Juli 2026 in Kraft.",
        "Die Änderungen in Abschnitt 2.4 Analysepositionen treten per 1. Juli 2026 in Kraft.",
        "Die Änderungen in Abschnitt 2.4 umsatzstärksten Tarife treten per 1. Juli 2026 in Kraft.",
        "Die Kürzung beträgt ab 1. Juli 2026 laut Abschnitt 2.4.",
        "Die Kürzung ab 1. Juli 2026 beträgt im Abschnitt 2.4 pro Auftrag.",
        "Ab 1. Juli 2026 sind es laut Abschnitt 2.4 Punkte.",
        "Ab 1. Juli 2026 sind es laut Abschnitt 2.4 mal weniger.",
    ],
)
def test_a_section_number_that_could_be_a_value_or_a_list_is_none_of_the_form(text):
    assert "2.4" in on(text, S24).numbers


def test_the_exception_frees_the_section_number_and_nothing_else():
    """Every other number of the sentence, also the same figure, must be printed."""
    dated = "Die Änderungen nach Abschnitt 2.4 treten per {} in Kraft."
    assert not on(dated.format("1. Juli 2026"), S24)
    assert on(dated.format("1. August 2026"), S24).missing == ("1. August 2026",)
    assert on(dated.format("1. Juli 2026") + " Es sind 2.4 TP.", S24).missing == ("2.4",)

    cut = "Der Abschnitt 2.5 beschreibt die Kürzung der Auftragstaxe um {} TP."
    assert not on(cut.format(5), S25)
    assert on(cut.format("2.5"), S25).missing == ("2.5",)
    assert on(cut.format(7), S25).missing == ("7",)
    part = OWN_FORMS[2][0]
    assert on(part.replace("1006.00", "1619.00"), f"{JUL}/p5/s2.4/1").missing == ("1619.00",)
    assert on(part.replace("20 %", "30 %"), f"{JUL}/p5/s2.4/1").missing == ("30",)


OWN_FORMS = [  # the first sentences of bce9b6ab A9, a3566dac A5 and 1687d9df A5, as they ran
    ("Gültigkeit: Die Änderungen nach Abschnitt 2.4 treten per 1. Juli 2026 in Kraft.", S24),
    (
        "Der Abschnitt 2.5 desselben Kommentars beschreibt die Kürzung der Auftragstaxe als 5 TP und "
        "die Kürzung der 10 umsatzstärksten Analysepositionen als 10 bzw. 20 %.",
        S25,
    ),
    (
        "Die Änderung der Position 1006.00 ist Teil einer umsatzstärksten Analysepositionen-Kürzung "
        "um 20 %, wie in der Tabelle im Abschnitt 2.4 beschrieben.",
        f"{JUL}/p5/s2.4/1",
    ),
]


@pytest.mark.parametrize(("sentence", "cited"), OWN_FORMS)
def test_no_word_can_be_added_to_a_sentence_with_the_exception(sentence, cited):
    """Each word of both editions put at each place: the name of another source, an amount or a
    second section would be one of them."""
    words = {w for p in RECORDS.values() for w in re.findall(r"[\w.-]*\w", p["text"])}
    records = [RECORDS[cited]]

    assert not on(sentence, cited) and number_guard._own_section(sentence, records)
    assert len(words) > 1200
    assert not [
        w
        for w in words
        for g in [0, *(m.end() for m in re.finditer(" ", sentence))]
        if number_guard._own_section(f"{sentence[:g]}{w} {sentence[g:]}", records)
    ]


def test_only_the_first_sentence_has_the_exception():
    """What ends a sentence before it is not read: "insbes." would end one too."""
    own = IN_FORCE.format("Abschnitt 2.4")

    assert not on(f"{own} Die Einsparungen werden künftig überwacht.", S24)
    assert on(f"Die Einsparungen werden künftig überwacht. {own}", S24).missing == ("2.4",)


def test_the_section_comes_from_the_record_and_not_from_what_a_text_prints():
    """p6/s2.5/4 prints "(siehe Abschnitt 2.4 dieses Dokuments)": it does not stand there."""
    text = "Abschnitt 2.4 senkt die Auftragstaxe um 5 TP."

    assert on(text, S25).misplaced
    assert on("Laut Abschnitt 2.4 um 5 TP.", S25, f"{JUL}/p4/s2.4/1").misplaced


@pytest.mark.parametrize(
    "text",
    [
        "Die Änderung beträgt 2.4 %, per 1. Juli 2026.",
        "Ab 1. Juli 2026 sind es 2.4 TP.",
        "In diesem Abschnitt 2.4 TP ab 1. Juli 2026.",
        "Der Abschnitt 2.4 Millionen gilt ab 1. Juli 2026.",
        "Die Position 2.4 gilt ab 1. Juli 2026.",
    ],
)
def test_a_section_number_is_no_value(text):
    assert on(text, S24).missing == ("2.4",)
    assert on(text, f"{JUL}/p4/s2.4/1", S24).missing == ("2.4",)  # its heading prints "2.4 Tarif..."


@pytest.mark.parametrize(
    "named",
    [
        "Ziffer 2.4 der Analysenliste",
        "Kapitel 2.4 der geltenden AL",
        "Ziffer 2.4 KLV",
        "Anhang 3 KLV, Ziffer 2.4,",
        "Abschnitt 2.4 der Verordnung",
        "Abschnitt 2.4 des Anhangs 3",
        "Abschnitt 2.4 des Änderungsdokuments",
        "der AS, Abschnitt 2.4,",
        "dem Brief (Abschnitt 2.4)",
        "Abschnitt 2.4 des Tarifvertrags",
        "Abschnitt 2.4 des Kommentars zur Verordnung",
        "der AL vom 1. Juli 2026, Ziffer 2.4,",
        "Anh. 3, Ziffer 2.4,",
        "dem Kommentar, Ziffer 2.4 der Analysenliste,",
        "dem Kommentar (Ziffer 2.4 AL)",
        "Abschnitt 2.4 von transAL-2",
        "Abschnitt 2.4 vom Tarifvertrag",
    ],
)
def test_a_section_of_another_document_is_no_address_in_the_commentary(named):
    assert [p.kind for p in on(IN_FORCE.format(named), S24).misplaced] == ["other_document"]


@pytest.mark.parametrize(
    "text",
    [
        "Im Rahmen der KLV treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Die Änderungen nach Abschnitt 2.4 treten per 1. Juli 2026 in Kraft, so die Verordnung.",
        "Laut Bundesamt treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Im Faktenblatt treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Im Projekt treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Im Januar-Kommentar treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Im früheren Kommentar treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Im Kommentar zur AL treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "In «massnahmen» treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
        "Die Änderungen nach Abschnitt 2.4 der neuen Ausgabe treten per 1. Juli 2026 in Kraft.",
        "Auf bag.admin.ch treten die Änderungen nach Abschnitt 2.4 per 1. Juli 2026 in Kraft.",
    ],
)
def test_another_source_in_the_sentence_leaves_every_number_to_be_printed(text):
    assert "2.4" in on(text, S24).numbers


@pytest.mark.parametrize("source", ["Krankenpfl.-Verordn.", "Anh. KLV Fr.", "Reg. KLV Dok."])
def test_an_unknown_abbreviation_ends_no_sentence(source):
    text = f"Gemäss {source} Abschnitt 2.4 treten die Änderungen per 1. Juli 2026 in Kraft."

    assert on(text, S24).missing == ("2.4",)


def test_another_source_in_the_next_sentence_is_not_the_section_s():
    after = " Sie sind gegenüber transAL-2 vorgezogene Massnahmen."

    assert not on(IN_FORCE.format("Abschnitt 2.4") + after, S24)
    joined = IN_FORCE.format("Abschnitt 2.4").rstrip(".") + ";" + after
    assert on(joined, S24).missing == ("2.4",)


def test_a_single_figure_after_ziffer_stays_a_number():
    """Calibration 08891c, released and true: the passage prints "die Ziffer 8"."""
    text = "In einigen Positionen fehlte die Ziffer 8 in den Verweisen auf das Bundesgesetz."

    assert not on(text, f"{JUL}/p8/s4.1/1")
    assert on(text.replace("8", "9"), f"{JUL}/p8/s4.1/1").missing == ("9",)


def test_a_page_must_be_printed_and_be_the_page_of_every_cited_passage():
    text = "Auf {} steht die Kürzung um 5 TP."
    five, six = f"{JUL}/p5/s2.4/2", S25  # both print "5"

    assert not on(text.format("Seite 5"), five)
    assert not on(text.format("S. 5"), five, S24)
    for cited in ((six,), (five, six)):
        (place,) = on(text.format("S. 5"), *cited).misplaced
        assert (place.kind, place.named) == ("page", ("5",))
    assert on(text.format("Seite 6"), six).missing == ("6",)  # its page, printed nowhere


@pytest.mark.parametrize(
    "label",
    [
        "Ausgabe 2026-01-01",
        "Ausgabe vom 1. Januar 2026",
        "Kommentar der Ausgabe vom 1. Januar 2026",
        "Kommentar-Ausgabe 01.01.2026",
        "Kommentar vom Januar 2026",
        "Ausgabe (1. Januar 2026)",
    ],
)
def test_an_edition_must_be_printed_and_be_the_edition_of_a_cited_passage(label):
    """p8/s4.2/1 of July prints "seit 1. Januar 2026", the date of another act."""
    cited = f"{JUL}/p8/s4.2/1"

    (place,) = on(f"Laut {label} wurde Artikel 48 aufgehoben.", cited).misplaced
    assert (place.kind, place.cited) == ("edition", (JUL,))
    right = label.replace("Januar", "Juli").replace("01-01", "07-01").replace("01.01", "01.07")
    assert not on(f"Laut {right} wurde Artikel 48 aufgehoben.", cited)  # it prints both dates
    assert on(f"Laut {right} sinkt der Tarif auf 16.6 TP.", f"{JUL}/p6/s2.5/5").missing


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Die Analysen nahmen laut Kommentar von 2019 bis 2023 um 22,0 % zu.", f"{JUL}/p5/s2.4/2"),
        (
            "Der laut Kommentar per 1. Juli 2025 in Kraft getretene Tarif beträgt 59.4 TP.",
            f"{JUL}/p6/s2.5/5",
        ),
        ("Diese Änderungen treten laut Kommentar ab 1. Juli 2026 in Kraft.", S24),
    ],
)
def test_a_date_beside_the_word_kommentar_is_no_label_of_an_edition(text, cited):
    assert not on(text, cited)


def test_an_edition_the_code_confirmed_needs_no_citation():
    text = "Die Auftragstaxe (Position 4700.00) sinkt von 21.6 TP auf 16.6 TP (Ausgabe 2026-07-01)."

    assert number_guard.missing(text, [], [TAXE], confirmed=["4700.00"]) == ()


SHORT = ["p6/s2.5/5", f"{JUL}/P6/S2.5/5", "P6/s2.5/5"]  # not as the statement cites it


@pytest.mark.parametrize("written", [f"{JUL}/p6/s2.5/5", *SHORT])
def test_what_is_said_of_a_named_passage_must_stand_in_that_passage(written):
    text = f"Die Passage {written} nennt {{}}."
    cited = f"{JUL}/p6/s2.5/5", S24

    found = on(text.format("16.6 TP ab 1. Juli 2026"), *cited)
    assert (found.missing, found.misattributed) == ((), ("1. Juli 2026",))
    assert on(text.format("16.6 TP ab 1. Juli 2026"), cited[0]).missing == ("1. Juli 2026",)
    assert not on("Genannt sind 16.6 TP und der 1. Juli 2026.", *cited)  # the control: none named


def test_an_id_must_be_written_as_the_statement_cites_it():
    cited = f"{JUL}/p6/s2.5/5"
    text = "Die Passage {} nennt 21.6 TP, 16.6 TP und den 1. Juli 2025."

    assert not on(text.format(cited), cited, S24)
    for written in [*SHORT, "p5/s2.4/2", f"{JUL}/p5/s2.4/2"]:
        found = on(text.format(written), cited, S24)
        assert [(p.kind, p.named) for p in found.misplaced] == [("passage", (written,))]


def test_two_named_passages_give_their_numbers_together():
    text = f"Laut {JUL}/p6/s2.5/5 und {S24} gelten 16.6 TP ab 1. Juli 2026."

    assert not on(text, f"{JUL}/p6/s2.5/5", S24)


# --- the Codex review of #189: forms an address is also written in --------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Laut Kommentar (Ziff. 2.4 im Anhang der KLV) treten die Änderungen per 1. Juli 2026 in Kraft.",
        "Im Kommentar, Ziffer 2.4, und im Anhang der KLV steht: Sie treten per 1. Juli 2026 in Kraft.",
        "Laut Kommentar (Abschnitt 2.4) von transAL-2 treten die Änderungen per 1. Juli 2026 in Kraft.",
        "Im Rahmen von transAL-2, Abschnitt 2.4, treten die Änderungen per 1. Juli 2026 in Kraft.",
    ],
)
def test_the_word_kommentar_before_a_section_does_not_settle_what_follows_it(text):
    """Number-guard/4 withheld "2.4" here, so nothing but a section of the commentary may pass."""
    assert on(text, S24).missing == ("2.4",)


def test_a_section_before_a_noun_is_an_address():
    """The passage prints "CHF 5.-", which is no reason to accept section 5."""
    text = "Der Kommentar nennt in Abschnitt {} Gründe für die Tarifsenkungen."
    assert [p.named for p in on(text.format("5"), f"{JUL}/p5/s2.4/2").misplaced] == [("5",)]
    assert not on(text.format("2.4"), f"{JUL}/p5/s2.4/2", HEADING)


def test_a_count_in_this_section_is_no_address():
    text = "Der Kommentar kürzt in diesem Abschnitt {} Analysepositionen."
    assert not on(text.format("10"), f"{JUL}/p6/s2.5/4")  # printed: "der 10 umsatzstärksten"
    assert on(text.format("12"), f"{JUL}/p6/s2.5/4").missing == ("12",)


@pytest.mark.parametrize("named", ["Ziff. 5 der KLV", "KLV, Ziffer 5,", "Ziffer 5 des Anhangs 3"])
def test_a_single_figure_of_another_document_s_ziffer_is_a_section_of_it(named):
    check = on(f"Nach {named} wird die Auftragstaxe um 5 TP gekürzt.", f"{JUL}/p6/s2.5/4")
    assert [(p.kind, p.named) for p in check.misplaced] == [("other_document", ("5",))]
    assert not on("Die Auftragstaxe wird um 5 TP gekürzt.", f"{JUL}/p6/s2.5/4")


@pytest.mark.parametrize("label", ["Seite: 5", "S.: 5", "Seite «5»"])
def test_a_page_after_a_mark_is_a_page_too(label):
    check = on(f"Die Auftragstaxe wird um 5 TP gekürzt ({label}).", f"{JUL}/p6/s2.5/4")
    assert [(p.kind, p.named) for p in check.misplaced] == [("page", ("5",))]


@pytest.mark.parametrize("label", ["Ausgabe «2025-07-01»", 'Ausgabe "2025-07-01"', "Ausgabe „1. Juli 2025“"])
def test_an_edition_in_quotation_marks_is_an_edition_too(label):
    """The passage prints "per 1. Juli 2025 in Kraft getretenen", and is of the edition 2026-07-01."""
    check = on(f"Die Position 1368.00 ist in der {label} mit 59.4 TP aufgeführt.", f"{JUL}/p6/s2.5/5")
    assert [p.kind for p in check.misplaced] == ["edition"]


# --- the recheck of #189: one test for each P1, one for the P2 -----------------------------------


def test_p1_an_amount_after_this_section_is_an_amount():
    """The passage prints CHF 5 and no 2.4."""
    text = "Die Kürzung der Auftragstaxe beträgt laut diesem Abschnitt {} Fr."

    assert on(text.format("2.4"), f"{JUL}/p5/s2.4/2").missing == ("2.4",)
    assert not on(text.format("5"), f"{JUL}/p5/s2.4/2")


def test_p1_every_section_of_a_list_is_read():
    """The passage prints "1" as a count of germs; nothing of section 1 is cited."""
    text = "Die Abschnitte «2.4» und «1» nennen für Vitamin D eine Kürzung um 20 %."

    assert "2.4" in on(text, f"{JUL}/p5/s2.4/1").numbers
    assert "2.4" in on(text.replace("«", "").replace("»", ""), f"{JUL}/p5/s2.4/1").numbers


@pytest.mark.parametrize("named", ["(Abschnitt 2.4)", "(Abschnitt «2.4»)", ", Abschnitt 2.4,"])
@pytest.mark.parametrize("source", ["Gemäss transAL-2", "Nach transAL-2", "In transAL-2"])
def test_p1_a_section_of_the_project_is_none_of_the_commentary(source, named):
    """The passage prints "transAL-2" itself."""
    text = f"{source} {named} treten die Änderungen per 1. Juli 2026 in Kraft."

    assert on(text, S24).missing == ("2.4",)


@pytest.mark.parametrize(
    ("text", "cited"),
    [  # every number is printed and every address holds
        (
            "Der Kommentar (Abschnitt 3.2) erwähnt die Ausbildung zum Spezialisten für Labormedizin.",
            f"{JAN}/p5/s3.2/1",
        ),
        (
            "Der Kommentar regelt die Ausbildung zum Spezialisten (Abschnitt 3.2) für Labormedizin.",
            f"{JAN}/p5/s3.2/1",
        ),
        ("Der Kommentar (Abschnitt 2.4) erläutert die Tarifanpassung der Analysenliste.", HEADING),
        ("In Abschnitt 2.4 wird die Tarifanpassung der Analysenliste erläutert.", HEADING),
        ("Der Kommentar erwähnt im selben Abschnitt 10 Analysepositionen.", S25),
        ("Der Kommentar erwähnt im Abschnitt 10 Analysepositionen.", S25),
        ("Der bisherige Tarif laut dieser Seite: 59.4 TP für die Position 1368.00.", f"{JUL}/p6/s2.5/5"),
        (
            "Als Datum für den bisherigen Tarif von 59.4 TP nennt der Kommentar «1. Juli 2025».",
            f"{JUL}/p6/s2.5/5",
        ),
    ],
)
def test_p2_a_word_like_an_address_holds_nothing_back(text, cited):
    assert not on(text, cited)


# --- the second recheck of #189: one test for each P1, one for the P2 ----------------------------


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        (  # P1: a source in small letters
            "In analysenliste.pdf steht in Abschnitt 2.4: Die Auftragstaxe wird um CHF 5 gekürzt.",
            f"{JUL}/p5/s2.4/2",
        ),
        (  # P1: an abbreviation is no end of a sentence
            "Gemäss der KLV, insbes. Abschnitt 2.4, treten die Änderungen per 1. Juli 2026 in Kraft.",
            S24,
        ),
        (  # P1: a source whose name the passage prints
            "In Abschnitt 2.5 wird die Auftragstaxe um 5 TP gekürzt, so das Bundesamt.",
            S25,
        ),
        (  # P1: a place in another source
            "In Tabelle 5 und in Abschnitt 2.4 steht, dass die Auftragstaxe um CHF 5 gekürzt wird.",
            f"{JUL}/p5/s2.4/2",
        ),
        (  # P1: the section number is the amount
            "Die Kürzung der Auftragstaxe in CHF: statt 5 sind es laut Abschnitt 2.4.",
            f"{JUL}/p5/s2.4/2",
        ),
        (  # P1: a second section, printed only as an amount
            "Abschnitt 2.4 nennt die Kürzung um CHF 5, die bereits in jenem Abschnitt 5 des Kommentars "
            "begründet wird.",
            f"{JUL}/p5/s2.4/2",
        ),
        (  # P1: a list of sections that goes on
            "In Abschnitt 2.4, aber auch in 1, wird für Vitamin D eine Kürzung um 20 % genannt.",
            f"{JUL}/p5/s2.4/1",
        ),
    ],
)
def test_p1_a_section_number_in_an_open_sentence_must_be_printed(text, cited):
    assert {"2.4", "2.5"} & set(on(text, cited).missing)


@pytest.mark.parametrize(
    ("text", "cited", "kind"),
    [
        (
            "Die KLV sieht in Abschnitt 3.2 einen konsekutiven Master-Abschluss vor.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        ("Seite: 5 (Kommentar): Die Auftragstaxe wird um 5 TP gekürzt.", S25, "page"),
        (
            "Der Kommentar vom «1. Juli 2025» nennt für die Position 1368.00 einen Tarif von 59.4 TP.",
            f"{JUL}/p6/s2.5/5",
            "edition",
        ),
    ],
)
def test_p2_a_wrong_address_is_held_back_though_its_number_is_printed(text, cited, kind):
    assert [p.kind for p in on(text, cited).misplaced] == [kind]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Der Kommentar nennt transAL-2 in Abschnitt 2.2.", f"{JAN}/p3/s2.2/1"),
        (
            "In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8 der Verweise auf das "
            "Bundesgesetz.",
            f"{JUL}/p8/s4.1/1",
        ),
    ],
)
def test_p2_a_document_that_is_the_topic_holds_nothing_back(text, cited):
    assert not on(text, cited)


# --- the third recheck of #189 -------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        (  # P1: the date of another edition behind "des Kommentars"
            "Die Änderungen in Abschnitt 2.4 und in Abschnitt 4.2 des Kommentars per 1. Januar 2026 "
            "treten per 1. Juli 2026 in Kraft.",
            [S24, f"{JUL}/p8/s4.2/1"],
        ),
        (  # P1: the tariff, and a position, as the source of the section
            "Der Tarif nennt in Abschnitt 2.5 die Kürzung der Auftragstaxe um 5 TP.",
            [S25],
        ),
        (
            "Position 1368.00 nennt in Abschnitt 2.5 die Erhöhung von 59.4 TP auf 64.4 TP.",
            [f"{JUL}/p6/s2.5/5"],
        ),
        (  # P1: the ID of one of the passages behind the sentence
            f"Die Änderungen in Abschnitt 2.4 und in Abschnitt 2.5 treten per 1. Juli 2026 in Kraft {S24}",
            [S24, f"{JUL}/p7/s2.5/1"],
        ),
        (f"Die Änderungen in Abschnitt 2.4 treten per 1. Juli 2026 in Kraft {S24}", [S24]),
    ],
)
def test_p1_only_a_whole_sentence_of_a_fixed_form_has_the_exception(text, cited):
    assert {"2.4", "2.5"} & set(on(text, *cited).missing)


@pytest.mark.parametrize(
    "text",
    [
        "Die Voraussetzungen stehen in der KLV unter Abschnitt 3.2.",
        "Gemäss Abschnitt 3.2 im KLV-Anhang ist ein konsekutiver Master-Abschluss erforderlich.",
        "Gemäss Ziffer 1 des Weiterbildungsprogramms ist ein konsekutiver Master-Abschluss nötig.",
        "Laut Kommentar (Abschnitt 3.2 des Weiterbildungsprogramms) ist ein Master-Abschluss nötig.",
        "Laut Kommentar (Abschnitt 3.2 des Tarifvertrags) ist ein Master-Abschluss nötig.",
    ],
)
def test_p2_a_section_given_to_another_document_is_held_back(text):
    assert [p.kind for p in on(text, f"{JAN}/p5/s3.2/1").misplaced] == ["other_document"]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Die KLV wird in Abschnitt 3.2 erwähnt.", f"{JAN}/p5/s3.2/1"),
        (
            "Kürzung der Auftragstaxe in TP gemäss dieser Seite: 5 (von 21.6 auf 16.6 TP).",
            f"{JUL}/p6/s2.5/5",
        ),
    ],
)
def test_p2_a_document_or_a_page_that_is_only_mentioned_holds_nothing_back(text, cited):
    assert not on(text, cited)


# --- the fourth recheck of #189 ------------------------------------------------------------------


@pytest.mark.parametrize(
    "rest",
    [
        "Seite: 5 (letzter Absatz).",  # P1: the passage stands on page 6
        "Die KLV wird in Ziffer 5 entsprechend angepasst.",  # P1: a place in another document
        "Dies sind 5 TP.",  # no address, and printed: still one number too many
        "Dies steht auf Seite fünf.",
        "Sie gilt seit Januar.",
        "Das ist die Hälfte.",
        "Das steht auf Seite eins.",  # P1 of the fifth recheck, as the next one
        "Die neue Taxe beträgt null TP.",
        "Das Projekt transAL-5 läuft weiter.",
    ],
)
def test_p1_no_number_may_follow_a_sentence_with_the_exception(rest):
    own = "Abschnitt 2.5 beschreibt die Kürzung der Auftragstaxe um 5 TP."

    assert not on(f"{own} Die Einsparungen werden künftig überwacht.", S25)
    assert not on(f"{IN_FORCE.format('Abschnitt 2.4')} Das Projekt transAL-2 läuft weiter.", S24)
    assert "2.5" in on(f"{own} {rest}", S25).missing


@pytest.mark.parametrize(
    ("text", "cited", "kind"),
    [
        (
            "Die KLV wird angepasst und verlangt in Abschnitt 3.2 einen konsekutiven Master-Abschluss.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        (
            "Gemäss Ziffer 1 der aktuellen KLV-Fassung ist ein konsekutiver Master-Abschluss nötig.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        ("Seite: 5 (letzter Absatz): Die Auftragstaxe wird um 5 TP gekürzt.", S25, "page"),
    ],
)
def test_p2_an_address_beside_a_mention_or_a_bracket_is_read(text, cited, kind):
    assert [p.kind for p in on(text, cited).misplaced] == [kind]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Im Kommentar wird die KLV unter Abschnitt 3.2 erwähnt.", f"{JAN}/p5/s3.2/1"),
        (
            "Der Kommentar erwähnt in Abschnitt 3.2 die Krankenpflege-Leistungsverordnung (KLV).",
            f"{JAN}/p5/s3.2/1",
        ),
        (
            "In einigen Positionen fehlte die Ziffer 8 des Verweises auf das Medizinalberufegesetz.",
            f"{JUL}/p8/s4.1/1",
        ),
        (
            "Laut Kommentar (Abschnitt 2.2 der Januarausgabe 2026) beträgt der Tarif der Position "
            "1619.00 neu 63.3 TP.",
            f"{JAN}/p3/s2.2/1",
        ),
    ],
)
def test_p2_the_commentary_that_mentions_a_document_keeps_its_section(text, cited):
    assert not on(text, cited)


def test_only_words_of_recorded_answers_may_follow_a_sentence_with_the_exception():
    """No list of number words is complete, so the words that may follow are listed: each word of
    both editions besides them ends the exception."""
    own = IN_FORCE.format("Abschnitt 2.4")
    words = {w for p in RECORDS.values() for w in re.findall(r"[\w.-]*\w", p["text"])}
    left = {w for w in words if number_guard._own_section(f"{own} Das {w} läuft.", [RECORDS[S24]])}

    assert left <= set(number_guard.MAY_FOLLOW)
    assert not [w for w in number_guard.MAY_FOLLOW if re.search(r"\d", w) and w != "transAL-2"]


# --- the fifth recheck of #189: the addresses ----------------------------------------------------


@pytest.mark.parametrize(
    ("text", "cited", "kind"),
    [
        (
            "Laut Kommentar (Abschnitt 2.2 der Juliausgabe 2026) beträgt der Tarif der Position "
            "1619.00 neu 63.3 TP.",
            f"{JAN}/p3/s2.2/1",
            "edition",
        ),
        (
            "Gemäss Abschnitt 3.2 der Originalfassung der KLV ist ein Master-Abschluss nötig.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        (
            "Gemäss Abschnitt 3.2 in den Anhängen der KLV ist ein Master-Abschluss nötig.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        (
            "Gemäss Ziffer 2 des Artikels 42 der KLV ist ein Master-Abschluss nötig.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        (
            "Die Anforderungen sind in der KLV unter Abschnitt 3.2 aufgeführt.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        (
            "Laut Kommentar stehen die Voraussetzungen in der KLV unter Abschnitt 3.2.",
            f"{JAN}/p5/s3.2/1",
            "other_document",
        ),
        ("Seite: 5 (von 10). Die Auftragstaxe wird um 5 TP gekürzt.", S25, "page"),
    ],
)
def test_p2_the_words_that_give_an_address_to_its_document_are_read(text, cited, kind):
    assert kind in [p.kind for p in on(text, cited).misplaced]


@pytest.mark.parametrize(
    ("text", "cited"),
    [
        ("Die KLV wird in Abschnitt 3.2 ausdrücklich erwähnt.", f"{JAN}/p5/s3.2/1"),
        (
            "Kürzung der Auftragstaxe in TP gemäss dieser Seite: 5 (bisher 21.6, neu 16.6).",
            f"{JUL}/p6/s2.5/5",
        ),
    ],
)
def test_p2_a_mention_with_an_adverb_and_an_amount_before_a_bracket_pass(text, cited):
    assert not on(text, cited)
