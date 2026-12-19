"""Offline tests for the attribution of a shown statement (issue #192): an explanation stands only
beside the position whose section it comes from, and so does a statement that names no position.

Two seams are tested: ``passage_links.owners`` (which positions a section's heading names) and
``answer_gate.gate`` (what a reader is shown). The passages are the commentary's complete ones; the
recorded runs answer with their own verdicts (``decision_export``), and in the built answers both
judges support everything, so nothing but the rule under test can withhold. No model is called.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import decision_export as de
import facts_runs
import judge_v2 as jv
import passage_links
import passage_replay
import second_check as sc
from test_answer_gate import judges

RECORDS = passage_replay.inputs()["after"]
JUL = "2026-07-01"
CUT_REASON, CUT_DATE = f"{JUL}/p5/s2.4/2", f"{JUL}/p5/s2.4/3"  # section 2.4: no position named
SURCHARGES = f"{JUL}/p4/s2.4/3"
SCREENING, RISE, ONLY = (f"{JUL}/{p}" for p in ("p6/s2.5/4", "p6/s2.5/5", "p7/s2.5/1"))  # 1368.00
CYTOKINES = f"{JUL}/p3/s2.1/3"  # section 2.1: headed 1779.00, changes 1474.10
REFERENCE = f"{JUL}/p3/s2.2/1"  # section 2.2: headed by seven positions

CORE = "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."
RAISED = "Die Position 1368.00 steigt von 59.4 TP auf 64.4 TP."
NOT_HERE = (
    "die Argumente zur Reduktion der Auftragstaxe im spezifischen Falle des Neugeborenen-Screenings "
    "nicht zutreffen."
)
REASON = f"Die Begründung dafür ist, dass {NOT_HERE}"
NO_FEES = (
    "Als einziger Anbieter der Analyse ist davon auszugehen, dass das Laboratorium keine «fees for "
    "service» entrichtet."
)
CENTRAL = (
    "Das Argument der Zentralisierung der Laborlandschaft trifft nicht zu, da das Laboratorium seit "
    "vielen Jahren das einzige in der Schweiz ist, welches die Analyse anbietet."
)
TARGETS = ((REASON, RISE), (NO_FEES, ONLY), (CENTRAL, ONLY))

# Of the 1177 recorded statements these were shown on the judges' word until #192 and go now, by run
# and claim. Other tests read it too: what they hold of the gate before it is meant without these.
LOST = {
    ("ca-20261213T213610Z-c73660cb", 3): "unclear_reason",
    ("ca-20261213T214749Z-82d2d092", 2): "unclear_reason",
    ("ca-20261213T220241Z-ac0c4486", 4): "unclear_reason",
    ("ca-20261214T000746Z-01834264", 3): "unclear_reason",
    ("ca-20261214T232005Z-4275a8a6", 2): "foreign_reason",  # this run is in two families
    ("ca-20261214T232005Z-4275a8a6", 9): "unclear_reason",
    ("ca-20261215T150631Z-39b2b1c7", 9): "unclear_reason",
    ("ca-20261215T150753Z-b108f529", 3): "foreign_reason",
    ("ca-20261215T150753Z-b108f529", 9): "unclear_reason",
    ("ca-20261215T150753Z-b108f529", 10): "unclear_reason",
    ("ca-20261215T231142Z-1687d9df", 3): "unclear_reason",
    ("ca-20261215T231624Z-512d3f94", 9): "unclear_reason",
    ("ca-20261215T232022Z-cbed29ef", 7): "unclear_reason",
    ("ca-20261215T232022Z-cbed29ef", 10): "unclear_reason",
    ("ca-20261215T233050Z-905ac164", 7): "unclear_reason",
    ("ca-20261215T233050Z-905ac164", 11): "foreign_reason",
    ("ca-20261215T233120Z-4e4373c9", 10): "unclear_reason",
    ("ca-20261215T233120Z-4e4373c9", 13): "foreign_reason",
    ("ca-20261215T233153Z-ee9e92a4", 7): "unclear_reason",
    ("ca-20261215T233153Z-ee9e92a4", 10): "foreign_reason",
    ("ca-20261215T233231Z-f1a3372b", 10): "unclear_reason",
    ("ca-20261215T233703Z-783a302f", 2): "foreign_reason",
    ("ca-20261215T233703Z-783a302f", 3): "foreign_section",
    ("ca-20261215T233703Z-783a302f", 4): "foreign_reason",
    ("ca-20261215T233918Z-5fe20c23", 2): "foreign_reason",
    ("ca-20261215T233918Z-5fe20c23", 3): "foreign_section",
    ("ca-20261215T233918Z-5fe20c23", 4): "foreign_reason",
    ("ca-20261215T233946Z-53e22f6e", 2): "foreign_reason",
    ("ca-20261215T233946Z-53e22f6e", 3): "foreign_section",
    ("ca-20261215T233946Z-53e22f6e", 4): "foreign_reason",
    ("ca-20261216T103852Z-f69c8cdd", 5): "unclear_reason",
    ("ca-20261216T103939Z-140b31a2", 4): "unclear_reason",
    ("ca-20261216T103939Z-140b31a2", 5): "unclear_reason",
}

FOREIGN_REASON = ("withheld", "foreign_reason")
UNCLEAR = ("withheld", "unclear_reason")
FOREIGN_SECTION = ("withheld", "foreign_section")


def ask(*claims: tuple, selected=("4700.00",), by=None, second=sc.BASELINE):
    """The gate over an answer of (text, citation, ...) claims on the ``selected`` positions."""
    answer = {
        "status": "answered",
        "claims": [{"text": text, "citations": list(cited)} for text, *cited in claims],
        "missing_evidence": [],
    }
    supplied = [pid for _, *cited in claims for pid in cited]
    return de.replayed(answer, selected, supplied, judges() if by is None else by, second)


def shown(gated) -> list[int]:
    return [c["index"] for c in gated.answer["claims"]]


def held(gated) -> dict[int, tuple[str, str]]:
    return {r["index"]: (r["mark"], r["cause"]) for r in gated.verification["not_released"]}


# --- which positions a section belongs to ---------------------------------------------------------

SEVEN = {"1012.00", "1013.00", "1281.10", "1288.00", "1653.00", "1744.00", "1745.00"}


@pytest.mark.parametrize(
    ("section", "named"),
    [("2.1", {"1779.00"}), ("2.2", SEVEN), ("2.5", {"1368.00"})]
    + [(neutral, set()) for neutral in ("1", "2.3", "2.4", "2.6", "3.1", "4.1", "4.2")],
)
def test_every_passage_of_a_section_belongs_to_the_positions_its_heading_names(section, named):
    """2.2 names 1653.00 to 1745.00 below the heading's first line."""
    passages = [p for p, r in RECORDS.items() if (r["edition"], r["section"]) == (JUL, section)]

    assert passages
    assert {passage_links.owners(pid, RECORDS) for pid in passages} == {frozenset(named)}


