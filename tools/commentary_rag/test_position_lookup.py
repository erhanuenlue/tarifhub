"""The status of a position number in the two editions: proven unchanged, in no file, or nothing claimed.

The pages and rows are recorded from the originals of both editions (position_lookup_pages.json, public BAG material), so CI
needs none. What CI cannot see, all 1280 positions and the real marks, docs/evidence/2026-12-25-position-lookup/scripts/check.py
checks on a machine that has the files.
"""

from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import list_check as lc
import test_all_changed_positions as recorded_all
from fastapi.testclient import TestClient

RECORDED = json.loads((Path(__file__).resolve().parent / "position_lookup_pages.json").read_text(encoding="utf-8"))
START, END = "2026-01-01", "2026-07-01"
KINDS = ("full_list_xlsx", "full_list_pdf")
SAME = "1021.00"


def pages(of: str, change=None) -> list[list[tuple]]:
    """The recorded pages of an edition at their numbers, the others empty; ``change`` may spoil them first."""
    held = {int(n): [tuple(w) for w in words] for n, words in RECORDED["pages"][of].items()}
    if change:
        change(held)
    return [held.get(n, []) for n in range(1, max(held) + 1)]


def edition(of: str, page=None, row=None) -> lc.Edition:
    """The two recorded files of an edition, one of them changed in memory."""
    rows = {p: {c: tuple(cell) for c, cell in held.items()} for p, held in RECORDED["rows"][of].items()}
    if row:
        row(rows)
    files = tuple(lc.File(kind, of, **RECORDED["files"][of][kind]) for kind in KINDS)
    held = pages(of, page)
    return lc.Edition(files, rows, lc.PrintedList(held, lc.entries(held)))


BOTH = (edition(START), edition(END))


def status(position: str, editions=BOTH, stored: str | None = None) -> dict:
    return lc.status(position, stored, editions, analyst_api._marks)


def with_(of: str, **changed) -> tuple:
    """Both editions, one of them changed."""
    return tuple(edition(e, **changed) if e == of else held for e, held in zip((START, END), BOTH, strict=True))


# --- what the four files prove ---------------------------------------------------------------------------------


@pytest.mark.parametrize(("position", "designation", "tariff"), [
    (SAME, "Albumin", "2.3"),
    ("3451.00", "Mycobacterium tuberculosis-Komplex", "42.3"),
])
def test_an_unchanged_position_says_so_with_its_tariff_and_its_four_places(position, designation, tariff) -> None:
    found = status(position)
    assert {k: found[k] for k in ("position", "state", "designation", "tax_points")} == {
        "position": position, "state": "unverändert", "designation": designation, "tax_points": tariff}
    assert [(s["kind"], s["edition"]) for s in found["sources"]] == [(k, e) for e in (START, END) for k in KINDS]
    for source, held in zip(found["sources"], (BOTH[0], BOTH[0], BOTH[1], BOTH[1]), strict=True):
        if source["kind"] == "full_list_xlsx":
            assert source["cells"] == [held.rows[position][c][0] for c in ("TP", "Bezeichnung")] and source["position"] == position
            continue
        words = held.printed.pages[source["page"] - 1]
        hit, boxes = analyst_api.mark_text(words, source["find"][0], occurrence=source["occurrence"])
        assert hit and [w[0] for w in words if w[1:] in boxes] == [position] and source["bag_url"].endswith(f"#page={source['page']}")
        assert boxes[0][0] < 100  # the number under «Pos. Nr.», not one in a text


def test_the_position_stands_on_another_page_and_in_another_row_and_is_still_unchanged() -> None:
    january, _, july, _ = status("3451.00")["sources"]
    assert january["cells"] != july["cells"]
    assert [s["page"] for s in status("3451.00")["sources"] if s["page"]] == [1275, 1282]


def test_the_other_states() -> None:
    # 6299.50: of its row the date of the last change moved and nothing else, so the PDF alone says something else than before
    assert status("6299.50")["state"] == "nur im PDF geändert" and len(status("6299.50")["sources"]) == 4
    assert status("1999.00") == {"position": "1999.00", "state": "nicht in der Liste", "designation": None, "tax_points": None, "sources": []}
    for stored, state in (("changed", "geändert"), ("unchanged", "geändert"), ("added", "neu"), ("removed", "gestrichen")):
        # the stored comparison decides, also without January. «unchanged» is its word for a position whose text alone changed
        for editions, places in ((BOTH, 4), ((None, BOTH[1]), 2), ((None, None), 0)):
            found = status("1762.00", editions=editions, stored=stored)
            assert (found["state"], len(found["sources"])) == (state, places)
    assert status("1762.00")["state"] == "offen"  # both rows differ, and no comparison holds it: nothing is claimed


