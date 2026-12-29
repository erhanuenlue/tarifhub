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

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_evidence as ev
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
    notes = sr.footnotes(pdf.read_bytes())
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


def test_a_change_s_label_leaves_out_a_designation_that_holds_a_colon() -> None:
    # 1374.00: cut at the line's first ": ", the console showed «Erythrozyten, ...»: Taxpunkte 13.1 → 11.8
    name = "Hämatogramm V: Erythrozyten, Hämoglobin, Hämatokrit"
    before, after = "Kapitel 4: „Bonnes Pratiques“ 2014", "Kapitel 4: „Bonnes Pratiques“ 2026"
    groups = [
        sr.ChangeGroup("G1", "tax_points", "tax_points", "13.1", "11.8", ("1374.00",), name),
        sr.ChangeGroup("G2", "added", None, None, None, ("1779.00",), name),
        sr.ChangeGroup("G3", "removed", None, None, None, ("1780.00",), name),
        sr.ChangeGroup("G4", "field", "unit", "a: b", "c", ("1781.00",), name),
        sr.ChangeGroup("G5", "text", "Bemerkungen", before, after, ("1782.00",), name, "2014", "2026"),
    ]
    found = sr.reasons(groups, [], [])
    assert {code: item.label for code, (item,) in found.items()} == {
        "1374.00": "Taxpunkte 13.1 → 11.8",
        "1779.00": "neu in die Analysenliste aufgenommen",
        "1780.00": "aus der Analysenliste gestrichen",
        "1781.00": "unit: «a: b» → «c»",
        "1782.00": f"Spalte Bemerkungen: entfernt «2014», eingefügt «2026» (vorher «{before}» nachher «{after}»)",
    }
    # the line the model reads keeps the designation and every byte
    assert groups[0].line() == f"G1 Position 1374.00 «{name}»: Taxpunkte 13.1 → 11.8"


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


def test_the_model_answers_in_the_schema_from_the_first_token_and_a_lost_answer_is_named() -> None:
    """Ollama 0.40.10 on /api/chat lets the reader's model write a free block before the answer, also
    with ``think`` false; the whole answer can then end in the thinking field. /api/generate holds the
    schema from the first token. The names of the schema go out in the order /api/chat gave them."""
    asked, replies = [], [
        {"response": "", "thinking": "Satz fuer Satz", "done_reason": "length"},
        {"response": '{"zuordnungen": []}', "done_reason": "stop"},
        {"response": '{"zuordnungen": [', "done_reason": "length"},
        {"response": " ", "done_reason": "stop"},
    ]

    def ollama(request: httpx.Request) -> httpx.Response:
        asked.append((request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"eval_count": 7, **replies[len(asked) - 1]})

    reader = sr.OllamaReader("http://ollama.test", "m", transport=httpx.MockTransport(ollama))
    groups = sr.change_groups(_comparison(), {}, _bag)
    second, failed = (
        sr.read_section(_section(), groups, reader, model=reader.model_id, edition_label="x")
        for _ in range(2)
    )
    path, body = asked[0]
    assert path == "/api/generate" and body["think"] is False and "messages" not in body
    assert body["prompt"] == sr.prompt("x", _section(), groups)
    assert body["format"] == sr.SCHEMA
    entry = body["format"]["properties"]["zuordnungen"]["items"]["properties"]
    assert list(entry) == ["aenderung", "grund", "gruppen"]
    assert body["options"]["num_predict"] == 4096
    assert (second.status, second.attempts) == ("read", 2)
    assert "empty (stop length, 7 tokens, 14 characters in the thinking field)" in second.problems[0]
    assert failed.status == "failed"
    assert (second.output_tokens, failed.output_tokens) == (14, 14)  # a lost answer was computed too
    assert "cut (stop length, 7 tokens, 0 characters" in failed.problems[0]
    assert "empty (stop stop, 7 tokens, 0 characters" in failed.problems[1]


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
    # described, not documented: the sentence states the change, the linked reason was dropped
    # (Erhan's decision of 2026-12-03: a restatement alone establishes no rationale)
    assert medbg.status == "described"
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


