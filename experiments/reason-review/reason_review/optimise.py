"""GEPA rewrites the reader's instruction from its own mistakes; nothing else of the request changes.

    python -m reason_review.optimise        about three hours; stop and repeat it at any time

It trains on the group learn, chooses on the group select and never uses an untouched change. The writer of new
instructions sees learn only. The highest score on select wins, on a tie the earlier candidate.
"""

import hashlib
import json
import os
import re
import sys
from collections.abc import Callable
from functools import cache
from pathlib import Path

import dspy
from dspy.adapters.base import Adapter

from . import cases, config, freeze, judgement, models, request

NEEDED = {"learn": 16, "select": 7}  # judged changes, or the search does not run
MAX_METRIC_CALLS = 500  # about 16 seconds per reading: some two and a half hours, the writer included
MAX_LETTERS = 4000
QUOTE = 10  # words in a row
TRIES = 3  # of the writer, before the old instruction stays
FOLDER = config.ANSWERS / "gepa"

WRITER_SCHEMA = {
    "type": "object",
    "properties": {"anweisung": {"type": "string"}},
    "required": ["anweisung"],
    "additionalProperties": False,
}
WRITER_TASK = f"""Ein kleines Sprachmodell, der Leser, liest einen nummerierten Abschnitt aus dem Kommentar des BAG zu den Änderungen der Analysenliste. Er sagt für jeden Satz, ob er den Grund für genau EINE amtliche Änderung nennt. Ein Grund erklärt, warum genau diese Änderung erfolgt ist. Ein Satz kann die Änderung beschreiben und zugleich ihren Grund nennen. Ein Satz, der die Änderung nur wiederholt, ist kein Grund.

Unten stehen die Anweisung, nach der der Leser heute arbeitet, und einige Fälle: die Anfrage, und wo er richtig und wo er falsch lag. Schreib eine bessere Anweisung, die solche Fehler auch bei anderen Abschnitten verhindert.

Dafür gilt:
- Deutsch, höchstens {MAX_LETTERS} Zeichen.
- Nur allgemeine Regeln. Keine Positionsnummer und kein Zitat von {QUOTE} oder mehr Wörtern aus einem Abschnitt.
- Der Leser antwortet je Satz mit gilt_fuer (wenige Worte), grund (ja oder nein) und aenderung (ja oder nein). Dieses Format und die letzte Zeile der Anfrage sind fest und gehören nicht zur Anweisung."""


def read(instruction: str, change_id: str, send: Callable = models.send) -> tuple[list[dict] | None, str]:
    """The reader exactly as in the flow: one request, and one more if its answer cannot be read. Answers are stored."""
    if cases.changes()[change_id]["group"] not in NEEDED:
        raise freeze.Refused("the search never uses an untouched change")
    text = request.reader_text(instruction, change_id)
    rows, problem = None, ""
    for attempt, seed in ((1, 1), (2, 101)):
        schema = request.reader_schema(cases.sids(change_id))
        answer = _stored("readings", {"change": change_id, "attempt": attempt}, config.SMALL, text, schema, change_id, seed, send)
        rows, problem = request.read_reader(answer, cases.sids(change_id))
        if rows is not None:
            break
    return rows, problem


def abort(error: Exception) -> None:
    """End the process at once. DSPy would count an error as a score of 0 and go on; so the search stops with everything
    stored, and the same command goes on from there."""
    print(f"STOPPED: {type(error).__name__}: {error}", file=sys.stderr, flush=True)
    os._exit(3)


def call() -> str:
    return freeze.call()


def log_dir() -> Path:
    """Where GEPA keeps its own state, from which it goes on after a stop: a folder per call, so that a search never goes on
    from the state of a search under another call."""
    return config.RUNS / f"gepa-{call()[:12]}"


def check_books() -> None:
    """Refuse stored answers of the search that were made under another call, or before answers carried their call."""
    for book in ("readings", "writer"):
        if any(record.get("call") != call() for record in _book(str(FOLDER / f"{book}.jsonl")).values()):
            raise freeze.Refused(f"{book}.jsonl holds answers of another call: a search starts with none of them")


def _stored(book: str, at: dict, model: str, text: str, schema: dict, change_id: str | None, seed: int, send: Callable) -> dict:
    key = hashlib.sha256(json.dumps([text, seed]).encode()).hexdigest()
    check_books()
    found = _book(str(FOLDER / f"{book}.jsonl"))
    if key not in found:
        FOLDER.mkdir(parents=True, exist_ok=True)
        try:
            answer = send(model, text, schema, change_id=change_id, seed=seed)
        except Exception as error:  # no answer came, or the request was refused
            abort(error)
            raise
        found[key] = at | {"request_sha256": key, "call": call()} | answer
        with (FOLDER / f"{book}.jsonl").open("a", encoding="utf-8") as file:
            file.write(json.dumps(found[key], ensure_ascii=False) + "\n")
    return found[key]


