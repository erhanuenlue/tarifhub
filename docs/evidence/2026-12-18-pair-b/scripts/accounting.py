"""Requests, attempts and cost per provider of a run record, as e2e-live/live-run.ts `accounting`
counts them. usage: python accounting.py RUN.json [...] (prints JSON per run and the sum)."""
import json
import sys
from pathlib import Path

V2 = json.loads((Path(__file__).resolve().parents[4] / "tools/commentary_rag/judge_v2.json").read_text())


def accounting(r: dict) -> dict:
    accounts = []
    calls, attempts = r.get("calls") or [], r.get("attempts") or []
    counted = sum(1 for c in calls if c.get("counted_input_tokens") is not None)
    accounts.append({"provider": "anthropic" if r["provider"]["route"] == "claude" else r["provider"]["route"],
                     "who": "answering model " + r["provider"]["model"], "requests": len(calls) + counted,
                     "attempts": len(attempts), "failed": 0, "cost_usd": r.get("cost_usd") or 0, "token_counts": counted})
    for j in ((r.get("verification") or {}).get("source_check") or {}).get("judges") or []:
        accounts.append({"provider": str(j["model"]).split("/")[0], "who": "source judge " + j["model"],
                         "requests": j.get("calls") or 0, "attempts": j.get("calls") or 0, "failed": j.get("failed") or 0,
                         "cost_usd": j.get("cost_usd") or 0})
    sc = r.get("second_check") or {}
    if sc.get("mode") and sc["mode"] != "baseline":
        tried = [a for s in sc.get("statements") or [] for a in s.get("attempts") or []]
        accounts.append({"provider": V2["variants"].get(sc["variant"], {}).get("provider", "unknown"),
                         "who": f"second check {sc['variant']} {sc['model']} ({sc['mode']})", "requests": len(tried),
                         "attempts": len(tried), "failed": sum(1 for a in tried if a.get("error")),
                         "cost_usd": sum(a.get("cost_usd") or 0 for a in tried)})
    by = {}
    for a in accounts:
        s = by.setdefault(a["provider"], {"requests": 0, "attempts": 0, "cost_usd": 0.0})
        s["requests"] += a["requests"]
        s["attempts"] += a["attempts"]
        s["cost_usd"] = round(s["cost_usd"] + a["cost_usd"], 6)
    return {"run_id": r["run_id"], "accounts": accounts, "by_provider": by, "total_usd": round(sum(a["cost_usd"] for a in accounts), 6)}


if __name__ == "__main__":
    out = [accounting(json.loads(Path(f).read_text())) for f in sys.argv[1:]]
    total = {}
    for o in out:
        for p, s in o["by_provider"].items():
            t = total.setdefault(p, {"requests": 0, "attempts": 0, "cost_usd": 0.0})
            t["requests"] += s["requests"]
            t["attempts"] += s["attempts"]
            t["cost_usd"] = round(t["cost_usd"] + s["cost_usd"], 6)
    print(json.dumps({"runs": out, "total_by_provider": total, "total_usd": round(sum(o["total_usd"] for o in out), 6)}, indent=1))
