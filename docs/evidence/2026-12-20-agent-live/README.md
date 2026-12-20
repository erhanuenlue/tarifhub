# 2026-12-20: Agent live, gemessener Modellweg und Reihenfolge des Modells (PR #224)

**Ergebnis.** Auf der Produktseite `/change-analyst` wählt man für den vorbereiteten Vergleich 1. Januar 2026 → 1. Juli 2026
den Suchweg «Einfache Suche» (Vorgabe) oder «Agent» und die Reihenfolge «Feste Reihenfolge» (Vorgabe) oder «Modell ordnet».
Die Belegantwort baut weiterhin Code aus gespeicherten, geprüften Belegen. Ein Modell entscheidet nur, ob nachgesucht wird,
und ordnet auf Wunsch die Sätze innerhalb gleicher Position und Rolle; es schreibt kein Wort der Seite. Die Seite zeigt den
Suchentscheid als Fakten, die Code zählt: Nachsuchen, Ranglisten aus Passagen-IDs, Beitrag zu jedem gezeigten Satz, feste
Statustexte, je Modellschritt Modell-ID, Tokens, Dauer und gemessene Kosten. Der bisherige Weg, auf dem das Modell die Antwort
schreibt, steht als «Modell schreibt (Vergleichsweg)» auf einer eigenen, gekennzeichneten Seite, mit LIVE- oder
GESPEICHERT-Etikett je Lauf und der festen Tafel «Warum die Belegantwort».

Zwölf Antworten liefen am 20. Dezember 2026 **LIVE** auf beiden Routen, ohne technischen Fehler und ohne neuen Versuch.
Gemessene Kosten zusammen **USD 1.299791**: Claude USD 0.379640, die Prüfmodelle des Vergleichswegs USD 0.920151.
Erhans Urteile: **ausstehend**.

Einordnung: project work, gebaut auf der inherited base (commit 530f850, 3. Juli 2026).

## Was das Modell zur Laufzeit tut

| Weg | Was das Modell bekommt | Was es zurückgeben darf | Was Code daraus macht | Was die Seite zeigt |
|---|---|---|---|---|
| Belegantwort, «Einfache Suche» | nichts | nichts | Revision 1 aus Belegen und Freigaben, Revision 2 mit der hybriden Rangliste der Frage | die Belegantwort, ohne Modell |
| Belegantwort, «Agent» | Frage, Ausgaben, die 10 Passagen der einfachen Suche | höchstens 2 Suchaufträge über das Werkzeug `search_commentary`, oder das Ende | führt jeden gültigen Auftrag gegen den Index aus (hybrid, e5), lehnt ungültige, wiederholte und fremde Ausgaben mit festem Status ab | Revision 2 unverändert, daneben die Suchfakten auf der KI-Fläche: nur IDs, Zähler, Ränge, Nutzungszahlen, feste Texte |
| Belegantwort, «Modell ordnet» | die IDs und freigegebenen Texte der Gruppen mit zwei oder mehr Sätzen gleicher Position und Rolle | `{"groups":[{group, order}]}` unter einem strikten Schema | übernimmt nur eine vollständige Umordnung der angebotenen IDs je Gruppe; alles andere ergibt die feste Reihenfolge mit festem Status | Revision 3 mit demselben Inhalts-SHA-256, dazu die Herkunft der Reihenfolge |
| «Modell schreibt (Vergleichsweg)» | Frage, Fakten des Briefs, Passagen | Aussagen mit Zitaten | die bestehende Freigabeschranke: Code-Prüfungen, Quellenprüfung, Zahlenwächter, zweite Prüfung | nur freigegebene Aussagen, auf der KI-Fläche, mit Lauf-Etikett LIVE oder GESPEICHERT |

Kein Suchergebnis entscheidet, was freigegeben oder gezeigt wird: Auf beiden Routen zeigt die Belegantwort je Paar dieselben
Einheiten (Paar A 16, Paar B 12), mit «Agent» wie mit «Einfache Suche». Die Reihenfolge des Modells liess den Inhalts-SHA-256
in allen acht Produktantworten gleich (Revision 2 und Revision 3 nachgerechnet mit `evidence_order.content_sha256`).

## Ablauf

Das Manifest `manifest.json` stand vor dem ersten Lauf fest: zwölf Zellen, Code-Revision `5b580331`, Vergleich
`c0df10eba550…`, Routen und Modelle.

