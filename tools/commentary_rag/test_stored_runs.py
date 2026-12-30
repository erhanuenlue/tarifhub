"""The stored runs of 20 December 2026 through the Analyst API (GET /api/v1/stored-runs[/<cell>]).

Twelve runs ran live on 20 December 2026 (docs/evidence/2026-12-20-agent-live/): eight on the
product page (P01 to P08: the evidence answer, its search or the agent's search decision, the
model's order) and four on the comparison page (V01 to V04: the model writes, the release gate
decides). The API serves them again from committed files only, each pinned by its SHA-256 in
``stored-runs.json``, labelled stored, and never through a model, a provider, a judge or the store.

PR #229 changed the evidence answer after these runs while its schema name stayed
``evidence-answer/1``: the live readers refuse the stored bodies (the console's for all 24, the API's
model for pair B), and the API's model, which defaults the new fields to None, would fill them in if
a stored body passed through it. The stored path reads them with ``stored_shape`` (the shape of that
day, frozen) and serves the file's own keys and values, the label apart.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import inspect
import json
import shutil
import sys
from pathlib import Path

import anthropic
import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_search
import analyst_api
import answer_gate
import claim_verifier
import evidence_agent
import evidence_answer
import evidence_order
import generation
import local_provider
import product_evidence
import run_question
import second_check
import section_reader
import stored_runs
import stored_shape
import test_evidence_block1

REPO = Path(__file__).resolve().parents[2]
FOLDER = REPO / "docs" / "evidence" / "2026-12-20-agent-live"
MANIFEST = json.loads((FOLDER / "manifest.json").read_text(encoding="utf-8"))
CELLS = [c["id"] for c in MANIFEST["cells"]]
PRODUCT = [c for c in CELLS if c.startswith("P")]
COMPARISON = [c for c in CELLS if c.startswith("V")]
PAIR_A = {c["id"] for c in MANIFEST["cells"] if c["pair"] == "A"}
TODAY = REPO / "docs" / "evidence" / "2026-12-20-evidence-answer" / "approvals.json"
CONSOLE_FIXTURES = REPO / "apps" / "tarifguard" / "tests" / "fixtures"


def saved(cell: str, folder: Path = FOLDER) -> dict:
    return json.loads((folder / "answers" / f"{cell}.json").read_text(encoding="utf-8"))


def bodies(cell: str) -> dict[str, dict]:
    """The three bodies a product cell's file holds, by step: answer, search or agent, order."""
    return {key.rsplit("/", 1)[-1]: served["body"] for key, served in saved(cell)["served"].items()}


def answers_of(step: str, body: dict) -> list[dict]:
    """The evidence answers in one body: itself, or the one nested in the facts."""
    return [body["answer"]] if step in ("agent", "order") else [body]


ALL_24 = [(cell, step) for cell in PRODUCT for step in bodies(cell)]


def _fail(name: str):
    def refuse(*args, **kwargs):
        raise AssertionError(f"the stored run reached {name}")

    return refuse


@pytest.fixture()
def api(tmp_path, monkeypatch):
    """The API with no store, its runs folder empty, and the approvals file in effect as on main."""
    monkeypatch.delenv("TARIFHUB_ANALYST_STORE_URL", raising=False)
    monkeypatch.delenv("TARIFHUB_EVIDENCE_APPROVALS", raising=False)
    monkeypatch.setenv("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs"))
    monkeypatch.setenv("TARIFHUB_ANALYST_BOOKS", str(tmp_path / "books"))
    return TestClient(analyst_api.app)


