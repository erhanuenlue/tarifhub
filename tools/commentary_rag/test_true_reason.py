"""Offline tests of #207 and #211: every reason a reader is shown for a withheld statement is true, and
an explanation never stands beside a position it does not explain. Nothing here releases a statement
that answer-gate/5 withheld.

Two seams, as in ``test_attribution``: ``answer_gate.gate`` (through ``decision_export.replayed``,
over the commentary's complete passages) and the recorded runs read back through it. In the built
answers both judges support everything, so only the rule under test can withhold. No model is called.
Labels: a built answer is an offline constructed regression; a recorded run is REPLAY.
"""

from __future__ import annotations

import ast
import json
import re
import sys
from collections.abc import Mapping
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import attribution
import claim_verifier as cv
import decision_export as de
import judge_eval as je
import judge_v2 as jv
import product_evidence
import second_check as sc
from test_answer_gate import COSTS, S24_3, S25_5, SHARE, Judge, claim, judges
from test_answer_gate import gate as judged_gate
from test_attribution import (
    CORE,
    CUT_DATE,
    CUT_REASON,
    NOT_HERE,
    RAISED,
    REFERENCE,
    RISE,
    SCREENING,
    ask,
    recorded,
    shown,
)

# --- what a record of an earlier gate reads back as (#207) ----------------------------------------

RENAMED = {"contradicts_brief": answer_gate.BRIEF_UNCONFIRMED}  # the same rule, by its new name
NEW_KEYS = {"kind", "basis", "diagnosis"}  # what a row of answer-gate/6 carries besides
_ABSENT = re.compile(
    r"(?:(?:Das Datum|Die Position|Die Zahl|Die Angabe) .+ steht|Die Angaben .+ stehen) "
    r"(?:in keiner der zitierten Passagen|nicht in der genannten Passage)"
)


def worded(row: Mapping) -> bool:
    """Whether a row's reason is one today's gate gives for its cause: the cause's own (with what it
    names), a literal absence, a wrong address, or the neutral reason of an attribution."""
    reason, cause, basis = row.get("reason"), row.get("cause"), row.get("basis")
    if cause is None:
        return reason is None
    if basis == "neutral":
        return reason in (attribution.NEUTRAL_REASON, attribution.NEUTRAL_SECTION)
    if basis == "absent":
        return _ABSENT.fullmatch(reason) is not None
    if basis == "address":
        return bool(reason)
    return reason.startswith(answer_gate.REASONS[cause])


def as_it_ran(old: Mapping, new: Mapping) -> bool:
    """Whether today's row decides a recorded one as it ran: every field of the record but its reason
    is the same, a cause by its new name; the reason is one today's gate gives."""
    same = {k: RENAMED.get(v, v) if k == "cause" else v for k, v in old.items() if k != "reason"}
    return {k: new.get(k) for k in same} == same and worded(new)


BOTH = ("4700.00", "1368.00")
SEVEN_OF_2_2 = ("1012.00", "1745.00")
NEUTRAL = attribution.NEUTRAL_REASON
NO_INSURANCE = "dass die Neugeborenen noch keine Krankenversicherung haben."


def reasons(gated) -> dict[int, tuple[str, str]]:
    """Of each withheld claim: its cause and the reason a reader is shown."""
    return {
        r["index"]: (r["cause"], r["reason"])
        for r in gated.verification["not_released"]
        if r["where"] == "claims"
    }


def row(gated, index: int) -> dict:
    (found,) = [
        r
        for r in gated.protocol["gate"]["statements"]
        if (r["where"], r["index"]) == ("claims", index)
    ]
    return found


# --- B: a reason says who decided, and only what was established -----------------------------------


def test_the_reference_date_of_ac1ebe75_is_withheld_with_a_true_reason():
    """REPLAY of ca-20261217T175859Z-ac1ebe75 (Claude route, 1012.00 and 1745.00): the statement
    names the referenced document's earlier version 01.02.2022, which no cited passage prints; the
    Analysenliste confirms the version change. It stays withheld, never as a contradiction."""
    gated = de.replayed_live(de.live_run("ac1ebe75"))

    assert shown(gated) == [0, 1]
    assert reasons(gated)[2] == (
        "brief_unconfirmed",
        "Das Datum 01.02.2022 steht in keiner der zitierten Passagen",
    )
    assert (row(gated, 2)["kind"], row(gated, 2)["basis"]) == ("validity_date", "absent")
    assert reasons(gated)[3][0] == "judges_disagree"
    assert reasons(gated)[4][0] == "judge_partly"


# each kind that had «Widerspricht den amtlichen Belegen» as its default, on a true statement
MATRIX = [
    ("change", "Die zitierte Passage nennt für 1012.00 kein Inkrafttreten der Änderung.", REFERENCE),
    ("relationship", "1012.00 und 1745.00 werden nicht als ursächlich verknüpft beschrieben.", REFERENCE),
    ("reason", "Die Passage nennt keinen Grund für die Wahl des Datums bei 1012.00.", REFERENCE),
    ("validity", "Der Titel nennt für 1012.00 kein Inkrafttreten.", REFERENCE),
    ("mention", "Die Passage nennt 1012.00 nicht als gestrichene Position.", REFERENCE),
    ("position_status", "Bei 1012.00 bleibt die Bezeichnung unverändert.", REFERENCE),
]


