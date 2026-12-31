"""Change Analyst API (ADR-030): the change brief of ADR-029 behind a read-only HTTP API.

This is the server half of the browser journey of the CAS AI Engineering project (Zwischenbericht
1, UC1, goal Z7): a tariff catalogue user selects two editions of the BAG Analysenliste and some
positions in the TarifGuard console (both started natively, docs/agents/change-analyst.md) and
reads one brief that keeps four kinds of statement apart: the official values (the deterministic
edition comparison of ADR-023/024 over the frozen records), the official documents that state them
(amendment and full lists, checked page by page), the BAG commentary's own words, and what stays
open.

What this module adds to ``change_brief.build`` (which it calls unchanged, see ADR-029):

* one HTTP contract for the console and any other client (``GET /api/v1/brief``), with a
  ``run_id`` and the measured build time in every response, so the UI, a trace and the notebook can
  name the same run;
* drill-down anchors: for every claim of the brief the SHA-256 of the document that states it, its
  page and the words to mark on that page, so the browser can open exactly that place;
* the hash-checked originals themselves (``/api/v1/sources/{sha256}``), one page as an image with
  the marked region (``.../pages/{n}`` and ``.../pages/{n}/image``) and a workbook row with the
  stored cell text beside the value after the decimal contract (``.../cells``), all served from the
  local copy, so the journey works offline and never depends on the BAG server.

It also asks the bounded agent of ADR-026 for a fresh answer to a brief's question
(``POST /api/v1/agent-runs``): the loop of ``evidence_agent`` unchanged, booked in the product books
(never the research books in ``results/``), on the provider the installation configures: a local
model in Ollama by default (``local_provider``, no cost), Claude only with a key and a limit above
zero. That answer is generated text; the console shows it on its labelled AI surface.

Since ADR-035 (accepted) it also runs the edition import the console starts
(``POST /api/v1/imports``, edition_import.py): the manifest import of the tariff records in a child
process without an API key, the comparison, the passage index, the briefs of every affected
position and the section readings of the local model, kept in the store (analyst_store.py). The
persisted comparison and each position's brief are served read-only (``/api/v1/comparisons``), and
the agent of a persisted comparison searches the passage index (product_index.py).

What it never does: compute, round or alter a tariff value (the values come from ``build`` over
the deterministic comparison, the cell's contract value from the ingestion mapper's own
conversion), or write to the repository. Tariff records are written only by the manifest import
(ADR-021), never by this process itself. It writes rendered page images to its cache folder, one
JSON record per brief or answer and the product books to its runs folder (both configurable, both
outside the repository by default).

Run it from the repository root with the commentary environment (README, "Change Analyst API")::

    TARIFHUB_DB_URL=sqlite:///.../al.db HF_HUB_OFFLINE=1 \
      uv run --project services/ingestion --frozen --offline --extra ai --extra dev \
      uvicorn analyst_api:app --app-dir tools/commentary_rag --port 8090
"""

from __future__ import annotations

import collections
import contextlib
import contextvars
import hashlib
import io
import json
import logging
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import uuid
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, replace
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path
from typing import Annotated, Literal
from collections.abc import Callable, Iterator, Sequence
from concurrent.futures import Future
from urllib.parse import quote

import httpx
from anyio import CapacityLimiter, WouldBlock, move_on_after, to_thread
from fastapi import Body, FastAPI, Query, Request
from fastapi import Path as PathParam
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field

sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_search
import analyst_store
import analyst_trace as trace
import answer_gate
import change_brief
import claim_verifier
import edition_import
import evidence_agent
import evidence_answer
import evidence_cut
import evidence_order
import evidence_queries
import evidence_questions
import evidence_search
import generation
import holdout
import import_reader
import judged_reading
import list_check
import local_provider
import passage_links
import position_check
import position_link
import product_evidence
import product_index
import reading_notes
import retrieval
import run_progress
import run_question
import second_check
import section_reader
import shown_sentence
import stored_runs
from tarifhub_ingest.adapters import bag_eal
from tarifhub_ingest.config import get_settings
from tarifhub_ingest.embeddings import embedder
from tarifhub_ingest.ingestion import manifest as manifest_io
from tarifhub_ingest.ingestion.edition_comparison import _decimal_text
from tarifhub_ingest.mappers.tariff_mapper import _to_decimal
from tarifhub_ingest.storage.db import Database
from tarifhub_ingest.storage.tariff_repository import TariffRepository

API_VERSION = "1"
_SHA256 = re.compile(r"[0-9a-f]{64}")
_CELL_REF = re.compile(r"[A-Z]{1,3}[0-9]{1,7}")
_NUMBER = re.compile(r"\d+(?:\.\d+)?")  # the numbers of a stated "21.6 -> 16.6"
_MAX_POSITIONS = (
    10  # one brief reads every position's sheets and quotes: keep a request small
)
_MAX_PAGE = 5000
_MAX_FIND = 12  # words or phrases one highlight request may name
_MAX_OCCURRENCE = 99  # the occurrence of a quoted text a page view may ask for (F05)
_MAX_FIND_CHARS = 1200
_RENDER_DPI = 110  # readable on screen, about 0.3 MB per A4 page
_KIND_OF_CHECK = {  # a check's source -> the manifest document kind that states it
    "official_amendment": "amendment_pdf",
    "list_pdf_from": "full_list_pdf",
    "list_pdf_mid": "full_list_pdf",
    "list_pdf_to": "full_list_pdf",
    "commentary": "commentary_pdf",
}
_MEDIA = {
    "full_list_xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "full_list_pdf": "application/pdf",
    "amendment_pdf": "application/pdf",
    "commentary_pdf": "application/pdf",
}


# --------------------------------------------------------------------------- #
# Configuration: read from the environment on every call (no cache), so a test or a
# shell that starts the API sets it before the request, never before the import.
# --------------------------------------------------------------------------- #


def manifest_path() -> Path:
    """The manifest of the editions the API serves (a file in <root>/data/manifests/)."""
    default = change_brief.REPO / "data" / "manifests" / "bag-al.json"
    return Path(os.environ.get("TARIFHUB_ANALYST_MANIFEST", str(default)))


def cache_dir() -> Path:
    """Where rendered page images are kept (never inside the repository by default)."""
    default = Path(tempfile.gettempdir()) / "tarifhub-analyst-cache"
    return Path(os.environ.get("TARIFHUB_ANALYST_CACHE", str(default)))


def runs_dir() -> Path:
    """Where one JSON record per brief is written, named by its run_id."""
    default = Path(tempfile.gettempdir()) / "tarifhub-analyst-runs"
    return Path(os.environ.get("TARIFHUB_ANALYST_RUNS", str(default)))


# --------------------------------------------------------------------------- #
# The response contract
# --------------------------------------------------------------------------- #


class Problem(BaseModel):
    """An RFC 7807 problem: every refusal and error of the API has this shape."""

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    instance: str | None = None


class SourceDocument(BaseModel):
    """One manifest document the API can serve, with its role and its hash."""

    sha256: str
    kind: str
    role: str
    edition: str
    file_name: str
    bag_url: str | None
    media_type: str


class Edition(BaseModel):
    """One edition of the manifest and its documents, and whether it is in the tariff database."""

    effective_date: str
    documents: list[SourceDocument]
    stored: bool = False  # imported: its records are in the tariff database
    positions: int = 0  # records stored for this effective date


class EditionsResponse(BaseModel):
    """The editions the API serves, with the manifest's SHA-256."""

    manifest_sha256: str
    editions: list[Edition]


class Health(BaseModel):
    """Readiness: the served manifest and whether a first brief has warmed the process."""

    status: Literal["ok"]
    api_version: str
    manifest_sha256: str
    editions: list[str]
    warm: bool
    # what the settings say of the answering model, without a key and without a call: the route (null for
    # one the API does not know), the model's ID, and whether the route is set up to ask it
    route: str | None
    model: str | None
    configured: bool


class Anchor(BaseModel):
    """Where one claim of the brief can be seen in its original document.

    ``mode`` row: mark the words of ``find`` that stand on the line of the position number (a
    position sheet of the amendment or of a full list). ``mode`` text: mark the quoted text.
    ``mode`` cells: the workbook row of the position (no page).
    """

    position: str  # the BAG notation, e.g. 4700.00
    claim: (
        str  # official_amendment, list_pdf_from|mid|to, commentary, commentary_value,
    )
    #             in_force or workbook
    role: str  # official_amendment, official_list or commentary
    edition: str
    document_sha256: str
    kind: str
    page: int | None
    mode: Literal["row", "text", "cells"]
    find: list[str]
    status: str | None = None  # a check's status (confirmed, conflict, ...)
    stated: str | None = None  # what the document states, as printed
    text: str | None = None  # the quoted sentence or heading
    bag_url: str | None = (
        None  # the official BAG download, with #page=N where a page is known
    )
    # mode text: which occurrence of an equal text on the page the brief quotes, counted from 0
    # in reading order (F05 of the review of 352d7ce); None marks the first, as before
    occurrence: int | None = None


class FrozenRef(BaseModel):
    """The frozen record behind an official value: the edition it belongs to, its version and its
    record hash, as the console shows beside a frozen value (read-only, never changed here)."""

    edition: str
    version: int
    record_hash: str | None
    tax_points: str | None


class Timings(BaseModel):
    """Measured times of one brief, in milliseconds."""

    build_ms: int
    total_ms: int
    cold: bool  # the first brief of this process (the e5 model loaded during it)


class BriefResponse(BaseModel):
    """The brief of ADR-029 unchanged (``brief``), the drill-down anchors and the run's identity."""

    run_id: str
    created_at: str
    api_version: str
    request: dict
    timings: Timings
    brief: change_brief.Brief
    anchors: list[Anchor]
    records: dict[
        str, list[FrozenRef]
    ]  # per position: the frozen record of each edition
    excerpts: dict[
        str, list[tuple[str, str]]
    ]  # per position: each text change around its difference


class Box(BaseModel):
    """A marked rectangle, as fractions of the page width and height (top-left origin)."""

    x0: float
    y0: float
    x1: float
    y1: float


class PageView(BaseModel):
    """One page of a PDF source: its size, the marked boxes and the path of its image."""

    sha256: str
    page: int
    pages: int
    width: float
    height: float
    mode: Literal["row", "text", "none"]
    found: bool  # every word (row) or most of the text (text) was found on the page
    boxes: list[Box]
    image: str


class Cell(BaseModel):
    """One workbook cell: its reference, the text the file stores and, for the TP column, the
    value after the ingestion mapper's decimal contract (ADR-016)."""

    column: str
    cell: str
    raw: str | None
    contract_value: str | None = None


class CellsView(BaseModel):
    """The German sheet's row of one position."""

    sha256: str
    edition: str
    sheet: str
    position: str
    row: int
    cells: list[Cell]


class _Refusal(Exception):
    """A refusal the API answers with an RFC 7807 problem."""

    def __init__(self, status: int, title: str, detail: str) -> None:
        super().__init__(detail)
        self.status, self.title, self.detail = status, title, detail


_LOCKED_TITLE = "Fassung gesperrt"  # every refusal of the frozen holdout (holdout.py), 409


# --------------------------------------------------------------------------- #
# The served documents: the manifest's, each checked against its SHA-256 before it is served
# --------------------------------------------------------------------------- #


class _Documents:
    """The manifest's documents by SHA-256, each handed out as the bytes checked against it."""

    def approve(self) -> holdout.Approved:
        """The served manifest approved for one request (holdout.approve): the split and its
        pinned document metadata first (HoldoutError, 503, when they cannot be read), then one
        read of the manifest's bytes (503 when they cannot be read), the lock bound to that
        parse. What the request reads after its check comes from this approval."""
        try:
            return holdout.approve(manifest_path())
        except manifest_io.ManifestError as exc:
            raise _Refusal(
                503, "Manifest nicht lesbar", "; ".join(exc.problems)
            ) from None

    def load(
        self, approved: holdout.Approved | None = None
    ) -> tuple[str, list[Edition], dict[str, tuple[Path, SourceDocument]]]:
        """The manifest's SHA-256, its editions and its documents by SHA-256: those of
        ``approved`` (the request's approval), else of one read of the served manifest, whose
        SHA-256 is that of exactly the bytes parsed (no document is opened)."""
        if approved is not None:
            parsed, root, manifest_sha = approved.manifest, approved.root, approved.sha256
        else:
            try:
                parsed, root, manifest_sha = manifest_io._load_with_digest(manifest_path())
            except manifest_io.ManifestError as exc:
                raise _Refusal(
                    503, "Manifest nicht lesbar", "; ".join(exc.problems)
                ) from None
        editions: list[Edition] = []
        by_sha: dict[str, tuple[Path, SourceDocument]] = {}
        for edition in sorted(parsed.editions, key=lambda e: e.effective_date):
            documents = []
            for document in edition.documents:
                served = SourceDocument(
                    sha256=document.sha256,
                    kind=document.kind,
                    role=change_brief._ROLES.get(document.kind, document.kind),
                    edition=edition.effective_date.isoformat(),
                    file_name=Path(document.path).name,
                    bag_url=document.source_url,
                    media_type=_MEDIA.get(document.kind, "application/octet-stream"),
                )
                documents.append(served)
                by_sha[document.sha256] = (root / document.path, served)
            editions.append(
                Edition(
                    effective_date=edition.effective_date.isoformat(),
                    documents=documents,
                )
            )
        return manifest_sha, editions, by_sha

    def lock(self, approved: holdout.Approved | None = None) -> holdout.Lock:
        """The frozen holdout as it binds the served manifest: the split and its pinned document
        metadata first (HoldoutError, 503, when they cannot be read), then the manifest's entries
        (holdout.Lock.within: an edition listing a document the lock protects is locked as well);
        ``approved``'s, else one approval's read now (:meth:`approve`). No document is opened."""
        return (self.approve() if approved is None else approved).lock

    def verified(
        self, sha256: str, approved: holdout.Approved | None = None
    ) -> tuple[bytes, SourceDocument]:
        """The bytes of the document with this SHA-256, read once from its local file and checked
        against it: whatever a route serves or parses of the document is these bytes, never the
        file opened again by its path (a file replaced after the check, or by bytes of the same
        size and time, is never what a route reads).

        A file whose bytes no longer match the manifest is refused (409, "Quelle weicht ab"): the
        browser then shows no link to it. A document of an edition the frozen holdout locks is
        refused (409, "Fassung gesperrt") before its file is touched, and so is a document the
        lock protects by its SHA-256, wherever the manifest lists it. The document and the
        lock come from one approval of the served manifest (``approved``, else :meth:`approve`).
        """
        if not _SHA256.fullmatch(sha256):
            raise _Refusal(
                422, "Ungültige Quelle", "a source is named by its 64-digit SHA-256"
            )
        approved = self.approve() if approved is None else approved
        _, _, by_sha = self.load(approved)
        if sha256 not in by_sha:
            raise _Refusal(
                404,
                "Quelle unbekannt",
                "the manifest lists no document with this SHA-256",
            )
        path, document = by_sha[sha256]
        split_lock = approved.lock
        locked = split_lock.why(document.edition) or split_lock.why_document(sha256)
        if locked is not None:
            raise _Refusal(409, _LOCKED_TITLE, locked)
        try:
            data = path.read_bytes()
        except OSError:
            raise _Refusal(
                503,
                "Quelle nicht verfügbar",
                f"{document.file_name} is not on this installation",
            ) from None
        digest = hashlib.sha256(data).hexdigest()
        if digest != sha256:
            raise _Refusal(
                409,
                "Quelle weicht ab",
                f"{document.file_name}: the local file's SHA-256 is {digest}, the manifest pins {sha256}",
            )
        return data, document


DOCUMENTS = _Documents()


def _documented(records: dict[str, dict], passages) -> dict[str, dict]:
    """The records of a fresh cut with the document each passage was cut from (F17 of the review
    of 352d7ce): run_question._records leaves it out, the index's records keep it."""
    of = {p.passage_id: p.document_sha256 for p in passages}
    return {pid: {**r, "document_sha256": of[pid]} for pid, r in records.items()}


_HEADINGS: dict[str, tuple[section_reader.Heading, ...]] = {}  # per document SHA-256, read once


def _for_a_model(records: dict[str, dict], approved: holdout.Approved) -> dict[str, dict]:
    """The records as a model is given them: those of a chapter of refused applications say so
    (passage_links.under_refused). The headings are read from the checked bytes of the document each
    passage was cut from; where those cannot be had, the server's log says so and the passages of
    that document are given as they stand."""
    for sha256 in {r["document_sha256"] for r in records.values()} - _HEADINGS.keys():
        try:
            data, _ = DOCUMENTS.verified(sha256, approved)
        except _Refusal as exc:
            _TERMINAL.warning("Headings of the document %s not read, a chapter of refused applications "
                              "is not named to the model: %s", sha256[:12], exc.title)
            continue
        _HEADINGS[sha256] = tuple(section_reader.headings(data))
    return passage_links.under_refused(records, _HEADINGS)


_PRINTED: dict[str, shown_sentence.Printed] = {}  # per document SHA-256, read once


def _printed(sha256: str) -> shown_sentence.Printed | None:
    """The headings and footnote calls of a commentary, from its checked bytes; None, with a line in the
    server's log, where they cannot be had: its sentences are then shown as they are stored."""
    if sha256 not in _PRINTED:
        try:
            data, _ = DOCUMENTS.verified(sha256)
            _PRINTED[sha256] = shown_sentence.printed(data)
        except (_Refusal, OSError, subprocess.SubprocessError, ET.ParseError) as exc:
            _TERMINAL.warning("Word boxes of the document %s not read, its sentences are shown as stored: %s",
                              sha256[:12], getattr(exc, "title", type(exc).__name__))
            return None
    return _PRINTED[sha256]


def _not_served(records: dict[str, dict], by_sha: dict) -> str | None:
    """Why the passages cannot be cited, if one of them names a document this installation does
    not serve (an earlier file of its edition): a citation opens the page of its own document."""
    served = {d.sha256 for _, d in by_sha.values() if d.kind == "commentary_pdf"}
    unserved = sorted(
        {
            (r["edition"], r.get("document_sha256") or "")
            for r in records.values()
            if r.get("document_sha256") not in served
        }
    )
    if not unserved:
        return None
    edition, sha = unserved[0]
    return (
        f"passages of the edition {edition} were cut from the document {sha[:12] or '(none)'}..., "
        "which this installation does not serve; import the edition again "
        f'(POST /api/v1/imports with {{"edition": "{edition}"}})'
    )
_BUILD_LOCK = (
    threading.Lock()
)  # one brief at a time: the e5 model and pdftotext runs are heavy
# The e5 model's fast tokenizer must not be used by two threads at once ("RuntimeError: Already
# borrowed" when a brief was built during an agent run, 2026-12-02): every brief build and every
# ranking of an agent run takes this lock.
_E5_LOCK = threading.RLock()
_STATE = {"briefs": 0}
_TERMINAL = logging.getLogger("uvicorn.error")  # the server's own log, in the terminal it was started in


class _Serialized:
    """A retriever whose rankings take the e5 lock (the agent's searches run inside the loop), waited for
    no longer than ``left`` says, where a question's time is counted."""

    def __init__(self, retriever, left: Callable[[], float] | None = None) -> None:
        self._retriever, self._left = retriever, left

    def rank(self, *args, **kwargs):
        """The wrapped retriever's ranking, under the e5 lock."""
        if not _E5_LOCK.acquire(timeout=-1 if self._left is None else max(0.0, self._left())):
            raise _waited_too_long()
        try:
            return self._retriever.rank(*args, **kwargs)
        finally:
            _E5_LOCK.release()


def _load_search_model() -> None:
    """Load the e5 model and embed one word with it, so that no reader waits for either. A loading
    that fails stops nothing: one line says so, and the next request that needs the model tries
    again (run_eval._e5 keeps no stand-in)."""
    try:
        with _E5_LOCK:
            product_index.embedder(_embedder()).embed_query("Analysenliste")
    except Exception as exc:  # noqa: BLE001 - whatever failed, the API goes on without the model
        why = getattr(exc, "title", type(exc).__name__)
        _TERMINAL.warning("search model not loaded at start (%s); the next request that needs it tries again", why)
    else:
        _TERMINAL.info("search model loaded")


@contextlib.asynccontextmanager
async def _lifespan(_: FastAPI):
    """The API answers at once and loads the search model beside that, in a thread of its own: 2.1 GB
    that the first «Agent» run would otherwise wait for. A daemon thread, so that a stop in the middle
    of the loading does not wait for its end."""
    threading.Thread(target=_load_search_model, name="search-model", daemon=True).start()
    yield


