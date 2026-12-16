"""Offline tests for product_evidence: the brief's verified evidence for the Change Analyst's
fresh answer (ADR-030), the bounded follow-up search and the check of negative statements.

Expected values are hand-read literals: the July 2026 commentary sentences and the official
changes of 4700.00 (21.6 -> 16.6 TP), 1368.00 (59.4 -> 64.4 TP) and 6107.35 (Limitationen
"SR 11.11" -> "SR 811.11", reason open), and the local model's answer of run
ca-20261202T114422Z-d4efb1a9 verbatim, never values recomputed by the code under test.
"""

from __future__ import annotations

import itertools
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import evidence_search
import pytest
import product_evidence as pe

JUL = "2026-07-01"
S24_1 = f"{JUL}/p4/s2.4/1"
S24_3 = f"{JUL}/p5/s2.4/3"
S25_1 = f"{JUL}/p6/s2.5/1"
S25_5 = f"{JUL}/p6/s2.5/5"
S25_7 = f"{JUL}/p7/s2.5/1"
S26_1 = f"{JUL}/p7/s2.6/1"
S41_1 = f"{JUL}/p8/s4.1/1"
S23_2 = f"{JUL}/p4/s2.3/2"
S22_1 = f"{JUL}/p4/s2.2/1"
SENTENCE = (
    "Basierend auf dem per 1. Juli 2025 in Kraft getretenen plausibilisierten Tarif von 59.4 TP "
    "für die Position 1368.00 sowie dem ursprünglichen Tarif von 21.6 TP für 4700.00, wird die "
    "gesamte Vergütung für das Neugeborenen-Screening Schweiz beibehalten, indem der Tarif für die "
    "Position 1368.00 von 59.4 TP auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von 21.6 TP "
    "auf 16.6 TP reduziert wird."
)
EVALUATION = (
    "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation und muss im Rahmen der "
    "Tarifrevision der Analysenliste (transAL-2) basierend auf dem neuen Tarifmodell neu berechnet "
    "werden."
)
TEXTS = {
    S24_1: "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif der "
    "Auftragstaxe zu überprüfen und entsprechend anzupassen.",
    S24_3: "Diese Änderungen treten per 1. Juli 2026 in Kraft.",
    S25_1: "2.5 Position 1368.00 « Neugeborenen-Screening auf Phenylketonurie, Galaktosämie,",
    S25_5: SENTENCE,
    S25_7: EVALUATION + " Diese Änderung tritt per 1. Juli 2026 in Kraft.",
    S26_1: "Das Handbuch zur Analysenliste wird revidiert (Version 2.0).",
    # section 4.1 of July 2026 verbatim (abridged after the second item): the MedBG correction by
    # content, without the positions it concerns
    S41_1: "4. Redaktionelle Anpassungen 4.1 Diverse Änderungen In der AL wurden verschiedene "
    "redaktionelle Änderungen vorgenommen: • In einigen Positionen fehlte in der deutschen Fassung "
    "die Ziffer 8 in den Verweisen auf das Bundesgesetz vom 23. Juni 2006 über die universitären "
    "Medizinalberufe (Medizinalberufegesetz, MedBG; SR 811.11). • In der deutschen und "
    "italienischen Fassung der AL weicht die Bezeichnung der Position 1653.00 im "
    "Inhaltsverzeichnis von der Bezeichnung der Position selbst ab.",
    S23_2: "Die Referenzierung in den Positionen der konstitutionellen Genetik wird angepasst.",
    S22_1: "Die Positionen 1012.00 und 1013.00 werden angepasst.",
}


def record(pid: str) -> dict:
    page = int(pid.split("/p")[1].split("/", maxsplit=1)[0])
    section = pid.split("/s")[1].split("/", maxsplit=1)[0]
    return {
        "passage_id": pid,
        "edition": JUL,
        "page": page,
        "page_label": f"Seite {page} von 8",
        "section": section,
        "section_title": "Titel",
        "document_title": "Kommentar",
        "text": TEXTS[pid],
        "context": None,
        "text_sha256": "0" * 64,
    }


RECORDS = {pid: record(pid) for pid in TEXTS}


def anchor(pid: str, match: str, part: str = "sentence") -> dict:
    return {
        "passage_id": pid,
        "match": match,
        "part": part,
        "page": RECORDS[pid]["page"],
        "section": RECORDS[pid]["section"],
        "edition": JUL,
    }


AUFTRAGSTAXE = {
    "requested": "4700.00",
    "code": "4700",
    "bag_code": "4700.00",
    "status": "changed",
    "designation": "Auftragstaxe",
    "changes": [{"field": "tax_points", "from_value": "21.6", "to_value": "16.6"}],
    "text_changes": [],
    "checks": [
        {
            "source": "official_amendment",
            "edition": JUL,
            "status": "confirmed",
            "page": 25,
        }
    ],
    "commentary": [
        anchor(S24_1, "designation"),
        anchor(S25_5, "number"),
        anchor(S25_5, "designation"),
    ],
    "coverage": [
        {"part": "reason", "status": "to_check"},
        {"part": "in_force", "status": "to_check"},
    ],
    "open_points": [],
    "notes": [],
}
SCREENING = {
    "requested": "1368.00",
    "code": "1368",
    "bag_code": "1368.00",
    "status": "changed",
    "designation": "Neugeborenen-Screening auf Phenylketonurie, Galaktosämie, Biotinidasemangel",
    "changes": [{"field": "tax_points", "from_value": "59.4", "to_value": "64.4"}],
    "text_changes": [],
    "checks": [
        {
            "source": "official_amendment",
            "edition": JUL,
            "status": "confirmed",
            "page": 11,
        }
    ],
    "commentary": [
        anchor(S25_1, "number", "heading"),
        anchor(S25_5, "number"),
        anchor(S25_7, "number"),
    ],
    "coverage": [
        {"part": "reason", "status": "found"},
        {"part": "in_force", "status": "supported"},
    ],
    "open_points": [],
    "notes": [EVALUATION],
}
MICROARRAY = {
    "requested": "6107.35",
    "code": "6107.35",
    "bag_code": "6107.35",
    "status": "unchanged",
    "designation": "Chromosomale Microarray-Analyse, konstitutioneller Karyotyp",
    "changes": [],
    "text_changes": [
        {
            "column": "Limitationen",
            "from_text": "MedBG, SR 11.11).",
            "to_text": "MedBG, SR 811.11).",
        }
    ],
    "checks": [
        {
            "source": "official_amendment",
            "edition": JUL,
            "status": "confirmed",
            "page": 28,
        }
    ],
    "commentary": [],
    "coverage": [
        {"part": "reason", "status": "open"},
        {"part": "in_force", "status": "open"},
    ],
    "open_points": ["Begründung offen"],
    "notes": [],
}
EXCERPTS = {"6107.35": [("MedBG, SR 11.11).", "MedBG, SR 811.11).")]}

