"""Count the arms of the experiment by rule.md, from the stored raw answers alone: no model, no number from a text.

    python score.py              prints the results
    python score.py --write      also writes results.json beside it

It shares no code with the experiment: it reads the raw answers itself.
"""

from __future__ import annotations

import hashlib
import json
import sys
from math import comb
from pathlib import Path

HERE = Path(__file__).resolve().parent
CASES = HERE.parents[2] / "experiments/reason-review/data/cases.json"

# arm: whose first reading it uses, whose first check, how many passes
ARMS = {"S": ("S", None, 3), "L": ("L", None, 3), "SC": ("S", "SC", 3), "SG": ("SG", None, 3)}
DESCRIBED = {
    "described-product": ("described-product", None, 1),
    "described-large-critic": ("L", "described-large-critic", 1),
    "described-small-critic": ("S", "described-small-critic", 1),
    "described-no-code-line": ("S", "described-no-code-line", 1),
    "described-reread": ("S", "SC", 1),
}
COMPARISONS = {"A1": ("L", "S"), "A2": ("SC", "S"), "A3": ("SG", "S")}
NAMES = {"S": "der kleine Leser allein", "L": "der grosse Leser", "SC": "der kleine Leser mit Gegenleser", "SG": "die Anweisung vom Programm"}
MINIMUM = 20  # judged untouched changes; with fewer nothing is tested
LEVEL = 0.05
SHEET = {"schema": "reason-review-answers/1", "sheet": "gruende-fedf2f4377b5"}


class Missing(Exception):
    """An arm without all its answers is not counted."""


def sheet(export: dict, raw_cases: bytes) -> dict[str, dict]:
    """The tasks of the judged sheet, refused unless it belongs to these very cases."""
    cases = json.loads(raw_cases)
    wanted = SHEET | {"cases_sha256": hashlib.sha256(raw_cases).hexdigest()}
    if wrong := [field for field, value in wanted.items() if export.get(field) != value]:
        raise SystemExit(f"STOP: the judgement belongs to another sheet: {wrong[0]}")
    sentences = {(s["edition"], s["section"]): {x["sid"] for x in s["sentences"]} for s in cases["sections"]}
    known = {c["id"]: sentences[c["edition"], c["section"]] for c in cases["changes"]}
    for change, task in export["tasks"].items():
        if change not in known or set(task["grund"]) - known[change]:
            raise SystemExit(f"STOP: the judgement names an unknown change or sentence: {change}")
    return export["tasks"]


def sign_test(first: int, second: int) -> float:
    """The exact two-sided sign test over the changes where exactly one arm is error-free."""
    n = first + second
    return min(1.0, 2 * sum(comb(n, k) for k in range(max(first, second), n + 1)) / 2**n) if n else 1.0


def finished(record: dict) -> dict | None:
    """The JSON object of an answer that came to its end, or None."""
    if record["stop"] not in ("stop", "end_turn"):
        return None
    try:
        data = json.loads(record["raw"])
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def marked(record: dict, sids: list[str]) -> list[str] | None:
    """The sentences a reader calls a reason, or None if its answer cannot be read."""
    rows = (finished(record) or {}).get("saetze")
    try:
        good = sorted(r["s"] for r in rows) == sorted(sids) and all(
            type(r["grund"]) is bool and type(r["aenderung"]) is bool and type(r["gilt_fuer"]) is str for r in rows
        )
    except (TypeError, KeyError):
        return None
    return sorted((r["s"] for r in rows if r["grund"]), key=sids.index) if good else None


def verdict(record: dict) -> str | None:
    data = finished(record) or {}
    words = ("ja", "nein", "unklar")
    good = type(data.get("gilt_fuer")) is str and data.get("trifft_zu") in words and data.get("erklaert_warum") in words
    return data["urteil"] if good and data.get("urteil") in ("bleibt", "weg", "unklar") else None


