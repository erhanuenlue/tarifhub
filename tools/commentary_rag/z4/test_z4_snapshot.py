"""Offline tests of the Z4 runner's snapshot rule (issue #88): a set that is not primary never
runs over a snapshot that holds a test family's passage.

``split/README.md``, "Use of each role": a test family is never a development snapshot of the
passage index, and showing its text to a model before the test is an exposure. The runner ranks
a question over its editions only, and an edition can hold test and development families side
by side, so a ``dev`` or ``retrospective`` set needs a snapshot without the test families'
sections and pages: the development snapshot of ADR-031.

Everything here is synthetic: the dry run's world (``z4_dryrun``: invented passages, a scripted
generator and extractor), in which an edition also holds a test family where a test says so.
The tests on the frozen split take from it only labels (a family ID, an edition, a section
number) and put them on those invented passages. No commentary, no question set from
``local/``, no model, no network.
"""

from __future__ import annotations

import json
import sys
from collections.abc import Collection, Mapping
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import retrieval
import z4_books as zb
import z4_dryrun as dry
import z4_questions as zq
import z4_runner as zr

JUL = dry.EDITIONS[1]
# By the world's construction (p01, p02, ... best first) p03 is in every variant's fixed context
# (A's top 10, B's and C's top 5) and p07 comes back from the agent's one search (p06 to p10).
TEST_PASSAGES = ("jul/p03", "jul/p07")
NO_COMMENTARY_SECTION = "99.9"  # no commentary numbers a section so


def _families(
    *, sections: Collection[str] = (), pages: Collection[int] = ()
) -> dict[str, dict]:
    """The dry run's dev families and one test family that holds these section headings and
    pages of the July edition, keyed as ``split.json`` keys them."""

    return {
        **dry.TOY_FAMILIES,
        "F-toy-test": {
            "role": "test",
            "exposure": "unexposed-per-ledger",
            "years": ("2024",),
            "sections": [f"{JUL}|{heading}" for heading in sections],
            "pages": [f"{JUL} p.{page}" for page in pages],
        },
    }


def _snapshot(
    changes: Mapping[str, Mapping] | None = None, *, edition: str | None = None
) -> zr.Snapshot:
    """The dry run's world, ranked p01, p02, ... as it is; ``changes`` sets fields of single
    passage records. With ``edition``: only its July passages, as that edition's, in a section
    and on pages (901 to 912) no commentary has."""

    records, vectors = {}, {}
    for pid, passage in dry.toy_snapshot().passages.items():
        record = dict(passage)
        if edition is not None:
            if passage["edition"] != JUL:
                continue
            record.update(
                edition=edition,
                section=NO_COMMENTARY_SECTION,
                page=900 + passage["page"],
            )
        record.update((changes or {}).get(pid, {}))
        records[pid] = record
        vectors[passage["text"]] = [1.0, float(passage["page"] - 1)]
    built = [
        corpus.Passage(
            passage_id=pid,
            edition=p["edition"],
            document_sha256="0" * 64,
            source_url=None,
            page=p["page"],
            page_label=p["page_label"],
            section=p["section"],
            section_title=p["section_title"],
            text=p["text"],
            text_sha256=p["text_sha256"],
            tokens=14,
            split="whole",
        )
        for pid, p in records.items()
    ]
    return zr.Snapshot(
        passages=records, retriever=retrieval.Retriever(built, dry.ToyEmbedder(vectors))
    )


def _question_set(tier: str, **question) -> dict:
    """The dry run's two questions as a set of ``tier``; ``question`` replaces the family or
    the editions of both (their one source then lies in the first of those editions)."""

    data = {**dry.toy_question_set(), "tier": tier}
    for item in data["questions"]:
        item.update(question)
        if "editions" in question:
            item["sources"][0]["edition"] = question["editions"][0]
    return data