# The local model's answer of run ca-20261202T114422Z-d4efb1a9 (D1, before the fix), verbatim.
OLD_ANSWER = {
    "status": "partial",
    "claims": [
        {
            "text": (
                "Zum 1. Juli 2026 wurden in der Analysenliste (AL) für die Positionen 4700.00 und 1368.00 "
                "keine spezifischen Änderungen dokumentiert. Die verfügbaren Passagen beziehen sich "
                "ausschliesslich auf andere Positionen wie 1012.00, 1013.00, 1281.10, 1288.00, 6500.50, "
                "6500.51, 6500.53, 6500.56, 1653.00 und die allgemeine Aktualisierung des Handbuchs zur "
                "AL. Es wird nicht erwähnt, dass Positionen 4700.00 oder 1368.00 betroffen sind."
            ),
            "citations": [S23_2, S24_1, S26_1, S41_1, S22_1],
        }
    ],
    "missing_evidence": [
        "Es fehlt eine direkte Erwähnung der Positionen 4700.00 und 1368.00 in den Passagen. Keine "
        "Passage bezieht sich explizit auf diese Positionen.",
        "Es fehlt eine Erklärung des dokumentierten Zusammenhangs zwischen den Änderungen und den "
        "Positionen 4700.00 und 1368.00.",
        "Es fehlt eine Angabe über die Gültigkeit der Änderungen für die Positionen 4700.00 und "
        "1368.00, insbesondere bezüglich des Zeitpunkts oder der Art der Änderung.",
        "Es fehlt eine Information über offene Prüfpunkte, die speziell für die Positionen 4700.00 "
        "und 1368.00 gelten könnten.",
    ],
}


@dataclass(frozen=True)
class Hit:
    passage_id: str
    score: float


class Ranking:
    """A retriever stand-in: one fixed ranking per query, as the hybrid ranking would give."""

    def __init__(self, by_query: dict[str, list[str]]) -> None:
        self.by_query = by_query
        self.asked: list[str] = []

    def rank(self, query, *, method, editions):
        """The fixed ranking of ``query``, recorded as asked."""
        self.asked.append(query)
        return [
            Hit(pid, 1.0 / n)
            for n, pid in enumerate(self.by_query.get(query, []), start=1)
        ]


def test_the_brief_anchors_seed_the_initial_passages_best_first_one_position_at_a_time():
    assert pe.seed([AUFTRAGSTAXE, SCREENING, MICROARRAY], RECORDS, [JUL]) == [
        S25_5,  # 4700.00: its number and both its values in one sentence
        S25_7,  # 1368.00: the sentence the brief notes (evaluation until 30 June 2028)
        S24_1,  # 4700.00: named by its designation
        S25_1,  # 1368.00: its section heading
    ]


def test_the_seed_keeps_to_the_agent_s_five_initial_passages():
    crowded = {**SCREENING, "commentary": [anchor(pid, "number") for pid in TEXTS]}
    assert len(pe.seed([crowded], RECORDS, [JUL])) == pe.MAX_INITIAL == 5


def test_a_position_no_supplied_passage_names_gets_a_follow_up_search_that_adds_what_names_it():
    ranking = Ranking({"1368.00": [S26_1, S25_5, S41_1, S25_1, S25_7]})
    supplied = [
        S23_2,
        S24_1,
        S26_1,
        S41_1,
        S22_1,
    ]  # the fresh top 5 of D1 before the fix
    assert pe.uncovered([AUFTRAGSTAXE, SCREENING], supplied, RECORDS) == [SCREENING]
    (done,) = pe.follow_up(
        [SCREENING],
        supplied,
        [JUL],
        retriever=ranking,
        records=RECORDS,
        limits=evidence_search.SearchLimits(),
    )
    assert ranking.asked == ["1368.00"]
    assert (done.position, done.outcome) == ("1368.00", "passages")
    assert done.added == (
        S25_5,
        S25_1,
        S25_7,
    )  # returned and naming 1368.00, best first
    final = pe.assemble([], [done], supplied, positions=[AUFTRAGSTAXE, SCREENING])
    assert final == [
        (S25_5, "followup"),
        (S25_1, "followup"),
        (S25_7, "followup"),
        (S23_2, "initial"),
        (S24_1, "initial"),
    ]


def test_follow_ups_stop_at_the_two_search_rounds_of_the_loop():
    ranking = Ranking({})
    done = pe.follow_up(
        [AUFTRAGSTAXE, SCREENING, MICROARRAY],
        [],
        [JUL],
        retriever=ranking,
        records=RECORDS,
        limits=evidence_search.SearchLimits(),
    )
    assert [d.position for d in done] == ["4700.00", "1368.00"]
    assert ranking.asked == ["4700.00 Auftragstaxe", "1368.00"]
    assert all(d.added == () and d.outcome == "no_new_passages" for d in done)


def test_the_facts_state_the_verified_changes_and_what_stays_open():
    text = pe.facts([AUFTRAGSTAXE, SCREENING, MICROARRAY], EXCERPTS, [])
    assert (
        "- 4700.00 (Auftragstaxe): Taxpunkte 21.6 → 16.6.\n"
        in text
    )
    assert (
        "- 1368.00 (Neugeborenen-Screening auf Phenylketonurie, Galaktosämie, …): "
        "Taxpunkte 59.4 → 64.4.\n"
    ) in text
    assert (
        "- 6107.35 (Chromosomale Microarray-Analyse, konstitutioneller Karyotyp): Taxpunkte "
        "unverändert; Text der Spalte Limitationen geändert: «MedBG, SR 11.11).» → "
        "«MedBG, SR 811.11).». Keine Kommentarstelle nennt diese Position; ihre Begründung ist "
        "offen."
    ) in text


# Issue #175: the facts name the supplied passage that documents a link, so the model is not left
# to list that link as missing. The lines are hand-written German, the sentence is SENTENCE.
LINKED = (
    f"Belegter Zusammenhang: Passage {S25_5} nennt 4700.00 und 1368.00 zusammen: «{SENTENCE}»"
)
NOT_A_GAP = (
    "Ein so belegter Zusammenhang ist keine Lücke und kein offener Prüfpunkt: nenne ihn nicht in "
    "missing_evidence. missing_evidence darf leer sein, wenn nichts anderes fehlt."
)


def test_the_facts_name_the_supplied_passage_that_documents_a_link():
    selected = [AUFTRAGSTAXE, SCREENING, MICROARRAY]
    supplied = [RECORDS[pid] for pid in (S41_1, S24_1, S25_1, S25_5, S25_7)]
    text = pe.facts(selected, EXCERPTS, [], passages=supplied)
    assert text == pe.facts(selected, EXCERPTS, []) + "\n" + LINKED + "\n" + NOT_A_GAP


def test_without_a_passage_naming_both_positions_the_facts_stay_as_they_were():
    selected = [AUFTRAGSTAXE, SCREENING]
    # each passage names one of the two: S24_1 the Auftragstaxe, S25_7 the number 1368.00
    supplied = [RECORDS[pid] for pid in (S24_1, S25_7, S41_1)]
    assert pe.facts(selected, EXCERPTS, [], passages=supplied) == pe.facts(
        selected, EXCERPTS, []
    )