def built(title: str, below: str, *more: str) -> dict:
    """A section 9.1 of its own: the opening passage as the parser cuts it, and ``more`` passages."""
    texts = [f"9.1 {title} {below}", *more]
    return {
        f"{JUL}/p9/s9.1/{n}": {
            "passage_id": f"{JUL}/p9/s9.1/{n}",
            "edition": JUL,
            "section": "9.1",
            "section_title": title,
            "page": 9,
            "text": text,
        }
        for n, text in enumerate(texts, start=1)
    }


@pytest.mark.parametrize(
    ("below", "named"),
    [
        ("4707.10, 4707.20 Die Kumulierbarkeit wird angepasst.", {"4707.10", "4707.20"}),
        ("4707.10 und 4707.20: Anpassung Die Kumulierbarkeit sinkt.", {"4707.10", "4707.20"}),
        ("Positionen 4707.10 und 4707.20 Die Kumulierbarkeit sinkt.", {"4707.10", "4707.20"}),
        ("Position 4707.10 «Zuschlag»: Anpassung Die Kumulierbarkeit sinkt.", {"4707.10"}),
        ("Die Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 sinkt.", set()),
        ("Das EDI hat entschieden. Die Position 4707.10 sinkt.", set()),
    ],
)
def test_a_heading_may_list_its_positions_only_below_its_first_line(below, named):
    records = built("Zuschläge für dringende Analysen", below, "Die Position 1368.00 bleibt.")

    assert {passage_links.owners(pid, records) for pid in records} == {frozenset(named)}