@pytest.mark.parametrize(("kind", "text", "cited"), MATRIX)
def test_a_statement_the_code_cannot_confirm_is_never_said_to_contradict(kind, text, cited):
    gated = ask((text, cited), selected=SEVEN_OF_2_2)

    assert reasons(gated) == {0: ("brief_unconfirmed", answer_gate.REASONS["brief_unconfirmed"])}
    assert row(gated, 0)["kind"] == kind


def test_a_single_value_the_code_cannot_confirm_is_never_said_to_contradict():
    gated = ask(("4700.00 sinkt nicht auf 21.6 TP.", RISE))

    assert reasons(gated) == {0: ("brief_unconfirmed", answer_gate.REASONS["brief_unconfirmed"])}
    assert row(gated, 0)["kind"] == "single_value"


def test_the_cumulative_limit_of_f69c8cdd_is_withheld_without_a_contradiction():
    """REPLAY, S3 r058 (Erhan: «belegt»): the verifier reads 18 → 13 of 4707.10 and 4707.20 as a
    tariff step (kind value). It stays withheld (a separate issue); the reason no longer says
    «Widerspricht»."""
    gated = recorded("f69c8cdd")

    assert row(gated, 2)["kind"] == "value"
    assert row(gated, 2)["cause"] == "brief_unconfirmed"
    assert "Widerspricht" not in row(gated, 2)["reason"]


def _pair(node: ast.AST) -> str | None:
    """The kind of a (kind, reason) pair: a lowercase name and a text."""
    if not (isinstance(node, ast.Tuple) and len(node.elts) == 2):
        return None
    kind, reason = node.elts
    if not (isinstance(kind, ast.Constant) and isinstance(kind.value, str)):
        return None
    text = isinstance(reason, ast.JoinedStr | ast.BinOp) or (
        isinstance(reason, ast.Constant) and isinstance(reason.value, str)
    )
    return kind.value if text and re.fullmatch(r"[a-z_]+", kind.value) else None


def kinds_in_the_code() -> set[str]:
    """Every kind ``product_evidence.verify`` and ``claim_verifier`` can withhold with, read from the
    code: each (kind, reason) pair a check of product_evidence returns or keeps as ``found``, the
    kinds of its CUES, and the kinds claim_verifier writes."""
    here = Path(__file__).resolve().parent
    tree = ast.parse((here / "product_evidence.py").read_text(encoding="utf-8"))
    found = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Return) and node.value is not None:
            found.add(_pair(node.value))
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == "found" for t in node.targets
        ):
            found.add(_pair(node.value))
    found |= {kind for kind, *_ in product_evidence.CUES}
    verifier = (here / "claim_verifier.py").read_text(encoding="utf-8")
    found |= set(re.findall(r'kind = "([a-z_]+)"', verifier))
    return found - {None}


def test_every_kind_a_check_withholds_with_has_its_own_cause():
    """No default: a kind the gate does not know fails here (Addendum 1d)."""
    found = kinds_in_the_code()

    assert {"validity_date", "single_value", "value", "position_status", "reason_citation"} <= found
    assert found == set(answer_gate.KINDS)
    assert "contradicts_brief" not in answer_gate.KINDS.values()


def test_an_unknown_kind_raises_in_tests_and_is_withheld_neutrally_otherwise(monkeypatch):
    with pytest.raises(KeyError, match="a new kind"):
        answer_gate.cause_of("a new kind")

    monkeypatch.delenv("PYTEST_CURRENT_TEST")
    assert answer_gate.cause_of("a new kind") == "brief_unconfirmed"


def test_no_reason_says_contradicts_where_no_rule_can_show_it():
    """«Widerspricht» stays readable in earlier records only; a judge's word says it is a judgment."""
    assert answer_gate.RETIRED == {"contradicts_brief": "Widerspricht den amtlichen Belegen"}
    assert not [r for r in answer_gate.REASONS.values() if r.startswith("Widerspricht")]
    for cause in ("source_contradicts", "code_judge_disagree", "says_nothing", "judges_disagree"):
        assert "Prüfmodell" in answer_gate.REASONS[cause]
    for cause in ("judge_partly", "judge_unsupported"):
        assert answer_gate.REASONS[cause].startswith("Das zweite Prüfmodell bewertet")
    for cause in ("brief_unconfirmed", "uncheckable", "citation_unrelated", "no_checked_place"):
        assert answer_gate.REASONS[cause].startswith("Die Prüfung konnte")
    assert not [r for r in answer_gate.REASONS.values() if r.endswith(".")]  # the console adds it


def test_the_new_causes_keep_their_reporting_groups():
    assert jv.group("brief_unconfirmed") == jv.group("contradicts_brief") == "contradicts_brief"
    assert jv.group("not_judged") == "technical_error"


def test_a_judge_below_its_threshold_did_not_confirm_it_and_says_so():
    """Both supporting at .89 under .90 was «Keine zitierte Passage trägt die Aussage», and .89 beside
    .91 «Die Prüfmodelle sind sich nicht einig»: neither is what the judges said."""
    low = {"claims:0": ("supports", 0.89)}
    high = {"claims:0": ("supports", 0.91)}

    def judged(luna, astra):
        return reasons(judged_gate([claim(SHARE, S24_3)], by=judges(luna=luna, astra=astra)))

    assert judged(low, low) == {
        0: ("says_nothing", "Kein Prüfmodell hat die Aussage mit der erforderlichen Sicherheit bestätigt")
    }
    assert judged(low, high) == {
        0: (
            "judges_disagree",
            "Nicht alle Prüfmodelle haben die Aussage mit der erforderlichen Sicherheit bestätigt",
        )
    }


