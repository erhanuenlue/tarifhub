"""Run one arm on the untouched changes: every answer is stored once, and a stored one is never asked for again.

    python -m reason_review.runner S            all 30 changes, three passes; stop and repeat it at any time

An arm that builds on another one (``reads``, ``checks``) takes that arm's stored answers and refuses where one is missing.
"""

import hashlib
import json
import os
import sys
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from langgraph.checkpoint.memory import InMemorySaver

from . import cases, config, flow, freeze, models, optimise

THREE = {"passes": 3}
ARMS: dict[str, dict] = {
    # the four arms of the comparison
    "S": {"reader": "small", "critic": None, **THREE},
    "L": {"reader": "large", "critic": None, **THREE},
    "SC": {"reader": "small", "critic": "large", "reads": "S", **THREE},
    "SG": {"reader": "small", "critic": None, "instruction": "gepa", **THREE},
    # described only, one pass
    "described-product": {"reader": "small", "critic": None, "instruction": "product"},
    "described-large-critic": {"reader": "large", "critic": "large", "reads": "L"},
    "described-small-critic": {"reader": "small", "critic": "small", "reads": "S"},
    "described-no-code-line": {"reader": "small", "critic": "large", "reads": "S", "code_line": False},
    "described-reread": {"reader": "small", "critic": "large", "reads": "S", "checks": "SC", "reread": True},
}


class Answers:
    """The stored answers: one file per arm, one line per answer, written once."""

    def __init__(self, folder: Path):
        self.folder, self.lock, self.found = folder, threading.Lock(), {}
        for file in sorted(folder.glob("*.jsonl")):
            for line in file.read_text(encoding="utf-8").splitlines():
                record = json.loads(line)
                if "raw" in record:
                    self.found[self.key(record["arm"], record["change"], record)] = record

    @staticmethod
    def key(arm: str, change_id: str, at: dict) -> tuple:
        return (arm, change_id, at["pass"], at["role"], at["round"], at.get("sid"), at["attempt"])

    def write(self, arm: str, record: dict) -> None:
        with self.lock, (self.folder / f"{arm}.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(record, ensure_ascii=False) + "\n")
            file.flush()
            os.fsync(file.fileno())


def source(arm: str, at: dict) -> str:
    """The arm whose stored answer is used here: the first reading and the first check may come from another one."""
    borrowed = {"reader": "reads", "critic": "checks"}[at["role"]]
    return ARMS[arm].get(borrowed, arm) if at["round"] == 1 else arm


def asker(arm: str, answers: Answers, send=models.send, errors: list | None = None):
    """``errors`` holds the first error of the run: after it nothing more is sent, also not by a case already under way."""
    commit, call = freeze.commit(), freeze.call()

    def ask(role, model, text, schema, change_id, seed, at) -> dict:
        origin = source(arm, at)
        key = answers.key(origin, change_id, at)
        request = hashlib.sha256(text.encode()).hexdigest()
        if stored := answers.found.get(key):
            if (stored["request_sha256"], stored["model"], stored.get("call")) != (request, model, call):
                raise freeze.Refused(f"the stored answer {key} belongs to another request or to another call")
            return stored
        if origin != arm:
            raise freeze.Refused(f"arm {origin} holds no answer {key}: run it first")
        if errors:
            raise freeze.Refused("stopped after an error")
        answer = send(model, text, schema, change_id=change_id, seed=seed)
        record = {"arm": arm, "change": change_id, **at, "request_sha256": request, "commit": commit, "call": call, **answer}
        answers.write(arm, record)
        answers.found[key] = record
        return record

    return ask


def run(arm: str, folder: Path, send=models.send, say=print) -> None:
    with freeze.alone(folder):
        _run(arm, Answers(folder), send, say)


def _run(arm: str, answers: Answers, send, say) -> None:
    given = ARMS[arm]
    freeze.check()
    if strangers := sorted({key[0] for key, record in answers.found.items() if record.get("call") != freeze.call()}):
        raise freeze.Refused(f"stored answers of {', '.join(strangers)} belong to another call")  # of any arm, borrowed or not
    if given.get("instruction") == "gepa":
        optimise.check_winner()
    answers.folder.mkdir(parents=True, exist_ok=True)
    instruction = config.INSTRUCTIONS[given.get("instruction", "hand")]
    files = {"cases": config.CASES, "rule": freeze.RULE, "call": freeze.CALL, "reader": instruction, "critic": config.INSTRUCTIONS["critic"]}
    hashes = {name: hashlib.sha256(file.read_bytes()).hexdigest() for name, file in files.items()}
    answers.write(arm, {"arm": arm, "start": {"commit": freeze.commit(), "sha256": hashes, "switches": given}})
    errors: list[BaseException] = []
    ask = asker(arm, answers, send, errors)
    names = ("reader", "critic", "instruction", "code_line", "reread")
    switches = {name: given[name] for name in names if name in given}


    def one(job: tuple[int, str]) -> str:
        number, change_id = job
        if errors:
            return "not started"
        app = flow.build(ask, InMemorySaver())
        try:
            flow.advance(app, "run", change_id, switches | {"pass": number})
        except BaseException as error:
            errors.append(error)
            raise
        done = flow.halt(app, "run")
        return f"{arm} pass {number} {change_id}: {'read' if done['readable'] else 'UNREADABLE'}"

    jobs = [(n, i) for n in range(1, given.get("passes", 1) + 1) for i, c in cases.changes().items() if c["group"] == "untouched"]
    local = given["critic"] == "small" or (given["reader"] == "small" and ("reads" not in given or given.get("reread")))
    with ThreadPoolExecutor(1 if local else 4) as pool:
        try:
            for count, line in enumerate(pool.map(one, jobs), 1):
                say(f"{count}/{len(jobs)} {line}", flush=True)
        except BaseException:
            if errors:  # the error that came first, not the first case it stopped
                raise errors[0] from None
            raise


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ARMS:
        raise SystemExit(f"STOP: name one arm of {', '.join(ARMS)}")
    try:
        run(sys.argv[1], config.ANSWERS)
    except freeze.Refused as why:
        raise SystemExit(f"REFUSED: {why}") from None
