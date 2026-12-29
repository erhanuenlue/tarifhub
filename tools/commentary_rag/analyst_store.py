"""The Change Analyst's store (ADR-035, accepted): import jobs, section readings, model calls,
and the comparisons and position briefs an import persists.

One schema, ``analyst``, in the database TARIFHUB_ANALYST_STORE_URL names (a SQLite file for a
native start and in tests; a ``postgresql://`` URL works too), through passage_index's small dialect
layer. Every row is written once under its key: a reading by its cache
key (model, prompt version, section text, groups), a comparison by its key (the documents of both
editions, the index revision, the model and the code that built it), a position brief by the
comparison and the position. A rerun therefore finds its rows and writes none. The one exception: a
comparison whose section reading failed is incomplete, and a successful retry replaces it and its
position briefs in one transaction (save_comparison with replace).
"""

from __future__ import annotations

import json
import os
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import UTC, datetime
from typing import Any

import passage_index as pi
import section_reader

SCHEMA = "analyst"
_DDL = """
CREATE TABLE IF NOT EXISTS {p}import_job (
    job_id TEXT PRIMARY KEY,
    edition TEXT NOT NULL,
    created_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    steps TEXT NOT NULL,
    report TEXT
);
CREATE TABLE IF NOT EXISTS {p}section_reading (
    cache_key TEXT PRIMARY KEY,
    section TEXT NOT NULL,
    model TEXT NOT NULL,
    prompt_version TEXT NOT NULL,
    reading TEXT NOT NULL,
    created_at TEXT NOT NULL,
    job_id TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS {p}model_call (
    call_id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    section TEXT NOT NULL,
    model TEXT NOT NULL,
    status TEXT NOT NULL,
    attempts INTEGER NOT NULL,
    prompt_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL,
    seconds REAL NOT NULL,
    cost_usd REAL NOT NULL,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS {p}comparison (
    comparison_key TEXT PRIMARY KEY,
    from_edition TEXT NOT NULL,
    to_edition TEXT NOT NULL,
    created_at TEXT NOT NULL,
    job_id TEXT NOT NULL,
    summary TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS {p}position_brief (
    comparison_key TEXT NOT NULL REFERENCES {p}comparison (comparison_key),
    code TEXT NOT NULL,
    status TEXT NOT NULL,
    reason_status TEXT NOT NULL,
    designation TEXT,
    changes TEXT NOT NULL,
    payload TEXT NOT NULL,
    PRIMARY KEY (comparison_key, code)
)
"""
TABLES = ("import_job", "section_reading", "model_call", "comparison", "position_brief")


class Busy(RuntimeError):
    """An import is running already."""


def url_from_environment() -> str | None:
    """The store's database URL: TARIFHUB_ANALYST_STORE_URL as it is (a ``sqlite:///`` file for a
    native start). None when it is unset; the API then answers 503."""
    return os.environ.get("TARIFHUB_ANALYST_STORE_URL") or None


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="microseconds")


