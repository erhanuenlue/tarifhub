"""Offline tests of ``z4_usage``: the unchanged proof of a run folder, its inspection and the
publishable usage file of a protected run, on an invented run folder whose sums are worked out
by hand, and on the mock protected run of ``test_z4_protected``.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_run as run
import z4_usage as zu
from test_z4_protected import _dry_world

RUN = "z4-20990101T000000Z-abc123"
OTHER_RUN = "z4-20981231T000000Z-def456"  # a run that shares the books
MODEL = "claude-opus-5-5"


QUESTIONS_SHA = "e" * 64  # the invented set's published questions hash
MARKER = "GEHEIM-MARKER"  # an unknown field's text, which no output may carry
JUDGES = {  # name: (kind, model, ledger)
    "luna": ("typed", "openai/gpt-6-luna", "z5-judge-ledger-openai.jsonl"),
    "jev": ("typed", "typesafe/jev-1.14.0", "z5-judge-ledger-typesafe.jsonl"),
    "astra": ("reasoning", "openai/gpt-6.2-astra", "z5-judge-ledger-openai.jsonl"),
    "carbon": ("reasoning", "gemini/gemini-4-carbon", "z5-judge-ledger-gemini.jsonl"),
}

# The invented cells: (question, variant, outcome, calls as (cost, latency, input, output),
# cell latency, passages supplied, cited, searches, extractor as (passages, valid, records,
# errors) or None).
CELLS = [
    ("Frage-1", "A", "answer", [(1000, 2.0, 100, 10)], 2.5, 10, 2, 0, None),
    ("Frage-1", "B", "answer", [(2000, 1.0, 200, 20), (3000, 3.0, 300, 30)], 4.5, 6, 1, 1, None),
    ("Frage-1", "C", "answer", [(2500, 2.0, 250, 25), (3500, 4.0, 350, 35)], 6.5, 6, 2, 1,
     (6, 5, 4, 1)),
    ("Frage-2", "A", "answer", [(1500, 3.0, 150, 15)], 3.5, 10, 1, 0, None),
    ("Frage-2", "B", "invalid_answer", [(1000, 1.0, 100, 10)], 1.5, 5, 0, 0, None),
    ("Frage-2", "C", "answer", [(1000, 1.0, 100, 10), (2000, 2.0, 200, 20),
                                (3000, 3.0, 300, 30)], 6.5, 9, 1, 2, (9, 9, 3, 0)),
]  # fmt: skip
# The judge calls of the run: (judge, answer, cost, input, output, seconds reserved to settled).
JUDGE_CALLS = [
    ("astra", "Y01", 5000, 1000, 500, 10), ("astra", "Y02", 7000, 1200, 700, 20),
    ("luna", "Y01", 10, 300, 0, 1), ("luna", "Y02", 10, 300, 0, 2), ("luna", "Y02", 10, 300, 0, 3),
    ("carbon", "Y01", 20000, 2000, 4000, 30), ("carbon", "Y02", 30000, 3000, 6000, 50),
    ("jev", "Y01", 1, 400, 20, 0), ("jev", "Y02", 1, 400, 20, 1), ("jev", "Y02", 1, 400, 20, 1),
]  # fmt: skip


def write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def lines(path: Path, items: list[dict]) -> Path:
    return write(path, "".join(json.dumps(i) + "\n" for i in items))


def at(second: int) -> str:
    return f"2099-01-01T00:{second // 60:02d}:{second % 60:02d}+00:00"


def booked(  # noqa: PLR0913
    call_id: str, run_id: str, cost: int, usage: dict | None, start: int, end: int
) -> list[dict]:
    """A call's reservation and settlement as ``z4_books`` writes them."""

    return [
        {"event": "reserve", "call_id": call_id, "cell": call_id.rsplit("/", 1)[0],
         "run_id": run_id, "question_sha256": "q" * 64, "request_sha256": "r" * 64,
         "reserved_micro_usd": cost * 10, "at": at(start)},
        {"event": "settle", "call_id": call_id, "cost_micro_usd": cost, "basis": "usage",
         "usage": usage, "over_reservation": False, "at": at(end)},
    ]  # fmt: skip


