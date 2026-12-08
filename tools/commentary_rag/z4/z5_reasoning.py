"""The reasoning judges of Z5 through LiteLLM: one model reads a whole answer and writes one
rubric verdict with its rationale (``z5_judge`` holds the prompt, the schema and the booked run).

``ReasoningJudge`` is the adapter behind ``z5_judge.Judge`` for ``litellm.completion``. The same
class serves both judges, ``openai/gpt-6.2-sol`` and ``gemini/gemini-4-neon``: LiteLLM maps the
rubric's JSON schema (``response_format``), the reasoning effort and the output allowance to each
provider. The effort is pinned and sent with every call, never left to a provider default. One
call per answer, no retry.

* Reservation: every UTF-8 byte of the prompt counts as one input token (a token is a byte or
  more), plus the whole output allowance; with both providers the allowance holds the reasoning
  tokens and the reply together.
* Cost: the dearer of LiteLLM's own cost for the response and the recorded price of its usage;
  both are kept in the call's usage record.
* A reply that was cut (``length``), withheld, empty or came from another model than the pinned
  one is no judgement: its text is not handed on. A provider's dated snapshot of the pinned model
  is the pinned model.
* Each call is one ``EVALUATOR`` span with the model, the token counts and the stop reason; no
  prompt, no answer text and no cost (ADR-030).
"""

from __future__ import annotations

import math
import sys
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_trace
import z5_typed as zt


class ReasoningJudge:
    """One reasoning model as a Z5 judge; prices are USD per million tokens, as decimals."""

    def __init__(  # noqa: PLR0913
        self,
        call: Callable[..., Any],
        *,
        model: str,
        family: str,
        input_usd,
        output_usd,
        effort: str,
        max_output_tokens: int,
    ) -> None:
        self._call = call
        self.model, self.family, self.effort = model, family, effort
        self.max_output_tokens = max_output_tokens
        self._input, self._output = zt.price(input_usd), zt.price(output_usd)

    def count_input(self, system: str, content: str) -> int:
        """An upper bound of the prompt's tokens: its UTF-8 bytes."""
        return len(system.encode("utf-8")) + len(content.encode("utf-8"))

    def ceiling_micro(self, input_tokens: int) -> int:
        """The input at its price plus the whole output allowance at its price."""
        return math.ceil(
            input_tokens * self._input + self.max_output_tokens * self._output
        )

    def cost_micro(self, usage: Mapping) -> int | None:
        """The dearer of the price table and LiteLLM's cost; None when neither is known."""
        known = [
            usage.get(key)
            for key in ("price_table_micro_usd", "litellm_cost_micro_usd")
            if usage.get(key) is not None
        ]
        return max(known) if known else None

    def judge(
        self, system: str, content: str, schema: Mapping, *, timeout_s: float
    ) -> tuple[str | None, Mapping | None]:
        """One call for one answer: the reply's text (None when unusable) and its usage."""
        with analyst_trace.span(
            "judge.reasoning", "EVALUATOR", **{"tarifhub.judge": self.model}
        ) as current:
            response = self._call(
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": content},
                ],
                response_format={
                    "type": "json_schema",
                    "json_schema": {
                        "name": "judgement",
                        "strict": True,
                        "schema": dict(schema),
                    },
                },
                reasoning_effort=self.effort,
                max_completion_tokens=self.max_output_tokens,
                timeout=timeout_s,
                num_retries=0,
            )
            choice = response.choices[0]
            returned = str(getattr(response, "model", "") or "")
            usage = self._usage(response, returned, choice.finish_reason)
            analyst_trace.annotate(
                current,
                **{
                    "tarifhub.model": returned,
                    "tarifhub.tokens.input": usage.get("input_tokens"),
                    "tarifhub.tokens.output": usage.get("output_tokens"),
                    "tarifhub.stop_reason": choice.finish_reason,
                },
            )
        usable = choice.finish_reason == "stop" and zt.pinned(returned, self.model)
        return (choice.message.content if usable else None), usage

    def _usage(self, response: Any, returned: str, finish: str | None) -> dict:
        reported = getattr(response, "usage", None)
        tokens = (
            getattr(reported, "prompt_tokens", None),
            getattr(reported, "completion_tokens", None),
        )
        counted = all(
            isinstance(n, int) and not isinstance(n, bool) and n >= 0 for n in tokens
        )
        hidden = getattr(response, "_hidden_params", None) or {}
        return {
            "input_tokens": tokens[0] if counted else None,
            "output_tokens": tokens[1] if counted else None,
            "price_table_micro_usd": (
                math.ceil(tokens[0] * self._input + tokens[1] * self._output)
                if counted
                else None
            ),
            "litellm_cost_micro_usd": zt.micro_usd(hidden.get("response_cost")),
            "returned_model": returned,
            "finish_reason": finish,
        }
