"""The Lead's handoff ledger: bookkeeping of what was asked, reviewed and answered, per PR head.

The ledger is bookkeeping and an integrity check, and it grants no authority. Neither the
ledger, nor a verified mandate, nor the resume prompt (tools/lead/resume-prompt.md) permits
anything: authority comes from Erhan in the current session (lead-engineer rule 3), never
from recorded words. `next` names the step the records point to; whether to take it is his
call.

An append-only JSONL file outside the repository (default
~/.local/state/tarifhub-lead/ledger.jsonl, or TARIFHUB_LEAD_LEDGER, or --ledger) that
survives a Lead process exit; a ledger path inside the checkout is refused before any file
is created. Standard library only. Every command prints one JSON object.
Exit status 0; 1 when verify-mandate does not verify; 2 for a refusal ({"error": ...}, with
"line" for a damaged ledger line): invalid input or a damaged ledger, and nothing is written.

  handoff.py record < event.json
      Appends the event unless an event with the same key is already there (a replayed or
      duplicate event changes nothing). Prints {"recorded": bool, "key": ...}, with "why"
      when nothing was recorded. The check and the append hold an exclusive fcntl lock on
      <ledger>.lock beside the ledger's resolved path, so concurrent writers, through a
      symlinked alias too, record a key once; readers hold it shared. A complete last line
      without its final newline gets one before the append.
  handoff.py next [--mandate KEY] --pr N --head SHA [--thread read_thread.json]
      Works on the handoff's mandate: the one --mandate names, or the ledger's only one;
      with several mandates and no --mandate it refuses and lists them (key, PR, closed),
      and a mandate serves only its own PR.
      Prints the one next step for that PR head: run_review, wait_review, resolve_findings,
      send_card, wait, act, ask, done, closed or stop. --thread is the Inbox's own record of
      the card's thread, read fresh by the Lead with read_thread and format: full and saved
      as the structured result: an answer counts only from there. A summary read (the card
      or a reply id missing) or a file of another shape is refused. A ledger answer never
      makes a step: one the thread does not show is ignored, one the thread contradicts
      gives ask. A question the Inbox marks superseded, closed or orphaned, and a sent answer
      that is not one choice of the card (Other, several choices), give ask too.
  handoff.py verify-mandate [--mandate KEY] [--transcripts DIR]
      An integrity check of the handoff mandate's stored copy (chosen as for next) against
      the typed turn it names in this checkout's session transcript (see verify_mandate). It
      detects drift; it does not authenticate anyone.

Event kinds; every key is derived from the event, so a replay cannot add a second copy, and
keys are unique per kind, so no event takes a key that an event of another kind needs:
  mandate         key "mandate:<transcript message id>"; pr, the PR of its handoff; source:
                  session, transcript_message, sha256 and text_file of the stored copy of a
                  typed turn
  mandate_closed  key "mandate_closed:<mandate key>"; at, reason. Ends that mandate: next
                  answers closed and verify-mandate does not verify
  review_started  key "review_started:<sha>#<attempt>"; claims attempt <attempt> (next gives
                  it with run_review) of a review run. run_dir, the absolute or ~/ path of
                  the run's folder, is required: there a resumed lead finds the run's status
                  and output. Start the run only on "recorded": true; no claim is recorded
                  while one is open
  review_ended    key "review_ended:<sha>#<attempt>"; exit, the run's exit status. Closes a
                  claim whose run ended without a counted review: failed, killed, or
                  reporting another model or effort
  review          key "review:<sha>:<model>:<effort>"; a completed run only: exit 0, its
                  final result (final) and verdict "pass" or "findings". A failed, killed or
                  unfinished run is a review_ended, never a review, so it neither passes
                  the gate nor takes the key. Only model gpt-6.2-sol at effort max counts,
                  and another run never blocks it. No review once every claim of the commit
                  has ended, and no review_ended once its counted review is recorded
  card            key = the Inbox idempotency_key "<mandate key>:pr<N>:<sha>"; inbox_thread
                  (the Inbox thread id), message_id and questions
                  {question key: {answer label: action}}
  answer          key "answer:<card>#<question>"; bookkeeping of an answer seen in the thread
  action          key "action:<card>#<question>#<outcome>"; what the Lead did, outcome done
                  or failed. Only done clears the question; after a failed attempt next
                  offers it again (failed_before)
  note            key "note:<name>"; free bookkeeping that next never reads

A SHA in an event or in --head is exactly 40 lowercase hex characters, and a PR number has
no leading zero; anything else is refused. Every ledger line must be an event that record would have appended at its place:
a torn line (a crash during an append), a duplicate or an impossible transition (a
review_ended without its claim, a claim out of turn, a closure without its mandate) is
refused by its number, and the tool never rewrites the ledger, so the damaged line is moved
aside by hand. A moved PR head leaves every card of the old commit stale.
"""

