"""Provision a native Change Analyst installation (ADR-030) from public sources only.

Run it once before the API starts (docs/agents/change-analyst.md, section Start): every document
and the e5 model come from their public sources, pinned by SHA-256 or revision. Each step is checked
and idempotent, so a second run on a provisioned copy downloads nothing:

1. **Originals.** Every document of the manifest, downloaded from its BAG URL (https on
   bag.admin.ch only, redirects refused, at most 64 MB) and kept only when its SHA-256 equals the
   manifest's. Only the manifest's documents are fetched: the BAG page is never crawled, so a file
   the manifest does not pin (the sealed 2027 pre-publication among them) never enters the copy.
   The documents of an edition the frozen holdout locks (holdout.py) are neither fetched nor
   hashed nor opened; the record lists them as locked. A download that breaks off is tried again,
   three attempts in all. An original that cannot be had stops the run there, with its path,
   address, SHA-256 and the way out: a copy of the file put at that path. One may be missing: a
   handbook among the manifest's supporting documents, because the product does not read it (the
   BAG's page lists version 2.1 only, the manifest pins 2.0). The run then goes on, says so on
   stderr and in its last line, and the record lists the handbook as absent; a file of other bytes
   at its path still refuses the run (ADR-021, note of 2026-12-23).
2. **Database.** The permitted editions imported into a SQLite file by the ingestion's own
   manifest import (the deterministic path: the API key is removed, so no AI step can run).
3. **e5 model.** intfloat/multilingual-e5-large at a pinned revision into HF_HOME, only the files
   sentence-transformers loads; the cache's ``main`` points at that revision, so the API loads it
   offline by name.
4. **Record.** A JSON record of what was provisioned (hashes, revision, counts, seconds), by default
   tarifhub-analyst-provision.json in the system temp directory (``--record`` or
   TARIFHUB_ANALYST_PROVISION_RECORD names another file). Its folder is checked before step 1, so a
   run never fails after its downloads only because the record cannot be written.

The database step imports the editions of the start manifest (``--start-manifest``,
TARIFHUB_ANALYST_START_MANIFEST; the full manifest when unset) that the frozen holdout permits; a
start manifest whose every edition is locked fails the run before any document is read, instead of
falling back to the whole manifest. Both manifests are approved once before any document is read
(holdout.approve: the frozen split first, then one read of the manifest's bytes), and every step
reads those approvals. The start manifest must be a selection the full manifest permits as it is
(_start_within): each edition it imports permitted by the full manifest's lock and listed there
with each of its documents (by SHA-256) under the same date, and each of its supporting documents
listed there; otherwise the run fails before anything is fetched, opened or imported. The
installation starts with the first edition only (``data/manifests/bag-al-start.json``)
and a later one is imported from the browser (edition_import.py, ADR-035), whose job calls
``--import-only`` with the full manifest, the requested edition as ``--edition`` and, as
``--manifest-sha256``, the SHA-256 of the manifest bytes the job approved: other bytes refuse the
run before any document is read. An ``--import-only`` run reads only
editions the frozen holdout permits (holdout.py): those named with ``--edition`` (a locked one
refuses the run), or every permitted edition of the manifest when none is named. The originals of
every permitted edition are fetched here, so the API never needs the network.

``--offline`` opens no connection and fails when anything but the handbook is missing, or anything
differs: the check of a later run without network.

    python tools/commentary_rag/analyst_provision.py [--offline]
    python tools/commentary_rag/analyst_provision.py --import-only --manifest data/manifests/bag-al.json
"""

from __future__ import annotations

import argparse
import hashlib
import http.client
import json
import os
import re
import sys
import tempfile
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import holdout
from tarifhub_ingest.adapters._http import open_no_redirect
from tarifhub_ingest.cli import _edition_summary
from tarifhub_ingest.ingestion import manifest as manifest_io
from tarifhub_ingest.ingestion.manifest import import_manifest
from tarifhub_ingest.storage.db import Database