app = FastAPI(
    lifespan=_lifespan,
    title="TarifHub Change Analyst API",
    version=API_VERSION,
    summary="Change briefs over the BAG Analysenliste with drill-down to the originals, and the edition import.",
)


@app.exception_handler(_Refusal)
def _refused(request: Request, exc: _Refusal) -> JSONResponse:
    body = Problem(
        title=exc.title, status=exc.status, detail=exc.detail, instance=request.url.path
    )
    return JSONResponse(
        body.model_dump(), status_code=exc.status, media_type="application/problem+json"
    )


@app.exception_handler(holdout.HoldoutError)
def _no_lock(request: Request, exc: holdout.HoldoutError) -> JSONResponse:
    """Without a readable split no document is read: the request ends here (fails closed)."""
    return _refused(request, _Refusal(503, "Sperrliste nicht lesbar", str(exc)))


# --------------------------------------------------------------------------- #
# Routes
# --------------------------------------------------------------------------- #


@app.get(
    "/api/v1/health", response_model=Health, summary="Readiness and the served manifest"
)
def health() -> Health:
    """Readiness: the manifest can be read; warm once a brief has run in this process."""
    manifest_sha, editions, _ = DOCUMENTS.load()
    return Health(
        status="ok",
        api_version=API_VERSION,
        manifest_sha256=manifest_sha,
        editions=[e.effective_date for e in editions],
        warm=_STATE["briefs"] > 0,
        **_answering(),
    )


@app.get(
    "/api/v1/editions",
    response_model=EditionsResponse,
    summary="The editions and their documents",
)
def editions() -> EditionsResponse:
    """Every edition of the manifest with its documents, roles, hashes and BAG links."""
    manifest_sha, listed, _ = DOCUMENTS.load()
    try:
        stored = edition_import.stored_editions(get_settings().db_url)
    except Exception:  # noqa: BLE001 - no database yet: every edition shows as not imported
        stored = {}
    return EditionsResponse(
        manifest_sha256=manifest_sha,
        editions=[
            e.model_copy(
                update={
                    "stored": e.effective_date in stored,
                    "positions": stored.get(e.effective_date, 0),
                }
            )
            for e in listed
        ],
    )


@app.get(
    "/api/v1/brief",
    response_model=BriefResponse,
    summary="The change brief of the selected positions between two editions (ADR-029)",
    responses={
        409: {"model": Problem},
        422: {"model": Problem},
        503: {"model": Problem},
    },
)
def brief(
    position: Annotated[list[str], Query(min_length=1, max_length=_MAX_POSITIONS)],
    start: Annotated[date, Query(alias="from")],
    end: Annotated[date, Query(alias="to")],
) -> BriefResponse:
    """Build the brief with ``change_brief.build``, add the anchors, record the run; one trace
    per brief, its root span named by the run ID."""
    started = time.perf_counter()
    run_id = new_run_id()
    created = datetime.now(UTC).isoformat(timespec="seconds")
    request = {
        "positions": list(position),
        "from": start.isoformat(),
        "to": end.isoformat(),
    }
    with trace.span(
        "analyst.brief", "CHAIN", **{"tarifhub.run_id": run_id, "input.value": request}
    ) as root:
        with _BUILD_LOCK, _E5_LOCK:
            cold = _STATE["briefs"] == 0
            built_at = time.perf_counter()
            try:
                with trace.span(
                    "change_brief.build", "CHAIN", **{"tarifhub.run_id": run_id}
                ):
                    approved = _approved_for_brief(list(position))
                    built = change_brief.build(approved, list(position), start, end)
            except change_brief.BriefInputError as exc:
                trace.annotate(root, **{"tarifhub.refused": str(exc)})
                raise _Refusal(422, "Auswahl nicht möglich", str(exc)) from None
            except change_brief.BriefLocked as exc:
                trace.annotate(root, **{"tarifhub.refused": str(exc)})
                raise _Refusal(409, _LOCKED_TITLE, str(exc)) from None
            except change_brief.BriefRefused as exc:
                trace.annotate(root, **{"tarifhub.refused": str(exc)})
                raise _Refusal(409, "Brief verweigert", str(exc)) from None
            build_ms = round((time.perf_counter() - built_at) * 1000)
            _STATE["briefs"] += 1
        # an earlier run's answer passed no release gate: its wording stays on disk (#182)
        built = replace(
            built,
            recorded_answers=[
                {**r, "claims": None, "missing_evidence": None} for r in built.recorded_answers
            ],
        )
        with trace.span(
            "analyst.anchors_and_records", "CHAIN", **{"tarifhub.run_id": run_id}
        ):
            response = BriefResponse(
                run_id=run_id,
                created_at=created,
                api_version=API_VERSION,
                request=request,
                timings=Timings(build_ms=build_ms, total_ms=0, cold=cold),
                brief=built,
                anchors=anchors(built),
                records=frozen_refs(built, start, end),
                excerpts={
                    p.bag_code: [
                        change_brief.text_excerpts(t.from_text, t.to_text)
                        for t in p.text_changes
                    ]
                    for p in built.positions
                },
            )
        response.timings.total_ms = round((time.perf_counter() - started) * 1000)
        _record(response, approved.sha256)
        trace.annotate(
            root,
            **{
                "output.value": {p.bag_code: p.status for p in built.positions},
                "tarifhub.build_ms": build_ms,
                "tarifhub.total_ms": response.timings.total_ms,
                "tarifhub.cold": cold,
                "tarifhub.anchors": len(response.anchors),
            },
        )
    return response


@app.get(
    "/api/v1/sources/{sha256}",
    summary="The hash-checked original document (PDF or workbook) from the local copy",
    response_class=Response,
    responses={404: {"model": Problem}, 409: {"model": Problem}},
)
def source(
    sha256: Annotated[str, PathParam(min_length=64, max_length=64)],
) -> Response:
    """The original file, served inline: the bytes whose SHA-256 matched the manifest."""
    data, document = DOCUMENTS.verified(sha256)
    name = quote(document.file_name)  # as Starlette's FileResponse names a file
    disposition = (
        f"inline; filename*=utf-8''{name}"
        if name != document.file_name
        else f'inline; filename="{document.file_name}"'
    )
    return Response(
        data,
        media_type=document.media_type,
        headers={"Content-Disposition": disposition, "X-Content-SHA256": sha256},
    )


@app.get(
    "/api/v1/sources/{sha256}/pages/{page}",
    response_model=PageView,
    summary="One page of a hash-checked PDF with the region of a claim marked",
    responses={
        404: {"model": Problem},
        409: {"model": Problem},
        422: {"model": Problem},
    },
)
def page_view(
    sha256: Annotated[str, PathParam(min_length=64, max_length=64)],
    page: Annotated[int, PathParam(ge=1, le=_MAX_PAGE)],
    mode: Literal["row", "text", "none"] = "none",
    find: Annotated[list[str] | None, Query(max_length=_MAX_FIND)] = None,
    occurrence: Annotated[int | None, Query(ge=0, le=_MAX_OCCURRENCE)] = None,
) -> PageView:
    """The page's size and the marked boxes of the claim (row or quoted text). ``occurrence``
    (mode text): which of several equal texts on the page to mark, as the brief counted them;
    one the page does not hold is not found and marks nothing (F05)."""
    data, document = DOCUMENTS.verified(sha256)
    if document.media_type != "application/pdf":
        raise _Refusal(422, "Keine PDF-Quelle", "pages exist only for PDF documents")
    terms = [t for t in (find or []) if t.strip()]
    if sum(len(t) for t in terms) > _MAX_FIND_CHARS:
        raise _Refusal(422, "Suchtext zu lang", f"at most {_MAX_FIND_CHARS} characters")
    pages = _page_count(data)
    if page > pages:
        raise _Refusal(404, "Seite fehlt", f"{document.file_name} has {pages} pages")
    width, height, words = page_words(data, page)
    if mode == "row" and terms:
        found, boxes = mark_row(words, terms)
    elif mode == "text" and terms:
        found, boxes = mark_text(words, " ".join(terms), occurrence=occurrence)
    else:
        found, boxes = True, []
    return PageView(
        sha256=sha256,
        page=page,
        pages=pages,
        width=width,
        height=height,
        mode=mode if terms else "none",
        found=found,
        boxes=[
            Box(x0=x0 / width, y0=y0 / height, x1=x1 / width, y1=y1 / height)
            for x0, y0, x1, y1 in boxes
        ],
        image=f"/api/v1/sources/{sha256}/pages/{page}/image",
    )


@app.get(
    "/api/v1/sources/{sha256}/pages/{page}/image",
    summary="One page of a hash-checked PDF, rendered as PNG",
    response_class=FileResponse,
    responses={404: {"model": Problem}, 409: {"model": Problem}},
)
def page_image(
    sha256: Annotated[str, PathParam(min_length=64, max_length=64)],
    page: Annotated[int, PathParam(ge=1, le=_MAX_PAGE)],
) -> FileResponse:
    """The page rendered by pdftoppm from the checked bytes, cached by the document's SHA-256 and
    the page number."""
    data, document = DOCUMENTS.verified(sha256)
    if document.media_type != "application/pdf":
        raise _Refusal(422, "Keine PDF-Quelle", "pages exist only for PDF documents")
    pages = _page_count(data)
    if page > pages:
        raise _Refusal(404, "Seite fehlt", f"{document.file_name} has {pages} pages")
    return FileResponse(render_page(data, sha256, page), media_type="image/png")


@app.get(
    "/api/v1/sources/{sha256}/cells",
    response_model=CellsView,
    summary="The workbook row of a position: each cell's stored text and the TP contract value",
    responses={
        404: {"model": Problem},
        409: {"model": Problem},
        422: {"model": Problem},
    },
)
def cells(
    sha256: Annotated[str, PathParam(min_length=64, max_length=64)],
    position: Annotated[str, Query(min_length=4, max_length=12)],
    cell: Annotated[list[str] | None, Query(max_length=8)] = None,
) -> CellsView:
    """The German sheet's row of the position in the hash-checked full-list workbook: the columns read here, and the
    ones of the cells a source names (``cell``), so that every place of the evidence answer opens at its cell."""
    data, document = DOCUMENTS.verified(sha256)
    if document.kind != "full_list_xlsx":
        raise _Refusal(
            422, "Keine Arbeitsmappe", "cells exist only for the full-list workbook"
        )
    try:
        change_brief.stored_code(position)
    except change_brief.BriefInputError as exc:
        raise _Refusal(422, "Ungültige Position", str(exc)) from None
    return workbook_row(data, document, position, cell or ())


# --------------------------------------------------------------------------- #
# Anchors: where each claim of the brief stands
# --------------------------------------------------------------------------- #


def anchors(built: change_brief.Brief) -> list[Anchor]:
    """One anchor per checked value, quoted text and workbook row of the brief."""
    by_kind = {(s.kind, s.edition): s for s in built.sources}
    out: list[Anchor] = []

    def add(item, claim: str, kind: str, edition: str, **fields) -> None:
        source = by_kind.get((kind, edition))
        if (
            source is None
        ):  # the brief names a document the manifest does not list: no link
            return
        page = fields.get("page")
        out.append(
            Anchor(
                position=item.bag_code,
                claim=claim,
                role=source.role,
                edition=edition,
                document_sha256=source.sha256,
                kind=kind,
                bag_url=f"{source.url}#page={page}"
                if source.url and page
                else source.url,
                **fields,
            )
        )

    for item in built.positions:
        for check in item.checks:
            kind = _KIND_OF_CHECK.get(check.source)
            if kind is None:
                continue
            if check.source == "commentary":
                add(
                    item,
                    "commentary_value",
                    kind,
                    check.edition,
                    page=check.page,
                    mode="text",
                    find=[_plain(check.text)] if check.text else [],
                    status=check.status,
                    stated=check.stated,
                    text=check.text,
                )
            else:
                add(
                    item,
                    check.source,
                    kind,
                    check.edition,
                    page=check.page,
                    mode="row",
                    find=[item.bag_code, *_NUMBER.findall(check.stated)],
                    status=check.status,
                    stated=check.stated,
                )
        for claim, quoted in (
            ("commentary", item.commentary),
            ("commentary_content", item.content),
            ("in_force", item.in_force),
        ):
            for evidence in quoted:
                # a sentence over a page break opens each of its two pages at its own words (F08)
                for page, text, verified, occurrence in (
                    (evidence.page, evidence.text, evidence.page_verified, evidence.occurrence),
                    *(
                        [(more.page, more.text, more.page_verified, more.occurrence)]
                        if (more := evidence.continued)
                        else []
                    ),
                ):
                    add(
                        item,
                        claim,
                        "commentary_pdf",
                        evidence.edition,
                        page=page,
                        mode="text",
                        find=[_plain(text)],
                        status="verified_on_page" if verified else "not_on_page",
                        text=text,
                        occurrence=occurrence,
                    )
        for edition in (
            built.from_edition["effective_date"],
            built.to_edition["effective_date"],
        ):
            add(
                item,
                "workbook",
                "full_list_xlsx",
                edition,
                page=None,
                mode="cells",
                find=[],
            )
    return out


def _plain(text: str) -> str:
    """The quoted text without the excerpt marks change_brief adds to a shortened sentence."""
    return text.replace("[…]", " ").replace("…", " ").strip()


def frozen_refs(
    built: change_brief.Brief, start: date, end: date
) -> dict[str, list[FrozenRef]]:
    """Each position's frozen record of the two compared editions, read on a read-only connection
    (the version and record hash the console shows beside the official value)."""
    db = Database.from_url(get_settings().db_url)
    conn = db.connect(read_only=True)
    try:
        history = manifest_io._eal_history(TariffRepository(conn, db))
    finally:
        conn.close()
    out: dict[str, list[FrozenRef]] = {}
    for item in built.positions:
        members = change_brief._members(history.get(item.code, []), {start, end})
        out[item.bag_code] = [
            FrozenRef(
                edition=day.isoformat(),
                version=record.version,
                record_hash=record.record_hash,
                tax_points=_decimal_text(record.tax_points),
            )
            for day, record in sorted(members.items())
        ]
    return out


# --------------------------------------------------------------------------- #
# Pages: word boxes from pdftotext, rendering by pdftoppm (both from poppler)
# --------------------------------------------------------------------------- #

_NS = "{http://www.w3.org/1999/xhtml}"
Word = tuple[
    str, float, float, float, float
]  # text, xMin, yMin, xMax, yMax (PDF points)


def _page_count(data: bytes) -> int:
    """The page count of the checked PDF bytes (pdfinfo reads them from its standard input)."""
    result = subprocess.run(
        ["pdfinfo", "-"], input=data, capture_output=True, check=False, timeout=30
    )
    match = re.search(
        r"^Pages:\s+(\d+)", result.stdout.decode("utf-8", "replace"), re.MULTILINE
    )
    if result.returncode != 0 or match is None:
        raise _Refusal(503, "Seite nicht lesbar", "pdfinfo could not read the document")
    return int(match.group(1))


def page_words(data: bytes, page: int) -> tuple[float, float, list[Word]]:
    """The page's size and its words with their boxes, as pdftotext -bbox reads them from the
    checked PDF bytes (on its standard input)."""
    result = subprocess.run(
        ["pdftotext", "-f", str(page), "-l", str(page), "-bbox", "-", "-"],
        input=data,
        capture_output=True,
        check=False,
        timeout=60,
    )
    if result.returncode != 0:
        raise _Refusal(503, "Seite nicht lesbar", "pdftotext could not read the page")
    root = ET.fromstring(result.stdout)
    node = next(root.iter(f"{_NS}page"), None)
    if node is None:
        raise _Refusal(503, "Seite nicht lesbar", "the page has no text layer")
    words = [
        (
            w.text or "",
            float(w.get("xMin")),
            float(w.get("yMin")),
            float(w.get("xMax")),
            float(w.get("yMax")),
        )
        for w in node.iter(f"{_NS}word")
    ]
    return float(node.get("width")), float(node.get("height")), words


Rect = tuple[float, float, float, float]
_BELOW = 60.0  # points: about four lines of a position sheet


def mark_row(words: list[Word], terms: list[str]) -> tuple[bool, list[Rect]]:
    """The first term is the position number; mark it and each other term beside or below it.

    A position sheet prints the number and its TP on one line ("4700.00 21.6 16.6"), so a term on
    the number's line is taken first; a term the layout puts on a line below (within
    _BELOW points) is taken next. Of several occurrences of the number, the one with fewest
    missing terms wins; found means none is missing.
    """
    code, rest = terms[0], list(dict.fromkeys(terms[1:]))
    best: tuple[int, list[Word]] | None = None
    for anchor in words:
        if anchor[0] != code:
            continue
        middle = (anchor[2] + anchor[4]) / 2
        line = [w for w in words if w[2] - 1 <= middle <= w[4] + 1]
        marked, missing = [anchor], 0
        for term in rest:
            beside = [w for w in line if w[0] == term]
            below = [
                w for w in words if w[0] == term and 0 < w[2] - anchor[2] <= _BELOW
            ]
            if beside:
                marked.append(min(beside, key=lambda w: abs(w[1] - anchor[3])))
            elif below:
                marked.append(min(below, key=lambda w: w[2] - anchor[2]))
            else:
                missing += 1
        if best is None or missing < best[0]:
            best = (missing, marked)
    if best is None:
        return False, []
    missing, marked = best
    return missing == 0, [(w[1], w[2], w[3], w[4]) for w in dict.fromkeys(marked)]


_TOKEN = re.compile(r"\w+(?:[.,]\d+)*")


def _tokens(text: str) -> list[str]:
    return [t.casefold() for t in _TOKEN.findall(text)]


def mark_text(
    words: list[Word], text: str, *, occurrence: int | None = None
) -> tuple[bool, list[Rect]]:
    """Mark the page words that spell the quoted text, in order, in one or more regions.

    Line-break hyphens are joined ("Neugebo-" + "renen"), a few words may be skipped on either
    side, and a quote may continue in another region of the page (a footnote the corpus attached
    to the sentence stands at the foot of the page): each region is the longest run of the quote's
    next words. The text counts as found when at least 80 % of its words are marked and every
    number of the quote (a token starting with a digit: a position, a value, a date) is marked
    inside a run with its neighbours: a slip may skip a word, never a number, and a number found
    alone elsewhere on the page does not count (review S7: the sentence on 1474.10 with 1777.00
    put in its place was found).

    ``occurrence`` (F05 of the review of 352d7ce): of the equally long first runs, in the order of
    the page, the one the brief counted; when the page holds fewer, nothing is found or marked.
    None takes the first, as before.

    A sign that stands alone («%», «≥») is marked with the words beside it (``_signs``). It decides
    neither where the quote stands nor whether it is found; a text of signs alone is found where the
    page prints them one after the other.
    """
    wanted = _tokens(text)
    if not wanted:
        return _marked_signs(words, text.split(), occurrence or 0)
    signs, before = [], 0  # each sign of the quote that stands alone, with the count of words before it
    for part in text.split():
        spelled = len(_tokens(part))
        if not spelled:
            signs.append((before, part))
        before += spelled
    flat: list[
        tuple[str, Word, bool]
    ] = []  # token, its word, the word ends with a hyphen
    for word in words:
        for token in _tokens(word[0]):
            flat.append((token, word, word[0].endswith("-")))
    marked: list[Word] = []
    beside: list[Word] = []
    numbers_marked: set[int] = set()
    matched, j, first = 0, 0, True
    while j < len(wanted):
        best: tuple[int, int, list[Word], dict[int, tuple[Word, Word]]] = (0, j, [], {})
        # a run starts where the page spells the word, whole or broken at a line's end ("Emp-"
        # + "fehlungen"): the pair B ticket's sentence of section 2.2 starts so on page 3
        runs = [
            _run(flat, wanted, start, j)
            for start, (token, _, hyphen) in enumerate(flat)
            if token == wanted[j]
            or (hyphen and start + 1 < len(flat) and token + flat[start + 1][0] == wanted[j])
        ]
        for run in runs:
            if run[0] > best[0]:
                best = run
        if best[0] == 0:
            j += 1  # a word of the quote that is not on the page
            continue
        if first and occurrence is not None:
            equal = [run for run in runs if run[0] == best[0]]  # in the order of the page
            if occurrence >= len(equal):
                return False, []
            best = equal[occurrence]
        first = False
        matched, j = matched + best[0], best[1]
        marked += best[2]
        beside += _signs(words, signs, best[3])
        if best[0] >= 2 or len(wanted) <= 2:
            numbers_marked |= set(best[3])
    numbers = {n for n, token in enumerate(wanted) if token[:1].isdigit()}
    unique = list(dict.fromkeys(marked + beside))
    found = matched >= 0.8 * len(wanted) and numbers <= numbers_marked
    return found, [(w[1], w[2], w[3], w[4]) for w in unique]


