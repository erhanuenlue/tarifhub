"""Offline tests of the second judge (#184): what is released, how a quote is compared, what a call
holds, and that a verdict can only withhold. No provider is called: answers are built here."""

from __future__ import annotations

import ast
import html
import json
import sys
import unicodedata
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import claim_verifier as cv
import facts_runs
import gate_replay
import generation
import judge_v2 as jv
import passage_replay

PID, OTHER = "2026-07-01/p9/s9.9/1", "2026-07-01/p9/s9.9/2"
TEXT = "Der Tarif sinkt um 5 TP, sofern A > B & C gilt; die Kosten- und Leistungsdaten bleiben."


def record(text: str = TEXT, pid: str = PID, **fields) -> dict:
    return {
        "passage_id": pid,
        "edition": "2026-07-01",
        "page": 9,
        "section": "9.9",
        "section_title": "Nur im Abschnittstitel",
        "document_title": "Nur im Dokumenttitel",
        "text": text,
        **fields,
    }


def envelopes(*records: dict) -> dict[str, str]:
    return {r["passage_id"]: generation._passage(r) for r in records or (record(),)}


CHECKS = list(jv.schema("b")["properties"]["pruefpunkte"]["properties"])


def answer(form: str, urteil: str = "belegt", belege=((PID, "Der Tarif sinkt um 5 TP"),), **more):
    out = {
        "urteil": urteil,
        "begruendung": "Begründung.",
        "belege": [{"id": i, "zitat": z} for i, z in belege],
        "grenzfall": False,
    }
    if form == "b":
        out |= {"einschraenkungen": [], "pruefpunkte": dict.fromkeys(CHECKS, "supported")}
    return out | more


def judged(form: str, given, error: str | None = None, sources=None) -> jv.Verdict:
    text = given if isinstance(given, str) or given is None else json.dumps(given)
    return jv.read(text, error, form, sources or envelopes())


# --- the release rule ----------------------------------------------------------------------------

WITHHELD = {
    "teilweise": (dict(urteil="teilweise"), None, "judge_partly"),
    "unbelegt": (dict(urteil="unbelegt", belege=()), None, "judge_unsupported"),
    "no quote": (dict(belege=()), None, "judge_quote_invalid"),
    "a passage that is not cited": (
        dict(belege=((OTHER, "Der Tarif sinkt um 5 TP"),)),
        None,
        "judge_quote_invalid",
    ),
    "one of two quotes is not there": (
        dict(belege=((PID, "Der Tarif sinkt um 5 TP"), (PID, "Der Tarif steigt"))),
        None,
        "judge_quote_invalid",
    ),
    "a quote of the document title": (
        dict(belege=((PID, "Nur im Dokumenttitel"),)),
        None,
        "judge_quote_invalid",
    ),
    "a quote of the section title": (
        dict(belege=((PID, "Nur im Abschnittstitel"),)),
        None,
        "judge_quote_invalid",
    ),
    "an empty quote": (dict(belege=((PID, " \n "),)), None, "judge_quote_invalid"),
    "a timeout": (None, "timeout", "judge_no_verdict"),
    "a truncated answer": (dict(), "truncated", "judge_no_verdict"),
}


@pytest.mark.parametrize("form", jv.FORMS)
def test_only_a_supported_verdict_with_valid_quotes_is_released(form):
    found = judged(form, answer(form))

    assert (found.released, found.cause) == (True, None)


@pytest.mark.parametrize("form", jv.FORMS)
@pytest.mark.parametrize("case", WITHHELD, ids=str)
def test_everything_else_is_withheld_with_its_cause(form, case):
    changed, error, cause = WITHHELD[case]
    given = None if changed is None else answer(form, **changed)

    found = judged(form, given, error)

    assert (found.released, found.cause) == (False, cause)


@pytest.mark.parametrize("form", jv.FORMS)
@pytest.mark.parametrize(
    "broken",
    [
        "{",
        "[]",
        {"urteil": "belegt"},
        {"urteil": "bestätigt"},
        {"zusatz": 1},
        {"grenzfall": "nein"},
        {"belege": [{"id": PID}]},
    ],
    ids=str,
)
def test_an_answer_that_fails_the_schema_is_no_verdict(form, broken):
    given = broken
    if isinstance(broken, dict) and broken != {"urteil": "belegt"}:
        given = answer(form) | broken

    found = judged(form, given)

    assert (found.released, found.cause, found.error) == (
        False,
        "judge_no_verdict",
        "invalid_output",
    )


