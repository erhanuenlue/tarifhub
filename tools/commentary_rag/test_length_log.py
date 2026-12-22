"""Offline tests for what the import logs about long texts (issue #180): the token count of a whole
section, taken before it is cut, says nothing; a stored passage over the model's input limit is
named in one line. A small word-level tokenizer stands in for e5's, and the PDF is generated."""

from __future__ import annotations

import hashlib
import logging
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest
from tokenizers import Tokenizer
from tokenizers.models import WordLevel
from tokenizers.pre_tokenizers import WhitespaceSplit
from transformers import PreTrainedTokenizerFast

sys.path.insert(0, str(Path(__file__).resolve().parent))

import passage_index as pi
import product_index
import run_eval
from test_change_brief import StandInE5
from test_section_reader import PAGES, styled_pdf

from tarifhub_ingest.ingestion import manifest as manifest_io

JUL = "2026-07-01"
FOOTNOTE = "6203.56, 6203.60, 6204.56"  # the generated page's footnote 1 (test_section_reader.PAGES)


def small_model(limit: int) -> SimpleNamespace:
    """What run_eval._counter reads of the e5 model, with one token per word."""
    words = Tokenizer(WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    words.pre_tokenizer = WhitespaceSplit()
    tokenizer = PreTrainedTokenizerFast(
        tokenizer_object=words, unk_token="[UNK]", model_max_length=limit
    )
    return SimpleNamespace(
        tokenizer=tokenizer,
        max_seq_length=limit,
        preprocess=lambda texts: tokenizer(texts, truncation=True, max_length=limit),
    )


@pytest.fixture
def library_log(caplog, monkeypatch):
    """The log with transformers' records in it: the library hands them on to the root logger only
    where the variable CI is set."""
    monkeypatch.setattr(logging.getLogger("transformers"), "propagate", True)
    return caplog


def test_the_count_of_a_long_text_is_whole_and_logs_nothing(library_log) -> None:
    model = small_model(8)
    text = " ".join(["Wort"] * 20)
    assert run_eval._counter(model, "passage")(text) == 21  # the words and the prefix «passage:»
    assert library_log.messages == []
    model.tokenizer(text)  # the control: the same tokenizer still warns whoever asks it plainly
    assert [("(20 > 8)" in m) for m in library_log.messages] == [True]


class CountsOneFootnote(StandInE5):
    """The stand-in e5, giving the footnote a chosen number of tokens."""

    def __init__(self, tokens: int) -> None:
        self.tokens = tokens

    def count(self, text: str, kind: str) -> int:
        """The chosen count for the footnote, else the stand-in's."""
        return self.tokens if text == FOOTNOTE else super().count(text, kind)


def stored(folder: Path, tokens: int) -> dict[str, int]:
    """Index the generated commentary and return the token count of every passage in the index."""
    data = styled_pdf(PAGES)
    (folder / "k.pdf").write_bytes(data)
    document = manifest_io.ManifestDocument(
        kind="commentary_pdf",
        path="k.pdf",
        sha256=hashlib.sha256(data).hexdigest(),
        source_url="https://www.bag.admin.ch/k.pdf",
    )
    source = pi.Source(
        root=folder.resolve(), document=document, role="kommentar", edition=JUL, effective_dates=(JUL,)
    )
    index = product_index.open_index(f"sqlite:///{folder / 'store.db'}", CountsOneFootnote(tokens))
    try:
        index.ingest([source], exclusions=pi.ExclusionList(version=1, status="frozen"))
        rows = index._db.rows("SELECT locator, tokens FROM {p}passage", [])
        return {r["locator"]: r["tokens"] for r in rows}
    finally:
        index.close()


def test_a_stored_passage_over_the_limit_is_named_in_one_line(tmp_path, caplog) -> None:
    assert stored(tmp_path, 513)[f"kommentar/{JUL}/p1/s2.3/fn1"] == 513
    assert [(r.name, r.levelname, r.getMessage()) for r in caplog.records] == [
        (
            "product_index",
            "WARNING",
            f"passage {JUL}/p1/s2.3/fn1 has 513 tokens, over the model's limit of 512: "
            "embedded in parts, nothing is cut off",
        )
    ]


def test_a_stored_passage_at_the_limit_logs_nothing(tmp_path, caplog) -> None:
    assert stored(tmp_path, 512)[f"kommentar/{JUL}/p1/s2.3/fn1"] == 512
    assert caplog.records == []
