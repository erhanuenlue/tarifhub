"""The ONE function that sends a request to a model, for the page, the runner and GEPA alike, and what it refuses."""

import fcntl
import json
import os
import time
import urllib.error
import urllib.request
from collections.abc import Callable
from functools import cache

from . import cases, config, freeze, request, trace


def send(
    model: str,
    text: str,
    schema: dict,
    *,
    change_id: str | None = None,
    seed: int = 1,
    waiting: Callable[[bool], None] = lambda now: None,
) -> dict:
    """Ask a model once and return its answer with model, stop reason, tokens, times and cost. ``response`` is everything
    the provider sent, as it came. ``raw`` is the text of the answer; for a reading it is that text as rows (request.old_form).

    ``change_id`` None is the writer of instructions, which may see the group learn only. The group is taken from the
    change AND from the sentences found in the text itself. An untouched section passes only after freeze.check(). Freeze
    and limit are checked again right before the request to the local model, because it can wait long for its turn. An error that brings no answer is
    raised and never repeated here.
    """
    if (model == config.WRITER) != (change_id is None):
        raise freeze.Refused("only the writer asks without a change, and it asks about nothing else")
    group = cases.changes()[change_id]["group"] if change_id else "learn"
    if stray := cases.groups_in(text) - {group}:
        raise freeze.Refused(f"the request holds sentences of another group: {', '.join(sorted(stray))}")

    def guard() -> None:
        if spent() >= config.MAX_USD:
            raise freeze.Refused(f"all runs together reached USD {config.MAX_USD:.0f}")
        if group == "untouched":
            freeze.check()

    guard()
    if model in config.USD_PER_MILLION:
        answer = _ask_claude(model, text, schema)
        with config.SPEND.open("a", encoding="utf-8") as file:
            file.write(json.dumps({"model": model, "cost_usd": answer["cost_usd"], "at": answer["started_ns"]}) + "\n")
    else:
        answer = _ask_ollama(model, text, schema, seed, waiting, guard)
    if request.for_sentences(schema):
        answer["raw"] = request.old_form(answer["raw"])
    trace.chat(answer)
    return answer


def spent() -> float:
    config.SPEND.parent.mkdir(parents=True, exist_ok=True)
    lines = config.SPEND.read_text(encoding="utf-8").splitlines() if config.SPEND.is_file() else []
    return sum(json.loads(line)["cost_usd"] for line in lines)


def _answer(model: str, provider: str, started: int, ended: int, tokens: tuple[int, int], **rest) -> dict:
    return {
        "model": model,
        "provider": provider,
        "started_ns": started,
        "ended_ns": ended,
        "seconds": round((ended - started) / 1e9, 3),
        "input_tokens": tokens[0],
        "output_tokens": tokens[1],
        "cost_usd": round(config.cost(model, *tokens), 6),
        **rest,
    }


def _ollama(path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        config.OLLAMA + path,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json"},
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # this computer, never a proxy
    try:
        with opener.open(request, timeout=900) as response:
            return json.load(response)
    except urllib.error.HTTPError as error:
        raise RuntimeError(f"Ollama: {error.code} {error.read().decode(errors='replace')[:300]}") from None


@cache
def _digest(model: str) -> str:
    return next(m["digest"] for m in _ollama("/api/tags")["models"] if m["name"] == model)


def _ask_ollama(model: str, text: str, schema: dict, seed: int, waiting: Callable[[bool], None], guard: Callable[[], None]) -> dict:
    options = {"temperature": 0, "seed": seed, "num_ctx": config.NUM_CTX, "num_predict": config.NUM_PREDICT}
    body = {
        "model": model,
        # The request and nothing else, between the model's own chat marks, sent to /api/generate. On /api/chat Ollama lets
        # this model write a free block before the answer, also with think false; the schema binds only after it, and an
        # instruction can make the model write there until the context is full (repair/cause.jsonl).
        "prompt": text.join(config.SMALL_TURN),
        "raw": True,
        "think": False,
        "stream": False,
        "format": schema,
        "options": options,
        # a request that does not fit is an error, and a full context ends the answer: nothing is cut in silence
        "truncate": False,
        "shift": False,
    }
    asked = time.time_ns()
    with config.LOCK.open("a") as lock:
        waiting(True)
        fcntl.flock(lock, fcntl.LOCK_EX)
        waiting(False)
        digest = _digest(model)
        guard()  # the last thing before the request
        started = time.time_ns()
        data = _ollama("/api/generate", body)
        ended = time.time_ns()
    return _answer(
        model,
        "ollama",
        started,
        ended,
        (data["prompt_eval_count"], data["eval_count"]),
        raw=data["response"],
        stop=data["done_reason"],
        answered_by=data["model"],
        digest=digest,
        parameters=options | {"think": False},
        response=data,
        waited_s=round((started - asked) / 1e9, 3),
        load_s=round(data.get("load_duration", 0) / 1e9, 3),
    )


@cache
def _claude():
    import anthropic

    return anthropic.Anthropic(
        api_key=os.environ["TARIFHUB_ANTHROPIC_KEY"], base_url="https://api.anthropic.com", max_retries=0, timeout=600
    )


def _ask_claude(model: str, text: str, schema: dict) -> dict:
    """No thinking setting, no temperature, no tool_choice, no fallbacks: a refusal stays the measured model's answer."""
    parameters = {"max_tokens": config.MAX_TOKENS, "effort": config.EFFORT[model]}
    started = time.time_ns()
    message = _claude().messages.create(
        model=model,
        max_tokens=config.MAX_TOKENS,
        messages=[{"role": "user", "content": text}],
        output_config={"effort": config.EFFORT[model], "format": {"type": "json_schema", "schema": schema}},
    )
    ended = time.time_ns()
    texts = [block.text for block in message.content if block.type == "text"]
    usage = message.usage
    return _answer(
        model,
        "anthropic",
        started,
        ended,
        (usage.input_tokens, usage.output_tokens),
        raw=texts[-1] if texts else "",
        stop=message.stop_reason,
        answered_by=message.model,
        digest=None,
        parameters=parameters,
        waited_s=0.0,
        response=message.to_dict(mode="json"),
    )
