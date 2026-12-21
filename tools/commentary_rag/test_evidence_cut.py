"""The cuts of the evidence answer (evidence_cut.py): which span of which passage is one sentence,
where a sentence goes on in the next passage, where a list ends, and whether the page of the checked
PDF spells each part. The texts are the public BAG commentary of 1 July 2026 as the index holds it
(sections 2.2, 2.3 and 2.5); the page words and lines are written out by hand from that PDF."""

from __future__ import annotations

import evidence_cut as ec
import pytest

DOC = "d" * 64
TITLE_22 = (
    "Positionen betreffend Immunhämatologie 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, "
    "1744.00, 1745.00: Aktualisierung des Referenzdokumentes"
)
BODY_22 = (
    "Das Referenzdokument «Transfusionsmedizinische Laboruntersuchungen an Patientenproben. "
    "Empfehlungen der SVMT und der B-CH SRK für Fachpersonen, Laboratorien und medizinische "
    "Institutionen zu immunhämatologischen und molekularen Untersuchungen an Patientenblutproben» "
    "zu den immunhämatologischen Positionen 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00 "
    "und 1745.00 wird auf die neue seit 01.02.2026 gültige Version aktualisiert."
)
DATE = "Diese Änderungen treten per 1. Juli 2026 in Kraft."
REDUCED = (
    "Basierend auf dem per 1. Juli 2025 in Kraft getretenen plausibilisierten Tarif von 59.4 TP für "
    "die Position 1368.00 sowie dem ursprünglichen Tarif von 21.6 TP für 4700.00, wird die gesamte "
    "Vergütung für das Neugeborenen-Screening Schweiz beibehalten, indem der Tarif für die Position "
    "1368.00 von 59.4 TP auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP "
    "reduziert wird."
)
REASON = (
    "Die Begründung dafür ist, dass die Argumente zur Reduktion der Auftragstaxe im spezifischen "
    "Falle des Neugeborenen-Screenings nicht zutreffen:"
)
BULLET_1 = (
    "• Als einziger Anbieter der Analyse ist davon auszugehen, dass das Laboratorium keine «fees for "
    "service» entrichtet."
)
BULLET_2 = (
    "• Das Argument der Zentralisierung der Laborlandschaft trifft nicht zu, da das Laboratorium "
    "seit vielen Jahren das einzige in der Schweiz ist, welches die Analyse anbietet."
)
EVALUATION = (
    "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation und muss im Rahmen der "
    "Tarifrevision der Analysenliste (transAL-2) basierend auf dem neuen Tarifmodell neu berechnet "
    "werden."
)
IN_FORCE = "Diese Änderung tritt per 1. Juli 2026 in Kraft."


def record(pid: str, text: str, section: str, title: str | None = None) -> dict:
    page = int(pid.split("/")[1][1:])
    return {
        "passage_id": pid,
        "edition": "2026-07-01",
        "page": page,
        "section": section,
        "section_title": title,
        "text": text,
        "document_sha256": DOC,
    }


RECORDS = {
    r["passage_id"]: r
    for r in (
        record("2026-07-01/p3/s2.2/1", f"2.2 {TITLE_22} {BODY_22}", "2.2", TITLE_22),
        record("2026-07-01/p4/s2.2/1", DATE, "2.2", TITLE_22),
        record("2026-07-01/p4/s2.3/2", f"In der AL wird die Referenzierung angepasst. {DATE}", "2.3"),
        record("2026-07-01/p4/s2.3/fn1", "6203.56, 6203.60", "2.3"),
        record("2026-07-01/p6/s2.5/5", f"{REDUCED} {REASON}", "2.5"),
        record("2026-07-01/p6/s2.5/fn4", "Medienmitteilung Kostendämpfung", "2.5"),
        record(
            "2026-07-01/p7/s2.5/1", f"{BULLET_1} {BULLET_2} {EVALUATION} {IN_FORCE}", "2.5"
        ),
    )
}


