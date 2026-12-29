"""What the page may see of a run, live or stored: the same picture for both, made from the saved state only."""

from . import cases, flow

# Only the changes judged and published on 24 December 2026 are ever shown.
SHOWN = tuple(change_id for change_id, change in cases.changes().items() if change.get("judged_on"))


def view(snapshot) -> dict:
    """One saved state of the graph."""
    case = snapshot.values
    kept = ("change", "switches", "round", "marked", "rows", "verdicts", "calls", "path", "decision")
    return {key: case.get(key) for key in kept} | {
        "result": flow.result(case),
        "next": snapshot.next[0] if snapshot.next else None,
        "halt": any(task.interrupts for task in snapshot.tasks),
    }


def text_of(change_id: str) -> dict:
    """The change and its section, as the page shows them."""
    if change_id not in SHOWN:
        raise ValueError("this change is not shown on the page")
    change, section = cases.changes()[change_id], cases.section_of(change_id)
    return {
        "id": change_id,
        "title": change["title"],
        "change": change["change"],
        "positions": change["positions"],
        "valid_from": cases.date(change["edition"]),
        "section": section["section"],
        "section_title": section["title"],
        "sentences": section["sentences"],
        "source_url": cases.load()["documents"][change["edition"]]["source_url"],
    }
