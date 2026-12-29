"""The measuring run: it refuses unless everything is as rule.md froze it, ranks once, and stores every ranking.

    scripts/analyst python experiments/context-search/run.py check <export.json>    is it the sheet, whole and readable?
    scripts/analyst python experiments/context-search/run.py freeze                 write the hashes into rule.md
    python3 .scratch/60/allein.py scripts/analyst python experiments/context-search/run.py run

Every frozen file is read once. The hashes are those of the bytes that were read, and the run computes from these bytes only:
its data and its Python modules come from memory, not from the disk and not from a stored .pyc. What a library has to load
from the disk itself, the files of e5, is compared directly before it is loaded. Before anything is stored, all of it is
compared once more. That is why nothing but the standard library is imported at the top. One thing stays: Python has read
this file before it can check anything, so its own hash is taken right after the start.

It counts nothing: the numbers come from score.py beside rule.md.
"""

from __future__ import annotations

import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE, EVIDENCE = "experiments/context-search", "docs/evidence/2026-12-29-context-search"
RULE, EXPORT, RANKINGS = f"{EVIDENCE}/rule.md", f"{EVIDENCE}/export.json", f"{EVIDENCE}/rankings.json"
FROZEN = (  # what decides a number; every file of lines that exists is added, and the files of e5 as «e5/<name>»
    *(f"{HERE}/data/{name}" for name in ("passages.json", "texts.json", "places.json", "headings.json", "choice.json")),
    *(f"{HERE}/data/{name}" for name in ("line-instruction.txt", "published-instruction.txt")),
    *(f"{HERE}/{name}" for name in ("common.py", "arms.py", "lines.py", "run.py", "wilcoxon.py")),
    f"{EVIDENCE}/score.py",
    "tools/commentary_rag/retrieval.py",
    "tools/commentary_rag/run_eval.py",
    "services/ingestion/src/tarifhub_ingest/embeddings/embedder.py",
)
BEGIN, END = "<!-- frozen files -->\n```text\n", "```\n<!-- /frozen files -->"
REPOSITORY = "erhanuenlue/tarifhub"
ADDRESSES = {f"{host}{REPOSITORY}{end}" for host in ("https://github.com/", "git@github.com:", "ssh://git@github.com/") for end in ("", ".git")}
SCHEMA, SHEET = "context-search-answers/1", "suchfragen-93e80f33641a"
TEXTS_SHA256 = "1a604b0a90d3675f7d06007df67e387cdc2e48ae7caa94c81307927c2149bfed"


# --- the frozen files --------------------------------------------------------------------------------------


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def listed(rule: bytes) -> dict[str, str]:
    """What rule.md froze: name to SHA-256."""
    return {name: digest for digest, name in re.findall(r"^([0-9a-f]{64})  (.+)$", rule.decode(), re.MULTILINE)}


def read_once(*others: str, as_listed: bool = True) -> dict[str, bytes]:
    """rule.md, every frozen file and the others, each read once. A missing one is named before anything is loaded."""
    held, missing = {}, []

    def read(names) -> None:
        for name in dict.fromkeys(names):
            try:
                held[name] = (ROOT / name).read_bytes()
            except FileNotFoundError:
                missing.append(name)

    read([RULE])
    in_rule = [n for n in listed(held.get(RULE, b"")) if not n.startswith("e5/")] if as_listed else []
    read([*FROZEN, *(str(f.relative_to(ROOT)) for f in sorted((ROOT / HERE / "data").glob("lines-*.json"))), *in_rule, *others])
    if missing:
        raise SystemExit(f"refused: missing, and nothing works without it: {', '.join(missing)}")
    return held