E5_MODEL = "intfloat/multilingual-e5-large"
E5_REVISION = "3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3"  # the revision every e5 result so far used
E5_FILES = [
    "config.json",
    "model.safetensors",
    "modules.json",
    "sentence_bert_config.json",
    "sentencepiece.bpe.model",
    "special_tokens_map.json",
    "tokenizer.json",
    "tokenizer_config.json",
    "1_Pooling/config.json",
]
MAX_BYTES = 64 * 1024 * 1024
ALLOWED_HOST = "bag.admin.ch"
ATTEMPTS = 3  # per original: only a download that broke off is asked for again
PAUSE_SECONDS = 2
EXIT_OK, EXIT_FAILED = 0, 1


class ProvisionError(RuntimeError):
    """A step that could not be completed; the installation is not ready."""


class _BrokenOff(Exception):
    """One attempt of a download that broke off, in words: a new attempt may succeed."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _pinned_bytes(url: str, sha256: str) -> Iterator[bytes]:
    """The bytes ``url`` answers with, in one attempt; its end without an exception means that
    they are the pinned ones. _BrokenOff when a new attempt may succeed (no connection, a timeout,
    a reset, HTTP 5xx, fewer bytes than the answer states), ProvisionError when it cannot (any
    other HTTP error, a redirect, the size limit, other bytes). No OSError of the network leaves
    it, so what a caller meets while it writes the bytes is its disk's."""
    request = urllib.request.Request(
        url, headers={"User-Agent": "tarifhub-analyst-provision"}
    )
    digest, received, stated, chunked = hashlib.sha256(), 0, None, False

    def progress() -> str:
        return f"{received}{'' if stated is None else f' of {stated}'} bytes received"

    try:
        with open_no_redirect(request, timeout=120) as response:
            # http.client's reading of Content-Length: None when chunked or not stated
            stated, chunked = response.length, response.chunked
            while chunk := response.read1(1 << 16):
                received += len(chunk)
                if received > MAX_BYTES:
                    raise ProvisionError(f"the file is larger than {MAX_BYTES} bytes")
                digest.update(chunk)
                yield chunk
    except urllib.error.HTTPError as exc:
        exc.close()
        failure = _BrokenOff if exc.code >= 500 else ProvisionError
        raise failure(f"the address answers HTTP {exc.code} {exc.reason}") from exc
    except urllib.error.URLError as exc:
        raise _BrokenOff(f"no connection ({_words(exc.reason)})") from exc
    except http.client.IncompleteRead as exc:
        raise _BrokenOff(progress()) from exc
    except OSError as exc:
        raise _BrokenOff(f"{_words(exc)}, {progress()}") from exc
    except (http.client.HTTPException, ValueError) as exc:  # a refused redirect is a ValueError
        raise ProvisionError(f"the address gives no file: {exc}") from exc
    if stated is not None and received < stated:  # http.client ends such a body without an error
        raise _BrokenOff(progress())
    if digest.hexdigest() != sha256:
        whole = chunked or stated is not None
        raise ProvisionError(
            f"the address answers with {'a complete file of other bytes' if whole else 'other bytes'}"
            f" ({received} bytes, SHA-256 {digest.hexdigest()})"
        )


def _words(error: object) -> str:
    return getattr(error, "strerror", None) or str(error) or type(error).__name__


def download(url: str, target: Path, sha256: str) -> int:
    """Fetch one original to ``target``, keep it only when its SHA-256 is the pinned one, and
    return its size. A download that breaks off is tried again from the start, ATTEMPTS times in
    all, each time into a new temporary file. ProvisionError says in words why the file cannot be
    had; ``target`` is then as it was, and nothing partial stays beside it."""
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    if parts.scheme != "https" or not (
        host == ALLOWED_HOST or host.endswith("." + ALLOWED_HOST)
    ):
        raise ProvisionError(f"refused to fetch {url!r}: only https on {ALLOWED_HOST}")
    broken = ""
    for attempt in range(ATTEMPTS):
        if attempt:
            time.sleep(PAUSE_SECONDS)
        try:
            return _fetch_once(url, target, sha256)
        except _BrokenOff as exc:
            broken = str(exc)
        except OSError as exc:
            raise ProvisionError(f"the file cannot be written: {_words(exc)}") from exc
    raise ProvisionError(
        f"the download broke off in each of {ATTEMPTS} attempts, the last time with: {broken}"
    )


