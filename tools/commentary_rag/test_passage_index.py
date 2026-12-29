"""Offline tests for the Z1 passage index (passage_index.py).

Every test that touches the index runs on SQLite and, when TARIFHUB_PG_TEST_URL names a
disposable PostgreSQL server with pgvector, on PostgreSQL too. A Postgres run creates its own
scratch database and drops it afterwards, so the database the URL names is never written (the
pattern of services/ingestion/tests/_parity.py). Without the URL the Postgres parameter does not
exist, so no test is skipped: the pilot's CI job fails on a skipped test.

Documents are tiny real PDFs (test_corpus.make_pdf) under a manifest in a temporary repository,
so the hash check, pdftotext and the commentary parser run end to end. Token counts come from a
stand-in counter (one token per word); vectors from the ingestion service's offline hashing
embedder, rounded to float32 (the precision pgvector stores).
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import uuid
from array import array
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import urlparse

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import passage_index as pi
import retrieval
from tarifhub_ingest.embeddings.embedder import HashingEmbedder
from test_corpus import make_pdf
from test_handbook_passages import make_layout_pdf

PG_URL = os.environ.get("TARIFHUB_PG_TEST_URL")
ENGINES = ["sqlite"] + (["postgres"] if PG_URL else [])

JAN, JUL, OLD, LOCKED, SEALED = (
    "2026-01-01",
    "2026-07-01",
    "2021-02-01",
    "2023-07-01",
    "2027-01-01",
)
BAG = "https://www.bag.admin.ch/dam/de/sd-web/"
URL = {d: f"{BAG}{d}/Kommentar.pdf" for d in (JAN, JUL, OLD, LOCKED, SEALED)}
NOW = datetime(2026, 12, 2, 12, 0, tzinfo=UTC)
SETTINGS = pi.IndexSettings(
    parser="pdftotext (test)",
    chunker="corpus._parse (test)",
    token_budget=60,
    embedding_model="hashing-16 float32 (test stub)",
    model_limit=80,
    rerank_top_n=3,
)

JULY = [
    ["Kommentar zu den Änderungen des Anhangs 3 KLV", "per 1. Juli 2026"],
    [
        "2.1 Position 1779.00 PlGF",
        "Die Position 1779.00 ist nicht kumulierbar mit 1777.00.",
        "Seite 2 von 3",
    ],
    [
        "2.5 Neugeborenen-Screening",
        "Der Tarif der Position 1368.00 steigt von 59.4 TP auf 64.4 TP,",
        "da die Auftragstaxe 4700.00 um 5 TP sinkt.",
        "Seite 3 von 3",
    ],
]
JULY_CORRECTED = [
    *JULY[:2],
    [
        "2.5 Neugeborenen-Screening",
        "Der Tarif der Position 1368.00 steigt von 59.4 TP auf 64.4 TP,",
        "da die Auftragstaxe 4700.00 um 5 TP sinkt (berichtigt).",
        "Seite 3 von 3",
    ],
]
JANUARY = [
    ["Kommentar zu den Änderungen des Anhangs 3 KLV", "per 1. Januar 2026"],
    [
        "2.2 Position 1619.00 Procalcitonin",
        "Der Tarif sinkt von 75.6 TP auf 63.3 TP.",
        "Seite 2 von 2",
    ],
]
NO_HEADINGS = [
    ["Erläuterungen zu den Änderungen", "per 1. Februar 2021"],
    ["Ein Fliesstext ohne nummerierte Abschnitte."],
]
BLANK_PAGE = [
    ["Kommentar zu den Änderungen", "per 1. Juli 2026"],
    [],
    ["2.1 Position 1779.00 PlGF", "Die Position 1779.00 ist neu.", "Seite 3 von 3"],
]
LOCKED_PAGES = [
    ["Kommentar zu den Änderungen", "per 1. Juli 2023"],
    [
        "2.3 Position 1234.00 Testfamilie",
        "Ein gesperrter Text zur Position 1234.00.",
        "Seite 2 von 2",
    ],
]
SEALED_PAGES = [
    ["Kommentar zu den Änderungen", "per 1. Januar 2027"],
    ["2.1 Position 4321.00 Vorpublikation", "Ein versiegelter Text.", "Seite 2 von 2"],
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def words(text: str) -> int:
    """Stand-in token counter: one token per whitespace-separated word."""

    return len(text.split())


def float32(vector: list[float]) -> list[float]:
    return array("f", vector).tolist()


class Embedder:
    """The offline hashing embedder rounded to float32, counting its calls; fails on request."""

    dimension = 16

    def __init__(self, fail_after: int | None = None) -> None:
        self._inner = HashingEmbedder()
        self.passages = 0
        self._fail_after = fail_after

    def embed(self, text: str) -> list[float]:
        """A passage vector; raises once ``fail_after`` vectors were made."""
        if self._fail_after is not None and self.passages >= self._fail_after:
            raise RuntimeError("embedder failed")
        self.passages += 1
        return float32(self._inner.embed(text))

    def embed_query(self, text: str) -> list[float]:
        """A query vector (the stub has no query/passage asymmetry)."""
        return float32(self._inner.embed_query(text))


class ReverseReranker:
    """Scores the n-th candidate n: the last of the top N comes first."""

    model_id = "reverse (test stub)"

    def score(self, query: str, texts: list[str]) -> list[float]:
        """Ascending scores: the last candidate scores highest."""
        return [float(n) for n in range(len(texts))]


def write_manifest(root: Path, name: str, docs: list[tuple]) -> Path:
    """Write the PDFs of ``docs`` (edition, pages, file name, write) and a manifest listing them.

    Each edition also lists a workbook that is never read. A document with ``write`` False is
    listed with its hash but not written to disk, so any attempt to read it refuses the ingest.
    """

    editions: dict[str, list[dict]] = {}
    for edition, pages, filename, write in docs:
        data = make_pdf(pages)
        relative = f"data/raw/{edition}/{filename}"
        if write:
            (root / relative).parent.mkdir(parents=True, exist_ok=True)
            (root / relative).write_bytes(data)
        editions.setdefault(edition, []).append(
            {
                "kind": "commentary_pdf",
                "path": relative,
                "sha256": sha(data),
                "source_url": URL[edition],
            }
        )
    manifest = root / "data" / "manifests" / name
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps(
            {
                "manifest_version": 1,
                "tariff_system": "EAL",
                "editions": [
                    {
                        "effective_date": edition,
                        "documents": [
                            {
                                "kind": "full_list_xlsx",
                                "path": f"data/raw/{edition}/{name}.xlsx",
                                "sha256": sha(f"{name}/{edition}".encode()),
                            },
                            *documents,
                        ],
                    }
                    for edition, documents in sorted(editions.items())
                ],
            }
        ),
        encoding="utf-8",
    )
    return manifest


def sources(root: Path, name: str, *docs: tuple) -> list[pi.Source]:
    """Sources for ``docs``: (edition, pages), optionally with a file name and ``write``."""

    full = [
        (
            d[0],
            d[1],
            d[2] if len(d) > 2 else "Kommentar.pdf",
            d[3] if len(d) > 3 else True,
        )
        for d in docs
    ]
    return pi.sources_from_manifest(write_manifest(root, name, full))


def write_exclusions(
    path: Path,
    excluded: list[dict],
    *,
    sealed_from: str | None = SEALED,
    status: str = "frozen",
) -> Path:
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "status": status,
                "sealed_from": sealed_from,
                "excluded": excluded,
            }
        ),
        encoding="utf-8",
    )
    return path


def write_settings(path: Path, settings: pi.IndexSettings, *, frozen: bool) -> Path:
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "frozen": frozen,
                "settings": settings.model_dump(mode="json"),
            }
        ),
        encoding="utf-8",
    )
    return path


NONE = pi.ExclusionList(version=1, status="frozen", sealed_from=None, excluded=())


@pytest.fixture(params=ENGINES)
def database(request, tmp_path) -> Iterator[str]:
    """The URL of an empty database: a SQLite file, or a Postgres scratch database."""

    if request.param == "sqlite":
        yield f"sqlite:///{tmp_path / 'index.db'}"
        return
    import psycopg  # noqa: PLC0415 - only the Postgres leg needs the driver loaded

    scratch = f"passage_index_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(PG_URL, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{scratch}"')
    try:
        yield urlparse(PG_URL)._replace(path=f"/{scratch}").geturl()
    finally:
        with psycopg.connect(PG_URL, autocommit=True) as admin:
            admin.execute(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = %s AND pid <> pg_backend_pid()",
                (scratch,),
            )
            admin.execute(f'DROP DATABASE IF EXISTS "{scratch}"')


@pytest.fixture
def open_index(database) -> Iterator:
    opened: list[pi.PassageIndex] = []

    def make(
        *, embedder=None, settings: pi.IndexSettings = SETTINGS, clock=lambda: NOW
    ) -> pi.PassageIndex:
        index = pi.PassageIndex.open(
            database,
            embedder=embedder or Embedder(),
            count_passage_tokens=words,
            count_query_tokens=words,
            settings=settings,
            clock=clock,
        )
        opened.append(index)
        return index

    yield make
    for index in opened:
        index.close()


def test_a_new_file_is_added_as_a_new_revision(open_index, tmp_path):
    index = open_index()
    first = index.ingest(sources(tmp_path, "a.json", (JUL, JULY)), exclusions=NONE)
    assert (first.published, first.revision, first.previous_revision) == (True, 1, None)
    assert [(d.action, d.edition, d.url_revision) for d in first.documents] == [
        ("added", JUL, 1)
    ]
    july = {
        h.passage_key for h in index.search("Position Tarif", editions=[JUL], k=10).hits
    }

    second = index.ingest(sources(tmp_path, "b.json", (JAN, JANUARY)), exclusions=NONE)
    assert (second.published, second.revision, second.previous_revision) == (True, 2, 1)
    assert [(d.action, d.edition) for d in second.documents] == [("added", JAN)]
    assert index.current_revision() == 2
    assert {
        h.passage_key for h in index.search("Position Tarif", editions=[JUL], k=10).hits
    } == july
    assert {h.edition for h in index.search("Tarif", k=10).hits} == {JAN, JUL}
    assert [r.revision for r in index.revisions()] == [1, 2]


def test_a_byte_identical_duplicate_is_recognised_and_adds_no_revision(
    open_index, tmp_path
):
    embedder = Embedder()
    index = open_index(embedder=embedder)
    index.ingest(sources(tmp_path, "a.json", (JUL, JULY)), exclusions=NONE)
    calls = embedder.passages

    again = index.ingest(
        sources(tmp_path, "b.json", (JUL, JULY, "Kopie.pdf")), exclusions=NONE
    )

    assert (again.published, again.revision, again.previous_revision) == (False, 1, 1)
    assert [(d.action, d.document_sha256) for d in again.documents] == [
        ("duplicate", sha(make_pdf(JULY)))
    ]
    assert (again.embedded, embedder.passages) == (0, calls)
    assert [r.revision for r in index.revisions()] == [1]


def test_a_corrected_document_at_the_same_url_supersedes_the_old_one(
    open_index, tmp_path
):
    embedder = Embedder()
    index = open_index(embedder=embedder)
    index.ingest(sources(tmp_path, "v1.json", (JUL, JULY)), exclusions=NONE)
    calls = embedder.passages

    new = index.ingest(
        sources(tmp_path, "v2.json", (JUL, JULY_CORRECTED, "Kommentar v2.pdf")),
        exclusions=NONE,
    )

    old_sha, new_sha = sha(make_pdf(JULY)), sha(make_pdf(JULY_CORRECTED))
    assert (new.published, new.revision, new.previous_revision) == (True, 2, 1)
    assert [
        (d.action, d.document_sha256, d.url_revision, d.supersedes)
        for d in new.documents
    ] == [("corrected", new_sha, 2, old_sha)]
    # Only the changed passage needs a vector; the unchanged one reuses its embedding.
    assert new.embedded == embedder.passages - calls == 1
    hits = index.search("Auftragstaxe 4700.00", editions=[JUL], k=10).hits
    assert {h.document_sha256 for h in hits} == {new_sha}
    assert any("berichtigt" in h.text for h in hits)
    assert {h.document_revision for h in hits} == {2}


def test_an_old_citation_resolves_to_its_old_text_and_the_replacing_revision(
    open_index, tmp_path
):
    index = open_index()
    index.ingest(sources(tmp_path, "v1.json", (JUL, JULY)), exclusions=NONE)
    old = {h.page: h for h in index.search("Position Tarif", editions=[JUL], k=10).hits}
    index.ingest(
        sources(tmp_path, "v2.json", (JUL, JULY_CORRECTED, "Kommentar v2.pdf")),
        exclusions=NONE,
    )

    changed = index.resolve(1, old[3].passage_key)
    assert changed.text == old[3].text
    assert (changed.revision, changed.current_revision, changed.replaced_in) == (
        1,
        2,
        2,
    )
    assert changed.note == "ersetzt in Revision 2"
    assert (
        changed.successor_key is not None and changed.successor_text_unchanged is False
    )
    unchanged = index.resolve(1, old[2].passage_key)
    assert (
        unchanged.note == "ersetzt in Revision 2"
        and unchanged.successor_text_unchanged is True
    )
    current = index.resolve(2, changed.successor_key)
    assert (current.note, current.replaced_in) == (None, None)
    assert "berichtigt" in current.text
    with pytest.raises(pi.PassageIndexError, match="not in revision 2"):
        index.resolve(2, old[3].passage_key)


def test_an_edition_without_passages_gives_a_notice_not_an_empty_list(
    open_index, tmp_path
):
    index = open_index()
    index.ingest(
        sources(tmp_path, "a.json", (OLD, NO_HEADINGS), (JUL, JULY)), exclusions=NONE
    )

    empty = index.search("Änderungen", editions=[OLD], k=5)
    assert empty.hits == []
    assert [(n.kind, n.edition) for n in empty.notices] == [
        ("edition_without_passages", OLD)
    ]
    assert "keine Passagen" in empty.notices[0].text
    unknown = index.search("Änderungen", editions=["2019-01-01"], k=5)
    assert [(n.kind, n.edition) for n in unknown.notices] == [
        ("edition_not_indexed", "2019-01-01")
    ]
    both = index.search("Position", editions=[OLD, JUL], k=5)
    assert both.hits and [n.kind for n in both.notices] == ["edition_without_passages"]


def test_a_page_without_text_keeps_its_role_and_a_not_machine_readable_notice(
    open_index, tmp_path
):
    index = open_index()
    index.ingest(sources(tmp_path, "a.json", (JUL, BLANK_PAGE)), exclusions=NONE)

    [document] = index.coverage().documents
    assert (document.role, document.pages_not_machine_readable) == ("kommentar", [2])
    result = index.search("Position", editions=[JUL], k=5)
    assert result.hits
    [notice] = [n for n in result.notices if n.kind == "page_not_machine_readable"]
    assert (notice.edition, notice.page, notice.role) == (JUL, 2, "kommentar")
    assert "nicht maschinell lesbar" in notice.text


def test_a_query_over_the_model_limit_is_refused(open_index, tmp_path):
    index = open_index()
    index.ingest(sources(tmp_path, "a.json", (JUL, JULY)), exclusions=NONE)

    assert index.search(" ".join(["Tarif"] * SETTINGS.model_limit), k=5).hits
    with pytest.raises(pi.QueryTooLong, match="model limit 80"):
        index.search(" ".join(["Tarif"] * (SETTINGS.model_limit + 1)), k=5)


def test_search_filters_by_edition_role_and_date_and_returns_the_hit_contract(
    open_index, tmp_path
):
    index = open_index()
    index.ingest(
        sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY)), exclusions=NONE
    )

    july = index.search("Position 1779.00 kumulierbar", editions=[JUL], k=3)
    assert {h.edition for h in july.hits} == {JUL}
    assert [h.rank for h in july.hits] == list(range(1, len(july.hits) + 1))
    top = july.hits[0]
    assert (top.section, top.page, top.page_label) == ("2.1", 2, "Seite 2 von 3")
    assert top.codes == ("1777.00", "1779.00")
    assert (top.role, top.revision, top.document_revision, top.source_url) == (
        "kommentar",
        1,
        1,
        URL[JUL],
    )
    assert (top.valid_from, top.valid_to, top.publication_date) == (JUL, None, None)
    assert top.recorded_at == NOW.isoformat()
    assert top.locator == "kommentar/2026-07-01/p2/s2.1/1"
    assert top.scores.bm25 > 0 and top.scores.rrf > 0 and top.scores.dense is not None
    assert top.scores.rerank is None
    january = index.search("Procalcitonin", editions=[JAN], k=1).hits[0]
    assert (january.valid_from, january.valid_to) == (JAN, JUL)
    assert {
        h.edition for h in index.search("Tarif", as_of="2026-03-01", k=10).hits
    } == {JAN}
    assert {
        h.edition for h in index.search("Tarif", as_of="2026-08-01", k=10).hits
    } == {JUL}
    not_yet = index.search("Tarif", editions=[JUL], as_of="2026-03-01", k=5)
    assert not_yet.hits == [] and [n.kind for n in not_yet.notices] == [
        "edition_not_in_force"
    ]
    amendments = index.search("Tarif", roles=["änderung"], k=5)
    assert amendments.hits == [] and [n.kind for n in amendments.notices] == [
        "no_documents"
    ]
    with pytest.raises(pi.PassageIndexError, match="unknown role"):
        index.search("Tarif", roles=["memo"], k=5)


def test_the_hybrid_ranking_equals_the_in_memory_retriever(open_index, tmp_path):
    manifest = write_manifest(
        tmp_path,
        "a.json",
        [(JAN, JANUARY, "Kommentar.pdf", True), (JUL, JULY, "Kommentar.pdf", True)],
    )
    index = open_index()
    index.ingest(pi.sources_from_manifest(manifest), exclusions=NONE)
    built = corpus.build_corpus(
        manifest,
        count_passage_tokens=words,
        token_budget=SETTINGS.token_budget,
        model_limit=SETTINGS.model_limit,
    )
    retriever = retrieval.Retriever(built.passages, embedder=Embedder())

    for query in ("Position 1368.00", "Der Tarif sinkt", "Auftragstaxe 4700.00 TP"):
        for method in retrieval.METHODS:
            for editions in ([JUL], [JAN, JUL]):
                expected = [
                    h.passage_id
                    for h in retriever.rank(query, method=method, editions=editions)
                ]
                hits = index.search(
                    query, editions=editions, k=len(expected), method=method
                ).hits
                assert [h.locator.removeprefix("kommentar/") for h in hits] == expected


def test_a_reranker_reorders_the_top_n_and_reports_its_scores(open_index, tmp_path):
    index = open_index(settings=SETTINGS.model_copy(update={"rerank_top_n": 2}))
    index.ingest(
        sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY)), exclusions=NONE
    )

    plain = index.search("Position Tarif", k=10).hits
    reranked = index.search("Position Tarif", k=10, reranker=ReverseReranker()).hits

    assert len(plain) == 3
    assert [h.passage_key for h in reranked[:2]] == [h.passage_key for h in plain[:2]][
        ::-1
    ]
    assert [h.passage_key for h in reranked[2:]] == [h.passage_key for h in plain[2:]]
    assert [h.scores.rerank for h in reranked] == [1.0, 0.0, None]
    assert [h.rank for h in reranked] == [1, 2, 3]


def test_development_snapshots_skip_locked_sources_without_reading_them(
    open_index, tmp_path
):
    exclusions = pi.load_exclusions(
        write_exclusions(
            tmp_path / "split.json",
            [{"document_sha256": sha(make_pdf(LOCKED_PAGES)), "reason": "test"}],
        )
    )
    index = open_index()
    # Neither locked file exists on disk: reading one would refuse the whole ingest.
    report = index.ingest(
        sources(
            tmp_path,
            "a.json",
            (LOCKED, LOCKED_PAGES, "x.pdf", False),
            (JUL, JULY),
            (SEALED, SEALED_PAGES, "y.pdf", False),
        ),
        exclusions=exclusions,
    )

    assert [(d.edition, d.action, d.reason) for d in report.documents] == [
        (LOCKED, "skipped_locked", "test"),
        (JUL, "added", None),
        (SEALED, "skipped_locked", "sealed"),
    ]
    assert report.exclusions_sha256 == exclusions.sha256()
    assert {h.edition for h in index.search("Text Position", k=20).hits} == {JUL}
    assert [d.edition for d in index.coverage().documents] == [JUL]


def test_a_section_level_exclusion_drops_only_that_section(open_index, tmp_path):
    exclusions = pi.ExclusionList(
        version=1,
        status="frozen",
        sealed_from=None,
        excluded=(
            pi.Exclusion(
                document_sha256=sha(make_pdf(JULY)), sections=("2.5",), reason="test"
            ),
        ),
    )
    index = open_index()
    report = index.ingest(
        sources(tmp_path, "a.json", (JUL, JULY)), exclusions=exclusions
    )

    assert [(d.action, d.excluded_sections) for d in report.documents] == [
        ("added", ("2.5",))
    ]
    assert {h.section for h in index.search("Position Tarif", k=10).hits} == {"2.1"}


def test_a_source_locked_after_indexing_leaves_the_next_development_revision(
    open_index, tmp_path
):
    index = open_index()
    index.ingest(
        sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY)), exclusions=NONE
    )
    cited = index.search("Procalcitonin", editions=[JAN], k=1).hits[0]
    locking = pi.ExclusionList(
        version=1,
        status="frozen",
        sealed_from=None,
        excluded=(pi.Exclusion(document_sha256=sha(make_pdf(JANUARY)), reason="test"),),
    )

    report = index.ingest(sources(tmp_path, "b.json", (JUL, JULY)), exclusions=locking)

    assert (report.published, report.revision) == (True, 2)
    assert sorted((d.edition, d.action) for d in report.documents) == [
        (JAN, "withdrawn_locked"),
        (JUL, "duplicate"),
    ]
    assert {h.edition for h in index.search("Tarif Position", k=10).hits} == {JUL}
    assert index.resolve(1, cited.passage_key).note == "entfernt in Revision 2"


SEAL = pi.ExclusionList(version=1, status="frozen", sealed_from=SEALED, excluded=())


def test_a_document_locked_by_its_new_dates_leaves_the_next_revision_unread(open_index, tmp_path):
    index = open_index()
    plain = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index.ingest(plain, exclusions=SEAL)
    cited = index.search("Neugeborenen-Screening", editions=[JUL], k=1).hits[0]
    january, july = plain
    (july.root / july.document.path).unlink()  # any attempt to read it would refuse the ingest

    report = index.ingest(
        [january, replace(july, effective_dates=(JUL, SEALED))], exclusions=SEAL
    )

    assert [(d.edition, d.action, d.reason) for d in report.documents] == [
        (JAN, "duplicate", None),
        (JUL, "withdrawn_locked", "sealed"),
    ]
    assert (report.published, report.revision) == (True, 2)
    assert {h.edition for h in index.search("Position Tarif", k=20).hits} == {JAN}
    assert index.resolve(1, cited.passage_key).note == "entfernt in Revision 2"


@pytest.mark.parametrize("indexed_before", [True, False])
def test_a_date_once_stated_is_not_taken_back_by_a_later_ingest(open_index, tmp_path, indexed_before):
    """The later ingest brings the same bytes with the earlier dates alone, as an older dates file would."""
    january, july = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([january, july] if indexed_before else [january], exclusions=SEAL)
    index.ingest([january, replace(july, effective_dates=(JUL, SEALED))], exclusions=SEAL)

    report = index.ingest([january, july], exclusions=SEAL)

    assert [(d.edition, d.action, d.reason) for d in report.documents] == [
        (JAN, "duplicate", None),
        (JUL, "skipped_locked", "sealed"),
    ]
    assert {h.edition for h in index.search("Position Tarif", k=20).hits} == {JAN}


def test_a_document_sealed_by_a_later_stated_date_is_read_in_no_earlier_revision_either(open_index, tmp_path):
    """A stored comparison reads the revision it was built on. That revision still holds the document, whose row keeps the dates of
    the first ingest: what may be read is decided by every date stated since."""
    january, july = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([january, july], exclusions=SEAL)
    before = index.current_revision()
    seen = lambda sha256, edition, dates: max(dates) < SEALED  # noqa: E731 - the seal, as a reader asks it
    assert {h.edition for h in index.search("Position Tarif", k=20, revision=before, permitted=seen).hits} == {JAN, JUL}
    index.ingest([january, replace(july, effective_dates=(JUL, SEALED))], exclusions=SEAL)

    assert {h.edition for h in index.search("Position Tarif", k=20, revision=before, permitted=seen).hits} == {JAN}
    assert {row["edition"] for row in index.passages(before, permitted=seen)} == {JAN}
    assert [d.edition for d in index.coverage(before, permitted=seen).documents] == [JAN]
    assert {d.edition: d.effective_dates for d in index.held(before)} == {JAN: (JAN,), JUL: (JUL, SEALED)}
    # how long a document was in force is read as before
    assert [(d.edition, d.valid_from, d.valid_to) for d in index.coverage(before).documents] == [(JAN, JAN, JUL), (JUL, JUL, None)]


def test_an_index_made_before_the_dates_were_kept_hands_out_no_withdrawn_document(open_index, tmp_path):
    """Such an index lost the later date, but not that a lock has taken the document out since."""
    january, july = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([january, july], exclusions=SEAL)
    before = index.current_revision()
    index.ingest([january, replace(july, effective_dates=(JUL, SEALED))], exclusions=SEAL)
    index._db.execute("DELETE FROM {p}stated_date", ())
    index = open_index()  # opened by today's code for the first time
    seen = lambda sha256, edition, dates: max(dates) < SEALED  # noqa: E731 - the seal, as a reader asks it

    assert {h.edition for h in index.search("Position Tarif", k=20, revision=before, permitted=seen).hits} == {JAN}
    assert {row["edition"] for row in index.passages(before, permitted=seen)} == {JAN}
    assert [d.edition for d in index.coverage(before, permitted=seen).documents] == [JAN]

    # neither the same bytes with the first date alone nor a new file of the address bring it back
    again = index.ingest([january, july], exclusions=SEAL)
    assert [(d.edition, d.action) for d in again.documents] == [(JAN, "duplicate"), (JUL, "skipped_locked")]
    (corrected,) = sources(tmp_path, "b.json", (JUL, JULY_CORRECTED, "Kommentar v2.pdf"))
    index.ingest([january, corrected], exclusions=SEAL)
    held = {row["document_sha256"] for row in index.passages(before, permitted=seen)}
    assert held == {january.sha256}


def test_a_seal_set_later_withdraws_a_document_by_a_date_only_an_ingest_stated(open_index, tmp_path):
    january, july = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([january, july], exclusions=NONE)
    index.ingest([replace(july, effective_dates=(JUL, SEALED))], exclusions=NONE)

    report = index.ingest([january], exclusions=SEAL)

    assert [(d.edition, d.action) for d in report.documents] == [(JAN, "duplicate"), (JUL, "withdrawn_locked")]
    assert {h.edition for h in index.search("Position Tarif", k=20).hits} == {JAN}


@pytest.mark.parametrize("sealed_first", [True, False])
def test_one_batch_that_states_a_locked_date_for_the_same_bytes_adds_nothing(
    open_index, tmp_path, sealed_first
):
    [plain] = sources(tmp_path, "a.json", (JUL, JULY, "Kommentar.pdf", False))
    batch = [plain, replace(plain, effective_dates=(JUL, SEALED))]
    index = open_index()

    report = index.ingest(batch[::-1] if sealed_first else batch, exclusions=SEAL)

    assert [(d.edition, d.action) for d in report.documents] == [(JUL, "skipped_locked")] * 2
    assert index.coverage().documents == []


def test_the_date_the_index_stores_for_the_bytes_locks_them_too(open_index, tmp_path):
    january, july = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([january], exclusions=SEAL)
    index.ingest_locked(
        [replace(july, effective_dates=(JUL, SEALED))],
        exclusions=SEAL,
        frozen_settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
    )

    report = index.ingest([january, july], exclusions=SEAL)

    assert [(d.edition, d.action) for d in report.documents] == [
        (JAN, "duplicate"),
        (JUL, "skipped_locked"),
    ]
    assert {h.edition for h in index.search("Position Tarif", k=20).hits} == {JAN}


def test_a_locked_date_stored_while_the_same_bytes_are_embedded_still_locks_them(
    database, tmp_path
):
    january, july = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    frozen = write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True)

    def opened(embedder: Embedder) -> pi.PassageIndex:
        return pi.PassageIndex.open(
            database,
            embedder=embedder,
            count_passage_tokens=words,
            count_query_tokens=words,
            settings=SETTINGS,
            clock=lambda: NOW,
        )

    other = opened(Embedder())
    other.ingest([january], exclusions=SEAL)

    class Meanwhile(Embedder):
        """Lets another ingest store the sealed date before the first vector of this one."""

        def embed(self, text: str) -> list[float]:
            if self.passages == 0:
                other.ingest_locked(
                    [replace(july, effective_dates=(JUL, SEALED))],
                    exclusions=SEAL,
                    frozen_settings=frozen,
                )
            return super().embed(text)

    index = opened(Meanwhile())
    try:
        report = index.ingest([july], exclusions=SEAL)
        assert [(d.edition, d.action) for d in report.documents] == [(JUL, "skipped_locked")]
        assert {h.edition for h in index.search("Position Tarif", k=20).hits} == {JAN}
    finally:
        index.close()
        other.close()


def test_locked_sources_enter_only_an_evaluation_revision_under_frozen_settings(
    open_index, tmp_path
):
    exclusions = pi.load_exclusions(
        write_exclusions(
            tmp_path / "split.json",
            [{"document_sha256": sha(make_pdf(LOCKED_PAGES)), "reason": "test"}],
        )
    )
    index = open_index()
    both = sources(tmp_path, "a.json", (LOCKED, LOCKED_PAGES), (JUL, JULY))
    locked, july = both
    index.ingest(both, exclusions=exclusions)

    with pytest.raises(pi.PassageIndexError, match="frozen settings"):
        index.ingest_locked(
            [locked], exclusions=exclusions, frozen_settings=tmp_path / "none.json"
        )
    draft = write_settings(tmp_path / "draft.json", SETTINGS, frozen=False)
    with pytest.raises(pi.PassageIndexError, match="not frozen"):
        index.ingest_locked([locked], exclusions=exclusions, frozen_settings=draft)
    other = write_settings(
        tmp_path / "other.json",
        SETTINGS.model_copy(update={"token_budget": 50}),
        frozen=True,
    )
    with pytest.raises(pi.PassageIndexError, match="differ"):
        index.ingest_locked([locked], exclusions=exclusions, frozen_settings=other)
    frozen = write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True)
    with pytest.raises(pi.PassageIndexError, match="not a locked source"):
        index.ingest_locked([july], exclusions=exclusions, frozen_settings=frozen)

    report = index.ingest_locked(
        [locked], exclusions=exclusions, frozen_settings=frozen
    )

    assert (
        report.kind,
        report.published,
        report.revision,
        report.previous_revision,
    ) == ("evaluation", True, 2, 1)
    assert report.frozen_settings_sha256 == sha(frozen.read_bytes())
    assert [(d.edition, d.action, d.reason) for d in report.documents] == [
        (LOCKED, "added_locked", "test")
    ]
    assert (index.current_revision(), index.current_revision("evaluation")) == (1, 2)
    assert {h.edition for h in index.search("Text Position", k=20).hits} == {JUL}
    assert {
        h.edition for h in index.search("Text Position", k=20, revision=2).hits
    } == {JUL, LOCKED}
    [evaluation] = [r for r in index.revisions() if r.revision == 2]
    assert (
        evaluation.kind,
        evaluation.settings_sha256,
        evaluation.frozen_settings_sha256,
    ) == ("evaluation", SETTINGS.sha256(), report.frozen_settings_sha256)


def test_a_failed_ingest_publishes_nothing(open_index, tmp_path):
    index = open_index()
    index.ingest(sources(tmp_path, "a.json", (JUL, JULY)), exclusions=NONE)
    january = sources(tmp_path, "b.json", (JAN, JANUARY))
    (tmp_path / "data/raw" / JAN / "Kommentar.pdf").write_bytes(make_pdf(NO_HEADINGS))
    with pytest.raises(pi.PassageIndexError, match="sha256 mismatch"):
        index.ingest(january, exclusions=NONE)

    failing = open_index(embedder=Embedder(fail_after=0))
    with pytest.raises(RuntimeError, match="embedder failed"):
        failing.ingest(
            sources(tmp_path, "c.json", (OLD, JANUARY, "Januar.pdf")), exclusions=NONE
        )

    assert [r.revision for r in index.revisions()] == [1]
    assert {h.edition for h in index.search("Tarif Position", k=10).hits} == {JUL}


def test_the_exclusion_list_fails_closed(tmp_path):
    with pytest.raises(pi.PassageIndexError, match="not found"):
        pi.load_exclusions(tmp_path / "missing.json")
    unknown = tmp_path / "unknown.json"
    unknown.write_text(
        json.dumps(
            {
                "version": 1,
                "status": "frozen",
                "sealed_from": None,
                "excluded": [],
                "extra": 1,
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(pi.PassageIndexError, match="extra"):
        pi.load_exclusions(unknown)
    reason = write_exclusions(
        tmp_path / "reason.json", [{"document_sha256": "a" * 64, "reason": "maybe"}]
    )
    with pytest.raises(pi.PassageIndexError, match="reason"):
        pi.load_exclusions(reason)
    loaded = pi.load_exclusions(
        write_exclusions(
            tmp_path / "ok.json",
            [{"document_sha256": "a" * 64, "reason": "test", "sections": ["2.3"]}],
            status="provisional",
        )
    )
    assert (loaded.status, loaded.sealed_from, loaded.excluded[0].sections) == (
        "provisional",
        SEALED,
        ("2.3",),
    )


def test_position_codes_are_exact_codes_only():
    text = "Die Positionen 1368.00 und 4700.00, nicht 21.6 TP oder 2026.07.01, dann 1779.00."
    assert pi.position_codes(text) == ("1368.00", "1779.00", "4700.00")


def test_commentary_source_manifests_keep_their_source_id_and_dates(tmp_path):
    data = make_pdf(JANUARY)
    path = tmp_path / "data/raw/2022-01-01/k.pdf"
    path.parent.mkdir(parents=True)
    path.write_bytes(data)
    manifest = tmp_path / "data/manifests/commentaries.json"
    manifest.parent.mkdir(parents=True)
    manifest.write_text(
        json.dumps(
            {
                "manifest_version": 1,
                "kind": "commentary_sources",
                "tariff_system": "EAL",
                "sources": [
                    {
                        "source_id": "2022-01-01",
                        "effective_dates": ["2022-01-01", "2022-02-01"],
                        "title": "Kommentar zu den Änderungen des Anhangs 3 KLV",
                        "path": "data/raw/2022-01-01/k.pdf",
                        "sha256": sha(data),
                        "source_url": f"{BAG}2022/k.pdf",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )

    [source] = pi.sources_from_manifest(manifest)

    assert (source.edition, source.effective_dates, source.role, source.sha256) == (
        "2022-01-01",
        ("2022-01-01", "2022-02-01"),
        "kommentar",
        sha(data),
    )


def test_a_page_level_exclusion_drops_every_passage_on_that_page(open_index, tmp_path):
    exclusions = pi.ExclusionList(
        version=1,
        status="frozen",
        sealed_from=None,
        excluded=(
            pi.Exclusion(
                document_sha256=sha(make_pdf(JULY)), pages=(3,), reason="test"
            ),
        ),
    )
    index = open_index()
    report = index.ingest(
        sources(tmp_path, "a.json", (JUL, JULY)), exclusions=exclusions
    )

    assert [(d.action, d.excluded_pages) for d in report.documents] == [("added", (3,))]
    assert {h.page for h in index.search("Position Tarif", k=10).hits} == {2}
    [document] = index.coverage().documents
    assert document.excluded_pages == [3]
    assert document.pages_without_passages == {
        "front matter before the first section heading": [1],
        pi.LOCKED_PAGE: [3],
    }


def test_a_frozen_family_split_becomes_an_exclusion_list(tmp_path):
    july = sources(tmp_path, "a.json", (JUL, JULY))
    split = tmp_path / "split.json"
    split.write_text(
        json.dumps(
            {
                "split": "tarifhub-shared-split",
                "version": 1,
                "reserved": [{"slot": "sealed-2027", "role": "test"}],
                "families": [
                    {
                        "family_id": "F-test",
                        "role": "test",
                        "sections": [f"{JUL}|2.5 Screening"],
                        "pages": [f"{JUL} p.3"],
                    },
                    {
                        "family_id": "F-train",
                        "role": "train",
                        "sections": [f"{JUL}|2.1 PlGF"],
                        "pages": [f"{JUL} p.2"],
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    exclusions = pi.exclusions_from_split(split, july)

    assert (exclusions.status, exclusions.sealed_from) == ("frozen", SEALED)
    assert exclusions.split_sha256 == sha(split.read_bytes())
    assert [
        (e.document_sha256, e.reason, e.sections, e.pages, e.note)
        for e in exclusions.excluded
    ] == [(sha(make_pdf(JULY)), "test", ("2.5",), (3,), "F-test")]
    with pytest.raises(
        pi.PassageIndexError, match="no commentary source for 2026-07-01"
    ):
        pi.exclusions_from_split(split, [])


def test_two_documents_for_one_url_in_one_ingest_are_refused(open_index, tmp_path):
    index = open_index()
    both = sources(
        tmp_path, "a.json", (JUL, JULY), (JUL, JULY_CORRECTED, "Kommentar v2.pdf")
    )

    with pytest.raises(pi.PassageIndexError, match="same URL and other bytes"):
        index.ingest(both, exclusions=NONE)
    assert index.revisions() == []


def test_two_concurrent_ingests_of_one_new_document_publish_one_revision(
    database, tmp_path
):
    """The second ingest plans only after the first has published (the write lock).

    The clock is first read inside the publishing transaction, after planning; there each
    ingest waits up to 2 s for the other. Under the lock the other cannot get there, the wait
    times out and the second ingest then finds a duplicate. Without the lock both would plan
    from the same empty index and collide.
    """
    import threading  # noqa: PLC0415 - only this test runs threads

    july = sources(tmp_path, "a.json", (JUL, JULY))
    barrier = threading.Barrier(2, timeout=2)
    reports: list[pi.IngestReport] = []
    errors: list[BaseException] = []

    def clock() -> datetime:
        try:
            barrier.wait()
        except threading.BrokenBarrierError:
            pass
        return NOW

    def run() -> None:
        try:
            index = pi.PassageIndex.open(
                database,
                embedder=Embedder(),
                count_passage_tokens=words,
                count_query_tokens=words,
                settings=SETTINGS,
                clock=clock,
            )
            try:
                reports.append(index.ingest(july, exclusions=NONE))
            finally:
                index.close()
        except BaseException as exc:  # noqa: BLE001 - reported by the assertion below
            errors.append(exc)

    threads = [threading.Thread(target=run) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)

    assert errors == []
    assert sorted((r.published, r.revision) for r in reports) == [(False, 1), (True, 1)]
    assert sorted(d.action for r in reports for d in r.documents) == [
        "added",
        "duplicate",
    ]


def test_an_as_of_date_no_document_covers_gives_a_notice_not_an_empty_list(
    open_index, tmp_path
):
    # issue #97: without an edition filter the date alone leaves nothing in force
    index = open_index()
    index.ingest(
        sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY)), exclusions=NONE
    )
    before = index.search("Tarif", as_of="2025-06-01", k=5)
    assert before.hits == []
    assert [(n.kind, n.text) for n in before.notices] == [
        ("nothing_in_force", "Am 2025-06-01 gilt keine Fassung im Index.")
    ]


@pytest.mark.parametrize("spelling", ["20260101", "2026-W01-4"])
def test_an_as_of_date_selects_the_same_documents_in_any_iso_spelling(
    open_index, tmp_path, spelling
):
    # issue #97: 1 January 2026 (2026-W01-4 is the Thursday of ISO week 1) is in January's edition
    index = open_index()
    index.ingest(
        sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY)), exclusions=NONE
    )
    found = index.search("Tarif", as_of=spelling, k=10)
    assert {h.edition for h in found.hits} == {JAN}


# --------------------------------------------------------------------------- #
# The handbook: a document of no edition, beside the commentaries (addendum 2026-12-20)
# --------------------------------------------------------------------------- #

HB, HB_FROM, HB_QUOTE = "handbuch-test", "2026-04-01", "Ausgabe vom 1. April 2026"
HB_TITLE = f"HANDBUCH ZUR ANALYSENLISTE {HB_QUOTE}"
HANDBOOK = [
    [(56, "HANDBUCH ZUR ANALYSENLISTE"), (56, HB_QUOTE)],
    [
        (56, "Inhaltsübersicht"),
        (56, "1 Einleitung ........................ 3"),
        (56, "2 Taxen der Laboratorien ............ 3"),
        (530, "2"),
    ],
    [
        (56, "1 Einleitung"),
        (56, "Dieses Handbuch erläutert die Analysenliste."),
        (56, "2 Taxen der Laboratorien"),
        (56, "Die Auftragstaxe 4700.00 wird pro Auftrag verrechnet."),
        (56, "1"),
        (60, "Faktenblatt zur Auftragstaxe."),
        (530, "3"),
    ],
]
HB_PASSAGES = ["p3/s1/1", "p3/s2/1", "p3/fn1"]
BOTH = ["kommentar", "handbuch"]  # a supporting role is searched only when named


def write_dates(path: Path, entries: list[dict], **top: object) -> Path:
    path.write_text(
        json.dumps({"kind": "index_dates", "version": 1, "documents": entries} | top),
        encoding="utf-8",
    )
    return path


def handbook_entry(path: str, data: bytes, **changes: object) -> dict:
    """A dates entry filing a handbook under HB, valid and published from its title page date."""

    stated = {"kind": "title_page", "quote": HB_QUOTE}
    return {
        "path": path,
        "sha256": sha(data),
        "publication_date": HB_FROM,
        "publication_date_source": stated,
        "edition": HB,
        "effective_dates": [HB_FROM],
        "effective_dates_source": stated,
        "title": HB_TITLE,
    } | changes


def null_entry(source: pi.Source) -> dict:
    return {
        "path": source.document.path,
        "sha256": source.sha256,
        "publication_date": None,
        "publication_date_source": None,
        "checked": "its title page (test)",
    }


def write_handbook(
    root: Path, pages=HANDBOOK, *, write: bool = True, **changes: object
) -> tuple[Path, dict]:
    """The handbook PDF (on disk only if ``write``), an AL manifest listing it as a supporting
    document, and its dates entry."""

    data = make_layout_pdf(pages)
    relative = "data/raw/handbook/Handbuch.pdf"
    if write:
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_bytes(data)
    manifest = root / "data" / "manifests" / "hb.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    workbook = {"kind": "full_list_xlsx", "path": "data/raw/hb.xlsx", "sha256": sha(b"hb")}
    manifest.write_text(
        json.dumps(
            {
                "manifest_version": 1,
                "tariff_system": "EAL",
                "editions": [{"effective_date": JUL, "documents": [workbook]}],
                "supporting_documents": [
                    {
                        "kind": "handbook_pdf",
                        "path": relative,
                        "sha256": sha(data),
                        "source_url": f"{BAG}Handbuch.pdf",
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    return manifest, handbook_entry(relative, data, **changes)


def with_handbook(
    root: Path, *commentaries: tuple, pages=HANDBOOK, write: bool = True, **changes: object
) -> tuple[list[pi.Source], list[pi.Source]]:
    """The commentaries and the handbook as sources, each with the dates file's dates."""

    found = sources(root, "a.json", *commentaries)
    manifest, entry = write_handbook(root, pages, write=write, **changes)
    dates = pi.load_index_dates(
        write_dates(root / "dates.json", [*(null_entry(s) for s in found), entry])
    )
    return pi.with_dates(found, dates), pi.supporting_sources(manifest, dates)


