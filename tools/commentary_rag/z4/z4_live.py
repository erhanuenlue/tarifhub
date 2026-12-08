"""The live adapters of the Z4 runner: what stands behind its ``Extractor`` and ``Generator``.

``PassageExtractor`` is variant C's extractor. The Z3 extractor reads one sentence at a time
(ADR-034); the runner hands over one passage. The adapter cuts the passage with the Z3 splitter,
sends every sentence that writes a position code to its backend (``extractor_context``) and
returns the records in the Z3 contract's JSON, their offsets mapped into the passage text. A
record without evidence in the passage is left out. ``regex_backend`` is the free, deterministic
regex arm of Z3; any ``(edition, sentence) -> raw answer`` callable (the local MLX model) fits.

``ClaudeGenerator`` is the generator: Claude Opus 5.5 over the Anthropic Messages API, one request
per call, never retried. It maps the runner's provider-neutral request to the API (adaptive
thinking, the effort it was built with, the answer schema as structured output, the search as a
strict tool) and reads the response back. The model takes no temperature and no seed, so a
decoding that sets one is refused unsent. A call is counted by the provider's token count,
reserved at the ceiling the pilot uses (``evidence_agent._ceiling``) and priced from
``pricing.json``; usage those prices do not cover is returned unpriced, and the runner then keeps
the whole reservation. No fallback model is configured: the runner accepts one pinned model only.
"""

from __future__ import annotations

import hashlib
import json
import math
import sys
from collections.abc import Callable, Mapping
from dataclasses import replace
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import evidence_agent
import extractor_context
import generation
import z4_runner as zr


EXTRACTORS = ("regex", "prompted", "lora")  # the three arms Z3 measured


class ExtractorNotConfigured(ValueError):
    """An extractor arm named without what it needs: nothing is loaded and nothing runs."""


class ExtractorFailed(RuntimeError):
    """The backend read none of a passage's sentences: the passage goes on without records."""


def regex_backend(edition: str, sentence: str) -> str:
    """Z3's regex arm as an extractor backend: no model, no cost, the same answer every time."""

    return ce.target_json(ce.regex_extract(sentence, edition))


class PassageExtractor:
    """The runner's ``Extractor`` over a sentence-level Z3 backend.

    ``sentences``, ``errors`` and ``invented`` count, over the adapter's life, the sentences
    sent, the sentences whose answer failed and the records naming a position their sentence
    does not write.
    """

    def __init__(self, backend: extractor_context.Extractor, *, model: str) -> None:
        self._backend = backend
        self.model = model
        self.sentences = 0
        self.errors = 0
        self.invented = 0

    def extract(self, text: str, edition: str) -> str:
        """The Z3 records of one passage as ``{"aenderungen": [...]}``."""

        passage = {"passage_id": "passage", "edition": edition, "text": text}
        context = extractor_context.extract_context([passage], self._backend)
        self.sentences += context.sentences_sent
        self.errors += context.errors
        self.invented += context.invented
        if context.sentences_sent and context.errors == context.sentences_sent:
            raise ExtractorFailed(
                f"{context.errors} of {context.sentences_sent} sentences failed: "
                f"{context.error_details[0]}"
            )
        records = [
            {
                "position": r.position,
                "art": list(r.art),
                "gueltig_ab": r.gueltig_ab,
                "tp_alt": r.tp_alt,
                "tp_neu": r.tp_neu,
                "beleg": list(r.beleg),
                "begruendung": None if r.begruendung is None else list(r.begruendung),
            }
            for r in context.records
            if r.beleg is not None
        ]
        return json.dumps({"aenderungen": records}, ensure_ascii=False)


