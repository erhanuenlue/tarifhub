"""The live adapters of the Z4 runner: what stands behind its ``Extractor`` and ``Generator``.

``PassageExtractor`` is variant C's extractor. The Z3 extractor reads one sentence at a time
(ADR-034); the runner hands over one passage. The adapter cuts the passage with the Z3 splitter,
sends every sentence that writes a position code to its backend (``extractor_context``) and
returns the records in the Z3 contract's JSON, their offsets mapped into the passage text. A
record without evidence in the passage is left out. ``regex_backend`` is the free, deterministic
regex arm of Z3; any ``(edition, sentence) -> raw answer`` callable (the local MLX model) fits.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import change_extractor as ce
import extractor_context


class ExtractorFailed(RuntimeError):
    """The backend read none of a passage's sentences: the passage goes on without records."""


def regex_backend(edition: str, sentence: str) -> str:
    """Z3's regex arm as an extractor backend: no model, no cost, the same answer every time."""

    return ce.target_json(ce.regex_extract(sentence, edition))


class PassageExtractor:
    """The runner's ``Extractor`` over a sentence-level Z3 backend.

    ``sentences``, ``errors`` and ``invented`` count, over the adapter's life, the sentences
    sent, the sentences whose answer failed and the records naming a position their sentence
    does not write.
    """

    def __init__(self, backend: extractor_context.Extractor, *, model: str) -> None:
        self._backend = backend
        self.model = model
        self.sentences = 0
        self.errors = 0
        self.invented = 0

    def extract(self, text: str, edition: str) -> str:
        """The Z3 records of one passage as ``{"aenderungen": [...]}``."""

        passage = {"passage_id": "passage", "edition": edition, "text": text}
        context = extractor_context.extract_context([passage], self._backend)
        self.sentences += context.sentences_sent
        self.errors += context.errors
        self.invented += context.invented
        if context.sentences_sent and context.errors == context.sentences_sent:
            raise ExtractorFailed(
                f"{context.errors} of {context.sentences_sent} sentences failed: "
                f"{context.error_details[0]}"
            )
        records = [
            {
                "position": r.position,
                "art": list(r.art),
                "gueltig_ab": r.gueltig_ab,
                "tp_alt": r.tp_alt,
                "tp_neu": r.tp_neu,
                "beleg": list(r.beleg),
                "begruendung": None if r.begruendung is None else list(r.begruendung),
            }
            for r in context.records
            if r.beleg is not None
        ]
        return json.dumps({"aenderungen": records}, ensure_ascii=False)
