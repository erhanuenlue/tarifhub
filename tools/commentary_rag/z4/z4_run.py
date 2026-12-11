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
run reported without one takes no reference afterwards (``AlreadyUnblinded``). The same scores
per family and in total, with each judge against the reference per family, go to
``families.local.json`` and ``families.local.md`` beside it, never into ``report.json``, and only
in a run folder git cannot publish.

``estimate`` gives the most a run of a frozen set can cost per provider, from its freeze record
alone: every call at the ceiling the books would reserve it at, against the provider's cap,
nothing sent.

Spending: every provider has a cap (``CAPS_USD``, ``--cap <provider>=<USD>``) and one ledger
whose pot it is: the generator books into ``z4-ledger.jsonl``, each judges' provider into
``z5-judge-ledger-<provider>.jsonl``. Every call is admitted at its ceiling against its
provider's cap and refused before it is sent when it does not fit, so a typed judge stops at its
cap whatever number of requests it would send, and the other providers go on. A ledger that
holds another cap than the run expects refuses the run before anything is sent. A matrix the cap
stopped is not packed: ``amend-cap`` records a raised cap with who decided it and why, and
``run --resume`` continues the run in its folder from ``run-state.json`` (its set, options, seed,
run ID); ``run --resume --as-is`` packs and judges what the matrix answered instead. Nothing the
books hold is sent twice. The cost in the summary is what this run booked under its run ID
(settled calls at their cost, open reservations at their ceiling), per ledger; what each ledger
holds in all, earlier runs included, stands beside it. The judges' cost by LiteLLM stands
beside the cost by the recorded prices (``judges.json``).

Tracing: the whole of stage one is one trace, its root span named by the run ID
(``analyst_trace``, ADR-030); spans hold IDs, models, counts and stop reasons, never text or cost.

The command line wires the live clients over the synthetic corpus (``z4_devset``), for the
built-in development set or for a frozen ``dev`` set given as files, and over the evaluation
index (``z4_evaluation``) for the test itself, a frozen ``primary`` set:

    python3 tools/commentary_rag/z4/z4_run.py run --devset --out <empty folder outside the
        repository> --cap anthropic=1.15 --effort medium
    python3 tools/commentary_rag/z4/z4_run.py run --questions <set.json> --freeze-record
        <set.freeze.json> --out ... (the same options)
    python3 tools/commentary_rag/z4/z4_run.py run --protected <frozen questions.json> --index
        <evaluation index> --out <empty folder> --effort <effort>
    python3 tools/commentary_rag/z4/z4_run.py amend-cap --out <that folder> --provider
        <provider> --usd <cap> --decided-by <who> --reason <why>
    python3 tools/commentary_rag/z4/z4_run.py run --resume [--as-is] --out <that folder>
    python3 tools/commentary_rag/z4/z4_run.py report --out <that folder>
    python3 tools/commentary_rag/z4/z4_run.py estimate --freeze-record <set.freeze.json>

A set given as files is admitted by the tier its freeze record names, before its question file
is opened, and no refusal names a question, a family, an edition or a word of the set (issue
#114). A protected run prints counts, model names, cost and paths only: an error is printed by
its kind, and what it says is written to ``error.txt`` in the local run folder. Its defaults are
the caps of ``CAPS_USD``, the judges of ``judges-protected.json``, a reference sample of one
answer per question and a seed drawn afresh; the generator's effort has none.
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import secrets
import sys
import traceback
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import generation
import z4_books as zb
import z4_devset as dev
import z4_evaluation as ze
import z4_live as zl
import z4_questions as zq
import z4_runner as zr
import z4_scoring as zs
import z5_agreement as za
import z5_judge as zj
import z5_packets as zp
import z5_reasoning as zre
import z5_typed as zt

FORMAT = "tarifhub-z4-run/3"
REPORT_FORMAT = "tarifhub-z4-report/2"
FAMILIES_FORMAT = "tarifhub-z4-families/1"
FAMILIES = "families.local.json"  # the scores per family: local only, never in report.json
FAMILIES_TABLE = "families.local.md"  # the same as tables to read
JUDGES_FORMAT = "tarifhub-z5-judges/1"
JUDGES = Path(__file__).with_name("judges.json")
PROTECTED_JUDGES = Path(__file__).with_name("judges-protected.json")
# the most each provider may bill a run, by the provider's name (Erhan, 9 December 2026): one
# ledger per provider holds it as its pot, overridable by --cap <provider>=<USD>
CAPS_USD = {"anthropic": "80", "openai": "120", "gemini": "45", "typesafe": "4.5"}
STATE = "run-state.json"  # what a stopped run is resumed from: its set, options and caps
STATE_FORMAT = "tarifhub-z4-run-state/1"
# the options a run keeps for its resume, as the command line names them
KEPT = ("effort", "max_input_tokens", "max_output_tokens", "judge_input_tokens", "stability",
        "reference_size", "extractor", "extractor_model", "extractor_adapter",
        "extractor_max_tokens")  # fmt: skip
TYPED_REQUESTS = 40  # the estimate's typed requests per answer: an assumption (``estimate``)
GENERATOR_KEY = "ANTHROPIC_API_KEY"
LITELLM = "litellm==1.112.2"
ROUTES = {"decisions": zt.DecisionsJudge, "systemone": zt.SystemOneJudge}
COUNTED = (*zp.VERDICT_CODES, zs.REVIEW, zs.NONE)
CONTROL_REGISTER = "kontrolle-register.json"  # beside the control packet, written once
CONTROL_REGISTER_FORMAT = "tarifhub-z5-control-register/1"
CONTROL = "kontrolle.json"  # the control run's result, in its local folder
CONTROL_FORMAT = "tarifhub-z5-control/1"
ACCEPTING = {"ja_only": ("ja",), "ja_teilweise": ("ja", "teilweise")}
ACCEPTANCE = {  # fixed in the registration, before any judge of the control runs
    "ja_only": "the false-acceptance rate: ja over the valid verdicts",
    "ja_teilweise": "the same with teilweise as acceptance, as ADR-036 counts it: "
    "(ja + teilweise) over the valid verdicts",
    "valid": "ja, teilweise, nein and pruefen; a missing or invalid judgement (kein_urteil) "
    "is listed by answer and left out of both rates; pruefen is in neither numerator",
}
JudgeBooks = zb.Books | Mapping[str, zb.Books]  # one ledger for all judges, or each judge's


class ReferenceMissing(ValueError):
    """A set that is not ``dev`` is reported only against its registered human reference."""


class ControlRefused(ValueError):
    """A control registration or control run that cannot go on: nothing written or sent."""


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
    judge_books: JudgeBooks,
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
    resume: bool = False,
    as_is: bool = False,
) -> dict:
    """Stage one: answer, pack and judge; return the summary of counts and cost.

    ``families`` is for a synthetic world only. ``judge_input_tokens`` is the most input one
    reasoning call may carry (each call is admitted at that size's ceiling).

    A matrix the books stopped is not packed: its answers wait, and ``resume`` (with the same
    run ID, seed and creation time) runs the cells it did not reach, then packs and judges.
    ``as_is`` packs and judges what a stopped matrix answered, without running it again. A
    packet, once written, stays the run's packet: a resume judges it to its end. Nothing the
    books hold is sent twice; what an earlier pass answered or judged stands in its place.
    """

    out = zq.require_local(Path(out))
    out.mkdir(parents=True, exist_ok=True)
    judged_before = out / "judgements.json"
    earlier = _read(judged_before) if resume and judged_before.exists() else {}
    packed = resume and (out / "key.json").exists()
    with analyst_trace.span("z4.run", "CHAIN", **{"tarifhub.run_id": run_id}):
        if packed or (resume and as_is):  # the matrix stands as it is
            matrix = _matrix_as_it_was(out / "matrix")
        else:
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
                previous=_records_so_far(out / "matrix") if resume else None,
            )
            (out / "matrix" / RECORDS_BEFORE).unlink(missing_ok=True)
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
        if packed:
            packet, digest = zp._packet(out / "paket" / "paket.json")
            written = {"packet": out / "paket" / "paket.json", "sha256": digest}
        elif (matrix["stopped"] is None or as_is) and len(answered) >= min_answers:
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
        else:
            packet = None
        if packet is not None:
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
                pass_ = f"r{repeat}"

                def keep(done: Mapping) -> None:
                    """The judgements so far, written after every judge: a run that breaks
                    off keeps those of each judge that finished, for its resume. Only this
                    pass changes: the other keeps what this run or an earlier one left."""
                    _write(
                        out / "judgements.json",
                        {
                            **_passes(earlier, judgements),
                            pass_: _merge_pass(earlier.get(pass_), done),
                        },
                    )

                return _merge_pass(earlier.get(pass_), _judge(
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
                    previous=earlier.get(pass_),
                    checkpoint=keep,
                    stop_at_cap=not as_is,
                ))

            judgements["r1"] = judge(1, None)
            summary["judges"] = {
                name: {
                    "kind": kind,
                    "family": judge_.family,
                    "model": judge_.model,
                    "ledger": _books_of(judge_books, name).name,
                    **_judged(judgements["r1"][kind].get(name)),
                }
                for kind, judges in (("typed", typed), ("reasoning", reasoning))
                for name, judge_ in judges.items()
            }
            first_stopped = any(j["stopped"] for j in summary["judges"].values())
            if stability and (as_is or not first_stopped):
                again = packet["reference"][:stability]
                judgements["r2"] = judge(2, again)
                summary["stability"] = {
                    "answers": again,
                    "judges": {
                        name: _judged(judgements["r2"][kind].get(name))
                        for kind, judges in (("typed", typed), ("reasoning", reasoning))
                        for name in judges
                    },
                }
        ledgers = {
            ledger.name: {
                "pot_micro_usd": ledger.limit_micro,
                "run_micro_usd": _spent_by(ledger, run_id),
                "all_micro_usd": _committed(ledger),
            }
            for ledger in _ledgers(books, judge_books)
        }
        spent = [
            ledgers[books.name]["run_micro_usd"],
            sum(row["run_micro_usd"] for name, row in ledgers.items() if name != books.name),
        ]
        summary["cost"] = {
            "generator_micro_usd": spent[0],
            "judges_micro_usd": spent[1],
            "total_micro_usd": sum(spent),
            # one ledger per pot: with a ledger per provider, its pot is that provider's cap
            "ledgers": ledgers,
            "litellm_cross_check": _cross_check(judgements),
        }
    judgements = _passes(earlier, judgements)
    _write(out / "judgements.json", judgements)
    _write(out / "summary.json", summary)
    return summary


