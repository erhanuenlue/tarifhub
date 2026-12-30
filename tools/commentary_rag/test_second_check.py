"""Offline tests of the second check (#184): what each mode does to an answer, what is asked, what
the run record keeps and what never leaves the service.

The second judge is a stand-in behind its real transport: an HTTP client that answers with the
provider's documented replies. No provider is called. Today's judges are the stand-ins of
``test_answer_gate``; positions and passages are its real brief and commentary text.
"""

from __future__ import annotations

import json
import math
import sys
import threading
import time
from dataclasses import fields
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import claim_verifier as cv
import generation
import judge_runs as jr
import judge_v2 as jv
import second_check as sc
from test_answer_gate import (
    ANCHORS, COSTS, RECORDS, S24_3, SAVES, SUPPLIED, claim, judges, refused, released,
)  # fmt: skip
from test_brief_confirmation import JAN, JUL, RUN2_CLAIM_1, SCREENING, TAXE
from test_judge_v2 import answer as reply
from test_judge_v2 import CHECKS, chat
from test_number_guard import RECORDS as PASSAGES
from test_product_evidence import S25_5

KEY = {"OPENAI_API_KEY": "sk-test-not-a-key"}


class Provider:
    """The second judge's provider: ``says`` gives the reply per statement text (a response, an
    exception, or what the answer changes), else «belegt» with a quote that stands there."""

    def __init__(self, says: dict | None = None) -> None:
        self.says, self.sent = says or {}, []
        self.client = httpx.Client(transport=httpx.MockTransport(self.handle))

    def handle(self, request: httpx.Request) -> httpx.Response:
        """One call: kept with what it told the judge, then answered."""
        body = json.loads(request.content)
        told = json.loads(body["messages"][1]["content"])
        self.sent.append({"body": body, "told": told})
        said = self.says.get(told["aussage"], {})
        if isinstance(said, Exception):
            raise said
        if isinstance(said, httpx.Response):
            return said
        return chat(reply("b", **{"belege": [(next(iter(told["passagen"])), quoted(told))]} | said))


def quoted(told: dict) -> str:
    """Words that stand in the first passage a call was given."""
    return " ".join(jv.body(next(iter(told["passagen"].values()))).split()[:4])


def check(mode: str, provider: Provider | None = None, env: dict | None = None) -> sc.SecondCheck:
    """The product's second check in ``mode``, its calls going to ``provider``."""
    return sc.configured(
        {**(KEY if env is None else env), sc.SWITCH: mode},
        "claude",
        client=(provider or Provider()).client,
        sleep=lambda s: None,
    )


CLAIMS = [claim(SAVES, S24_3), claim(RUN2_CLAIM_1, S25_5), claim(COSTS, S24_3)]
JUDGED = ("Aussage 1", "Aussage 3")  # what the second check is asked about


def gate(second, claims=CLAIMS, missing=(), by=None, **more):
    """An answer through the gate: two statements for the judges, one the code confirms."""
    return answer_gate.gate(
        {"status": "answered", "claims": list(claims), "missing_evidence": list(missing)},
        positions=[TAXE, SCREENING],
        records=RECORDS,
        supplied=SUPPLIED,
        excerpts={},
        anchors=ANCHORS,
        editions=[JUL],
        earlier=JAN,
        judges=judges() if by is None else by,
        second=second,
        **more,
    )


def public(gated) -> dict:
    """What the response carries, without how long the stand-ins took."""
    shown = json.loads(json.dumps([gated.answer, gated.verification], ensure_ascii=False))
    shown[1]["source_check"].pop("latency_s")
    return shown


# --- enforced -------------------------------------------------------------------------------------


def test_enforced_shows_only_what_the_second_judge_found_fully_supported():
    provider = Provider({COSTS: {"urteil": "teilweise"}})

    gated = gate(check("enforced", provider))

    assert released(gated) == {"Aussage 1": "judges", "Aussage 2": "brief"}
    assert refused(gated) == {"Aussage 3": ("unconfirmed", "judge_partly")}
    (row,) = gated.verification["not_released"]
    assert row["reason"] == (
        "Das zweite Prüfmodell bewertet die Aussage als in den zitierten Passagen nur teilweise "
        "belegt"
    )
    assert gated.verification["summary"] == "2 von 3 Aussagen des Modells geprüft und übernommen"
    assert gated.verification["notice"] is None  # the check ran


