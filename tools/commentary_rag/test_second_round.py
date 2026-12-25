"""What Erhan found missing in his second round of 25 December 2026, and what he decided on sheet 48b, offline from recorded inputs.

The expectations come from his answers, from the questions with their positions and spans, from the footnote the commentary
prints and from erwartet-48b.json, which was made outside this repository (docs/evidence/2026-12-25-second-round-fixes/): never
from the answer. The answers before are built here from the approvals of session 47, which stay on record.

The reach of a sentence is its own question. 6500.56 and 6500.53 both have a quote of section 4.1, footnote 1 lists only one of
them, and no similar wording may bring the sentences of section 2.3 to the other. CI sees the recorded passages and page lines,
not the originals: scripts/oracle.py of that folder reads them.
"""

from __future__ import annotations

import collections
import copy
import functools
import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_answer as ea
import evidence_coverage
import evidence_fixtures
import evidence_order
import test_all_changed_positions as recorded_all
from test_agent_route import Provider, reply

recorded, api = recorded_all.recorded, recorded_all.api  # the fixtures of the API over the same inputs
INPUTS, FIRST, SECOND = recorded_all.INPUTS, recorded_all.FIRST, recorded_all.SECOND  # SECOND is the file in effect
EVIDENCE = evidence_fixtures.CHANGED_APPROVALS.parents[1]
FOLDER = EVIDENCE / "2026-12-25-second-round-fixes"
SHEET, SAID, WANTED, NOT_ASKED = (
    json.loads((FOLDER / f"{n}.json").read_text(encoding="utf-8")) for n in ("fragen-48b", "antworten-48b", "erwartet-48b", "not-asked"))
SESSION_47 = json.loads((EVIDENCE / "2026-12-25-short-answers" / "approvals.json").read_text(encoding="utf-8"))
QUESTIONS = {q["id"]: q for q in SHEET["questions"]}
CHOICE = {q: a["wahl"] for q, a in SAID["answers"].items()}
SENTENCES = {q: a for q, a in QUESTIONS.items() if a["satz"]}
AT_THE_ORDER_FEE = {"Q10", "Q11", "Q13", "Q14"}  # approved at 4700.00 on 23 December, and they stay so
# the positions of his ten answers «not complete»
TEN_FOUND = ["6206.56", "6217.60", "6279.56", "6299.61", "6500.56", "6284.60", "6230.56", "6287.56", "6299.56", "6299.62"]
ANALYSES = QUESTIONS["Q16"]["positionen"]
FINDINGS, VARIANTS = (QUESTIONS[q]["karten"][0]["z"][0]["teile"][0]["t"] for q in ("Q1", "Q2"))


def footnote() -> list[str]:
    """The numbers the recorded footnote 1 of page 4 prints."""
    (note,) = [r for pid, r in INPUTS["records"].items() if pid.endswith("/p4/s2.3/fn1")]
    return re.findall(r"\d{4}\.\d{2}", note["text"])


def printed(q: str) -> str:
    """The quote as the preview of the sheet showed it."""
    (shown,) = [" ".join(p["t"] for p in z["teile"]) for card in QUESTIONS[q]["karten"] for z in card["z"]
                if z["a"] == "zitat" and any(p["neu"] for p in z["teile"])]
    return shown


@functools.cache
def _now(position: str) -> ea.EvidenceAnswer:
    return recorded_all.answer(*position.split("+"))


@functools.cache
def _before(position: str) -> ea.EvidenceAnswer:
    return recorded_all.answer(*position.split("+"), approvals=ea.merged(FIRST, SESSION_47))


def body(answer: ea.EvidenceAnswer) -> dict:
    return answer.model_dump(mode="json", by_alias=True)


def cards(answer: ea.EvidenceAnswer) -> list[ea.CommentaryCard]:
    return recorded_all.cards(answer.positions[0])


def texts(answer: ea.EvidenceAnswer) -> list[str]:
    return [c.text for c in cards(answer)]


def spoiled(change) -> dict:
    second = copy.deepcopy(SECOND)
    change(second)
    return second


def row(second: dict, row_id: str) -> dict:
    return next(r for r in second["rows"] if r["row_id"] == row_id)


