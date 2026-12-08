"""Offline tests of the Z5 judge interface and its calibration protocol (``z5_judge``), with a
scripted judge stand-in: no model, no network, no paid call; books in a temporary folder.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_books as zb
import z4_dryrun as dry
import z4_questions as zq
import z5_judge as zj
import z5_packets as zp

CREATED = "2026-12-02T12:00:00Z"


@pytest.fixture(scope="module")
def packet_path(tmp_path_factory) -> Path:
    base = tmp_path_factory.mktemp("z5")
    assert dry.main(["--out", str(base / "run")]) == 0
    frozen = zq.load_frozen(
        base / "run" / "questions.json",
        base / "run" / "questions.freeze.json",
        dry.TOY_FAMILIES,
    )
    packet, key = zp.build_packet(
        frozen,
        zp.read_jsonl(base / "run" / "answers.jsonl"),
        zp.read_jsonl(base / "run" / "records.jsonl"),
        dry.toy_snapshot().passages,
        question_ids=("Q1", "Q2"),
        seed="toy-seed",
        created_at=CREATED,
        min_answers=6,
    )
    return zp.write_packet(packet, key, base / "paket", base / "key.json")["packet"]


def _verdict(aid: str, overall: str = "ja") -> str:
    return json.dumps(
        {
            "answer_id": aid,
            "rationale": "Die Antwort nennt die Pflichtaussage, die zitierte Stelle trägt sie.",
            "statements": {"S1": "erfuellt"},
            "citation_support": "ja",
            "overall": overall,
        }
    )


class ScriptedJudge:
    """Answers per answer ID from a table; free unless prices are given."""

    def __init__(
        self,
        table: dict,
        *,
        family: str = "claude",
        model: str = "judge-1",
        prices: tuple[Decimal, Decimal] | None = None,
    ) -> None:
        self.table, self.family, self.model, self.prices = table, family, model, prices
        self.sent = 0

    def count_input(self, system: str, content: str) -> int:
        """Four characters as one token."""
        return (len(system) + len(content)) // 4

    def ceiling_micro(self, input_tokens: int) -> int:
        """Input plus 2,000 output tokens at the given prices."""
        return (
            0
            if self.prices is None
            else int(input_tokens * self.prices[0] + 2_000 * self.prices[1])
        )

    def cost_micro(self, usage) -> int:
        """The usage at the given prices."""
        return (
            0
            if self.prices is None
            else int(
                usage["input_tokens"] * self.prices[0]
                + usage["output_tokens"] * self.prices[1]
            )
        )

    def judge(self, system: str, content: str, schema: dict, *, timeout_s: float):
        """The table's output for this answer ID, or a valid all-yes verdict."""
        self.sent += 1
        aid = json.loads(
            content.split("<antwort_id>")[1].split("</antwort_id>", maxsplit=1)[0]
        )
        return self.table.get(aid, _verdict(aid)), {
            "input_tokens": 100,
            "output_tokens": 40,
        }


def _run(packet_path: Path, judge, tmp_path: Path, limit: str = "0") -> dict:
    return zj.run_judge(
        packet_path,
        judge,
        generator_family=dry.ScriptedGenerator(dry.toy_script).family,
        books=zb.Books(
            zb.JUDGE_LEDGER, limit_usd=Decimal(limit), folder=tmp_path / "books"
        ),
        run_id="judge-test",
    )


def test_the_judge_must_be_another_model_family_than_the_generator(
    packet_path: Path, tmp_path: Path
) -> None:
    with pytest.raises(zj.JudgeRefused):
        _run(packet_path, ScriptedJudge({}, family="Scripted"), tmp_path)


def test_a_repetition_judges_the_chosen_answers_again_in_cells_of_its_own(
    packet_path: Path, tmp_path: Path
) -> None:
    judge = ScriptedJudge({}, family="other")
    books = zb.Books(zb.JUDGE_LEDGER, limit_usd=Decimal("0"), folder=tmp_path / "books")

    def run(**options) -> dict:
        return zj.run_judge(
            packet_path,
            judge,
            generator_family="scripted",
            books=books,
            run_id="judge-test",
            **options,
        )

    first = run()
    assert first["record"]["judged"] == 6 and judge.sent == 6
    again = run()  # the same cells: nothing is sent twice
    assert again["record"]["not_run"] == 6 and judge.sent == 6

    second = run(repeat=2, answer_ids=("X02", "X05"))

    assert judge.sent == 8
    assert sorted(second["judgements"]) == ["X02", "X05"]
    assert second["record"]["repeat"] == 2 and second["record"]["judged"] == 2
    assert [c["call_id"].split("/")[-2] for c in second["record"]["calls"]] == ["r2", "r2"]
    with pytest.raises(ValueError, match="X99"):
        run(repeat=3, answer_ids=("X99",))


def test_invalid_judge_output_is_no_judgement_never_an_acceptance(
    packet_path: Path, tmp_path: Path
) -> None:
    table = {
        "X02": "kaputt",
        "X03": _verdict("X09"),
        "X04": json.dumps(
            {
                "answer_id": "X04",
                "rationale": "Begründung.",
                "statements": {},
                "citation_support": "ja",
                "overall": "ja",
            }
        ),
        "X05": _verdict("X05", overall="vielleicht"),
        "X06": json.dumps({**json.loads(_verdict("X06")), "extra": 1}),
    }
    result = _run(packet_path, ScriptedJudge(table), tmp_path)
    judgements = result["judgements"]
    assert judgements["X01"] == json.loads(_verdict("X01"))
    assert all(judgements[f"X0{n}"] is None for n in range(2, 7))
    assert result["record"]["no_judgement"] == 5 and result["record"]["judged"] == 1