def test_what_cannot_be_told_is_unresolved_and_not_neutral():
    sentence = built("Zuschläge", "Position 4707.10 wird angepasst.")
    (opening,) = sentence
    assert passage_links.owners(opening, sentence) is None  # a heading's line or a sentence?

    assert passage_links.owners(f"{JUL}/p9/s9.9/1", RECORDS) is None  # no record
    loose = {opening: {**sentence[opening], "section": None, "section_title": None}}
    assert passage_links.owners(opening, loose) is None  # in no section

    cut = built("Zuschläge für dringende Analysen", "4707.10 Die Kumulierbarkeit sinkt.", "Mehr.")
    del cut[opening]
    assert passage_links.owners(f"{JUL}/p9/s9.1/2", cut) is None  # its opening is not held
    open_list = built("Positionen 1012.00, 1013.00,", "1281.10: Neu Es gilt.", "Mehr.")
    del open_list[opening]
    assert passage_links.owners(f"{JUL}/p9/s9.1/2", open_list) is None  # the list goes on
    closed = built("Position 1368.00 Screening", "auf Galaktosämie Es gilt.", "Mehr.")
    del closed[opening]
    assert passage_links.owners(f"{JUL}/p9/s9.1/2", closed) == {"1368.00"}


# --- the incident: live run c7ebd8e6, question 4700.00, local route ------------------------------


def test_the_three_statements_of_the_incident_are_withheld_with_a_plain_reason():
    """On 17 December all seven were shown. 0 is the code's, 1 cites the section of the cut, 5 and 6
    name 1368.00 themselves."""
    run = de.live_run("c7ebd8e6")
    assert [(c["text"], *c["citations"]) for c in run["answer"]["claims"][2:5]] == list(TARGETS)
    assert [r["released"] for r in run["gate"]["statements"]] == [True] * 7

    gated = de.replayed_live(run)

    assert shown(gated) == [0, 1, 5, 6]
    assert {r["index"]: r["reason"] for r in gated.verification["not_released"]} == {
        2: "Die Begründung stammt aus einem Abschnitt zu einer anderen Position als der, zu der die "
        "Aussage steht",
        3: "Die Aussage nennt keine Position, und die zitierten Passagen gehören zu einer anderen",
        4: "Die Begründung stammt aus einem Abschnitt zu einer anderen Position als der, zu der die "
        "Aussage steht",
    }
    assert held(gated) == {2: FOREIGN_REASON, 3: FOREIGN_SECTION, 4: FOREIGN_REASON}
    assert gated.verification["released"] == 4
    assert gated.verification["summary"] == "4 von 7 Aussagen des Modells geprüft und übernommen"


def test_the_run_record_keeps_who_released_it_and_what_the_filter_read():
    gated = de.replayed_live(de.live_run("c7ebd8e6"))
    row = gated.protocol["gate"]["statements"][2]

    assert row["attribution"] == {
        "released_before": "judges",
        "subject": ["4700.00"],
        "sections": {RISE: ["1368.00"]},
    }
    asked = gated.protocol["second_check"]["statements"][2]
    assert (asked["released"], asked["cause"]) == (True, None)  # the second check's own decision


@pytest.mark.parametrize(
    ("text", "cause"),
    [
        (REASON, FOREIGN_REASON),
        (NO_FEES, FOREIGN_SECTION),
        (CENTRAL, FOREIGN_REASON),
        (f"Der Grund dafür ist, dass {NOT_HERE}", FOREIGN_REASON),
        ("Sie erfolgt deshalb, weil das Laboratorium der einzige Anbieter ist.", FOREIGN_REASON),
        ("Dies geschieht, weil das Laboratorium der einzige Anbieter ist.", FOREIGN_REASON),
        (f"Begründet wird dies damit, dass {NOT_HERE}", FOREIGN_REASON),
        ("Deshalb zahlt das Labor keine Gebühren.", FOREIGN_REASON),
        ("Diese Änderung tritt per 1. Juli 2026 in Kraft.", FOREIGN_SECTION),
    ],
)
def test_after_the_cut_of_4700_nothing_of_the_section_on_1368_explains_it(text, cause):
    gated = ask((CORE,), (text, ONLY))

    assert shown(gated) == [0]
    assert held(gated) == {1: cause}


def test_without_a_statement_before_it_the_question_s_position_is_the_subject():
    assert held(ask((REASON, RISE), (NO_FEES, ONLY))) == {0: FOREIGN_REASON, 1: FOREIGN_SECTION}


def test_a_second_citation_does_not_repair_a_foreign_one():
    gated = ask((CORE,), (REASON, RISE, CUT_DATE), (REASON, CUT_DATE, RISE))

    assert held(gated) == {1: FOREIGN_REASON, 2: FOREIGN_REASON}


