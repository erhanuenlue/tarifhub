"""The Z4 dry run: the A/B/C runner end to end on a synthetic world with scripted stand-ins.

No model, no network, no paid call, no commentary text: two synthetic editions of 12 passages
each, a stand-in embedder, a scripted generator (``ScriptedGenerator``, free unless prices are
given) and a scripted extractor (``ScriptedExtractor``, valid Z3 records unless told otherwise).
The books are written into the run folder, never into the committed ``results/``.

The world ranks by construction: in each edition passage n holds the term ``TERM`` 12 - n times
among 14 terms and has dense rank n, so BM25, dense and the hybrid fusion all order the passages
p01, p02, ..., p12.

    python3 tools/commentary_rag/z4/z4_dryrun.py --out <empty folder outside the repository>
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import sys
from collections.abc import Callable, Mapping
from dataclasses import replace
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import corpus
import evidence_agent
import retrieval
import z4_books as zb
import z4_questions as zq
import z4_runner as zr

EDITIONS = ("2024-01-01", "2024-07-01")
PREFIX = {"2024-01-01": ("jan", "80"), "2024-07-01": ("jul", "90")}
TERM = "Laborpauschale"
ANSWER_MARK = "Synthetische Antwort"
OUTPUT_TOKENS = 120
MODEL = "scripted-local-1"
TOY_FAMILIES = {
    "F-toy-01": {"role": "dev", "exposure": "exposed", "years": ("2024",)},
    "F-toy-02": {"role": "dev", "exposure": "exposed", "years": ("2024",)},
}
_PASSAGE_ID = re.compile(r'<passage id="([^"]+)"')


def toy_question_set() -> dict:
    """Two synthetic dev questions over the synthetic editions."""

    jul = EDITIONS[1]

    def question(qid: str, family: str, text: str, editions: list[str]) -> dict:
        return {
            "question_id": qid,
            "family_id": family,
            "use_case": "UC1",
            "question": text,
            "editions": editions,
            "required_statements": [
                {
                    "statement_id": "S1",
                    "sources": ["Q1"],
                    "text": f"Die {TERM} wird im Kommentar genannt.",
                }
            ],
            "sources": [{"source_id": "Q1", "edition": jul, "page": 2, "quote": TERM}],
            "allowed_open_points": ["Der Grund der Änderung ist nicht genannt."],
        }

    return {
        "format": zq.FORMAT,
        "set_id": "z4-dryrun",
        "tier": "dev",
        "split_sha256": zq.SPLIT_SHA256,
        "author": {
            "author_id": "dryrun",
            "kind": "model",
            "saw_material_before": True,
            "works_on_system": True,
            "declared_at": "2026-12-02",
        },
        "questions": [
            question(
                "Q1", "F-toy-01", f"Was gilt laut Kommentar für die {TERM}?", [jul]
            ),
            question(
                "Q2",
                "F-toy-02",
                f"Wie verändert sich die {TERM} zwischen den Ausgaben?",
                list(EDITIONS),
            ),
        ],
    }


class ToyEmbedder:
    """The e5 boundary of the synthetic world: a fixed vector per passage, one query vector."""

    def __init__(self, vectors: Mapping[str, list[float]]) -> None:
        self._vectors = dict(vectors)

    def embed(self, text: str) -> list[float]:
        """The passage's fixed vector."""
        return self._vectors[text]

    def embed_query(self, text: str) -> list[float]:
        """The one query vector."""
        return [1.0, 0.0]


def toy_snapshot() -> zr.Snapshot:
    """The synthetic corpus snapshot with the real retriever over it."""

    built, records, vectors = [], {}, {}
    for edition in EDITIONS:
        stem, code = PREFIX[edition]
        for n in range(1, 13):
            pid = f"{stem}/p{n:02d}"
            text = " ".join(
                [TERM] * (12 - n) + ["Zeile"] * n + [f"Position {code}{n:02d}.00"]
            )
            digest = hashlib.sha256(text.encode("utf-8")).hexdigest()
            vectors[text] = [1.0, float(n - 1)]
            built.append(
                corpus.Passage(
                    passage_id=pid,
                    edition=edition,
                    document_sha256="0" * 64,
                    source_url=None,
                    page=n,
                    page_label=f"Seite {n}",
                    section="2.1",
                    section_title="Synthetischer Abschnitt",
                    text=text,
                    text_sha256=digest,
                    tokens=14,
                    split="whole",
                )
            )
            records[pid] = {
                "passage_id": pid,
                "edition": edition,
                "page": n,
                "page_label": f"Seite {n}",
                "section": "2.1",
                "section_title": "Synthetischer Abschnitt",
                "document_title": f"Synthetischer Kommentar per {edition}",
                "text": text,
                "context": None,
                "text_sha256": digest,
            }
    return zr.Snapshot(
        passages=records, retriever=retrieval.Retriever(built, ToyEmbedder(vectors))
    )


def passage_ids(content: str) -> list[str]:
    """The passage IDs of a request content, in order."""

    return _PASSAGE_ID.findall(content)


def tool_call(arguments: Mapping) -> zr.GenResponse:
    """A scripted search request."""

    digest = hashlib.sha256(json.dumps(arguments, sort_keys=True).encode()).hexdigest()[
        :8
    ]
    return zr.GenResponse(
        kind="tool_call",
        tool_call={
            "id": f"call-{digest}",
            "name": evidence_agent.TOOL_NAME,
            "arguments": dict(arguments),
        },
        usage={"output_tokens": 30},
        stop_reason="tool_use",
    )


