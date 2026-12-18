"""Offline tests for what the code's own confirmation refuses since brief-confirmation/4 (#204).

A dated or change sentence is confirmed only when the brief shows the change and ties it to the one
edition the sentence names (G1, G7), the amendment page of that edition prints the step a tariff
sentence speaks of (G6), no stored sentence of that edition's commentary on an entry into force is
anything but plainly affirmative (G2), and, where the sentence names the commentary as its source,
the stored commentary sentence states the step affirmatively (G9). The commentary's silence does not
block a date (G3). Since stage B the code confirms no entry into force at all (G8).

The positions are deep copies of the 19 stored development positions (``store/briefs.json`` of the
second judge and the inputs of the gate's replay), or come from the real builder over synthetic
editions (``test_change_brief``). Every refusal is read by hand against the state the test builds.
"""

from __future__ import annotations

import copy
import io
import json
import sys
from pathlib import Path

import openpyxl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import brief_confirmation as bc
import gate_replay
import second_check
import second_check_runs
import test_change_brief as tcb
from test_change_brief import APR, JAN, JUL, brief
from test_change_brief import env  # noqa: F401 - the shared repository fixture

STORED = {
    **gate_replay.inputs()["positions"],
    **json.loads(
        (gate_replay.EVIDENCE / "2026-12-16-judge-v2/store/briefs.json").read_text("utf-8")
    ),
}
STEPS = {  # position: before, after, page of the amendment (read in the original)
    "1006.00": ("47.7", "38.2", 4),
    "1245.00": ("9", "8.1", 7),
    "1368.00": ("59.4", "64.4", 11),
    "1374.00": ("13.1", "11.8", 12),
    "1727.10": ("54.9", "43.9", 17),
    "1749.00": ("22.5", "18", 20),
    "3396.00": ("47.7", "42.9", 24),
    "4700.00": ("21.6", "16.6", 25),
}
DATED = "Die Position 1745.00 wird per 1. Juli 2026 geändert."
IN_EDITION = "Die Position 1745.00 wird in der Ausgabe 2026-07-01 geändert."
STEP = "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."
DATED_STEP = "Die Position 4700.00 sinkt per 1. Juli 2026 von 21.6 TP auf 16.6 TP."
TARIFF = "Der Tarif der Position 4700.00 wird per 1. Juli 2026 geändert."
PAIR = (
    "Per 1. Juli 2026 wird der Tarif der Position 4700.00 von 21.6 TP auf 16.6 TP gesenkt und der "
    "Tarif der Position 1368.00 von 59.4 TP auf 64.4 TP erhöht."
)
SOURCED = "Laut Kommentar sinkt die Position 4700.00 von 21.6 TP auf 16.6 TP."


def stored(code: str, change=None) -> dict:
    """A stored position, or a copy ``change`` altered in place."""
    item = copy.deepcopy(STORED[code]["item"])
    if change:
        change(item)
    return item


def confirm(text: str, *positions: dict, editions=(JUL,), anchors=None) -> bc.Confirmation:
    """The outcome for one sentence about ``positions``, with the anchors of their checks."""
    return bc.confirm(
        text,
        list(positions),
        anchors=anchors_of(*positions) if anchors is None else anchors,
        editions=list(editions),
    )


def anchors_of(*positions: dict) -> list[dict]:
    """The places of the amendment checks, as ``analyst_api.anchors`` gives them."""
    return [
        {"position": p["bag_code"], "claim": "official_amendment", "edition": c["edition"],
         "page": c["page"], "document_sha256": "a" * 64, "status": c["status"]}
        for p in positions
        for c in p["checks"]
        if c["source"] == "official_amendment"
    ]  # fmt: skip


def refuses(found: bc.Confirmation, why: str) -> None:
    """A refusal with its word and the reason that names the rule."""
    assert not found
    assert found.word and why in found.why, found
    assert (found.positions, found.anchors) == ((), ())


NO_CHANGE = "the brief shows no change of"
NO_STEP = "the amendment prints no such step of"
OPEN_EDITION = "which edition changed"
ENTRY = "another entry into force"
NOT_AFFIRMED = "the commentary does not state the step of"
NO_ENTRY = "the code has no verified source for an entry into force: the commentary states it"


def check(item: dict, source: str) -> dict:
    return next(c for c in item["checks"] if c["source"] == source)


def _set(**fields):
    return lambda item: item.update(copy.deepcopy(fields))


def _amendment(stated: str, expected: str | None = None):
    def change(item: dict) -> None:
        check(item, "official_amendment").update(stated=stated, expected=expected or stated)

    return change


def _entry(text: str, among: str = "in_force", at: int | None = 0, **fields):
    """The position's entry ``at`` of ``among`` with another text, or with ``at`` None a new one."""

    def change(item: dict) -> None:
        if at is None:
            item[among] = [*item[among], {**copy.deepcopy(item["in_force"][0]), "match": "number"}]
        item[among][-1 if at is None else at].update(text=text, **fields)

    return change


def _conflict(item: dict) -> None:
    next(c for c in item["coverage"] if c["part"] == "in_force").update(status="conflict")


def _all(*changes):
    def change(item: dict) -> None:
        for one in changes:
            one(item)

    return change


