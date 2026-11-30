"""Tests for tools/lead/handoff.py, the Lead's handoff ledger.

Standard library only; run with
    python3 -m unittest discover -s tools/lead -p 'test_*.py'
Every test works on a ledger in a temporary folder and on synthetic inputs: tools/lead/fixtures/
holds an invented mandate, a counted review, a card and its Inbox thread before and after an
answer, and the transcripts are built in the tests. No value comes from a real session. Nothing
here calls Codex, GitHub or the Inbox; handoff.py runs as a separate process, as the Lead runs it.
"""

import copy
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import unittest
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "handoff.py")
FIX = os.path.join(HERE, "fixtures")
MOVED = "1" * 40


def fixture(name):
    with open(os.path.join(FIX, name), encoding="utf-8") as f:
        return json.load(f)


REVIEW = fixture("review.json")
CANDIDATE = REVIEW["sha"]
PR = str(fixture("card.json")["pr"])


def synthetic_uuid(n):
    """A UUID-shaped id built at run time, so that no id literal sits in this file."""
    return str(uuid.UUID(int=n))


class Ledger:
    def __init__(self, folder):
        self.folder = folder
        self.path = os.path.join(folder, "ledger.jsonl")

    def call(self, *args, stdin=None, cwd=None):
        """Runs handoff.py once; returns (exit status, parsed stdout or None, stderr)."""
        proc = subprocess.run(
            [sys.executable, "-I", SCRIPT, "--ledger", self.path, *args],
            input=stdin,
            capture_output=True,
            text=True,
            cwd=cwd,
            check=False,
        )
        try:
            out = json.loads(proc.stdout)
        except ValueError:
            out = None
        return proc.returncode, out, proc.stderr

    def run(self, *args, stdin=None):
        code, out, err = self.call(*args, stdin=stdin)
        if code != 0 or out is None:
            raise AssertionError(f"handoff.py {args} exited {code}: {err}")
        return out

    def record(self, event):
        return self.run("record", stdin=json.dumps(event))

    def next(self, head, thread=None):
        args = ["next", "--pr", PR, "--head", head]
        if thread is not None:
            inbox_file = os.path.join(self.folder, "thread.json")
            with open(inbox_file, "w", encoding="utf-8") as f:
                json.dump(thread, f)
            args += ["--thread", inbox_file]
        return self.run(*args)

    def kinds(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path, encoding="utf-8") as f:
            return [json.loads(line)["kind"] for line in f if line.strip()]


class HandoffReplayTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(fixture("mandate.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def replay_until_card(self):
        self.ledger.record(
            started(1)
        )  # helper defined below, with the review-run tests
        self.ledger.record(REVIEW)
        self.ledger.record(fixture("card.json"))

    def test_a_fresh_candidate_needs_its_review_first(self):
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "run_review")

    def test_a_review_in_flight_is_not_started_again(self):
        self.ledger.record(started(1))
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "wait_review")

    def test_review_findings_are_resolved_before_any_card(self):
        self.ledger.record(REVIEW)  # the fixture's verdict: findings
        decision = self.ledger.next(CANDIDATE)
        self.assertEqual(decision["next"], "resolve_findings")
        self.assertEqual(decision["idempotency_key"], fixture("card.json")["key"])

    def test_a_passing_review_leads_to_exactly_one_card(self):
        self.ledger.record(dict(copy.deepcopy(REVIEW), verdict="pass"))
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "send_card")

    def test_a_duplicate_event_replays_neither_review_nor_card(self):
        # the same events delivered twice, as after a crash and a restart
        for _ in range(2):
            self.replay_until_card()
        kinds = self.ledger.kinds()
        self.assertEqual(kinds.count("review_started"), 1)
        self.assertEqual(kinds.count("review"), 1)
        self.assertEqual(kinds.count("card"), 1)
        decision = self.ledger.next(CANDIDATE, fixture("thread-pending.json"))
        self.assertEqual(decision["next"], "wait")

    def test_a_pending_answer_is_recovered_after_a_process_exit(self):
        self.replay_until_card()
        self.assertEqual(
            self.ledger.next(CANDIDATE, fixture("thread-pending.json"))["next"], "wait"
        )
        # The Lead process exits here. A new one reads the same ledger and the thread as the
        # Inbox now records it, with the answers sent.
        answered = fixture("thread-answered.json")
        card = fixture("card.json")
        seen = []
        while True:
            decision = self.ledger.next(CANDIDATE, answered)
            if decision["next"] != "act":
                break
            self.assertEqual(decision["sha"], CANDIDATE)
            self.assertEqual(
                decision["action"],
                card["questions"][decision["question"]][decision["answer"]],
            )
            self.assertTrue(decision["reply_message_id"])
            seen.append(decision["question"])
            self.ledger.record(
                {
                    "kind": "action",
                    "card": card["key"],
                    "question": decision["question"],
                    "action": decision["action"],
                    "sha": CANDIDATE,
                    "outcome": "done",
                }
            )
        self.assertTrue(seen)
        self.assertEqual(len(seen), len(set(seen)))  # each answer is acted on once
        self.assertIn(decision["next"], ("done", "wait"))

    def test_a_moved_head_voids_the_answers_and_asks_for_a_new_review(self):
        self.replay_until_card()
        decision = self.ledger.next(MOVED, fixture("thread-answered.json"))
        self.assertEqual(decision["next"], "run_review")
        self.assertEqual(decision["sha"], MOVED)
        self.assertEqual(decision["stale_cards"], [fixture("card.json")["key"]])


REPO = os.path.dirname(os.path.dirname(HERE))  # this checkout, as a transcript's cwd


