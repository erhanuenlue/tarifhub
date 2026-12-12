"""Offline tests of the build of the Z3 probe records (``probe_records/build_records.py``).

Everything the build reads here is invented in ``tmp_path``: two tiny full lists, one amendment
document and one commentary, none of it from the BAG. The documents are plain text files and a
stub ``pdftotext`` on ``PATH`` passes their text through, so the four vendored scripts run as in
the real build without poppler. No real commentary, no records file and no network are touched;
the frozen split is read only for its pin.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

import pytest
from openpyxl import Workbook

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent / "probe_records"))
sys.path.insert(0, str(Path(__file__).resolve().parent / "z4"))

import build_records as br
import extractor_dataset as ds
import test_extractor_dataset as tds
import z4_count_2027 as zc

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
HEADER = ["Kapitel / Unterkapitel", "Pos.-Nr.", "TP", "Bezeichnung", "Limitationen"]
# The commentary of an invented edition 2024-07-01 (the scripts know the real edition names):
# one heading, a TP change written as a pair, a new position, and a code that did not change.
COMMENTARY = [
    "1 Neue Analysen\n"
    "Die Position 1234.56 wird von 10 auf 20 Taxpunkte erhoeht. "
    "Die Position 9999.01 wird neu aufgenommen.\n"
    "2 Weitere Anpassungen\n"
    "Die Position 5555.55 bleibt unveraendert.\n"
]
SHEETS = [
    "Pos. Nr. 1234.56 TP 20 Limitationen keine\n",
    "Pos. Nr. 9999.01 TP 7 Limitationen keine\n",
]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_list(path: Path, rows: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    book = Workbook()
    sheet = book.active
    sheet.title = "Deutsch"
    for row in [HEADER, *rows]:
        sheet.append(row)
    book.save(path)


def write_pages(path: Path, pages: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\f".join(pages) + "\f", encoding="utf-8")


@pytest.fixture
def stub_pdftotext(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """A ``pdftotext`` that prints its input file (or stdin) unchanged."""

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "pdftotext"
    script.write_text(
        "#!/bin/sh\n"
        f'exec "{sys.executable}" -I -c "'
        "import sys; src = sys.argv[-2]; "
        "data = sys.stdin.buffer.read() if src == '-' else open(src, 'rb').read(); "
        "sys.stdout.buffer.write(data)"
        '" "$@"\n'
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ['PATH']}")


def invented_plan(raw: Path, commentary: list[str] = COMMENTARY) -> dict:
    """Write the invented documents under ``raw`` and the plan that pins them."""

    write_list(
        raw / "2024-01-01" / "alt.xlsx",
        [["A", "1234.56", 10, "Alpha", ""], ["A", "5555.55", 5, "Beta", ""]],
    )
    write_list(
        raw / "2024-07-01" / "neu.xlsx",
        [
            ["A", "1234.56", 20, "Alpha", ""],
            ["A", "5555.55", 5, "Beta", ""],
            ["A", "9999.01", 7, "Gamma", ""],
        ],
    )
    write_pages(raw / "2024-07-01" / "aenderungen.pdf", SHEETS)
    write_pages(raw / "2024-07-01" / "kommentar.pdf", commentary)

    def entry(edition: str, name: str, **more: str) -> dict:
        return {"edition": edition, "name": name, "sha256": sha(raw / edition / name), **more}

    return {
        "full_lists": [entry("2024-01-01", "alt.xlsx"), entry("2024-07-01", "neu.xlsx")],
        "amendments": [entry("2024-07-01", "aenderungen.pdf")],
        "commentaries": [entry("2024-07-01", "kommentar.pdf", pair_to="2024-07-01")],
    }


def test_the_build_turns_invented_documents_into_records_the_dataset_reads(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    raw = tmp_path / "raw-in"
    plan = invented_plan(raw)

    hashes = br.build(plan, raw=[raw], out=tmp_path / "out")

    records = json.loads((tmp_path / "out" / "records.json").read_text(encoding="utf-8"))
    assert hashes["records.json"] == sha(tmp_path / "out" / "records.json")
    shape = set(tds.row("2024-07-01/p1/n1", "Satz", "1234.56", []))
    assert all(set(r) == shape for r in records)
    pair = "2024-01-01->2024-07-01"
    first = "1 Neue Analysen Die Position 1234.56 wird von 10 auf 20 Taxpunkte erhoeht."
    assert [
        (r["source"], r["pair"], r["page"], r["section"], r["sentence_id"], r["code"])
        for r in records
    ] == [
        ("2024-07-01", pair, 1, "1 Neue Analysen", "2024-07-01/p1/n1", "1234.56"),
        ("2024-07-01", pair, 1, "1 Neue Analysen", "2024-07-01/p1/n2", "9999.01"),
        ("2024-07-01", pair, 1, "2 Weitere Anpassungen", "2024-07-01/p1/n3", "5555.55"),
    ]
    assert [r["labels"] for r in records] == [
        [["tp_change", "10", "20"]],
        [["new_position", None, "7"]],
        [],
    ]
    assert [r["own_sheet"] for r in records] == [True, True, False]
    assert records[0]["regex_pairs"] == [["10", "20"]]
    assert records[0]["sentence"] == first
    assert records[0]["sentence_chars"] == len(first)


def test_the_build_pins_the_records_the_dataset_and_the_split_were_made_from() -> None:
    freeze = json.loads((HERE / "split" / "freeze.json").read_text(encoding="utf-8"))
    split = json.loads((HERE / "split" / "split.json").read_text(encoding="utf-8"))

    pin = "f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df"
    assert br.RECORDS_SHA256 == pin
    assert ds.RECORDS_SHA256 == pin
    assert freeze["upstream"]["records"]["sha256"] == pin
    assert split["inputs"]["records_upstream_sha256"] == pin


def test_the_build_refuses_an_output_folder_inside_the_work_tree(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    plan = invented_plan(tmp_path / "raw-in")
    inside = REPO / "tools" / "commentary_rag" / "probe-records-out"

    with pytest.raises(br.OutputInsideRepository):
        br.build(plan, raw=[tmp_path / "raw-in"], out=inside)
    assert not inside.exists()


def test_an_input_whose_bytes_are_not_its_pin_stops_the_build_before_a_step_runs(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    raw = tmp_path / "raw-in"
    plan = invented_plan(raw)
    write_pages(raw / "2024-07-01" / "kommentar.pdf", ["Ein anderer Text 1234.56.\n"])

    with pytest.raises(br.InputMismatch):
        br.build(plan, raw=[raw], out=tmp_path / "out")
    assert not (tmp_path / "out" / "workbook-diff.json").exists()


def test_a_plan_with_a_document_effective_from_2027_is_refused_before_a_file_is_read(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    raw = tmp_path / "raw-in"
    plan = invented_plan(raw)
    plan["commentaries"][0]["edition"] = "2027-01-01"

    with pytest.raises(br.SealedEdition):
        br.build(plan, raw=[raw], out=tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_the_vendored_section_rule_agrees_with_the_count_script_on_its_worked_examples(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    # The worked examples of z4/test_z4_count_2027.py (invented pages): a section before the
    # first heading, a table of contents, a chapter heading, an over-long heading, a number on
    # a line of its own, a date, a long title, and sentences the contents gate drops.
    long_title = " ".join(["Langer Titel"] * 8)
    over_long = "2.2 " + " ".join(["Sehr langer Titel"] * 8)
    pages = [
        "Erfundener Kommentar\nDie Position 9001.00 steht vor dem ersten Abschnitt.\n",
        "Inhaltsverzeichnis\n2. Erfundenes Kapitel ..... 3\n2.1 Erfundener Abschnitt ..... 3\n",
        "2. Erfundenes Kapitel\n"
        "Das Kapitel nennt die Position 9002.00. Es nennt auch 9003.00.\n"
        "2.1 Erfundener Abschnitt\n"
        "Die Position 9003.00 wird angepasst.\n"
        f"{over_long}\n"
        "Die Position 9004.00 gehört deshalb noch zum Abschnitt davor.\n",
        "3.\nErfundener Titel auf eigener Zeile\n"
        "1. Januar 2027 ist das Datum, ab dem die Position 9005.00 gestrichen ist.\n"
        f"4.1 {long_title}\n"
        "Die Positionen 9006.00, 9007.00, 9008.00 und 9009.00 werden angepasst.\n",
        "5.1 Erfundener Abschnitt\n"
        "Im Inhaltsverzeichnis fehlte die Position 9011.00. "
        "Die Position 9012.00 ..... 4 steht mit Füllpunkten. "
        "Die Position 9013.00 wird angepasst.\n",
    ]
    raw = tmp_path / "raw-in"
    plan = invented_plan(raw, commentary=pages)

    br.build(plan, raw=[raw], out=tmp_path / "out")

    records = json.loads((tmp_path / "out" / "records.json").read_text(encoding="utf-8"))
    rows, _ = zc.mention_rows(pages, "2024-07-01")
    key = ("section", "page", "sentence_id", "code", "codes_in_sentence")
    assert [tuple(r[k] for k in key) for r in records] == [tuple(r[k] for k in key) for r in rows]
    assert len(rows) == 11


def test_the_committed_plan_pins_every_input_by_a_manifest_or_by_url_and_hash() -> None:
    plan = br.load_plan()
    entries = [e for group in ("full_lists", "amendments", "commentaries") for e in plan[group]]
    readme = (HERE / "probe_records" / "README.md").read_text(encoding="utf-8")

    assert [len(plan[g]) for g in ("full_lists", "amendments", "commentaries")] == [16, 21, 16]
    assert all(e["edition"] < "2027" for e in entries)
    assert all(
        re.fullmatch(r"[0-9a-f]{64}", e["sha256"])
        and e["url"].startswith("https://www.bag.admin.ch/")
        for e in entries
    )
    for e in entries:
        if e["manifest"] is None:
            assert e["sha256"] in readme and e["url"] in readme
            continue
        assert e["manifest"] != "bag-al-2027.json"
        manifest = (REPO / "data" / "manifests" / e["manifest"]).read_text(encoding="utf-8")
        assert f'"{e["sha256"]}"' in manifest
    assert all(e["manifest"] for e in plan["commentaries"])


def test_fetch_stores_each_document_under_its_edition_and_refuses_other_bytes(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    source = tmp_path / "raw-in"
    plan = invented_plan(source)
    for group in plan.values():
        for e in group:
            e["url"] = f"https://example.invalid/{e['edition']}/{e['name']}"
    served = {
        e["url"]: (source / e["edition"] / e["name"]).read_bytes()
        for group in plan.values()
        for e in group
    }

    br.fetch(plan, raw=tmp_path / "fetched", opener=served.__getitem__)

    assert all(
        sha(tmp_path / "fetched" / e["edition"] / e["name"]) == e["sha256"]
        for group in plan.values()
        for e in group
    )
    first = plan["full_lists"][0]["url"]
    served[first] = b"other bytes"
    with pytest.raises(br.InputMismatch):
        br.fetch(plan, raw=tmp_path / "again", opener=served.__getitem__)
    assert not (tmp_path / "again" / "2024-01-01" / "alt.xlsx").exists()


def test_the_build_refuses_a_raw_folder_under_local_before_it_reads_a_file(
    tmp_path: Path, stub_pdftotext: None
) -> None:
    plan = invented_plan(tmp_path / "raw-in")
    cache = HERE / "local" / "probe-raw"

    with pytest.raises(br.ProtectedInput):
        br.build(plan, raw=[tmp_path / "raw-in", cache], out=tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_fetch_refuses_a_destination_inside_the_work_tree_before_it_downloads(
    tmp_path: Path,
) -> None:
    plan = invented_plan(tmp_path / "raw-in")
    asked: list[str] = []
    inside = REPO / "tools" / "commentary_rag" / "probe-raw-fetched"

    with pytest.raises(br.OutputInsideRepository):
        br.fetch(plan, raw=inside, opener=lambda url: asked.append(url) or b"")
    assert asked == []
    assert not inside.exists()
