"""Offline tests of the evaluation snapshot of the protected Z4 run (``z4_evaluation``).

Everything here is invented: two commentaries written into a temporary folder as PDFs (the
positions 9101.00 to 9106.00 exist in no list), a split written by the test that makes one
section and one page of the first commentary a test family's, and a SQLite passage index
built from them with the offline hashing embedder. Where a test needs a curated 2027 family,
the 2027 manifest, its count and the question set are invented too and pinned as the
repository's are (``curated``). No real commentary, nothing of the BAG pre-publication, no
question set from ``local/``, no model, no network. The frozen split of the repository is not
read here.
"""

from __future__ import annotations

import dataclasses
import hashlib
import json
import sys
from collections.abc import Iterator
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import passage_index as pi
import product_index
import retrieval
import z4_evaluation as ze
import z4_questions as zq
from test_corpus import make_pdf, make_sources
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


TEST_FAMILY, DEV_FAMILY = "F-erfunden-test", "F-erfunden-dev"


def write_split(path: Path, edition: str = MIXED, *, sealed: bool = True) -> Path:
    """An invented family split in the frozen split's form: one test family that holds one
    section and one page of the mixed commentary (listed under ``edition``), one dev family
    and, unless ``sealed`` is False, the sealed 2027 slot."""

    split = {
        "split": "tarifhub-shared-split",
        "version": 1,
        "families": [
            {
                "family_id": TEST_FAMILY,
                "role": "test",
                "exposure": {"status": "unexposed-per-ledger"},
                "years": [edition[:4]],
                "sections": [f"{edition}|{TEST_SECTION} Position 9105.00 Beispielanalyse Epsilon"],
                "pages": [f"{edition} p.{TEST_PAGE}"],
            },
            {
                "family_id": DEV_FAMILY,
                "role": "dev",
                "exposure": {"status": "exposed"},
                "years": [edition[:4]],
                "sections": [f"{edition}|2.1 Position 9101.00 Beispielanalyse Alpha"],
                "pages": [f"{edition} p.2"],
            },
        ],
        "reserved": [{"slot": "sealed-2027"}] if sealed else [],
    }
    path.write_text(json.dumps(split), encoding="utf-8")
    return path


def pin_split(monkeypatch, path: Path) -> Path:
    """Make the invented split at ``path`` the frozen split of one test: its path, its hash
    and its content stand where the repository's are, and the repository's is not read."""

    invented = json.loads(path.read_text(encoding="utf-8"))
    monkeypatch.setattr(zq, "SPLIT_PATH", path)
    monkeypatch.setattr(zq, "SPLIT_SHA256", sha(path.read_bytes()))
    monkeypatch.setattr(zq, "load_split", lambda given=path: invented)
    return path


CURATED = "C27-91"  # the one family the invented count gives the invented 2027 commentary


def pin_material(monkeypatch, manifest: Path) -> Path:
    """Make the invented manifest at ``manifest`` the pinned 2027 manifest of one test."""

    monkeypatch.setattr(zq, "MATERIAL_2027", manifest)
    monkeypatch.setattr(zq, "MATERIAL_2027_SHA256", sha(manifest.read_bytes()))
    return manifest


def pin_count(monkeypatch, path: Path, outcome: str = "new") -> Path:
    """An invented count of the invented 2027 commentary, pinned as the committed one is, and
    its local per-family detail beside it: one family ``CURATED`` (1 section, 1 code) with
    ``outcome``. Pin the split and the 2027 manifest first: the count names their hashes."""

    report = {
        "format": zq.COUNT_FORMAT,
        "manifest": {"file": zq.MATERIAL_2027.name, "sha256": zq.MATERIAL_2027_SHA256},
        "split_sha256": zq.SPLIT_SHA256,
        "curator_rules_sha256": zq.CURATOR_RULES_V2_SHA256,
        "families": {
            "formed": 1,
            "removed_as_exposed": int(outcome == "removed"),
            "merged_into_a_test_family": int(outcome == "merged"),
            "new": int(outcome == "new"),
        },
    }
    path.write_text(json.dumps(report), encoding="utf-8")
    detail = {
        "format": zq.FAMILIES_FORMAT,
        "count_sha256": sha(path.read_bytes()),
        "families": [{"family_id": CURATED, "sections": 1, "codes": 1, "outcome": outcome}],
    }
    local = path.with_name("families.local.json")
    local.write_text(json.dumps(detail), encoding="utf-8")
    monkeypatch.setattr(zq, "COUNT_2027", path)
    monkeypatch.setattr(zq, "COUNT_2027_SHA256", sha(path.read_bytes()))
    monkeypatch.setattr(zq, "FAMILIES_2027", local)
    return path


