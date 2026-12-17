"""Every recorded decision of the release gate, one row per statement (issue #192): offline, no model
is called.

    python tools/commentary_rag/decision_export.py export --write <folder>
    python tools/commentary_rag/decision_export.py compare <folder before> <folder after> --write <folder>
    python tools/commentary_rag/decision_export.py labelled <folder of the comparison> --write <folder>

``export`` reads every recorded run the repository can replay back through ``answer_gate.gate`` and
writes what it decides:

* ``decisions.json``: the five families of ``place_replay`` as they ran, and the calibration answers
  under the verdicts of 15 December (passages in the envelope) as well;
* ``live.json``: the live runs whose record holds their verdicts, with their own second check;
* ``enforced.json``: the five families in the mode ``enforced``, under the recorded verdicts of each
  of the three passes;
* ``sets.json``: the labelled statements of S1 (the development set, over the answers and questions
  they come from), S2 and S3 at every place they stand in, per pass, without and with the second
  check.

It imports nothing that came with #192, so the same file runs in a checkout from before it: that is
how both sides of the comparison are made.

``compare`` sets two exports against each other, occurrence by occurrence. A wording that stands in
two runs is two rows, whatever it says.

``labelled`` lists every release a comparison lost in the recorded and the live runs with the label
the repository holds for it and where that label comes from (``lost.json``), and for Erhan to
confirm, beside each blind label unchanged, the context it was shown in (``context.json``).
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import gate_replay
import judge_v0
import judge_v2 as jv
import passage_replay
import place_replay
import second_check as sc
import second_check_replay

EVIDENCE = gate_replay.EVIDENCE
LIVE = (  # the committed live runs whose record holds the verdicts they were decided by
    EVIDENCE / "2026-12-16-facts-guard/live/main-local.json",
    EVIDENCE / "2026-12-17-judge-v2-evaluation/live/runs.json",
    EVIDENCE / "2026-12-17-confirm-strict/live/runs.json",
)
KEY = ("family", "run_id", "where", "index")
MORE = ("pass", "mode", "statement")  # of the rows that have them
FIELDS = ("mark", "released", "confirmed_by", "cause", "reason")


# --- the live runs --------------------------------------------------------------------------------


def live_runs() -> list[dict]:
    """The runs of ``LIVE`` with an answer, in the order they ran."""
    found = [r for file in LIVE for r in json.loads(file.read_text(encoding="utf-8"))["runs"]]
    return [r for r in found if r["outcome"] == "answer"]


def live_run(run_id: str) -> dict:
    """One of them by the end of its ID."""
    (run,) = [r for r in live_runs() if r["run_id"].endswith(run_id)]
    return run


@cache
def briefs() -> dict[str, dict]:
    """The stored brief of every position the recorded runs ask about."""
    stored = json.loads(judge_v0.BRIEFS.read_text(encoding="utf-8"))
    return {**stored, **gate_replay.inputs()["positions"]}


def own_second_check(run: Mapping) -> sc.SecondCheck:
    """The second check as it answered in the live run, or none where it ran without one. The record
    keeps its verdict and not the words it quoted, so the verdict is taken over as recorded."""
    kept = run.get("second_check") or {"mode": "baseline"}
    if kept["mode"] == "baseline":
        return sc.BASELINE
    asked = {
        f"{s['where']}:{s['index']}": sc.Asked(
            jv.Verdict(s["answer"], s["error"], tuple(s["quotes"]), s["released"], s["cause"])
        )
        for s in kept["statements"]
        if s["state"] != "not_asked"
    }
    return sc.SecondCheck(kept["mode"], lambda calls, _: {c.id: asked[c.id] for c in calls})


def replayed(
    answer: Mapping,
    codes: Sequence[str],
    supplied: Sequence[str],
    judges: Sequence,
    second: sc.SecondCheck = sc.BASELINE,
) -> answer_gate.Gated:
    """An answer about any positions with a stored brief, through this checkout's gate over the
    commentary's complete passages."""
    chosen = {code: briefs()[code] for code in codes}
    return answer_gate.gate(
        answer,
        positions=[b["item"] for b in chosen.values()],
        records=passage_replay.inputs()["after"],
        supplied=supplied,
        excerpts={c: [tuple(x) for x in b["excerpts"]] for c, b in chosen.items()},
        anchors=[a for b in chosen.values() for a in b["anchors"]],
        editions=gate_replay.inputs()["editions"],
        earlier=gate_replay.inputs()["earlier"],
        judges=judges,
        second=second,
    )