def test_a_role_is_admitted_only_for_the_document_kind_that_maps_to_it(open_index, tmp_path):
    [july], [handbook] = with_handbook(tmp_path, (JUL, JULY))
    index = open_index()

    with pytest.raises(pi.PassageIndexError) as refused:
        index.ingest(
            [
                replace(july, role="handbuch", edition=HB),
                replace(handbook, role="kommentar", edition=JUL),
            ],
            exclusions=NONE,
        )
    assert refused.value.problems == (
        f"{july.document.path}: a commentary_pdf document cannot be indexed as handbuch",
        f"{handbook.document.path}: a handbook_pdf document cannot be indexed as kommentar",
    )
    with pytest.raises(pi.PassageIndexError, match="is no label of a supporting document"):
        index.ingest([replace(handbook, edition=JUL)], exclusions=NONE)
    assert index.revisions() == []


def test_the_handbook_is_indexed_beside_the_commentaries_under_its_own_role(
    open_index, tmp_path
):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    index = open_index()

    report = index.ingest([*commentaries, *handbook], exclusions=NONE)

    assert [(d.role, d.edition, d.action) for d in report.documents] == [
        ("kommentar", JAN, "added"),
        ("kommentar", JUL, "added"),
        ("handbuch", HB, "added"),
    ]
    found = index.search("Auftragstaxe 4700.00", roles=["handbuch"], k=10).hits
    assert sorted(h.locator for h in found) == sorted(f"handbuch/{HB}/{p}" for p in HB_PASSAGES)
    taxes = next(h for h in found if h.section == "2")
    assert (taxes.section_title, taxes.page, taxes.page_label, taxes.codes) == (
        "Taxen der Laboratorien",
        3,
        "3",
        ("4700.00",),
    )
    assert (taxes.role, taxes.edition, taxes.publication_date, taxes.recorded_at) == (
        "handbuch",
        HB,
        HB_FROM,
        NOW.isoformat(),
    )
    assert (taxes.valid_from, taxes.valid_to) == (HB_FROM, None)
    footnote = next(h for h in found if h.locator.endswith("/fn1"))
    assert (footnote.section, footnote.text) == (None, "Faktenblatt zur Auftragstaxe.")
    commentary = index.search("Auftragstaxe 4700.00", roles=["kommentar"], k=10).hits
    assert commentary and {h.role for h in commentary} == {"kommentar"}
    assert {h.publication_date for h in commentary} == {None}
    # the handbook's start ends no commentary: validity runs within a role
    january = index.search("Procalcitonin", editions=[JAN], k=1).hits[0]
    assert (january.valid_from, january.valid_to) == (JAN, JUL)
    cover = {d.edition: d for d in index.coverage().documents}
    assert (cover[HB].role, cover[HB].passages, cover[HB].pages_with_passages) == (
        "handbuch",
        3,
        [3],
    )
    assert cover[HB].pages_without_passages == {
        corpus.FRONT_MATTER: [1],
        corpus.TABLE_OF_CONTENTS: [2],
    }