def extractor(
    kind: str,
    *,
    model: str = ce.MODEL,
    adapter: Path | None = None,
    max_tokens: int | None = None,
    load: Callable[[str, Path | None], Callable[[str, int], str]] | None = None,
) -> PassageExtractor:
    """Variant C's extractor by the name of its Z3 arm (``EXTRACTORS``).

    ``regex`` is the free, deterministic arm. ``prompted`` is the base ``model`` alone and
    ``lora`` the base model with the LoRA adapter in the folder ``adapter``: loaded once, here,
    and asked one sentence at a time with the Z3 prompt (``change_extractor.render``) and at
    most ``max_tokens`` new tokens. ``load`` is the mlx-lm boundary (``load_mlx``).

    The extractor's ``model`` goes into the run's record: the arm, the base model and, for
    ``lora``, a hash of the adapter's files.
    """

    problem = _not_configured(kind, adapter, max_tokens)
    if problem:
        raise ExtractorNotConfigured(problem)
    if kind == "regex":
        return PassageExtractor(regex_backend, model="z3-regex")
    name = f"z3-{kind}:{model}"
    if kind == "lora":
        name += f"+adapter:{_tree_sha256(adapter)}"
    generate = (load or load_mlx)(model, adapter)

    def backend(edition: str, sentence: str) -> str:
        rendering = ce.render(edition, sentence, max_tokens=max_tokens)
        return generate(rendering.prompt, rendering.decoding.max_tokens)

    return PassageExtractor(backend, model=name)


def _not_configured(kind: str, adapter: Path | None, max_tokens: int | None) -> str | None:
    """What is missing or too much for the arm ``kind``, or None."""

    if kind not in EXTRACTORS:
        return f"the extractor is one of {', '.join(EXTRACTORS)}"
    if kind == "lora":
        if adapter is None:
            return "the lora extractor needs its adapter folder"
        if not any(p.is_file() for p in Path(adapter).rglob("*")):
            return "the adapter folder is missing or holds no file"
    elif adapter is not None:
        return f"the {kind} extractor takes no adapter"
    if kind != "regex" and (max_tokens is None or max_tokens < 1):
        return f"the {kind} extractor needs its allowance of new tokens per sentence"
    return None


def _tree_sha256(folder: Path) -> str:
    """One hash over a folder's files: each relative name and its bytes, in name order."""

    digest = hashlib.sha256()
    for path in sorted(p for p in Path(folder).rglob("*") if p.is_file()):
        digest.update(path.relative_to(folder).as_posix().encode("utf-8") + b"\0")
        digest.update(hashlib.sha256(path.read_bytes()).digest())
    return digest.hexdigest()


def load_mlx(model: str, adapter: Path | None) -> Callable[[str, int], str]:
    """The local MLX model (with an adapter, if given) as ``(prompt, max_tokens) -> text``:
    greedy, as the Z3 measurement generated (``extractor_mlx.generate_items``)."""

    from mlx_lm.generate import stream_generate  # noqa: PLC0415 - Apple-silicon env only
    from mlx_lm.utils import load  # noqa: PLC0415

    loaded, tokenizer = load(model, adapter_path=str(adapter) if adapter else None)

    def generate(prompt: str, max_tokens: int) -> str:
        tokens = tokenizer.encode(prompt, add_special_tokens=False)
        return "".join(
            response.text
            for response in stream_generate(loaded, tokenizer, tokens, max_tokens=max_tokens)
        )

    return generate


class UnsupportedDecoding(ValueError):
    """A decoding the model cannot honour: nothing is sent, so no record claims it was used."""


