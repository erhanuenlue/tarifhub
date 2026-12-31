"""Zählt nach regel.md, Teil 2, wie viele freigegebene Sätze zum Grund in den ersten Stellen fürs Modell stehen.

    python zaehlen.py <Ordner mit Kopie des Repos, daten/ und tmp/> <ergebnis.json>

Läuft auf einer Kopie des Demo-Speichers. Ruft kein Sprachmodell auf: Der Ablauf des Produkts hält an, sobald die
ersten Stellen feststehen, also vor dem ersten Aufruf. Jede Netzverbindung ist gesperrt, Schlüssel sind entfernt.
"""
import hashlib
import json
import os
import platform
import socket
import sys
from pathlib import Path

ARBEIT, AUSGABE = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
REPO, HIER = ARBEIT / "repo", Path(__file__).resolve().parent
for name in list(os.environ):
    if name.startswith(("TARIFHUB_", "ANTHROPIC_", "OPENAI_", "TYPESAFE_", "GEMINI_", "GOOGLE_", "OTEL_", "PHOENIX_")) or any(
        w in name.upper() for w in ("API_KEY", "TOKEN", "SECRET", "PASSWORD")
    ):
        del os.environ[name]
os.environ.update(
    TARIFHUB_DB_URL=f"sqlite:///{ARBEIT}/daten/leer.db",
    TARIFHUB_ANALYST_STORE_URL=f"sqlite:///{ARBEIT}/daten/vergleich.db",
    TARIFHUB_ANALYST_RUNS=str(ARBEIT / "tmp/runs"),
    TARIFHUB_ANALYST_CACHE=str(ARBEIT / "tmp/cache"),
    HF_HUB_OFFLINE="1",
    TRANSFORMERS_OFFLINE="1",
)


def _gesperrt(*_args, **_kwargs):
    raise RuntimeError("Netz gesperrt: Diese Auszählung braucht keine Verbindung")


class _Socket(socket.socket):
    connect = connect_ex = sendto = _gesperrt


socket.socket = _Socket
socket.create_connection = socket.getaddrinfo = _gesperrt

sys.path[:0] = [str(REPO / "tools/commentary_rag"), str(REPO / "services/ingestion/src"), str(HIER)]
os.chdir(REPO)

import analyst_api  # noqa: E402
import corpus  # noqa: E402
import run_progress  # noqa: E402
from auszug import FRAGEN, auszug, pruefsumme  # noqa: E402

assert Path(analyst_api.__file__).is_relative_to(REPO), analyst_api.__file__
ERWARTET = json.loads((HIER / "erwartet.json").read_text())
KEY, VON, BIS = ERWARTET["comparison_key"], "2026-01-01", "2026-07-01"


class Fertig(BaseException):
    """Die ersten Stellen stehen fest: Hier hört die Auszählung auf, bevor das Modell gefragt würde."""


class Start(run_progress.Silent):
    """Hört dem Ablauf des Produkts zu und beendet ihn beim Schritt «start»."""

    stellen: list | None = None

    def add(self, step, **facts):
        if step == "start":
            self.stellen = [(p["passage_id"], p["how"]) for p in facts["passages"]]
            raise Fertig


rang: list = []
_rank = analyst_api._Serialized.rank


def _mitgehoert(self, *args, **kwargs):
    treffer = _rank(self, *args, **kwargs)
    if not rang:  # nur die erste Suche: die Frage selbst, nicht die Nachsuche
        rang.append([h.passage_id for h in treffer])
    return treffer


analyst_api._Serialized.rank = _mitgehoert
# Anbieter und Prüfmodelle werden erst nach dem Start gebraucht und hier gar nicht erst eingerichtet
analyst_api._configured = lambda heard=None, left=None: ((None, None, None, None), (None, None), None, None)


def start(positionen, vorauswahl=True):
    """(Stellen mit Herkunft, ganze Rangliste der einfachen Suche) für eine Frage."""
    rang.clear()
    zuhoerer, vorher = Start(), analyst_api.product_index.quoted_passages
    if not vorauswahl:
        analyst_api.product_index.quoted_passages = lambda records, quotes: []
    frage = analyst_api.AgentRunRequest.model_validate(
        {"positions": positionen, "from": VON, "to": BIS, "comparison": KEY, "evidence": "brief"}
    )
    try:
        analyst_api._agent_run(frage, "auszaehlung", zuhoerer)
    except Fertig:
        return zuhoerer.stellen, rang[0]
    finally:
        analyst_api.product_index.quoted_passages = vorher
    raise SystemExit("HALT: Der Ablauf hat die ersten Stellen nicht gemeldet.")