# --- the same sentences where they belong ---------------------------------------------------------


def test_in_an_answer_on_1368_the_three_statements_stay():
    assert shown(ask((RAISED,), *TARGETS, selected=("1368.00",))) == [0, 1, 2, 3]


def test_after_a_shown_statement_on_1368_they_stay_in_an_answer_on_4700():
    rise = "Damit die Vergütung gleich bleibt, steigt der Tarif der Position 1368.00 auf 64.4 TP."

    assert shown(ask((CORE,), (rise, RISE), *TARGETS)) == [0, 1, 2, 3, 4]


def test_the_local_answer_of_s2_on_1368_is_decided_as_before():
    """Sheet rows 6, 18 and 27: the same wordings, here of 1368.00."""
    run = {r["run_id"][-8:]: r for r in facts_runs.runs()}["4889339f"]
    gated = facts_runs.replayed(run)

    assert [c["text"] for c in gated.answer["claims"] if c["index"] in (4, 5, 7)] == [
        NO_FEES,
        CENTRAL,
        REASON,
    ]
    assert shown(gated) == [0, 1, 3, 4, 5, 6, 7, 8, 10]


# --- whose explanation it is: the statement itself -------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        f"Die Position 1368.00 steigt. Die Begründung ist, dass {NOT_HERE}",
        f"Die Begründung für die Erhöhung der Position 1368.00 ist, dass {NOT_HERE}",
        f"Begründet wird diese Erhöhung von 1368.00 damit, dass {NOT_HERE}",
        f"Das EDI begründet die Erhöhung der Position 1368.00 so: {NOT_HERE}",
        "Die Position 1368.00 steigt, weil die Auftragstaxe um 5 TP sinkt.",
        "Weil die Auftragstaxe um 5 TP sinkt, steigt die Position 1368.00 entsprechend.",
        "Wegen der Senkung der Auftragstaxe um 5 TP steigt die Position 1368.00 entsprechend.",
        "Die Auftragstaxe sinkt. Deshalb steigt die Position 1368.00 entsprechend.",
        "Die Auftragstaxe sinkt, weshalb die Position 1368.00 entsprechend steigt.",
        "Das gilt für den Tarif der Position 1368.00. Weil die Auftragstaxe sinkt, steigt er.",
        "Beim Screening gilt: Die Position 1368.00 steigt. Grund ist die tiefere Auftragstaxe.",
    ],
)
def test_a_position_named_as_the_thing_explained_is_the_subject(text):
    assert shown(ask((CORE,), (text, RISE))) == [0, 1]


@pytest.mark.parametrize(
    "text",
    [
        f"Die Begründung für die Kürzung der Auftragstaxe ist, dass {NOT_HERE}",
        "Die Auftragstaxe sinkt, weil das Labor des Neugeborenen-Screenings keine Gebühren zahlt.",
        "Weil das Labor der Position 1368.00 keine Gebühren zahlt, sinkt die Auftragstaxe.",
        "Wegen der Position 1368.00 sinkt die Auftragstaxe um 5 TP.",
        "Die Position 1368.00 steigt. Die Auftragstaxe sinkt. Begründet wird dies mit dem Verzicht "
        "auf «fees for service».",
        "Die Position 1368.00 steigt, weil das so ist. Die Auftragstaxe sinkt, weil das Labor keine "
        "Gebühren zahlt.",
        "Der Ausgleich gilt für die Position 4700.00. Weil er nötig ist, zahlt das Labor nichts.",
    ],
)
def test_a_position_named_only_in_the_explanation_is_not_the_subject(text):
    gated = ask((RAISED,), (text, RISE), selected=("4700.00", "1368.00"))

    assert shown(gated) == [0]
    assert held(gated)[1][0] == "withheld"


@pytest.mark.parametrize(
    ("text", "withheld"),
    [
        # the screening stands outside a «mit» phrase, so 1368.00 cannot be ruled out: unclear
        ("Die Kürzung der Auftragstaxe begründet das EDI unter Verweis auf das Neugeborenen-Screening.", {1: UNCLEAR}),
        ("Das EDI begründet die Kürzung der Auftragstaxe mit dem Neugeborenen-Screening.", {1: FOREIGN_REASON}),
        ("Die Erhöhung der Position 1368.00 begründet das EDI unter Verweis auf die Auftragstaxe.", {}),
    ],
)
def test_what_stands_before_the_verb_is_what_it_gives_a_reason_for(text, withheld):
    """«begründet»: a position named before the verb is the one explained; one named behind it only
    when nothing stands before it."""
    assert held(ask((CORE,), (text, RISE), selected=("4700.00", "1368.00"))) == withheld