def _run(  # noqa: PLR0913 - one run's stand-ins, snapshot, family table and question set
    tmp_path: Path,
    generator,
    extractor,
    snapshot: zr.Snapshot,
    families: Mapping[str, Mapping] | None,
    data: dict,
) -> tuple[Exception | None, list[dict]]:
    """Freeze ``data`` and run its question Q1 under A, B and C. Returns the refusal that
    ended the run (None if it ran) and the cell records. ``families`` None: the frozen split."""

    tmp_path.mkdir(parents=True, exist_ok=True)
    questions = tmp_path / "questions.json"
    questions.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    record = tmp_path / "questions.freeze.json"
    zq.freeze(questions, record, now="2026-12-07T12:00:00Z", families=families)
    try:
        result = zr.run_matrix(
            questions,
            record,
            families=families,
            generator=generator,
            snapshot=snapshot,
            extractor=extractor,
            books=zb.Books(folder=tmp_path / "books"),
            out=tmp_path / "out",
            question_ids=("Q1",),
            run_id="run-test",
            code_commit="0" * 40,
            clock=dry.Clock(),
        )
    except ValueError as refused:
        return refused, []
    return None, result["records"]


def _shown(passage_ids: Collection[str], generator, extractor) -> list[str]:
    """Where these passages reached a model: the generator's requests, turn by turn, and the
    extractor."""

    return [
        f"generator request {n}, {message['role']} turn: {pid}"
        for n, request in enumerate(generator.requests, start=1)
        for message in request.messages
        for pid in dry.passage_ids(str(message.get("content", "")))
        if pid in passage_ids
    ] + [f"extractor: {pid}" for pid in extractor.calls if pid in passage_ids]


@pytest.mark.parametrize("tier", ["dev", "retrospective"])
def test_a_set_that_is_not_primary_shows_no_model_a_test_family_passage(
    tmp_path: Path, tier: str
) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    evaluation = _snapshot({pid: {"section": "2.5"} for pid in TEST_PASSAGES})
    families = _families(sections=["2.5 Synthetische Testfamilie"])

    refusal, _ = _run(
        tmp_path, generator, extractor, evaluation, families, _question_set(tier)
    )

    assert _shown(TEST_PASSAGES, generator, extractor) == []
    assert isinstance(refusal, zr.NotDevelopmentSnapshot)
    # Refused before anything is sent, booked or written.
    assert generator.sent == 0 and extractor.calls == []
    assert not (tmp_path / "books").exists() and not (tmp_path / "out").exists()


@pytest.mark.parametrize("tier", ["dev", "retrospective"])
def test_a_set_that_is_not_primary_never_runs_over_a_snapshot_with_a_2027_passage(
    tmp_path: Path, tier: str
) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    # The 2027 pre-publication is test material and belongs to no family of the split: its
    # edition alone locks it (ADR-036). No family of this table holds the two passages.
    sealed = _snapshot({pid: {"edition": "2027-01-01"} for pid in TEST_PASSAGES})

    refusal, _ = _run(
        tmp_path, generator, extractor, sealed, dict(dry.TOY_FAMILIES), _question_set(tier)
    )

    assert isinstance(refusal, zr.NotDevelopmentSnapshot)
    assert generator.sent == 0 and extractor.calls == []
    assert not (tmp_path / "books").exists() and not (tmp_path / "out").exists()


def test_a_page_of_a_test_family_locks_a_passage_assigned_to_another_section(
    tmp_path: Path,
) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    # Every record says section 2.1, a dev section; p03 and p07 lie on the test family's pages.
    families = _families(pages=[3, 7])

    refusal, _ = _run(
        tmp_path, generator, extractor, _snapshot(), families, _question_set("dev")
    )

    assert _shown(TEST_PASSAGES, generator, extractor) == []
    assert isinstance(refusal, zr.NotDevelopmentSnapshot)


