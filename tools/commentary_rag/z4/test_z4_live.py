"""Offline tests of the live adapters of the Z4 runner (``z4_live``).

The extractor adapter is observed through the runner (``run_matrix`` variant C and its record
check), the Claude adapter at the HTTP transport behind the real ``anthropic`` client. Every
text is invented; no model, no network, no paid call.
"""

from __future__ import annotations

import json
import sys
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_books as zb
import z4_dryrun as dry
import z4_live as live
import z4_questions as zq
import z4_runner as zr

JUL = dry.EDITIONS[1]
PASSAGE = (
    "Die Position 9101.00 wird von 12,5 auf 14,0 Taxpunkte angehoben. "
    "Die Position 9102.00 wird gestrichen."
)


def _run(tmp_path: Path, generator, extractor, **kwargs) -> dict:
    questions = tmp_path / "questions.json"
    questions.write_text(
        json.dumps(dry.toy_question_set(), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    record = tmp_path / "questions.freeze.json"
    zq.freeze(questions, record, now="2026-12-08T12:00:00Z", families=dry.TOY_FAMILIES)
    return zr.run_matrix(
        questions,
        record,
        families=dry.TOY_FAMILIES,
        generator=generator,
        snapshot=dry.toy_snapshot(),
        extractor=extractor,
        books=zb.Books(limit_usd=Decimal("0"), folder=tmp_path / "books"),
        out=tmp_path / "out",
        run_id="run-test",
        code_commit="0" * 40,
        clock=dry.Clock(),
        **kwargs,
    )


def test_the_passage_extractor_gives_z3_records_with_offsets_into_the_passage() -> None:
    extractor = live.PassageExtractor(live.regex_backend, model="regex-arm")

    data, reason = zr.validate_records(extractor.extract(PASSAGE, JUL), PASSAGE)

    assert reason is None
    raised, deleted = data["aenderungen"]
    assert raised == {
        "position": "9101.00",
        "art": ["tarif"],
        "gueltig_ab": JUL,
        "tp_alt": "12.5",
        "tp_neu": "14.0",
        "beleg": [13, 20],
        "begruendung": None,
    }
    assert deleted["position"] == "9102.00" and deleted["art"] == []
    start, end = deleted["beleg"]
    assert (start, PASSAGE[start:end]) == (78, "9102.00")  # in the second sentence


def test_variant_c_hands_the_adapter_s_records_to_the_generator(tmp_path: Path) -> None:
    generator = dry.ScriptedGenerator(dry.toy_script)
    extractor = live.PassageExtractor(live.regex_backend, model="regex-arm")

    result = _run(
        tmp_path, generator, extractor, question_ids=("Q1",), variants=("C",)
    )

    record = result["records"][0]
    assert record["outcome"] == "answer"
    assert record["extractor"]["errors"] == []
    assert (record["extractor"]["valid"], record["extractor"]["records"]) == (10, 10)
    assert '<records passage="jul/p01">' in generator.requests[0].messages[0]["content"]
    assert (extractor.sentences, extractor.errors) == (10, 0)


def test_a_passage_whose_every_sentence_fails_is_an_extractor_failure() -> None:
    def broken(edition: str, sentence: str) -> str:
        raise RuntimeError("Modell nicht geladen")

    extractor = live.PassageExtractor(broken, model="broken")

    try:
        extractor.extract(PASSAGE, JUL)
    except live.ExtractorFailed as failed:
        assert "2 of 2" in str(failed)
    else:
        raise AssertionError("a passage without one read sentence must not look read")
    assert (extractor.sentences, extractor.errors) == (2, 2)
