"""The repair of 29 December 2026, before any arm read an untouched change: the small model cannot leave the schema, a
reading has exactly one entry per sentence, every answer is kept whole, and what is measured stayed byte for byte."""

import importlib.util
import json
import types

import pytest
from langgraph.checkpoint.memory import InMemorySaver
from scripted import Script, answer, reading, verdict

from reason_review import cases, config, flow, freeze, models, optimise, request, view

KNOWN = "A09"  # a change of the group learn
SIDS = cases.sids(KNOWN)
spec = importlib.util.spec_from_file_location("score", config.EVIDENCE / "score.py")
score = importlib.util.module_from_spec(spec)
spec.loader.exec_module(score)

BEFORE_THE_RESTART = {  # SHA-256 at commit fbfdb0d1, which brought the judgement in
    "docs/evidence/2026-12-28-reason-review/rule.md": "6061b966abec0ddab318fbc21526f48a684186afe81b2bdec24e17364bbb6fcb",
    "docs/evidence/2026-12-28-reason-review/score.py": "4f2e5d5dcf9031d30cb7bf7f06699de445552d94771f9eb5a547f36372239051",
    "docs/evidence/2026-12-28-reason-review/judgement.json": "37d4f1119257d8d0fa6dcb6c7f6b1d961e26730df5eb8267f655797300199011",
    "experiments/reason-review/data/cases.json": "5d40801a499fe27f71a93edd1b206f774a9d72b1bd5c085a3dabcbb20de06481",
    "experiments/reason-review/data/leser-von-hand.txt": "16f90b39dd9d069351640de202a40c2027d4cebecbbb5d8ec49df4c582be3643",
    "experiments/reason-review/data/gegenleser-von-hand.txt": "1d610bf2aa1ff773a2d8d5bf8d44f52f77abad47ef58561f0e099b800f8771c9",
    "experiments/reason-review/data/leser-produkt.txt": "873e6f1d61088c1c9f333dcb8cde7def1c44b1ef736f297630e4eec86ecebffa",
}


def per_sentence(marked=(), **odd) -> dict:
    """A reading of the new form: one key per sentence."""
    return {s: {"gilt_fuer": "Position", "grund": s in marked, "aenderung": False} for s in SIDS} | odd


def stored(text: str, stop: str = "stop") -> dict:
    return answer(request.old_form(text), stop=stop)


# --- what is measured did not change ------------------------------------------------------------------


def test_rule_count_cases_judgement_and_instructions_are_byte_for_byte_those_from_before_the_restart():
    assert {path: freeze.sha256(path) for path in BEFORE_THE_RESTART} == BEFORE_THE_RESTART


def test_the_repair_speaks_for_the_call_only_and_every_other_frozen_file_is_as_the_rule_lists_it():
    rule, call = freeze.table(freeze.RULE), freeze.table(freeze.CALL)
    assert set(rule) == set(freeze.FROZEN) and set(call) == set(freeze.REPAIRED) < set(freeze.FROZEN)
    assert not set(freeze.REPAIRED) & set(BEFORE_THE_RESTART)
    for path in freeze.FROZEN:
        assert freeze.sha256(path) == (call | {p: h for p, h in rule.items() if p not in call})[path], path
    assert all(rule[path] != call[path] for path in freeze.REPAIRED)  # a file is listed only if the repair changed it


# --- one entry per sentence ---------------------------------------------------------------------------


def test_the_schema_of_a_reading_has_one_required_key_per_sentence_and_no_optional_one():
    for change_id in cases.changes():
        sids = cases.sids(change_id)
        schema = request.reader_schema(sids)
        assert list(schema["properties"]) == schema["required"] == sids and schema["additionalProperties"] is False
        for entry in schema["properties"].values():
            assert list(entry["properties"]) == entry["required"] == ["gilt_fuer", "grund", "aenderung"]
            assert entry["additionalProperties"] is False
        assert request.for_sentences(schema)
        assert not {"minItems", "maxItems", "maxLength", "pattern"} & set(json.dumps(schema).replace('"', " ").split())
    assert not request.for_sentences(request.CRITIC_SCHEMA) and not request.for_sentences(optimise.WRITER_SCHEMA)