# --------------------------------------------------------------------------- #
# Roles of the sentences a reading links (Erhan's decisions of 2026-12-03): the official change
# comes from the records; a sentence of the commentary describes the change, gives its direct
# rationale, gives background, or says from when it applies. Real sentences of the July 2026
# commentary, numbered as the import numbers them.
# --------------------------------------------------------------------------- #

JUL = "2026-07-01"
DOC = "fe" * 32


def _july(number: str, title: str, sentences: list[tuple[str, int, str]]) -> sr.Section:
    return sr.Section(
        JUL,
        DOC,
        None,
        number,
        title,
        tuple(sr.Sentence(sid, page, text) for sid, page, text in sentences),
    )


S2_1 = _july(
    "2.1",
    "Position 1779.00 Placental Growth Factor (PlGF) für den Ersttrimestertest auf",
    [
        (
            "S5",
            3,
            "Das EDI hat entschieden, dass die Kosten für den Ersttrimestertest auf "
            "Präeklampsie von der obligatorischen Krankenpflegeversicherung (OKP) übernommen werden, "
            "weshalb der Test nun in Artikel 13 Buchstabe bquater KLV aufgeführt ist.",
        ),
        (
            "S10",
            3,
            "Die Position 1779.00 ist nicht kumulierbar mit der Position 1777.00 «Soluble "
            "fms-like Tyrosinkinase-1Receptor / Placental Growth Factor Ratio (sFlt-1 / PlGF)», die "
            "bei klinischem Verdacht auf Präeklampsie und zur Verlaufskontrolle bei manifester "
            "Präeklampsie ab der 20. Schwangerschaftswoche vorgesehen ist.",
        ),
        (
            "S11",
            3,
            "Sie ist auch nicht mit der Position 1474.10 «Zytokine/Adhäsionsmoleküle/"
            "-Rezeptoren/-Inhibitoren» kumulierbar.",
        ),
        (
            "S12",
            3,
            "Die Position 1474.10 kann nicht mehr für PlGF zu Lasten der OKP verrechnet "
            "werden.",
        ),
        ("S14", 3, "Diese Änderungen treten per 1. Juli 2026 in Kraft."),
    ],
)
S2_4 = _july(
    "2.4",
    "Tarifanpassung Analysenliste aufgrund Empfehlung Runder Tisch Kostendämpfung",
    [
        (
            "S3",
            4,
            "In diesem Zusammenhang empfiehlt der Runde Tisch Kostendämpfung, den Tarif "
            "der Auftragstaxe zu überprüfen und entsprechend anzupassen, etwa mittels einer Reduktion "
            "per 1. Juli 2026 um CHF 10.-, um sicherzustellen, dass der Verzicht auf «fees for "
            "service» nicht zu höheren Entschädigungen der Laboratorien führt.",
        ),
        (
            "S5",
            4,
            "Nach Anhören der zuständigen ausserparlamentarischen Kommission (EAMGK-AL) hat "
            "das EDI entschieden, den Vorschlag aufzunehmen, die Umsetzung jedoch verursachergerechter "
            "zu gestalten: mittels Kürzung des Tarifs der Auftragstaxe um CHF 5.-, was zu Einsparungen "
            "von rund CHF 42,5 Millionen führt, sowie mittels Kürzung der Tarife der 10 "
            "umsatzstärksten Analysepositionen, was ebenfalls zu Einsparungen von rund CHF 42,5 "
            "Millionen führt.",
        ),
    ],
)
S2_5 = _july(
    "2.5",
    "Position 1368.00 « Neugeborenen-Screening auf Phenylketonurie, Galaktosämie,",
    [
        (
            "S7",
            6,
            "Das Neugeborenen-Screening Labor kann pro Auftrag je einmal die Position "
            "1368.00 zu 59.4 TP sowie die Position 4700.00 «Auftragstaxe» zu 21.6 TP zulasten der OKP "
            "verrechnen, was einer totalen Vergütung von CHF 81.- pro Analyse entspricht.",
        ),
        (
            "S8",
            6,
            "Der Runde Tisch zur Kostendämpfung im Gesundheitswesen hat empfohlen, die "
            "Auftragstaxe um CHF 10.- zu reduzieren und so CHF 85 Millionen jährlich einzusparen "
            "(Medienmitteilung vom 27. Oktober 2025 4).",
        ),
        (
            "S12",
            6,
            "Ein erhöhter Aufwand beim Neugeborenen-Screening bezüglich der Auftragstaxe "
            "scheint plausibel, jedoch nicht quantifizierbar: Neugeborene müssen für eine einmalige "
            "Analyse erfasst werden und haben häufig noch keine Vor- und manchmal keinen endgültigen "
            "Nachnamen, was zu Rückfragen führt.",
        ),
        (
            "S14",
            6,
            "Die Geburtenzahlen lagen gemäss Bundesamt für Statistik im Jahr 2019 bei rund "
            "86'000 Lebendgeburten und 2024 bei rund 78'000 Lebendgeburten.",
        ),
        (
            "S15",
            6,
            "Mit sinkenden Geburtenzahlen steigen die Kosten pro Analyse für das "
            "Neugeborenen-Screening Labor.",
        ),
        (
            "S16",
            6,
            "Nach Anhörung des Ausschusses Analysenliste der Eidgenössischen Kommission "
            "für Analysen, Mittel und Gegenstände (EAMGK-AL) hat das EDI entschieden, den Tarif der "
            "Auftragstaxe um 5 TP und die Tarife der 10 umsatzstärksten Analysepositionen um 10, bzw. "
            "20% zu reduzieren.",
        ),
        (
            "S17",
            6,
            "Basierend auf dem per 1. Juli 2025 in Kraft getretenen plausibilisierten "
            "Tarif von 59.4 TP für die Position 1368.00 sowie dem ursprünglichen Tarif von 21.6 TP "
            "für 4700.00, wird die gesamte Vergütung für das Neugeborenen-Screening Schweiz "
            "beibehalten, indem der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht "
            "wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird.",
        ),
        ("S22", 7, "Diese Änderung tritt per 1. Juli 2026 in Kraft."),
    ],
)
S2_6 = _july(
    "2.6",
    "Handbuch zur Analysenliste: Aktualisierung",
    [
        (
            "S3",
            7,
            "Das EDI hat beschlossen es zu revidieren (Version 2.0), um den geltenden "
            "gesetzlichen Vorgaben und der geltenden Verwaltungspraxis Rechnung zu tragen.",
        ),
        ("S4", 7, "Die Änderungen treten per 1. Juli 2026 in Kraft."),
    ],
)
S4_1 = _july(
    "4.1",
    "Diverse Änderungen",
    [
        (
            "S1",
            8,
            "In der AL wurden verschiedene redaktionelle Änderungen vorgenommen:",
        ),
        (
            "S2",
            8,
            "In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8 in den "
            "Verweisen auf das Bundesgesetz vom 23. Juni 2006 über die universitären "
            "Medizinalberufe (Medizinalberufegesetz, MedBG; SR 811.11).",
        ),
        ("S7", 8, "Die Änderungen treten per 1. Juli 2026 in Kraft."),
    ],
)

