"""Offline tests of the OCR comparison normalisers (tools/commentary_rag/ocr_compare/ocr_normalize.py).

The inputs are small copies of the real output shapes: pdftotext -bbox XHTML as poppler 26.02
writes it for page 25 of the July 2026 amendment (word boxes copied from that run), a
DoclingDocument export and PaddleOCR-VL parsing blocks.
"""

from __future__ import annotations

from ocr_normalize import (
    from_docling,
    from_pdftotext_bbox,
    from_pdftotext_layout,
    from_vl_blocks,
    lines_from_words,
    struck_in,
)
from ocr_scoring import Gold, score

GOLD = Gold(code="4700.00", old="21.6", new="16.6")

BBOX_P25 = """<doc>
  <page width="595.320000" height="841.920000">
    <word xMin="61.944450" yMin="74.467386" xMax="80.997091" yMax="82.909393">Pos.</word>
    <word xMin="62.664450" yMin="86.827396" xMax="95.224409" yMax="95.269403">4700.00</word>
    <word xMin="122.540098" yMin="74.467386" xMax="134.063113" yMax="82.909393">TP</word>
    <word xMin="109.580088" yMin="86.827396" xMax="127.147349" yMax="95.269403">21.6</word>
    <word xMin="129.740095" yMin="86.827396" xMax="147.224115" yMax="95.269403">16.6</word>
    <word xMin="158.535127" yMin="86.827396" xMax="209.110752" yMax="95.269403">Auftragstaxe</word>
    <word xMin="10.0" yMin="200.0" xMax="40.0" yMax="208.0">Pr&#228;zision &amp; Co</word>
  </page>
</doc>"""


def test_layout_text_keeps_non_empty_lines_and_offers_no_tables_strikes_or_boxes():
    got = from_pdftotext_layout(
        " Pos. Nr.   TP\n\n 4700.00     21.6 16.6   Auftragstaxe  \n"
    )
    assert got == {
        "lines": [" Pos. Nr.   TP", " 4700.00     21.6 16.6   Auftragstaxe"],
        "tables": None,
        "struck": None,
        "boxes": None,
    }


def test_bbox_words_become_lines_in_reading_order_with_word_boxes():
    got = from_pdftotext_bbox(BBOX_P25)
    assert got["lines"] == [
        "Pos. TP",
        "4700.00 21.6 16.6 Auftragstaxe",
        "Präzision & Co",
    ]
    assert got["boxes"][1] == {
        "text": "4700.00",
        "bbox": [62.66445, 86.827396, 95.224409, 95.269403],
        "level": "word",
    }
    assert got["tables"] is None and got["struck"] is None


def test_bbox_output_scores_the_row_and_the_citation_but_no_strike():
    got = score(
        from_pdftotext_bbox(BBOX_P25), GOLD, reference_box=[62.6, 86.8, 95.3, 95.3]
    )
    assert got["row"] == {"table": None, "line": True}
    assert got["citation"]["overlaps_reference"] is True
    assert got["association"] == "order-only"


def test_words_slightly_off_the_baseline_still_join_their_line():
    words = [
        {"text": "b", "bbox": [20.0, 10.6, 30.0, 18.6]},
        {"text": "a", "bbox": [0.0, 10.0, 10.0, 18.0]},
        {"text": "c", "bbox": [0.0, 30.0, 10.0, 38.0]},
    ]
    assert lines_from_words(words) == ["a b", "c"]


def test_strike_markup_in_markdown_and_html_is_read_as_struck():
    assert struck_in("4700.00 ~~21.6~~ 16.6") == ["21.6"]
    assert struck_in(
        "<td><del>21.6</del> 16.6</td><s>59.4</s><strike> 1.0 </strike>"
    ) == [
        "21.6",
        "59.4",
        "1.0",
    ]
    assert struck_in("4700.00 21.6 16.6") == []