def test_a_reading_of_the_new_form_becomes_the_rows_that_were_read_before():
    text = json.dumps(per_sentence(["S2"]))
    assert json.loads(request.old_form(text)) == reading(SIDS, ["S2"])
    rows, problem = request.read_reader(stored(text), SIDS)
    assert problem == "" and [row["s"] for row in rows] == SIDS and [row["s"] for row in rows if row["grund"]] == ["S2"]
    assert score.marked(stored(text), SIDS) == ["S2"]


def test_an_entry_cannot_rename_its_sentence_and_a_field_beyond_the_schema_is_ignored():
    odd = per_sentence(S1={"s": "S2", "gilt_fuer": "x", "grund": True, "aenderung": False, "warum": "weil"}, bemerkung="eine")
    rows, _ = request.read_reader(stored(json.dumps(odd)), SIDS)
    assert [row["s"] for row in rows if row["grund"]] == ["S1"] and "warum" not in rows[0]
    assert score.marked(stored(json.dumps(odd)), SIDS) == ["S1"]


ONE_MORE = ', "S1": {"gilt_fuer": "x", "grund": true, "aenderung": false}}'
UNREADABLE = {
    "leaves a sentence out": (json.dumps({s: e for s, e in per_sentence().items() if s != SIDS[-1]}), "lässt Sätze aus"),
    "invents a sentence": (json.dumps(per_sentence(S99={"gilt_fuer": "x", "grund": True, "aenderung": False})), "die es nicht gibt"),
    "names a sentence twice": (json.dumps(per_sentence())[:-1] + ONE_MORE, "nennt Sätze doppelt: S1"),
    "an entry that is no object": (json.dumps(per_sentence(S1="ja")), "nicht im verlangten Format"),
    "an entry without grund": (json.dumps(per_sentence(S1={"gilt_fuer": "x", "aenderung": False})), "nicht im verlangten Format"),
    "a word instead of yes or no": (json.dumps(per_sentence(S1={"gilt_fuer": "x", "grund": "ja", "aenderung": False})), "nicht im verlangten Format"),
    "a list": (json.dumps([per_sentence()]), "nicht im verlangten Format"),
    "the old form": (json.dumps(reading(SIDS, ["S1"])), "lässt Sätze aus"),
    "no sentence at all": ("{}", "lässt Sätze aus"),
    "cut text": (json.dumps(per_sentence())[:-9], "kein lesbares JSON"),
    "nothing": ("", "kein lesbares JSON"),
}


@pytest.mark.parametrize("name", UNREADABLE)
def test_what_was_unreadable_stays_unreadable_for_the_flow_and_for_the_count(name):
    text, why = UNREADABLE[name]
    rows, problem = request.read_reader(stored(text), SIDS)
    assert rows is None and why in problem
    assert score.marked(stored(text), SIDS) is None


def test_an_answer_that_was_cut_is_unreadable_whatever_it_holds():
    cut = stored(json.dumps(per_sentence(["S1"])), stop="length")
    assert request.read_reader(cut, SIDS) == (None, "nicht fertig geworden (length)") and score.marked(cut, SIDS) is None


# --- the call ---------------------------------------------------------------------------------------


@pytest.fixture
def ollama(monkeypatch):
    """Ollama answers from ``given``; ``sent`` holds every request."""
    box = types.SimpleNamespace(sent=[], given={"response": json.dumps(per_sentence(["S1"])), "done_reason": "stop"})

    def generate(path, body):
        box.sent.append((path, body))
        return {"model": body["model"], "done": True, "prompt_eval_count": 7, "eval_count": 3, "eval_duration": 5} | box.given

    monkeypatch.setattr(models, "_digest", lambda model: "0" * 64)
    monkeypatch.setattr(models, "_ollama", generate)
    return box