# --- the finding ------------------------------------------------------------------------------------------


@pytest.mark.parametrize("position", TEN_FOUND)
def test_the_two_sentences_he_missed_stand_in_each_of_the_ten_answers_he_named(position) -> None:
    missing = [s for s in (FINDINGS, VARIANTS) if s not in texts(_now(position))]
    assert missing == []


def not_open(second: dict, answers: dict | None = None, reasons: list[dict] = NOT_ASKED["entries"]) -> dict:
    """The new rule of the coverage check over all 174 answers."""
    answers = answers or {p: body(_now(p)) for p in INPUTS["briefs"]}
    return evidence_coverage.whole_sections(INPUTS["records"], INPUTS["briefs"], answers, [FIRST, second], reasons)


def test_each_sentence_of_a_cited_section_is_shown_or_decided_or_has_a_written_reason() -> None:
    found = not_open(SECOND)
    assert [(f["position"], f["section"], f["sentence"]) for f in found["open"]] == []
    assert (found["sentences"], sum(found["states"].values()), set(found["states"])) == (1886, 1886, {"shown", "link", "decided", "reason"})


# --- the file: his answers and nothing else -----------------------------------------------------------------


def test_the_four_files_are_the_ones_handed_over() -> None:
    sums = dict(reversed(line.split()) for line in (FOLDER / "SHA256SUMS").read_text().splitlines())
    assert len(sums) == 4 and all(hashlib.sha256((FOLDER / name).read_bytes()).hexdigest() == digest for name, digest in sums.items())
    assert SHEET["sheet"] == SAID["sheet"] == WANTED["sheet"] == SECOND["second_round"] and WANTED["answers"] == CHOICE


def test_each_answered_sentence_has_one_row_per_position_with_his_answer_and_his_remark() -> None:
    mine = [r for r in SECOND["rows"] if r["sheet"] == SHEET["sheet"]]
    status = {"ja": "approved", "nein": "nicht zeigen"}
    assert [(r["question"], *r["target"], r["status"], r["role"], r["remark"]) for r in mine] == [
        (q, p, status[CHOICE[q]], a["rolle"], SAID["answers"][q]["bemerkung"]) for q, a in SENTENCES.items() for p in a["positionen"]]
    assert collections.Counter(r["status"] for r in mine) == {"approved": 286, "nicht zeigen": 355}
    for r in mine:
        assert [s["sha256"] for s in r["segments"]][-1:] == QUESTIONS[r["question"]]["text_sha256"]
        assert (r["bridges"] == [], r.get("counted")) == ((True, False) if r["status"] == "nicht zeigen" else (False, None))
    assert (SECOND["display"]["choice"], SECOND["display"]["positions"]) == ("A", QUESTIONS["Q5"]["positionen"])
    assert SECOND["display"]["remark"] == SAID["answers"]["Q5"]["bemerkung"]
    assert sum(bool(a["bemerkung"]) for a in SAID["answers"].values()) == 15


def test_every_row_of_session_47_is_taken_over_and_only_f09_has_a_later_question() -> None:
    taken = [r for r in SECOND["rows"] if r["sheet"] != SHEET["sheet"]]
    wanted = copy.deepcopy(SESSION_47["rows"])
    for r in wanted:
        question, position = r["question"], r["target"][0]
        if question == "F09":
            r["superseded_by"] = ["Q16"]
        if question in ("F10", "F11"):
            r["needs"] = [f"Q16-{position}" if n == f"F09-{position}" else n for n in r["needs"]]
    assert taken == wanted
    assert {k: v for k, v in SECOND.items() if k not in ("rows", "second_round", "display")} == {k: v for k, v in SESSION_47.items() if k != "rows"}


def test_no_remark_of_his_reaches_the_page() -> None:
    shown = json.dumps([body(_now(p)) for p in INPUTS["briefs"]], ensure_ascii=False)
    assert [q for q, a in SAID["answers"].items() if a["bemerkung"] and a["bemerkung"][:40] in shown] == []


# --- what changed: the 144, each by exactly the cards of erwartet-48b.json --------------------------------------


