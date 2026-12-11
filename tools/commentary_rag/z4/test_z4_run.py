"""Offline tests of the Z4 run command (``z4_run``) on the synthetic development set: a scripted
generator, the regex extractor and four judge stand-ins that answer by a written rule. No model,
no network, no paid call; the books are real, in a temporary folder.

Every expected number is worked out by hand from the four questions and the rules below:

* The generator answers D1, D2 and D3 with one claim that cites one passage, and declines D4,
  the same under A, B and C: 12 answers, one call each (1,000 input and 200 output tokens at
  USD 3 and 15 per million: 6,000 micro-dollars a call).
* A typed judge sends one request per state. D1 (two required statements) has seven states:
  two statement, two recall, one citation, one claim (edition and edition named) and the
  abstention; D2 and D3 have five; D4 has the abstention only. That is 18 requests and 21
  questions per variant, 54 and 63 in all, at 100 micro-dollars a request.
* ``luna`` says yes to everything but reads the 2025 edition out of the claim on 9103.00, which
  the question on the July 2024 edition does not ask for: a temporal error, so D3 is partial.
* ``jev`` says yes to everything but statement S2 (only D1 has one): D1 is partial.
* ``sol`` accepts every answer; ``neon`` rejects the answers to D4. A call costs 3,000
  micro-dollars (1,000 input and 100 output tokens at USD 2 and 10 per million).
* Each question is a family of its own (D1 in ``F-dev-01`` to D4 in ``F-dev-04``), so a family
  holds three answers, one per variant.
"""

from __future__ import annotations

import dataclasses
import json
import shutil
import subprocess
import sys
from collections import Counter
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

import pytest
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import z4_books as zb
import z4_devset as dev
import z4_dryrun as dry
import z4_live as zl
import z4_questions as zq
import z4_run as run
import z4_runner as zr
import z5_packets as zp
import z5_typed as zt

NOW = "2026-12-08T12:00:00+00:00"
CITED = {"9101.00": "jul24/p02", "9102.00": "jul24/p03", "9103.00": "jul24/p04"}
CLAIMS = {
    "9101.00": "Die Bewertung der Position 9101.00 steigt per 1. Juli 2024 von 12,5 auf 14,0 "
    "Taxpunkte.",
    "9102.00": "Die Position 9102.00 wird per 1. Juli 2024 gestrichen.",
    "9103.00": "Die Position 9103.00 wird mit 20,0 Taxpunkten bewertet.",
}
REQUESTS = {"D1": 7, "D2": 5, "D3": 5, "D4": 1}  # one typed request per state, see above
# a call is reserved at 2,000 x 3 + 500 x 15 = 13,500 micro-dollars, a question at seven calls
SETTINGS = zr.Settings(max_input_tokens=2_000, decoding=zr.Decoding(max_output_tokens=500))


def devset_script(request: zr.GenRequest) -> zr.GenResponse:
    """One cited claim for the position the question names; no claim for 9109.00."""

    question = str(request.messages[0]["content"]).split("</frage>")[0]
    code = next((c for c in CITED if c in question), None)
    if code is None:
        answer = {
            "status": "insufficient_evidence",
            "claims": [],
            "missing_evidence": ["Die Position 9109.00 kommt in den Unterlagen nicht vor."],
        }
    else:
        answer = {
            "status": "answered",
            "claims": [{"text": CLAIMS[code], "citations": [CITED[code]]}],
            "missing_evidence": [],
        }
    return zr.GenResponse(
        kind="answer",
        text=json.dumps(answer, ensure_ascii=False),
        usage={"output_tokens": 200},
        stop_reason="end_turn",
    )


class FixedGenerator(dry.ScriptedGenerator):
    """The scripted generator with every request counted at 1,000 input tokens."""

    def count_input(self, request: zr.GenRequest) -> int:
        """1,000 tokens, whatever the request holds."""
        self.counted.append(1_000)
        return 1_000


class TypedStub:
    """A typed judge that answers each question by a rule; 100 micro-dollars a request."""

    def __init__(self, model: str, family: str, exception) -> None:
        self.model, self.family, self._exception = model, family, exception
        self.requests = 0

    def ceiling_micro(self, payload_bytes: int) -> int:
        """A flat 200 micro-dollars."""
        return 200

    def cost_micro(self, usage) -> int:
        """A flat 100 micro-dollars."""
        return 100

    def ask(self, state, named, *, timeout_s: float) -> zt.Reply:
        """Yes to everything, but for the stub's one exception."""
        self.requests += 1
        answers = {name: self._answer(ask) for name, ask in named.items()}
        return zt.Reply(
            answers=answers, usage={"input_tokens": 100}, model=self.model, cost_usd=None
        )

    def _answer(self, ask: zt.Ask) -> dict:
        if ask.metric == "abstention":
            return {"probability": 0.1 if ask.state["answer_statements"] else 0.9}
        if ask.kind == "yes_no":
            return {"probability": self._exception(ask) or 0.9}
        labels = [label for label, _ in ask.options]
        top = self._exception(ask) or ("supports" if "supports" in labels else "2024-07-01")
        rest = 0.1 / (len(labels) - 1)
        return {"probabilities": {label: 0.9 if label == top else rest for label in labels}}


def luna_exception(ask: zt.Ask):
    """The 2025 edition for the claim on 9103.00."""
    if ask.metric == "edition" and "9103.00" in ask.state["claim"]:
        return "2025-01-01"
    return None


def jev_exception(ask: zt.Ask):
    """No to the second required statement."""
    return 0.1 if ask.metric == "statement" and ask.about == ("S2",) else None


class ReasoningStub:
    """A reasoning judge with one overall verdict rule; 3,000 micro-dollars a call."""

    def __init__(self, model: str, family: str, rejects: str | None = None) -> None:
        self.model, self.family, self._rejects = model, family, rejects
        self.sent = 0

    def count_input(self, system: str, content: str) -> int:
        """1,000 tokens."""
        return 1_000

    def ceiling_micro(self, input_tokens: int) -> int:
        """The input at USD 2 and 2,000 output tokens at USD 10 per million."""
        return input_tokens * 2 + 2_000 * 10

    def cost_micro(self, usage) -> int:
        """The usage at USD 2 and 10 per million tokens."""
        return usage["input_tokens"] * 2 + usage["output_tokens"] * 10

    def judge(self, system: str, content: str, schema: dict, *, timeout_s: float):
        """A valid judgement: every statement fulfilled, the overall verdict by the rule."""
        self.sent += 1
        (aid,) = schema["properties"]["answer_id"]["enum"]
        rejected = self._rejects is not None and self._rejects in content
        verdict = {
            "answer_id": aid,
            "rationale": "Die Antwort und die zitierte Stelle wurden verglichen.",
            "statements": dict.fromkeys(
                schema["properties"]["statements"]["required"], "erfuellt"
            ),
            "citation_support": "ja",
            "overall": "nein" if rejected else "ja",
        }
        return json.dumps(verdict), {
            "input_tokens": 1_000,
            "output_tokens": 100,
            "price_table_micro_usd": 3_000,
            "litellm_cost_micro_usd": 2_900,
        }


def _judges() -> dict:
    return {
        "typed": {
            "luna": TypedStub("stub/luna", "openai", luna_exception),
            "jev": TypedStub("stub/jev", "typesafe", jev_exception),
        },
        "reasoning": {
            "sol": ReasoningStub("stub/sol", "openai"),
            "neon": ReasoningStub("stub/neon", "google", rejects="9109.00"),
        },
    }