class Lines:
    """Where a text starts on its page, as the PDF's lines put it: page 7 sets the bullets' text
    at x 121 and the paragraph after them at the margin, x 85."""

    def __init__(self, starts: dict[str, tuple[bool, float]]) -> None:
        self.starts = starts

    def start(self, document_sha256: str, page: int, text: str):
        """The line start the page shows for a text, by its first words."""
        return next((at for words, at in self.starts.items() if text.startswith(words)), None)


PAGE_7 = Lines(
    {
        "Als einziger Anbieter": (True, 121.0),
        "Das Argument der Zentralisierung": (True, 121.0),
        "Der Tarif der Position 1368.00": (True, 85.0),
        "Diese Änderung tritt": (True, 85.0),
    }
)


def units(records=RECORDS, layout=PAGE_7) -> dict[str, ec.Unit]:
    return {u.text: u for u in ec.units(records, layout)}


def test_the_heading_is_cut_off_by_its_title_and_the_sentence_starts_after_it() -> None:
    cut = units()
    heading = cut[f"2.2 {TITLE_22}"]
    assert heading.kind == "heading"
    assert (heading.segments[0].start, heading.segments[0].end) == (0, len(f"2.2 {TITLE_22}"))
    sentence = cut[BODY_22]  # the full stop inside «...» does not end it
    assert sentence.kind == "sentence" and not sentence.problems
    (segment,) = sentence.segments
    assert RECORDS[segment.passage_id]["text"][segment.start : segment.end] == BODY_22


def test_a_date_does_not_end_a_sentence_and_footnotes_are_never_cut() -> None:
    cut = units()
    assert REDUCED in cut and cut[REDUCED].kind == "sentence"
    assert not any(s.passage_id.endswith(("fn1", "fn4")) for u in cut.values() for s in u.segments)
    dates = [u for u in ec.units(RECORDS, PAGE_7) if u.text == DATE]
    assert [u.section for u in dates] == ["2.2", "2.3"]  # the same words, two sentences


def test_a_list_runs_from_its_colon_over_the_page_to_the_paragraph_at_the_margin() -> None:
    cut = units()
    joined = f"{REASON} {BULLET_1} {BULLET_2}"
    reason = cut[joined]
    assert reason.kind == "list" and not reason.problems
    assert [(s.passage_id, s.text) for s in reason.segments] == [
        ("2026-07-01/p6/s2.5/5", REASON),
        ("2026-07-01/p7/s2.5/1", f"{BULLET_1} {BULLET_2}"),
    ]
    assert cut[EVALUATION].kind == "sentence" and cut[IN_FORCE].kind == "sentence"


def test_a_sentence_after_a_bullet_that_the_page_sets_in_the_bullet_belongs_to_it() -> None:
    inside = Lines({**PAGE_7.starts, "Der Tarif der Position 1368.00": (True, 121.0)})
    cut = units(layout=inside)
    assert f"{REASON} {BULLET_1} {BULLET_2} {EVALUATION}" in cut


def test_a_list_whose_end_the_page_does_not_show_is_not_certain() -> None:
    unknown = Lines({k: v for k, v in PAGE_7.starts.items() if not k.startswith("Der Tarif")})
    reason = next(u for u in ec.units(RECORDS, unknown) if u.text.startswith(REASON))
    assert reason.problems  # printed as blocked, with its reason


def test_a_passage_that_ends_open_goes_on_in_the_next_one_of_its_section() -> None:
    records = {
        "2026-07-01/p3/s2.2/1": record(
            "2026-07-01/p3/s2.2/1", f"2.2 {TITLE_22} Das Referenzdokument wird", "2.2", TITLE_22
        ),
        "2026-07-01/p4/s2.2/1": record(
            "2026-07-01/p4/s2.2/1", f"aktualisiert. {DATE}", "2.2", TITLE_22
        ),
    }
    cut = units(records)
    joined = cut["Das Referenzdokument wird aktualisiert."]
    assert [s.passage_id for s in joined.segments] == [
        "2026-07-01/p3/s2.2/1",
        "2026-07-01/p4/s2.2/1",
    ]


