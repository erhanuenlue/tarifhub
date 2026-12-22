"""The evidence answer's recorded fixtures, from the stored comparison (run by hand).

``console``: the mocked console journey (apps/tarifguard/e2e) shows answers the real API built
from the prepared comparison of January to July 2026: once with TEST approvals (ticks this script
sets on the blank sheet, never Erhan's: ``TEST_TICKS``), once with none, the two stale cases and
the pair whose 1368.00 has no brief.
The answers are recorded through the route itself (TestClient), with every model port refused.

``block1``: the inputs the answer is built from, for the offline regression tests of the approved
block 1 (test_evidence_block1.py): the four positions' stored briefs, the July commentary's stored
passages, the page lines and the exact footnote calls on those pages, and the four positions' workbook
rows. All of it is the public BAG material of the development comparison.

    TARIFHUB_ANALYST_STORE_URL=sqlite:///... TARIFHUB_DB_URL=sqlite:///... \\
        python tools/commentary_rag/evidence_fixtures.py console|block1
"""

from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from collections.abc import Iterable, Mapping
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import approval_sheet  # noqa: E402
import evidence_answer  # noqa: E402

OUT = HERE.parent.parent / "apps" / "tarifguard" / "tests" / "fixtures" / "evidence"
BLOCK1 = HERE / "evidence_block1.json"
_TICKED = re.compile(r"^- \[[xX]\] ", re.MULTILINE)
SELECTIONS = {
    "pair-a": ["1368.00", "4700.00"],
    "pair-b": ["1012.00", "1745.00"],
    "4700.00": ["4700.00"],
    "1368.00": ["1368.00"],
    "1012.00": ["1012.00"],
    "1745.00": ["1745.00"],
}
# TEST approvals for the mocked journey only: chosen to show every role once, not judged by anyone
TEST_TICKS = {
    "Z03": ("c-4700.00", "folge"),
    "Z05": ("e-4700.00-1", "inkrafttreten-taxpunkte"),  # the section bridge e, confirmed below
    "Z13": ("c-4700.00", "grund"),
    "Z17": ("a-1368.00", "vorgeschichte"),
    "Z25": ("b-1368.00", "inkrafttreten-taxpunkte"),
    "Z26": ("a-1012.00", "grund"),
    "Z27": ("b-1012.00", "inkrafttreten-text-bemerkungen"),
    "Z29": ("b-1745.00", "inkrafttreten-text-bemerkungen"),
    "Z33": (("a-1368.00", "a-4700.00"), "zusammenhang"),
    "Z36": (("a-1012.00", "a-1745.00"), "zusammenhang"),
}


def decided(sheet: str, ticks: Mapping[str, Iterable[str]]) -> str:
    """A copy of the sheet's text in which each named block holds these TEST ticks and no other
    (none: the block is open); every other block stays as it is. Nothing is written."""
    for row_id, boxes in ticks.items():
        sheet = re.sub(rf"^- \[[xX]\] (?={row_id}\.)", "- [ ] ", sheet, flags=re.MULTILINE)
        for box in boxes:
            line = f"- [ ] {row_id}.{box}:"
            if sheet.count(line) != 1:
                raise SystemExit(f"the sheet offers no box {row_id}.{box}")
            sheet = sheet.replace(line, f"- [x] {row_id}.{box}:")
    return sheet


def test_approvals() -> dict:
    """The approvals the TEST ticks give, read back through the sheet's own reader."""
    state = json.loads(approval_sheet.STATE.read_text(encoding="utf-8"))
    sheet = _TICKED.sub("- [ ] ", approval_sheet.SHEET.read_text(encoding="utf-8"))  # blank first
    for row_id, (bridges, role) in TEST_TICKS.items():
        picked = (bridges,) if isinstance(bridges, str) else bridges
        confirmed = ["brueckensatz"] if any(b.startswith(("d-", "e-")) for b in picked) else []
        sheet = decided(sheet, {row_id: [*(f"bruecke.{b}" for b in picked), f"rolle.{role}", "satz", *confirmed]})
    approvals = approval_sheet.read(sheet, state)
    approved = [r["row_id"] for r in approvals["rows"] if r["status"] == "approved"]
    if sorted(approved) != sorted(TEST_TICKS):
        raise SystemExit(f"not every TEST tick approved its row: {approved}")
    label = f"TEST-{approvals['sheet']}"
    return {**approvals, "sheet": label, "rows": [{**r, "sheet": label} for r in approvals["rows"]]}


def _record(client, positions: list[str], key: str) -> list[dict]:
    first = client.post("/api/v1/evidence-answers", json={"comparison": key, "positions": positions})
    first.raise_for_status()
    answers = [first.json()]
    if answers[0]["search"]["state"] == "ausstehend":
        second = client.post(f"/api/v1/evidence-answers/{answers[0]['answer_id']}/search")
        second.raise_for_status()
        answers.append(second.json())
    return answers