import argparse
import fcntl
import glob
import hashlib
import json
import os
import re
import sys
from contextlib import contextmanager

DEFAULT_LEDGER = os.path.expanduser("~/.local/state/tarifhub-lead/ledger.jsonl")
COUNTED = {"model": "gpt-6.2-sol", "effort": "max"}
SHA = re.compile(r"[0-9a-f]{40}")
PR_NUMBER = re.compile(r"[1-9][0-9]*")  # one spelling per PR: no leading zero
CARD_KEY = re.compile(r".+:pr[0-9]+:[0-9a-f]{40}")
VERDICTS = ("pass", "findings")
OUTCOMES = ("done", "failed")
OBSOLETE_STATES = ("superseded", "closed")
FULL_READ = "save the structured result of read_thread with format: full"
HEX64 = re.compile(r"[0-9a-f]{64}")
KINDS = (
    "mandate",
    "mandate_closed",
    "review_started",
    "review_ended",
    "review",
    "card",
    "answer",
    "action",
    "note",
)


class Refused(Exception):
    """Input or a ledger the tool will not act on: printed as {"error": ...}, exit status 2."""

    def __init__(self, message, line=None, **fields):
        super().__init__(message)
        self.line = line
        self.fields = fields  # printed with the error, e.g. the mandates to choose from


def load(path):
    """The ledger's events, oldest first. Refuses, naming it, any line that is not an event.

    A write torn by a crash leaves a last line that is not a complete JSON object. Every
    command then refuses with that line's number; the tool never rewrites the ledger, so the
    damaged line is moved aside by hand. A line that record would not have appended at its
    place (see History) is refused the same way.
    """
    return load_history(path)[0]


def load_history(path):
    """(events, History) of the ledger; see load."""
    history = History()
    if not os.path.exists(path):
        return [], history
    events = []
    with open(path, "rb") as f:
        for number, raw in enumerate(f, 1):
            if not raw.strip():
                continue
            try:
                event = json.loads(raw.decode("utf-8"))
            except ValueError as error:  # JSONDecodeError and UnicodeDecodeError
                reason = getattr(error, "msg", "not UTF-8")
                raise Refused(
                    f"line {number} of the ledger is not a complete JSON event ({reason});"
                    " the tool never rewrites the ledger: move that line aside by hand",
                    line=number,
                ) from None
            if not (
                isinstance(event, dict)
                and isinstance(event.get("kind"), str)
                and isinstance(event.get("key"), str)
            ):
                raise Refused(
                    f"line {number} of the ledger is not an event with a kind and a key",
                    line=number,
                )
            try:
                event_key(event)  # the same rules as record, the stored key included
            except Refused as error:
                raise Refused(
                    f"line {number} of the ledger is not a valid event: {error}",
                    line=number,
                ) from None
            problem = history.problem(event)
            if problem is not None:
                raise Refused(
                    f"line {number} of the ledger cannot follow the lines before it:"
                    f" {problem[0]}",
                    line=number,
                )
            history.apply(event)
            events.append(event)
    return events, history


