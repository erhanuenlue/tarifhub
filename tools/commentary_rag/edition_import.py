"""The Change Analyst's edition import (ADR-035, accepted): one browser action brings an approved
edition into the installation, and everything after it runs by itself.

A job runs these steps in order and records each in the store, so the console can follow it:

1. **Tarife**: the requested edition through the normal manifest import (ADR-021), in a child
   process without an API key and with the stub embedder, exactly as provisioning imports the
   first edition; the child reads the manifest the job approved (by its SHA-256) or nothing. An
   edition already stored is reported as present and nothing is written. An edition the manifest
   lists between the latest stored one and the requested one that is not stored yet fails the
   job before the child starts, named as the edition to import first (issue #92).
2. **Vergleich**: the deterministic comparison of the previous edition with the new one
   (ADR-023/024): every position whose compared fields changed, every added and removed position
   and every position with a changed workbook text.
3. **Suchindex**: the commentaries of the stored editions into the revision-aware passage index
   (ADR-031, product schema; product_index.py). Unchanged files publish no revision and embed
   nothing; documents without a parser are listed with the reason.
4. **Briefs**: the deterministic brief (ADR-029) of every affected position, built once for all.
5. **Kommentar lesen**: each section of the new edition's commentary read by the local model
   (section_reader.py); a reading already stored for the same text, groups and model is reused.
6. **Begründungen**: the readings linked to every change, and each position's brief stored with
   its reason status, in one transaction under the comparison's key.

The job never computes a tariff value: values come from the comparison, quotes from the numbered
sentences of the verified commentary. Run twice on unchanged files, it adds no record, passage,
embedding, reading, model call, comparison or brief (the job's report gives the counts before and
after).

A failed job records a code of a fixed catalogue (ERRORS) and safe facts (the exception's class,
ISO dates, the child's exit status), never the text of an exception, of the child's stderr or of a
document (issue #103). Every route shows a job through one allow-list (public_job), applied at each
read: a job stored before this rule shows only what the allow-list lets out, its row unchanged.
"""

from __future__ import annotations

import hashlib
import json
import math
import os
import re
import string
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection, Sequence
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import nullcontext
from dataclasses import asdict
from datetime import date
from pathlib import Path
from typing import get_args

import change_brief
import corpus
import holdout
import import_reader
import passage_index as pi
import passage_links
import product_index
import reviewed_reader
import section_reader
from analyst_store import TABLES, Store
from tarifhub_ingest.ingestion import manifest as manifest_io
from tarifhub_ingest.ingestion.edition_comparison import compare_editions
from tarifhub_ingest.storage.db import Database
from tarifhub_ingest.storage.tariff_repository import TariffRepository

HERE = Path(__file__).resolve().parent
STEPS = (
    ("tariffs", "Tarife importieren"),
    ("comparison", "Fassungen vergleichen"),
    ("index", "Suchindex aktualisieren"),
    ("briefs", "Briefs erstellen"),
    ("reading", "Kommentar abschnittsweise lesen"),
    ("reasons", "Begründungen zuordnen und speichern"),
)


# Raised whenever the way a position's brief or its reasons are built changes (the comparison key).
# 2 (2026-12-03): roles (statement, rationale, background, validity), the designation and the
# immediate context as links, per-change status with counts, the brief's coverage left as built.
# 3 (2026-12-04): each edition's own tax-point step from the frozen records (tax_point_steps).
# 4 (2026-12-15): the product index's own passages (product_passages.py) in a new schema, whose
# revisions count from 1 again: a comparison of the first index is not served from this one.
# 5 (2026-12-18, F08 of the review of 352d7ce): the brief reads the product's passages (footnotes
# apart, headings whole) and carries a sentence over a page break (Evidence.continued); index v3.
# F09: a deadline or an evaluation period has a rule of its own in the stored reasons.
# F05: each quote carries its occurrence on its page, and its anchor the same (Anchor.occurrence).
BRIEF_VERSION = 5


# --------------------------------------------------------------------------- #
# What a job records of a failure, and what every route shows of a job (issue #103)
# --------------------------------------------------------------------------- #