@pytest.fixture()
def no_model(monkeypatch):
    """Every model, provider, judge and gate entry point the API imports fails the test, the e5
    loader, the live evidence answer's model and the Anthropic and HTTP clients included. Exempt are
    the two pure functions that join the approvals files, which the notice reads."""
    joining = {evidence_answer.merged, evidence_answer.second_problem}
    modules = (
        answer_gate, claim_verifier, second_check, generation, product_evidence, evidence_agent,
        section_reader, local_provider, agent_search, evidence_order, evidence_answer,
    )
    for module in modules:
        for name, value in vars(module).items():
            own = (inspect.isfunction(value) or inspect.isclass(value)) and value.__module__ == module.__name__
            if own and value not in joining:
                monkeypatch.setattr(module, name, _fail(f"{module.__name__}.{name}"))
    monkeypatch.setattr(run_question, "_e5", _fail("run_question._e5"))
    for name in ("_configured", "_provider", "_reader", "_agent_run", "_agent_search", "_evidence_order", "_store"):
        monkeypatch.setattr(analyst_api, name, _fail(f"analyst_api.{name}"))
    monkeypatch.setattr(anthropic, "Anthropic", _fail("anthropic.Anthropic"))
    for name in ("Client", "AsyncClient", "post", "get", "request"):
        monkeypatch.setattr(httpx, name, _fail(f"httpx.{name}"))


def copied(tmp_path: Path) -> Path:
    """A copy of the stored files (the pictures and proofs left out), for a test that changes one."""
    target = tmp_path / "agent-live"
    shutil.copytree(FOLDER, target, ignore=shutil.ignore_patterns("*.webp", "proof", "scripts", "*.md"))
    return target


def approvals_with(tmp_path: Path, change) -> Path:
    data = json.loads(TODAY.read_text(encoding="utf-8"))
    change(data)
    path = tmp_path / "approvals.json"
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return path


def refs(cell: str) -> set[str]:
    """The approval references of every commentary card in a product cell's bodies."""
    out = set()
    for step, body in bodies(cell).items():
        for answer in answers_of(step, body):
            for block in [*answer["positions"], *([answer["pair"]] if answer["pair"] else [])]:
                out |= {e["approval"] for e in block["elements"] if e["kind"] == "commentary"}
    return out


# --------------------------------------------------------------------------------------------- #
# The readers
# --------------------------------------------------------------------------------------------- #


def test_the_live_model_refuses_pair_b_and_would_fill_in_pair_a():
    """As on main before this ticket: the API's live model refuses every answer of pair B (no text
    difference), and a pair-A answer dumped through it gains the fields PR #229 added (the trap)."""
    for cell in PRODUCT:
        for step, body in bodies(cell).items():
            for answer in answers_of(step, body):
                if cell in PAIR_A:
                    dumped = evidence_answer.EvidenceAnswer.model_validate(answer).model_dump(mode="json", by_alias=True)
                    assert dumped != answer and dumped["positions"][0]["check"] is None
                else:
                    with pytest.raises(ValidationError, match="difference"):
                        evidence_answer.EvidenceAnswer.model_validate(answer)


@pytest.mark.parametrize(("cell", "step"), ALL_24)
def test_the_stored_reader_reads_every_stored_body(cell, step):
    body = bodies(cell)[step]
    stored_shape.read(step, body)  # raises on anything but the shape of 20 December


def test_the_stored_reader_refuses_an_answer_of_todays_shape():
    stored = bodies("P01")["search"]
    today = evidence_answer.EvidenceAnswer.model_validate(stored).model_dump(mode="json", by_alias=True)
    with pytest.raises(ValidationError):
        stored_shape.read("search", today)
    console = json.loads((CONSOLE_FIXTURES / "evidence" / "test-pair-b.json").read_text(encoding="utf-8"))
    for answer in console:  # recorded from the API of today (evidence_fixtures.py)
        with pytest.raises(ValidationError):
            stored_shape.read("search", answer)
    facts = copy.deepcopy(bodies("P02")["agent"])
    facts["answer"] = evidence_answer.EvidenceAnswer.model_validate(facts["answer"]).model_dump(mode="json", by_alias=True)
    with pytest.raises(ValidationError):
        stored_shape.read("agent", facts)


@pytest.mark.parametrize(
    "change",
    [
        lambda b: b.update(extra=1),
        lambda b: b["positions"][0].update(check=None),
        lambda b: b["notices"].append({"kind": "notice", "code": "no_reason", "text": "Frei geschrieben"}),
        lambda b: b.update(revision="2"),
        lambda b: b.pop("pair"),
    ],
)
def test_the_stored_reader_is_strict(change):
    body = copy.deepcopy(bodies("P03")["search"])
    change(body)
    with pytest.raises(ValidationError):
        stored_shape.read("search", body)