@pytest.mark.parametrize(("overall", "point", "cause"), [
    ("belegt", "unsupported", "judge_no_verdict"),
    ("belegt", "supported", None),
    ("teilweise", "unsupported", "judge_partly"),
    ("unbelegt", "unsupported", "judge_unsupported"),
])
def test_the_second_judge_objects_to_swapped_percentages(overall, point, cause):
    pid = "2026-07-01/p5/s2.4/2"
    original = (
        "Von 2019 bis 2023 nahmen die von Privat- und Spitallaboratorien durchgeführten "
        "Laboranalysen um 22,0 % respektive 28,5 % zu."
    )
    text = original if point == "supported" else original.replace("22,0 % respektive 28,5 %", "28,5 % respektive 22,0 %")
    points = dict.fromkeys(CHECKS, "not_applicable") | {"p02_attribution_of_values": point}
    provider = Provider({text: {"urteil": overall, "belege": [(pid, original)], "pruefpunkte": points}})
    gated = answer_gate.gate(
        {"status": "answered", "claims": [claim(text, pid)], "missing_evidence": []},
        positions=[TAXE, SCREENING], records={pid: PASSAGES[pid]}, supplied=[pid], excerpts={},
        anchors=ANCHORS, editions=[JUL], earlier=JAN, judges=judges(), second=check("enforced", provider),
    )
    assert len(provider.sent) == 1
    if cause is None:
        assert released(gated) == {"Aussage 1": "judges"}
    else:
        assert released(gated) == {}
        assert refused(gated) == {"Aussage 1": ("unconfirmed", cause)}
    if cause == "judge_no_verdict":
        assert gated.verification["not_released"][0]["reason"].endswith(" (Urteil widerspricht sich selbst)")
        assert gated.protocol["second_check"]["statements"][0]["objections"] == ["p02_attribution_of_values"]


def test_an_omitted_qualification_alone_does_not_withhold():
    dropped = [{"zitat": "vorsichtig geschätzt", "art": "bedingung", "status": "dropped"}]
    provider = Provider({SAVES: {"einschraenkungen": dropped}})
    gated = gate(check("enforced", provider), [claim(SAVES, S24_3)])
    assert released(gated) == {"Aussage 1": "judges"}
    assert gated.protocol["second_check"]["statements"][0]["objections"] == ["einschraenkungen"]


def test_a_statement_without_citation_support_is_named_with_its_own_cause():
    says = {SAVES: {"urteil": "unbelegt", "belege": []}, COSTS: {"urteil": "unbelegt"}}

    gated = gate(check("enforced", Provider(says)))

    assert released(gated) == {"Aussage 2": "brief"}
    assert refused(gated) == dict.fromkeys(JUDGED, ("unconfirmed", "judge_unsupported"))
    assert gated.verification["second_check"] | {"latency_s": 0, "cost_usd": 0} == {
        "mode": "enforced", "status": "ran", "asked": 2, "withheld": 2,
        "latency_s": 0, "cost_usd": 0,
    }  # fmt: skip