# A failed job records a code of this fixed catalogue and safe facts (the exception's class, ISO
# dates, the import child's exit status), never the text of an exception, of the child's stderr
# or of a document: the workbook parser, for one, names a repeated position cell's text. A failed
# step's detail is its code's text filled with those facts.
ERRORS = {
    "edition_locked": "Fassung gesperrt: der eingefrorene Holdout sperrt die Fassung {edition}",
    "comparison_locked": (
        "Fassung gesperrt: der Vergleich vom {start} bis {end} liest eine Fassung, die der "
        "eingefrorene Holdout sperrt"
    ),
    "earlier_edition_missing": (
        "Fassung {first} zuerst importieren: sie liegt vor {edition} und ist nicht gespeichert"
    ),
    "no_edition_selected": "Manifest-Import: keine Fassung zugelassen",
    "manifest_import_failed": (
        "Manifest-Import fehlgeschlagen (Exit-Status {exit_status}); die Ursache nennt der Import "
        "an der Kommandozeile (analyst_provision.py --import-only)"
    ),
    # decided from the approved SHA-256 (import_tariffs), true whichever way the child failed; the
    # loader's own words in brackets
    "manifest_changed": (
        "Manifest-Import fehlgeschlagen: das Manifest hat sich seit der Freigabe geändert "
        "(changed since it was approved)"
    ),
    "edition_not_stored": "die Fassung {edition} ist nach dem Import nicht gespeichert",
    "nothing_to_compare": "vor {edition} ist keine Fassung gespeichert: nichts zu vergleichen",
    "tariffs_failed": "Tarife nicht importiert ({exception})",
    "comparison_failed": "Fassungen nicht verglichen ({exception})",
    "index_failed": "Suchindex nicht aktualisiert ({exception})",
    "briefs_failed": "Briefs nicht erstellt ({exception})",
    "reading_failed": "Kommentar nicht gelesen ({exception})",
    # the reviewed reader got no answer, or its limit is reached: nothing stored was touched
    "reader_unavailable": (
        "Kommentar nicht fertig gelesen: Claude hat nicht geantwortet, oder die Kostengrenze ist "
        "erreicht. Der gespeicherte Vergleich ist unverändert. Ein neuer Import liest dort weiter"
    ),
    "reasons_failed": "Begründungen nicht gespeichert ({exception})",
    "setup_failed": "Import nicht begonnen: Speicher, Suchindex oder Modell nicht bereit",
    "internal_error": "interner Fehler ausserhalb der Schritte des Imports",
    "not_recorded": (
        "Ursache nicht angezeigt: der Auftrag hat sie nicht in sicherer Form gespeichert"
    ),
}
NO_COMMENTARY = "die Fassung hat keinen Kommentar"  # the reading step's detail without one

_DROP = object()  # what the allow-list does not let out
_DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
_SHA256 = re.compile(r"[0-9a-f]{64}")
_SECTION = re.compile(r"\d{4}-\d{2}-\d{2}/s\d+(?:\.\d+)*")  # section_reader.Section.key
_CLASS = re.compile(r"[A-Za-z_][A-Za-z0-9_]{0,63}")  # an exception's class name
_SOURCE_VERSION = re.compile(r"BAG AL \d{4}-\d{2}-\d{2}")  # bag_eal.source_version_for
_INDEX_TABLES = ("document", "passage", "embedding", "revision")  # PassageIndex.counts
_STATUSES = ("pending", "running", "done", "already_present", "partial", "failed")
_LABELS = dict(STEPS)


def _integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool) and math.isfinite(value)


def _matching(pattern: re.Pattern) -> Callable[[object], bool]:
    return lambda value: isinstance(value, str) and pattern.fullmatch(value) is not None


def _among(names: Collection[str]) -> Callable[[object], bool]:
    return lambda value: isinstance(value, str) and value in names


_FACTS = {
    "edition": _matching(_DAY),
    "first": _matching(_DAY),
    "start": _matching(_DAY),
    "end": _matching(_DAY),
    "exit_status": _integer,
    "exception": _matching(_CLASS),
}
_NEEDS = {  # the facts each code's text names
    code: {name for _, name, _, _ in string.Formatter().parse(text) if name}
    for code, text in ERRORS.items()
}


def recorded_error(error: object) -> dict:
    """A recorded failure as the allow-list lets it out: its code and the facts that pass their
    check, or the code "not_recorded" when it names no code of ERRORS or lacks a fact its text
    needs (a job stored before the catalogue keeps the raw text of its exception instead)."""
    if not isinstance(error, dict) or not _among(ERRORS)(error.get("code")):
        return {"code": "not_recorded"}
    facts = {k: v for k, v in error.items() if k in _FACTS and _FACTS[k](v)}
    if not _NEEDS[error["code"]] <= facts.keys():
        return {"code": "not_recorded"}
    return {"code": error["code"], **facts}


def describe(error: object) -> str:
    """The catalogue text of a recorded failure, filled with its checked facts only."""
    safe = recorded_error(error)
    return ERRORS[safe["code"]].format_map(safe)


class ImportFailed(RuntimeError):
    """A step failed for a reason of the catalogue: its ``code`` (ERRORS) and safe ``facts`` go
    into the job's record. Its message is the code's text; only import_tariffs adds ``stderr``,
    the end of its child's stderr, for a direct caller (it can quote a document). A job passes on
    the code and the facts alone (_import_step), and no record holds a message."""

    def __init__(self, code: str, *, stderr: str = "", **facts: str | int) -> None:
        self.code, self.facts = code, facts
        said = describe({"code": code, **facts})
        super().__init__(f"{said}: {stderr}" if stderr else said)


def _failure(exc: Exception, step: str) -> dict:
    """What the job records of a failure in ``step``: an ImportFailed's code and facts, or the
    step's own code ("<step>_failed") for any other exception, each with the exception's class."""
    named = type(exc).__name__
    if isinstance(exc, ImportFailed):
        return recorded_error({**exc.facts, "code": exc.code, "exception": named})
    return recorded_error({"code": f"{step}_failed", "exception": named})


def _keep(check: Callable[[object], bool]) -> Callable[[object], object]:
    """A value that passes ``check``, unchanged."""
    return lambda value: value if check(value) else _DROP


