"""Record source-check usage for one comparison. Without --live, test offline.

Run from the repository root with scripts/analyst python. A live run requires a
private directory containing a fresh store.db copy and an explicit budget decision.
The API's own records stay there. Only the checked figures in calls.json are public.
"""

import argparse
import json
import logging
import math
import os
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path

import httpx
import uvicorn

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
import claim_verifier as cv

COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
QUESTION = {
    "comparison": COMPARISON,
    "positions": ["4700.00", "1368.00"],
    "from": "2026-01-01",
    "to": "2026-07-01",
}
CONFIG = {
    cv._bare(j["model"]): j
    for j in cv.load()["judges"]
    if j["name"] in ("luna", "astra")
}


def integers(values):
    """Only whole-number usage counters, including nested breakdowns."""
    return {
        k: integers(v) if isinstance(v, dict) else v
        for k, v in values.items()
        if isinstance(v, dict) or type(v) is int
    }


def cost(model, usage):
    cfg = CONFIG[model]
    if cfg["route"] == "decisions":
        judge = cv.zt.DecisionsJudge(None, model=cfg["model"], input_usd=cfg["input"])
        micro = judge.cost_micro(usage)
    else:
        micro = math.ceil(
            usage["prompt_tokens"] * cv.zt.price(cfg["input"])
            + usage["completion_tokens"] * cv.zt.price(cfg["output"])
        )
    return micro / 1_000_000 if micro is not None else None


def capture(post, calls):
    lock = threading.Lock()

    def wrapped(client, url, key, body, timeout):
        row = {
            "model": body["model"],
            "response_id": None,
            "started_utc": datetime.now(UTC).isoformat(),
        }
        start = time.monotonic()
        try:
            reply = post(client, url, key, body, timeout)
        except Exception as exc:
            row["error"] = type(exc).__name__
            raise
        else:
            row["response_id"] = reply.get("id")
            row["usage"] = integers(reply.get("usage") or {})
            return reply
        finally:
            row["seconds"] = round(time.monotonic() - start, 6)
            with lock:
                calls.append(row)

    return wrapped


def offline():
    def fake(request):
        if request.url.path == "/error":
            raise httpx.ReadTimeout("stand-in")
        if request.url.path == "/decisions":
            return httpx.Response(
                200, json={"usage": {"input_tokens": 21, "flag": True}}
            )
        return httpx.Response(
            200,
            json={
                "id": "example",
                "usage": {
                    "prompt_tokens": 2,
                    "completion_tokens": 3,
                    "detail": {"cached": 1},
                },
            },
        )

    calls = []
    post = capture(cv._post, calls)
    with httpx.Client(transport=httpx.MockTransport(fake)) as client:

        def ask(model):
            path = "decisions" if model == "gpt-6-luna" else "chat"
            post(client, "https://example.invalid/" + path, "", {"model": model}, 1)

        with ThreadPoolExecutor(3) as pool:
            list(pool.map(ask, ["gpt-6-luna", "gpt-6.3-astra", "gpt-6-luna"]))
        try:
            post(
                client, "https://example.invalid/error", "", {"model": "gpt-6-luna"}, 1
            )
        except httpx.ReadTimeout:
            pass
    assert len(calls) == 4 and calls[-1]["error"] == "ReadTimeout"
    assert sorted(cost(r["model"], r["usage"]) for r in calls[:-1]) == [
        0.000003,
        0.000003,
        0.000136,
    ]
    assert all(
        r["usage"] == {"input_tokens": 21}
        for r in calls
        if not r["response_id"] and "usage" in r
    )
    assert next(r for r in calls if r["response_id"])["usage"]["detail"] == {
        "cached": 1
    }
    print(
        "Offline: both judges, concurrent calls, missing ID, nested counters and timeout checked"
    )