# --- the stored state stays confirmed -------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "codes", "pages"),
    [
        (DATED, ["1745.00"], [19]),
        (IN_EDITION, ["1745.00"], [19]),
        ("Die Position 1779.00 wird per 1. Juli 2026 geändert.", ["1779.00"], [22]),
        (TARIFF, ["4700.00"], [25]),
        (DATED_STEP, ["4700.00"], [25]),
        (STEP, ["4700.00"], [25]),
        (PAIR, ["4700.00", "1368.00"], [25, 11]),
        (SOURCED, ["4700.00"], [25]),
        ("Der Tarif der Position 1745.00 bleibt unverändert.", ["1745.00"], [19]),
    ],
)
def test_what_the_stored_briefs_show_stays_confirmed(text, codes, pages):
    found = confirm(text, *(stored(c) for c in codes), anchors=[
        a for c in codes for a in STORED[c]["anchors"]
    ])  # fmt: skip

    assert found, found
    assert list(found.positions) == codes
    assert [a["page"] for a in found.anchors] == pages


def test_there_are_nineteen_stored_positions_and_eight_steps():
    assert len(STORED) == 19
    assert sorted(STEPS) == sorted(c for c, p in STORED.items() if p["item"]["tax_point_steps"])


@pytest.mark.parametrize("code", STEPS)
def test_every_stored_step_is_confirmed_at_the_page_that_prints_it(code):
    before, after, page = STEPS[code]
    verb = "steigt" if code == "1368.00" else "sinkt"
    for text in (
        f"Die Position {code} {verb} von {before} TP auf {after} TP.",
        f"Der Tarif der Position {code} wird per 1. Juli 2026 geändert.",
    ):
        found = confirm(text, stored(code), anchors=STORED[code]["anchors"])
        assert found, (text, found)
        assert [a["page"] for a in found.anchors] == [page]


# --- G1: a change must be shown -------------------------------------------------------------------

UNCHANGED = _set(text_changes=[], changes=[])


@pytest.mark.parametrize("text", [DATED, IN_EDITION])
def test_a_change_the_brief_does_not_show_is_not_confirmed(text):
    """S3(a): the amendment lists 1745.00, but the brief shows no difference."""
    refuses(confirm(text, stored("1745.00", UNCHANGED)), NO_CHANGE)


def test_a_list_is_refused_as_a_whole_when_one_position_shows_no_change():
    text = "Die Positionen 1012.00 und 1745.00 werden per 1. Juli 2026 geändert."

    assert confirm(text, stored("1012.00"), stored("1745.00"))
    refuses(confirm(text, stored("1012.00"), stored("1745.00", UNCHANGED)), NO_CHANGE)
    refuses(confirm(text, stored("1012.00", UNCHANGED), stored("1745.00")), NO_CHANGE)


@pytest.mark.parametrize(
    "shown",
    [
        {"text_changes": [{"from_text": "SR 11.11", "to_text": "SR 811.11"}]},
        {"changes": [{"field": "designation.de", "from_value": "alt", "to_value": "neu"}]},
        {"status": "added"},
    ],
    ids=["text", "field", "added"],
)
def test_each_kind_of_shown_change_is_one(shown):
    assert confirm(DATED, stored("1745.00", _all(UNCHANGED, _set(**shown))))


@pytest.mark.parametrize(
    "shown",
    [
        {"text_changes": [{"from_text": "SR 811.11", "to_text": "SR 811.11"}]},
        {"text_changes": [{"from_text": None, "to_text": "SR 811.11"}]},
        {"text_changes": [{"from_text": "", "to_text": "SR 811.11"}]},
        {"changes": [{"field": "designation.de", "from_value": "neu", "to_value": "neu"}]},
        {"changes": [{"field": "tax_points", "from_value": "18", "to_value": "18.0"}]},
        {"changes": [{"field": "designation.de", "from_value": None, "to_value": "neu"}]},
        {"tax_point_steps": [{"edition": JUL, "from_value": "18", "to_value": "18.0"}]},
        {"tax_point_steps": [{"edition": JUL, "from_value": "20", "to_value": "18"}]},
    ],
    ids=["same text", "no text before", "empty text before", "same value", "same number",
         "no value before", "step of equal values", "step the amendment does not print"],
)  # fmt: skip
def test_two_equal_or_missing_values_are_no_change(shown):
    refuses(confirm(DATED, stored("1745.00", _all(UNCHANGED, _set(**shown)))), NO_CHANGE)


def test_a_step_the_amendment_prints_is_a_change():
    item = stored("4700.00", _set(changes=[], text_changes=[]))

    assert confirm("Die Position 4700.00 wird per 1. Juli 2026 geändert.", item)


def test_a_removed_position_is_not_changed_by_a_later_edition():
    """The contradictory copy: removed, no later date, and yet a confirmed sheet of July."""
    for removed in ({"status": "removed", "valid_from": None}, {"status": "removed"},
                    {"valid_from": None}):  # fmt: skip
        refuses(confirm(DATED, stored("1745.00", _set(**removed))), NO_CHANGE)


def test_an_ordinary_removal_is_refused_as_before():
    def removed(item: dict) -> None:
        item.update(status="removed", valid_from=None, text_changes=[])
        item["checks"] = [c for c in item["checks"] if c["source"] == "list_pdf_from"]

    assert not confirm(DATED, stored("1745.00", removed))