def test_an_edition_or_a_date_selects_the_handbook_only_where_it_is_in_force(
    open_index, tmp_path
):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([*commentaries, *handbook], exclusions=NONE)

    def editions(**where) -> set[str]:
        found = index.search("Auftragstaxe Tarif", k=20, roles=BOTH, **where).hits
        return {h.edition for h in found}

    assert editions(editions=[JAN]) == {JAN}  # the handbook starts after 1 January
    assert editions(editions=[JUL]) == {JUL, HB}
    assert editions(editions=[HB]) == {HB}
    assert editions(as_of="2026-03-01") == {JAN}
    assert editions(as_of="2026-05-01") == {JAN, HB}
    assert editions(as_of="2026-08-01") == {JUL, HB}


def test_the_handbook_changes_no_commentary_ranking(open_index, tmp_path):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    index = open_index(settings=SETTINGS.model_copy(update={"rerank_top_n": 2}))
    index.ingest(commentaries, exclusions=NONE)
    index.ingest([*commentaries, *handbook], exclusions=NONE)
    assert [r.revision for r in index.revisions()] == [1, 2]

    compared = 0
    for query in ("Auftragstaxe 4700.00", "Der Tarif sinkt", "Position 1779.00 kumulierbar"):
        for method in retrieval.METHODS:
            for where in ({}, {"editions": [JUL]}, {"editions": [JAN, JUL]}, {"as_of": "2026-05-01"}):
                for reranker in (None, ReverseReranker()):
                    before = index.search(
                        query, k=10, method=method, reranker=reranker, revision=1, **where
                    )
                    after = index.search(
                        query,
                        k=10,
                        method=method,
                        reranker=reranker,
                        revision=2,
                        roles=["kommentar"],
                        **where,
                    )
                    unnamed = index.search(  # no roles: the supporting role is not searched
                        query, k=10, method=method, reranker=reranker, revision=2, **where
                    )
                    assert before.hits
                    for later in (after, unnamed):
                        assert [h.model_dump(exclude={"revision"}) for h in later.hits] == [
                            h.model_dump(exclude={"revision"}) for h in before.hits
                        ]
                        assert later.notices == before.notices
                    compared += 1
    assert compared == 3 * len(retrieval.METHODS) * 4 * 2
    both = index.search("Auftragstaxe", revision=2, k=20, roles=BOTH).hits
    assert "handbuch" in {h.role for h in both}


