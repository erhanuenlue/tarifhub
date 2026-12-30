"""The 46 cases of 29 December read again with the added rules: three passes, counted by the rule of the first run.

    scripts/analyst python repeat.py freeze        names the variant the trial chose and writes freeze.json
    scripts/analyst python repeat.py run           the three passes; run it again to go on after a stop
    scripts/analyst python repeat.py readings      readings/ follows from answers/; no model
    scripts/analyst python repeat.py count         the conditions and the decision; no model; --write also writes result.json
    scripts/analyst python repeat.py product       copies the two instructions of that variant to where the import reads them
    scripts/analyst python repeat.py first         the readings of 29 December still follow from their answers; no model

``run`` needs TARIFHUB_ANTHROPIC_KEY. The program that asks and the program that counts are those of 29 December
(../2026-12-29-reviewed-reader/measure.py and score.py), unchanged. This file gives them another folder and another
instruction. The import's own copy of the instruction is neither used nor needed here.
"""

from __future__ import annotations

import fcntl
import hashlib
import json
import sys
import tempfile
from collections import Counter
from datetime import UTC, datetime
from itertools import product as every
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRST = HERE.parent / "2026-12-29-reviewed-reader"
sys.path.append(str(FIRST))
sys.dont_write_bytecode = True

import measure  # noqa: E402 - from the path above; it adds those of the product
import score  # noqa: E402

rr = measure.rr
ROLES = ("reader", "critic")
MORE_WRONG, LESS_FOUND = 1, 6  # on the 46, all three passes together, against the first run
_load = measure._load


def into(folder: Path) -> None:
    """Answers and readings go to ``folder``; the cases and the inputs stay those of the first run."""
    folder.mkdir(exist_ok=True)
    given = {folder / n: FIRST / n for n in ("cases.json", "inputs.json")}
    measure.HERE = folder
    measure._load = lambda path: _load(given.get(path, path))


def alone():
    """One process at a time asks a model, because two would store two answers to one request. Keep what it returns."""
    lock = (Path(tempfile.gettempdir()) / "tarifhub-reviewed-reader.lock").open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise SystemExit("STOP: another process asks the model") from None
    return lock


def files(variant: str) -> dict[str, Path]:
    """Where the two instructions of a variant stand; ``1`` is the one of the first run."""
    if variant == "1":
        return {role: measure.TOOLS / f"reviewed_{role}_instruction.txt" for role in ROLES}
    return {role: HERE / f"variants/{variant}-{role}.txt" for role in ROLES}


def use(variant: str) -> None:
    """Reader and critic get the instructions of this variant."""
    texts = {role: path.read_text(encoding="utf-8").strip() for role, path in files(variant).items()}
    rr.instruction = texts.__getitem__
    rr.PROMPT_VERSION = "reviewed-reader-1" if variant == "1" else "reviewed-reader-2"
    rr.identity.cache_clear()


def chosen() -> str:
    """The variant the trial let go on."""
    table = HERE / "trial/table.json"
    if not table.is_file():
        raise SystemExit("STOP: the trial is not counted")
    variant = _load(table)["goes_on"]
    if variant is None:
        raise SystemExit("STOP: no variant met the four points of the trial; the reader stays off")
    return variant


def _sums(variant: str) -> dict[str, str]:
    own = [HERE / n for n in ("rule.md", "repeat.py", "trial.py", "demo_passages.py", "trial/table.json")]
    # section_reader.py and the others the first run froze, except the import's reviewed_reader.py: its text of the
    # instruction changes when the reader is switched on, and `identity` holds everything else of it
    program = [p for p in measure.FROZEN if p.name != "reviewed_reader.py"]
    listed = (*own, *files(variant).values(), *program, FIRST / "judgement.json", FIRST / "result.json")
    return {str(p.relative_to(measure.REPO)): hashlib.sha256(p.read_bytes()).hexdigest() for p in listed}


def freeze() -> None:
    """Write freeze.json once, before the first pass."""
    variant, target = chosen(), HERE / "freeze.json"
    if target.exists():
        raise SystemExit("STOP: freeze.json is there already")
    use(variant)
    held = {"schema": "reader-history-freeze/1", "at": datetime.now(UTC).isoformat(timespec="seconds"), "variant": variant}
    target.write_text(json.dumps(held | {"identity": rr.identity(), "sha256": _sums(variant)}, indent=1) + "\n", encoding="utf-8")
    print(f"freeze.json written, variant {variant}: commit and push it before the first pass")


def _frozen() -> None:
    """The variant is in use, and nothing it depends on has changed since the freeze, which is committed."""
    target = HERE / "freeze.json"
    if not target.is_file():
        raise SystemExit("STOP: nothing is frozen")
    held = _load(target)
    use(held["variant"])
    changed = [n for n, sha in _sums(held["variant"]).items() if held["sha256"].get(n) != sha]
    if changed or held["identity"] != rr.identity():
        raise SystemExit(f"STOP: changed after the freeze: {', '.join(changed) or 'the settings'}")
    names = [*held["sha256"], str(target.relative_to(measure.REPO))]
    if measure._git("status", "--porcelain", "--", *names) or not measure._git("ls-files", "--", names[-1]):
        raise SystemExit("STOP: the frozen files are not committed")


