"""Offline tests of the measurements' places (#204, #192, #207, F07): the earlier ones stay as they were committed,
no report command writes there, and the derived tables are read from where they were written. What
moved with #204 is held leaf by leaf, over its three committed states (``differences.json``).
"""

from __future__ import annotations

import hashlib
import json
import os
import re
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
LAST = json.loads(gate_replay.LAST_PINS.read_text(encoding="utf-8"))
NOW = json.loads(gate_replay.NOW_PINS.read_text(encoding="utf-8"))  # read from 5f8424f
CORE = json.loads(gate_replay.CORE_PINS.read_text(encoding="utf-8"))  # read from 7bbc23b
NOTE_ENDS = "<!-- end of the note of #204 -->\n\n"


@pytest.fixture(autouse=True)
def only_scratch_is_written(tmp_path, monkeypatch):
    """A command that should have refused its target fails the test and not the archive."""
    write = Path.write_text

    def write_text(file: Path, *args, **kwargs):
        assert file.resolve().is_relative_to(tmp_path.resolve()), f"{file} would be written"
        return write(file, *args, **kwargs)

    monkeypatch.setattr(Path, "write_text", write_text)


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


@pytest.mark.parametrize("name", LAST)
def test_the_measurement_of_204_is_as_it_was_committed(name):
    assert sha256((EVIDENCE / name).read_bytes()) == LAST[name]


def test_every_file_of_the_measurement_of_204_is_pinned():
    files = {p for p in gate_replay.MEASUREMENT.rglob("*") if p.is_file()}

    assert {str(p.relative_to(EVIDENCE)) for p in files} == set(LAST)
    assert str(gate_replay.PINS.relative_to(EVIDENCE)) in LAST  # and so the archive's pins


@pytest.mark.parametrize("name", NOW)
def test_the_measurements_of_204_and_192_are_as_they_were_on_5f8424f(name):
    assert sha256((EVIDENCE / name).read_bytes()) == NOW[name]


def test_every_file_of_the_measurements_of_204_and_192_is_pinned():
    files = {
        p for folder in (gate_replay.MEASUREMENT, gate_replay.TODAY) for p in folder.rglob("*") if p.is_file()
    }

    assert {str(p.relative_to(EVIDENCE)) for p in files} == set(NOW)
    assert len(NOW) == 59  # 30 of #204, 29 of #192, the pins of both among them
    assert {str(gate_replay.PINS.relative_to(EVIDENCE)), str(gate_replay.LAST_PINS.relative_to(EVIDENCE))} <= set(NOW)


@pytest.mark.parametrize("name", CORE)
def test_the_measurement_of_207_and_the_exports_of_217_are_as_they_were_on_7bbc23b(name):
    assert sha256((EVIDENCE / name).read_bytes()) == CORE[name]


def test_every_file_of_the_measurement_of_207_and_of_the_exports_of_217_is_pinned():
    files = {p for folder in (gate_replay.NOW, gate_replay.VISIBLE) for p in folder.rglob("*") if p.is_file()}

    assert {str(p.relative_to(EVIDENCE)) for p in files} == set(CORE)
    assert len(CORE) == 49  # 30 of #207, the pins of #204 and #192 among them, 19 of #217
    assert str(gate_replay.NOW_PINS.relative_to(EVIDENCE)) in CORE  # and so the 59 pins of #207