class Arm:
    """One arm: what it shows per change and pass, and what it used for that."""

    def __init__(self, name: str, stored: dict, sids: dict[str, list[str]]):
        self.name, self.stored, self.sids = name, stored, sids
        self.reads, self.checks, self.passes = (ARMS | DESCRIBED)[name]
        self.used: dict[tuple, dict] = {}

    def _answer(self, origin: str, change: str, number: int, role: str, round_: int, sid: str | None, reader):
        """The first readable of at most two answers, or None if both cannot be read."""
        for attempt in (1, 2):
            key = (origin, change, number, role, round_, sid, attempt)
            if key not in self.stored:
                raise Missing(f"arm {self.name} has no answer {key}")
            self.used[key] = self.stored[key]
            if (read := reader(self.stored[key])) is not None:
                return read
        return None

    def _round(self, change: str, number: int, round_: int) -> tuple[bool, list[str]]:
        reads, checks = (self.reads, self.checks) if round_ == 1 else (self.name, self.name)
        sids = self.sids[change]
        found = self._answer(reads, change, number, "reader", round_, None, lambda r: marked(r, sids))
        if found is None or checks is None:
            return found is not None, found or []
        said = {s: self._answer(checks, change, number, "critic", round_, s, verdict) for s in found}
        return None not in said.values(), [s for s in found if said[s] == "bleibt"]

    def shown(self, change: str, number: int) -> tuple[bool, list[str]]:
        """Whether every answer of the pass could be read, and the sentences it shows as the reason."""
        readable, shown = self._round(change, number, 1)
        if self.name == "described-reread" and readable and not shown and self._marked_any(change, number):
            return self._round(change, number, 2)
        return readable, shown

    def _marked_any(self, change: str, number: int) -> bool:
        return any(key[1:4] == (change, number, "critic") for key in self.used)


def complete(name: str, stored: dict, sids: dict[str, list[str]]) -> None:
    """Refuse an arm with a missing answer: for every change, also for one that is not counted."""
    arm = Arm(name, stored, sids)
    for change in sids:
        for number in range(1, arm.passes + 1):
            arm.shown(change, number)


def count_arm(name: str, stored: dict, sids: dict[str, list[str]], judged: dict[str, list[str]], clear: set[str]) -> dict:
    arm = Arm(name, stored, sids)
    per_change, unreadable, wrong, missed = {}, [], 0, 0
    for change, reasons in judged.items():
        good = 0
        for number in range(1, arm.passes + 1):
            readable, shown = arm.shown(change, number)
            good += readable and set(shown) == set(reasons)
            wrong += len(set(shown) - set(reasons))
            missed += len(set(reasons) - set(shown))
            if not readable:
                unreadable.append([change, number])
        per_change[change] = good
    needed = 2 if arm.passes == 3 else 1
    free = {change: good >= needed for change, good in per_change.items()}
    used = arm.used.values()
    return {
        "changes": len(free),
        "error_free": sum(free.values()),
        "clear": {"changes": len(clear & set(free)), "error_free": sum(free[c] for c in clear & set(free))},
        "wrongly_shown": wrong,
        "wrongly_missed": missed,
        "reasons_times_passes": arm.passes * sum(map(len, judged.values())),
        "unreadable": unreadable,
        "passes": arm.passes,
        "answers": len(used),
        "seconds": round(sum(r["seconds"] for r in used), 1),
        "input_tokens": sum(r["input_tokens"] for r in used),
        "output_tokens": sum(r["output_tokens"] for r in used),
        "cost_usd": round(sum(r["cost_usd"] for r in used), 4),
        "models": sorted({r["answered_by"] for r in used}),
        "error_free_passes": per_change,
        "error_free_changes": [change for change, is_free in free.items() if is_free],
    }


def compare(first: dict, second: dict, names: tuple[str, str], section: dict[str, str], tested: bool) -> dict:
    a, b = set(first["error_free_changes"]), set(second["error_free_changes"])
    only_a, only_b = len(a - b), len(b - a)
    p = sign_test(only_a, only_b)
    by_section: dict[str, int] = {}
    for change in first["error_free_passes"]:
        by_section[section[change]] = by_section.get(section[change], 0) + (change in a) - (change in b)
    shown = tested and p < LEVEL
    better = names[0] if only_a > only_b else names[1]
    if shown:
        text = f"Gezeigt: {NAMES[better][0].upper()}{NAMES[better][1:]} liest häufiger fehlerfrei."
    elif tested:
        text = "Ein Vorteil ist nicht gezeigt."
    else:
        text = "Nur ein Hinweis, kein Beleg: Hier wurde nach der Regel nicht geprüft, ob der Unterschied Zufall sein kann."
    return {
        "arms": list(names),
        "n": first["changes"],
        "a": len(a),
        "b": len(b),
        "only_a": only_a,
        "only_b": only_b,
        "p": round(p, 5),
        "tested": tested,
        "shown": shown,
        "better": better if shown else None,
        "sections": {"a": sum(v > 0 for v in by_section.values()), "b": sum(v < 0 for v in by_section.values()), "equal": sum(v == 0 for v in by_section.values())},
        "satz": text,
    }


