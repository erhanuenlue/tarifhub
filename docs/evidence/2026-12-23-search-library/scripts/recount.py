"""Recount the page's figures and the rule from record.json. Standard library only, no model:

    python3 docs/evidence/2026-12-23-search-library/scripts/recount.py

Prints the result of points 0 to 4, of the suites and of the native start, then the page's tables, and
fails when a point does not hold or when the page does not carry a table line or a counted statement.
"""

import json
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
RECORD = json.loads((HERE / "record.json").read_text(encoding="utf-8"))
PAGE = HERE.with_name(HERE.name + ".md").read_text(encoding="utf-8")
HIGHER = ("recall5", "recall10", "mrr5", "both_edition_coverage5")
LOWER = ("wrong_edition5", "temporal_errors", "temporal_validity_errors", "temporal_role_errors")
METHODS = {"bm25": "BM25", "dense": "dense (e5)", "hybrid": "hybrid", "hybrid+rerank": "hybrid with reranker"}
MODES = {"edition_filter": "with the edition filter", "all_editions": "over all editions"}


def not_worse(row):
    """Point 2 for one ranking: every metric defined on both sides or on neither, none worse."""
    old, new = row["before"], row["after"]
    for name in old:
        if (old[name] is None) != (new[name] is None):
            return False
        if old[name] is not None and (new[name] < old[name] if name in HIGHER else new[name] > old[name]):
            return False
    return set(old) == set(new) and set(old) <= {*HIGHER, *LOWER}


def versions():
    """Every raw record names the version it was meant to run with."""
    meant = {"before": "5.11.0", "after": "5.25.1"}
    return len(RECORD["raw_records"]) == 10 and all(
        r["transformers"] == meant[r["file"].removesuffix(".json").rsplit("-", 1)[1]] for r in RECORD["raw_records"]
    )


def rule():
    r, given = RECORD["control"], RECORD["input"]
    rows = RECORD["retrieval"] + RECORD["index"]
    combos = [q for q in RECORD["product"]["questions"] if q["environment"] == "after"]
    start = RECORD["native_start"]
    return {
        "versions": versions(),
        "0 control": r["rankings_equal"] == r["rankings"] == 48 and r["metrics_equal"] and r["rows_equal"] == r["rows"] == 16,
        "1 same input": all(given[f"{k}_passages_equal"] for k in ("retrieval", "index", "product"))
        and all(a == b for k in ("case", "product") for a, b in given[f"{k}_question_tokens"].values()),
        "2 not worse": len(RECORD["retrieval"]) == 48 and len(RECORD["index"]) == 232 and all(map(not_worse, rows)),
        "3 recorded results": len({(q["index"], q["vector"], q["question"]) for q in combos}) == 24
        and all(q["same_top10"] for q in combos),
        "4 inherited search": RECORD["inherited"]["after"]["self_check_passed"],
        "5 suites": len(RECORD["suites_after"]) == 3
        and not any(s["failures"] or s["errors"] for s in RECORD["suites_after"].values())
        and RECORD["suites_after"]["commentary"]["skipped"] == 0,
        "5 native start": start["answer_equal"] and start["comparison"][0] == start["comparison"][1],
    }