@pytest.mark.parametrize("question", [*sorted(INPUTS["briefs"]), "1368.00+4700.00", "1012.00+1745.00"])
def test_an_answer_changes_by_exactly_the_expected_cards_and_their_count(question) -> None:
    before, after = body(_before(question)), body(_now(question))
    wanted = WANTED["positions"].get(question)
    if wanted is None:
        assert after == before
        return
    assert after["overview"] == before["overview"]
    (old,), (new,) = before["positions"], after["positions"]
    key = lambda e: json.dumps(e, sort_keys=True)  # noqa: E731
    was, now = [key(e) for e in old["elements"]], [key(e) for e in new["elements"]]
    added = [json.loads(e) for e in now if e not in was]
    gone = [json.loads(e) for e in was if e not in now]
    assert sorted((e["role"], e["role_heading"], e["text"], e["approval"].split(":")[1].split("-")[0]) for e in added) == sorted(
        (c["role"], c["heading"], " ".join(c["sentences"]), *c["questions"]) for c in wanted["added"])
    assert [e["text"] for e in gone] == wanted["removed"]
    assert [e for e in now if e in was] == [e for e in was if e in now]  # what stays, stays in its order
    more = len(added) - len(gone)
    counts = old["check"]["counts"]
    assert new["check"] == {**old["check"], "counts": {**counts, "found": counts["found"] + more, "shown": counts["shown"] + more}}
    for part in (before, after):
        part["positions"] = []
    assert after == before


def test_the_changed_answers_are_the_144() -> None:
    assert sorted(WANTED["positions"]) == sorted(WANTED["changed"]) and len(WANTED["changed"]) == 144
    changed = {p for p in INPUTS["briefs"] if body(_now(p)) != body(_before(p))}
    assert changed == set(WANTED["changed"]) == set(footnote()) | set(ANALYSES) | {"4707.10", "4707.20"}


# --- the reach ------------------------------------------------------------------------------------------------


def astray(second: dict, inputs: dict = INPUTS, positions: tuple[str, ...] = ("6500.53", "6500.56", "6203.56")) -> list[str]:
    """Where the file or the answers to these positions differ from footnote 1 and from what he answered."""
    listed, out = set(footnote()), []
    for q in ("Q1", "Q2", "Q3", "Q4"):
        reach = {r["target"][0] for r in second["rows"] if r["question"] == q}
        out += [f"{q} has a row at {p}" for p in reach - listed] + [f"{q} has no row at {p}" for p in listed - reach]
    for position in positions:
        built = recorded_all.answer(position, approvals=ea.merged(FIRST, second), inputs=inputs)
        whole = built.model_dump_json()
        for q, asked in SENTENCES.items():
            text, stands = printed(q), printed(q) in texts(built)
            wanted = CHOICE[q] == "ja" and position in asked["positionen"] or position == "4700.00" and q in AT_THE_ORDER_FEE
            if stands != wanted:
                out.append(f"{q} {'stands' if stands else 'is missing'} at {position}")
            if CHOICE[q] == "nein" and position in asked["positionen"] and json.dumps(text, ensure_ascii=False)[1:-1] in whole:
                out.append(f"{q}, which he refused, is quoted at {position}")
        if any(e.kind == "notice" and e.code == "approval_void" for e in built.positions[0].elements):
            out.append(f"an approval at {position} no longer holds")
    return out


def test_the_sentences_of_section_2_3_reach_the_positions_of_footnote_1_and_no_other() -> None:
    assert (len(footnote()), len(set(footnote()))) == (132, 132)
    shown = {s: {p for p in INPUTS["briefs"] if s in texts(_now(p))} for s in (FINDINGS, VARIANTS)}
    assert shown[FINDINGS] == shown[VARIANTS] == set(footnote()) == set(QUESTIONS["Q1"]["positionen"])
    assert astray(SECOND, positions=tuple(sorted(INPUTS["briefs"]))) == []


