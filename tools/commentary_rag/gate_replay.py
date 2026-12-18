"""Offline replay of recorded answers through the release gate (issue #182): no model is called.

Three things are read back through ``answer_gate.gate``, the function the API uses:

* the two live runs of 14 December 2026 (question 4700.00, Claude route);
* the 174 labelled statements of the calibration set (#176, ``claim_calibration``), with the
  labels of the local model comparison (#174) and the recorded verdicts of luna and astra;
* mutations of every released claim: a number changed to one that is in none of its sources
  (class 1), and a number swapped with another number of the same sources (class 2, an assignment
  error, which the guard is not expected to see).

``inputs.json`` holds what the replay needs beside the committed labels and verdicts: the briefs
as the import stored them, the commentary passages the runs were given, and the raw live runs.

    python tools/commentary_rag/gate_replay.py report --write <new file>
    python tools/commentary_rag/gate_replay.py fixture   # the console's mock answers
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from functools import cache
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import claim_calibration
import claim_verifier as cv
import number_guard
import second_check

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "docs/evidence"
INPUTS = EVIDENCE / "2026-12-15-verify-display/replay/inputs.json"
LABELS = EVIDENCE / "2026-12-13-local-model-comparison/results.json"
VERDICTS = EVIDENCE / "2026-12-14-claim-verifier-calibration/results.json"
MEASUREMENT = EVIDENCE / "2026-12-17-confirm-strict/measurement"  # of #204, the last one before
PINS = MEASUREMENT / "pins.json"  # SHA-256 of each file of a measurement before #204, by path
TODAY = EVIDENCE / "2026-12-17-foreign-reason/measurement"  # of #192, the last one before
LAST_PINS = TODAY / "pins.json"  # the same of each file of MEASUREMENT
NOW = EVIDENCE / "2026-12-18-true-reason/measurement"  # of #207 and #211, the last one before
NOW_PINS = NOW / "pins.json"  # the same of each file of MEASUREMENT and TODAY, read from 5f8424f
VISIBLE = EVIDENCE / "2026-12-18-visible-measure"  # of #217: its exports, read from 7bbc23b
CORE = EVIDENCE / "2026-12-18-demo-core/measurement"  # of F07 of the review of 352d7ce
CORE_PINS = CORE / "pins.json"  # the same of each file of NOW and VISIBLE, read from 7bbc23b
MEASURED = CORE / "new"  # today's figures: a folder with one subfolder per evidence page
CONSOLE = ROOT / "apps/tarifguard/tests/fixtures/analyst-gate.json"
JUDGES = {"luna": 0.9, "astra": 0.9}  # the product's default set and thresholds
RUN_2 = "ca-20261214T232220Z-a8be2e43"
REFUSED = {  # hand-written: a wrong number, a wrong direction, no citation, a wrong address (#189)
    "claims": [
        {
            "text": "Die Reduktion spart jährlich rund 52,5 Millionen Franken.",
            "citations": ["2026-07-01/p4/s2.4/3"],
        },
        {
            "text": "Die Auftragstaxe (Position 4700.00) steigt von 16.6 TP auf 21.6 TP.",
            "citations": ["2026-07-01/p6/s2.5/5"],
        },
        {"text": "Die Laboratorien begrüssen die Anpassung.", "citations": []},
        {
            "text": "Abschnitt 2.5 nennt Einsparungen von jährlich rund 85 Millionen Franken.",
            "citations": ["2026-07-01/p4/s2.4/1"],
        },
        {
            "text": "Die Passage 2026-07-01/p6/s2.5/5 nennt jährlich rund 85 Millionen Franken.",
            "citations": ["2026-07-01/p6/s2.5/5", "2026-07-01/p4/s2.4/1"],
        },
    ],
    "missing_evidence": ["Eine Aussage der Laboratorien fehlt."],
}
SECOND_CHECK_RUN = "ca-20261215T233050Z-905ac164"  # S2: one statement the second judge withholds
WITHOUT_PLACE = [  # hand-written beside it: a date the five starting passages did not hold
    {"position": "4700.00", "passage_id": "2026-07-01/p5/s2.4/3", "reason": "no free place"}
]
AMENDMENT_ONLY = {  # a sentence the model wrote live without a citation (issue #194, sheet row 3.2)
    "claims": [
        {"text": "Die Position 1006.00 sinkt von 47.7 TP auf 38.2 TP.", "citations": []},
    ],
    "missing_evidence": [],
}
TABLE = "2026-07-01/p5/s2.4/1"  # the commentary's table that names 1006.00 without its step
QUESTIONS = {  # the positions each question of the comparison names
    "Q1": ("4700.00",),
    "Q2": ("4700.00", "1368.00"),
    "Q3": ("4700.00", "1368.00", "6107.35"),
}


class RecordedJudge:
    """A judge that answers as it did in a recorded run: ``rows`` gives its verdict per statement
    key. A statement without a recorded verdict has no reading, so it confirms nothing."""

    timeout_s = 5.0

    def __init__(self, name: str, threshold: float, rows: Mapping[str, Mapping]) -> None:
        self.name, self.model, self.threshold, self.rows = name, f"recorded/{name}", threshold, rows

    def judge(self, items: Sequence[cv.Item], texts: Mapping[str, str]) -> cv.JudgeRun:
        """The recorded verdict as a reading of every group of the statement."""
        readings = {}
        for item in items:
            row = self.rows.get(item.key) or {"relation": None, "reason": "no_answer"}
            spread = None
            if row["relation"] == "contradicts":
                spread = {"supports": 0.0, "contradicts": row["probability"], "says_nothing": 0.0}
            elif row["relation"]:  # the recorded probability is that of a confirmation
                spread = {"supports": row["probability"], "contradicts": 0.0, "says_nothing": 0.0}
            readings[item.key] = [cv.Reading(g, spread, row.get("reason")) for g in item.groups]
        return cv.JudgeRun(self.name, self.model, readings, calls=1)


def allow(*targets: Path) -> None:
    """Refuse a report's target in an earlier measurement: its files (PINS, LAST_PINS) and the
    folders that hold them stay as they were measured, under any name that leads there."""
    pinned = json.loads(PINS.read_text(encoding="utf-8"))
    closed = {LAST_PINS, MEASUREMENT, NOW_PINS, TODAY, CORE_PINS, NOW, VISIBLE}
    closed |= {EVIDENCE / name for name in json.loads(LAST_PINS.read_text(encoding="utf-8"))}
    closed |= {EVIDENCE / name for name in json.loads(NOW_PINS.read_text(encoding="utf-8"))}
    closed |= {EVIDENCE / name for name in json.loads(CORE_PINS.read_text(encoding="utf-8"))}
    closed |= {EVIDENCE / name for group in pinned.values() for name in group}
    closed |= {EVIDENCE / Path(name).parts[0] for name in pinned["archive"]}
    for target in targets:
        for place in (target.resolve(), *target.resolve().parents):
            if place in closed or (place.exists() and any(place.samefile(c) for c in closed)):
                raise SystemExit(
                    f"{target}: an earlier measurement stays as it was measured; give another target"
                )


def write(files: Mapping[Path, str]) -> None:
    """Write all files of a report, or none when one of them is refused (``allow``)."""
    allow(*files)
    for target, text in files.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


@cache
def inputs() -> dict:
    """The committed inputs, with the passages as the records the agent was given."""
    read = json.loads(INPUTS.read_text(encoding="utf-8"))
    read["records"] = {pid: {"passage_id": pid, **p} for pid, p in read["passages"].items()}
    return read


def recorded(verdicts: Mapping[str, Mapping[str, Mapping]]) -> list[RecordedJudge]:
    """Both judges, from ``{statement key: {judge: verdict}}``."""
    return [
        RecordedJudge(name, t, {k: v[name] for k, v in verdicts.items() if name in v})
        for name, t in JUDGES.items()
    ]


def replay(  # noqa: PLR0913 - one recorded run: its answer, what it was given, its judges
    answer: Mapping,
    codes: Sequence[str],
    supplied: Sequence[str],
    judges: Sequence[cv.Judge],
    off_reason: str | None = None,
    *,
    records: Mapping[str, Mapping] | None = None,
    second: second_check.SecondCheck = second_check.BASELINE,
) -> answer_gate.Gated:
    """One recorded answer through the product's gate, over the passages the runs were given or
    over ``records`` (passage_replay: the same commentary cut again). The recorded runs had no
    second check, so they are read back without one unless ``second`` names it."""
    data = inputs()
    chosen = [data["positions"][c] for c in codes]
    return answer_gate.gate(
        answer,
        positions=[p["item"] for p in chosen],
        records=data["records"] if records is None else records,
        supplied=supplied,
        excerpts={c: [tuple(x) for x in data["positions"][c]["excerpts"]] for c in codes},
        anchors=[a for p in chosen for a in p["anchors"]],
        editions=data["editions"],
        earlier=data["earlier"],
        judges=judges,
        off_reason=off_reason,
        second=second,
    )


def live(
    run_id: str,
    *,
    source_check: bool = True,
    second: second_check.SecondCheck = second_check.BASELINE,
) -> answer_gate.Gated:
    """A live run of 14 December 2026, with its recorded verdicts or with no judge at all; it had no
    second check."""
    run = inputs()["live_runs"][run_id]
    judges = recorded({f"{s['where']}:{s['index']}": s["verdicts"] for s in run["statements"]})
    return replay(
        run["answer"],
        run["positions"],
        run["supplied"],
        judges if source_check else [],
        None if source_check else "no judge key set",
        second=second,
    )


def _response(run_id: str, gated: answer_gate.Gated, evidence: Mapping | None = None) -> dict:
    """A live run as the API would answer it now, through the API's own response model, with more
    ``evidence`` for a hand-written one."""
    import analyst_api  # noqa: PLC0415 - only the fixture needs the web framework

    data = inputs()
    frame = data["live_runs"][RUN_2]["response"]
    passages = [{**data["passages"][p["passage_id"]], **p} for p in frame["passages"]]
    searches = [
        {**s, "arguments": analyst_api._search_terms(s["arguments"])} for s in frame["searches"]
    ]
    source, again = (gated.verification[k] for k in ("source_check", "second_check"))
    if source["latency_s"] is not None:  # how long the replay took is no fact of the run
        source = {**source, "latency_s": 0.0}
    if again["latency_s"] is not None:
        again = {**again, "latency_s": 0.0}
    return analyst_api.AgentRunResponse(
        **{
            **frame,
            "passages": passages,
            "run_id": run_id,
            "searches": searches,
            "evidence": {**frame["evidence"], **(evidence or {})},
        },
        answer=gated.answer,
        verification={**gated.verification, "source_check": source, "second_check": again},
    ).model_dump(mode="json")


def _passages_run() -> dict:
    """The live run of issue #189 that the console's mock serves: its answer and verdicts through
    the gate over the product's own passages, in the response the API sent."""
    import passage_replay  # noqa: PLC0415 - it imports this module

    return passage_replay.console_run()