class VerifyMandateTest(unittest.TestCase):
    """verify-mandate checks the stored copy of a mandate against the transcript itself.

    The records copy the key shapes of real Claude Code transcript records (a typed prompt,
    a slash command, an accepted suggestion, command output, a task notification, an agent
    turn); every text and id in them is invented.
    """

    SESSION = synthetic_uuid(0x5E55)
    # Long enough that a 90 % share rule would accept every wrapped case below.
    WORDS = " ".join(
        [
            "Synthetic typed turn for the test, no real words: fix and commit in the test PR."
        ]
        * 20
    )
    SHORT = "Synthetic short turn: commit the fix."
    LITERAL = (
        "Synthetic pasted text that quotes a wrapper:"
        " <pasted_content>an example</pasted_content> stays as pasted."
    )
    RESTRICTION = " Synthetic restriction: never push to any other branch."
    # The shape of a real pasted mandate (LIVE check, structure only): two newlines, an
    # opening tag with a four-character id, the person's pasted text, itself sectioned with
    # XML-style tags, then a closing tag that carries the same id. The names are invented.
    SECTIONS = (
        "<goal>\nSynthetic goal section, no real words: fix and commit in the test PR.\n"
        "</goal>\n<limits>\nSynthetic limits section: never push to any other branch.\n"
        "</limits>"
    )
    INJECTED = (
        '<hc from="child-terminal">',
        "<local-command-stdout>",
        "<command-message>",
        "<system-reminder>",
        '<agent-message from="worker">',
        "<task-notification>",
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.transcripts = os.path.join(self.tmp.name, "projects")
        os.makedirs(os.path.join(self.transcripts, "-synthetic-project"))
        self.ids, self.records = {}, []
        words, pasted = (
            self.WORDS,
            '<pasted_content id="9a8b">' + self.WORDS + '</pasted_content id="9a8b">',
        )
        self.add("typed", self.typed(pasted))
        self.add(
            "id-less",
            self.typed("<pasted_content>\n" + words + "\n</pasted_content>\n"),
        )
        self.add(
            "id-less-literal",
            self.typed("<pasted_content>\n" + self.LITERAL + "\n</pasted_content>\n"),
        )
        self.add("plain", self.typed(words))
        self.add(
            "attributes",
            self.typed(
                '<pasted_content id="1f2e">\n'
                + words
                + '\n</pasted_content id="1f2e">\n'
            ),
        )
        self.add(
            "unknown-form",
            self.typed(
                '<pasted_content lines="12">\n' + words + "\n</pasted_content>\n"
            ),
        )
        self.add(
            "literal-tags",
            self.typed(
                '<pasted_content id="2b3c">\n'
                + self.LITERAL
                + '\n</pasted_content id="2b3c">\n'
            ),
        )
        self.add("unclosed", self.typed('<pasted_content id="3c4d">\n' + words))
        self.add(
            "mismatched",
            self.typed(
                '<pasted_content id="4d5e">\n'
                + words
                + '\n</pasted_content id="5e6f">\n'
            ),
        )
        self.add("not-typed", self.typed(words, textNotTyped=True))
        blocks = [{"type": "text", "text": words}, {"type": "text"}]
        self.add(
            "missing-text",
            dict(self.typed(words), message={"role": "user", "content": blocks}),
        )
        self.add(
            "numeric-text",
            dict(
                self.typed(words),
                message={"role": "user", "content": [{"type": "text", "text": 5}]},
            ),
        )
        self.add("no-cwd", self.typed(words, cwd=""))
        self.add("dot-cwd", self.typed(words, cwd="."))
        self.add("conflicted", self.typed(words))
        changed = {"role": "user", "content": words + " Synthetic change."}
        self.records.append(dict(self.records[-1], message=changed))
        self.add("duplicated", self.typed(words))
        self.records.append(dict(self.records[-1]))
        self.add("short", self.typed(self.SHORT))
        self.add("restricted", self.typed(words + self.RESTRICTION))
        self.add(
            "elsewhere", self.typed(words, cwd=os.path.join(self.tmp.name, "other"))
        )
        self.add(
            "command",
            self.base(
                message={
                    "role": "user",
                    "content": "<command-message>synthetic is running</command-message>\n"
                    "<command-name>/synthetic</command-name>\n"
                    "<command-args>" + words + "</command-args>",
                },
                origin={"kind": "human"},
                turnOrigin="human",
            ),
        )
        self.add(
            "suggestion",
            self.base(
                message={"role": "user", "content": words},
                origin={"kind": "human"},
                promptSource="suggestion_accepted",
                turnOrigin="human",
            ),
        )
        self.add(  # command output: tagged human, no origin
            "stdout",
            self.base(
                message={
                    "role": "user",
                    "content": "<local-command-stdout>"
                    + words
                    + "</local-command-stdout>",
                },
                turnOrigin="human",
            ),
        )
        self.add(
            "task",
            self.base(
                message={
                    "role": "user",
                    "content": "<task-notification>" + words + "</task-notification>",
                },
                origin={"kind": "task-notification"},
                promptSource="system",
                turnOrigin="task_notification",
            ),
        )
        self.add(
            "agent",
            self.base(
                type="assistant",
                message={
                    "role": "assistant",
                    "content": [{"type": "text", "text": pasted}],
                },
            ),
        )
        self.add("bare", self.base(message={"role": "user", "content": pasted}))
        self.add("summary", self.typed(pasted, isCompactSummary=True))
        self.add("meta", self.typed(pasted, isMeta=True))
        self.add("sidechain", self.typed(pasted, isSidechain=True))
        for n, wrapper in enumerate(self.INJECTED):
            tag = wrapper[1:].split(" ")[0].rstrip(">")
            self.add(f"injected-{n}", self.typed(wrapper + words + f"</{tag}>"))
        self.add(
            "pasted-sections",
            self.typed(
                '\n\n<pasted_content id="0a1b">\n'
                + self.SECTIONS
                + '\n</pasted_content id="0a1b">\n'
            ),
        )
        self.add(
            "pasted-injected",
            self.typed(
                '<pasted_content id="7c6d"><hc from="child-terminal">'
                + words
                + '</hc></pasted_content id="7c6d">'
            ),
        )
        self.transcript = os.path.join(
            self.transcripts, "-synthetic-project", self.SESSION + ".jsonl"
        )
        with open(self.transcript, "w", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in self.records)
        self.text_file = os.path.join(self.tmp.name, "mandate.txt")
        self.ledger = Ledger(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def base(self, **extra):
        return dict(
            {
                "parentUuid": None,
                "isSidechain": False,
                "userType": "external",
                "entrypoint": "cli",
                "cwd": REPO,
                "sessionId": self.SESSION,
                "version": "0.0.0",
                "gitBranch": "main",
                "type": "user",
                "timestamp": "2026-01-01T00:00:00Z",
            },
            **extra,
        )

    def typed(self, text, **extra):
        return self.base(
            **dict(
                {
                    "message": {"role": "user", "content": text},
                    "origin": {"kind": "human"},
                    "promptSource": "typed",
                    "turnOrigin": "human",
                },
                **extra,
            )
        )

    def add(self, name, record):
        self.ids[name] = synthetic_uuid(len(self.records) + 1)
        self.records.append(dict(record, uuid=self.ids[name]))

    def verify(self, name="typed", words=None, session=None, cwd=None):
        words = self.WORDS if words is None else words
        with open(self.text_file, "w", encoding="utf-8") as f:
            f.write(words)
        message = self.ids.get(name, name)
        self.mandate_key = "mandate:" + message
        self.ledger.record(
            {
                "kind": "mandate",
                "key": self.mandate_key,
                "id": message,
                "pr": PR,
                "source": {
                    "session": session or self.SESSION,
                    "transcript_message": message,
                    "sha256": hashlib.sha256(words.encode()).hexdigest(),
                    "text_file": self.text_file,
                },
            }
        )
        return self.again(cwd=cwd)

    def again(self, cwd=None):
        # Subtests record several mandates in one ledger, so each check names its own.
        return self.ledger.call(
            "verify-mandate",
            "--mandate",
            self.mandate_key,
            "--transcripts",
            self.transcripts,
            cwd=cwd,
        )

    def assertVerified(self, result):
        code, out, err = result
        self.assertEqual((code, (out or {}).get("verified")), (0, True), out or err)

    def assertNotVerified(self, result, why=None):
        """Not verified, as one JSON object with a reason: never a traceback."""
        code, out, err = result
        self.assertNotIn("Traceback", err)
        self.assertIsInstance(out, dict, err)
        self.assertEqual((code, out.get("verified")), (1, False), out)
        if why is not None:
            self.assertIn(why, out.get("why", ""))

    def test_the_typed_turn_verifies(self):
        self.assertVerified(self.verify())

    def test_a_typed_turn_without_a_paste_wrapper_verifies(self):
        self.assertVerified(self.verify("plain"))

    def test_a_paste_wrapper_with_its_id_and_newlines_verifies(self):
        self.assertVerified(self.verify("attributes"))

    def test_an_unknown_paste_wrapper_form_does_not_verify(self):
        self.assertNotVerified(self.verify("unknown-form"), why="wrapper")

    def test_an_id_less_paste_wrapper_is_an_unknown_form(self):
        # Real pastes carry an id on both tags; without one the closing tag cannot be
        # told from a literal one in the pasted text.
        self.assertNotVerified(self.verify("id-less"), why="wrapper")

    def test_an_id_less_paste_cannot_pass_a_mangled_copy(self):
        mangled = (
            self.LITERAL.replace("</pasted_content>", "", 1) + "\n</pasted_content>"
        )
        self.assertNotVerified(
            self.verify("id-less-literal", words=mangled), why="wrapper"
        )

    def test_a_paste_keeps_its_own_text_whole(self):
        self.assertVerified(self.verify("literal-tags", words=self.LITERAL))

    def test_a_copy_without_the_pastes_own_tags_does_not_verify(self):
        stripped = self.LITERAL.replace("<pasted_content>", "").replace(
            "</pasted_content>", ""
        )
        self.assertNotVerified(self.verify("literal-tags", words=stripped), why="whole")

    def test_a_paste_without_its_closing_delimiter_does_not_verify(self):
        for name in ("unclosed", "mismatched"):
            with self.subTest(record=name):
                self.assertNotVerified(self.verify(name), why="closing")

    def test_a_record_marked_not_typed_does_not_verify(self):
        self.assertNotVerified(self.verify("not-typed"), why="not a typed human turn")

    def test_damaged_text_blocks_do_not_verify(self):
        for name in ("missing-text", "numeric-text"):
            with self.subTest(record=name):
                self.assertNotVerified(self.verify(name), why="text block")

    def test_a_record_without_an_absolute_working_directory_does_not_verify(self):
        for name in ("no-cwd", "dot-cwd"):
            with self.subTest(record=name):
                self.assertNotVerified(
                    self.verify(name, cwd=REPO), why="working directory"
                )

    def test_conflicting_records_for_the_named_message_do_not_verify(self):
        self.assertNotVerified(self.verify("conflicted"), why="records")

    def test_an_identical_repeat_of_the_named_record_verifies(self):
        self.assertVerified(self.verify("duplicated"))

    def test_an_unterminated_last_line_of_a_live_session_is_skipped(self):
        with open(self.transcript, "a", encoding="utf-8") as f:
            f.write('{"type": "user", "uuid": "partial')
        self.assertVerified(self.verify())

    def test_a_paste_whose_own_text_opens_with_a_tag_verifies(self):
        self.assertVerified(self.verify("pasted-sections", words=self.SECTIONS))

    def test_whatever_a_paste_holds_is_the_persons_own_paste(self):
        # Only the raw turn is checked for an injected wrapper: a paste wrapper marks text
        # the person pasted, so the tags inside it, an hc wrapper too, are part of the turn.
        pasted = '<hc from="child-terminal">' + self.WORDS + "</hc>"
        self.assertVerified(self.verify("pasted-injected", words=pasted))

    def test_a_short_typed_turn_stored_whole_verifies(self):
        self.assertVerified(self.verify("short", words=self.SHORT))

    def test_an_edited_copy_does_not_verify(self):
        self.verify()
        with open(self.text_file, "a", encoding="utf-8") as f:
            f.write(" And merges.")
        self.assertNotVerified(self.again())

    def test_an_agent_turn_does_not_verify(self):
        self.assertNotVerified(self.verify("agent"))

    def test_a_turn_without_its_origin_does_not_verify(self):
        self.assertNotVerified(self.verify("bare"))

    def test_a_summary_meta_or_sidechain_record_does_not_verify(self):
        for name in ("summary", "meta", "sidechain", "task"):
            with self.subTest(record=name):
                self.assertNotVerified(self.verify(name))

    def test_words_the_turn_does_not_contain_do_not_verify(self):
        self.assertNotVerified(self.verify(words=self.WORDS.replace("commit", "merge")))

    def test_a_short_fragment_of_the_turn_does_not_verify(self):
        self.assertNotVerified(self.verify(words="fix and commit"))

    def test_a_session_pattern_cannot_reach_other_transcripts(self):
        self.assertNotVerified(self.verify(session="*"))

    def test_a_closed_mandate_does_not_verify(self):
        self.assertVerified(self.verify())
        self.ledger.record(closure("mandate:" + self.ids["typed"]))
        code, out, _ = self.again()
        self.assertEqual((code, out["verified"], out.get("closed")), (1, False, True))
        self.assertEqual(out["reason"], closure()["reason"])

    def test_command_output_does_not_verify(self):
        self.assertNotVerified(self.verify("stdout"), why="not a typed human turn")

    def test_slash_command_arguments_do_not_verify(self):
        self.assertNotVerified(self.verify("command"), why="not a typed human turn")

    def test_an_accepted_suggestion_does_not_verify(self):
        self.assertNotVerified(self.verify("suggestion"), why="not a typed human turn")

    def test_a_turn_that_starts_with_an_injected_wrapper_does_not_verify(self):
        for n in range(len(self.INJECTED)):
            with self.subTest(record=f"injected-{n}"):
                self.assertNotVerified(self.verify(f"injected-{n}"), why="wrapper")

    def test_a_copy_that_leaves_out_part_of_the_turn_does_not_verify(self):
        self.assertNotVerified(self.verify("restricted"), why="whole")

    def test_a_turn_typed_in_another_checkout_does_not_verify(self):
        self.assertNotVerified(self.verify("elsewhere"), why="checkout")

    def test_a_missing_stored_copy_is_a_clean_refusal(self):
        self.assertVerified(self.verify())
        os.remove(self.text_file)
        self.assertNotVerified(self.again(), why="stored copy")

    def test_a_torn_transcript_line_is_a_clean_refusal(self):
        with open(self.transcript, encoding="utf-8") as f:
            content = f.read()
        with open(self.transcript, "w", encoding="utf-8") as f:
            f.write('{"type": "user", "uuid": "zz\n' + content)
        self.assertNotVerified(self.verify(), why="line 1")


class RefusalAsserts:
    def assertRefused(self, result, line=None):
        """A refusal is one JSON object with an error, exit status 2 and no traceback."""
        code, out, err = result
        self.assertEqual(code, 2, err)
        self.assertIsInstance(out, dict, err)
        self.assertIn("error", out)
        self.assertNotIn("Traceback", err)
        if line is not None:
            self.assertEqual(out.get("line"), line)
            self.assertIn(f"line {line}", out["error"])


class LedgerFileTest(RefusalAsserts, unittest.TestCase):
    """A damaged ledger file is refused by line; a missing final newline is completed."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.mandate_line = json.dumps(fixture("mandate.json"), sort_keys=True)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, text):
        with open(self.ledger.path, "w", encoding="utf-8") as f:
            f.write(text)

    def content(self):
        with open(self.ledger.path, encoding="utf-8") as f:
            return f.read()

    def test_a_torn_last_line_is_refused_and_named(self):
        review_line = json.dumps(REVIEW, sort_keys=True)
        self.write(self.mandate_line + "\n" + review_line[: len(review_line) // 2])
        before = self.content()
        self.assertRefused(
            self.ledger.call("next", "--pr", PR, "--head", CANDIDATE), line=2
        )
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(REVIEW)), line=2)
        self.assertRefused(self.ledger.call("verify-mandate"), line=2)
        self.assertEqual(self.content(), before)  # nothing appended after the torn line

    def test_a_damaged_line_inside_the_ledger_is_named(self):
        self.write(self.mandate_line + "\n" + "{not json\n" + self.mandate_line + "\n")
        self.assertRefused(
            self.ledger.call("next", "--pr", PR, "--head", CANDIDATE), line=2
        )

    def test_a_last_line_without_its_newline_gets_one_before_the_append(self):
        self.write(self.mandate_line)  # complete JSON, no final newline
        self.assertTrue(self.ledger.record(REVIEW)["recorded"])
        lines = self.content().split("\n")
        self.assertEqual(lines[-1], "")  # the file ends with a newline
        self.assertEqual(
            [json.loads(line)["kind"] for line in lines[:-1]], ["mandate", "review"]
        )
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "resolve_findings")


class ShaTest(RefusalAsserts, unittest.TestCase):
    """A SHA that keys an event or a query is exactly 40 lowercase hex characters."""

    BAD = (
        CANDIDATE[:7],
        CANDIDATE.upper(),
        CANDIDATE + "0",
        CANDIDATE[:-1],
        "g" * 40,
        "",
    )

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(fixture("mandate.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def card(self, sha):
        card = fixture("card.json")
        card["sha"] = sha
        card["key"] = f"{card['mandate']}:pr{card['pr']}:{sha}"
        return card

    def test_a_bad_sha_in_an_event_is_refused(self):
        for bad in self.BAD:
            events = (
                {"kind": "review_started", "sha": bad, "attempt": 1},
                dict(REVIEW, sha=bad),
                self.card(bad),
                {
                    "kind": "action",
                    "card": self.card(bad)["key"],
                    "question": "q-first",
                    "action": "record disposition: keep as is",
                },
            )
            for event in events:
                with self.subTest(sha=bad, kind=event["kind"]):
                    result = self.ledger.call("record", stdin=json.dumps(event))
                    self.assertRefused(result)
                    self.assertIn("40 lowercase hex", result[1]["error"])
        self.assertEqual(self.ledger.kinds(), ["mandate"])

    def test_a_bad_head_is_refused(self):
        self.ledger.record(REVIEW)
        for bad in self.BAD:
            with self.subTest(head=bad):
                self.assertRefused(self.ledger.call("next", "--pr", PR, "--head", bad))
        self.assertRefused(
            self.ledger.call("next", "--pr", PR + "x", "--head", CANDIDATE)
        )

    def test_a_padded_pr_number_is_refused(self):
        self.ledger.record(REVIEW)
        for bad in ("0" + PR, "0", "+" + PR, PR + " "):
            with self.subTest(pr=bad):
                self.assertRefused(
                    self.ledger.call("next", "--pr", bad, "--head", CANDIDATE)
                )
        card = dict(fixture("card.json"), pr="0" + PR)
        card["key"] = f"{card['mandate']}:pr0{PR}:{CANDIDATE}"
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(card)))

    def test_a_card_key_carries_the_cards_own_sha(self):
        card = self.card(CANDIDATE)
        card["key"] = card["key"].replace(CANDIDATE, MOVED)
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(card)))

    def test_a_hand_edited_sha_in_the_ledger_is_refused_by_line(self):
        edited = dict(REVIEW, sha=CANDIDATE.upper(), key="review:" + CANDIDATE.upper())
        with open(self.ledger.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(edited, sort_keys=True) + "\n")
        self.assertRefused(
            self.ledger.call("next", "--pr", PR, "--head", CANDIDATE), line=2
        )


NOT_COUNTED = dict(REVIEW, model="gpt-5.5", effort="high")


class CountedReviewTest(RefusalAsserts, unittest.TestCase):
    """Only a gpt-6.2-sol review at effort max counts; another run never blocks it."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(fixture("mandate.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_non_counted_review_does_not_block_the_counted_one(self):
        self.assertTrue(self.ledger.record(NOT_COUNTED)["recorded"])
        counted = self.ledger.record(REVIEW)
        self.assertTrue(counted["recorded"])
        decision = self.ledger.next(CANDIDATE)
        self.assertEqual(decision["next"], "resolve_findings")
        self.assertEqual(decision["review"], counted["key"])

    def test_a_non_counted_review_alone_is_not_a_review(self):
        self.ledger.record(NOT_COUNTED)
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "run_review")

    def test_the_counted_review_is_recorded_once(self):
        first, second = self.ledger.record(REVIEW), self.ledger.record(REVIEW)
        self.assertEqual((first["recorded"], second["recorded"]), (True, False))


def started(attempt, **extra):
    claim = {
        "kind": "review_started",
        "sha": CANDIDATE,
        "attempt": attempt,
        "run_dir": f"~/review-runs/{CANDIDATE}/{attempt}",
    }
    return dict(claim, **extra)


def ended(attempt, status):
    return {
        "kind": "review_ended",
        "sha": CANDIDATE,
        "attempt": attempt,
        "exit": status,
    }


class ReviewRunTest(RefusalAsserts, unittest.TestCase):
    """A review run is claimed per attempt; a dead or failed run is closed with review_ended."""

    RUN_DIR = "~/review-runs/" + CANDIDATE + "/1"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(fixture("mandate.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def step(self):
        return self.ledger.next(CANDIDATE)

    def test_a_dead_review_is_closed_and_a_new_attempt_claimed(self):
        self.assertEqual(
            (self.step()["next"], self.step()["attempt"]), ("run_review", 1)
        )
        self.assertTrue(
            self.ledger.record(started(1, run_dir=self.RUN_DIR))["recorded"]
        )
        waiting = self.step()
        self.assertEqual(waiting["next"], "wait_review")
        self.assertEqual((waiting["attempt"], waiting["run_dir"]), (1, self.RUN_DIR))
        # the run died with the lead process; its folder shows no result
        self.assertTrue(self.ledger.record(ended(1, 137))["recorded"])
        self.assertEqual(
            (self.step()["next"], self.step()["attempt"]), ("run_review", 2)
        )
        self.assertTrue(self.ledger.record(started(2))["recorded"])
        self.assertEqual(self.step()["next"], "wait_review")
        self.assertTrue(self.ledger.record(REVIEW)["recorded"])
        self.assertEqual(self.step()["next"], "resolve_findings")

    def test_a_non_counted_result_does_not_wedge_the_claim(self):
        self.ledger.record(started(1))
        self.assertTrue(self.ledger.record(NOT_COUNTED)["recorded"])
        self.assertTrue(self.ledger.record(ended(1, 0))["recorded"])
        self.assertEqual(
            (self.step()["next"], self.step()["attempt"]), ("run_review", 2)
        )
        self.ledger.record(started(2))
        self.assertTrue(self.ledger.record(REVIEW)["recorded"])
        self.assertEqual(self.step()["next"], "resolve_findings")

    def test_a_second_claim_while_one_is_open_is_not_recorded(self):
        self.assertTrue(self.ledger.record(started(1))["recorded"])
        self.assertFalse(self.ledger.record(started(1))["recorded"])  # a replay
        second = self.ledger.record(started(2))
        self.assertFalse(second["recorded"])
        self.assertIn("open", second["why"])
        self.assertEqual(self.ledger.kinds().count("review_started"), 1)
        self.assertEqual(
            (self.step()["next"], self.step()["attempt"]), ("wait_review", 1)
        )

    def test_no_claim_after_a_counted_review(self):
        self.ledger.record(REVIEW)
        claim = self.ledger.record(started(1))
        self.assertFalse(claim["recorded"])
        self.assertIn("counted review", claim["why"])

    def test_a_claim_names_the_attempt_next_gives(self):
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(started(2))))
        no_attempt = {"kind": "review_started", "sha": CANDIDATE}
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(no_attempt)))
        self.assertEqual(self.ledger.kinds(), ["mandate"])

    def test_review_ended_closes_a_recorded_claim_with_its_exit_status(self):
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(ended(1, 1))))
        self.ledger.record(started(1))
        no_status = {"kind": "review_ended", "sha": CANDIDATE, "attempt": 1}
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(no_status)))
        self.assertEqual(self.step()["next"], "wait_review")

    def test_a_failed_run_is_not_a_review(self):
        failed = dict(REVIEW, verdict="error")
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(failed)))
        self.assertEqual(self.step()["next"], "run_review")

    def test_every_claim_names_a_run_folder_a_resumed_lead_can_find(self):
        for bad in ("missing", None, "", "   ", "reviews/relative", 7):
            claim = (
                without(started(1), "run_dir")
                if bad == "missing"
                else started(1, run_dir=bad)
            )
            with self.subTest(run_dir=repr(bad)):
                self.assertRefused(self.ledger.call("record", stdin=json.dumps(claim)))
        self.assertEqual(self.ledger.kinds(), ["mandate"])
        home_relative = "~/review-runs/x/1"
        self.assertTrue(
            self.ledger.record(started(1, run_dir=home_relative))["recorded"]
        )
        self.assertEqual(self.step()["run_dir"], home_relative)
        self.ledger.record(ended(1, 1))
        absolute = os.path.join(self.tmp.name, "runs", "2")
        self.assertTrue(self.ledger.record(started(2, run_dir=absolute))["recorded"])
        self.assertEqual(self.step()["run_dir"], absolute)


