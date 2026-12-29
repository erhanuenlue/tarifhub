"""Offline tests for answer_gate: which statements of an answer the API may show (#182, part C).

Judges are stand-ins with fixed verdicts; no call leaves the process. Positions are the console
fixture's real briefs, passages verbatim commentary text (test_number_guard, test_product_evidence).
"""

from __future__ import annotations

import json
import sys
from dataclasses import replace
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import answer_gate
import claim_verifier as cv
import decision_export
import passage_replay
import product_evidence as pe
import second_check
from test_brief_confirmation import ANCHORS, JAN, JUL, RUN2_CLAIM_1, SCREENING, TAXE, _check
from test_number_guard import SAVINGS
from test_product_evidence import RECORDS as COMMENTARY
from test_product_evidence import S25_5

S24_3 = SAVINGS["passage_id"]
RECORDS = {S25_5: {"context": "", **COMMENTARY[S25_5]}, S24_3: SAVINGS}
SUPPLIED = (S25_5, S24_3)
SAYS = {"supports": 1.0, "contradicts": 0.0, "says_nothing": 0.0}


class Judge:
    """A stand-in judge: ``says`` gives (relation, probability) by statement key, else supports
    with 1.00; a relation of None is a failed call."""

    def __init__(self, name: str, says: dict | None = None, threshold: float = 0.9) -> None:
        self.name, self.model, self.threshold, self.timeout_s = name, f"stub/{name}", threshold, 5.0
        self.says, self.seen = says or {}, []

    def judge(self, items, texts):
        """One reading per statement and group."""
        self.seen += [i.key for i in items]
        readings = {}
        for i in items:
            relation, p = self.says.get(i.key, ("supports", 1.0))
            spread = relation and {
                r: p if r == relation else round((1 - p) / 2, 6) for r in cv.RELATIONS
            }
            readings[i.key] = [
                cv.Reading(g, spread, None if relation else "timeout") for g in i.groups
            ]
        failed = int(bool(items) and all(self.says.get(i.key, (1,))[0] is None for i in items))
        return cv.JudgeRun(self.name, self.model, readings, 0.1, 0.001, calls=1, failed=failed)


def judges(luna: dict | None = None, astra: dict | None = None) -> list[Judge]:
    return [Judge("luna", luna), Judge("astra", astra)]


def claim(text: str, *citations: str) -> dict:
    return {"text": text, "citations": list(citations)}


def gate(  # noqa: PLR0913 - one answer and what a test changes about it
    claims, missing=(), by=None, positions=(TAXE, SCREENING), off=None, last=answer_gate.RECORDED
):
    """The gate without its second check, which test_second_check.py holds."""
    return answer_gate.gate(
        {"status": "answered", "claims": list(claims), "missing_evidence": list(missing)},
        positions=list(positions),
        records=RECORDS,
        supplied=SUPPLIED,
        excerpts={},
        anchors=ANCHORS,
        editions=[JUL],
        earlier=JAN,
        judges=judges() if by is None else by,
        off_reason=off,
        second=second_check.BASELINE,
        last=last,
    )


def released(gated) -> dict:
    return {c["name"]: c["confirmed_by"] for c in gated.answer["claims"]}


def refused(gated) -> dict:
    return {n["name"]: (n["mark"], n["cause"]) for n in gated.verification["not_released"]}


# --- acceptance check 1: the core fact of live run 2 ---------------------------------------------

LUNA_UNSURE = {"claims:0": ("says_nothing", 0.82)}


def test_the_judges_alone_leave_the_true_core_fact_unconfirmed():
    answer = {"claims": [claim(RUN2_CLAIM_1, S25_5)], "missing_evidence": []}
    code = pe.verify(answer, [TAXE], RECORDS, SUPPLIED, earlier=JAN)
    luna = Judge("luna", {"claims:0": ("says_nothing", 0.6)})

    checked = cv.check(
        answer, code, records=RECORDS, supplied=SUPPLIED, judges=[luna, Judge("astra")]
    )

    assert [u["cause"] for u in checked["unconfirmed"]] == ["judges_disagree"]


def test_the_code_releases_the_core_fact_with_the_amendment_s_page_25():
    gated = gate([claim(RUN2_CLAIM_1, S25_5)], by=judges(luna=LUNA_UNSURE), positions=[TAXE])

    (shown,) = gated.answer["claims"]
    assert (shown["index"], shown["name"], shown["text"]) == (0, "Aussage 1", RUN2_CLAIM_1)
    assert (shown["mark"], shown["confirmed_by"]) == ("confirmed", "brief")
    assert [(a["page"], a["claim"]) for a in shown["anchors"]] == [(25, "official_amendment")]
    assert shown["anchors"][0]["document_sha256"].startswith("ea19b151")
    assert gated.verification["summary"] == "1 von 1 Aussagen des Modells geprüft und übernommen"


