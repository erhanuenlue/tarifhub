"""Offline tests of the import history's text-free rule (split/README.md, "Enforcement in the
Change Analyst": an import job holds counts, section keys and editions, no document text; issue
#103, Round 6).

A failed import job records a stable code from a fixed catalogue and safe facts (the step, the
exception's class, ISO dates, the import child's exit status), never the text of an exception, of
the child's stderr or of a document. Every public job payload (the job list, the latest job and the
job a start returns) goes through one allow-list at read time, so a job stored earlier with such
text shows none of it while the store keeps its row as it was written.

The marker JOBTEXTMARKER7Q stands for document text. It is written into two position cells of an
invented July workbook (a repeated position, which the workbook parser refuses, naming the cell's
text), into a job planted in the store as an import before this rule kept it, and into the
exceptions of a job that fails outside its steps. The probes have positive controls: the marker is
seen in the import child's stderr and in the exception a direct call of import_tariffs raises (the
job's own call passes on its code and facts alone), the planted row keeps it, and a permitted
import still shows its steps, counts and report as the store holds them.

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_import_history.py -q
"""

from __future__ import annotations

import contextlib
import io
import json
import sqlite3
import subprocess
import sys
import threading
import traceback
from pathlib import Path
from types import SimpleNamespace

import openpyxl
import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import analyst_provision
import analyst_store
import edition_import
import holdout
from test_analyst_import_api import Reader, wait_for_job
from test_analyst_import_api import api  # noqa: F401 - the API over both fixture editions
from test_change_brief import FIXTURES, JAN, JUL, WORKBOOKS, _document
from test_change_brief import env  # noqa: F401 - the shared repository fixture

from tarifhub_ingest.ingestion.manifest import import_manifest
from tarifhub_ingest.storage.db import Database

MARK = "JOBTEXTMARKER7Q"  # stands for document text: no job payload may hold it, in any case
SEALED = "2027-01-01"  # the frozen split's sealed slot: every document listed there is locked
NOT_RECORDED = (
    "Ursache nicht angezeigt: der Auftrag hat sie nicht in sicherer Form gespeichert"
)
RAW = (  # the failure text an import before this rule stored, as its child reported it
    "ImportFailed: Manifest-Import: import failed: data/raw/bag/al/2026-07-01/Liste.xlsx: "
    f"ValueError: BAG EAL 'Deutsch' sheet repeats position '4700.00 {MARK}'"
)


def marked_workbook() -> bytes:
    """July's fixture workbook with the position cells of 1000 and 4700 both reading
    '4700.00 JOBTEXTMARKER7Q': the parser refuses the repeated position, naming the cell text."""
    book = openpyxl.load_workbook(FIXTURES / WORKBOOKS[JUL])
    for row in book["Deutsch"].iter_rows():
        if len(row) > 2 and row[1].value in (1000, 4700):
            row[1].value = f"4700.00 {MARK}"
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def child_stderr(monkeypatch) -> list[str]:
    """The stderr of every import child process from now on: subprocess.run passes through and
    its result is recorded (the probe's positive control)."""
    seen: list[str] = []
    run = subprocess.run

    def recording(*args, **kwargs):
        done = run(*args, **kwargs)
        command = args[0] if args else kwargs.get("args", ())
        if any(str(part).endswith("analyst_provision.py") for part in command):
            seen.append(done.stderr or "")
        return done

    monkeypatch.setattr(edition_import.subprocess, "run", recording)
    return seen


def annotations(monkeypatch) -> list[dict]:
    """Every attribute the API gives its traces from now on (tracing itself stays off)."""
    seen: list[dict] = []
    monkeypatch.setattr(
        analyst_api.trace,
        "annotate",
        lambda current, **attributes: seen.append(attributes),
    )
    return seen