def _fetch_once(url: str, target: Path, sha256: str) -> int:
    target.parent.mkdir(parents=True, exist_ok=True)
    handle, partial = tempfile.mkstemp(dir=target.parent, prefix=".partial-")
    try:
        with os.fdopen(handle, "wb") as out:
            size = sum(out.write(chunk) for chunk in _pinned_bytes(url, sha256))
        os.replace(partial, target)
    finally:
        Path(partial).unlink(missing_ok=True)
    return size


SUPPORTING = "supporting"  # the edition the record names for an undated supporting document


def originals(manifest: Path | holdout.Approved, *, offline: bool) -> list[dict]:
    """Step 1: every manifest document (each permitted edition's and the supporting ones, such as
    the handbook) present with its pinned SHA-256. The frozen holdout (holdout.py) is read before
    the manifest and bound to its entries (holdout.Lock.within): a document of an edition it locks,
    and a document it protects by its SHA-256 wherever the manifest lists it, is neither fetched
    nor hashed nor opened, only listed as locked from its manifest entry. The manifest is approved
    once (holdout.approve; ``manifest`` may be such an approval already) and read from that parse
    alone. An original that cannot be had stops the step at that file, except a handbook among the
    supporting documents with nothing at its path (manifest_io.handbook_absent): it is reported on
    stderr and listed as absent."""
    approved = manifest if isinstance(manifest, holdout.Approved) else holdout.approve(manifest)
    split_lock, parsed, root = approved.lock, approved.manifest, approved.root
    listed = [
        (e.effective_date.isoformat(), d, split_lock.reason(e.effective_date.isoformat()))
        for e in parsed.editions
        for d in e.documents
    ]
    listed += [  # undated: locked as a protected document only
        (SUPPORTING, d, "test" if split_lock.protects(d.sha256) else None)
        for d in getattr(parsed, "supporting_documents", None) or ()
    ]
    done = []
    for edition, document, locked in listed:
        action, size = "locked", None
        if locked is None:
            action, size = _on_disk(root, edition, document, offline=offline)
        done.append(
            {
                "edition": edition,
                "kind": document.kind,
                "path": document.path,
                "sha256": document.sha256,
                "bytes": size,
                "action": action,
            }
        )
    return done


def _is_pinned(path: Path, sha256: str) -> bool:
    try:
        return path.is_file() and _sha256(path) == sha256
    except OSError as exc:
        raise ProvisionError(f"the file on disk cannot be read: {_words(exc)}") from exc


def _on_disk(
    root: Path, edition: str, document: manifest_io.ManifestDocument, *, offline: bool
) -> tuple[str, int | None]:
    """One original the lock permits, at its path with its pinned SHA-256: ``present`` or
    ``downloaded``, with its size; ``absent`` for the handbook :func:`originals` goes on without."""
    path = root / document.path
    try:
        if _is_pinned(path, document.sha256):
            return "present", path.stat().st_size
        if offline:
            raise ProvisionError("--offline forbids a download")
        if not document.source_url:
            raise ProvisionError("the manifest names no source URL")
        return "downloaded", download(document.source_url, path, document.sha256)
    except ProvisionError as exc:
        about = (
            f"  path:    {document.path}\n"
            f"  address: {document.source_url or 'none'}\n"
            f"  reason:  {exc}\n"
        )
        if edition == SUPPORTING and manifest_io.handbook_absent(root, document):
            print(
                "notice: the handbook is missing, and provisioning goes on without it\n"
                f"{about}  The product does not read this file.",
                file=sys.stderr,
            )
            return "absent", None
        # a supporting handbook gets here only when something lies at its path
        handbook = edition == SUPPORTING and document.kind == "handbook_pdf"
        found = "an original is missing and cannot be had"
        if handbook or os.path.lexists(path):
            found = "what is on disk is not the pinned file or cannot be read, and was not replaced"
        way_out = "remove or replace the file" if handbook else "put a copy of the file"
        raise ProvisionError(
            f"{found}\n{about}"
            f"  SHA-256: {document.sha256}\n"
            f"  way out: {way_out} at this path and run this step again; "
            "a file with another SHA-256 is refused"
        ) from exc


