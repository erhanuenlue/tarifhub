"""The approval sheet (approval_sheet.py): which sentences it offers, with which bridges and roles,
and that reading it back takes only the ticks. The passages copy public BAG commentary sentences of
1 July 2026; the expectations are written from them, not read back from the sheet."""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json

import pytest

import approval_sheet as sheet
import evidence_answer as ea
import evidence_cut as ec
import evidence_fixtures

JUL = "2026-07-01"
DOC = "9" * 64
WB = "f" * 64

HEADING = "2.5 Position 1368.00 «Neugeborenen-Screening»: Anpassung des Tarifs"
ASKED = "Das Labor hat am 6. Dezember 2024 beantragt, den Tarif zu erhöhen."
LAB = "Das Labor kann pro Auftrag je einmal die Position 1368.00 zu 59.4 TP sowie die Position 4700.00 «Auftragstaxe» zu 21.6 TP verrechnen."
CUT = "Das EDI hat entschieden, den Tarif der Auftragstaxe um 5 TP zu reduzieren."
OTHER = "Die Kommission hat getagt."
IN_FORCE = "Diese Änderung tritt per 1. Juli 2026 in Kraft."


def rec(pid: str, text: str) -> dict:
    return {
        "passage_id": pid,
        "edition": JUL,
        "page": int(pid.split("/")[1][1:]),
        "section": "2.5",
        "section_title": "Position 1368.00 «Neugeborenen-Screening»: Anpassung des Tarifs",
        "document_title": "Kommentar",
        "text": text,
        "document_sha256": DOC,
        "source_url": "https://www.bag.admin.ch/k.pdf",
    }


RECORDS = {
    r["passage_id"]: r
    for r in (
        rec(f"{JUL}/p6/s2.5/1", f"{HEADING} {ASKED}"),
        rec(f"{JUL}/p6/s2.5/2", LAB),
        rec(f"{JUL}/p6/s2.5/3", CUT),
        rec(f"{JUL}/p6/s2.5/4", IN_FORCE),
        rec(f"{JUL}/p6/s2.5/5", OTHER),
    )
}


class NoLists:
    def start(self, document_sha256, page, text):
        """No page shows a list here."""
        return None


def cut() -> list[ec.Unit]:
    units = ec.units(RECORDS, NoLists())
    words = {(DOC, 6): " ".join(r["text"] for r in RECORDS.values()).split()}
    return ec.checked(units, words)


def entry(pid: str, text: str) -> dict:
    return {"passage_id": pid, "text": text, "continued": None}


def brief(position: str, hits: list[dict], *, before="21.6", after="16.6") -> dict:
    changed = before != after
    return {
        "item": {
            "bag_code": position,
            "commentary": hits,
            "content": [],
            "in_force": [],
            "tax_point_steps": [{"edition": JUL, "from_value": before, "to_value": after}] if changed else [],
            "text_changes": [],
            "changes": [],
            "checks": [],
        },
        "anchors": [{"claim": "workbook", "edition": JUL, "document_sha256": WB}],
        "records": [],
    }


BRIEFS = {
    "4700.00": brief("4700.00", [entry(f"{JUL}/p6/s2.5/3", CUT)]),
    "1368.00": brief("1368.00", [entry(f"{JUL}/p6/s2.5/1", HEADING + " Das Labor"), entry(f"{JUL}/p6/s2.5/4", IN_FORCE)], before="59.4", after="64.4"),
    "1012.00": brief("1012.00", [], before="15.4", after="15.4"),
    "1745.00": brief("1745.00", [], before="6.5", after="6.5"),
}


def designation(sha: str, position: str) -> dict | None:
    if position != "4700.00":
        return None
    return {"document_sha256": sha, "edition": JUL, "sheet": "Deutsch", "cell": "D1007", "position_cell": "B1007", "text": "Auftragstaxe "}


def body() -> dict:
    return sheet.state(
        briefs=BRIEFS, records=RECORDS, cut=cut(), designation=designation,
        rows=lambda sha, position: None, provenance={"index_schema": "analyst_index_v3", "index_revision": 1, "brief_version": 5},
    )


def rows_of(b: dict) -> dict[tuple, list[tuple[str, str]]]:
    out: dict[tuple, list] = {}
    for r in b["rows"]:
        out.setdefault(tuple(r["target"]), []).append((r["text"], r["status"]))
    return out


def test_candidates_are_the_briefs_sentences_and_those_of_a_passage_naming_both_numbers() -> None:
    assert rows_of(body()) == {
        # the brief's hit and the pair passage; the heading is never a candidate
        ("4700.00",): [(LAB, "open"), (CUT, "open")],
        ("1368.00",): [(ASKED, "open"), (LAB, "open"), (IN_FORCE, "open")],
        ("1368.00", "4700.00"): [(LAB, "open")],
    }


def test_bridges_are_only_those_the_data_shows() -> None:
    b = body()
    offered = {(tuple(r["target"]), r["text"]): {p: [x["option"] for x in xs] for p, xs in r["bridges"].items()} for r in b["rows"]}
    assert offered[(("4700.00",), CUT)] == {"4700.00": ["c-4700.00"]}  # the designation, stored with its space
    assert offered[(("4700.00",), LAB)] == {"4700.00": ["a-4700.00", "c-4700.00"]}
    assert offered[(("1368.00",), ASKED)] == {"1368.00": ["b-1368.00"]}
    assert offered[(("1368.00",), IN_FORCE)] == {"1368.00": ["b-1368.00"]}
    assert offered[(("1368.00", "4700.00"), LAB)] == {"1368.00": ["a-1368.00", "b-1368.00"], "4700.00": ["a-4700.00", "c-4700.00"]}


def test_a_sentence_with_no_bridge_to_its_position_is_blocked_without_boxes() -> None:
    hits = copy.deepcopy(BRIEFS)
    hits["4700.00"]["item"]["commentary"].append(entry(f"{JUL}/p6/s2.5/5", OTHER))
    b = sheet.state(briefs=hits, records=RECORDS, cut=cut(), designation=designation, rows=lambda s, p: None, provenance={})
    (row,) = [r for r in b["rows"] if r["text"] == OTHER]
    assert (row["status"], row["bridges"], row["roles"]) == ("blocked", {}, [])
    assert row["problems"] == ["Keine Brücke zu 4700.00: weder Nummer, Titel, Bezeichnung noch Nachbarsatz"]
    assert f"- [ ] {row['row_id']}." not in sheet.render(b)


# --- bridge e: a section that treats several changes together --------------------------------

E_TITLE = "Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung"
E_RECOMMEND = "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der Auftragstaxe zu überprüfen."
E_SAVE = "Mit dieser Massnahme sollen jährlich rund CHF 85 Millionen eingespart werden."
E_DECIDED = "Das EDI hat entschieden, die Auftragstaxe zu kürzen."
E_TABLE = "Die folgenden Analysepositionen sind von der Kürzung betroffen: Vitamin D und Ferritin."
E_IN_FORCE = "Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen handelt, treten per 1. Juli 2026 in Kraft."


def rec24(pid: str, text: str, title: str = E_TITLE) -> dict:
    return {**rec(pid, text), "section": "2.4", "section_title": title}


def records24(title: str = E_TITLE) -> dict:
    out = dict(RECORDS)
    for r in (
        rec24(f"{JUL}/p4/s2.4/1", f"2.4 {title} {E_RECOMMEND} {E_SAVE}", title),
        rec24(f"{JUL}/p4/s2.4/2", E_DECIDED, title),
        rec24(f"{JUL}/p5/s2.4/1", E_TABLE, title),
        rec24(f"{JUL}/p5/s2.4/2", E_IN_FORCE, title),
    ):
        out[r["passage_id"]] = r
    return out


def cut24(records: dict, *, unspelled: str = "") -> list[ec.Unit]:
    words: dict[tuple, list[str]] = {}
    for r in records.values():
        words.setdefault((DOC, r["page"]), []).extend(r["text"].replace(unspelled, "").split() if unspelled else r["text"].split())
    return ec.checked(ec.units(records, NoLists()), words)


def body24(*, title: str = E_TITLE, unspelled: str = "", added: tuple = ()) -> dict:
    records = records24(title)
    hits = copy.deepcopy(BRIEFS)
    hits["4700.00"]["item"]["commentary"] += [
        entry(f"{JUL}/p4/s2.4/1", E_SAVE),
        entry(f"{JUL}/p5/s2.4/2", E_IN_FORCE),
    ]
    return sheet.state(
        briefs=hits, records=records, cut=cut24(records, unspelled=unspelled), designation=designation,
        rows=lambda s, p: None, provenance={}, section_sentences=added,
    )


def offered(b: dict, text: str) -> dict:
    (row,) = [r for r in b["rows"] if r["target"] == ["4700.00"] and r["text"] == text]
    return row


