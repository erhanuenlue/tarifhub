"""The approval sheet, block 1 (Freigabebogen): which commentary sentences the evidence answer may
show, decided by Erhan, one tick at a time.

``build`` derives the sheet from stored data alone: the persisted briefs of the prepared comparison
(January to July 2026), the passages of its index revision, the checked commentary PDF's pages and
the list workbook's rows. No model is called and no wording rule decides anything: a sentence is a
candidate because its brief found it (``commentary``, ``content``, ``in_force``) or because its
passage names both numbers of a demo pair; a sentence that neither way brings to a position is a row
of that position only where ``SECTION_SENTENCES`` declares it. It is cut by ``evidence_cut``; it is offered only with a
bridge the data shows (a number in it, its section's title, the workbook's designation, the
sentence right beside it carrying one of those, or, only where none of these exists, another
sentence of its section carrying one of those while the section's title names no position). A
sentence whose cut or page check is not certain is printed as blocked, with its reason and without
boxes. A verified footnote call can be omitted to check the sentence itself. A sentence offered
as a bridge for another row (d or e) must pass the strict check with every digit present.

``read`` takes only the ticks from the sheet. Every other field comes from the generated state,
matched by each block's checksum; an unknown, changed or duplicate block is rejected. The result is
the one approvals file the answer reads (``approvals.json``); every target row is kept there with
its status, and an approved row only with exactly one role, one bridge per position and every
confirmation.

The roles follow from the target. One role is the exception: «Folge und weiteres Vorgehen» (``folge``)
is offered only on declared rows (``FOLLOW_UPS`` and ``SECTION_SENTENCES``), because a row's checksum
covers its roles and an offer on every row would drop the decisions made on them.

    python tools/commentary_rag/approval_sheet.py build    # writes the sheet and its state
    python tools/commentary_rag/approval_sheet.py rebuild  # the same, the ticks of unchanged blocks kept
    python tools/commentary_rag/approval_sheet.py read     # the ticks into approvals.json
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from pathlib import Path
from typing import NamedTuple

import evidence_answer as ea
import evidence_cut as ec

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
OUT = REPO / "docs" / "evidence" / "2026-12-20-evidence-answer"
SHEET, STATE, APPROVALS = (
    OUT / "approval-sheet.md",
    OUT / "sheet-state.json",
    OUT / "approvals.json",
)
COMPARISON = "c0df10eba5501262df47c730f049c6c635e1afc8eda8bfc49eaefbd3a72c0fb6"
FROM, TO = "2026-01-01", "2026-07-01"
SINGLES = ("4700.00", "1368.00", "1012.00", "1745.00")
PAIRS = (("1368.00", "4700.00"), ("1012.00", "1745.00"))
PARTS = ("commentary", "content", "in_force")
STATE_SCHEMA = "approval-sheet/1"
WORDS_PER_MINUTE = 150  # careful reading of official German, not skimming
SECONDS_PER_BLOCK = 30  # one decision: bridge, role, confirmation


class FollowUp(NamedTuple):
    """One row that is offered the role ``folge``: a single position's sentence, by the SHA-256 of its
    text, with the reason for the offer."""

    position: str
    text_sha256: str
    reason: str


# On 21 December 2026 Erhan missed these three sentences in the answers. He had ticked «nicht zeigen» on
# their rows: each states a consequence of the change or a next step, and no role was offered for that.
# The offer decides nothing: a sentence is shown only as he ticks it.
FOLLOW_UPS = (
    FollowUp(
        "4700.00",
        "1dc1a2eaea634664fbd1455b8220bd61f36e688654a716c82a5f8a8ab8667a78",
        "p. 4, 2.4: the cut of 4700.00 lowers the daily cap of the surcharges 4707.10 and 4707.20",
    ),
    FollowUp(
        "4700.00",
        "a731e0cb6aacb0e016b819bd001559650b1d4a8878f6969ff25853b0bb3da570",
        "p. 6, 2.5: 1368.00 is raised because 4700.00 is cut, so that the total stays the same",
    ),
    FollowUp(
        "1368.00",
        "15ee9bf0c4fdedb0f494aaca2480f96bd7d06b6ef0aa16a32a7aa9e47610327a",
        "p. 7, 2.5: 1368.00 stays in evaluation until 30 June 2028 and has to be recalculated in transAL-2",
    ),
)

class SectionSentence(NamedTuple):
    """One sentence for a single position that no brief hit and no pair passage brings to that position
    (``candidates``), by the SHA-256 of its text, with the reason why it is put before Erhan. Another
    position may have it as a candidate: the text then stands on the sheet once, with a row for each."""

    position: str
    text_sha256: str
    reason: str


# First, for 4700.00, the six whole sentences in the main text of section 2.4 that carry neither the
# number nor the designation of 4700.00 nor its entry into force, so that neither way brought them. On 22
# December 2026 Erhan missed the first of them, the agreement on «fees for service». Of the section's
# other units without a row, the title is a bridge and never a row, and the pieces of the table on p. 5
# stay out; its footnotes are no units (evidence_cut).
# Then, for 1368.00, the eleven of the twenty whole sentences of section 2.5 that neither way brought to
# that position. On 23 December 2026 Erhan missed four points of them in the answer to the pair. Three of
# the eleven were on the sheet already, for 4700.00 only (Z10, Z12, Z13); those rows stay.
# They are declared because their section is about the position, not because a search found them. The
# declaration decides nothing: a sentence is shown only as Erhan ticks it.
# Append only: the rows get their IDs in this order after every other row, and an approval and a stored
# run name a row by its ID. An entry put before another or taken out would shift the IDs behind it.
SECTION_SENTENCES = (
    SectionSentence(
        "4700.00",
        "7e7d7420ae37c361f4c28258161952dc33509acf4480200ec1962286987bbd32",
        "p. 4, 2.4: the round table and the laboratories' association agree to end «fees for service» from 1 July 2026",
    ),
    SectionSentence(
        "4700.00",
        "b7b31cac82672013a43d2678a9246835d0ca0c95700528530ac41c4d7d6be772",
        "p. 4, 2.4: what the end of these payments is meant to remove, right after that agreement",
    ),
    SectionSentence(
        "4700.00",
        "2aec40e9bf378739a8c98f3787891408728b101381f9cfea90b4a86da52708b9",
        "p. 4, 2.4: the yearly savings meant by the measure of the sentence before it",
    ),
    SectionSentence(
        "4700.00",
        "02c6b8ccc164d2c33eaefdbedf4eef425ec9227cd528866e59ca9813ea313598",
        "p. 5, 2.4: the tariff cuts of earlier years and what they saved in 2023",
    ),
    SectionSentence(
        "4700.00",
        "d350d3e4056d045debeccfa7f606502cb46a0cffd0713f0da5115f8d204c5887",
        "p. 5, 2.4: the savings of the changes decided now will be monitored as well",
    ),
    SectionSentence(
        "4700.00",
        "148ba8217088fb9432cb82449e8f26fe4f6ae1b08cd2b32d0517796e1d7e50ec",
        "p. 5, 2.4: the project transAL-2, which sets new tariffs, goes on as planned",
    ),
    SectionSentence(
        "1368.00",
        "92b38014edbfde3f75411a1f16df1707f43287d0591771dc470c22d45ab22a73",
        "p. 6, 2.5: how long newborn screening has existed in Switzerland, the section's first sentence",
    ),
    SectionSentence(
        "1368.00",
        "bfc592080ac4f8b1c0d40f98c328ccf2fa3749e5ddc04dabb5d48f63898c1454",
        "p. 6, 2.5: what an early diagnosis is good for, between the sentences before and after it",
    ),
    SectionSentence(
        "1368.00",
        "b69036afc2906e0b8ddaae2ac8c9cc18999b5f3b267fc8e869c4fbef99683a56",
        "p. 6, 2.5: the eleven diseases the screening finds and what it achieves",
    ),
    SectionSentence(
        "1368.00",
        "dae49d6984da06f5195aecc50aac8859807e961d47c4a497267dc6cc8b44c6fd",
        "p. 6, 2.5: the round table's recommendation, to which the laboratory's application for 1368.00 refers",
    ),
    SectionSentence(
        "1368.00",
        "6efef2ce6a17b9ce29435481ec67c9718114cf3a88ab462418284accaf247e5c",
        "p. 6, 2.5: further tariff increases applied for, right after the application for 1368.00",
    ),
    SectionSentence(
        "1368.00",
        "a4a11b1cf70cbbc87c4e32f7c514556e97e6466db4ea74d4ce6d3504044ab20a",
        "p. 6, 2.5: the assessment of the increases applied for: not all are comprehensible and plausible",
    ),
    SectionSentence(
        "1368.00",
        "c09da7268030b666785f3122ae0151770a33bc3974bbd2ddb17520d3d7a292ed",
        "p. 6, 2.5: the extra effort of the screening on registration, plausible but not quantifiable",
    ),
    SectionSentence(
        "1368.00",
        "ad670a4bf076e51ad795344fa25e34c7ab01611d3d279183202433326036bb3e",
        "p. 6, 2.5: the applicants' share of paper invoices, the second part of that extra effort",
    ),
    SectionSentence(
        "1368.00",
        "5f5f95bb0a695a20a239d5e74ec96a62942cd2cf9b6fd20a25c1987c542e71f1",
        "p. 6, 2.5: the number of births in 2019 and 2024, which the sentence after it draws on",
    ),
    SectionSentence(
        "1368.00",
        "140a9785f7081b41b4b183040c9df9a6c3192b5998e9ec2f211022ad85f0ba6a",
        "p. 6, 2.5: fewer births raise the cost per analysis of the laboratory",
    ),
    SectionSentence(
        "1368.00",
        "52d7029878b0d471bf8828703363ee251100b6d8cf14ef1c877930242b6f02f4",
        "p. 6, 2.5: the EDI's decision to cut the order fee and ten other tariffs, repeated from section 2.4",
    ),
)

# what a designation (bridge c) shows, and what it does not
_DESIGNATION_LIMIT = (
    "Die Bezeichnung zeigt nur, dass der Satz diese Position meint, nicht welche Änderung"
)

# a reader of one workbook row's designation: (document SHA-256, position) -> the cells or None
Designation = Callable[[str, str], dict | None]


def _sha(value: object) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _seg(segment: ec.Segment) -> dict:
    return {
        "document_sha256": segment.document_sha256,
        "edition": segment.edition,
        "section": segment.section,
        "page": segment.page,
        "occurrence": segment.occurrence,
        "passage_id": segment.passage_id,
        "start": segment.start,
        "end": segment.end,
        "sha256": segment.sha256,
    }


# --------------------------------------------------------------------------- #
# Candidates: what the briefs found, and the passages that name both numbers of a pair
# --------------------------------------------------------------------------- #


def _overlaps(unit: ec.Unit, passage_id: str, start: int, end: int) -> bool:
    return any(
        s.passage_id == passage_id and s.start < end and start < s.end for s in unit.segments
    )


def _hits(brief: dict, records: Mapping[str, dict]) -> list[tuple[str, int, int]]:
    """Each place the brief found (passage, span), the continuation of a sentence included; a hit
    whose text its passage does not hold gives the span -1."""
    out = []
    for part in PARTS:
        for entry in brief["item"].get(part, []):
            for found in (entry, entry.get("continued")):
                if not found:
                    continue
                text = (records.get(found["passage_id"]) or {}).get("text", "")
                at = text.find(found["text"])
                out.append(
                    (found["passage_id"], at, at + len(found["text"]) if at >= 0 else -1)
                )
    return out


def candidates(
    briefs: Mapping[str, dict], records: Mapping[str, dict], cut: Sequence[ec.Unit]
) -> tuple[dict[tuple[str, ...], list[ec.Unit]], list[str]]:
    """The units each target may show, in reading order, and the hits no unit takes (a problem
    the sheet names). Headings are never candidates; they serve as bridges only."""
    sentences = [u for u in cut if u.kind != "heading"]
    out: dict[tuple[str, ...], list[ec.Unit]] = {}
    lost: list[str] = []

    def add(target: tuple[str, ...], unit: ec.Unit) -> None:
        here = out.setdefault(target, [])
        if unit.unit_id not in {u.unit_id for u in here}:
            here.append(unit)

    for position in SINGLES:
        for pid, start, end in _hits(briefs[position], records):
            taken = [u for u in sentences if start >= 0 and _overlaps(u, pid, start, end)]
            heading = any(
                u.kind == "heading" and _overlaps(u, pid, start, end) for u in cut if start >= 0
            )
            if not taken and not heading:
                lost.append(f"{position}: Fundstelle in {pid} keinem Satz zuzuordnen")
            for unit in taken:
                add((position,), unit)
    for pair in PAIRS:
        naming = [
            pid
            for pid, r in records.items()
            if not ec._footnote(pid) and all(p in r["text"] for p in pair)
        ]
        for unit in sentences:
            if any(s.passage_id in naming for s in unit.segments):
                for target in ((pair[0],), (pair[1],), pair):
                    add(target, unit)
    order = {u.unit_id: n for n, u in enumerate(cut)}
    return {t: sorted(us, key=lambda u: order[u.unit_id]) for t, us in out.items()}, lost


# --------------------------------------------------------------------------- #
# Bridges and roles
# --------------------------------------------------------------------------- #


def _norm(text: str) -> str:
    return " ".join(text.split())


def _neighbours(unit: ec.Unit, cut: Sequence[ec.Unit], records: Mapping[str, dict]):
    """The sentences right before and right after the unit in its passage, only space between."""
    for other in cut:
        if other is unit or other.kind == "heading":
            continue
        for left, right in ((other.segments[-1], unit.segments[0]), (unit.segments[-1], other.segments[0])):
            if left.passage_id == right.passage_id and left.end <= right.start:
                gap = records[left.passage_id]["text"][left.end : right.start]
                if not gap.strip():
                    yield other


def _same_section(unit: ec.Unit, other: ec.Unit) -> bool:
    return (
        other.section == unit.section
        and other.segments[0].document_sha256 == unit.segments[0].document_sha256
    )


def _section_bridges(  # noqa: PLR0913 - the unit, its section and the position's designation
    unit: ec.Unit,
    position: str,
    cut: Sequence[ec.Unit],
    heading: ec.Unit | None,
    designation: dict | None,
    named: str | None,
) -> list[dict]:
    """Bridge e (Abschnittsbrücke): in a section whose title names no position at all, each other
    sentence of the section, without problems, that carries the position by its number or by the
    workbook row's designation. It shows that the section's subject includes the position, not
    that the sentence speaks about this position alone."""
    if heading is None or heading.problems or ea.POSITION_NUMBER.search(heading.text):
        return []
    title = heading.text[len(unit.section) + 1 :]
    out = []
    for other in cut:
        if other is unit or other.kind == "heading" or not other.can_bridge or not _same_section(unit, other):
            continue
        carries = "a" if position in other.text else ("c" if named and named in _norm(other.text) else None)
        if carries is None:
            continue
        pages = ", ".join(f"S. {n}" for n in sorted({s.page for s in other.segments}))
        bridge = {
            "kind": "e",
            "position": position,
            "carries": carries,
            "segments": [_seg(s) for s in other.segments],
            "heading": [_seg(s) for s in heading.segments],
            "shown": (
                f"Abschnittsbrücke: Der Titel von Abschnitt {unit.section} «{title}» nennt keine "
                f"Position. Ein anderer Satz dieses Abschnitts nennt {position}"
                + (" mit der Nummer" if carries == "a" else f" mit der Bezeichnung «{designation['text']}»")
                + f" ({pages}): «{other.text}». {ea.SECTION_BRIDGE_LIMIT}"
            ),
        }
        if carries == "c":
            bridge["cell"] = designation
        out.append(bridge)
    return out


def bridges(
    unit: ec.Unit,
    position: str,
    cut: Sequence[ec.Unit],
    records: Mapping[str, dict],
    designation: dict | None,
) -> list[dict]:
    """The bridges the data shows between the unit and the position, each as the answer checks it
    (evidence_answer._bridge_holds) and with what the sheet prints. The section bridge (e) is
    offered only where a to d offer nothing."""
    out = []
    if position in unit.text:
        out.append({"kind": "a", "position": position, "shown": f"Die Nummer {position} steht im Satz"})
    heading = next((u for u in cut if u.kind == "heading" and _same_section(unit, u)), None)
    if heading is not None and position in heading.text and not heading.problems:
        out.append(
            {
                "kind": "b",
                "position": position,
                "segments": [_seg(s) for s in heading.segments],
                "shown": f"Der Titel von Abschnitt {unit.section} nennt {position}: «{heading.text}»",
            }
        )
    named = _norm(designation["text"]) if designation and designation.get("text") else None
    if named and named in _norm(unit.text):
        out.append(
            {
                "kind": "c",
                "position": position,
                "cell": designation,
                "shown": (
                    f"Die Bezeichnung «{designation['text']}» der Position {position} steht im "
                    f"Satz (Arbeitsmappe vom {ea.long_date(designation['edition'])}, Blatt "
                    f"{designation['sheet']}, Zellen {designation['position_cell']} und "
                    f"{designation['cell']}). {_DESIGNATION_LIMIT}."
                ),
            }
        )
    for other in _neighbours(unit, cut, records):
        if not other.can_bridge:
            continue
        carries = "a" if position in other.text else ("c" if named and named in _norm(other.text) else None)
        if carries is None:
            continue
        bridge = {
            "kind": "d",
            "position": position,
            "carries": carries,
            "segments": [_seg(s) for s in other.segments],
            "shown": (
                f"Der Satz daneben nennt {position}"
                + (" mit der Nummer" if carries == "a" else f" mit der Bezeichnung «{designation['text']}»")
                + f": «{other.text}»"
            ),
        }
        if carries == "c":
            bridge["cell"] = designation
        out.append(bridge)
    if not out:
        out = _section_bridges(unit, position, cut, heading, designation, named)
    return out


_BY_SENTENCE = ("d", "e")  # the bridges through another sentence: "Brückensatz stimmt" is needed


def _options(position: str, options: list[dict]) -> list[dict]:
    """The bridges as boxes: ``a-<position>``, ``b-…``, ``c-…``, ``d-<position>-<n>`` and
    ``e-<position>-<n>``."""
    out, n = [], {k: 0 for k in _BY_SENTENCE}
    for b in options:
        if b["kind"] in n:
            n[b["kind"]] += 1
        number = f"-{n[b['kind']]}" if b["kind"] in n else ""
        out.append({**b, "option": f"{b['kind']}-{position}{number}"})
    return out


def _change_label(change: ea.ChangeId) -> str:
    what = "Taxpunkte" if change.field == "tax_points" else f"Text der Spalte {change.field[5:]}"
    return f"{what} {change.position}, {ea.long_date(change.from_edition)} → {ea.long_date(change.to_edition)}"


def _field_option(field: str) -> str:
    """A change's field as a box name: ``taxpunkte`` or ``text-<spalte>``."""
    if field == "tax_points":
        return "taxpunkte"
    return "text-" + re.sub(r"[^a-z0-9]+", "-", field[5:].lower()).strip("-")


