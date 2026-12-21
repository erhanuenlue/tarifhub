"""Observe the unmodified ASGI application. Record only endpoint and server duration."""

import json
import os
from time import perf_counter_ns

import analyst_api


async def app(scope, receive, send):
    path = scope.get("path", "")
    if scope.get("method") != "POST" or not path.startswith("/api/v1/evidence-answers"):
        return await analyst_api.app(scope, receive, send)
    start = perf_counter_ns()
    try:
        await analyst_api.app(scope, receive, send)
    finally:
        duration = perf_counter_ns() - start
        with open(os.environ["SEARCH_TIMINGS"], "a", encoding="utf-8") as log:  # noqa: ASYNC230 - one serial write, outside the measurement
            print(json.dumps({"path": path, "ns": duration}), file=log)
