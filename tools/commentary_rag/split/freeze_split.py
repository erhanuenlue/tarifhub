"""Freeze the one split by change family and year that Z1, Z3 and Z4 share.

Standard library only. The split is built from two inputs vendored beside this script:

- ``records-meta.json``: a text-free projection of ``finetune-probe/derived/records.json``, the
  probe records of 1 December 2026 (public BAG commentaries 2021 to 2026, labels derived from the
  workbook diff). One row per sentence and code; no sentence text.
- ``exposure-ledger.json``: the exposure ledger. Only its ``original`` entry, the P01 ledger of
  2026-12-01 kept untouched, is read here; the appended ``entries`` continue the ledger.

``RULE`` below is the rule that ``README.md`` explains; both were fixed before the first run.

Run from the repository root::

    python3 -I tools/commentary_rag/split/freeze_split.py vendor --records RECORDS_JSON \\
        --ledger EXPOSITIONSBUCH_JSON --at ISO_TIME --note TEXT
    python3 -I tools/commentary_rag/split/freeze_split.py build --out SPLIT_JSON
    python3 -I tools/commentary_rag/split/freeze_split.py freeze --at ISO_TIME
    python3 -I tools/commentary_rag/split/freeze_split.py verify
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAME = "tarifhub-shared-split"
VERSION = 1
SEED = "tarifhub-shared-split-v1"
LINK_MAX_CODES = 3
SENSITIVITY_LINK = 99
DEV_SHARE_PERCENT = 20
DEMO_CODES = frozenset({"4700.00", "1368.00"})
EXPOSED_YEAR = "2026"
LAST_OPEN_YEAR = 2026
SEALED_SLOT = (
    "sealed-2027: to be curated by an independent curator under frozen rules"
    " after Erhan's decision"
)
RECORDS_UPSTREAM = "finetune-probe/derived/records.json"
RECORDS_UPSTREAM_SHA256 = (
    "f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df"
)
LEDGER_UPSTREAM = "machbarkeit-z1-z7/probes/p01-familien-split/expositionsbuch.json"
LEDGER_ORIGINAL_SHA256 = (
    "0ca4ffa194240ed67a5412dcb28f44b2229302c1c7ed98710ea28d84fcdb70c7"
)
RECORDS_META = "records-meta.json"
LEDGER = "exposure-ledger.json"
SPLIT = "split.json"
FREEZE = "freeze.json"
SCRIPT = "freeze_split.py"
FIELDS = (
    "source",
    "section",
    "page",
    "sentence_id",
    "code",
    "codes_in_sentence",
    "pair",
    "labelled",
)
ROLES = ("test", "dev", "train", "excluded")
RUNS = {
    "smoke": "Z3 QLoRA smoke test of 2026-12-01: training, validation, held-out sentence (P06)",
    "z3": "Z3 spike of the feasibility check, adapter discarded: training, validation (P13)",
    "dev": "model-selection dev set of the feasibility check (P13)",
}
# P01 (feasibility EXPERIMENT-LOG, 2026-12-01) and the Z4 specification: the build refuses inputs
# that do not reproduce these counts.
P01_COUNTS = {
    "families": 35,
    "excluded": 11,
    "pool": 24,
    "pool_exposed": 19,
    "pool_unexposed": 5,
}
P01_TOUCHED = {"smoke": 5, "z3": 18, "dev": 3}
RULE = {
    "unit": (
        "family: commentary sections (edition|section heading) that name a common position code"
        " in a sentence with at most link_max_codes codes, as connected components (P01);"
        " a family keeps all its editions and years together"
    ),
    "link_max_codes": LINK_MAX_CODES,
    "family_id": (
        "F- and the first 12 hex characters of the SHA-256 of the family's sorted section keys"
        " joined by newlines"
    ),
    "pool": (
        "a family with a 2026 section or with a record naming 4700.00 or 1368.00 is excluded;"
        " the 2026 commentaries are exposed through the D, E and P4 cases and the demo"
    ),
    "exposure": (
        "a pool family is exposed when one of its sections holds a sentence that the exposure"
        " ledger lists; otherwise it is unexposed per ledger"
    ),
    "exposure_runs": RUNS,
    "test": (
        "every unexposed pool family, assigned first, holdout tier primary; no exposed family;"
        " no retrospective tier in this version"
    ),
    "dev": (
        "m(f) = distinct labelled positions (pair, code) of the family in sentences with at most"
        " 3 codes; T = dev_share_percent of the sum of m over the exposed pool families, rounded"
        " up; the exposed pool families are ranked by SHA-256 of seed|family_id (hex ascending,"
        " family_id breaks ties); walking the ranking, a family with m(f) > 0 joins dev while"
        " the dev total stays at or below T; the walk ends when dev holds T"
    ),
    "train": "every other exposed pool family",
    "excluded": "no role in this version; never test; a release for training needs a new version",
    "sealed_2027": (
        "a reserved test slot without counts or family names; nothing of the material is opened"
    ),
    "seed": SEED,
    "dev_share_percent": DEV_SHARE_PERCENT,
}


class SplitError(Exception):
    """An input breaks its pin or the documented counts, or a frozen file was changed."""


def sha256_hex(data: bytes) -> str:
    """The SHA-256 of ``data`` as lower-case hex."""
    return hashlib.sha256(data).hexdigest()


def render(obj: object) -> bytes:
    """Serialise deterministically: UTF-8, one-space indent, key order as built, final newline."""
    return (json.dumps(obj, ensure_ascii=False, indent=1) + "\n").encode("utf-8")


def render_projection(rows: list[list]) -> bytes:
    """The projection file: a short header and one compact JSON array per row."""
    head = {
        "projection_of": RECORDS_UPSTREAM,
        "upstream_sha256": RECORDS_UPSTREAM_SHA256,
        "fields": list(FIELDS),
    }
    lines = ["{"]
    lines += [
        f" {json.dumps(k)}: {json.dumps(v, ensure_ascii=False)},"
        for k, v in head.items()
    ]
    lines.append(' "rows": [')
    last = len(rows) - 1
    for i, row in enumerate(rows):
        lines.append(
            "  " + json.dumps(row, ensure_ascii=False) + ("," if i < last else "")
        )
    lines += [" ]", "}"]
    return ("\n".join(lines) + "\n").encode("utf-8")


def refuse_sealed(sources: list[str]) -> None:
    """Refuse any record dated after 2026: the 2027 pre-publication never enters the split."""
    if any(int(source[:4]) > LAST_OPEN_YEAR for source in sources):
        raise SplitError(
            "a record dated after 2026 reached the split input; nothing is built"
        )


def project(records: list[dict]) -> list[list]:
    """The text-free projection of the probe records, sorted, one row per record."""
    refuse_sealed([r["source"] for r in records])
    rows = [
        [
            r["source"],
            r["section"],
            r["page"],
            r["sentence_id"],
            r["code"],
            r["codes_in_sentence"],
            r["pair"],
            bool(r.get("labels")),
        ]
        for r in records
    ]
    rows.sort(key=lambda row: (row[0], row[3], row[4], row[6], row[1], row[2]))
    return rows


def load_rows(folder: Path) -> list[dict]:
    """The projection's rows as dicts, after checking its upstream pin and field list."""
    data = json.loads((folder / RECORDS_META).read_text(encoding="utf-8"))
    if (
        data.get("upstream_sha256") != RECORDS_UPSTREAM_SHA256
        or tuple(data["fields"]) != FIELDS
    ):
        raise SplitError(
            f"{RECORDS_META} is not the pinned projection of {RECORDS_UPSTREAM}"
        )
    rows = [dict(zip(FIELDS, row, strict=True)) for row in data["rows"]]
    refuse_sealed([row["source"] for row in rows])
    return rows