def test_a_code_confirmed_claim_needs_no_citation_and_any_other_uncited_claim_is_withheld():
    gated = gate(
        [claim(RUN2_CLAIM_1), claim("Es sollen jährlich CHF 85 Millionen eingespart werden.")]
    )

    assert released(gated) == {"Aussage 1": "brief"}
    assert refused(gated) == {"Aussage 2": ("withheld", "uncited")}


def test_a_judge_that_contradicts_a_code_confirmed_claim_withholds_it():
    gated = gate([claim(RUN2_CLAIM_1, S25_5)], by=judges(luna={"claims:0": ("contradicts", 0.95)}))

    assert released(gated) == {}
    assert refused(gated) == {"Aussage 1": ("withheld", "code_judge_disagree")}


def test_a_conflict_with_the_amendment_leaves_the_claim_to_the_judges():
    disputed = _check(TAXE, "official_amendment", status="conflict")

    gated = gate(
        [claim(RUN2_CLAIM_1, S25_5)], by=judges(luna=LUNA_UNSURE), positions=[disputed]
    )

    assert refused(gated) == {"Aussage 1": ("unconfirmed", "judges_disagree")}


# --- the source place of a shown statement (issue #194) ------------------------------------------

CORE = "Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP."  # the sentence the facts give the model
SILENT = {"claims:0": ("says_nothing", 0.95)}


def test_a_passage_without_the_statement_s_numbers_is_no_source_beside_a_code_confirmed_one():
    """The passage on the yearly savings prints no step: both judges say so, the code confirms."""
    gated = gate([claim(CORE, S24_3)], by=judges(luna=SILENT, astra=SILENT))

    (shown,) = gated.answer["claims"]
    assert (shown["text"], shown["confirmed_by"]) == (CORE, "brief")
    assert shown["citations"] == []
    assert [a["page"] for a in shown["anchors"]] == [25]
    (row,) = gated.protocol["gate"]["statements"]
    assert row["dropped_citations"] == [
        {
            "passage_id": S24_3,
            "numbers": ["4700.00", "21.6", "16.6"],
            "reason": "Die Passage nennt nicht jede Zahl der Aussage: 4700.00 · 21.6 · 16.6",
        }
    ]
    assert gated.protocol["answer"]["claims"][0]["citations"] == [S24_3]  # as the model gave it


def test_each_citation_beside_a_code_confirmed_statement_is_read_alone():
    gated = gate([claim(CORE, S24_3, S25_5)])

    (shown,) = gated.answer["claims"]
    assert shown["citations"] == [S25_5]  # prints the position and its step itself
    (row,) = gated.protocol["gate"]["statements"]
    assert [d["passage_id"] for d in row["dropped_citations"]] == [S24_3]


# --- the edition a code-confirmed statement names (F07 of the review of 352d7ce) -------------------

SOURCED = (
    "Laut Kommentar der Ausgabe 2026-07-01 wird der Tarif der Auftragstaxe (Position 4700.00) "
    "um 5 TP gesenkt, von 21.6 TP auf 16.6 TP."
)
NOTED = "Die Auftragstaxe (Position 4700.00) wird von 21.6 TP auf 16.6 TP reduziert (Ausgabe 2026-07-01)."


@pytest.mark.parametrize("text", [SOURCED, NOTED], ids=["SOURCE", "EDITION"])
def test_the_edition_a_confirmed_statement_names_is_printed_by_a_passage_of_that_edition(text):
    """The passage does not print «2026-07-01»; its record is of that edition, and the code
    confirmed the statement with that edition: its commentary citation is shown beside page 25."""
    assert "2026-07-01" not in RECORDS[S25_5]["text"] and RECORDS[S25_5]["edition"] == JUL
    gated = gate([claim(text, S25_5)])

    (shown,) = gated.answer["claims"]
    assert (shown["confirmed_by"], shown["citations"]) == ("brief", [S25_5])
    assert [(a["claim"], a["page"]) for a in shown["anchors"]] == [("official_amendment", 25)]
    (row,) = gated.protocol["gate"]["statements"]
    assert row["dropped_citations"] == []


def test_the_plain_statement_keeps_its_citation_too():
    """The control: no edition named, the same citation beside the same amendment page."""
    (shown,) = gate([claim(CORE, S25_5)]).answer["claims"]
    assert (shown["citations"], [a["page"] for a in shown["anchors"]]) == ([S25_5], [25])