@pytest.mark.parametrize(
    "text",
    [
        f"Die Position 1368.00 und die Auftragstaxe ändern sich. Begründet wird dies damit, dass "
        f"{NOT_HERE}",
        "Die Auftragstaxe sinkt beim Neugeborenen-Screening, weil das Labor keine Gebühren zahlt.",
    ],
)
def test_two_positions_the_rule_cannot_rank_leave_the_explanation_unclear(text):
    for selected in (("4700.00",), ("1368.00",), ("4700.00", "1368.00")):
        assert held(ask((text, RISE), selected=selected)) == {0: UNCLEAR}


def test_positions_explained_together_are_one_subject_of_their_section():
    """2.2 is headed by both; section 2.4 names no position and may explain any."""
    both = "Die Positionen 1012.00 und 1745.00 ändern sich, weil das Referenzdokument neu ist."
    surcharges = (
        "Weil die Auftragstaxe gekürzt wird, wird die Kumulierbarkeit der Zuschläge 4707.10 und "
        "4707.20 angepasst."
    )

    assert shown(ask((both, REFERENCE), selected=("1012.00", "1745.00"))) == [0]
    assert shown(ask((CORE,), (surcharges, SURCHARGES))) == [0, 1]


# --- whose explanation it is: the statements before it --------------------------------------------


def test_a_withheld_statement_lends_no_subject_whatever_withheld_it():
    """«Die Position 1368.00 wird gestrichen.» cites nothing and the brief says otherwise."""
    gated = ask(
        ("Die Position 1368.00 wird gestrichen.",),
        (REASON, RISE),
        selected=("4700.00", "1368.00"),
    )

    assert held(gated) == {0: ("withheld", "brief_unconfirmed"), 1: UNCLEAR}


def test_a_statement_the_second_check_withholds_lends_no_subject():
    """The filter comes after it, over what is left."""
    rise = "Damit die Vergütung gleich bleibt, steigt der Tarif der Position 1368.00 auf 64.4 TP."
    partly = jv.Verdict({"urteil": "teilweise"}, None, (), False, "judge_partly")
    yes = jv.Verdict({"urteil": "belegt"}, None, (), True, None)

    def second(verdict):
        replies = {"claims:1": sc.Asked(verdict), "claims:2": sc.Asked(yes)}
        return sc.SecondCheck("enforced", lambda calls, _: {c.id: replies[c.id] for c in calls})

    claims = ((CORE,), (rise, RISE), (REASON, RISE))

    assert shown(ask(*claims, second=second(yes))) == [0, 1, 2]
    assert held(ask(*claims, second=second(partly))) == {
        1: ("unconfirmed", "judge_partly"),
        2: FOREIGN_REASON,
    }


def test_the_filter_s_own_withheld_statement_is_gone_for_the_next_one():
    """Only the first names 1368.00, as a position explained together with 4700.00."""
    unclear = "Die Auftragstaxe und die Position 1368.00 ändern sich, weil das Labor allein ist."

    assert held(ask((CORE,), (unclear, RISE), (NO_FEES, ONLY))) == {
        1: UNCLEAR,
        2: FOREIGN_SECTION,
    }


def test_the_nearest_statement_that_names_a_position_decides():
    rise = "Der Tarif der Position 1368.00 wird erhöht."
    cut = "Das EDI entschied, die Auftragstaxe um 5 TP zu reduzieren."

    assert shown(ask((CORE,), (rise, RISE), (cut, SCREENING), (REASON, RISE))) == [0, 1, 2]
    assert shown(ask((CORE,), (cut, SCREENING), (rise, RISE), (REASON, RISE))) == [0, 1, 2, 3]


def test_an_explanation_lends_what_it_explains_and_not_what_it_explains_it_with():
    rise = "Die Position 1368.00 steigt, weil die Auftragstaxe um 5 TP sinkt."

    assert shown(ask((CORE,), (rise, RISE), (NO_FEES, ONLY), (CENTRAL, ONLY))) == [0, 1, 2, 3]

    led_up_to = "Die Auftragstaxe sinkt um 5 TP. Deshalb steigt die Position 1368.00 entsprechend."
    assert shown(ask((CORE,), (led_up_to, RISE), (REASON, RISE))) == [0, 1, 2]


