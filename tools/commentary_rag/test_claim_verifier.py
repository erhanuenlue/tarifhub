"""Offline tests for claim_verifier: the source check of an answer's statements by typed judges.

The statements are verbatim from the run records the local model comparison of 13 and 14 December
2026 published (PR #174, results.json, statement IDs in the comments) and from the 12 December
run of the standalone installation (``test_answer_check``); the passages and positions are the hand-read fixtures of
``test_product_evidence``. No judge is called: each test gives the verifier a stand-in judge whose
answers are written here, or a transport answered by ``httpx.MockTransport``.
"""

from __future__ import annotations

import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_verifier as cv
import generation
import httpx
import pytest
import product_evidence as pe
from test_product_evidence import (
    AUFTRAGSTAXE,
    EXCERPTS,
    MICROARRAY_CONTENT,
    RECORDS,
    S24_1,
    S25_5,
    S25_7,
    S41_1,
    SCREENING,
)

CALIBRATED = (
    Path(__file__).resolve().parents[2]
    / "docs/evidence/2026-12-14-claim-verifier-calibration/results.json"
)
CONTROL = [AUFTRAGSTAXE, SCREENING, MICROARRAY_CONTENT]
SUPPLIED = [S24_1, S25_5, S25_7, S41_1]


def _missing(*entries: str) -> dict:
    return {"status": "partial", "claims": [], "missing_evidence": list(entries)}


def test_without_a_judge_the_source_check_is_off_and_the_code_check_stands_as_it_was():
    answer = _missing("Es fehlt eine Begründung für die Änderung der Limitation von 6107.35.")
    code = pe.verify(answer, CONTROL, RECORDS, SUPPLIED, EXCERPTS, earlier="2026-01-01")

    checked = cv.check(
        answer, code, records=RECORDS, supplied=SUPPLIED, positions=CONTROL, judges=[]
    )

    assert {key: checked[key] for key in code} == code
    assert checked["unconfirmed"] == []
    assert checked["source_check"]["status"] == "off"
    assert checked["source_check"]["judges"] == []


def test_no_key_in_the_environment_configures_no_judge():
    judges, reason = cv.configured({})

    assert judges == []
    assert reason == "no judge key set"


def test_the_switch_off_configures_no_judge_even_with_keys():
    judges, reason = cv.configured(
        {"OPENAI_API_KEY": "k", "TYPESAFE_API_KEY": "k", "TARIFHUB_ANALYST_VERIFIER": "off"}
    )

    assert judges == []
    assert reason == "TARIFHUB_ANALYST_VERIFIER=off"


# The six statements of PR #174 that deny the documented link of 4700.00 and 1368.00 (Qwen3-4B,
# all under missing_evidence, all false: passage 2026-07-01/p6/s2.5/5 states the link) and the
# sentence of the standalone installation of 12 December 2026 (run ca-20261212T183801Z-8c0177df, missing evidence 0).
DENIALS = {
    "cd9863": "Verknüpfung zwischen der Reduktion der Auftragstaxe und der Erhöhung des Tarifs für "
    "Position 1368.00 in Bezug auf die Gesamtkosten des Neugeborenen-Screenings",
    "8f4562": "Die Änderung der Position 4700.00 von 21.6 auf 16.6 wird in den Passagen nicht "
    "explizit dokumentiert, obwohl sie im Brief verifiziert ist. Es fehlt eine direkte Passage, die "
    "die Änderung der Position 4700.00 und den dokumentierten Zusammenhang mit der Position 1368.00 "
    "belegt.",
    "3d5fc7": "Es fehlt eine Passage, die den dokumentierten Zusammenhang zwischen der Reduktion der "
    "Auftragstaxe und der Erhöhung des Tarifs für Position 1368.00 aus der Perspektive des "
    "Laboratoriums oder der Kostenstruktur explizit darstellt.",
    "29f419": "Es fehlt eine direkte Aussage darüber, wie die Änderung der Position 1368.00 im "
    "Zusammenhang mit der Auftragstaxe genau abgestimmt wurde, insbesondere bezüglich des "
    "dokumentierten Zusammenhangs zwischen den beiden Positionen.",
    "b82bdf": "Es fehlt eine direkte Begründung für den dokumentierten Zusammenhang zwischen den "
    "Änderungen der Positionen 4700.00 und 1368.00, wie sie in der Passage mit der ID "
    "2026-07-01/p6/s2.5/5 erwähnt wird, obwohl die Begründung auf eine Reduktion der Auftragstaxe "
    "basiert, die nicht ausreicht, um die Kosten zu decken.",
    "3166af": "Es fehlt eine Erklärung, warum die Position 1368.00 trotz der Reduktion der "
    "Auftragstaxe erhöht wird, obwohl die Begründung in der Passage nur als plausibel beschrieben "
    "wird und nicht als vollständig nachvollziehbar oder quantifizierbar dargestellt wird.",
    "8c0177": "Der dokumentierte Zusammenhang zwischen den Änderungen bei Positionen 4700.00 und "
    "1368.00 wird nur indirekt durch die Begründung in der Passage 2026-07-01/p6/s2.5/5 erklärt, "
    "aber keine explizite Verknüpfung zwischen den beiden Positionen wird direkt dargelegt.",
}