def carried(monkeypatch) -> list[Exception]:
    """Every exception edition_import.run raises from now on, re-raised as it was: what a job's
    thread carries out of its steps."""
    seen: list[Exception] = []
    run = edition_import.run

    def recording(*args, **kwargs):
        try:
            return run(*args, **kwargs)
        except Exception as exc:
            seen.append(exc)
            raise

    monkeypatch.setattr(edition_import, "run", recording)
    return seen


def rendered(exc: BaseException) -> str:
    """An exception as a log line or a trace's exception event renders it: its message and those
    of the exceptions it was raised from or during, with the traceback."""
    return "".join(traceback.format_exception(exc))


def ended(job_id: str) -> None:
    """Wait for the job's thread (named after the job): it annotates its trace after the job's
    record says the job ended."""
    for thread in threading.enumerate():
        if thread.name == job_id:
            thread.join(timeout=120)


def raw_row(store: Path, job_id: str) -> str:
    """The job's steps and report columns as the store holds them, unparsed."""
    with contextlib.closing(sqlite3.connect(store)) as conn:
        steps, report = conn.execute(
            "SELECT steps, report FROM import_job WHERE job_id = ?", (job_id,)
        ).fetchone()
    return f"{steps}\n{report}"


def holding_mark(shown: dict[str, str]) -> list[str]:
    """The names of the texts that hold the marker, in any letter case."""
    return sorted(name for name, text in shown.items() if MARK.lower() in text.lower())


@pytest.fixture()
def marked(env, tmp_path, monkeypatch):  # noqa: F811 - the fixture imported above
    """The API over test_change_brief's repository with January alone in the tariff database (as
    an installation starts) and, listed as July's workbook, one that repeats a position whose cell
    reads '4700.00 JOBTEXTMARKER7Q'."""
    root, manifest = env["root"], env["manifest"]
    database = root / "al.db"
    database.unlink()  # build_repo imported both editions: January alone instead
    body = json.loads(manifest.read_text(encoding="utf-8"))
    start = manifest.with_name("bag-al-start.json")
    first = {**body, "editions": body["editions"][:1]}
    start.write_text(json.dumps(first, ensure_ascii=False), encoding="utf-8")
    db = Database.from_url(f"sqlite:///{database}")
    conn = db.connect()
    try:
        db.init_schema(conn)
        import_manifest(start, conn, db)
    finally:
        conn.close()
    july = next(e for e in body["editions"] if e["effective_date"] == JUL)
    book = _document(root, JUL, "full_list_xlsx", WORKBOOKS[JUL], marked_workbook())
    july["documents"] = [
        book if d["kind"] == "full_list_xlsx" else d for d in july["documents"]
    ]
    manifest.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    store = tmp_path / "store.db"
    for name, value in (
        ("TARIFHUB_ANALYST_MANIFEST", str(manifest)),
        ("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache")),
        ("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs")),
        ("TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{store}"),
    ):
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_reader", Reader)
    return SimpleNamespace(
        api=TestClient(analyst_api.app),
        store=store,
        database=database,
        manifest=manifest,
    )