def freeze_set(
    folder: Path, asked: dict[str, tuple[str, str]], *, tier: str = "primary"
) -> tuple[Path, Path]:
    """Freeze an invented question set in ``folder``: per question ID its family and its
    edition. A set that asks on ``CURATED`` declares it under the second curator rules.
    Returns the question file and its freeze record."""

    data = {
        "format": zq.FORMAT,
        "set_id": "z4-erfunden",
        "tier": tier,
        "split_sha256": zq.SPLIT_SHA256,
        "author": {
            "author_id": "K1",
            "kind": "person",
            "saw_material_before": False,
            "works_on_system": False,
            "declared_at": "2026-12-09",
        },
        "questions": [
            {
                "question_id": qid,
                "family_id": family,
                "use_case": "UC1",
                "question": f"Was sagt der erfundene Kommentar zur Frage {qid}?",
                "editions": [edition],
                "required_statements": [
                    {"statement_id": "S1", "text": "Erfundene Aussage.", "sources": ["B1"]}
                ],
                "sources": [
                    {"source_id": "B1", "edition": edition, "page": 2, "quote": "Erfundener Beleg."}
                ],
                "allowed_open_points": [],
            }
            for qid, (family, edition) in asked.items()
        ],
    }
    if any(family == CURATED for family, _ in asked.values()):
        data["curated_families"] = [{"family_id": CURATED, "sections": 1, "codes": 1}]
        data["curator_rules_sha256"] = zq.CURATOR_RULES_V2_SHA256
    folder.mkdir(parents=True, exist_ok=True)
    questions, record = folder / "fragen.json", folder / "fragen.freeze.json"
    questions.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    zq.freeze(questions, record, now="2026-12-09T12:00:00Z")
    return questions, record


@pytest.fixture
def curated(tmp_path: Path, monkeypatch) -> SimpleNamespace:
    """The invented world with a curated 2027 family.

    ``listed``: a manifest of the two commentaries and of a 2027 commentary whose file is gone
    (opening it refuses). ``material``: the pinned 2027 manifest, in a folder of its own, with
    that commentary's file. ``frozen``: a frozen primary set that asks on the test family and
    on the curated family (``questions`` and ``record`` are its files)."""

    listed = write_manifest(
        tmp_path, {MIXED: MIXED_PAGES, PLAIN: PLAIN_PAGES, SEALED: SEALED_PAGES}
    )
    (tmp_path / "data" / "raw" / SEALED / "Kommentar.pdf").unlink()
    split = pin_split(monkeypatch, write_split(tmp_path / "split.json"))
    material = pin_material(
        monkeypatch, write_manifest(tmp_path / "vorpublikation", {SEALED: SEALED_PAGES})
    )
    pin_count(monkeypatch, tmp_path / "count.json")
    questions, record = freeze_set(
        tmp_path / "set", {"Q1": (TEST_FAMILY, MIXED), "Q2": (CURATED, SEALED)}
    )
    return SimpleNamespace(
        listed=listed,
        split=split,
        material=material,
        commentary=tmp_path / "vorpublikation" / "data" / "raw" / SEALED / "Kommentar.pdf",
        questions=questions,
        record=record,
        frozen=zq.load_frozen(questions, record),
        settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
    )