def test_a_number_the_guard_misses_is_said_to_be_absent_only_where_no_cited_passage_prints_it():
    """«2.2» opens the cited passage («2.2 Positionen ...»): a section number is no evidence for a
    value, so the guard misses it, but it is printed there."""
    printed = ask(("Für 1012.00 gilt der Wert 2.2.", REFERENCE), selected=SEVEN_OF_2_2)
    absent = ask(("Für 1012.00 gilt der Wert 7.5.", REFERENCE), selected=SEVEN_OF_2_2)

    assert reasons(printed) == {
        0: (
            "number_not_in_citation",
            "Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen: 2.2",
        )
    }
    assert reasons(absent) == {
        0: ("number_not_in_citation", "Die Zahl 7.5 steht in keiner der zitierten Passagen")
    }
    assert row(absent, 0)["basis"] == "absent"


def test_a_number_absent_from_the_named_passage_is_said_to_be_absent_there():
    gated = judged_gate(
        [claim(COSTS, S24_3), claim(f"Die Passage {S25_5} nennt 42,5 Millionen.", S24_3, S25_5)]
    )

    assert reasons(gated) == {
        1: ("not_in_named_passage", "Die Zahl 42,5 steht nicht in der genannten Passage")
    }


@pytest.mark.parametrize(
    ("text", "cause"),
    [
        ("Die Position 4700.00 sinkt per 1. Juli 2026 auf 7.5 TP.", "brief_unconfirmed"),
        ("Laut AS 2026 336 sinkt die Auftragstaxe um 7.5 TP.", "number_not_in_citation"),
    ],
)
def test_a_number_of_the_passage_header_is_not_said_to_be_absent(text, cause):
    """The guard reads no number of a header as evidence (2026-12-15), but the reader sees the
    document's title «... per 1. Juli 2026 (AS 2026 336 ...)» with the passage: only 7.5 is absent."""
    gated = ask((text, RISE))

    assert reasons(gated) == {0: (cause, "Die Zahl 7.5 steht in keiner der zitierten Passagen")}


def test_a_date_written_otherwise_in_the_passage_is_not_said_to_be_absent():
    gated = ask(("Für 1012.00 gilt die Version ab 1.2.2026 und der Wert 7.5.", REFERENCE), selected=SEVEN_OF_2_2)

    assert "1.2.2026" not in reasons(gated)[0][1]


def test_a_position_its_passage_names_by_name_is_not_said_to_be_absent():
    """REPLAY, calibration ``ca-20261214T001415Z-27dadbe8`` statement 5: it names 4700.00 and cites
    section 2.5/3, which names the position «Auftragstaxe». Until #207 the reason read «Eine Zahl der
    Aussage steht nicht in den zitierten Passagen: 4700.00», as if the passage did not treat it."""
    (run,) = [
        r
        for r in de.place_replay.recorded()
        if r.family == "calibration" and r.run_id.endswith("27dadbe8")
    ]
    gated = run.gated()
    found = row(gated, 5)

    assert "2026-07-01/p6/s2.5/3" in gated.protocol["answer"]["claims"][5]["citations"]
    assert (found["cause"], found["basis"], found["reason"]) == (
        "number_not_in_citation",
        "cause",
        "Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen: 4700.00",
    )


def test_an_amount_the_guard_reads_as_an_amount_is_not_called_a_position():
    """The independent review of fec89b3: «CHF 1368.00» is an amount to the guard; its format alone
    made the reason call it «Die Position 1368.00»."""
    gated = ask(("Die Einsparungen betragen CHF 1368.00.", CUT_REASON))

    assert reasons(gated) == {
        0: ("number_not_in_citation", "Die Zahl 1368.00 steht in keiner der zitierten Passagen")
    }


class Refusing(Judge):
    """A judge whose every call came back as a refusal: an answer, but no verdict."""

    def judge(self, items, texts):
        """The stand-in's run, every reading a refusal."""
        run = super().judge(items, texts)
        readings = {
            key: [cv.Reading(r.passages, None, "refusal") for r in found]
            for key, found in run.readings.items()
        }
        return cv.JudgeRun(self.name, self.model, readings, 0.1, 0.001, calls=1, failed=1)


def test_a_source_check_the_judges_answered_without_a_usable_verdict_is_not_said_not_to_have_run():
    """The independent review of fec89b3: a refusal is an answer; «lief nicht (kein Prüfmodell hat
    geantwortet)» was not true of it."""
    gated = judged_gate([claim(SHARE, S24_3)], by=[Refusing("luna"), Refusing("astra")])

    assert gated.verification["source_check"]["status"] == "failed"
    said = [n["reason"] for n in gated.verification["not_released"]] + [gated.verification["notice"]]
    assert said and all("lief nicht" not in s and "geantwortet" not in s for s in said)
    assert all(answer_gate.REASONS["no_judge_answered"] in s for s in said)