SECTION = RECORDS[S24_3]["section_title"]
# what the notice says of a quote that does not hold: no more than was established (#207)
QUOTES = "die Prüfung der zitierten Textstellen war nicht vollständig erfolgreich"
# case: what the provider does (or None: no key in the environment), the cause, the plain reason,
# the error in the run record, and how many requests were sent per statement
BROKEN = {
    "no key": (None, "judge_no_verdict", "kein Schlüssel für das Prüfmodell", "no_key", 0),
    "HTTP 500 after the retries": (
        httpx.Response(500, json={"error": {"message": "down"}}),
        "judge_no_verdict", "Störung beim Anbieter", "busy", 3,
    ),
    "HTTP 429 after the retries": (
        httpx.Response(429, json={"error": {"message": "slow down"}}),
        "judge_no_verdict", "Anbieter nimmt gerade keine Anfragen an", "rate_limited", 3,
    ),
    "no connection": (
        httpx.ConnectError("refused"),
        "judge_no_verdict", "keine Verbindung zum Anbieter", "connection", 3,
    ),
    "a timeout": (
        httpx.ReadTimeout("slow"), "judge_no_verdict", "Zeitlimit überschritten", "timeout", 1,
    ),
    "an answer cut off": (
        chat(reply("b"), finish="length"),
        "judge_no_verdict", "Antwort abgeschnitten", "truncated", 1,
    ),
    "an answer outside the schema": (
        chat({"urteil": "belegt"}), "judge_no_verdict", "Antwort unlesbar", "invalid_output", 1,
    ),
    "another model": (
        chat(reply("b"), model="gpt-6.3-luna"),
        "judge_no_verdict", "anderes Modell hat geantwortet", "model_mismatch", 1,
    ),
    "«belegt» without a quote": (
        {"belege": []}, "judge_quote_invalid", QUOTES, None, 1,
    ),
    "a quote that is not in the passage": (
        {"belege": [(S24_3, "Die Kosten steigen um das Doppelte")]},
        "judge_quote_invalid", QUOTES, None, 1,
    ),
    "a quote that stands only in a header attribute": (
        {"belege": [(S24_3, SECTION)]},
        "judge_quote_invalid", QUOTES, None, 1,
    ),
    "a quote of a passage that is not cited": (
        {"belege": [(S25_5, " ".join(RECORDS[S25_5]["text"].split()[:4]))]},
        "judge_quote_invalid", QUOTES, None, 1,
    ),
}  # fmt: skip


def broken(mode: str, case: str) -> tuple[sc.SecondCheck, Provider]:
    """The second check in ``mode`` with every call going wrong as ``case`` says."""
    says = BROKEN[case][0]
    provider = Provider({SAVES: says, COSTS: says} if says is not None else None)
    return check(mode, provider, env={} if says is None else None), provider


def test_the_header_quote_of_the_table_stands_in_the_header_only():
    envelope = generation._passage(RECORDS[S24_3])
    assert SECTION in envelope and SECTION not in jv.body(envelope)


@pytest.mark.parametrize("case", BROKEN)
def test_enforced_withholds_whatever_goes_wrong_and_says_the_check_did_not_run(case):
    _, cause, why, error, requests = BROKEN[case]
    second, provider = broken("enforced", case)

    gated = gate(second)

    assert released(gated) == {"Aussage 2": "brief"}
    assert refused(gated) == dict.fromkeys(JUDGED, ("unconfirmed", cause))
    for row in gated.verification["not_released"]:
        assert row["reason"].startswith(answer_gate.REASONS[cause])
        assert cause == "judge_quote_invalid" or row["reason"].endswith(f" ({why})")
    assert gated.verification["notice"] == (
        f"Die zweite Prüfung lieferte kein verwertbares Ergebnis ({why}). Übernommen ist nur, was der Code am amtlichen "
        "Änderungsdokument bestätigt; 2 von 3 Aussagen sind nicht übernommen."
    )
    assert gated.verification["second_check"]["status"] == "failed"
    assert [s.get("error") for s in gated.protocol["second_check"]["statements"]] == [
        error, None, error,
    ]  # fmt: skip
    assert len(provider.sent) == 2 * requests


def test_one_call_that_fails_is_named_beside_the_ones_that_ran():
    gated = gate(check("enforced", Provider({COSTS: httpx.ReadTimeout("slow")})))

    assert released(gated) == {"Aussage 1": "judges", "Aussage 2": "brief"}
    assert gated.verification["notice"] == (
        "Die zweite Prüfung lieferte für 1 von 2 Aussagen kein verwertbares Ergebnis (Zeitlimit "
        "überschritten); sie sind "
        "nicht übernommen."
    )


