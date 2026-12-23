"""Build record.json from the raw records of both environments. Local only: the raw records of the
passage index name locked parts of the split, so they stay outside the repository.

    python3 docs/evidence/2026-12-23-search-library/scripts/collect.py <folder with the raw records>

The folder holds, for before and after: retrieval-<x>.json (run_eval.py), index-record-<x>.json and
index-<x>.db (run_index_eval.py), product-<x>.json (product_rankings.py), inherited-<x>.json and .txt
(inherited_search.py), start-<x>.json (the native start's answers); and for after alone
suite-<name>-after.xml (pytest's report) and provision-after.json (the native start's download).
Nothing of an older edition leaves it but counts and metrics.
"""

import hashlib
import json
import re
import sqlite3
import sys
import xml.etree.ElementTree as ElementTree
from array import array
from datetime import UTC, datetime
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
ROOT = HERE.parents[2]
TOOL = ROOT / "tools/commentary_rag"
METRICS = ("recall5", "recall10", "mrr5", "both_edition_coverage5", "wrong_edition5")
ERRORS = ("errors", "validity_errors", "role_errors")
SIDES = ("before", "after")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def first_difference(a, b):
    """The first rank (from 1) at which two rankings differ, or None."""
    if a == b:
        return None
    return next((n for n, (x, y) in enumerate(zip(a, b), 1) if x != y), min(len(a), len(b)) + 1)


def pair(before, after):
    where = first_difference(before, after)
    return {"passages": len(before), "same_order": where is None, "first_difference": where}


def largest(pairs):
    """Over pairs of vectors: how many, how many bit-identical, the largest difference of one
    component and the largest cosine distance."""
    count = same = 0
    component = distance = 0.0
    for a, b in pairs:
        count += 1
        same += list(a) == list(b)
        component = max(component, max(abs(x - y) for x, y in zip(a, b, strict=True)))
        dot = sum(x * y for x, y in zip(a, b, strict=True))
        size = (sum(x * x for x in a) * sum(y * y for y in b)) ** 0.5
        distance = max(distance, 1 - dot / size)
    return {"vectors": count, "identical": same, "largest_component_difference": component,
            "largest_cosine_distance": max(distance, 0.0)}


def stored(path, prefix=""):
    """Every passage vector of an index file by its text's hash, as float32."""
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        rows = db.execute(f"SELECT indexed_sha256, vector FROM {prefix}embedding").fetchall()
    out = {}
    for key, blob in rows:
        out[key] = array("f")
        out[key].frombytes(blob)
    return out


def passages(path):
    """Every passage of a development index: locator, text hash, token count, key."""
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        return sorted(db.execute("SELECT locator, indexed_sha256, tokens, passage_key FROM passage"))


def retrieval(records):
    """The 48 rankings of run_eval.py with Recall@10 from the full ranking."""
    rows = {side: {(r["case"], r["mode"], r["method"]): r for r in rec["runs"]} for side, rec in records.items()}
    scores = {side: {(s["case"], s["mode"], s["method"]): s for s in rec["scores"]} for side, rec in records.items()}
    covers = {side: {c["id"]: [set(e["covering_passages"]) for e in c["evidence"]] for c in rec["cases"]}
              for side, rec in records.items()}
    out = []
    for key in rows["before"]:
        ids = {side: [p for p, _ in rows[side][key]["ranking"]] for side in SIDES}
        row = dict(zip(("case", "mode", "method"), key)) | {"roles": ["kommentar"]}
        for side in SIDES:
            s, items = scores[side][key], covers[side][key[0]]
            row[side] = {
                "recall5": s["evidence_recall"],
                "recall10": sum(1 for c in items if c & set(ids[side][:10])) / len(items) if items else None,
                "mrr5": s["mrr"],
                "both_edition_coverage5": s["both_edition_coverage"],
                "wrong_edition5": s["wrong_edition"],
            }
        out.append(row | pair(ids["before"], ids["after"]))
    return out