def test_the_named_edition_is_printed_by_no_passage_of_another_edition(monkeypatch):
    """Metadata counts only for the passage of the edition the statement names."""
    other = "2026-01-01/p6/s2.5/5"
    monkeypatch.setitem(RECORDS, other, {**RECORDS[S25_5], "passage_id": other, "edition": JAN})
    monkeypatch.setattr(sys.modules[__name__], "SUPPLIED", (*SUPPLIED, other))

    gated = gate([claim(SOURCED, other, S25_5)])

    (shown,) = gated.answer["claims"]
    assert shown["citations"] == [S25_5]
    (row,) = gated.protocol["gate"]["statements"]
    assert [d["passage_id"] for d in row["dropped_citations"]] == [other]


def test_every_other_number_of_the_statement_must_still_be_printed():
    """Only the edition's date counts as printed: the savings passage prints no step."""
    gated = gate([claim(SOURCED, S24_3)], by=judges(luna=SILENT, astra=SILENT))

    (shown,) = gated.answer["claims"]
    assert (shown["confirmed_by"], shown["citations"]) == ("brief", [])
    assert [a["page"] for a in shown["anchors"]] == [25]
    (row,) = gated.protocol["gate"]["statements"]
    ((dropped,),) = [row["dropped_citations"]]
    assert dropped["passage_id"] == S24_3
    assert "2026-07-01" not in dropped["numbers"] and "21.6" in dropped["numbers"]


def test_another_edition_named_in_the_statement_is_still_refused_by_the_code():
    """«Ausgabe 2026-01-01» does not change 4700.00: the code does not confirm it, and nothing is
    shown beside an amendment row."""
    text = SOURCED.replace("2026-07-01", "2026-01-01")
    gated = gate([claim(text, S25_5)])

    (row,) = gated.protocol["gate"]["statements"]
    assert row["brief"]["confirmed"] is False
    assert row["confirmed_by"] != "brief" and row["dropped_citations"] == []
    assert all(not c["anchors"] for c in gated.answer["claims"])


NOT_SUPPLIED, NO_RECORD = "2026-07-01/p5/s2.4/2", "2026-07-01/p9/s9.9/9"
PLAIN = "Die Laboratorien tragen die Massnahme mit."  # no number: only the judges could hold it


@pytest.mark.parametrize(
    "cited",
    [(NOT_SUPPLIED,), (NO_RECORD,), (S24_3, NOT_SUPPLIED), (S24_3, NO_RECORD)],
    ids=["not supplied", "no record", "one of two not supplied", "one of two without a record"],
)
def test_what_every_judge_supports_is_withheld_without_a_checkable_place(cited, monkeypatch):
    """Built at the gate: the agent refuses such an answer before it gets here."""
    monkeypatch.setitem(RECORDS, NOT_SUPPLIED, {**SAVINGS, "passage_id": NOT_SUPPLIED})

    gated = gate([claim(PLAIN, *cited), claim(PLAIN, S24_3)])

    assert released(gated) == {"Aussage 2": "judges"}
    (row,) = gated.verification["not_released"]
    assert (row["mark"], row["cause"]) == ("withheld", "no_checked_place")
    assert row["reason"] == "Die Prüfung konnte für die Aussage keinen prüfbaren Quellenort feststellen"


def test_no_place_at_all_is_the_reason_without_a_judge_too(monkeypatch):
    monkeypatch.setitem(RECORDS, NOT_SUPPLIED, {**SAVINGS, "passage_id": NOT_SUPPLIED})

    gated = gate([claim(PLAIN, NOT_SUPPLIED), claim(PLAIN, S24_3)], by=[], off="no judge key set")

    assert refused(gated) == {
        "Aussage 1": ("withheld", "no_checked_place"),
        "Aussage 2": ("unchecked", "no_key"),
    }


def test_a_supplied_passage_without_a_record_is_no_place(monkeypatch):
    """It is withheld, and the statement beside it is read as before."""
    assert S24_3 in SUPPLIED
    monkeypatch.delitem(RECORDS, S24_3)

    gated = gate([claim(PLAIN, S24_3), claim(CORE, S25_5)])

    assert released(gated) == {"Aussage 2": "brief"}
    assert refused(gated) == {"Aussage 1": ("withheld", "no_checked_place")}


