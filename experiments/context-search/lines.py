"""A model writes one line per passage that says where it belongs; code checks every line.

    scripts/analyst python experiments/context-search/lines.py ours        our instruction, Claude Opus 5.6
    scripts/analyst python experiments/context-search/lines.py published   the wording Anthropic published, «Answer in German.» added
    scripts/analyst python experiments/context-search/lines.py local       the instruction chosen for K, the local model through Ollama

One request after the other. After every answer the file is written, so a run that stops goes on where it was. An answer
the check rejects is asked for again once; no other line is asked for twice and none is corrected by hand. The attempts
stay in the file.
"""

from __future__ import annotations

import fcntl
import json
import os
import re
import sys
import time
import urllib.request
from datetime import UTC, datetime

import arms
import common
from common import DATA, E5_LIMIT, EMBEDDER, EMBEDDER_REVISION, LOCAL_OPTIONS, LOCAL_WRITER, WRITER, WRITER_EFFORT, day, load, save

KEY = "TARIFHUB_ANTHROPIC_KEY"
CLAUDE = "https://api.anthropic.com"
OLLAMA = "http://127.0.0.1:11434/api/chat"
LOCK = "/tmp/tarifhub-schwere-laeufe.lock"  # shared with the other heavy work on this Mac
MOST_WORDS = 90  # our instruction only; the published wording knows no such limit
CACHE_FROM = 2000  # characters: a shorter document lies below the 512 tokens from which Claude caches
NUMBER = re.compile(r"(?<![\d.])\d{4}(?:\.\d{2})?(?!\d)")  # a position number or a year