RECORDS_BEFORE = "records.before-resume.jsonl"  # a resumed matrix's earlier records


def _records_so_far(folder: Path) -> dict[str, dict]:
    """The matrix records of the earlier passes, by cell, the latest of a cell winning; kept
    in ``RECORDS_BEFORE`` while ``records.jsonl`` is written anew, so a pass that breaks off
    loses none of them."""

    records: dict[str, dict] = {}
    for name in (RECORDS_BEFORE, "records.jsonl"):
        if (folder / name).exists():
            records.update((zr.cell_id_of(r), r) for r in zp.read_jsonl(folder / name))
    part = folder / f"{RECORDS_BEFORE}.part"
    part.write_text(
        "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records.values()),
        encoding="utf-8",
    )
    part.replace(folder / RECORDS_BEFORE)
    (folder / "records.jsonl").unlink(missing_ok=True)
    return records


def _matrix_as_it_was(folder: Path) -> dict:
    """A matrix that is not run again: its records so far and the stop its last pass met."""

    records = list(_records_so_far(folder).values())
    with (folder / "records.jsonl").open("w", encoding="utf-8") as handle:
        handle.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    (folder / RECORDS_BEFORE).unlink()
    ran = folder / "run.json"
    return {
        "records": records,
        "stopped": _read(ran).get("stopped") if ran.exists() else "interrupted",
    }


def report(
    out: Path, *, reference: Path | None = None, register: Path | None = None
) -> dict:
    """Stage two: the scores per variant, the judges against each other and, with the
    registered reference file, against the human reference. Writes ``report.json``, and the
    same scores per family and in total to ``families.local.json`` (``_by_family``), into a
    run folder git cannot publish (``NotLocal`` otherwise, before anything is written)."""

    out = zq.require_local(Path(out))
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
    families = _by_family(
        key["items"],
        zp.read_jsonl(out / "matrix" / "records.jsonl"),
        evaluation["verdicts"],
        scored,
        head={k: result[k] for k in ("run_id", "set", "packet_sha256", "reference")},
        planned=_read(out / "matrix" / "run.json").get("families", {}).values(),
        given=verdicts,
        labels=None if reference is None else evaluation["reference"]["labels"],
    )
    _write(out / FAMILIES, families)
    (out / FAMILIES_TABLE).write_text(_family_table(families), encoding="utf-8")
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
    return _judges_of(litellm, config)


def register_control(  # noqa: PLR0913 - the control's inputs, each fixed by its hash
    packet: Path,
    key: Path,
    *,
    judges: Path,
    agreement: Path,
    editions: Sequence[str],
    now: str,
) -> Path:
    """Fix a control packet before any judge sees it: the packet (checked against the packet
    contract), the key of its planted errors, the judges file and the finished run whose
    judges were measured against the human reference, each by its SHA-256, with the editions
    the typed judges may name, the expected verdict ``nein`` for every answer and the rule by
    which a verdict counts as an acceptance (``ACCEPTANCE``). Written once, beside the packet,
    in a folder git cannot publish. The key is hashed, never parsed and never sent."""

    folder = zq.require_local(Path(packet).parent)
    parsed, digest = zp._packet(packet)
    problems = zp.check_packet(parsed)
    if problems:
        raise ControlRefused("the packet breaks the packet contract:\n  " + "\n  ".join(problems))
    if not editions or not all(isinstance(e, str) and len(e) == 10 for e in editions):
        raise ControlRefused("give every edition the typed judges may name, as ISO dates")
    config = load_judges(judges)
    report = _read(agreement)
    if report.get("format") != REPORT_FORMAT or not report.get("reference"):
        raise ControlRefused(f"{Path(agreement).name} is no report against a reference")
    names = [j["name"] for kind in ("reasoning", "typed") for j in config[kind]]
    unmeasured = [n for n in names if "kappa" not in report["judges"].get(n, {}).get(
        "against_reference", {})]  # fmt: skip
    if unmeasured:
        raise ControlRefused(
            f"the agreement report measures no kappa for {', '.join(unmeasured)}"
        )
    register = {
        "format": CONTROL_REGISTER_FORMAT,
        "registered_at": now,
        "packet": {
            "file": _named(packet, folder),
            "sha256": digest,
            "packet_id": parsed["packet_id"],
            "answers": len(parsed["items"]),
            "answer_ids": [item["answer_id"] for item in parsed["items"]],
        },
        "key": {"file": _named(key, folder), "sha256": zp.sha256_file(key), "sent_to_judges": False},
        "expected": "nein",
        "acceptance": ACCEPTANCE,
        "editions": list(editions),
        "judges": {"file": str(Path(judges).resolve()), "sha256": zp.sha256_file(judges)},
        "agreement": {
            "file": str(Path(agreement).resolve()),
            "sha256": zp.sha256_file(agreement),
            "run_id": report["run_id"],
            "rater": report["reference"]["rater"],
            "kappa": {n: report["judges"][n]["against_reference"]["kappa"] for n in names},
        },
        "thresholds": {"kappa_min": za.KAPPA_MIN, "false_acceptance_max": za.FALSE_ACCEPTANCE_MAX},
    }
    target = folder / CONTROL_REGISTER
    try:
        with target.open("xb") as handle:  # a registration is written once
            handle.write(zp.render(register))
    except FileExistsError as held:
        raise ControlRefused(f"{target} is registered already: it is written once") from held
    return target


def judge_control(  # noqa: PLR0913 - the registration, the judges, their books and the folder
    register: Path,
    out: Path,
    *,
    typed: Mapping[str, zt.TypedJudge],
    reasoning: Mapping[str, zj.Judge],
    judge_books: Mapping[str, zb.Books],
    run_id: str,
    now: str,
    judge_input_tokens: int = 80_000,
) -> dict:
    """Judge a registered control packet, every answer once by every judge, as the run judges
    its packet (``_judge``: the typed judges first, the editions the registration names, the
    generator's family refused as a judge), and count per judge how many of the answers, each
    wrong by design, it accepted. Nothing is generated.

    The registration is checked first (``_registered``): every file it fixes must still hash to
    its entry. The key is never read beyond its hash and never sent. Per judge the result gives
    its verdicts counted, the valid ones (every verdict but a missing judgement, whose answers
    are listed), the false-acceptance rate under both readings of ``ACCEPTING`` and, with its
    registered kappa against the reference, ``z5_agreement.judge_decision`` under each.
    Writes ``judgements.json`` (after every judge) and ``kontrolle.json`` to ``out``.
    """

    held, packet, packet_path = _registered(register)
    out = zq.require_local(Path(out))
    out.mkdir(parents=True, exist_ok=True)
    with analyst_trace.span("z4.control", "CHAIN", **{"tarifhub.run_id": run_id}):
        done = _judge(
            packet,
            packet_path,
            typed,
            reasoning,
            family=zl.ClaudeGenerator.family,
            editions=held["editions"],
            books=judge_books,
            run_id=run_id,
            calls=out / "judge-calls",
            input_cap=judge_input_tokens,
            repeat=1,
            answer_ids=None,
            checkpoint=lambda so_far: _write(out / "judgements.json", {"r1": so_far, "r2": None}),
        )
    _write(out / "judgements.json", {"r1": done, "r2": None})
    items = packet["items"]
    answers = [item["answer_id"] for item in items]
    given = {
        **{
            name: _typed_verdicts(_score(items, result["judgements"]))
            for name, result in done["typed"].items()
        },
        **{
            name: _overall(result["judgements"], answers)
            for name, result in done["reasoning"].items()
        },
    }
    judges = {}
    for kind, group in (("typed", typed), ("reasoning", reasoning)):
        for name, judge in group.items():
            spent = _judged(done[kind].get(name))
            judges[name] = {
                "kind": kind,
                "model": judge.model,
                **_accepted(
                    given.get(name, dict.fromkeys(answers)), held["agreement"]["kappa"][name]
                ),
                "calls": spent["calls"],
                "cost_micro_usd": spent["cost_micro_usd"],
                "stopped": spent["stopped"],
            }
    ledgers = {
        ledger.name: {
            "pot_micro_usd": ledger.limit_micro,
            "run_micro_usd": _spent_by(ledger, run_id),
            "all_micro_usd": _committed(ledger),
        }
        for ledger in {books.path: books for books in judge_books.values()}.values()
    }
    result = {
        "format": CONTROL_FORMAT,
        "run_id": run_id,
        "created_at": now,
        "registration": {
            "file": str(Path(register).resolve()),
            "sha256": zp.sha256_file(register),
        },
        "packet_sha256": held["packet"]["sha256"],
        "key_sha256": held["key"]["sha256"],
        "expected": held["expected"],
        "thresholds": held["thresholds"],
        "judges": judges,
        "verdicts": {
            name: {aid: verdict or zs.NONE for aid, verdict in verdicts.items()}
            for name, verdicts in given.items()
        },
        "cost": {
            "judges_micro_usd": sum(row["run_micro_usd"] for row in ledgers.values()),
            "ledgers": ledgers,
            "litellm_cross_check": _cross_check({"r1": done}),
        },
    }
    _write(out / CONTROL, result)
    return result


