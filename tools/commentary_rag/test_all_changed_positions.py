"""Every one of the 174 changed positions of January to July 2026, answered offline from recorded inputs.

The inputs (evidence_changed.json, evidence_fixtures.py changed) are public BAG material: per position what the
answer reads of its brief and of both workbooks, the July commentary's passages and page lines, and the words
of every page of the official files that a note speaks of. The expectations come from Erhan's two sheets and his
answers (docs/evidence/2026-12-24-all-changed-positions/) and from the texts themselves, not from the answer. What his
two sheets of 25 December added to the same answers is held in test_short_answers.py and test_second_round.py: here their
sentences are left out (``earlier``). F09 is one of them since the second: its sentence stands with footnote 3 (Q16).
What CI cannot see is the originals: scripts/oracle.py of that folder reads them.
"""

from __future__ import annotations

import copy
import hashlib
import inspect
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import answer_gate
import approval_sheet
import claim_verifier
import edition_import
import evidence_agent
import evidence_answer as ea
import evidence_cut
import evidence_fixtures
import evidence_order
import evidence_questions
import evidence_queries
import generation
import local_provider
import product_index
import run_question
import second_check
from fastapi.testclient import TestClient

FOLDER = evidence_fixtures.CHANGED_APPROVALS.parents[1] / "2026-12-24-all-changed-positions"
RECORDED = evidence_fixtures.CHANGED.read_text(encoding="utf-8")
INPUTS = evidence_fixtures.restored(json.loads(RECORDED))
FIRST = json.loads(approval_sheet.APPROVALS.read_text(encoding="utf-8"))
SECOND = json.loads(evidence_fixtures.CHANGED_APPROVALS.read_text(encoding="utf-8"))
SHEETS = {name: json.loads((FOLDER / f"{name}.json").read_text(encoding="utf-8")) for name in (
    "positions", "freigabe-fragen", "freigabe-urteil-erhan", "nachtrag-fragen", "nachtrag-urteil-erhan", "sr-vergleich")}
SAID = {q: a["wahl"] for n in ("freigabe", "nachtrag") for q, a in SHEETS[f"{n}-urteil-erhan"]["answers"].items()}
QUESTIONS = {q["id"]: q for n in ("freigabe", "nachtrag") for q in SHEETS[f"{n}-fragen"]["questions"]}
POSITIONS = SHEETS["positions"]["positions"]
JAN, JUL = INPUTS["from_edition"], INPUTS["to_edition"]
KEY = INPUTS["comparison_key"]
LATER = (SECOND["short_answers"], SECOND["second_round"])  # the sheets of 25 December
NO_REASON = "Der Kommentar des BAG beschreibt diese Änderung, nennt aber keinen Grund dafür."
MEDBG = ["6206.55", "6206.56", "6299.50", "6299.56", "6299.61", "6299.62"]
TEN = QUESTIONS["F12"]["positionen"]


def rows_of(inputs: dict):
    """The reader of one recorded workbook row."""
    def rows(sha: str, position: str):
        held = inputs["rows"].get(f"{sha}/{position}")
        return {column: tuple(cell) for column, cell in held.items()} if held else None
    return rows


def lines_of(inputs: dict):
    """The reader of one recorded commentary page, its verified calls and raised suffixes restored."""
    def lines(sha: str, page: int):
        key = f"{sha}/{page}"
        return evidence_cut.marked_lines(inputs["lines"][key], inputs["markers"][key]) if key in inputs["lines"] else None
    return lines


class Files:
    """The recorded official files."""

    def __init__(self, inputs: dict) -> None:
        self.inputs = inputs

    def document(self, kind: str, edition: str):
        """The recorded file of this kind and edition."""
        found = self.inputs["documents"].get(f"{kind}/{edition}")
        return tuple(found) if found else None

    def words(self, sha: str, page: int):
        """The recorded words of a page."""
        return self.inputs["pages"].get(f"{sha}/{page}")

    def lacks(self, sha: str, position: str) -> bool:
        """What the recording found when it read the whole file."""
        return self.inputs["lacks"].get(f"{sha}/{position}", False)


def grants(second: dict | None = None) -> dict:
    return ea.merged(FIRST, SECOND if second is None else second)


GRANTS = grants()
WITHOUT_SECOND = copy.deepcopy(FIRST)
for entry in WITHOUT_SECOND["rows"]:
    if entry["row_id"] in ("Z26", "Z28"):
        entry["status"] = "undecided"


def answer(*positions: str, approvals: dict | None = None, inputs: dict = INPUTS) -> ea.EvidenceAnswer:
    asked = sorted(positions)
    return ea.build(
        answer_id="ea-0000000000000046", revision=1, created_at="2026-12-24T00:00:00+00:00", mode="Mock",
        question=ea.Question(positions=asked, from_edition=JAN, to_edition=JUL, comparison_key=KEY),
        status=ea.Currency(), briefs=inputs["briefs"], records=inputs["records"], approvals=approvals or GRANTS,
        rows=rows_of(inputs), search=ea.SearchInfo(state="ausstehend"), lines=lines_of(inputs), files=Files(inputs),
        companion=inputs["briefs"].get,
    )


def block(position: str, **given) -> ea.PositionBlock:
    (found,) = answer(position, **given).positions
    return found


def cards(shown: ea.PositionBlock) -> list[ea.CommentaryCard]:
    return [e for e in shown.elements if e.kind == "commentary"]


def earlier(shown: ea.PositionBlock) -> list[ea.CommentaryCard]:
    """The cards of the two sheets of 24 December."""
    return [c for c in cards(shown) if c.approval.split(":", 1)[0] not in LATER]


def ids(shown: ea.PositionBlock) -> list[str]:
    return [c.approval.split(":", 1)[1] for c in earlier(shown)]


def codes(shown: ea.PositionBlock) -> list[str]:
    return [e.code for e in shown.elements if e.kind == "notice"]


def notes(built: ea.EvidenceAnswer) -> list[ea.FileNote]:
    """The notes about the files that stand with their statement at the top."""
    return [s.note for s in built.overview.statements if s.note] if built.overview else []


def without(row_id: str, **change) -> dict:
    """The second file with one row or notice changed."""
    second = copy.deepcopy(SECOND)
    (row,) = [r for r in [*second["rows"], *second["notices"]] if r["row_id"] == row_id]
    row.update(change)
    return grants(second)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# --- the second file -------------------------------------------------------------------------------


def test_the_committed_second_file_grants_what_erhan_said_and_nothing_else() -> None:
    assert ea.second_problem(FIRST, SECOND) is None
    assert sha(approval_sheet.APPROVALS.read_text(encoding="utf-8")).startswith("4339ddef50e4")
    status = {"ja": "approved", "nein": "nicht zeigen", "unsicher": "undecided"}
    of_that_day = json.loads((FOLDER / "approvals.json").read_text(encoding="utf-8"))
    rows = [r for r in SECOND["rows"] if r["sheet"] not in LATER]
    assert all(r["status"] == status[SAID[r["question"]]] for r in [*rows, *SECOND["notices"], of_that_day["picker_note"]])
    # the file of 24 December, taken over as it stands: a row that was asked again names the later question, and the rows that
    # stand only together with F09 need the one in its place
    asked_again = {"F05": {"superseded_by": ["P5"]}, "F09": {"superseded_by": ["Q16"]}}
    moved = lambda r: {"needs": [n.replace("F09-", "Q16-") for n in r["needs"]]} if r["question"] in ("F10", "F11") else {}  # noqa: E731
    assert rows == [{**r, **asked_again.get(r["question"], {}), **moved(r)} for r in of_that_day["rows"]]
    assert (SECOND["notices"], SECOND["targets"]) == (of_that_day["notices"], of_that_day["targets"])
    wanted = [
        (s["question"], s["role"], p, tuple(s["changes"]), SAID[s["question"]] == "ja")
        for p, held in POSITIONS.items() for s in held["sentences"] if s["role"] != "fester_text"
    ]
    mine = [r for r in rows if "replaces" not in r]
    assert sorted(wanted) == sorted(
        (r["question"], r["role"], *r["target"], tuple(c["field"] for c in r["changes"]), r["status"] == "approved") for r in mine
    )
    approved = [r for r in rows if r["status"] == "approved"]
    assert (sum(w[-1] for w in wanted), len(approved)) == (539, 541)
    assert {tuple(t) for t in SECOND["targets"]} == {(p,) for p in POSITIONS} and len(POSITIONS) == 170
    assert {r["replaces"]: r["target"] for r in SECOND["rows"] if "replaces" in r} == {"Z26": ["1012.00"], "Z28": ["1745.00"]}