def test_6500_56_shows_both_sentences_and_6500_53_none_and_both_keep_their_quote_of_section_4_1() -> None:
    of = {p: [(c.segments[0].section, c.text) for c in cards(_now(p))] for p in ("6500.56", "6500.53")}
    assert "6500.56" in footnote() and "6500.53" not in footnote()
    assert {s for s, _ in of["6500.56"]} == {"2.3", "4.1"} and {s for s, _ in of["6500.53"]} == {"4.1"}
    assert [t for _, t in of["6500.56"] if t in (FINDINGS, VARIANTS)] == [FINDINGS, VARIANTS]
    assert "Datenspeicherung" not in _now("6500.53").model_dump_json() and "Einsicht in die Befunde" not in _now("6500.53").model_dump_json()
    quotes = [t for s, t in of["6500.53"] if s == "4.1"]
    assert quotes == [t for s, t in of["6500.56"] if s == "4.1"] and "steht unter Punkt 4 der Limitationen" in quotes[0]


def test_a_position_added_to_the_set_and_one_left_out_are_noticed() -> None:
    def added(second: dict) -> None:
        for q in ("Q1", "Q2"):
            other = copy.deepcopy(row(second, f"{q}-6500.56"))
            own = row(second, "F15-6500.53")
            other |= {"row_id": f"{q}-6500.53", "target": ["6500.53"], "changes": own["changes"], "bound": own["bound"]}
            other["bridges"][0]["position"] = "6500.53"
            second["rows"].append(other)

    forged = spoiled(added)
    assert {"Q1 has a row at 6500.53", "Q2 has a row at 6500.53"} <= set(astray(forged))
    built = recorded_all.answer("6500.53", approvals=ea.merged(FIRST, forged))
    assert FINDINGS not in built.model_dump_json() and "approval_void" in recorded_all.codes(built.positions[0])  # the footnote does not list it
    assert astray(spoiled(lambda s: s["rows"].remove(row(s, "Q2-6203.56")))) == ["Q2 has no row at 6203.56", "Q2 is missing at 6203.56"]


@pytest.mark.parametrize("q,word,other", [("Q1", "Wunsch", "Antrag"), ("Q2", "präzisiert", "gelockert")])
def test_one_changed_word_of_a_sentence_takes_it_away(q, word, other) -> None:
    where = QUESTIONS[q]["segmente"][0]["passage_id"]

    def reworded(inputs: dict) -> None:
        assert word in inputs["records"][where]["text"]
        inputs["records"][where]["text"] = inputs["records"][where]["text"].replace(word, other)

    found = astray(SECOND, recorded_all.changed_inputs(reworded), ("6203.56",))
    assert f"{q} is missing at 6203.56" in found and "an approval at 6203.56 no longer holds" in found


@pytest.mark.parametrize("q", [q for q in SENTENCES if CHOICE[q] == "nein"])
def test_a_sentence_he_refused_is_noticed_where_it_is_shown_and_its_row_cannot_show_it(q) -> None:
    position = SENTENCES[q]["positionen"][-1]
    assert astray(SECOND, positions=(position,)) == []
    turned = spoiled(lambda s: row(s, f"{q}-{position}").update(status="approved"))
    assert printed(q) not in texts(recorded_all.answer(position, approvals=ea.merged(FIRST, turned)))  # it states no link
    if q in ("Q3", "Q4"):  # and with the link of its neighbour
        linked = spoiled(lambda s: row(s, f"{q}-{position}").update(status="approved", bridges=row(s, f"Q1-{position}")["bridges"]))
        assert f"{q} stands at {position}" in astray(linked, positions=(position,))


# --- how they stand -------------------------------------------------------------------------------------------


def test_the_five_descriptions_stand_in_the_order_of_the_original_each_with_its_own_source() -> None:
    sentences = evidence_coverage._by_section(INPUTS["records"])["2.3"]
    order = [(sentences[n - 1].passage, sentences[n - 1].start) for n in (3, 5, 6, 7, 8)]
    for position in footnote():
        own = [c for c in cards(_now(position)) if c.role == "beschreibung" and c.segments[0].section == "2.3"]
        assert [(s.passage_id, s.start) for c in own for s in c.segments] == order, position
        assert [[(s.page, s.find) for s in c.sources] for c in own] == [[(4, [sentences[n - 1].text.strip()])] for n in (3, 5, 6, 7, 8)]
        assert {b.kind for c in own for b in c.bridges} == {"f"}


