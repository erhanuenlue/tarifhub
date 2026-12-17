"""Offline tests for brief_confirmation: which claims the code confirms against the officially
confirmed brief, and which it refuses (issue #182, part A).

The positions are the real briefs of July 2026 as the import stored them (the console's fixture
``analyst-comparison.json``): 4700.00 from 21.6 to 16.6 TP (amendment page 25), 1368.00 from 59.4
to 64.4 TP (page 11), 6107.35 with its tax points kept and "SR 11.11" changed to "SR 811.11" in the
column Limitationen (page 28). The claims are verbatim from recorded runs where an ID says so, else
written by hand; every expected outcome is read by hand against those figures.
"""

from __future__ import annotations

import copy
import json
import sys
from itertools import permutations
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import brief_confirmation as bc
import product_evidence as pe

CONSOLE = Path(__file__).resolve().parents[2] / "apps/tarifguard/tests/fixtures"
STORED = json.loads((CONSOLE / "analyst-comparison.json").read_text(encoding="utf-8"))["positions"]
JAN, JUL = "2026-01-01", "2026-07-01"
AMENDMENT = "ea19b151"  # the first digits of the amendment document's SHA-256
TAXE, SCREENING, MICROARRAY = (STORED[c]["item"] for c in ("4700.00", "1368.00", "6107.35"))
ANCHORS = [a for p in STORED.values() for a in p["anchors"]]
ALL = [TAXE, SCREENING, MICROARRAY]


def confirm(text: str, positions=(TAXE,), anchors=ANCHORS):
    """The outcome for one claim about the change into the edition of 1 July 2026."""
    return bc.confirm(text, list(positions), anchors=anchors, editions=[JUL])


RUN2_CLAIM_1 = (  # ca-20261214T232220Z-a8be2e43, Aussage 1
    "Laut Kommentar der Ausgabe 2026-07-01 wird der Tarif der Auftragstaxe (Position 4700.00) um "
    "5 TP gesenkt, von 21.6 TP auf 16.6 TP."
)


def test_the_core_fact_of_the_demo_question_is_confirmed_with_its_amendment_page():
    found = confirm(RUN2_CLAIM_1)

    assert found, found
    assert found.positions == ("4700.00",)
    (anchor,) = found.anchors
    assert (anchor["claim"], anchor["page"], anchor["edition"]) == ("official_amendment", 25, JUL)
    assert anchor["document_sha256"].startswith(AMENDMENT)


TRUE_FACTS = [  # every one states only what the briefs verify
    "Zum 1. Juli 2026 wurde der Tarif der Position 4700.00 «Auftragstaxe» von 21.6 Taxpunkten (TP) "
    "auf 16.6 TP reduziert.",  # 855d71
    "Position 4700.00 (Auftragstaxe): Die Taxpunkte wurden von 21.6 auf 16.6 reduziert.",  # 2e5fa4
    "Per 1. Juli 2026 wurde die Position 4700.00 «Auftragstaxe» von 21.6 auf 16.6 Taxpunkte "
    "reduziert.",  # 84b3f7
    "Die Auftragstaxe (Position 4700.00) wird von 21.6 TP auf 16.6 TP reduziert (Ausgabe "
    "2026-07-01).",  # c834e8
    "Die Position 4700.00 (Auftragstaxe) wird von 21.6 TP auf 16.6 TP reduziert (um 5 TP).",
    "Zum 1. Juli 2026 wird der Tarif der Position 1368.00 (Neugeborenen-Screening auf "
    "Phenylketonurie, Galaktosämie, ...) von 59.4 TP auf 64.4 TP erhöht.",  # b7df9d
    "Der Tarif der Position 4700.00 sinkt von 21,6 TP auf 16,6 TP, der Tarif der Position 1368.00 "
    "steigt von 59.4 TP auf 64.4 TP.",
    "4700.00: 21.6 → 16.6 TP.",
    "Die Taxpunkte der Position 6107.35 bleiben unverändert.",
    "Die Positionen 4700.00 und 1368.00 werden per 1. Juli 2026 geändert.",
    "Zur Position 4700.00 «Auftragstaxe» wurden die Taxpunkte von 21.6 auf 16.6 reduziert.",  # fffeed
    # the three true forms the recheck found refused
    "Die Positionen 4700.00 und 1368.00 werden in der Ausgabe 2026-07-01 geändert.",
    "Die Tarife von Position 4700.00 und von Position 1368.00 werden per 1. Juli 2026 geändert.",
    "Für Position 4700.00 und für Position 1368.00 wird per 1. Juli 2026 der Tarif geändert.",
    "Bei Position 4700.00 wird die Auftragstaxe per 1. Juli 2026 von 21,6 TP auf 16,6 TP gesenkt.",
]