def test_a_sentence_of_a_section_whose_title_names_no_position_is_bridged_by_each_sentence_of_it_naming_the_position() -> None:
    b = body24()
    row = offered(b, E_IN_FORCE)
    assert (row["status"], row["problems"]) == ("open", [])
    (options,) = row["bridges"].values()
    assert [(o["option"], o["kind"], o["carries"]) for o in options] == [
        ("e-4700.00-1", "e", "c"),  # the designation, as kind c reads it
        ("e-4700.00-2", "e", "c"),
    ]
    assert [" ".join(s["passage_id"] for s in o["segments"]) for o in options] == [f"{JUL}/p4/s2.4/1", f"{JUL}/p4/s2.4/2"]
    assert [o["heading"][0]["start"] for o in options] == [0, 0]
    # each bridge sentence in full, with its page, and what the bridge does and does not show
    assert E_RECOMMEND in options[0]["shown"] and "S. 4" in options[0]["shown"]
    assert E_DECIDED in options[1]["shown"]
    for o in options:
        assert f"«{E_TITLE}»" in o["shown"]
        assert "nicht, dass der Satz allein von dieser Position spricht" in o["shown"]
    text = sheet.render(b)
    assert f"- [ ] {row['row_id']}.brueckensatz: Brückensatz stimmt" in text


def test_bridge_e_is_offered_only_where_a_to_d_offer_nothing() -> None:
    b = body24()
    # the sentence beside the recommendation carries it (d): no section bridge besides
    assert [o["option"] for o in offered(b, E_SAVE)["bridges"]["4700.00"]] == ["d-4700.00-1"]
    # every row of 2.5 keeps what it offered without section 2.4 (its ID moves: 2.4 reads first)
    def content(rows) -> dict:
        return {
            (tuple(r["target"]), r["unit_id"]): {k: v for k, v in r.items() if k not in ("row_id", "text_id", "checksum")}
            for r in rows
        }

    before = content(body()["rows"])
    after = content(b["rows"])
    assert {k: after[k] for k in before} == before


def test_no_section_bridge_where_the_title_names_a_position_or_the_bridge_sentence_is_uncertain() -> None:
    # 2.5 names 1368.00 in its title: its sentence without a bridge to 4700.00 stays blocked
    hits = copy.deepcopy(BRIEFS)
    hits["4700.00"]["item"]["commentary"].append(entry(f"{JUL}/p6/s2.5/5", OTHER))
    records = records24()
    b = sheet.state(briefs=hits, records=records, cut=cut24(records), designation=designation, rows=lambda s, p: None, provenance={})
    (row,) = [r for r in b["rows"] if r["text"] == OTHER]
    assert row["status"] == "blocked"
    # a 2.4 title that names a position bridges nothing to another one
    b = body24(title=f"{E_TITLE} und Position 1006.00")
    assert offered(b, E_IN_FORCE)["status"] == "blocked"
    # a bridge sentence the page does not spell is no option
    b = body24(unspelled="die Auftragstaxe zu kürzen.")
    assert [o["segments"][0]["passage_id"] for o in offered(b, E_IN_FORCE)["bridges"]["4700.00"]] == [f"{JUL}/p4/s2.4/1"]


def test_a_section_bridge_needs_the_bridge_sentence_confirmed_and_is_shown_with_both_sentences() -> None:
    b = body24()
    z = offered(b, E_IN_FORCE)["row_id"]
    boxes = (f"{z}.bruecke.e-4700.00-2", f"{z}.rolle.inkrafttreten-taxpunkte", f"{z}.satz")
    text = ticked(sheet.render(b), *boxes)
    (row,) = [r for r in sheet.read(text, b)["rows"] if r["row_id"] == z]
    assert (row["status"], row["reason"]) == ("undecided", "Brückensatz nicht bestätigt")
    approvals = sheet.read(ticked(text, f"{z}.brueckensatz"), b)
    (row,) = [r for r in approvals["rows"] if r["status"] == "approved"]
    assert (row["row_id"], row["role"], [x["kind"] for x in row["bridges"]]) == (z, "inkrafttreten", ["e"])
    built = answer24(approvals)
    (card,) = [e for e in built.positions[0].elements if e.kind == "commentary"]
    assert (card.role, card.text) == ("inkrafttreten", E_IN_FORCE)
    (bridge,) = card.bridges
    assert (bridge.kind, bridge.text) == ("e", E_DECIDED)
    assert f"«{E_TITLE}»" in bridge.label and "nicht, dass der Satz allein von dieser Position spricht" in bridge.label
    # the bridge sentence, the section's title and the workbook row open as sources
    assert [(s.kind, s.page, s.find) for s in bridge.sources] == [
        ("commentary_pdf", 4, [E_DECIDED]),
        ("commentary_pdf", 4, [f"2.4 {E_TITLE}"]),
        ("full_list_xlsx", None, []),
    ]


def answer24(approvals: dict, records: dict | None = None, rows=None) -> ea.EvidenceAnswer:
    return ea.build(
        answer_id="a", revision=1, created_at="t", mode="Mock",
        question=ea.Question(positions=["4700.00"], from_edition="2026-01-01", to_edition=JUL, comparison_key=sheet.COMPARISON),
        status=ea.Currency(), briefs={"4700.00": BRIEFS["4700.00"]}, records=records or records24(), approvals=approvals,
        rows=rows or (lambda sha, position: {"Bezeichnung": ("D1007", "Auftragstaxe ")} if position == "4700.00" else None),
        search=ea.SearchInfo(state="ausstehend"),
    )


def test_a_section_bridge_that_no_longer_holds_voids_the_approval() -> None:
    b = body24()
    z = offered(b, E_IN_FORCE)["row_id"]
    boxes = (f"{z}.bruecke.e-4700.00-1", f"{z}.rolle.inkrafttreten-taxpunkte", f"{z}.satz", f"{z}.brueckensatz")
    approvals = sheet.read(ticked(sheet.render(b), *boxes), b)

    def shown(built) -> list[str]:
        return [e.kind if e.kind != "notice" else e.code for e in built.positions[0].elements]

    assert shown(answer24(approvals)) == ["value_unconfirmed", "no_reason", "commentary", "no_history"]
    head = records24()[f"{JUL}/p4/s2.4/1"]
    retitled = {**records24(), head["passage_id"]: {**head, "text": head["text"].replace("Runder Tisch", "Runden Tisch")}}
    reworded = {**records24(), head["passage_id"]: {**head, "text": head["text"].replace("Auftragstaxe", "Taxe")}}
    elsewhere = copy.deepcopy(approvals)  # the bridge sentence moved to another section
    (row,) = [r for r in elsewhere["rows"] if r["status"] == "approved"]
    row["bridges"][0]["segments"] = [
        {**row["bridges"][0]["segments"][0], "section": "2.5", "passage_id": f"{JUL}/p6/s2.5/3", "page": 6,
         "start": 0, "end": len(CUT), "sha256": hashlib.sha256(CUT.encode()).hexdigest()}
    ]
    renamed = lambda sha, position: {"Bezeichnung": ("D1007", "Laborpauschale")}  # noqa: E731
    for case, built in {
        "section title changed": answer24(approvals, retitled),
        "bridge sentence reworded": answer24(approvals, reworded),
        "bridge sentence of another section": answer24(elsewhere),
        "designation changed": answer24(approvals, rows=renamed),
    }.items():
        assert shown(built) == ["value_unconfirmed", "no_reason", "no_in_force", "no_history", "approval_void"], case


def test_a_section_bridge_bound_in_a_section_whose_title_names_a_position_never_holds() -> None:
    # every part holds on the passages, and 2.5's title names 1368.00: the sentence is 1368.00's
    units = cut24(records24())
    (title,) = [u for u in units if u.kind == "heading" and u.section == "2.5"]
    (other,) = [u for u in units if u.text == OTHER]
    (lab,) = [u for u in units if u.text == LAB]
    forged = {
        "row_id": "Z99", "sheet": "block1-x", "comparison_key": sheet.COMPARISON, "target": ["4700.00"],
        "text_sha256": hashlib.sha256(OTHER.encode()).hexdigest(), "status": "approved", "role": "inkrafttreten",
        "changes": [{"position": "4700.00", "field": "tax_points", "from_edition": "2026-01-01", "to_edition": JUL}],
        "segments": [sheet._seg(s) for s in other.segments],
        "bridges": [{"kind": "e", "position": "4700.00", "carries": "a",
                     "segments": [sheet._seg(s) for s in lab.segments],
                     "heading": [sheet._seg(s) for s in title.segments]}],
    }
    (block,) = answer24({"rows": [forged]}).positions
    assert [e.code for e in block.elements if e.kind == "notice"] == [
        "value_unconfirmed", "no_reason", "no_in_force", "no_history", "approval_void",
    ]