def _build(index: pi.PassageIndex, world: SimpleNamespace, **more) -> dict:
    return ze.build(
        index,
        pi.sources_from_manifest(world.listed),
        split=world.split,
        frozen_settings=world.settings,
        **more,
    )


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
        "curated_2027_sources": 0,
        "passages": len(snapshot.passages),
        "snapshot_sha256": snapshot.sha256,
    }
    built.close()


def test_build_for_a_curated_primary_set_adds_the_pinned_2027_commentary(
    curated: SimpleNamespace, tmp_path: Path
) -> None:
    built = _open(tmp_path / "built.db")

    report = _build(built, curated, curated=curated.frozen)

    snapshot = ze.evaluation_snapshot(built, curated=curated.frozen)
    assert {p["edition"] for p in snapshot.passages.values()} == {MIXED, PLAIN, SEALED}
    [sealed] = [p for p in snapshot.passages.values() if p["edition"] == SEALED]
    assert "Versiegelter Beispieltext." in sealed["text"]
    # a question on the curated family is ranked over the 2027 commentary
    ranked = snapshot.retriever.rank("Versiegelter Beispieltext", method="bm25", editions=[SEALED])
    assert [hit.passage_id for hit in ranked] == [sealed["passage_id"]]
    # the development revision never holds it
    development = built.passages(built.current_revision("development"))
    assert {r["edition"] for r in development} == {MIXED, PLAIN}
    assert (report["curated_2027_sources"], report["sealed_sources_left_unread"]) == (1, 0)
    built.close()


def test_a_revision_with_the_2027_commentary_is_read_for_its_curated_set_only(
    curated: SimpleNamespace, tmp_path: Path
) -> None:
    built = _open(tmp_path / "built.db")
    _build(built, curated, curated=curated.frozen)
    _, record = freeze_set(tmp_path / "plain", {"Q1": (TEST_FAMILY, MIXED)})
    plain = zq.load_frozen(record.with_name("fragen.json"), record)

    for other in (None, plain):  # no set, or a primary set that asks on no curated family
        with pytest.raises(ze.NoEvaluationRevision, match="sealed"):
            ze.evaluation_snapshot(built, curated=other)

    built.close()


def test_build_refuses_a_primary_set_that_asks_on_no_curated_family(
    curated: SimpleNamespace, tmp_path: Path
) -> None:
    questions, record = freeze_set(tmp_path / "plain", {"Q1": (TEST_FAMILY, MIXED)})
    built = _open(tmp_path / "built.db")

    with pytest.raises(ze.NotCurated):
        _build(built, curated, curated=zq.load_frozen(questions, record))

    assert built.revisions() == []  # refused before a source was read
    built.close()


@pytest.mark.parametrize("tier", ["dev", "retrospective"])
def test_a_set_that_is_not_primary_admits_no_2027_commentary(
    curated: SimpleNamespace, tmp_path: Path, tier: str
) -> None:
    # the frozen set's questions under another tier: only the test itself reads 2027 material
    other = dataclasses.replace(curated.frozen, tier=tier)
    built = _open(tmp_path / "built.db")

    with pytest.raises(ze.NotCurated):
        _build(built, curated, curated=other)

    assert built.revisions() == []
    _build(built, curated, curated=curated.frozen)
    with pytest.raises(ze.NoEvaluationRevision, match="sealed"):
        ze.evaluation_snapshot(built, curated=other)
    built.close()


def test_a_2027_file_whose_bytes_are_not_its_pinned_entry_s_is_refused_before_it_is_read(
    curated: SimpleNamespace, tmp_path: Path, monkeypatch
) -> None:
    other = make_pdf(
        [
            ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Januar 2027"],
            ["2.1 Anderer Abschnitt", "Anderer Text unter demselben Namen.", "Seite 2 von 2"],
        ]
    )
    curated.commentary.write_bytes(other)
    extracted = []
    extract = corpus._extract_pages
    monkeypatch.setattr(
        corpus,
        "_extract_pages",
        lambda executable, data: extracted.append(sha(data)) or extract(executable, data),
    )
    built = _open(tmp_path / "built.db")

    with pytest.raises(pi.PassageIndexError):
        _build(built, curated, curated=curated.frozen)

    assert extracted and sha(other) not in extracted  # the two open commentaries only
    assert built.current_revision("evaluation") is None
    built.close()


