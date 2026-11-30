"""Check the Matt Pocock skills in .claude/skills against one commit of mattpocock/skills.

Upstream is read from Git objects only: a clone without a checkout, its tree listed NUL-delimited
and each file read with git cat-file, so no upstream file is ever written. A .env* path or a
submodule anywhere in the tree refuses the commit before anything else is read, and so does a
link under skills/, a link named SKILL.md or one that leaves the tree. Every SKILL.md under skills/
(but skills/deprecated/) marks a skill named after its folder: that name must be plain (lowercase
letters, digits, ., _ and -, no . or - at either end), equal the name on the one plain name: line
of its frontmatter, and belong to no other skill, nor may a skill sit inside another.

Installed, each skill must be a folder .claude/skills/<name> with the same files, bytes and
executable bits (the owner's execute bit, which Git records) and no links: entries are taken with
lstat, and a link is reported, never followed or opened. skills-lock.json must be a regular file in
version 2 and record each skill as the skills CLI writes it at that commit: source, ref, commit,
path, copy mode and the recomputed content hash. Installed folders (and links) that are not upstream
must be the project's own skills; a regular file beside them is ignored. A .env* name in an installed skill stops the check before any file is
read or hashed: AGENTS.md denies reading those files.

Run as a script, it first clears the repository-local Git variables a hook may pass on (git
rev-parse --local-env-vars) and takes only a full commit SHA. Exit 0 when everything matches, 1
otherwise.

    python3 tools/skills/verify_matt_skills.py [commit]
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

COMMIT = "bbadaa631c37af594e5a05c9cefacd9956136b18"
URL = "https://github.com/mattpocock/skills.git"
# The repository's own skills; tarifhub-evals is its local plugin, which nothing installs.
PROJECT = frozenset({"cas-audit", "cas-status", "new-source", "ship-it", "tarifhub-evals"})
SHA = re.compile(r"[0-9a-f]{40}")
PLAIN = re.compile(r"[a-z0-9](?:[a-z0-9._-]*[a-z0-9])?")  # what the CLI installs unchanged

# The frontmatter as the skills CLI finds it, and the one plain name: line this check reads.
FRONTMATTER = re.compile(r"﻿?---\r?\n([\s\S]*?)\r?\n---")
KEY = re.compile(r"([A-Za-z0-9_][A-Za-z0-9_.-]*)[ \t]*:(?:[ \t]|$)")
NAME = re.compile(r"name[ \t]*:[ \t]+([A-Za-z0-9][A-Za-z0-9 ._-]*?)[ \t]*")


class Skill(NamedTuple):
    path: str  # its folder in the upstream tree
    files: dict[str, tuple[str, str]]  # path in the folder: Git mode, blob id


def git(*args: str, cwd: Path) -> bytes:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True
    ).stdout


def denied(rel: str) -> bool:
    """A path with a .env* part, which nothing here may read (AGENTS.md, Environment)."""
    return any(part.startswith(".env") for part in rel.split("/"))


def frontmatter_name(text: str) -> str | None:
    """The name on the one plain name: line of a SKILL.md frontmatter, else None.

    None as well when YAML could read the frontmatter otherwise than this does: an indented first
    line, a name over several lines, a line that is not a plain key, or no frontmatter at all.
    """
    frontmatter = FRONTMATTER.match(text)
    if not frontmatter:
        return None
    key, names = None, []
    for line in re.split(r"\r\n|\r|\n", frontmatter.group(1)):
        if not line.strip(" \t") or line.lstrip(" \t").startswith("#"):
            continue
        if line[0] in " \t":  # belongs to the key above; a first line or a name may not have it
            if key in (None, "name"):
                return None
            continue
        keyed = KEY.match(line)
        if not keyed:
            return None
        key = keyed.group(1)
        if key == "name":
            names.append(line)
    plain = NAME.fullmatch(names[0]) if len(names) == 1 else None
    return plain.group(1) if plain else None


def tree(clone: Path, commit: str) -> list[tuple[str, str, str, str]]:
    """The commit's whole tree, NUL-delimited so no path is quoted: mode, type, object, path."""
    entries = []
    listing = git("ls-tree", "-r", "-z", "--full-tree", commit, cwd=clone)
    for record in listing.split(b"\0"):
        if record:
            meta, _, path = record.partition(b"\t")
            mode, kind, oid = meta.decode().split()
            entries.append((mode, kind, oid, os.fsdecode(path)))
    return entries