def _signs(words: list[Word], signs: list[tuple[int, str]], hit: dict[int, tuple[Word, Word]]) -> list[Word]:
    """The page's signs that stand alone in the quote: each between the two words the quote prints it
    between, or where the page has only one of them beside it, directly at that one."""
    place = {w: i for i, w in enumerate(words)}
    out: list[Word] = []
    for before, sign in signs:
        left, right = hit.get(before - 1), hit.get(before)
        if left is None and right is None:
            continue
        start = place[left[1]] + 1 if left else place[right[0]]
        end = place[right[0]] if right else place[left[1]] + 1
        while not left and start and not _tokens(words[start - 1][0]):
            start -= 1
        while not right and end < len(words) and not _tokens(words[end][0]):
            end += 1
        near = [w for w in words[start:end] if w[0] == sign and w not in out]
        if near:
            out.append(min(near, key=lambda w: _gap(w, left and left[1], right and right[0])))
    return out


def _gap(sign: Word, left: Word | None, right: Word | None) -> float:
    """How far a sign stands from the word before or after it on its line."""
    gaps = [sign[1] - left[3]] if left and left[2] < sign[4] and sign[2] < left[4] else []
    gaps += [right[1] - sign[3]] if right and right[2] < sign[4] and sign[2] < right[4] else []
    return min((abs(g) for g in gaps), default=float("inf"))


def _marked_signs(words: list[Word], signs: list[str], occurrence: int) -> tuple[bool, list[Rect]]:
    """The occurrence of the signs, one after the other as the page prints them."""
    size = len(signs)
    runs = [words[i : i + size] for i in range(len(words) - size + 1) if [w[0] for w in words[i : i + size]] == signs]
    if not signs or occurrence >= len(runs):
        return False, []
    return True, [(w[1], w[2], w[3], w[4]) for w in runs[occurrence]]


def _run(
    flat: list[tuple[str, Word, bool]], wanted: list[str], i: int, j: int
) -> tuple[int, int, list[Word], dict[int, tuple[Word, Word]]]:
    """The quote's words from wanted[j] matched in order from flat[i], allowing three slips:
    the number of words matched, the index of wanted after the last match, the words marked and,
    per index of wanted that was matched, the first and the last word of the page that spell it."""
    marked: list[Word] = []
    hit: dict[int, tuple[Word, Word]] = {}
    matched, skips, after = 0, 0, j
    while i < len(flat) and j < len(wanted) and skips <= 3:
        token, word, hyphen = flat[i]
        if token == wanted[j]:
            marked.append(word)
            hit[j] = (word, word)
            matched, i, j, after = matched + 1, i + 1, j + 1, j + 1
        elif hyphen and i + 1 < len(flat) and token + flat[i + 1][0] == wanted[j]:
            marked += [word, flat[i + 1][1]]
            hit[j] = (word, flat[i + 1][1])
            matched, i, j, after = matched + 1, i + 2, j + 1, j + 1
        elif i + 1 < len(flat) and flat[i + 1][0] == wanted[j]:
            i, skips = i + 1, skips + 1
        else:
            j, skips = j + 1, skips + 1
    return matched, after, marked, hit


_RENDER_LOCK = threading.Lock()


def render_page(data: bytes, sha256: str, page: int) -> Path:
    """The page as PNG, rendered once from the checked PDF bytes (``data``, whose SHA-256 is
    ``sha256``: pdftoppm reads them on its standard input) into the cache folder and reused. The
    name says so ("-checked"): an image an earlier version rendered from the file's path, which
    may hold other bytes than the ones checked, is never served."""
    folder = cache_dir()
    target = folder / f"{sha256}-{page}-{_RENDER_DPI}-checked.png"
    if target.is_file():
        return target
    if shutil.which("pdftoppm") is None:
        raise _Refusal(
            503, "Darstellung nicht verfügbar", "pdftoppm (poppler) is not installed"
        )
    folder.mkdir(parents=True, exist_ok=True)
    with _RENDER_LOCK, tempfile.TemporaryDirectory(dir=folder) as work:
        prefix = Path(work) / "page"
        result = subprocess.run(
            [
                "pdftoppm",
                "-f",
                str(page),
                "-l",
                str(page),
                "-r",
                str(_RENDER_DPI),
                "-png",
                "-singlefile",
                "-",
                str(prefix),
            ],
            input=data,
            capture_output=True,
            check=False,
            timeout=60,
        )
        produced = prefix.with_suffix(".png")
        if result.returncode != 0 or not produced.is_file():
            raise _Refusal(
                503, "Darstellung fehlgeschlagen", "pdftoppm could not render the page"
            )
        produced.replace(target)
    return target


# --------------------------------------------------------------------------- #
# Workbook cells: the row of a position on the German sheet
# --------------------------------------------------------------------------- #

_ROW_COLUMNS = (
    "Pos.-Nr.", "TP", "Bezeichnung", "Limitationen", "Bemerkungen", "Kumulierbarkeit", "Gynäkologie und Geburtshilfe",
)


def _german_rows(data: bytes) -> tuple[str, list[str], dict[str, tuple[int, list]]]:
    """The title and the header of the workbook's German sheet, and its rows by the stored position code."""
    from openpyxl import load_workbook  # noqa: PLC0415 - only the workbook's readers need it

    workbook = load_workbook(filename=io.BytesIO(data), read_only=True, data_only=True)
    try:
        sheets = {s.title: s for s in workbook.worksheets}
        sheet = bag_eal._pick_sheet(sheets, ("Deutsch",), bag_eal._POS_HEADER_DE)
        if sheet is None:
            raise _Refusal(
                503, "Arbeitsmappe nicht lesbar", "the workbook has no German sheet"
            )
        header: list[str] | None = None
        rows: dict[str, tuple[int, list]] = {}
        for number, row in enumerate(sheet.iter_rows(values_only=True), start=1):
            values = list(row)
            if header is None:
                if (
                    len(values) > 1
                    and bag_eal._as_str(values[1]) == bag_eal._POS_HEADER_DE
                ):
                    header = [
                        " ".join((bag_eal._as_str(v) or "").split()) for v in values
                    ]
                continue
            code = bag_eal._as_str(
                bag_eal._cell(values, header.index(bag_eal._H_POS_DE))
            )
            if code:
                rows[code] = (number, values)
        title = sheet.title
    finally:
        workbook.close()
    if header is None:
        raise _Refusal(
            503, "Arbeitsmappe nicht lesbar", "the German sheet has no header row"
        )
    return title, header, rows


def workbook_row(data: bytes, document: SourceDocument, position: str, named: Sequence[str] = ()) -> CellsView:
    """The German sheet's row of the position: number, TP, designation and the text columns read here, and any other
    column of which ``named`` holds this row's cell, in the order of the sheet.

    The stored text of each cell is read from the sheet XML itself (so 16.600000000000001 is shown
    as the file holds it); the TP's contract value is the ingestion mapper's own conversion of the
    value the adapter reads, never a conversion made here.
    """
    from openpyxl.utils import get_column_letter  # noqa: PLC0415 - only this reader needs it

    title, header, rows = _german_rows(data)
    try:
        (code,) = change_brief.resolve([position], set(rows))
    except change_brief.BriefInputError as exc:
        raise _Refusal(404, "Position fehlt", str(exc)) from None
    number, values = rows[code]
    columns = [(name, header.index(name)) for name in _ROW_COLUMNS if name in header]
    others = [(name, i) for i, name in enumerate(header) if name and name not in _ROW_COLUMNS and f"{get_column_letter(i + 1)}{number}" in named]
    if others:
        columns = sorted([*columns, *others], key=lambda c: c[1])
    refs = {name: f"{get_column_letter(i + 1)}{number}" for name, i in columns}
    stored = stored_texts(data, title, list(refs.values()))
    out = []
    for name, i in columns:
        contract = None
        if name == bag_eal._H_TP_DE:
            contract = _decimal_text(
                _to_decimal(bag_eal._tax_points(bag_eal._cell(values, i)))
            )
        out.append(
            Cell(
                column=name,
                cell=refs[name],
                raw=stored.get(refs[name]),
                contract_value=contract,
            )
        )
    return CellsView(
        sha256=document.sha256,
        edition=document.edition,
        sheet=title,
        position=change_brief.bag_code(code),
        row=number,
        cells=out,
    )


_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


def stored_texts(
    data: bytes, sheet_title: str, refs: list[str], empty: str | None = None
) -> dict[str, str | None]:
    """Each cell's value as the sheet XML of the checked workbook bytes stores it (a number's
    digits, a shared string's text); ``empty`` for a cell that stands there without a value."""
    found: dict[str, str | None] = dict.fromkeys(refs)
    wanted = {r for r in refs if _CELL_REF.fullmatch(r)}
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        workbook = ET.fromstring(archive.read("xl/workbook.xml"))
        rid = next(
            (
                s.get(f"{_REL}id")
                for s in workbook.iter(f"{_MAIN}sheet")
                if s.get("name") == sheet_title
            ),
            None,
        )
        rels = ET.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
        target = next((r.get("Target") for r in rels if r.get("Id") == rid), None)
        if target is None:
            return found
        member = target.lstrip("/") if target.startswith("/") else f"xl/{target}"
        shared: list[str] = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = ET.fromstring(archive.read("xl/sharedStrings.xml"))
            shared = [
                "".join(t.text or "" for t in si.iter(f"{_MAIN}t"))
                for si in strings.iter(f"{_MAIN}si")
            ]
        with archive.open(member) as handle:
            for _, element in ET.iterparse(handle):
                if element.tag == f"{_MAIN}c" and element.get("r") in wanted:
                    text = _cell_text(element, shared)
                    found[element.get("r")] = empty if text is None else text
                elif element.tag == f"{_MAIN}row":
                    element.clear()
    return found


def _cell_text(element: ET.Element, shared: list[str]) -> str | None:
    value = element.find(f"{_MAIN}v")
    inline = element.find(f"{_MAIN}is")
    if element.get("t") == "s" and value is not None and value.text is not None:
        return shared[int(value.text)]
    if inline is not None:
        return "".join(t.text or "" for t in inline.iter(f"{_MAIN}t"))
    return value.text if value is not None else None


# --------------------------------------------------------------------------- #
# Runs: one identity per brief, written for the trace and the notebook
# --------------------------------------------------------------------------- #


def new_run_id() -> str:
    """A sortable, unique run identity: ca-<UTC time>-<8 hex digits>."""
    return f"ca-{datetime.now(UTC).strftime('%Y%m%dT%H%M%SZ')}-{uuid.uuid4().hex[:8]}"


def _approved_for_brief(positions: list[str]) -> holdout.Approved:
    """The served manifest approved for one brief (holdout.approve), refused as
    change_brief.build refuses: the notation first (BriefInputError), then the split
    (HoldoutError) and one read of the manifest (BriefRefused when it cannot be read)."""
    for position in positions:
        change_brief.stored_code(position)
    try:
        return holdout.approve(manifest_path())
    except manifest_io.ManifestError as exc:
        raise change_brief.BriefRefused(
            "the manifest refused: " + "; ".join(exc.problems)
        ) from None


def _record(response: BriefResponse, manifest_sha256: str) -> None:
    """Write the run's record (request, timings, SHA-256 of the brief) beside the others; the
    manifest's SHA-256 is that of the bytes the brief approved (not the file read again)."""
    folder = runs_dir()
    folder.mkdir(parents=True, exist_ok=True)
    body = json.dumps(
        asdict(response.brief), ensure_ascii=False, sort_keys=True, default=str
    )
    record = {
        "run_id": response.run_id,
        "kind": "brief",
        "created_at": response.created_at,
        "api_version": API_VERSION,
        "request": response.request,
        "timings": response.timings.model_dump(),
        "manifest_sha256": manifest_sha256,
        "brief_sha256": hashlib.sha256(body.encode("utf-8")).hexdigest(),
        "positions": [
            {
                "position": p.bag_code,
                "status": p.status,
                "coverage": {c.part: c.status for c in p.coverage},
            }
            for p in response.brief.positions
        ],
        "anchors": len(response.anchors),
    }
    _save(folder / f"{response.run_id}.json", json.dumps(record, ensure_ascii=False, indent=1) + "\n")


def _save(path: Path, record: str) -> None:
    """A run's record, whole or not at all: on a full disk half a file would stop whoever reads the records."""
    aside = path.with_suffix(".part")
    try:
        aside.write_text(record, encoding="utf-8")
        aside.replace(path)
    except OSError:
        with contextlib.suppress(OSError):
            aside.unlink()
        raise


# --------------------------------------------------------------------------- #
# The bounded agent (ADR-026's loop, unchanged) for one brief's question, booked in the product
# books, on the provider the installation configures: local (Ollama, no cost) by default; Claude
# only with a key and a limit above zero. The answer is generated text: the console shows it on
# its labelled AI surface, never as a value.
# --------------------------------------------------------------------------- #

_AGENT_LOCK = threading.Lock()  # one generation at a time
_RUN_THREADS = CapacityLimiter(40)  # the runs' own threads, beside the 40 the server has for its other routes
_PROGRESS = run_progress.Registry()  # what the runs a page follows have done so far, in memory alone
logging.getLogger("uvicorn.access").addFilter(run_progress.NoToken())
_LOADED: dict[tuple, object] = {}  # the verified corpus and e5, per manifest and holdout lock
# The deadline in seconds of one attempt (pinned with the product books), and on the product page of
# one run of each model step, the search and the ordering. The two searches are those of each attempt,
# the service's own counted in them.
AGENT_BUDGET_S = 600.0
# The time of a whole question on the comparison page, from its arrival to the end of its checks, below
# the 900 seconds the console waits (AGENT_TIMEOUT_MS in the console's Analyst route): the wait for an
# earlier run, every attempt (the Claude route may ask twice, CLAUDE_EFFORTS below) and the checks share
# it (ADR-026, note of 29 December 2026; decided by Erhan on 28 December). CHECK_S of it is kept for the
# checks; a first attempt that waited for nothing has its 600 seconds, the second what is left. An
# attempt that would have less than ATTEMPT_MIN_S is not begun: it would pay for a call it cannot read.
QUESTION_S = 870.0
CHECK_S = 120.0
ATTEMPT_MIN_S = 60.0
# The Claude route's efforts, in order (#179). Claude Opus 5.5 takes no thinking budget
# (``budget_tokens`` is a 400): effort is its only control, and thinking counts toward
# ``max_tokens``, a limit the model is not told about. At the research settings' uncapped ``max``
# it spent the whole 32,000-token allowance of a call on thinking in 3 of 6 runs (#175, step C),
# so the route asks at ``high``, the documented floor for intelligence-sensitive work; an answer
# still lost to thinking is asked once more at ``low``, which leaves the most room for it.
CLAUDE_EFFORTS = ("high", "low")
LOST_TO_THINKING = ("incomplete_generation", "stop_max_tokens")
# A valid answer with no statement and no gap says nothing; on the Claude route it is no answer
# (Codex review of #178, finding 1). The attempts and their bookings stay as they were.
EMPTY_ANSWER = ("invalid_answer", "empty_answer")


def _says_nothing(result: evidence_agent.CaseResult) -> bool:
    """An accepted answer without a claim and without a stated gap."""
    answer = result.answer or {}
    return result.outcome == "answer" and not answer.get("claims") and not answer.get(
        "missing_evidence"
    )


class AgentRunRequest(BaseModel):
    """A fresh answer to the question of one brief's selection."""

    positions: list[str]
    start: date = Field(alias="from")
    end: date = Field(alias="to")
    brief_run_id: str | None = (
        None  # the brief this answer belongs to, for the run record
    )
    # the brief's verified sources first (the product), or the fresh ranking alone with the
    # follow-up search (the comparison of goal Z2)
    evidence: Literal["brief", "search_only"] = "brief"
    # a comparison the edition import persisted: its briefs (with their reason status) instead of
    # a fresh build, and the search over the passage index revision it was built on
    comparison: str | None = None
    # a random UUID under which the page follows this run (run_progress.py); in no record, response,
    # log or trace, and without it nothing is recorded
    progress: str | None = Field(default=None, pattern=run_progress.TOKEN)


class Passage(BaseModel):
    """A commentary passage the agent was given or found, with where it stands."""

    passage_id: str
    edition: str
    page: int
    section: str | None
    section_title: str | None
    text: str
    # the table header the model saw with the passage; None for a passage outside a table
    context: str | None = None
    document_sha256: str | None
    # brief (anchored by the brief), validity (dates the position's change), continuation (reads on
    # after the page break of the passage before it), followup (a follow-up search), initial (the
    # fresh ranking) or search (found by the agent)
    how: str
    rank: int | None = None


class AgentRunResponse(BaseModel):
    """One fresh run of the bounded agent: its outcome, what of its answer is confirmed and every
    tool call. The answer passed the release gate (``answer_gate``, issue #182): a model statement
    that is not confirmed is named with a mark and a plain reason, and its wording is in no field
    of this response; the run record on disk keeps it."""

    run_id: str
    brief_run_id: str | None
    created_at: str
    provider: (
        dict  # route (local or claude), model, base (Ollama URL or the Anthropic API)
    )
    question: str
    editions: list[str]
    outcome: str
    detail: str | None
    # the released claims: index (place in the model's answer, from 0), name ("Aussage 3"), text,
    # citations, mark, confirmed_by ("judges" or "brief"), judged (whether a judge read it) and
    # anchors (of a brief-confirmed claim: the amendment's document_sha256, page and find)
    answer: dict | None
    passages: list[Passage]
    # per search of the model, over all attempts in order: the attempt that asked for it (from 1),
    # its search terms and what it brought, by passage ID
    searches: list[dict]
    calls: list[dict]  # per generation call: tokens, cost, stop reason
    evidence: dict  # how the initial passages were chosen and the facts stated beside the question
    # released of statements, summary, notice (why only code-confirmed claims are shown),
    # not_released (where, index, name, mark, cause and reason: no wording), missing_evidence (a
    # count), checks per position, source_check (without judge names and probabilities) and
    # second_check (its mode; where it ran how it ended, its time and cost; when enforced also how
    # many statements were asked and withheld)
    verification: dict
    cost_usd: float
    elapsed_ms: int
    books: dict
    # a refused answer's failing checks by kind and count (ANSWER_PROBLEM_KINDS); None otherwise
    answer_problems: dict[str, int] | None = None
    # the Claude route's attempts (#179): effort, outcome, detail, cost and number of searches of
    # each, in order
    attempts: list[dict] = []
    # why a run ends without an answer although it was asked again, in German; None otherwise
    notice: str | None = None


class FreshAgentRun(AgentRunResponse):
    """A run made now. A stored run stays the response it was, without what came later."""

    # per released statement that cites a passage: where the cited section names each asked position,
    # or that the code does not find it there (position_link.py); read after the gate, no part of it
    position_links: list[dict]


# The failing checks of a refused answer, by kind (#163): a closed vocabulary, so the record and
# the console never carry a string the model chose (a key it invented, its status word). The kinds
# are read from the loop's own check (generation.validate) on the last response; schema_copied is
# a sign beside them (the answer sits in a JSON schema's own keys), not one of the problems.
ANSWER_PROBLEM_KINDS = (
    "not_json",
    "not_an_object",
    "missing_key",
    "unexpected_key",
    "schema_copied",
    "status_value",
    "missing_evidence_shape",
    "claims_shape",
    "claim_shape",
    "claim_type",
    "citation_not_supplied",
    "other",
)
_PROBLEM_KIND = (  # the start of each problem text generation._schema_problems writes
    (re.compile(r"not JSON\b"), "not_json"),
    (re.compile(r"answer is not an object$"), "not_an_object"),
    (re.compile(r"missing_evidence is not\b"), "missing_evidence_shape"),
    (re.compile(r"missing "), "missing_key"),
    (re.compile(r"unexpected "), "unexpected_key"),
    (re.compile(r"status is not\b"), "status_value"),
    (re.compile(r"claims is not a list$"), "claims_shape"),
    (re.compile(r"claim \d+ does not have exactly\b"), "claim_shape"),
    (re.compile(r"claim \d+ has a wrong type$"), "claim_type"),
)