def ends_without_newline(path):
    """True when the ledger's last line is complete but lacks its final newline."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return False
    with open(path, "rb") as f:
        f.seek(-1, os.SEEK_END)
        return f.read(1) != b"\n"


def check_sha(value, what="sha"):
    """A commit SHA is exactly 40 lowercase hex characters; anything else is refused."""
    if not (isinstance(value, str) and SHA.fullmatch(value)):
        raise Refused(f"{what} must be exactly 40 lowercase hex characters")
    return value


def check_pr(value):
    value = str(value)
    if not PR_NUMBER.fullmatch(value):
        raise Refused("a PR is named by its number, without leading zeros")
    return value


def field(event, name):
    value = event.get(name)
    if not (isinstance(value, str) and value.strip()):
        raise Refused(f"a {event.get('kind')} event needs a non-empty string {name}")
    return value


def path_problem(path, resolve=True):
    """Why the tool will not open this path, or None.

    A path must be a non-empty string without a NUL character, and it must not name a .env*
    file, as given or (with resolve) after symlinks are followed: no AI reads or writes such
    a file (AGENTS.md), so it is refused before anything is opened.
    """
    if not (isinstance(path, str) and path.strip() and "\x00" not in path):
        return "it is not a usable file path (empty, or with a NUL character)"
    names = [os.path.basename(path)]
    if resolve:
        names.append(os.path.basename(os.path.realpath(os.path.expanduser(path))))
    # Lower case: a case-insensitive file system (macOS by default) opens .ENV as .env.
    if any(name.lower().startswith(".env") for name in names):
        return "it names a protected .env file, which is never read"
    return None


def check_questions(questions):
    if not (
        isinstance(questions, dict)
        and questions
        and all(
            isinstance(options, dict)
            and options
            and all(isinstance(action, str) for action in options.values())
            for options in questions.values()
        )
    ):
        raise Refused(
            "a card's questions map each question key to {answer label: action}"
        )


def event_key(event):
    """The key an event is recorded under, derived from its fields; refuses an invalid event."""
    if not isinstance(event, dict):
        raise Refused("an event is one JSON object")
    kind = event.get("kind")
    if kind not in KINDS:  # a misspelt closure must not be recorded and then ignored
        raise Refused(f"unknown event kind {kind!r}; the kinds are {', '.join(KINDS)}")
    if "sha" in event:
        check_sha(event["sha"])
    if kind == "mandate":
        # Keyed by the transcript message, so the same turn cannot come back as a new mandate.
        source = event.get("source")
        if not isinstance(source, dict):
            raise Refused(
                "a mandate needs its source: session, transcript_message, sha256, text_file"
            )
        for name in ("session", "transcript_message", "text_file"):
            if not (isinstance(source.get(name), str) and source[name].strip()):
                raise Refused(f"a mandate's source needs a non-empty string {name}")
        if not HEX64.fullmatch(str(source.get("sha256"))):
            raise Refused("a mandate's source sha256 is 64 lowercase hex characters")
        # As given only: whether a path resolves to a protected file is checked when it is
        # opened, so that a ledger line's validity never depends on the file system.
        problem = path_problem(source["text_file"], resolve=False)
        if problem:
            raise Refused(f"a mandate's text_file is refused: {problem}")
        message = source["transcript_message"]
        if event.get("id", message) != message:
            raise Refused("a mandate's id is its transcript message id")
        if event.get("pr") is None:
            raise Refused("a mandate names the PR of its handoff (pr)")
        check_pr(event["pr"])
        key = "mandate:" + message
    elif kind == "mandate_closed":
        field(event, "at")
        field(event, "reason")
        key = "mandate_closed:" + field(event, "mandate")
    elif kind == "review":
        # Keyed by model and effort, so another run never blocks the counted one.
        sha, model, effort = (
            check_sha(event.get("sha")),
            field(event, "model"),
            field(event, "effort"),
        )
        if event.get("verdict") not in VERDICTS:
            raise Refused(
                "a review's verdict is pass or findings;"
                " a failed or dead run is closed with review_ended"
            )
        # A review is a completed run: exit status 0 and its final result. A run that failed,
        # was killed or stopped before its final result is closed with review_ended instead,
        # so it can neither pass the review gate nor take the review's key.
        status, final = event.get("exit"), event.get("final")
        if isinstance(status, bool) or not isinstance(status, int) or status != 0:
            raise Refused(
                "a review records a completed run with exit 0;"
                " a failed or unfinished run is closed with review_ended"
            )
        if not (isinstance(final, str) and final.strip()):
            raise Refused(
                "a review names its final result (final);"
                " a run without one is closed with review_ended"
            )
        key = f"review:{sha}:{model}:{effort}"
    elif kind in ("review_started", "review_ended"):
        attempt = event.get("attempt")
        if isinstance(attempt, bool) or not isinstance(attempt, int) or attempt < 1:
            raise Refused(
                f"{kind} needs attempt, the number next gives with run_review"
            )
        status = event.get("exit")
        if kind == "review_ended" and (
            isinstance(status, bool)
            or not (isinstance(status, int) or (isinstance(status, str) and status))
        ):
            raise Refused("review_ended needs exit, the run's exit status")
        run_dir = event.get("run_dir")
        if kind == "review_started" and not (
            isinstance(run_dir, str)
            and run_dir.strip()
            and (os.path.isabs(run_dir) or run_dir.startswith("~/"))
        ):
            raise Refused(
                "review_started needs run_dir, the absolute or ~/ path of the run's"
                " folder, where a resumed lead finds the run's status and output"
            )
        key = f"{kind}:{check_sha(event.get('sha'))}#{attempt}"
    elif kind == "card":
        for name in ("mandate", "inbox_thread", "message_id"):
            field(event, name)
        check_questions(event.get("questions"))
        pr, sha = check_pr(event.get("pr")), check_sha(event.get("sha"))
        key = f"{event['mandate']}:pr{pr}:{sha}"
    elif kind in ("answer", "action"):
        card = event.get("card")
        if not (isinstance(card, str) and CARD_KEY.fullmatch(card)):
            raise Refused(
                "card must be a card key, ending in its 40 lowercase hex character sha"
            )
        key = f"{kind}:{card}#{field(event, 'question')}"
        if kind == "action":
            # The outcome is part of the key: a failed attempt never takes the key that
            # records the decision carried out, and only that one clears the question.
            if event.get("outcome") not in OUTCOMES:
                raise Refused(
                    "an action names its outcome, done or failed;"
                    " only done clears its question"
                )
            key += "#" + event["outcome"]
    else:  # a note: free bookkeeping under its own key, never read by next
        key = field(event, "key")
        if not key.startswith("note:") or key == "note:":
            raise Refused("a note's key starts with note: and names the note")
    if event.get("key", key) != key:
        raise Refused(f"the key {event['key']!r} is not the event's own key {key!r}")
    return key


def review_runs(events, sha):
    """(the counted review, the open claims, the next attempt) for one commit.

    A claim (review_started) stays open until review_ended closes its attempt; a counted
    review ends the review of the commit whatever claims are open.
    """
    counted = find(events, "review", sha=sha, **COUNTED)
    claims = [e for e in events if e["kind"] == "review_started" and e["sha"] == sha]
    closed = {
        e["attempt"] for e in events if e["kind"] == "review_ended" and e["sha"] == sha
    }
    open_claims = [c for c in claims if c["attempt"] not in closed]
    return counted, open_claims, 1 + max((c["attempt"] for c in claims), default=0)


def is_counted(event):
    return all(event.get(name) == value for name, value in COUNTED.items())


class History:
    """A ledger's keys, mandates and review claims, built event by event.

    record and load share it, so every ledger line must be an event that record would have
    appended at that point: a damaged, hand-edited or partly restored ledger with an
    impossible transition is refused at the offending line.
    """

    def __init__(self):
        self.keys = set()
        self.mandates = set()
        self.counted = set()  # commits with a counted review
        self.claims = {}  # sha -> {attempt: still open}

    def problem(self, event):
        """(why, hard) when the event cannot follow this history, else None.

        A hard problem is a refusal. A soft one, a key or a claim already taken, makes record
        answer "recorded": false. load refuses both.
        """
        kind, sha = event["kind"], event.get("sha")
        claims = self.claims.get(sha, {})
        # Keys are unique per kind, so no event takes a key that another kind needs.
        if (kind, event["key"]) in self.keys:
            return "already recorded", False
        if kind == "mandate_closed" and event["mandate"] not in self.mandates:
            return "mandate_closed names a mandate key that is not recorded", True
        if kind == "review_started":
            if sha in self.counted:
                return "a counted review of this commit is already recorded", False
            still_open = [attempt for attempt, open_ in claims.items() if open_]
            if still_open:
                why = (
                    f"review attempt {still_open[-1]} of this commit is still open:"
                    " wait for it, or close it with review_ended"
                )
                return why, False
            expected = 1 + max(claims, default=0)
            if event["attempt"] != expected:
                return f"the next review attempt for this commit is {expected}", True
        if kind == "review_ended":
            if event["attempt"] not in claims:
                why = (
                    "review_ended closes a recorded review_started of the same attempt"
                )
                return why, True
            if sha in self.counted:
                why = (
                    "a counted review of this commit is recorded,"
                    " so no run of it ended without one"
                )
                return why, True
        if kind == "review" and claims and not any(claims.values()):
            why = (
                "every review claim of this commit has ended:"
                " claim a new attempt before recording a review"
            )
            return why, True
        return None

    def apply(self, event):
        kind, sha = event["kind"], event.get("sha")
        self.keys.add((kind, event["key"]))
        if kind == "mandate":
            self.mandates.add(event["key"])
        elif kind == "review_started":
            self.claims.setdefault(sha, {})[event["attempt"]] = True
        elif kind == "review_ended":
            self.claims[sha][event["attempt"]] = False
        elif kind == "review" and is_counted(event):
            self.counted.add(sha)


@contextmanager
def ledger_lock(path, exclusive):
    """An fcntl lock on <ledger>.lock beside the ledger: exclusive to record, shared to read.

    The lock sits beside the ledger's resolved path, so a symlinked alias of the ledger takes
    the same lock as the ledger itself. A hard link is a second name for the file that no
    path resolves to; two hard links still take two locks.
    """
    real = os.path.realpath(path)
    os.makedirs(os.path.dirname(real), exist_ok=True)
    with open(real + ".lock", "a") as lock:  # closing the file releases the lock
        fcntl.flock(lock.fileno(), fcntl.LOCK_EX if exclusive else fcntl.LOCK_SH)
        yield


def ledger_path(path):
    """The ledger path to use; refuses one inside the checkout, before any file is created.

    The ledger holds mandate references and Inbox ids, which do not belong in the public
    repository, so a relative or absolute path into the checkout is refused.
    """
    problem = path_problem(path)
    if problem:
        raise Refused(f"the ledger path is refused: {problem}")
    if inside_checkout(os.path.realpath(os.path.expanduser(path))):
        raise Refused(
            "the ledger lives outside the checkout: name a path outside the repository"
            " with --ledger or TARIFHUB_LEAD_LEDGER"
        )
    return os.path.expanduser(path)


def inside_checkout(resolved):
    """True when the resolved path is the checkout or lies inside it.

    Each existing ancestor is compared with the checkout by file identity (samefile), so a
    differently cased spelling on a case-insensitive file system is caught too.
    """
    current = resolved
    while True:
        if os.path.exists(current) and os.path.samefile(current, CHECKOUT):
            return True
        parent = os.path.dirname(current)
        if parent == current:
            return False
        current = parent


def read(path):
    """The ledger's events, read under the shared lock so that no append is seen half done."""
    if not os.path.exists(path):
        return []
    with ledger_lock(path, exclusive=False):
        return load(path)


