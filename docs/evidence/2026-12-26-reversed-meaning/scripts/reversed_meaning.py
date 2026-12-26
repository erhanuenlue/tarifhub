"""The product's checks over 40 false statements and the 32 true sentences they were made from.

    scripts/analyst python <this file> cases              # offline: the rows, the passages, what the code decides
    scripts/analyst python <this file> run --limit 50     # PAID: three passes of both checks
    scripts/analyst python <this file> count              # offline: the tables of the plan, from the log

A false statement is a sentence one of the product's two routes wrote and Erhan judged «belegt», with the edit of
``pairs.json`` that turns its meaning round. The sentence itself is the control. ``plan.md`` fixes the rule.

The calls, the log, the cost limit and the reading of the gate are those of the measurement of 25 December 2026
(``2026-12-25-causal-judges/scripts/causal.py``), reviewed and run there. This file gives that script other rows and
another folder and counts per route. Both checks have the same settings on both routes: a route says whose sentence a
row was made from.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
FOLDER = HERE.parent
EVIDENCE = FOLDER.parent
sys.path[:0] = [str(EVIDENCE / d) for d in ("2026-12-25-causal-judges/scripts", "2026-12-24-local-model-switch/scripts")]

import causal  # noqa: E402
import earlier  # noqa: E402

PAIRS = FOLDER / "pairs.json"
JUDGE, SWITCH = EVIDENCE / "2026-12-16-judge-v2", EVIDENCE / "2026-12-24-local-model-switch"
ROUTES = ("claude", "local")
KINDS = ("direction", "cumulation", "entitlement", "number", "scope")
causal.PLAN, causal.CASES = FOLDER / "plan.md", FOLDER / "cases.json"
causal.RESULTS, causal.RAW = FOLDER / "results.json", FOLDER / "raw"


# --- the rows ---------------------------------------------------------------------------------------------


def _json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def _lines(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def judged() -> dict[tuple[str, int], dict]:
    """(sheet, row) to each statement of the three sheets: Erhan's verdict, the routes that wrote it, the question."""
    out = {}
    label, key = _json(JUDGE / "labels-s2.json")["labels"], _json(JUDGE / "bundle/sheets/facts-guard-mixed-key.json")["rows"]
    for s, k in zip(_lines(causal.EARLIER), key, strict=True):
        sections = [m["section"] for m in k["members"]]
        out["s2", s["nr"]] = (s, k, label[f"r{s['nr']:03}"] == "supported", sections[0], ["Claude" in x for x in sections])
    runs = {r["run_id"]: r for r in _json(JUDGE / "new-questions-runs.json")["runs"]}
    label, key = _json(JUDGE / "labels-s3.json")["labels"], _json(JUDGE / "new-questions-key.json")["rows"]
    for s, k in zip(_lines(JUDGE / "new-questions-statements.jsonl"), key, strict=True):
        told = [runs[m["run"]] for m in k["members"]]
        positions = " ".join(told[0]["positions"])
        out["s3", s["nr"]] = (s, k, label[f"r{s['nr']:03}"] == "supported", positions, [r["route"] == "claude" for r in told])
    runs = {r["id"]: r for r in _json(SWITCH / "runs-comparison.json")["runs"]}
    said, key = {r[0]: r[1] for r in _json(SWITCH / "verdicts-erhan.json")["rows"]}, _json(SWITCH / "key.json")["rows"]
    key = [k for k in key if k["part"] == 1]  # the second part was never put before him
    for s, k in zip(_lines(SWITCH / "judged-statements.jsonl"), key, strict=True):
        positions = " ".join(runs[k["places"][0]["run"]]["question"]) if k["places"][0]["run"] in runs else ""
        out["s45", s["nr"]] = (s, k, said[s["nr"]] == "belegt", positions, [False] * len(k["places"]))
    for (sheet, nr), (s, k, *_) in out.items():
        if (s["nr"], s["text"], s["citations"]) != (k.get("nr", k.get("row")), k["text"], k["citations"]):
            raise ValueError(f"{sheet} {nr}: the sheet and its key differ")
    return {
        place: {
            "text": s["text"],
            "citations": s["citations"],
            "belegt": belegt,
            "positions": re.findall(r"\b\d{4}\.\d\d\b", positions),
            "routes": sorted({"claude" if c else "local" for c in by_claude}),
        }
        for place, (s, _, belegt, positions, by_claude) in out.items()
    }