def answer_problems(outcome: str, responses: list, supplied: list) -> dict[str, int] | None:
    """The failing checks of a refused answer by kind and count, None for any other outcome.

    ``responses`` are the loop's raw responses (local only), ``supplied`` the passage IDs it had
    supplied; the last response is the answer the loop checked.
    """
    if outcome != "invalid_answer" or not responses:
        return None
    try:
        message = json.loads(responses[-1])
        text = "".join(
            b.get("text", "")
            for b in message.get("content") or []
            if isinstance(b, dict) and b.get("type") == "text"
        )
    except (ValueError, AttributeError):
        return {"other": 1}
    _, problems, outside = generation.validate(text, list(supplied))
    kinds: dict[str, int] = {}
    for problem in problems:
        kind = next((k for p, k in _PROBLEM_KIND if p.match(problem)), "other")
        kinds[kind] = kinds.get(kind, 0) + 1
    if outside:
        kinds["citation_not_supplied"] = len(outside)
    try:
        data = json.loads(text)
    except ValueError:
        data = None
    if isinstance(data, dict) and {"type", "properties"} <= set(data):
        kinds["schema_copied"] = 1
    return kinds or {"other": 1}


def _configured(
    heard: run_progress.Silent = run_progress.SILENT, left: Callable[[], float] | None = None
) -> tuple[tuple, tuple, second_check.SecondCheck, position_check.PositionCheck]:
    """The provider, the source check's judges (#176), the second check (#184) and the check on the asked
    position, both in the mode the server sets for the provider's route; no request can set it. A wrong switch is refused here,
    before any model call. Where the page asked for the run's progress, the provider's client and one
    wrapper of the checks' shared client report to ``heard``. ``left`` is what is left of the
    question's time, which the second and the third check keep to."""
    provider = _provider(heard) if heard.on else _provider()
    listening = heard.client(claim_verifier.shared_client)  # nothing without a recorder
    try:
        judges = claim_verifier.configured(os.environ, **listening)
    except ValueError as exc:
        raise _Refusal(503, "Quellenprüfung falsch eingestellt", str(exc)) from None
    try:
        second = second_check.configured(os.environ, provider[0]["route"], left=left, **listening)
    except ValueError as exc:
        raise _Refusal(503, "Zweite Prüfung falsch eingestellt", str(exc)) from None
    try:
        third = position_check.configured(os.environ, provider[0]["route"], left=left, **listening)
    except ValueError as exc:
        raise _Refusal(503, "Dritte Prüfung falsch eingestellt", str(exc)) from None
    return provider, judges, second, third


def _answering() -> dict:
    """The route and model the settings name, and whether the route is set up: for Claude a key and a
    limit above zero, for the local route settings that can be read. No client is built, nothing is
    asked and nothing of the key is told."""
    route = os.environ.get("TARIFHUB_ANALYST_PROVIDER", "local")
    if route == "claude":
        try:
            limit = float(os.environ.get("TARIFHUB_ANALYST_LIMIT_USD", "0") or 0)
        except ValueError:
            limit = 0.0
        ready = bool(os.environ.get("ANTHROPIC_API_KEY")) and limit > 0
        return {"route": route, "model": generation.MODEL, "configured": ready}
    if route != "local":
        return {"route": None, "model": None, "configured": False}
    model = _local_model()
    try:
        _local_sampling(int(os.environ.get("TARIFHUB_ANALYST_NUM_CTX", str(local_provider.NUM_CTX))), model)
        _schema_hint()
    except (_Refusal, ValueError):
        return {"route": route, "model": model, "configured": False}
    return {"route": route, "model": model, "configured": True}


def _local_model() -> str:
    """The agent's model on the local route: its own setting, then the local model's setting of before,
    then the default."""
    return os.environ.get(
        "TARIFHUB_ANALYST_AGENT_MODEL",
        os.environ.get("TARIFHUB_ANALYST_LOCAL_MODEL", local_provider.AGENT_DEFAULT_MODEL),
    )


class _WholeCall(httpx.BaseTransport):
    """The limit a call is given holds for the call as a whole. httpx bounds each phase by it (the
    connection, the sending, every single read), so a connection that hangs, or an answer that comes in
    drops, could take it several times over, and with it the time of a question (QUESTION_S). A call
    over its limit ends as a time-out; what was under way is left to end by itself, unread."""

    def __init__(self, inner: httpx.BaseTransport) -> None:
        self._inner = inner

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """The whole response, or the time-out."""
        limit = (request.extensions.get("timeout") or {}).get("read")
        reply: Future[httpx.Response] = Future()

        def call() -> None:
            try:
                response = self._inner.handle_request(request)
                body = b"".join(response.stream)
                response.close()
            except BaseException as error:  # noqa: BLE001 - raised again where the call was made
                reply.set_exception(error)
            else:
                reply.set_result(httpx.Response(response.status_code, headers=response.headers, content=body))

        worker = threading.Thread(target=contextvars.copy_context().run, args=(call,), daemon=True)
        worker.start()
        worker.join(limit)
        if not reply.done():
            raise httpx.ReadTimeout("the time of this call is over", request=request)
        return reply.result()

    def close(self) -> None:
        """Close the wrapped transport."""
        self._inner.close()


def _provider(
    heard: run_progress.Silent = run_progress.SILENT,
) -> tuple[dict, object, generation.Config, evidence_agent.ProductBooks]:
    """The configured provider, its client, settings and the product books of that route. ``heard``
    listens to this client's calls, where the page asked for the run's progress.

    Each route keeps its own ledger (``analyst-<route>-ledger.jsonl`` in ``TARIFHUB_ANALYST_BOOKS``):
    a ledger pins its limit and is priced by one route's prices, so the free local route and a
    paid route never share one.
    """
    folder = Path(os.environ.get("TARIFHUB_ANALYST_BOOKS", str(runs_dir() / "books")))
    route = os.environ.get("TARIFHUB_ANALYST_PROVIDER", "local")
    wrap = heard.listening(trace.TracingTransport if trace.tracer() is not None else None)
    if route == "claude":
        key = os.environ.get("ANTHROPIC_API_KEY")
        limit = float(os.environ.get("TARIFHUB_ANALYST_LIMIT_USD", "0") or 0)
        if not key or limit <= 0:
            raise _Refusal(
                503,
                "Claude nicht freigegeben",
                "Es braucht einen Schlüssel für Claude (ANTHROPIC_API_KEY) und eine Kostengrenze über 0 (TARIFHUB_ANALYST_LIMIT_USD).",
            )
        config = generation.Config(effort=CLAUDE_EFFORTS[0])
        books = evidence_agent.ProductBooks(
            ledger=folder / "analyst-claude-ledger.jsonl",
            limit_usd=limit,
            pricing=evidence_agent._prices(config),
        )
        transport: httpx.BaseTransport = _WholeCall(httpx.HTTPTransport())
        if wrap is not None:
            transport = wrap(transport)
        client = generation.client(
            key,
            config,
            http_client=httpx.Client(transport=transport, timeout=config.timeout_s),
        )
        return (
            {"route": "claude", "model": config.model, "base": generation.BASE_URL},
            client,
            config,
            books,
        )
    if route != "local":
        raise _Refusal(
            503, "Provider unbekannt", "TARIFHUB_ANALYST_PROVIDER is local or claude"
        )
    url = os.environ.get("TARIFHUB_ANALYST_OLLAMA", "http://127.0.0.1:11434")
    model = _local_model()
    num_ctx = int(
        os.environ.get("TARIFHUB_ANALYST_NUM_CTX", str(local_provider.NUM_CTX))
    )
    sampling = _local_sampling(num_ctx, model)
    hint = _schema_hint()
    config = generation.Config(model=model)
    free = generation.Pricing(
        input=0,
        output=0,
        cache_write_5m=0,
        cache_write_1h=0,
        cache_read=0,
        source="local inference, no charge",
        retrieved="2026-12-02",
    )
    books = evidence_agent.ProductBooks(
        ledger=folder / "analyst-local-ledger.jsonl", limit_usd=0.0, pricing=free
    )
    client = local_provider.client(
        url,
        num_ctx=num_ctx,
        schema_hint=hint,
        wrap=_WholeCall if wrap is None else lambda inner: wrap(_WholeCall(inner)),
        **sampling,
    )
    provider = {
        "route": "local",
        "model": model,
        "base": url,
        "num_ctx": num_ctx,
        "schema_hint": hint,
        **sampling,  # think (None: not sent), max_output, temperature and seed, as sent
    }
    return provider, client, config, books


def _schema_hint() -> str:
    """How the answer's form is stated while a tool is offered: "schema" (default), "example" (an
    example object instead of the schema; measured on 2026-12-02, see the evidence page) or "0"."""
    raw = os.environ.get("TARIFHUB_ANALYST_SCHEMA_HINT", "schema")
    hint = {"1": "schema", "0": "off"}.get(raw, raw)
    if hint not in ("schema", "example", "off"):
        raise _Refusal(
            503,
            "Provider falsch konfiguriert",
            "TARIFHUB_ANALYST_SCHEMA_HINT is schema, example or 0",
        )
    return hint


# TARIFHUB_ANALYST_THINK: a switch, or a level of the tag (Ollama's /api/show lists its levels)
_THINK = {"true": True, "false": False} | {level: level for level in ("low", "medium", "high", "max")}


def _local_sampling(num_ctx: int, model: str) -> dict:
    """What the local route sends beside the model and the context size, read from the
    environment of this process for every run: Ollama's ``think`` and the longest output (unset:
    what ``local_provider.defaults`` names for this model), temperature and seed (unset: the
    adapter's pinned values). A value that cannot be read refuses the run before any call."""
    own = local_provider.defaults(model)

    def refuse(name: str, allowed: str) -> _Refusal:
        return _Refusal(503, "Provider falsch konfiguriert", f"{name} is {allowed}")

    def number(name: str, default: int, kinds: tuple, allowed: str, least: int):
        raw = os.environ.get(name)
        if raw is None:
            return default
        for kind in kinds:  # a whole number stays one, so "0" is sent as the default is
            try:
                value = kind(raw)
            except ValueError:
                continue
            if value == value and least <= value < float("inf"):  # no NaN, no infinity
                return value
            break
        raise refuse(name, allowed)

    raw = os.environ.get("TARIFHUB_ANALYST_THINK")
    if raw is not None and raw not in _THINK:
        raise refuse("TARIFHUB_ANALYST_THINK", "true, false, low, medium, high or max")
    max_output = number(
        "TARIFHUB_ANALYST_MAX_OUTPUT",
        own["max_output"],
        (int,),
        "a whole number of tokens from 1, below TARIFHUB_ANALYST_NUM_CTX",
        1,
    )
    if max_output >= num_ctx:
        raise refuse(
            "TARIFHUB_ANALYST_MAX_OUTPUT",
            "a whole number of tokens from 1, below TARIFHUB_ANALYST_NUM_CTX",
        )
    return {
        "think": own["think"] if raw is None else _THINK[raw],
        "max_output": max_output,
        "temperature": number(
            "TARIFHUB_ANALYST_TEMPERATURE", 0, (int, float), "a number from 0", 0
        ),
        "seed": number(
            "TARIFHUB_ANALYST_SEED", local_provider.SEED, (int,), "a whole number from 0", 0
        ),
    }


def _loaded(approved: holdout.Approved, permitted: tuple[str, ...]):
    """The verified corpus with the e5 model that ranks a question, built once per approved
    manifest and holdout lock: only the commentaries of the ``permitted`` editions
    (holdout.Lock.permitted) are opened, embedded and ranked, from the request's approved parse
    (never the file read again), and a corpus built from other manifest bytes or under another
    lock (another split, other pinned documents) is never reused."""
    key = (str(approved.root), approved.sha256, approved.lock, permitted)
    if key not in _LOADED:
        try:
            _LOADED.clear()
            _LOADED[key] = run_question._load(approved, editions=permitted)
        except run_question._Stop as stop:
            raise _Refusal(503, "Korpus nicht bereit", str(stop)) from None
    return _LOADED[key]


@app.post(
    "/api/v1/agent-runs",
    response_model=FreshAgentRun,
    summary="A fresh answer of the bounded agent to one brief's question (product books)",
    responses={
        409: {"model": Problem},
        422: {"model": Problem},
        503: {"model": Problem},
    },
)
async def agent_run(body: AgentRunRequest) -> FreshAgentRun:
    """Rank the brief's question afresh (fixed top 5), let the agent search within its bounds and
    answer, book every call in the product books, record the run under its own run ID; one trace
    per run, its root span named by the run ID. Runs wait for each other in threads of their own
    (_RUN_THREADS): however many there are, each is heard from its arrival, and every other route
    still answers."""
    run_id, arrived = new_run_id(), time.monotonic()
    try:
        heard = _PROGRESS.open(body.progress)
    except run_progress.TokenTaken:
        raise _Refusal(409, "Lauf verweigert", "this progress token names another run") from None
    with run_progress.ending(heard, _failure_code):
        try:
            _RUN_THREADS.acquire_on_behalf_of_nowait(run_id)
        except WouldBlock:
            heard.add("waiting")
            with move_on_after(_waits_at_most(arrived)) as waited:
                await _RUN_THREADS.acquire_on_behalf_of(run_id)
            if waited.cancelled_caught:
                raise _waited_too_long() from None
        try:
            return await to_thread.run_sync(_traced_run, body, run_id, heard, arrived, limiter=CapacityLimiter(1))
        finally:
            _RUN_THREADS.release_on_behalf_of(run_id)


def _traced_run(body: AgentRunRequest, run_id: str, heard: run_progress.Silent, arrived: float) -> FreshAgentRun:
    """The run of ``agent_run`` in its own thread, under its one trace."""
    with trace.span(
        "analyst.agent_run",
        "AGENT",
        **{"tarifhub.run_id": run_id, "tarifhub.brief_run_id": body.brief_run_id},
    ) as root:
        response, raw = _agent_run(body, run_id, heard, arrived)
        trace.annotate(
            root,
            **{
                "input.value": response.question,
                "output.value": raw.answer,  # the model's own answer, for the developer
                "tarifhub.provider": response.provider.get("route"),
                "tarifhub.model": response.provider.get("model"),
                "tarifhub.outcome": response.outcome,
                "tarifhub.status": raw.status,
                "tarifhub.searches": len(response.searches),
                "tarifhub.searches.model": response.evidence["searches"]["model"],
                "tarifhub.searches.service": response.evidence["searches"]["service"],
                "tarifhub.searches.by_attempt": _searches_by_attempt(response),
                "tarifhub.calls": len(response.calls),
                "tarifhub.follow_ups": len(response.evidence["follow_ups"]),
                "tarifhub.verification": response.verification["status"],
                "tarifhub.stop_condition": _stop_condition(response),
                "tarifhub.released": response.verification["released"],
                "tarifhub.statements": response.verification["statements"],
                "tarifhub.elapsed_ms": response.elapsed_ms,
            },
        )
    return response


def _failure_code(error: BaseException) -> str:
    """The code of a run that ended in an error: the refusal's status, never its text."""
    status = 503 if isinstance(error, holdout.HoldoutError) else getattr(error, "status", None)
    return f"refused_{status}" if isinstance(error, _Refusal | holdout.HoldoutError) else "error"


class ProgressStep(BaseModel):
    """One step of a run with its time since the start; the other fields are the step's own
    (run_progress.STEPS)."""

    model_config = {"extra": "allow"}
    step: Literal[tuple(run_progress.STEPS)]
    at_ms: int


class ProgressResponse(BaseModel):
    """What a run has done so far."""

    elapsed_ms: int
    steps: list[ProgressStep]


@app.get(
    run_progress.ADDRESS + "/{token}",
    response_model=ProgressResponse,
    summary="What the agent run that sent this token has done so far",
    responses={404: {"model": Problem}},
)
async def agent_run_progress(token: str) -> JSONResponse:
    """The steps of the run so far (run_progress.STEPS), from memory: no statement, nothing one cites,
    no verdict, no probability and no expected total. An unknown or expired token is a 404 that does
    not repeat it."""
    found = _PROGRESS.view(token)
    if found is None:
        body = Problem(
            title="Lauf unbekannt", status=404, detail="no run in memory under this token",
            instance=run_progress.ADDRESS,
        )
        return JSONResponse(body.model_dump(), status_code=404, media_type="application/problem+json")
    return JSONResponse(found, headers={"cache-control": "no-store"})


def _searches_by_attempt(response: AgentRunResponse) -> list[int]:
    """How many searches the model asked for in each attempt, in order."""
    asked = [s["attempt"] for s in response.searches]
    return [asked.count(n) for n in range(1, response.evidence["searches"]["attempts"] + 1)]


def _stop_condition(response: AgentRunResponse) -> str:
    """Why the run ended, in one line for its trace: the outcome, the searches used of those
    allowed (per attempt, where there were several), and how the last generation call was asked
    and why it stopped."""
    last = response.calls[-1] if response.calls else {}
    allowed = response.evidence.get("agent_search_rounds")
    service = response.evidence["searches"]["service"]
    asked = _searches_by_attempt(response)
    searched = f"{sum(asked)} von {allowed} Suchen"
    if len(asked) > 1:
        each = ", ".join(f"Versuch {n}: {count} von {allowed}" for n, count in enumerate(asked, start=1))
        searched = f"{sum(asked)} Suche{'' if sum(asked) == 1 else 'n'} in {len(asked)} Versuchen ({each})"
    return (
        f"{response.outcome}: Modell {searched}, "
        f"Dienst {service} Nachsuche{'' if service == 1 else 'n'}, "
        f"letzter Aufruf tool_choice={last.get('tool_choice')}, "
        f"stop_reason={last.get('stop_reason')}"
    )


def _search_model_ready() -> bool:
    """Whether the search model is in this process already. It is not loaded for the answer."""
    return bool(embedder._cached_embedder.cache_info().currsize)


def _waited_too_long() -> _Refusal:
    """The refusal of a question whose time went by before a model was asked: nothing is booked."""
    return _Refusal(
        503,
        "Zu lange gewartet, das Modell wurde nicht gefragt",
        "Die Frage kann neu gestellt werden. Es ist nichts verbucht.",
    )


def _waits_at_most(arrived: float) -> float:
    """The seconds a question that came at ``arrived`` can still wait before too little is left to ask it."""
    return max(0.0, QUESTION_S - CHECK_S - ATTEMPT_MIN_S - (time.monotonic() - arrived))


@contextlib.contextmanager
def _in_time(lock: threading.Lock | threading.RLock, arrived: float) -> Iterator[None]:
    """``lock``, which an import may hold, waited for no longer than the question that came at ``arrived`` can."""
    if not lock.acquire(timeout=_waits_at_most(arrived)):
        raise _waited_too_long()
    try:
        yield
    finally:
        lock.release()


@contextlib.contextmanager
def _generating(heard: run_progress.Silent, within_s: float) -> Iterator[None]:
    """The one generation at a time, waited for at most ``within_s`` seconds."""
    try:
        with run_progress.one_at_a_time(_AGENT_LOCK, heard, within_s):
            yield
    except run_progress.StillHeld:
        raise _waited_too_long() from None


