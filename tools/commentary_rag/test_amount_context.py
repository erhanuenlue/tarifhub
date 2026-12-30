"""Offline tests for amount_context: whose an amount is, and whether it was decided.

The passages are the commentary of 1 July 2026 as the product holds it (sections 2.4 and 2.5) and one
section written here, so that the rule is not read from a single document. The statements are written
for these tests; none is from an answer Erhan judged.
"""

from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import amount_context
import attribution
import passage_replay
from test_answer_gate import SCREENING, TAXE, _july_product, claim

ROUND_TABLE, DECISION, SURCHARGES, REASONS, BEFORE, OLD_TARIFF, STEP, OWN, OWN_NEXT = (
    f"2026-07-01/p{p}" for p in ("4/s2.4/1", "4/s2.4/2", "4/s2.4/3", "5/s2.4/2", "5/s2.4/3", "6/s2.5/2", "6/s2.5/5", "9/s9.1/1", "9/s9.1/2")
)
TEXTS = {
    ROUND_TABLE: (
        "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der Auftragstaxe zu überprüfen "
        "und entsprechend anzupassen, etwa mittels einer Reduktion per 1. Juli 2026 um CHF 10.-, um sicherzustellen, "
        "dass der Verzicht auf «fees for service» nicht zu höheren Entschädigungen der Laboratorien führt. Mit dieser "
        "Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden."
    ),
    DECISION: (
        "Nach Anhören der zuständigen ausserparlamentarischen Kommission (EAMGK-AL) hat das EDI entschieden, den "
        "Vorschlag aufzunehmen, die Umsetzung jedoch verursachergerechter zu gestalten: mittels Kürzung des Tarifs der "
        "Auftragstaxe um CHF 5.-, was zu Einsparungen von rund CHF 42,5 Millionen führt, sowie mittels Kürzung der "
        "Tarife der 10 umsatzstärksten Analysepositionen, was ebenfalls zu Einsparungen von rund CHF 42,5 Millionen "
        "führt."
    ),
    SURCHARGES: (
        "Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der Zuschläge 4707.10 und "
        "4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst."
    ),
    REASONS: (
        "Die Gründe für die Tarifsenkungen sind folgende: • Vorsichtig geschätzt wird, dass bei rund der Hälfte der "
        "abgerechneten Auftragstaxen eine «fee for service» von rund CHF 8 bis 10.- vergütet wurde. Unter "
        "Berücksichtigung des Gebots der Wirtschaftlichkeit und Billigkeit erscheint diesbezüglich eine Kürzung des "
        "Tarifs der Auftragstaxe um CHF 5.- sachgerecht. • Von 2019 bis 2023 nahmen die von Privat- und "
        "Spitallaboratorien durchgeführten Laboranalysen um 22,0 % respektive 28,5 % zu."
    ),
    BEFORE: (
        "In den letzten Jahren wurden bereits mehrere tarifsenkende Massnahmen umgesetzt (lineare Senkung sämtlicher "
        "Tarifpositionen um 10 % mit Ausnahme der Schnellen Analysen), welche allein im Jahr 2023 bei einem "
        "Kostenvolumen der Analysenliste von knapp CHF 2 Milliarden zu Einsparungen von rund CHF 320 Millionen geführt "
        "haben."
    ),
    OLD_TARIFF: (
        "Die Position 1368.00 «Neugeborenen-Screening» wird nur in einem Labor angeboten. Diese Eigenheiten haben es "
        "ermöglicht, den am 1. Juli 2025 in Kraft getretenen Tarif von 59.4 Taxpunkten (TP) zu berechnen. Das "
        "Labor kann pro Auftrag je einmal die Position 1368.00 zu 59.4 TP sowie die Position 4700.00 «Auftragstaxe» zu "
        "21.6 TP verrechnen, was einer totalen Vergütung von CHF 81.- pro Analyse entspricht."
    ),
    STEP: (
        "Die gesamte Vergütung wird beibehalten, indem der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht "
        "wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird."
    ),
    OWN: (
        "Der Verband beantragte, die Position 8101.00 «Kapillarblutentnahme» um 4 TP anzuheben. Dadurch entstünden "
        "Mehrkosten von rund 3 Millionen Franken. Die Position 8102.00 «Probentransport» wird um 2 TP angehoben. Diese "
        "Anpassung kostet rund 1,2 Millionen Franken."
    ),
    OWN_NEXT: "Das EDI hat beschlossen, dem Antrag zu folgen und die 4700.00 «Auftragstaxe» um 4 TP anzuheben.",
}  # fmt: skip
RECORDS = {
    pid: {"passage_id": pid, "edition": "2026-07-01", "section": pid.split("/s")[1].split("/")[0], "text": text}
    for pid, text in TEXTS.items()
}
OTHER, PROPOSED = attribution.UNCLEAR_SUBJECT, amount_context.PROPOSED


