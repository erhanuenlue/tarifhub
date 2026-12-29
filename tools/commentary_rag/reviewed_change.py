"""The official change in plain German, as the reviewed reader and the judge read it.

The import finds a change by comparing two editions of the list (section_reader.ChangeGroup). Its
own label (``ChangeGroup.what``) puts the whole stretch between the first and the last edited word
into one line twice, which nobody reads. Here the same edit is told word by word: «Art» becomes
«Artikel», «18» becomes «13». No model writes any of it. Words that stand in both editions are left
out; every word that was removed or inserted is told, the same edit made several times once.
"""

from __future__ import annotations

import difflib
from collections.abc import Sequence

LISTED = 8  # so many positions are named, the others counted
_NEAR = 2  # edits with at most so many equal words between them are told as one
_SHORT = 400  # both texts around an edit are added when they have at most so many characters together


def _edits(removed: str, inserted: str) -> list[tuple[str, str]]:
    """The word edits between two stretches, each as (old words, new words), in their order."""
    old, new = removed.split(), inserted.split()
    spans: list[list[int]] = []
    for tag, a, b, c, d in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
        if tag == "equal":
            continue
        if spans and a - spans[-1][1] <= _NEAR and c - spans[-1][3] <= _NEAR:
            spans[-1][1], spans[-1][3] = b, d
        else:
            spans.append([a, b, c, d])
    return [(" ".join(old[a:b]), " ".join(new[c:d])) for a, b, c, d in spans]


def _told(old: str, new: str) -> str:
    if not old:
        return f"neu steht «{new}»"
    if not new:
        return f"«{old}» fällt weg"
    return f"«{old}» wird zu «{new}»"


def positions(codes: Sequence[str], first: Sequence[str] = ()) -> str:
    """The positions of a change, the ones a section names (``first``) before the others."""
    ordered = [*(c for c in codes if c in set(first)), *(c for c in codes if c not in set(first))]
    if len(ordered) <= LISTED:
        return ", ".join(ordered)
    return f"{len(ordered)} Positionen, darunter {', '.join(ordered[:LISTED])}"


def _name(designation: str | None) -> str:
    """The first line of a designation: the long ones of the genetic positions list their criteria below it."""
    line = (designation or "").strip().split("\n")[0].strip()
    return f" «{line}»" if line else ""


def title(group) -> str:
    """The change as a heading: whose it is and what kind."""
    who = group.positions[0] if len(group.positions) == 1 else f"{len(group.positions)} Positionen"
    if group.kind == "tax_points":
        lower = float(group.after) < float(group.before)
        return f"{who}: Tarif {'gesenkt' if lower else 'erhöht'}"
    if group.kind == "added":
        return f"{who} ist neu in der Analysenliste"
    if group.kind == "removed":
        return f"{who} ist nicht mehr in der Analysenliste"
    if group.kind == "field":
        return f"{who}: anderer Eintrag ({_FIELDS.get(group.field, group.field)})"
    return f"{who}: anderer Text in der Spalte {group.field}"


_FIELDS = {
    "designation.de": "Bezeichnung, deutsch",
    "designation.fr": "Bezeichnung, französisch",
    "designation.it": "Bezeichnung, italienisch",
}


def text(group) -> str:
    """The change in one or a few sentences."""
    one = len(group.positions) == 1
    of = f"Position {group.positions[0]}{_name(group.designation)}" if one else "Positionen"
    if group.kind == "tax_points":
        verb = "gesenkt" if float(group.after) < float(group.before) else "erhöht"
        return f"Der Tarif der {of} wird von {group.before} auf {group.after} Taxpunkte {verb}."
    if group.kind == "added":
        return f"Die {of} wird neu in die Analysenliste aufgenommen."
    if group.kind == "removed":
        return f"Die {of} wird aus der Analysenliste gestrichen."
    if group.kind == "field":
        what = _FIELDS.get(group.field, group.field)
        return f"Bei der {of} ändert sich der Eintrag ({what}): «{group.before}» wird zu «{group.after}»."
    edits = _edits(group.removed, group.inserted)
    where = f"In der Spalte {group.field} der {of}"
    if not group.removed and len(edits) == 1 and not (group.before or "").strip():
        return f"{where} steht neu: «{group.inserted}»."
    told = [_told(a, b) for a, b in edits]
    out = f"{where} ändert sich der Text: {'; '.join(dict.fromkeys(told))}."
    around = (group.before or "", group.after or "")
    if sum(map(len, around)) <= _SHORT:  # «18» wird zu «13» says little without its sentence
        out += f" Vorher: «{around[0]}» Nachher: «{around[1]}»"
    return out