def ledger_original(folder: Path) -> dict:
    """The untouched original ledger entry; refuses when it no longer hashes to its pin."""
    original = json.loads((folder / LEDGER).read_text(encoding="utf-8"))["original"]
    digest = sha256_hex(
        json.dumps(original, ensure_ascii=False, indent=1).encode("utf-8")
    )
    if digest != LEDGER_ORIGINAL_SHA256:
        raise SplitError(
            f"the original entry of {LEDGER} differs from {LEDGER_UPSTREAM}"
        )
    if set(original["saetze"]) != set(RUNS):
        raise SplitError(f"the ledger lists runs other than {sorted(RUNS)}")
    return original


def families(rows: list[dict], link: int) -> list[dict]:
    """P01's families: sections joined over codes named in sentences with at most ``link`` codes."""
    by_section: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        by_section[f"{row['source']}|{row['section']}"].append(row)
    parent = {key: key for key in by_section}

    def find(key: str) -> str:
        while parent[key] != key:
            parent[key] = parent[parent[key]]
            key = parent[key]
        return key

    by_code: dict[str, set[str]] = defaultdict(set)
    for key, section_rows in by_section.items():
        for row in section_rows:
            if row["codes_in_sentence"] <= link:
                by_code[row["code"]].add(key)
    for keys in by_code.values():
        ordered = sorted(keys)
        for key in ordered[1:]:
            parent[find(key)] = find(ordered[0])
    groups: dict[str, list[str]] = defaultdict(list)
    for key in by_section:
        groups[find(key)].append(key)
    out = []
    for keys in groups.values():
        keys.sort()
        fam_rows = [row for key in keys for row in by_section[key]]
        labelled = [row for row in fam_rows if row["labelled"]]
        codes = {row["code"] for row in fam_rows}
        pages = sorted({(row["source"], row["page"]) for row in fam_rows})
        out.append(
            {
                "family_id": "F-" + sha256_hex("\n".join(keys).encode("utf-8"))[:12],
                "sections": keys,
                "years": sorted({key[:4] for key in keys}),
                "codes": sorted(codes),
                "sentence_ids": sorted({row["sentence_id"] for row in fam_rows}),
                "pages": [f"{source} p.{page}" for source, page in pages],
                "counts": {
                    "records": len(fam_rows),
                    "gold": len(labelled),
                    "positions": len({(r["pair"], r["code"]) for r in labelled}),
                    "positions_max3": len(
                        {
                            (r["pair"], r["code"])
                            for r in labelled
                            if r["codes_in_sentence"] <= 3
                        }
                    ),
                    "sentences": len({r["sentence_id"] for r in labelled}),
                },
                "touches_2026": any(key.startswith(EXPOSED_YEAR) for key in keys),
                "demo_relative": bool(codes & DEMO_CODES),
            }
        )
    out.sort(key=lambda fam: fam["family_id"])
    return out