def toy_script(request: zr.GenRequest) -> zr.GenResponse:
    """Search once while a search is offered, then answer citing the first two passages."""

    searched = any(m.get("role") == "tool" for m in request.messages)
    if request.tool_choice == "auto" and not searched:
        return tool_call({"query": TERM, "seeking": "die Begründung der Änderung"})
    ids = [
        pid for m in request.messages for pid in passage_ids(str(m.get("content", "")))
    ]
    answer = {
        "status": "partial",
        "claims": [
            {
                "text": f"{ANSWER_MARK}: die Passagen nennen die {TERM}.",
                "citations": ids[:2],
            }
        ],
        "missing_evidence": ["Der Grund der Änderung ist nicht genannt."],
    }
    return zr.GenResponse(
        kind="answer",
        text=json.dumps(answer, ensure_ascii=False),
        usage={"output_tokens": OUTPUT_TOKENS},
        stop_reason="end_turn",
    )


class ScriptedGenerator:
    """A generator stand-in: answers by a script, free unless ``prices`` (USD per million
    input and output tokens) are given; counts four characters of the request as one token."""

    def __init__(
        self,
        script: Callable[[zr.GenRequest], zr.GenResponse],
        *,
        family: str = "scripted",
        model: str = MODEL,
        prices: tuple[Decimal, Decimal] | None = None,
    ) -> None:
        self.script = script
        self.family = family
        self.model = model
        self.prices = prices
        self.sent = 0
        self.requests: list[zr.GenRequest] = []
        self.counted: list[int] = []

    def count_input(self, request: zr.GenRequest) -> int:
        """Four characters of the request's JSON as one token."""
        counted = math.ceil(
            len(json.dumps(zr.request_body(request), ensure_ascii=False)) / 4
        )
        self.counted.append(counted)
        return counted

    def ceiling_micro(self, input_tokens: int, decoding: zr.Decoding) -> int:
        """The most one call can cost: the input plus the whole output allowance."""
        if self.prices is None:
            return 0
        inp, out = self.prices
        return math.ceil(input_tokens * inp + decoding.max_output_tokens * out)

    def cost_micro(self, usage: Mapping) -> int | None:
        """The cost of reported usage (micro-USD = tokens x USD per million tokens)."""
        if self.prices is None:
            return 0
        inp, out = self.prices
        return math.ceil(usage["input_tokens"] * inp + usage["output_tokens"] * out)

    def generate(self, request: zr.GenRequest, *, timeout_s: float) -> zr.GenResponse:
        """Run the script once for this request."""
        self.sent += 1
        self.requests.append(request)
        response = self.script(request)
        usage = {"input_tokens": self.counted[-1], **dict(response.usage or {})}
        return replace(response, usage=usage, model=response.model or self.model)


class ScriptedExtractor:
    """An extractor stand-in: one valid record per synthetic passage (its position, a text
    change, the whole passage as evidence); ``overrides`` maps a passage ID to a raw output
    or to an exception to raise. ``calls`` logs the passage IDs it was asked about."""

    model = "scripted-extractor-1"

    def __init__(self, *, overrides: Mapping[str, object] | None = None) -> None:
        self._ids = {p["text"]: pid for pid, p in toy_snapshot().passages.items()}
        self._overrides = dict(overrides or {})
        self.calls: list[str] = []

    def extract(self, text: str, edition: str) -> str:
        """Records for this passage text, or the override."""
        pid = self._ids[text]
        self.calls.append(pid)
        override = self._overrides.get(pid)
        if isinstance(override, Exception):
            raise override
        if override is not None:
            return str(override)
        code = re.search(r"\d{4}\.\d{2}", text).group(0)
        return json.dumps(
            {
                "aenderungen": [
                    {
                        "position": code,
                        "art": ["text"],
                        "gueltig_ab": edition,
                        "tp_alt": None,
                        "tp_neu": None,
                        "beleg": [0, len(text)],
                        "begruendung": None,
                    }
                ]
            }
        )


class Clock:
    """A clock that advances a quarter of a second at every reading."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        """The next reading."""
        self.now += 0.25
        return self.now


def main(argv: list[str] | None = None) -> int:
    """Run the dry run into an empty folder; print the outcome per cell."""

    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="an empty folder outside the repository (or under local/)",
    )
    args = parser.parse_args(argv)
    out = zq.require_local(args.out)
    if out.exists() and any(out.iterdir()):
        parser.error(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    questions = out / "questions.json"
    questions.write_text(
        json.dumps(toy_question_set(), ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    zq.freeze(
        questions, out / "questions.freeze.json", now=zr._now(), families=TOY_FAMILIES
    )
    result = zr.run_matrix(
        questions,
        out / "questions.freeze.json",
        families=TOY_FAMILIES,
        generator=ScriptedGenerator(toy_script),
        snapshot=toy_snapshot(),
        extractor=ScriptedExtractor(),
        books=zb.Books(folder=out / "books"),
        out=out,
        run_id=f"z4-dryrun-{zr._stamp()}",
        code_commit=None,
    )
    for record in result["records"]:
        print(
            record["question_id"],
            record["variant"],
            record["outcome"],
            record["status"],
            f"calls={len(record['calls'])}",
            f"searches={len(record['searches'])}",
        )
    print("stopped:", result["stopped"])
    return 0 if result["stopped"] is None else 1


if __name__ == "__main__":
    raise SystemExit(main())
