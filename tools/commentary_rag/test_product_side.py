"""The product-side comparison takes what a checkout rebuilt in place of what was recorded, and counts
what it could not take (P1.3 of the demo-core ticket on the review of 352d7ce). Offline, synthetic."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))

import decision_export as de
import product_side as ps
import second_check_replay as scr

RECORDED = {
    "2026-07-01/p6/s2.2/1": {"id": "2026-07-01/p6/s2.2/1", "edition": "2026-07-01", "page": 6,
                             "section": "2.2", "section_title": "2.2 Tarif", "text": "alt",
                             "context": None},
    "2026-07-01/p9/s3.1/1": {"id": "2026-07-01/p9/s3.1/1", "edition": "2026-07-01", "page": 9,
                             "section": "3.1", "section_title": "3.1", "text": "nur alt",
                             "context": None},
}  # fmt: skip
REBUILT = {
    "2026-07-01/p6/s2.2/1": {"edition": "2026-07-01", "page": 6, "section": "2.2",
                             "section_title": "2.2 Tarif 1653.00, 1744.00 und 1745.00",
                             "text": "neu", "context": None, "document_sha256": "f" * 64,
                             "key": "index key"},
}  # fmt: skip
BRIEF = {
    "item": {"bag_code": "1745.00", "rebuilt": True},
    "excerpts": [["vorher", "nachher"]],
    "anchors": [{"position": "1745.00", "page": 19, "rebuilt": True}],
}


def test_a_passage_the_rebuild_holds_is_taken_from_it_and_one_it_lacks_is_counted() -> None:
    sub = ps.Substitution(REBUILT, {})
    out = sub.records(RECORDED)
    taken = out["2026-07-01/p6/s2.2/1"]
    assert (taken["text"], taken["section_title"], taken["document_sha256"], taken["id"]) == (
        "neu", "2.2 Tarif 1653.00, 1744.00 und 1745.00", "f" * 64, "2026-07-01/p6/s2.2/1",
    )  # fmt: skip
    assert "key" not in taken  # only what the gate and the display read
    assert out["2026-07-01/p9/s3.1/1"] == RECORDED["2026-07-01/p9/s3.1/1"]
    assert (sub.known, sub.unknown) == ({"2026-07-01/p6/s2.2/1"}, {"2026-07-01/p9/s3.1/1"})
    assert sub.records(None) is None


def test_the_gate_reads_the_rebuilt_brief_of_a_position_and_the_recorded_one_of_another() -> None:
    sub = ps.Substitution(REBUILT, {"1745.00": BRIEF})
    recorded = {
        "records": RECORDED,
        "positions": [{"bag_code": "1745.00"}, {"bag_code": "1012.00"}],
        "excerpts": {"1745.00": [["a", "b"]], "1012.00": [["c", "d"]]},
        "anchors": [{"position": "1745.00", "page": 1}, {"position": "1012.00", "page": 5}],
        "supplied": ["2026-07-01/p6/s2.2/1"],
    }
    out = sub.gate_arguments(recorded)
    assert out["positions"] == [BRIEF["item"], {"bag_code": "1012.00"}]
    assert out["excerpts"] == {"1745.00": [("vorher", "nachher")], "1012.00": [["c", "d"]]}
    assert out["anchors"] == [{"position": "1012.00", "page": 5}, *BRIEF["anchors"]]
    assert out["supplied"] == recorded["supplied"]
    assert out["records"]["2026-07-01/p6/s2.2/1"]["text"] == "neu"
    assert (sub.positions, sub.recorded_positions) == ({"1745.00"}, {"1012.00"})


def _row(index: int, *, second: str, released: bool, cause: str | None) -> dict:
    return {
        "family": "s1", "run_id": "ca-x", "where": "claims", "index": index, "pass": 1,
        "mode": "enforced", "statement": f"d{index:03}", "text": "t", "citations": ["p"],
        "positions": ["1745.00"], "label": None, "route": None, "mark": "confirmed" if released
        else "unconfirmed", "released": released, "confirmed_by": "judges" if released else None,
        "cause": cause, "reason": None if released else "keine Antwort", "kind": None,
        "group": None, "basis": None, "judged": True, "second": second, "shown": "unknown",
    }  # fmt: skip


def test_a_second_check_asked_otherwise_is_listed_apart_and_its_lost_verdict_is_unavailable(
    tmp_path,
) -> None:
    before = [_row(0, second="answered", released=True, cause=None), _row(1, second="answered", released=True, cause=None)]
    after = [_row(0, second="failed", released=False, cause="judge_no_verdict"), _row(1, second="answered", released=True, cause=None)]
    for side, rows in (("base", before), ("new", after)):
        (tmp_path / side).mkdir()
        for name in de.EXPORTS:
            (tmp_path / side / name).write_text(json.dumps(rows), encoding="utf-8")
    counts = ps.compare(tmp_path / "base", tmp_path / "new", tmp_path / "compared")
    assert counts["sets.json"]["unavailable"] == 1
    assert counts["sets.json"]["read_otherwise"] == 1
    assert (counts["sets.json"]["lost"], counts["sets.json"]["gained"]) == (0, 0)
    (listed,) = json.loads((tmp_path / "compared" / "sets.json").read_text())["read_otherwise"]
    assert listed["second"] == ["answered", "failed"]
    assert de.READ == ("judged", "second")  # the historical comparison stays strict


def _envelope(title: str) -> str:
    return f'<passage id="2026-07-01/p6/s2.5/5" ausgabe="2026-07-01" dokument="" seite="6" seitenzahl="" abschnitt="2.5" abschnittstitel="{title}">\nDer Tarif …\n</passage>'


def test_a_second_check_call_whose_section_title_the_rebuild_changed_is_asked_otherwise(
    monkeypatch,
) -> None:
    ns = SimpleNamespace
    pid = "2026-07-01/p6/s2.5/5"
    monkeypatch.setattr(scr, "_envelopes", lambda name: {pid: _envelope("Position 1368.00 «Neugeborenen-Screening")})
    m = ns(
        name="s1",
        units=[ns(id="u1", places=[ns(index=0, answer="ca-x")])],
        entries={(scr.VARIANT, 1, "u1"): ({"passages": {pid: "digest"}}, None)},
    )
    call = ns(id="claims:0", citations=[pid])
    alike = {pid: _envelope("Position 1368.00 «Neugeborenen-Screening")}
    whole = {pid: _envelope("Position 1368.00 «Neugeborenen-Screening auf Phenylketonurie, …»: Anpassung des Tarifs")}
    assert ps.asked_alike_in_section(m, 1, "ca-x", call, alike)
    assert not ps.asked_alike_in_section(m, 1, "ca-x", call, whole)
    assert ps.asked_alike_in_section(m, 2, "ca-x", call, whole)  # no recorded verdict for pass 2
    assert ps._section(whole[pid]) == ["2.5", "Position 1368.00 «Neugeborenen-Screening auf Phenylketonurie, …»: Anpassung des Tarifs"]