def _spread(relation: str, probability: float) -> dict[str, float]:
    rest = round((1 - probability) / 2, 6)
    return {r: probability if r == relation else rest for r in cv.RELATIONS}


class Oracle:
    """A stand-in judge: for each statement and group of passages, the relation ``decide`` gives,
    with ``probability``; it keeps every item it was asked about."""

    def __init__(self, name: str, decide, *, probability: float = 0.92) -> None:
        self.name, self.model = name, f"stub/{name}"
        self.threshold, self.timeout_s = 0.7, 5.0
        self.decide, self.probability = decide, probability
        self.seen: list = []

    def judge(self, items, texts):
        """Every item's readings, one per group of passages."""
        self.seen.extend(items)
        readings = {
            item.key: [
                cv.Reading(group, _spread(self.decide(item, group), self.probability), None)
                for group in item.groups
            ]
            for item in items
        }
        return cv.JudgeRun(self.name, self.model, readings, latency_s=0.01, cost_usd=0.0, calls=1)


def _states_the_link(item, group) -> str:
    """A good judge on a denial: section 2.5 sentence 5 states what the entry calls missing."""
    return "contradicts" if group == (S25_5,) else "supports"


def test_the_six_native_denials_and_the_standalone_sentence_pass_the_code_check_of_one_position():
    answer = _missing(*DENIALS.values())

    code = pe.verify(answer, [AUFTRAGSTAXE], RECORDS, SUPPLIED, EXCERPTS, earlier="2026-01-01")

    assert (code["status"], code["withheld"]) == ("consistent", [])


def test_a_good_judge_withholds_every_denial_the_passage_states_with_the_passage_and_probability():
    answer = _missing(*DENIALS.values())
    code = pe.verify(answer, [AUFTRAGSTAXE], RECORDS, SUPPLIED, EXCERPTS, earlier="2026-01-01")

    checked = cv.check(
        answer,
        code,
        records=RECORDS,
        supplied=SUPPLIED,
        positions=[AUFTRAGSTAXE],
        judges=[Oracle("luna", _states_the_link)],
    )

    assert checked["status"] == "contradicted"
    assert [
        (w["where"], w["index"], w["kind"], w["passage_id"], w["probability"])
        for w in checked["withheld"]
    ] == [("missing_evidence", n, "gap_stated_by_source", S25_5, 0.92) for n in range(7)]
    assert all(S25_5 in w["reason"] and "luna" in w["reason"] for w in checked["withheld"])
    assert checked["unconfirmed"] == []
    assert checked["source_check"]["status"] == "ran"


