"""The reading notes below an evidence answer: what «den Vorschlag», «nun beschlossenen Änderungen» and «Der Fehler» refer to, where a
quoted sentence of the BAG points to something the answer does not show.

The texts, the positions and the places live in ``reading_notes.json``; Erhan approved the texts on 25 December 2026. No model is
asked, and nothing of it enters the answer: the notes are given for an answer that is already built. A note is given only while

* the answer shows the sentence it explains at that position, under the heading the note names, if it names one;
* the answer shows the sentence the note points to, if it points to one, under its heading;
* the stored commentary holds every one of these sentences and of the places the note rests on under the recorded SHA-256.

Otherwise it is left out, and the others stand. The words of the BAG a note quotes are read from the stored passage, never kept here.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path

import evidence_answer as ea

SCHEMA = "reading-notes/1"
NOTES = json.loads(Path(__file__).with_suffix(".json").read_text(encoding="utf-8"))


def _stored(place: Mapping, records: Mapping[str, dict]) -> str | None:
    """The words of the place in the stored commentary, or None where they are not those of its SHA-256."""
    text = records.get(place["passage_id"], {"text": ""})["text"][place["start"] : place["end"]]
    return text if hashlib.sha256(text.encode("utf-8")).hexdigest() == place["sha256"] else None


def _shown(place: Mapping, block: ea.PositionBlock) -> bool:
    """The answer shows this sentence at the position, under the heading the note names for it."""
    wanted = [place[k] for k in ("passage_id", "start", "end", "sha256")]
    return any(
        isinstance(e, ea.CommentaryCard)
        and e.role_heading == place.get("under", e.role_heading)
        and any([s.passage_id, s.start, s.end, s.sha256] == wanted for s in e.segments)
        for e in block.elements
    )


def _source(place: Mapping, records: Mapping[str, dict]) -> dict:
    """Where a place stands, in the words of the note and as the link that opens it."""
    record = records[place["passage_id"]]
    seg = {**place, **{k: record[k] for k in ("document_sha256", "edition", "page")}, "occurrence": ea._occurrence(place, records)}
    return {
        "where": NOTES["source"].format(Abschnitt=record["section"], Seite=record["page"]),
        "source": ea._commentary_source(seg, records, _stored(place, records) or "").model_dump(mode="json"),
    }


def given(answer: ea.EvidenceAnswer, records: Mapping[str, dict]) -> list[dict]:
    """The notes of this answer in the order of the file, each once per position it stands for. ``shown`` names the sentences the
    note needs in the answer, so that the page can hold it to the answer it shows."""
    out = []
    for note in NOTES["notes"]:
        needs = [note[k] for k in ("explains", "points_to") if k in note]
        places = [note["quote"]] if "quote" in note else note["places"]
        if any(_stored(p, records) is None for p in [*needs, *places]):
            continue
        out += [
            {
                "id": note["id"],
                "position": block.position,
                "lead": note["lead"].replace("{Nummer}", block.position),
                "quote": _stored(note["quote"], records) if "quote" in note else None,
                "after": note.get("after"),
                "shown": [{"under": None, **p} for p in needs],
                "sources": [_source(p, records) for p in places],
            }
            for block in answer.positions
            if block.position in note["positions"] and all(_shown(p, block) for p in needs)
        ]
    return out
