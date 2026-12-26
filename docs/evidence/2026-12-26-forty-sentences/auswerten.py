"""Bogen «40 Sätze»: Auswertung nach regel.md. Aufruf: python3 auswerten.py <export.json> <saetze.json> <schluessel.json>"""
import collections, hashlib, json, math, sys
from pathlib import Path
X, K = json.load(open(sys.argv[1], encoding="utf-8")), json.load(open(sys.argv[3], encoding="utf-8"))
if X["schema"] != "forty-statements/1" or X["sheet"] != hashlib.sha256(Path(sys.argv[2]).read_bytes()).hexdigest()[:8]: sys.exit("HALT: Der Export gehört nicht zu diesem Bogen.")
if not X["finished"]: sys.exit("HALT: Der Bogen ist nicht als fertig gemeldet.")
STUFEN = ("belegt", "teilweise", "nicht belegt"); voll = lambda u: u == "belegt"
paare = [(k, v["erstes"], X["answers"][k]["urteil"]) for k, v in K["saetze"].items() if v["erstes"]]
# Gegenprobe nach abgleich-48a.md, festgelegt vor dem ersten Urteil: zwei Sätze, zu denen eine fast gleiche Aussage mit Urteil erreichbar war
ERREICHBAR = {"s04", "s31"}
da = [p for p in paare if p[2]]; n = len(da); gleich2 = sum(voll(a) == voll(b) for _, a, b in da); gleich3 = sum(a == b for _, a, b in da)
def wilson(k, n, z=1.959964):
    p = k / n; m = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)); return [round((m + s * h) / (1 + z * z / n), 3) for s in (-1, 1)]
tabelle = {a: {b: sum(x == a and y == b for _, x, y in da) for b in STUFEN} for a in STUFEN}
# Schätzung für die ganze Menge, aus der gezogen wurde: jede Stufe mit ihrer wahren Grösse gewichtet
N = K["frei"]; summe = sum(N.values()); w = {a: {b: N[a] / summe * tabelle[a][b] / max(1, sum(tabelle[a].values())) for b in STUFEN} for a in STUFEN}
po = sum(w[a][b] for a in STUFEN for b in STUFEN if voll(a) == voll(b)); p1 = w["belegt"]; r1, r2 = sum(p1.values()), sum(w[a]["belegt"] for a in STUFEN); pe = r1 * r2 + (1 - r1) * (1 - r2)
print(json.dumps(dict(wiederholt=len(paare), beurteilt=n, gleich_belegt_oder_nicht=gleich2, intervall_95=wilson(gleich2, n), gleich_drei_stufen=gleich3, erstes_gegen_zweites=tabelle,
    strenger=sum(STUFEN.index(b) > STUFEN.index(a) for _, a, b in da), milder=sum(STUFEN.index(b) < STUFEN.index(a) for _, a, b in da),
    schaetzung_fuer_59=dict(uebereinstimmung=round(po, 3), kappa=round((po - pe) / (1 - pe), 3) if pe < 1 else None),
    neue_saetze=dict(collections.Counter(X["answers"][k]["urteil"] for k, v in K["saetze"].items() if not v["erstes"])), stabil=gleich2 >= math.ceil(0.875 * n),
    gegenprobe_ohne_s04_s31=dict(beurteilt=sum(k not in ERREICHBAR for k, _, _ in da), gleich_belegt_oder_nicht=sum(voll(a) == voll(b) for k, a, b in da if k not in ERREICHBAR))), ensure_ascii=False, indent=1))