@pytest.mark.parametrize("text", TRUE_FACTS)
def test_a_claim_that_states_only_verified_facts_is_confirmed(text):
    found = confirm(text, ALL)

    assert found, found
    assert {a["claim"] for a in found.anchors} == {"official_amendment"}
    assert {a["position"] for a in found.anchors} == set(found.positions)


CONTROLS = [  # acceptance 2: a verified step never carries what stands beside it
    # cc05fe: the reason of the increase of 1368.00 given for the reduction of 4700.00
    "Die Auftragstaxe für die Position 4700.00 wird von 21.6 TP auf 16.6 TP reduziert, wobei die "
    "Begründung darin besteht, dass die Argumente zur Reduktion der Auftragstaxe im spezifischen "
    "Falle des Neugeborenen-Screenings nicht zutreffen und die gesamte Vergütung für das "
    "Neugeborenen-Screening Schweiz beibehalten wird, indem der Tarif für die Position 1368.00 von "
    "59.4 TP auf 64.4 TP erhöht wird.",
    "Die Auftragstaxe (4700.00) sinkt von 21.6 TP auf 16.6 TP, um die Kosten für das "
    "Neugeborenen-Screening zu decken.",
    "Die Position 4700.00 wird von 21.6 TP auf 16.6 TP reduziert, also um 5 TP, was CHF 10 "
    "entspricht.",
    "Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 16.6 TP. Das stimmt mit dem verifizierten "
    "Brief überein (Änderungsdokument S. 25).",
]


@pytest.mark.parametrize("text", CONTROLS)
def test_a_verified_step_does_not_confirm_a_reason_a_purpose_an_amount_or_a_source(text):
    assert not confirm(text, ALL)