def test_the_small_model_is_asked_so_that_the_schema_binds_from_the_first_token(ollama):
    text = request.reader_text("ANWEISUNG", KNOWN)
    schema = request.reader_schema(SIDS)
    models.send(config.SMALL, text, schema, change_id=KNOWN, seed=3)
    (path, body), = ollama.sent
    assert path == "/api/generate" and "messages" not in body  # on /api/chat it may write a free block first
    assert body["raw"] is True and body["prompt"] == f"<|im_start|>user\n{text}<|im_end|>\n<|im_start|>assistant\n"
    assert body["think"] is False and body["format"] == schema and body["stream"] is False
    assert (body["truncate"], body["shift"]) == (False, False)
    assert body["options"] == {"temperature": 0, "seed": 3, "num_ctx": 8192, "num_predict": config.NUM_PREDICT}
    assert 4096 <= config.NUM_PREDICT < config.NUM_CTX


def test_every_answer_is_kept_whole_and_a_reading_is_also_kept_as_rows(ollama):
    ollama.given |= {"thinking": "a free block, if one ever comes again"}
    got = models.send(config.SMALL, request.reader_text("ANWEISUNG", KNOWN), request.reader_schema(SIDS), change_id=KNOWN)
    assert got["response"] == {"model": config.SMALL, "done": True, "prompt_eval_count": 7, "eval_count": 3, "eval_duration": 5} | ollama.given
    assert got["stop"] == "stop" and got["raw"] == request.old_form(got["response"]["response"])
    assert got["parameters"] == {"temperature": 0, "seed": 1, "num_ctx": 8192, "num_predict": config.NUM_PREDICT, "think": False}
    rows, _ = request.read_reader(got, SIDS)
    assert [row["s"] for row in rows if row["grund"]] == ["S1"]

    ollama.given = {"response": json.dumps(verdict("weg")), "done_reason": "stop"}
    text = request.critic_text("ANWEISUNG", KNOWN, "S1")
    got = models.send(config.SMALL, text, request.CRITIC_SCHEMA, change_id=KNOWN)
    assert got["raw"] == got["response"]["response"] and request.read_critic(got)[0]["urteil"] == "weg"  # no reading: as it came


def test_an_answer_at_the_ceiling_is_kept_and_counts_as_unreadable(ollama):
    ollama.given = {"response": json.dumps(per_sentence())[:40], "done_reason": "length"}
    got = models.send(config.SMALL, request.reader_text("ANWEISUNG", KNOWN), request.reader_schema(SIDS), change_id=KNOWN)
    assert got["stop"] == "length" and got["response"]["response"] == json.dumps(per_sentence())[:40]
    assert request.read_reader(got, SIDS) == (None, "nicht fertig geworden (length)")


def test_the_large_model_gets_the_same_schema_and_its_answer_is_kept_whole(monkeypatch):
    asked = []
    whole = {
        "id": "msg_1",
        "content": [{"type": "thinking", "thinking": "", "signature": "x"}, {"type": "text", "text": json.dumps(per_sentence(["S2"]))}],
        "model": config.LARGE,
        "stop_reason": "end_turn",
        "usage": {"input_tokens": 11, "output_tokens": 13},
    }

    def to_dict(mode="python"):
        assert mode == "json"
        return whole

    message = types.SimpleNamespace(
        content=[types.SimpleNamespace(**block) for block in whole["content"]],
        usage=types.SimpleNamespace(**whole["usage"]),
        stop_reason=whole["stop_reason"],
        model=whole["model"],
        to_dict=to_dict,
    )
    client = types.SimpleNamespace(messages=types.SimpleNamespace(create=lambda **given: asked.append(given) or message))
    monkeypatch.setattr(models, "_claude", lambda: client)
    schema = request.reader_schema(SIDS)
    got = models.send(config.LARGE, request.reader_text("ANWEISUNG", KNOWN), schema, change_id=KNOWN)
    assert asked[0]["output_config"] == {"effort": "medium", "format": {"type": "json_schema", "schema": schema}}
    assert asked[0]["max_tokens"] == 16000 and set(asked[0]) == {"model", "max_tokens", "messages", "output_config"}
    assert got["response"] == whole and got["stop"] == "end_turn" and (got["input_tokens"], got["output_tokens"]) == (11, 13)
    assert score.marked(got, SIDS) == ["S2"] == [row["s"] for row in request.read_reader(got, SIDS)[0] if row["grund"]]


