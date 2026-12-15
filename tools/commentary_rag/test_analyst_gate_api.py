"""The release gate through the real API (issue #182, acceptance check 10): no wording of a
statement that was not released is in any response, whatever the model wrote, and the run record on
disk keeps it.

Same in-process setup as test_analyst_api (fixture repository, scripted Ollama, no network). The
answer is written here: one claim the code confirms, one every judge supports, one the code
contradicts, one the judges leave open, one with a number no cited passage holds, and two
missing-evidence entries. The generated amendment prints 4700.00 on its page 4.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
from test_analyst_api import CitingOllama, _local
from test_analyst_api import api  # noqa: F401 - the shared API fixture
from test_answer_gate import Judge
from test_change_brief import JAN, JUL, D1_QUESTION, recorded_run
from test_change_brief import env  # noqa: F401 - the shared repository fixture

CONTRADICTED = "Wundersam klettert 4700.00 angeblich von 16.6 TP auf 21.6 TP empor."
CORE = "Zum 1. Juli 2026 wird der Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP reduziert."
OPEN = "Zauberhafte Einsparungen beflügeln angeblich die ganze Laborlandschaft der Schweiz."
MISCOUNTED = "Insgesamt 98765 fiktive Laboratorien feiern diese Anpassung ausgelassen."
SUPPORTED = "Unterm Strich soll der Ausgleich beider Beträge die Kasse gleich dastehen lassen."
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
            "claims": [{"text": text, "citations": [first]} for text in CLAIMS],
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


def _ask(api, monkeypatch, judges) -> tuple[dict, str]:  # noqa: F811
    _local(monkeypatch, WordyOllama())
    if judges is not None:
        monkeypatch.setattr(
            analyst_api.claim_verifier, "configured", lambda environ: (judges, None)
        )
    response = api.post("/api/v1/agent-runs", json=BODY)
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
        ("Aussage 1", "contradicts_brief"),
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
