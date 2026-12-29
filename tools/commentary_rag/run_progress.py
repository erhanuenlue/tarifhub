"""What an agent run has done so far, for the page that waits for it (ADR-030, note of 28 December 2026).

A page may send a random UUID with ``POST /api/v1/agent-runs``; ``GET /api/v1/agent-runs/progress/{token}``
then says which steps the run has passed, each with the time since its start. Without a token nothing here
is used: no transport and no client is wrapped, and the run is the run of before.

The recorder only listens. It hears the answering model at the HTTP transport of this run's own client
(``listening``), the model's searches where the loop calls the search (``searches``, the place
``analyst_trace.searches`` marks as well) and the check models at a thin wrapper of the shared HTTP client,
made for this run and handed to both check stages (``client``). So a step or a reply belongs to one run for
certain, also where two runs are in the check at once and in the threads a check starts. What is sent stays
byte for byte what it is without a recorder.

``STEPS`` is all it can say. It holds no wording of a statement, nothing a statement cites, no verdict, no
probability, no word of a check model, no percentage and no expected total. The model's own search words are
the one text of a model in it; the page shows them on the AI surface, as the run's response does.

The records live in memory alone. A run that goes on always has its record, however many there are; of the
finished ones the last ``MAX_ENDED`` stay, each for ``MAX_AGE_S`` after its last step. The token is in no run
record, response, log or trace.
"""

from __future__ import annotations

import contextlib
import json
import logging
import re
import threading
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from typing import Any

import httpx

TOKEN = r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"  # a random UUID
ADDRESS = "/api/v1/agent-runs/progress"  # without the token: what a refusal names
MAX_ENDED = 32
MAX_AGE_S = 1800.0
MAX_STEPS = 400  # of one run; a run of today has fewer than a hundred
# every step a record can hold, with the fields beside its time; test_run_progress.py holds the code to it
STEPS: dict[str, tuple[str, ...]] = {
    "waiting": (),  # an earlier run still holds the model
    "loading": (),  # the search model is not in memory yet
    "code_search": ("position", "passages"),  # by code, for a position no start passage names
    "start": ("passages",),
    "call": ("may_search",),  # a call to the model runs; whether it may still search
    "search": ("query", "passages"),  # the model's own words, and the new passages they found
    "again": (),  # a second attempt, after an answer lost to thinking
    "written": ("statements",),  # how many statements the model wrote
    "checking": ("models",),  # the check began; how many check models can be asked
    "reply": (),  # one reply of a check model; it can cover several statements
    "done": (),
    "failed": ("code",),
}
ENDS = ("done", "failed")
_PASSAGE = ("edition", "page", "section", "document_sha256", "text")


class TokenTaken(ValueError):
    """The token names a run already: two runs never write into one record."""


class Silent:
    """No recorder: every call does nothing, and what it could wrap comes back as it is."""

    on = False

    def add(self, step: str, **facts: Any) -> None:
        """Nothing."""

    def listening(self, wrap: Callable | None) -> Callable | None:
        """``wrap`` as it is."""
        return wrap

    def client(self, shared: Callable[[], httpx.Client]) -> dict:
        """No option: the checks take their shared client themselves, as before."""
        return {}

    @contextlib.contextmanager
    def searches(self, module: Any, records: Mapping[str, Mapping]) -> Iterator[None]:
        """The search as it is."""
        yield


SILENT = Silent()


class Recorder(Silent):
    """The steps of one run. The run's thread writes most of them, the check's threads the replies; the
    lock is held for the list alone, never while a request is on the wire."""

    on = True

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock, self._started = clock, clock()
        self._steps: list[dict] = []
        self._lock = threading.Lock()
        self.last = self._started

    def add(self, step: str, **facts: Any) -> None:
        """One step with its time. After the end, or beyond the bound, nothing is added, and a run that waits
        already does not say so twice."""
        if tuple(sorted(facts)) != tuple(sorted(STEPS[step])):
            raise ValueError(f"step {step} takes {STEPS[step]}")
        with self._lock:
            now = self._clock()
            last = self._steps[-1]["step"] if self._steps else None
            if last in ENDS or step == last == "waiting" or (len(self._steps) >= MAX_STEPS and step not in ENDS):
                return
            self._steps.append({"step": step, "at_ms": round((now - self._started) * 1000), **facts})
            self.last = now

    def view(self) -> dict:
        """What the route answers: the steps so far and the time since the start."""
        with self._lock:
            return {"elapsed_ms": round((self._clock() - self._started) * 1000), "steps": list(self._steps)}

    @property
    def ended(self) -> bool:
        """Whether the run is over."""
        with self._lock:
            return bool(self._steps) and self._steps[-1]["step"] in ENDS

    def listening(self, wrap: Callable | None) -> Callable:
        """``wrap`` (the tracing's, or none) with the ear for this run's calls of the model around it."""
        return lambda inner: _Listening(wrap(inner) if wrap is not None else inner, self)

    def client(self, shared: Callable[[], httpx.Client]) -> dict:
        """The option of both check stages: their shared client, which reports each reply to this run."""
        return {"client": _Counting(shared(), self)}

    @contextlib.contextmanager
    def searches(self, module: Any, records: Mapping[str, Mapping]) -> Iterator[None]:
        """While the block runs, report each call of ``module.search_commentary``: the model's own words
        and the new passages. Its callers hold the lock of the one generation at a time, as they do for
        ``analyst_trace.searches``, so no other run's search passes here."""
        original = module.search_commentary

        def heard(arguments, state, **options):
            result = original(arguments, state, **options)
            asked = arguments.get("query") if isinstance(arguments, Mapping) else None
            self.add(
                "search",
                query=asked if isinstance(asked, str) else None,
                passages=passages([(pid, "search") for pid in result.passages], records),
            )
            return result

        module.search_commentary = heard
        try:
            yield
        finally:
            module.search_commentary = original


