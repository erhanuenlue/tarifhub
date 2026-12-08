"""Offline tests of the evaluation snapshot of the protected Z4 run (``z4_evaluation``).

Everything here is invented: two commentaries written into a temporary folder as PDFs (the
positions 9101.00 to 9106.00 exist in no list), a split written by the test that makes one
section and one page of the first commentary a test family's, and a SQLite passage index
built from them with the offline hashing embedder. No real commentary, no question set from
``local/``, no model, no network. The frozen split of the repository is not read here.
"""

from __future__ import annotations

import hashlib
import json
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import passage_index as pi
import product_index
import retrieval
import z4_evaluation as ze
from test_corpus import make_pdf
from test_passage_index import BAG, NOW, SETTINGS, Embedder, words, write_settings
from test_run_question import StandInE5

MIXED, PLAIN = "2024-07-01", "2025-01-01"
MIXED_PAGES = [
    ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Juli 2024"],
    [
        "2.1 Position 9101.00 Beispielanalyse Alpha",
        "Die Position 9101.00 wird von 12,5 auf 14,0 Taxpunkte angehoben.",
        "Seite 2 von 3",
    ],
    [
        "2.5 Position 9105.00 Beispielanalyse Epsilon",
        "Die Position 9105.00 wird neu aufgenommen und mit 9,0 Taxpunkten bewertet.",
        "Seite 3 von 3",
    ],
]
PLAIN_PAGES = [
    ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Januar 2025"],
    [
        "2.1 Position 9106.00 Beispielanalyse Zeta",
        "Die Position 9106.00 wird von 9,0 auf 8,0 Taxpunkte gesenkt.",
        "Seite 2 von 2",
    ],
]
TEST_SECTION, TEST_PAGE = "2.5", 3  # what the invented split gives its one test family
SEALED = "2027-01-01"
SEALED_PAGES = [
    ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Januar 2027"],
    ["2.1 Position 9107.00 Beispielanalyse Eta", "Versiegelter Beispieltext.", "Seite 2 von 2"],
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_manifest(root: Path, docs: dict[str, list[list[str]]]) -> Path:
    """An AL manifest that lists one invented commentary per edition, written beside it."""

    editions = []
    for edition, pages in sorted(docs.items()):
        data = make_pdf(pages)
        relative = f"data/raw/{edition}/Kommentar.pdf"
        (root / relative).parent.mkdir(parents=True, exist_ok=True)
        (root / relative).write_bytes(data)
        editions.append(
            {
                "effective_date": edition,
                "documents": [
                    {
                        "kind": "full_list_xlsx",
                        "path": f"data/raw/{edition}/Liste.xlsx",
                        "sha256": sha(f"liste/{edition}".encode()),
                    },
                    {
                        "kind": "commentary_pdf",
                        "path": relative,
                        "sha256": sha(data),
                        # the manifest schema takes a BAG address only; this one is invented
                        "source_url": f"{BAG}erfunden-{edition}/Kommentar.pdf",
                    },
                ],
            }
        )
    manifest = root / "data" / "manifests" / "erfunden.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(
        json.dumps({"manifest_version": 1, "tariff_system": "EAL", "editions": editions}),
        encoding="utf-8",
    )
    return manifest


def write_split(path: Path, edition: str = MIXED) -> Path:
    """An invented family split in the frozen split's form: one test family that holds one
    section and one page of the mixed commentary (listed under ``edition``), one dev family,
    the sealed 2027 slot."""

    split = {
        "split": "tarifhub-shared-split",
        "version": 1,
        "families": [
            {
                "family_id": "F-erfunden-test",
                "role": "test",
                "sections": [f"{edition}|{TEST_SECTION} Position 9105.00 Beispielanalyse Epsilon"],
                "pages": [f"{edition} p.{TEST_PAGE}"],
            },
            {
                "family_id": "F-erfunden-dev",
                "role": "dev",
                "sections": [f"{edition}|2.1 Position 9101.00 Beispielanalyse Alpha"],
                "pages": [f"{edition} p.2"],
            },
        ],
        "reserved": [{"slot": "sealed-2027"}],
    }
    path.write_text(json.dumps(split), encoding="utf-8")
    return path


