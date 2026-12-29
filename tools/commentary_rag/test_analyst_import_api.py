"""Offline tests of the Analyst API's edition import and persisted comparisons (ADR-035).

The API runs in-process against the temporary repository of test_change_brief (both fixture
editions imported by the real manifest import); the store and the passage index are one SQLite
file. A job is started through the route and runs in its thread with every real step; the model
that reads the commentary and the agent's model are stand-ins (Ollama answers scripted in
code). Expected values are the fixture figures (1368.00 from 59.4 to 64.4 TP) and the commentary
text written by the test.
"""

from __future__ import annotations

import json
import re
import sys
import time
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import analyst_store
import local_provider
import product_index
import run_question
import section_reader
from test_analyst_api import CitingOllama
import test_change_brief
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture


class Reader:
    """The stand-in for the local model that reads one section: in section 2.5 the first sentence
    states and justifies the change of 1368.00; elsewhere it links nothing."""

    model_id = "stand-in"

    def __call__(self, prompt: str) -> tuple[str, dict]:
        """The answer to one section's prompt and its usage."""
        gids = dict(
            (code, gid)
            for gid, code in re.findall(
                r"^(G\d+) Position (\d{4}\.\d{2})", prompt, re.M
            )
        )
        groups = []
        if "ABSCHNITT 2.5" in prompt:
            groups = [
                {"gruppen": [gids["1368.00"]], "aenderung": ["S1"], "grund": ["S1"]}
            ]
        return json.dumps({"zuordnungen": groups}), {
            "prompt_tokens": 10,
            "output_tokens": 5,
            "seconds": 0.0,
        }


REAL_READER = analyst_api._reader  # the fixture below puts the stand-in in its place


class NamedReader(Reader):
    """The stand-in's answers under the model name the API's own reader carries."""

    def __init__(self) -> None:
        self.model_id = REAL_READER().model_id


@pytest.fixture()
def api(env, tmp_path, monkeypatch):  # noqa: F811 - the fixture imported above
    monkeypatch.setenv("TARIFHUB_ANALYST_MANIFEST", str(env["manifest"]))
    monkeypatch.setenv("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs"))
    monkeypatch.setenv(
        "TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{tmp_path / 'store.db'}"
    )
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_reader", Reader)
    return TestClient(analyst_api.app)


def wait_for_job(api) -> dict:
    for _ in range(600):
        job = api.get("/api/v1/imports/latest").json()
        if job["status"] != "running":
            return job
        time.sleep(0.1)
    raise AssertionError("the import did not end")


def test_editions_say_which_are_imported(api):
    listed = api.get("/api/v1/editions").json()["editions"]
    assert [(e["effective_date"], e["stored"]) for e in listed] == [
        (JAN, True),
        (JUL, True),
    ]
    assert all(e["positions"] > 0 for e in listed)