def e5_files() -> dict[str, str]:
    """The SHA-256 of every file of e5 at the frozen revision, in the one cache that is then loaded from."""
    from common import EMBEDDER, EMBEDDER_REVISION  # noqa: PLC0415 - after the check

    home = Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface")
    cache = Path(os.environ.get("HF_HUB_CACHE") or home / "hub")
    os.environ["HF_HUB_CACHE"] = str(cache)
    for name in ("SENTENCE_TRANSFORMERS_HOME", "TRANSFORMERS_CACHE", "HUGGINGFACE_HUB_CACHE"):
        os.environ.pop(name, None)  # older names that could lead the library to another folder
    folder, found = cache / f"models--{EMBEDDER.replace('/', '--')}/snapshots/{EMBEDDER_REVISION}", {}
    for file in sorted(f for f in folder.rglob("*") if f.is_file()):
        with file.open("rb") as data:
            found[f"e5/{file.relative_to(folder)}"] = hashlib.file_digest(data, "sha256").hexdigest()
    return found


def refuse_other(wanted: dict[str, str], found: dict[str, str]) -> None:
    """Stops with the names whose hash is not the frozen one, also if one side does not know the name."""
    if other := sorted(name for name in wanted.keys() | found.keys() if wanted.get(name) != found.get(name)):
        raise SystemExit(f"refused: not as rule.md froze it: {', '.join(other)}")


def module_name(file: str) -> str:
    """The name under which Python imports a frozen file; only the product's embedder lies in a package."""
    package = "services/ingestion/src/"
    return file.removeprefix(package).removesuffix(".py").replace("/", ".") if file.startswith(package) else Path(file).stem


class Checked(importlib.machinery.SourceFileLoader):
    """Runs a module from the bytes that were checked."""

    held: dict[Path, bytes] = {}
    files: dict[str, Path] = {}  # name of a frozen module: its file

    def get_code(self, fullname):
        """Compiled anew: a stored .pyc could hold something else."""
        return compile(self.held[Path(self.path)], self.path, "exec", dont_inherit=True)

    @classmethod
    def find_spec(cls, name, path=None, target=None):
        """Python asks here first and gets a frozen module without a look at the disk; any other it finds in its usual way."""
        if name not in cls.files:
            return None
        return importlib.util.spec_from_file_location(name, cls.files[name], loader=cls(name, str(cls.files[name])))


def compute_only_from(held: dict[str, bytes]) -> None:
    """From here on the frozen modules and their data come from these bytes."""
    Checked.held = {ROOT / name: data for name, data in held.items()}
    Checked.files = {module_name(name): ROOT / name for name in held if name.endswith(".py")}
    sys.meta_path.insert(0, Checked)
    sys.path[:0] = [str(ROOT / EVIDENCE), str(ROOT / HERE)]
    import common  # noqa: PLC0415

    common.HELD.update({ROOT / name: data for name, data in held.items()})


def refuse_loaded_from_disk() -> None:
    """No frozen module may have come from anywhere else than the checked bytes."""
    for name, module in list(sys.modules.items()):
        file = getattr(module, "__file__", None)
        if file and Path(file).resolve() in Checked.held and Path(file).resolve() != Path(__file__).resolve():
            if not isinstance(getattr(module.__spec__, "loader", None), Checked):
                raise SystemExit(f"refused: {name} was loaded before it was checked")


def freeze() -> None:
    """Writes the SHA-256 of every frozen file into rule.md."""
    held = read_once(as_listed=False)
    sys.path.insert(0, str(ROOT / HERE))
    before, rest = held.pop(RULE).decode().split(BEGIN)
    found = {name: sha256(data) for name, data in held.items()} | e5_files()
    rows = "".join(f"{digest}  {name}\n" for name, digest in found.items())
    (ROOT / RULE).write_text(before + BEGIN + rows + END + rest.split(END, 1)[1], encoding="utf-8")


# --- the freeze commit -------------------------------------------------------------------------------------


def git(*words: str, check: bool = True) -> str:
    return subprocess.run(["git", *words], cwd=ROOT, capture_output=True, text=True, check=check).stdout.strip()