def roles(
    target: tuple[str, ...], changes: Mapping[str, list[ea.ChangeId]], *, follow_up: bool = False
) -> list[dict]:
    """The roles offered for a target, none suggested: a single position's reason, each change's
    entry into force, on a declared row the follow-up (``FOLLOW_UPS``), and the history; a pair's
    connection and history. Each binds the changes it is for."""
    every = [c for p in target for c in changes[p]]
    out = []
    if len(target) == 1:
        out.append({"option": "grund", "role": "grund", "changes": every})
        for change in changes[target[0]]:
            out.append(
                {
                    "option": "inkrafttreten-" + _field_option(change.field),
                    "role": "inkrafttreten",
                    "changes": [change],
                    "for": _change_label(change),
                }
            )
        if follow_up:
            out.append({"option": "folge", "role": "folge", "changes": every})
    else:
        out.append({"option": "zusammenhang", "role": "zusammenhang", "changes": every})
    out.append({"option": "vorgeschichte", "role": "vorgeschichte", "changes": every})
    return [
        {**r, "changes": [c.model_dump() for c in r["changes"]], "heading": ea.ROLE_HEADINGS[r["role"]]}
        for r in out
    ]


# --------------------------------------------------------------------------- #
# The state: every target row, from the data alone
# --------------------------------------------------------------------------- #


