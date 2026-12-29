"""The model's ordering of the evidence answer (evidence_order.py): a permutation, nothing else.

The six prepared questions are the answers the real API recorded for the console
(apps/tarifguard/tests/fixtures/evidence/test-*.json, revision 2). In each, every commentary card is
given a second card of the same position and role (its approval marked), so that every block holds
groups a model could order. The model is a scripted send port: no network, no provider.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path
from typing import get_args

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import agent_search
import evidence_answer
import evidence_order
import generation
import test_evidence_block1

FIXTURES = Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "tests" / "fixtures" / "evidence"
SELECTIONS = ["pair-a", "pair-b", "4700.00", "1368.00", "1012.00", "1745.00"]
FALSE = "Die Position 1368.00 kostet ab sofort 99.9 TP und gilt rückwirkend ab 1. Januar 2020."
PRICING = generation.Pricing(
    input=4.0, output=20.0, cache_write_5m=5.0, cache_write_1h=8.0, cache_read=0.2,
    source="test prices", retrieved="2026-12-20",
)


def doubled(selection: str) -> evidence_answer.EvidenceAnswer:
    """Revision 2 of the recorded answer, each commentary card followed by a second of its role."""
    data = json.loads((FIXTURES / f"test-{selection}.json").read_text(encoding="utf-8"))[1]
    for block in [*data["positions"], *([data["pair"]] if data["pair"] else [])]:
        out = []
        for element in block["elements"]:
            out.append(element)
            if element["kind"] == "commentary":
                out.append({**element, "approval": element["approval"] + "-zweiter"})
        block["elements"] = out
    return evidence_answer.EvidenceAnswer.model_validate(data)


def reply(text: str | None, stop: str = "end_turn", model: str = "claude-opus-5-5") -> str:
    content = [{"type": "thinking", "thinking": "", "signature": "s"}]
    if text is not None:
        content.append({"type": "text", "text": text})
    return json.dumps({"id": "msg", "type": "message", "role": "assistant", "model": model, "content": content,
                       "stop_reason": stop, "usage": {"input_tokens": 900, "output_tokens": 60}})


class Model:
    """A scripted model: it answers each request with what ``answer(groups)`` makes of the offer."""

    def __init__(self, answer):
        self.answer = answer
        self.bodies: list[dict] = []

    def __call__(self, body: dict, timeout: float) -> agent_search.Reply:
        """The scripted reply to the request's offered groups."""
        self.bodies.append(body)
        offered = json.loads(body["messages"][0]["content"].split("<gruppen>")[1].split("</gruppen>")[0])
        made = self.answer(offered)
        return made if isinstance(made, agent_search.Reply) else agent_search.Reply(status=200, text=made)


def reverse(offered: list[dict]) -> str:
    return reply(json.dumps({"groups": [{"group": g["group"], "order": [i["id"] for i in g["items"]][::-1]}
                                        for g in offered]}))


def clock(step: float = 0.25):
    now = [0.0]

    def tick() -> float:
        now[0] += step
        return now[0]

    return tick


def order(answer, model, tmp_path, *, budget_s=600.0, limit=100.0, tick=None, count=None):  # noqa: PLR0913 - what a test varies
    settings = agent_search.Settings(route="claude", model="claude-opus-5-5", effort="high", max_tokens=32_000,
                                     timeout_s=600.0, budget_s=budget_s)
    return evidence_order.run(
        run_id="eo-0000000000000001", answer=answer, question="Was hat sich geändert?", send=model,
        count=count or (lambda body, timeout: 900), settings=settings, pricing=PRICING, books=agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=limit),
        clock=tick or clock(),
    )


def sequence(answer: evidence_answer.EvidenceAnswer) -> list[list[str]]:
    blocks = [*answer.positions, *([answer.pair] if answer.pair else [])]
    return [[getattr(e, "approval", e.kind) for e in b.elements] for b in blocks]


def recorded(name: str) -> evidence_answer.EvidenceAnswer:
    """Revision 2 of an answer the real API recorded for the console."""
    return evidence_answer.EvidenceAnswer.model_validate(json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))[1])


def openings(answer: evidence_answer.EvidenceAnswer, role: str) -> list[str]:
    return [" ".join(e.text.split()[:2]) for b in answer.positions for e in b.elements if e.kind == "commentary" and e.role == role]


