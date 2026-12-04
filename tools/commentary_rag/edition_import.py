"""The Change Analyst's edition import (ADR-035, proposed): one browser action brings an approved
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
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import time
from collections import Counter
from collections.abc import Callable, Collection
from contextlib import nullcontext
from dataclasses import asdict
from datetime import date
from pathlib import Path

import change_brief
import corpus
import holdout
import product_index
import section_reader
from analyst_store import Store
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
BRIEF_VERSION = 3


class ImportFailed(RuntimeError):
    """A step failed; the job's record says which and why."""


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


def import_tariffs(
    manifest: Path | holdout.Approved, editions: Collection[str] | None = None
) -> dict:
    """Step 1 in a child process: the manifest import with no API key and the stub embedder,
    so no AI step can run on the value path. ``editions`` (ISO dates), when given, are the only
    editions read and imported (run passes the requested edition alone); an empty selection
    fails instead of falling back to the whole manifest. An approved manifest (holdout.Approved)
    goes to the child with its SHA-256 (--manifest-sha256): the child reads the manifest again
    and refuses other bytes before it reads any document. Returns its summary per edition."""
    if editions is not None and not editions:
        raise ImportFailed("Manifest-Import: keine Fassung zugelassen")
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
        raise ImportFailed(f"Manifest-Import: {done.stderr.strip()[-600:]}")
    return json.loads(done.stdout.strip().splitlines()[-1])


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
    """What a stored comparison depends on: both editions' documents, the index revision, the
    reading model, the prompt version and the brief version. A change to how briefs or reasons
    are built raises BRIEF_VERSION (or section_reader.PROMPT_VERSION); an edit that changes
    neither, such as a comment, keeps the stored comparison. The documents are those of the
    job's approved manifest (holdout.Approved): its one parse, never the file read again."""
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
        "index_revision": revision,
        "model": model,
        "prompt_version": section_reader.PROMPT_VERSION,
        "brief_version": BRIEF_VERSION,
    }
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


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
        raise ImportFailed(
            f"Fassung {skipped[0]} zuerst importieren: sie liegt vor {day} und ist nicht "
            "gespeichert"
        )


def _label(start: date, end: date) -> str:
    return f"zwischen {change_brief.long_date(start)} und {change_brief.long_date(end)}"


def _reason_block(items: list[section_reader.ChangeReason]) -> dict:
    """The reading of one position: per change its roles and status, and the position's
    status and counts (section_reader.position_summary)."""
    summary = section_reader.position_summary(items)
    return {
        "status": summary["status"],
        "counts": summary["counts"],
        "changes": [asdict(item) for item in items],
        "brief_version": BRIEF_VERSION,
    }


def complete(summary: dict) -> bool:
    """A stored comparison whose every section was read (none failed)."""
    readings = (summary.get("reading") or {}).get("readings") or []
    return all(r.get("status") == "read" for r in readings)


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
) -> dict:
    """Run one import job to its end; returns its report (also stored with the job).

    ``index`` is the product passage index, ``reader`` the model call of section_reader,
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
        locked = split_lock.why(edition.isoformat())
        if locked is not None:
            raise ImportFailed(f"Fassung gesperrt: {locked}")
        listed = [e.effective_date.isoformat() for e in approved.manifest.editions]
        _refuse_skipped(edition, split_lock.permitted(listed), stored_editions(db_url))
        started = time.perf_counter()
        step("tariffs", "running")
        tariffs = import_tariffs(approved, editions=[edition.isoformat()])
        stored = stored_editions(db_url)
        dates = sorted(date.fromisoformat(d) for d in stored)
        if edition not in dates:
            raise ImportFailed(
                f"die Fassung {edition} ist nach dem Import nicht gespeichert"
            )
        earlier = [d for d in dates if d < edition]
        if not earlier:
            raise ImportFailed(
                f"vor {edition} ist keine Fassung gespeichert: nichts zu vergleichen"
            )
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
        locked = split_lock.refusal(listed, start.isoformat(), edition.isoformat())
        if locked is not None:  # it would start at, or pass, an edition stored before the lock
            raise ImportFailed(f"Fassung gesperrt: {locked}")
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

        key = comparison_key(approved, start, edition, revision, model)
        stored = store.comparison(key)
        # a comparison whose section reading failed is incomplete: a retry builds it again and
        # replaces it; a complete one is never written twice
        exists = stored is not None and complete(stored["summary"])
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
                detail="die Fassung hat keinen Kommentar",
                counts={"sections": 0},
            )
        else:
            pdf, document = found
            passages = [
                {**p, "passage_id": product_index.passage_id(p["locator"])}
                for p in index.passages(revision, permitted=split_lock.permits)
                if p["document_sha256"] == document.sha256
            ]
            as_corpus = [
                corpus.Passage(
                    passage_id=p["passage_id"],
                    edition=p["edition"],
                    document_sha256=p["document_sha256"],
                    source_url=p["source_url"],
                    page=p["page"],
                    page_label=p["page_label"],
                    section=p["section"],
                    section_title=p["section_title"],
                    text=p["text"],
                    text_sha256="",
                    tokens=0,
                    split="",
                )
                for p in sorted(passages, key=lambda p: _order(p["passage_id"]))
            ]
            notes = section_reader.footnotes(pdf)
            sections, problems = section_reader.sections(as_corpus, notes)
            offered = section_reader.candidates(sections, groups)
            hits = 0
            for n, section in enumerate(sections, start=1):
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
            failed = [r.section for r in readings if r.status != "read"]
            step(
                "reading",
                "done" if not failed else "partial",
                seconds=round(time.perf_counter() - started, 1),
                counts={
                    "sections": len(sections),
                    "cache_hits": hits,
                    "model_calls": len(sections) - hits,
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
        else:
            linked = section_reader.reasons(groups, sections, readings)
            briefs = []
            by_code = payloads(built, start, edition)
            for item in built.positions:
                items = linked.get(item.bag_code, [])
                block = _reason_block(items)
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
                    "prompt_version": section_reader.PROMPT_VERSION,
                    "model": model,
                },
                "index": {
                    "revision": revision,
                    "coverage": indexed["coverage"],
                    "not_indexed": indexed["not_indexed"],
                },
                "reading": {
                    "model": model,
                    "prompt_version": section_reader.PROMPT_VERSION,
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
        status = "done" if all(r.status == "read" for r in readings) else "partial"
        store.update_job(job_id, steps, status=status, report=report)
        return report
    except Exception as exc:
        entry = next(s for s in steps if s["step"] == current)
        entry.update(status="failed", detail=f"{type(exc).__name__}: {str(exc)[:800]}")
        report["error"] = entry["detail"]
        store.update_job(job_id, steps, status="failed", report=report)
        raise


def _order(passage_id: str) -> tuple:
    """Page order of a passage ID (edition/pN/sX/k)."""
    _, page, _, piece = passage_id.split("/")
    return int(page[1:]), int(piece)