def test_the_reader_and_the_comparison_key_do_not_follow_the_agent_s_model(api, monkeypatch):
    for name in ("TARIFHUB_ANALYST_AGENT_MODEL", "TARIFHUB_ANALYST_LOCAL_MODEL",
                 "TARIFHUB_ANALYST_NUM_CTX"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(analyst_api, "_reader", NamedReader)
    pinned = "ollama/qwen3:4b-instruct-2507-q4_K_M"
    assert (REAL_READER().model_id, REAL_READER().num_ctx) == (pinned, 16384)
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    first = wait_for_job(api)
    assert first["status"] == "done", first
    key = first["report"]["comparison_key"]

    monkeypatch.setenv("TARIFHUB_ANALYST_AGENT_MODEL", "gemma4:12b-it-q4_K_M")
    assert (REAL_READER().model_id, REAL_READER().num_ctx) == (pinned, 16384)
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    second = wait_for_job(api)
    assert second["status"] == "done", second
    assert second["report"]["comparison_key"] == key
    assert [c["comparison_key"] for c in api.get("/api/v1/comparisons").json()] == [key]


def test_the_section_reader_keeps_its_model_because_the_approvals_hang_on_its_name():
    """The reader's name is part of the comparison key (edition_import.comparison_key), and an
    approval of the product page holds under its own key alone (evidence_answer.valid). Another
    reader gives the next import another key, and the page loses every approved sentence: a change
    of this pin needs a new round of approvals, not only a new model."""
    assert local_provider.DEFAULT_MODEL == "qwen3:4b-instruct-2507-q4_K_M"
    asked: list[dict] = []

    def ollama(request: httpx.Request) -> httpx.Response:
        asked.append(json.loads(request.content))
        return httpx.Response(200, json={"response": "{}", "prompt_eval_count": 9})

    reader = REAL_READER()
    reader._client = httpx.Client(transport=httpx.MockTransport(ollama))
    reader("Abschnitt")
    (request,) = asked
    assert request["model"] == local_provider.DEFAULT_MODEL and request["think"] is False
    assert request["options"] == {"temperature": 0, "seed": 0, "num_ctx": 16384, "num_predict": 4096}


def test_a_fresh_import_s_key_is_the_one_of_before_the_agent_s_switch(api, monkeypatch):
    """The default agent model of 2026-12-24 reaches no part of the key: the same import under the
    default of before (the reader's model) stores the same comparison."""
    for name in ("TARIFHUB_ANALYST_AGENT_MODEL", "TARIFHUB_ANALYST_LOCAL_MODEL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(analyst_api, "_reader", NamedReader)
    keys = []
    for default in (local_provider.AGENT_DEFAULT_MODEL, local_provider.DEFAULT_MODEL):
        monkeypatch.setattr(local_provider, "AGENT_DEFAULT_MODEL", default)
        assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
        job = wait_for_job(api)
        assert job["status"] == "done", job
        keys.append(job["report"]["comparison_key"])
    assert local_provider.AGENT_DEFAULT_MODEL == local_provider.DEFAULT_MODEL  # the state of before
    assert keys[0] == keys[1]


def test_a_sentence_is_shown_without_the_rest_of_its_heading_and_stored_with_it(api, monkeypatch):
    """The heading's second line stands at the start of the stored sentence: the route gives what the page
    shows beside it, and the stored sentence where the document cannot be read."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    key = wait_for_job(api)["report"]["comparison_key"]

    def quote() -> dict:
        monkeypatch.setattr(analyst_api, "_PRINTED", {})
        answer = api.get(f"/api/v1/comparisons/{key}/positions/1368.00")
        assert answer.status_code == 200, answer.text
        return answer.json()["reason"]["changes"][0]["reasons"][0]

    stored = quote()  # the fixture's heading has one line
    assert "shown" not in stored and stored["text"].startswith("Der Tarif für die Position 1368.00")
    title = f"2.5 {stored['section_title']}"
    two_lines = analyst_api.shown_sentence.Printed((section_reader.Heading(2, "2.5", f"{title} Der Tarif"),), ())
    monkeypatch.setattr(analyst_api.shown_sentence, "printed", lambda data: two_lines)
    assert quote() == {
        **stored,
        "shown": stored["text"].removeprefix("Der Tarif "),
        "shown_title": f"{stored['section_title']} …",
    }

    def unread(data):
        raise FileNotFoundError("pdftotext not found")

    monkeypatch.setattr(analyst_api.shown_sentence, "printed", unread)
    assert quote() == stored


def test_only_a_listed_later_edition_can_be_imported(api):
    for edition in (JAN, "2026-04-01"):
        refused = api.post("/api/v1/imports", json={"edition": edition})
        assert refused.status_code == 422
        assert refused.json()["title"] == "Fassung nicht importierbar"
    assert api.get("/api/v1/comparisons").json() == []


def test_an_import_from_the_browser_persists_briefs_the_agent_then_searches_the_index(
    api, monkeypatch
):
    started = api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    job = wait_for_job(api)
    assert job["status"] == "done", job
    assert [s["status"] for s in job["steps"]] == ["done"] * 6
    assert job["report"]["added"]["records"] == 0  # both editions were stored already

    (comparison,) = api.get("/api/v1/comparisons").json()
    key = comparison["comparison_key"]
    view = api.get(f"/api/v1/comparisons/{key}").json()
    rows = {r["code"]: r for r in view["positions"]}
    assert rows["1368.00"]["reason_status"] == "documented"
    assert rows["1368.00"]["changes"] == ["tax_points"]
    position = api.get(f"/api/v1/comparisons/{key}/positions/1368.00").json()
    assert position["item"]["changes"] == [
        {"field": "tax_points", "from_value": "59.4", "to_value": "64.4"}
    ]
    quote = position["reason"]["changes"][0]["reasons"][0]
    assert (quote["section"], quote["page"]) == ("2.5", 2)
    assert quote["text"].startswith(
        "Der Tarif für die Position 1368.00 wird von 59.4 TP"
    )
    assert {a["claim"] for a in position["anchors"]} >= {
        "official_amendment",
        "workbook",
    }
    assert api.get(f"/api/v1/comparisons/{key}/positions/9999.99").status_code == 404

    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(
            url, upstream=httpx.MockTransport(CitingOllama()), **options
        ),
    )
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["1368.00"], "from": JAN, "to": JUL, "comparison": key},
    )
    assert run.status_code == 200, run.text
    body = run.json()
    search = body["evidence"]["search"]
    assert (search["source"], search["revision"]) == ("passage_index", 1)
    assert search["database"] == "sqlite"  # what the store really is: the console names it
    assert body["outcome"] == "answer"
    assert {p["how"] for p in body["passages"]} >= {"brief"}

    again = api.post("/api/v1/imports", json={"edition": JUL})
    assert again.status_code == 202
    second = wait_for_job(api)
    assert second["job_id"] != job["job_id"]
    added = {
        k: v for k, v in second["report"]["added"].items() if k != "store_import_job"
    }
    assert set(added.values()) == {0}
    assert second["report"]["model_calls"] == 0


class MedbgReader(Reader):
    """The stand-in model for the MedBG correction: in section 4.1 its sentence states and
    justifies the change of 1762.00 whose edit inserts "811.11", a position it does not name."""

    def __call__(self, prompt: str) -> tuple[str, dict]:
        """The answer to one section's prompt and its usage."""
        gids = re.findall(r"^(G\d+) Position 1762\.00.*811\.11", prompt, re.M)
        groups = []
        if "ABSCHNITT 4.1" in prompt and gids:
            groups = [{"gruppen": gids, "aenderung": ["S1"], "grund": ["S1"]}]
        return json.dumps({"zuordnungen": groups}), {
            "prompt_tokens": 10,
            "output_tokens": 5,
            "seconds": 0.0,
        }


@pytest.fixture()
def medbg_api(env, tmp_path, monkeypatch):  # noqa: F811 - the fixture imported above
    """The API over a repository whose July edition corrects 1762.00's MedBG reference, and
    whose July commentary describes it in section 4.1 without naming the position."""
    workbooks = test_change_brief.medbg_workbooks(tmp_path)
    monkeypatch.setattr(test_change_brief, "FIXTURES", tmp_path / "books")
    manifest = test_change_brief.build_repo(
        tmp_path / "medbg",
        workbooks=workbooks,
        july_commentary=test_change_brief.JULY_WITH_CORRECTIONS,
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'medbg' / 'al.db'}")
    monkeypatch.setenv("TARIFHUB_ANALYST_MANIFEST", str(manifest))
    monkeypatch.setenv("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs"))
    monkeypatch.setenv(
        "TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{tmp_path / 'store.db'}"
    )
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_reader", MedbgReader)
    return TestClient(analyst_api.app)


def test_the_brief_and_the_persisted_comparison_show_section_4_1_alike(medbg_api):
    # review S2 and Erhan's decision of 2026-12-03: one explanation of a change carried by
    # content, whichever path the browser takes
    api = medbg_api
    adhoc = api.get(
        "/api/v1/brief", params={"position": ["1762.00"], "from": JAN, "to": JUL}
    ).json()["brief"]["positions"][0]
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    assert comparison["current"] is True
    key = comparison["comparison_key"]
    persisted = api.get(f"/api/v1/comparisons/{key}/positions/1762.00").json()

    sentence = (
        "In einigen Positionen fehlte die Ziffer 8 in den Verweisen auf das Bundesgesetz über die "
        "universitären Medizinalberufe (MedBG; SR 811.11)."
    )
    for item in (adhoc, persisted["item"]):  # the deterministic brief, on both paths
        assert [(c["text"], c["matched"]) for c in item["content"]] == [
            (sentence, ["811.11"])
        ]
        reason = next(c for c in item["coverage"] if c["part"] == "reason")
        assert reason["status"] == "to_check"
    # the model's reading of the Limitationen change, checked in code
    change = next(c for c in persisted["reason"]["changes"] if "811.11" in c["label"])
    assert (change["status"], change["linked_by"], change["matched"]) == (
        "documented",
        "content",
        ["811.11"],
    )
    assert [q["text"] for q in change["reasons"]] == [sentence]
    assert {a["claim"] for a in persisted["anchors"]} >= {"commentary_content"}


# --------------------------------------------------------------------------- #
# The store's one setting: TARIFHUB_ANALYST_STORE_URL (a native start uses a SQLite file)
# --------------------------------------------------------------------------- #

FORMER_PARTS = (  # read by the database of the removed standalone installation only (until 2026-12-13)
    "TARIFHUB_ANALYST_PG_HOST",
    "TARIFHUB_ANALYST_PG_USER",
    "TARIFHUB_ANALYST_PG_DB",
    "TARIFHUB_ANALYST_PG_PASSWORD_FILE",
)


@pytest.fixture()
def no_store(monkeypatch):
    for name in ("TARIFHUB_ANALYST_STORE_URL", *FORMER_PARTS):
        monkeypatch.delenv(name, raising=False)


def test_without_a_store_url_there_is_no_store(no_store):
    assert analyst_store.url_from_environment() is None


def test_a_sqlite_store_url_is_used_as_it_is(no_store, monkeypatch):
    monkeypatch.setenv("TARIFHUB_ANALYST_STORE_URL", "sqlite:////somewhere/analyst-store.db")
    assert analyst_store.url_from_environment() == "sqlite:////somewhere/analyst-store.db"


def test_the_former_postgresql_parts_configure_no_store(no_store, monkeypatch, tmp_path):
    password = tmp_path / "password"
    password.write_text("not-a-secret\n", encoding="utf-8")
    for name, value in zip(
        FORMER_PARTS, ("analyst-db", "analyst", "analyst", str(password)), strict=True
    ):
        monkeypatch.setenv(name, value)
    assert analyst_store.url_from_environment() is None


def test_without_a_store_url_the_api_answers_503_and_names_the_one_setting(no_store):
    answered = TestClient(analyst_api.app).get("/api/v1/imports")
    assert answered.status_code == 503
    problem = answered.json()
    assert (problem["title"], problem["detail"]) == (
        "Speicher nicht eingerichtet",
        "set TARIFHUB_ANALYST_STORE_URL; a native start uses a sqlite:/// URL "
        "(docs/agents/change-analyst.md, section Start)",
    )


# --------------------------------------------------------------------------- #
# A comparison of another index schema (#186)
# --------------------------------------------------------------------------- #


def _agent_run(api, key: str):
    return api.post(
        "/api/v1/agent-runs",
        json={"positions": ["4700.00"], "from": JAN, "to": JUL, "comparison": key},
    )


@pytest.mark.parametrize("schema", [None, "analyst_index", "analyst_index_v9"])
def test_a_comparison_of_another_index_schema_is_refused_in_plain_german(
    api, monkeypatch, schema
):
    """Its revision number would name other passages in today's index. None: a comparison stored
    before the schema was recorded."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    assert comparison["summary"]["index"]["schema"] == product_index.SCHEMA
    original = analyst_store.Store.comparison

    def other(self, key):
        found = original(self, key)
        index = {k: v for k, v in found["summary"]["index"].items() if k != "schema"}
        if schema is not None:
            index["schema"] = schema
        return {**found, "summary": {**found["summary"], "index": index}}

    def unread(*args, **kwargs):
        raise AssertionError("the index was read for a comparison it does not belong to")

    monkeypatch.setattr(analyst_store.Store, "comparison", other)
    monkeypatch.setattr(product_index, "records", unread)
    refused = _agent_run(api, comparison["comparison_key"])
    assert refused.status_code == 409
    problem = refused.json()
    assert problem["title"] == "Vergleich veraltet"
    assert "noch einmal importieren" in problem["detail"] and JUL in problem["detail"]


def test_a_comparison_of_brief_version_4_and_index_v2_is_refused_and_rebuilt_apart(
    api, monkeypatch
):
    """The upgrade of F08 (review of 352d7ce): a comparison imported before it (briefs of version
    4 on the index schema v2) is refused with the command that rebuilds it, and the new import
    builds a comparison of its own on schema v3, never mixed with the stored one."""
    import edition_import  # noqa: PLC0415 - the module whose version is pinned here

    assert (product_index.SCHEMA, edition_import.BRIEF_VERSION) == ("analyst_index_v3", 5)
    with monkeypatch.context() as earlier:
        earlier.setattr(product_index, "SCHEMA", "analyst_index_v2")
        earlier.setattr(edition_import, "BRIEF_VERSION", 4)
        assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
        assert wait_for_job(api)["status"] == "done"
    (old,) = api.get("/api/v1/comparisons").json()
    assert old["summary"]["index"]["schema"] == "analyst_index_v2" and old["current"] is False

    def unread(*args, **kwargs):
        raise AssertionError("the index was read for a comparison it does not belong to")

    with monkeypatch.context() as guarded:
        guarded.setattr(product_index, "records", unread)
        refused = _agent_run(api, old["comparison_key"])
    assert refused.status_code == 409
    problem = refused.json()
    assert problem["title"] == "Vergleich veraltet"
    assert f'POST /api/v1/imports mit {{"edition": "{JUL}"}}' in problem["detail"]

    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    both = {c["comparison_key"]: c for c in api.get("/api/v1/comparisons").json()}
    (new,) = [c for key, c in both.items() if key != old["comparison_key"]]
    assert new["summary"]["index"]["schema"] == "analyst_index_v3" and new["current"] is True
    assert new["summary"]["derivation"]["brief_version"] == 5
    assert both[old["comparison_key"]] == old  # the stored one stays as it was, unused
    assert _agent_run(api, new["comparison_key"]).json().get("title") != "Vergleich veraltet"


@pytest.mark.parametrize("version", [None, 4])
def test_a_comparison_of_another_brief_version_is_refused_on_the_current_schema(
    api, monkeypatch, version
):
    """Its briefs read other passages than the agent searches (F08): never mixed with them."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    original = analyst_store.Store.comparison

    def earlier(self, key):
        found = original(self, key)
        derivation = {**found["summary"]["derivation"], "brief_version": version}
        return {**found, "summary": {**found["summary"], "derivation": derivation}}

    monkeypatch.setattr(analyst_store.Store, "comparison", earlier)
    refused = _agent_run(api, comparison["comparison_key"])
    assert refused.status_code == 409
    assert refused.json()["title"] == "Vergleich veraltet"
    assert "noch einmal importieren" in refused.json()["detail"]


def test_a_comparison_of_the_current_schema_is_not_refused_as_outdated(api):
    """The control: the run goes past the stored comparison (and ends at the missing model)."""
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    answered = _agent_run(api, comparison["comparison_key"]).json()
    assert answered.get("title") != "Vergleich veraltet"


# --------------------------------------------------------------------------- #
# What the agent starts from, with and without a stored comparison (#186)
# --------------------------------------------------------------------------- #

OPEN_END = [page[:] for page in test_change_brief.JULY_COMMENTARY]
OPEN_END[1].insert(-1, "Die Argumente treffen beim Neugeborenen-Screening nicht zu:")


@pytest.fixture()
def open_end_api(tmp_path, monkeypatch):
    """The API over a repository whose section 2.5 breaks off at the end of page 2."""
    manifest = test_change_brief.build_repo(tmp_path / "open", july_commentary=OPEN_END)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'open' / 'al.db'}")
    monkeypatch.setenv("TARIFHUB_ANALYST_MANIFEST", str(manifest))
    monkeypatch.setenv("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache"))
    monkeypatch.setenv("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs"))
    monkeypatch.setenv("TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{tmp_path / 'store.db'}")
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_reader", Reader)
    monkeypatch.setattr(run_question, "_e5", test_change_brief.StandInE5)
    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(
            url, upstream=httpx.MockTransport(CitingOllama()), **options
        ),
    )
    return TestClient(analyst_api.app)