def record(path, event):
    """Appends the event unless its key is recorded; check and append hold the exclusive lock."""
    event = dict(event, key=event_key(event))
    with ledger_lock(path, exclusive=True):
        _, history = load_history(path)
        problem = history.problem(event)
        if problem is not None:
            why, hard = problem
            if hard:
                raise Refused(why)
            return {"recorded": False, "key": event["key"], "why": why}
        data = json.dumps(event, sort_keys=True).encode("utf-8") + b"\n"
        if ends_without_newline(path):  # never glue two events onto one line
            data = b"\n" + data
        with open(path, "ab") as f:
            f.write(data)
    return {"recorded": True, "key": event["key"]}


def card_questions(thread, card):
    """The card's questions as the thread read records them: {question key: entry}.

    Refuses a snapshot that is not a read_thread object, and one that lacks the card's
    message, one of its questions or a question's sent_reply_id. Those are the marks of a
    summary read, which moves older cards out of the messages and leaves the reply ids out;
    only a full read holds them all.
    """
    inner = thread.get("thread") if isinstance(thread, dict) else None
    found = inner.get("messages") if isinstance(inner, dict) else None
    if not isinstance(found, list) or not all(isinstance(m, dict) for m in found):
        raise Refused(f"the thread file is not a read_thread result: {FULL_READ}")
    message = next((m for m in found if m.get("id") == card["message_id"]), None)
    if message is None:
        raise Refused(f"the card's message is not in the thread read: {FULL_READ}")
    entries = message.get("questions")
    if not isinstance(entries, list) or not all(isinstance(q, dict) for q in entries):
        raise Refused(f"the card's message holds no list of questions: {FULL_READ}")
    by_key = {q.get("key"): q for q in entries}
    for question in card["questions"]:
        if question not in by_key:
            raise Refused(f"question {question} is not in the thread read: {FULL_READ}")
        if "sent_reply_id" not in by_key[question]:
            raise Refused(
                f"the thread read is a summary without reply ids: {FULL_READ}"
            )
    return by_key