def test_a_check_point_never_changes_the_release_and_counts_as_a_contradiction():
    points = dict.fromkeys(CHECKS, "supported") | {CHECKS[2]: "unsupported"}
    dropped = [{"zitat": "sofern A > B & C gilt", "art": "bedingung", "status": "dropped"}]

    by_point = judged("b", answer("b", pruefpunkte=points))
    by_phrase = judged("b", answer("b", einschraenkungen=dropped))

    assert by_point.released and by_phrase.released
    assert jv.deviations(by_point.answer) == [CHECKS[2]]
    assert jv.deviations(by_phrase.answer) == ["einschraenkungen"]
    assert jv.deviations(judged("b", answer("b")).answer) == []


# --- the comparison of a quote with its passage ---------------------------------------------------


def outcome(quote: str, text: str) -> tuple[str, str | None]:
    (found,) = jv.quotes([{"id": PID, "zitat": quote}], envelopes(record(text)))
    return found["outcome"], found["form"]


def test_the_three_outcomes_and_the_form_the_judge_copied():
    assert outcome("sofern A > B & C gilt", TEXT) == ("verbatim", "text")
    assert outcome("sofern A &gt; B &amp; C gilt", TEXT) == ("verbatim", "escaped")
    assert outcome("sofern  A >\nB & C", TEXT) == ("normalised", "text")
    assert outcome("sofern A < B", TEXT) == ("not_found", None)
    decomposed = unicodedata.normalize("NFD", "für Ärzte")
    assert outcome(decomposed, "Gilt für Ärzte.") == ("normalised", "text")


def test_a_hyphen_at_a_line_end_is_never_joined():
    for broken, seen, joined in (
        ("Labor-\nanalysen", "Labor- analysen", "Laboranalysen"),
        ("Kosten-\nübernahme", "Kosten- übernahme", "Kostenübernahme"),
    ):
        assert outcome(seen, f"Die {broken} bleibt.") == ("normalised", "text")
        assert outcome(joined, f"Die {broken} bleibt.") == ("not_found", None)
    assert outcome("Kosten- und Leistungsdaten", "Kosten-\nund Leistungsdaten") == (
        "normalised",
        "text",
    )


@pytest.mark.parametrize(
    "kept, other",
    [
        ("8 – 10", "8-10"),
        ("-5 TP", "5 TP gekürzt"),
        ("-5 TP", "−5 TP"),
        ("4707.10/.20", "4707.10/4707.20"),
        ("sFlt-1/PlGF", "sFlt‑1/PlGF"),
        ("22,0 %", "22.0 %"),
        ("«fee»", '"fee"'),
        ("10²", "102"),
    ],
)
def test_signs_stay_untouched(kept, other):
    assert outcome(kept, f"Wert: {kept} laut Tabelle") == ("verbatim", "text")
    assert outcome(other, f"Wert: {kept} laut Tabelle") == ("not_found", None)


def test_the_table_header_is_no_passage_text():
    held = envelopes(record(context="Bezeichnung Kürzung"))
    (found,) = jv.quotes([{"id": PID, "zitat": "Bezeichnung Kürzung"}], held)

    assert found["outcome"] == "not_found"
    assert jv.body(held[PID]) == html.escape(TEXT, quote=False)


def test_no_module_of_the_judge_uses_nfkc():
    for name in ("judge_v2.py", "judge_runs.py"):
        assert "NFKC" not in Path(jv.__file__).with_name(name).read_text(encoding="utf-8")


# --- causes and groups ----------------------------------------------------------------------------