def _import_editions(manifest: Path | holdout.Approved, named: list[date] | None) -> list[date]:
    """The editions a run imports: those named with --edition (every edition the manifest lists
    when none is), less those the frozen holdout locks (holdout.py, bound to the manifest's
    entries: holdout.Lock.within). A named edition the lock covers refuses the run before any
    document is read, and so does a manifest whose every edition is locked: an empty selection
    never falls back to the whole manifest. The manifest is approved once (holdout.approve;
    ``manifest`` may be such an approval already)."""
    approved = manifest if isinstance(manifest, holdout.Approved) else holdout.approve(manifest)
    split_lock = approved.lock
    if named:
        _refuse_named(split_lock, named)  # by its date, or an edition listing a protected document
        return named
    permitted = [
        e.effective_date
        for e in approved.manifest.editions
        if split_lock.reason(e.effective_date.isoformat()) is None
    ]
    if not permitted:
        raise ProvisionError(
            f"{approved.path.name}: the frozen holdout locks every edition it lists; "
            "nothing is imported"
        )
    return permitted


def _refuse_named(split_lock: holdout.Lock, named: list[date]) -> None:
    locked = [why for d in named if (why := split_lock.why(d.isoformat())) is not None]
    if locked:
        raise ProvisionError("; ".join(locked))


def _start_within(start: holdout.Approved, full: holdout.Approved, editions: list[date]) -> None:
    """Refuse a start selection the full manifest does not permit as it is, before any document
    is fetched, opened or imported. Each edition the start manifest imports (``editions``) must
    be permitted by the full manifest's lock as it binds the full manifest's entries, and listed
    there with each of its documents (by SHA-256) under the same date; each supporting document
    of the start manifest must be one the full manifest lists. On its own entries a start
    manifest could permit a date the full manifest locks (it leaves out a protected document
    listed there), or name documents the full manifest no longer lists (a stale selection)."""
    if start is full:
        return
    listed = {e.effective_date: {d.sha256 for d in e.documents} for e in full.manifest.editions}
    supporting = {d.sha256 for d in full.manifest.supporting_documents}
    problems: list[str] = []
    for edition in start.manifest.editions:
        day = edition.effective_date
        if day not in editions:
            continue  # locked by the start manifest's own entries: never read
        why = full.lock.why(day.isoformat())
        if why is not None:
            problems.append(why)
        elif day not in listed:
            problems.append(f"edition {day} is not listed in {full.path.name}")
        else:
            problems += [
                f"{d.path} is not listed in {full.path.name} under {day} with its SHA-256"
                for d in edition.documents
                if d.sha256 not in listed[day]
            ]
    problems += [
        f"{d.path} is not a supporting document of {full.path.name}"
        for d in start.manifest.supporting_documents
        if d.sha256 not in supporting
    ]
    if problems:
        raise ProvisionError(
            f"{start.path.name} is not a selection {full.path.name} permits: " + "; ".join(problems)
        )