def keyed(event):
    """A hand-written ledger line: the event with the key record would derive for it."""
    kind, sha = event["kind"], event.get("sha")
    if kind in ("review_started", "review_ended"):
        key = f"{kind}:{sha}#{event['attempt']}"
    elif kind == "review":
        key = f"review:{sha}:{event['model']}:{event['effort']}"
    elif kind == "mandate_closed":
        key = "mandate_closed:" + event["mandate"]
    else:
        key = event["key"]
    return dict(event, key=key)


def write_lines(path, events):
    """Appends lines as a damaged, hand-edited or partly restored ledger would hold them."""
    with open(path, "a", encoding="utf-8") as f:
        f.writelines(json.dumps(event, sort_keys=True) + "\n" for event in events)


def without(event, name):
    event = dict(event)
    event.pop(name, None)
    return event


class ReviewGateTest(RefusalAsserts, unittest.TestCase):
    """A review is a completed run, exit status 0 and its final result, or no review at all."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(MANDATE)

    def tearDown(self):
        self.tmp.cleanup()

    def record_refused(self, event):
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(event)))

    def test_a_run_without_exit_status_zero_is_never_a_review(self):
        for review in (dict(REVIEW, verdict="pass"), dict(NOT_COUNTED, verdict="pass")):
            variants = [without(review, "exit")] + [
                dict(review, exit=value)
                for value in (None, "0", 0.0, True, False, 137, 1, -9)
            ]
            for event in variants:
                label = repr(event.get("exit", "missing"))
                with self.subTest(model=review["model"], exit=label):
                    self.record_refused(event)
        self.assertEqual(self.ledger.kinds(), ["mandate"])
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "run_review")

    def test_a_run_without_its_final_result_is_never_a_review(self):
        for review in (dict(REVIEW, verdict="pass"), dict(NOT_COUNTED, verdict="pass")):
            variants = [without(review, "final")] + [
                dict(review, final=value) for value in (None, "", "   ", 7)
            ]
            for event in variants:
                label = repr(event.get("final", "missing"))
                with self.subTest(model=review["model"], final=label):
                    self.record_refused(event)
        self.assertEqual(self.ledger.kinds(), ["mandate"])

    def test_a_refused_run_leaves_the_review_key_free(self):
        self.ledger.call(
            "record", stdin=json.dumps(dict(REVIEW, verdict="pass", exit=137))
        )
        self.assertTrue(self.ledger.record(REVIEW)["recorded"])
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "resolve_findings")

    def test_a_failed_run_written_into_the_ledger_is_refused_by_line(self):
        write_lines(self.ledger.path, [keyed(dict(REVIEW, verdict="pass", exit=137))])
        self.assertRefused(
            self.ledger.call("next", "--pr", PR, "--head", CANDIDATE), line=2
        )

    def test_no_review_for_a_commit_whose_claims_all_ended(self):
        self.ledger.record(started(1))
        self.ledger.record(ended(1, 137))
        self.record_refused(REVIEW)
        self.assertEqual(self.ledger.next(CANDIDATE)["attempt"], 2)

    def test_no_review_ended_after_the_counted_review(self):
        self.ledger.record(started(1))
        self.ledger.record(REVIEW)
        self.record_refused(ended(1, 0))
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "resolve_findings")


class LedgerHistoryTest(RefusalAsserts, unittest.TestCase):
    """load applies the rules record applies: an impossible transition is refused by line."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(MANDATE)  # line 1

    def tearDown(self):
        self.tmp.cleanup()

    def assertRefusedAt(self, events, line):
        write_lines(self.ledger.path, [keyed(event) for event in events])
        self.assertRefused(
            self.ledger.call("next", "--pr", PR, "--head", CANDIDATE), line=line
        )

    def test_review_ended_without_its_claim(self):
        self.assertRefusedAt([ended(1, 1)], line=2)

    def test_a_claim_out_of_turn(self):
        self.assertRefusedAt([started(2)], line=2)

    def test_a_second_claim_while_one_is_open(self):
        self.assertRefusedAt([started(1), started(2)], line=3)

    def test_a_claim_after_the_counted_review(self):
        self.assertRefusedAt([REVIEW, started(1)], line=3)

    def test_a_review_after_every_claim_ended(self):
        self.assertRefusedAt([started(1), ended(1, 1), REVIEW], line=4)

    def test_review_ended_after_the_counted_review(self):
        self.assertRefusedAt([started(1), REVIEW, ended(1, 0)], line=4)

    def test_a_closure_without_its_mandate(self):
        self.assertRefusedAt([closure("mandate:unknown")], line=2)

    def test_the_same_event_twice(self):
        self.assertRefusedAt([started(1), started(1)], line=3)


