"""The third check (position_check.py): the request, every way a reply can fail, the retry rule, the time of the whole
question, and what each mode does to an answer. Invented commentary, a stand-in for the model behind its real transport,
no network."""

import json
import threading
import time

import httpx
import pytest

import judge_v2 as jv
import passage_links
import position_check as pc
import section_reader
from test_judge_v2 import answer as v1b
from test_judge_v2 import chat

KEY = {"OPENAI_API_KEY": "sk-test-not-a-key"}
MOON, FEE, OTHER = ("9001.00", "Mondstaub,\n gemahlen"), ("9005.00", "Grundgebühr"), ("9010.00", "Sternenlicht")


def rec(pid, text, title=None, **more):
    edition, page, section, _ = pid.split("/")
    return {"edition": edition, "page": int(page[1:]), "section": section[1:], "section_title": title, "text": text} | more


TEXTS = {
    "2099-01-01/p3/s2.1/1": ("2.1 Position 9001.00 «Mondstaub» wird neu aufgenommen.", "Position 9001.00 «Mondstaub»"),
    "2099-01-01/p3/s2.1/2": ("Sie ist auf Vollmond beschränkt & gilt ab 1 < 2.", "Position 9001.00 «Mondstaub»"),
    "2099-01-01/p4/s2.2/1": ("2.2 Tarif Die Grundgebühr sinkt um CHF 5.-.", "Tarif"),
    "2099-01-01/p4/s2.2/2": ("Die Einsparungen werden beobachtet.", "Tarif"),
    "2099-01-01/p5/s2.3/1": ("2.3 Die Position 9005.00 «Grundgebühr» kostet 21 TP.", "Grundgebühr"),
    "2099-01-01/p6/s3.1/1": ("3. Abgelehnte Anträge 3.1 Sternenlicht im Praxislabor.", "Sternenlicht im Praxislabor"),
    "2099-01-01/p6/s3.1/2": ("Der Antrag ist unklar.", "Sternenlicht im Praxislabor"),
}
RECORDS = {pid: rec(pid, *of) for pid, of in TEXTS.items()}
MOON_1, MOON_2, TARIFF, SAVES, FEE_1, NO_1, NO_2 = RECORDS


def case(text="Die Position gilt nur bei Vollmond.", cited=(MOON_2,), positions=(MOON,), name="x"):
    return pc.Case(name, text, tuple(cited), tuple(positions))


def told(prepared):
    return json.loads(prepared.body["messages"][1]["content"])


def says(urteil="ja", ties=((MOON_1, "Position 9001.00 «Mondstaub»"),), **more):
    return {"meint": "Mondstaub", "bindung": [{"id": i, "zitat": z} for i, z in ties], "urteil": urteil,
            "begruendung": "Begründung."} | more  # fmt: skip


@pytest.fixture(autouse=True)
def _k1(monkeypatch):
    """The tests speak of K1's own question, whatever the committed one is."""
    committed = pc.question
    monkeypatch.setattr(pc, "question", lambda name=None: committed(name or "k1-v1"))


# --- the request ----------------------------------------------------------------------------------


def test_the_model_gets_the_position_the_statement_word_for_word_and_the_marked_passages():
    p = pc.prepare(case(), RECORDS)
    message = told(p)
    assert list(message) == ["gefragt", "aussage", "zitiert", "weitere"]
    assert message["gefragt"] == [{"position": "9001.00", "bezeichnung": "Mondstaub, gemahlen"}]
    assert message["aussage"] == "Die Position gilt nur bei Vollmond."
    assert (list(message["zitiert"]), list(message["weitere"])) == ([MOON_2], [MOON_1])
    assert 'abschnittstitel="Position 9001.00 «Mondstaub»"' in message["zitiert"][MOON_2]
    assert p.kind == "completed"
    assert "completed" not in json.dumps(p.body)  # neither the class nor how it was found


def test_the_request_is_v1bs_with_a_question_of_its_own():
    body = pc.prepare(case(), RECORDS).body
    v1b_body = jv.request(jv.variants()["V1b"], "")[1]
    assert {k: v for k, v in body.items() if k not in ("messages", "response_format")} == {
        k: v for k, v in v1b_body.items() if k not in ("messages", "response_format")
    }
    assert body["messages"][0] == {"role": "developer", "content": pc.question("k1-v1").system}
    form = body["response_format"]["json_schema"]
    assert (form["name"], form["strict"], form["schema"]) == ("PositionTie", True, pc.question("k1-v1").schema)