def invented_run(root: Path, tier: str = "dev") -> Path:
    """A run folder in the shapes ``z4_run`` writes, every value invented (two questions, so a
    ``dev`` set: a protected run publishes whole variants of at least 20 cells)."""

    folder = root / "run"
    records, generator_book = [], [{"event": "pin", "ledger": "z4-ledger.jsonl",
                                    "limit_micro_usd": 80_000_000, "at": at(0)}]  # fmt: skip
    for n, (qid, variant, outcome, calls, cell_s, supplied, cited, searches, ext) in enumerate(
        CELLS
    ):
        cell = f"{QUESTIONS_SHA[:16]}/{qid}/{variant}/r1/{MODEL}"
        entries = []
        for k, (cost, latency, tin, tout) in enumerate(calls, start=1):
            call_id = f"{cell}/call{k}"
            entries.append({"call_id": call_id, "reserved_micro_usd": cost * 10,
                            "cost_micro_usd": cost, "basis": "usage", "latency_s": latency,
                            "input_tokens": tin, "output_tokens": tout,
                            "stop_reason": "end_turn"})  # fmt: skip
            usage = {"input_tokens": tin, "output_tokens": tout, "cache_read_input_tokens": 5,
                     "cache_creation_input_tokens": 1, "thinking_tokens": 3}
            generator_book += booked(call_id, RUN, cost, usage, n * 10, n * 10 + 3)
        records.append({
            "run_id": RUN, "set_id": "z4-erfunden-v1", "tier": tier,
            "questions_sha256": QUESTIONS_SHA, "question_id": qid,
            "question_sha256": f"{qid}-hash".ljust(64, "0"), "family_id": f"F-erfunden-{qid[-1]}",
            "use_case": "UC1", "variant": variant, "repetition": 1,
            "generator": {"family": "claude", "model": MODEL},
            "extractor": None if ext is None else {
                "model": "z3-regex", "passages": ext[0], "valid": ext[1], "records": ext[2],
                "errors": [{"passage_id": f"passage-geheim-{n}-{e}", "reason": "schema"}
                           for e in range(ext[3])]},
            "outcome": outcome, "detail": None, "status": None,
            "supplied_passage_keys": [f"passage-geheim-{n}-{p}" for p in range(supplied)],
            "cited_passage_keys": [f"passage-geheim-{n}-{p}" for p in range(cited)],
            "searches": [{"round": s + 1, "outcome": "ok", "returned": [f"passage-geheim-{n}-0"]}
                         for s in range(searches)],
            "calls": entries, "booking_ids": [e["call_id"] for e in entries],
            "answer_sha256": "a" * 64, "latency_s": cell_s, "notiz": MARKER, "geheim_zahl": 7,
        })  # fmt: skip
    generator_book += booked(f"{QUESTIONS_SHA[:16]}/Frage-9/A/r1/{MODEL}/call1", OTHER_RUN,
                             99_999, {"input_tokens": 9, "output_tokens": 9}, 0, 1)  # fmt: skip
    lines(folder / "matrix" / "records.jsonl", records)
    write(folder / "matrix" / "catalogue.json", json.dumps({
        "outcomes": {"A": {"answer": 2}, "B": {"answer": 1, "invalid_answer": 1},
                     "C": {"answer": 2}},
        "extractor_errors": {"C": 1},
        "non_answers": [{"question_id": "Frage-2", "variant": "B", "repetition": 1,
                         "outcome": "invalid_answer", "detail": "schema_invalid"}]}))  # fmt: skip
    write(folder / "matrix" / "run.json", json.dumps({
        "run_id": RUN, "set_id": "z4-erfunden-v1", "tier": tier,
        "questions_sha256": QUESTIONS_SHA,
        "settings": {"decoding": {"max_output_tokens": 32000,
                                  "pinned": [["effort", "high"], ["thinking", "adaptive"]]}},
        "generator": {"family": "claude", "model": MODEL}, "extractor": "z3-regex",
        "code_commit": "abc1234", "questions": ["Frage-1", "Frage-2"],
        "families": {"Frage-1": "F-erfunden-1", "Frage-2": "F-erfunden-2"}, "cells": 6,
        "stopped": None, "notiz": MARKER}))  # fmt: skip
    write(folder / "matrix" / "calls" / "Frage-1__A__call1.request.json", "{}")
    judge_books: dict[str, list[dict]] = {}
    for n, (judge, aid, cost, tin, tout, seconds) in enumerate(JUDGE_CALLS):
        kind, model, ledger = JUDGES[judge]
        cell = (f"{RUN}/{aid}/{model}/r1/{n}" if kind == "typed"
                else f"{QUESTIONS_SHA[:16]}/{aid}/{model}")  # fmt: skip
        book = judge_books.setdefault(ledger, [{"event": "pin", "ledger": ledger,
                                                "limit_micro_usd": 1, "at": at(0)}])  # fmt: skip
        book += booked(f"{cell}/call1", RUN, cost, {"input_tokens": tin, "output_tokens": tout},
                       100 + n, 100 + n + seconds)  # fmt: skip
    judge_books["z5-judge-ledger-openai.jsonl"] += booked(
        f"{OTHER_RUN}/Y03/openai/gpt-6-luna/r1/1/call1", OTHER_RUN, 77, None, 0, 1)
    for name, book in judge_books.items():
        lines(folder / "books" / name, book)
    lines(folder / "books" / "z4-ledger.jsonl", generator_book)
    write(folder / "summary.json", json.dumps({
        "format": "tarifhub-z4-run/2", "run_id": RUN, "created_at": at(0),
        "set": {"set_id": "z4-erfunden-v1", "tier": tier, "questions_sha256": QUESTIONS_SHA},
        "generator": {"family": "claude", "model": MODEL},
        "matrix": {"cells": 6, "outcomes": {"answer": 5, "invalid_answer": 1}, "stopped": None},
        "packet": {"sha256": "p" * 64, "answers": 2, "questions": ["Frage-1", "Frage-2"],
                   "reference": ["Y01"]},
        "judges": {name: {"kind": kind, "model": model, "ledger": ledger,
                          "calls": sum(1 for c in JUDGE_CALLS if c[0] == name),
                          "cost_micro_usd": sum(c[2] for c in JUDGE_CALLS if c[0] == name),
                          "no_judgement": 0, "stopped": None}
                   for name, (kind, model, ledger) in JUDGES.items()},
        "stability": None,
        "cost": {"generator_micro_usd": 20500, "judges_micro_usd": 62033,
                 "total_micro_usd": 82533, "ledgers": {},
                 "litellm_cross_check": {"calls": 10}}, "notiz": MARKER}))  # fmt: skip
    write(folder / "report.json", json.dumps({"format": "tarifhub-z4-report/2", "run_id": RUN}))
    write(folder / "key.json", json.dumps({"items": [{"answer_id": "Y01", "variant": "A"}]}))
    write(folder / "paket" / "paket.json", "{}")
    return folder