def _agent_run(
    body: AgentRunRequest, run_id: str, heard: run_progress.Silent = run_progress.SILENT, arrived: float | None = None
) -> tuple[FreshAgentRun, evidence_agent.CaseResult]:
    """The response behind the release gate, and the loop's own result for the trace. ``heard`` is told
    each step where the page asked for the run's progress; it decides nothing. ``arrived`` is when the
    question came, by time.monotonic: its time runs from there, also while it waited for its thread."""
    arrived = time.monotonic() if arrived is None else arrived
    started = time.perf_counter()

    def left() -> float:
        """The seconds of the question's time that are left."""
        return QUESTION_S - (time.monotonic() - arrived)

    def to_ask() -> float:
        """The seconds until the question's last model call has to be over: the rest is the checks'."""
        return left() - CHECK_S

    created = datetime.now(UTC).isoformat(timespec="seconds")
    if not 1 <= len(body.positions) <= _MAX_POSITIONS:
        raise _Refusal(
            422,
            "Auswahl nicht möglich",
            f"name between 1 and {_MAX_POSITIONS} positions",
        )
    try:
        bags = [
            change_brief.bag_code(change_brief.stored_code(p)) for p in body.positions
        ]
    except change_brief.BriefInputError as exc:
        raise _Refusal(422, "Auswahl nicht möglich", str(exc)) from None
    # one approval of the served manifest (the split first, then one read of its bytes): the
    # check, the brief, the persisted comparison and the corpus all read it
    approved = DOCUMENTS.approve()
    _, listed, by_sha = DOCUMENTS.load(approved)
    dates = [e.effective_date for e in listed]
    if (
        body.start.isoformat() not in dates
        or body.end.isoformat() not in dates
        or body.start >= body.end
    ):
        raise _Refusal(
            422,
            "Auswahl nicht möglich",
            "both editions must be in the manifest, the earlier first",
        )
    # the frozen holdout, before the brief, the persisted comparison or the corpus is read
    split_lock = approved.lock
    locked = split_lock.refusal(dates, body.start.isoformat(), body.end.isoformat())
    if locked is not None:
        raise _Refusal(409, _LOCKED_TITLE, locked)
    editions = [d for d in dates if body.start.isoformat() < d <= body.end.isoformat()]
    question = change_brief.brief_question(bags, body.end)
    if body.comparison:  # the briefs the import persisted, with their reason status
        positions, excerpts, revision, quotes, places = _persisted(
            body.comparison, bags, body, approved
        )
        configured = _configured(heard, left)
    else:
        configured = _configured(heard, left)  # a fresh brief runs the e5 model: a wrong switch is refused first
        quotes = []
        try:
            with (
                _in_time(_BUILD_LOCK, arrived),
                _in_time(_E5_LOCK, arrived),
                trace.span(
                    "change_brief.build", "CHAIN", **{"tarifhub.run_id": run_id}
                ),
            ):
                built = change_brief.build(
                    approved, list(body.positions), body.start, body.end
                )
        except change_brief.BriefInputError as exc:
            raise _Refusal(422, "Auswahl nicht möglich", str(exc)) from None
        except change_brief.BriefLocked as exc:
            raise _Refusal(409, _LOCKED_TITLE, str(exc)) from None
        except change_brief.BriefStale as exc:  # as the agent's own cut is refused (F17)
            raise _Refusal(409, "Passagen veraltet", str(exc)) from None
        except change_brief.BriefRefused as exc:
            raise _Refusal(409, "Brief verweigert", str(exc)) from None
        positions = asdict(built)["positions"]
        places = [a.model_dump() for a in anchors(built)]
        excerpts = {
            p.bag_code: [
                change_brief.text_excerpts(t.from_text, t.to_text)
                for t in p.text_changes
            ]
            for p in built.positions
        }
    (provider, client, config, books), (judges, unjudged), second, third = configured
    index = None
    with _generating(heard, _waits_at_most(arrived)):
        if heard.on and not _search_model_ready():
            heard.add("loading")
        with _in_time(_E5_LOCK, arrived):
            loaded = _loaded(approved, split_lock.permitted(dates))
            try:
                run_question._checked(loaded, question, editions)
            except run_question._Stop as stop:
                raise _Refusal(422, "Frage nicht möglich", str(stop)) from None
            if (
                body.comparison
            ):  # the passage index revision the comparison was built on
                index = _open_index(loaded.e5)
                refused = product_index.title_refusal(
                    index,
                    revision,
                    split_lock,
                    {d.sha256: d.title for d in loaded.built.documents},
                    editions,
                )
                if refused is not None:  # as a fresh brief refuses it
                    index.close()
                    raise _Refusal(409, "Brief verweigert", refused)
                retriever = _Serialized(
                    product_index.IndexRetriever(index, revision, lock=split_lock), to_ask
                )
                records = product_index.records(index, revision, lock=split_lock)
                searched = {
                    "source": "passage_index",
                    "schema": product_index.SCHEMA,
                    "revision": revision,
                    "database": _database(),
                }
            else:
                # the same passages as the index's, cut from the corpus in memory
                loaded = replace(
                    loaded,
                    built=product_index.in_memory(loaded.built, approved.root, loaded.e5),
                )
                records = _documented(run_question._records(loaded), loaded.built.passages)
                retriever = None
                searched = {"source": "in_memory_corpus"}
            # every passage names the document it was cut from; one this installation does not
            # serve could open no page: refused before the model is asked and before the
            # in-memory retriever embeds a passage (F17)
            stale = _not_served(records, by_sha)
            if stale is not None:
                if index is not None:
                    index.close()
                raise _Refusal(409, "Passagen veraltet", stale)
            if retriever is None:  # it embeds every passage when it is built: under the lock
                retriever = _Serialized(
                    retrieval.Retriever(loaded.built.passages, product_index.embedder(loaded.e5)), to_ask
                )
        records = _for_a_model(records, approved)
        condition = evidence_agent.CONDITIONS["agent"]
        with trace.span(
            "retrieval.initial",
            "RETRIEVER",
            **{"tarifhub.run_id": run_id, "input.value": question},
        ) as ranked:
            ranking = retriever.rank(
                question, method=run_question.METHOD, editions=editions
            )[: condition.passages]
            trace.annotate(
                ranked,
                **{
                    "output.value": [h.passage_id for h in ranking],
                    "tarifhub.search_source": searched["source"],
                    "tarifhub.index_revision": searched.get("revision"),
                },
            )
        addresses = passage_links.addresses(records)
        ranked = sorted((h.passage_id for h in ranking), key=addresses.__contains__)
        # per position, the passages of the sentences the import's section reading linked come
        # first (a section that names no position is otherwise found by no search), then the
        # brief's anchors; one position at a time, so each keeps evidence within the budget
        first = (
            [product_index.quoted_passages(records, q) for q in quotes]
            if body.comparison
            else None
        )
        # what belongs together (passage_links.py): the brief's anchors on these passages, the
        # passage that dates each position's change and the continuation of an open page end
        placed = passage_links.resolved(positions, records)
        continued = passage_links.continuations(records)
        seeded, dated = [], []
        if body.evidence == "brief":
            seeded = product_evidence.seed(
                placed,
                records,
                editions,
                product_evidence.CANDIDATES,
                first=first,
                # one position alone: its own section before those headed with others. Of several, a
                # section headed with one is often what links them, so their order stays as it was
                own_first=first is not None and len(placed) == 1,
            )
            dated = [
                found
                for p in placed
                if (found := passage_links.validity(p, records))
                and records[found.passage_id]["edition"] in editions
            ]
        select = partial(
            product_evidence.assemble,
            seeded,
            positions=placed,
            first=first,
            validity=[d.passage_id for d in dated],
            continued=continued,
            linking=product_evidence.linking(placed, seeded, records),
        )
        base = [pid for pid, _ in select([], ranked)]
        with (
            trace.span(
                "analyst.follow_up", "CHAIN", **{"tarifhub.run_id": run_id}
            ) as followed,
            trace.searches(evidence_search, initiator="service"),
        ):
            follow_ups = product_evidence.follow_up(
                product_evidence.uncovered(placed, base, records),
                base,
                editions,
                retriever=retriever,
                records=records,
                limits=evidence_search.SearchLimits(),
            )
            trace.annotate(
                followed, **{"output.value": [f.position for f in follow_ups]}
            )
        for f in follow_ups:
            heard.add("code_search", position=f.position, passages=list(f.added))
        initial = select(follow_ups, ranked)
        heard.add("start", passages=run_progress.passages(initial, records))
        supplied = tuple(records[pid] for pid, _ in initial)
        facts = product_evidence.facts(
            positions,
            excerpts,
            follow_ups,
            passages=supplied,
            in_force=passage_links.in_force(dated, supplied),
        )
        task = evidence_agent.AgentTask(
            case_id=run_id,
            question=f"{question}\n\n{facts}",
            editions=tuple(editions),
            passages=supplied,
        )
        # the follow-ups ran once and use rounds of every attempt's own two searches
        limits = evidence_search.SearchLimits(
            max_rounds=evidence_search.SearchLimits().max_rounds - len(follow_ups)
        )
        folder = runs_dir() / "agent" / run_id
        spending = evidence_agent.Spending(
            ledger=books.ledger, baseline=None, baseline_sha256=None, artifacts=folder
        )
        # the Claude route asks again, at the next effort, a question whose answer was lost
        # to thinking (#179); every attempt is its own case in the books, the first under the
        # run's own ID; the local route has no effort and asks once
        efforts = CLAUDE_EFFORTS if provider["route"] == "claude" else (None,)
        attempts: list[tuple[str | None, evidence_agent.CaseResult]] = []

        def time_for_one() -> bool:
            """Whether an attempt still has time now; a lost answer that has none is not asked again, which the
            notice says. A question that never got to ask is refused."""
            if to_ask() >= ATTEMPT_MIN_S:
                return True
            if not attempts:
                raise _waited_too_long()
            return False

        ledger, case = _route_ledgers(books, provider["route"])[_HOLD], run_id
        try:
            for effort in efforts:
                if attempts and (ledger, case) in _NOT_GIVEN_BACK:
                    # the books let nobody write when the first attempt ended: its question waits for them no second time
                    raise ValueError("books_unwritable: the route's books cannot be written")
                case = (
                    run_id if not attempts else f"{run_id}-{effort}"
                )  # one case ID per attempt
                attempt = config if effort is None else replace(config, effort=effort)
                if not time_for_one():
                    break
                with (
                    _comparison_hold(books, provider["route"], case, attempt) as steps,
                    trace.searches(evidence_search, attempt=len(attempts) + 1),
                    heard.searches(evidence_search, records),
                ):
                    if not time_for_one():  # read again: another process may have held the books' lock until now
                        break
                    if attempts:
                        heard.add("again")
                    result = evidence_agent.run_case(
                        replace(task, case_id=case),
                        client=client,
                        # a fresh one per attempt: it follows what the question was supplied
                        retriever=passage_links.LinkedRetriever(
                            retriever, continued, [pid for pid, _ in initial], addresses
                        ),
                        passages=records,
                        clock=time.monotonic,
                        budget_s=AGENT_BUDGET_S,
                        spending=spending,
                        config=attempt,
                        condition="agent",
                        # the product page's model steps share the route's limit
                        matrix_rest_usd=steps,
                        limits=limits,
                        product=books,
                        until=arrived + QUESTION_S - CHECK_S,
                    )
                attempts.append((effort, result))
                if (result.outcome, result.detail) != LOST_TO_THINKING:
                    break
        except ValueError as exc:
            raise _Refusal(409, "Lauf verweigert", _books_say(str(exc))) from None
        finally:
            if index is not None:
                index.close()
    empty = provider["route"] == "claude" and _says_nothing(result)
    if empty:
        outcome, detail = EMPTY_ANSWER
        result = replace(result, outcome=outcome, status=None, detail=detail, answer=None)
    if result.answer is not None:
        heard.add("written", statements=len(result.answer["claims"]))
        heard.add("checking", models=_check_models(judges, second, third))
    else:
        heard.add("failed", code=result.outcome)
    given = dict(initial)
    found = [p for p in result.record.get("supplied", []) if p not in given]
    # the release gate: the code checks, the judges against the verbatim passages, the number guard
    # and the second check; only what they confirm goes into the response, everything into the run
    # record
    with trace.span(
        "claim_verifier.check",
        "EVALUATOR",
        **{"tarifhub.run_id": run_id, "tarifhub.judges": [j.name for j in judges]},
    ) as checked:
        gated = answer_gate.gate(
            result.answer,
            positions=placed,
            records=records,
            supplied=result.record.get("supplied") or list(given),
            excerpts=excerpts,
            anchors=places,
            editions=editions,
            earlier=body.start.isoformat(),
            judges=judges,
            off_reason=unjudged,
            second=second,
            third=third,
            last=answer_gate.PRODUCT,
        )
        full = gated.protocol["verification"]
        again = gated.protocol["second_check"]
        tied = gated.protocol["position_check"]
        source = full["source_check"]
        trace.annotate(
            checked,
            **{
                "tarifhub.source_check": source["status"],
                "tarifhub.withheld": len(full["withheld"]),
                "tarifhub.unconfirmed": len(full["unconfirmed"]),
                "tarifhub.released": gated.verification["released"],
                "tarifhub.second_check": second.mode,
                "tarifhub.second_check_asked": again.get("asked"),
                "tarifhub.second_check_withheld": again.get("withheld"),
                "tarifhub.second_check_latency_s": again.get("latency_s"),
                "tarifhub.second_check_cost_usd": again.get("cost_usd"),
                "tarifhub.position_check": third.mode,
                "tarifhub.position_check_asked": tied.get("asked"),
                "tarifhub.position_check_withheld": tied.get("withheld"),
                "tarifhub.position_check_latency_s": tied.get("latency_s"),
                "tarifhub.position_check_cost_usd": tied.get("cost_usd"),
                "tarifhub.latency_s": source.get("latency_s"),
                "tarifhub.cost_usd": source.get("cost_usd"),
            },
        )

    def passage(pid: str, how: str, rank: int | None) -> Passage:
        p = records[pid]
        return Passage(
            passage_id=pid,
            edition=p["edition"],
            page=p["page"],
            section=p["section"],
            section_title=p["section_title"],
            text=p["text"],
            context=p.get("context"),
            document_sha256=p["document_sha256"],  # the record's own document (F17)
            how=how,
            rank=rank,
        )

    # what the model searched in every attempt, a lost one too; the passages a lost attempt found
    # were not given to the next, so the answer's passages stay those of the last attempt
    searches = [
        {
            "attempt": number,
            "record": public,
            "arguments": private.get("arguments")
            if isinstance(private, dict)
            else None,
        }
        for number, (_, attempt) in enumerate(attempts, start=1)
        for public, private in zip(
            attempt.record.get("searches", []),
            attempt.local.get("searches", []),
            strict=False,
        )
    ]
    last_asked = sum(s["attempt"] == len(attempts) for s in searches)
    keys = (
        "call",
        "tool_choice",
        "counted_input_tokens",
        "usage",
        "cost_usd",
        "stop_reason",
    )
    calls = [
        {**{k: c.get(k) for k in keys}, "effort": effort}
        for effort, attempt in attempts
        for c in attempt.record.get("calls", [])
    ]
    tried = [
        {
            "effort": effort,
            "case": attempt.record.get("case"),
            "outcome": attempt.outcome,
            "detail": attempt.detail,
            "cost_usd": round(
                sum(c.get("cost_usd") or 0.0 for c in attempt.record.get("calls", [])),
                6,
            ),
            "searches": len(attempt.record.get("searches", [])),
        }
        for effort, attempt in attempts
        if effort is not None
    ]
    notice = None
    allowance = f"{config.max_tokens:,}".replace(",", "'")
    if (result.outcome, result.detail) == LOST_TO_THINKING and len(tried) == 1:
        notice = (
            f"Keine Antwort: Claude hat das Ausgabelimit von {allowance} Tokens mit Nachdenken "
            "ausgeschöpft, bevor die Antwort vollständig war. Für einen zweiten Versuch reichte die "
            "Zeit nicht. Der Versuch ist verbucht."
        )
    elif (result.outcome, result.detail) == LOST_TO_THINKING and tried:
        efforts_tried = ", dann ".join(a["effort"] for a in tried)
        notice = (
            f"Keine Antwort: Claude hat das Ausgabelimit von {allowance} Tokens in "
            f"{len(tried)} Versuchen (Effort {efforts_tried}) mit Nachdenken ausgeschöpft, "
            "bevor die Antwort vollständig war. Alle Versuche sind verbucht."
        )
    elif empty:
        notice = (
            "Keine Antwort: Claude hat eine Antwort ohne eine Aussage und ohne einen offenen Punkt "
            "geliefert (keine Aussage, nichts belegt). Sie wird nicht als Antwort gezeigt. Alle "
            "Versuche sind verbucht."
        )
    elif result.detail in _BOOKS_REFUSE and result.outcome == "refused":
        notice = f"Lauf verweigert: {_books_say(result.detail)}"
    elif result.detail in _BOOKS_REFUSE and result.outcome == "persistence_error":
        notice = (
            f"Keine Antwort: {_books_say(result.detail)} "
            "Der Lauf ist nicht vollständig verbucht und aufgezeichnet."
        )
    response = FreshAgentRun(
        run_id=run_id,
        brief_run_id=body.brief_run_id,
        created_at=created,
        provider=provider,
        question=question,
        editions=editions,
        outcome=result.outcome,
        detail=result.detail,
        answer=gated.answer,
        position_links=position_link.of_answer(gated.answer, placed, records),
        passages=[passage(pid, how, n) for n, (pid, how) in enumerate(initial, start=1)]
        + [passage(pid, "search", None) for pid in found],
        searches=[{**s, "arguments": _search_terms(s["arguments"])} for s in searches],
        calls=calls,
        evidence={
            "mode": body.evidence,
            "question": question,
            "facts": facts,
            "facts_version": product_evidence.facts_version(),
            "seeded": seeded,
            # how the passage that dates each position's change was found, and the positions whose
            # dating passage the five places of the start did not hold
            "validity": [asdict(d) for d in dated],
            "dates_without_place": passage_links.without_place(dated, given),
            "continued": {
                pid: after
                for pid, after in continued.items()
                if pid in given or pid in found
            },
            # the brief's passages that the five places of the start did not hold
            "displaced": [pid for pid in seeded if pid not in given],
            "follow_ups": [asdict(f) for f in follow_ups],
            "agent_search_rounds": limits.max_rounds,  # the model's searches, per attempt
            # who searched: the service's follow-ups ran once, before the attempts, and are counted
            # in the budget of each of them; ``model`` counts the model's own search requests over
            # all attempts, ``left`` is what the last attempt did not use
            "searches": {
                "budget": evidence_search.SearchLimits().max_rounds,  # per attempt
                "service": len(follow_ups),
                "model": len(searches),
                "left": limits.max_rounds - last_asked,
                "attempts": len(attempts),
            },
            "search": searched,
            "uncovered": [
                p["bag_code"]
                for p in product_evidence.uncovered(placed, list(given), records)
            ],
        },
        verification=gated.verification,
        cost_usd=round(sum(c.get("cost_usd") or 0.0 for c in calls), 6),
        elapsed_ms=round((time.perf_counter() - started) * 1000),
        books={"ledger": books.ledger.name, "limit_usd": books.limit_usd},
        answer_problems=None  # an empty answer fails no check: it says nothing
        if empty
        else answer_problems(
            result.outcome,
            result.local.get("responses") or [],
            result.record.get("supplied") or list(given),
        ),
        attempts=tried,
        notice=notice,
    )
    record = (
        json.dumps(
            {
                "kind": "agent",
                **response.model_dump(mode="json"),
                # the protocol: the model's own status and raw answer, every verdict with its
                # judge and probability, the gate's decision per statement and what the second
                # judge said; ``shown`` is what the response carried in their place
                "status": result.status,
                "searches": searches,
                **gated.protocol,
                "shown": {"answer": gated.answer, "verification": gated.verification},
                "record": result.record,
                # the records of earlier attempts whose answer was lost to thinking (#179)
                "earlier_records": [a.record for _, a in attempts[:-1]],
            },
            ensure_ascii=False,
            indent=1,
            default=str,
        )
        + "\n"
    )
    try:
        folder.mkdir(parents=True, exist_ok=True)
        _save(runs_dir() / f"{run_id}.json", record)
    except OSError as exc:  # a full disk: the reader still gets the answer that is paid for, or why there is none
        _TERMINAL.warning("The record of the run %s cannot be saved: %s", run_id, type(exc).__name__)
        if result.answer is None and notice is None:  # the page would say that the run is recorded
            told = f"Keine Antwort: {_ended(result.outcome, result.detail)}. Der Lauf ist nicht vollständig verbucht und aufgezeichnet."
            response = response.model_copy(update={"notice": told})
    return response, result


def _check_models(judges: Sequence, *checks: second_check.SecondCheck | position_check.PositionCheck) -> int:
    """How many different models can be asked about a statement: a judge, the second or the third check without its key
    asks none."""
    models = {j.model for j in judges if getattr(j, "_key", "a judge that needs none")}
    models |= {c.about["model"] for c in checks if c.mode != "baseline" and getattr(c.ask, "key", None)}
    return len({claim_verifier._bare(m) for m in models})


def _search_terms(arguments: object) -> dict | None:
    """What a response shows of the model's own search request: its terms and editions. What it says
    it is seeking is a sentence about the tariff that no check reads, so it is left out."""
    if not isinstance(arguments, dict):
        return None
    return {k: arguments[k] for k in ("query", "editions") if k in arguments}


# --------------------------------------------------------------------------- #
# The edition import and its persisted comparisons (ADR-035, accepted): a browser action starts
# a job (edition_import.py) that runs in a thread of this process, one at a time; the console
# follows its steps and then reads the comparison and each position's brief from the store.
# --------------------------------------------------------------------------- #

_IMPORT_LOCK = threading.Lock()  # one import at a time in this process
_STORE_READY = {"interrupted": None}


def _store() -> analyst_store.Store:
    """The store on a fresh connection (closed by the caller); 503 when none is configured."""
    url = analyst_store.url_from_environment()
    if url is None:
        raise _Refusal(
            503,
            "Speicher nicht eingerichtet",
            "set TARIFHUB_ANALYST_STORE_URL; a native start uses a sqlite:/// URL "
            "(docs/agents/change-analyst.md, section Start)",
        )
    store = analyst_store.Store(url)
    if (
        _STORE_READY["interrupted"] is None
    ):  # once per process: jobs a restart cut short
        _STORE_READY["interrupted"] = store.interrupt_running()
    return store


def _open_index(e5) -> object:
    """The product passage index (in the store's database), with the process's e5 model."""
    url = analyst_store.url_from_environment()
    if url is None:
        raise _Refusal(
            503, "Suchindex nicht eingerichtet", "no store database configured"
        )
    return product_index.open_index(url, e5)