- Route Claude: `claude-opus-5-5`, effort `high`, 32 000 Ausgabe-Tokens, Grenze USD 40 für alle Bücher der Route.
- Route lokal: `qwen3:4b-instruct-2507-q4_K_M` über Ollama, ohne Kosten.

Je Route lief ein eigener API-Prozess mit eigener Kopie des Stores, eigenen Läufen und Büchern. Der Anthropic-Schlüssel ging
nur als `ANTHROPIC_API_KEY` in den Claude-Prozess. Die Zellen liefen nacheinander, erst lokal, dann Claude, je eine Konsole
gegen ihre API, gefahren mit Playwright wie eine Person. Gespeichert ist je Antwort:

- die Endansicht (`views/`) und die geöffneten Quellen;
- die Suchfakten, Modell-ID, Tokens, Dauer und gemessenen Kosten;
- die Antwort-ID und die Revision (`answers/`).

## Die zwölf Antworten

| Zelle | Weg | Route | Suchweg | Nachsuchen (ausgeführt / Aufträge) | Modellschritte | Tokens ein / aus | Kosten Modell (USD) | Kosten Prüfmodelle (USD) | Zeit (s) |
|---|---|---|---|---|---|---|---|---|---|
| P01 | Belegantwort, Paar A | lokal | Einfache Suche | - | 1 | 1548 / 138 | 0.000000 | 0.000000 | 11.3 |
| P02 | Belegantwort, Paar A | lokal | Agent | 2 / 2 | 3 | 11694 / 269 | 0.000000 | 0.000000 | 36.3 |
| P03 | Belegantwort, Paar A | Claude API | Einfache Suche | - | 1 | 2529 / 292 | 0.015956 | 0.000000 | 6.3 |
| P04 | Belegantwort, Paar A | Claude API | Agent | 2 / 2 | 3 | 18566 / 870 | 0.091664 | 0.000000 | 25.3 |
| P05 | Belegantwort, Paar B | lokal | Einfache Suche | - | 0 | 0 / 0 | 0.000000 | 0.000000 | 1.3 |
| P06 | Belegantwort, Paar B | lokal | Agent | 2 / 2 | 2 | 8923 / 146 | 0.000000 | 0.000000 | 19.3 |
| P07 | Belegantwort, Paar B | Claude API | Einfache Suche | - | 0 | 0 / 0 | 0.000000 | 0.000000 | 1.3 |
| P08 | Belegantwort, Paar B | Claude API | Agent | 2 / 2 | 2 | 13774 / 472 | 0.064536 | 0.000000 | 9.3 |
| V01 | Vergleichsweg, Paar A | lokal | Modell schreibt | - | 1 | 4644 / 696 | 0.000000 | 0.167007 | 50.6 |
| V02 | Vergleichsweg, Paar A | Claude API | Modell schreibt | - | 2 | 17166 / 4588 | 0.160424 | 0.603644 | 62.6 |
| V03 | Vergleichsweg, Paar B | lokal | Modell schreibt | - | 1 | 3360 / 844 | 0.000000 | 0.080076 | 46.4 |
| V04 | Vergleichsweg, Paar B | Claude API | Modell schreibt | - | 1 | 4920 / 1369 | 0.047060 | 0.069424 | 25.4 |

Die Zeit läuft auf der Produktseite vom Klick bis zur fertigen Ansicht, auf dem Vergleichsweg vom Klick bis zur Antwort der
API. Auf der Produktseite lief mit jeder Antwort «Modell ordnet»; die Modellschritte zählen Suche und Reihenfolge zusammen.

Was die Zellen zeigen:

- **Suchentscheid.** In allen vier Agent-Zellen brauchte das Modell beide erlaubten Suchaufträge, und beide liefen. Die
  einfache Suche fand für Paar A alle Teile von 11 der 13 gezeigten Sätze, für Paar B von 5 der 5. Bei P04 (Claude) fand die
  erste Nachsuche die beiden übrigen Sätze ganz, danach waren es 13 von 13. Bei P02 (lokal) fanden die Nachsuchen keinen
  Teil davon, es blieb bei 11 von 13. Für Paar B fügten die Nachsuchen auf beiden Routen nichts hinzu.
- **Reihenfolge.** Paar A bot 4 Gruppen an. Das lokale Modell gab sie in der festen Reihenfolge zurück (0 umgeordnet), Claude
  ordnete 1 Gruppe um, beide als vollständige Umordnung übernommen. Paar B hat keine Gruppe mit zwei Sätzen gleicher
  Position und Rolle: «Nichts zu ordnen: feste Reihenfolge», ohne Modellaufruf. Darum kostete P07 nichts.
