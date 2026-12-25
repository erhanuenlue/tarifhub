"""The questions the product page offers beside its six prepared ones: every changed position of the stored
comparison, grouped by what changed, and the note on the one position the comparison does not hold.

``listing`` reads the stored briefs alone, so the list is the comparison's own and nothing in it is
hard-coded. A group's name is a fixed German phrase over what the brief compares: the tax points, or the
columns of the workbook whose text changed. The one group the commentary names, the ten analyses with the
highest turnover, holds the reduced positions whose row of the commentary's own table Erhan approved.

The note (``note``) says why 6299.50 is not in the list: both workbooks hold the right reference already, and its
correction stands in the PDF of the list alone. It is given only while the four files it speaks of still print
what it claims, at the pages and cells it names, and only while the comparison holds as many changes as it says and
no such position.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from decimal import Decimal

import evidence_answer as ea

SCHEMA = "evidence-questions/1"
TOP_GROUP = "Tarif gesenkt, umsatzstärkste Analysen"


def _tariff(item: dict, end: str) -> str | None:
    steps = [s for s in item.get("tax_point_steps", []) if s.get("edition") == end]
    if not steps:
        return None
    return "Tarif erhöht" if Decimal(steps[-1]["to_value"]) > Decimal(steps[-1]["from_value"]) else "Tarif gesenkt"


def group_of(item: dict, end: str, top: bool) -> tuple[int, str]:
    """The place of a position's group in the list and its name, from what the brief says changed."""
    if item.get("status") in ("added", "removed"):
        return (0, "Neu in der Liste") if item["status"] == "added" else (1, "Aus der Liste gestrichen")
    tariff = _tariff(item, end)
    columns = [f"«{t['column']}»" for t in item.get("text_changes", [])]
    text = f"Text geändert: Spalte{'n' if len(columns) > 1 else ''} {' und '.join(columns)}" if columns else None
    if tariff:
        name = TOP_GROUP if top and tariff == "Tarif gesenkt" else tariff
        return (3 if name == TOP_GROUP else 2, f"{name}. {text}" if text else name)
    return (4 + len(columns), text) if text else (9, "Andere Angaben geändert")


def _month(iso: str) -> str:
    return ea.long_date(iso).split()[1]


def listing(briefs: Mapping[str, dict], approvals: Mapping, key: str, end: str, noted: dict | None) -> dict:
    """The body of the list: its groups in a fixed order, each position once with its designation."""
    question = approvals.get("top_group")
    top = {
        r["target"][0]
        for r in approvals.get("rows") or []
        if question and r.get("question") == question and r.get("status") == "approved"
    }
    groups: dict[tuple[int, str], list[dict]] = {}
    for code, payload in sorted(briefs.items()):
        item = payload["item"]
        groups.setdefault(group_of(item, end, code in top), []).append(
            {"code": code, "designation": " ".join((item.get("designation") or "").split())}
        )
    return {
        "schema": SCHEMA,
        "comparison_key": key,
        "count": len(briefs),
        "groups": [{"label": label, "positions": held} for (_, label), held in sorted(groups.items())],
        "note": noted,
    }


def note(  # noqa: PLR0913 - the entry and what its proof is read with
    approvals: Mapping, held: Mapping[str, object], key: str, start: str, end: str,
    rows: ea.RowReader, files: ea.Originals | None,
) -> dict | None:
    """The approved note on a position whose change stands in the PDF alone, with its four places, or None."""
    entry = approvals.get("picker_note") or {}
    if entry.get("status") != "approved" or entry.get("comparison_key") != key or entry.get("code") != "pdf_only":
        return None
    if entry.get("text_sha256") != hashlib.sha256(ea.PICKER_NOTE.encode("utf-8")).hexdigest():
        return None
    (position,) = entry["target"]
    sources = ea.file_sources(entry, start, end, rows, files)
    if position in held or not sources:
        return None
    pages, cells = [s.page for s in sources if s.page], [c for s in sources for c in s.cells]
    named = (
        f"{position} ist nicht unter den {len(held)} Änderungen, weil in beiden Excel-Dateien schon SR {ea.NEW_ACT} steht (Zellen "
        f"{' und '.join(cells)}). Korrigiert wurde nur das PDF der Liste: im {_month(start)} SR {ea.OLD_ACT} (Seite {pages[0]}), im "
        f"{_month(end)} SR {ea.NEW_ACT} (Seite {pages[1]})."
    )
    if named != ea.PICKER_NOTE:
        return None  # the approved wording names other places than the files print it at
    return {"position": position, "text": ea.PICKER_NOTE, "sources": [s.model_dump(mode="json") for s in sources]}
