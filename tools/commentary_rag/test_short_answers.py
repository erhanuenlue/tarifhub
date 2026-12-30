"""What the answers to the 174 changed positions say at their top since 25 December 2026, offline from recorded inputs.

The expectations come from Erhan's sheet, his answers and his message of that day, and from erwartet.json, which a script
outside this repository computed from both workbooks (docs/evidence/2026-12-25-short-answers/): never from the answer. Three
of the rules have one position each in this comparison, so they are tried here on every other row they could meet: every list
of position numbers of both workbooks, and thirty rows of the July list as if January did not hold them.

The six prepared answers are held to a recording made before the first change of these rules (evidence_prepared.json). Only a
new judgement of Erhan's changes that recording, or the one of the page (apps/tarifguard/tests/fixtures/prepared-answers.json).
"""

from __future__ import annotations

import collections
import copy
import functools
import hashlib
import json
import random
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import evidence_answer as ea
import evidence_coverage
import evidence_fixtures
import evidence_forms as forms
import evidence_order
import test_all_changed_positions as recorded_all
import test_evidence_block1 as block1
from test_agent_route import Provider, reply

recorded, api = recorded_all.recorded, recorded_all.api  # the fixtures of the API over the same inputs
INPUTS, FIRST, SECOND, JAN, JUL, KEY = (getattr(recorded_all, n) for n in ("INPUTS", "FIRST", "SECOND", "JAN", "JUL", "KEY"))
grants, changed_inputs = recorded_all.grants, recorded_all.changed_inputs
FOLDER = evidence_fixtures.CHANGED_APPROVALS.parents[1] / "2026-12-25-short-answers"
SHEET, SAID, WANTED = (json.loads((FOLDER / f"{n}.json").read_text(encoding="utf-8")) for n in ("kurzfassung-fragen", "kurzfassung-urteil-erhan", "erwartet"))
MESSAGE = (FOLDER / "kurzfassung-nachricht-erhan.md").read_text(encoding="utf-8").replace("‹", "«").replace("›", "»")
QUESTIONS = {q["id"]: q for q in SHEET["questions"]}
CHOICE = {q: a["wahl"] for q, a in SAID["answers"].items()}
THIRD = SHEET["sheet"]
FORMS = {f["form"]: f for f in SECOND["forms"] if f["status"] == "approved"}
NUMBER = r"\d{4}\.\d{2}"
P13 = ("In der Excel-Spalte «Gynäkologie und Geburtshilfe» steht ab 1. Juli 2026 «Ja» statt «Oui». Die Bedeutung bleibt gleich. "
       "Im PDF ist das Fachgebiet in beiden Fassungen aufgeführt.")
P12 = ("Der Schreibfehler in Ziffer 1 der Bemerkungen wurde nur in der Excel-Datei korrigiert. Dort steht neu «Hochdurchsatz-Sequenzierung» "
       "statt «Hochdurchsatz-sSequenzierung». Im PDF per 1. Januar 2026 stand es schon richtig.")


@functools.cache
def _committed(*positions: str) -> ea.EvidenceAnswer:
    return recorded_all.answer(*positions)


def answer(*positions: str, **given) -> ea.EvidenceAnswer:
    """The answer to a question; from the committed inputs and approvals it is built once for all tests."""
    return recorded_all.answer(*positions, **given) if given else _committed(*sorted(positions))


def block(position: str, **given) -> ea.PositionBlock:
    (found,) = answer(position, **given).positions
    return found


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def top(position: str, **given) -> list[ea.Statement]:
    """The statements of the overview that an approved form gives."""
    return [s for s in answer(position, **given).overview.statements if s.form in forms.WORDING]


def general(position: str, **given) -> list[str]:
    return [s.text for s in answer(position, **given).overview.statements if s.form == "text_changed"]


def second(change) -> dict:
    """The approvals with the second file changed."""
    body = copy.deepcopy(SECOND)
    change(body)
    return grants(body)


def of_form(body: dict, form: str) -> dict:
    return next(f for f in body["forms"] if f["form"] == form and f["status"] == "approved")


def row(body: dict, row_id: str) -> dict:
    return next(r for r in [*body["rows"], *body["notices"]] if r["row_id"] == row_id)


# --- the approvals --------------------------------------------------------------------------------------