def test_each_row_binds_the_spans_of_the_sheet_and_the_change_before_and_after() -> None:
    for r in (r for r in SECOND["rows"] if r["sheet"] not in LATER):
        said = [s for s in POSITIONS.get(r["target"][0], {"sentences": []})["sentences"] if s["question"] == r["question"] and s["role"] == r["role"]]
        spans = (said[0].get("segments") if said else None) or QUESTIONS[r["question"]]["segmente"]
        assert r["segments"] == [{k: s[k] for k in r["segments"][0]} for s in spans]
        if said:
            assert r["bound"] == [c for c in POSITIONS[r["target"][0]]["changes"] if c["field"] in said[0]["changes"]]
    n6 = next(r for r in SECOND["rows"] if r["question"] == "N6")
    assert len(n6["segments"]) == 2 and "Sie ist auch nicht" in ea._text(n6["segments"][1:], INPUTS["records"])


def spoiled(change) -> dict:
    second = copy.deepcopy(SECOND)
    change(second)
    return second


def row(second: dict, row_id: str) -> dict:
    return next(r for r in [*second["rows"], *second["notices"]] if r["row_id"] == row_id)


ONE_1012 = "N8-satz-1012.00"
VOIDS = {
    "a row of a prepared position": lambda s: s["rows"].append({**row(s, "F06-6203.56"), "row_id": "X", "target": ["4700.00"]}),
    "a row that names one in its change": lambda s: row(s, "F06-6203.56")["changes"][0].update(position="1368.00"),
    "a row that names one in its bridge": lambda s: row(s, "F06-6203.56")["bridges"][0].update(position="1745.00"),
    "a row of the pair": lambda s: s["rows"].append({**row(s, "F06-6203.56"), "row_id": "X", "target": ["1012.00", "1745.00"]}),
    "a target of a prepared position": lambda s: s["targets"].append(["1012.00"]),
    "a note at the list on a prepared position": lambda s: s["picker_note"].update(target=["4700.00"]),
    "a notice of a prepared position": lambda s: s["notices"].append({**row(s, "N7-hinweis-1013.00"), "row_id": "X", "target": ["1368.00"]}),
    "a notice without its replaced row": lambda s: row(s, "N8-hinweis-1012.00").update(needs=[]),
    "another row replaced": lambda s: row(s, ONE_1012).update(replaces="Z27"),
    "one of the two alone": lambda s: s["rows"].remove(row(s, ONE_1012)),
    "the same row replaced twice": lambda s: row(s, "N8-satz-1745.00").update(replaces="Z26"),
    "another role": lambda s: row(s, ONE_1012).update(role="folge"),
    "another text": lambda s: row(s, ONE_1012).update(text_sha256="0" * 64),
    "another span": lambda s: row(s, ONE_1012)["segments"][0].update(end=577),
    "another change": lambda s: row(s, ONE_1012)["changes"][0].update(field="text:Limitationen"),
    "another bridge": lambda s: row(s, ONE_1012)["bridges"][0].update(kind="b"),
    "not approved": lambda s: row(s, ONE_1012).update(status="undecided"),
    "another comparison": lambda s: s.update(comparison_key="0" * 64),
    "an ID twice": lambda s: row(s, "F06-6203.56").update(row_id="F07-6203.56"),
    "an ID of the first file": lambda s: row(s, "F06-6203.56").update(row_id="Z05"),
    "another schema": lambda s: s.update(schema="approvals/2"),
    # the review of PR #264
    "a notice that names one in its bridge": lambda s: row(s, "N7-hinweis-1013.00")["bridges"][0].update(position="4700.00"),
    "a notice of the two that names another one": lambda s: row(s, "N8-hinweis-1012.00")["bridges"][0].update(position="4700.00"),
    "a replacing row that needs another": lambda s: row(s, ONE_1012).update(needs=["N8-satz-1745.00"]),
    "a replacing row with a field of its own": lambda s: row(s, ONE_1012).update(lines=True),
    "a row bound to no change": lambda s: row(s, "F02-1779.00").pop("bound"),
    "a row bound to another change than its own": lambda s: row(s, "F02-1779.00")["bound"][0].update(field="tax_points"),
    "a notice bound to no change": lambda s: row(s, "F23-1777.00").update(bound=[]),
}


@pytest.mark.parametrize("name", VOIDS)
def test_a_second_file_that_touches_the_four_beyond_the_two_rows_grants_nothing(name) -> None:
    second = spoiled(VOIDS[name])
    assert ea.second_problem(FIRST, second)
    assert ea.merged(FIRST, second) == WITHOUT_SECOND
    assert ids(block("6203.56", approvals=ea.merged(FIRST, second))) == []


def test_only_the_two_withdrawn_reasons_are_undecided_without_the_second_file() -> None:
    assert ea.merged(FIRST, None) == WITHOUT_SECOND
    kept = [r for r in GRANTS["rows"] if r["row_id"].startswith("Z")]
    assert kept == [r for r in FIRST["rows"] if r["row_id"] not in ("Z26", "Z28")]
    # each of the two stands where the row it replaces stood
    place = [r["row_id"] for r in FIRST["rows"]].index
    assert (GRANTS["rows"][place("Z26")]["replaces"], GRANTS["rows"][place("Z28")]["replaces"]) == ("Z26", "Z28")


def test_of_the_six_prepared_answers_three_stay_and_three_change_one_heading() -> None:
    """4700.00, 1368.00 and their pair byte for byte; in the three others the sentence of Z26 and Z28 stands as a
    description behind the notice that the commentary gives no reason, in both position parts of the pair too."""
    for asked in (["4700.00", "1368.00"], ["4700.00"], ["1368.00"]):
        assert answer(*asked).model_dump_json() == answer(*asked, approvals=FIRST).model_dump_json()
    for asked in (["1012.00", "1745.00"], ["1012.00"], ["1745.00"]):
        old, new = (answer(*asked, approvals=a).model_dump(mode="json") for a in (FIRST, GRANTS))
        for before, after in zip(old["positions"], new["positions"], strict=True):
            value, text, reason, *rest = before["elements"]
            assert (reason["role"], reason["approval"].split(":")[1]) == ("grund", "Z26" if before["position"] == "1012.00" else "Z28")
            notice, described = after["elements"][2:4]
            assert after["elements"] == [value, text, notice, described, *rest]
            assert (notice["code"], notice["text"], notice["heading"], notice["position"]) == ("described_only", NO_REASON, "Grund der Änderung", before["position"])
            assert [(s["page"], s["find"][0][:14]) for s in notice["sources"]] == [(3, "2.2 Positionen")]
            row_id = f"nachtrag-98f72ff3d420:N8-satz-{before['position']}"
            assert described == {**reason, "role": "beschreibung", "role_heading": "So beschreibt der Kommentar die Änderung", "approval": row_id}
            assert after["check"] == before["check"]
            before["elements"] = after["elements"] = []
        assert old == new  # the overview, the pair's own part and everything else