@pytest.mark.parametrize(
    ("before", "word"),
    [("Das gilt für Nr", "Nr"), ("Siehe Abs", "Abs"), ("Das gilt laut A", "A")],
)
def test_a_full_stop_after_an_abbreviation_or_a_lone_letter_is_no_certain_end(
    before: str, word: str
) -> None:
    records = {
        "2026-07-01/p8/s4.1/1": record(
            "2026-07-01/p8/s4.1/1", f"{before}. Neue Regeln gelten. Danach endet es.", "4.1"
        )
    }
    cut = ec.units(records, PAGE_7)
    assert any(u.problems for u in cut), word


# --- the page check -------------------------------------------------------------------------


def words(*texts: str) -> list[str]:
    return [w for t in texts for w in t.split()]


def test_the_page_spells_a_segment_over_line_break_hyphens() -> None:
    page = words("Das Referenzdokument «Transfusionsmedizinische Laboruntersuchungen an", "Emp-", "fehlungen")
    assert ec.spelled(page, "Das Referenzdokument «Transfusionsmedizinische Laboruntersuchungen an Empfehlungen") == [0]
    # a word the text joined where the page breaks a compound: "Neugeborenen-" + "Screening"
    assert ec.spelled(words("das Neugeborenen-", "Screening Labor"), "das NeugeborenenScreening Labor") == [0]
    assert ec.spelled(words("das Neugeborenen-", "Screening Labor"), "das Neugeborenen-Screening Labor") == [0]


def test_only_the_detected_digit_at_its_place_is_skipped() -> None:
    raw = ["Von", "2019", "3", "bis", "2023"]
    assert ec.spelled(raw, "Von 2019 bis 2023") == []
    for markers in ([(2, "4")], [(1, "3")]):
        assert ec.spelled(ec.marked_lines([raw], markers)[0], "Von 2019 bis 2023") == []
    page = ec.marked_lines([raw], [(2, "3")])[0]
    assert ec.spelled(page, "Von 2019 bis 2023") == [0]
    assert ec.spelled(page, "Von bis 2023") == []
    assert ec.spelled(ec.marked_lines([raw], [(2, "3"), (3, "bis")])[0], "Von 2019 2023") == []
    assert ec.spelled(page, "Von 2019 bis") == [0]
    assert ec.spelled(page, "bis 2023") == [3]


def test_mark_inside_a_word_joins_its_parts_and_prints_no_mark() -> None:
    lines = ec.marked_lines([["Neugeborenen-"], ["Screening", "2025", "4", ")."]], [(3, "4")])
    stored = "NeugeborenenScreening 2025)."
    assert ec.spelled([w for line in lines for w in line], stored) == [0]
    assert ec.printed(lines, stored) == "Neugeborenen-Screening 2025)."
    assert ec.spelled(words("2025 4 )."), "2025).") == []
    assert ec.spelled(words("2025 4)."), "2025).") == []


@pytest.mark.parametrize(
    "digit_height,note,expected",
    [(6, "3", [0]), (10, "3", []), (6, "4", []), (6, None, [])],
)
def test_only_section_reader_can_identify_a_mark(monkeypatch, digit_height, note, expected):
    import section_reader  # noqa: PLC0415

    body = [
        ("Von", 0, 0, 15, 10), ("2019", 20, 0, 35, 10), ("3", 36, 0, 39, digit_height),
        ("bis", 40, 0, 50, 10), ("2023", 55, 0, 75, 10),
    ]
    foot = [(note, 0, 60, 5, 65), ("Text", 10, 60, 30, 68)] if note else []
    monkeypatch.setattr(section_reader, "_pages_of_words", lambda *_: [body + foot])
    marks = ec.marker_boxes(b"synthetic")
    assert ec.spelled(ec.page_tokens(body, 1, marks), "Von 2019 bis 2023") == expected
    assert ec.spelled(ec.page_tokens(body, 2, marks), "Von 2019 bis 2023") == []
    shifted = [*body[:2], ("3", 37, 0, 40, digit_height), *body[3:]]
    assert ec.spelled(ec.page_tokens(shifted, 1, marks), "Von 2019 bis 2023") == []


