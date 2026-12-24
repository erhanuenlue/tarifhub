"""The unmodified Analyst API with two notes on the side: how long each POST took at the server, and what
was sent to Ollama (path, model, options, never a text). Started by ``servers.py``."""

import hashlib
import json
import os
from time import perf_counter_ns

import analyst_api
import httpx
import local_provider
import section_reader

LOG = os.environ["SWITCH_API_LOG"]


def _note(row: dict) -> None:
    with open(LOG, "a", encoding="utf-8") as log:  # one serial line, outside what is measured
        print(json.dumps(row, ensure_ascii=False), file=log)


class _Noted(httpx.BaseTransport):
    """Ollama's transport; every request passes as it is."""

    def __init__(self, caller: str) -> None:
        self._caller, self._inner = caller, httpx.HTTPTransport()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Note what is sent, then send it."""
        sent = json.loads(request.content or b"{}")
        _note({
            "kind": "ollama",
            "caller": self._caller,
            "keys": list(sent),
            **{k: sent.get(k, "not sent") for k in ("model", "think", "stream")},
            "options": sent.get("options"),
            "tools": len(sent.get("tools") or []),
            "format": "format" in sent,
            "body_sha256": hashlib.sha256(request.content).hexdigest(),
        })
        return self._inner.handle_request(request)

    def close(self) -> None:
        """Close the inner transport."""
        self._inner.close()


_client, _reader = local_provider.client, section_reader.OllamaReader.__init__
local_provider.client = lambda url, **options: _client(url, upstream=_Noted("agent"), **options)


def _read(self, url, model, **options):
    _reader(self, url, model, **{"transport": _Noted("section reader"), **options})


section_reader.OllamaReader.__init__ = _read


async def app(scope, receive, send):
    """The API itself, its POSTs timed."""
    if scope.get("method") != "POST":
        return await analyst_api.app(scope, receive, send)
    start = perf_counter_ns()
    try:
        await analyst_api.app(scope, receive, send)
    finally:
        _note({"kind": "post", "path": scope["path"], "ns": perf_counter_ns() - start})