def test_the_question_s_time_ends_the_check_whatever_the_provider_still_does(caplog):
    """One reply is there in time, one call hangs, one is still waiting for a free line: the page gets
    its answer when the question's time is over, and only the first statement is confirmed."""
    release, begun = threading.Event(), threading.Event()
    other = "Der Wert der Position 4700.00 hat Kosten."

    class Hanging(Provider):
        """Keeps the call about ``COSTS`` until the test lets it go."""

        def handle(self, request):
            if json.loads(json.loads(request.content)["messages"][1]["content"])["aussage"] == COSTS:
                begun.set()
                release.wait(20)
            return super().handle(request)

    provider = Hanging()
    second = sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude", client=provider.client,
                           sleep=lambda s: None, left=lambda: 1.0)
    calls = [jv.Call("a", SAVES, (S24_3,)), jv.Call("b", COSTS, (S24_3,)), jv.Call("c", other, (S24_3,))]
    envelopes = {S24_3: generation._passage(RECORDS[S24_3])}
    try:
        with pytest.MonkeyPatch.context() as one_line:
            one_line.setitem(sc.load(), "workers", 1)
            started = time.monotonic()
            replies = second.ask(calls, envelopes)
            took = time.monotonic() - started
            # the call on its way stands in the record as sent, the one never begun as not
            assert [(a.error, a.final) for a in replies["b"].attempts] == [("timeout", True)] and replies["c"].attempts == ()
            with caplog.at_level("WARNING", logger="uvicorn.error"):
                release.set()
                for _ in range(200):  # what it cost is told once it is through
                    if caplog.records:
                        break
                    time.sleep(0.01)
    finally:
        release.set()
    assert "USD 0.0" in caplog.text and COSTS not in caplog.text
    assert begun.is_set() and took < 5
    assert {k: r.verdict.error for k, r in replies.items()} == {"a": None, "b": "timeout", "c": "timeout"}
    assert replies["a"].verdict.answer is not None and replies["b"].verdict.answer is None
    assert other not in {s["told"]["aussage"] for s in provider.sent}  # not begun, so never sent


def test_no_time_left_asks_nobody_for_long_and_shows_nothing_on_the_judges_word():
    second = sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude",
                           client=httpx.Client(transport=httpx.MockTransport(lambda r: time.sleep(2))),
                           sleep=lambda s: None, left=lambda: -5.0)
    gated = gate(second)
    assert released(gated) == {"Aussage 2": "brief"}
    assert all("Zeitlimit überschritten" in row["reason"] for row in gated.verification["not_released"])


@pytest.mark.parametrize(("left", "asked"), [(-5.0, 0), (4.0, 1), (10.0, 2), (30.0, 3)])
def test_a_busy_judge_is_asked_again_only_within_the_questions_time(left, asked):
    """It is asked again after 5 and after 20 seconds. A call sent after the question's end would be paid and read by nobody."""
    sent, slept = [], []

    def busy(request: httpx.Request) -> httpx.Response:
        sent.append(request.url.path)
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    second = sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude", client=httpx.Client(transport=httpx.MockTransport(busy)),
                           sleep=slept.append, left=lambda: left)
    replies = second.ask([jv.Call("a", SAVES, (S24_3,))], {S24_3: generation._passage(RECORDS[S24_3])})
    if left > 0:
        for _ in range(100):  # nobody waits for a call past the question's time, here the stand-in's own
            if len(sent) >= asked and len(slept) >= asked - 1:
                break
            time.sleep(0.01)
    assert (len(sent), slept) == (asked, [5, 20][: max(0, asked - 1)])
    assert replies["a"].verdict.answer is None
    assert replies["a"].verdict.error == ("timeout" if asked < 3 else "busy")


def test_a_wait_that_takes_longer_than_it_should_sends_nothing_after_the_questions_end():
    now, sent = [0.0], []

    def busy(request: httpx.Request) -> httpx.Response:
        sent.append(now[0])
        return httpx.Response(503, json={"error": {"message": "overloaded"}})

    def sleep(seconds: float) -> None:
        now[0] += seconds + 0.02  # the machine wakes the thread late

    second = sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude", client=httpx.Client(transport=httpx.MockTransport(busy)),
                           sleep=sleep, left=lambda: 5.01 - now[0])
    replies = second.ask([jv.Call("a", SAVES, (S24_3,))], {S24_3: generation._passage(RECORDS[S24_3])})
    assert sent == [0.0] and replies["a"].verdict.error == "timeout"


