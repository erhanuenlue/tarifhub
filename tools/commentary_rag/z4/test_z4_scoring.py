"""Tests of the Z4 scores (``z4_scoring``) on six invented answers whose every count is worked
out by hand in the comments. No model: the judgement rows are written here.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_scoring as zs

EDITIONS = ["2024-01-01", "2024-07-01"]  # what the question asks about; the corpus also has 2025


def _item(aid: str, statements: int, claims: list[list[str]]) -> dict:
    """A packet item with ``statements`` required statements and one claim per citation list."""
    return {
        "answer_id": aid,
        "question": "Frage",
        "editions": EDITIONS,
        "required_statements": [
            {"id": f"S{n}", "text": f"Aussage {n}"} for n in range(1, statements + 1)
        ],
        "answer": {
            "status": "answered" if claims else "insufficient_evidence",
            "claims": [
                {"text": f"Behauptung {n}", "citations": cited}
                for n, cited in enumerate(claims, start=1)
            ],
            "missing_evidence": [],
        },
        "cited_sources": [
            {"passage_key": key, "text": "Text"}
            for key in sorted({key for cited in claims for key in cited})
        ],
    }


def _row(  # noqa: PLR0913
    aid: str, metric: str, about: tuple, verdict: str, p=None, choice=None
) -> dict:
    return {
        "key": "|".join((aid, metric, *about)),
        "answer_id": aid,
        "metric": metric,
        "about": list(about),
        "probability": p,
        "choice": choice,
        "verdict": verdict,
    }


ITEMS = [
    _item("X01", 2, [["p1"], ["p1", "p2"]]),  # A: half right, one claim about the wrong edition
    _item("X02", 2, [["p1"]]),  # B: right
    _item("X03", 0, []),  # A: nothing to answer, and it abstains
    _item("X04", 0, [["p1"]]),  # B: nothing to answer, and it answers anyway
    _item("X05", 2, []),  # A: declines although the material answers
    _item("X06", 2, [["p1"]]),  # B: one statement the judge refused
]
ABSTENTION_EXPECTED = {"X03": True, "X04": True}
VARIANT = {"X01": "A", "X02": "B", "X03": "A", "X04": "B", "X05": "A", "X06": "B"}
ROWS = [
    _row("X01", "statement", ("S1",), "ja", 0.9),
    _row("X01", "statement", ("S2",), "nein", 0.2),
    _row("X01", "recall", ("S1",), "ja", 0.8),
    _row("X01", "recall", ("S2",), "pruefen", 0.5),
    _row("X01", "precision", ("1", "p1"), "ja", 0.9, "supports"),
    _row("X01", "precision", ("2", "p1"), "nein", 0.1, "says_nothing"),
    _row("X01", "precision", ("2", "p2"), "ja", 0.8, "supports"),
    _row("X01", "edition", ("1",), "ja", 0.9, "2024-07-01"),
    _row("X01", "edition_named", ("1",), "ja", 0.95),
    _row("X01", "edition", ("2",), "ja", 0.8, "2025-01-01"),  # not an edition of the question
    _row("X01", "edition_named", ("2",), "ja", 0.9),
    _row("X01", "abstention", (), "nein", 0.05),
    _row("X02", "statement", ("S1",), "ja", 0.9),
    _row("X02", "statement", ("S2",), "ja", 0.8),
    _row("X02", "recall", ("S1",), "ja", 0.9),
    _row("X02", "recall", ("S2",), "ja", 0.9),
    _row("X02", "precision", ("1", "p1"), "ja", 0.9, "supports"),
    _row("X02", "edition", ("1",), "pruefen", 0.4, "2024-01-01"),
    _row("X02", "edition_named", ("1",), "nein", 0.1),  # names no edition: nothing to compare
    _row("X02", "abstention", (), "nein", 0.1),
    _row("X03", "abstention", (), "ja", 0.92),
    _row("X04", "precision", ("1", "p1"), "ja", 0.9, "supports"),
    _row("X04", "edition", ("1",), "pruefen", 0.4, "2024-01-01"),
    _row("X04", "edition_named", ("1",), "nein", 0.1),
    _row("X04", "abstention", (), "nein", 0.1),
    _row("X05", "abstention", (), "ja", 0.9),
    _row("X06", "statement", ("S1",), "ja", 0.9),
    _row("X06", "statement", ("S2",), "kein_urteil"),
    _row("X06", "recall", ("S1",), "ja", 0.9),
    _row("X06", "recall", ("S2",), "ja", 0.9),
    _row("X06", "precision", ("1", "p1"), "ja", 0.9, "supports"),
    _row("X06", "edition", ("1",), "pruefen", 0.4, "2024-01-01"),
    _row("X06", "edition_named", ("1",), "pruefen", 0.5),
    _row("X06", "abstention", (), "nein", 0.1),
]


@pytest.fixture(scope="module")
def scored() -> dict:
    return zs.score(ITEMS, ROWS, abstention_expected=ABSTENTION_EXPECTED)


def test_an_answer_is_counted_per_statement_citation_and_claim(scored: dict) -> None:
    first = scored["X01"]

    assert first["statements"] == {"total": 2, "ja": 1, "nein": 1, "pruefen": 0, "kein_urteil": 0}
    assert first["recall"] == {"total": 2, "ja": 1, "nein": 0, "pruefen": 1, "kein_urteil": 0}
    assert first["precision"] == {"total": 3, "ja": 2, "nein": 1, "pruefen": 0, "kein_urteil": 0}
    assert first["temporal"] == {"claims": 2, "ok": 1, "error": 1, "not_named": 0, "undecided": 0}
    assert first["abstention"] == {"expected": False, "verdict": "nein", "outcome": "answered"}


def test_the_edition_a_claim_names_is_compared_with_the_question_s_editions_in_code(
    scored: dict,
) -> None:
    assert scored["X01"]["temporal"]["error"] == 1  # 2025-01-01 is outside the question
    assert scored["X02"]["temporal"] == {
        "claims": 1,
        "ok": 0,
        "error": 0,
        "not_named": 1,
        "undecided": 0,
    }
    assert scored["X06"]["temporal"]["undecided"] == 1  # whether it names one is unsettled


def test_an_answer_without_a_claim_states_nothing_and_cites_nothing(scored: dict) -> None:
    declined = scored["X05"]

    assert declined["statements"] == {"total": 2, "ja": 0, "nein": 2, "pruefen": 0, "kein_urteil": 0}
    assert declined["recall"] == {"total": 2, "ja": 0, "nein": 2, "pruefen": 0, "kein_urteil": 0}
    assert declined["precision"]["total"] == 0


def test_abstaining_is_right_only_where_the_question_expects_it(scored: dict) -> None:
    outcomes = {aid: row["abstention"]["outcome"] for aid, row in scored.items()}

    assert outcomes == {
        "X01": "answered",
        "X02": "answered",
        "X03": "correct_abstention",
        "X04": "missed_abstention",
        "X05": "false_abstention",
        "X06": "answered",
    }


def test_the_overall_verdict_follows_the_documented_table(scored: dict) -> None:
    assert {aid: row["verdict"] for aid, row in scored.items()} == {
        "X01": "teilweise",  # one of two statements
        "X02": "ja",  # every statement, no unsupported citation, no wrong edition
        "X03": "ja",  # abstains where expected
        "X04": "nein",  # answers where an abstention is expected
        "X05": "nein",  # abstains although the material answers
        "X06": "pruefen",  # a statement without a judgement
    }


def test_the_score_is_the_mean_statement_probability_or_the_abstention_probability(
    scored: dict,
) -> None:
    assert scored["X01"]["score"] == pytest.approx(0.55)  # (0.9 + 0.2) / 2
    assert scored["X02"]["score"] == pytest.approx(0.85)  # (0.9 + 0.8) / 2
    assert scored["X03"]["score"] == pytest.approx(0.92)  # the abstention expected
    assert scored["X04"]["score"] == pytest.approx(0.1)
    assert scored["X05"]["score"] == 0.0  # no claim: nothing stated
    assert scored["X06"]["score"] is None  # a statement without a probability


def test_an_all_yes_answer_with_an_unsupported_citation_or_a_wrong_edition_is_partial() -> None:
    item = _item("X09", 1, [["p1"]])
    base = [
        _row("X09", "statement", ("S1",), "ja", 0.9),
        _row("X09", "recall", ("S1",), "ja", 0.9),
        _row("X09", "abstention", (), "nein", 0.1),
    ]
    unsupported = [
        *base,
        _row("X09", "precision", ("1", "p1"), "nein", 0.1, "contradicts"),
        _row("X09", "edition_named", ("1",), "nein", 0.1),
        _row("X09", "edition", ("1",), "pruefen", 0.4, "2024-01-01"),
    ]
    wrong_edition = [
        *base,
        _row("X09", "precision", ("1", "p1"), "ja", 0.9, "supports"),
        _row("X09", "edition_named", ("1",), "ja", 0.9),
        _row("X09", "edition", ("1",), "ja", 0.9, "2025-01-01"),
    ]
    unsettled = [
        *base,
        _row("X09", "precision", ("1", "p1"), "pruefen", 0.5, "supports"),
        _row("X09", "edition_named", ("1",), "nein", 0.1),
        _row("X09", "edition", ("1",), "pruefen", 0.4, "2024-01-01"),
    ]

    def verdict(rows: list[dict]) -> str:
        return zs.score([item], rows, abstention_expected={})["X09"]["verdict"]

    assert verdict(unsupported) == "teilweise"
    assert verdict(wrong_edition) == "teilweise"
    assert verdict(unsettled) == "pruefen"


def test_a_claim_that_cites_nothing_keeps_an_all_yes_answer_from_being_correct() -> None:
    item = _item("X09", 1, [["p1"], []])  # the second claim cites no passage
    rows = [
        _row("X09", "statement", ("S1",), "ja", 0.9),
        _row("X09", "recall", ("S1",), "ja", 0.9),
        _row("X09", "precision", ("1", "p1"), "ja", 0.9, "supports"),
        _row("X09", "edition_named", ("1",), "nein", 0.1),
        _row("X09", "edition_named", ("2",), "nein", 0.1),
        _row("X09", "abstention", (), "nein", 0.1),
    ]

    only = zs.score([item], rows, abstention_expected={})["X09"]

    assert only["uncited_claims"] == 1
    assert only["precision"]["total"] == 1  # precision counts citations, so it stays 1 of 1
    assert only["verdict"] == "teilweise"
    cited = zs.score([_item("X09", 1, [["p1"]])], rows, abstention_expected={})["X09"]
    assert cited["uncited_claims"] == 0 and cited["verdict"] == "ja"


def test_a_question_that_was_never_asked_is_a_missing_judgement_not_a_no() -> None:
    item = _item("X09", 1, [["p1"]])
    rows = [_row("X09", "abstention", (), "nein", 0.1)]  # the other requests did not run

    only = zs.score([item], rows, abstention_expected={})["X09"]

    assert only["statements"] == {"total": 1, "ja": 0, "nein": 0, "pruefen": 0, "kein_urteil": 1}
    assert only["precision"]["kein_urteil"] == 1
    assert only["temporal"]["undecided"] == 1
    assert only["verdict"] == "pruefen"
    assert only["score"] is None


def test_an_answer_the_judge_never_judged_has_no_verdict_and_is_not_a_review() -> None:
    item = _item("X09", 1, [["p1"]])
    failed = [
        _row("X09", "statement", ("S1",), "kein_urteil"),
        _row("X09", "abstention", (), "kein_urteil"),
    ]

    never = zs.score([item], [], abstention_expected={})

    assert never["X09"]["verdict"] == "kein_urteil"
    assert zs.score([item], failed, abstention_expected={})["X09"]["verdict"] == "kein_urteil"
    assert zs.summarise(never, {"X09": "A"})["A"]["verdicts"] == {
        "ja": 0,
        "teilweise": 0,
        "nein": 0,
        "pruefen": 0,
        "kein_urteil": 1,
    }


def test_the_variants_are_summed_over_their_answers(scored: dict) -> None:
    summary = zs.summarise(scored, VARIANT)

    # A is X01, X03, X05: statements 1 of 4, recall 1 of 4, precision 2 of 3, editions 1 wrong of 2
    assert summary["A"]["answers"] == 3
    assert summary["A"]["statement_fulfilment"] == {"rate": 0.25, "ja": 1, "total": 4, "undecided": 0}
    assert summary["A"]["citation_recall"] == {"rate": 0.25, "ja": 1, "total": 4, "undecided": 1}
    assert summary["A"]["citation_precision"]["rate"] == pytest.approx(2 / 3)
    assert summary["A"]["temporal_error"] == {"rate": 0.5, "error": 1, "compared": 2, "undecided": 0}
    assert summary["A"]["abstention"] == {
        "answered": 1,
        "correct_abstention": 1,
        "missed_abstention": 0,
        "false_abstention": 1,
        "undecided": 0,
    }
    assert summary["A"]["verdicts"] == {
        "ja": 1,
        "teilweise": 1,
        "nein": 1,
        "pruefen": 0,
        "kein_urteil": 0,
    }
    # B is X02, X04, X06: statements 3 of 4 with one undecided, recall 4 of 4, precision 3 of 3
    assert summary["B"]["statement_fulfilment"] == {"rate": 0.75, "ja": 3, "total": 4, "undecided": 1}
    assert summary["B"]["citation_recall"]["rate"] == 1.0
    assert summary["B"]["citation_precision"] == {"rate": 1.0, "ja": 3, "total": 3, "undecided": 0}
    assert summary["B"]["temporal_error"] == {"rate": None, "error": 0, "compared": 0, "undecided": 1}
    assert summary["B"]["abstention"]["missed_abstention"] == 1
    assert summary["B"]["verdicts"] == {
        "ja": 1,
        "teilweise": 0,
        "nein": 1,
        "pruefen": 1,
        "kein_urteil": 0,
    }