def test_the_digest_of_a_folder_changes_with_a_file_and_not_with_a_read(tmp_path: Path, capsys):
    folder = tmp_path / "run"
    write(folder / "a.json", "{}")
    write(folder / "matrix" / "calls" / "Frage-1__A.json", "{}")

    assert zu.main(["digest", str(folder)]) == 0
    first = capsys.readouterr().out
    (folder / "matrix" / "calls" / "Frage-1__A.json").read_text(encoding="utf-8")
    assert zu.main(["digest", str(folder)]) == 0
    again = capsys.readouterr().out
    write(folder / "a.json", "{} ")
    zu.main(["digest", str(folder)])
    changed = capsys.readouterr().out

    assert first == again
    assert first.startswith("files 2 digest ") and len(first.split()[-1]) == 64
    assert changed != first
    assert "Frage-1" not in first + again + changed


# Every ID, key, hash of a single question and text of the invented run folder.
PRIVATE = ("Frage-", "F-erfunden", "passage-geheim", "Y01", "Y02", "Y03", MARKER, "Frage-1-hash",
           "q" * 64, "r" * 64, "a" * 64, OTHER_RUN)  # fmt: skip


def test_the_inspection_prints_names_counts_and_field_names_and_no_row(tmp_path: Path, capsys):
    folder = invented_run(tmp_path)
    report = hashlib.sha256((folder / "report.json").read_bytes()).hexdigest()

    assert zu.main(["inspect", str(folder), "--report-sha256", f"{report[:8]}…{report[-6:]}"]) == 0
    printed = capsys.readouterr().out
    zu.main(["inspect", str(folder), "--report-sha256", "741179f1…e977c8"])
    other = capsys.readouterr().out

    shown = printed.splitlines()
    assert f"run_id {RUN}" in shown
    assert "records 6" in shown
    assert "present: books, key.json, matrix, matrix/calls, matrix/catalogue.json, " \
           "matrix/records.jsonl, matrix/run.json, paket, paket/paket.json, report.json, " \
           "summary.json" in shown  # fmt: skip
    assert any(line.startswith("record fields: ") and "geheim_zahl" in line for line in shown)
    assert "ledger z4-ledger.jsonl: settled 11, this run 10, other runs 1" in shown
    assert "ledger z5-judge-ledger-openai.jsonl: settled 6, this run 5, other runs 1" in shown
    assert "ledger z5-judge-ledger-gemini.jsonl: settled 2, this run 2, other runs 0" in shown
    assert "ledger z5-judge-ledger-typesafe.jsonl: settled 3, this run 3, other runs 0" in shown
    assert "books: 0 other files" in shown
    assert f"report.json sha256 {report[:8]}…{report[-6:]}: yes" in shown
    assert "report.json sha256 741179f1…e977c8: no" in other.splitlines()
    assert [word for word in PRIVATE if word in printed + other] == []