def _amendment_run() -> dict:
    """The console's case of a place that is the amendment alone: ``AMENDMENT_ONLY`` through the
    gate with two judges made to find nothing in the one passage, in the frame of run 2 without
    what that run did."""
    import passage_replay  # noqa: PLC0415 - it imports this module

    record = passage_replay.inputs()["after"][TABLE]
    silent = dict.fromkeys(JUDGES, {"relation": "says_nothing", "probability": 0.0})
    gated = replay(
        AMENDMENT_ONLY, ("1006.00",), [TABLE], recorded({"claims:0": silent}), records={TABLE: record}
    )
    made = _response("mock-nur-aenderungsdokument", gated)
    commentary = made["passages"][0]["document_sha256"]
    question = made["question"].replace("4700.00", "1006.00")
    keys = ("passage_id", "edition", "page", "section", "section_title", "text", "context")
    passage = {k: record[k] for k in keys}
    return {
        **made,
        "question": question,
        "passages": [{**passage, "document_sha256": commentary, "how": "brief", "rank": 1}],
        "searches": [],
        "calls": [],
        "attempts": [],
        "cost_usd": 0.0,
        "elapsed_ms": 0,
        "evidence": {
            **made["evidence"],
            "question": question,
            "facts": "Testdaten: keine Fakten gesendet.",
            "seeded": [TABLE],
            "searches": {"budget": 2, "service": 0, "model": 0, "left": 2},
        },
    }