def test_a_2027_manifest_that_is_not_the_pinned_one_admits_nothing(
    curated: SimpleNamespace, tmp_path: Path
) -> None:
    # other bytes at the pinned manifest's place: it lists the same file, and is not the pin
    curated.material.write_bytes(curated.material.read_bytes() + b"\n")
    built = _open(tmp_path / "built.db")

    with pytest.raises(pi.PassageIndexError):
        _build(built, curated, curated=curated.frozen)

    assert built.revisions() == []  # refused before a source was read
    built.close()


def test_a_revision_with_the_2027_commentary_gives_no_snapshot_once_its_manifest_changed(
    curated: SimpleNamespace, tmp_path: Path
) -> None:
    built = _open(tmp_path / "built.db")
    _build(built, curated, curated=curated.frozen)
    curated.material.write_bytes(curated.material.read_bytes() + b"\n")

    with pytest.raises(ze.NoEvaluationRevision, match="pinned"):
        ze.evaluation_snapshot(built, curated=curated.frozen)

    built.close()


def test_a_revision_with_a_2027_source_the_pinned_manifest_does_not_list_gives_no_snapshot(
    curated: SimpleNamespace, tmp_path: Path
) -> None:
    other = [
        ["Erfundener Kommentar zu den Änderungen der Beispielliste", "per 1. Juli 2027"],
        ["2.1 Anderer Abschnitt", "Ein späterer Kommentar, den kein Pin nennt.", "Seite 2 von 2"],
    ]
    later = write_manifest(tmp_path / "spaeter", {MIXED: MIXED_PAGES, "2027-07-01": other})
    sources = pi.sources_from_manifest(later)
    locks = exclusions().model_copy(update={"sealed_from": SEALED})
    opened = _open(tmp_path / "later.db")
    opened.ingest(sources, exclusions=locks)
    opened.ingest_locked(sources, exclusions=locks, frozen_settings=curated.settings)

    with pytest.raises(ze.NoEvaluationRevision, match="pinned"):
        ze.evaluation_snapshot(opened, curated=curated.frozen)

    opened.close()


# What a build prints must not hold: the invented test family, its section and position, the
# editions and a word of the commentary.
PRIVATE = ("F-erfunden", "9105.00", "Epsilon", "Beispielanalyse", MIXED, PLAIN, SEALED)


def _build_command(tmp_path: Path, *, frozen: bool = True) -> list[str]:
    """The build command over the three invented commentaries (the sealed one's file removed)
    and a settings file of the stand-in e5 model. The split is the frozen one: ``pin_split``."""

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
        "--frozen-settings", str(settings),
    ]  # fmt: skip


def test_the_build_command_writes_the_index_and_prints_counts_only(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)
    pin_split(monkeypatch, write_split(tmp_path / "split.json"))

    assert ze.main(_build_command(tmp_path)) == 0

    printed = capsys.readouterr().out
    assert "evaluation revision 2" in printed and "1 sealed source left unread" in printed
    assert [word for word in PRIVATE if word in printed] == []
    written = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    assert (MIXED, TEST_SECTION) in _sections(ze.evaluation_snapshot(written).passages)
    written.close()


def _settings_of_the_command(tmp_path: Path) -> Path:
    return write_settings(
        tmp_path / "settings.json", product_index.settings(StandInE5()), frozen=True
    )