def test_a_text_card_with_its_amendment_page_is_printed_with_its_cells() -> None:
    b = body()
    wb = {"kind": "full_list_xlsx", "label": ea.SOURCE_LABELS["full_list_xlsx"], "document_sha256": WB, "mode": "cells",
          "page": None, "find": [], "occurrence": None, "position": "4700.00", "bag_url": None}
    b["cards"]["4700.00"] = [{
        "kind": "text", "position": "4700.00", "column": "Bemerkungen", "from_cell": "J8", "to_cell": "J8",
        "from_text": "gültig ab 01.02.2022", "to_text": "gültig ab 01.02.2026",
        "sources": [
            {"kind": "amendment_pdf", "label": ea.SOURCE_LABELS["amendment_pdf"], "edition": JUL, "document_sha256": DOC,
             "mode": "row", "page": 5, "find": ["4700.00"], "occurrence": None, "position": None, "cells": [], "bag_url": None},
            {**wb, "edition": "2026-01-01", "cells": ["J8"]},
            {**wb, "edition": JUL, "cells": ["J8"]},
        ],
    }]
    assert (
        "- Karte: Spalte Bemerkungen (1. Januar 2026 Zelle J8 und 1. Juli 2026 Zelle J8; Amtliche Änderung "
        "(PDF) S. 5): vorher «gültig ab 01.02.2022», neu «gültig ab 01.02.2026»."
    ) in sheet.render(b)


def test_a_sentence_the_page_does_not_spell_is_blocked() -> None:
    units = ec.checked(ec.units(RECORDS, NoLists()), {(DOC, 6): "Das EDI hat 4 entschieden".split()})
    b = sheet.state(briefs=BRIEFS, records=RECORDS, cut=units, designation=designation, rows=lambda s, p: None, provenance={})
    assert {r["status"] for r in b["rows"]} == {"blocked"}


def test_roles_are_offered_without_a_suggestion_and_bind_their_change() -> None:
    b = body()
    single = next(r for r in b["rows"] if r["target"] == ["4700.00"])
    pair = next(r for r in b["rows"] if len(r["target"]) == 2)
    assert [r["option"] for r in single["roles"]] == ["grund", "inkrafttreten-taxpunkte", "vorgeschichte"]
    assert [r["option"] for r in pair["roles"]] == ["zusammenhang", "vorgeschichte"]
    assert single["roles"][1]["changes"] == [{"position": "4700.00", "field": "tax_points", "from_edition": "2026-01-01", "to_edition": JUL}]
    text = sheet.render(b)
    assert "- [x]" not in text and "empfohlen" not in text


# --- the role «Folge und weiteres Vorgehen», offered on declared rows only -------------------


def declared(position: str, text: str) -> sheet.FollowUp:
    return sheet.FollowUp(position=position, text_sha256=hashlib.sha256(text.encode()).hexdigest(), reason="Test")


def body_with(*entries: sheet.FollowUp) -> dict:
    return sheet.state(
        briefs=BRIEFS, records=RECORDS, cut=cut(), designation=designation, rows=lambda s, p: None,
        provenance={"index_schema": "analyst_index_v3", "index_revision": 1, "brief_version": 5}, follow_ups=entries,
    )


def test_the_follow_up_role_is_offered_on_the_declared_row_only_and_every_other_row_stays_as_it_was() -> None:
    plain, new = body(), body_with(declared("4700.00", LAB))
    z = row_id(new, ["4700.00"], LAB)
    changed = [r["row_id"] for r, old in zip(new["rows"], plain["rows"], strict=True) if r != old]
    assert changed == [z]  # not the same sentence under 1368.00 or the pair
    (row,) = [r for r in new["rows"] if r["row_id"] == z]
    (old,) = [r for r in plain["rows"] if r["row_id"] == z]
    assert {k: v for k, v in row.items() if k not in ("roles", "checksum")} == {
        k: v for k, v in old.items() if k not in ("roles", "checksum")
    }
    assert row["checksum"] != old["checksum"]
    assert [r["option"] for r in row["roles"]] == ["grund", "inkrafttreten-taxpunkte", "folge", "vorgeschichte"]
    by = {r["option"]: r for r in row["roles"]}
    assert (by["folge"]["role"], by["folge"]["heading"]) == ("folge", "Folge und weiteres Vorgehen laut Kommentar")
    assert by["folge"]["changes"] == by["grund"]["changes"]  # every change of the position
    assert sheet.render(new).count(".rolle.folge:") == 1
    assert "- [x]" not in sheet.render(new)


def test_a_declared_follow_up_that_matches_no_open_row_stops_the_build() -> None:
    hits = copy.deepcopy(BRIEFS)
    hits["4700.00"]["item"]["commentary"].append(entry(f"{JUL}/p6/s2.5/5", OTHER))  # blocked: no bridge

    def built(*entries: sheet.FollowUp) -> dict:
        return sheet.state(briefs=hits, records=RECORDS, cut=cut(), designation=designation, rows=lambda s, p: None,
                           provenance={}, follow_ups=entries)

    assert built(declared("4700.00", LAB))
    for wrong in (
        declared("4700.00", LAB + " "),  # another text
        declared("1012.00", LAB),  # another position
        declared("4700.00", ASKED),  # a sentence the sheet offers for the other position only
        declared("4700.00", OTHER),  # a blocked row takes no role
    ):
        with pytest.raises(ValueError, match="folge: nicht genau eine offene Zeile für"):
            built(declared("4700.00", LAB), wrong)
    with pytest.raises(ValueError, match="folge: doppelt"):
        built(declared("4700.00", LAB), declared("4700.00", LAB))


def test_a_ticked_follow_up_is_approved_under_that_role_and_shown_there() -> None:
    b = body_with(declared("4700.00", CUT))
    z = row_id(b, ["4700.00"], CUT)
    approvals = sheet.read(ticked(sheet.render(b), f"{z}.bruecke.c-4700.00", f"{z}.rolle.folge", f"{z}.satz"), b)
    (row,) = [r for r in approvals["rows"] if r["status"] == "approved"]
    assert (row["row_id"], row["role"], approvals["rejected"]) == (z, "folge", [])
    built = answer24(approvals)
    (card,) = [e for e in built.positions[0].elements if e.kind == "commentary"]
    assert (card.role, card.text) == ("folge", CUT)
    # the box of a row that does not offer the role is unknown there and grants nothing
    other = row_id(b, ["4700.00"], LAB)
    forged = sheet.render(b).replace(f"- [ ] {other}.rolle.grund:", f"- [x] {other}.rolle.folge:")
    (row,) = [r for r in sheet.read(forged, b)["rows"] if r["row_id"] == other]
    assert (row["status"], row["reason"]) == ("undecided", "abgelehnt: unbekanntes Kästchen")


def test_a_rebuild_with_the_new_role_keeps_every_tick_but_those_of_the_declared_row() -> None:
    plain = body()
    asked, lab = row_id(plain, ["1368.00"], ASKED), row_id(plain, ["4700.00"], LAB)
    cut_, pair = row_id(plain, ["4700.00"], CUT), row_id(plain, ["1368.00", "4700.00"], LAB)
    filled = ticked(sheet.render(plain), f"{asked}.rolle.nicht-zeigen", f"{lab}.rolle.nicht-zeigen", f"{pair}.rolle.nicht-zeigen",
                    f"{cut_}.bruecke.c-4700.00", f"{cut_}.rolle.grund", f"{cut_}.satz")
    new = body_with(declared("4700.00", LAB))
    text, carried, dropped = sheet.carry(filled, plain, new)
    assert (sorted(carried), dropped) == (sorted([asked, cut_, pair]), [lab])
    before = {r["row_id"]: {**r, "sheet": None} for r in sheet.read(filled, plain)["rows"]}
    after = {r["row_id"]: {**r, "sheet": None} for r in sheet.read(text, new)["rows"]}
    assert {k: v for k, v in after.items() if k != lab} == {k: v for k, v in before.items() if k != lab}
    assert (after[lab]["status"], after[lab]["reason"]) == ("undecided", None)


# --- sentences no brief hit and no pair passage brings: declared, appended after every other row ---


def added(position: str, text: str) -> sheet.SectionSentence:
    return sheet.SectionSentence(position=position, text_sha256=hashlib.sha256(text.encode()).hexdigest(), reason="Test")


