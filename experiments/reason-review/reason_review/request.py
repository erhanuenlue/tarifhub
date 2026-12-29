"""What a model is asked, and whether its answer can be read. The same text for every reader, measured or inside GEPA."""

import json
import re

from . import cases

_ENTRY = {
    "type": "object",
    "properties": {"gilt_fuer": {"type": "string"}, "grund": {"type": "boolean"}, "aenderung": {"type": "boolean"}},
    "required": ["gilt_fuer", "grund", "aenderung"],
    "additionalProperties": False,
}
_YES_NO = {"type": "string", "enum": ["ja", "nein", "unklar"]}
CRITIC_SCHEMA = {
    "type": "object",
    "properties": {
        "gilt_fuer": {"type": "string"},
        "trifft_zu": _YES_NO,
        "erklaert_warum": _YES_NO,
        "urteil": {"type": "string", "enum": ["bleibt", "weg", "unklar"]},
    },
    "required": ["gilt_fuer", "trifft_zu", "erklaert_warum", "urteil"],
    "additionalProperties": False,
}


def reader_schema(sids: list[str]) -> dict:
    """The form of every reading, for the small and the large reader alike: one required key per sentence of the section
    and no other, so that an answer of this form cannot leave a sentence out or invent one."""
    return {"type": "object", "properties": dict.fromkeys(sids, _ENTRY), "required": list(sids), "additionalProperties": False}


def _numbered(key: str) -> bool:
    return re.fullmatch(r"S\d+", key) is not None


def for_sentences(schema: dict) -> bool:
    """Whether a schema is that of a reading."""
    keys = list(schema.get("properties", {}))
    return bool(keys) and keys == schema.get("required") and all(map(_numbered, keys))


class _Object(list):
    """A JSON object as its pairs in the order they came, so that a key written twice is still there twice."""


def _plain(value):
    if isinstance(value, _Object):
        return {key: _plain(inner) for key, inner in value}
    return [_plain(inner) for inner in value] if isinstance(value, list) else value


def old_form(text: str) -> str:
    """A reading with one key per sentence, as the rows that read_reader and score.py read: one row per sentence number, in
    the order the keys came, each under the number of its key. A key that is no sentence number is a field beyond the schema
    and is left out, as the rule says. A text that is no JSON object stays as it came, and so stays unreadable."""
    try:
        data = json.loads(text, object_pairs_hook=_Object)
    except ValueError:
        return text
    if not isinstance(data, _Object):
        return text
    rows = [(_plain(entry) if isinstance(entry, _Object) else {"eintrag": _plain(entry)}) | {"s": sid} for sid, entry in data if _numbered(sid)]
    return json.dumps({"saetze": rows}, ensure_ascii=False)


def _change_lines(change: dict) -> list[str]:
    return [
        f"ÄNDERUNG: {change['title']}. {change['change']}",
        f"BETRIFFT: {change['positions']}",
        f"GÜLTIG AB: {cases.date(change['edition'])}",
    ]


def reader_text(instruction: str, change_id: str, struck: list[str] | None = None) -> str:
    """The ONE request text of every reader. ``struck`` adds the one line of a second reading."""
    change, section = cases.changes()[change_id], cases.section_of(change_id)
    count = len(section["sentences"])
    lines = [
        instruction,
        "",
        *_change_lines(change),
        "",
        f"ABSCHNITT {section['section']}: {section['title']}",
        *(f"{s['sid']} (Seite {s['page']}): {s['text']}" for s in section["sentences"]),
        "",
        f"Gib für jeden der {count} Sätze (S1 bis S{count}) genau einen Eintrag an, der Reihe nach.",
    ]
    if struck:
        lines.append(f"Ein Gegenleser hat diese Sätze als Grund gestrichen: {', '.join(struck)}. Lies noch einmal.")
    return "\n".join(lines)


def critic_text(instruction: str, change_id: str, sid: str, code_line: bool = True) -> str:
    """One marked sentence with up to three sentences before and two after it."""
    change, section = cases.changes()[change_id], cases.section_of(change_id)
    sentences = section["sentences"]
    at = [s["sid"] for s in sentences].index(sid)
    lines = [
        instruction,
        "",
        *_change_lines(change),
        "",
        f"ABSCHNITT: {section['title']}",
        *(f"{'>>> ' if s['sid'] == sid else ''}{s['text']}" for s in sentences[max(0, at - 3) : at + 3]),
    ]
    if code_line:
        named = cases.table(change_id)[sid]
        lines += [
            "",
            f"Dieser Satz nennt: {', '.join(named) if named else 'keine Position'}",
            f"Die Änderung betrifft: {change['positions']}",
        ]
    return "\n".join(lines)


def _parsed(answer: dict) -> tuple[dict | None, str]:
    if answer["stop"] not in ("stop", "end_turn"):
        return None, f"nicht fertig geworden ({answer['stop']})"
    try:
        data = json.loads(answer["raw"])
    except ValueError:
        return None, "kein lesbares JSON"
    return (data, "") if isinstance(data, dict) else (None, "nicht im verlangten Format")


def read_reader(answer: dict, sids: list[str]) -> tuple[list[dict] | None, str]:
    """The rows of a reader's answer, or None and why it cannot be read: every sentence exactly once, none invented."""
    data, problem = _parsed(answer)
    if data is None:
        return None, problem
    rows = data.get("saetze")
    if not isinstance(rows, list) or not all(
        isinstance(row, dict)
        and isinstance(row.get("s"), str)
        and isinstance(row.get("gilt_fuer"), str)
        and isinstance(row.get("grund"), bool)
        and isinstance(row.get("aenderung"), bool)
        for row in rows
    ):
        return None, "nicht im verlangten Format"
    named = [row["s"] for row in rows]
    if any(s not in sids for s in named):  # the invented number itself goes nowhere
        return None, "nennt Sätze, die es nicht gibt"
    if twice := sorted({s for s in named if named.count(s) > 1}, key=sids.index):
        return None, f"nennt Sätze doppelt: {', '.join(twice)}"
    if missing := [s for s in sids if s not in named]:
        return None, f"lässt Sätze aus: {', '.join(missing)}"
    by_sid = {row["s"]: row for row in rows}
    return [{k: by_sid[s][k] for k in ("s", "gilt_fuer", "grund", "aenderung")} for s in sids], ""


def read_critic(answer: dict) -> tuple[dict | None, str]:
    """The critic's four answers and nothing else: a field it adds, another sentence for example, is ignored."""
    data, problem = _parsed(answer)
    if data is None:
        return None, problem
    allowed = {key: spec.get("enum") for key, spec in CRITIC_SCHEMA["properties"].items()}
    for key, values in allowed.items():
        if not isinstance(data.get(key), str) or (values and data[key] not in values):
            return None, "nicht im verlangten Format"
    return {key: data[key] for key in allowed}, ""