- **Quellen.** Jede Quelle liess sich öffnen: Belegantwort Paar A 28 von 28, Paar B 17 von 17 in jeder Zelle; Vergleichsweg
  6 von 6, 17 von 17, 3 von 3, 2 von 2.
- **Vergleichsweg.** Freigegeben wurden: V01 5 Aussagen, V02 12, V03 1, V04 keine («Keine Aussage wurde übernommen.»).
  Jeder Lauf trägt das Etikett LIVE mit Route, Modell, Datum und Lauf-ID.

![Produktseite, Paar A auf der Claude-Route mit Agent und Modell ordnet: die Belegantwort, daneben der Suchentscheid auf der KI-Fläche](views/P04.webp){ width="720" }

> **Abbildung: Zelle P04.** Die Belegantwort (Revision 3, vom Modell geordnet) und der Suchentscheid des Agenten mit seinen
> zwei Nachsuchen, Ranglisten, Beiträgen und Modellschritten.

## Kosten

Kosten sind die Berechnung der Anwendung aus der Nutzung, die der Anbieter meldet, zu den Preisen in
`tools/commentary_rag/pricing.json` (Claude Opus 5.5: USD 4 je Million Eingabe-Tokens, USD 20 je Million Ausgabe-Tokens).
Sie sind keine Rechnung. Beispiel P03: 2529 × 4 / 10⁶ + 292 × 20 / 10⁶ = USD 0.015956, wie angezeigt.

- **Claude, Produktseite:** P03, P04 und P08, zusammen USD 0.172156. Nach dem Lauf stehen die Bücher der Modellschritte bei
  USD 0.140924 (Suche) und USD 0.031232 (Reihenfolge); jeder Schritt war gemessen, keiner blieb als Reservierung stehen.
- **Claude, Vergleichsweg:** V02 und V04, zusammen USD 0.207484, wie das Produktbuch der Route.
- **Prüfmodelle des Vergleichswegs:** USD 0.920151 über alle vier Läufe, auch auf der lokalen Route. Die Quellenprüfung und
  die zweite Prüfung laufen dort so, wie die Route sie einstellt (unverändert).
- **Haltebuch des Vergleichswegs:** Es steht nach jedem Lauf bei USD 0. Die Grenze von USD 100 für diese Läufe war nie nahe.

## Fehler

- Kein technischer Fehler (Überlast, Zeitlimit, fehlendes Modell), kein neuer Versuch.
- Feste Hinweise der Freigabeschranke, kein technischer Fehler:
  - V02: «Die zweite Prüfung lieferte für 1 von 12 Aussagen kein verwertbares Ergebnis (…); sie sind nicht übernommen.»
  - V04: keine Aussage übernommen.

## Erhans Urteil

**Urteile ausstehend.** Der Bogen `sheet.md` hat zwölf Blöcke in zufälliger Reihenfolge (Seed 20261220), einen je Antwort, und
140 Zeilen, eine je gezeigter Einheit. Die Route steht nur in `sheet-key.json`, die vor dem Urteil nicht geöffnet wird. Je
Einheit stehen drei Kästchen: belegt, passt zur Frage, Hinweis unvollständig. Je Antwort steht ein Kästchen: vollständig.

Der ausgefüllte Bogen kommt als `sheet-erhan.md` hierher; gezählt werden nur seine Kreuze, je Weg und Route mit Nenner:

```bash
python3 docs/evidence/2026-12-20-agent-live/scripts/count_sheet.py
```

## Prüfung

Eine nur lesende Codex-Prüfung nach AGENTS.md (Review), jede Runde aus einem sauberen, abgetrennten Worktree des geprüften
Stands, mit `codex review` (Codex CLI 0.179.0, `sandbox_mode=read-only`, `features.memories=false`).

| Runde | Modell | Aufwand | Revision | Umfang | Ergebnis |
|---|---|---|---|---|---|
| Prüfung | `gpt-6.3-astra` | `ultra` | `34a088cc` | `git diff c87d8550..34a088cc` gegen die Kriterien des Tickets | 2 P1, 3 P2, korrigiert in `5b580331` |
| Nachprüfung | `gpt-6.3-astra` | `ultra` | `5b580331` | `git diff 34a088cc..5b580331`, nur die Korrekturen | 0 P1, 2 P2, 2 P3 |
| Zusätzliche Runde, auf Erhans Wort | `gpt-6.3-astra` | `ultra` | `5d8a0ca6` | `git diff a913cad0..5d8a0ca6`, nur die Korrekturen der vier Punkte | kein Befund |