CHANGES = {"1368.00": [{"field": "tax_points", "from_value": "59.4", "to_value": "64.4"}]}


def held(statements, *asked: str, by: str = "judges") -> dict[int, str]:
    """What the rule withholds of statements that everything else released, with the cause."""
    claims = [{"text": text, "citations": list(cited)} for text, *cited in statements]
    rows = [{"where": "claims", "index": n, "released": True, "confirmed_by": by} for n in range(len(claims))]
    positions = [{"bag_code": code, "designation": "", "changes": CHANGES.get(code, [])} for code in asked]
    found = amount_context.withheld(claims, rows, positions, RECORDS)
    return {n: h.cause for n, h in found.items()}


@pytest.mark.parametrize(
    ("asked", "text", "cited"),
    [
        ("1749.00", "Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden.", ROUND_TABLE),
        ("1314.00", "Erwartet wird eine jährliche Einsparung von CHF 85 Millionen.", ROUND_TABLE),
        ("1374.00", "Der Tarif wird um CHF 5.- gekürzt.", DECISION),
        ("1446.10", "Der Tarif sinkt um 5 Franken, was als sachgerecht gilt.", REASONS),
        ("3396.00", "Pro Tag sind künftig höchstens 13 TP möglich.", SURCHARGES),
        ("4700.00", "Der frühere Tarif lag bei 59.4 Taxpunkten.", OLD_TARIFF),
        ("8101.00", "Diese Anpassung kostet rund 1,2 Millionen Franken.", OWN),
        ("1749.00", "Damit sollen rund 85 Millionen CHF eingespart werden.", ROUND_TABLE),
        ("1368.00", "Bisher wurden 21.6 TP vergütet.", OLD_TARIFF),
        ("1368.00", "Der Tarif sinkt um 5 TP.", STEP),
    ],
)
def test_an_amount_of_another_position_is_withheld(asked, text, cited):
    assert held([(text, cited)], asked) == {0: OTHER}


@pytest.mark.parametrize(
    ("asked", "text", "cited"),
    [
        ("1749.00", "Die Kürzung bei den zehn umsatzstärksten Positionen spart rund CHF 42,5 Millionen.", DECISION),
        ("1314.00", "Beide Massnahmen sparen je rund CHF 42,5 Millionen.", DECISION),
        ("1006.00", "Frühere Massnahmen sparten allein 2023 rund CHF 320 Millionen.", BEFORE),
        ("4707.20", "Pro Tag sind künftig höchstens 13 TP möglich.", SURCHARGES),
        ("1368.00", "Der frühere Tarif lag bei 59.4 Taxpunkten.", OLD_TARIFF),
        ("1749.00", "Der Tarif der Auftragstaxe wird um CHF 5.- gekürzt.", DECISION),
        ("1749.00", "Von 2019 bis 2023 nahmen die Laboranalysen um 22,0 % respektive 28,5 % zu.", REASONS),
        ("8102.00", "Diese Anpassung kostet rund 1,2 Millionen Franken.", OWN),
        ("1368.00", "Pro Analyse werden insgesamt CHF 81.- vergütet.", OLD_TARIFF),
        ("1368.00", "Der Tarif steigt um 5 TP, damit die gesamte Vergütung gleich bleibt.", STEP),
    ],
)
def test_an_amount_that_is_the_asked_one_s_or_open_or_named_stays(asked, text, cited):
    assert held([(text, cited)], asked) == {}


def test_the_statement_before_it_does_not_assign_another_positions_savings():
    cut = ("Die Position 1749.00 gehört zu den umsatzstärksten.", DECISION)
    named = ("Der Runde Tisch empfahl, die Auftragstaxe stärker zu kürzen.", ROUND_TABLE)
    saving = ("Mit dieser Massnahme sollten jährlich rund CHF 85 Millionen eingespart werden.", ROUND_TABLE)

    assert held([named, cut, saving], "1749.00") == {2: OTHER}