def usage_of(folder: Path, out: Path) -> dict:
    assert zu.main(["usage", str(folder), "--out", str(out)]) == 0
    return json.loads(out.read_text(encoding="utf-8"))


def test_the_generator_s_calls_tokens_cost_and_latency_are_summed_per_variant(tmp_path: Path):
    usage = usage_of(invented_run(tmp_path), tmp_path / "usage.json")

    a, b, c, total = (usage["variants"][v] for v in ("A", "B", "C", "total"))
    assert a == {
        "cells": 2, "outcomes": {"answer": 2}, "calls": 2, "calls_at_reservation": 0,
        "input_tokens": 250, "output_tokens": 25, "cache_read_input_tokens": 10,
        "cache_creation_input_tokens": 2, "cost_micro_usd": 2500,
        "latency_per_call_s": {"median": 2.5, "max": 3.0},
        "latency_per_cell_s": {"median": 3.0, "max": 3.5},
        "searches": {"sum": 0, "cells_with_search": 0},
        "passages_supplied_per_cell_median": 10, "extractor": None,
    }  # fmt: skip
    assert b["outcomes"] == {"answer": 1, "invalid_answer": 1}
    assert (b["calls"], b["input_tokens"], b["output_tokens"], b["cost_micro_usd"]) == (3, 600, 60, 6000)
    assert b["latency_per_call_s"] == {"median": 1.0, "max": 3.0}
    assert b["latency_per_cell_s"] == {"median": 3.0, "max": 4.5}
    assert b["searches"] == {"sum": 1, "cells_with_search": 1}
    assert b["passages_supplied_per_cell_median"] == 5.5
    assert (c["calls"], c["input_tokens"], c["output_tokens"], c["cost_micro_usd"]) == (5, 1200, 120, 12000)
    assert c["searches"] == {"sum": 3, "cells_with_search": 2}
    assert c["passages_supplied_per_cell_median"] == 7.5
    assert c["extractor"] == {"passages": 15, "valid": 14, "records": 7, "errors": 1}
    assert total["cells"] == 6 and total["outcomes"] == {"answer": 5, "invalid_answer": 1}
    assert (total["calls"], total["input_tokens"], total["output_tokens"]) == (10, 2050, 205)
    assert (total["cache_read_input_tokens"], total["cache_creation_input_tokens"]) == (50, 10)
    assert total["cost_micro_usd"] == 20500  # the other run's call in the same book is not counted
    assert total["latency_per_call_s"] == {"median": 2.0, "max": 4.0}
    assert total["latency_per_cell_s"] == {"median": 4.0, "max": 6.5}
    assert total["searches"] == {"sum": 4, "cells_with_search": 3}
    assert total["passages_supplied_per_cell_median"] == 7.5
    assert total["extractor"] == {"passages": 15, "valid": 14, "records": 7, "errors": 1}
    assert usage["run_id"] == RUN
    assert usage["set"] == {"set_id": "z4-erfunden-v1", "tier": "dev", "questions_sha256": QUESTIONS_SHA}
    assert usage["generator"] == {"model": MODEL, "effort": "high", "max_output_tokens": 32000}
    assert usage["extractor"] == "z3-regex"