def test_the_footnote_stands_with_its_sentence_and_both_reasons_beside_it() -> None:
    for position in ANALYSES:
        built = _now(position)
        ids = [c.approval.split(":")[1] for c in cards(built)]
        at = ids.index(f"Q16-{position}")
        assert ids[at : at + 3] == [f"{q}-{position}" for q in ("Q16", "F10", "F11")] and f"F09-{position}" not in ids
        quote = cards(built)[at]
        assert quote.text == printed("Q16") and [s.passage_id.rsplit("/", 1)[1] for s in quote.segments] == ["2", "fn3"]
        assert [(s.page, s.find[0][:9]) for s in quote.sources] == [(5, "Von 2019 "), (5, "2019 wird")]
        assert "approval_void" not in recorded_all.codes(built.positions[0])


@pytest.mark.parametrize("q", ["Q16", "F10", "F11"])
def test_the_three_reasons_stand_together_or_not_at_all_and_the_old_quote_never_comes_back(q) -> None:
    broken = recorded_all.answer("1718.10", approvals=ea.merged(FIRST, spoiled(lambda s: row(s, f"{q}-1718.10").update(text_sha256="0" * 64))))
    ids = [c.approval.split(":")[1] for c in cards(broken)]
    assert not {"Q16-1718.10", "F09-1718.10", "F10-1718.10", "F11-1718.10"} & set(ids) and "Q13-1718.10" in ids
    assert "approval_void" in recorded_all.codes(broken.positions[0])


def test_what_follows_stands_at_the_twelve_and_unchanged_at_the_order_fee() -> None:
    text = printed("Q13")
    assert {p for p in INPUTS["briefs"] if text in texts(_now(p))} == {*QUESTIONS["Q13"]["positionen"], "4700.00"}
    for position in QUESTIONS["Q13"]["positionen"]:
        (card,) = [c for c in cards(_now(position)) if c.text == text]
        (date,) = [c for c in cards(_now(position)) if c.role == "inkrafttreten"]
        assert (card.role, card.bridges) == ("folge", date.bridges)


def test_no_refusal_of_this_sheet_stands_in_the_count_of_the_page() -> None:
    """The 30 answers that gain no sentence stay as they are, 1779.00 with its four refusals among them."""
    for position, more in (("1779.00", 4), ("6500.53", 1), ("6107.35", 1), ("6203.56", 2), ("1718.10", 5)):
        refused = [r for r in SECOND["rows"] if r["target"] == [position] and r["sheet"] == SHEET["sheet"] and r["status"] == "nicht zeigen"]
        counts = _now(position).positions[0].check.counts
        assert len(refused) == more and (counts.not_shown, counts.found) == (0, counts.shown)
    # only a refusal can be left out of it: an approved row that no longer holds is counted, whatever it says
    broken = spoiled(lambda s: row(s, "Q1-6203.56").update(counted=False, text_sha256="0" * 64))
    assert recorded_all.answer("6203.56", approvals=ea.merged(FIRST, broken)).positions[0].check.counts.void == 1


def test_the_model_may_order_the_five_descriptions_and_never_the_three_reasons(recorded, monkeypatch, tmp_path) -> None:
    import analyst_api  # noqa: PLC0415

    for position, status in (("6500.56", "ordered"), ("1374.00", "nothing_to_order")):
        first = recorded_all.ask(recorded, position)
        offered = evidence_order.groups(ea.EvidenceAnswer.model_validate(first))
        made = reply([{"type": "text", "text": json.dumps({"groups": [{"group": g["group"], "order": g["ids"][::-1]} for g in offered]})}], "end_turn")
        monkeypatch.setattr(analyst_api, "_provider", Provider(made).configured(tmp_path / position))
        ordered = recorded.post(f"/api/v1/evidence-answers/{first['answer_id']}/order").json()
        assert ordered["status"] == status
        assert sorted(texts(ea.EvidenceAnswer.model_validate(ordered["answer"]))) == sorted(texts(_now(position)))


# --- the coverage of whole sections -----------------------------------------------------------------------------


def open_at(found: dict) -> set[tuple[str, str]]:
    return {(f["section"], f["sentence"]) for f in found["open"]}