def test_today_s_figures_are_written_into_the_measurement_of_f07():
    assert gate_replay.MEASURED == gate_replay.CORE / "new"
    assert gate_replay.MEASURED.is_dir()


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
    "with #204": {
        "folder": gate_replay.MEASUREMENT / "new",
        "places": gate_replay.MEASUREMENT / "new/2026-12-16-source-place/places.json",
        "results": gate_replay.MEASUREMENT / "new/2026-12-15-verify-display/results.json",
        "passages": gate_replay.MEASUREMENT / "new/2026-12-15-passages/results.json",
        "guard": gate_replay.MEASUREMENT / "new/2026-12-16-facts-guard/guard.json",
    },
    "with #192": {
        "folder": gate_replay.TODAY / "new",
        "places": gate_replay.TODAY / "new/2026-12-16-source-place/places.json",
        "results": gate_replay.TODAY / "new/2026-12-15-verify-display/results.json",
        "passages": gate_replay.TODAY / "new/2026-12-15-passages/results.json",
        "guard": gate_replay.TODAY / "new/2026-12-16-facts-guard/guard.json",
    },
    "with #207": {
        "folder": gate_replay.NOW / "new",
        "places": gate_replay.NOW / "new/2026-12-16-source-place/places.json",
        "results": gate_replay.NOW / "new/2026-12-15-verify-display/results.json",
        "passages": gate_replay.NOW / "new/2026-12-15-passages/results.json",
        "guard": gate_replay.NOW / "new/2026-12-16-facts-guard/guard.json",
    },
    "with #217": {
        "folder": gate_replay.VISIBLE / "measurement",
        "places": gate_replay.VISIBLE / "measurement/2026-12-16-source-place/places.json",
        "results": gate_replay.VISIBLE / "measurement/2026-12-15-verify-display/results.json",
        "passages": gate_replay.VISIBLE / "measurement/2026-12-15-passages/results.json",
        "guard": gate_replay.VISIBLE / "measurement/2026-12-16-facts-guard/guard.json",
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


@pytest.mark.parametrize("name", [*(n for group in PINS.values() for n in group), *LAST, *NOW, *CORE])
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
        gate_replay.LAST_PINS,
        gate_replay.NOW_PINS,
        gate_replay.CORE_PINS,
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


@pytest.mark.parametrize("report", [gate_replay.INPUTS, gate_replay.LABELS, gate_replay.VERDICTS])
def test_a_replay_s_own_input_is_no_target(report, capsys):
    before = state()

    with pytest.raises(SystemExit, match="stays as it was measured"):
        gate_replay.main(["report", "--write", str(report)])

    assert state() == before


def test_a_relative_target_is_judged_anew_in_every_folder(tmp_path, monkeypatch):
    before = state()
    monkeypatch.chdir(tmp_path)
    gate_replay.write({Path("results.json"): "{}"})

    monkeypatch.chdir(EVIDENCE / "2026-12-15-verify-display/replay")
    with pytest.raises(SystemExit, match="stays as it was measured"):
        gate_replay.write({Path("results.json"): "{}"})

    assert state() == before


@pytest.mark.parametrize("module", [judge_decision, second_check_replay])
@pytest.mark.parametrize(
    "earlier", [EVIDENCE, gate_replay.MEASUREMENT / "base", gate_replay.MEASUREMENT / "new"]
)
def test_derived_tables_of_an_earlier_measurement_are_not_read(module, earlier, tmp_path):
    """Not even where the target's folder leads there."""
    tables = judge_eval.tables_file(tmp_path, "s1").parent
    tables.symlink_to(earlier / tables.name)

    with pytest.raises(SystemExit, match="stays as it was measured"):
        module.main(["--write", str(tmp_path)])

    assert [p.name for p in tmp_path.iterdir()] == [tables.name]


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


# --- what moved, in the three committed states ------------------------------------------------------

DIFFERENCES = gate_replay.MEASUREMENT / "differences.json"
REPORTS = {  # each report by its place in base/ and new/, and where the archive holds it
    str(Path(name).relative_to("2026-12-17-confirm-strict/measurement/base")): EVIDENCE / name
    for name in PINS["base"]
    if name.endswith(".json")
}
ARCHIVED = {
    name: next(
        a for a in PINS["archive"] if (Path(a).parts[0], Path(a).name) == tuple(Path(name).parts)
    )
    for name in REPORTS
}
BEFORE, WITH = "before this ticket", "with this ticket"
SEVEN = {"dcdf78", "1ba3e8", "619575", "5b6f26", "1b8ccd", "54da6e", "feb817"}  # labelled true


def leaves(value, at: str = "") -> dict[str, object]:
    """Every value of a report by its path; an empty list or object is a value of its own."""
    if not (isinstance(value, dict | list) and value):
        return {at: value}
    items = value.items() if isinstance(value, dict) else enumerate(value)
    return {p: v for k, of in items for p, v in leaves(of, f"{at}/{k}").items()}


def states(name: str) -> dict[str, dict]:
    """One report as archived, as the base commit gives it and as it is now."""
    files = {
        "archive": EVIDENCE / ARCHIVED[name],
        "base": gate_replay.MEASUREMENT / "base" / name,
        "new": gate_replay.MEASUREMENT / "new" / name,
    }
    return {k: leaves(json.loads(f.read_text(encoding="utf-8"))) for k, f in files.items()}


def same(one: dict, other: dict, path: str) -> bool:
    """Whether two states agree at ``path``: a leaf only one of them has is a difference."""
    if path not in one or path not in other:
        return path not in one and path not in other
    return json.dumps(one[path]) == json.dumps(other[path])  # 1, 1.0 and true are three values


def compared(name: str) -> list[dict]:
    """Every leaf of one report that is not the same in the three states, over all their paths."""
    by = states(name)
    rows = []
    for path in dict.fromkeys(p for of in by.values() for p in of):
        moved = {
            BEFORE: not same(by["archive"], by["base"], path),
            WITH: not same(by["base"], by["new"], path),
        }
        if any(moved.values()):
            values = {k: of[path] for k, of in by.items() if path in of}
            absent = [k for k in by if k not in values]
            rows.append(
                {"path": path, **values, **({"missing in": absent} if absent else {})}
                | {"moved": [k for k, is_so in moved.items() if is_so]}
            )
    return rows


def differences() -> dict:
    """The comparison of every report, with its counts."""
    reports = {}
    for name in sorted(REPORTS):
        rows = compared(name)
        counts = {when: sum(when in r["moved"] for r in rows) for when in (BEFORE, WITH)}
        reports[name] = {"archive": ARCHIVED[name], **counts, "leaves": rows}
    return {
        "states": {
            "archive": "the report as committed with its evidence page",
            "base": "the same command on 4fa8eb1, before this ticket (measurement/base)",
            "new": "the same command under brief-confirmation/4 (measurement/new)",
        },
        "reports": reports,
    }


def rendered(made: dict) -> str:
    """The comparison as JSON, one leaf per line."""
    rows = {}
    for number, report in enumerate(made["reports"].values()):
        rows[f'"@{number}"'] = ",\n".join(
            f"    {json.dumps(r, ensure_ascii=False)}" for r in report["leaves"]
        )
    shell = {
        name: {**report, "leaves": f"@{number}"}
        for number, (name, report) in enumerate(made["reports"].items())
    }
    text = json.dumps({**made, "reports": shell}, ensure_ascii=False, indent=1)
    for mark, body in rows.items():
        text = text.replace(mark, f"[\n{body}\n   ]" if body else "[]")
    return text + "\n"


def test_the_differences_are_those_of_the_three_committed_states():
    made, text = differences(), DIFFERENCES.read_text(encoding="utf-8")

    assert text == rendered(made)
    assert json.loads(text) == made


def test_a_leaf_one_state_lacks_is_shown_as_missing_and_not_as_null(monkeypatch):
    three = {"archive": {"/a": None}, "base": {}, "new": {"/a": None, "/b": 1}}
    monkeypatch.setattr(sys.modules[__name__], "states", lambda _: three)

    assert compared("any") == [
        {"path": "/a", "archive": None, "new": None, "missing in": ["base"], "moved": [BEFORE, WITH]},
        {"path": "/b", "new": 1, "missing in": ["archive", "base"], "moved": [WITH]},
    ]


MOVED = {  # report: its leaves that moved before this ticket and with it, of the latter empty ones
    "2026-12-15-passages/results.json": (0, 88, 0),
    "2026-12-15-verify-display/results.json": (114, 46, 1),
    "2026-12-16-facts-guard/guard.json": (0, 4, 0),
    "2026-12-16-judge-v2/tables-s1.json": (0, 312, 30),
    "2026-12-16-judge-v2/tables-s2.json": (0, 0, 0),
    "2026-12-16-judge-v2/tables-s3.json": (0, 0, 0),
    "2026-12-16-source-place/places.json": (1, 7, 0),
    "2026-12-17-judge-v2-evaluation/decision.json": (0, 24, 0),
    "2026-12-17-judge-v2-evaluation/second-check-replay.json": (0, 6, 0),
}


def test_so_many_leaves_moved_before_this_ticket_and_with_it():
    found = {}
    for name, report in differences()["reports"].items():
        ours = [r for r in report["leaves"] if WITH in r["moved"]]
        empty = [r for r in ours if [] in r.values() or {} in r.values()]
        found[name] = (report[BEFORE], report[WITH], len(empty))

    assert found == MOVED


_HALVES = r"(first|second|both)/(all|shown_by_174)"
_OUTCOMES = r"(released|released_judges|released_brief|unconfirmed|withheld)"
ALLOWED = {  # report: where a leaf may move with this ticket, a whole path
    "2026-12-15-passages/results.json": rf"/calibration/[^/]+/{_HALVES}/T/{_OUTCOMES}",
    "2026-12-15-verify-display/results.json": (
        rf"/versions/brief_confirmation|/calibration/{_HALVES}/T/{_OUTCOMES}"
        r"|/guard/released_claims|/per_statement/(?P<row>\d+)/.+"
    ),
    "2026-12-16-facts-guard/guard.json": r"/released/calibration, [^/]+/(before|after)/T/released",
    "2026-12-16-judge-v2/tables-s1.json": (
        r"/statement_level/local/.+|/objections_to_code/(V1a|V1b|V2a|V2b)/local/.+"
    ),
    "2026-12-16-source-place/places.json": r"/sets/calibration/.+",
    "2026-12-17-judge-v2-evaluation/decision.json": (
        r"/in_place/cells/(?P<cell>\d+)/supported_shown/(on_top|in_place)/[012]"
    ),
    "2026-12-17-judge-v2-evaluation/second-check-replay.json": (
        r"/over every recorded run/(baseline|shadow|enforced)/released( by the code)?"
    ),
}


def test_every_leaf_that_moved_with_this_ticket_lies_where_the_seven_count():
    """Each of the seven is labelled true, so only counts of true statements may move, and the rows
    of the seven themselves."""
    moved = {
        name: [re.fullmatch(ALLOWED[name], r["path"]) or r for r in report["leaves"] if WITH in r["moved"]]
        for name, report in differences()["reports"].items()
        if report[WITH]
    }

    assert [r for rows in moved.values() for r in rows if isinstance(r, dict)] == []
    verify = "2026-12-15-verify-display/results.json"
    decision = "2026-12-17-judge-v2-evaluation/decision.json"
    new = {
        name: json.loads((gate_replay.MEASUREMENT / "new" / name).read_text(encoding="utf-8"))
        for name in (verify, decision)
    }
    rows = {int(m["row"]) for m in moved[verify] if m["row"]}
    assert {new[verify]["per_statement"][n]["id"] for n in rows} == SEVEN
    cells = [new[decision]["in_place"]["cells"][int(m["cell"])] for m in moved[decision]]
    assert {(c["set"], c["route"]) for c in cells} == {("s1", "local")}


def test_the_tables_of_s2_and_s3_did_not_move():
    for name in ("tables-s2", "tables-s3"):
        for end in (".json", ".md"):
            file = f"2026-12-16-judge-v2/{name}{end}"
            base, new = (gate_replay.MEASUREMENT / s / file for s in ("base", "new"))
            assert base.read_bytes() == new.read_bytes() == (EVIDENCE / file).read_bytes()