def test_a_failed_import_keeps_no_text_of_its_workbook_or_its_child(
    marked, monkeypatch
):
    stderr = child_stderr(monkeypatch)
    traced = annotations(monkeypatch)
    raised = carried(monkeypatch)
    started = marked.api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    job = wait_for_job(marked.api)
    ended(job["job_id"])
    listed = marked.api.get("/api/v1/imports")
    latest = marked.api.get("/api/v1/imports/latest")
    # the probe sees: the child refused the workbook and named the repeated cell's text
    assert [text for text in stderr if MARK in text], (
        "no marker in the child's stderr: blind"
    )
    shown = {
        "row": raw_row(marked.store, job["job_id"]),
        "imports": listed.text,
        "latest": latest.text,
        "started": started.text,
        "trace": json.dumps(traced, ensure_ascii=False, default=str),
    }
    assert holding_mark(shown) == []
    # the job still says which step failed and why, in safe terms
    tariffs, *later = job["steps"]
    assert (job["status"], tariffs["step"], tariffs["status"]) == (
        "failed",
        "tariffs",
        "failed",
    )
    assert tariffs["error"] == {
        "code": "manifest_import_failed",
        "exit_status": analyst_provision.EXIT_FAILED,
        "exception": "ImportFailed",
    }
    assert tariffs["detail"].startswith(
        "Manifest-Import fehlgeschlagen (Exit-Status 1)"
    )
    assert [s["status"] for s in later] == ["pending"] * 5
    assert job["report"]["error"] == {
        "code": "manifest_import_failed",
        "step": "tariffs",
    }
    assert (listed.json(), latest.json()) == ([job], job)
    traced_errors = [a.get("tarifhub.error") for a in traced if "tarifhub.error" in a]
    assert traced_errors == ["manifest_import_failed"]
    assert edition_import.stored_editions(f"sqlite:///{marked.database}").keys() == {
        JAN
    }
    # the exception the job's thread carries out of its steps holds none of the child's words
    # either: no record keeps it, but a log line or a trace's exception event would render it
    (thrown,) = raised
    assert type(thrown) is edition_import.ImportFailed
    assert MARK not in rendered(thrown), rendered(thrown)
    # the control: a direct call of import_tariffs gives its caller the end of the child's
    # stderr, and the probe sees the marker there
    with pytest.raises(edition_import.ImportFailed) as direct:
        edition_import.import_tariffs(marked.manifest, editions=[JUL])
    assert direct.value.code == "manifest_import_failed"
    assert MARK in rendered(direct.value), (
        "no marker in the direct call's exception: blind"
    )


def plant(store_url: str) -> str:
    """A failed job of July as an import before this rule kept it: the text of the exception, of
    the child's stderr and of the workbook in its failed step and its report, and the marker under
    keys the allow-list keeps as well (a label, section keys, a document's path, a count's key and
    value, a role, the comparison key). Returns its ID."""
    with analyst_store.Store(store_url) as store:
        job_id = store.start_job(JUL)
        summary = {
            "effective_date": JUL,
            "source_version": f"BAG AL {JUL}",
            "path": f"data/raw/bag/al/{JUL}/{MARK}.xlsx",
            "action": "imported",
            "already_stored": 0,
            "processed": 4,
        }
        reading = {"section": 1, "sections": 2, "current": f"{JUL}|2.1 {MARK}"}
        steps = [
            {
                "step": "tariffs",
                "label": "Tarife importieren",
                "status": "done",
                "seconds": 1.5,
                "counts": {"records_added": 4},
                "detail": {"database": [summary], "seconds": 1.2, "stderr": RAW},
            },
            {
                "step": "comparison",
                "label": f"Fassungen vergleichen {MARK}",
                "status": "done",
                "counts": {
                    "from": JAN,
                    "to": JUL,
                    "counts": {"changed": 2, MARK.lower(): 1},
                    "text_coverage": MARK,
                    "affected": 3,
                    "text_only": 0,
                },
            },
            {
                "step": "index",
                "label": "Suchindex aktualisieren",
                "status": "done",
                "counts": {
                    "published": True,
                    "revision": 1,
                    "documents": [
                        {"action": "added", "edition": JUL, "role": MARK, "passages": 2}
                    ],
                },
            },
            {
                "step": "briefs",
                "label": "Briefs erstellen",
                "status": "already_present",
                "detail": MARK,
            },
            {
                "step": "reading",
                "label": "Kommentar abschnittsweise lesen",
                "status": "failed",
                "counts": {**reading, "failed": [f"{JUL}/s2.1", f"2.1 {MARK}"]},
                "detail": RAW,
                "stderr": RAW,
            },
            {
                "step": "reasons",
                "label": "Begründungen zuordnen und speichern",
                "status": "pending",
            },
            {"step": f"stderr {MARK}", "label": RAW, "status": "failed", "detail": RAW},
        ]
        report = {
            "job_id": job_id,
            "edition": JUL,
            "before": {
                "records": 4,
                "index": {"document": 0, MARK: 1},
                "store": {"import_job": 0},
            },
            "added": {"records": 0, f"store_{MARK}": 1, "index_passage": MARK},
            "comparison_key": MARK,
            "model_calls": 0,
            "error": RAW,
            "trace": {"stderr": RAW},
        }
        store.update_job(job_id, steps, status="failed", report=report)
    return job_id


