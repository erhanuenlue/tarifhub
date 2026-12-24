"""The measurement from the freeze to the blank sheet, stage by stage; started again it goes on where it stopped.

    caffeinate -i python measure.py mac            # what else runs, before the first counted run
    caffeinate -i python measure.py run            # main's answers, R4's import, NEW, OLD
    caffeinate -i python measure.py run --go-on    # after a stop of the provider, once Erhan has answered
    python measure.py sheet                        # offline: export, limits, sheet, key, hashes

A counted run is refused unless the freeze is committed and pushed and nothing it pins has changed. Printed is
which run is kept, never how it ended. Exit 3: the provider refuses every paid call; its code is printed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import UTC, datetime
from functools import partial
from pathlib import Path

import httpx

import evaluate
import export
import freeze
import memory
import page_runs
import runs as harness
import servers
import sheet
from design import ARMS, COMPARISON, DATES, FOLDER, ROOT, SCRATCH, r1, r2, r3

RAW = SCRATCH / "results"
KEEP = Path.home() / "Documents/Tarif/local-model-switch-runs-2026-12"  # outside the repository
MOST_USD = 60.0  # of V0's calls: a safeguard against a loop, far above what the plan needs
POSITIONS = {"pair-a": ["4700.00", "1368.00"], "pair-b": ["1012.00", "1745.00"]}


def _save(name: str, value: object) -> None:
    RAW.mkdir(parents=True, exist_ok=True)
    harness._write(RAW / name, value)


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


# --- what else runs ------------------------------------------------------------------------------------------


def programs(said: str) -> list[dict]:
    """Resident megabytes per program, its helpers with it, from ``ps -axo rss=,comm=``."""
    found: dict[str, int] = {}
    for line in said.splitlines():
        size, _, command = line.strip().partition(" ")
        parts = [p for p in command.split("/") if p.endswith(".app")]
        name = parts[0].removesuffix(".app") if parts else command.strip().rpartition("/")[2]
        found[name] = found.get(name, 0) + int(size)
    return [{"name": n, "mb": kb // 1024} for n, kb in sorted(found.items(), key=lambda x: -x[1])]


def mac() -> dict:
    """Swap used and the five largest programs by resident memory, names only."""
    said = subprocess.run(["ps", "-axo", "rss=,comm="], check=True, capture_output=True, text=True).stdout
    return {"at": _now(), "swap_mb": memory.sample()["swap_mb"], "programs": programs(said)[:5]}


# --- the stages ------------------------------------------------------------------------------------------------


def answers_of_main() -> None:
    """The six evidence answers as origin/main builds them, from its own checkout on the same stores."""
    if (RAW / "answers-of-main.json").exists():
        return
    source, folder = SCRATCH / "main", servers.arm_folder("main")
    commit = subprocess.run(["git", "rev-parse", "origin/main"], cwd=ROOT, check=True, capture_output=True, text=True).stdout.strip()
    if not source.exists():
        source.mkdir(parents=True)
        packed = subprocess.run(["git", "archive", commit], cwd=ROOT, check=True, capture_output=True).stdout
        subprocess.run(["tar", "-x", "-C", str(source)], input=packed, check=True)
        shutil.copytree(ROOT / "data/raw", source / "data/raw")
    env = servers.api_env("new", folder) | {"PYTHONPATH": str(source / "tools/commentary_rag")}
    env.pop("OPENAI_API_KEY", None)
    command = [str(Path(sys.executable).with_name("uvicorn")), "analyst_api:app", "--host", "127.0.0.1", "--port", str(servers.API), "--no-access-log"]
    answers = {}
    with servers._running(command, env, source, folder / "api.log", f"http://127.0.0.1:{servers.API}/api/v1/health"):
        for q in page_questions():
            answers[q] = evidence_answer(q)
    _save("answers-of-main.json", {"commit": commit, "at": _now(), "answers": answers})


def page_questions() -> list[str]:
    """The six questions of the product page."""
    return list(dict.fromkeys(c["selection"] for c in r3("new")))


def evidence_answer(selection: str) -> dict:
    """Revision 2 of one evidence answer, asked at the API."""
    base = f"http://127.0.0.1:{servers.API}/api/v1/evidence-answers"
    status, first = servers.post(base, {"comparison": COMPARISON, "positions": POSITIONS.get(selection, [selection])})
    again, second = servers.post(f"{base}/{(first or {}).get('answer_id')}/search", None)
    if (status, again) != (200, 200):
        raise SystemExit(f"{selection}: http {status}, {again}")
    return second


def fresh_import() -> None:
    """R4: the July edition imported into a fresh store by the section reader's model, then at once the agent
    of the new model, so that both models have been loaded."""
    if (RAW / "fresh-import.json").exists():
        return
    folder = SCRATCH / "arms/fresh"
    if folder.exists():  # a part of an earlier attempt: the store has to be fresh
        folder.rename(SCRATCH / f"arms/fresh-stopped-{int(time.time())}")
    for name in ("runs", "books", "cache"):
        (folder / name).mkdir(parents=True)
    shutil.copyfile(ROOT / ".scratch/inst/al.db", folder / "al.db")
    env = servers.api_env("new", folder)
    env.pop("OPENAI_API_KEY", None)  # nothing here asks a judge
    base = f"http://127.0.0.1:{servers.API}/api/v1"
    with servers.api(env, folder), servers.page(), memory.watched("r4", RAW / "memory.jsonl"):
        started = time.monotonic()
        status, job = servers.post(f"{base}/imports", {"edition": DATES[1]})
        while status == 202 and (job := servers.get(f"{base}/imports/latest"))["status"] == "running":
            time.sleep(2)
        seconds = round(time.monotonic() - started, 1)
        after_import = servers.ollama_ps()
        answer = evidence_answer("4700.00")
        asked, agent = servers.post(f"{base}/evidence-answers/{answer['answer_id']}/agent", None)
        after_agent = servers.ollama_ps()
    sent = [n for n in page_runs.lines(folder / "api.jsonl") if n["kind"] == "ollama"]
    readers = sorted({f"ollama/{n['model']}" for n in sent if n["caller"] == "section reader"})
    if status != 202 or job["status"] != "done" or asked != 200:
        _save(f"fresh-import-failed-{int(time.time())}.json", {"status": status, "job": job, "asked": asked})
        raise SystemExit("the fresh import did not end; its facts are kept")
    _save("fresh-import.json", {
        "at": _now(), "settings": servers.settings(env), "comparison": job["report"]["comparison_key"], "seconds": seconds,
        "reader": readers[0] if len(readers) == 1 else readers, "ollama_ps_after_import": after_import,
        "ollama_ps": after_agent, "agent": {k: v for k, v in agent.items() if k != "answer"}, "answer": answer, "sent": sent,
    })  # fmt: skip


def comparison_runs(arm: str, stage: str) -> None:
    """R1 or R2 of one arm; for a seeded run of R2 the API is started anew with its temperature and seed."""
    cells = {"r1": r1, "r2": r2}[stage](arm)
    if not any(harness.is_open(harness.tries(RAW, c)) for c in cells):
        return
    folder, model = servers.arm_folder(arm), ARMS[arm]["model"]
    with servers.page(), memory.watched(f"{arm}-{stage}", RAW / "memory.jsonl"), httpx.Client() as client:
        for seed in dict.fromkeys(c["seed"] for c in cells):
            of = [c for c in cells if c["seed"] == seed]
            if not any(harness.is_open(harness.tries(RAW, c)) for c in of):
                continue
            env = servers.api_env(arm, folder, seed=seed)
            _noted(arm, stage, seed, env)
            with servers.api(env, folder) as base:
                ask = partial(harness.asked, base=base, runs=folder / "runs", model=model, post=servers.post, ps=servers.ollama_ps)
                harness.go(of, partial(_within, ask), folder=RAW, probe=partial(harness.probe, os.environ.get("OPENAI_API_KEY"), client))


def _within(ask, cell: dict) -> dict:
    """One run, unless the paid calls have already cost what no plan needs."""
    if spent() > MOST_USD:
        raise SystemExit(f"V0's calls passed USD {MOST_USD:.0f}: stopped")
    return ask(cell)


def spent() -> float:
    """The calculated cost of V0's calls so far."""
    total = 0.0
    for file in RAW.glob("*-r?-*.try?.json"):
        record = json.loads(file.read_text(encoding="utf-8")).get("record") or {}
        source = (record.get("verification") or {}).get("source_check") or {}
        total += sum(j["cost_usd"] for j in source.get("judges") or [])
    return total


