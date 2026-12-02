"""Normalisers: each tool's raw page output reduced to the shape ocr_scoring.score() reads.

Pure functions over captured outputs (pdftotext text and -bbox XHTML, a DoclingDocument export,
PaddleOCR-VL blocks), so they are tested offline without any parser installed. Boxes are PDF
points with a top-left origin, [x0, top, x1, bottom], so every tool's citation box can be laid
over the same page. A field a tool cannot produce is None (no tables, no strike marks), which the
scorer keeps apart from an empty result.
"""

from __future__ import annotations

import html
import re
from html.parser import HTMLParser

WORD = re.compile(
    r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">(.*?)</word>'
)
STRIKE_MARKUP = re.compile(
    r"~~(.+?)~~|<(del|s|strike)>(.*?)</\2>", re.IGNORECASE | re.DOTALL
)
TAG = re.compile(r"<[^>]+>")


def from_pdftotext_layout(text: str) -> dict:
    """pdftotext -layout: text lines only; no tables, no strike marks, no boxes."""
    lines = [line.rstrip() for line in text.splitlines() if line.strip()]
    return {"lines": lines, "tables": None, "struck": None, "boxes": None}


def words_from_bbox(xhtml: str) -> list[dict]:
    """The words of pdftotext -bbox output with their boxes (points, top-left origin)."""
    return [
        {
            "text": html.unescape(m.group(5)),
            "bbox": [float(m.group(i)) for i in range(1, 5)],
        }
        for m in WORD.finditer(xhtml)
    ]


def lines_from_words(words: list[dict]) -> list[str]:
    """Group word boxes into text lines: a word joins a line when its vertical centre lies
    within half a word height of the line's first word; lines read top to bottom, left to right."""
    rows: list[list[dict]] = []
    for word in sorted(words, key=lambda w: (w["bbox"][1], w["bbox"][0])):
        x0, top, x1, bottom = word["bbox"]
        centre, half = (top + bottom) / 2, (bottom - top) / 2
        for row in rows:
            first = row[0]["bbox"]
            if abs((first[1] + first[3]) / 2 - centre) <= half:
                row.append(word)
                break
        else:
            rows.append([word])
    return [
        " ".join(w["text"] for w in sorted(row, key=lambda w: w["bbox"][0]))
        for row in rows
    ]


def from_pdftotext_bbox(xhtml: str) -> dict:
    """pdftotext -bbox: word boxes (level "word") and lines rebuilt from them; no tables, no
    strike marks (the format carries none)."""
    words = words_from_bbox(xhtml)
    boxes = [{"text": w["text"], "bbox": w["bbox"], "level": "word"} for w in words]
    return {
        "lines": lines_from_words(words),
        "tables": None,
        "struck": None,
        "boxes": boxes,
    }


def _top_left(bbox: dict, height: float) -> list[float]:
    """A docling-core BoundingBox as [x0, top, x1, bottom] with a top-left origin."""
    if str(bbox.get("coord_origin", "BOTTOMLEFT")).upper().endswith("TOPLEFT"):
        return [bbox["l"], bbox["t"], bbox["r"], bbox["b"]]
    return [bbox["l"], height - bbox["t"], bbox["r"], height - bbox["b"]]


def from_docling(doc: dict, page_no: int = 1) -> dict:
    """A DoclingDocument export (export_to_dict) for one page: text items as lines (level
    "block"), table rows from the table cells (level "cell", the table itself "table"), and the
    text items whose formatting says strikethrough as the struck strings (the document model can
    express a strike, so an empty list means none was marked)."""
    height = float(doc["pages"][str(page_no)]["size"]["height"])
    lines, struck, boxes, tables = [], [], [], []
    for item in doc.get("texts", []):
        provs = [p for p in item.get("prov", []) if p.get("page_no") == page_no]
        if not provs:
            continue
        lines.append(item.get("text", ""))
        if (item.get("formatting") or {}).get("strikethrough"):
            struck.append(item.get("text", ""))
        boxes += [
            {
                "text": item.get("text", ""),
                "bbox": _top_left(p["bbox"], height),
                "level": "block",
            }
            for p in provs
        ]
    for table in doc.get("tables", []):
        provs = [p for p in table.get("prov", []) if p.get("page_no") == page_no]
        if not provs:
            continue
        data = table.get("data") or {}
        grid = [[""] * data.get("num_cols", 0) for _ in range(data.get("num_rows", 0))]
        for cell in data.get("table_cells", []):
            r, c = cell["start_row_offset_idx"], cell["start_col_offset_idx"]
            if r < len(grid) and c < len(grid[r]):
                grid[r][c] = cell.get("text", "")
            if cell.get("bbox"):
                boxes.append(
                    {
                        "text": cell.get("text", ""),
                        "bbox": _top_left(cell["bbox"], height),
                        "level": "cell",
                    }
                )
        tables.append({"rows": grid})
        text = " ".join(" ".join(row) for row in grid)
        boxes += [
            {"text": text, "bbox": _top_left(p["bbox"], height), "level": "table"}
            for p in provs
        ]
    return {"lines": lines, "tables": tables, "struck": struck, "boxes": boxes}


class _Table(HTMLParser):
    """Rows of cell texts from an HTML table; the raw cell markup is kept to find strikes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[str]] = []
        self.raw: list[str] = []
        self._cell: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            self._cell = []
        elif self._cell is not None:
            self._cell.append(f"<{tag}>")

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._cell is not None:
            raw = "".join(self._cell)
            self.raw.append(raw)
            if not self.rows:
                self.rows.append([])
            self.rows[-1].append(TAG.sub("", raw).strip())
            self._cell = None
        elif self._cell is not None:
            self._cell.append(f"</{tag}>")

    def handle_data(self, data: str) -> None:
        if self._cell is not None:
            self._cell.append(data)


def struck_in(text: str) -> list[str]:
    """Strings a markup marks as struck through: ~~x~~, <del>x</del>, <s>x</s>, <strike>x</strike>."""
    return [
        TAG.sub("", m.group(1) or m.group(3)).strip()
        for m in STRIKE_MARKUP.finditer(text)
    ]


def from_vl_blocks(blocks: list[dict], scale: float) -> dict:
    """PaddleOCR-VL parsing blocks ({"label", "content", "bbox"} with bbox in image pixels) for
    one page image; scale converts pixels to PDF points (72 / dpi). A table block's HTML gives
    the table rows; markup that strikes text through gives the struck strings (the output can
    express a strike, so an empty list means none was marked)."""
    lines, tables, struck, boxes = [], [], [], []
    for block in blocks:
        content = block.get("content") or ""
        bbox = [v * scale for v in block["bbox"]] if block.get("bbox") else None
        struck += struck_in(content)
        if "<table" in content.lower():
            parser = _Table()
            parser.feed(content)
            tables.append({"rows": parser.rows})
            text = " ".join(" ".join(row) for row in parser.rows)
            level = "table"
        else:
            lines += [
                TAG.sub("", line).strip()
                for line in content.splitlines()
                if line.strip()
            ]
            text = TAG.sub("", content)
            level = "block"
        if bbox:
            boxes.append({"text": text, "bbox": bbox, "level": level})
    return {"lines": lines, "tables": tables, "struck": struck, "boxes": boxes}