def test_the_seal_binds_the_handbook_path_without_reading_it(open_index, tmp_path):
    sealed = {"kind": "title_page", "quote": "Ausgabe vom 1. Januar 2027"}
    commentaries, handbook = with_handbook(
        tmp_path,
        (JUL, JULY),
        pages=[[(56, "HANDBUCH ZUR ANALYSENLISTE"), (56, sealed["quote"])], *HANDBOOK[1:]],
        write=False,  # reading it would refuse the whole ingest
        publication_date=SEALED,
        publication_date_source=sealed,
        effective_dates=[SEALED],
        effective_dates_source=sealed,
        title=f"HANDBUCH ZUR ANALYSENLISTE {sealed['quote']}",
    )
    exclusions = pi.load_exclusions(write_exclusions(tmp_path / "split.json", []))
    index = open_index()

    report = index.ingest([*commentaries, *handbook], exclusions=exclusions)

    assert [(d.edition, d.action, d.reason) for d in report.documents] == [
        (JUL, "added", None),
        (HB, "skipped_locked", "sealed"),
    ]
    assert {h.role for h in index.search("Auftragstaxe Tarif", k=20, roles=BOTH).hits} == {
        "kommentar"
    }


def test_a_handbook_the_exclusion_list_locks_whole_is_skipped_unread(open_index, tmp_path):
    commentaries, handbook = with_handbook(tmp_path, (JUL, JULY), write=False)
    locked = pi.Exclusion(document_sha256=handbook[0].sha256, reason="test")
    exclusions = pi.ExclusionList(
        version=1, status="frozen", sealed_from=None, excluded=(locked,)
    )

    report = open_index().ingest([*commentaries, *handbook], exclusions=exclusions)

    assert [(d.edition, d.action, d.reason) for d in report.documents] == [
        (JUL, "added", None),
        (HB, "skipped_locked", "test"),
    ]


