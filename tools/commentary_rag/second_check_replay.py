"""The product's second check over recorded answers (#184): offline, no model is called.

Two questions, both answered by the product's own code (``answer_gate.gate`` with a ``SecondCheck``)
under recorded verdicts of the chosen variant:

* **Does the product decide what was measured?** (``reproduced``) Every answer of S1, S2 and S3, in
  each of the three passes, with that pass's verdicts of today's judges and of the second one. The
  decisions and causes must be those of the tables' «on top» reading, and the tables recomputed from
  the product's decisions must be those ``judge_eval.py tables`` wrote into the same folder.
* **What does each mode do to every recorded run?** (``over_every_run``) ``baseline`` and ``shadow``
  must show what today's gate shows; ``enforced`` may only take away, and takes away a statement of
  the judges' path that has no recorded verdict.

A recorded reply is handed over only when the product asked the question the log holds: the same
statement and the same passages, by SHA-256. The one difference is on S1, where the ID of a passage
that stands in both cuts of the commentary was sent with a mark (``_as_sent``). The reply is then
read again by ``judge_v2.read`` against the passages the product cites; no recorded decision is
taken over.

    python tools/commentary_rag/second_check_replay.py --write <folder of the measurement>

REPLAY, no acceptance of a live call.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from collections.abc import Iterator, Mapping
from functools import cache
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import gate_replay
import judge_eval as je
import judge_runs as jr
import judge_v2 as jv
import place_replay
import second_check as sc

SETS = ("s1", "s2", "s3")
VARIANT = sc.load()["variant"]


@cache
def measured(name: str) -> je.Measured:
    """A set with its labels, its answers and every recorded verdict."""
    return je.Measured(name, je.units(name))


def recorded(
    mode: str, m: je.Measured, number: int, answer: str, *, text_only: bool = False
) -> sc.SecondCheck:
    """The second check in ``mode``, answering for one answer of a set with the verdicts one pass
    recorded; a statement the log has none for gets no reply. With ``text_only`` the passages need
    the measured text and not the measured header."""
    units = {p.index: u.id for u in m.units for p in u.places if p.answer == answer}

    def ask(calls, envelopes: Mapping[str, str]) -> dict[str, sc.Asked]:
        out = {}
        for call in calls:
            found = m.entries.get((VARIANT, number, units.get(int(call.id.partition(":")[2]))))
            if found is None:
                continue
            entry, _ = found
            sent = {pid: _as_sent(m.name, entry, pid, envelopes[pid]) for pid in call.citations}
            same = all(jv.body(a) == jv.body(b) if text_only else a == b for a, b in sent.values())
            if not same or entry["text_sha256"] != jv.sha256(call.text):
                raise ValueError(f"{entry['statement']}: the product asks something else")
            out[call.id] = sc.Asked(read_again(entry, {p: envelopes[p] for p in call.citations}))
        return out

    return sc.SecondCheck(mode, ask)


@cache
def _envelopes(name: str) -> Mapping[str, str]:
    return jr.load_set(name).envelopes


def _as_sent(name: str, entry: Mapping, pid: str, envelope: str) -> tuple[str, str]:
    """The product's envelope of a passage and the one the log's call was sent, which the entry
    names by SHA-256. On S1 an ID that stands in both cuts of the commentary was sent with the mark
    of its cut (``…/1#a``): that mark in the ID is the one thing the product does not send."""
    (logged,) = [key for key in entry["passages"] if key.partition("#")[0] == pid]
    sent = _envelopes(name)[logged]
    if jv.sha256(sent) != entry["passages"][logged]:
        raise ValueError(f"{logged}: not the passage of the log")
    return envelope.replace(f'id="{pid}"', f'id="{logged}"', 1), sent


def read_again(entry: Mapping, envelopes: Mapping[str, str]) -> jv.Verdict:
    """The recorded answer under the release rule, against the passages of the product: a quote's ID
    loses the mark of the cut the log's call was sent with, and no other ID is touched."""
    answer = entry["answer"]
    if answer is None:
        return jv.read(None, entry["error"], entry["form"], envelopes)
    quotes = [
        {**q, "id": q["id"].partition("#")[0] if q["id"] in entry["passages"] else q["id"]}
        for q in answer["belege"]
    ]
    text = json.dumps({**answer, "belege": quotes})
    return jv.read(text, entry["error"], entry["form"], envelopes)


def marked(name: str) -> int:
    """How many calls of the variant were sent a passage whose ID carries the mark of its cut."""
    calls = [e for (variant, _, _), (e, _) in measured(name).entries.items() if variant == VARIANT]
    return sum(any("#" in pid for pid in e["passages"]) for e in calls)


# --- does the product decide what was measured ----------------------------------------------------


def enforced(m: je.Measured, number: int, answer: str) -> answer_gate.Gated:
    """One answer of a set through the product's gate in ``enforced``, under one pass's verdicts."""
    judges = gate_replay.recorded(m.v0[(answer, number)]["verdicts"])
    return m.answers[answer].gate(judges, recorded("enforced", m, number, answer))


class AsProduct(je.Measured):
    """A measured set whose «on top» decisions come from the product's gate."""

    def __init__(self, name: str) -> None:
        super().__init__(name, je.units(name))
        self.product = {
            (answer, number): enforced(self, number, answer).protocol["gate"]["statements"]
            for answer, number in self.v0
        }

    def _at(self, variant, reading, number, unit, place) -> je.Decision | None:
        if (variant, reading) != (VARIANT, "on_top"):
            return super()._at(variant, reading, number, unit, place)
        rows = self.product[(place.answer, number)]
        row = next(r for r in rows if (r["where"], r["index"]) == ("claims", place.index))
        return je.Decision(row["released"], row["cause"])


@cache
def as_product(name: str) -> AsProduct:
    """A set decided by the product, once per process."""
    return AsProduct(name)


def decisions(name: str) -> Iterator[tuple[int, je.Unit, je.Place, je.Decision, je.Decision]]:
    """Per pass, statement and place: what the tables read «on top» and what the product decides."""
    tables, product = measured(name), as_product(name)
    for number in tables.passes:
        for unit in tables.units:
            for place in unit.places:
                cell = (VARIANT, "on_top", number, unit, place)
                yield number, unit, place, tables._at(*cell), product._at(*cell)


def tables_of_the_product(name: str) -> dict:
    """The cells of a set's tables that rest on the «on top» reading, from the product's decisions,
    in the shape of the committed ``tables-<set>.json``."""
    m = as_product(name)
    level = je.statement_level(m, [VARIANT])
    rule = je.rules if name == "s1" else je.sheet_rules
    out = {
        "statement_level": {
            route: {part: cell[VARIANT]["on_top"] for part, cell in of.items()}
            for route, of in level.items()
        },
        "rules": [rule(m, VARIANT, "on_top", number) for number in m.passes],
    }
    if name == "s3":
        out["answer_level"] = [je.answer_level(m, VARIANT, "on_top", n) for n in m.passes]
    return out


def written_tables(name: str, folder: Path) -> dict:
    """The same cells as ``judge_eval.py tables`` wrote them into the measurement ``folder``."""
    stored = je.tables_in(folder, name)
    out = {
        "statement_level": {
            route: {part: cell[VARIANT]["on_top"] for part, cell in of.items()}
            for route, of in stored["statement_level"].items()
        },
        "rules": stored["rules"][VARIANT]["on_top"],
    }
    if name == "s3":
        out["answer_level"] = stored["answer_level"][VARIANT]["on_top"]
    return out


def reproduced(folder: Path) -> dict:
    """Per set: how many decisions the product makes, and those that differ from the tables of the
    measurement ``folder``."""
    out = {}
    for name in SETS:
        rows = list(decisions(name))
        differ = [
            {
                "pass": n,
                "statement": u.id,
                "answer": p.answer,
                "tables": t.cause,
                "product": d.cause,
            }
            for n, u, p, t, d in rows
            if t != d or (t.cause and jv.group(t.cause) != jv.group(d.cause))
        ]
        of_product = json.loads(json.dumps(tables_of_the_product(name)))
        out[name] = {
            "answers": len(measured(name).answers),
            "passes": len(measured(name).passes),
            "decisions": len(rows),
            "sent with a marked passage ID": marked(name),
            "differences": differ,
            "tables reproduced": of_product == written_tables(name, folder),
        }
    return out


# --- what each mode does to every recorded run ------------------------------------------------------


@cache
def _measured_runs() -> dict[str, je.Measured]:
    """The set that holds the second judge's verdicts on a recorded run's own statements."""
    return {p.answer: m for m in map(measured, SETS) for u in m.units for p in u.places}


def over_every_run() -> Iterator[tuple[place_replay.Recorded, str, int, answer_gate.Gated]]:
    """Every recorded run as today's gate reads it back (pass 0, ``baseline``), then in ``shadow``
    and in ``enforced`` with the recorded verdicts of each pass, where its statements have any."""
    for run in place_replay.recorded():
        yield run, "baseline", 0, run.gated(second=sc.BASELINE)
        m = _measured_runs().get(run.run_id)
        for mode in ("shadow", "enforced"):
            for number in jr.PASSES:
                # the records of the two oldest sets hold no document title and no page label
                second = (
                    recorded(mode, m, number, run.run_id, text_only=True)
                    if m
                    else sc.SecondCheck(mode, _none)
                )
                yield run, mode, number, run.gated(second=second)


def _none(calls, envelopes) -> dict:
    return {}


def shown(gated: answer_gate.Gated) -> dict:
    """What a response carries of the gate, without how long a replay took."""
    seen = json.loads(json.dumps({"answer": gated.answer, "verification": gated.verification}))
    del seen["verification"]["source_check"]["latency_s"]
    return seen


def counted() -> dict:
    """The counts of ``over_every_run`` per mode, the passes added up."""
    out: dict[str, Counter] = {}
    before = {}
    for run, mode, number, gated in over_every_run():
        seen = shown(gated)
        del seen["verification"]["second_check"]  # the mode's name, and in enforced its counts
        names = {c["index"]: c["confirmed_by"] for c in seen["answer"]["claims"]}
        if mode == "baseline":
            before = seen
        kept = gated.protocol["second_check"]
        asked = [s for s in kept.get("statements") or [] if s["state"] != "not_asked"]
        was = {c["index"] for c in before["answer"]["claims"]}
        n = out.setdefault(mode, Counter())
        n["answers"] += 1
        n["statements"] += seen["verification"]["statements"]
        n["released"] += len(names)
        n["released by the code"] += sum(by == "brief" for by in names.values())
        n["asked"] += len(asked)
        n["asked, no recorded verdict"] += sum(s["state"] == "failed" for s in asked)
        n["withheld by the second check (in shadow: would be)"] += kept.get("withheld") or 0
        n["released, but not by today's gate"] += len(names.keys() - was)
        n["released on the judges' word without «belegt» and valid quotes"] += mode == (
            "enforced"
        ) and sum(not s["released"] and s["index"] in names for s in asked)
        n["responses that differ from baseline"] += seen != before
    return {mode: dict(n) for mode, n in out.items()}


def report(folder: Path) -> dict:
    """Both answers in one record, against the tables of the measurement ``folder``."""
    return {
        "_label": "REPLAY: recorded answers and verdicts through the product's gate, no model called",
        "gate": answer_gate.VERSION,
        "variant": VARIANT,
        "reproduced": reproduced(folder),
        "over every recorded run": counted(),
    }


def report_file(folder: Path) -> Path:
    """Where a measurement's folder holds this report."""
    return folder / "2026-12-17-judge-v2-evaluation/second-check-replay.json"


def main(argv: list[str] | None = None) -> None:
    """Write the report beside the tables it is compared with, and print it."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--write", type=Path, metavar="FOLDER", required=True,
        help="the measurement's folder, with the tables of the three sets",
    )  # fmt: skip
    args = parser.parse_args(argv)
    target = report_file(args.write)
    gate_replay.allow(target)
    for name in SETS:
        je.tables_in(args.write, name)
    text = json.dumps(report(args.write), ensure_ascii=False, indent=1) + "\n"
    gate_replay.write({target: text})
    print(text, end="")


if __name__ == "__main__":
    main()