def _second_check_run() -> dict:
    """The console's case of a statement the second check withholds: a live run about 1368.00 with
    the verdicts recorded for it (today's judges live, the second judge in pass 1 of S2), in the
    frame of run 2 without what that run did."""
    import facts_runs  # noqa: PLC0415 - these import this module
    import passage_replay  # noqa: PLC0415
    import second_check_replay  # noqa: PLC0415

    m, (run,) = (
        second_check_replay.measured("s2"),
        [r for r in facts_runs.runs() if r["run_id"] == SECOND_CHECK_RUN],
    )
    gated = facts_runs.replayed(
        run, second_check_replay.recorded("enforced", m, 1, SECOND_CHECK_RUN)
    )
    made, records = _response(SECOND_CHECK_RUN, gated), passage_replay.inputs()["after"]
    commentary = made["passages"][0]["document_sha256"]
    (code,) = run["positions"]
    question = made["question"].replace("4700.00", code)
    keys = ("passage_id", "edition", "page", "section", "section_title", "text", "context")
    supplied = [*run["start"], *([pid, "search"] for pid in run["found"])]
    return {
        **made,
        "created_at": run["created_at"],
        "question": question,
        "passages": [
            {k: records[pid].get(k) for k in keys}
            | {"document_sha256": commentary, "how": how, "rank": n if how != "search" else None}
            for n, (pid, how) in enumerate(supplied, start=1)
        ],
        "searches": [],
        "calls": [],
        "attempts": run["attempts"],
        "cost_usd": run["cost_usd"]["model"],
        "elapsed_ms": round(run["seconds"] * 1000),
        "evidence": {
            **made["evidence"],
            "question": question,
            "facts": "Nicht aufgezeichnet.",
            "seeded": [pid for pid, how in run["start"] if how == "brief"],
            "follow_ups": [],
            "searches": {"budget": 2, "service": 0, "model": 0, "left": 2},
        },
    }