def test_the_notice_of_a_second_check_with_an_invalid_quote_says_only_what_was_established():
    """The independent review of fec89b3: one valid and one invalid quote is «judge_quote_invalid»;
    «kein Beleg, der so in der zitierten Passage steht» was false of the valid one."""
    quoted = jv.Verdict(
        {"urteil": "belegt"},
        None,
        ({"outcome": "verbatim"}, {"outcome": "not_found"}),
        False,
        "judge_quote_invalid",
    )
    second = sc.SecondCheck("enforced", lambda calls, _: {c.id: sc.Asked(quoted) for c in calls})
    reason = "Die Erhöhung der Position 1368.00 begründet das EDI unter Verweis auf die Auftragstaxe."
    gated = ask((RAISED, RISE), (reason, RISE), selected=BOTH, second=second)

    notice = gated.verification["notice"]
    assert "kein Beleg" not in notice
    assert answer_gate.REASONS["judge_quote_invalid"].lower() in notice.lower()


def test_the_summary_and_the_note_say_what_was_taken_over():
    """«belegt und übernommen» counted the code's confirmations too, and «nicht geprüft» was not true
    of every gap the model names."""
    gated = judged_gate([claim(SHARE, S24_3)], missing=["Eine Angabe fehlt.", "Eine zweite fehlt."])
    v = gated.verification

    assert v["summary"] == "1 von 1 Aussagen des Modells geprüft und übernommen"
    assert v["missing_evidence"]["note"] == (
        "2 Hinweise des Modells auf fehlende Belege wurden nicht übernommen"
    )


# --- C: the subject of an explanation, clause by clause --------------------------------------------

ISSUE = (
    "Während die Vergütung für das Neugeborenen-Screening steigt, begründet das EDI die Kürzung der "
    f"Auftragstaxe damit, {NO_INSURANCE}"
)
BYPASSES = [
    ISSUE,
    f"Sobald 1368.00 steigt, wird dies damit begründet, {NO_INSURANCE}",
    f"Die Kürzung, die 1368.00 ausgleichen soll, begründet das EDI damit, {NO_INSURANCE}",
    "Das EDI, das 1368.00 erhöht, kürzt deshalb die Taxe.",
    "Obwohl 1368.00 wegen des Mehraufwands steigt, begründet das EDI die Kürzung der Auftragstaxe "
    f"damit, {NO_INSURANCE}",
    "Mit dem Mehraufwand beim Neugeborenen-Screening begründet das EDI diese Kürzung.",
    "Das EDI, das 1368.00 erhöht, nennt den Mehraufwand als Grund für diese Kürzung.",
    "Das EDI, das 1368.00 erhöht, führt dafür den Mehraufwand an.",
    f"Die Kürzung wird, obwohl 1368.00 steigt, damit begründet, {NO_INSURANCE}",
    "Das EDI erhöht 1368.00 und begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.",
    "Das EDI begründet die Erhöhung von 1368.00 mit dem Mehraufwand und die Kürzung der "
    "Auftragstaxe mit dem fehlenden Versicherungsschutz.",
    # the independent review of fec89b3: each was shown there
    ISSUE.replace("steigt,", "erhöht wird,"),  # a participle before the finite verb
    "Das EDI, das Position 1368.00 erhöht, begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.",
    "1368.00 steigt wegen des Mehraufwands und die Auftragstaxe sinkt wegen des fehlenden "
    "Versicherungsschutzes.",
    "Die Erhöhung von 1368.00 hat einen Grund, und das EDI begründet die Kürzung der Auftragstaxe mit "
    "dem Mehraufwand.",
    "Die Erhöhung von 1368.00 begründet das EDI mit dem Mehraufwand und die Kürzung der Auftragstaxe "
    "mit dem fehlenden Versicherungsschutz.",
    "Das EDI erhöht 1368.00 und es begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.",
]
ATTRIBUTION = {"foreign_reason", "unclear_reason"}


def yes_second_check() -> sc.SecondCheck:
    yes = jv.Verdict({"urteil": "belegt"}, None, (), True, None)
    return sc.SecondCheck("enforced", lambda calls, _: {c.id: sc.Asked(yes) for c in calls})


@pytest.mark.parametrize("text", BYPASSES)
@pytest.mark.parametrize("cited", [(RISE,), (RISE, CUT_DATE)])
@pytest.mark.parametrize("second", [sc.BASELINE, "enforced"])
def test_a_position_named_only_aside_of_the_explanation_is_not_what_it_explains(text, cited, second):
    """#211, an offline constructed regression (no recorded instance): after the cut of 4700.00, each
    explains the cut by the section of 1368.00 and was shown on answer-gate/5."""
    check = yes_second_check() if second == "enforced" else sc.BASELINE
    gated = ask((CORE,), (text, *cited), second=check)

    assert shown(gated) == [0]
    assert reasons(gated)[1][0] in ATTRIBUTION


@pytest.mark.parametrize(
    "text",
    [
        "Das EDI begründet mit dem Mehraufwand die Kürzung der Auftragstaxe.",
        "Dafür kürzt das EDI die Auftragstaxe.",
        f"Wenn 4700.00 sinkt, wird dies damit begründet, {NO_INSURANCE}",
        # the independent review of fec89b3: each was shown there
        "Das EDI begründet mit dem Mehraufwand eine Kürzung der Auftragstaxe.",
        "Das EDI begründet mit dem Mehraufwand bei 1368.00 die Kürzung der Auftragstaxe.",
        f"Weil die Auftragstaxe sinkt, wird dies damit begründet, {NO_INSURANCE}",
        f"Da die Auftragstaxe sinkt, wird dies damit begründet, {NO_INSURANCE}",
    ],
)
@pytest.mark.parametrize("second", [sc.BASELINE, "enforced"])
def test_after_the_rise_of_1368_an_explanation_of_the_cut_from_its_section_goes(text, second):
    check = yes_second_check() if second == "enforced" else sc.BASELINE
    for cited in [(RISE,), (RISE, CUT_DATE)]:
        gated = ask((RAISED, RISE), (text, *cited), selected=BOTH, second=check)

        assert shown(gated) == [0]
        assert reasons(gated)[1][0] in ATTRIBUTION