# --- G2: a date needs every stored sentence on an entry into force to be plainly affirmative -------

DEVIATING = {  # what a stored sentence could say instead of the edition's date
    "another date": "Die Änderung der Position 1745.00 tritt per 1. August 2026 in Kraft.",
    "another date, form": "Die Änderungen treten per 1. August 2026 in Kraft.",
    "negated": "Die Änderung der Position 1745.00 tritt nicht per 1. Juli 2026 in Kraft.",
    "a second, short date": "Die Änderungen treten per 1. Juli 2026 in Kraft, für die Position "
    "1745.00 dagegen erst per 01.08.26.",
    "a short date": "Die Änderungen treten per 01.08.26 in Kraft.",
    "a month": "Die Änderungen treten im August 2026 in Kraft.",
    "weder noch": "Die Änderung der Position 1745.00 tritt weder per 1. Juli 2026 noch rückwirkend "
    "in Kraft.",
    "a slashed date": "Die Änderung von 1012.00 tritt per 1. Juli 2026 und die von 1745.00 per "
    "01/08/2026 in Kraft.",
    "a restriction": "Die Änderung der Position 1745.00 tritt per 1. Juli 2026 nur versuchsweise in "
    "Kraft.",
    "the same day twice": "Diese Änderungen treten per 1. Juli 2026 (01.07.26) in Kraft.",
    "the same day twice, in full": "Die Änderungen treten per 1. Juli 2026 per 1. Juli 2026 in Kraft.",
    "an unknown rest": "Die Änderungen treten per 1. Juli 2026 in Kraft, soweit beschlossen.",
    "a question": "Die Änderungen treten per 1. Juli 2026 in Kraft?",
    "an ordinal in words": "Die Änderungen treten am ersten August 2026 in Kraft.",
    # named losses: true, but not on the list
    "a decision date": "Die am 3. März 2026 beschlossene Änderung tritt per 1. Juli 2026 in Kraft.",
    "an unlisted wording": "Die Änderung tritt am 1. Juli 2026 in Kraft.",
}


@pytest.mark.parametrize("text", DEVIATING.values(), ids=DEVIATING)
@pytest.mark.parametrize("own", [True, False], ids=["own section", "another section"])
def test_a_date_is_refused_when_a_stored_sentence_is_not_plainly_affirmative(text, own):
    for verified in (True, False):
        item = stored("1745.00", _entry(text, own_section=own, page_verified=verified))
        refuses(confirm(DATED, item), ENTRY)
        assert confirm(IN_EDITION, item)  # a sentence without a date is not affected (G4)


@pytest.mark.parametrize("at", [0, 1])
def test_each_of_the_two_stored_sentences_of_4700_can_block_its_dated_step(at):
    """S3(b): the dated step with one of its two in-force sentences turned to August."""
    item = stored("4700.00", _entry("Die Änderungen treten per 1. August 2026 in Kraft.", at=at))

    for text in (DATED_STEP, TARIFF):
        refuses(confirm(text, item), ENTRY)
    assert confirm(STEP, item)
    assert confirm("Der Tarif der Position 4700.00 wird in der Ausgabe 2026-07-01 geändert.", item)


ELSEWHERE = [  # S5a(i): stored among the commentary's other texts, not among the in-force sentences
    "Die Änderung der Position 1745.00 tritt im August 2026 in Kraft.",
    "Die Änderung der Position 1745.00 tritt per 01.08.26 in Kraft.",
    "Die Änderung, die im August 2026 in Kraft tritt, betrifft 1745.00.",
]


@pytest.mark.parametrize("part", ["commentary", "content"])
@pytest.mark.parametrize("text", ELSEWHERE)
def test_a_sentence_on_an_entry_into_force_counts_wherever_the_brief_stored_it(text, part):
    for kind in ("sentence", "heading"):
        item = stored("1745.00", _entry(text, part, None, part=kind))
        refuses(confirm(DATED, item), ENTRY)
    assert confirm(DATED, stored("1745.00", _entry(text, part, None, edition=JAN)))  # ignored


def test_the_sentence_of_another_edition_s_commentary_is_ignored():
    late = "Die Änderungen treten per 1. August 2026 in Kraft."

    refuses(confirm(DATED, stored("1745.00", _entry(late))), ENTRY)
    assert confirm(DATED, stored("1745.00", _entry(late, edition=JAN)))


def test_a_shortened_sentence_is_not_read_as_affirmative():
    kept = STORED["1745.00"]["item"]["in_force"][0]["text"]

    refuses(confirm(DATED, stored("1745.00", _entry(kept, shortened=True))), ENTRY)


def test_a_deviation_at_the_second_position_refuses_the_whole_sentence():
    late = _entry("Die Änderungen treten per 1. August 2026 in Kraft.")

    pair = "Die Positionen 1012.00 und 1745.00 werden per 1. Juli 2026 geändert."
    refuses(confirm(pair, stored("1012.00"), stored("1745.00", late)), ENTRY)
    refuses(confirm(PAIR, stored("4700.00"), stored("1368.00", late)), ENTRY)