def console_runs() -> dict:
    """The gated answers the console's mock serves (``CONSOLE``): live run 2 with its recorded
    verdicts, the same run without a judge, a hand-written answer of which nothing holds, a live
    run over the product's own passages, a sentence whose only place is the amendment, and a live
    run with a statement the second check withholds."""
    frame = inputs()["live_runs"][RUN_2]
    supports = {"relation": "supports", "probability": 1.0}
    keyed = {f"claims:{n}": dict.fromkeys(JUDGES, supports) for n in range(len(REFUSED["claims"]))}
    return {
        "_provenance": (
            "Written by tools/commentary_rag/gate_replay.py fixture; test_gate_replay.py fails when "
            "it differs. run_2 and run_2_source_check_off: live run "
            f"{RUN_2} (Claude route) read back through the release gate (answer_gate.gate), with its "
            "recorded verdicts and with no judge. nothing_released: hand-written claims and a "
            "hand-written date without a place in the same frame, both judges made to support the "
            "claims (no model call). passages: a live run of "
            "issue #189 over the product's own passages (passage_replay.console_run). "
            "amendment_only: one sentence on 1006.00 without a citation, as the model wrote it in live "
            "run ca-20261215T233231Z-f1a3372b, both judges made to find nothing (issue #194, no model "
            "call): its place is the amendment. second_check: live run "
            f"{SECOND_CHECK_RUN} (Claude route) with its recorded verdicts, read back in the mode "
            "«enforced» with the verdicts the second judge gave on these statements a day later in "
            "pass 1 of S2 (issue #184). Verdicts of the second judge: second_check recorded; every "
            "other run absent (mode «baseline», as they ran). None of these runs is a live run in "
            "the mode «enforced»."
        ),
        "run_2": _response(RUN_2, live(RUN_2)),
        "run_2_source_check_off": _response(RUN_2, live(RUN_2, source_check=False)),
        "nothing_released": _response(
            "mock-nichts-belegt",
            replay(REFUSED, frame["positions"], frame["supplied"], recorded(keyed)),
            {"dates_without_place": WITHOUT_PLACE},
        ),
        "passages": _passages_run(),
        "amendment_only": _amendment_run(),
        "second_check": _second_check_run(),
    }