def test_the_rule_reports_what_was_missing_after_session_47() -> None:
    """Only the sentences of the sheet: everything else was shown, decided, or has a written reason."""
    answers = {p: body(_before(p)) for p in INPUTS["briefs"]}
    found = not_open(SESSION_47, answers)
    wanted = {(s.split("/")[0], s.split("/")[1], p) for q in SENTENCES.values() for s in q["satz_im_kommentar"] for p in q["positionen"]}
    assert {(f["section"], f["sentence"], f["position"]) for f in found["open"]} == wanted and len(wanted) == 286 + 355
    # and with no written reason at all, those as well that nobody was asked about
    bare = open_at(not_open(SESSION_47, answers, []))
    assert bare - open_at(found) >= {("2.1", "S13"), ("2.4", "S7"), ("2.5", "S21"), ("4.1", "S7"), ("2.4", "fn2"), ("2.5", "fn4")}


@pytest.mark.parametrize("row_id,sentence", [
    ("Q3-6500.56", ("2.3", "S1")), ("Q6-1779.00", ("2.1", "S1")), ("Q17-6500.53", ("4.1", "S1")), ("Q15-1718.10", ("2.4", "S8")), ("Q12-4707.10", ("2.4", "S14")),
])
def test_one_decided_row_taken_away_leaves_its_sentence_open(row_id, sentence) -> None:
    without = spoiled(lambda s: s["rows"].remove(row(s, row_id)))
    found = not_open(without)
    assert [(f["section"], f["sentence"], f["position"]) for f in found["open"]] == [(*sentence, row_id.split("-")[1])]
    for change in ({"status": "undecided"}, {"superseded_by": ["Q99"]}, {"target": ["6203.60"]}):  # nor does any of these decide it
        assert open_at(not_open(spoiled(lambda s, c=change: row(s, row_id).update(c)))) == {sentence}


def test_a_card_taken_away_or_shortened_leaves_its_sentence_open() -> None:
    answers = {p: body(_now(p)) for p in INPUTS["briefs"]}
    for position, q, sentences in (("6500.56", "Q2", {("2.3", "S7")}), ("1374.00", "Q16", {("2.4", "S11"), ("2.4", "fn3")}), ("4707.10", "Q13", {("2.4", "S15")})):
        one = copy.deepcopy(answers[position])
        elements = one["positions"][0]["elements"]
        card = next(e for e in elements if f":{q}-" in e.get("approval", ""))
        elements.remove(card)
        assert open_at(not_open(SECOND, {**answers, position: one})) == sentences
        elements.append({**card, "segments": [{**s, "end": s["end"] - 9} for s in card["segments"]]})  # a part of the sentence is not the sentence
        assert open_at(not_open(SECOND, {**answers, position: one})) == sentences
        elements[-1] = {**card, "text": card["text"].replace(" ", " nicht ")}  # nor are other words at its place
        assert open_at(not_open(SECOND, {**answers, position: one})) == sentences


def test_a_sentence_is_decided_by_its_place_and_never_by_its_words() -> None:
    """«Diese Änderungen treten per 1. Juli 2026 in Kraft.» stands on page 4 in sections 2.2 and 2.3."""
    answers = {p: body(_now(p)) for p in INPUTS["briefs"]}
    elements = answers["6500.56"]["positions"][0]["elements"]
    (date,) = [e for e in elements if e.get("role") == "inkrafttreten" and e["segments"][0]["section"] == "2.3"]
    elements.remove(date)
    assert [(f["section"], f["sentence"], f["position"]) for f in not_open(SECOND, answers)["open"]] == [("2.3", "S9", "6500.56")]
    (other,) = [s for r in SECOND["rows"] if r["row_id"] == "F18-1013.00" for s in r["segments"]]
    assert other["sha256"] == date["segments"][0]["sha256"] and other["passage_id"] != date["segments"][0]["passage_id"]

    def elsewhere(second: dict) -> None:
        second["rows"].append({**row(second, "Q3-6500.56"), "row_id": "X", "segments": [other], "text_sha256": other["sha256"]})
    assert open_at(not_open(spoiled(elsewhere), answers)) == {("2.3", "S9")}
    elements.append({**date, "segments": [other]})  # the same words, quoted from section 2.2
    assert ("2.3", "S9") in open_at(not_open(SECOND, answers))