def _optional(project: Callable[[object], object]) -> Callable[[object], object]:
    """None, or what ``project`` lets out of a value."""
    return lambda value: None if value is None else project(value)


def _fields(allowed: dict[str, Callable[[object], object]]) -> Callable[[object], object]:
    """A mapping with the ``allowed`` keys only, each value through its own rule."""

    def project(value: object) -> object:
        if not isinstance(value, dict):
            return _DROP
        kept = {k: allowed[k](v) for k, v in value.items() if k in allowed}
        return {k: v for k, v in kept.items() if v is not _DROP}

    return project


def _items(project: Callable[[object], object]) -> Callable[[object], object]:
    """A list of what ``project`` lets out of each item."""

    def keep(value: object) -> object:
        if not isinstance(value, list):
            return _DROP
        return [kept for item in value if (kept := project(item)) is not _DROP]

    return keep


def _counts(*names: str) -> Callable[[object], object]:
    """A mapping of the named counts (integers)."""
    return _fields(dict.fromkeys(names, _keep(_integer)))


_DAYS = _keep(_matching(_DAY))
_SECTION_KEY = _keep(_matching(_SECTION))
_SNAPSHOT = _fields(
    {"records": _keep(_integer), "index": _counts(*_INDEX_TABLES), "store": _counts(*TABLES)}
)
# each step's counts as run() writes them: values only of a known kind (no text)
_STEP_COUNTS = {
    "tariffs": _counts("records_added"),
    "comparison": _fields(
        {
            "from": _DAYS,
            "to": _DAYS,
            "counts": _counts("added", "removed", "changed", "unchanged"),
            "text_counts": _optional(
                _counts(
                    "positions_compared",
                    "positions_with_text_changes",
                    "positions_in_changed",
                    "cells_changed",
                )
            ),
            "text_coverage": _keep(_among(("complete", "partial", "unavailable"))),
            "affected": _keep(_integer),
            "text_only": _keep(_integer),
        }
    ),
    "index": _fields(
        {
            "published": _keep(lambda value: isinstance(value, bool)),
            "revision": _optional(_keep(_integer)),
            "embedded": _keep(_integer),
            "documents": _items(
                _fields(
                    {
                        "action": _keep(_among(get_args(pi.Action))),
                        "edition": _DAYS,
                        "role": _keep(_among(pi.ROLES)),
                        "passages": _keep(_integer),
                    }
                )
            ),
            "not_indexed": _keep(_integer),
        }
    ),
    "briefs": _counts("briefs", "positions"),
    "reading": _fields(
        {
            **dict.fromkeys(
                (
                    "section",
                    "sections",
                    "pair",  # of a section and a change, as the reviewed reader is asked
                    "pairs",
                    "cache_hits",
                    "model_calls",
                    "footnotes",
                    "groups",
                ),
                _keep(_integer),
            ),
            "current": _SECTION_KEY,
            "failed": _items(_SECTION_KEY),
        }
    ),
    "reasons": _counts("briefs_written", *section_reader.STATUSES, "mixed"),
}
# a detail other than a failure's, where it holds no text; any other is not shown
_STEP_DETAILS = {
    # the import child's summary per edition (tarifhub_ingest.cli._edition_summary) without the
    # document's path: a job names no document
    "tariffs": _fields(
        {
            "database": _items(
                _fields(
                    {
                        "effective_date": _DAYS,
                        "source_version": _keep(_matching(_SOURCE_VERSION)),
                        "action": _keep(_among(("imported", "already_present"))),
                        **dict.fromkeys(
                            (
                                "already_stored",
                                "processed",
                                "frozen",
                                "skipped_existing",
                                "flagged_for_review",
                                "parse_failures",
                            ),
                            _keep(_integer),
                        ),
                    }
                )
            ),
            "seconds": _keep(_number),
        }
    ),
    "briefs": _keep(_matching(_SHA256)),  # the key of the comparison found stored
    "reading": _keep(lambda value: value == NO_COMMENTARY),
}


def _public_step(step: object) -> dict | None:
    """One step as the routes show it: its name with the name's label, its status, its seconds
    and counts as the allow-list lets them out, and a detail only in a form that holds no text (a
    failed step's is the catalogue text of its recorded code). None for an unknown step or
    status."""
    if not isinstance(step, dict):
        return None
    name, status = step.get("step"), step.get("status")
    if not (_among(_LABELS)(name) and _among(_STATUSES)(status)):
        return None
    shown: dict = {"step": name, "label": _LABELS[name], "status": status}
    if _number(step.get("seconds")):
        shown["seconds"] = step["seconds"]
    if (counts := _STEP_COUNTS[name](step.get("counts"))) is not _DROP:
        shown["counts"] = counts
    if status == "failed":
        shown["error"] = recorded_error(step.get("error"))
        shown["detail"] = describe(shown["error"])
    elif name in _STEP_DETAILS and (detail := _STEP_DETAILS[name](step.get("detail"))) is not _DROP:
        shown["detail"] = detail
    return shown


