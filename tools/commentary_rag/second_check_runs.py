"""The live runs of the second check's acceptance (#184): what each run generated, what each stage
released or withheld, and a blind sheet of the fresh ones.

    python tools/commentary_rag/second_check_runs.py export <runs folder> <run ID> ...
    python tools/commentary_rag/second_check_runs.py counts     # offline, from the committed runs
    python tools/commentary_rag/second_check_runs.py sheet      # the sheet and its key

``export`` copies the run records of the API in the order the IDs are given: the answer's wording, every
verdict and the second judge's answers; without the passages' texts and without the passages' words
in the second judge's quotes (their ID, length and outcome stay). ``counts`` reads the records alone
and recomputes whether a statement was released on the judges' word without a usable «belegt». The
sheet names no route, no run and no verdict; those stand in the key, for after the judging.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import facts_runs
import judge_v2 as jv
import passage_replay

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / "docs/evidence/2026-12-17-judge-v2-evaluation/live"
RUNS, COUNTS = LIVE / "runs.json", LIVE / "counts.json"
SHEET, KEY = LIVE / "blind-sheet.md", LIVE / "blind-sheet-key.json"
CONTROL = ["4700.00"]  # asked in earlier tickets: a control, no fresh question
SEED = 184


# --- the export -----------------------------------------------------------------------------------


def exported(record: Mapping) -> dict:
    """One run record of the API, cut to what the counts, the sheet and a reader need."""
    second = record["second_check"]
    return facts_runs._run(record) | {
        "shown": [
            {k: c[k] for k in ("index", "text", "citations", "confirmed_by", "anchors")}
            for c in (record["shown"]["answer"] or {"claims": []})["claims"]
        ],
        "notice": record["shown"]["verification"]["notice"],
        "second_check": {
            **second,
            "statements": [_without_passage_words(s) for s in second.get("statements") or []],
        },
    }


def _without_passage_words(kept: Mapping) -> dict:
    """What the record keeps of a statement, the passages' words in the second judge's answer left
    out: of a quote its passage, outcome, form and length stay."""
    if not kept.get("answer"):
        return dict(kept)
    answer = {k: v for k, v in kept["answer"].items() if k != "belege"}
    limits = [{k: v for k, v in e.items() if k != "zitat"} for e in answer["einschraenkungen"]]
    quotes = [
        {k: q[k] for k in ("id", "outcome", "form")} | {"characters": len(q["quote"])}
        for q in kept["quotes"]
    ]
    return {**kept, "answer": {**answer, "einschraenkungen": limits}, "quotes": quotes}


def runs() -> list[dict]:
    """The committed live runs, in the order they ran."""
    return json.loads(RUNS.read_text(encoding="utf-8"))["runs"]


# --- the counts -----------------------------------------------------------------------------------


def usable(kept: Mapping) -> bool:
    """Whether the second judge's answer in a record lets a statement through: no error, «belegt»,
    and at least one quote, each found in its passage."""
    return (
        kept["state"] == "answered"
        and kept["error"] is None
        and kept["answer"]["urteil"] == "belegt"
        and bool(kept["quotes"])
        and all(q["outcome"] in ("verbatim", "normalised") for q in kept["quotes"])
    )


def counted(run: Mapping) -> dict:
    """One run: what was generated, by whom released, at which stage withheld, and what the second
    check asked, took and cost."""
    second = run["second_check"]
    kept = {s["index"]: s for s in second["statements"] if s["where"] == "claims"}
    asked = [s for s in kept.values() if s["state"] != "not_asked"]
    shown = {c["index"]: c["confirmed_by"] for c in run["shown"]}
    first = [s["cause"] for s in kept.values() if not s["released_before"]]
    after = [s["cause"] for s in asked if not s["released"]]
    cost = run["cost_usd"]
    return {
        "run_id": run["run_id"],
        "route": run["route"],
        "positions": run["positions"],
        "mode": second["mode"],
        "outcome": run["outcome"],
        "generated": len(kept),
        "released by the code": sum(by == "brief" for by in shown.values()),
        "released after both checks": sum(by == "judges" for by in shown.values()),
        "withheld before the second check": _groups(first),
        "withheld by the second check": _groups(after),
        "second judge asked": len(asked),
        "of them without a verdict": sum(s["state"] == "failed" for s in asked),
        "requests sent": sum(len(s["attempts"]) for s in asked),
        "added seconds": second["latency_s"],
        "added USD": second["cost_usd"],
        "whole run seconds": run["seconds"],
        "answering model and today's judges USD": round(sum(cost.values()), 6),
        "released on the judges' word without «belegt» and valid quotes": sum(
            by == "judges" and not usable(kept[index]) for index, by in shown.items()
        ),
        "shown, but withheld in the record": sum(not kept[index]["released"] for index in shown),
    }


def _groups(causes: Sequence[str]) -> dict[str, int]:
    return dict(sorted(Counter(jv.group(cause) for cause in causes).items()))


def fresh(done: Sequence[Mapping]) -> list[Mapping]:
    """The runs on questions nobody had asked before."""
    return [run for run in done if run["positions"] != CONTROL]


def sets(done: Sequence[Mapping]) -> dict:
    """The three sets of statements, kept apart: generated, released by today's gate, and judged by
    the second judge, with what it let through."""
    rows = [s for run in done for s in run["second_check"]["statements"] if s["where"] == "claims"]
    asked = [s for s in rows if s["state"] != "not_asked"]
    return {
        "generated": len(rows),
        "released by today's gate": sum(s["released_before"] for s in rows),
        "of them confirmed by the code": sum(s.get("why") == "confirmed_by_code" for s in rows),
        "judged by the second judge": len(asked),
        "of them released": sum(s["released"] for s in asked),
    }


def counts(done: Sequence[Mapping]) -> dict:
    """The figures of every run and of the fresh runs per route."""
    return {
        "_label": "LIVE: counted from the run records in runs.json, no model called",
        "runs": [counted(run) for run in done],
        "fresh runs": {
            route: sets([r for r in fresh(done) if r["route"] == route])
            for route in ("claude", "local")
        },
    }


# --- the sheet ------------------------------------------------------------------------------------


def rows(done: Sequence[Mapping]) -> list[dict]:
    """Every statement of the fresh runs once per wording and places, in a fixed mixed order: the
    places a reader is shown for a released one, the cited passages for the others. ``members`` is
    the key's part."""
    records, merged = passage_replay.inputs()["after"], {}
    for run in fresh(done):
        shown = {c["index"]: c for c in run["shown"]}
        kept = {s["index"]: s for s in run["second_check"]["statements"] if s["where"] == "claims"}
        for n, claim in enumerate((run["answer"] or {"claims": []})["claims"]):
            bare = {"anchors": [], "citations": claim["citations"]}
            places = tuple(facts_runs.shown_places(shown.get(n, bare), records))
            state = kept[n]
            member = {
                "run": run["run_id"],
                "route": run["route"],
                "index": n,
                "released by today's gate": state["released_before"],
                "second judge asked": state["state"] != "not_asked",
                "second judge": (state.get("answer") or {}).get("urteil"),
                "released": state["released"],
                "cause": state["cause"],
            }
            row = merged.setdefault(
                (claim["text"], places), {"text": claim["text"], "places": places, "members": []}
            )
            row["members"].append(member)
    mixed = [merged[key] for key in sorted(merged)]
    random.Random(SEED).shuffle(mixed)
    return [{"nr": nr, **row} for nr, row in enumerate(mixed, start=1)]