@pytest.mark.parametrize(("name", "role", "fixed", "turned"), [
    ("changed-6203.56", "beschreibung",
     ["Die aktualisierten", "Neu sind", "Patienten und", "Auch der", "In der"],
     ["Patienten und", "Auch der", "In der", "Neu sind", "Die aktualisierten"]),
    ("real-1368.00", "vorgeschichte",
     ["Das Neugeborenen-Screening", "Das Neugeborenen-Screening", "Diese Eigenheiten", "Das Neugeborenen-Screening", "Der Runde",
      "Bezugnehmend auf", "Nicht alle", "Ein erhöhter", "Ebenso weisen", "Die Geburtenzahlen", "Mit sinkenden"],
     # «Nicht alle geforderten Tariferhöhungen» speaks of the demand in the sentence before it
     ["Mit sinkenden", "Die Geburtenzahlen", "Ein erhöhter", "Ebenso weisen", "Der Runde", "Bezugnehmend auf", "Nicht alle",
      "Das Neugeborenen-Screening", "Das Neugeborenen-Screening", "Diese Eigenheiten", "Das Neugeborenen-Screening"]),
    # «Der Fehler wird ... behoben»: the error stands under the reasons, in section 4.1, not in the sentence of section 2.3 before it
    ("changed-6500.56", "beschreibung",
     ["Die aktualisierten", "Neu sind", "Patienten und", "Auch der", "In der", "Der Fehler"],
     ["Patienten und", "Auch der", "In der", "Neu sind", "Die aktualisierten", "Der Fehler"]),
    # the first two lean on what stands above them («In diesem Zusammenhang», «Mit dieser Massnahme»): they keep their place
    ("real-4700.00", "vorgeschichte",
     ["In diesem", "Mit dieser", "Das Neugeborenen-Screening", "Der Runde"],
     ["In diesem", "Mit dieser", "Der Runde", "Das Neugeborenen-Screening"]),
])
def test_a_sentence_that_points_back_stays_behind_the_one_it_speaks_of(name, role, fixed, turned, tmp_path):
    """The approved sentences of the recorded answers, put into the reverse order by the model."""
    answer = recorded(name)
    assert openings(answer, role) == fixed
    model = Model(reverse)
    ordered, facts = order(answer, model, tmp_path)
    assert facts.status == "ordered" and openings(ordered, role) == turned
    assert evidence_order.content_sha256(ordered) == evidence_order.content_sha256(answer)
    # the model reads the bound sentences as one text, each in its approved words
    said = json.loads(model.bodies[0]["messages"][0]["content"].split("<gruppen>")[1].split("</gruppen>")[0])
    (group,) = [g for g in said if g["role"] == role]
    whole = [e.text for b in answer.positions for e in b.elements if e.kind == "commentary" and e.role == role]
    assert " ".join(i["text"] for i in group["items"]) in " ".join(whole)


def test_a_word_inside_a_sentence_points_back_as_well():
    """4700.00 under «Folge»: «Die Kosteneinsparungen ... werden in Zukunft ebenfalls monitorisiert werden» says not what else is, so it stays
    behind the sentence before it, and «Gleichzeitig ...» with it. «Aufgrund der Tarifkürzung ... wird zudem ...» names what it adds to and
    may move."""
    answer = recorded("real-4700.00")
    assert openings(answer, "folge") == ["Aufgrund der", "Die Kosteneinsparungen", "Gleichzeitig läuft", "Basierend auf"]
    units = {g["role"]: [len(unit) for unit in g["units"]] for g in evidence_order.groups(answer)}
    assert units["folge"] == [3, 1]
    # «..., was ebenfalls zu Einsparungen ... führt» adds to its own sentence, not to the one before
    assert "Nach Anhören" in openings(answer, "grund")
    assert units["grund"] == [2, 1, 1]