def page_stage(arm: str) -> None:
    """R3 of one arm: the journeys through the console, last the one with «Modell ordnet»."""
    cells = r3(arm)
    if not any(harness.is_open(harness.tries(RAW, c)) for c in cells):
        return
    folder = servers.arm_folder(arm)
    env = servers.api_env(arm, folder)
    _noted(arm, "r3", None, env)
    with servers.api(env, folder), servers.page() as base, memory.watched(f"{arm}-r3", RAW / "memory.jsonl"):
        ask = partial(page_runs.journey, base=base, api_log=folder / "api.jsonl", out=SCRATCH / "views", model=ARMS[arm]["model"])
        harness.go(cells, ask, folder=RAW, probe=lambda: {"status": None, "code": None})


def _noted(arm: str, stage: str, seed: int | None, env: dict) -> None:
    line = {"at": _now(), "arm": arm, "stage": stage, "seed": seed, "settings": servers.settings(env), "commit": freeze.commit()}
    with (RAW / "stages.jsonl").open("a", encoding="utf-8") as log:
        print(json.dumps(line), file=log)


def run() -> None:
    """Every stage in the plan's order."""
    answers_of_main()
    fresh_import()
    for arm in ARMS:
        for stage in ("r1", "r2"):
            comparison_runs(arm, stage)
        page_stage(arm)