def test_every_cause_has_exactly_one_group_or_its_own_name():
    grouped = [c for causes in jv.GROUPS.values() for c in causes]

    assert len(grouped) == len(set(grouped))
    assert set(grouped) == set(answer_gate.REASONS) | set(jv.CAUSES) | set(answer_gate.RETIRED)
    assert {cause: jv.group(cause) for cause in grouped} == {
        "uncited": "citation_mismatch",
        "citation_unrelated": "citation_mismatch",
        "place_not_cited": "citation_mismatch",
        "no_checked_place": "citation_mismatch",
        "judge_quote_invalid": "citation_mismatch",
        "foreign_reason": "citation_mismatch",
        "unclear_reason": "citation_mismatch",
        "foreign_section": "citation_mismatch",
        "unclear_subject": "citation_mismatch",
        "number_not_in_citation": "numeric_mismatch",
        "uncheckable": "numeric_mismatch",
        "not_in_named_passage": "numeric_mismatch",
        "says_nothing": "semantic_unsupported",
        "source_contradicts": "semantic_unsupported",
        "judge_unsupported": "semantic_unsupported",
        "judge_partly": "semantic_partial",
        "call_failed": "technical_error",
        "no_judge_answered": "technical_error",
        "no_key": "technical_error",
        "switched_off": "technical_error",
        "not_configured": "technical_error",
        "not_judged": "technical_error",
        "judge_no_verdict": "technical_error",
        "contradicts_brief": "contradicts_brief",  # in records before #207
        "brief_unconfirmed": "contradicts_brief",
        "code_judge_disagree": "code_judge_disagree",
        "judges_disagree": "judges_disagree",
        "missing_evidence": "missing_evidence",
    }
    with pytest.raises(KeyError):
        jv.group("a new cause")


# --- one-sided by construction --------------------------------------------------------------------

SAID = {
    "yes": jv.Verdict(answer("a"), None, (), True, None),
    "partly": jv.Verdict(answer("a", "teilweise"), None, (), False, "judge_partly"),
    "no verdict": jv.Verdict(None, "timeout", (), False, "judge_no_verdict"),
    "not asked": None,
}


def recorded() -> list[tuple[str, dict, list[dict]]]:
    """Every recorded live run with an answer: its name, the answer, the gate's rows."""
    cuts, out = passage_replay.inputs(), []
    live = passage_replay.live_runs()
    for run_id, run in {**passage_replay.recorded_runs(), **live}.items():
        gated = gate_replay.replay(
            run["answer"],
            ("4700.00",),
            run["supplied"],
            gate_replay.recorded(run["verdicts"]),
            records=cuts["after" if run_id in live else "before"],
        )
        out.append((run_id, run["answer"], gated.protocol["gate"]["statements"]))
    for run in facts_runs.runs():
        if run["outcome"] == "answer":
            out.append((run["run_id"], run["answer"], run["gate"]["statements"]))
    return out


RECORDED = recorded()


@pytest.mark.parametrize("shift", range(len(SAID)))
def test_new_verdicts_never_release_and_never_change_who_confirmed(shift):
    """Every recorded statement under every state of a new verdict, the states in turn."""
    kinds = list(SAID.values())
    withheld = kept = 0
    for _, given, rows in RECORDED:
        verdicts = {
            (r["where"], r["index"]): v
            for n, r in enumerate(rows)
            if (v := kinds[(n + shift) % len(kinds)]) is not None
        }
        for before, after in zip(rows, jv.on_top(given, rows, verdicts), strict=True):
            assert after["confirmed_by"] == before["confirmed_by"]
            assert before["released"] or not after["released"]
            assert (after["cause"] is None) == after["released"]
            withheld += before["released"] and not after["released"]
            kept += after["released"]
    assert withheld > 50 and kept > 50  # the control: both happen


def test_a_statement_the_code_confirmed_is_never_put_to_the_verdict():
    brief = [(a, r) for _, a, rows in RECORDED for r in rows if r["confirmed_by"] == "brief"]
    assert len(brief) > 20

    class Never(dict):
        def get(self, key, default=None):
            raise AssertionError(f"{key} was looked up")

    for given, row in brief:
        (after,) = jv.on_top(given, [row], Never())
        assert after["released"]


def test_a_judged_statement_without_a_verdict_is_withheld():
    given = {"claims": [{"text": "x", "citations": [PID]}], "missing_evidence": []}
    row = {"where": "claims", "index": 0, "released": True, "confirmed_by": "judges", "cause": None}

    (after,) = jv.on_top(given, [row], {})

    assert (after["released"], after["cause"]) == (False, "judge_no_verdict")


def test_a_supported_verdict_is_no_confirmation_for_the_strict_policy():
    """Behind the product's Judge protocol the new judge hands back no probability, so even where
    it stands among today's judges it confirms nothing."""
    judge = jv.SemanticJudge(jv.variants()["V1a"], "key", scripted([chat(answer("a"))] * 9))
    item = cv.Item("claims", 0, "Der Tarif sinkt um 5 TP.", ((PID,),))

    (run,) = cv.run_judges([judge], [item], envelopes())

    assert run.verdicts["claims:0"].released
    seen = cv.verdict(item, run.readings["claims:0"], judge.threshold)
    assert seen.relation is None
    assert cv.decide({judge.name: seen})[0] == "unconfirmed"