@pytest.mark.parametrize(
    ("run_id", "index"), [("b108f529", 9), ("4275a8a6", 9), ("39b2b1c7", 9), ("f1a3372b", 10)]
)
def test_where_another_position_could_be_meant_the_reason_shown_says_unclear(run_id, index):
    """Each explains 1368.00 and names the Auftragstaxe closer to its reason. It goes, as nothing
    here tells the two apart, but its passages may well be about the position it means."""
    assert held(recorded(run_id))[index] == UNCLEAR


def test_what_is_named_after_an_explanation_is_lent_as_well():
    """The next statement's «dafür» may mean the last thing said: nobody can tell, so it goes."""
    both = "Die Position 1368.00 steigt, weil das Labor allein ist. Die Auftragstaxe sinkt um 5 TP."

    assert shown(ask((CORE,), (both, RISE), (REASON, RISE))) == [0, 1]


def test_a_plain_statement_may_continue_either_position_named_before_it():
    both = "Die Kürzung der Auftragstaxe hängt mit der Position 1368.00 zusammen."
    plain = "Das Laboratorium entrichtet keine «fees for service»."

    assert shown(ask((CORE,), (both, RISE), (plain, ONLY))) == [0, 1, 2]


def test_of_several_positions_named_before_it_none_is_meant_for_being_asked_about():
    """Run 905ac164 on 1368.00: the statement before names the screening and the Auftragstaxe, and
    the question decides only where nothing before it names a position."""
    before = "Beim Neugeborenen-Screening ist die Auftragstaxe mit mehr Aufwand verbunden."
    why = "Papierrechnungen sind häufig, weil die Neugeborenen noch keine Krankenversicherung haben."

    for selected in (("1368.00",), ("4700.00",), ("4700.00", "1368.00")):
        assert held(ask((before, SCREENING), (why, SCREENING), selected=selected)) == {1: UNCLEAR}
    assert held(recorded("905ac164"))[7] == UNCLEAR


def test_of_several_positions_asked_about_none_is_meant_even_where_every_passage_may_explain_it():
    """The wording of run 12b6936e, statement 2, first in an answer on two cut positions: its
    passage of section 2.4 names no position, but which reduction it explains nobody can tell."""
    why = (
        "Die Begründung für die Reduktion ist, dass der Verzicht auf «fees for service» durch "
        "Laboratorien an Ärzte ab dem 1. Juli 2026 erfolgt und potenzielle Fehlanreize beseitigt "
        "werden sollen."
    )
    cited = f"{JUL}/p4/s2.4/1"

    assert held(ask((why, cited), selected=("4700.00", "1006.00"))) == {0: UNCLEAR}
    assert shown(ask((why, cited))) == [0]
    assert shown(ask((CORE,), (why, cited), selected=("4700.00", "1006.00"))) == [0, 1]


def test_a_position_the_question_does_not_select_is_known_by_the_commentary_s_name_for_it():
    """The same run: after «entschied das EDI, die Auftragstaxe um 5 TP zu senken» the reason of the
    rise of 1368.00 reads as that of the cut. The statement on the rise itself was withheld."""
    run = {r["run_id"][-8:]: r for r in facts_runs.runs()}["905ac164"]
    claims = run["answer"]["claims"]
    assert "die Auftragstaxe um 5 TP zu senken" in claims[9]["text"]
    assert claims[11]["text"].startswith("Begründet wird dies damit, dass die Argumente")

    gated = facts_runs.replayed(run)

    assert held(gated)[11] == FOREIGN_REASON
    assert {9, 12} <= set(shown(gated))


# --- statements that explain nothing ---------------------------------------------------------------


def test_a_plain_statement_goes_only_when_every_passage_belongs_to_another_position():
    plain = "Das Laboratorium entrichtet keine «fees for service»."

    assert held(ask((CORE,), (plain, ONLY))) == {1: FOREIGN_SECTION}
    assert shown(ask((CORE,), (plain, ONLY, CUT_REASON))) == [0, 1]
    assert shown(ask((CORE,), (plain, CUT_REASON))) == [0, 1]


def test_a_plain_statement_that_names_its_position_is_decided_as_before():
    named = "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation."
    by_name = "Das Neugeborenen-Screening bietet in der Schweiz nur ein Laboratorium an."

    assert shown(ask((CORE,), (named, ONLY), (by_name, ONLY))) == [0, 1, 2]


