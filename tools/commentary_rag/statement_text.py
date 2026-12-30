"""Whether the text of a statement is whole: no sentence broken off, no technical mark left in it.

The model reads its passages inside marks (``<passage id="2026-07-01/p4/s2.4/2" ...>``) and now and
then copies one into its text, or stops in the middle of a sentence. No source check looks at that:
the words that are there stand in the passage. ``broken`` says why such a text is not shown. It never
changes a text. When a product check removes a statement, references to it go too.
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


# An explicit pronoun can refer back even when the sentence names another position.
_REFERENCE = re.compile(
    r"\b(?:dies\w*|jene[rsmn]?|solche\w*|beiden?|sie|ihn|ihm|ihr\w*|damit|dadurch|dafür|dagegen|daraus|darauf|"
    r"daran|dabei|dazu|darin|davon(?!\s+aus)|darum|daher|deshalb|deswegen|demnach|folglich|somit|hier\w*)\b|^\s*so\b", re.I
)
_SUBJECT = re.compile(
    r"\b(?:die|der|den|dem)\s+(?:\w+\s+)?(?:Reduktion|Senkung|Kürzung|Erhöhung|Massnahmen?|Anpassung|Änderung|"
    r"Einsparung|Schritt|Vorschlag|Empfehlung|Entscheid|Regelung)\b", re.I
)


def withheld(
    claims: Sequence[Mapping],
    rows: Sequence[Mapping],
    positions: Sequence[Mapping],
    records: Mapping[str, Mapping],
    *,
    after: str = RULE,
) -> dict[int, attribution.Held]:
    """Follow a chain across statements until a fresh start. Only product vetoes start it.
    A brief confirmation always stands. The next pass also sees later checks' vetoes."""
    out = {}
    known = attribution.names(records)
    hidden = False
    for row in rows:
        if row["where"] != "claims":
            continue
        if not row["released"]:
            hidden |= (row.get("diagnosis") or {}).get("rule") in (RULE, after)
            continue
        index = row["index"]
        text = claims[index]["text"]
        if row["confirmed_by"] != "brief":
            if broken(text):
                out[index] = attribution.Held(BROKEN, (), rule=RULE)
            elif hidden:
                first = attribution._SENTENCE.split(text, maxsplit=1)[0]
                named = attribution._named(first, positions, known) or re.search(r"\bTaxe\b", first, re.I)
                if _REFERENCE.search(first) or (_SUBJECT.search(first) and not named):
                    out[index] = attribution.Held(attribution.UNCLEAR_SUBJECT, (), rule=RULE)
        hidden = index in out
    return out
