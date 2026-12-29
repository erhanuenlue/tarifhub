"""The progress of an agent run (run_progress.py; ADR-030, note of 28 December 2026), through the real API.

Same in-process setup as test_analyst_api: the fixture repository, a scripted model and scripted check
models behind ``httpx.MockTransport``, no network. What has to hold: the recorder only listens (every
request is byte for byte the one of a run without a token, and so is the response apart from its IDs and
times), a step or a reply belongs to one run for certain, a run that ends in any way ends its record, and
no wording of a statement, verdict, probability or key is in any progress response at any moment.
"""

from __future__ import annotations

import json
import logging
import re
import sys
import threading
import uuid
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import run_progress
import second_check
from test_analyst_api import CitingOllama, SearchingOllama, ThinkingClaude, _local, run_record
from test_analyst_api import api  # noqa: F401 - the shared API fixture
from test_analyst_gate_api import CLAIMS, GAPS, WordyOllama
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_second_check import chat, quoted, reply

BODY = {"positions": ["4700.00", "1368.00"], "from": JAN, "to": JUL}
KEY = "sk-test-not-a-key-0123456789"
OPINION = "EIN-WORT-DES-PRUEFMODELLS"
ADDRESS = run_progress.ADDRESS + "/"
VOLATILE = ("run_id", "created_at", "elapsed_ms")


@pytest.fixture(autouse=True)
def _own_registry(monkeypatch):
    monkeypatch.setattr(analyst_api, "_PROGRESS", run_progress.Registry())


def token() -> str:
    """A random UUID, as the page's crypto.randomUUID gives one."""
    return str(uuid.uuid4())


class Checks:
    """Both check stages' provider behind the one shared client: luna (Decisions), astra (one chat
    completion for every statement) and the second check (one per statement). ``during`` runs at each
    request; ``busy`` refuses that many requests of the second check first."""

    def __init__(self, during=lambda: None, busy: int = 0) -> None:
        self.during, self.busy = during, busy
        self.sent: list[tuple[str, bytes]] = []
        self.answered = 0
        self._lock = threading.Lock()
        self.client = httpx.Client(transport=httpx.MockTransport(self.handle))

    def handle(self, request: httpx.Request) -> httpx.Response:
        """One request of a check model."""
        self.during()
        body = json.loads(request.content)
        with self._lock:
            self.sent.append((request.url.path, request.content))
            second = "Judge each statement" not in str(body.get("messages")) and "questions" not in body
            if second and self.busy:
                self.busy -= 1
                return httpx.Response(429, json={"error": {"message": "slow down", "type": "requests"}})
            self.answered += 1
        if "questions" in body:
            spread = [{"value": v, "probability": p} for v, p in
                      (("supports", 0.97531), ("contradicts", 0.01), ("says_nothing", 0.01469))]
            answers = [{"name": q["name"], "type": q["type"], "probability": 0.0123, "probabilities": spread}
                       for q in body["questions"]]
            return httpx.Response(200, json={"model": body["model"], "answers": answers, "usage": {"input_tokens": 9}})
        told = json.loads(body["messages"][1]["content"])
        if "statements" in told:
            verdicts = [{"id": s["id"], "relation": "supports", "passage_id": s["judge_against"][0],
                         "probability": 0.98642} for s in told["statements"]]
            return chat(json.dumps({"verdicts": verdicts}))
        belege = [(next(iter(told["passagen"])), quoted(told))]
        return chat(reply("b", belege=belege, begruendung=OPINION))


def _checked(monkeypatch, checks: Checks) -> None:
    monkeypatch.setenv("OPENAI_API_KEY", KEY)
    monkeypatch.setattr(second_check.cv, "shared_client", lambda: checks.client)


def ask(api, progress: str | None = None, body: dict = BODY):  # noqa: F811
    """One run, with or without a token."""
    return api.post("/api/v1/agent-runs", json={**body, **({"progress": progress} if progress else {})})