def database(manifest: Path | holdout.Approved, editions: list[date] | None = None) -> list[dict]:
    """Step 2: the editions in the SQLite database named by TARIFHUB_DB_URL (only ``editions``
    when given: the documents of the others are not read). An approved manifest
    (holdout.Approved) is imported with its SHA-256: other bytes refuse the import before any
    document is read. An absent handbook the import went on without is reported on stderr."""
    if isinstance(manifest, holdout.Approved):
        path, pinned = manifest.path, manifest.sha256
    else:
        path, pinned = manifest, None
    os.environ.pop(
        "ANTHROPIC_API_KEY", None
    )  # the deterministic import only, no AI step
    os.environ["TARIFHUB_EMBEDDINGS"] = (
        "stub"  # record vectors as the offline import writes them
    )
    url = os.environ.get("TARIFHUB_DB_URL", "")
    if not url.startswith("sqlite:///"):
        raise ProvisionError(
            "TARIFHUB_DB_URL must name a SQLite file (sqlite:///<folder>/al.db)"
        )
    Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    db = Database.from_url(url)
    conn = db.connect()
    try:
        db.init_schema(conn)
        report = import_manifest(path, conn, db, editions=editions, manifest_sha256=pinned)
    finally:
        conn.close()
    for notice in report.notices:  # stderr: the last line of stdout is the caller's JSON
        print(notice, file=sys.stderr)
    return [_edition_summary(outcome) for outcome in report.editions]


def e5_model(*, offline: bool) -> dict:
    """Step 3: the pinned e5 revision in the Hugging Face cache, with main pointing at it.

    Online, a missing file is downloaded and main is set to the pinned revision. Offline, nothing
    is written: the files and main must already be as pinned.
    """
    from huggingface_hub import constants, hf_hub_download  # noqa: PLC0415 - the ai extra

    cache = Path(constants.HF_HUB_CACHE)
    folder = cache / ("models--" + E5_MODEL.replace("/", "--"))
    snapshot = folder / "snapshots" / E5_REVISION
    main_ref = folder / "refs" / "main"
    missing = [name for name in E5_FILES if not (snapshot / name).is_file()]
    current = (
        main_ref.read_text(encoding="utf-8").strip() if main_ref.is_file() else None
    )
    if offline:
        if missing or current != E5_REVISION:
            raise ProvisionError(
                f"e5 is not provisioned as pinned (missing {missing}, main {current!r}) "
                "and --offline forbids a download"
            )
    else:
        for name in missing:
            hf_hub_download(E5_MODEL, name, revision=E5_REVISION, cache_dir=cache)
        if current != E5_REVISION:
            main_ref.parent.mkdir(parents=True, exist_ok=True)
            main_ref.write_text(E5_REVISION, encoding="utf-8")
    return {
        "model": E5_MODEL,
        "revision": E5_REVISION,
        "files": len(E5_FILES),
        "downloaded": 0 if offline else len(missing),
        "safetensors_sha256": _sha256(snapshot / "model.safetensors"),
    }


def _sha256_argument(value: str) -> str:
    """A --manifest-sha256 value: 64 lowercase hexadecimal digits."""
    if not re.fullmatch(r"[0-9a-f]{64}", value):
        raise argparse.ArgumentTypeError("a SHA-256 of 64 lowercase hexadecimal digits")
    return value


RECORD_NAME = "tarifhub-analyst-provision.json"  # the record's default name, in the temp directory