def test_the_other_candidate_is_v1bs_request_about_the_statement_behind_a_prefix():
    p = pc.prepare(case(), RECORDS, pc.question("k2-v1"))
    text = "Zu Position 9001.00 (Mondstaub, gemahlen): Die Position gilt nur bei Vollmond."
    asked = jv.Call("x", text, (MOON_2, MOON_1))
    assert p.body == jv.request(jv.variants()["V1b"], jv.user_message(asked, p.envelopes))[1]
    two = told(pc.prepare(case(positions=(MOON, FEE)), RECORDS, pc.question("k2-v1")))
    assert two["aussage"].startswith("Zu den Positionen 9001.00 (Mondstaub, gemahlen) und 9005.00 (Grundgebühr): Die")


def test_a_passage_of_a_refused_application_says_so_unless_its_own_text_does():
    """The product hands over its records with the chapter named (analyst_api._for_a_model); the title goes in as it is."""
    records = {pid: r | {"document_sha256": "a" * 64} for pid, r in RECORDS.items()}
    printed = {"a" * 64: [section_reader.Heading(6, "3", "3. Abgelehnte Anträge")]}
    given = passage_links.under_refused(records, printed)
    message = told(pc.prepare(case(cited=(NO_2,), positions=(OTHER,)), given))
    assert 'abschnittstitel="Abgelehnte Anträge: Sternenlicht im Praxislabor"' in message["zitiert"][NO_2]
    assert 'abschnittstitel="Sternenlicht im Praxislabor"' in message["weitere"][NO_1]


def test_the_request_does_not_depend_on_the_order_of_the_records_or_on_fields_the_measurement_lacks():
    more = {"document_title": "Kommentar", "page_label": "Seite 3 von 8", "document_sha256": "0" * 64, "passage_id": "?"}
    other = {pid: r | more for pid, r in reversed(RECORDS.items())}
    for positions in ((MOON,), (MOON, FEE)):
        assert pc.prepare(case(positions=positions), RECORDS).sha256 == pc.prepare(case(positions=positions), other).sha256


def test_a_citation_without_a_record_is_an_error():
    with pytest.raises(KeyError, match="no passage gone"):
        pc.prepare(case(cited=(MOON_2, "gone")), RECORDS)


def test_the_settings_are_those_of_the_second_check_and_both_routes_are_off():
    openai = jv.load()["providers"]["openai"]
    own = pc.load()["judge"]
    assert {k: own[k] for k in own if k != "source"} == {k: openai[k] for k in own if k != "source"}
    assert {k: pc.load()["retry"][k] for k in ("at_most", "wait_s")} == {k: jv.load()["retry"][k] for k in ("at_most", "wait_s")}
    assert pc.load()["modes"] == {"claude": "baseline", "local": "baseline"}


# --- the reply ------------------------------------------------------------------------------------


def reading(response, name="k1-v1"):
    p = pc.prepare(case(), RECORDS)
    return pc.read(pc.Reply(1, "", 1.0, response.status_code, None, response.text), p.envelopes, pc.question(name))