def _database() -> str:
    """The kind of database the store (and with it the passage index) lives in, for the console."""
    url = analyst_store.url_from_environment() or ""
    return "sqlite" if url.startswith("sqlite:") else "postgres"


def _embedder():
    """The process's e5 model alone (run_question._e5, loaded once): no corpus is built for it,
    so no commentary is opened (issue #92: an import reads no edition but its own)."""
    try:
        return run_question._e5()
    except run_question._Stop as stop:
        raise _Refusal(503, "Suchmodell nicht bereit", str(stop)) from None


def _reader() -> section_reader.OllamaReader:
    """The local model that reads the commentary sections (the agent's Ollama server). Its model
    is the local model's setting or ``local_provider.DEFAULT_MODEL``, never the agent's own
    setting or default: a stored comparison's key holds this model's name (ADR-035)."""
    return section_reader.OllamaReader(
        os.environ.get("TARIFHUB_ANALYST_OLLAMA", "http://127.0.0.1:11434"),
        os.environ.get("TARIFHUB_ANALYST_LOCAL_MODEL", local_provider.DEFAULT_MODEL),
        num_ctx=int(
            os.environ.get("TARIFHUB_ANALYST_NUM_CTX", str(local_provider.NUM_CTX))
        ),
    )


def _payloads(built: change_brief.Brief, start: date, end: date) -> dict[str, dict]:
    """One JSON payload per position of a brief: the position, its anchors, its frozen records
    and its text excerpts (what the console shows for one position)."""
    marks = anchors(built)
    refs = frozen_refs(built, start, end)
    out = {}
    for item in built.positions:
        out[item.bag_code] = {
            "item": asdict(item),
            "anchors": [a.model_dump() for a in marks if a.position == item.bag_code],
            "records": [r.model_dump() for r in refs.get(item.bag_code, [])],
            "excerpts": [
                list(change_brief.text_excerpts(t.from_text, t.to_text))
                for t in item.text_changes
            ],
            "from": start.isoformat(),
            "to": end.isoformat(),
        }
    return out


def _persisted(
    key: str, bags: list[str], body, approved: holdout.Approved
) -> tuple[list[dict], dict, int, list[list[dict]], list[dict]]:
    """The persisted briefs of ``bags`` in comparison ``key``, their excerpts, the index revision
    the comparison was built on, the sentences its section reading linked and the places in the
    official documents (``anchors``); refused (409) before any brief of it is read when the
    frozen holdout does not let the comparison out (_refuse_locked, under the request's
    ``approved`` manifest), and when the selection does not match."""
    with _store() as store:
        found = store.comparison(key)
        if found is None:
            raise _Refusal(404, "Vergleich unbekannt", f"no stored comparison {key}")
        _refuse_locked(found, approved)
        again = (
            f"Bitte die Fassung {found['to_edition']} noch einmal importieren («Erneut "
            "importieren», oder POST /api/v1/imports mit "
            f'{{"edition": "{found["to_edition"]}"}}); gespeicherte Lesungen des Kommentars '
            "werden wiederverwendet."
        )
        if found["summary"]["index"].get("schema") != product_index.SCHEMA:
            # its revision number names other passages in today's index (#186)
            raise _Refusal(
                409,
                "Vergleich veraltet",
                "Dieser Vergleich gehört zu einem früheren Suchindex mit anders geschnittenen "
                f"Kommentarpassagen. {again}",
            )
        derivation = (found["summary"].get("derivation") or {}).get("brief_version")
        if derivation != edition_import.BRIEF_VERSION:
            # its briefs read other passages than the agent would search (F08): never mixed
            raise _Refusal(
                409,
                "Vergleich veraltet",
                "Die Briefs dieses Vergleichs stammen aus einer früheren Auswertung (Version "
                f"{derivation}, heute {edition_import.BRIEF_VERSION}). {again}",
            )
        if (found["from_edition"], found["to_edition"]) != (
            body.start.isoformat(),
            body.end.isoformat(),
        ):
            raise _Refusal(
                422,
                "Auswahl nicht möglich",
                "the editions differ from the comparison's",
            )
        payloads = {b: store.brief(key, b) for b in bags}
    missing = [b for b, p in payloads.items() if p is None]
    if missing:
        raise _Refusal(
            422,
            "Auswahl nicht möglich",
            f"not among the comparison's changed positions: {', '.join(missing)}",
        )
    positions = [payloads[b]["item"] for b in bags]
    excerpts = {b: [tuple(x) for x in payloads[b]["excerpts"]] for b in bags}
    # per position, the sentences the section reading linked as the reason or the description of
    # a change: the agent starts from their passages, one position at a time (_agent_run)
    quotes = [
        [
            q
            for change in payloads[b]["reason"]["changes"]
            for q in (*change.get("reasons", ()), *change.get("statements", ()))
        ]
        for b in bags
    ]
    places = [a for b in bags for a in payloads[b]["anchors"]]
    return positions, excerpts, found["summary"]["index"]["revision"], quotes, places


class ImportRequest(BaseModel):
    """The edition to import (it must be listed in the manifest after a stored one)."""

    edition: date


class ImportJob(BaseModel):
    """One import job: its steps as far as they ran, its status and, at its end, its report, as
    the job allow-list lets them out (edition_import.public_job: counts, ISO dates, section keys
    and error codes, no text of an exception, of the import child or of a document)."""

    job_id: str
    edition: str
    created_at: str
    finished_at: str | None
    status: (
        str  # running, done, partial (a section could not be read), failed, interrupted
    )
    steps: list[dict]
    report: dict | None


class ComparisonInfo(BaseModel):
    """A persisted comparison and its summary (counts, coverage, sources, readings)."""

    comparison_key: str
    from_edition: str
    to_edition: str
    created_at: str
    job_id: str
    summary: dict
    # False for a comparison built by an earlier derivation (BRIEF_VERSION): a re-import of the
    # same edition builds the current one from the cached readings
    current: bool = True


class PositionRow(BaseModel):
    """One affected position of a comparison, as the overview lists it."""

    code: str
    status: str  # changed, added, removed or unchanged (values unchanged, text changed)
    reason_status: str  # documented, described, mixed, not_found, conflicting or error
    designation: str | None
    changes: list[
        str
    ]  # the kinds of its changes: tax_points, field, added, removed, text
    reason_counts: dict[
        str, int
    ] = {}  # its changes per reason status (empty before v2)


class ComparisonView(BaseModel):
    """A persisted comparison with every affected position."""

    comparison: ComparisonInfo
    positions: list[PositionRow]
    # True only for the reading Erhan judged on 24 December 2026, by its content (judged_reading):
    # beside any other the console shows no count of confirmed reasons
    reading_judged: bool


class PositionView(BaseModel):
    """One position's persisted brief: the position, its anchors, frozen records, text
    excerpts and the reason status from the section readings."""

    comparison_key: str
    code: str
    item: dict
    anchors: list[Anchor]
    records: list[FrozenRef]
    excerpts: list[tuple[str, str]]
    reason: dict
    from_edition: str
    to_edition: str
    # False for a brief stored by an earlier derivation: its coverage then carries the model's
    # reason status (overwritten before 2026-12-03); a re-import builds the current one
    current: bool = True
    reading_judged: bool  # of the whole comparison, as in ComparisonView


def _run_import(job_id: str, edition: date) -> None:
    """The job's thread: the steps of edition_import.run, one trace per job. The job approves
    the manifest itself; its passage index embeds with the process's e5 model, loaded alone
    (_embedder): no corpus of any edition is built for it. A failure is kept, in the job and in
    its trace, as a code of edition_import.ERRORS and the exception's class, never as its text."""
    manifest = manifest_path()
    with (
        _IMPORT_LOCK,
        trace.span(
            "analyst.import",
            "CHAIN",
            **{"tarifhub.job_id": job_id, "input.value": edition.isoformat()},
        ) as root,
    ):
        store = index = None
        started = False  # whether edition_import.run took the job over (it records its failure)
        try:
            store = _store()
            with _E5_LOCK:
                e5 = _embedder()
            index = _open_index(e5)
            reader = _reader()
            answering = _answering()
            chosen = import_reader.chosen(
                os.environ, claude_ready=answering["route"] == "claude" and answering["configured"]
            )
            started = True
            report = edition_import.run(
                job_id,
                edition,
                manifest=manifest,
                db_url=get_settings().db_url,
                store=store,
                index=index,
                reader=reader,
                model=reader.model_id,
                payloads=_payloads,
                e5_lock=_E5_LOCK,
                chosen=chosen,
            )
            trace.annotate(root, **{"output.value": report.get("added")})
        except Exception as exc:  # noqa: BLE001 - recorded in the job; the thread ends
            # the job and its trace keep a code (edition_import.ERRORS) and the exception's
            # class, never its text: it can quote a document
            code = "internal_error" if started else "setup_failed"
            job = store.job(job_id) if store is not None else None
            if job is not None and job["status"] == "running":  # it could not record its end
                store.update_job(
                    job_id,
                    job["steps"],
                    status="failed",
                    report={"error": {"code": code, "step": None}},
                )
            elif job is not None:  # it recorded its own failure: the code it gave
                recorded = edition_import.public_job(job)["report"] or {}
                code = recorded.get("error", {}).get("code", code)
            trace.annotate(
                root,
                **{"tarifhub.error": code, "tarifhub.error_class": type(exc).__name__},
            )
        finally:
            for handle in (index, store):
                if handle is not None:
                    handle.close()


@app.post(
    "/api/v1/imports",
    response_model=ImportJob,
    status_code=202,
    summary="Start the import of an approved edition and its automatic processing (ADR-035)",
    responses={
        409: {"model": Problem},
        422: {"model": Problem},
        503: {"model": Problem},
    },
)
def start_import(body: ImportRequest) -> ImportJob:
    """Start a job for an edition the manifest lists after the first one and the frozen holdout
    does not lock (409 otherwise, before anything is read); it runs in the background and its
    steps are read with ``GET /api/v1/imports/latest``."""
    approved = DOCUMENTS.approve()  # one approval for the request (the job approves its own)
    _, listed, _ = DOCUMENTS.load(approved)
    dates = [e.effective_date for e in listed]
    if body.edition.isoformat() not in dates[1:]:
        raise _Refusal(
            422,
            "Fassung nicht importierbar",
            "the edition must be listed in the manifest after the first one",
        )
    locked = approved.lock.why(body.edition.isoformat())
    if locked is not None:
        raise _Refusal(409, _LOCKED_TITLE, locked)
    with _store() as store:
        try:
            job_id = store.start_job(body.edition.isoformat())
        except analyst_store.Busy as exc:
            raise _Refusal(409, "Import läuft bereits", str(exc)) from None
        job = store.job(job_id)
    threading.Thread(
        target=_run_import, args=(job_id, body.edition), name=job_id, daemon=True
    ).start()
    return ImportJob(**edition_import.public_job(job))


@app.get(
    "/api/v1/imports",
    response_model=list[ImportJob],
    summary="Every import job, newest first, with its steps and report",
    responses={503: {"model": Problem}},
)
def imports() -> list[ImportJob]:
    """The jobs the store holds: the record of every import and of every repeated one, but none
    of an edition the frozen holdout locks (_visible_jobs), each through the job allow-list
    (edition_import.public_job)."""
    with _store() as store:
        return [
            ImportJob(**edition_import.public_job(job)) for job in _visible_jobs(store.jobs())
        ]


@app.get(
    "/api/v1/imports/latest",
    response_model=ImportJob,
    summary="The latest import job with its steps",
    responses={404: {"model": Problem}, 503: {"model": Problem}},
)
def latest_import() -> ImportJob:
    """The newest job, running or ended, of an edition the frozen holdout does not lock, through
    the job allow-list (edition_import.public_job)."""
    with _store() as store:
        job = store.job()
        if job is not None:
            split_lock = DOCUMENTS.lock()  # one approval for the request
            if not _visible_jobs([job], split_lock):
                job = next(iter(_visible_jobs(store.jobs(), split_lock)), None)
    if job is None:
        raise _Refusal(404, "Kein Import", "no import has been started")
    return ImportJob(**edition_import.public_job(job))


def _visible_jobs(jobs: list[dict], split_lock: holdout.Lock | None = None) -> list[dict]:
    """The import jobs of editions the frozen holdout does not lock: a job stored before the lock
    keeps section keys and reading problems of its edition's commentary in its steps."""
    split_lock = DOCUMENTS.lock() if split_lock is None else split_lock
    return [j for j in jobs if split_lock.reason(j["edition"]) is None]


def _info(stored: dict) -> ComparisonInfo:
    derivation = (stored["summary"].get("derivation") or {}).get("brief_version")
    return ComparisonInfo(**stored, current=derivation == edition_import.BRIEF_VERSION)


def _manifest_dates(approved: holdout.Approved) -> list[str]:
    """The effective dates the approved manifest lists, oldest first."""
    _, listed, _ = DOCUMENTS.load(approved)
    return [e.effective_date for e in listed]


def _unserved(split_lock: holdout.Lock, dates: list[str], stored: dict) -> str | None:
    """Why the frozen holdout does not let a persisted comparison out, or None (it may have been
    stored before the lock). Its span may reach a locked edition (``dates``: the manifest's),
    whose documents its briefs quote. And each document it was built from, as its summary names
    them (sources: SHA-256, edition, stated dates), must pass the lock whatever the manifest in
    force lists under those dates now (holdout.Lock.provenance): a comparison that names none,
    or one that cannot be checked, is not served either."""
    locked = split_lock.refusal(dates, stored["from_edition"], stored["to_edition"])
    if locked is not None:
        return locked
    summary = stored.get("summary")
    provenance = split_lock.provenance(
        summary.get("sources") if isinstance(summary, dict) else None
    )
    if provenance == "locked":
        return "the comparison was built from a document the frozen holdout locks: locked"
    if provenance != "permitted":
        return "the documents the comparison was built from cannot be checked: not served"
    return None


def _refuse_locked(stored: dict | None, approved: holdout.Approved | None = None) -> None:
    """Refuse (409) a persisted comparison the frozen holdout does not let out (_unserved), under
    one approval of the served manifest (``approved``, the request's, else one read now)."""
    if stored is None:
        return
    approved = DOCUMENTS.approve() if approved is None else approved
    unserved = _unserved(approved.lock, _manifest_dates(approved), stored)
    if unserved is not None:
        raise _Refusal(409, _LOCKED_TITLE, unserved)


@app.get(
    "/api/v1/comparisons",
    response_model=list[ComparisonInfo],
    summary="The comparisons the imports persisted, newest first",
    responses={503: {"model": Problem}},
)
def comparisons() -> list[ComparisonInfo]:
    """Every persisted comparison with its summary, but none the frozen holdout does not let out
    (_unserved: a locked span, or sources it locks or cannot check)."""
    approved = DOCUMENTS.approve()  # one approval for the request
    split_lock, dates = approved.lock, _manifest_dates(approved)
    with _store() as store:
        return [_info(c) for c in store.comparisons() if _unserved(split_lock, dates, c) is None]


@app.get(
    "/api/v1/comparisons/{key}",
    response_model=ComparisonView,
    summary="One persisted comparison with every affected position",
    responses={404: {"model": Problem}, 409: {"model": Problem}, 503: {"model": Problem}},
)
def comparison(
    key: Annotated[str, PathParam(pattern=r"^[0-9a-f]{64}$")],
) -> ComparisonView:
    """The comparison's summary and its positions with their reason status."""
    with _store() as store, store.snapshot():
        found = store.comparison(key)
        if found is None:
            raise _Refusal(404, "Vergleich unbekannt", f"no stored comparison {key}")
        _refuse_locked(found)
        rows, briefs = store.positions(key), store.briefs(key)
    return ComparisonView(
        comparison=_info(found),
        positions=[PositionRow(**r) for r in rows],
        reading_judged=judged_reading.is_judged(found["summary"], briefs),
    )


@app.get(
    "/api/v1/comparisons/{key}/positions/{code}",
    response_model=PositionView,
    summary="One position's persisted brief with its reason status and anchors",
    responses={404: {"model": Problem}, 409: {"model": Problem}, 503: {"model": Problem}},
)
def comparison_position(
    key: Annotated[str, PathParam(pattern=r"^[0-9a-f]{64}$")],
    code: Annotated[str, PathParam(pattern=r"^\d{4}\.\d{2}$")],
) -> PositionView:
    """The brief the import stored for one position (BAG notation). A sentence of the commentary that holds
    the rest of a heading or a footnote's digit carries beside its stored text what the page shows
    (shown_sentence)."""
    with _store() as store, store.snapshot():
        found = store.comparison(key)
        _refuse_locked(found)
        briefs = store.briefs(key)
    payload = briefs.get(code)
    if found is None or payload is None:
        raise _Refusal(404, "Position unbekannt", f"{code} is not in comparison {key}")
    return PositionView(
        comparison_key=key,
        code=code,
        item=payload["item"],
        anchors=payload["anchors"],
        records=payload["records"],
        excerpts=[tuple(x) for x in payload["excerpts"]],
        reason=shown_sentence.with_shown(payload["reason"], _printed),
        from_edition=payload["from"],
        to_edition=payload["to"],
        current=payload["reason"].get("brief_version") == edition_import.BRIEF_VERSION,
        reading_judged=judged_reading.is_judged(found["summary"], briefs),
    )


# --------------------------------------------------------------------------- #
# The evidence answer (Belegantwort): built by code from stored, checked evidence. No provider,
# no release gate, no judge and no language model is on this path; the second step's simple
# search embeds its query with the e5 model of the passage index and decides nothing shown.
# --------------------------------------------------------------------------- #

_EVIDENCE_APPROVALS = (
    Path(__file__).resolve().parents[2]
    / "docs"
    / "evidence"
    / "2026-12-20-evidence-answer"
    / "approvals.json"
)
# every other changed position, the two rows of the first file that Erhan read again (evidence_answer.merged) and the forms
# of the short statements at the top
_EVIDENCE_APPROVALS_CHANGED = _EVIDENCE_APPROVALS.parents[1] / "2026-12-25-second-round-fixes" / "approvals.json"
# exactly the file that build_approvals.py wrote from his answers and that the tests hold to them: any other grants
# nothing. After a new decision, run that script and pin the new file here
_EVIDENCE_APPROVALS_CHANGED_SHA256 = "b4fa10d2e5c7f16f8bc78249c3070fd3dba036c35a76180514ede8a4bf810903"
_EVIDENCE_POSITION = re.compile(r"^[0-9]{4}\.[0-9]{2}$")  # these digits alone: \d takes those of every script
_EVIDENCE_KEEP = 64  # the answers a search step may still name
_EVIDENCE_ANSWERS: dict[str, tuple[str, list[str]]] = {}
_EVIDENCE_SHEETS: dict[str, dict[str, dict[str, tuple[str, str | None]]]] = {}
_EVIDENCE_LINES: dict[tuple[str, int], list[tuple[str, ...]]] = {}
_EVIDENCE_WORDS: dict[tuple[str, int], list[str]] = {}
_EVIDENCE_LACKS: dict[tuple[str, str], bool] = {}
_PRINTED_LISTS: dict[str, list_check.PrintedList] = {}
_EVIDENCE_LOCK = threading.Lock()
_PRINTED_LOCK = threading.Lock()  # one reading of a whole list at a time
_INDEX_ERROR = product_index.pi.PassageIndexError  # a revision or document the index cannot serve


def _evidence_question(body: object) -> tuple[str, list[str]]:
    """The comparison and the one or two positions asked, or a fixed refusal (422) that echoes
    nothing of the request."""
    refused = _Refusal(
        422,
        "Auswahl nicht möglich",
        "name a stored comparison (64 hex digits) and one or two positions in the BAG notation",
    )
    if not isinstance(body, dict) or set(body) != {"comparison", "positions"}:
        raise refused
    key, positions = body["comparison"], body["positions"]
    if not (isinstance(key, str) and _SHA256.fullmatch(key)):
        raise refused
    if not (
        isinstance(positions, list)
        and 1 <= len(positions) <= 2
        and all(isinstance(p, str) and _EVIDENCE_POSITION.fullmatch(p) for p in positions)
        and len(set(positions)) == len(positions)
    ):
        raise refused
    return key, sorted(positions)


def _evidence_records(url: str, revision: int, split_lock: holdout.Lock) -> dict[str, dict]:
    """The commentary passages of the index revision that the request's lock admits, read with
    ports that refuse any model (evidence_answer.NoModel). Read on every request, never cached:
    a lock that changes between requests is always the one applied."""
    index = product_index.ProductIndex.open(
        url,
        embedder=evidence_answer.NoModel(),
        count_passage_tokens=evidence_answer.NoModel(),
        count_query_tokens=evidence_answer.NoModel(),
        settings=None,
    )
    try:
        return product_index.records(index, revision, lock=split_lock)
    finally:
        index.close()