def targets() -> list[tuple[str, ...]]:
    """The targets the sheet searches, in its order: each position, then each pair (sorted)."""
    return [(p,) for p in SINGLES] + [tuple(sorted(p)) for p in PAIRS]


def state(  # noqa: PLR0913 - the sheet's inputs, each from one place
    *,
    briefs: Mapping[str, dict],
    records: Mapping[str, dict],
    cut: Sequence[ec.Unit],
    designation: Designation,
    rows: ea.RowReader,
    provenance: Mapping[str, object],
    follow_ups: Sequence[FollowUp] = (),
    section_sentences: Sequence[SectionSentence] = (),
) -> dict:
    """The sheet's generated state: the texts once each, every target row with its card, bridges,
    roles and status (``open`` or ``blocked`` with its reasons), and the sheet's version. The rows of
    the declared section sentences come after all others, in the declared order. Each declared
    follow-up must be exactly one open row, and each section sentence exactly one sentence that is no
    candidate of its position and one open row, else there is no state (ValueError)."""
    declared = [((f.position,), f.text_sha256) for f in follow_ups]
    if len(set(declared)) != len(declared):
        raise ValueError("folge: doppelt angemeldet")
    matched: list[tuple] = []
    found, lost = candidates(briefs, records, cut)
    changes = {p: ea.changes(briefs[p], FROM, TO) for p in SINGLES}
    names = {}
    for p in SINGLES:
        workbook = ea._anchor(briefs[p], "workbook", TO)
        names[p] = designation(workbook["document_sha256"], p) if workbook else None
    texts: dict[str, dict] = {}
    rows_out = []

    def add(target: tuple[str, ...], unit: ec.Unit, *, declared_follow_up: bool) -> dict:
        """The next row of the sheet: the unit under the target, with what the data shows for it."""
        text_id = texts.setdefault(
            unit.unit_id, {"text_id": f"T{len(texts) + 1:02d}", **_text_entry(unit, cut, records)}
        )["text_id"]
        problems = list(unit.problems)
        segments = [_seg(s) for s in unit.segments]
        for s in segments:
            if s["occurrence"] is not None and s["occurrence"] != ea._occurrence(s, records):
                problems.append(
                    f"S. {s['page']}: die Passagen zählen das Vorkommen anders als die Seite"
                )
        offered = {p: bridges(unit, p, cut, records, names[p]) for p in target}
        for p, options in offered.items():
            if not options:
                problems.append(f"Keine Brücke zu {p}: weder Nummer, Titel, Bezeichnung noch Nachbarsatz")
        row = {
            "row_id": f"Z{len(rows_out) + 1:02d}",
            "target": list(target),
            "text_id": text_id,
            "unit_id": unit.unit_id,
            "text": unit.text,
            "segments": segments,
            "status": "blocked" if problems else "open",
            "problems": list(dict.fromkeys(problems)),
            "bridges": {p: _options(p, options) for p, options in offered.items()}
            if not problems
            else {},
            "roles": roles(target, changes, follow_up=declared_follow_up) if not problems else [],
        }
        row["checksum"] = _sha(row)[:16]
        rows_out.append(row)
        return row

    for target in targets():
        for unit in found.get(target, []):
            identity = (target, _text_sha(unit))
            row = add(target, unit, declared_follow_up=identity in declared)
            if identity in declared and row["status"] == "open":
                matched.append(identity)
    wrong = [f"{position}, Text {sha[:12]}" for (position,), sha in declared if matched.count(((position,), sha)) != 1]
    if wrong:
        raise ValueError(f"folge: nicht genau eine offene Zeile für {'; '.join(wrong)}")
    for position, unit in _section_units(section_sentences, cut, found):
        row = add((position,), unit, declared_follow_up=True)
        if row["status"] != "open":
            raise ValueError(f"Zusatzsatz: {position}, Text {_text_sha(unit)[:12]} ist nicht offen: {'; '.join(row['problems'])}")
    cards = {p: _cards(briefs[p], rows) for p in SINGLES}
    body = {
        "schema": STATE_SCHEMA,
        "comparison_key": COMPARISON,
        "from": FROM,
        "to": TO,
        "provenance": dict(provenance),
        "cards": cards,
        "texts": list(texts.values()),
        "rows": rows_out,
        "lost": lost,
    }
    body["sheet"] = f"block1-{_sha(body)[:12]}"
    return body


