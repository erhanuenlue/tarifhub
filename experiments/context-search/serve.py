"""The page with a live search, on this computer only.

    scripts/analyst python experiments/context-search/serve.py          http://127.0.0.1:8060

It needs no key. It serves the listed files of page/ and two answers: whether the search is ready, and the two rankings of
a question. It lists no folder, and no answer holds a key or an environment value.
"""

from __future__ import annotations

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from common import HERE

ADDRESS, PORT = "127.0.0.1", 8060
LONGEST = 400  # characters of a question
FILES = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/index.html": ("index.html", "text/html; charset=utf-8"),
    "/look.css": ("look.css", "text/css; charset=utf-8"),
    "/page.js": ("page.js", "text/javascript; charset=utf-8"),
    "/stored.js": ("stored.js", "text/javascript; charset=utf-8"),
    "/inter-latin.woff2": ("inter-latin.woff2", "font/woff2"),
    "/jetbrainsmono-latin.woff2": ("jetbrainsmono-latin.woff2", "font/woff2"),
}
SAFE = {
    "Content-Security-Policy": "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; font-src 'self'; img-src data:; connect-src 'self'; "
    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'",
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "no-referrer",
    "Cache-Control": "no-store",
}


class Search:
    """Today's search and the one with the line, the same code as the measurement; one question at a time."""

    def __init__(self) -> None:
        self._bench, self._one = None, threading.Lock()

    @property
    def ready(self) -> bool:
        """Whether e5 is loaded and both texts are embedded."""
        return self._bench is not None

    def load(self) -> None:
        """Loads e5 and embeds both texts, about 20 seconds."""
        import arms  # noqa: PLC0415 - only the live search needs e5

        bench = arms.Bench()
        for arm in ("T", "K"):
            bench.retriever(arms.ARMS[arm][0])
        self._bench = bench

    def both(self, question: str) -> dict:
        """The passages in the order of both searches."""
        with self._one:
            return {"today": self._bench.rank("T", question), "line": self._bench.rank("K", question)}


def handler(search, port: int) -> type[BaseHTTPRequestHandler]:
    """The request handler for one search and one port."""

    class Handler(BaseHTTPRequestHandler):
        server_version, sys_version = "context-search", ""

        def answer(self, status: int, kind: str, body: bytes) -> None:
            self.send_response(status)
            for name, value in {"Content-Type": kind, "Content-Length": str(len(body)), **SAFE}.items():
                self.send_header(name, value)
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(body)

        def say(self, status: int, **body) -> None:
            self.answer(status, "application/json; charset=utf-8", json.dumps(body, ensure_ascii=False).encode())

        def ours(self) -> bool:
            """Only requests to this computer by its own name: a foreign page cannot reach in through another name."""
            if self.headers.get("Host") in (f"127.0.0.1:{port}", f"localhost:{port}"):
                return True
            self.say(403, error="Diese Adresse wird nicht bedient.")
            return False

        def do_GET(self) -> None:
            if not self.ours():
                return
            if self.path == "/api/state":
                self.say(200, ready=search.ready)
            elif self.path in FILES:
                name, kind = FILES[self.path]
                self.answer(200, kind, (HERE / "page" / name).read_bytes())
            else:
                self.say(404, error="Das gibt es hier nicht.")

        do_HEAD = do_GET  # noqa: N815 - the name http.server asks for

        def do_POST(self) -> None:
            if not self.ours():
                return
            if self.path != "/api/search":
                return self.say(404, error="Das gibt es hier nicht.")
            if self.headers.get("Content-Type") != "application/json":  # a foreign page cannot send this without asking first
                return self.say(415, error="Die Frage muss als JSON kommen.")
            size = self.headers.get("Content-Length", "")
            if not size.isdigit() or int(size) > 10_000:
                return self.say(413, error="Die Frage ist zu lang.")
            try:
                question = json.loads(self.rfile.read(int(size)))["question"].strip()
            except (ValueError, KeyError, TypeError, AttributeError):
                return self.say(400, error="Die Frage ist nicht lesbar.")
            if not 0 < len(question) <= LONGEST:
                return self.say(400, error=f"Eine Frage hat 1 bis {LONGEST} Zeichen.")
            if not search.ready:
                return self.say(503, error="Die Suche lädt noch.")
            self.say(200, **search.both(question))

        def log_message(self, *_words) -> None:
            """Questions and addresses are not logged."""

    return Handler


def main() -> None:
    for name in [n for n in os.environ if n.upper().endswith(("KEY", "TOKEN", "SECRET", "PASSWORD"))]:
        del os.environ[name]  # the page needs none, so this process holds none
    search = Search()
    server = ThreadingHTTPServer((ADDRESS, PORT), handler(search, PORT))
    threading.Thread(target=search.load, daemon=True).start()
    print(f"http://{ADDRESS}:{PORT}  (the search loads for about 20 seconds; stop with ctrl-c)", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
