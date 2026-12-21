"""Generate the draft or final registration from the checked checkout, offline run and native routes."""

import argparse
import hashlib
import json
import random
import subprocess
import sys
from urllib.request import urlopen

if __package__:
    from .prepare import COMPARISON, DATES, HERE, QUESTIONS, ROOT, SCRATCH, save, sha
else:
    from prepare import COMPARISON, DATES, HERE, QUESTIONS, ROOT, SCRATCH, save, sha

SEED = 20261221


def order():
    rng = random.Random(SEED)
    cells = []
    for route in ("local", "claude"):
        for n in (1, 2, 3):
            questions = list(QUESTIONS)
            rng.shuffle(questions)
            for q in questions:
                for way in ("agent", "einfach") if n == 2 else ("einfach", "agent"):
                    cells.append(
                        {
                            "id": f"S{len(cells) + 1:02}",
                            "round": n,
                            "route": route,
                            "selection": q,
                            "way": way,
                            "order": "fest",
                        }
                    )
    return cells


def get(port, path):
    with urlopen(f"http://127.0.0.1:{port}/{path}", timeout=15) as response:
        return json.load(response)


def manifest(status):
    sys.path.insert(0, str(ROOT / "tools/commentary_rag"))
    import analyst_api as api

    cfg = api.generation.Config(effort=api.CLAUDE_EFFORTS[0])
    local = api.local_provider.AGENT_DEFAULT_MODEL
    if (local, cfg.model) != ("qwen3:4b-instruct-2507-q4_K_M", "claude-opus-5-5"):
        raise ValueError("unexpected provider defaults")
    model = next(x for x in get(11434, "api/tags")["models"] if x["name"] == local)
    routes = {
        "local": {
            "api_port": 8095,
            "console_port": 3095,
            "model": local,
            "effort": None,
            "ollama": get(11434, "api/version")["version"],
            "digest": model["digest"],
        },
        "claude": {
            "api_port": 8094,
            "console_port": 3094,
            "model": cfg.model,
            "effort": cfg.effort,
            "max_tokens": cfg.max_tokens,
            "limit_usd": 25,
        },
    }
    files = [
        "docs/evidence/2026-12-20-evidence-answer/approvals.json",
        "tools/commentary_rag/evidence_queries.json",
        "services/ingestion/uv.lock",
        "apps/tarifguard/package-lock.json",
        "tools/commentary_rag/pricing.json",
    ]
    vectors = json.loads((ROOT / files[1]).read_bytes())
    for route in routes.values():
        for port, path in [
            (route["api_port"], "api/v1/comparisons"),
            (route["console_port"], "api/analyst/comparisons"),
        ]:
            row = next(c for c in get(port, path) if c["comparison_key"] == COMPARISON)
            index = row["summary"]["index"]
            if (
                (row["from_edition"], row["to_edition"]) != DATES
                or index["coverage"]["kind"] != "development"
                or (index["schema"], index["revision"])
                != (vectors["index_schema"], vectors["index_revision"])
            ):
                raise ValueError("wrong comparison")
    baseline = json.loads((HERE / "offline.json").read_bytes())
    if set(baseline) != QUESTIONS.keys():
        raise ValueError("incomplete baseline")
    return {
        "schema": "search-ways-manifest/1",
        "status": status,
        "seed": SEED,
        "code_revision": subprocess.check_output(
            ["git", "rev-parse", "HEAD"], text=True
        ).strip(),
        "sha256": {
            **{f: sha(ROOT / f) for f in files},
            "agent_search.SYSTEM_PROMPT": hashlib.sha256(
                api.agent_search.SYSTEM_PROMPT.encode()
            ).hexdigest(),
            **{
                f: sha(HERE / f)
                for f in ("offline.json", "offline-inputs.json", "rankings.json")
            },
        },
        "store_sha256": {f: sha(SCRATCH / "inst" / f) for f in ("store.db", "al.db")},
        "store_origin": "agent-live-runs-2026-12-20/inst, separate copies",
        "comparison": COMPARISON,
        "editions": DATES,
        "index": {
            k: vectors[k]
            for k in ("index_schema", "index_revision", "settings_sha256", "model")
        },
        "page": "/change-analyst",
        "questions": QUESTIONS,
        "routes": routes,
        "gap_questions": [q for q in QUESTIONS if baseline[q]["beyond_10"]],
        "hypotheses": {
            "H1": "Every revision 2 and its rendered units equal local simple round 1 for that question, across ways, rounds and routes. Ignore only answer_id and created_at. One difference refutes H1.",
            "H2": "On each route, for every question with a gap in the simple top 10, at least two of three agent runs increase the number of fully found sentences.",
            "H3": "Zero additional requests in every run where the initial ten already cover all shown sentences. Refutation expected after #224.",
            "H4": "Time and cost, descriptive only.",
        },
        "metrics": {
            "M1": "Compare the complete answer body including status, sources and order plus all rendered cards. Count matching simple and agent runs separately.",
            "M2": "Erhan's unsupported shown units per question, separate source-bearing units and notices/checks. Reuse #227 only for identical wording, source and addressed positions.",
            "M3": "Part C marked fehlt in der Antwort over rated rows of each hidden origin, per question and route. One row per question/passage. Share simple top 10 across routes and attribute agent-only rows to the routes that found them.",
            "M4": "All displayed units by kind, check states, Erhan's vollständig and brauchbar per question.",
            "M5": "One displayed commentary approval per question, all segment IDs needed. Recall@10 initially and after union with up to two more top tens. MRR of first hit of any part, zero if missing, concatenate rank slots in order including repeats. Report first complete rank in the unsliced simple ranking for Z-36.",
            "M6": "Executed searches (0/1/2), requests and refusals separately. Necessary if an evidence gap still exists immediately before that search, unnecessary otherwise. Missed if the model ends voluntarily with a gap and capacity left. Success counted separately.",
            "M7": "Per run USD from priced step usage (local zero), token counts, sum of API durations for both POSTs, client from navigation to done. Median and range by route, question and way.",
            "M8": "Compare executed searches, fully found counts and sets of all returned IDs across the three agent runs.",
        },
        "rating": "Erhan only, no judge. A new units, carry-over separate. B all questions. C outside shown units including displayed bridges, Herkunft verdeckt, seeded shuffle. Include all agent-only rows, ask above 40 before generation, sample simple rows to 60 total, report fractions.",
        "decision": {
            "if_H1_fails": "P1, stop with both bodies. No decision.",
            "if_H1_holds": "Keep Einfache Suche as default and Agent selectable. Its searches cannot change the displayed answer. Report H2/M3/M5 and M7 per route.",
            "future_only": "Only after approved new passages can enter the answer. Require on each route H2 on every gap question, H3, no technical failures in three rounds and at least one agent-only passage rated fehlt in der Antwort. No change now.",
            "limits": "Six development questions, one comparison, one local model, fixed order. No new questions, model ordering or separate model-written comparison page.",
        },
        "guard": {
            "usd_including_dry": 25,
            "consecutive_technical_failures_per_route": 3,
            "stop": "H1 mismatch, unexpected model, counted mock, budget or failure streak. One run at a time. No automatic retry or additional counted run. Keep each failed attempt.",
            "labels": {"agent": "LIVE", "einfach": "ohne Modell", "dry": "excluded"},
        },
        "dry": [
            {
                "id": f"dry-{i}",
                "route": r,
                "selection": "pair-a",
                "way": w,
                "order": "fest",
                "round": 0,
            }
            for i, (r, w) in enumerate(
                [("local", "einfach"), ("local", "agent"), ("claude", "agent")], 1
            )
        ],
        "schedule": "Python Random(seed), shuffle the original six anew per round, one continuous stream. Within question simple first except round 2.",
        "cells": order(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("status", choices=["draft", "registered"])
    args = parser.parse_args()
    if any((HERE / "answers").glob("*.json")):
        raise SystemExit("counting has started")
    save(HERE / "manifest.json", manifest(args.status))
