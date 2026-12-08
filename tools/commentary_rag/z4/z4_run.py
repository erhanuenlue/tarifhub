"""The Z4 run command: the frozen questions under A, B and C with a live generator, every
accepted answer scored by four judges, in two stages that keep the human reference blind.

``run`` (stage one) runs the matrix (``z4_runner``), packs every accepted answer into the blind
packet (``z5_packets``), also where another variant failed on the question, and lets the typed
judges (``z5_typed``) and then the reasoning judges (``z5_judge``) score every answer of it. With
``stability`` the first answers of the reference sample are judged a second time, in cells of
their own. Everything a judge returned is written to ``judgements.json`` in the local run
folder. The summary it returns (``summary.json``) holds counts and cost only: no verdict and no
variant, because the person who rates the reference sample must see neither first.

``report`` (stage two) turns the judgements into the Z4 scores per variant (``z4_scoring``),
the agreement between every two judges and how stable each judge was; with the registered
reference file, each judge's agreement with that reference (``z5_packets.evaluate``). Per
variant it gives the outcome of every cell and the scores of all its answers, and under
``paired`` the same over the questions every variant answered, which is the view that compares
the variants. Only a ``dev`` set is reported without a reference (``ReferenceMissing``), and a
run reported without one takes no reference afterwards (``AlreadyUnblinded``).

Spending: the generator books into ``z4-ledger.jsonl`` and the judges into
``z5-judge-ledger.jsonl``, each against its own pot; a call that does not fit is refused before
it is sent, and the run goes on with what it has. The cost in the summary is what this run
booked under its run ID (settled calls at their cost, open reservations at their ceiling); what
the ledgers hold in all, earlier runs included, stands beside it. The judges' cost by LiteLLM
stands beside the cost by the recorded prices (``judges.json``).

Tracing: the whole of stage one is one trace, its root span named by the run ID
(``analyst_trace``, ADR-030); spans hold IDs, models, counts and stop reasons, never text or cost.

The command line wires the live clients over the synthetic corpus (``z4_devset``), for the
built-in development set or for a frozen ``dev`` set given as files:

    python3 tools/commentary_rag/z4/z4_run.py run --devset --out <empty folder outside the
        repository> --pot-usd 1.15 --judge-pot-usd 0.80 --effort medium
    python3 tools/commentary_rag/z4/z4_run.py run --questions <set.json> --freeze-record
        <set.freeze.json> --out ... (the same options)
    python3 tools/commentary_rag/z4/z4_run.py report --out <that folder>

A protected run needs the evaluation snapshot as its ``snapshot``; this command does not build
or read it, and it refuses a set that is not ``dev``.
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

FORMAT = "tarifhub-z4-run/2"
REPORT_FORMAT = "tarifhub-z4-report/2"
JUDGES_FORMAT = "tarifhub-z5-judges/1"
JUDGES = Path(__file__).with_name("judges.json")
GENERATOR_KEY = "ANTHROPIC_API_KEY"
LITELLM = "litellm==1.112.2"
ROUTES = {"decisions": zt.DecisionsJudge, "systemone": zt.SystemOneJudge}
COUNTED = (*zp.VERDICT_CODES, zs.REVIEW, zs.NONE)


class ReferenceMissing(ValueError):
    """A set that is not ``dev`` is reported only against its registered human reference."""


class AlreadyUnblinded(ValueError):
    """The run was reported without a reference: its verdicts per variant are known, so a
    reference added now was not given blind and is not measured against the judges."""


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
        # every accepted answer is judged, also where another variant failed on the question;
        # ``complete`` names the questions the variants can be compared on
        held = {
            q.question_id: [v for v in zr.VARIANTS if (q.question_id, v) in answered]
            for q in frozen.questions
        }
        judgements: dict = {"r1": None, "r2": None}
        if len(answered) >= min_answers:
            packet, key = zp.build_packet(
                frozen,
                zp.read_jsonl(out / "matrix" / "answers.jsonl"),
                matrix["records"],
                snapshot.passages,
                question_ids=[qid for qid, variants in held.items() if variants],
                seed=seed,
                created_at=now,
                min_answers=min_answers,
                reference_size=reference_size,
                partial=True,
            )
            written = zp.write_packet(packet, key, out / "paket", out / "key.json")
            summary["packet"] = {
                "sha256": written["sha256"],
                "answers": len(packet["items"]),
                "questions": [qid for qid, variants in held.items() if variants],
                "complete": [
                    qid for qid, variants in held.items() if len(variants) == len(zr.VARIANTS)
                ],
                "left_out": [qid for qid, variants in held.items() if not variants],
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
                        name: {
                            **_spent(result),
                            "no_judgement": result["record"]["no_judgement"],
                            "stopped": result["record"]["stopped"],
                        }
                        for kind in ("typed", "reasoning")
                        for name, result in judgements["r2"][kind].items()
                    },
                }
        spent = [_spent_by(books, run_id), _spent_by(judge_books, run_id)]
        summary["cost"] = {
            "generator_micro_usd": spent[0],
            "judges_micro_usd": spent[1],
            "total_micro_usd": sum(spent),
            "pots_micro_usd": {
                "generator": books.limit_micro,
                "judges": judge_books.limit_micro,
            },
            "ledgers_micro_usd": {
                "generator": _committed(books),
                "judges": _committed(judge_books),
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
    earlier = out / "report.json"
    if reference is not None and earlier.exists() and _read(earlier)["reference"] is None:
        raise AlreadyUnblinded(
            "this run was already reported without a reference: a reference is registered "
            "before the first report"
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
    cells = Counter(
        (record["variant"], record["outcome"])
        for record in zp.read_jsonl(out / "matrix" / "records.jsonl")
    )
    # a summary of format 1 packed complete questions only, under ``questions``
    complete = set(summary["packet"].get("complete", summary["packet"]["questions"]))
    paired = {
        entry["answer_id"]: entry["variant"]
        for entry in key["items"]
        if entry["question_id"] in complete
    }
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
                "cells": {
                    outcome: n for (v, outcome), n in sorted(cells.items()) if v == variant
                },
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
        "paired": {
            "questions": len(complete),
            "variants": {
                variant: _over(
                    [aid for aid, v in paired.items() if v == variant],
                    evaluation["verdicts"],
                    scored,
                )
                for variant in sorted(set(paired.values()))
            },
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
    """Everything the ledger holds against its pot, earlier runs included."""
    with books.session() as session:
        return session.committed()


def _spent_by(books: zb.Books, run_id: str) -> int:
    """What this run booked: its settled calls at their cost, its open reservations in full.

    A ledger shared with earlier runs counts them toward admission (``_committed``), never
    toward this run's cost.
    """

    events = zb.read(books.path)
    held = {
        e["call_id"]: e["reserved_micro_usd"]
        for e in events
        if e["event"] == "reserve" and e["run_id"] == run_id
    }
    cost = 0
    for event in events:
        if event["event"] in ("settle", "release") and event["call_id"] in held:
            del held[event["call_id"]]
            cost += event["cost_micro_usd"] if event["event"] == "settle" else 0
    return cost + sum(held.values())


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


def _over(answer_ids: Sequence[str], verdicts: Mapping, scored: Mapping) -> dict:
    """One variant over the given answers: every judge's verdicts counted and the typed
    judges' scores (the answers of the questions every variant answered)."""

    one = dict.fromkeys(answer_ids, "")
    return {
        "answers": len(answer_ids),
        "verdicts": {
            name: {code: sum(given[aid] == code for aid in answer_ids) for code in COUNTED}
            for name, given in verdicts.items()
        },
        "typed": {
            name: zs.summarise({aid: rows[aid] for aid in answer_ids}, one)[""]
            for name, rows in scored.items()
        },
    }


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
    """Per judge, how many repeated answers kept their verdict.

    For a typed judge also its single judgements: ``questions`` asked again, ``compared`` where
    both passes gave a judgement, ``same_judgement`` where band and chosen option are both the
    same, and the largest shift of any one probability (of every option of a choice).
    """

    second = judgements["r2"]
    if second is None:
        return None
    out = {}
    for name, result in second["typed"].items():
        again = [item for item in items if item["answer_id"] in _answer_ids(result)]
        rescored = _typed_verdicts(_score(again, result["judgements"]))
        first = {row["key"]: row for row in judgements["r1"]["typed"][name]["judgements"]}
        pairs = [
            (first[row["key"]], row)
            for row in result["judgements"]
            if zs.NONE not in (first[row["key"]]["verdict"], row["verdict"])
        ]
        shifts = [shift for a, b in pairs for shift in _shifts(a, b)]
        out[name] = {
            "answers": len(rescored),
            "same_verdict": sum(
                verdicts[name][aid] is not None and verdicts[name][aid] == verdict
                for aid, verdict in rescored.items()
            ),
            "questions": len(result["judgements"]),
            "compared": len(pairs),
            "same_judgement": sum(
                (a["verdict"], a["choice"]) == (b["verdict"], b["choice"]) for a, b in pairs
            ),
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


def _shifts(first: Mapping, second: Mapping) -> list[float]:
    """How far each probability of one judgement moved between the two passes."""

    if first["probabilities"] is None or second["probabilities"] is None:
        return [abs(first["probability"] - second["probability"])]
    return [
        abs(first["probabilities"][label] - second["probabilities"][label])
        for label in first["probabilities"]
    ]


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
    world = dev.world()
    if not args.devset:
        refused = _refused_set(args, world)
        if refused:
            print(f"refused, nothing sent: {refused}")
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
    if args.devset:
        questions, record, world = prepare_devset(out, now=now)
    else:
        questions, record = args.questions, args.freeze_record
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
    return 0 if _finished(summary) else 1


def _refused_set(args: argparse.Namespace, world: dev.World) -> str | None:
    """Why a frozen set given as files is not run, or None.

    The one corpus this command wires is the synthetic one, so the set must be a ``dev`` set
    over the synthetic families; a set of another tier needs the evaluation snapshot.
    """

    if args.freeze_record is None:
        return "--questions is given together with its --freeze-record"
    try:
        frozen = zq.load_frozen(args.questions, args.freeze_record, world.families)
    except (OSError, ValueError) as error:
        return f"{args.questions} is not a frozen set of the synthetic corpus: {error}"
    if frozen.tier != "dev":
        return (
            f"a {frozen.tier} set needs the evaluation snapshot; this command wires the "
            "synthetic corpus only"
        )
    return None


def _finished(summary: Mapping) -> bool:
    """Whether the matrix ran through, a packet exists and no judge stopped in either pass."""

    passes = (summary["judges"], (summary["stability"] or {}).get("judges", {}))
    return (
        summary["packet"] is not None
        and summary["matrix"]["stopped"] is None
        and not any(judge["stopped"] for judges in passes for judge in judges.values())
    )


def _print_summary(summary: Mapping, out: Path) -> None:
    matrix, cost = summary["matrix"], summary["cost"]
    print(f"run {summary['run_id']}: {matrix['cells']} cells {matrix['outcomes']}")
    if matrix["stopped"]:
        print(f"the matrix stopped: {matrix['stopped']}")
    if summary["packet"] is None:
        print("no packet: too few cells were answered")
    for name, judge in summary["judges"].items():
        print(
            f"judge {name} ({judge['model']}): {judge['calls']} calls, "
            f"{judge['no_judgement']} without a judgement, USD "
            f"{zb.usd(judge['cost_micro_usd'])}"
            + (f", stopped: {judge['stopped']}" if judge["stopped"] else "")
        )
    for name, judge in ((summary["stability"] or {}).get("judges") or {}).items():
        if judge["stopped"]:
            print(f"judge {name}, second pass: {judge['calls']} calls, stopped: {judge['stopped']}")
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
    except (ReferenceMissing, AlreadyUnblinded) as refused:
        print(f"refused: {refused}")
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
    """``run`` a frozen set over the synthetic corpus live, or ``report`` a finished run.

    The set is the built-in development set (``--devset``) or a frozen ``dev`` set given as
    files (``--questions`` with ``--freeze-record``).

    Exit 2 when the command is refused before anything is sent, 1 when the run stopped early:
    the matrix, a missing packet, or a judge the pot stopped in either pass.
    """

    parser = argparse.ArgumentParser(description="Z4: answer, judge and report.")
    sub = parser.add_subparsers(dest="command", required=True)
    live = sub.add_parser("run", help="answer under A, B and C and let the judges score")
    which = live.add_mutually_exclusive_group(required=True)
    which.add_argument(
        "--devset", action="store_true", help="the built-in synthetic development set"
    )
    which.add_argument(
        "--questions", type=Path, help="a frozen dev set over the synthetic corpus"
    )
    live.add_argument("--freeze-record", type=Path, help="the freeze record of --questions")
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
