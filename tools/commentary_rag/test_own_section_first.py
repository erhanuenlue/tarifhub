"""A question on one position starts from its own section of the commentary (product_evidence.seed, own_first).

The section reading of the import links a sentence to every position it states a reason for. For 4700.00 it
linked three sentences of section 2.5, «Position 1368.00», and none of section 2.4, where the reasons for
4700.00 stand. The passages here are the committed cut of the commentary of 1 July 2026
(passage_replay.inputs); the last tests ask the API with the stand-ins of test_analyst_import_api.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import httpx
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import analyst_api
import gate_replay
import local_provider
import passage_links
import passage_replay
import product_evidence
from test_analyst_api import CitingOllama
from test_analyst_import_api import Reader, wait_for_job
from test_analyst_import_api import api  # noqa: F401 - the shared API fixture
from test_change_brief import JAN, JUL
from test_change_brief import env  # noqa: F401 - the shared repository fixture

RECORDS = passage_replay.inputs()["after"]
EDITION = ["2026-07-01"]


def seeded(*codes: str, own_first: bool) -> list[str]:
    """What the start is chosen from, best first, from the stored reading of these positions."""
    placed = passage_links.resolved([gate_replay.inputs()["positions"][c]["item"] for c in codes], RECORDS)
    first = [[f"{JUL}/{pid}" for pid in passage_replay.READING[c]] for c in codes]
    return product_evidence.seed(
        placed, RECORDS, EDITION, product_evidence.CANDIDATES, first=first, own_first=own_first
    )


def approved_reasons(code: str) -> dict[str, list[str]]:
    """The passages of every sentence the author approved as a reason for this position, by its row."""
    rows = json.loads(analyst_api._EVIDENCE_APPROVALS.read_text(encoding="utf-8"))["rows"]
    return {
        r["row_id"]: [s["passage_id"] for s in r["segments"]]
        for r in rows
        if r["target"] == [code] and r["status"] == "approved" and r["role"] == "grund"
    }


def test_the_reasons_for_4700_stand_in_its_own_section_and_come_before_section_2_5():
    reasons = {pid for passages in approved_reasons("4700.00").values() for pid in passages}
    assert reasons == {f"{JUL}/p4/s2.4/1", f"{JUL}/p4/s2.4/2", f"{JUL}/p5/s2.4/2"}
    before, now = seeded("4700.00", own_first=False), seeded("4700.00", own_first=True)
    assert [RECORDS[pid]["section"] for pid in before[:3]] == ["2.5"] * 3  # the defect
    own = [pid for pid in now if RECORDS[pid]["section"] == "2.4"]
    assert now[: len(own)] == own and own
    assert len(now) == len(before)


def test_the_order_within_the_own_section_and_within_the_others_stays():
    before, now = seeded("4700.00", own_first=False), seeded("4700.00", own_first=True)
    for other in (False, True):
        both = [
            [pid for pid in chosen if ("1368.00" in RECORDS[pid]["section_title"]) is other and pid in before and pid in now]
            for chosen in (before, now)
        ]
        assert both[0] == both[1]


def test_a_position_whose_reading_lies_in_its_own_section_starts_as_before():
    assert seeded("1368.00", own_first=True) == seeded("1368.00", own_first=False)


@pytest.mark.parametrize(
    ("title", "others"),
    [
        ("2.5 Position 1368.00 «Neugeborenen-Screening»", True),
        ("2.2 Positionen 1012.00, 1013.00 und 4700.00: Referenzdokument", False),
        ("2.4 Tarifanpassung Auftragstaxe und umsatzstärkste Analysen", False),  # names nobody
        ("", False),
        (None, False),
    ],
)
def test_only_a_heading_that_names_others_and_not_the_position_puts_a_passage_back(title, others):
    assert product_evidence._of_others("4700.00", {"section_title": title}) is others


class ForeignReader(Reader):
    """The stand-in links the sentence of section 2.5 to 4700.00, as the local model did."""

    def __call__(self, prompt: str) -> tuple[str, dict]:
        """The answer to one section's prompt and its usage."""
        ids = {code: gid for gid, code in re.findall(r"^(G\d+) Position (\d{4}\.\d{2})", prompt, re.M)}
        groups = []
        if "ABSCHNITT 2.5" in prompt:
            groups = [{"gruppen": [ids["1368.00"], ids["4700.00"]], "aenderung": ["S1"], "grund": ["S1"]}]
        return json.dumps({"zuordnungen": groups}), {"prompt_tokens": 10, "output_tokens": 5, "seconds": 0.0}


@pytest.fixture()
def asked(api, monkeypatch):  # noqa: F811 - the fixture imported above
    """Asks positions of the imported comparison and tells what the model was started from."""
    monkeypatch.setattr(analyst_api, "_reader", ForeignReader)
    original = local_provider.client
    monkeypatch.setattr(
        analyst_api.local_provider,
        "client",
        lambda url, **options: original(url, upstream=httpx.MockTransport(CitingOllama()), **options),
    )
    assert api.post("/api/v1/imports", json={"edition": JUL}).status_code == 202
    assert wait_for_job(api)["status"] == "done"
    (comparison,) = api.get("/api/v1/comparisons").json()

    def ask(*codes: str) -> dict:
        body = {"positions": list(codes), "from": JAN, "to": JUL, "comparison": comparison["comparison_key"]}
        run = api.post("/api/v1/agent-runs", json=body)
        assert run.status_code == 200, run.text
        return run.json()

    return ask


def test_the_api_starts_a_question_on_one_position_from_its_own_section(asked):
    seeded_by = asked("4700.00")["evidence"]["seeded"]
    assert [pid.split("/")[2] for pid in seeded_by[:1]] == ["s2.4"]


def test_the_api_keeps_the_start_of_a_question_on_two_positions(asked, monkeypatch):
    now = asked("4700.00", "1368.00")["evidence"]["seeded"]
    original = product_evidence.seed
    monkeypatch.setattr(
        product_evidence, "seed", lambda *args, **options: original(*args, **{**options, "own_first": False})
    )
    assert asked("4700.00", "1368.00")["evidence"]["seeded"] == now
    assert asked("4700.00")["evidence"]["seeded"][0].split("/")[2] == "s2.5"  # the control: the start of before