Die vier Punkte der Nachprüfung liess Erhan in diesem PR korrigieren, je mit einem Test, der den Fehler zuerst rot zeigte
(`tools/commentary_rag/test_model_step_limit.py`, `apps/tarifguard/tests/unit/agent-search.test.tsx` und
`evidence-order.test.tsx`):

- **Bücher je Route (Punkte 1 bis 3, `f3018137`).** Die Route hält ihre Grenze einmal fest (`analyst-<route>-limit.json`).
  Jede Reservierung, jeder Halt des Vergleichswegs und jedes Lesen nimmt die eine Sperre der Route und prüft die
  festgehaltene Grenze, den Pin des Produktbuchs und die erste Zeile älterer Schrittbücher, bevor etwas geschrieben wird.
  Ein Vergleich unter einer falschen Grenze wird vor seiner Schleife abgelehnt und schreibt nichts; unter der richtigen
  Grenze läuft er wieder. Die lokale Route liest die Schrittbücher unter der Sperre.
- **Konsole (Punkt 4, `5d8a0ca6`).** Kosten gelten nur in ganzen Mikro-Dollar, und die Summe muss der Summe der Schritte in
  ganzen Mikro-Dollar genau gleichen.

Die zusätzliche Runde meldete keinen Befund. Sie führte eigene Prüfungen im Speicher aus, nicht die volle Testsuite und
keinen Live-Aufruf. Die Live-Läufe liefen vorher auf `5b580331`; die Korrekturen ändern weder eine gezeigte Einheit noch den
Vergleichsweg. Die sechs Inhalts-Hashes der Reihenfolge und die vier Export-Digests von `decision_export.py` sind vor und
nach den Korrekturen gleich. Die Bücher der Live-Läufe öffnen mit dem neuen Code (an Kopien geprüft: Claude-Schritte
USD 0.172156, alle Bücher der Route USD 0.379640).

## Grenzen

- Ein Bewerter, der das System kennt.
- Zwei Paare, jede Zelle einmal erzeugt, Entwicklungsmaterial.
- Keine Hochrechnung und keine Rangfolge über die Zählungen hinaus.
- Die Zeiten stammen von einem Rechner zu einer Stunde, das lokale Modell auf demselben Rechner.
- Die Läufe exportierten keine Traces, weil kein Collector lief. Die Spuren der neuen Schritte sind offline geprüft
  (`test_agent_route.py`), live nicht.
- Ob die Nachsuche des Agenten bessere Belege findet und ob die Reihenfolge des Modells besser lesbar ist, ist nicht
  evaluiert; die Konsole sagt das bei jedem Suchentscheid und jeder Reihenfolge.

## Nachrechnen

```bash
python3 docs/evidence/2026-12-20-agent-live/scripts/table.py
python3 docs/evidence/2026-12-20-agent-live/scripts/build_sheet.py
python3 docs/evidence/2026-12-20-agent-live/scripts/count_sheet.py docs/evidence/2026-12-20-agent-live/sheet.md
```

`table.py` gibt die Tabelle oben aus den gespeicherten Antworten aus, `build_sheet.py` baut Bogen und Schlüssel neu, gleich
Byte für Byte. Die Läufe selbst wiederholen die Treiber in `scripts/live/`. `start-api.sh` startet eine API je Route,
`run-cell.py` fährt eine Zelle des Manifests gegen die Konsole ihrer Route. Ein neuer Lauf kostet wieder Geld und braucht
Erhans Entscheid.

## Was wo steht

| Datei | Inhalt |
|---|---|
| `manifest.json` | die zwölf Zellen, Routen, Modelle, Regeln, vor dem ersten Lauf geschrieben |
| `answers/<Zelle>.json` | was die Konsole zeigte, die Antworten der API (Antwort-ID, Revision, Fakten), die geöffneten Quellen |
| `views/<Zelle>.webp` | die Endansicht jeder Antwort |
| `sheet.md`, `sheet-key.json` | Erhans Bogen ohne Route, und der Schlüssel |
| `scripts/` | Tabelle, Bogen, Zählung, Treiber der Läufe |