def steps(api, progress: str) -> list[dict]:  # noqa: F811
    """What the route says of a run."""
    response = api.get(ADDRESS + progress)
    assert response.status_code == 200, response.text
    return response.json()["steps"]


def names(found: list[dict]) -> list[str]:
    """The steps in order, the loading of the search model left out: it depends on the process."""
    return [s["step"] for s in found if s["step"] != "loading"]


def test_a_run_says_its_steps_in_order_with_the_time_of_each(api, monkeypatch):  # noqa: F811
    _local(monkeypatch, SearchingOllama())
    mine = token()
    run = ask(api, mine, {**BODY, "positions": ["1368.00"]}).json()

    found = steps(api, mine)
    assert names(found) == ["start", "call", "search", "call", "written", "checking", "done"]
    times = [s["at_ms"] for s in found]
    assert times == sorted(times) and times[0] >= 0
    by = {s["step"]: s for s in found}
    given = [p for p in run["passages"] if p["how"] != "search"]
    assert [(p["passage_id"], p["page"], p["how"], p["text"], p["document_sha256"]) for p in by["start"]["passages"]] == [
        (p["passage_id"], p["page"], p["how"], p["text"], p["document_sha256"]) for p in given
    ]
    # the model's own words, never what it says it is seeking (#182), and the passages they found
    assert by["search"]["query"] == "Neugeborenen-Screening Tarif"
    assert [p["passage_id"] for p in by["search"]["passages"]] == [
        p["passage_id"] for p in run["passages"] if p["how"] == "search"
    ]
    assert by["written"]["statements"] == run["verification"]["statements"] == 1
    assert by["checking"]["models"] == 0  # no key: no check model can be asked
    for step in found:
        assert set(step) == {"step", "at_ms", *run_progress.STEPS[step["step"]]}


def test_a_call_says_whether_the_model_may_still_search(api, monkeypatch):  # noqa: F811
    """Two positions, one of them named by no passage: the code has searched once, so after one search of
    the model the last call offers none."""
    _local(monkeypatch, SearchingOllama())
    mine = token()
    run = ask(api, mine, {**BODY, "positions": ["1368.00", "1000.00"]}).json()

    found = steps(api, mine)
    assert names(found)[:2] == ["code_search", "start"]
    code = next(s for s in found if s["step"] == "code_search")
    assert (code["position"], code["passages"]) == ("1000.00", [])
    assert [s["may_search"] for s in found if s["step"] == "call"] == [
        c["tool_choice"] == "auto" for c in run["calls"]
    ] == [True, False]


def _claude_wire(monkeypatch, handler) -> None:
    """The Claude route over its real client, answered below its transport."""
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "claude")
    monkeypatch.setenv("ANTHROPIC_API_KEY", KEY)
    monkeypatch.setenv("TARIFHUB_ANALYST_LIMIT_USD", "25")
    monkeypatch.setattr(analyst_api.httpx, "HTTPTransport", lambda: httpx.MockTransport(handler))


@pytest.mark.parametrize("route", ["claude", "local"])
def test_every_request_and_the_response_are_those_of_a_run_without_a_token(api, monkeypatch, tmp_path, route):  # noqa: F811
    def once(progress: str | None) -> tuple[list, dict, dict]:
        wire: list[tuple[str, str, bytes]] = []

        def keeping(handler):
            def handle(request: httpx.Request) -> httpx.Response:
                # the client writes the time left of the run's deadline into two headers: seconds, not content
                headers = {k: v for k, v in request.headers.items() if not re.fullmatch("x-stainless-(read-)?timeout", k)}
                wire.append((str(request.url), json.dumps(headers, sort_keys=True), request.content))
                return handler(request)

            return handle

        checks = Checks()
        with monkeypatch.context() as patched:
            if route == "claude":
                _claude_wire(patched, keeping(ThinkingClaude(exhausted={"high"}, searches={"high": 1, "low": 2})))
            else:
                _local(patched, keeping(WordyOllama()))
            _checked(patched, checks)
            run = ask(api, progress)
        assert run.status_code == 200, run.text
        assert run.json()["outcome"] == "answer"
        assert checks.sent and wire
        return wire + sorted(checks.sent), run.json(), run_record(tmp_path, run.json())

    mine = token()
    plain, answered, _ = once(None)
    heard, followed, record = once(mine)
    assert [w[:2] for w in heard] == [w[:2] for w in plain]
    assert heard == plain

    def settled(run: dict) -> dict:
        text = json.dumps(run, ensure_ascii=False).replace(run["run_id"], "RUN")
        text = re.sub(r'"latency_s": [0-9.]+', '"latency_s": 0', text)
        return {k: v for k, v in json.loads(text).items() if k not in VOLATILE}

    assert settled(followed) == settled(answered)
    assert mine not in json.dumps([followed, record])
    assert "progress" not in json.dumps([followed, record])