# --- all 174 ----------------------------------------------------------------------------------------

ROLE_ORDER = list(ea.ROLES)


@pytest.mark.parametrize("position", sorted(POSITIONS))
def test_each_position_shows_the_approved_sentences_of_each_change_and_nothing_void(position) -> None:
    built = answer(position)
    (shown,) = built.positions
    yes = [s for s in POSITIONS[position]["sentences"] if SAID[s["question"]] == "ja"]
    sentences = [s for s in yes if s["role"] != "fester_text" and s["question"] != "F09"]
    assert sorted((c.approval.split(":")[1].split("-")[0], c.role, tuple(x.field for x in c.changes)) for c in earlier(shown)) == sorted(
        (s["question"], s["role"], tuple(s["changes"])) for s in sentences
    )
    in_order = [c for c in cards(shown) if c.list_text is None]  # that one stands under the card of its text
    assert [ROLE_ORDER.index(c.role) for c in in_order] == sorted(ROLE_ORDER.index(c.role) for c in in_order)
    # each fixed notice once per change it was approved for, worded as on the sheet
    fixed = sorted((s.get("text") or QUESTIONS[s["question"]]["text"]) for s in yes if s["role"] == "fester_text" for _ in s["changes"])
    assert sorted([e.text for e in shown.elements if e.kind == "notice" and e.code in ea.FIXED] + [n.text for n in notes(built)]) == fixed
    # a change is confirmed on its card, and every reason, description and date says which one it means
    changed = {c["field"] for c in POSITIONS[position]["changes"]}
    on_cards = {e.change.field for e in shown.elements if e.kind in ("value", "text", "new") and e.change}
    assert on_cards == changed
    assert all((c.about is not None) == (len(changed) > 1) for c in cards(shown))
    expected = {"no_history"} | ({"no_in_force"} if position == "1762.00" else set())
    assert set(codes(shown)) - set(ea.FIXED) == expected
    assert shown.check.state == ("nothing_found" if position == "1762.00" else "complete")


def test_no_reason_is_said_per_change_and_never_beside_a_reason() -> None:
    kinds = {"reason": 0, "description only": 0, "none": 0}
    for position in INPUTS["briefs"]:
        shown = block(position)
        its = ea.changes(INPUTS["briefs"][position], JAN, JUL)
        reasons = {x.key for c in cards(shown) if c.role == "grund" for x in c.changes}
        notices = [e for e in shown.elements if e.kind == "notice" and (e.code == "no_reason" or e.heading == "Grund der Änderung")]
        assert len(notices) == len({c.key for c in its} - reasons), position
        assert [e.column for e in notices] == ([c.field[5:] for c in its if c.key not in reasons] if len(its) > 1 else [None] * len(notices))
        described = any(c.role == "beschreibung" for c in cards(shown))
        kinds["reason" if reasons else "description only" if described else "none"] += 1
    assert kinds == {"reason": 164, "description only": 9, "none": 1}


def test_the_texts_of_the_sheets_are_shown_as_he_read_them() -> None:
    """Each question's own wording, a hyphen lost at a line's end included, stands on the card of its positions."""
    for q in ("F01", "F02", "F03", "F06", "F07", "F08", "F10", "F11", "F13", "F15", "F16", "F18", "F19", "F20", "F21"):
        position = QUESTIONS[q]["positionen"][0]
        assert [c.text for c in cards(block(position)) if f":{q}-" in c.approval] == [QUESTIONS[q]["text"]], q
    for q in ("N1", "N2", "N3", "N5", "N6", "N7"):
        built = answer(QUESTIONS[q]["positionen"][0])
        (shown,) = built.positions
        texts = [n.text for n in notes(built)] + [e.text for e in shown.elements if (e.kind == "commentary" and f":{q}" in e.approval) or (
            e.kind == "notice" and e.code in ea.FIXED and q != "N6")]  # the notice beside N6 is F23's
        assert sorted(texts) == sorted(k["text"] for k in QUESTIONS[q]["karten"]), q
    assert QUESTIONS["F12"]["text"] in [c.text for c in cards(block("1718.10"))]


# --- the links --------------------------------------------------------------------------------------


def bridge(position: str, question: str, **given) -> ea.Bridge:
    (card,) = [c for c in cards(block(position, **given)) if f":{question}-" in c.approval]
    (only,) = card.bridges
    return only


def text_changes(column: str) -> dict[str, tuple[str | None, str | None]]:
    return {p: (t["from_text"], t["to_text"]) for p, b in INPUTS["briefs"].items() for t in b["item"]["text_changes"] if t["column"] == column}


def test_footnote_1_on_page_4_lists_exactly_the_positions_whose_remarks_changed_there() -> None:
    note = next(r for pid, r in INPUTS["records"].items() if pid.endswith("/p4/s2.3/fn1"))
    listed = re.findall(r"\d{4}\.\d{2}", note["text"])
    remarks = text_changes("Bemerkungen")
    blood = {p for p, (old, _) in remarks.items() if "Transfusionsmedizinische" in old}
    assert blood == set(re.findall(r"\d{4}\.\d{2}", next(r for r in INPUTS["records"].values() if r["section"] == "2.2")["section_title"]))
    assert (len(listed), len(set(listed))) == (132, 132)
    assert set(listed) == set(remarks) - blood == {p for p, (old, _) in remarks.items() if "Bonnes Pratiques" in old}


def test_no_other_position_has_the_one_correction_of_the_act() -> None:
    corrected = {
        p for column in ea.READABLE_COLUMNS for p, (old, new) in text_changes(column).items()
        if ea.word_difference(old or "", new or "").runs == [ea.WordRun(before="11.11", after="811.11")]
    }
    assert corrected == {r[0] for r in SHEETS["sr-vergleich"]["rows"]} - {"6299.50"} and len(corrected) == 25
    linked = {r["target"][0] for r in SECOND["rows"] if any(b["kind"] == "g" for b in r["bridges"])}
    assert linked == corrected


def test_the_label_of_each_new_link_is_one_plain_sentence_with_its_places() -> None:
    f = bridge("6203.56", "F06")
    assert (f.kind, f.label) == ("f", (
        "Der Satz steht in Abschnitt 2.3 des Kommentars, und die Fussnote 1 im Titel dieses Abschnitts zählt unten auf Seite 4 "
        "Positionen auf, darunter 6203.56."))
    assert [(s.page, s.find) for s in f.sources] == [(4, [f.text]), (4, ["6203.56"])]
    g = bridge("6107.35", "N1-grund")
    assert (g.kind, g.label) == ("g", (
        "Der Satz nennt die fehlende Ziffer 8 und SR 811.11, und genau das ist die Änderung in der Spalte «Limitationen» von "
        "6107.35: «11.11» wurde zu «811.11»."))
    assert [(s.edition, s.cells) for s in g.sources] == [(JAN, ["I1033"]), (JUL, ["I1034"])]
    h = bridge("1777.00", "F19")
    assert (h.kind, h.label) == ("h", (
        "Der Titel von Abschnitt 2.1 nennt eine andere Position, 1779.00, aber ein anderer Satz dieses Abschnitts nennt "
        "1777.00 mit der Nummer."))
    assert h.text.startswith("Die Position 1779.00 ist nicht kumulierbar mit der Position 1777.00")
    # Erhan does not want «Sie ist auch nicht ...» without the sentence before it: the link shows both
    both = bridge("1474.10", "F19")
    assert both.text == next(c.text for c in earlier(block("1474.10")) if c.role == "beschreibung") and " Sie ist auch nicht" in both.text
    table = bridge("1718.10", "F08")
    assert table.kind == "e" and "Eine Tabelle dieses Abschnitts nennt 1718.10 mit der Nummer." in table.label
    assert table.text == QUESTIONS["F12"]["text"]
    date = bridge("6107.35", "N1-datum")
    assert date.kind == "e" and "nennt die Korrektur, die bei 6107.35 in der Spalte «Limitationen» steht: «11.11» wurde zu «811.11»." in date.label
    assert [s.kind for s in date.sources] == ["commentary_pdf", "commentary_pdf", "full_list_xlsx", "full_list_xlsx"]


