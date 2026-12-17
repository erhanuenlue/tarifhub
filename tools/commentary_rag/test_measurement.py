"""Offline tests of the measurements' places (#204): the earlier ones stay as they were committed, no
report command writes there, and the derived tables are read from where they were written."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

import claim_calibration
import gate_replay
import guard_replay
import judge_decision
import judge_effort
import judge_eval
import passage_replay
import place_replay
import second_check_replay

EVIDENCE = gate_replay.EVIDENCE
PINS = json.loads(gate_replay.PINS.read_text(encoding="utf-8"))
NOTE_ENDS = "<!-- end of the note of #204 -->\n\n"


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("name", [*PINS["archive"], *PINS["base"]])
def test_a_measurement_of_before_is_as_it_was_committed(name):
    pinned = {**PINS["archive"], **PINS["base"]}[name]

    assert sha256((EVIDENCE / name).read_bytes()) == pinned


@pytest.mark.parametrize("name", PINS["pages"])
def test_a_page_of_before_has_at_most_one_note_added_at_its_top(name):
    page = (EVIDENCE / name).read_text(encoding="utf-8")
    title, rest = page.split("\n\n", 1)
    note, found, after = rest.partition(NOTE_ENDS)

    assert sha256((f"{title}\n\n{after}" if found else page).encode()) == PINS["pages"][name]
    assert not found or (note.count("\n") < 12 and "2026-12-17-confirm-strict.md" in note)


def test_every_base_rerun_file_is_pinned():
    base = gate_replay.MEASUREMENT / "base"

    assert {str(p.relative_to(EVIDENCE)) for p in base.rglob("*") if p.is_file()} == set(
        PINS["base"]
    )


# --- no command writes there ----------------------------------------------------------------------

AGAINST = ["--against", str(Path(__file__))]  # never loaded: the target is refused first
COMMANDS = {  # each report command with a target that is an archived or a base rerun file
    "judge_eval tables": (judge_eval, ["tables", "s1", "--write", "{folder}"]),
    "judge_decision": (judge_decision, ["--write", "{folder}"]),
    "second_check_replay": (second_check_replay, ["--write", "{folder}"]),
    "judge_effort": (judge_effort, ["--write", "{folder}"]),
    "place_replay": (
        place_replay,
        [*AGAINST, "--write", "{places}"],
    ),
    "gate_replay report": (gate_replay, ["report", "--write", "{results}"]),
    "claim_calibration report --gate": (
        claim_calibration,
        ["report", "--gate", "--write", "{results}"],
    ),
    "passage_replay report": (passage_replay, ["report", "--write", "{passages}"]),
    "guard_replay": (guard_replay, [*AGAINST, "--write", "{guard}"]),
}
PLACES = {
    "archive": {
        "folder": EVIDENCE,
        "places": EVIDENCE / "2026-12-16-source-place/replay/places.json",
        "results": EVIDENCE / "2026-12-15-verify-display/replay/results.json",
        "passages": EVIDENCE / "2026-12-15-passages/replay/results.json",
        "guard": EVIDENCE / "2026-12-16-facts-guard/replay/guard.json",
    },
    "base": {
        "folder": gate_replay.MEASUREMENT / "base",
        "places": gate_replay.MEASUREMENT / "base/2026-12-16-source-place/places.json",
        "results": gate_replay.MEASUREMENT / "base/2026-12-15-verify-display/results.json",
        "passages": gate_replay.MEASUREMENT / "base/2026-12-15-passages/results.json",
        "guard": gate_replay.MEASUREMENT / "base/2026-12-16-facts-guard/guard.json",
    },
}


def state() -> dict[str, tuple[int, int, str]]:
    """Every file of the evidence folder with its size, time of writing and bytes."""
    return {
        str(p): (p.stat().st_size, p.stat().st_mtime_ns, sha256(p.read_bytes()))
        for p in sorted(EVIDENCE.rglob("*"))
        if p.is_file()
    }


@pytest.mark.parametrize("command", COMMANDS)
def test_no_report_command_writes_into_an_earlier_measurement(command, capsys):
    module, arguments = COMMANDS[command]
    before = state()

    for places in PLACES.values():
        with pytest.raises(SystemExit) as refused:
            module.main([a.format(**{k: str(v) for k, v in places.items()}) for a in arguments])
        assert "stays as it was measured" in str(refused.value)

    assert state() == before


@pytest.mark.parametrize("name", [n for group in PINS.values() for n in group])
def test_not_even_the_same_bytes_are_written_again(name):
    file = EVIDENCE / name
    before = file.stat().st_mtime_ns

    with pytest.raises(SystemExit, match="stays as it was measured"):
        gate_replay.write({file: file.read_text(encoding="utf-8")})

    assert file.stat().st_mtime_ns == before


def test_another_way_to_the_same_file_is_refused_as_well(tmp_path, monkeypatch):
    archived = EVIDENCE / "2026-12-16-judge-v2/tables-s1.json"
    before = state()
    link, hard, folder = tmp_path / "link.json", tmp_path / "hard.json", tmp_path / "evidence"
    link.symlink_to(archived)
    folder.symlink_to(EVIDENCE)
    ways = [
        link,
        folder / "2026-12-16-judge-v2/tables-s1.json",
        archived.parent / "raw/../tables-s1.json",
        archived.parent / "new.json",  # a file the folder does not hold
        archived.parent / "raw/new.json",
        gate_replay.PINS,
    ]
    try:
        os.link(archived, hard)
        ways.append(hard)
    except OSError:  # another file system
        pass
    monkeypatch.chdir(archived.parent)
    for way in (*ways, Path("tables-s1.json")):
        with pytest.raises(SystemExit, match="stays as it was measured"):
            gate_replay.write({tmp_path / "other.json": "{}", way: "{}"})

    assert not (tmp_path / "other.json").exists()  # all of a command's files or none
    hard.unlink(missing_ok=True)
    assert state() == before


def test_a_fresh_target_is_written_with_its_folders(tmp_path):
    gate_replay.write({tmp_path / "a/b.json": "ä\n"})

    assert (tmp_path / "a/b.json").read_text(encoding="utf-8") == "ä\n"


@pytest.mark.parametrize("module", [judge_decision, second_check_replay])
def test_the_derived_tables_are_those_of_the_target_or_the_command_stops(module, tmp_path, capsys):
    """A target without one of the three tables: no other copy of it is read."""
    with pytest.raises(SystemExit) as without:
        module.main([])
    assert without.value.code == 2 and "--write" in capsys.readouterr().err

    for name in ("s1", "s3"):
        source = judge_eval.tables_file(EVIDENCE, name)
        target = judge_eval.tables_file(tmp_path, name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    with pytest.raises(SystemExit, match="tables-s2.json is missing.*judge_eval.py tables s2"):
        module.main(["--write", str(tmp_path)])
    assert {p.name for p in tmp_path.rglob("*") if p.is_file()} == {"tables-s1.json", "tables-s3.json"}


def test_without_a_target_a_command_prints_and_writes_nothing(capsys):
    before = state()

    assert judge_effort.main([]) == 0
    assert "<!-- tables effort -->" in capsys.readouterr().out
    assert state() == before
