"""The live runs of issue #189: what each run was given, said and had released, counted against the
decision rules the ticket fixed before the first run, and Erhan's blind sheet.

    python tools/commentary_rag/facts_runs.py export <runs folder> --write .../live/runs.json
    python tools/commentary_rag/facts_runs.py rules        # offline, from the committed runs
    python tools/commentary_rag/facts_runs.py sheet --write .../blind-sheet.md

``export`` copies the run records of the API (``TARIFHUB_ANALYST_RUNS``) without the passages'
texts, which are committed once (``passage_replay.inputs``). ``rules`` reads no verdict of a person:
whether a released statement is right is what the sheet asks.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import gate_replay
import passage_replay
import product_evidence

EVIDENCE = gate_replay.EVIDENCE / "2026-12-16-facts-guard"
RUNS = EVIDENCE / "live/runs.json"
DEMO = ("4700.00",)
ASIDE = {  # live runs of the session that the rules are not counted on
    "ca-20261215T233600Z-2b59aad6": "asked in the browser for the pictures",
    "ca-20261215T233946Z-53e22f6e": "asked in the browser for the pictures",
    "ca-20261215T234119Z-4c3813e4": "repeats the invalid answer of 1ca9e522",
}
CORE = "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."
STEP = re.compile(r"\b21[.,]6\b.*\b16[.,]6\b")  # of 4700.00, whatever else the statement says
DATED_BY = "2026-07-01/p5/s2.4/3"  # the passage that dates 4700.00; p7/s2.5/1 dates 1368.00
IN_FORCE = re.compile(r"\b(?:tritt|treten|in Kraft|Inkrafttreten|per|ab|zum)\b.*1\. Juli 2026")
AGREED = re.compile(r"vereinbar|geeinigt|einig", re.IGNORECASE)
PASSAGE_ID = re.compile(r"p\d+/s[\d.]+/(?:fn)?\d+", re.IGNORECASE)
# a number that stands in a statement only as the address of its source
ADDRESS = re.compile(
    r"Ausgabe|Fassung|Abschnitt|Kapitel|Ziffer|Seite|\bS\. ?\d|Passage|Änderungsdokument|Kommentar zu",
    re.IGNORECASE,
)


def _run(record: Mapping) -> dict:
    """One run record of the API, cut to what the evidence page and the replay read."""
    source, start = record["verification"]["source_check"], record["passages"]
    return {
        "run_id": record["run_id"],
        "created_at": record["created_at"],
        "route": record["provider"]["route"],
        "positions": re.findall(r"\b\d{4}\.\d{2}\b", record["question"]),
        "facts_version": record["evidence"].get("facts_version"),  # none on main's code
        "outcome": record["outcome"],
        "detail": record["detail"],
        "answer_problems": record["answer_problems"],
        "start": [[p["passage_id"], p["how"]] for p in start if p["how"] != "search"],
        "found": [p["passage_id"] for p in start if p["how"] == "search"],
        "dates_without_place": record["evidence"].get("dates_without_place", []),
        "answer": record["answer"],
        "verdicts": {f"{s['where']}:{s['index']}": s["verdicts"] for s in source.get("statements", [])},
        "gate": record["gate"],
        "attempts": record["attempts"],
        "input_tokens": sum(c["counted_input_tokens"] or 0 for c in record["calls"]),
        "seconds": round(record["elapsed_ms"] / 1000, 1),
        "cost_usd": {
            "model": record["cost_usd"],
            **{j["name"]: j["cost_usd"] for j in source["judges"]},
        },
    }


def runs() -> list[dict]:
    """The committed live runs, in the order they ran."""
    return json.loads(RUNS.read_text(encoding="utf-8"))["runs"]


def statements(run: Mapping) -> list[tuple[str, list[str], dict]]:
    """(text, citations, the gate's row) of each claim."""
    rows = {r["index"]: r for r in run["gate"]["statements"] if r["where"] == "claims"}
    claims = (run["answer"] or {"claims": []})["claims"]
    return [(c["text"], c["citations"], rows[n]) for n, c in enumerate(claims)]


def replayed(run: Mapping) -> answer_gate.Gated:
    """The run's recorded answer and verdicts through this checkout's gate (none for a run whose
    answer was refused as invalid)."""
    return gate_replay.replay(
        run["answer"],
        run["positions"],
        [*(pid for pid, _ in run["start"]), *run["found"]],
        gate_replay.recorded(run["verdicts"]),
        records=passage_replay.inputs()["after"],
    )


def only_for_its_source(text: str, row: Mapping) -> bool:
    """The guard alone holds the statement back, for a number that names its source."""
    return row["cause"] in answer_gate.GUARD_CAUSES and bool(ADDRESS.search(text))


def _claude(demo: Sequence[Mapping]) -> dict:
    """R1 to R4 over the runs of the demo question on the Claude route, under one wording."""
    agreed = [
        [t for t, _, _ in statements(run) if "fees for service" in t and AGREED.search(t)]
        for run in demo
    ]
    all_rows = [s for run in demo for s in statements(run)]
    released = sum(row["released"] for _, _, row in all_rows)
    return {
        "runs": len(demo),
        "R1 answers that report the agreement": sum(bool(a) for a in agreed),
        "R1 of them without «Laboranalys»": sum(any("Laboranalys" not in t for t in a) for a in agreed),
        "R2 answers whose core sentence the code confirms": sum(
            any(row["confirmed_by"] == "brief" for _, _, row in statements(run)) for run in demo
        ),
        "R2 of them word for word": sum(any(t == CORE for t, _, _ in statements(run)) for run in demo),
        "R3 statements withheld only for a source in the text": sum(
            only_for_its_source(t, row) for t, _, row in all_rows
        ),
        "R4 released": [released, len(all_rows)],
        "R4 statements per answer": round(len(all_rows) / len(demo), 2),
        "R4 invalid answers": sum(run["outcome"] != "answer" for run in demo),
        "R4 unconfirmed": sum(row["mark"] == "unconfirmed" for _, _, row in all_rows),
        "R4 withheld": sum(row["mark"] == "withheld" for _, _, row in all_rows),
    }


def foreign_numbers(run: Mapping) -> list[str]:
    """The released statements that name a passage in their text for a number it does not print
    (read here on its own: digit groups of the statement against those of the passage)."""
    records = passage_replay.inputs()["after"]
    found = []
    for text, cited, row in statements(run):
        named = PASSAGE_ID.findall(text)
        if not row["released"] or not named:
            continue
        own = " ".join(
            records[pid]["text"] for pid in cited if pid.lower().endswith(tuple(n.lower() for n in named))
        )
        groups = re.findall(r"\d+(?:[.,]\d+)*", PASSAGE_ID.sub("", re.sub(r"\d{4}-\d\d-\d\d/", "", text)))
        if set(groups) - set(re.findall(r"\d+(?:[.,]\d+)*", own)):
            found.append(text)
    return found


def on_the_change(text: str, cited: Sequence[str]) -> bool:
    """The statement gives the step of 4700.00, or its date from the passage that states it."""
    return bool(STEP.search(text) or DATED_BY in cited and IN_FORCE.search(text))


def _local(done: Sequence[Mapping]) -> dict:
    """L1 to L3 over the runs on the local route, under one wording."""
    demo = [r for r in done if tuple(r["positions"]) == DEMO]
    return {
        "runs": len(done),
        "L1 released statements on the step or the date, per demo run": [
            sum(
                row["released"] and on_the_change(text, cited)
                for text, cited, row in statements(run)
            )
            for run in demo
        ],
        "L2 released with a number the named passage does not print": sum(
            len(foreign_numbers(r)) for r in done
        ),
        "L3 not answered": [r["run_id"] for r in done if r["outcome"] != "answer"],
        "L3 input tokens and seconds": [[r["input_tokens"], r["seconds"]] for r in done],
    }


def rules(done: Sequence[Mapping]) -> dict:
    """The counts of R1 to R4 and of L1 to L3 per wording, without the runs set ``ASIDE``."""
    claude, local = defaultdict(list), defaultdict(list)
    for run in done:
        if run["run_id"] in ASIDE:
            continue
        if run["route"] != "claude":
            local[run["facts_version"]].append(run)
        elif tuple(run["positions"]) == DEMO:
            claude[run["facts_version"]].append(run)
    return {
        "claude, demo question": {v: _claude(of) for v, of in claude.items()},
        "local": {v: _local(of) for v, of in local.items()},
    }


def per_run(done: Sequence[Mapping]) -> Iterator[dict]:
    """One line per run: the question, what was released, what not and why, and what it cost."""
    for run in done:
        rows = statements(run)
        yield {
            "run_id": run["run_id"],
            "route": run["route"],
            "positions": run["positions"],
            "facts_version": run["facts_version"],
            "start": [pid for pid, _ in run["start"]],
            "found": run["found"],
            "released": [sum(row["released"] for *_, row in rows), len(rows)],
            "not_released": [f"{r['name']}: {r['reason']}" for *_, r in rows if not r["released"]],
            "input_tokens": run["input_tokens"],
            "seconds": run["seconds"],
            "cost_usd": run["cost_usd"],
        }


def sheet(done: Sequence[Mapping]) -> str:
    """The first run of each question on each route under the wording in use: every released
    statement with the place of its citations and room for a person's judgement. No mark, no score
    and no name of a judge."""
    records = passage_replay.inputs()["after"]
    first: dict[tuple, Mapping] = {}
    for run in done:
        if run["facts_version"] == product_evidence.facts_version():
            first.setdefault((run["route"], tuple(run["positions"])), run)
    lines = [
        "# Blindbogen: freigegebene Aussagen der neuen Live-Läufe",
        "",
        "Erster Lauf jeder Frage auf jeder Route mit den endgültigen Fakten (LIVE). Bitte jede Aussage am Original der zitierten "
        "Passagen prüfen und eintragen: wahr, teilweise oder falsch, mit dem Wort, an dem es liegt.",
    ]
    for number, ((route, positions), run) in enumerate(first.items(), start=1):
        shown = [(t, c) for t, c, row in statements(run) if row["released"]]
        lines += [
            "",
            f"## {number}. {' und '.join(positions)}, Route {'Claude' if route == 'claude' else 'lokal'}",
            "",
            f"Lauf `{run['run_id']}`." + ("" if shown else " Keine freigegebene Aussage."),
        ]
        if not shown:
            continue
        lines += [
            "",
            "| Nr. | Aussage | Zitierte Passagen (Seite, Abschnitt) | Urteil |",
            "| --- | --- | --- | --- |",
        ]
        for n, (text, cited) in enumerate(shown, start=1):
            places = "<br>".join(
                f"`{pid}` (S. {records[pid]['page']}, Abschnitt {records[pid]['section']})"
                for pid in cited
            )
            lines.append(f"| {number}.{n} | {text.replace('|', '/')} | {places or 'keine'} | |")
    return "\n".join(lines) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    """``export`` writes the committed runs, ``rules`` prints the counts, ``sheet`` the sheet."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("export", "rules", "sheet"))
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--write", type=Path)
    args = parser.parse_args(argv)
    if args.command == "export":
        paths = sorted(args.folder.glob("ca-*.json"))
        read = [json.loads(p.read_text(encoding="utf-8")) for p in paths]
        text = (
            '{\n "_label": "LIVE: run records of the product API, without the passages\' texts",\n "runs": [\n  '
            + ",\n  ".join(
                json.dumps(_run(r), ensure_ascii=False) for r in read if r["kind"] == "agent"
            )
            + "\n ]\n}\n"
        )
    elif args.command == "sheet":
        text = sheet(runs())
    else:
        text = json.dumps(
            {"rules": rules(runs()), "per_run": list(per_run(runs()))}, ensure_ascii=False, indent=1
        ) + "\n"
    if args.write:
        args.write.write_text(text, encoding="utf-8")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