def test_an_attempt_lost_to_thinking_is_named_and_the_next_one_begins(api, monkeypatch):  # noqa: F811
    _claude_wire(monkeypatch, ThinkingClaude(exhausted={"high"}, searches={"high": 1}))
    mine = token()
    ask(api, mine)

    assert names(steps(api, mine)) == [
        "start", "call", "search", "call", "again", "call", "written", "checking", "done",
    ]  # fmt: skip


def test_replies_of_the_check_models_are_counted_and_a_refused_request_is_none(api, monkeypatch):  # noqa: F811
    checks = Checks(busy=1)
    _local(monkeypatch, WordyOllama())
    _checked(monkeypatch, checks)
    monkeypatch.setattr(second_check.time, "sleep", lambda s: None)
    monkeypatch.setitem(second_check.jv.load()["retry"], "wait_s", [0, 0])
    mine = token()
    ask(api, mine)

    found = steps(api, mine)
    assert names(found)[-1] == "done"
    assert names(found).count("reply") == checks.answered == len(checks.sent) - 1 > 2
    (checking,) = [s for s in found if s["step"] == "checking"]
    assert checking["models"] == 2  # luna, and astra of both stages


def test_two_runs_at_once_never_see_each_other_s_steps_or_replies(api, monkeypatch):  # noqa: F811
    """The first run is held in the check while the second one passes its generation and its own check; a
    third is asked while the second generates, and waits."""
    in_check, go_on, alone, asked = threading.Event(), threading.Event(), threading.Event(), []
    in_call, answer = threading.Event(), threading.Event()
    first, second, third = token(), token(), token()
    turn: dict[int, str] = {}

    def held() -> None:
        if not alone.is_set():  # a request of the first run: the others are not asked yet
            asked.append(1)
            in_check.set()
            assert go_on.wait(60)

    checks = Checks(during=held)

    class Slow(CitingOllama):
        def __call__(self, request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content)
            if len(turn) == 2 and body["options"]["num_predict"] != 1 and not in_call.is_set():
                in_call.set()
                assert answer.wait(60)
            return super().__call__(request)

    _local(monkeypatch, Slow())
    _checked(monkeypatch, checks)

    def start(mine: str, positions: list[str]) -> threading.Thread:
        turn[len(turn) + 1] = mine
        thread = threading.Thread(target=ask, args=(api, mine, {**BODY, "positions": positions}))
        thread.start()
        return thread

    one = start(first, ["4700.00"])
    assert in_check.wait(60)
    count = -1
    while count != len(asked):  # every request of its first check has arrived and is held
        count = len(asked)
        threading.Event().wait(0.3)
    alone.set()
    before = steps(api, first)
    assert names(before)[-1] == "checking"
    two = start(second, ["1368.00"])
    assert in_call.wait(60)
    assert "waiting" not in names(steps(api, second))  # the first run has given the model back
    three = start(third, ["4700.00"])
    for _ in range(600):
        found = api.get(ADDRESS + third)
        if found.status_code == 200 and names(found.json()["steps"]):
            break
        threading.Event().wait(0.02)
    assert names(steps(api, third)) == ["waiting"]
    assert steps(api, first) == before  # nothing of the others came in
    answer.set()
    two.join(60)
    three.join(60)
    assert names(steps(api, second))[-1] == names(steps(api, third))[-1] == "done"
    assert steps(api, first) == before
    others = [names(steps(api, t)).count("reply") for t in (second, third)]
    go_on.set()
    one.join(60)
    assert names(steps(api, first))[-1] == "done"
    assert names(steps(api, first)).count("reply") == checks.answered - sum(others) > 0
    assert min(others) > 0
    seen = [{p["passage_id"] for s in steps(api, t) if s["step"] == "start" for p in s["passages"]} for t in (first, second)]
    assert all(seen)