STEP = "wird von 21.6 TP auf 16.6 TP"
MUTATIONS = [  # acceptance 3 and the mutation test of every word class of the closed list
    ("wrong direction", f"Der Tarif der Position 4700.00 {STEP} erhöht."),
    ("wrong direction, noun", "Die Erhöhung der Position 4700.00 von 21.6 TP auf 16.6 TP."),
    ("wrong new value", "Der Tarif der Position 4700.00 wird von 21.6 TP auf 15.6 TP gesenkt."),
    ("reversed step", "Der Tarif der Position 4700.00 wird von 16.6 TP auf 21.6 TP erhöht."),
    ("wrong difference", f"Der Tarif der Position 4700.00 {STEP} gesenkt (um 6 TP)."),
    ("difference in CHF", f"Der Tarif der Position 4700.00 {STEP} gesenkt (um CHF 5.-)."),
    ("percentage", f"Der Tarif der Position 4700.00 {STEP} gesenkt (um 23 %)."),
    ("wrong date", f"Zum 1. Januar 2026 {STEP} der Tarif der Position 4700.00 gesenkt."),
    ("wrong year", f"Der Tarif der Position 4700.00 {STEP} gesenkt, gültig ab 1. Juli 2027."),
    ("month only", f"Der Tarif der Position 4700.00 {STEP} gesenkt, gültig ab Juli 2026."),
    ("end date", f"Der Tarif der Position 4700.00 {STEP} gesenkt bis 1. Juli 2026."),
    ("decision date", f"Die Position 4700.00 {STEP} gesenkt, am 1. Juli 2026 beschlossen."),
    ("wrong edition", f"Laut Kommentar der Ausgabe 2026-01-01 {STEP} die Auftragstaxe gesenkt."),
    ("negation", "Der Tarif der Position 4700.00 wird nicht von 21.6 TP auf 16.6 TP gesenkt."),
    ("negated noun", "Keine Senkung der Position 4700.00 von 21.6 TP auf 16.6 TP."),
    (
        "steps swapped between two positions",
        "Der Tarif der Position 4700.00 steigt von 59.4 TP auf 64.4 TP und der Tarif der Position "
        "1368.00 sinkt von 21.6 TP auf 16.6 TP.",
    ),
    (
        "an elided verb of the wrong direction",
        "Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 16.6 TP und der Position 1368.00 von "
        "59.4 TP auf 64.4 TP.",
    ),
    ("unknown position", f"Der Tarif der Position 4700.10 {STEP} gesenkt."),
    ("an unknown position beside it", f"Die Positionen 4700.00 und 4707.10: {STEP} gesenkt."),
    ("a second position with no step", f"Die Auftragstaxe {STEP} gesenkt für Position 1368.00."),
    ("the other position's designation", f"Position 4700.00 (Neugeborenen-Screening) {STEP} gesenkt."),
    ("unchanged, though changed", "Der Tarif der Position 4700.00 bleibt unverändert."),
    ("unchanged beside its step", f"Der Tarif der Position 4700.00 {STEP} unverändert."),
    ("unchanged as a whole, though its text changed", "Die Position 6107.35 bleibt unverändert."),
    ("unchanged text, though changed", "Der Text der Position 6107.35 bleibt unverändert."),
    ("a tariff change of a text-only position", "Der Tarif der Position 6107.35 wurde geändert."),
    ("a text change of a tariff-only position", "Der Text der Position 4700.00 wurde geändert."),
    (  # true, but the brief's official check compares tax points, not wording: the judges decide
        "a text change",
        "Position 6107.35: Der Text der Spalte Limitationen wurde von SR 11.11 auf SR 811.11 geändert.",
    ),
    ("a remains without unchanged", "Der Tarif der Position 4700.00 bleibt von 21.6 TP auf 16.6 TP."),
    ("a passage", f"Die Position 4700.00 {STEP} gesenkt. Dies wird in der Passage belegt."),
    ("a passage ID", f"Die Position 4700.00 {STEP} gesenkt (2026-07-01/p6/s2.5/5)."),
    ("documented", f"Es ist dokumentiert: Die Position 4700.00 {STEP} gesenkt."),
    ("a reason", f"Die Position 4700.00 {STEP} gesenkt, da der Tarif der Position 1368.00 steigt."),
    ("a plan", "Der Tarif der Position 4700.00 soll von 21.6 TP auf 16.6 TP gesenkt werden."),
    ("a condition", "Wird der Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP gesenkt."),
    ("a question", "Der Tarif der Position 4700.00 wird von 21.6 TP auf 16.6 TP gesenkt?"),
    ("per day", f"Der Tarif der Position 4700.00 {STEP} pro Tag gesenkt."),
    ("an actor", "Das EDI senkte den Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP."),
    ("another document in force", "Der Kommentar tritt per 1. Juli 2026 in Kraft."),
    ("a direction without a step", "Der Tarif der Position 4700.00 wird gesenkt."),
    ("no fact at all", "Die Position 4700.00 (Auftragstaxe)."),
    ("two names for one position", "Die Auftragstaxe ist die Position 1368.00."),
    (
        "the other position's name beside its step",
        "Die Auftragstaxe der Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht.",
    ),
    (
        "the other position's name beside a true date",
        "Die Änderung der Position 4700.00 (Neugeborenen-Screening) tritt per 1. Juli 2026 in Kraft.",
    ),
    ("both directions", f"Die Auftragstaxe {STEP} gesenkt und erhöht."),
    ("a tariff with a date, its change unsaid", "Der Tarif der Position 4700.00 gilt ab 1. Juli 2026."),
    (
        "an unselected position after a true step",
        "Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP. Position 9999.99 bleibt unverändert.",
    ),
    ("a step that names no position", "Der Tarif sinkt von 21.6 TP auf 16.6 TP."),  # three selected
    ("a longer number", "Die Auftragstaxe sinkt von 21.6 TP auf 16.65 TP."),
    ("a spelled number", "Die Auftragstaxe sinkt um fünf TP, von 21.6 TP auf 16.6 TP."),
    ("a dash for a step", "Der Tarif der Position 4700.00: 21.6 TP - 16.6 TP."),
    # a relation between positions, or of a position to itself, is no fact of the brief
    ("renumbered", "Die Position 4700.00 wird per 1. Juli 2026 in Position 1368.00 geändert."),
    ("renumbered, short", "Änderung der Position 4700.00 in 1368.00 per 1. Juli 2026."),
    ("changed by another position", "Die Position 4700.00 wird von der Position 1368.00 geändert."),
    ("changed at another position", "Die Position 4700.00 wird bei der Position 1368.00 geändert."),
    ("changed for another position", "Die Position 4700.00 wird für die Position 1368.00 geändert."),
    ("one position of another", "Die Position 4700.00 der Position 1368.00 wird geändert."),
    ("one position named as another", "Die Position 4700.00 (Position 1368.00) wird geändert."),
    ("turned into a name", f"Die Position 4700.00 {STEP} gesenkt, zur Auftragstaxe geändert."),
    ("turned into tax points", "Die Position 4700.00 wird in Taxpunkte geändert."),
    ("the tariff turned into the position", "Der Tarif wird zur Position 4700.00 geändert."),
    ("the tariff turned into it, turned around", "Zur Position 4700.00 wird der Tarif geändert."),
    ("the tariff changed by the position", "Der Tarif wird von der Position 4700.00 geändert."),
    # the recheck of 15 December: true parts, freely combined into a false whole
    (
        "an effect of one step on another",
        "Die Position 4700.00 sinkt von 21,6 TP auf 16,6 TP und erhöht den Tarif der Position "
        "1368.00 von 59,4 TP auf 64,4 TP.",
    ),
    (
        "an effect of one step on another, named in full",
        "Die Position 4700.00 sinkt von 21,6 TP auf 16,6 TP und erhöht den Tarif der Position "
        "1368.00 (Neugeborenen-Screening auf Phenylketonurie, Galaktosämie, ...) von 59,4 TP auf "
        "64,4 TP.",
    ),
    (
        "an effect of one step on another, passive",
        "Durch die Position 4700.00, von 21.6 TP auf 16.6 TP gesenkt, wird der Tarif der Position "
        "1368.00 von 59.4 TP auf 64.4 TP erhöht.",
    ),
    (
        "one step in the other",
        "Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 16.6 TP bei der Erhöhung der Position "
        "1368.00 von 59.4 TP auf 64.4 TP.",
    ),
    (
        "a position related to itself",
        "Die Position 1368.00 für die Position 1368.00 wird per 1. Juli 2026 geändert.",
    ),
    (
        "a position related to itself, with its step",
        "Der Tarif der Position 4700.00 für die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.",
    ),
    ("a list of one position", "Die Positionen 4700.00 und 4700.00 werden per 1. Juli 2026 geändert."),
    (
        "designations swapped between commas",
        "Die Position 4700.00, das Neugeborenen-Screening, und die Position 1368.00, die "
        "Auftragstaxe, werden per 1. Juli 2026 geändert.",
    ),
    (
        "designations swapped in brackets",
        "Die Positionen 4700.00 (Neugeborenen-Screening) und 1368.00 (Auftragstaxe) werden per 1. "
        "Juli 2026 geändert.",
    ),
    (
        "designations swapped before the numbers",
        "Das Neugeborenen-Screening (Position 4700.00) sinkt von 21.6 TP auf 16.6 TP.",
    ),
    (
        "another position's designation in the predicate",
        "Bei Position 4700.00 wird das Neugeborenen-Screening von 21.6 TP auf 16.6 TP gesenkt.",
    ),
    (
        "the wrong edition in a list",
        "Die Positionen 4700.00 und 1368.00 werden in der Ausgabe 2026-01-01 geändert.",
    ),
    (
        "a tariff change listed for a text-only position",
        "Die Tarife von Position 4700.00 und von Position 6107.35 werden per 1. Juli 2026 geändert.",
    ),
]