AUFTRAGSTAXE = sr.ChangeGroup(
    "G12", "tax_points", "tax_points", "21.6", "16.6", ("4700.00",), "Auftragstaxe"
)
KUMULIERBARKEIT = sr.ChangeGroup(
    "G21",
    "text",
    "Kumulierbarkeit",
    "Nicht kumulierbar mit 1525.00 und 1526.00",
    "Nicht kumulierbar mit 1525.00, 1526.00 und 1779.00",
    ("1474.10",),
    "Zytokine/Adhäsionsmoleküle/-Rezeptoren/-Inhibitoren",
    "1525.00 und 1526.00",
    "1525.00 1526.00 und 1779.00",
)
PLGF = sr.ChangeGroup(
    "G24",
    "text",
    "Limitationen",
    "",
    "Nicht zur Bestimmung des Placental Growth Factors (PlGF) zum Screening auf Präeklampsie "
    "im ersten Trimester bei asymptomatischen Schwangeren.",
    ("1474.10",),
    "Zytokine/Adhäsionsmoleküle/-Rezeptoren/-Inhibitoren",
    "",
    "Nicht zur Bestimmung des Placental Growth Factors (PlGF) zum Screening auf Präeklampsie "
    "im ersten Trimester bei asymptomatischen Schwangeren",
)
MEDBG = sr.ChangeGroup(
    "G22",
    "text",
    "Limitationen",
    "…(Medizinalberufegesetz, MedBG, SR 11.11).",
    "…(Medizinalberufegesetz, MedBG, SR 811.11).",
    ("6107.35", "6107.40"),
    None,
    "11.11)",
    "811.11)",
)
BONNES_PRATIQUES = sr.ChangeGroup(
    "G14",
    "text",
    "Bemerkungen",
    "„Bonnes Pratiques“ vom Dezember 2014 der Schweizerischen Gesellschaft für Medizinische "
    "Genetik (SGMG)",
    "Kapiteln 4 bis 8 der „Bonnes Pratiques“ der Schweizerischen Gesellschaft für Medizinische "
    "Genetik (SGMG) Version 2 vom Januar 2026",
    ("6203.56", "6203.60"),
    None,
    "„Bonnes Pratiques“ vom Dezember 2014 der Schweizerischen Gesellschaft für Medizinische "
    "Genetik (SGMG)",
    "Kapiteln 4 bis 8 der „Bonnes Pratiques“ der Schweizerischen Gesellschaft für Medizinische "
    "Genetik (SGMG) Version 2 vom Januar 2026",
)
OUI = sr.ChangeGroup(
    "G18",
    "text",
    "Gynäkologie und Geburtshilfe",
    "Oui",
    "Ja",
    ("1762.00",),
    "Zell-/Zellbestandteil- Separation (Percoll-Test)",
    "Oui",
    "Ja",
)