@pytest.mark.parametrize(("position", "where"), [("6225.56", "in a cell of 6225.60"), ("2610.00", "as the tax points of 6230.60")])
def test_a_number_that_is_no_position_and_stands_in_a_file_is_not_said_to_be_in_no_file(position, where) -> None:
    found = status(position)
    assert (found["state"], found["designation"], found["sources"]) == ("offen", None, []), where


def test_a_position_stored_with_a_rounding_remainder_names_no_other_number() -> None:
    """The workbook holds 1024.10 as 1024.0999999999999: 1024.09 is a number of no file, and so is what only begins like one."""
    def remainder(rows: dict) -> None:
        rows["1024.10"] = {**rows[SAME], "Pos.-Nr.": ("B17", "1024.0999999999999")}
    editions = with_(END, row=remainder)
    assert status("1024.09", editions)["state"] == "nicht in der Liste"
    assert status("1024.10", editions)["state"] == "offen"  # a row in one file of the four proves nothing, but it is in one

    def said(rows: dict) -> None:
        rows[SAME]["Bemerkungen"] = ("J13", "siehe Positionen 7001.00, 7002.00.")
    editions = with_(END, row=said)
    assert [status(n, editions)["state"] for n in ("7001.00", "7002.00", "7003.00", "0010.00")] == ["offen", "offen", "nicht in der Liste", "nicht in der Liste"]


# --- one thing changed in memory each: never «unverändert» ----------------------------------------------------------

ROW = RECORDED["rows"][END][SAME]
FILLED = [c for c, (_, text) in ROW.items() if text]
ENTRY = [i for i, _ in enumerate(RECORDED["pages"][END]["76"])]


def cell(column: str, change):
    def spoil(rows: dict) -> None:
        ref, text = rows[SAME][column]
        rows[SAME][column] = (ref, change(text))
    return spoil


@pytest.mark.parametrize("of", [START, END])
def test_one_character_in_any_filled_cell_and_the_row_is_not_unchanged(of) -> None:
    assert {"Pos.-Nr.", "TP", "Chemie", "Hausbesuch (für Eigenbedarf)", "letzte Änderung (Datum)"} <= set(FILLED) and len(FILLED) > 35
    for column in FILLED:
        assert status(SAME, with_(of, row=cell(column, lambda t: t[:-1] + ("8" if t[-1] != "8" else "9"))))["state"] == "offen", column
        assert status(SAME, with_(of, row=cell(column, lambda t: None)))["state"] == "offen", column
    empty = next(c for c, (_, text) in ROW.items() if not text)
    assert status(SAME, with_(of, row=cell(empty, lambda t: "x")))["state"] == "offen"
    assert status(SAME, with_(of, row=cell(empty, lambda t: None)))["state"] == "unverändert"  # an empty cell is an empty cell


@pytest.mark.parametrize("of", [START, END])
def test_one_character_in_any_word_of_the_printed_entry_and_it_is_not_unchanged(of) -> None:
    words = [w[0] for w in RECORDED["pages"][of]["76"]]
    assert {"Laboratorien", "Praxislaboratorium", "Rheumatologie"} <= {w.strip("(),") for w in words}  # what follows the nine columns too
    for i, word in enumerate(words):
        def spoil(held: dict, i=i, word=word) -> None:
            held[76][i] = (word[:-1] + ("8" if word[-1] != "8" else "9"), *held[76][i][1:])
        assert status(SAME, with_(of, page=spoil))["state"] != "unverändert", word
        assert status(SAME, with_(of, page=lambda held, i=i: held[76].pop(i)))["state"] != "unverändert", word


def test_only_whitespace_and_line_breaks_of_the_print_do_not_count() -> None:
    def lower(held: dict) -> None:
        held[76] = [(w[0], w[1] + 1.5, w[2] + 20.0, w[3] + 1.5, w[4] + 20.0) for w in held[76]]
    assert status(SAME, with_(END, page=lower))["state"] == "unverändert"

    def moved(held: dict) -> None:  # «1» stands under «Kumulierbarkeit» now: the same words in the same order say something else
        at = next(i for i, w in enumerate(held[76]) if w[0] == "1")
        kumulierbarkeit = next(w for w in held[76] if w[0] == "Kumulierbarkeit")
        held[76][at] = ("1", kumulierbarkeit[1], held[76][at][2], kumulierbarkeit[1] + 5, held[76][at][4])
    assert status(SAME, with_(END, page=moved))["state"] != "unverändert"


