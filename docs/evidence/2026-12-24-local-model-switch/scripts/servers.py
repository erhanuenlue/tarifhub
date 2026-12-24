"""Starts what a stage needs and stops only that: the API of one arm, the console and one Chromium that
stays open on the product page. Every process is a child of the harness.

The API gets an environment written here: no model setting for NEW, the one setting of OLD, and for a seeded
run of R2 temperature and seed. V1b is ``baseline`` in every stage: it is asked nothing before Erhan has
judged. Of the caller's environment only a few names pass; the OpenAI key goes to the API alone.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from design import ARMS, HERE, ROOT, SCRATCH

API, CONSOLE = 8096, 3096
PASSED = ("HOME", "PATH", "TMPDIR", "LANG", "PLAYWRIGHT_BROWSERS_PATH")
BUILD = ROOT / "apps/tarifguard/.next/standalone"


def _base() -> dict[str, str]:
    return {k: os.environ[k] for k in PASSED if k in os.environ}


def arm_folder(arm: str) -> Path:
    """The arm's own stores, books, cache and run records, made from the checked copies once."""
    folder = SCRATCH / "arms" / arm
    for name in ("runs", "books", "cache"):
        (folder / name).mkdir(parents=True, exist_ok=True)
    for name in ("store.db", "al.db"):
        if not (folder / name).exists():
            shutil.copyfile(ROOT / ".scratch/inst" / name, folder / name)
    return folder


def api_env(arm: str, folder: Path, *, seed: int | None = None, model: str | None = None) -> dict[str, str]:
    """The API's whole environment. ``model`` names another tag for a rehearsal, never for a counted run."""
    env = _base() | {
        "HF_HUB_OFFLINE": "1",
        "PYTHONPATH": f"{HERE}:{ROOT / 'tools/commentary_rag'}",
        "PYTHONDONTWRITEBYTECODE": "1",
        "TARIFHUB_ANALYST_PROVIDER": "local",
        "TARIFHUB_ANALYST_SECOND_CHECK": "baseline",
        "TARIFHUB_ANALYST_STORE_URL": f"sqlite:///{folder / 'store.db'}",
        "TARIFHUB_DB_URL": f"sqlite:///{folder / 'al.db'}",
        "TARIFHUB_ANALYST_RUNS": str(folder / "runs"),
        "TARIFHUB_ANALYST_BOOKS": str(folder / "books"),
        "TARIFHUB_ANALYST_CACHE": str(folder / "cache"),
        "SWITCH_API_LOG": str(folder / "api.jsonl"),
        **ARMS[arm]["env"],
    }
    if seed is not None:
        env |= {
            "TARIFHUB_ANALYST_TEMPERATURE": str(ARMS[arm]["temperature"]),
            "TARIFHUB_ANALYST_SEED": str(seed),
        }
    if model is not None:
        env["TARIFHUB_ANALYST_AGENT_MODEL"] = model
    if os.environ.get("OPENAI_API_KEY"):
        env["OPENAI_API_KEY"] = os.environ["OPENAI_API_KEY"]
    return env


def settings(env: dict[str, str]) -> dict[str, str]:
    """What of the API's environment sets a model, a check or a sampling: recorded with every stage."""
    named = ("AGENT_MODEL", "LOCAL_MODEL", "THINK", "MAX_OUTPUT", "TEMPERATURE", "SEED", "NUM_CTX",
             "SCHEMA_HINT", "PROVIDER", "SECOND_CHECK", "VERIFIER", "OLLAMA")  # fmt: skip
    return {k: env[f"TARIFHUB_ANALYST_{k}"] for k in named if f"TARIFHUB_ANALYST_{k}" in env}


def _ready(url: str, process: subprocess.Popen, seconds: float = 120) -> None:
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        if process.poll() is not None:
            raise SystemExit(f"a server ended before it answered (exit {process.returncode})")
        try:
            with urllib.request.urlopen(url, timeout=5):
                return
        except OSError:
            time.sleep(0.5)
    raise SystemExit(f"no answer from {url}")


@contextmanager
def _running(command: list[str], env: dict, cwd: Path, log: Path, url: str | None) -> Iterator[subprocess.Popen]:
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("ab") as out:
        process = subprocess.Popen(command, env=env, cwd=cwd, stdout=out, stderr=out, stdin=subprocess.DEVNULL)
        try:
            if url:
                _ready(url, process)
            yield process
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


@contextmanager
def api(env: dict[str, str], folder: Path) -> Iterator[str]:
    """The Analyst API on its port, as the branch has it."""
    uvicorn = Path(sys.executable).with_name("uvicorn")
    command = [str(uvicorn), "recorded_api:app", "--host", "127.0.0.1", "--port", str(API), "--no-access-log"]
    with _running(command, env, ROOT, folder / "api.log", f"http://127.0.0.1:{API}/api/v1/health"):
        yield f"http://127.0.0.1:{API}"


@contextmanager
def page() -> Iterator[str]:
    """The console's production build, and one Chromium that stays open on the product page."""
    for source, target in (("static", ".next/static"), ("public", "public")):
        there = BUILD / target
        if not there.is_dir():
            origin = ROOT / "apps/tarifguard" / (".next/static" if source == "static" else "public")
            shutil.copytree(origin, there)
    env = _base() | {
        "HOSTNAME": "127.0.0.1", "PORT": str(CONSOLE), "NEXT_TELEMETRY_DISABLED": "1",
        "ANALYST_BASE_URL": f"http://127.0.0.1:{API}",
    }  # fmt: skip
    base, logs = f"http://127.0.0.1:{CONSOLE}", SCRATCH / "logs"
    with (
        _running(["node", "server.js"], env, BUILD, logs / "console.log", f"{base}/change-analyst"),
        _running(["node", str(HERE / "open-page.cjs"), base], _base(), ROOT, logs / "chromium.log", None),
    ):
        yield base


def ollama_ps() -> list[dict]:
    """The rows of ``ollama ps``: model, size and where it runs."""
    said = subprocess.run(["ollama", "ps"], check=True, capture_output=True, text=True).stdout
    return ps_rows(said)


def ps_rows(said: str) -> list[dict]:
    """The table ``ollama ps`` prints, cut at the columns of its head."""
    head, *lines = said.splitlines()
    names = [m.group() for m in re.finditer(r"\S+", head)]
    begin = [m.start() for m in re.finditer(r"\S+", head)]
    ends = [*begin[1:], None]
    rows = [
        {name.lower(): line[a:b].strip() for name, a, b in zip(names, begin, ends, strict=True)}
        for line in lines
        if line.strip()
    ]
    return [{k: row[k] for k in ("name", "size", "processor", "context")} for row in rows]


def post(url: str, body: dict | None, timeout: float = 1800) -> tuple[int, dict | None]:
    """One POST: the status and the JSON body, or 0 and the kind of failure."""
    data = json.dumps(body).encode() if body is not None else b""
    request = urllib.request.Request(url, data=data, headers={"content-type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as answer:
            return answer.status, json.loads(answer.read())
    except urllib.error.HTTPError as refused:
        try:
            return refused.code, json.loads(refused.read())
        except ValueError:
            return refused.code, None
    except (OSError, ValueError) as failed:
        return 0, {"error": type(failed).__name__}


def get(url: str) -> object:
    """One GET, its JSON body."""
    with urllib.request.urlopen(url, timeout=60) as answer:
        return json.loads(answer.read())