def test_a_statement_the_code_check_withheld_is_not_put_to_the_judges():
    # with two positions the code check withholds the standalone sentence itself (relationship)
    answer = _missing(*DENIALS.values())
    positions = [AUFTRAGSTAXE, SCREENING]
    code = pe.verify(answer, positions, RECORDS, SUPPLIED, EXCERPTS, earlier="2026-01-01")
    judge = Oracle("jev", _states_the_link)

    checked = cv.check(
        answer, code, records=RECORDS, supplied=SUPPLIED, positions=positions, judges=[judge]
    )

    kinds = {w["index"]: w["kind"] for w in checked["withheld"]}
    assert kinds == {**{n: "gap_stated_by_source" for n in range(6)}, 6: "relationship"}
    assert [item.index for item in judge.seen] == [0, 1, 2, 3, 4, 5]


# The greedy control answer of Qwen3.5-9B, think off (PR #174, run ca-20261213T214053Z-fd2ff86e,
# word for word the same in the two stage 3 repeats): six claims, all true. Three of the passages
# it cites are not among the fixtures; they get a placeholder text here (no passage text in Git).
S25_3, S24_2, S24_3 = "2026-07-01/p6/s2.5/3", "2026-07-01/p4/s2.4/2", "2026-07-01/p4/s2.4/3"
PLACEHOLDERS = {
    pid: {**RECORDS[S24_1], "passage_id": pid, "text": f"({pid})"} for pid in (S25_3, S24_2, S24_3)
}
CONTROL_RECORDS = {**RECORDS, **PLACEHOLDERS}
CONTROL_SUPPLIED = [S25_3, S41_1, S25_5, S25_7, S24_3, S24_2]
CONTROL_ANSWER = {
    "status": "answered",
    "claims": [
        {  # 2e5fa4
            "text": "Position 4700.00 (Auftragstaxe): Die Taxpunkte wurden von 21.6 auf 16.6 "
            "reduziert.",
            "citations": [S25_5, S24_3],
        },
        {  # 9cfa9e
            "text": "Position 1368.00 (Neugeborenen-Screening): Die Taxpunkte wurden von 59.4 auf "
            "64.4 erhöht.",
            "citations": [S25_5, S25_3],
        },
        {  # fbb611
            "text": "Position 6107.35 (Chromosomale Microarray-Analyse): Die Taxpunkte blieben "
            "unverändert; im Text der Spalte Limitationen wurde die Referenz auf das MedBG von SR "
            "11.11 auf SR 811.11 korrigiert.",
            "citations": [S41_1],
        },
        {  # 27b0c4
            "text": "Zusammenhang für Position 4700.00 und 1368.00: Das EDI entschied aufgrund der "
            "Empfehlung des Runden Tisches zur Kostendämpfung, die Auftragstaxe um 5 TP (CHF 5.-) "
            "zu kürzen. Um die Gesamtkompensation für das Neugeborenen-Screening beizubehalten, "
            "wurde der Tarif von Position 1368.00 entsprechend erhöht.",
            "citations": [S25_5, S24_2],
        },
        {  # 62233a
            "text": "Gültigkeit: Alle Änderungen treten per 1. Juli 2026 in Kraft.",
            "citations": [S41_1, S25_5],
        },
        {  # 01f859
            "text": "Offener Prüfpunkt: Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation "
            "und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden.",
            "citations": [S25_7],
        },
    ],
    "missing_evidence": [],
}


def _supports(item, group) -> str:
    return "supports"


def _control(*judges, policy: str = "strict") -> tuple[dict, dict]:
    code = pe.verify(
        CONTROL_ANSWER, CONTROL, CONTROL_RECORDS, CONTROL_SUPPLIED, EXCERPTS, earlier="2026-01-01"
    )
    checked = cv.check(
        CONTROL_ANSWER,
        code,
        records=CONTROL_RECORDS,
        supplied=CONTROL_SUPPLIED,
        positions=CONTROL,
        judges=list(judges),
        policy=policy,
    )
    return code, checked


