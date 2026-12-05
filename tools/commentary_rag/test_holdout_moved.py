"""Offline regressions of the frozen holdout when a manifest correction moves a document (issue #103,
item 1): under a first manifest a synthetic commentary X is July 2026's, and the browser import
stores a comparison, an index revision and the passages of X; a recorded answer read X too. The
corrected manifest lists X under a locked edition (the synthetic test edition, or the sealed 2027
slot) and July's own commentary Y again under July. Every later read must apply the lock in force
to the documents the artifact was built from, by their identity (SHA-256), whatever date the
artifact stored with them: X is locked, Y and an unrelated earlier document stay usable.

X carries the sentinel, so a read that lets it out is seen; its folder is watched as protected,
so an open of X under the corrected manifest is seen too (test_holdout's detectors, each with its
positive control). Nothing here is real data: the repository, the split and both manifests are
synthetic (test_holdout.installation).

    UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run \\
        --project services/ingestion --frozen --extra ai --extra dev --extra trace \\
        python -m pytest tools/commentary_rag/test_holdout_moved.py -q
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import product_index
from test_change_brief import _document, record_intake
from test_corpus import make_pdf
from test_holdout import (
    EARLY,
    EARLY_TEXT,
    HELD,
    JAN,
    JUL,
    READERS,
    RECORDED_MARK,
    REFUSED,
    SEALED,
    SENTINEL,
    UNRELATED,
    WATCHED,
    RecordingE5,
    arm,
    bait,
    disarm,
    expected,
    import_july,
    opened,
    outcome,
    read_by,
    readers,
    record_run,
    recorded_answer,
    returned_rows,
    serve,
    served,
    stored,
    watch_answers,
    withheld,
)
import test_holdout
import test_passage_index

# the shared fixtures (pytest finds them by these names)
fresh, mixed = test_holdout.fresh, test_holdout.mixed
index_database = test_passage_index.database  # SQLite, and PostgreSQL when configured


MOVED_MARK = f"{SENTINEL}MOVED"  # in every line of X, the document the correction moves
LOCKED_AT = [
    pytest.param(HELD, id="to-the-test-edition"),
    pytest.param(SEALED, id="to-the-sealed-slot"),
]


def manifests(setup: SimpleNamespace, where: str) -> tuple[dict, dict, dict]:
    """The first manifest (X as July's commentary), the corrected one (X under `where`, July's
    own commentary Y under July again) and X's manifest entry. X's file lies in a folder of its
    own (UNRELATED's), which the corrected run watches as protected."""
    corrected = json.loads(setup.manifest.read_text(encoding="utf-8"))
    x = _document(
        setup.root,
        UNRELATED,
        "commentary_pdf",
        "Kommentar.pdf",
        make_pdf(bait(MOVED_MARK, "1. Juli 2026")),
    )
    first = json.loads(json.dumps(corrected))
    july = next(e for e in first["editions"] if e["effective_date"] == JUL)
    july["documents"] = [
        x if d["kind"] == "commentary_pdf" else d for d in july["documents"]
    ]
    locked = next(e for e in corrected["editions"] if e["effective_date"] == where)
    locked["documents"] = [
        x if d["kind"] == "commentary_pdf" else d for d in locked["documents"]
    ]
    return first, corrected, x


def correct(setup: SimpleNamespace, corrected: dict) -> None:
    """Serve the corrected manifest and watch X's folder as protected from now on."""
    serve(setup, corrected)
    arm(setup.root, {**WATCHED, UNRELATED: "protected"})


def y_of(setup: SimpleNamespace) -> str:
    """The SHA-256 of July's own commentary Y, as the corrected manifest lists it."""
    return setup.documents[(JUL, "commentary_pdf")]["sha256"]


@pytest.mark.parametrize("where", LOCKED_AT)
def test_a_comparison_stored_from_a_document_now_listed_under_a_locked_edition_is_refused(
    fresh, where
):
    first, corrected, x = manifests(fresh, where)
    disarm()  # the state before the correction: the import reads X as July's commentary
    serve(fresh, first)
    key = import_july(fresh)
    correct(fresh, corrected)
    answers = readers(fresh, key)
    assert opened("protected") == []
    assert served(answers, key) == REFUSED
    assert SENTINEL not in json.dumps(fresh.model.requests, ensure_ascii=False)


@pytest.mark.parametrize("where", LOCKED_AT)
def test_an_index_revision_holding_a_document_now_listed_under_a_locked_edition_withholds_it(
    fresh,
    monkeypatch,
    index_database,
    where,
):
    first, corrected, x = manifests(fresh, where)
    disarm()
    serve(fresh, first)
    index = product_index.open_index(index_database, RecordingE5())
    try:
        built = product_index.ingest(index, fresh.manifest, [EARLY, JAN, JUL])
        revision = built["report"]["revision"]
        held = {d["document_sha256"] for d in built["coverage"]["documents"]}
        assert x["sha256"] in held, "the revision does not hold X: nothing to withhold"
        correct(fresh, corrected)
        returned = returned_rows(monkeypatch)
        split_lock = (
            analyst_api.DOCUMENTS.lock()
        )  # the lock in force, bound to the correction
        records = product_index.records(index, revision, lock=split_lock)
        ranked = product_index.IndexRetriever(index, revision, lock=split_lock).rank(
            "Position 4700.00 Auftragstaxe", method="hybrid", editions=[JUL]
        )
        assert [r for r in returned if EARLY_TEXT in r], (
            "the probe saw no permitted text"
        )
        assert [r[:300] for r in returned if MOVED_MARK in r] == [], (
            "X's text left the database"
        )
        assert [p for p in records.values() if MOVED_MARK in p["text"]] == []
        assert [h.passage_id for h in ranked if h.passage_id in records] == [
            h.passage_id for h in ranked
        ]
        assert opened("protected") == []
    finally:
        index.close()


@pytest.mark.parametrize("where", LOCKED_AT)
def test_a_recorded_answer_whose_run_read_a_document_now_listed_under_a_locked_edition_is_withheld(
    mixed, capsys, where
):
    _, corrected, x = manifests(mixed, where)
    record_run(
        mixed, read_by(mixed, x["sha256"]), RECORDED_MARK
    )  # the run read X as July's
    correct(mixed, corrected)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    assert withheld(answer, shown) == expected("locked")
    assert opened("protected") == [] and opened("control"), (
        "July's own commentary not read"
    )


def test_after_the_correction_the_replacement_and_an_unrelated_earlier_document_stay_usable(
    mixed, capsys
):
    _, corrected, x = manifests(mixed, SEALED)
    correct(mixed, corrected)
    # a comparison stored under an earlier manifest from a July commentary that no manifest in
    # force lists any more (Z, unrelated to X): its record can be checked, and the lock permits it
    z = "e" * 64
    record_intake(z, JUL, None)  # Z's intake record: effective on 1 July 2026
    key = "c" * 64
    sources = [
        {
            "kind": "full_list_xlsx",
            "edition": JAN,
            "sha256": "a" * 64,
            "dates": {"effective": JAN},
        },
        {
            "kind": "commentary_pdf",
            "edition": JUL,
            "sha256": z,
            "dates": {"effective": JUL},
        },
    ]
    stored(mixed, key, JAN, JUL, sources)
    listed = mixed.api.get("/api/v1/comparisons")
    shown = {
        "listed": key in [c["comparison_key"] for c in listed.json()],
        "comparison": outcome(mixed.api.get(f"/api/v1/comparisons/{key}")),
        "position": outcome(
            mixed.api.get(f"/api/v1/comparisons/{key}/positions/4700.00")
        ),
    }
    assert shown == {"listed": True, "comparison": (200, None), "position": (200, None)}
    # a recorded answer whose run read Y, July's commentary in the corrected manifest
    claim = "Die Auftragstaxe sinkt von 21.6 TP auf 16.6 TP."
    record_run(mixed, read_by(mixed, y_of(mixed)), claim)
    watch_answers(mixed)
    answer, printed = recorded_answer(mixed, capsys)
    assert (answer["provenance"], answer["text_verified"]) == ("permitted", True)
    assert claim in printed
    assert opened("protected") == [] and opened("control"), (
        "Y was not read for the brief"
    )
    assert x["sha256"] not in printed


def test_a_record_naming_no_documents_stays_refused_after_the_correction(mixed, capsys):
    _, corrected, _ = manifests(mixed, HELD)
    correct(mixed, corrected)
    key = "b" * 64
    stored(mixed, key, JAN, JUL, None)  # stored before summaries named their sources
    assert served(readers(mixed, key), key) == REFUSED
    record_run(mixed, {"documents": []}, RECORDED_MARK)
    watch_answers(mixed)
    answer, shown = recorded_answer(mixed, capsys)
    assert withheld(answer, shown) == expected("unverifiable")


assert READERS == ("comparison", "position", "agent")  # what REFUSED covers
