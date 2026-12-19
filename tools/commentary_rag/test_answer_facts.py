"""Offline tests for the facts stated beside the question (product_evidence.facts, issue #189).

The briefs are those of the July 2026 import, as committed for the replays; the passages are the
public commentaries of both development editions as the product cuts them.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import brief_confirmation
import gate_replay
import number_guard
import passage_links
import passage_replay
import product_evidence as pe

BRIEFS = {c: p["item"] for c, p in gate_replay.inputs()["positions"].items()}
RECORDS = passage_replay.inputs()["after"]
REPLAY = gate_replay.EVIDENCE / "2026-12-16-facts-guard/replay"
STEPS = json.loads((REPLAY / "confirmed-steps.json").read_text(encoding="utf-8"))["positions"]
BRIEFS["1012.00"] = json.loads((REPLAY / "brief-1012.json").read_text(encoding="utf-8"))["item"]
S24_3, S25_5, S25_1 = "2026-07-01/p5/s2.4/3", "2026-07-01/p6/s2.5/5", "2026-07-01/p7/s2.5/1"
FORM = re.compile(r"^Satz in fester Form: «(.+)»$", re.MULTILINE)


def stated(codes: list[str], supplied: list[str]) -> str:
    """The facts as the product puts them together, for passages given at the start."""
    positions = passage_links.resolved([BRIEFS[c] for c in codes], RECORDS)
    dated = [v for p in positions if (v := passage_links.validity(p, RECORDS))]
    passages = [RECORDS[pid] for pid in supplied]
    return pe.facts(
        positions, {}, [], passages=passages, in_force=passage_links.in_force(dated, passages)
    )


# --- the official change in a sentence the code confirms -----------------------------------------


def confirm(text: str, code: str) -> brief_confirmation.Confirmation:
    stored = [STEPS[code], STEPS["4700.00" if code != "4700.00" else "1006.00"]]
    return brief_confirmation.confirm(
        text,
        [p["item"] for p in stored],
        anchors=[a for p in stored for a in p["anchors"]],
        editions=["2026-07-01"],
    )


def test_the_confirmed_steps_are_the_twelve_of_july():
    assert len(STEPS) == 12
    assert {s["edition"] for p in STEPS.values() for s in p["item"]["tax_point_steps"]} == {
        "2026-07-01"
    }  # the edition of January has no earlier one in the manifest: no step of it is confirmed


@pytest.mark.parametrize("code", STEPS)
def test_every_confirmed_step_has_a_sentence_the_code_confirms_and_the_guard_passes(code):
    item = STEPS[code]["item"]
    (sentence,) = FORM.findall(pe.facts([item], {}, []))
    read = confirm(sentence, code)

    assert read and read.positions == (code,)
    assert not number_guard.check(sentence, [], [item], confirmed=read.positions, names=read.names)

    ((a, b),) = [(s["from_value"], s["to_value"]) for s in item["tax_point_steps"]]
    turned = {"sinkt": "steigt", "steigt": "sinkt"}
    verb = next(v for v in turned if f" {v} " in sentence)
    other = "1006.00" if code != "1006.00" else "1245.00"
    for changed in (
        sentence.replace(f"auf {b} ", "auf 17.3 "),
        sentence.replace(f"von {a} ", "von 17.3 "),
        sentence.replace(f" {verb} ", f" {turned[verb]} "),
        sentence.replace(code, f"{code} ({STEPS[other]['item']['designation']})"),
        sentence.replace(code, other),
    ):
        assert changed != sentence and not confirm(changed, code), changed


def test_the_sentence_of_the_demo_question():
    text = stated(["4700.00"], [S25_5, S24_3])

    assert FORM.findall(text) == ["Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."]
    assert FORM.findall(stated(["1368.00"], [S25_5])) == [
        "Die Position 1368.00 steigt von 59.4 TP auf 64.4 TP."
    ]
    assert text.count(pe.FIXED_FORM) == 1


def test_two_positions_have_a_sentence_each_and_one_instruction():
    text = stated(["4700.00", "1006.00"], [S25_5, S24_3])

    assert FORM.findall(text) == [
        "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.",
        "Die Position 1006.00 sinkt von 47.7 TP auf 38.2 TP.",
    ]
    assert text.count(pe.FIXED_FORM) == 1


def _with(code: str, **changed) -> dict:
    return {**STEPS[code]["item"], **changed}


@pytest.mark.parametrize(
    "position",
    [
        BRIEFS["6107.35"],  # its text changes, its tax points stay
        _with(  # the amendment prints another value
            "4700.00",
            checks=[
                {**c, "status": "conflict"} if c["source"] == "official_amendment" else c
                for c in STEPS["4700.00"]["item"]["checks"]
            ],
        ),
        _with(  # new in the list: no step from a value to another
            "4700.00",
            changes=[{"field": "tax_points", "from_value": None, "to_value": "16.6"}],
            tax_point_steps=[{"edition": "2026-07-01", "from_value": None, "to_value": "16.6"}],
        ),
        _with(  # two editions, two steps: no one sentence says both
            "4700.00",
            tax_point_steps=[
                {"edition": "2026-01-01", "from_value": "21.6", "to_value": "20"},
                {"edition": "2026-07-01", "from_value": "20", "to_value": "16.6"},
            ],
        ),
    ],
    ids=["text change", "conflict", "added", "two steps"],
)
def test_without_one_confirmed_step_there_is_no_sentence_to_repeat(position):
    text = pe.facts([position], {}, [])

    assert text and not FORM.findall(text) and pe.FIXED_FORM not in text


# --- the passage that says from when a change applies --------------------------------------------

SENTENCE_24 = (
    "Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen "
    "handelt, treten per 1. Juli 2026 in Kraft."
)


def in_force(text: str) -> list[str]:
    return [line for line in text.splitlines() if line.startswith("Belegtes Inkrafttreten")]


def test_a_date_tied_by_its_section_names_the_section_and_no_position():
    assert in_force(stated(["4700.00"], [S25_5, S24_3])) == [
        f"Belegtes Inkrafttreten: Passage {S24_3} (Abschnitt 2.4) nennt «{SENTENCE_24}» "
        "Zitiere für das Inkrafttreten diese Passage."
    ]
    assert SENTENCE_24 in RECORDS[S24_3]["text"]


def test_a_date_tied_by_its_heading_names_the_position():
    assert in_force(stated(["1368.00"], [S25_5, S25_1])) == [
        f"Belegtes Inkrafttreten der Position 1368.00: Passage {S25_1} (Abschnitt 2.5) nennt "
        "«Diese Änderung tritt per 1. Juli 2026 in Kraft.» Zitiere für das Inkrafttreten diese "
        "Passage."
    ]


def test_two_positions_dated_by_one_passage_have_one_line():
    (line,) = in_force(stated(["4700.00", "1006.00"], [S25_5, S24_3]))

    assert line.startswith(f"Belegtes Inkrafttreten: Passage {S24_3} ")


def test_a_dating_passage_that_was_not_supplied_is_not_named():
    text = stated(["4700.00", "1368.00"], [S25_5, S25_1])  # the date of 4700.00 has no place

    assert [S25_1 in line for line in in_force(text)] == [True]
    assert S24_3 not in text
    assert in_force(stated(["1368.00"], [S25_5])) == []


# --- how a statement is written ------------------------------------------------------------------

RULES = (
    "Schreibe keine Quellenangabe in den Text einer Aussage: keine Passagen-ID, keine Seitenzahl, "
    "keine Abschnittsnummer, kein Datum der Ausgabe und keinen Dokumenttitel. Die Zitierung nennt "
    "die Quelle. Wo die Ausgabe wichtig ist, sage «in der neuen Ausgabe» oder «zuvor».",
    "Gib Einschränkungen, Bedingungen und Vorbehalte der Passagen mit wieder (etwa «im "
    "Zusammenhang mit …», «bei rund der Hälfte», «vorsichtig geschätzt», «scheint plausibel», "
    "«häufig», «etwa mittels»); ohne sie sagt die Aussage mehr als die Passage.",
    "Verbinde eine Begründung, einen Zweck oder eine Folge nur mit dem, worauf die Passage sie "
    "bezieht; Begründungen für verschiedene Dinge gehören in getrennte Aussagen, was zum selben "
    "Gegenstand gehört, in eine.",
)


@pytest.mark.parametrize("codes", [["4700.00"], ["1368.00"], ["6107.35"], ["4700.00", "1368.00"]])
def test_the_rules_stand_once_beside_the_facts_of_every_selection(codes):
    lines = stated(codes, [S25_5, S24_3]).splitlines()

    assert [lines.count(rule) for rule in RULES] == [1, 1, 1]


def test_without_a_position_nothing_is_said():
    assert pe.facts([], {}, []) == ""


def test_the_facts_line_names_no_page_of_the_amendment():
    """The model copied "Änderungsdokument S. 25" into its statements, where no passage prints it.
    The reasons the checks give keep the page (test_answer_check, test_product_evidence)."""
    text = stated(["4700.00"], [S25_5])

    assert "- 4700.00 (Auftragstaxe): Taxpunkte 21.6 → 16.6.\n" in text
    assert "Änderungsdokument S." not in text
    assert pe._summary(BRIEFS["4700.00"], {}) == "Taxpunkte 21.6 → 16.6; Änderungsdokument S. 25"


# part G of the pair B ticket (2026-12-19), the ticket's words: an experiment of its own
CITED_ONLY = (
    "Gib jede amtliche Änderung, für die ein Satz in fester Form vorgegeben ist, genau in dieser "
    "Form wieder. Für alle weiteren Aussagen verwende ausschliesslich Informationen, die ihre "
    "jeweils zitierte Kommentarstelle vollständig belegt. Übernimm frühere Werte, unveränderte "
    "Taxpunkte und Angaben aus den Bemerkungen nur dann in eine solche Aussage, wenn die zitierte "
    "Kommentarstelle sie selbst nennt. Trenne die Gültigkeit eines Referenzdokuments vom "
    "Inkrafttreten einer Änderung der Analysenliste: formuliere sie als getrennte Aussagen und "
    "bewahre alle Einschränkungen und Zuordnungen der Quelle."
)


@pytest.mark.parametrize("codes", [["4700.00"], ["1012.00"], ["4700.00", "1368.00"]])
def test_the_verified_facts_say_once_what_a_statement_beside_a_fixed_form_may_carry(codes):
    """In the block of the verified facts, after «Widersprich diesen Angaben nicht.», and the
    fixed-form instructions as they were (their wording pins the version: test_source_place)."""
    lines = stated(codes, [S25_5, S24_3]).splitlines()
    start = lines.index(next(line for line in lines if line.startswith("Verifizierte Angaben des Briefs")))
    before = next(n for n, line in enumerate(lines) if line.startswith("Widersprich diesen Angaben nicht."))

    assert pe.CITED_ONLY == CITED_ONLY
    assert lines.count(CITED_ONLY) == 1
    assert lines.index(CITED_ONLY) == before + 1 > start
    assert lines.count(pe.FIXED_FORM) == (1 if FORM.search("\n".join(lines)) else 0)


def test_unverified_facts_alone_do_not_carry_the_sentence_of_part_g():
    brief = {**BRIEFS["4700.00"], "coverage": [{"part": "official_amendment", "status": "open", "detail": "Offen."}]}
    text = pe.facts([brief], {}, [])

    assert "Nicht amtlich bestätigte Angaben" in text and "Verifizierte Angaben" not in text
    assert CITED_ONLY not in text


def test_the_version_of_the_facts_follows_their_wording(monkeypatch):
    version = pe.facts_version()

    assert re.fullmatch(r"facts/2 [0-9a-f]{12}", version)
    monkeypatch.setattr(pe, "RULES", (*pe.RULES[:-1], "Anders gesagt."))
    assert pe.facts_version() != version


# --- the passage that dates a change among the five of the start ---------------------------------


def start(codes: list[str]) -> tuple[list[tuple[str, str]], list[dict]]:
    """The starting passages of a question on its own, and the dates that found no place."""
    placed = passage_links.resolved([BRIEFS[c] for c in codes], RECORDS)
    dated = [v for p in placed if (v := passage_links.validity(p, RECORDS))]
    seeded = pe.seed(placed, RECORDS, passage_replay.EDITIONS, pe.CANDIDATES)
    chosen = pe.assemble(
        seeded,
        [],
        [],
        positions=placed,
        validity=[v.passage_id for v in dated],
        continued=passage_links.continuations(RECORDS),
        linking=pe.linking(placed, seeded, RECORDS),
    )
    return chosen, passage_links.without_place(dated, dict(chosen))


def test_a_passage_of_the_brief_that_dates_the_change_is_named_for_the_date():
    """1368.00: page 7 is one of the brief's passages and prints the date of section 2.5."""
    chosen, missing = start(["1368.00"])

    assert chosen[:3] == [(S25_5, "brief"), (S25_1, "validity"), ("2026-07-01/p6/s2.5/2", "brief")]
    assert [how for _, how in chosen].count("validity") == 1
    assert missing == []


def test_a_date_without_a_place_is_recorded_with_its_position():
    codes = ["1006.00", "1012.00", "1368.00"]
    chosen, missing = start(codes)

    assert len(chosen) == 5
    assert missing == [
        {"position": "1012.00", "passage_id": "2026-07-01/p4/s2.2/1", "reason": "no free place"}
    ]
    assert "2026-07-01/p4/s2.2/1" not in stated(codes, [pid for pid, _ in chosen])
