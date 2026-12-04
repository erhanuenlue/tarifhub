"""Offline regressions of the edition import's scope (issue #92, ADR-035): a job imports the
edition it was asked for, and nothing of a later one.

A temporary repository lists three editions, 1 January, 1 April and 1 July 2026
(test_change_brief.build_three: 4700.00 goes from 21.6 to 19.0 to 16.6 TP); the tariff database
holds January only, as a standalone installation starts. A job of April imports April alone,
compares it with the stored January and reads nothing of July, in the API process or in the
import's child process: no document of July, no commentary of July for an embedder. With July's
commentary missing or unreadable, April still imports. July, requested while April (listed
between the stored January and July, and permitted) is not stored yet, is refused before the
child process starts, naming April as the edition to import first, and nothing is written; April
and then July both import. A repeated job adds nothing.

The detectors are test_holdout's: its audit hook in this process and its sitecustomize hook in the
child, here labelling the July folder ``july`` and the April folder ``april`` (the positive
control: April's documents are seen read, in both processes).

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_edition_scope.py -q
"""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import date
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import edition_import
import run_question
from test_analyst_import_api import Reader, wait_for_job
from test_change_brief import APR, JAN, JUL, StandInE5, build_three
from test_holdout import _prefixes, arm, child_lines, child_watch, disarm, opened, steps_of

from tarifhub_ingest.ingestion.manifest import import_manifest
from tarifhub_ingest.storage.db import Database

LABELS = {JUL: "july", APR: "april"}


