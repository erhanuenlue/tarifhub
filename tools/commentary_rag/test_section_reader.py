"""Offline tests for the section reading of the edition import (section_reader.py, ADR-035).

The seams: footnotes read from a generated PDF whose footnotes are set smaller than its text (real
pdftotext), sections built from commentary passages with a footnote moved to its marker's
section, change groups from an edition comparison, the parsing of a model answer, a reading with
a stand-in model, and the reason status of each change. Expected values are the texts and numbers
written into the inputs, never recomputed by the code under test.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import section_reader as sr


def styled_pdf(pages: list[list[tuple[str, float, float]]]) -> bytes:
    """A PDF whose lines are (text, font size, text rise); a line may hold several runs joined
    by '|' (each run with the line's size, a run starting with '^' small and raised)."""

    def esc(text: str) -> bytes:
        raw = text.encode("cp1252")
        return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    page_ids = [4 + 2 * i for i in range(len(pages))]
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    }
    for pid, lines in zip(page_ids, pages, strict=True):
        y = 790
        parts = []
        for text, size, _ in lines:
            runs = []
            for run in text.split("|"):
                if run.startswith("^"):
                    runs.append(
                        b"/F1 "
                        + str(round(size * 0.55, 1)).encode()
                        + b" Tf 4 Ts ("
                        + esc(run[1:])
                        + b") Tj 0 Ts /F1 "
                        + str(size).encode()
                        + b" Tf"
                    )
                else:
                    runs.append(b"(" + esc(run) + b") Tj")
            parts.append(
                b"BT /F1 "
                + str(size).encode()
                + b" Tf 56 "
                + str(y).encode()
                + b" Td "
                + b" ".join(runs)
                + b" ET"
            )
            y -= int(size * 1.6) + 2
        body = b"\n".join(parts)
        objects[pid] = (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {pid + 1} 0 R >>"
        ).encode()
        objects[pid + 1] = (
            f"<< /Length {len(body)} >>\nstream\n".encode() + body + b"\nendstream"
        )
    out = bytearray(b"%PDF-1.4\n")
    offsets = {}
    for num in sorted(objects):
        offsets[num] = len(out)
        out += f"{num} 0 obj\n".encode() + objects[num] + b"\nendobj\n"
    xref = len(out)
    size = max(objects) + 1
    out += f"xref\n0 {size}\n0000000000 65535 f \n".encode()
    for num in range(1, size):
        out += f"{offsets[num]:010d} 00000 n \n".encode()
    out += (
        f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)


BODY, HEAD, NOTE = 10, 12, 8
# Page 1 of a commentary shaped like July 2026: section 2.3 carries the marker of footnote 1,
# section 2.4 starts on the same page, and the footnote at the page's foot lists positions.
PAGES = [
    [
        ("2.3 Genetische Positionen", HEAD, 0),
        (
            "In der AL wird die Referenzierung in den entsprechenden Positionen |^1| angepasst.",
            BODY,
            0,
        ),
        ("2.4 Tarifanpassung Auftragstaxe", HEAD, 0),
        ("Die Auftragstaxe wird um 5 TP gesenkt.", BODY, 0),
        ("Die Gründe sind folgende: die fees for service entfallen.", BODY, 0),
        ("|^1| 6203.56, 6203.60, 6204.56", NOTE, 0),
        ("Seite 1 von 1", BODY, 0),
    ]
]


@pytest.fixture
def pdf(tmp_path: Path) -> Path:
    path = tmp_path / "kommentar.pdf"
    path.write_bytes(styled_pdf(PAGES))
    return path


def test_a_footnote_belongs_to_the_section_of_its_marker(pdf: Path) -> None:
    notes = sr.footnotes(pdf)
    assert [(n.number, n.page, n.section) for n in notes] == [(1, 1, "2.3")]
    assert notes[0].text == "6203.56, 6203.60, 6204.56"