def test_a_code_confirmed_statement_stays_released_without_the_passage_that_was_not_supplied():
    gated = gate([claim(CORE, NO_RECORD, S25_5)])

    (shown,) = gated.answer["claims"]
    assert (shown["confirmed_by"], shown["citations"]) == ("brief", [S25_5])
    (row,) = gated.protocol["gate"]["statements"]
    assert row["dropped_citations"] == [
        {
            "passage_id": NO_RECORD,
            "numbers": [],
            "reason": "Die Passage lag dem Modell nicht vor",
        }
    ]


@pytest.mark.parametrize("lost", ["document_sha256", "edition", "page", "claim", "every place"])
def test_the_gate_itself_shows_no_code_confirmed_statement_without_a_whole_amendment_place(
    lost, monkeypatch
):
    """``brief_confirmation`` refuses these already; the release point does not rely on it."""
    confirm = answer_gate.brief_confirmation.confirm

    def without(*args, **by):
        found = confirm(*args, **by)
        cut = [{**a, lost: None} for a in found.anchors] if lost != "every place" else []
        return replace(found, anchors=tuple(cut))

    monkeypatch.setattr(answer_gate.brief_confirmation, "confirm", without)

    gated = gate([claim(CORE, S25_5)])

    assert released(gated) == {}
    assert refused(gated) == {"Aussage 1": ("withheld", "no_checked_place")}


# --- the judges' outcome, the guard and missing evidence -----------------------------------------

SAVES = "Es sollen jährlich rund CHF 85 Millionen eingespart werden, davon 42,5 Mio. im Halbjahr."
COSTS = "Die Kosten eines Auftrags liegen bei CHF 8 bis 10."
SHARE = "Rund 20 % der Aufträge lösen Kosten aus."
UNCONFIRMED_NUMBER = "Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen"
COUNT = "Es gibt 86'000 Aufträge."


def test_a_claim_every_judge_supports_keeps_its_number_and_its_citations():
    gated = gate(
        [claim(SHARE, S24_3), claim(SAVES, S24_3), claim(COSTS, S24_3)],
        by=judges(
            luna={"claims:0": ("says_nothing", 0.95)}, astra={"claims:0": ("says_nothing", 0.95)}
        ),
    )

    assert released(gated) == {"Aussage 2": "judges", "Aussage 3": "judges"}
    assert gated.answer["claims"][0] == {
        "index": 1,
        "name": "Aussage 2",
        "text": SAVES,
        "citations": [S24_3],
        "mark": "confirmed",
        "confirmed_by": "judges",
        "judged": True,
        "anchors": [],
    }
    assert refused(gated) == {"Aussage 1": ("unconfirmed", "says_nothing")}


@pytest.mark.parametrize(
    ("true", "changed", "reason"),
    [
        (SAVES, SAVES.replace("42,5", "52,5"), "Die Zahl 52,5 steht in keiner der zitierten Passagen"),
        (COSTS, COSTS.replace("8 bis 10", "12 bis 15"), f"{UNCONFIRMED_NUMBER}: 12 · 15"),
        (SHARE, SHARE.replace("20 %", "25 %"), f"{UNCONFIRMED_NUMBER}: 25"),
        (COUNT, COUNT.replace("86'000", "96'000"), "Die Zahl 96'000 steht in keiner der zitierten Passagen"),
    ],
)
def test_a_changed_number_is_not_released_though_every_judge_supports_it(true, changed, reason):
    """A number of the guard's is said to stand in no cited passage only where none of the complete
    passages prints it; a whole number below 100 may stand in words, so it is not confirmed (#207)."""
    gated = gate([claim(true, S24_3), claim(changed, S24_3)])

    assert released(gated) == {"Aussage 1": "judges"}
    (row,) = gated.verification["not_released"]
    assert (row["mark"], row["cause"]) == ("unconfirmed", "number_not_in_citation")
    assert row["reason"] == reason