def test_the_code_s_foreign_reason_is_kept_and_its_reason_is_neutral_where_it_read_the_clause_aside():
    """«die Begründung» is withheld by product_evidence._foreign_reason as before; the position it
    read is the one of the fronted clause, so the reason shown is neutral. «der Grund» never reached
    that check and stays shown (precision control)."""
    noun = (
        "Obwohl 4700.00 sinkt, ist die Begründung für die Erhöhung von 1368.00 der Erhalt der gesamten "
        "Vergütung für das Neugeborenen-Screening."
    )
    gated = ask((CORE,), (noun, RISE))

    assert reasons(gated) == {1: ("citation_unrelated", NEUTRAL)}
    assert row(gated, 1)["basis"] == "neutral"
    assert shown(ask((CORE,), (noun.replace("die Begründung", "der Grund"), RISE))) == [0, 1]


@pytest.mark.parametrize(
    "text",
    [
        "Obwohl 4700.00 wegen der Reform sinkt, begründet das EDI die Erhöhung von 1368.00 damit, "
        "dass die gesamte Vergütung gleich bleiben soll.",
        "Das EDI, das 4700.00 senkt, nennt als Begründung für die Erhöhung von 1368.00 den Erhalt "
        "der Gesamtvergütung.",
    ],
)
def test_a_veto_whose_specific_reason_the_corrected_reading_cannot_establish_shows_the_neutral_one(text):
    """Both explain 1368.00 citing its own section; the veto stays, its specific reason would be
    false."""
    for selected in (("4700.00",), BOTH):
        gated = ask((CORE,), (text, RISE), selected=selected)
        assert shown(gated) == [0]
        assert reasons(gated)[1][1] == NEUTRAL


def test_the_code_s_foreign_reason_on_a_section_of_the_position_explained_shows_the_neutral_one():
    """The independent review of fec89b3: the early veto reads only the first heading line of section
    2.2, which is about 1745.00 too. The veto stays; its specific reason would be false."""
    text = "Die Begründung für die Änderung von 1745.00 ist die Aktualisierung des Referenzdokumentes."
    gated = ask((text, REFERENCE), selected=SEVEN_OF_2_2)

    assert shown(gated) == []
    assert reasons(gated) == {0: ("citation_unrelated", NEUTRAL)}


def test_a_veto_whose_subject_the_corrected_reading_reads_otherwise_shows_the_neutral_one():
    """The independent review of fec89b3: the reading of answer-gate/5 withheld it as explaining
    1368.00, read from the fronted clause; the corrected reading says 4700.00."""
    gated = ask((CORE,), (ISSUE, REFERENCE))

    assert shown(gated) == [0]
    assert reasons(gated)[1][1] == NEUTRAL
    assert row(gated, 1)["basis"] == "neutral"


MIDDLE = f"Wenn die Auftragstaxe sinkt, wird dies damit begründet, {NO_INSURANCE}"
LAST = f"Die Begründung dafür ist, {NO_INSURANCE}"


@pytest.mark.parametrize("middle", [RISE, CUT_REASON])
def test_a_withheld_statement_in_between_changes_what_a_later_dafuer_may_mean(middle):
    """On answer-gate/5: [0, 2] shown citing RISE (1 foreign_reason), [0, 1] citing CUT_REASON (2
    foreign_reason); the reviewer's «1 shown, 2 withheld» is not reproduced. A «dafür» behind a
    statement the reader does not see cannot take the one before it."""
    gated = ask((RAISED, RISE), (MIDDLE, middle), (LAST, RISE), selected=BOTH)

    assert shown(gated) == [0]
    assert {i: c for i, (c, _) in reasons(gated).items()}.keys() == {1, 2}


def test_a_dafuer_behind_a_hidden_statement_reads_what_that_statement_explains():
    """The independent review of fec89b3: [0, 2] there. The statement in between is withheld because
    it explains the cut of the Auftragstaxe; the reading of answer-gate/5 took 1368.00 from its fronted
    clause, so the hidden statement seemed to agree with the one the reader sees."""
    gated = ask((RAISED, RISE), (ISSUE, RISE), (LAST, RISE), selected=BOTH, second=yes_second_check())

    assert shown(gated) == [0]


@pytest.mark.parametrize(("middle", "kept"), [(RISE, [0, 2]), (CUT_REASON, [0])])
def test_a_shown_statement_that_names_no_position_does_not_end_the_look_back(middle, kept):
    """The independent review of fec89b3: [0, 2, 3] there. A shown statement in between that names no
    position lends nothing: the «dafür» still reaches back across the hidden one. Citing p5/s2.4/2,
    5f8424f showed the middle, and since the review of 5e25b29 the statement in between goes with it:
    it names no position, and the reader would read it with the rise of 1368.00 (``unclear_subject``).
    Citing p6/s2.5/5, answer-gate/5 withheld the middle too, and it stays as there."""
    neutral = ("Die Änderung tritt am 1. Juli 2026 in Kraft.", CUT_DATE)
    gated = ask((RAISED, RISE), (MIDDLE, middle), neutral, (LAST, RISE), selected=BOTH)

    assert shown(gated) == kept
    assert reasons(gated)[3][0] in ATTRIBUTION