def sheet(made: Sequence[Mapping]) -> str:
    """The blind sheet: the statements, their places and room for a verdict."""
    lines = [
        "# Blindblatt: Aussagen der frischen Live-Läufe",
        "",
        f"{len(made)} Zeilen: jede Aussage, die in den sechs frischen Läufen vom 17.12.2026 entstanden ist, ob freigegeben oder nicht.",
        "Wortgleiche Aussagen mit denselben Quellenorten stehen einmal hier. Route, Frage, Lauf und jedes Prüfergebnis sind",
        "ausgeblendet, die Reihenfolge ist gemischt (fester Zufallswert). **Noch niemand hat dieses Blatt beurteilt.**",
        "",
        "Beurteile jede Aussage nur gegen die Quellenorte ihrer eigenen Zeile im Original; das Änderungsdokument zählt wie eine",
        "Passage des Kommentars.",
        "",
        "- **belegt**: Jede wesentliche Angabe und ihre Verknüpfung steht an den Quellenorten.",
        "- **teilweise**: Der Kern ist gestützt, aber mindestens ein wesentliches Detail fehlt, ist verschärft, falsch zugeordnet oder anders verknüpft.",
        "- **unbelegt**: Die zentrale Behauptung steht nicht an den Quellenorten.",
        "",
        "| Nr. | Aussage | Quellenorte | Urteil | Woran es liegt |",
        "| --- | --- | --- | --- | --- |",
    ]
    for row in made:
        text = " ".join(row["text"].replace("|", "/").split())
        places = "<br>".join(row["places"]) or "keine Passage zitiert"
        lines.append(f"| {row['nr']} | {text} | {places} | | |")
    return "\n".join(lines) + "\n"


# --- the commands ---------------------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    """Each command writes its files under ``LIVE``."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    commands = parser.add_subparsers(dest="command", required=True)
    export = commands.add_parser("export")
    export.add_argument("folder", type=Path)
    export.add_argument("run_id", nargs="+")
    commands.add_parser("counts")
    commands.add_parser("sheet")
    args = parser.parse_args(argv)
    if args.command == "export":
        paths = [args.folder / f"{run_id}.json" for run_id in args.run_id]
        read = [exported(json.loads(path.read_text(encoding="utf-8"))) for path in paths]
        label = (
            "LIVE: run records of the product API, without the passages' texts and without the "
            "passages' words in the second judge's quotes"
        )
        lines = ",\n  ".join(json.dumps(run, ensure_ascii=False) for run in read)
        LIVE.mkdir(parents=True, exist_ok=True)
        RUNS.write_text(
            f'{{\n "_label": {json.dumps(label)},\n "runs": [\n  {lines}\n ]\n}}\n',
            encoding="utf-8",
        )
    elif args.command == "counts":
        _write(COUNTS, counts(runs()))
    else:
        made = rows(runs())
        SHEET.write_text(sheet(made), encoding="utf-8")
        _write(KEY, {"source": RUNS.name, "seed": SEED, "rows": made})
    return 0


def _write(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    raise SystemExit(main())