def test_a_designation_without_a_number_is_read_the_same_way():
    item = stored("4700.00", _entry("Die Änderungen treten per 1. August 2026 in Kraft."))
    text = "Der Tarif der Auftragstaxe wird per 1. Juli 2026 geändert."

    assert confirm(text, stored("4700.00"))
    refuses(confirm(text, item), ENTRY)


@pytest.mark.parametrize("order", [("1012.00", "1745.00"), ("1745.00", "1012.00")])
def test_a_conflict_of_any_named_position_comes_before_the_commentary_of_another(order):
    altered = {
        "1012.00": stored("1012.00", _entry("Diese Änderungen treten am 1. Juli 2026 in Kraft.")),
        "1745.00": stored("1745.00", _conflict),
    }

    found = confirm(
        f"Die Positionen {order[0]} und {order[1]} werden per 1. Juli 2026 geändert.",
        *(altered[code] for code in order),
    )

    refuses(found, "not a verified effective date of 1745.00")


def test_the_conflict_the_brief_found_is_refused_first():
    refuses(confirm(DATED, stored("1745.00", _conflict)), "not a verified effective date")


def test_every_stored_in_force_sentence_is_plainly_affirmative():
    entries = [(c, e) for c, p in STORED.items() for e in p["item"]["in_force"]]

    assert len(entries) == 21
    for code, entry in entries:
        assert bc._affirms_entry(entry, JUL), (code, entry["passage_id"])


def test_no_other_stored_text_is_read_as_a_sentence_on_an_entry_into_force():
    """Among them «Basierend auf dem per 1. Juli 2025 in Kraft getretenen plausibilisierten Tarif»
    of 4700.00 and 1368.00: the control of a detector that reads «tritt» and «treten» only."""
    texts = [
        e["text"]
        for p in STORED.values()
        for part in ("commentary", "content")
        for e in p["item"][part]
    ]

    assert sum("in Kraft getretenen" in t for t in texts) == 2
    assert not [t for t in texts if bc._on_entry_into_force(t)]


def test_the_affirmative_wordings_are_these_and_no_other():
    entry = {"edition": JUL, "shortened": False}
    for text in (
        "Die Änderung tritt per 1. Juli 2026 in Kraft.",
        "Diese Änderung tritt per 1. Juli 2026 in Kraft.",
        "Die Änderungen treten per 1. Juli 2026 in Kraft.",
        "Diese Änderungen treten per 1. Juli 2026 in Kraft.",
        "Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen "
        "handelt, treten per 1. Juli 2026 in Kraft.",
    ):
        assert bc._affirms_entry({**entry, "text": text}, JUL), text
        assert not bc._affirms_entry({**entry, "text": text}, JAN), text
    for text in (
        "Diese Änderungen, bei denen es sich um vorgezogene Massnahmen handelt, treten per 1. Juli "
        "2026 in Kraft.",
        "Alle Änderungen treten per 1. Juli 2026 in Kraft.",
        "Keine Änderungen treten per 1. Juli 2026 in Kraft.",
        "Die Änderungen treten per 1. Juli 2026 in Kraft. Die Position 1745.00 folgt.",
    ):
        assert not bc._affirms_entry({**entry, "text": text}, JUL), text


# --- G3 and G4: silence does not block, and a sentence without a date is not affected --------------


def _silent(item: dict) -> None:
    item["in_force"] = []
    next(c for c in item["coverage"] if c["part"] == "in_force").update(status="open")


def test_the_commentary_s_silence_does_not_block_the_edition_s_date():
    coverage = {c["part"]: c["status"] for c in stored("4700.00")["coverage"]}

    assert coverage["in_force"] == "to_check"
    assert confirm(DATED_STEP, stored("4700.00"))
    assert confirm(DATED_STEP, stored("4700.00", _silent))
    assert confirm(DATED, stored("1745.00", _silent))


# --- G6: a tariff sentence needs the step its edition's amendment page prints -----------------------

TARIFF_OF_1779 = [  # S4(c): new in the list, so the amendment prints one value and no step
    "Die Taxpunkte der Position 1779.00 werden per 1. Juli 2026 geändert.",
    "Der Tarif der Position 1779.00 wird per 1. Juli 2026 geändert.",
]


@pytest.mark.parametrize("text", TARIFF_OF_1779)
def test_a_new_position_has_no_tariff_change(text):
    refuses(confirm(text, stored("1779.00")), NO_STEP)


@pytest.mark.parametrize(
    "text",
    [
        "Die Tarife von Position 4700.00 und von Position 1779.00 werden per 1. Juli 2026 geändert.",
        "Für Position 4700.00 und für Position 1779.00 wird per 1. Juli 2026 der Tarif geändert.",
    ],
)
def test_a_mixed_tariff_sentence_is_refused_as_a_whole(text):
    refuses(confirm(text, stored("4700.00"), stored("1779.00")), NO_STEP)


ONE_VALUE = _amendment("16.6")  # S5a(j): the sheet prints the new value only
READMITTED = _all(ONE_VALUE, _set(tax_point_steps=[]))  # S5(g): not listed in the edition before
EQUAL = _all(
    _amendment("16.6 -> 16.6"),
    _set(tax_point_steps=[{"edition": JUL, "from_value": "16.6", "to_value": "16.6"}]),
)