# Issue #175, Erhan's point 2: the line quotes whole sentences only. The two passages below are
# the public commentary of 1 July 2026 as the import reads them (p4/s2.4/3 and p5/s2.4/1), where
# the line of the regression runs N1 and N4 quoted a footnote list and a table piece.
N1_PASSAGE = (
    "Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der "
    "Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst. 6203.56, "
    "6203.60, 6204.56, 6204.60, 6205.56, 6205.61, 6206.56, 6206.60, 6207.61, 6207.62, 6210.61, "
    "6211.56, 6212.56, 6212.61, 6213.56, 6213.61, 6214.56, 6214.60, 6215.56, 6215.60, 6216.56, "
    "6216.61, 6217.56, 6217.60, 6218.61, 6218.62, 6221.56, 6221.60, 6222.56, 6223.56, 6223.60, "
    "6224.61, 6225.60, 6226.56, 6227.61, 6228.60, 6229.56, 6230.56, 6230.60. 6231.60, 6232.56, "
    "6233.56, 6233.60,"
)
N1_SENTENCE = (
    "Aufgrund der Tarifkürzung der Auftragstaxe wird zudem die maximale Kumulierbarkeit der "
    "Zuschläge 4707.10 und 4707.20 von 18 auf 13 Taxpunkte (TP) pro Tag angepasst."
)
TABLE_PASSAGE = (
    "Die folgenden umsatzstärksten Analysepositionen sind von der Kürzung betroffen: "
    "Bezeichnung Pos.-Nr. Kürzung um (in %) Vitamin D 1006.00 20 Holotranscobalamin (Holo TC) "
    "1727.10 20 Vitamin B12 bzw. Cobalamin 1749.00 20 C-reaktives Protein (CRP) 1245.00 10 "
    "Ferritin 1314.00 10 Hämatogramm V: Erythrozyten, Hämoglobin, Hämatokrit, Indices, "
    "Leukozyten, 5 oder mehr Leukozyten-Subpopulationen und flowzytometrische Differenzierung "
    "der Leukozyten und Thrombozyten 1374.00 10 Spezifisches IgE oder IgG, Einzelallergene oder "
    "Allergenmischungen ohne Unterscheidung einzelner spezifischer IgE/IgG 1446.10 10 "
    "Thyreotropin (TSH) 1718.10 10 Urin, nativ oder konserviert inkl. Keimzählung 3333.00 10 "
    "Chlamydia trachomatis, 1 Keim oder 1. Keim 3396.00 10"
)


def bare(code: str) -> dict:
    """A selected position by its number alone (no designation to name it by)."""
    return {"bag_code": code, "designation": None}


def passage(pid: str, text: str) -> dict:
    return {"passage_id": pid, "edition": JUL, "text": text}


def test_the_line_quotes_the_sentence_without_the_footnote_list_after_it():
    supplied = [passage(f"{JUL}/p4/s2.4/3", N1_PASSAGE)]
    lines = pe.facts([AUFTRAGSTAXE, bare("4707.10")], {}, [], passages=supplied)
    assert lines.splitlines()[-2:] == [
        f"Belegter Zusammenhang: Passage {JUL}/p4/s2.4/3 nennt 4700.00 und 4707.10 "
        f"zusammen: «{N1_SENTENCE}»",
        NOT_A_GAP,
    ]


@pytest.mark.parametrize("pair", [("1245.00", "1718.10"), ("1006.00", "1749.00")])
def test_a_table_that_lists_both_positions_is_no_sentence_and_no_link(pair):
    supplied = [passage(f"{JUL}/p5/s2.4/1", TABLE_PASSAGE)]
    selected = [bare(code) for code in pair]
    assert pe.facts(selected, {}, [], passages=supplied) == pe.facts(selected, {}, [])


def test_a_sentence_is_not_cut_at_an_abbreviation():
    # invented prose (no commentary states it): "Nr." and "bzw." end no sentence
    sentence = (
        "Die Position 1749.00 (Vitamin B12 bzw. Cobalamin) wird wie die Pos.-Nr. 1006.00 um "
        "20 % gekürzt."
    )
    supplied = [passage(f"{JUL}/p9/s9.9/1", f"Vorher steht ein Satz. {sentence} Danach einer.")]
    lines = pe.facts([bare("1006.00"), bare("1749.00")], {}, [], passages=supplied)
    assert f"zusammen: «{sentence}»" in lines


# public commentary text, 2026-07-01 edition (Codex review of #178, findings 2 and 3)
BULLET_PASSAGE = (
    "4. Redaktionelle Anpassungen 4.1 Diverse Änderungen In der AL wurden verschiedene "
    "redaktionelle Änderungen vorgenommen: • In einigen Positionen fehlte in der deutschen Fassung "
    "die Ziffer 8 in den Verweisen auf das Bundesgesetz vom 23. Juni 2006 über die universitären "
    "Medizinalberufe (Medizinalberufegesetz, MedBG; SR 811.11). • In der deutschen und italienischen "
    "Fassung der AL weicht die Bezeichnung der Position 1653.00 im Inhaltsverzeichnis von der "
    "Bezeichnung der Position selbst ab. Sie wurde vereinheitlicht. • In der deutschen Fassung der AL "
    "steht unter Punkt 4 der Limitationen der Positionen 6500.50, 6500.51, 6500.53, 6500.56 das Wort "
    "«und» zweimal. Der Fehler wird im PDF- und im ExcelFormat der AL behoben. Die Änderungen treten "
    "per 1. Juli 2026 in Kraft."
)
BULLET_SENTENCE = (
    "In der deutschen Fassung der AL steht unter Punkt 4 der Limitationen der Positionen 6500.50, "
    "6500.51, 6500.53, 6500.56 das Wort «und» zweimal."
)
QUOTED_TITLE_PASSAGE = (
    "2.2 Positionen betreffend Immunhämatologie 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, "
    "1744.00, 1745.00: Aktualisierung des Referenzdokumentes Das Referenzdokument "
    "«Transfusionsmedizinische Laboruntersuchungen an Patientenproben. Empfehlungen der SVMT und "
    "der B-CH SRK für Fachpersonen, Laboratorien und medizinische Institutionen zu "
    "immunhämatologischen und molekularen Untersuchungen an Patientenblutproben» zu den "
    "immunhämatologischen Positionen 1012.00, 1013.00, 1281.10, 1288.00, 1653.00, 1744.00 und "
    "1745.00 wird auf die neue seit 01.02.2026 gültige Version aktualisiert."
)


