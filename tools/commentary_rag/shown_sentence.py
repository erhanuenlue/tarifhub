"""A quoted sentence of the commentary as the page shows it: without the rest of a heading and without footnote digits.

The sections a model reads are cut from the parser's text (section_reader.sections). The parser knows
only the first line of a heading, so the lines below it stand at the start of the section's first
sentence ("Präeklampsie Präeklampsie ist eine häufige ..."), and a footnote's raised digit stands in the
sentence as a digit of the text ("in den entsprechenden Positionen1 angepasst"). The word boxes of the
PDF tell both apart (section_reader.headings and markers); the passage index has used them since
19 December 2026, the reading does not.

The stored sentence stays what the model read: Erhan's marks, the check that a comparison holds the
reading he judged (judged_reading), the stored readings and the measurements rest on its bytes, and the
page view finds it by them. Only what is shown is corrected here, at every request, from the checked
bytes of the document. Where a heading or a digit has no certain place, the sentence is shown as stored.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass

import product_passages
import section_reader

ROLES = ("reasons", "statements", "background", "validity")


@dataclass(frozen=True)
class Printed:
    """What the word boxes of one commentary show beside its text."""

    headings: tuple[section_reader.Heading, ...]
    markers: tuple[section_reader.Marker, ...]


def printed(data: bytes) -> Printed:
    """The headings and the footnote calls of a commentary, from its checked bytes."""
    return Printed(tuple(section_reader.headings(data)), tuple(section_reader.markers(data)))


def _title(section: str, title: str, boxes: Printed) -> tuple[str, str]:
    """The heading's first line as the page shows it, with " …" where the heading goes on below it, and the
    letters of the lines below; the title as it stands and none, where the heading is not found. The whole
    heading is not shown: one of July 2026 has five lines, and the page names it at every sentence."""
    for call in boxes.markers:
        title = product_passages._without_marker(title, call) or title
    for heading in boxes.headings:
        if heading.number != section:
            continue
        whole = heading.text.removeprefix(section).removeprefix(".").strip()
        letters, first = product_passages._letters(whole), product_passages._letters(title)
        if first and letters.startswith(first) and letters != first:
            return f"{title} …", letters[len(first) :]
    return title, ""


def _without_rest(text: str, rest: str) -> str:
    """The text without the heading's lines at its start; the text as it stands where it starts otherwise."""
    seen = ""
    for i, letter in enumerate(text):
        if product_passages._letters(letter):
            seen += letter
        if seen == rest:
            return text[i + 1 :].strip() if text[i + 1 : i + 2].isspace() else text
        if not rest.startswith(seen):
            break
    return text


def _without_digit(text: str, call: section_reader.Marker) -> str:
    """The text without the digit of one footnote call. The words around it on its printed line must stand
    around it in the text, as far as the sentence reaches, and at one place only."""
    letters, where = section_reader._squashed(text)
    before, _ = section_reader._squashed(call.before)
    after, _ = section_reader._squashed(call.after)
    after = after.rstrip("-")  # a word broken at the line's end is joined in the text
    digit, places = str(call.number), []
    at = letters.find(digit)
    while at >= 0:
        left, right = letters[:at], letters[at + len(digit) :]
        if (
            left
            and (left.endswith(before) or before.endswith(left))
            and (right.startswith(after) or after.startswith(right))
        ):
            places.append(at)
        at = letters.find(digit, at + 1)
    if len(places) != 1:
        return text
    head, tail = text[: where[places[0]]], text[where[places[0] + len(digit) - 1] + 1 :]
    if tail[:1].isalnum():
        return f"{head.rstrip()} {tail}"
    return head.rstrip() + tail


def shown(quote: Mapping, boxes: Printed) -> tuple[str, str]:
    """The sentence and the title of its section as the page shows them."""
    title, rest = _title(quote["section"], quote["section_title"], boxes)
    text = quote["text"]
    if rest and quote["sid"] == "S1":
        text = _without_rest(text, rest)
    if not quote["sid"].startswith("F"):  # a footnote's own text calls none
        for call in boxes.markers:
            if call.page == quote["page"]:
                text = _without_digit(text, call)
    return text, title


def with_shown(reason: Mapping, boxes: Callable[[str], Printed | None]) -> dict:
    """A position's reading with ``shown`` and ``shown_title`` at every sentence whose stored text or
    title differs from what the page shows. ``boxes`` gives the word boxes of a document by its
    SHA-256, or None where they cannot be had: its sentences are then given as stored."""
    known: dict[str, Printed | None] = {}

    def one(quote: Mapping) -> dict:
        sha256 = quote.get("document_sha256")
        if sha256 not in known:
            known[sha256] = boxes(sha256) if sha256 else None
        if known[sha256] is None:
            return dict(quote)
        text, title = shown(quote, known[sha256])
        out = dict(quote)
        if text != quote["text"]:
            out["shown"] = text
        if title != quote["section_title"]:
            out["shown_title"] = title
        return out

    changes = [
        {**change, **{role: [one(q) for q in change[role]] for role in ROLES if role in change}}
        for change in reason.get("changes") or ()
    ]
    return {**reason, "changes": changes} if "changes" in reason else dict(reason)