def block1() -> int:
    """Record the block-1 regression inputs into ``BLOCK1``."""
    import analyst_api  # noqa: PLC0415 - the recording only
    import analyst_store  # noqa: PLC0415
    import evidence_cut  # noqa: PLC0415
    import product_index  # noqa: PLC0415

    key = approval_sheet.COMPARISON
    state = json.loads(approval_sheet.STATE.read_text(encoding="utf-8"))
    approved = analyst_api.DOCUMENTS.approve()
    url = analyst_store.url_from_environment()
    with analyst_store.Store(url) as store:
        comparison = store.comparison(key)
        analyst_api._refuse_locked(comparison, approved)
        briefs = {p: store.brief(key, p) for p in approval_sheet.SINGLES}
    revision = comparison["summary"]["index"]["revision"]
    index = product_index.ProductIndex.open(
        url,
        embedder=evidence_answer.NoModel(),
        count_passage_tokens=evidence_answer.NoModel(),
        count_query_tokens=evidence_answer.NoModel(),
        settings=None,
    )
    try:
        records = product_index.records(index, revision, lock=approved.lock)
    finally:
        index.close()
    named = {
        (s["document_sha256"], s["page"])
        for row in state["rows"]
        for s in [
            *row["segments"],
            *(
                seg
                for options in row["bridges"].values()
                for b in options
                for seg in [*(b.get("segments") or []), *(b.get("heading") or [])]
            ),
        ]
    }
    documents = {sha for sha, _ in named}
    records = {k: r for k, r in records.items() if r["document_sha256"] in documents}
    layout = evidence_cut.PdfLayout({sha: analyst_api.DOCUMENTS.verified(sha, approved)[0] for sha in documents})
    lines = {}
    markers = {}
    for sha, page in sorted(named):
        page_key = f"{sha}/{page}"
        lines[page_key] = [list(line.words) for line in layout.lines(sha, page)]
        words = (w for line in lines[page_key] for w in line)
        markers[page_key] = [(i, str(w)) for i, w in enumerate(words) if isinstance(w, evidence_cut.FootnoteMark)]
    rows = {}
    for position, brief in briefs.items():
        for anchor in brief["anchors"]:
            if anchor.get("claim") != "workbook":
                continue
            data, document = analyst_api.DOCUMENTS.verified(anchor["document_sha256"], approved)
            view = analyst_api.workbook_row(data, document, position)
            rows[f"{anchor['document_sha256']}/{position}"] = {c.column: [c.cell, c.raw] for c in view.cells}
    body = {
        "comparison_key": key,
        "from_edition": comparison["from_edition"],
        "to_edition": comparison["to_edition"],
        "index": comparison["summary"]["index"],
        "briefs": briefs,
        "records": dict(sorted(records.items())),
        "lines": lines,
        "markers": markers,
        "rows": rows,
    }
    BLOCK1.write_text(json.dumps(body, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"briefs": len(briefs), "records": len(records), "pages": len(lines), "rows": len(rows)}))
    return 0


def console() -> int:
    """Record every console fixture into ``OUT``."""
    from fastapi.testclient import TestClient  # noqa: PLC0415 - the recording only

    import analyst_api  # noqa: PLC0415
    import analyst_store  # noqa: PLC0415

    OUT.mkdir(parents=True, exist_ok=True)
    key = approval_sheet.COMPARISON
    client = TestClient(analyst_api.app)
    with tempfile.TemporaryDirectory() as tmp:
        granted = Path(tmp) / "test-approvals.json"
        granted.write_text(json.dumps(test_approvals(), ensure_ascii=False), encoding="utf-8")
        empty = Path(tmp) / "empty.json"
        empty.write_text(
            json.dumps({"schema": evidence_answer.APPROVALS_SCHEMA, "comparison_key": key, "rows": []}),
            encoding="utf-8",
        )
        recorded: dict[str, list[dict]] = {}
        for variant, path in (("test", granted), ("empty", empty)):
            os.environ["TARIFHUB_EVIDENCE_APPROVALS"] = str(path)
            for name, positions in SELECTIONS.items():
                recorded[f"{variant}-{name}"] = _record(client, positions, key)
        os.environ["TARIFHUB_EVIDENCE_APPROVALS"] = str(granted)
        original_comparison, original_brief = analyst_store.Store.comparison, analyst_store.Store.brief

        def earlier_index(self, wanted):
            found = original_comparison(self, wanted)
            index = {**found["summary"]["index"], "schema": "analyst_index_v2"}
            return {**found, "summary": {**found["summary"], "index": index}}

        def earlier_brief(self, wanted, code):
            payload = original_brief(self, wanted, code)
            if code == "1368.00":
                payload = {**payload, "reason": {**payload["reason"], "brief_version": 4}}
            return payload

        analyst_store.Store.comparison = earlier_index
        recorded["stale-comparison"] = _record(client, SELECTIONS["pair-a"], key)
        analyst_store.Store.comparison = original_comparison
        analyst_store.Store.brief = earlier_brief
        recorded["stale-position"] = _record(client, SELECTIONS["pair-a"], key)

        def no_brief(self, wanted, code):
            return None if code == "1368.00" else original_brief(self, wanted, code)

        analyst_store.Store.brief = no_brief
        recorded["missing-position"] = _record(client, SELECTIONS["pair-a"], key)
        analyst_store.Store.brief = original_brief
    for name, answers in recorded.items():
        (OUT / f"{name}.json").write_text(
            json.dumps(answers, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    print(json.dumps({name: [a["revision"] for a in answers] for name, answers in recorded.items()}))
    return 0


if __name__ == "__main__":
    COMMANDS = {"console": console, "block1": block1}
    if len(sys.argv) != 2 or sys.argv[1] not in COMMANDS:
        print(__doc__)
        raise SystemExit(2)
    raise SystemExit(COMMANDS[sys.argv[1]]())