def test_a_call_that_was_about_to_be_sent_when_the_question_ended_is_not_named_as_sent(caplog):
    """Its thread runs already, and finds that the time is over."""
    sent, main, asked, ended = [], threading.current_thread(), threading.Event(), threading.Event()

    def left() -> float:
        if threading.current_thread() is main:
            asked.wait(5)
            return 0.05
        asked.set()
        ended.wait(5)
        return -1.0

    second = sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude", client=httpx.Client(transport=httpx.MockTransport(sent.append)),
                           sleep=lambda s: None, left=left)
    threading.Timer(0.5, ended.set).start()
    with caplog.at_level("WARNING", logger="uvicorn.error"):
        reply = second.ask([jv.Call("a", SAVES, (S24_3,))], {S24_3: generation._passage(RECORDS[S24_3])})["a"]
        time.sleep(0.6)
    assert (reply.verdict.error, reply.attempts, sent, caplog.records) == ("timeout", (), [], [])


def test_a_verdict_that_comes_after_the_questions_end_releases_nothing_and_its_cost_is_kept():
    now = [0.0]

    class Late(Provider):
        """The question's time is over while the call is on its way."""

        def handle(self, request):
            now[0] = 10.01
            return super().handle(request)

    second = sc.configured({**KEY, sc.SWITCH: "enforced"}, "claude", client=Late().client, sleep=lambda s: None, left=lambda: 10.0 - now[0])
    reply = second.ask([jv.Call("a", SAVES, (S24_3,))], {S24_3: generation._passage(RECORDS[S24_3])})["a"]
    assert (reply.verdict.answer, reply.verdict.error) == (None, "timeout")
    assert len(reply.attempts) == 1 and reply.attempts[0].cost_usd > 0


def test_an_error_nobody_foresaw_is_no_verdict_either(monkeypatch):
    def raises(*args, **by):
        raise RuntimeError("unforeseen")

    monkeypatch.setattr(jv, "ask", raises)

    gated = gate(check("enforced"))

    assert released(gated) == {"Aussage 2": "brief"}
    assert refused(gated) == dict.fromkeys(JUDGED, ("unconfirmed", "judge_no_verdict"))


def test_a_reply_that_is_missing_for_a_statement_withholds_it():
    gated = gate(sc.SecondCheck("enforced", lambda calls, envelopes: {}))

    assert released(gated) == {"Aussage 2": "brief"}
    assert refused(gated) == dict.fromkeys(JUDGED, ("unconfirmed", "judge_no_verdict"))


# --- what is asked --------------------------------------------------------------------------------


def test_asked_is_every_statement_released_on_the_judges_word_and_nothing_else():
    provider = Provider()
    claims = [
        claim(RUN2_CLAIM_1, S25_5),  # confirmed by the code
        claim(SAVES, S24_3),
        claim(COSTS.replace("8 bis 10", "12 bis 15"), S24_3),  # withheld by the number guard
        claim("Es sollen jährlich CHF 85 Millionen eingespart werden."),  # without a citation
        claim(COSTS, S24_3),  # withheld: one judge does not confirm it
    ]
    unsure = judges(luna={"claims:4": ("says_nothing", 0.95)})

    gated = gate(check("enforced", provider), claims, missing=["Es fehlt etwas."], by=unsure)

    assert [c["told"] for c in provider.sent] == [
        {"aussage": SAVES, "passagen": {S24_3: generation._passage(RECORDS[S24_3])}}
    ]
    kept = gated.protocol["second_check"]["statements"]
    assert [(s["state"], s.get("why")) for s in kept] == [
        ("not_asked", "confirmed_by_code"),
        ("answered", None),
        ("not_asked", "withheld_before"),
        ("not_asked", "without_citation"),
        ("not_asked", "withheld_before"),
        ("not_asked", "missing_evidence"),
    ]
    assert gated.verification["second_check"]["asked"] == 1


def test_an_answer_with_nothing_to_ask_calls_nobody_and_claims_no_failure():
    provider = Provider()

    gated = gate(check("enforced", provider), [claim(RUN2_CLAIM_1, S25_5)])

    assert (provider.sent, gated.verification["notice"]) == ([], None)
    assert gated.verification["second_check"]["status"] == "not_asked"
    assert gate(check("enforced", provider), []).answer == {"claims": []}


