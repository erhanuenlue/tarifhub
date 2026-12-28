"""Models that answer from a script and count how often they were asked."""

import json


def answer(raw, stop: str = "stop", model: str = "scripted") -> dict:
    return {
        "raw": raw if isinstance(raw, str) else json.dumps(raw),
        "stop": stop,
        "model": model,
        "answered_by": model,
        "provider": "scripted",
        "seconds": 1.0,
        "waited_s": 0.0,
        "input_tokens": 10,
        "output_tokens": 5,
        "cost_usd": 0.0,
        "started_ns": 1,
        "ended_ns": 2,
    }


def reading(sids: list[str], marked: list[str]) -> dict:
    return {"saetze": [{"s": s, "gilt_fuer": "Position", "grund": s in marked, "aenderung": False} for s in sids]}


def verdict(urteil: str, **more) -> dict:
    fits = {"bleibt": "ja", "weg": "nein", "unklar": "unklar"}[urteil]
    return {"gilt_fuer": "Position", "trifft_zu": fits, "erklaert_warum": fits, "urteil": urteil} | more


def same(change_ids, marks: list[str]) -> dict[str, list[str]]:
    return {change_id: list(marks) for change_id in change_ids}


class Script:
    """``readings`` in order, ``verdicts`` per sentence (a list is used up try by try)."""

    def __init__(self, readings: list, verdicts: dict | None = None):
        self.readings, self.verdicts, self.asked = list(readings), dict(verdicts or {}), []

    def __call__(self, role, model, text, schema, change_id, seed, at) -> dict:
        self.asked.append({"role": role, "model": model, "text": text, "seed": seed, **at})
        if role == "reader":
            given = self.readings.pop(0)
        else:
            given = self.verdicts[at["sid"]]
            given = given.pop(0) if isinstance(given, list) else given
        return given if isinstance(given, dict) and "raw" in given else answer(given)

    def count(self, role: str) -> int:
        return sum(call["role"] == role for call in self.asked)
