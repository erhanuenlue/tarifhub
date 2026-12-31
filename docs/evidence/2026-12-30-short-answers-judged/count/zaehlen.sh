#!/bin/bash
# Zählt die ersten Stellen fürs Modell nach regel.md, Teil 2. Zählt an einer Kopie des Demo-Speichers, ändert nichts am
# Arbeits-Repo und am Speicher, überträgt nichts, ruft kein Sprachmodell auf.
#   bash zaehlen.sh
# Macht: Repo-Stand 35653bca in einen Wegwerfordner klonen, Demo-Speicher kopieren, zählen, Ergebnis ablegen.
set -euo pipefail
export LC_ALL=en_US.UTF-8
STAND=35653bca6f6daf3826cc2596200902f98e4ec301
KIT="$(cd "$(dirname "$0")" && pwd)"
QUELLE="${TARIFHUB_REPO:-$HOME/Documents/Tarif/tarifhub}"
SPEICHER="${DEMO_SPEICHER:-$HOME/.local/share/tarifhub-demo/vergleich.db}"
ZIEL="${ZIEL:-$HOME/Reviews}"
SPERRE="${SPERRE:-/tmp/tarifhub-schwere-laeufe.lock}"
stop() { echo "ABBRUCH: $*" >&2; exit 1; }

(cd "$KIT" && shasum -a 256 -c SHA256SUMS >/dev/null 2>&1) || stop "eine Datei dieses Pakets fehlt oder ist verändert"
for p in git python3 uv pdftotext; do command -v "$p" >/dev/null || stop "$p fehlt"; done
[ -d "$QUELLE/data/raw/bag/al" ] || stop "$QUELLE/data/raw/bag/al fehlt"
[ -f "$SPEICHER" ] || stop "der Demo-Speicher $SPEICHER fehlt"
mkdir -p "$ZIEL"

# eine gemeinsame Sperre, damit auf dem Rechner nur eine schwere Rechnung läuft; sie fällt weg, wenn das Skript endet
exec 9>> "$SPERRE" || stop "die gemeinsame Sperre $SPERRE liess sich nicht öffnen"
if ! python3 -c 'import fcntl; fcntl.flock(9, fcntl.LOCK_EX | fcntl.LOCK_NB)' 2>/dev/null; then
  echo "WARTET seit $(date +%H:%M): Eine andere Rechnung läuft gerade. Es geht von selbst weiter, bitte nichts tun."
  python3 -c 'import fcntl, signal, sys
signal.signal(signal.SIGINT, signal.SIG_DFL)
signal.signal(signal.SIGALRM, lambda *_: sys.exit(1))
signal.alarm(3600)
fcntl.flock(9, fcntl.LOCK_EX)' || stop "nach einer Stunde ist der Mac noch nicht frei. Später nochmals denselben Befehl starten"
  echo "Weiter um $(date +%H:%M)."
fi

A="$(mktemp -d "$ZIEL/.zaehlung.XXXXXX")"; A="$(cd "$A" && pwd -P)"
trap 'rm -rf "$A"' EXIT
mkdir "$A/daten" "$A/tmp" "$A/venvs"

echo "1/4 Stand ${STAND:0:8} holen"
if git -C "$QUELLE" cat-file -e "$STAND^{commit}" 2>/dev/null; then VON="$QUELLE"; else VON="https://github.com/erhanuenlue/tarifhub"; fi
git clone --quiet --no-checkout "$VON" "$A/repo" || stop "das Klonen aus $VON ging nicht"
git -C "$A/repo" -c advice.detachedHead=false checkout --quiet "$STAND" || stop "der Stand $STAND fehlt"
for t in 2026-01-01 2026-07-01; do
  mkdir -p "$A/repo/data/raw/bag/al/$t"
  cp "$QUELLE/data/raw/bag/al/$t/"* "$A/repo/data/raw/bag/al/$t/" || stop "die BAG-Dateien vom $t liessen sich nicht kopieren"
done

echo "2/4 Demo-Speicher kopieren (nur lesend)"
python3 - "$SPEICHER" "$A/daten/vergleich.db" <<'P' || stop "der Demo-Speicher liess sich nicht kopieren"
import sqlite3, sys
from pathlib import Path
quelle = sqlite3.connect(Path(sys.argv[1]).resolve().as_uri() + "?mode=ro", uri=True)
ziel = sqlite3.connect(sys.argv[2])
quelle.backup(ziel)
assert ziel.execute("PRAGMA integrity_check").fetchone() == ("ok",)
ziel.close(); quelle.close()
P

echo "3/4 Python-Umgebung für die Kopie anlegen (dauert am längsten)"
export TARIFHUB_VENV_ROOT="$A/venvs"
"$A/repo/scripts/analyst" repair || stop "die Python-Umgebung liess sich nicht anlegen (braucht Internet)"

echo "4/4 zählen"
NAME="zaehlung-$(date +%Y%m%d-%H%M%S)"
if ! "$A/repo/scripts/analyst" python -I "$KIT/zaehlen.py" "$A" "$A/$NAME.json" > "$A/ausgabe.txt" 2> "$A/fehler.txt"; then
  tail -15 "$A/fehler.txt" >&2; stop "die Auszählung ist nicht durchgelaufen"
fi
cp "$A/$NAME.json" "$ZIEL/$NAME.json"
{ echo "ZÄHLUNG FERTIG"; cat "$A/ausgabe.txt"; echo "Datei: $ZIEL/$NAME.json $(shasum -a 256 "$ZIEL/$NAME.json" | cut -c1-12)"; } > "$ZIEL/$NAME.txt"
cat "$ZIEL/$NAME.txt"
if command -v pbcopy >/dev/null; then pbcopy < "$ZIEL/$NAME.txt"; echo; echo "Das Ergebnis liegt in der Zwischenablage."; fi