@pytest.mark.parametrize(
    ("asked", "text", "cited"),
    [
        ("4700.00", "Der Tarif der Auftragstaxe wird per 1. Juli 2026 um CHF 10.- reduziert.", ROUND_TABLE),
        ("4700.00", "Mit der Kürzung der Auftragstaxe werden jährlich rund CHF 85 Millionen eingespart.", ROUND_TABLE),
        ("8101.00", "Die Position 8101.00 wird um 4 TP angehoben.", OWN),
        ("8101.00", "Das verursacht Mehrkosten von rund 3 Millionen Franken.", OWN),
    ],
)
def test_a_proposal_told_as_the_decision_is_withheld(asked, text, cited):
    assert held([(text, cited)], asked) == {0: PROPOSED}


@pytest.mark.parametrize(
    ("asked", "text", "cited"),
    [
        ("4700.00", "Der Runde Tisch empfahl eine Reduktion der Auftragstaxe um CHF 10.-.", ROUND_TABLE),
        ("4700.00", "Bei einer Reduktion um CHF 10.- würden rund CHF 85 Millionen eingespart.", ROUND_TABLE),
        ("4700.00", "Das EDI kürzt die Auftragstaxe um CHF 5.-.", DECISION),
        ("4700.00", "Die Auftragstaxe wird um 4 TP angehoben.", OWN_NEXT),
        ("4700.00", "Empfohlen wurde, die Auftragstaxe um CHF 10.- zu kürzen.", ROUND_TABLE),
        ("8102.00", "Die Position 8102.00 wird um 2 TP angehoben.", OWN),
    ],
)
def test_a_proposal_called_one_and_a_decision_stay(asked, text, cited):
    assert held([(text, cited)], asked) == {}


def test_a_forecast_on_its_own_does_not_establish_a_proposal():
    saving = ("Damit sollten jährlich rund CHF 85 Millionen eingespart werden.", ROUND_TABLE)

    assert held([saving], "4700.00") == {0: PROPOSED}


def test_one_decided_place_among_the_cited_passages_is_enough():
    text = "Die Auftragstaxe wird um 4 TP angehoben."

    assert held([(text, OWN)], "4700.00") == {0: PROPOSED}
    assert held([(text, OWN, OWN_NEXT)], "4700.00") == {}


def test_what_the_code_confirmed_against_the_position_s_record_stays():
    assert held([("Der Tarif wird um CHF 5.- gekürzt.", DECISION)], "1749.00", by="brief") == {}



@pytest.mark.parametrize(
    "text",
    [
        "Die Auftragstaxe wird um CHF 10.- statt um CHF 5.- gesenkt.",
        "Die Auftragstaxe wird nicht um CHF 5.-, sondern um CHF 10.- gesenkt.",
        "Die Auftragstaxe wird nicht nur um CHF 10.- gesenkt.",
        "Das EDI wollte sparen und senkt die Auftragstaxe um CHF 10.-.",
        "Der Runde Tisch wollte sparen, darum sinkt die Auftragstaxe um CHF 10.-.",
        "Um die Ziele des Runden Tisches zu erreichen, wird die Auftragstaxe um CHF 10.- reduziert.",
        "Das Ziel des Runden Tisches wird umgesetzt: Die Auftragstaxe sinkt um CHF 10.-.",
        "Die ursprüngliche Taxe sinkt um CHF 10.-.",
        "Die Auftragstaxe wird wie angestrebt um CHF 10.- reduziert.",
        "Die Auftragstaxe wird, wie vom Runden Tisch empfohlen, um CHF 10.- reduziert.",
    ],
)
def test_the_same_words_around_a_proposal_told_as_the_decision_do_not_save_it(text):
    assert held([(text, ROUND_TABLE, DECISION)], "4700.00") == {0: PROPOSED}


def test_a_statement_that_starts_anew_with_its_position_is_read_alone():
    proposal = ("Der Runde Tisch empfahl eine Kürzung.", ROUND_TABLE)

    assert held([proposal, ("Die Auftragstaxe wird um CHF 10.- reduziert.", ROUND_TABLE)], "4700.00") == {1: PROPOSED}



