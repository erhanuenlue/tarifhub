"""Bogen «40 Sätze»: Nachprüfung nach der Auswertung, nicht Teil von regel.md. Ändert keine Zahl der Auswertung.
Frage: Stehen die gefragten Positionen im abgedruckten Auszug, und stehen sie auf der ganzen Seite, die der Bogen zum Aufklappen bot?
Aufruf: python3 nachgeprueft.py <export.json> <saetze.json> <schluessel.json> <Kommentar des BAG zum 1. Juli 2026 als PDF>  (braucht pdftotext)"""
import collections, hashlib, json, re, subprocess, sys
from pathlib import Path
X, SAETZE, K = (json.load(open(p, encoding="utf-8")) for p in sys.argv[1:4]); PDF = sys.argv[4]
if hashlib.sha256(Path(PDF).read_bytes()).hexdigest() != "fe1856df9f7d0023aac52e13dc61a0055a7105b4810f18cc8822366625af5105": sys.exit("HALT: anderes PDF")
seite = lambda p: subprocess.run(["pdftotext", "-layout", "-f", str(p), "-l", str(p), PDF, "-"], capture_output=True, text=True, check=True).stdout
def wie_viele(positionen, text):
    n = sum(p in text for p in positionen); return "alle" if n == len(positionen) else "ein Teil" if n else "keine"
zeilen = []
for s in SAETZE:
    seiten = sorted({int(re.search(r"S\. (\d+)", b)[1]) for b in s["belege"]})
    zeilen.append(dict(id=s["id"], erstes=K["saetze"][s["id"]]["erstes"], zweites=X["answers"][s["id"]]["urteil"], positionen=s["positionen"], seiten=seiten,
                       im_auszug=wie_viele(s["positionen"], " ".join(s["belege"])), auf_der_seite=wie_viele(s["positionen"], " ".join(map(seite, seiten)))))
gruppen = collections.defaultdict(list)
for z in zeilen:
    if z["erstes"]: gruppen[f"Positionen im Auszug: {z['im_auszug']}, auf der ganzen Seite: {z['auf_der_seite']} | {z['erstes']} -> {z['zweites']}"].append(z["id"])
print(json.dumps(dict(wiederholte={k: dict(anzahl=len(v), saetze=v) for k, v in sorted(gruppen.items())}, zeilen=zeilen), ensure_ascii=False, indent=1))