def spawn(ledger_path, *args):
    """Starts handoff.py with its stdin still open: it waits there until release()."""
    return subprocess.Popen(
        [sys.executable, "-I", SCRIPT, "--ledger", ledger_path, *args],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )


def release(procs, stdin):
    for proc in procs:
        proc.stdin.write(stdin)
    for proc in procs:  # all at once, as a barrier
        proc.stdin.close()


def start(ledger_path, *args, stdin=""):
    """Starts handoff.py without waiting for it; stdin is written and closed at once."""
    proc = spawn(ledger_path, *args)
    release([proc], stdin)
    return proc


def finish(proc):
    out = proc.stdout.read()
    err = proc.stderr.read()
    proc.wait(timeout=60)
    proc.stdout.close()
    proc.stderr.close()
    return proc.returncode, out, err


class LedgerLockTest(unittest.TestCase):
    """record holds an exclusive fcntl lock on <ledger>.lock around its check and append."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(fixture("mandate.json"))

    def tearDown(self):
        self.tmp.cleanup()

    def assertWaitsForTheLock(self, *args, stdin=""):
        before = self.ledger.kinds()
        with open(self.ledger.path + ".lock", "a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            proc = start(self.ledger.path, *args, stdin=stdin)
            try:
                time.sleep(1.0)
                still_waiting = proc.poll() is None
                self.assertEqual(self.ledger.kinds(), before)
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
                code, out, err = finish(proc)
        self.assertTrue(
            still_waiting, f"handoff.py {args[0]} did not wait for the lock"
        )
        self.assertEqual(code, 0, err)
        return json.loads(out)

    def test_record_waits_for_the_ledger_lock(self):
        out = self.assertWaitsForTheLock("record", stdin=json.dumps(started(1)))
        self.assertTrue(out["recorded"])

    def test_next_waits_while_a_record_holds_the_lock(self):
        out = self.assertWaitsForTheLock("next", "--pr", PR, "--head", CANDIDATE)
        self.assertEqual(out["next"], "run_review")

    def test_concurrent_claims_record_the_key_once(self):
        # A long ledger widens the window between a writer's check and its append.
        mandate = json.dumps(fixture("mandate.json"), sort_keys=True)
        notes = "".join(
            json.dumps({"kind": "note", "key": f"note:{n}", "text": "padding"}) + "\n"
            for n in range(3000)
        )
        for trial in range(2):
            with self.subTest(trial=trial):
                path = os.path.join(self.tmp.name, f"race-{trial}.jsonl")
                with open(path, "w", encoding="utf-8") as f:
                    f.write(mandate + "\n" + notes)
                procs = [spawn(path, "record") for _ in range(16)]
                time.sleep(0.5)  # every process is up and blocked on its stdin
                release(procs, json.dumps(started(1)))
                results = [finish(proc) for proc in procs]
                self.assertEqual([code for code, _, _ in results], [0] * 16)
                recorded = sum(json.loads(out)["recorded"] for _, out, _ in results)
                with open(path, encoding="utf-8") as f:
                    claims = sum('"review_started"' in line for line in f)
                self.assertEqual((recorded, claims), (1, 1))


class LedgerAliasLockTest(unittest.TestCase):
    """A symlinked alias of the ledger takes the same lock as the ledger itself."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(MANDATE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_record_through_an_alias_waits_for_the_ledgers_lock(self):
        alias = os.path.join(self.tmp.name, "alias.jsonl")
        os.symlink(self.ledger.path, alias)
        before = self.ledger.kinds()
        with open(os.path.realpath(self.ledger.path) + ".lock", "a") as lock:
            fcntl.flock(lock.fileno(), fcntl.LOCK_EX)
            proc = start(alias, "record", stdin=json.dumps(started(1)))
            try:
                time.sleep(1.0)
                still_waiting = proc.poll() is None
                self.assertEqual(self.ledger.kinds(), before)
            finally:
                fcntl.flock(lock.fileno(), fcntl.LOCK_UN)
                code, out, err = finish(proc)
        self.assertTrue(still_waiting, "a record through an alias did not wait")
        self.assertEqual(code, 0, err)
        self.assertTrue(json.loads(out)["recorded"])


