"""Was die Kurzantwort zeigt, als Daten: dieselbe Auswahl wie excerptOf in apps/tarifguard/lib/ai-answer.ts.
Nur Standardbibliothek. Bogen und Zählskript rechnen damit dieselbe Prüfsumme."""
import hashlib
import json

FRAGEN = {
    "pair-a": ["4700.00", "1368.00"],
    "pair-b": ["1012.00", "1745.00"],
    "4700.00": ["4700.00"],
    "1368.00": ["1368.00"],
    "1012.00": ["1012.00"],
    "1745.00": ["1745.00"],
}


def auszug(antwort: dict, gefragt: list[str]) -> dict:
    saetze = (antwort["overview"] or {}).get("statements", [])
    bloecke = antwort["positions"] + ([antwort["pair"]] if antwort["pair"] else [])
    kopf = (
        next((s for s in saetze if s["form"] == "offset"), None)
        or next((s for s in saetze if s["form"] != "value_unchanged"), None)
        or (saetze[0] if saetze else None)
    )
    summe = next((s for s in saetze if s["form"] == "total"), None)
    if summe is kopf:
        summe = None
    werte = [
        [p, e.get("from_value"), e.get("to_value"), e.get("value")]
        for p in gefragt
        for b in antwort["positions"]
        if b["position"] == p
        for e in b["elements"]
        if e["kind"] in ("value", "new")
    ]
    hinweise = []
    for n in antwort["notices"] + [e for b in bloecke for e in b["elements"] if e["kind"] == "notice"]:
        if n["text"] not in hinweise:
            hinweise.append(n["text"])
    fest = []
    for s in (kopf, summe):
        for f in (s or {}).get("frozen") or []:
            if f["record_hash"] not in fest:
                fest.append(f["record_hash"])
    beleg = None
    if kopf and kopf["approvals"]:
        q = next((q for q in kopf["sources"] if q["kind"] == "commentary_pdf" and q["mode"] == "text" and q["page"] is not None), None)
        if q:
            beleg = {"seite": q["page"], "satz": q["find"], "datei": q["document_sha256"]}
    return {
        "positionen": gefragt,
        "kopf": kopf["text"] if kopf else None,
        "summe": summe["text"] if summe else None,
        "werte": werte,
        "hinweise": hinweise,
        "fingerabdruecke": fest,
        "beleg": beleg,
    }


def pruefsumme(a: dict) -> str:
    return hashlib.sha256(json.dumps(a, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