@pytest.mark.parametrize(
    "text",
    [
        "Für die Auftragstaxe beschloss das EDI CHF 10.- statt der vorgeschlagenen CHF 5.-.",
        "Die Empfehlung lag vor. Das EDI kürzte die Auftragstaxe um CHF 10.-.",
        "Trotz der Empfehlung wird die Auftragstaxe um CHF 10.- gekürzt.",
        "Die Auftragstaxe wird entgegen dem Vorschlag um CHF 10.- gekürzt.",
        "Auf Empfehlung des Runden Tisches wurde die Auftragstaxe um CHF 10.- gekürzt.",
        "Der Runde Tisch empfahl eine Kürzung, aber beschlossen wurde eine Senkung um CHF 10.-.",
        "Der Runde Tisch riet dazu, die Auftragstaxe um CHF 10.- zu kürzen. Das EDI kürzte sie um CHF 10.-.",
        "Die Kürzung stand zur Diskussion, dann wurde die Auftragstaxe um CHF 10.- gesenkt.",
        "Das EDI kürzte die Auftragstaxe um CHF 10.-, obwohl eine Kürzung um CHF 5.- zur Diskussion stand.",
        "Der Runde Tisch forderte eine Überprüfung, das EDI kürzte die Auftragstaxe um CHF 10.-.",
        "Geplant war eine Reduktion um CHF 5.-, beschlossen wurde eine um CHF 10.-.",
    ],
)
def test_a_proposal_word_does_not_cover_a_separate_decision(text):
    assert held([(text, ROUND_TABLE, DECISION)], "4700.00") == {0: PROPOSED}


def test_a_fee_range_is_not_a_decision_to_lower_the_tariff_by_its_upper_bound():
    fee = "Bei rund der Hälfte der Auftragstaxen wurde eine Gebühr von CHF 8 bis 10.- vergütet."
    decision = "Das EDI kürzte die Auftragstaxe um CHF 10.-."
    assert held([(fee, ROUND_TABLE, REASONS)], "4700.00") == {}
    assert held([(decision, ROUND_TABLE, REASONS)], "4700.00") == {0: PROPOSED}


def test_naming_the_wrong_position_does_not_make_the_amount_its_own():
    right = "Der Tarif der Position 1368.00 steigt um 5 TP."
    wrong = "Der Tarif der Position 1368.00 sinkt um 5 TP."
    assert held([(right, STEP), (wrong, STEP)], "1368.00", "4700.00") == {1: OTHER}



@pytest.mark.parametrize(
    "decision",
    [
        "Das EDI senkte die Auftragstaxe um CHF 10.-.",
        "Der Tarif sinkt um CHF 10.-.",
        "Dadurch werden jährlich CHF 85 Millionen eingespart.",
    ],
)
def test_a_forecast_cannot_turn_into_an_implemented_cut(decision):
    proposal = "Der Runde Tisch empfahl eine Senkung der Auftragstaxe um CHF 10.-."
    assert held([(f"{proposal} {decision}", ROUND_TABLE)], "4700.00") == {0: PROPOSED}
    assert held([(proposal, ROUND_TABLE), (decision, ROUND_TABLE)], "4700.00") == {1: PROPOSED}


@pytest.mark.parametrize(
    ("text", "reported"),
    [
        ("Die Auftragstaxe wird um CHF 10.- gekürzt, wie vom Runden Tisch empfohlen.", False),
        ("Die Auftragstaxe wurde um CHF 10.- reduziert (Empfehlung des Runden Tisches).", False),
        ("Das EDI setzte die vorgeschlagene Kürzung um CHF 10.- um.", False),
        ("Die empfohlene Kürzung der Auftragstaxe um CHF 10.- tritt in Kraft.", False),
        ("Die vorgeschlagene Kürzung der Auftragstaxe um CHF 10.- wird umgesetzt.", False),
    ],
)
def test_a_recommendation_and_its_implementation_are_different_claims(text, reported):
    assert held([(text, ROUND_TABLE, DECISION)], "4700.00") == ({} if reported else {0: PROPOSED})


