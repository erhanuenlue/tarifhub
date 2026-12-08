"""Offline tests of the Z4 A/B/C runner (``z4_runner``) with the scripted stand-ins of the dry
run (``z4_dryrun``): no model, no network, no paid call, books in a temporary folder.

The synthetic world (``z4_dryrun.toy_world``) ranks by construction: in each edition passage n
holds the question's term 12 - n times among eight words and has dense rank n, so BM25, dense
and hybrid all order the passages p01, p02, ..., p12. The expected contexts below follow from
that construction, not from calling the ranking code.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_agent
import evidence_search
import generation
import z4_books as zb
import z4_dryrun as dry
import z4_questions as zq
import z4_runner as zr

PRICES = (Decimal("4"), Decimal("20"))  # USD per million input and output tokens
JUL = dry.EDITIONS[1]


def _paths(tmp_path: Path) -> tuple[Path, Path]:
    tmp_path.mkdir(parents=True, exist_ok=True)
    questions = tmp_path / "questions.json"
    questions.write_text(
        json.dumps(dry.toy_question_set(), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    record = tmp_path / "questions.freeze.json"
    zq.freeze(questions, record, now="2026-12-02T12:00:00Z", families=dry.TOY_FAMILIES)
    return questions, record


def _run(
    tmp_path: Path, generator, *, limit: str = "0", extractor=None, paths=None, **kwargs
) -> dict:
    questions, record = paths or _paths(tmp_path)
    return zr.run_matrix(
        questions,
        record,
        families=dry.TOY_FAMILIES,
        generator=generator,
        snapshot=dry.toy_snapshot(),
        extractor=extractor or dry.ScriptedExtractor(),
        books=zb.Books(limit_usd=Decimal(limit), folder=tmp_path / "books"),
        out=tmp_path / "out",
        run_id=kwargs.pop("run_id", "run-test"),
        code_commit="0" * 40,
        clock=dry.Clock(),
        **kwargs,
    )


def _ids(content: str) -> list[str]:
    return dry.passage_ids(content)


def _ledger(tmp_path: Path) -> list[dict]:
    path = tmp_path / "books" / zb.LEDGER
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_a_b_and_c_share_one_ranking_generator_snapshot_decoding_and_limits(
    tmp_path: Path,
) -> None:
    gen = dry.ScriptedGenerator(dry.toy_script)
    result = _run(tmp_path, gen, question_ids=("Q1",))
    a, b1, b2, c1, c2 = (
        gen.requests
    )  # A answers at once; B and C search once, then answer
    top = [f"jul/p{n:02d}" for n in range(1, 13)]
    assert _ids(a.messages[0]["content"]) == top[:10]  # A: the question's hybrid top 10
    assert (
        _ids(b1.messages[0]["content"]) == top[:5]
    )  # B and C start from the same top 5
    assert _ids(c1.messages[0]["content"]) == top[:5]
    question = dry.toy_question_set()["questions"][0]
    expected = generation.request(
        {
            "question": question["question"],
            "editions": question["editions"],
            "passages": [dry.toy_snapshot().passages[p] for p in top[:10]],
        },
        generation.Config(),
    )
    assert a.messages[0]["content"] == expected["messages"][0]["content"]
    assert (
        a.system == generation.SYSTEM_PROMPT
        and a.tools == ()
        and a.tool_choice == "none"
    )
    assert b1.system == f"{generation.SYSTEM_PROMPT}\n\n{evidence_agent.INSTRUCTION}"
    assert c1.system == f"{b1.system}\n\n{zr.RECORDS_INSTRUCTION}"
    tool = zr.neutral_tool(
        evidence_agent.search_tool((JUL,), evidence_search.SearchLimits())
    )
    assert b1.tools == c1.tools == (tool,)
    assert c1.messages[0]["content"].startswith(b1.messages[0]["content"])
    assert "<extraktor_daten" in c1.messages[0]["content"]
    assert "<extraktor_daten" not in b1.messages[0]["content"]
    assert len({r.decoding for r in gen.requests}) == 1
    assert [r.tool_choice for r in (b1, b2, c1, c2)] == ["auto", "none", "auto", "none"]
    records = result["records"]
    assert [r["variant"] for r in records] == ["A", "B", "C"]
    for key in (
        "snapshot_sha256",
        "settings_sha256",
        "generator",
        "question_sha256",
        "questions_sha256",
    ):
        assert len({json.dumps(r[key], sort_keys=True) for r in records}) == 1, key


def test_every_answer_record_carries_run_variant_question_hash_citations_and_bookings(
    tmp_path: Path,
) -> None:
    result = _run(tmp_path, dry.ScriptedGenerator(dry.toy_script))
    reserved = [e["call_id"] for e in _ledger(tmp_path) if e["event"] == "reserve"]
    assert len(result["records"]) == 6
    for record in result["records"]:
        assert record["run_id"] == "run-test"
        assert record["variant"] in ("A", "B", "C")
        assert record["outcome"] == "answer"
        assert record["cited_passage_keys"]
        assert set(record["cited_passage_keys"]) <= set(record["supplied_passage_keys"])
        assert record["booking_ids"] == [c["call_id"] for c in record["calls"]]
        assert set(record["booking_ids"]) <= set(reserved)
    assert sum(len(r["booking_ids"]) for r in result["records"]) == len(reserved)
    published = (tmp_path / "out" / "records.jsonl").read_text(encoding="utf-8")
    answers = (tmp_path / "out" / "answers.jsonl").read_text(encoding="utf-8")
    assert (
        dry.ANSWER_MARK in answers and dry.ANSWER_MARK not in published
    )  # text stays local
    assert "Laborpauschale" not in published  # nor does question or passage text


def test_free_local_calls_are_booked_at_zero_with_their_usage(tmp_path: Path) -> None:
    _run(tmp_path, dry.ScriptedGenerator(dry.toy_script), question_ids=("Q1",))
    events = _ledger(tmp_path)
    assert events[0] == {**events[0], "event": "pin", "limit_micro_usd": 0}
    settles = [e for e in events if e["event"] == "settle"]
    assert settles and all(
        e["cost_micro_usd"] == 0
        and e["basis"] == "usage"
        and e["usage"]["output_tokens"] > 0
        for e in settles
    )


def test_the_last_call_never_offers_the_tool(tmp_path: Path) -> None:
    def always_search(request: zr.GenRequest) -> zr.GenResponse:
        return dry.tool_call({"query": "Laborpauschale", "seeking": "mehr"})

    gen = dry.ScriptedGenerator(always_search)
    result = _run(tmp_path, gen, question_ids=("Q1",), variants=("B",))
    record = result["records"][0]
    # One search returns 5 new passages: the budget of 10 is full, so call 2 offers no tool.
    assert [r.tool_choice for r in gen.requests] == ["auto", "none"]
    assert (record["outcome"], record["detail"]) == (
        "protocol_error",
        "tool_call_without_tool",
    )
    assert len(record["supplied_passage_keys"]) == 10
    assert len(record["searches"]) == 1


def test_c_gives_valid_extractor_records_as_data_and_counts_invalid_output_once(
    tmp_path: Path,
) -> None:
    broken = {"jul/p02": "kaputt", "jul/p04": RuntimeError("Modell nicht geladen")}
    extractor = dry.ScriptedExtractor(overrides=broken)
    gen = dry.ScriptedGenerator(dry.toy_script)
    result = _run(tmp_path, gen, extractor=extractor, question_ids=("Q1",))
    c_first = gen.requests[3].messages[0]["content"]
    for pid in ("jul/p01", "jul/p03", "jul/p05"):
        assert f'<records passage="{pid}">' in c_first
    for pid in ("jul/p02", "jul/p04"):
        assert (
            f'<records passage="{pid}">' not in c_first
        )  # the passage goes on without records
    c = result["records"][2]
    assert c["outcome"] == "answer"
    assert c["extractor"]["errors"] == [
        {"passage_id": "jul/p02", "reason": "not_json"},
        {"passage_id": "jul/p04", "reason": "extractor_failed"},
    ]
    # Called once per passage C received (5 fixed, 5 from its search), never retried, never for B.
    assert extractor.calls == [f"jul/p{n:02d}" for n in range(1, 11)]
    assert result["catalogue"]["extractor_errors"] == {"C": 2}
    tool_result = gen.requests[4].messages[2]["content"]
    assert (
        '<records passage="jul/p06">' in tool_result
    )  # search results get records too


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        ("kaputt", "not_json"),
        ({"changes": []}, "schema"),
        *(
            (
                {
                    "aenderungen": [
                        {
                            "position": "9001.00",
                            "art": art,
                            "gueltig_ab": "2024-07-01",
                            "tp_alt": None,
                            "tp_neu": None,
                            "beleg": [0, 4],
                            "begruendung": None,
                        }
                    ]
                },
                "schema",
            )
            for art in ("tarif", ["tarif", "tarif"])  # Z3 writes a list of distinct kinds
        ),
        (
            {
                "aenderungen": [
                    {
                        "position": "9999.99",
                        "art": ["text"],
                        "gueltig_ab": None,
                        "tp_alt": None,
                        "tp_neu": None,
                        "beleg": [0, 4],
                        "begruendung": None,
                    }
                ]
            },
            "position_not_in_passage",
        ),
        (
            {
                "aenderungen": [
                    {
                        "position": "9001.00",
                        "art": ["anders"],
                        "gueltig_ab": None,
                        "tp_alt": None,
                        "tp_neu": None,
                        "beleg": [0, 4],
                        "begruendung": None,
                    }
                ]
            },
            "schema",
        ),
        (
            {
                "aenderungen": [
                    {
                        "position": "9001.00",
                        "art": ["tarif"],
                        "gueltig_ab": None,
                        "tp_alt": "12.5",
                        "tp_neu": None,
                        "beleg": [0, 4],
                        "begruendung": None,
                    }
                ]
            },
            "number_not_in_passage",
        ),
        (
            {
                "aenderungen": [
                    {
                        "position": "9001.00",
                        "art": ["text"],
                        "gueltig_ab": "2024-13-01",
                        "tp_alt": None,
                        "tp_neu": None,
                        "beleg": [0, 4],
                        "begruendung": None,
                    }
                ]
            },
            "schema",
        ),
        (
            {
                "aenderungen": [
                    {
                        "position": "9001.00",
                        "art": ["text"],
                        "gueltig_ab": None,
                        "tp_alt": None,
                        "tp_neu": None,
                        "beleg": [5, 999],
                        "begruendung": None,
                    }
                ]
            },
            "offsets",
        ),
    ],
)
def test_extractor_output_is_checked_against_the_z3_contract(raw, reason: str) -> None:
    text = "Die Position 9001.00 kostet neu 7.5 TP."
    assert zr.validate_records(
        raw if isinstance(raw, str) else json.dumps(raw), text
    ) == (None, reason)
    valid = {
        "aenderungen": [
            {
                "position": "9001.00",
                "art": ["tarif"],
                "gueltig_ab": "2024-07-01",
                "tp_alt": None,
                "tp_neu": "7.5",
                "beleg": [0, 38],
                "begruendung": None,
            }
        ]
    }
    assert zr.validate_records(json.dumps(valid), text) == (valid, None)


def test_the_default_pot_refuses_a_paid_generator_before_anything_is_sent(
    tmp_path: Path,
) -> None:
    gen = dry.ScriptedGenerator(dry.toy_script, prices=PRICES)
    result = _run(tmp_path, gen)  # the default pot: USD 0
    assert gen.sent == 0
    assert result["stopped"] == "admission_budget"
    assert [(r["variant"], r["outcome"], r["detail"]) for r in result["records"]] == [
        ("A", "refused", "admission_budget")
    ]
    assert not (tmp_path / "books" / zb.LEDGER).exists()


def test_a_paid_call_is_reserved_before_sending_and_settled_from_its_usage(
    tmp_path: Path,
) -> None:
    gen = dry.ScriptedGenerator(dry.toy_script, prices=PRICES)
    _run(tmp_path, gen, limit="5", question_ids=("Q1",), variants=("A",))
    pin, reserve, settle = _ledger(tmp_path)
    counted = gen.counted[0]
    out = zr.Settings().decoding.max_output_tokens
    assert pin["limit_micro_usd"] == 5_000_000
    assert (
        reserve["reserved_micro_usd"] == counted * 4 + out * 20
    )  # micro-USD = tokens x USD/M
    assert settle["cost_micro_usd"] == counted * 4 + dry.OUTPUT_TOKENS * 20
    assert settle["basis"] == "usage" and settle["over_reservation"] is False


def test_a_question_whose_worst_case_no_longer_fits_is_refused_before_sending(
    tmp_path: Path,
) -> None:
    # Worst case of one call at the 80,000-token input cap: 80,000 x 4 + 4,096 x 20 = 401,920
    # micro-USD; A makes 1 call, B and C 3 each: 7 x 401,920 = 2,813,440 for a question.
    gen = dry.ScriptedGenerator(dry.toy_script, prices=PRICES)
    result = _run(tmp_path, gen, limit="2.813439")
    assert gen.sent == 0 and result["stopped"] == "admission_budget"
    gen = dry.ScriptedGenerator(dry.toy_script, prices=PRICES)
    result = _run(tmp_path / "fits", gen, limit="2.81344")
    # Q1 runs; Q2 no longer fits beside Q1's settled cost, so it stops before sending.
    assert [
        r["question_id"] for r in result["records"] if r["outcome"] == "answer"
    ] == ["Q1", "Q1", "Q1"]
    assert result["stopped"] == "admission_budget"
    assert result["records"][-1]["question_id"] == "Q2"


def test_a_booked_cell_is_never_sent_again(tmp_path: Path) -> None:
    paths = _paths(tmp_path)
    _run(tmp_path, dry.ScriptedGenerator(dry.toy_script), paths=paths, run_id="run-1")
    again = dry.ScriptedGenerator(dry.toy_script)
    result = _run(tmp_path, again, paths=paths, run_id="run-2")
    assert again.sent == 0
    assert {(r["outcome"], r["detail"]) for r in result["records"]} == {
        ("refused", "already_booked")
    }
    # A second repetition is a new identity: it runs.
    second = dry.ScriptedGenerator(dry.toy_script)
    result = _run(
        tmp_path,
        second,
        paths=paths,
        run_id="run-3",
        repetitions=(2,),
        question_ids=("Q1",),
    )
    assert [r["outcome"] for r in result["records"]] == ["answer"] * 3
    assert all("/r2/" in r["booking_ids"][0] for r in result["records"])


def test_a_changed_question_set_is_refused_before_anything_runs(tmp_path: Path) -> None:
    questions, record = _paths(tmp_path)
    questions.write_bytes(
        questions.read_bytes().replace(b"Laborpauschale", b"Laborpauschalen")
    )
    gen = dry.ScriptedGenerator(dry.toy_script)
    with pytest.raises(zq.QuestionSetChanged):
        _run(tmp_path, gen, paths=(questions, record))
    assert gen.sent == 0 and not (tmp_path / "books").exists()


def test_an_unreachable_generator_is_a_case_error_and_the_matrix_goes_on(
    tmp_path: Path,
) -> None:
    def down_for_a(request: zr.GenRequest) -> zr.GenResponse:
        if not request.tools:  # A's request is the only one without a tool
            raise ConnectionError("generator not reachable")
        return dry.toy_script(request)

    result = _run(tmp_path, dry.ScriptedGenerator(down_for_a), question_ids=("Q1",))
    assert [(r["variant"], r["outcome"]) for r in result["records"]] == [
        ("A", "provider_error"),
        ("B", "answer"),
        ("C", "answer"),
    ]
    settle = next(e for e in _ledger(tmp_path) if e["event"] == "settle")
    assert settle["basis"] == "reservation"  # nothing priced: kept at its reservation
    assert result["stopped"] is None


def test_a_response_from_another_model_is_settled_at_its_reservation_and_not_accepted(
    tmp_path: Path,
) -> None:
    def other_model(request: zr.GenRequest) -> zr.GenResponse:
        response = dry.toy_script(request)
        return zr.GenResponse(**{**response.__dict__, "model": "another-model"})

    result = _run(
        tmp_path,
        dry.ScriptedGenerator(other_model),
        question_ids=("Q1",),
        variants=("A",),
    )
    assert (result["records"][0]["outcome"], result["records"][0]["detail"]) == (
        "provider_error",
        "model_mismatch",
    )
    assert _ledger(tmp_path)[-1]["basis"] == "reservation"


def test_the_run_folder_must_be_local(tmp_path: Path, monkeypatch) -> None:
    repo = tmp_path / "repo"
    monkeypatch.setattr(zq, "REPO", repo)
    with pytest.raises(zq.NotLocal):
        zq.require_local(repo / "tools" / "commentary_rag" / "z4" / "out")
    assert zq.require_local(repo / "tools" / "commentary_rag" / "local" / "z4" / "out")
    assert zq.require_local(tmp_path / "elsewhere")


def test_the_dry_run_writes_its_books_and_outputs_only_where_it_is_told(
    tmp_path: Path,
) -> None:
    committed = zb.BOOKS / zb.LEDGER
    before = committed.exists()
    assert dry.main(["--out", str(tmp_path / "dry")]) == 0
    out = tmp_path / "dry"
    records = [
        json.loads(line)
        for line in (out / "records.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert len(records) == 6 and {r["outcome"] for r in records} == {"answer"}
    assert (out / "books" / zb.LEDGER).exists() and (out / "catalogue.json").exists()
    assert committed.exists() == before  # the committed books are never touched


def _answer_citing(*ids: str) -> zr.GenResponse:
    return zr.GenResponse(
        kind="answer",
        text=json.dumps(
            {
                "status": "answered",
                "claims": [{"text": "Aussage.", "citations": list(ids)}],
                "missing_evidence": [],
            }
        ),
        usage={"output_tokens": 10},
    )


def test_records_name_where_their_families_came_from(tmp_path: Path) -> None:
    result = _run(tmp_path, dry.ScriptedGenerator(dry.toy_script), question_ids=("Q1",))
    assert {r["families_from"] for r in result["records"]} == {"synthetic"}
    assert result["run"]["families_from"] == "synthetic"


def test_an_answer_citing_a_passage_it_was_not_given_is_not_accepted(
    tmp_path: Path,
) -> None:
    # A receives the top 10 (p01 to p10); p11 exists in the corpus but was not supplied.
    gen = dry.ScriptedGenerator(lambda request: _answer_citing("jul/p01", "jul/p11"))
    result = _run(tmp_path, gen, question_ids=("Q1",), variants=("A",))
    record = result["records"][0]
    assert (record["outcome"], record["detail"]) == (
        "invalid_answer",
        "citation_outside_context",
    )
    assert record["cited_passage_keys"] == [] and record["answer_sha256"] is None
    assert not (tmp_path / "out" / "answers.jsonl").exists()


def test_a_schema_invalid_answer_is_not_accepted_and_still_settled(
    tmp_path: Path,
) -> None:
    def broken(request: zr.GenRequest) -> zr.GenResponse:
        return zr.GenResponse(kind="answer", text="kaputt", usage={"output_tokens": 3})

    result = _run(
        tmp_path, dry.ScriptedGenerator(broken), question_ids=("Q1",), variants=("B",)
    )
    assert (result["records"][0]["outcome"], result["records"][0]["detail"]) == (
        "invalid_answer",
        "schema",
    )
    assert [e["event"] for e in _ledger(tmp_path)] == ["pin", "reserve", "settle"]


def test_the_deadline_ends_a_cell_before_its_call_or_after_a_late_response(
    tmp_path: Path,
) -> None:
    # dry.Clock advances 0.25 s per reading. The cell starts at 0.25. With a budget of 0.1 s the
    # first reading in the call (0.5) is past the deadline: nothing is reserved or sent.
    gen = dry.ScriptedGenerator(dry.toy_script)
    result = _run(
        tmp_path / "early",
        gen,
        question_ids=("Q1",),
        variants=("A",),
        settings=zr.Settings(budget_s=0.1),
    )
    assert (result["records"][0]["outcome"], result["records"][0]["detail"]) == (
        "deadline",
        "before_call",
    )
    assert gen.sent == 0
    # With 0.6 s (deadline 0.85) the call is sent at 1.0 and its response read at 1.25: it is
    # settled but not used, since the check after the call reads 1.5.
    gen = dry.ScriptedGenerator(dry.toy_script)
    result = _run(
        tmp_path / "late",
        gen,
        question_ids=("Q1",),
        variants=("A",),
        settings=zr.Settings(budget_s=0.6),
    )
    assert (result["records"][0]["outcome"], result["records"][0]["detail"]) == (
        "deadline",
        "after_call",
    )
    assert gen.sent == 1 and result["records"][0]["answer_sha256"] is None
    events = [
        json.loads(line)
        for line in (tmp_path / "late" / "books" / zb.LEDGER)
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert events[-1]["event"] == "settle" and events[-1]["basis"] == "usage"