def record_target(path: Path) -> Path:
    """The record's file, checked before step 1: its folder is created when missing and must take
    a new file, so a run never fails after its downloads only because the record cannot be
    written there."""
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".record-check-"):
            pass
    except OSError as exc:
        raise ProvisionError(
            f"the record cannot be written to {path} ({exc.strerror or exc}); name another file "
            "with --record or TARIFHUB_ANALYST_PROVISION_RECORD"
        ) from exc
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--manifest",
        type=Path,
        default=Path(
            os.environ.get(
                "TARIFHUB_ANALYST_MANIFEST",
                str(Path(__file__).resolve().parents[2] / "data/manifests/bag-al.json"),
            )
        ),
    )
    parser.add_argument(
        "--start-manifest",
        type=Path,
        default=Path(os.environ["TARIFHUB_ANALYST_START_MANIFEST"])
        if os.environ.get("TARIFHUB_ANALYST_START_MANIFEST")
        else None,
        help="the editions imported at provisioning (default: those of --manifest)",
    )
    parser.add_argument(
        "--import-only",
        action="store_true",
        help="only import the editions of --manifest into the database and print what was done",
    )
    parser.add_argument(
        "--edition",
        dest="editions",
        action="append",
        type=date.fromisoformat,
        help="with --import-only: import only this edition (repeatable); the documents of the "
        "others are not read, and an edition the frozen holdout locks is refused",
    )
    parser.add_argument(
        "--manifest-sha256",
        type=_sha256_argument,
        help="with --import-only: the SHA-256 of the manifest bytes the caller approved; other "
        "bytes refuse the run before any document is read",
    )
    parser.add_argument(
        "--offline",
        action="store_true",
        help="open no connection; fail on anything missing",
    )
    parser.add_argument(
        "--record",
        type=Path,
        default=Path(
            os.environ.get("TARIFHUB_ANALYST_PROVISION_RECORD")
            or Path(tempfile.gettempdir()) / RECORD_NAME
        ),
        help=f"the JSON record of the run (default: {RECORD_NAME} in the system temp directory)",
    )
    args = parser.parse_args(argv)
    if args.editions and not args.import_only:
        parser.error("--edition needs --import-only")
    if args.manifest_sha256 and not args.import_only:
        parser.error("--manifest-sha256 needs --import-only")
    started = time.perf_counter()
    if args.import_only:
        try:
            # one read of the manifest; with --manifest-sha256 other bytes are refused unread
            approved = holdout.approve(args.manifest, expected_sha256=args.manifest_sha256)
            imported = database(approved, _import_editions(approved, args.editions))
        except (
            ProvisionError,
            holdout.HoldoutError,
            manifest_io.ManifestError,
            OSError,
            ValueError,
        ) as exc:
            print(f"import failed: {exc}", file=sys.stderr)
            return EXIT_FAILED
        summary = {
            "database": imported,
            "seconds": round(time.perf_counter() - started, 1),
        }
        print(json.dumps(summary, ensure_ascii=False, default=str))
        return EXIT_OK
    try:
        record_target(args.record)  # before any step: never fail after the downloads
        # each manifest approved once (the holdout first, then one read of its bytes) before any
        # document is read; every step below reads these approvals
        full = holdout.approve(args.manifest)
        start = full if args.start_manifest is None else holdout.approve(args.start_manifest)
        editions = _import_editions(start, None)
        _start_within(start, full, editions)
        files = originals(full, offline=args.offline)
        model = e5_model(offline=args.offline)
        imported = database(start, editions)
    except (
        ProvisionError,
        holdout.HoldoutError,
        manifest_io.ManifestError,
        OSError,
        ValueError,
    ) as exc:
        print(f"provisioning failed: {exc}", file=sys.stderr)
        return EXIT_FAILED
    record = {
        "provisioned_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "offline": args.offline,
        "manifest": str(args.manifest),
        "manifest_sha256": full.sha256,  # the bytes approved, not the file read again
        "start_manifest": str(start.path),
        "originals": files,
        "downloaded": sum(1 for f in files if f["action"] == "downloaded"),
        "e5": model,
        "database": imported,
        "seconds": round(time.perf_counter() - started, 1),
    }
    args.record.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(record, ensure_ascii=False, default=str)
    if not args.record.exists():  # the first provisioning is kept as it was
        args.record.write_text(
            json.dumps(record, ensure_ascii=False, indent=1, default=str) + "\n",
            encoding="utf-8",
        )
    with open(args.record.with_suffix(".runs.jsonl"), "a", encoding="utf-8") as runs:
        runs.write(text + "\n")  # every run, the first included, one line each
    summary = {k: record[k] for k in ("downloaded", "seconds", "offline")}
    summary["absent"] = [f["path"] for f in files if f["action"] == "absent"]
    print(json.dumps(summary | {"e5_downloaded": model["downloaded"]}))
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
