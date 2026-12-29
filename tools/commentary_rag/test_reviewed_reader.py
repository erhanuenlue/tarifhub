"""The reviewed reader without a model: its requests are the experiment's, its reading of an answer
gives the experiment's result on every stored answer, and the import's rules hold."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import anthropic
import httpx
import pytest
import reviewed_reader as rr
import section_reader as sr

REPO = Path(__file__).resolve().parents[2]
EXPERIMENT = REPO / "experiments/reason-review"
ANSWERS = REPO / "docs/evidence/2026-12-28-reason-review/answers"
sys.path.append(str(EXPERIMENT))

from reason_review import cases, request  # noqa: E402 - the experiment, for comparison only


def _case(change_id: str) -> rr.Case:
    change, section = cases.changes()[change_id], cases.section_of(change_id)
    return rr.Case(
        change["title"],
        change["change"],
        change["positions"],
        change["edition"],
        section["section"],
        section["title"],
        tuple(sr.Sentence(s["sid"], s["page"], s["text"]) for s in section["sentences"]),
    )


# --- the experiment's requests and answers -------------------------------------------------------


def test_the_instructions_are_the_experiments_byte_for_byte():
    for mine, theirs in (("reader", "leser-von-hand"), ("critic", "gegenleser-von-hand")):
        copy = rr.HERE / f"reviewed_{mine}_instruction.txt"
        assert copy.read_bytes() == (EXPERIMENT / f"data/{theirs}.txt").read_bytes()


def test_every_request_of_the_66_changes_is_the_experiments():
    assert len(cases.changes()) == 66
    for change_id in cases.changes():
        case, sids = _case(change_id), cases.sids(change_id)
        assert rr.reader_text(case) == request.reader_text(rr.instruction("reader"), change_id)
        assert rr.reader_schema(sids) == request.reader_schema(sids)
        for sid in sids:
            assert rr.critic_text(case, sid) == request.critic_text(
                rr.instruction("critic"), change_id, sid
            )
    assert rr.CRITIC_SCHEMA == request.CRITIC_SCHEMA


def _stored(name: str) -> list[dict]:
    lines = (ANSWERS / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()
    return [r for r in map(json.loads, lines) if r.get("model") == rr.MODEL]


def _came(record: dict) -> rr.Answer:
    texts = [b["text"] for b in record["response"]["content"] if b["type"] == "text"]
    return rr.Answer(texts[-1] if texts else "", record["stop"])


def test_every_stored_answer_is_read_as_the_experiment_read_it():
    readers = [r for r in _stored("L") if r["role"] == "reader"]
    critics = [r for name in ("SC", "described-no-code-line") for r in _stored(name) if r["role"] == "critic"]
    assert len(readers) >= 90 and len(critics) >= 90
    for r in readers:
        sids = cases.sids(r["change"])
        theirs, problem = request.read_reader(r, sids)
        if theirs is None:
            with pytest.raises(rr.Unusable, match=problem[:20]):
                rr.read_reader(_came(r), sids)
            continue
        marked, described = rr.read_reader(_came(r), sids)
        assert marked == [x["s"] for x in theirs if x["grund"]]
        assert described == [x["s"] for x in theirs if x["aenderung"]]
    for r in critics:
        theirs, _ = request.read_critic(r)
        assert theirs is not None and rr.read_critic(_came(r)) == theirs["urteil"]


# --- an answer that cannot be used ---------------------------------------------------------------


def _entries(**given) -> str:
    return json.dumps(
        {
            s: {"gilt_fuer": "x", "grund": "g" in kinds, "aenderung": "a" in kinds}
            for s, kinds in given.items()
        }
    )


def _verdict(word: str) -> str:
    return json.dumps(
        {"gilt_fuer": "x", "trifft_zu": "ja", "erklaert_warum": "ja", "urteil": word}
    )


@pytest.mark.parametrize(
    ("raw", "stop", "why"),
    [
        (_entries(S1="g", S2=""), "max_tokens", "nicht fertig"),
        (_entries(S1="g", S2=""), "refusal", "nicht fertig"),
        ("", "end_turn", "kein lesbares JSON"),
        ("[]", "end_turn", "Format"),
        (_entries(S1="g"), "end_turn", "lässt Sätze aus: S2"),
        (_entries(S1="g", S2="", S3=""), "end_turn", "die es nicht gibt"),
        (_entries(S1="g", S2="")[:-1] + ', "S1": {}}', "end_turn", "doppelt: S1"),
        ('{"S1": {"grund": "ja"}, "S2": {}}', "end_turn", "Format"),
    ],
)
def test_an_answer_that_leaves_something_open_is_unusable(raw, stop, why):
    with pytest.raises(rr.Unusable, match=why):
        rr.read_reader(rr.Answer(raw, stop), ["S1", "S2"])


def test_a_critic_without_a_verdict_is_unusable():
    for raw, stop in ((_verdict("vielleicht"), "end_turn"), ("{}", "end_turn"), (_verdict("weg"), "max_tokens")):
        with pytest.raises(rr.Unusable):
            rr.read_critic(rr.Answer(raw, stop))


@pytest.mark.parametrize("raw", [
    _entries(S1="")[:-1] + ', "extra": {}}',
    _entries(S1="")[:-2] + ', "extra": false}}',
    _entries(S1="")[:-2] + ', "grund": true}}',
])
def test_reader_rejects_extra_or_repeated_fields(raw):
    with pytest.raises(rr.Unusable):
        rr.read_reader(rr.Answer(raw, "end_turn"), ["S1"])


@pytest.mark.parametrize("extra", ['"extra": false', '"urteil": "bleibt"'])
def test_critic_cannot_override_a_verdict_or_add_fields(extra):
    raw = _verdict("weg")[:-1] + ", " + extra + "}"
    with pytest.raises(rr.Unusable):
        rr.read_critic(rr.Answer(raw, "end_turn"))


# --- reader and critic ---------------------------------------------------------------------------

HEAD = "Position 1234.00 Test: Anpassung"
SECTION = sr.Section(
    "2026-07-01",
    "d" * 64,
    None,
    "2.1",
    HEAD,
    (
        sr.Sentence("S1", 3, "Der Tarif der Position 1234.00 wird von 10 auf 8 Taxpunkte gesenkt."),
        sr.Sentence("S2", 3, "Die Reagenzien kosten heute deutlich weniger."),
        sr.Sentence("S3", 4, "Position 1777.00 bleibt unverändert, weil sie selten verrechnet wird."),
        sr.Sentence("F1", 4, "Siehe Position 1234.00."),
    ),
)
GROUP = sr.ChangeGroup("G1", "tax_points", "tax_points", "10", "8", ("1234.00",), "Test")
OTHER = sr.ChangeGroup("G2", "tax_points", "tax_points", "5", "4", ("1777.00",), "Anderes")
FAR = sr.ChangeGroup("G3", "added", None, None, None, ("9999.00",), "Nirgends genannt")


class Script:
    """Answers in the order they are asked for; what was asked is kept."""

    def __init__(self, *answers) -> None:
        self.answers, self.asked = list(answers), []

    def __call__(self, role, text, schema, sid, attempt) -> rr.Answer:
        """The next answer."""
        self.asked.append((role, sid, attempt))
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return rr.Answer(answer, "end_turn", 100, 10, 1.0)


def test_only_what_the_critic_lets_stand_is_a_reason():
    ask = Script(_entries(S1="a", S2="g", S3="g"), _verdict("bleibt"), _verdict("weg"))
    reading = rr.read_pair(SECTION, GROUP, ask)
    assert ask.asked == [("reader", "", 1), ("critic", "S2", 1), ("critic", "S3", 1)]
    assert reading.status == "read" and reading.offered == ("G1",)
    assert reading.links == (sr.Link("G1", ("S1",), ("S2",)),)
    assert reading.review == {"struck": ["S3"], "calls": 3, "cost_usd": 0.0009}
    assert sr.Reading.from_json(json.loads(json.dumps(reading.to_json()))) == reading


def test_unclear_does_not_stand():
    reading = rr.read_pair(SECTION, GROUP, Script(_entries(S1="", S2="g", S3=""), _verdict("unklar")))
    assert reading.status == "read" and reading.links == () and reading.review["struck"] == ["S2"]


def test_an_unusable_answer_is_asked_for_once_more_and_then_counts_as_unread():
    good = _entries(S1="a", S2="", S3="")
    once = rr.read_pair(SECTION, GROUP, Script("nein", good))
    assert once.status == "read" and once.attempts == 2 and len(once.problems) == 1
    twice = rr.read_pair(SECTION, GROUP, Script("nein", "nein"))
    assert twice.status == "failed" and twice.links == () and twice.offered == ("G1",)
    critic = rr.read_pair(SECTION, GROUP, Script(_entries(S1="a", S2="g", S3=""), "nein", "nein"))
    assert critic.status == "failed" and critic.links == () and critic.review["struck"] == []


def test_a_request_without_an_answer_is_no_failed_reading():
    with pytest.raises(rr.Unavailable):
        rr.read_pair(SECTION, GROUP, Script(_entries(S1="", S2="g", S3=""), rr.Unavailable("x")))


def test_footnotes_are_not_asked():
    text = rr.reader_text(rr.case_of(GROUP, SECTION))
    assert "S3 (Seite 4)" in text and "F1" not in text and "der 3 Sätze (S1 bis S3)" in text


# --- which pairs, which role ---------------------------------------------------------------------


def test_only_a_section_that_names_the_change_is_asked():
    assert [(s.number, g.gid) for s, g in rr.asked([GROUP, OTHER, FAR], [SECTION])] == [
        ("2.1", "G1"),
        ("2.1", "G2"),
    ]


def _linked(group, *answers):
    reading = rr.read_pair(SECTION, group, Script(*answers))
    found = sr.reasons([group], [SECTION], [reading], hold=rr.hold, role_of=rr.roles)
    return found[group.positions[0]][0]


def test_a_reason_needs_no_word_of_the_list_and_the_page_names_the_struck_sentence():
    item = _linked(GROUP, _entries(S1="a", S2="g", S3="g"), _verdict("bleibt"), _verdict("weg"))
    assert item.status == "documented"
    assert [(q.sid, q.rule) for q in item.reasons] == [("S2", "nennt einen Grund, vom Gegenleser bestätigt")]
    assert [q.sid for q in item.statements] == ["S1"]
    assert item.detail.endswith("; der Gegenleser hat einen Satz als Grund gestrichen (2.1/S3)")


def test_in_the_section_of_another_position_a_reason_must_name_this_change():
    item = _linked(OTHER, _entries(S1="", S2="g", S3="g"), _verdict("bleibt"), _verdict("bleibt"))
    assert [q.sid for q in item.reasons] == ["S3"]
    assert [q.sid for q in item.background] == ["S2"]


def test_a_section_that_was_read_without_a_find_is_named():
    item = _linked(GROUP, _entries(S1="", S2="", S3=""))
    assert item.status == "not_found" and "gelesen: Abschnitt 2.1" in item.detail


def test_two_unread_pairs_of_one_section_are_both_named():
    failed = [rr.read_pair(SECTION, g, Script("nein", "nein")) for g in (GROUP, OTHER)]
    found = sr.reasons([GROUP, OTHER], [SECTION], failed, hold=rr.hold, role_of=rr.roles)
    assert {bag: items[0].status for bag, items in found.items()} == {"1234.00": "error", "1777.00": "error"}


def test_a_local_reading_is_stored_as_before():
    reading = sr.Reading("2026-07-01/s2.1", "k", "ollama/x", sr.PROMPT_VERSION, "read")
    assert "review" not in reading.to_json() and sr.Reading.from_json(reading.to_json()) == reading


# --- the request to the provider -----------------------------------------------------------------


class _Client:
    def __init__(self, *came) -> None:
        self.came, self.sent = list(came), []
        self.messages = SimpleNamespace(create=self._create)

    def _create(self, **body):
        self.sent.append(body)
        came = self.came.pop(0)
        if isinstance(came, Exception):
            raise came
        return came


def _message(text: str, stop: str = "end_turn"):
    blocks = [SimpleNamespace(type="thinking", thinking=""), SimpleNamespace(type="text", text=text)]
    return SimpleNamespace(
        id="msg_1",
        model=rr.MODEL,
        content=blocks,
        stop_reason=stop,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=100),
    )


def test_preserve_all_text_blocks_before_validating_the_answer():
    message = _message(_verdict("bleibt"))
    message.content.insert(1, SimpleNamespace(type="text", text=_verdict("weg")))
    answer = rr.Claude("no key", limit_usd=1.0, client=_Client(message)).ask("critic", "", {}, "S1", 1)
    assert answer.raw == _verdict("weg") + _verdict("bleibt")
    with pytest.raises(rr.Unusable):
        rr.read_critic(answer)


def test_the_request_holds_the_measured_settings_and_nothing_else():
    client = _Client(_message(_verdict("weg")))
    claude = rr.Claude("no key", limit_usd=1.0, client=client)
    answer = claude.ask("critic", "Text", rr.CRITIC_SCHEMA, "S1", 1)
    assert client.sent == [
        {
            "model": "claude-sonnet-5-6",
            "max_tokens": 16000,
            "messages": [{"role": "user", "content": "Text"}],
            "output_config": {
                "effort": "medium",
                "format": {"type": "json_schema", "schema": rr.CRITIC_SCHEMA},
            },
        }
    ]
    assert rr.read_critic(answer) == "weg" and answer.cost_usd == claude.spent_usd == 0.003


def test_no_connection_and_the_limit_stop_the_reading():
    lost = anthropic.APIConnectionError(request=httpx.Request("POST", rr.BASE_URL))
    with pytest.raises(rr.Unavailable, match="APIConnectionError"):
        rr.Claude("no key", limit_usd=1.0, client=_Client(lost)).ask("reader", "", {}, "", 1)
    claude = rr.Claude("no key", limit_usd=0.003, client=_Client(_message("{}"), _message("{}")))
    claude.ask("reader", "", {}, "", 1)
    with pytest.raises(rr.Unavailable, match="limit"):
        claude.ask("reader", "", {}, "", 1)


def test_provider_error_cannot_echo_a_key_into_the_measurement_log():
    key = "synthetic-test-value"
    response = httpx.Response(401, request=httpx.Request("POST", rr.BASE_URL))
    error = anthropic.AuthenticationError(f"invalid key {key}", response=response, body=None)
    with pytest.raises(rr.Unavailable, match="AuthenticationError") as stopped:
        rr.Claude(key, limit_usd=1.0, client=_Client(error)).ask("reader", "", {}, "", 1)
    assert key not in stopped.value.detail
