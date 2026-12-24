"""Regression tests of the approved block 1 on the real development comparison (January to July 2026).

The answers are built offline from the recorded inputs (evidence_block1.json: the stored briefs,
the July commentary's stored passages and printed page lines, the workbook rows, all public BAG
material of the development comparison; evidence_fixtures.py block1) and from the shipped sheet
as Erhan filled it in, read by the sheet's own reader. The expected outlines are his decisions as
his notes give them (approval-sheet-pruefnotizen.md), not a computation of this code.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import approval_sheet
import edition_import
import evidence_answer as ea
import evidence_cut
import evidence_fixtures
import product_index
from fastapi.testclient import TestClient

INPUTS = json.loads(evidence_fixtures.BLOCK1.read_text(encoding="utf-8"))
STATE = json.loads(approval_sheet.STATE.read_text(encoding="utf-8"))
APPROVALS = approval_sheet.read(approval_sheet.SHEET.read_text(encoding="utf-8"), STATE)
STORED = {r["row_id"]: r["text"] for r in STATE["rows"]}
TEXT_OF = {r["row_id"]: r["text_id"] for r in STATE["rows"]}
IN_FORCE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."
OF_21_DECEMBER = approval_sheet.OUT.parent / "2026-12-21-search-ways" / "approvals-2026-12-21.json"
OF_23_DECEMBER = approval_sheet.OUT.parent / "2026-12-23-section-sentences" / "approvals-2026-12-23.json"

# Erhan's decisions per answer, in the answer's fixed order (row IDs of the sheet)
OUTLINE = {
    ("1368.00", "4700.00"): {
        "1368.00": ["value", "grund Z22", "grund Z23", "grund Z53", "inkrafttreten Z25", "folge Z24", "vorgeschichte Z17",
                    "vorgeschichte Z18", "vorgeschichte Z19", "vorgeschichte Z20", "vorgeschichte Z46", "vorgeschichte Z21",
                    "vorgeschichte Z48", "vorgeschichte Z49", "vorgeschichte Z50", "vorgeschichte Z51", "vorgeschichte Z52"],
        "4700.00": ["value", "grund Z37", "grund Z38", "grund Z02", "grund Z04", "inkrafttreten Z05", "folge Z03",
                    "folge Z41", "folge Z42", "folge Z14", "vorgeschichte Z01", "vorgeschichte Z39", "vorgeschichte Z09",
                    "vorgeschichte Z10"],
        "pair": ["zusammenhang Z34", "zusammenhang Z35", "vorgeschichte Z33"],
    },
    ("1012.00", "1745.00"): {
        "1012.00": ["value", "text", "grund Z26", "inkrafttreten Z27", "notice no_history"],
        "1745.00": ["value", "text", "grund Z28", "inkrafttreten Z29", "notice no_history"],
        "pair": ["zusammenhang Z36", "notice no_history"],
    },
}
OUTLINE[("4700.00",)] = {"4700.00": OUTLINE[("1368.00", "4700.00")]["4700.00"]}
OUTLINE[("1368.00",)] = {"1368.00": OUTLINE[("1368.00", "4700.00")]["1368.00"]}
OUTLINE[("1012.00",)] = {"1012.00": OUTLINE[("1012.00", "1745.00")]["1012.00"]}
OUTLINE[("1745.00",)] = {"1745.00": OUTLINE[("1012.00", "1745.00")]["1745.00"]}


def rows(sha: str, position: str):
    held = INPUTS["rows"].get(f"{sha}/{position}")
    return {column: tuple(cell) for column, cell in held.items()} if held else None


def lines(sha: str, page: int):
    key = f"{sha}/{page}"
    if key not in INPUTS["lines"]:
        return None
    return evidence_cut.marked_lines(INPUTS["lines"][key], INPUTS["markers"][key])


def answer(positions, approvals=None, companion=INPUTS["briefs"].get) -> ea.EvidenceAnswer:
    asked = sorted(positions)
    return ea.build(
        answer_id="ea-block1",
        revision=1,
        created_at="2026-12-20T00:00:00+00:00",
        mode="Mock",
        question=ea.Question(
            positions=asked,
            from_edition=INPUTS["from_edition"],
            to_edition=INPUTS["to_edition"],
            comparison_key=INPUTS["comparison_key"],
        ),
        status=ea.Currency(),
        briefs={p: INPUTS["briefs"][p] for p in asked},
        records=INPUTS["records"],
        approvals=approvals or APPROVALS,
        rows=rows,
        search=ea.SearchInfo(state="ausstehend"),
        lines=lines,
        companion=companion,
    )


def outline(elements) -> list[str]:
    out = []
    for e in elements:
        if e.kind == "commentary":
            out.append(f"{e.role} {e.approval.split(':')[1]}")
        elif e.kind == "notice":
            out.append(f"notice {e.code}")
        else:
            out.append(e.kind)
    return out


def cards(built: ea.EvidenceAnswer) -> list[ea.CommentaryCard]:
    blocks = [*built.positions, *([built.pair] if built.pair else [])]
    return [e for b in blocks for e in b.elements if e.kind == "commentary"]


def row_of(card: ea.CommentaryCard) -> str:
    return card.approval.split(":")[1]


ANSWERS = {asked: answer(list(asked)) for asked in OUTLINE}


@pytest.mark.parametrize("row_id", ["Z04", "Z10", "Z37"])
def test_full_marked_segment_on_the_recorded_page(row_id):
    row = next(r for r in STATE["rows"] if r["row_id"] == row_id)
    (seg,) = row["segments"]
    sha, page = seg["document_sha256"], seg["page"]
    stored = INPUTS["records"][seg["passage_id"]]["text"][seg["start"]:seg["end"]]
    raw = INPUTS["lines"][f"{sha}/{page}"]
    assert not evidence_cut.spelled([w for line in raw for w in line], stored)
    marked = lines(sha, page)
    assert len(evidence_cut.spelled([w for line in marked for w in line], stored)) == 1
    assert evidence_cut.printed(marked, stored) == stored


@pytest.mark.parametrize(
    "target,source,checksum,expected",
    [
        ("Z05", "Z04", "df31f1b7b5ff1307", ["e-4700.00-1", "e-4700.00-2", "e-4700.00-3"]),
        ("Z11", "Z10", "e32337e09daa8e5c", ["c-4700.00"]),
    ],
)
def test_a_marked_sentence_can_stand_alone_but_cannot_add_a_bridge(target, source, checksum, expected):
    """Recheck the actual spans. Z04 must not become Z05's fourth e, nor Z10 Z11's first d."""
    by_id = {r["row_id"]: r for r in STATE["rows"]}
    records = INPUTS["records"]
    position = "4700.00"
    offered = by_id[target]["bridges"][position]

    def unit(span, kind="sentence"):
        rec = records[span["passage_id"]]
        segment = evidence_cut._segment(rec, span["section"], span["start"], span["end"])
        return evidence_cut.Unit(kind, span["section"], (segment,))

    # The section title, the three existing section bridges and both neighbouring sentences.
    heading = by_id["Z05"]["bridges"][position][0]["heading"][0]
    ids = ["Z01", "Z02", "Z03", "Z04", "Z05", "Z10", "Z11"]
    units = [unit(heading, "heading")]
    for k in ids:
        (span,) = by_id[k]["segments"]
        units.append(unit(span, "list" if k == "Z04" else "sentence"))
    sha = heading["document_sha256"]
    pages = {(sha, p): [w for line in lines(sha, p) for w in line] for p in (4, 5, 6)}
    cut = evidence_cut.checked(units, pages)
    checked = {u.unit_id: u for u in cut}
    candidate = checked[by_id[source]["unit_id"]]
    existing = checked[by_id[target]["unit_id"]]
    assert not candidate.problems and not existing.problems
    cell = offered[0]["cell"]
    own = approval_sheet.bridges(candidate, position, cut, records, cell)
    assert [b["kind"] for b in own] == (["c"] if source == "Z04" else ["c", "d"])
    actual = approval_sheet._options(position, approval_sheet.bridges(existing, position, cut, records, cell))
    assert [b["option"] for b in actual] == expected
    assert actual == offered
    assert by_id[target]["checksum"] == checksum


def test_the_filled_sheet_is_read_without_a_rejected_block() -> None:
    assert INPUTS["comparison_key"] == STATE["comparison_key"]
    counts = {}
    for r in APPROVALS["rows"]:
        counts[r["status"]] = counts.get(r["status"], 0) + 1
    assert (APPROVALS["rejected"], counts) == ([], {"approved": 37, "nicht zeigen": 11, "blocked": 5})


@pytest.mark.parametrize("asked", list(OUTLINE), ids=["+".join(a) for a in OUTLINE])
def test_each_answer_shows_the_approved_sentences_under_their_roles_and_nothing_void(asked) -> None:
    built = ANSWERS[asked]
    shown = {b.position: outline(b.elements) for b in built.positions}
    if built.pair:
        shown["pair"] = outline(built.pair.elements)
    assert shown == OUTLINE[asked]
    assert "approval_void" not in built.model_dump_json()


# the three rows offered the role «Folge und weiteres Vorgehen» (approval_sheet.FOLLOW_UPS), each
# with a bridge its block offers: TEST ticks in memory, no decision of Erhan's
FOLLOW_UPS = {"Z03": "c-4700.00", "Z14": "a-4700.00", "Z24": "b-1368.00"}
# the six rows of section 2.4 that approval_sheet.SECTION_SENTENCES declares, all of 4700.00, with their pages
SIX = {"Z37": 4, "Z38": 4, "Z39": 4, "Z40": 5, "Z41": 5, "Z42": 5}
BLANK = evidence_fixtures.decided(approval_sheet.SHEET.read_text(encoding="utf-8"), dict.fromkeys((*FOLLOW_UPS, *SIX), ()))


def with_follow_ups(*row_ids: str) -> dict:
    """The approvals of the shipped sheet, the three rows open but for these, approved as ``folge``, and
    the six of section 2.4 open."""
    ticks = {z: (f"bruecke.{FOLLOW_UPS[z]}", "rolle.folge", "satz") for z in row_ids}
    return approval_sheet.read(evidence_fixtures.decided(BLANK, ticks), STATE)


def elements_of(built: ea.EvidenceAnswer) -> dict[str, list[dict]]:
    """Per block its elements without the case of the check, which counts the open rows."""
    blocks = {b.position: b for b in built.positions} | ({"pair": built.pair} if built.pair else {})
    return {
        name: [e.model_dump(exclude={"check", "check_text"} if e.kind == "notice" else None) for e in block.elements]
        for name, block in blocks.items()
    }


@pytest.mark.parametrize("asked", list(OUTLINE), ids=["+".join(a) for a in OUTLINE])
def test_before_the_ticks_none_of_the_three_sentences_stands_under_its_position(asked) -> None:
    undecided = with_follow_ups()
    status = {r["row_id"]: r["status"] for r in undecided["rows"]}
    assert (undecided["rejected"], {status[z] for z in FOLLOW_UPS}) == ([], {"undecided"})
    built = answer(list(asked), undecided)
    assert not {row_of(c) for c in cards(built)} & set(FOLLOW_UPS)
    assert all(c.role != "folge" for c in cards(built))
    position = {r["row_id"]: r["target"][0] for r in STATE["rows"]}
    for block in built.positions:
        shown = [e.text for e in block.elements if e.kind == "commentary"]
        assert not [z for z in FOLLOW_UPS if position[z] == block.position and STORED[z] in shown]
    assert "approval_void" not in built.model_dump_json()


@pytest.mark.parametrize("approved", [("Z03",), ("Z14",), ("Z24",), ("Z03", "Z14", "Z24")], ids="+".join)
def test_an_approved_follow_up_is_the_only_thing_its_answers_gain(approved) -> None:
    undecided, granted = with_follow_ups(), with_follow_ups(*approved)
    assert granted["rejected"] == []
    position = {r["row_id"]: r["target"][0] for r in STATE["rows"]}
    for asked in OUTLINE:
        before, after = elements_of(answer(list(asked), undecided)), elements_of(answer(list(asked), granted))
        for name, elements in after.items():
            gained = [e for e in elements if e not in before[name]]
            assert [e for e in elements if e not in gained] == before[name]  # nothing lost, nothing moved
            expected = [z for z in approved if position[z] == name]
            assert [(e["role"], e["approval"].split(":")[1], e["text"]) for e in gained] == [
                ("folge", z, STORED[z]) for z in expected
            ]
            for card, z in zip(gained, expected, strict=True):
                assert card["role_heading"] == "Folge und weiteres Vorgehen laut Kommentar"
                assert [b["kind"] for b in card["bridges"]] == [FOLLOW_UPS[z][0]]
                assert [(s["kind"], s["page"], s["find"]) for s in card["sources"]] == [
                    ("commentary_pdf", {"Z03": 4, "Z14": 6, "Z24": 7}[z], [STORED[z]])
                ]
                assert [c["field"] for c in card["changes"]] == ["tax_points"]
            roles = [e.get("role") or e.get("code") or e["kind"] for e in elements]
            if expected:  # after the entry into force, before the history
                at = roles.index("folge")
                assert roles[at - 1] == "inkrafttreten" and roles[at + len(expected)] == "vorgeschichte"


# the six rows with TEST ticks in memory, no decision of Erhan's
ROLE_BOXES = {"grund": "grund", "inkrafttreten": "inkrafttreten-taxpunkte", "folge": "folge", "vorgeschichte": "vorgeschichte"}
SIX_OPEN = evidence_fixtures.decided(approval_sheet.SHEET.read_text(encoding="utf-8"), dict.fromkeys(SIX, ()))
OFFERED = {r["row_id"]: r["bridges"]["4700.00"] for r in STATE["rows"] if r["row_id"] in SIX}
# where a line of the page ends, the stored passage lost the hyphen; the answer prints it
PRINTED = {"Z40": ("Vitamin-DAnalysen", "Vitamin-D-Analysen"), "Z21": ("NeugeborenenScreening", "Neugeborenen-Screening")}


def with_the_six(ticks: dict[str, tuple[str, str]]) -> dict:
    """The approvals of the shipped sheet, the six rows open but for these: row to role and bridge."""
    boxes = {
        z: (f"bruecke.{bridge}", f"rolle.{ROLE_BOXES[role]}", "satz", "brueckensatz") for z, (role, bridge) in ticks.items()
    }
    return approval_sheet.read(evidence_fixtures.decided(SIX_OPEN, boxes), STATE)


def as_printed(z: str) -> str:
    stored, printed = PRINTED.get(z, ("", ""))
    assert stored in STORED[z]
    return STORED[z].replace(stored, printed) if stored else STORED[z]


def stored_parts(segments: list[dict]) -> list[str]:
    return [INPUTS["records"][s["passage_id"]]["text"][s["start"] : s["end"]] for s in segments]


def beside(bridge: dict) -> str:
    """The text of an offered bridge b, d or e (its heading or its neighbour) as the page prints it."""
    text = " ".join(stored_parts(bridge["segments"]))
    for stored, printed in PRINTED.values():
        text = text.replace(stored, printed)
    return text


@pytest.mark.parametrize("asked", list(OUTLINE), ids=["+".join(a) for a in OUTLINE])
def test_before_the_ticks_none_of_the_six_sentences_of_section_2_4_is_in_any_answer(asked) -> None:
    undecided = with_the_six({})
    assert undecided["rejected"] == []
    assert {r["status"] for r in undecided["rows"] if r["row_id"] in SIX} == {"undecided"}
    text = answer(list(asked), undecided).model_dump_json()
    for z in SIX:
        assert STORED[z] not in text and as_printed(z) not in text and f":{z}\"" not in text
    assert "approval_void" not in text


@pytest.mark.parametrize("z", list(SIX))
def test_an_approved_sentence_of_the_six_is_the_only_gain_under_the_ticked_role_and_bridge(z) -> None:
    undecided = with_the_six({})
    before = {asked: elements_of(answer(list(asked), undecided)) for asked in OUTLINE}
    for role in ROLE_BOXES:
        for bridge in OFFERED[z]:
            granted = with_the_six({z: (role, bridge["option"])})
            assert granted["rejected"] == []
            for asked in OUTLINE:
                for name, elements in elements_of(answer(list(asked), granted)).items():
                    gained = [e for e in elements if e not in before[asked][name]]
                    assert [e for e in elements if e not in gained] == before[asked][name]  # nothing lost, nothing moved
                    assert len(gained) == (name == "4700.00")  # not under 1368.00, not for the pair
                    for card in gained:
                        assert (card["role"], card["role_heading"]) == (role, ea.ROLE_HEADINGS[role])
                        assert (card["positions"], card["text"]) == (["4700.00"], as_printed(z))
                        assert card["approval"] == f"{STATE['sheet']}:{z}"
                        (shown,) = card["bridges"]
                        assert (shown["kind"], shown["position"], shown["text"]) == (bridge["kind"], "4700.00", beside(bridge))
                        assert [(s["kind"], s["page"], s["find"]) for s in card["sources"]] == [
                            ("commentary_pdf", SIX[z], [STORED[z]])
                        ]


def test_the_six_stand_within_each_role_in_the_order_of_the_commentary() -> None:
    # 4700.00's reading order: Z37, Z38, Z01, Z39, Z02, Z03 on p. 4, Z04, Z40, Z41, Z05, Z42 on p. 5, then p. 6
    lines_ = [line.split() for line in OUTLINE[("4700.00",)]["4700.00"][1:]]
    today = {role: [z for r, z in lines_ if r == role and z not in SIX] for role in ROLE_BOXES}  # the others' rows
    expected = {
        "grund": ["Z37", "Z38", "Z39", "Z02", "Z04", "Z40", "Z41", "Z42"],
        "inkrafttreten": ["Z37", "Z38", "Z39", "Z40", "Z41", "Z05", "Z42"],
        "folge": ["Z37", "Z38", "Z39", "Z03", "Z40", "Z41", "Z42", "Z14"],
        "vorgeschichte": ["Z37", "Z38", "Z01", "Z39", "Z40", "Z41", "Z42", "Z09", "Z10"],
    }
    for role, order in expected.items():
        built = answer(["4700.00"], with_the_six({z: (role, OFFERED[z][0]["option"]) for z in SIX}))
        shown = {r: [row_of(c) for c in cards(built) if c.role == r] for r in ROLE_BOXES}
        assert shown == {**today, role: order}
        assert [z for z in order if z not in SIX] == today[role]


# the eleven rows of section 2.5 that SECTION_SENTENCES declares for 1368.00, all on p. 6. Z46, Z49 and Z53 have the
# text of a 4700.00 row
ELEVEN = [f"Z{n}" for n in range(43, 54)]
ELEVEN_OPEN = evidence_fixtures.decided(approval_sheet.SHEET.read_text(encoding="utf-8"), dict.fromkeys(ELEVEN, ()))
OFFERED_1368 = {r["row_id"]: r["bridges"]["1368.00"] for r in STATE["rows"] if r["row_id"] in ELEVEN}


def with_the_eleven(ticks: dict[str, tuple[str, str]]) -> dict:
    """The approvals of the shipped sheet, the eleven rows open but for these (TEST ticks): row to role and bridge."""
    boxes = {
        z: (f"bruecke.{bridge}", f"rolle.{ROLE_BOXES[role]}", "satz", *(["brueckensatz"] if bridge.startswith("d-") else []))
        for z, (role, bridge) in ticks.items()
    }
    return approval_sheet.read(evidence_fixtures.decided(ELEVEN_OPEN, boxes), STATE)


@pytest.mark.parametrize("asked", list(OUTLINE), ids=["+".join(a) for a in OUTLINE])
def test_before_the_ticks_none_of_the_eleven_rows_of_section_2_5_brings_a_sentence_into_an_answer(asked) -> None:
    undecided = with_the_eleven({})
    assert undecided["rejected"] == []
    assert {r["status"] for r in undecided["rows"] if r["row_id"] in ELEVEN} == {"undecided"}
    built = answer(list(asked), undecided)
    blocks = [*((b.position, b) for b in built.positions), *([("pair", built.pair)] if built.pair else [])]
    for name, block in blocks:
        shown = {row_of(e): e.text for e in block.elements if e.kind == "commentary"}
        assert not set(shown) & set(ELEVEN)
        # a text of two positions stands only where the other position's own row is approved
        assert {z for z in ELEVEN if STORED[z] in shown.values()} == ({"Z46"} if name == "4700.00" else set())
        assert name != "4700.00" or shown["Z10"] == STORED["Z46"]
    assert "approval_void" not in built.model_dump_json()
    # nothing else moved: with Z18 as it was, the answer is that of the 42 rows, the sheet's name apart
    then = json.loads(OF_23_DECEMBER.read_text(encoding="utf-8"))
    as_it_was = approval_sheet.read(evidence_fixtures.decided(ELEVEN_OPEN, {"Z18": ("rolle.nicht-zeigen",)}), STATE)

    def elements(approvals: dict) -> str:
        return json.dumps(elements_of(answer(list(asked), approvals)), ensure_ascii=False).replace(approvals["sheet"], "")

    assert elements(as_it_was) == elements(then)


@pytest.mark.parametrize("z", ELEVEN)
def test_an_approved_sentence_of_the_eleven_is_the_only_gain_and_only_under_1368_00(z) -> None:
    undecided = with_the_eleven({})
    before = {asked: elements_of(answer(list(asked), undecided)) for asked in OUTLINE}
    for role in ROLE_BOXES:
        for bridge in OFFERED_1368[z]:
            granted = with_the_eleven({z: (role, bridge["option"])})
            assert granted["rejected"] == []
            for asked in OUTLINE:
                for name, elements in elements_of(answer(list(asked), granted)).items():
                    gained = [e for e in elements if e not in before[asked][name]]
                    assert [e for e in elements if e not in gained] == before[asked][name]  # nothing lost, nothing moved
                    assert len(gained) == (name == "1368.00")  # not under 4700.00, not for the pair
                    for card in gained:
                        assert (card["role"], card["role_heading"]) == (role, ea.ROLE_HEADINGS[role])
                        assert (card["positions"], card["text"]) == (["1368.00"], STORED[z])
                        assert card["approval"] == f"{STATE['sheet']}:{z}"
                        (shown,) = card["bridges"]
                        assert (shown["kind"], shown["position"], shown["text"]) == (bridge["kind"], "1368.00", beside(bridge))
                        assert shown["sources"][0]["find"] == stored_parts(bridge["segments"])[:1]  # searched as stored
                        assert [(s["kind"], s["page"], s["find"]) for s in card["sources"]] == [("commentary_pdf", 6, [STORED[z]])]


def test_the_eleven_stand_within_each_role_in_the_order_of_the_commentary() -> None:
    # section 2.5 as the commentary prints it, by the rows of 1368.00
    reading = ["Z43", "Z44", "Z45", "Z17", "Z18", "Z19", "Z20", "Z46", "Z21", "Z47", "Z48", "Z49", "Z50", "Z51", "Z52", "Z53",
               "Z22", "Z23", "Z24", "Z25"]
    text = " ".join(r["text"] for r in sorted(
        (r for r in INPUTS["records"].values() if r["section"] == "2.5"), key=lambda r: (r["page"], ea._order(r["passage_id"]))
    ))
    places = [text.index(STORED[z][:60]) for z in reading]
    assert places == sorted(places)
    lines_ = [line.split() for line in OUTLINE[("1368.00",)]["1368.00"][1:]]
    today = {role: [z for r, z in lines_ if r == role and z not in ELEVEN] for role in ROLE_BOXES}
    for role in ROLE_BOXES:
        built = answer(["1368.00"], with_the_eleven({z: (role, OFFERED_1368[z][-1]["option"]) for z in ELEVEN}))
        shown = {r: [row_of(c) for c in cards(built) if c.role == r] for r in ROLE_BOXES}
        here = [z for z in reading if z in ELEVEN or z in today[role]]
        # the reasons begin with the sentence that names the asked position's own step
        if role == "grund":
            here = here[here.index("Z22"):] + here[:here.index("Z22")]
        assert shown == {**today, role: here}


def test_a_repeated_in_force_sentence_is_bound_to_its_own_section() -> None:
    # the same sentence stands on p. 4 at the end of 2.2 and again in 2.3 (and on p. 3 in 2.1)
    copies = sorted((r["page"], r["section"]) for r in INPUTS["records"].values() if IN_FORCE in r["text"])
    assert copies == [(3, "2.1"), (4, "2.2"), (4, "2.3")]
    for position, row_id in (("1012.00", "Z27"), ("1745.00", "Z29")):
        (card,) = [c for c in cards(ANSWERS[(position,)]) if c.role == "inkrafttreten"]
        assert (row_of(card), card.text) == (row_id, IN_FORCE)
        assert [(s.page, s.section, s.occurrence) for s in card.segments] == [(4, "2.2", 0)]
        assert [(s.page, s.find, s.occurrence) for s in card.sources] == [(4, [IN_FORCE], 0)]
        (bridge,) = card.bridges
        assert bridge.kind == "b" and bridge.text.startswith("2.2 ") and position in bridge.text
    # the approval moved to the 2.3 copy (its own span, hash and occurrence) no longer holds
    moved = copy.deepcopy(APPROVALS)
    row = next(r for r in moved["rows"] if r["row_id"] == "Z27")
    pid = "2026-07-01/p4/s2.3/2"
    start = INPUTS["records"][pid]["text"].index(IN_FORCE)
    row["segments"] = [{**row["segments"][0], "passage_id": pid, "section": "2.3", "start": start,
                        "end": start + len(IN_FORCE), "occurrence": 1}]
    (block,) = answer(["1012.00"], moved).positions
    assert [e.code for e in block.elements if e.kind == "notice"] == ["no_in_force", "no_history", "approval_void"]


def test_the_reference_document_s_version_date_is_no_in_force_date() -> None:
    # T18 names the reference document's version (valid since 01.02.2026); T19 the entry into
    # force of the list change (1 July 2026)
    for position in ("1012.00", "1745.00"):
        by_role = {c.role: c.text for c in cards(ANSWERS[(position,)])}
        assert "01.02.2026" in by_role["grund"] and "Juli" not in by_role["grund"]
        assert by_role["inkrafttreten"] == IN_FORCE
    for built in ANSWERS.values():
        for card in cards(built):
            if card.role == "inkrafttreten":
                assert "01.02.2026" not in card.text and "Februar" not in card.text
            if TEXT_OF[row_of(card)] == "T18":
                assert card.role in ("grund", "zusammenhang")


def test_a_recommendation_or_an_application_is_history_and_the_decision_the_reason() -> None:
    built = ANSWERS[("1368.00", "4700.00")]
    roles: dict[str, set[str]] = {}
    for card in cards(built):
        roles.setdefault(TEXT_OF[row_of(card)], set()).add(card.role)
    assert roles["T01"] == roles["T10"] == {"vorgeschichte"}  # the round table's recommendation
    assert roles["T02"] == roles["T13"] == {"grund"}  # the EDI's decision, in section 2.4 and in 2.5
    assert roles["T06"] == roles["T11"] == {"vorgeschichte"}  # the laboratory's applications
    # the decided compensation: the reason of 1368.00, for 4700.00 a consequence of its cut
    assert roles["T14"] == {"grund", "zusammenhang", "folge"}
    assert roles["T03"] == roles["T17"] == {"folge"}
    by_position = {b.position: b for b in built.positions}
    grund_4700 = [e for e in by_position["4700.00"].elements if e.kind == "commentary" and e.role == "grund"]
    assert [row_of(c) for c in grund_4700] == ["Z37", "Z38", "Z02", "Z04"]
    for card in cards(built):
        if row_of(card) in {"Z04", "Z10"}:
            (bridge,) = card.bridges
            assert bridge.kind == "c"
            assert bridge.sources[0].cells == ["B1007", "D1007"]
    grund_1368 = [e for e in by_position["1368.00"].elements if e.kind == "commentary" and e.role == "grund"]
    assert [TEXT_OF[row_of(c)] for c in grund_1368] == ["T14", "T15", "T13"]


def test_official_spellings_stay_as_each_source_prints_them() -> None:
    built = ANSWERS[("1012.00",)]
    (grund,) = [c for c in cards(built) if c.role == "grund"]
    assert "SVMT" in grund.text and "SVTM" not in grund.text  # the commentary's spelling
    (text,) = [e for e in built.positions[0].elements if e.kind == "text"]
    assert "SVTM" in text.to_text and "SVMT" not in text.to_text  # the workbook's
    assert "SVTM" in text.from_text and "SVMT" not in text.from_text


def test_t11_shows_its_printed_hyphen_and_no_other_sentence_changes() -> None:
    seen = {}
    for built in ANSWERS.values():
        for card in cards(built):
            seen[row_of(card)] = card.text
    assert "NeugeborenenScreening" in STORED["Z21"]  # the stored passage lost the hyphen
    assert seen["Z21"] == STORED["Z21"].replace("NeugeborenenScreening", "Neugeborenen-Screening")
    assert {row_id: text for row_id, text in seen.items() if text != STORED[row_id]} == {"Z21": seen["Z21"]}
    assert len(seen) == 37


def test_a_bridge_prints_its_neighbour_and_its_heading_as_the_original_and_searches_the_stored_text() -> None:
    # Erhan's finding of 23 December 2026: the neighbour of Z46 read «NeugeborenenScreening»
    approved = {r["row_id"]: r for r in APPROVALS["rows"] if r["status"] == "approved"}
    other_than_stored = set()
    for asked, built in ANSWERS.items():
        for card in cards(built):
            for shown, bound in zip(card.bridges, sorted(approved[row_of(card)]["bridges"], key=lambda b: b["position"]), strict=True):
                assert (shown.kind, shown.position) == (bound["kind"], bound["position"])
                if bound["kind"] not in "bde":
                    continue
                assert shown.text == beside(bound), (asked, row_of(card))
                stored = stored_parts(bound["segments"])
                if shown.text != " ".join(stored):
                    other_than_stored.add(row_of(card))
                # each place is still found by the stored text, the heading's of bridge e included
                find = [[t] for t in (*stored, *stored_parts(bound.get("heading") or []))]
                assert [s.find for s in shown.sources if s.kind == "commentary_pdf"] == find
        text = json.dumps([[c.text, *[(b.label, b.text) for b in c.bridges]] for c in cards(built)], ensure_ascii=False)
        assert "NeugeborenenScreening" not in text
    assert other_than_stored == {"Z46"}  # one text over all six answers


def test_the_three_sentences_of_22_december_stand_as_erhan_approved_them() -> None:
    # his ticks of 22 December 2026: the bridge, the role, the place of each source
    expected = {
        "Z03": ("4700.00", 4, "c", "maximale Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag"),
        "Z14": ("4700.00", 6, "a", "der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht wird"),
        "Z24": ("1368.00", 7, "a", "bleibt bis 30. Juni 2028 in Evaluation"),
    }
    for asked, built in ANSWERS.items():
        blocks = {b.position: [e for e in b.elements if e.kind == "commentary" and e.role == "folge"] for b in built.positions}
        blocks = {p: [c for c in cs if row_of(c) not in SIX] for p, cs in blocks.items()}  # approved a day later
        assert {row_of(c) for cs in blocks.values() for c in cs} == {z for z, (p, *_) in expected.items() if p in asked}
        assert not built.pair or all(e.kind != "commentary" or e.role != "folge" for e in built.pair.elements)
        for position, shown in blocks.items():
            for card in shown:
                target, page, bridge, part = expected[row_of(card)]
                assert (target, card.role_heading) == (position, "Folge und weiteres Vorgehen laut Kommentar")
                assert part in card.text and card.text == STORED[row_of(card)]
                assert [(b.kind, b.position) for b in card.bridges] == [(bridge, position)]
                assert [(s.kind, s.page, s.find) for s in card.sources] == [("commentary_pdf", page, [card.text])]
    # BAG names no date for the recalculation: the answer states only the end of the evaluation
    (card,) = [c for c in cards(ANSWERS[("1368.00",)]) if c.role == "folge"]
    assert re.findall(r"\d{1,2}\. \w+ \d{4}", card.text) == ["30. Juni 2028"]


def test_the_sentences_of_section_2_4_stand_as_erhan_decided_them_on_23_december() -> None:
    # his ticks: the role, and the sentence that shows the link (bridge d beside it, e in its section)
    expected = {
        "Z37": ("grund", 4, "e", "Z01", "auf die Bezahlung von «fees for service» durch Laboratorien an Ärzte und Ärztinnen"),
        "Z38": ("grund", 4, "d", "Z01", "potenzielle Fehlanreize"),
        "Z39": ("vorgeschichte", 4, "d", "Z01", "rund CHF 85 Millionen"),
        "Z41": ("folge", 5, "e", "Z02", "in Zukunft ebenfalls monitorisiert"),
        "Z42": ("folge", 5, "e", "Z02", "Projekt transAL-2"),
    }
    for asked, built in ANSWERS.items():
        shown = {(name, row_of(e)): e for name, block in [*((b.position, b) for b in built.positions), ("pair", built.pair)]
                 if block for e in block.elements if e.kind == "commentary" and row_of(e) in SIX}
        assert set(shown) == ({("4700.00", z) for z in expected} if "4700.00" in asked else set())
        for (_, z), card in shown.items():
            role, page, kind, beside, part = expected[z]
            assert (card.role, card.positions) == (role, ["4700.00"]) and part in card.text and card.text == STORED[z]
            assert [(b.kind, b.position, b.text) for b in card.bridges] == [(kind, "4700.00", STORED[beside])]
            assert [(s.kind, s.page, s.find) for s in card.sources] == [("commentary_pdf", page, [card.text])]
        text = built.model_dump_json()
        assert STORED["Z40"] not in text and as_printed("Z40") not in text  # «nicht zeigen»


def test_the_sentences_of_section_2_5_stand_as_erhan_decided_them_on_23_december() -> None:
    title = next(b["segments"][0] for b in OFFERED_1368["Z49"] if b["kind"] == "b")
    heading = INPUTS["records"][title["passage_id"]]["text"][title["start"] : title["end"]]
    assert heading.startswith("2.5 Position 1368.00 «")
    # his ticks, all «Vorgeschichte» but for Z53: the title of the section shows the link, for Z46 the sentence
    # right after it. Z48 and Z53 as he decided them again later that day
    grund = {"Z53"}
    expected = {
        "Z18": ("b", heading, "einzig im Neugeborenen-Screening Labor angeboten"),
        "Z46": ("d", as_printed("Z21"), "hat empfohlen, die Auftragstaxe um CHF 10.- zu reduzieren"),
        "Z48": ("b", heading, "Nicht alle geforderten Tariferhöhungen sind nachvollziehbar und plausibel."),
        "Z49": ("b", heading, "scheint plausibel, jedoch nicht quantifizierbar"),
        "Z50": ("b", heading, "einen hohen Anteil an Papierrechnungen"),
        "Z51": ("b", heading, "2024 bei rund 78'000 Lebendgeburten"),
        "Z52": ("b", heading, "Mit sinkenden Geburtenzahlen steigen die Kosten pro Analyse"),
        "Z53": ("b", heading, "hat das EDI entschieden, den Tarif der Auftragstaxe um 5 TP"),
    }
    withheld = [z for z in ELEVEN if z not in expected]
    assert withheld == ["Z43", "Z44", "Z45", "Z47"]  # «nicht zeigen»
    for asked, built in ANSWERS.items():
        blocks = {b.position: b for b in built.positions} | ({"pair": built.pair} if built.pair else {})
        for name, block in blocks.items():
            shown = {row_of(e): e for e in block.elements if e.kind == "commentary"}
            assert {z for z in shown if z in (*expected, *ELEVEN)} == (set(expected) if name == "1368.00" else set())
            texts = {e.text for e in shown.values()}
            assert not [z for z in withheld if STORED[z] in texts]
            if name == "4700.00":  # its rows with two of these texts are «nicht zeigen» since 20 December
                assert STORED["Z12"] not in texts and STORED["Z13"] not in texts and shown["Z10"].text == STORED["Z46"]
            if name != "1368.00":
                continue
            for z, (kind, bridge, part) in expected.items():
                card = shown[z]
                role = "grund" if z in grund else "vorgeschichte"
                assert (card.role, card.positions, card.text) == (role, ["1368.00"], STORED[z]) and part in card.text
                assert card.role_heading == {
                    "grund": "Grund der Änderung", "vorgeschichte": "Vorgeschichte laut Kommentar, kein aktueller Entscheid"
                }[role]
                assert [(b.kind, b.position, b.text) for b in card.bridges] == [(kind, "1368.00", bridge)]
                assert [(s.kind, s.page, s.find) for s in card.sources] == [("commentary_pdf", 6, [card.text])]
                assert [(s.kind, s.page) for s in card.bridges[0].sources] == [("commentary_pdf", 6)]


def test_the_entry_into_force_of_section_2_4_stands_under_4700_00_with_its_section_bridge() -> None:
    # Z05, page 5: the sentence says «Diese Änderungen»; section 2.4's title names no position, and
    # the bridge Erhan confirmed is T02 of the same section (page 4), naming the Auftragstaxe
    for asked in (("4700.00",), ("1368.00", "4700.00")):
        block = next(b for b in ANSWERS[asked].positions if b.position == "4700.00")
        (card,) = [e for e in block.elements if e.kind == "commentary" and e.role == "inkrafttreten"]
        assert (row_of(card), card.text) == ("Z05", STORED["Z05"])
        assert card.text.endswith("treten per 1. Juli 2026 in Kraft.")
        assert [(s.page, s.section) for s in card.segments] == [(5, "2.4")]
        assert [c.field for c in card.changes] == ["tax_points"]
        (bridge,) = card.bridges
        assert (bridge.kind, bridge.text) == ("e", STORED["Z02"])
        assert "«Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung»" in bridge.label
        assert "nicht, dass der Satz allein von dieser Position spricht" in bridge.label
        # the bridge sentence and the section's title on page 4, then the workbook row of 4700.00
        assert [(s.kind, s.page, s.cells) for s in bridge.sources] == [
            ("commentary_pdf", 4, []), ("commentary_pdf", 4, []), ("full_list_xlsx", None, ["B1007", "D1007"]),
        ]
        assert bridge.sources[1].find == ["2.4 Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung"]
    # the 2.5 sentences of the same kind stay blocked: their section's title names 1368.00
    blocked = {r["row_id"]: r["status"] for r in APPROVALS["rows"]}
    assert [blocked[z] for z in ("Z06", "Z07", "Z16", "Z30", "Z31")] == ["blocked"] * 5


# the state of the check per block, counted by hand from Erhan's decisions (approvals.json):
# found, shown, read and not shown, blocked by class; every other count is 0
CHECKS = {
    "4700.00": ("incomplete", {"found": 22, "shown": 13, "not_shown": 6, "no_link": 3}),
    "1368.00": ("complete", {"found": 20, "shown": 16, "not_shown": 4}),
    "1012.00": ("complete", {"found": 2, "shown": 2}),
    "1745.00": ("complete", {"found": 2, "shown": 2}),
    "pair-a": ("incomplete", {"found": 6, "shown": 3, "not_shown": 1, "no_link": 2}),
    "pair-b": ("complete", {"found": 1, "shown": 1}),
}


def check_of(block) -> tuple[str, dict]:
    return block.check.state, {k: v for k, v in block.check.counts.model_dump().items() if v}


def test_each_block_states_the_check_of_its_target_from_the_approvals_file() -> None:
    for asked, built in ANSWERS.items():
        for block in built.positions:
            assert check_of(block) == CHECKS[block.position], (asked, block.position)
        if built.pair:
            assert check_of(built.pair) == CHECKS["pair-a" if "4700.00" in asked else "pair-b"]
    # 1012.00: both sentences found were decided, none is history: the notice says complete
    (block,) = ANSWERS[("1012.00",)].positions
    (history,) = [e for e in block.elements if e.kind == "notice" and e.code == "no_history"]
    assert (history.check, history.check_text) == ("complete", ea.CHECK_STATES["complete"])


def test_before_z05_was_decided_the_entry_into_force_of_4700_00_read_as_incomplete() -> None:
    # In block1-edc1f020a919, Z05 lacked a link and Z04 and Z10 failed the page check.
    # That file predates the list of targets. A target with rows was searched. The other rows are
    # those of 21 December 2026, before three of them were opened again.
    before = json.loads(OF_21_DECEMBER.read_text(encoding="utf-8"))
    before.pop("targets")
    reasons = {
        "Z04": "Seitenprüfung: die Wörter von S. 5 ergeben den Text nicht genau",
        "Z05": "Keine Brücke zu 4700.00: weder Nummer, Titel, Bezeichnung noch Nachbarsatz",
        "Z10": "Seitenprüfung: die Wörter von S. 6 ergeben den Text nicht genau",
    }
    for row in before["rows"]:
        if row["row_id"] in reasons:
            for key in ("role", "changes", "segments", "bridges"):
                row.pop(key)
            row.update(status="blocked", reason=reasons[row["row_id"]])
    (block,) = answer(["4700.00"], before).positions
    assert check_of(block) == ("incomplete", {"found": 16, "shown": 3, "not_shown": 7, "no_link": 4, "page_check": 2})
    (in_force,) = [e for e in block.elements if e.kind == "notice" and e.code == "no_in_force"]
    assert in_force.check == "incomplete"


def test_the_sheet_s_own_problem_texts_fall_into_their_classes() -> None:
    classes = {r["row_id"]: ea._blocked_class(r["reason"]) for r in APPROVALS["rows"] if r["status"] == "blocked"}
    assert classes == {z: "no_link" for z in ("Z06", "Z07", "Z16", "Z30", "Z31")}


def test_the_check_names_no_sentence_page_or_row_that_is_not_approved() -> None:
    for built in ANSWERS.values():
        for block in [*built.positions, *([built.pair] if built.pair else [])]:
            dumped = block.check.model_dump()
            assert set(dumped) == {"state", "text", "counts"} and dumped["text"] == ea.CHECK_STATES[dumped["state"]]
            assert all(isinstance(v, int) for v in dumped["counts"].values())


@pytest.mark.parametrize(("position", "cell"), [("1012.00", "J8"), ("1745.00", "J526")])
def test_the_text_card_names_the_one_date_that_changed_in_the_long_remark(position, cell) -> None:
    (text,) = [e for e in ANSWERS[(position,)].positions[0].elements if e.kind == "text"]
    assert (text.from_cell, text.to_cell) == (cell, cell)
    assert (text.difference.state, text.difference.label) == ("runs", "berechnet")
    assert [(r.before, r.after) for r in text.difference.runs] == [("01.02.2022", "01.02.2026")]
    # both wordings stay printed whole, as the hash-checked cells hold them
    held = {sha: rows(sha, position)["Bemerkungen"][1] for sha in {s.document_sha256 for s in text.sources if s.cells}}
    assert sorted(held.values()) == sorted([text.from_text, text.to_text])


@pytest.mark.parametrize("position", approval_sheet.SINGLES)
def test_the_sheet_s_cards_are_the_ones_its_state_holds_without_the_computed_difference(position) -> None:
    # the filled sheet keeps its version: the answer's text difference is no input of a decision
    assert approval_sheet._cards(INPUTS["briefs"][position], rows) == STATE["cards"][position]


@pytest.mark.parametrize(("position", "page", "tax_points"), [("1012.00", 5, "15.4"), ("1745.00", 19, "6.5")])
def test_the_text_cards_name_the_amendment_page_of_their_position(position, page, tax_points) -> None:
    (text,) = [e for e in ANSWERS[(position,)].positions[0].elements if e.kind == "text"]
    amendment, *workbooks = text.sources
    assert (amendment.kind, amendment.page, amendment.mode, amendment.find) == (
        "amendment_pdf", page, "row", [position, tax_points],
    )
    assert [s.kind for s in workbooks] == ["full_list_xlsx", "full_list_xlsx"]



@pytest.mark.parametrize(
    ("position", "chips"),
    [
        ("4700.00", [("2026-01-01", 1, "21a2e84466c2", "21.6"), ("2026-07-01", 2, "45897b85bed5", "16.6")]),
        ("1368.00", [("2026-01-01", 1, "2a6476e500a9", "59.4"), ("2026-07-01", 2, "3a30f1eb687f", "64.4")]),
        ("1012.00", [("2026-01-01", 1, "2777db5c6091", "15.4"), ("2026-07-01", 2, "89fb3a6027af", "15.4")]),
        ("1745.00", [("2026-01-01", 1, "b68ca66c0d0f", "6.5"), ("2026-07-01", 2, "8ac0f90eede8", "6.5")]),
    ],
)
def test_each_value_card_names_the_frozen_records_whose_tax_points_it_shows(position, chips) -> None:
    (value,) = [e for e in ANSWERS[(position,)].positions[0].elements if e.kind == "value"]
    shown = [(f.edition, f.version, f.record_hash[:12]) for f in value.frozen]
    assert shown == [chip[:3] for chip in chips]
    assert (value.from_value, value.to_value) == (chips[0][3], chips[1][3])

def test_the_recorded_inputs_are_the_sheet_s_own() -> None:
    # every approved segment and bridge segment still holds on the recorded passages
    for row in APPROVALS["rows"]:
        if row["status"] != "approved":
            continue
        text = " ".join(INPUTS["records"][s["passage_id"]]["text"][s["start"] : s["end"]] for s in row["segments"])
        assert hashlib.sha256(text.encode("utf-8")).hexdigest() == row["text_sha256"], row["row_id"]


# what each answer says first, word by word, whether it says "berechnet", and the rows it rests on
STEP_1368 = "Ab dem 1. Juli 2026 steigt der Tarif um 5.0 Taxpunkte, von 59.4 auf 64.4."
STEP_4700 = "Ab dem 1. Juli 2026 sinkt der Tarif um 5.0 Taxpunkte, von 21.6 auf 16.6."
OFFSET = "Die Erhöhung gleicht die tiefere Auftragstaxe aus."
OFFSET_ALONE = "Die Erhöhung gleicht die tiefere Auftragstaxe aus (Position 4700.00, von 21.6 auf 16.6 Taxpunkte)."
TOTAL = (
    "Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF 81 pro Analyse: "
    "vorher 59.4 + 21.6, neu 64.4 + 16.6 Taxpunkte."
)
EVALUATION = "Der Tarif bleibt bis 30. Juni 2028 in Evaluation und muss im Rahmen der Tarifrevision transAL-2 neu berechnet werden."
KEPT_1012, KEPT_1745 = "Der Tarif bleibt bei 15.4 Taxpunkten.", "Der Tarif bleibt bei 6.5 Taxpunkten."
DOCUMENT = "Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Bemerkungen»: «01.02.2022» wird durch «01.02.2026» ersetzt."
YES, NO = "berechnet", None
FIRST = {
    ("1368.00", "4700.00"): [(STEP_1368, YES, ["Z25"]), (STEP_4700, YES, ["Z05"]), (OFFSET, NO, ["Z34"]),
                             (TOTAL, YES, ["Z33", "Z34"]), (EVALUATION, NO, ["Z24"])],
    ("1012.00", "1745.00"): [(KEPT_1012, NO, []), (DOCUMENT, YES, ["Z27"]), (KEPT_1745, NO, []), (DOCUMENT, YES, ["Z29"])],
    ("4700.00",): [(STEP_4700, YES, ["Z05"])],
    ("1368.00",): [(STEP_1368, YES, ["Z25"]), (OFFSET_ALONE, NO, ["Z22"]), (TOTAL, YES, ["Z20", "Z22"]), (EVALUATION, NO, ["Z24"])],
    ("1012.00",): [(KEPT_1012, NO, []), (DOCUMENT, YES, ["Z27"])],
    ("1745.00",): [(KEPT_1745, NO, []), (DOCUMENT, YES, ["Z29"])],
}
NAMES = {
    "1368.00": "Neugeborenen-Screening",
    "4700.00": "Auftragstaxe",
    "1012.00": "ABO/RH1 (D)-Antigen, Kontrolle",
    "1745.00": "Verträglichkeitsprobe nach Type and Screen, ABO/ RH1 (D)-Antigenkontrolle des Erythozytenkonzentrats",
}


def first(built: ea.EvidenceAnswer) -> list[tuple[str, str | None, list[str]]]:
    return [(s.text, s.label, [a.split(":")[1] for a in s.approvals]) for s in built.overview.statements]


def said(built: ea.EvidenceAnswer) -> list[str]:
    return [s.text for s in built.overview.statements]


@pytest.mark.parametrize("asked", FIRST, ids="+".join)
def test_each_answer_says_first_what_changed_with_its_evidence(asked) -> None:
    built = ANSWERS[asked]
    assert first(built) == FIRST[asked]
    assert {n.position: n.text for n in built.overview.names} == {p: NAMES[p] for p in asked}
    assert [n.sources[0].cells for n in built.overview.names] == [
        [rows(n.sources[0].document_sha256, n.position)["Bezeichnung"][0]] for n in built.overview.names
    ]
    sources = {c.approval: c.sources for c in cards(built)}
    for s in built.overview.statements:
        # every sentence it rests on with its place in the commentary, then the originals of the change itself
        rests = [source for a in s.approvals for source in sources[a]]
        assert s.sources[: len(rests)] == rests and all(source.mode == "text" for source in rests)
        kinds = [source.kind for source in s.sources[len(rests):]]
        lists = ["full_list_pdf", "full_list_pdf"]
        step, wording = ["amendment_pdf", *lists], ["amendment_pdf", "full_list_xlsx", "full_list_xlsx"]
        assert kinds == {"value_changed": step, "value_unchanged": lists, "text_changed": wording}.get(
            s.form, step if s.text == OFFSET_ALONE else []
        )


def test_the_values_of_a_position_not_asked_name_their_frozen_records() -> None:
    frozen = {s.text: s.frozen for built in ANSWERS.values() for s in built.overview.statements}
    assert {text for text, records in frozen.items() if records} == {OFFSET_ALONE}
    assert frozen[OFFSET_ALONE] == ANSWERS[("4700.00",)].positions[0].elements[0].frozen
    assert [r.edition for r in frozen[OFFSET_ALONE]] == [INPUTS["from_edition"], INPUTS["to_edition"]]


@pytest.mark.parametrize("asked", [("1012.00", "1368.00"), ("1012.00", "4700.00")], ids="+".join)
def test_beside_another_position_no_offset_and_no_total_speaks_of_both(asked) -> None:
    text = said(answer(asked))
    assert KEPT_1012 in text and not [t for t in text if "gleicht" in t or "CHF" in t]


def test_the_reduced_position_asked_alone_speaks_of_no_offset_and_no_total() -> None:
    text = json.dumps(ANSWERS[("4700.00",)].model_dump(mode="json")["overview"], ensure_ascii=False)
    assert "gleicht" not in text and "CHF" not in text and "1368.00" not in text


def without(*row_ids: str) -> dict:
    return {**APPROVALS, "rows": [{**r, "status": "nicht zeigen"} if r["row_id"] in row_ids else r for r in APPROVALS["rows"]]}


PAIR_A = ("1368.00", "4700.00")
UNDATED_1368 = "Der Tarif steigt um 5.0 Taxpunkte, von 59.4 auf 64.4."


@pytest.mark.parametrize(
    "asked,gone,lost,gained",
    [
        (("1368.00",), ["Z25"], [STEP_1368], [UNDATED_1368]),  # no approved date: the step stays, without one
        (("1368.00",), ["Z20"], [TOTAL], []),  # no approved total: no CHF
        (("1368.00",), ["Z22"], [OFFSET_ALONE, TOTAL], []),  # no approved offset: neither it nor the total
        (("1368.00",), ["Z24"], [EVALUATION], []),
        # for the pair the same sentence is approved under each position as well: gone only without any of them
        (PAIR_A, ["Z25"], [STEP_1368], [UNDATED_1368]),
        (PAIR_A, ["Z33", "Z20", "Z09"], [TOTAL], []),
        (PAIR_A, ["Z34", "Z22", "Z14"], [OFFSET, TOTAL], []),
        (PAIR_A, ["Z24"], [EVALUATION], []),
        (("1012.00",), ["Z27"], [DOCUMENT], [DOCUMENT.replace("Ab dem 1. Juli 2026 ändert sich der Text", "Der Text ändert sich")]),
    ],
    ids=lambda v: "+".join(v) if v and all(len(x) < 8 for x in v) else "",
)
def test_a_statement_goes_with_the_sentence_it_rests_on_and_no_other_changes(asked, gone, lost, gained) -> None:
    before, after = first(ANSWERS[asked]), first(answer(asked, without(*gone)))
    assert [s[0] for s in before if s not in after] == lost
    assert [s[0] for s in after if s not in before] == gained
    assert [s for s in before if s in after] == [s for s in after if s in before]


def test_where_the_pair_s_own_sentence_is_gone_the_statement_names_the_one_that_is_shown() -> None:
    assert first(answer(PAIR_A, without("Z34")))[2:4] == [(OFFSET, NO, ["Z22"]), (TOTAL, YES, ["Z33", "Z22"])]


def spoiled(position: str, edition: str, value: str) -> dict:
    """The recorded brief with another official value of one edition, in its record and every source of it."""
    brief = copy.deepcopy(INPUTS["briefs"][position])
    (record,) = [r for r in brief["records"] if r["edition"] == edition]
    old, record["tax_points"] = record["tax_points"], value
    for held in (*brief["item"]["checks"], *brief["anchors"]):
        if held.get("stated"):
            held["stated"] = held["stated"].replace(old, value)
    for step in brief["item"]["tax_point_steps"]:
        step.update({k: value for k in ("from_value", "to_value") if step[k] == old})
    return brief


INSERTION = "Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen handelt, treten per 1. Juli 2026 in Kraft."


def dated(text: str) -> list[str]:
    """What 4700.00 alone says first when its approved sentence on the date (Z05) reads ``text``."""
    built = answer(["4700.00"])
    (block,) = built.positions
    assert [c for c in cards(built) if row_of(c) == "Z05" and c.text == INSERTION]
    block = block.model_copy(update={"elements": [
        e.model_copy(update={"text": text}) if e.kind == "commentary" and row_of(e) == "Z05" else e for e in block.elements
    ]})
    again = ea._overview(built.question, [block], None, INPUTS["briefs"], INPUTS["briefs"].get, rows)
    return [s.text for s in again.statements]


@pytest.mark.parametrize("text", [
    "Diese Änderungen, bei denen es sich um nicht vorgezogene Massnahmen handelt, treten per 1. Juli 2026 in Kraft.",
    INSERTION.replace("vorgezogene", "nicht vorgezogene"),
    INSERTION.replace("im Verhältnis zu transAL-2 vorgezogene Massnahmen", "Massnahmen unter Vorbehalt einer Einigung"),
])
def test_only_the_insertion_bag_prints_leaves_the_sentence_a_date(text) -> None:
    assert dated(text) == ["Der Tarif sinkt um 5.0 Taxpunkte, von 21.6 auf 16.6."]


def test_the_three_approved_wordings_each_give_their_date() -> None:
    approved = {STORED[r["row_id"]] for r in APPROVALS["rows"] if r.get("role") == "inkrafttreten"}
    assert approved == {INSERTION, IN_FORCE, "Diese Änderung tritt per 1. Juli 2026 in Kraft."}
    for text in approved:
        assert dated(text) == ["Ab dem 1. Juli 2026 sinkt der Tarif um 5.0 Taxpunkte, von 21.6 auf 16.6."]


@pytest.mark.parametrize("asked", [("1368.00",), PAIR_A], ids="+".join)
@pytest.mark.parametrize("position,edition,value", [
    ("1368.00", "from_edition", "59.5"), ("1368.00", "to_edition", "64.5"),
    ("4700.00", "from_edition", "21.7"), ("4700.00", "to_edition", "16.7"),
])
def test_neither_offset_nor_total_where_an_official_value_is_not_the_sentence_s(asked, position, edition, value, monkeypatch) -> None:
    brief = spoiled(position, INPUTS[edition], value)
    card = ea.value_card(brief, INPUTS["from_edition"], INPUTS["to_edition"])
    assert card.kind == "value" and value in (card.from_value, card.to_value)  # confirmed, and another value
    monkeypatch.setitem(INPUTS["briefs"], position, brief)
    text = said(answer(asked))
    assert not [t for t in text if "gleicht" in t or "CHF" in t] and EVALUATION in text
    assert (STEP_1368 in text) == (position != "1368.00")


def test_a_value_no_source_confirms_gives_no_statement_and_its_position_keeps_the_notice(monkeypatch) -> None:
    brief = copy.deepcopy(INPUTS["briefs"]["4700.00"])
    brief["records"][-1]["tax_points"] = "16.7"  # the lists and the amendment say 16.6
    monkeypatch.setitem(INPUTS["briefs"], "4700.00", brief)
    built = answer(PAIR_A)
    assert first(built) == [(STEP_1368, YES, ["Z25"]), (EVALUATION, NO, ["Z24"])]
    assert [n.position for n in built.overview.names] == ["1368.00"]
    assert outline(built.positions[1].elements)[0] == "notice value_unconfirmed"


# each sentence the overview reads, as Erhan approved it, with one word that turns or limits what it says
@pytest.mark.parametrize("row,old,new,lost", [
    ("Z25", "tritt per", "tritt nicht per", STEP_1368),
    ("Z25", "Diese Änderung", "Mit Ausnahme von Spitälern: Diese Änderung", STEP_1368),
    ("Z22", " beibehalten,", " nicht beibehalten,", OFFSET_ALONE),
    ("Z22", "Basierend auf", "Falls das Labor zustimmt: Basierend auf", OFFSET_ALONE),
    ("Z22", "um 5 TP von", "um 4 TP von", OFFSET_ALONE),
    ("Z22", "für 4700.00,", "für 4701.00,", OFFSET_ALONE),
    ("Z20", "pro Auftrag je einmal", "pro Auftrag", TOTAL),
    ("Z20", "kann pro Auftrag", "kann im Jahr 2025 pro Auftrag", TOTAL),
    ("Z20", "CHF 81.-", "CHF 82.-", TOTAL),
    ("Z20", "Position 4700.00", "Position 4701.00", TOTAL),
    ("Z24", "neu berechnet werden", "nicht neu berechnet werden", EVALUATION),
])
def test_a_sentence_worded_otherwise_gives_no_statement(row, old, new, lost) -> None:
    built = answer(["1368.00"])
    (block,) = built.positions
    assert [c for c in cards(built) if row_of(c) == row and old in c.text]
    block = block.model_copy(update={"elements": [
        e.model_copy(update={"text": e.text.replace(old, new)}) if e.kind == "commentary" and row_of(e) == row else e
        for e in block.elements
    ]})
    again = ea._overview(built.question, [block], None, INPUTS["briefs"], INPUTS["briefs"].get, rows)
    texts = [s.text for s in again.statements]
    assert lost not in texts
    kept = {STEP_1368, OFFSET_ALONE, TOTAL, EVALUATION} - {lost} - ({TOTAL} if row == "Z22" else set())
    assert kept <= set(texts) and len(texts) == len(kept) + (row == "Z25")


def test_the_history_carries_no_offset() -> None:
    """A sentence approved as history is «kein aktueller Entscheid»: it states no change of today."""
    boxes = {"Z22": ("bruecke.a-1368.00", "rolle.vorgeschichte", "satz")}
    history = approval_sheet.read(evidence_fixtures.decided(approval_sheet.SHEET.read_text(encoding="utf-8"), boxes), STATE)
    built = answer(["1368.00"], history)
    assert "vorgeschichte Z22" in outline(built.positions[0].elements)
    assert said(built) == [STEP_1368, EVALUATION]


@pytest.mark.parametrize("state", ["current", "stale", "missing"])
def test_the_companion_of_1368_is_read_through_the_api_only_while_it_is_current(state, monkeypatch) -> None:
    """4700.00 is not asked. Its brief is read for the offset and the total, held to the same check of currency
    as an asked one: stale or missing, both statements stay away and the rest of the answer stands."""
    read = []

    class Stored:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def comparison(self, key):
            summary = {"index": INPUTS["index"], "derivation": {"brief_version": edition_import.BRIEF_VERSION}}
            return {"comparison_key": key, "from_edition": INPUTS["from_edition"], "to_edition": INPUTS["to_edition"], "summary": summary}

        def brief(self, key, position):
            read.append(position)
            brief = copy.deepcopy(INPUTS["briefs"][position])
            if position == "4700.00" and state == "stale":
                brief["reason"]["brief_version"] = edition_import.BRIEF_VERSION - 1
            return None if position == "4700.00" and state == "missing" else brief

    assert INPUTS["index"]["schema"] == product_index.SCHEMA
    monkeypatch.setattr(analyst_api, "_store", Stored)
    monkeypatch.setattr(analyst_api, "_refuse_locked", lambda *_: None)
    monkeypatch.setattr(analyst_api, "_evidence_records", lambda *_: INPUTS["records"])
    monkeypatch.setattr(analyst_api, "_evidence_rows", lambda _: rows)
    monkeypatch.setattr(analyst_api, "_evidence_lines", lambda _: lines)
    monkeypatch.delenv("TARIFHUB_EVIDENCE_APPROVALS", raising=False)  # the shipped file
    response = TestClient(analyst_api.app).post(
        "/api/v1/evidence-answers", json={"comparison": INPUTS["comparison_key"], "positions": ["1368.00"]}
    )
    assert response.status_code == 200, response.text
    built = ea.EvidenceAnswer.model_validate(response.json())
    assert read == ["1368.00", "4700.00"]
    whole = FIRST[("1368.00",)]
    assert first(built) == (whole if state == "current" else [s for s in whole if s[0] not in (OFFSET_ALONE, TOTAL)])
    assert outline(built.positions[0].elements) == OUTLINE[("1368.00",)]["1368.00"]


def test_the_answer_refuses_a_statement_that_is_no_form_or_rests_on_nothing_shown() -> None:
    data = ANSWERS[("1368.00",)].model_dump(mode="json", by_alias=True)
    assert ea.EvidenceAnswer.model_validate(data).overview is not None
    step, offset, total, _ = range(4)
    for at, change, why in (
        (step, {"text": "Der Tarif steigt, weil die Kosten steigen."}, "fixed form"),
        (step, {"text": f"{STEP_1368} Das ist günstig."}, "fixed form"),
        (total, {"text": TOTAL.replace("Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt", "Es bleibt")}, "fixed form"),
        (total, {"label": None}, "computed"),
        (offset, {"label": "berechnet"}, "computed"),
        (step, {"approvals": []}, "every approved sentence"),  # a date without its sentence
        (total, {"approvals": data["overview"]["statements"][total]["approvals"][:1]}, "every approved sentence"),
        (offset, {"sources": []}, "originals"),
        (offset, {"approvals": ["block1:Z48x"]}, "sentences this answer shows"),
    ):
        wrong = copy.deepcopy(data)
        wrong["overview"]["statements"][at].update(change)
        with pytest.raises(ValueError, match=why):
            ea.EvidenceAnswer.model_validate(wrong)


def test_the_reservation_of_the_bag_stands_in_the_history_of_1368() -> None:
    (card,) = [c for c in cards(ANSWERS[("1368.00",)]) if row_of(c) == "Z48"]
    assert (card.role, card.text) == ("vorgeschichte", "Nicht alle geforderten Tariferhöhungen sind nachvollziehbar und plausibel.")