def test_none_of_the_three_orders_the_author_compared_could_be_made_today():
    """What the console says beside his verdicts (``ORDER_SINCE``): on 26 December the model could still part sentences that
    point back to each other, and in each of his three comparisons it did. The verdicts stay as he gave them."""
    page = CONSOLE.parents[2] / "docs" / "evidence" / "2026-12-26-model-order"
    orders = json.loads((page / "orders.json").read_text(encoding="utf-8"))
    compared = json.loads((page / "sides.json").read_text(encoding="utf-8"))["comparisons"]
    parted = {}
    for name, comparison in compared.items():
        answer = recorded("real-" + comparison["answer"])
        offered = {(g["position"], g["role"]): g["units"] for g in evidence_order.groups(answer)}
        (cell,) = [c for c in orders["cells"] if (c["answer"], c["route"]) == (comparison["answer"], comparison["routes"][0])]
        for block, elements in evidence_order._blocks(answer):
            for role in {e.role for e in elements if e.kind == "commentary"}:
                fixed = orders["fixed"][comparison["answer"]].get(f"{block}/{role}")
                if fixed is None:
                    continue  # one sentence alone
                cards = [i for i, e in enumerate(elements) if e.kind == "commentary" and e.role == role and e.list_text is None]
                sentence = dict(zip(cards, fixed, strict=True))
                units = [[sentence[i] for i in unit] for unit in offered.get((block, role), [])]
                kept = [z for z in fixed if z not in sum(units, [])]
                order = cell["groups"][f"{block}/{role}"]
                whole = all(any(order[i:i + len(unit)] == unit for i in range(len(order))) for unit in units)
                if order[:len(kept)] != kept or not whole:
                    parted.setdefault(name, set()).add(f"{block}/{role}")
    assert parted == {
        "K1": {"1368.00/vorgeschichte", "4700.00/vorgeschichte"},
        "K2": {"4700.00/vorgeschichte"},
        "K3": {"1368.00/grund", "1368.00/vorgeschichte"},
    }
    assert "Keine der drei Reihenfolgen entstünde heute so." in (CONSOLE / "evidence-order.ts").read_text(encoding="utf-8")


def test_two_sentences_of_which_the_second_points_back_are_offered_to_no_model(tmp_path):
    """1779.00: «Da dieses Screening ...» speaks of the test in the sentence before it."""
    answer = recorded("changed-1779.00")
    assert openings(answer, "grund") == ["Das EDI", "Da dieses"]
    model = Model(reverse)
    ordered, _ = order(answer, model, tmp_path)
    assert openings(ordered, "grund") == ["Das EDI", "Da dieses"] and "Da dieses Screening" not in str(model.bodies)


@pytest.mark.parametrize(("text", "back"), [
    ("Auch der Umgang mit Varianten wurde präzisiert.", True),
    ("Ebenso weisen die Antragstellenden einen hohen Anteil aus.", True),
    ("Nebst den Skaleneffekten profitieren diese Analysen am stärksten.", True),
    ("Die Begründung dafür ist, dass die Argumente nicht zutreffen: • Als einziger Anbieter.", True),
    ("Die neue Position 3489.00 tritt per 1. Januar 2026 in Kraft. Diese Analyse ersetzt die Kultur.", False),
    ("Die Position 1779.00 ist beschränkt. Sie muss verordnet werden.", False),
    ("Neu sind unter anderem klarere Vorgaben.", False),
    ("Der Tarif per 1. Juli 2026 gilt für diese Analysen.", True),
    ("Daten aus der Erhebung zeigen eine Zunahme.", False),
    ("Erhöht wird der Tarif der Position 1368.00.", False),
])
def test_what_points_back_is_read_from_the_cards_first_sentence(text, back):
    assert evidence_order._points_back(text) is back


@pytest.mark.parametrize("selection", SELECTIONS)
def test_a_complete_permutation_reorders_within_position_and_role_and_the_content_stays_the_same(selection, tmp_path, monkeypatch):
    monkeypatch.setattr(evidence_order, "_points_back", lambda text: False)  # every second card may move
    answer = doubled(selection)
    ordered, facts = order(answer, Model(reverse), tmp_path)
    assert (facts.status, facts.origin) == ("ordered", "model")
    assert facts.groups == facts.moved > 0
    assert evidence_order.content_sha256(ordered) == evidence_order.content_sha256(answer)
    # each pair of cards of one role changed places; every other element kept its slot
    for before, after in zip(sequence(answer), sequence(ordered), strict=True):
        assert sorted(before) == sorted(after) and before != after
        for i, item in enumerate(before):
            if not item.startswith(("TEST-", "REAL-")) and item != "commentary":
                assert after[i] == item
    assert ordered.model_dump(exclude={"positions", "pair"}) == answer.model_dump(exclude={"positions", "pair"})