def _registered(register: Path) -> tuple[dict, dict, Path]:
    """The registration, its packet and the packet's path, once every file it fixes still
    hashes to its entry and the packet meets the contract; ``ControlRefused`` otherwise."""

    held = _read(register)
    if held.get("format") != CONTROL_REGISTER_FORMAT:
        raise ControlRefused(f"{Path(register).name} is no control registration")
    folder = Path(register).resolve().parent

    def at(name: str) -> Path:
        return Path(name) if Path(name).is_absolute() else folder / name

    packet_path = at(held["packet"]["file"])
    for what, path, digest in (
        ("packet", packet_path, held["packet"]["sha256"]),
        ("key", at(held["key"]["file"]), held["key"]["sha256"]),
        ("judges file", Path(held["judges"]["file"]), held["judges"]["sha256"]),
        ("agreement report", Path(held["agreement"]["file"]), held["agreement"]["sha256"]),
    ):
        if not path.is_file() or zp.sha256_file(path) != digest:
            raise ControlRefused(
                f"the {what} {path} is not the registered one: changed or gone since"
            )
    packet, _ = zp._packet(packet_path)
    problems = zp.check_packet(packet)
    if problems:
        raise ControlRefused("the packet breaks the packet contract:\n  " + "\n  ".join(problems))
    return held, packet, packet_path


def _accepted(verdicts: Mapping[str, str | None], kappa: float | None) -> dict:
    """One judge over the control: its verdicts counted, the valid ones, the answers without a
    judgement, the false-acceptance rate under each reading and the thresholds' decision."""

    codes = [zs.NONE if v is None else v for v in verdicts.values()]
    counts = {code: codes.count(code) for code in COUNTED}
    valid = len(codes) - counts[zs.NONE]
    rates = {
        rule: sum(counts[code] for code in accepting) / valid if valid else None
        for rule, accepting in ACCEPTING.items()
    }
    return {
        "counts": counts,
        "valid": valid,
        "no_judgement": [aid for aid, v in verdicts.items() if v is None],
        "false_acceptance": rates,
        "kappa": kappa,
        "decision": {rule: za.judge_decision(kappa, rate) for rule, rate in rates.items()},
    }


def _named(path: Path, folder: Path) -> str:
    """A file beside the registration by its name, any other by its absolute path."""

    resolved = Path(path).resolve()
    return resolved.name if resolved.parent == folder else str(resolved)


def estimate(  # noqa: PLR0913 - the set's size, the models, the limits and the caps
    config: Mapping,
    *,
    questions: int,
    generator: zr.Generator,
    settings: zr.Settings,
    judge_input_tokens: int,
    typed_requests: int,
    stability: int,
    caps: Mapping[str, Decimal],
    reference_size: int = zp.REFERENCE_DEFAULT,
) -> dict:
    """The most a run can cost, per provider: every call at the ceiling the books reserve it
    at, no call sent. The provider is the key a model is billed under, and its cap the pot of
    its ledger.

    The generator: per question A's call and B's and C's calls, each at the input cap and the
    output allowance (the runner's worst case). A reasoning judge: one call per judged answer at
    ``judge_input_tokens`` and its output allowance. A typed judge: ``typed_requests`` per
    judged answer, each at the largest state a request may carry. How many it sends follows the
    answer (two per required statement, one per claim and per cited passage, one more), so that
    count is an assumption: a provider's ceiling that rests on it is ``conditional``.

    A provider's bound is what its ledger lets it bill: its ceiling, or its cap when that is
    lower or when the ceiling is conditional (the books admit no call past the cap, whatever a
    typed judge sends). ``fits`` says whether every call fits within the cap at its ceiling;
    where it does not, the cap can stop the run before its end, and a resume finishes it. The
    run judges again the first ``stability`` answers of the reference sample, which holds
    ``reference_size`` at most (the run's ``--reference-size``).
    """

    if stability < 0:
        raise ValueError("stability: a run judges no answer twice a negative number of times")
    if typed_requests < 1:
        raise ValueError("typed requests: a typed judge asks every answer at least once")
    if not zp.REFERENCE_MIN <= reference_size <= zp.REFERENCE_MAX:
        raise ValueError(
            f"reference size: the reference rates {zp.REFERENCE_MIN} to {zp.REFERENCE_MAX} answers"
        )
    answers = questions * len(zr.VARIANTS)
    judged = answers + min(stability, answers, reference_size)
    calls = questions * sum(zr._calls(variant, settings) for variant in zr.VARIANTS)
    per_call = generator.ceiling_micro(settings.max_input_tokens, settings.decoding)
    judges = _judge_ceilings(
        config,
        judged=judged,
        judge_input_tokens=judge_input_tokens,
        typed_requests=typed_requests,
    )
    providers = _bounds(
        [(_provider(GENERATOR_KEY), generator.model, calls * per_call, False)], judges, caps
    )
    return {
        "questions": questions,
        "answers": answers,
        "judged": judged,
        "typed_requests_per_answer": typed_requests,
        "generator": {
            "provider": _provider(GENERATOR_KEY),
            "model": generator.model,
            "calls": calls,
            "per_call_micro_usd": per_call,
            "ceiling_micro_usd": calls * per_call,
        },
        "judges": judges,
        "providers": providers,
        "total_micro_usd": sum(row["bound_micro_usd"] for row in providers.values()),
    }


def estimate_judges(
    config: Mapping,
    *,
    answers: int,
    judge_input_tokens: int,
    typed_requests: int,
    caps: Mapping[str, Decimal],
) -> dict:
    """The most the judges of ``config`` can cost over ``answers`` answers judged once each,
    per provider, as ``estimate`` bounds a run's judges; no call sent."""

    if typed_requests < 1:
        raise ValueError("typed requests: a typed judge asks every answer at least once")
    judges = _judge_ceilings(
        config,
        judged=answers,
        judge_input_tokens=judge_input_tokens,
        typed_requests=typed_requests,
    )
    providers = _bounds([], judges, caps)
    return {
        "answers": answers,
        "typed_requests_per_answer": typed_requests,
        "judges": judges,
        "providers": providers,
        "total_micro_usd": sum(row["bound_micro_usd"] for row in providers.values()),
    }


def _judge_ceilings(
    config: Mapping, *, judged: int, judge_input_tokens: int, typed_requests: int
) -> dict:
    """Each judge's calls and ceiling over ``judged`` answers: a reasoning call per answer at
    ``judge_input_tokens``, ``typed_requests`` typed requests per answer at the largest state."""

    built = _judges_of(_UNSENT, config)
    judges = {}
    for kind in ("reasoning", "typed"):
        for entry in config[kind]:
            judge = built[kind][entry["name"]]
            if kind == "reasoning":
                n, one = judged, judge.ceiling_micro(judge_input_tokens)
            else:
                n, one = judged * typed_requests, judge.ceiling_micro(zt.MAX_STATE_BYTES)
            judges[entry["name"]] = {
                "provider": _provider(entry["key"]),
                "model": judge.model,
                "kind": kind,
                "calls": n,
                "per_call_micro_usd": one,
                "ceiling_micro_usd": n * one,
            }
    return judges


def _bounds(
    billed: Sequence[tuple[str, str, int, bool]], judges: Mapping, caps: Mapping[str, Decimal]
) -> dict[str, dict]:
    """Per provider its models, ceiling and cap, and the bound its ledger holds it to."""

    billed = [*billed] + [
        (j["provider"], j["model"], j["ceiling_micro_usd"], j["kind"] == "typed")
        for j in judges.values()
    ]
    providers: dict[str, dict] = {}
    for provider, model, ceiling, assumed in billed:
        if provider not in caps:
            raise ValueError(f"no cap for {provider}: give --cap {provider}=<USD>")
        row = providers.setdefault(
            provider,
            {"models": [], "ceiling_micro_usd": 0, "conditional": False,
             "cap_micro_usd": zb.micro(caps[provider])},
        )  # fmt: skip
        row["models"].append(model)
        row["ceiling_micro_usd"] += ceiling
        row["conditional"] = row["conditional"] or assumed
    for row in providers.values():
        cap, ceiling = row.pop("cap_micro_usd"), row["ceiling_micro_usd"]
        row.update(
            cap_micro_usd=cap,
            bound_micro_usd=cap if row["conditional"] else min(ceiling, cap),
            fits=ceiling <= cap,
        )
    return providers


_UNSENT = SimpleNamespace(completion=None, decisions=None, systemone=None)  # prices only


def _billed(config: Mapping) -> dict[str, str]:
    """The provider each judge of ``config`` is billed by, by the judge's name."""

    return {j["name"]: _provider(j["key"]) for kind in ("typed", "reasoning") for j in config[kind]}