def test_the_control_s_six_true_claims_stay_confirmed_when_both_judges_support_them():
    code, checked = _control(Oracle("luna", _supports), Oracle("jev", _supports))

    assert code["withheld"] == []
    assert checked["withheld"] == [] and checked["unconfirmed"] == []
    assert checked["status"] == code["status"]
    rows = checked["source_check"]["statements"]
    assert [(r["index"], r["outcome"]) for r in rows] == [(n, "confirmed") for n in range(6)]
    assert rows[0]["verdicts"]["jev"]["passages"] == [S25_5, S24_3]  # the citations, together


def test_a_claim_one_judge_supports_and_another_finds_nothing_is_not_confirmed_under_strict():
    def nothing(item, group):
        return "says_nothing" if item.index == 4 else "supports"

    _, strict = _control(Oracle("luna", _supports), Oracle("jev", nothing))
    _, lenient = _control(Oracle("luna", _supports), Oracle("jev", nothing), policy="lenient")

    assert [(u["index"], u["cause"]) for u in strict["unconfirmed"]] == [(4, "judges_disagree")]
    assert strict["unconfirmed"][0]["reason"] == (
        "Nicht durch die Quelle bestätigt: luna bestätigt (0.92); jev nicht belegt (Bestätigung "
        "0.04)."
    )
    assert strict["withheld"] == [] and lenient["unconfirmed"] == [] == lenient["withheld"]


class Raising(Oracle):
    def judge(self, items, texts):
        """No readings: the call fails."""
        raise RuntimeError("the provider answered 500")


