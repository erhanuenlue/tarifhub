"""Offline tests for the adapter-export parity check (no server, no model)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_export as xe

SENTENCE = "Die Position 1234.56 wird angepasst."
ITEMS = [
    {"sentence_id": f"s{i}", "edition": "2022-07-01", "sentence": SENTENCE}
    for i in range(3)
]
ANSWER = json.dumps(
    {
        "aenderungen": [
            {
                "position": "1234.56",
                "art": ["text"],
                "gueltig_ab": "2022-07-01",
                "tp_alt": None,
                "tp_neu": None,
                "beleg": [0, 20],
                "begruendung": None,
            }
        ]
    },
    separators=(",", ":"),
)


def raw(sentence_id: str, text: str, finish: str = "stop") -> dict:
    return {"sentence_id": sentence_id, "text": text, "finish_reason": finish}


def test_parity_counts_equal_texts_and_equal_records() -> None:
    native = [raw("s0", ANSWER), raw("s1", ANSWER), raw("s2", ANSWER)]
    exported = [
        raw("s0", ANSWER),
        raw("s1", ANSWER.replace(":", ": ")),  # same records, other text
        raw("s2", ANSWER.replace("[0,20]", "[0,21]")),
    ]
    result = xe.compare(ITEMS, native, exported)
    assert result["n"] == 3
    assert result["text_equal"] == 1
    assert result["records_equal"] == 2
    assert result["both_valid"] == 3
    assert [d["sentence_id"] for d in result["differences"]] == ["s1", "s2"]


def test_a_truncated_export_answer_is_not_equal() -> None:
    native = [raw("s0", ANSWER), raw("s1", ANSWER), raw("s2", ANSWER)]
    exported = [raw("s0", ANSWER, "length"), raw("s1", ANSWER), raw("s2", ANSWER)]
    result = xe.compare(ITEMS, native, exported)
    assert result["records_equal"] == 2 and result["both_valid"] == 2


def test_the_completion_request_sends_the_rendered_prompt_greedily() -> None:
    body = xe.completion_request(ITEMS[0], max_tokens=64)
    assert body["prompt"].endswith("<|im_start|>assistant\n<think>\n\n</think>\n\n")
    assert SENTENCE in body["prompt"]
    assert body["n_predict"] == 64 and body["temperature"] == 0.0 and body["top_k"] == 1
    assert body["cache_prompt"] is False and body["stream"] is False


def test_the_ollama_request_is_raw_and_greedy() -> None:
    body = xe.generate_request(ITEMS[0], "z3-seed0", max_tokens=64)
    assert (
        body["raw"] is True and body["model"] == "z3-seed0" and body["stream"] is False
    )
    assert body["prompt"] == xe.completion_request(ITEMS[0], max_tokens=64)["prompt"]
    assert body["options"]["temperature"] == 0.0 and body["options"]["top_k"] == 1
    assert body["options"]["num_predict"] == 64