def _text_sha(unit: ec.Unit) -> str:
    return hashlib.sha256(unit.text.encode("utf-8")).hexdigest()


def _section_units(
    declared: Sequence[SectionSentence],
    cut: Sequence[ec.Unit],
    found: Mapping[tuple[str, ...], Sequence[ec.Unit]],
) -> list[tuple[str, ec.Unit]]:
    """The one unit of the cut each declared section sentence names, in the declared order. An entry
    that names a position the sheet does not have, no sentence or more than one, one that is already
    a candidate of the same position, or an entry given twice raises ValueError. A pair's candidates are
    candidates of both its positions (``candidates``); one of another position alone is no obstacle."""
    out: list[tuple[str, ec.Unit]] = []
    for entry in declared:
        name = f"Zusatzsatz: {entry.position}, Text {entry.text_sha256[:12]}"
        if entry.position not in SINGLES:
            raise ValueError(f"{name}: keine Position des Bogens")
        units = [u for u in cut if u.kind != "heading" and _text_sha(u) == entry.text_sha256]
        if len(units) != 1:
            raise ValueError(f"{name}: {'mehr als ein' if units else 'kein'} Satz des Kommentars hat diesen Text")
        (unit,) = units
        if any(u.unit_id == unit.unit_id for u in found.get((entry.position,), ())):
            raise ValueError(f"{name}: steht für diese Position schon auf dem Bogen")
        if any((p, u.unit_id) == (entry.position, unit.unit_id) for p, u in out):
            raise ValueError(f"{name}: doppelt angemeldet")
        out.append((entry.position, unit))
    return out


