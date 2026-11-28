"""Check the Matt Pocock skills in .claude/skills against one commit of mattpocock/skills.

Every skill directory under skills/ (but skills/deprecated/) must be installed with the same files,
bytes and executable bits, and recorded in skills-lock.json at that commit. Installed folders that
are not upstream are listed as project skills, so a change to them shows. Exit 0 when everything matches, 1 otherwise.

    python3 tools/skills/verify_matt_skills.py [commit]
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

COMMIT = "bbadaa631c37af594e5a05c9cefacd9956136b18"
PROJECT = {
    "cas-audit",
    "cas-status",
    "new-source",
    "ship-it",
}  # the repository's own skills


def git(*args: str, cwd: Path) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True
    ).stdout


def upstream(checkout: Path) -> dict[str, tuple[str, dict[str, tuple[str, str]]]]:
    """Each upstream skill: its category and files (relative path: mode, blob id)."""
    skills: dict[str, tuple[str, dict[str, tuple[str, str]]]] = {}
    for line in (
        git("ls-tree", "-r", "HEAD", "skills", cwd=checkout).decode().splitlines()
    ):
        meta, path = line.split("\t", 1)
        mode, _, blob = meta.split()
        parts = path.split("/")
        if len(parts) < 4 or parts[1] == "deprecated":
            continue
        skills.setdefault(parts[2], (parts[1], {}))[1]["/".join(parts[3:])] = (
            mode,
            blob,
        )
    return {name: entry for name, entry in skills.items() if "SKILL.md" in entry[1]}


def check(root: Path, checkout: Path, commit: str) -> list[str]:
    problems = []
    source = upstream(checkout)
    lock = json.loads((root / "skills-lock.json").read_text(encoding="utf-8"))["skills"]
    installed = {p.name for p in (root / ".claude" / "skills").iterdir() if p.is_dir()}
    for name, (category, files) in sorted(source.items()):
        if name not in installed:
            problems.append(f"{name}: not installed")
            continue
        folder = root / ".claude" / "skills" / name
        present = {
            p.relative_to(folder).as_posix() for p in folder.rglob("*") if p.is_file()
        }
        if present != set(files):
            problems.append(f"{name}: files differ, {sorted(present ^ set(files))}")
        for rel, (mode, blob) in files.items():
            if rel not in present:
                continue
            if (folder / rel).read_bytes() != git(
                "cat-file", "blob", blob, cwd=checkout
            ):
                problems.append(f"{name}/{rel}: bytes differ")
            if (mode == "100755") != os.access(folder / rel, os.X_OK):
                problems.append(f"{name}/{rel}: executable bit differs from {mode}")
        entry = lock.get(name, {})
        wanted = {
            "commit": commit,
            "skillPath": f"skills/{category}/{name}/SKILL.md",
            "installMode": "copy",
        }
        if any(entry.get(k) != v for k, v in wanted.items()) or "skillName" in entry:
            problems.append(f"{name}: lock entry {entry}")
    extra_lock = set(lock) - set(source)
    if extra_lock:
        problems.append(f"lock entries without an upstream skill: {sorted(extra_lock)}")
    others = installed - set(source)
    if others != PROJECT:
        problems.append(
            f"project skills changed: {sorted(others)}, expected {sorted(PROJECT)}"
        )
    counts: dict[str, int] = {}
    for category, _ in source.values():
        counts[category] = counts.get(category, 0) + 1
    print(
        f"{len(source)} upstream skills at {commit[:12]} {dict(sorted(counts.items()))}"
    )
    print(f"project skills: {sorted(others)}")
    return problems


def main() -> int:
    commit = sys.argv[1] if len(sys.argv) > 1 else COMMIT
    root = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()).decode().strip())
    with tempfile.TemporaryDirectory() as tmp:
        checkout = Path(tmp) / "skills"
        url = "https://github.com/mattpocock/skills.git"
        git("clone", "--quiet", url, str(checkout), cwd=Path(tmp))
        git("checkout", "--quiet", "--detach", commit, cwd=checkout)
        problems = check(root, checkout, commit)
    for problem in problems:
        print(problem)
    print("all match" if not problems else f"{len(problems)} problem(s)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