def inventory(clone: Path, commit: str) -> tuple[dict[str, Skill], list[str]]:
    """The skills at commit, from Git objects only, and the problems that refuse the commit."""
    if not SHA.fullmatch(commit):
        return {}, [f"{commit!r}: not a full 40-character commit SHA"]
    try:
        resolved = git("rev-parse", "--verify", "--quiet", f"{commit}^{{commit}}", cwd=clone)
    except subprocess.CalledProcessError:
        resolved = b""
    if resolved.decode().strip() != commit:
        return {}, [f"{commit}: not a commit of the clone"]
    entries = tree(clone, commit)
    problems = [
        f"{path}: a .env* name in the upstream tree; nothing read"
        if denied(path)
        else f"{path}: a submodule in the upstream tree"
        for mode, kind, oid, path in entries
        if denied(path) or kind == "commit"
    ]
    if problems:
        return {}, problems
    for mode, kind, oid, path in entries:
        if mode == "120000":
            target = os.fsdecode(git("cat-file", "blob", oid, cwd=clone))
            parts = target.split("/")
            if (
                path.startswith("skills/")
                or path.rsplit("/", 1)[-1].lower() == "skill.md"
                or target.startswith("/")
                or ".." in parts
                or denied(target)
            ):
                problems.append(f"{path}: a link to {target!r} in the upstream tree")
    folders: dict[str, list[str]] = {}
    for mode, kind, oid, path in entries:
        folder, _, marker = path.rpartition("/")
        if not path.startswith("skills/") or path.startswith("skills/deprecated/"):
            continue
        if marker.lower() == "skill.md":
            if marker != "SKILL.md":
                problems.append(f"{path}: a skill marker that is not SKILL.md")
            folders.setdefault(folder.rsplit("/", 1)[-1], []).append(folder)
    every = sorted(folder for found in folders.values() for folder in found)
    problems += [
        f"{inner}: a skill inside the skill {outer}"
        for outer in every
        for inner in every
        if inner.startswith(f"{outer}/")
    ]
    skills: dict[str, Skill] = {}
    for name, found in sorted(folders.items()):
        if len(found) > 1:
            problems.append(f"{name}: several skills install as {name}: {', '.join(sorted(found))}")
            continue
        folder = found[0]
        files = {
            path[len(folder) + 1 :]: (mode, oid)
            for mode, kind, oid, path in entries
            if path.startswith(f"{folder}/")
        }
        if not PLAIN.fullmatch(name):
            problems.append(f"{folder}: the folder name {name!r} is not plain")
        elif "SKILL.md" in files:
            text = git("cat-file", "blob", files["SKILL.md"][1], cwd=clone).decode("utf-8", "replace")
            declared = frontmatter_name(text)
            if declared != name:
                problems.append(
                    f"{folder}/SKILL.md: frontmatter name {declared!r}, not {name!r}"
                    if declared
                    else f"{folder}/SKILL.md: no plain name: line the skills CLI reads the same way"
                )
            else:
                skills[name] = Skill(folder, files)
    return skills, problems


def entries(folder: Path) -> dict[str, os.stat_result]:
    """Every entry under folder by its path in the folder, from lstat: links are not followed."""

    def fail(error: OSError) -> None:
        raise error

    found = {}
    for current, dirs, files in os.walk(folder, onerror=fail, followlinks=False):
        for name in dirs + files:
            path = Path(current) / name
            found[path.relative_to(folder).as_posix()] = os.lstat(path)
    return found


def read_regular(path: Path) -> bytes:
    """The bytes of a regular file, opened without following a link."""
    flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    with os.fdopen(os.open(path, flags), "rb") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise OSError(f"{path}: not a regular file")
        return handle.read()


EXCLUDED_FILES = {"metadata.json"}
EXCLUDED_DIRS = {".git", "__pycache__", "__pypackages__"}


def folder_hash(folder: Path, found: dict[str, os.stat_result]) -> str:
    """The content hash skills@1.9.1 records: files in byte order of their relative path."""
    files = sorted(
        (os.fsencode(rel), read_regular(folder / rel))
        for rel, info in found.items()
        if stat.S_ISREG(info.st_mode)
        and rel.rsplit("/", 1)[-1] not in EXCLUDED_FILES
        and not EXCLUDED_DIRS & set(rel.split("/")[:-1])
    )
    digest = hashlib.sha256()
    for path, content in files:
        if b"\0" not in content and b"\r\n" in content:
            content = content.replace(b"\r\n", b"\n")
        digest.update(path + b"\0" + str(len(content)).encode() + b"\0" + content)
    return digest.hexdigest()