def _report_error(error: object, steps: list[dict]) -> dict:
    """A failure as the report names it: its code and its step (None before the job's steps), or
    "not_recorded" with the failed step for a report stored before the catalogue."""
    if isinstance(error, dict) and _among(ERRORS)(error.get("code")):
        step = error.get("step")
        if step is None or _among(_LABELS)(step):
            return {"code": error["code"], "step": step}
    failed = next((s["step"] for s in steps if s["status"] == "failed"), None)
    return {"code": "not_recorded", "step": failed}


def public_job(job: dict) -> dict:
    """An import job as every route shows it (issue #103): one allow-list over its stored record,
    applied at each read, so a job stored before the error catalogue shows only what the allow-list
    lets out while its row stays as written. Only known keys survive, each with a value of its
    known kind (counts, ISO dates, section keys, the comparison's key); a step's label is its
    name's, a failed step's detail the catalogue text of its recorded code (ERRORS)."""
    steps = [shown for step in job.get("steps") or () if (shown := _public_step(step)) is not None]
    report = _fields(
        {
            "job_id": _keep(lambda value: value == job["job_id"]),
            "edition": _DAYS,
            "before": _SNAPSHOT,
            "after": _SNAPSHOT,
            "added": _counts(
                "records",
                *(f"index_{table}" for table in _INDEX_TABLES),
                *(f"store_{table}" for table in TABLES),
            ),
            "comparison_key": _keep(_matching(_SHA256)),
            "model_calls": _keep(_integer),
            "reader_cost_usd": _keep(_number),  # of an import read by the reviewed reader
            "error": lambda error: _report_error(error, steps),
        }
    )(job.get("report"))
    return {
        **{k: job[k] for k in ("job_id", "edition", "created_at", "finished_at", "status")},
        "steps": steps,
        "report": None if report is _DROP else report,
    }


def stored_editions(db_url: str) -> dict[str, int]:
    """The editions in the tariff database: effective date -> positions stored for it."""
    db = Database.from_url(db_url)
    conn = db.connect(read_only=True)
    try:
        history = manifest_io._eal_history(TariffRepository(conn, db))
    finally:
        conn.close()
    days = Counter(
        v.valid_from.isoformat() for versions in history.values() for v in versions
    )
    return dict(sorted(days.items()))


def _records(db_url: str) -> int:
    return sum(stored_editions(db_url).values())


def _unchanged(approved: holdout.Approved) -> bool:
    """Whether the manifest file still holds the approved bytes, by their SHA-256 alone (nothing
    is parsed); False when it cannot be read."""
    try:
        return hashlib.sha256(approved.path.read_bytes()).hexdigest() == approved.sha256
    except OSError:
        return False


def import_tariffs(
    manifest: Path | holdout.Approved, editions: Collection[str] | None = None
) -> dict:
    """Step 1 in a child process: the manifest import with no API key and the stub embedder,
    so no AI step can run on the value path. ``editions`` (ISO dates), when given, are the only
    editions read and imported (run passes the requested edition alone); an empty selection
    fails instead of falling back to the whole manifest. An approved manifest (holdout.Approved)
    goes to the child with its SHA-256 (--manifest-sha256): the child reads the manifest again
    and refuses other bytes before it reads any document. Returns its summary per edition.

    A failed child raises ImportFailed with its exit status and a code this process decides
    without reading the child's words: "manifest_changed" when an approved manifest's file no
    longer holds the approved bytes, "manifest_import_failed" otherwise. The end of the child's
    stderr, which can quote a document (the workbook parser names a repeated position cell's
    text), is only in the exception's message."""
    if editions is not None and not editions:
        raise ImportFailed("no_edition_selected")
    if isinstance(manifest, holdout.Approved):
        path, pinned = manifest.path, ["--manifest-sha256", manifest.sha256]
    else:
        path, pinned = manifest, []
    env = {k: v for k, v in os.environ.items() if k != "ANTHROPIC_API_KEY"}
    env["TARIFHUB_EMBEDDINGS"] = "stub"
    selected = [arg for day in sorted(editions or ()) for arg in ("--edition", day)]
    done = subprocess.run(
        [
            sys.executable,
            str(HERE / "analyst_provision.py"),
            "--import-only",
            "--manifest",
            str(path),
            *pinned,
            *selected,
        ],
        capture_output=True,
        text=True,
        env=env,
        timeout=1800,
        check=False,
    )
    if done.returncode != 0:
        changed = isinstance(manifest, holdout.Approved) and not _unchanged(manifest)
        raise ImportFailed(
            "manifest_changed" if changed else "manifest_import_failed",
            exit_status=done.returncode,
            stderr=done.stderr.strip()[-600:],
        )
    return json.loads(done.stdout.strip().splitlines()[-1])


def _import_step(approved: holdout.Approved, edition: date) -> dict:
    """Step 1 as a job runs it: import_tariffs of ``edition`` alone. A failure goes on as its
    code and facts only, raised outside the handler, so that no exception the job's thread
    carries (not even as its context) holds the child's stderr."""
    try:
        return import_tariffs(approved, editions=[edition.isoformat()])
    except ImportFailed as failed:
        refused = ImportFailed(failed.code, **failed.facts)
    raise refused


