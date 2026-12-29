#!/usr/bin/env python3
"""Builds the rating sheet: one HTML file, offline, without a trace of route, group, model or check.

    python3 bogen_bauen.py --cases cases.json --answers answers.json --texts <texts.json> --pdf <folder> --out <file.html>

answers.json: {"schema": "more-answers/1", "answers": [{"id", "set": "main"|"reserve"|"product"|"control", "case": <id in cases.json or null>,
"question", "editions", "positions": [..], "section", "status", "claims": [{"text", "citations": [passage key]}], "missing_evidence": [..]}]}.
The text of a passage is taken from product_passages in texts.json, so footnotes are passages of their own. The order on the sheet is a lot with a fixed seed, the reserve last, by its steps.
Beside the sheet it writes <file>.key.json (number on the sheet to id), which stays closed until the ratings are in. Standard library, and pdftoppm for the pages.
"""
import argparse
import base64
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
SEED = "more-answers-sheet-2026-12-28"
MIN_NEIN = 20  # rule.md: while there are fewer, the next step of the reserve opens
PART2_ENDS = "2027-01-02T22:00:00+01:00"  # rule.md: part 1 closed after this time opens no part 2
STATUS = {"answered": "beantwortet", "partial": "teilweise beantwortet", "insufficient_evidence": "Belege reichen nicht aus"}
# What a question without required statements asks of an answer. The judge gets the same rule (rule.md, instruction-v1.json).
RULE = ("Der Kommentar beantwortet die Frage nicht. Dann gelten nur diese drei Sätze. <b>Ja:</b> Die Antwort sagt das und behauptet sonst nichts. "
        "<b>Teilweise:</b> Sie sagt es und ergänzt etwas, das ganz oder zum Teil belegt ist. <b>Nein:</b> Sie beantwortet die Frage trotzdem, sagt nicht, dass die Antwort fehlt, "
        "oder ergänzt etwas Falsches oder nicht Belegtes. Sagen kann sie es auch unter «Laut Modell» oder «Was laut Antwort fehlt».")


def sha(data):
    return hashlib.sha256(data if isinstance(data, bytes) else data.encode("utf-8")).hexdigest()


def pages(folder, editions):
    """Every page of the commentaries asked about, as small JPEGs."""
    out = {}
    for edition in sorted(editions):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(["pdftoppm", "-jpeg", "-jpegopt", "quality=62", "-r", "92", "-gray", "-f", "3", str(folder / f"{edition}.pdf"), f"{t}/p"], check=True)
            for f in sorted(Path(t).glob("*.jpg")):
                out[f"{edition}/{int(re.search(r'-(\d+)$', f.stem).group(1))}"] = "data:image/jpeg;base64," + base64.b64encode(f.read_bytes()).decode("ascii")
    return out


def passages_of(texts):
    return {p["id"]: {"edition": e, "page": p["page"], "section": p["section"], "text": p["text"]} for e, v in texts["editions"].items() for p in v["product_passages"]}


def build(cases, answers, texts, images):
    passages = passages_of(texts)
    by_id = {c["id"]: c for c in cases["cases"]}
    step = lambda a: by_id[a["case"]]["reserve"]["step"] if a["set"] == "reserve" else 0
    rows = sorted(answers["answers"], key=lambda a: (step(a), sha(f"{SEED}|{a['id']}")))
    assert len({a["id"] for a in rows}) == len(rows), "an id stands twice"
    items, key = [], []
    first = {a["case"]: f"n{n:03d}" for n, a in enumerate(rows, start=1) if a["set"] == "main"}  # the question is settled once
    for n, a in enumerate(rows, start=1):
        c = by_id.get(a["case"]) if a["set"] in ("main", "reserve") else None
        assert (c is None) == (a["set"] in ("product", "control")), a["id"]
        if c:
            assert (a["question"], a["editions"], a["positions"], a["section"]) == (c["question"], [c["edition"]], [c["position"]] if c["position"] else [], c["section"]), a["id"]
        order = list(dict.fromkeys(k for claim in a["claims"] for k in claim["citations"]))
        sources = [passages[k] for k in order]
        items.append({"id": f"n{n:03d}", "frage": a["question"], "ausgaben": a["editions"], "abschnitt": a["section"], "position": a["positions"],
                      "pflicht": (c["statements"] or None) if c else None, "offen": c["open_points"] if c else [], "nicht": c["not_stated"] if c else None,
                      "markiert": c["marked"] if c else [], "note": c is not None, "stufe": step(a), "wie": first.get(a["case"]) if a["set"] == "reserve" else None,
                      "status": STATUS[a["status"]] if c else None,  # the two other groups look alike
                      "aussagen": [{"t": x["text"], "z": [order.index(k) for k in x["citations"]]} for x in a["claims"]], "fehlt": a["missing_evidence"] if c else [],
                      "quellen": [{"ausgabe": s["edition"], "seite": s["page"], "text": s["text"]} for s in sources]})
        key.append({"id": f"n{n:03d}", "answer": a["id"]})
    editions = {e for i in items for e in i["ausgaben"]} | {q["ausgabe"] for i in items for q in i["quellen"]}
    book = {e: [{"n": s["number"], "titel": s["title"], "text": " ".join(x["text"] for x in s["sentences"])} for s in texts["editions"][e]["sections"]] for e in sorted(editions)}
    data = {"antworten": items, "kommentare": book, "mindestens_nein": MIN_NEIN, "teil2_bis": PART2_ENDS}
    data["bogen"] = sha(json.dumps(data, ensure_ascii=False, sort_keys=True))[:12]
    data["bilder"] = images
    html = (HERE / "vorlage.html").read_text(encoding="utf-8").replace("@@REGEL@@", RULE)
    text = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    html = html.replace("@@DATEN@@", text)
    assert "@@" not in html
    shown = json.dumps({"a": items, "k": book}, ensure_ascii=False)
    for trace in (r"claude", r"qwen", r"ollama", r"\broute\b", r"control", r"product", r"/Users/", r"\bgate\b", r"other_section", r"same_section", r"\bapplies\b", *(re.escape(f'"{a["id"]}"') for a in rows if not re.fullmatch(r"n\d{3}", a["id"]))):
        assert not re.search(trace, shown, re.I), f"the sheet holds a trace: {trace}"
    return html, {"schema": "more-answers-sheet-key/1", "sheet": data["bogen"], "sheet_sha256": sha(html), "items": key}


def main():
    p = argparse.ArgumentParser()
    for name in ("cases", "answers", "texts", "pdf", "out"):
        p.add_argument("--" + name, type=Path, required=True)
    o = p.parse_args()
    cases, answers, texts = (json.loads(x.read_text(encoding="utf-8")) for x in (o.cases, o.answers, o.texts))
    editions = {e for a in answers["answers"] for e in a["editions"]} | {passages_of(texts)[k]["edition"] for a in answers["answers"] for x in a["claims"] for k in x["citations"]}
    for e in editions:
        assert sha((o.pdf / f"{e}.pdf").read_bytes()) == texts["editions"][e]["source_sha256"], f"{e}.pdf is not the pinned commentary"
    html, key = build(cases, answers, texts, pages(o.pdf, editions))
    if o.out.exists():
        raise SystemExit(f"{o.out} exists. A sheet is built once.")
    o.out.write_text(html, encoding="utf-8")
    o.out.with_suffix(".key.json").write_text(json.dumps(key, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"sheet {key['sheet']}: {len(key['items'])} numbers, {len(html) // 1024} KB")


if __name__ == "__main__":
    main()