def test_the_model_may_order_the_two_follow_ups_of_4700_00_and_nothing_else(tmp_path):
    """Z03 and Z14 of the real sheet, both approved as «Folge» by TEST ticks (test_evidence_block1)."""
    fixed = test_evidence_block1.answer(["4700.00"], test_evidence_block1.with_follow_ups("Z03", "Z14"))
    model = Model(lambda offered: reply(json.dumps({"groups": [
        {"group": g["group"], "order": [i["id"] for i in g["items"]][:: -1 if g["role"] == "folge" else 1]} for g in offered
    ]})))
    ordered, facts = order(fixed, model, tmp_path)
    assert (facts.status, facts.moved) == ("ordered", 1)
    rows = [[a.split(":")[1] if ":" in a else a for a in block] for (block,) in (sequence(fixed), sequence(ordered))]
    at = rows[0].index("Z03")
    assert rows[0][at : at + 2] == ["Z03", "Z14"] and rows[1][at : at + 2] == ["Z14", "Z03"]
    assert rows[0][:at] + rows[0][at + 2 :] == rows[1][:at] + rows[1][at + 2 :]
    assert evidence_order.content_sha256(ordered) == evidence_order.content_sha256(fixed)
    # a sentence of this role moved into another group, left out or named twice: the fixed order
    offered = {g["role"]: g for g in evidence_order.groups(fixed)}
    folge, history = offered["folge"]["group"], offered["vorgeschichte"]["group"]
    for wrong in (
        {folge: ["k1"]}, {folge: ["k1", "k1"]}, {folge: ["k1", "k3"]}, {folge: ["k1", "k2", "k3"], history: ["k1", "k2"]},
    ):
        model = Model(lambda given, wrong=wrong: reply(json.dumps({"groups": [
            {"group": g["group"], "order": wrong.get(g["group"], [i["id"] for i in g["items"]])} for g in given
        ]})))
        kept, facts = order(fixed, model, tmp_path)
        assert (facts.status, facts.origin) == ("not_a_permutation", "fixed")
        assert sequence(kept) == sequence(fixed)


@pytest.mark.parametrize(
    ("answer", "status"),
    [
        (lambda o: reply(json.dumps({"groups": [{"group": g["group"], "order": [i["id"] for i in g["items"]][:1]} for g in o]})), "not_a_permutation"),
        (lambda o: reply(json.dumps({"groups": [{"group": g["group"], "order": [g["items"][0]["id"]] * len(g["items"])} for g in o]})), "not_a_permutation"),
        (lambda o: reply(json.dumps({"groups": [{"group": g["group"], "order": ["k99"] + [i["id"] for i in g["items"]][1:]} for g in o]})), "not_a_permutation"),
        (lambda o: reply(json.dumps({"groups": [{"group": g["group"], "order": [i["id"] for i in g["items"]]} for g in o][1:]})), "not_a_permutation"),
        (lambda o: reply(json.dumps({"groups": [{"group": g["group"], "order": [i["id"] for i in g["items"]], "why": FALSE} for g in o]})), "not_a_permutation"),
        (lambda o: reply(reverse(o) and json.loads(reverse(o))["content"][1]["text"] + " " + FALSE), "not_a_permutation"),
        (lambda o: reply(json.dumps({"groups": [{"group": [g["group"]], "order": [i["id"] for i in g["items"]]} for g in o]})), "not_a_permutation"),
        (lambda o: reply(json.dumps({"groups": [{"group": {"id": g["group"]}, "order": [i["id"] for i in g["items"]]} for g in o]})), "not_a_permutation"),
        (lambda o: reply(FALSE), "not_a_permutation"),
        (lambda o: json.dumps({**json.loads(reverse(o)), "content": [*json.loads(reverse(o))["content"], {"type": "text", "text": FALSE}]}), "not_a_permutation"),
        (lambda o: reply(FALSE, stop="refusal"), "refused_by_model"),
        (lambda o: reply(FALSE, stop="max_tokens"), "incomplete"),
        (lambda o: reply(json.loads(reverse(o))["content"][1]["text"], model="claude-opus-5"), "model_mismatch"),
        (lambda o: agent_search.Reply(status=None, text=None, failure="timeout"), "timeout"),
        (lambda o: agent_search.Reply(status=529, text=None, failure="http"), "provider_error"),
        (lambda o: "not json " + FALSE, "protocol_error"),
    ],
)
def test_anything_but_a_complete_permutation_keeps_the_fixed_order_with_a_fixed_status(answer, status, tmp_path):
    fixed = doubled("pair-a")
    ordered, facts = order(fixed, Model(answer), tmp_path)
    assert (facts.status, facts.origin, facts.status_text) == (status, "fixed", evidence_order.STATUS[status])
    assert sequence(ordered) == sequence(fixed) and facts.moved == 0
    assert FALSE not in facts.model_dump_json() and "99.9" not in ordered.model_dump_json()
    assert FALSE not in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8")