class LedgerKeyTest(RefusalAsserts, unittest.TestCase):
    """A key belongs to its kind: no event takes a key that an event of another kind needs."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(MANDATE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_note_cannot_take_the_closure_key(self):
        squatter = {"kind": "note", "key": closure()["key"], "text": "synthetic"}
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(squatter)))
        self.assertTrue(self.ledger.record(closure())["recorded"])
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "closed")
        note = {"kind": "note", "key": "note:synthetic", "text": "free bookkeeping"}
        self.assertTrue(self.ledger.record(note)["recorded"])

    def test_events_of_different_kinds_never_collide(self):
        card = fixture("card.json")
        message = card["key"][len("mandate:") :]
        source = dict(MANDATE["source"], transcript_message=message)
        crafted = dict(without(MANDATE, "key"), id=message, source=source)
        self.assertTrue(
            self.ledger.record(crafted)["recorded"]
        )  # its key is the card's
        self.ledger.record(started(1))
        self.ledger.record(REVIEW)
        self.assertTrue(self.ledger.record(card)["recorded"])


class LedgerLocationTest(RefusalAsserts, unittest.TestCase):
    """The ledger lives outside the checkout; a path into it is refused before any file exists."""

    NAME = "lead-ledger-test.jsonl"

    def setUp(self):
        self.inside = os.path.join(REPO, self.NAME)
        for path in (self.inside, self.inside + ".lock"):
            self.addCleanup(self.remove, path)

    @staticmethod
    def remove(path):
        if os.path.exists(path):
            os.remove(path)

    def in_checkout(self, *args, stdin="", env=None):
        proc = subprocess.run(
            [sys.executable, "-I", SCRIPT, *args],
            input=stdin,
            capture_output=True,
            text=True,
            cwd=REPO,
            env=env,
            check=False,
        )
        try:
            out = json.loads(proc.stdout)
        except ValueError:
            out = None
        return proc.returncode, out, proc.stderr

    def test_a_differently_cased_path_into_the_checkout_is_refused(self):
        swapped = REPO.swapcase()
        if not (os.path.exists(swapped) and os.path.samefile(swapped, REPO)):
            self.skipTest("the file system tells letter cases apart")
        ledger = os.path.join(swapped, self.NAME)
        self.assertRefused(
            self.in_checkout("--ledger", ledger, "record", stdin=json.dumps(MANDATE))
        )
        self.assertFalse(os.path.exists(self.inside))

    def test_a_ledger_path_inside_the_checkout_is_refused(self):
        mandate = json.dumps(MANDATE)
        for label, ledger in (("absolute", self.inside), ("relative", self.NAME)):
            with self.subTest(ledger=label):
                self.assertRefused(
                    self.in_checkout("--ledger", ledger, "record", stdin=mandate)
                )
                self.assertRefused(
                    self.in_checkout(
                        "--ledger", ledger, "next", "--pr", PR, "--head", CANDIDATE
                    )
                )
                self.assertFalse(os.path.exists(self.inside))
                self.assertFalse(os.path.exists(self.inside + ".lock"))
        env = dict(os.environ, TARIFHUB_LEAD_LEDGER=self.NAME)
        self.assertRefused(self.in_checkout("record", stdin=mandate, env=env))
        self.assertFalse(os.path.exists(self.inside))


class ProtectedPathTest(RefusalAsserts, unittest.TestCase):
    """No path the tool opens may name a .env* file. None is ever created here: the files
    named do not exist, and a symlink to one is left dangling."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.protected = os.path.join(self.tmp.name, ".env.synthetic")

    def tearDown(self):
        self.tmp.cleanup()

    def mandate(self, text_file):
        message = synthetic_uuid(0xA1)
        return {
            "kind": "mandate",
            "id": message,
            "pr": PR,
            "source": {
                "session": synthetic_uuid(0x5E55),
                "transcript_message": message,
                "sha256": hashlib.sha256(b"synthetic").hexdigest(),
                "text_file": text_file,
            },
        }

    def test_a_stored_copy_named_like_a_protected_file_is_refused(self):
        event = json.dumps(self.mandate(self.protected))
        self.assertRefused(self.ledger.call("record", stdin=event))

    def test_a_stored_copy_resolving_to_a_protected_file_is_not_read(self):
        link = os.path.join(self.tmp.name, "copy.txt")
        self.assertTrue(self.ledger.record(self.mandate(link))["recorded"])
        os.symlink(self.protected, link)  # dangling: the target is never created
        code, out, err = self.ledger.call(
            "verify-mandate", "--transcripts", self.tmp.name
        )
        self.assertEqual((code, out["verified"]), (1, False), err)
        self.assertIn("protected", out["why"])
        self.assertFalse(os.path.exists(self.protected))

    def test_an_inbox_read_or_ledger_named_like_a_protected_file_is_refused(self):
        self.ledger.record(self.mandate(os.path.join(self.tmp.name, "copy.txt")))
        result = self.ledger.call(
            "next", "--pr", PR, "--head", CANDIDATE, "--thread", self.protected
        )
        self.assertRefused(result)
        self.assertIn("protected", result[1]["error"])
        other = Ledger(self.tmp.name)
        other.path = os.path.join(self.tmp.name, ".env.ledger")  # next only reads it
        result = other.call("next", "--pr", PR, "--head", CANDIDATE)
        self.assertRefused(result)
        self.assertIn("protected", result[1]["error"])
        self.assertFalse(os.path.exists(other.path))

    def test_a_path_with_a_nul_character_is_refused(self):
        event = json.dumps(self.mandate("copy\u0000.txt"))
        self.assertRefused(self.ledger.call("record", stdin=event))

    def test_a_protected_name_in_any_letter_case_is_refused(self):
        upper = os.path.join(self.tmp.name, ".ENV.synthetic")  # never created
        self.assertRefused(
            self.ledger.call("record", stdin=json.dumps(self.mandate(upper)))
        )
        self.ledger.record(self.mandate(os.path.join(self.tmp.name, "copy.txt")))
        mixed = os.path.join(self.tmp.name, ".Env.read")  # never created
        result = self.ledger.call(
            "next", "--pr", PR, "--head", CANDIDATE, "--thread", mixed
        )
        self.assertRefused(result)
        self.assertIn("protected", result[1]["error"])

    def test_a_transcript_resolving_to_a_protected_file_is_not_read(self):
        copy = os.path.join(self.tmp.name, "copy.txt")
        with open(copy, "w", encoding="utf-8") as f:
            f.write("synthetic")
        self.ledger.record(self.mandate(copy))
        project = os.path.join(self.tmp.name, "projects", "-synthetic-project")
        os.makedirs(project)
        target = os.path.join(project, ".env.synthetic")  # never created
        os.symlink(target, os.path.join(project, synthetic_uuid(0x5E55) + ".jsonl"))
        code, out, err = self.ledger.call(
            "verify-mandate", "--transcripts", os.path.join(self.tmp.name, "projects")
        )
        self.assertEqual((code, out["verified"]), (1, False), err)
        self.assertIn("protected", out["why"])
        self.assertFalse(os.path.exists(target))