def count(cases: dict, tasks: dict, records: list[dict], search: dict | None) -> dict:
    """Everything rule.md asks for. ``tasks`` is the judged sheet, ``records`` every stored line, ``search`` GEPA's candidates."""
    untouched = {c["id"]: c for c in cases["changes"] if c["group"] == "untouched"}
    sentences = {(s["edition"], s["section"]): [x["sid"] for x in s["sentences"]] for s in cases["sections"]}
    sids = {i: sentences[c["edition"], c["section"]] for i, c in untouched.items()}
    section = {i: f"{c['edition']} {c['section']}" for i, c in untouched.items()}
    clear = {i for i, c in untouched.items() if c["certainty"] == "clear"}
    read = {i: tasks[i] for i in untouched if i in tasks and tasks[i]["gelesen"]}
    judged = {i: t["grund"] for i, t in read.items() if not t["nicht_entscheidbar"]}
    stored: dict[tuple, dict] = {}
    for r in records:
        if "raw" not in r:  # the line an arm writes when it starts
            continue
        key = (r["arm"], r["change"], r["pass"], r["role"], r["round"], r.get("sid"), r["attempt"])
        if key in stored:
            raise SystemExit(f"STOP: two answers for {key}")
        stored[key] = r
    present = {r["arm"] for r in records}  # an arm that started must be complete
    started = [name for name in (*ARMS, *DESCRIBED) if name in present]
    for name in started:
        complete(name, stored, sids)
    arms = {name: count_arm(name, stored, sids, judged, clear) for name in started if judged}
    comparisons, go_on = {}, len(judged) >= MINIMUM
    for question, (first, second) in COMPARISONS.items():
        if first in arms and second in arms:
            comparisons[question] = compare(arms[first], arms[second], (first, second), section, go_on)
        elif question == "A3" and search:
            if search["winner"] == 0:  # known from the search alone, whatever has been measured
                text = "Das Programm fand keine bessere Anweisung als die von Hand."
            elif "SG" not in started:
                text = "Die Anweisung vom Programm ist noch nicht gemessen."
            elif "S" not in started:
                text = "Noch nicht verglichen: Der kleine Leser allein ist noch nicht gemessen."
            else:
                text = "Nicht verglichen: Kein Urteil zählt."
            comparisons["A3"] = {"satz": text}
        elif question == "A3" and "S" in arms:
            comparisons["A3"] = {"satz": "Nicht durchgeführt."}
        go_on = comparisons.get(question, {}).get("shown", False)  # without a shown answer the next ones are hints
    result = {
        "judged": len(judged),
        "clear": len(clear & set(judged)),
        "sections": len({section[i] for i in judged}),
        "without_a_reason": sum(not reasons for reasons in judged.values()),
        "undecidable": [i for i in read if read[i]["nicht_entscheidbar"]],
        "not_finished": [i for i in untouched if i not in read],
        "reason_elsewhere": [i for i in read if str(read[i].get("anderswo") or "").strip()],
        "comparisons": comparisons,
        "arms": arms,
    }
    if "L" in arms and "SC" in arms:
        n = len(judged)
        result["note"] = f"Zum Vergleich mit dem Gegenleser: Der grosse Leser allein liest {arms['L']['error_free']} von {n} fehlerfrei, der kleine mit Gegenleser {arms['SC']['error_free']}."
    if search:
        best, hand = search["candidates"][search["winner"]], search["candidates"][0]
        result["search"] = {"winner": search["winner"], "candidates": len(search["candidates"]), "metric_calls": search["metric_calls"], "hand_score": hand["score"], "best_score": best["score"]}
    return result


def main() -> None:
    lines = [line for file in sorted((HERE / "answers").glob("*.jsonl")) for line in file.read_text(encoding="utf-8").splitlines()]
    raw_cases = CASES.read_bytes()
    candidates = HERE / "answers/gepa/candidates.json"
    try:
        result = count(
            json.loads(raw_cases),
            sheet(json.loads((HERE / "judgement.json").read_text(encoding="utf-8")), raw_cases),
            [json.loads(line) for line in lines],
            json.loads(candidates.read_text(encoding="utf-8")) if candidates.is_file() else None,
        )
    except Missing as why:
        raise SystemExit(f"STOP: {why}") from None
    text = json.dumps(result, ensure_ascii=False, indent=1) + "\n"
    if "--write" in sys.argv[1:]:
        (HERE / "results.json").write_text(text, encoding="utf-8")
    print(text, end="")


if __name__ == "__main__":
    main()