def report(folder, calls, commit):
    paths = list((folder / "runs").glob("*.json"))
    if len(paths) != 1:
        raise ValueError("expected one local run")
    run = json.loads(paths[0].read_text())
    source = run["verification"]["source_check"]
    totals = {}
    for judge in source["judges"]:
        model = cv._bare(judge["model"])
        rows = [r for r in calls if r["model"] == model]
        for r in rows:
            r["cost_usd"] = cost(model, r["usage"])
        amount = round(sum(r["cost_usd"] for r in rows), 6)
        if (
            not rows
            or len(rows) != judge["calls"]
            or amount != judge["cost_usd"]
            or judge.get("failed")
        ):
            raise ValueError("check totals differ or calls failed")
        totals[model] = {
            "calls": len(rows),
            "cost_usd": amount,
            "usage": {
                k: sum(r["usage"].get(k, 0) for r in rows)
                for k in sorted(
                    {k for r in rows for k, v in r["usage"].items() if type(v) is int}
                )
            },
        }
    if set(totals) != set(CONFIG) or len(calls) != sum(
        t["calls"] for t in totals.values()
    ):
        raise ValueError("unexpected models or calls")
    parts = {
        "answer": run["cost_usd"],
        "source_check": source["cost_usd"],
        "second_check": run["second_check"]["cost_usd"],
        "position_check": (run.get("position_check") or {}).get("cost_usd") or 0,
    }
    data = {
        "run_id": run["run_id"],
        "commit": commit,
        "created_at": run["created_at"],
        "calls": calls,
        "by_model": totals,
        "cost_usd": parts,
        "total_usd": round(sum(parts.values()), 6),
    }
    (folder / "calls.json").write_text(json.dumps(data, indent=2) + "\n")
    print(run["run_id"], len(calls), "source calls checked, USD", data["total_usd"])


def live(folder, manifest):
    folder = folder.resolve()
    db = folder / "store.db"
    with sqlite3.connect(db.as_uri() + "?mode=ro", uri=True) as conn:
        pair = conn.execute(
            "SELECT from_edition, to_edition FROM comparison WHERE comparison_key=?",
            (COMPARISON,),
        ).fetchone()
    if (
        pair != (QUESTION["from"], QUESTION["to"])
        or manifest.read_bytes() != (ROOT / "data/manifests/bag-al.json").read_bytes()
    ):
        raise ValueError("comparison or manifest mismatch")
    if not all(os.environ.get(k) for k in ("OPENAI_API_KEY", "TARIFHUB_ANTHROPIC_KEY")):
        raise ValueError("missing credentials")
    clean = {"PATH": os.environ["PATH"]}
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], env=clean, text=True
    ).strip()
    if "26.02.0" not in subprocess.check_output(
        ["pdftotext", "-v"], env=clean, stderr=subprocess.STDOUT, text=True
    ):
        raise ValueError("unexpected poppler")
    for name in list(os.environ):
        if name.startswith("TARIFHUB_ANALYST_"):
            del os.environ[name]
    (folder / "al.db").touch(exist_ok=False)
    for name in ("runs", "books", "cache"):
        (folder / name).mkdir()
    os.environ.update(
        ANTHROPIC_API_KEY=os.environ.pop("TARIFHUB_ANTHROPIC_KEY"),
        HF_HUB_OFFLINE="1",
        TARIFHUB_ANALYST_PROVIDER="claude",
        TARIFHUB_ANALYST_LIMIT_USD="25",
        OTEL_EXPORTER_OTLP_ENDPOINT="",
        TARIFHUB_ANALYST_MANIFEST=str(manifest.resolve()),
        TARIFHUB_DB_URL=f"sqlite:///{folder}/al.db",
        TARIFHUB_ANALYST_STORE_URL=f"sqlite:///{db}",
        **{
            "TARIFHUB_ANALYST_" + n.upper(): str(folder / n)
            for n in ("runs", "books", "cache")
        },
    )
    calls = []
    cv._post = capture(cv._post, calls)
    import analyst_api

    logging.disable(logging.CRITICAL)
    server = uvicorn.Server(
        uvicorn.Config(analyst_api.app, log_config=None, access_log=False)
    )
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        task = threading.Thread(
            target=server.run, kwargs={"sockets": [sock]}, daemon=True
        )
        task.start()
        try:
            while not server.started:
                if not task.is_alive():
                    raise RuntimeError("startup failed")
                time.sleep(0.1)
            with httpx.Client(
                base_url=f"http://127.0.0.1:{sock.getsockname()[1]}",
                trust_env=False,
                timeout=1800,
            ) as client:
                health = client.get("/api/v1/health").raise_for_status().json()
                if health["route"] != "claude" or not health["configured"]:
                    raise RuntimeError("route unavailable")
                (folder / "asked").touch(exist_ok=False)
                answer = client.post("/api/v1/agent-runs", json=QUESTION)
                print("HTTP", answer.status_code)
        finally:
            server.should_exit = True
            task.join(30)
            calls.sort(key=lambda r: r["started_utc"])
            (folder / "captured.json").write_text(json.dumps(calls, indent=2) + "\n")
    report(folder, calls, commit)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live", type=Path, help="private folder with the comparison database"
    )
    parser.add_argument(
        "--manifest", type=Path, default=ROOT / "data/manifests/bag-al.json"
    )
    args = parser.parse_args()
    if args.live:
        try:
            live(args.live, args.manifest)
        except Exception as error:  # noqa: BLE001 - disclose only the error class from the live API
            sys.exit("Stopped: " + type(error).__name__)
    else:
        offline()
