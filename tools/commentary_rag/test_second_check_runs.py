"""Offline tests of the export, the counts and the blind sheet of the second check's live runs (#184).
The record is made by the gate itself with stand-in judges (``test_second_check``); no model call."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx
import second_check as sc
import second_check_runs as runs
from test_answer_gate import COSTS, RECORDS, S24_3, SAVES, claim
from test_brief_confirmation import RUN2_CLAIM_1
from test_product_evidence import S25_5
from test_second_check import SAID, Provider, check, gate

UNCITED = "Es sollen jährlich CHF 85 Millionen eingespart werden."


def record(says: dict, positions: str = "1474.10") -> dict:
    """A run record as the API writes it, around an answer the gate decided on."""
    claims = [claim(SAVES, S24_3), claim(RUN2_CLAIM_1, S25_5), claim(COSTS, S24_3), claim(UNCITED)]
    gated = gate(check("enforced", Provider(says)), claims)
    return {
        "run_id": "ca-test",
        "created_at": "2026-12-17T00:00:00+00:00",
        "provider": {"route": "claude"},
        "question": f"Was hat sich bei der Position {positions} geändert?",
        "evidence": {},
        "outcome": "answer",
        "detail": None,
        "answer_problems": None,
        "passages": [{"passage_id": pid, "how": "brief", **r} for pid, r in RECORDS.items()],
        "calls": [],
        "attempts": [],
        "elapsed_ms": 1000,
        "cost_usd": 0.1,
        **gated.protocol,
        "shown": {"answer": gated.answer, "verification": gated.verification},
    }


def test_an_export_holds_the_answer_and_no_words_of_a_passage():
    made = runs.exported(record({COSTS: {**SAID, "urteil": "teilweise"}}))

    text = json.dumps(made, ensure_ascii=False)
    assert all(words in text for words in (SAVES, COSTS, UNCITED, SAID["begruendung"]))
    for passage in RECORDS.values():  # no passage, and none of the words the judge quoted from it
        assert passage["text"][:60] not in text
    assert "zitat" not in text and "ZITAT-DES" not in text
    quotes = [q for s in made["second_check"]["statements"] for q in s.get("quotes") or []]
    assert quotes and all(set(q) == {"id", "outcome", "form", "characters"} for q in quotes)
    quote = quotes[0]
    assert (quote["id"], quote["outcome"], quote["characters"] > 0) == (S24_3, "verbatim", True)


def test_the_counts_keep_the_stages_apart():
    counted = runs.counted(runs.exported(record({COSTS: {"urteil": "teilweise"}})))

    assert {k: v for k, v in counted.items() if "USD" not in k and "seconds" not in k} == {
        "run_id": "ca-test",
        "route": "claude",
        "positions": ["1474.10"],
        "mode": "enforced",
        "outcome": "answer",
        "generated": 4,
        "released by the code": 1,
        "released after both checks": 1,
        "withheld before the second check": {"citation_mismatch": 1},
        "withheld by the second check": {"semantic_partial": 1},
        "second judge asked": 2,
        "of them without a verdict": 0,
        "requests sent": 2,
        "released on the judges' word without «belegt» and valid quotes": 0,
        "shown, but withheld in the record": 0,
    }


@pytest.mark.parametrize("wrong", ["urteil", "quote", "no quote", "failed"])
def test_the_counts_see_a_release_without_a_usable_verdict(wrong):
    """The control: a record in which the gate had let something through is counted."""
    made = runs.exported(record({}))
    kept = made["second_check"]["statements"][0]
    if wrong == "urteil":
        kept["answer"]["urteil"] = "teilweise"
    elif wrong == "quote":
        kept["quotes"][0]["outcome"] = "not_found"
    elif wrong == "no quote":
        kept["quotes"] = []
    else:
        kept.update(state="failed", answer=None, error="timeout")

    counted = runs.counted(made)

    assert counted["released on the judges' word without «belegt» and valid quotes"] == 1


def test_a_failed_call_is_counted_with_its_requests():
    made = runs.exported(record({COSTS: httpx.Response(500, json={})}))

    counted = runs.counted(made)

    assert (counted["of them without a verdict"], counted["requests sent"]) == (1, 4)
    assert counted["withheld by the second check"] == {"technical_error": 1}


def test_the_sheet_names_no_route_no_run_and_no_verdict_and_the_key_does():
    done = [runs.exported(record({COSTS: {"urteil": "teilweise"}}))]

    made = runs.rows(done)

    text = runs.sheet(made)
    assert len(made) == 4  # released or not
    for word in ("ca-test", "claude", "enforced", "judge_partly", "uncited", "brief"):
        assert word not in text
    by_text = {row["text"]: row["members"][0] for row in made}
    assert by_text[COSTS] | {"run": 0, "route": 0} == {
        "run": 0, "route": 0, "index": 2, "released by today's gate": True,
        "second judge asked": True, "second judge": "teilweise", "released": False,
        "cause": "judge_partly",
    }  # fmt: skip
    assert by_text[UNCITED]["second judge asked"] is False
    places = {row["text"]: row["places"] for row in made}
    assert "Änderungsdokument" in places[RUN2_CLAIM_1][0]
    assert places[UNCITED] == ()


def test_the_control_question_is_in_no_sheet():
    assert runs.rows([runs.exported(record({}, positions="4700.00"))]) == []


# --- the committed live runs ----------------------------------------------------------------------


def test_the_committed_counts_and_sheet_are_those_of_the_committed_runs():
    done = runs.runs()

    assert json.loads(runs.COUNTS.read_text(encoding="utf-8")) == runs.counts(done)
    assert runs.SHEET.read_text(encoding="utf-8") == runs.sheet(runs.rows(done))


def test_the_live_runs_asked_the_measured_question_and_released_nothing_without_a_usable_verdict():
    """LIVE records of 17 December 2026, read offline: each route in «enforced» with real answers."""
    chosen = sc.variant()
    system = runs.jv.sha256(runs.jv.system_text(chosen.form))
    schema = runs.jv.sha256(runs.jv.schema(chosen.form))
    routes = {"claude": 0, "local": 0}
    for run in runs.runs():
        second, counted = run["second_check"], runs.counted(run)
        assert (second["mode"], second["variant"]) == ("enforced", chosen.name)
        assert (second["system_sha256"], second["schema_sha256"]) == (system, schema)
        assert counted["released on the judges' word without «belegt» and valid quotes"] == 0
        assert counted["shown, but withheld in the record"] == 0
        routes[run["route"]] += sum(s["state"] == "answered" for s in second["statements"])
    assert routes == {"claude": 23, "local": 11}
