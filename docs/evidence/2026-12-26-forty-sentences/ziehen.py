"""Bogen «40 Sätze»: zieht nach regel.md. Aufruf: python3 -I ziehen.py <Repo> <Ausgabeordner>"""
import collections, difflib, importlib.util, json, random, re, sys
from pathlib import Path
SAAT = "bogen-40-2026-12-25"
REPO, AUS = Path(sys.argv[1]), Path(sys.argv[2]); E = REPO / "docs/evidence"; B = E / "2026-12-18-pair-b"
norm = lambda s: re.sub(r"[^0-9a-zäöüß]+", "", s.lower())
aehnlich = lambda a, b: difflib.SequenceMatcher(None, a.lower(), b.lower(), autojunk=False).ratio() >= 0.8
spec = importlib.util.spec_from_file_location("bs", B / "scripts/build_sheet.py"); bs = importlib.util.module_from_spec(spec); spec.loader.exec_module(bs)

alt = {}
for z, b in re.findall(r"(?ms)^## (Z\d+)\n(.*?)(?=^## Z|\Z)", (B / "label-sheet-erhan.md").read_text(encoding="utf-8")):
    alt[z] = dict(quelle=z, frage=re.search(r"Frage: (.*)", b)[1], positionen=re.search(r"Positionen: (.*)", b)[1].split(", "), satz=re.search(r"Aussage: «(.*)»\n", b)[1],
                  belege=re.findall(r"(?m)^- (.*)$", b.split("Belege, wie gezeigt:")[1].split("Urteil:")[0]), erstes=re.search(r"\[x\] ([^·\n]+)", b)[1].strip())
def schon_gesehen(f):
    s = str(f.relative_to(E))
    if B in f.parents: return False
    return bool(re.search(r"(sheet|blatt|approval|guide|sample|freigabe)", s)) or s in ("2026-12-25-short-answers/results.json", "2026-12-24-all-changed-positions/results.json", "human-ratings.md", "2026-12-20-agent-live/README.md")
texte = [norm(f.read_text(encoding="utf-8", errors="ignore")) for f in sorted([*E.rglob("*.md"), *E.rglob("*.json")]) if schon_gesehen(f)]
bekannt = lambda satz: any(norm(satz) in t for t in texte)
frei = [v for v in alt.values() if not bekannt(v["satz"])]

neu = {}
for f in sorted(B.rglob("ca-*.json")):
    r = json.loads(f.read_text(encoding="utf-8")); claims = (r.get("answer") or {}).get("claims") or []
    for s in r["gate"]["statements"]:
        if s["where"] != "claims" or s["released"]: continue
        c = claims[s["index"]]; k = norm(c["text"])
        if not c["citations"] or k in neu or bekannt(c["text"]) or any(aehnlich(c["text"], v["satz"]) for v in alt.values()): continue
        belege = bs.evidence(r, dict(text=c["text"], citations=c["citations"], anchors=[]), s)
        if any("nicht im Protokoll" in x for x in belege): continue
        neu[k] = dict(quelle=f"{r['run_id']}#{s['index']}", frage=r["question"], positionen=re.findall(r"\b\d{4}\.\d{2}\b", r["question"]), satz=c["text"], belege=belege, erstes=None)
print("frei:", len(frei), dict(collections.Counter(v["erstes"] for v in frei)), "nie beurteilt:", len(neu))
r = random.Random(SAAT); gezogen = []
def nimm(topf, n):
    topf = sorted(topf, key=lambda v: v["quelle"]); r.shuffle(topf); k = 0
    for v in topf:
        if k == n: break
        if any(aehnlich(v["satz"], g["satz"]) for g in gezogen): continue
        gezogen.append(v); k += 1
    if k < n: sys.exit(f"HALT: nur {k} von {n} Sätzen ohne fast gleichen Nachbarn.")
nimm([v for v in frei if v["erstes"] == "nicht belegt"], 4)
nimm([v for v in frei if v["erstes"] == "teilweise"], 14)
nimm([v for v in frei if v["erstes"] == "belegt"], 14)
nimm(neu.values(), 8)
r.shuffle(gezogen)
saetze = [dict(id=f"s{i:02d}", frage=v["frage"], positionen=v["positionen"], satz=v["satz"], belege=v["belege"]) for i, v in enumerate(gezogen, 1)]
schluessel = {f"s{i:02d}": dict(quelle=v["quelle"], erstes=v["erstes"]) for i, v in enumerate(gezogen, 1)}
AUS.mkdir(parents=True, exist_ok=True)
(AUS / "saetze.json").write_text(json.dumps(saetze, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
(AUS / "schluessel.json").write_text(json.dumps(dict(saat=SAAT, frei=dict(collections.Counter(v["erstes"] for v in frei)), saetze=schluessel), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(len(saetze), "Sätze gezogen")
