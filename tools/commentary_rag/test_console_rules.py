"""The rules the console shows are the lines the model gets (console_rules.py)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import console_rules
import evidence_agent
import generation


def test_the_console_s_file_holds_the_lines_of_the_prompt_and_the_limits_of_the_search():
    assert console_rules.TARGET.read_text("utf-8") == console_rules.dump(console_rules.rules())


def test_each_line_is_part_of_what_the_agent_s_first_call_sends():
    sent = f"{generation.SYSTEM_PROMPT}\n\n{evidence_agent.INSTRUCTION}"
    shown = console_rules.rules()
    assert len(shown["rules"]) == 4
    for rule in shown["rules"]:
        assert rule["text"] in sent and "\n" not in rule["text"]
    assert (shown["tool"], shown["searches"], shown["passages"]) == ("search_commentary", 2, 10)


def test_a_line_that_is_gone_or_stands_twice_stops_the_script():
    for text in ("nothing of it", "Use it. Use it."):
        with pytest.raises(ValueError):
            console_rules.excerpt(text, "Use", "it.")
