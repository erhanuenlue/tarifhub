"""Offline test of the edition import (edition_import.py, ADR-035): one job from a database
holding the first edition to a stored comparison with a brief per affected position, and the
same job again on unchanged files, which writes nothing.

A temporary repository holds the committed fixture workbooks of 1 January and 1 July 2026 and
generated PDFs (test_change_brief.build_repo); the database starts with January only, imported by
the real manifest import. The job runs every real step: the manifest import in a child process,
the comparison, the passage index and the store on SQLite, the brief, the section reading and the
reasons. Only the e5 model and the language model are stand-ins: the model answers with fixed
sentence numbers. Expected values come from the fixture (1368.00 from 59.4 to 64.4 TP, 4700.00
from 21.6 to 16.6 TP, 1779.00 added) and the commentary text written by the test.
"""

from __future__ import annotations

import json
import re
import sys
from dataclasses import asdict
from datetime import date
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import edition_import
import holdout
import product_index
import run_question
import section_reader
from analyst_store import Store
from test_change_brief import JAN, JUL, StandInE5, build_repo

from tarifhub_ingest.ingestion.manifest import import_manifest
from tarifhub_ingest.storage.db import Database

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]


@pytest.fixture()
def installation(tmp_path, monkeypatch):
    """A repository whose database holds January 2026 only, as the standalone starts."""
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("TARIFHUB_EMBEDDINGS", "stub")
    root = tmp_path / "repo"
    manifest = build_repo(root)
    (root / "al.db").unlink()
    start = root / "data" / "manifests" / "bag-al-start.json"
    full = json.loads(manifest.read_text(encoding="utf-8"))
    start.write_text(
        json.dumps({**full, "editions": full["editions"][:1]}, ensure_ascii=False),
        encoding="utf-8",
    )
    url = f"sqlite:///{root / 'al.db'}"
    db = Database.from_url(url)
    conn = db.connect()
    try:
        db.init_schema(conn)
        import_manifest(start, conn, db)
    finally:
        conn.close()
    monkeypatch.setenv("TARIFHUB_DB_URL", url)
    e5 = StandInE5()
    monkeypatch.setattr(run_question, "_e5", lambda: e5)
    return {
        "root": root,
        "manifest": manifest,
        "db_url": url,
        "e5": e5,
        "tmp": tmp_path,
    }


def reader(prompt: str) -> tuple[str, dict]:
    """The stand-in model: in section 2.5 the first sentence states and justifies both tax-point
    changes; elsewhere it links nothing."""
    gids = dict(
        (code, gid)
        for gid, code in re.findall(r"^(G\d+) Position (\d{4}\.\d{2})", prompt, re.M)
    )
    groups = []
    if "ABSCHNITT 2.5" in prompt:
        groups = [
            {"gruppen": [gids["1368.00"]], "aenderung": ["S1"], "grund": ["S1"]},
            {"gruppen": [gids["4700.00"]], "aenderung": ["S1"], "grund": []},
        ]
    usage = {"prompt_tokens": len(prompt.split()), "output_tokens": 20, "seconds": 0.1}
    return json.dumps({"zuordnungen": groups}), usage


def payloads(built, start: date, end: date) -> dict[str, dict]:
    return {
        p.bag_code: {
            "item": asdict(p),
            "anchors": [],
            "records": [],
            "excerpts": [],
            "from": start.isoformat(),
            "to": end.isoformat(),
        }
        for p in built.positions
    }


def run_job(env, store: Store, index) -> dict:
    job = store.start_job(JUL)
    return edition_import.run(
        job,
        date.fromisoformat(JUL),
        manifest=env["manifest"],
        db_url=env["db_url"],
        store=store,
        index=index,
        reader=reader,
        model="stand-in",
        payloads=payloads,
    )


