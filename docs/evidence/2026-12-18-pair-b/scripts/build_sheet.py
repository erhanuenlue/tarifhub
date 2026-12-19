"""The label sheet of the pair B ticket: one row per statement visible in a kept run (a released
claim: the console shows no other wording) that has no directly applicable label of Erhan's (same
words, citations, edition and selected positions). Rows in random order; the key file holds the
decision, route, model, rule and run of each row.

usage: python build_sheet.py --labels erhan-labels.json --seed N --sheet OUT.md --key OUT.json \
           RUN.json:KIND [RUN.json:KIND ...]
"""

import argparse
import json
import random
import re
from pathlib import Path


def label_index(file: Path) -> dict[tuple, dict]:
    out = {}
    for c in json.loads(file.read_text(encoding="utf-8")):
        out.setdefault((c["text"], tuple(c["citations"]), tuple(sorted(c["positions"]))), c)
    return out


def evidence(record: dict, claim: dict, gate: dict) -> list[str]:
    """What the console shows beside the statement: the amendment's row for a statement the code
    confirmed, else each cited passage with its place."""
    lines = []
    if gate.get("confirmed_by") == "brief":
        for a in claim.get("anchors") or []:
            if a.get("claim") == "official_amendment":
                lines.append(
                    f"Änderungsdokument zur Fassung {a.get('edition')}, S. {a.get('page')}, Zeile der Position"
                    f" {a.get('position')} (amtliche Werte {str(a.get('stated')).replace('->', '→')})"
                )
    cut = {p["passage_id"]: p for p in record["passages"]}
    for pid in claim["citations"]:
        p = cut.get(pid)
        if p is None:
            lines.append(f"{pid}: (nicht im Protokoll)")
            continue
        lines.append(
            f"Kommentar zur Fassung {p['edition']}, S. {p['page']}, Abschnitt {p['section']}"
            f" «{p.get('section_title') or ''}»: «{p['text']}»"
        )
    return lines


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--labels", type=Path, required=True)
    ap.add_argument("--seed", type=int, required=True)
    ap.add_argument("--sheet", type=Path, required=True)
    ap.add_argument("--key", type=Path, required=True)
    ap.add_argument("runs", nargs="+")
    args = ap.parse_args()
    known = label_index(args.labels)
    rows, labelled = [], []
    for item in args.runs:
        file, kind = item.rsplit(":", 1)
        record = json.loads(Path(file).read_text(encoding="utf-8"))
        positions = re.findall(r"\b\d{4}\.\d{2}\b", record["question"])
        claims = (record.get("answer") or {}).get("claims") or []
        for s in record["gate"]["statements"]:
            if s["where"] != "claims" or not s["released"]:
                continue
            # the statement as the console shows it: the record's shown answer, whose citations are those
            # the gate kept (it may take a citation away), with the anchors of a code-confirmed statement
            shown_claims = ((record.get("shown") or {}).get("answer") or {}).get("claims") or []
            shown = next(c for c in shown_claims if c.get("index") == s["index"])
            assert shown["text"] == claims[s["index"]]["text"], (record["run_id"], s["index"])
            claim = {"text": shown["text"], "citations": shown["citations"], "anchors": shown.get("anchors") or []}
            look = (claim["text"], tuple(claim["citations"]), tuple(sorted(positions)))
            if look in known:
                labelled.append({"run_id": record["run_id"], "index": s["index"], "label": known[look]["label"], "source": known[look]["source"]})
                continue
            same = next((r for r in rows if r["look"] == look), None)
            if same is not None:  # the same statement in another run: one row, every place in the key
                same["also"].append({"run_id": record["run_id"], "kind": kind, "index": s["index"],
                                     "route": record["provider"]["route"], "model": record["provider"]["model"],
                                     "confirmed_by": s.get("confirmed_by")})
                continue
            rows.append({
                "look": look, "also": [],
                "statement": claim["text"],
                "question": record["question"],
                "positions": positions,
                "evidence": evidence(record, claim, s),
                "key": {
                    "run_id": record["run_id"], "kind": kind, "index": s["index"], "name": s.get("name"),
                    "decision": "released", "confirmed_by": s.get("confirmed_by"), "rule": record["gate"]["versions"]["gate"],
                    "route": record["provider"]["route"], "model": record["provider"]["model"],
                    "facts_version": record["evidence"].get("facts_version"), "citations": claim["citations"],
                },
            })
    random.Random(args.seed).shuffle(rows)
    out = [
        "# Bewertungsblatt Paar B (2026-12-19)",
        "",
        "Je Zeile eine Aussage, wie die Konsole sie zeigt, mit der Frage, den gewählten Positionen und genau den Belegen,"
        " die die Konsole neben ihr zeigt. Die Reihenfolge ist zufällig; Lauf, Route, Modell und Entscheid stehen nur"
        " in der Schlüsseldatei. Bitte je Zeile eines ankreuzen: belegt / teilweise / nicht belegt.",
        "",
    ]
    key = {"seed": args.seed, "labels": str(args.labels.name), "rows": [], "already_labelled": labelled}
    for n, r in enumerate(rows, 1):
        out += [
            f"## Z{n:02d}",
            "",
            f"Frage: {r['question']}",
            "",
            f"Positionen: {', '.join(r['positions'])}",
            "",
            f"Aussage: «{r['statement']}»",
            "",
            "Belege, wie gezeigt:",
            "",
            *[f"- {e}" for e in r["evidence"]],
            "",
            "Urteil: [ ] belegt · [ ] teilweise · [ ] nicht belegt",
            "",
        ]
        key["rows"].append({"row": f"Z{n:02d}", **r["key"], "also": r["also"]})
    args.sheet.write_text("\n".join(out), encoding="utf-8")
    args.key.write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(len(rows), "rows,", len(labelled), "already labelled")


if __name__ == "__main__":
    main()