def _read(section: sr.Section, *links: sr.Link) -> sr.Reading:
    return sr.Reading(section.key, "k", "m", sr.PROMPT_VERSION, "read", links)


def _sids(quotes) -> list[str]:
    return [q.sid for q in quotes]


def test_a_number_only_edit_is_grounded_in_its_immediate_context_and_states_the_change():
    # S11 names 1474.10; its "Sie" is the 1779.00 of S10, the number the edit inserted
    link = sr.Link("G21", ("S11",), ("S11",))
    assert sr.grounded(KUMULIERBARKEIT, S2_1, link) is None
    (item,) = sr.reasons([KUMULIERBARKEIT], [S2_1], [_read(S2_1, link)])["1474.10"]
    assert (item.status, item.linked_by) == ("described", "context")
    assert _sids(item.statements) == ["S11"] and item.reasons == []
    assert "nennt aber keinen Grund" in item.detail


def test_a_restatement_alone_is_no_rationale():
    link = sr.Link("G24", ("S12",), ("S12",))
    (item,) = sr.reasons([PLGF], [S2_1], [_read(S2_1, link)])["1474.10"]
    assert item.status == "described"
    assert _sids(item.statements) == ["S12"] and item.reasons == []


def test_one_sentence_may_describe_a_correction_and_give_its_reason_by_content():
    link = sr.Link("G22", ("S2",), ("S2",))
    found = sr.reasons([MEDBG], [S4_1], [_read(S4_1, link)])
    item = found["6107.35"][0]
    assert (item.status, item.linked_by) == ("documented", "content")
    assert _sids(item.statements) == ["S2"] and _sids(item.reasons) == ["S2"]
    assert item.matched == ["811.11"]
    assert found["6107.40"][0].status == "documented"


