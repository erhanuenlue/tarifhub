"""100 further answers, the author's verdicts on them, and the judges against those verdicts.

    scripts/analyst python tools/commentary_rag/z4/z5_more.py answers --rank | --requests
    scripts/analyst python tools/commentary_rag/z4/z5_more.py probe --generator claude|local
    scripts/analyst python tools/commentary_rag/z4/z5_more.py answers --generator claude|local

The rule is ``docs/evidence/*-judge-more-answers/rule.md``. ``answers`` writes 161 answers: one to each
of 100 questions (``main``) and 61 further ones to the same questions by the other generator
(``reserve``), over the route of December's variant A (``z4_runner._fixed``: the ten best passages of the
asked edition, one call, the instruction and the schema of ``generation``).

* ``--rank`` ranks every question once with e5 and keeps ranking and passages; ``--requests`` calls
  nobody: it runs the route against a stand-in and writes the SHA-256 of each request at the HTTP
  boundary, as it would be sent. A request that is not on that list is refused before it leaves.
* Every reply is appended to a ledger outside Git the moment it arrives, raw, at the HTTP boundary:
  before the generator's adapter drops a cut text and before the runner refuses an answer. The run
  goes on where it ended and asks no question twice that has a reply.
* A question falls out for one of four classes (``CLASSES``), decided by code; only a call without a
  reply is made once more, at the end. Five calls in a row without a reply are an outage and no try.
* It prints counts, digests, classes, tokens, seconds and cost, and never an answer. ``probe`` prints
  answers: its six questions are not among the 100.
"""

from __future__ import annotations

import argparse
import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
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


# --- who else asks the local model -------------------------------------------------------------


@contextlib.contextmanager
def heavy() -> Iterator[None]:
    """The lock all sessions share for heavy local work, held for one question."""

    with open("/tmp/tarifhub-schwere-laeufe.lock", "w") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        yield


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
    look after every ten questions."""

    def __init__(self, folder: Path, look=others, wait=wait_until_free) -> None:
        self._mark, self._look, self._wait, self._asked = folder / "ollama-last-used", look, wait, 0

    def ready(self) -> None:
        """Before a question."""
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

        rows = self.ledger.rows
        if one.question_id in replies(rows):
            raise Refused("an answer that has a reply is not asked again")
        sends = sum(r["kind"] == "sent" and r["answer"] == one.question_id for r in rows)
        cell = f"more/{one.question_id}/A/r{sends + 1}/{self.generator.model}"
        self.wire.expect(one.question_id, self.listed[one.question_id])
        self.ledger.keep({"kind": "sent", "answer": one.question_id, "at": zr._now()})
        record: dict = {"outcome": None}
        with self.lock():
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
        """Every question that is not finished, the ones without a reply once more at the end."""

        ends = None if self.minutes is None else time.monotonic() + 60 * self.minutes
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
        self._may_go_on(self.ledger.rows, ended=True)
        return self.state()

    def state(self) -> dict[str, str]:
        """The finished answers with their outcome."""
        return outcomes(self.ledger.rows, self.wanted, self.supplied)

    def _outage(self) -> None:
        """Five calls in a row without a reply: they are no try, and the run stops."""

        rows, row = self.ledger.rows, []
        for n in range(len(rows) - 1, -1, -1):
            if rows[n]["kind"] in ("reply", "outage", "ping"):
                break
            if rows[n]["kind"] == "failure":
                row.append(n)
        if len(row) < IN_A_ROW:
            return
        before = {rows[n]["answer"] for r in rows if r["kind"] == "outage" for n in r["rows"]}
        if {rows[n]["answer"] for n in row} <= before:
            raise Refused("the same questions fail again after a call that was answered: "
                          "it is no outage, look for the cause")  # fmt: skip
        self.ledger.keep({"kind": "outage", "answer": "", "rows": sorted(row), "at": zr._now()})
        raise Refused(f"{len(row)} calls in a row without a reply: stop, wait, start again")

    def _may_go_on(self, rows: Sequence[Mapping], *, ended: bool = False) -> None:
        """Two of the first 20, or more than 5 % at the end, stop the generator until the cause is
        found and noted (``answers --cause``)."""

        done = list(outcomes(rows, self.wanted, self.supplied).values())
        out = sum(v != ANSWER for v in done)
        noted = {row["at_stop"] for row in rows if row["kind"] == "cause"}
        if len(done) >= FIRST and sum(v != ANSWER for v in done[:FIRST]) >= FIRST_OUT:
            if FIRST not in noted:
                raise Refused(f"{out} of the first {FIRST} fell out: find the cause")
        if ended and out > MOST_OUT * len(self.wanted) and len(self.wanted) not in noted:
            raise Refused(f"{out} of {len(self.wanted)} fell out: find the cause")


def summary(rows: Sequence[Mapping], generator: str) -> dict:
    """Counts, tokens and seconds of a generator's calls: nothing of an answer."""

    held = replies(rows).values()
    messages = [message_of(generator, row["raw"]) for row in held]
    seconds = sorted(row["seconds"] for row in held)
    return {
        "calls": sum(r["kind"] == "sent" for r in rows),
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


def _live(name: str, ledger: str, wanted: Sequence[Asked], listed: Mapping, minutes) -> Writer:
    """The writer over the real provider."""

    key = os.environ.get("TARIFHUB_ANTHROPIC_KEY", "")
    if name == CLAUDE and not key:
        raise Refused("not set: TARIFHUB_ANTHROPIC_KEY")
    if os.environ.get("ANTHROPIC_API_KEY"):
        raise Refused("ANTHROPIC_API_KEY is set: it must not be")
    local = name == LOCAL
    return Writer(
        name=name, wanted=wanted, kept=ranking(), listed=listed, ledger=Ledger(ledger),
        inner=httpx.HTTPTransport(), api_key="none" if local else key,
        turn=Turn(RUN) if local else None, lock=heavy if local else contextlib.nullcontext,
        minutes=minutes,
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
        done = len(outcomes(ledger.rows, mine, _supplied(mine)))
        ledger.keep({"kind": "cause", "answer": "", "at_stop": len(mine) if done == len(mine) else FIRST,
                     "text": args.cause, "at": zr._now()})  # fmt: skip
    if not args.state:
        passed = {r["answer"] for r in Ledger(f"probe-{args.generator}.jsonl").rows if r["kind"] == "passed"}
        if len(passed) != len(probes()):
            raise Refused("the probe of this generator has not passed yet")
        _live(args.generator, ledger.name, mine, listed, args.minutes).run()
    done = outcomes(ledger.rows, mine, _supplied(mine))
    print(json.dumps({"finished": len(done), "of": len(mine), "outcomes": dict(Counter(done.values())),
                      **summary(ledger.rows, args.generator)}, ensure_ascii=False, indent=1))  # fmt: skip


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
    probe.add_argument("--generator", choices=(CLAUDE, LOCAL), required=True)
    args = parser.parse_args(argv)
    try:
        {"answers": _answers, "probe": _probe}[args.command](args)
    except Refused as refused:
        print(f"refused: {refused}")
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