def test_a_bullet_ends_the_sentence_before_it():
    """Finding 2: the quote ran from the sentence on 1653.00 across the bullet into the one that
    names both positions."""
    supplied = [passage(f"{JUL}/p8/s4.1/1", BULLET_PASSAGE)]
    lines = pe.facts([bare("6500.50"), bare("6500.51")], {}, [], passages=supplied)
    assert lines.splitlines()[-2:] == [
        f"Belegter Zusammenhang: Passage {JUL}/p8/s4.1/1 nennt 6500.50 und 6500.51 "
        f"zusammen: «{BULLET_SENTENCE}»",
        NOT_A_GAP,
    ]


def test_a_piece_cut_inside_a_quoted_title_is_no_whole_sentence():
    """Finding 3: the split cuts the quoted title at "Patientenproben." and the rest, with a
    closing » and no opening «, passed as a whole sentence."""
    supplied = [passage(f"{JUL}/p3/s2.2/1", QUOTED_TITLE_PASSAGE)]
    selected = [bare("1012.00"), bare("1013.00")]
    assert pe.facts(selected, {}, [], passages=supplied) == pe.facts(selected, {}, [])


def test_the_old_negative_answer_is_withheld_where_the_verified_evidence_contradicts_it():
    supplied = [S25_5, S25_7, S24_1, S25_1]
    result = pe.verify(OLD_ANSWER, [AUFTRAGSTAXE, SCREENING], RECORDS, supplied)
    assert result["status"] == "contradicted"
    withheld = {(w["where"], w["index"]): w["kind"] for w in result["withheld"]}
    assert withheld == {
        ("claims", 0): "change",  # "keine spezifischen Änderungen dokumentiert"
        ("missing_evidence", 0): "mention",  # the passages name both positions
        (
            "missing_evidence",
            1,
        ): "relationship",  # one passage names both, with both steps
    }
    reasons = " ".join(w["reason"] for w in result["withheld"])
    assert "4700.00: Taxpunkte 21.6 → 16.6" in reasons and S25_5 in reasons


def test_a_correct_answer_keeps_every_statement_and_passes_its_checks():
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": "Position 4700.00 (Auftragstaxe): Die Taxpunkte sinken von 21.6 TP auf 16.6 TP.",
                "citations": [S25_5],
            },
            {
                "text": "Position 1368.00: Der Tarif steigt von 59.4 TP auf 64.4 TP, damit die "
                "gesamte Vergütung für das Neugeborenen-Screening gleich bleibt, weil die "
                "Auftragstaxe sinkt.",
                "citations": [S25_5],
            },
            {
                "text": "Der Tarif von 1368.00 bleibt bis 30. Juni 2028 in Evaluation.",
                "citations": [S25_7],
            },
        ],
        "missing_evidence": [
            "Für 6107.35 nennt keine Passage eine Begründung der geänderten Limitation.",
        ],
    }
    result = pe.verify(
        answer,
        [AUFTRAGSTAXE, SCREENING, MICROARRAY],
        RECORDS,
        [S25_5, S25_7, S24_1, S25_1],
    )
    assert (result["status"], result["withheld"]) == ("consistent", [])
    checks = {c["position"]: c for c in result["checks"]}
    assert (checks["4700.00"]["official_change"], checks["4700.00"]["commentary"]) == (
        "reported",
        "cited",
    )
    assert (checks["1368.00"]["official_change"], checks["1368.00"]["commentary"]) == (
        "reported",
        "cited",
    )
    assert checks["6107.35"]["reason"] == "open_kept"


def test_a_tax_point_step_the_brief_does_not_have_is_withheld():
    answer = {
        "status": "answered",
        "claims": [
            {
                "text": "Position 4700.00 sinkt von 21.6 TP auf 15.6 TP.",
                "citations": [S25_5],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [AUFTRAGSTAXE], RECORDS, [S25_5])
    assert [(w["kind"], w["index"]) for w in result["withheld"]] == [("value", 0)]
    assert result["checks"][0]["official_change"] == "not_reported"


def test_a_reason_for_6107_35_from_passages_that_do_not_name_it_is_withheld():
    answer = {
        "status": "answered",
        "claims": [
            {
                "text": "Die Limitation von 6107.35 wurde geändert, weil der Runde Tisch Kosten senken will.",
                "citations": [S24_1],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [MICROARRAY], RECORDS, [S24_1])
    assert [(w["kind"], w["where"]) for w in result["withheld"]] == [
        ("reason_citation", "claims")
    ]
    assert result["checks"][0]["reason"] == "asserted"


def test_an_open_point_the_brief_shares_may_stay_negative():
    answer = {
        "status": "partial",
        "claims": [],
        "missing_evidence": [
            "Position 6107.35 kommt in keiner der Passagen vor; warum sich ihre Limitation änderte, "
            "ist nicht belegt."
        ],
    }
    result = pe.verify(answer, [MICROARRAY], RECORDS, [S25_5])
    assert (result["status"], result["withheld"]) == ("consistent", [])
    assert result["checks"][0]["reason"] == "open_kept"


def test_a_true_negative_about_the_tariff_of_a_position_whose_text_changed_stays():
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": (
                    "Für die Position 6107.35 (Chromosomale Microarray-Analyse, konstitutioneller Karyotyp) "
                    "wurde keine Änderung des Tarifs dokumentiert. Allerdings wurde der Text in der Spalte "
                    "'Limitationen' geändert. Diese Änderung wird in der Passage zu Position 1368.00 "
                    "dokumentiert."
                ),
                "citations": [S25_5],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [SCREENING, MICROARRAY], RECORDS, [S25_5], EXCERPTS)
    assert (result["status"], result["withheld"]) == ("consistent", [])


def test_a_withheld_statement_names_the_change_by_its_excerpt():
    answer = {
        "status": "partial",
        "claims": [
            {"text": ("Für 6107.35 ist keine Änderung dokumentiert."), "citations": []}
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [MICROARRAY], RECORDS, [S25_5], EXCERPTS)
    (withheld,) = result["withheld"]
    assert withheld["reason"] == (
        "Der Brief belegt: 6107.35: Taxpunkte unverändert; Text der Spalte Limitationen "
        "geändert: «MedBG, SR 11.11).» → «MedBG, SR 811.11).»; Änderungsdokument S. 28."
    )


def test_open_points_about_in_force_and_evaluation_stay_even_where_passages_name_the_position():
    # Claude's statements of run ca-20261202T155505Z-e7739eec, verbatim: true open points
    answer = {
        "status": "partial",
        "claims": [],
        "missing_evidence": [
            "Die vorliegenden Passagen aus Abschnitt 2.4 nennen kein ausdrückliches Inkrafttreten "
            "für die Senkung von 4700.00 und für die Anpassung der Zuschläge 4707.10/4707.20. Offen "
            "bleibt auch, ob der Tarif 4700.00 befristet ist oder in Evaluation steht.",
            "Die Passagen sagen nicht, was nach Ende der Evaluation am 30. Juni 2028 für 1368.00 "
            "gilt und wie die Neuberechnung in transAL-2 konkret erfolgt.",
        ],
    }
    result = pe.verify(
        answer, [AUFTRAGSTAXE, SCREENING], RECORDS, [S25_5, S25_7, S24_1]
    )
    assert (result["status"], result["withheld"]) == ("consistent", [])


def test_claude_s_true_statements_of_2026_12_02_stay():
    # run ca-20261202T162345Z-e8c8d6cb, verbatim: a pronoun ("diese Position" is 6107.35), an
    # adjective ("gültige Tarif") and a question clause ("nennen nicht, welche") deny nothing; claim
    # 0 cites no passage and is withheld for that alone (#135)
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": "Keine Kommentarstelle nennt 6107.35, auch eine Nachsuche nach «6107.35» fand "
                "keine. Für diese Position sind daher weder eine Begründung noch ein Zusammenhang "
                "mit 4700.00 oder 1368.00 dokumentiert.",
                "citations": [],
            },
            {
                "text": "Vorgeschichte 1368.00: Das Neugeborenen-Screening Labor am Universitäts-"
                "Kinderspital in Zürich beantragte am 6. Dezember 2024 eine Tariferhöhung. "
                "Begründung: Der damals gültige Tarif sei nicht kostendeckend und die "
                "flächendeckende Durchführung des Neugeborenen-Screenings in der Schweiz "
                "gefährdet.",
                "citations": [S25_5],
            },
        ],
        "missing_evidence": [
            "1368.00: Die Passagen nennen nicht, welche weiteren Tariferhöhungen beantragt wurden "
            "und wie darüber im Einzelnen entschieden wurde.",
        ],
    }
    result = pe.verify(
        answer,
        [AUFTRAGSTAXE, SCREENING, MICROARRAY],
        RECORDS,
        [S25_5, S25_7, S24_1, S25_1],
        EXCERPTS,
    )
    assert [(w["where"], w["index"], w["kind"]) for w in result["withheld"]] == [
        ("claims", 0, "uncited")
    ]