def test_a_section_naming_the_designation_is_asked_about_the_change_and_grounds_it():
    asked = sr.candidates([S2_4, S2_6], [AUFTRAGSTAXE])
    assert [g.gid for g in asked[S2_4.key]] == ["G12"]
    assert asked[S2_6.key] == []
    link = sr.Link("G12", (), ("S3", "S5"))
    (item,) = sr.reasons([AUFTRAGSTAXE], [S2_4], [_read(S2_4, link)])["4700.00"]
    assert (item.status, item.linked_by) == ("documented", "designation")
    assert _sids(item.reasons) == ["S3", "S5"]


def test_in_another_position_s_section_only_a_sentence_naming_the_change_with_a_cue_is_rationale():
    link = sr.Link("G12", ("S17",), ("S7", "S8", "S12", "S14", "S15", "S16", "S22"))
    (item,) = sr.reasons([AUFTRAGSTAXE], [S2_5], [_read(S2_5, link)])["4700.00"]
    assert item.status == "documented"
    assert _sids(item.statements) == ["S17"]
    assert _sids(item.reasons) == ["S8", "S16"]
    assert _sids(item.background) == ["S7", "S12", "S14", "S15"]
    assert _sids(item.validity) == ["S22"]


def test_a_date_only_sentence_is_validity_never_a_reason():
    link = sr.Link("G22", ("S2",), ("S7",))
    (item,) = sr.reasons([MEDBG], [S4_1], [_read(S4_1, link)])["6107.35"][:1]
    assert item.status == "described"
    assert _sids(item.validity) == ["S7"] and item.reasons == []


def test_an_unrelated_sentence_is_dropped_and_said_so():
    # the model links the handbook's "Version 2.0" to the new version of the Bonnes Pratiques
    link = sr.Link("G14", ("S3",), ("S3",))
    found = sr.reasons([BONNES_PRATIQUES], [S2_6, S4_1], [_read(S2_6, link)])
    item = found["6203.56"][0]
    assert item.status == "not_found"
    assert item.statements == [] and item.reasons == [] and item.background == []
    assert "kein Abschnitt des Kommentars bezieht sich" not in item.detail
    assert "Abschnitt 2.6" in item.detail


def test_a_genuinely_unresolved_change_stays_open():
    found = sr.reasons([OUI], [S2_1, S4_1], [_read(S2_1), _read(S4_1)])
    (item,) = found["1762.00"]
    assert item.status == "not_found"
    assert (
        item.detail == "kein Abschnitt des Kommentars bezieht sich auf diese Änderung"
    )


def test_a_position_with_changes_of_different_status_is_summarised_by_counts():
    found = sr.reasons(
        [KUMULIERBARKEIT, AUFTRAGSTAXE],
        [S2_1, S2_5],
        [
            _read(S2_1, sr.Link("G21", ("S11",), ("S11",))),
            _read(S2_5, sr.Link("G12", ("S17",), ("S8",))),
        ],
    )
    both = found["1474.10"] + found["4700.00"]
    assert sr.position_summary(both) == {
        "status": "mixed",
        "changes": 2,
        "counts": {"documented": 1, "described": 1},
    }
    assert sr.position_summary(found["4700.00"])["status"] == "documented"


def test_two_shared_words_do_not_carry_a_long_edit():
    # replay of 2 December: a background sentence of section 2.1 shares two of the eleven words of
    # 1474.10's new limitation; that is no link (three in ten are needed)
    section = _july(
        "2.1",
        "Position 1779.00 Placental Growth Factor (PlGF) für den Ersttrimestertest auf",
        [
            (
                "S3",
                3,
                "Dank der Früherkennung von Schwangeren mit Präeklampsie-Risiko kann der "
                "Schwangerschaftsverlauf für Mutter und Fötus verbessert werden.",
            ),
        ],
    )
    assert sr.mentions(PLGF, section, "S3") is None
    assert sr.mentions(MEDBG, S4_1, "S2") == ("content", ["811.11"])