def now() -> str:
    """The time in UTC, to the second."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def document(edition: str) -> str:
    """The whole commentary as the writer reads it: its title and all its passages in their order."""
    own = [p["text"] for p in common.passages() if p["edition"] == edition]
    return "\n\n".join([f"Kommentar des BAG zu den Änderungen der Analysenliste, gültig ab {day(edition)}", *own])


def parts(instruction: str, edition: str, passage: str) -> tuple[str | None, str, str]:
    """The system prompt, the part of the request that is the same for the whole commentary, and the rest."""
    whole = document(edition)
    if instruction == "ours":
        system = (DATA / "line-instruction.txt").read_text(encoding="utf-8").strip()
        return system, f"<kommentar>\n{whole}\n</kommentar>", f"\n<stelle>\n{passage}\n</stelle>"
    wording = (DATA / "published-instruction.txt").read_text(encoding="utf-8").strip() + " Answer in German."
    first, rest = wording.split("</document>")
    return None, first.replace("{{WHOLE_DOCUMENT}}", whole) + "</document>", rest.replace("{{CHUNK_CONTENT}}", passage)


def request(instruction: str, passage: dict) -> dict:
    """The one Messages request for a passage. Claude Opus 5.6 always thinks, so nothing is said about it."""
    system, same, rest = parts(instruction, passage["edition"], passage["text"])
    first = {"type": "text", "text": same}
    if len(same) >= CACHE_FROM:
        first["cache_control"] = {"type": "ephemeral"}
    body = {
        "model": WRITER,
        "max_tokens": 16000,
        "output_config": {"effort": WRITER_EFFORT},
        "messages": [{"role": "user", "content": [first, {"type": "text", "text": rest}]}],
    }
    return body | ({"system": system} if system else {})


def claude():
    """The one place that touches the key: it goes to the Anthropic client and nowhere else."""
    if os.environ.get("ANTHROPIC_API_KEY") or not os.environ.get(KEY):
        raise SystemExit(f"refused: {KEY} has to be set and ANTHROPIC_API_KEY must not be")
    import anthropic  # noqa: PLC0415 - only this step needs it

    return anthropic.Anthropic(api_key=os.environ[KEY], base_url=CLAUDE, max_retries=0, timeout=300)


def ask_claude(client, instruction: str, passage: dict) -> dict:
    """One answer of Claude: text, why it stopped, model field, tokens."""
    said = client.messages.create(**request(instruction, passage))
    usage = said.usage
    return {
        "text": "".join(block.text for block in said.content if block.type == "text"),
        "stopped": said.stop_reason,
        "finished": said.stop_reason == "end_turn",  # not «refusal», not «max_tokens»
        "model": said.model,
        "tokens": {
            "input": usage.input_tokens,
            "cache_write": usage.cache_creation_input_tokens or 0,
            "cache_read": usage.cache_read_input_tokens or 0,
            "output": usage.output_tokens,
        },
    }


def ask_local(instruction: str, passage: dict, seed: int) -> dict:
    """The same request to the model on this Mac, one at a time under the shared lock."""
    system, same, rest = parts(instruction, passage["edition"], passage["text"])
    messages = ([{"role": "system", "content": system}] if system else []) + [{"role": "user", "content": same + rest}]
    # truncate and shift off: a request that does not fit is an error, never a shortened commentary
    # think off, said aloud: left open, Ollama can put the whole answer of this model into a field of its own
    body = {"model": LOCAL_WRITER, "messages": messages, "stream": False, "think": False, "truncate": False, "shift": False, "options": LOCAL_OPTIONS | {"seed": seed}}
    asked = urllib.request.Request(OLLAMA, json.dumps(body).encode(), {"Content-Type": "application/json"})
    direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with open(LOCK, "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        began, clock = now(), time.perf_counter()  # the wait for the lock is not the model's time
        with direct.open(asked, timeout=900) as response:
            said = json.load(response)
        seconds = round(time.perf_counter() - clock, 1)
    return {
        "asked": began,
        "seconds": seconds,
        "text": said["message"]["content"],
        "stopped": said.get("done_reason"),
        "finished": said.get("done_reason") == "stop",
        "model": said["model"],
        "tokens": {"input": said.get("prompt_eval_count"), "output": said.get("eval_count")},
    } | ({"thinking": said["message"]["thinking"]} if said["message"].get("thinking") else {})


def e5_tokens():
    """The count of e5's own tokenizer with the product's prefix, without loading the model itself."""
    os.environ["HF_HUB_OFFLINE"] = "1"
    from tarifhub_ingest.embeddings.embedder import _e5_input  # noqa: PLC0415
    from transformers import AutoTokenizer  # noqa: PLC0415

    tokenizer = AutoTokenizer.from_pretrained(EMBEDDER, revision=EMBEDDER_REVISION)
    return lambda text: len(tokenizer(_e5_input(text, kind="passage"), add_special_tokens=True, verbose=False)["input_ids"])


def problems(answer: dict, passage: dict, count, *, most_words: int | None) -> list[str]:
    """What is wrong with an answer; nothing means the line is accepted."""
    line, found = answer["text"].strip(), []
    if not answer["finished"]:
        found.append(f"not finished: {answer['stopped']}")
    if not line:
        return found + ["empty"]
    if "\n" in line:
        found.append("more than one paragraph")
    if most_words and len(line.split()) > most_words:
        found.append(f"{len(line.split())} words")
    if (tokens := count(f"{line} {passage['text']}")) > E5_LIMIT:
        found.append(f"line and passage together {tokens} tokens")
    return found


def foreign_numbers(line: str, edition: str) -> list[str]:
    """Position numbers and years in a line that stand nowhere in its commentary."""
    known = document(edition)
    return [n for n in dict.fromkeys(NUMBER.findall(line)) if not re.search(rf"(?<![\d.]){re.escape(n)}(?!\d)", known)]


def write(name: str, ask, count, instruction: str) -> None:
    """Every passage without an entry gets its one or two attempts; the file is saved after each passage."""
    target = DATA / f"lines-{name}.json"
    body = load(target) if target.exists() else {
        "what": f"one line per passage, instruction «{instruction}», {LOCAL_WRITER if name == 'local' else WRITER}",
        "instruction": instruction,
        "settings": LOCAL_OPTIONS | {"think": False} if name == "local" else {"effort": WRITER_EFFORT},
        "lines": {},
    }
    for passage in common.passages():
        if passage["id"] in body["lines"]:
            continue
        attempts = []
        for number in (1, 2):
            asked, clock = now(), time.perf_counter()
            answer = ask(instruction, passage, number)
            wrong = problems(answer, passage, count, most_words=MOST_WORDS if instruction == "ours" else None)
            attempts.append({"asked": asked, "seconds": round(time.perf_counter() - clock, 1), **answer, "problems": wrong})
            if not wrong:
                break
        line = "" if wrong else answer["text"].strip()
        body["lines"][passage["id"]] = {"line": line, "foreign_numbers": foreign_numbers(line, passage["edition"]), "attempts": attempts}
        save(target, body)
        print(passage["id"], attempts[-1]["seconds"], "s", "; ".join(wrong) or "ok", flush=True)
        if wrong and name == "ours":
            raise SystemExit("stop: our instruction left a passage without a line")
    print("done:", summary(body), flush=True)


def summary(body: dict) -> dict:
    """What a file of lines holds, counted."""
    rows = body["lines"]
    attempts = [a for r in rows.values() for a in r["attempts"]]
    kinds = ("input", "cache_write", "cache_read", "output")
    return {
        "lines": sum(bool(r["line"]) for r in rows.values()),
        "without_line": [pid for pid, r in rows.items() if not r["line"]],
        "asked_twice": [pid for pid, r in rows.items() if len(r["attempts"]) > 1],
        "foreign_numbers": {pid: r["foreign_numbers"] for pid, r in rows.items() if r["foreign_numbers"]},
        "models": sorted({a["model"] for a in attempts}),
        "tokens": {k: sum(a["tokens"].get(k) or 0 for a in attempts) for k in kinds},
        "seconds": round(sum(a["seconds"] for a in attempts), 1),
    }


def main(name: str) -> None:
    if name == "local":
        write(name, lambda instruction, passage, number: ask_local(instruction, passage, seed=number), e5_tokens(), arms.chosen())
    else:
        client = claude()
        write(name, lambda instruction, passage, number: ask_claude(client, instruction, passage), e5_tokens(), name)


if __name__ == "__main__":
    if len(sys.argv) != 2 or sys.argv[1] not in ("ours", "published", "local"):
        raise SystemExit(__doc__)
    main(sys.argv[1])
