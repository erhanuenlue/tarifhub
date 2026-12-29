"""The test of the repair: every learn and select change, read by the small model under three instructions.

    PYTHONPATH=experiments/reason-review experiments/reason-review/.venv/bin/python docs/evidence/2026-12-28-reason-review/repair/try_repair.py

The instructions are the one written by hand and the 7th and the 12th that the writer of the discarded search produced:
under the old call the 7th left sentences out and the 12th ran to the end of the context. They are used here only to test
the repair. Expected: no sentence left out and no answer at the ceiling. No untouched change is read. Every answer is kept
whole in after.jsonl; the same command goes on with what is missing and then prints the counts, before and after.
"""

import hashlib
import json
from collections import Counter
from pathlib import Path

from reason_review import cases, config, models, request

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "discarded-search"
TRIED = (0, 7, 12)


def instructions() -> list[str]:
    """The instruction by hand, then every instruction the writer of the discarded search produced, in its order."""
    texts = [config.instruction("hand")]
    for line in (OLD / "writer.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            new = json.loads(json.loads(line)["raw"])["anweisung"].strip()
        except (ValueError, KeyError, AttributeError):
            continue
        if new not in texts:
            texts.append(new)
    return texts


def why(answer: dict, change: str) -> str:
    return request.read_reader(answer, cases.sids(change))[1].split(":")[0]


def main() -> None:
    texts = instructions()
    changes = [i for i, c in cases.changes().items() if c["group"] in ("learn", "select")]
    file = HERE / "after.jsonl"
    lines = [json.loads(line) for line in file.read_text(encoding="utf-8").splitlines()] if file.is_file() else []
    done = {(a["instruction"], a["change"], a["attempt"]): a for a in lines}
    with file.open("a", encoding="utf-8") as out:
        for n in TRIED:
            for change in changes:
                text = request.reader_text(texts[n], change)
                for attempt, seed in ((1, 1), (2, 101)):  # as the flow and the search: one more request if the answer cannot be read
                    key = (n, change, attempt)
                    if key not in done:
                        answer = models.send(config.SMALL, text, request.reader_schema(cases.sids(change)), change_id=change, seed=seed)
                        done[key] = {"instruction": n, "change": change, "attempt": attempt} | answer
                        out.write(json.dumps(done[key], ensure_ascii=False) + "\n")
                        out.flush()
                    if not why(done[key], change):
                        break

    before = {}
    for line in (OLD / "readings.jsonl").read_text(encoding="utf-8").splitlines():
        record = json.loads(line)
        before[record["request_sha256"]] = record
    print("instruction (SHA-256 of its text) | call | answers | unreadable | of these: at the ceiling | sentences left out | other | longest answer in tokens | free text before the answer")
    for n in TRIED:
        old = []
        for change in changes:
            for seed in (1, 101):
                key = hashlib.sha256(json.dumps([request.reader_text(texts[n], change), seed]).encode()).hexdigest()
                if key in before:
                    old.append(before[key] | {"change": change})
        new = [a for (m, _, _), a in done.items() if m == n]
        name = "by hand" if n == 0 else f"the writer's no. {n}"
        for call, answers in (("old", old), ("repaired", new)):
            reasons = Counter(why(a, a["change"]) for a in answers)
            unreadable = sum(count for reason, count in reasons.items() if reason)
            cut, left = sum(a["stop"] == "length" for a in answers), reasons["lässt Sätze aus"]
            free = sum(bool((a.get("response") or {}).get("thinking")) for a in answers) if call == "repaired" else "not stored"
            print(f"{name} ({hashlib.sha256(texts[n].encode()).hexdigest()[:12]}) | {call} | {len(answers)} | {unreadable} | {cut} | {left} | {unreadable - cut - left} | "
                  f"{max((a['output_tokens'] for a in answers), default=0)} | {free}")
        other = Counter(why(a, a["change"]) for a in new) - Counter({"": 10**6, "lässt Sätze aus": 10**6})
        if other:
            print("   repaired, other reasons:", dict(other))


if __name__ == "__main__":
    main()