# --- the sheet ----------------------------------------------------------------------------------------------------


def passages_of(arm: str) -> dict[str, dict]:
    """Every passage a run of R1 of the arm was given, as the model read it."""
    out: dict[str, dict] = {}
    for cell in r1(arm):
        for t in harness.tries(RAW, cell):
            for p in (t["record"] or {}).get("passages") or []:
                if out.setdefault(p["passage_id"], p)["text"] != p["text"]:
                    raise SystemExit("a passage has two wordings")
    return out


def envelopes(cited: list[str]) -> dict[str, str]:
    """The cited passages as every judge reads them, from the index of the prepared comparison."""
    folder = servers.arm_folder("new")
    os.environ |= {k: v for k, v in servers.api_env("new", folder).items() if k.startswith(("TARIFHUB_", "HF_"))}
    import generation  # noqa: PLC0415 - the store's environment comes first
    import judge_questions  # noqa: PLC0415

    held = judge_questions.records()
    return {pid: generation._passage(held[pid]) for pid in sorted(set(cited))}


def build_sheet() -> None:
    """Export, limits, the arm that stays, its sheet and key, the check, the copies and the hashes. The
    sheet's two files and the hashes go into the repository; everything else stays outside until later."""
    freeze.check()
    out = SCRATCH / "publish"
    if out.exists():
        shutil.rmtree(out)
    files = export.build(RAW)
    for name, value in files.items():
        export.write(name, value, out)
    found = evaluate.limits(files)
    export.write("limits.json", found, out)
    runs = evaluate.as_sheet_runs(files["runs-comparison.json"], found["arm"])
    chosen = sheet.eligible(runs)
    drawn = sheet.draw(chosen["groups"])
    passages = passages_of(found["arm"])
    made = sheet.as_json(drawn, passages)
    markdown = sheet.as_markdown(made)
    export.write("envelopes.json", envelopes([p for r in drawn for p in r["citations"]]), out)
    key = {
        "arm": found["arm"],
        "eligible": {str(g): len(rows) for g, rows in chosen["groups"].items()},
        "places": chosen["places"],
        "left_out": chosen["left_out"],
        "rows": drawn,
    }
    export.write("key.json", key, out)
    if wrong := sheet.problems(made, markdown, drawn, runs):
        raise SystemExit("\n".join(wrong))
    export.write("blind-sheet.json", made)
    (FOLDER / "blind-sheet.md").write_text(markdown, encoding="utf-8")
    here = [FOLDER / "blind-sheet.json", FOLDER / "blind-sheet.md", *sorted(out.iterdir())]
    digests = {f.name: hashlib.sha256(f.read_bytes()).hexdigest() for f in here}
    export.write("hashes.json", {"sha256": digests})
    KEEP.mkdir(parents=True, exist_ok=True)
    for source, name in ((out, "publish"), (RAW, "raw")):
        shutil.copytree(source, KEEP / name, dirs_exist_ok=True)
    shutil.copytree(SCRATCH / "arms", KEEP / "arms", dirs_exist_ok=True, ignore=shutil.ignore_patterns("*.db*", "cache"))
    for name in ("blind-sheet.json", "blind-sheet.md", "hashes.json"):
        shutil.copyfile(FOLDER / name, KEEP / name)
    parts = [r["part"] for r in made["rows"]]
    print(f"part 1: {parts.count(1)} rows, part 2: {parts.count(2)} rows, blind-sheet.json {digests['blind-sheet.json']}")


def main() -> int:
    """See the module's head."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("mac", "run", "sheet"))
    parser.add_argument("--go-on", action="store_true")
    args = parser.parse_args()
    if args.command == "mac":
        found = mac()
        _save("mac.json", found)
        print(json.dumps(found, ensure_ascii=False))
        return 0
    if args.command == "sheet":
        build_sheet()
        return 0
    freeze.check()
    stopped = RAW / "stopped-by-the-provider"
    if stopped.exists():
        if not args.go_on:
            print(f"stopped: {stopped.read_text(encoding='utf-8').strip()}")
            return 3
        stopped.unlink()
    try:
        run()
    except harness.Halt as halt:
        stopped.write_text(f"{halt.args[0]}\n", encoding="utf-8")
        print(f"stopped: {halt.args[0]}")
        return 3
    print("every planned run is kept")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