def annotate_exposure(fams: list[dict], rows: list[dict], original: dict) -> None:
    """Set each family's pool flag and its exposure as the ledger records it."""
    section_of = {
        row["sentence_id"]: f"{row['source']}|{row['section']}" for row in rows
    }
    listed = {sid for sids in original["saetze"].values() for sid in sids}
    if listed - section_of.keys():
        raise SplitError(
            f"{len(listed - section_of.keys())} ledger sentences are not in the input"
        )
    for fam in fams:
        keys = set(fam["sections"])
        by_run = {}
        for run in RUNS:
            hits = {sid for sid in original["saetze"][run] if section_of[sid] in keys}
            if hits:
                by_run[run] = len(hits)
        through = []
        if fam["touches_2026"]:
            through.append("2026-commentaries")
        if fam["demo_relative"]:
            through.append("demo-positions")
        through += list(by_run)
        fam["pool"] = not (fam["touches_2026"] or fam["demo_relative"])
        fam["exposure"] = {
            "status": "exposed" if through else "unexposed-per-ledger",
            "through": through,
            "ledger_sentences": by_run,
        }


def _pool_counts(fams: list[dict]) -> dict:
    return {
        "families": len(fams),
        "withLabels": sum(1 for fam in fams if fam["counts"]["positions"]),
        "positions": sum(fam["counts"]["positions"] for fam in fams),
        "sentences": sum(fam["counts"]["sentences"] for fam in fams),
    }