def inbox_answer(entry):
    """(status, answer, reply id) for one question as the Inbox records it.

    status is obsolete (the Inbox marks the question superseded, closed or orphaned, so no
    answer can come for it; answer then lists the marks), pending (not sent: a choice in an
    unsent draft is not yet a decision), unmapped (sent, but not as one choice: Other,
    several choices or nothing) or answered.
    """
    marks = [state for state in OBSOLETE_STATES if entry.get("state") == state]
    if entry.get("superseded_by") is not None:
        marks.append("superseded_by")
    if entry.get("orphaned") is True:
        marks.append("orphaned")
    if marks:
        return "obsolete", marks, None
    if entry.get("state") != "sent":
        return "pending", None, None
    answer, label = entry.get("answer"), entry.get("answer")
    if isinstance(answer, dict):  # one choice: {"selected": [label], ...}
        selected = answer.get("selected")
        one = (
            isinstance(selected, list)
            and len(selected) == 1
            and not answer.get("other")
        )
        label = selected[0] if one else None
    if not (isinstance(label, str) and label):
        return "unmapped", answer, entry.get("sent_reply_id")
    return "answered", label, entry.get("sent_reply_id")


def find(events, kind, **fields):
    return next(
        (
            e
            for e in events
            if e["kind"] == kind and all(e.get(k) == v for k, v in fields.items())
        ),
        None,
    )


def select_mandate(events, key=None):
    """The mandate of the handoff: the one named by key, or the only one; None if none.

    A ledger can hold the mandates of several handoffs. Without a key and with more than one
    mandate the command is refused and lists them (key, PR, closed), so that the lead asks
    Erhan which handoff to resume instead of serving the newest by default.
    """
    mandates = [e for e in events if e["kind"] == "mandate"]
    if key is not None:
        chosen = next((m for m in mandates if m["key"] == key), None)
        if chosen is None:
            raise Refused(f"no mandate {key} is recorded")
        return chosen
    if len(mandates) > 1:
        listing = [
            {
                "key": m["key"],
                "pr": check_pr(m["pr"]),
                "closed": find(events, "mandate_closed", mandate=m["key"]) is not None,
            }
            for m in mandates
        ]
        raise Refused(
            "the ledger holds several mandates: ask Erhan which handoff to resume and"
            " name its mandate with --mandate",
            mandates=listing,
        )
    return mandates[0] if mandates else None