def test_a_declared_sentence_is_a_row_after_all_others_which_stay_as_they_were() -> None:
    plain = body24()
    texts = [r["text"] for r in plain["rows"]]
    assert E_TABLE not in texts and E_DECIDED not in texts  # neither a brief nor a pair passage brings them
    new = body24(added=(added("4700.00", E_TABLE), added("4700.00", E_DECIDED)))
    n, m = len(plain["rows"]), len(plain["texts"])
    assert (new["rows"][:n], new["texts"][:m]) == (plain["rows"], plain["texts"])  # IDs and checksums included
    assert new["lost"] == plain["lost"] and new["sheet"] != plain["sheet"]
    table, decided = new["rows"][n:]
    # in the declared order, not the reading order (E_DECIDED stands a page earlier)
    assert [(r["row_id"], r["text_id"], r["text"]) for r in (table, decided)] == [
        (f"Z{n + 1:02d}", f"T{m + 1:02d}", E_TABLE), (f"Z{n + 2:02d}", f"T{m + 2:02d}", E_DECIDED),
    ]
    assert [t["text"] for t in new["texts"][m:]] == [E_TABLE, E_DECIDED]
    for row in (table, decided):
        assert (row["target"], row["status"], row["problems"]) == (["4700.00"], "open", [])
        assert [r["option"] for r in row["roles"]] == ["grund", "inkrafttreten-taxpunkte", "folge", "vorgeschichte"]
    # the bridges are those the rules find for any sentence of the section
    assert [b["option"] for b in table["bridges"]["4700.00"]] == ["e-4700.00-1", "e-4700.00-2"]
    assert [b["option"] for b in decided["bridges"]["4700.00"]] == ["c-4700.00"]
    assert "- [x]" not in sheet.render(new)


def test_a_declared_sentence_leaves_every_tick_of_the_other_rows_and_arrives_open() -> None:
    plain = body24()
    in_force, save, asked = (row_id(plain, t, x) for t, x in ((["4700.00"], E_IN_FORCE), (["4700.00"], E_SAVE), (["1368.00"], ASKED)))
    filled = ticked(
        sheet.render(plain), f"{save}.rolle.nicht-zeigen", f"{asked}.rolle.nicht-zeigen", f"{in_force}.bruecke.e-4700.00-2",
        f"{in_force}.rolle.inkrafttreten-taxpunkte", f"{in_force}.satz", f"{in_force}.brueckensatz",
    )
    new = body24(added=(added("4700.00", E_DECIDED),))
    text, carried, dropped = sheet.carry(filled, plain, new)
    assert (sorted(carried), dropped) == (sorted([in_force, save, asked]), [])
    before, after = ({r["row_id"]: {**r, "sheet": None} for r in sheet.read(t, b)["rows"]} for t, b in ((filled, plain), (text, new)))
    z = row_id(new, ["4700.00"], E_DECIDED)
    assert {k: v for k, v in after.items() if k != z} == before
    assert (after[z]["status"], after[z]["reason"]) == ("undecided", None)
    assert E_DECIDED not in [e.text for e in answer24(sheet.read(text, new)).positions[0].elements if e.kind == "commentary"]


def test_a_declared_sentence_stands_only_under_the_role_and_bridge_ticked_for_it() -> None:
    b = body24(added=(added("4700.00", E_TABLE),))
    z = row_id(b, ["4700.00"], E_TABLE)
    approvals = sheet.read(ticked(sheet.render(b), f"{z}.bruecke.e-4700.00-2", f"{z}.rolle.folge", f"{z}.satz", f"{z}.brueckensatz"), b)
    (card,) = [e for e in answer24(approvals).positions[0].elements if e.kind == "commentary"]
    assert (card.role, card.text, [(x.kind, x.text) for x in card.bridges]) == ("folge", E_TABLE, [("e", E_DECIDED)])


def test_a_declared_sentence_that_is_not_one_new_open_row_stops_the_build() -> None:
    assert body24(added=(added("4700.00", E_DECIDED),))
    for wrong, why in (
        (added("4700.00", E_DECIDED + " "), "kein Satz"),  # another text
        (added("4700.00", f"2.4 {E_TITLE}"), "kein Satz"),  # a heading is no sentence
        (added("4700.00", E_SAVE), "schon"),  # the brief brings it already
        (added("4700.00", LAB), "schon"),  # the pair passage brings it already
        (added("1368.00", LAB), "schon"),  # to both positions of the pair
        (added("1368.00", ASKED), "schon"),  # its own position's brief brings it
        (added("1368.00", E_TABLE), "nicht offen"),  # section 2.4 shows no link to 1368.00
        (added("4710.00", E_TABLE), "keine Position"),  # not a position of the sheet
    ):
        with pytest.raises(ValueError, match=f"Zusatzsatz: .*{why}"):
            body24(added=(added("4700.00", E_DECIDED), wrong))
    with pytest.raises(ValueError, match="Zusatzsatz: .*doppelt"):
        body24(added=(added("4700.00", E_DECIDED), added("4700.00", E_DECIDED)))


def test_a_declared_sentence_may_be_a_candidate_of_another_position_and_keeps_its_one_text() -> None:
    # CUT is a row of 4700.00 by that position's brief; to 1368.00 no brief and no pair passage brings it
    plain = body24()
    theirs = offered(plain, CUT)
    assert [r["target"] for r in plain["rows"] if r["text"] == CUT] == [["4700.00"]]
    new = body24(added=(added("1368.00", CUT),))
    n = len(plain["rows"])
    assert (new["rows"][:n], new["texts"]) == (plain["rows"], plain["texts"])  # no second text entry
    (row,) = new["rows"][n:]
    assert (row["row_id"], row["target"], row["status"]) == (f"Z{n + 1:02d}", ["1368.00"], "open")
    assert (row["text_id"], row["segments"]) == (theirs["text_id"], theirs["segments"])
    # its links and its changes are those of its own position, none of the other's
    assert [b["option"] for b in row["bridges"]["1368.00"]] == ["b-1368.00"] and list(row["bridges"]) == ["1368.00"]
    assert {c["position"] for r in row["roles"] for c in r["changes"]} == {"1368.00"}
    # each of the two rows is decided by its own ticks only
    text = ticked(sheet.render(new), f"{theirs['row_id']}.bruecke.c-4700.00", f"{theirs['row_id']}.rolle.grund", f"{theirs['row_id']}.satz")
    status = {r["row_id"]: r["status"] for r in sheet.read(text, new)["rows"]}
    assert (status[theirs["row_id"]], status[row["row_id"]]) == ("approved", "undecided")
    both = sheet.read(ticked(text, f"{row['row_id']}.rolle.nicht-zeigen"), new)["rows"]
    assert {r["row_id"]: r["status"] for r in both if r["row_id"] in (theirs["row_id"], row["row_id"])} == {
        theirs["row_id"]: "approved", row["row_id"]: "nicht zeigen",
    }


def test_a_declared_text_that_stands_twice_or_fails_its_page_stops_the_build() -> None:
    records = {**records24(), f"{JUL}/p5/s2.4/3": rec24(f"{JUL}/p5/s2.4/3", E_DECIDED)}
    hits = {"briefs": BRIEFS, "designation": designation, "rows": lambda s, p: None, "provenance": {}}
    with pytest.raises(ValueError, match="Zusatzsatz: .*mehr als ein Satz"):
        sheet.state(records=records, cut=cut24(records), section_sentences=(added("4700.00", E_DECIDED),), **hits)
    with pytest.raises(ValueError, match="Zusatzsatz: .*nicht offen"):  # its page does not spell it: blocked
        body24(unspelled="die Auftragstaxe zu kürzen.", added=(added("4700.00", E_DECIDED),))


# the six whole sentences of section 2.4 that neither way brings on the sheet, in the commentary's
# order: page, beginning, first digits of the text's hash, bridges offered
SECTION_2_4 = {
    "Z37": (4, "Mit Blick auf die Einhaltung der Vorgaben ", "7e7d7420ae37", ["e-4700.00-1", "e-4700.00-2", "e-4700.00-3"]),
    "Z38": (4, "Damit sollen potenzielle Fehlanreize, ", "b7b31cac8267", ["d-4700.00-1"]),
    "Z39": (4, "Mit dieser Massnahme sollen jährlich ", "2aec40e9bf37", ["d-4700.00-1"]),
    "Z40": (5, "In den letzten Jahren wurden bei den Laboranalysen ", "02c6b8ccc164", ["e-4700.00-1", "e-4700.00-2", "e-4700.00-3"]),
    "Z41": (5, "Die Kosteneinsparungen der nun beschlossenen ", "d350d3e4056d", ["e-4700.00-1", "e-4700.00-2", "e-4700.00-3"]),
    "Z42": (5, "Gleichzeitig läuft das Projekt transAL-2, ", "148ba8217088", ["e-4700.00-1", "e-4700.00-2", "e-4700.00-3"]),
}