def test_a_job_stored_with_raw_text_shows_none_of_it_once_its_workbook_is_locked(
    api,  # noqa: F811 - the fixture imported above
    env,  # noqa: F811 - the fixture imported above
    tmp_path,
):
    store = tmp_path / "store.db"
    job_id = plant(f"sqlite:///{store}")
    kept = raw_row(store, job_id)
    # the corrected manifest: the workbook the job read is listed under the sealed slot, and July
    # under its own date with the fixture workbook as its replacement
    entry = _document(
        env["root"], SEALED, "full_list_xlsx", "Liste.xlsx", marked_workbook()
    )
    body = json.loads(env["manifest"].read_text(encoding="utf-8"))
    body["editions"].append({"effective_date": SEALED, "documents": [entry]})
    env["manifest"].write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    approved = holdout.approve(env["manifest"])
    assert approved.lock.protects(entry["sha256"]) and approved.lock.why(JUL) is None
    listed = api.get("/api/v1/imports")
    latest = api.get("/api/v1/imports/latest")
    assert (listed.status_code, latest.status_code) == (200, 200), latest.text
    assert holding_mark({"imports": listed.text, "latest": latest.text}) == []
    (job,) = listed.json()
    assert (job["job_id"], latest.json()) == (
        job_id,
        job,
    )  # July is permitted: still listed
    steps = {s["step"]: s for s in job["steps"]}
    assert job["status"] == "failed"
    assert steps.pop("reading") == {
        "step": "reading",
        "label": "Kommentar abschnittsweise lesen",
        "status": "failed",
        "counts": {"section": 1, "sections": 2, "failed": [f"{JUL}/s2.1"]},
        "error": {"code": "not_recorded"},
        "detail": NOT_RECORDED,
    }
    summary = {
        "effective_date": JUL,
        "source_version": f"BAG AL {JUL}",
        "action": "imported",
        "already_stored": 0,
        "processed": 4,
    }
    assert steps == {
        "tariffs": {
            "step": "tariffs",
            "label": "Tarife importieren",
            "status": "done",
            "seconds": 1.5,
            "counts": {"records_added": 4},
            "detail": {"database": [summary], "seconds": 1.2},
        },
        "comparison": {
            "step": "comparison",
            "label": "Fassungen vergleichen",
            "status": "done",
            "counts": {
                "from": JAN,
                "to": JUL,
                "counts": {"changed": 2},
                "affected": 3,
                "text_only": 0,
            },
        },
        "index": {
            "step": "index",
            "label": "Suchindex aktualisieren",
            "status": "done",
            "counts": {
                "published": True,
                "revision": 1,
                "documents": [{"action": "added", "edition": JUL, "passages": 2}],
            },
        },
        "briefs": {
            "step": "briefs",
            "label": "Briefs erstellen",
            "status": "already_present",
        },
        "reasons": {
            "step": "reasons",
            "label": "Begründungen zuordnen und speichern",
            "status": "pending",
        },
    }
    assert job["report"] == {
        "job_id": job_id,
        "edition": JUL,
        "before": {"records": 4, "index": {"document": 0}, "store": {"import_job": 0}},
        "added": {"records": 0},
        "model_calls": 0,
        "error": {"code": "not_recorded", "step": "reading"},
    }
    assert raw_row(store, job_id) == kept and MARK in kept  # the store is not rewritten