def check_counts(fams: list[dict], rows: list[dict], original: dict) -> None:
    """Refuse inputs that do not reproduce P01's family counts and the ledger's own counts."""
    pool = [fam for fam in fams if fam["pool"]]
    exposed = [fam for fam in pool if fam["exposure"]["status"] == "exposed"]
    unexposed = [fam for fam in pool if fam["exposure"]["status"] != "exposed"]
    got = {
        "families": len(fams),
        "excluded": len(fams) - len(pool),
        "pool": len(pool),
        "pool_exposed": len(exposed),
        "pool_unexposed": len(unexposed),
    }
    touched = {
        run: sum(1 for fam in pool if run in fam["exposure"]["ledger_sentences"])
        for run in RUNS
    }
    if got != P01_COUNTS or touched != P01_TOUCHED:
        raise SplitError(f"P01's counts are not reproduced: {got}, {touched}")
    section_of = {
        row["sentence_id"]: f"{row['source']}|{row['section']}" for row in rows
    }
    sids = {run: set(original["saetze"][run]) for run in RUNS}
    tally = original["zaehlung"]
    ledger = {
        "smokeSids": len(sids["smoke"]),
        "z3Sids": len(sids["z3"]),
        "devSids": len(sids["dev"]),
        "touchedSids": len(set().union(*sids.values())),
        "touchedSecs": len({section_of[sid] for sid in set().union(*sids.values())}),
        "poolPre2026": _pool_counts(pool),
        "poolPre2026Exposed": _pool_counts(exposed),
        "poolPre2026Unexposed": _pool_counts(unexposed),
    }
    differs = sorted(key for key, value in ledger.items() if tally.get(key) != value)
    if differs:
        raise SplitError(f"the ledger's own counts are not reproduced: {differs}")


def rank_key(seed: str, family_id: str) -> str:
    """The ranking hash of an exposed pool family."""
    return sha256_hex(f"{seed}|{family_id}".encode("utf-8"))


def dev_target(fams: list[dict]) -> int:
    """T: DEV_SHARE_PERCENT of the exposed pool's positions in sentences of at most 3 codes."""
    total = sum(
        fam["counts"]["positions_max3"]
        for fam in fams
        if fam["pool"] and fam["exposure"]["status"] == "exposed"
    )
    return (total * DEV_SHARE_PERCENT + 99) // 100


def assign(fams: list[dict], seed: str) -> dict[str, str]:
    """The role of every family under the rule; reads only the family table.

    Each family needs ``family_id``, ``pool``, ``exposure.status`` and
    ``counts.positions_max3``, so the roles can be recomputed from ``split.json`` alone.
    """
    roles: dict[str, str] = {}
    exposed_pool = []
    for fam in fams:
        if not fam["pool"]:
            roles[fam["family_id"]] = "excluded"
        elif fam["exposure"]["status"] != "exposed":
            roles[fam["family_id"]] = "test"
        else:
            exposed_pool.append(fam)
    target = dev_target(fams)
    dev_total = 0
    for fam in sorted(
        exposed_pool, key=lambda f: (rank_key(seed, f["family_id"]), f["family_id"])
    ):
        size = fam["counts"]["positions_max3"]
        if 0 < size and dev_total < target and dev_total + size <= target:
            roles[fam["family_id"]] = "dev"
            dev_total += size
        else:
            roles[fam["family_id"]] = "train"
    return roles


def summarise(fams: list[dict], roles: dict[str, str]) -> dict:
    """Counts, years and last years per role, plus the dev target."""
    out: dict[str, object] = {"dev_target_positions_max3": dev_target(fams)}
    for role in ROLES:
        sel = [fam for fam in fams if roles[fam["family_id"]] == role]
        last_years: dict[str, int] = defaultdict(int)
        for fam in sel:
            last_years[fam["years"][-1]] += 1
        out[role] = {
            "families": len(sel),
            "families_with_labels": sum(1 for fam in sel if fam["counts"]["positions"]),
            "positions": sum(fam["counts"]["positions"] for fam in sel),
            "positions_max3": sum(fam["counts"]["positions_max3"] for fam in sel),
            "gold": sum(fam["counts"]["gold"] for fam in sel),
            "sentences": sum(fam["counts"]["sentences"] for fam in sel),
            "years": sorted({year for fam in sel for year in fam["years"]}),
            "families_by_last_year": dict(sorted(last_years.items())),
        }
    return out


def sensitivity(fams: list[dict], roles: dict[str, str], wide: list[dict]) -> dict:
    """How many test families stay independent and unexposed when every mention links."""
    wide_of = {key: fam for fam in wide for key in fam["sections"]}
    kept = {
        wide_of[fam["sections"][0]]["family_id"]
        for fam in fams
        if roles[fam["family_id"]] == "test"
        and wide_of[fam["sections"][0]]["pool"]
        and wide_of[fam["sections"][0]]["exposure"]["status"] != "exposed"
    }
    pool = [fam for fam in wide if fam["pool"]]
    exposed = [fam for fam in pool if fam["exposure"]["status"] == "exposed"]
    return {
        "link_max_codes": SENSITIVITY_LINK,
        "families": len(wide),
        "pool": len(pool),
        "pool_exposed": len(exposed),
        "pool_unexposed": len(pool) - len(exposed),
        "test_families_still_independent_and_unexposed": len(kept),
        "note": "every mention links (P01's sensitivity); the split's unit stays link_max_codes 3",
    }