def _text_entry(unit: ec.Unit, cut: Sequence[ec.Unit], records: Mapping[str, dict]) -> dict:
    first = unit.segments[0]
    rec = records[first.passage_id]
    same = [u for u in cut if u.section == unit.section and u.segments[0].document_sha256 == first.document_sha256]
    at = next(n for n, u in enumerate(same) if u.unit_id == unit.unit_id)
    before = _context(same[at - 1]) if at > 0 else None
    after = _context(same[at + 1]) if at + 1 < len(same) else None
    return {
        "text": unit.text,
        "kind": unit.kind,
        "document_sha256": first.document_sha256,
        "edition": first.edition,
        "document_title": rec.get("document_title"),
        "section": unit.section,
        "section_title": rec.get("section_title"),
        "pages": sorted({s.page for s in unit.segments}),
        "url": rec.get("source_url"),
        "before": before,
        "after": after,
        "problems": list(unit.problems),
    }


def _context(unit: ec.Unit) -> str:
    if unit.problems:
        return f"(nicht sicher geschnitten, siehe Original S. {unit.segments[0].page})"
    return f"«{unit.text}»"


def _cards(brief: dict, rows: ea.RowReader) -> list[dict]:
    """The cards the sheet prints beside the decisions: a text card with both wordings whole, not
    its computed difference (the answer's, no input of a decision: a filled sheet keeps its
    version)."""
    value = ea.value_card(brief, FROM, TO)
    return [
        e.model_dump(exclude={"difference"}) if e.kind == "text" else e.model_dump()
        for e in (value, *ea.text_cards(brief, FROM, TO, rows))
    ]


# --------------------------------------------------------------------------- #
# The sheet: German, plain, the texts once, one decision block per target row
# --------------------------------------------------------------------------- #


def _card_line(card: dict) -> str:
    if card["kind"] == "value":
        pages = ", ".join(f"{s['label']} vom {ea.long_date(s['edition'])} S. {s['page']}" for s in card["sources"])
        if card["state"] == "geändert":
            return (
                f"Taxpunkte {card['from_value']} → {card['to_value']} TP (Differenz "
                f"{card['difference']} TP, berechnet). Quellen: {pages}."
            )
        return f"Taxpunkte unverändert {card['to_value']} TP. Quellen: {pages}."
    if card["kind"] == "text":
        cells = " und ".join(
            f"{ea.long_date(s['edition'])} Zelle {s['cells'][0]}"
            for s in card["sources"]
            if s["mode"] == "cells"
        )
        rows = "".join(
            f"; {s['label']} S. {s['page']}" for s in card["sources"] if s["mode"] == "row"
        )
        return (
            f"Spalte {card['column']} ({cells}{rows}): vorher «{card['from_text']}», neu "
            f"«{card['to_text']}». Aus den beiden Listenfassungen übernommen."
        )
    return f"Hinweis: {card['text']}" + (f" (Spalte {card['column']})" if card.get("column") else "")


def _opening(text: str) -> str:
    """The start of a text, to find it in part 1 (where it stands in full)."""
    words = text.split()
    return "beginnt «" + " ".join(words[:10]) + (" …»" if len(words) > 10 else "»")


def _minutes(body: dict) -> int:
    words = sum(
        len(t["text"].split()) + len((t["before"] or "").split()) + len((t["after"] or "").split())
        for t in body["texts"]
    )
    blocks = sum(1 for r in body["rows"] if r["status"] == "open")
    return 5 * math.ceil((words / WORDS_PER_MINUTE + blocks * SECONDS_PER_BLOCK / 60) / 5)


