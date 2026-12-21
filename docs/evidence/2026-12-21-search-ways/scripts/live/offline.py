"""Rebuild the full development rankings before counting, using recorded vectors only."""

import json
import os
import shutil
import sys
from datetime import date

from prepare import (
    COMPARISON,
    DATES,
    HERE,
    QUESTIONS,
    ROOT,
    SCRATCH,
    originals,
    save,
    sha,
)


def setup():
    target = SCRATCH / "offline"
    target.mkdir(exist_ok=True)
    for name, variable in (
        ("al.db", "TARIFHUB_DB_URL"),
        ("store.db", "TARIFHUB_ANALYST_STORE_URL"),
    ):
        shutil.copyfile(SCRATCH / "inst" / name, target / name)
        os.environ[variable] = "sqlite:///" + str(target / name)
    os.environ.update(
        HF_HUB_OFFLINE="1",
        OTEL_EXPORTER_OTLP_ENDPOINT="",
        TARIFHUB_ANALYST_CACHE=str(target / "cache"),
        TARIFHUB_ANALYST_RUNS=str(target),
    )
    for p, digest in originals().items():
        if sha(ROOT / p) != digest:
            raise ValueError(f"hash mismatch {p}")
    sys.path[:0] = [str(HERE / "scripts"), str(ROOT / "tools/commentary_rag")]


def main():
    setup()
    import analyst_api as api
    import metrics

    vectors = api.evidence_queries.load()
    index = api._open_index(vectors)
    answers, ranks, passages = {}, {}, {}
    try:
        for selection, requested in QUESTIONS.items():
            positions = sorted(requested)
            inputs = api._evidence_inputs(COMPARISON, positions)
            if (inputs["start"], inputs["end"]) != DATES or inputs[
                "revision"
            ] != vectors.index_revision:
                raise ValueError("wrong comparison or revision")
            search = api._evidence_ranks(positions, inputs)
            answer = api._evidence(
                "ea-0000000000000000", 2, COMPARISON, positions, inputs, search
            )
            query = api.change_brief.brief_question(
                positions, date.fromisoformat(DATES[1])
            )
            retrieval = api.product_index.IndexRetriever(
                index, inputs["revision"], lock=inputs["approved"].lock
            )
            ids = [
                h.passage_id
                for h in retrieval.rank(query, method="hybrid", editions=[DATES[1]])
            ]
            if [r.passage_id for r in search.runs[0].ranks] != ids[:10]:
                raise ValueError("different initial ranks")
            for pid in ids:
                row = inputs["records"][pid]
                if row["edition"] != DATES[1]:
                    raise ValueError("wrong edition")
                passages[pid] = {
                    "text": row["text"],
                    "page": row["page"],
                    "bag_url": row["source_url"],
                    "document_sha256": row["document_sha256"],
                }
            ranks[selection] = ids
            answers[selection] = {
                k: answer[k]
                for k in ("revision", "positions", "pair", "notices", "search")
            }
            save(SCRATCH / "offline" / f"{selection}.json", answer)
            # Keep the minimum of each offline body needed to recount the baseline before LIVE runs.
            for block in answer["positions"] + (
                [answer["pair"]] if answer["pair"] else []
            ):
                block["elements"] = [
                    {
                        "kind": c["kind"],
                        "approval": c["approval"],
                        "segments": [
                            {"passage_id": s["passage_id"]} for s in c["segments"]
                        ],
                    }
                    if c["kind"] == "commentary"
                    else {"kind": c["kind"]}
                    for c in block["elements"]
                ]
    finally:
        index.close()
    result = metrics.offline(answers, ranks)
    save(HERE / "offline-inputs.json", answers)
    save(HERE / "rankings.json", ranks)
    save(HERE / "offline.json", result)
    save(SCRATCH / "passages.json", passages)
    for name, item in result.items():
        print(name, json.dumps(item, ensure_ascii=False))


if __name__ == "__main__":
    main()