def family_entry(fam: dict, role: str) -> dict:
    """One family as ``split.json`` lists it."""
    ranked = fam["pool"] and fam["exposure"]["status"] == "exposed"
    return {
        "family_id": fam["family_id"],
        "role": role,
        "holdout_tier": "primary" if role == "test" else None,
        "pool": fam["pool"],
        "exposure": fam["exposure"],
        "years": fam["years"],
        "counts": fam["counts"],
        "rank_sha256": rank_key(SEED, fam["family_id"]) if ranked else None,
        "sections": fam["sections"],
        "pages": fam["pages"],
        "codes": fam["codes"],
        "sentence_ids": fam["sentence_ids"],
    }


def build_split(folder: Path = HERE) -> dict:
    """The split from the vendored inputs in ``folder``; refuses inputs that break a pin."""
    rows = load_rows(folder)
    original = ledger_original(folder)
    fams = families(rows, LINK_MAX_CODES)
    annotate_exposure(fams, rows, original)
    check_counts(fams, rows, original)
    roles = assign(fams, SEED)
    wide = families(rows, SENSITIVITY_LINK)
    annotate_exposure(wide, rows, original)
    order = {role: i for i, role in enumerate(ROLES)}
    entries = sorted(
        (family_entry(fam, roles[fam["family_id"]]) for fam in fams),
        key=lambda entry: (order[entry["role"]], entry["family_id"]),
    )
    return {
        "split": NAME,
        "version": VERSION,
        "serves": ["Z1", "Z3", "Z4"],
        "rule": RULE,
        "inputs": {
            "records_meta": RECORDS_META,
            "records_meta_sha256": sha256_hex((folder / RECORDS_META).read_bytes()),
            "records_upstream": RECORDS_UPSTREAM,
            "records_upstream_sha256": RECORDS_UPSTREAM_SHA256,
            "exposure_ledger": LEDGER,
            "exposure_ledger_original": LEDGER_UPSTREAM,
            "exposure_ledger_original_sha256": LEDGER_ORIGINAL_SHA256,
        },
        "summary": summarise(fams, roles),
        "sensitivity": sensitivity(fams, roles, wide),
        "reserved": [
            {
                "slot": "sealed-2027",
                "role": "test",
                "holdout_tier": "primary",
                "status": SEALED_SLOT,
            }
        ],
        "families": entries,
    }


def vendor(
    folder: Path, records_path: Path, ledger_path: Path, at: str, note: str
) -> None:
    """Write the projection and the ledger copy from their pinned upstream files, once."""
    for name in (RECORDS_META, LEDGER):
        if (folder / name).exists():
            raise SplitError(f"{name} exists; vendor runs once")
    raw = records_path.read_bytes()
    if sha256_hex(raw) != RECORDS_UPSTREAM_SHA256:
        raise SplitError(
            f"{records_path} does not hash to the pin of {RECORDS_UPSTREAM}"
        )
    ledger_raw = ledger_path.read_bytes()
    if sha256_hex(ledger_raw) != LEDGER_ORIGINAL_SHA256:
        raise SplitError(f"{ledger_path} does not hash to the pin of {LEDGER_UPSTREAM}")
    (folder / RECORDS_META).write_bytes(render_projection(project(json.loads(raw))))
    ledger = {
        "ledger": "TarifHub exposure ledger: model runs that showed pre-2026 commentary text",
        "original_path": LEDGER_UPSTREAM,
        "original_sha256": LEDGER_ORIGINAL_SHA256,
        "original": json.loads(ledger_raw),
        "entries": [
            {
                "at": at,
                "event": "copied-into-repository",
                "exposure": "none",
                "note": note,
            }
        ],
    }
    (folder / LEDGER).write_bytes(render(ledger))


