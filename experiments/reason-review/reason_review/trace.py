"""One OpenTelemetry span per step and per model call: into a file, and to a local Phoenix if an endpoint is named.

The names follow the GenAI semantic convention, which is still in development and may change. Where it has no name, ours
begins with ``reason_review.``. A span holds names, numbers and times only: no text of a request or answer, no key, no header.
"""

import os
from collections.abc import Sequence
from contextlib import contextmanager
from contextvars import ContextVar
from functools import cache
from urllib.parse import urlsplit

from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import ReadableSpan, TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor, SpanExporter, SpanExportResult

from . import config

INHERITED = ("gen_ai.conversation.id", "gen_ai.agent.name")  # on every span inside, so a killed run loses no name
_around: ContextVar[dict] = ContextVar("around", default={})  # noqa: B039
KINDS = {"invoke_workflow": "CHAIN", "invoke_agent": "AGENT", "execute_tool": "TOOL", "chat": "LLM", None: "CHAIN"}


class ToFile(SpanExporter):
    def export(self, spans: Sequence[ReadableSpan]) -> SpanExportResult:
        config.RUNS.mkdir(parents=True, exist_ok=True)
        with (config.RUNS / "spans.jsonl").open("a", encoding="utf-8") as file:
            file.writelines(span.to_json(indent=None) + "\n" for span in spans)
        return SpanExportResult.SUCCESS


@cache
def _tracer():
    provider = TracerProvider(resource=Resource({"service.name": "reason-review", "openinference.project.name": "reason-review"}))
    provider.add_span_processor(SimpleSpanProcessor(ToFile()))
    if endpoint := os.environ.get("REASON_REVIEW_OTLP"):  # for example http://127.0.0.1:6006/v1/traces
        if urlsplit(endpoint).hostname not in ("127.0.0.1", "localhost"):
            raise SystemExit("STOP: REASON_REVIEW_OTLP must name this computer")
        from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

        provider.add_span_processor(SimpleSpanProcessor(OTLPSpanExporter(endpoint=endpoint, timeout=2)))
    return provider.get_tracer("reason_review")


@contextmanager
def span(name: str, operation: str | None = None, **attributes):
    """A step as the current span; model calls made inside become its children."""
    given = {key.replace("__", "."): value for key, value in attributes.items() if value is not None}
    kind = {"openinference.span.kind": KINDS[operation]} | ({"gen_ai.operation.name": operation} if operation else {})
    token = _around.set(_around.get() | {key: given[key] for key in INHERITED if key in given})
    try:
        with _tracer().start_as_current_span(name, attributes=_around.get() | kind | given):
            yield
    finally:
        _around.reset(token)


def chat(answer: dict) -> None:
    """The span of one model call, with the very times and token counts its stored answer holds."""
    done = _tracer().start_span(
        f"chat {answer['model']}",
        start_time=answer["started_ns"],
        attributes=_around.get()
        | {
            "openinference.span.kind": "LLM",
            "gen_ai.operation.name": "chat",
            "gen_ai.provider.name": answer["provider"],
            "gen_ai.request.model": answer["model"],
            "gen_ai.response.model": answer["answered_by"],
            "gen_ai.response.finish_reasons": [answer["stop"]],
            "gen_ai.usage.input_tokens": answer["input_tokens"],
            "gen_ai.usage.output_tokens": answer["output_tokens"],
            "reason_review.cost_usd": answer["cost_usd"],
            "reason_review.waited_s": answer["waited_s"],
        },
    )
    done.end(end_time=answer["ended_ns"])