# --- the call ---------------------------------------------------------------------------------------


def scripted(replies: list) -> httpx.Client:
    """A client that answers each request with the next reply and keeps what was sent."""
    sent, left = [], list(replies)

    def handle(request: httpx.Request) -> httpx.Response:
        sent.append((request, json.loads(request.content)))
        reply = left.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    client = httpx.Client(transport=httpx.MockTransport(handle))
    client.sent = sent
    return client


def chat(given, finish: str = "stop", model: str = "gpt-6.3-astra", refusal=None) -> httpx.Response:
    text = given if isinstance(given, str) else json.dumps(given)
    return httpx.Response(
        200,
        json={
            "id": "chatcmpl-1",
            "model": model,
            "choices": [
                {"finish_reason": finish, "message": {"content": text, "refusal": refusal}}
            ],
            "usage": {
                "prompt_tokens": 1000,
                "completion_tokens": 500,
                "prompt_tokens_details": {"cached_tokens": 10},
                "completion_tokens_details": {"reasoning_tokens": 400},
            },
        },
    )


def interaction(given, status: str = "completed", model: str = "gemini-4-carbon") -> httpx.Response:
    """A streamed reply as the Interactions API sends it: the text in pieces, the tokens at the
    end."""
    text = given if isinstance(given, str) else json.dumps(given)
    head = {"id": "int-1", "model": model}
    events = [
        {"event_type": "interaction.created", "interaction": head | {"status": "in_progress"}},
        {"event_type": "step.start", "index": 0, "step": {"type": "thought"}},
        {
            "event_type": "step.delta",
            "index": 0,
            "delta": {"type": "thought_summary", "content": {"type": "text", "text": "Ich denke."}},
        },
        {"event_type": "step.stop", "index": 0},
    ]
    if text:
        begun = {"type": "model_output", "content": [{"type": "text", "text": text[:3]}]}
        events.append({"event_type": "step.start", "index": 1, "step": begun})
        events += [
            {"event_type": "step.delta", "index": 1, "delta": {"type": "text", "text": piece}}
            for piece in (text[3:20], text[20:])
        ]
        events.append({"event_type": "step.stop", "index": 1})
    usage = {"total_input_tokens": 1000, "total_output_tokens": 100, "total_thought_tokens": 400}
    ended = head | {"status": status, "usage": usage}
    return stream([*events, {"event_type": "interaction.completed", "interaction": ended}])


def stream(events: list[dict]) -> httpx.Response:
    """Server-sent events, closed by the ``done`` the API ends with."""
    lines = [f"event: {e['event_type']}\ndata: {json.dumps(e)}\n\n" for e in events]
    return httpx.Response(200, text="".join(lines) + "event: done\ndata: [DONE]\n\n")


REPLY = {"openai": chat, "google": interaction}
CALL = jv.Call("d001", "Der Tarif sinkt um 5 TP.", (PID,))


def asked(name: str, replies: list, sources=None, waits: list | None = None):
    client = scripted(replies)
    waits = waits if waits is not None else []
    attempts = jv.ask(
        jv.variants()[name], "secret-key", client, CALL, sources or envelopes(), sleep=waits.append
    )
    return attempts, client.sent