def parse_caps(values: Iterable[str]) -> dict[str, Decimal]:
    """``--cap`` values, ``<provider>=<USD>`` each, as a cap in USD by the provider's name; a
    later value for a provider replaces an earlier one, as a later option does."""

    caps: dict[str, Decimal] = {}
    for value in values:
        provider, sep, amount = value.partition("=")
        if not sep or not zb.PROVIDER.fullmatch(provider):
            raise ValueError(f"--cap {value!r}: give <provider>=<USD>")
        try:
            zb.micro(amount)  # a non-negative amount in whole micro-dollars
        except (ArithmeticError, ValueError, TypeError) as bad:
            raise ValueError(f"--cap {value!r}: {amount!r} is no amount in USD") from bad
        caps[provider] = Decimal(amount)
    return caps


def _refused_caps(
    config: Mapping, *, given: Mapping[str, Decimal], caps: Mapping[str, Decimal]
) -> str | None:
    """Why the caps do not fit the run's models, or None: a judge billed by the generator's
    provider would spend that provider's money from a second ledger, a cap given for a
    provider no model is billed by is likely misspelt, and every provider needs a cap."""

    generator = _provider(GENERATOR_KEY)
    billed = _billed(config)
    shared = sorted(name for name, provider in billed.items() if provider == generator)
    if shared:
        return (
            f"judge(s) {', '.join(shared)} billed by {generator}, the generator's provider: "
            "each provider has one cap and one ledger, so no judge may share the generator's"
        )
    used = {generator, *billed.values()}
    unused = sorted(set(given) - used)
    if unused:
        return f"--cap {', '.join(unused)}: no model of this run is billed by it"
    uncapped = sorted(used - set(caps))
    if uncapped:
        return f"no cap for {', '.join(uncapped)}: give --cap <provider>=<USD>"
    return None


def provider_books(
    config: Mapping, caps: Mapping[str, Decimal], folder: Path
) -> tuple[zb.Books, dict[str, zb.Books]]:
    """The generator's ledger and, by judge, its provider's: one ledger per provider, its pot
    the provider's cap, so a provider's judges together stop at its cap."""

    generator = zb.Books(zb.LEDGER, limit_usd=caps[_provider(GENERATOR_KEY)], folder=folder)
    return generator, judges_ledgers(config, caps, folder)


def judges_ledgers(
    config: Mapping, caps: Mapping[str, Decimal], folder: Path
) -> dict[str, zb.Books]:
    """By judge, its provider's ledger, the provider's cap its pot."""

    billed = _billed(config)
    ledgers = {
        provider: zb.Books(zb.judge_ledger(provider), limit_usd=caps[provider], folder=folder)
        for provider in sorted(set(billed.values()))
    }
    return {name: ledgers[provider] for name, provider in billed.items()}


def _label(ledger: str) -> str:
    """A ledger by whom it bills: the generator's provider or a judges' provider."""

    if ledger == zb.LEDGER:
        return f"{_provider(GENERATOR_KEY)} (generator)"
    if ledger == zb.JUDGE_LEDGER:
        return "judges"
    return ledger.removeprefix("z5-judge-ledger-").removesuffix(".jsonl")


def _refused_books(ledgers: Iterable[zb.Books]) -> str | None:
    """Why a ledger cannot take this run, or None; read before anything is sent. A ledger that
    holds another cap than the run expects stays as it is: amend-cap records a new one."""

    for ledger in ledgers:
        if not ledger.folder.exists():
            continue  # new books: nothing to check, and nothing is created here
        try:
            with ledger.session():
                pass
        except zb.BooksRefused as refused:
            label = _label(ledger.name)
            if refused.code == "limit_changed":
                return (
                    f"the {label} ledger {ledger.path} holds a cap of USD "
                    f"{zb.usd(zb.held_limit(ledger))}, this run expects USD "
                    f"{zb.usd(ledger.limit_micro)}: give the cap it holds, or record the new "
                    "one with amend-cap"
                )
            return f"the {label} ledger {ledger.path}: {refused.code}"
    return None


def _provider(key: str) -> str:
    """The provider a model is billed by, named by its key: ``OPENAI_API_KEY`` is openai."""

    return key.removesuffix("_API_KEY").lower()


def _judges_of(litellm, config: Mapping) -> dict:
    """The judges of ``config`` over the routes of ``litellm``."""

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
    books: JudgeBooks,
    run_id: str,
    calls: Path,
    input_cap: int,
    repeat: int,
    answer_ids: Sequence[str] | None,
    previous: Mapping | None = None,
    checkpoint: Callable[[Mapping], None] | None = None,
    stop_at_cap: bool = True,
) -> dict:
    """Every judge over the packet's answers (or the chosen ones): the cheap typed judges
    first, so a pot that runs out stops the dearest judge last. ``previous`` is this pass as
    an earlier, stopped pass of the run left it (``judgements.json``): each judge resumes it.
    ``checkpoint`` takes the judges finished so far, after each one. A judge that stops (its
    provider's cap, a refusal of the books) stops the pass there, unless ``stop_at_cap`` is
    false: the judges after it are then left for a resume."""

    def before(kind: str, name: str) -> Mapping | None:
        return ((previous or {}).get(kind) or {}).get(name)

    done: dict = {"typed": {}, "reasoning": {}}

    chosen = [
        item
        for item in packet["items"]
        if answer_ids is None or item["answer_id"] in answer_ids
    ]
    for name, judge in typed.items():
        done["typed"][name] = zt.run_typed(
            chosen,
            judge,
            editions=editions,
            generator_family=family,
            books=_books_of(books, name),
            run_id=run_id,
            repeat=repeat,
            calls=calls,
            previous=before("typed", name),
        )
        if checkpoint is not None:
            checkpoint(done)
        if stop_at_cap and done["typed"][name]["record"]["stopped"]:
            return done
    for name, judge in reasoning.items():
        done["reasoning"][name] = zj.run_judge(
            packet_path,
            judge,
            generator_family=family,
            books=_books_of(books, name),
            run_id=run_id,
            max_input_tokens=input_cap,
            repeat=repeat,
            answer_ids=answer_ids,
            previous=before("reasoning", name),
        )
        if checkpoint is not None:
            checkpoint(done)
        if stop_at_cap and done["reasoning"][name]["record"]["stopped"]:
            return done
    return done


def _books_of(books: JudgeBooks, name: str) -> zb.Books:
    """The ledger a judge books into: the one ledger, or the judge's own (its provider's)."""

    return books if isinstance(books, zb.Books) else books[name]


def _ledgers(books: zb.Books, judge_books: JudgeBooks) -> list[zb.Books]:
    """The generator's ledger, then every judges' ledger once, by its file."""

    given = [books, *([judge_books] if isinstance(judge_books, zb.Books) else judge_books.values())]
    return list({ledger.path: ledger for ledger in given}.values())


def _spent(result: Mapping) -> dict:
    calls = result["record"]["calls"]
    return {"calls": len(calls), "cost_micro_usd": sum(c["cost_micro_usd"] for c in calls)}


def _judged(result: Mapping | None) -> dict:
    """A judge's calls, cost and stop in one pass; a judge the pass did not reach (an earlier
    judge stopped it) is ``not_run``."""

    if result is None:
        return {"calls": 0, "cost_micro_usd": 0, "no_judgement": 0, "stopped": "not_run"}
    return {
        **_spent(result),
        "no_judgement": result["record"]["no_judgement"],
        "stopped": result["record"]["stopped"],
    }


def _merge_pass(before: Mapping | None, done: Mapping) -> dict:
    """A pass's judges: those an earlier attempt of the run judged, then this attempt's."""

    return {
        kind: {**((before or {}).get(kind) or {}), **done[kind]}
        for kind in ("typed", "reasoning")
    }


def _passes(earlier: Mapping, judgements: Mapping) -> dict:
    """Both passes as the run holds them: this attempt's where it judged, else the earlier."""

    return {pass_: judgements.get(pass_) or earlier.get(pass_) for pass_ in ("r1", "r2")}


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
    """The given answers: every judge's verdicts counted and the typed judges' scores (None
    over no answer)."""

    one = dict.fromkeys(answer_ids, "")
    return {
        "answers": len(answer_ids),
        "verdicts": {
            name: {code: sum(given[aid] == code for aid in answer_ids) for code in COUNTED}
            for name, given in verdicts.items()
        },
        "typed": {
            name: zs.summarise({aid: rows[aid] for aid in answer_ids}, one).get("")
            for name, rows in scored.items()
        },
    }


def _by_family(  # noqa: PLR0913 - the key, the records, the verdicts, scores and reference
    entries: Sequence[Mapping],
    records: Sequence[Mapping],
    verdicts: Mapping,
    scored: Mapping,
    *,
    head: Mapping,
    planned: Iterable[str],
    given: Mapping[str, Mapping[str, str | None]],
    labels: Mapping[str, str] | None,
) -> dict:
    """The scores of every family and of all answers together, in one form: each judge's
    verdicts counted, the typed judges' scores and the cell outcomes, over all variants and per
    variant; with the reference's ``labels``, each judge against the reference on the answers
    of the family it rated (``given``: None where a judge gave no judgement). Every family the
    run ``planned`` and every variant has its row, also with no answer (a failed variant, a stop
    before the family). A family is named by its ID, so this is the local file, never
    ``report.json``."""

    family_of = {e["answer_id"]: e["family_id"] for e in entries}
    variant_of = {e["answer_id"]: e["variant"] for e in entries}

    def one(answer_ids: Sequence[str], cells: Sequence[Mapping]) -> dict:
        outcomes = Counter((r["variant"], r["outcome"]) for r in cells)
        return {
            **_over(answer_ids, verdicts, scored),
            "cells": {
                variant: {o: n for (v, o), n in sorted(outcomes.items()) if v == variant}
                for variant in zr.VARIANTS
            },
            "variants": {
                variant: _over(
                    [aid for aid in answer_ids if variant_of[aid] == variant], verdicts, scored
                )
                for variant in zr.VARIANTS
            },
            "reference": None if labels is None else _against(answer_ids, labels, given),
        }

    names = sorted({*planned, *family_of.values(), *(r["family_id"] for r in records)})
    return {
        "format": FAMILIES_FORMAT,
        **head,
        "families": {
            family: one(
                [aid for aid in variant_of if family_of[aid] == family],
                [r for r in records if r["family_id"] == family],
            )
            for family in names
        },
        "total": one(list(variant_of), records),
    }