def _passage(
    section: str, title: str, text: str, page: int = 1, k: int = 1
) -> corpus.Passage:
    return corpus.Passage(
        passage_id=f"2026-07-01/p{page}/s{section}/{k}",
        edition="2026-07-01",
        document_sha256="ab" * 32,
        source_url="https://www.bag.admin.ch/k.pdf",
        page=page,
        page_label=None,
        section=section,
        section_title=title,
        text=text,
        text_sha256="",
        tokens=0,
        split="whole",
    )


# The page text as pdftotext prints it: the footnote after the last section's text, its number
# after it (as in July 2026, where the 131 codes of footnote 1 stand in section 2.4's text).
PASSAGES = [
    _passage(
        "2.3",
        "Genetische Positionen",
        "In der AL wird die Referenzierung in den entsprechenden Positionen1 angepasst.",
    ),
    _passage(
        "2.4",
        "Tarifanpassung Auftragstaxe",
        "Die Auftragstaxe wird um 5 TP gesenkt. Die Gründe sind folgende: die fees for service "
        "entfallen. 6203.56, 6203.60, 6204.56 1",
    ),
]
NOTES = [sr.Footnote(1, 1, "6203.56, 6203.60, 6204.56", "2.3")]


def test_the_codes_of_a_footnote_resolve_to_its_section_never_to_the_page_neighbour() -> (
    None
):
    sections, problems = sr.sections(PASSAGES, NOTES)
    by_number = {s.number: s for s in sections}
    assert problems == []
    assert by_number["2.3"].names("6203.56")
    assert not by_number["2.4"].names("6203.56")
    assert by_number["2.3"].sentences[-1] == sr.Sentence(
        "F1", 1, "6203.56, 6203.60, 6204.56"
    )
    assert [s.text for s in by_number["2.4"].sentences] == [
        "Die Auftragstaxe wird um 5 TP gesenkt.",
        "Die Gründe sind folgende: die fees for service entfallen.",
    ]


def test_a_footnote_cut_by_the_token_budget_is_still_found_whole() -> None:
    pieces = [
        PASSAGES[0],
        _passage(
            "2.4",
            "Tarifanpassung Auftragstaxe",
            "Die Auftragstaxe wird um 5 TP gesenkt. 6203.56,",
            k=1,
        ),
        _passage("2.4", "Tarifanpassung Auftragstaxe", "6203.60, 6204.56 1", k=2),
    ]
    sections, problems = sr.sections(pieces, NOTES)
    by_number = {s.number: s for s in sections}
    assert problems == []
    assert by_number["2.3"].names("6203.60")
    assert [s.text for s in by_number["2.4"].sentences] == [
        "Die Auftragstaxe wird um 5 TP gesenkt."
    ]


def test_a_footnote_that_cannot_be_bounded_stays_and_is_reported() -> None:
    notes = [sr.Footnote(1, 1, "6203.56, 9999.99", "2.3")]
    sections, problems = sr.sections(PASSAGES, notes)
    assert problems == [
        "Fussnote 1 (S. 1): im Seitentext nicht abgrenzbar, sie bleibt im Abschnitt, in dem sie "
        "auf der Seite steht"
    ]
    assert {s.number: s for s in sections}["2.4"].names("6203.56")


def _comparison():
    change = SimpleNamespace(field="tax_points", from_value="21.6", to_value="16.6")
    text = "Fachärztin oder Facharzt gemäss MedBG, SR 11.11). 3. Kostenübernahme"
    after = "Fachärztin oder Facharzt gemäss MedBG, SR 811.11). 3. Kostenübernahme"
    return SimpleNamespace(
        changed=[SimpleNamespace(tariff_code="4700", changes=[change])],
        added=[SimpleNamespace(tariff_code="1779")],
        removed=[],
        workbook_text=SimpleNamespace(
            positions=[
                SimpleNamespace(
                    tariff_code=code,
                    changes=[
                        SimpleNamespace(
                            column="Limitationen", from_text=text, to_text=after
                        )
                    ],
                )
                for code in ("6107.35", "6206.55")
            ]
        ),
    )