def test_a_row_of_the_table_stands_on_its_own_line_with_dots_where_rows_are_left_out() -> None:
    first, later = (next(c.text for c in cards(block(p)) if c.role == "beschreibung") for p in ("1006.00", "3396.00"))
    intro = "Die folgenden umsatzstärksten Analysepositionen sind von der Kürzung betroffen:\nBezeichnung Pos.-Nr. Kürzung um (in %)\n"
    assert first == intro + "Vitamin D 1006.00 20"
    assert later == intro + "…\nChlamydia trachomatis, 1 Keim oder 1. Keim 3396.00 10"


def test_the_three_sentences_of_the_scale_effects_stand_together_in_their_order_or_not_at_all() -> None:
    for position in TEN:
        shown = [c.approval.split(":", 1)[1] for c in cards(block(position))]
        at = shown.index(f"Q16-{position}")
        assert shown[at : at + 3] == [f"{q}-{position}" for q in ("Q16", "F10", "F11")]
    for q in ("Q16", "F10", "F11"):
        broken = block("1718.10", approvals=without(f"{q}-1718.10", text_sha256="0" * 64))
        assert ids(broken) == ["F08-1718.10", "F12-1718.10", "F21-1718.10"]
        assert "approval_void" in codes(broken)


# --- negative controls: each takes the sentence or the value away ------------------------------------


def changed_inputs(change) -> dict:
    inputs = copy.deepcopy(INPUTS)
    change(inputs)
    return inputs


def passage(inputs: dict, ending: str) -> dict:
    return next(r for pid, r in inputs["records"].items() if pid.endswith(ending))


def test_a_changed_text_a_changed_value_and_another_before_text_void_the_approval() -> None:
    bound = [{"field": "text:Bemerkungen", "before_sha256": "0" * 64, "after_sha256": SECOND["rows"][0].get("x", "0" * 64)}]
    assert "F06-6203.56" not in ids(block("6203.56", approvals=without("F06-6203.56", bound=bound)))

    def reworded(inputs):  # the brief and the workbook agree on another text: the approval was for the old one
        text = inputs["briefs"]["6203.56"]["item"]["text_changes"][0]
        cell = inputs["rows"][f"{inputs['documents'][f'full_list_xlsx/{JAN}'][0]}/6203.56"]["Bemerkungen"]
        text["from_text"] = cell[1] = cell[1] + " Neu."

    shown = block("6203.56", inputs=changed_inputs(reworded))
    assert ids(shown) == [] and {"approval_void", "no_reason", "no_in_force"} <= set(codes(shown))

    def only_the_brief(inputs):
        inputs["briefs"]["6203.56"]["item"]["text_changes"][0]["to_text"] += " Neu."

    assert ids(block("6203.56", inputs=changed_inputs(only_the_brief))) == []

    value = [{"field": "tax_points", "before": "8.1", "after": "7.4"}]
    assert "F08-1718.10" not in ids(block("1718.10", approvals=without("F08-1718.10", bound=value)))
    assert "F08-1718.10" not in ids(block("1718.10", approvals=without("F08-1718.10", bound=[])))


def test_a_number_taken_from_the_footnote_takes_the_link_away() -> None:
    def taken(inputs):
        note = passage(inputs, "/p4/s2.3/fn1")
        note["text"] = note["text"].replace("6203.56, ", "")

    assert ids(block("6203.56", inputs=changed_inputs(taken))) == []

    def off_the_page(inputs):  # the passage lists it, the page does not print it
        for line in next(v for k, v in inputs["lines"].items() if k.endswith("/4")):
            line[:] = ["6203.57," if w == "6203.56," else w for w in line]

    assert ids(block("6203.56", inputs=changed_inputs(off_the_page))) == []

    def no_call(inputs):  # the title's call is not verified any more
        inputs["markers"][next(k for k in inputs["markers"] if k.endswith("/4"))] = []

    assert ids(block("6203.56", inputs=changed_inputs(no_call))) == []


def test_a_position_added_to_the_twenty_five_is_not_linked_by_the_wording() -> None:
    second = copy.deepcopy(SECOND)
    grund = copy.deepcopy(row(second, "N1-grund-6107.35"))
    text = INPUTS["briefs"]["6500.50"]["item"]["text_changes"][0]
    change = {**grund["changes"][0], "position": "6500.50"}
    second["rows"].append(grund | {
        "row_id": "X-6500.50", "target": ["6500.50"], "changes": [change], "bridges": [{"kind": "g", "position": "6500.50"}],
        "bound": [{"field": "text:Limitationen", "before_sha256": sha(text["from_text"]), "after_sha256": sha(text["to_text"])}],
    })
    shown = block("6500.50", approvals=grants(second))
    assert "X-6500.50" not in ids(shown) and "approval_void" in codes(shown)


def test_a_sentence_hash_off_by_one_character_and_a_no_take_the_sentence_away() -> None:
    old = row(SECOND, "F02-1779.00")["text_sha256"]
    off = ("0" if old[0] != "0" else "1") + old[1:]
    assert "F02-1779.00" not in ids(block("1779.00", approvals=without("F02-1779.00", text_sha256=off)))
    refused = block("1779.00", approvals=without("F02-1779.00", status="nicht zeigen"))
    assert ids(refused) == ["F01-1779.00", "F19-1779.00"] and refused.check.counts.not_shown == 1
    assert "approval_void" not in codes(refused)


def test_the_links_g_and_h_and_the_wider_e_hold_only_what_the_source_names() -> None:
    def holds(position: str, row_id: str, change) -> bool:
        second = copy.deepcopy(SECOND)
        change(row(second, row_id))
        return row_id in ids(block(position, approvals=grants(second)))

    assert holds("1777.00", "F19-1777.00", lambda r: None)
    # h: the other sentence names the position, by its number; the title names another one, and is the title
    assert not holds("1777.00", "F19-1777.00", lambda r: r["bridges"][0].update(segments=row(SECOND, "F02-1779.00")["segments"]))
    assert not holds("1777.00", "F19-1777.00", lambda r: r["bridges"][0].update(kind="e"))  # its title names a position
    assert not holds("1779.00", "F19-1779.00", lambda r: r["bridges"][0].update(  # the title names this one: that is b, not h
        kind="h", carries="a", heading=r["bridges"][0]["segments"], segments=row(SECOND, "F02-1779.00")["segments"]))
    # f: the footnote the title calls, with the position itself
    other = next(r for r in SECOND["rows"] if r["row_id"] == "F06-6203.60")["bridges"][0]["segments"]
    assert not holds("6203.56", "F06-6203.56", lambda r: r["bridges"][0].update(segments=other))
    assert not holds("6203.56", "F06-6203.56", lambda r: r["bridges"][0].update(call=2))
    # e: another sentence of the section carries the correction, not any sentence of it
    plain = row(SECOND, "F15-6500.50")["segments"]
    assert not holds("6107.35", "N1-datum-6107.35", lambda r: r["bridges"][0].update(segments=plain))
    # a description, or a new link, that is not bound to the content of its change grants nothing
    assert not holds("1777.00", "F03-1777.00", lambda r: r.pop("bound"))
    assert not holds("6203.56", "F06-6203.56", lambda r: r.pop("bound"))


