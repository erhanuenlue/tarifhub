"""One pass of the frozen check over a file of new statements. Paid.

    scripts/analyst python <this file> --answers <file> --pass 1        # then 2, then 3; run again, it goes on
    scripts/analyst python <this file> --answers <file> --pass 1 --reserve   # the reserve selections are in the file too

The file is a JSON list (or an object with the list under «statements»). Each statement has: id, group («search», «p» or a
name that begins with «control»), route («claude» or «local», null for a control), positions (list of numbers),
designation (an object number -> designation, a list in the order of positions, or a text for one position), edition,
text, citations, first_check, second_check, code_confirmed, shown_today; and, where it is there, answer: the name of the
answer it stands in.

Asked is what the product shows today on the judges' word, and every control. What code confirmed needs no question, and
what is withheld today stays withheld. A statement that equals a development case is left out, and the same text with the
same citations and positions counts once per route: one shown today before one that is not, then one of the first start
before one of the reserve, then by id, never by the order of the file. The model never learns the group, the route or
another check's verdict.

On screen stand only the statements put to the model, the calls, the technical failures, the seconds and the cost: the
author may still be judging. What the check would show or withhold says ``score.py``.

The first start fixes the cases: each start writes down every statement of the file by its SHA-256. From then on none may
change or go, in no pass. Once, with --reserve, further ones may come: the reserve selections of the rule.

The pass is refused with a changed or staged tracked file, an untracked file under tools/ (the input and this program's own
files beside it do not count), a commit that is not on GitHub, a frozen file that changed, and when the pass is complete.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from collections.abc import Collection, Mapping, Sequence
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parent))

import runner
from runner import CASES, FOLDER, ROOT, pc

FREEZE = FOLDER / "freeze.json"
PASSES = (1, 2, 3)
FIELDS = ("id", "group", "route", "positions", "designation", "edition", "text", "citations", "first_check", "second_check",
          "code_confirmed", "shown_today")  # fmt: skip
ROUTES = ("claude", "local")


# --- the freeze -------------------------------------------------------------------------------------


def fingerprint(path: Path) -> str:
    """The SHA-256 of a frozen file; of position_check.json without its keys ``modes`` and ``decision``, as JSON with
    sorted keys, no spaces and no escapes, in UTF-8: a route may be switched on without touching the freeze."""
    if path != pc.CONFIG:
        return hashlib.sha256(path.read_bytes()).hexdigest()
    settings = {k: v for k, v in json.loads(path.read_text(encoding="utf-8")).items() if k not in ("modes", "decision")}
    return hashlib.sha256(json.dumps(settings, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()).hexdigest()


def frozen(freeze: Path = FREEZE) -> dict:
    """The freeze, when every file in it is still the one that was frozen, and the known statements still give the frozen
    requests."""
    if not freeze.exists():
        raise SystemExit("refused: there is no freeze")
    held = json.loads(freeze.read_text(encoding="utf-8"))
    changed = [name for name, digest in held["files"].items() if fingerprint(ROOT / name) != digest]
    if changed:
        raise SystemExit(f"refused: frozen and changed: {', '.join(changed)}")
    if name := runner.request_changed(pc.question()):
        raise SystemExit(f"refused: the class or the request of the known statement {name} changed")
    return held


# --- the statements ---------------------------------------------------------------------------------


def is_control(row: Mapping) -> bool:
    return row["group"].startswith("control")


def identity(row: Mapping) -> tuple:
    """What makes two statements the same: the text (white space aside), the citations and the positions."""
    return " ".join(row["text"].split()), tuple(sorted(set(row["citations"]))), tuple(sorted(set(row["positions"])))


def _named(row: Mapping) -> tuple[tuple[str, str], ...]:
    codes, names = row["positions"], row["designation"]
    if isinstance(names, str) and len(codes) == 1:
        names = [names]
    if isinstance(names, Mapping):
        names = [names.get(c) for c in codes]
    if not codes or not isinstance(names, list) or len(names) != len(codes) or not all(isinstance(n, str) and n.strip() for n in names):
        raise SystemExit(f"refused: {row['id']}: a designation for each position is needed")
    return tuple(zip(codes, names, strict=True))


def statements(path: Path, records: Mapping[str, Mapping]) -> list[dict]:
    """The file's statements, checked for their form."""
    rows = json.loads(path.read_text(encoding="utf-8"))
    rows = rows["statements"] if isinstance(rows, dict) else rows
    for row in rows:
        if missing := [f for f in FIELDS if f not in row]:
            raise SystemExit(f"refused: {row.get('id')}: without {', '.join(missing)}")
        if unknown := [c for c in row["citations"] if c not in records]:
            raise SystemExit(f"refused: {row['id']}: no passage {unknown[0]} in the six commentaries")
        if not (is_control(row) or (row["group"] in ("search", "p") and row["route"] in ROUTES)):
            raise SystemExit(f"refused: {row['id']}: unknown group or route")
        if not (isinstance(row["code_confirmed"], bool) and isinstance(row["shown_today"], bool)):
            raise SystemExit(f"refused: {row['id']}: code_confirmed and shown_today are true or false")
        _named(row)
    if len({r["id"] for r in rows}) != len(rows):
        raise SystemExit("refused: an id stands twice")
    return rows