# --------------------------------------------------------------------------------------------- #
# Serving
# --------------------------------------------------------------------------------------------- #


def test_the_list_holds_the_twelve_runs_with_their_figures(api):
    listed = api.get("/api/v1/stored-runs").json()
    assert listed["schema"] == "stored-runs/1"
    rows = {r["cell"]: r for r in listed["runs"]}
    assert list(rows) == CELLS
    spec = importlib.util.spec_from_file_location("agent_live_table", FOLDER / "scripts" / "table.py")
    table = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(table)
    for cell in MANIFEST["cells"]:
        row = rows[cell["id"]]
        expected = (table.product if cell["path"] == "produkt" else table.comparison)(saved(cell["id"]))
        assert (row["page"], row["path"], row["pair"], row["route"], row["search_way"]) == (
            cell["page"], cell["path"], cell["pair"], cell["route"], cell["search_way"]
        )
        assert row["model"] == MANIFEST["routes"][cell["route"]]["model"]
        assert row["positions"] == MANIFEST["pairs"][cell["pair"]]
        assert (row["origin"], row["date"], row["state"]) == ("GESPEICHERT", "2026-12-20", "shown")
        figures = row["figures"]
        searches = "-" if figures["model_searches"] is None else f"{figures['model_searches']} / {figures['model_requests']}"
        assert searches == expected["searches"] and figures["steps"] == expected["steps"]
        assert figures["cost_complete"] is expected["complete"]
        assert (figures["input_tokens"], figures["output_tokens"]) == expected["tokens"]
        assert figures["model_usd"] == pytest.approx(expected["model_usd"], abs=1e-9)
        assert figures["judges_usd"] == pytest.approx(expected["judges_usd"], abs=1e-9)
        assert figures["elapsed_ms"] == saved(cell["id"])["elapsed_ms"]
    assert rows["P04"]["run_id"] == bodies("P04")["answer"]["answer_id"]
    assert rows["V02"]["run_id"] == saved("V02")["run_id"]


@pytest.mark.parametrize("cell", CELLS)
def test_every_stored_run_is_served_with_the_stored_label(api, cell):
    run = api.get(f"/api/v1/stored-runs/{cell}").json()
    assert (run["schema"], run["cell"], run["origin"], run["state"], run["date"]) == (
        "stored-run/1", cell, "GESPEICHERT", "shown", "2026-12-20"
    )
    if cell in PRODUCT:  # P05 to P08 among them: the live model refuses their shape
        served = run["served"]
        assert served["answer"]["mode"] == "Wiedergabe"
        assert served["order"]["answer"]["mode"] == "Wiedergabe"
        second = served["agent"] if served["agent"] is not None else served["search"]
        assert (second.get("answer") or second)["mode"] == "Wiedergabe"
        for step in ("answer", "search", "agent", "order"):
            if served[step] is not None:
                stored_shape.read(step, served[step])
        assert run["run_id"] == served["answer"]["answer_id"]
        assert "LIVE" not in json.dumps([a["mode"] for s, b in served.items() if b for a in answers_of(s, b)])
    else:
        assert run["served"]["run"]["replay"] is True and "mock" not in run["served"]["run"]
        assert run["run_id"] == run["served"]["run"]["run_id"] == saved(cell)["run_id"]
        assert run["served"]["run"]["created_at"].startswith("2026-12-20")


@pytest.mark.parametrize("cell", CELLS)
def test_a_stored_body_is_served_with_exactly_the_keys_and_values_of_its_file(api, cell):
    """The relabelling apart (mode of each evidence answer, replay of a comparison run), nothing is
    added, removed or filled in."""
    run = api.get(f"/api/v1/stored-runs/{cell}").json()
    if cell in PRODUCT:
        for step, body in bodies(cell).items():
            served = run["served"][step]
            if step in ("agent", "order"):
                assert {k: v for k, v in served.items() if k != "answer"} == {k: v for k, v in body.items() if k != "answer"}
                assert list(served) == list(body)
                served, body = served["answer"], body["answer"]
            assert list(served) == list(body)
            assert {**served, "mode": "LIVE"} == body
            assert served["mode"] == "Wiedergabe" and body["mode"] == "LIVE"
    else:
        file = json.loads((FOLDER / "stored" / "runs" / f"{cell}.json").read_text(encoding="utf-8"))
        assert run["served"]["run"] == {**file, "replay": True}
        codes = MANIFEST["pairs"][next(c["pair"] for c in MANIFEST["cells"] if c["id"] == cell)]
        assert run["served"]["briefs"] == [
            json.loads((FOLDER / "stored" / "briefs" / f"{code}.json").read_text(encoding="utf-8")) for code in codes
        ]