@pytest.mark.parametrize("path", ["comparison", "no comparison"])
def test_both_agent_paths_start_with_the_continuation_and_the_date(open_end_api, path):
    api = open_end_api
    body = {"positions": ["4700.00"], "from": JAN, "to": JUL}
    if path == "comparison":
        assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
        assert wait_for_job(api)["status"] == "done"
        (comparison,) = api.get("/api/v1/comparisons").json()
        body["comparison"] = comparison["comparison_key"]
    answered = api.post("/api/v1/agent-runs", json=body)
    assert answered.status_code == 200, answered.text
    run = answered.json()

    given = [(p["passage_id"], p["how"]) for p in run["passages"] if p["how"] != "search"]
    ids = [pid for pid, _ in given]
    start = ids.index("2026-07-01/p2/s2.5/1")
    assert ids[start + 1] == "2026-07-01/p3/s2.5/1"  # the page break, read on
    assert run["evidence"]["continued"] == {"2026-07-01/p2/s2.5/1": "2026-07-01/p3/s2.5/1"}
    (dated,) = run["evidence"]["validity"]
    # section 2.4 lowers the Auftragstaxe; the date of 2.5 is about 1368.00
    assert (dated["position"], dated["passage_id"]) == ("4700.00", "2026-07-01/p2/s2.4/1")
    text = {p["passage_id"]: p["text"] for p in run["passages"]}
    assert "treten per 1. Juli 2026 in Kraft" in text[dated["passage_id"]]
    assert run["evidence"]["displaced"] == []