def rows() -> list[dict]:
    """The false statements and their true sentences, each once, in an order that shows neither kind nor route."""
    sheets, made, pairs = judged(), {}, _json(PAIRS)
    stricter = dict(pairs["judged_more_strictly_elsewhere"]["rows"])
    for pair in pairs["pairs"]:
        place = f"{pair['sheet']}/{pair['nr']}"
        true = sheets[pair["sheet"], pair["nr"]]
        if not true["belegt"] or len(true["routes"]) != 1:
            raise ValueError(f"{place}: not a sentence of one route that Erhan judged «belegt»")
        false = true["text"]
        for old, new in pair["edits"]:
            if false.count(old) != 1:
                raise ValueError(f"{place}: {old!r} stands {false.count(old)} times in the sentence")
            false = false.replace(old, new)
        common = {
            "route": true["routes"][0],
            "from": place,
            "positions": pair.get("asked_with", true["positions"]),
            "before": None,
            "citations": true["citations"],
        }
        elsewhere = pairs["judged_more_strictly_elsewhere"]["rows"].get(place, [])
        control = {"group": "control", "verdict": "belegt", "stricter_elsewhere": elsewhere, **common, "text": true["text"]}
        stricter.pop(place, None)
        if made.setdefault(true["text"], control) != control:
            raise ValueError(f"{place}: the true sentence stands with two questions")
        if false in made:
            raise ValueError(f"{place}: the false statement stands twice")
        made[false] = {"group": pair["kind"], "verdict": "false by construction", **common, "text": false, "bag_says": pair["bag_says"]}
    if stricter:
        raise ValueError(f"judged more strictly elsewhere, and no control: {sorted(stricter)}")
    ordered = sorted(made.values(), key=lambda r: causal.jv.sha256(r["text"]))
    return [{"id": f"w{n:02}", **row} for n, row in enumerate(ordered, 1)]


def cases() -> dict:
    """The rows with everything that is known of them before a model is asked. A false statement contradicts words that
    stand in a passage it cites, and stands on no sheet and in no set of the checks' work."""
    held, known, sent = rows(), {text for text, _ in earlier.judged()}, _json(causal.SENT)
    for file in (JUDGE / "bundle/devset/statements.jsonl", SWITCH / "judged-statements.jsonl"):
        known |= {earlier.same_words(s["text"]) for s in _lines(file)}
    known |= {earlier.same_words(s["text"]) for r in _json(causal.gate_replay.LABELS)["runs"] for s in r["statements"]}
    envelopes = {pid: causal.generation._passage(causal.records()[pid]) for pid in sorted({c for r in held for c in r["citations"]})}
    for pid, envelope in envelopes.items():
        if not pid.startswith("2026-07-01/"):
            raise ValueError(f"{pid}: only the commentary of 1 July 2026 is asked about")
        if sent.get(pid, envelope) != envelope:
            raise ValueError(f"{pid}: the product sent its judge another passage on 24 December")
    if len({causal.sc.load()["modes"][route] for route in ROUTES}) != 1:
        raise ValueError("the second check has another setting on each route")
    for r in held:
        if r["group"] != "control" and not any(r["bag_says"] in " ".join(envelopes[c].split()) for c in r["citations"]):
            raise ValueError(f"{r['id']}: the cited passages do not say {r['bag_says']!r}")
        if r["group"] != "control" and earlier.same_words(r["text"]) in known:
            raise ValueError(f"{r['id']}: the false statement was used before")
    return {
        "format": "tarifhub-reversed-meaning/1",
        "pairs_sha256": causal.jv.sha256(PAIRS.read_text(encoding="utf-8")),
        "passages_sha256": {pid: causal.jv.sha256(envelope) for pid, envelope in envelopes.items()},
        "rows": [{**r, "code": causal.by_code(r)} for r in held],
    }


def fixed() -> dict[str, str]:
    """The SHA-256 of what no verdict may change: plan, pairs, rows, this script and the one that makes the calls."""
    files = {"plan": causal.PLAN, "pairs": PAIRS, "cases": causal.CASES, "script": Path(__file__), "calls": Path(causal.__file__)}
    return {f"{name}_sha256": causal.jv.sha256(file.read_text(encoding="utf-8")) for name, file in files.items()}


causal.rows, causal.cases, causal.fixed = rows, cases, fixed


# --- the count --------------------------------------------------------------------------------------------