@pytest.mark.parametrize("text", [t for _, t in MUTATIONS], ids=[n for n, _ in MUTATIONS])
def test_a_changed_claim_is_not_confirmed(text):
    assert not confirm(text, ALL)


LEFT_TO_THE_JUDGES = [  # true, but none of the fixed forms: no confirmation is no verdict
    "Die Auftragstaxe für die Position 4700.00 wird von 21.6 TP auf 16.6 TP reduziert.",
    "Die Reduktion von Position 4700.00 von 21.6 TP auf 16.6 TP tritt per 1. Juli 2026 in Kraft.",
    "Reduziert wird der Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP.",
]


@pytest.mark.parametrize("text", LEFT_TO_THE_JUDGES)
def test_a_true_sentence_of_no_fixed_form_is_left_to_the_judges(text):
    assert not confirm(text, ALL)


def test_the_forms_hold_no_negation_and_no_reason_word():
    assert not bc.VOCABULARY & (set(pe.NEGATIONS) | set(pe.REASONS) | {"da", "weil", "dient", "um"})


def test_the_words_of_a_true_claim_in_another_order_are_not_confirmed():
    words = "Der Tarif der Position 4700.00 | sinkt | per 1. Juli 2026 | von 21.6 TP auf 16.6 TP"
    parts = words.split(" | ")
    confirmed = {o for o in permutations(parts) if confirm(" ".join(o) + ".", ALL)}

    assert confirmed == {tuple(parts), (parts[2], parts[1], parts[0], parts[3])}


def test_a_refusal_names_the_word_it_stopped_at():
    found = confirm("Das EDI senkte den Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP.")

    assert (bool(found), found.word) == (False, "EDI")