@pytest.mark.parametrize(
    ("text", "cited", "cause", "reason"),
    [
        (
            "Abschnitt 2.5 nennt CHF 8 bis 10.",
            [S24_3],
            "place_not_cited",
            "Die Aussage nennt Abschnitt 2.5, die zitierte Passage steht in Abschnitt 2.4",
        ),
        (
            "Abschnitt 2.4 nennt CHF 8 bis 10.",
            [S24_3, S25_5],
            "place_not_cited",
            "Die Aussage nennt Abschnitt 2.4, die zitierten Passagen stehen in Abschnitt 2.4 und 2.5",
        ),
        (
            "Abschnitt 2.5 nennt CHF 12.",  # the place is named before the number
            [S24_3],
            "place_not_cited",
            "Die Aussage nennt Abschnitt 2.5, die zitierte Passage steht in Abschnitt 2.4",
        ),
        (
            "Ziffer 2.4 der Analysenliste nennt CHF 8 bis 10.",
            [S24_3],
            "place_not_cited",
            "Die Prüfung liest Abschnitt 2.4 der Aussage als Abschnitt eines anderen Dokuments, zitiert "
            "ist der Kommentar",
        ),
        (
            "Seite 10 nennt CHF 8.",
            [S24_3],
            "place_not_cited",
            "Die Aussage nennt Seite 10, die zitierte Passage steht auf Seite 4",
        ),
        (
            "Laut Ausgabe 2026-01-01 sind es CHF 8 bis 10.",
            [S24_3],
            "place_not_cited",
            "Die Aussage nennt die Ausgabe 2026-01-01, die zitierte Passage stammt aus der Ausgabe "
            "2026-07-01",
        ),
        (
            f"Die Kosten von CHF 8 bis 10 stehen in der Passage {S25_5}.",
            [S24_3],
            "place_not_cited",
            "Die Aussage nennt eine Passagen-ID, die sie so nicht zitiert",
        ),
        (
            f"Die Passage {S25_5} nennt CHF 85 Millionen und 16.6 TP.",
            [S24_3, S25_5],
            "not_in_named_passage",
            "Die Zahlenprüfung konnte diese Angabe in der genannten Passage nicht bestätigen: 85",
        ),
    ],
)
def test_a_wrong_address_is_withheld_with_its_plain_reason(text, cited, cause, reason):
    gated = gate([claim(COSTS, S24_3), claim(text, *cited)])

    assert released(gated) == {"Aussage 1": "judges"}
    (row,) = gated.verification["not_released"]
    assert (row["mark"], row["cause"], row["reason"]) == ("unconfirmed", cause, reason)


def test_missing_evidence_is_counted_and_never_released():
    gap = "Es fehlt die Liste der 62xx-Positionen, die in Abschnitt 2.4 steht."

    gated = gate([claim(SAVES, S24_3)], [gap, "Es fehlt ein Datum."])

    assert gated.verification["missing_evidence"] == {
        "count": 2,
        "note": "2 Hinweise des Modells auf fehlende Belege wurden nicht übernommen",
    }
    assert "missing_evidence" not in gated.answer
    assert gap[:20] not in json.dumps([gated.answer, gated.verification], ensure_ascii=False)
    assert {n["where"] for n in gated.verification["not_released"]} <= {"claims"}


def test_a_failed_call_of_one_judge_confirms_nothing():
    gated = gate(
        [claim(SAVES, S24_3), claim(COSTS, S24_3)], by=judges(luna={"claims:0": (None, None)})
    )

    assert refused(gated) == {"Aussage 1": ("unconfirmed", "call_failed")}


# --- fail closed ---------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("by", "off", "status", "cause", "said"),
    [
        ([], "no judge key set", "off", "no_key", "kein Schlüssel für die Prüfmodelle"),
        ([], "TARIFHUB_ANALYST_VERIFIER=off", "off", "switched_off", "ausgeschaltet"),
        ([], None, "off", "not_configured", "keine Prüfmodelle eingerichtet"),
        (
            [Judge("luna", {f"claims:{n}": (None, None) for n in range(3)})],
            None, "failed", "no_judge_answered", "lieferte kein verwertbares Urteil",
        ),
    ],
)  # fmt: skip
def test_without_a_source_check_only_the_code_confirmed_claim_is_released(
    by, off, status, cause, said
):
    gated = gate([claim(SAVES, S24_3), claim(RUN2_CLAIM_1, S25_5), claim(COSTS, S24_3)], by=by, off=off)

    (shown,) = gated.answer["claims"]
    assert (shown["name"], shown["confirmed_by"], shown["judged"]) == ("Aussage 2", "brief", False)
    assert refused(gated) == {"Aussage 1": ("unchecked", cause), "Aussage 3": ("unchecked", cause)}
    assert all(said in n["reason"] for n in gated.verification["not_released"])
    assert gated.verification["source_check"]["status"] == status
    assert said in gated.verification["notice"]
    assert "2 von 3 Aussagen sind nicht übernommen" in gated.verification["notice"]


def test_a_run_without_an_answer_releases_nothing():
    gated = answer_gate.gate(
        None, positions=[TAXE], records=RECORDS, supplied=SUPPLIED, excerpts={}, anchors=ANCHORS,
        editions=[JUL], earlier=JAN, judges=judges(), off_reason=None,
        second=second_check.BASELINE,
    )  # fmt: skip

    assert gated.answer is None
    assert (gated.verification["status"], gated.verification["released"]) == ("not_checked", 0)


# --- what leaves the API, and what the run record keeps ------------------------------------------