def state() -> tuple[str, str]:
    """The commit that is checked out, and what differs from it."""
    return git("rev-parse", "HEAD"), git("status", "--porcelain", "--untracked-files=all")


def addresses() -> list[str]:
    """Where git really reads from and writes to: origin after its rules insteadOf and pushInsteadOf."""
    calls = [["git", "remote", "get-url", *way, "--all", "origin"] for way in ([], ["--push"])]
    said = [subprocess.run(call, cwd=ROOT, capture_output=True, text=True, check=False).stdout for call in calls]
    return [url for urls in said for url in urls.removesuffix("\n").split("\n")]  # as they are: a blank belongs to an address


def refuse_unless_on_github(commit: str) -> None:
    """The commit is in this repository on github.com, by its API, and on one of its branches."""
    if not set(addresses()) <= ADDRESSES:
        raise SystemExit(f"refused: origin is not github.com/{REPOSITORY} once git has resolved its rules")
    call = ["gh", "api", "--hostname", "github.com", f"repos/{REPOSITORY}/git/commits/{commit}", "--jq", ".sha"]
    try:
        said = subprocess.run(call, capture_output=True, text=True, timeout=60, check=False)
        found, problem = said.stdout.strip() == commit and said.returncode == 0, " ".join(said.stderr.split()) or "no commit in the answer"
    except FileNotFoundError:
        found, problem = False, "gh is not installed"
    except subprocess.TimeoutExpired:
        found, problem = False, "no answer within a minute"
    if "HTTP 404" in problem or "HTTP 422" in problem:
        raise SystemExit(f"refused: the freeze commit {commit[:8]} is not in {REPOSITORY} on GitHub")
    if not found:
        raise SystemExit(f"refused: the GitHub API could not be asked for the freeze commit: {problem}")
    heads = [row.split()[0] for row in git("ls-remote", "--heads", "origin", check=False).splitlines()]
    if not any(subprocess.run(["git", "merge-base", "--is-ancestor", commit, h], cwd=ROOT, capture_output=True, check=False).returncode == 0 for h in heads):
        raise SystemExit(f"refused: the freeze commit {commit[:8]} is on no branch on GitHub")


def freeze_commit(rule: bytes) -> str:
    """The commit that froze this rule.md, if the questions came after it and GitHub has it."""
    commit = git("log", "-1", "--format=%H", "--", RULE)
    if subprocess.run(["git", "show", f"{commit}:{RULE}"], cwd=ROOT, capture_output=True, check=False).stdout != rule:
        raise SystemExit("refused: rule.md is not the one of the freeze commit")
    if git("log", "--full-history", "--format=%h", commit, "--", EXPORT):  # ever, also if taken out again
        raise SystemExit("refused: rule.md was changed after the questions were in")
    refuse_unless_on_github(commit)
    return commit


# --- the export --------------------------------------------------------------------------------------------


def check_export(raw: bytes) -> dict:
    """Erhan's sheet, or a refusal that says in plain words what does not fit."""
    try:
        return _checked(json.loads(raw))
    except ValueError as error:
        raise SystemExit("refused: this is not whole JSON, copy the sheet again") from error
    except (KeyError, TypeError, AttributeError) as error:
        raise SystemExit(f"refused: the sheet lacks a field or holds another kind of value: {error}") from error


def _checked(sheet: dict) -> dict:
    from common import DATA, load, read  # noqa: PLC0415 - after the check
    from score import KINDS  # noqa: PLC0415

    if not isinstance(sheet, dict) or sheet.get("schema") != SCHEMA:
        raise SystemExit(f"refused: the schema is not {SCHEMA}")
    if sheet.get("sheet") != SHEET:
        raise SystemExit(f"refused: this is another sheet than {SHEET}")
    if sheet.get("texts_sha256") != TEXTS_SHA256 or sha256(read(DATA / "texts.json")) != TEXTS_SHA256:
        raise SystemExit("refused: the sheet was made on other texts (SHA-256 differs)")
    known, tasks = load(DATA / "places.json"), sheet["tasks"]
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
    from score import KINDS, counts  # noqa: PLC0415

    found = Counter(t["art"] for t in sheet["tasks"].values() if counts(t))
    return {kind: found[kind] for kind in KINDS}


