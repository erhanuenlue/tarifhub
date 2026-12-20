"""Search the lines a change adds for the IDs of the protected Z4 set and run: counts only.

Two searches, each with the same search on its source as the positive control:

* the question and family IDs of a frozen set's published freeze record (``exposure``);
* the call IDs (cell records and books), passage keys (supplied and cited) and answer IDs
  (blinding key) of a run folder, except the answer IDs given with ``--except`` (an answer a
  published page already names).

An ID counts only as a whole token: not inside a longer name of letters, digits and
underscores. The added lines are those of ``git diff`` from the merge base of ``--base`` to the
work tree; ``git diff`` does not see untracked files, so the check refuses to run while any
exists. The command prints numbers of IDs and lines only, never an ID; an error by its class.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from collections.abc import Iterable
from pathlib import Path

LEDGERS = "books"


class Untracked(Exception):
    """Files git does not track lie in the work tree: their lines would go unsearched."""


def _jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def found(ids: Iterable[str], text: str) -> set[str]:
    """The IDs that occur in ``text`` as a whole token."""

    return {
        i
        for i in ids
        if i in text and re.search(rf"(?<![A-Za-z0-9_]){re.escape(i)}(?![A-Za-z0-9_])", text)
    }


def added_lines(repo: Path, base: str) -> tuple[str, int, int]:
    """The lines the change adds (merge base of ``base`` to the work tree), their number and
    the number of files they lie in."""

    def git(*args: str) -> str:
        return subprocess.run(["git", "-C", str(repo), *args], check=True, capture_output=True,
                              text=True).stdout  # fmt: skip

    untracked = git("ls-files", "--others", "--exclude-standard").splitlines()
    if untracked:
        raise Untracked(len(untracked))
    start = git("merge-base", base, "HEAD").strip()
    lines, files, current = [], set(), None
    for line in git("diff", "--unified=0", "--no-color", "--no-ext-diff", start).splitlines():
        if line.startswith("+++ "):
            current = line[4:]
        elif line.startswith("+"):
            lines.append(line[1:])
            files.add(current)
    return "\n".join(lines), len(lines), len(files)


def run_ids(folder: Path, left_out: set[str]) -> tuple[dict[str, set[str]], str, int]:
    """The run folder's call IDs, passage keys and answer IDs (less ``left_out``), the text of
    the files they come from, and how many answer IDs were left out."""

    records = _jsonl(folder / "matrix" / "records.jsonl")
    key = json.loads((folder / "key.json").read_text(encoding="utf-8"))
    books = sorted((folder / LEDGERS).glob("*.jsonl"))
    calls = {c["call_id"] for r in records for c in r["calls"]}
    calls |= {e["call_id"] for book in books for e in _jsonl(book) if e.get("call_id")}
    keys = {k for r in records for k in r["supplied_passage_keys"] + r["cited_passage_keys"]}
    answers = {e["answer_id"] for e in key["items"]}
    sources = "\n".join(
        p.read_text(encoding="utf-8")
        for p in [folder / "matrix" / "records.jsonl", folder / "key.json", *books]
    )
    ids = {"call IDs": calls, "passage keys": keys, "answer IDs": answers - left_out}
    return ids, sources, len(answers & left_out)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path, help="the run folder")
    parser.add_argument("--freeze-record", type=Path, required=True)
    parser.add_argument("--base", default="origin/main")
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parent)
    parser.add_argument("--except", dest="left_out", action="append", default=[])
    args = parser.parse_args(argv)
    try:
        text, n_lines, n_files = added_lines(args.repo, args.base)
        print(f"added lines: {n_lines} in {n_files} files")
        source = args.freeze_record.read_text(encoding="utf-8")
        exposure = json.loads(source)["exposure"]
        frozen = {
            "question IDs": {e["question_id"] for e in exposure},
            "family IDs": {e["family_id"] for e in exposure},
        }
        ids, folder_text, left = run_ids(args.folder, set(args.left_out))
        for label, groups, where, control, extra in (
            ("freeze record", frozen, "the freeze record", source, ""),
            ("run folder", ids, "the run folder", folder_text, f" ({left} left out)"),
        ):
            sizes = ", ".join(f"{len(v)} {k}" for k, v in groups.items())
            every = set().union(*groups.values())
            hits = ", ".join(f"{len(found(v, text))} {k}" for k, v in groups.items())
            print(
                f"{label}: {sizes}{extra}; found in {where} (positive control): "
                f"{len(found(every, control))} of {len(every)}; in the added lines: {hits}"
            )
    except Untracked as error:
        print(f"refused: {error.args[0]} untracked files; add or remove them first")
        return 2
    except Exception as error:  # noqa: BLE001 - a message may quote an ID: the class only
        print(f"stopped: {type(error).__name__}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