def given(run: Mapping) -> list[str]:
    """The passages a live run's model was given: its start and what it found."""
    return [*(pid for pid, _ in run["start"]), *run["found"]]


def replayed_live(run: Mapping) -> answer_gate.Gated:
    """A live run's recorded answer, verdicts and second check through this checkout's gate."""
    return replayed(
        run["answer"],
        run["positions"],
        given(run),
        gate_replay.recorded(run["verdicts"]),
        own_second_check(run),
    )


# --- the export -----------------------------------------------------------------------------------


def asked_about(run: place_replay.Recorded) -> list[str]:
    """The positions the question of a recorded run names."""
    known = {r["run_id"]: r["positions"] for r in judge_v0.new_runs()}
    call = run.gated
    if run.family == "gate_replay":
        return list(gate_replay.inputs()["live_runs"][run.run_id]["positions"])
    if run.family == "facts_runs":
        return list(call.args[0]["positions"])
    return list(known[run.run_id] if run.family == "new_questions" else call.args[1])


def rows(gated: answer_gate.Gated, positions: Sequence[str], **key) -> Iterator[dict]:
    """One row per statement of an answer: its key, its decision, and what it says."""
    claims = gated.protocol["answer"]["claims"]
    for r in gated.protocol["gate"]["statements"]:
        is_claim = r["where"] == "claims"
        yield {
            **key,
            "where": r["where"],
            "index": r["index"],
            **{k: r[k] for k in FIELDS},
            "positions": list(positions),
            "citations": list(claims[r["index"]]["citations"]) if is_claim else [],
            "text": claims[r["index"]]["text"] if is_claim else None,
            **({"attribution": r["attribution"]} if r.get("attribution") else {}),
        }


def decisions() -> list[dict]:
    """Every statement of the five families, decided as the runs ran: without a second check. The
    family «calibration» holds the verdicts of 14 December; those of 15 December are one more."""
    found = [
        row
        for run in place_replay.recorded()
        for row in rows(run.gated(), asked_about(run), family=run.family, run_id=run.run_id)
    ]
    again = gate_replay.calibration(passage_replay.JUDGED, passage_replay.inputs()["after"])
    for run, gated in again:
        key = {"family": "calibration, envelope", "run_id": run["run_id"]}
        found += rows(gated, gate_replay.QUESTIONS[run["question"]], **key)
    return found


def live_decisions() -> list[dict]:
    """Every statement of the live runs, decided under their own verdicts."""
    return [
        row
        for run in live_runs()
        for row in rows(replayed_live(run), run["positions"], family="live", run_id=run["run_id"])
    ]


def enforced_decisions() -> list[dict]:
    """Every statement of the five families in ``enforced``, per pass, without its wording: a
    statement no pass asked about has no verdict and is withheld."""
    return [
        {k: v for k, v in row.items() if k not in ("text", "citations", "positions", "reason")}
        for run, mode, number, gated in second_check_replay.over_every_run()
        if mode == "enforced"
        for row in rows(gated, (), family=run.family, run_id=run.run_id, **{"pass": number})
    ]