def test_the_second_judge_s_yes_never_confirms_what_today_s_gate_withholds():
    nobody = gate(check("enforced", Provider()), by=[])  # the source check is off

    assert released(nobody) == {"Aussage 2": "brief"}
    assert {cause for _, cause in refused(nobody).values()} == {"not_configured"}


# --- shadow and baseline --------------------------------------------------------------------------


def without_check(gated) -> dict:
    """The response of a gate without what it says of the check itself."""
    shown = public(gated)
    del shown[1]["second_check"]
    return shown


SHADOWS = [None, *BROKEN]


@pytest.mark.parametrize("case", SHADOWS, ids=str)
def test_shadow_shows_what_baseline_shows_whatever_the_second_judge_does(case):
    second = check("shadow", Provider({COSTS: {"urteil": "unbelegt"}}))
    if case:
        second, _ = broken("shadow", case)

    gated, before = gate(second), gate(check("baseline"))

    assert without_check(gated) == without_check(before)
    ran = gated.protocol["second_check"]
    assert gated.verification["second_check"] == {  # how long it took and what it cost, not what it found
        "mode": "shadow", "status": ran["status"], "asked": None, "withheld": None,
        "latency_s": ran["latency_s"], "cost_usd": ran["cost_usd"],
    }  # fmt: skip
    assert gated.protocol["gate"] == before.protocol["gate"]
    kept = gated.protocol["second_check"]["statements"]
    assert [s["released_before"] for s in kept] == [True, True, True]
    if case is None:
        assert [(s["released"], s["cause"]) for s in kept] == [
            (True, None), (True, None), (False, "judge_unsupported"),
        ]  # fmt: skip
    else:
        assert [(s["released"], s["cause"]) for s in kept] == [
            (False, BROKEN[case][1]), (True, None), (False, BROKEN[case][1]),
        ]  # fmt: skip
        assert kept[0]["error"] == BROKEN[case][3]


def test_baseline_calls_nobody():
    provider = Provider()

    gated = gate(check("baseline", provider))

    assert provider.sent == []
    assert released(gated) == {"Aussage 1": "judges", "Aussage 2": "brief", "Aussage 3": "judges"}
    assert gated.protocol["second_check"] == {"mode": "baseline"}


# --- the mode ------------------------------------------------------------------------------------


@pytest.mark.parametrize("route", ["claude", "local"])
def test_both_routes_are_enforced_when_the_server_sets_nothing(route):
    assert sc.configured(KEY, route).mode == "enforced"
    assert sc.configured({}, route).mode == "enforced"  # no key is no way out
    assert sc.configured({sc.SWITCH: "  "}, route).mode == "enforced"


@pytest.mark.parametrize("value", ["", "auto", "off", "luna", "luna,astra", "baseline"])
def test_no_value_of_the_source_check_s_switch_changes_the_mode(value):
    assert sc.configured({**KEY, cv.SWITCH: value}, "claude").mode == "enforced"


@pytest.mark.parametrize("mode", ["off", "Enforced", "shadow,enforced", "none", "0"])
def test_an_unknown_mode_is_refused(mode):
    with pytest.raises(ValueError, match="unknown mode"):
        sc.configured({**KEY, sc.SWITCH: mode}, "claude")


def test_a_gate_call_that_names_no_mode_releases_nothing():
    by = {f: None for f in ("positions", "records", "supplied", "excerpts", "anchors")}
    with pytest.raises(TypeError, match="second"):
        answer_gate.gate({"claims": CLAIMS}, **by, editions=[JUL], earlier=JAN, judges=judges())


def test_a_mode_that_asks_needs_somebody_to_ask():
    for mode in ("shadow", "enforced", "strict"):
        with pytest.raises(ValueError, match="no second check"):
            sc.SecondCheck(mode)


# --- the question is the measured one ------------------------------------------------------------


def test_the_product_asks_the_chosen_variant_and_differs_only_in_its_timeout():
    asked, measured = sc.variant(), jv.variants()["V1b"]

    differs = [
        f.name for f in fields(asked) if getattr(asked, f.name) != getattr(measured, f.name)
    ]

    assert sc.load()["variant"] == "V1b"
    assert differs == ["timeout_s"]


