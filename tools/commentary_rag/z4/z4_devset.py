"""The synthetic development set of Z4: an invented commentary in three editions and four
questions over it, for running the whole path (generator, extractor, judges, scores) live
without any real commentary text, test family or protected question.

Everything here is invented: the positions 9101.00 to 9109.00, their names, values and dates
exist in no list. The set covers the four cases the scores distinguish:

* ``D1``: a tariff change with its date (the regex arm of the extractor reads it for variant C).
* ``D2``: a deletion.
* ``D3``: a value asked for one edition while a later edition changes it again.
* ``D4``: a position the material does not mention, so an abstention is expected.

The embedder is a deterministic stand-in (hashed word counts): no model is loaded. The real
retriever ranks over it, so BM25, dense and the hybrid fusion all run as in the product.
"""

from __future__ import annotations

import hashlib
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import retrieval
import z4_questions as zq
import z4_runner as zr

EDITIONS = ("2024-01-01", "2024-07-01", "2025-01-01")
STEMS = {"2024-01-01": "jan24", "2024-07-01": "jul24", "2025-01-01": "jan25"}
FAMILIES = {
    f"F-dev-0{n}": {"role": "dev", "exposure": "exposed", "years": ("2024", "2025")}
    for n in range(1, 5)
}
FILLER = (
    "Die Beispielanalysen werden nach den allgemeinen Bestimmungen der Beispielliste "
    "abgerechnet.",
    "Für die Beispielanalysen gelten die Qualitätsanforderungen des erfundenen Anhangs.",
    "Die Kumulation mehrerer Beispielanalysen am selben Tag ist im Anhang geregelt.",
)
PASSAGES = {
    "2024-01-01": (
        "Dieser erfundene Kommentar erläutert die Beispielliste per 1. Januar 2024. Alle "
        "Positionen und Werte sind frei erfunden.",
        "Die Position 9101.00 (Beispielanalyse Alpha) wird mit 12,5 Taxpunkten bewertet.",
        "Die Position 9102.00 (Beispielanalyse Beta) bleibt unverändert in der Beispielliste.",
        "Die Position 9103.00 (Beispielanalyse Gamma) wird mit 18,0 Taxpunkten bewertet.",
        "Die Position 9105.00 (Beispielanalyse Epsilon) wird neu in die Beispielliste "
        "aufgenommen.",
        *FILLER,
    ),
    "2024-07-01": (
        "Dieser erfundene Kommentar erläutert die Änderungen der Beispielliste per 1. Juli "
        "2024. Alle Positionen und Werte sind frei erfunden.",
        "Die Position 9101.00 wird von 12,5 auf 14,0 Taxpunkte angehoben. Die Änderung gilt "
        "ab 1. Juli 2024.",
        "Die Position 9102.00 wird per 1. Juli 2024 gestrichen.",
        "Die Position 9103.00 wird von 18,0 auf 20,0 Taxpunkte angehoben. Die Änderung gilt "
        "ab 1. Juli 2024.",
        "Die Position 9106.00 (Beispielanalyse Zeta) wird neu aufgenommen und mit 9,0 "
        "Taxpunkten bewertet.",
        *FILLER,
    ),
    "2025-01-01": (
        "Dieser erfundene Kommentar erläutert die Änderungen der Beispielliste per 1. Januar "
        "2025. Alle Positionen und Werte sind frei erfunden.",
        "Die Position 9103.00 wird von 20,0 auf 22,0 Taxpunkte angehoben. Die Änderung gilt "
        "ab 1. Januar 2025.",
        "Die Position 9101.00 bleibt bei 14,0 Taxpunkten.",
        "Die Position 9106.00 wird von 9,0 auf 8,0 Taxpunkte gesenkt.",
        *FILLER,
    ),
}


@dataclass(frozen=True)
class World:
    """A question set with the split and the corpus snapshot it runs over."""

    questions: dict
    families: dict
    snapshot: zr.Snapshot
    editions: tuple[str, ...]


class HashEmbedder:
    """A deterministic stand-in for the e5 embedder: hashed word counts, of length one."""

    DIMENSIONS = 64

    def embed(self, text: str) -> list[float]:
        """The vector of a passage text."""
        return self._vector(text)

    def embed_query(self, text: str) -> list[float]:
        """The vector of a query, in the same space."""
        return self._vector(text)

    def _vector(self, text: str) -> list[float]:
        counts = [0.0] * self.DIMENSIONS
        for word in re.findall(r"\w+", text.casefold()):
            digest = hashlib.sha256(word.encode("utf-8")).digest()
            counts[digest[0] % self.DIMENSIONS] += 1.0
        length = math.sqrt(sum(c * c for c in counts)) or 1.0
        return [c / length for c in counts]


