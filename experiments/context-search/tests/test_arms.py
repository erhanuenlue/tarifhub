"""T, U and K differ in the text in front of the passage and in nothing else."""

import arms
import pytest
from common import passages
from retrieval import Retriever

EDITIONS = sorted({p["edition"] for p in passages()})


class Stub:
    """An embedder without a meaning: letters counted, enough to rank with."""

    def embed(self, text):
        """A vector of letter counts."""
        return [text.count(letter) + 1.0 for letter in "aeinrst"]

    embed_query = embed


@pytest.mark.parametrize("name", ["heading", "line", "other line", "swapped line"])
def test_an_arm_is_the_text_in_front_a_blank_and_the_passage(name):
    front = arms.fronts(name)
    assert len(front) == 106
    for text, passage in zip(arms.texts(front), passages(), strict=True):
        assert (text.passage_id, text.edition) == (passage["id"], passage["edition"])
        assert text.indexed_text == front[passage["id"]] + " " + passage["text"]


def test_today_is_the_passage_alone():
    assert [t.indexed_text for t in arms.texts(arms.fronts("nothing"))] == [p["text"] for p in passages()]


def test_the_measured_arms_share_the_method_and_have_no_filter():
    assert {arms.ARMS[name][1:] for name in arms.MEASURED} == {("hybrid", False)}


def test_the_counter_check_gives_every_passage_a_foreign_line_and_the_same_draw_each_time():
    own, foreign = arms.fronts("line"), arms.fronts("swapped line")
    assert sorted(own.values()) == sorted(foreign.values())
    assert all(own[pid] != foreign[pid] for pid in own)
    assert foreign == arms.fronts("swapped line")


@pytest.mark.parametrize(
    ("question", "named"),
    [
        ("Was wurde 2024 abgelehnt?", ["2024-07-01"]),
        ("Was gilt seit Juli 2026?", ["2026-07-01"]),
        ("Was gilt seit dem 1.1.2026?", ["2026-01-01"]),
        ("Was gilt ab 01.07.2023?", ["2023-07-01"]),
        ("Was gilt ab 2026-07-01?", ["2026-07-01"]),
        ("Was gilt ab 2026-02-01?", EDITIONS),
        ("Was änderte 2022?", ["2022-07-01", "2022-08-01"]),
        ("Was änderte zwischen Januar 2026 und Juli 2026?", ["2026-01-01", "2026-07-01"]),
        ("Was änderte von 2023 bis 2024?", EDITIONS),
        ("Was kostet der Test?", EDITIONS),
        ("Was galt 2021?", EDITIONS),
        ("Was galt im März 2024?", EDITIONS),
        ("Was ist mit Position 2021.00?", EDITIONS),
    ],
)
def test_the_filter_by_a_date_in_the_question(question, named):
    assert arms.named_editions(question, EDITIONS) == named


def test_the_ranking_holds_every_passage_and_the_filter_only_its_editions():
    bench = arms.Bench.__new__(arms.Bench)
    bench.count_query = len
    bench._retrievers = {"nothing": Retriever(arms.texts({}), Stub())}
    assert sorted(bench.rank("T", "Vitamin D 2024")) == sorted(p["id"] for p in passages())
    assert {pid[:10] for pid in bench.rank("T-dates", "Vitamin D 2024")} == {"2024-07-01"}


def test_a_passage_e5_would_cut_off_is_refused():
    bench = arms.Bench.__new__(arms.Bench)
    bench.embedder, bench._retrievers = Stub(), {}
    bench.count_passage = lambda text: 513 if text.startswith("1. Einleitung") else 10
    with pytest.raises(SystemExit, match="cut off"):
        bench.retriever("nothing")
