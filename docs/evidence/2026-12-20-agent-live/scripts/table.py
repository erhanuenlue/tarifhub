"""Prints the table of the twelve live answers from the saved files, as the evidence page shows it.

    python3 docs/evidence/2026-12-20-agent-live/scripts/table.py

Per cell of ``manifest.json``: path, route, way, the model's searches (run / asked), the model's
tokens (input / output, every step summed), the measured cost of the answering or ordering model
and of the comparison page's judges, and the time from the question to the shown answer.
"""

from __future__ import annotations

import json
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
ROUTES = {"claude": "Claude API", "local": "lokal"}


def product(saved: dict) -> dict:
    steps, searches, cost, complete = [], "-", 0.0, True
    for key, served in saved["served"].items():
        body = served["body"] or {}
        if key.endswith("/agent"):
            searches = f"{body['model_searches']} / {body['model_requests']}"
        if key.endswith(("/agent", "/order")):
            steps += body["steps"]
            cost += body["cost_usd"]
            complete &= body["cost_complete"]
    tokens = (sum(s["input_tokens"] or 0 for s in steps), sum(s["output_tokens"] or 0 for s in steps))
    return {"searches": searches, "steps": len(steps), "tokens": tokens, "model_usd": cost, "judges_usd": 0.0,
            "complete": complete, "seconds": saved["elapsed_ms"] / 1000}


def comparison(saved: dict) -> dict:
    accounts = saved["accounting"]["accounts"]
    model = accounts[0]["cost_usd"]
    usage = saved["usage"]
    return {"searches": "-", "steps": usage["calls"], "tokens": (usage["input_tokens"], usage["output_tokens"]),
            "model_usd": model, "judges_usd": round(saved["accounting"]["total_usd"] - model, 6), "complete": True,
            "seconds": saved["elapsed_ms"] / 1000}


def main() -> None:
    manifest = json.loads((HERE / "manifest.json").read_text(encoding="utf-8"))
    rows = [
        "| Zelle | Weg | Route | Suchweg | Nachsuchen (ausgeführt / Aufträge) | Modellschritte | Tokens ein / aus "
        "| Kosten Modell (USD) | Kosten Prüfmodelle (USD) | Zeit (s) |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    totals = {"model_usd": 0.0, "judges_usd": 0.0}
    for cell in manifest["cells"]:
        saved = json.loads((HERE / "answers" / f"{cell['id']}.json").read_text(encoding="utf-8"))
        row = product(saved) if cell["path"] == "produkt" else comparison(saved)
        totals["model_usd"] += row["model_usd"]
        totals["judges_usd"] += row["judges_usd"]
        way = {"einfach": "Einfache Suche", "agent": "Agent"}.get(cell["search_way"], cell["search_way"])
        path = "Belegantwort" if cell["path"] == "produkt" else "Vergleichsweg"
        cost = f"{row['model_usd']:.6f}" + ("" if row["complete"] else " (unvollständig)")
        rows.append(
            f"| {cell['id']} | {path}, Paar {cell['pair']} | {ROUTES[cell['route']]} | {way} | {row['searches']} "
            f"| {row['steps']} | {row['tokens'][0]} / {row['tokens'][1]} | {cost} | {row['judges_usd']:.6f} "
            f"| {row['seconds']:.1f} |"
        )
    print("\n".join(rows))
    print()
    print(f"Summe Modell USD {totals['model_usd']:.6f}, Prüfmodelle USD {totals['judges_usd']:.6f}, "
          f"zusammen USD {totals['model_usd'] + totals['judges_usd']:.6f}")


if __name__ == "__main__":
    main()
