"""The release gate through the real API (issue #182, acceptance check 10): no wording of a
statement that was not released is in any response, whatever the model wrote, and the run record on
disk keeps it. The same holds for what the second check (#184) withholds and for its judge's words.

Same in-process setup as test_analyst_api (fixture repository, scripted Ollama, no network). The
answer is written here: one claim the code confirms, one every judge supports, one the code
contradicts, one the judges leave open, one with a number no cited passage holds, and two
missing-evidence entries. The generated amendment prints 4700.00 on its page 4. The first passage is
from the section on 1368.00, which the statements left to the judges therefore name (#192).
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import answer_gate
import decision_export
import second_check
from test_analyst_api import CitingOllama, ThinkingClaude, _claude, _local
from test_analyst_api import api  # noqa: F401 - the shared API fixture
from test_answer_gate import Judge
from test_change_brief import JAN, JUL, D1_QUESTION, recorded_run
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_second_check import SAID, Provider

CONTRADICTED = "Wundersam klettert 4700.00 angeblich von 16.6 TP auf 21.6 TP empor."
CORE = "Zum 1. Juli 2026 wird der Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP reduziert."
OPEN = "Zauberhafte Einsparungen bei 1368.00 beflügeln angeblich die ganze Laborlandschaft."
MISCOUNTED = "Insgesamt 98765 fiktive Laboratorien feiern diese Anpassung ausgelassen."
SUPPORTED = "Unterm Strich soll der Ausgleich bei 1368.00 die Kasse gleich dastehen lassen."
GAPS = [
    "Ein märchenhafter Anhang mit sämtlichen Berechnungen liegt leider nirgends bei.",
    "Unbekannt bleibt, welche Kobolde den Tarif ursprünglich ausgehandelt haben.",
]
CLAIMS = [CONTRADICTED, CORE, OPEN, MISCOUNTED, SUPPORTED]
REFUSED = [CONTRADICTED, OPEN, MISCOUNTED, *GAPS]
BODY = {"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL}


class WordyOllama(CitingOllama):
    """Ollama, scripted: the answer above, every claim citing the first passage given."""

    def __call__(self, request: httpx.Request) -> httpx.Response:
        """A token count, or the answer."""
        body = json.loads(request.content)
        self.requests.append(body)
        if body["options"]["num_predict"] == 1:  # the count
            return httpx.Response(200, json={"prompt_eval_count": 900, "eval_count": 1})
        first = re.search(r'<passage id="([^"]+)"', body["messages"][1]["content"]).group(1)
        answer = {
            "status": "answered",
            "claims": [{"text": text.format(first=first), "citations": [first]} for text in CLAIMS],
            "missing_evidence": GAPS,
        }
        return httpx.Response(
            200,
            json={
                "message": {"role": "assistant", "content": json.dumps(answer)},
                "prompt_eval_count": 900,
                "eval_count": 300,
                "done_reason": "stop",
            },
        )


def _ask(api, monkeypatch, judges, second=None, body=BODY) -> tuple[dict, str]:  # noqa: F811
    """One run; ``second`` is the provider behind the second check in its committed mode (None: the
    server's environment turned it to «baseline»)."""
    _local(monkeypatch, WordyOllama())
    if second is None:
        monkeypatch.setenv(second_check.SWITCH, "baseline")
    else:
        monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-key")
        monkeypatch.setattr(second_check.cv, "shared_client", lambda: second.client)
    if judges is not None:
        monkeypatch.setattr(
            analyst_api.claim_verifier, "configured", lambda environ: (judges, None)
        )
    response = api.post("/api/v1/agent-runs", json=body)
    assert response.status_code == 200, response.text
    run = response.json()
    assert run["outcome"] == "answer", run["detail"]
    return run, json.dumps(run, ensure_ascii=False)


def _windows(text: str, size: int = 20):
    return (text[i : i + size] for i in range(len(text) - size + 1))


def test_no_wording_of_a_refused_statement_is_anywhere_in_the_response(
    api, monkeypatch, tmp_path  # noqa: F811
):
    unsure = {"claims:2": ("says_nothing", 0.76)}
    run, text = _ask(api, monkeypatch, [Judge("luna", unsure), Judge("astra")])

    assert [(c["index"], c["name"], c["confirmed_by"]) for c in run["answer"]["claims"]] == [
        (1, "Aussage 2", "brief"),
        (4, "Aussage 5", "judges"),
    ]
    assert [a["page"] for a in run["answer"]["claims"][0]["anchors"]] == [4]
    assert [(n["name"], n["cause"]) for n in run["verification"]["not_released"]] == [
        ("Aussage 1", "brief_unconfirmed"),
        ("Aussage 3", "judges_disagree"),
        ("Aussage 4", "number_not_in_citation"),
    ]
    assert run["verification"]["summary"].startswith("2 von 5 Aussagen")
    assert run["verification"]["missing_evidence"]["count"] == 2
    for refused in REFUSED:
        assert [w for w in _windows(refused) if w in text] == []
    for word in ("luna", "astra", "0.76", "answered"):
        assert word not in text

    record = json.loads((tmp_path / "runs" / f"{run['run_id']}.json").read_text("utf-8"))
    assert [c["text"] for c in record["answer"]["claims"]] == CLAIMS
    assert (record["status"], record["answer"]["missing_evidence"]) == ("answered", GAPS)
    (row,) = [s for s in record["verification"]["source_check"]["statements"] if s["index"] == 2
              and s["where"] == "claims"]
    assert row["verdicts"]["luna"]["relation"] == "says_nothing"
    assert [s["released"] for s in record["gate"]["statements"]] == [
        False, True, False, False, True, False, False,
    ]  # fmt: skip
    assert record["shown"] == {"answer": run["answer"], "verification": run["verification"]}


CUT = "Am Labortag wird bei 1368.00 allerhand Glitzerndes verrechnet (<passage id="
NUMBERED = "Bei 1368.00 verweist das Regelwerk auf die Passage mit der ID {first}."


def _written_by_claude(texts):
    """The scripted Claude, whose answer holds ``texts`` in place of its own statement."""
    scripted = ThinkingClaude(exhausted=set())

    def handler(request: httpx.Request) -> httpx.Response:
        response = scripted(request)
        body = response.json()
        if body.get("stop_reason") != "end_turn":
            return response
        answer = json.loads(body["content"][1]["text"])
        (one,) = answer["claims"]
        first = one["citations"][0]
        answer["claims"] = [{"text": t.format(first=first), "citations": [first]} for t in texts]
        body["content"][1]["text"] = json.dumps(answer)
        return httpx.Response(200, json=body)

    return handler


def _scripted_run(api, monkeypatch, route, texts, body=BODY):  # noqa: F811
    if route == "local":
        monkeypatch.setattr(sys.modules[__name__], "CLAIMS", texts)
        run, text = _ask(api, monkeypatch, both(), body=body)
    else:
        monkeypatch.setenv(second_check.SWITCH, "baseline")
        monkeypatch.setattr(analyst_api.claim_verifier, "configured", lambda environ: (both(), None))
        _claude(monkeypatch, _written_by_claude(texts))
        run = api.post("/api/v1/agent-runs", json=body).json()
        text = json.dumps(run, ensure_ascii=False)
    return run, text


@pytest.mark.parametrize("route", ["local", "claude"])
def test_only_the_rise_survives_on_the_screening_route(api, monkeypatch, route):  # noqa: F811
    """The cited section prints 5 TP for the fall of the fee and a matching rise for screening."""
    rise = "Damit erhöht sich der Tarif um 5 TP."
    fall = "Damit verringert sich der Tarif um 5 TP."
    cut = "Der Kommentar sagt, dass die Vergütung ..."
    run, text = _scripted_run(api, monkeypatch, route, [rise, fall, cut], {**BODY, "positions": ["1368.00"]})

    assert [c["text"] for c in run["answer"]["claims"]] == [rise]
    assert [item["cause"] for item in run["verification"]["not_released"]] == ["unclear_subject", "broken_text"]
    assert fall not in text and cut not in text


@pytest.mark.parametrize("route", ["local", "claude"])
def test_a_broken_text_reaches_no_reader_on_either_route(api, monkeypatch, route):  # noqa: F811
    """Every judge confirms the three statements; the model broke one off inside a mark of the prompt
    and put a passage number into another (Erhan's judgements of 29 December 2026)."""
    run, text = _scripted_run(api, monkeypatch, route, [SUPPORTED, CUT, NUMBERED])

    assert [c["text"] for c in run["answer"]["claims"]] == [SUPPORTED]
    assert [(n["name"], n["cause"]) for n in run["verification"]["not_released"]] == [
        ("Aussage 2", "broken_text"),
        ("Aussage 3", "broken_text"),
    ]
    assert "<passage" not in text and "Glitzerndes" not in text and "Regelwerk" not in text


def test_the_reason_a_reader_sees_is_the_one_the_record_and_the_export_keep(
    api, monkeypatch, tmp_path  # noqa: F811
):
    """#207 (product against measurement): one reason per statement that is not taken over, alike
    in the response the console renders, in the gate rows of the run record and in the row the
    measurement exports from that record."""
    unsure = {"claims:2": ("says_nothing", 0.76)}
    run, _ = _ask(api, monkeypatch, [Judge("luna", unsure), Judge("astra")])
    record = json.loads((tmp_path / "runs" / f"{run['run_id']}.json").read_text("utf-8"))

    shown = {(n["where"], n["index"]): n["reason"] for n in run["verification"]["not_released"]}
    kept = {
        (r["where"], r["index"]): r["reason"]
        for r in record["gate"]["statements"]
        if not r["released"] and r["where"] == "claims"
    }
    exported = {
        (r["where"], r["index"]): r["reason"]
        for r in decision_export.rows(SimpleNamespace(protocol=record), BODY["positions"])
        if not r["released"] and r["where"] == "claims"
    }
    assert shown == kept == exported
    assert sorted(shown) == [("claims", 0), ("claims", 2), ("claims", 3)]
    hints = [r["reason"] for r in record["gate"]["statements"] if r["where"] == "missing_evidence"]
    assert hints == [answer_gate.REASONS["missing_evidence"]] * 2
    assert run["verification"]["missing_evidence"]["note"] == (
        "2 Hinweise des Modells auf fehlende Belege wurden nicht übernommen"
    )


@pytest.mark.parametrize(
    ("switch", "said"),
    [(None, "kein Schlüssel für die Prüfmodelle"), ("off", "ausgeschaltet")],
)
def test_without_the_source_check_only_the_code_confirmed_claim_is_released(
    api, monkeypatch, switch, said  # noqa: F811
):
    if switch:
        monkeypatch.setenv("TARIFHUB_ANALYST_VERIFIER", switch)
    run, text = _ask(api, monkeypatch, None)

    (shown,) = run["answer"]["claims"]
    assert (shown["text"], shown["confirmed_by"], shown["judged"]) == (CORE, "brief", False)
    assert said in run["verification"]["notice"]
    assert "4 von 5 Aussagen sind nicht übernommen" in run["verification"]["notice"]
    for refused in [*REFUSED, SUPPORTED]:
        assert [w for w in _windows(refused) if w in text] == []


def _record(tmp_path, run: dict) -> dict:
    return json.loads((tmp_path / "runs" / f"{run['run_id']}.json").read_text("utf-8"))


def both() -> list[Judge]:
    """Today's two judges, supporting every statement."""
    return [Judge("luna"), Judge("astra")]


def test_what_the_second_check_withholds_has_no_wording_in_the_response(
    api, monkeypatch, tmp_path  # noqa: F811
):
    second = Provider({SUPPORTED: {**SAID, "urteil": "teilweise"}, OPEN: SAID})

    run, text = _ask(api, monkeypatch, both(), second)

    assert [(c["name"], c["confirmed_by"]) for c in run["answer"]["claims"]] == [
        ("Aussage 2", "brief"),
        ("Aussage 3", "judges"),
    ]
    refused = {n["name"]: n["cause"] for n in run["verification"]["not_released"]}
    assert refused["Aussage 5"] == "judge_partly"
    for withheld in (SUPPORTED, CONTRADICTED, MISCOUNTED, *GAPS):
        assert [w for w in _windows(withheld) if w in text] == []
    for word in ("WORTLAUT", "ZITAT-DES", "V1b", "gpt-6.3"):
        assert word not in text
    assert run["verification"]["second_check"]["mode"] == "enforced"
    assert run["verification"]["second_check"]["asked"] == 2

    record = _record(tmp_path, run)
    assert record["second_check"]["mode"] == "enforced"
    kept = {s["index"]: s for s in record["second_check"]["statements"] if s["where"] == "claims"}
    assert kept[4]["answer"]["begruendung"] == SAID["begruendung"]
    assert [c["text"] for c in record["answer"]["claims"]] == CLAIMS
    told = {c["told"]["aussage"]: c["told"]["passagen"] for c in second.sent}
    assert set(told) == {OPEN, SUPPORTED}


def test_without_a_key_for_the_second_judge_the_judges_path_shows_nothing(
    api, monkeypatch  # noqa: F811
):
    _local(monkeypatch, WordyOllama())
    monkeypatch.setattr(
        analyst_api.claim_verifier, "configured", lambda environ: (both(), None)
    )

    run = api.post("/api/v1/agent-runs", json=BODY).json()

    assert [c["confirmed_by"] for c in run["answer"]["claims"]] == ["brief"]
    assert run["verification"]["notice"].startswith(
        "Die zweite Prüfung lieferte kein verwertbares Ergebnis (kein Schlüssel für das Prüfmodell)."
    )
    assert run["verification"]["second_check"]["mode"] == "enforced"


@pytest.mark.parametrize("route", ["second_check", "mode", "verifier", second_check.SWITCH])
def test_a_request_cannot_set_the_mode(api, monkeypatch, route):  # noqa: F811
    """A field the API does not know is ignored, as before; the server's mode stays in force."""
    second = Provider({SUPPORTED: {"urteil": "unbelegt"}})

    run, _ = _ask(api, monkeypatch, both(), second, {**BODY, route: "baseline"})

    assert run["verification"]["second_check"]["mode"] == "enforced"
    assert "Aussage 5" in {n["name"] for n in run["verification"]["not_released"]}


def test_an_unknown_mode_refuses_the_run_before_any_model_call(api, monkeypatch):  # noqa: F811
    ollama = WordyOllama()
    _local(monkeypatch, ollama)
    monkeypatch.setenv(second_check.SWITCH, "off")
    built = []  # a fresh brief embeds the question with the local e5 model
    monkeypatch.setattr(
        analyst_api.change_brief, "build", lambda *a, **k: built.append(a) or pytest.fail("built")
    )

    response = api.post("/api/v1/agent-runs", json=BODY)

    assert response.status_code == 503
    assert "unknown mode off" in response.json()["detail"]
    assert (ollama.requests, built) == ([], [])


def test_in_shadow_the_response_is_baseline_s_and_the_record_holds_the_rest(
    api, monkeypatch, tmp_path  # noqa: F811
):
    before, _ = _ask(api, monkeypatch, both())
    second = Provider({SUPPORTED: {"urteil": "unbelegt"}})
    monkeypatch.setattr(second_check.cv, "shared_client", lambda: second.client)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test-not-a-key")
    monkeypatch.setenv(second_check.SWITCH, "shadow")

    run = api.post("/api/v1/agent-runs", json=BODY).json()

    record = _record(tmp_path, run)["second_check"]
    assert record["cost_usd"] > 0
    assert run["verification"]["second_check"] == {  # the page counts what it cost
        **before["verification"]["second_check"], "mode": "shadow", "status": "ran",
        "latency_s": record["latency_s"], "cost_usd": record["cost_usd"],
    }  # fmt: skip
    for shown in (before, run):
        shown["verification"].pop("second_check")
        shown["verification"]["source_check"].pop("latency_s")
    assert (run["answer"], run["verification"]) == (before["answer"], before["verification"])
    assert (record["mode"], record["asked"], record["withheld"]) == ("shadow", 2, 1)


def test_the_passages_carry_the_table_header_the_model_saw(api, monkeypatch):  # noqa: F811
    run, _ = _ask(api, monkeypatch, [Judge("luna"), Judge("astra")])

    assert all("context" in p for p in run["passages"])


def test_a_brief_serves_no_wording_of_an_earlier_answer_nothing_checked(api, env):  # noqa: F811
    recorded_run(env, D1_QUESTION)

    response = api.get(
        "/api/v1/brief", params={"position": ["4700.00", "1368.00"], "from": JAN, "to": JUL}
    )

    (recorded,) = response.json()["brief"]["recorded_answers"]
    assert (recorded["claims"], recorded["missing_evidence"]) == (None, None)
    assert recorded["claims_count"] is not None
