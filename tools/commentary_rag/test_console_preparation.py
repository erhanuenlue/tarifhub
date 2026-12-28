"""The committed file and pictures of the console's view «Vorbereitung» (console_preparation.py) against what the repository records:
the manifest, the product's own index as it was recorded from the real store, and the question's recorded vector. The originals are not
in CI; the script's ``check`` compares with them."""

from __future__ import annotations

import base64
import hashlib
import json
import struct
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import console_preparation as cp

COMMITTED = json.loads(cp.TARGET.read_text("utf-8"))
RECORDED = json.loads(Path(__file__).with_name("evidence_block1.json").read_text("utf-8"))


def test_the_documents_are_those_the_manifest_pins_and_the_counts_those_of_the_recorded_index():
    pinned = cp._documents()
    assert [d["edition"] for d in COMMITTED["documents"]] == list(cp.EDITIONS)
    coverage = {d["edition"]: d for d in RECORDED["index"]["coverage"]["documents"]}
    for document in COMMITTED["documents"]:
        recorded = coverage[document["edition"]]
        assert document["sha256"] == pinned[document["edition"]]["sha256"] == recorded["document_sha256"]
        assert (document["pages"], document["passages"]) == (recorded["page_count"], recorded["passages"])
    assert sum(d["passages"] for d in COMMITTED["documents"]) == 43


def test_the_shown_passage_is_the_product_s_own_and_every_passage_of_its_page_is_coloured():
    shown = COMMITTED["shown"]
    own = RECORDED["records"][cp.SHOWN]
    assert shown == {k: own[k] for k in ("passage_id", "edition", "page", "section", "text")}
    on_page = [pid for pid, r in RECORDED["records"].items() if (r["edition"], r["page"]) == (shown["edition"], shown["page"])]
    assert sorted(COMMITTED["coloured"]) == sorted(on_page)


def test_the_vector_is_the_recorded_one_of_the_question_about_both_positions():
    assert COMMITTED["vector"] == cp.vector()
    assert (COMMITTED["vector"]["positions"], COMMITTED["vector"]["dimensions"]) == (cp.PAIR, 1024)
    (query,) = [q for q in json.loads(cp.QUERIES.read_text("utf-8"))["queries"] if q["positions"] == cp.PAIR]
    small = struct.unpack("1024b", base64.b64decode(COMMITTED["vector"]["values"]))
    full = COMMITTED["vector"]["full"]
    assert sum(abs(x) > full for x in query["vector"]) <= 1024 / 40
    for shown, number in zip(small, query["vector"], strict=True):
        assert abs(shown / 127 - max(-1, min(1, number / full))) <= 0.5 / 127 + 1e-9


@pytest.mark.parametrize("name", ["titelseite.png", "seite-6.png"])
def test_a_picture_is_the_one_the_script_wrote_and_small(name):
    data = (cp.PICTURES / name).read_bytes()
    assert hashlib.sha256(data).hexdigest() == COMMITTED["pictures"][name]
    assert data.startswith(b"\x89PNG") and len(data) < 120_000
