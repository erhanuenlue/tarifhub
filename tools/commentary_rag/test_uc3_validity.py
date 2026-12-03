"""UC3 (Zwischenbericht 1, 5.3: Stichtag und Quellenrolle prüfen), offline: which source says
from when a change applies, and an unrelated passage that happens to carry the same date.

The applicable date of a change is the effective date of the official edition that brings it (the
records and the manifest, source role: the official list); a commentary sentence of a section
linked to the change confirms it (role: explanation); a sentence of another section with the same
date says nothing about this change. Three seams: the deterministic brief, the section reading and
the check of an answer. Expected values are hand-read literals of the July 2026 commentary and the
fixture repository, never recomputed by the code under test.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import product_evidence as pe
import section_reader as sr
import test_change_brief
from test_change_brief import JULY_WITH_CORRECTIONS, brief, build_repo, medbg_workbooks
from test_change_brief import env  # noqa: F401 - the shared repository fixture
from test_product_evidence import (
    EXCERPTS,
    MICROARRAY_CONTENT,
    RECORDS,
    S24_1,
    S26_1,
    S41_1,
    anchor,
)
from test_section_reader import MEDBG, S2_6, S4_1, _read


def test_the_brief_dates_a_change_by_its_edition_and_confirms_it_only_from_its_own_section(
    tmp_path,
    env,  # noqa: F811 - the fixture imported above
    capsys,
    monkeypatch,
):
    workbooks = medbg_workbooks(tmp_path)
    monkeypatch.setattr(test_change_brief, "FIXTURES", tmp_path / "books")
    env["manifest"] = build_repo(
        tmp_path / "medbg", workbooks=workbooks, july_commentary=JULY_WITH_CORRECTIONS
    )
    monkeypatch.setenv("TARIFHUB_DB_URL", f"sqlite:///{tmp_path / 'medbg' / 'al.db'}")

    (percoll,) = brief(env, capsys, "1762.00")["positions"]

    coverage = {c["part"]: c for c in percoll["coverage"]}
    # the official edition decides: valid from its effective date
    assert coverage["effective_date"]["status"] == "supported"
    assert "gültig ab 1. Juli 2026" in coverage["effective_date"]["detail"]
    # the commentary confirms it only from the section linked to the change (4.1, by content);
    # sections 2.4 and 2.5 carry the same date for other changes and are left out
    assert [(e["section"], e["text"]) for e in percoll["in_force"]] == [
        ("4.1", "Die Änderungen treten per 1. Juli 2026 in Kraft.")
    ]
    assert coverage["in_force"]["status"] == "to_check"


def test_an_unrelated_section_with_the_same_date_gives_the_change_no_validity():
    readings = [
        _read(S4_1, sr.Link("G22", ("S2",), ("S2", "S7"))),
        # the model also links the handbook section's in-force sentence: same date, other change
        _read(S2_6, sr.Link("G22", ("S4",), ("S4",))),
    ]
    (item,) = sr.reasons([MEDBG], [S4_1, S2_6], readings)["6107.35"][:1]
    assert [(q.section, q.sid) for q in item.validity] == [("4.1", "S7")]
    assert any("Abschnitt 2.6" in why for why in item.dropped)


def test_a_validity_claim_citing_passages_of_other_changes_is_flagged():
    # run ca-20261202T220815Z-c168bc83, its fourth claim verbatim: the passages of 2.4 and 2.6
    # carry "per 1. Juli 2026" for other changes
    item = {**MICROARRAY_CONTENT, "in_force": [anchor(S41_1, "section")]}
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": "Die Gültigkeit der Änderung in der Position 6107.35 tritt am 1. Juli 2026 "
                "in Kraft, wie in allen relevanten Passagen bestätigt.",
                "citations": [S41_1, S24_1, S26_1],
            }
        ],
        "missing_evidence": [],
    }
    result = pe.verify(answer, [item], RECORDS, [S41_1, S24_1, S26_1], EXCERPTS)
    assert result["withheld"] == []  # section 4.1 supports it
    assert result["checks"][0]["unrelated_citations"] == [S24_1, S26_1]