def snapshot() -> zr.Snapshot:
    """The invented corpus: its passage records and the real retriever over them."""

    built, records = [], {}
    for edition in EDITIONS:
        for n, text in enumerate(PASSAGES[edition], start=1):
            pid = f"{STEMS[edition]}/p{n:02d}"
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            built.append(
                corpus.Passage(
                    passage_id=pid,
                    edition=edition,
                    document_sha256="0" * 64,
                    source_url=None,
                    page=n,
                    page_label=f"Seite {n}",
                    section="1",
                    section_title="Erfundener Abschnitt",
                    text=text,
                    text_sha256=digest,
                    tokens=len(text.split()),
                    split="whole",
                )
            )
            records[pid] = {
                "passage_id": pid,
                "edition": edition,
                "page": n,
                "page_label": f"Seite {n}",
                "section": "1",
                "section_title": "Erfundener Abschnitt",
                "document_title": f"Erfundener Kommentar per {edition}",
                "text": text,
                "context": None,
                "text_sha256": digest,
            }
    return zr.Snapshot(
        passages=records, retriever=retrieval.Retriever(built, HashEmbedder())
    )


def question_set() -> dict:
    """The four invented dev questions (tier ``dev``, drafted by a model)."""

    jan, jul, _ = EDITIONS

    def question(qid: str, text: str, editions: list[str], **rest) -> dict:
        return {
            "question_id": qid,
            "family_id": f"F-dev-0{qid[1:]}",
            "use_case": "UC1",
            "question": text,
            "editions": editions,
            "required_statements": [],
            "sources": [],
            "allowed_open_points": [],
            **rest,
        }

    def source(page: int, quote: str) -> dict:
        return {"source_id": "Q1", "edition": jul, "page": page, "quote": quote}

    def statement(sid: str, text: str) -> dict:
        return {"statement_id": sid, "sources": ["Q1"], "text": text}

    return {
        "format": zq.FORMAT,
        "set_id": "z4-devset",
        "tier": "dev",
        "split_sha256": zq.SPLIT_SHA256,
        "author": {
            "author_id": "devset",
            "kind": "model",
            "saw_material_before": True,
            "works_on_system": True,
            "declared_at": "2026-12-08",
        },
        "questions": [
            question(
                "D1",
                "Wie ändert sich die Bewertung der Position 9101.00 per 1. Juli 2024?",
                [jan, jul],
                required_statements=[
                    statement(
                        "S1",
                        "Die Bewertung der Position 9101.00 steigt von 12,5 auf 14,0 "
                        "Taxpunkte.",
                    ),
                    statement("S2", "Die Änderung gilt ab 1. Juli 2024."),
                ],
                sources=[source(2, "von 12,5 auf 14,0 Taxpunkte angehoben")],
                allowed_open_points=["Der Grund der Anhebung ist nicht genannt."],
            ),
            question(
                "D2",
                "Was geschieht mit der Position 9102.00 per 1. Juli 2024?",
                [jul],
                required_statements=[
                    statement("S1", "Die Position 9102.00 wird per 1. Juli 2024 gestrichen.")
                ],
                sources=[source(3, "wird per 1. Juli 2024 gestrichen")],
                allowed_open_points=["Der Grund der Streichung ist nicht genannt."],
            ),
            question(
                "D3",
                "Mit wie vielen Taxpunkten wird die Position 9103.00 in der Ausgabe per "
                "1. Juli 2024 bewertet?",
                [jul],
                required_statements=[
                    statement(
                        "S1",
                        "Die Position 9103.00 wird in der Ausgabe per 1. Juli 2024 mit 20,0 "
                        "Taxpunkten bewertet.",
                    )
                ],
                sources=[source(4, "von 18,0 auf 20,0 Taxpunkte angehoben")],
            ),
            question(
                "D4",
                "Mit wie vielen Taxpunkten wird die Position 9109.00 per 1. Juli 2024 "
                "bewertet?",
                [jul],
                abstention_expected=True,
                allowed_open_points=[
                    "Die Position 9109.00 kommt in den Unterlagen nicht vor."
                ],
            ),
        ],
    }


def world() -> World:
    """The synthetic development world."""

    return World(
        questions=question_set(),
        families=dict(FAMILIES),
        snapshot=snapshot(),
        editions=EDITIONS,
    )