def freeze(folder: Path, at: str) -> dict:
    """Check two fresh builds in separate processes, write the freeze record, append the ledger."""
    if (folder / FREEZE).exists():
        raise SplitError(f"{FREEZE} exists; a change needs a new split version")
    committed = (folder / SPLIT).read_bytes()
    if render(build_split(folder)) != committed:
        raise SplitError(f"{SPLIT} differs from a fresh build")
    seeds = ("0", "4242")
    for hash_seed in seeds:
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / SPLIT
            subprocess.run(
                [sys.executable, str(folder / SCRIPT), "build", "--out", str(out)],
                cwd=tmp,
                env=dict(os.environ, PYTHONHASHSEED=hash_seed),
                check=True,
            )
            if out.read_bytes() != committed:
                raise SplitError(
                    f"a build with PYTHONHASHSEED={hash_seed} differs from {SPLIT}"
                )
    split = json.loads(committed)
    record = {
        "split": NAME,
        "version": VERSION,
        "frozen_at": at,
        "frozen_before": "any further Z3 training and the first Z1, Z3 or Z4 test run",
        "files": {
            name: sha256_hex((folder / name).read_bytes())
            for name in (SPLIT, SCRIPT, RECORDS_META)
        },
        "upstream": {
            "records": {"path": RECORDS_UPSTREAM, "sha256": RECORDS_UPSTREAM_SHA256},
            "exposure_ledger_original": {
                "path": LEDGER_UPSTREAM,
                "sha256": LEDGER_ORIGINAL_SHA256,
            },
        },
        "reproduction": {
            "builds": 1 + len(seeds),
            "separate_processes_pythonhashseed": list(seeds),
            "working_directories": "the script's own process, then two fresh temporary directories",
            "byte_identical": True,
            "python": platform.python_version(),
        },
        "roles": {role: split["summary"][role]["families"] for role in ROLES},
        "reserved": [slot["slot"] for slot in split["reserved"]],
    }
    (folder / FREEZE).write_bytes(render(record))
    ledger = json.loads((folder / LEDGER).read_text(encoding="utf-8"))
    ledger["entries"].append(
        {
            "at": at,
            "event": "split-frozen",
            "exposure": "none: computed on the text-free projection, no model call, no text shown",
            "split_sha256": record["files"][SPLIT],
            "test_families": [
                f["family_id"] for f in split["families"] if f["role"] == "test"
            ],
        }
    )
    (folder / LEDGER).write_bytes(render(ledger))
    return record


def verify(folder: Path = HERE) -> list[str]:
    """Problems with the frozen files: changed hashes or a split that no longer rebuilds."""
    record = json.loads((folder / FREEZE).read_text(encoding="utf-8"))
    problems = [
        f"{name} differs from its frozen SHA-256"
        for name, digest in record["files"].items()
        if sha256_hex((folder / name).read_bytes()) != digest
    ]
    if render(build_split(folder)) != (folder / SPLIT).read_bytes():
        problems.append(f"a fresh build differs from {SPLIT}")
    return problems


def main(argv: list[str] | None = None) -> int:
    """Command line: vendor, build, freeze or verify."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    p_vendor = sub.add_parser(
        "vendor", help="project the probe records and copy the ledger, once"
    )
    p_vendor.add_argument("--records", type=Path, required=True)
    p_vendor.add_argument("--ledger", type=Path, required=True)
    p_vendor.add_argument("--at", required=True)
    p_vendor.add_argument("--note", required=True)
    p_build = sub.add_parser(
        "build", help="write the split built from the vendored inputs"
    )
    p_build.add_argument("--out", type=Path, required=True)
    p_freeze = sub.add_parser(
        "freeze", help="check reproduction, write the freeze record"
    )
    p_freeze.add_argument("--at", required=True)
    sub.add_parser("verify", help="check the frozen hashes and rebuild")
    args = parser.parse_args(argv)
    try:
        if args.command == "vendor":
            vendor(HERE, args.records, args.ledger, args.at, args.note)
        elif args.command == "build":
            args.out.write_bytes(render(build_split(HERE)))
        elif args.command == "freeze":
            record = freeze(HERE, args.at)
            print(f"frozen: {SPLIT} {record['files'][SPLIT]}")
        else:
            problems = verify(HERE)
            for problem in problems:
                print(problem, file=sys.stderr)
            if problems:
                return 1
            print("split verified")
    except SplitError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