# the eleven whole sentences of section 2.5 that neither way brings to 1368.00, in the commentary's order:
# text ID, checksum, beginning, first digits of the text's hash, and the boxes of Erhan's decisions of 23 December
# 2026 (transferred from his files, SHA-256 f41c98571b96… and, for Z48 and Z53, which he decided again later that
# day, 34128d8b6d76…; his reasons stand in approval-sheet-pruefnotizen.md).
# T10, T12 and T13 are the texts of the 4700.00 rows Z10, Z12 and Z13.
SECTION_2_5 = {
    "Z43": ("T26", "72ff6296d7288ab2", "Seit über 50 Jahren besteht in ", "92b38014edbf", ("rolle.nicht-zeigen",)),
    "Z44": ("T27", "a06c6236212b688d", "Je früher die Erkrankungen erkannt werden, ", "bfc592080ac4", ("rolle.nicht-zeigen",)),
    "Z45": ("T28", "ea098ef289b3a008", "Dank des Neugeborenen-Screenings können zurzeit 11 ", "b69036afc290", ("rolle.nicht-zeigen",)),
    "Z46": ("T10", "7ae431ed9c4004e5", "Der Runde Tisch zur Kostendämpfung im ", "dae49d6984da",
            ("bruecke.d-1368.00-1", "rolle.vorgeschichte", "satz", "brueckensatz")),
    "Z47": ("T29", "2681f89c9edd1bb8", "Zusätzlich wurden weitere Tariferhöhungen beantragt.", "6efef2ce6a17", ("rolle.nicht-zeigen",)),
    "Z48": ("T30", "1ee1adb14439100a", "Nicht alle geforderten Tariferhöhungen sind nachvollziehbar ", "a4a11b1cf70c",
            ("bruecke.b-1368.00", "rolle.vorgeschichte", "satz")),
    "Z49": ("T12", "bc8c6a0ad666f25d", "Ein erhöhter Aufwand beim Neugeborenen-Screening bezüglich ", "c09da7268030",
            ("bruecke.b-1368.00", "rolle.vorgeschichte", "satz")),
    "Z50": ("T31", "68c6abe68e06dc14", "Ebenso weisen die Antragstellenden einen hohen ", "ad670a4bf076",
            ("bruecke.b-1368.00", "rolle.vorgeschichte", "satz")),
    "Z51": ("T32", "6bd642f2e413d542", "Die Geburtenzahlen lagen gemäss Bundesamt für ", "5f5f95bb0a69",
            ("bruecke.b-1368.00", "rolle.vorgeschichte", "satz")),
    "Z52": ("T33", "d3f15b874a270fa0", "Mit sinkenden Geburtenzahlen steigen die Kosten ", "140a9785f708",
            ("bruecke.b-1368.00", "rolle.vorgeschichte", "satz")),
    "Z53": ("T13", "23c78b5ba17e900a", "Nach Anhörung des Ausschusses Analysenliste der ", "52d7029878b0",
            ("bruecke.b-1368.00", "rolle.grund", "satz")),
}
# the one earlier row he decided again that day; its block did not change
DECIDED_AGAIN = {"Z18": ("903daf5e8efd4b5a", ("bruecke.b-1368.00", "rolle.vorgeschichte", "satz"))}


def test_the_shipped_sheet_holds_the_declared_sentences_after_every_earlier_row() -> None:
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    assert state["sheet"] == "block1-a1acbf5c462f"
    assert [r["row_id"] for r in state["rows"]] == [f"Z{n:02d}" for n in range(1, 54)]
    assert [t["text_id"] for t in state["texts"]] == [f"T{n:02d}" for n in range(1, 34)]
    assert [r["row_id"] for r in state["rows"][36:]] == [*SECTION_2_4, *SECTION_2_5]
    assert [(s.position, s.text_sha256) for s in sheet.SECTION_SENTENCES] == [
        (r["target"][0], hashlib.sha256(r["text"].encode()).hexdigest()) for r in state["rows"][36:]
    ]
    assert len(sheet.SECTION_SENTENCES) == 17 and all(len(s.reason) > 40 for s in sheet.SECTION_SENTENCES)


def test_the_shipped_sheet_holds_the_eleven_sentences_of_section_2_5_for_1368_00() -> None:
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    rows = {r["row_id"]: r for r in state["rows"]}
    for z, (text_id, checksum, beginning, digits, _) in SECTION_2_5.items():
        row = rows[z]
        assert (row["target"], row["status"], row["text_id"], row["checksum"]) == (["1368.00"], "open", text_id, checksum)
        assert [(s["page"], s["section"], s["occurrence"]) for s in row["segments"]] == [(6, "2.5", 0)]
        assert row["text"].startswith(beginning) and hashlib.sha256(row["text"].encode()).hexdigest().startswith(digits)
        # the sentence beside it that names 1368.00 stands behind Z46 and before Z47
        beside = ["d-1368.00-1"] if z in ("Z46", "Z47") else []
        assert [b["option"] for b in row["bridges"]["1368.00"]] == ["b-1368.00", *beside]
        assert [r["option"] for r in row["roles"]] == ["grund", "inkrafttreten-taxpunkte", "folge", "vorgeschichte"]
    # every whole sentence of the section stands on the sheet for 1368.00: twenty, each once
    of_2_5 = [r["text_id"] for r in state["rows"] if r["target"] == ["1368.00"] and {s["section"] for s in r["segments"]} == {"2.5"}]
    assert len(of_2_5) == len(set(of_2_5)) == 20
    # a text of two positions is one entry, and the row of the other position stays
    for z, of_4700 in (("Z46", "Z10"), ("Z49", "Z12"), ("Z53", "Z13")):
        assert rows[of_4700]["target"] == ["4700.00"] and rows[of_4700]["text_id"] == rows[z]["text_id"]
        assert rows[of_4700]["segments"] == rows[z]["segments"]


def test_the_sheet_holds_erhan_s_ticks_of_23_december_and_no_other_on_these_rows() -> None:
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    checksums = {r["row_id"]: r["checksum"] for r in state["rows"]}
    ticked_, rejected = sheet.ticks(sheet.SHEET.read_text(encoding="utf-8"))
    assert rejected == []
    his = {z: (row[1], row[4]) for z, row in SECTION_2_5.items()} | DECIDED_AGAIN
    for z, (checksum, boxes) in his.items():
        assert (ticked_[z]["checksum"], checksums[z]) == (checksum, checksum)
        assert sorted(ticked_[z]["ticked"]) == sorted(boxes), z


def test_the_shipped_sheet_holds_the_six_sentences_of_section_2_4_as_rows_of_4700_00() -> None:
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    rows = {r["row_id"]: r for r in state["rows"]}
    for n, (z, (page, beginning, digits, bridges)) in enumerate(SECTION_2_4.items(), start=20):
        row = rows[z]
        assert (row["target"], row["status"], row["text_id"]) == (["4700.00"], "open", f"T{n}")
        assert [(s["page"], s["section"], s["occurrence"]) for s in row["segments"]] == [(page, "2.4", 0)]
        assert row["text"].startswith(beginning) and hashlib.sha256(row["text"].encode()).hexdigest().startswith(digits)
        assert [b["option"] for b in row["bridges"]["4700.00"]] == bridges
        assert [r["option"] for r in row["roles"]] == ["grund", "inkrafttreten-taxpunkte", "folge", "vorgeschichte"]


def test_the_shipped_sheet_offers_the_role_on_the_declared_rows_and_no_other() -> None:
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    offering = [
        (tuple(r["target"]), hashlib.sha256(r["text"].encode()).hexdigest())
        for r in state["rows"]
        if any(x["role"] == "folge" for x in r["roles"])
    ]
    assert sorted(offering) == sorted(((f.position,), f.text_sha256) for f in (*sheet.FOLLOW_UPS, *sheet.SECTION_SENTENCES))
    assert (len(sheet.FOLLOW_UPS), len(offering)) == (3, 20) and all(len(f.reason) > 40 for f in sheet.FOLLOW_UPS)
    # the rows' numbers are no part of the declaration: they are what the state gives for it
    assert [r["row_id"] for r in state["rows"] if any(x["role"] == "folge" for x in r["roles"])] == [
        "Z03", "Z14", "Z24", *SECTION_2_4, *SECTION_2_5,
    ]


OF_21_DECEMBER = sheet.REPO / "docs" / "evidence" / "2026-12-21-search-ways" / "approvals-2026-12-21.json"
OPEN_AGAIN = ("Z03", "Z14", "Z24")


def test_every_other_row_holds_the_decision_and_the_checksum_of_21_december() -> None:
    then = json.loads(OF_21_DECEMBER.read_text(encoding="utf-8"))
    now = json.loads(sheet.APPROVALS.read_text(encoding="utf-8"))
    assert then["sheet"] == "block1-78cb5f3cf141" and now["sheet"] != then["sheet"]
    assert {k: now[k] for k in ("schema", "comparison_key", "targets")} == {k: then[k] for k in ("schema", "comparison_key", "targets")}

    later = (*OPEN_AGAIN, *SECTION_2_4, *SECTION_2_5)

    def others(approvals: dict) -> list[dict]:
        apart = (*later, *DECIDED_AGAIN)
        return [{k: v for k, v in r.items() if k != "sheet"} for r in approvals["rows"] if r["row_id"] not in apart]

    assert len(others(now)) == 32 and others(now) == others(then)
    assert {r["sheet"] for r in now["rows"]} == {now["sheet"]}
    # the 33 checksums of block1-78cb5f3cf141, as one hash (a32f8e81:.../sheet-state.json), the block of Z18 included
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    checksums = {r["row_id"]: r["checksum"] for r in state["rows"] if r["row_id"] not in later}
    assert sheet._sha(checksums) == "d748e9d450baa329c0c6394549a087ba493bf8d95019ff50cc41ff714c929bec"