CARRIED = {  # the rows whose link quotes another sentence, and the row that must hold for it
    "F19-1777.00": "F03-1777.00", "F19-1474.10": "N6-1474.10", "N1-datum-6107.35": "N1-grund-6107.35",
    "F21-4707.10": "F13-4707.10", "F16-6500.50": "F15-6500.50", "N5-6500.50": "F15-6500.50", "F08-1718.10": "F12-1718.10",
}


@pytest.mark.parametrize("row_id", CARRIED)
def test_a_link_quotes_only_a_sentence_that_stands_approved_at_the_same_position(row_id) -> None:
    """The review's P1: the sentence beside a link is shown as well, so it needs his «ja» like any other."""
    position = row_id.rsplit("-", 1)[1]
    carrier = next(r for r in SECOND["rows"] if r["row_id"] == CARRIED[row_id])
    assert row(SECOND, row_id)["bridges"][0]["segments"] == carrier["segments"]
    said = ea._text(carrier["segments"], INPUTS["records"])
    for change in ({"status": "nicht zeigen"}, {"text_sha256": "0" * 64}, {"target": ["6203.56"]}):
        shown = block(position, approvals=without(CARRIED[row_id], **change))
        assert row_id not in ids(shown)
        assert said not in json.dumps([s for c in cards(shown) for b in c.bridges for s in [b.text]], ensure_ascii=False)


def test_no_link_and_no_notice_can_quote_the_sentence_he_first_refused() -> None:
    """He approved it on 25 December together with the limitation alone (P5): it stands on that card and nowhere else."""
    refused = row(SECOND, "F05-1474.10")["segments"]
    text = ea._text(refused, INPUTS["records"])
    for row_id in ("F19-1474.10", "F23-1474.10-Limitationen"):
        second = copy.deepcopy(SECOND)
        row(second, row_id)["bridges"][0]["segments"] = refused
        shown = block("1474.10", approvals=grants(second))
        assert [c.text for c in cards(shown)].count(text) == shown.model_dump_json().count(text) - 1 == 1  # the quote and its place
        assert row_id not in ids(shown)
    assert [p for p in INPUTS["briefs"] if text in block(p).model_dump_json()] == ["1474.10"]


def test_every_place_a_link_names_is_read_on_its_page_again() -> None:
    def blank(page: str, *words: str):
        def change(inputs):
            key = next(k for k in inputs["lines"] if k.endswith(f"/{page}"))
            inputs["lines"][key] = [[w for w in line if w not in words] for line in inputs["lines"][key]]
        return changed_inputs(change)

    assert "F19-1777.00" not in ids(block("1777.00", inputs=blank("3", "1777.00")))
    assert "F21-4707.10" not in ids(block("4707.10", inputs=blank("4", "4707.10")))  # page 5 prints the sentence itself
    assert "F21-4707.10" not in ids(block("4707.10", inputs=blank("4", "2.4")))  # the section's title
    gone = changed_inputs(lambda i: i["lines"].pop(next(k for k in i["lines"] if k.endswith("/4"))))
    assert "F21-4707.10" not in ids(block("4707.10", inputs=gone))


def test_a_section_title_may_stand_behind_its_chapters_title_and_behind_nothing_else() -> None:
    title = row(SECOND, "N5-6500.50")["bridges"][0]["heading"][0]
    before = INPUTS["records"][title["passage_id"]]["text"][: title["start"]]
    assert before == "4. Redaktionelle Anpassungen "
    assert ea._chapter_before(title, INPUTS["records"], lines_of(INPUTS))

    def broken(change) -> list[str]:
        return ids(block("6500.50", inputs=changed_inputs(change)))

    page = next(k for k in INPUTS["lines"] if k.endswith("/8"))

    def more_words(inputs):  # a sentence stands between the chapter's title and the section's
        at = next(i for i, line in enumerate(inputs["lines"][page]) if line[:1] == ["4.1"])
        inputs["lines"][page].insert(at, ["Dazu", "gehört", "Folgendes."])

    assert "N5-6500.50" in ids(block("6500.50")) and "N5-6500.50" not in broken(more_words)
    records = copy.deepcopy(INPUTS["records"])
    records[title["passage_id"]]["text"] = "Am Ende steht: " + records[title["passage_id"]]["text"][len("Am Ende steht: ") :]
    assert not ea._chapter_before(title, records, lines_of(INPUTS))
    assert not ea._chapter_before(title, INPUTS["records"], None)


# --- the page check: a raised Latin suffix ------------------------------------------------------------


def word(text: str, x0: float, y0: float, x1: float, y1: float) -> tuple:
    return (text, x0, y0, x1, y1)


LETTER = word("b", 134.88, 432.68, 140.42, 446.27)


@pytest.mark.parametrize("suffix", ["bis", "ter", "quater", "quinquies"])
def test_a_raised_latin_suffix_joins_its_letter(suffix) -> None:
    words = [word("Buchstabe", 85, 432.68, 132, 446.27), LETTER, word(suffix, 140.4, 433.3, 158.75, 442.15), word("KLV", 161.5, 432.68, 180, 446.27)]
    tokens = evidence_cut.page_tokens(words, 3, {})
    assert evidence_cut.spelled(tokens, f"Buchstabe b{suffix} KLV") == [0]
    assert evidence_cut.printed([tokens], f"Buchstabe b{suffix} KLV") == f"Buchstabe b{suffix} KLV"


@pytest.mark.parametrize("letter,suffix", [
    (LETTER, word("sexies", 140.4, 433.3, 158.75, 442.15)),  # another raised word
    (LETTER, word("2", 140.4, 433.3, 145, 442.15)),  # an exponent
    (LETTER, word("quater", 140.4, 432.68, 158.75, 446.27)),  # not raised
    (LETTER, word("quater", 144.0, 433.3, 162, 442.15)),  # a space between
    (word("ab", 130.0, 432.68, 140.42, 446.27), word("quater", 140.4, 433.3, 158.75, 442.15)),  # no letter reference
    (word("B", 134.0, 432.68, 140.42, 446.27), word("quater", 140.4, 433.3, 158.75, 442.15)),
])
def test_another_raised_text_still_fails(letter, suffix) -> None:
    tokens = evidence_cut.page_tokens([letter, suffix], 3, {})
    assert evidence_cut.spelled(tokens, letter[0] + suffix[0]) == []


def test_the_sentence_with_the_raised_suffix_needs_the_page() -> None:
    page = next(k for k in INPUTS["markers"] if k.endswith("/3"))
    assert [m[1] for m in INPUTS["markers"][page]] == ["quater", "quater"]
    unmarked = changed_inputs(lambda i: i["markers"].update({page: []}))
    assert "F01-1779.00" in ids(block("1779.00")) and "F01-1779.00" not in ids(block("1779.00", inputs=unmarked))


# --- the cards ---------------------------------------------------------------------------------------


def test_a_new_position_has_its_card_and_never_a_step_from_nothing() -> None:
    built = answer("1779.00")
    card = built.positions[0].elements[0]
    assert (card.kind, card.state, card.value, card.unit) == ("new", "neu in der Liste", "73.3", "TP")
    assert [(s.kind, s.page) for s in card.sources] == [("amendment_pdf", 22), ("full_list_pdf", 622)]
    said = built.overview.statements[0]
    assert (said.form, said.text) == ("value_new", "Ab dem 1. Juli 2026 steht die Position neu in der Analysenliste, mit 73.3 Taxpunkten.")
    assert not re.search(r"von 0|from_value|to_value", built.model_dump_json())
    assert built.overview.names[0].text == "Placental Growth Factor (PlGF)"