WRONG = "Die Position 4700.00 wird von 21.6 TP auf 15.6 TP gesenkt, so der Kommentar im Wortlaut."
REASON = "Sinkende Geburtenzahlen sind laut Kommentar ein Grund für die Anpassung der Auftragstaxe."


def _mixed():
    return gate(
        [
            claim(WRONG, S25_5),
            claim(RUN2_CLAIM_1, S25_5),
            claim(REASON, S25_5),
            claim(COSTS.replace("8", "12"), S24_3),
            claim(SAVES, S24_3),
        ],
        ["Eine amtliche Begründung für die Höhe der Senkung wird nirgends angegeben."],
        by=judges(luna={"claims:2": ("says_nothing", 0.76), "claims:1": ("says_nothing", 0.82)}),
    )


def test_the_response_part_holds_no_wording_no_judge_and_no_probability_of_a_refused_statement():
    gated = _mixed()
    public = json.dumps([gated.answer, gated.verification], ensure_ascii=False)

    assert released(gated) == {"Aussage 2": "brief", "Aussage 5": "judges"}
    assert refused(gated) == {
        "Aussage 1": ("withheld", "brief_unconfirmed"),
        "Aussage 3": ("unconfirmed", "judges_disagree"),
        "Aussage 4": ("unconfirmed", "number_not_in_citation"),
    }
    raw = gated.protocol["answer"]
    for text in [raw["claims"][n]["text"] for n in (0, 2, 3)] + raw["missing_evidence"]:
        assert not any(text[i : i + 20] in public for i in range(len(text) - 19))
    for word in ("luna", "astra", "0.76", "0.82", "threshold", "probability", "answered"):
        assert word not in public


def test_the_protocol_keeps_the_raw_answer_every_verdict_and_each_decision():
    protocol = _mixed().protocol

    assert protocol["answer"]["claims"][2]["text"] == REASON
    assert protocol["verification"]["source_check"]["judges"][0]["name"] == "luna"
    rows = {r["name"]: r for r in protocol["gate"]["statements"]}
    assert (rows["Aussage 2"]["released"], rows["Aussage 2"]["confirmed_by"]) == (True, "brief")
    assert rows["Aussage 3"]["brief"]["word"] == "Sinkende"  # where the code stopped reading
    assert rows["Aussage 4"]["numbers"] == ["12"]
    assert (rows["Fehlende Evidenz 1"]["released"], rows["Fehlende Evidenz 1"]["cause"]) == (
        False,
        "missing_evidence",
    )
    assert protocol["gate"]["versions"] == {
        "gate": answer_gate.VERSION,
        "brief_confirmation": "brief-confirmation/4",
        "number_guard": "number-guard/5",
    }


def test_the_position_checks_describe_the_released_claims_only():
    gated = gate([claim(WRONG, S25_5)], positions=[TAXE])

    assert gated.protocol["verification"]["checks"][0]["commentary"] == "cited"
    assert gated.verification["checks"][0]["commentary"] == "not_cited"


def test_every_cause_has_one_plain_german_reason():
    assert all(text and text[0].isupper() for text in answer_gate.REASONS.values())
    assert not any(n in t for t in answer_gate.REASONS.values() for n in ("luna", "astra", "jev"))
    assert set(answer_gate.KINDS.values()) <= set(answer_gate.REASONS)


# --- what the console says the code checks -------------------------------------------------------

CONSOLE = Path(__file__).resolve().parents[2] / "apps/tarifguard/lib/analyst.ts"
VIOLATIONS = {  # each part of the console's sentence, with a claim every judge supports
    "ob sie eine Passage zitiert oder der Code sie am Änderungsdokument bestätigt": (
        claim(SAVES),
        "uncited",
    ),
    "ob jede Zahl und jedes Datum im Text der zitierten Passagen steht, oder im amtlich bestätigten "
    "Brief, wenn der Code die Aussage bestätigt": (
        claim(SAVES.replace("42,5", "52,5"), S24_3),
        "number_not_in_citation",
    ),
    "ob ein genannter Abschnitt der Abschnitt der zitierten Passagen ist": (
        claim(f"Abschnitt 2.5: {SAVES}", S24_3),
        "place_not_cited",
    ),
    "ob eine genannte Passage die Zahlen der Aussage enthält": (
        claim(f"Die Passage {S25_5} nennt 20 %.", S25_5, S24_3),
        "not_in_named_passage",
    ),
    "ob ein Taxpunkt-Schritt (von A auf B) der gewählten Position dem Brief entspricht": (
        claim("Die Position 4700.00 sinkt von 59.4 TP auf 16.6 TP.", S25_5),
        "brief_unconfirmed",
    ),
    "ob sie eine Änderung verneint, die der Brief belegt": (
        claim("Die Passagen belegen keine Änderung der Position 4700.00.", S25_5),
        "brief_unconfirmed",
    ),
    "ob ihr Text vollständig ist und keine technischen Zeichen enthält": (
        claim(f"{SAVES.rstrip('.')} (<passage id=", S24_3),
        "broken_text",
    ),
    "ob die Quelle einen Betrag einer anderen Position zuordnet": (
        claim("Der Ausgangspunkt der Rechnung war ein plausibilisierter Tarif von 59.4 TP.", S25_5),
        "unclear_subject",
        (TAXE,),  # the passage says it of 1368.00
    ),
    "ob die Quelle einen Betrag nur als Vorschlag nennt": (
        claim("Es sollen jährlich rund CHF 85 Millionen eingespart werden.", S24_3),
        "amount_proposed",
        (TAXE,),
    ),
}


