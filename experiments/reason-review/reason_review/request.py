"""What a model is asked, and whether its answer can be read. The same text for every reader, measured or inside GEPA."""

import json

from . import cases

READER_SCHEMA = {
    "type": "object",
    "properties": {
        "saetze": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "s": {"type": "string"},
                    "gilt_fuer": {"type": "string"},
                    "grund": {"type": "boolean"},
                    "aenderung": {"type": "boolean"},
                },
                "required": ["s", "gilt_fuer", "grund", "aenderung"],
                "additionalProperties": False,
            },
        }
    },
    "required": ["saetze"],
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
    if invented := [s for s in named if s not in sids]:
        return None, f"nennt Sätze, die es nicht gibt: {', '.join(invented)}"
    if twice := sorted({s for s in named if named.count(s) > 1}, key=sids.index):
        return None, f"nennt Sätze doppelt: {', '.join(twice)}"
    if missing := [s for s in sids if s not in named]:
        return None, f"lässt Sätze aus: {', '.join(missing)}"
    by_sid = {row["s"]: row for row in rows}
    return [{k: by_sid[s][k] for k in ("s", "gilt_fuer", "grund", "aenderung")} for s in sids], ""


def read_critic(answer: dict) -> tuple[dict | None, str]:
    """The critic's four answers and nothing else: whatever it adds, another sentence for example, is left behind."""
    data, problem = _parsed(answer)
    if data is None:
        return None, problem
    allowed = {key: spec.get("enum") for key, spec in CRITIC_SCHEMA["properties"].items()}
    for key, values in allowed.items():
        if not isinstance(data.get(key), str) or (values and data[key] not in values):
            return None, "nicht im verlangten Format"
    return {key: data[key] for key in allowed}, ""
