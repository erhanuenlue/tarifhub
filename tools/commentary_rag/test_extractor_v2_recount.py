"""The evidence page on data set V2 says what the committed reports and marks say."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import extractor_v2_recount as recount


@pytest.fixture(scope="module")
def sources() -> recount.Sources:
    return recount.Sources()


@pytest.fixture(scope="module")
def page() -> str:
    return recount.PAGE.read_text(encoding="utf-8")


def test_every_number_of_the_page_is_counted(
    sources: recount.Sources, page: str
) -> None:
    assert recount.differences(page, sources) == []


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("Seed 0 falls from 2 of 17", "Seed 0 falls from 3 of 17"),
        ("| V2 seed 1 | 7 of 17 |", "| V2 seed 1 | 8 of 17 |"),
        ("rows 17, 18 and 22", "rows 17, 18 and 23"),
        ("No test set.", "No test set of 40 sentences."),
        ("| 10:49:27 | first training", "| 10:46:27 | first training"),
    ],
)
def test_a_changed_or_added_number_is_found(
    sources: recount.Sources, page: str, old: str, new: str
) -> None:
    assert page.count(old) >= 1
    assert recount.differences(page.replace(old, new), sources)


def test_a_missing_table_is_found(sources: recount.Sources, page: str) -> None:
    cut = page.replace("<!-- recount: judged -->", "")
    assert any("judged" in d for d in recount.differences(cut, sources))


def test_the_committed_results_hold_no_sentence(sources: recount.Sources) -> None:
    """No text of the 28 published sentences stands in a report, a log or the ledger."""

    files = [
        *(p for p in recount.RESULTS.rglob("*") if p.is_file()),
        recount.v2.LEDGER_FILE,
        recount.v2.MARKS_FILE,
    ]
    texts = [p.read_text(encoding="utf-8") for p in files]
    for judged in recount.v2.read_hand_check():
        words = judged.sentence.split()
        for k in range(len(words) - 5):
            part = " ".join(words[k : k + 6])
            assert not any(part in t for t in texts), (judged.zeile, k)