def _sheet_rows(data: bytes) -> dict[str, dict[str, tuple[str, str | None]]]:
    """Every row of the German sheet by its position, every column under its header as workbook_row reads it: the cell and
    its stored text, "" where the file holds the cell without a value, None where it does not hold the cell.
    A row stands under its stored code and, where no other row has the same number, in the BAG notation."""
    from openpyxl.utils import get_column_letter  # noqa: PLC0415 - only the workbook's readers need it

    title, header, rows = _german_rows(data)
    columns = [(name, get_column_letter(i + 1)) for i, name in enumerate(header) if name and header.index(name) == i]
    cells = {code: {name: f"{letter}{number}" for name, letter in columns} for code, (number, _) in rows.items()}
    stored = stored_texts(data, title, [ref for refs in cells.values() for ref in refs.values()], empty="")
    read = {code: {name: (ref, stored[ref]) for name, ref in refs.items()} for code, refs in cells.items()}
    by_number = collections.Counter(change_brief.bag_code(code) for code in read)
    printed = {change_brief.bag_code(code): row for code, row in read.items() if by_number[change_brief.bag_code(code)] == 1}
    return {**printed, **read}


def _evidence_rows(approved: holdout.Approved) -> evidence_answer.RowReader:
    """The reader of one workbook row for one request: the document must be one the request's
    manifest serves and its lock lets out, checked on every read; the rows themselves, read once from the
    hash-checked bytes (_sheet_rows), are kept by the document's SHA-256, since those bytes cannot
    change under their hash. None: not readable."""
    _, _, by_sha = DOCUMENTS.load(approved)

    def row(sha256: str, position: str) -> dict[str, tuple[str, str | None]] | None:
        served = by_sha.get(sha256)
        if served is None:
            return None
        if approved.lock.why(served[1].edition) or approved.lock.why_document(sha256):
            return None
        if sha256 not in _EVIDENCE_SHEETS:
            try:
                data, document = DOCUMENTS.verified(sha256, approved)
                if document.kind != "full_list_xlsx":
                    return None
                _EVIDENCE_SHEETS[sha256] = _sheet_rows(data)
            except _Refusal:
                return None
        return _EVIDENCE_SHEETS[sha256].get(position)

    return row


def _evidence_lines(approved: holdout.Approved) -> evidence_answer.PageLines:
    """The reader of one commentary page's lines of words for one request (pdftotext on the
    hash-checked bytes, evidence_cut.PdfLayout), so that an approved sentence is shown as printed:
    the document must be one the request's manifest serves and its lock lets out, checked on every
    read; the lines are kept by SHA-256 and page, since those bytes cannot change under their
    hash. None: not readable, and the stored text is shown."""
    _, _, by_sha = DOCUMENTS.load(approved)

    def lines(sha256: str, page: int) -> list[tuple[str, ...]] | None:
        served = by_sha.get(sha256)
        if served is None:
            return None
        if approved.lock.why(served[1].edition) or approved.lock.why_document(sha256):
            return None
        if (sha256, page) not in _EVIDENCE_LINES:
            try:
                data, _ = DOCUMENTS.verified(sha256, approved)
                read = evidence_cut.PdfLayout({sha256: data}).lines(sha256, page)
            except (_Refusal, RuntimeError, OSError, ET.ParseError, subprocess.SubprocessError):
                return None
            _EVIDENCE_LINES[(sha256, page)] = [line.words for line in read]
        return _EVIDENCE_LINES[(sha256, page)]

    return lines


class _EvidenceFiles:
    """The official files for one request (evidence_answer.Originals): each document must be one the
    request's manifest serves and its lock lets out, checked on every read. What is read of the hash-checked
    bytes is kept by the document's SHA-256, since those bytes cannot change under their hash."""

    def __init__(self, approved: holdout.Approved) -> None:
        self._approved = approved
        _, _, by_sha = DOCUMENTS.load(approved)
        self._served = {
            sha: document
            for sha, (_, document) in by_sha.items()
            if not approved.lock.why(document.edition) and not approved.lock.why_document(sha)
        }

    def document(self, kind: str, edition: str) -> tuple[str, str | None] | None:
        """The SHA-256 and the address of the edition's one file of this kind, or None."""
        found = [(sha, d.bag_url) for sha, d in self._served.items() if (d.kind, d.edition) == (kind, edition)]
        return found[0] if len(found) == 1 else None

    def words(self, document_sha256: str, page: int) -> list[str] | None:
        """The words of one PDF page in reading order, or None when it cannot be read."""
        if document_sha256 not in self._served:
            return None
        if (document_sha256, page) not in _EVIDENCE_WORDS:
            try:
                data, _ = DOCUMENTS.verified(document_sha256, self._approved)
                _, _, words = page_words(data, page)
            except (_Refusal, OSError, ET.ParseError, subprocess.SubprocessError):
                return None
            _EVIDENCE_WORDS[(document_sha256, page)] = [w[0] for w in words]
        return _EVIDENCE_WORDS[(document_sha256, page)]

    def lacks(self, document_sha256: str, position: str) -> bool:
        """The whole file was read and holds the position nowhere: every row of a workbook's German sheet,
        every page of a PDF. False where it could not be read."""
        document = self._served.get(document_sha256)
        if document is None:
            return False
        if (document_sha256, position) not in _EVIDENCE_LACKS:
            try:
                data, _ = DOCUMENTS.verified(document_sha256, self._approved)
                held = _workbook_codes(data) if document.kind == "full_list_xlsx" else _printed_codes(data)
            except (_Refusal, OSError, subprocess.SubprocessError):
                return False
            _EVIDENCE_LACKS[(document_sha256, position)] = bool(held) and position not in held
        return _EVIDENCE_LACKS[(document_sha256, position)]


def _printed_list(approved: holdout.Approved, sha256: str) -> list_check.PrintedList | None:
    """The entries of a list's PDF for one request: the document must be one the request's manifest serves and its lock lets
    out, and its file must hold the bytes of the SHA-256, checked on every request; what is read of those bytes is kept by it.
    None: not readable, and nothing is kept of a failed reading."""
    data = _present(approved, sha256)
    if data is None:
        return None
    with _PRINTED_LOCK:
        if sha256 not in _PRINTED_LISTS:
            try:
                _PRINTED_LISTS[sha256] = list_check.read(data)
            except (RuntimeError, OSError, ET.ParseError, subprocess.SubprocessError):
                return None
        return _PRINTED_LISTS[sha256]


def _edition(approved: holdout.Approved, files: _EvidenceFiles, edition: str) -> list_check.Edition | None:
    """The workbook and the PDF of an edition, both read whole, or None while one of them is not there with the bytes of its
    SHA-256, cannot be read, or holds no position at all. The rows are those the answers read (_EVIDENCE_SHEETS), kept by the document's SHA-256."""
    served = [files.document(kind, edition) for kind in ("full_list_xlsx", "full_list_pdf")]
    if None in served:
        return None
    book, pdf = (list_check.File(kind, edition, *one) for kind, one in zip(("full_list_xlsx", "full_list_pdf"), served, strict=True))
    data = _present(approved, book.sha256)
    printed = _printed_list(approved, pdf.sha256) if data is not None else None
    if printed is None:
        return None
    if book.sha256 not in _EVIDENCE_SHEETS:
        try:
            _EVIDENCE_SHEETS[book.sha256] = _sheet_rows(data)
        except _Refusal:
            return None
    rows = _EVIDENCE_SHEETS[book.sha256]
    return list_check.Edition((book, pdf), rows, printed) if rows and printed.entries else None


def _present(approved: holdout.Approved, sha256: str) -> bytes | None:
    """The hash-checked bytes of a document the request's manifest serves and its lock lets out, or None. The two files of the
    list are compared only while both can be opened: a place shown must have an original behind its link."""
    served = DOCUMENTS.load(approved)[2].get(sha256)
    if served is None or approved.lock.why(served[1].edition) or approved.lock.why_document(sha256):
        return None
    try:
        return DOCUMENTS.verified(sha256, approved)[0]
    except _Refusal:
        return None


def _workbook_codes(data: bytes) -> set[str]:
    """Every position of the workbook's German sheet in the BAG notation."""
    return {change_brief.bag_code(code) for code in _german_rows(data)[2]}


def _printed_codes(data: bytes) -> set[str]:
    """Every position number a PDF prints on any page."""
    result = subprocess.run(["pdftotext", "-", "-"], input=data, capture_output=True, check=False, timeout=120)
    if result.returncode != 0:
        return set()
    return set(evidence_answer.POSITION_NUMBER.findall(result.stdout.decode("utf-8", "replace")))


def _evidence_approvals(key: str) -> dict:
    """The approvals in effect: the file TARIFHUB_EVIDENCE_APPROVALS names, alone, else the two of the
    evidence folder, the second beside the first (evidence_answer.merged: a second file that touches what
    the first decided, beyond the two rows it may replace, grants nothing). A file that cannot be read, or that
    is for another comparison, grants nothing."""
    named = os.environ.get("TARIFHUB_EVIDENCE_APPROVALS")
    if named:
        return _approvals_file(Path(named), key)
    first = _approvals_file(_EVIDENCE_APPROVALS, key)
    second = _approvals_file(_EVIDENCE_APPROVALS_CHANGED, key, _EVIDENCE_APPROVALS_CHANGED_SHA256)
    return evidence_answer.merged(first, second if "schema" in second else None)


def _approvals_file(path: Path, key: str, sha256: str | None = None) -> dict:
    """One approvals file for this comparison, and only the pinned one where its SHA-256 is given."""
    try:
        read = path.read_bytes()
        data = json.loads(read.decode("utf-8"))
    except (OSError, ValueError):
        return {"rows": []}
    if sha256 is not None and hashlib.sha256(read).hexdigest() != sha256:
        return {"rows": []}
    if (
        not isinstance(data, dict)
        or data.get("schema") != evidence_answer.APPROVALS_SCHEMA
        or data.get("comparison_key") != key
        or not isinstance(data.get("rows"), list)
    ):
        return {"rows": []}
    return data


def _evidence_inputs(key: str, positions: list[str]) -> dict:
    """What the answer is built from, each read once: the comparison (the holdout refuses a
    locked one first), the asked positions' briefs, the index revision's passages, currency."""
    approved = DOCUMENTS.approve()
    with _store() as store:
        found = store.comparison(key)
        _refuse_locked(found, approved)
        briefs = {p: store.brief(key, p) for p in positions} if found else {}
    summary = (found or {}).get("summary") or {}
    index = summary.get("index") or {}
    revision = index.get("revision")
    records: dict[str, dict] = {}
    if found and index.get("schema") == product_index.SCHEMA and isinstance(revision, int):
        records = _evidence_records(
            analyst_store.url_from_environment() or "", revision, approved.lock
        )
    status = evidence_answer.currency(
        found,
        briefs,
        positions,
        schema=product_index.SCHEMA,
        brief_version=edition_import.BRIEF_VERSION,
        revision_held=bool(records),
    )
    return {
        "approved": approved,
        "found": found,
        "briefs": briefs,
        "records": records,
        "revision": revision,
        "status": status,
        "start": (found or {}).get("from_edition", ""),
        "end": (found or {}).get("to_edition", ""),
    }


def _evidence_companion(key: str, inputs: dict) -> evidence_answer.BriefReader:
    """The reader of the brief of a position that was not asked, for the overview: held to the same check
    of currency as an asked one, so a stale or missing brief gives nothing."""

    def brief(position: str) -> dict | None:
        with _store() as store:
            payload = store.brief(key, position)
        state = evidence_answer.currency(
            inputs["found"],
            {position: payload},
            [position],
            schema=product_index.SCHEMA,
            brief_version=edition_import.BRIEF_VERSION,
            revision_held=bool(inputs["records"]),
        )
        return payload if state == evidence_answer.Currency() else None

    return brief


def _evidence(  # noqa: PLR0913 - the answer's identity, question, inputs and search
    answer_id: str,
    revision: int,
    key: str,
    positions: list[str],
    inputs: dict,
    search: evidence_answer.SearchInfo,
) -> dict:
    built = _evidence_built(answer_id, revision, key, positions, inputs, search)
    return built.model_dump(mode="json", by_alias=True)


def _evidence_built(  # noqa: PLR0913 - the answer's identity, question, inputs and search
    answer_id: str,
    revision: int,
    key: str,
    positions: list[str],
    inputs: dict,
    search: evidence_answer.SearchInfo,
) -> evidence_answer.EvidenceAnswer:
    return evidence_answer.build(
        answer_id=answer_id,
        revision=revision,
        created_at=datetime.now(UTC).isoformat(timespec="seconds"),
        mode="LIVE",
        question=evidence_answer.Question(
            positions=positions,
            from_edition=inputs["start"],
            to_edition=inputs["end"],
            comparison_key=key,
        ),
        status=inputs["status"],
        briefs=inputs["briefs"],
        records=inputs["records"],
        approvals=_evidence_approvals(key),
        rows=_evidence_rows(inputs["approved"]),
        search=search,
        lines=_evidence_lines(inputs["approved"]),
        companion=_evidence_companion(key, inputs),
        files=_EvidenceFiles(inputs["approved"]),
    )


@app.get(
    "/api/v1/comparisons/{key}/questions",
    summary="Every changed position of a stored comparison as a question, grouped by what changed",
    responses={404: {"model": Problem}, 409: {"model": Problem}, 503: {"model": Problem}},
)
def comparison_questions(key: Annotated[str, PathParam(pattern=r"^[0-9a-f]{64}$")]) -> JSONResponse:
    """The list the product page offers below its six prepared questions (evidence_questions.listing), read
    from the stored briefs, and the approved note on a position whose change stands in the PDF alone."""
    approved = DOCUMENTS.approve()
    with _store() as store, store.snapshot():
        found = store.comparison(key)
        if found is None:
            raise _Refusal(404, "Vergleich unbekannt", f"no stored comparison {key}")
        _refuse_locked(found, approved)
        briefs = store.briefs(key)
    start, end = found["from_edition"], found["to_edition"]
    approvals = _evidence_approvals(key)
    noted = evidence_questions.note(
        approvals, briefs, key, start, end, _evidence_rows(approved), _EvidenceFiles(approved)
    )
    return JSONResponse(evidence_questions.listing(briefs, approvals, key, end, noted))


@app.get(
    "/api/v1/comparisons/{key}/list-check",
    summary="What the official files of both editions prove of a position number, where the two of the later one differ, and the general change",
    responses={404: {"model": Problem}, 409: {"model": Problem}, 422: {"model": Problem}, 503: {"model": Problem}},
)
def comparison_list_check(
    key: Annotated[str, PathParam(pattern=r"^[0-9a-f]{64}$")],
    position: Annotated[list[str] | None, Query()] = None,
) -> JSONResponse:
    """Per position number asked its status between the two editions (list_check.status), and the columns of which the two files of
    the edition the comparison ends with do not say the same (list_check.check), or that it was not compared; and, whatever is
    asked, the one general change while the files print it (list_check.general_change). Any number in the BAG notation may be
    asked. Code reads the files, no model; nothing is stored and no answer is touched."""
    asked = list(dict.fromkeys(position or []))
    if len(position or []) > _MAX_POSITIONS or not all(_EVIDENCE_POSITION.fullmatch(p) for p in asked):
        raise _Refusal(422, "Auswahl nicht möglich", f"name up to {_MAX_POSITIONS} positions in the BAG notation")
    approved = DOCUMENTS.approve()
    with _store() as store, store.snapshot():
        found = store.comparison(key)
        if found is None:
            raise _Refusal(404, "Vergleich unbekannt", f"no stored comparison {key}")
        _refuse_locked(found, approved)
        held = {r["code"]: r["status"] for r in store.positions(key)}
    start, end, files = found["from_edition"], found["to_edition"], _EvidenceFiles(approved)
    earlier, later = (_edition(approved, files, edition) for edition in (start, end)) if asked else (None, None)
    three = [files.document(kind, edition) for kind, edition, *_ in list_check.GENERAL]
    present = all(served and _present(approved, served[0]) is not None for served in three)
    return JSONResponse({
        "schema": list_check.SCHEMA,
        "comparison_key": key,
        "from_edition": start,
        "edition": end,
        "status": [list_check.status(p, held.get(p), (earlier, later), _marks) for p in asked],
        "positions": [
            list_check.check(p, later.printed, later.rows.get(p), later.files, _marks) if later else list_check.check(p, None, None, None, _marks)
            for p in asked
        ],
        "general_change": list_check.general_change(files, start, end, len(held)) if present else None,
    })


@app.get(
    "/api/v1/comparisons/{key}/reading-notes",
    summary="The reading notes below an evidence answer to one or two positions",
    responses={409: {"model": Problem}, 422: {"model": Problem}, 503: {"model": Problem}},
)
def comparison_reading_notes(key: str, position: Annotated[list[str] | None, Query()] = None) -> JSONResponse:
    """What a quoted sentence of the answer refers to where the answer does not show it (reading_notes.given): the answer is built
    as evidence_answers builds it, and a note is given only while it shows the sentence. No model; nothing is stored, and the
    answer knows nothing of its notes. An answer that shows no sentence has none."""
    key, positions = _evidence_question({"comparison": key, "positions": position or []})
    inputs = _evidence_inputs(key, positions)
    built = _evidence_built("ea-" + "0" * 16, 1, key, positions, inputs, evidence_answer.SearchInfo(state="ausstehend"))
    return JSONResponse({
        "schema": reading_notes.SCHEMA,
        "comparison_key": key,
        "positions": positions,
        "heading": reading_notes.NOTES["heading"],
        "line": reading_notes.NOTES["line"],
        "notes": reading_notes.given(built, inputs["records"]),
    })


def _marks(words: list[Word], text: str, occurrence: int) -> tuple[bool, list[Rect]]:
    """What the page view marks of a text on a page (mode text)."""
    return mark_text(words, text, occurrence=occurrence)


@app.post(
    "/api/v1/evidence-answers",
    summary="The evidence answer to one or two positions of a stored comparison, built by code",
    responses={409: {"model": Problem}, 422: {"model": Problem}, 503: {"model": Problem}},
)
def evidence_answers(body: Annotated[object, Body()] = None) -> JSONResponse:
    """Revision 1 of a new answer: values, texts and approved sentences from the stored
    comparison, its index revision and the checked originals; the search is still to run."""
    key, positions = _evidence_question(body)
    answer_id = f"ea-{uuid.uuid4().hex[:16]}"
    inputs = _evidence_inputs(key, positions)
    with _EVIDENCE_LOCK:
        _EVIDENCE_ANSWERS[answer_id] = (key, positions)
        while len(_EVIDENCE_ANSWERS) > _EVIDENCE_KEEP:
            _EVIDENCE_ANSWERS.pop(next(iter(_EVIDENCE_ANSWERS)))
    pending = evidence_answer.SearchInfo(
        state="ausstehend" if inputs["status"].comparison is None else "nicht ermittelt"
    )
    return JSONResponse(_evidence(answer_id, 1, key, positions, inputs, pending))


@app.post(
    "/api/v1/evidence-answers/{answer_id}/search",
    summary="Revision 2 of an evidence answer: the simple search's ranks beside the same cards",
    responses={404: {"model": Problem}, 409: {"model": Problem}, 503: {"model": Problem}},
)
def evidence_answer_search(
    answer_id: Annotated[str, PathParam(pattern=r"^ea-[0-9a-f]{16}$")],
) -> JSONResponse:
    """One hybrid ranking of the asked question (evidence_answer.SEARCH_WAY: top 10, no
    follow-up search, the question's recorded vector, no model) over the comparison's index
    revision; the ranks are recorded as the retriever returned them. The search only reports
    whether it found an approved sentence and decides nothing that is shown. The cards are built
    again for this revision, from the stored comparison and the approvals file as they are now: they
    are those of revision 1 as long as neither changed in between. An approval withdrawn between
    the two requests takes its sentence away."""
    with _EVIDENCE_LOCK:
        asked = _EVIDENCE_ANSWERS.get(answer_id)
    if asked is None:
        raise _Refusal(404, "Antwort unbekannt", "no evidence answer with this ID")
    key, positions = asked
    inputs = _evidence_inputs(key, positions)
    status = inputs["status"]
    if status.comparison is not None:
        search = evidence_answer.SearchInfo(state="nicht ermittelt")
    else:
        search = _evidence_ranks(positions, inputs)
    return JSONResponse(_evidence(answer_id, 2, key, positions, inputs, search))