def test_a_permitted_import_still_shows_its_steps_counts_and_report(api, tmp_path):  # noqa: F811
    jobs = []
    for _ in range(
        2
    ):  # the second finds the comparison stored: its briefs step names the key
        started = api.post("/api/v1/imports", json={"edition": JUL})
        assert started.status_code == 202, started.text
        jobs.append(wait_for_job(api))
    with analyst_store.Store(f"sqlite:///{tmp_path / 'store.db'}") as store:
        stored = [store.job(job["job_id"]) for job in jobs]
    shown = ("step", "label", "status", "seconds", "counts")
    for job, kept in zip(jobs, stored, strict=True):
        assert job["status"] == kept["status"] == "done", job["steps"]
        assert [{k: s.get(k) for k in shown} for s in job["steps"]] == [
            {k: s.get(k) for k in shown} for s in kept["steps"]
        ]
        assert job["report"] == kept["report"]
        tariffs = job["steps"][0]
        assert [e["effective_date"] for e in tariffs["detail"]["database"]] == [JUL]
        # the details as stored, less what names a document or can hold free text: the child's
        # summary without its path (the control: the store keeps it), no list of problems
        summary = kept["steps"][0]["detail"]
        assert all("path" in e for e in summary["database"])
        assert tariffs["detail"] == {
            **summary,
            "database": [
                {k: v for k, v in e.items() if k != "path"} for e in summary["database"]
            ],
        }
        assert (type(kept["steps"][4]["detail"]), "detail" in job["steps"][4]) == (
            list,
            False,
        )
    briefs = jobs[1]["steps"][3]
    assert (briefs["status"], briefs["detail"]) == (
        "already_present",
        jobs[1]["report"]["comparison_key"],
    )
    assert api.get("/api/v1/imports").json() == jobs[::-1]


class Uncountable:
    """A passage index whose counts fail with text the job must not keep: the job fails before
    its first step, outside the part of edition_import.run that records a failure."""

    def counts(self) -> dict:
        """Fails, naming the marker."""
        raise RuntimeError(f"index table unreadable near {MARK}")

    def close(self) -> None:
        """Nothing to close."""


def unready():
    """The e5 model, not ready: fails, naming the marker, before the job starts."""
    raise RuntimeError(f"e5 cache unreadable at /models/{MARK}")


@pytest.mark.parametrize(
    ("where", "code"),
    [
        pytest.param("embedder", "setup_failed", id="before-the-job-starts"),
        pytest.param("index-counts", "internal_error", id="before-its-first-step"),
    ],
)
def test_a_job_failing_outside_its_steps_keeps_no_text_of_the_exception(
    api,  # noqa: F811 - the fixture imported above
    tmp_path,
    monkeypatch,
    where,
    code,
):
    if where == "embedder":
        monkeypatch.setattr(analyst_api, "_embedder", unready)
    else:
        monkeypatch.setattr(analyst_api, "_open_index", lambda e5: Uncountable())
    traced = annotations(monkeypatch)
    started = api.post("/api/v1/imports", json={"edition": JUL})
    assert started.status_code == 202, started.text
    job = wait_for_job(api)
    ended(job["job_id"])
    shown = {
        "row": raw_row(tmp_path / "store.db", job["job_id"]),
        "imports": api.get("/api/v1/imports").text,
        "latest": api.get("/api/v1/imports/latest").text,
        "trace": json.dumps(traced, ensure_ascii=False, default=str),
    }
    assert holding_mark(shown) == []
    assert (job["status"], job["steps"]) == ("failed", [])
    assert job["report"] == {"error": {"code": code, "step": None}}
    traced_errors = [
        (a.get("tarifhub.error"), a.get("tarifhub.error_class"))
        for a in traced
        if "tarifhub.error" in a
    ]
    assert traced_errors == [(code, "RuntimeError")]
