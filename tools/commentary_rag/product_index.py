"""The Change Analyst's passage index: the edition import fills it, the agent searches it (ADR-035,
accepted, on the index of ADR-031, accepted).

The index (passage_index.py) lives in its own schema, ``analyst_index``, apart from the Z1
measurement schema. It holds the commentary PDFs of the imported editions, cut by the same parser
as the brief's corpus (corpus.py), so a passage's locator is the brief's passage ID
(``kommentar/2026-07-01/p6/s2.5/1`` holds passage ``2026-07-01/p6/s2.5/1``). Only the commentary
has a parser; the amendment, the list PDFs and the handbook are reported as not indexed (the brief
reads their pages for its checks, ADR-029).

The frozen family split (split/split.json) is kept: its test families lie in the 2021 to 2025
commentaries, none of which this index reads, and the sealed 2027 material is locked by date. An
edition among the split's test editions is refused, never indexed, and a document of a locked
edition that the index already holds (indexed before the lock covered it) is withdrawn by the next
ingest without being opened. The same holds for a document of a test edition listed under another
date (holdout.Lock.within, by its SHA-256): its listing edition is refused, a held copy withdrawn.
A product read of a revision (records, IndexRetriever) leaves every passage of a document the lock
covers in the database: the query selects the permitted documents' passages only.
"""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from collections.abc import Iterable
from pathlib import Path

import corpus
import holdout
import passage_index as pi
import retrieval

HERE = Path(__file__).resolve().parent
SCHEMA = "analyst_index"
TOKEN_BUDGET = (
    256  # run_question.TOKEN_BUDGET: the brief's corpus is cut with the same budget
)
_KIND_LABEL = {
    "full_list_xlsx": "Arbeitsmappe (Excel)",
    "full_list_pdf": "Amtliche Liste (PDF)",
    "amendment_pdf": "Amtliche Änderung (PDF)",
    "commentary_pdf": "Kommentar (PDF)",
    "handbook_pdf": "Handbuch (PDF)",
}


def settings(e5) -> pi.IndexSettings:
    """What determines the product index's passages and vectors (its hash goes with each
    revision): poppler's version, the parser's code, the token budget and the e5 model."""
    pdftotext = shutil.which("pdftotext") or "pdftotext"
    poppler = subprocess.run(
        [pdftotext, "-v"], capture_output=True, text=True, check=False
    ).stderr.splitlines()[0]
    parser = hashlib.sha256((HERE / "corpus.py").read_bytes()).hexdigest()
    model = e5.provenance
    return pi.IndexSettings(
        parser=poppler,
        chunker=f"corpus._parse, corpus.py sha256 {parser}",
        token_budget=TOKEN_BUDGET,
        embedding_model=f"{model['model']}@{model.get('cache_revision')}",
        model_limit=e5.limit,
    )


def open_index(url: str, e5) -> pi.PassageIndex:
    """The product index at ``url`` (``postgresql://`` in the installation, ``sqlite:///`` in
    tests), with the installation's e5 model."""
    return pi.PassageIndex.open(
        url,
        embedder=e5.embedder,
        count_passage_tokens=lambda text: e5.count(text, "passage"),
        count_query_tokens=lambda text: e5.count(text, "query"),
        settings=settings(e5),
        schema=SCHEMA,
    )


def exclusions(
    sources: list[pi.Source],
    held: Iterable[pi.HeldDocument] = (),
    lock: holdout.Lock | None = None,
) -> pi.ExclusionList:
    """The lock list: nothing of the split's test families (refused if a source belongs to one of
    their editions or is one of their documents) and everything effective from 2027-01-01 (the
    sealed slot). ``held`` are the documents the index's current revision holds (their metadata,
    read from the index alone: PassageIndex.held): each one of an edition the lock covers, or
    protected by its SHA-256, is listed whole, so the next revision withdraws it without a row of
    its pages or passages read. The split is
    the product's holdout lock (holdout.py): ``lock`` (as it binds the ingested manifest), else
    read now, and refused when it cannot be read."""
    lock = holdout.lock() if lock is None else lock
    clash = sorted(
        {s.edition for s in sources if lock.reason(s.edition) == "test" or lock.protects(s.sha256)}
    )
    if clash:
        raise pi.PassageIndexError(
            [
                f"edition {e} "
                f"{lock.cause(e) or 'lists a document the frozen holdout locks'}: not indexed"
                for e in clash
            ]
        )
    locked = {
        d.document_sha256: (reason, d.edition)
        for d in held
        if (reason := _locked_by(lock, d.document_sha256, d.edition)) is not None
    }
    return pi.ExclusionList(
        version=1,
        status="frozen",
        sealed_from=lock.sealed_from,
        excluded=tuple(
            pi.Exclusion(
                document_sha256=sha,
                reason=reason,
                note=f"edition {edition} is locked: withdrawn from the index",
            )
            for sha, (reason, edition) in sorted(locked.items())
        ),
        split_sha256=lock.split_sha256,
        note="product index: the commentaries of the imported editions, none of the split's "
        "test editions; sealed from 2027-01-01",
    )