def render(body: dict) -> str:
    """The sheet as Markdown: only its ``- [ ]`` lines are read back."""
    open_rows = [r for r in body["rows"] if r["status"] == "open"]
    blocked = [r for r in body["rows"] if r["status"] == "blocked"]
    p = body["provenance"]
    out = [
        "# Freigabebogen Block 1: Belegantwort Januar → Juli 2026",
        "",
        f"Fassung `{body['sheet']}`. Erstellt ohne Modell aus dem gespeicherten Vergleich "
        f"`{body['comparison_key'][:12]}` (Passagenindex {p.get('index_schema')}, Revision "
        f"{p.get('index_revision')}, Briefe Version {p.get('brief_version')}).",
        "",
        "## So kreuzen Sie an",
        "",
        "- Ersetzen Sie in einer Zeile `[ ]` durch `[x]`. Gelesen werden nur diese Kästchen; "
        "anderer Text, den Sie hier ändern, wird nicht übernommen.",
        "- Ein Satz wird nur gezeigt, wenn in seinem Block genau eine Rolle, pro Position genau "
        "eine Brücke und «Anfang und Ende des Satzes stimmen» angekreuzt sind (bei einer Brücke "
        "über einen anderen Satz, daneben oder im Abschnitt, zusätzlich «Brückensatz stimmt»).",
        "- «nicht zeigen» und Blöcke ohne Kreuz geben nichts frei.",
        "- Ein Block, dessen Prüfsumme nicht mehr stimmt, wird abgelehnt: bitte nur die Kästchen "
        "ändern.",
        "- Die Rolle sagt, wofür der Satz in der Antwort steht. Inkrafttreten gilt nur für die "
        "genannte Änderung; Zusammenhang nur für genau dieses Paar.",
        f"- Umfang: {len(open_rows)} Entscheidungen zu {len(body['texts'])} verschiedenen "
        f"Sätzen, {len(blocked)} gesperrte Zeilen ohne Kästchen. Lesezeit ehrlich geschätzt: "
        f"etwa {_minutes(body)} Minuten.",
        "- Wenn Sie fertig sind, schreiben Sie in der Sitzung «Freigaben fertig».",
        "",
        "## Teil 1: Die Sätze, jeder einmal",
        "",
    ]
    for t in body["texts"]:
        pages = ", ".join(f"S. {n}" for n in t["pages"])
        link = f"{t['url']}#page={t['pages'][0]}" if t["url"] else None
        out += [
            f"### {t['text_id']} · {pages}, Abschnitt {t['section']}"
            + (" · Aufzählung" if t["kind"] == "list" else ""),
            "",
            f"> {t['text']}",
            "",
            f"- Davor: {t['before'] or 'nichts im Abschnitt'}",
            f"- Danach: {t['after'] or 'nichts im Abschnitt'}",
            f"- Quelle: {t['document_title'] or 'Kommentar des BAG'}, Fassung vom "
            f"{ea.long_date(t['edition'])}, {pages}, Abschnitt {t['section']} "
            f"«{t['section_title']}»"
            + (f", [Original öffnen]({link})" if link else "")
            + f", SHA-256 `{t['document_sha256'][:12]}`",
        ]
        if t["problems"]:
            out.append("- Gesperrt: " + "; ".join(t["problems"]))
        out.append("")
    out += ["## Teil 2: Die Entscheidungen, pro Ziel", ""]
    texts = {t["text_id"]: t for t in body["texts"]}
    targets: list[tuple[str, ...]] = []
    for r in body["rows"]:
        if tuple(r["target"]) not in targets:
            targets.append(tuple(r["target"]))
    for target in targets:
        if len(target) == 1:
            out += [f"### Position {target[0]}", ""]
            out += [f"- Karte: {_card_line(c)}" for c in body["cards"][target[0]]]
        else:
            out += [f"### Paar {target[0]} und {target[1]}", ""]
            for position in target:
                out += [f"- Karte {position}: {_card_line(c)}" for c in body["cards"][position]]
        out.append("")
        for r in (r for r in body["rows"] if tuple(r["target"]) == target):
            t = texts[r["text_id"]]
            head = f"#### {r['row_id']} · Satz {r['text_id']} · S. {', '.join(map(str, t['pages']))}"
            if r["status"] == "blocked":
                out += [
                    head + " · GESPERRT",
                    "",
                    f"Prüfsumme: `{r['checksum']}`",
                    "",
                    f"Satz {r['text_id']}: {_opening(r['text'])}",
                    "",
                    "Gesperrt, nicht freigebbar: " + "; ".join(r["problems"]) + ".",
                    "",
                ]
                continue
            out += [head, "", f"Prüfsumme: `{r['checksum']}`", "", f"Satz {r['text_id']}: {_opening(r['text'])}", ""]
            out.append("Brücke (genau eine pro Position):")
            out.append("")
            for position, options in r["bridges"].items():
                for b in options:
                    out.append(f"- [ ] {r['row_id']}.bruecke.{b['option']}: {b['shown']}")
            out += ["", "Rolle (genau eine):", ""]
            for role in r["roles"]:
                label = role["heading"] + (f" (nur für: {role['for']})" if role.get("for") else "")
                out.append(f"- [ ] {r['row_id']}.rolle.{role['option']}: {label}")
            out.append(f"- [ ] {r['row_id']}.rolle.nicht-zeigen: nicht zeigen")
            out += ["", "Bestätigung:", "", f"- [ ] {r['row_id']}.satz: Anfang und Ende des Satzes stimmen"]
            if any(b["kind"] in _BY_SENTENCE for options in r["bridges"].values() for b in options):
                out.append(f"- [ ] {r['row_id']}.brueckensatz: Brückensatz stimmt")
            out.append("")
    if body["lost"]:
        out += ["## Fundstellen ohne Satz", ""] + [f"- {x}" for x in body["lost"]] + [""]
    return "\n".join(out)


# --------------------------------------------------------------------------- #
# Reading the ticks back
# --------------------------------------------------------------------------- #

_BLOCK = re.compile(r"^#### (Z\d+)\b")
_CHECKSUM = re.compile(r"^Prüfsumme: `([0-9a-f]+)`")
_VERSION = re.compile(r"Fassung `(block1-[0-9a-f]+)`")
_TICK = re.compile(r"^- \[([ xX])\] (Z\d+)\.([a-z0-9._\-]+):")


def ticks(sheet: str) -> tuple[dict[str, dict], list[dict]]:
    """Per block its checksum and ticked boxes, and the blocks rejected for their form (a block
    named twice, a box outside its block)."""
    blocks: dict[str, dict] = {}
    rejected: list[dict] = []
    current = None
    for line in sheet.splitlines():
        head = _BLOCK.match(line)
        if head:
            current = head.group(1)
            if current in blocks:
                rejected.append({"row_id": current, "reason": "Block doppelt"})
                blocks[current]["duplicate"] = True
            else:
                blocks[current] = {"checksum": None, "ticked": [], "duplicate": False}
            continue
        if line.startswith("## ") or line.startswith("### "):
            current = None
            continue
        sum_ = _CHECKSUM.match(line)
        if sum_ and current:
            blocks[current]["checksum"] = sum_.group(1)
            continue
        tick = _TICK.match(line)
        if tick:
            mark, row_id, box = tick.groups()
            if row_id != current:
                rejected.append({"row_id": row_id, "reason": "Kästchen ausserhalb seines Blocks"})
                if row_id in blocks:
                    blocks[row_id]["duplicate"] = True
                continue
            if mark in "xX":
                blocks[current]["ticked"].append(box)
    return blocks, rejected