def test_every_amount_in_both_commentaries_has_the_expected_owners():
    """One entry per occurrence. Empty owners mean a group, two owners a pair or their total."""
    records = passage_replay.inputs()["after"]
    known = attribution.names(records)

    def names(text):
        return attribution._named(text, [], known)

    screening, fee = "1368.00", "4700.00"
    supplements = "4707.10 4707.20"
    expected = {
        "2026-01-01/p3/s2.2/1": [("TP 84", "1619.00"), ("TP 75.6", "1619.00"), ("TP 63.3", "1619.00")],
        "2026-01-01/p4/s2.3/1": [("TP 78.3", "3417.00"), ("TP 90", "3418.00")],
        ROUND_TABLE: [("CHF 10", fee), ("CHF 85", fee)],
        DECISION: [("CHF 5", fee), ("CHF 42.5", fee), ("CHF 42.5", "")],
        SURCHARGES: [("TP 18", supplements), ("TP 13", supplements)],
        REASONS: [("CHF 8-10", fee), ("CHF 5", fee)],
        BEFORE: [("CHF 2", ""), ("CHF 320", "")],
        OLD_TARIFF: [("TP 59.4", screening), ("TP 59.4", screening), ("TP 21.6", fee), ("CHF 81", "1368.00 4700.00")],
        "2026-07-01/p6/s2.5/3": [("CHF 10", fee), ("CHF 85", fee), ("TP 10", fee)],
        "2026-07-01/p6/s2.5/4": [("TP 5", fee)],
        STEP: [
            ("TP 59.4", screening), ("TP 21.6", fee), ("TP 59.4", screening), ("TP 64.4", screening),
            ("TP 5", fee), ("TP 21.6", fee), ("TP 16.6", fee),
        ],
    }
    actual = {}
    for pid, record in records.items():
        for (unit, value), places in amount_context._places([record["text"]], names).items():
            label = f"{unit} {value:f}" if isinstance(value, Decimal) else "CHF 8-10"
            for place in places:
                actual.setdefault(pid, []).append((label, " ".join(sorted(place.owners))))
    assert {pid: sorted(rows) for pid, rows in actual.items()} == {pid: sorted(rows) for pid, rows in expected.items()}