@cache
def _book(path: str) -> dict[str, dict]:
    file = Path(path)
    lines = file.read_text(encoding="utf-8").splitlines() if file.is_file() else []
    return {record["request_sha256"]: record for record in map(json.loads, lines)}


def score(rows: list[dict] | None, reasons: list[str]) -> float:
    """F1 over the reason sentences: 1 if both sets are empty, 0 if the answer cannot be read."""
    if rows is None:
        return 0.0
    said, right = {row["s"] for row in rows if row["grund"]}, set(reasons)
    return 2 * len(said & right) / (len(said) + len(right)) if said or right else 1.0


def feedback(change_id: str, rows: list[dict] | None, problem: str, reasons: list[str]) -> str:
    if rows is None:
        return f"Die Antwort war nicht lesbar: Der Leser {problem}."
    texts = {s["sid"]: s["text"] for s in cases.section_of(change_id)["sentences"]}
    wrong = [
        f"{row['s']} «{texts[row['s']]}» Der Leser sagt: {'Grund' if row['grund'] else 'kein Grund'}, "
        f"der Satz gelte für «{row['gilt_fuer']}». Richtig ist: {'Grund' if row['s'] in reasons else 'kein Grund'}."
        for row in rows
        if row["grund"] != (row["s"] in reasons)
    ]
    right = f"Richtig ist: {', '.join(reasons) or 'kein Satz'} nennt den Grund."
    return "\n".join([*wrong, right]) if wrong else f"Alles richtig. {right}"


def metric(gold, pred, trace=None, pred_name=None, pred_trace=None):
    given = pred.answer
    return dspy.Prediction(
        score=score(given["rows"], gold.reasons),
        feedback=feedback(gold.change_id, given["rows"], given["problem"], gold.reasons),
    )


@cache
def _quotes() -> set[tuple[str, ...]]:
    """Every run of ten words in any section."""
    found = set()
    for section in cases.sections().values():
        words = re.findall(r"\w+", " ".join(s["text"] for s in section["sentences"]).lower())
        found |= {tuple(words[i : i + QUOTE]) for i in range(len(words) - QUOTE + 1)}
    return found


def refusal(instruction: str) -> str | None:
    """Why a new instruction is not accepted, or None. The words of a section are never repeated in the message."""
    words = re.findall(r"\w+", instruction.lower())
    if not words or sum(w in {"der", "die", "das", "und", "ein", "ist", "nicht", "satz"} for w in words) < len(words) / 20:
        return "Sie ist nicht auf Deutsch."
    if len(instruction) > MAX_LETTERS:
        return f"Sie hat {len(instruction)} Zeichen, erlaubt sind {MAX_LETTERS}."
    if re.search(r"\b\d{4}(\.\d{2})?\b", instruction):
        return "Sie enthält eine Positionsnummer oder eine andere vierstellige Zahl."
    if any(tuple(words[i : i + QUOTE]) in _quotes() for i in range(len(words) - QUOTE + 1)):
        return f"Sie enthält ein Zitat von {QUOTE} oder mehr Wörtern aus einem Abschnitt."
    return None


def writer_text(instruction: str, examples: list[dict]) -> str:
    """What the writer sees: the task, today's instruction, and cases of the group learn with what was right and wrong."""
    parts = [WRITER_TASK, f"HEUTIGE ANWEISUNG:\n{instruction}"]
    for number, example in enumerate(examples, 1):
        change_id = example["Inputs"]["change_id"]
        if cases.changes()[change_id]["group"] != "learn":
            raise freeze.Refused("the writer may see the group learn only")
        case = request.reader_text("", change_id).strip()
        parts.append(f"FALL {number}:\n{case}\n\nRÜCKMELDUNG ZU FALL {number}:\n{example['Feedback']}")
    return "\n\n".join(parts)


def propose(instruction: str, examples: list[dict], send: Callable = models.send) -> str:
    """A new instruction by the writer. One that breaks a rule is sent back with the reason; after three the old one stays."""
    text = writer_text(instruction, examples)
    for attempt in range(1, TRIES + 1):
        answer = _stored("writer", {"attempt": attempt}, config.WRITER, text, WRITER_SCHEMA, None, 1, send)
        data, why = request._parsed(answer)
        new = data.get("anweisung") if data else None
        why = f"Die Antwort war nicht lesbar: {why}." if not isinstance(new, str) else refusal(new.strip())
        if why is None:
            return new.strip()
        text += f"\n\nDEIN VERSUCH {attempt} WURDE NICHT ANGENOMMEN: {why} Schreib die Anweisung neu."
    return instruction


