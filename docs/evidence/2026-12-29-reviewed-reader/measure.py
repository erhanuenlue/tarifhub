"""Three passes of the reviewed reader over the cases of rule.md, with the program of the import.

    python measure.py plan       what will be asked; no model
    python measure.py probe      three changes of the experiment's learning group, to test the call itself
    python measure.py freeze     writes freeze.json: the checksums of everything an answer or a reading depends on
    python measure.py run        the three passes; run it again to go on after a stop
    python measure.py local      today's local reader once, described only (needs Ollama)
    python measure.py readings   builds readings/ from answers/ again and compares; no model

``run`` needs TARIFHUB_ANTHROPIC_KEY. Every answer's text and stop reason are written to answers/ before parsing and
is never asked for again. A request that brings no answer stops the run. The passes know no judgement:
``run`` refuses while judgement.json is there and a pass is not finished.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, date, datetime
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
TOOLS = REPO / "tools/commentary_rag"
sys.path[:0] = [str(TOOLS), str(REPO / "services/ingestion/src"), str(REPO / "services/api/src")]
sys.dont_write_bytecode = True

import edition_import  # noqa: E402 - from the paths above
import local_provider  # noqa: E402
import reviewed_reader as rr  # noqa: E402
import section_reader as sr  # noqa: E402

FIRST_CASES = REPO / "experiments/reason-review/data/cases.json"
PASSES = (1, 2, 3)
SIDE_BY_SIDE = 4  # changes read at the same time; within one change the calls follow each other
MAX_USD = 40.0  # all runs together: a guard against a loop
TOO_MANY = 5  # unread readings: then the call is broken, not the model
FROZEN = (  # what an answer or a reading depends on
    *(HERE / n for n in ("rule.md", "cases.json", "score.py", "describe.py", "demo_passages.py", "inputs.json", "measure.py")),
    *(TOOLS / n for n in ("reviewed_reader.py", "reviewed_change.py", "section_reader.py", "change_evidence.py", "corpus.py", "change_brief.py")),
    *(TOOLS / f"reviewed_{n}_instruction.txt" for n in ("reader", "critic")),
    FIRST_CASES,
)


class Stop(SystemExit):
    """The run ends here with a word that says why."""


# --- what is asked -------------------------------------------------------------------------------


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@cache
def steps() -> dict[str, tuple[list[sr.ChangeGroup], list[sr.Section]]]:
    """Per edition the change groups and the sections, as the import builds them (inputs.py)."""
    out = {}
    for step in _load(HERE / "inputs.json")["steps"]:
        groups = [sr.ChangeGroup(**(g | {"positions": tuple(g["positions"])})) for g in step["groups"]]
        sections = [sr.Section(**(s | {"sentences": tuple(sr.Sentence(**x) for x in s["sentences"])})) for s in step["sections"]]
        out[step["edition"]] = groups, sections
    return out


@cache
def pairs() -> dict[str, tuple[sr.Section, sr.ChangeGroup]]:
    """Every pair of a section and a change the import asks about, by name."""
    return {f"{s.key}/{g.gid}": (s, g) for groups, sections in steps().values() for s, g in rr.asked(groups, sections)}


def _first(group: str) -> dict[str, rr.Case]:
    data = _load(FIRST_CASES)
    sections = {(s["edition"], s["section"]): s for s in data["sections"]}
    out = {}
    for c in data["changes"]:
        if c["group"] == group:
            s = sections[c["edition"], c["section"]]
            sentences = tuple(sr.Sentence(x["sid"], x["page"], x["text"]) for x in s["sentences"])
            out[c["id"]] = rr.Case(c["title"], c["change"], c["positions"], c["edition"], s["section"], s["title"], sentences)
    return out


@cache
def units() -> dict[str, rr.Case]:
    """Everything one pass reads: the pairs of the import, then the 30 untouched changes of the experiment."""
    return {name: rr.case_of(g, s) for name, (s, g) in pairs().items()} | _first("untouched")


def check_cases() -> None:
    """The cases of the rule are the pairs the import asks, with the same change and the same sentences."""
    asked = pairs()
    cases = _load(HERE / "cases.json")
    for case in (*cases["new"], *cases["known"]):
        for group in case["groups"]:
            pair = asked.get(f"{case['edition']}/s{case['section']}/{group['gid']}")
            if pair is None and case["id"] == "A08":
                continue  # no section names this change in more than one word of its edit; not asked
            if pair is None or pair[1].key() != group["key"]:
                raise Stop(f"STOP: {case['id']} {group['gid']} is not what the import asks")
    for given in cases["sections"]:
        section = next(s for s in steps()[given["edition"]][1] if s.number == given["section"])
        mine = [asdict(s) for s in section.sentences if s.sid.startswith("S")]
        if mine != [s for s in given["sentences"] if s["sid"].startswith("S")]:
            raise Stop(f"STOP: section {given['section']} of {given['edition']} has other sentences on the sheet")


# --- the answers, each written once --------------------------------------------------------------


class Answers:
    """One file of answers, append-only: name of the change, role, sentence and attempt say which."""

    def __init__(self, name: str, *, resume: bool = False) -> None:
        self.path = HERE / "answers" / f"{name}.jsonl"
        self._lock = threading.Lock()
        self.found: dict[tuple, dict] = {}
        if self.path.is_file():
            raw = self.path.read_bytes()
            whole = raw[: raw.rfind(b"\n") + 1]
            if whole != raw:
                if not resume:
                    raise Stop(f"STOP: unfinished line in {self.path.name}")
                # Preserve a complete answer even if only its newline is missing. Never rewrite
                # the earlier answers when recovering from a crash in the middle of a write.
                with self.path.open("r+b") as file:
                    try:
                        json.loads(raw[len(whole):])
                    except (ValueError, UnicodeError):
                        file.truncate(len(whole))
                    else:
                        file.seek(0, os.SEEK_END)
                        file.write(b"\n")
                        whole = raw + b"\n"
                    file.flush()
                    os.fsync(file.fileno())
            for row in map(json.loads, whole.splitlines()):
                key = self._key(row)
                if key in self.found:
                    raise Stop(f"STOP: a second answer for {key}")
                self.found[key] = row

    @staticmethod
    def _key(row: dict) -> tuple:
        return row["unit"], row["role"], row["sid"], row["attempt"]

    def usd(self) -> float:
        """What these answers cost at list prices."""
        return sum(row["cost_usd"] for row in self.found.values())

    def write(self, row: dict) -> None:
        """One answer, on the disk before it is read."""
        with self._lock:
            if self._key(row) in self.found:
                raise Stop(f"STOP: a second answer for {self._key(row)}")
            self.path.parent.mkdir(exist_ok=True)
            with self.path.open("a", encoding="utf-8") as file:
                file.write(json.dumps(row, ensure_ascii=False) + "\n")
                file.flush()
                os.fsync(file.fileno())
            self.found[self._key(row)] = row

    def asker(self, unit: str, model: rr.Claude | None) -> rr.Ask:
        """How one change is asked: a stored answer first, the model only for what is missing."""

        def ask(role: str, text: str, schema: dict, sid: str, attempt: int) -> rr.Answer:
            sha = hashlib.sha256(json.dumps([text, schema, rr.identity()], sort_keys=True).encode()).hexdigest()
            row = self.found.get((unit, role, sid, attempt))
            if row is None:
                if model is None:
                    raise Stop(f"STOP: {self.path.name} has no answer for {unit} {role} {sid} attempt {attempt}")
                answer = model.ask(role, text, schema, sid, attempt)
                row = {
                    "unit": unit,
                    "role": role,
                    "sid": sid,
                    "attempt": attempt,
                    "at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "request_sha256": sha,
                    **asdict(answer),
                    "cost_usd": round(answer.cost_usd, 6),
                }
                self.write(row)
            elif row["request_sha256"] != sha:
                raise Stop(f"STOP: the stored answer for {unit} {role} {sid} belongs to another request")
            return rr.Answer(**{k: row[k] for k in rr.Answer.__dataclass_fields__})

        return ask


def _spent() -> float:
    folder = HERE / "answers"
    return sum(Answers(p.stem, resume=True).usd() for p in sorted(folder.glob("*.jsonl")) if p.stem != "local-1")


def _model() -> rr.Claude:
    key = os.environ.get("TARIFHUB_ANTHROPIC_KEY")
    if not key:
        raise Stop("STOP: TARIFHUB_ANTHROPIC_KEY is not set")
    return rr.Claude(key, limit_usd=MAX_USD - _spent())


def read(name: str, model: rr.Claude | None, cases: dict[str, rr.Case], say: Callable[[str], None] = print) -> dict[str, rr.Review]:
    """One file of answers, completed where one is missing, as reviews."""
    answers, stop = Answers(name, resume=model is not None), threading.Event()
    done: dict[str, rr.Review] = {}

    def one(item: tuple[str, rr.Case]) -> None:
        unit, case = item
        if stop.is_set():
            return
        try:
            done[unit] = rr.review(case, answers.asker(unit, model))
        except BaseException:
            stop.set()
            raise
        if sum(r.status != "read" for r in done.values()) >= TOO_MANY:
            stop.set()
            raise Stop(f"HALT: {TOO_MANY} readings of {name} have no usable answer; the call needs a look, not a repeat")

    try:
        with ThreadPoolExecutor(SIDE_BY_SIDE) as pool:
            for _ in pool.map(one, cases.items()):
                pass
    except rr.Unavailable as why:
        say(f"no answer: {why.code} {why.detail}".strip())
        raise Stop(f"STOPPED: {name} has {len(done)} of {len(cases)} changes; run it again to go on") from None
    unread = [u for u, r in done.items() if r.status != "read"]
    calls = sum(len(r.calls) for r in done.values())
    if calls != len(answers.found):
        raise Stop(f"STOP: unused answers in {answers.path.name}")
    say(f"{name}: {len(done)} changes, {calls} calls, {len(unread)} unread{': ' + ', '.join(unread) if unread else ''}, USD {answers.usd():.2f}")
    return {unit: done[unit] for unit in cases}


# --- from answers to readings --------------------------------------------------------------------


def _pair_reading(unit: str, done: rr.Review) -> sr.Reading:
    section, group = pairs()[unit]
    return rr.reading_of(section, group, done)


def _shown(edition: str, readings: list[sr.Reading], **rules) -> dict[tuple[str, str], dict]:
    """Per section and change what the console would show: the import's own rules over the readings of an edition."""
    groups, sections = steps()[edition]
    linked = sr.reasons(groups, sections, readings, **rules)
    out = {}
    for group in groups:
        item = next(i for i in linked[group.positions[0]] if i.gid == group.gid)
        for section in sections:
            quotes = {role: [q.sid for q in getattr(item, role) if q.section == section.number] for role in ("reasons", "statements")}
            out[section.number, group.gid] = quotes
    return out


