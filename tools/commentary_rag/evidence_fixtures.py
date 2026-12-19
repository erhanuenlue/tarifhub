"""The console's evidence-answer fixtures, recorded from the stored comparison (run by hand).

The mocked console journey (apps/tarifguard/e2e) shows answers the real API built from the
prepared comparison of January to July 2026: once with TEST approvals (ticks this script sets on
the generated sheet, never Erhan's: ``TEST_TICKS``), once with none, and the two stale cases. The
answers are recorded through the route itself (TestClient), with every model port refused.

    TARIFHUB_ANALYST_STORE_URL=sqlite:///... TARIFHUB_DB_URL=sqlite:///... \\
        python tools/commentary_rag/evidence_fixtures.py
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import approval_sheet  # noqa: E402
import evidence_answer  # noqa: E402

OUT = HERE.parent.parent / "apps" / "tarifguard" / "tests" / "fixtures" / "evidence"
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
    "Z13": ("c-4700.00", "grund"),
    "Z17": ("a-1368.00", "vorgeschichte"),
    "Z25": ("b-1368.00", "inkrafttreten-taxpunkte"),
    "Z26": ("a-1012.00", "grund"),
    "Z27": ("b-1012.00", "inkrafttreten-text-bemerkungen"),
    "Z29": ("b-1745.00", "inkrafttreten-text-bemerkungen"),
    "Z33": (("a-1368.00", "a-4700.00"), "zusammenhang"),
    "Z36": (("a-1012.00", "a-1745.00"), "zusammenhang"),
}


def test_approvals() -> dict:
    """The approvals the TEST ticks give, read back through the sheet's own reader."""
    state = json.loads(approval_sheet.STATE.read_text(encoding="utf-8"))
    sheet = approval_sheet.SHEET.read_text(encoding="utf-8")
    for row_id, (bridges, role) in TEST_TICKS.items():
        for box in [
            *(f"bruecke.{b}" for b in ((bridges,) if isinstance(bridges, str) else bridges)),
            f"rolle.{role}",
            "satz",
        ]:
            line = f"- [ ] {row_id}.{box}:"
            if line not in sheet:
                raise SystemExit(f"the sheet offers no box {row_id}.{box}")
            sheet = sheet.replace(line, f"- [x] {row_id}.{box}:")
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


def main() -> int:
    """Record every fixture into ``OUT``."""
    from fastapi.testclient import TestClient  # noqa: PLC0415 - the recording only

    import analyst_api  # noqa: PLC0415
    import analyst_store  # noqa: PLC0415

    OUT.mkdir(parents=True, exist_ok=True)
    key = approval_sheet.COMPARISON_KEY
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
        analyst_store.Store.brief = original_brief
    for name, answers in recorded.items():
        (OUT / f"{name}.json").write_text(
            json.dumps(answers, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
    print(json.dumps({name: [a["revision"] for a in answers] for name, answers in recorded.items()}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