def test_nothing_of_a_statement_a_verdict_or_a_key_is_in_any_progress_response(api, monkeypatch):  # noqa: F811
    """Read at every request of the model and of a check model, and at the end."""
    mine = token()
    said: list[str] = []

    def look() -> None:
        found = analyst_api._PROGRESS.view(mine)
        said.append(json.dumps(found, ensure_ascii=False))

    class Watched(WordyOllama):
        def __call__(self, request: httpx.Request) -> httpx.Response:
            look()
            return super().__call__(request)

    checks = Checks(during=look)
    _local(monkeypatch, Watched())
    _checked(monkeypatch, checks)
    run = ask(api, mine).json()
    said.append(api.get(ADDRESS + mine).text)
    assert len(said) > 6 and run["verification"]["released"] > 0

    # the words of the BAG stand in it on purpose: a window of them is no wording of a statement
    official = " ".join(p["text"] for p in run["passages"])
    for text in [*CLAIMS, *GAPS]:
        windows = [text[i : i + 20] for i in range(len(text) - 19)]
        assert [w for w in windows if w not in official and any(w in s for s in said)] == [], text
    for word in (KEY, OPINION, "0.97531", "0.98642", "supports", "contradicts", "belegt", "citations",
                 "released", "withheld", "verdict", "probability", "percent", "total", "luna", "astra", mine):
        assert not any(word in s for s in said), word


@pytest.mark.parametrize("unknown", ["0" * 36, "1b9d6bcd-bbfd-4b2d-9b5d-ab8dfbbd4bed", "x"])
def test_an_unknown_token_is_a_404_that_does_not_repeat_it(api, unknown):  # noqa: F811
    response = api.get(ADDRESS + unknown)

    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert unknown not in response.text


def test_a_token_that_is_no_random_uuid_is_refused_and_one_in_use_starts_no_second_run(api, monkeypatch):  # noqa: F811
    ollama = CitingOllama()
    _local(monkeypatch, ollama)
    assert ask(api, "run-1").status_code == 422
    assert ask(api, str(uuid.uuid1())).status_code == 422
    assert ollama.requests == []
    mine = token()
    ask(api, mine)
    before, sent = steps(api, mine), len(ollama.requests)

    again = ask(api, mine)

    assert (again.status_code, again.json()["title"]) == (409, "Lauf verweigert")
    assert mine not in again.text
    assert (steps(api, mine), len(ollama.requests)) == (before, sent)