def test_a_chain_where_only_the_corrected_reading_withholds_the_middle():
    """On answer-gate/5 all three are shown: the middle reads 1368.00 from its relative clause, and
    the last borrows it. Read clause by clause the middle's «deshalb» has no subject of its own, the
    statement before names 4700.00 and its own clause aside 1368.00: unclear. Then the last one's
    «dafür» stands behind a statement the reader does not see."""
    middle = "Das EDI, das 1368.00 erhöht, kürzt deshalb die Taxe."
    gated = ask((CORE,), (middle, RISE), (LAST, RISE))

    assert shown(gated) == [0]
    assert row(gated, 1)["diagnosis"] == {"rule": "corrected", "cycle": 1}


# --- monotonicity ----------------------------------------------------------------------------------


def every_recorded_answer():
    for family in de.place_replay.recorded():
        yield family.run_id, family.gated()
    for run in de.live_runs():
        yield run["run_id"], de.replayed_live(run)


def test_the_traversal_never_releases_what_the_reading_of_answer_gate_5_withholds():
    """For identical statements, citations, positions, verdicts and second checks: what the traversal
    withholds holds everything the reading of answer-gate/5 withholds on its own."""
    for run_id, gated in every_recorded_answer():
        claims = gated.protocol["answer"]["claims"]
        rows = [
            r | {"released": True, "confirmed_by": r["attribution"]["released_before"]}
            if r.get("attribution")
            else r
            for r in gated.protocol["gate"]["statements"]
        ]
        positions = [de.briefs()[c]["item"] for c in _codes(gated)]
        records = de.passage_replay.inputs()["after"]
        known = attribution.names(records)
        today = attribution._today(claims, rows, positions, known, records)
        assert today.keys() <= attribution.withheld(claims, rows, positions, records).keys(), run_id


def _codes(gated) -> list[str]:
    return [c["position"] for c in gated.verification["checks"]]


# --- precision controls ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "text",
    [
        "Die Erhöhung der Position 1368.00 begründet das EDI unter Verweis auf die Auftragstaxe.",
        "Weil die Auftragstaxe um 5 TP sinkt, steigt die Position 1368.00 entsprechend.",
    ],
)
def test_precision_control_an_explicit_subject_of_the_main_clause_decides(text):
    assert shown(ask((CORE,), (text, RISE))) == [0, 1]


def test_precision_control_the_reason_of_the_rise_in_an_answer_on_1368():
    text = f"Die Erhöhung von 1368.00 begründet das EDI damit, dass {NOT_HERE}"

    assert shown(ask((RAISED, RISE), (text, RISE), selected=("1368.00",))) == [0, 1]


@pytest.mark.parametrize(("run_id", "kept"), [("21e07da7", (6, 7)), ("7f5821b4", (4, 5))])
def test_precision_control_recorded_explanations_stay(run_id, kept):
    """21e07da7: «Als Ausgleich für ...» is a phrase, not a clause; 7f5821b4 is LIVE (Claude route)."""
    gated = de.replayed_live(de.live_run(run_id)) if run_id == "7f5821b4" else recorded(run_id)

    assert set(kept) <= set(shown(gated))


def test_precision_control_the_demo_statement_of_4700_is_confirmed_by_the_brief():
    gated = ask((CORE,))

    assert shown(gated) == [0]
    assert gated.answer["claims"][0]["confirmed_by"] == "brief"


def test_the_gate_names_its_new_version():
    """#207 raised it to 6; F07 of the review of 352d7ce to 7."""
    assert answer_gate.VERSION == "answer-gate/7"
    assert ask((CORE,)).verification["source_check"]["versions"]["gate"] == "answer-gate/7"


# --- the measurement's exports (Addendum 4, the independent review of fec89b3) --------------------

EXPORTED = de.gate_replay.NOW / "decisions"
DECIDED = ("mark", "released", "confirmed_by", "kind", "cause", "group", "reason", "basis")
READ_FROM = ("citations", "positions", "judged", "second")


@pytest.mark.parametrize("side", ["base", "new"])
@pytest.mark.parametrize("name", list(de.EXPORTS))
def test_every_export_carries_the_whole_decision_and_what_it_was_read_from(side, name):
    rows = json.loads((EXPORTED / side / name).read_text(encoding="utf-8"))

    assert rows
    assert all(set(DECIDED) | set(READ_FROM) | {"text"} <= r.keys() for r in rows)


def _two_exports(**change) -> tuple[list[dict], list[dict]]:
    one = {
        "family": "f", "run_id": "r", "where": "claims", "index": 0, "text": "t", "citations": ["p"],
        "positions": ["4700.00"], "mark": "confirmed", "released": True, "confirmed_by": "judges",
        "cause": None, "reason": None, "judged": True, "second": "answered",
    }  # fmt: skip
    return [one], [one | change]


@pytest.mark.parametrize(
    "change",
    [
        {"second": "not_asked"},
        {"judged": None},
        {"confirmed_by": "brief"},
        {"citations": ["q"]},
    ],
)
def test_the_comparison_refuses_statements_read_from_other_inputs_or_confirmed_otherwise(change):
    with pytest.raises(ValueError, match="another statement|read otherwise|confirmed otherwise"):
        de.compared(*_two_exports(**change))