def index(records):
    """The 232 top tens of run_index_eval.py: metrics and order, no passage ID."""
    out, scores = [], {}
    for old, new in zip(records["before"]["measurements"], records["after"]["measurements"], strict=True):
        assert old["roles"] == new["roles"]
        later = {(r["case"], r["mode"], r["method"]): r for r in new["runs"]}
        for a in old["runs"]:
            key = (a["case"], a["mode"], a["method"])
            b = later[key]
            row = dict(zip(("case", "mode", "method"), key)) | {"roles": old["roles"]}
            for side, r in zip(SIDES, (a, b)):
                row[side] = {m: r[m] for m in METRICS} | {
                    f"temporal_{e}": None if r["temporal"] is None else r["temporal"][e] for e in ERRORS
                }
            out.append(row | pair(*([h["locator"] for h in r["hits"]] for r in (a, b))))
            theirs = {h["locator"]: h["scores"] for h in b["hits"]}
            for h in a["hits"]:
                for name, value in h["scores"].items():
                    other = (theirs.get(h["locator"]) or {}).get(name)
                    if isinstance(value, float) and isinstance(other, float):
                        seen = scores.setdefault(name, {"pairs": 0, "largest_difference": 0.0})
                        seen["pairs"] += 1
                        seen["largest_difference"] = max(seen["largest_difference"], abs(value - other))
    return out, scores


def control(before, index_before):
    """Point 0: the recorded 48 rankings, and the 16 rows as the page of 3 December prints them."""
    record = read(TOOL / "results/2026-11-14-retrieval-corrected.json")
    keyed = {(r["case"], r["mode"], r["method"]): r["ranking"] for r in record["runs"]}
    ids = [[p for p, _ in r["ranking"]] == [p for p, _ in keyed[(r["case"], r["mode"], r["method"])]]
           for r in before["runs"]]
    page = (ROOT / "docs/evidence/2026-12-03-z1-passage-index.md").read_text(encoding="utf-8")
    printed = set(re.findall(r"^\| (?:bm25|dense|hybrid|hybrid\+rerank) \| \w+ \| .*\|$", page, re.M))
    mean = lambda v: "n/a" if v is None else f"{v:.3f}"  # noqa: E731
    summary = next(m for m in index_before["measurements"] if m["roles"] == ["kommentar"])["summary"]
    ours = {
        f"| {s['method']} | {s['mode']} | {mean(s['recall5'])} ({s['recall5_cases']}) | {mean(s['recall10'])} "
        f"| {mean(s['mrr5'])} | {mean(s['both_edition_coverage5'])} ({s['both_edition_coverage5_cases']}) "
        f"| {s['wrong_edition5']}/{s['wrong_edition5_of']} | {s['temporal_errors']}/{s['temporal_hits']} "
        f"= {mean(s['temporal_error_rate'])} | {s['temporal_validity_errors']} | {s['temporal_role_errors']} |"
        for s in summary
    }
    return {
        "rankings": len(ids), "rankings_equal": sum(ids),
        "scores_equal": sum(r["ranking"] == keyed[(r["case"], r["mode"], r["method"])] for r in before["runs"]),
        "metrics_equal": before["scores"] == record["scores"] and before["summary"] == record["summary"],
        "rows": len(printed), "rows_equal": len(printed & ours),
        "same_as_record_of_20_december": [
            {"roles": c["roles"], "rankings": c["rankings"], "equal": c["equal"], "scores_equal": c["scores_equal"]}
            for c in index_before["comparison_to_same_as"]
        ],
    }