# --- every reader gets the schema of its own section ----------------------------------------------


def test_the_flow_and_the_search_ask_with_the_schema_of_the_section(tmp_path, monkeypatch):
    seen = []

    def ask(role, model, text, schema, change_id, seed, at):
        seen.append(schema)
        return answer(reading(SIDS, []))

    flow.advance(flow.build(ask, InMemorySaver()), "r", KNOWN, {"critic": None})

    def send(model, text, schema, *, change_id=None, seed=1):
        seen.append(schema)
        return answer(reading(SIDS, []))

    monkeypatch.setattr(optimise, "FOLDER", tmp_path / "gepa")
    optimise._book.cache_clear()
    optimise.read("ANWEISUNG", KNOWN, send)
    assert seen == [request.reader_schema(SIDS)] * 2 and not hasattr(request, "READER_SCHEMA")


def test_a_live_run_keeps_every_answer_whole_also_the_critics_and_the_unreadable_ones(monkeypatch):
    """The page has no book of answers beside the saved run, so the run itself keeps them. They are not shown and not traced."""
    monkeypatch.setattr(config, "RUNS", config.RUNS / "whole")
    readings = [answer("kein JSON") | {"response": {"id": "MSG_R1"}}, answer(reading(SIDS, ["S2"])) | {"response": {"id": "MSG_R2"}}]
    verdicts = {"S2": [answer("kein JSON") | {"response": {"id": "MSG_C1"}}, answer(verdict("bleibt")) | {"response": {"id": "MSG_C2"}}]}
    app = flow.build(Script(readings, verdicts), InMemorySaver())
    flow.advance(app, "r", KNOWN, {})
    snapshot = app.get_state(flow.config_of("r"))
    kept = snapshot.values["answers"]
    assert [a["response"]["id"] for a in kept] == ["MSG_R1", "MSG_R2", "MSG_C1", "MSG_C2"]
    assert [(a["role"], a["round"], a["attempt"], a.get("sid")) for a in kept] == [("reader", 1, 1, None), ("reader", 1, 2, None), ("critic", 1, 1, "S2"), ("critic", 1, 2, "S2")]
    assert [a["stop"] for a in kept] == ["stop"] * 4 and kept[0]["raw"] == "kein JSON"
    assert "MSG_" not in json.dumps(view.view(snapshot)) and "MSG_" not in (config.RUNS / "spans.jsonl").read_text(encoding="utf-8")


# --- the stored answers -------------------------------------------------------------------------------


def kept() -> list[tuple[str, dict]]:
    """Every answer stored since the repair, with the file it lies in. The discarded search has no whole answers."""
    found = []
    for file in sorted(config.EVIDENCE.rglob("*.jsonl")):
        if "discarded-search" not in file.parts and file.name != "first-tries.jsonl" and file.name != "cause.jsonl":
            lines = file.read_text(encoding="utf-8").splitlines()
            found += [(str(file.relative_to(config.EVIDENCE)), record) for record in map(json.loads, lines) if "raw" in record]
    return found


def test_every_stored_answer_is_whole_and_its_rows_can_be_made_again_from_what_came():
    for name, record in kept():
        whole = record["response"]
        if record["provider"] == "ollama":
            text, stop = whole["response"], whole["done_reason"]
        else:
            texts = [block["text"] for block in whole["content"] if block["type"] == "text"]
            text, stop = texts[-1] if texts else "", whole["stop_reason"]
        reading = record.get("role", "reader") == "reader" and not name.endswith("writer.jsonl")
        assert record["stop"] == stop, name
        assert record["raw"] == (request.old_form(text) if reading else text), name


def test_no_stored_reading_since_the_repair_left_the_schema_before_it_began():
    for name, record in kept():
        if record["provider"] == "ollama":
            assert not record["response"].get("thinking"), name  # the free block of the old call
            assert record["parameters"]["num_predict"] == config.NUM_PREDICT and record["parameters"]["think"] is False, name