@pytest.mark.parametrize(
    ("parts", "kept"),
    [({"sections": ("2",)}, ["p3/s1/1"]), ({"pages": (3,)}, [])],
    ids=["section", "page"],
)
def test_a_locked_section_or_page_of_the_handbook_takes_its_footnotes_too(
    open_index, tmp_path, parts, kept
):
    commentaries, handbook = with_handbook(tmp_path, (JUL, JULY))
    locked = pi.Exclusion(document_sha256=handbook[0].sha256, reason="test", **parts)
    exclusions = pi.ExclusionList(
        version=1, status="frozen", sealed_from=None, excluded=(locked,)
    )
    index = open_index()

    index.ingest([*commentaries, *handbook], exclusions=exclusions)

    found = index.search("Auftragstaxe Einleitung", roles=["handbuch"], k=20).hits
    assert [h.locator.removeprefix(f"handbuch/{HB}/") for h in found] == kept
    assert {h.role for h in index.search("Auftragstaxe", k=20).hits} >= {"kommentar"}


# a section that runs on to page 4: its heading stands on page 3, above text or at the foot
HB_RUNS_ON = [
    *HANDBOOK[:2],
    [
        (56, "1 Einleitung"),
        (56, "Dieses Handbuch erläutert die Analysenliste."),
        (56, "2 Taxen der Laboratorien"),
        (56, "Die Auftragstaxe 4700.00 wird pro Auftrag verrechnet."),
        (530, "3"),
    ],
    [(56, "Sie gilt auch für eine Nachbestellung am selben Tag."), (530, "4")],
]
HB_AT_FOOT = [
    *HANDBOOK[:2],
    [
        (56, "1 Einleitung"),
        (56, "Dieses Handbuch erläutert die Analysenliste."),
        (56, "2 Taxen der Laboratorien"),
        (530, "3"),
    ],
    [(56, "Die Auftragstaxe 4700.00 gilt auch für eine Nachbestellung."), (530, "4")],
]

