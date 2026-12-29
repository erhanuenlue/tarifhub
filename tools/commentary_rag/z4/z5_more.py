"""100 further answers, the author's verdicts on them, and the judges against those verdicts.

    scripts/analyst python tools/commentary_rag/z4/z5_more.py answers --rank | --requests
    scripts/analyst python tools/commentary_rag/z4/z5_more.py probe --generator claude|local
    scripts/analyst python tools/commentary_rag/z4/z5_more.py answers --generator claude|local
    scripts/analyst python tools/commentary_rag/z4/z5_more.py sheet [--read PART-1 [PART-2]]
    scripts/analyst --with litellm==1.112.2 python tools/commentary_rag/z4/z5_more.py \\
        judge --judge astra-6.3|luna|jev --instruction v0|v1 --pass n
    scripts/analyst python tools/commentary_rag/z4/z5_more.py count --out FOLDER

The rule is ``docs/evidence/*-judge-more-answers/rule.md``. Every step prints counts, digests, classes,
tokens, seconds and cost, and never an answer or a verdict on one; only ``probe`` prints answers, and
its questions are not among the 100.

* ``answers`` writes 161 answers: one to each of 100 questions (``main``) and 61 further ones to the
  same questions by the other generator (``reserve``), over the route of December's variant A
  (``z4_runner._fixed``: the ten best passages of the asked edition, one call, the instruction and the
  schema of ``generation``). ``--rank`` ranks every question once with e5 and keeps ranking and
  passages; ``--requests`` calls nobody: it runs the route against a stand-in and writes the SHA-256
  of each request at the HTTP boundary, as it would be sent. A request that is not on that list is
  refused before it leaves. Every reply is appended to a ledger outside Git the moment it arrives,
  raw: before the generator's adapter drops a cut text and before the runner refuses an answer. The
  run goes on where it ended and asks no question twice that has a reply. A question falls out for one
  of four classes (``CLASSES``), decided by code; only a call without a reply is made once more, at
  the end. Five calls in a row without a reply are an outage and no try.
* ``sheet`` joins what stands on the author's sheet and has it built; ``--read`` holds his export
  against the sheet.
* ``judge`` makes one pass. It refuses before his last export is on GitHub, when rule.md or a file it
  lists has changed, and when the pass is complete. V1 is December's instruction with one bullet
  added. The calls go through ``z5_rejudge``: booked, the reply kept at once, a technical failure
  repeated once at the end of the pass, more than 5 % without a judgement a stop.
* ``count`` writes ``results.json`` as rule.md says, and the bare verdicts beside it.
"""

from __future__ import annotations

import argparse
import contextlib
import datetime as dt
import fcntl
import hashlib
import importlib.metadata
import json
import math
import os
import random
import subprocess
import sys
import tempfile
import time
import types
from collections import Counter
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_search
import generation
import local_provider
import z4_books as zb
import z4_live as zl
import z4_runner as zr
import z5_rejudge as rj

Refused = rj.Refused
REPO = Path(__file__).resolve().parents[3]
FILES = REPO / ".scratch" / "64"  # questions, answers and key stay outside Git until the last export
RUN = FILES / "run"
COPY = Path.home() / "Documents" / "Tarif" / "more-answers-64"  # the second copy, outside the worktree
TEXTS = REPO / "docs/evidence/2026-12-25-search-questions/texts.json"
RANKINGS = TEXTS.with_name("rankings.json")

# --- the two generators ------------------------------------------------------------------------

CLAUDE, LOCAL = "claude", "local"
MODELS = {CLAUDE: generation.MODEL, LOCAL: local_provider.AGENT_DEFAULT_MODEL}
EFFORT = "high"  # as in December; the local model has no such setting and is not sent one
OLLAMA = "http://127.0.0.1:11434"
NUM_CTX = 16_384
SETTINGS = {  # the time-outs are no part of a request; the budget of a cell never cuts one short
    CLAUDE: zr.Settings(
        budget_s=7_200.0,
        request_timeout_s=600.0,
        decoding=zr.Decoding(temperature=None, seed=None, max_output_tokens=32_000),
    ),
    LOCAL: zr.Settings(
        budget_s=7_200.0,
        request_timeout_s=900.0,
        decoding=zr.Decoding(temperature=None, seed=None, max_output_tokens=8_192),
    ),
}
FREE = generation.Pricing(0, 0, 0, 0, 0, source="a local model", retrieved="2026-12-29")
POT_USD = {CLAUDE: Decimal("40"), LOCAL: Decimal("0")}
NO_REPLY, CUT, FORM, OUTSIDE = CLASSES = (
    "no reply after one repeat",
    "cut at the output limit",
    "not the asked form",
    "a citation outside the passages supplied",
)
ANSWER = "answer"
IN_A_ROW = 5  # calls without a reply: the provider or Ollama is down
FIRST, FIRST_OUT = 20, 2  # two of a generator's first 20 stop it
MOST_OUT = 0.05  # more than this share at the end: find the cause
REJECTED = (400, 401, 403, 404, 422)  # the request itself is refused: an error of this command
ROUNDS = 10  # after so many questions, look who else asks Ollama
SHARED_LOCK = Path("/tmp/tarifhub-schwere-laeufe.lock")
BLOCK_ANSWERS, BLOCK_S, BLOCK_PAUSE_S = 10, 600.0, 20.0  # the shared lock (the author, 29 December 2026)


@dataclass(frozen=True)
class Asked:
    """One answer to write: what ``z4_runner._fixed`` reads of a question, and who answers it."""

    question_id: str  # main-q01, reserve-q01 or probe-1
    question: str
    editions: tuple[str, ...]
    generator: str

    @property
    def question_sha256(self) -> str:
        """The SHA-256 of the question text, as the books name it."""
        return hashlib.sha256(self.question.encode("utf-8")).hexdigest()


def asked(cases: Mapping) -> list[Asked]:
    """The 161 answers in the order they are written: the 100 main ones, then the reserve by step."""

    rows = cases["cases"]
    later = sorted((c for c in rows if c["reserve"]), key=lambda c: c["reserve"]["step"])
    return [
        Asked(f"main-{c['id']}", c["question"], (c["edition"],), c["route"]) for c in rows
    ] + [
        Asked(f"reserve-{c['id']}", c["question"], (c["edition"],), c["reserve"]["route"])
        for c in later
    ]


def canonical(body: Mapping) -> str:
    """The SHA-256 of a request: every field with its content in the order it is sent; only the
    order of the outermost names, which the client library chooses, does not count."""

    text = json.dumps({name: body[name] for name in sorted(body)}, ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class Wire(httpx.BaseTransport):
    """The provider's HTTP boundary: it lets the listed request through and keeps what comes back
    before anything else reads it. For Claude it stands before the Messages API, for the local model
    before Ollama, behind ``local_provider``'s translation."""

    def __init__(self, inner: httpx.BaseTransport, keep: Callable[[dict], None]) -> None:
        self._inner, self._keep = inner, keep
        self.expect("", None)

    def expect(self, answer: str, digests: Mapping[str, str] | None) -> None:
        """The answer the next requests are for, and the only digests they may have; None records
        what is sent and refuses nothing."""
        self.answer, self._digests = answer, digests
        self.seen: dict[str, str] = {}
        self.stop: str | None = None  # why the run has to end, whatever the caller makes of it

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """One request out and its reply back."""
        body = json.loads(request.content)
        kind = "count" if _counts(request.url.path, body) else "answer"
        digest = self.seen[kind] = canonical(body)
        if self._digests is not None and self._digests.get(kind) != digest:
            self.stop = "a request is not on the list of digests: it was not sent"
            raise Refused(self.stop)
        row = {"answer": self.answer, "call": kind, "request_sha256": digest, "sent_at": zr._now()}
        started = time.monotonic()
        try:
            raw = self._inner.handle_request(request)
            content = raw.read()
        except Exception as error:
            self._keep({"kind": "failure", **row, **_ended(started), "class": type(error).__name__,
                        "status": None})  # fmt: skip
            raise
        if raw.status_code != 200:
            self._keep({"kind": "failure", **row, **_ended(started),
                        "class": f"HTTP {raw.status_code}", "status": raw.status_code})  # fmt: skip
            if raw.status_code in REJECTED:
                self.stop = f"the provider rejects the request itself (HTTP {raw.status_code})"
        elif kind == "answer":
            self._keep({"kind": "reply", **row, **_ended(started), "raw": _parsed(content)})
        kept = {k: v for k, v in raw.headers.items()
                if k.lower() not in ("content-encoding", "content-length", "transfer-encoding")}  # fmt: skip
        return httpx.Response(raw.status_code, headers=kept, content=content)

    def close(self) -> None:
        """Close the connections."""
        self._inner.close()


def _counts(path: str, body: Mapping) -> bool:
    """Whether a request only counts tokens: the provider's own path, or one token of Ollama's."""
    return path.endswith("/count_tokens") or (body.get("options") or {}).get("num_predict") == 1


def _ended(started: float) -> dict:
    return {"answered_at": zr._now(), "seconds": round(time.monotonic() - started, 3)}


def _parsed(content: bytes) -> dict | str:
    try:
        return json.loads(content)
    except ValueError:
        return content.decode("utf-8", errors="replace")


def generator_of(name: str, wire: Wire, *, api_key: str = "none") -> zl.ClaudeGenerator:
    """December's adapter over the wire: Claude directly, the local model behind the translation
    the product uses."""

    seconds = SETTINGS[name].request_timeout_s
    if name == CLAUDE:
        client = generation.client(
            api_key,
            generation.Config(timeout_s=seconds),
            http_client=httpx.Client(transport=wire, timeout=seconds),
        )
        return zl.ClaudeGenerator(client, effort=EFFORT)
    client = local_provider.client(
        OLLAMA,
        timeout_s=seconds,
        upstream=wire,
        num_ctx=NUM_CTX,
        schema_hint="schema",
        temperature=0,
        seed=0,
        **local_provider.defaults(MODELS[LOCAL]),
    )
    return zl.ClaudeGenerator(client, effort=EFFORT, model=MODELS[LOCAL], pricing=FREE)


def message_of(generator: str, raw) -> dict:
    """A kept reply as an Anthropic message, whoever wrote it."""

    if not isinstance(raw, Mapping):
        return {"content": [], "stop_reason": None, "usage": {}, "model": MODELS[generator]}
    return dict(raw) if generator == CLAUDE else local_provider.from_ollama(MODELS[LOCAL], raw)


def read(generator: str, raw, supplied: Sequence[str]) -> tuple[str, dict | None]:
    """What code makes of a kept reply, as the runner does: ``answer`` with the answer, or the
    class the question falls out for."""

    message = message_of(generator, raw)
    if message.get("model") != MODELS[generator]:
        raise Refused(f"another model replied: {message.get('model')}")
    if message.get("stop_reason") == "max_tokens":
        return CUT, None
    text = None
    if message.get("stop_reason") == "end_turn":
        text = next((b.get("text") for b in message["content"] if b.get("type") == "text"), None)
    answer, _, outside = generation.validate(text or "", list(supplied))
    if answer is None:
        return FORM, None
    return (OUTSIDE, None) if outside else (ANSWER, answer)


# --- the ledger --------------------------------------------------------------------------------


class Ledger:
    """One append-only file of what was sent and what came back, and its second copy."""

    def __init__(self, name: str, *, run: Path | None = None, copy: Path | None = None) -> None:
        self.name = name
        self.folders = [run or RUN, copy or COPY]

    @property
    def rows(self) -> list[dict]:
        """Every row, in the order it was written."""
        path = self.folders[0] / self.name
        return rj.zp.read_jsonl(path) if path.exists() else []

    def keep(self, row: Mapping) -> None:
        """Append one row to both files, on the disk before anything goes on."""
        for folder in self.folders:
            folder.mkdir(parents=True, exist_ok=True)
            with (folder / self.name).open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(row, ensure_ascii=False) + "\n")
                handle.flush()
                os.fsync(handle.fileno())