def test_each_judge_model_s_calls_tokens_cost_and_seconds_come_from_its_provider_s_book(
    tmp_path: Path,
):
    usage = usage_of(invented_run(tmp_path), tmp_path / "usage.json")

    assert usage["judges"] == {
        "astra": {"kind": "reasoning", "model": "openai/gpt-6.2-astra", "calls": 2,
                  "calls_without_usage": 0, "input_tokens": 2200, "output_tokens": 1200,
                  "cost_micro_usd": 12000,
                  "seconds_reserved_to_settled": {"median": 15.0, "max": 20.0}},
        "carbon": {"kind": "reasoning", "model": "gemini/gemini-4-carbon", "calls": 2,
                   "calls_without_usage": 0, "input_tokens": 5000, "output_tokens": 10000,
                   "cost_micro_usd": 50000,
                   "seconds_reserved_to_settled": {"median": 40.0, "max": 50.0}},
        "jev": {"kind": "typed", "model": "typesafe/jev-1.14.0", "calls": 3,
                "calls_without_usage": 0, "input_tokens": 1200, "output_tokens": 60,
                "cost_micro_usd": 3, "seconds_reserved_to_settled": {"median": 1.0, "max": 1.0}},
        "luna": {"kind": "typed", "model": "openai/gpt-6-luna", "calls": 3,
                 "calls_without_usage": 0, "input_tokens": 900, "output_tokens": 0,
                 "cost_micro_usd": 30,  # the other run's call in the same book is not counted
                 "seconds_reserved_to_settled": {"median": 2.0, "max": 3.0}},
    }  # fmt: skip
    assert usage["judges_total"] == {
        "calls": 10, "input_tokens": 9300, "output_tokens": 11260, "cost_micro_usd": 62033,
    }  # fmt: skip


def _change_summary(folder: Path) -> None:
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    summary["cost"]["generator_micro_usd"] += 1
    write(folder / "summary.json", json.dumps(summary))


def _change_judge(folder: Path) -> None:
    summary = json.loads((folder / "summary.json").read_text(encoding="utf-8"))
    summary["judges"]["luna"]["calls"] += 1
    write(folder / "summary.json", json.dumps(summary))


def _change_catalogue(folder: Path) -> None:
    catalogue = json.loads((folder / "matrix" / "catalogue.json").read_text(encoding="utf-8"))
    catalogue["extractor_errors"] = {"C": 2}
    write(folder / "matrix" / "catalogue.json", json.dumps(catalogue))