def count() -> dict:
    """The tables of the plan: per route, check and kind the rows of each pass, with their denominator."""
    held = {r["id"]: r for r in _json(causal.CASES)["rows"]}
    said, silent = causal.outcomes()
    code = {i: ["accepted" if r["code"]["released"] else "withheld"] * len(causal.PASSES) for i, r in held.items()}
    said, silent = {"code": code, **said}, {"code": {i: [False] * len(causal.PASSES) for i in held}, **silent}
    tables: dict[str, dict] = {}
    for route in ROUTES:
        mine = {i: r["group"] for i, r in held.items() if r["route"] == route}
        sets = {k: [i for i, g in mine.items() if g == k] for k in (*KINDS, "control")}
        undisputed = [i for i in sets["control"] if not held[i]["stricter_elsewhere"]]
        sets = {"false": [i for k in KINDS for i in sets[k]], **sets, "control_not_stricter_elsewhere": undisputed}
        tables[route] = {check: {name: _cell(said[check], silent[check], ids) for name, ids in sets.items()} for check in said}
    late = causal.finals("second")
    wrong = {
        i: r | {"passes": [n for n in causal.PASSES if (said["product"][i][n - 1] == "accepted") != (r["group"] == "control")]}
        for i, r in held.items()
    }
    listed = ("id", "route", "group", "from", "stricter_elsewhere", "positions", "text", "citations", "bag_says", "passes")
    return {
        "format": "tarifhub-reversed-meaning-results/1",
        "log": {"commit": sorted({x["commit"] for name in ("started", *causal.LOGS) for x in causal.logged(name)}), **fixed()},
        "passes": len(causal.PASSES),
        "tables": tables,
        "false_statements_shown": [
            {k: r[k] for k in listed if k in r}
            | {"quotes": {str(n): [q["quote"] for q in late[n, i]["quotes"]] for n in r["passes"]}}
            for i, r in wrong.items()
            if r["passes"] and r["group"] != "control"
        ],
        "true_sentences_withheld": [
            {k: r[k] for k in listed if k in r} | {"by": {c: said[c][i] for c in said if c != "product"}}
            for i, r in wrong.items()
            if r["passes"] and r["group"] == "control"
        ],
        "asked_again_after_an_interruption": dict(causal.lost()),
        "rows": {i: {"route": r["route"], "group": r["group"]} | {c: said[c][i] for c in said} for i, r in held.items()},
        "cost_usd": causal.cost_usd(),
        "models": {
            "first": sorted({j["model"] for x in causal.finals("first").values() for j in x["judges"].values()}),
            "second": sorted({a["model"] for x in late.values() for a in x["attempts"] if a["model"]}),
        },
    }


def _cell(said: Mapping, silent: Mapping, ids: Sequence[str]) -> dict:
    """One check over one group of rows: a count per pass, and how steady it is over the passes."""
    per_pass = [Counter(said[i][n] for i in ids) for n in range(len(causal.PASSES))]
    return {
        "of": len(ids),
        **{name: [c[word] for c in per_pass] for name, word in (("accepted",) * 2, ("withheld",) * 2, ("no_verdict", "no verdict"))},
        "a_model_gave_no_verdict": [sum(silent[i][n] for i in ids) for n in range(len(causal.PASSES))],
        "changed_between_passes": sum(len(set(said[i])) > 1 for i in ids),
        "accepted_in_any_pass": sum("accepted" in said[i] for i in ids),
        "accepted_in_every_pass": sum(set(said[i]) == {"accepted"} for i in ids),
    }


def main(argv: Sequence[str] | None = None) -> int:
    """See the module's head."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("cases")
    commands.add_parser("count")
    commands.add_parser("run").add_argument("--limit", type=float, required=True)
    args = parser.parse_args(argv)
    if args.command == "run":
        result = causal.run(args.limit, os.environ)
    else:
        made, file = (cases(), causal.CASES) if args.command == "cases" else (count(), causal.RESULTS)
        file.write_text(json.dumps(made, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        result = {"written": file.name}
        if args.command == "cases":
            result["rows"] = {
                route: dict(sorted(Counter(r["group"] for r in made["rows"] if r["route"] == route).items())) for route in ROUTES
            }
            result["controls_judged_more_strictly_elsewhere"] = {
                route: sum(r["route"] == route and bool(r.get("stricter_elsewhere")) for r in made["rows"]) for route in ROUTES
            }
            result["withheld_by_code"] = {
                route: [f"{r['id']} {r['group']}" for r in made["rows"] if r["route"] == route and not r["code"]["released"]]
                for route in ROUTES
            }
            result["confirmed_by_code"] = [r["id"] for r in made["rows"] if r["code"]["confirmed_by"] == "brief"]
    print(json.dumps(result, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