def _altered(body: dict, sheet: str) -> str | None:
    """Why the state cannot be read against this sheet, or None: the state as generated (its
    version is the hash of the rest of it), the sheet of that version, no row ID twice."""
    if body.get("sheet") != f"block1-{_sha({k: v for k, v in body.items() if k != 'sheet'})[:12]}":
        return "abgelehnt: Zustand verändert"
    named = _VERSION.search(sheet)
    if named is None or named.group(1) != body["sheet"]:
        return "abgelehnt: Bogen einer anderen Fassung"
    ids = [r.get("row_id") for r in body["rows"]]
    if len(set(ids)) != len(ids):
        return "abgelehnt: Zeile doppelt im Zustand"
    return None


def read(sheet: str, body: dict) -> dict:
    """The approvals file from the ticks: every row of the state with its status; ``approved``
    rows carry what the answer binds (comparison, target, role, changes, segments, bridges).
    Every field but the ticks comes from the generated state, and only from a state as generated:
    its version and every row's checksum are computed again before a tick is taken (_altered)."""
    blocks, rejected = ticks(sheet)
    altered = _altered(body, sheet)
    if altered is not None:
        rejected.append({"row_id": "*", "reason": altered})
    known = {r["row_id"]: r for r in body["rows"]}
    for row_id in blocks:
        if row_id not in known:
            rejected.append({"row_id": row_id, "reason": "unbekannter Block"})
    rows = []
    for row in body["rows"]:
        block = blocks.get(row["row_id"])
        # a row whose fields are not the ones its checksum was made from takes no tick
        changed = None if _sha({k: v for k, v in row.items() if k != "checksum"})[:16] == row.get("checksum") else (
            "abgelehnt: Zeile im Zustand verändert"
        )
        base = {
            "row_id": row["row_id"],
            "sheet": body["sheet"],
            "comparison_key": body["comparison_key"],
            "target": row["target"],
            "text_sha256": hashlib.sha256(row["text"].encode("utf-8")).hexdigest(),
        }
        refused = altered or changed
        status, reason, chosen = ("undecided", refused, None) if refused else _decide(row, block)
        if status == "approved":
            role, picked = chosen
            rows.append(
                {
                    **base,
                    "status": "approved",
                    "role": role["role"],
                    "changes": role["changes"],
                    "segments": row["segments"],
                    "bridges": [
                        {k: v for k, v in b.items() if k not in ("shown", "option")} for b in picked
                    ],
                }
            )
        else:
            rows.append({**base, "status": status, "reason": reason})
        if altered is None and status == "undecided" and (reason or "").startswith("abgelehnt") and (block is not None or changed):
            rejected.append({"row_id": row["row_id"], "reason": reason})
    return {
        "schema": ea.APPROVALS_SCHEMA,
        "comparison_key": body["comparison_key"],
        "sheet": body["sheet"],
        # every target the sheet searched, one without rows included: the answer states "nothing
        # found" only for these, any other target is "not checked"
        "targets": [list(t) for t in targets()],
        "rows": rows,
        "rejected": rejected,
    }


def carry(old_sheet: str, old_body: dict, new_body: dict) -> tuple[str, list[str], list[str]]:
    """The new sheet with the ticks of the filled one, mechanically: a block's boxes are ticked
    again only where the new state holds the same row ID with the same checksum (then its texts,
    bridges and roles are those that were ticked). Returns the sheet, the blocks carried and the
    ticked blocks that arrive blank because their row changed. A filled sheet that cannot be read
    against its own state carries nothing (ValueError)."""
    altered = _altered(old_body, old_sheet)
    if altered is not None:
        raise ValueError(altered)
    blocks, rejected = ticks(old_sheet)
    if rejected:
        raise ValueError(f"abgelehnt: {rejected}")
    old = {r["row_id"]: r["checksum"] for r in old_body["rows"]}
    new = {r["row_id"]: r["checksum"] for r in new_body["rows"]}
    text = render(new_body)
    carried, dropped = [], []
    for row_id, block in blocks.items():
        if not block["ticked"]:
            continue
        if block["checksum"] != old.get(row_id) or new.get(row_id) != old.get(row_id):
            dropped.append(row_id)
            continue
        for box in block["ticked"]:
            line = f"- [ ] {row_id}.{box}:"
            if text.count(line) != 1:
                raise ValueError(f"{row_id}.{box}: box not once in the new sheet")
            text = text.replace(line, f"- [x] {row_id}.{box}:")
        carried.append(row_id)
    return text, carried, dropped


def _decide(row: dict, block: dict | None):
    if row["status"] == "blocked":
        if block and block["ticked"]:
            return "blocked", "abgelehnt: gesperrte Zeile angekreuzt; " + "; ".join(row["problems"]), None
        return "blocked", "; ".join(row["problems"]), None
    if block is None:
        return "undecided", "Block fehlt im Bogen", None
    if block["duplicate"]:
        return "undecided", "abgelehnt: Block doppelt", None
    if block["checksum"] != row["checksum"]:
        return "undecided", "abgelehnt: Prüfsumme geändert", None
    options = {f"bruecke.{b['option']}": b for bs in row["bridges"].values() for b in bs}
    role_options = {f"rolle.{r['option']}": r for r in row["roles"]}
    boxes = {*options, *role_options, "rolle.nicht-zeigen", "satz"}
    if any(b["kind"] in _BY_SENTENCE for b in options.values()):
        boxes.add("brueckensatz")
    ticked = block["ticked"]
    if any(t not in boxes for t in ticked):
        return "undecided", "abgelehnt: unbekanntes Kästchen", None
    if len(set(ticked)) != len(ticked):
        return "undecided", "abgelehnt: Kästchen doppelt", None
    if not ticked:
        return "undecided", None, None
    if "rolle.nicht-zeigen" in ticked:
        if len(ticked) > 1:
            return "undecided", "«nicht zeigen» und weitere Kreuze zugleich", None
        return "nicht zeigen", None, None
    picked_roles = [role_options[t] for t in ticked if t in role_options]
    picked = [options[t] for t in ticked if t in options]
    if len(picked_roles) != 1:
        return "undecided", "nicht genau eine Rolle angekreuzt", None
    if sorted(b["position"] for b in picked) != sorted(row["target"]):
        return "undecided", "nicht genau eine Brücke pro Position angekreuzt", None
    if "satz" not in ticked:
        return "undecided", "Anfang und Ende des Satzes nicht bestätigt", None
    if any(b["kind"] in _BY_SENTENCE for b in picked) and "brueckensatz" not in ticked:
        return "undecided", "Brückensatz nicht bestätigt", None
    return "approved", None, (picked_roles[0], picked)