def test_a_statement_the_code_confirmed_keeps_the_kind_its_source_check_gave_it():
    gated = de.replayed_live(de.live_run("7f5821b4"))
    (first,) = [r for r in de.rows(gated, ()) if (r["where"], r["index"]) == ("claims", 0)]

    assert (first["confirmed_by"], first["kind"]) == ("brief", "not_confirmed")


def test_a_changed_statement_of_s1_names_the_source_of_its_own_label(tmp_path):
    labels = json.loads(je.LABELS.read_text(encoding="utf-8"))
    sid, own = next((k, v) for k, v in labels.items() if v.get("label_source"))
    moved = {
        "family": "s1", "run_id": "r", "where": "claims", "index": 0, "statement": sid, "pass": 1,
        "mode": "baseline", "label": own["label"], "text": "t", "cause": "says_nothing",
        "reason": "x", "basis": "cause", "before": {"cause": "says_nothing", "reason": "y"},
    }  # fmt: skip
    for name in de.EXPORTS:
        rows = [moved] if name == "sets.json" else []
        (tmp_path / name).write_text(json.dumps({"changed_cause": rows}), encoding="utf-8")

    (found,) = de.changed(tmp_path, known=SimpleNamespace())

    assert found["label_source"] == own["label_source"]


def _api_and_record(gated) -> tuple[dict, dict]:
    api = {(n["where"], n["index"]): n["reason"] for n in gated.verification["not_released"]}
    exported = {
        (r["where"], r["index"]): r["reason"]
        for r in de.rows(gated, ())
        if not r["released"] and r["where"] == "claims"
    }
    return api, exported


def test_the_reason_exported_is_the_one_the_api_gives_in_every_recorded_and_live_answer():
    for run_id, gated in every_recorded_answer():
        api, exported = _api_and_record(gated)
        assert api == exported, run_id


@pytest.mark.parametrize("name", de.second_check_replay.SETS)
def test_the_reason_exported_is_the_one_the_api_gives_in_every_answer_of_a_set(name):
    product = de.second_check_replay.as_product(name)
    for answer, number in product.v0:
        api, exported = _api_and_record(de.second_check_replay.enforced(product, number, answer))
        assert api == exported, (name, answer, number)


# --- the independent review of 5e25b29: Erhan's one further round, two findings ---------------------

CUT_WHY = (
    "Die Kürzung, die die Auftragstaxe betrifft, wird mit Wirtschaftlichkeit und Billigkeit begründet."
)
BY_FIVE = "Sie wird um CHF 5 gekürzt."
SECOND = [sc.BASELINE, "enforced"]


@pytest.mark.parametrize("why", [CUT_REASON, CUT_DATE])
@pytest.mark.parametrize("second", SECOND)
def test_behind_an_explanation_5f8424f_showed_a_statement_without_its_own_position_goes(why, second):
    """P1 of the review of 5e25b29, an offline constructed regression on the July 2026 passages with
    accepting judges, in an answer on 4700.00. 5f8424f showed all three; the corrected reading withholds
    the explanation (its relative clause names the Auftragstaxe), and «Sie wird um CHF 5 gekürzt.» then
    stood right behind the rise of 1368.00, as if 1368.00 were cut. It goes with the explanation."""
    check = yes_second_check() if second == "enforced" else sc.BASELINE
    gated = ask((RAISED, RISE), (CUT_WHY, why), (BY_FIVE, CUT_REASON), second=check)

    assert shown(gated) == [0]
    assert reasons(gated) == {
        1: ("unclear_reason", NEUTRAL),
        2: (attribution.UNCLEAR_SUBJECT, attribution.NEUTRAL_SECTION),
    }
    assert (row(gated, 2)["basis"], row(gated, 2)["diagnosis"]["rule"]) == ("cause", "context")


@pytest.mark.parametrize("second", SECOND)
def test_precision_control_behind_it_a_statement_that_names_its_position_stays(second):
    """Controls of the same answer, shown on 5f8424f and on 5e25b29: «Weil die Auftragstaxe ... sinkt,
    steigt die Position 1368.00 ...» names both positions itself; and behind the code's confirmed cut
    of 4700.00 «Sie» reads that one."""
    check = yes_second_check() if second == "enforced" else sc.BASELINE
    because = "Weil die Auftragstaxe um 5 TP sinkt, steigt die Position 1368.00 entsprechend."

    assert shown(ask((RAISED, RISE), (CUT_WHY, CUT_REASON), (because, RISE), second=check)) == [0, 2]
    assert shown(
        ask((RAISED, RISE), (CUT_WHY, CUT_REASON), (CORE,), (BY_FIVE, CUT_REASON), second=check)
    ) == [0, 2, 3]


@pytest.mark.parametrize("second", SECOND)
def test_precision_control_behind_a_veto_of_answer_gate_5_nothing_more_goes(second):
    """5f8424f withheld the explanation itself and showed what followed: so does this gate."""
    check = yes_second_check() if second == "enforced" else sc.BASELINE
    reason = f"Die Begründung dafür ist, dass {NOT_HERE}"
    gated = ask((CORE,), (reason, RISE), (BY_FIVE, CUT_REASON), second=check)

    assert shown(gated) == [0, 2]
    assert row(gated, 1)["diagnosis"]["rule"] == "answer-gate/5"