def answers_without(position: str, *row_ids: str) -> dict:
    """All answers, one of them without these cards."""
    one = copy.deepcopy(body(_now(position)))
    (block,) = one["positions"]
    kept = [e for e in block["elements"] if e.get("approval", ":").split(":")[1] not in row_ids]
    assert len(kept) == len(block["elements"]) - len(row_ids)
    block["elements"] = kept
    return {**{p: body(_now(p)) for p in INPUTS["briefs"]}, position: one}


def test_a_written_reason_never_stands_in_for_an_approved_sentence_that_is_gone() -> None:
    """The review of 25 December: one entry gives its reason for all bullets of section 4.1 at all their positions, also where
    one of them is approved."""
    assert any("6500.53" in e["positions"] and (e["section"], e["sentence"]) == ("4.1", "S6") for e in NOT_ASKED["entries"])
    found = not_open(SECOND, answers_without("6500.53", "F16-6500.53"))
    assert [(f["section"], f["sentence"], f["position"]) for f in found["open"]] == [("4.1", "S6", "6500.53")]
    both = spoiled(lambda s: s["rows"].append({**row(s, "Q17-6500.53"), "row_id": "X", "segments": row(s, "F16-6500.53")["segments"]}))
    assert open_at(not_open(both, answers_without("6500.53", "F16-6500.53"))) == {("4.1", "S6")}  # nor does a refusal beside the approval


def test_only_a_row_of_the_first_sheet_is_found_by_its_hash() -> None:
    """The review of 25 December: a later row always has its places. Without them it is about no sentence."""
    assert open_at(not_open(spoiled(lambda s: row(s, "Q3-6500.56").pop("segments")))) == {("2.3", "S1")}
    (date,) = [r for r in SECOND["rows"] if r["row_id"] == "F20-6500.56"]

    def by_words(second: dict) -> None:
        second["rows"].append({**{k: v for k, v in row(second, "Q3-6500.56").items() if k != "segments"}, "row_id": "X", "text_sha256": date["text_sha256"]})
        row(second, "F20-6500.56")["status"] = "undecided"
    assert open_at(not_open(spoiled(by_words), answers_without("6500.56", "F20-6500.56"))) == {("2.3", "S9")}


def test_an_answer_that_is_missing_altogether_is_a_finding_at_each_of_the_174() -> None:
    """The review of 25 December: the commentary names 15 of them nowhere by number, 6107.35 among them."""
    answers = {p: body(_now(p)) for p in INPUTS["briefs"]}
    for position in INPUTS["briefs"]:
        found = not_open(SECOND, {p: a for p, a in answers.items() if p != position})
        assert [(f["position"], f["kind"]) for f in found["open"]] == [(position, "no answer")]


def test_a_section_that_only_the_top_of_an_answer_cites_is_walked_through_as_well() -> None:
    """The review of 25 December: a correction at the top names its place in section 4.1, also without its two cards below."""
    found = not_open(SECOND, answers_without("6206.56", "N3-grund-6206.56", "N3-datum-6206.56"))
    assert open_at(found) == {("4.1", "S2"), ("4.1", "S7")} and {f["position"] for f in found["open"]} == {"6206.56"}
    # where a place is cited, its printing tells the section: the date stands twice on page 4
    for position in INPUTS["briefs"]:
        answer = body(_now(position))
        own = {s["section"] for e in answer["positions"][0]["elements"] if e["kind"] == "commentary" for s in e["segments"]}
        assert evidence_coverage._cited(answer, INPUTS["records"]) == own, position


def test_a_reason_counts_only_with_words_for_its_positions_and_at_its_place() -> None:
    entries = NOT_ASKED["entries"]
    at = next(i for i, e in enumerate(entries) if (e["section"], e["sentence"]) == ("2.5", "S21"))
    for change in ({"reason": " "}, {"positions": ["1368.00"]}, {"segments": [{**entries[at]["segments"][0], "sha256": "0" * 64}]}):
        assert open_at(not_open(SECOND, reasons=[*entries[:at], {**entries[at], **change}, *entries[at + 1 :]])) == {("2.5", "S21")}


