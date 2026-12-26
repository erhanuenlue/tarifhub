"""A small OTLP/HTTP receiver: keeps the spans of the Change Analyst API on this machine.

    scripts/analyst python <this file> <port> <private folder>

It listens on 127.0.0.1 alone and writes each request's spans as one line to <private folder>/spans.jsonl. These raw spans hold the
question and the model's unchecked answer, so the folder must not be in the repository. reduce.py makes the committed form from them."""

from __future__ import annotations

import gzip
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest, ExportTraceServiceResponse

STATUS = {0: "nicht gesetzt", 1: "ok", 2: "Fehler"}


def value(held) -> object:
    """An attribute's value as JSON holds it."""
    kind = held.WhichOneof("value")
    if kind == "array_value":
        return [value(v) for v in held.array_value.values]
    return getattr(held, kind) if kind in ("string_value", "bool_value", "int_value", "double_value") else None


def read(body: bytes) -> list[dict]:
    """The spans of one export request."""
    sent = ExportTraceServiceRequest()
    sent.ParseFromString(body)
    return [
        {
            "trace": s.trace_id.hex(), "span": s.span_id.hex(), "parent": s.parent_span_id.hex() or None, "name": s.name,
            "start_ns": s.start_time_unix_nano, "end_ns": s.end_time_unix_nano, "status": STATUS[s.status.code],
            "attributes": {a.key: value(a.value) for a in s.attributes},
        }
        for resource in sent.resource_spans for scope in resource.scope_spans for s in scope.spans
    ]


class Receiver(BaseHTTPRequestHandler):
    """POST /v1/traces and nothing else."""

    target: Path

    def log_message(self, *args) -> None:
        """Print nothing: a request line is no result."""

    def do_POST(self) -> None:
        """Keep the spans, answer as OTLP asks."""
        body = self.rfile.read(int(self.headers.get("content-length") or 0))
        if self.path != "/v1/traces":
            self.send_error(404)
            return
        spans = read(gzip.decompress(body) if self.headers.get("content-encoding") == "gzip" else body)
        with self.target.open("a", encoding="utf-8") as kept:
            kept.writelines(json.dumps(s, ensure_ascii=False) + "\n" for s in spans)
        reply = ExportTraceServiceResponse().SerializeToString()
        self.send_response(200)
        self.send_header("content-type", "application/x-protobuf")
        self.send_header("content-length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)


if __name__ == "__main__":
    folder = Path(sys.argv[2]).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    Receiver.target = folder / "spans.jsonl"
    HTTPServer(("127.0.0.1", int(sys.argv[1])), Receiver).serve_forever()