@pytest.mark.parametrize("change", [ONE_VALUE, READMITTED, EQUAL], ids=["one", "readmitted", "equal"])
@pytest.mark.parametrize("text", [STEP, DATED_STEP, TARIFF])
def test_a_step_the_amendment_does_not_print_is_not_confirmed(change, text):
    refuses(confirm(text, stored("4700.00", change)), NO_STEP)


def test_a_pair_is_refused_when_one_of_its_steps_is_not_printed():
    other = stored("1368.00", _amendment("64.4"))

    refuses(confirm(PAIR, stored("4700.00"), other), NO_STEP)


@pytest.mark.parametrize("text", [STEP, TARIFF])
def test_a_printed_pair_must_agree_with_the_brief_s_own_step(text):
    other = _set(tax_point_steps=[{"edition": JUL, "from_value": "20", "to_value": "16.6"}])

    refuses(confirm(text, stored("4700.00", other)), NO_STEP)


def test_the_stated_pair_is_the_printed_one_compared_as_numbers():
    assert confirm("Die Position 4700.00 sinkt von 21.60 TP auf 16,6 TP.", stored("4700.00"))
    assert confirm(STEP, stored("4700.00", _amendment("21.60 -> 16.60")))
    for text in (
        "Die Position 4700.00 sinkt von 21.7 TP auf 16.6 TP.",
        "Die Position 4700.00 sinkt von 59.4 TP auf 16.6 TP.",
    ):
        refuses(confirm(text, stored("4700.00")), NO_STEP)


@pytest.mark.parametrize("text", [STEP, TARIFF])
def test_without_steps_of_its_own_the_brief_is_confirmed_from_the_printed_pair(text):
    item = stored("4700.00", lambda i: i.pop("tax_point_steps"))
    found = confirm(text, item)

    assert found and [a["page"] for a in found.anchors] == [25]


def test_the_anchor_of_a_tariff_sentence_is_the_page_that_prints_the_step():
    """Two confirmed sheets of one edition: one prints the new value, the other the step."""

    def twice(item: dict) -> None:
        sheet = check(item, "official_amendment")
        item["checks"].insert(0, {**sheet, "page": 3, "stated": "16.6", "expected": "16.6"})

    for text in (STEP, TARIFF):
        found = confirm(text, stored("4700.00", twice))
        assert [a["page"] for a in found.anchors] == [25]


# --- G7: a difference without an edition of its own, with several editions possible ----------------


def test_a_difference_without_an_edition_confirms_nothing_when_the_question_has_several():
    """S4(e): 1745.00 as stored, asked over two editions: the text carries no edition."""
    for text in (DATED, IN_EDITION):
        refuses(confirm(text, stored("1745.00"), editions=(APR, JUL)), OPEN_EDITION)


def workbook(edition: str, *, without: int | None = None, **cells) -> bytes:
    """A fixture workbook without one position, or with cells of position 1000 changed."""
    book = openpyxl.load_workbook(tcb.FIXTURES / tcb.WORKBOOKS[edition])
    sheet = book["Deutsch"]
    for row in list(sheet.iter_rows()):
        if len(row) > 3 and row[1].value == without and without is not None:
            sheet.delete_rows(row[0].row)
        elif len(row) > 3 and row[1].value == 1000:
            for name, at in (("designation", 3), ("rapid", 27), ("limits", 8)):
                if name in cells:
                    row[at].value = cells[name]
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def three(  # noqa: PLR0913 - the fixtures and the three workbooks of one repository
    tmp_path, env, capsys, monkeypatch, code: str, *, april: bytes, july: bytes,  # noqa: F811
    april_sheets: list, amendments: dict[str, list],
) -> dict:  # fmt: skip
    """One position's brief over January, April and July from the real import and builder."""
    root = tmp_path / "three"
    documents = {
        JAN: [
            ("full_list_xlsx", "Liste.xlsx", workbook(JAN)),
            ("full_list_pdf", "Liste.pdf", tcb.make_pdf(tcb.LISTS[JAN])),
            ("commentary_pdf", "Kommentar.pdf", tcb.make_pdf(tcb.JANUARY_COMMENTARY)),
        ],
        APR: [
            ("full_list_xlsx", "Liste.xlsx", april),
            ("full_list_pdf", "Liste.pdf", tcb.make_pdf(april_sheets)),
            ("commentary_pdf", "Kommentar.pdf", tcb.make_pdf(tcb.APRIL_PLAIN)),
        ],
        JUL: [
            ("full_list_xlsx", "Liste.xlsx", july),
            ("full_list_pdf", "Liste.pdf", tcb.make_pdf(tcb.LISTS[JUL])),
            ("commentary_pdf", "Kommentar.pdf", tcb.make_pdf(tcb.JULY_COMMENTARY)),
        ],
    }
    for edition, sheets in amendments.items():
        pages = tcb.make_pdf([tcb.AMENDMENT[0], *sheets])
        documents[edition].append(("amendment_pdf", "Änderungen.pdf", pages))
    env["manifest"] = tcb.build_plan(root, documents)
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{root / 'al.db'}")
    (item,) = brief(env, capsys, code)["positions"]
    return item


