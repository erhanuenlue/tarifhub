"""Offline tests of the new questions' preparation (#184): the protection check on an invented
split, the run export and the blind sheet. Nothing here reads the real split."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import judge_questions as jq


class Lock:
    """An invented lock: one edition is held back."""

    def reason(self, edition: str) -> str | None:
        """Why an edition may not be read, or None."""
        return "held back" if edition == "2030-01-01" else None


PARTS = {"2030-07-01": {"sections": {"9.9"}, "pages": {7}}}


def passage(edition="2030-07-01", section="1.1", page=1) -> dict:
    return {"edition": edition, "section": section, "page": page}


def test_a_question_passes_only_when_every_passage_is_permitted():
    def check(*passages):
        return jq.permitted(passages, Lock(), PARTS)

    assert check(passage(), passage(page=2))
    assert not check(passage(), passage(section="9.9"))
    assert not check(passage(), passage(page=7))
    assert not check(passage(), passage(edition="2030-01-01"))
    assert not check()  # nothing supplied is nothing decided
