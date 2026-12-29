"""The development of the check on known cases. Its figures are development figures, no measurement of quality.

    scripts/analyst python <this file> requests                 # class and request hash of the 103 statements, offline
    scripts/analyst python <this file> requests --check         # exit 1 when a class or a request changed
    scripts/analyst python <this file> probe k1-v1              # paid: two real calls
    scripts/analyst python <this file> run k1-v1 --pass 1       # paid: one pass; run again, it goes on where it stopped
    scripts/analyst python <this file> tables                   # results.json from the ledgers, offline
    scripts/analyst python <this file> page                     # the tables of README.md, and errors.md, from results.json
    scripts/analyst python <this file> freeze                   # freeze.json, only when no class and no request changed

``runs/`` holds a ledger per pass. A discarded pass lies in ``runs/discarded/`` with the reason in its file name's
``.txt`` neighbour. The paid commands stop at ``GUARD_USD`` over all ledgers: a guard against a loop, not a target.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from collections import Counter
from collections.abc import Mapping
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import measure
import runner
from runner import CASES, FOLDER, REQUESTS, pc

RUNS = FOLDER / "runs"
GUARD_USD = 100.0
PASSES = (1, 2, 3)
MIN_CAUGHT, MAX_LOST, MAX_TECHNICAL = 0.80, 0.10, 0.02


def cases() -> list[dict]:
    return json.loads(CASES.read_text(encoding="utf-8"))["cases"]


def versions() -> list[str]:
    """Every wording there is, the first candidate first."""
    folder = pc.WORDING
    return sorted(p.name.split(".")[0] for p in folder.iterdir() if p.name[:2] in ("k1", "k2") and "-v" in p.name)


def requests() -> dict:
    """Per wording and statement: the class of its tie, the passages that complete it, and the SHA-256 of its request."""
    out = {}
    for name in versions():
        for p in runner.development(pc.question(name)):
            row = out.setdefault(p.case.id, {"class": p.kind if p.case.citations else "no passage", "how": p.how,
                                             "completed_by": len(p.envelopes) - len(set(p.case.citations)), "request": {}})  # fmt: skip
            row["request"][name] = p.sha256
    return out


def _about(name: str, kind: str) -> dict:
    asked = pc.question(name)
    return {
        "format": "tarifhub-position-check-ledger/1", "question": name, "pass": kind, "model": pc.judge().model,
        "effort": pc.judge().level, "system_sha256": pc.jv.sha256(asked.system), "schema_sha256": pc.jv.sha256(asked.schema),
        "cases_sha256": pc.hashlib.sha256(CASES.read_bytes()).hexdigest(),
    }  # fmt: skip


def spent() -> float:
    """What every paid call of this folder cost, by the tokens of its reply."""
    total = 0.0
    for path in RUNS.rglob("*.jsonl"):
        for line in path.read_text(encoding="utf-8").splitlines()[1:]:
            row = json.loads(line)
            if row.get("status") == 200:
                total += pc.read(runner._reply(row), {}).cost_usd
    return total


def paid(name: str, kind: str, chosen: list[pc.Prepared]) -> runner.Pass:
    key = os.environ.get(pc.judge().key)
    if not key:
        raise SystemExit(f"{pc.judge().key} is not set")
    if spent() >= GUARD_USD:
        raise SystemExit("the guard of the development is reached: nothing was asked")
    ledger = runner.Ledger(RUNS / f"{name}-{kind}.jsonl", _about(name, kind))
    with httpx.Client() as client:
        found = runner.run(chosen, pc.question(name), ledger, key, client, may_go_on=lambda: spent() < GUARD_USD)
    print(f"{name} {kind}: {len(chosen)} statements, complete {found.complete}, stopped {found.stopped}, all runs USD {spent():.2f}")
    return found


def probe(name: str) -> None:
    """The longest known case and one constructed one. It tests the form of the call."""
    every = [p for p in runner.development(pc.question(name)) if p.kind != "none"]
    known = [p for p in every if not p.case.id.startswith("c")]
    longest = max(known, key=lambda p: (len(p.envelopes), len(json.dumps(p.body)), p.case.id))
    chosen = [longest, next(p for p in every if p.case.id == "c04")]
    found = paid(name, "probe", chosen)
    for p in chosen:
        r = found.readings[p.case.id]
        print(json.dumps({"id": p.case.id, "passages": len(p.envelopes), "outcome": r.outcome, "error": r.error, "finish": r.finish,
                          "model": r.model, "tokens": r.tokens, "cost_usd": r.cost_usd, "answer": r.answer,
                          "quotes": [(q["id"], q["outcome"], q["quote"]) for q in r.quotes]}, ensure_ascii=False, indent=1))  # fmt: skip


# --- what the passes came to ------------------------------------------------------------------------


def one_pass(name: str, kind: str, path: Path | None = None) -> dict:
    """The counts of one pass, from its ledger."""
    asked, rows = pc.question(name), {r["id"]: r for r in cases()}
    chosen = runner.development(asked)
    ledger = runner.Ledger(path or RUNS / f"{name}-{kind}.jsonl", _about(name, kind))
    found = runner.result(chosen, asked, ledger)
    if not found.complete:  # figures of a part would read as figures of the whole
        return {"question": name, "pass": kind, "complete": False, "good_enough": False, "with_a_reply": len(ledger.settled)}
    by_label: dict[str, Counter] = {}
    for name_, reading in found.readings.items():
        by_label.setdefault(rows[name_]["label"], Counter())[reading.outcome] += 1
    caught = sum(n for o, n in by_label.get("tie", Counter()).items() if pc.OUTCOMES[o].caught)
    lost = sum(n for o, n in by_label.get("right", Counter()).items() if pc.OUTCOMES[o].lost)
    called = [p for p in chosen if p.kind != "none"]
    readings = [found.readings[p.case.id] for p in called if p.case.id in found.readings]
    technical = sum(r.outcome == "technical" for r in readings)
    replies = [r for p in called if (r := ledger.final(p.case.id))]
    not_tied, right = (sum(r["label"] == label for r in rows.values()) for label in ("tie", "right"))
    return {
        "question": name, "pass": kind, "complete": found.complete,
        "not_tied": not_tied, "caught": caught, "right": right, "lost": lost,
        "good_enough": found.complete and caught >= MIN_CAUGHT * not_tied and lost <= MAX_LOST * right,
        "outcomes": {label: dict(sorted(c.items())) for label, c in sorted(by_label.items())},
        "statements_asked": len(called), "requests": len(ledger.every), "technical": technical,
        "technical_share": round(technical / len(called), 4), "counts": technical <= MAX_TECHNICAL * len(called),
        "tokens_in": sum(r.tokens.get("input") or 0 for r in readings),
        "tokens_out": sum(r.tokens.get("output") or 0 for r in readings),
        "seconds": round(sum(r.seconds for r in replies), 1), "slowest_s": max((r.seconds for r in replies), default=None),
        "longer_than_120_s": sum(r.seconds > 120 for r in replies),
        "cost_usd": round(sum(r.cost_usd for r in readings), 2), "models": sorted({r.model for r in readings if r.model}),
        "started": min((r.at for r in replies), default=None), "ended": max((r.at for r in replies), default=None),
        "stops": ledger.stops,
        "wrong": [_said(rows[i], r) for i, r in found.readings.items()
                  if (rows[i]["label"] == "right" and pc.OUTCOMES[r.outcome].lost)
                  or (rows[i]["label"] == "tie" and not pc.OUTCOMES[r.outcome].caught)],
    }  # fmt: skip


def _said(row: Mapping, r: pc.Reading) -> dict:
    answer = r.answer or {}
    return {
        "id": row["id"], "label": row["label"], "positions": row["positions"], "text": row["text"], "outcome": r.outcome, "error": r.error,
        "means": answer.get("meint"), "why": answer.get("begruendung"), "quotes": [[q["id"], q["outcome"], q["quote"]] for q in r.quotes],
    }  # fmt: skip


def tables() -> dict:
    out: dict = {"note": "Development figures on known cases, no measurement of quality.", "passes": [], "incomplete": [], "discarded": []}
    for path in sorted(RUNS.glob("*-pass*.jsonl")):
        name, _, kind = path.stem.rpartition("-")
        made = one_pass(name, kind)
        out["passes" if made["complete"] else "incomplete"].append(made)
    for path in sorted((RUNS / "discarded").glob("*.jsonl")):
        name, kind = path.stem.split(".")[0].rsplit("-", 1)
        out["discarded"].append({**one_pass(name, kind, path), "why": path.with_suffix(".txt").read_text(encoding="utf-8").strip()})
    out["paid_usd"] = round(spent(), 2)
    return out


# --- the page and the freeze ------------------------------------------------------------------------


def _passes_table(made: Mapping) -> str:
    rows = [
        "| Candidate, pass | Not tied, withheld | Right, withheld | «ja» without a quote that holds | Technical | Calls "
        "| Tokens in / out | Slowest call | Over 120 s | USD | Good enough |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|",
    ]
    for p in made["passes"]:
        unquoted = sum(p["outcomes"].get(label, {}).get("unquoted", 0) for label in ("tie", "right"))
        rows.append(
            f"| {p['question']}, {p['pass'][-1]} | {p['caught']} of {p['not_tied']} | {p['lost']} of {p['right']} | {unquoted} "
            f"| {p['technical']} | {p['statements_asked']} | {p['tokens_in']:,} / {p['tokens_out']:,} | {p['slowest_s']:.1f} s "
            f"| {p['longer_than_120_s']} | {p['cost_usd']:.2f} | {'yes' if p['good_enough'] else 'no'} |"
        )
    return "\n".join(rows)


def _split_table(made: Mapping) -> str:
    """Who withheld the statements that do not apply: the known ones and the constructed ones apart, by class."""
    rows = [
        "| Not tied statements | Count | Withheld by code | Put to the model | Withheld by K1, passes 1, 2, 3 | Withheld by K2 |",
        "|---|---:|---:|---:|---|---|",
    ]
    held = json.loads(REQUESTS.read_text(encoding="utf-8"))
    every = [c for c in cases() if c["label"] == "tie"]
    groups = {
        "known, judged by the author": lambda c: not c["source"].startswith("constructed"),
        "constructed, same section": lambda c: c["source"] == "constructed, same section",
        "constructed, another section": lambda c: c["source"] == "constructed, another section",
    }
    for name, belongs in groups.items():
        own = [c["id"] for c in every if belongs(c)]
        asked = [i for i in own if held[i]["class"] != "none"]
        cells = []
        for question in ("k1-v1", "k2-v1"):
            passes = [p for p in made["passes"] if p["question"] == question]
            missed = [sum(w["id"] in asked for w in p["wrong"] if w["label"] == "tie") for p in passes]
            cells.append(", ".join(str(len(asked) - m) for m in missed) + f" of {len(asked)}")
        rows.append(f"| {name} | {len(own)} | {len(own) - len(asked)} | {len(asked)} | {cells[0]} | {cells[1]} |")
    return "\n".join(rows)


def _reported_table(made: Mapping) -> str:
    names = {"tie_page_only": "judged with one page only", "other": "another fault", "open": "only the excerpt was read"}
    head = " | ".join(f"{p['question']}, {p['pass'][-1]}" for p in made["passes"])
    rows = [f"| Reported, not counted | Count | {head} |", "|---|---:|" + "---|" * len(made["passes"])]
    for label, name in names.items():
        cells = []
        for p in made["passes"]:
            of = p["outcomes"].get(label, {})
            shown = of.get("confirmed", 0)
            cells.append(f"{shown} shown, {sum(of.values()) - shown} withheld")
        rows.append(f"| {name} | {sum(c['label'] == label for c in cases())} | " + " | ".join(cells) + " |")
    return "\n".join(rows)


def _errors(made: Mapping, question: str, label: str) -> str:
    """Every error of a candidate on one kind of statement, word for word, with what the model gave as its reason."""
    found: dict[str, list[tuple[str, Mapping]]] = {}
    for p in made["passes"]:
        for w in p["wrong"] if p["question"] == question else ():
            if w["label"] == label:
                found.setdefault(w["id"], []).append((p["pass"][-1], w))
    out = []
    for name, rows in sorted(found.items()):
        first, numbers = rows[0][1], ", ".join(n for n, _ in rows)
        asked = ", ".join(first["positions"])
        out.append(f"- **{name}**, asked about {asked}, {'passes' if len(rows) > 1 else 'pass'} {numbers}: «{first['text']}»")
        for n, w in rows:
            out.append(f"    - Pass {n}, `{w['outcome']}`{', ' + w['error'] if w['error'] else ''}: {w['why'] or 'no reason'}")
    return "\n".join(out)


def page(*, check: bool) -> int:
    """The generated parts of README.md between their marker lines, and errors.md with every error of both candidates."""
    made = json.loads((FOLDER / "results.json").read_text(encoding="utf-8"))
    blocks = {
        "passes": _passes_table(made),
        "split": _split_table(made),
        "reported": _reported_table(made),
        "k1-right": _errors(made, "k1-v1", "right"),
        "k1-not-tied": _errors(made, "k1-v1", "tie"),
    }
    readme, errors = FOLDER / "README.md", FOLDER / "errors.md"
    text = before = readme.read_text(encoding="utf-8")
    for name, body in blocks.items():
        whole = re.compile(rf"(<!-- develop: {name} -->\n).*?(<!-- /develop -->)", re.S)
        if len(whole.findall(text)) != 1:
            raise SystemExit(f"README.md needs the block «{name}» once")
        text = whole.sub(lambda m, body=body: f"{m[1]}\n{body}\n\n{m[2]}", text)
    parts = [
        "# Every error of the development, word for word",
        "",
        "Written by `scripts/develop.py page` from `results.json`. Development figures on known cases. The page is [README.md](README.md).",
    ]
    kinds = {"right": "right statements that were withheld", "tie": "statements that do not apply and were not withheld"}
    for question in versions():
        for label, name in kinds.items():
            parts += ["", f"## {question}: {name}", "", _errors(made, question, label) or "None."]
    listed = "\n".join(parts) + "\n"
    if check:
        return int(text != before or listed != errors.read_text(encoding="utf-8"))
    readme.write_text(text, encoding="utf-8")
    errors.write_text(listed, encoding="utf-8")
    return 0


def freeze() -> dict:
    """What is fixed: every file that decides an outcome or a figure, by its SHA-256, and the settings of the call."""
    asked, j = pc.question(), pc.judge()
    if name := runner.request_changed(asked):
        raise SystemExit(f"no freeze: the class or the request of {name} is not that of the final passes")
    passes = [one_pass(asked.id, f"pass{n}") for n in PASSES]
    if not all(p["complete"] and p["good_enough"] and p["counts"] for p in passes):
        raise SystemExit("no freeze: the chosen candidate is not good enough in every pass")
    tool, scripts = runner.ROOT / "tools/commentary_rag", FOLDER / "scripts"
    files = [
        tool / "position_tie.py", tool / "position_check.py", pc.CONFIG,
        pc.WORDING / f"{asked.id}.system.txt", pc.WORDING / "k1.schema.json",
        scripts / "measure.py", scripts / "score.py", scripts / "runner.py", FOLDER / "rule.md", CASES, REQUESTS,
    ]  # fmt: skip
    return {
        "format": "tarifhub-position-check-freeze/1",
        "question": asked.id,
        "files": {str(p.relative_to(runner.ROOT)): measure.fingerprint(p) for p in files},
        "how_position_check_json_is_hashed": "without its keys modes and decision, as JSON with sorted keys, the separators , and :, "
        "no ASCII escapes, in UTF-8",
        "requests": "requests.json holds the SHA-256 of the whole request of each known statement; measure.py and score.py build them "
        "anew and refuse when one differs",
        "model": j.model,
        "effort": j.level,
        "api": j.api,
        "max_output_tokens": j.max_output_tokens,
        "timeout_s": j.timeout_s,
        "retry": pc.load()["retry"],
        "usd_per_million_tokens": {"input": j.input, "output": j.output},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("command", choices=("requests", "probe", "run", "tables", "page", "freeze"))
    parser.add_argument("question", nargs="?")
    parser.add_argument("--pass", dest="number", type=int, choices=PASSES)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.command == "probe":
        probe(args.question)
        return 0
    if args.command == "run":
        found = paid(args.question, f"pass{args.number}", runner.development(pc.question(args.question)))
        return 0 if found.complete else 1
    if args.command == "page":
        return page(check=args.check)
    make = {"requests": requests, "tables": tables, "freeze": freeze}[args.command]
    made = make()
    target = FOLDER / {"requests": "requests.json", "tables": "results.json", "freeze": "freeze.json"}[args.command]
    text = json.dumps(made, ensure_ascii=False, indent=1) + "\n"
    if args.check:
        return int(text != target.read_text(encoding="utf-8"))
    target.write_text(text, encoding="utf-8")
    for p in made.get("passes", []) + made.get("discarded", []) if args.command == "tables" else ():
        shown = ("question", "pass", "complete", "caught", "not_tied", "lost", "right", "good_enough", "technical", "cost_usd", "slowest_s")
        print({k: p[k] for k in shown if k in p})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
