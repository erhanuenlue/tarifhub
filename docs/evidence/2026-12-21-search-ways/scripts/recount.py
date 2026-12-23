"""Read-only recount from the repository root. No server, model, service dependencies or store."""

import ast
import hashlib
import json
from collections import Counter

import audit
import metrics
import sheet
from audit import HERE, ROOT, read
from live.register import order

# The manifest names each input by its path of 21 December. An input that has changed there since is
# checked on the copy of that day in this folder.
ARCHIVED = {
    "docs/evidence/2026-12-20-evidence-answer/approvals.json": sheet.APPROVALS,
    "apps/tarifguard/package-lock.json": HERE / "package-lock-2026-12-21.json.txt",
    "services/ingestion/uv.lock": HERE / "uv.lock-2026-12-21.txt",
}


def pinned(name):
    """The file whose bytes the manifest pins under this name."""
    return ARCHIVED.get(name, (ROOT if "/" in name else HERE) / name)


def group(manifest, dry):
    plan = manifest["dry" if dry else "cells"]
    folder = HERE / ("dry" if dry else "answers")
    items = []
    if sorted(p.stem for p in folder.glob("*.json")) != [c["id"] for c in plan]:
        raise ValueError(f"Unexpected or missing files under {folder.name}")
    for cell in plan:
        r = read(folder / (cell["id"] + ".json"))
        if (
            r["tag"] != cell["id"]
            or any(r[k] != cell[k] for k in cell if k != "id")
            or r["label"]
            != ("dry" if dry else manifest["guard"]["labels"][cell["way"]])
        ):
            raise ValueError(f"{cell['id']} does not match plan")
        if not dry and r["code_revision"] != manifest["code_revision"]:
            raise ValueError("Different code revision")
        if not r.get("failure"):
            audit.verify(r, manifest)
        items.append(r)
    if not dry and len({r["registration"] for r in items}) != 1:
        raise ValueError("Different registrations")
    return items


def dry_runs(manifest):
    records = group(manifest, True)
    if len({r["code_revision"] for r in records}) != 1 or any(
        metrics.identity(r) != metrics.identity(records[0]) for r in records
    ):
        raise ValueError("Dry answers differ")
    return {
        r["tag"]: {
            **{k: r[k] for k in ("selection", "route", "way", "label")},
            "same_as_dry_1": True,
            **metrics.measure(r),
        }
        for r in records
    }


def displayed(answer):
    """Trace the checks and partially shown passages excluded before sampling part C."""
    ranks = {r["passage_id"]: r["rank"] for r in answer["search"]["runs"][0]["ranks"]}
    result = {}
    for block in [*answer["positions"], answer["pair"]]:
        if not block:
            continue
        passages = {}
        for card in block["elements"]:
            if card["kind"] == "commentary":
                for pid in dict.fromkeys(s["passage_id"] for s in card["segments"]):
                    item = passages.setdefault(pid, {"rank": ranks.get(pid), "shown": []})
                    item["shown"].append(card["approval"])
        result[block.get("position", "pair")] = {"check": block.get("check"), "by_passage": passages}
    return result


def recount():
    manifest = read(HERE / "manifest.json")
    if (
        manifest["status"] not in ("draft", "registered")
        or manifest["schema"] != "search-ways-manifest/1"
        or manifest["cells"] != order()
    ):
        raise ValueError("Schedule does not reproduce")
    for name, digest in manifest["sha256"].items():
        if name == "agent_search.SYSTEM_PROMPT":
            tree = ast.parse(
                (ROOT / "tools/commentary_rag/agent_search.py").read_bytes()
            )
            (prompt,) = [
                n.value
                for n in tree.body
                if isinstance(n, ast.Assign)
                and any(
                    isinstance(t, ast.Name) and t.id == "SYSTEM_PROMPT"
                    for t in n.targets
                )
            ]
            data = ast.literal_eval(prompt).encode()
        else:
            data = pinned(name).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError(f"Changed measurement input: {name}")
    rankings = read(HERE / "rankings.json")
    baseline = metrics.offline(read(HERE / "offline-inputs.json"), rankings)
    gaps = [q for q, d in baseline.items() if d["beyond_10"]]
    if baseline != read(HERE / "offline.json") or gaps != manifest["gap_questions"]:
        raise ValueError("Offline numbers do not reproduce")
    dry = dry_runs(manifest)
    summary = {
        "status": manifest["status"],
        "planned": len(manifest["cells"]),
        "offline": baseline,
        "offline_totals": {
            "questions": len(baseline),
            "gap_questions": len(gaps),
            "checks": dict(Counter(s for d in baseline.values() for s in d["checks"].values())),
            **{
                k: sum(d[k] for d in baseline.values())
                for k in ("units", "sentences", "fully_found", "beyond_10")
            },
        },
        "dry": dry,
        "dry_usd": round(sum(v["cost_usd"] for v in dry.values()), 6),
    }
    if manifest["status"] == "draft":
        if any((HERE / "answers").glob("*.json")):
            raise ValueError("Counted data before registration")
        return summary
    records = group(manifest, False)
    if any(r.get("failure") or r.get("stop") for r in records):
        raise ValueError(
            "Failures or stops in the record. Do not replace them or claim complete results."
        )
    measured = metrics.aggregate(records)
    if not measured["H1"]["pass"]:
        raise ValueError(f"P1, no decision: {measured['H1']}")
    simple = {r["selection"]: r["answer"] for r in records if r["way"] == "einfach"}
    if metrics.offline(simple, rankings) != baseline:
        raise ValueError("Different baseline in counted answers")
    summary.update(
        counted=measured,
        displayed={q: displayed(answer) for q, answer in simple.items()},
        per_run={r["tag"]: metrics.measure(r) for r in records},
        total_usd=round(summary["dry_usd"] + measured["cost_usd"], 6),
        ratings=sheet.count_current(),
    )
    return summary


if __name__ == "__main__":
    print(json.dumps(recount(), indent=1, ensure_ascii=False))