APRIL_LIST = [["Analysenliste", "Ausgabe vom 1. April 2026"], tcb.sheet("1000.00", "76.5")]


@pytest.mark.parametrize(
    ("cells", "shown", "why"),
    [
        ({"designation": "Vitamin D (neu)"}, "changes", OPEN_EDITION),  # S5(h)
        ({"rapid": "Ja"}, "text_changes", OPEN_EDITION),
        ({"limits": "Nur einmal pro Jahr."}, "text_changes", NO_CHANGE),  # no text before
    ],
    ids=["a field", "a published text", "a text added"],
)
def test_a_difference_of_april_is_not_laid_at_july_s_door(  # noqa: PLR0913 - pytest's fixtures
    tmp_path, env, capsys, monkeypatch, cells, shown, why  # noqa: F811 - the fixture
):
    """April changes 1000.00 and July's amendment only lists it: the brief compares January with
    July, so its difference does not say which edition made it."""
    item = three(
        tmp_path, env, capsys, monkeypatch, "1000.00",
        april=workbook(JAN, **cells), july=workbook(JUL, **cells), april_sheets=APRIL_LIST,
        amendments={JUL: [tcb.sheet("1000.00", "76.5")]},
    )  # fmt: skip

    assert item[shown]
    assert bc.officially_confirmed(item)
    assert {c["edition"] for c in item["checks"]} == {JAN, APR, JUL}
    for text in ("per 1. Juli 2026", "in der Ausgabe 2026-07-01", "per 1. April 2026"):
        found = confirm(f"Die Position 1000.00 wird {text} geändert.", item, editions=(APR, JUL))
        refuses(found, why)
    # also when the question is asked as if it were about July alone: the checks name three editions
    refuses(confirm("Die Position 1000.00 wird per 1. Juli 2026 geändert.", item), why)


def test_a_position_listed_again_has_no_step_of_the_edition_that_lists_it_again(
    tmp_path, env, capsys, monkeypatch  # noqa: F811 - the fixture
):
    """S5(g): 4700.00 is missing in April, so July's amendment prints its new value alone."""
    item = three(
        tmp_path, env, capsys, monkeypatch, "4700.00",
        april=workbook(JAN, without=4700), july=workbook(JUL),
        april_sheets=[APRIL_LIST[0], tcb.sheet("1000.00", "76.5")],
        amendments={JUL: [tcb.sheet("4700.00", "16.6")]},
    )  # fmt: skip

    assert (item["status"], item["tax_point_steps"]) == ("changed", [])
    assert check(item, "official_amendment")["stated"] == "16.6"
    assert bc.officially_confirmed(item)
    for text in (STEP, DATED_STEP, TARIFF):
        refuses(confirm(text, item, editions=(APR, JUL)), NO_STEP)


def test_a_step_its_edition_prints_keeps_its_edition_among_three(
    tmp_path, env, capsys, monkeypatch  # noqa: F811 - the fixture
):
    other = {"limits": "Nur einmal pro Jahr."}  # April changes 1000.00, July the tariff of 4700.00
    item = three(
        tmp_path, env, capsys, monkeypatch, "4700.00",
        april=workbook(JAN, **other), july=workbook(JUL, **other),
        april_sheets=[*APRIL_LIST, tcb.sheet("4700.00", "21.6")],
        amendments={JUL: [tcb.sheet("4700.00", "21.6", "16.6")]},
    )  # fmt: skip

    assert {c["edition"] for c in item["checks"]} == {JAN, APR, JUL}
    for text in (STEP, DATED_STEP, TARIFF, "Die Position 4700.00 wird per 1. Juli 2026 geändert."):
        found = confirm(text, item, editions=(APR, JUL))
        assert found, (text, found)
        assert [(a["edition"], a["page"]) for a in found.anchors] == [(JUL, 2)]


# --- G9: an attribution to the commentary needs an affirmative stored sentence ----------------------

COUNTER = {  # S5a(k): the pair stands there, the sentence does not state the step
    "negated": "Der Tarif der Position 4700.00 sinkt nicht von 21.6 TP auf 16.6 TP.",
    "untrue": "Es trifft nicht zu, dass die Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP reduziert "
    "wird.",
    "a rejected request": "Der Antrag, die Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP zu "
    "reduzieren, wurde abgelehnt.",
    "weder noch": "Die Auftragstaxe 4700.00 wird weder von 21.6 TP auf 16.6 TP reduziert noch "
    "gestrichen.",
    "no direction": "Die Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP.",
    "a rejected request, conjugated": "Die Auftragstaxe 4700.00 wird von 21.6 TP auf 16.6 TP "
    "reduziert, was der Bundesrat abgelehnt hat.",
    "the other direction": "Die Auftragstaxe 4700.00 wird von 21.6 TP auf 16.6 TP erhöht.",
    "both directions": "Die Auftragstaxe 4700.00 wird von 21.6 TP auf 16.6 TP reduziert statt "
    "erhöht.",
    "the direction in another clause": "Die Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP, die "
    "reduziert wird.",
    **{
        f"the direction of another position, {name}": "Die Senkung der Auftragstaxe 4700.00 von "
        f"21.6 TP auf 16.6 TP unterliegt der Prüfung{mark} Der Tarif der Position 1006.00 sinkt."
        for name, mark in (
            ("colon", ":"), ("dash", " –"), ("bracket", " ("), ("sentence", "."), ("and", " und"),
        )
    },
    "a step that falls away": "Die Senkung der Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP "
    "entfällt: Der Tarif der Position 1006.00 sinkt.",
    "reduced and raised again": "Die Auftragstaxe 4700.00 wird von 21.6 TP auf 16.6 TP reduziert und "
    "danach erhöht.",
    "another pair": "Die Auftragstaxe 4700.00 wird von 21.6 TP auf 17.6 TP reduziert.",
    "a question": "Wird die Auftragstaxe 4700.00 von 21.6 TP auf 16.6 TP reduziert?",
    "no text": None,
    "an empty text": "",
}