def product(records):
    """Point 3 and the agent's queries: the full rankings of 31 July passages, against the recorded ones."""
    recorded = read(ROOT / "docs/evidence/2026-12-21-search-ways/rankings.json")
    out = {"questions": [], "agent_queries": []}
    for side in SIDES:
        for name, held in records[side]["indexes"].items():
            for kind in ("recorded", "computed"):
                for q, ids in held["rankings"][kind].items():
                    out["questions"].append(
                        {"environment": side, "index": name, "vector": kind, "question": q,
                         "same_top10": ids[:10] == recorded[q][:10]} | pair(recorded[q], ids))
    before, after = records["before"], records["after"]
    for n, (a, b) in enumerate(zip(before["agent_queries"], after["agent_queries"], strict=True)):
        assert (a["query"], a["editions"]) == (b["query"], b["editions"])
        base = before["indexes"]["old"]["rankings"]["agent"][n]
        row = {k: a[k] for k in ("query", "editions", "files")}
        row["tokens"] = [a["query_tokens"], b["query_tokens"]]
        for name, held in after["indexes"].items():
            ids = held["rankings"]["agent"][n]
            row[f"{name}_index"] = {"same_top10": ids[:10] == base[:10]} | pair(base, ids)
        out["agent_queries"].append(row)
    return out


def answer(start):
    """The evidence answer with its search without what a new request always changes."""
    body = json.loads(json.dumps(start["search"][1]))
    body.pop("answer_id")
    body.pop("created_at")
    return body


def suite(path):
    """The counts of one pytest report, and why its tests were skipped."""
    root = ElementTree.parse(path).getroot()
    totals = next(root.iter("testsuite"))
    return {k: int(totals.get(k)) for k in ("tests", "failures", "errors", "skipped")} | {
        "skipped_because": sorted(node.get("message") for node in root.iter("skipped"))
    }


def download(provision):
    """What the native start fetched into an empty copy and an empty model cache."""
    return {
        "originals": sum(f["action"] == "downloaded" for f in provision["originals"]),
        "model_files": provision["e5"]["downloaded"],
        "offline": provision["offline"],
    }