# --- each citation names the document of its own passage (F17 of the review of 352d7ce) ----------

STALE = "ab" * 32  # a document this installation does not serve


def _imported(api) -> str:
    started = api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()
    return comparison["comparison_key"]


def _citing(monkeypatch) -> CitingOllama:
    ollama = CitingOllama()
    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(url, upstream=httpx.MockTransport(ollama), **options),
    )
    return ollama


def test_a_passage_of_the_index_links_its_own_document_and_its_page_opens(
    api, env, monkeypatch  # noqa: F811 - the fixture imported above
):
    """The persisted path: each passage names the document its index record was cut from, and
    that page opens with the passage's text."""
    key = _imported(api)
    _citing(monkeypatch)
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["1368.00"], "from": JAN, "to": JUL, "comparison": key},
    )
    assert run.status_code == 200, run.text
    body = run.json()
    assert body["evidence"]["search"]["source"] == "passage_index"
    manifest = json.loads(Path(env["manifest"]).read_text(encoding="utf-8"))
    served = {
        e["effective_date"]: d["sha256"]
        for e in manifest["editions"]
        for d in e["documents"]
        if d["kind"] == "commentary_pdf"
    }
    assert body["passages"] and all(
        p["document_sha256"] == served[p["edition"]] for p in body["passages"]
    )
    for p in body["passages"]:  # each one the console can open, cited or not
        page = api.get(
            f"/api/v1/sources/{p['document_sha256']}/pages/{p['page']}",
            params={"mode": "text", "find": [p["text"]]},
        )
        assert page.status_code == 200, page.text
        assert page.json()["found"]


