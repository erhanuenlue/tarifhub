"""The measuring run: it refuses unless everything is as rule.md froze it, ranks once, and stores every ranking.

    scripts/analyst python experiments/context-search/run.py check <export.json>    is it the sheet, whole and readable?
    scripts/analyst python experiments/context-search/run.py freeze                 write the hashes into rule.md
    python3 .scratch/60/allein.py scripts/analyst python experiments/context-search/run.py run

It counts nothing: the numbers come from score.py beside rule.md.
"""

from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

import arms
from common import DATA, EVIDENCE, HERE, ROOT, load, passages, sha256

sys.path.insert(0, str(EVIDENCE))

from score import KINDS, counts

SCHEMA, SHEET = "context-search-answers/1", "suchfragen-93e80f33641a"
TEXTS_SHA256 = "1a604b0a90d3675f7d06007df67e387cdc2e48ae7caa94c81307927c2149bfed"
RULE, EXPORT, RANKINGS = EVIDENCE / "rule.md", EVIDENCE / "export.json", EVIDENCE / "rankings.json"
BEGIN, END = "<!-- frozen files -->\n```text\n", "```\n<!-- /frozen files -->"
GITHUB = re.compile(r"(https://|ssh://git@|git@)github\.com[:/]")
FROZEN = (  # what decides a number; every file of lines that exists is added
    *(DATA / name for name in ("passages.json", "texts.json", "places.json", "headings.json", "choice.json")),
    *(DATA / name for name in ("line-instruction.txt", "published-instruction.txt")),
    *(HERE / name for name in ("common.py", "arms.py", "lines.py", "run.py", "wilcoxon.py")),
    EVIDENCE / "score.py",
    ROOT / "tools/commentary_rag/retrieval.py",
    ROOT / "tools/commentary_rag/run_eval.py",
    ROOT / "services/ingestion/src/tarifhub_ingest/embeddings/embedder.py",
)


# --- the export ------------------------------------------------------------------------------------------


def check_export(raw: bytes, texts: Path = DATA / "texts.json", places: Path = DATA / "places.json") -> dict:
    """Erhan's sheet, or a refusal that says in plain words what does not fit."""
    try:
        return _checked(json.loads(raw), texts, places)
    except ValueError as error:
        raise SystemExit("refused: this is not whole JSON, copy the sheet again") from error
    except (KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"refused: the sheet lacks a field or holds another kind of value: {error}") from error