def sorted_out(rows: Sequence[Mapping], begun_with: Collection[str] = ()) -> tuple[list[dict], dict[str, str]]:
    """The statements that count, and why each other one does not: it equals a development case, or another statement of
    the same route (controls among themselves). Which of equal ones counts does not hang on the file's order: one the check
    is asked about, then one the first pass was begun with, then the smallest id. So a statement that was asked about
    once keeps its place, with whatever came of it."""
    known = {identity(c) for c in json.loads(CASES.read_text(encoding="utf-8"))["cases"]}
    first: dict[tuple, str] = {}
    for row in sorted(rows, key=lambda r: (not (r["shown_today"] or is_control(r)), r["id"] not in begun_with, r["id"])):
        first.setdefault((is_control(row) or row["route"], identity(row)), row["id"])
    counted, out = [], {}
    for row in rows:
        if identity(row) in known:
            out[row["id"]] = "development case"
        elif row["id"] not in first.values():
            out[row["id"]] = "repeated"
        else:
            counted.append(dict(row))
    return counted, out


def put_to_the_check(row: Mapping) -> bool:
    """Whether the check has a say: the judges' statements the product shows today, and every control."""
    return (row["shown_today"] or is_control(row)) and not row["code_confirmed"]


def prepared(rows: Sequence[Mapping], records: Mapping[str, Mapping]) -> list[pc.Prepared]:
    """The request of every statement the check has a say in, by the one function of the product."""
    return [
        pc.prepare(pc.Case(r["id"], r["text"], tuple(r["citations"]), _named(r)), records)
        for r in rows if put_to_the_check(r)
    ]  # fmt: skip


def ledger(answers: Path, number: int) -> runner.Ledger:
    """The ledger of a pass, beside the file it is about."""
    held = json.loads(FREEZE.read_text(encoding="utf-8"))
    about = {"format": "tarifhub-position-check-measurement/1", "pass": number, "question": held["question"],
             "model": held["model"], "effort": held["effort"], "files": held["files"]}  # fmt: skip
    return runner.Ledger(ledger_path(answers, number), about)


def ledger_path(answers: Path, number: int) -> Path:
    return answers.with_name(f"{answers.stem}.check-pass{number}.jsonl")


# --- the cases stay ---------------------------------------------------------------------------------


def as_cases(rows: Sequence[Mapping]) -> dict[str, str]:
    """Every statement of a file by the SHA-256 of all it holds, the ones that do not count included."""
    return {r["id"]: pc.jv.sha256(json.dumps(r, ensure_ascii=False, sort_keys=True)) for r in rows}


def recorded_cases(answers: Path) -> list[dict[str, str]]:
    """The sets of cases the passes were begun with, each once, in the order they came."""
    begun = []
    for number in PASSES:
        if ledger_path(answers, number).exists():
            begun += ledger(answers, number).starts
    sets: list[dict[str, str]] = []
    for row in sorted(begun, key=lambda r: r["begun"]):
        if row["cases"] not in sets:
            sets.append(row["cases"])
    return sets


