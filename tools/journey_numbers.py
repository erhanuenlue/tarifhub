#!/usr/bin/env python3
"""journey_numbers: counts the work behind the project. Standard library only.

    python3 tools/journey_numbers.py count     # write tools/journey_numbers.json, then print the sums
    python3 tools/journey_numbers.py           # print the sums of that file, as docs/journey.md gives them

Everything is counted from commit SINCE to commit UNTIL. The rules:
- pull requests: commits on the first-parent line of main whose subject ends in "(#number)" or begins with "Merge pull request #number", by the
  date of the commit.
- lines: all lines of the files under ROOTS that Git holds at the commit, blank lines and comments included. TEST names the tests, *.md is the
  documentation, CODE the rest. Data, notebooks, pictures, lock files, generated or third-party files (SKIP) and working material outside ROOTS are
  left out.
- runs: different run numbers that the program gave itself (RUN) in the files under docs/evidence/ and notebooks/: ca- for the change brief with its
  answer, as- for the agent's search, eo- for a model's ordering. A run nobody recorded is missing.
- issues: opened on GitHub between the two commits, and whether they were closed by the second one. An issue holds a defect, a gap or a task.
- sessions: transcripts that the coding assistant keeps on the author's Mac, only those started in this repository or one of its worktrees. Only times,
  identifiers and token counts are read, and only sums are written. A session counts once a model has answered in it. Running time adds the steps
  between two messages of a session; a step longer than PAUSE counts as a pause. Sessions that ran side by side both count, so it is no working time.
  Tokens are those the models read, once per answer: new ones and ones from the cache. The tokens they wrote are left out, because the transcripts hold
  only a placeholder for them. The assistant deletes old transcripts, so the count begins on the first day from which on they are complete: after the
  end of the oldest one kept, and after the last day on which a pull request landed and no session ran on that day or the day before.
  ELSEWHERE more sessions ran in other copies of the repository or in folders Git no longer lists; they are not in the sums, so these are minimum numbers.
The Git history gives the first three to anyone who has it. The last two need `gh` and the author's Mac, and the format of the transcripts is internal
to the assistant and may change, so their sums stand in the file. A test compares the table of docs/journey.md with them.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
NUMBERS = Path(__file__).resolve().with_suffix(".json")
SINCE, UNTIL = "530f8501a288f8e99cb7480ace326d42bef9a9c8", "e493352ee05cbb5111638d3767a9cf83bcb6f098"
ZURICH, PAUSE = ZoneInfo("Europe/Zurich"), timedelta(minutes=15)
# Found on 27 December 2026 by running transcripts() over the start folders outside homes(): a model answered in 23 sessions there between the first day
# counted and UNTIL. 10 ran in folders that still hold a copy of the repository; the folders of 13 are empty or gone and were told by their names.
ELSEWHERE = 23

ROOTS = ("apps", "db", "docs", "notebooks", "scripts", "services", "tools", "README.md", "AGENTS.md", "CLAUDE.md", "ABGRENZUNG.md")
SKIP = re.compile(r"^docs/(pitch|presentation|cockpit)/|(^|/)(reveal|node_modules)/")
CODE = re.compile(r"\.(py|ts|tsx|js|mjs|cjs|css|sql|sh)$|^scripts/analyst$")
TEST = re.compile(r"(^|/)(tests?|e2e|e2e-live)/|(^|/)(test_[^/]*|conftest)\.py$|\.(test|spec)\.[a-z]+$")
RUN = r"(ca-20[0-9]{6}T[0-9]{6}Z-[0-9a-f]{8}|(as|eo)-[0-9a-f]{16})"


def run(*command: str) -> str:
    return subprocess.run(command, cwd=ROOT, check=True, capture_output=True, text=True).stdout


def week(day: date) -> str:
    return (day - timedelta(days=day.weekday())).isoformat()


def landed() -> list[date]:
    """The days on which the pull requests landed, one entry each."""
    found = {}
    for line in run("git", "log", "--first-parent", "--format=%cI %s", f"{SINCE}..{UNTIL}").splitlines():
        when, subject = line.split(" ", 1)
        if number := re.search(r"\(#(\d+)\)$|^Merge pull request #(\d+) ", subject):
            found[number[1] or number[2]] = datetime.fromisoformat(when).astimezone(ZURICH).date()
    return sorted(found.values())


def kind(path: str) -> str | None:
    if SKIP.search(path):
        return None
    if path.endswith(".md"):
        return "documentation"
    return ("tests" if TEST.search(path) else "code") if CODE.search(path) else None


def lines(commit: str) -> dict[str, int]:
    total = Counter()
    for entry in run("git", "grep", "-I", "-c", "-e", "", commit, "--", *ROOTS).splitlines():
        path, count = entry.split(":", 1)[1].rsplit(":", 1)
        total[kind(path)] += int(count)
    return {name: total[name] for name in ("code", "tests", "documentation")}


def runs() -> dict[str, int]:
    words = set(run("git", "grep", "-ohE", f"[0-9A-Za-z_]*{RUN}[0-9A-Za-z_]*", UNTIL, "--", "docs/evidence", "notebooks").split())
    return {name: sum(w.startswith(name) for w in words if re.fullmatch(RUN, w)) for name in ("ca", "as", "eo")}


def issues(since: datetime, until: datetime) -> list[list]:
    """Number, day opened, day closed (null while open at UNTIL) of every issue opened in the period."""
    out = []
    for issue in json.loads(run("gh", "issue", "list", "--state", "all", "--limit", "5000", "--json", "number,createdAt,closedAt")):
        opened, closed = moment(issue["createdAt"]), moment(issue["closedAt"])
        if since < opened <= until:
            out.append([issue["number"], opened.date().isoformat(), closed.date().isoformat() if closed and closed <= until else None])
    return sorted(out)


def moment(text: str | None) -> datetime | None:
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).astimezone(ZURICH) if text else None
    except (AttributeError, ValueError):
        return None


def homes() -> list[str]:
    """The main folder and every worktree Git lists, also one that lies beside the main folder."""
    return [line.removeprefix("worktree ") for line in run("git", "worktree", "list", "--porcelain").splitlines() if line.startswith("worktree ")]


def transcripts(folder: Path, homes: list[str]) -> dict[str, dict]:
    """Per session started under one of `homes`: the times of its messages and, per answer of a model, its time and token counts."""
    starts = tuple(f"{home}/".lower() for home in homes)
    sessions, seen = defaultdict(lambda: {"home": None, "times": [], "answers": {}}), set()
    for path in sorted([*folder.glob("*/*.jsonl"), *folder.glob("*/*/subagents/**/*.jsonl")], key=str):
        with path.open(encoding="utf-8", errors="replace") as file:
            for line in file:
                try:
                    entry = json.loads(line)
                except ValueError:
                    continue
                if not isinstance(entry, dict) or entry.get("type") not in ("user", "assistant"):
                    continue
                at, name = moment(entry.get("timestamp")), entry.get("uuid")
                if at is None or name in seen:  # a branch of a session copies the messages before it
                    continue
                seen.update([name] if name else [])
                session = sessions[entry.get("sessionId") or path.relative_to(folder).parts[1].split(".")[0]]
                if session["home"] is None and entry.get("cwd"):
                    session["home"] = f"{entry['cwd']}/".lower().startswith(starts)
                session["times"].append(at)
                message = entry.get("message") if isinstance(entry.get("message"), dict) else {}
                usage = message.get("usage")
                if entry["type"] == "assistant" and usage and message.get("model") != "<synthetic>":
                    new = (usage.get("input_tokens") or 0) + (usage.get("cache_creation_input_tokens") or 0)
                    old = session["answers"].get(message.get("id") or name, (at, 0, 0))  # one answer stands on several lines
                    session["answers"][message.get("id") or name] = (old[0], max(old[1], new), max(old[2], usage.get("cache_read_input_tokens") or 0))
    return {name: s for name, s in sessions.items() if s["home"] and s["answers"]}


def summed(sessions: dict[str, dict], merges: list[date], since: datetime, until: datetime) -> dict | None:
    """The sums per week from the first day on which the transcripts are complete, or None without any."""
    if not sessions:
        return None
    active = {at.date() for s in sessions.values() for at in s["times"]}
    gaps = [day for day in merges if not active & {day, day - timedelta(days=1)}]
    after = max([since.date(), min(max(s["times"]) for s in sessions.values()).date(), *gaps])
    days = sorted(day for day in active if after < day <= until.date())
    if not days:
        return None
    weeks = defaultdict(lambda: {"sessions": 0, "minutes": 0, "new_tokens": 0, "cached_tokens": 0})
    for session in sessions.values():
        counted = [a for a in session["answers"].values() if a[0].date() >= days[0] and a[0] <= until]
        times = sorted(at for at in session["times"] if at.date() >= days[0] and at <= until)
        if not counted:
            continue
        weeks[week(min(a[0] for a in counted).date())]["sessions"] += 1
        for at, new, cached in counted:
            weeks[week(at.date())]["new_tokens"] += new
            weeks[week(at.date())]["cached_tokens"] += cached
        for one, two in zip(times, times[1:]):
            if two - one <= PAUSE:
                weeks[week(one.date())]["minutes"] += (two - one).total_seconds() / 60
    for sums in weeks.values():
        sums["minutes"] = round(sums["minutes"])
    return {"from": days[0].isoformat(), "weeks": dict(sorted(weeks.items()))}


def count() -> dict:
    since, until = (moment(run("git", "log", "-1", "--format=%cI", commit).strip()) for commit in (SINCE, UNTIL))
    merges = landed()
    folder = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    return {
        "since": SINCE, "until": UNTIL, "until_time": until.isoformat(), "counted_on": datetime.now(ZURICH).date().isoformat(),
        "pull_requests": dict(sorted(Counter(map(week, merges)).items())),
        "lines": {"since": lines(SINCE), "until": lines(UNTIL)},
        "runs": runs(),
        "issues": issues(since, until),
        "sessions": summed(transcripts(folder, homes()), merges, since, until),
    }


def totals(numbers: dict) -> dict[str, int | str]:
    """The figures as the page prints them."""
    issued, sessions = numbers["issues"], numbers["sessions"]
    out = {"pull requests": sum(numbers["pull_requests"].values())}
    out |= {f"lines, {name}, {at}": numbers["lines"][at][name] for name in ("code", "tests", "documentation") for at in ("since", "until")}
    out |= {"runs": sum(numbers["runs"].values())} | {f"runs, {name}": n for name, n in numbers["runs"].items()}
    out |= {"issues opened": len(issued), "issues closed": sum(i[2] is not None for i in issued), "issues open": sum(i[2] is None for i in issued)}
    if sessions:
        out["sessions counted from"] = sessions["from"]
        out |= {name: sum(w[name] for w in sessions["weeks"].values()) for name in ("sessions", "minutes", "new_tokens", "cached_tokens")}
        out["hours"] = round(out["minutes"] / 60)
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("what", nargs="?", choices=("print", "count"), default="print")
    if ap.parse_args().what == "count":
        text = json.dumps(count(), indent=1)
        NUMBERS.write_text(re.sub(r"\[\s+(\d+),\s+(\S+),\s+(\S+)\s+\]", r"[\1, \2, \3]", text) + "\n", encoding="utf-8")  # an issue on one line
    for name, value in totals(json.loads(NUMBERS.read_text(encoding="utf-8"))).items():
        print(f"{name}: {value:,}" if isinstance(value, int) else f"{name}: {value}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
