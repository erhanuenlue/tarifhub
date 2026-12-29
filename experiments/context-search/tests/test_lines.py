"""The requests for a line and what code checks in the answers, with an invented model."""

import io
import json

import lines
import pytest
from common import DATA, passages

LONG, SHORT = passages()[0], next(p for p in passages() if p["edition"] == "2023-03-01")


def answer(text, **changed):
    return {"text": text, "finished": True, "stopped": "end_turn", "model": "m", "tokens": {"input": 1, "output": 1}} | changed


def words(text):
    return len(text.split())


def test_our_instruction_is_the_system_prompt_and_the_commentary_is_cached():
    body = lines.request("ours", LONG)
    same, rest = body["messages"][0]["content"]
    assert body["system"] == (DATA / "line-instruction.txt").read_text(encoding="utf-8").strip()
    assert same["cache_control"] == {"type": "ephemeral"}
    assert "gültig ab 1. Juli 2022" in same["text"] and all(p["text"] in same["text"] for p in passages() if p["edition"] == "2022-07-01")
    assert LONG["text"] in rest["text"] and "cache_control" not in rest
    assert (body["model"], body["output_config"]) == ("claude-opus-5-6", {"effort": "medium"})
    assert not {"thinking", "temperature", "tool_choice", "fallbacks"} & set(body)


def test_the_published_instruction_keeps_its_wording_with_one_addition():
    body = lines.request("published", SHORT)
    wording = (DATA / "published-instruction.txt").read_text(encoding="utf-8").strip()
    asked = "".join(block["text"] for block in body["messages"][0]["content"])
    filled = wording.replace("{{WHOLE_DOCUMENT}}", lines.document("2023-03-01")).replace("{{CHUNK_CONTENT}}", SHORT["text"])
    assert asked == filled + " Answer in German."
    assert "system" not in body


@pytest.mark.parametrize(
    ("said", "wrong"),
    [
        (answer("Eine Zeile."), []),
        (answer("  "), ["empty"]),
        (answer("Eine\n\nZweite"), ["more than one paragraph"]),
        (answer("Wort " * 91), ["91 words"]),
        (answer("Eine", finished=False, stopped="max_tokens"), ["not finished: max_tokens"]),
        (answer("", finished=False, stopped="refusal"), ["not finished: refusal", "empty"]),
    ],
)
def test_what_code_rejects(said, wrong):
    assert lines.problems(said, {"text": "Stelle"}, words, most_words=90) == wrong


def test_the_word_limit_is_ours_and_the_token_limit_is_for_all():
    assert lines.problems(answer("Wort " * 91), {"text": "Stelle"}, words, most_words=None) == []
    assert lines.problems(answer("Wort " * 80), {"text": "Stelle " * 433}, words, most_words=90) == ["line and passage together 513 tokens"]


def test_numbers_that_stand_nowhere_in_the_commentary():
    line = "Ausgabe gültig ab 1. Juli 2022, Position 3186.10, dazu 3186.99 und 2031."
    assert lines.foreign_numbers(line, "2022-07-01") == ["3186.99", "2031"]


def test_a_rejected_line_is_asked_for_once_more_and_no_other(monkeypatch, tmp_path):
    monkeypatch.setattr(lines, "DATA", tmp_path)
    asked = []

    def ask(instruction, passage, number):
        asked.append((passage["id"], number))
        return answer("" if passage["id"] == LONG["id"] and number == 1 else "Eine Zeile.")

    lines.write("published", ask, words, "published")
    assert asked[:3] == [(LONG["id"], 1), (LONG["id"], 2), (passages()[1]["id"], 1)]
    assert len(asked) == 107
    held = json.loads((tmp_path / "lines-published.json").read_text(encoding="utf-8"))
    assert lines.summary(held)["asked_twice"] == [LONG["id"]]
    lines.write("published", ask, words, "published")  # a second start asks for nothing
    assert len(asked) == 107


def test_our_instruction_stops_where_a_line_stays_rejected(monkeypatch, tmp_path):
    monkeypatch.setattr(lines, "DATA", tmp_path)
    with pytest.raises(SystemExit, match="without a line"):
        lines.write("ours", lambda *_: answer(""), words, "ours")


@pytest.mark.parametrize("names", [{}, {"TARIFHUB_ANTHROPIC_KEY": "x", "ANTHROPIC_API_KEY": "y"}])
def test_the_client_is_refused_without_its_own_key_or_beside_the_other(monkeypatch, names):
    for name, value in names.items():
        monkeypatch.setenv(name, value)
    with pytest.raises(SystemExit, match="refused"):
        lines.claude()


def test_the_local_model_is_asked_whole_or_not_at_all(monkeypatch, tmp_path):
    asked = {}

    class Direct:
        """Ollama's answer without Ollama."""

        def open(self, request, timeout):
            """Keeps the request and answers as /api/chat does."""
            asked.update(json.loads(request.data), url=request.full_url)
            said = {"model": lines.LOCAL_WRITER, "message": {"content": " Eine Zeile. "}, "done_reason": "stop", "prompt_eval_count": 9, "eval_count": 3}
            return io.BytesIO(json.dumps(said).encode())

    monkeypatch.setattr(lines, "LOCK", str(tmp_path / "lock"))
    monkeypatch.setattr(lines.urllib.request, "build_opener", lambda *_: Direct())
    said = lines.ask_local("ours", LONG, seed=2)
    assert (said["finished"], said["text"].strip(), said["tokens"]) == (True, "Eine Zeile.", {"input": 9, "output": 3})
    assert asked["options"] == {"temperature": 0, "seed": 2, "num_ctx": 16384}
    assert (asked["think"], asked["truncate"], asked["shift"], asked["stream"]) == (False, False, False, False)
    assert asked["url"] == "http://127.0.0.1:11434/api/chat"
    assert said["seconds"] >= 0 and "thinking" not in said
    assert [m["role"] for m in asked["messages"]] == ["system", "user"]
    assert LONG["text"] in asked["messages"][1]["content"]