def statements():
    """The counted statements of the page's running text and of its table of points."""
    r, given, start = RECORD["control"], RECORD["input"], RECORD["native_start"]
    suites, fetched = RECORD["suites_after"], start["download_after"]
    earlier = [sum(c[k] for c in r["same_as_record_of_20_december"]) for k in ("equal", "rankings")]
    skipped = [why for s in suites.values() for why in s["skipped_because"]]
    server = sum("Postgres" in why for why in skipped)
    base, query = (tuple(f"{float(x):.3f}" for x in pair) for pair in RECORD["inherited"]["after"]["metrics"])
    words = {1: "one", 5: "five", 8: "eight", 10: "ten"}
    cards, sentences, passages = (start[k][1] for k in ("cards", "commentary_sentences", "search_passages"))
    yield f"{r['rankings_equal']} of {r['rankings']} recorded rankings with the same scores and metrics"
    yield f"{r['rows_equal']} of {r['rows']} rows of 3 December"
    yield f"{earlier[0]} of {earlier[1]} rankings of the [record of 20 December]"
    yield (f"{given['retrieval_passages'][1]} passages of the first measurement, {given['index_passages'][1]} of the "
           f"second and {given['product_passages'][1]} of the product index")
    yield f"MRR@5 {base[0]} and Recall@5 {base[1]} with the passage prefix, {query[0]} and {query[1]} with the query prefix"
    yield f"commentary suite {suites['commentary']['tests']:,} tests passed, none skipped".replace(",", " ", 1)
    yield (f"ingestion {suites['ingestion']['tests']} and serving {suites['serving']['tests']} tests, none failed, "
           f"{suites['ingestion']['skipped']} and {suites['serving']['skipped']} skipped "
           f"({words[server]} need a PostgreSQL server, {words[len(skipped) - server]} a Linux file system)")
    yield f"fetched {fetched['originals']} originals and {fetched['model_files']} model files"
    yield f"the comparison `{start['comparison'][1][:12]}`"
    yield (f"{words[cards - sentences]} value, {words[sentences]} approved commentary sentences and "
           f"{words[passages]} ranked passages")


def mean(rows, side, name):
    values = [r[side][name] for r in rows if r[side][name] is not None]
    return f"{sum(values) / len(values):.3f}"


def table():
    """One line per search, method and version: six cases with expected passages, commentaries only."""
    for mode, words in MODES.items():
        for method, label in METHODS.items():
            rows = [r for r in RECORD["index"]
                    if (r["mode"], r["method"], r["roles"]) == (mode, method, ["kommentar"])]
            for side, version in (("before", "5.11.0"), ("after", "5.25.1")):
                scored = [r for r in rows if r[side]["wrong_edition5"] is not None]
                wrong = sum(r[side]["wrong_edition5"] for r in scored)
                of = sum(min(5, r["passages"]) for r in scored)
                figures = " | ".join(mean(rows, side, m) for m in ("recall5", "recall10", "mrr5"))
                yield f"| {label}, {words} | {version} | {figures} | {wrong} of {of} |"


def counts():
    """The lines of the page that report how much was identical."""
    def same(rows):
        return f"{sum(r['same_order'] for r in rows)} of {len(rows)}"

    product = [q for q in RECORD["product"]["questions"] if q["environment"] == "after"]
    agent = RECORD["product"]["agent_queries"]
    yield f"| Full rankings of the first measurement | {same(RECORD['retrieval'])} |"
    yield f"| Top tens of the second measurement | {same(RECORD['index'])} |"
    yield f"| Full rankings of the product questions, against the record of 21 December | {same(product)} |"
    for name in ("old", "new"):
        yield (f"| Agent's stored search queries on the {name} index, full rankings "
               f"| {same([a[f'{name}_index'] for a in agent])} |")
    for name, v in RECORD["vectors"].items():
        yield f"| Vectors, {name} | {v['identical']} of {v['vectors']} |"
    for name, s in RECORD["scores"].items():
        yield f"| Largest difference of a {name} score | {s['largest_difference']} in {s['pairs']} pairs |"


def main():
    points = rule()
    for name, holds in points.items():
        print(f"{name}: {'holds' if holds else 'FAILS'}")
    lines = [*table(), *counts()]
    print("\n".join(lines))
    text = " ".join(PAGE.split())
    missing = [line for line in lines if line not in PAGE.splitlines()]
    missing += [said for said in statements() if said not in text]
    if missing or not all(points.values()):
        raise SystemExit("not on the page:\n" + "\n".join(missing))


if __name__ == "__main__":
    main()
