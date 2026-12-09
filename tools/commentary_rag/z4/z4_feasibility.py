"""How many unseen Z4 test families and questions the frozen split can supply without the 2027
material (SPEZIFIKATIONEN Z4, "Machbarkeit der Testmenge"). What the 2027 material adds is
counted apart (``z4_count_2027.py``, ``z4-2027-count.json``).

It reads only the frozen split (``split/split.json``, refused unless it hashes to the pinned
value) and its text-free projection (``split/records-meta.json``): family roles, exposure,
years, counts and the number of codes per labelled sentence. No commentary text, no model, no
network. The family count decides the target before any question count: 5 unseen families
against the 8 the original criterion needs. A question count cannot be fixed without reading
the material, so the report gives bounds from metadata and leaves the number to the set's
author.

    python3 -I tools/commentary_rag/z4/z4_feasibility.py   # rewrites z4-feasibility.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_questions as zq

HERE = Path(__file__).resolve().parent
RECORDS_META = HERE.parent / "split" / "records-meta.json"
REPORT = HERE / "z4-feasibility.json"
TARGET = {"questions": 30, "families": 8}  # ZB1 Table 2 (Z4); SPEZIFIKATIONEN Z4


def feasibility(split_path: Path = zq.SPLIT_PATH) -> dict:
    """The reachability report from the frozen split's metadata."""

    split = zq.load_split(split_path)
    meta = json.loads(RECORDS_META.read_text(encoding="utf-8"))
    if meta["upstream_sha256"] != split["inputs"]["records_upstream_sha256"]:
        raise zq.SplitChanged(
            "records-meta.json is not the projection the split was built from"
        )
    fields = meta["fields"]
    rows = [dict(zip(fields, row, strict=True)) for row in meta["rows"]]
    test = sorted(
        (f for f in split["families"] if f["role"] == "test"),
        key=lambda f: f["family_id"],
    )
    sentences = {sid for f in test for sid in f["sentence_ids"]}
    codes_per_sentence = sorted(
        {
            _count(r["codes_in_sentence"])
            for r in rows
            if r["sentence_id"] in sentences and r["labelled"]
        }
    )
    summary = split["summary"]["test"]
    roles: dict[str, int] = {}
    for family in split["families"]:
        if family["pool"] and family["exposure"]["status"] == "exposed":
            roles[family["role"]] = roles.get(family["role"], 0) + 1
    families = len(test)
    return {
        "split_sha256": zq.SPLIT_SHA256,
        "target": TARGET,
        "unexposed_without_sealed": {
            "families": families,
            "family_ids": [f["family_id"] for f in test],
            "years": sorted({y for f in test for y in f["years"]}),
            "labelled_sentences": summary["sentences"],
            "positions": summary["positions"],
            "positions_in_sentences_with_at_most_3_codes": summary["positions_max3"],
            "codes_per_labelled_sentence": codes_per_sentence,
            "families_independent_if_every_mention_links": split["sensitivity"][
                "test_families_still_independent_and_unexposed"
            ],
        },
        "question_bounds": {
            "at_most_one_per_labelled_sentence": summary["sentences"],
            "at_most_four_per_family": 4 * families,
            "note": (
                "bounds from metadata only; every labelled sentence is an enumeration of 4 "
                "or 6 codes, so its positions are not independent questions. The number "
                "of questions is fixed by the set's author, who reads the material."
            ),
        },
        "target_reachable_without_sealed": families >= TARGET["families"],
        "reason": (
            f"{families} unseen families against the {TARGET['families']} the target "
            "needs: the family count decides it before any question count"
        ),
        "retrospective_pool": dict(sorted(roles.items())),
        "retrospective_note": (
            "exposed pool families may give retrospective questions, "
            "reported apart; train families are the extractor's training "
            "material, so variant C has seen them"
        ),
        "sealed_2027": "not read here; what it adds is counted apart, in counts only "
        "(z4_count_2027.py under CURATOR-RULES-v2.md, z4-2027-count.json)",
        "amendment": (
            "none was written: a target the material cannot reach is reported as not reached "
            "(how it is reported to the lecturer is Erhan's decision)"
        ),
    }


def render(report: dict) -> bytes:
    """The report as committed: UTF-8 JSON, one-space indent, trailing newline."""

    return (json.dumps(report, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def _count(value) -> int:
    """Codes in a sentence, whether the projection stores a count or the list of codes."""

    return value if isinstance(value, int) else len(value)


if __name__ == "__main__":
    REPORT.write_bytes(render(feasibility()))
    print(f"wrote {REPORT.name}")
