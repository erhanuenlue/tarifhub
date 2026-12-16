"""Offline tests of the new questions' preparation (#184): the protection check on an invented
split, the run export and the blind sheet. Nothing here reads the real split."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge_questions as jq
import passage_replay


class Lock:
    """An invented lock: one edition is held back."""

    def reason(self, edition: str) -> str | None:
        """Why an edition may not be read, or None."""
        return "held back" if edition == "2030-01-01" else None


PARTS = {"2030-07-01": {"sections": {"9.9"}, "pages": {7}}}


def passage(edition="2030-07-01", section="1.1", page=1) -> dict:
    return {"edition": edition, "section": section, "page": page}


def test_a_question_passes_only_when_every_passage_is_permitted():
    def check(*passages):
        return jq.permitted(passages, Lock(), PARTS)

    assert check(passage(), passage(page=2))
    assert not check(passage(), passage(section="9.9"))
    assert not check(passage(), passage(page=7))
    assert not check(passage(), passage(edition="2030-01-01"))
    assert not check()  # nothing supplied is nothing decided


# --- the blind sheet, over made-up runs -----------------------------------------------------------


def run(route: str, positions: list[str], claims: list | None, at: str, run_id: str) -> dict:
    answer = (
        None if claims is None else {"claims": [{"text": t, "citations": c} for t, c in claims]}
    )
    return {
        "run_id": run_id,
        "created_at": at,
        "route": route,
        "positions": positions,
        "outcome": "answer" if claims is not None else "refused",
        "answer": answer,
    }


P1, P2 = "2026-07-01/p3/s2.1/1", "2026-07-01/p3/s2.1/2"
RUNS = [
    run("claude", ["1.00"], [("Satz A.", [P1]), ("Satz B | mit Strich.", [P1, P2])], "T1", "ca-1"),
    run("claude", ["1.00"], [("Ein zweiter Lauf.", [P1])], "T5", "ca-5"),
    run(
        "local", ["1.00"], [("Satz A.", [P1]), ("Satz A.", [P2]), ("Ohne Beleg.", [])], "T2", "ca-2"
    ),
    run("local", ["2.00"], None, "T3", "ca-3"),
]


def test_the_first_run_counts_and_the_same_wording_stands_once():
    made = jq.rows(RUNS)

    assert [r["nr"] for r in made] == [1, 2, 3, 4]
    assert {(r["text"], tuple(r["citations"])) for r in made} == {
        ("Satz A.", (P1,)),
        ("Satz A.", (P2,)),
        ("Satz B | mit Strich.", (P1, P2)),
        ("Ohne Beleg.", ()),
    }
    both = next(r for r in made if r["text"] == "Satz A." and r["citations"] == [P1])
    assert both["members"] == [{"run": "ca-1", "index": 0}, {"run": "ca-2", "index": 0}]
    assert made == jq.rows(RUNS[::-1])  # the order of the runs decides nothing


def test_the_sheet_tells_nothing_of_where_a_statement_came_from():
    text = jq.sheet(jq.rows(RUNS), passage_replay.inputs()["after"])
    table = [line for line in text.splitlines() if line.startswith("| ")][2:]

    assert text.splitlines()[2].startswith("4 Zeilen. Geschätzter Aufwand: 10 bis 10 Minuten")
    assert len(table) == 4 and all(line.endswith("| | |") for line in table)
    assert sum("keine Passage zitiert" in line for line in table) == 1
    assert any("Satz B / mit Strich." in line for line in table)
    for word in ("ca-", "claude", "local", "lokal", "released", "judge", "1.00"):
        assert word not in "\n".join(table)