def _prepare(out: Path, tier: str) -> tuple[Path, Path, dev.World]:
    """The synthetic set frozen in ``out``; under another tier, written here by hand. A run
    that is resumed finds it frozen there already."""

    if (out / "questions.freeze.json").exists():
        return out / "questions.json", out / "questions.freeze.json", dev.world()
    if tier == "dev":
        return run.prepare_devset(out, now=NOW)
    world = dev.world()
    out.mkdir(parents=True)
    questions = out / "questions.json"
    questions.write_text(
        json.dumps({**world.questions, "tier": tier}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    zq.freeze(questions, out / "questions.freeze.json", now=NOW, families=world.families)
    return questions, out / "questions.freeze.json", world


def _run(  # noqa: PLR0913
    out: Path,
    *,
    pot: str = "1",
    judge_pot: str = "1",
    tier: str = "dev",
    books: Path | None = None,
    run_id: str = "z4-test",
    script=None,
    **options,
):
    questions, freeze, world = _prepare(out, tier)
    folder = books or out / "books"
    return run.run(
        questions,
        freeze,
        snapshot=world.snapshot,
        families=world.families,
        generator=FixedGenerator(
            script or devset_script, family="claude", prices=(Decimal("3"), Decimal("15"))
        ),
        extractor=zl.PassageExtractor(zl.regex_backend, model="regex"),
        books=zb.Books(zb.LEDGER, limit_usd=Decimal(pot), folder=folder),
        judge_books=options.pop(
            "judge_books",
            zb.Books(zb.JUDGE_LEDGER, limit_usd=Decimal(judge_pot), folder=folder),
        ),
        out=out,
        seed="dev-seed",
        now=NOW,
        run_id=run_id,
        settings=SETTINGS,
        min_answers=zp.REFERENCE_MIN,
        **{**_judges(), **options},
    )


@pytest.fixture(scope="module")
def done(tmp_path_factory) -> tuple[Path, dict]:
    out = tmp_path_factory.mktemp("z4run") / "run"
    return out, _run(out, stability=2)


def _counts(**given: int) -> dict[str, int]:
    return dict.fromkeys(("ja", "teilweise", "nein", "pruefen", "kein_urteil"), 0) | given


def _questions_of(out: Path) -> dict[str, str]:
    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    return {entry["answer_id"]: entry["question_id"] for entry in key["items"]}


def test_the_synthetic_set_is_frozen_as_a_dev_set_of_four_questions(tmp_path: Path) -> None:
    questions, freeze, world = run.prepare_devset(tmp_path / "run", now=NOW)

    frozen = zq.load_frozen(questions, freeze, world.families)

    assert frozen.tier == "dev"
    assert [q.question_id for q in frozen.questions] == ["D1", "D2", "D3", "D4"]
    assert [q.abstention_expected for q in frozen.questions] == [False, False, False, True]
    assert world.editions == ("2024-01-01", "2024-07-01", "2025-01-01")


def test_every_cell_is_answered_packed_and_judged_by_all_four_judges(done) -> None:
    out, summary = done

    assert summary["matrix"] == {"cells": 12, "outcomes": {"answer": 12}, "stopped": None}
    assert summary["packet"]["answers"] == 12
    assert summary["packet"]["questions"] == ["D1", "D2", "D3", "D4"]
    assert summary["packet"]["complete"] == ["D1", "D2", "D3", "D4"]
    assert summary["packet"]["left_out"] == []
    assert len(summary["packet"]["reference"]) == 12  # fewer than 20 answers: all of them
    judges = summary["judges"]
    assert {name: j["kind"] for name, j in judges.items()} == {
        "luna": "typed",
        "jev": "typed",
        "sol": "reasoning",
        "neon": "reasoning",
    }
    assert [judges[n]["calls"] for n in ("luna", "jev", "sol", "neon")] == [54, 54, 12, 12]
    assert all(j["no_judgement"] == 0 and j["stopped"] is None for j in judges.values())
    assert json.loads((out / "summary.json").read_text(encoding="utf-8")) == summary
    assert (out / "paket" / "paket.md").exists()
    assert (out / "paket" / "bewertung-E1.csv").exists()


def test_the_cost_of_the_run_is_the_sum_of_both_ledgers(done) -> None:
    out, summary = done
    repeated = sum(
        REQUESTS[_questions_of(out)[aid]] for aid in summary["stability"]["answers"]
    )

    cost = summary["cost"]

    assert cost["generator_micro_usd"] == 12 * 6_000
    assert [summary["judges"][n]["cost_micro_usd"] for n in ("luna", "sol")] == [
        54 * 100,
        12 * 3_000,
    ]
    stability = 2 * repeated * 100 + 2 * 2 * 3_000
    assert cost["judges_micro_usd"] == 2 * 5_400 + 2 * 36_000 + stability
    assert cost["total_micro_usd"] == cost["generator_micro_usd"] + cost["judges_micro_usd"]
    assert {name: ledger["pot_micro_usd"] for name, ledger in cost["ledgers"].items()} == {
        zb.LEDGER: 1_000_000,
        zb.JUDGE_LEDGER: 1_000_000,
    }
    settled = [
        sum(
            e["cost_micro_usd"]
            for e in zb.read(out / "books" / name)
            if e["event"] == "settle"
        )
        for name in (zb.LEDGER, zb.JUDGE_LEDGER)
    ]
    assert settled == [cost["generator_micro_usd"], cost["judges_micro_usd"]]
    # the stubs' typed calls carry no cost from LiteLLM, the reasoning calls 2,900 each
    typed_calls, reasoning_calls = 2 * 54 + 2 * repeated, 2 * 12 + 2 * 2
    assert cost["litellm_cross_check"] == {
        "calls": typed_calls + reasoning_calls,
        "price_table_micro_usd": typed_calls * 100 + reasoning_calls * 3_000,
        "litellm_micro_usd": reasoning_calls * 2_900,
        "calls_without_litellm_cost": typed_calls,
    }


def test_the_first_stage_shows_no_verdict_and_no_variant(done) -> None:
    out, summary = done

    text = json.dumps(summary, ensure_ascii=False)

    assert set(summary["judges"]["luna"]) == {
        "kind",
        "family",
        "model",
        "ledger",
        "calls",
        "no_judgement",
        "cost_micro_usd",
        "stopped",
    }
    assert "verdict" not in text and "variant" not in text
    assert not (out / "report.json").exists()


def test_a_stability_repetition_judges_two_reference_answers_again(done) -> None:
    out, summary = done

    stability = summary["stability"]

    assert stability["answers"] == summary["packet"]["reference"][:2]
    whole = {"no_judgement": 0, "stopped": None}
    assert stability["judges"]["sol"] == {"calls": 2, "cost_micro_usd": 6_000, **whole}
    repeated = sum(REQUESTS[_questions_of(out)[aid]] for aid in stability["answers"])
    assert stability["judges"]["jev"] == {
        "calls": repeated,
        "cost_micro_usd": repeated * 100,
        **whole,
    }


def test_the_report_scores_each_variant_from_the_typed_judgements(done) -> None:
    out, _ = done

    report = run.report(out)

    assert report["reference"] is None
    for variant in ("A", "B", "C"):
        luna = report["variants"][variant]["typed"]["luna"]
        assert luna["answers"] == 4
        all_four = {"rate": 1.0, "ja": 4, "total": 4, "undecided": 0}
        assert luna["statement_fulfilment"] == all_four
        assert luna["citation_recall"] == all_four
        assert luna["citation_precision"] == {**all_four, "ja": 3, "total": 3}
        assert luna["temporal_error"] == {
            "rate": 1 / 3,
            "error": 1,
            "compared": 3,
            "undecided": 0,
        }
        assert luna["abstention"]["correct_abstention"] == 1
        assert luna["abstention"]["answered"] == 3
        jev = report["variants"][variant]["typed"]["jev"]
        assert jev["statement_fulfilment"] == {**all_four, "rate": 0.75, "ja": 3}
        assert jev["temporal_error"]["rate"] == 0.0
        verdicts = report["variants"][variant]["verdicts"]
        assert verdicts["luna"] == _counts(ja=3, teilweise=1)
        assert verdicts["jev"] == _counts(ja=3, teilweise=1)
        assert verdicts["sol"] == _counts(ja=4)
        assert verdicts["neon"] == _counts(ja=3, nein=1)
        assert report["variants"][variant]["cells"] == {"answer": 4}
        # every question was answered under A, B and C: the paired view is the whole view
        paired = report["paired"]["variants"][variant]
        assert paired == {"answers": 4, "verdicts": verdicts, "typed": {"luna": luna, "jev": jev}}
    assert report["paired"]["questions"] == 4
    assert json.loads((out / "report.json").read_text(encoding="utf-8")) == report


def _families(out: Path) -> dict:
    return json.loads((out / "families.local.json").read_text(encoding="utf-8"))


def test_the_report_gives_every_judge_s_verdicts_per_family_and_in_total(done) -> None:
    out, _ = done

    run.report(out)

    families = _families(out)
    ja = _counts(ja=3)
    expected = {  # by the rules above: one family per question, its three answers
        "F-dev-01": {"luna": ja, "jev": _counts(teilweise=3), "sol": ja, "neon": ja},
        "F-dev-02": {"luna": ja, "jev": ja, "sol": ja, "neon": ja},
        "F-dev-03": {"luna": _counts(teilweise=3), "jev": ja, "sol": ja, "neon": ja},
        "F-dev-04": {"luna": ja, "jev": ja, "sol": ja, "neon": _counts(nein=3)},
    }
    assert sorted(families["families"]) == sorted(expected)
    for family, verdicts in expected.items():
        row = families["families"][family]
        assert row["answers"] == 3
        assert row["verdicts"] == verdicts
        assert row["cells"] == {"A": {"answer": 1}, "B": {"answer": 1}, "C": {"answer": 1}}
        for variant in ("A", "B", "C"):
            assert row["variants"][variant]["answers"] == 1
            assert row["variants"][variant]["verdicts"] == {
                name: {code: n // 3 for code, n in counts.items()}
                for name, counts in verdicts.items()
            }
    assert families["families"]["F-dev-01"]["typed"]["jev"]["statement_fulfilment"] == {
        "rate": 0.5, "ja": 3, "total": 6, "undecided": 0,  # S1 yes, S2 no, three times
    }  # fmt: skip
    total = families["total"]
    assert total["answers"] == 12
    assert total["verdicts"]["luna"] == _counts(ja=9, teilweise=3)
    assert total["verdicts"]["neon"] == _counts(ja=9, nein=3)
    assert total["cells"] == {"A": {"answer": 4}, "B": {"answer": 4}, "C": {"answer": 4}}
    assert total["reference"] is None and families["reference"] is None


def test_the_family_table_has_a_row_per_family_and_variant_and_one_for_the_total(done) -> None:
    out, _ = done

    run.report(out)

    table = (out / "families.local.md").read_text(encoding="utf-8").splitlines()
    assert "| Family | Variant | Answers | jev | luna | neon | sol |" in table
    # ja / teilweise / nein / pruefen / kein_urteil, judges in name order
    assert "| F-dev-01 | A | 1 | 0/1/0/0/0 | 1/0/0/0/0 | 1/0/0/0/0 | 1/0/0/0/0 |" in table
    assert "| F-dev-01 | all | 3 | 0/3/0/0/0 | 3/0/0/0/0 | 3/0/0/0/0 | 3/0/0/0/0 |" in table
    assert "| F-dev-04 | all | 3 | 3/0/0/0/0 | 3/0/0/0/0 | 0/0/3/0/0 | 3/0/0/0/0 |" in table
    assert "| Total | all | 12 | 9/3/0/0/0 | 9/3/0/0/0 | 9/0/3/0/0 | 12/0/0/0/0 |" in table
    assert sum(line.startswith("| F-dev-") for line in table) == 4 * 4  # A, B, C and all
    assert "no reference given: no judge is measured against it" in table


def test_an_answer_is_judged_although_another_variant_failed_on_its_question(
    tmp_path: Path,
) -> None:
    asked: Counter = Counter()

    def one_fails(request: zr.GenRequest) -> zr.GenResponse:
        """The third request on 9102.00, the last variant of its question, is no answer."""
        response = devset_script(request)
        if "9102.00" in str(request.messages[0]["content"]).split("</frage>")[0]:
            asked["9102.00"] += 1
            if asked["9102.00"] == 3:
                return dataclasses.replace(response, text="kein JSON")
        return response

    out = tmp_path / "run"

    summary = _run(out, script=one_fails)

    assert summary["matrix"]["outcomes"] == {"answer": 11, "invalid_answer": 1}
    packet = summary["packet"]
    assert packet["answers"] == 11
    assert packet["questions"] == ["D1", "D2", "D3", "D4"] and packet["left_out"] == []
    assert len(packet["complete"]) == 3
    assert summary["judges"]["sol"]["calls"] == 11  # the two other answers are judged too
    assert all(judge["no_judgement"] == 0 for judge in summary["judges"].values())
    report = run.report(out)
    answers = {v: report["variants"][v]["answers"] for v in ("A", "B", "C")}
    assert sorted(answers.values()) == [3, 4, 4]
    failed = min(answers, key=answers.get)
    assert report["variants"][failed]["cells"] == {"answer": 3, "invalid_answer": 1}
    assert report["variants"][failed]["typed"]["luna"]["answers"] == 3
    # the comparison of the variants: only the three questions all of them answered
    assert report["paired"]["questions"] == 3
    for variant in ("A", "B", "C"):
        paired = report["paired"]["variants"][variant]
        assert paired["answers"] == 3
        assert paired["typed"]["luna"]["answers"] == 3
        assert sum(paired["verdicts"]["sol"].values()) == 3


def test_the_report_gives_the_agreement_between_every_two_judges(done) -> None:
    out, _ = done

    pairs = {tuple(p["judges"]): p for p in run.report(out)["inter_judge"]}

    assert sorted(pairs) == [
        ("jev", "luna"),
        ("jev", "neon"),
        ("jev", "sol"),
        ("luna", "neon"),
        ("luna", "sol"),
        ("neon", "sol"),
    ]
    assert all(p["n"] == 12 for p in pairs.values())
    # luna and jev agree on D2 and D4 only: 6 of 12; each says ja 9 times and teilweise 3 times
    assert pairs[("jev", "luna")]["raw_agreement"] == 0.5
    assert pairs[("jev", "luna")]["kappa"] == pytest.approx(float(Fraction(-1, 3)))
    # jev and neon agree on D2 and D3; expected by chance (9/12)(9/12) = 9/16
    assert pairs[("jev", "neon")]["kappa"] == pytest.approx(float(Fraction(-1, 7)))
    # sol says ja every time: agreement is what chance gives, kappa 0
    assert pairs[("luna", "sol")]["raw_agreement"] == 0.75
    assert pairs[("luna", "sol")]["kappa"] == pytest.approx(0.0)


def test_the_report_says_how_stable_each_judge_was_on_the_repeated_answers(done) -> None:
    out, summary = done
    questions = _questions_of(out)
    asked = {"D1": 8, "D2": 6, "D3": 6, "D4": 1}  # typed questions per answer

    stability = run.report(out)["stability"]

    typed = sum(asked[questions[aid]] for aid in summary["stability"]["answers"])
    assert stability["luna"] == {
        "answers": 2,
        "same_verdict": 2,
        "questions": typed,
        "compared": typed,
        "same_judgement": typed,
        "largest_shift": 0.0,
    }
    assert stability["neon"] == {"answers": 2, "same_verdict": 2}


def test_only_a_dev_set_is_reported_without_a_registered_reference(tmp_path: Path) -> None:
    out = tmp_path / "run"
    _run(out, tier="retrospective")

    with pytest.raises(run.ReferenceMissing):
        run.report(out)

    assert not (out / "report.json").exists()


def _reference(out: Path, summary: dict, folder: Path) -> tuple[Path, Path, dict]:
    """The registered reference of a run: it rejects the answers of D4 and accepts the rest."""

    questions = _questions_of(out)
    form = out / "paket" / "bewertung-E1.csv"
    lines = form.read_text(encoding="utf-8-sig").splitlines()
    rated = {
        aid: "nein" if questions[aid] == "D4" else "ja"
        for aid in summary["packet"]["reference"]
    }
    form.write_text(
        "\n".join([lines[0], *(f"{aid};gesamt;{verdict};" for aid, verdict in rated.items())])
        + "\n",
        encoding="utf-8",
    )
    packet = out / "paket" / "paket.json"
    rating = zp.write_rating(
        zp.intake(form, packet, rater_id="E1", submitted_at=NOW), folder / "E1.json"
    )
    zp.register(rating, folder / "register.jsonl", packet, now=NOW)
    return rating, folder / "register.jsonl", rated


def test_a_reference_added_after_a_report_without_one_is_refused(tmp_path: Path) -> None:
    out = tmp_path / "run"
    summary = _run(out, reference_size=10)
    run.report(out)  # a dev set: the verdicts per variant are now known
    rating, register, _ = _reference(out, summary, tmp_path)

    with pytest.raises(run.AlreadyUnblinded):
        run.report(out, reference=rating, register=register)

    assert json.loads((out / "report.json").read_text(encoding="utf-8"))["reference"] is None


def test_a_dev_set_rated_before_its_first_report_is_measured_against_the_reference(
    tmp_path: Path,
) -> None:
    out = tmp_path / "run"
    summary = _run(out, reference_size=10)
    rating, register, _ = _reference(out, summary, tmp_path)

    report = run.report(out, reference=rating, register=register)

    assert report["reference"] == {"rater": "E1", "n": 10}
    assert run.report(out, reference=rating, register=register)["reference"]["n"] == 10


def test_the_report_measures_each_judge_against_the_registered_reference(
    tmp_path: Path,
) -> None:
    out = tmp_path / "run"
    summary = _run(out, tier="retrospective", reference_size=10)
    rating, register, rated = _reference(out, summary, tmp_path)

    report = run.report(out, reference=rating, register=register)

    assert report["reference"] == {"rater": "E1", "n": 10}
    rejected = sum(verdict == "nein" for verdict in rated.values())
    assert rejected >= 1  # ten of twelve answers always hold one of the three D4 answers
    # neon rejects exactly the D4 answers the reference rejects; sol accepts every one of them
    assert report["judges"]["neon"]["against_reference"]["kappa"] == pytest.approx(1.0)
    assert report["judges"]["neon"]["false_acceptance"]["value"] == 0.0
    assert report["judges"]["sol"]["false_acceptance"]["value"] == 1.0
    assert report["judges"]["sol"]["auroc"] is None
    assert set(report["judges"]["luna"]["auroc"]) == {"correct_vs_rest", "usable_vs_wrong"}
    counted = sum(report["variants"][v]["reference"]["nein"] for v in ("A", "B", "C"))
    assert counted == rejected


def test_the_report_measures_each_judge_against_the_reference_per_family(
    tmp_path: Path,
) -> None:
    out = tmp_path / "run"
    summary = _run(out, tier="retrospective", reference_size=10)
    rating, register, rated = _reference(out, summary, tmp_path)
    family_of = {aid: f"F-dev-0{qid[1:]}" for aid, qid in _questions_of(out).items()}
    sampled = Counter(family_of[aid] for aid in rated)

    run.report(out, reference=rating, register=register)

    families = _families(out)
    assert families["reference"] == {"rater": "E1", "n": 10}
    for family, row in families["families"].items():
        judges = row["reference"]["judges"]
        assert row["reference"]["n"] == sampled[family]
        # neon rejects exactly the D4 answers, as the reference does
        assert judges["neon"]["raw_agreement"] == 1.0
        # luna reads D3 (F-dev-03) as partial, jev D1 (F-dev-01), and the reference accepts
        # both; both accept the declined D4 answers (F-dev-04), which the reference rejects
        assert judges["luna"]["raw_agreement"] == (
            0.0 if family in ("F-dev-03", "F-dev-04") else 1.0
        )
        assert judges["jev"]["raw_agreement"] == (
            0.0 if family in ("F-dev-01", "F-dev-04") else 1.0
        )
    d4 = families["families"]["F-dev-04"]["reference"]
    assert d4["labels"] == {"ja": 0, "teilweise": 0, "nein": sampled["F-dev-04"]}
    assert d4["judges"]["sol"]["raw_agreement"] == 0.0
    assert d4["judges"]["sol"]["false_acceptance"] == {
        "value": 1.0,
        "rejected_by_humans": sampled["F-dev-04"],
        "accepted_by_judge": sampled["F-dev-04"],
        "no_judgement": 0,
    }
    assert d4["judges"]["neon"]["false_acceptance"]["value"] == 0.0
    # one family, one label: kappa is undefined, however well the judge agrees
    assert d4["judges"]["neon"]["kappa"] is None
    d2 = families["families"]["F-dev-02"]["reference"]["judges"]["sol"]
    assert d2["false_acceptance"]["value"] is None  # the reference rejected nothing there
    total = families["total"]["reference"]
    assert total["n"] == 10
    assert total["judges"]["neon"]["kappa"] == pytest.approx(1.0)
    assert total["judges"]["sol"]["false_acceptance"]["value"] == 1.0
    table = (out / "families.local.md").read_text(encoding="utf-8").splitlines()
    k = sampled["F-dev-04"]
    # all four judges and the reference: one label each, so kappa is 0 or, for neon, undefined
    accepts = f"raw 0.00, kappa 0.00, FA {k}/{k}"
    assert (
        f"| F-dev-04 | {k} | {accepts} | {accepts} | raw 1.00, kappa -, FA 0/{k} | {accepts} |"
        in table
    )


def test_the_report_command_names_the_family_file_and_prints_none_of_its_rows(
    done, capsys
) -> None:
    out, _ = done

    code = run.main(["report", "--out", str(out)])

    printed = capsys.readouterr().out
    assert code == 0
    assert f"scores per family: {out.resolve() / 'families.local.json'}" in printed
    assert "F-dev-" not in printed
    assert "F-dev-" not in (out / "report.json").read_text(encoding="utf-8")


def test_a_run_folder_git_could_publish_is_not_reported(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    out = tmp_path / "run"
    _run(out)
    # the same folder, now inside a repository of this test and outside its local/ folder
    monkeypatch.setattr(zq, "REPO", tmp_path)

    code = run.main(["report", "--out", str(out)])

    assert code == 2
    assert "refused" in capsys.readouterr().out
    assert not (out / "report.json").exists()
    assert not (out / "families.local.json").exists()


def test_a_run_folder_another_checkout_could_publish_is_not_reported(
    tmp_path: Path, capsys
) -> None:
    # a linked worktree lies inside the main checkout: what this checkout leaves alone, the
    # main checkout's git still takes unless an ignore rule there covers it
    main = tmp_path / "main"
    subprocess.run(["git", "init", "-q", str(main)], check=True)
    (main / ".gitignore").write_text("local/\n", encoding="utf-8")
    done = tmp_path / "run"
    _run(done)
    shutil.copytree(done, main / "docs" / "run")
    shutil.copytree(done, main / "local" / "run")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(zq, "REPO", main / ".claude" / "worktrees" / "z4")

        published = run.main(["report", "--out", str(main / "docs" / "run")])
        printed = capsys.readouterr().out
        ignored = run.main(["report", "--out", str(main / "local" / "run")])

    assert published == 2 and "refused" in printed
    assert not (main / "docs" / "run" / "families.local.json").exists()
    assert ignored == 0 and (main / "local" / "run" / "families.local.json").exists()


def test_a_family_the_run_never_reached_keeps_its_row(tmp_path: Path) -> None:
    out = tmp_path / "run"
    stopped = _run(out, pot="0.12")  # the generator's pot stops the matrix at D3: D4 never asked
    assert stopped["matrix"]["stopped"] == "admission_budget" and stopped["packet"] is None
    summary = _run(out, pot="0.12", resume=True, as_is=True)  # packs what the matrix answered
    assert summary["matrix"]["stopped"] == "admission_budget"
    assert summary["packet"]["questions"] == ["D1", "D2"]

    run.report(out)

    families = _families(out)
    assert sorted(families["families"]) == ["F-dev-01", "F-dev-02", "F-dev-03", "F-dev-04"]
    never = families["families"]["F-dev-04"]
    assert never["answers"] == 0 and never["cells"] == {"A": {}, "B": {}, "C": {}}
    assert [row["answers"] for row in never["variants"].values()] == [0, 0, 0]
    assert families["families"]["F-dev-03"]["cells"] == {"A": {"refused": 1}, "B": {}, "C": {}}
    table = (out / "families.local.md").read_text(encoding="utf-8").splitlines()
    assert "| F-dev-04 | all | 0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |" in table


def test_a_family_without_an_accepted_answer_keeps_its_cells_and_has_no_rated_answer(
    tmp_path: Path,
) -> None:
    def d2_fails(request: zr.GenRequest) -> zr.GenResponse:
        """Every answer on 9102.00 (D2, family F-dev-02) is no JSON."""
        response = devset_script(request)
        if "9102.00" in str(request.messages[0]["content"]).split("</frage>")[0]:
            return dataclasses.replace(response, text="kein JSON")
        return response

    out = tmp_path / "run"
    summary = _run(out, tier="retrospective", reference_size=6, script=d2_fails)
    rating, register, _ = _reference(out, summary, tmp_path)

    run.report(out, reference=rating, register=register)

    families = _families(out)
    failed = families["families"]["F-dev-02"]
    assert failed["answers"] == 0
    nothing = {"answers": 0, "verdicts": {name: _counts() for name in ("luna", "jev", "sol", "neon")},
               "typed": {"luna": None, "jev": None}}  # fmt: skip
    assert failed["variants"] == {"A": nothing, "B": nothing, "C": nothing}
    assert failed["cells"] == {v: {"invalid_answer": 1} for v in ("A", "B", "C")}
    assert failed["verdicts"]["sol"] == _counts()
    assert failed["typed"] == {"luna": None, "jev": None}
    assert failed["reference"] == {
        "n": 0,
        "labels": {"ja": 0, "teilweise": 0, "nein": 0},
        "judges": {},
    }
    assert families["total"]["answers"] == 9 and families["total"]["reference"]["n"] == 6
    table = (out / "families.local.md").read_text(encoding="utf-8").splitlines()
    assert "| F-dev-02 | B | 0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 | 0/0/0/0/0 |" in table


def test_a_generator_pot_that_cannot_hold_a_question_stops_before_anything_is_sent(
    tmp_path: Path,
) -> None:
    out = tmp_path / "run"
    generator_calls = []

    def counting(request: zr.GenRequest) -> zr.GenResponse:
        generator_calls.append(request)
        return devset_script(request)

    questions, freeze, world = run.prepare_devset(out, now=NOW)
    judges = _judges()

    summary = run.run(
        questions,
        freeze,
        snapshot=world.snapshot,
        families=world.families,
        generator=FixedGenerator(
            counting, family="claude", prices=(Decimal("3"), Decimal("15"))
        ),
        extractor=zl.PassageExtractor(zl.regex_backend, model="regex"),
        books=zb.Books(zb.LEDGER, limit_usd=Decimal("0.01"), folder=out / "books"),
        judge_books=zb.Books(zb.JUDGE_LEDGER, limit_usd=Decimal("1"), folder=out / "books"),
        out=out,
        seed="dev-seed",
        now=NOW,
        run_id="z4-test",
        settings=SETTINGS,
        min_answers=zp.REFERENCE_MIN,
        **judges,
    )

    assert generator_calls == []
    assert summary["matrix"]["stopped"] == "admission_budget"
    assert summary["packet"] is None and summary["judges"] == {}
    assert judges["typed"]["luna"].requests == 0 and judges["reasoning"]["sol"].sent == 0
    assert summary["cost"]["total_micro_usd"] == 0


def test_a_choice_that_changes_between_the_passes_is_not_a_stable_judgement(
    tmp_path: Path,
) -> None:
    seen: Counter = Counter()

    def flips(ask: zt.Ask):
        """Another edition the second time, with the same probability; recall is unreadable."""
        if ask.metric == "recall":
            return "unreadable"
        if ask.metric != "edition":
            return None
        seen[ask.key] += 1
        return "2025-01-01" if seen[ask.key] > 1 else None

    out = tmp_path / "run"
    typed = {"luna": TypedStub("stub/luna", "openai", flips)}
    _run(out, stability=6, typed=typed)

    stability = run.report(out)["stability"]["luna"]

    judged = json.loads((out / "judgements.json").read_text(encoding="utf-8"))
    rows = judged["r2"]["typed"]["luna"]["judgements"]
    editions = [row for row in rows if row["metric"] == "edition"]
    unreadable = sum(row["metric"] == "recall" for row in rows)
    assert editions and unreadable  # six of eight reference answers hold at least one claim
    assert stability["questions"] == len(rows)
    assert stability["compared"] == len(rows) - unreadable  # no judgement, nothing to compare
    assert stability["same_judgement"] == len(rows) - unreadable - len(editions)
    others = len(editions[0]["probabilities"]) - 1
    assert stability["largest_shift"] == pytest.approx(0.9 - 0.1 / others)


def test_a_run_reports_what_it_spent_itself_not_what_the_ledgers_hold(tmp_path: Path) -> None:
    books = tmp_path / "books"
    first = _run(tmp_path / "first", books=books, run_id="z4-first")

    second = _run(tmp_path / "second", books=books, run_id="z4-second")

    # the same cells are booked already: the second run sends nothing
    assert "answer" not in second["matrix"]["outcomes"]
    assert second["packet"] is None
    assert second["cost"]["generator_micro_usd"] == 0
    assert second["cost"]["judges_micro_usd"] == 0
    assert second["cost"]["total_micro_usd"] == 0
    assert first["cost"]["generator_micro_usd"] == 12 * 6_000
    assert first["cost"]["judges_micro_usd"] == 2 * 5_400 + 2 * 36_000
    held = {name: ledger["all_micro_usd"] for name, ledger in second["cost"]["ledgers"].items()}
    assert held == {
        zb.LEDGER: 12 * 6_000,
        zb.JUDGE_LEDGER: 2 * 5_400 + 2 * 36_000,
    }


def test_a_judge_pot_that_runs_out_stops_the_judges_and_is_reported(tmp_path: Path) -> None:
    out = tmp_path / "run"

    summary = _run(out, judge_pot="0.04", judge_input_tokens=1_000)

    # the typed judges run first (2 x 5,400); a reasoning call is admitted at its ceiling of
    # 22,000, so sol's fourth call no longer fits: 10,800 + 3 x 3,000 + 22,000 is over 40,000
    assert summary["judges"]["luna"]["stopped"] is None
    assert summary["judges"]["sol"]["calls"] == 3
    assert summary["judges"]["sol"]["stopped"] == "admission_budget"
    # sol's stop stops the pass: neon is not reached and is left for a resume
    assert summary["judges"]["neon"] == {**summary["judges"]["neon"], "calls": 0,
                                         "stopped": "not_run"}  # fmt: skip
    assert summary["cost"]["judges_micro_usd"] == 10_800 + 9_000
    report = run.report(out)
    assert "neon" not in report["variants"]["A"]["verdicts"]


def _provider_books(folder: Path, **caps: str) -> dict[str, zb.Books]:
    """One ledger per provider, each with its cap, by the judge that books into it."""

    ledgers = {
        provider: zb.Books(zb.judge_ledger(provider), limit_usd=Decimal(cap), folder=folder)
        for provider, cap in caps.items()
    }
    return {"luna": ledgers["openai"], "sol": ledgers["openai"], "neon": ledgers["gemini"],
            "jev": ledgers["typesafe"]}  # fmt: skip


def test_a_provider_s_cap_stops_its_typed_judge_whatever_it_would_send(tmp_path: Path) -> None:
    out = tmp_path / "run"
    books = _provider_books(out / "books", openai="1", gemini="1", typesafe="0.001")

    summary = _run(out, judge_books=books)

    # a typed request is admitted at its ceiling of 200 and costs 100: after nine requests
    # (900) the tenth no longer fits typesafe's cap of 1,000, though jev would send 54; its
    # stop stops the pass, so the reasoning judges are not reached
    judges = summary["judges"]
    assert judges["jev"]["calls"] == 9 and judges["jev"]["stopped"] == "admission_budget"
    assert [judges[n]["calls"] for n in ("luna", "sol", "neon")] == [54, 0, 0]
    assert [judges[n]["stopped"] for n in ("luna", "sol", "neon")] == [None, "not_run", "not_run"]
    assert {n: j["ledger"] for n, j in judges.items()} == {
        "luna": "z5-judge-ledger-openai.jsonl",
        "jev": "z5-judge-ledger-typesafe.jsonl",
        "sol": "z5-judge-ledger-openai.jsonl",
        "neon": "z5-judge-ledger-gemini.jsonl",
    }
    assert summary["cost"]["ledgers"] == {
        "z4-ledger.jsonl": {"pot_micro_usd": 1_000_000, "run_micro_usd": 12 * 6_000,
                            "all_micro_usd": 12 * 6_000},
        "z5-judge-ledger-openai.jsonl": {"pot_micro_usd": 1_000_000, "run_micro_usd": 54 * 100,
                                         "all_micro_usd": 54 * 100},
        "z5-judge-ledger-gemini.jsonl": {"pot_micro_usd": 1_000_000, "run_micro_usd": 0,
                                         "all_micro_usd": 0},
        "z5-judge-ledger-typesafe.jsonl": {"pot_micro_usd": 1_000, "run_micro_usd": 900,
                                           "all_micro_usd": 900},
    }  # fmt: skip
    assert summary["cost"]["judges_micro_usd"] == 54 * 100 + 900
    for name, settled in (("openai", 5_400), ("gemini", 0), ("typesafe", 900)):
        events = zb.read(out / "books" / zb.judge_ledger(name))
        assert sum(e["cost_micro_usd"] for e in events if e["event"] == "settle") == settled


def test_the_whole_run_is_one_trace_named_by_its_run_id(tmp_path: Path, monkeypatch) -> None:
    exporter = InMemorySpanExporter()
    provider = TracerProvider()
    provider.add_span_processor(SimpleSpanProcessor(exporter))
    monkeypatch.setattr(analyst_trace, "_TRACER", provider.get_tracer("test"))
    monkeypatch.setattr(analyst_trace, "_READY", True)

    _run(tmp_path / "run")

    spans = exporter.get_finished_spans()
    roots = [s for s in spans if s.parent is None]
    assert [s.name for s in roots] == ["z4.run"]
    assert roots[0].attributes["tarifhub.run_id"] == "z4-test"
    assert {s.context.trace_id for s in spans} == {roots[0].context.trace_id}
    assert sum(s.name == "judge.typed" for s in spans) == 108
    assert not any("Taxpunkte" in str(dict(s.attributes)) for s in spans)


def test_the_recorded_judges_are_built_with_their_pinned_models_and_prices() -> None:
    calls = []

    class Stand:
        """Stands in for the LiteLLM module."""

        @staticmethod
        def completion(**kwargs):
            """Never called here."""
            calls.append(kwargs)

        decisions = systemone = completion

    judges = run.live_judges(Stand, run.load_judges(), version="1.112.2")

    assert {n: j.model for n, j in judges["reasoning"].items()} == {
        "sol": "openai/gpt-6.2-sol",
        "neon": "gemini/gemini-4-neon",
    }
    assert {n: j.model for n, j in judges["typed"].items()} == {
        "luna": "openai/gpt-6-luna",
        "jev": "typesafe/jev-1.14.0",
    }
    assert {j.family for group in judges.values() for j in group.values()} == {
        "openai",
        "google",
        "typesafe",
    }
    # 1,000 input tokens and the 8,000-token output allowance at USD 2 / 10 and USD 3 / 15
    assert judges["reasoning"]["sol"].ceiling_micro(1_000) == 2_000 + 80_000
    assert judges["reasoning"]["neon"].ceiling_micro(1_000) == 3_000 + 120_000
    # one million input tokens at USD 0.10 and USD 0.042
    assert judges["typed"]["luna"].cost_micro({"input_tokens": 1_000_000}) == 100_000
    assert judges["typed"]["jev"].cost_micro({"input_tokens": 1_000_000}) == 42_000
    assert calls == []


def test_a_litellm_without_the_decision_routes_is_refused() -> None:
    with pytest.raises(RuntimeError, match=r"1\.104\.2"):
        run.live_judges(object(), run.load_judges(), version="1.103.9")


def test_the_command_names_the_missing_keys_and_sends_nothing(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "TYPESAFE_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("OPENAI_API_KEY", "set")

    code = run.main(
        [
            "run",
            "--devset",
            "--out",
            str(tmp_path / "run"),
            "--effort",
            "medium",
        ]
    )

    printed = capsys.readouterr().out
    assert code == 2
    assert "ANTHROPIC_API_KEY, GEMINI_API_KEY, TYPESAFE_API_KEY" in printed
    assert "OPENAI_API_KEY" not in printed
    assert not (tmp_path / "run").exists()


KEYS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "TYPESAFE_API_KEY")


def _command(out: Path, *more: str) -> list[str]:
    return [
        "run",
        "--devset",
        "--out",
        str(out),
        "--cap",
        "anthropic=0.50",
        "--cap",
        "openai=0.80",
        "--cap",
        "gemini=0.80",
        "--cap",
        "typesafe=0.80",
        "--effort",
        "medium",
        "--max-input-tokens",
        "2000",
        "--max-output-tokens",
        "500",
        *more,
    ]


def _stand_ins(monkeypatch) -> FixedGenerator:
    """The command line with every key set and stand-ins where it builds the live clients."""

    for name in KEYS:
        monkeypatch.setenv(name, "set")
    generator = FixedGenerator(
        devset_script, family="claude", prices=(Decimal("3"), Decimal("15"))
    )
    monkeypatch.setattr(run, "_live", lambda args, config: (generator, _judges()))
    return generator


def test_the_command_runs_the_synthetic_set_and_then_reports_it(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    out = tmp_path / "run"
    _stand_ins(monkeypatch)

    code = run.main(_command(out, "--stability", "2"))

    first = capsys.readouterr().out
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert code == 0
    assert summary["matrix"] == {"cells": 12, "outcomes": {"answer": 12}, "stopped": None}
    assert summary["packet"]["answers"] == 12
    assert len(summary["stability"]["answers"]) == 2
    assert summary["cost"]["generator_micro_usd"] == 12 * 6_000
    pots = {name: ledger["pot_micro_usd"] for name, ledger in summary["cost"]["ledgers"].items()}
    assert pots == {
        zb.LEDGER: 500_000,
        **{zb.judge_ledger(p): 800_000 for p in ("openai", "gemini", "typesafe")},
    }
    assert (out / "books" / zb.LEDGER).is_file()  # the run's own books, not the repository's
    assert "12 cells" in first and "judge neon (stub/neon): 12 calls" in first
    assert "variant" not in first

    assert run.main(["report", "--out", str(out)]) == 0

    second = capsys.readouterr().out
    assert "variant A: 4 answers" in second
    assert "jev / luna: kappa" in second
    assert (out / "report.json").is_file()


def test_the_command_fails_when_a_judge_was_stopped(tmp_path: Path, monkeypatch, capsys) -> None:
    _stand_ins(monkeypatch)
    nothing, half = tmp_path / "nothing", tmp_path / "half"

    # caps below one typed call: every answer is packed and no judge scores one
    low = [w for p in ("openai", "gemini", "typesafe") for w in ("--cap", f"{p}=0.0001")]
    assert run.main(_command(nothing, *low)) == 1

    summary = json.loads((nothing / "summary.json").read_text(encoding="utf-8"))
    assert summary["matrix"]["outcomes"] == {"answer": 12}
    assert summary["packet"]["answers"] == 12
    assert all(judge["stopped"] for judge in summary["judges"].values())
    assert "stopped" in capsys.readouterr().out

    # openai's first pass costs 41,400 (luna 54 x 100, sol 12 x 3,000), its last call admitted
    # at 38,400 + 22,000; in the second pass luna's few requests fit and sol's call does not
    more = ("--cap", "openai=0.0614", "--judge-input-tokens", "1000", "--stability", "2")
    assert run.main(_command(half, *more)) == 1

    summary = json.loads((half / "summary.json").read_text(encoding="utf-8"))
    assert not any(judge["stopped"] for judge in summary["judges"].values())
    assert summary["stability"]["judges"]["sol"]["stopped"] == "admission_budget"
    assert "second pass" in capsys.readouterr().out


def test_the_command_books_each_provider_against_its_cap(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    _stand_ins(monkeypatch)
    out = tmp_path / "run"

    code = run.main(_command(out, "--cap", "typesafe=0.001"))

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert code == 1  # a judge was stopped
    assert summary["judges"]["jev"]["calls"] == 9  # 9 x 100, the tenth admitted at 200 is over
    assert summary["judges"]["jev"]["stopped"] == "admission_budget"
    assert [summary["judges"][n]["stopped"] for n in ("luna", "sol", "neon")] == [
        None, "not_run", "not_run"
    ]  # fmt: skip
    pots = {name: ledger["pot_micro_usd"] for name, ledger in summary["cost"]["ledgers"].items()}
    assert pots == {
        zb.LEDGER: 500_000,
        zb.judge_ledger("openai"): 800_000,
        zb.judge_ledger("gemini"): 800_000,
        zb.judge_ledger("typesafe"): 1_000,
    }
    printed = capsys.readouterr().out
    assert "typesafe: this run USD 0.0009, in all USD 0.0009 of its cap USD 0.001" in printed


def test_the_caps_default_to_erhan_s_decision() -> None:
    assert run.CAPS_USD == {"anthropic": "80", "openai": "120", "gemini": "45", "typesafe": "4.5"}


def test_a_cap_the_run_cannot_use_refuses_it_before_anything_is_sent(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    out = tmp_path / "run"

    # a provider no model of the run is billed by: likely a misspelt one
    assert run.main(_command(out, "--cap", "google=5")) == 2
    assert "google" in capsys.readouterr().out
    # a judge billed by the generator's provider would spend its cap from a second ledger
    billed = json.loads(run.JUDGES.read_text(encoding="utf-8"))
    billed["reasoning"][0]["key"] = "ANTHROPIC_API_KEY"
    judges = tmp_path / "judges.json"
    judges.write_text(json.dumps(billed), encoding="utf-8")
    assert run.main(_command(out, "--judges", str(judges))) == 2
    assert "anthropic" in capsys.readouterr().out
    with pytest.raises(SystemExit):
        run.main(_command(out, "--cap", "openai"))
    assert generator.sent == 0 and not out.exists()


def test_a_ledger_that_holds_another_cap_refuses_the_run_before_anything_is_sent(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    books = tmp_path / "books"
    books.mkdir()
    pin = {"event": "pin", "ledger": zb.judge_ledger("openai"), "limit_micro_usd": 700_000,
           "at": NOW}  # fmt: skip
    (books / zb.judge_ledger("openai")).write_text(json.dumps(pin) + "\n", encoding="utf-8")

    code = run.main(_command(tmp_path / "run", "--books", str(books)))

    printed = capsys.readouterr().out
    assert code == 2 and "refused, nothing sent" in printed
    assert "openai" in printed and "USD 0.7" in printed and "USD 0.8" in printed
    assert generator.sent == 0
    assert sorted(p.name for p in books.iterdir()) == [zb.judge_ledger("openai")]

def _settled(out: Path, books: Path | None = None) -> dict[str, list[str]]:
    """Every ledger's settled call IDs, sorted, the run's ID and its packet's digest left out
    (a typed judge's calls carry the one, a reasoning judge's the other, and both differ from
    run to run): what each provider was billed for."""

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    run_id, packet = summary["run_id"], summary["packet"]["sha256"][:16]
    return {
        ledger.name: sorted(
            e["call_id"].replace(run_id, "<run>").replace(packet, "<packet>")
            for e in zb.read(ledger)
            if e["event"] == "settle"
        )
        for ledger in sorted((books or out / "books").glob("*.jsonl"))
    }


def _amend(out: Path, provider: str, usd: str) -> int:
    return run.main(["amend-cap", "--out", str(out), "--provider", provider, "--usd", usd,
                     "--decided-by", "Erhan", "--reason", "the test raises it"])  # fmt: skip


def test_a_generator_cap_stop_packs_nothing_and_a_resume_finishes_the_run(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    whole = tmp_path / "whole"
    assert run.main(_command(whole)) == 0
    sent_by_the_whole_run = generator.sent
    generator = _stand_ins(monkeypatch)
    out = tmp_path / "run"

    code = run.main(_command(out, "--cap", "anthropic=0.12"))

    stopped = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert code == 1
    assert stopped["matrix"]["stopped"] == "admission_budget" and stopped["packet"] is None
    assert stopped["judges"] == {} and not (out / "paket").exists()
    assert f"run --resume --out {out}" in capsys.readouterr().out
    assert _amend(out, "anthropic", "0.50") == 0
    ledger = zb.read(out / "books" / zb.LEDGER)
    assert [(e["limit_micro_usd"], e["decided_by"]) for e in ledger if e["event"] == "amend"] == [
        (500_000, "Erhan")
    ]

    assert run.main(["run", "--resume", "--out", str(out)]) == 0

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["run_id"] == stopped["run_id"]
    assert summary["matrix"] == {"cells": 12, "outcomes": {"answer": 12}, "stopped": None}
    assert summary["packet"]["answers"] == 12
    assert len(zp.read_jsonl(out / "matrix" / "records.jsonl")) == 12
    # nothing booked was sent twice: both passes together sent and settled what one run does
    assert generator.sent == sent_by_the_whole_run
    assert _settled(out) == _settled(whole)
    assert run.main(["report", "--out", str(out)]) == 0


def test_a_judge_s_cap_stop_is_finished_by_a_resume_that_sends_nothing_twice(
    tmp_path: Path, monkeypatch
) -> None:
    generator = _stand_ins(monkeypatch)
    whole = tmp_path / "whole"
    assert run.main(_command(whole)) == 0
    whole_summary = json.loads((whole / "summary.json").read_text(encoding="utf-8"))
    generator = _stand_ins(monkeypatch)
    out = tmp_path / "run"
    assert run.main(_command(out, "--cap", "typesafe=0.001")) == 1
    sent = generator.sent
    assert _amend(out, "typesafe", "0.80") == 0

    assert run.main(["run", "--resume", "--out", str(out)]) == 0

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert generator.sent == sent  # the matrix was packed: it is not run again
    assert summary["packet"]["answers"] == whole_summary["packet"]["answers"]
    judges = summary["judges"]
    assert {n: (j["calls"], j["stopped"]) for n, j in judges.items()} == {
        n: (j["calls"], None) for n, j in whole_summary["judges"].items()
    }
    assert _settled(out) == _settled(whole)
    judged = json.loads((out / "judgements.json").read_text(encoding="utf-8"))
    rows = judged["r1"]["typed"]["jev"]["judgements"]
    assert not any(row["reason"] == "already_booked" for row in rows)


def test_a_resume_as_it_is_packs_and_judges_what_the_stopped_matrix_answered(
    tmp_path: Path, monkeypatch
) -> None:
    generator = _stand_ins(monkeypatch)
    out = tmp_path / "run"
    assert run.main(_command(out, "--cap", "anthropic=0.12")) == 1
    sent = generator.sent

    code = run.main(["run", "--resume", "--as-is", "--out", str(out)])

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert code == 1  # the run is still short of its matrix
    assert generator.sent == sent
    assert summary["matrix"]["stopped"] == "admission_budget"
    assert summary["packet"]["questions"] == ["D1", "D2"]
    assert all(not judge["stopped"] for judge in summary["judges"].values())


def test_a_resume_takes_its_options_from_the_run_and_refuses_new_ones(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    out = tmp_path / "run"
    assert run.main(_command(out, "--cap", "anthropic=0.12")) == 1
    sent = generator.sent
    capsys.readouterr()

    for more in (["--devset"], ["--effort", "high"], ["--stability", "3"]):
        with pytest.raises(SystemExit) as refused:
            run.main(["run", "--resume", "--out", str(out), *more])
        assert refused.value.code == 2
    # without amend-cap the ledger holds the cap the run expects: the matrix stops again
    assert run.main(["run", "--resume", "--out", str(out)]) == 1
    assert run.main(["run", "--resume", "--out", str(tmp_path / "nichts")]) == 2
    assert "run-state.json" in capsys.readouterr().out
    assert generator.sent == sent


def test_amend_cap_refuses_a_cap_below_what_the_ledger_holds_or_without_a_reason(
    tmp_path: Path, monkeypatch
) -> None:
    _stand_ins(monkeypatch)
    out = tmp_path / "run"
    assert run.main(_command(out, "--cap", "anthropic=0.12")) == 1
    before = (out / "books" / zb.LEDGER).read_bytes()

    assert _amend(out, "anthropic", "0.01") == 2  # below what it has committed
    assert _amend(out, "mistral", "5") == 2  # no ledger of this run
    with pytest.raises(SystemExit):
        run.main(["amend-cap", "--out", str(out), "--provider", "anthropic", "--usd", "1"])
    assert (out / "books" / zb.LEDGER).read_bytes() == before

class BreaksOff(ReasoningStub):
    """A reasoning judge whose run is interrupted at its fourth call (Ctrl-C, not a cap stop;
    an error of a judge call is no judgement and stops nothing)."""

    def judge(self, system: str, content: str, schema: dict, *, timeout_s: float):
        """The stand-in's judgement, until the fourth call."""
        if self.sent == 3:
            raise KeyboardInterrupt
        return super().judge(system, content, schema, timeout_s=timeout_s)


def test_a_run_that_breaks_off_while_judging_keeps_every_finished_judge_s_judgements(
    tmp_path: Path, monkeypatch
) -> None:
    generator = _stand_ins(monkeypatch)
    out = tmp_path / "run"
    first = _judges()
    first["reasoning"]["neon"] = BreaksOff("stub/neon", "google", rejects="9109.00")
    monkeypatch.setattr(run, "_live", lambda args, config: (generator, first))
    with pytest.raises(KeyboardInterrupt):
        run.main(_command(out))
    kept = json.loads((out / "judgements.json").read_text(encoding="utf-8"))["r1"]
    assert sorted(kept["typed"]) == ["jev", "luna"] and sorted(kept["reasoning"]) == ["sol"]

    again = _judges()
    monkeypatch.setattr(run, "_live", lambda args, config: (generator, again))
    run.main(["run", "--resume", "--out", str(out)])

    # the finished judges are not asked again; the judge that broke off goes on, and its four
    # calls booked before the break (three answered, one open) are not sent a second time
    sent = {name: judge.requests for name, judge in again["typed"].items()} | {
        name: judge.sent for name, judge in again["reasoning"].items()
    }
    assert sent == {"luna": 0, "jev": 0, "sol": 0, "neon": 12 - 4}
    judged = json.loads((out / "judgements.json").read_text(encoding="utf-8"))["r1"]
    assert judged["typed"]["luna"] == kept["typed"]["luna"]
    assert judged["reasoning"]["neon"]["record"]["not_run"] == 4

def test_a_resume_from_another_folder_keeps_the_run_s_own_books(
    tmp_path: Path, monkeypatch
) -> None:
    generator = _stand_ins(monkeypatch)
    whole = tmp_path / "whole"
    assert run.main(_command(whole)) == 0
    sent_by_the_whole_run = generator.sent
    generator = _stand_ins(monkeypatch)
    first, other = tmp_path / "first", tmp_path / "other"
    first.mkdir()
    other.mkdir()
    monkeypatch.chdir(first)
    assert run.main(_command(Path("run"), "--books", "books", "--cap", "anthropic=0.12")) == 1
    out = first / "run"

    monkeypatch.chdir(other)  # the books were named relative to the first folder
    assert _amend(out, "anthropic", "0.50") == 0
    assert run.main(["run", "--resume", "--out", str(out)]) == 0

    assert generator.sent == sent_by_the_whole_run
    assert not (other / "books").exists()
    assert _settled(out, first / "books") == _settled(whole)


def test_a_judge_s_cap_stop_stops_the_judging_and_a_resume_as_it_is_judges_on(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    _stand_ins(monkeypatch)
    out = tmp_path / "run"

    assert run.main(_command(out, "--cap", "typesafe=0.001")) == 1

    stopped = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    judges = stopped["judges"]
    assert {n: j["stopped"] for n, j in judges.items()} == {
        "luna": None, "jev": "admission_budget", "sol": "not_run", "neon": "not_run"
    }  # fmt: skip
    assert judges["sol"]["calls"] == judges["neon"]["calls"] == 0
    assert stopped["cost"]["ledgers"]["z5-judge-ledger-gemini.jsonl"]["run_micro_usd"] == 0
    assert f"run --resume --as-is --out {out}" in capsys.readouterr().out

    # under the caps as they are: the judges whose caps allow it judge, jev stays stopped
    code = run.main(["run", "--resume", "--as-is", "--out", str(out)])

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert code == 1
    assert {n: j["stopped"] for n, j in summary["judges"].items()} == {
        "luna": None, "jev": "admission_budget", "sol": None, "neon": None
    }  # fmt: skip
    assert summary["judges"]["jev"]["calls"] == judges["jev"]["calls"]
    assert [summary["judges"][n]["calls"] for n in ("sol", "neon")] == [12, 12]


def test_a_resume_that_breaks_off_in_its_first_pass_keeps_the_second_pass_judgements(
    tmp_path: Path, monkeypatch
) -> None:
    _stand_ins(monkeypatch)
    out = tmp_path / "run"
    # the first pass fits typesafe's cap; jev's second pass does not
    assert run.main(_command(out, "--stability", "2", "--cap", "typesafe=0.0057")) == 1
    kept = json.loads((out / "judgements.json").read_text(encoding="utf-8"))["r2"]
    assert kept["typed"]["jev"]["record"]["stopped"] == "admission_budget"

    def breaks_off(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(run.zj, "run_judge", breaks_off)  # after the typed judges' checkpoints
    with pytest.raises(KeyboardInterrupt):
        run.main(["run", "--resume", "--out", str(out)])

    assert json.loads((out / "judgements.json").read_text(encoding="utf-8"))["r2"] == kept


def test_the_estimate_repeats_as_many_answers_as_the_run_s_reference_sample_holds(
    tmp_path: Path, capsys
) -> None:
    # 20 questions, 60 answers: the reference holds 20 by default and up to 60 when asked
    assert _bounded(questions=20, stability=60)["judged"] == 60 + 20
    assert _bounded(questions=20, stability=60, reference_size=60)["judged"] == 60 + 60
    with pytest.raises(ValueError, match="reference"):
        _bounded(reference_size=5)
    record = _record(tmp_path / "fragen.freeze.json", "primary", questions=20, families=5)
    command = ["estimate", "--freeze-record", str(record), "--stability", "60"]
    assert run.main(command) == 0
    assert "judge carbon gemini/gemini-4-carbon (gemini, reasoning): 80 calls" in (
        capsys.readouterr().out
    )
    assert run.main([*command, "--reference-size", "60"]) == 0
    assert "judge carbon gemini/gemini-4-carbon (gemini, reasoning): 120 calls" in (
        capsys.readouterr().out
    )


def _given(out: Path, questions: Path, record: Path | None) -> list[str]:
    """The command over a frozen set given as files, in place of the built-in set."""

    files = ["--questions", str(questions)]
    if record is not None:
        files += ["--freeze-record", str(record)]
    return [word for word in _command(out) if word != "--devset"] + files


def test_the_command_runs_a_frozen_set_given_as_files(tmp_path: Path, monkeypatch) -> None:
    _stand_ins(monkeypatch)
    world = dev.world()
    second = {
        **world.questions,
        "set_id": "second-synthetic-set",
        "questions": world.questions["questions"][:2],
    }
    questions, record = tmp_path / "set" / "questions.json", tmp_path / "set" / "freeze.json"
    questions.parent.mkdir()
    questions.write_text(json.dumps(second, ensure_ascii=False, indent=1), encoding="utf-8")
    zq.freeze(questions, record, now=NOW, families=world.families)
    out = tmp_path / "run"

    assert run.main(_given(out, questions, record)) == 0

    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["set"]["set_id"] == "second-synthetic-set"
    assert summary["matrix"] == {"cells": 6, "outcomes": {"answer": 6}, "stopped": None}
    assert summary["packet"]["answers"] == 6
    assert not (out / "questions.json").exists()  # the set stays where it was frozen


def test_the_command_refuses_a_given_set_it_cannot_run(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    questions, record, _ = _prepare(tmp_path / "dev", "dev")
    out = tmp_path / "run"

    assert run.main(_given(out, questions, None)) == 2
    assert "--freeze-record" in capsys.readouterr().out

    # a set of another tier needs the evaluation snapshot, which this command does not wire
    other, its_record, _ = _prepare(tmp_path / "retrospective", "retrospective")
    assert run.main(_given(out, other, its_record)) == 2
    assert "synthetic corpus" in capsys.readouterr().out

    questions.write_text(
        questions.read_text(encoding="utf-8").replace("9101.00", "9101.01"), encoding="utf-8"
    )
    assert run.main(_given(out, questions, record)) == 2
    assert "refused, nothing sent" in capsys.readouterr().out
    assert generator.requests == [] and not out.exists()


FOREIGN = "F-fremd-77"  # a family the synthetic world does not hold
PRIVATE = ("D1", "D2", FOREIGN, "F-dev-0", "2024-0", "9101.00", "Bewertung")


def _foreign_set(folder: Path) -> tuple[Path, Path]:
    """The synthetic set with its first question moved to a family of another world, frozen
    with that family: a stand-in for a set that is not of the synthetic corpus (issue #114)."""

    world = dev.world()
    first, *rest = world.questions["questions"]
    moved = {**world.questions, "questions": [{**first, "family_id": FOREIGN}, *rest]}
    questions, record = folder / "questions.json", folder / "questions.freeze.json"
    folder.mkdir(parents=True)
    questions.write_text(json.dumps(moved, ensure_ascii=False, indent=1), encoding="utf-8")
    known = {**world.families, FOREIGN: world.families["F-dev-01"]}
    zq.freeze(questions, record, now=NOW, families=known)
    return questions, record


def test_the_refusal_of_a_given_set_names_no_question_and_no_family(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    questions, record = _foreign_set(tmp_path / "set")
    out = tmp_path / "run"

    assert run.main(_given(out, questions, record)) == 2

    printed = capsys.readouterr().out
    assert "refused, nothing sent" in printed
    assert [word for word in PRIVATE if word in printed] == []
    assert generator.requests == [] and not out.exists()


def _record(path: Path, tier: str, **more) -> Path:
    """A freeze record written by hand: all a command may read before it admits a set."""

    record = {"format": zq.RECORD_FORMAT, "tier": tier, "questions_sha256": "0" * 64, **more}
    path.write_text(json.dumps(record), encoding="utf-8")
    return path


def test_a_set_that_is_not_dev_is_refused_from_its_freeze_record_alone(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    record = _record(tmp_path / "set.freeze.json", "primary")
    never_written = tmp_path / "set.json"  # the tier decides before the question file is opened

    assert run.main(_given(tmp_path / "run", never_written, record)) == 2

    printed = capsys.readouterr().out
    assert "a primary set" in printed and "synthetic corpus" in printed
    assert "cannot be read" not in printed
    assert generator.requests == []


def test_a_record_changed_to_dev_does_not_admit_a_set_of_another_tier(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    generator = _stand_ins(monkeypatch)
    questions, record, _ = _prepare(tmp_path / "set", "retrospective")
    edited = json.loads(record.read_text(encoding="utf-8")) | {"tier": "dev"}
    record.write_text(json.dumps(edited), encoding="utf-8")
    out = tmp_path / "run"

    assert run.main(_given(out, questions, record)) == 2

    assert "different tiers" in capsys.readouterr().out
    assert generator.requests == [] and not out.exists()


def test_the_command_refuses_a_folder_that_already_holds_something(
    tmp_path: Path, monkeypatch, capsys
) -> None:
    out = tmp_path / "run"
    out.mkdir()
    (out / "summary.json").write_text("{}", encoding="utf-8")
    generator = _stand_ins(monkeypatch)

    assert run.main(_command(out)) == 2

    assert "is not empty" in capsys.readouterr().out
    assert generator.sent == 0
    assert sorted(p.name for p in out.iterdir()) == ["summary.json"]


def test_the_report_command_refuses_a_reference_without_its_register(
    tmp_path: Path, capsys
) -> None:
    code = run.main(["report", "--out", str(tmp_path), "--reference", str(tmp_path / "r.json")])

    assert code == 2
    assert "together" in capsys.readouterr().out


INVENTED_JUDGES = {  # round prices, so every bound below can be worked out by hand
    "format": run.JUDGES_FORMAT,
    "currency": "USD",
    "reasoning": [
        {"name": "r1", "model": "openai/r-1", "family": "openai", "key": "OPENAI_API_KEY",
         "effort": "high", "max_output_tokens": 1_000, "input": "2", "output": "10"},
        {"name": "r2", "model": "gemini/r-2", "family": "google", "key": "GEMINI_API_KEY",
         "effort": "high", "max_output_tokens": 1_000, "input": "1", "output": "5"},
    ],
    "typed": [
        {"name": "t1", "route": "decisions", "model": "openai/t-1", "family": "openai",
         "key": "OPENAI_API_KEY", "input": "0.5"},
        {"name": "t2", "route": "systemone", "model": "typesafe/t-2", "family": "typesafe",
         "key": "TYPESAFE_API_KEY", "input": "0.25"},
    ],
}  # fmt: skip


CAPS = {"anthropic": Decimal("0.30"), "openai": Decimal("5"), "gemini": Decimal("0.10"),
        "typesafe": Decimal("1")}  # fmt: skip


def test_the_estimate_bounds_each_provider_by_its_ceilings_and_its_cap() -> None:
    result = run.estimate(
        INVENTED_JUDGES,
        questions=4,
        generator=FixedGenerator(
            devset_script, family="claude", prices=(Decimal("3"), Decimal("15"))
        ),
        settings=SETTINGS,
        judge_input_tokens=10_000,
        typed_requests=5,
        stability=2,
        caps=CAPS,
    )

    # 4 questions under A, B and C: 12 answers, 2 of them judged twice
    assert (result["answers"], result["judged"]) == (12, 14)
    # A 1, B 3 and C 3 calls per question, each at 2,000 x 3 + 500 x 15 = 13,500
    assert result["generator"] == {
        "provider": "anthropic",
        "model": dry.MODEL,
        "calls": 28,
        "per_call_micro_usd": 13_500,
        "ceiling_micro_usd": 378_000,
    }
    judges = result["judges"]
    # a reasoning call: 10,000 input at its price and 1,000 output at its price; one per answer
    assert judges["r1"] == {
        "provider": "openai", "model": "openai/r-1", "kind": "reasoning",
        "calls": 14, "per_call_micro_usd": 30_000, "ceiling_micro_usd": 420_000,
    }  # fmt: skip
    assert judges["r2"]["ceiling_micro_usd"] == 14 * 15_000
    # a typed request: 60,000 bytes of state plus 2,000 at the input price; 5 per answer
    assert judges["t1"] == {
        "provider": "openai", "model": "openai/t-1", "kind": "typed",
        "calls": 70, "per_call_micro_usd": 31_000, "ceiling_micro_usd": 2_170_000,
    }  # fmt: skip
    assert judges["t2"]["ceiling_micro_usd"] == 70 * 15_500
    providers = result["providers"]
    # the generator's ceiling is over its cap: the cap stops it first
    assert providers["anthropic"] == {
        "models": [dry.MODEL], "ceiling_micro_usd": 378_000, "conditional": False,
        "cap_micro_usd": 300_000, "bound_micro_usd": 300_000, "fits": False,
    }  # fmt: skip
    # a typed judge's ceiling rests on 5 requests per answer, so only the cap bounds it
    assert providers["openai"] == {
        "models": ["openai/r-1", "openai/t-1"], "ceiling_micro_usd": 420_000 + 2_170_000,
        "conditional": True, "cap_micro_usd": 5_000_000, "bound_micro_usd": 5_000_000,
        "fits": True,
    }  # fmt: skip
    assert providers["gemini"]["bound_micro_usd"] == 100_000  # its cap, below 210,000
    assert providers["typesafe"] == {
        "models": ["typesafe/t-2"], "ceiling_micro_usd": 1_085_000, "conditional": True,
        "cap_micro_usd": 1_000_000, "bound_micro_usd": 1_000_000, "fits": False,
    }  # fmt: skip
    assert list(providers) == ["anthropic", "openai", "gemini", "typesafe"]
    assert result["total_micro_usd"] == 300_000 + 5_000_000 + 100_000 + 1_000_000


def test_a_ceiling_below_its_cap_is_the_bound_of_a_provider_without_a_typed_judge() -> None:
    result = _bounded(caps={**CAPS, "anthropic": Decimal("1"), "gemini": Decimal("1")})

    assert result["providers"]["anthropic"]["bound_micro_usd"] == 378_000
    assert result["providers"]["anthropic"]["fits"] is True
    assert result["providers"]["gemini"]["bound_micro_usd"] == 12 * 15_000


def test_the_estimate_refuses_a_provider_without_a_cap() -> None:
    with pytest.raises(ValueError, match="no cap for typesafe"):
        _bounded(caps={p: usd for p, usd in CAPS.items() if p != "typesafe"})


def test_the_estimate_command_reads_the_question_count_from_the_freeze_record_alone(
    tmp_path: Path, capsys
) -> None:
    record = _record(tmp_path / "fragen.freeze.json", "primary", questions=20, families=5)
    never_written = tmp_path / "fragen.json"  # the estimate never opens the question file

    code = run.main(["estimate", "--freeze-record", str(record)])

    printed = capsys.readouterr().out
    assert code == 0 and not never_written.exists()
    assert "20 questions under A, B and C: 60 answers" in printed
    for model in ("openai/gpt-6.2-astra", "gemini/gemini-4-carbon", "openai/gpt-6-luna",
                  "typesafe/jev-1.14.0"):  # fmt: skip
        assert model in printed
    line = {
        provider: next(row for row in printed.splitlines() if row.startswith(f"{provider} ("))
        for provider in ("anthropic", "openai", "gemini", "typesafe")
    }
    # the protected run's judges and Erhan's caps
    assumed = "if a typed judge sends at most 40 requests per answer"
    reached = "the cap is reached before every call fits at its ceiling"
    assert line["anthropic"].endswith(f"; cap USD 80; at most USD 80; {reached}")
    # astra 60 x (80,000 x 8 + 32,000 x 40) = 115.20, luna 60 x 40 x 62,000 x 0.10 = 14.88
    assert line["openai"] == (
        "openai (openai/gpt-6.2-astra, openai/gpt-6-luna): ceiling USD 130.08, "
        f"{assumed}; cap USD 120; at most USD 120 whatever it sends; {reached}"
    )
    assert line["gemini"] == (  # 60 x (80,000 x 4 + 32,000 x 20)
        f"gemini (gemini/gemini-4-carbon): ceiling USD 57.6; cap USD 45; at most USD 45; {reached}"
    )
    assert line["typesafe"] == (
        f"typesafe (typesafe/jev-1.14.0): ceiling USD 6.2496, {assumed}; cap USD 4.5; at most "
        f"USD 4.5 whatever it sends; {reached}"
    )
    assert "total: at most USD 249.5, whatever a typed judge sends\n" in printed
    raised = run.main(["estimate", "--freeze-record", str(record), "--cap", "anthropic=130"])
    assert raised == 0 and "cap USD 130; at most USD 121.03" in capsys.readouterr().out


def test_the_estimate_command_refuses_a_file_that_is_no_freeze_record(
    tmp_path: Path, capsys
) -> None:
    other = tmp_path / "anderes.json"
    other.write_text("{}", encoding="utf-8")

    code = run.main(["estimate", "--freeze-record", str(other)])

    assert code == 2
    assert "refused" in capsys.readouterr().out


def _bounded(**given):
    options = {
        "questions": 4,
        "generator": FixedGenerator(
            devset_script, family="claude", prices=(Decimal("3"), Decimal("15"))
        ),
        "settings": SETTINGS,
        "judge_input_tokens": 10_000,
        "typed_requests": 5,
        "stability": 0,
        "caps": CAPS,
    }
    return run.estimate(INVENTED_JUDGES, **{**options, **given})


def test_the_estimate_repeats_no_more_answers_than_the_reference_sample_holds() -> None:
    # the run judges again the first answers of the reference sample: of 12, all 12 at most
    assert _bounded(stability=30)["judged"] == 12 + 12
    assert _bounded(stability=3)["judged"] == 12 + 3


def test_the_estimate_refuses_a_count_the_run_cannot_have() -> None:
    with pytest.raises(ValueError, match="stability"):
        _bounded(stability=-1)
    with pytest.raises(ValueError, match="typed"):
        _bounded(typed_requests=0)  # every answer is asked at least whether it abstains