def test_a_denied_wording_or_a_sentence_without_a_position_denies_no_mention():
    # Claude's statements of runs ca-20261202T151850Z-d7cc5518 and ca-20261202T152303Z-a44ded43
    answer = {
        "status": "partial",
        "claims": [],
        "missing_evidence": [
            "Die Passagen nennen 4700.00 nicht ausdrücklich «Auftragstaxe». Die Zuordnung ergibt sich "
            "nur aus dem gleichen Ausgangstarif von 21.6 TP in Abschnitt 2.5.",
            "Die Kürzung der Auftragstaxe wird einmal in Franken (CHF 5.-) und einmal in Taxpunkten "
            "(5 TP, von 21.6 TP auf 16.6 TP) angegeben. Der Runde Tisch spricht von CHF 10.-, der "
            "Antrag des Labors von 10 TP. Einen Taxpunktwert oder eine Umrechnung nennen die Passagen "
            "nicht.",
        ],
    }
    result = pe.verify(
        answer, [AUFTRAGSTAXE, SCREENING], RECORDS, [S25_5, S25_7, S24_1, S25_1]
    )
    assert (result["status"], result["withheld"]) == ("consistent", [])


def test_a_denied_term_near_a_mention_verb_is_no_denied_mention_of_the_position():
    # run ca-20261202T163618Z-0afa5498, verbatim: the passages name no time limit, not "no 4700.00"
    answer = {
        "status": "partial",
        "claims": [],
        "missing_evidence": [
            "4700.00: Die Passagen nennen keine Befristung und keine Evaluationsfrist für die gesenkte "
            "Auftragstaxe. Sie beschreiben die Senkung nur als gegenüber transAL-2 vorgezogene "
            "Massnahme, deren Einsparungen überwacht werden.",
        ],
    }
    result = pe.verify(answer, [AUFTRAGSTAXE], RECORDS, [S25_5, S24_1])
    assert (result["status"], result["withheld"]) == ("consistent", [])


# Run ca-20261202T215758Z-a8f4735f (local model, 2 December 2026), its answer verbatim: claims 0
# and 1 deny the official text change of 6107.35, which the January and July records show. The
# check passed both as consistent and counted the second as reporting the change (review S1).
A8F4735F = {
    "status": "insufficient_evidence",
    "claims": [
        {
            "text": "Es gibt keine Belege dafür, dass sich bei der Position 6107.35 (Chromosomale "
            "Microarray-Analyse, konstitutioneller Karyotyp) etwas geändert hat. Die Passagen "
            "belegen keine Änderung dieser Position.",
            "citations": [],
        },
        {
            "text": "Die Passagen erwähnen keine Änderung der Texte oder Tarifpunkte für die "
            "Position 6107.35. Insbesondere wird keine Änderung der Spalte 'Limitationen' für "
            "diese Position dokumentiert.",
            "citations": [],
        },
        {
            "text": "Die Passagen belegen keine Verbindung zwischen der Position 6107.35 und den "
            "Änderungen des Runden Tisches zur Kostendämpfung oder der Aktualisierung des "
            "Handbuchs zur AL, die ab dem 1. Juli 2026 in Kraft treten.",
            "citations": [],
        },
        {
            "text": "Die Passagen erwähnen eine Änderung der Referenzierung in Positionen zur "
            "konstitutionellen genetischen Analyse, aber nur im Zusammenhang mit "
            "Hochdurchsatz-Sequenzierung und nicht mit Position 6107.35.",
            "citations": [],
        },
    ],
    "missing_evidence": [
        "Eine Passage, die die Position 6107.35 explizit nennt und eine Änderung darin beschreibt.",
        "Eine Passage, die den Text der Spalte 'Limitationen' für die Position 6107.35 vor und "
        "nach dem 1. Juli 2026 vergleicht.",
        "Eine Passage, die den Zusammenhang zwischen der Position 6107.35 und den Empfehlungen des "
        "Runden Tisches zur Kostendämpfung oder der Aktualisierung des Handbuchs zur AL erklärt.",
        "Eine Passage, die den Gültigkeitszeitraum der Änderungen für die Position 6107.35 "
        "bestätigt oder widerspricht.",
        "Eine Passage, die offene Prüfpunkte für die Position 6107.35 dokumentiert.",
    ],
}


def test_the_saved_denials_of_6107_35_s_official_text_change_are_withheld():
    supplied = [S24_1, S26_1, S23_2, S41_1, S25_1]
    result = pe.verify(A8F4735F, [MICROARRAY], RECORDS, supplied, EXCERPTS)
    withheld = {(w["where"], w["index"]): w["kind"] for w in result["withheld"]}
    assert withheld == {
        ("claims", 0): "change",
        ("claims", 1): "change",
        ("claims", 2): "uncited",  # no citation (#135); the check finds nothing else in it
        ("claims", 3): "uncited",
    }
    assert result["checks"][0]["official_change"] == "not_reported"


def test_a_denial_does_not_count_as_reporting_the_official_change():
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": "Für 6107.35 wurde die Spalte Limitationen nicht geändert.",
                "citations": [],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [MICROARRAY], RECORDS, [S41_1], EXCERPTS)
    assert [w["index"] for w in result["withheld"]] == [0]
    assert result["checks"][0]["official_change"] == "not_reported"