def same_cases(answers: Path, rows: Sequence[Mapping], *, reserve: bool) -> frozenset[str]:
    """The statements the first pass was begun with, by id (all of them before that). Refused when a statement of any
    start is gone or changed, when others came without the reserve being named, and when others came a second time."""
    now, sets = as_cases(rows), recorded_cases(answers)
    for known in sets:
        if lost := [i for i, digest in known.items() if now.get(i) != digest]:
            raise SystemExit(f"refused: {lost[0]} is gone or changed since a pass was begun")
    if len(sets) + (bool(sets) and now not in sets) > 2:
        raise SystemExit("refused: the reserve came already, once is all the rule allows")
    first = frozenset(sets[0] if sets else now)
    if now.keys() - first and not reserve:
        raise SystemExit("refused: there are more statements than when the first pass was begun; name the reserve with --reserve")
    if any(r["id"] not in first and is_control(r) for r in rows):
        raise SystemExit("refused: the reserve is selections of a route, never controls")
    return first


# --- the state of the repository --------------------------------------------------------------------


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout


def clean(answers: Path) -> str:
    """The commit this runs at. Refused with a changed or staged tracked file, an untracked one under tools/, or a commit
    that is not on GitHub. The input and this program's own files beside it do not count."""
    own = {answers.resolve(), *(p.resolve() for p in answers.parent.glob(f"{answers.stem}.check-*"))}
    top = Path(_git("rev-parse", "--show-toplevel").strip()).resolve()
    for line in _git("status", "--porcelain=v1", "-z", "--untracked-files=all", "--no-renames").split("\0"):
        if not line:
            continue
        state, name = line[:2], line[3:]
        if (top / name).resolve() in own or (state == "??" and not name.startswith("tools/")):
            continue
        raise SystemExit(f"refused: {'untracked' if state == '??' else 'changed'}: {name}")
    head = _git("rev-parse", "HEAD").strip()
    _git("fetch", "--quiet", "origin")
    for line in _git("ls-remote", "--heads", "origin").splitlines():
        there = subprocess.run(["git", "-C", str(ROOT), "merge-base", "--is-ancestor", head, line.split()[0]], capture_output=True)
        if there.returncode == 0:
            return head
    raise SystemExit("refused: this commit is not on GitHub")


def main(argv: Sequence[str] | None = None, *, client: httpx.Client | None = None, sleep=time.sleep) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--answers", type=Path, required=True)
    parser.add_argument("--pass", dest="number", type=int, choices=PASSES, required=True)
    parser.add_argument("--reserve", action="store_true", help="the reserve selections are in the file too")
    args = parser.parse_args(argv)
    frozen()
    head = clean(args.answers)
    records = runner.commentary()
    every = statements(args.answers, records)
    counted, _ = sorted_out(every, same_cases(args.answers, every, reserve=args.reserve))
    chosen = prepared(counted, records)
    book = ledger(args.answers, args.number)
    if runner.result(chosen, pc.question(), book).complete and book.starts and book.starts[-1]["cases"] == as_cases(every):
        raise SystemExit("refused: this pass is complete")
    if not (key := os.environ.get(pc.judge().key)):
        raise SystemExit(f"refused: {pc.judge().key} is not set")
    book.add({"begun": runner.now(), "head": head, "cases": as_cases(every)})
    with client or httpx.Client() as http:
        found = runner.run(chosen, pc.question(), book, key, http, sleep=sleep)
    print(json.dumps(told(chosen, found, book)))
    if not found.complete:
        print("not complete: run the same command again")
    return 0 if found.complete else 1


def told(chosen: Sequence[pc.Prepared], found: runner.Pass, book: runner.Ledger) -> dict:
    """All that may stand on the screen: nothing here says how many statements the check would show or withhold."""
    asked = [p.case.id for p in chosen if p.kind != "none"]
    readings = [found.readings[i] for i in asked if i in found.readings]
    return {
        "statements_asked": len(readings),
        "calls": len(book.every),
        "technical_failures": sum(r.outcome == "technical" for r in readings),
        "seconds": round(sum(r["seconds"] for r in book.every), 1),
        "cost_usd": round(sum(r.cost_usd for r in readings), 2),
    }


if __name__ == "__main__":
    raise SystemExit(main())
