"""Check the Matt Pocock skills in .claude/skills against one commit of mattpocock/skills.

Every skill directory under skills/ (but skills/deprecated/) must be installed with the same files,
bytes and executable bits, and recorded in skills-lock.json as the skills CLI writes it at that
commit: source, ref, commit, path, copy mode and the recomputed content hash. Installed folders that
are not upstream are listed as project skills, so a change to them shows. A .env* name in an
upstream skill or under an installed one stops the check before any file is read or hashed: AGENTS.md
denies reading those files. Run as a script, it first clears the repository-local Git variables a
hook may pass on (git rev-parse --local-env-vars). Exit 0 when everything matches, 1 otherwise.

    python3 tools/skills/verify_matt_skills.py [commit]
"""

from __future__ import annotations

import hashlib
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


def denied(rel: str) -> bool:
    """A path with a .env* part, which nothing here may read (AGENTS.md, Environment)."""
    return any(part.startswith(".env") for part in rel.split("/"))


EXCLUDED_FILES = {"metadata.json"}
EXCLUDED_DIRS = {".git", "__pycache__", "__pypackages__"}


def folder_hash(folder: Path) -> str:
    """The content hash skills@1.9.1 records: files in byte order of their relative path."""
    files = sorted(
        (p.relative_to(folder).as_posix().encode(), p.read_bytes())
        for p in folder.rglob("*")
        if p.is_file()
        and p.name not in EXCLUDED_FILES
        and not EXCLUDED_DIRS & set(p.relative_to(folder).parts[:-1])
    )
    digest = hashlib.sha256()
    for path, content in files:
        if b"\0" not in content and b"\r\n" in content:
            content = content.replace(b"\r\n", b"\n")
        digest.update(path + b"\0" + str(len(content)).encode() + b"\0" + content)
    return digest.hexdigest()


def check(root: Path, checkout: Path, commit: str) -> list[str]:
    problems = []
    source = upstream(checkout)
    lock = json.loads((root / "skills-lock.json").read_text(encoding="utf-8"))["skills"]
    installed = {p.name for p in (root / ".claude" / "skills").iterdir() if p.is_dir()}
    # Names first: a .env* name stops the check before any skill file is read or hashed.
    for name, (_, files) in sorted(source.items()):
        folder = root / ".claude" / "skills" / name
        names = set(files)
        if name in installed:
            names |= {p.relative_to(folder).as_posix() for p in folder.rglob("*")}
        problems += [
            f"{name}/{rel}: a .env* name; no file read or hashed"
            for rel in sorted(names)
            if denied(rel)
        ]
    if problems:
        return problems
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
            "source": "mattpocock/skills",
            "ref": commit,
            "commit": commit,
            "sourceType": "github",
            "skillPath": f"skills/{category}/{name}/SKILL.md",
            "computedHash": folder_hash(folder),
            "installMode": "copy",
        }
        if entry != wanted:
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
    # A Git hook or a wrapper can pass on GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE and the other
    # repository-local variables; the git calls below, the detached checkout in the temporary
    # clone among them, would act on the repository they name. Git lists them; they go first.
    for name in git("rev-parse", "--local-env-vars", cwd=Path.cwd()).decode().split():
        os.environ.pop(name, None)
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
