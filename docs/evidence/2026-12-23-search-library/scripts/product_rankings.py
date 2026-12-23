"""Part 4: the product's own rankings in one environment, as search-ways' live/offline.py read them.

Call it with the interpreter of the environment under test, from the repository root, once per
environment, on copies of the stores (opening an index may write to its file):

    HF_HUB_OFFLINE=1 <venv>/bin/python docs/evidence/2026-12-23-search-library/scripts/product_rankings.py \
        --index old=<copy of the store of 20 December> --index new=<store of a fresh import> --out <file>.json

It computes the six product questions' vectors and those of the agent's stored search queries with
the installed library, then ranks every index with the recorded vectors and with the new ones. It
writes only --out: never evidence_queries.json, never a fixture.
"""

import argparse
import json
import os
import sys
from datetime import date
from importlib import metadata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = ROOT / "docs/evidence"
END = "2026-07-01"
QUESTIONS = {
    "pair-a": ["1368.00", "4700.00"],
    "pair-b": ["1012.00", "1745.00"],
    **{p: [p] for p in ("4700.00", "1368.00", "1012.00", "1745.00")},
}
PACKAGES = ("transformers", "tokenizers", "huggingface-hub", "sentence-transformers", "torch")


def agent_queries():
    """Every search the agent wrote in a stored run, once per query and editions, with its files."""
    found = {}

    def walk(node, name):
        if isinstance(node, dict):
            asked = node.get("arguments") if isinstance(node.get("arguments"), dict) else node
            if isinstance(asked.get("query"), str):
                editions = asked.get("editions") or (node.get("record") or {}).get("editions")
                key = (asked["query"], tuple(sorted(editions or [END])))
                found.setdefault(key, set()).add(name)
                return
            for value in node.values():
                walk(value, name)
        elif isinstance(node, list):
            for value in node:
                walk(value, name)

    for path in sorted(EVIDENCE.glob("2026-12-*/**/*.json")):
        if "2026-12-23-search-library" not in path.parts:
            walk(json.loads(path.read_text(encoding="utf-8")), str(path.relative_to(EVIDENCE)))
    return [
        {"query": query, "editions": list(editions), "files": sorted(files)}
        for (query, editions), files in sorted(found.items())
    ]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--index", action="append", required=True, metavar="NAME=STORE")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if args.out.exists():
        raise SystemExit(f"refused: {args.out} exists")
    os.environ["OTEL_EXPORTER_OTLP_ENDPOINT"] = ""
    sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
    import analyst_api as api
    import approval_sheet
    import evidence_queries
    import product_index
    import run_question

    questions = {
        name: api.change_brief.brief_question(positions, date.fromisoformat(END))
        for name, positions in QUESTIONS.items()
    }
    agent = agent_queries()
    e5 = run_question._e5()
    recorded = evidence_queries.load()
    asked = [{"question": q} for q in dict.fromkeys([*questions.values(), *(a["query"] for a in agent)])]
    body = evidence_queries.record(
        e5,
        index_schema=recorded.index_schema,
        index_revision=recorded.index_revision,
        settings_sha256=recorded.settings_sha256,
        asked=asked,
    )
    vectors = {"recorded": recorded, "computed": evidence_queries.Recorded(body)}
    out = {
        "packages": {p: metadata.version(p) for p in PACKAGES},
        "device": e5.provenance["device"],
        "model": {k: e5.provenance[k] for k in ("model", "cache_revision")},
        "questions": {
            name: {
                "query_tokens": vectors["computed"].count(q, "query"),
                "recorded_tokens": recorded.count(q, "query"),
                "vector": vectors["computed"].embed_query(q),
            }
            for name, q in questions.items()
        },
        "agent_queries": [
            a | {"query_tokens": vectors["computed"].count(a["query"], "query"),
                 "vector": vectors["computed"].embed_query(a["query"])}
            for a in agent
        ],
        "indexes": {},
    }
    for spec in args.index:
        name, store = spec.split("=", 1)
        os.environ["TARIFHUB_ANALYST_STORE_URL"] = "sqlite:///" + str(Path(store).resolve())
        inputs = api._evidence_inputs(approval_sheet.COMPARISON, ["4700.00"])
        if inputs["found"] is None or inputs["end"] != END:
            raise SystemExit(f"refused: {name} does not hold the prepared comparison")
        rankings = {}
        for kind, port in vectors.items():
            index = api._open_index(port)
            try:
                settings = {r.revision: r.settings_sha256 for r in index.revisions()}
                retriever = product_index.IndexRetriever(
                    index, inputs["revision"], lock=inputs["approved"].lock
                )

                def rank(query, editions, retriever=retriever):
                    hits = retriever.rank(query, method="hybrid", editions=editions)
                    return [h.passage_id for h in hits]

                rankings[kind] = {n: rank(q, [END]) for n, q in questions.items()}
                if kind == "computed":  # the agent's queries have no recorded vector
                    rankings["agent"] = [rank(a["query"], a["editions"]) for a in agent]
            finally:
                index.close()
        out["indexes"][name] = {
            "revision": inputs["revision"],
            "settings_sha256": settings[inputs["revision"]],
            "passages": {
                pid: [row["text_sha256"], row["passage_key"]]
                for pid, row in sorted(inputs["records"].items())
            },
            "rankings": rankings,
        }
    args.out.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps({"packages": out["packages"], "device": out["device"], "agent_queries": len(agent)}))


if __name__ == "__main__":
    main()