def test_an_open_point_about_how_the_change_came_about_stays():
    # run ca-20261202T220815Z-c168bc83, verbatim: a true open point, not a denied change
    answer = {
        "status": "partial",
        "claims": [],
        "missing_evidence": [
            "Keine Passage enthält eine Bestätigung, dass die Änderung in der Position 6107.35 im "
            "Rahmen der Aktualisierung des Handbuchs zur AL erfolgt ist."
        ],
    }
    result = pe.verify(answer, [MICROARRAY], RECORDS, [S41_1], EXCERPTS)
    assert result["withheld"] == []


def test_three_positions_keep_relevant_evidence_each_within_the_budget_in_any_order():
    # review S8: the reason passages of a persisted comparison came first in selection order and
    # were cut at five, so 6107.35's section 4.1 fell off behind 4700.00's many passages
    quoted = {
        "4700.00": [
            S25_5,
            S25_7,
            S25_1,
            S24_1,
            S26_1,
            S23_2,
        ],  # more than the budget alone
        "1368.00": [S25_5, S25_7],
        "6107.35": [S41_1],
    }
    by_code = {"4700.00": AUFTRAGSTAXE, "1368.00": SCREENING, "6107.35": MICROARRAY}
    for order in itertools.permutations(by_code):
        chosen = pe.seed(
            [by_code[c] for c in order],
            RECORDS,
            [JUL],
            first=[quoted[c] for c in order],
        )
        assert len(chosen) == pe.MAX_INITIAL
        assert S41_1 in chosen, order
        assert {S25_5, S25_7} & set(chosen), order


# 6107.35 as the deterministic brief now gives it (Erhan's decision of 2026-12-03): no sentence
# names it, section 4.1 carries its change by content ("811.11"); the reason is to be checked, not
# open. The persisted comparison keeps this item unchanged, so both paths read the same.
MICROARRAY_CONTENT = {
    **MICROARRAY,
    "content": [{**anchor(S41_1, "content"), "matched": ["811.11"]}],
    "coverage": [
        {"part": "reason", "status": "to_check"},
        {"part": "in_force", "status": "to_check"},
    ],
    "open_points": [],
    "text_changes": [
        {
            "column": "Limitationen",
            "from_text": "(Medizinalberufegesetz, MedBG, SR 11.11).",
            "to_text": "(Medizinalberufegesetz, MedBG, SR 811.11).",
        }
    ],
}
TRUE_REASON = {
    "text": "Bei 6107.35 wurde der Verweis auf SR 811.11 korrigiert, weil in einigen Positionen "
    "die Ziffer 8 im Verweis auf das MedBG fehlte.",
    "citations": [S41_1],
}


def test_section_4_1_starts_the_answer_and_no_service_search_is_spent_on_6107_35():
    assert pe.seed([MICROARRAY_CONTENT], RECORDS, [JUL]) == [S41_1]
    assert pe.uncovered([MICROARRAY_CONTENT], [S41_1], RECORDS) == []
    assert [p["bag_code"] for p in pe.uncovered([MICROARRAY], [S41_1], RECORDS)] == [
        "6107.35"
    ]


def test_the_facts_say_that_section_4_1_carries_the_change_by_content():
    text = pe.facts([MICROARRAY_CONTENT], EXCERPTS, [])
    assert (
        "Abschnitt 4.1 (S. 8) beschreibt die Änderung über ihren Inhalt («811.11»)"
        in text
    )
    assert "Begründung ist offen" not in text


def test_the_true_4_1_reason_stays_and_the_denial_is_withheld_with_the_content_link():
    answer = {"status": "answered", "claims": [TRUE_REASON], "missing_evidence": []}
    result = pe.verify(answer, [MICROARRAY_CONTENT], RECORDS, [S41_1], EXCERPTS)
    assert (result["status"], result["withheld"]) == ("consistent", [])
    assert result["checks"][0] == {
        "position": "6107.35",
        "official_change": "reported",
        "commentary": "cited",
        "reason": "n/a",
        "unrelated_citations": [],
    }
    denied = pe.verify(A8F4735F, [MICROARRAY_CONTENT], RECORDS, [S41_1], EXCERPTS)
    assert {(w["where"], w["index"], w["kind"]) for w in denied["withheld"]} == {
        ("claims", 0, "change"),
        ("claims", 1, "change"),
        ("claims", 2, "uncited"),  # no citation (#135)
        ("claims", 3, "uncited"),
    }


def test_a_true_sentence_denying_the_tariff_but_stating_the_text_change_stays():
    # review of 2026-12-03 (spec axis): one sentence, two clauses; the denial is the tariff's only
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": "Bei 6107.35 wurde der Tarif nicht geändert, aber die Spalte Limitationen "
                "wurde angepasst.",
                "citations": [S41_1],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [MICROARRAY], RECORDS, [S41_1], EXCERPTS)
    assert (result["status"], result["withheld"]) == ("consistent", [])


def test_a_validity_claim_resting_only_on_other_changes_passages_is_withheld():
    item = {**MICROARRAY_CONTENT, "in_force": [anchor(S41_1, "section")]}
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": "Die Änderung der Position 6107.35 tritt am 1. Juli 2026 in Kraft.",
                "citations": [S24_1, S26_1],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [item], RECORDS, [S41_1, S24_1, S26_1], EXCERPTS)
    assert [(w["where"], w["index"], w["kind"]) for w in result["withheld"]] == [
        ("claims", 0, "validity_citation")
    ]


def test_the_ad_hoc_brief_s_anchors_keep_evidence_for_every_position_in_any_order():
    by_code = {
        "4700.00": AUFTRAGSTAXE,
        "1368.00": SCREENING,
        "6107.35": MICROARRAY_CONTENT,
    }
    for order in itertools.permutations(by_code):
        chosen = pe.seed([by_code[c] for c in order], RECORDS, [JUL])
        assert len(chosen) <= pe.MAX_INITIAL
        assert S41_1 in chosen, order
        assert {S24_1, S25_5} & set(chosen) and {S25_1, S25_5, S25_7} & set(chosen), (
            order
        )