# --------------------------------------------------------------------------- #
# The shell: the stored comparison, the index revision, the checked originals
# --------------------------------------------------------------------------- #


def load() -> dict:  # pragma: no cover - the installation's data, run by hand
    """The inputs of ``state`` from the installation: the store, the index revision, the
    verified originals."""
    import analyst_api  # noqa: PLC0415 - the shell only
    import analyst_store  # noqa: PLC0415
    import edition_import  # noqa: PLC0415
    import product_index  # noqa: PLC0415

    url = analyst_store.url_from_environment()
    if url is None:
        raise SystemExit("TARIFHUB_ANALYST_STORE_URL is not set")
    # one approval of the served manifest, as the API takes per request: the lock bound to it is
    # applied to the comparison before a brief is read, and to the index and the originals after
    approved = analyst_api.DOCUMENTS.approve()
    with analyst_store.Store(url) as store:
        comparison = store.comparison(COMPARISON)
        if comparison is None:
            raise SystemExit("the prepared comparison is not in the store")
        try:
            analyst_api._refuse_locked(comparison, approved)
        except analyst_api._Refusal as refusal:
            raise SystemExit(f"refused: {refusal.title}") from None
        briefs = {p: store.brief(COMPARISON, p) for p in SINGLES}
    summary = comparison["summary"]
    revision = summary["index"]["revision"]
    index = product_index.ProductIndex.open(
        url,
        embedder=ea.NoModel(),
        count_passage_tokens=ea.NoModel(),
        count_query_tokens=ea.NoModel(),
        settings=None,
    )
    try:
        records = product_index.records(index, revision, lock=approved.lock)
    finally:
        index.close()
    records = {k: r for k, r in records.items() if r["edition"] in (FROM, TO)}
    documents = {
        sha: analyst_api.DOCUMENTS.verified(sha, approved)[0]
        for sha in {r["document_sha256"] for r in records.values()}
    }
    layout = ec.PdfLayout(documents)
    cut = ec.units(records, layout)
    pages = {
        (r["document_sha256"], r["page"]): layout.words(r["document_sha256"], r["page"])
        for r in records.values()
    }
    cut = ec.checked(cut, pages)
    cache: dict[tuple[str, str], object] = {}

    def row(sha: str, position: str):
        if (sha, position) not in cache:
            data, document = analyst_api.DOCUMENTS.verified(sha, approved)
            cache[(sha, position)] = analyst_api.workbook_row(data, document, position)
        return cache[(sha, position)]

    def rows(sha: str, position: str):
        view = row(sha, position)
        return {c.column: (c.cell, c.raw) for c in view.cells}

    def designation(sha: str, position: str) -> dict | None:
        view = row(sha, position)
        cells = {c.column: c for c in view.cells}
        name, number = cells.get("Bezeichnung"), cells.get("Pos.-Nr.")
        if name is None or number is None or not name.raw:
            return None
        return {
            "document_sha256": sha,
            "edition": view.edition,
            "sheet": view.sheet,
            "cell": name.cell,
            "position_cell": number.cell,
            "text": name.raw,
        }

    return {
        "briefs": briefs,
        "records": records,
        "cut": cut,
        "designation": designation,
        "rows": rows,
        "provenance": {
            "index_schema": summary["index"]["schema"],
            "index_revision": revision,
            "brief_version": summary["derivation"]["brief_version"],
            "current_brief_version": edition_import.BRIEF_VERSION,
            "documents": sorted(documents),
        },
        "follow_ups": FOLLOW_UPS,
        "section_sentences": SECTION_SENTENCES,
    }


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def main(argv: Iterable[str]) -> int:  # pragma: no cover - run by hand
    command = next(iter(argv), "")
    if command == "build":
        body = state(**load())
        _write(STATE, json.dumps(body, ensure_ascii=False, indent=1) + "\n")
        _write(SHEET, render(body) + "\n")
        if not APPROVALS.exists():
            empty = {
                "schema": ea.APPROVALS_SCHEMA,
                "comparison_key": COMPARISON,
                "sheet": None,
                "rows": [],
            }
            _write(APPROVALS, json.dumps(empty, ensure_ascii=False, indent=1) + "\n")
        counts = {s: sum(1 for r in body["rows"] if r["status"] == s) for s in ("open", "blocked")}
        print(json.dumps({"sheet": body["sheet"], "rows": len(body["rows"]), "texts": len(body["texts"]), **counts}))
        return 0
    if command == "rebuild":  # build, carrying the filled sheet's ticks to every unchanged block
        old_body = json.loads(STATE.read_text(encoding="utf-8"))
        old_sheet = SHEET.read_text(encoding="utf-8")
        body = state(**load())
        text, carried, dropped = carry(old_sheet, old_body, body)
        _write(STATE, json.dumps(body, ensure_ascii=False, indent=1) + "\n")
        _write(SHEET, text + "\n")
        changed = [
            r["row_id"]
            for r in body["rows"]
            if {o["row_id"]: o["checksum"] for o in old_body["rows"]}.get(r["row_id"]) != r["checksum"]
        ]
        print(json.dumps({"sheet": body["sheet"], "carried": len(carried), "dropped": dropped, "changed": changed}))
        return 0
    if command == "read":
        body = json.loads(STATE.read_text(encoding="utf-8"))
        approvals = read(SHEET.read_text(encoding="utf-8"), body)
        _write(APPROVALS, json.dumps(approvals, ensure_ascii=False, indent=1) + "\n")
        counts: dict[str, int] = {}
        for r in approvals["rows"]:
            counts[r["status"]] = counts.get(r["status"], 0) + 1
        print(json.dumps({"sheet": body["sheet"], **counts, "rejected": approvals["rejected"]}, ensure_ascii=False))
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":  # pragma: no cover
    sys.path.insert(0, str(HERE))
    raise SystemExit(main(sys.argv[1:]))