class ClaudeGenerator:
    """The runner's ``Generator`` over the Anthropic Messages API."""

    family = "claude"

    def __init__(
        self,
        client,
        *,
        effort: str,
        model: str = generation.MODEL,
        pricing: generation.Pricing | None = None,
    ) -> None:
        self._client = client
        self._config = generation.Config(model=model, effort=effort)
        self._pricing = pricing or evidence_agent._prices(self._config)
        self._turns: dict[str, list] = {}  # Claude's own turn by the ID of its tool call
        self.model = model
        self.effort = effort

    def body(self, request: zr.GenRequest) -> dict:
        """The Messages API request for a runner request."""

        decoding = request.decoding
        if decoding.temperature is not None or decoding.seed is not None:
            raise UnsupportedDecoding(
                f"{self.model} takes no temperature and no seed: set both to None"
            )
        body = {
            "model": self.model,
            "max_tokens": decoding.max_output_tokens,
            "system": request.system,
            "messages": [self._message(m) for m in request.messages],
            "thinking": {"type": "adaptive"},
            "output_config": {
                "effort": self.effort,
                "format": {"type": "json_schema", "schema": request.answer_schema},
            },
        }
        if request.tools:
            body["tools"] = [
                {
                    "name": tool["name"],
                    "description": tool["description"],
                    "input_schema": tool["parameters"],
                    "strict": bool(tool["strict"]),
                }
                for tool in request.tools
            ]
            body["tool_choice"] = (
                {"type": "auto", "disable_parallel_tool_use": True}
                if request.tool_choice == "auto"
                else {"type": "none"}
            )
        return body

    def count_input(self, request: zr.GenRequest) -> int:
        """The request's input tokens as the provider counts them."""

        body = self.body(request)
        del body["max_tokens"]
        return self._client.messages.count_tokens(**body).input_tokens

    def ceiling_micro(self, input_tokens: int, decoding: zr.Decoding) -> int:
        """The most one call with this input can cost, in micro-dollars."""

        allowance = replace(self._config, max_tokens=decoding.max_output_tokens)
        return evidence_agent._ceiling(self._pricing, input_tokens, allowance)

    def cost_micro(self, usage: Mapping) -> int | None:
        """The cost of usage ``generate`` returned; None when the prices do not cover it."""

        if "us_inference" not in usage:
            return None
        dollars = self._pricing.cost(evidence_agent._priced(dict(usage)))
        return math.ceil(Fraction(str(dollars)) * 1_000_000)

    def generate(self, request: zr.GenRequest, *, timeout_s: float) -> zr.GenResponse:
        """Send the request once and return the answer or the one search Claude asks for."""

        raw = self._client.messages.with_raw_response.create(
            **self.body(request), timeout=timeout_s
        )
        data = json.loads(raw.http_response.text)
        content = [b for b in data.get("content") or [] if isinstance(b, dict)]
        stop = data.get("stop_reason")
        common = {
            "usage": self._usage(data),
            "model": data.get("model") or "",
            "stop_reason": stop,
        }
        if stop == "tool_use":
            uses = [b for b in content if b.get("type") == "tool_use"]
            if len(uses) != 1:  # one search per call is all the runner runs
                return zr.GenResponse(kind="tool_call", tool_call=None, **common)
            use = uses[0]
            self._turns[use["id"]] = content
            call = {"id": use["id"], "name": use["name"], "arguments": use["input"]}
            return zr.GenResponse(kind="tool_call", tool_call=call, **common)
        text = None
        if stop == "end_turn":  # declined or cut off: whatever text came is no answer
            text = next((b.get("text") for b in content if b.get("type") == "text"), None)
        return zr.GenResponse(kind="answer", text=text, **common)

    def _usage(self, data: Mapping) -> dict | None:
        priced = evidence_agent._usage(data, self._config)
        if priced is not None:
            return priced
        usage = data.get("usage")
        if not isinstance(usage, dict):
            return None
        return {k: usage.get(k) for k in ("input_tokens", "output_tokens")}

    def _message(self, message: Mapping) -> dict:
        role = message["role"]
        if role == "assistant":
            call = message["tool_call"]
            replayed = self._turns.get(call["id"])  # as Claude wrote it, thinking included
            block = {
                "type": "tool_use",
                "id": call["id"],
                "name": call["name"],
                "input": call["arguments"],
            }
            return {"role": "assistant", "content": replayed or [block]}
        if role == "tool":
            result = {
                "type": "tool_result",
                "tool_use_id": message["tool_call_id"],
                "content": message["content"],
                "is_error": bool(message["is_error"]),
            }
            return {"role": "user", "content": [result]}
        return {"role": "user", "content": message["content"]}