OF_22_DECEMBER = sheet.REPO / "docs" / "evidence" / "2026-12-22-missing-sentences" / "approvals-2026-12-22.json"


def without_sheet(rows: list[dict]) -> list[dict]:
    return [{k: v for k, v in r.items() if k != "sheet"} for r in rows]


def test_every_row_of_22_december_holds_its_checksum_and_but_for_z18_its_decision() -> None:
    raw = OF_22_DECEMBER.read_bytes()  # d2b3be0e:.../approvals.json, byte for byte
    assert hashlib.sha256(raw).hexdigest() == "2f36f88d62be54e705910d2a11ef3617335ad71f99a7f2c74f6726e48be7bc11"
    then, now = json.loads(raw), json.loads(sheet.APPROVALS.read_text(encoding="utf-8"))
    assert then["sheet"] == "block1-0bc7a7becea7" and now["sheet"] != then["sheet"]
    assert {k: now[k] for k in ("schema", "comparison_key", "targets", "rejected")} == {
        k: then[k] for k in ("schema", "comparison_key", "targets", "rejected")
    }
    assert len(then["rows"]) == 36
    # status, role, changes, segments, bridges, text hash and place in the file: 35 of the 36, in order
    differing = [b["row_id"] for a, b in zip(without_sheet(now["rows"]), without_sheet(then["rows"]), strict=False) if a != b]
    assert differing == list(DECIDED_AGAIN)
    assert [r["row_id"] for r in now["rows"][:36]] == [r["row_id"] for r in then["rows"]]
    assert [r["row_id"] for r in now["rows"][36:]] == [*SECTION_2_4, *SECTION_2_5]
    # the 36 checksums of block1-0bc7a7becea7, as one hash (d2b3be0e:.../sheet-state.json); a checksum
    # covers its row's ID, text ID, text, segments, bridges, roles and status
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    checksums = {r["row_id"]: r["checksum"] for r in state["rows"][:36]}
    assert sheet._sha(checksums) == "d7a0a0197724460a9a11ae7cd6ed1930a5141b91affb46d0cd54f43faab6ed10"
    assert sheet._sha(state["texts"][:19]) == "7c23c6f322082e571d70d1756b1b75c251e1499ad49aaf886c40e08c3d09baa9"
    # and the decisions counted: what the new rows add is counted apart
    counts = {s: sum(r["status"] == s for r in then["rows"]) for s in ("approved", "nicht zeigen", "blocked")}
    assert counts == {"approved": 24, "nicht zeigen": 7, "blocked": 5}
    assert {r["row_id"]: r.get("role", r["status"]) for r in now["rows"][36:42]} == {
        "Z37": "grund", "Z38": "grund", "Z39": "vorgeschichte", "Z40": "nicht zeigen", "Z41": "folge", "Z42": "folge",
    }


OF_23_DECEMBER = sheet.REPO / "docs" / "evidence" / "2026-12-23-section-sentences" / "approvals-2026-12-23.json"


def test_the_first_state_of_23_december_holds_in_every_row_but_z18_which_erhan_decided_again() -> None:
    raw = OF_23_DECEMBER.read_bytes()  # 347367ef:.../approvals.json, byte for byte
    assert hashlib.sha256(raw).hexdigest() == "1a6e0eea38fa4cf39f5f0ce09b665dc46fdeb790960a1917f9e1f7696fa4d1d7"
    then, now = json.loads(raw), json.loads(sheet.APPROVALS.read_text(encoding="utf-8"))
    assert (then["sheet"], now["sheet"]) == ("block1-27a2498b3571", "block1-a1acbf5c462f")
    assert {k: now[k] for k in ("schema", "comparison_key", "targets", "rejected")} == {
        k: then[k] for k in ("schema", "comparison_key", "targets", "rejected")
    }
    before, after = without_sheet(then["rows"]), without_sheet(now["rows"])
    assert (len(before), len(after)) == (42, 53)
    assert [r["row_id"] for r in after[:42]] == [r["row_id"] for r in before]
    assert [b["row_id"] for a, b in zip(after, before, strict=False) if a != b] == ["Z18"]
    (was,), (is_,) = ([r for r in rows if r["row_id"] == "Z18"] for rows in (before, after))
    assert (was["status"], is_["status"], is_["role"]) == ("nicht zeigen", "approved", "vorgeschichte")
    assert {k: is_[k] for k in ("target", "text_sha256", "comparison_key")} == {k: was[k] for k in ("target", "text_sha256", "comparison_key")}
    # the 42 checksums and the 25 texts of block1-27a2498b3571, each as one hash (347367ef:.../sheet-state.json); a
    # checksum covers its row's ID, text ID, text, segments, bridges, roles with their changes and status
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    assert sheet._sha({r["row_id"]: r["checksum"] for r in state["rows"][:42]}) == "e4be25368af2e9702fab57a4919dc2231117bcca205604ef1e262d814a720570"
    assert sheet._sha(state["texts"][:25]) == "136603b6f53009d8ba24979d06d2dae00931df7ff27a19fce0a5b27c81488d2d"
    counts = {s: sum(r["status"] == s for r in now["rows"]) for s in ("approved", "nicht zeigen", "blocked", "undecided")}
    assert counts == {"approved": 37, "nicht zeigen": 11, "blocked": 5, "undecided": 0}
    assert {r["row_id"]: r.get("role", r["status"]) for r in now["rows"][42:]} == {
        "Z43": "nicht zeigen", "Z44": "nicht zeigen", "Z45": "nicht zeigen", "Z46": "vorgeschichte", "Z47": "nicht zeigen",
        "Z48": "vorgeschichte", "Z49": "vorgeschichte", "Z50": "vorgeschichte", "Z51": "vorgeschichte", "Z52": "vorgeschichte",
        "Z53": "grund",
    }


OF_23_DECEMBER_53_ROWS = OF_23_DECEMBER.parent.parent / "2026-12-23-section-2-5" / "approvals-2026-12-23-53-zeilen.json"


def test_the_second_state_of_23_december_holds_in_every_row_but_the_two_erhan_decided_again() -> None:
    raw = OF_23_DECEMBER_53_ROWS.read_bytes()  # 3a349737:.../approvals.json, byte for byte
    assert hashlib.sha256(raw).hexdigest() == "1350a77ae7bde257bc843b80b7e4604b5349d5b591d31c577946e0a308cf8758"
    then, now = json.loads(raw), json.loads(sheet.APPROVALS.read_text(encoding="utf-8"))
    # the same sheet: no row, text, bridge or role was added, moved or changed
    assert {k: v for k, v in now.items() if k != "rows"} == {k: v for k, v in then.items() if k != "rows"}
    assert (now["sheet"], now["rejected"], len(now["rows"])) == ("block1-a1acbf5c462f", [], 53)
    assert [r["row_id"] for r in now["rows"]] == [r["row_id"] for r in then["rows"]]
    assert [b["row_id"] for a, b in zip(now["rows"], then["rows"], strict=True) if a != b] == ["Z48", "Z53"]
    # the 53 checksums and the 33 texts, each as one hash (3a349737:.../sheet-state.json)
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    assert sheet._sha({r["row_id"]: r["checksum"] for r in state["rows"]}) == "81fde3c0f30b6c31ef9bdd696de261a3d736686c45bd006607368edf5d0d44f4"
    assert sheet._sha(state["texts"]) == "6a9629d8470281c7428434f4b19bc7b2e52f8b6994ab725f92d3ad483cb71562"
    before, after = ({r["row_id"]: r for r in rows} for rows in (then["rows"], now["rows"]))
    for z, role in (("Z48", "vorgeschichte"), ("Z53", "grund")):
        assert (before[z]["status"], after[z]["status"], after[z]["role"]) == ("nicht zeigen", "approved", role)
        same = ("row_id", "sheet", "target", "text_sha256", "comparison_key")
        assert {k: after[z][k] for k in same} == {k: before[z][k] for k in same}
        assert [(b["kind"], b["position"]) for b in after[z]["bridges"]] == [("b", "1368.00")]
    # the text of Z53 is also the one of Z13: for 4700.00 it stays unshown
    assert after["Z13"] == before["Z13"] and (after["Z13"]["target"], after["Z13"]["status"]) == (["4700.00"], "nicht zeigen")