def run() -> None:
    """The three passes and their readings."""
    _lock = alone()
    _frozen()
    into(HERE)
    measure.check_cases()
    model = measure._model()
    for number in measure.PASSES:
        done = measure.read(f"reviewed-{number}", model, measure.units())
        measure._keep(measure.reviewed_files(number, done), compare=False)


def readings(variant: str | None = None) -> None:
    """The files in readings/ follow from answers/."""
    use(variant or _load(HERE / "freeze.json")["variant"])
    into(FIRST if variant else HERE)
    for number in measure.PASSES:
        done = measure.read(f"reviewed-{number}", None, measure.units(), say=lambda _: None)
        measure._keep(measure.reviewed_files(number, done), compare=True)
    print(f"{measure.HERE.name}/readings is what its answers give")


def first() -> None:
    """The first run, counted again from its answers with its own instruction."""
    readings("1")


def on_the_46(result: dict) -> dict[str, float]:
    """Wrong sentences and reasons found on the 16 new cases and the 30 untouched changes, all three passes together."""
    cases = [table[c] for table in result["cases"].values() for c in table if not c.startswith(("A", "c05"))]
    assert len(cases) == 3 * 46, len(cases)
    return {
        "wrong": sum(len(r["wrong"]) for r in cases),
        "found": round(sum(sum(r["found"].values()) for r in cases), 2),
        "ticked": sum(len(r["found"]) for r in cases),
        "error_free": sum(r["error_free"] for r in cases),
    }


def _sign_flip(sums: list[int]) -> float:
    """Exact, two-sided: each group's difference keeps or turns its sign as a whole."""
    turned = [abs(sum(s * v for s, v in zip(signs, sums, strict=True))) for signs in every((1, -1), repeat=len(sums))]
    return sum(t >= abs(sum(sums)) for t in turned) / len(turned)


def by_section(result: dict) -> dict:
    """The same counts with all changes of one section as one unit, because they share its sentences. Told beside the decision."""
    cases, given = score.load(FIRST / "cases.json"), score.load(score.FIRST_CASES)
    untouched = [c for c in given["changes"] if c["group"] == "untouched"]
    known = [c for c in cases["known"] if c["edition"] == "2026-07-01"]
    small = set(score.load(score.FIRST / "results.json")["arms"]["S"]["error_free_changes"])
    table, out = result["cases"], {}
    for name, listed in (("new", cases["new"]), ("untouched", untouched), ("known_july", known)):
        at = {c["id"]: (c["edition"], c["section"]) for c in listed if c["id"] in table["1"]}
        out[name] = {
            "sections": len(set(at.values())),
            "sections_wrong": {n: len({at[c] for c in at if rows[c]["wrong"]}) for n, rows in table.items()},
            "sections_error_free": {n: len(set(at.values()) - {at[c] for c in at if not rows[c]["error_free"]}) for n, rows in table.items()},
        }
        if name == "untouched":
            difference = Counter()
            for c, place in at.items():
                difference[place] += (sum(rows[c]["error_free"] for rows in table.values()) >= 2) - (c in small)
            sums = [v for v in difference.values() if v]
            better, worse = sum(v > 0 for v in sums), sum(v < 0 for v in sums)
            out[name] |= {"better_than_the_small_reader": better, "worse": worse, "p": round(_sign_flip(sums), 5)}
    return out


def result() -> dict:
    """The five conditions of the first run on the new readings, and the sixth: not worse on the 46."""
    given = [score.load(p) for p in (FIRST / "cases.json", FIRST / "judgement.json", score.FIRST_CASES, score.FIRST / "judgement.json")]
    out = score.count(*given, score.load(score.FIRST / "results.json"), score.load(score.KNOWN), HERE / "readings")
    earlier, out = score.load(FIRST / "result.json"), json.loads(json.dumps(out))
    before, now = on_the_46(earlier), on_the_46(out)
    out["on_the_46"] = {"first_run": before, "repeated": now}
    out["conditions"]["W not worse than the first run"] = (
        now["wrong"] <= before["wrong"] + MORE_WRONG and now["found"] >= before["found"] - LESS_FOUND
    )
    out["decision"] = "reviewed" if all(out["conditions"].values()) else "local"
    out["by_section"] = {"first_run": by_section(earlier), "repeated": by_section(out)}
    return out


def count(*, write: bool = False) -> None:
    """Print the count; ``write`` also writes result.json."""
    found = result()
    if write:
        (HERE / "result.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for name, held in found["conditions"].items():
        print("holds " if held else "FAILS ", name)
    print("decision:", found["decision"])
    print(json.dumps({k: found[k] for k in ("counts", "untouched", "on_the_46", "by_section", "unread", "left_out")}, indent=1))


def product() -> None:
    """The import gets the two instructions of the frozen variant, byte for byte."""
    if _load(HERE / "result.json")["decision"] != "reviewed":
        raise SystemExit("STOP: the repetition did not pass; the reader stays off")
    for role, path in files(_load(HERE / "freeze.json")["variant"]).items():
        (measure.TOOLS / f"reviewed_{role}_instruction_2.txt").write_bytes(path.read_bytes())
    print("written: the two files reviewed_*_instruction_2.txt in tools/commentary_rag")


COMMANDS = {f.__name__: f for f in (freeze, run, readings, count, product, first)}


def main(args: list[str]) -> None:
    if args == ["count", "--write"]:
        count(write=True)
    elif len(args) == 1 and args[0] in COMMANDS:
        COMMANDS[args[0]]()
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
