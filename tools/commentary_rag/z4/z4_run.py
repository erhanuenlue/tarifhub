"""The Z4 run command: the frozen questions under A, B and C with a live generator, every
accepted answer scored by four judges, in two stages that keep the human reference blind.

``run`` (stage one) runs the matrix (``z4_runner``), packs the answers of every question that
was answered under all three variants into the blind packet (``z5_packets``) and lets the typed
judges (``z5_typed``) and then the reasoning judges (``z5_judge``) score every answer of it. With
``stability`` the first answers of the reference sample are judged a second time, in cells of
their own. Everything a judge returned is written to ``judgements.json`` in the local run
folder. The summary it returns (``summary.json``) holds counts and cost only: no verdict and no
variant, because the person who rates the reference sample must see neither first.

``report`` (stage two) turns the judgements into the Z4 scores per variant (``z4_scoring``),
the agreement between every two judges and how stable each judge was; with the registered
reference file, each judge's agreement with that reference (``z5_packets.evaluate``). Only a
``dev`` set is reported without a reference (``ReferenceMissing``).

Spending: the generator books into ``z4-ledger.jsonl`` and the judges into
``z5-judge-ledger.jsonl``, each against its own pot; a call that does not fit is refused before
it is sent, and the run goes on with what it has. The cost in the summary is what both ledgers
hold (settled calls at their cost, open reservations at their ceiling), with the judges' cost
by LiteLLM beside the cost by the recorded prices (``judges.json``).

Tracing: the whole of stage one is one trace, its root span named by the run ID
(``analyst_trace``, ADR-030); spans hold IDs, models, counts and stop reasons, never text or cost.

The command line wires the live clients for the synthetic development set (``z4_devset``):

    python3 tools/commentary_rag/z4/z4_run.py run --devset --out <empty folder outside the
        repository> --pot-usd 1.15 --judge-pot-usd 0.80 --effort medium
    python3 tools/commentary_rag/z4/z4_run.py report --out <that folder>

A protected run needs the evaluation snapshot as its ``snapshot``; this command does not build
or read it.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import secrets
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import generation
import z4_books as zb
import z4_devset as dev
import z4_live as zl
import z4_questions as zq
import z4_runner as zr
import z4_scoring as zs
import z5_judge as zj
import z5_packets as zp
import z5_reasoning as zre
import z5_typed as zt

FORMAT = "tarifhub-z4-run/1"
REPORT_FORMAT = "tarifhub-z4-report/1"
JUDGES_FORMAT = "tarifhub-z5-judges/1"
JUDGES = Path(__file__).with_name("judges.json")
GENERATOR_KEY = "ANTHROPIC_API_KEY"
LITELLM = "litellm==1.112.2"
ROUTES = {"decisions": zt.DecisionsJudge, "systemone": zt.SystemOneJudge}
COUNTED = (*zp.VERDICT_CODES, zs.REVIEW, zs.NONE)


class ReferenceMissing(ValueError):
    """A set that is not ``dev`` is reported only against its registered human reference."""


def prepare_devset(out: Path, *, now: str) -> tuple[Path, Path, dev.World]:
    """Write the synthetic development set into ``out`` and freeze it there."""

    out = zq.require_local(Path(out))
    out.mkdir(parents=True, exist_ok=True)
    world = dev.world()
    questions, record = out / "questions.json", out / "questions.freeze.json"
    questions.write_text(
        json.dumps(world.questions, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    zq.freeze(questions, record, now=now, families=world.families)
    return questions, record, world


def run(  # noqa: PLR0913 - one run's questions, snapshot, models, pots and folder
    questions: Path,
    freeze_record: Path,
    *,
    snapshot: zr.Snapshot,
    generator: zr.Generator,
    extractor: zr.Extractor,
    typed: Mapping[str, zt.TypedJudge],
    reasoning: Mapping[str, zj.Judge],
    books: zb.Books,
    judge_books: zb.Books,
    out: Path,
    seed: str,
    now: str,
    run_id: str,
    families: Mapping[str, Mapping] | None = None,
    settings: zr.Settings | None = None,
    min_answers: int = zp.MIN_ANSWERS,
    reference_size: int | None = None,
    stability: int = 0,
    judge_input_tokens: int = 80_000,
) -> dict:
    """Stage one: answer, pack and judge; return the summary of counts and cost.

    ``families`` is for a synthetic world only. ``judge_input_tokens`` is the most input one
    reasoning call may carry (each call is admitted at that size's ceiling).
    """

    out = zq.require_local(Path(out))
    out.mkdir(parents=True, exist_ok=True)
    with analyst_trace.span("z4.run", "CHAIN", **{"tarifhub.run_id": run_id}):
        matrix = zr.run_matrix(
            questions,
            freeze_record,
            generator=generator,
            snapshot=snapshot,
            books=books,
            out=out / "matrix",
            extractor=extractor,
            settings=settings,
            run_id=run_id,
            families=families,
        )
        frozen = zq.load_frozen(questions, freeze_record, families)
        outcomes = Counter(r["outcome"] for r in matrix["records"])
        summary = {
            "format": FORMAT,
            "run_id": run_id,
            "created_at": now,
            "set": {
                "set_id": frozen.set_id,
                "tier": frozen.tier,
                "questions_sha256": frozen.sha256,
            },
            "generator": {"family": generator.family, "model": generator.model},
            "matrix": {
                "cells": len(matrix["records"]),
                "outcomes": dict(sorted(outcomes.items())),
                "stopped": matrix["stopped"],
            },
            "packet": None,
            "judges": {},
            "stability": None,
        }
        answered = {
            (r["question_id"], r["variant"])
            for r in matrix["records"]
            if r["outcome"] == "answer" and r["repetition"] == 1
        }
        complete = [
            q.question_id
            for q in frozen.questions
            if all((q.question_id, variant) in answered for variant in zr.VARIANTS)
        ]
        judgements: dict = {"r1": None, "r2": None}
        if len(complete) * len(zr.VARIANTS) >= min_answers:
            packet, key = zp.build_packet(
                frozen,
                zp.read_jsonl(out / "matrix" / "answers.jsonl"),
                matrix["records"],
                snapshot.passages,
                question_ids=complete,
                seed=seed,
                created_at=now,
                min_answers=min_answers,
                reference_size=reference_size,
            )
            written = zp.write_packet(packet, key, out / "paket", out / "key.json")
            summary["packet"] = {
                "sha256": written["sha256"],
                "answers": len(packet["items"]),
                "questions": complete,
                "left_out": [
                    q.question_id for q in frozen.questions if q.question_id not in complete
                ],
                "reference": packet["reference"],
            }

            def judge(repeat: int, answer_ids: Sequence[str] | None) -> dict:
                return _judge(
                    packet,
                    written["packet"],
                    typed,
                    reasoning,
                    family=generator.family,
                    editions=sorted({p["edition"] for p in snapshot.passages.values()}),
                    books=judge_books,
                    run_id=run_id,
                    calls=out / "judge-calls",
                    input_cap=judge_input_tokens,
                    repeat=repeat,
                    answer_ids=answer_ids,
                )

            judgements["r1"] = judge(1, None)
            summary["judges"] = {
                name: {
                    "kind": kind,
                    "family": judges[name].family,
                    "model": judges[name].model,
                    **_spent(result),
                    "no_judgement": result["record"]["no_judgement"],
                    "stopped": result["record"]["stopped"],
                }
                for kind, judges in (("typed", typed), ("reasoning", reasoning))
                for name, result in judgements["r1"][kind].items()
            }
            if stability:
                again = packet["reference"][:stability]
                judgements["r2"] = judge(2, again)
                summary["stability"] = {
                    "answers": again,
                    "judges": {
                        name: _spent(result)
                        for kind in ("typed", "reasoning")
                        for name, result in judgements["r2"][kind].items()
                    },
                }
        spent = [_committed(books), _committed(judge_books)]
        summary["cost"] = {
            "generator_micro_usd": spent[0],
            "judges_micro_usd": spent[1],
            "total_micro_usd": sum(spent),
            "pots_micro_usd": {
                "generator": books.limit_micro,
                "judges": judge_books.limit_micro,
            },
            "litellm_cross_check": _cross_check(judgements),
        }
    _write(out / "judgements.json", judgements)
    _write(out / "summary.json", summary)
    return summary


def report(
    out: Path, *, reference: Path | None = None, register: Path | None = None
) -> dict:
    """Stage two: the scores per variant, the judges against each other and, with the
    registered reference file, against the human reference. Writes ``report.json``."""

    out = Path(out)
    if (reference is None) != (register is None):
        raise ValueError("a reference file is read together with its register")
    summary = _read(out / "summary.json")
    if summary["packet"] is None:
        raise ValueError("this run has no packet: nothing was judged")
    packet_path = out / "paket" / "paket.json"
    packet = _read(packet_path)
    if reference is None and packet["tier"] != "dev":
        raise ReferenceMissing(
            f"a {packet['tier']} set is reported only against its registered reference"
        )
    judgements = _read(out / "judgements.json")
    items = packet["items"]
    answers = [item["answer_id"] for item in items]
    scored = {
        name: _score(items, result["judgements"])
        for name, result in judgements["r1"]["typed"].items()
    }
    verdicts = {
        **{name: _typed_verdicts(rows) for name, rows in scored.items()},
        **{
            name: _overall(result["judgements"], answers)
            for name, result in judgements["r1"]["reasoning"].items()
        },
    }
    scores = {name: {aid: rows[aid]["score"] for aid in answers} for name, rows in scored.items()}
    if reference is None:
        evaluation = {
            "packet_sha256": summary["packet"]["sha256"],
            "reference": {"labels": {}},
            "judges": {name: {} for name in verdicts},
            "inter_judge": zp.inter_judge(verdicts, answers),
            "verdicts": {
                name: {aid: given[aid] or zs.NONE for aid in answers}
                for name, given in verdicts.items()
            },
        }
    else:
        evaluation = zp.evaluate(
            packet_path, reference, register, judges=verdicts, scores=scores
        )
    key = _read(out / "key.json")
    variant_of = {entry["answer_id"]: entry["variant"] for entry in key["items"]}
    counted = zp.unblind(evaluation, out / "key.json")
    result = {
        "format": REPORT_FORMAT,
        "run_id": summary["run_id"],
        "set": summary["set"],
        "generator": summary["generator"],
        "packet_sha256": summary["packet"]["sha256"],
        "reference": None
        if reference is None
        else {k: evaluation["reference"][k] for k in ("rater", "n")},
        "judges": {
            name: {
                "kind": summary["judges"][name]["kind"],
                "model": summary["judges"][name]["model"],
                **evaluation["judges"][name],
            }
            for name in sorted(verdicts)
        },
        "inter_judge": evaluation["inter_judge"],
        "variants": {
            variant: {
                "answers": sum(v == variant for v in variant_of.values()),
                "reference": None if reference is None else counted[variant]["reference"],
                "verdicts": counted[variant]["judges"],
                "typed": {
                    name: zs.summarise(rows, variant_of)[variant]
                    for name, rows in scored.items()
                },
            }
            for variant in sorted(counted)
        },
        "stability": _stability(items, judgements, scored, verdicts),
        "cost": summary["cost"],
    }
    _write(out / "report.json", result)
    return result


def load_judges(path: Path = JUDGES) -> dict:
    """The recorded judges: model IDs, effort, output allowance and dated prices."""

    config = _read(path)
    if config.get("format") != JUDGES_FORMAT or config.get("currency") != "USD":
        raise ValueError(f"{Path(path).name} is not a judges file in USD")
    return config


def live_judges(litellm, config: Mapping, *, version: str) -> dict:
    """The four judges over LiteLLM's ``completion``, ``decisions`` and ``systemone``."""

    zt.litellm_version(version)
    return {
        "typed": {
            j["name"]: ROUTES[j["route"]](
                getattr(litellm, j["route"]), model=j["model"], input_usd=j["input"]
            )
            for j in config["typed"]
        },
        "reasoning": {
            j["name"]: zre.ReasoningJudge(
                litellm.completion,
                model=j["model"],
                family=j["family"],
                input_usd=j["input"],
                output_usd=j["output"],
                effort=j["effort"],
                max_output_tokens=j["max_output_tokens"],
            )
            for j in config["reasoning"]
        },
    }


def _judge(  # noqa: PLR0913 - one judging pass over the packet
    packet: Mapping,
    packet_path: Path,
    typed: Mapping[str, zt.TypedJudge],
    reasoning: Mapping[str, zj.Judge],
    *,
    family: str,
    editions: Sequence[str],
    books: zb.Books,
    run_id: str,
    calls: Path,
    input_cap: int,
    repeat: int,
    answer_ids: Sequence[str] | None,
) -> dict:
    """Every judge over the packet's answers (or the chosen ones): the cheap typed judges
    first, so a pot that runs out stops the dearest judge last."""

    chosen = [
        item
        for item in packet["items"]
        if answer_ids is None or item["answer_id"] in answer_ids
    ]
    return {
        "typed": {
            name: zt.run_typed(
                chosen,
                judge,
                editions=editions,
                generator_family=family,
                books=books,
                run_id=run_id,
                repeat=repeat,
                calls=calls,
            )
            for name, judge in typed.items()
        },
        "reasoning": {
            name: zj.run_judge(
                packet_path,
                judge,
                generator_family=family,
                books=books,
                run_id=run_id,
                max_input_tokens=input_cap,
                repeat=repeat,
                answer_ids=answer_ids,
            )
            for name, judge in reasoning.items()
        },
    }


def _spent(result: Mapping) -> dict:
    calls = result["record"]["calls"]
    return {"calls": len(calls), "cost_micro_usd": sum(c["cost_micro_usd"] for c in calls)}


def _committed(books: zb.Books) -> int:
    with books.session() as session:
        return session.committed()


def _cross_check(judgements: Mapping) -> dict:
    """The judges' calls priced twice: by the recorded prices and by LiteLLM's cost tracking."""

    calls = [
        call
        for stage in judgements.values()
        if stage
        for group in stage.values()
        for result in group.values()
        for call in result["record"]["calls"]
    ]

    def reading(call: Mapping, name: str) -> int | None:
        return call[name] if name in call else (call.get("usage") or {}).get(name)

    table = [reading(call, "price_table_micro_usd") for call in calls]
    reported = [reading(call, "litellm_cost_micro_usd") for call in calls]
    return {
        "calls": len(calls),
        "price_table_micro_usd": sum(v for v in table if v is not None),
        "litellm_micro_usd": sum(v for v in reported if v is not None),
        "calls_without_litellm_cost": sum(v is None for v in reported),
    }


def _score(items: Sequence[Mapping], rows: Sequence[Mapping]) -> dict[str, dict]:
    """One typed judge's scores; a question without a required statement expects an abstention."""

    expected = {item["answer_id"]: not item["required_statements"] for item in items}
    return zs.score(items, rows, abstention_expected=expected)


def _typed_verdicts(scored: Mapping[str, Mapping]) -> dict[str, str | None]:
    return {
        aid: None if row["verdict"] == zs.NONE else row["verdict"]
        for aid, row in scored.items()
    }


def _overall(judged: Mapping[str, Mapping | None], answers: Sequence[str]) -> dict:
    return {aid: (judged.get(aid) or {}).get("overall") for aid in answers}


def _stability(
    items: Sequence[Mapping], judgements: Mapping, scored: Mapping, verdicts: Mapping
) -> dict | None:
    """Per judge, how many repeated answers kept their verdict; for a typed judge also how
    many single judgements kept their band and the largest shift of a probability."""

    second = judgements["r2"]
    if second is None:
        return None
    out = {}
    for name, result in second["typed"].items():
        again = [item for item in items if item["answer_id"] in _answer_ids(result)]
        rescored = _typed_verdicts(_score(again, result["judgements"]))
        first = {row["key"]: row for row in judgements["r1"]["typed"][name]["judgements"]}
        pairs = [(first[row["key"]], row) for row in result["judgements"]]
        shifts = [
            abs(a["probability"] - b["probability"])
            for a, b in pairs
            if a["probability"] is not None and b["probability"] is not None
        ]
        out[name] = {
            "answers": len(rescored),
            "same_verdict": sum(
                verdicts[name][aid] is not None and verdicts[name][aid] == verdict
                for aid, verdict in rescored.items()
            ),
            "questions": len(pairs),
            "same_judgement": sum(a["verdict"] == b["verdict"] for a, b in pairs),
            "largest_shift": max(shifts) if shifts else None,
        }
    for name, result in second["reasoning"].items():
        again = _overall(result["judgements"], list(result["judgements"]))
        out[name] = {
            "answers": len(again),
            "same_verdict": sum(
                verdict is not None and verdicts[name][aid] == verdict
                for aid, verdict in again.items()
            ),
        }
    return out


def _answer_ids(result: Mapping) -> set[str]:
    return {row["answer_id"] for row in result["judgements"]}


def _read(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _write(path: Path, data: Mapping) -> None:
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def _live(args: argparse.Namespace, config: Mapping) -> tuple[zr.Generator, dict]:
    """The Claude generator and the four judges, each over its provider's client."""

    import httpx  # noqa: PLC0415 - only a live run needs the clients
    import litellm  # noqa: PLC0415

    transport: httpx.BaseTransport = httpx.HTTPTransport()
    if analyst_trace.tracer() is not None:
        transport = analyst_trace.TracingTransport(transport)
    settings = generation.Config(effort=args.effort)
    client = generation.client(
        os.environ[GENERATOR_KEY],
        settings,
        workspace_id=os.environ.get("ANTHROPIC_WORKSPACE_ID"),
        http_client=httpx.Client(transport=transport, timeout=settings.timeout_s),
    )
    judges = live_judges(litellm, config, version=importlib.metadata.version("litellm"))
    return zl.ClaudeGenerator(client, effort=args.effort), judges


def _run_command(args: argparse.Namespace) -> int:
    config = load_judges()
    needed = {GENERATOR_KEY} | {
        j["key"] for group in ("typed", "reasoning") for j in config[group]
    }
    missing = sorted(name for name in needed if not os.environ.get(name))
    if missing:
        print(f"refused, nothing sent: not set: {', '.join(missing)}")
        return 2
    out = zq.require_local(args.out)
    if out.exists() and any(out.iterdir()):
        print(f"refused, nothing sent: {out} is not empty")
        return 2
    try:
        generator, judges = _live(args, config)
    except ImportError as error:
        print(
            f"refused, nothing sent: {error.name} is not installed; run with the ingestion "
            f"extras ai and trace and --with '{LITELLM}'"
        )
        return 2
    now = zr._now()
    questions, record, world = prepare_devset(out, now=now)
    folder = args.books or out / "books"
    summary = run(
        questions,
        record,
        snapshot=world.snapshot,
        families=world.families,
        generator=generator,
        extractor=zl.PassageExtractor(zl.regex_backend, model="z3-regex"),
        books=zb.Books(zb.LEDGER, limit_usd=Decimal(args.pot_usd), folder=folder),
        judge_books=zb.Books(
            zb.JUDGE_LEDGER, limit_usd=Decimal(args.judge_pot_usd), folder=folder
        ),
        out=out,
        seed=args.seed,
        now=now,
        run_id=f"z4-{zr._stamp()}-{secrets.token_hex(3)}",
        settings=zr.Settings(
            max_input_tokens=args.max_input_tokens,
            decoding=zr.Decoding(
                temperature=None,
                seed=None,
                max_output_tokens=args.max_output_tokens,
                pinned=(("effort", args.effort), ("thinking", "adaptive")),
            ),
        ),
        min_answers=zp.REFERENCE_MIN,
        stability=args.stability,
        judge_input_tokens=args.judge_input_tokens,
        **judges,
    )
    _print_summary(summary, out)
    return 0 if summary["packet"] and summary["matrix"]["stopped"] is None else 1


def _print_summary(summary: Mapping, out: Path) -> None:
    matrix, cost = summary["matrix"], summary["cost"]
    print(f"run {summary['run_id']}: {matrix['cells']} cells {matrix['outcomes']}")
    if matrix["stopped"]:
        print(f"the matrix stopped: {matrix['stopped']}")
    if summary["packet"] is None:
        print("no packet: too few questions were answered under A, B and C")
    for name, judge in summary["judges"].items():
        print(
            f"judge {name} ({judge['model']}): {judge['calls']} calls, "
            f"{judge['no_judgement']} without a judgement, USD "
            f"{zb.usd(judge['cost_micro_usd'])}"
            + (f", stopped: {judge['stopped']}" if judge["stopped"] else "")
        )
    pots = cost["pots_micro_usd"]
    print(
        f"cost: generator USD {zb.usd(cost['generator_micro_usd'])} of "
        f"{zb.usd(pots['generator'])}, judges USD {zb.usd(cost['judges_micro_usd'])} of "
        f"{zb.usd(pots['judges'])}, total USD {zb.usd(cost['total_micro_usd'])}"
    )
    print(f"written to {out}; next: z4_run.py report --out {out}")


def _report_command(args: argparse.Namespace) -> int:
    if (args.reference is None) != (args.register is None):
        print("refused: give --reference and --register together")
        return 2
    try:
        result = report(args.out, reference=args.reference, register=args.register)
    except ReferenceMissing as missing:
        print(f"refused: {missing}")
        return 2
    except zp.RatingChanged as changed:
        print(f"refused: {changed}")
        return 3
    for variant, row in result["variants"].items():
        print(f"variant {variant}: {row['answers']} answers")
        for name, counts in row["verdicts"].items():
            print(f"  {name}: {counts}")
    for pair in result["inter_judge"]:
        print(f"{' / '.join(pair['judges'])}: kappa {pair['kappa']}, raw {pair['raw_agreement']}")
    print(f"written to {Path(args.out) / 'report.json'}")
    return 0


def main(argv: list[str] | None = None) -> int:
    """``run`` the synthetic development set live, or ``report`` a finished run.

    Exit 2 when the command is refused before anything is sent, 1 when the run stopped early.
    """

    parser = argparse.ArgumentParser(description="Z4: answer, judge and report.")
    sub = parser.add_subparsers(dest="command", required=True)
    live = sub.add_parser("run", help="answer under A, B and C and let the judges score")
    live.add_argument(
        "--devset",
        action="store_true",
        required=True,
        help="the synthetic development set (the only set this command wires)",
    )
    live.add_argument("--out", type=Path, required=True, help="an empty local folder")
    live.add_argument("--pot-usd", required=True, help="the generator's pot")
    live.add_argument("--judge-pot-usd", required=True, help="the judges' pot")
    live.add_argument("--effort", required=True, help="the generator's effort")
    live.add_argument("--max-input-tokens", type=int, default=zr.Settings().max_input_tokens)
    live.add_argument(
        "--max-output-tokens", type=int, default=zr.Decoding().max_output_tokens
    )
    live.add_argument("--judge-input-tokens", type=int, default=80_000)
    live.add_argument("--stability", type=int, default=0, help="answers judged twice")
    live.add_argument("--seed", default="z4-devset")
    live.add_argument("--books", type=Path, default=None, help="default: <out>/books")
    told = sub.add_parser("report", help="scores per variant and the judges' agreement")
    told.add_argument("--out", type=Path, required=True, help="a finished run's folder")
    told.add_argument("--reference", type=Path, default=None)
    told.add_argument("--register", type=Path, default=None)
    args = parser.parse_args(argv)
    return _run_command(args) if args.command == "run" else _report_command(args)


if __name__ == "__main__":
    raise SystemExit(main())