def set_decisions() -> list[dict]:
    """Every labelled statement of S1, S2 and S3 at each of its places, per pass: what today's gate
    decides without a second check, and the product with it."""
    out = []
    for name in second_check_replay.SETS:
        today, product = second_check_replay.measured(name), second_check_replay.as_product(name)
        for number, unit, place, _, with_it in second_check_replay.decisions(name):
            key = {"family": name, "run_id": place.answer, "where": "claims", "index": place.index}
            without = today._at("V0", "on_top", number, unit, place)
            said = product.answers[place.answer].answer["claims"][place.index]
            for mode, decided in (("baseline", without), ("enforced", with_it)):
                out.append(
                    {
                        **key,
                        "statement": unit.id,
                        "pass": number,
                        "mode": mode,
                        "released": decided.released,
                        "cause": decided.cause,
                        "label": unit.label,
                        "route": place.route,
                        "text": said["text"],
                    }
                )
    return out


EXPORTS = {
    "decisions.json": decisions,
    "live.json": live_decisions,
    "enforced.json": enforced_decisions,
    "sets.json": set_decisions,
}


def listed(found: Sequence[Mapping]) -> str:
    """A list as JSON, one entry per line."""
    return "[\n" + ",\n".join(json.dumps(r, ensure_ascii=False) for r in found) + "\n]\n"


# --- the labels -------------------------------------------------------------------------------------

SHEETS = {  # the sheets with Erhan's labels: key, labels
    "S2": (judge_v0.KEYS["s2"], judge_v0.jr.EVIDENCE / "labels-s2.json"),
    "S3": (judge_v0.KEYS["s3"], judge_v0.jr.EVIDENCE / "labels-s3.json"),
}
DEVSET = judge_v0.jr.BUNDLE / "devset/labels.json"


def labels(claims: Mapping[tuple[str, int], Mapping]) -> dict[tuple[str, int], tuple[str, str]]:
    """The label of each recorded claim (run, index) that has one, and its source: Erhan's sheets
    S2 and S3 (each row at every place it stands in), the development set S1 (its own labels say by
    whom; an altered statement is no recorded claim), and the calibration of the model comparison."""
    out = {}
    for name, (key, given) in SHEETS.items():
        said = json.loads(given.read_text(encoding="utf-8"))["labels"]
        for row in json.loads(key.read_text(encoding="utf-8"))["rows"]:
            for run_id in {m["run"] for m in row["members"]}:
                for (run, index), c in claims.items():
                    if run == run_id and (c["text"], c["citations"]) == (row["text"], row["citations"]):
                        out[run, index] = (said[f"r{row['nr']:03d}"], f"{name} r{row['nr']:03d}")
    for sid, row in json.loads(DEVSET.read_text(encoding="utf-8")).items():
        origin = row["origin"]
        if origin and "mutation" not in origin and not sid.endswith("c"):
            place = (origin["run_id"], origin["index"])
            out.setdefault(place, (row["label"], f"S1 {sid}, {row['label_source']}"))
    for run, _ in gate_replay.calibration():
        for s in run["statements"]:
            if s["where"] == "claims":
                place = (run["run_id"], s["key"][1])
                out.setdefault(place, (s["verdict"], f"calibration {s['id']} (#174)"))
    return out