HB_AFTER_BLANK = [*HB_AT_FOOT[:3], [], [(56, HB_AT_FOOT[3][0][1]), (530, "5")]]  # page 4 empty


@pytest.mark.parametrize(
    ("pages", "locked", "title"),
    [
        (HB_RUNS_ON, (), "Taxen der Laboratorien"),
        (HB_RUNS_ON, (3,), None),
        (HB_AT_FOOT, (), "Taxen der Laboratorien"),
        (HB_AT_FOOT, (3,), None),
        (HB_AFTER_BLANK, (), "Taxen der Laboratorien"),
        (HB_AFTER_BLANK, (3,), None),
    ],
    ids=["runs-on", "runs-on-locked", "at-foot", "at-foot-locked", "blank", "blank-locked"],
)
def test_a_passage_keeps_no_section_title_printed_on_a_locked_page(
    open_index, tmp_path, pages, locked, title
):
    commentaries, handbook = with_handbook(tmp_path, (JUL, JULY), pages=pages)
    entries = (
        (pi.Exclusion(document_sha256=handbook[0].sha256, reason="test", pages=locked),)
        if locked
        else ()
    )
    exclusions = pi.ExclusionList(version=1, status="frozen", sealed_from=None, excluded=entries)
    index = open_index()

    index.ingest([*commentaries, *handbook], exclusions=exclusions)

    last = len(pages)  # the section's text ends on the last page
    found = index.search("Auftragstaxe Nachbestellung", roles=["handbuch"], k=20).hits
    by_place = {h.locator.removeprefix(f"handbuch/{HB}/"): h for h in found}
    there = by_place[f"p{last}/s2/1"]
    assert (there.section, there.section_title) == ("2", title)
    assert all(h.page == last for h in found) if locked else len(found) > 1
    stored = index._db.rows("SELECT section_title FROM {p}passage WHERE page = %s", (last,))
    assert [r["section_title"] for r in stored] == [title]


# the review's recheck: a heading at the foot of page 3, a page of footnotes only, its text on 5
HB_FOOTNOTES_BETWEEN = [
    *HANDBOOK[:2],
    [*HANDBOOK[2][:4], (56, "2.1 Vertrauliches Detail"), (530, "3")],
    [*HANDBOOK[2][4:6], (530, "4")],
    HB_AFTER_BLANK[4],
]


def test_a_page_of_footnotes_hides_no_heading_on_a_locked_page(open_index, tmp_path):
    commentaries, handbook = with_handbook(tmp_path, (JUL, JULY), pages=HB_FOOTNOTES_BETWEEN)
    locked = pi.Exclusion(document_sha256=handbook[0].sha256, reason="test", pages=(3,))
    exclusions = pi.ExclusionList(
        version=1, status="frozen", sealed_from=None, excluded=(locked,)
    )
    index = open_index()

    index.ingest([*commentaries, *handbook], exclusions=exclusions)

    found = index.search("Nachbestellung", roles=["handbuch"], k=20).hits
    there = next(h for h in found if h.locator == f"handbuch/{HB}/p5/s2.1/1")
    assert (there.section, there.section_title) == ("2.1", None)
    stored = index._db.rows("SELECT section_title FROM {p}passage WHERE page = %s", (5,))
    assert [r["section_title"] for r in stored] == [None]


def test_a_search_with_no_document_to_read_says_so(open_index, tmp_path):
    [july] = sources(tmp_path, "a.json", (JUL, JULY))
    index = open_index()
    index.ingest([july], exclusions=NONE)

    refused = index.search("Tarif", permitted=lambda *_: False)
    assert not refused.hits
    assert [n.kind for n in refused.notices] == ["no_documents"]

    whole = pi.Exclusion(document_sha256=july.sha256, reason="test")
    locked = pi.ExclusionList(version=1, status="frozen", sealed_from=None, excluded=(whole,))
    index.ingest([july], exclusions=locked)  # withdraws the revision's only document
    assert [r.documents for r in index.revisions()] == [1, 0]
    withdrawn = index.search("Tarif")
    assert (withdrawn.revision, withdrawn.hits) == (2, [])
    assert [n.kind for n in withdrawn.notices] == ["no_documents"]


def test_a_selection_the_handbook_leaves_empty_says_so(open_index, tmp_path):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([*commentaries, *handbook], exclusions=NONE)

    for where in (
        {"roles": ["kommentar"], "editions": [HB]},  # the label names no commentary
        {"editions": [HB]},  # without roles the handbook is not searched
        {"roles": ["handbuch"], "editions": [JAN]},  # not in force on 1 January
        {"roles": ["handbuch"], "editions": [JUL], "as_of": "2026-03-01"},
    ):
        found = index.search("Auftragstaxe", **where)
        assert not found.hits
        assert [n.kind for n in found.notices] == ["no_documents"], where
    assert index.search("Auftragstaxe", roles=["handbuch"], editions=[HB]).hits


def test_the_dates_file_states_every_date_with_its_source(tmp_path):
    good = handbook_entry("data/raw/x.pdf", b"x")

    def load(*entries: dict, **top: object) -> pi.IndexDates:
        return pi.load_index_dates(write_dates(tmp_path / "d.json", list(entries), **top))

    assert load(good).entry(sha(b"x")).publication_date == HB_FROM
    february = {"kind": "title_page", "quote": "Ausgabe vom 30. Februar 2026"}
    for broken, message in (
        ({"publication_date_source": None}, "come together, or neither"),
        ({"publication_date": None}, "come together, or neither"),
        ({"publication_date": "2026-04-02"}, "print the publication date"),
        ({"publication_date_source": {"kind": "title_page", "quote": "Ausgabe 2026"}}, "print"),
        ({"publication_date_source": {"kind": "file_time", "quote": HB_QUOTE}}, "title_page"),
        ({"publication_date": "2026-02-30", "publication_date_source": february}, "range"),
        ({"effective_dates": None}, "come together, or none"),
        ({"effective_dates": ["2026-05-01"]}, "print the first effective date"),
        ({"effective_dates": [HB_FROM, HB_FROM]}, "strictly increasing"),
        ({"edition": "2026-04-01"}, "pattern"),
        ({"derived_from": "the effective date"}, "Extra inputs"),
    ):
        with pytest.raises(pi.PassageIndexError, match=message):
            load(good | broken)
    unchecked = {
        "path": "data/raw/y.pdf",
        "sha256": sha(b"y"),
        "publication_date": None,
        "publication_date_source": None,
    }
    with pytest.raises(pi.PassageIndexError, match="says what was checked"):
        load(unchecked)
    with pytest.raises(pi.PassageIndexError, match="same sha256"):
        load(good, good | {"path": "data/raw/z.pdf"})
    with pytest.raises(pi.PassageIndexError, match="integer 1"):
        load(good, version=True)
    with pytest.raises(pi.PassageIndexError, match="dates file not found"):
        pi.load_index_dates(tmp_path / "missing.json")


# --------------------------------------------------------------------------- #
# Publication dates from the publisher's page (second addendum of 2026-12-20)
# --------------------------------------------------------------------------- #

PAGE = "https://www.bag.admin.ch/de/analysenliste-al"
CAPTURE = f"https://web.archive.org/web/20260728131604/{PAGE}"
CAPTURED = "2026-07-28T13:16:04Z"
PRINTED = {
    OLD: ("18. März 2021", "2021-03-18"),
    JAN: ("19. Dezember 2025", "2025-12-19"),
    JUL: ("24. Juni 2026", "2026-06-24"),
}