# --- the run -----------------------------------------------------------------------------------------------


def run() -> None:
    """Every counted question in every arm, once."""
    if (ROOT / RANKINGS).exists():
        raise SystemExit("refused: a run is stored already, no run is repeated")
    commit_and_tree = state()
    held = read_once(EXPORT)  # first of all it names what is missing
    if commit_and_tree[1]:
        raise SystemExit("refused: the working tree is not clean, commit first")
    wanted, inputs = listed(held[RULE]), {name: sha256(data) for name, data in held.items()}
    refuse_other({n: h for n, h in wanted.items() if not n.startswith("e5/")}, {n: h for n, h in inputs.items() if n not in (RULE, EXPORT)})
    commit = freeze_commit(held[RULE])
    compute_only_from(held)
    from common import DATA, load, passages  # noqa: PLC0415
    from score import counts  # noqa: PLC0415

    tasks = {qid: t for qid, t in check_export(held[EXPORT])["tasks"].items() if counts(t)}
    if not tasks:
        raise SystemExit("refused: no question of the sheet counts, there is nothing to run")
    import arms  # noqa: PLC0415

    e5 = e5_files()
    refuse_other({n: h for n, h in wanted.items() if n.startswith("e5/")}, e5)  # directly before it is loaded
    bench, chosen_on = arms.Bench(), load(DATA / "choice.json")["environment"]
    if any(bench.environment[part] != chosen_on[part] for part in ("packages", "model")):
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
        "inputs_sha256": {"export": inputs[EXPORT], "places": inputs[f"{HERE}/data/places.json"], "rule": inputs[RULE]},
        "environment": bench.environment,
        "arms": {arm: arms.ARMS[arm] for arm in arms.present()},
        "passages": ids,
        "rows": rows,
    }
    lines = json.dumps({k: v for k, v in body.items() if k != "rows"}, ensure_ascii=False, indent=1).removesuffix("\n}")
    stored = ",\n".join("  " + json.dumps(row, ensure_ascii=False) for row in rows)  # one ranking per line
    refuse_loaded_from_disk()
    refuse_changed(held, e5, commit_and_tree)
    (ROOT / RANKINGS).write_text(f'{lines},\n "rows": [\n{stored}\n ]\n}}\n', encoding="utf-8")
    print(len(tasks), "questions,", len(arms.present()), "arms, stored in", RANKINGS)


def refuse_changed(held: dict[str, bytes], e5: dict[str, str], commit_and_tree: tuple[str, str]) -> None:
    """Everything as it was at the start: every file, those of e5, the commit and the tree. Otherwise nothing is stored."""
    changed = [name for name, data in held.items() if not (ROOT / name).is_file() or (ROOT / name).read_bytes() != data]
    now = e5_files()
    changed += sorted(name for name in now.keys() | e5.keys() if now.get(name) != e5.get(name))
    head, tree = state()
    changed += ["HEAD"] * (head != commit_and_tree[0]) + ["the working tree"] * (tree != commit_and_tree[1])
    if changed:
        raise SystemExit(f"refused: changed during the run, nothing is stored: {', '.join(changed)}")


def main(words: list[str]) -> None:
    os.environ.pop("TARIFHUB_ANTHROPIC_KEY", None)  # no step here asks a model
    match words:
        case ["check", name]:
            compute_only_from(read_once())
            print("the sheet is whole; questions that count:", counted(check_export(Path(name).read_bytes())))
        case ["freeze"]:
            freeze()
        case ["run"]:
            run()
        case _:
            raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