def test_an_index_of_a_document_the_installation_does_not_serve_is_refused_before_any_call(
    api, monkeypatch
):
    """The persisted path: an index revision whose passages name a document the installation no
    longer serves answers 409, before the model is asked."""
    key = _imported(api)
    ollama = _citing(monkeypatch)
    real = analyst_api.product_index.records

    def earlier(index, revision, lock=None):
        return {
            pid: {**r, "document_sha256": STALE} if r["edition"] == JUL else r
            for pid, r in real(index, revision, lock=lock).items()
        }

    monkeypatch.setattr(analyst_api.product_index, "records", earlier)
    embedded: list[str] = []  # every e5 call after the import: a passage or the question
    for name in ("embed", "embed_query"):
        own = getattr(analyst_api.product_index.product_passages.WholeTextEmbedder, name)

        def spied(self, text, own=own):
            embedded.append(text)
            return own(self, text)

        monkeypatch.setattr(analyst_api.product_index.product_passages.WholeTextEmbedder, name, spied)
    run = api.post(
        "/api/v1/agent-runs",
        json={"positions": ["1368.00"], "from": JAN, "to": JUL, "comparison": key},
    )
    assert run.status_code == 409, run.text
    assert run.json()["title"] == "Passagen veraltet"
    assert STALE[:12] in run.json()["detail"]
    assert ollama.requests == []
    assert embedded == []  # and before the question or a passage was embedded