def test_vl_table_block_gives_rows_struck_cells_and_a_table_box_in_points():
    blocks = [
        {
            "label": "header",
            "content": "Ausgabe vom 1. Juli 2026",
            "bbox": [1000, 80, 1440, 110],
        },
        {
            "label": "table",
            "content": "<table><tr><td>Pos. Nr.</td><td>TP</td></tr>"
            "<tr><td>4700.00</td><td><s>21.6</s> 16.6</td></tr></table>",
            "bbox": [150, 200, 1450, 270],
        },
    ]
    got = from_vl_blocks(blocks, scale=72 / 200)
    assert got["tables"] == [{"rows": [["Pos. Nr.", "TP"], ["4700.00", "21.6 16.6"]]}]
    assert got["struck"] == ["21.6"]
    assert got["lines"] == ["Ausgabe vom 1. Juli 2026"]
    assert got["boxes"][1]["level"] == "table"
    assert got["boxes"][1]["bbox"] == [54.0, 72.0, 522.0, 97.2]
    scored = score(got, GOLD)
    assert scored["row"]["table"] is True
    assert scored["association"] == "strike-marked"


def test_vl_output_without_strike_markup_marks_nothing_but_can_express_it():
    got = from_vl_blocks(
        [{"label": "text", "content": "4700.00 21.6 16.6", "bbox": None}], 1.0
    )
    assert got["struck"] == []
    assert got["boxes"] == []
    assert score(got, GOLD)["strike"]["capable"] is True


DOCLING = {
    "pages": {"1": {"size": {"width": 595.32, "height": 841.92}, "page_no": 1}},
    "texts": [
        {
            "text": "Krankenpflege-Leistungsverordnung KLV, Anhang 3",
            "prov": [
                {
                    "page_no": 1,
                    "bbox": {
                        "l": 56.6,
                        "t": 807.5,
                        "r": 330.0,
                        "b": 796.4,
                        "coord_origin": "BOTTOMLEFT",
                    },
                }
            ],
        },
        {
            "text": "21.6",
            "formatting": {"strikethrough": True},
            "prov": [
                {
                    "page_no": 1,
                    "bbox": {
                        "l": 109.6,
                        "t": 755.1,
                        "r": 127.1,
                        "b": 746.6,
                        "coord_origin": "BOTTOMLEFT",
                    },
                }
            ],
        },
    ],
    "tables": [
        {
            "prov": [
                {
                    "page_no": 1,
                    "bbox": {
                        "l": 55.0,
                        "t": 770.0,
                        "r": 525.0,
                        "b": 745.0,
                        "coord_origin": "BOTTOMLEFT",
                    },
                }
            ],
            "data": {
                "num_rows": 2,
                "num_cols": 2,
                "table_cells": [
                    {
                        "text": "Pos. Nr.",
                        "start_row_offset_idx": 0,
                        "start_col_offset_idx": 0,
                    },
                    {
                        "text": "TP",
                        "start_row_offset_idx": 0,
                        "start_col_offset_idx": 1,
                    },
                    {
                        "text": "4700.00",
                        "start_row_offset_idx": 1,
                        "start_col_offset_idx": 0,
                        "bbox": {
                            "l": 62.7,
                            "t": 86.8,
                            "r": 95.2,
                            "b": 95.3,
                            "coord_origin": "TOPLEFT",
                        },
                    },
                    {
                        "text": "21.6 16.6",
                        "start_row_offset_idx": 1,
                        "start_col_offset_idx": 1,
                    },
                ],
            },
        }
    ],
}


def test_docling_export_gives_lines_table_rows_strikes_and_top_left_boxes():
    got = from_docling(DOCLING, page_no=1)
    assert got["lines"] == ["Krankenpflege-Leistungsverordnung KLV, Anhang 3", "21.6"]
    assert got["tables"] == [{"rows": [["Pos. Nr.", "TP"], ["4700.00", "21.6 16.6"]]}]
    assert got["struck"] == ["21.6"]
    cell = [b for b in got["boxes"] if b["level"] == "cell"]
    assert cell == [
        {"text": "4700.00", "bbox": [62.7, 86.8, 95.2, 95.3], "level": "cell"}
    ]
    table = [b for b in got["boxes"] if b["level"] == "table"][0]
    assert [round(v, 2) for v in table["bbox"]] == [55.0, 71.92, 525.0, 96.92]


def test_docling_items_on_other_pages_are_left_out():
    assert from_docling(DOCLING, page_no=1)["lines"]
    other = {**DOCLING, "pages": {"2": {"size": {"width": 595.32, "height": 841.92}}}}
    assert from_docling(other, page_no=2) == {
        "lines": [],
        "tables": [],
        "struck": [],
        "boxes": [],
    }
