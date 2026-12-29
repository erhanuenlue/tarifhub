"""Every row of a table of results on the evidence page is what results.json and afterwards.json give."""

import json

import pytest
from common import EVIDENCE

PAGE = EVIDENCE.with_suffix(".md")
R, A = (json.loads((EVIDENCE / f"{name}.json").read_text(encoding="utf-8")) for name in ("results", "afterwards"))
ARMS = {"T": "T, today's search", "U": "U, heading by code", "K": "K, context line"}
DESCRIBED = {
    "T-e5": "T with e5 alone",
    "U-e5": "U with e5 alone",
    "K-e5": "K with e5 alone",
    "K-other": "K with the lines of the wording Anthropic published, with \"Answer in German.\" added",
    "K-local": "K with the lines of the local model",
    "K-swapped": "counter-check: every passage carries the line of another passage",
    "T-dates": "T with a filter in code for a date in the question",
}  # fmt: skip
SOME = {
    "alltag": ("by_kind", "everyday words (`alltag`)"),
    "abgelehnt": ("by_kind", "rejected, not paid, or only under a condition (`abgelehnt`)"),
    "zeit": ("by_kind", "a point in time (`zeit`)"),
    "verlauf": ("by_kind", "over several editions (`verlauf`)"),
    "proposed": ("by_origin", "proposed by a model"),
    "self_written": ("by_origin", "written by Erhan"),
}


def ways(counts: dict) -> str:
    return f"{counts['fewer']} / {counts['same']} / {counts['more']}"


def found(name: str, arm: dict) -> str:
    return f"| {name} | {arm['mean']:.2f} | {arm['median']:g} | {arm['first_5']} of {arm['questions']} | {arm['first_10']} of {arm['questions']} |"


def group(name: str, some: dict, questions: int) -> str:
    each = [" / ".join(form.format(some["arms"][arm][key]) for arm in ARMS) for key, form in (("mean", "{:.2f}"), ("median", "{:g}"), ("first_5", "{}"), ("first_10", "{}"))]
    pairs = [ways(some[pair]) for pair in ("K_against_T", "K_against_U", "U_against_T") if pair in some]
    return f"| {name} | {questions} | " + " | ".join(each + pairs) + " |"


def rows() -> dict[str, list[str]]:
    b1, b2 = R["decision"]["B1_K_against_T"], R["decision"]["B2_K_against_U"]
    said = {True: "shown, fewer passages with the line", False: "not shown"}
    u = R["all"]["U_against_T"]
    return {
        "comparisons": [
            f"| B1: K against T | {b1['fewer']} | {b1['same']} | {b1['more']} | {b1['p']:.4f} | {said[b1['shown']]} |",
            f"| B2: K against U | {b2['fewer']} | {b2['same']} | {b2['more']} | {b2['p']:.4f} | {said[b2['shown']]} |",
            f"| U against T | {u['fewer']} | {u['same']} | {u['more']} | no test | described only |",
        ],
        "arms": [found(name, R["all"]["arms"][arm]) for arm, name in ARMS.items()],
        "groups": [group(name, R[where][key], R[where][key]["arms"]["T"]["questions"]) for key, (where, name) in SOME.items()]
        + [group("without questions that resemble each other", R["without_similar"], R["without_similar"]["arms"]["T"]["questions"])],
        "described": [found(name, R["described_only"][arm])[:-1] + f"| {ways(R['described_only'][arm]['against_T'])} | {ways(R['described_only'][arm]['against_K'])} |" for arm, name in DESCRIBED.items()],
        "afterwards": [group(name, A[key], A[key]["questions"]) for key, name in (("needs_several_editions", "Needs several editions"), ("one_edition_is_enough", "One edition is enough"))],
    }


@pytest.mark.parametrize("table", rows())
def test_the_rows_of_the_evidence_page_are_the_counted_ones(table):
    page = PAGE.read_text(encoding="utf-8").splitlines()
    assert [row for row in rows()[table] if row not in page] == []


def test_the_groups_described_afterwards_stay_in_their_section():
    before = PAGE.read_text(encoding="utf-8").split("## Described afterwards")[0]
    assert "several editions" not in before.split("\n\n")[1].lower()  # the first sentence
    assert "afterwards" not in json.dumps(R)