def test_the_four_files_are_the_ones_handed_over() -> None:
    for line in (FOLDER / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split()
        assert hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == digest


def test_the_file_holds_exactly_his_answers() -> None:
    assert ea.second_problem(FIRST, SECOND) is None and SECOND["short_answers"] == THIRD
    assert {q: c for q, c in CHOICE.items() if c != "ja"} == {"P8": "B", "P9": "beide", "P13": "nein", "P14": "nein"}
    new = [r for r in SECOND["rows"] if r["sheet"] == THIRD]
    wanted = [(q, p) for q in ("P1", "P2", "P3", "P5", "P7") for p in QUESTIONS[q]["positionen"]] + 2 * [("P9", p) for p in QUESTIONS["P9"]["positionen"]]
    assert sorted((r["question"], *r["target"]) for r in new) == sorted(wanted) and len(new) == 269
    assert {r["status"] for r in new} == {"approved"} and all(r["role"] == QUESTIONS[r["question"]]["rolle"] for r in new)
    assert sum(r["status"] == "approved" for r in SECOND["rows"] if r["sheet"] != SECOND["second_round"]) == 541 + 269
    spans = {q["id"]: [{k: s[k] for k in new[0]["segments"][0]} for s in q["segmente"]] for q in SHEET["questions"]}
    for r in new:
        n = int(r["row_id"].split("-")[1]) - 1 if r["question"] == "P9" else 0
        assert r["segments"] == (spans["P9"][n : n + 1] if r["question"] == "P9" else spans[r["question"]])
        assert r["text_sha256"] == QUESTIONS[r["question"]]["text_sha256"][n]


def test_the_forms_are_his_and_his_two_refusals_stand_beside_his_own_words() -> None:
    with_form = [q for q in SHEET["questions"] if q["form"] and q["id"] != "P16"]
    status = [(f["question"], f["form"], f["status"], f["positions"]) for f in SECOND["forms"]]
    wanted = []
    for q in with_form:
        if CHOICE[q["id"]] == "nein":
            wanted.append((q["id"], q["form"], "nicht zeigen", q["positionen"]))
        wanted.append((q["id"], q["form"], "approved", q["positionen"]))
    assert status == wanted
    for q in ("P13", "P14"):
        no, yes = [f for f in SECOND["forms"] if f["question"] == q]
        assert no["wording"]["text"] in [k["t"] for k in QUESTIONS[q]["karten"][0]["z"] if k.get("neu")]
        assert yes["in_place_of"] == no["form_id"] and "worded" not in no
        assert "Berechtigung" not in json.dumps(yes["wording"], ensure_ascii=False)
    for f in SECOND["forms"]:
        if "worded" in f:
            assert f["worded"]["date"] == "2026-12-25"
            assert f["worded"]["source_sha256"] == hashlib.sha256((FOLDER / f["worded"]["source"]).read_bytes()).hexdigest()
    assert {f["question"] for f in SECOND["forms"] if "worded" in f} == {"P6", "P8", "P12", "P13", "P14"}
    told = " ".join(MESSAGE.split())
    assert P13 in told and "Der Schreibfehler in Ziffer 1 der Bemerkungen wurde nur in der Excel-Datei korrigiert." in told
    assert "Geänderter Verweis auf die «Bonnes Pratiques» ab dem 1. Juli 2026" in told
    assert top("1374.00")[0].text == "Der BAG-Kommentar nennt eine Kürzung um 10 %. Das ergibt 11.79 Taxpunkte, auf eine Dezimalstelle gerundet 11.8."
    assert top("1374.00")[0].text in told


def test_the_sentence_asked_twice_counts_once_with_its_later_answer() -> None:
    assert row(SECOND, "F05-1474.10")["status"] == "nicht zeigen" and row(SECOND, "F05-1474.10")["superseded_by"] == ["P5"]
    counts = block("1474.10").check.counts
    assert (counts.found, counts.shown, counts.not_shown) == (3, 3, 0)


@pytest.mark.parametrize("name,spoil", {
    "a form names a prepared position": lambda s: of_form(s, "reference_edition")["positions"].append("1012.00"),
    "a form approved twice": lambda s: s["forms"].append({**of_form(s, "sr_number"), "form_id": "again"}),
    "a form the code does not know": lambda s: of_form(s, "sr_number").update(form="another"),
    "two forms with one ID": lambda s: s["forms"][0].update(form_id=s["forms"][1]["form_id"]),
    "forms that are no list": lambda s: s.update(forms={"P8": 1}),
    "an editorial note that names a change": lambda s: row(s, "P7-1653.00").update(changes=row(s, "N7-satz-1653.00")["changes"]),
    "an editorial note bound to nothing": lambda s: row(s, "P7-1653.00").pop("contents"),
    "an editorial note without its form": lambda s: row(s, "P7-1653.00").pop("form"),
    "another role without a change": lambda s: row(s, "P5-1474.10").update(changes=[], bound=[]),
    "another role bound to the table of contents": lambda s: row(s, "P5-1474.10").update(contents={"lines": []}),
}.items())
def test_a_file_that_goes_beyond_the_rules_grants_nothing(name, spoil) -> None:
    body = copy.deepcopy(SECOND)
    spoil(body)
    assert ea.second_problem(FIRST, body), name
    assert ea.merged(FIRST, body) == recorded_all.WITHOUT_SECOND


# --- the statements at the top ----------------------------------------------------------------------------


@pytest.mark.parametrize("position", sorted(WANTED["positions"]))
def test_each_answer_says_at_its_top_what_the_second_opinion_expects(position) -> None:
    wanted = WANTED["positions"][position]
    built = answer(position)
    shown = [
        {k: v for k, v in {"form": s.form, "text": s.text, "label": s.heading, "before": s.before, "after": s.after, "note": s.note and s.note.code}.items() if v}
        for s in built.overview.statements if s.form in forms.WORDING
    ]
    expected = []
    for t in wanted["top"]:
        one = {k: t[k] for k in ("form", "text", "label", "before", "after", "note") if t.get(k)}
        if t["form"] == "new_position_columns":
            one["label"] = t["column"]
        expected.append(one)
    assert sorted(shown, key=str) == sorted(expected, key=str)
    (own,) = built.positions
    rows = {c.approval.split(":", 1)[1].rsplit("-", 1)[0] for c in recorded_all.cards(own) if c.approval.startswith(THIRD)}
    assert rows == {r for q in wanted.get("sentences", []) for r in (["P9-1", "P9-2"] if q == "P9" else [q])}
    # one new statement or sentence at the top for each question named there, and no other
    asked = {s.form_approval.split(":")[1].split("-")[0] for s in built.overview.statements if s.form_approval} | {r.split("-")[0] for r in rows}
    assert asked == set(wanted["questions"])
    if any(t["form"] == "percent_of_commentary" for t in wanted["top"]):
        (percent,) = [t for t in wanted["top"] if t["form"] == "percent_of_commentary"]
        assert [s.text for s in built.overview.statements][:2] == [percent["follows"], percent["text"]]


def test_a_change_that_a_form_names_has_no_general_sentence_and_the_eight_others_keep_theirs() -> None:
    kept = {p: general(p) for p in INPUTS["briefs"] if general(p)}
    assert sorted(kept) == ["1012.00", "1013.00", "1281.10", "1288.00", "1653.00", "1744.00", "1745.00"]
    assert set(sum(kept.values(), [])) == {
        "Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Bemerkungen»: «01.02.2022» wird durch «01.02.2026» ersetzt."}


def test_what_changes_in_substance_stands_before_the_corrections_and_what_concerns_the_workbook_alone() -> None:
    order = ["value", "percent_of_commentary", "new_position_columns", "reference_edition", "position_set", "cumulation_limit",
             "text_changed", "sr_number", "double_word", "spelling_workbook_only", "language_workbook_only"]
    for position in INPUTS["briefs"]:
        ranks = [0 if (f := s.form).startswith("value") else order.index(f) for s in answer(position).overview.statements if s.form in order or s.form.startswith("value")]
        assert ranks == sorted(ranks), position
    assert [s.form for s in top("6279.56")] == ["reference_edition", "sr_number", "spelling_workbook_only"]


def test_the_rule_for_sequencing_alone_never_stands_as_a_general_one() -> None:
    """The 56 conditional positions one by one, told by the July cell itself."""
    conditional = set()
    for position, brief in INPUTS["briefs"].items():
        for t in brief["item"]["text_changes"]:
            if t["column"] != "Bemerkungen" or "Bonnes Pratiques" not in t["to_text"]:
                continue
            (about,) = [line for line in re.split(r"\n(?=\s*\d+\.)", t["to_text"]) if "Bonnes Pratiques" in line]
            only = "Bei Durchführung" in about
            (said,) = [s for s in top(position) if s.form == "reference_edition"]
            assert ("für die Hochdurchsatz-Sequenzierung" in said.text) == only, position
            assert ("Ziffer" in said.text) == bool(re.match(r"\s*\d+\.", about)), position
            conditional |= {position} if only else set()
    assert len(conditional) == 56
    assert sum("Ziffer" not in s.text for p in conditional for s in top(p) if s.form == "reference_edition") == 46


def test_his_words_stand_character_for_character_at_7_1_and_10_positions() -> None:
    said = collections.defaultdict(list)
    for p in INPUTS["briefs"]:
        for s in top(p):
            said[s.form].append((p, s.text))
    assert [t for _, t in said["spelling_workbook_only"]] == 7 * [P12]
    assert said["language_workbook_only"] == [("1762.00", P13)]
    assert sorted(p for p, _ in said["percent_of_commentary"]) == sorted(QUESTIONS["P14"]["positionen"]) and len(said["percent_of_commentary"]) == 10
    assert {p for p, t in said["percent_of_commentary"] if "gerundet" not in t} == {"1245.00", "1749.00", "3333.00"}
    assert dict(said["percent_of_commentary"])["1749.00"] == "Der BAG-Kommentar nennt eine Kürzung um 20 %. Das ergibt 18 Taxpunkte."


def test_no_text_that_code_writes_speaks_of_a_right() -> None:
    written = json.dumps([forms.WORDING, ea.NOTICES, ea.PICKER_NOTE, ea.DIFFERENCE_TEXTS, ea.ROLE_HEADINGS], ensure_ascii=False)
    written += " ".join(s.text for p in INPUTS["briefs"] for s in top(p) if s.heading is None)
    assert not re.search(r"(?i)berechtig|anspruch|anrecht|befugnis|dürfen|darf", written)


# --- each form fails closed: a changed character, a «nein», a position not in the list, a page that prints otherwise ----


def cell(position: str, column: str, side: str, change) -> tuple[dict, dict]:
    """The inputs and the approvals with one cell reading otherwise everywhere alike: only the rule of the form can notice."""
    edition = JAN if side == "from" else JUL

    def one(inputs):
        (t,) = [t for t in inputs["briefs"][position]["item"]["text_changes"] if t["column"] == column]
        held = inputs["rows"][f"{inputs['documents'][f'full_list_xlsx/{edition}'][0]}/{position}"][column]
        assert change(held[1]) != held[1]
        t[f"{side}_text"] = held[1] = change(held[1])

    def bound(body):
        inputs = changed_inputs(one)
        (t,) = [t for t in inputs["briefs"][position]["item"]["text_changes"] if t["column"] == column]
        for r in [*body["rows"], *body["notices"]]:
            for b in r["bound"] if r["target"] == [position] else []:
                if b["field"] == f"text:{column}":
                    b.update(before_sha256=sha(t["from_text"]) if t["from_text"] else None, after_sha256=sha(t["to_text"]) if t["to_text"] else None)

    return {"inputs": changed_inputs(one), "approvals": second(bound)}


EXAMPLES = {
    "reference_edition": ("6206.56", "Bemerkungen"), "sr_number": ("6107.35", "Limitationen"), "double_word": ("6500.53", "Limitationen"),
    "spelling_workbook_only": ("6279.56", "Bemerkungen"), "language_workbook_only": ("1762.00", "Gynäkologie und Geburtshilfe"),
    "cumulation_limit": ("4707.10", "Kumulierbarkeit"), "position_set": ("1777.00", "Kumulierbarkeit"),
}


@pytest.mark.parametrize("form", EXAMPLES)
def test_any_character_of_the_named_item_changed_gives_back_the_general_sentence(form) -> None:
    """Not one chosen character but one of every kind of place: each word of the item, spoiled in turn in one of its letters."""
    position, column = EXAMPLES[form]
    texts = {t["column"]: (t["from_text"] or "", t["to_text"] or "") for t in INPUTS["briefs"][position]["item"]["text_changes"]}
    before, after = texts[column]
    item = forms.changed_item(before, after)
    old, new = (item[1], item[2]) if item else (before, after)
    at = after.index(new)
    assert form in [f for f, _ in forms.text_forms(column, before, after, position)]
    for m in re.finditer(r"\w+", new):
        if m.start() < 3 and item:
            continue  # the number of the item itself
        letter = "x" if new[m.start()] != "x" else "y"
        spoiled = f"{after[: at + m.start()]}{letter}{after[at + m.start() + 1 :]}"
        kinds = [f for f, _ in forms.text_forms(column, before, spoiled, position)]
        assert form not in kinds, f"{m.group()!r} spoiled"
    if old:
        assert form not in [f for f, _ in forms.text_forms(column, before + " Neu.", after, position)]


@pytest.mark.parametrize("form,side,change", [
    ("reference_edition", "to", lambda t: t.replace("Kapiteln 4 bis 8", "Kapiteln 4 bis 9")),
    ("double_word", "to", lambda t: t.replace("klinischer", "klinischen")),
    ("cumulation_limit", "to", lambda t: t.replace("4707.20", "4707.21")),
    ("position_set", "to", lambda t: t + " bis 1780.00"),
])
def test_a_changed_cell_gives_back_the_general_sentence_with_its_date(form, side, change) -> None:
    position, column = EXAMPLES[form]
    given = cell(position, column, side, change)
    assert form not in [s.form for s in top(position, **given)]
    (said,) = [t for t in general(position, **given) if column in t]
    assert said == f"Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «{column}»."


@pytest.mark.parametrize("form", list(forms.WORDING))
def test_a_no_a_position_not_in_the_list_and_another_wording_take_the_form_away(form) -> None:
    entry = FORMS[form]
    position = {"position_set": "1474.10", "reference_edition": "6299.61", "sr_number": "6299.61"}.get(form, entry["positions"][-1])

    def stated(**given) -> set:
        built = answer(position, **given)
        cards = recorded_all.cards(built.positions[0])
        return {s.form for s in built.overview.statements} | {c.form for c in cards} | ({"percent_of_commentary"} if any(c.table for c in cards) else set())

    assert form in stated()
    other = {k: v + " " for k, v in entry["wording"].items()}
    for spoil in (
        lambda s: of_form(s, form).update(status="nicht zeigen"), lambda s: of_form(s, form)["positions"].remove(position),
        lambda s: of_form(s, form).update(wording=other), lambda s: of_form(s, form).update(comparison_key="0" * 64),
        lambda s: s["forms"].remove(of_form(s, form)),
    ):
        assert form not in stated(approvals=second(spoil))


def pages(page: int, change) -> dict:
    def one(inputs):
        for k in inputs["pages"]:
            if k.endswith(f"/{page}"):
                inputs["pages"][k] = change(list(inputs["pages"][k]))
    return changed_inputs(one)


def test_the_spelling_needs_the_january_page_of_the_position_with_the_right_spelling_alone() -> None:
    right, wrong = forms.RIGHT_SPELLING, forms.WRONG_SPELLING
    assert [(s.kind, s.edition, s.page) for s in top("6279.56")[-1].sources][-1] == ("full_list_pdf", JAN, 847)
    for change in (
        lambda w: [wrong if x == right else x for x in w], lambda w: [*w, wrong], lambda w: [*w, "Hochdurchsatz-", "sSequenzierung"],
        lambda w: [x for x in w if x != right], lambda w: ["6287.56", *w],
    ):
        shown = top("6279.56", inputs=pages(847, change))
        assert [s.form for s in shown] == ["reference_edition", "sr_number"]
        assert general("6279.56", inputs=pages(847, change)) == []
    gone = changed_inputs(lambda i: i["documents"][f"full_list_pdf/{JAN}"].__setitem__(0, "0" * 64))
    assert "spelling_workbook_only" not in [s.form for s in top("6279.56", inputs=gone)]


def test_the_language_needs_the_title_in_its_column_on_both_lists_and_not_the_limitation_above() -> None:
    (said,) = top("1762.00")
    (jan, jul) = [s for s in said.sources if s.kind == "full_list_pdf"]
    assert [(s.edition, s.page, s.find, s.occurrence) for s in (jan, jul)] == [(e, 608, ["Gynäkologie und Geburtshilfe"], 1) for e in (JAN, JUL)]

    def last(words):
        return max(i for i in range(len(words)) if words[i : i + 3] == ["Gynäkologie", "und", "Geburtshilfe"])

    for change in (
        lambda w: [*w[: last(w)], "Nein", *w[last(w) + 3 :]],
        lambda w: [*w[: last(w)], "Dermatologie", "und", "Venerologie", *w[last(w) + 3 :]],
        lambda w: [*w[: last(w)], "Nein", "Gynäkologie", "und", "Geburtshilfe", *w[last(w) + 3 :]],  # one column further right
    ):
        inputs = pages(608, change)
        assert "Geburtshilfe" in next(v for k, v in inputs["pages"].items() if k.endswith("/608"))  # the limitation still says it
        assert top("1762.00", inputs=inputs) == []
        assert general("1762.00", inputs=inputs) == ["Der Text ändert sich in der Spalte «Gynäkologie und Geburtshilfe»: «Oui» wird durch «Ja» ersetzt."]


def test_the_percentage_is_the_commentarys_and_its_result_the_published_value() -> None:
    assert forms.percent_said("13.1", "11.8", "10").endswith("Das ergibt 11.79 Taxpunkte, auf eine Dezimalstelle gerundet 11.8.")
    assert forms.percent_said("9", "8.1", "10").endswith("Das ergibt 8.1 Taxpunkte.")
    assert forms.percent_said("8.5", "7.7", "10").endswith("Das ergibt 7.65 Taxpunkte, auf eine Dezimalstelle gerundet 7.7.")  # half up
    for before, after, percent in (("13.1", "11.8", "20"), ("13.1", "11.8", "8"), ("13.1", "11.7", "10"), ("13.1", "11.79", "10"), ("13.1", "13.1", "0"),
                                   ("13.1", "0", "100"), ("13.1", "11.8", ""), ("13.1", "11.8", "zehn")):
        assert forms.percent_said(before, after, percent) is None, (before, after, percent)
    assert forms.table_row("Vitamin D 1006.00 20", "1006.00") == ("Vitamin D", "1006.00", "20")
    for bad in ("Vitamin D 1006.00", "Vitamin D 1006.00 20 10", "Vitamin D 1245.00 20", "1006.00 20", "Vitamin D 1006.00 20 %"):
        assert forms.table_row(bad, "1006.00") is None


def test_the_table_stands_in_its_three_columns_and_its_text_stays_what_is_approved() -> None:
    for position in QUESTIONS["P14"]["positionen"]:
        (card,) = [c for c in recorded_all.cards(block(position)) if c.table]
        plain = next(c for c in recorded_all.cards(block(position, approvals={**recorded_all.GRANTS, "forms": []})) if c.approval == card.approval)
        assert plain.table is None and plain.text == card.text
        assert card.table.head == ["Bezeichnung", "Pos.-Nr.", "Kürzung um (in %)"] and " ".join(card.table.row) == card.text.split("\n")[-1]
        assert card.table.row[1] == position and card.table.left_out == ("\n…\n" in card.text)


# --- what restricts a statement stands with it, or neither -------------------------------------------------


def test_the_sentence_on_plgf_stands_with_the_limitation_or_not_at_all() -> None:
    sentence = "Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet werden."
    limitation = INPUTS["briefs"]["1474.10"]["item"]["text_changes"][0]["to_text"]
    elements = block("1474.10").elements
    at = next(i for i, e in enumerate(elements) if e.kind == "commentary" and e.text == sentence)
    assert (elements[at - 1].kind, elements[at - 1].column) == ("text", "Limitationen")
    assert elements[at].list_text.model_dump()["text"] == limitation and elements[at].list_text.lead == QUESTIONS["P5"]["karten"][0]["z"][1]["t"]
    assert elements[at].list_text.source.cells == ["I313"]
    empty = cell("1474.10", "Limitationen", "to", lambda _: "")
    other = changed_inputs(  # the workbook alone holds another limitation than the one he read
        lambda i: i["rows"][f"{i['documents'][f'full_list_xlsx/{JUL}'][0]}/1474.10"]["Limitationen"].__setitem__(1, "Nur für Spitäler."))
    for given in (empty, {"inputs": other}, {"approvals": second(lambda s: of_form(s, "list_text_below").update(status="nicht zeigen"))}):
        shown = block("1474.10", **given)
        assert sentence not in shown.model_dump_json()
        assert not [e for e in shown.elements if e.kind == "commentary" and e.list_text]
    card = elements[at].model_dump()
    for part in ("list_text", "form"):
        with pytest.raises(ValueError):
            ea.CommentaryCard(**{**card, part: None})
    # and the card cannot stand anywhere else than under the card of that text
    built = answer("1474.10")
    moved = [elements[0], elements[at], *elements[1:at], *elements[at + 1 :]]
    with pytest.raises(ValueError):
        ea.EvidenceAnswer(**{**built.model_dump(by_alias=True), "positions": [{**built.positions[0].model_dump(), "elements": moved}]})


def test_the_limitation_beside_plgf_is_quoted_by_no_link() -> None:
    def quoting(body):
        row(body, "F19-1474.10")["bridges"][0]["segments"] = row(body, "P5-1474.10")["segments"]
    shown = block("1474.10", approvals=second(quoting))
    assert not [b for c in recorded_all.cards(shown) for b in c.bridges if b.text and "kann nicht mehr für PlGF" in b.text]


def test_the_second_sentence_on_1474_never_stands_without_the_first() -> None:
    rest = "Sie ist auch nicht mit der Position 1474.10"
    for position in INPUTS["briefs"]:
        for c in recorded_all.cards(block(position)):
            for text in [c.text, *(b.text or "" for b in c.bridges)]:
                assert rest not in text or text.index("Die Position 1779.00 ist nicht kumulierbar") < text.index(rest)
    # the approval binds both parts as one text: with either one taken away or spoiled, neither is shown
    for spoil in (lambda s: s["segments"].pop(0), lambda s: s["segments"].pop(1), lambda s: s["segments"][0].update(sha256="0" * 64)):
        shown = block("1779.00", approvals=second(lambda s, spoil=spoil: spoil(row(s, "P2-1779.00"))))
        assert not [c for c in recorded_all.cards(shown) if "nicht kumulierbar mit der Position" in c.text or rest in c.text]


NOTED = sorted(recorded_all.SIX)


@pytest.mark.parametrize("position", NOTED)
def test_a_correction_whose_files_disagree_stands_with_its_note_or_not_as_one(position) -> None:
    built = answer(position)
    (said,) = [s for s in built.overview.statements if s.form == "sr_number"]
    assert said.note.text == recorded_all.SIX[position][0]
    text, question, where = recorded_all.SIX[position]
    entry = row(SECOND, f"{question}-hinweis-{position}")
    for at in range(len(where)):
        files = copy.deepcopy(entry["files"])
        files[at]["document_sha256"] = "0" * 64
        shown = answer(position, approvals=second(lambda s, f=files: row(s, entry["row_id"]).update(files=f)))
        assert "sr_number" not in [s.form for s in shown.overview.statements] and text not in shown.model_dump_json()
    # in the object the two cannot stand apart: neither twice nor the note beside its statement
    note = next(e for e in block(position, approvals={**recorded_all.GRANTS, "forms": []}).elements if e.kind == "notice" and e.code == said.note.code)
    doubled = [{**built.positions[0].model_dump(), "elements": [*built.positions[0].elements, note]}]
    with pytest.raises(ValueError):
        ea.EvidenceAnswer(**{**built.model_dump(by_alias=True), "positions": doubled})


def test_the_editorial_note_stands_with_its_line_on_the_files_and_needs_the_two_lines_of_the_contents() -> None:
    (card,) = [c for c in recorded_all.cards(block("1653.00")) if c.role == "redaktionell"]
    asked = QUESTIONS["P7"]["karten"][0]
    assert (card.role_heading, card.text, card.note.text) == (asked["h"], asked["z"][0]["t"], asked["z"][1]["t"])
    assert card.changes == [] and card.about is None
    assert [(s.kind, s.edition, s.page or s.cells) for s in card.note.sources] == [
        ("full_list_pdf", JAN, 21), ("full_list_pdf", JUL, 21), ("full_list_xlsx", JAN, ["D446"]), ("full_list_xlsx", JUL, ["D446"])]
    contents = row(SECOND, "P7-1653.00")["contents"]
    jan, jul = (one["prints"] for one in contents["lines"])
    designation = lambda i, e: i["rows"][f"{i['documents'][f'full_list_xlsx/{e}'][0]}/1653.00"]["Bezeichnung"]  # noqa: E731
    for given in (
        {"approvals": second(lambda s: row(s, "P7-1653.00")["contents"]["lines"][1].update(prints=jan))},
        {"approvals": second(lambda s: row(s, "P7-1653.00")["contents"]["lines"].reverse())},
        {"inputs": pages(21, lambda w: [*w, *jan.split()] if "KEL1-Phänotyp," in w else w)},
        {"inputs": pages(21, lambda w: [x for x in w if x != "1653.00"])},
        {"inputs": pages(21, lambda w: [x for x in w if x != "Kell"])},
        {"inputs": changed_inputs(lambda i: designation(i, JUL).__setitem__(1, "Rhesus"))},
        {"inputs": changed_inputs(lambda i: i["documents"].pop(f"full_list_pdf/{JUL}"))},
    ):
        shown = block("1653.00", **given)
        assert not [c for c in recorded_all.cards(shown) if c.role == "redaktionell"] and card.note.text not in shown.model_dump_json()
        assert "approval_void" in recorded_all.codes(shown)
    assert jan != jul
    with pytest.raises(ValueError):
        ea.CommentaryCard(**{**card.model_dump(), "note": None})


def test_the_object_refuses_a_statement_its_own_cards_do_not_give() -> None:
    def rebuilt(position: str, change) -> dict:
        data = answer(position).model_dump(mode="json", by_alias=True)
        change(data["overview"]["statements"], data)
        return data

    said = lambda statements, form: next(s for s in statements if s["form"] == form)  # noqa: E731
    spoils = {
        "a conditional rule as a general one": ("6206.56", lambda s, _: said(s, "reference_edition").update(
            text=said(s, "reference_edition")["text"].replace(" für die Hochdurchsatz-Sequenzierung", ""))),
        "another item": ("6299.61", lambda s, _: said(s, "sr_number").update(text=said(s, "sr_number")["text"].replace("Ziffer 3", "Ziffer 2"))),
        "before and after exchanged": ("6299.61", lambda s, _: said(s, "reference_edition").update(
            before="Version 2 vom Januar 2026, Kapitel 4 bis 8", after="Dezember 2014")),
        "a kept number shown as new": ("1474.10", lambda s, _: s[2].update(text=s[2]["text"].replace("mit 1779.00", "mit 1525.00"))),
        "a kept number shown as new in the card": ("1474.10", lambda _, d: d["positions"][0]["elements"][3]["difference"]["sets"].update(
            added=["1525.00", "1779.00"], kept=["1526.00"])),
        "another percentage": ("1374.00", lambda s, _: s[1].update(text="Der BAG-Kommentar nennt eine Kürzung um 20 %. Das ergibt 10.48 Taxpunkte, auf eine Dezimalstelle gerundet 10.5.")),
        "another limit": ("4707.10", lambda s, _: s[1].update(text=s[1]["text"].replace("maximal 13", "maximal 12"))),
        "a statement without its approval": ("4707.10", lambda s, _: s[1].pop("form_approval")),
        "a computed statement that does not say so": ("4707.10", lambda s, _: s[1].update(label=None)),
        "an official text called computed": ("1779.00", lambda s, _: s[1].update(label="berechnet")),
        "a heading of another column": ("1779.00", lambda s, _: s[1].update(heading="Bemerkungen")),
        "a note under the wrong statement": ("6299.61", lambda s, _: said(s, "reference_edition").update(note=said(s, "sr_number").pop("note"))),
        "another item on the card": ("6299.61", lambda _, d: d["positions"][0]["elements"][1]["item"].update(number="2")),
    }
    for name, (position, spoil) in spoils.items():
        ea.EvidenceAnswer.model_validate(rebuilt(position, lambda *_: None))
        with pytest.raises(ValueError):
            ea.EvidenceAnswer.model_validate(rebuilt(position, spoil))
            raise AssertionError(name)


# --- position numbers are a set ----------------------------------------------------------------------------

LISTS = {k: cell_[1] for k, cell_ in INPUTS["lists"].items()}
PURE = {k: t for k, t in LISTS.items() if re.fullmatch(rf"\s*nicht kumulierbar mit\s+{NUMBER}(?:(?:,\s*| und ){NUMBER})*\.?\s*", t, re.IGNORECASE)}


def paired(text: str) -> str | None:
    """Two position numbers that a text sets against each other, or None: an arrow, «ersetzt», «statt», «wird zu»."""
    found = re.search(rf"{NUMBER}[^\n]{{0,60}}?(?:→|wird durch|wurde zu|statt|anstelle)[^\n]{{0,60}}?{NUMBER}", text)
    return found.group() if found else None


def difference_holds_no_pair(before: str, after: str) -> ea.TextDifference:
    d = ea.word_difference(before, after)
    assert not [r for r in d.runs if re.search(NUMBER, r.before + r.after)]
    return d


def test_the_recorded_lists_are_the_354_pure_ones_and_the_182_others() -> None:
    jan, jul = (INPUTS["documents"][f"full_list_xlsx/{e}"][0] for e in (JAN, JUL))
    count = lambda cells: [sum(k.startswith(d) for k in cells) for d in (jan, jul)]  # noqa: E731
    assert (count(LISTS), count(PURE)) == ([267, 269], [176, 178])
    assert all(forms.position_list(t) for t in PURE.values())
    assert not [t for k, t in LISTS.items() if k not in PURE and forms.position_list(t) is not None]


@pytest.mark.parametrize("name", ["added", "removed", "exchanged", "reordered", "other separators", "from nothing", "to nothing"])
def test_two_lists_are_compared_by_what_was_added_and_removed(name) -> None:
    """Every pure list of both workbooks, changed in one known way: the sets are exactly that, and no two numbers are paired."""
    pick = random.Random(47)
    pool = sorted({n for t in PURE.values() for n in re.findall(NUMBER, t)})
    for text in PURE.values():
        numbers = re.findall(NUMBER, text)
        begin = re.match(r"\s*\w+ \w+ \w+\s+", text).group()
        new, gone, now = [], [], list(numbers)
        if name in ("added", "exchanged"):
            new = pick.sample([n for n in pool if n not in numbers], pick.randint(1, 3))
        if name in ("removed", "exchanged"):
            gone = pick.sample(numbers, pick.randint(1, len(numbers)))
            if name == "removed" and len(gone) == len(numbers):
                gone = gone[1:]  # an empty list is no list of numbers
        now = [n for n in numbers if n not in gone] + new
        pick.shuffle(now)
        spell = lambda ns, sep: begin + (sep.join(ns[:-1]) + (" und " if sep != "; " else "; ") if len(ns) > 1 else "") + ns[-1]  # noqa: E731
        before, after = text, spell(now, pick.choice([", ", ",", "; ", ",\n"]) if name == "other separators" else ", ")
        if name == "from nothing":
            before, after, new, gone = "", text, numbers, []
        if name == "to nothing":
            before, after, new, gone = text, "", [], numbers
        d = difference_holds_no_pair(before, after)
        if forms.norm(before) == forms.norm(after):
            assert d.state == "same_words"
            continue
        kept = [n for n in numbers if n not in gone] if before and after else []
        assert (d.state, d.runs, d.text) == ("sets", [], None)
        assert (set(d.sets.added), set(d.sets.kept), set(d.sets.removed)) == (set(new), set(kept), set(gone))
        assert len(d.sets.added + d.sets.kept + d.sets.removed) == len(set(numbers) | set(new))
        stated = [forms.said(f, s, day="1. Juli 2026", start="1. Januar 2026", end="1. Juli 2026") for f, s in forms.text_forms("Kumulierbarkeit", before, after, "9999.99")]
        assert len(stated) == (1 if new and not gone else 0)  # no sentence is approved for a removed exclusion
        for s in stated:
            told, _, rest = s["text"].partition(". Unverändert")
            assert set(re.findall(NUMBER, told)) == set(new) and set(re.findall(NUMBER, rest)) == set(kept)
            assert paired(s["text"]) is None


def test_every_other_cell_with_numbers_gives_no_set_and_no_arrow() -> None:
    pick = random.Random(48)
    pool = sorted({n for t in PURE.values() for n in re.findall(NUMBER, t)})
    others = {t for k, t in LISTS.items() if k not in PURE}
    assert len(others) > 5
    for text in others:
        for _ in range(4):
            old = pick.choice(re.findall(NUMBER, text))
            for after in (text.replace(old, pick.choice(pool)), text.replace(old, f"{old}, {pick.choice(pool)}"), text.replace(f"{old}", "Kapitel B2"),
                          text.replace("ulierbar mit", "ulierbar, auch ohne")):
                for column in ("Kumulierbarkeit", "Limitationen", "Bemerkungen", "Bezeichnung"):
                    d = difference_holds_no_pair(text, after)
                    assert d.sets is None and "position_set" not in [f for f, _ in forms.text_forms(column, text, after, "9999.99")]
                    assert d.state != "runs" or not re.search(NUMBER, json.dumps(d.model_dump()))
                    # and the texts stand whole, no single item before and after
                    assert after == text or ea.item_of(text, after) is None or old not in ea.item_of(text, after).before
        for given in (("", text), (text, "")):
            assert difference_holds_no_pair(*given).state in ("filled", "emptied")
    # one list and another text: no set either
    assert ea.word_difference("Nicht kumulierbar mit 1525.00", "Nur kumulierbar mit 1779.00").sets is None
    assert difference_holds_no_pair("Siehe Position 1525", "Siehe Position 1779").state == "several"
    assert ea.word_difference("gültig ab 01.02.2022", "gültig ab 01.02.2026").runs == [ea.WordRun(before="01.02.2022", after="01.02.2026")]


def test_no_text_of_any_answer_sets_two_position_numbers_against_each_other() -> None:
    questions = [[p] for p in INPUTS["briefs"]] + [["1368.00", "4700.00"], ["1012.00", "1745.00"]]
    texts = 0
    for asked in questions:
        body = answer(*asked).model_dump(mode="json", by_alias=True)
        stack, found = [body], []
        while stack:
            value = stack.pop()
            if isinstance(value, dict):
                run = (str(value.get("before") or ""), str(value.get("after") or ""))
                if "number" not in value:  # not a whole numbered item
                    assert not (re.search(NUMBER, run[0]) and re.search(NUMBER, run[1])), asked
                stack += value.values()
            elif isinstance(value, list):
                stack += value
            elif isinstance(value, str):
                found.append(value)
        texts += len(found)
        assert [paired(t) for t in found if paired(t)] == [], asked
    assert len(questions) == 176 and texts > 10_000


def test_the_card_of_a_list_shows_the_three_lines_and_a_removed_number_only_there() -> None:
    (_, _, card) = [e for e in block("1474.10").elements if e.kind in ("text", "value")]
    assert card.difference.sets.model_dump() == {"heading": "Nicht kumulierbar mit", "added": ["1779.00"], "kept": ["1525.00", "1526.00"], "removed": []}
    given = cell("1474.10", "Kumulierbarkeit", "to", lambda _: "Nicht kumulierbar mit 1526.00 und 1779.00")
    card = next(e for e in block("1474.10", **given).elements if e.kind == "text" and e.column == "Kumulierbarkeit")
    assert card.difference.sets.removed == ["1525.00"]
    assert general("1474.10", **given) == ["Ab dem 1. Juli 2026 ändert sich der Text in der Spalte «Kumulierbarkeit»."]
    assert [s.column for s in top("1474.10", **given)] == ["Limitationen"]


# --- one numbered item -------------------------------------------------------------------------------------


def test_a_card_shows_the_one_changed_item_and_holds_both_texts_whole() -> None:
    with_item = 0
    for position, brief in INPUTS["briefs"].items():
        cards = {e.column: e for e in block(position).elements if e.kind == "text"}
        for t in brief["item"]["text_changes"]:
            card = cards[t["column"]]
            assert (card.from_text, card.to_text) == (t["from_text"] or "", t["to_text"] or "")
            wanted = next((c.get("item") for c in WANTED["positions"][position]["changes"] if isinstance(c, dict) and c["field"] == f"text:{t['column']}"), None)
            assert (card.item and card.item.number) == wanted, position
            if card.item:
                with_item += 1
                assert card.item.before in card.from_text and card.item.after in card.to_text and card.item.before != card.item.after
                assert card.item.before.startswith(f"{card.item.number}.") and card.item.after.startswith(f"{card.item.number}.")
    assert with_item == 86 + 29


WHOLE_OPEN = "Der Wortlaut unterscheidet sich an mehreren Stellen: beide Fassungen stehen oben ganz"
ITEM_OPEN = (
    "Der Wortlaut unterscheidet sich an mehreren Stellen: oben steht nur die geänderte Ziffer, der ganze Text beider Fassungen lässt sich dort aufklappen"
)


def test_a_card_says_that_both_texts_stand_whole_only_where_they_do() -> None:
    """Beside a single item the whole texts are closed: a reader must not take the item for the cell (6206.56, item 2)."""
    said = collections.defaultdict(set)
    for position in INPUTS["briefs"]:
        for card in (e for e in block(position).elements if e.kind == "text" and e.difference.text):
            said[card.item is not None, card.difference.text].add(position)
    filled = (False, "In der früheren Fassung ist die Zelle leer: der ganze Text ist neu")
    assert {k: len(v) for k, v in said.items()} == {(True, ITEM_OPEN): 86, (False, WHOLE_OPEN): 46, filled: 1}
    assert "6206.56" in said[True, ITEM_OPEN]


def test_neither_sentence_can_stand_in_the_place_of_the_other() -> None:
    for position, own, other in (("6206.56", ITEM_OPEN, WHOLE_OPEN), ("6204.56", WHOLE_OPEN, ITEM_OPEN)):
        card = next(e for e in block(position).elements if e.kind == "text" and e.column == "Bemerkungen")
        assert card.difference.text == own
        states = {text: state for state, text in ea.DIFFERENCE_TEXTS.items()}
        swapped = {**card.difference.model_dump(), "state": states[other], "text": other}
        ea.TextDifference(**swapped)  # a fixed sentence of its own, but not of this card
        with pytest.raises(ValueError):
            ea.TextCard(**{**card.model_dump(), "difference": swapped})
        with pytest.raises(ValueError):
            ea.TextDifference(**{**swapped, "text": own})


def test_the_numbered_items_of_a_cell_are_read_only_where_it_consists_of_them() -> None:
    assert list(forms.numbered_items("1. a\n2.b\n 3. c\nnoch c")) == ["1", "2", "3"]
    assert forms.numbered_items("1. a\n2.b\n 3. c\nnoch c")["3"] == "3. c\nnoch c"
    for text in ("a\n1. b", "2. b\n3. c", "", "01.02.2022 a", "a. b"):
        assert forms.numbered_items(text) is None
    assert list(forms.numbered_items("1. a\n3. c")) == ["1"]  # a number out of turn is text of the item before
    assert forms.changed_item("1. a\n2. b", "1. a\n2. c") == ("2", "2. b", "2. c")
    for old, new in (("1. a\n2. b", "1. x\n2. c"), ("1. a\n2. b", "1. a"), ("1. a\n2. b", "a b"), ("1. a", "1.  a")):
        assert forms.changed_item(old, new) is None


# --- a new position ------------------------------------------------------------------------------------------


def as_new(position: str) -> dict:
    """The inputs as if January did not hold this position: the brief of 1779.00 with its number and tax points."""
    held = INPUTS["whole_rows"][position]

    def change(inputs):
        points = held["TP"][1]
        brief = json.loads(json.dumps(inputs["briefs"]["1779.00"]).replace("1779.00", position))
        brief["records"][0]["tax_points"] = points
        brief["item"]["changes"] = [{**c, "to_value": points} if c["field"] == "tax_points" else c for c in brief["item"]["changes"]]
        for c in [*brief["item"]["checks"], *brief["anchors"]]:
            if c.get("stated"):
                c["stated"] = points
        inputs["briefs"][position] = brief
        inputs["rows"][f"{inputs['documents'][f'full_list_xlsx/{JUL}'][0]}/{position}"] = held
        inputs["lacks"].update({k.replace("1779.00", position): True for k in inputs["lacks"]})

    return changed_inputs(change)


@pytest.mark.parametrize("position", ["1779.00", *INPUTS["whole_rows"]])
def test_every_filled_cell_of_a_new_position_stands_verbatim_and_an_empty_one_nowhere(position) -> None:
    held = INPUTS["whole_rows"].get(position) or INPUTS["rows"][f"{INPUTS['documents'][f'full_list_xlsx/{JUL}'][0]}/1779.00"]
    given = {} if position == "1779.00" else {
        "inputs": as_new(position), "approvals": second(lambda s: of_form(s, "new_position_columns")["positions"].append(position))}
    built = answer(position, **given)
    (new,) = [e for e in built.positions[0].elements if e.kind == "new"]
    shown = [(s.column, s.text, s.sources[0].cells[0]) for s in built.overview.statements if s.form == "new_position_columns"]
    assert [c for c, *_ in shown] == [c for c in ("Limitationen", "Kumulierbarkeit", "Bemerkungen") if (held[c][1] or "").strip()]
    everywhere = shown + [(c.column, c.text, c.cell) for c in new.cells]
    assert sorted(everywhere) == sorted((c, text, where) for c, (where, text) in held.items() if (text or "").strip())
    assert len(held) == 43 and len({c for c, *_ in everywhere}) == len(everywhere)


def test_the_thirty_rows_cover_filled_and_empty_cells_of_every_column_at_the_top() -> None:
    filled = collections.Counter(tuple(bool((r[c][1] or "").strip()) for c in forms.TOP_COLUMNS) for r in INPUTS["whole_rows"].values())
    assert sum(filled.values()) == 30 and len(filled) >= 6 and (False, False, False) in filled and (True, True, True) in filled
    assert not set(INPUTS["whole_rows"]) & set(INPUTS["briefs"])


def test_the_top_of_1779_reads_as_on_the_sheet() -> None:
    asked = QUESTIONS["P4"]["karten"][0]["z"]
    statements = answer("1779.00").overview.statements
    assert [s.text for s in statements] == [k["t"] for k in asked]
    assert [s.heading for s in statements[1:]] == [k["l"] for k in asked[1:]]
    # each source keeps its own words: the list «Absatz», the commentary «Buchstabe»
    assert "Absatz bquater" in statements[-1].text
    quotes = [c.text for c in recorded_all.cards(block("1779.00")) if c.approval.startswith(THIRD)]
    assert quotes == [QUESTIONS[q]["karten"][0]["z"][0]["t"] for q in ("P1", "P2", "P3")] and "Buchstabe bquater" in quotes[0]


# --- the word as printed ----------------------------------------------------------------------------------------


def test_the_word_that_lost_its_hyphen_stands_as_printed_at_every_row_that_holds_it() -> None:
    seen = []
    for position in INPUTS["briefs"]:
        for c in recorded_all.cards(block(position)):
            for text in [c.text, *(b.text or "" for b in c.bridges)]:
                assert "Tyrosinkinase-1Receptor" not in text
            if "Tyrosinkinase-1-Receptor" in c.text:
                seen.append(c.approval.split(":")[1])
    assert sorted(seen) == ["F03-1777.00", "N6-1474.10", "P2-1779.00"]
    assert row(SECOND, "P2-1779.00")["text_sha256"] == QUESTIONS["P2"]["text_sha256"][0]  # bound to the stored text


# --- the coverage of the commentary ----------------------------------------------------------------------------

ANSWERS = {p: answer(p).model_dump(mode="json", by_alias=True) for p in INPUTS["briefs"]}


def changed_in_the_workbooks() -> set[str]:
    """The positions that changed, told by the recorded rows of both workbooks and by no answer."""
    jan, jul = (INPUTS["documents"][f"full_list_xlsx/{e}"][0] for e in (JAN, JUL))
    out = set()
    for key, new in INPUTS["rows"].items():
        document, position = key.split("/")
        if document == jul and new:
            old = INPUTS["rows"].get(f"{jan}/{position}") or {}
            points = [float((r.get("TP") or ("", "0"))[1] or 0) for r in (old, new)]
            texts = [{c: " ".join((v[1] or "").split()) for c, v in r.items() if c not in ("TP", "Pos.-Nr.") and c in ea.READABLE_COLUMNS} for r in (old, new)]
            if not old or round(points[0], 2) != round(points[1], 2) or texts[0] != texts[1]:
                out.add(position)
    return out


CHANGED_POSITIONS = changed_in_the_workbooks()


def coverage(answers=ANSWERS, records=INPUTS["records"], file=SECOND) -> dict:
    return evidence_coverage.report(records, CHANGED_POSITIONS, answers, [FIRST, file])


def test_a_refusal_that_a_later_answer_replaced_decides_nothing_any_more() -> None:
    """The review of 25 December: F05 is a «nein» that P5 replaced. If the card of P5 is gone, the place is left out, whether the
    approval of P5 still stands in the file or not."""
    place = ("1474.10", 3, "2.1", "Die Position 1474.10 kann nicht mehr für PlG")
    found = lambda body: [(f["position"], f["page"], f["section"], f["text"][:44]) for f in body["left_out"]]  # noqa: E731
    answers = copy.deepcopy(ANSWERS)
    (own,) = answers["1474.10"]["positions"]
    own["elements"] = [e for e in own["elements"] if not e.get("list_text")]
    assert found(coverage(answers)) == [place]
    without = copy.deepcopy(SECOND)
    without["rows"].remove(row(without, "P5-1474.10"))
    assert found(coverage(answers, file=without)) == [place]
    for question, position in (("N6", "1474.10"), ("N7-satz", "1653.00")):
        answers = copy.deepcopy(ANSWERS)
        (own,) = answers[position]["positions"]
        own["elements"] = [e for e in own["elements"] if f":{question}-" not in e.get("approval", "")]
        assert [f["position"] for f in coverage(answers)["left_out"]] == [position]


def test_an_answer_that_is_missing_altogether_is_reported_at_each_of_its_places() -> None:
    """The review of 25 December: which positions are looked for comes from the workbooks, not from the answers."""
    assert set(ANSWERS) == CHANGED_POSITIONS and len(CHANGED_POSITIONS) == 174
    found = coverage({p: a for p, a in ANSWERS.items() if p != "1779.00"})
    assert found["places"] == 178 and [f["position"] for f in found["left_out"]] == 4 * ["1779.00"]


def test_no_place_of_the_commentary_that_names_a_changed_position_is_left_out() -> None:
    found = coverage()
    assert found["left_out"] == [] and found["places"] == 178
    assert found["by_kind"] == {"title": 9, "sentence": 27, "footnote": 132, "row": 10}


def test_the_check_reports_the_three_places_that_were_missing_on_24_december() -> None:
    old = json.loads((recorded_all.FOLDER / "approvals.json").read_text(encoding="utf-8"))
    before = {p: answer(p, approvals=grants(old)).model_dump(mode="json", by_alias=True) for p in ("1779.00", "1653.00", "1474.10")}
    found = coverage({**ANSWERS, **before}, file=old)
    assert [(f["position"], f["page"], f["section"], f["text"][:44]) for f in found["left_out"]] == [
        ("1779.00", 3, "2.1", "Die Position 1779.00 ist auf das Screening a"), ("1779.00", 3, "2.1", "Die Position 1779.00 ist nicht kumulierbar m"),
        ("1653.00", 8, "4.1", "• In der deutschen und italienischen Fassung")]
    assert found["states"]["decided"] == 1  # the sentence on PlGF, his «nein» of that day


def test_the_check_reports_an_invented_sentence_a_row_taken_away_and_a_number_gone_from_the_footnote() -> None:
    records = copy.deepcopy(INPUTS["records"])
    where = next(p for p in records if p.endswith("/p7/s2.6/1"))
    records[where]["text"] += " Auch die Position 6500.53 wird im Handbuch genannt."
    assert [(f["position"], f["page"], f["section"]) for f in coverage(records=records)["left_out"]] == [("6500.53", 7, "2.6")]

    def taken(body):
        body["rows"].remove(row(body, "P1-1779.00"))
    without = {**ANSWERS, "1779.00": answer("1779.00", approvals=second(taken)).model_dump(mode="json", by_alias=True)}
    assert [(f["position"], f["text"][:44]) for f in coverage(without)["left_out"]] == [("1779.00", "Die Position 1779.00 ist auf das Screening a")]

    def shorter(inputs):
        note = next(r for p, r in inputs["records"].items() if p.endswith("/p4/s2.3/fn1"))
        note["text"] = note["text"].replace("6203.56, ", "")
    # the position is gone from the footnote, and with it every sentence it links: the place itself is no finding, a page
    # that still lists it is
    gone = changed_inputs(shorter)
    broken = {**ANSWERS, "6203.56": answer("6203.56", inputs=gone).model_dump(mode="json", by_alias=True)}
    assert [(f["position"], f["kind"], f["page"]) for f in coverage(broken)["left_out"]] == [("6203.56", "footnote", 4)]


def test_a_place_that_only_a_link_quotes_or_another_position_was_asked_about_is_left_out() -> None:
    answers = copy.deepcopy(ANSWERS)
    (elements,) = [b["elements"] for b in answers["1777.00"]["positions"]]
    elements[:] = [e for e in elements if e.get("role") != "beschreibung"]  # the date's link still quotes that sentence
    assert "Die Position 1779.00 ist nicht kumulierbar" in json.dumps(elements, ensure_ascii=False)
    assert [f["position"] for f in coverage(answers)["left_out"]] == ["1777.00"]
    refused = copy.deepcopy(SECOND)
    refused["rows"].append({**row(refused, "F03-1777.00"), "row_id": "X", "status": "nicht zeigen", "target": ["1474.10"]})
    assert [f["position"] for f in coverage(answers, file=refused)["left_out"]] == ["1777.00"]
    refused["rows"][-1]["target"] = ["1777.00"]
    assert coverage(answers, file=refused)["left_out"] == []


def test_the_cut_of_the_check_leaves_nothing_of_the_commentary_out() -> None:
    units = evidence_coverage.units(INPUTS["records"])
    for pid, r in INPUTS["records"].items():
        rest = list(r["text"])
        for u in (u for u in units if u.passage == pid):
            rest[u.start : u.end] = " " * (u.end - u.start)
        assert "".join(rest).split() in ([], evidence_coverage.TABLE.split()), pid


# --- the six prepared answers, and the API's three ways ------------------------------------------------------------

PREPARED = json.loads((Path(__file__).resolve().parent / "evidence_prepared.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("question", PREPARED["answers"])
def test_the_six_prepared_answers_are_byte_for_byte_the_recorded_ones(question) -> None:
    """Recorded on cb954a80 before the first change of the short statements. Only a new judgement of Erhan's changes the
    recording: a rule that would change one of the six gives way to it."""
    built = block1.answer(question.split("+"), recorded_all.GRANTS).model_dump(mode="json", by_alias=True)
    lines = [json.dumps(x, ensure_ascii=False, indent=1).splitlines() for x in (PREPARED["answers"][question], built)]
    for n, (was, now) in enumerate(zip(*lines, strict=False), 1):
        assert was == now, f"{question}: the first place that differs is line {n} of its JSON"
    assert len(lines[0]) == len(lines[1])


def test_the_page_test_of_the_six_reads_the_same_answers() -> None:
    names = {"pair-a": "1368.00+4700.00", "pair-b": "1012.00+1745.00"}
    recorded_text = json.loads((evidence_fixtures.OUT.parent / "prepared-answers.json").read_text(encoding="utf-8"))
    for selection in evidence_fixtures.SELECTIONS:
        shown = json.loads((evidence_fixtures.OUT / f"real-{selection}.json").read_text(encoding="utf-8"))[1]
        question = names.get(selection, selection)
        assert question in recorded_text
        was = next(a for q, a in PREPARED["answers"].items() if sorted(q.split("+")) == sorted(question.split("+")))
        for body in (shown, was := copy.deepcopy(was)):
            for b in [*body["positions"], *([body["pair"]] if body["pair"] else [])]:
                for e in b["elements"]:
                    e.pop("found", None)
        assert [shown[k] for k in ("overview", "positions", "pair")] == [was[k] for k in ("overview", "positions", "pair")]


NEW_FIELDS = ("item", "sets", "cells", "list_text", "note", "table", "form", "column", "heading", "before", "after", "form_approval")


def test_no_new_field_reaches_the_ten_answers_that_stay_as_they_were() -> None:
    bodies = [*PREPARED["answers"].values(), *(ANSWERS[p] for p in ("1013.00", "1281.10", "1288.00", "1744.00"))]
    for body in bodies:
        for s in body["overview"]["statements"]:
            assert set(s) == {"form", "positions", "text", "label", "approvals", "sources", "frozen"}
        for b in [*body["positions"], *([body["pair"]] if body["pair"] else [])]:
            for e in b["elements"]:
                fields = set(e) | (set(e["difference"]) if e["kind"] == "text" else set())
                assert not fields & {"item", "sets", "cells", "list_text", "note", "table", "form"}


@pytest.mark.parametrize("position", ["1474.10", "1779.00", "1653.00", "6279.56", "6299.61", "1374.00", "6203.56"])
def test_agent_and_the_models_order_show_the_same_statements_and_units(position, recorded, monkeypatch, tmp_path) -> None:
    """«Agent» returns this very answer; «Modell ordnet» may turn sentences of one role, and what stands together stays."""
    first = recorded_all.ask(recorded, position)
    base = f"/api/v1/evidence-answers/{first['answer_id']}"

    def refused():
        raise analyst_api._Refusal(503, "none", "no model in this test")

    monkeypatch.setattr(analyst_api, "_provider", refused)
    agent = recorded.post(f"{base}/agent").json()["answer"]
    assert (agent["overview"], agent["positions"]) == (first["overview"], first["positions"]) or agent["search"]["state"] == "nicht ermittelt"
    built = ea.EvidenceAnswer.model_validate(first)
    offered = evidence_order.groups(built)
    made = reply([{"type": "text", "text": json.dumps({"groups": [{"group": g["group"], "order": g["ids"][::-1]} for g in offered]})}], "end_turn")
    monkeypatch.setattr(analyst_api, "_provider", Provider(made).configured(tmp_path))
    body = recorded.post(f"{base}/order").json()
    if position == "1374.00":  # three of its reasons are approved in their order alone
        assert body["status"] == "nothing_to_order"
        return
    assert (body["status"], body["moved"]) == (("ordered", len(offered)) if offered else ("nothing_to_order", 0))
    ordered = ea.EvidenceAnswer.model_validate(body["answer"])  # what stands together is checked by the object itself
    assert ordered.overview == built.overview
    for before, after in zip(built.positions[0].elements, ordered.positions[0].elements, strict=True):
        assert (before.kind, getattr(before, "role", None)) == (after.kind, getattr(after, "role", None))
        if getattr(before, "form", None):
            assert before == after  # the sentence under its limitation, and the note on the contents, keep their place


def test_the_model_is_never_offered_the_sentence_that_stands_under_its_limitation() -> None:
    offered = evidence_order._offer("?", answer("1474.10"), evidence_order.groups(answer("1474.10")))
    assert "kann nicht mehr für PlGF" not in offered


def test_the_note_at_the_list_says_directly_why_6299_50_is_missing() -> None:
    listed = recorded_all.questions()
    assert listed["note"]["text"] == QUESTIONS["P16"]["karten"][0]["z"][0]["t"] and SECOND["picker_note"]["question"] == "P16"

    def fewer(inputs):
        inputs["briefs"].pop("6203.56")
    assert recorded_all.questions(inputs=changed_inputs(fewer))["note"] is None  # it says how many changes there are

    def moved(inputs):
        inputs["rows"][next(k for k in inputs["rows"] if k.endswith("/6299.50"))]["Limitationen"][0] = "I1226"
    assert recorded_all.questions(inputs=changed_inputs(moved))["note"] is None


def test_the_row_view_adds_a_column_only_where_a_source_names_its_cell(tmp_path) -> None:
    openpyxl = __import__("openpyxl")
    book = openpyxl.Workbook()
    book.active.title = "Deutsch"
    book.active.append(["Kapitel", "Pos.-Nr.", "TP", "Bezeichnung", "Analysentechnik", "Probenmaterial"])
    book.active.append(["A", 1779, 73.3, "Placental Growth Factor (PlGF)", "Immunoassay", None])
    book.save(tmp_path / "list.xlsx")
    data = (tmp_path / "list.xlsx").read_bytes()
    document = type("Document", (), {"sha256": "0" * 64, "edition": JUL})()
    columns = lambda *named: [(c.column, c.cell, c.raw) for c in analyst_api.workbook_row(data, document, "1779.00", named).cells]  # noqa: E731
    usual = [("Pos.-Nr.", "B2", "1779"), ("TP", "C2", "73.3"), ("Bezeichnung", "D2", "Placental Growth Factor (PlGF)")]
    assert columns() == columns("B2", "Z9", "E3") == usual
    assert columns("E2", "A2") == [("Kapitel", "A2", "A"), *usual, ("Analysentechnik", "E2", "Immunoassay")]
    rows = analyst_api._sheet_rows(data)["1779.00"]
    assert rows["Analysentechnik"] == ("E2", "Immunoassay") and not (rows["Probenmaterial"][1] or "")