@pytest.mark.parametrize("violation", VIOLATIONS.values(), ids=VIOLATIONS)
def test_each_check_the_console_names_stops_a_violation_the_judges_let_through(violation):
    statement, cause, positions = (*violation, (TAXE, SCREENING))[:3]

    gated = gate([statement], positions=positions, last=answer_gate.PRODUCT)

    assert refused(gated)["Aussage 1"][1] == cause


def test_the_console_names_exactly_the_checks_tested_here():
    source = CONSOLE.read_text(encoding="utf-8").split("CODE_CHECKS = [")[1].split("];")[0]

    assert [json.loads(line.strip(" ,")) for line in source.strip().splitlines()] == [*VIOLATIONS]


def test_a_named_position_cannot_borrow_the_tariff_of_another_test(monkeypatch):
    """January 2026, section 2.3. Two historical tariffs describe the comparison with PCR."""
    pid = f"{JAN}/p4/s2.3/1"
    passage = {
        **SAVINGS, "passage_id": pid, "edition": JAN, "section": "2.3",
        "text": (
            "Bei einem negativen Resultat kann die AL-Position 3417.00 Dermatophyten mit 78.3 TP "
            "verrechnet werden, bei einem positiven Resultat die Position 3418.00 Dermatophyten mit 90 TP. "
            "Im Vergleich mit diesem Verfahren weist der beantragte molekularbiologische Nachweis von "
            "Dermatophyten (sogenannte Dermatophyten-PCR, Position 3489.00) vergleichbar häufig oder "
            "häufiger Dermatophyten nach."
        ),
    }
    monkeypatch.setitem(RECORDS, pid, passage)
    claims = [
        claim(f"Für die Position {code} waren bei negativem Resultat 78.3 TP verrechenbar.", pid)
        for code in ("3417.00", "3489.00")
    ]
    gated = answer_gate.gate(
        {"status": "answered", "claims": claims, "missing_evidence": []},
        positions=[{"bag_code": "3489.00", "designation": "Dermatophyten-PCR"}],
        records=RECORDS, supplied=[pid], excerpts={}, anchors=[], editions=[JAN], earlier=None,
        judges=judges(), second=second_check.BASELINE, last=answer_gate.PRODUCT,
    )
    assert released(gated) == {"Aussage 1": "judges"}
    assert refused(gated) == {"Aussage 2": ("withheld", "unclear_subject")}


def test_removing_a_broken_subject_cannot_undo_a_section_veto(monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "RECORDS", passage_replay.inputs()["after"])
    claims = [
        claim("Für die Auftragstaxe gilt nun (<passage id=", S24_3),
        claim("Die gesamte Vergütung bleibt gleich.", S25_5),
    ]
    before = gate(claims, positions=[SCREENING])
    assert refused(before) == {"Aussage 2": ("withheld", "foreign_section")}
    product = gate(claims, positions=[SCREENING], last=answer_gate.PRODUCT)
    assert refused(product) == {**refused(before), "Aussage 1": ("withheld", "broken_text")}