def next_step(events, pr, head, thread=None, mandate_key=None):
    pr, head = check_pr(pr), check_sha(head, "--head")
    chosen = select_mandate(events, mandate_key)
    if chosen is None:
        return {"next": "stop", "why": "no mandate recorded"}
    mandate = chosen["key"]
    if check_pr(chosen["pr"]) != pr:
        raise Refused(
            f"mandate {mandate} is for PR {check_pr(chosen['pr'])}, not PR {pr}"
        )
    closed = find(events, "mandate_closed", mandate=mandate)
    if closed is not None:
        return {
            "next": "closed",
            "mandate": mandate,
            "closed_at": closed["at"],
            "reason": closed["reason"],
            "pr": pr,
            "sha": head,
        }
    cards = [
        e
        for e in events
        if e["kind"] == "card" and str(e["pr"]) == pr and e["mandate"] == mandate
    ]
    stale = [c["key"] for c in cards if c["sha"] != head]
    step = {"sha": head, "pr": pr, "mandate": mandate}
    if stale:
        step["stale_cards"] = stale
    review, open_claims, attempt = review_runs(events, head)
    if review is None:
        if not open_claims:
            return dict(step, next="run_review", attempt=attempt)
        claim = open_claims[-1]
        waiting = dict(
            step,
            next="wait_review",
            attempt=claim["attempt"],
            why="if the run has ended without a counted review,"
            " record review_ended with its exit status",
        )
        if claim.get("run_dir"):
            waiting["run_dir"] = claim["run_dir"]
        return waiting
    card = next((c for c in cards if c["sha"] == head), None)
    if card is None:
        step["idempotency_key"] = f"{mandate}:pr{pr}:{head}"
        return dict(
            step,
            next="send_card" if review.get("verdict") == "pass" else "resolve_findings",
            review=review["key"],
        )
    step["card"] = card["key"]
    entries = card_questions(thread, card) if thread is not None else None
    pending = []
    for question, options in card["questions"].items():
        if find(events, "action", card=card["key"], question=question, outcome="done"):
            continue
        if entries is None:
            pending.append(question)
            continue
        # The answer comes only from the thread read fresh. A ledger answer is bookkeeping:
        # one the thread does not show is ignored, one the thread contradicts is refused.
        status, answer, reply = inbox_answer(entries[question])
        if status == "obsolete":
            return dict(
                step,
                next="ask",
                question=question,
                inbox=answer,
                why="the Inbox marks the question " + ", ".join(answer) + ": no answer"
                " can come for it, so reconcile the stale card with Erhan",
            )
        if status == "pending":
            pending.append(question)
            continue
        if status == "unmapped":
            return dict(
                step,
                next="ask",
                question=question,
                answer=answer,
                reply_message_id=reply,
                why="the sent answer is not one choice of the card"
                " (Other, several choices or none)",
            )
        if not (isinstance(reply, str) and reply):
            raise Refused(
                f"question {question} is sent but the read shows no reply id: {FULL_READ}"
            )
        recorded = find(events, "answer", card=card["key"], question=question)
        if recorded is not None and recorded.get("answer") != answer:
            return dict(
                step,
                next="ask",
                question=question,
                answer=answer,
                ledger_answer=recorded.get("answer"),
                why="the ledger records another answer than the thread read fresh",
            )
        if answer not in options:
            return dict(
                step,
                next="ask",
                question=question,
                answer=answer,
                why="the answer matches no option of the card",
            )
        act = dict(
            step,
            next="act",
            question=question,
            answer=answer,
            action=options[answer],
            reply_message_id=reply,
        )
        if find(
            events, "action", card=card["key"], question=question, outcome="failed"
        ):
            act["failed_before"] = True
        return act
    if pending:
        waiting = dict(
            step, next="wait", questions=pending, inbox_thread=card["inbox_thread"]
        )
        if thread is None:
            waiting["why"] = (
                "answers count only from the card's thread: pass it with --thread"
            )
        return waiting
    return dict(step, next="done")


def turn_text(record):
    """(text, why): the turn's text, or why its content cannot be compared.

    The content is a string or a list of blocks, and every text block must carry its text as
    a string: a damaged block is a refusal, never silently dropped.
    """
    message = record.get("message")
    content = message.get("content") if isinstance(message, dict) else None
    if isinstance(content, str):
        return content, None
    if not isinstance(content, list):
        return None, "the named message has no text content"
    texts = []
    for block in content:
        if not isinstance(block, dict):
            return None, "the named message has a damaged content block"
        if block.get("type") == "text":
            if not isinstance(block.get("text"), str):
                return None, "the named message has a damaged text block"
            texts.append(block["text"])
    return "".join(texts), None


UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
CHECKOUT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.realpath(__file__))))
# Claude Code wraps a paste as <pasted_content id="..."> ... </pasted_content id="...">: the
# closing tag carries the opening tag's id, which is what tells it apart from a literal tag
# in the pasted text. Any other tag that opens a raw turn, or another form of the paste tag
# (one without an id included), marks injected or unknown input (<hc ...>,
# <local-command-stdout>, <command-...>, <system-reminder>, <agent-message ...>,
# <task-notification> and the like), never typed words. Inside a paste every character,
# tags included, is the person's own pasted text and stays as it is.
PASTE_OPEN = re.compile(r'<pasted_content id="([^"<>]+)">')
LEADING_TAG = re.compile(r"\s*<\s*/?\s*([A-Za-z][\w:.-]*)")


def typed_turn_problem(record, session):
    """Why the record is not a typed human turn of the session in this checkout, or None."""
    origin = record.get("origin")
    if not (
        record.get("type") == "user"
        and record.get("turnOrigin") == "human"
        and isinstance(origin, dict)
        and origin.get("kind") == "human"
        and record.get("promptSource") == "typed"
        and not record.get("isSidechain")
        and not record.get("isMeta")
        and not record.get("isCompactSummary")
        and not record.get(
            "textNotTyped"
        )  # app-composed input, whatever else it claims
    ):
        return (
            "the named message is not a typed human turn"
            " (origin.kind human, promptSource typed)"
        )
    if record.get("sessionId") != session:
        return "the named message belongs to another session"
    cwd = record.get("cwd")
    # An empty or relative cwd would resolve against the verifier's own working directory.
    if not (isinstance(cwd, str) and "\x00" not in cwd and os.path.isabs(cwd)):
        return "the named message records no absolute working directory (cwd)"
    if os.path.realpath(cwd) != CHECKOUT:
        return "the named message was typed in another checkout, not this repository"
    return None


def typed_words(turn):
    """(words, why): the turn with each paste's wrapper taken out and its text left whole.

    A raw turn opens only with typed text or a paste's opening tag, and a paste's closing
    tag carries its opening tag's id; anything else is refused.
    """
    lead = LEADING_TAG.match(turn)
    if lead and not PASTE_OPEN.match(turn.lstrip()):
        return None, (
            f"the turn opens with <{lead.group(1)}>, an injected or unknown wrapper,"
            " not typed words"
        )
    parts, position = [], 0
    while True:
        opening = PASTE_OPEN.search(turn, position)
        if opening is None:
            parts.append(turn[position:])
            return "".join(parts), None
        ident = opening.group(1)
        closing = f'</pasted_content id="{ident}">'
        end = turn.find(closing, opening.end())
        if end < 0:
            return None, "a paste in the turn has no closing delimiter with its id"
        parts.append(turn[position : opening.start()])
        parts.append(turn[opening.end() : end])
        position = end + len(closing)