def listed(url: str, data: bytes, printed: str = PRINTED[JUL][0], **changes: object) -> dict:
    """A page record's entry of one document: its link, title, format, size and date as printed
    (the size in kB of 1000 bytes, two decimals)."""

    return {
        "document_id": url.split("/dam/de/sd-web/")[1].split("/", maxsplit=1)[0],
        "url": url,
        "title": "Kommentar zu den Änderungen (test)",
        "format": "PDF",
        "size": f"{len(data) / 1000:.2f} kB",
        "date": printed,
    } | changes


def write_page_record(path: Path, entries: list[dict], **top: object) -> str:
    """A record of one capture of the publisher's page holding ``entries``; its SHA-256."""

    record = {
        "kind": "publisher_page_record",
        "version": 1,
        "page_url": PAGE,
        "capture_url": CAPTURE,
        "captured_at": CAPTURED,
        "fetched": {
            "url": CAPTURE.replace("131604/", "131604id_/"),
            "form": "id_",
            "retrieved_on": "2026-12-20",
            "content_encoding": "gzip",
            "body_bytes": 3,
            "body_sha256": sha(b"gz!"),
            "html_bytes": 4,
            "html_sha256": sha(b"html"),
        },
        "extraction": "each link that holds one of the document ids (test)",
        "entries": entries,
    }
    path.write_text(json.dumps(record | top), encoding="utf-8")
    return sha(path.read_bytes())


def page_source(entry: dict, record: str = "page.json", **changes: object) -> dict:
    """A dates file's publication date source restating a page record's entry."""

    return {
        "kind": "publisher_page",
        "record": record,
        "page_url": PAGE,
        "capture_url": CAPTURE,
        "captured_at": CAPTURED,
        "document_url": entry["url"],
        "printed": entry["date"],
        "size": entry["size"],
    } | changes


def page_entry(path: str, digest: str, published: str, source: dict) -> dict:
    """A dates entry whose publication date the publisher's page prints."""

    return {
        "path": path,
        "sha256": digest,
        "publication_date": published,
        "publication_date_source": source,
        "checked": "its title page prints only the amendment's dates (test)",
    }


def test_a_date_from_the_publishers_page_needs_its_entry_in_the_pinned_record(tmp_path):
    data = make_pdf(JULY)
    entry = listed(URL[JUL], data)
    path, digest = f"data/raw/{JUL}/Kommentar.pdf", sha(data)

    def load(*, entries=None, source=None, published=PRINTED[JUL][1], pins=None, **top):
        written = write_page_record(tmp_path / "page.json", entries or [entry], **top)
        dated = page_entry(path, digest, published, source or page_source(entry))
        pinned = [{"file": "page.json", "sha256": written}] if pins is None else pins
        return pi.load_index_dates(
            write_dates(tmp_path / "dates.json", [dated], page_records=pinned)
        )

    stated = load().entry(digest)
    assert (stated.publication_date, stated.publication_date_source.kind) == (
        PRINTED[JUL][1],
        "publisher_page",
    )
    gone = page_source(entry, record="gone.json")
    for case, message in (
        ({"pins": []}, "page.json is not pinned"),
        ({"pins": [{"file": "page.json", "sha256": sha(b"x")}]}, "SHA-256"),
        ({"pins": [{"file": "gone.json", "sha256": digest}], "source": gone}, "not found"),
        ({"entries": [listed(URL[JAN], data)]}, "holds no entry for"),
        ({"entries": [entry | {"date": "25. Juni 2026"}]}, "prints another date"),
        ({"entries": [entry | {"size": "1.00 kB"}]}, "prints another size"),
        ({"captured_at": "2026-07-29T00:00:00Z"}, "another capture"),
        ({"capture_url": CAPTURE.replace("131604", "131605")}, "another capture"),
        ({"published": "2026-06-25"}, "printed date must be the publication date"),
        ({"source": page_source(entry, printed="Juni 2026")}, "printed date must be"),
        ({"source": page_source(entry, quote="24. Juni 2026")}, "Extra inputs"),
        ({"entries": [entry | {"note": "x"}]}, "Extra inputs"),
        ({"entries": [entry | {"document_id": "another"}]}, "document id"),
        ({"entries": [entry, entry]}, "two entries"),
        ({"entries": [entry | {"size": "235.9 kB"}]}, "pattern"),
        (
            {
                "pins": [{"file": "../page.json", "sha256": digest}],
                "source": page_source(entry, record="../page.json"),
            },
            "pattern",
        ),
    ):
        with pytest.raises(pi.PassageIndexError, match=message):
            load(**case)
    # the page is admitted for publication dates only: validity stays with the title page
    handbook = handbook_entry("data/raw/hb.pdf", b"hb") | {
        "effective_dates_source": page_source(entry)
    }
    with pytest.raises(pi.PassageIndexError, match="title_page"):
        pi.load_index_dates(write_dates(tmp_path / "hb.json", [handbook]))


def dated_from_page(
    root: Path,
    found: list[pi.Source],
    *more: dict,
    url: dict | None = None,
    size: dict | None = None,
) -> pi.IndexDates:
    """A dates file dating each source of ``found`` as the page prints its edition's date
    (PRINTED), with ``more`` entries beside them, and the page record of their entries; ``url``
    lists an edition's document under another link, ``size`` prints another size for it."""

    url, size = url or {}, size or {}
    entries = {
        s.sha256: listed(
            url.get(s.edition, s.source_url),
            (root / s.document.path).read_bytes(),
            PRINTED[s.edition][0],
            **({"size": size[s.edition]} if s.edition in size else {}),
        )
        for s in found
    }
    digest = write_page_record(root / "page.json", list(entries.values()))
    return pi.load_index_dates(
        write_dates(
            root / "dates.json",
            [
                *(
                    page_entry(
                        s.document.path,
                        s.sha256,
                        PRINTED[s.edition][1],
                        page_source(entries[s.sha256]),
                    )
                    for s in found
                ),
                *more,
            ],
            page_records=[{"file": "page.json", "sha256": digest}],
        )
    )


def test_a_page_entry_dates_only_the_document_it_lists_at_its_manifest_url(tmp_path):
    [july] = sources(tmp_path, "a.json", (JUL, JULY))

    [dated] = pi.with_dates([july], dated_from_page(tmp_path, [july]))
    assert (dated.publication_date, dated.publication_source.document_url) == (
        PRINTED[JUL][1],
        july.source_url,
    )
    elsewhere = dated_from_page(tmp_path, [july], url={JUL: URL[JAN]})
    with pytest.raises(pi.PassageIndexError, match="lists it at another link"):
        pi.with_dates([july], elsewhere)
    manifest, entry = write_handbook(tmp_path)
    data = (tmp_path / entry["path"]).read_bytes()
    elsewhere = listed(f"{BAG}other/Handbuch.pdf", data)
    digest = write_page_record(tmp_path / "page.json", [elsewhere])
    dates = write_dates(
        tmp_path / "hb.json",
        [entry | {"publication_date_source": page_source(elsewhere), "publication_date": "2026-06-24"}],
        page_records=[{"file": "page.json", "sha256": digest}],
    )
    with pytest.raises(pi.PassageIndexError, match="lists it at another link"):
        pi.supporting_sources(manifest, pi.load_index_dates(dates))


def test_ingest_ties_a_page_entry_to_the_verified_bytes_by_its_printed_size(
    open_index, tmp_path
):
    found = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    length = len((tmp_path / found[1].document.path).read_bytes())
    index = open_index()

    for size in (length + 10, length - 10):  # 0.01 kB off, either way, in record and dates file
        off = dated_from_page(tmp_path, found, size={JUL: f"{size / 1000:.2f} kB"})
        with pytest.raises(pi.PassageIndexError, match="prints a size that is not of these bytes"):
            index.ingest(pi.with_dates(found, off), exclusions=NONE)
    assert index.revisions() == []
    index.ingest(pi.with_dates(found, dated_from_page(tmp_path, found)), exclusions=NONE)

    def dated(**bounds) -> list[tuple[str, str | None]]:
        hits = index.search("Tarif Auftragstaxe", k=20, **bounds).hits
        return sorted({(h.edition, h.publication_date) for h in hits})

    assert dated() == [(JAN, PRINTED[JAN][1]), (JUL, PRINTED[JUL][1])]
    assert dated(published_by="2026-06-23") == [(JAN, PRINTED[JAN][1])]
    assert dated(published_by=PRINTED[JUL][1], publication_known=True) == dated()


@pytest.mark.parametrize(
    ("size", "length", "fits"),
    [
        ("235.86 kB", 235862, True),
        ("235.87 kB", 235862, False),
        ("235.85 kB", 235862, False),
        ("208.82 kB", 208825, True),  # an exact half rounds either way (the BAG printed .82)
        ("208.83 kB", 208825, True),
        ("208.84 kB", 208825, False),
        ("55.29 kB", 55292, True),
        ("55.29 KB", 55292, False),
        ("55.3 kB", 55300, False),
    ],
)
def test_a_printed_size_fits_the_byte_length_rounded_to_ten_bytes(size, length, fits):
    assert pi.printed_size_fits(size, length) is fits


def test_ingest_admits_a_page_date_only_with_its_pinned_record_checked(open_index, tmp_path):
    found = sources(tmp_path, "a.json", (JUL, JULY))
    [july] = pi.with_dates(found, dated_from_page(tmp_path, found))
    # a dates file parsed past the loader: its page record was never checked
    unread = pi.IndexDates.model_validate_json((tmp_path / "dates.json").read_bytes())
    with pytest.raises(pi.PassageIndexError, match="read with load_index_dates"):
        pi.with_dates(found, unread)
    manifest, entry = write_handbook(tmp_path)
    linked = f"{BAG}hb-id/Handbuch.pdf"  # a link with a document id, as the page lists one
    manifest.write_text(manifest.read_text(encoding="utf-8").replace(f"{BAG}Handbuch.pdf", linked))
    shown = listed(linked, (tmp_path / entry["path"]).read_bytes())
    digest = write_page_record(tmp_path / "hb-page.json", [shown])
    hb_dates = write_dates(
        tmp_path / "hb.json",
        [
            entry
            | {
                "publication_date_source": page_source(shown, record="hb-page.json"),
                "publication_date": PRINTED[JUL][1],
            }
        ],
        page_records=[{"file": "hb-page.json", "sha256": digest}],
    )
    with pytest.raises(pi.PassageIndexError, match="read with load_index_dates"):
        pi.supporting_sources(manifest, pi.IndexDates.model_validate_json(hb_dates.read_bytes()))
    index = open_index()

    with pytest.raises(pi.PassageIndexError, match="needs its pinned page record"):
        index.ingest([replace(july, page_record=None)], exclusions=NONE)
    record = tmp_path / "page.json"
    record.write_text(record.read_text(encoding="utf-8").replace("24. Juni", "25. Juni"))
    with pytest.raises(pi.PassageIndexError, match="the dates file pins"):
        index.ingest([july], exclusions=NONE)
    assert index.revisions() == []


