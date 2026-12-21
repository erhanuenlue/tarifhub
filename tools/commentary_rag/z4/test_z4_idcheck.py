"""Offline tests of ``z4_idcheck``: the search of a change's added lines for the IDs of a frozen
set's record and of a run folder, with the same search on the sources as the positive control.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import z4_idcheck as zi

CALL = "abcdef0123456789/Frage-7/A/r1/claude-opus-5-5/call1"


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                          text=True).stdout  # fmt: skip


def world(root: Path) -> dict:
    run = root / "run"
    (run / "matrix").mkdir(parents=True)
    (run / "books").mkdir()
    (run / "matrix" / "records.jsonl").write_text(json.dumps({
        "calls": [{"call_id": CALL}], "supplied_passage_keys": ["pk-geheim-1", "pk-geheim-2"],
        "cited_passage_keys": ["pk-geheim-1"]}) + "\n", encoding="utf-8")  # fmt: skip
    (run / "key.json").write_text(json.dumps({"items": [{"answer_id": "Y07"}, {"answer_id": "Y58"}]}),
                                  encoding="utf-8")  # fmt: skip
    (run / "books" / "z5-judge-ledger-openai.jsonl").write_text(
        json.dumps({"event": "reserve", "call_id": "z4-run/Y07/openai/gpt-6-luna/r1/1/call1"}) + "\n",
        encoding="utf-8",
    )
    record = root / "freeze.json"
    record.write_text(json.dumps({"exposure": [{"question_id": "Frage-7", "family_id": "F-geheim"}]}),
                      encoding="utf-8")  # fmt: skip
    repo = root / "repo"
    repo.mkdir()
    git(repo, "init", "-q", "-b", "main")
    git(repo, "config", "user.email", "test@example.invalid")
    git(repo, "config", "user.name", "Test")
    (repo / "a.md").write_text("Frage-7 stand schon vorher hier\n", encoding="utf-8")
    git(repo, "add", "a.md")
    git(repo, "commit", "-q", "-m", "base")
    return {"run": run, "record": record, "repo": repo}


def check(w: dict, capsys) -> list[str]:
    code = zi.main([str(w["run"]), "--freeze-record", str(w["record"]), "--base", "main",
                    "--repo", str(w["repo"]), "--except", "Y58"])  # fmt: skip
    assert code == 0
    return capsys.readouterr().out.splitlines()


def test_ids_in_the_added_lines_are_counted_and_the_sources_are_the_positive_control(
    tmp_path: Path, capsys
):
    w = world(tmp_path)
    git(w["repo"], "switch", "-q", "-c", "change")
    (w["repo"] / "a.md").write_text(
        "Frage-7 stand schon vorher hier\nneu: Y07 und pk-geheim-2, Y58, Y070, Frage-70\n",
        encoding="utf-8",
    )
    (w["repo"] / "b.md").write_text("F-geheim\n", encoding="utf-8")
    git(w["repo"], "add", "a.md", "b.md")
    git(w["repo"], "commit", "-q", "-m", "change")

    out = check(w, capsys)

    assert out == [
        "added lines: 2 in 2 files",
        "freeze record: 1 question IDs, 1 family IDs; found in the freeze record (positive "
        "control): 2 of 2; in the added lines: 0 question IDs, 1 family IDs",  # Frage-70 is no Frage-7
        "run folder: 2 call IDs, 2 passage keys, 1 answer IDs (1 left out); found in the run "
        "folder (positive control): 5 of 5; in the added lines: 0 call IDs, 1 passage keys, "
        "1 answer IDs",
    ]


def test_a_change_without_any_id_counts_zero_everywhere(tmp_path: Path, capsys):
    w = world(tmp_path)
    git(w["repo"], "switch", "-q", "-c", "change")
    (w["repo"] / "c.md").write_text("Nichts Geheimes, nur Y5 und Frage-\n", encoding="utf-8")
    git(w["repo"], "add", "c.md")
    git(w["repo"], "commit", "-q", "-m", "change")

    out = check(w, capsys)

    assert out[1].endswith("in the added lines: 0 question IDs, 0 family IDs")
    assert out[2].endswith("in the added lines: 0 call IDs, 0 passage keys, 0 answer IDs")
    assert not any(word in "\n".join(out) for word in ("Y07", "pk-geheim", "Frage-7", CALL))


def test_untracked_files_refuse_the_check_because_git_diff_does_not_see_them(tmp_path: Path, capsys):
    w = world(tmp_path)
    git(w["repo"], "switch", "-q", "-c", "change")
    (w["repo"] / "neu.md").write_text("Y07\n", encoding="utf-8")

    code = zi.main([str(w["run"]), "--freeze-record", str(w["record"]), "--base", "main",
                    "--repo", str(w["repo"]), "--except", "Y58"])  # fmt: skip

    assert code == 2
    assert capsys.readouterr().out == "refused: 1 untracked files; add or remove them first\n"