def affected(comparison) -> list[str]:
    """Every position the comparison reports as changed, added, removed or with a changed text
    (stored codes, sorted)."""
    codes = {p.tariff_code for p in comparison.changed}
    codes |= {p.tariff_code for p in comparison.added}
    codes |= {p.tariff_code for p in comparison.removed}
    codes |= {p.tariff_code for p in comparison.workbook_text.positions or ()}
    return sorted(codes)


def comparison_key(
    manifest: holdout.Approved, start: date, end: date, revision: int | None, model: str
) -> str:
    """What a stored comparison depends on: both editions' documents, the index schema and its
    revision (each schema counts its own from 1), the reading model, the prompt version and the
    brief version. A change to how briefs or reasons are built raises BRIEF_VERSION (or section_reader.PROMPT_VERSION); an edit that changes
    neither, such as a comment, keeps the stored comparison. The documents are those of the
    job's approved manifest (holdout.Approved): its one parse, never the file read again.
    A comparison read by the reviewed reader keeps the key of the default local model
    (import_reader.KEY_MODEL); who read it stands in its summary (stands)."""
    parsed = manifest.manifest
    documents = sorted(
        d.sha256
        for e in parsed.editions
        if e.effective_date in (start, end)
        for d in e.documents
    )
    body = {
        "from": start.isoformat(),
        "to": end.isoformat(),
        "documents": documents,
        "index_schema": product_index.SCHEMA,
        "index_revision": revision,
        "model": model,
        "prompt_version": section_reader.PROMPT_VERSION,
        "brief_version": BRIEF_VERSION,
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


class SourceChanged(RuntimeError):
    """A document's local file no longer holds the bytes whose SHA-256 the approved manifest pins
    (the reading step refuses it: reading_failed, with this class)."""


def _checked(path: Path, sha256: str) -> bytes:
    """The bytes of ``path``, read once and checked against ``sha256``: what the reading step
    parses is exactly these bytes, never the file opened again (SourceChanged otherwise)."""
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != sha256:
        raise SourceChanged("the commentary's bytes differ from the SHA-256 the manifest pins")
    return data


def _commentary(
    manifest: holdout.Approved, edition: date
) -> tuple[Path, manifest_io.ManifestDocument] | None:
    parsed, root = manifest.manifest, manifest.root
    for e in parsed.editions:
        if e.effective_date == edition:
            for d in e.documents:
                if d.kind == corpus.COMMENTARY_KIND:
                    return root / d.path, d
    return None


def _refuse_skipped(edition: date, permitted: Collection[str], stored: Collection[str]) -> None:
    """Fail the job, before its child process starts (so nothing is written), when its edition
    would skip one: a permitted edition the manifest lists after the latest edition stored
    before ``edition``, and before ``edition`` itself, that is not stored yet. The oldest such
    edition is named as the one to import first: imported later, it would come before a stored
    edition, which the manifest import refuses (issue #92: a job imports its edition alone). An
    edition already stored is never refused here: its repeated job finds it present, as before."""
    day = edition.isoformat()
    if day in stored:
        return
    latest = max((d for d in stored if d < day), default=None)
    skipped = sorted(
        d for d in permitted if d < day and d not in stored and (latest is None or d > latest)
    )
    if skipped:
        raise ImportFailed("earlier_edition_missing", first=skipped[0], edition=day)


def _label(start: date, end: date) -> str:
    return f"zwischen {change_brief.long_date(start)} und {change_brief.long_date(end)}"


def _reason_block(items: list[section_reader.ChangeReason], reviewed: bool = False) -> dict:
    """The reading of one position: per change its roles and status, and the position's
    status and counts (section_reader.position_summary); of the reviewed reader also its name."""
    summary = section_reader.position_summary(items)
    return {
        "status": summary["status"],
        "counts": summary["counts"],
        "changes": [asdict(item) for item in items],
        "brief_version": BRIEF_VERSION,
        **({"reader": import_reader.REVIEWED} if reviewed else {}),
    }


def complete(summary: dict) -> bool:
    """A stored comparison whose every section was read (none failed)."""
    readings = (summary.get("reading") or {}).get("readings") or []
    return all(r.get("status") == "read" for r in readings)


def _read_by(summary: dict) -> dict | None:
    """The reviewed reader a stored comparison names (reviewed_reader.identity); none for one of
    the local model."""
    return (summary.get("reading") or {}).get("reader")


def stands(summary: dict, chosen: import_reader.Chosen) -> bool:
    """Whether a stored comparison is the one this import would build: complete, and read by the
    reader now chosen, down to its model, settings and instructions (summary.reading.reader; none:
    the local model). Where the decision is for the reviewed reader but Claude does not answer
    here, any complete comparison stands: the local model never replaces what Claude has read."""
    if not complete(summary):
        return False
    if chosen.claude is not None:
        return _read_by(summary) == reviewed_reader.identity()
    return chosen.decision == import_reader.REVIEWED or _read_by(summary) is None


def _read_reviewed(
    pairs: Sequence[tuple[section_reader.Section, section_reader.ChangeGroup]],
    claude: reviewed_reader.Claude,
    store: Store,
    job_id: str,
    heard: Callable[[str, int], None],
) -> tuple[list[section_reader.Reading], int, int]:
    """Every pair of a section and a change, read before or read now: the readings in the order of
    ``pairs``, how many were stored and how many requests were sent. ``heard`` is told the section
    of a reading that has come and how many have. No answer, or the limit reached, ends the step
    (reader_unavailable); what has come by then is stored, so that the next import goes on there."""
    readings: dict[int, section_reader.Reading] = {}
    for n, pair in enumerate(pairs):
        cached = store.reading(reviewed_reader.cache_key(*pair))
        if cached is not None:
            readings[n] = cached
    hits, sent, missing = len(readings), 0, False
    with ThreadPoolExecutor(max_workers=import_reader.WORKERS) as pool:
        waiting = {
            pool.submit(reviewed_reader.read_pair, *pair, claude.ask): n
            for n, pair in enumerate(pairs)
            if n not in readings
        }
        try:
            for done in as_completed(waiting):
                if done.cancelled():
                    continue
                try:
                    reading = done.result()
                except reviewed_reader.Unavailable:
                    missing = True
                    for other in waiting:
                        other.cancel()
                    continue
                store.save_reading(reading, job_id)
                readings[waiting[done]] = reading
                sent += reading.review["calls"]
                heard(reading.section, len(readings))
        except BaseException:  # the job fails here: nothing more is asked
            pool.shutdown(wait=False, cancel_futures=True)
            raise
    if missing:
        raise ImportFailed("reader_unavailable")
    return [readings[n] for n in sorted(readings)], hits, sent


def run(  # noqa: PLR0913 - one job: its inputs and its six steps
    job_id: str,
    edition: date,
    *,
    manifest: Path | holdout.Approved,
    db_url: str,
    store: Store,
    index,
    reader,
    model: str,
    payloads: Callable[[change_brief.Brief, date, date], dict[str, dict]],
    e5_lock=None,
    chosen: import_reader.Chosen = import_reader.Chosen(),
) -> dict:
    """Run one import job to its end; returns its report (also stored with the job).

    ``index`` is the product passage index, ``reader`` the model call of section_reader (used
    where ``chosen`` holds no reviewed reader),
    ``payloads`` turns a built brief into one JSON payload per position (the API's anchors,
    frozen records and excerpts), and ``e5_lock`` guards the e5 tokenizer shared with the API.
    The manifest is approved once (holdout.approve: the frozen holdout's split first, then one
    read of the manifest's bytes; ``manifest`` may be such an approval already), and every step
    reads that approval: a locked edition fails the job; an edition that would skip a permitted
    one not stored yet fails it before the child process starts (_refuse_skipped); the child
    imports the requested edition alone and reads the manifest again only as the approved bytes,
    the comparison and every later step take the approved parse; only permitted editions are
    indexed; and a comparison whose span
    reaches a locked edition (one stored before the lock) fails before any of its documents is
    read.
    """
    lock = e5_lock if e5_lock is not None else nullcontext()
    steps = [{"step": k, "label": label, "status": "pending"} for k, label in STEPS]
    report: dict = {"job_id": job_id, "edition": edition.isoformat()}
    before = {
        "records": _records(db_url),
        "index": index.counts(),
        "store": store.counts(),
    }
    report["before"] = before

    def step(name: str, status: str, **fields) -> None:
        entry = next(s for s in steps if s["step"] == name)
        entry.update(status=status, **fields)
        store.update_job(job_id, steps)

    current = "tariffs"
    try:
        # the split first, then one read of the manifest, before any document is opened
        approved = manifest if isinstance(manifest, holdout.Approved) else holdout.approve(manifest)
        # bound to the manifest's entries: an edition listing a protected document is locked too
        split_lock = approved.lock
        if split_lock.why(edition.isoformat()) is not None:
            raise ImportFailed("edition_locked", edition=edition.isoformat())
        listed = [e.effective_date.isoformat() for e in approved.manifest.editions]
        _refuse_skipped(edition, split_lock.permitted(listed), stored_editions(db_url))
        started = time.perf_counter()
        step("tariffs", "running")
        tariffs = _import_step(approved, edition)
        stored = stored_editions(db_url)
        dates = sorted(date.fromisoformat(d) for d in stored)
        if edition not in dates:
            raise ImportFailed("edition_not_stored", edition=edition.isoformat())
        earlier = [d for d in dates if d < edition]
        if not earlier:
            raise ImportFailed("nothing_to_compare", edition=edition.isoformat())
        start = earlier[-1]
        step(
            "tariffs",
            "done",
            seconds=round(time.perf_counter() - started, 1),
            detail=tariffs,
            counts={"records_added": _records(db_url) - before["records"]},
        )

        current = "comparison"
        started = time.perf_counter()
        step("comparison", "running")
        if split_lock.refusal(listed, start.isoformat(), edition.isoformat()) is not None:
            # it would start at, or pass, an edition stored before the lock
            raise ImportFailed(
                "comparison_locked", start=start.isoformat(), end=edition.isoformat()
            )
        db = Database.from_url(db_url)
        conn = db.connect(read_only=True)
        try:
            comparison = compare_editions(  # the job's approved parse, not the file again
                approved.path,
                conn,
                db,
                from_date=start,
                to_date=edition,
                loaded=(approved.manifest, approved.root),
            )
        finally:
            conn.close()
        codes = affected(comparison)
        text_only = {
            p.tariff_code for p in comparison.workbook_text.positions or ()
        } - {p.tariff_code for p in comparison.changed}
        compared = {
            "from": start.isoformat(),
            "to": edition.isoformat(),
            "counts": comparison.counts,
            "text_counts": comparison.workbook_text.counts,
            "text_coverage": comparison.workbook_text.coverage,
            "affected": len(codes),
            "text_only": len(text_only),
        }
        step(
            "comparison",
            "done",
            seconds=round(time.perf_counter() - started, 1),
            counts=compared,
        )

        current = "index"
        started = time.perf_counter()
        step("index", "running")
        with lock:
            indexed = product_index.ingest(
                index, approved, list(split_lock.permitted(d.isoformat() for d in dates))
            )
        revision = indexed["report"]["revision"]
        step(
            "index",
            "done",
            seconds=round(time.perf_counter() - started, 1),
            counts={
                "published": indexed["report"]["published"],
                "revision": revision,
                "embedded": indexed["report"]["embedded"],
                "documents": [
                    {k: d[k] for k in ("action", "edition", "role", "passages")}
                    for d in indexed["report"]["documents"]
                ],
                "not_indexed": len(indexed["not_indexed"]),
            },
        )

        reviewed = chosen.claude is not None
        key = comparison_key(
            approved, start, edition, revision, import_reader.KEY_MODEL if reviewed else model
        )
        stored = store.comparison(key)
        # a comparison whose section reading failed is incomplete, and one of another reader is
        # not the one asked for: the import builds it again and replaces it; one that stands is
        # never written twice
        exists = stored is not None and stands(stored["summary"], chosen)
        repair = stored is not None and not exists
        current = "briefs"
        started = time.perf_counter()
        bags = [change_brief.bag_code(c) for c in codes]
        if exists:
            step("briefs", "already_present", counts={"briefs": 0}, detail=key)
            built = None
        else:
            step("briefs", "running", counts={"positions": len(bags)})
            with lock:
                built = change_brief.build(
                    approved, bags, start, edition, retrieve=False
                )
            step(
                "briefs",
                "done",
                seconds=round(time.perf_counter() - started, 1),
                counts={"positions": len(built.positions)},
            )

        current = "reading"
        started = time.perf_counter()
        found = _commentary(approved, edition)
        readings: list[section_reader.Reading] = []
        sections: list[section_reader.Section] = []
        problems: list[str] = []
        # the designations offer a section to a change (candidates); they must not depend on
        # whether this run built the briefs or found them stored
        designations = (
            {p.bag_code: p.designation for p in built.positions}
            if built
            else {r["code"]: r["designation"] for r in store.positions(key)}
        )
        groups = section_reader.change_groups(
            comparison, designations, change_brief.bag_code
        )
        if found is None:
            step(
                "reading",
                "done",
                detail=NO_COMMENTARY,
                counts={"sections": 0},
            )
        else:
            pdf, document = found
            indexed_document = any(
                p["document_sha256"] == document.sha256
                for p in index.passages(revision, permitted=split_lock.admits)
            )
            data = _checked(pdf, document.sha256)
            # the parser's passages, not the index's: the footnotes are still in them, and the
            # section reading moves each to its marker's section itself
            uncut = (
                index.uncut(edition.isoformat(), document, data) if indexed_document else []
            )
            notes = section_reader.footnotes(data)
            sections, problems = section_reader.sections(uncut, notes)
            sections = passage_links.sections_under_refused(sections, section_reader.headings(data))
            offered = section_reader.candidates(sections, groups)
            hits = sent = 0
            if reviewed:
                pairs = reviewed_reader.asked(groups, sections)
                step("reading", "running", counts={"pair": 0, "pairs": len(pairs)})
                readings, hits, sent = _read_reviewed(
                    pairs,
                    chosen.claude,
                    store,
                    job_id,
                    lambda section, n: step(
                        "reading",
                        "running",
                        counts={"pair": n, "pairs": len(pairs), "current": section},
                    ),
                )
            # where Claude's reading stands and Claude does not answer here, nobody reads
            unread = [] if reviewed or (exists and _read_by(stored["summary"])) else sections
            for n, section in enumerate(unread, start=1):
                asked = offered[section.key]
                key_n = section_reader.cache_key(model, section, asked)
                cached = store.reading(key_n)
                if cached is not None:
                    hits += 1
                    readings.append(cached)
                else:
                    step(
                        "reading",
                        "running",
                        counts={
                            "section": n,
                            "sections": len(sections),
                            "current": section.key,
                        },
                    )
                    reading = section_reader.read_section(
                        section,
                        asked,
                        reader,
                        model=model,
                        edition_label=_label(start, edition),
                    )
                    store.save_reading(reading, job_id)
                    readings.append(reading)
                    sent += 1
            failed = list(dict.fromkeys(r.section for r in readings if r.status != "read"))
            step(
                "reading",
                "done" if not failed else "partial",
                seconds=round(time.perf_counter() - started, 1),
                counts={
                    "sections": len(sections),
                    **({"pairs": len(pairs)} if reviewed else {}),
                    "cache_hits": hits,
                    "model_calls": sent,
                    "failed": failed,
                    "footnotes": len(notes),
                    "groups": len(groups),
                },
                detail=problems,
            )

        current = "reasons"
        started = time.perf_counter()
        if exists:
            step("reasons", "already_present", counts={"briefs_written": 0})
        elif repair and complete(stored["summary"]) and any(r.status != "read" for r in readings):
            # the other reader's comparison is whole and this one has a gap: the whole one stays
            step("reasons", "partial", counts={"briefs_written": 0})
        else:
            linked = (
                section_reader.reasons(
                    groups,
                    sections,
                    readings,
                    hold=reviewed_reader.hold,
                    role_of=reviewed_reader.roles,
                )
                if reviewed
                else section_reader.reasons(groups, sections, readings)
            )
            read_with = (
                {
                    "model": reviewed_reader.MODEL_ID,
                    "prompt_version": reviewed_reader.PROMPT_VERSION,
                }
                if reviewed
                else {"model": model, "prompt_version": section_reader.PROMPT_VERSION}
            )
            briefs = []
            by_code = payloads(built, start, edition)
            for item in built.positions:
                items = linked.get(item.bag_code, [])
                block = _reason_block(items, reviewed)
                payload = by_code[item.bag_code]
                # the deterministic brief (payload["item"]) stays as built; the reading, an AI
                # interpretation checked in code, lives apart in payload["reason"]
                payload["reason"] = block
                briefs.append(
                    {
                        "code": item.bag_code,
                        "status": item.status,
                        "reason_status": block["status"],
                        "designation": item.designation,
                        "changes": {
                            "kinds": sorted({i.kind for i in items}),
                            "counts": block["counts"],
                        },
                        "payload": payload,
                    }
                )
            counts = Counter(b["reason_status"] for b in briefs)
            by_change = Counter(i.status for items in linked.values() for i in items)
            by_group = Counter(
                i.status
                for g in groups
                for i in linked.get(g.positions[0], [])
                if i.gid == g.gid
            )
            summary = {
                **compared,
                "reasons": dict(counts),
                "reasons_by_change": dict(by_change),
                "reasons_by_group": dict(by_group),
                "derivation": {
                    "brief_version": BRIEF_VERSION,
                    "prompt_version": read_with["prompt_version"],
                    "model": read_with["model"],
                },
                "index": {
                    "schema": product_index.SCHEMA,
                    "revision": revision,
                    "coverage": indexed["coverage"],
                    "not_indexed": indexed["not_indexed"],
                },
                "reading": {
                    **read_with,
                    **({"reader": reviewed_reader.identity()} if reviewed else {}),
                    "sections": [
                        {
                            "key": s.key,
                            "title": s.title,
                            "pages": sorted({x.page for x in s.sentences}),
                            "sentences": len(s.sentences),
                        }
                        for s in sections
                    ],
                    "readings": [r.to_json() for r in readings],
                    "problems": problems,
                    "groups": [asdict(g) for g in groups],
                },
                "scope": built.scope,
                "sources": [asdict(s) for s in built.sources],
            }
            written = store.save_comparison(
                key,
                from_edition=start.isoformat(),
                to_edition=edition.isoformat(),
                job_id=job_id,
                summary=summary,
                briefs=briefs,
                replace=repair,
            )
            step(
                "reasons",
                "done",
                seconds=round(time.perf_counter() - started, 1),
                counts={
                    "briefs_written": len(briefs) if written else 0,
                    **dict(counts),
                },
            )
        report["comparison_key"] = key
        report["after"] = {
            "records": _records(db_url),
            "index": index.counts(),
            "store": store.counts(),
        }
        report["added"] = {
            "records": report["after"]["records"] - before["records"],
            **{
                f"index_{k}": report["after"]["index"][k] - before["index"][k]
                for k in before["index"]
            },
            **{
                f"store_{k}": report["after"]["store"][k] - before["store"][k]
                for k in before["store"]
            },
        }
        report["model_calls"] = len(store.calls(job_id))
        if reviewed:  # one stored row is one reading, the critic's requests among it
            report["model_calls"] = sum(s.get("counts", {}).get("model_calls", 0) for s in steps)
            report["reader_cost_usd"] = round(chosen.claude.spent_usd, 6)
        status = "done" if all(r.status == "read" for r in readings) else "partial"
        store.update_job(job_id, steps, status=status, report=report)
        return report
    except Exception as exc:
        # a code and safe facts (ERRORS), never the exception's text: it can quote a document
        error = _failure(exc, current)
        entry = next(s for s in steps if s["step"] == current)
        entry.update(status="failed", error=error, detail=describe(error))
        report["error"] = {"code": error["code"], "step": current}
        if chosen.claude is not None:  # also what a reading cost that was cut short
            report["reader_cost_usd"] = round(chosen.claude.spent_usd, 6)
        store.update_job(job_id, steps, status="failed", report=report)
        raise