def _book_a_call_no_record_has(folder: Path) -> None:
    book = folder / "books" / "z4-ledger.jsonl"
    extra = booked(f"{QUESTIONS_SHA[:16]}/Frage-3/A/r1/{MODEL}/call1", RUN, 5, None, 0, 1)
    write(book, book.read_text(encoding="utf-8") + "".join(json.dumps(e) + "\n" for e in extra))


@pytest.mark.parametrize(
    ("change", "check"),
    [
        (_change_summary, "generator cost against the summary: 20500 against 20501"),
        (_change_judge, "luna calls against the summary: 3 against 4"),
        (_change_catalogue, "C extractor errors against the catalogue: 1 against 2"),
        (_book_a_call_no_record_has, "generator calls against the books: 10 against 11"),
    ],
)
def test_a_sum_that_disagrees_with_another_reading_stops_the_command_before_it_writes(
    tmp_path: Path, capsys, change, check
):
    folder = invented_run(tmp_path)
    change(folder)

    code = zu.main(["usage", str(folder), "--out", str(tmp_path / "usage.json")])

    printed = capsys.readouterr().out
    assert code == 3
    assert printed == f"stopped: mismatch: {check}\n"
    assert not (tmp_path / "usage.json").exists()


OPENED: list[str] | None = None  # the paths opened while a test watches


def _watch(event: str, args: tuple) -> None:
    if OPENED is not None and event == "open" and isinstance(args[0], str | os.PathLike):
        OPENED.append(os.fspath(args[0]))


sys.addaudithook(_watch)
READ = ["books/z4-ledger.jsonl", "books/z5-judge-ledger-gemini.jsonl",
        "books/z5-judge-ledger-openai.jsonl", "books/z5-judge-ledger-typesafe.jsonl",
        "matrix/catalogue.json", "matrix/records.jsonl", "matrix/run.json", "summary.json"]  # fmt: skip


def test_the_usage_file_has_a_closed_schema_and_holds_no_id_key_hash_or_text_of_the_run(
    tmp_path: Path,
):
    global OPENED
    folder = invented_run(tmp_path)
    OPENED = []
    try:
        usage = usage_of(folder, tmp_path / "usage.json")
    finally:
        opened, OPENED = OPENED, None

    written = (tmp_path / "usage.json").read_text(encoding="utf-8")
    run_files = "".join(p.read_text(encoding="utf-8") for p in folder.rglob("*") if p.is_file())
    assert [word for word in PRIVATE if word not in run_files] == []  # the positive control
    assert [word for word in PRIVATE if word in written] == []
    assert "geheim_zahl" not in written and "notiz" not in written
    assert list(usage) == ["format", "run_id", "set", "generator", "extractor", "variants",
                           "judges", "judges_total", "inputs", "code_commit", "code_sha256",
                           "run_code_commit"]  # fmt: skip
    assert list(usage["variants"]) == ["A", "B", "C", "total"]
    assert sorted(usage["inputs"]) == READ
    assert usage["inputs"]["matrix/records.jsonl"] == hashlib.sha256(
        (folder / "matrix" / "records.jsonl").read_bytes()
    ).hexdigest()
    assert len(usage["code_commit"]) == 40 and usage["run_code_commit"] == "abc1234"
    assert usage["code_sha256"] == hashlib.sha256(Path(zu.__file__).read_bytes()).hexdigest()
    inside = sorted({Path(p).resolve().relative_to(folder.resolve()).as_posix()
                     for p in opened if folder.resolve() in Path(p).resolve().parents})  # fmt: skip
    assert inside == READ  # never key.json, the packet, an answer or a call


def test_the_usage_file_is_never_written_into_the_run_folder(tmp_path: Path, capsys):
    folder = invented_run(tmp_path)
    before = zu.folder_digest(folder)

    code = zu.main(["usage", str(folder), "--out", str(folder / "usage.json")])

    assert code == 2 and capsys.readouterr().out == "refused: the output lies in the run folder\n"
    assert zu.folder_digest(folder) == before