# Right, and withheld on purpose. In a sequence this refers to the last statement.
RIGHT_AND_WITHHELD_ON_PURPOSE = [
    ("4700.00", [("Statt um CHF 10.- wird der Tarif der Auftragstaxe nur um CHF 5.- gesenkt.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Die Auftragstaxe wird nicht um CHF 10.-, sondern um CHF 5.- gesenkt.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Das EDI senkt die Auftragstaxe um CHF 5.- und nicht um die ursprünglich vorgesehenen CHF 10.-.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Der Runde Tisch wollte die Auftragstaxe um CHF 10.- senken.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Der Runde Tisch regte an, die Auftragstaxe um CHF 10.- zu senken.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Ziel des Runden Tisches waren Einsparungen von rund CHF 85 Millionen pro Jahr.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Angestrebt waren Einsparungen von rund CHF 85 Millionen.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Der Runde Tisch wollte, dass die Auftragstaxe um CHF 10.- gesenkt wird.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Der Runde Tisch riet dazu, die Auftragstaxe um CHF 10.- zu kürzen.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Der Runde Tisch forderte, die Auftragstaxe um CHF 10.- zu senken.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Eine Kürzung um CHF 10.- stand zur Diskussion.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Geplant war eine Kürzung der Auftragstaxe um CHF 10.-.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Ursprünglich war eine Reduktion um CHF 10.- vorgesehen.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Für die Auftragstaxe beschloss das EDI CHF 5.- statt der vorgeschlagenen CHF 10.-.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Die Kürzung um CHF 10.- war eine Empfehlung des Runden Tisches.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Das EDI entschied sich gegen die empfohlene Kürzung um CHF 10.-.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Der Runde Tisch empfahl eine Senkung der Auftragstaxe um CHF 10.-. Die jährliche Einsparung wurde auf CHF 85 Millionen geschätzt.", ROUND_TABLE)]),
    ("4700.00", [("Der Runde Tisch empfahl eine Senkung der Auftragstaxe um CHF 10.-. Bei einer Senkung um CHF 10.- bliebe ein Fehlbetrag.", ROUND_TABLE)]),
    ("4700.00", [("Die Auftragstaxe sollte nach dem Vorschlag des Runden Tisches um CHF 10.- sinken.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Wie vom Runden Tisch empfohlen, sollte die Auftragstaxe um CHF 10.- sinken.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Die vorgeschlagene Reduktion der Auftragstaxe um CHF 10.- wurde nicht beschlossen.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Das EDI setzte die vorgeschlagene Kürzung um CHF 10.- nicht um.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Die empfohlene Kürzung der Auftragstaxe um CHF 10.- tritt nicht in Kraft.", ROUND_TABLE, DECISION)]),
    ("4700.00", [("Die vorgeschlagene Kürzung der Auftragstaxe um CHF 10.- wird nicht umgesetzt.", ROUND_TABLE, DECISION)]),
    ("8101.00", [("Beantragt war eine Anhebung der Position 8101.00 um 4 TP.", OWN)]),
    ("1749.00", [
        ("Die Position 1749.00 gehört zu den umsatzstärksten.", DECISION),
        ("Der Runde Tisch empfahl, die Auftragstaxe stärker zu kürzen.", ROUND_TABLE),
        ("Mit dieser Massnahme sollten jährlich rund CHF 85 Millionen eingespart werden.", ROUND_TABLE),
    ]),
    ("4700.00", [
        ("Der Runde Tisch empfahl eine Kürzung der Auftragstaxe um CHF 10.-.", ROUND_TABLE),
        ("Damit sollten jährlich rund CHF 85 Millionen eingespart werden.", ROUND_TABLE),
    ]),
    ("4700.00", [
        ("Der Runde Tisch empfahl eine Kürzung.", ROUND_TABLE),
        ("Einsparungen von CHF 85 Millionen waren das Ziel.", ROUND_TABLE),
    ]),
    ("1368.00", [("Zum Ausgleich der tieferen Auftragstaxe steigt der Tarif von 59.4 TP auf 64.4 TP.", "2026-07-01/p6/s2.5/5")]),
    ("1368.00", [("Zusammen mit der Auftragstaxe von 21.6 TP ergab der Tarif von 59.4 TP insgesamt CHF 81.-.", "2026-07-01/p6/s2.5/2")]),
    ("1368.00", [("Der Tarif der Position 1368.00 steigt um 5 TP, um die tiefere Taxe auszugleichen.", "2026-07-01/p6/s2.5/5")]),
    ("4700.00", [("Nach dem Vorschlag des Runden Tisches würde die Auftragstaxe um CHF 10.- gekürzt.", "2026-07-01/p4/s2.4/1")]),
    ("4700.00", [("Nach dem Vorschlag des Runden Tisches wäre die Auftragstaxe um CHF 10.- tiefer.", "2026-07-01/p4/s2.4/1")]),
    ("4700.00", [("Der Runde Tisch rechnete mit jährlichen Einsparungen von rund CHF 85 Millionen.", "2026-07-01/p4/s2.4/1")]),
    ("1368.00", [("Das Labor warnte, eine Reduktion der Auftragstaxe um 10 TP gefährde die Durchführung des Neugeborenen-Screenings.", "2026-07-01/p6/s2.5/3")]),
    ("4700.00", [("Das EDI kürzt die Auftragstaxe um CHF 5.-, weil bei rund der Hälfte der Aufträge CHF 8 bis 10.- an Ärztinnen und Ärzte zurückflossen.", "2026-07-01/p4/s2.4/1", "2026-07-01/p4/s2.4/2", "2026-07-01/p5/s2.4/2")]),
    *[("1006.00", [
        ("Der Tarif der Position 1006.00 sinkt um 20 %.", "2026-07-01/p5/s2.4/1"),
        (hidden, ROUND_TABLE),
        ("Diese Reduktion soll sicherstellen, dass der Verzicht auf «fees for service» nicht "
         "zu höheren Entschädigungen der Laboratorien führt.", ROUND_TABLE),
        ("Für die Auftragstaxe empfahl der Runde Tisch eine Kürzung um CHF 10.-.", ROUND_TABLE),
        ("Damit sollten jährlich rund CHF 85 Millionen eingespart werden.", ROUND_TABLE),
    ]) for hidden in ("Die Auftragstaxe wird um CHF 10.- reduziert.", "Die Auftragstaxe wird (<passage id=")],
]


@pytest.mark.parametrize(("asked", "statements"), RIGHT_AND_WITHHELD_ON_PURPOSE)
def test_right_and_withheld_on_purpose(asked, statements):
    if asked == "8101.00":  # the invented section
        assert held(statements, asked) == {0: PROPOSED}
        return
    position = {"4700.00": TAXE, "1368.00": SCREENING}.get(asked, {"bag_code": asked, "designation": ""})
    gated = _july_product(position, [claim(text, *pids) for text, *pids in statements])
    last = gated.protocol["gate"]["statements"][-1]
    assert not last["released"] and last["cause"] in (OTHER, PROPOSED)


def test_a_forecast_can_continue_the_same_proposal():
    text = ("Der Runde Tisch empfahl eine Senkung der Auftragstaxe um CHF 10.-. "
            "So sollten Fehlanreize entfallen. Damit sollten jährlich CHF 85 Millionen eingespart werden.")
    assert held([(text, ROUND_TABLE)], "4700.00") == {}


def test_only_the_two_adjacent_surcharges_share_the_limit():
    text = "Wegen der Kürzung der Auftragstaxe sinkt die Grenze für 4707.10 und 4707.20 von 18 auf 13 TP."
    assert held([(text, SURCHARGES)], "4707.10") == {}
