"""Rebuild the Z3 probe records (``finetune-probe/derived/records.json``) from public BAG documents.

The probe of 1 December 2026 cut its records with four scripts, vendored next to this file:
``workbook_diff.py`` (what changed between consecutive full lists), ``probe_sheets.py`` (the
position sheets of the amendment documents), ``commentary_mentions.py`` (each commentary
sentence that names a position code, labelled from the diff) and ``count_records.py`` (the
amendment gate and the table-of-contents gate; writes ``records.json``). This module checks
every input against its pin in ``inputs.json``, copies the inputs into the layout the scripts
expect (``<out>/raw/<edition>/<name>``) and runs the four scripts in the probe's order, each
in its own interpreter, from ``<out>``. It prints file names and SHA-256 values only.

The records hold every commentary sentence, the test editions' included, so the output folder
must lie outside every git work tree, and no step's output is printed: each script's own output
goes to ``<out>/logs/``.

    python3 build_records.py fetch --raw <dir>             # download the 53 documents, check bytes
    python3 build_records.py build --raw <dir> [--raw <dir> ...] --out <dir outside the repository>

Run it with an interpreter that has ``openpyxl`` (the ingestion environment) and with poppler's
``pdftotext`` on ``PATH``.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
PLAN = HERE / "inputs.json"
# The git-ignored folder of local run material, held-out derivatives included: never an input.
LOCAL = HERE.parent / "local"
_LOCAL_ROOTS = (os.path.abspath(LOCAL), os.path.join(os.path.realpath(LOCAL.parent), LOCAL.name))
GROUPS = ("full_lists", "amendments", "commentaries")
SEALED_YEAR = 2027  # documents effective from 1 January 2027 are never read here
RECORDS_SHA256 = "f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df"
# What each step wrote in the probe (finetune-probe/derived/, 1 December 2026), so that a build
# that does not give RECORDS_SHA256 shows the first step whose bytes differ.
PROBE_SHA256 = {
    "workbook-diff.json": "a172cec7c2c8ec88458a3d0a4b3815270073ba7b890fbecf247673e432eebe18",
    "amendment-sheets.json": "be1ad2a5f27908aa05cfbafcca82792ee60f3066cf388a855904e6524f5195fe",
    "commentary-mentions.json": "eb54b3f4b940ce4f9820027eccd5ea8d7e0d11d13ae321d04a5193de49cc1338",
    "records.json": RECORDS_SHA256,
    "counts.json": "d970582fff6da810659c8c06f8a19abbe5e5b909fa53756a9200107ab9a20c73",
}
# workbook_diff.py builds ``designation_to`` from a set, so that object's key order follows the
# interpreter's string hash seed and the file's bytes change from run to run; no later step reads
# it. The file is compared in a canonical form instead (keys sorted, no whitespace).
CANONICAL = {
    "workbook-diff.json": "67bbf7b7eaabb0e19fccb6022b6c65eba65494156957759578b2856624a73694",
}
USER_AGENT = "tarifhub-probe-records/1"


class OutputInsideRepository(RuntimeError):
    """The output folder lies in a git work tree: the records must never be committed."""


class InputMismatch(RuntimeError):
    """An input is missing or its bytes are not the pinned ones."""


class ProtectedInput(RuntimeError):
    """A raw folder or input file lies under ``tools/commentary_rag/local/``."""


class SealedEdition(RuntimeError):
    """The plan names a document effective from 2027: the sealed slot is never read."""


class StepFailed(RuntimeError):
    """A vendored script exited with an error; its log is in ``<out>/logs/``."""


def sha256_file(path: Path) -> str:
    """SHA-256 of a file's bytes."""

    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def canonical_sha256(path: Path) -> str:
    """SHA-256 of a JSON file in canonical form: keys sorted, no whitespace, UTF-8."""

    data = json.loads(Path(path).read_text(encoding="utf-8"))
    text = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def load_plan(path: Path = PLAN) -> dict:
    """The committed plan: the probe's 53 inputs in the order its scripts read them."""

    return json.loads(Path(path).read_text(encoding="utf-8"))


def _entries(plan: Mapping) -> list[Mapping]:
    entries = [entry for group in GROUPS for entry in plan[group]]
    for entry in entries:
        if int(entry["edition"][:4]) >= SEALED_YEAR:
            raise SealedEdition(f"the plan names a document of {entry['edition']}")
        if Path(entry["name"]).name != entry["name"]:
            raise InputMismatch(f"{entry['name']!r} is not a plain file name")
    return entries


def _refuse_work_tree(out: Path) -> Path:
    """``out`` resolved, refused when it lies in this repository or in any git work tree."""

    resolved = out.expanduser().resolve()
    if resolved == REPO or REPO in resolved.parents:
        raise OutputInsideRepository(f"{resolved} lies inside {REPO}")
    existing = resolved
    while not existing.exists():
        existing = existing.parent
    probe = subprocess.run(
        ["git", "-C", str(existing), "rev-parse", "--is-inside-work-tree"],
        capture_output=True,
        text=True,
        check=False,
    )
    if probe.returncode == 0 and probe.stdout.strip() == "true":
        raise OutputInsideRepository(f"{resolved} lies inside a git work tree")
    return resolved


def _under_local(path: str) -> bool:
    return any(path == root or path.startswith(root + os.sep) for root in _LOCAL_ROOTS)