def test_the_build_command_adds_the_2027_commentary_for_a_curated_primary_set(
    curated: SimpleNamespace, tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)
    command = [
        "build",
        "--index", str(tmp_path / "evaluation.db"),
        "--manifest", str(curated.listed),
        "--frozen-settings", str(_settings_of_the_command(tmp_path)),
        "--protected", str(curated.questions),
    ]  # fmt: skip

    assert ze.main(command) == 0  # the freeze record lies beside the question file

    printed = capsys.readouterr().out
    assert "1 commentary of the 2027 material added" in printed
    assert "0 sealed sources left unread" in printed
    assert [word for word in (*PRIVATE, "C27", "Q2", "Versiegelter") if word in printed] == []
    written = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    snapshot = ze.evaluation_snapshot(written, curated=curated.frozen)
    assert SEALED in {p["edition"] for p in snapshot.passages.values()}
    written.close()


@pytest.mark.parametrize("tier", ["dev", "retrospective"])
def test_the_build_command_leaves_the_question_file_of_another_tier_unopened(
    curated: SimpleNamespace, tmp_path: Path, monkeypatch, capsys, tier: str
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)
    record = tmp_path / "other.freeze.json"
    record.write_text(json.dumps({"format": zq.RECORD_FORMAT, "tier": tier}), encoding="utf-8")
    command = [
        "build",
        "--index", str(tmp_path / "evaluation.db"),
        "--manifest", str(curated.listed),
        "--frozen-settings", str(_settings_of_the_command(tmp_path)),
        # no such file: the tier is read from the record, and the question file is not opened
        "--protected", str(tmp_path / "never-written.json"),
        "--freeze-record", str(record),
    ]  # fmt: skip

    assert ze.main(command) == 2

    printed = capsys.readouterr().out
    assert "refused" in printed and f"a {tier} set" in printed
    assert [word for word in (*PRIVATE, "C27") if word in printed] == []
    reopened = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    assert reopened.revisions() == []  # refused before a source was read
    reopened.close()


def test_the_build_command_refuses_settings_that_are_not_frozen(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)
    pin_split(monkeypatch, write_split(tmp_path / "split.json"))

    assert ze.main(_build_command(tmp_path, frozen=False)) == 2

    printed = capsys.readouterr().out
    assert "refused" in printed and "1 finding" in printed
    assert [word for word in PRIVATE if word in printed] == []
    reopened = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    assert reopened.current_revision("evaluation") is None
    reopened.close()