@pytest.mark.parametrize("name", jv.variants())
def test_a_call_holds_the_statement_its_passages_and_the_form_and_nothing_else(name):
    variant = jv.variants()[name]
    two = envelopes(record(), record("Eine andere Passage.", OTHER))

    attempts, sent = asked(name, [REPLY[variant.provider](answer(variant.form))], two)

    ((request, body),) = sent
    assert attempts[-1].verdict.released
    assert body["store"] is False
    assert body["model"] == variant.model
    user = {"aussage": CALL.text, "passagen": {PID: two[PID]}}  # only the cited passage
    if variant.provider == "openai":
        developer, message = body["messages"]
        assert developer["content"] == jv.system_text(variant.form)
        assert json.loads(message["content"]) == user
        assert body["reasoning_effort"] == "high"
        form = body["response_format"]["json_schema"]
        assert form["strict"] is True
        assert form["schema"] == jv.schema(variant.form)
        assert set(body) == {
            "model", "reasoning_effort", "max_completion_tokens", "store", "messages",
            "response_format",
        }  # fmt: skip
    else:
        assert body["system_instruction"] == jv.system_text(variant.form)
        assert json.loads(body["input"]) == user
        assert body["generation_config"]["thinking_level"] == "high"
        assert body["generation_config"]["max_output_tokens"] == 65_536
        assert body["stream"] is True  # the limit of an unstreamed answer is 32,768
        assert body["response_format"]["schema"] == jv.schema(variant.form)
        assert set(body) == {
            "model", "system_instruction", "input", "generation_config", "response_format", "store",
            "stream",
        }  # fmt: skip
    written = json.dumps(body, ensure_ascii=False)
    for word in ("d001", "claude", "local", "ca-2026", "supported_by", name, "secret-key"):
        assert word not in written


def test_the_wording_is_the_bundle_s_byte_for_byte():
    folder = jv.WORDING
    a = (folder / "form_a_system.txt").read_bytes().decode("utf-8")
    b = (folder / "form_b_addendum.txt").read_bytes().decode("utf-8")

    assert jv.system_text("a") == a
    assert jv.system_text("b").startswith(a.rstrip("\n") + "\n\n")
    assert jv.system_text("b").endswith(b)
    assert json.loads((folder / "form_a_schema.json").read_text()) == jv.schema("a")


@pytest.mark.parametrize("name", ["V1b", "V2b"])
@pytest.mark.parametrize(
    "status, wrong",
    [(429, None), (500, None), (503, None), (None, httpx.ConnectError("no route"))],
    ids=str,
)
def test_a_busy_provider_is_asked_at_most_twice_more_with_backoff(name, status, wrong):
    variant, waits = jv.variants()[name], []
    good = REPLY[variant.provider](answer("b"))

    def bad():
        return wrong or httpx.Response(status, json={"error": {"message": "busy"}})

    attempts, sent = asked(name, [bad(), bad(), good], waits=waits)
    assert [a.final for a in attempts] == [False, False, True]
    assert attempts[-1].verdict.released and len(sent) == 3
    assert waits == sorted(waits) and waits[0] > 0

    attempts, sent = asked(name, [bad(), bad(), bad(), good])
    assert len(sent) == 3
    if status != 429:  # a limit that outlasts the retries stops the provider instead, see below
        assert attempts[-1].final and attempts[-1].verdict.cause == "judge_no_verdict"


@pytest.mark.parametrize("name", ["V1a", "V2a"])
def test_a_finished_call_is_never_asked_again(name):
    variant = jv.variants()[name]
    reply = REPLY[variant.provider]
    cut = reply(
        '{"urteil": "bel', **({"finish": "length"} if reply is chat else {"status": "incomplete"})
    )
    for first, error in (
        (cut, "truncated"),
        (reply("kein JSON"), "invalid_output"),
        (reply(answer("a"), model="another-model"), "model_mismatch"),
        (httpx.ReadTimeout("late"), "timeout"),
        (httpx.Response(400, json={"error": {"message": "bad schema"}}), "call_failed"),
    ):
        attempts, sent = asked(name, [first])
        assert len(sent) == 1
        (only,) = attempts
        assert (only.final, only.error) == (True, error)
        assert only.verdict.cause == "judge_no_verdict"


@pytest.mark.parametrize(
    "name, reply",
    [
        ("V1a", httpx.Response(429, json={"error": {"code": "credit_balance_exhausted"}})),
        ("V1a", httpx.Response(429, json={"error": {"type": "insufficient_quota"}})),
        ("V1a", httpx.Response(429, json={"error": {"code": "project_spend_limit_exceeded"}})),
        ("V2a", httpx.Response(402, json={"error": {"message": "Payment Required"}})),
    ],
    ids=str,
)
def test_a_call_without_credit_is_not_repeated_and_stops_the_provider(name, reply):
    attempts, sent = asked(name, [reply])

    assert len(sent) == 1
    assert (attempts[-1].error, attempts[-1].halts, attempts[-1].final) == (
        "no_credit",
        True,
        False,
    )


def test_a_limit_that_outlasts_the_retries_stops_the_provider():
    busy = [httpx.Response(429, json={"error": {"status": "RESOURCE_EXHAUSTED"}}) for _ in range(3)]

    attempts, _ = asked("V2a", busy)

    assert [a.halts for a in attempts] == [False, False, True]
    assert not attempts[-1].final