def test_the_one_section_that_treats_a_position_is_its_own_for_a_plain_statement():
    """1474.10 has no heading: the commentary changes it in the section headed 1779.00 and nowhere
    else. 4700.00 is treated in section 2.4, so section 2.5 is not its own (the tests above)."""
    plain = "Die Analyse ist zeitlich an die Schwangerschaft gebunden."

    assert shown(ask((plain, CYTOKINES), selected=("1474.10",))) == [0]
    assert held(ask((plain, CYTOKINES), selected=("1006.00",))) == {0: FOREIGN_SECTION}


# --- what makes a statement an explanation --------------------------------------------------------

EXPLAINS = (
    "Die Begründung lautet: Es gibt nur ein Laboratorium.",
    "Die Begründungen liegen beim einzigen Laboratorium.",
    "Das EDI begründet dies mit dem einzigen Laboratorium.",
    "Dies ist mit dem einzigen Laboratorium begründet.",
    "Begründend wird auf das einzige Laboratorium verwiesen.",
    "Ein Grund ist das einzige Laboratorium.",
    "Gründe sind das einzige Laboratorium und die Papierrechnungen.",
    "Aus diesen Gründen zahlt das Laboratorium nichts.",
    "Aus diesem Grund zahlt das Laboratorium nichts.",
    "Das Argument trifft auf das Laboratorium nicht zu.",
    "Die Argumente treffen auf das Laboratorium nicht zu.",
    "Das Laboratorium zahlt nichts, weil es allein ist.",
    "Das Laboratorium zahlt nichts, da es allein ist.",
    "Da es allein ist, zahlt das Laboratorium nichts.",
    "Das Laboratorium zahlt nichts, denn es ist allein.",
    "Deshalb zahlt das Laboratorium nichts.",
    "Daher zahlt das Laboratorium nichts.",
    "Darum zahlt das Laboratorium nichts.",
    "Deswegen zahlt das Laboratorium nichts.",
    "Das Laboratorium ist allein, weshalb es nichts zahlt.",
    "Dafür spricht das einzige Laboratorium.",
    "Dies geschieht zugunsten des einzigen Laboratoriums.",
    "Wegen der Papierrechnungen zahlt das Laboratorium nichts.",
    "Aufgrund der Papierrechnungen zahlt das Laboratorium nichts.",
    "Infolge der Papierrechnungen zahlt das Laboratorium nichts.",
    "Auf Grund der Papierrechnungen zahlt das Laboratorium nichts.",
    "Die Ursache ist das einzige Laboratorium.",
    "Dies ist auf das einzige Laboratorium zurückzuführen.",
    "Das Laboratorium ist allein, weswegen es nichts zahlt.",
    "Folglich zahlt das Laboratorium nichts.",
)
EXPLAINS_NOTHING = (
    "Damit soll das Laboratorium entlastet werden.",
    "So bleibt die gesamte Vergütung erhalten.",
    "Das Laboratorium bleibt bestehen, um die Analyse anzubieten.",
    "Die Grundversorgung durch das Laboratorium bleibt gesichert.",
    "Das Laboratorium bietet die Analyse auf neuer Grundlage an.",
    "Das Laboratorium zahlt nichts, es sei denn das EDI verlangt es.",
    "Das Laboratorium ist da und bietet die Analyse an.",
)


@pytest.mark.parametrize("text", EXPLAINS)
def test_each_word_of_a_reason_makes_an_explanation(text):
    """One passage of section 2.4 beside a foreign one keeps a plain statement, no explanation."""
    assert held(ask((CORE,), (text, ONLY, CUT_REASON))) == {1: FOREIGN_REASON}


@pytest.mark.parametrize("text", EXPLAINS_NOTHING)
def test_a_purpose_or_a_word_that_only_looks_like_a_reason_makes_none(text):
    assert shown(ask((CORE,), (text, ONLY, CUT_REASON))) == [0, 1]


def test_an_explanation_from_a_section_nobody_can_place_is_withheld(monkeypatch):
    sentence = built("Zuschläge", "Position 4707.10 wird angepasst.")
    (pid,) = sentence
    monkeypatch.setitem(passage_replay.inputs()["after"], pid, sentence[pid])
    plain = "Das Laboratorium entrichtet keine «fees for service»."

    gated = ask((CORE,), ("Deshalb zahlt das Labor keine Gebühren.", pid), (plain, pid))

    assert held(gated) == {1: UNCLEAR}
    assert shown(gated) == [0, 2]