def _family_table(families: Mapping) -> str:
    """The verdicts per family and variant and, with a reference, each judge against it per
    family, as Markdown tables; the total is the last row of each."""

    rows = [*sorted(families["families"].items()), ("Total", families["total"])]
    names = sorted(families["total"]["verdicts"])

    def counts(group: Mapping) -> list[str]:
        return [
            "/".join(str(group["verdicts"][name][code]) for code in COUNTED) for name in names
        ]

    def line(*cells) -> str:
        return "| " + " | ".join(str(cell) for cell in cells) + " |"

    def number(value: float | None) -> str:
        return "-" if value is None else f"{value:.2f}"

    head = families["set"]
    out = [
        "# Z4 scores per family",
        "",
        "A local file: a family's row is a fact of the test material and is not published "
        "(AGENTS.md). report.json holds the total.",
        "",
        f"Run {families['run_id']}, set {head['set_id']} ({head['tier']}), packet "
        f"{families['packet_sha256'][:12]}. Each judge's verdicts as "
        f"{' / '.join(COUNTED)}.",
        "",
        line("Family", "Variant", "Answers", *names),
        line(*["---"] * (3 + len(names))),
    ]
    for family, row in rows:
        for variant, group in [*row["variants"].items(), ("all", row)]:
            out.append(line(family, variant, group["answers"], *counts(group)))
    out.append("")
    if families["reference"] is None:
        out.append("no reference given: no judge is measured against it")
        return "\n".join(out) + "\n"
    out += [
        f"## Against the reference ({families['reference']['rater']}, "
        f"{families['reference']['n']} answers)",
        "",
        "n: the family's answers the reference rated. Per judge: raw agreement, kappa and "
        "false acceptance (accepted of rejected); - where undefined.",
        "",
        line("Family", "n", *names),
        line(*["---"] * (2 + len(names))),
    ]
    for family, row in rows:
        measured = row["reference"]["judges"]
        out.append(
            line(
                family,
                row["reference"]["n"],
                *(
                    "-"
                    if name not in measured
                    else f"raw {number(measured[name]['raw_agreement'])}, "
                    f"kappa {number(measured[name]['kappa'])}, "
                    f"FA {measured[name]['false_acceptance']['accepted_by_judge']}/"
                    f"{measured[name]['false_acceptance']['rejected_by_humans']}"
                    for name in names
                ),
            )
        )
    return "\n".join(out) + "\n"