def _checked(sheet: dict, texts: Path, places: Path) -> dict:
    if not isinstance(sheet, dict) or sheet.get("schema") != SCHEMA:
        raise SystemExit(f"refused: the schema is not {SCHEMA}")
    if sheet.get("sheet") != SHEET:
        raise SystemExit(f"refused: this is another sheet than {SHEET}")
    if sheet.get("texts_sha256") != TEXTS_SHA256 or sha256(texts) != TEXTS_SHA256:
        raise SystemExit("refused: the sheet was made on other texts (SHA-256 differs)")
    known, tasks = load(places), sheet["tasks"]
    for qid, task in tasks.items():
        if task["art"] not in KINDS:
            raise SystemExit(f"refused: {qid} has an unknown kind")
        if len(task["auswahl"]) > 2:
            raise SystemExit(f"refused: {qid} has more than two selections")
        for sentence in (s for chosen in task["auswahl"] for s in chosen):
            if sentence not in known:
                raise SystemExit(f"refused: {qid} names an unknown sentence: {sentence}")
    ticks = [s for t in tasks.values() for chosen in t["auswahl"] for s in chosen]
    wording = [t["frage"] or "" for t in tasks.values()]
    held = {
        "fertig": sum(bool(t["fertig"]) for t in tasks.values()),
        "gestrichen": sum(bool(t["gestrichen"]) for t in tasks.values()),
        "kreuze": len(ticks),
        "zeichen": sum(len(w.encode("utf-16-le")) // 2 for w in wording),  # as the sheet's JavaScript counts
    }
    wrong = [name for name, number in held.items() if sheet["kontrolle"][name] != number]
    if sheet["kontrolle"]["fragen"] not in (len(tasks), sum(bool(w.strip()) for w in wording)):  # with or without empty tasks
        wrong.insert(0, "fragen")
    if wrong:
        raise SystemExit(f"refused: the sheet's own check does not fit ({', '.join(wrong)}), copy it again")
    return sheet


def counted(sheet: dict) -> dict[str, int]:
    """How many questions of each kind count."""
    found = Counter(t["art"] for t in sheet["tasks"].values() if counts(t))
    return {kind: found[kind] for kind in KINDS}


# --- the freeze ------------------------------------------------------------------------------------------


def frozen_files() -> list[Path]:
    return [*FROZEN, *sorted(DATA.glob("lines-*.json"))]


def freeze(rule: Path = RULE, files: list[Path] | None = None, root: Path = ROOT) -> None:
    """Writes the SHA-256 of every frozen file into rule.md."""
    before, rest = rule.read_text(encoding="utf-8").split(BEGIN)
    after = rest.split(END, 1)[1]
    rows = "".join(f"{sha256(f)}  {f.relative_to(root)}\n" for f in files or frozen_files())
    rule.write_text(before + BEGIN + rows + END + after, encoding="utf-8")


def git(root: Path, *words: str, check: bool = True) -> str:
    return subprocess.run(["git", *words], cwd=root, capture_output=True, text=True, check=check).stdout.strip()


def check_freeze(root: Path = ROOT, rule: Path = RULE, export: Path = EXPORT, rankings: Path = RANKINGS, files: list[Path] | None = None) -> str:
    """The freeze commit, if nothing that decides a number changed since and the questions came after it."""
    if rankings.exists():
        raise SystemExit("refused: a run is stored already, no run is repeated")
    if git(root, "status", "--porcelain"):
        raise SystemExit("refused: the working tree is not clean, commit first")
    listed = dict(reversed(row) for row in re.findall(r"^([0-9a-f]{64})  (.+)$", rule.read_text(encoding="utf-8"), re.MULTILINE))
    held = {str(f.relative_to(root)): sha256(f) if f.exists() else "gone" for f in files or frozen_files()}
    changed = sorted(name for name in listed.keys() | held.keys() if listed.get(name) != held.get(name))
    if changed:
        raise SystemExit(f"refused: not as rule.md froze it: {', '.join(changed)}")
    commit = git(root, "log", "-1", "--format=%H", "--", str(rule.relative_to(root)))
    if git(root, "log", "--full-history", "--format=%h", commit, "--", str(export.relative_to(root))):  # ever, also if taken out again
        raise SystemExit("refused: rule.md was changed after the questions were in")
    if not GITHUB.match(git(root, "ls-remote", "--get-url", "origin")):  # the address git really asks
        raise SystemExit("refused: origin is not GitHub")
    heads = [row.split()[0] for row in git(root, "ls-remote", "--heads", "origin", check=False).splitlines()]
    if not any(subprocess.run(["git", "merge-base", "--is-ancestor", commit, h], cwd=root, capture_output=True, check=False).returncode == 0 for h in heads):
        raise SystemExit(f"refused: the freeze commit {commit[:8]} is not on GitHub")
    return commit


# --- the run ---------------------------------------------------------------------------------------------


def run() -> None:
    """Every counted question in every arm, once."""
    commit = check_freeze()
    raw = EXPORT.read_bytes()
    tasks = {qid: t for qid, t in check_export(raw)["tasks"].items() if counts(t)}
    if not tasks:
        raise SystemExit("refused: no question of the sheet counts, there is nothing to run")
    bench, frozen = arms.Bench(), load(DATA / "choice.json")["environment"]
    if any(bench.environment[part] != frozen[part] for part in ("packages", "model")):
        raise SystemExit("refused: other library versions or another device than when K was chosen")
    started = datetime.now().astimezone().isoformat(timespec="seconds")
    ids = [p["id"] for p in passages()]
    number = {pid: n for n, pid in enumerate(ids)}
    rows = [
        {"question": qid, "arm": arm, "ranking": [number[pid] for pid in bench.rank(arm, task["frage"].strip())]}
        for arm in arms.present()
        for qid, task in tasks.items()
    ]
    body = {
        "schema": "context-search-rankings/1",
        "started": started,
        "ended": datetime.now().astimezone().isoformat(timespec="seconds"),
        "freeze_commit": commit,
        "inputs_sha256": {"export": hashlib.sha256(raw).hexdigest(), "places": sha256(DATA / "places.json"), "rule": sha256(RULE)},
        "environment": bench.environment,
        "arms": {arm: arms.ARMS[arm] for arm in arms.present()},
        "passages": ids,
        "rows": rows,
    }
    if EXPORT.read_bytes() != raw or git(ROOT, "status", "--porcelain"):
        raise SystemExit("refused: the export or another file changed during the run, nothing is stored")
    lines = json.dumps({k: v for k, v in body.items() if k != "rows"}, ensure_ascii=False, indent=1).removesuffix("\n}")
    stored = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows)  # one ranking per line
    RANKINGS.write_text(f'{lines},\n "rows": [\n{stored}\n ]\n}}\n', encoding="utf-8")
    print(len(tasks), "questions,", len(arms.present()), "arms, stored in", RANKINGS.relative_to(ROOT))


if __name__ == "__main__":
    match sys.argv[1:]:
        case ["check", name]:
            print("the sheet is whole; questions that count:", counted(check_export(Path(name).read_bytes())))
        case ["freeze"]:
            freeze()
        case ["run"]:
            run()
        case _:
            raise SystemExit(__doc__)