# --- the filter in the gate -------------------------------------------------------------------------


def test_what_the_code_confirmed_is_never_touched():
    """The code confirms the step of 1368.00 and the judges the same sentence: it stays, in an
    answer on 4700.00 too, and lends its position."""
    gated = ask((CORE,), (RAISED, RISE), (REASON, RISE), selected=("4700.00", "1368.00"))

    assert [(c["index"], c["confirmed_by"]) for c in gated.answer["claims"]] == [
        (0, "brief"),
        (1, "brief"),
        (2, "judges"),
    ]


def test_what_an_earlier_check_withheld_keeps_its_own_reason():
    luna = {"claims:1": ("says_nothing", 0.95)}

    gated = ask((CORE,), (REASON, RISE), by=judges(luna=luna))

    assert held(gated) == {1: ("unconfirmed", "judges_disagree")}


def test_the_checks_of_a_position_count_only_what_is_still_shown():
    """``position_checks`` reads the shown statements: the foreign reason is no link of 4700.00."""
    with_it = ask((CORE,), (REASON, RISE)).verification["checks"]
    without = ask((CORE,)).verification["checks"]

    assert with_it == without


def test_the_gate_names_its_new_version():
    gated = ask((CORE,))

    assert answer_gate.VERSION == "answer-gate/7"  # F07 raised it once more
    assert gated.verification["source_check"]["versions"]["gate"] == "answer-gate/7"


# --- recorded answers that must not lose a statement -----------------------------------------------


def recorded(run_id: str):
    """A recorded run of the earlier rounds through the gate, as it ran."""
    for family in de.place_replay.recorded():
        if family.run_id.endswith(run_id):
            return family.gated()
    raise KeyError(run_id)


@pytest.mark.parametrize(
    ("run_id", "kept"),
    [
        ("bbbc924d", (6, 7)),  # «Begründung für diesen Ausgleich» after the rise of 1368.00
        ("512d3f94", (10, 11)),  # the rise with its reason, then the rest of the reason
        ("6f4e5564", (9, 10)),  # «Begründet wird diese Erhöhung von 1368.00 damit, dass ...»
        ("ae6cf2f1", (10,)),  # «... 21.6 TP für 4700.00. Weil die Auftragstaxe ..., wird ...»
        ("5f1aa096", (5, 6)),  # «... steigt 1368.00 ..., weil ...», then «begründet diesen Ausgleich»
        ("32ec8af2", (6, 7)),  # «Deshalb wird der Tarif der Position 1368.00 ... erhöht»
        ("cbed29ef", (9, 11)),  # both positions named, then a statement that explains nothing
    ],
)
def test_precision_controls_of_the_recorded_runs(run_id, kept):
    assert set(kept) <= set(shown(recorded(run_id)))


def test_precision_control_a_statement_on_1474_stays_under_the_heading_of_1779():
    run = de.live_run("51512cc9")
    assert run["positions"] == ["1474.10"]

    assert 4 in shown(de.replayed_live(run))


@pytest.mark.parametrize("run_id", ["7f5821b4", "ac1ebe75"])
def test_precision_control_the_live_runs_of_204_on_the_claude_route_are_decided_as_they_were(run_id):
    run = de.live_run(run_id)
    was = [r["index"] for r in run["gate"]["statements"] if r["released"]]

    assert shown(de.replayed_live(run)) == was


def test_the_live_runs_of_192_are_decided_again_as_they_ran():
    """LIVE, 17 December 2026 at 37c7e36: on the local route the three statements of the incident came
    again and went; on the Claude route the attribution withheld nothing."""
    path = de.EVIDENCE / "2026-12-17-foreign-reason/live/runs.json"
    runs = json.loads(path.read_text(encoding="utf-8"))["runs"]
    for run in runs:
        was = [r["index"] for r in run["gate"]["statements"] if r["released"] and r["where"] == "claims"]
        assert shown(de.replayed_live(run)) == was, run["run_id"]
    by_attribution = [
        {r["index"]: r["cause"] for r in run["gate"]["statements"] if r.get("attribution")} for run in runs
    ]
    assert by_attribution == [{2: "foreign_reason", 3: "foreign_section", 4: "foreign_reason"}, {}]