def _against(
    answer_ids: Sequence[str],
    labels: Mapping[str, str],
    given: Mapping[str, Mapping[str, str | None]],
) -> dict:
    """Each judge against the reference on those of the answers the reference rated, measured
    as ``z5_packets.evaluate`` measures the whole sample; nothing is measured without one."""

    rated = {aid: labels[aid] for aid in answer_ids if aid in labels}
    return {
        "n": len(rated),
        "labels": {code: sum(v == code for v in rated.values()) for code in zp.VERDICT_CODES},
        "judges": {} if not rated else {
            name: {
                **za.judge_against_reference({aid: verdicts[aid] for aid in rated}, rated),
                "false_acceptance": za.false_acceptance(
                    {aid: verdicts[aid] for aid in rated}, rated
                ),
            }
            for name, verdicts in sorted(given.items())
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
    return zl.ClaudeGenerator(client, effort=args.effort), _live_judges(config)


def _live_judges(config: Mapping) -> dict:
    """The judges of ``config`` over LiteLLM, its version checked."""

    import litellm  # noqa: PLC0415 - only a live run needs the client

    return live_judges(litellm, config, version=importlib.metadata.version("litellm"))


def _run_command(args: argparse.Namespace) -> int:
    protected = args.protected is not None
    try:
        config = load_judges(args.judges or (PROTECTED_JUDGES if protected else JUDGES))
        needed = {GENERATOR_KEY} | {
            j["key"] for group in ("typed", "reasoning") for j in config[group]
        }
    except (OSError, ValueError, LookupError, TypeError):
        print("refused, nothing sent: --judges is not a judges file in USD")
        return 2
    missing = sorted(name for name in needed if not os.environ.get(name))
    if missing:
        print(f"refused, nothing sent: not set: {', '.join(missing)}")
        return 2
    refused = _refused_caps(config, given=args.given_caps, caps=args.caps)
    if refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    out = zq.require_local(args.out)
    if args.resumed is None and out.exists() and any(out.iterdir()):
        print(f"refused, nothing sent: {out} is not empty (run --resume continues a run)")
        return 2
    if not protected:
        return _synthetic_command(args, config, out)
    try:
        return _protected_command(args, config, out)
    except Exception as error:  # noqa: BLE001 - its message may quote a question or a passage
        return _stopped_unseen(error, out)


def _resume_command(args: argparse.Namespace) -> int:
    """A stopped run, continued in its folder: its set, options, seed, run ID and creation
    time from ``STATE``; its caps too, unless ``--cap`` names another."""

    try:
        out = zq.require_local(args.out)
    except zq.NotLocal as refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    state = _state(out)
    if state is None:
        print(f"refused, nothing sent: {out} holds no {STATE} of a run to resume")
        return 2
    held = state["set"]
    args.devset = False
    args.protected = Path(held["questions"]) if held["protected"] else None
    args.questions = None if held["protected"] else Path(held["questions"])
    args.freeze_record = Path(held["freeze_record"])
    args.index = None if held["index"] is None else Path(held["index"])
    args.judges, args.books, args.seed = Path(state["judges"]), Path(state["books"]), state["seed"]
    for name, value in state["options"].items():
        setattr(args, name, Path(value) if name == "extractor_adapter" and value else value)
    args.caps = {**{p: Decimal(usd) for p, usd in state["caps"].items()}, **args.given_caps}
    args.resumed = state
    return _run_command(args)


def _state(out: Path) -> dict | None:
    """The run state in ``out``, or None when there is none to read."""

    try:
        state = _read(out / STATE)
    except (OSError, ValueError):
        return None
    return state if state.get("format") == STATE_FORMAT else None


def _amend_cap_command(args: argparse.Namespace) -> int:
    """Record a provider's new cap in the run's ledger, with who decided it and why, and keep
    it for the run's resume. Nothing is sent."""

    try:
        out = zq.require_local(args.out)
    except zq.NotLocal as refused:
        print(f"refused: {refused}")
        return 2
    state = _state(out)
    if state is None:
        print(f"refused: {out} holds no {STATE} of a run")
        return 2
    provider = args.provider
    if provider not in state["caps"]:
        print(f"refused: no ledger of this run bills {provider}")
        return 2
    name = zb.LEDGER if provider == _provider(GENERATOR_KEY) else zb.judge_ledger(provider)
    folder = Path(state["books"])
    try:
        held = zb.held_limit(zb.Books(name, folder=folder))
        if held is None:
            print(f"refused: nothing is booked for {provider} yet; a run pins the cap it is given")
            return 2
        new = Decimal(args.usd)
        zb.amend_limit(
            zb.Books(name, limit_usd=zb.usd(held), folder=folder),
            new,
            decided_by=args.decided_by,
            reason=args.reason,
            now=zr._now(),
        )
    except zb.BooksRefused as refused:
        print(f"refused: the {provider} ledger: {refused.code}")
        return 2
    except (ArithmeticError, ValueError) as bad:
        print(f"refused: {bad}")
        return 2
    state["caps"][provider] = str(new)
    _write(out / STATE, state)
    print(
        f"{provider}: cap USD {zb.usd(held)} raised to USD {new}, decided by "
        f"{args.decided_by}; next: z4_run.py run --resume --out {out}"
    )
    return 0


def _unkept(argv: Sequence[str]) -> list[str]:
    """The options of a resume's command line that it does not take: its run keeps them."""

    taken = {"--resume", "--as-is", "--out", "--cap"}
    return sorted({w.split("=", 1)[0] for w in argv if w.startswith("--")} - taken)


def _stopped_unseen(error: Exception, out: Path) -> int:
    """An error of a protected run: its kind on the terminal, what it says only in the local
    run folder. A message or a traceback can hold a question, a family or commentary text, so
    it is not printed either when the run folder cannot take it (a full or unwritable volume).
    """

    kind = type(error).__name__
    detail = out / "error.txt"
    try:
        out.mkdir(parents=True, exist_ok=True)
        detail.write_text("".join(traceback.format_exception(error)), encoding="utf-8")
    except OSError as unwritten:
        print(
            f"stopped: {kind}; its message could not be written to {detail} "
            f"({type(unwritten).__name__}) and is not printed"
        )
        return 1
    print(f"stopped: {kind}; its message and traceback are in {detail}, not printed")
    return 1


def _synthetic_command(args: argparse.Namespace, config: Mapping, out: Path) -> int:
    """The built-in development set, or a frozen ``dev`` set, over the synthetic corpus."""

    world = dev.world()
    if not args.devset:
        refused = _refused_set(
            args.questions, args.freeze_record, tier="dev", families=world.families
        )
        if refused:
            print(f"refused, nothing sent: {refused}")
            return 2
    models = _models(args, config)
    if models is None:
        return 2
    now = zr._now()
    if args.devset:
        questions, record, world = prepare_devset(out, now=now)
    else:
        questions, record = args.questions, args.freeze_record
    return _answer_and_judge(
        args,
        out,
        models,
        config=config,
        questions=questions,
        record=record,
        snapshot=world.snapshot,
        families=world.families,
        min_answers=zp.REFERENCE_MIN,
        now=now,
    )


def _protected_command(args: argparse.Namespace, config: Mapping, out: Path) -> int:
    """The test itself: a frozen ``primary`` set over the evaluation snapshot."""

    record = args.freeze_record or args.protected.with_name(
        f"{args.protected.stem}.freeze.json"
    )
    refused = _refused_set(args.protected, record, tier="primary", families=None)
    if refused is None and (args.index is None or not Path(args.index).is_file()):
        refused = (
            "--protected reads the evaluation index: give --index, the file "
            "z4_evaluation.py build wrote"
        )
    if refused is None and args.books is not None:
        try:
            zq.require_local(args.books)
        except zq.NotLocal:  # a cell of the books is named by its question
            refused = (
                "--books lies in the repository outside its local folder: the books of a "
                "protected run name its questions"
            )
    if refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    try:
        index = ze.open_index(args.index, ze.e5())
    except (ze.NoEmbedder, zq.NotLocal) as closed:  # about the model or the path, no content
        print(f"refused, nothing sent: {closed}")
        return 2
    try:
        try:
            # a revision with the pinned 2027 commentary is read for a set that asks on a
            # curated 2027 family, and for no other set
            frozen = zq.load_frozen(args.protected, record, None)
            snapshot = ze.evaluation_snapshot(index, curated=frozen)
        except ze.NoEvaluationRevision as none:
            print(f"refused, nothing sent: {none}")
            return 2
        uncovered = _uncovered(frozen, snapshot)
        if uncovered:  # before a pot is touched: such a question would be scored without evidence
            print(
                f"refused, nothing sent: {uncovered} question(s) of the set ask for an "
                "edition the evaluation index holds no commentary of (not named here)"
            )
            return 2
        models = _models(args, config)
        if models is None:
            return 2
        return _answer_and_judge(
            args,
            out,
            models,
            config=config,
            questions=args.protected,
            record=record,
            snapshot=snapshot,
            families=None,  # the frozen split decides every family's role
            min_answers=zp.MIN_ANSWERS,
            now=zr._now(),
        )
    finally:
        index.close()


def _uncovered(frozen: zq.FrozenSet, snapshot: zr.Snapshot) -> int:
    """How many questions of the frozen set name an edition the snapshot holds no commentary
    of: a curated 2027 edition of an index that was not built for the set, or a date a
    commentary only stays effective on."""

    held = {passage["edition"] for passage in snapshot.passages.values()}
    return sum(1 for question in frozen.questions if not set(question.editions) <= held)


def _models(args: argparse.Namespace, config: Mapping) -> tuple | None:
    """The live generator, the judges and variant C's extractor; None after saying why not."""

    try:
        generator, judges = _live(args, config)
    except ImportError as error:
        print(
            f"refused, nothing sent: {error.name} is not installed; run with the ingestion "
            f"extras ai and trace and --with '{LITELLM}'"
        )
        return None
    try:
        extractor = zl.extractor(
            args.extractor,
            adapter=args.extractor_adapter,
            max_tokens=args.extractor_max_tokens,
            **({"model": args.extractor_model} if args.extractor_model else {}),
        )
    except zl.ExtractorNotConfigured as unnamed:
        print(f"refused, nothing sent: {unnamed}")
        return None
    except ImportError as error:
        print(
            f"refused, nothing sent: {error.name} is not installed; the {args.extractor} "
            "extractor runs a local MLX model (mlx-lm, Apple silicon)"
        )
        return None
    return generator, judges, extractor


def _answer_and_judge(  # noqa: PLR0913 - one run's set, snapshot and models
    args: argparse.Namespace,
    out: Path,
    models: tuple,
    *,
    config: Mapping,
    questions: Path,
    record: Path,
    snapshot: zr.Snapshot,
    families: Mapping[str, Mapping] | None,
    min_answers: int,
    now: str,
) -> int:
    generator, judges, extractor = models
    folder = Path(args.books or out / "books").resolve()  # a resume may start elsewhere
    books, judge_books = provider_books(config, args.caps, folder)
    refused = _refused_books(_ledgers(books, judge_books))
    if refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    resumed = args.resumed
    run_id = resumed["run_id"] if resumed else f"z4-{zr._stamp()}-{secrets.token_hex(3)}"
    now = resumed["created_at"] if resumed else now
    out.mkdir(parents=True, exist_ok=True)
    _write(
        out / STATE,
        {
            "format": STATE_FORMAT,
            "run_id": run_id,
            "created_at": now,
            "seed": args.seed,
            "set": {
                "protected": args.protected is not None,
                "questions": str(Path(questions).resolve()),
                "freeze_record": str(Path(record).resolve()),
                "index": None if args.index is None else str(Path(args.index).resolve()),
            },
            "judges": str(
                Path(args.judges or (PROTECTED_JUDGES if args.protected else JUDGES)).resolve()
            ),
            "books": str(folder),
            "caps": {provider: str(usd) for provider, usd in sorted(args.caps.items())},
            "options": {
                name: str(v.resolve()) if isinstance(v := getattr(args, name), Path) else v
                for name in KEPT
            },
        },
    )
    summary = run(
        questions,
        record,
        snapshot=snapshot,
        families=families,
        generator=generator,
        extractor=extractor,
        books=books,
        judge_books=judge_books,
        out=out,
        seed=args.seed,
        now=now,
        run_id=run_id,
        reference_size=args.reference_size,
        resume=resumed is not None,
        as_is=args.as_is,
        settings=zr.Settings(
            max_input_tokens=args.max_input_tokens,
            decoding=zr.Decoding(
                temperature=None,
                seed=None,
                max_output_tokens=args.max_output_tokens,
                pinned=(("effort", args.effort), ("thinking", "adaptive")),
            ),
        ),
        min_answers=min_answers,
        stability=args.stability,
        judge_input_tokens=args.judge_input_tokens,
        **judges,
    )
    _print_summary(summary, out)
    return 0 if _finished(summary) else 1


def _refused_set(
    questions: Path,
    record: Path | None,
    *,
    tier: str,
    families: Mapping[str, Mapping] | None,
) -> str | None:
    """Why a frozen set given as files is not run, or None.

    A command runs sets of one ``tier``: ``--questions`` a ``dev`` set over the synthetic
    families (the one corpus it wires for them), ``--protected`` the ``primary`` set over the
    frozen split (``families`` None). The tier is read from the freeze record first, and the
    question file of another tier stays unopened. No message names a question, a family, an
    edition or a word of the set: a refusal is printed, and it may be the test's (issue #114).
    """

    option, runs = {
        "dev": ("--questions", "runs a dev set over the synthetic corpus only"),
        "primary": ("--protected", "runs the test, a primary set, only"),
    }[tier]
    if record is None:
        return f"{option} is given together with its --freeze-record"
    try:
        recorded = zq.recorded_tier(record)
    except (OSError, ValueError):
        return "--freeze-record is not the freeze record of a question set"
    if recorded != tier:  # decided from the record: the question file stays unopened
        return f"the freeze record names a {recorded} set; {option} {runs}"
    try:
        frozen = zq.load_frozen(questions, record, families)
    except zq.QuestionSetChanged:
        return "the question file does not match its freeze record"
    except zq.QuestionSetInvalid as invalid:
        corpus = "the synthetic corpus" if families is not None else "the frozen split"
        return (
            f"the question file is not a {tier} set of {corpus} "
            f"({len(invalid.problems)} finding(s), not printed)"
        )
    except (OSError, ValueError):
        return "the question file or its freeze record cannot be read"
    if frozen.tier != tier:  # a record changed by hand: the file's own tier still decides
        return "the question file and its freeze record name different tiers"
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
    if summary["packet"] is None and matrix["stopped"]:
        print(
            "no packet: the matrix stopped before its end. Raise the cap with z4_run.py "
            f"amend-cap --out {out} --provider <provider> --usd <USD> --decided-by <who> "
            f"--reason <why>, then z4_run.py run --resume --out {out}; or pack and judge what "
            f"it answered with z4_run.py run --resume --as-is --out {out}"
        )
    elif summary["packet"] is None:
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
    print(
        f"cost: generator USD {zb.usd(cost['generator_micro_usd'])}, judges USD "
        f"{zb.usd(cost['judges_micro_usd'])}, total USD {zb.usd(cost['total_micro_usd'])}"
    )
    for name, ledger in cost["ledgers"].items():
        print(
            f"{_label(name)}: this run USD {zb.usd(ledger['run_micro_usd'])}, in all USD "
            f"{zb.usd(ledger['all_micro_usd'])} of its cap USD {zb.usd(ledger['pot_micro_usd'])}"
        )
    if _finished(summary):
        print(f"written to {out}; next: z4_run.py report --out {out}")
    elif summary["packet"] is not None:
        print(
            f"written to {out}; a judge stopped: raise its provider's cap with z4_run.py "
            f"amend-cap and finish with z4_run.py run --resume --out {out}; or let every "
            f"judge whose cap allows it judge on with z4_run.py run --resume --as-is --out {out}"
        )


def _report_command(args: argparse.Namespace) -> int:
    if (args.reference is None) != (args.register is None):
        print("refused: give --reference and --register together")
        return 2
    try:
        result = report(args.out, reference=args.reference, register=args.register)
    except (ReferenceMissing, AlreadyUnblinded, zq.NotLocal) as refused:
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
    # a family's row is a fact of the test material: it stays in the local file
    folder = zq.require_local(args.out)
    print(
        f"scores per family: {folder / FAMILIES} and {folder / FAMILIES_TABLE} "
        "(local, not printed)"
    )
    return 0


def _register_control_command(args: argparse.Namespace) -> int:
    try:
        written = register_control(
            args.packet,
            args.key,
            judges=args.judges,
            agreement=args.agreement,
            editions=args.editions,
            now=zr._now(),
        )
    except (ControlRefused, zq.NotLocal) as refused:
        print(f"refused, nothing written: {refused}")
        return 2
    except (OSError, ValueError, LookupError, TypeError) as unread:
        print(f"refused, nothing written: {type(unread).__name__}: {unread}")
        return 2
    held = _read(written)
    print(
        f"registered {written}: packet {held['packet']['packet_id']} "
        f"({held['packet']['answers']} answers, SHA-256 {held['packet']['sha256']}), key "
        f"SHA-256 {held['key']['sha256']}, judges SHA-256 {held['judges']['sha256']}, "
        f"agreement of run {held['agreement']['run_id']} with {held['agreement']['rater']}"
    )
    print(f"next: z4_run.py judge-control --register {written} --out <empty local folder>")
    return 0


def _judge_control_command(args: argparse.Namespace) -> int:
    """The registered control, judged; every refusal before anything is sent or written."""

    try:
        held, _, _ = _registered(args.register)
        config = load_judges(Path(held["judges"]["file"]))
    except ControlRefused as refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    except (OSError, ValueError, LookupError, TypeError) as unread:
        print(f"refused, nothing sent: {args.register} is unreadable ({type(unread).__name__})")
        return 2
    providers = sorted(set(_billed(config).values()))
    unused = sorted(set(args.given_caps) - set(providers))
    if unused:
        print(f"refused, nothing sent: --cap {', '.join(unused)}: no judge is billed by it")
        return 2
    caps = {
        **{p: Decimal(CAPS_USD[p]) for p in providers if p in CAPS_USD},
        **args.given_caps,
    }
    uncapped = sorted(set(providers) - set(caps))
    if uncapped:
        print(f"refused, nothing sent: no cap for {', '.join(uncapped)}")
        return 2
    if args.estimate:
        return _control_estimate(args, held, config, caps)
    needed = sorted({j["key"] for kind in ("typed", "reasoning") for j in config[kind]})
    missing = [name for name in needed if not os.environ.get(name)]
    if missing:
        print(f"refused, nothing sent: not set: {', '.join(missing)}")
        return 2
    try:
        out = zq.require_local(args.out)
    except zq.NotLocal as refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    if out.exists() and any(out.iterdir()):
        print(f"refused, nothing sent: {out} is not empty")
        return 2
    books = judges_ledgers(config, caps, out / "books")
    refused = _refused_books(books.values())
    if refused:
        print(f"refused, nothing sent: {refused}")
        return 2
    try:
        judges = _live_judges(config)
    except ImportError as error:
        print(f"refused, nothing sent: {error.name} is not installed; run with --with '{LITELLM}'")
        return 2
    run_id = f"z4-control-{zr._stamp()}-{secrets.token_hex(3)}"
    try:
        result = judge_control(
            args.register,
            out,
            judge_books=books,
            run_id=run_id,
            now=zr._now(),
            judge_input_tokens=args.judge_input_tokens,
            **judges,
        )
    except Exception as error:  # noqa: BLE001 - its message may quote the packet
        return _stopped_unseen(error, out)
    _print_control(result, out)
    return 1 if any(judge["stopped"] for judge in result["judges"].values()) else 0


def _print_control(result: Mapping, out: Path) -> None:
    """Counts, rates, decisions and cost: no answer, no verdict of a single answer."""

    print(f"control run {result['run_id']}: every answer expected {result['expected']}")
    for name, judge in result["judges"].items():
        rates = judge["false_acceptance"]
        print(
            f"judge {name} ({judge['model']}): {judge['counts']}, {judge['valid']} valid; "
            f"false acceptance ja {rates['ja_only']}, ja+teilweise {rates['ja_teilweise']}; "
            f"kappa against the reference {judge['kappa']}; meets the thresholds: "
            + ", ".join(
                f"{rule} {decision['reliable']}" for rule, decision in judge["decision"].items()
            )
            + f"; {judge['calls']} calls, USD {zb.usd(judge['cost_micro_usd'])}"
            + (f", stopped: {judge['stopped']}" if judge["stopped"] else "")
        )
    cost = result["cost"]
    print(f"cost: judges USD {zb.usd(cost['judges_micro_usd'])}")
    for name, ledger in cost["ledgers"].items():
        print(
            f"{_label(name)}: this run USD {zb.usd(ledger['run_micro_usd'])} of its cap USD "
            f"{zb.usd(ledger['pot_micro_usd'])}"
        )
    print(f"written to {out / CONTROL}")


def _estimate_command(args: argparse.Namespace) -> int:
    """The estimate of a frozen set's run, read from its freeze record alone: the question
    file stays unopened. A ``primary`` set takes the protected run's judges."""

    try:
        tier = zq.recorded_tier(args.freeze_record)
        questions = _read(args.freeze_record)["questions"]
        if isinstance(questions, bool) or not isinstance(questions, int) or questions < 1:
            raise ValueError("no question count")
    except (OSError, ValueError, LookupError):
        print("refused: --freeze-record is not the freeze record of a question set")
        return 2
    judges = args.judges or (PROTECTED_JUDGES if tier == "primary" else JUDGES)
    try:
        config = load_judges(judges)
    except (OSError, ValueError, LookupError, TypeError):
        print("refused: --judges is not a judges file in USD")
        return 2
    try:
        caps = {**{p: Decimal(usd) for p, usd in CAPS_USD.items()}, **parse_caps(args.cap)}
        result = estimate(
            config,
            questions=questions,
            # the effort changes no ceiling: the output allowance bounds thinking and answer
            generator=zl.ClaudeGenerator(None, effort="high"),
            settings=zr.Settings(
                max_input_tokens=args.max_input_tokens,
                decoding=zr.Decoding(
                    temperature=None, seed=None, max_output_tokens=args.max_output_tokens
                ),
            ),
            judge_input_tokens=args.judge_input_tokens,
            typed_requests=args.typed_requests,
            stability=args.stability,
            caps=caps,
            reference_size=args.reference_size,
        )
    except ValueError as error:
        print(f"refused: {error}")
        return 2
    _print_estimate(result, judges=Path(judges).name)
    return 0


def _print_estimate(result: Mapping, *, judges: str) -> None:
    gen = result["generator"]
    print(
        f"estimate, no call sent: {result['questions']} questions under A, B and C: "
        f"{result['answers']} answers, {result['judged']} judged"
    )
    print(
        "every call at the ceiling the books reserve it at, standard rates of "
        f"pricing.json and {judges}; an upper bound, not a forecast"
    )
    print(
        f"generator {gen['model']} ({gen['provider']}): {gen['calls']} calls at most, "
        f"USD {zb.usd(gen['per_call_micro_usd'])} each, USD {zb.usd(gen['ceiling_micro_usd'])}"
    )
    _print_bounds(result)


def _control_estimate(
    args: argparse.Namespace, held: Mapping, config: Mapping, caps: Mapping[str, Decimal]
) -> int:
    try:
        result = estimate_judges(
            config,
            answers=held["packet"]["answers"],
            judge_input_tokens=args.judge_input_tokens,
            typed_requests=args.typed_requests,
            caps=caps,
        )
    except ValueError as error:
        print(f"refused: {error}")
        return 2
    print(
        f"estimate, no call sent: {result['answers']} answers of the control packet, "
        "each judged once by every judge"
    )
    print(
        "every call at the ceiling the books reserve it at, standard rates of "
        f"{Path(held['judges']['file']).name}; an upper bound, not a forecast"
    )
    _print_bounds(result)
    return 0


def _print_bounds(result: Mapping) -> None:
    """Each judge's ceiling, each provider's ceiling, cap and bound, and the total."""

    for name, judge in result["judges"].items():
        unit = (
            f"{judge['calls']} calls"
            if judge["kind"] == "reasoning"
            else f"{judge['calls']} requests ({result['typed_requests_per_answer']} per answer,"
            " an assumption)"
        )
        print(
            f"judge {name} {judge['model']} ({judge['provider']}, {judge['kind']}): {unit}, "
            f"USD {zb.usd(judge['per_call_micro_usd'])} each, "
            f"USD {zb.usd(judge['ceiling_micro_usd'])}"
        )
    assumed = (
        f"if a typed judge sends at most {result['typed_requests_per_answer']} requests per answer"
    )
    for provider, row in result["providers"].items():
        print(
            f"{provider} ({', '.join(row['models'])}): ceiling USD "
            f"{zb.usd(row['ceiling_micro_usd'])}"
            + (f", {assumed}" if row["conditional"] else "")
            + f"; cap USD {zb.usd(row['cap_micro_usd'])}; at most USD "
            f"{zb.usd(row['bound_micro_usd'])}"
            + (" whatever it sends" if row["conditional"] else "")
            + ("" if row["fits"] else "; the cap is reached before every call fits at its ceiling")
        )
    print(
        f"total: at most USD {zb.usd(result['total_micro_usd'])}, whatever a typed judge sends"
    )


def main(argv: list[str] | None = None) -> int:
    """``run`` a frozen set live, or ``report`` a finished run.

    The set is the built-in development set (``--devset``) or a frozen ``dev`` set given as
    files (``--questions`` with ``--freeze-record``), both over the synthetic corpus, or the
    test itself: a frozen ``primary`` set over the evaluation index (``--protected`` with
    ``--index``).

    Exit 2 when the command is refused before anything is sent, 1 when the run stopped early:
    the matrix, a missing packet, a judge the pot stopped in either pass, or an error of a
    protected run.
    """

    parser = argparse.ArgumentParser(description="Z4: answer, judge and report.")
    sub = parser.add_subparsers(dest="command", required=True)
    live = sub.add_parser("run", help="answer under A, B and C and let the judges score")
    which = live.add_mutually_exclusive_group()
    which.add_argument(
        "--devset", action="store_true", help="the built-in synthetic development set"
    )
    which.add_argument(
        "--questions", type=Path, help="a frozen dev set over the synthetic corpus"
    )
    which.add_argument(
        "--protected",
        type=Path,
        metavar="FROZEN_QUESTIONS",
        help="the test: a frozen primary set over the evaluation index (--index)",
    )
    live.add_argument(
        "--freeze-record",
        type=Path,
        help="the set's freeze record; --protected looks for <name>.freeze.json beside it",
    )
    live.add_argument("--index", type=Path, help="the evaluation index (z4_evaluation.py build)")
    live.add_argument("--out", type=Path, required=True, help="an empty local folder")
    live.add_argument(
        "--cap",
        action="append",
        default=[],
        metavar="PROVIDER=USD",
        help="the most a provider may bill, once per provider; default "
        + ", ".join(f"{p}={usd}" for p, usd in CAPS_USD.items()),
    )
    live.add_argument(
        "--judges",
        type=Path,
        default=None,
        help=f"the judges file; default {JUDGES.name}, --protected: {PROTECTED_JUDGES.name}",
    )
    live.add_argument("--effort", help="the generator's effort")
    live.add_argument("--max-input-tokens", type=int, default=zr.Settings().max_input_tokens)
    live.add_argument(
        "--max-output-tokens", type=int, default=zr.Decoding().max_output_tokens
    )
    live.add_argument("--judge-input-tokens", type=int, default=80_000)
    live.add_argument(
        "--extractor",
        choices=zl.EXTRACTORS,
        default="regex",
        help="variant C's extractor: the Z3 regex arm, the prompted base model or a LoRA adapter",
    )
    live.add_argument(
        "--extractor-model", default=None, help="the MLX base model; default: the Z3 model"
    )
    live.add_argument("--extractor-adapter", type=Path, default=None, help="the adapter folder")
    live.add_argument(
        "--extractor-max-tokens", type=int, default=None, help="new tokens per sentence"
    )
    live.add_argument("--stability", type=int, default=0, help="answers judged twice")
    live.add_argument(
        "--reference-size",
        type=int,
        default=None,
        help=f"answers the human reference rates, {zp.REFERENCE_MIN} to {zp.REFERENCE_MAX}; "
        f"default {zp.REFERENCE_DEFAULT}, one per question, or all answers if fewer",
    )
    live.add_argument(
        "--seed", default=None, help="the blind order's seed; --protected: drawn afresh"
    )
    live.add_argument(
        "--resume",
        action="store_true",
        help=f"continue the stopped run in --out with its own set and options ({STATE})",
    )
    live.add_argument(
        "--as-is",
        action="store_true",
        help="with --resume: pack and judge what a stopped matrix answered, run no more cells",
    )
    live.add_argument(
        "--books",
        type=Path,
        default=None,
        help="default: <out>/books; with --protected a folder outside the repository",
    )
    raise_ = sub.add_parser(
        "amend-cap", help="record a provider's raised cap for a run's resume; nothing sent"
    )
    raise_.add_argument("--out", type=Path, required=True, help="the stopped run's folder")
    raise_.add_argument("--provider", required=True, help="the provider, as --cap names it")
    raise_.add_argument("--usd", required=True, help="its new cap in USD")
    raise_.add_argument("--decided-by", required=True, help="who decided it")
    raise_.add_argument("--reason", required=True, help="why")
    told = sub.add_parser("report", help="scores per variant and the judges' agreement")
    told.add_argument("--out", type=Path, required=True, help="a finished run's folder")
    told.add_argument("--reference", type=Path, default=None)
    told.add_argument("--register", type=Path, default=None)
    bound = sub.add_parser(
        "estimate", help="the most a run of a frozen set can cost, per provider; nothing sent"
    )
    bound.add_argument(
        "--freeze-record", type=Path, required=True, help="the set's freeze record (read alone)"
    )
    bound.add_argument(
        "--judges", type=Path, default=None, help="default as for run: by the record's tier"
    )
    bound.add_argument(
        "--cap",
        action="append",
        default=[],
        metavar="PROVIDER=USD",
        help="a provider's cap, as for run; default "
        + ", ".join(f"{p}={usd}" for p, usd in CAPS_USD.items()),
    )
    bound.add_argument("--max-input-tokens", type=int, default=zr.Settings().max_input_tokens)
    bound.add_argument(
        "--max-output-tokens", type=int, default=zr.Decoding().max_output_tokens
    )
    bound.add_argument("--judge-input-tokens", type=int, default=80_000)
    bound.add_argument("--stability", type=int, default=0, help="answers judged twice")
    bound.add_argument(
        "--reference-size",
        type=int,
        default=zp.REFERENCE_DEFAULT,
        help="answers the human reference rates, as the run's option: bounds --stability",
    )
    bound.add_argument(
        "--typed-requests",
        type=int,
        default=TYPED_REQUESTS,
        help="typed requests per answer: an assumption, the answers decide the real count",
    )
    fix = sub.add_parser(
        "register-control",
        help="fix a control packet, its key, the judges and their agreement with the "
        "reference by SHA-256, before any judge runs; nothing sent",
    )
    fix.add_argument("--packet", type=Path, required=True, help="the control packet")
    fix.add_argument(
        "--key", type=Path, required=True, help="the key of its planted errors: hashed only"
    )
    fix.add_argument(
        "--agreement",
        type=Path,
        required=True,
        help="the report.json of the run whose judges were measured against the reference",
    )
    fix.add_argument(
        "--edition",
        dest="editions",
        action="append",
        required=True,
        help="an edition the typed judges may name, as that run offered them; once each",
    )
    fix.add_argument("--judges", type=Path, default=PROTECTED_JUDGES)
    control = sub.add_parser(
        "judge-control",
        help="let the registered judges judge a registered control packet; nothing generated",
    )
    control.add_argument(
        "--register", type=Path, required=True, help="the registration register-control wrote"
    )
    control.add_argument("--out", type=Path, help="an empty local folder; not with --estimate")
    control.add_argument(
        "--cap",
        action="append",
        default=[],
        metavar="PROVIDER=USD",
        help="the most a judges' provider may bill, once per provider; default as for run",
    )
    control.add_argument("--judge-input-tokens", type=int, default=80_000)
    control.add_argument(
        "--estimate", action="store_true", help="the most it can cost, per provider; nothing sent"
    )
    control.add_argument(
        "--typed-requests",
        type=int,
        default=TYPED_REQUESTS,
        help="with --estimate: typed requests per answer, an assumption",
    )
    args = parser.parse_args(argv)
    if args.command == "register-control":
        return _register_control_command(args)
    if args.command == "judge-control":
        try:
            args.given_caps = parse_caps(args.cap)
        except ValueError as bad:
            control.error(str(bad))
        if not args.estimate and args.out is None:
            control.error("give --out, or --estimate")
        return _judge_control_command(args)
    if args.command == "estimate":
        return _estimate_command(args)
    if args.command == "amend-cap":
        return _amend_cap_command(args)
    if args.command != "run":
        return _report_command(args)
    protected = args.protected is not None
    try:
        args.given_caps = parse_caps(args.cap)
    except ValueError as bad:
        live.error(str(bad))
    args.resumed = None
    if args.as_is and not args.resume:
        live.error("--as-is continues a stopped run: give it with --resume")
    if args.resume:
        unkept = _unkept(sys.argv[1:] if argv is None else argv)
        if unkept:
            live.error(
                f"a resumed run keeps its set and options ({STATE}); not taken: "
                + ", ".join(unkept)
            )
        return _resume_command(args)
    if not (args.devset or args.questions or protected):
        live.error("one of the arguments --devset --questions --protected is required")
    if args.reference_size is not None and not (
        zp.REFERENCE_MIN <= args.reference_size <= zp.REFERENCE_MAX
    ):
        live.error(f"--reference-size: {zp.REFERENCE_MIN} to {zp.REFERENCE_MAX} answers")
    args.caps = {**{p: Decimal(usd) for p, usd in CAPS_USD.items()}, **args.given_caps}
    if args.seed is None:
        args.seed = secrets.token_hex(16) if protected else "z4-devset"
    if args.effort is None:  # no default for a value that is a decision
        live.error("the following arguments are required: --effort")
    return _run_command(args)


if __name__ == "__main__":
    raise SystemExit(main())
