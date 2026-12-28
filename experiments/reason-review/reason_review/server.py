"""The page with live runs: a small server of the standard library, for this computer only.

    TARIFHUB_ANTHROPIC_KEY set:     python -m reason_review.server [port]
    without it the critic is off and the page says so.

It starts every run as a process of its own (reason_review.run) and reads what that process saved. It stops only
processes it started itself, lists no folder, and gives out neither a key nor any value of the environment.
"""

import json
import os
import re
import secrets
import signal
import subprocess
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

from langgraph.checkpoint.sqlite import SqliteSaver

from . import config, flow, run, view

PAGE = config.ROOT / "page"
TYPES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".woff2": "font/woff2"}
FILES = {"/" + str(f.relative_to(PAGE)): f for f in PAGE.rglob("*") if f.suffix in TYPES}  # nothing else is served
WORKERS: dict[str, subprocess.Popen] = {}
RUN = re.compile(r"^A\d\d-\d{8}-\d{6}-[0-9a-f]{4}$")


def has_key() -> bool:
    return bool(os.environ.get("TARIFHUB_ANTHROPIC_KEY"))


def _note(name: str, what: str, pid: int) -> None:
    with (config.RUNS / f"{name}.events.jsonl").open("a", encoding="utf-8") as file:
        file.write(json.dumps({"what": what, "pid": pid, "at": round(time.time(), 3)}) + "\n")


def events(name: str) -> list[dict]:
    book = config.RUNS / f"{name}.events.jsonl"
    return [json.loads(line) for line in book.read_text(encoding="utf-8").splitlines()] if book.is_file() else []


def alive(name: str) -> bool:
    return name in WORKERS and WORKERS[name].poll() is None


def spawn(name: str, *args: str) -> None:
    config.RUNS.mkdir(parents=True, exist_ok=True)
    (config.RUNS / f"{name}.waiting").unlink(missing_ok=True)
    with (config.RUNS / f"{name}.log").open("a") as log:
        command = [sys.executable, "-m", "reason_review.run", name, *args]
        WORKERS[name] = subprocess.Popen(command, cwd=config.ROOT, stdout=log, stderr=log)
    _note(name, "started", WORKERS[name].pid)


def start(change_id: str, pause: bool) -> str:
    if change_id not in view.SHOWN:
        raise ValueError("this change is not shown on the page")
    name = f"{change_id}-{time.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(2)}"
    switches = {"critic": "large" if has_key() else None, "reread": True}
    spawn(name, "--change", change_id, "--switches", json.dumps(switches), *(["--pause-after", "code"] if pause else []))
    return name


def state(name: str) -> dict:
    """The saved state of a run, and whether its process lives."""
    shown = None
    if (config.RUNS / run.DATABASE).is_file():
        with SqliteSaver.from_conn_string(str(config.RUNS / run.DATABASE)) as saver:
            snapshot = flow.build(None, saver).get_state(flow.config_of(name))
            shown = view.view(snapshot) if snapshot.values else None
    failed = name in WORKERS and WORKERS[name].poll() not in (None, 0, -signal.SIGKILL)
    waiting = alive(name) and (config.RUNS / f"{name}.waiting").exists()
    return {"run": name, "alive": alive(name), "failed": failed, "waiting": waiting, "events": events(name), "state": shown, "now": time.time()}


def act(name: str, what: str, body: dict) -> None:
    if what == "stop" and alive(name):
        WORKERS[name].send_signal(signal.SIGKILL)
        WORKERS[name].wait()
        _note(name, "killed", WORKERS[name].pid)
    elif what == "continue" and events(name) and not alive(name):
        spawn(name, "--change", name[:3])
    elif what == "decide" and body.get("urteil") in run.DECISIONS and (state(name)["state"] or {}).get("halt") and not alive(name):
        spawn(name, "--decide", body["urteil"])
    else:
        raise ValueError("not possible now")


class Handler(BaseHTTPRequestHandler):
    server_version, sys_version = "reason-review", ""

    def _local(self) -> bool:
        """Only a page of this very address may talk to the server: against other sites and against DNS rebinding."""
        port = self.server.server_address[1]
        own = {f"127.0.0.1:{port}", f"localhost:{port}"}
        origin = self.headers.get("Origin")
        return self.headers.get("Host") in own and (origin is None or urlsplit(origin).netloc in own)

    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", f"{kind}; charset=utf-8" if kind != "font/woff2" else kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, data, status: int = 200) -> None:
        self._send(status, json.dumps(data, ensure_ascii=False).encode(), "application/json")

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if not self._local():
            self._json({"error": "only from this computer"}, 403)
        elif path == "/api/status":
            self._json({"live": True, "critic": has_key()})
        elif path.startswith("/api/runs/") and RUN.match(name := path[10:]):
            self._json(state(name))
        elif file := FILES.get("/index.html" if path == "/" else path):
            self._send(200, file.read_bytes(), TYPES[file.suffix])
        else:
            self._json({"error": "not found"}, 404)

    def do_POST(self) -> None:
        parts = urlsplit(self.path).path.strip("/").split("/")
        try:
            size = int(self.headers.get("Content-Length") or 0)
            if not self._local() or self.headers.get("Content-Type") != "application/json" or size > 1000:
                return self._json({"error": "only from this computer"}, 403)
            body = json.loads(self.rfile.read(size) or b"{}")
            if parts == ["api", "runs"]:
                name = start(body.get("change"), bool(body.get("pause")))
            elif len(parts) == 4 and parts[:2] == ["api", "runs"] and RUN.match(name := parts[2]):
                act(name, parts[3], body)
            else:
                return self._json({"error": "not found"}, 404)
        except (ValueError, TypeError, AttributeError) as error:
            return self._json({"error": str(error)}, 400)
        return self._json(state(name))

    def log_message(self, *args) -> None:
        pass


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8059
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"http://127.0.0.1:{port}  (Gegenleser {'an' if has_key() else 'aus: TARIFHUB_ANTHROPIC_KEY ist nicht gesetzt'})", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
