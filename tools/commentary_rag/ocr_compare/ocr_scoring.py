"""Pure scoring for the OCR comparison: one tool's normalised page output against a page's gold.

A tool adapter (run_baseline.py, run_docling.py, run_paddle_vl.py) reduces what its parser returns
to one normalised output per page::

    {"lines": [str, ...],              # text lines in reading order ([] when none)
     "tables": [{"rows": [[str]]}] | None,   # table structure; None: the tool returns none
     "struck": [str, ...] | None,       # strings the output marks as struck through or deleted;
                                        # None: the output format cannot mark a strike at all
     "boxes": [{"text", "bbox", "level"}] | None}  # PDF points, top-left origin

The gold of a page spec is the position code and its old and new tax points as printed strings.
Everything is compared as strings: "9.0" is not "9", "21,6" is not "21.6". A strike counts only
when the output marks the old value; reading order is reported separately ("order-only") and is
never detection. Nothing here fills a value the tool did not return.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

CODE = re.compile(r"(?<![\d.])\d{4}\.\d{2}(?![\d]|[.,]\d)")
VALUE = re.compile(r"\d+(?:\.\d+)?")
CER_DEFINITION = (
    "For each gold string (code, old TP, new TP): the smallest edit distance between it and any "
    "substring of everything the tool returned for the page (lines and table cells, NFC), divided "
    "by the gold string's length; 0 = read exactly somewhere, 1 = nothing close. Mean of the three."
)


@dataclass(frozen=True)
class Gold:
    """The printed position code and its old and new tax points (strings, as on the page)."""

    code: str
    old: str
    new: str

    def __post_init__(self) -> None:
        if not isinstance(self.code, str) or not re.fullmatch(
            r"\d{4}\.\d{2}", self.code
        ):
            raise ValueError(
                f"gold code must be a printed NNNN.NN string, got {self.code!r}"
            )
        for name in ("old", "new"):
            value = getattr(self, name)
            if not isinstance(value, str) or not VALUE.fullmatch(value):
                raise ValueError(
                    f"gold {name} must be a printed decimal string, got {value!r}"
                )


def _nfc(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def _token(value: str) -> re.Pattern[str]:
    # Not inside a longer number: no digit (or digit and separator) before, no digit or
    # separator-digit after. A full stop that ends a sentence still ends the number.
    return re.compile(
        r"(?<![\d])(?<![\d][.,])" + re.escape(value) + r"(?![\d])(?![.,]\d)"
    )


def has_token(text: str, value: str) -> bool:
    """Whether the exact printed string stands in the text as a whole number."""
    return _token(value).search(_nfc(text)) is not None


def codes_in(text: str) -> list[str]:
    """The distinct position codes (NNNN.NN) in the text, sorted."""
    return sorted(set(CODE.findall(_nfc(text))))


def cer_token(text: str, value: str) -> float:
    """Edit distance from the gold string to its closest substring of the text, per gold char.

    Semi-global alignment (approximate substring match): the gold string must be aligned in full,
    the text may start and end anywhere. The result lies in [0, 1].
    """
    text, value = _nfc(text), _nfc(value)
    if not value:
        raise ValueError("empty gold string")
    previous = [0] * (len(text) + 1)  # an empty gold prefix matches anywhere at no cost
    for i, want in enumerate(value, start=1):
        current = [i] + [0] * len(text)
        for j, got in enumerate(text, start=1):
            current[j] = min(
                previous[j - 1] + (want != got),  # match or substitution
                previous[j] + 1,  # gold character missing from the text
                current[j - 1] + 1,  # extra character in the text
            )
        previous = current
    return min(previous) / len(value)


def _cells(output: dict) -> list[list[str]]:
    rows = []
    for table in output.get("tables") or []:
        rows.extend([[_nfc(c or "") for c in row] for row in table.get("rows") or []])
    return rows


def _all_text(output: dict) -> str:
    parts = [_nfc(line) for line in output.get("lines") or []]
    parts += [" ".join(row) for row in _cells(output)]
    return "\n".join(parts)


def _holds_row(text: str, gold: Gold) -> bool:
    return all(has_token(text, v) for v in (gold.code, gold.old, gold.new))


def _rows(output: dict, gold: Gold) -> dict:
    lines = [_nfc(line) for line in output.get("lines") or []]
    table = None
    if output.get("tables") is not None:
        table = any(_holds_row(" | ".join(row), gold) for row in _cells(output))
    return {"table": table, "line": any(_holds_row(line, gold) for line in lines)}


def _order(output: dict, gold: Gold) -> str | None:
    """'old-first' or 'new-first' in the first row or line that holds code and both values."""
    candidates = [" | ".join(row) for row in _cells(output)]
    candidates += [_nfc(line) for line in output.get("lines") or []]
    for text in candidates:
        if _holds_row(text, gold):
            old = _token(gold.old).search(text).start()
            new = _token(gold.new).search(text).start()
            return "old-first" if old < new else "new-first"
    return None


def _strike(output: dict, gold: Gold) -> dict:
    marked = output.get("struck")
    if marked is None:
        return {
            "capable": False,
            "marked": [],
            "old_marked": False,
            "new_marked": False,
            "detected": False,
        }
    old = any(has_token(m, gold.old) for m in marked)
    new = any(has_token(m, gold.new) for m in marked)
    return {
        "capable": True,
        "marked": [_nfc(m) for m in marked],
        "old_marked": old,
        "new_marked": new,
        "detected": old and not new,
    }


def _overlap(a: list[float], b: list[float]) -> bool:
    return min(a[2], b[2]) > max(a[0], b[0]) and min(a[3], b[3]) > max(a[1], b[1])


def _citation(
    output: dict, gold: Gold, reference_box: list[float] | None
) -> dict | None:
    boxes = [
        b
        for b in output.get("boxes") or []
        if b.get("bbox") and has_token(b["text"], gold.code)
    ]
    if not boxes:
        return None
    area = lambda b: (b["bbox"][2] - b["bbox"][0]) * (b["bbox"][3] - b["bbox"][1])  # noqa: E731
    best = min(boxes, key=area)
    hit = None if reference_box is None else _overlap(best["bbox"], reference_box)
    return {"bbox": best["bbox"], "level": best.get("level"), "overlaps_reference": hit}


def score(output: dict, gold: Gold, reference_box: list[float] | None = None) -> dict:
    """Score one normalised page output; see the module docstring for the input shape."""
    text = _all_text(output)
    found = codes_in(text)
    exact = {"old": has_token(text, gold.old), "new": has_token(text, gold.new)}
    rows = _rows(output, gold)
    strike = _strike(output, gold)
    if strike["detected"]:
        association = "strike-marked"
    elif strike["new_marked"]:
        association = "wrong-mark"
    elif not (exact["old"] and exact["new"]):
        association = "missing"
    else:
        order = _order(output, gold)
        association = {"old-first": "order-only", "new-first": "reversed"}.get(
            order, "not-in-row"
        )
    cer = {
        k: cer_token(text, v)
        for k, v in (("code", gold.code), ("old", gold.old), ("new", gold.new))
    }
    cer["mean"] = sum(cer.values()) / 3
    citation = _citation(output, gold, reference_box)

    reasons = []
    if gold.code not in found:
        reasons.append("code missing")
    reasons += [f"{k} value missing" for k in ("old", "new") if not exact[k]]
    if exact["old"] and exact["new"] and not (rows["table"] or rows["line"]):
        reasons.append("values not in the code's row")
    if association != "strike-marked":
        reasons.append(
            "strike-through not marked"
            if association != "wrong-mark"
            else "strike on the new value"
        )
    if citation is None:
        reasons.append("no citation box")
    elif citation["overlaps_reference"] is False:
        reasons.append("citation box not on the code")
    return {
        "codes_found": found,
        "code_found": gold.code in found,
        "tp_exact": exact,
        "row": rows,
        "strike": strike,
        "association": association,
        "cer_gold_tokens": cer,
        "citation": citation,
        "needs_review": bool(reasons),
        "review_reasons": reasons,
    }
