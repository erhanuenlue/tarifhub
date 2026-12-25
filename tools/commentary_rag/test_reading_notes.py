"""The reading notes below an answer: Erhan's three texts, at the positions he approved them for, only while the answer shows the
sentence a note explains and the stored commentary holds every place it rests on.

The answers are built from the recorded inputs of test_all_changed_positions.py, so CI needs no original. Whether each link opens
its place with the mark on it docs/evidence/2026-12-25-position-lookup/scripts/check.py checks on the BAG's file.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_answer as ea
import reading_notes
import test_all_changed_positions as recorded_all

recorded, api = recorded_all.recorded, recorded_all.api  # the API over the recorded inputs, every model refused
answer, INPUTS, KEY = recorded_all.answer, recorded_all.INPUTS, recorded_all.KEY

# the texts as Erhan approved them on 25 December 2026, written here again
HEADING = "Lesehilfe"
LINE = "Hinweis von TarifHub, nicht vom BAG. Der Kommentar des BAG steht als Zitat mit Quelle."
PROPOSAL = "Mit «den Vorschlag» ist die Empfehlung des Runden Tisches zur Auftragstaxe 4700.00 gemeint. Das ist eine Empfehlung, kein Entscheid:"
QUOTE = (
    "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der Auftragstaxe zu überprüfen und entsprechend anzupassen, "
    "etwa mittels einer Reduktion per 1. Juli 2026 um CHF 10.-, um sicherzustellen, dass der Verzicht auf «fees for service» nicht zu höheren "
    "Entschädigungen der Laboratorien führt."
)
AFTER = "Was das EDI entschieden hat, steht oben unter «Grund der Änderung»."
PACKAGE = (
    "Mit den «nun beschlossenen Änderungen» meint das BAG das ganze Paket aus Abschnitt 2.4 «Tarifanpassung Analysenliste aufgrund "
    "Empfehlung Runder Tisch Kostendämpfung», nicht {} allein. «Ebenfalls» verweist auf frühere Massnahmen, die der Kommentar im Satz davor nennt."
)
ERROR = "Mit «Der Fehler» ist das doppelte «und» unter Punkt 4 der Limitationen gemeint. Der Satz dazu steht oben unter «Grund der Änderung»."
TEN = ["1006.00", "1245.00", "1314.00", "1374.00", "1446.10", "1718.10", "1727.10", "1749.00", "3333.00", "3396.00"]
THIRTEEN = [*TEN, "4700.00", "4707.10", "4707.20"]
SOURCE = "Kommentar des BAG, Abschnitt {}, Seite {}"


def given(*positions: str, inputs: dict = INPUTS, approvals: dict | None = None) -> list[dict]:
    built = answer(*positions, inputs=inputs, approvals=approvals)
    return reading_notes.given(built, inputs["records"])


def says(notes: list[dict]) -> list[tuple]:
    return [(n["id"], n["position"], n["lead"], n["quote"], n["after"], [s["where"] for s in n["sources"]]) for n in notes]


def test_the_notes_stand_at_exactly_their_positions_with_exactly_their_texts() -> None:
    wanted = {p: [("vorschlag", p, PROPOSAL, QUOTE, AFTER, [SOURCE.format("2.4", 4)])] for p in TEN}
    for p in THIRTEEN:
        wanted.setdefault(p, []).append(("monitoring", p, PACKAGE.format(p), None, None, [SOURCE.format("2.4", 4), SOURCE.format("2.4", 5)]))
    wanted["6500.56"] = [("fehler", "6500.56", ERROR, None, None, [SOURCE.format("4.1", 8)])]
    found = {p: says(notes) for p in INPUTS["briefs"] if (notes := given(p))}
    assert len(INPUTS["briefs"]) == 174 and len(found) == 14 and found == wanted
    assert (reading_notes.NOTES["heading"], reading_notes.NOTES["line"]) == (HEADING, LINE)


def test_a_pair_has_the_note_of_its_position_once_and_the_other_pair_none() -> None:
    assert says(given("1368.00", "4700.00")) == says(given("4700.00")) and len(given("1368.00", "4700.00")) == 1
    assert given("1012.00", "1745.00") == []


def test_the_quote_is_read_from_the_stored_commentary_and_written_nowhere() -> None:
    kept = Path(reading_notes.__file__).with_suffix(".json").read_text(encoding="utf-8")
    assert "empfiehlt der Runde Tisch" not in kept and "Reduktion" not in kept
    assert QUOTE in INPUTS["records"]["2026-07-01/p4/s2.4/1"]["text"]


def test_each_source_opens_the_stored_words_at_their_place() -> None:
    for position in ("1374.00", "4707.20", "6500.56"):
        for note in given(position):
            for one in note["sources"]:
                source = ea.SourceRef.model_validate(one["source"])
                assert (source.kind, source.mode, source.edition) == ("commentary_pdf", "text", "2026-07-01")
                assert any(source.find[0] in r["text"] and r["page"] == source.page for r in INPUTS["records"].values())
                assert source.bag_url.endswith(f"#page={source.page}")


# --- one thing changed in memory each: that note is gone, and the others stand ---------------------------------------


def spoiled(place: dict) -> dict:
    """The stored commentary with one character changed in the middle of the place, everything else as it was."""
    inputs = copy.deepcopy(INPUTS)
    record = inputs["records"][place["passage_id"]]
    at = (place["start"] + place["end"]) // 2
    record["text"] = record["text"][:at] + ("x" if record["text"][at] != "x" else "y") + record["text"][at + 1 :]
    return inputs


PLACES = [
    (note["id"], which, place)
    for note in reading_notes.NOTES["notes"]
    for which, place in [("explains", note["explains"]), *([("quote", note["quote"])] if "quote" in note else []),
                         *([("points_to", note["points_to"])] if "points_to" in note else []), *(("rests on", p) for p in note.get("places", []))]
]


@pytest.mark.parametrize(("gone", "which", "place"), PLACES, ids=[f"{n}-{w}-{p['start']}" for n, w, p in PLACES])
def test_one_character_in_a_place_and_only_the_notes_on_it_are_gone(gone, which, place) -> None:
    inputs, at = spoiled(place), (place["start"] + place["end"]) // 2
    touched = {n for n, _, p in PLACES if p["passage_id"] == place["passage_id"] and p["start"] <= at < p["end"]}
    assert gone in touched
    for position in ("1374.00", "4707.20", "6500.56"):
        # the answer's own check drops a sentence that no longer holds, as it always did: then its note goes with it. The title of
        # section 2.4 links the decision to 1374.00, so without the title the answer shows neither
        shown = {(s.passage_id, s.start) for c in recorded_all.cards(answer(position, inputs=inputs).positions[0]) for s in c.segments}
        left = [n for n in given(position) if n["id"] not in touched and (n["shown"][0]["passage_id"], n["shown"][0]["start"]) in shown]
        assert given(position, inputs=inputs) == left
        assert left or position != "1374.00" or gone == "monitoring" and which == "rests on"


def test_the_answer_is_the_same_with_and_without_the_notes() -> None:
    before = answer("1374.00").model_dump_json()
    built = answer("1374.00")
    reading_notes.given(built, INPUTS["records"])
    assert built.model_dump_json() == before


@pytest.mark.parametrize(("position", "place", "left"), [
    ("1374.00", ("vorschlag", "explains"), ["monitoring"]), ("1374.00", ("monitoring", "explains"), ["vorschlag"]),
    ("6500.56", ("fehler", "explains"), []), ("6500.56", ("fehler", "points_to"), []),
])
def test_without_the_sentence_in_the_answer_there_is_no_note(position, place, left) -> None:
    """His approval of the sentence is taken away: the answer drops it, as today, and its note goes with it."""
    wanted = next(n[place[1]] for n in reading_notes.NOTES["notes"] if n["id"] == place[0])
    second = copy.deepcopy(recorded_all.SECOND)
    held = [r for r in second["rows"] if r["target"] == [position] and any((s["passage_id"], s["start"]) == (wanted["passage_id"], wanted["start"]) for s in r["segments"])]
    assert held
    for r in held:
        r["status"] = "nicht zeigen"
    assert [n["id"] for n in given(position, approvals=recorded_all.grants(second))] == left


def test_a_sentence_that_stands_under_another_heading_than_the_note_says_has_no_note(monkeypatch) -> None:
    built = answer("6500.56")
    (block,) = built.positions
    moved = [e.model_copy(update={"role": "beschreibung", "role_heading": ea.ROLE_HEADINGS["beschreibung"]}) if e.kind == "commentary" else e for e in block.elements]
    built = built.model_copy(update={"positions": [block.model_copy(update={"elements": moved})]})
    assert reading_notes.given(built, INPUTS["records"]) == []


def test_a_passage_that_is_not_stored_gives_no_note() -> None:
    built = answer("1374.00")
    assert reading_notes.given(built, {k: r for k, r in INPUTS["records"].items() if k != "2026-07-01/p4/s2.4/1"}) == []


# --- the route -------------------------------------------------------------------------------------------------------

ADDRESS = f"/api/v1/comparisons/{KEY}/reading-notes"


def test_the_route_gives_the_notes_of_the_answer_and_asks_no_model(api) -> None:
    body = api.get(ADDRESS, params={"position": "1374.00"}).json()
    assert {k: body[k] for k in ("schema", "comparison_key", "positions", "heading", "line")} == {
        "schema": "reading-notes/1", "comparison_key": KEY, "positions": ["1374.00"], "heading": HEADING, "line": LINE}
    assert says(body["notes"]) == says(given("1374.00"))
    pair = api.get(ADDRESS, params={"position": ["4700.00", "1368.00"]}).json()
    assert [(n["id"], n["position"]) for n in pair["notes"]] == [("monitoring", "4700.00")]
    assert api.get(ADDRESS, params={"position": "1779.00"}).json()["notes"] == []


def test_the_route_refuses_another_question_and_repeats_nothing_of_it(api) -> None:
    for asked in ([], ["1006"], ["x<b>"], ["1006.00", "1006.00"], ["1006.00", "1245.00", "1314.00"]):
        reply = api.get(ADDRESS, params={"position": asked})
        assert reply.status_code == 422 and "x<b>" not in reply.text and "1006" not in reply.text
    # another comparison has no answer, so it has no note
    assert api.get(ADDRESS.replace(KEY, "0" * 64), params={"position": "1374.00"}).json()["notes"] == []


def test_a_question_of_the_answer_never_asks_for_the_notes(api, monkeypatch) -> None:
    before = recorded_all.ask(api, "1374.00")
    monkeypatch.setattr(reading_notes, "given", lambda *_: pytest.fail("an answer asked for the notes"))
    after = recorded_all.ask(api, "1374.00")
    assert {**after, "answer_id": None, "created_at": None} == {**before, "answer_id": None, "created_at": None}
    assert HEADING not in json.dumps(after, ensure_ascii=False)