def test_identical_line_context_cannot_turn_a_regular_digit_into_a_call(monkeypatch):
    import section_reader  # noqa: PLC0415

    call = [("Jahr", 0, 0, 15, 10), ("3", 16, 0, 19, 6), ("bis", 20, 0, 30, 10)]
    regular = [("Jahr", 0, 20, 15, 30), ("3", 16, 20, 19, 30), ("bis", 20, 20, 30, 30)]
    foot = [("3", 0, 60, 5, 65), ("Text", 10, 60, 30, 68)]
    monkeypatch.setattr(section_reader, "_pages_of_words", lambda *_: [call + regular + foot])
    assert len(section_reader.markers(b"synthetic")) == 1
    assert ec.spelled(ec.page_tokens(call + regular, 1, ec.marker_boxes(b"synthetic")), "Jahr bis") == []


def test_the_occurrence_of_an_equal_sentence_counts_in_reading_order() -> None:
    page = words(DATE, "2.3 Konstitutionelle", "In der AL wird die Referenzierung angepasst.", DATE)
    cut = ec.units(RECORDS, PAGE_7)
    checked = ec.checked(cut, {(DOC, 4): page})
    dates = [u for u in checked if u.text == DATE]
    assert [(u.section, u.segments[0].occurrence, u.problems) for u in dates] == [
        ("2.2", 0, ()),
        ("2.3", 1, ()),
    ]


def test_a_segment_the_page_does_not_spell_is_a_problem_of_its_unit() -> None:
    cut = [u for u in ec.units(RECORDS, PAGE_7) if u.text == DATE]
    checked = ec.checked(cut, {(DOC, 4): words("Diese Änderung tritt per 1. Juli 2026 in Kraft.")})
    assert all(u.problems for u in checked)
    unread = ec.checked(cut, {})
    assert all(u.problems for u in unread)  # a page that could not be read checks nothing


# --- the sentence as its page prints it ------------------------------------------------------


def test_a_hyphen_lost_before_a_capital_at_a_line_break_stands_again_and_nothing_else_changes() -> None:
    lines = [["beantragte", "das", "Neugeborenen-"], ["Screening", "Labor", "des", "Universitäts-Kinderspital", "die", "Emp-"], ["fehlung."]]
    stored = "beantragte das NeugeborenenScreening Labor des Universitäts-Kinderspital die Empfehlung."
    assert ec.printed(lines, stored) == (
        "beantragte das Neugeborenen-Screening Labor des Universitäts-Kinderspital die Empfehlung."
    )


def test_a_text_the_page_already_prints_with_its_hyphens_and_spellings_stays_as_it_is() -> None:
    lines = [["Empfehlungen", "der", "SVMT", "und", "der", "B-CH", "SRK"], ["für", "Fachpersonen."]]
    stored = "Empfehlungen der SVMT und der B-CH SRK für Fachpersonen."
    assert ec.printed(lines, stored) == stored  # «SVMT» stays «SVMT»: no spelling is normalised
    assert ec.printed([["Empfehlungen", "der", "SVTM"]], stored) == stored  # not spelled: stored text


def test_a_hyphen_in_the_middle_of_a_line_is_no_line_break() -> None:
    lines = [["Haupt-", "Neben", "Text"]]
    assert ec.printed(lines, "HauptNeben Text") == "HauptNeben Text"


def test_the_occurrence_picks_the_place_of_a_repeated_text() -> None:
    # the same stored text twice on the page: only the second place breaks the line at the hyphen
    lines = [["die", "Neugeborenen-", "Screening", "Labor", "und"], ["die", "Neugeborenen-"], ["Screening", "Labor"]]
    stored = "die NeugeborenenScreening Labor"
    assert ec.printed(lines, stored, 0) == stored
    assert ec.printed(lines, stored, 1) == "die Neugeborenen-Screening Labor"
