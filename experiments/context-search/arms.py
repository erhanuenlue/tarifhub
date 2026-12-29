"""The arms: the same 106 passages, the same ranking of the product, another text in front of each passage.

An arm is a text (what BM25 and e5 read), a method of ``retrieval.Retriever`` and, for one arm, a filter in plain code.
Nothing else differs. The ranking, the fusion and the embedder are imported from the product and not changed.
"""

from __future__ import annotations

import os
import random
import re
import sys
from dataclasses import dataclass

from common import DATA, E5_LIMIT, EMBEDDER, EMBEDDER_REVISION, MONTHS, PRODUCT, load, passages, there

sys.path.insert(0, str(PRODUCT))

from retrieval import Retriever  # the product's own ranking

SEED = 20261228
MEASURED = ("T", "U", "K")
ARMS = {  # name: (the text in front, the method, whether a date in the question restricts the editions)
    "T": ("nothing", "hybrid", False),
    "U": ("heading", "hybrid", False),
    "K": ("line", "hybrid", False),
    "T-e5": ("nothing", "dense", False),
    "U-e5": ("heading", "dense", False),
    "K-e5": ("line", "dense", False),
    "K-other": ("other line", "hybrid", False),
    "K-local": ("local line", "hybrid", False),
    "K-swapped": ("swapped line", "hybrid", False),
    "T-dates": ("nothing", "hybrid", True),
}


@dataclass(frozen=True)
class Text:
    """What the product's Retriever asks of a passage."""

    passage_id: str
    edition: str
    indexed_text: str


def present() -> list[str]:
    """The arms whose text exists: without lines of the local model there is no arm K-local."""
    return [arm for arm, (front, _, _) in ARMS.items() if front != "local line" or there(DATA / "lines-local.json")]


def lines(name: str) -> dict[str, str]:
    """The accepted lines of one file: passage to line. A passage without an accepted line is left out."""
    return {pid: row["line"] for pid, row in load(DATA / f"lines-{name}.json")["lines"].items() if row["line"]}


def chosen() -> str:
    """Whose instruction became K: «ours» or «published», chosen once on the development questions."""
    return load(DATA / "choice.json")["chosen"]


def swapped(own: dict[str, str], ids: list[str]) -> dict[str, str]:
    """Every passage gets the line of another passage: drawn once, none keeps its own."""
    dice, drawn = random.Random(SEED), list(ids)
    while any(a == b for a, b in zip(ids, drawn, strict=True)):
        dice.shuffle(drawn)
    return {pid: own[other] for pid, other in zip(ids, drawn, strict=True)}


def fronts(name: str) -> dict[str, str]:
    """The text in front of each passage."""
    if name == "nothing":
        return {}
    if name == "heading":
        return load(DATA / "headings.json")
    if name == "local line":
        return lines("local")
    other = {"ours": "published", "published": "ours"}
    if name == "other line":
        return lines(other[chosen()])
    own = lines(chosen())
    return own if name == "line" else swapped(own, [p["id"] for p in passages()])


def texts(front: dict[str, str]) -> list[Text]:
    """What the search reads: the text in front, a blank, the passage; without a text in front the passage alone."""
    return [
        Text(p["id"], p["edition"], f"{front[p['id']]} {p['text']}" if p["id"] in front else p["text"]) for p in passages()
    ]


_YEAR = r"(20\d\d)(?!\d|\.\d)"
_DATE = re.compile(r"(?<![\d.])(?:\d{1,2}\.\s?)?(\d{1,2})[./]\s?" + _YEAR)
_ISO = re.compile(r"(?<![\d.])(20\d\d)-(\d{1,2})(?!\d)")
_ANY_YEAR = re.compile(r"(?<![\d.])" + _YEAR)
_MONTH = re.compile(r"\b(" + "|".join(MONTHS) + r")\b", re.IGNORECASE)


def named_editions(question: str, editions: list[str]) -> list[str]:
    """The editions a question names by a year, or by month and year; all of them if it names none, two years, or a
    date without an edition. Plain code: no model reads the question."""
    found = _DATE.findall(question) + [(month, year) for year, month in _ISO.findall(question)]
    dates = [(int(month), year) for month, year in found if 1 <= int(month) <= 12]
    years = {year for _, year in dates} | set(_ANY_YEAR.findall(question))
    if len(years) != 1:
        return editions
    months = {month for month, _ in dates} | {[m.casefold() for m in MONTHS].index(m.casefold()) + 1 for m in _MONTH.findall(question)}
    year = years.pop()
    return [e for e in editions if e[:4] == year and (not months or int(e[5:7]) in months)] or editions


class Bench:
    """The product's e5 with its own token count, and one Retriever per text."""

    def __init__(self) -> None:
        os.environ["HF_HUB_OFFLINE"] = "1"
        import run_eval  # noqa: PLC0415 - the product's; it loads e5 only when asked

        self.embedder, self.model = run_eval._e5()
        self.count_passage = run_eval._counter(self.model, "passage")
        self.count_query = run_eval._counter(self.model, "query")
        self.environment = {k: v for k, v in run_eval._environment(self.model).items() if k in ("python", "platform", "packages", "model")}
        if (self.environment["model"]["id"], self.environment["model"]["cache_revision"]) != (EMBEDDER, EMBEDDER_REVISION):
            raise SystemExit(f"refused: the cache holds another revision of {EMBEDDER}")
        if self.model.max_seq_length != E5_LIMIT:
            raise SystemExit(f"refused: e5 reads {self.model.max_seq_length} tokens, not {E5_LIMIT}")
        self._retrievers: dict[str, Retriever] = {}

    def retriever(self, front: str) -> Retriever:
        """The search over one text, embedded once. Refused if e5 would cut off a passage."""
        if front not in self._retrievers:
            read = texts(fronts(front))
            long = [t.passage_id for t in read if self.count_passage(t.indexed_text) > E5_LIMIT]
            if long:
                raise SystemExit(f"refused: with «{front}» e5 would cut off {long}")
            self._retrievers[front] = Retriever(read, self.embedder)
        return self._retrievers[front]

    def rank(self, arm: str, question: str) -> list[str]:
        """The passages of all nine editions for the question alone, best first."""
        front, method, by_date = ARMS[arm]
        search = self.retriever(front)
        if self.count_query(question) > E5_LIMIT:
            raise SystemExit("refused: a question is longer than e5 reads")
        editions = list(search.editions)
        if by_date:
            editions = named_editions(question, editions)
        return [hit.passage_id for hit in search.rank(question, method=method, editions=editions)]
