"""The evidence answer through the Analyst API (POST /api/v1/evidence-answers and its search).

The API runs in-process against the temporary repository of test_change_brief, both fixture
editions imported by the real import (test_analyst_import_api's fixture, the section reader a
stand-in). Once the comparison is stored, its questions' vectors are recorded with the stand-in
e5 (evidence_queries, as the build step records the real ones), and then every model, provider,
gate and judge entry point the API imports, the e5 loader included, is replaced by one that fails
the test: both revisions of the answer, the search included, must be built without them.
Expected values are the fixture figures (1368.00 from 59.4 to 64.4 TP; 4700.00 from 21.6 to
16.6 TP) and the commentary sentence the fixture prints.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import sys
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import analyst_store
import answer_gate
import claim_verifier
import evidence_agent
import evidence_answer
import evidence_queries
import generation
import local_provider
import product_evidence
import product_index
import run_question
import second_check
import section_reader
from test_analyst_import_api import api, wait_for_job  # noqa: F401 - the shared fixtures
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture

SENTENCE = (
    "Der Tarif für die Position 1368.00 wird von 59.4 TP auf 64.4 TP erhöht, da die "
    "Auftragstaxe 4700.00 um 5 TP von 21.6 TP auf 16.6 TP reduziert wird."
)
FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP."


def _fail(name: str):
    def refuse(*args, **kwargs):
        raise AssertionError(f"the evidence answer reached {name}")

    return refuse


def recorded(path: Path, selections: list[list[str]]) -> Path:
    """The selections' question vectors, recorded with the repository's stand-in e5 against the
    index's current revision (what ``evidence_queries.py record`` does with the real model)."""
    e5 = run_question._e5()
    index = product_index.open_index(analyst_store.url_from_environment(), e5)
    try:
        revision = index.revisions()[-1]
    finally:
        index.close()
    body = evidence_queries.record(
        e5,
        index_schema=product_index.SCHEMA,
        index_revision=revision.revision,
        settings_sha256=revision.settings_sha256,
        asked=evidence_queries.questions(selections, date.fromisoformat(JUL)),
    )
    path.write_text(evidence_queries.dump(body), encoding="utf-8")
    return path