def test_a_refused_a_failed_and_a_lost_run_each_end_their_record(api, monkeypatch):  # noqa: F811
    def end(progress: str) -> dict:
        found = steps(api, progress)
        assert names(found).count("failed") + names(found).count("done") == 1
        return {k: v for k, v in found[-1].items() if k != "at_ms"}

    refused = token()
    assert ask(api, refused, {**BODY, "positions": ["nonsense"]}).status_code == 422
    assert end(refused) == {"step": "failed", "code": "refused_422"}

    unset = token()
    monkeypatch.setenv("TARIFHUB_ANALYST_PROVIDER", "claude")
    assert ask(api, unset).status_code == 503
    assert end(unset) == {"step": "failed", "code": "refused_503"}

    lost = token()
    _claude_wire(monkeypatch, ThinkingClaude(exhausted={"high", "low"}))
    assert ask(api, lost).json()["outcome"] == "incomplete_generation"
    assert end(lost) == {"step": "failed", "code": "incomplete_generation"}

    down = token()

    def nobody(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("SECRET-HOST refused", request=request)

    _claude_wire(monkeypatch, nobody)
    assert ask(api, down).json()["outcome"] == "provider_error"
    assert end(down) == {"step": "failed", "code": "provider_error"}

    broken = token()
    _claude_wire(monkeypatch, ThinkingClaude(exhausted=set()))
    monkeypatch.setattr(analyst_api.answer_gate, "gate", lambda *a, **k: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        ask(api, broken)
    assert end(broken) == {"step": "failed", "code": "error"}
    assert "SECRET" not in api.get(ADDRESS + down).text


# --- the record itself ----------------------------------------------------------------------------


class Clock:
    """A clock a test turns."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        """The time."""
        return self.now


def test_finished_records_are_bounded_in_age_and_number():
    clock = Clock()
    registry = run_progress.Registry(clock)
    old, active = token(), token()
    registry.open(old).add("done")
    clock.now += run_progress.MAX_AGE_S - 1
    assert registry.view(old) is not None
    registry.open(active)
    clock.now += 2
    assert registry.view(old) is None  # expired
    assert registry.view(active) is not None

    finished = [token() for _ in range(run_progress.MAX_ENDED + 1)]
    for t in finished:
        clock.now += 1
        registry.open(t).add("done")
    kept = [registry.view(t) is not None for t in finished]
    assert kept == [False] + [True] * run_progress.MAX_ENDED  # the oldest finished one goes, and no running one
    assert registry.view(active) is not None

    registry, taken = run_progress.Registry(clock), token()
    registry.open(taken)
    with pytest.raises(run_progress.TokenTaken):
        registry.open(taken)


def test_a_running_run_keeps_its_token_however_many_follow_and_however_long_it_takes():
    clock = Clock()
    registry = run_progress.Registry(clock)
    first = token()
    running = registry.open(first)
    running.add("call", may_search=True)

    later = [token() for _ in range(3 * run_progress.MAX_ENDED)]
    for t in later:
        registry.open(t).add("waiting")

    assert all(registry.view(t)["steps"] for t in later)  # each of them is heard, however many go on
    clock.now += 2 * run_progress.MAX_AGE_S
    with pytest.raises(run_progress.TokenTaken):  # nobody else writes into the first run's record
        registry.open(first)
    assert [s["step"] for s in registry.view(first)["steps"]] == ["call"]


def test_however_many_runs_wait_each_is_heard_and_every_other_route_answers(api, monkeypatch):  # noqa: F811
    """More runs than the server has threads, behind one that holds the model."""
    def behind(body, run_id, heard, arrived):
        with run_progress.one_at_a_time(analyst_api._AGENT_LOCK, heard, 60):
            raise analyst_api._Refusal(503, "Nur die Reihenfolge", "no model is asked in this test")

    monkeypatch.setattr(analyst_api, "_agent_run", behind)
    waiting, health = [token() for _ in range(45)], []

    def said(found: str) -> list[str] | None:
        response = api.get(ADDRESS + found)
        return names(response.json()["steps"]) if response.status_code == 200 else None

    with api:  # one event loop for all requests, as in the server
        threads = [threading.Thread(target=ask, args=(api, t), daemon=True) for t in waiting]
        with analyst_api._AGENT_LOCK:
            for thread in threads:
                thread.start()
            for _ in range(200):
                if all(said(t) == ["waiting"] for t in waiting):
                    break
                threading.Event().wait(0.05)
            heard = [said(t) for t in waiting]
            other = threading.Thread(target=lambda: health.append(api.get("/api/v1/health").status_code), daemon=True)
            other.start()
            other.join(10)
            in_time = list(health)
        for thread in [*threads, other]:
            thread.join(60)
    assert heard == [["waiting"]] * len(waiting)
    assert in_time == [200]


def test_a_record_takes_only_its_own_steps_and_none_after_its_end():
    recorder = run_progress.Recorder(Clock())
    for step, facts in (("call", {}), ("written", {"statements": 3, "text": "x"}), ("verdict", {})):
        with pytest.raises((ValueError, KeyError)):
            recorder.add(step, **facts)
    for _ in range(run_progress.MAX_STEPS + 5):
        recorder.add("reply")
    recorder.add("failed", code="error")
    recorder.add("done")
    recorder.add("reply")
    found = recorder.view()["steps"]
    assert (len(found), found[-1]["step"]) == (run_progress.MAX_STEPS + 1, "failed")


def test_without_a_token_nothing_is_wrapped():
    silent = run_progress.Registry().open(None)
    wrap = object()

    assert silent.listening(wrap) is wrap and silent.listening(None) is None
    assert silent.client(lambda: pytest.fail("asked for the shared client")) == {}
    before = analyst_api.evidence_search.search_commentary
    with silent.searches(analyst_api.evidence_search, {}):
        assert analyst_api.evidence_search.search_commentary is before


def test_the_access_log_names_no_progress_request():
    log = logging.getLogger("uvicorn.access")
    assert any(isinstance(f, run_progress.NoToken) for f in log.filters)

    def said(address: str) -> logging.LogRecord:
        values = ("127.0.0.1:5", "GET", address, "1.1", 200)
        return logging.LogRecord("uvicorn.access", logging.INFO, "", 0, '%s - "%s %s HTTP/%s" %d', values, None)

    assert not log.filter(said(ADDRESS + token()))
    assert log.filter(said("/api/v1/agent-runs"))


# --- health ---------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("settings", "said"),
    [
        ({}, ("local", "qwen3.5:9b-q4_K_M", True)),
        ({"TARIFHUB_ANALYST_AGENT_MODEL": "other:1b"}, ("local", "other:1b", True)),
        ({"TARIFHUB_ANALYST_THINK": "perhaps"}, ("local", "qwen3.5:9b-q4_K_M", False)),
        ({"TARIFHUB_ANALYST_NUM_CTX": "many"}, ("local", "qwen3.5:9b-q4_K_M", False)),
        ({"TARIFHUB_ANALYST_SCHEMA_HINT": "false"}, ("local", "qwen3.5:9b-q4_K_M", False)),
        ({"TARIFHUB_ANALYST_SCHEMA_HINT": "0"}, ("local", "qwen3.5:9b-q4_K_M", True)),
        ({"TARIFHUB_ANALYST_PROVIDER": "claude"}, ("claude", "claude-opus-5-5", False)),
        ({"TARIFHUB_ANALYST_PROVIDER": "claude", "ANTHROPIC_API_KEY": KEY}, ("claude", "claude-opus-5-5", False)),
        (
            {"TARIFHUB_ANALYST_PROVIDER": "claude", "ANTHROPIC_API_KEY": KEY, "TARIFHUB_ANALYST_LIMIT_USD": "x"},
            ("claude", "claude-opus-5-5", False),
        ),
        (
            {"TARIFHUB_ANALYST_PROVIDER": "claude", "ANTHROPIC_API_KEY": KEY, "TARIFHUB_ANALYST_LIMIT_USD": "25"},
            ("claude", "claude-opus-5-5", True),
        ),
        ({"TARIFHUB_ANALYST_PROVIDER": "elsewhere"}, (None, None, False)),
    ],
)
def test_health_names_route_and_model_from_the_settings_without_a_key_or_a_call(
    api, monkeypatch, settings, said  # noqa: F811
):
    for name in ("PROVIDER", "AGENT_MODEL", "LOCAL_MODEL", "THINK", "NUM_CTX", "SCHEMA_HINT", "LIMIT_USD"):
        monkeypatch.delenv("TARIFHUB_ANALYST_" + name, raising=False)
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    monkeypatch.setattr(analyst_api, "_provider", lambda *a: pytest.fail("a client was built"))

    response = api.get("/api/v1/health")

    health = response.json()
    assert (health["route"], health["model"], health["configured"]) == said
    assert {"status", "api_version", "manifest_sha256", "editions", "warm"} <= set(health)
    assert KEY not in response.text