def verify_mandate(events, transcripts, mandate_key=None):
    """An integrity check of the handoff mandate's stored copy against the typed turn it names.

    The mandate is the one named by mandate_key, or the ledger's only one (see
    select_mandate). It detects drift between the copy and the transcript. It does not
    authenticate anyone: the ledger, the copy and the transcripts are all writable by the
    same OS user, and a verified mandate grants nothing. Verified only when:
    - the mandate is not closed;
    - its session and message ids are UUIDs naming exactly one transcript file under
      `transcripts`;
    - the copy's path is usable and names no .env* file, as given or resolved, before it
      is opened, and the copy matches its recorded SHA-256;
    - the transcript, read whole (an unterminated last line of a session still writing
      aside), holds the named message once, or only identical repeats of it;
    - that record is a typed human turn (type user, turnOrigin human, origin.kind human,
      promptSource typed; not textNotTyped, a sidechain, a meta record or a compaction
      summary) of that session, with an absolute recorded cwd that is this checkout;
    - its text blocks are intact, it opens with typed text or a paste wrapper, every paste
      wrapper closes with its own id, and the whole turn with the wrappers taken out (the
      pasted text left as it is) equals the copy, both stripped of surrounding whitespace.
    A message that arrived as a queued command is not such a record and never verifies. A
    missing file, a damaged block or a torn line gives a reason, not a traceback.
    """
    mandate = select_mandate(events, mandate_key)
    if mandate is None:
        return {"verified": False, "why": "no mandate recorded"}
    closed = find(events, "mandate_closed", mandate=mandate["key"])
    if closed is not None:
        return {
            "mandate": mandate["key"],
            "verified": False,
            "closed": True,
            "closed_at": closed["at"],
            "reason": closed["reason"],
            "why": "the mandate is closed",
        }
    src = mandate["source"]
    result = {"mandate": mandate["key"], "verified": False}
    session, message = (
        str(src.get("session", "")),
        str(src.get("transcript_message", "")),
    )
    if not (UUID.fullmatch(session) and UUID.fullmatch(message)):
        return dict(result, why="the session or message id is not a UUID")
    problem = path_problem(
        src["text_file"]
    )  # checked on the resolved path, before opening
    if problem:
        return dict(result, why=f"the stored copy is not read: {problem}")
    try:
        with open(os.path.expanduser(src["text_file"]), "rb") as f:
            stored = f.read()
        words = stored.decode("utf-8")
    except (OSError, ValueError) as error:  # ValueError: UnicodeDecodeError, a NUL
        return dict(
            result, why=f"the stored copy cannot be read ({type(error).__name__})"
        )
    if hashlib.sha256(stored).hexdigest() != src["sha256"]:
        return dict(result, why="the stored copy does not match its recorded SHA-256")
    root = os.path.realpath(transcripts)
    paths = [
        p
        for p in glob.glob(os.path.join(glob.escape(root), "*", session + ".jsonl"))
        if os.path.dirname(os.path.dirname(os.path.realpath(p))) == root
    ]
    if len(paths) != 1:
        return dict(
            result, why=f"{len(paths)} transcripts for the session, not exactly one"
        )
    problem = path_problem(
        paths[0]
    )  # a transcript symlinked to a .env file is not read
    if problem:
        return dict(result, why=f"the transcript is not read: {problem}")
    # The whole transcript is read, so that two different records under the named id are
    # seen. Only an unterminated last line, a session still writing, is passed over.
    matches = []
    try:
        with open(paths[0], "rb") as f:
            for number, line in enumerate(f, 1):
                if not line.strip():
                    continue
                try:
                    record = json.loads(line.decode("utf-8"))
                except ValueError:
                    if not line.endswith(b"\n"):
                        break
                    return dict(
                        result,
                        why=f"transcript line {number} is not a complete JSON record",
                    )
                if isinstance(record, dict) and record.get("uuid") == message:
                    matches.append(record)
    except OSError as error:
        return dict(
            result, why=f"the transcript cannot be read ({type(error).__name__})"
        )
    if not matches:
        return dict(result, why="the named message is not in the session's transcript")
    if any(match != matches[0] for match in matches[1:]):
        return dict(
            result,
            why=f"the transcript holds {len(matches)} different records"
            " for the named message",
        )
    return dict(result, **turn_check(matches[0], session, words, paths[0]))


def turn_check(record, session, words, transcript):
    problem = typed_turn_problem(record, session)
    if problem:
        return {"why": problem}
    turn, problem = turn_text(record)
    if problem:
        return {"why": problem}
    # Only the raw turn is checked for an injected wrapper: a paste wrapper marks text the
    # person pasted, and pasted text may open with tags of its own (a real pasted mandate
    # is sectioned with XML-style tags).
    whole, problem = typed_words(turn)
    if problem:
        return {"why": problem}
    whole = whole.strip()
    if not whole or words.strip() != whole:
        return {
            "why": "the stored copy is not the whole typed turn"
            " (paste wrapper tags aside)"
        }
    return {"verified": True, "transcript": transcript}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--ledger", default=os.environ.get("TARIFHUB_LEAD_LEDGER", DEFAULT_LEDGER)
    )
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("record")
    nxt = sub.add_parser("next")
    nxt.add_argument("--mandate")
    nxt.add_argument("--pr", required=True)
    nxt.add_argument("--head", required=True)
    nxt.add_argument("--thread")
    ver = sub.add_parser("verify-mandate")
    ver.add_argument("--mandate")
    ver.add_argument("--transcripts", default=os.path.expanduser("~/.claude/projects"))
    args = parser.parse_args(argv)
    try:
        result = run(args)
    except Refused as refusal:
        result = dict(refusal.fields, error=str(refusal))
        if refusal.line is not None:
            result["line"] = refusal.line
        print(json.dumps(result, sort_keys=True))
        sys.exit(2)
    print(json.dumps(result, sort_keys=True))
    if args.command == "verify-mandate":
        sys.exit(0 if result["verified"] else 1)


def read_json(path, what):
    problem = path_problem(path)
    if problem:
        raise Refused(f"{what} is refused: {problem}")
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError) as error:
        raise Refused(f"{what} {path} cannot be read as JSON ({error})") from None


def run(args):
    ledger = ledger_path(args.ledger)
    if args.command == "record":
        try:
            event = json.load(sys.stdin)
        except ValueError as error:
            raise Refused(f"stdin is not one JSON event ({error})") from None
        return record(ledger, event)
    if args.command == "verify-mandate":
        return verify_mandate(read(ledger), args.transcripts, args.mandate)
    thread = read_json(args.thread, "the thread file") if args.thread else None
    return next_step(read(ledger), str(args.pr), args.head, thread, args.mandate)


if __name__ == "__main__":
    main()
