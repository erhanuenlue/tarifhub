"""Offline tests for the Z1 measurement script (run_index_eval.py): the frozen temporal file,
the temporal error count, the extra recall cut-off and one full measurement on a tiny synthetic
corpus with the offline embedder, on SQLite (the recorded run uses PostgreSQL and e5)."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import evaluation
import passage_index as pi
import retrieval
import run_index_eval as rie
from test_passage_index import (
    JAN,
    JANUARY,
    JUL,
    JULY,
    NONE,
    NOW,
    SETTINGS,
    Embedder,
    ReverseReranker,
    words,
    write_manifest,
)

HERE = Path(__file__).resolve().parent


def test_the_temporal_file_pins_cases_json_and_follows_its_rules():
    data = json.loads((HERE / "temporal_cases.json").read_text(encoding="utf-8"))
    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))

    assert (
        data["cases_sha256"]
        == hashlib.sha256((HERE / "cases.json").read_bytes()).hexdigest()
    )
    assert data["cases"] == rie.derive_temporal(cases)
    assert {c: v["as_of"] for c, v in data["cases"].items()} == {
        "D1": JUL,
        "D2": JUL,
        "D3": None,
        "D4": JAN,
        "D5": None,
        "D6": None,
        "U1": JUL,
        "U2": JUL,
    }
    assert [c for c, v in data["cases"].items() if v["statement"] == "value"] == ["U1"]
    assert rie.load_temporal(HERE / "temporal_cases.json", HERE / "cases.json") == data


def test_a_temporal_file_that_drifts_from_its_rules_is_refused(tmp_path):
    data = json.loads((HERE / "temporal_cases.json").read_text(encoding="utf-8"))
    data["cases"]["D3"]["as_of"] = JUL
    drifted = tmp_path / "temporal.json"
    drifted.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(SystemExit, match="does not follow its own rules"):
        rie.load_temporal(drifted, HERE / "cases.json")


def hit(valid_from: str, valid_to: str | None, role: str = "kommentar") -> pi.Hit:
    return pi.Hit(
        rank=1,
        passage_key="k",
        locator="l",
        revision=1,
        document_sha256="0" * 64,
        document_revision=1,
        source_url="https://www.bag.admin.ch/x.pdf",
        role=role,
        edition=valid_from,
        publication_date=None,
        recorded_at=NOW.isoformat(),
        valid_from=valid_from,
        valid_to=valid_to,
        page=1,
        page_label=None,
        section="2.1",
        section_title=None,
        codes=(),
        text="t",
        context=None,
        scores=pi.Scores(bm25=0.0, dense=0.0, rrf=0.0),
    )


def test_temporal_errors_count_validity_and_role_separately():
    hits = [hit(JAN, JUL), hit(JUL, None), hit(JUL, None, role="änderung")]

    assert rie.temporal_errors(hits, JUL, "explanation") == {
        "hits": 3,
        "validity_errors": 1,
        "role_errors": 0,
        "errors": 1,
    }
    assert rie.temporal_errors(hits, JUL, "value") == {
        "hits": 3,
        "validity_errors": 1,
        "role_errors": 2,
        "errors": 2,
    }
    assert (
        rie.temporal_errors(hits, "2026-03-01", "explanation")["validity_errors"] == 2
    )


def test_case_scores_add_recall_at_10_to_the_baseline_metrics():
    top = [f"p{n}" for n in range(1, 11)]
    scores = rie.case_scores(
        top=top,
        covers=[{"p2"}, {"p9"}],
        item_editions=[JUL, JUL],
        target_editions=[JUL],
        corpus_editions=[JAN, JUL],
        edition_of=dict.fromkeys(top, JUL),
    )

    assert scores == {
        "recall5": 0.5,
        "recall10": 1.0,
        "mrr5": 0.5,
        "wrong_edition5": 0,
        "both_edition_coverage5": None,
    }


def test_one_measurement_ranks_every_mode_and_checks_parity(tmp_path):
    manifest = write_manifest(
        tmp_path,
        "a.json",
        [(JAN, JANUARY, "Kommentar.pdf", True), (JUL, JULY, "Kommentar.pdf", True)],
    )
    cases_data = {
        "cases": [
            {
                "id": "C1",
                "question": "Was ändert sich per 1. Juli 2026 bei der Position 1368.00?",
                "target_editions": [JUL],
                "evidence": [
                    {
                        "edition": JUL,
                        "page": 3,
                        "quote": "Der Tarif der Position 1368.00 steigt",
                    }
                ],
            },
            {
                "id": "C2",
                "question": "Wie hoch ist der Tarif der Position 1619.00 per 1. Januar 2026?",
                "target_editions": [JAN],
                "evidence": [],
            },
        ]
    }
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps(cases_data), encoding="utf-8")
    built = corpus.build_corpus(
        manifest,
        count_passage_tokens=words,
        token_budget=SETTINGS.token_budget,
        model_limit=SETTINGS.model_limit,
    )
    cases = evaluation.load_cases(cases_path, built)
    temporal = {"cases": rie.derive_temporal(cases_data)}
    index = pi.PassageIndex.open(
        f"sqlite:///{tmp_path / 'i.db'}",
        embedder=Embedder(),
        count_passage_tokens=words,
        count_query_tokens=words,
        settings=SETTINGS,
    )
    index.ingest(pi.sources_from_manifest(manifest), exclusions=NONE)

    record = rie.measure(
        index,
        built,
        cases,
        temporal,
        retrieval.Retriever(built.passages, embedder=Embedder()),
        reranker=ReverseReranker(),
    )
    index.close()

    parity = record["parity"]
    assert (
        parity["mismatches"] == []
        and parity["equal"] == parity["rankings_checked"] == 18
    )
    summary = {(s["method"], s["mode"]): s for s in record["summary"]}
    assert set(summary) == {
        (m, mode) for m in (*retrieval.METHODS, "hybrid+rerank") for mode in rie.MODES
    }
    hybrid = summary[("hybrid", "edition_filter")]
    assert (hybrid["recall5"], hybrid["recall5_cases"], hybrid["temporal_cases"]) == (
        1.0,
        1,
        2,
    )
    assert hybrid["temporal_validity_errors"] == 0
    assert (
        hybrid["temporal_role_errors"] == 1
    )  # C2 asks for a value; its hit is a commentary
    wide = summary[("hybrid", "no_filter")]
    assert (
        wide["temporal_validity_errors"] >= 1
    )  # the other edition's passages are not in force