def test_an_unknown_cell_is_refused(api):
    assert api.get("/api/v1/stored-runs/P09").status_code in (404, 422)
    assert api.get("/api/v1/stored-runs/X01").status_code in (404, 422)


def test_a_file_with_a_changed_byte_is_not_shown(api, tmp_path, monkeypatch):
    folder = copied(tmp_path)
    monkeypatch.setattr(stored_runs, "FOLDER", folder)
    data = (folder / "answers" / "P03.json").read_bytes()
    (folder / "answers" / "P03.json").write_bytes(data.replace(b'"LIVE"', b'"LIVF"', 1))
    run = api.get("/api/v1/stored-runs/P03").json()
    assert (run["state"], run["served"]) == ("changed", None)
    rows = {r["cell"]: r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert rows["P03"] == "changed" and {s for c, s in rows.items() if c != "P03"} == {"shown"}
    brief = folder / "stored" / "briefs" / "1012.00.json"
    brief.write_bytes(brief.read_bytes() + b" ")
    rows = {r["cell"]: r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert (rows["V03"], rows["V04"], rows["V01"]) == ("changed", "changed", "shown")
    assert api.get("/api/v1/stored-runs/V04").json()["served"] is None


def test_a_changed_list_or_manifest_shows_nothing(api, tmp_path, monkeypatch):
    folder = copied(tmp_path)
    monkeypatch.setattr(stored_runs, "FOLDER", folder)
    manifest = folder / "manifest.json"
    manifest.write_bytes(manifest.read_bytes().replace(b'"A"', b'"B"', 1))
    assert {r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]} == {"changed"}
    (folder / "stored-runs.json").write_text("{", encoding="utf-8")
    response = api.get("/api/v1/stored-runs")
    assert response.status_code == 503 and response.json()["title"] == "Gespeicherte Läufe nicht lesbar"


# --------------------------------------------------------------------------------------------- #
# Approvals
# --------------------------------------------------------------------------------------------- #


def test_with_the_approvals_in_effect_all_eight_product_answers_are_shown(api):
    rows = {r["cell"]: r for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert {rows[c]["state"] for c in PRODUCT} == {"shown"}
    # PR #229 approved Z05 (4700.00) after the runs, and since 24 December Erhan reads Z26 and Z28 (pair B) as a
    # description: both pairs were built with other approvals
    assert {c: rows[c]["approvals_changed"] for c in PRODUCT} == dict.fromkeys(PRODUCT, True)
    assert {rows[c]["approvals_changed"] for c in COMPARISON} == {False}


def test_the_second_file_alone_announces_pair_b_and_withholds_nothing(api, tmp_path, monkeypatch):
    """The notice reads both files as the evidence answer joins them; what is shown is still decided by the first. A named
    file counts alone, and a second file that is not the pinned one is not read."""
    pair_a_alone = {c: ("shown", c in PAIR_A) for c in PRODUCT}

    def product_rows() -> dict:
        rows = {r["cell"]: r for r in api.get("/api/v1/stored-runs").json()["runs"]}
        return {c: (rows[c]["state"], rows[c]["approvals_changed"]) for c in PRODUCT}

    with monkeypatch.context() as named:
        named.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(TODAY))
        assert product_rows() == pair_a_alone
    other = tmp_path / "second.json"
    other.write_bytes(analyst_api._EVIDENCE_APPROVALS_CHANGED.read_bytes() + b"\n")
    monkeypatch.setattr(analyst_api, "_EVIDENCE_APPROVALS_CHANGED", other)
    assert product_rows() == dict.fromkeys(PRODUCT, ("shown", True))


def test_with_the_approvals_of_the_day_nothing_has_changed(api, monkeypatch):
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(FOLDER / "stored" / "approvals-2026-12-20.json"))
    rows = api.get("/api/v1/stored-runs").json()["runs"]
    assert {(r["state"], r["approvals_changed"]) for r in rows} == {("shown", False)}