def saetze(antwort, texte):
    """Die freigegebenen Sätze je Rolle: Kennung -> Wortlaut je Stelle, geprüft gegen den Suchindex."""
    gefunden = {"grund": {}, "beschreibung": {}}
    for block in antwort["positions"] + ([antwort["pair"]] if antwort["pair"] else []):
        for e in block["elements"]:
            if e["kind"] != "commentary" or e["role"] not in gefunden:
                continue
            teile = []
            for s in e["segments"]:
                wortlaut = texte[s["passage_id"]][s["start"] : s["end"]]
                if hashlib.sha256(wortlaut.encode()).hexdigest() != s["sha256"]:
                    raise SystemExit(f"HALT: Wortlaut von {e['approval']} passt nicht zur Stelle {s['passage_id']}.")
                teile.append((s["passage_id"], corpus.normalize(wortlaut)))
            gefunden[e["role"]][e["approval"].rsplit(":", 1)[-1]] = teile
    return gefunden


def enthalten(saetze_, stellen, texte):
    """Die Kennungen der Sätze, deren ganzer Wortlaut in den Stellen steht."""
    da = [corpus.normalize(texte[p]) for p in stellen]
    return sorted(k for k, teile in saetze_.items() if all(any(t in d for d in da) for _, t in teile))


kurz = lambda p: p.removeprefix(BIS + "/")  # noqa: E731
fragen, zeilen, halt = {}, [], []
for kennung, positionen in FRAGEN.items():
    eingaben = analyst_api._evidence_inputs(KEY, positionen)
    if not eingaben["found"]:
        raise SystemExit(f"HALT: Der Vergleich {KEY[:8]} liegt nicht in der Datenbank.")
    texte = {p: r["text"] for p, r in eingaben["records"].items()}
    suche = analyst_api._evidence_ranks(positionen, eingaben)
    antwort = analyst_api._evidence_built("auszaehlung", 1, KEY, positionen, eingaben, suche).model_dump(
        mode="json", by_alias=True
    )
    gleich = pruefsumme(auszug(antwort, positionen)) == ERWARTET["hash"][kennung]
    alle = saetze(antwort, texte)
    rolle = "grund" if alle["grund"] else "beschreibung"
    a, liste = start(positionen)
    c, _ = start(positionen, vorauswahl=False)
    wege = {"A": [p for p, _ in a], "B": liste[: len(a)], "C": [p for p, _ in c]}
    gespeichert = [r["passage_id"] for lauf in antwort["search"]["runs"] for r in lauf["ranks"]]
    frueher = ERWARTET["fruehere_starts"].get(kennung)
    fragen[kennung] = {
        "positionen": positionen,
        "kurzantwort_wie_im_bogen": gleich,
        "rolle": rolle,
        "saetze": {k: [p for p, _ in t] for k, t in alle[rolle].items()},
        "wege": {w: {"stellen": s, "enthalten": enthalten(alle[rolle], s, texte)} for w, s in wege.items()},
        "herkunft": {"A": [h for _, h in a], "C": [h for _, h in c]},
        "suche_wie_gespeichert": liste[: len(gespeichert)] == gespeichert if gespeichert else None,
        "start_wie_frueher": sorted(map(kurz, wege["A"])) == sorted(frueher["stellen"]) if frueher else None,
    }
    f, n = fragen[kennung], len(alle[rolle])
    ja = lambda x: "-" if x is None else ("ja" if x else "NEIN")  # noqa: E731
    zeilen.append(
        f"{kennung:8} {rolle:12} "
        + "  ".join(f"{w} {len(f['wege'][w]['enthalten'])}/{n}" for w in "ABC")
        + f"  Text wie Bogen: {ja(gleich)}  Suche wie gespeichert: {ja(f['suche_wie_gespeichert'])}"
        + (f"  Start wie am {frueher['stand']}: {ja(f['start_wie_frueher'])}" if frueher else "")
    )
    for w in "ABC":
        x = f["wege"][w]
        zeilen.append(f"   {w}: {', '.join(map(kurz, x['stellen']))} | {', '.join(x['enthalten']) or 'keiner'}")
    zeilen.append("   Sätze: " + "; ".join(f"{k} = {' + '.join(map(kurz, s))}" for k, s in sorted(f["saetze"].items())))

e5 = next(iter(analyst_api._LOADED.values())).e5.provenance
ergebnis = {
    "schema": "erste-stellen/1",
    "stand": ERWARTET["stand"],
    "regel_sha256": ERWARTET["regel_sha256"],
    "vergleich": KEY,
    "suchmodell": e5,
    "system": f"{platform.system()} {platform.machine()}, Python {platform.python_version()}",
    "fragen": fragen,
}
AUSGABE.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
print(f"Vergleich {KEY[:12]}, Suchmodell {e5.get('model')} {str(e5.get('cache_revision'))[:12]}")
print("A = Produkt, B = einfache Suche, C = ohne Vorauswahl des Lesers")
print("\n".join(zeilen))