@pytest.mark.parametrize("change", [
    lambda i: i["lacks"].update({k: False for k in list(i["lacks"])[:1]}),  # the January workbook holds it, or cannot be read
    lambda i: i["lacks"].update({k: False for k in list(i["lacks"])[1:]}),  # the January list prints it
    lambda i: i["documents"].pop(f"full_list_pdf/{JAN}"),
    lambda i: i["briefs"]["1779.00"]["records"][0].update(tax_points="73.4"),
    lambda i: i["briefs"]["1779.00"]["item"]["checks"][0].update(status="missing"),
    lambda i: i["briefs"]["1779.00"]["records"].append({**i["briefs"]["1779.00"]["records"][0], "edition": JAN}),
])
def test_a_new_position_that_one_source_does_not_confirm_has_no_card(change) -> None:
    built = answer("1779.00", inputs=changed_inputs(change))
    assert built.positions[0].elements[0].kind == "notice" and built.positions[0].elements[0].code == "value_unconfirmed"
    assert built.overview is None and ids(built.positions[0]) == []


def test_an_empty_cell_is_shown_only_where_the_workbook_and_the_brief_say_so() -> None:
    (card,) = [e for e in block("1777.00").elements if e.kind == "text"]
    assert (card.column, card.from_text, card.to_text, card.difference.state) == ("Kumulierbarkeit", "", "Nicht kumulierbar mit 1779.00", "sets")
    limitation = next(e for e in block("1474.10").elements if e.kind == "text" and e.column == "Limitationen")
    assert (limitation.from_text, limitation.difference.text) == ("", "In der früheren Fassung ist die Zelle leer: der ganze Text ist neu")
    assert [s.cells for s in card.sources if s.mode == "cells"] == [["K553"], ["K553"]]
    key = f"{INPUTS['documents'][f'full_list_xlsx/{JAN}'][0]}/1777.00"

    def cell(value):
        return lambda i: i["rows"][key].update(Kumulierbarkeit=value)

    for name, change in {
        "the file holds no such cell": cell(["K553", None]),
        "another cell": cell(["K554", ""]),
        "a cell with a text the brief calls empty": cell(["K553", "Nicht kumulierbar mit 1778.00"]),
        "no such column": lambda i: i["rows"][key].pop("Kumulierbarkeit"),
        "no such row": lambda i: i["rows"].pop(key),
        "a brief that does not say what stood there": lambda i: i["briefs"]["1777.00"]["item"]["text_changes"][0].pop("from_text"),
        "a brief with a text for the empty cell": lambda i: i["briefs"]["1777.00"]["item"]["text_changes"][0].update(from_text="alt"),
    }.items():
        shown = block("1777.00", inputs=changed_inputs(change))
        assert "text_unconfirmed" in codes(shown) and not [e for e in shown.elements if e.kind == "text"], name
        assert ids(shown) == [] and "described_only" not in codes(shown), name


def test_the_date_of_the_corrections_is_read_word_for_word() -> None:
    without_forms = {**GRANTS, "forms": []}  # today's general sentence, where no form is approved
    said = [s.text for s in answer("6107.35", approvals=without_forms).overview.statements]
    assert said[1] == "Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Limitationen»: «11.11» wird durch «811.11» ersetzt."
    assert ea._IN_FORCE.fullmatch("Die Änderungen treten per 1. Juli 2026 in Kraft.")["day"] == "1. Juli 2026"
    for other in ("Die Änderungen treten nicht per 1. Juli 2026 in Kraft.", "Die Änderung treten per 1. Juli 2026 in Kraft.",
                  "Alle Änderungen treten per 1. Juli 2026 in Kraft.", "Die Änderungen tritt per 1. Juli 2026 in Kraft."):
        assert not ea._IN_FORCE.fullmatch(other)


def test_the_notice_that_the_commentary_does_not_name_a_position_is_proven_at_answer_time() -> None:
    shown = block("1762.00")
    (said,) = [e for e in shown.elements if e.kind == "notice" and e.code == "not_named"]
    assert (said.text, said.heading, said.sources) == (QUESTIONS["F24"]["text"], "Grund der Änderung", [])

    def named(inputs):
        passage(inputs, "/p8/s4.2/1")["text"] += " Auch 1762.00."

    assert {"no_reason", "approval_void"} <= set(codes(block("1762.00", inputs=changed_inputs(named))))

    def gone(inputs):
        for pid in list(inputs["records"]):
            del inputs["records"][pid]

    assert "not_named" not in codes(block("1762.00", inputs=changed_inputs(gone)))


def test_nothing_new_is_serialised_where_it_is_not_there() -> None:
    plain = [e for p in ("1012.00", "1745.00") for e in answer(p).model_dump(mode="json", by_alias=True)["positions"][0]["elements"]]
    for e in plain:
        assert "about" not in e
        assert ("heading" in e, "sources" in e) == ((e.get("code") == "described_only",) * 2 if e["kind"] == "notice" else (False, "sources" in e))
    assert "about" in block("6299.61").elements[-2].model_dump()


# --- the six positions of the act on medical professions (a wish of Erhan) -------------------------------

ACT = {r[0]: dict(zip(("list_jan", "wb_jan", "amendment", "list_jul", "wb_jul"), r[1:], strict=True)) for r in SHEETS["sr-vergleich"]["rows"]}
WORKBOOK_ONLY = "Der Fehler stand nur in der Excel-Datei der Analysenliste. Im PDF per 1. Januar 2026 steht bereits SR 811.11."
AMENDMENT_OLD = (
    "Das Änderungsdokument des BAG druckt hier noch die alte Angabe SR 11.11. In der Analysenliste per 1. Juli 2026 steht SR 811.11, "
    "im PDF und in der Excel-Datei."
)
SIX = {
    "6206.55": (WORKBOOK_ONLY, "N3", [("full_list_xlsx", JAN, ["I1049"]), ("full_list_pdf", JAN, 669)]),
    "6206.56": (WORKBOOK_ONLY, "N3", [("full_list_xlsx", JAN, ["I1050"]), ("full_list_pdf", JAN, 671)]),
    "6299.56": (WORKBOOK_ONLY, "N3", [("full_list_xlsx", JAN, ["I1231"]), ("full_list_pdf", JAN, 882)]),
    "6299.61": (AMENDMENT_OLD, "N2", [("amendment_pdf", JUL, 201), ("full_list_pdf", JUL, 895), ("full_list_xlsx", JUL, ["I1235"])]),
    "6299.62": (AMENDMENT_OLD, "N2", [("amendment_pdf", JUL, 203), ("full_list_pdf", JUL, 897), ("full_list_xlsx", JUL, ["I1236"])]),
}


def places(sources) -> list[tuple]:
    return [(s.kind, s.edition, s.cells if s.mode == "cells" else s.page) for s in sources]


@pytest.mark.parametrize("position", SIX)
def test_a_special_case_shows_its_change_both_sentences_and_its_note_with_every_place(position) -> None:
    text, question, where = SIX[position]
    built = answer(position)
    (shown,) = built.positions
    (change,) = [e for e in shown.elements if e.kind == "text" and e.column == "Limitationen"]
    assert [(r.before, r.after) for r in change.difference.runs] == [("11.11", "811.11")]
    of_note = [c for c in cards(shown) if f":{question}-" in c.approval]
    assert [(c.role, [b.kind for b in c.bridges], c.bridges[0].position) for c in of_note] == [
        ("grund", ["g"], position), ("inkrafttreten", ["e"], position)]
    # the note stands with the correction at the top, once, and no longer in the block below
    (note,) = notes(built)
    assert [s.form for s in built.overview.statements if s.note] == ["sr_number"]
    assert not [e for e in shown.elements if e.kind == "notice" and e.heading == "Hinweis zu den Dateien des BAG"]
    assert (note.text, places(note.sources)) == (text, where)
    assert [s.find for s in note.sources if s.mode == "text"] == [
        [f"MedBG, SR {'11.11' if s.kind == 'amendment_pdf' else '811.11'}"] for s in note.sources if s.mode == "text"]
    # without the approved form of that statement it stands where it stood: between the reasons and the date
    shown = block(position, approvals={**GRANTS, "forms": []})
    (stood,) = [e for e in shown.elements if e.kind == "notice" and e.heading == "Hinweis zu den Dateien des BAG"]
    order = [e.approval.split(":")[1] if e.kind == "commentary" else e.kind for e in shown.elements]
    assert order.index(f"{question}-grund-{position}") < shown.elements.index(stood) < order.index(f"{question}-datum-{position}")
    assert (stood.text, stood.column) == (text, "Limitationen" if position != "6206.55" else None)