@pytest.fixture()
def stored(api, monkeypatch, tmp_path):  # noqa: F811 - the fixture imported above
    """The imported comparison's key, its questions' vectors recorded, then every model, gate and
    judge entry point refused (the e5 loader included)."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    queries = recorded(tmp_path / "queries.json", [["1368.00"], ["4700.00"], ["1368.00", "4700.00"]])
    monkeypatch.setattr(evidence_queries, "PATH", queries)
    monkeypatch.setattr(run_question, "_e5", _fail("run_question._e5"))
    empty = tmp_path / "approvals.json"
    empty.write_text(json.dumps({"schema": "approvals/1", "comparison_key": comparison["comparison_key"], "rows": []}))
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(empty))
    # The displayed text uses the real PDF marker detector. Keep the model reader and
    # every other section_reader entry point forbidden, including on this path.
    pdf_layout = {"markers", "_layout", "_pages_of_words", "_lines", "_joined", "_Layout", "Heading", "Marker"}
    for module in (answer_gate, claim_verifier, second_check, generation, product_evidence, evidence_agent, section_reader, local_provider):
        for name, value in vars(module).items():
            if module is section_reader and name in pdf_layout:
                continue
            if inspect.isfunction(value) and value.__module__ == module.__name__:
                monkeypatch.setattr(module, name, _fail(f"{module.__name__}.{name}"))
            elif inspect.isclass(value) and value.__module__ == module.__name__:
                monkeypatch.setattr(module, name, _fail(f"{module.__name__}.{name}"))
    for name in ("_configured", "_provider", "_reader", "_agent_run"):
        if hasattr(analyst_api, name):
            monkeypatch.setattr(analyst_api, name, _fail(f"analyst_api.{name}"))
    return comparison["comparison_key"]


def ask(api, key, positions):  # noqa: F811
    response = api.post("/api/v1/evidence-answers", json={"comparison": key, "positions": positions})
    assert response.status_code == 200, response.text
    return response.json()


def shape(block: dict) -> list[tuple]:
    return [
        (e["kind"], e.get("state") or e.get("role") or e.get("code"), e.get("from_value"), e.get("to_value"))
        for e in block["elements"]
    ]


def test_the_answer_is_built_by_code_with_no_model_gate_or_judge(stored, api):  # noqa: F811
    answer = ask(api, stored, ["4700.00", "1368.00"])
    assert (answer["schema"], answer["model"], answer["mode"], answer["revision"]) == ("evidence-answer/1", "ohne Modell", "LIVE", 1)
    assert answer["question"]["positions"] == ["1368.00", "4700.00"]  # a swapped order is the same question
    assert answer["search"] == {"way": evidence_answer.SEARCH_WAY, "state": "ausstehend", "index_schema": None, "index_revision": None, "runs": []}
    blocks = {b["position"]: shape(b) for b in answer["positions"]}
    assert blocks["1368.00"][0] == ("value", "geändert", "59.4", "64.4")
    assert blocks["4700.00"][0] == ("value", "geändert", "21.6", "16.6")
    assert [e["code"] for e in answer["pair"]["elements"]] == ["no_connection", "no_history"]
    second = api.post(f"/api/v1/evidence-answers/{answer['answer_id']}/search").json()  # e5 refused
    assert (second["revision"], second["search"]["state"], second["model"]) == (2, "ausgeführt", "ohne Modell")


@pytest.mark.parametrize("asked", [["1368.00"], ["4700.00", "1368.00"]])
def test_the_search_runs_once_per_question_and_changes_nothing_shown(stored, api, asked):  # noqa: F811
    first = ask(api, stored, asked)
    second = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    assert (second["answer_id"], second["revision"], second["search"]["state"]) == (first["answer_id"], 2, "ausgeführt")
    assert second["search"]["index_schema"] == product_index.SCHEMA
    (run,) = second["search"]["runs"]  # a pair asks one question, not one per position
    assert run["positions"] == sorted(asked) and 1 <= len(run["ranks"]) <= evidence_answer.SEARCH_K
    assert [r["rank"] for r in run["ranks"]] == list(range(1, len(run["ranks"]) + 1))
    assert second["positions"] == first["positions"] and second["pair"] == first["pair"]


def test_without_a_recorded_vector_the_cards_stand_and_the_search_says_so(stored, api, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setattr(evidence_queries, "PATH", tmp_path / "none.json")  # no file
    first = ask(api, stored, ["1368.00"])
    second = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    assert second["search"]["state"] == "nicht ermittelt"
    assert [n["code"] for n in second["notices"]] == ["search_unavailable"]
    assert second["positions"] == first["positions"]
    base = json.loads((tmp_path / "queries.json").read_text(encoding="utf-8"))  # the fixture's file
    lacking = {**base, "queries": [q for q in base["queries"] if q["positions"] == ["4700.00"]]}
    for changed in ({**base, "settings_sha256": "0" * 64}, lacking):  # other settings; a question it lacks
        (tmp_path / "q.json").write_text(json.dumps(changed))
        monkeypatch.setattr(evidence_queries, "PATH", tmp_path / "q.json")
        again = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
        assert again["search"]["state"] == "nicht ermittelt"


def test_an_approved_sentence_stands_under_its_role_and_a_foreign_approval_does_not(stored, api, monkeypatch, tmp_path):  # noqa: F811
    index = product_index.ProductIndex.open(
        analyst_store.url_from_environment(), embedder=evidence_answer.NoModel(),
        count_passage_tokens=evidence_answer.NoModel(), count_query_tokens=evidence_answer.NoModel(), settings=None,
    )
    try:
        records = product_index.records(index, 1)
    finally:
        index.close()
    (pid,) = [p for p, r in records.items() if SENTENCE in r["text"] and r["edition"] == JUL]
    start = records[pid]["text"].index(SENTENCE)
    segment = {
        "document_sha256": records[pid]["document_sha256"], "edition": JUL, "section": records[pid]["section"],
        "page": records[pid]["page"], "passage_id": pid, "start": start, "end": start + len(SENTENCE),
        "sha256": hashlib.sha256(SENTENCE.encode()).hexdigest(),
    }
    segment["occurrence"] = evidence_answer._occurrence(segment, records)
    row = {
        "row_id": "Z01", "sheet": "test", "status": "approved", "comparison_key": stored, "target": ["1368.00"],
        "role": "grund", "changes": [{"position": "1368.00", "field": "tax_points", "from_edition": JAN, "to_edition": JUL}],
        "segments": [segment], "bridges": [{"kind": "a", "position": "1368.00"}],
        "text_sha256": hashlib.sha256(SENTENCE.encode()).hexdigest(),
    }
    granted = tmp_path / "granted.json"
    granted.write_text(json.dumps({"schema": "approvals/1", "comparison_key": stored, "rows": [row]}))
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(granted))
    (block,) = ask(api, stored, ["1368.00"])["positions"]
    cards = [e for e in block["elements"] if e["kind"] == "commentary"]
    assert [(c["role_heading"], c["text"], c["approval"]) for c in cards] == [("Grund der Änderung", SENTENCE, "test:Z01")]
    (source,) = cards[0]["sources"]
    assert (source["mode"], source["page"], source["find"], source["occurrence"]) == ("text", records[pid]["page"], [SENTENCE], 0)
    page = api.get(f"/api/v1/sources/{source['document_sha256']}/pages/{source['page']}", params={"mode": "text", "find": source["find"], "occurrence": 0})
    assert page.status_code == 200 and page.json()["found"] is True  # the link opens the marked place
    assert SENTENCE not in json.dumps(ask(api, stored, ["4700.00"]), ensure_ascii=False)  # another position
    granted.write_text(json.dumps({"schema": "approvals/1", "comparison_key": "0" * 64, "rows": [{**row, "comparison_key": "0" * 64}]}))
    assert SENTENCE not in json.dumps(ask(api, stored, ["1368.00"]), ensure_ascii=False)  # another comparison


def test_an_old_comparison_gives_only_its_notice_and_its_passages_are_not_read(stored, api, monkeypatch):  # noqa: F811
    original = analyst_store.Store.comparison

    def older(self, key):
        found = original(self, key)
        return {**found, "summary": {**found["summary"], "index": {**found["summary"]["index"], "schema": "analyst_index_v2"}}}

    monkeypatch.setattr(analyst_store.Store, "comparison", older)
    monkeypatch.setattr(product_index, "records", _fail("product_index.records"))
    answer = ask(api, stored, ["1368.00"])
    assert (answer["positions"], answer["pair"], [n["code"] for n in answer["notices"]]) == ([], None, ["comparison_stale"])
    assert api.post(f"/api/v1/evidence-answers/{answer['answer_id']}/search").json()["search"]["state"] == "nicht ermittelt"


def test_a_stale_position_is_withheld_and_the_other_stays(stored, api, monkeypatch):  # noqa: F811
    original = analyst_store.Store.brief

    def older(self, key, code):
        payload = original(self, key, code)
        return {**payload, "reason": {**payload["reason"], "brief_version": 4}} if code == "1368.00" else payload

    monkeypatch.setattr(analyst_store.Store, "brief", older)
    first = ask(api, stored, ["1368.00", "4700.00"])
    blocks = {b["position"]: b for b in first["positions"]}
    assert (blocks["1368.00"]["current"], shape(blocks["1368.00"])) == (False, [("notice", "position_stale", None, None)])
    assert shape(blocks["4700.00"])[0] == ("value", "geändert", "21.6", "16.6")
    assert [e["code"] for e in first["pair"]["elements"]] == ["pair_withheld"]
    second = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    assert [r["positions"] for r in second["search"]["runs"]] == [["4700.00"]]  # its own question



def test_a_missing_brief_is_named_missing_in_its_block_and_in_the_pair(stored, api, monkeypatch):  # noqa: F811
    original = analyst_store.Store.brief
    monkeypatch.setattr(
        analyst_store.Store, "brief", lambda self, key, code: None if code == "1368.00" else original(self, key, code)
    )
    first = ask(api, stored, ["1368.00", "4700.00"])
    blocks = {b["position"]: b for b in first["positions"]}
    assert (blocks["1368.00"]["current"], shape(blocks["1368.00"])) == (False, [("notice", "position_missing", None, None)])
    assert shape(blocks["4700.00"])[0] == ("value", "geändert", "21.6", "16.6")
    assert [(e["code"], e["text"]) for e in first["pair"]["elements"]] == [
        ("pair_missing", "Zusammenhang zurückgehalten: eine Position fehlt im Vergleich")
    ]

@pytest.mark.parametrize(
    "body",
    [
        {"comparison": "0" * 64, "positions": [FALSE]},
        {"comparison": FALSE, "positions": ["1368.00"]},
        {"comparison": "0" * 64, "positions": ["1368.00", "1368.00"]},
        {"comparison": "0" * 64, "positions": ["1368.00", "4700.00", "1012.00"]},
        {"comparison": "0" * 64, "positions": ["1368.00"], "facts": FALSE},
        [FALSE],
    ],
)
def test_a_wrong_question_is_refused_with_a_fixed_text_that_echoes_nothing(stored, api, body):  # noqa: F811
    refused = api.post("/api/v1/evidence-answers", json=body)
    assert refused.status_code == 422
    assert refused.json()["title"] == "Auswahl nicht möglich"
    assert "99.9" not in refused.text


def test_an_unknown_comparison_or_answer_gives_its_notice_or_404(stored, api):  # noqa: F811
    unknown = ask(api, "1" * 64, ["1368.00"])
    assert [n["code"] for n in unknown["notices"]] == ["comparison_unknown"]
    assert api.post("/api/v1/evidence-answers/ea-0000000000000000/search").status_code == 404


def test_a_false_sentence_in_the_stored_briefs_free_text_is_shown_nowhere(stored, api, monkeypatch):  # noqa: F811
    original = analyst_store.Store.brief

    def poisoned(self, key, code):
        payload = original(self, key, code)
        item = {**payload["item"], "notes": [FALSE], "open_points": [FALSE], "designation": FALSE}
        for part in ("commentary", "content", "in_force"):
            item[part] = [{**e, "text": FALSE} for e in item.get(part, [])]
        reason = {**payload["reason"], "changes": [{"label": FALSE, "reasons": [{"text": FALSE}]}]}
        return {**payload, "item": item, "reason": reason, "recorded_answers": [{"claims": [FALSE]}], "excerpts": [[FALSE, FALSE]]}

    monkeypatch.setattr(analyst_store.Store, "brief", poisoned)
    first = ask(api, stored, ["1368.00", "4700.00"])
    second = api.post(f"/api/v1/evidence-answers/{first['answer_id']}/search").json()
    for answer in (first, second):
        assert "99.9" not in json.dumps(answer, ensure_ascii=False)


def test_a_comparison_the_holdout_does_not_let_out_is_refused_before_a_brief_is_read(stored, api, monkeypatch):  # noqa: F811
    import holdout  # noqa: PLC0415 - the lock this test closes

    monkeypatch.setattr(holdout.Lock, "provenance", lambda self, sources: "locked")
    monkeypatch.setattr(analyst_store.Store, "brief", _fail("analyst_store.Store.brief"))
    refused = api.post("/api/v1/evidence-answers", json={"comparison": stored, "positions": ["1368.00"]})
    assert refused.status_code == 409
    assert refused.json()["title"] == analyst_api._LOCKED_TITLE


def test_the_query_recorder_refuses_a_comparison_the_holdout_does_not_let_out_before_it_is_used(stored, monkeypatch):
    import approval_sheet  # noqa: PLC0415 - the recorder's comparison
    import holdout  # noqa: PLC0415 - the lock this test closes

    monkeypatch.setattr(holdout.Lock, "provenance", lambda self, sources: "locked")
    monkeypatch.setattr(approval_sheet, "COMPARISON", stored)
    with pytest.raises(SystemExit, match="^refused: " + analyst_api._LOCKED_TITLE):
        evidence_queries.main(["record"])
