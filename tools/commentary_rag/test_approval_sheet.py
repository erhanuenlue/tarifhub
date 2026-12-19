"""The approval sheet (approval_sheet.py): which sentences it offers, with which bridges and roles,
and that reading it back takes only the ticks. The passages copy public BAG commentary sentences of
1 July 2026; the expectations are written from them, not read back from the sheet."""

from __future__ import annotations

import copy
import hashlib
import json

import approval_sheet as sheet
import evidence_answer as ea
import evidence_cut as ec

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


def test_the_shipped_approvals_come_from_the_shipped_sheet_or_are_empty() -> None:
    shipped = json.loads(sheet.APPROVALS.read_text(encoding="utf-8"))
    assert (shipped["schema"], shipped["comparison_key"]) == (ea.APPROVALS_SCHEMA, sheet.COMPARISON)
    if not shipped["rows"]:
        return
    state = json.loads(sheet.STATE.read_text(encoding="utf-8"))
    assert shipped == sheet.read(sheet.SHEET.read_text(encoding="utf-8"), state)