def check(
    root: Path,
    skills: dict[str, Skill],
    commit: str,
    clone: Path,
    project: frozenset[str] = PROJECT,
) -> list[str]:
    """What differs between root's installed skills and lock and the skills from inventory()."""
    base = root / ".claude" / "skills"
    folders = {path.name: os.lstat(path) for path in base.iterdir()}
    listed = {
        name: entries(base / name)
        for name in skills
        if name in folders and stat.S_ISDIR(folders[name].st_mode)
    }
    # Names first: a .env* name stops the check before any skill file is read or hashed.
    problems = [
        f"{name}/{rel}: a .env* name; no file read or hashed"
        for name in sorted(skills)
        for rel in sorted(set(skills[name].files) | set(listed.get(name, {})))
        if denied(rel)
    ]
    if problems:
        return problems
    lock_path = root / "skills-lock.json"
    if not stat.S_ISREG(os.lstat(lock_path).st_mode):
        return ["skills-lock.json: not a regular file; not read"]
    data = json.loads(read_regular(lock_path))
    if data.get("version") != 2:
        problems.append(f"skills-lock.json: version {data.get('version')!r}, expected 2")
    lock = data.get("skills", {})
    for name, skill in sorted(skills.items()):
        if name not in folders:
            problems.append(f"{name}: not installed")
            continue
        if name not in listed:
            problems.append(f"{name}: not a folder (a link or a file); not read")
            continue
        found, folder = listed[name], base / name
        odd = sorted(
            rel
            for rel, info in found.items()
            if not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode))
        )
        if odd:
            problems.append(f"{name}: links or special files, not followed: {odd}")
            continue
        present = {rel for rel, info in found.items() if stat.S_ISREG(info.st_mode)}
        if present != set(skill.files):
            problems.append(f"{name}: files differ, {sorted(present ^ set(skill.files))}")
        for rel, (mode, blob) in sorted(skill.files.items()):
            if rel not in present:
                continue
            if read_regular(folder / rel) != git("cat-file", "blob", blob, cwd=clone):
                problems.append(f"{name}/{rel}: bytes differ")
            if (mode == "100755") != bool(found[rel].st_mode & stat.S_IXUSR):
                problems.append(f"{name}/{rel}: executable bit differs from {mode}")
        wanted = {
            "source": "mattpocock/skills",
            "ref": commit,
            "commit": commit,
            "sourceType": "github",
            "skillPath": f"{skill.path}/SKILL.md",
            "computedHash": folder_hash(folder, found),
            "installMode": "copy",
        }
        if lock.get(name) != wanted:
            problems.append(f"{name}: lock entry {lock.get(name)}")
    extra_lock = set(lock) - set(skills)
    if extra_lock:
        problems.append(f"lock entries without an upstream skill: {sorted(extra_lock)}")
    # A regular file beside the folders (Finder's .DS_Store, say) is no skill and is ignored.
    others = {name for name, info in folders.items() if not stat.S_ISREG(info.st_mode)}
    others -= set(skills)
    if others != project:
        problems.append(f"other folders: {sorted(others)}, expected {sorted(project)}")
    counts: dict[str, int] = {}
    for skill in skills.values():
        category = skill.path.split("/")[1] if skill.path.count("/") > 1 else "-"
        counts[category] = counts.get(category, 0) + 1
    print(f"{len(skills)} upstream skills at {commit[:12]} {dict(sorted(counts.items()))}")
    print(f"project skills: {sorted(others)}")
    return problems


def main() -> int:
    # A Git hook or a wrapper can pass on GIT_DIR, GIT_WORK_TREE, GIT_INDEX_FILE and the other
    # repository-local variables; the git calls below would act on the repository they name.
    # Git lists them; they go first.
    for name in git("rev-parse", "--local-env-vars", cwd=Path.cwd()).decode().split():
        os.environ.pop(name, None)
    commit = sys.argv[1] if len(sys.argv) > 1 else COMMIT
    if not SHA.fullmatch(commit):
        print(f"pass the full 40-character commit SHA, not {commit!r}")
        return 1
    root = Path(git("rev-parse", "--show-toplevel", cwd=Path.cwd()).decode().strip())
    with tempfile.TemporaryDirectory() as tmp:
        clone = Path(tmp) / "skills"
        git("clone", "--no-checkout", "--quiet", URL, str(clone), cwd=Path(tmp))
        skills, problems = inventory(clone, commit)
        if not problems:
            problems = check(root, skills, commit, clone)
    for problem in problems:
        print(problem)
    print("all match" if not problems else f"{len(problems)} problem(s)")
    return 0 if not problems else 1


if __name__ == "__main__":
    sys.exit(main())
