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
        *, embedder=None, settings: pi.IndexSettings = SETTINGS
    ) -> pi.PassageIndex:
        index = pi.PassageIndex.open(
            database,
            embedder=embedder or Embedder(),
            count_passage_tokens=words,
            count_query_tokens=words,
            settings=settings,
            clock=lambda: NOW,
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
