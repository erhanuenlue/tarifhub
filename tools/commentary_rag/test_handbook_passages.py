"""Offline tests for the handbook cut (handbook_passages.py).

Most tests hand the cut the text of synthetic pages as ``pdftotext -layout`` prints them (leading
spaces are the printed indentation); one writes a small real PDF with placed lines, so the layout
extraction runs end to end. Token counts come from a stand-in counter (one token per word).
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import handbook_passages as hp
from tarifhub_ingest.ingestion import manifest as manifest_io

EDITION = "handbuch-v2.0"
BUDGET = 60


def words(text: str) -> int:
    """Stand-in token counter: one token per whitespace-separated word."""

    return len(text.split())


TITLE_PAGE = [
    "      HANDBUCH ZUR",
    "      ANALYSENLISTE",
    "Version 2.0",
    "Ausgabe vom 1. Juli 2026",
]
TOC_PAGE = [
    "Inhaltsübersicht",
    "1      Einleitung ........................................ 3",
    "2      Regeln ............................................ 3",
    "   2.1     Taxen der Laboratorien ........................ 3",
    "   2.2     Bedingungen für die Übernahme von Analysen durch die",
    "   OKP (Territorialität) ................................. 4",
    "3      Abkürzungen der In-",
    "vitro-Diagnostik ......................................... 4",
    "                                                            2",
]
BODY_3 = [
    "1 Einleitung",
    "Dieses Handbuch ist eine Hilfe zur Anwendung der Analysenliste.",
    "2 Regeln",
    "Die Regeln gelten für alle Positionen.",
    "           0   Generelle Methoden",
    "           3   Abkürzungen der Liste",
    "2.1       Taxen der Laboratorien",
    "2.1.1     Auftragstaxe (4700.00)",
    "Die Auftragstaxe wird pro Auftrag verrechnet 1.",
    "        1",
    "Als Laboratorien gelten Praxislaboratorien.",
    "2.1.2     Präsenztaxe (4707.00) für Analysen im Rahmen der",
    "          Grundversorgung",
    "Die Präsenztaxe wird pro Tag verrechnet.",
    "1",
    " Faktenblatt: Schnelle Analysen, abrufbar unter www.bag.admin.ch",
    "                                                            3",
]
BODY_4 = [
    "2.2   Bedingungen für die Übernahme von Analysen durch die",
    "      OKP (Territorialität)",
    "Die OKP übernimmt nur Leistungen in der Schweiz.",
    "36 Abs. 2 KVV gilt auch.",
    "3 Abkürzungen der In-vitro-Diagnostik",
    "Die Abkürzungen werden in der AL erläutert.",
    "2",
    "Siehe www.bag.admin.ch > Analysenliste.",
    "                                                            4",
]


def text_pages(*pages: list[str]) -> list[str]:
    return ["\n".join(lines) + "\n" for lines in pages]


def document(path: str = "data/raw/bag/al/Handbuch.pdf") -> manifest_io.ManifestDocument:
    return manifest_io.ManifestDocument(kind="handbook_pdf", path=path, sha256="0" * 64)


def cut(*pages: list[str], budget: int = BUDGET):
    return hp.cut(EDITION, document(), "0" * 64, text_pages(*pages), words, budget)


def test_the_handbook_is_cut_by_the_headings_its_table_of_contents_lists():
    result = cut(TITLE_PAGE, TOC_PAGE, BODY_3, BODY_4)

    assert result.problems == []
    assert [(p.passage_id, p.section, p.page_label) for p in result.passages] == [
        (f"{EDITION}/p3/s1/1", "1", "3"),
        (f"{EDITION}/p3/s2/1", "2", "3"),
        (f"{EDITION}/p3/s2.1.1/1", "2.1.1", "3"),
        (f"{EDITION}/p3/s2.1.2/1", "2.1.2", "3"),
        (f"{EDITION}/p3/fn1", None, "3"),
        (f"{EDITION}/p4/s2.2/1", "2.2", "4"),
        (f"{EDITION}/p4/s3/1", "3", "4"),
        (f"{EDITION}/p4/fn2", None, "4"),
    ]
    by_id = {p.passage_id.split("/", 1)[1]: p for p in result.passages}
    # a list at the margin of a section that begins with a number is its text, not a heading
    assert by_id["p3/s2/1"].text == (
        "2 Regeln Die Regeln gelten für alle Positionen. 0 Generelle Methoden "
        "3 Abkürzungen der Liste"
    )
    # a heading without text of its own joins the text it heads, as in the commentaries
    assert by_id["p3/s2.1.1/1"].text.startswith(
        "2.1 Taxen der Laboratorien 2.1.1 Auftragstaxe (4700.00)"
    )
    # an indented lone number (a paragraph's mark) is text; the footnote is its own passage
    assert "verrechnet 1. 1 Als Laboratorien" in by_id["p3/s2.1.1/1"].text
    assert by_id["p3/fn1"].text == (
        "Faktenblatt: Schnelle Analysen, abrufbar unter www.bag.admin.ch"
    )
    assert (by_id["p3/fn1"].section_title, by_id["p3/fn1"].split) == (None, "footnote")
    # a title set over two lines continues in its title's column
    assert by_id["p3/s2.1.2/1"].section_title == (
        "Präsenztaxe (4707.00) für Analysen im Rahmen der Grundversorgung"
    )
    assert by_id["p4/s2.2/1"].section_title == (
        "Bedingungen für die Übernahme von Analysen durch die OKP (Territorialität)"
    )
    # a line at the margin that begins with a number out of order is text
    assert by_id["p4/s2.2/1"].text.endswith("36 Abs. 2 KVV gilt auch.")
    assert by_id["p4/s3/1"].section_title == "Abkürzungen der In-vitro-Diagnostik"
    assert [(e.page, e.reason) for e in result.excluded] == [
        (1, corpus.FRONT_MATTER),
        (2, corpus.TABLE_OF_CONTENTS),
    ]
    assert result.title == "HANDBUCH ZUR ANALYSENLISTE Version 2.0 Ausgabe vom 1. Juli 2026"
    assert all(p.tokens == words(p.text) for p in result.passages)
    assert all(p.text_sha256 == hashlib.sha256(p.text.encode()).hexdigest() for p in result.passages)


def test_the_table_of_contents_entries_are_read_with_their_printed_pages():
    pages = [hp._lines(page) for page in text_pages(TITLE_PAGE, TOC_PAGE, BODY_3)]

    entries, toc_pages, problems = hp._toc(pages)

    assert problems == [] and toc_pages == [2]
    assert [(e.number, e.title, e.page) for e in entries] == [
        ("1", "Einleitung", 3),
        ("2", "Regeln", 3),
        ("2.1", "Taxen der Laboratorien", 3),
        ("2.2", "Bedingungen für die Übernahme von Analysen durch die OKP (Territorialität)", 4),
        ("3", "Abkürzungen der In-vitro-Diagnostik", 4),
    ]


def test_a_heading_the_body_lacks_refuses_the_cut():
    body = [line for line in BODY_4 if not line.startswith("3 Abkürzungen")]

    result = cut(TITLE_PAGE, TOC_PAGE, BODY_3, body)

    assert any("3 Abkürzungen der In-vitro-Diagnostik" in p for p in result.problems)


def test_a_heading_on_another_page_than_its_entry_names_refuses_the_cut():
    toc = [line.replace("OKP (Territorialität) ................................. 4",
                        "OKP (Territorialität) ................................. 3")
           for line in TOC_PAGE]

    result = cut(TITLE_PAGE, toc, BODY_3, BODY_4)

    assert any("2.2" in p and "page 3" in p for p in result.problems)


def test_a_heading_whose_words_differ_from_its_entry_is_not_taken():
    body = ["2.2   Bedingungen für andere Leistungen", *BODY_4[2:]]

    result = cut(TITLE_PAGE, TOC_PAGE, BODY_3, body)

    assert any("2.2" in p for p in result.problems)
    assert not any(p.section == "2.2" for p in result.passages)


def test_a_document_without_a_table_of_contents_is_refused():
    result = cut(TITLE_PAGE, BODY_3)

    assert result.passages == [] and any("table of contents" in p for p in result.problems)


def test_a_section_over_the_budget_is_split_at_sentences_and_never_shortened():
    long = [
        "1 Einleitung",
        *(f"Satz {n} der Einleitung hat genau neun Wörter hier." for n in range(1, 7)),
        "2 Regeln",
        "Kurz.",
        "                                                            3",
    ]
    body_4 = ["2.2   Bedingungen für die Übernahme von Analysen durch die",
              "      OKP (Territorialität)", "Text.", "3 Abkürzungen der In-vitro-Diagnostik",
              "Text.", "                                                            4"]
    toc = [line for line in TOC_PAGE if "2.1" not in line]

    result = cut(TITLE_PAGE, toc, long, body_4, budget=20)

    assert result.problems == []
    intro = [p for p in result.passages if p.section == "1"]
    assert [p.split for p in intro] == ["sentence"] * len(intro) and len(intro) > 1
    assert all(p.tokens <= 20 for p in intro)
    whole = corpus.normalize(" ".join(long[:7]))
    assert " ".join(p.text for p in intro) == whole


def test_a_piece_over_the_budget_refuses_instead_of_being_truncated():
    toc = [
        "Inhaltsübersicht",
        "1      Einleitung ........................................ 3",
        "2      Regeln ............................................ 3",
        "                                                            2",
    ]
    body = ["1 Einleitung", "Wort Wort " + "Überlänge" * 40, "2 Regeln", "Kurz.",
            "                                                            3"]

    def letters(text: str) -> int:  # a long word costs many tokens, as with a real tokenizer
        return sum(len(word) // 10 + 1 for word in text.split())

    result = hp.cut(EDITION, document(), "0" * 64, text_pages(TITLE_PAGE, toc, body), letters, 20)

    assert any("37 tokens in one word, over the token budget 20" in p for p in result.problems)
    assert not any("Überlänge" in p.text for p in result.passages)


def test_a_printed_page_number_that_is_not_the_page_refuses():
    body = [*BODY_3[:-1], "                                                            7"]

    result = cut(TITLE_PAGE, TOC_PAGE, body, BODY_4)

    assert any("printed as '7'" in p for p in result.problems)


def make_layout_pdf(pages: list[list[tuple[int, str]]]) -> bytes:
    """A minimal PDF whose lines stand at the given x positions (points), top to bottom."""

    def esc(line: str) -> bytes:
        raw = line.encode("cp1252")
        return raw.replace(b"\\", b"\\\\").replace(b"(", b"\\(").replace(b")", b"\\)")

    page_ids = [4 + 2 * i for i in range(len(pages))]
    kids = " ".join(f"{p} 0 R" for p in page_ids)
    objects = {
        1: b"<< /Type /Catalog /Pages 2 0 R >>",
        2: f"<< /Type /Pages /Kids [{kids}] /Count {len(pages)} >>".encode(),
        3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Courier /Encoding /WinAnsiEncoding >>",
    }
    for pid, lines in zip(page_ids, pages, strict=True):
        body = b"BT /F1 10 Tf " + b" ".join(
            f"1 0 0 1 {x} {790 - 14 * n} Tm ".encode() + b"(" + esc(text) + b") Tj"
            for n, (x, text) in enumerate(lines)
        ) + b" ET"
        objects[pid] = (
            "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R >> >> /Contents {pid + 1} 0 R >>"
        ).encode()
        objects[pid + 1] = f"<< /Length {len(body)} >>\nstream\n".encode() + body + b"\nendstream"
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
    out += f"trailer\n<< /Size {size} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    return bytes(out)


HANDBOOK_PDF_PAGES = [
    [(56, "HANDBUCH ZUR ANALYSENLISTE"), (56, "Version 2.0"), (56, "Ausgabe vom 1. Juli 2026")],
    [
        (56, "Inhaltsübersicht"),
        (56, "1 Einleitung ........................ 3"),
        (56, "2 Taxen der Laboratorien ............ 3"),
        (530, "2"),
    ],
    [
        (56, "1 Einleitung"),
        (56, "Dieses Handbuch ist eine Hilfe zur Anwendung der Analysenliste."),
        (56, "2 Taxen der Laboratorien"),
        (56, "Die Auftragstaxe 4700.00 wird pro Auftrag verrechnet."),
        (110, "1"),
        (56, "Als Laboratorien gelten Praxislaboratorien."),
        (56, "1"),
        (60, "Faktenblatt: Schnelle Analysen."),
        (530, "3"),
    ],
]


def make_handbook_pdf(pages: list[list[tuple[int, str]]] = HANDBOOK_PDF_PAGES) -> bytes:
    """A small handbook PDF: a title page, a table of contents and one page of two sections."""

    return make_layout_pdf(pages)


def test_a_handbook_pdf_is_read_in_layout_and_cut_end_to_end():
    import shutil  # noqa: PLC0415

    data = make_handbook_pdf()
    pages, problem = hp.extract_pages(shutil.which("pdftotext"), data)
    assert problem is None and len(pages) == 3

    result = hp.cut(EDITION, document(), hashlib.sha256(data).hexdigest(), pages, words, BUDGET)

    assert result.problems == []
    assert [(p.passage_id.split("/", 1)[1], p.section) for p in result.passages] == [
        ("p3/s1/1", "1"),
        ("p3/s2/1", "2"),
        ("p3/fn1", None),
    ]
    assert result.passages[1].text == (
        "2 Taxen der Laboratorien Die Auftragstaxe 4700.00 wird pro Auftrag verrechnet. 1 "
        "Als Laboratorien gelten Praxislaboratorien."
    )
    assert result.passages[2].text == "Faktenblatt: Schnelle Analysen."


def test_the_cut_names_its_own_source_hash():
    assert hp.source_sha256() == hashlib.sha256(Path(hp.__file__).read_bytes()).hexdigest()


@pytest.mark.parametrize("label", ["", "                                   x"])
def test_a_page_without_a_printed_number_has_no_label(label):
    body = [*BODY_3[:-1], label] if label else BODY_3[:-1]
    result = cut(TITLE_PAGE, TOC_PAGE, body, BODY_4)

    # the TOC names page 3 for its first three entries: without a printed number the page
    # cannot be checked against it, which refuses
    assert any("no printed page number" in p for p in result.problems)
