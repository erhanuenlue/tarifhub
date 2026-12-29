"""The small server: this computer only, no folder, no key, no other change than the ten known ones, only its own processes."""

import http.client
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from scripted import answer, reading

from reason_review import cases, config, flow, models, server, stored, trace, view

KEY = "nur-ein-wort-fuer-diesen-test"


@pytest.fixture
def port(monkeypatch):
    monkeypatch.setenv("TARIFHUB_ANTHROPIC_KEY", KEY)
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    yield httpd.server_address[1]
    httpd.shutdown()


def ask(port, path, body=None, **headers):
    link = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    given = {"Content-Type": "application/json"} | {k.replace("_", "-"): v for k, v in headers.items()}
    link.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, given)
    reply = link.getresponse()
    return reply.status, reply.read().decode(errors="replace"), str(reply.headers)


def test_it_serves_the_page_and_nothing_else(port):
    status, text, _ = ask(port, "/")
    assert status == 200 and "<title>Versuch" in text
    for path in ("/fonts/", "/fonts", "/..", "/../pyproject.toml", "/%2e%2e/pyproject.toml", "/api", "/api/runs/", "/api/runs/../../x", "/.gitignore"):
        assert ask(port, path)[0] == 404, path


def test_no_answer_holds_a_key_or_an_environment_value(port):
    for path in ("/", "/app.js", "/stored.js", "/api/status", "/api/runs/A09-20261228-000000-abcd", "/nowhere"):
        _, text, headers = ask(port, path)
        assert KEY not in text + headers and str(config.RUNS) not in text
    assert json.loads(ask(port, "/api/status")[1]) == {"live": True, "critic": True}


def test_another_host_or_another_page_is_refused(port):
    assert ask(port, "/", Host="example.org")[0] == 403
    assert ask(port, "/api/runs", {"change": "A09"}, Host="example.org")[0] == 403
    assert ask(port, "/api/runs", {"change": "A09"}, Origin="https://example.org")[0] == 403
    assert ask(port, "/api/runs", {"change": "A09"}, Content_Type="text/plain")[0] == 403


def test_only_the_ten_known_changes_can_be_started_or_shown(port, monkeypatch):
    monkeypatch.setattr(server, "spawn", lambda *a: pytest.fail("a run was started"))
    assert view.SHOWN == tuple(f"A{n:02}" for n in range(1, 11))
    for change_id in [i for i in cases.changes() if i not in view.SHOWN] + [None, "x", 1]:
        assert ask(port, "/api/runs", {"change": change_id})[0] == 400
    with pytest.raises(ValueError):
        view.text_of("c045")
    for act in ("stop", "continue", "decide", "x"):  # nothing runs, so nothing can be stopped or decided
        assert ask(port, "/api/runs/A09-20261228-000000-abcd/" + act, {"urteil": "bestätigt"})[0] == 400


def test_the_page_file_holds_known_sections_only_and_no_decision():
    text = (config.ROOT / "page/stored.js").read_text(encoding="utf-8")
    assert cases.groups_in(text) == {"learn"}
    data = json.loads(text.removeprefix("window.STORED = ").removesuffix(";\n").replace("<\\/", "</"))
    assert set(data["cases"]) == set(view.SHOWN) and data["runs"]
    for run in data["runs"]:
        assert run["steps"][-1]["halt"] and not any(step["decision"] for step in run["steps"])
        assert run["change"] in view.SHOWN


def test_a_decided_run_is_stored_as_open():
    from langgraph.checkpoint.memory import InMemorySaver
    from scripted import Script

    app = flow.build(Script([reading(cases.sids("A09"), [])]), InMemorySaver())
    flow.advance(app, "r", "A09", {})
    before = stored.steps(app, "r")
    flow.decide(app, "r", {"urteil": "bestätigt"})
    after = stored.steps(app, "r")
    assert before[-1]["halt"] and after == before


def test_the_trace_holds_times_and_counts_but_no_text_and_no_key(monkeypatch):
    monkeypatch.setenv("TARIFHUB_ANTHROPIC_KEY", KEY)
    now = time.time_ns()
    came = {s: {"gilt_fuer": "Position", "grund": s == "S2", "aenderung": False} for s in cases.sids("A09")}  # as the model answers
    given = answer(came, model=config.SMALL) | {"started_ns": now, "ended_ns": now + 2_000_000_000}
    monkeypatch.setattr(models, "_ask_ollama", lambda *a: given)
    from langgraph.checkpoint.memory import InMemorySaver

    def send(role, model, text, schema, change_id, seed, at):
        return models.send(model, text, schema, change_id=change_id, seed=seed)

    app = flow.build(send, InMemorySaver())
    flow.advance(app, "spur", "A09", {"critic": None})
    text = (config.RUNS / "spans.jsonl").read_text(encoding="utf-8")
    spans = [json.loads(line) for line in text.splitlines()]
    mine = [s for s in spans if s["context"]["trace_id"] == spans[-1]["context"]["trace_id"]]
    assert [s["name"] for s in mine] == [f"chat {config.SMALL}", "invoke_agent Leser", "execute_tool Satznummern prüfen", "invoke_workflow Grund finden"]
    chat = mine[0]["attributes"]
    assert (chat["gen_ai.operation.name"], chat["gen_ai.usage.input_tokens"], chat["gen_ai.usage.output_tokens"]) == ("chat", 10, 5)
    assert mine[-1]["attributes"]["gen_ai.conversation.id"] == "spur"
    assert (chat["gen_ai.conversation.id"], chat["gen_ai.agent.name"]) == ("spur", "Leser")  # also when the run is killed later
    assert KEY not in text and "Medizinalberufe" not in text and "authorization" not in text.lower()


def test_a_trace_goes_to_this_computer_only(monkeypatch):
    monkeypatch.setenv("REASON_REVIEW_OTLP", "https://example.org/v1/traces")
    trace._tracer.cache_clear()
    with pytest.raises(SystemExit, match="must name this computer"):
        trace._tracer()
    trace._tracer.cache_clear()


def test_a_named_phoenix_gets_the_span_as_protobuf_over_http(monkeypatch):
    got = []

    class Phoenix(BaseHTTPRequestHandler):
        def do_POST(self):
            got.append((self.path, self.headers["Content-Type"], self.rfile.read(int(self.headers["Content-Length"]))))
            self.send_response(200)
            self.end_headers()

        def log_message(self, *args):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), Phoenix)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    monkeypatch.setenv("REASON_REVIEW_OTLP", f"http://127.0.0.1:{httpd.server_address[1]}/v1/traces")
    trace._tracer.cache_clear()
    with trace.span("invoke_agent Leser", "invoke_agent", gen_ai__agent__name="Leser"):
        pass
    trace._tracer.cache_clear()
    httpd.shutdown()
    assert [g[:2] for g in got] == [("/v1/traces", "application/x-protobuf")] and got[0][2]