class AnswerSourceTest(unittest.TestCase):
    """An answer counts only from the card's thread read fresh; a ledger answer never acts."""

    CARD = fixture("card.json")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(fixture("mandate.json"))
        self.ledger.record(started(1))
        self.ledger.record(REVIEW)
        self.ledger.record(self.CARD)

    def tearDown(self):
        self.tmp.cleanup()

    def record_answer(self, answer, reply="ledger-reply-0001"):
        self.ledger.record(
            {
                "kind": "answer",
                "card": self.CARD["key"],
                "question": "q-first",
                "answer": answer,
                "reply_message_id": reply,
            }
        )

    def test_a_ledger_answer_alone_never_acts(self):
        self.record_answer("Change")
        decision = self.ledger.next(CANDIDATE)  # no thread read
        self.assertEqual(decision["next"], "wait")
        self.assertIn("q-first", decision["questions"])
        self.assertEqual(decision["inbox_thread"], self.CARD["inbox_thread"])

    def test_a_ledger_answer_missing_from_the_fresh_read_is_ignored(self):
        self.record_answer("Change")
        decision = self.ledger.next(CANDIDATE, fixture("thread-pending.json"))
        self.assertEqual(decision["next"], "wait")

    def test_a_ledger_answer_the_fresh_read_contradicts_is_refused(self):
        self.record_answer("Change")  # the thread read fresh says Keep
        decision = self.ledger.next(CANDIDATE, fixture("thread-answered.json"))
        self.assertEqual(decision["next"], "ask")
        self.assertEqual(
            (decision["answer"], decision["ledger_answer"]), ("Keep", "Change")
        )

    def test_the_answer_and_its_reply_id_come_from_the_thread(self):
        self.record_answer("Keep")
        decision = self.ledger.next(CANDIDATE, fixture("thread-answered.json"))
        self.assertEqual((decision["next"], decision["question"]), ("act", "q-first"))
        self.assertEqual(decision["reply_message_id"], "inbox-reply-0001")


