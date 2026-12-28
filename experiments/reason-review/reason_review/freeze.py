"""What was fixed before an untouched section was read, and the check that nothing of it differs.

    python -m reason_review.freeze      prints the table of SHA-256 for rule.md
"""

import hashlib
import re
import subprocess

from . import config, judgement

RULE = config.EVIDENCE / "rule.md"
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


class Refused(Exception):
    """Nothing was sent, and this is why."""


def sha256(path: str) -> str:
    file = config.REPO / path
    return hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else "missing"


def table() -> dict[str, str]:
    """The files and SHA-256 that rule.md lists."""
    text = RULE.read_text(encoding="utf-8") if RULE.is_file() else ""
    return dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", text, re.MULTILINE))


def git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "--no-optional-locks", "-C", str(config.REPO), *args], capture_output=True, text=True, check=False)


def commit() -> str:
    return git("rev-parse", "HEAD").stdout.strip()


def check() -> None:
    """Refuse while a frozen file differs, the judgement is missing or not committed, or the tree is dirty."""
    fixed = table()
    if set(fixed) != set(FROZEN):
        raise Refused("rule.md is missing or does not list exactly the frozen files")
    if changed := [path for path in FROZEN if sha256(path) != fixed[path]]:
        raise Refused(f"differs from rule.md: {', '.join(changed)}")
    if not JUDGEMENT.is_file():
        raise Refused("the judgement file is missing")
    judgement.load(JUDGEMENT)
    names = [str(path.relative_to(config.REPO)) for path in (RULE, JUDGEMENT)]
    added = git("log", "--diff-filter=A", "--format=%H", "--", names[1]).stdout.split()
    if not added or git("diff", "--quiet", added[-1], "--", *names).returncode:
        raise Refused("rule.md or the judgement differs from the commit that brought the judgement in")
    stored = str(config.ANSWERS.relative_to(config.REPO)) + "/"
    status = git("status", "--porcelain", "--untracked-files=all", "--no-renames")
    dirty = [line[3:] for line in status.stdout.splitlines() if not line[3:].strip('"').startswith(stored)]
    if status.returncode or dirty:
        raise Refused(f"uncommitted changes outside the stored answers: {', '.join(dirty[:5])}")


if __name__ == "__main__":
    for path in FROZEN:
        print(f"| `{path}` | `{sha256(path)}` |")