def _ids_of_the_run(folder: Path) -> set[str]:
    """Every question, family, answer and call ID and passage key the run folder holds."""

    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    records = [json.loads(line) for line in
               (folder / "matrix" / "records.jsonl").read_text(encoding="utf-8").splitlines()]  # fmt: skip
    ids = {e[f] for e in key["items"] for f in ("answer_id", "question_id", "family_id")}
    ids |= {r["question_sha256"] for r in records}
    ids |= {k for r in records for k in r["supplied_passage_keys"] + r["cited_passage_keys"]}
    for book in (folder / "books").glob("*.jsonl"):
        ids |= {json.loads(line).get("call_id") for line in
                book.read_text(encoding="utf-8").splitlines()} - {None}  # fmt: skip
    return ids


def test_on_the_mock_protected_run_the_sums_equal_the_summary_and_no_id_leaves(
    tmp_path: Path, monkeypatch, capsys
):
    world = _dry_world(tmp_path / "welt", monkeypatch)
    assert run.main(world.command("--seed", "dry-run")) == 0
    capsys.readouterr()
    before = zu.folder_digest(world.out)

    usage = usage_of(world.out, tmp_path / "usage.json")

    summary = json.loads((world.out / "summary.json").read_text(encoding="utf-8"))
    assert usage["variants"]["total"]["cells"] == 60
    assert [usage["variants"][v]["cells"] for v in "ABC"] == [20, 20, 20]
    assert usage["variants"]["total"]["cost_micro_usd"] == summary["cost"]["generator_micro_usd"]
    assert sum(usage["variants"][v]["cost_micro_usd"] for v in "ABC") == (
        usage["variants"]["total"]["cost_micro_usd"]
    )
    assert usage["judges_total"]["cost_micro_usd"] == summary["cost"]["judges_micro_usd"]
    assert usage["judges_total"]["calls"] == summary["cost"]["litellm_cross_check"]["calls"]
    ids = _ids_of_the_run(world.out)
    run_files = "".join(p.read_text(encoding="utf-8", errors="replace")
                        for p in world.out.rglob("*") if p.is_file())  # fmt: skip
    written = (tmp_path / "usage.json").read_text(encoding="utf-8")
    assert len(ids) > 60 and [i for i in ids if i not in run_files] == []  # the positive control
    assert [i for i in ids if i in written] == []
    assert [word for word in world.private if word in written] == []
    assert zu.folder_digest(world.out) == before  # nothing written into the run folder


def test_a_median_is_given_to_four_places_without_floating_point_noise():
    assert zu.spread([9.338, 9.338000000000001]) == {"median": 9.338, "max": 9.338}
    assert zu.spread([5.483, 5.484]) == {"median": 5.4835, "max": 5.484}


def test_files_changed_since_a_time_are_counted_and_only_names_of_the_fixed_list_are_shown(
    tmp_path: Path, capsys
):
    folder = invented_run(tmp_path)
    old = 4_000_000_000  # 2096-10-02, before every change below
    for p in folder.rglob("*"):
        if p.is_file():
            os.utime(p, (old, old))
    write(folder / "paket" / "paket.json", "{} ")
    write(folder / "matrix" / "calls" / "Frage-1__A__call1.request.json", "{} ")
    write(folder / ".DS_Store", "x")
    new = 4_000_000_600
    for p in (folder / "paket" / "paket.json", folder / "matrix" / "calls" / "Frage-1__A__call1.request.json",
              folder / ".DS_Store"):  # fmt: skip
        os.utime(p, (new, new))

    assert zu.main(["changed", str(folder), "--since", "2096-10-02T07:15:00Z"]) == 0

    printed = capsys.readouterr().out
    assert printed.splitlines() == [
        "files 13, modified after 2096-10-02T07:15:00Z: 3",
        "of them named in the fixed list: paket/paket.json",
        "of them .DS_Store: 1",
        "of them other files: 1",
        "modified between 2096-10-02T07:16Z and 2096-10-02T07:16Z",
    ]
    assert "Frage-1" not in printed