def _with(item: dict, **changes) -> dict:
    return {**copy.deepcopy(item), **changes}


def _check(item: dict, source: str, **changes) -> dict:
    """The position with one official check changed."""
    out = copy.deepcopy(item)
    next(c for c in out["checks"] if c["source"] == source).update(changes)
    return out


def _coverage(item: dict, part: str, status: str) -> dict:
    out = copy.deepcopy(item)
    next(c for c in out["coverage"] if c["part"] == part).update(status=status)
    return out


@pytest.mark.parametrize("status", ["conflict", "ambiguous", "unreadable", "not_checked"])
@pytest.mark.parametrize("source", ["official_amendment", "list_pdf_from", "list_pdf_to"])
def test_nothing_is_confirmed_while_an_official_source_is_not(source, status):
    assert not confirm(RUN2_CLAIM_1, [_check(TAXE, source, status=status)])


@pytest.mark.parametrize("status", ["conflict", "open"])
@pytest.mark.parametrize("part", ["official_amendment", "list_pdf"])
def test_nothing_is_confirmed_while_the_official_coverage_is_open_or_in_conflict(part, status):
    assert not confirm(RUN2_CLAIM_1, [_coverage(TAXE, part, status)])


def test_nothing_is_confirmed_without_an_amendment_that_states_it():
    without = _with(TAXE, checks=[c for c in TAXE["checks"] if c["source"] != "official_amendment"])

    assert not confirm(RUN2_CLAIM_1, [without])
    assert not confirm(RUN2_CLAIM_1, anchors=[])  # no document to open: nothing to show for it


def test_a_date_is_not_confirmed_while_the_commentary_states_another_one():
    disputed = _coverage(TAXE, "in_force", "conflict")
    dated = "Der Tarif der Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 16.6 TP."

    assert confirm(dated)
    assert not confirm(dated, [disputed])
    assert confirm("Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.", [disputed])


def test_a_step_is_laid_at_the_commentary_s_door_only_where_the_commentary_states_it():
    silent = _with(TAXE, checks=[c for c in TAXE["checks"] if c["source"] != "commentary"])

    assert not confirm(RUN2_CLAIM_1, [silent])
    assert confirm("Der Tarif der Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.", [silent])


@pytest.mark.parametrize(
    "text",
    [
        "Die Änderung der Positionen 4700.00, 1368.00 und 6107.35 tritt per 1. Juli 2026 in Kraft.",
        "Die Änderung tritt per 1. Juli 2026 in Kraft.",  # about every selected position
    ],
)
def test_a_true_entry_into_force_is_not_the_code_s_to_confirm(text):
    """Both were confirmed until brief-confirmation/3: the commentary states the entry into force,
    and the amendment page the code could show does not (#204)."""
    found = confirm(text, ALL)

    assert not found
    assert "no verified source for an entry into force" in found.why


THREE = _with(  # a synthetic brief over three editions: 21.6 -> 19 in April, 19 -> 16.6 in July
    TAXE,
    tax_point_steps=[
        {"edition": "2026-04-01", "from_value": "21.6", "to_value": "19"},
        {"edition": JUL, "from_value": "19", "to_value": "16.6"},
    ],
    checks=[
        {"source": "official_amendment", "edition": e, "status": "confirmed", "page": n,
         "stated": s, "expected": s}
        for e, n, s in (("2026-04-01", 7, "21.6 -> 19"), (JUL, 25, "19 -> 16.6"))
    ],
)
THREE_ANCHORS = [
    {"position": "4700.00", "claim": "official_amendment", "edition": e, "page": n,
     "document_sha256": sha * 64, "status": "confirmed"}
    for e, n, sha in (("2026-04-01", 7, "a"), (JUL, 25, "b"))
]


@pytest.mark.parametrize(
    ("text", "page"),
    [
        ("Die Auftragstaxe sinkt per 1. April 2026 von 21.6 TP auf 19 TP.", 7),
        ("Die Auftragstaxe sinkt per 1. Juli 2026 von 19 TP auf 16.6 TP.", 25),
        ("Die Auftragstaxe sinkt per 1. Juli 2026 von 21.6 TP auf 19 TP.", None),
        ("Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP.", None),  # no edition's own step
    ],
)
def test_each_step_belongs_to_the_edition_whose_amendment_confirms_it(text, page):
    found = bc.confirm(
        text, [THREE], anchors=THREE_ANCHORS, editions=["2026-04-01", JUL]
    )

    assert [a["page"] for a in found.anchors] == ([] if page is None else [page])