def exclusions() -> pi.ExclusionList:
    """The lock list of the invented split: one section and one page of the mixed commentary."""

    return pi.ExclusionList(
        version=1,
        status="frozen",
        excluded=(
            pi.Exclusion(
                document_sha256=sha(make_pdf(MIXED_PAGES)),
                reason="test",
                sections=(TEST_SECTION,),
                pages=(TEST_PAGE,),
            ),
        ),
    )


def _open(path: Path, settings: pi.IndexSettings = SETTINGS) -> pi.PassageIndex:
    return pi.PassageIndex.open(
        f"sqlite:///{path}",
        embedder=Embedder(),
        count_passage_tokens=words,
        count_query_tokens=words,
        settings=settings,
        clock=lambda: NOW,
        schema=ze.SCHEMA,
    )


@pytest.fixture
def manifest(tmp_path: Path) -> Path:
    return write_manifest(tmp_path, {MIXED: MIXED_PAGES, PLAIN: PLAIN_PAGES})


@pytest.fixture
def index(tmp_path: Path, manifest: Path) -> Iterator[pi.PassageIndex]:
    """An index with a development revision (the test family's section left out) and the
    evaluation revision that adds it, built through the passage index's own two ingests."""

    opened = _open(tmp_path / "index.db")
    sources = pi.sources_from_manifest(manifest)
    locks = exclusions()
    opened.ingest(sources, exclusions=locks)
    opened.ingest_locked(
        [s for s in sources if s.edition == MIXED],
        exclusions=locks,
        frozen_settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
    )
    yield opened
    opened.close()


def test_an_index_without_an_evaluation_revision_gives_no_snapshot(
    tmp_path: Path, manifest: Path
) -> None:
    development_only = _open(tmp_path / "development.db")
    development_only.ingest(pi.sources_from_manifest(manifest), exclusions=exclusions())

    with pytest.raises(ze.NoEvaluationRevision):
        ze.evaluation_snapshot(development_only)

    development_only.close()


def test_an_index_opened_under_other_settings_than_its_revision_gives_no_snapshot(
    index: pi.PassageIndex, tmp_path: Path
) -> None:
    index.close()
    # another embedding model: its query vectors would not belong to the stored passage vectors
    other = SETTINGS.model_copy(update={"embedding_model": "another model (test)"})
    reopened = _open(tmp_path / "index.db", other)

    with pytest.raises(ze.NoEvaluationRevision, match="settings"):
        ze.evaluation_snapshot(reopened)

    reopened.close()


def _sections(passages) -> set[tuple[str, str | None]]:
    return {(p["edition"], p["section"]) for p in passages.values()}


def test_the_evaluation_snapshot_holds_the_test_family_s_section_beside_the_others(
    index: pi.PassageIndex,
) -> None:
    snapshot = ze.evaluation_snapshot(index)

    assert {(MIXED, "2.1"), (MIXED, TEST_SECTION), (PLAIN, "2.1")} <= _sections(snapshot.passages)
    [held] = [p for p in snapshot.passages.values() if p["section"] == TEST_SECTION]
    assert held["page"] == TEST_PAGE
    assert "9105.00 wird neu aufgenommen" in held["text"]
    assert held["text_sha256"] == sha(held["text"].encode("utf-8"))
    assert snapshot.passages[held["passage_id"]] is held