def _bag(code: str) -> str:
    return (
        code if "." in code and len(code.split(".")[1]) == 2 else f"{float(code):.2f}"
    )


def test_positions_with_the_same_edit_form_one_group_and_a_tax_point_change_its_own() -> (
    None
):
    groups = sr.change_groups(_comparison(), {"4700.00": "Auftragstaxe"}, _bag)
    assert [(g.gid, g.kind, g.positions) for g in groups] == [
        ("G1", "tax_points", ("4700.00",)),
        ("G2", "added", ("1779.00",)),
        ("G3", "text", ("6107.35", "6206.55")),
    ]
    assert (
        groups[0].line() == "G1 Position 4700.00 «Auftragstaxe»: Taxpunkte 21.6 → 16.6"
    )
    assert "SR 11.11)." in groups[2].before and "SR 811.11)." in groups[2].after


def _section() -> sr.Section:
    return sr.Section(
        edition="2026-07-01",
        document_sha256="cd" * 32,
        source_url=None,
        number="4.1",
        title="Diverse Änderungen",
        sentences=(
            sr.Sentence(
                "S1",
                8,
                "In der AL wurden verschiedene redaktionelle Änderungen vorgenommen:",
            ),
            sr.Sentence(
                "S2",
                8,
                "In einigen Positionen fehlte die Ziffer 8 in den Verweisen auf das MedBG; SR 811.11.",
            ),
            sr.Sentence(
                "S3",
                8,
                "Der Tarif der Position 4700.00 wird von 21.6 TP auf 17.6 TP gesenkt.",
            ),
        ),
    )


def test_an_answer_keeps_only_offered_groups_and_known_sentences() -> None:
    groups = sr.change_groups(_comparison(), {}, _bag)
    answer = json.dumps(
        {
            "zuordnungen": [
                {"gruppen": ["G3"], "aenderung": ["S2", "S9"], "grund": ["S2"]},
                {"gruppen": ["G7"], "aenderung": [], "grund": ["S1"]},
            ]
        }
    )
    links, problems = sr.parse(answer, _section(), groups)
    assert links == [sr.Link("G3", ("S2",), ("S2",))]
    assert problems == [
        "unbekannte Sätze ['S9'] verworfen",
        "unbekannte Gruppe 'G7' verworfen",
    ]
    with pytest.raises(ValueError):
        sr.parse('{"gruppen": []}', _section(), groups)


def test_one_entry_may_serve_several_groups_and_entries_of_a_group_merge() -> None:
    groups = sr.change_groups(_comparison(), {}, _bag)
    answer = json.dumps(
        {
            "zuordnungen": [
                {"gruppen": ["G1", "G3"], "aenderung": ["S3"], "grund": []},
                {"gruppen": ["G3"], "aenderung": [], "grund": ["S2"]},
            ]
        }
    )
    links, problems = sr.parse(answer, _section(), groups)
    assert links == [sr.Link("G1", ("S3",), ()), sr.Link("G3", ("S3",), ("S2",))]
    assert problems == []


def test_a_reading_retries_an_unusable_answer_and_a_failed_one_says_why() -> None:
    groups = sr.change_groups(_comparison(), {}, _bag)
    answers = iter(
        [
            "kein JSON",
            json.dumps(
                {
                    "zuordnungen": [
                        {"gruppen": ["G3"], "aenderung": ["S2"], "grund": ["S2"]}
                    ]
                }
            ),
        ]
    )
    usage = {"prompt_tokens": 100, "output_tokens": 10, "seconds": 1.0}
    reading = sr.read_section(
        _section(),
        groups,
        lambda _: (next(answers), usage),
        model="m",
        edition_label="x",
    )
    assert (reading.status, reading.attempts, reading.prompt_tokens) == ("read", 2, 200)
    assert reading.links == (sr.Link("G3", ("S2",), ("S2",)),)
    failed = sr.read_section(
        _section(), groups, lambda _: ("[]", usage), model="m", edition_label="x"
    )
    assert failed.status == "failed" and failed.links == ()
    assert failed.cache_key == reading.cache_key  # the same section, groups and model