class Late(Oracle):
    """A judge that answers only after the test releases it, far beyond its timeout."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.timeout_s = 0.1
        self.release = threading.Event()

    def judge(self, items, texts):
        """The readings, once released."""
        self.release.wait(5)
        return super().judge(items, texts)


class Silent(Oracle):
    def judge(self, items, texts):
        """A run that holds no reading at all."""
        return cv.JudgeRun(self.name, self.model, {}, latency_s=0.01, calls=1)


def test_a_failed_late_or_empty_judge_never_confirms_a_statement():
    late = Late("jev", _supports)
    try:
        for failing, cause in (
            (Raising("jev", _supports), "call_failed"),
            (late, "timeout"),
            (Silent("jev", _supports), "no_answer"),
        ):
            _, checked = _control(Oracle("luna", _supports), failing)

            assert checked["withheld"] == []
            assert [u["cause"] for u in checked["unconfirmed"]] == ["call_failed"] * 6
            verdicts = [r["verdicts"]["jev"] for r in checked["source_check"]["statements"]]
            assert {(v["relation"], v["reason"]) for v in verdicts} == {(None, cause)}
    finally:
        late.release.set()


def test_the_wait_for_a_late_judge_ends_at_its_timeout():
    late = Late("jev", _supports)
    try:
        _, checked = _control(late)
    finally:
        late.release.set()

    assert checked["source_check"]["latency_s"] < 1.0
    assert checked["source_check"]["status"] == "failed"


# --- the transports: the documented request and response of each vendor, no network -----------

CONFIG = cv.load()
ENTRY = {j["name"]: j for j in CONFIG["judges"]}
TWO = [  # one claim citing two passages, one missing-evidence entry over two supplied passages
    cv.Item("claims", 0, "4700.00 sinkt, damit 1368.00 steigt.", ((S25_5, S24_1),)),
    cv.Item("missing_evidence", 0, "Es fehlt der Zusammenhang.", ((S25_5,), (S24_1,))),
]
TEXTS = {pid: RECORDS[pid]["text"] for pid in (S25_5, S24_1)}


def _client(handler, seen: list) -> httpx.Client:
    def recorded(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(json.loads(request.content))

    return httpx.Client(transport=httpx.MockTransport(recorded))


def test_luna_asks_the_decisions_api_one_request_per_group_of_passages():
    def answer(body):
        named = {q["name"]: q for q in body["questions"]}
        answers = []
        for name, q in named.items():
            if q["type"] == "choice":
                spread = {"supports": 0.81, "contradicts": 0.04, "says_nothing": 0.15}
                answers.append(
                    {
                        "type": "choice",
                        "name": name,
                        "choice": "supports",
                        "probabilities": [
                            {"value": v, "probability": p} for v, p in spread.items()
                        ],
                    }
                )
            else:
                stated = 0.9 if "von 59.4 TP auf 64.4 TP" in body["input"] else 0.1
                answers.append({"type": "predicate", "name": name, "probability": stated})
        return httpx.Response(
            200,
            json={
                "model": "gpt-6-luna",
                "answers": answers,
                "usage": {"input_tokens": 1000, "output_tokens": 0},
            },
        )

    seen: list = []
    judge = cv.build(ENTRY["luna"], "test-key", _client(answer, seen))
    run = judge.judge(TWO, TEXTS)

    assert {str(r.url) for r in seen} == {"https://api.openai.com/v1/decisions"}
    assert {r.headers["authorization"] for r in seen} == {"Bearer test-key"}
    bodies = [json.loads(r.content) for r in seen]
    assert len(bodies) == 3  # the claim's two passages together, and each passage alone
    assert {b["model"] for b in bodies} == {"gpt-6-luna"}
    claim = next(b for b in bodies if b["questions"][0]["type"] == "choice")
    assert TWO[0].text in claim["questions"][0]["instructions"]
    assert [c["value"] for c in claim["questions"][0]["choices"]] == list(cv.RELATIONS)
    (reading,) = run.readings["claims:0"]
    assert (reading.passages, reading.spread["supports"]) == ((S25_5, S24_1), 0.81)
    gap = {r.passages: r.spread for r in run.readings["missing_evidence:0"]}
    assert gap[(S25_5,)] == {"supports": pytest.approx(0.1), "contradicts": 0.9, "says_nothing": 0}
    assert gap[(S24_1,)]["contradicts"] == 0.1
    assert (run.calls, run.failed, run.cost_usd) == (3, 0, 0.0003)  # 3 x 1000 tokens at USD 0.10/M


def test_jev_asks_the_system_one_api_with_nouls_and_choices_keyed_by_name():
    def answer(body):
        answers = {}
        for name, q in body["questions"].items():
            if q["type"] == "choice":
                answers[name] = {
                    "type": "choice",
                    "choice": "contradicts",
                    "confidence": 0.8,
                    "probabilities": {"supports": 0.05, "contradicts": 0.9, "says_nothing": 0.05},
                }
            else:
                answers[name] = {"type": "noul", "noul": 0.2}
        return httpx.Response(
            200,
            json={
                "model": "jev-1.14.0",
                "answers": answers,
                "usage": {"input_tokens": 500, "output_tokens": 9},
            },
        )

    seen: list = []
    run = cv.build(ENTRY["jev"], "test-key", _client(answer, seen)).judge(TWO, TEXTS)

    bodies = [json.loads(r.content) for r in seen]
    assert {str(r.url) for r in seen} == {"https://api.typesafe.ai/v1/systemone"}
    assert {b["model"] for b in bodies} == {"jev-1.14.0"}
    assert {tuple(b["state"]["passages"]) for b in bodies} == {(S25_5, S24_1), (S25_5,), (S24_1,)}
    noul = next(q for b in bodies for q in b["questions"].values() if q["type"] == "noul")
    assert set(noul["criteria"]) == {"true", "false"}
    assert run.readings["claims:0"][0].spread["contradicts"] == 0.9
    assert {r.spread["contradicts"] for r in run.readings["missing_evidence:0"]} == {0.2}


def test_astra_answers_every_statement_in_one_strict_json_chat_completion():
    def answer(body):
        verdicts = [
            {"id": "claims:0", "relation": "supports", "passage_id": S25_5, "probability": 0.9},
            {
                "id": "missing_evidence:0",
                "relation": "contradicts",
                "passage_id": S25_5,
                "probability": 0.85,
            },
        ]
        return httpx.Response(
            200,
            json={
                "model": "gpt-6.3-astra",
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {
                            "role": "assistant",
                            "content": json.dumps({"verdicts": verdicts}),
                            "refusal": None,
                        },
                    }
                ],
                "usage": {"prompt_tokens": 2000, "completion_tokens": 500},
            },
        )

    seen: list = []
    run = cv.build(ENTRY["astra"], "test-key", _client(answer, seen)).judge(TWO, TEXTS)

    (request,) = seen
    body = json.loads(request.content)
    assert str(request.url) == "https://api.openai.com/v1/chat/completions"
    assert (body["model"], body["reasoning_effort"]) == ("gpt-6.3-astra", "low")
    assert body["response_format"]["type"] == "json_schema"
    assert body["response_format"]["json_schema"]["strict"] is True
    sent = json.loads(body["messages"][-1]["content"])
    assert sent["statements"][1]["judge_against"] == [S25_5, S24_1]
    assert set(sent["passages"]) == {S25_5, S24_1}
    (reading,) = run.readings["missing_evidence:0"]
    assert (reading.passages, reading.spread["contradicts"]) == ((S25_5,), 0.85)
    assert run.cost_usd == 0.036  # 2000 x USD 8/M + 500 x USD 40/M


@pytest.mark.parametrize(
    ("name", "response", "reason"),
    [
        ("luna", httpx.Response(500, json={"error": "x"}), "call_failed"),
        (
            "luna",
            httpx.Response(200, json={"model": "gpt-7", "answers": [], "usage": {}}),
            "model_mismatch",
        ),
        (
            "jev",
            httpx.Response(200, json={"model": "jev-1.14.0", "answers": {}, "usage": {}}),
            "no_answer",
        ),
        (
            "astra",
            httpx.Response(
                200,
                json={
                    "model": "gpt-6.3-astra",
                    "choices": [{"finish_reason": "length", "message": {"content": '{"verd'}}],
                    "usage": {},
                },
            ),
            "unreadable",
        ),
    ],
)
def test_a_failed_or_foreign_answer_is_a_reading_without_a_spread(name, response, reason):
    run = cv.build(ENTRY[name], "test-key", _client(lambda body: response, [])).judge(TWO, TEXTS)

    readings = [r for rs in run.readings.values() for r in rs]
    assert readings and {(r.spread, r.reason) for r in readings} == {(None, reason)}


def test_a_listed_judge_without_its_key_sends_nothing_and_confirms_nothing():
    judges, reason = cv.configured(
        {"TARIFHUB_ANALYST_VERIFIER": "luna,jev", "TYPESAFE_API_KEY": "k"}
    )

    assert ([j.name for j in judges], reason) == (["luna", "jev"], None)
    run = judges[0].judge(TWO, TEXTS)
    assert {r.reason for rs in run.readings.values() for r in rs} == {"no_key"}


def test_auto_takes_the_calibrated_default_judges_whose_key_is_set():
    judges, _ = cv.configured({"TYPESAFE_API_KEY": "k"}, {**CONFIG, "default": ["luna", "jev"]})

    assert [j.name for j in judges] == ["jev"]


def test_an_unknown_judge_name_is_refused():
    with pytest.raises(ValueError, match="unknown judge"):
        cv.configured({"TARIFHUB_ANALYST_VERIFIER": "luna,gpt"})


def test_every_result_names_its_own_wording_hash_apart_from_z4_s():
    _, checked = _control(Oracle("luna", _supports))

    assert checked["source_check"]["wording_sha256"] == cv.wording_sha256()
    assert len(cv.wording_sha256()) == 64


def test_astra_s_one_verdict_per_statement_decides_a_missing_evidence_entry():
    def answer(body):
        statements = json.loads(body["messages"][-1]["content"])["statements"]
        verdicts = [
            {"id": s["id"], "relation": "contradicts", "passage_id": S25_5, "probability": 0.88}
            for s in statements
        ]
        return httpx.Response(
            200,
            json={
                "model": "gpt-6.3-astra",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps({"verdicts": verdicts})},
                    }
                ],
                "usage": {"prompt_tokens": 10, "completion_tokens": 10},
            },
        )

    answer_ = _missing(DENIALS["cd9863"])
    code = pe.verify(answer_, [AUFTRAGSTAXE], RECORDS, SUPPLIED, EXCERPTS, earlier="2026-01-01")
    entry = {**ENTRY["astra"], "threshold": 0.7}  # this test's own, apart from the calibration
    judge = cv.build(entry, "test-key", _client(answer, []))

    checked = cv.check(answer_, code, records=RECORDS, supplied=SUPPLIED, judges=[judge])

    (held,) = checked["withheld"]
    assert (held["kind"], held["passage_id"], held["probability"]) == (
        "gap_stated_by_source",
        S25_5,
        0.88,
    )


# --- the review round of PR #177: one test per finding ------------------------------------------


def test_an_answer_the_code_check_withheld_whole_is_not_put_to_the_judges():
    answer = _missing(DENIALS["8c0177"])
    positions = [AUFTRAGSTAXE, SCREENING]
    code = pe.verify(answer, positions, RECORDS, SUPPLIED, EXCERPTS, earlier="2026-01-01")
    judge = Oracle("luna", _states_the_link)

    checked = cv.check(
        answer, code, records=RECORDS, supplied=SUPPLIED, positions=positions, judges=[judge]
    )

    assert [w["kind"] for w in checked["withheld"]] == ["relationship"]
    assert (checked["unconfirmed"], judge.seen) == ([], [])
    assert checked["source_check"] == {
        "status": "not_checked",
        "reason": "no statement left after the code checks",
        "judges": [],
    }


class Delayed(Oracle):
    """A judge that answers after ``delay`` seconds, with its own ``timeout_s``."""

    def __init__(self, name, decide, *, delay: float, timeout_s: float, cost_usd: float = 0.0, calls: int = 1) -> None:
        super().__init__(name, decide)
        self.delay, self.timeout_s = delay, timeout_s
        self.cost_usd, self.calls = cost_usd, calls

    def judge(self, items, texts):
        """The readings, after the delay."""
        time.sleep(self.delay)
        run = super().judge(items, texts)
        run.cost_usd, run.calls = self.cost_usd, self.calls
        return run


def test_a_judge_that_answered_after_its_own_timeout_is_late_whatever_the_order():
    # astra waits up to 1 s and answers at 0.75 s; luna may take 0.1 s (plus the grace) and
    # answers at 0.55 s, while the check still waits for astra
    astra = Delayed("astra", _supports, delay=0.75, timeout_s=1.0)
    luna = Delayed("luna", _supports, delay=0.55, timeout_s=0.1)

    _, checked = _control(astra, luna)

    verdicts = [r["verdicts"]["luna"] for r in checked["source_check"]["statements"]]
    assert {(v["relation"], v["reason"]) for v in verdicts} == {(None, "timeout")}
    assert [u["cause"] for u in checked["unconfirmed"]] == ["call_failed"] * 6


@pytest.mark.parametrize(("delay", "cost", "status"), [(0.75, 0.0301, "ran"), (2.0, 0.0001, "failed")], ids=["astra answers", "astra never does"])
def test_what_a_late_judge_cost_stays_in_the_record_and_its_reading_does_not(delay, cost, status):
    astra = Delayed("astra", _supports, delay=delay, timeout_s=1.0, cost_usd=0.03)
    luna = Delayed("luna", _supports, delay=0.55, timeout_s=0.1, cost_usd=0.0001, calls=3)

    source = _control(astra, luna)[1]["source_check"]

    late = source["judges"][1]
    assert (late["cost_usd"], late["calls"], late["failed"]) == (0.0001, 3, 3)
    assert (source["cost_usd"], source["status"]) == (cost, status)
    assert {r["verdicts"]["luna"]["reason"] for r in source["statements"]} == {"timeout"}


def test_a_contradiction_stands_when_another_passage_of_the_entry_has_no_reading():
    readings = [
        cv.Reading((S25_5,), _spread("contradicts", 0.95), None),
        cv.Reading((S24_1,), None, "refusal"),
    ]

    found = cv.verdict(TWO[1], readings, 0.9)

    assert (found.relation, found.probability, found.passages) == ("contradicts", 0.95, (S25_5,))


def test_a_claim_two_cited_passages_contradict_together_names_each_passage():
    answer = {
        "status": "answered",
        "claims": [{"text": TWO[0].text, "citations": [S25_5, S24_1]}],
        "missing_evidence": [],
    }
    code = {"status": "consistent", "withheld": [], "checks": []}
    judge = Oracle("jev", lambda item, group: "contradicts")

    checked = cv.check(answer, code, records=RECORDS, supplied=SUPPLIED, judges=[judge])

    [held] = checked["withheld"]
    assert (held["kind"], held["passage_id"], held["passage_ids"]) == (
        "source_contradicts",
        S25_5,
        [S25_5, S24_1],
    )
    assert f"Passagen {S25_5}, {S24_1} widersprechen der Aussage" in held["reason"]


def test_a_list_of_judges_none_of_which_has_its_key_leaves_the_check_off():
    assert cv.configured({cv.SWITCH: "luna"}) == ([], "no judge key set")
    assert cv.configured({cv.SWITCH: "luna,jev,astra"}) == ([], "no judge key set")


# --- the judges read what the answering model reads (#186) ----------------------------------------

TABLED = {
    "passage_id": "2026-07-01/p5/s2.4/1",
    "edition": "2026-07-01",
    "page": 5,
    "page_label": "5/9",
    "section": "2.4",
    "section_title": "Tarifanpassung «Analysenliste»",
    "document_title": "Änderungen per 1. Juli 2026",
    "text": "Vitamin D 1006.00 20",
    "context": "Bezeichnung Pos.-Nr. Kürzung um (in %)",
}


def _checked(name: str, seen: list) -> dict:
    """One claim citing TABLED, through ``check`` to the judge's transport (its answer is refused:
    what was sent is what is asked here)."""
    client = _client(lambda body: httpx.Response(500, json={"error": "x"}), seen)
    claim = {"text": "Vitamin D wird um 20 % gekürzt.", "citations": [TABLED["passage_id"]]}
    answer = {"status": "answered", "claims": [claim], "missing_evidence": []}
    code = {"status": "consistent", "withheld": [], "checks": []}
    return cv.check(
        answer,
        code,
        records={TABLED["passage_id"]: TABLED},
        supplied=[TABLED["passage_id"]],
        judges=[cv.build(ENTRY[name], "test-key", client)],
    )


@pytest.mark.parametrize("name", ["luna", "jev", "astra"])
def test_every_judge_gets_the_passage_in_the_answering_model_s_envelope(name):
    seen: list = []
    source = _checked(name, seen)["source_check"]

    body = json.loads(seen[0].content)
    if name == "luna":
        state = json.loads(body["input"])
    elif name == "jev":
        state = body["state"]
    else:
        state = json.loads(body["messages"][-1]["content"])
    sent = state["passages"][TABLED["passage_id"]]
    assert sent == generation._passage(TABLED)
    for part in (
        'ausgabe="2026-07-01"',
        'dokument="Änderungen per 1. Juli 2026"',
        'seite="5"',
        'abschnitt="2.4"',
        'abschnittstitel="Tarifanpassung «Analysenliste»"',
        "<tabellenkopf>Bezeichnung Pos.-Nr. Kürzung um (in %)</tabellenkopf>",
        "Vitamin D 1006.00 20",
    ):
        assert part in sent
    assert source["passage_format"] == cv.PASSAGE_FORMAT


def test_the_wording_is_the_calibrated_one_and_the_envelope_has_its_own_version():
    recorded = json.loads(CALIBRATED.read_text(encoding="utf-8"))
    assert [cv.wording_sha256()] == recorded["wording_sha256"]
    assert cv.PASSAGE_FORMAT not in json.dumps(cv.WORDING)