def calibration(
    judged: Path = VERDICTS, records: Mapping[str, Mapping] | None = None
) -> Iterator[tuple[dict, answer_gate.Gated]]:
    """Every labelled run of the comparison with what the gate decides on it. The run's statements
    carry the label (``verdict``: T, D or F) and whether the code checks of its time showed it.
    ``judged`` holds the verdicts (a report of ``claim_calibration``)."""
    labels = json.loads(LABELS.read_text(encoding="utf-8"))["runs"]
    verdicts = json.loads(judged.read_text(encoding="utf-8"))["per_statement"]
    for run in labels:
        if not run["statements"]:
            continue
        keyed, answer = {}, {"claims": [], "missing_evidence": []}
        for s in run["statements"]:
            entries = answer[s["where"]]
            keyed[f"{s['where']}:{len(entries)}"] = verdicts[s["id"]]["verdicts"]
            s["key"] = (s["where"], len(entries))
            entries.append(
                {"text": s["text"], "citations": s["cites"]} if s["where"] == "claims" else s["text"]
            )
        codes = QUESTIONS[run["question"]]
        supplied = inputs()["supplied"][run["run_id"]]
        if records is not None:
            supplied = [pid for pid in supplied if pid in records]
        yield run, replay(answer, codes, supplied, recorded(keyed), records=records)


def half(run_ids: Sequence[str]) -> dict[str, str]:
    """The calibration's own halves (``claim_calibration.halves``) by run ID."""
    parts = claim_calibration.halves([SimpleNamespace(run_id=r) for r in run_ids])
    return {r.run_id: name for name, part in zip(("first", "second"), parts) for r in part}


def _outcome(row: Mapping) -> str:
    if row["released"]:
        return f"released_{row['confirmed_by']}"
    if row["cause"] in answer_gate.GUARD_CAUSES:
        return "number_not_in_citation"  # the table's one column for the number guard
    if row["cause"] == "missing_evidence":
        return row["cause"]
    return row["mark"]


OUTCOMES = (
    "released_judges",
    "released_brief",
    "unconfirmed",
    "withheld",
    "number_not_in_citation",
    "missing_evidence",
)


def confusion(rows: Sequence[Mapping]) -> dict:
    """Outcomes per label, over the statements the code checks of #174 showed and over all."""

    def table(chosen) -> dict:
        out = {label: dict.fromkeys(OUTCOMES, 0) for label in "TDF"}
        for r in chosen:
            out[r["label"]][r["outcome"]] += 1
        return {
            label: {
                "n": sum(cells.values()),
                "released": cells["released_judges"] + cells["released_brief"],
                **cells,
            }
            for label, cells in out.items()
        }

    return {"shown_by_174": table([r for r in rows if r["shown"]]), "all": table(rows)}


# --- the mutations of released claims ------------------------------------------------------------

ABSENT = ("7", "13", "37.4", "433", "1729")  # candidates for a number that is in no source


def _sources(text: str, citations: Sequence[str], codes: Sequence[str], confirmed) -> tuple:
    data = inputs()
    return (
        [data["records"][pid] for pid in citations],
        [data["positions"][c]["item"] for c in codes],
        confirmed,
    )


def mutations(
    text: str, citations: Sequence[str], codes: Sequence[str], confirmed: Sequence[str]
) -> Iterator[tuple[int, str, bool]]:
    """(class, mutated claim, caught by the guard) for each number of a released claim: class 1
    puts a number in its place that no source holds, class 2 another number of its sources."""
    cited, positions, by = _sources(text, citations, codes, confirmed)

    def missing(changed: str) -> bool:
        return bool(number_guard.missing(changed, cited, positions, confirmed=by))

    pool = sorted(
        {
            w
            for p in cited
            for w in number_guard.numbers(p["text"]).values.values()
            if re.fullmatch(r"[\d.,'’]+", w)
        }
    )
    blank = number_guard.DATE.sub(lambda m: " " * len(m[0]), text)
    for m in number_guard.NUMBER.finditer(blank):
        if number_guard.CODE.fullmatch(m[0]):
            continue
        absent = next(
            a
            for a in ABSENT
            if a != m[0] and number_guard.missing(f"{a} TP", cited, positions, confirmed=codes)
        )
        yield 1, (one := text[: m.start()] + absent + text[m.end() :]), missing(one)
        for other in pool:
            if number_guard.numbers(other).values.keys() != number_guard.numbers(m[0]).values.keys():
                two = text[: m.start()] + other + text[m.end() :]
                yield 2, two, missing(two)