def test_the_prompt_lists_the_groups_before_the_section_and_names_the_numbered_ones() -> (
    None
):
    groups = sr.change_groups(_comparison(), {}, _bag)
    text = sr.prompt("zwischen A und B", _section(), groups)
    assert text.index("G3 2 Positionen") < text.index("ABSCHNITT 4.1")
    assert "S3 (S. 8): Der Tarif der Position 4700.00" in text
    assert "(aus dem Text ermittelt): G1" in text


def test_a_sentence_naming_only_other_positions_is_no_reason_for_a_group() -> None:
    groups = sr.change_groups(_comparison(), {}, _bag)
    section = _section()
    # the model gives the 4700.00 sentence (S3) as the reason of the MedBG edit (G3)
    read = sr.Reading(
        section.key,
        "k",
        "m",
        sr.PROMPT_VERSION,
        "read",
        (sr.Link("G3", ("S2",), ("S3",)),),
    )
    medbg = sr.reasons(groups, [section], [read])["6107.35"][0]
    assert medbg.status == "not_found"
    assert [q.sid for q in medbg.statements] == ["S2"] and medbg.reasons == []
    assert medbg.dropped == [
        "Satz 4.1/S3 verworfen: nennt nur andere Positionen (4700.00)"
    ]


def test_each_section_is_asked_about_the_groups_it_names_or_contains_and_the_rest() -> (
    None
):
    groups = sr.change_groups(_comparison(), {}, _bag)
    other = sr.Section(
        "2026-07-01",
        "cd" * 32,
        None,
        "2.5",
        "Neugeborenen-Screening",
        (sr.Sentence("S1", 6, "Der Tarif der Position 1368.00 steigt."),),
    )
    asked = sr.candidates([_section(), other], groups)
    # 4.1 names 4700.00 (G1) and contains 811.11, a word of the MedBG edit (G3); 1779.00 (G2)
    # stands nowhere, so every section is asked about it.
    assert [g.gid for g in asked[_section().key]] == ["G1", "G3", "G2"]
    assert [g.gid for g in asked[other.key]] == ["G2"]


def test_reasons_tell_named_from_content_links_conflicts_and_unread_sections() -> None:
    groups = sr.change_groups(_comparison(), {}, _bag)
    section = _section()
    read = sr.Reading(
        section.key,
        "k",
        "m",
        sr.PROMPT_VERSION,
        "read",
        (sr.Link("G3", ("S2",), ("S2",)), sr.Link("G1", ("S3",), ())),
    )
    found = sr.reasons(groups, [section], [read])
    medbg = found["6107.35"][0]
    assert (medbg.status, medbg.linked_by) == ("documented", "content")
    assert medbg.reasons[0].text.startswith("In einigen Positionen fehlte die Ziffer 8")
    assert (medbg.reasons[0].page, medbg.reasons[0].section) == (8, "4.1")
    tax = found["4700.00"][0]
    assert tax.status == "conflicting"
    assert "21.6 → 17.6" in tax.detail and "amtlich 21.6 → 16.6" in tax.detail
    assert found["1779.00"][0].status == "not_found"
    unread = sr.reasons(
        groups,
        [section],
        [
            read,
            sr.Reading("2026-07-01/s2.1", "k2", "m", "v", "failed", offered=("G2",)),
        ],
    )
    assert unread["1779.00"][0].status == "error"
    assert sr.position_status(found["4700.00"]) == "conflicting"
    assert sr.position_status(found["6107.35"]) == "documented"