READ = {
    "a tie that stands there": (chat(says()), "confirmed", None),
    "across white space": (chat(says(ties=[(MOON_1, "Position  9001.00\n«Mondstaub»")])), "confirmed", None),
    "a tie in the cited passage, with signs of markup": (chat(says(ties=[(MOON_2, "beschränkt & gilt ab 1 < 2")])), "confirmed", None),
    "open": (chat(says("offen")), "open", None),
    "no": (chat(says("nein", ties=())), "no", None),
    "yes without a tie": (chat(says(ties=())), "unquoted", None),
    "a tie that stands nowhere": (chat(says(ties=[(MOON_1, "Position 9002.00")])), "unquoted", None),
    "one tie of two is not there": (chat(says(ties=[(MOON_1, "Mondstaub"), (MOON_2, "Mondstaub")])), "unquoted", None),
    "a tie in a passage that was not supplied": (chat(says(ties=[(FEE_1, "Grundgebühr")])), "unquoted", None),
    "an empty quote": (chat(says(ties=[(MOON_1, " ")])), "unquoted", None),
    "cut at the output limit": (chat(json.dumps(says())[:40], finish="length"), "technical", "truncated"),
    "cut, although it can be read": (chat(says(), finish="length"), "technical", "truncated"),
    "refused": (chat(says(), refusal="I cannot help with that"), "technical", "refusal"),
    "filtered": (chat(says(), finish="content_filter"), "technical", "no_answer"),
    "empty": (chat(""), "technical", "no_answer"),
    "no JSON": (chat("ja"), "technical", "invalid_output"),
    "another verdict": (chat(says("vielleicht")), "technical", "invalid_output"),
    "a field too many": (chat(says(sicher=True)), "technical", "invalid_output"),
    "another model": (chat(says(), model="gpt-6.3-mini"), "technical", "model_mismatch"),
    "a dated name of the same model": (chat(says(), model="gpt-6.3-astra-2026-10-02"), "confirmed", None),
    "no choices": (httpx.Response(200, json={"model": "gpt-6.3-astra", "choices": []}), "technical", "no_answer"),
    "a body that is no JSON": (httpx.Response(200, text="<html>"), "technical", "invalid_output"),
    "a body that is a list": (httpx.Response(200, json=[]), "technical", "invalid_output"),
}


@pytest.mark.parametrize("name", READ)
def test_only_yes_with_ties_that_all_stand_there_is_confirmed(name):
    response, outcome, error = READ[name]
    found = reading(response)
    assert (found.outcome, found.error) == (outcome, error)
    assert pc.OUTCOMES[found.outcome].shown is (outcome == "confirmed")


def test_the_other_candidates_words_take_the_same_places():
    for word, ties, outcome in (("belegt", [(MOON_1, "Mondstaub")], "confirmed"), ("belegt", [], "unquoted"),
                                ("teilweise", [(MOON_1, "Mondstaub")], "open"), ("unbelegt", [], "no")):  # fmt: skip
        assert reading(chat(v1b("b", word, ties)), "k2-v1").outcome == outcome


def test_a_reading_keeps_what_was_said_also_where_it_could_not_be_read():
    found = reading(chat("ja, sicher", finish="stop"))
    assert (found.text, found.finish, found.model) == ("ja, sicher", "stop", "gpt-6.3-astra")
    assert (found.tokens["input"], found.tokens["output"], found.cost_usd) == (1000, 500, 0.028)


def test_no_figure_profits_from_a_technical_failure():
    technical = pc.OUTCOMES["technical"]
    assert (technical.shown, technical.caught, technical.lost) == (False, False, True)
    for name, counts in pc.OUTCOMES.items():
        if name not in ("confirmed", "technical"):
            assert (counts.shown, counts.caught, counts.lost) == (False, True, True), name
    assert pc.read(None, {}).outcome == pc.read(pc.Reply(1, "", 1, None, "timeout", None), {}).outcome == "technical"


# --- the call -------------------------------------------------------------------------------------


def client(*answers):
    """A client that gives one answer after the other, the last one again and again; ``sent`` counts the requests."""
    sent, left = [], list(answers)

    def handle(request):
        sent.append(json.loads(request.content))
        answer = left.pop(0) if len(left) > 1 else left[0]
        if callable(answer):
            answer = answer()
        if isinstance(answer, Exception):
            raise answer
        return answer

    return httpx.Client(transport=httpx.MockTransport(handle)), sent


def refusal(status, message="busy"):
    return httpx.Response(status, json={"error": {"message": message, "code": None}})