@pytest.fixture()
def three(tmp_path, monkeypatch):
    """The API over January, April and July 2026 with the tariff database holding January only
    (imported before the watch is armed); this process and the import's child process watched."""
    for name in (
        "ANTHROPIC_API_KEY",
        "ANTHROPIC_AUTH_TOKEN",
        "ANTHROPIC_BASE_URL",
        "TARIFHUB_ANALYST_PROVIDER",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TARIFHUB_EMBEDDINGS", "stub")
    root = tmp_path / "repo"
    manifest = build_three(root)
    database = root / "al.db"
    database.unlink()  # built_three imported every edition: January alone instead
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
    for name, value in (
        ("TARIFHUB_DB_URL", f"sqlite:///{database}"),
        ("TARIFHUB_ANALYST_MANIFEST", str(manifest)),
        ("TARIFHUB_ANALYST_CACHE", str(tmp_path / "cache")),
        ("TARIFHUB_ANALYST_RUNS", str(tmp_path / "runs")),
        ("TARIFHUB_ANALYST_STORE_URL", f"sqlite:///{tmp_path / 'store.db'}"),
    ):
        monkeypatch.setenv(name, value)
    e5 = StandInE5()
    monkeypatch.setattr(run_question, "_e5", lambda: e5)
    monkeypatch.setattr(run_question, "RESULTS", tmp_path / "results")
    monkeypatch.setattr(run_question, "LOCAL", tmp_path / "local")
    monkeypatch.setattr(analyst_api, "DOCUMENTS", analyst_api._Documents())
    monkeypatch.setattr(analyst_api, "_LOADED", {})
    monkeypatch.setattr(analyst_api, "_reader", Reader)
    log = child_watch(tmp_path, monkeypatch, root)
    monkeypatch.setenv("HOLDOUT_TEST_WATCH", json.dumps(_prefixes(root, LABELS)))
    arm(root, LABELS)
    yield SimpleNamespace(
        api=TestClient(analyst_api.app, raise_server_exceptions=False),
        root=root,
        manifest=manifest,
        database=database,
        child_log=log,
    )
    disarm()


def import_edition(setup: SimpleNamespace, edition: str) -> dict:
    """One import from the browser: the job of `edition`, to its end."""
    started = setup.api.post("/api/v1/imports", json={"edition": edition})
    assert started.status_code == 202, started.text
    return wait_for_job(setup.api)


def step(job: dict, name: str) -> dict:
    return next(s for s in job["steps"] if s["step"] == name)


def imported(job: dict) -> list[str]:
    """The editions the job's child process imported (or found stored), from its summary."""
    return [e["effective_date"] for e in step(job, "tariffs")["detail"]["database"]]


def stored(setup: SimpleNamespace) -> list[str]:
    return sorted(edition_import.stored_editions(f"sqlite:///{setup.database}"))


def compared(setup: SimpleNamespace) -> list[tuple[str, str]]:
    """The editions of each comparison the imports persisted."""
    listed = setup.api.get("/api/v1/comparisons").json()
    return sorted((c["from_edition"], c["to_edition"]) for c in listed)


def test_an_import_of_april_imports_april_alone_and_reads_nothing_of_july(three):
    job = import_edition(three, APR)
    log = three.child_log
    assert child_lines(log, "installed"), "the child's audit hook was not installed"
    assert opened("july") == [], "the API process read a document of July"
    assert child_lines(log, "july") == [], "the import's child process read a document of July"
    assert opened("april"), "no April document seen read here: the detector is blind"
    assert child_lines(log, "april"), "no April document seen read in the child: blind"
    assert opened("hook-error") == [] and child_lines(log, "hook-error") == []
    assert job["status"] == "done", steps_of(job)
    assert imported(job) == [APR]
    assert stored(three) == [JAN, APR]
    assert compared(three) == [(JAN, APR)]
    # a repeated job adds nothing, and still reads nothing of July
    again = import_edition(three, APR)
    assert again["status"] == "done", steps_of(again)
    added = {k: v for k, v in again["report"]["added"].items() if k != "store_import_job"}
    assert set(added.values()) == {0}
    assert opened("july") == [] and child_lines(log, "july") == []
    # July, requested, imports July alone and is compared with April
    july = import_edition(three, JUL)
    assert july["status"] == "done", steps_of(july)
    assert imported(july) == [JUL]
    assert stored(three) == [JAN, APR, JUL]
    assert compared(three) == [(JAN, APR), (APR, JUL)]


@pytest.mark.parametrize("july", ["missing", "unreadable"])
def test_april_imports_while_julys_commentary_is_missing_or_unreadable(three, july):
    body = json.loads(three.manifest.read_text(encoding="utf-8"))
    edition = next(e for e in body["editions"] if e["effective_date"] == JUL)
    entry = next(d for d in edition["documents"] if d["kind"] == "commentary_pdf")
    commentary = three.root / entry["path"]
    if july == "missing":
        commentary.unlink()
    else:  # bytes no PDF reader reads, listed with their own SHA-256
        data = b"kein PDF"
        commentary.write_bytes(data)
        entry["sha256"] = hashlib.sha256(data).hexdigest()
        three.manifest.write_text(json.dumps(body, ensure_ascii=False), encoding="utf-8")
    arm(three.root, LABELS)  # the test's own changes are not counted
    job = import_edition(three, APR)
    assert opened("july") == [], "the API process read a document of July"
    assert child_lines(three.child_log, "july") == [], "the child read a document of July"
    assert job["status"] == "done", steps_of(job)
    assert imported(job) == [APR]
    assert stored(three) == [JAN, APR]
    assert compared(three) == [(JAN, APR)]


def test_july_before_april_is_refused_before_the_child_starts_and_names_april(three):
    job = import_edition(three, JUL)
    tariffs = step(job, "tariffs")
    assert child_lines(three.child_log, "installed") == [], "a child process was started"
    assert opened("july") == [] and opened("april") == []
    assert (job["status"], tariffs["status"]) == ("failed", "failed"), steps_of(job)
    assert APR in tariffs["detail"], "the refusal does not name the edition to import first"
    assert [s["status"] for s in job["steps"][1:]] == ["pending"] * 5
    assert stored(three) == [JAN] and compared(three) == []
    # in the order it names, both import
    first = import_edition(three, APR)
    assert first["status"] == "done", steps_of(first)
    then = import_edition(three, JUL)
    assert then["status"] == "done", steps_of(then)
    assert stored(three) == [JAN, APR, JUL]
    assert compared(three) == [(JAN, APR), (APR, JUL)]


def test_a_repeated_job_of_a_stored_edition_reports_it_present_whatever_is_missing_before_it(
    three,
):
    # an installation that imported July before this change (its child imported each permitted
    # edition up to the requested one, or July came in by hand) while April is not stored: a
    # repeated July job finds July present, as before; there is no gap it could still fill
    conn = Database.from_url(f"sqlite:///{three.database}").connect()
    try:
        import_manifest(three.manifest, conn, Database.from_url(f"sqlite:///{three.database}"),
                        editions={date.fromisoformat(JUL)})
    finally:
        conn.close()
    assert stored(three) == [JAN, JUL]
    job = import_edition(three, JUL)
    assert step(job, "tariffs")["status"] == "done", steps_of(job)
    assert imported(job) == [JUL]
    assert stored(three) == [JAN, JUL]