WITHDRAWN = "Z22"  # a row of pair A's commentary sentences


@pytest.mark.parametrize(
    "withdrawal",
    [
        ("status", "nicht zeigen"),
        ("text_sha256", "0" * 64),
        ("target", ["1368.00", "4700.00"]),
        ("role", "inkrafttreten"),
        ("changes", lambda old: [{**old[0], "field": "remarks"}, *old[1:]]),
        ("segments", lambda old: [{**old[0], "page": old[0]["page"] + 1}, *old[1:]]),
        ("bridges", lambda old: [{**old[0], "kind": "b"}, *old[1:]]),
        ("bridges", lambda old: []),
        ("bridges", None),
    ],
)
def test_an_answer_with_a_withdrawn_row_is_withheld(api, tmp_path, monkeypatch, withdrawal):
    """Withdrawn, or approved for something else than on the day of the run: another text, target,
    role, change, place in the commentary or bridge to its position."""
    field, value = withdrawal
    withdraw = WITHDRAWN

    def change(data):
        (row,) = [r for r in data["rows"] if r["row_id"] == withdraw]
        new = value(row[field]) if callable(value) else value
        assert new != row[field]
        row[field] = new

    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(approvals_with(tmp_path, change)))
    holding = {c for c in PRODUCT if any(ref.endswith(":" + withdraw) for ref in refs(c))}
    assert holding  # the row stands in some stored answers
    rows = {r["cell"]: r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert {c for c in PRODUCT if rows[c] == "withheld"} == holding
    assert {rows[c] for c in COMPARISON} == {"shown"}
    for cell in holding:
        run = api.get(f"/api/v1/stored-runs/{cell}").json()
        assert (run["state"], run["served"]) == ("withheld", None)


@pytest.mark.parametrize("field", ["role", "changes", "segments", "bridges"])
def test_a_row_approved_for_something_else_is_announced(api, tmp_path, monkeypatch, field):
    """Pair B, whose approvals are those of the day: a change in one of its rows shows in the list."""

    def change(data):
        (row,) = [r for r in data["rows"] if r["row_id"] == "Z26"]
        row[field] = "vorgeschichte" if field == "role" else []

    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(approvals_with(tmp_path, change)))
    rows = {r["cell"]: r for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert {(rows[c]["state"], rows[c]["approvals_changed"]) for c in PRODUCT if c not in PAIR_A} == {("withheld", True)}
    assert {rows[c]["state"] for c in PAIR_A if c in PRODUCT} == {"shown"}


@pytest.mark.parametrize("approved", [("Z03",), ("Z14",), ("Z24",), ("Z03", "Z14", "Z24")], ids="+".join)
def test_a_follow_up_approved_after_the_runs_withholds_none_and_is_announced_for_pair_a(api, tmp_path, monkeypatch, approved):
    """Z03, Z14 and Z24 stand in no stored answer: approved as «Folge» (TEST ticks), each run of
    20 December stays shown, and only pair A's runs say that their approvals changed since."""
    assert not {ref.split(":")[1] for c in PRODUCT for ref in refs(c)} & {"Z03", "Z14", "Z24"}
    granted = test_evidence_block1.with_follow_ups(*approved)
    assert {r["row_id"] for r in granted["rows"] if r.get("role") == "folge"} == set(approved)
    path = tmp_path / "approvals.json"
    path.write_text(json.dumps(granted, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(path))
    rows = {r["cell"]: r for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert {c: (rows[c]["state"], rows[c]["approvals_changed"]) for c in PRODUCT} == {
        **{c: ("shown", True) for c in ("P01", "P02", "P03", "P04")},
        **{c: ("shown", False) for c in ("P05", "P06", "P07", "P08")},
    }


def states_with(api, tmp_path, monkeypatch, approvals: dict) -> dict[str, tuple[str, bool]]:
    path = tmp_path / "approvals.json"
    path.write_text(json.dumps(approvals, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(path))
    return {r["cell"]: (r["state"], r["approvals_changed"]) for r in api.get("/api/v1/stored-runs").json()["runs"]}


@pytest.mark.parametrize("role", list(test_evidence_block1.ROLE_BOXES))
def test_the_six_sentences_of_section_2_4_approved_after_the_runs_withhold_none(api, tmp_path, monkeypatch, role):
    """The six rows stand after every row a stored run names: approved (TEST ticks) under any role,
    all twelve runs stay shown, and pair A's say that the approvals changed since."""
    offered = test_evidence_block1.OFFERED
    granted = test_evidence_block1.with_the_six({z: (role, offered[z][0]["option"]) for z in offered})
    assert {r["row_id"] for r in granted["rows"] if r["status"] == "approved"} >= set(offered)
    assert not {ref.split(":")[1] for c in PRODUCT for ref in refs(c)} & set(offered)
    assert states_with(api, tmp_path, monkeypatch, granted) == {
        **{c: ("shown", True) for c in ("P01", "P02", "P03", "P04")},
        **{c: ("shown", False) for c in ("P05", "P06", "P07", "P08", *COMPARISON)},
    }


@pytest.mark.parametrize("role", list(test_evidence_block1.ROLE_BOXES))
def test_the_eleven_sentences_of_section_2_5_approved_after_the_runs_withhold_none(api, tmp_path, monkeypatch, role):
    """The same for the eleven rows of 1368.00 and for Z18, which Erhan decided again: no stored run names one of
    them, so all twelve stay shown whatever their role."""
    offered = test_evidence_block1.OFFERED_1368
    granted = test_evidence_block1.with_the_eleven({z: (role, offered[z][0]["option"]) for z in offered})
    assert {r["row_id"] for r in granted["rows"] if r["status"] == "approved"} >= {*offered, "Z18"}
    assert not {ref.split(":")[1] for c in PRODUCT for ref in refs(c)} & {*offered, "Z18"}
    assert states_with(api, tmp_path, monkeypatch, granted) == {
        **{c: ("shown", True) for c in ("P01", "P02", "P03", "P04")},
        **{c: ("shown", False) for c in ("P05", "P06", "P07", "P08", *COMPARISON)},
    }


def test_control_the_same_rows_numbered_in_reading_order_withhold_every_product_run(api, tmp_path, monkeypatch):
    """Why the declared rows are appended: a stored run names its rows by ID. Numbered among the others,
    with nothing else changed, they move every row behind them and no product run is shown."""
    offered = test_evidence_block1.OFFERED
    granted = test_evidence_block1.with_the_six({z: ("vorgeschichte", offered[z][0]["option"]) for z in offered})
    begins = {r["row_id"]: r["segments"][0] for r in test_evidence_block1.STATE["rows"]}

    def reading_order(row: dict) -> tuple:
        first = begins[row["row_id"]]
        return granted["targets"].index(row["target"]), first["page"], evidence_answer._order(first["passage_id"]), first["start"]

    in_order = sorted(granted["rows"], key=reading_order)
    appended = {*offered, *test_evidence_block1.ELEVEN}
    assert [r["row_id"] for r in in_order if r["row_id"] not in appended] == [f"Z{n:02d}" for n in range(1, 37)]
    renumbered = {**granted, "rows": [{**r, "row_id": f"Z{n:02d}"} for n, r in enumerate(in_order, start=1)]}
    states = states_with(api, tmp_path, monkeypatch, renumbered)
    assert {c for c, (state, _) in states.items() if state == "withheld"} == set(PRODUCT)
    assert {states[c] for c in COMPARISON} == {("shown", False)}


def test_the_sheet_id_inside_a_reference_does_not_decide(api):
    """The stored cards name block1-edc1f020a919, the file in effect block1-a1acbf5c462f: by row id
    and by what it approves (the sheet apart) every row still holds."""
    assert {ref.split(":")[0] for c in PRODUCT for ref in refs(c)} == {"block1-edc1f020a919"}
    assert json.loads(TODAY.read_text(encoding="utf-8"))["sheet"] == "block1-a1acbf5c462f"
    assert {r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]} == {"shown"}


@pytest.mark.parametrize(
    "broken",
    [
        lambda d: d.update(comparison_key="0" * 64),
        lambda d: d.update(schema="approvals/0"),
        lambda d: d.update(rows="none"),
    ],
)
def test_an_approvals_file_that_grants_nothing_withholds_every_product_answer(api, tmp_path, monkeypatch, broken):
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(approvals_with(tmp_path, broken)))
    rows = {r["cell"]: r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert {rows[c] for c in PRODUCT} == {"withheld"} and {rows[c] for c in COMPARISON} == {"shown"}
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(tmp_path / "missing.json"))
    rows = {r["cell"]: r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]}
    assert {rows[c] for c in PRODUCT} == {"withheld"}


# --------------------------------------------------------------------------------------------- #
# No model, no store
# --------------------------------------------------------------------------------------------- #


def test_with_every_model_entry_point_failing_all_twelve_open(api, no_model, tmp_path):
    assert {r["state"] for r in api.get("/api/v1/stored-runs").json()["runs"]} == {"shown"}
    for cell in CELLS:
        response = api.get(f"/api/v1/stored-runs/{cell}")
        assert response.status_code == 200 and response.json()["state"] == "shown", cell
    assert not (tmp_path / "runs").exists() and not (tmp_path / "books").exists()  # no cost book


@pytest.mark.parametrize("store", ["none", "empty"])
def test_a_stored_run_does_not_depend_on_the_store(api, tmp_path, monkeypatch, store):
    if store == "empty":
        monkeypatch.setenv("TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{tmp_path / 'store.db'}")
    for cell in CELLS:
        assert api.get(f"/api/v1/stored-runs/{cell}").json()["state"] == "shown"
    assert not (tmp_path / "store.db").exists()  # not even opened


def test_a_fresh_run_carries_neither_replay_nor_mock():
    fields = set(analyst_api.AgentRunResponse.model_fields)
    assert not fields & {"replay", "mock"}
    assert "replay" not in inspect.getsource(analyst_api._agent_run)


# --------------------------------------------------------------------------------------------- #
# The pinned files
# --------------------------------------------------------------------------------------------- #


def test_every_pinned_file_and_both_readers_hold_their_hash():
    pins = json.loads((FOLDER / "stored-runs.json").read_text(encoding="utf-8"))
    assert pins["schema"] == "stored-runs/1"
    for name, digest in pins["files"].items():
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == digest, name
    assert set(pins["readers"]) == {"tools/commentary_rag/stored_shape.py", "apps/tarifguard/lib/stored-shape.ts"}
    for name, digest in pins["readers"].items():
        assert hashlib.sha256((REPO / name).read_bytes()).hexdigest() == digest, name
    assert set(pins["cells"]) == set(CELLS)
    assert all(set(files) <= set(pins["files"]) for files in pins["cells"].values())
    assert pins == stored_runs.pinned()  # the list is what the files give


@pytest.mark.parametrize("cell", COMPARISON)
def test_a_comparison_run_is_the_response_its_record_held(cell):
    """The response the API sent, as analyst_api.AgentRunResponse reads and dumps it, with the run
    ID, model and released count the page showed on 20 December."""
    file = json.loads((FOLDER / "stored" / "runs" / f"{cell}.json").read_text(encoding="utf-8"))
    assert analyst_api.AgentRunResponse.model_validate(file).model_dump(mode="json") == file
    page = saved(cell)
    assert (file["run_id"], file["provider"]["model"], file["provider"]["route"]) == (page["run_id"], page["model"], page["route"])
    assert file["verification"]["released"] == page["released"]
    assert all("text" not in s for s in file["verification"]["not_released"])  # no withheld wording


def test_the_console_fixture_is_what_the_api_serves(api):
    """The offline console tests replay these responses (tests/mock-analyst.mjs)."""
    folder = CONSOLE_FIXTURES / "stored-runs"
    assert json.loads((folder / "list.json").read_text(encoding="utf-8")) == api.get("/api/v1/stored-runs").json()
    for cell in stored_runs.FIXTURE_CELLS:
        fixture = json.loads((folder / f"{cell}.json").read_text(encoding="utf-8"))
        assert fixture == api.get(f"/api/v1/stored-runs/{cell}").json()