def test_other_tax_points_in_both_workbooks_than_in_both_pdfs_are_not_called_the_tariff() -> None:
    spoiled = tuple(edition(e, row=cell("TP", lambda t: "2.4")) for e in (START, END))
    assert status(SAME, spoiled)["state"] == "offen"


@pytest.mark.parametrize("of", [START, END])
def test_a_missing_entry_or_row_and_an_entry_not_read_whole_claim_nothing(of) -> None:
    number = next(w for w in RECORDED["pages"][of]["76"] if w[0] == SAME)
    for change in (
        lambda held: held.pop(76), lambda held: held[76].remove(tuple(number)),
        lambda held: held[76].remove(next(w for w in held[76] if w[0] == "Bemerkungen")), lambda held: held.update({77: held[76]}),
    ):
        assert status(SAME, with_(of, page=change))["state"] == "offen"
    assert status(SAME, with_(of, row=lambda rows: rows.pop(SAME)))["state"] == "offen"


@pytest.mark.parametrize("editions", [(None, BOTH[1]), (BOTH[0], None), (None, None)])
def test_without_all_four_files_nothing_is_called_unchanged_or_absent(editions) -> None:
    for position in (SAME, "1999.00", "6299.50"):
        found = status(position, editions)
        assert (found["state"], found["sources"]) == ("nicht prüfbar", [])


@pytest.mark.parametrize("held", [0, 1, 2, 3])
@pytest.mark.parametrize(("position", "state"), [(SAME, "unverändert"), ("6299.50", "nur im PDF geändert")])
def test_with_fewer_than_all_four_places_neither_state_is_claimed(monkeypatch, position, state, held) -> None:
    places = lc._places
    assert (status(position)["state"], len(status(position)["sources"])) == (state, 4)
    monkeypatch.setattr(lc, "_places", lambda *of: places(*of)[:held])
    assert (status(position)["state"], status(position)["sources"]) == ("offen", [])


def test_a_number_the_viewer_can_mark_nowhere_is_not_called_unchanged() -> None:
    def nothing(*_):
        return False, []
    for position in (SAME, "6299.50"):
        assert lc.status(position, None, BOTH, nothing) == {**status(position), "state": "offen", "sources": []}
    assert lc.status("1999.00", None, BOTH, nothing) == status("1999.00")  # a number of no file has no place to open


# --- the route ---------------------------------------------------------------------------------------------------

KEY = recorded_all.KEY
ADDRESS = f"/api/v1/comparisons/{KEY}/list-check"
FILES = {RECORDED["files"][of][kind]["sha256"]: (of, kind) for of in (START, END) for kind in KINDS}


@pytest.fixture()
def lists(monkeypatch):
    """The API over the recorded pages and rows of both editions, and the files it opened."""

    class Stored:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def snapshot(self):
            return self

        def comparison(self, key):
            return {"comparison_key": key, "from_edition": START, "to_edition": END, "summary": {}} if key == KEY else None

        def positions(self, key):
            return [{"code": p, "status": b["item"]["status"]} for p, b in recorded_all.INPUTS["briefs"].items()]

    opened: list[tuple[str, str]] = []

    def verified(sha, approved=None):
        opened.append(FILES.get(sha, ("", sha)))
        return sha.encode(), None

    def read(data):
        of, kind = FILES[data.decode()]
        assert kind == "full_list_pdf"
        return pages(of)

    monkeypatch.setattr(analyst_api, "_store", Stored)
    monkeypatch.setattr(analyst_api, "_refuse_locked", lambda *_: None)
    monkeypatch.setattr(analyst_api, "_PRINTED_LISTS", {})
    monkeypatch.setattr(analyst_api, "_EVIDENCE_SHEETS", {})
    monkeypatch.setattr(analyst_api._EvidenceFiles, "words", lambda *_: None)  # the general change is not asked about here
    monkeypatch.setattr(analyst_api, "_sheet_rows", lambda data: edition(FILES[data.decode()][0]).rows)
    monkeypatch.setattr(analyst_api.DOCUMENTS, "verified", verified)
    monkeypatch.setattr(lc, "page_words", read)
    client = TestClient(analyst_api.app)
    client.opened = opened
    return client


def ask(client, *positions: str) -> dict:
    reply = client.get(ADDRESS, params={"position": list(positions)})
    assert reply.status_code == 200, reply.text
    return reply.json()