def _locked_by(lock: holdout.Lock, sha256: str, edition: str) -> str | None:
    """Why the lock covers a held document (its edition's reason, or ``test`` for a document it
    protects by its SHA-256 or that no verified intake record names), or None."""
    unrecorded = lock.effective(sha256) is None
    return lock.reason(edition) or ("test" if lock.protects(sha256) or unrecorded else None)


def ingest(
    index: pi.PassageIndex, manifest: Path | holdout.Approved, editions: list[str]
) -> dict:
    """Index the commentaries of ``editions`` (a new revision only if anything changed) and say
    what was not indexed and why; a document the index holds of an edition the frozen holdout
    locks, or that it protects by its SHA-256, is withdrawn (``withdrawn_locked``). The lock binds
    the manifest's entries before any document is read (holdout.Lock.within). The manifest is
    approved once (holdout.approve; ``manifest`` may be such an approval already): the lock, the
    sources and what is not indexed all come from that one read. Returns the ingest report, the
    documents not indexed, the coverage of the current revision and the table counts."""
    approved = manifest if isinstance(manifest, holdout.Approved) else holdout.approve(manifest)
    split_lock, parsed = approved.lock, approved.manifest
    sources = [  # each commentary with the dates its verified intake record states
        s
        for s in pi.sources_from_parsed(parsed, approved.root, effective=split_lock.effective)
        if s.edition in editions
    ]
    report = index.ingest(
        sources,
        exclusions=exclusions(sources, index.held(), split_lock),
        note="edition import: " + ", ".join(editions),
    )
    not_indexed = [
        {
            "edition": e.effective_date.isoformat(),
            "kind": d.kind,
            "label": _KIND_LABEL.get(d.kind, d.kind),
            "sha256": d.sha256,
            "reason": "kein Parser für diese Rolle im Suchindex; der Brief liest die Seiten für "
            "seine Prüfwerte"
            if d.kind != "full_list_xlsx"
            else "Quelle der amtlichen Werte (Fassungsvergleich), kein Text für die Suche",
        }
        for e in parsed.editions
        if e.effective_date.isoformat() in editions
        for d in e.documents
        if d.kind != corpus.COMMENTARY_KIND
    ] + [
        {
            "edition": "supporting",
            "kind": d.kind,
            "label": _KIND_LABEL.get(d.kind, d.kind),
            "sha256": d.sha256,
            "reason": "kein Parser für diese Rolle im Suchindex",
        }
        for d in getattr(parsed, "supporting_documents", None) or ()
    ]
    return {
        "report": report.model_dump(mode="json"),
        "not_indexed": not_indexed,
        "coverage": index.coverage(permitted=split_lock.admits).model_dump(mode="json"),
        "counts": index.counts(),
    }


def passage_id(locator: str) -> str:
    """The brief's passage ID of an index locator (the role prefix removed)."""
    return locator.split("/", 1)[1]