def test_the_snapshot_ranks_a_question_over_every_passage_of_its_editions(
    index: pi.PassageIndex, manifest: Path
) -> None:
    snapshot = ze.evaluation_snapshot(index)
    query = "Wird die Position 9105.00 neu aufgenommen?"

    by_words = snapshot.retriever.rank(query, method="bm25", editions=[MIXED])
    hybrid = snapshot.retriever.rank(query, method="hybrid", editions=[MIXED])

    ranked = [snapshot.passages[hit.passage_id] for hit in by_words]
    assert ranked[0]["section"] == TEST_SECTION  # the one passage that writes these words
    assert {p["edition"] for p in ranked} == {MIXED}
    assert len(ranked) == sum(p["edition"] == MIXED for p in snapshot.passages.values())
    # the product's in-memory retriever over the whole commentary ranks the same way
    whole = corpus.build_corpus(
        manifest,
        count_passage_tokens=words,
        token_budget=SETTINGS.token_budget,
        model_limit=SETTINGS.model_limit,
    )
    in_memory = retrieval.Retriever(whole.passages, embedder=Embedder())
    assert [hit.passage_id for hit in hybrid] == [
        hit.passage_id for hit in in_memory.rank(query, method="hybrid", editions=[MIXED])
    ]


def test_build_adds_the_test_family_s_commentary_and_never_opens_sealed_material(
    tmp_path: Path,
) -> None:
    listed = write_manifest(
        tmp_path, {MIXED: MIXED_PAGES, PLAIN: PLAIN_PAGES, SEALED: SEALED_PAGES}
    )
    # the sealed commentary is listed with its hash, and its file is gone: opening it refuses
    (tmp_path / "data" / "raw" / SEALED / "Kommentar.pdf").unlink()
    built = _open(tmp_path / "built.db")

    report = ze.build(
        built,
        pi.sources_from_manifest(listed),
        split=write_split(tmp_path / "split.json"),
        frozen_settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
    )

    snapshot = ze.evaluation_snapshot(built)
    assert {p["edition"] for p in snapshot.passages.values()} == {MIXED, PLAIN}
    assert (MIXED, TEST_SECTION) in _sections(snapshot.passages)
    development = built.passages(built.current_revision("development"))
    assert (MIXED, TEST_SECTION) not in {(r["edition"], r["section"]) for r in development}
    assert (MIXED, "2.1") in {(r["edition"], r["section"]) for r in development}
    assert report == {
        "development_revision": 1,
        "evaluation_revision": 2,
        "sources": 3,
        "test_sources": 1,
        "sealed_sources_left_unread": 1,
        "passages": len(snapshot.passages),
        "snapshot_sha256": snapshot.sha256,
    }
    built.close()


# What a build prints must not hold: the invented test family, its section and position, the
# editions and a word of the commentary.
PRIVATE = ("F-erfunden", "9105.00", "Epsilon", "Beispielanalyse", MIXED, PLAIN, SEALED)


def _build_command(tmp_path: Path, *, frozen: bool = True) -> list[str]:
    """The build command over the three invented commentaries (the sealed one's file removed),
    the invented split and a settings file of the stand-in e5 model."""

    listed = write_manifest(
        tmp_path, {MIXED: MIXED_PAGES, PLAIN: PLAIN_PAGES, SEALED: SEALED_PAGES}
    )
    (tmp_path / "data" / "raw" / SEALED / "Kommentar.pdf").unlink()
    settings = write_settings(
        tmp_path / "settings.json", product_index.settings(StandInE5()), frozen=frozen
    )
    return [
        "build",
        "--index", str(tmp_path / "evaluation.db"),
        "--manifest", str(listed),
        "--split", str(write_split(tmp_path / "split.json")),
        "--frozen-settings", str(settings),
    ]  # fmt: skip


def test_the_build_command_writes_the_index_and_prints_counts_only(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)

    assert ze.main(_build_command(tmp_path)) == 0

    printed = capsys.readouterr().out
    assert "evaluation revision 2" in printed and "1 sealed source left unread" in printed
    assert [word for word in PRIVATE if word in printed] == []
    written = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    assert (MIXED, TEST_SECTION) in _sections(ze.evaluation_snapshot(written).passages)
    written.close()


def test_the_build_command_refuses_settings_that_are_not_frozen(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)

    assert ze.main(_build_command(tmp_path, frozen=False)) == 2

    printed = capsys.readouterr().out
    assert "refused" in printed and "1 finding" in printed
    assert [word for word in PRIVATE if word in printed] == []
    reopened = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    assert reopened.current_revision("evaluation") is None
    reopened.close()