# Review of 2026-12-03 (spec axis): background is told apart in every section, not only in another
# position's; a time limit is validity. Real sentences of section 2.5, the own section of 1368.00.
SCREENING_GROUP = sr.ChangeGroup(
    "G4",
    "tax_points",
    "tax_points",
    "59.4",
    "64.4",
    ("1368.00",),
    "Neugeborenen-Screening auf Phenylketonurie, Galaktosämie, Biotinidasemangel",
)
S2_5_OWN = _july(
    "2.5",
    "Position 1368.00 « Neugeborenen-Screening auf Phenylketonurie, Galaktosämie,",
    [
        (
            "S4",
            6,
            "Das Neugeborenen-Screening Labor am Universitäts-Kinderspital in Zürich hat am "
            "6. Dezember 2024 beantragt, dass der Tarif der Position 1368.00 «Neugeborenen-Screening» "
            "erhöht werde, da der damals gültige Tarif für die Position nicht kostendeckend sei.",
        ),
        (
            "S14",
            6,
            "Die Geburtenzahlen lagen gemäss Bundesamt für Statistik im Jahr 2019 bei rund "
            "86'000 Lebendgeburten und 2024 bei rund 78'000 Lebendgeburten.",
        ),
        (
            "S21",
            7,
            "Der Tarif der Position 1368.00 bleibt bis 30. Juni 2028 in Evaluation und muss "
            "im Rahmen der Tarifrevision der Analysenliste (transAL-2) basierend auf dem neuen "
            "Tarifmodell neu berechnet werden.",
        ),
        ("S22", 7, "Diese Änderung tritt per 1. Juli 2026 in Kraft."),
    ],
)


def test_in_the_position_s_own_section_too_a_rationale_needs_a_cue_and_a_time_limit_is_validity():
    link = sr.Link("G4", (), ("S4", "S14", "S21", "S22"))
    (item,) = sr.reasons([SCREENING_GROUP], [S2_5_OWN], [_read(S2_5_OWN, link)])[
        "1368.00"
    ]
    assert _sids(item.reasons) == ["S4"]  # "beantragt ..., da ... nicht kostendeckend"
    assert _sids(item.background) == ["S14"]  # birth numbers: background
    assert _sids(item.validity) == ["S21", "S22"]  # a time limit and the date in force


def test_a_deadline_is_not_said_to_tell_from_when_the_change_applies():
    """F09 of the review of 352d7ce: S21 names an evaluation period until 30 June 2028, S22 the
    date in force; each keeps the rule of the pattern that matched it."""
    link = sr.Link("G4", (), ("S4", "S14", "S21", "S22"))
    (item,) = sr.reasons([SCREENING_GROUP], [S2_5_OWN], [_read(S2_5_OWN, link)])[
        "1368.00"
    ]
    assert [(q.sid, q.rule) for q in item.validity] == [
        ("S21", "nennt eine Frist oder Evaluation («bis 30. Juni 2028»)"),
        ("S22", "sagt, ab wann die Änderung gilt"),
    ]


@pytest.mark.parametrize(
    ("text", "rules"),
    [
        ("Diese Änderung tritt per 1. Juli 2026 in Kraft.", ["sagt, ab wann die Änderung gilt"]),
        ("Die Aufnahme ist befristet.", ["nennt eine Frist oder Evaluation («befristet»)"]),
        (
            "Die Position bleibt in Evaluation.",
            ["nennt eine Frist oder Evaluation («in Evaluation»)"],
        ),
        (
            "Sie tritt per 1. Januar 2026 in Kraft und ist bis 31. Dezember 2027 befristet.",
            [
                "sagt, ab wann die Änderung gilt",
                "nennt eine Frist oder Evaluation («bis 31. Dezember 2027»)",
            ],
        ),
        ("Der Tarif wird von 59.4 TP auf 64.4 TP erhöht.", []),
    ],
)
def test_each_pattern_of_validity_gives_its_own_rule(text, rules):
    assert ev.validity_rules(text) == rules
    assert ev.is_validity(text) == bool(rules)  # the role stays the same