def test_a_tax_point_step_of_another_selected_position_is_withheld():
    # 2026-12-03: the steps of every selected position were pooled, so
    # 1368.00's 59.4 to 64.4 passed as a step of 4700.00
    answer = {
        "status": "answered",
        "claims": [
            {
                "text": "Position 4700.00 steigt von 59.4 TP auf 64.4 TP.",
                "citations": [S25_5],
            },
            {
                "text": "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP, Position 1368.00 steigt von 59.4 TP auf 64.4 TP.",
                "citations": [S25_5],
            },
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [AUFTRAGSTAXE, SCREENING], RECORDS, [S25_5])
    assert [(w["kind"], w["index"]) for w in result["withheld"]] == [("value", 0)]



def test_a_true_step_of_a_position_named_by_a_short_name_in_its_own_clause_stays():
    # 2026-12-03: the per-position check must not withhold a supported step whose position the
    # clause names by a short name only ("Neugeborenen-Screening" for 1368.00)
    answer = {
        "status": "answered",
        "claims": [
            {
                "text": "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP, und das Neugeborenen-Screening steigt von 59.4 TP auf 64.4 TP.",
                "citations": [S25_5],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [AUFTRAGSTAXE, SCREENING], RECORDS, [S25_5])
    assert result["withheld"] == []



def _withheld_claims(text):
    answer = {
        "status": "answered",
        "claims": [{"text": text, "citations": [S25_5]}],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [AUFTRAGSTAXE, SCREENING], RECORDS, [S25_5])
    return [(w["kind"], w["index"]) for w in result["withheld"]]


def test_one_sentence_swapping_both_positions_tax_point_pairs_is_withheld():
    # Erhan's request of 2026-12-03: each pair is checked against its own position; the
    # correctly paired sentence stays. 4700.00: 21.6 to 16.6 TP; 1368.00: 59.4 to 64.4 TP.
    swapped = (
        "Position 4700.00 steigt von 59.4 TP auf 64.4 TP und Position 1368.00 sinkt "
        "von 21.6 TP auf 16.6 TP."
    )
    paired = (
        "Position 4700.00 sinkt von 21.6 TP auf 16.6 TP und Position 1368.00 steigt "
        "von 59.4 TP auf 64.4 TP."
    )
    assert _withheld_claims(swapped) == [("value", 0)]
    assert _withheld_claims(paired) == []


def test_a_respectively_sentence_pairs_the_positions_with_the_steps_in_order():
    swapped = (
        "Die Positionen 4700.00 und 1368.00 ändern sich von 59.4 TP auf 64.4 TP "
        "beziehungsweise von 21.6 TP auf 16.6 TP."
    )
    paired = (
        "Die Positionen 4700.00 und 1368.00 ändern sich von 21.6 TP auf 16.6 TP "
        "beziehungsweise von 59.4 TP auf 64.4 TP."
    )
    assert _withheld_claims(swapped) == [("value", 0)]
    assert _withheld_claims(paired) == []


# Issue #97: synthetic positions and passage ids only (no commentary text). Five selected
# positions; the first three carry the brief's anchors, the last two only follow-up finds.
def _synthetic(code: str, *pids: str) -> dict:
    return {
        "bag_code": code,
        "designation": f"Synthetische Position {code}",
        "commentary": [{"passage_id": pid, "match": "number"} for pid in pids],
    }


P1 = _synthetic("9001.00", "x/a1", "x/a2")
P2 = _synthetic("9002.00", "x/b1", "x/b2")
P3 = _synthetic("9003.00", "x/c1")
P4 = _synthetic("9004.00")
P5 = _synthetic("9005.00")
SEEDED = ["x/a1", "x/b1", "x/c1", "x/a2", "x/b2"]  # as seed() gives them: one per round


def _found(code: str, *added: str) -> pe.FollowUp:
    return pe.FollowUp(code, code, "passages", added, added, {})


def test_follow_up_finds_never_push_out_a_position_s_only_seeded_passage():
    follow_ups = [
        _found("9004.00", "x/d1", "x/d2", "x/d3"),
        _found("9005.00", "x/e1", "x/e2", "x/e3"),
    ]
    chosen = pe.assemble(
        SEEDED, follow_ups, ["x/r1", "x/r2"], positions=[P1, P2, P3, P4, P5]
    )
    assert chosen == [
        ("x/a1", "brief"),  # 9001.00's best seeded passage
        ("x/b1", "brief"),  # 9002.00's
        ("x/c1", "brief"),  # 9003.00's only one
        ("x/d1", "followup"),  # 9004.00's first find
        ("x/e1", "followup"),  # 9005.00's
    ]


# When the follow-ups add no more than the free slots, the old rule and the fair one agree: the
# brief's passages, then the follow-ups' finds, then the fresh ranking. Hand-read from that rule.
FITTING = {
    "one find for the last free slot": (
        [AUFTRAGSTAXE, SCREENING, MICROARRAY],
        [S25_5, S25_7, S24_1, S25_1],
        [_found("6107.35", S41_1)],
        [S26_1, S23_2],
        [
            (S25_5, "brief"),
            (S25_7, "brief"),
            (S24_1, "brief"),
            (S25_1, "brief"),
            (S41_1, "followup"),
        ],
    ),
    "finds beside section 4.1, then the ranking": (
        [MICROARRAY_CONTENT, AUFTRAGSTAXE, SCREENING],
        [S41_1],
        [_found("4700.00", S25_5, S24_1), _found("1368.00", S25_7)],
        [S22_1, S26_1],
        [
            (S41_1, "brief"),
            (S25_5, "followup"),
            (S24_1, "followup"),
            (S25_7, "followup"),
            (S22_1, "initial"),
        ],
    ),
    "no seed, the follow-up of D1": (
        [AUFTRAGSTAXE, SCREENING],
        [],
        [_found("1368.00", S25_5, S25_1, S25_7)],
        [S23_2, S24_1, S26_1, S41_1, S22_1],
        [
            (S25_5, "followup"),
            (S25_1, "followup"),
            (S25_7, "followup"),
            (S23_2, "initial"),
            (S24_1, "initial"),
        ],
    ),
    "no follow-up": (
        [AUFTRAGSTAXE, SCREENING, MICROARRAY_CONTENT],
        [S25_5, S25_7, S41_1, S24_1],
        [],
        [S41_1, S26_1, S23_2],
        [
            (S25_5, "brief"),
            (S25_7, "brief"),
            (S41_1, "brief"),
            (S24_1, "brief"),
            (S26_1, "initial"),
        ],
    ),
    "a find the seed already has counts once": (
        [AUFTRAGSTAXE, SCREENING],
        [S25_5, S24_1],
        [_found("1368.00", S25_5, S25_7, S25_1)],
        [S26_1, S41_1],
        [
            (S25_5, "brief"),
            (S24_1, "brief"),
            (S25_7, "followup"),
            (S25_1, "followup"),
            (S26_1, "initial"),
        ],
    ),
}


@pytest.mark.parametrize("case", FITTING.values(), ids=FITTING.keys())
def test_follow_ups_that_fit_the_free_slots_leave_the_initial_passages_unchanged(case):
    positions, seeded, follow_ups, ranking, expected = case
    assert pe.assemble(seeded, follow_ups, ranking, positions=positions) == expected


# --- the facts block of a change that is not officially confirmed (#182, G-17) -------------------


def _uncertain(position: dict, part: str, status: str, detail: str) -> dict:
    """The position with one official part of its coverage in ``status``."""
    coverage = [c for c in position["coverage"] if c["part"] != part]
    checks = [
        {**c, "status": "conflict" if status == "conflict" else "unreadable"}
        if c["source"] == "official_amendment"
        else c
        for c in position["checks"]
    ]
    return {
        **position,
        "checks": checks,
        "coverage": [*coverage, {"part": part, "status": status, "detail": detail}],
    }


@pytest.mark.parametrize(
    ("status", "detail"),
    [
        ("conflict", "Das Änderungsdokument nennt 21.6 -> 17.6."),
        ("open", "Das Änderungsdokument zur Fassung 2026-07-01 ist nicht lesbar."),
    ],
)
def test_a_change_without_official_confirmation_is_never_called_verified(status, detail):
    uncertain = _uncertain(AUFTRAGSTAXE, "official_amendment", status, detail)

    alone = pe.facts([uncertain], EXCERPTS, [])

    assert "verifiziert" not in alone.casefold()
    assert "nicht amtlich bestätigt" in alone.casefold()
    assert detail in alone
    assert "Taxpunkte 21.6 → 16.6" in alone  # the frozen records still say so


def test_a_verified_change_keeps_its_place_beside_an_unconfirmed_one():
    uncertain = _uncertain(AUFTRAGSTAXE, "official_amendment", "conflict", "Widerspruch.")

    lines = pe.facts([uncertain, SCREENING], EXCERPTS, []).splitlines()

    verified, stated = (
        next(n for n, line in enumerate(lines) if line.startswith(head))
        for head in ("Verifizierte Angaben", "Nicht amtlich bestätigt")
    )
    place = {code: next(n for n, line in enumerate(lines) if line.startswith(f"- {code}"))
             for code in ("4700.00", "1368.00")}
    assert verified < place["1368.00"] < stated < place["4700.00"]


# --- the continuation of a page and the date of the change (#186) ---------------------------------

OPEN, NEXT, DATE = "x/a1", "x/a1-next", "x/date"


def test_a_supplied_passage_with_an_open_end_brings_its_continuation_directly_after_it():
    chosen = pe.assemble(
        SEEDED, [], ["x/r1", "x/r2"], positions=[P1, P2, P3], continued={OPEN: NEXT}
    )
    assert chosen[:2] == [(OPEN, "brief"), (NEXT, "continuation")]
    assert len(chosen) == pe.MAX_INITIAL  # it counts: the agent takes five passages, no more
    found = pe.assemble(
        [], [_found("9001.00", OPEN)], ["x/r1"], positions=[P1], continued={OPEN: NEXT}
    )
    assert found == [(OPEN, "followup"), (NEXT, "continuation"), ("x/r1", "initial")]
    ranked = pe.assemble([], [], ["x/r1", OPEN], positions=[P1], continued={OPEN: NEXT})
    assert ranked == [("x/r1", "initial"), (OPEN, "initial"), (NEXT, "continuation")]
    closed = pe.assemble(SEEDED, [], [], positions=[P1, P2, P3], continued={"x/other": NEXT})
    assert NEXT not in {pid for pid, _ in closed}  # the control


def test_an_open_passage_is_not_supplied_without_its_continuation():
    """One place left: the passage that needs two leaves it to the next one."""
    chosen = pe.assemble(
        [], [], ["x/r1", "x/r2", OPEN, "x/r3"], 3, positions=[P1], continued={OPEN: NEXT}
    )
    assert chosen == [("x/r1", "initial"), ("x/r2", "initial"), ("x/r3", "initial")]


def test_the_date_of_the_change_keeps_its_place_against_follow_ups_and_ranking():
    follow_ups = [_found("9004.00", "x/d1", "x/d2", "x/d3")]
    chosen = pe.assemble(
        SEEDED, follow_ups, ["x/r1"], positions=[P1, P2, P4], validity=[DATE, None, DATE]
    )
    origins = dict(chosen)
    assert origins[DATE] == "validity" and len(chosen) == pe.MAX_INITIAL
    assert {"x/a1", "x/b1", "x/d1"} <= set(origins)  # every position keeps its best passage


def test_a_date_that_the_brief_or_a_page_break_already_brings_takes_one_place():
    """A passage of the brief that also dates a change keeps the brief's place in the list and is
    named for the date."""
    chosen = pe.assemble(
        [OPEN, "x/b1"], [], [], positions=[P1, P2], validity=[NEXT, "x/b1"], continued={OPEN: NEXT}
    )
    assert chosen == [(OPEN, "brief"), (NEXT, "validity"), ("x/b1", "validity")]


DATE_2, DATE_3 = "x/date2", "x/date3"


def test_every_date_has_a_place_where_a_shorter_choice_of_passages_leaves_it_one():
    """9001.00's best passage needs two places; its second one needs one, and then all fit."""
    seeded = [OPEN, "x/b1", "x/c1", "x/a2"]
    chosen = pe.assemble(
        seeded, [], [], positions=[P1, P2, P3], validity=[DATE, DATE_3], continued={OPEN: NEXT}
    )
    assert {pid for pid, _ in chosen} == {"x/a2", "x/b1", "x/c1", DATE, DATE_3}
    alone = pe.assemble(seeded, [], [], positions=[P1], validity=[DATE], continued={OPEN: NEXT})
    assert [pid for pid, _ in alone][:2] == [OPEN, NEXT]  # the control: the best one where it fits


def test_where_six_places_are_needed_every_position_keeps_a_passage_and_the_last_date_is_left_out():
    chosen = pe.assemble(
        SEEDED, [], ["x/r1"], positions=[P1, P2, P3], validity=[DATE, DATE_2, DATE_3]
    )
    assert {pid for pid, _ in chosen} == {"x/a1", "x/b1", "x/c1", DATE, DATE_2}


def test_a_date_after_a_page_break_brings_the_beginning_of_its_text():
    """The date of 1368.00 stands on page 7, the sentence it goes on from on page 6."""
    chosen = pe.assemble(
        ["x/b1", "x/c1", "x/b2"],
        [],
        ["x/r1"],
        positions=[P2, P3],
        validity=[DATE, NEXT],
        continued={OPEN: NEXT},
    )
    ids = [pid for pid, _ in chosen]
    assert set(ids) == {"x/b1", "x/c1", DATE, OPEN, NEXT}
    assert ids.index(NEXT) == ids.index(OPEN) + 1


def test_a_passage_that_links_two_selected_positions_comes_before_the_rest_of_the_seed():
    """The facts quote the link from a supplied passage, so it must not leave the start."""
    records = {pid: {"text": "Der Tarif sinkt."} for pid in SEEDED}
    records["x/b2"] = {"text": "Weil der Tarif von 9001.00 sinkt, steigt jener von 9002.00."}
    linking = pe.linking([P1, P2], SEEDED, records)
    assert linking == ["x/b2"]
    assert pe.linking([P1], SEEDED, records) == []
    chosen = pe.assemble(
        SEEDED, [], [], positions=[P1, P2], validity=[DATE, DATE_2], linking=linking
    )
    assert {pid for pid, _ in chosen} == {"x/a1", "x/b1", "x/b2", DATE, DATE_2}