def _rows(shown: dict[str, dict], status: Callable[[str, str, str], str]) -> Iterator[dict]:
    cases = _load(HERE / "cases.json")
    for case in (*cases["new"], *cases["known"]):
        for group in case["groups"]:
            state = status(case["edition"], case["section"], group["gid"])
            found = shown[case["edition"]][case["section"], group["gid"]] if state == "read" else {"reasons": [], "statements": []}
            yield {"case": case["id"], "group": group["gid"], "status": state, **found}


def _file(arm: str, number: int, rows: list[dict]) -> str:
    head = {"schema": "reviewed-reader-readings/1", "arm": arm, "pass": number, "readings": rows}
    return json.dumps(head, ensure_ascii=False, indent=1) + "\n"


def reviewed_files(number: int, done: dict[str, rr.Review]) -> dict[str, str]:
    """The files of one pass: the cases of the rule; beside them the pairs the import asks that are no case; and of
    the first pass the July readings as the import stores them, which it shows if the rule says ``reviewed``."""
    rules = {"hold": rr.hold, "role_of": rr.roles}
    readings = {unit: _pair_reading(unit, done[unit]) for unit in pairs()}
    shown = {e: _shown(e, [r for r in readings.values() if r.section.startswith(e)], **rules) for e in steps()}

    def status(edition: str, section: str, gid: str) -> str:
        r = readings.get(f"{edition}/s{section}/{gid}")
        return r.status if r else "not_asked"

    rows = list(_rows(shown, status))
    named = {(c["edition"], c["section"], g["gid"]) for part in ("new", "known") for c in _load(HERE / "cases.json")[part] for g in c["groups"]}
    beside = []
    for section, group in pairs().values():
        if (section.edition, section.number, group.gid) not in named:
            state = status(section.edition, section.number, group.gid)
            # R counts every reading. Unjudged pairs have no ticks and enter no accuracy
            # calculation. Keep their status in the file score.py counts and their roles beside it.
            rows.append({"case": section.key + "/" + group.gid, "group": group.gid, "status": state})
            found = shown[section.edition][section.number, group.gid]
            beside.append({"edition": section.edition, "section": section.number, "group": group.gid, "positions": list(group.positions), "status": state, **found})
    for case in _first("untouched"):
        r = done[case]
        ok = r.status == "read"
        rows.append({"case": case, "group": "", "status": r.status, "reasons": list(r.kept) if ok else [], "statements": list(r.described) if ok else []})
    files = {
        f"reviewed-{number}.json": _file("reviewed", number, rows),
        f"beside-{number}.json": _file("beside", number, beside),
    }
    if number == 1:
        july = [r.to_json() for unit, r in readings.items() if unit.startswith("2026-07-01")]
        stored = {"schema": "reviewed-readings/1", "edition": "2026-07-01", "identity": rr.identity(), "readings": july}
        files["first-pass-july.json"] = json.dumps(stored, ensure_ascii=False, indent=1) + "\n"
    return files


