"""Starts the Analyst API several times in a terminal of its own and records what a person there would see: when it answers, when
the search model is loaded, how long the slowest answer took meanwhile, the memory after it, and how it stops at Ctrl-C.

    python3 <this file> --port 8391 --starts 3 [--stop-after S] [--no-model-line] [--keep DIR] -- scripts/analyst start --port 8391

One JSON line per start. --stop-after S presses Ctrl-C S seconds after the first answer, to stop in the middle of the loading.
--no-model-line is for the code before the change, which prints nothing about the model: it waits 5 s instead. --keep DIR keeps what
each start printed. It is a real pseudo-terminal on purpose: without one, uv hands the one Ctrl-C to the API a second time, and
uvicorn takes the second for a forced stop. Stops only what it started. No model of Ollama is asked."""

from __future__ import annotations

import argparse
import json
import os
import pty
import re
import shutil
import signal
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

MARK = "search model"  # the API's one line about the loading, whichever way it ended
COLOUR = re.compile(r"\x1b\[[0-9;]*m")


def processes(top: int) -> dict[int, int]:
    """Resident memory in MB of every process below ``top``, itself included."""
    rows = [r.split() for r in subprocess.run(["ps", "-axo", "pid=,ppid=,rss="], capture_output=True, text=True, check=True).stdout.splitlines()]
    below, found = {top}, True
    while found:
        found = {int(p) for p, parent, _ in rows if int(parent) in below} - below
        below |= found
    return {int(p): int(rss) // 1024 for p, _, rss in rows if int(p) in below}


def footprint(pid: int) -> str | None:
    """What macOS counts for the process: GPU buffers are in the footprint and not in the resident memory."""
    if not shutil.which("footprint"):
        return None
    lines = subprocess.run(["footprint", str(pid)], capture_output=True, text=True, check=False).stdout.splitlines()
    return next((x.split("Footprint:")[1].split("(")[0].strip() for x in lines if "Footprint:" in x), None)


class Terminal:
    """The command in a pseudo-terminal of its own: what it prints, and a keyboard with one key."""

    def __init__(self, command: list[str]) -> None:
        self.pid, self._screen = pty.fork()
        if self.pid == 0:
            os.execvp(command[0], command)
        self._printed = bytearray()
        self.code: int | None = None
        threading.Thread(target=self._read, daemon=True).start()

    def _read(self) -> None:
        while True:
            try:
                got = os.read(self._screen, 65536)
            except OSError:  # the terminal closed with its last process
                return
            if not got:
                return
            self._printed += got

    @property
    def text(self) -> str:
        """Everything printed so far, without its colours."""
        return COLOUR.sub("", self._printed.decode("utf-8", errors="replace")).replace("\r\n", "\n")

    def ended(self) -> bool:
        """Whether the command is over; its exit code is kept."""
        if self.code is None:
            pid, status = os.waitpid(self.pid, os.WNOHANG)
            self.code = os.waitstatus_to_exitcode(status) if pid else None
        return self.code is not None

    def ctrl_c(self) -> None:
        """One Ctrl-C at the keyboard: the terminal sends the signal to every process in its foreground."""
        os.write(self._screen, b"\x03")

    def wait(self, limit: float) -> bool:
        """Until the command is over, at most ``limit`` seconds."""
        until = time.monotonic() + limit
        while not self.ended() and time.monotonic() < until:
            time.sleep(0.02)
        return self.ended()


def one(command: list[str], port: int, stop_after: float | None, model_line: bool, limit: float) -> tuple[dict, str]:
    """One start, from the command to the end of its last process; and what it printed."""
    began = time.monotonic()
    api = Terminal(command)
    health = loaded = None
    slowest = 0.0
    said: list[str] = []
    try:
        while time.monotonic() - began < limit and not api.ended():
            asked = time.monotonic()
            try:
                with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/v1/health", timeout=30) as answer:
                    ok = answer.status == 200
            except OSError:
                ok = False
            now = time.monotonic()
            if ok and health is None:
                health = now - began
            elif ok:
                slowest = max(slowest, now - asked)
            said = [line.strip() for line in api.text.splitlines() if MARK in line]
            if said and loaded is None:
                loaded = now - began
            since = now - began - health if health is not None else 0.0
            if stop_after is not None:
                if health is not None and since >= stop_after:
                    break
            elif loaded is not None or (not model_line and since >= 5):
                break
            time.sleep(0.05)
        memory = processes(api.pid)
        biggest = max(memory, key=memory.get, default=api.pid)
        seen = footprint(biggest)
        stopped = time.monotonic()
        api.ctrl_c()
        over = api.wait(60)
        took = time.monotonic() - stopped
    finally:
        if not api.ended():
            os.killpg(api.pid, signal.SIGKILL)
    time.sleep(0.2)  # the last words of the terminal
    text = api.text
    return {"health_s": health and round(health, 1), "model_line_s": loaded and round(loaded, 1), "model_line": said[-1] if said else None,
            "slowest_answer_s": round(slowest, 2), "resident_mb": memory.get(biggest), "footprint": seen,
            "stop_s": round(took, 1) if over else None, "exit_code": api.code, "traceback": "Traceback" in text or "Fatal Python error" in text}, text  # fmt: skip


def main() -> None:
    ask = argparse.ArgumentParser()
    ask.add_argument("--port", type=int, required=True)
    ask.add_argument("--starts", type=int, default=3)
    ask.add_argument("--stop-after", type=float)
    ask.add_argument("--no-model-line", action="store_true")
    ask.add_argument("--limit", type=float, default=300)
    ask.add_argument("--keep", type=Path)
    ask.add_argument("command", nargs="+")
    a = ask.parse_args()
    try:
        urllib.request.urlopen(f"http://127.0.0.1:{a.port}/api/v1/health", timeout=3)
        raise SystemExit(f"port {a.port} already answers; choose a free one")
    except OSError:
        pass
    for n in range(1, a.starts + 1):
        found, text = one(a.command, a.port, a.stop_after, not a.no_model_line, a.limit)
        named = {"start": n} if a.stop_after is None else {"start": n, "stop_after_s": a.stop_after}
        print(json.dumps({**named, **found}, ensure_ascii=False), flush=True)
        if a.keep:
            a.keep.mkdir(parents=True, exist_ok=True)
            (a.keep / f"{'stop' if a.stop_after is not None else 'start'}-{a.stop_after or 0:g}-{n}.txt").write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