@pytest.mark.parametrize(("answers", "errors", "waits"), [
    ([chat(says())], [None], []),
    ([refusal(429), chat(says())], ["rate_limited", None], [5]),
    ([refusal(500), refusal(503), chat(says())], ["busy", "busy", None], [5, 20]),
    ([httpx.ConnectError("x")], ["connection"] * 3, [5, 20]),
    ([httpx.ConnectTimeout("x"), chat(says())], ["connection", None], [5]),
    ([httpx.ReadTimeout("x")], ["timeout"], []),                       # it may have been answered: not sent again
    ([refusal(400)], ["call_failed"], []),
    ([refusal(429, "insufficient_quota: check billing")], ["no_credit"], []),
    ([chat("unreadable")], [None], []),                                # a reply is never asked for twice
])  # fmt: skip
def test_a_call_is_sent_again_only_by_the_retry_rule(answers, errors, waits):
    http, sent = client(*answers)
    slept, kept = [], []
    replies = pc.ask(pc.prepare(case(), RECORDS), "sk-x", http, keep=kept.append, sleep=slept.append)
    assert ([r.error for r in replies], slept) == (errors, waits)
    assert kept == replies  # each one the moment it arrived
    assert len(sent) == len(errors)


def test_a_reply_is_kept_whole_and_an_error_without_the_key():
    http, _ = client(chat("not readable"))
    (reply,) = pc.ask(pc.prepare(case(), RECORDS), "sk-x", http)
    assert json.loads(reply.raw)["choices"][0]["message"]["content"] == "not readable"
    own = KEY["OPENAI_API_KEY"]
    http, _ = client(refusal(401, f"Incorrect API key provided: {own} for org-77"))
    (reply,) = pc.ask(pc.prepare(case(), RECORDS), own, http)
    assert own not in reply.raw
    assert "org-77" not in reply.raw


def test_nothing_is_sent_when_the_time_of_the_question_is_over():
    http, sent = client(refusal(500))
    (reply,) = pc.ask(pc.prepare(case(), RECORDS), "sk-x", http, left=lambda: 0.0)
    assert (reply.error, sent) == ("timeout", [])
    replies = pc.ask(pc.prepare(case(), RECORDS), "sk-x", http, left=lambda: 4.0, sleep=pytest.fail)
    assert [r.error for r in replies] == ["busy"]  # the first wait would be longer than what is left


# --- the check over one answer --------------------------------------------------------------------

TIED, UNTIED, FROM_RECORD, HELD = "Gilt nur bei Vollmond.", "Der Tarif sinkt.", "9001.00 ist neu.", "Alt."
ANSWER = {"claims": [
    {"text": TIED, "citations": [MOON_2]}, {"text": UNTIED, "citations": [SAVES]},
    {"text": FROM_RECORD, "citations": [MOON_1]}, {"text": HELD, "citations": [MOON_1]},
]}  # fmt: skip
ROWS = [
    {"where": "claims", "index": 0, "released": True, "confirmed_by": "judges"},
    {"where": "claims", "index": 1, "released": True, "confirmed_by": "judges"},
    {"where": "claims", "index": 2, "released": True, "confirmed_by": "brief"},
    {"where": "claims", "index": 3, "released": False, "confirmed_by": None},
    {"where": "missing_evidence", "index": 0, "released": False, "confirmed_by": None},
]
POSITIONS = [{"bag_code": MOON[0], "designation": MOON[1]}]


def over(mode, http, env=KEY, **more):
    check = pc.configured({**env, pc.SWITCH: mode}, "claude", client=http, sleep=lambda s: None, **more)
    return check.read(ANSWER, ROWS, POSITIONS, RECORDS)


def test_enforced_asks_only_what_the_judges_released_and_withholds_without_a_tie_and_without_a_call():
    http, sent = client(chat(says()))
    found = over("enforced", http)
    assert [json.loads(s["messages"][1]["content"])["aussage"] for s in sent] == [TIED]
    assert found.withheld == {("claims", 1)}
    assert found.public | {"latency_s": 0} == {
        "mode": "enforced", "status": "ran", "asked": 2, "withheld": 1, "latency_s": 0, "cost_usd": 0.028,
    }  # fmt: skip
    assert [(s["index"], s["class"], s["outcome"]) for s in found.protocol["statements"]] == [
        (0, "completed", "confirmed"), (1, "none", "by_code"),
    ]  # fmt: skip


def test_baseline_asks_nothing_and_says_nothing_and_shadow_only_writes_it_down():
    http, sent = client(chat(says("nein")))
    assert over("baseline", http) == pc.Outcome({"mode": "baseline"})
    assert not sent
    found = over("shadow", http)
    assert (found.public, found.withheld) == (None, frozenset())
    assert (found.protocol["withheld"], len(sent)) == (2, 1)