def test_the_list_of_reasons_is_the_one_handed_over_and_names_what_this_session_added() -> None:
    taken = [(e["section"], e["sentence"], tuple(e["positions"]), e["reason"]) for e in NOT_ASKED["entries"] if e["from"] == "fragen-48b.json"]
    assert taken == [(n["ziffer"], s, tuple(n["positionen"]), n["grund"]) for n in SHEET["nicht_vorgelegt"] for s in n["saetze"]]
    added = [e for e in NOT_ASKED["entries"] if e["from"] != "fragen-48b.json"]
    assert [(e["section"], e["sentence"], e["from"]) for e in added] == [("2.4", "fn2", "this session"), ("2.5", "fn4", "this session")]
    for e in added:  # each is an address of the BAG and no sentence
        (s,) = e["segments"]
        assert "www.bag.admin.ch" in INPUTS["records"][s["passage_id"]]["text"] and ".../" not in s["passage_id"]


def test_44_sentences_were_on_no_sheet_after_session_47_and_not_49() -> None:
    """Five he refused on 23 December are rows without segments: they are found by their hash in the section their position quotes."""
    found = evidence_coverage.unasked(INPUTS["records"], [FIRST, SESSION_47])
    assert {k: len(v) for k, v in found.items()} == {"1": 5, "2.1": 4, "2.3": 4, "2.6": 4, "3.1": 22, "4.1": 1, "4.2": 4}
    assert sum(map(len, found.values())) == 44
    bare = [r for r in FIRST["rows"] if not r.get("segments")]
    assert len(bare) == 16 and {"Z40", "Z43", "Z44", "Z45", "Z47"} <= {r["row_id"] for r in bare}
    sentences, rows = evidence_coverage._by_section(INPUTS["records"]), [*FIRST["rows"], *SESSION_47["rows"]]
    spans = {r["row_id"]: evidence_coverage._spans(r, rows, sentences, INPUTS["records"]) for r in bare}
    state = {r["row_id"]: r for r in json.loads((EVIDENCE / "2026-12-20-evidence-answer" / "sheet-state.json").read_text(encoding="utf-8"))["rows"]}
    for row_id, found_at in spans.items():  # the places the sheet of that day had, which the approvals file leaves out
        words = [INPUTS["records"][p]["text"][a:b] for p, a, b in found_at]
        assert re.sub(r"[\s•]", "", "".join(words)) == re.sub(r"[\s•]", "", state[row_id]["text"]), row_id
        assert {p for p, *_ in found_at} == {s["passage_id"] for s in state[row_id]["segments"]}, row_id
    # the date of section 4.2 has the words of Z16, which was asked about section 2.5: it was on no sheet
    assert "Diese Änderung tritt per 1. Juli 2026 in Kraft." in found["4.2"]
    # after sheet 48b only the sections remain that no answer cites
    assert set(evidence_coverage.unasked(INPUTS["records"], [FIRST, SECOND])) == {"1", "2.6", "3.1", "4.2"}


def test_the_check_exits_1_on_an_open_sentence_and_0_without_one(tmp_path, capsys) -> None:
    listed = {"groups": [{"positions": [{"code": p} for p in INPUTS["briefs"]]}]}
    files = {"answers": {"questions": listed, "answers": {p: body(_now(p)) for p in INPUTS["briefs"]}}, "passages": {"records": INPUTS["records"]},
             "first": FIRST, "second": SECOND, "short": spoiled(lambda s: s["rows"].remove(row(s, "Q4-6500.56"))), "reasons": NOT_ASKED}
    for name, content in files.items():
        (tmp_path / f"{name}.json").write_text(json.dumps(content), encoding="utf-8")
    argv = lambda *names: [str(tmp_path / f"{n}.json") for n in names]  # noqa: E731
    assert evidence_coverage.main([*argv("answers", "passages", "first", "second"), "--reasons", *argv("reasons")]) == 0
    assert evidence_coverage.main([*argv("answers", "passages", "first", "short"), "--reasons", *argv("reasons")]) == 1
    assert evidence_coverage.main(argv("answers", "passages", "first", "second")) == 1
    capsys.readouterr()