def passages(chosen: Sequence[tuple[str, str]], records: Mapping[str, Mapping]) -> list[dict]:
    """Passages of the BAG as a step names them: their ID, how each came to the model, where it stands
    and its words."""
    return [{"passage_id": pid, "how": how, **{k: records[pid].get(k) for k in _PASSAGE}} for pid, how in chosen]


class _Listening(httpx.BaseTransport):
    """The transport of one run's client: it says that a generation call begins and whether the model may
    still search in it (``tool_choice`` auto), and forwards the request untouched. A token count is no
    call."""

    def __init__(self, inner: httpx.BaseTransport, recorder: Recorder) -> None:
        self._inner, self._recorder = inner, recorder

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """Report, then forward."""
        if request.url.path.endswith("/messages"):
            with contextlib.suppress(ValueError, AttributeError):
                choice = (json.loads(request.content).get("tool_choice") or {}).get("type")
                self._recorder.add("call", may_search=choice == "auto")
        return self._inner.handle_request(request)

    def close(self) -> None:
        """Close the wrapped transport."""
        self._inner.close()


class _Counting:
    """The checks' shared HTTP client, for one run: each successful response is one reply. A refused or
    failed request is none. Everything else is the shared client's own."""

    def __init__(self, client: httpx.Client, recorder: Recorder) -> None:
        self._client, self._recorder = client, recorder

    def post(self, *args: Any, **options: Any) -> httpx.Response:
        """The shared client's ``post``, counted once its response is there."""
        response = self._client.post(*args, **options)
        if response.is_success:
            self._recorder.add("reply")
        return response

    @contextlib.contextmanager
    def stream(self, *args: Any, **options: Any) -> Iterator[httpx.Response]:
        """The shared client's ``stream``, counted once it was read to its end."""
        with self._client.stream(*args, **options) as response:
            yield response
        if response.is_success:
            self._recorder.add("reply")

    def __getattr__(self, name: str) -> Any:
        return getattr(self._client, name)


class Registry:
    """The records of the runs that sent a token: every run that goes on, and the last finished ones."""

    def __init__(self, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._runs: dict[str, Recorder] = {}
        self._lock = threading.Lock()

    def open(self, token: str | None) -> Silent:
        """A new record under ``token``; without one, no recorder. A run that goes on has its record, and with
        it its token, from here to its end: else its page would hear nothing, or a second run could take the
        token and tell its steps to the first one's page. How many go on is bounded by the requests that wait
        for their response, not here."""
        if token is None:
            return SILENT
        with self._lock:
            self._drop_old()
            if token in self._runs:
                raise TokenTaken
            recorder = self._runs[token] = Recorder(self._clock)
            return recorder

    def view(self, token: str) -> dict | None:
        """The steps so far of the run that sent ``token``, or None."""
        with self._lock:
            self._drop_old()
            found = self._runs.get(token)
        return found.view() if found is not None else None

    def _drop_old(self) -> None:
        now = self._clock()
        ended = sorted(((r.last, t) for t, r in self._runs.items() if r.ended), reverse=True)
        for place, (last, token) in enumerate(ended):
            if place >= MAX_ENDED or now - last > MAX_AGE_S:
                del self._runs[token]


@contextlib.contextmanager
def ending(recorder: Silent, code: Callable[[BaseException], str]) -> Iterator[None]:
    """However the block ends, the record ends with it: an error that leaves it is its failure's code."""
    try:
        yield
    except BaseException as error:
        recorder.add("failed", code=code(error))
        raise
    recorder.add("done")  # nothing, where the run has named its failure already


class StillHeld(TimeoutError):
    """An earlier run still held the model when the waiting run's time was over."""


@contextlib.contextmanager
def one_at_a_time(lock: Any, recorder: Silent, within_s: float) -> Iterator[None]:
    """``with lock``, saying first that the run waits where another one holds it; ``StillHeld`` when it
    is not free ``within_s`` seconds later."""
    if not lock.acquire(blocking=False):
        recorder.add("waiting")
        if not lock.acquire(timeout=max(0.0, within_s)):
            raise StillHeld
    try:
        yield
    finally:
        lock.release()


class NoToken(logging.Filter):
    """Keeps the progress requests out of the server's access log: the address holds the token, and a
    page asks twice a second."""

    _PATH = re.compile(re.escape(ADDRESS) + "/")

    def filter(self, record: logging.LogRecord) -> bool:
        """False for a request of the progress route."""
        return not self._PATH.search(record.getMessage())