def test_the_route_gives_the_status_of_any_number_beside_the_comparison_of_the_two_files(lists) -> None:
    body = ask(lists, SAME, "3451.00", "1999.00", "6299.50", "1762.00")
    assert (body["from_edition"], body["edition"]) == (START, END)
    assert [s["position"] for s in body["status"]] == [p["position"] for p in body["positions"]] == [SAME, "3451.00", "1999.00", "6299.50", "1762.00"]
    assert body["status"][:4] == [status(p) for p in (SAME, "3451.00", "1999.00", "6299.50")]
    assert body["status"][4] == status("1762.00", stored="changed")
    # where the two files of July differ, the notice of the comparison stands with it
    assert [[c["column"] for c in p["columns"]] for p in body["positions"][:2]] == [[], ["Anwendungen pro Primärprobe"]]
    assert lists.get(ADDRESS).json()["status"] == []


def test_a_changed_position_has_its_places_in_both_editions_and_a_new_one_in_the_later(lists) -> None:
    changed = ask(lists, "1762.00")["status"][0]
    assert changed["state"] == "geändert" and [(s["kind"], s["edition"]) for s in changed["sources"]] == [(k, e) for e in (START, END) for k in KINDS]
    assert [s["page"] for s in changed["sources"] if s["page"]] == [608, 608]
    without = tuple(edition(e, row=(lambda rows: rows.pop("1762.00")) if e == START else None) for e in (START, END))
    assert [(s["kind"], s["edition"]) for s in status("1762.00", without, "added")["sources"]] == [(k, END) for k in KINDS]


@pytest.mark.parametrize("gone", FILES.values(), ids="/".join)
def test_a_file_that_is_gone_or_exchanged_is_no_proof_also_after_it_was_read(lists, monkeypatch, gone) -> None:
    assert [s["state"] for s in ask(lists, SAME, "1999.00")["status"]] == ["unverändert", "nicht in der Liste"]

    def verified(sha, approved=None):
        if FILES.get(sha) == gone:
            raise analyst_api._Refusal(409, "Quelle weicht ab", "other bytes")
        return sha.encode(), None

    monkeypatch.setattr(analyst_api.DOCUMENTS, "verified", verified)
    assert [s["state"] for s in ask(lists, SAME, "1999.00")["status"]] == ["nicht prüfbar", "nicht prüfbar"]


def fails(data):
    raise RuntimeError("pdftotext could not read the list")


@pytest.mark.parametrize("broken", [("page_words", fails), ("page_words", lambda data: []), ("page_words", lambda data: [[("Seite", 1.0, 1.0, 9.0, 9.0)]]),
                                    ("rows", lambda data: {})], ids=["it fails", "no page", "no entry", "no row"])
def test_a_file_that_cannot_be_read_is_no_proof(lists, monkeypatch, broken) -> None:
    what, read = broken
    monkeypatch.setattr(*((lc, "page_words") if what == "page_words" else (analyst_api, "_sheet_rows")), read)
    assert [s["state"] for s in ask(lists, SAME, "1999.00")["status"]] == ["nicht prüfbar", "nicht prüfbar"]


@pytest.mark.parametrize("wrong", [
    "1021", "1021.0", "1021.000", " 1021.00", "1021.00\n", "1021,00", "x", "", "１０２１.００", "١٠٢١.٠٠", "../../etc", "1021.00 OR 1=1", "<b>1021.00</b>",
])
def test_what_is_no_position_number_reaches_no_file_and_is_not_repeated(lists, wrong) -> None:
    for asked in ([wrong], [SAME, wrong], [wrong] * 11, [SAME] * 11):
        reply = lists.get(ADDRESS, params={"position": asked})
        assert reply.status_code == 422 and reply.json()["title"] == "Auswahl nicht möglich"
        assert SAME not in reply.text and (len(wrong) < 2 or wrong.strip() not in reply.text)
    assert lists.opened == []


def test_fifty_numbers_that_no_file_prints_are_in_no_file(lists) -> None:
    known = {p for of in (START, END) for p in RECORDED["rows"][of]} | set(recorded_all.INPUTS["briefs"])
    invented = [n for n in (f"{1000 + 97 * i}.{i % 100:02d}" for i in range(80)) if n not in known][:50]
    states = [s["state"] for i in range(0, 50, 10) for s in ask(lists, *invented[i : i + 10])["status"]]
    assert states == ["nicht in der Liste"] * 50


def test_the_recorded_pages_stay_what_the_controls_think_they_are() -> None:
    assert BOTH == (edition(START), edition(END)) and copy.deepcopy(RECORDED) == RECORDED