def test_a_late_result_keeps_the_fixed_order(tmp_path):
    fixed = doubled("1368.00")
    # each clock reading advances 0.6 s: the deadline (start + 2.0) holds at the count and at the
    # send, and has passed when the result is back
    ordered, facts = order(fixed, Model(reverse), tmp_path, budget_s=2.0, tick=clock(0.6))
    assert (facts.status, facts.origin) == ("late", "fixed") and sequence(ordered) == sequence(fixed)
    assert facts.steps[0].input_tokens == 900  # the call is accounted all the same


def test_nothing_to_order_asks_no_model_and_a_full_budget_sends_nothing(tmp_path):
    single = evidence_answer.EvidenceAnswer.model_validate(
        json.loads((FIXTURES / "test-4700.00.json").read_text(encoding="utf-8"))[1])
    model = Model(reverse)
    _, facts = order(single, model, tmp_path)
    assert (facts.status, facts.groups, facts.steps, model.bodies) == ("nothing_to_order", 0, [], [])
    _, facts = order(doubled("4700.00"), model, tmp_path, limit=0.5)
    assert (facts.status, facts.steps, model.bodies) == ("budget", [], [])


def test_the_request_offers_only_ids_and_the_approved_texts_under_a_strict_schema(tmp_path):
    answer = doubled("pair-a")
    model = Model(reverse)
    _, facts = order(answer, model, tmp_path)
    (body,) = model.bodies
    schema = body["output_config"]["format"]["schema"]
    assert (body["output_config"]["effort"], body["thinking"], "tools" in body) == ("high", {"type": "adaptive"}, False)
    assert schema["additionalProperties"] is False
    assert facts.steps[0].cost_usd == 0.0048  # 900 x 4 / 1e6 + 60 x 20 / 1e6
    offered = json.loads(body["messages"][0]["content"].split("<gruppen>")[1].split("</gruppen>")[0])
    texts = {i["text"] for g in offered for i in g["items"]}
    shown = {e.text for b in [*answer.positions, answer.pair] for e in b.elements if e.kind == "commentary"}
    assert texts <= shown


@pytest.mark.parametrize(("tokens", "status"), [(80_001, "input_too_long"), (None, "provider_error")])
def test_an_ordering_over_the_input_cap_or_not_countable_is_never_sent(tmp_path, tokens, status):
    model = Model(reverse)
    ordered, facts = order(doubled("pair-a"), model, tmp_path, count=lambda body, timeout: tokens)
    assert (facts.status, facts.origin, facts.steps, model.bodies) == (status, "fixed", [], [])
    assert not (tmp_path / "ledger.jsonl").exists()