def test_a_protected_run_with_a_variant_of_fewer_than_20_cells_is_not_published(tmp_path: Path, capsys):
    folder = invented_run(tmp_path, tier="primary")  # two cells per variant

    code = zu.main(["usage", str(folder), "--out", str(tmp_path / "usage.json")])

    assert code == 3
    assert capsys.readouterr().out == (
        "stopped: mismatch: cells of the smallest variant against the least a protected run "
        "publishes: 2 against 20\n"
    )
    assert not (tmp_path / "usage.json").exists()


def test_a_run_whose_variants_do_not_hold_every_planned_question_is_not_published(
    tmp_path: Path, capsys
):
    folder = invented_run(tmp_path)
    run_json = folder / "matrix" / "run.json"
    run_json.write_text(run_json.read_text(encoding="utf-8").replace(
        '"questions": ["Frage-1", "Frage-2"]', '"questions": ["Frage-1", "Frage-2", "Frage-3"]'),
        encoding="utf-8")  # fmt: skip

    code = zu.main(["usage", str(folder), "--out", str(tmp_path / "usage.json")])

    assert code == 3
    assert capsys.readouterr().out == (
        "stopped: mismatch: A planned questions it holds against all planned: 2 against 3\n"
    )
    assert not (tmp_path / "usage.json").exists()


@pytest.mark.parametrize("instead", ["Frage-1", "Frage-8"])
def test_a_variant_that_holds_one_question_twice_or_an_unplanned_one_is_not_published(
    tmp_path: Path, capsys, instead
):
    # as many cells as planned questions, but A never answered Frage-2
    folder = invented_run(tmp_path)
    records = folder / "matrix" / "records.jsonl"
    rows = [json.loads(line) for line in records.read_text(encoding="utf-8").splitlines()]
    second = [r for r in rows if r["variant"] == "A"][1]
    assert second["question_id"] == "Frage-2"
    second["question_id"] = instead
    lines(records, rows)

    code = zu.main(["usage", str(folder), "--out", str(tmp_path / "usage.json")])

    printed = capsys.readouterr().out
    assert code == 3
    assert printed == (
        "stopped: mismatch: A planned questions it holds against all planned: 1 against 2\n"
    )
    assert "Frage-" not in printed
    assert not (tmp_path / "usage.json").exists()


def test_every_variant_holds_every_planned_question_equally_often():
    planned = ["Frage-1", "Frage-2"]
    twice = [{"question_id": q, "variant": v} for v in "ABC" for q in planned for _ in range(2)]

    zu.holds_every_question(twice, planned)
    with pytest.raises(zu.Mismatch) as uneven:
        zu.holds_every_question([*twice, {"question_id": "Frage-2", "variant": "B"}], planned)
    with pytest.raises(zu.Mismatch) as unplanned:
        zu.holds_every_question([*twice, {"question_id": "Frage-8", "variant": "C"}], planned)

    assert str(uneven.value) == "B cells against 2 per planned question: 5 against 4"
    assert str(unplanned.value) == "C cells against 2 per planned question: 5 against 4"


def test_tokens_that_disagree_with_the_books_stop_the_command(tmp_path: Path, capsys):
    folder = invented_run(tmp_path)
    records = folder / "matrix" / "records.jsonl"
    rows = [json.loads(line) for line in records.read_text(encoding="utf-8").splitlines()]
    rows[0]["calls"][0]["input_tokens"] += 1
    lines(records, rows)
    catalogue_unchanged = (folder / "matrix" / "catalogue.json").read_text(encoding="utf-8")

    code = zu.main(["usage", str(folder), "--out", str(tmp_path / "usage.json")])

    assert code == 3
    assert capsys.readouterr().out == (
        "stopped: mismatch: generator calls whose tokens the books settled otherwise: 0 against 1\n"
    )
    assert (folder / "matrix" / "catalogue.json").read_text(encoding="utf-8") == catalogue_unchanged