def main():
    raw = Path(sys.argv[1])
    load = lambda name: {side: read(raw / f"{name}-{side}.json") for side in SIDES}  # noqa: E731
    first, second, prod, start = load("retrieval"), load("index-record"), load("product"), load("start")
    index_rows, scores = index(second)
    stores = {side: passages(raw / f"index-{side}.db") for side in SIDES}
    vectors = {side: stored(raw / f"index-{side}.db") for side in SIDES}
    assert set(vectors["before"]) == set(vectors["after"])
    held = {side: stored(raw / f"store-{side}.db", "analyst_index_v3_") for side in SIDES}
    assert set(held["before"]) == set(held["after"])
    fixtures = {side: read(raw / f"inherited-{side}.json") for side in SIDES}
    inherited = {side: (raw / f"inherited-{side}.txt").read_text(encoding="utf-8") for side in SIDES}
    asked = {side: [q["vector"] for q in prod[side]["questions"].values()]
             + [q["vector"] for q in prod[side]["agent_queries"]] for side in SIDES}
    cards = {side: [c for b in answer(start[side])["positions"] for c in b["elements"]] for side in SIDES}
    record = {
        "schema": "search-library/1",
        "environments": {
            side: {"packages": second[side]["environment"]["packages"], "device": second[side]["environment"]["e5"]["device"],
                   "python": second[side]["environment"]["python"], "platform": second[side]["environment"]["platform"],
                   "e5": second[side]["environment"]["e5"]["cache_revision"], "reranker": second[side]["reranker"]["id"],
                   "recorded_at": {"retrieval": first[side]["run"]["recorded_at"], "index": second[side]["recorded_at"]},
                   "git_head": first[side]["run"]["environment"]["git_head"]}
            for side in SIDES
        },
        "raw_records": [
            {"file": f"{name}-{side}.json", "transformers": version,
             "written_at": datetime.fromtimestamp((raw / f"{name}-{side}.json").stat().st_mtime, UTC).isoformat(timespec="seconds"),
             "sha256": hashlib.sha256((raw / f"{name}-{side}.json").read_bytes()).hexdigest()}
            for side in SIDES
            for name, version in (
                ("retrieval", first[side]["run"]["environment"]["packages"]["transformers"]),
                ("index-record", second[side]["environment"]["packages"]["transformers"]),
                ("product", prod[side]["packages"]["transformers"]),
                ("inherited", re.search(r"^transformers (\S+)$", inherited[side], re.M)[1]),
                ("start", start[side]["packages"]["transformers"]),
            )
        ],
        "control": control(first["before"], second["before"]),
        "input": {
            "retrieval_passages": [len(first[s]["passages"]) for s in SIDES],
            "retrieval_passages_equal": first["before"]["passages"] == first["after"]["passages"],
            "index_passages": [len(stores[s]) for s in SIDES],
            "index_passages_equal": stores["before"] == stores["after"],
            "product_passages": [len(passages_of(raw / f"store-{s}.db")) for s in SIDES],
            "product_passages_equal": passages_of(raw / "store-before.db") == passages_of(raw / "store-after.db"),
            "case_question_tokens": {
                c: [first[s]["run"]["token_counts"]["queries"][c] for s in SIDES]
                for c in first["before"]["run"]["token_counts"]["queries"]
            },
            "product_question_tokens": {
                q: [prod[s]["questions"][q]["query_tokens"] for s in SIDES] for q in prod["before"]["questions"]
            },
            "settings_sha256": {
                "index": [second[s]["settings_sha256"] for s in SIDES],
                "product": [prod["after"]["indexes"][n]["settings_sha256"] for n in ("old", "new")],
            },
        },
        "retrieval": retrieval(first),
        "index": index_rows,
        "scores": scores,
        "vectors": {
            "development index": largest((vectors["before"][k], vectors["after"][k]) for k in vectors["before"]),
            "product index": largest((held["before"][k], held["after"][k]) for k in held["before"]),
            "product questions and agent queries": largest(zip(asked["before"], asked["after"], strict=True)),
            "inherited search": largest(
                (a[k], b[k]) for part, keys in (("passages", ("vec",)), ("queries", ("query_vec", "baseline_vec")))
                for a, b in zip(fixtures["before"][part], fixtures["after"][part], strict=True) for k in keys),
        },
        "product": product(prod),
        "inherited": {
            side: {"self_check_passed": "SELF-CHECK PASSED" in inherited[side],
                   "metrics": re.findall(r"MRR@5=([\d.]+) recall@5=([\d.]+)", inherited[side]),
                   "ranks": re.findall(r"expected \S+\s+rank (\S+)", inherited[side])}
            for side in SIDES
        },
        "native_start": {
            "comparison": [start[s]["comparisons_key"] for s in SIDES],
            "answer_equal": answer(start["before"]) == answer(start["after"]),
            "cards": [len(cards[s]) for s in SIDES],
            "commentary_sentences": [sum(c["kind"] == "commentary" for c in cards[s]) for s in SIDES],
            "search_passages": [len(answer(start[s])["search"]["runs"][0]["ranks"]) for s in SIDES],
            "download_after": download(read(raw / "provision-after.json")),
        },
        "suites_after": {n: suite(raw / f"suite-{n}-after.xml") for n in ("commentary", "ingestion", "serving")},
    }
    (HERE / "record.json").write_text(dump(record) + "\n", encoding="utf-8")


def dump(node, depth=0):
    """JSON with one line per row of a list, so a diff shows which ranking changed."""
    pad = " " * (depth + 1)
    if isinstance(node, dict) and depth < 2:
        inner = [f"{pad}{json.dumps(k)}: {dump(v, depth + 1)}" for k, v in node.items()]
        return "{\n" + ",\n".join(inner) + "\n" + " " * depth + "}"
    if isinstance(node, list) and node and isinstance(node[0], dict):
        return "[\n" + ",\n".join(pad + json.dumps(v, ensure_ascii=False) for v in node) + "\n" + " " * depth + "]"
    return json.dumps(node, ensure_ascii=False)


def passages_of(path):
    with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as db:
        return sorted(db.execute(
            "SELECT locator, indexed_sha256, tokens, passage_key FROM analyst_index_v3_passage"))


if __name__ == "__main__":
    main()