def test_the_ordering_is_counted_first_and_reserved_at_its_count(tmp_path):
    asked: list[dict] = []
    model = Model(reverse)
    order(doubled("pair-a"), model, tmp_path, count=lambda body, timeout: asked.append(body) or 1000)
    assert [b["messages"] for b in asked] == [b["messages"] for b in model.bodies]
    events = [json.loads(line) for line in (tmp_path / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    # 1,100 input tokens (the count and its 10 % margin) at USD 8 per million and 32,000 output
    # tokens at USD 20 per million, times 1.1: USD 0.71368
    assert [e["reserved_usd"] for e in events if e["event"] == "reserve"] == [0.71368]


CONSOLE = Path(__file__).resolve().parents[2] / "apps" / "tarifguard" / "lib"


@pytest.mark.parametrize(
    ("file", "name", "texts", "technical"),
    [
        ("agent-search.ts", "OUTCOMES", agent_search.OUTCOMES, agent_search.TECHNICAL),
        ("evidence-order.ts", "ORDER_STATUS", evidence_order.STATUS, evidence_order.TECHNICAL),
    ],
)
def test_the_console_holds_the_same_codes_texts_and_technical_flags(file, name, texts, technical):
    """The console's strict schemas refuse a code, a text or a flag of their own, so the lists of
    the two languages must be the same, in the same order."""
    source = (CONSOLE / file).read_text(encoding="utf-8")
    listed = source.split(f"export const {name} = {{")[1].split("} as const;")[0]
    assert re.findall(r'^  (\w+): "([^"]+)",$', listed, re.MULTILINE) == [*texts.items()]
    assert len([line for line in listed.splitlines() if line.strip()]) == len(texts)  # no line unread
    flagged = source.split("TECHNICAL: ReadonlySet<")[1].split("([")[1].split("])")[0]
    assert set(re.findall(r'"(\w+)"', flagged)) == technical


def test_each_status_is_in_its_module_s_closed_type():
    assert set(get_args(agent_search.Outcome)) == set(agent_search.OUTCOMES)
    assert set(get_args(evidence_order.Status)) == set(evidence_order.STATUS)


@pytest.mark.parametrize("failure", ["timeout", "connection", "http"])
def test_an_ordering_sent_and_not_answered_keeps_its_reservation(tmp_path, failure):
    lost = agent_search.Reply(status=529 if failure == "http" else None, text=None, failure=failure)
    _, facts = order(doubled("pair-a"), Model(lambda o: lost), tmp_path)
    assert (facts.origin, facts.steps[0].cost_usd, facts.cost_usd, facts.cost_complete) == ("fixed", None, 0.0, False)
    # 990 input tokens (the count of 900 and its 10 % margin) at USD 8 per million and 32,000
    # output tokens at USD 20 per million, times 1.1: USD 0.712712
    assert agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=100.0).committed() == 0.712712


def test_an_ordering_whose_settlement_cannot_be_written_keeps_the_fixed_order_and_its_facts(tmp_path, monkeypatch):
    def full(event: dict, name: str = "settle") -> None:
        if event["event"] == name:
            raise OSError(28, "No space left on device")

    write = agent_search._append
    monkeypatch.setattr(agent_search, "_append", lambda path, event: (full(event), write(path, event)))
    answer = doubled("pair-a")
    ordered, facts = order(answer, Model(reverse), tmp_path)
    assert (ordered, facts.status, facts.technical) == (answer, "books_unwritable", True)
    assert facts.status_text == "Kostenbücher nicht beschreibbar: feste Reihenfolge"
    assert (facts.cost_usd, facts.cost_complete) == (0.0048, True)  # what the provider reported is kept
    # the books keep the call at its reservation
    assert agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=100.0).committed() == 0.712712


def test_an_ordering_measured_by_its_usage_has_a_complete_cost(tmp_path):
    _, facts = order(doubled("pair-a"), Model(reverse), tmp_path)
    assert (facts.cost_usd, facts.cost_complete) == (0.0048, True)
    _, none = order(evidence_answer.EvidenceAnswer.model_validate(
        json.loads((FIXTURES / "test-4700.00.json").read_text(encoding="utf-8"))[1]), Model(reverse), tmp_path / "b")
    assert (none.steps, none.cost_complete) == ([], True)  # nothing sent: nothing left unmeasured


def test_a_local_ordering_costs_nothing_whether_or_not_it_is_answered(tmp_path):
    settings = agent_search.Settings(route="local", model="qwen3:4b-instruct-2507-q4_K_M", effort=None,
                                     max_tokens=32_000, timeout_s=600.0, budget_s=600.0)
    free = generation.Pricing(input=0, output=0, cache_write_5m=0, cache_write_1h=0, cache_read=0,
                              source="local", retrieved="2026-12-20")
    _, facts = evidence_order.run(
        run_id="eo-0000000000000002", answer=doubled("pair-a"), question="Was hat sich geändert?",
        send=Model(lambda o: agent_search.Reply(status=None, text=None, failure="timeout")),
        count=lambda body, timeout: None, settings=settings, pricing=free,
        books=agent_search.Books(path=tmp_path / "ledger.jsonl", limit_usd=0.0), clock=clock(),
    )
    assert (facts.status, facts.steps[0].cost_usd, facts.steps[0].cost_basis) == ("timeout", 0.0, "lokal, keine Kosten")
    assert (facts.cost_usd, facts.cost_complete) == (0.0, True)
