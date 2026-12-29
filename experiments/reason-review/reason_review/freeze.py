"""What was fixed before an untouched section was read, and the check that nothing of it differs.

    python -m reason_review.freeze      prints the table of SHA-256 of every frozen file

rule.md fixes what is measured and how it is counted. call-v2.md fixes the model call as it was repaired afterwards, before
any untouched section was read: it speaks for the files of REPAIRED and for no other.
"""

import fcntl
import hashlib
import os
import re
import subprocess
from contextlib import contextmanager
from pathlib import Path

from . import config, judgement

RULE = config.EVIDENCE / "rule.md"
CALL = config.EVIDENCE / "call-v2.md"
JUDGEMENT = config.EVIDENCE / "judgement.json"
PACKAGE = "experiments/reason-review/"
FROZEN = (
    *(
        PACKAGE + f"data/{name}"
        for name in ("cases.json", "gegenleser-von-hand.txt", "leser-produkt.txt", "leser-von-hand.txt")
    ),
    *(
        PACKAGE + f"reason_review/{name}.py"
        for name in ["__init__", "cases", "config", "flow", "freeze", "judgement", "models", "optimise", "request", "runner", "trace"]
    ),
    PACKAGE + "pyproject.toml",
    PACKAGE + "uv.lock",
    str((config.EVIDENCE / "score.py").relative_to(config.REPO)),
)


REPAIRED = tuple(PACKAGE + f"reason_review/{name}.py" for name in ("config", "flow", "freeze", "models", "optimise", "request", "runner"))


class Refused(Exception):
    """Nothing was sent, and this is why."""


@contextmanager
def alone(folder: Path):
    """Only one process at a time works on a folder of stored answers: two would ask for the same answer twice. The lock is
    on the folder itself, so it is the same one wherever a process keeps its runs."""
    folder.mkdir(parents=True, exist_ok=True)
    handle = os.open(folder, os.O_RDONLY)
    try:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise Refused(f"another process works on {folder.name}") from None
        yield
    finally:
        os.close(handle)


def sha256(path: str) -> str:
    file = config.REPO / path
    return hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else "missing"


def table(file: Path) -> dict[str, str]:
    """The files and SHA-256 that rule.md or call-v2.md lists."""
    text = file.read_text(encoding="utf-8") if file.is_file() else ""
    return dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", text, re.MULTILINE))


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "--no-optional-locks", "-C", str(config.REPO), *args], capture_output=True, text=True, check=False)


def first_commit(path: str) -> str | None:
    """The commit that added a file for the first time."""
    return next(reversed(git("log", "--diff-filter=A", "--format=%H", "--", path).stdout.split()), None)


def files_of(commit_id: str) -> list[str]:
    return git("show", "--no-renames", "--name-only", "--format=", commit_id).stdout.split("\n")[:-1]


def commit() -> str:
    return git("rev-parse", "HEAD").stdout.strip()


def call() -> str:
    """The SHA-256 of call-v2.md: every stored answer carries it, and none made under another call is used."""
    return sha256(str(CALL.relative_to(config.REPO)))


def check() -> None:
    """Refuse while a frozen file differs, the judgement is missing or did not come in alone, the repaired call did not
    come in alone and before every stored answer, or the tree is dirty."""
    fixed, repaired = table(RULE), table(CALL)
    if set(fixed) != set(FROZEN):
        raise Refused("rule.md is missing or does not list exactly the frozen files")
    if set(repaired) != set(REPAIRED):
        raise Refused("call-v2.md is missing or does not list exactly the repaired files")
    if changed := [path for path in FROZEN if sha256(path) != (fixed | repaired)[path]]:
        raise Refused(f"differs from rule.md or call-v2.md: {', '.join(changed)}")
    if not JUDGEMENT.is_file():
        raise Refused("the judgement file is missing")
    judgement.load(JUDGEMENT)
    names = [str(path.relative_to(config.REPO)) for path in (RULE, JUDGEMENT)]
    added = first_commit(names[1])
    if not added or git("diff", "--quiet", added, "--", *names).returncode:
        raise Refused("rule.md or the judgement differs from the commit that brought the judgement in")
    if files_of(added) != [names[1]]:  # so rule and frozen files are those of the commit before
        raise Refused("the commit that brought the judgement in changed other files too")
    stored = str(config.ANSWERS.relative_to(config.REPO)) + "/"
    call = str(CALL.relative_to(config.REPO))
    came = first_commit(call)
    if not came or git("diff", "--quiet", came, "--", call).returncode:
        raise Refused("call-v2.md differs from the commit that brought it in")
    if files_of(came) != [call]:
        raise Refused("the commit that brought call-v2.md in changed other files too")
    held = git("log", "--full-history", "--format=%H", came, "--", stored)
    if held.returncode or held.stdout.strip():  # no commit up to this one ever held an answer, also none that was taken away again
        raise Refused("call-v2.md came in after an answer was stored")
    status = git("status", "--porcelain", "--untracked-files=all", "--no-renames")
    dirty = [line[3:] for line in status.stdout.splitlines() if not line[3:].strip('"').startswith(stored)]
    if status.returncode or dirty:
        raise Refused(f"uncommitted changes outside the stored answers: {', '.join(dirty[:5])}")


if __name__ == "__main__":
    for path in FROZEN:
        print(f"| `{path}` | `{sha256(path)}` |")