@app.post(
    "/api/v1/evidence-answers/{answer_id}/agent",
    summary="The search way Agent: a model decides whether to search again; code reports the facts",
    responses={404: {"model": Problem}, 409: {"model": Problem}},
)
def evidence_answer_agent(
    answer_id: Annotated[str, PathParam(pattern=r"^ea-[0-9a-f]{16}$")],
) -> JSONResponse:
    """The simple search's revision 2 of the answer, and beside it the agent's search decision
    (agent_search.SCHEMA): whether the model searched again, per search its status and ranked
    passage IDs, what each search added for the sentences the answer shows, per model step the
    usage the provider reported and its price. The answer is built before the model is asked and
    is the same whatever it searches; no word the model wrote is in the response, a trace
    attribute or the ledger. Without a provider, an e5 model or a simple search the cards stand
    and a fixed outcome says why."""
    with _EVIDENCE_LOCK:
        asked = _EVIDENCE_ANSWERS.get(answer_id)
    if asked is None:
        raise _Refusal(404, "Antwort unbekannt", "no evidence answer with this ID")
    key, positions = asked
    inputs = _evidence_inputs(key, positions)
    status = inputs["status"]
    if status.comparison is not None:
        search = evidence_answer.SearchInfo(state="nicht ermittelt")
    else:
        search = _evidence_ranks(positions, inputs)
    answer = _evidence_built(answer_id, 2, key, positions, inputs, search)
    run_id = f"as-{uuid.uuid4().hex[:16]}"
    with trace.span(
        "analyst.agent_search",
        "AGENT",
        **{"tarifhub.run_id": run_id, "tarifhub.answer_id": answer_id},
    ) as root:
        began = time.monotonic()
        facts = _agent_search(run_id, positions, inputs, answer)
        # the whole step, as its trace's root span, whatever the outcome: the loop's own clock, and with
        # it its time limit, starts only when the search model is loaded
        facts = facts.model_copy(update={"elapsed_ms": round((time.monotonic() - began) * 1000)})
        trace.annotate(
            root,
            **{
                "tarifhub.outcome": facts.outcome,
                "tarifhub.model_searches": facts.model_searches,
                "tarifhub.steps": len(facts.steps),
                "tarifhub.cost_usd": facts.cost_usd,
            },
        )
    body = {
        "schema": agent_search.SCHEMA,
        "answer_id": answer_id,
        **facts.model_dump(mode="json"),
        "answer": answer.model_dump(mode="json", by_alias=True),
    }
    return JSONResponse(body)


@app.post(
    "/api/v1/evidence-answers/{answer_id}/order",
    summary="Revision 3 of an evidence answer: a model may reorder sentences of one position and role",
    responses={404: {"model": Problem}, 409: {"model": Problem}},
)
def evidence_answer_order(
    answer_id: Annotated[str, PathParam(pattern=r"^ea-[0-9a-f]{16}$")],
) -> JSONResponse:
    """The simple search's answer as revision 3, its commentary sentences of one position (or the
    pair) and one role in the order a model gave, if it gave a complete permutation of the IDs code
    offered (evidence_order.py), else in the fixed order; beside it the facts (evidence_order.SCHEMA):
    the order's origin, a fixed status, the step's usage and cost and the content's SHA-256, which
    the ordering cannot change. The model's raw output is in no field, trace or ledger line."""
    with _EVIDENCE_LOCK:
        asked = _EVIDENCE_ANSWERS.get(answer_id)
    if asked is None:
        raise _Refusal(404, "Antwort unbekannt", "no evidence answer with this ID")
    key, positions = asked
    inputs = _evidence_inputs(key, positions)
    if inputs["status"].comparison is not None:
        search = evidence_answer.SearchInfo(state="nicht ermittelt")
    else:
        search = _evidence_ranks(positions, inputs)
    answer = _evidence_built(answer_id, 3, key, positions, inputs, search)
    run_id = f"eo-{uuid.uuid4().hex[:16]}"
    with trace.span(
        "analyst.evidence_order",
        "CHAIN",
        **{"tarifhub.run_id": run_id, "tarifhub.answer_id": answer_id},
    ) as root:
        ordered, facts = _evidence_order(run_id, inputs, answer)
        trace.annotate(
            root,
            **{
                "tarifhub.status": facts.status,
                "tarifhub.groups": facts.groups,
                "tarifhub.moved": facts.moved,
                "tarifhub.cost_usd": facts.cost_usd,
            },
        )
    body = {
        "schema": evidence_order.SCHEMA,
        "answer_id": answer_id,
        **facts.model_dump(mode="json"),
        "answer": ordered.model_dump(mode="json", by_alias=True),
    }
    return JSONResponse(body)


def _evidence_order(
    run_id: str, inputs: dict, answer: evidence_answer.EvidenceAnswer
) -> tuple[evidence_answer.EvidenceAnswer, evidence_order.Facts]:
    """The model's ordering of the answer, or the fixed order where no model is asked."""
    # sentences approved only together and in their order are not offered to a model
    ordered = {
        f"{r.get('sheet')}:{r['row_id']}"
        for r in _evidence_approvals(answer.question.comparison_key).get("rows") or []
        if r.get("in_order")
    }
    if not evidence_order.groups(answer) or any(approval in ordered for approval, _ in _shown(answer)):
        return answer, evidence_order.unavailable(
            run_id=run_id, answer=answer, status="nothing_to_order"
        )
    try:
        provider, client, config, books = _provider()
    except _Refusal:
        return answer, evidence_order.unavailable(
            run_id=run_id, answer=answer, status="not_configured"
        )
    route = provider["route"]
    settings = agent_search.Settings(
        route=route,
        model=config.model,
        effort=config.effort if route == "claude" else None,
        max_tokens=config.max_tokens,
        timeout_s=config.timeout_s,
        budget_s=AGENT_BUDGET_S,
    )
    current = [b.position for b in answer.positions if b.current] or answer.question.positions
    return evidence_order.run(
        run_id=run_id,
        answer=answer,
        question=change_brief.brief_question(current, date.fromisoformat(inputs["end"])),
        send=agent_search.sender(client),
        count=agent_search.counter(client),
        settings=settings,
        pricing=books.pricing,
        books=_step_books(books, route, "evidence-order"),
        clock=time.monotonic,
    )


_MODEL_STEPS = ("agent-search", "evidence-order")  # the product page's model steps, one ledger each
_HOLD = "comparison-hold"  # the comparison page's running worst case, where the model steps see it
_NOT_GIVEN_BACK: set[tuple[Path, str]] = set()  # holds of ended attempts whose books could not be written: tried again
_RUNNING_HOLDS: set[tuple[Path, str]] = set()  # holds of this process whose attempt still runs


def _route_ledgers(books: evidence_agent.ProductBooks, route: str) -> dict[str, Path]:
    """The ledgers the route keeps beside its product ledger: one per model step, and the hold."""
    return {name: books.ledger.parent / f"analyst-{route}-{name}-ledger.jsonl" for name in (*_MODEL_STEPS, _HOLD)}


def _route_lock(books: evidence_agent.ProductBooks, route: str) -> Path:
    return books.ledger.parent / f"analyst-{route}-model-steps.lock"


def _route(books: evidence_agent.ProductBooks, route: str) -> agent_search.Route:
    """The route's books under its one recorded limit (``analyst-<route>-limit.json``) and its
    one lock: the product ledger, each model step's ledger and the comparison page's hold. A hold
    that could not be given back when its attempt ended is given back by the route's next booking or
    reading, under its one lock, also after a restart: no attempt lasts as long as twice a question's time.
    By the wall clock one may, where the machine slept or its clock was set, so a hold of a process that
    still runs stays for up to one day. After that only this process can vouch for its own live holds."""
    ledgers = _route_ledgers(books, route)

    def ended() -> dict[str, set[str]]:
        waiting = {case for held, case in tuple(_NOT_GIVEN_BACK) if held == ledgers[_HOLD]}  # a copy: another run may add one
        old = agent_search.unsettled(ledgers[_HOLD], older_than_s=2 * QUESTION_S)
        # after a day the number says nothing any more: another program may have it by now
        long_ago = agent_search.unsettled(ledgers[_HOLD], older_than_s=86_400)
        return {_HOLD: waiting | {case for case, pid in old.items()
                                  if not _still_held(ledgers[_HOLD], case, None if case in long_ago else pid)}}

    return agent_search.Route(
        record=books.ledger.parent / f"analyst-{route}-limit.json",
        lock=_route_lock(books, route),
        limit_usd=books.limit_usd,
        ledgers=ledgers,
        product=lambda: agent_search.product_books(books),
        ended=ended,
    )


def _still_held(ledger: Path, case: str, pid: int | None) -> bool:
    """Whether an attempt that holds may still run: one of this process, or any of another process that runs."""
    if (ledger, case) in _RUNNING_HOLDS:
        return True
    if pid is None or pid == os.getpid():  # a line that names no process, or a service that had this number before
        return False
    try:
        os.kill(pid, 0)  # asks whether the process is there, and sends it nothing
    except ProcessLookupError:
        return False
    except OSError:  # it is another user's
        return True
    return True


def _step_books(books: evidence_agent.ProductBooks, route: str, step: str) -> agent_search.RouteBooks:
    """One model step's ledger in its route: a reservation fits the route's one limit beside what
    the product ledger, the other step's ledger and a running comparison's hold commit."""
    return _route(books, route).books(step)


# why the books refuse a comparison run or stop one, by the word its refusal opens with or the detail of its outcome
# ("refused", "persistence_error"), as the product page's model steps say it; "locked": another process does not let go
_BOOKS_REFUSE = {
    **dict.fromkeys(("books_not_saved", "reservation_not_saved", "release_not_saved", "settlement_not_saved"), "books_unwritable"),
    "books_unwritable": "books_unwritable", "locked": "books_unwritable", "books_unreadable": "books_unreadable",
    "ledger_damaged": "books_unreadable", "budget_changed": "books_other_limit", "budget": "budget",
    "admission_budget": "budget",
}


def _books_say(refused: str) -> str:
    """The fixed German sentence for books that refuse or stop a run, else ``refused`` as it is; the server's log keeps the cause."""
    outcome = _BOOKS_REFUSE.get(refused.partition(":")[0])
    if outcome is None:
        return refused
    _TERMINAL.warning("The books stopped a run: %s", refused)
    return agent_search.OUTCOMES[outcome] + "."


def _ended(outcome: str, detail: str | None) -> str:
    """Why a run whose record cannot be saved has no answer, in the page's words (``endText`` in lib/analyst.ts)."""
    ends = {
        "deadline": "timeout", "provider_error": "provider_error", "incomplete_generation": "incomplete",
        "invalid_answer": "protocol_error", "protocol_error": "protocol_error",
        "model_mismatch": "model_mismatch", "timeout": "timeout", "stop_refusal": "refused_by_model",
        "input_over_limit": "input_too_long", "unreadable_count": "protocol_error", "unreadable_response": "protocol_error",
    }
    if said := ends.get(detail) or ends.get(outcome):
        return agent_search.OUTCOMES[said]
    if outcome == "spending_stop":
        return "Aufruf teurer als vorgesehen: kein weiterer Modellaufruf"
    if detail in ("already_run", "call_id_taken"):
        return "Lauf schon verbucht: kein weiterer Modellaufruf"
    if detail == "case_redefined":
        return "Lauf schon mit einer anderen Frage verbucht: kein weiterer Modellaufruf"
    if detail == "time_budget_changed":
        return "Zeitlimit geändert, die Kostenbücher gelten noch für das alte: kein weiterer Modellaufruf"
    return "Lauf nicht aufgezeichnet: kein weiterer Modellaufruf"


@contextlib.contextmanager
def _comparison_hold(books: evidence_agent.ProductBooks, route: str, case: str,
                     config: generation.Config) -> Iterator[float]:
    """Hold one comparison attempt's worst case (every call its loop allows, each at the input
    cap) where the model steps see it, for as long as it runs; yields what the model steps commit
    as it is held, which the loop's admission holds back beside its own worst case. The hold is
    given back when the attempt ends; a free route holds nothing and reads the steps' ledgers
    under the route's lock. Books the route refuses (damaged, or kept under another limit than
    the configured one, or not writable) raise ``ValueError`` before anything is written, which
    refuses the run. A hold that cannot be given back stays booked, the higher amount, until the
    books can be written again (``_route``): the run's answer goes on, and the server's log names it."""
    kept = _route(books, route)
    worst = evidence_agent.CONDITIONS["agent"].calls * evidence_agent._ceiling(
        books.pricing, evidence_agent.MAX_INPUT_TOKENS, config) / 1_000_000
    if worst == 0.0:
        yield kept.committed(_MODEL_STEPS)
        return
    beside = kept.hold(_HOLD, case, 0, worst, _MODEL_STEPS)
    held = (kept.ledgers[_HOLD], case)
    _RUNNING_HOLDS.add(held)
    try:
        yield beside
    finally:
        if not kept.settle(_HOLD, case, 0, 0.0, "freigegeben", None):
            _NOT_GIVEN_BACK.add(held)
            _TERMINAL.warning("The books cannot be written: USD %s held for %s stay booked in %s",
                              worst, case, kept.ledgers[_HOLD].name)
        _RUNNING_HOLDS.discard(held)  # after its return is written, so nobody else writes one


def _shown(answer: evidence_answer.EvidenceAnswer) -> list[tuple[str, frozenset[str]]]:
    """Each commentary sentence the answer shows, once, with the passage IDs of its parts."""
    blocks = [*answer.positions, *([answer.pair] if answer.pair else [])]
    out: dict[str, frozenset[str]] = {}
    for block in blocks:
        for element in block.elements:
            if isinstance(element, evidence_answer.CommentaryCard):
                out.setdefault(
                    element.approval, frozenset(s.passage_id for s in element.segments)
                )
    return list(out.items())


def _agent_search(
    run_id: str,
    positions: list[str],
    inputs: dict,
    answer: evidence_answer.EvidenceAnswer,
) -> agent_search.Facts:
    """The agent's run over the simple search's ranking, or the fixed outcome that asks no model:
    no simple search (its question, revision or recorded vector is not there), no provider, no
    e5 model for the model's search words."""
    shown = _shown(answer)
    ran = answer.search.state == "ausgeführt" and answer.search.runs
    if not ran:
        return agent_search.unavailable(
            run_id=run_id,
            outcome="search_unavailable",
            settings_route=None,
            model=None,
            initial=None,
            shown=shown,
        )
    initial = [r.passage_id for r in answer.search.runs[0].ranks]
    current = answer.search.runs[0].positions
    try:
        provider, client, config, books = _provider()
    except _Refusal:
        return agent_search.unavailable(
            run_id=run_id,
            outcome="not_configured",
            settings_route=None,
            model=None,
            initial=initial,
            shown=shown,
        )
    route = provider["route"]
    try:
        with _E5_LOCK:
            e5 = _embedder()
        index = _open_index(e5)
    except (_Refusal, _INDEX_ERROR):
        return agent_search.unavailable(
            run_id=run_id,
            outcome="search_model_unavailable",
            settings_route=route,
            model=config.model,
            initial=initial,
            shown=shown,
        )
    approved = inputs["approved"]
    dates = _manifest_dates(approved)
    editions = [d for d in dates if inputs["start"] < d <= inputs["end"]]
    retriever = _Serialized(
        product_index.IndexRetriever(index, inputs["revision"], lock=approved.lock)
    )

    def rank(query: str, chosen: list[str]) -> list[str]:
        return [h.passage_id for h in retriever.rank(query, method="hybrid", editions=chosen)]

    settings = agent_search.Settings(
        route=route,
        model=config.model,
        effort=config.effort if route == "claude" else None,
        max_tokens=config.max_tokens,
        timeout_s=config.timeout_s,
        budget_s=AGENT_BUDGET_S,
    )
    try:
        return agent_search.run(
            run_id=run_id,
            question=change_brief.brief_question(current, date.fromisoformat(inputs["end"])),
            editions=editions,
            initial=initial,
            records=_for_a_model(inputs["records"], approved),
            rank=rank,
            send=agent_search.sender(client),
            count=agent_search.counter(client),
            settings=settings,
            pricing=books.pricing,
            books=_step_books(books, route, "agent-search"),
            clock=time.monotonic,
            shown=shown,
        )
    finally:
        index.close()


def _evidence_ranks(positions: list[str], inputs: dict) -> evidence_answer.SearchInfo:
    """The simple search: one hybrid ranking of the question the current positions make (a pair's
    own question; a single position's where the other is withheld), its top 10, over the
    comparison's index revision. The question's vector is the recorded one (evidence_queries): no
    model is loaded or run. ``nicht ermittelt`` where it cannot run: no recorded file, a question it
    does not hold, an index revision or settings other than the recorded ones, an index that cannot
    be opened. The answer's cards stand without it."""
    status, approved = inputs["status"], inputs["approved"]
    current = sorted(p for p in positions if p not in status.stale and p not in status.missing)
    recorded = evidence_queries.load()
    if (
        not current
        or recorded is None
        or (recorded.index_schema, recorded.index_revision)
        != (product_index.SCHEMA, inputs["revision"])
    ):
        return evidence_answer.SearchInfo(state="nicht ermittelt")
    dates = _manifest_dates(approved)
    editions = [d for d in dates if inputs["start"] < d <= inputs["end"]]
    question = change_brief.brief_question(current, date.fromisoformat(inputs["end"]))
    try:
        index = _open_index(recorded)
    except (_Refusal, _INDEX_ERROR, evidence_queries.NotRecorded):
        return evidence_answer.SearchInfo(state="nicht ermittelt")
    try:
        held = {r.revision: r.settings_sha256 for r in index.revisions()}
        if held.get(inputs["revision"]) != recorded.settings_sha256:
            return evidence_answer.SearchInfo(state="nicht ermittelt")
        retriever = product_index.IndexRetriever(index, inputs["revision"], lock=approved.lock)
        hits = retriever.rank(question, method="hybrid", editions=editions)
    except (_INDEX_ERROR, RuntimeError, evidence_queries.NotRecorded):
        return evidence_answer.SearchInfo(state="nicht ermittelt")
    finally:
        index.close()
    return evidence_answer.SearchInfo(
        state="ausgeführt",
        index_schema=product_index.SCHEMA,
        index_revision=inputs["revision"],
        runs=[
            evidence_answer.SearchRun(
                positions=current,
                ranks=[
                    evidence_answer.Rank(rank=n, passage_id=h.passage_id)
                    for n, h in enumerate(hits[: evidence_answer.SEARCH_K], start=1)
                ],
            )
        ],
    )


# --------------------------------------------------------------------------- #
# The stored runs of 20 December 2026 (stored_runs.py): served from committed files only, labelled
# stored; no model, provider, judge, store or book is on this path.
# --------------------------------------------------------------------------- #


def _stored_approvals() -> Path:
    """The first approvals file, as the evidence answer reads it (_evidence_approvals): it decides what a stored run shows."""
    return Path(os.environ.get("TARIFHUB_EVIDENCE_APPROVALS") or _EVIDENCE_APPROVALS)


@app.get(
    "/api/v1/stored-runs",
    summary="The stored runs of 20 December 2026: each with its state and figures, from committed files",
    responses={503: {"model": Problem}},
)
def stored_run_list() -> JSONResponse:
    """The twelve runs of docs/evidence/2026-12-20-agent-live/ in the manifest's order: page, pair,
    route, model, searches, tokens, cost and duration from the stored files, and whether each is
    shown, withheld (a commentary sentence no longer approved), changed (a file differs from its
    pin) or unreadable (not the shape of that day)."""
    try:
        return JSONResponse(stored_runs.listing(_stored_approvals(), _evidence_approvals))
    except stored_runs.Unreadable as exc:
        raise _Refusal(503, "Gespeicherte Läufe nicht lesbar", f"the list of pinned files: {exc}") from exc


@app.get(
    "/api/v1/stored-runs/{cell}",
    summary="One stored run of 20 December 2026, labelled stored, as its files hold it",
    responses={404: {"model": Problem}, 503: {"model": Problem}},
)
def stored_run(cell: Annotated[str, PathParam(pattern=r"^[PV]\d{2}$")]) -> JSONResponse:
    """The run's row and, when it is shown, its bodies: each evidence answer with mode "Wiedergabe",
    a comparison run with ``replay: true``, every other key and value as its file holds it."""
    try:
        found = stored_runs.run(cell, _stored_approvals(), _evidence_approvals)
    except stored_runs.Unreadable as exc:
        raise _Refusal(503, "Gespeicherte Läufe nicht lesbar", f"the list of pinned files: {exc}") from exc
    if found is None:
        raise _Refusal(404, "Lauf unbekannt", f"no stored run {cell}")
    return JSONResponse(found)