def test_a_number_of_a_position_s_form_is_called_a_position_only_where_the_statement_says_so():
    """P2 of the review of 5e25b29: «bei 1368.00 Schweizer Franken» is an amount; the guard reads a
    position number by its form, and the reason called it «Die Position 1368.00». A position is named so
    only where the statement calls it one."""
    amount = ask(("Die Auftragstaxe bleibt unverändert bei 1368.00 Schweizer Franken.", CUT_REASON))
    named = ask(("Die Positionen 4700.00 und 1368.00 bleiben unverändert.", CUT_REASON))

    assert reasons(amount) == {
        0: ("brief_unconfirmed", "Die Angabe 1368.00 steht in keiner der zitierten Passagen")
    }
    assert row(amount, 0)["basis"] == "absent"
    assert reasons(named) == {
        0: ("brief_unconfirmed", "Die Position 1368.00 steht in keiner der zitierten Passagen")
    }


@pytest.mark.parametrize("second", SECOND)
def test_an_amount_of_a_position_s_form_gives_a_statement_behind_the_veto_no_position(second):
    """P1 of the review of af1956e: «1368.00 Schweizer Franken» is an amount, and it ended the look
    back: «Sie wird um CHF 5 gekürzt, ...» stood right behind the rise of 1368.00 again ([0, 3]). Only
    a position the statement names as one gives it its own."""
    check = yes_second_check() if second == "enforced" else sc.BASELINE
    gated = ask(
        (RAISED, RISE),
        (CUT_WHY, CUT_REASON),
        ("Betroffen ist die Taxe pro Auftrag.", CUT_REASON),
        ("Sie wird um CHF 5 gekürzt, nicht um 1368.00 Schweizer Franken.", CUT_REASON, RISE),
        second=check,
    )

    assert shown(gated) == [0]
    assert {i: cause for i, (cause, _) in reasons(gated).items()} == {
        1: "unclear_reason",
        2: attribution.UNCLEAR_SUBJECT,
        3: attribution.UNCLEAR_SUBJECT,
    }


@pytest.mark.parametrize(
    "text",
    [
        "Die Auftragstaxe beträgt pro Position 1368.00 Schweizer Franken.",
        "Die Auftragstaxe beträgt pro Position 1368.00.",
    ],
)
def test_a_number_per_position_or_before_a_currency_is_not_called_a_position(text):
    """P2 of the review of af1956e: «pro Position 1368.00 Schweizer Franken» names the amount per
    position; the word «Position» before it does not make it one."""
    assert reasons(ask((text, CUT_REASON)))[0][1] == (
        "Die Angabe 1368.00 steht in keiner der zitierten Passagen"
    )


# --- causal support: a known limit (Addendum 2c), not fixed here -------------------------------------

UNSUPPORTED_CAUSE = {
    "the reason of the cut, for the rise, citing RISE": (
        f"Die Erhöhung von 1368.00 begründet das EDI damit, {NO_INSURANCE}",
        (RISE,),
    ),
    "the same, citing RISE and SCREENING": (
        f"Die Erhöhung von 1368.00 begründet das EDI damit, {NO_INSURANCE}",
        (RISE, SCREENING),
    ),
    "the sentence of #211, citing the neutral section 2.4 only": (ISSUE, (CUT_DATE,)),
}


@pytest.mark.parametrize(("text", "cited"), UNSUPPORTED_CAUSE.values(), ids=UNSUPPORTED_CAUSE)
def test_known_limit_a_reason_the_cited_passages_do_not_give_for_that_change_is_still_shown(text, cited):
    """KNOWN LIMIT (issue «Kausalbeleg fehlt»): the right position is not the right reason. RISE gives
    the rise of 1368.00 another reason, SCREENING explains paper invoices, section 2.4/3 is neutral;
    accepting judges let each through, and no deterministic check binds an asserted reason to its
    evidence. This test holds today's behaviour: when a fix withholds them, it fails, and becomes
    ``1 not in shown(...)``. Not an xfail: CI counts an xfail as a skipped test."""
    gated = ask((CORE,), (text, *cited), selected=BOTH)

    assert 1 in shown(gated)


# --- LIVE ------------------------------------------------------------------------------------------

LIVE_RUNS = de.EVIDENCE / "2026-12-18-true-reason/live/runs.json"


def test_the_live_runs_of_this_ticket_are_decided_again_as_they_ran():
    """LIVE, 18 December 2026 at ed743a7: read back through the gate with the verdicts and the second
    check they recorded, every statement gets the decision, cause and reason it got when it ran, and
    only the local run produced an explanation that stands beside another position."""
    runs = json.loads(LIVE_RUNS.read_text(encoding="utf-8"))["runs"]
    assert [(r["route"], r["positions"]) for r in runs] == [
        ("claude", ["1012.00", "1745.00"]),
        ("claude", ["4700.00"]),
        ("local", ["4700.00"]),
    ]
    for run in runs:
        decided = de.replayed_live(run).protocol["gate"]["statements"]
        as_run = run["gate"]["statements"]
        assert [(r["where"], r["index"], r["released"], r["cause"], r["reason"]) for r in decided] == [
            (r["where"], r["index"], r["released"], r["cause"], r["reason"]) for r in as_run
        ], run["run_id"]
    by_attribution = [
        {r["index"]: r["cause"] for r in run["gate"]["statements"] if r.get("attribution")}
        for run in runs
    ]
    assert by_attribution == [{}, {}, {2: "foreign_reason", 3: "foreign_section", 4: "foreign_reason"}]