def test_a_date_stated_while_another_ingest_records_the_bytes_undated_is_refused(
    database, tmp_path
):
    """The comparison with the stored date runs again under the write lock: an undated ingest
    that publishes the same bytes after the dated one's first check cannot make it a duplicate."""

    found = sources(tmp_path, "a.json", (JUL, JULY))
    dated = pi.with_dates(found, dated_from_page(tmp_path, found))

    def opened(embedder: Embedder) -> pi.PassageIndex:
        return pi.PassageIndex.open(
            database,
            embedder=embedder,
            count_passage_tokens=words,
            count_query_tokens=words,
            settings=SETTINGS,
            clock=lambda: NOW,
        )

    undated = opened(Embedder())

    class Meanwhile(Embedder):
        """Lets the undated ingest publish before the first vector of the dated one."""

        def embed(self, text: str) -> list[float]:
            if self.passages == 0:
                undated.ingest(found, exclusions=NONE)
            return super().embed(text)

    index = opened(Meanwhile())
    try:
        with pytest.raises(pi.PassageIndexError, match="holds publication date None"):
            index.ingest(dated, exclusions=NONE)
        assert [r.revision for r in index.revisions()] == [1]
        assert {h.publication_date for h in index.search("Tarif", k=10).hits} == {None}
    finally:
        index.close()
        undated.close()


def test_an_index_holding_another_publication_date_for_the_same_bytes_refuses(
    open_index, tmp_path
):
    found = sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest(found, exclusions=NONE)  # no dates stated: null

    dated = pi.with_dates(found, dated_from_page(tmp_path, found))
    with pytest.raises(
        pi.PassageIndexError, match="the index holds publication date None for these bytes"
    ):
        index.ingest(dated, exclusions=NONE)
    assert [r.revision for r in index.revisions()] == [1]
    assert {h.publication_date for h in index.search("Tarif", k=10).hits} == {None}
    # the dates it holds again are a duplicate, as before
    assert index.ingest(found, exclusions=NONE).published is False


def test_a_selection_lists_the_documents_a_search_ranks_with_their_publication_dates(
    open_index, tmp_path
):
    found = sources(tmp_path, "a.json", (OLD, NO_HEADINGS), (JAN, JANUARY), (JUL, JULY))
    manifest, handbook = write_handbook(tmp_path)  # dated by its title page
    dates = dated_from_page(tmp_path, found, handbook)
    index = open_index()
    index.ingest(
        [*pi.with_dates(found, dates), *pi.supporting_sources(manifest, dates)],
        exclusions=NONE,
    )

    def picked(**where) -> list[tuple[str, str | None]]:
        return [(d.edition, d.publication_date) for d in index.select_documents(**where).documents]

    old, jan, jul, hb = (
        (OLD, "2021-03-18"),
        (JAN, "2025-12-19"),
        (JUL, "2026-06-24"),
        (HB, HB_FROM),
    )
    assert picked() == [old, jan, jul]  # a supporting role only when named
    assert picked(roles=BOTH) == [old, jan, hb, jul]
    assert picked(roles=BOTH, published_by="2021-12-31") == [old]  # no passage, still selected
    assert picked(roles=BOTH, published_by="2026-05-01") == [old, jan, hb]
    assert picked(roles=BOTH, publication_known=True) == [old, jan, hb, jul]
    assert [d.passages for d in index.select_documents(editions=[OLD]).documents] == [0]
    for where in ({"roles": BOTH, "published_by": "2026-05-01"}, {"published_by": "2020-12-31"}):
        selection = index.select_documents(**where)
        assert selection.notices == index.search("Tarif", **where).notices
    assert [n.kind for n in index.select_documents(published_by="2020-12-31").notices] == [
        "no_documents"
    ]
    with pytest.raises(pi.PassageIndexError, match="published_by 'Juni' is not an ISO date"):
        index.select_documents(published_by="Juni")


def test_every_source_needs_its_own_entry_in_the_dates_file(tmp_path):
    [july] = sources(tmp_path, "a.json", (JUL, JULY))

    def dated(*entries: dict) -> list[pi.Source]:
        dates = pi.load_index_dates(write_dates(tmp_path / "d.json", list(entries)))
        return pi.with_dates([july], dates)

    assert [(s.publication_date, s.publication_source) for s in dated(null_entry(july))] == [
        (None, None)
    ]
    with pytest.raises(pi.PassageIndexError, match="no entry in the dates file"):
        dated()
    with pytest.raises(pi.PassageIndexError, match="names it at data/raw/other.pdf"):
        dated(null_entry(july) | {"path": "data/raw/other.pdf"})
    with pytest.raises(pi.PassageIndexError, match="files a document of an edition"):
        dated(handbook_entry(july.document.path, make_pdf(JULY)))
    manifest, entry = write_handbook(tmp_path)
    unfiled = entry | dict.fromkeys(
        ("edition", "effective_dates", "effective_dates_source", "title")
    )
    with pytest.raises(pi.PassageIndexError, match="states no label, effective dates"):
        pi.supporting_sources(
            manifest, pi.load_index_dates(write_dates(tmp_path / "e.json", [unfiled]))
        )
    assert pi.supporting_sources(manifest, pi.load_index_dates(write_dates(tmp_path / "f.json", [])), kinds=()) == []


@pytest.mark.parametrize(
    ("changes", "what"),
    [
        (
            {
                "publication_date": "2026-04-02",
                "publication_date_source": {
                    "kind": "title_page",
                    "quote": "Ausgabe vom 2. April 2026",
                },
            },
            "publication date",
        ),
        (
            {
                "effective_dates": ["2026-04-02"],
                "effective_dates_source": {
                    "kind": "title_page",
                    "quote": "Ausgabe vom 2. April 2026",
                },
            },
            "first effective date",
        ),
    ],
    ids=["publication", "validity"],
)
def test_a_stated_date_must_stand_on_the_title_page(open_index, tmp_path, changes, what):
    commentaries, handbook = with_handbook(tmp_path, (JUL, JULY), **changes)
    index = open_index()

    with pytest.raises(pi.PassageIndexError, match=f"its {what} is not on page 1"):
        index.ingest([*commentaries, *handbook], exclusions=NONE)
    assert index.revisions() == []


def test_a_publication_bound_leaves_out_later_documents_and_keeps_unknown_dates_unless_asked(
    open_index, tmp_path
):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    index = open_index()
    index.ingest([*commentaries, *handbook], exclusions=NONE)

    def roles(**bounds) -> set[str]:
        found = index.search("Auftragstaxe Tarif", k=20, roles=BOTH, **bounds).hits
        return {h.role for h in found}

    assert roles() == {"kommentar", "handbuch"}
    assert roles(published_by="2026-03-31") == {"kommentar"}  # unknown dates stay
    assert roles(published_by=HB_FROM) == {"kommentar", "handbuch"}
    assert roles(publication_known=True) == {"handbuch"}
    assert roles(published_by=HB_FROM, publication_known=True) == {"handbuch"}
    empty = index.search(
        "Tarif", roles=BOTH, published_by="2026-03-31", publication_known=True, k=5
    )
    assert empty.hits == []
    assert [(n.kind, n.text) for n in empty.notices] == [
        (
            "no_documents",
            "Keine Dokumente mit bekanntem Veröffentlichungsdatum bis 2026-03-31 in Revision 1.",
        )
    ]
    with pytest.raises(pi.PassageIndexError, match="published_by 'April' is not an ISO date"):
        index.search("Tarif", published_by="April")
    with pytest.raises(pi.PassageIndexError, match="publication_known must be True or False"):
        index.search("Tarif", publication_known="yes")


def test_a_recording_bound_keeps_what_the_index_held_by_that_day(open_index, tmp_path):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    open_index(clock=lambda: datetime(2026, 12, 1, 23, 30, tzinfo=UTC)).ingest(
        commentaries, exclusions=NONE
    )
    index = open_index()
    index.ingest([*commentaries, *handbook], exclusions=NONE)

    def roles(**bounds) -> set[str]:
        found = index.search("Auftragstaxe Tarif", k=20, roles=BOTH, **bounds).hits
        return {h.role for h in found}

    assert roles(recorded_by="2026-12-01") == {"kommentar"}
    assert roles(recorded_by="2026-12-02") == {"kommentar", "handbuch"}
    empty = index.search("Tarif", recorded_by="2026-11-30", k=5)
    assert empty.hits == []
    assert [(n.kind, n.text) for n in empty.notices] == [
        ("no_documents", "Keine Dokumente bis 2026-11-30 in den Index aufgenommen (Revision 2).")
    ]
    with pytest.raises(pi.PassageIndexError, match="recorded_by '1.12.2026' is not an ISO date"):
        index.search("Tarif", recorded_by="1.12.2026")


def test_the_default_filters_select_what_the_search_selected_before(open_index, tmp_path):
    index = open_index()
    index.ingest(
        sources(tmp_path, "a.json", (JAN, JANUARY), (JUL, JULY)), exclusions=NONE
    )

    for query in ("Auftragstaxe 4700.00", "Der Tarif sinkt"):
        for method in retrieval.METHODS:
            for where in ({}, {"editions": [JUL]}, {"as_of": "2026-03-01"}):
                plain = index.search(query, k=10, method=method, **where)
                neutral = index.search(
                    query,
                    k=10,
                    method=method,
                    roles=None,
                    published_by=None,
                    publication_known=False,
                    recorded_by=None,
                    **where,
                )
                # bounds that every document meets (an unknown publication date included)
                wide = index.search(
                    query,
                    k=10,
                    method=method,
                    published_by="2999-12-31",
                    recorded_by="2999-12-31",
                    **where,
                )
                assert plain.hits and plain == neutral == wide