@pytest.mark.parametrize(
    ("position", "passages", "text"),
    [
        (SCREENING, ("6/s2.5/5",), "Zum Ausgleich der tieferen Auftragstaxe steigt der Tarif von 59.4 TP auf 64.4 TP."),
        (SCREENING, ("6/s2.5/2",), "Zusammen mit der Auftragstaxe von 21.6 TP ergab der Tarif von 59.4 TP insgesamt CHF 81.-."),
        (SCREENING, ("6/s2.5/5",), "Der Tarif der Position 1368.00 steigt um 5 TP, um die tiefere Taxe auszugleichen."),
        (TAXE, ("4/s2.4/1",), "Nach dem Vorschlag des Runden Tisches würde die Auftragstaxe um CHF 10.- gekürzt."),
        (TAXE, ("4/s2.4/1",), "Nach dem Vorschlag des Runden Tisches wäre die Auftragstaxe um CHF 10.- tiefer."),
        (TAXE, ("4/s2.4/1",), "Der Runde Tisch rechnete mit jährlichen Einsparungen von rund CHF 85 Millionen."),
        (SCREENING, ("6/s2.5/3",), "Das Labor warnte, eine Reduktion der Auftragstaxe um 10 TP gefährde die Durchführung des Neugeborenen-Screenings."),
        (TAXE, ("4/s2.4/1", "4/s2.4/2", "5/s2.4/2"), "Das EDI kürzt die Auftragstaxe um CHF 5.-, weil bei rund der Hälfte der Aufträge CHF 8 bis 10.- an Ärztinnen und Ärzte zurückflossen."),
    ],
)
def test_tariff_context_keeps_the_own_amount_and_a_reported_forecast(position, passages, text):
    gated = _july_product(position, [claim(text, *(f"{JUL}/p{p}" for p in passages))])
    assert [c["text"] for c in gated.answer["claims"]] == [text]


def _july_product(position, claims, last=answer_gate.PRODUCT):
    return answer_gate.gate(
        {"status": "answered", "claims": claims, "missing_evidence": []},
        positions=[position], records=passage_replay.inputs()["after"],
        supplied=[pid for c in claims for pid in c["citations"]], excerpts={}, anchors=ANCHORS,
        editions=[JUL], earlier=JAN, judges=judges(), second=second_check.BASELINE, last=last,
    )


@pytest.mark.parametrize(
    ("position", "passage", "text"),
    [
        (SCREENING, "6/s2.5/5", "Der Tarif der Position 1368.00 sinkt um 5 TP, um die höhere Taxe auszugleichen."),
        (SCREENING, "6/s2.5/2", "Die Auftragstaxe von 59.4 TP ergab zusammen mit dem Tarif von 21.6 TP insgesamt CHF 81.-."),
        (TAXE, "4/s2.4/1", "Nach dem Vorschlag des Runden Tisches wird die Auftragstaxe um CHF 10.- gekürzt."),
        (TAXE, "4/s2.4/1", "Der Runde Tisch rechnete mit Einsparungen. Die Auftragstaxe sinkt um CHF 10.-."),
        (SCREENING, "6/s2.5/3", "Das Labor warnte, aber die Auftragstaxe wurde um 10 TP reduziert."),
    ],
)
def test_tariff_context_still_stops_the_reverse(position, passage, text):
    gated = _july_product(position, [claim(text, f"{JUL}/p{passage}")])
    assert not released(gated)


@pytest.mark.parametrize("hidden", ["Die Auftragstaxe wird um CHF 10.- reduziert.", "Die Auftragstaxe wird (<passage id="])
def test_a_reference_cannot_move_to_a_different_position_after_a_product_veto(hidden):
    position = {"bag_code": "1006.00", "designation": "Vitamin D"}
    pid = f"{JUL}/p4/s2.4/1"
    claims = [
        claim("Der Tarif der Position 1006.00 sinkt um 20 %.", f"{JUL}/p5/s2.4/1"),
        claim(hidden, pid),
        claim("Diese Reduktion soll sicherstellen, dass der Verzicht auf «fees for service» nicht "
              "zu höheren Entschädigungen der Laboratorien führt.", pid),
        claim("Für die Auftragstaxe empfahl der Runde Tisch eine Kürzung um CHF 10.-.", pid),
        claim("Damit sollten jährlich rund CHF 85 Millionen eingespart werden.", pid),
    ]
    assert len(released(_july_product(position, claims, answer_gate.RECORDED))) == 5
    product = _july_product(position, claims)
    assert refused(product)["Aussage 3"] == ("withheld", "unclear_subject")
    assert list(released(product)) == ["Aussage 1", "Aussage 4", "Aussage 5"]


def test_new_causes_export_under_their_own_names():
    pid = f"{JUL}/p4/s2.4/1"
    gated = _july_product(TAXE, [
        claim("Die Auftragstaxe wird um CHF 10.- reduziert.", pid),
        claim("Die Auftragstaxe wird (<passage id=", pid),
    ])
    rows = list(decision_export.rows(gated, ["4700.00"], passage_replay.inputs()["after"]))
    assert [r["group"] for r in rows] == ["amount_proposed", "broken_text"]