def _resolve(entries: Sequence[Mapping], raw: Sequence[Path]) -> list[Path]:
    """Each entry's file under one of the ``raw`` folders, checked against its pin. A raw folder
    under ``local/`` is refused before anything in it is touched, a file that resolves there
    before its bytes are read."""

    for root in raw:
        if _under_local(os.path.abspath(os.path.expanduser(root))):  # no file system access
            raise ProtectedInput(f"{root} lies under {LOCAL}")
    found = []
    for entry in entries:
        where = f"{entry['edition']}/{entry['name']}"
        path = next((Path(r) / where for r in raw if (Path(r) / where).is_file()), None)
        if path is None:
            raise InputMismatch(f"{where} is in none of the raw folders")
        if _under_local(os.path.realpath(path)):
            raise ProtectedInput(f"{path} resolves under {LOCAL}")
        digest = sha256_file(path)
        if digest != entry["sha256"]:
            raise InputMismatch(f"{path} has SHA-256 {digest}, the pin is {entry['sha256']}")
        found.append(path)
    return found


def _run(step: str, args: Sequence[str], out: Path, stdout_to: Path | None = None) -> None:
    logs = out / "logs"
    logs.mkdir(exist_ok=True)
    with (logs / f"{step}.log").open("wb") as log:
        target = stdout_to.open("wb") if stdout_to else log
        try:
            done = subprocess.run(
                [sys.executable, "-I", "-X", "utf8", str(HERE / f"{step}.py"), *args],
                cwd=out,
                stdout=target,
                stderr=log,
                check=False,
            )
        finally:
            if stdout_to:
                target.close()
    if done.returncode != 0:
        raise StepFailed(f"{step}.py exited with {done.returncode}; see {logs / f'{step}.log'}")


def build(plan: Mapping, raw: Sequence[Path], out: Path) -> dict[str, str]:
    """Run the probe's four scripts on the plan's inputs; the SHA-256 of each file they wrote.

    Refuses, before it reads or writes a file, a plan that names a 2027 document and an output
    folder in a git work tree; refuses, before a script runs, an input whose bytes are not its
    pin. ``out`` must be absent or empty.
    """

    entries = _entries(plan)
    out = _refuse_work_tree(Path(out))
    sources = _resolve(entries, raw)
    if out.exists() and any(out.iterdir()):
        raise OutputInsideRepository(f"{out} is not empty")
    out.mkdir(parents=True, exist_ok=True)
    for entry, source in zip(entries, sources, strict=True):
        target = out / "raw" / entry["edition"] / entry["name"]
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    def rel(entry: Mapping) -> str:
        return f"raw/{entry['edition']}/{entry['name']}"

    _run(
        "workbook_diff",
        ["workbook-diff.json", *(f"{e['edition']}={rel(e)}" for e in plan["full_lists"])],
        out,
    )
    sheets = out / "amendment-sheets.json"
    _run("probe_sheets", [rel(e) for e in plan["amendments"]], out, sheets)
    # The probe kept this script's stdout re-indented by one space; the same bytes here.
    sheets.write_text(
        json.dumps(json.loads(sheets.read_text(encoding="utf-8")), ensure_ascii=False, indent=1),
        encoding="utf-8",
    )
    _run(
        "commentary_mentions",
        [
            "workbook-diff.json",
            "commentary-mentions.json",
            *(f"{e['edition']}={e['pair_to']}={rel(e)}" for e in plan["commentaries"]),
        ],
        out,
    )
    _run("count_records", ["."], out)
    hashes = {name: sha256_file(out / name) for name in PROBE_SHA256}
    hashes |= {f"{name} (canonical)": canonical_sha256(out / name) for name in CANONICAL}
    (out / "build-hashes.json").write_text(json.dumps(hashes, indent=1) + "\n", encoding="utf-8")
    return hashes


def _download(url: str) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(request, timeout=120) as response:
        return response.read()


def fetch(plan: Mapping, raw: Path, opener: Callable[[str], bytes] = _download) -> list[Path]:
    """Download each input from its URL to ``raw/<edition>/<name>``; a file already there with
    the pinned bytes is kept. Bytes that are not the pin are refused and not written. ``raw``
    must lie outside every git work tree, as the build's output does: it receives the test
    editions' commentaries."""

    entries = _entries(plan)
    raw = _refuse_work_tree(Path(raw))
    written = []
    for entry in entries:
        target = raw / entry["edition"] / entry["name"]
        if target.is_file() and sha256_file(target) == entry["sha256"]:
            continue
        data = opener(entry["url"])
        digest = hashlib.sha256(data).hexdigest()
        if digest != entry["sha256"]:
            raise InputMismatch(
                f"{entry['url']} served SHA-256 {digest}, the pin is {entry['sha256']}"
            )
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        partial.write_bytes(data)
        os.replace(partial, target)
        written.append(target)
    return written


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    sub = parser.add_subparsers(dest="command", required=True)
    get = sub.add_parser("fetch", help="download the plan's documents and check their bytes")
    get.add_argument("--raw", type=Path, required=True)
    make = sub.add_parser("build", help="rebuild records.json from the plan's documents")
    make.add_argument("--raw", type=Path, action="append", required=True)
    make.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    plan = load_plan()
    if args.command == "fetch":
        written = fetch(plan, args.raw)
        print(f"{len(written)} downloaded, {len(_entries(plan)) - len(written)} already present")
        return 0
    hashes = build(plan, args.raw, args.out)
    expected = PROBE_SHA256 | {f"{name} (canonical)": pin for name, pin in CANONICAL.items()}
    for name, digest in hashes.items():
        verdict = "equal to the probe" if digest == expected[name] else "differs from the probe"
        print(f"{name}  {digest}  {verdict}")
    return 0 if hashes["records.json"] == RECORDS_SHA256 else 1


if __name__ == "__main__":
    sys.exit(main())