def test_the_request_carries_the_wording_the_freeze_record_pins():
    frozen = json.loads(jr.FREEZE.read_text(encoding="utf-8"))
    provider = Provider()

    kept = gate(check("enforced", provider), [claim(SAVES, S24_3)]).protocol["second_check"]

    body = provider.sent[0]["body"]
    assert jv.sha256(body["messages"][0]["content"]) == frozen["system_sha256"]["b"]
    assert kept["system_sha256"] == frozen["system_sha256"]["b"]
    assert kept["schema_sha256"] == frozen["schema_sha256"]["b"]
    assert (body["model"], body["reasoning_effort"]) == ("gpt-6.3-astra", "high")
    assert (kept["model"], kept["effort"]) == ("gpt-6.3-astra", "high")


def test_the_timeout_is_three_times_the_slowest_measured_call():
    finals = [
        e
        for name in ("s1", "s2", "s3")
        for e in jr.entries(name)
        if e["variant"] == sc.load()["variant"] and e["final"]
    ]
    slowest = max(finals, key=lambda e: e["latency_s"])

    named = sc.load()["measured"]

    assert (named["calls"], named["slowest_call_s"]) == (len(finals), slowest["latency_s"])
    assert (named["set"], named["statement"], named["pass"]) == (
        slowest["set"], slowest["statement"], slowest["pass"],
    )  # fmt: skip
    assert sc.load()["timeout_s"] == math.floor(3 * slowest["latency_s"])


# --- what is kept, and what never leaves ---------------------------------------------------------

SAID = {
    "begruendung": "WORTLAUT-DES-PRUEFMODELLS",
    "einschraenkungen": [
        {"zitat": "ZITAT-DES-PRUEFMODELLS", "art": "bedingung", "status": "dropped"}
    ],
}


@pytest.mark.parametrize("verdict", ["belegt", "teilweise", "unbelegt"])
@pytest.mark.parametrize("mode", ["shadow", "enforced"])
def test_no_word_of_the_second_judge_stands_in_a_response(mode, verdict):
    provider = Provider({SAVES: {**SAID, "urteil": verdict}, COSTS: {**SAID, "urteil": verdict}})

    gated = gate(check(mode, provider))

    sent = json.dumps(public(gated), ensure_ascii=False)
    for word in ("WORTLAUT", "ZITAT-DES", "gpt-", "astra", "V1b", "belege", "pruefpunkte"):
        assert word not in sent
    assert "WORTLAUT" in json.dumps(gated.protocol["second_check"], ensure_ascii=False)


def test_the_run_record_keeps_what_was_asked_what_came_back_and_why_it_decided():
    gated = gate(check("enforced", Provider({COSTS: {**SAID, "urteil": "teilweise"}})))

    kept = gated.protocol["second_check"]
    assert {k: kept[k] for k in ("mode", "variant", "status", "asked", "withheld", "failed")} == {
        "mode": "enforced", "variant": "V1b", "status": "ran", "asked": 2, "withheld": 1,
        "failed": 0,
    }  # fmt: skip
    yes, code, partly = kept["statements"]
    assert (yes["released"], yes["cause"], yes["answer"]["urteil"]) == (True, None, "belegt")
    assert [(q["id"], q["outcome"]) for q in yes["quotes"]] == [(S24_3, "verbatim")]
    assert (code["state"], "answer" in code) == ("not_asked", False)
    assert (partly["released_before"], partly["released"], partly["cause"]) == (
        True, False, "judge_partly",
    )  # fmt: skip
    assert partly["answer"]["begruendung"] == SAID["begruendung"]
    assert partly["answer"]["einschraenkungen"] == SAID["einschraenkungen"]
    assert partly["objections"] == ["einschraenkungen"]
    (attempt,) = partly["attempts"]
    assert (attempt["model"], attempt["status"], attempt["tokens"]["output"]) == (
        "gpt-6.3-astra", 200, 500,
    )  # fmt: skip
    assert attempt["cost_usd"] > 0 and attempt["latency_s"] >= 0
    assert kept["cost_usd"] == pytest.approx(2 * attempt["cost_usd"])


def test_the_key_stands_in_no_record():
    gated = gate(check("enforced", Provider({COSTS: httpx.Response(401, json={"error": {}})})))

    assert KEY["OPENAI_API_KEY"] not in json.dumps([gated.protocol, public(gated)])