def labelled(compared: Path) -> tuple[list[dict], list[dict]]:
    """Every lost release of the recorded and the live runs with its label, and with its context."""
    rows = [
        r
        for name in ("decisions.json", "live.json")
        for r in json.loads((compared / name).read_text(encoding="utf-8"))["lost"]
    ]
    claims = {
        (r["run_id"], r["index"]): r
        for name in ("decisions.json", "live.json")
        for r in EXPORTS[name]()
        if r["where"] == "claims"
    }
    known = labels(claims)
    same: dict[tuple, list] = {}  # labelled claims by their wording, in an answer on what
    for place, c in claims.items():
        if place in known:
            same.setdefault((c["text"], tuple(c["citations"])), []).append(place)
    lost, context = [], []
    for r in rows:
        place = (r["run_id"], r["index"])
        label, source = known.get(place, (None, None))
        if label is None and (r["text"], tuple(r["citations"])) in same:
            found = same[r["text"], tuple(r["citations"])]
            asked = [p for p in found if claims[p]["positions"] == r["positions"]]
            other = (asked or found)[0]
            label, of = known[other]
            source = f"transferred from {other[0]} claim {other[1]} ({of}), same text and citations"
        sections = r["attribution"]["sections"]
        about = sorted({code for of in sections.values() for code in of or ()})
        lost.append(
            {
                **{k: r[k] for k in (*KEY, "positions", "citations", "text")},
                "cause": r["cause"],
                "subject": r["attribution"]["subject"],
                "sections": sections,
                "label": label,
                "label_source": source or "none",
            }
        )
        context.append(
            {
                **{k: r[k] for k in ("family", "run_id", "index", "text")},
                "blind_label": label,
                "label_source": source or "none",
                "context": (
                    f"shown in an answer about {', '.join(r['positions'])}, explains "
                    f"{', '.join(about) or 'no position'} (the section of its passages)"
                ),
                "confirmed_by_erhan": None,
            }
        )
    return lost, context


# --- the comparison ------------------------------------------------------------------------------


def keyed(found: Sequence[Mapping]) -> dict[tuple, Mapping]:
    """The rows of an export by their key; two rows under one key are an error."""
    out = {(*(r[k] for k in KEY), *(r.get(k) for k in MORE)): r for r in found}
    if len(out) != len(found):
        raise ValueError("two rows of an export have one key")
    return out


def compared(before: Sequence[Mapping], after: Sequence[Mapping]) -> dict:
    """Every statement two exports decide differently: lost, gained, or withheld for another
    reason. Both must hold the same statements."""
    old, new = keyed(before), keyed(after)
    if old.keys() != new.keys():
        raise ValueError("the two exports hold different statements")
    moved = {"lost": [], "gained": [], "changed_cause": []}
    for key, row in new.items():
        was = old[key]
        if all(was.get(k) == row.get(k) for k in FIELDS):
            continue
        kind = "changed_cause"
        if was["released"] != row["released"]:
            kind = "lost" if was["released"] else "gained"
        moved[kind].append({**row, "before": {k: was[k] for k in FIELDS if k in was}})
    return {
        "statements": len(new),
        "released": {
            "before": sum(r["released"] for r in old.values()),
            "after": sum(r["released"] for r in new.values()),
        },
        "causes_after": dict(Counter(r["cause"] for r in new.values() if r["cause"]).most_common()),
        **moved,
    }


def main(argv: Sequence[str] | None = None) -> int:
    """Write an export, or the comparison of two."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    todo = parser.add_subparsers(dest="todo", required=True)
    one = todo.add_parser("export")
    two = todo.add_parser("compare")
    two.add_argument("before", type=Path)
    two.add_argument("after", type=Path)
    three = todo.add_parser("labelled")
    three.add_argument("compared", type=Path)
    for p in (one, two, three):
        p.add_argument("--write", type=Path, metavar="FOLDER", required=True)
    args = parser.parse_args(argv)
    if args.todo == "labelled":
        lost, context = labelled(args.compared)
        gate_replay.write(
            {args.write / "lost.json": listed(lost), args.write / "context.json": listed(context)}
        )
        print(f"{len(lost)} lost, {sum(r['label'] is None for r in lost)} without a label")
        return 0
    gate_replay.allow(*(args.write / name for name in EXPORTS))
    files = {}
    for name, made in EXPORTS.items():
        if args.todo == "export":
            found = made()
            files[args.write / name] = listed(found)
            print(f"{name}: {len(found)} statements, {sum(r['released'] for r in found)} released")
            continue
        sides = [json.loads((f / name).read_text(encoding="utf-8")) for f in (args.before, args.after)]
        result = compared(*sides)
        files[args.write / name] = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
        counts = {k: len(v) for k, v in result.items() if isinstance(v, list)}
        print(f"{name}: {result['statements']} statements, {result['released']}, {counts}")
    gate_replay.write(files)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