@pytest.mark.parametrize("name", [n for n, (_, outcome, _) in READ.items() if outcome != "confirmed"])
def test_every_reply_that_does_not_confirm_withholds_the_statement(name):
    found = over("enforced", client(READ[name][0])[0])
    assert ("claims", 0) in found.withheld


@pytest.mark.parametrize("failure", [
    refusal(400), refusal(429), refusal(500), httpx.ConnectError("x"), httpx.ReadTimeout("x"), RuntimeError("a bug"),
])  # fmt: skip
def test_every_call_that_fails_withholds_the_statement(failure):
    found = over("enforced", client(failure)[0])
    assert ("claims", 0) in found.withheld
    assert found.protocol["statements"][0]["outcome"] == "technical"


def test_without_a_key_the_check_stays_in_force_and_asks_nobody():
    http, sent = client(chat(says()))
    found = over("enforced", http, env={})
    assert (found.withheld, sent) == ({("claims", 0), ("claims", 1)}, [])
    assert found.protocol["statements"][0]["error"] == "no_key"


def test_a_statement_nobody_could_prepare_is_withheld(monkeypatch):
    monkeypatch.setattr(pc, "prepare", lambda *a: 1 / 0)
    found = over("enforced", client(chat(says()))[0])
    assert found.withheld == {("claims", 0), ("claims", 1)}
    assert found.public["status"] == "failed"


def test_nobody_waits_for_a_call_when_the_time_of_the_question_is_over():
    held = threading.Event()

    def slow():
        held.wait(20)
        return chat(says())

    started = time.monotonic()
    ends = started + 0.3
    found = over("enforced", client(slow)[0], left=lambda: ends - time.monotonic())
    took = time.monotonic() - started
    held.set()
    assert took < 5
    assert ("claims", 0) in found.withheld
    assert found.protocol["statements"][0]["error"] == "timeout"


def test_a_call_still_on_its_way_stands_in_the_record_and_one_never_begun_does_not(monkeypatch):
    """One worker: the first call hangs, the second one never begins. The first was sent, so the record holds it."""
    monkeypatch.setitem(pc.load(), "workers", 1)
    held, asked = threading.Event(), []

    def slow():
        asked.append(1)
        held.wait(20)
        return chat(says())

    ends = time.monotonic() + 0.3
    check = pc.configured({**KEY, pc.SWITCH: "enforced"}, "claude", client=client(slow)[0], left=lambda: ends - time.monotonic())
    two = {"claims": [{"text": TIED, "citations": [MOON_2]}, {"text": "Gilt auch sonst.", "citations": [MOON_2]}]}
    found = check.read(two, ROWS[:2], POSITIONS, RECORDS)
    held.set()
    first, second = found.protocol["statements"]
    assert ([a["error"] for a in first["attempts"]], second["attempts"]) == (["timeout"], [])
    assert (first["error"], second["error"], len(found.withheld)) == ("timeout", "timeout", 2)
    time.sleep(0.2)
    assert len(asked) == 1


def test_an_answer_without_a_statement_for_it_is_not_asked():
    http, sent = client(chat(says()))
    check = pc.configured({**KEY, pc.SWITCH: "enforced"}, "local", client=http)
    found = check.read({"claims": []}, [], POSITIONS, RECORDS)
    assert (found.public["status"], found.public["asked"], sent) == ("not_asked", 0, [])


def test_the_switch_of_the_environment_and_only_a_known_mode():
    assert pc.configured({}, "claude") is pc.configured({pc.SWITCH: " "}, "local") is pc.BASELINE
    with pytest.raises(ValueError, match="unknown mode on"):
        pc.configured({pc.SWITCH: "on"}, "claude")
    with pytest.raises(ValueError, match="no position check"):
        pc.PositionCheck("enforced")
    assert "sk-test" not in repr(pc.configured({**KEY, pc.SWITCH: "enforced"}, "claude"))


def test_the_reason_is_the_approved_one():
    assert pc.REASONS == {
        "position_unconfirmed": "Die Prüfung konnte nicht bestätigen, dass die Aussage für die gefragte Position gilt"
    }