def test_the_build_command_builds_from_the_frozen_split_only(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    monkeypatch.setattr(ze, "e5", StandInE5)
    # a split at the frozen split's place whose bytes are not the pinned ones
    monkeypatch.setattr(zq, "SPLIT_PATH", write_split(tmp_path / "split.json"))

    assert ze.main(_build_command(tmp_path)) == 2

    printed = capsys.readouterr().out
    assert "refused" in printed and "1 finding" in printed
    assert [word for word in PRIVATE if word in printed] == []
    reopened = ze.open_index(tmp_path / "evaluation.db", StandInE5())
    assert reopened.revisions() == []  # refused before the first source was read
    reopened.close()


def test_build_refuses_a_split_without_the_sealed_slot_before_a_source_is_read(
    tmp_path: Path,
) -> None:
    listed = write_manifest(
        tmp_path, {MIXED: MIXED_PAGES, PLAIN: PLAIN_PAGES, SEALED: SEALED_PAGES}
    )
    built = _open(tmp_path / "built.db")

    with pytest.raises(pi.PassageIndexError):  # nothing would keep the 2027 source unread
        ze.build(
            built,
            pi.sources_from_manifest(listed),
            split=write_split(tmp_path / "split.json", sealed=False),
            frozen_settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
        )

    assert built.revisions() == []
    built.close()


def test_an_evaluation_revision_that_holds_a_sealed_source_gives_no_snapshot(
    tmp_path: Path, monkeypatch
) -> None:
    listed = write_manifest(
        tmp_path, {MIXED: MIXED_PAGES, PLAIN: PLAIN_PAGES, SEALED: SEALED_PAGES}
    )
    sources = pi.sources_from_manifest(listed)
    locks = exclusions().model_copy(update={"sealed_from": SEALED})
    opened = _open(tmp_path / "sealed.db")
    opened.ingest(sources, exclusions=locks)
    # the passage index itself admits a sealed source to an evaluation revision (ADR-031)
    opened.ingest_locked(
        [s for s in sources if s.edition in (MIXED, SEALED)],
        exclusions=locks,
        frozen_settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
    )
    read = []
    passages = opened.passages
    monkeypatch.setattr(opened, "passages", lambda *a, **k: read.append(a) or passages(*a, **k))

    with pytest.raises(ze.NoEvaluationRevision, match="sealed"):
        ze.evaluation_snapshot(opened)

    assert read == []  # refused from the documents' dates, before any passage text
    opened.close()


URGENT = "2023-01-01-urgent"  # a commentary source's ID is its first date, or that and a word


def _dated_index(tmp_path: Path) -> pi.PassageIndex:
    """An index of three invented commentary sources named as a commentary-source manifest
    names them: one effective on two dates, and two effective on the same date, the second
    with an ID that is no date and with the one section of a test family."""

    def pages(date: str, position: str, sentence: str) -> list[list[str]]:
        return [
            ["Erfundener Kommentar zu den Änderungen der Beispielliste", f"Quelle {position}"],
            [f"2.1 Position {position} Beispielanalyse", sentence, "Seite 2 von 2"],
        ]

    listed = make_sources(
        tmp_path,
        [
            ("2022-01-01", ["2022-01-01", "2022-02-01"],
             pages("2022", "9201.00", "Die Position 9201.00 wird gestrichen.")),
            ("2023-01-01", ["2023-01-01"],
             pages("2023", "9202.00", "Die Position 9202.00 wird auf 6,0 Taxpunkte angehoben.")),
            (URGENT, ["2023-01-01"],
             pages("2023", "9203.00", "Die Position 9203.00 wird dringlich neu aufgenommen.")),
        ],
    )  # fmt: skip
    sources = pi.sources_from_manifest(listed)
    [urgent] = [s for s in sources if s.edition == URGENT]
    locks = pi.ExclusionList(
        version=1,
        status="frozen",
        excluded=(
            pi.Exclusion(document_sha256=urgent.sha256, reason="test", sections=("2.1",)),
        ),
    )
    opened = _open(tmp_path / "dated.db")
    opened.ingest(sources, exclusions=locks)
    opened.ingest_locked(
        [urgent],
        exclusions=locks,
        frozen_settings=write_settings(tmp_path / "frozen.json", SETTINGS, frozen=True),
    )
    return opened


def test_a_source_is_filed_under_the_date_it_is_first_effective_on(tmp_path: Path) -> None:
    index = _dated_index(tmp_path)

    snapshot = ze.evaluation_snapshot(index)

    # an edition of the snapshot is a date, as a question and a judge name it
    assert {p["edition"] for p in snapshot.passages.values()} == {"2022-01-01", "2023-01-01"}
    [urgent] = [p for p in snapshot.passages.values() if "9203.00 wird" in p["text"]]
    assert (urgent["edition"], urgent["source_id"]) == ("2023-01-01", URGENT)
    ranked = snapshot.retriever.rank(
        "Position 9203.00 dringlich", method="bm25", editions=["2023-01-01"]
    )
    found = [snapshot.passages[hit.passage_id] for hit in ranked]
    assert found[0] is urgent
    assert {p["source_id"] for p in found} == {"2023-01-01", URGENT}  # both sources of the date
    assert {p["edition"] for p in found} == {"2023-01-01"}
    index.close()


@pytest.mark.parametrize("edition", ["2022-02-01", "2019-01-01", URGENT])
def test_the_snapshot_does_not_rank_an_edition_no_source_is_filed_under(
    tmp_path: Path, edition: str
) -> None:
    index = _dated_index(tmp_path)
    snapshot = ze.evaluation_snapshot(index)

    with pytest.raises(ValueError, match="edition"):  # as retrieval.Retriever.rank
        snapshot.retriever.rank("Position 9201.00", method="bm25", editions=[edition])

    index.close()