def test_one_import_stores_every_affected_position_and_a_second_writes_nothing(
    installation,
):
    env = installation
    assert edition_import.stored_editions(env["db_url"]).keys() == {JAN}
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])
    try:
        first = run_job(env, store, index)
        assert edition_import.stored_editions(env["db_url"]).keys() == {JAN, JUL}
        added = first["added"]
        assert added["records"] > 0
        assert added["index_document"] == 2 and added["index_embedding"] > 0
        assert added["store_comparison"] == 1
        assert first["model_calls"] == added["store_model_call"] > 0

        key = first["comparison_key"]
        rows = {r["code"]: r for r in store.positions(key)}
        assert {"1368.00", "4700.00", "1779.00"} <= rows.keys()
        assert added["store_position_brief"] == len(rows)
        assert rows["1368.00"]["reason_status"] == "documented"
        # stated, no reason given: described (Erhan's decision of 2026-12-03)
        assert rows["4700.00"]["reason_status"] == "described"
        assert rows["4700.00"]["reason_counts"] == {"described": 1}
        assert rows["1779.00"]["reason_status"] == "not_found"
        brief = store.brief(key, "1368.00")
        assert brief["item"]["changes"] == [
            {"field": "tax_points", "from_value": "59.4", "to_value": "64.4"}
        ]
        change = brief["reason"]["changes"][0]
        assert (change["status"], change["linked_by"]) == ("documented", "named")
        assert change["reasons"][0]["text"].startswith(
            "Der Tarif für die Position 1368.00 wird von 59.4 TP"
        )
        assert (change["reasons"][0]["section"], change["reasons"][0]["page"]) == (
            "2.5",
            2,
        )
        coverage = {c["part"]: c["status"] for c in brief["item"]["coverage"]}
        assert coverage["reason"] == "found"

        second = run_job(env, store, index)
        assert second["comparison_key"] == key
        assert {
            k: v for k, v in second["added"].items() if k != "store_import_job"
        } == {k: 0 for k in second["added"] if k != "store_import_job"}
        assert second["model_calls"] == 0
        job = store.job(second["job_id"])
        status = {s["step"]: s["status"] for s in job["steps"]}
        assert status == {
            "tariffs": "done",
            "comparison": "done",
            "index": "done",
            "briefs": "already_present",
            "reading": "done",
            "reasons": "already_present",
        }
        reading = next(s for s in job["steps"] if s["step"] == "reading")
        assert reading["counts"]["cache_hits"] == reading["counts"]["sections"]
    finally:
        index.close()
        store.close()


def test_a_failed_reading_is_not_cached_and_its_positions_are_errors(installation):
    env = installation
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])
    try:
        job = store.start_job(JUL)
        report = edition_import.run(
            job,
            date.fromisoformat(JUL),
            manifest=env["manifest"],
            db_url=env["db_url"],
            store=store,
            index=index,
            reader=lambda prompt: (
                "kein JSON",
                {"prompt_tokens": 1, "output_tokens": 1, "seconds": 0},
            ),
            model="stand-in",
            payloads=payloads,
        )
        assert store.job(job)["status"] == "partial"
        rows = {
            r["code"]: r["reason_status"]
            for r in store.positions(report["comparison_key"])
        }
        assert set(rows.values()) == {"error"}
        assert store.counts()["section_reading"] == 0  # a failure is never cached
    finally:
        index.close()
        store.close()


def test_the_start_manifest_is_the_first_edition_of_the_manifest():
    full = json.loads((REPO / "data/manifests/bag-al.json").read_text(encoding="utf-8"))
    start = json.loads(
        (REPO / "data/manifests/bag-al-start.json").read_text(encoding="utf-8")
    )
    assert start == {**full, "editions": full["editions"][:1]}
    assert [e["effective_date"] for e in start["editions"]] == ["2026-01-01"]


def test_a_retry_after_a_failed_reading_repairs_the_comparison_and_a_third_run_writes_nothing(
    installation,
):
    # review S11: a first job whose model gives no usable answer stores every position as an
    # error; a retry with a working model must replace that comparison, not report it present
    env = installation
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])
    try:

        def broken(prompt: str) -> tuple[str, dict]:
            return "kein JSON", {"prompt_tokens": 1, "output_tokens": 1, "seconds": 0}

        job = store.start_job(JUL)
        first = edition_import.run(
            job,
            date.fromisoformat(JUL),
            manifest=env["manifest"],
            db_url=env["db_url"],
            store=store,
            index=index,
            reader=broken,
            model="stand-in",
            payloads=payloads,
        )
        key = first["comparison_key"]
        assert store.job(job)["status"] == "partial"
        assert {r["reason_status"] for r in store.positions(key)} == {"error"}

        second = run_job(env, store, index)
        assert second["comparison_key"] == key
        assert store.job(second["job_id"])["status"] == "done"
        rows = {r["code"]: r["reason_status"] for r in store.positions(key)}
        assert rows["1368.00"] == "documented" and "error" not in rows.values()

        third = run_job(env, store, index)
        assert third["model_calls"] == 0
        assert {k: v for k, v in third["added"].items() if k != "store_import_job"} == {
            k: 0 for k in third["added"] if k != "store_import_job"
        }
    finally:
        index.close()
        store.close()