def test_a_test_family_keyed_by_a_source_id_locks_the_passages_filed_under_its_date(
    tmp_path: Path,
) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    # The evaluation snapshot files a commentary under its date and keeps the source's ID
    # (``source_id``); the split keys a family's sections by that ID, which can be the date
    # and a word.
    source = f"{JUL}-urgent"
    evaluation = _snapshot(
        {pid: {"section": "2.5", "source_id": source} for pid in TEST_PASSAGES}
    )
    families = {
        **dry.TOY_FAMILIES,
        "F-toy-test": {
            "role": "test",
            "exposure": "unexposed-per-ledger",
            "years": ("2024",),
            "sections": [f"{source}|2.5 Synthetische Testfamilie"],
            "pages": [],
        },
    }

    refusal, _ = _run(
        tmp_path, generator, extractor, evaluation, families, _question_set("dev")
    )

    assert _shown(TEST_PASSAGES, generator, extractor) == []
    assert isinstance(refusal, zr.NotDevelopmentSnapshot)


def test_a_section_of_a_test_family_covers_its_subsections(tmp_path: Path) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    # The test family holds chapter 2 as a whole; every record of the world says section 2.1.
    families = _families(sections=["2 Synthetisches Kapitel"])

    refusal, _ = _run(
        tmp_path, generator, extractor, _snapshot(), families, _question_set("dev")
    )

    assert generator.sent == 0 and extractor.calls == []
    assert isinstance(refusal, zr.NotDevelopmentSnapshot)


def test_a_dev_run_goes_on_over_the_development_snapshot_of_an_edition_with_a_test_family(
    tmp_path: Path,
) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    # The July edition holds a test family (section 2.5, page 13); the snapshot holds neither.
    # Its section 2.51 is a section of its own, not one below 2.5.
    families = _families(sections=["2.5 Synthetische Testfamilie"], pages=[13])
    development = _snapshot({"jul/p12": {"section": "2.51"}})

    refusal, records = _run(
        tmp_path,
        generator,
        dry.ScriptedExtractor(),
        development,
        families,
        _question_set("dev"),
    )

    assert refusal is None
    assert [(r["variant"], r["outcome"]) for r in records] == [
        ("A", "answer"),
        ("B", "answer"),
        ("C", "answer"),
    ]


def _split_labels() -> tuple[str, str, str, str]:
    """Labels of the frozen split: a test family, an edition and a section number it holds
    there, and a dev family. No text, and nothing of a family beyond these labels."""

    families = zq.load_split()["families"]
    test = next(f for f in families if f["role"] == "test")
    edition, _, heading = test["sections"][0].partition("|")
    dev = next(f for f in families if f["role"] == "dev")
    return test["family_id"], edition, heading.split()[0].rstrip("."), dev["family_id"]


def test_the_frozen_split_decides_the_test_parts_of_a_run_without_a_synthetic_table(
    tmp_path: Path,
) -> None:
    _, edition, section, dev_family = _split_labels()
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    data = _question_set("dev", family_id=dev_family, editions=[edition])
    # One invented passage is labelled as lying in a test family's section of that edition.
    evaluation = _snapshot({"jul/p03": {"section": section}}, edition=edition)

    refusal, _ = _run(tmp_path / "with", generator, extractor, evaluation, None, data)

    assert _shown(("jul/p03",), generator, extractor) == []
    assert isinstance(refusal, zr.NotDevelopmentSnapshot)
    assert generator.sent == 0 and extractor.calls == []
    # The same edition without that passage's label is a development snapshot: the set runs.
    refusal, records = _run(
        tmp_path / "without",
        generator,
        extractor,
        _snapshot(edition=edition),
        None,
        data,
    )
    assert refusal is None and [r["outcome"] for r in records] == ["answer"] * 3


def test_a_primary_run_reads_its_test_family_over_the_evaluation_snapshot(
    tmp_path: Path,
) -> None:
    test_family, edition, section, _ = _split_labels()
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = dry.ScriptedExtractor()
    data = _question_set("primary", family_id=test_family, editions=[edition])
    data["author"] = {
        **data["author"],
        "kind": "person",
        "saw_material_before": False,
        "works_on_system": False,
    }
    evaluation = _snapshot({"jul/p03": {"section": section}}, edition=edition)

    refusal, records = _run(tmp_path, generator, extractor, evaluation, None, data)

    # The test itself is the one run that may read a test family.
    assert refusal is None and [r["outcome"] for r in records] == ["answer"] * 3
    assert _shown(("jul/p03",), generator, extractor)
