"""Traces of the Change Analyst API (ADR-030): one span tree per run, named by its run ID.

A brief and an agent answer each get a root span carrying ``tarifhub.run_id``, the same ID the
console shows and the run record and the notebook use; under it the phases of the run (the brief's
build, anchors and frozen records; the agent's initial ranking, every token count, generation call
and search). Spans follow the OpenInference kinds Phoenix displays (CHAIN, AGENT, RETRIEVER, LLM,
TOOL). The answering model's token counts are recorded as ``tarifhub.tokens.*``. The books stay the
spending record of its calls, joined to a trace by the run ID.

Spans also hold text and costs, set by their callers in ``analyst_api.py``. On the comparison path:
the question, the words of every search, the model's raw answer before the release gate, and the cost
of the source check and of the second check. On the product page: what the agent's search and the
model's ordering cost, but no word of the question or of the model. An ad-hoc brief: its selection
and the message of a refusal.

Tracing is off unless ``OTEL_EXPORTER_OTLP_ENDPOINT`` is set and the ingestion ``trace`` extra is
installed; then spans go over OTLP/HTTP to that endpoint (a local Phoenix in this project). Off, every
helper here is a no-op and nothing is imported.
"""

from __future__ import annotations

import contextlib
import json
import os
import time
from collections.abc import Callable, Iterator
from typing import Any

import httpx

PROJECT = "tarifhub-change-analyst"
_TRACER: Any = None
_READY = False


def tracer():
    """The tracer, built once from the environment; None when tracing is off."""
    global _TRACER, _READY
    if _READY:
        return _TRACER
    _READY = True
    endpoint = os.environ.get("OTEL_EXPORTER_OTLP_ENDPOINT")
    if not endpoint:
        return None
    try:
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import (  # noqa: PLC0415
            OTLPSpanExporter,
        )
        from opentelemetry.sdk.resources import Resource  # noqa: PLC0415
        from opentelemetry.sdk.trace import TracerProvider  # noqa: PLC0415
        from opentelemetry.sdk.trace.export import BatchSpanProcessor  # noqa: PLC0415
    except ImportError:
        return None
    provider = TracerProvider(
        resource=Resource.create(
            {
                "service.name": "tarifhub-change-analyst",
                "openinference.project.name": PROJECT,
            }
        )
    )
    provider.add_span_processor(
        BatchSpanProcessor(
            OTLPSpanExporter(endpoint=endpoint.rstrip("/") + "/v1/traces")
        )
    )
    _TRACER = provider.get_tracer("tarifhub.analyst")
    return _TRACER


def _value(value: Any) -> Any:
    if isinstance(value, str | bool | int | float):
        return value
    return json.dumps(value, ensure_ascii=False, default=str)


@contextlib.contextmanager
def span(name: str, kind: str, **attributes: Any) -> Iterator[Any]:
    """One span of ``kind`` with ``attributes`` (None values left out); a no-op when off.

    An error that leaves the span marks it failed and leaves its kind as ``tarifhub.error``.
    Its message and traceback are not recorded, as OpenTelemetry would by default: they can
    quote a question or a passage. The text a span does hold is what its caller names.
    """
    active = tracer()
    if active is None:
        yield None
        return
    with active.start_as_current_span(
        name, record_exception=False, set_status_on_exception=False
    ) as current:
        current.set_attribute("openinference.span.kind", kind)
        for key, value in attributes.items():
            if value is not None:
                current.set_attribute(key, _value(value))
        try:
            yield current
        except Exception as error:
            from opentelemetry.trace import StatusCode  # noqa: PLC0415 - tracing is on here

            current.set_attribute("tarifhub.error", type(error).__name__)
            current.set_status(StatusCode.ERROR)
            raise


def annotate(current: Any, **attributes: Any) -> None:
    """Add attributes to a span the caller holds (nothing when tracing is off)."""
    if current is None:
        return
    for key, value in attributes.items():
        if value is not None:
            current.set_attribute(key, _value(value))


class TracingTransport(httpx.BaseTransport):
    """An HTTP transport that puts an LLM span around every provider call of the agent: the token
    count and each generation call, with the model, token counts and stop reason the response
    reports (no prompt or answer text: the run record holds those)."""

    def __init__(self, inner: httpx.BaseTransport) -> None:
        self._inner = inner

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Forward the request inside its span; read the response's usage into it."""
        counting = request.url.path.endswith("/count_tokens")
        try:
            sent = json.loads(request.content or b"{}")
        except ValueError:
            sent = {}
        name = "llm.count_tokens" if counting else "llm.generate"
        with span(
            name,
            "LLM",
            **{
                "tarifhub.model": sent.get("model"),
                "tarifhub.tool_choice": (sent.get("tool_choice") or {}).get("type"),
                "tarifhub.messages": len(sent.get("messages") or []),
            },
        ) as current:
            started = time.perf_counter()
            response = self._inner.handle_request(request)
            response.read()
            annotate(
                current,
                **{
                    "http.status_code": response.status_code,
                    "tarifhub.elapsed_ms": round(
                        (time.perf_counter() - started) * 1000
                    ),
                },
            )
            with contextlib.suppress(ValueError):
                data = response.json()
                usage = data.get("usage") or {}
                annotate(
                    current,
                    **{
                        "tarifhub.tokens.input": data.get("input_tokens")
                        or usage.get("input_tokens"),
                        "tarifhub.tokens.output": usage.get("output_tokens"),
                        "tarifhub.stop_reason": data.get("stop_reason"),
                    },
                )
            return response


@contextlib.contextmanager
def searches(module: Any, initiator: str = "model", attempt: int | None = None) -> Iterator[None]:
    """Put a span around each call of ``module.search_commentary`` while the block runs, named by
    who searched: the model's own tool call is a TOOL span "tool.search_commentary", the service's
    follow-up a RETRIEVER span "service.search_commentary"; both carry
    ``tarifhub.search.initiator`` (review S6: one span name for both hid who searched), the model's
    also ``tarifhub.search.attempt``, the attempt of the run that asked (from 1)."""
    if tracer() is None:
        yield
        return
    original: Callable = module.search_commentary
    name, kind = (
        ("service.search_commentary", "RETRIEVER")
        if initiator == "service"
        else ("tool.search_commentary", "TOOL")
    )

    def traced(arguments, state, **options):
        with span(
            name,
            kind,
            **{
                "input.value": arguments,
                "tarifhub.search.initiator": initiator,
                "tarifhub.search.attempt": attempt,
            },
        ) as current:
            result = original(arguments, state, **options)
            annotate(
                current,
                **{
                    "tarifhub.search.error": result.is_error,
                    "tarifhub.search.outcome": result.outcome,
                    "tarifhub.search.rounds_used": result.state.rounds_used,
                    "tarifhub.search.rounds_left": result.record.get("rounds_left"),
                    "tarifhub.search.returned": list(result.passages),
                    "tarifhub.search.supplied": len(result.state.supplied),
                    "output.value": list(result.passages),
                },
            )
            return result

    module.search_commentary = traced
    try:
        yield
    finally:
        module.search_commentary = original
