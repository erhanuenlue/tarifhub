"""Offline tests for the Z1 measurement script (run_index_eval.py): the frozen temporal file,
the temporal error count, the extra recall cut-off, one full measurement on a tiny synthetic
corpus with the offline embedder, on SQLite (the recorded run uses PostgreSQL and e5), and the
measurement by role set with the handbook beside the commentaries."""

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
    HB,
    HB_FROM,
    JAN,
    JANUARY,
    JUL,
    JULY,
    NO_HEADINGS,
    NONE,
    NOW,
    OLD,
    SETTINGS,
    Embedder,
    ReverseReranker,
    dated_from_page,
    sources,
    with_handbook,
    words,
    write_handbook,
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


CASES = {
    "cases": [
        {
            "id": "C1",
            "question": "Was ändert sich per 1. Juli 2026 bei der Auftragstaxe 4700.00?",
            "target_editions": [JUL],
            "evidence": [
                {"edition": JUL, "page": 3, "quote": "da die Auftragstaxe 4700.00 um 5 TP sinkt"}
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


def test_a_measurement_by_role_keeps_every_commentary_ranking_and_counts_what_moved(tmp_path):
    commentaries, handbook = with_handbook(tmp_path, (JAN, JANUARY), (JUL, JULY))
    built = corpus.build_corpus(
        tmp_path / "data" / "manifests" / "a.json",
        count_passage_tokens=words,
        token_budget=SETTINGS.token_budget,
        model_limit=SETTINGS.model_limit,
    )
    cases_path = tmp_path / "cases.json"
    cases_path.write_text(json.dumps(CASES), encoding="utf-8")
    cases = evaluation.load_cases(cases_path, built)
    temporal = {"cases": rie.derive_temporal(CASES)}
    retriever = retrieval.Retriever(built.passages, embedder=Embedder())
    index = pi.PassageIndex.open(
        f"sqlite:///{tmp_path / 'i.db'}",
        embedder=Embedder(),
        count_passage_tokens=words,
        count_query_tokens=words,
        settings=SETTINGS,
    )
    index.ingest(commentaries, exclusions=NONE)
    before = rie.measure(index, built, cases, temporal, retriever, ReverseReranker())
    index.ingest([*commentaries, *handbook], exclusions=NONE)

    narrow = rie.measure(index, built, cases, temporal, retriever, ReverseReranker(), ["kommentar"])
    wide = rie.measure(
        index, built, cases, temporal, retriever, ReverseReranker(), ["kommentar", "handbuch"]
    )
    index.close()

    compared = rie.same_rankings(before["runs"], narrow["runs"])
    assert compared["rankings"] == len(before["runs"]) == 32
    assert (compared["equal"], compared["scores_equal"], compared["differing"]) == (32, 32, [])
    assert compared["missing"] == []
    assert narrow["parity"]["rankings_checked"] == 18 and narrow["parity"]["mismatches"] == []
    # the in-memory retriever holds no handbook: no parity is claimed for the wider pool
    assert wide["parity"]["rankings_checked"] == 0
    assert {tuple(r["roles"]) for r in wide["runs"]} == {("kommentar", "handbuch")}
    roles_seen = {h["role"] for r in wide["runs"] for h in r["hits"]}
    assert roles_seen == {"kommentar", "handbuch"}
    moved = rie.displacement(narrow["runs"], wide["runs"])
    assert moved["total"]["rankings"] == 32
    assert moved["total"]["other_roles10_passages"] == sum(
        1 for r in wide["runs"] for h in r["hits"] if h["role"] == "handbuch"
    )
    for row in moved["rankings"]:
        assert row["other_roles5"] <= 5 and all(loc.startswith("kommentar/") for loc in row["displaced5"])
    # the January edition filter keeps the handbook (in force from April) out of C2's rankings
    assert all(
        row["other_roles10"] == 0
        for row in moved["rankings"]
        if row["case"] == "C2" and row["mode"] == "edition_filter"
    )
    assert set(moved["per_case"]) == {"C1", "C2"}
    assert sum(t["rankings"] for t in moved["per_case"].values()) == 32
    hb_hits = {h["locator"] for r in wide["runs"] for h in r["hits"] if h["role"] == "handbuch"}
    assert hb_hits and all(loc.startswith(f"handbuch/{HB}/") for loc in hb_hits)


def hits(*locators: str) -> list[dict]:
    return [
        {
            "locator": loc,
            "passage_key": f"key-{loc}",
            "role": loc.split("/")[0],
            "scores": {"bm25": 1.0, "dense": 0.5, "rrf": 0.1, "rerank": None},
        }
        for loc in locators
    ]


def test_rankings_are_compared_by_passage_and_order_and_displacement_is_counted_per_case():
    base = [
        {"case": "C1", "mode": "as_of", "method": "hybrid", "hits": hits("kommentar/a", "kommentar/b")},
        {"case": "C2", "mode": "as_of", "method": "hybrid", "hits": hits("kommentar/c")},
        {"case": "C3", "mode": "as_of", "method": "hybrid", "hits": hits("kommentar/d")},
    ]
    swapped = [dict(base[0], hits=hits("kommentar/b", "kommentar/a")), base[1]]

    compared = rie.same_rankings(base, swapped)
    assert (compared["rankings"], compared["equal"], compared["missing"]) == (
        2,
        1,
        [["C3", "as_of", "hybrid"]],
    )
    assert compared["differing"][0]["case"] == "C1"
    rescored = [dict(base[1], hits=[base[1]["hits"][0] | {"scores": {"bm25": 2.0}}])]
    assert rie.same_rankings(base, rescored) | {"missing": []} == {
        "rankings": 1,
        "equal": 1,
        "scores_equal": 0,
        "differing": [],
        "missing": [],
    }

    narrow = [dict(r, hits=hits(*[f"kommentar/{n}" for n in range(10)])) for r in base[:2]]
    wide = [
        dict(base[0], hits=hits("handbuch/x", *[f"kommentar/{n}" for n in range(9)])),
        dict(base[1], hits=hits(*[f"kommentar/{n}" for n in range(10)])),
    ]
    moved = rie.displacement(narrow, wide)
    first = moved["rankings"][0]
    assert (first["other_roles5"], first["displaced5"], first["displaced10"]) == (
        1,
        ["kommentar/4"],
        ["kommentar/9"],
    )
    assert moved["per_case"]["C1"]["rankings_with_displaced5"] == 1
    assert moved["per_case"]["C2"] == {
        "rankings": 1,
        "rankings_with_other_roles5": 0,
        "rankings_with_displaced5": 0,
        "other_roles5_passages": 0,
        "displaced5_passages": 0,
        "rankings_with_other_roles10": 0,
        "rankings_with_displaced10": 0,
        "other_roles10_passages": 0,
        "displaced10_passages": 0,
    }
    assert moved["total"]["displaced10_passages"] == 1


def test_the_publication_filter_counts_the_documents_each_bound_keeps(tmp_path):
    found = sources(tmp_path, "a.json", (OLD, NO_HEADINGS), (JAN, JANUARY), (JUL, JULY))
    manifest, handbook = write_handbook(tmp_path)  # published HB_FROM by its title page
    dates = dated_from_page(tmp_path, found, handbook)
    index = pi.PassageIndex.open(
        f"sqlite:///{tmp_path / 'i.db'}",
        embedder=Embedder(),
        count_passage_tokens=words,
        count_query_tokens=words,
        settings=SETTINGS,
    )
    index.ingest(
        [*pi.with_dates(found, dates), *pi.supporting_sources(manifest, dates)],
        exclusions=NONE,
    )

    counted = rie.publication_filter(
        index, ["kommentar", "handbuch"], ["2021-12-31", "2026-05-01", "2026-06-30"]
    )
    index.close()
    assert (counted["roles"], counted["documents"]) == (["kommentar", "handbuch"], 4)
    assert [
        (b["published_by"], b["publication_known"], b["selected"], b["left_out"])
        for b in counted["bounds"]
    ] == [
        ("2021-12-31", False, 1, [[JAN, "2025-12-19"], [HB, HB_FROM], [JUL, "2026-06-24"]]),
        ("2026-05-01", False, 3, [[JUL, "2026-06-24"]]),
        ("2026-06-30", False, 4, []),
        (None, True, 4, []),
    ]


def test_every_measurement_is_compared_with_the_same_role_set_of_an_earlier_record():
    base = [{"case": "C1", "mode": "as_of", "method": "hybrid", "hits": hits("kommentar/a")}]
    wide = [dict(base[0], hits=hits("handbuch/x", "kommentar/a"))]
    earlier = {
        "measurements": [
            {"roles": ["kommentar"], "runs": base},
            {"roles": ["kommentar", "handbuch"], "runs": wide},
        ]
    }

    now = [{"roles": ["kommentar"], "runs": base}, {"roles": ["kommentar", "handbuch"], "runs": base}]
    compared = rie.same_as(now, earlier)
    assert [(c["roles"], c["rankings"], c["equal"]) for c in compared] == [
        (["kommentar"], 1, 1),
        (["kommentar", "handbuch"], 1, 0),
    ]
    with pytest.raises(SystemExit, match="no measurement among the roles handbuch"):
        rie.same_as([{"roles": ["handbuch"], "runs": base}], earlier)


def test_only_the_list_the_frozen_split_implies_is_accepted(tmp_path, monkeypatch):
    """A list that calls itself frozen and locks less is refused before a model or a document is opened."""
    write_manifest(tmp_path, "m.json", [(JAN, JANUARY, "a.pdf", False), (JUL, JULY, "b.pdf", False)])
    split = tmp_path / "split.json"
    family = {"family_id": "F-test", "role": "test", "sections": [f"{JUL}|2.5 Screening"], "pages": []}
    split.write_text(
        json.dumps(
            {
                "split": "tarifhub-shared-split",
                "version": 1,
                "reserved": [{"slot": "sealed-2027", "role": "test"}],
                "families": [family],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setattr(rie, "REPO", tmp_path)
    monkeypatch.setattr(rie, "MANIFESTS", ("data/manifests/m.json",))
    monkeypatch.setattr(rie, "SPLIT", split)

    class Started(Exception):
        """The run got past its checks: the next thing it does is to load the model."""

    def started() -> None:
        raise Started

    monkeypatch.setitem(sys.modules, "run_eval", type("Model", (), {"_e5": staticmethod(started)}))
    given, out = tmp_path / "list.json", tmp_path / "o.json"
    derived = pi.exclusions_from_split(split, pi.sources_from_manifest(tmp_path / "data/manifests/m.json"))
    [entry] = derived.excluded
    for changes in (
        {"sealed_from": None, "excluded": ()},
        {"sealed_from": None},
        {"excluded": ()},
        {"excluded": (entry.model_copy(update={"sections": ("2.5.1",)}),)},
        {"split_sha256": None},
        {"status": "provisional"},
    ):
        given.write_text(derived.model_copy(update=changes).model_dump_json(), encoding="utf-8")
        with pytest.raises(SystemExit, match="refused: .*list.json is not the list the frozen split implies"):
            rie.main(["--exclusions", str(given), "--out", str(out)])
    given.write_text(derived.model_dump_json(), encoding="utf-8")
    with pytest.raises(Started):
        rie.main(["--exclusions", str(given), "--out", str(out)])
    assert not out.exists()


def test_the_published_split_implies_the_list_of_the_recorded_runs():
    """docs/evidence/2026-12-20-index-handbook.md and 2026-12-20-index-dates.md name this hash."""
    listed = [s for m in rie.MANIFESTS for s in pi.sources_from_manifest(rie.REPO / m)]
    derived = pi.exclusions_from_split(rie.SPLIT, listed)
    assert derived.sha256() == "6aa7c8d26d24a53aea6ce184b37c2ace937be1460eb456b9712850873dc6d792"


def test_the_role_options_are_checked_before_anything_runs(tmp_path):
    assert rie._roles("kommentar, handbuch") == ["kommentar", "handbuch"]
    for bad in ("", "memo", "kommentar,memo"):
        with pytest.raises(Exception, match="comma-separated"):
            rie._roles(bad)
    with pytest.raises(SystemExit):
        rie.main(
            ["--exclusions", str(tmp_path / "x.json"), "--out", str(tmp_path / "o.json"), "--handbook"]
        )
    assert not (tmp_path / "o.json").exists()
    required = ["--exclusions", str(tmp_path / "x.json"), "--out", str(tmp_path / "o.json")]
    for extra in (["--same-as", str(tmp_path / "r.json")], ["--published-by", "Juni 2026"]):
        with pytest.raises(SystemExit):
            rie.main([*required, *extra])
        assert not (tmp_path / "o.json").exists()
    with pytest.raises(SystemExit, match="needs a measurement with --roles kommentar"):
        rie._compared([{"roles": ["handbuch"], "runs": []}], {"runs": []})