@pytest.mark.parametrize("z", (*OPEN_AGAIN, *DECIDED_AGAIN, *SECTION_2_4, *SECTION_2_5))
def test_the_recount_of_the_human_ratings_reads_every_decision_its_row_allows(z, monkeypatch) -> None:
    """docs/evidence/human-ratings/recount.py compares the ticks with approvals.json: it accepts each
    bridge under each role of the row, a bridge sentence over two pages included, and «nicht zeigen»."""
    recount = human_ratings_recount(monkeypatch)
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    (row,) = [r for r in state["rows"] if r["row_id"] == z]
    options = [b for bs in row["bridges"].values() for b in bs]
    decisions = [["rolle.nicht-zeigen"], []] + [
        [f"bruecke.{b['option']}", f"rolle.{role['option']}", "satz", *(["brueckensatz"] if b["kind"] in "de" else [])]
        for b in options
        for role in row["roles"]
    ]
    assert len(decisions) == 2 + (3 if z in DECIDED_AGAIN else 4) * len(options)  # «folge» on the declared rows only
    read_text, shipped = recount.text, sheet.SHEET.read_text(encoding="utf-8")
    for boxes in decisions:
        filled = evidence_fixtures.decided(shipped, {z: boxes})
        approvals = sheet.read(filled, state)
        assert approvals["rejected"] == []
        given = {"approval-sheet.md": filled, "approvals.json": json.dumps(approvals)}
        monkeypatch.setattr(recount, "text", lambda path, given=given: given.get(path.name) or read_text(path))
        assert recount.sheet_rows()[z] == next(r for r in approvals["rows"] if r["row_id"] == z), boxes
        if len(boxes) > 1 and len(options) > 1:  # another bridge than the ticked one is still a difference
            other = next(b for b in options if f"bruecke.{b['option']}" != boxes[0])
            swapped = [f"bruecke.{other['option']}", boxes[1], "satz", *(["brueckensatz"] if other["kind"] in "de" else [])]
            given["approvals.json"] = json.dumps(sheet.read(evidence_fixtures.decided(shipped, {z: swapped}), state))
            with pytest.raises(ValueError, match=f"entry 17: bridges of {z}"):
                recount.sheet_rows()


def entry_17_with(monkeypatch, ticks: dict) -> tuple:
    """The recount and its phrases of entry 17, the shipped sheet with these TEST ticks in effect."""
    recount = human_ratings_recount(monkeypatch)
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    filled = evidence_fixtures.decided(sheet.SHEET.read_text(encoding="utf-8"), ticks)
    given = {"approval-sheet.md": filled, "approvals.json": json.dumps(sheet.read(filled, state))}
    read_text = recount.text
    monkeypatch.setattr(recount, "text", lambda path: given.get(path.name) or read_text(path))
    return recount, lambda: {phrase for _, phrase in recount.entry_17()}


@pytest.mark.parametrize("approved", [0, 1, 2])
def test_the_recount_reads_the_dated_states_from_their_copies_whatever_the_sheet_says_now(approved, monkeypatch) -> None:
    # TEST ticks: the two rows he decided again under another role, or open
    ticks = {z: ("bruecke.b-1368.00", "rolle.folge", "satz") if n < approved else [] for n, z in enumerate(("Z48", "Z53"))}
    recount, phrases = entry_17_with(monkeypatch, ticks)
    left = f", {2 - approved} offen" if approved < 2 else ""
    assert {
        "21. Dezember: 21 freigegeben, 10 «nicht zeigen», 5 gesperrt",
        "22. Dezember: 24 freigegeben, 7 «nicht zeigen», 5 gesperrt",
        "Neu entschieden sind 3 Zeilen: Z03, Z14, Z24",
        "Neu auf dem Bogen sind 6 Zeilen: Z37, Z38, Z39, Z40, Z41, Z42",
        "Neu auf dem Bogen sind 11 Zeilen: Z43, Z44, Z45, Z46, Z47, Z48, Z49, Z50, Z51, Z52, Z53",
        "23. Dezember, 42 Zeilen: 29 freigegeben, 8 «nicht zeigen», 5 gesperrt",
        "Noch einmal entschieden ist 1 Zeile: Z18",
        "23. Dezember, 53 Zeilen: 35 freigegeben, 13 «nicht zeigen», 5 gesperrt",
        "Noch einmal entschieden sind 2 Zeilen: Z48, Z53",
        f"{recount.IN_EFFECT}, 53 Zeilen, Z48 und Z53 neu entschieden: {35 + approved} freigegeben, 11 «nicht zeigen», 5 gesperrt{left}",
    } <= phrases()


@pytest.mark.parametrize("z", ["Z08", "Z13", "Z18", "Z19", "Z37", "Z40", "Z47", "Z52"])
def test_the_recount_refuses_another_earlier_decision_than_the_ones_named(z, monkeypatch) -> None:
    recount, phrases = entry_17_with(monkeypatch, {})
    assert (recount.DECIDED_AGAIN, recount.DECIDED_SINCE) == (("Z18",), ("Z48", "Z53")) and phrases()
    _, phrases = entry_17_with(monkeypatch, {z: []})
    with pytest.raises(ValueError, match="entry 17: the rows decided again"):
        phrases()


@pytest.mark.parametrize("z", ["Z48", "Z53"])
def test_the_recount_refuses_a_row_named_as_decided_again_that_still_has_its_earlier_decision(z, monkeypatch) -> None:
    _, phrases = entry_17_with(monkeypatch, {z: ["rolle.nicht-zeigen"]})
    with pytest.raises(ValueError, match="entry 17: the rows decided again"):
        phrases()


def human_ratings_recount(monkeypatch):
    file = sheet.REPO / "docs" / "evidence" / "human-ratings" / "recount.py"
    spec = importlib.util.spec_from_file_location("human_ratings_recount", file)
    recount = importlib.util.module_from_spec(spec)
    monkeypatch.setattr("sys.dont_write_bytecode", True)
    spec.loader.exec_module(recount)
    return recount


# --- reading the ticks back ---------------------------------------------------------------


def ticked(text: str, *boxes: str) -> str:
    for box in boxes:
        assert f"- [ ] {box}:" in text, box
        text = text.replace(f"- [ ] {box}:", f"- [x] {box}:")
    return text


def row_id(b: dict, target: list[str], text: str) -> str:
    return next(r["row_id"] for r in b["rows"] if r["target"] == target and r["text"] == text)


def test_one_role_one_bridge_and_the_confirmation_approve_a_row_the_answer_then_shows() -> None:
    b = body()
    z = row_id(b, ["4700.00"], CUT)
    approvals = sheet.read(ticked(sheet.render(b), f"{z}.bruecke.c-4700.00", f"{z}.rolle.grund", f"{z}.satz"), b)
    (row,) = [r for r in approvals["rows"] if r["status"] == "approved"]
    assert (row["row_id"], row["role"], [x["kind"] for x in row["bridges"]]) == (z, "grund", ["c"])
    assert approvals["rejected"] == []
    built = ea.build(
        answer_id="a", revision=1, created_at="t", mode="Mock",
        question=ea.Question(positions=["4700.00"], from_edition="2026-01-01", to_edition=JUL, comparison_key=sheet.COMPARISON),
        status=ea.Currency(), briefs={"4700.00": BRIEFS["4700.00"]}, records=RECORDS, approvals=approvals,
        rows=lambda sha, position: {"Bezeichnung": ("D1007", "Auftragstaxe ")} if position == "4700.00" else None,
        search=ea.SearchInfo(state="ausstehend"),
    )
    cards = [e for e in built.positions[0].elements if e.kind == "commentary"]
    assert [(c.role, c.text) for c in cards] == [("grund", CUT)]


def test_the_approvals_file_names_every_target_the_sheet_searched_even_one_without_rows() -> None:
    b = body()
    approvals = sheet.read(sheet.render(b), b)
    assert approvals["targets"] == [["4700.00"], ["1368.00"], ["1012.00"], ["1745.00"], ["1368.00", "4700.00"], ["1012.00", "1745.00"]]
    assert not [r for r in approvals["rows"] if r["target"] == ["1012.00"]]  # searched, nothing found


def test_untouched_or_incomplete_rows_grant_nothing() -> None:
    b = body()
    z = row_id(b, ["4700.00"], CUT)
    text = sheet.render(b)
    cases = {
        (): ("undecided", None),
        (f"{z}.rolle.grund", f"{z}.satz"): ("undecided", "nicht genau eine Brücke pro Position angekreuzt"),
        (f"{z}.bruecke.c-4700.00", f"{z}.satz"): ("undecided", "nicht genau eine Rolle angekreuzt"),
        (f"{z}.bruecke.c-4700.00", f"{z}.rolle.grund"): ("undecided", "Anfang und Ende des Satzes nicht bestätigt"),
        (f"{z}.bruecke.c-4700.00", f"{z}.rolle.grund", f"{z}.rolle.vorgeschichte", f"{z}.satz"): ("undecided", "nicht genau eine Rolle angekreuzt"),
        (f"{z}.rolle.nicht-zeigen",): ("nicht zeigen", None),
        (f"{z}.rolle.nicht-zeigen", f"{z}.satz"): ("undecided", "«nicht zeigen» und weitere Kreuze zugleich"),
    }
    for boxes, expected in cases.items():
        (row,) = [r for r in sheet.read(ticked(text, *boxes), b)["rows"] if r["row_id"] == z]
        assert (row["status"], row.get("reason")) == expected, boxes