def _keep(files: dict[str, str], *, compare: bool) -> None:
    folder = HERE / "readings"
    folder.mkdir(exist_ok=True)
    for name, text in files.items():
        if compare and (folder / name).read_text(encoding="utf-8") != text:
            raise Stop(f"DIFFERENT: readings/{name} is not what the answers give")
        if not compare:
            (folder / name).write_text(text, encoding="utf-8")


# --- the commands --------------------------------------------------------------------------------


def _sums() -> dict[str, str]:
    return {str(p.relative_to(REPO)): hashlib.sha256(p.read_bytes()).hexdigest() for p in FROZEN}


def _git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(REPO), *args], capture_output=True, text=True, check=True).stdout.strip()


def freeze() -> None:
    """Write freeze.json once."""
    check_cases()
    target = HERE / "freeze.json"
    if target.exists():
        raise Stop("STOP: freeze.json is there already")
    held = {"schema": "reviewed-reader-freeze/1", "at": datetime.now(UTC).isoformat(timespec="seconds"), "identity": rr.identity(), "sha256": _sums()}
    target.write_text(json.dumps(held, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("freeze.json written: commit and push it before the first pass")


def check_freeze() -> None:
    """The files are the frozen ones, and the freeze is committed."""
    target = HERE / "freeze.json"
    if not target.is_file():
        raise Stop("STOP: nothing is frozen")
    held = _load(target)
    changed = [name for name, sha in _sums().items() if held["sha256"].get(name) != sha]
    if changed or held["identity"] != rr.identity():
        raise Stop(f"STOP: changed after the freeze: {', '.join(changed) or 'the settings'}")
    names = [*held["sha256"], str(target.relative_to(REPO))]
    if _git("status", "--porcelain", "--", *names) or not _git("ls-files", "--", names[-1]):
        raise Stop("STOP: the frozen files are not committed")


def run() -> None:
    """The three passes and their readings."""
    check_freeze()
    check_cases()
    if (HERE / "judgement.json").exists():
        done = all((HERE / "readings" / f"reviewed-{n}.json").exists() for n in PASSES)
        raise Stop("nothing to do: three passes are read" if done else "STOP: the judgement is here and a pass is not finished")
    model = _model()
    for number in PASSES:
        _keep(reviewed_files(number, read(f"reviewed-{number}", model, units())), compare=False)


def probe() -> None:
    """The longest section, the most sentences and one more change of the learning group: is every answer usable?"""
    learning = _first("learn")
    by_length = sorted(learning, key=lambda c: len(rr.reader_text(learning[c])))
    chosen = dict.fromkeys((by_length[-1], max(learning, key=lambda c: len(learning[c].sentences)), by_length[0], by_length[len(by_length) // 2]))
    done = read("probe", _model(), {c: learning[c] for c in list(chosen)[:3]})
    for unit, review in done.items():
        calls = [f"{c['role']} {c['sid']} {c['stop']} {c['output_tokens']} tokens {c['seconds']} s".replace("  ", " ") for c in review.calls]
        print(unit, review.status, *calls, sep="\n  ")
    if any(r.problems for r in done.values()):
        raise Stop("HALT: an answer of the probe could not be used")


def local() -> None:
    """Today's local reader over both steps, once, as the import asks it."""
    reader = sr.OllamaReader(
        os.environ.get("TARIFHUB_ANALYST_OLLAMA", "http://127.0.0.1:11434"),
        local_provider.DEFAULT_MODEL,
        num_ctx=local_provider.NUM_CTX,
    )
    target = HERE / "answers" / "local-1.json"
    kept = _load(target) if target.is_file() else {}
    before = {step["edition"]: step["before"] for step in _load(HERE / "inputs.json")["steps"]}
    for edition, (groups, sections) in steps().items():
        label = edition_import._label(date.fromisoformat(before[edition]), date.fromisoformat(edition))
        offered = sr.candidates(sections, groups)
        for section in sections:
            if section.key not in kept:
                reading = sr.read_section(section, offered[section.key], reader, model=reader.model_id, edition_label=label)
                kept[section.key] = reading.to_json()
                target.parent.mkdir(exist_ok=True)
                target.write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
                print(section.key, reading.status, f"{reading.seconds} s", flush=True)
    _keep(_local_files(kept), compare=False)


def _local_files(kept: dict) -> dict[str, str]:
    readings = {key: sr.Reading.from_json(r) for key, r in kept.items()}
    shown = {e: _shown(e, [r for r in readings.values() if r.section.startswith(e)]) for e in steps()}

    def status(edition: str, section: str, _gid: str) -> str:
        return readings[f"{edition}/s{section}"].status

    return {"local-1.json": _file("local", 1, list(_rows(shown, status)))}


def readings() -> None:
    """The files in readings/ follow from answers/ by the frozen program."""
    check_cases()
    for number in PASSES:
        _keep(reviewed_files(number, read(f"reviewed-{number}", None, units(), say=lambda _: None)), compare=True)
    if (HERE / "answers/local-1.json").is_file():
        _keep(_local_files(_load(HERE / "answers/local-1.json")), compare=True)
    print("readings/ is what answers/ gives")


def plan() -> None:
    """What will be asked."""
    check_cases()
    longest = max(units().values(), key=lambda c: len(rr.reader_text(c)))
    for edition in steps():
        print(edition, sum(u.startswith(edition) for u in pairs()), "pairs of a section and a change")
    print(len(_first("untouched")), "untouched changes of the experiment")
    print(len(PASSES), "passes,", len(PASSES) * len(units()), "readings, each followed by one call per sentence called a reason")
    print("longest request:", len(rr.reader_text(longest)), "characters,", len(longest.sentences), "sentences")


COMMANDS = {f.__name__: f for f in (plan, probe, freeze, run, local, readings)}


def main() -> None:
    """One command at a time, one process at a time."""
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        raise Stop(f"STOP: name one of {', '.join(COMMANDS)}")
    with (Path(tempfile.gettempdir()) / "tarifhub-reviewed-reader.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise Stop("STOP: another process measures") from None
        COMMANDS[sys.argv[1]]()


if __name__ == "__main__":
    main()