def title_refusal(
    index: pi.PassageIndex,
    revision: int,
    lock: holdout.Lock,
    titles: dict[str, str | None],
    editions,
) -> str | None:
    """Why an agent run may not search ``editions`` of the revision, or None: the check a fresh
    brief makes (change_brief._every_effective, holdout.Lock.states) on each commentary of those
    editions the lock admits, against its own title as the run's corpus read it from its bytes
    (``titles``, by SHA-256), or, for a commentary the manifest in force no longer lists, the
    title the index kept when it indexed it (read from its checked bytes, or the one its entry
    declared and the index found on its first page). A commentary whose title states an
    effective date its verified intake record does not, or cannot be read, or of which no title
    is known (an index built before Round 7 kept none for a product commentary), refuses the
    run. Decided from the revision's document metadata, before any passage is read; the kept
    title is selected only for an admitted commentary the corpus does not list."""
    admitted = [
        d
        for d in index.held(revision)
        if d.role == "kommentar"
        and d.edition in editions
        and lock.admits(d.document_sha256, d.edition, d.effective_dates)
    ]  # the others are never read
    kept = index.titles([d.document_sha256 for d in admitted if d.document_sha256 not in titles])
    for d in admitted:
        title = titles[d.document_sha256] if d.document_sha256 in titles else kept.get(
            d.document_sha256
        )
        if not lock.states(d.document_sha256, title):
            return (
                f"edition {d.edition}: a commentary's title states an effective date its "
                "verified intake record does not, or its title cannot be read: refused"
            )
    return None


class IndexRetriever:
    """The agent's search tool over the index: the same hybrid ranking (BM25 and e5 fused by
    RRF, retrieval.py's code) through :meth:`PassageIndex.search`, on one fixed revision, so a
    whole agent run sees one snapshot. Only documents the frozen holdout permits are searched
    (``lock``, else read when the retriever is made): the passages of the others stay in the
    database."""

    def __init__(
        self, index: pi.PassageIndex, revision: int, lock: holdout.Lock | None = None
    ) -> None:
        self.index = index
        self.revision = revision
        self.lock = holdout.lock() if lock is None else lock
        self.calls: list[dict] = []

    def rank(self, query: str, *, method: str, editions) -> list[retrieval.Hit]:
        """Every commentary passage of ``editions``, best first (what retrieval.Retriever.rank
        returns)."""
        result = self.index.search(
            query,
            editions=list(editions),
            roles=["kommentar"],
            k=1000,
            revision=self.revision,
            method=method,
            permitted=self.lock.admits,
        )
        self.calls.append(
            {
                "query": query,
                "editions": list(editions),
                "revision": result.revision,
                "hits": len(result.hits),
                "notices": [n.kind for n in result.notices],
            }
        )
        return [
            retrieval.Hit(
                passage_id(h.locator),
                h.scores.rrf
                if method == "hybrid"
                else (h.scores.bm25 if method == "bm25" else h.scores.dense),
            )
            for h in result.hits
        ]


def records(
    index: pi.PassageIndex, revision: int, lock: holdout.Lock | None = None
) -> dict[str, dict]:
    """Every commentary passage of the revision as the agent takes it (run_question._records'
    shape), with its index key, revision and document. A pinned revision can be older than the
    lock: the passages of a document it covers (``lock``, else read now; by edition, effective
    date or SHA-256) are never selected from the database."""
    split_lock = holdout.lock() if lock is None else lock
    out = {}
    for row in index.passages(revision, permitted=split_lock.admits):
        if row["role"] != "kommentar":
            continue
        pid = passage_id(row["locator"])
        out[pid] = {
            "passage_id": pid,
            "edition": row["edition"],
            "page": row["page"],
            "page_label": row["page_label"],
            "section": row["section"],
            "section_title": row["section_title"],
            "document_title": row["title"],
            "text": row["text"],
            "context": row["context"],
            "text_sha256": hashlib.sha256(row["text"].encode("utf-8")).hexdigest(),
            "passage_key": row["passage_key"],
            "index_revision": revision,
            "document_sha256": row["document_sha256"],
            "source_url": row["source_url"],
        }
    return out


def quoted_passages(records: dict[str, dict], quotes: list[dict]) -> list[str]:
    """The passages that hold the reason sentences of a persisted brief (section reading), in the
    order of the quotes: the agent starts from what the reading found, also where the section
    names no position (the follow-up search looks for the number and would miss it)."""
    found: list[str] = []
    for quote in quotes:
        wanted = corpus.normalize(quote["text"])[:120]
        for pid, record in records.items():
            if (
                record.get("document_sha256") == quote["document_sha256"]
                and record["page"] == quote["page"]
                and wanted in corpus.normalize(record["text"])
                and pid not in found
            ):
                found.append(pid)
                break
    return found