def test_a_paid_judge_is_refused_by_the_default_pot_before_sending(
    packet_path: Path, tmp_path: Path
) -> None:
    judge = ScriptedJudge({}, prices=(Decimal("4"), Decimal("20")))
    result = _run(packet_path, judge, tmp_path)
    assert judge.sent == 0 and result["record"]["stopped"] == "admission_budget"
    assert not (tmp_path / "books" / zb.JUDGE_LEDGER).exists()


def test_a_free_judge_is_booked_at_zero_in_its_own_ledger(
    packet_path: Path, tmp_path: Path
) -> None:
    result = _run(packet_path, ScriptedJudge({}), tmp_path)
    assert result["record"]["judged"] == 6
    lines = [
        json.loads(x)
        for x in (tmp_path / "books" / zb.JUDGE_LEDGER)
        .read_text(encoding="utf-8")
        .splitlines()
    ]
    assert lines[0]["event"] == "pin" and lines[0]["ledger"] == zb.JUDGE_LEDGER
    assert {e["cost_micro_usd"] for e in lines if e["event"] == "settle"} == {0}


def test_the_judge_sees_the_packet_item_and_answers_in_the_raters_rubric(
    packet_path: Path,
) -> None:
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    item = packet["items"][0]
    content = zj.judge_content(item)
    assert (
        item["question"] in content
        and item["cited_sources"][0]["passage_key"] in content
    )
    schema = zj.judge_schema(item)
    assert schema["required"] == [
        "answer_id",
        "rationale",
        "statements",
        "citation_support",
        "overall",
    ]
    assert schema["properties"]["statements"]["required"] == ["S1"]
    assert zj.parse_judgement(_verdict(item["answer_id"]), item) == json.loads(
        _verdict(item["answer_id"])
    )


def test_a_judgement_carries_a_written_rationale_ahead_of_its_verdicts(
    packet_path: Path,
) -> None:
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    item = packet["items"][0]
    schema = zj.judge_schema(item)
    assert list(schema["properties"])[:2] == ["answer_id", "rationale"]
    assert schema["properties"]["rationale"] == {"type": "string"}
    assert "rationale" in zj.JUDGE_SYSTEM
    given = json.loads(_verdict(item["answer_id"]))
    assert zj.parse_judgement(json.dumps(given), item)["rationale"] == given["rationale"]
    bare = {key: value for key, value in given.items() if key != "rationale"}
    assert zj.parse_judgement(json.dumps(bare), item) is None
    for empty in ("", "   ", None, 7):
        assert zj.parse_judgement(json.dumps({**given, "rationale": empty}), item) is None


def test_calibration_on_dev_answers_freezes_prompt_judge_and_thresholds(
    packet_path: Path, tmp_path: Path
) -> None:
    packet = json.loads(packet_path.read_text(encoding="utf-8"))
    consensus = {f"X0{n}": "ja" for n in range(1, 7)}
    consensus["X01"] = "nein"
    judgements = {
        aid: {"overall": "nein" if aid == "X01" else "ja"} for aid in consensus
    }
    judge = ScriptedJudge({})
    record = zj.calibrate(packet, consensus, judgements, judge=judge, now=CREATED)
    assert record["prompt_sha256"] == zj.prompt_sha256()
    assert record["judge"] == {"family": "claude", "model": "judge-1"}
    assert record["thresholds"] == {"kappa_min": 0.6, "false_acceptance_max": 0.2}
    assert record["dev"]["false_acceptance"]["value"] == 0.0
    assert record["dev"]["against_reference"]["kappa"] == pytest.approx(1.0)
    test_packet = {**packet, "tier": "primary", "questions_sha256": "f" * 64}
    checked = zj.check(test_packet, consensus, judgements, record, judge=judge)
    assert checked["decision"]["reliable"] is True
    with pytest.raises(zj.JudgeRefused):  # the check never runs on dev answers
        zj.check(packet, consensus, judgements, record, judge=judge)
    with pytest.raises(zj.JudgeRefused):  # nor calibration on test answers
        zj.calibrate(test_packet, consensus, judgements, judge=judge, now=CREATED)
    with pytest.raises(
        zj.JudgeRefused
    ):  # nor with another judge than the calibrated one
        zj.check(
            test_packet,
            consensus,
            judgements,
            record,
            judge=ScriptedJudge({}, model="x"),
        )
    with pytest.raises(zj.JudgeRefused):  # nor after the prompt changed
        zj.check(
            test_packet,
            consensus,
            judgements,
            {**record, "prompt_sha256": "0" * 64},
            judge=judge,
        )


def test_each_judge_call_records_its_cost_usage_and_latency(
    packet_path: Path, tmp_path: Path
) -> None:
    calls = _run(packet_path, ScriptedJudge({}), tmp_path)["record"]["calls"]
    assert len(calls) == 6
    assert all(
        {"call_id", "cost_micro_usd", "basis", "latency_s", "usage"} <= set(c)
        for c in calls
    )