def answered_thread(**changes):
    """The answered thread fixture with some of the card's questions changed."""
    thread = copy.deepcopy(fixture("thread-answered.json"))
    for question in thread["thread"]["messages"][0]["questions"]:
        question.update(changes.get(question["key"], {}))
    return thread


class InboxReadTest(RefusalAsserts, unittest.TestCase):
    """The card's thread is read whole; obsolete questions and unmapped answers give ask."""

    CARD = fixture("card.json")

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        for event in (fixture("mandate.json"), started(1), REVIEW, self.CARD):
            self.ledger.record(event)

    def tearDown(self):
        self.tmp.cleanup()

    def call_next(self, thread):
        path = os.path.join(self.tmp.name, "read.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(thread, f)
        return self.ledger.call(
            "next", "--pr", PR, "--head", CANDIDATE, "--thread", path
        )

    def assertStep(self, result, step, question):
        code, out, err = result
        self.assertEqual(code, 0, err)
        self.assertEqual((out["next"], out.get("question")), (step, question), out)
        return out

    def test_a_summary_read_without_reply_ids_is_refused(self):
        summary = answered_thread()
        for question in summary["thread"]["messages"][0]["questions"]:
            del question["sent_reply_id"]
        result = self.call_next(summary)
        self.assertRefused(result)
        self.assertIn("format: full", result[1]["error"])

    def test_a_read_that_lacks_the_card_is_refused(self):
        summary = fixture("thread-answered.json")
        summary["thread"]["earlier"] = summary["thread"]["messages"][:1]
        summary["thread"]["messages"] = summary["thread"]["messages"][1:]
        result = self.call_next(summary)
        self.assertRefused(result)
        self.assertIn("format: full", result[1]["error"])

    def test_a_snapshot_of_the_wrong_shape_is_refused(self):
        content_array = [{"type": "text", "text": "Synthetic content block."}]
        for label, snapshot in (
            ("content array", content_array),
            ("thread a list", {"thread": []}),
            ("messages a string", {"thread": {"messages": "synthetic"}}),
            ("message a number", {"thread": {"messages": [7]}}),
        ):
            with self.subTest(snapshot=label):
                self.assertRefused(self.call_next(snapshot))

    def test_an_obsolete_question_gives_ask(self):
        for label, change in (
            ("superseded", {"state": "superseded"}),
            ("closed", {"state": "closed"}),
            ("superseded_by", {"superseded_by": "q-newer"}),
            ("orphaned", {"orphaned": True}),
        ):
            with self.subTest(marker=label):
                out = self.assertStep(
                    self.call_next(answered_thread(**{"q-first": change})),
                    "ask",
                    "q-first",
                )
                self.assertIn("reconcile", out["why"])

    def test_a_sent_answer_without_a_single_choice_gives_ask(self):
        for label, answer in (
            ("other", {"selected": [], "other": "Synthetic other answer."}),
            ("two choices", {"selected": ["Keep", "Change"]}),
            ("no answer", None),
        ):
            with self.subTest(answer=label):
                thread = answered_thread(**{"q-first": {"answer": answer}})
                self.assertStep(self.call_next(thread), "ask", "q-first")

    def test_an_unsent_question_waits_without_blocking_the_others(self):
        unsent = {"state": "open", "answer": None, "sent_reply_id": None}
        thread = answered_thread(**{"q-first": unsent})
        self.assertStep(self.call_next(thread), "act", "q-second")

    def action(self, outcome):
        event = {
            "kind": "action",
            "card": self.CARD["key"],
            "question": "q-first",
            "action": self.CARD["questions"]["q-first"]["Keep"],
        }
        return event if outcome is None else dict(event, outcome=outcome)

    def test_a_failed_action_does_not_clear_its_question(self):
        self.assertTrue(self.ledger.record(self.action("failed"))["recorded"])
        out = self.assertStep(
            self.call_next(fixture("thread-answered.json")), "act", "q-first"
        )
        self.assertTrue(out.get("failed_before"))
        self.assertTrue(self.ledger.record(self.action("done"))["recorded"])
        self.assertStep(
            self.call_next(fixture("thread-answered.json")), "act", "q-second"
        )

    def test_an_action_names_its_outcome(self):
        for outcome in (None, "", "partial", 1):
            with self.subTest(outcome=repr(outcome)):
                self.assertRefused(
                    self.ledger.call("record", stdin=json.dumps(self.action(outcome)))
                )


MANDATE = fixture("mandate.json")


def closure(mandate_key=MANDATE["key"]):
    return {
        "kind": "mandate_closed",
        "key": "mandate_closed:" + mandate_key,
        "mandate": mandate_key,
        "at": "2026-01-02T00:00:00Z",
        "reason": "synthetic closure: the batch ends here",
    }


class MandateClosureTest(RefusalAsserts, unittest.TestCase):
    """mandate_closed ends a mandate: next answers closed, never a work step."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(MANDATE)
        self.ledger.record(started(1))
        self.ledger.record(REVIEW)

    def tearDown(self):
        self.tmp.cleanup()

    def test_a_closed_mandate_gets_no_work_step(self):
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "resolve_findings")
        self.assertTrue(self.ledger.record(closure())["recorded"])
        for head in (CANDIDATE, MOVED):
            decision = self.ledger.next(head)
            self.assertEqual(decision["next"], "closed")
            self.assertEqual(decision["closed_at"], "2026-01-02T00:00:00Z")
            self.assertEqual(decision["reason"], closure()["reason"])

    def test_recording_the_mandate_again_does_not_reopen_it(self):
        self.ledger.record(closure())
        self.assertFalse(self.ledger.record(MANDATE)["recorded"])
        same_turn = dict(MANDATE, id="another-id", key="mandate:another-id")
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(same_turn)))
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "closed")

    def test_a_closure_names_a_recorded_mandate(self):
        self.assertRefused(
            self.ledger.call("record", stdin=json.dumps(closure("mandate:unknown")))
        )
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "resolve_findings")

    def test_a_misspelt_kind_is_refused_not_ignored(self):
        misspelt = dict(closure(), kind="mandate_close")
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(misspelt)))

    def test_a_new_mandate_after_a_closure_is_its_own(self):
        self.ledger.record(closure())
        source = dict(MANDATE["source"], transcript_message="synthetic-message-0002")
        newer = {
            "kind": "mandate",
            "id": "synthetic-message-0002",
            "pr": PR,
            "source": source,
        }
        self.assertTrue(self.ledger.record(newer)["recorded"])
        decision = self.ledger.run(
            "next",
            "--mandate",
            "mandate:synthetic-message-0002",
            "--pr",
            PR,
            "--head",
            CANDIDATE,
        )
        self.assertEqual(decision["next"], "resolve_findings")


OTHER_PR = "5151"


class MandateBindingTest(RefusalAsserts, unittest.TestCase):
    """next and verify-mandate work on the handoff's own mandate, and only for its PR."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        # Handoff A: PR 4242, reviewed, carded, then closed. Handoff B: a newer mandate.
        for event in (MANDATE, started(1), REVIEW, fixture("card.json"), closure()):
            self.ledger.record(event)
        source = dict(MANDATE["source"], transcript_message="synthetic-message-0002")
        self.newer = {
            "kind": "mandate",
            "id": "synthetic-message-0002",
            "pr": OTHER_PR,
            "source": source,
        }
        self.ledger.record(self.newer)

    def tearDown(self):
        self.tmp.cleanup()

    def next_for(self, *mandate, pr=PR, head=CANDIDATE):
        return self.ledger.call("next", *mandate, "--pr", pr, "--head", head)

    def test_several_mandates_need_the_handoffs_own(self):
        result = self.next_for()
        self.assertRefused(result)
        listing = {m["key"]: (m["pr"], m["closed"]) for m in result[1]["mandates"]}
        self.assertEqual(
            listing,
            {
                MANDATE["key"]: (PR, True),
                "mandate:synthetic-message-0002": (OTHER_PR, False),
            },
        )
        self.assertRefused(self.ledger.call("verify-mandate"))

    def test_the_handoff_named_is_the_one_served(self):
        code, out, err = self.next_for("--mandate", MANDATE["key"])
        self.assertEqual((code, out["next"]), (0, "closed"), err)
        code, out, err = self.ledger.call("verify-mandate", "--mandate", MANDATE["key"])
        self.assertEqual((code, out.get("closed")), (1, True), err)

    def test_a_mandate_serves_only_its_own_pr(self):
        self.assertRefused(self.next_for("--mandate", "mandate:synthetic-message-0002"))
        code, out, err = self.next_for(
            "--mandate", "mandate:synthetic-message-0002", pr=OTHER_PR, head=MOVED
        )
        self.assertEqual((code, out["next"]), (0, "run_review"), err)

    def test_an_unknown_mandate_is_refused(self):
        self.assertRefused(self.next_for("--mandate", "mandate:unknown"))

    def test_a_mandate_names_its_pr(self):
        source = dict(MANDATE["source"], transcript_message="synthetic-message-0003")
        bare = {"kind": "mandate", "id": "synthetic-message-0003", "source": source}
        self.assertRefused(self.ledger.call("record", stdin=json.dumps(bare)))


class SingleMandateTest(RefusalAsserts, unittest.TestCase):
    """With one mandate --mandate may be left out, but the mandate still serves only its PR."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.ledger = Ledger(self.tmp.name)
        self.ledger.record(MANDATE)

    def tearDown(self):
        self.tmp.cleanup()

    def test_another_pr_is_refused(self):
        self.assertRefused(
            self.ledger.call("next", "--pr", OTHER_PR, "--head", CANDIDATE)
        )
        self.assertEqual(self.ledger.next(CANDIDATE)["next"], "run_review")


# Built with "+" so that neither this file nor a formatter joining literals matches itself.
DISCLOSURE_PATTERNS = {
    "a home path": re.escape("/Us" + "ers/"),
    "the live state folder": re.escape(".local/state/" + "tarifhub-lead"),
    "a UUID": "[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-",
    "an Inbox message id": "ms" + "g_",
    "an Inbox thread id": "thre" + "ad_",
    "an Inbox project id": "pr" + "j_",
    "an Inbox attachment id": "at" + "t_",
    "a local URL": "local" + "host|127" + r"\.0\.0\.1",
}
DOCUMENTED_LEDGER = "~/.local/state/" + "tarifhub-lead/ledger.jsonl"


class DisclosureTest(unittest.TestCase):
    """No file in tools/lead carries a real identifier, a home path or a local URL.

    The patterns are assembled from fragments, so this file does not match itself. The one
    allowed hit is the documented default ledger location in handoff.py. A hit is reported by
    file, line and kind only, never with the matched text.
    """

    maxDiff = None

    def test_no_real_identifier_home_path_or_local_url(self):
        hits = []
        for folder, dirs, files in os.walk(HERE):
            dirs[:] = sorted(d for d in dirs if d != "__pycache__")
            for name in sorted(files):
                path = os.path.join(folder, name)
                rel = os.path.relpath(path, HERE)
                with open(path, encoding="utf-8", errors="replace") as f:
                    for number, line in enumerate(f, 1):
                        for label, pattern in DISCLOSURE_PATTERNS.items():
                            if not re.search(pattern, line):
                                continue
                            if (
                                label == "the live state folder"
                                and rel == "handoff.py"
                                and DOCUMENTED_LEDGER in line
                            ):
                                continue
                            hits.append(f"{rel}:{number}: {label}")
        self.assertEqual(hits, [])


if __name__ == "__main__":
    unittest.main()