class Reader(dspy.Signature):
    """replaced by the instruction written by hand"""

    change_id: str = dspy.InputField()
    answer: dict = dspy.OutputField()


class Plain(Adapter):
    """DSPy builds no prompt of its own: the request is the one every reader gets."""

    def __call__(self, lm, lm_kwargs, signature, demos, inputs):
        rows, problem = read(signature.instructions, inputs["change_id"], lm.send)
        return [{"answer": {"rows": rows, "problem": problem}}]


class SmallReader(dspy.BaseLM):
    def __init__(self, send: Callable):
        super().__init__(model=config.SMALL)
        self.send = send


def search(train: dict[str, list[str]], select: dict[str, list[str]], log_dir, send: Callable = models.send, calls: int = MAX_METRIC_CALLS) -> dict:
    """Run GEPA and return every candidate with its scores on select, and which one won."""

    def write(candidate, reflective_dataset, components_to_update):
        return {name: propose(candidate[name], reflective_dataset[name], send) for name in components_to_update}

    def examples(judged):
        return [dspy.Example(change_id=i, reasons=r).with_inputs("change_id") for i, r in judged.items()]

    start = dspy.Predict(Reader.with_instructions(config.instruction("hand")))
    with dspy.context(lm=SmallReader(send), adapter=Plain()):
        gepa = dspy.GEPA(
            metric=metric,
            instruction_proposer=write,
            reflection_lm=None,
            max_metric_calls=calls,
            reflection_minibatch_size=3,
            num_threads=1,
            track_stats=True,
            seed=0,
            log_dir=str(log_dir),
        )
        found = gepa.compile(start, trainset=examples(train), valset=examples(select)).detailed_results
    scores = [float(s) for s in found.val_aggregate_scores]
    texts = [candidate.signature.instructions for candidate in found.candidates]
    return {
        "max_metric_calls": calls,
        "metric_calls": found.total_metric_calls,
        "learn": sorted(train),
        "select": sorted(select),
        "winner": first_best(scores),
        "candidates": [
            {"number": i, "score": scores[i], "parents": found.parents[i], "found_after_calls": found.discovery_eval_counts[i], "instruction": text}
            for i, text in enumerate(texts)
        ],
    }


def first_best(scores: list[float]) -> int:
    return scores.index(max(scores))


def check_winner() -> None:
    """The instruction that joins the freeze is the winner of the stored search, letter by letter, and still the one that
    came in by a commit of its own."""
    file, stored = config.INSTRUCTIONS["gepa"], FOLDER / "candidates.json"
    if not file.is_file() or not stored.is_file():
        raise freeze.Refused("the search has not run or kept the instruction written by hand")
    found = json.loads(stored.read_text(encoding="utf-8"))["candidates"]
    winner = first_best([candidate["score"] for candidate in found])
    if winner == 0 or found[winner]["instruction"] != config.instruction("gepa"):
        raise freeze.Refused("data/leser-gepa.txt is not the winner of the stored search")
    path = str(file.relative_to(config.REPO))
    added = freeze.first_commit(path)
    if not added or freeze.files_of(added) != [path] or freeze.git("diff", "--quiet", added, "--", path).returncode:
        raise freeze.Refused("data/leser-gepa.txt is not the file its own commit brought in")


def main() -> None:
    try:
        freeze.check()
    except freeze.Refused as why:
        raise SystemExit(f"REFUSED: {why}") from None
    tasks = judgement.load(freeze.JUDGEMENT)
    train, select = judgement.reasons(tasks, "learn"), judgement.reasons(tasks, "select")
    if len(train) < NEEDED["learn"] or len(select) < NEEDED["select"]:
        raise SystemExit(f"NOT RUN: {len(train)} judged changes in learn, {len(select)} in select, needed {NEEDED}")
    with freeze.alone(FOLDER):
        try:
            check_books()
        except freeze.Refused as why:
            raise SystemExit(f"REFUSED: {why}") from None
        found = search(train, select, log_dir())
    (FOLDER / "candidates.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    best = found["candidates"][found["winner"]]
    if found["winner"]:
        config.INSTRUCTIONS["gepa"].write_text(best["instruction"] + "\n", encoding="utf-8")
    print(f"{len(found['candidates'])} candidates, winner {found['winner']}: {best['score']:.3f} against {found['candidates'][0]['score']:.3f} by hand")


if __name__ == "__main__":
    main()