def _says(text: str | None):
    return lambda item: check(item, "commentary").update(text=text)


@pytest.mark.parametrize("text", COUNTER.values(), ids=COUNTER)
def test_the_commentary_is_no_source_of_a_step_it_does_not_affirm(text):
    item = stored("4700.00", _says(text))

    refuses(confirm(SOURCED, item), NOT_AFFIRMED)
    assert confirm(STEP, item)  # the amendment still confirms the step itself


MARKERS = (  # the closed list, a star for any ending; a word of it anywhere refuses the attribution
    "nicht* nichts nie niemals niemand mitnichten kein* weder ohne statt* anstatt anstelle entgegen "
    "gegen "  # negation
    "nur erst lediglich bloss einzig ausschliesslich ausser ausgenommen höchstens maximal teilweise "
    "versuchsweise vorübergehend* vorläufig* provisorisch* befristet* bis "  # restriction
    "wenn falls sofern soweit ob eventuell allenfalls vorbehältlich vorbehalt* soll sollen sollte* "
    "kann könne* könnte* darf dürfe* dürfte* muss müsse* müsste* möchte* würde* wäre* hätte* "
    "möglicherweise vielleicht vermutlich voraussichtlich theoretisch hypothetisch "  # condition
    "werde sei seien habe angeblich* vermeintlich* "  # reported speech
    "antrag* beantragt* vorschlag* vorschläg* schlägt vorgeschlagen* empfiehlt empfohlen* empfehl* "
    "geplant* plant gefordert* fordert* verlangt* erwogen* geprüft* prüft "  # proposal
    "abgelehnt* ablehn* abzulehnen lehnt* verworfen* verzicht* zurückgewiesen* zurückgezogen* "
    "aufgehoben* widerrufen* rückgängig hinfällig gestrichen* ausgesetzt* unterbleibt unterlassen* "
    "gescheitert* scheitert* entfäll* entfall* entfiel* "  # rejection
    "bestritten* bestreitet strittig* umstritten* fraglich* ungeklärt* unzutreffend* unrichtig* "
    "unwahr* falsch* fälschlich* fehler* irrig* irrtum* irrtümlich*"  # doubt and error
).split()


@pytest.mark.parametrize("marker", MARKERS)
def test_each_marker_refuses_the_attribution(marker):
    endings = ("", "e", "en") if marker.endswith("*") else ("",)
    for word in (marker.rstrip("*") + e for e in endings):
        for written in (word, word.capitalize()):
            text = f"{written}: Die Auftragstaxe 4700.00 wird von 21.6 TP auf 16.6 TP reduziert."
            refuses(confirm(SOURCED, stored("4700.00", _says(text))), NOT_AFFIRMED)
    assert confirm(SOURCED, stored("4700.00", _says(text.partition(": ")[2])))  # without it


def test_the_marker_list_is_this_one_and_holds_what_the_ticket_names():
    assert sorted(bc.UNAFFIRMED) == sorted(MARKERS)
    ticket = (
        "nicht nie keine keiner weder ohne statt anstatt entgegen nur erst lediglich versuchsweise "
        "würde würden wäre wären sollte sollten vorgeschlagen beantragt beantragte abgelehnt "
        "verworfen verzichtet"
    )
    for word in ticket.split():
        assert bc.NOT_AFFIRMED.search(f"Das ist {word} so."), word


def test_the_stored_sentence_of_4700_affirms_its_step_and_no_other():
    assert confirm(SOURCED, stored("4700.00"))
    assert confirm("Laut Kommentar der Ausgabe 2026-07-01 sinkt die Position 4700.00 von 21.6 TP auf "
                   "16.6 TP.", stored("4700.00"))  # fmt: skip
    assert confirm("Laut Kommentar steigt die Position 1368.00 von 59.4 TP auf 64.4 TP.",
                   stored("1368.00"))  # fmt: skip
    # the same sentence prints the step of 1368.00 as well: it is no step of 4700.00
    assert not confirm("Laut Kommentar steigt die Position 4700.00 von 59.4 TP auf 64.4 TP.",
                       stored("4700.00"))  # fmt: skip


def test_a_shortened_commentary_sentence_affirms_nothing():
    def shortened(item: dict) -> None:
        text = check(item, "commentary")["text"]
        for entry in item["commentary"]:
            entry["shortened"] = entry["shortened"] or entry["text"] == text

    refuses(confirm(SOURCED, stored("4700.00", shortened)), NOT_AFFIRMED)


# --- through the whole gate -----------------------------------------------------------------------


