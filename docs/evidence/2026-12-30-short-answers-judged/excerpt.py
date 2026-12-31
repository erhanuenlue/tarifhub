"""Was die Kurzantwort zeigt, als Daten, ab Runde 2: wie count/auszug.py, dazu das neue Feld «begruendung».
Ab Runde 3 steht bei einer Aufzählung nur der Teil zur Position, zuerst, mit dem neuen Hinweis im Feld «hinweis».
Zeigt eine Kurzantwort keine Sätze zur Begründung, fehlt das Feld, und die Prüfsumme ist dieselbe wie in Runde 1.
Nur Standardbibliothek."""
import hashlib
import json
import re

FRAGEN = {
    "pair-a": ["4700.00", "1368.00"],
    "pair-b": ["1012.00", "1745.00"],
    "4700.00": ["4700.00"],
    "1368.00": ["1368.00"],
    "1012.00": ["1012.00"],
    "1745.00": ["1745.00"],
}


ERKLAERT = ("grund", "beschreibung", "zusammenhang")


NUR_TEIL = "Aus einer Aufzählung des Kommentars: Hier steht nur der Teil zu dieser Position. Die übrigen Punkte stehen in der ganzen Antwort."


def eigener_teil(c: dict, position: str) -> str | None:
    """Von einer Aufzählung die Einleitung und die Punkte, die Nummer oder Bezeichnung der Position nennen. Keiner nennt sie: None."""
    einleitung, *punkte = c["text"].split(" • ")
    namen = [position] + [b["text"].strip() for b in c["bridges"] if b["kind"] == "c" and b["position"] == position and (b["text"] or "").strip()]
    eigene = [x for x in punkte if any(n in x for n in namen)]
    return " • ".join([einleitung, *eigene]) if eigene else None


def erklaert_von(eigene: list[dict], position: str) -> list[dict]:
    """Zuerst der Grund mit einem eigenen Punkt der Position, dann die übrigen Gründe ganz. Ohne Grund die Beschreibung. Vorgeschichte nie."""
    gruende = [c for c in eigene if c["role"] == "grund"]
    if not gruende:
        return [c for c in eigene if c["role"] == "beschreibung"]
    zuerst = [{**c, "teil": t} for c in gruende if (t := eigener_teil(c, position))]
    return zuerst + [c for c in gruende if not eigener_teil(c, position)]


def schluessel(c: dict) -> tuple:
    """Derselbe Satz: gleiche Rolle, gleicher Text und dieselbe Stelle im Kommentar (wie sentenceKey in ai-answer.ts)."""
    return c["role"], c.get("teil", c["text"]), tuple((s["document_sha256"], s["passage_id"], s["start"], s["end"]) for s in c["segments"])


def begruendung(antwort: dict, gefragt: list[str], kopf: dict | None) -> list[dict]:
    karten = lambda bloecke: [e for b in bloecke for e in b["elements"] if e["kind"] == "commentary"]
    frei = (kopf or {}).get("approvals") or []
    grund = [c for c in karten(antwort["positions"] + ([antwort["pair"]] if antwort["pair"] else [])) if c["approval"] in frei]
    if any(c["role"] in ERKLAERT for c in grund):
        return []
    eigene = [karten([b for b in antwort["positions"] if b["position"] == p]) for p in gefragt]
    erklaert = [c for p, k in zip(gefragt, eigene) for c in erklaert_von(k, p)]
    if not erklaert:
        return []
    belegt = {schluessel(c) for c in grund}
    gesagt: dict[tuple, dict] = {}
    for c in erklaert + [c for k in eigene for c in k if schluessel(c) in belegt]:
        gleich = schluessel(c)
        vorher = gesagt.get(gleich)
        gesagt[gleich] = {
            "titel": c["role_heading"],
            "positionen": (vorher["positionen"] if vorher else []) + c["positions"],
            "text": c.get("teil", c["text"]),
            "seiten": [q["page"] for q in c["sources"] if q["kind"] == "commentary_pdf" and q["mode"] == "text" and q["page"] is not None],
            "datei": c["sources"][0]["document_sha256"],
            **({"hinweis": NUR_TEIL} if c.get("teil", c["text"]) != c["text"] else {}),
        }
    return list(gesagt.values())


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
    gezeigt = {
        "positionen": gefragt,
        "kopf": kopf["text"] if kopf else None,
        "summe": summe["text"] if summe else None,
        "werte": werte,
        "hinweise": hinweise,
        "fingerabdruecke": fest,
        "beleg": beleg,
    }
    saetze_ = begruendung(antwort, gefragt, kopf)
    return {**gezeigt, "beleg": None, "begruendung": saetze_} if saetze_ else gezeigt


def pruefsumme(a: dict) -> str:
    return hashlib.sha256(json.dumps(a, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