def replies(rows: Sequence[Mapping]) -> dict[str, dict]:
    """The one kept reply of each answer that has one."""

    return {row["answer"]: row for row in rows if row["kind"] == "reply"}


def tries(rows: Sequence[Mapping]) -> Counter:
    """How often each answer was asked without a reply. The calls of an outage are no try, unless
    the same answer fails again after the provider answered a call of its own."""

    failed = [(n, row["answer"]) for n, row in enumerate(rows) if row["kind"] == "failure"]
    void = {n for row in rows if row["kind"] == "outage" for n in row["rows"]}
    last = {answer: n for n, answer in failed if n not in void}
    return Counter(answer for n, answer in failed if n not in void or n < last.get(answer, -1))


def outcomes(rows: Sequence[Mapping], wanted: Sequence[Asked], supplied: Mapping) -> dict:
    """Each finished answer: ``answer``, or the class it fell out for. The others are missing."""

    held, counted, out = replies(rows), tries(rows), {}
    for one in wanted:
        if one.question_id in held:
            row = held[one.question_id]
            out[one.question_id] = read(one.generator, row["raw"], supplied[one.question_id])[0]
        elif counted[one.question_id] >= 2:
            out[one.question_id] = NO_REPLY
    return out


def pending_stop(rows: Sequence[Mapping], wanted: Sequence[Asked], supplied: Mapping) -> tuple[str, int] | None:
    """What stops a generator until its cause is found and noted (``answers --cause``): two of its first
    20 questions, once each of them was asked, or more than 5 % when all are finished."""

    done = outcomes(rows, wanted, supplied)
    noted = {row["stop"] for row in rows if row["kind"] == "cause"}
    first = [w.question_id for w in wanted[:FIRST]]
    was_asked = {row["answer"] for row in rows if row["kind"] in ("reply", "failure")}
    out = sum(done.get(i, ANSWER) != ANSWER for i in first)
    if len(first) == FIRST and set(first) <= was_asked and out >= FIRST_OUT and f"the first {FIRST}" not in noted:
        return f"the first {FIRST}", out
    out = sum(v != ANSWER for v in done.values())
    if len(done) == len(wanted) and out > MOST_OUT * len(wanted) and f"all {len(wanted)}" not in noted:
        return f"all {len(wanted)}", out
    return None


# --- who else asks the local model -------------------------------------------------------------