def test_a_pair_row_needs_a_bridge_for_each_position() -> None:
    b = body()
    z = row_id(b, ["1368.00", "4700.00"], LAB)
    text = ticked(sheet.render(b), f"{z}.bruecke.a-1368.00", f"{z}.rolle.zusammenhang", f"{z}.satz")
    (row,) = [r for r in sheet.read(text, b)["rows"] if r["row_id"] == z]
    assert row["status"] == "undecided"
    (row,) = [r for r in sheet.read(ticked(text, f"{z}.bruecke.a-4700.00"), b)["rows"] if r["row_id"] == z]
    assert (row["status"], row["role"]) == ("approved", "zusammenhang")


def test_a_changed_unknown_or_duplicate_block_is_rejected() -> None:
    b = body()
    z = row_id(b, ["4700.00"], CUT)
    boxes = (f"{z}.bruecke.c-4700.00", f"{z}.rolle.grund", f"{z}.satz")
    good = ticked(sheet.render(b), *boxes)
    row = next(r for r in b["rows"] if r["row_id"] == z)
    changed = good.replace(f"Prüfsumme: `{row['checksum']}`", "Prüfsumme: `0000000000000000`")
    statuses = {r["row_id"]: (r["status"], r.get("reason")) for r in sheet.read(changed, b)["rows"]}
    assert statuses[z] == ("undecided", "abgelehnt: Prüfsumme geändert")
    unknown = good + "\n#### Z99 · Satz T99\n\nPrüfsumme: `0`\n\n- [x] Z99.satz: x\n"
    assert {"row_id": "Z99", "reason": "unbekannter Block"} in sheet.read(unknown, b)["rejected"]
    block = good[good.index(f"#### {z} "):]
    block = block[: block.index("\n#### ", 1)]
    twice = good + "\n" + block
    statuses = {r["row_id"]: r["status"] for r in sheet.read(twice, b)["rows"]}
    assert statuses[z] == "undecided"


def test_a_state_changed_after_it_was_generated_grants_nothing() -> None:
    b = body()
    z = row_id(b, ["1368.00", "4700.00"], LAB)
    boxes = (f"{z}.bruecke.a-1368.00", f"{z}.bruecke.a-4700.00", f"{z}.rolle.vorgeschichte", f"{z}.satz")
    text = ticked(sheet.render(b), *boxes)
    assert [r["role"] for r in sheet.read(text, b)["rows"] if r["status"] == "approved"] == ["vorgeschichte"]
    forged = copy.deepcopy(b)  # the history's box made to grant a connection, the checksum kept
    row = next(r for r in forged["rows"] if r["row_id"] == z)
    history = next(r for r in row["roles"] if r["option"] == "vorgeschichte")
    history["role"], history["heading"] = "zusammenhang", ea.ROLE_HEADINGS["zusammenhang"]
    read = sheet.read(text, forged)
    assert {r["status"] for r in read["rows"]} <= {"undecided", "blocked"}
    assert {"row_id": "*", "reason": "abgelehnt: Zustand verändert"} in read["rejected"]
    # the state's version made again over the forged row: its own checksum still refuses it
    forged["sheet"] = "block1-" + sheet._sha({k: v for k, v in forged.items() if k != "sheet"})[:12]
    read = sheet.read(text.replace(b["sheet"], forged["sheet"]), forged)
    assert [(r["row_id"], r["status"], r["reason"]) for r in read["rows"] if r["row_id"] == z] == [
        (z, "undecided", "abgelehnt: Zeile im Zustand verändert")
    ]
    assert not [r for r in read["rows"] if r["status"] == "approved"]


def test_a_sheet_of_another_version_or_a_state_with_a_row_twice_grants_nothing() -> None:
    b = body()
    z = row_id(b, ["4700.00"], CUT)
    text = ticked(sheet.render(b), f"{z}.bruecke.c-4700.00", f"{z}.rolle.grund", f"{z}.satz")
    other = sheet.read(text.replace(b["sheet"], "block1-000000000000"), b)
    assert not [r for r in other["rows"] if r["status"] == "approved"]
    assert {"row_id": "*", "reason": "abgelehnt: Bogen einer anderen Fassung"} in other["rejected"]
    twice = copy.deepcopy(b)
    twice["rows"].append(copy.deepcopy(next(r for r in b["rows"] if r["row_id"] == z)))
    twice["sheet"] = "block1-" + sheet._sha({k: v for k, v in twice.items() if k != "sheet"})[:12]
    read = sheet.read(text.replace(b["sheet"], twice["sheet"]), twice)
    assert not [r for r in read["rows"] if r["status"] == "approved"]
    assert {"row_id": "*", "reason": "abgelehnt: Zeile doppelt im Zustand"} in read["rejected"]


def test_an_edited_sentence_or_role_text_is_never_taken_from_the_sheet() -> None:
    b = body()
    z = row_id(b, ["4700.00"], CUT)
    text = ticked(sheet.render(b), f"{z}.bruecke.c-4700.00", f"{z}.rolle.grund", f"{z}.satz")
    forged = text.replace(CUT, "Die Auftragstaxe kostet neu 99.9 TP.").replace("Grund der Änderung", "Begründung")
    (row,) = [r for r in sheet.read(forged, b)["rows"] if r["status"] == "approved"]
    assert row["segments"] == next(r for r in b["rows"] if r["row_id"] == z)["segments"]
    assert row["text_sha256"] == hashlib.sha256(CUT.encode()).hexdigest()
    assert "99.9" not in str(row)


def test_a_blocked_row_stays_blocked_whatever_is_ticked() -> None:
    hits = copy.deepcopy(BRIEFS)
    hits["4700.00"]["item"]["commentary"].append(entry(f"{JUL}/p6/s2.5/5", OTHER))
    b = sheet.state(briefs=hits, records=RECORDS, cut=cut(), designation=designation, rows=lambda s, p: None, provenance={})
    z = row_id(b, ["4700.00"], OTHER)
    forged = sheet.render(b).replace(f"Satz {next(r['text_id'] for r in b['rows'] if r['row_id'] == z)}: ", f"- [x] {z}.satz: ")
    (row,) = [r for r in sheet.read(forged, b)["rows"] if r["row_id"] == z]
    assert row["status"] == "blocked"


def test_a_rebuilt_sheet_carries_the_ticks_of_every_block_whose_checksum_is_unchanged_and_no_other() -> None:
    no_name = sheet.state(briefs=BRIEFS, records=RECORDS, cut=cut(), designation=lambda s, p: None,
                          rows=lambda s, p: None, provenance={})
    asked = row_id(no_name, ["1368.00"], ASKED)
    lab = row_id(no_name, ["4700.00"], LAB)
    filled = ticked(sheet.render(no_name), f"{asked}.bruecke.b-1368.00", f"{asked}.rolle.vorgeschichte", f"{asked}.satz",
                    f"{lab}.bruecke.a-4700.00", f"{lab}.rolle.grund", f"{lab}.satz")
    before = sheet.read(filled, no_name)
    new = body()  # the designation now bridges LAB as well: its block changed, ASKED's did not
    text, carried, dropped = sheet.carry(filled, no_name, new)
    assert (carried, dropped) == ([asked], [lab])
    after = sheet.read(text, new)
    assert after["rejected"] == []
    old_rows = {r["row_id"]: r for r in before["rows"]}
    new_rows = {r["row_id"]: r for r in after["rows"]}
    assert {**new_rows[asked], "sheet": None} == {**old_rows[asked], "sheet": None}
    assert (new_rows[lab]["status"], new_rows[lab]["reason"]) == ("undecided", None)
    # a filled sheet of another version than its state carries nothing
    other = filled.replace(no_name["sheet"], "block1-000000000000")
    with pytest.raises(ValueError, match="Bogen einer anderen Fassung"):
        sheet.carry(other, no_name, new)


def test_the_shipped_approvals_come_from_the_shipped_sheet_or_are_empty() -> None:
    shipped = json.loads(sheet.APPROVALS.read_text(encoding="utf-8"))
    assert (shipped["schema"], shipped["comparison_key"]) == (ea.APPROVALS_SCHEMA, sheet.COMPARISON)
    if not shipped["rows"]:
        return
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    assert shipped == sheet.read(sheet.SHEET.read_text(encoding="utf-8"), state)