class Store:
    """The store on one database connection (one per thread: the API opens one per use)."""

    def __init__(self, url: str) -> None:
        self._db = pi._Db(url, SCHEMA)
        try:
            with self._db.transaction():
                if self._db.kind == "postgres":
                    self._db.conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{SCHEMA}"')
                for statement in _DDL.split(";\n"):
                    self._db.execute(statement)
        except BaseException:
            self._db.close()
            raise

    def close(self) -> None:
        """Close the connection."""
        self._db.close()

    def __enter__(self) -> Store:
        return self

    def __exit__(self, *exc) -> None:
        self.close()

    # --- jobs -----------------------------------------------------------------------------

    def start_job(self, edition: str) -> str:
        """A new running job for ``edition``; refused while another one runs."""
        job_id = (
            f"imp-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"
        )
        with self._db.transaction():
            running = self._db.rows(
                "SELECT job_id FROM {p}import_job WHERE status = %s", ("running",)
            )
            if running:
                raise Busy(f"import {running[0]['job_id']} is still running")
            self._db.execute(
                "INSERT INTO {p}import_job (job_id, edition, created_at, status, steps) "
                "VALUES (%s, %s, %s, %s, %s)",
                (job_id, edition, _now(), "running", "[]"),
            )
        return job_id

    def update_job(
        self,
        job_id: str,
        steps: list[dict],
        *,
        status: str | None = None,
        report: dict | None = None,
    ) -> None:
        """Record the job's steps so far, and its end (status and report) when given."""
        with self._db.transaction():
            self._db.execute(
                "UPDATE {p}import_job SET steps = %s WHERE job_id = %s",
                (json.dumps(steps, ensure_ascii=False), job_id),
            )
            if status is not None:
                self._db.execute(
                    "UPDATE {p}import_job SET status = %s, finished_at = %s, report = %s "
                    "WHERE job_id = %s",
                    (
                        status,
                        _now(),
                        json.dumps(report or {}, ensure_ascii=False),
                        job_id,
                    ),
                )

    def interrupt_running(self) -> int:
        """Mark jobs left running by a stopped process as interrupted; returns how many."""
        with self._db.transaction():
            rows = self._db.rows(
                "SELECT job_id FROM {p}import_job WHERE status = %s", ("running",)
            )
            for row in rows:
                self._db.execute(
                    "UPDATE {p}import_job SET status = %s, finished_at = %s WHERE job_id = %s",
                    ("interrupted", _now(), row["job_id"]),
                )
        return len(rows)

    def job(self, job_id: str | None = None) -> dict | None:
        """One job (the latest when ``job_id`` is None) with its steps and report."""
        if job_id is None:
            rows = self._db.rows(
                "SELECT * FROM {p}import_job ORDER BY created_at DESC, job_id DESC LIMIT 1"
            )
        else:
            rows = self._db.rows(
                "SELECT * FROM {p}import_job WHERE job_id = %s", (job_id,)
            )
        if not rows:
            return None
        row = rows[0]
        row["steps"] = json.loads(row["steps"])
        row["report"] = json.loads(row["report"]) if row["report"] else None
        return row

    def jobs(self) -> list[dict]:
        """Every job, newest first, with its steps and report."""
        rows = self._db.rows(
            "SELECT job_id FROM {p}import_job ORDER BY created_at DESC, job_id DESC"
        )
        return [self.job(r["job_id"]) for r in rows]

    # --- readings and calls ---------------------------------------------------------------

    def reading(self, cache_key: str) -> section_reader.Reading | None:
        """A stored reading, or None."""
        rows = self._db.rows(
            "SELECT reading FROM {p}section_reading WHERE cache_key = %s", (cache_key,)
        )
        return (
            section_reader.Reading.from_json(json.loads(rows[0]["reading"]))
            if rows
            else None
        )

    def save_reading(self, reading: section_reader.Reading, job_id: str) -> None:
        """Keep a successful reading (a failed one is never cached) and book its call."""
        with self._db.transaction():
            if reading.status == "read":
                self._db.execute(
                    "INSERT INTO {p}section_reading (cache_key, section, model, prompt_version, "
                    "reading, created_at, job_id) VALUES (%s, %s, %s, %s, %s, %s, %s) "
                    "ON CONFLICT (cache_key) DO NOTHING",
                    (
                        reading.cache_key,
                        reading.section,
                        reading.model,
                        reading.prompt_version,
                        json.dumps(reading.to_json(), ensure_ascii=False),
                        _now(),
                        job_id,
                    ),
                )
            # the reviewed reader has one reading per section and change, and a price
            review = reading.review
            change = f"/{reading.offered[0]}" if review else ""
            self._db.execute(
                "INSERT INTO {p}model_call (call_id, job_id, section, model, status, attempts, "
                "prompt_tokens, output_tokens, seconds, cost_usd, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)",
                (
                    f"{job_id}/{reading.section}{change}",
                    job_id,
                    reading.section,
                    reading.model,
                    reading.status,
                    reading.attempts,
                    reading.prompt_tokens,
                    reading.output_tokens,
                    reading.seconds,
                    review["cost_usd"] if review else 0.0,  # local inference: no charge
                    _now(),
                ),
            )

    def calls(self, job_id: str | None = None) -> list[dict]:
        """The booked model calls, of one job or all."""
        if job_id is None:
            return self._db.rows(
                "SELECT * FROM {p}model_call ORDER BY created_at, call_id"
            )
        return self._db.rows(
            "SELECT * FROM {p}model_call WHERE job_id = %s ORDER BY created_at, call_id",
            (job_id,),
        )

    # --- comparisons and briefs ------------------------------------------------------------

    @contextmanager
    def snapshot(self) -> Iterator[None]:
        """Reads that belong together, all from one state of the store: a retry that replaces an
        incomplete comparison waits until they are done. Nothing is written."""
        with self._db.transaction():
            yield

    def has_comparison(self, key: str) -> bool:
        """Whether the comparison ``key`` is stored."""
        return bool(
            self._db.rows(
                "SELECT 1 AS x FROM {p}comparison WHERE comparison_key = %s", (key,)
            )
        )

    def save_comparison(  # noqa: PLR0913 - one comparison and its keyword-only parts
        self,
        key: str,
        *,
        from_edition: str,
        to_edition: str,
        job_id: str,
        summary: dict,
        briefs: list[dict],
        replace: bool = False,
    ) -> bool:
        """Store a comparison with its position briefs in one transaction; False when it was
        stored already (nothing written). With replace, an incomplete stored comparison (a
        section could not be read) is replaced in the same transaction."""
        with self._db.transaction():
            if self.has_comparison(key):
                if not replace:
                    return False
                self._db.execute(
                    "DELETE FROM {p}position_brief WHERE comparison_key = %s", (key,)
                )
                self._db.execute(
                    "DELETE FROM {p}comparison WHERE comparison_key = %s", (key,)
                )
            self._db.execute(
                "INSERT INTO {p}comparison (comparison_key, from_edition, to_edition, created_at, "
                "job_id, summary) VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    key,
                    from_edition,
                    to_edition,
                    _now(),
                    job_id,
                    json.dumps(summary, ensure_ascii=False),
                ),
            )
            self._db.executemany(
                "INSERT INTO {p}position_brief (comparison_key, code, status, reason_status, "
                "designation, changes, payload) VALUES (%s, %s, %s, %s, %s, %s, %s)",
                [
                    (
                        key,
                        b["code"],
                        b["status"],
                        b["reason_status"],
                        b.get("designation"),
                        json.dumps(b["changes"], ensure_ascii=False),
                        json.dumps(b["payload"], ensure_ascii=False, default=str),
                    )
                    for b in briefs
                ],
            )
        return True

    def comparisons(self) -> list[dict[str, Any]]:
        """Every stored comparison, newest first, with its summary."""
        rows = self._db.rows(
            "SELECT * FROM {p}comparison ORDER BY created_at DESC, comparison_key"
        )
        for row in rows:
            row["summary"] = json.loads(row["summary"])
        return rows

    def comparison(self, key: str) -> dict | None:
        """One comparison with its summary, or None."""
        rows = self._db.rows(
            "SELECT * FROM {p}comparison WHERE comparison_key = %s", (key,)
        )
        if not rows:
            return None
        rows[0]["summary"] = json.loads(rows[0]["summary"])
        return rows[0]

    def positions(self, key: str) -> list[dict]:
        """The positions of a comparison: code, status, reason status, designation, the kinds of
        its changes and their count per reason status (empty for a comparison stored before
        the counts, BRIEF_VERSION 1)."""
        rows = self._db.rows(
            "SELECT code, status, reason_status, designation, changes FROM {p}position_brief "
            "WHERE comparison_key = %s ORDER BY code",
            (key,),
        )
        for row in rows:
            changes = json.loads(row["changes"])
            if isinstance(changes, dict):
                row["changes"], row["reason_counts"] = (
                    changes["kinds"],
                    changes["counts"],
                )
            else:
                row["changes"], row["reason_counts"] = changes, {}
        return rows

    def brief(self, key: str, code: str) -> dict | None:
        """One persisted position brief, or None."""
        rows = self._db.rows(
            "SELECT payload FROM {p}position_brief WHERE comparison_key = %s AND code = %s",
            (key, code),
        )
        return json.loads(rows[0]["payload"]) if rows else None

    def briefs(self, key: str) -> dict[str, dict]:
        """Every persisted position brief of a comparison by its position, read at once."""
        rows = self._db.rows(
            "SELECT code, payload FROM {p}position_brief WHERE comparison_key = %s ORDER BY code",
            (key,),
        )
        return {row["code"]: json.loads(row["payload"]) for row in rows}

    def counts(self) -> dict[str, int]:
        """Rows per table (a rerun's proof that nothing was written twice)."""
        return {
            table: self._db.rows(f"SELECT COUNT(*) AS n FROM {{p}}{table}")[0]["n"]
            for table in TABLES
        }