def test_the_recorded_pages_print_what_the_comparison_of_the_files_says() -> None:
    for position in MEDBG:
        for column, kind, edition in (("list_jan", "full_list_pdf", JAN), ("amendment", "amendment_pdf", JUL), ("list_jul", "full_list_pdf", JUL)):
            stated = re.match(r"(\S+) \(S\. (\d+)", ACT[position][column])
            words = Files(INPUTS).words(INPUTS["documents"][f"{kind}/{edition}"][0], int(stated[2])) if stated else None
            if words:  # the pages the notes speak of are recorded, no other
                assert ea.printed_act(words, position) == stated[1], (position, column)
        for column, edition in (("wb_jan", JAN), ("wb_jul", JUL)):
            act, cell = re.match(r"(\S+) \((\w+)\)", ACT[position][column]).groups()
            held = rows_of(INPUTS)(INPUTS["documents"][f"full_list_xlsx/{edition}"][0], position)["Limitationen"]
            assert (held[0], re.findall(r"MedBG, SR (\S+)\)", held[1])) == (cell, [act]), (position, column)


def test_6299_50_is_no_changed_position_and_the_search_shows_its_note() -> None:
    assert "6299.50" not in INPUTS["briefs"] and len(INPUTS["briefs"]) == 174
    listed = questions()
    assert all(p["code"] != "6299.50" for g in listed["groups"] for p in g["positions"])
    assert (listed["note"]["position"], listed["note"]["text"]) == ("6299.50", ea.PICKER_NOTE)
    assert [(s["kind"], s["edition"], s["cells"] or s["page"]) for s in listed["note"]["sources"]] == [
        ("full_list_pdf", JAN, 874), ("full_list_pdf", JUL, 881), ("full_list_xlsx", JAN, ["I1227"]), ("full_list_xlsx", JUL, ["I1228"])]


def closed(shown: ea.PositionBlock, question: str) -> bool:
    """The note is gone, and both sentences of its question with it. (Without their date the correction at the top is not
    stated as one either: test_short_answers.py.)"""
    return not {"amendment_prints_old", "workbook_only"} & set(codes(shown)) and not [i for i in ids(shown) if i.startswith(question)]


@pytest.mark.parametrize("position", SIX)
def test_a_note_swapped_misprinted_or_without_its_file_fails_closed(position) -> None:
    _, question, where = SIX[position]
    note = f"{question}-hinweis-{position}"
    other = "workbook_only" if question == "N2" else "amendment_prints_old"
    assert closed(block(position, approvals=without(note, code=other, text_sha256=sha(ea.NOTICES[other]))), question)
    donor = row(SECOND, f"{'N3' if question == 'N2' else 'N2'}-hinweis-{'6206.55' if question == 'N2' else '6299.61'}")
    assert closed(block(position, approvals=without(note, code=other, text_sha256=donor["text_sha256"], files=donor["files"])), question)
    entry = row(SECOND, note)
    for at, (kind, edition, _) in enumerate(where):
        key = f"{INPUTS['documents'][f'{kind}/{edition}'][0]}/{entry['files'][at].get('page') or position}"

        def misprinted(inputs, kind=kind, key=key):
            swap = {"11.11": "811.11", "811.11": "11.11"}
            fix = lambda t: re.sub(r"(?<=SR )(811|11)\.11", lambda m: swap[m[0]], t)  # noqa: E731
            if kind == "full_list_xlsx":
                inputs["rows"][key]["Limitationen"][1] = fix(inputs["rows"][key]["Limitationen"][1])
            else:
                inputs["pages"][key] = fix(" ".join(inputs["pages"][key])).split()

        assert closed(block(position, inputs=changed_inputs(misprinted)), question), (kind, "misprinted")

        def replaced(inputs, kind=kind, edition=edition):
            inputs["documents"][f"{kind}/{edition}"][0] = "0" * 64

        assert closed(block(position, inputs=changed_inputs(replaced)), question), (kind, "another file")
        assert closed(block(position, inputs=changed_inputs(lambda i, k=f"{kind}/{edition}": i["documents"].pop(k))), question), (kind, "no file")
        files = copy.deepcopy(entry["files"])
        del files[at]
        assert closed(block(position, approvals=without(note, files=files)), question), (kind, "not named")
    # and a sentence that no longer holds takes its note along
    assert closed(block(position, approvals=without(f"{question}-datum-{position}", text_sha256="0" * 64)), question)


# --- the list of questions ------------------------------------------------------------------------------


def questions(approvals: dict = GRANTS, inputs: dict = INPUTS) -> dict:
    noted = evidence_questions.note(approvals, inputs["briefs"], KEY, JAN, JUL, rows_of(inputs), Files(inputs))
    return evidence_questions.listing(inputs["briefs"], approvals, KEY, JUL, noted)


def test_every_changed_position_is_in_exactly_one_group_named_by_what_changed() -> None:
    listed = questions()
    codes_ = [p["code"] for g in listed["groups"] for p in g["positions"]]
    assert sorted(codes_) == sorted(INPUTS["briefs"]) and listed["count"] == 174
    groups = {g["label"]: [p["code"] for p in g["positions"]] for g in listed["groups"]}
    assert groups["Neu in der Liste"] == ["1779.00"] and list(groups)[0] == "Neu in der Liste"
    assert groups["Tarif gesenkt, umsatzstärkste Analysen"] == sorted(TEN)
    assert (groups["Tarif gesenkt"], groups["Tarif erhöht"]) == (["4700.00"], ["1368.00"])
    assert groups["Text geändert: Spalten «Limitationen» und «Kumulierbarkeit»"] == ["1474.10"]
    assert not re.search("häufig", json.dumps(listed, ensure_ascii=False))
    # the group's name rests on the approved row of the commentary's table, not on a list in the code
    none = {g["label"]: len(g["positions"]) for g in questions({**GRANTS, "top_group": None})["groups"]}
    assert none["Tarif gesenkt"] == 11 and "Tarif gesenkt, umsatzstärkste Analysen" not in none


@pytest.mark.parametrize("change", [
    lambda i: i["documents"].pop(f"full_list_pdf/{JAN}"),
    lambda i: i["documents"][f"full_list_pdf/{JUL}"].__setitem__(0, "0" * 64),
    lambda i: i["rows"].pop(next(k for k in i["rows"] if k.endswith("/6299.50"))),
    lambda i: i["pages"].update({k: ["6299.50", "leer"] for k in i["pages"] if k.endswith("/874")}),
    lambda i: i["briefs"].update({"6299.50": i["briefs"]["6299.51"]}),  # the comparison holds it after all
])
def test_the_note_at_the_list_needs_its_four_files_and_a_comparison_without_the_position(change) -> None:
    assert questions()["note"] is not None
    assert questions(inputs=changed_inputs(change))["note"] is None


# --- through the API: no model, both files read, one replaced by the environment ---------------------------


def _fail(name: str):
    def refuse(*args, **kwargs):
        raise AssertionError(f"the evidence answer reached {name}")
    return refuse