# --- the report and the console's fixture ---------------------------------------------------------


def _rows(run: Mapping, gated: answer_gate.Gated) -> list[dict]:
    """Each labelled statement of a run with what the gate decided on it."""
    decided = {(r["where"], r["index"]): r for r in gated.protocol["gate"]["statements"]}
    part = half(list(inputs()["supplied"]))[run["run_id"]]
    return [
        {
            "id": s["id"],
            "half": part,
            "question": run["question"],
            "label": s["verdict"],
            "shown": s["check"] == "shown",
            "outcome": _outcome(row),
            "cause": row["cause"],
            "numbers": row.get("numbers") or [],
            "brief_stopped_at": (row.get("brief") or {}).get("word"),
        }
        for s in run["statements"]
        for row in (decided[s["key"]],)
    ]


def calibration_rows(judged: Path, records: Mapping[str, Mapping] | None = None) -> list[dict]:
    """The labelled statements under the verdicts of ``judged`` and the passages of ``records``."""
    return [row for run, gated in calibration(judged, records) for row in _rows(run, gated)]


def report() -> dict:
    """Everything the evidence page states about the replays."""
    live_runs, released = {}, []
    for run_id, run in inputs()["live_runs"].items():
        gated = live(run_id)
        live_runs[run_id] = {
            "summary": gated.verification["summary"],
            "statements": [_line(r) for r in gated.protocol["gate"]["statements"]],
        }
        released += [(run["positions"], c) for c in gated.answer["claims"]]
    rows = []
    for run, gated in calibration():
        rows += _rows(run, gated)
        released += [(QUESTIONS[run["question"]], c) for c in gated.answer["claims"]]
    caught = Counter()
    for codes, c in released:
        confirmed = [a["position"] for a in c["anchors"]]
        for kind, _, found in mutations(c["text"], c["citations"], codes, confirmed):
            caught[kind, found] += 1
    return {
        "versions": gated.verification["source_check"]["versions"],
        "judges": JUDGES,
        "live_runs": live_runs,
        "calibration": {
            part: confusion([r for r in rows if part in ("both", r["half"])])
            for part in ("first", "second", "both")
        },
        "guard": {
            "held_back_alone": dict(
                Counter(r["label"] for r in rows if r["outcome"] == "number_not_in_citation")
            ),
            "released_claims": len(released),
            "released_with_an_unaccounted_number": sum(
                bool(
                    number_guard.missing(
                        c["text"],
                        [inputs()["records"][p] for p in c["citations"]],
                        [inputs()["positions"][x]["item"] for x in codes],
                        confirmed=[a["position"] for a in c["anchors"]],
                    )
                )
                for codes, c in released
            ),
            **{
                f"class_{kind}": {
                    "mutations": caught[kind, True] + caught[kind, False],
                    "caught": caught[kind, True],
                }
                for kind in (1, 2)
            },
        },
        "per_statement": rows,
    }


def _line(row: Mapping) -> dict:
    keys = ("name", "released", "confirmed_by", "mark", "cause", "reason")
    return {k: row[k] for k in keys}


def main(argv: Sequence[str] | None = None) -> int:
    """``report`` prints or writes the figures; ``fixture`` writes the console's mock answers."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("report", "fixture"))
    parser.add_argument("--write", type=Path)
    args = parser.parse_args(argv)
    if args.command == "fixture":
        CONSOLE.write_text(
            json.dumps(console_runs(), ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        return 0
    allow(*filter(None, [args.write]))
    result = report()
    if args.write:
        body = ",\n".join(
            f' "{k}": '
            + (
                "[\n  " + ",\n  ".join(json.dumps(r, ensure_ascii=False) for r in v) + "\n ]"
                if k == "per_statement"
                else json.dumps(v, ensure_ascii=False)
            )
            for k, v in result.items()
        )
        write({args.write: "{\n" + body + "\n}\n"})
    print(json.dumps({k: v for k, v in result.items() if k != "per_statement"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
