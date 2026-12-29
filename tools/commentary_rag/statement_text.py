"""Whether the text of a statement is whole: no sentence broken off, no technical mark left in it.

The model reads its passages inside marks (``<passage id="2026-07-01/p4/s2.4/2" ...>``) and now and
then copies one into its text, or stops in the middle of a sentence. No source check looks at that:
the words that are there stand in the passage. ``broken`` says why such a text is not shown. It never
changes a text: what a reader sees is what the checks read, or nothing.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence

import attribution

RULE = "statement-text/1"
BROKEN = "broken_text"
REASONS = {BROKEN: "Der Text der Aussage ist abgebrochen oder enthält technische Zeichen"}
CUT, MARK = "cut", "mark"

# a passage number («2026-07-01/p4/s2.4/2»), a tag of the prompt, or its attribute without the tag
_MARK = re.compile(
    r"\d{4}-\d{2}-\d{2}/p\d+|</?\s*(?:passagen?|tabellenkopf|chunk|frage|ausgaben|suchergebnis|bereits_geliefert)\b"
    r"|\b(?:passage|chunk)[ _]id\b", re.IGNORECASE
)
# a sentence ends at its mark, or at the dash of a round amount («um CHF 5.-»), before what closes it
_END = re.compile(r"(?:[.!?…]|\.[-–])[\s»“”\"'’)\]]*$")
# A trailing ellipsis can end a complete sentence. After a dangling subordinate clause it
# marks an omission instead («..., dass die Vergütung ...»).
_UNFINISHED = re.compile(r"\b(?:dass|weil|ob|wenn|da|damit|indem)\s+(?:(?:der|die|das|ein\w*)\s+\w+\s*)?(?:\.{3}|…)\s*$", re.I)
# or at the end of a quotation that the text announces: «Im Kommentar steht: «...»»
_QUOTED = re.compile(r":\s*(?:«[^«»]*»|„[^„“”\"]*[“”\"])\s*$")
# what opens, and what may close it: models end «„» with any of three signs
_PAIRS = (("«", "»"), ("„", "“”\""), ("(", ")"), ("[", "]"))


def broken(text: str) -> str | None:
    """``mark`` for a text with a technical mark in it, ``cut`` for one that stops before its sentence
    ends or leaves a quotation or a bracket open; None for a whole one."""
    if _MARK.search(text):
        return MARK
    if _UNFINISHED.search(text):
        return CUT
    if not (_END.search(text) or _QUOTED.search(text)) or any(text.count(a) > sum(map(text.count, b)) for a, b in _PAIRS):
        return CUT
    return None


def withheld(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
) -> dict[int, attribution.Held]:
    """The released statements whose text is not whole, by index. What the code confirmed it has read
    word by word (``brief_confirmation``)."""
    return {
        r["index"]: attribution.Held(BROKEN, (), {}, rule=RULE)
        for r in rows
        if r["where"] == "claims" and r["released"] and r["confirmed_by"] != "brief"
        and broken(claims[r["index"]]["text"])
    }
