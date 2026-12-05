"""Variant C: change-extractor records beside retrieved passages, marked as data.

:func:`extract_context` cuts each retrieved passage into sentences with the splitter that cut the
training sentences, sends every sentence that writes a position code to the extractor (one call
per sentence, the extractor's contract), and returns the records with their offsets mapped into
the passage text: ``passage.text[start:end]`` is the evidence the record points to. The records are
model output (ADR-034): :func:`render_context` writes them as an escaped data block that says so, and
they never replace an official value; the deterministic edition comparison stays authoritative.

Failure handling: an answer that is invalid under the contract, or an extractor call that
raises, drops the records of that sentence only and counts one extractor error; the passage
itself always goes on to the generator unchanged. A record for a position the sentence does
not write is dropped and counted as invented.
"""

from __future__ import annotations

import html
import sys
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce

Extractor = Callable[[str, str], str]  # (edition, sentence) -> the model's raw answer
SOURCE_LABEL = "Change Extractor (Modellausgabe, ADR-034)"
NOTICE = (
    "Modellausgabe des Change Extractors, keine amtlichen Werte; massgeblich sind die "
    "Werte des Listenvergleichs. Offsets zeigen in den Passagentext."
)


@dataclass(frozen=True)
class PassageRecord:
    """One extractor record of one passage, offsets into the passage text."""

    passage_id: str
    edition: str
    sentence_start: int
    sentence_end: int
    position: str
    art: tuple[str, ...]
    gueltig_ab: str
    tp_alt: str | None
    tp_neu: str | None
    beleg: tuple[int, int] | None
    begruendung: tuple[int, int] | None
    quelle: str = SOURCE_LABEL


@dataclass(frozen=True)
class ExtractorContext:
    """The records of a set of passages and what went wrong while getting them."""

    records: tuple[PassageRecord, ...]
    passages: int
    sentences_sent: int
    errors: int
    error_details: tuple[str, ...]
    invented: int


def extract_context(
    passages: Sequence[object], extractor: Extractor
) -> ExtractorContext:
    """Run the extractor over every code-bearing sentence of ``passages`` (objects or mappings with
    ``passage_id``, ``edition`` and ``text``)."""

    records: list[PassageRecord] = []
    details: list[str] = []
    sent = invented = 0
    for passage in passages:
        passage_id, edition, text = (
            _field(passage, k) for k in ("passage_id", "edition", "text")
        )
        for start, end in ce.split_sentences(text):
            sentence = text[start:end]
            if not ce.mentions(sentence):
                continue
            sent += 1
            try:
                parsed = ce.parse_output(extractor(edition, sentence), sentence)
            except Exception as error:  # noqa: BLE001 - any extractor failure is one error
                details.append(f"{passage_id}@{start}: {type(error).__name__}: {error}")
                continue
            if not parsed.contract_valid:
                details.append(f"{passage_id}@{start}: {parsed.error}")
                continue
            named = {code for code, _, _ in ce.mentions(sentence)}
            for r in parsed.records:
                if r.position not in named:
                    invented += 1
                    continue
                records.append(
                    PassageRecord(
                        passage_id=passage_id,
                        edition=edition,
                        sentence_start=start,
                        sentence_end=end,
                        position=r.position,
                        art=r.art,
                        gueltig_ab=r.gueltig_ab,
                        tp_alt=r.tp_alt,
                        tp_neu=r.tp_neu,
                        beleg=_shift(r.beleg, start),
                        begruendung=_shift(r.begruendung, start),
                    )
                )
    return ExtractorContext(
        records=tuple(records),
        passages=len(passages),
        sentences_sent=sent,
        errors=len(details),
        error_details=tuple(details),
        invented=invented,
    )


def render_context(context: ExtractorContext, passages: Sequence[object]) -> str:
    """The records as an escaped data block for the generator's prompt (variant C)."""

    texts = {_field(p, "passage_id"): _field(p, "text") for p in passages}
    lines = [
        f'<extraktion hinweis="{html.escape(NOTICE, quote=True)}" '
        f'fehler="{context.errors}">'
    ]
    if not context.records:
        lines.append("<!-- keine Einträge -->")
    for r in context.records:
        attributes = {
            "passage": r.passage_id,
            "position": r.position,
            "art": ",".join(r.art),
            "gueltig_ab": r.gueltig_ab,
            "tp_alt": r.tp_alt or "",
            "tp_neu": r.tp_neu or "",
            "beleg": _offsets(r.beleg),
            "begruendung": _offsets(r.begruendung),
        }
        head = " ".join(
            f'{k}="{html.escape(v, quote=True)}"' for k, v in attributes.items()
        )
        quote = texts[r.passage_id][r.beleg[0] : r.beleg[1]] if r.beleg else ""
        lines.append(f"<eintrag {head}>{html.escape(quote, quote=False)}</eintrag>")
    lines.append("</extraktion>")
    return "\n".join(lines) + "\n"


def _field(passage: object, key: str) -> str:
    return passage[key] if isinstance(passage, Mapping) else getattr(passage, key)


def _shift(span: tuple[int, int] | None, by: int) -> tuple[int, int] | None:
    return None if span is None else (span[0] + by, span[1] + by)


def _offsets(span: tuple[int, int] | None) -> str:
    return "" if span is None else f"{span[0]}-{span[1]}"