@pytest.fixture()
def recorded(monkeypatch):
    """The API over the recorded inputs."""

    class Stored:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return None

        def snapshot(self):
            return self

        def comparison(self, key):
            summary = {"index": {"schema": product_index.SCHEMA, "revision": 1}, "derivation": {"brief_version": edition_import.BRIEF_VERSION}}
            return {"comparison_key": key, "from_edition": JAN, "to_edition": JUL, "summary": summary} if key == KEY else None

        def brief(self, key, position):
            found = INPUTS["briefs"].get(position)
            return {**found, "reason": {"brief_version": edition_import.BRIEF_VERSION}} if found else None

        def briefs(self, key):
            return INPUTS["briefs"]

    monkeypatch.setattr(analyst_api, "_store", Stored)
    monkeypatch.setattr(analyst_api, "_refuse_locked", lambda *_: None)
    monkeypatch.setattr(analyst_api, "_evidence_records", lambda *_: INPUTS["records"])
    monkeypatch.setattr(analyst_api, "_evidence_rows", lambda _: rows_of(INPUTS))
    monkeypatch.setattr(analyst_api, "_evidence_lines", lambda _: lines_of(INPUTS))
    monkeypatch.setattr(analyst_api, "_EvidenceFiles", lambda _: Files(INPUTS))
    monkeypatch.delenv("TARIFHUB_EVIDENCE_APPROVALS", raising=False)
    return TestClient(analyst_api.app)


@pytest.fixture()
def api(recorded, monkeypatch):
    """The same with every model, provider, judge and gate entry point refused."""
    for module in (answer_gate, claim_verifier, second_check, generation, evidence_agent, local_provider):
        for name, value in vars(module).items():
            if (inspect.isfunction(value) or inspect.isclass(value)) and value.__module__ == module.__name__:
                monkeypatch.setattr(module, name, _fail(f"{module.__name__}.{name}"))
    monkeypatch.setattr(run_question, "_e5", _fail("run_question._e5"))
    for name in ("_configured", "_provider", "_reader", "_agent_run", "_embedder"):
        monkeypatch.setattr(analyst_api, name, _fail(f"analyst_api.{name}"))
    return recorded


def ask(api, *positions: str) -> dict:
    response = api.post("/api/v1/evidence-answers", json={"comparison": KEY, "positions": list(positions)})
    assert response.status_code == 200, response.text
    return response.json()


def test_the_api_answers_each_kind_of_position_from_both_files_with_no_model(api) -> None:
    for position in ("1779.00", "1777.00", "1474.10", "6203.56", "6206.56", "6299.61", "1006.00", "4707.10", "6107.35", "6500.50", "1013.00", "1762.00"):
        built = ask(api, position)
        own = ea.EvidenceAnswer.model_validate(built)
        assert own.positions == answer(position).positions and own.overview == answer(position).overview
        # the model's order is refused where sentences are approved only in their order, and no model is asked
    ordered = api.post(f"/api/v1/evidence-answers/{ask(api, '1006.00')['answer_id']}/order").json()
    assert (ordered["status"], ordered["origin"], ordered["steps"]) == ("nothing_to_order", "fixed", [])
    assert len(evidence_order.groups(ea.EvidenceAnswer.model_validate(ordered["answer"]))) == 1


def test_only_the_second_file_that_was_checked_against_his_answers_is_read(api, monkeypatch, tmp_path) -> None:
    """A row moved to another change, or a «nein» turned by hand, grants nothing: the file is pinned by its SHA-256,
    and the test above holds exactly this file to the two sheets."""
    assert sha(evidence_fixtures.CHANGED_APPROVALS.read_text(encoding="utf-8")) == analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256
    other = row(SECOND, "N3-grund-6206.56")
    for spoil in (
        lambda s: row(s, "F06-6206.56").update(changes=other["changes"], bound=other["bound"]),
        lambda s: row(s, "F05-1474.10").update(status="approved"),
    ):
        path = tmp_path / "approvals.json"
        path.write_text(json.dumps(spoiled(spoil), ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(analyst_api, "_EVIDENCE_APPROVALS_CHANGED", path)
        assert not [e for p in ("6206.56", "1474.10") for e in ask(api, p)["positions"][0]["elements"] if e["kind"] == "commentary"]


def test_a_file_named_in_the_environment_replaces_both(api, monkeypatch, tmp_path) -> None:
    monkeypatch.setenv("TARIFHUB_EVIDENCE_APPROVALS", str(approval_sheet.APPROVALS))
    (block_,) = ask(api, "6203.56")["positions"]
    assert block_["check"]["state"] == "not_checked" and not [e for e in block_["elements"] if e["kind"] == "commentary"]
    roles = [e["role"] for e in ask(api, "1012.00")["positions"][0]["elements"] if e["kind"] == "commentary"]
    assert roles == ["grund", "inkrafttreten"]


@pytest.mark.parametrize("positions", [("1012.00",), ("1745.00",), ("1012.00", "1745.00")])
@pytest.mark.parametrize("changed", [False, True], ids=["missing", "changed"])
def test_a_second_file_that_cannot_be_read_keeps_only_the_other_approvals(api, monkeypatch, tmp_path, positions, changed) -> None:
    path = tmp_path / "second.json"
    if changed:
        path.write_bytes(evidence_fixtures.CHANGED_APPROVALS.read_bytes() + b"\n")
    monkeypatch.setattr(analyst_api, "_EVIDENCE_APPROVALS_CHANGED", path)
    blocks = ask(api, *positions)["positions"]
    assert len(blocks) == len(positions)
    for shown in blocks:
        assert [e["role"] for e in shown["elements"] if e["kind"] == "commentary"] == ["inkrafttreten"]
        assert shown["check"]["state"] == "incomplete"
        assert shown["check"]["counts"]["undecided"] == 1


def test_the_list_of_questions_comes_from_the_stored_comparison(api) -> None:
    body = api.get(f"/api/v1/comparisons/{KEY}/questions").json()
    assert body == json.loads(json.dumps(questions()))
    assert api.get(f"/api/v1/comparisons/{'0' * 64}/questions").status_code == 404


def test_every_question_of_the_list_has_a_recorded_vector() -> None:
    import change_brief  # noqa: PLC0415 - the question's form
    from datetime import date  # noqa: PLC0415

    recorded = evidence_queries.load()
    for position in INPUTS["briefs"]:
        assert len(recorded.embed_query(change_brief.brief_question([position], date.fromisoformat(JUL)))) == 1024
    first = json.loads(evidence_queries.PATH.read_text(encoding="utf-8"))
    second = json.loads(evidence_queries.CHANGED.read_text(encoding="utf-8"))
    assert (len(first["queries"]), len(second["queries"])) == (6, 170)
    assert evidence_queries.CHANGED.stat().st_size < 1_100_000


@pytest.mark.parametrize("field,value", [
    ("index_revision", 2), ("settings_sha256", "0" * 64), ("model", {"model": "another"}), ("schema", "evidence-queries/1"), ("index_schema", "v4"),
])
def test_the_second_file_of_vectors_counts_only_for_the_same_index_settings_and_model(field, value, monkeypatch, tmp_path) -> None:
    body = json.loads(evidence_queries.CHANGED.read_text(encoding="utf-8"))
    path = tmp_path / "changed.json"
    monkeypatch.setattr(evidence_queries, "CHANGED", path)
    path.write_text(json.dumps(body), encoding="utf-8")
    assert len(evidence_queries.load().body["queries"]) == 176
    path.write_text(json.dumps({**body, field: value}), encoding="utf-8")
    assert len(evidence_queries.load().body["queries"]) == 6


def test_a_vector_is_packed_without_loss_or_refused() -> None:
    first = json.loads(evidence_queries.PATH.read_text(encoding="utf-8"))["queries"][0]["vector"]
    assert evidence_queries.unpacked(evidence_queries.packed(first)) == first
    with pytest.raises(ValueError, match="float32"):
        evidence_queries.packed([0.1])
