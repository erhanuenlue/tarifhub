"""Counts of part G per run, from the API's run records only (the plan's definitions, fixed before
the first run). usage: python smoke_count.py <tries.json> <runs dir> [...pairs] > counts.json"""

import json
import re
import sys
from pathlib import Path

# a number, date or position number, in the closed forms the plan names
TOKEN = re.compile(
    r"\b\d{4}\.\d{2}\b"  # a position number
    r"|\b\d{1,2}\.\d{1,2}\.\d{4}\b"  # 01.02.2026
    r"|\b\d{1,2}\. (?:Januar|Februar|März|April|Mai|Juni|Juli|August|September|Oktober|November|Dezember) \d{4}\b"
    r"|\b\d+[.,]\d+\b"  # 21.6, 0,5
)
FORM = re.compile(r"Satz in fester Form: «(.+?)»")
MONTHS = ["Januar", "Februar", "März", "April", "Mai", "Juni", "Juli", "August", "September", "Oktober", "November", "Dezember"]


def tokens(text: str) -> list[str]:
    return TOKEN.findall(text)


def spellings(token: str) -> set[str]:
    """The token and its equal spellings: a date as «01.02.2026», «1.2.2026» or «1. Februar 2026»
    (a passage that prints one prints the date; the review of 3c38128..0960bab), a decimal comma."""
    numeric = re.fullmatch(r"(\d{1,2})\.(\d{1,2})\.(\d{4})", token)
    long = re.fullmatch(r"(\d{1,2})\. (\S+) (\d{4})", token)
    if numeric:
        d, m, y = map(int, numeric.groups())
    elif long and long.group(2) in MONTHS:
        d, m, y = int(long.group(1)), MONTHS.index(long.group(2)) + 1, int(long.group(3))
    else:
        return {token, token.replace(",", ".")}
    return {f"{d:02d}.{m:02d}.{y}", f"{d}.{m}.{y}", f"{d}. {MONTHS[m - 1]} {y}", f"{d:02d}. {MONTHS[m - 1]} {y}"}


def printed(token: str, texts: list[str]) -> bool:
    return any(re.search(r"(?<![\d.])" + re.escape(s) + r"(?!\d)", t) for s in spellings(token) for t in texts)


def count(record: dict) -> dict:
    claims = record["answer"]["claims"] if record.get("answer") else []
    cut = {p["passage_id"]: p for p in record["passages"]}
    gate = {(s["where"], s["index"]): s for s in record["gate"]["statements"]}
    facts = record["evidence"].get("facts") or ""
    forms = FORM.findall(facts)
    rows = []
    for i, c in enumerate(claims):
        cited = [cut[p]["text"] for p in c["citations"] if p in cut]
        foreign = [t for t in tokens(c["text"]) if not printed(t, cited)]
        s = gate.get(("claims", i), {})
        rows.append({
            "index": i, "text": c["text"], "citations": c["citations"], "released": bool(s.get("released")),
            "cause": s.get("cause"), "uncited": foreign, "chars": len(c["text"]),
        })
    validity = {v["position"]: v["passage_id"] for v in (record["evidence"].get("validity") or [])}
    seeded = record["evidence"].get("seeded") or []
    texts = [r["text"] for r in rows]
    core = []
    for form in forms:
        core.append({"item": "fixed form: " + form, "generated": form in texts,
                     "released": any(r["text"] == form and r["released"] for r in rows)})
    for code, pid in validity.items():
        core.append({"item": f"in force {code}: {pid}", "generated": any(pid in r["citations"] for r in rows),
                     "released": any(pid in r["citations"] and r["released"] for r in rows)})
    for pid in seeded:
        core.append({"item": f"seeded commentary {pid}", "generated": any(pid in r["citations"] for r in rows),
                     "released": any(pid in r["citations"] and r["released"] for r in rows)})
    second = record.get("second_check") or {}
    source = (record.get("verification") or {}).get("source_check") or {}
    return {
        "run_id": record["run_id"],
        "route": record["provider"]["route"],
        "model": record["provider"]["model"],
        "facts_version": record["evidence"].get("facts_version"),
        "outcome": record["outcome"],
        "generated": len(rows),
        "released": sum(r["released"] for r in rows),
        "withheld": {c: sum(1 for r in rows if not r["released"] and r["cause"] == c) for c in sorted({r["cause"] for r in rows if not r["released"]}, key=str)},
        "uncited_generated": sum(1 for r in rows if r["uncited"]),
        "uncited_released": sum(1 for r in rows if r["uncited"] and r["released"]),
        "chars": sum(r["chars"] for r in rows),
        "empty": record["outcome"] != "answer" or not rows,
        # the answer as the console shows it: no statement released is an empty answer to its reader
        "empty_released": record["outcome"] != "answer" or not any(r["released"] for r in rows),
        "forms": forms,
        "forms_lost": [f for f in forms if f not in texts],
        "core_missing_generated": [c["item"] for c in core if not c["generated"]],
        "core_missing_released": [c["item"] for c in core if not c["released"]],
        "supplied": record["record"].get("supplied"),
        "cost": {
            "answering_usd": record.get("cost_usd", 0),
            "judges": [{k: j.get(k) for k in ("name", "model", "calls", "failed", "error", "cost_usd")} for j in source.get("judges") or []],
            "second_check": {k: second.get(k) for k in ("mode", "variant", "model", "asked", "failed", "unusable", "cost_usd")},
        },
        "statements": rows,
    }


def main() -> None:
    out = []
    args = sys.argv[1:]
    for tries_file, runs in zip(args[::2], args[1::2]):
        for q in json.loads(Path(tries_file).read_text()):
            for t in q["tries"]:
                rec = Path(runs) / f"{t['run_id']}.json" if t["run_id"] else None
                entry = {"question": q["question"], "attempt": t["attempt"], "technical": t["technical"], "status": t["status"]}
                if rec and rec.exists():
                    entry |= count(json.loads(rec.read_text()))
                out.append(entry)
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