def test_a_new_derivation_is_built_from_the_cached_readings_without_a_model_call(
    installation, monkeypatch
):
    # Erhan's request of 2026-12-03: version the derived results so users obtain corrected readings;
    # a re-import after the version changes builds the new comparison, reading nothing again
    env = installation
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])
    try:
        first = run_job(env, store, index)
        assert first["model_calls"] > 0
        monkeypatch.setattr(
            edition_import, "BRIEF_VERSION", edition_import.BRIEF_VERSION + 1
        )
        second = run_job(env, store, index)
        assert second["comparison_key"] != first["comparison_key"]
        assert second["model_calls"] == 0
        assert second["added"]["store_comparison"] == 1
        assert second["added"]["store_section_reading"] == 0
        stored = store.comparison(second["comparison_key"])["summary"]["derivation"]
        assert stored["brief_version"] == edition_import.BRIEF_VERSION
    finally:
        index.close()
        store.close()


# --------------------------------------------------------------------------- #
# The product's own passages (#186)
# --------------------------------------------------------------------------- #


def test_a_comparison_names_the_index_schema_it_was_built_on(installation, monkeypatch):
    """Revisions restart at 1 in a new schema, so the number alone does not tell two apart."""
    env = installation
    approved = holdout.approve(env["manifest"])
    days = (date.fromisoformat(JAN), date.fromisoformat(JUL))
    new = edition_import.comparison_key(approved, *days, 1, "stand-in")
    monkeypatch.setattr(product_index, "SCHEMA", "analyst_index")
    assert edition_import.comparison_key(approved, *days, 1, "stand-in") != new


def test_the_reading_says_which_sections_stand_under_the_refused_applications(installation, monkeypatch):
    env = installation
    chapter = section_reader.Heading(1, "2", "2. Abgelehnte Anträge")
    monkeypatch.setattr(section_reader, "headings", lambda data: [chapter])
    prompts, answer = [], reader
    monkeypatch.setitem(globals(), "reader", lambda prompt: prompts.append(prompt) or answer(prompt))
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])
    try:
        run_job(env, store, index)
    finally:
        index.close()
        store.close()
    asked = [line for prompt in prompts for line in prompt.splitlines() if line.startswith("ABSCHNITT 2.")]
    assert asked and all("«Abgelehnte Anträge: " in line for line in asked)


def test_the_reading_takes_the_sections_of_the_evaluation_parser(installation, monkeypatch):
    """The product index holds each footnote apart; the section reading moves the footnotes itself
    and needs them where the parser left them. Its sections, and with them the keys of the stored
    readings, are what the first product index gave it."""
    env = installation
    seen = []
    original = section_reader.sections

    def recorded(passages, notes):
        seen.append((list(passages), list(notes)))
        return original(passages, notes)

    monkeypatch.setattr(section_reader, "sections", recorded)
    store = Store(f"sqlite:///{env['tmp'] / 'store.db'}")
    index = product_index.open_index(f"sqlite:///{env['tmp'] / 'index.db'}", env["e5"])
    try:
        report = run_job(env, store, index)
        summary = store.comparison(report["comparison_key"])["summary"]
        assert summary["index"]["schema"] == product_index.SCHEMA
    finally:
        index.close()
        store.close()
    ((passages, _),) = seen
    built = corpus.build_corpus(
        env["manifest"],
        count_passage_tokens=lambda text: env["e5"].count(text, "passage"),
        token_budget=product_index.TOKEN_BUDGET,
        model_limit=env["e5"].limit,
        editions=[JUL],
    )
    assert passages == [p for p in built.passages if p.edition == JUL]