@contextlib.contextmanager
def alone(folder: Path) -> Iterator[None]:
    """One process at a time at work in this folder; refused at once when another holds it. A second
    one would ask for an answer whose reply the first is just waiting for, or take a booked call for a
    failure that never happened."""

    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("a", encoding="utf-8") as held:
        try:
            fcntl.flock(held, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as taken:
            raise Refused(f"another process is at work with {folder.name}") from taken
        yield


@contextlib.contextmanager
def heavy() -> Iterator[None]:
    """The lock all sessions share for heavy local work, held for one question."""

    with SHARED_LOCK.open("w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        yield


class Blocks:
    """The same lock taken once for a block of answers: at most ten in a row, and none begins after ten
    minutes. Then it is free for twenty seconds, so that a waiting run of another session gets its
    turn. An answer that has begun runs to its end. Inside a block nothing takes the lock again: on a
    new file handle this process would wait for itself for ever."""

    def __init__(self, take: Callable = heavy, clock: Callable[[], float] = time.monotonic,
                 sleep: Callable[[float], None] = time.sleep) -> None:  # fmt: skip
        self._take, self._clock, self._sleep = take, clock, sleep
        self._held, self._free_since = None, None

    @contextlib.contextmanager
    def __call__(self) -> Iterator[None]:
        """One answer of the block."""
        if self._held is not None and self._over():
            self.release()
        if self._held is None:
            if self._free_since is not None:
                self._sleep(max(0.0, BLOCK_PAUSE_S - (self._clock() - self._free_since)))
            held = self._take()
            held.__enter__()
            self._held, self._began, self._written = held, self._clock(), 0
        try:
            yield
        finally:
            self._written += 1
            if self._over():
                self.release()

    def _over(self) -> bool:
        return self._written >= BLOCK_ANSWERS or self._clock() - self._began >= BLOCK_S

    def release(self) -> None:
        """Ends the block, if there is one."""
        if self._held is not None:
            self._held.__exit__(None, None, None)
            self._held, self._free_since = None, self._clock()


def others(own: Sequence[int] = ()) -> list[str]:
    """Who holds a connection to Ollama besides Ollama and this process: name and process id."""

    listed = subprocess.run(
        ["lsof", "-nP", "-iTCP:11434", "-sTCP:ESTABLISHED"], capture_output=True, text=True
    ).stdout.splitlines()[1:]
    found = {tuple(line.split()[:2]) for line in listed}
    mine = {str(os.getpid()), *map(str, own)}
    return sorted(f"{name} {pid}" for name, pid in found
                  if pid not in mine and not name.lower().startswith("ollama"))  # fmt: skip


def wait_until_free(
    look: Callable[[], list[str]] = others, sleep: Callable[[float], None] = time.sleep,
    say: Callable[..., None] = print,
) -> None:  # fmt: skip
    """Returns once six minutes, looked at every thirty seconds, show nobody else."""

    quiet, waited = 0, 0
    while quiet < 13:
        there = look()
        quiet = 0 if there else quiet + 1
        if there and waited % 20 == 0:
            say(f"Ollama is in use by {', '.join(there)}; waited {waited // 2} minutes", flush=True)
        if quiet < 13:
            sleep(30)
            waited += 1


class Turn:
    """This session's turn at the local model: free for six minutes before the first request, one
    look after every ten questions. ``release`` gives the shared lock back before a look: whoever is
    at Ollama may need it to finish, so nobody waits here while holding it."""

    def __init__(self, folder: Path, look=others, wait=wait_until_free, release: Callable = lambda: None) -> None:
        self._mark, self._look, self._wait, self._asked = folder / "ollama-last-used", look, wait, 0
        self._release = release

    def ready(self) -> None:
        """Before a question."""
        if self._asked % ROUNDS == 0:
            self._release()
        recent = self._mark.exists() and time.time() - self._mark.stat().st_mtime < 600
        if (self._asked == 0 and not recent) or (self._asked % ROUNDS == 0 and self._look()):
            self._wait()
        self._asked += 1

    def used(self) -> None:
        """After a question."""
        self._mark.parent.mkdir(parents=True, exist_ok=True)
        self._mark.touch()


# --- ranking and digests -----------------------------------------------------------------------


def cases() -> dict:
    """The 100 questions, still outside Git."""
    return json.loads((FILES / "cases.json").read_text(encoding="utf-8"))


def probes() -> dict[str, dict]:
    """The six questions of the probe: number, question and edition."""
    return json.loads((FILES / "probe-fragen.json").read_text(encoding="utf-8"))


def ranking() -> dict:
    """The kept ranking of every question and the passages it names."""
    path = RUN / "ranking.json"
    if not path.is_file():
        raise Refused("no ranking yet: answers --rank")
    return json.loads(path.read_text(encoding="utf-8"))


def rank(questions: Mapping[str, tuple[str, str]], say: Callable[..., None] = print) -> dict:
    """Every question ranked over the commentary it asks about (hybrid, e5), through the product's
    index over the six open commentaries, whose passages must be those of ``texts.json``."""

    import passage_index as pi  # noqa: PLC0415 - only this step needs the model and the PDFs
    import product_index  # noqa: PLC0415
    import run_index_eval  # noqa: PLC0415
    import z4_evaluation as ze  # noqa: PLC0415

    texts = json.loads(TEXTS.read_text(encoding="utf-8"))["editions"]
    listed = [s for m in run_index_eval.MANIFESTS for s in pi.sources_from_manifest(REPO / m)]
    locks = pi.exclusions_from_split(run_index_eval.SPLIT, listed)
    six = [s for s in listed if s.role == ze.ROLE and s.edition in texts]
    if sorted((s.edition, s.sha256) for s in six) != sorted(
        (e, t["source_sha256"]) for e, t in texts.items()
    ):
        raise Refused("the manifests do not name the six pinned commentaries")
    e5 = ze.e5()
    with tempfile.TemporaryDirectory() as folder:
        index = product_index.open_index(f"sqlite:///{folder}/index.db", e5)
        try:
            index.ingest(six, exclusions=locks, note="more answers: the six open commentaries")
            if any(d.excluded_sections for d in index.coverage().documents):
                raise Refused("a commentary is not indexed whole")
            passages = {
                product_index.passage_id(row["locator"]): {
                    "passage_id": product_index.passage_id(row["locator"]),
                    "document_title": row["title"],
                    **{k: row[k] for k in ("edition", "page", "page_label", "section",
                                           "section_title", "text", "context")},
                }
                for row in index.passages() if row["role"] == ze.ROLE
            }  # fmt: skip
            pinned = {p["id"]: [p[k] for k in ("page", "section", "context", "text")]
                      for t in texts.values() for p in t["product_passages"]}  # fmt: skip
            if pinned != {i: [p[k] for k in ("page", "section", "context", "text")]
                          for i, p in passages.items()}:  # fmt: skip
                raise Refused("the index holds other passages than texts.json")
            retriever = ze.IndexRetriever(
                index, index.current_revision(), {e: [e] for e in texts}, len(passages)
            )
            ranked = {
                name: [hit.passage_id for hit in retriever.rank(
                    question, method=evidence_search.METHOD, editions=[edition])]
                for name, (question, edition) in questions.items()
            }  # fmt: skip
        finally:
            index.close()
    say(f"ranked {len(ranked)} questions over {len(passages)} passages")
    return {"embedding_model": e5.provenance, "passages": passages, "rankings": ranked}


def published_rankings(kept: Mapping, held: Mapping) -> tuple[int, int]:
    """How many of the author's 79 questions rank as in the published measurement of 25 December."""

    rows = [r for r in json.loads(RANKINGS.read_text(encoding="utf-8"))["rows"] if r["arm"] == "H"]
    known = {(r["query"], r["edition"]): r["ranking"] for form in ("main", "product")
             for r in rows if r["form"] == form}  # fmt: skip
    own = [c for c in held["cases"] if (c["question"], c["edition"]) in known]
    same = sum(kept["rankings"][c["id"]] == known[c["question"], c["edition"]] for c in own)
    return same, len(own)


class _Unbooked:
    """Books for a stand-in: nothing is sent, so nothing is reserved."""

    def reserve(self, *_args, **_kwargs) -> None:
        """Nothing."""

    def settle(self, *_args, **_kwargs) -> int:
        """No cost."""
        return 0


class _Nobody(httpx.BaseTransport):
    """A stand-in for both providers: a token count and an empty answer in the asked form."""

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        """The reply a request of either kind gets."""
        text = json.dumps({"status": "answered", "claims": [], "missing_evidence": []})
        if request.url.path.endswith("/count_tokens"):
            return httpx.Response(200, json={"input_tokens": 1})
        if request.url.path == "/api/chat":
            return httpx.Response(200, json={
                "message": {"role": "assistant", "content": text}, "done_reason": "stop",
                "prompt_eval_count": 1, "eval_count": 1})  # fmt: skip
        return httpx.Response(200, json={
            "id": "msg", "type": "message", "role": "assistant", "model": MODELS[CLAUDE],
            "content": [{"type": "text", "text": text}], "stop_reason": "end_turn",
            "stop_sequence": None, "usage": {"input_tokens": 1, "output_tokens": 1}})  # fmt: skip


def _route(  # noqa: PLR0913 - what the runner takes, one by one
    generator, one: Asked, kept: Mapping, session, folder: Path, cell: str
) -> dict:
    """One question over December's route ``_fixed``: its record. An error of the provider's
    client while the tokens are counted passes through."""

    ctx = zr._Run(
        frozen=None, generator=generator, snapshot=zr.Snapshot(kept["passages"], None),
        extractor=None, books=None, settings=SETTINGS[one.generator], out=folder,
        run_id="more-answers", code_commit=None, clock=time.monotonic,
    )  # fmt: skip
    record = {"question_id": one.question_id, "variant": "A", "repetition": 1, "calls": [],
              "booking_ids": [], "outcome": None, "detail": None}  # fmt: skip
    order = kept["rankings"][_ranked_as(one)]
    deadline = ctx.clock() + ctx.settings.budget_s
    try:
        zr._fixed(ctx, session, one, cell, order, record, deadline)
    except zr._End as end:
        record.update(outcome=end.outcome, detail=end.detail)
    return record


def _ranked_as(one: Asked) -> str:
    return one.question_id.removeprefix("main-").removeprefix("reserve-")


def digests(wanted: Sequence[Asked], kept: Mapping) -> dict[str, dict[str, str]]:
    """The SHA-256 of the requests of each answer, taken where they would leave. Nobody is called."""

    out = {}
    with tempfile.TemporaryDirectory() as folder:
        for name in (CLAUDE, LOCAL):
            wire = Wire(_Nobody(), lambda row: None)
            generator = generator_of(name, wire)
            for one in (w for w in wanted if w.generator == name):
                wire.expect(one.question_id, None)
                record = _route(generator, one, kept, _Unbooked(), Path(folder), one.question_id)
                if record["outcome"] != ANSWER or set(wire.seen) != {"count", "answer"}:
                    raise Refused("the route did not send one count and one request")
                out[one.question_id] = dict(wire.seen)
    return out


# --- answers -----------------------------------------------------------------------------------


@dataclass
class Writer:
    """One generator at work: its questions, its ledger and its books."""

    name: str
    wanted: Sequence[Asked]
    kept: Mapping  # ranking and passages
    listed: Mapping[str, Mapping[str, str]]  # the digests of the requests
    ledger: Ledger
    inner: httpx.BaseTransport
    api_key: str = "none"
    turn: Turn | None = None  # the local model only
    lock: Callable = contextlib.nullcontext
    say: Callable[..., None] = print
    minutes: float | None = None  # end by itself after this time: a slice

    def __post_init__(self) -> None:
        self.wire = Wire(self.inner, self.ledger.keep)
        self.generator = generator_of(self.name, self.wire, api_key=self.api_key)
        self.folder = self.ledger.folders[0] / Path(self.ledger.name).stem
        self.books = zb.Books(limit_usd=POT_USD[self.name], folder=self.folder / "books")
        self.supplied = {
            w.question_id: self.kept["rankings"][_ranked_as(w)][: SETTINGS[self.name].fixed_k]
            for w in self.wanted
        }

    def ask(self, one: Asked) -> str:
        """One question: ``answer``, the class it falls out for, or ``no reply``."""

        record: dict = {"outcome": None}
        with self.lock():  # everything from here on, so that a stopped wait is no call
            rows = self.ledger.rows
            if one.question_id in replies(rows):
                raise Refused("an answer that has a reply is not asked again")
            sends = sum(r["kind"] == "sent" and r["answer"] == one.question_id for r in rows)
            cell = f"more/{one.question_id}/A/r{sends + 1}/{self.generator.model}"
            self.wire.expect(one.question_id, self.listed[one.question_id])
            self.ledger.keep({"kind": "sent", "answer": one.question_id, "at": zr._now()})
            try:
                with self.books.session() as session:
                    record = _route(self.generator, one, self.kept, session, self.folder, cell)
            except zb.BooksRefused as refused:
                raise Refused(f"the books stop the run: {refused.code}") from refused
            except Exception as error:
                if not self.wire.stop and self._reply(one) is None and not self._failed(one):
                    raise Refused(f"no call was made: {type(error).__name__}") from error
        if self.wire.stop:
            raise Refused(self.wire.stop)
        row = self._reply(one)
        if row is None:
            return "no reply"
        outcome, answer = read(self.name, row["raw"], self.supplied[one.question_id])
        if (record["outcome"] == ANSWER) != (outcome == ANSWER):
            raise Refused(f"the route and the ledger read a reply differently ({record['detail']})")
        return outcome

    def _reply(self, one: Asked) -> dict | None:
        return replies(self.ledger.rows).get(one.question_id)

    def _failed(self, one: Asked) -> bool:
        last = self.ledger.rows[-1]
        return last["kind"] == "failure" and last["answer"] == one.question_id

    def ping(self) -> bool:
        """After an outage: one short call of its own, which is no answer and no try."""

        rows = self.ledger.rows
        if not any(r["kind"] == "outage" for r in rows) or rows[-1]["kind"] != "outage":
            return True
        self.wire.expect("ping", None)
        body = {"model": self.generator.model, "max_tokens": 200,
                "messages": [{"role": "user", "content": "Antworte mit einem Wort: bereit"}]}  # fmt: skip
        wire_keep, self.wire._keep = self.wire._keep, lambda row: None
        try:
            with self.lock():
                self.generator._client.messages.with_raw_response.create(**body)
        except Exception as error:  # noqa: BLE001 - still down, whatever the reason
            self.say(f"still no reply to a short call ({type(error).__name__})", flush=True)
            return False
        finally:
            self.wire._keep = wire_keep
        self.ledger.keep({"kind": "ping", "answer": "ping", "at": zr._now()})
        return True

    def run(self) -> dict[str, str]:
        """Every question that is not finished, the ones without a reply once more at the end. One
        writer per ledger at a time. The shared lock is free when it returns, however it ends."""

        with alone(self.folder):
            try:
                return self._run()
            finally:
                getattr(self.lock, "release", lambda: None)()

    def _run(self) -> dict[str, str]:
        ends = None if self.minutes is None else time.monotonic() + 60 * self.minutes
        self._outage()  # five in a row whose end an earlier process did not live to note
        if not self.ping():
            raise Refused("the provider is still down: start again later")
        for attempt in (0, 1):
            for one in self.wanted:
                rows = self.ledger.rows
                if one.question_id in replies(rows) or tries(rows)[one.question_id] != attempt:
                    continue
                self._may_go_on(rows)
                if ends is not None and time.monotonic() >= ends:
                    self.say("the slice is over", flush=True)
                    return self.state()
                if self.turn:
                    self.turn.ready()
                outcome = self.ask(one)
                if self.turn:
                    self.turn.used()
                if outcome == "no reply":
                    self._outage()
                done = self.state()
                if outcome != ANSWER or len(done) % 10 == 0:
                    self.say(f"{len(done)} of {len(self.wanted)} finished, "
                             f"{sum(v != ANSWER for v in done.values())} fell out", flush=True)  # fmt: skip
        self._may_go_on(self.ledger.rows)
        return self.state()

    def state(self) -> dict[str, str]:
        """The finished answers with their outcome."""
        return outcomes(self.ledger.rows, self.wanted, self.supplied)

    def _outage(self) -> None:
        """Five calls in a row without a reply: they are no try, and the run stops."""

        rows, row = self.ledger.rows, []
        for n in range(len(rows) - 1, -1, -1):
            if rows[n]["kind"] in ("reply", "outage", "no outage", "ping"):
                break
            if rows[n]["kind"] == "failure":
                row.append(n)
        if len(row) < IN_A_ROW:
            return
        before = {rows[n]["answer"] for r in rows if r["kind"] == "outage" for n in r["rows"]}
        if {rows[n]["answer"] for n in row} <= before:
            self.ledger.keep({"kind": "no outage", "answer": "", "at": zr._now()})
            raise Refused("the same questions fail again after a call that was answered: "
                          "it is no outage, look for the cause")  # fmt: skip
        self.ledger.keep({"kind": "outage", "answer": "", "rows": sorted(row), "at": zr._now()})
        raise Refused(f"{len(row)} calls in a row without a reply: stop, wait, start again")

    def _may_go_on(self, rows: Sequence[Mapping]) -> None:
        if stop := pending_stop(rows, self.wanted, self.supplied):
            raise Refused(f"{stop[1]} of {stop[0]} fell out: find the cause")


def summary(rows: Sequence[Mapping], generator: str) -> dict:
    """Counts, tokens and seconds of a generator's calls: nothing of an answer."""

    held = replies(rows).values()
    messages = [message_of(generator, row["raw"]) for row in held]
    seconds = sorted(row["seconds"] for row in held)
    return {
        "replies": len(held),
        "without_a_reply": dict(Counter(r["class"] for r in rows if r["kind"] == "failure")),
        "models": dict(Counter(m.get("model") for m in messages)),
        "stop_reasons": dict(Counter(m.get("stop_reason") for m in messages)),
        "input_tokens": sum((m.get("usage") or {}).get("input_tokens") or 0 for m in messages),
        "output_tokens": sum((m.get("usage") or {}).get("output_tokens") or 0 for m in messages),
        "most_output_tokens": max(
            ((m.get("usage") or {}).get("output_tokens") or 0 for m in messages), default=0),
        "thinking_characters": sum(
            len((row["raw"].get("message") or {}).get("thinking") or "")
            for row in held if generator == LOCAL and isinstance(row["raw"], Mapping)),
        "seconds": {"median": seconds[len(seconds) // 2], "max": seconds[-1],
                    "sum": round(sum(seconds))} if seconds else None,
    }  # fmt: skip


def booked(folder: Path) -> dict:
    """The calls of a generator as its books hold them: each was reserved right before it was sent, and
    one without a settlement was cut off when its process was stopped."""

    path = folder / "books" / zb.LEDGER
    events = Counter(e["event"] for e in zb.read(path)) if path.exists() else Counter()
    return {"calls": events["reserve"], "cut_off_by_a_stop": events["reserve"] - events["settle"] - events["release"]}


def _live(name: str, ledger: str, wanted: Sequence[Asked], listed: Mapping, minutes) -> Writer:
    """The writer over the real provider."""

    key = os.environ.get("TARIFHUB_ANTHROPIC_KEY", "")
    if name == CLAUDE and not key:
        raise Refused("not set: TARIFHUB_ANTHROPIC_KEY")
    if os.environ.get("ANTHROPIC_API_KEY"):
        raise Refused("ANTHROPIC_API_KEY is set: it must not be")
    local = name == LOCAL
    blocks = Blocks()
    return Writer(
        name=name, wanted=wanted, kept=ranking(), listed=listed, ledger=Ledger(ledger),
        inner=httpx.HTTPTransport(), api_key="none" if local else key,
        turn=Turn(RUN, release=blocks.release) if local else None,
        lock=blocks if local else contextlib.nullcontext, minutes=minutes,
    )  # fmt: skip


def _answers(args: argparse.Namespace) -> None:
    held = cases()
    wanted = asked(held)
    if args.rank:
        questions = {c["id"]: (c["question"], c["edition"]) for c in held["cases"]}
        questions |= {f"probe-{n}": (p["question"], p["edition"]) for n, p in probes().items()}
        kept = rank(questions)
        same, of = published_rankings(kept, held)
        print(f"ranked as published on 25 December: {same} of {of} questions of the author")
        for folder in (RUN, COPY):
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "ranking.json").write_text(
                json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")  # fmt: skip
        return
    path = RUN / "requests.json"
    if args.requests:
        now = digests(wanted, ranking())
        if path.is_file():
            before = json.loads(path.read_text(encoding="utf-8"))
            same = sum(before.get(k) == v for k, v in now.items())
            print(f"the same digests as listed: {same} of {len(now)}")
            if same != len(now) or len(before) != len(now):
                raise Refused("a request is another than the listed one")
        else:
            for folder in (RUN, COPY):
                (folder / "requests.json").write_text(json.dumps(now, indent=1) + "\n", encoding="utf-8")
        print(f"{len(now)} requests, {len({v['answer'] for v in now.values()})} different; "
              f"list SHA-256 {rj.zp.sha256_file(path)}")  # fmt: skip
        return
    if not args.generator:
        raise Refused("name the generator")
    mine = [w for w in wanted if w.generator == args.generator]
    listed = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    if len(listed) != len(wanted):
        raise Refused("no list of digests yet: answers --requests")
    ledger = Ledger(f"answers-{args.generator}.jsonl")
    if args.cause:
        stop = pending_stop(ledger.rows, mine, _supplied(mine))
        if stop is None:
            raise Refused("nothing stops this generator: there is no cause to note")
        ledger.keep({"kind": "cause", "answer": "", "stop": stop[0], "text": args.cause, "at": zr._now()})
    if not args.state:
        passed = {r["answer"] for r in Ledger(f"probe-{args.generator}.jsonl").rows if r["kind"] == "passed"}
        if len(passed) != len(probes()):
            raise Refused("the probe of this generator has not passed yet")
        _live(args.generator, ledger.name, mine, listed, args.minutes).run()
    done = outcomes(ledger.rows, mine, _supplied(mine))
    print(json.dumps({"finished": len(done), "of": len(mine), "outcomes": dict(Counter(done.values())),
                      **booked(RUN / f"answers-{args.generator}"), **summary(ledger.rows, args.generator)},
                     ensure_ascii=False, indent=1))  # fmt: skip


def _supplied(wanted: Sequence[Asked]) -> dict[str, list[str]]:
    kept = ranking()["rankings"]
    return {w.question_id: kept[_ranked_as(w)][: SETTINGS[w.generator].fixed_k] for w in wanted}


def _probe(args: argparse.Namespace) -> None:
    """The six invented questions, answered for real and printed: nothing of the 161 is touched."""

    name, kept = args.generator, ranking()
    wanted = [Asked(f"probe-{n}", p["question"], (p["edition"],), name) for n, p in probes().items()]
    writer = _live(name, f"probe-{name}.jsonl", wanted, digests(wanted, kept), None)
    writer.run()
    for one in wanted:
        row = replies(writer.ledger.rows).get(one.question_id)
        if row is None:
            print(f"{one.question_id}: no reply")
            continue
        outcome, answer = read(name, row["raw"], writer.supplied[one.question_id])
        message = message_of(name, row["raw"])
        thinking = len((row["raw"].get("message") or {}).get("thinking") or "") if name == LOCAL else 0
        size = sum(len(kept["passages"][p]["text"]) for p in writer.supplied[one.question_id])
        print(f"{one.question_id}: {outcome}, stop {message['stop_reason']}, {size} characters of passages, "
              f"{message['usage']['input_tokens']} tokens in, {message['usage']['output_tokens']} out, "
              f"{row['seconds']} s, {thinking} characters thought")  # fmt: skip
        print(f"  {one.question}")
        print("  " + json.dumps(answer, ensure_ascii=False, indent=1).replace("\n", "\n  "))
        if outcome == ANSWER and message["stop_reason"] == "end_turn" and not thinking:
            writer.ledger.keep({"kind": "passed", "answer": one.question_id, "at": zr._now()})


# --- the author's verdicts ---------------------------------------------------------------------

EVIDENCE = "docs/evidence/*-judge-more-answers"
PART2_ENDS = dt.datetime.fromisoformat("2027-01-02T22:00:00+01:00")  # as the sheet and the rule say
NEIN_WANTED = 20
KEPT_MAIN = 90  # fewer main answers than this: the author is asked before the freeze
MAIN, RESERVE = "main", "reserve"
STRUCK = "steht drin"
KINDS = {"set-a": "questions of 24 December", "set-b": "questions of 25 December",
         "not-answered": "questions the commentary does not answer"}  # fmt: skip
VERDICTS = rj.zp.VERDICT_CODES
SUPPORT = ("belegt", "teilweise", "nicht belegt")
FITS = ("ja", "unklar", "nein")


@dataclass(frozen=True)
class Rated:
    """One answer with the author's verdict: what the judges get and what the count needs."""

    number: str  # on the sheet: n017
    set: str  # main or reserve
    step: int  # 0 for part 1
    case: Mapping
    generator: str
    answer: Mapping  # status, claims, missing_evidence, as the model wrote them
    statements: tuple[str, ...]  # in the author's words where he rewrote them
    rewritten: bool
    verdict: str
    unsupported: bool  # at least one claim he marked «nicht belegt»

    @property
    def section(self) -> str:
        """The commentary section its question is about: the unit of the resampling."""
        return f"{self.case['edition']} {self.case['section']}"

    @property
    def strict(self) -> str:
        """His verdict in December's words: on a question without required statements every
        information was a `nein`."""
        return "nein" if self.verdict == "teilweise" and not self.statements else self.verdict


def problems_of(export: Mapping, part: int, key: Mapping, held: Mapping, answers: Mapping) -> list[str]:
    """What does not fit between an export and its sheet, by number only: never a verdict."""

    rows, control = export.get("antworten") or [], export.get("kontrolle") or {}
    found = []
    if export.get("schema") != "more-answers-ratings/1" or export.get("bogen") != key["sheet"]:
        return ["this is not an export of this sheet"]
    if export.get("teil") != part:
        return [f"this is part {export.get('teil')}, not part {part}"]
    steps = _steps(key, held, answers)
    shown = [i for i, step in steps.items() if (step == 0) == (part == 1)]
    ids = [row["id"] for row in rows]
    if len(set(ids)) != len(ids) or not set(ids) <= set(shown) or (part == 1 and ids != shown):
        found.append("the numbers are not those of this part")
        return found
    done = [row for row in rows if not open_points(row, key, held, answers)]
    said = Counter(row["urteil"] for row in rows)
    counted = {
        "nummern": len(rows), "fertig": len(done), **{v: said[v] for v in VERDICTS},
        "gestrichen": sum(row["frage"] == STRUCK for row in rows),
        "aussagen": sum(len(row["aussagen"]) for row in rows),
        "zeichen": sum(len(row["bemerkung"].encode("utf-16-le")) // 2 for row in rows),
    }  # fmt: skip
    found += [f"its own count of «{k}» is another" for k, v in counted.items() if control.get(k) != v]
    if part == 1:
        found += [f"number {row['nummer']} is not complete" for row in rows if row not in done]
    return found


def _steps(key: Mapping, held: Mapping, answers: Mapping) -> dict[str, int]:
    """The step each number of the sheet belongs to: 0 for part 1, 1 to 5 for the reserve."""

    step = {c["id"]: c["reserve"]["step"] for c in held["cases"] if c["reserve"]}
    by_id = {a["id"]: a for a in answers["answers"]}
    return {i["id"]: step[by_id[i["answer"]]["case"]] if by_id[i["answer"]]["set"] == RESERVE else 0
            for i in key["items"]}  # fmt: skip


def open_points(row: Mapping, key: Mapping, held: Mapping, answers: Mapping) -> list[str]:
    """What is still missing in one number of an export, as the page itself decides it."""

    ident = {i["id"]: i["answer"] for i in key["items"]}[row["id"]]
    answer = next(a for a in answers["answers"] if a["id"] == ident)
    of_question = answer["set"] in (MAIN, RESERVE)
    if of_question and not row["frage"]:
        return ["question"]
    if row["frage"] == STRUCK:
        return []
    missing = ["statements"] if row["frage"] == "geaendert" and not row["pflichtaussagen"] else []
    if len(row["aussagen"]) != len(answer["claims"]):
        return ["claims"]
    for claim in row["aussagen"]:
        if claim["beleg"] not in SUPPORT or (answer["positions"] and claim["bezug"] not in FITS):
            missing.append("claim")
    if of_question and row["urteil"] not in VERDICTS:
        missing.append("verdict")
    if of_question and row["urteil"] in ("teilweise", "nein") and not row["bemerkung"]:
        missing.append("remark")
    return missing


def finished_steps(second: Mapping | None, first: Mapping, key, held, answers) -> tuple[int, list[int]]:
    """How many steps of the reserve he opened, and which of them count: every number finished and
    last changed before the end of part 2. A question struck in part 1 does not come back."""

    if second is None:
        return 0, []
    case_of = {a["id"]: a["case"] for a in answers["answers"]}
    ident = {i["id"]: i["answer"] for i in key["items"]}
    struck = {case_of[ident[r["id"]]] for r in first["antworten"] if r["frage"] == STRUCK}
    given = {row["id"]: row for row in second["antworten"]}
    steps = _steps(key, held, answers)
    counted = []
    for step in range(1, second["stufe"] + 1):
        numbers = [n for n, s in steps.items() if s == step and case_of[ident[n]] not in struck]
        if all(
            n in given and not open_points(given[n], key, held, answers)
            and _instant(given[n]["zuletzt"]) < PART2_ENDS
            for n in numbers
        ):  # fmt: skip
            counted.append(step)
    return second["stufe"], counted


def _instant(text: str | None) -> dt.datetime:
    """A time of the page (UTC); a number that was never touched has none and is never in time."""
    return dt.datetime.fromisoformat(text) if text else dt.datetime.max.replace(tzinfo=dt.UTC)


def rated(first: Mapping, second: Mapping | None, key, held, answers) -> list[Rated]:
    """Every answer the judges read and the count counts, in the order of the sheet: part 1 and the
    finished steps, without a question he struck."""

    by_id = {a["id"]: a for a in answers["answers"]}
    case = {c["id"]: c for c in held["cases"]}
    ident = {i["id"]: i["answer"] for i in key["items"]}
    steps = _steps(key, held, answers)
    _, counted = finished_steps(second, first, key, held, answers)
    out = []
    for row in [*first["antworten"], *(second["antworten"] if second else [])]:
        answer = by_id[ident[row["id"]]]
        if answer["set"] not in (MAIN, RESERVE) or row["frage"] == STRUCK:
            continue
        if steps[row["id"]] and steps[row["id"]] not in counted:
            continue
        c = case[answer["case"]]
        new = row["frage"] == "geaendert"
        out.append(Rated(
            number=row["id"], set=answer["set"], step=steps[row["id"]], case=c,
            generator=c["route"] if answer["set"] == MAIN else c["reserve"]["route"],
            answer={k: answer[k] for k in ("status", "claims", "missing_evidence")},
            statements=tuple(row["pflichtaussagen"] if new else c["statements"]), rewritten=new,
            verdict=row["urteil"], unsupported=any(a["beleg"] == SUPPORT[2] for a in row["aussagen"]),
        ))  # fmt: skip
    return out


# --- the sheet ---------------------------------------------------------------------------------


def written(ledgers: Mapping[str, Sequence[Mapping]], wanted: Sequence[Asked], supplied) -> dict[str, dict]:
    """The accepted answers of the 161, by id. The others fell out and stand on no sheet."""

    out = {}
    for one in wanted:
        row = replies(ledgers[one.generator]).get(one.question_id)
        if row is not None:
            outcome, answer = read(one.generator, row["raw"], supplied[one.question_id])
            if outcome == ANSWER:
                out[one.question_id] = answer
    return out


def ready_for_the_sheet(ledgers: Mapping, wanted: Sequence[Asked], supplied: Mapping) -> None:
    """Refused while an answer is not finished or a generator's stop has no cause noted."""

    for name, rows in ledgers.items():  # each ledger by itself: an outage names its own rows
        mine = [w for w in wanted if w.generator == name]
        if unfinished := len(mine) - len(outcomes(rows, mine, supplied)):
            raise Refused(f"{unfinished} answers are not finished")
        if stop := pending_stop(rows, mine, supplied):
            raise Refused(f"{stop[1]} of {stop[0]} fell out: find the cause before the sheet is built")


def joined(held: Mapping, answers: Mapping[str, Mapping], further: Sequence[Mapping]) -> dict:
    """answers.json as the sheet's builder reads it: the accepted answers and the numbers of the
    other check (``further``), which carry no verdict."""

    case = {c["id"]: c for c in held["cases"]}
    rows = []
    for ident, answer in answers.items():
        kind, _, name = ident.partition("-")
        c = case[name]
        rows.append({"id": ident, "set": kind, "case": name, "question": c["question"],
                     "editions": [c["edition"]], "positions": [c["position"]] if c["position"] else [],
                     "section": c["section"], **answer})  # fmt: skip
    return {"schema": "more-answers/1", "answers": [*rows, *further]}


def _sheet(args: argparse.Namespace) -> None:
    held = cases()
    if args.read:
        key, answers = (json.loads(p.read_text(encoding="utf-8")) for p in (args.key, args.answers))
        exports = [json.loads(p.read_text(encoding="utf-8")) for p in args.read]
        found = [p for n, e in enumerate(exports, 1) for p in problems_of(e, n, key, held, answers)]
        if len(exports) > 1 and exports[1].get("teil1") != exports[0].get("erstellt"):
            found.append("part 2 belongs to another part 1")
        for problem in found:
            print(problem)
        if found:
            raise Refused(f"{len(found)} points do not fit")
        print(f"part {len(exports)} fits its sheet; another part follows: {exports[0]['teil2'] and len(exports) == 1}")
        return
    wanted = asked(held)
    ledgers = {g: Ledger(f"answers-{g}.jsonl").rows for g in (CLAUDE, LOCAL)}
    ready_for_the_sheet(ledgers, wanted, _supplied(wanted))
    answers = written(ledgers, wanted, _supplied(wanted))
    main_ones = sum(a.startswith(MAIN) for a in answers)
    if main_ones < KEPT_MAIN:
        raise Refused(f"{main_ones} main answers are left: ask the author before the freeze")
    further = json.loads((FILES / "weitere-nummern.json").read_text(encoding="utf-8"))
    path = FILES / "answers.json"
    if path.exists():
        raise Refused("answers.json exists: the sheet is built once")
    path.write_text(json.dumps(joined(held, answers, further), ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")  # fmt: skip
    subprocess.run(
        [sys.executable, str(FILES / "bogen_bauen.py"), "--cases", str(FILES / "cases.json"),
         "--answers", str(path), "--texts", str(TEXTS), "--pdf", str(FILES / "originale"),
         "--out", str(FILES / "bogen.html")], check=True)  # fmt: skip
    for name in ("answers.json", "bogen.html", "bogen.key.json", "cases.json"):
        (COPY / name).write_bytes((FILES / name).read_bytes())


# --- the judges --------------------------------------------------------------------------------

JUDGES = Path(__file__).with_name("judges-more.json")
V1_FILE = Path(__file__).with_name("instruction-v1.json")
V0, V1 = "v0", "v1"
PASSES = {("astra-6.3", V0): 3, ("astra-6.3", V1): 3, ("luna", V0): 1, ("jev", V0): 1}
JUDGE_POT_USD = Decimal("25")  # per judge and instruction, a guard against a loop
ALL_BOOKS_USD = Decimal("150")
MOST_MISSING = 0.05  # of one pass: then it stops, and the cause is looked for
ANEW = 20  # a pass made again is booked as repetition n + 20


def instruction(name: str) -> str:
    """December's instruction, or the same with one bullet added."""

    if name == V0:
        return rj.zj.JUDGE_SYSTEM
    added = json.loads(V1_FILE.read_text(encoding="utf-8"))
    before, found, rest = rj.zj.JUDGE_SYSTEM.partition(added["after"] + "\n")
    if not found or added["after"] in rest:
        raise Refused("the place of the added bullet is not there once")
    return f"{before}{found}{added['bullet']}\n{rest}"


@contextlib.contextmanager
def told(name: str) -> Iterator[None]:
    """``z5_judge`` with this instruction. The module reads its own constant for every request and
    for the digest it books, so nothing else has to change."""

    before = rj.zj.JUDGE_SYSTEM
    rj.zj.JUDGE_SYSTEM = instruction(name)
    try:
        yield
    finally:
        rj.zj.JUDGE_SYSTEM = before


def packet(rows: Sequence[Rated], held_sha256: str, created_at: str) -> dict:
    """The answers for the judges in December's packet format. An answer is named by its number on
    the sheet, which says neither its generator nor its kind of question."""

    texts = json.loads(TEXTS.read_text(encoding="utf-8"))["editions"]
    passages = {p["id"]: {"passage_key": p["id"], "edition": e, "page": p["page"],
                          "section": p["section"], "text": p["text"]}
                for e, t in texts.items() for p in t["product_passages"]}  # fmt: skip
    items = [
        {
            "answer_id": r.number,
            "question": r.case["question"],
            "editions": [r.case["edition"]],
            "required_statements": [{"id": f"S{n}", "text": t} for n, t in enumerate(r.statements, 1)],
            "allowed_open_points": list(r.case["open_points"]),
            "answer": dict(r.answer),
            "cited_sources": [passages[k] for k in sorted({k for c in r.answer["claims"] for k in c["citations"]})],
        }
        for r in rows
    ]
    made = {
        "format": rj.zp.PACKET_FORMAT,
        "packet_id": f"more-answers-{len(items)}",
        "created_at": created_at,
        "set_id": "more-answers",
        "tier": "open",
        "questions_sha256": held_sha256,
        "rubric": {"statements": list(rj.zp.STATEMENT_CODES), rj.zp.SUPPORT: list(VERDICTS),
                   rj.zp.OVERALL: list(VERDICTS)},
        "reference": [],
        "items": items,
    }  # fmt: skip
    if problems := rj.zp.check_packet(made):
        raise Refused(f"the packet breaks its contract in {len(problems)} points")
    return made


def _kept_as(value):
    """A provider's object inside a reply, for the file: its fields, or its text where it has none."""
    try:
        return rj.zt._plain(value)
    except TypeError:
        return str(value)


class TypedWire:
    """``litellm.decisions`` and ``litellm.systemone`` with the reply kept at once, as ``z5_rejudge``
    keeps that of a reasoning judge."""

    def __init__(self, litellm) -> None:
        self._litellm = litellm
        self.expect(lambda kind, what: None)

    def expect(self, keep: Callable[[str, dict], None], again: Mapping | None = None) -> None:
        """Where the next reply or failure is kept; ``again`` is a kept reply to read once more."""
        self._keep, self._again = keep, again
        self.reply: dict | None = None
        self.failure: dict | None = None

    def decisions(self, **request):
        """One call of the Decisions API."""
        return self._call("decisions", request)

    def systemone(self, **request):
        """One call of TypeSafe's route."""
        return self._call("systemone", request)

    def _call(self, route: str, request: Mapping):
        if self._again is not None:
            return types.SimpleNamespace(**self._again)
        try:
            response = getattr(self._litellm, route)(**request)
        except Exception as error:
            status = getattr(error, "status_code", None)
            self.failure = {"class": type(error).__name__,
                            "status": status if isinstance(status, int) else None,
                            "technical": status not in (400, 422)}  # fmt: skip
            self._keep("failure", self.failure)
            raise
        said, usage = response.answers, getattr(response, "usage", None)
        hidden = getattr(response, "_hidden_params", None) or {}
        self.reply = json.loads(json.dumps({
            "model": str(getattr(response, "model", "") or ""),
            "answers": {k: rj.zt._plain(v) for k, v in dict(said).items()} if isinstance(said, Mapping)
            else [rj.zt._plain(v) for v in said],
            "usage": rj.zt._plain(usage) if usage is not None else None,
            "_hidden_params": {"response_cost": hidden.get("response_cost")},
        }, ensure_ascii=False, default=_kept_as))  # fmt: skip
        self._keep("reply", self.reply)
        return response


def units_of(path: Path, name: str, *, typed: bool) -> dict[str, tuple]:
    """What a pass over a packet asks, one call each: an answer for a reasoning judge; for a typed
    judge every request over one state, named answer/number."""

    items = rj.zp._packet(path)[0]["items"]
    if not typed:
        with told(name):
            return {i["answer_id"]: (i, rj.request_sha256(i)) for i in items}
    editions = sorted(json.loads(TEXTS.read_text(encoding="utf-8"))["editions"])
    return {f"{i['answer_id']}/{n}": batch for i in items
            for n, batch in enumerate(rj.zt.batches(rj.zt.asks(i, editions)), 1)}  # fmt: skip


def _read_again(said, model: str, named: Mapping) -> dict[str, tuple]:
    """A kept reply of a typed judge read as ``z5_typed`` reads a fresh one."""

    out = {}
    for name in named:
        raw = said.answers.get(name)
        if not rj.zt.pinned(said.model, model):
            out[name] = (None, "model_mismatch")
        elif raw is None or raw.get("type") == "refusal":
            out[name] = (None, "refusal" if raw else "no_answer")
        else:
            out[name] = (raw, None)
    return out


@dataclass
class Bench:
    """One judge under one instruction: its folder with rows, replies and books."""

    name: str
    told: str
    litellm: object
    version: str
    say: Callable[..., None] = print
    root: Path | None = None

    def __post_init__(self) -> None:
        config = rj.zrun.load_judges(JUDGES)
        (self.settings,) = [j for k in ("reasoning", "typed") for j in config[k] if j["name"] == self.name]
        self.typed = self.name in [j["name"] for j in config["typed"]]
        kind = "typed" if self.typed else "reasoning"
        self.wire = TypedWire(self.litellm) if self.typed else rj.Wire(self.litellm.completion)
        only = {**config, "typed": [], "reasoning": [], kind: [self.settings]}
        if f"litellm=={self.version}" != rj.zrun.LITELLM:
            raise Refused(f"LiteLLM {self.version} is installed; December ran {rj.zrun.LITELLM}")
        self.judge = rj.zrun.live_judges(self.wire, only, version=self.version)[kind][self.name]
        self.folder = (self.root or RUN) / f"judge-{self.name}-{self.told}"
        self.folder.mkdir(parents=True, exist_ok=True)
        self.books = rj.zb.Books(rj.zb.judge_ledger(rj.zrun._provider(self.settings["key"])),
                                 limit_usd=JUDGE_POT_USD, folder=self.folder / "books")  # fmt: skip

    def units(self, path: Path) -> dict[str, tuple]:
        """What a pass asks, one call each, and the packet's digest these calls are made under."""

        self.checked = rj.zp.sha256_file(path)
        return units_of(path, self.told, typed=self.typed)

    def ask(self, path: Path, unit: str, given: tuple, repeat: int) -> dict:
        """One call, booked, its reply kept before anything reads it: the row its pass keeps."""

        if not self.typed:
            with told(self.told):
                return rj._ask(self.wire, self.judge, path, unit, books=self.books,
                               folder=self.folder, repeat=repeat, digest=given[1],
                               checked=self.checked)  # fmt: skip
        return self._typed(unit, given, repeat)

    def _typed(self, unit: str, given: tuple, repeat: int) -> dict:
        (state, named), zt = given, rj.zt
        answer, _, n = unit.partition("/")
        cell = f"{self.folder.name}/{answer}/{self.judge.model}/r{repeat}/{n}"
        self.wire.expect(lambda kind, what: rj._keep(self.folder, "replies", {"cell": cell, kind: what}))
        record = {"run_id": self.folder.name, "requests": 0, "cost_micro_usd": 0, "calls": [], "stopped": None}
        sent_at = zr._now()
        answered = zt._request(self.judge, state, named, cell, self.books, record, 60.0, None)
        if record["stopped"]:
            raise Refused(f"the books stopped the run: {record['stopped']}")
        reply, failure, (call,) = self.wire.reply, self.wire.failure, record["calls"] or [None]
        reasons = {reason for _, reason in answered.values()}
        if reasons == {"already_booked"}:  # booked by a process that ended before its row was kept
            kept = [row for row in rj._rows(self.folder, "replies") if row["cell"] == cell]
            call = rj._booked(self.books, cell)
            reply = kept[-1].get("reply") if kept else None
            failure = (kept[-1].get("failure") if kept else None) or (
                None if reply else {"class": "Interrupted", "status": None, "technical": True})  # fmt: skip
            if reply is not None:
                self.wire.expect(lambda kind, what: None, reply)
                answered = _read_again(self.judge.ask(state, named, timeout_s=60.0), self.judge.model, named)
        rows = []
        for name, ask in named.items():
            raw, why = answered.get(name, (None, "not_run"))
            rows.append(zt.judgement(ask, raw, self.judge.model, why))
        if any(row["verdict"] != zt.NONE for row in rows):
            outcome, reason = rj.JUDGED, None
        elif failure is not None:
            outcome, reason = (rj.FAILED if failure["technical"] else rj.UNUSABLE), failure["class"]
        else:
            outcome, reason = rj.UNUSABLE, "; ".join(sorted({str(row["reason"]) for row in rows}))
        return {"answer_id": unit, "outcome": outcome, "reason": reason, "judgements": rows,
                "reply": reply, "failure": failure, "call": call or {}, "sent_at": sent_at,
                "answered_at": zr._now()}  # fmt: skip

    def alone(self) -> contextlib.AbstractContextManager:
        """One process at a time with this judge under this instruction; another judge has a folder and
        a lock of its own."""
        return alone(self.folder)

    def notes(self) -> list[dict]:
        """What was noted about its passes: a discarded one, or a cause after which it went on."""
        return rj._rows(self.folder, "notes")

    def run(self, path: Path, number: int, head: str, begin: Callable[[], object] = dict) -> None:
        """One pass over the packet, continued where a stopped one ended. ``begin`` is called once
        nothing refuses the pass any more, before its first call."""

        units, name, silent = self.units(path), f"pass-{number}", 0
        for n in range(1, number):
            if not rj._complete(rj._rows(self.folder, f"pass-{n}"), list(units)):
                raise Refused(f"pass {n} is not complete")
            self._may_go_on(n, len(units))
        if (rows := rj._rows(self.folder, name)) and rj._complete(rows, list(units)):
            raise Refused(f"pass {number} is complete: no pass is run twice")
        self._may_go_on(number, len(units))
        begin()
        again = ANEW * sum(n["pass"] == number and n["what"] == "discarded" for n in self.notes())
        for attempt in (1, 2):
            for unit in rj._pending(rj._rows(self.folder, name), list(units), attempt):
                self._may_go_on(number, len(units))
                row = self.ask(path, unit, units[unit], number + again + (rj.AGAIN if attempt == 2 else 0))
                rj._keep(self.folder, name, {**row, "attempt": attempt, "commit": head})
                if row["outcome"] != rj.JUDGED:
                    self.say(f"pass {number}: one call {row['outcome']} ({row['reason']})")
                silent = silent + 1 if row["outcome"] == rj.FAILED else 0
                if silent == rj.IN_A_ROW:
                    raise Refused(f"{silent} technical failures in a row: the run stops")
        self._may_go_on(number, len(units))
        self.say(f"pass {number} is complete: {len(units)} calls planned")

    def _may_go_on(self, number: int, planned: int) -> None:
        if missing := stopped(self.folder, number, planned):
            raise Refused(f"{missing} of {planned} calls of pass {number} ended without a judgement: find the cause")

    def note(self, number: int, what: str, cause: str, planned: int) -> None:
        """After a stop: the cause, and whether the pass is made again, which is allowed once."""

        if not stopped(self.folder, number, planned):
            raise Refused("this pass is not stopped: nothing to discard and no cause to note")
        if what == "discarded" and any(n["pass"] == number and n["what"] == what for n in self.notes()):
            raise Refused("this pass was discarded before: it is made again once at most")
        if what == "discarded":
            (self.folder / f"pass-{number}.jsonl").rename(self.folder / f"pass-{number}-discarded.jsonl")
        rj._keep(self.folder, "notes", {"pass": number, "what": what, "cause": cause, "at": zr._now()})


def stopped(folder: Path, number: int, planned: int) -> int:
    """How many calls of a pass ended without a judgement, when they are more than 5 % and no cause
    was noted for the pass as it is now (a note before it was made again does not count); else 0."""

    last = {row["answer_id"]: row for row in rj._rows(folder, f"pass-{number}")}
    missing = sum(row["outcome"] == rj.UNUSABLE or (row["outcome"] == rj.FAILED and row["attempt"] == 2)
                  for row in last.values())  # fmt: skip
    notes = [n["what"] for n in rj._rows(folder, "notes") if n["pass"] == number]
    return missing if missing > MOST_MISSING * planned and notes[-1:] != ["went on"] else 0


def spent() -> Decimal:
    """What all books of this measurement hold, with the product's own answers and checks."""

    import z5_more_product  # noqa: PLC0415 - it imports this module

    found = [*RUN.glob("**/z4-ledger.jsonl"), *RUN.glob("**/z5-judge-ledger-*.jsonl")]
    books = sum((rj.zb.usd(rj.zb._committed(rj.zb.read(p))) for p in found), Decimal(0))
    return books + Decimal(str(z5_more_product.spent(RUN)))


def _found(name: str) -> Path:
    """A file of the measurement: beside rule.md once it is committed, before that outside Git."""

    beside = [p / name for p in sorted(REPO.glob(EVIDENCE)) if (p / name).is_file()]
    return beside[0] if beside else FILES / name


def digests_of() -> dict[str, str]:
    """What rule.md lists: every input, both instructions, the code and LiteLLM's version."""

    here, sha = Path(__file__).resolve().parent, rj.zp.sha256_file
    return {
        "cases.json": sha(_found("cases.json")),
        "texts.json": sha(TEXTS),
        "the list of the 161 request digests": sha(RUN / "requests.json"),
        "answers.json (all 161)": sha(_found("answers.json")),
        "sheet": sha(FILES / "bogen.html"),
        "key of the sheet": sha(_found("bogen.key.json")),
        "instruction V0": hashlib.sha256(instruction(V0).encode("utf-8")).hexdigest(),
        "instruction V1": hashlib.sha256(instruction(V1).encode("utf-8")).hexdigest(),
        JUDGES.name: sha(JUDGES),
        Path(__file__).name: sha(Path(__file__)),
        **{name: sha(here / name) for name in ("z5_judge.py", "z5_reasoning.py", "z5_typed.py", "z5_agreement.py")},
        "LiteLLM": rj.zrun.LITELLM.partition("==")[2],
    }


def _digests(_args: argparse.Namespace) -> None:
    for name, value in digests_of().items():
        print(f"| {name} | `{value}` |")


def frozen_rule() -> Path:
    """rule.md, unchanged since the commit that brought it, listing every file as it is now. Only a
    dated repair file beside it may list a later version of this command."""

    found = sorted(REPO.glob(f"{EVIDENCE}/rule.md"))
    if len(found) != 1:
        raise Refused(f"{len(found)} files {EVIDENCE}/rule.md: exactly one is needed")
    path = found[0]
    name = str(path.relative_to(REPO))
    first = rj._git("log", "--diff-filter=A", "--format=%H", "--", name).split()
    if not first or rj._git("rev-parse", f"{first[-1]}:{name}") != rj._git("hash-object", name):
        raise Refused("rule.md is not the one that was frozen")
    rows = path.read_text(encoding="utf-8").splitlines()
    for repair in sorted(path.parent.glob("repair-*.md")):
        rows += [row for row in repair.read_text(encoding="utf-8").splitlines() if Path(__file__).name in row]
    for what, value in digests_of().items():
        if f"| {what} | `{value}` |" not in rows:
            raise Refused(f"rule.md does not list «{what}» as it is now")
    return path


def exports(folder: Path) -> tuple[dict, dict | None]:
    """His export of part 1 and of part 2; refused while the last one is not there."""

    first, second = folder / "ratings-1.json", folder / "ratings-2.json"
    if not first.is_file():
        raise Refused("the author's export is not committed: no judge is called")
    one = json.loads(first.read_text(encoding="utf-8"))
    if one["teil2"] and not second.is_file():
        raise Refused("part 2 is open: no judge is called before the author's last export")
    two = json.loads(second.read_text(encoding="utf-8")) if second.is_file() else None
    return one, two


def is_last(  # noqa: PLR0913 - both exports and the sheet they belong to
    two: Mapping, one: Mapping, key, held, answers, *, now: dt.datetime
) -> bool:
    """Whether an export of part 2 is his last one: its time is over, or every number is finished and
    no further step opens. A copy he makes in between is none."""

    if now >= PART2_ENDS:
        return True
    if any(open_points(row, key, held, answers) for row in two["antworten"]):
        return False
    nein = sum(row["urteil"] == "nein" for row in [*one["antworten"], *two["antworten"]])
    return nein >= NEIN_WANTED or two["stufe"] >= max(_steps(key, held, answers).values())


def material(folder: Path) -> tuple[list[Rated], dict, dict | None]:
    """The rated answers and both exports, once each export fits its sheet."""

    held, answers, key = (json.loads(_found(n).read_text(encoding="utf-8"))
                          for n in ("cases.json", "answers.json", "bogen.key.json"))  # fmt: skip
    one, two = exports(folder)
    found = problems_of(one, 1, key, held, answers) + (problems_of(two, 2, key, held, answers) if two else [])
    if found or (two and two["teil1"] != one["erstellt"]):
        raise Refused("an export does not fit its sheet")
    if two and not is_last(two, one, key, held, answers, now=dt.datetime.now(dt.UTC)):
        raise Refused("part 2 is not finished and its time is not over: this is not his last export")
    return rated(one, two, key, held, answers), one, two


def bound(folder: Path, head: str | None = None) -> dict:
    """What the judges are measured against, fixed with the first call: the digests of rule.md and of
    his exports, and the commit that held them. Refused when one of them is another today."""

    now = {name: rj.zp.sha256_file(folder / name) for name in ("rule.md", "ratings-1.json", "ratings-2.json")
           if (folder / name).is_file()}  # fmt: skip
    path = RUN / "begun.json"
    if not path.is_file():
        if head is None:
            raise Refused("no judge was called yet")
        path.write_bytes(rj.zp.render({"commit": head, "at": zr._now(), "sha256": now}))
    begun = json.loads(path.read_text(encoding="utf-8"))
    if begun["sha256"] != now:
        raise Refused("the rule or his ratings are not those the first judge call was made under")
    return begun


def _judge(args: argparse.Namespace) -> None:
    if (args.judge, args.instruction) not in PASSES:
        raise Refused(f"{args.judge} is not asked with {args.instruction}")
    if not 1 <= args.number <= PASSES[args.judge, args.instruction]:
        raise Refused(f"{args.judge} makes {PASSES[args.judge, args.instruction]} passes")
    rule_path = frozen_rule()
    exports(rule_path.parent)
    head = rj.published(rule_path)  # a clean tree, and this commit on GitHub: rule and exports with it
    rows, one, two = material(rule_path.parent)
    if spent() >= ALL_BOOKS_USD:
        raise Refused(f"the books hold USD {spent()}: no further call")
    begun = (RUN / "begun.json").is_file()
    if begun:
        bound(rule_path.parent)
    path = RUN / "packet.json"
    made = rj.zp.render(packet(rows, rj.zp.sha256_file(_found("cases.json")), (two or one)["erstellt"]))
    if begun and path.read_bytes() != made:
        raise Refused("the answers for the judges are not those of the first pass")
    if not path.is_file() or path.read_bytes() != made:  # another judge may be reading it: whole, or not at all
        half = path.with_name(f"packet-{os.getpid()}.part")
        half.write_bytes(made)
        os.replace(half, path)
    bench = _bench(args.judge, args.instruction)
    with bench.alone():
        if args.discard or args.cause:
            bench.note(args.number, "discarded" if args.discard else "went on", args.discard or args.cause,
                       len(bench.units(path)))  # fmt: skip
            if rj._complete(rj._rows(bench.folder, f"pass-{args.number}"), list(bench.units(path))):
                print(f"noted; pass {args.number} was complete already")
                return
        with rj.silenced() as say:
            bench.say = say
            bench.run(path, args.number, head, begin=lambda: bound(rule_path.parent, head))


def _bench(judge: str, name: str, root: Path | None = None) -> Bench:
    config = rj.zrun.load_judges(JUDGES)
    (key,) = [j["key"] for k in ("reasoning", "typed") for j in config[k] if j["name"] == judge]
    if not os.environ.get(key):
        raise Refused(f"not set: {key}")
    with rj.silenced():
        import litellm  # noqa: PLC0415 - only a live run needs the client
    return Bench(judge, name, litellm, importlib.metadata.version("litellm"), root=root)


def _judge_probe(args: argparse.Namespace) -> None:
    """Invented answers before the freeze: that a judge answers in the asked form, also on an item as
    long as the longest of the 161."""

    path = args.packet
    items = {i["answer_id"]: i for i in rj.zp._packet(path)[0]["items"]}
    asked_for_real = {c["question"] for c in json.loads(_found("cases.json").read_text(encoding="utf-8"))["cases"]}
    file = _found("answers.json")
    real = json.loads(file.read_text(encoding="utf-8"))["answers"] if file.is_file() else []
    said_for_real = {c["text"] for a in real for c in a["claims"]}
    if (
        rj.zp._packet(path)[0]["set_id"] != "invented"
        or asked_for_real & {i["question"] for i in items.values()}
        or said_for_real & {c["text"] for i in items.values() for c in i["answer"]["claims"]}
    ):
        raise Refused("the probe takes invented answers only")
    bench = _bench(args.judge, args.instruction, RUN / "judge-probe")
    with bench.alone():
        _probe_judge(bench, path, items)


def _probe_judge(bench: Bench, path: Path, items: Mapping[str, Mapping]) -> None:
    units = bench.units(path)
    done = len(rj._rows(bench.folder, "probe"))
    for unit, given in units.items():
        with rj.silenced() as say:
            row = bench.ask(path, unit, given, repeat=done + 1)
        rj._keep(bench.folder, "probe", row)
        size = len(rj.zj.judge_content(items[unit.partition("/")[0]]))
        reply = row["reply"] or {}
        say(f"{unit}: {row['outcome']} {row['reason'] or ''}, {size} characters, finish "
            f"{reply.get('finish_reason')}, model {reply.get('model')}, "
            f"{(row.get('judgement') or {}).get('overall', '')}")  # fmt: skip


# --- the count ---------------------------------------------------------------------------------

THRESHOLDS = {"kappa": rj.za.KAPPA_MIN, "false_acceptance": rj.za.FALSE_ACCEPTANCE_MAX}
RESAMPLES, SEED = 10_000, "more-answers-2026-12-28"
NONE = "no judgement"
COLUMNS = (*VERDICTS, "pruefen", NONE)
MET, MISSED, OPEN = "clearly met", "clearly missed", "not decided"
ON_MAIN, ON_ALL = "main answers", "all rated answers"


def shares(k: int, n: int) -> list[float] | None:
    """Clopper-Pearson, 95 %, two-sided; None over no answer."""

    def below(m: int, p: float) -> float:
        return sum(math.comb(n, i) * p**i * (1 - p) ** (n - i) for i in range(m + 1))

    def edge(test: Callable[[float], bool]) -> float:
        low, high = 0.0, 1.0
        for _ in range(80):
            mid = (low + high) / 2
            low, high = (mid, high) if test(mid) else (low, mid)
        return low

    if not n:
        return None
    return [0.0 if k == 0 else edge(lambda p: 1 - below(k - 1, p) < 0.025),
            1.0 if k == n else edge(lambda p: below(k, p) > 0.025)]  # fmt: skip


def _kappa(cells: Sequence[int]) -> float | None:
    """Unweighted kappa of a table written row by row: three verdicts of the author, five columns."""

    n, wide = sum(cells), len(COLUMNS)
    rows = [sum(cells[r * wide : (r + 1) * wide]) for r in range(3)]
    chance = sum(rows[i] * sum(cells[r * wide + i] for r in range(3)) for i in range(3))
    if not n or chance == n * n:
        return None
    same = sum(cells[i * wide + i] for i in range(3))
    return (same * n - chance) / (n * n - chance)


def kappa_interval(pairs: Sequence[tuple[str, str, str]]) -> tuple[list[float] | None, int]:
    """The middle 95 % of kappa over 10,000 samples of whole commentary sections, and how many
    samples gave no kappa because one word was all of it."""

    wide, groups = len(COLUMNS), {}
    for section, author, judge in pairs:
        cells = groups.setdefault(section, [0] * (3 * wide))
        cells[VERDICTS.index(author) * wide + COLUMNS.index(judge)] += 1
    kept = [[(i, c) for i, c in enumerate(cells) if c] for _, cells in sorted(groups.items())]
    rnd, values = random.Random(SEED), []
    for _ in range(RESAMPLES if pairs else 0):
        total = [0] * (3 * wide)
        for cells in rnd.choices(kept, k=len(kept)):
            for i, c in cells:
                total[i] += c
        if (value := _kappa(total)) is not None:
            values.append(value)
    if not values:
        return None, RESAMPLES if pairs else 0
    values.sort()
    return [values[int(0.025 * len(values))], values[int(0.975 * len(values)) - 1]], RESAMPLES - len(values)


def _share(k: int, n: int, answers: str) -> dict:
    return {"count": k, "of": n, "answers": answers, "share": _round(k / n) if n else None,
            "interval": _round(shares(k, n))}  # fmt: skip


def _round(value):
    if isinstance(value, (list, tuple)):
        return [_round(v) for v in value]
    return round(value, 6) if isinstance(value, float) else value


def _table(rows: Sequence[Rated], given: Mapping[str, str | None], author) -> list[list[int]]:
    pairs = Counter((author(r), given[r.number] or NONE) for r in rows)
    return [[pairs[a, j] for j in COLUMNS] for a in VERDICTS]


def agreement(rows: Sequence[Rated], given: Mapping, author, answers: str) -> dict:
    """Kappa over these answers. A missing judgement is a disagreement."""

    table = _table(rows, given, author)
    interval, without = kappa_interval([(r.section, author(r), given[r.number] or NONE) for r in rows])
    return {"kappa": _round(_kappa([c for row in table for c in row])), "interval": _round(interval),
            "same": sum(table[i][i] for i in range(3)), "of": len(rows), "answers": answers,
            "no_judgement": sum(row[-1] for row in table), "table": table,
            "samples_without_a_kappa": without}  # fmt: skip


def accepted(rows: Sequence[Rated], given: Mapping, author, answers: str) -> dict:
    """The answers he rejected and what the judge made of them. A missing judgement did not stop the
    answer: it counts as accepted, and never as `ja`."""

    nein = [given[r.number] for r in rows if author(r) == "nein"]
    let = sum(v in (None, "ja", "teilweise") for v in nein)
    return {"accepted": _share(let, len(nein), answers), "as_ja": _share(nein.count("ja"), len(nein), answers),
            "no_judgement": nein.count(None), "pruefen": nein.count("pruefen")}  # fmt: skip


def figures(rows: Sequence[Rated], given: Mapping, support: Mapping | None, author=lambda r: r.verdict) -> dict:
    """Section 5 of the rule for one judge and one pass."""

    main_ones = [r for r in rows if r.set == MAIN]
    unsupported = [r.number for r in rows if r.unsupported]
    out = {
        "kappa_main": agreement(main_ones, given, author, ON_MAIN),
        "kappa_all": agreement(rows, given, author, ON_ALL),
        "false_acceptance": accepted(rows, given, author, ON_ALL),
        "false_acceptance_part_1": accepted(main_ones, given, author, ON_MAIN),
        "unsupported_claim": {
            "overall_ja": _share(sum(given[n] == "ja" for n in unsupported), len(unsupported), ON_ALL),
            "no_judgement": sum(given[n] is None for n in unsupported),
        },
    }  # fmt: skip
    if support is not None:
        out["unsupported_claim"]["citation_support_ja"] = _share(
            sum(support[n] == "ja" for n in unsupported), len(unsupported), ON_ALL)  # fmt: skip
    return out


def word(intervals: Sequence[Sequence[float] | None], threshold: float, *, at_least: bool) -> str:
    """The outcome for a threshold from the intervals of all passes: the whole interval on the good
    side in every one, on the bad side in every one, or neither."""

    if not intervals or any(i is None for i in intervals):
        return OPEN
    good = [i[0] >= threshold if at_least else i[1] <= threshold for i in intervals]
    bad = [i[1] < threshold if at_least else i[0] > threshold for i in intervals]
    return MET if all(good) else MISSED if all(bad) else OPEN


def sign_test(one: int, other: int) -> float:
    """The exact two-sided sign test over the answers on which the two differ."""

    n = one + other
    return min(1.0, 2 * sum(math.comb(n, i) for i in range(min(one, other) + 1)) / 2**n) if n else 1.0


def v0_against_v1(rows: Sequence[Rated], old: Sequence[Mapping], new: Sequence[Mapping]) -> dict:
    """Section 6: does the added rule help? A missing judgement counts as accepted."""

    nein = [r.number for r in rows if r.verdict == "nein"]
    ja = [r.number for r in rows if r.verdict == "ja"]
    passes = []
    for n, (a, b) in enumerate(zip(old, new, strict=True), 1):
        only_v0 = sum(a[x] != "nein" and b[x] == "nein" for x in nein)
        only_v1 = sum(a[x] == "nein" and b[x] != "nein" for x in nein)
        passes.append({"pass": n, "only_v0_accepts": only_v0, "only_v1_accepts": only_v1, "of": len(nein),
                       "p": _round(sign_test(only_v0, only_v1)),
                       "author_ja_rejected_by_v1": sum(b[x] == "nein" for x in ja), "author_ja": len(ja),
                       "no_judgement": {"v0, author nein": sum(a[x] is None for x in nein),
                                        "v1, author nein": sum(b[x] is None for x in nein),
                                        "v0, author ja": sum(a[x] is None for x in ja),
                                        "v1, author ja": sum(b[x] is None for x in ja)}})  # fmt: skip
    first = passes[0]
    better = (
        sign_test(first["only_v0_accepts"], first["only_v1_accepts"]) < 0.05
        and all(p["only_v0_accepts"] > p["only_v1_accepts"] for p in passes)
        and all(10 * p["author_ja_rejected_by_v1"] <= p["author_ja"] for p in passes)
    )
    return {"passes": passes, "answers": ON_ALL, "v1_is_better_on_this_set": better}


def results(rows: Sequence[Rated], judged: Mapping[tuple[str, str], Sequence[Mapping]]) -> dict:
    """Every figure of sections 5 to 7. ``judged``: per judge and instruction one mapping per pass,
    number to {overall, citation_support}; citation_support is missing for a typed judge."""

    def split(part: Sequence[Rated], given: Mapping) -> dict:
        return {"answers": len(part), "table": _table(part, given, lambda r: r.verdict)}

    judges, overall = {}, {}
    for (name, instruction_), passes in judged.items():
        given = overall[name, instruction_] = [{n: v["overall"] for n, v in p.items()} for p in passes]
        typed = any("citation_support" not in v for p in passes for v in p.values())
        entry = {"passes": []}
        for n, (p, verdicts) in enumerate(zip(passes, given, strict=True), 1):
            support = None if typed else {k: v["citation_support"] for k, v in p.items()}
            entry["passes"].append({
                "pass": n, **figures(rows, verdicts, support),
                **({} if instruction_ == V1 else
                   {"december_reading": figures(rows, verdicts, support, lambda r: r.strict)}),
                "by_generator": {MODELS[g]: split([r for r in rows if r.generator == g], verdicts)
                                 for g in (CLAUDE, LOCAL)},
                "by_question": {words: split([r for r in rows if r.case["group"] == kind], verdicts)
                                for kind, words in KINDS.items()},
            })  # fmt: skip
        entry["same_verdict_in_every_pass"] = {
            "count": sum(len({g[r.number] for g in given}) == 1 and given[0][r.number] is not None for r in rows),
            "of": len(rows), "passes": len(given), "answers": ON_ALL}  # fmt: skip
        if len(given) == 3:
            entry["outcome"] = {
                "kappa": word([p["kappa_main"]["interval"] for p in entry["passes"]],
                              THRESHOLDS["kappa"], at_least=True),
                "false_acceptance": word([p["false_acceptance"]["accepted"]["interval"] for p in entry["passes"]],
                                         THRESHOLDS["false_acceptance"], at_least=False)}  # fmt: skip
        judges[f"{name} {instruction_}"] = entry
    nein = sum(r.verdict == "nein" for r in rows)

    def verdicts_of(part: Sequence[Rated], author=lambda r: r.verdict) -> dict:
        said = Counter(author(r) for r in part)
        return {**{v: said[v] for v in VERDICTS}, "of": len(part)}

    main_ones = [r for r in rows if r.set == MAIN]
    out = {
        "tables": "rows: the author, ja, teilweise, nein; columns: the judge, " + ", ".join(COLUMNS),
        "thresholds": {"kappa_min": THRESHOLDS["kappa"], "false_acceptance_max": THRESHOLDS["false_acceptance"]},
        "author": {
            ON_MAIN: verdicts_of(main_ones), ON_ALL: verdicts_of(rows),
            "december_reading": {ON_MAIN: verdicts_of(main_ones, lambda r: r.strict),
                                 ON_ALL: verdicts_of(rows, lambda r: r.strict)},
            "by_generator": {MODELS[g]: {ON_MAIN: verdicts_of([r for r in main_ones if r.generator == g]),
                                         ON_ALL: verdicts_of([r for r in rows if r.generator == g])}
                             for g in (CLAUDE, LOCAL)},
            "by_question": {words: verdicts_of([r for r in rows if r.case["group"] == kind])
                            for kind, words in KINDS.items()},
            "sections": len({r.section for r in rows}),
            "with_an_unsupported_claim": sum(r.unsupported for r in rows),
            "questions_with_rewritten_statements": len({r.case["id"] for r in rows if r.rewritten}),
        },
        "nein": {"count": nein, "wanted": NEIN_WANTED,
                 "clearly_met_can_be_reached": bool(nein) and shares(0, nein)[1] <= THRESHOLDS["false_acceptance"]},
        "judges": judges,
    }  # fmt: skip
    if ("astra-6.3", V0) in overall and ("astra-6.3", V1) in overall:
        out["v0_against_v1"] = v0_against_v1(rows, overall["astra-6.3", V0], overall["astra-6.3", V1])
    return out


TYPED = ("luna", "jev")


def checked_rows(folder: Path, name: str, planned: Sequence[str]) -> dict[str, dict]:
    """The row that counts for every planned call of a pass; refused unless each was made once, and a
    second time only and always after a technical failure."""

    tried: dict[str, list[dict]] = {}
    for row in rj._rows(folder, name):
        tried.setdefault(row["answer_id"], []).append(row)
    good = set(tried) == set(planned) and all(
        [row["attempt"] for row in made] == ([1, 2] if made[0]["outcome"] == rj.FAILED else [1])
        for made in tried.values()
    )
    if not good:
        raise Refused(f"{name} of {folder.name} is not complete: each planned call once, a failed one twice")
    return {unit: made[-1] for unit, made in tried.items()}


def typed_verdicts(items: Sequence[Mapping], said: Sequence[Mapping]) -> dict[str, str | None]:
    """The verdict of a typed judge per answer, from code as in December, with one difference section 8
    asks for: where a judgement is missing and the verdict is «pruefen» only because of that, there is
    no judgement. It is so when a clear reply in its place, all yes or all no, would settle the verdict."""

    def verdicts(rows: Sequence[Mapping]) -> dict:
        return rj.zrun._typed_verdicts(rj.zrun._score(items, rows))

    edition = {i["answer_id"]: i["editions"][0] for i in items}
    clear = [verdicts([{**r, "verdict": v, "choice": edition[r["answer_id"]]} if r["verdict"] == rj.zt.NONE else r
                       for r in said]) for v in ("ja", "nein")]  # fmt: skip
    return {a: None if v == "pruefen" and any(c[a] != "pruefen" for c in clear) else v
            for a, v in verdicts(said).items()}  # fmt: skip


def verdicts_of_pass(name: str, items: Sequence[Mapping], last: Mapping[str, Mapping]) -> dict[str, dict]:
    """Per answer what one pass said of it: the overall verdict, and for a reasoning judge the one on
    the citations. None: no judgement."""

    if name in TYPED:
        said = typed_verdicts(items, [j for row in last.values() for j in row["judgements"]])
        return {a: {"overall": v} for a, v in said.items()}
    return {i["answer_id"]: {k: ((last.get(i["answer_id"]) or {}).get("judgement") or {}).get(k)
                             for k in ("overall", "citation_support")} for i in items}  # fmt: skip


def judged_passes(rows: Sequence[Rated], path: Path, root: Path | None = None) -> tuple[dict, dict]:
    """The verdicts of every complete pass and what its calls were; refused while one is missing or
    stands still because more than 5 % of its calls ended without a judgement."""

    items = rj.zp._packet(path)[0]["items"]
    if [i["answer_id"] for i in items] != [r.number for r in rows]:
        raise Refused("the judges were asked about other answers")
    judged, calls = {}, {}
    for (name, told_), many in PASSES.items():
        folder = (root or RUN) / f"judge-{name}-{told_}"
        planned = list(units_of(path, told_, typed=name in TYPED))
        judged[name, told_], calls[f"{name} {told_}"] = [], []
        for n in range(1, many + 1):
            last = checked_rows(folder, f"pass-{n}", planned)
            if stopped(folder, n, len(planned)):
                raise Refused(f"pass {n} of {folder.name} is stopped: find the cause first")
            judged[name, told_].append(verdicts_of_pass(name, items, last))
            entry = {"pass": n, "planned": len(planned), **rj._calls(rj._rows(folder, f"pass-{n}"))}
            for note in (x for x in rj._rows(folder, "notes") if x["pass"] == n):
                entry[note["what"]] = {"cause": note["cause"]}
                if note["what"] == "discarded":
                    entry["discarded"] |= _discarded(rows, name, items, folder, n)
            calls[f"{name} {told_}"].append(entry)
    return judged, calls


def _discarded(rows: Sequence[Rated], name: str, items: Sequence[Mapping], folder: Path, number: int) -> dict:
    """A pass that was made again: its calls, its cost and its figures over the answers it reached. It
    decides nothing."""

    kept = rj._rows(folder, f"pass-{number}-discarded")
    last = {row["answer_id"]: row for row in kept}
    reached = {unit.partition("/")[0] for unit in last}
    said = verdicts_of_pass(name, [i for i in items if i["answer_id"] in reached], last)
    mine = [r for r in rows if r.number in reached]
    support = None if name in TYPED else {n: v["citation_support"] for n, v in said.items()}
    return {"calls": len(kept), "outcomes": dict(sorted(Counter(r["outcome"] for r in kept).items())),
            "reasons": dict(sorted(Counter(r["reason"] for r in kept if r["reason"]).items())),
            "cost_micro_usd": sum((r["call"] or {}).get("cost_micro_usd", 0) for r in kept),
            "answers_reached": len(mine),
            "figures": figures(mine, {n: v["overall"] for n, v in said.items()}, support)}  # fmt: skip


def written_counts(held: Mapping) -> dict:
    """How the 161 answers were written: per generator the classes that fell out, and the calls."""

    out = {}
    for name in (CLAUDE, LOCAL):
        mine = [w for w in asked(held) if w.generator == name]
        rows = Ledger(f"answers-{name}.jsonl").rows
        done = outcomes(rows, mine, _supplied(mine))
        books = rj.zb.read(RUN / f"answers-{name}" / "books" / "z4-ledger.jsonl")
        parts = {kind: [w.question_id for w in mine if w.question_id.startswith(kind)] for kind in (MAIN, RESERVE)}
        out[MODELS[name]] = {
            **{kind: {"asked": len(ids), "fell_out": {c: sum(done[i] == c for i in ids) for c in CLASSES}}
               for kind, ids in parts.items()},
            **booked(RUN / f"answers-{name}"), **summary(rows, name),
            "causes_noted": [r["text"] for r in rows if r["kind"] == "cause"],
            "outages": sum(r["kind"] == "outage" for r in rows),
            "cost_micro_usd": rj.zb._committed(books),
            "first_call": rows[0]["at"],
            "last_reply": max(r["answered_at"] for r in rows if r["kind"] == "reply"),
        }  # fmt: skip
    return out


def _count(args: argparse.Namespace) -> None:
    rule_path = frozen_rule()
    begun = bound(rule_path.parent)
    rows, one, two = material(rule_path.parent)
    held, answers, key = (json.loads(_found(n).read_text(encoding="utf-8"))
                          for n in ("cases.json", "answers.json", "bogen.key.json"))  # fmt: skip
    import z5_more_product  # noqa: PLC0415 - it imports this module

    judged, calls = judged_passes(rows, RUN / "packet.json")
    opened, counted = finished_steps(two, one, key, held, answers)
    out = {
        "format": "tarifhub-more-answers/1",
        "measured_against": begun,
        "sheet": {"numbers": len(key["items"]), "part_1": len(one["antworten"]),
                  "part_1_closed": one["erstellt"], "part_2_exported": two["erstellt"] if two else None,
                  "steps_opened": opened, "steps_counted": counted,
                  "struck_questions": sum(r["frage"] == STRUCK for e in (one, two or {"antworten": []})
                                          for r in e["antworten"])},
        "written": written_counts(held),
        "product": z5_more_product.counts(RUN),
        **results(rows, judged),
        "calls": calls,
    }  # fmt: skip
    args.out.mkdir(parents=True, exist_ok=True)
    verdicts = {f"{n} {i}": passes for (n, i), passes in judged.items()}
    for name, data in (("results.json", out), ("judgements.json", verdicts)):
        (args.out / name).write_bytes(rj.zp.render(data))
        print(f"{name}: SHA-256 {rj.zp.sha256_file(args.out / name)}")


def main(argv: list[str] | None = None) -> int:
    """The subcommands; exit 2 when refused."""

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="command", required=True)
    answers = sub.add_parser("answers")
    answers.add_argument("--rank", action="store_true", help="rank every question once (e5)")
    answers.add_argument("--requests", action="store_true", help="write or compare the digests")
    answers.add_argument("--generator", choices=(CLAUDE, LOCAL))
    answers.add_argument("--minutes", type=float, help="end by itself after this time")
    answers.add_argument("--cause", help="what was found after a stop: noted, and the run goes on")
    answers.add_argument("--state", action="store_true", help="counts only, nothing is sent")
    probe = sub.add_parser("probe")
    who = probe.add_mutually_exclusive_group(required=True)
    who.add_argument("--generator", choices=(CLAUDE, LOCAL))
    who.add_argument("--judge", choices=sorted({name for name, _ in PASSES}))
    probe.add_argument("--instruction", choices=(V0, V1), default=V0)
    probe.add_argument("--packet", type=Path, help="invented answers for a judge")
    sheet = sub.add_parser("sheet")
    sheet.add_argument("--read", type=Path, nargs="+", help="check his export of part 1, and of part 2")
    sheet.add_argument("--key", type=Path, default=FILES / "bogen.key.json")
    sheet.add_argument("--answers", type=Path, default=FILES / "answers.json")
    judge = sub.add_parser("judge")
    judge.add_argument("--judge", choices=sorted({name for name, _ in PASSES}), required=True)
    judge.add_argument("--instruction", choices=(V0, V1), required=True)
    judge.add_argument("--pass", dest="number", type=int, required=True)
    after = judge.add_mutually_exclusive_group()
    after.add_argument("--cause", help="after a stop: what was found; the pass goes on")
    after.add_argument("--discard", help="after a repair of the call: what was found; made again once")
    count = sub.add_parser("count")
    count.add_argument("--out", type=Path, required=True)
    sub.add_parser("digests", help="the rows of rule.md")
    args = parser.parse_args(argv)
    try:
        commands = {"answers": _answers, "probe": _judge_probe if getattr(args, "judge", None) else _probe,
                    "sheet": _sheet, "judge": _judge, "count": _count, "digests": _digests}  # fmt: skip
        commands[args.command](args)
    except Refused as refused:
        print(f"refused: {refused}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