def through_the_gate(text: str, *positions: dict) -> answer_gate.Gated:
    """One uncited statement with no judge asked: only the code could release it."""
    return answer_gate.gate(
        {"status": "answered", "claims": [{"text": text, "citations": []}], "missing_evidence": []},
        positions=list(positions),
        records={},
        supplied=(),
        excerpts={},
        anchors=anchors_of(*positions),
        editions=[JUL],
        earlier=JAN,
        second=second_check.BASELINE,
    )


@pytest.mark.parametrize(
    ("text", "code", "change"),
    [
        (DATED, "1745.00", UNCHANGED),
        (IN_EDITION, "1745.00", UNCHANGED),
        (DATED, "1745.00", _entry("Die Änderungen treten per 1. August 2026 in Kraft.")),
        (DATED, "1745.00", _entry(ELSEWHERE[0], "commentary", None)),
        (TARIFF_OF_1779[0], "1779.00", None),
        (STEP, "4700.00", ONE_VALUE),
        (SOURCED, "4700.00", _says(COUNTER["negated"])),
    ],
    ids=["no change", "no change, edition", "in force", "commentary", "added", "one value", "source"],
)
def test_the_gate_does_not_release_what_the_code_no_longer_confirms(text, code, change):
    if change:  # as stored the code confirms it; a printed edition the number guard still refuses
        (row,) = through_the_gate(text, stored(code)).protocol["gate"]["statements"]
        assert row["brief"]["confirmed"]
        assert (row["released"], row["confirmed_by"], row["cause"]) == (
            (False, None, "place_not_cited") if text == IN_EDITION else (True, "brief", None)
        )

    gated = through_the_gate(text, stored(code, change))

    (row,) = gated.protocol["gate"]["statements"]
    assert (row["brief"]["confirmed"], row["released"], row["confirmed_by"]) == (False, False, None)
    assert row["brief"]["word"] and row["brief"]["why"]
    assert gated.answer["claims"] == []


# --- G8: the code confirms no entry into force ------------------------------------------------------

IN_FORCE = {  # every spelling of the two forms, with one, two and no named position
    "one": ("Die Änderung der Position {a} tritt per 1. Juli 2026 in Kraft.", 1),
    "one, von": ("Die Änderungen von Position {a} treten per 1. Juli 2026 in Kraft.", 1),
    "two": ("Die Änderungen der Positionen {a} und {b} treten per 1. Juli 2026 in Kraft.", 2),
    "none": ("Die Änderung tritt per 1. Juli 2026 in Kraft.", 1),
    "none, plural": ("Die Änderungen treten ab dem 01.07.2026 in Kraft.", 2),
    "none, of the positions": ("Die Änderungen der Positionen treten zum 2026-07-01 in Kraft.", 2),
    "none, edition": ("Die Änderung tritt am 1. Juli 2026 in Kraft (Ausgabe 2026-07-01).", 1),
    "another date": ("Die Änderung der Position {a} tritt per 1. August 2026 in Kraft.", 1),
}


@pytest.mark.parametrize(("text", "count"), IN_FORCE.values(), ids=IN_FORCE)
@pytest.mark.parametrize(
    ("a", "b", "status"),
    [("1012.00", "1779.00", "supported"), ("1745.00", "4700.00", "to_check")],
    ids=["supported", "to_check"],
)
def test_the_code_confirms_no_entry_into_force(text, count, a, b, status):
    positions = [stored(c) for c in (a, b)[:count]]
    for p in positions:
        assert {c["part"]: c["status"] for c in p["coverage"]}["in_force"] == status

    found = confirm(text.format(a=a, b=b), *positions)

    refuses(found, NO_ENTRY)


@pytest.mark.parametrize("name", IN_FORCE)
def test_the_gate_never_releases_an_entry_into_force_on_the_code_s_word(name):
    text = IN_FORCE[name][0].format(a="1745.00", b="1012.00")
    (row,) = through_the_gate(text, stored("1745.00"), stored("1012.00")).protocol["gate"][
        "statements"
    ]

    cause = "brief_unconfirmed" if name == "another date" else "uncited"
    assert (row["released"], row["confirmed_by"], row["cause"]) == (False, None, cause)


# --- the eight LIVE runs of 17 December -----------------------------------------------------------


def test_the_code_confirms_in_the_live_runs_what_it_did_except_the_entry_into_force():
    """The briefs of the runs' positions are stored; the records themselves stay as they ran."""
    made, recorded = {}, {}
    for run in second_check_runs.runs():
        positions = [stored(code) for code in run["positions"]]
        by = {r["index"]: r for r in run["gate"]["statements"] if r["where"] == "claims"}
        for at, claim in enumerate((run["answer"] or {"claims": []})["claims"]):
            made[run["run_id"], at] = confirm(claim["text"], *positions)
            recorded[run["run_id"], at] = by[at]["confirmed_by"] == "brief"

    assert (len(second_check_runs.runs()), len(made), sum(recorded.values())) == (8, 51, 7)
    ((key, found),) = [(k, c) for k, c in made.items() if bool(c) != recorded[k]]
    assert key == ("ca-20261217T025037Z-7b281ee0", 3)
    assert recorded[key] and found.word == "in Kraft" and found.why == NO_ENTRY