CREATED = {"event_type": "interaction.created", "interaction": {"id": "int-1"}}


def broken_stream(error: dict | None = None) -> httpx.Response:
    """A stream that ends before its answer, with an error event or without a word."""
    return stream([CREATED] + [{"event_type": "error", "error": error}] * bool(error))


def test_a_stream_that_breaks_off_is_a_connection_error():
    attempts, sent = asked("V2a", [broken_stream(), interaction(answer("a"))])

    assert [(a.error, a.final) for a in attempts] == [("connection", False), (None, True)]
    assert len(sent) == 2 and attempts[-1].verdict.released


@pytest.mark.parametrize(
    "error, expected",
    [
        ({"code": "unavailable", "message": "overloaded"}, ["busy", "busy", "busy"]),
        ({"code": "invalid_request", "message": "bad schema"}, ["call_failed"]),
        ({"code": "resource_exhausted", "message": "check your billing"}, ["no_credit"]),
    ],
    ids=str,
)
def test_an_error_inside_a_stream_is_read_like_a_refused_request(error, expected):
    attempts, _ = asked("V2a", [broken_stream(error) for _ in range(3)])

    assert [a.error for a in attempts] == expected
    assert attempts[-1].halts is (expected == ["no_credit"])
    assert error["message"] in attempts[-1].detail


def test_a_rate_limit_inside_a_stream_that_outlasts_the_retries_stops_the_provider():
    attempts, _ = asked("V2a", [broken_stream({"code": "resource_exhausted"}) for _ in range(3)])

    assert [(a.halts, a.final) for a in attempts] == [(False, False), (False, False), (True, False)]


def test_a_stream_has_the_time_limit_of_the_whole_call(monkeypatch):
    clock = iter(range(0, 10_000, 1_000))
    monkeypatch.setattr(jv.time, "monotonic", lambda: next(clock))

    attempts, sent = asked("V2a", [interaction(answer("a"))])

    assert [(a.error, a.final) for a in attempts] == [("timeout", True)] and len(sent) == 1


def test_tokens_and_cost_count_what_the_model_thought():
    (openai,), _ = asked("V1a", [chat(answer("a"))])
    (google,), _ = asked("V2a", [interaction(answer("a"))])

    assert openai.tokens == {"input": 1000, "output": 500, "reasoning": 400, "cached": 10}
    assert openai.cost_usd == pytest.approx((1000 * 8 + 500 * 40) / 1e6)
    assert google.tokens == {"input": 1000, "output": 500, "reasoning": 400, "cached": None}
    assert google.cost_usd == pytest.approx((1000 * 4 + 500 * 20) / 1e6)


def test_the_module_that_builds_a_call_knows_no_labels():
    here = Path(jv.__file__).resolve().parent
    for name in ("judge_v2.py", "judge_runs.py"):
        source = (here / name).read_text(encoding="utf-8")
        for word in ("labels.json", "contrast_pairs", "-key.json"):
            assert word not in source, (name, word)
        imported = {
            alias.name
            for node in ast.walk(ast.parse(source))
            if isinstance(node, (ast.Import, ast.ImportFrom))
            for alias in node.names
        }
        assert not {n for n in imported if n.startswith(("judge_eval", "judge_v0", "judge_sheet"))}


@pytest.mark.parametrize(
    "reply",
    [
        httpx.Response(
            401,
            json={"error": {"code": "invalid_api_key", "message": "Incorrect key: sk-pr*****kEy1"}},
        ),
        httpx.Response(
            403, json={"error": {"message": "no access: secret-key in org-Ab12 proj_9z"}}
        ),
        httpx.Response(403, json=[{"error": {"message": "API key AIzaSyX-1_y of projects/12345"}}]),
        httpx.Response(500, text="<html>secret-key and sk-proj-abc_DEF</html>"),
    ],
    ids=str,
)
def test_a_logged_problem_names_no_key_and_no_account(reply):
    attempts, _ = asked("V1a", [reply, reply, reply])

    logged = " ".join(a.detail for a in attempts)
    assert "[redacted]" in logged
    for secret in ("secret-key", "sk-", "AIza", "org-Ab12", "proj_9z", "12345", "kEy1"):
        assert secret not in logged
