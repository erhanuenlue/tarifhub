# 2026-12-20: Agent live, gemessener Modellweg und Reihenfolge des Modells (PR #224)

**Ergebnis.** Auf der Produktseite `/change-analyst` wählt man für den vorbereiteten Vergleich 1. Januar 2026 → 1. Juli 2026
den Suchweg «Einfache Suche» (Vorgabe) oder «Agent» und die Reihenfolge «Feste Reihenfolge» (Vorgabe) oder «Modell ordnet».
Die Belegantwort baut weiterhin Code aus gespeicherten, geprüften Belegen. Mit «Agent» entscheidet ein Modell, ob nachgesucht
wird, mit welchen Suchwörtern und, auf Wunsch, in welchen Ausgaben (das Werkzeug `search_commentary`,
`tools/commentary_rag/agent_search.py:518` bis `:545`; im vorbereiteten Vergleich steht nur die Ausgabe vom 1. Juli 2026 zur
Wahl, `tools/commentary_rag/analyst_api.py:3232`). Mit «Modell ordnet» ordnet es die Sätze innerhalb gleicher Position und
Rolle. Was gezeigt und freigegeben wird, entscheidet allein Code; das Modell schreibt kein Wort der Seite. Die Seite zeigt den
Suchentscheid als Fakten, die Code zählt: Nachsuchen, Ranglisten aus Passagen-IDs, Beitrag zu jedem gezeigten Satz, feste
Statustexte, je Modellschritt Modell-ID, Tokens, Dauer und gemessene Kosten. Der bisherige Weg, auf dem das Modell die Antwort
schreibt, steht als «Modell schreibt (Vergleichsweg)» auf einer eigenen, gekennzeichneten Seite, mit einem Lauf-Etikett je Lauf
und der festen Tafel «Warum die Belegantwort».

Zwölf Antworten liefen am 20. Dezember 2026 **LIVE** auf beiden Routen, ohne technischen Fehler und ohne neuen Versuch.
Gemessene Kosten zusammen **USD 1.299791**: Claude USD 0.379640, die Prüfmodelle des Vergleichswegs USD 0.920151.
Erhans Urteile über 140 Zeilen, die 51 verschiedene Einheiten zeigen: belegt 122 von 122 Zeilen mit Quelle, passt zur Frage
116 von 140, Hinweis unvollständig 18 von 18 Hinweisen, vollständig 10 von 12 Antworten. Eine wieder gezeigte Einheit ist
dasselbe Urteil, und der Bogen ist nicht verblindet (Abschnitt «Erhans Urteil»).

**Gemessen, nicht evaluiert.** Die Läufe messen, was geschah: Suchaufträge, Beiträge der Suchen, Kosten, Zeiten, geöffnete
Quellen. Ob der Agent bessere Belege findet, zeigen vier Zellen mit je einem Lauf nicht (Abschnitt «Suchentscheid: gemessen,
nicht evaluiert»).

Einordnung: project work, gebaut auf der inherited base (commit 530f850, 3. Juli 2026).

*Nachtrag vom 24. Dezember 2026:* In den Läufen zu Paar B steht der Satz zum Referenzdokument als «Grund der Änderung», so war er am
20. Dezember freigegeben, und so beurteilte Erhan ihn auf dem [Bogen](sheet-erhan.md). Am 24. Dezember las er ihn noch einmal und nennt ihn eine
Beschreibung. Die Läufe, der Bogen und sein Urteil von damals bleiben unverändert, die laufende Antwort zeigt seither die neue Überschrift
([2026-12-24](../2026-12-24-all-changed-positions.md)).

## Was das Modell zur Laufzeit tut

| Weg | Was das Modell bekommt | Was es zurückgeben darf | Was Code daraus macht | Was die Seite zeigt |
|---|---|---|---|---|
| Belegantwort, «Einfache Suche» | nichts | nichts | Revision 1 aus Belegen und Freigaben, Revision 2 mit der hybriden Rangliste der Frage | die Belegantwort, ohne Modell |
| Belegantwort, «Agent» | Frage, Ausgaben, die 10 Passagen der einfachen Suche | höchstens 2 Suchaufträge über das Werkzeug `search_commentary` (Suchwörter, auf Wunsch Ausgaben), oder das Ende | führt jeden gültigen Auftrag gegen den Index aus (hybrid, e5), lehnt ungültige, wiederholte und fremde Ausgaben mit festem Status ab | Revision 2 unverändert, daneben die Suchfakten auf der KI-Fläche: nur IDs, Zähler, Ränge, Nutzungszahlen, feste Texte |
| Belegantwort, «Modell ordnet» | die IDs und freigegebenen Texte der Gruppen mit zwei oder mehr Sätzen gleicher Position und Rolle | `{"groups":[{group, order}]}` unter einem strikten Schema | übernimmt nur eine vollständige Umordnung der angebotenen IDs je Gruppe; alles andere ergibt die feste Reihenfolge mit festem Status | Revision 3 mit demselben Inhalts-SHA-256, dazu die Herkunft der Reihenfolge |
| «Modell schreibt (Vergleichsweg)» | Frage, Fakten des Briefs, Passagen | Aussagen mit Zitaten | die bestehende Freigabeschranke: Code-Prüfungen, Quellenprüfung, Zahlenwächter, zweite Prüfung | nur freigegebene Aussagen, auf der KI-Fläche, mit Lauf-Etikett (in diesen Läufen LIVE) |

Kein Suchergebnis entscheidet, was freigegeben oder gezeigt wird: Die Belegantwort steht fest, bevor das Modell gefragt wird
(`tools/commentary_rag/analyst_api.py:3005`, der Suchschritt folgt in `:3012`). Auf beiden Routen zeigt die Belegantwort je Paar
dieselben Einheiten (Paar A 16, Paar B 12), mit «Agent» wie mit «Einfache Suche». Die Reihenfolge des Modells liess den
Inhalts-SHA-256 in allen acht Produktantworten gleich (Revision 2 und Revision 3 nachgerechnet mit
`evidence_order.content_sha256`).

## Ablauf

Das Manifest `manifest.json` stand vor dem ersten Lauf fest: zwölf Zellen, Code-Revision `5b580331`, Vergleich
`c0df10eba550…`, Routen und Modelle.

- Route Claude: `claude-opus-5-5`, effort `high`, 32 000 Ausgabe-Tokens, Grenze der Bücher USD 40.
- Route lokal: `qwen3:4b-instruct-2507-q4_K_M` über Ollama, ohne Kosten, Grenze der Bücher USD 0.

Je Route lief ein eigener API-Prozess mit eigener Kopie des Stores, eigenen Läufen und Büchern. Der Anthropic-Schlüssel ging
nur als `ANTHROPIC_API_KEY` in den Claude-Prozess. Die Zellen liefen nacheinander, erst lokal, dann Claude, je eine Konsole
gegen ihre API, gefahren mit Playwright wie eine Person. Gespeichert ist je Antwort:

- die Endansicht (`views/`) und die geöffneten Quellen;
- die Suchfakten, Modell-ID, Tokens, Dauer und gemessenen Kosten;
- die Antwort-ID und die Revision (`answers/`).

### Drei Grenzen

| Grenze | Wo sie steht | Was sie begrenzte | Stand nach den Läufen |
|---|---|---|---|
| USD 40 | `manifest.json`, `routes.claude.limit_usd`; der Claude-API als `TARIFHUB_ANALYST_LIMIT_USD` übergeben (`scripts/live/start-api.sh:25`) | die Ausgaben der Claude-Route: jede Reservierung eines Modellschritts von Suche und Reihenfolge der Produktseite (`tools/commentary_rag/agent_search.py:341`) und die Zulassung jedes Vergleichslaufs (`tools/commentary_rag/evidence_agent.py:1210`). Den schlimmsten Fall eines Vergleichslaufs bucht das Haltebuch ohne Prüfung gegen die Grenze (`agent_search.py:347` bis `:349`); die Zulassung des Laufs rechnet ihn danach mit | USD 0.379640 gebucht |
| USD 0 | `manifest.json`, `routes.local.limit_usd` | die Bücher der lokalen Route; das lokale Antwortmodell kostet nichts | USD 0 gebucht |
| USD 100 | `manifest.json`, `rules.stop_usd` | die Stoppregel für alle zwölf Läufe zusammen, Claude und Prüfmodelle; kein Code setzt sie durch | USD 1.299791 gemessen |

Die Kosten der Prüfmodelle des Vergleichswegs (USD 0.920151) stehen in keinem Buch der Routen; die Stoppregel des Manifests
umfasst sie. Die Stände der Bücher stammen aus den Büchern der Läufe in der lokalen Arbeitskopie (Abschnitt «Was nicht
nachrechenbar ist»).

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

Auf der Produktseite lief mit jeder Antwort «Modell ordnet»; die Modellschritte zählen Suche und Reihenfolge zusammen.

**Die Zeiten der beiden Wege messen Verschiedenes und sind nicht vergleichbar.** Auf der Produktseite beginnt die Zeit vor dem
Laden der Seite: Seite laden, warten, bis «Fragen» bereit ist, Frage, Suchweg und Reihenfolge wählen, klicken, warten, bis die
Ansicht fertig ist (`scripts/live/product-page.cjs:27` bis `:40`). Auf dem Vergleichsweg beginnt sie unmittelbar vor dem Klick
und endet mit der Antwort der API (`scripts/live/comparison-page.cjs:56` bis `:68`).

### Suchentscheid: gemessen, nicht evaluiert

Gemessen, aus den Antworten des Agenten in `answers/P02.json`, `P04.json`, `P06.json` und `P08.json` (Felder `searches`,
`after`, `steps`, `cost_usd`, `elapsed_ms`):

- Alle vier Agent-Zellen nutzten beide erlaubten Suchaufträge, und beide liefen.
- Ganz gefundene Sätze fügten die Nachsuchen in einer Zelle hinzu: P04 (Claude), von 11 auf 13 der 13; die erste Nachsuche fand
  die beiden übrigen ganz. In P02 (lokal) blieb es bei 11 von 13, in P06 (lokal) und P08 (Claude) bei 5 von 5.
- In beiden Zellen von Paar B hatte die einfache Suche schon 5 von 5 Sätzen ganz gefunden; das Modell suchte trotzdem zweimal.
- Kosten und Zeit der Suchschritte, vom Server gemessen: Claude P04 USD 0.076388 in 9.4 s, P08 USD 0.064536 in 8.4 s, zusammen
  USD 0.140924; lokal P02 USD 0 in 20.5 s, P06 USD 0 in 17.9 s.

Nicht gezeigt: Vier Zellen, je ein Lauf, zwei Paare sagen nichts darüber, ob der Agent allgemein bessere Belege findet oder
erkennt, wann keine Nachsuche nötig ist. Erhans Bogen beurteilt die gezeigten Antworten, nicht die Suche.

Worauf die Vorgabe «Einfache Suche» beruht: auf dem Vergleich von fester Suche (Top 10) und begrenztem Agenten in der Messung
vom 11. Dezember, in der früheren Antwortform, in der das Modell die Antwort schrieb ([Z4 primary run](../2026-12-11-z4-primary-run.md),
Abschnitt 4: nach dem einzigen Prüfmodell, das die Schwellen erreicht, 19 `ja` für den Agenten und 18 für die feste Suche von
je 20, kein Unterschied gezeigt), und auf den Zeilen zum Agenten in
[Changes since the interim reports](../../method/changes-since-interim-reports.md) (Zeile X-03 und «The agent without a measured
advantage»): Die feste Top-10-Suche bleibt die Vorgabe, der Agent wird nicht als Vorgabe empfohlen.

### Reihenfolge, Quellen, Vergleichsweg

- **Reihenfolge.** Paar A bot 4 Gruppen an. Das lokale Modell gab sie in der festen Reihenfolge zurück (0 umgeordnet), Claude
  ordnete 1 Gruppe um, beide als vollständige Umordnung übernommen. Paar B hat keine Gruppe mit zwei Sätzen gleicher
  Position und Rolle: «Nichts zu ordnen: feste Reihenfolge», ohne Modellaufruf. Darum kostete P07 nichts.
- **Quellen.** Die Treiber protokollierten 208 Öffnungen, jede als geöffnet: 180 auf der Produktseite (Paar A 28, Paar B 17
  je Zelle) und 28 auf dem Vergleichsweg (V01 6, V02 17, V03 3, V04 2). Gemessen ist je Öffnung: Der Betrachter wurde
  sichtbar. Danach warteten die Treiber auf ein Bild-Element oder eine Tabelle im Betrachter, schrieben `ok: true` aber, ohne
  das Ergebnis dieses Wartens zu lesen; ob das Element vorlag, ist darum nicht belegt. Jede Öffnung dauerte höchstens 381 ms;
  das schliesst nur aus, dass das Warten seine Grenze von 60 s erreichte (Feld `ms` in `answers/<Zelle>.json`;
  `scripts/live/product-page.cjs:68` bis `:82`, `scripts/live/comparison-page.cjs:84` bis `:103`). Nicht gemessen sind
  ausserdem: dass das Bild dekodiert und gezeichnet war, die Markierung, die Identität des Dokuments. Auf dem Vergleichsweg
  klickten die Treiber nur die Knöpfe `open-*` und `agent-citation`; 24 weitere
  Quellenknöpfe blieben ungeklickt: die Belege einzelner Aussagen (`agent-amendment`, je 2 in V01 und V02) und die fünf
  Passagen der Ausgangsauswahl je Lauf (gezählt im Feld `text` von `answers/V01.json` bis `V04.json`: die Kennzeichen «vom
  Brief geprüft» und die Einträge der Liste «Ausgangsauswahl»). Die gespeicherten Bildschirmfotos der 208 Öffnungen belegen
  das Zeichnen nicht: In 98, alle aus PDF-Dokumenten, zeigt der Betrachter im Moment der Aufnahme Kopf, Seitenzahl und Links,
  aber kein Seitenbild. Methode: Anteil dunkler Bildpunkte (Grauwert unter 200) in der Bildfläche des Betrachters, höchstens
  0.5 % bei diesen 98 und mindestens 2.4 % bei den übrigen 110, dazu Stichproben beider Gruppen von Auge; die übrigen 110
  zeigen eine Seite, eine Tabelle oder den Text einer Passage. Die Bildschirmfotos liegen in der lokalen Arbeitskopie, nicht im
  Repository. Die Treiber bleiben, wie sie am 20. Dezember liefen. Offen: die strenge Prüfung (jeder Quellenknopf, ein
  misslungenes Warten lässt den Lauf scheitern) gehört in das folgende Ticket des Abnahmetests.
- **Vergleichsweg.** Freigegeben wurden: V01 5 Aussagen, V02 12, V03 1, V04 keine («Keine Aussage wurde übernommen.»).
  Jeder Lauf trägt das Etikett LIVE mit Route, Modell, Datum und Lauf-ID.
- **Gespeicherte Läufe.** Beim Schreiben dieser Seite konnte die echte Konsole einen gespeicherten Lauf nicht öffnen: Das
  Etikett GESPEICHERT war nur gegen den Mock getestet, und die echte API sendet für einen erzeugten Lauf nie `replay` oder
  `mock`. Seit dem Ticket «stored runs» öffnen alle zwölf Läufe in der echten Konsole, gekennzeichnet (Abschnitt
  «Gespeicherte Läufe»).

![Produktseite, Paar A auf der Claude-Route mit Agent und Modell ordnet: die Belegantwort, daneben der Suchentscheid auf der KI-Fläche](views/P04.webp){ width="720" }

> **Abbildung: Zelle P04.** Die Belegantwort (Revision 3, vom Modell geordnet) und der Suchentscheid des Agenten mit seinen
> zwei Nachsuchen, Ranglisten, Beiträgen und Modellschritten. Die Ansicht und der gespeicherte Seitentext der vier
> Agent-Zellen (`answers/P02.json` bis `P08.json`, Feld `state.text`) entstanden vor der Korrektur des Satzes über das Modell
> (Abschnitt «Prüfung des Schlussberichts», B6); sie zeigen noch «Das Modell entscheidet nur, ob im Kommentar nachgesucht
> wird.»

## Kosten

Kosten sind die Berechnung der Anwendung aus der Nutzung, die der Anbieter meldet, zu den Preisen in
`tools/commentary_rag/pricing.json` (Claude Opus 5.5: USD 4 je Million Eingabe-Tokens, USD 20 je Million Ausgabe-Tokens), für die Prüfmodelle zu den Preisen in `claim_verifier.json` und `judge_v2.json` im selben Ordner (ergänzt am 1. Januar 2027).
Sie sind keine Rechnung. Beispiel P03: 2529 × 4 / 10⁶ + 292 × 20 / 10⁶ = USD 0.015956, wie angezeigt.

- **Claude, Produktseite:** P03, P04 und P08, zusammen USD 0.172156. Nach dem Lauf stehen die Bücher der Modellschritte bei
  USD 0.140924 (Suche) und USD 0.031232 (Reihenfolge); jeder Schritt war gemessen, keiner blieb als Reservierung stehen.
- **Claude, Vergleichsweg:** V02 und V04, zusammen USD 0.207484, wie das Produktbuch der Route.
- **Prüfmodelle des Vergleichswegs:** USD 0.920151 über alle vier Läufe, auch auf der lokalen Route. Die Quellenprüfung und
  die zweite Prüfung laufen dort so, wie die Route sie einstellt (unverändert).
- **Haltebuch des Vergleichswegs:** Es steht nach jedem Lauf bei USD 0.
- **Stoppregel des Manifests:** USD 100 für alle zwölf Läufe zusammen; gemessen wurden USD 1.299791.

## Fehler

- Kein technischer Fehler (Überlast, Zeitlimit, fehlendes Modell), kein neuer Versuch.
- Feste Hinweise der Freigabeschranke, kein technischer Fehler:
  - V02: «Die zweite Prüfung lieferte für 1 von 12 Aussagen kein verwertbares Ergebnis (…); sie sind nicht übernommen.»
  - V04: keine Aussage übernommen.

## Erhans Urteil

Der Bogen `sheet.md` hat zwölf Blöcke in zufälliger Reihenfolge (Seed 20261220), einen je Antwort, und 140 Zeilen, eine je
gezeigter Einheit. Je Einheit stehen drei Kästchen: belegt, passt zur Frage, Hinweis unvollständig. Je Antwort steht ein
Kästchen: vollständig. Route und Modell nennt der Bogen nicht; sie stehen in `sheet-key.json`. Erhan hat alle zwölf Blöcke
selbst an den Originalen des BAG beurteilt (Fassungen vom 1. Januar und 1. Juli 2026, je PDF und Arbeitsmappe). Sein Bogen
ist `sheet-erhan.md`.

### Prüfung des Bogens

`scripts/check_sheet.py` liest `sheet.md` und `sheet-erhan.md` und endet mit 0:

- `sheet-erhan.md` unterscheidet sich von `sheet.md` nur in Kreuzen: in 150 der 662 Zeilen, alle auf einer Zeile «Urteil:»
  oder «Antwort … als Ganzes:», sonst keine Abweichung.
- Jede der 140 Zeilen trägt mindestens ein Kreuz. Ohne «vollständig» sind zwei Antworten: A04 und A09.
- Die 140 Zeilen zeigen 51 verschiedene Einheiten: 33 stehen mehrfach im Bogen (in zusammen 122 Zeilen), 18 einmal. Eine
  Einheit ist, was ihre Zeile nach der Nummer zeigt: Art und Text so, wie die Konsole sie zeigte. Derselbe Satz unter einer
  anderen Position oder mit einem anderen Bezug ist eine andere Einheit. Jede mehrfach gezeigte Einheit trägt überall
  dieselben Kreuze.
- 122 Zeilen nennen eine Quelle (Seite oder Zelle eines Dokuments). 18 sind Hinweise ohne Quelle, etwa «Keine freigegebene
  Vorgeschichte vorhanden». Ein Hinweis kann nicht «belegt» sein: «belegt» zählt darum über die Zeilen mit Quelle,
  «Hinweis unvollständig» über die Hinweise.

### Zählung

`scripts/count_sheet.py` zählt nur Erhans Kreuze, je Weg (`produkt`: Belegantwort der Produktseite, `vergleich`:
Vergleichsweg) und Route, einmal über die Zeilen und einmal über die verschiedenen Einheiten:

| Weg | Route | Zeilen | belegt (mit Quelle) | passt zur Frage | Hinweis unvollständig (Hinweise) | vollständig |
|---|---|---|---|---|---|---|
| produkt | claude | 56 | 48 von 48 | 46 von 56 | 8 von 8 | 4 von 4 |
| produkt | local | 56 | 48 von 48 | 46 von 56 | 8 von 8 | 4 von 4 |
| vergleich | claude | 18 | 16 von 16 | 14 von 18 | 2 von 2 | 1 von 2 |
| vergleich | local | 10 | 10 von 10 | 10 von 10 | 0 von 0 | 1 von 2 |
| alle | beide | 140 | 122 von 122 | 116 von 140 | 18 von 18 | 10 von 12 |

| Weg | Route | Einheiten | belegt (mit Quelle) | passt zur Frage | Hinweis unvollständig (Hinweise) | vollständig |
|---|---|---|---|---|---|---|
| produkt | claude | 28 | 24 von 24 | 23 von 28 | 4 von 4 | - |
| produkt | local | 28 | 24 von 24 | 23 von 28 | 4 von 4 | - |
| vergleich | claude | 18 | 16 von 16 | 14 von 18 | 2 von 2 | - |
| vergleich | local | 10 | 10 von 10 | 10 von 10 | 0 von 0 | - |
| alle | beide | 51 | 45 von 45 | 42 von 51 | 6 von 6 | - |

Je Weg und Route zählt eine Einheit einmal, auch wenn sie in mehreren Antworten steht; die Zeile «alle» zählt jede der 51
Einheiten einmal. Auf der Produktseite zeigen die vier Antworten einer Route je Paar dieselben Einheiten, mit «Einfache Suche»
wie mit «Agent»: darum 28 Einheiten in 56 Zeilen. Kein Kreuz steht ausserhalb seines Nenners («belegt» auf einem Hinweis,
«Hinweis unvollständig» auf einer Zeile mit Quelle).

**Was die Zählung nicht zeigt.** Es gelten die Grenzen unten: ein Bewerter, der das System kennt; zwei Paare, jede Zelle einmal
erzeugt; keine Hochrechnung. Dazu kommen zwei, die nur den Bogen betreffen:

- Wieder gezeigte Einheiten sind dasselbe Urteil, wieder gezeigt, und keine unabhängigen Beobachtungen. Darum stehen die
  Zahlen über Zeilen und über Einheiten nebeneinander.
- Verdeckt war nur das Etikett der Route. Diese Seite nennt je Zelle die Route und die Zahl der freigegebenen Aussagen
  (Abschnitte «Die zwölf Antworten» und «Reihenfolge, Quellen, Vergleichsweg»). Darum lässt sich die Route eines Blocks aus
  seiner Länge erschliessen: auf dem Vergleichsweg in Paar A 7 Zeilen lokal und 15 Claude, in Paar B je 3 Zeilen mit einer
  freigegebenen Aussage lokal und keiner bei Claude. Auf der Produktseite zeigen beide Routen dieselben Einheiten; in Paar A
  steht bei Claude eine Gruppe umgeordnet. Der Bogen ist nicht verblindet.

```bash
python3 docs/evidence/2026-12-20-agent-live/scripts/check_sheet.py
python3 docs/evidence/2026-12-20-agent-live/scripts/count_sheet.py
```

### Offene Punkte aus dem Bogen

Erhans Befunde. Dieser PR ändert keinen Produktcode; jeder Punkt bleibt offen.

- **a) Referenzdatum bei 1012.00 und 1745.00.** A04 und A09 (Vergleichsweg, Paar B: V04 Claude, V03 lokal) sagen nicht, dass
  das Referenzdokument in der Spalte Bemerkungen von «gültig ab 01.02.2022» auf «gültig ab 01.02.2026» nachgeführt ist. Erhan
  beurteilte beide als unvollständig; es sind die zwei Antworten ohne «vollständig». Die Belegantwort der Produktseite zeigt
  beide Wortlaute (A02.02 und A02.07, ebenso in A03, A06 und A08).
- **b) Inkrafttreten bei 4700.00.** Die Belegantwort zeigt für 4700.00 «Kein Inkrafttreten für diese Änderung freigegeben»
  (A01.11, A05.11, A07.11, A11.11), obwohl der Kommentar des BAG das Inkrafttreten per 1. Juli 2026 bestätigt. Die Ursache ist
  weder eine falsche Zuordnung noch ein Freigabeentscheid, sondern die Brückenregel des Freigabebogens:
  - Der Satz «Diese Änderungen, bei denen es sich um im Verhältnis zu transAL-2 vorgezogene Massnahmen handelt, treten per
    1. Juli 2026 in Kraft.» (Kommentar S. 5, Abschnitt 2.4) wurde 4700.00 angeboten, als Zeile Z05 des Freigabebogens, aber
    gesperrt: «Keine Brücke zu 4700.00: weder Nummer, Titel, Bezeichnung noch Nachbarsatz»
    (`docs/evidence/2026-12-20-evidence-answer/approval-sheet.md:250` bis `:254`). Eine gesperrte Zeile hat kein Kästchen;
    Erhan konnte sie nicht freigeben.
  - Code bietet eine Brücke nur an, wenn der Satz die Nummer oder die Bezeichnung der Position nennt, der Titel seines
    Abschnitts die Nummer nennt oder der Satz unmittelbar davor oder danach Nummer oder Bezeichnung trägt
    (`tools/commentary_rag/approval_sheet.py:157` bis `:235`); ohne Brücke sperrt er die Zeile (`:323` bis `:326`). Der Satz
    sagt «Diese Änderungen», der Titel von Abschnitt 2.4 lautet «Tarifanpassung Analysenliste aufgrund Empfehlung Runder
    Tisch Kostendämpfung», und die Sätze davor und danach nennen weder 4700.00 noch die Bezeichnung «Auftragstaxe».
  - `docs/evidence/2026-12-20-evidence-answer/approvals.json` hat darum für 4700.00 keine freigegebene Zeile der Rolle
    Inkrafttreten (Z05 mit Status `blocked`). Die Belegantwort setzt für jede Änderung ohne eine solche Zeile den festen
    Hinweis (`tools/commentary_rag/evidence_answer.py:972` bis `:986`).
  - Der Vergleichsweg zeigte denselben Satz in V01 als Aussage, von den Prüfmodellen bestätigt (A10.05).
- **c) Hinweise zu fehlenden Freigaben und Prüfergebnissen.** Mehrere sagen zu wenig. Erhan kreuzte bei allen 18 Hinweisen
  «Hinweis unvollständig» an. Es sind 6 verschiedene: «Keine freigegebene Vorgeschichte vorhanden» (mit 1012.00, mit 1745.00
  und für das Paar), «Kein Inkrafttreten für diese Änderung freigegeben», «Keine Aussage wurde übernommen.» und «Die zweite
  Prüfung lieferte für 1 von 12 Aussagen kein verwertbares Ergebnis (…)». So sagt der Hinweis zu 4700.00 nicht, dass ein Satz
  zum Inkrafttreten vorliegt und von Code gesperrt wurde (Punkt b).
- **d) Hintergrundsätze, die nur mittelbar zur Frage gehören.** Einige belegte Sätze beziehen sich nur mittelbar auf die
  Frage: 10 Zeilen mit Quelle sind belegt, aber nicht «passt zur Frage», 4 verschiedene Einheiten. Auf der Produktseite sind
  es zwei Sätze der Vorgeschichte zu 1368.00 (der Antrag vom 6. Dezember 2024 und die Berechnung des Tarifs von 59.4 TP, der
  am 1. Juli 2025 in Kraft trat; je viermal gezeigt), auf dem Vergleichsweg in V02 die Kumulierbarkeit der Zuschläge 4707.10 und 4707.20 und die
  Geburtenzahlen. Von den 18 Hinweisen sind 14 nicht «passt zur Frage».

**Nachtrag vom 22. Dezember 2026: was aus den vier Punkten wurde.** Der Text oben bleibt, wie er am 20. Dezember stand.

- **a) bleibt eine Grenze.** Das Modell liess das Referenzdatum weg; nur neue Modellläufe könnten das ändern. Die amtliche
  Zeile über der Antwort, die Code schreibt, sagt, dass der veröffentlichte Text geändert ist, und die Belegantwort zeigt
  beide Wortlaute.
- **b) ist gelöst, seit PR #229.** Erhan hat die Zeile Z05 auf dem Freigabebogen freigegeben, und die Belegantwort zeigt das
  Inkrafttreten für 4700.00 ([Nachweis](../2026-12-20-in-force-bridge.md)).
- **c) ist für neue Antworten ergänzt.** Seit PR #229 tragen die Hinweise der Belegantwort den Stand der Prüfung. Die zwei
  Hinweise des Vergleichswegs, «Keine Aussage wurde übernommen.» und der zur zweiten Prüfung, haben mit PR #248 je eine
  erklärende Zeile bekommen. Die gespeicherten Läufe zeigen, was damals gezeigt wurde, und Erhans Urteil darüber gilt.
- **d) bleibt eine Grenze.** Die Sätze in V02 sind Sätze des Modells; nur neue Läufe könnten sie ändern. Die zwei Sätze der
  Vorgeschichte zu 1368.00 auf der Produktseite hat Erhan freigegeben (Z17 und Z19 des Freigabebogens).

## Gespeicherte Läufe

Die zwölf Läufe öffnen in der echten Konsole als gespeicherte Läufe, ohne Modell, ohne Schlüssel und ohne Ollama: die Liste
unter `/change-analyst/gespeichert` (verlinkt auf der Produktseite und auf dem Vergleichsweg) mit Zelle, Seite und Weg, Paar,
Route, Modell, Nachsuchen, Tokens, Kosten und Dauer aus den gespeicherten Dateien; ein Lauf der Produktseite unter
`/change-analyst/gespeichert/P0x`, einer des Vergleichswegs unter `/change-analyst/vergleichsarm/gespeichert/V0x`. Jeder trägt
das Etikett GESPEICHERT mit Route, Modell, Datum und ID des Laufs.

- **Nur aus gepinnten Dateien.** Die API (`GET /api/v1/stored-runs`, `tools/commentary_rag/stored_runs.py`) liest nur, was
  `stored-runs.json` mit SHA-256 festhält. Eine Datei mit anderem Hash wird nicht gezeigt; die Liste nennt den Lauf mit festem
  Text. Kein Modell, kein Anbieter, keine Prüfung, kein Store und kein Buch liegt auf diesem Weg.
- **Byte für Byte.** Die Dateien bleiben, wie sie sind. Die API ändert beim Ausliefern genau ein Feld: Jede Belegantwort sagt
  `mode` «Wiedergabe», wo ihre Datei «LIVE» sagt (sie lief an diesem Tag live), und ein Lauf des Vergleichswegs trägt
  `replay: true`. Alle übrigen Schlüssel und Werte sind die der Datei.
- **Die Form des Tages.** PR #229 änderte die Belegantwort nach diesen Läufen unter demselben Schemanamen; die Leser für
  Live-Antworten lehnen die gespeicherten Körper ab und bleiben so streng (`stored/proof/red-*.txt`). Ein zweiter, strenger Leser
  für genau die Form vom 20. Dezember (Stand `fa901d67`) liest sie, in API und Konsole (`stored_shape.py`,
  `apps/tarifguard/lib/stored-shape.ts`); beide stehen mit ihrem Hash in `stored-runs.json`. Ein gespeicherter Lauf zeigt darum
  weder «Stand der Prüfung» noch «Unterschied im Wortlaut»; eine feste Zeile neben dem Etikett sagt, dass beides erst nach
  diesem Lauf kam.
- **Freigaben.** Eine gespeicherte Belegantwort wird nur gezeigt, solange jeder Kommentarsatz darin in der geltenden
  Freigabedatei so freigegeben ist wie am Tag des Laufs: gleiche Zeilen-ID, gleiches Ziel, gleicher Hash des Textes, gleiche
  Rolle, Änderungen, Textstellen und Brücken. Die Bogen-ID im Verweis zählt nicht (sie änderte sich mit PR #229). Sonst wird
  der Lauf mit festem Text zurückgehalten. Paar A wurde mit den Freigaben vom 20. Dezember gebaut, vor der Freigabe von Z05:
  Seine Läufe zeigen den Hinweis «Kein Inkrafttreten für diese Änderung freigegeben» und eine feste Zeile, dass sich die
  Freigaben seither geändert haben. Rolle, Änderungen, Textstellen und Brücken zählen erst seit dem 22. Dezember 2026; vorher
  entschieden nur Zeilen-ID, Ziel und Hash des Textes.
- **Vergleichsweg.** Die vier Laufdateien lagen in der Arbeitskopie der Läufe. `scripts/stored_extract.py` zog daraus die Antwort,
  die die API sandte (die Laufdatei hält dazu die rohe Modellantwort mit den zurückgehaltenen Sätzen; sie steht nicht im
  Repository), und aus der Kopie des Stores die Briefs der vier Positionen. Ein Lauf des Vergleichswegs wird durch die Tafel des
  Vergleichswegs gezeichnet; die Sätze des Modells stehen nur auf ihrer KI-Fläche.
- **Geprüft.** Auf einem echten Stack ohne Schlüssel, mit Ollama auf einem geschlossenen Port und leerem Store öffneten alle
  zwölf Läufe; ihre Einheiten glichen dem gespeicherten Seitentext dieses Tages, die Quellen von P04 (28) und P07 (17) öffneten
  ihre Originale, und das Log der API zeigt keine Anfrage an einen Anbieter.

```bash
python3 docs/evidence/2026-12-20-agent-live/scripts/stored_extract.py <Arbeitskopie>/live
python tools/commentary_rag/stored_runs.py pin
python tools/commentary_rag/stored_runs.py fixture
```

`stored_extract.py` schreibt `stored/` neu (nur mit der Arbeitskopie der Läufe), `pin` die Liste, `fixture` die Antworten, die der
Mock der Konsole offline zeigt.

## Zeilen der Checkliste

| Zeile | Was diese Seite belegt | Offen |
|---|---|---|
| AR-A | KI zur Laufzeit sichtbar, Live-Frage über den Agenten, zwölf gemessene Antworten; Kosten von Claude und lokalem Modell je Antwort (Abschnitte «Die zwölf Antworten» und «Kosten»), die Prüfmodelle dort zusammengefasst und einzeln in `answers/V01.json` bis `V04.json`, Feld `accounting.accounts` | Traces nur offline geprüft (Abschnitt «Grenzen») |
| R-09, Z-35, X-03 | die Messung der vier Agent-Zellen und worauf die Vorgabe «Einfache Suche» beruht (Abschnitt «Suchentscheid: gemessen, nicht evaluiert») | der Agent ist nicht evaluiert |
| R-12, Z-38, X-04 | die Demo zeigt, wann der Agent nachsucht und was es kostet; das Etikett LIVE je Lauf; die gespeicherten Vergleichsläufe öffnen gekennzeichnet in der echten Konsole (Abschnitt «Gespeicherte Läufe») | |
| R-18, R-20 | Claude-Route und lokale Route, beide Paare live (`manifest.json`, Tabelle oben); Mock-Lauf (`apps/tarifguard/e2e/agent-search.spec.ts:83`) | |
| Z-39 | die Produktintegration ist als «nicht evaluiert» markiert (`apps/tarifguard/lib/agent-search.ts:250`, `apps/tarifguard/lib/evidence-order.ts:119`) | |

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
`evidence-order.test.tsx`; die Protokolle stehen in `proof/`):

- **Bücher je Route (Punkte 1 bis 3, `f3018137`).** Die Route hält ihre Grenze einmal fest (`analyst-<route>-limit.json`).
  Jede Reservierung, jeder Halt des Vergleichswegs und jedes Lesen nimmt die eine Sperre der Route und prüft die
  festgehaltene Grenze, den Pin des Produktbuchs und die erste Zeile älterer Schrittbücher, bevor etwas geschrieben wird.
  Ein Vergleich unter einer falschen Grenze wird vor seiner Schleife abgelehnt und schreibt nichts; unter der richtigen
  Grenze wird er wieder zugelassen (im Test erreicht er die Schleife eines Stellvertreters, der absichtlich abbricht). Die
  lokale Route liest die Schrittbücher unter der Sperre.
- **Konsole (Punkt 4, `5d8a0ca6`).** Kosten gelten nur in ganzen Mikro-Dollar, und die Summe muss der Summe der Schritte in
  ganzen Mikro-Dollar genau gleichen.

Rot und Grün, wie die Protokolle in `proof/` sie zeigen:

| Protokoll | Code | Ergebnis |
|---|---|---|
| `red-python.txt` | `a913cad0`, Testdatei mit den drei neuen Tests (fünf Tests) | 3 failed, 2 passed |
| `red-console.txt` | `a913cad0`, die neuen Fälle in beiden Testdateien | Tests 4 failed, 30 passed (34) |
| `green-python-1.txt` | Arbeitsbaum mit der Korrektur | 1 failed, 4 passed: ein eigener Test dieses PR erwartete noch die alte Pin-Zeile; seine Erwartung wurde angepasst |
| `green-python-2.txt` | Arbeitsbaum mit der Korrektur, fünf verwandte Testdateien | 157 passed |
| `green-console.txt` | Arbeitsbaum mit der Korrektur | Tests 34 passed (34) |

Der sechste Test der Datei (zwei Grenzen in einem Buch) kam danach dazu; der volle lokale Lauf in `proof/gates.md` enthält ihn.
Die committete Testdatei gibt auf dem Code von `a913cad0` 5 failed, 1 passed (Befehl unter «Nachrechnen»).

Die zusätzliche Runde meldete keinen Befund. Sie führte eigene Prüfungen im Speicher aus, nicht die volle Testsuite und
keinen Live-Aufruf. Die Live-Läufe liefen vorher auf `5b580331`; die Korrekturen ändern weder eine gezeigte Einheit noch den
Vergleichsweg. Die sechs Inhalts-Hashes der Reihenfolge (`proof/six-before.txt`, `proof/six-after.txt`) und die vier
Export-Digests von `decision_export.py` (`proof/digests.txt`) sind vor und nach den Korrekturen gleich, ebenso auf dem Stand
dieser Seite. Die Bücher der Live-Läufe öffnen mit dem neuen Code (an Kopien geprüft: Claude-Schritte USD 0.172156, alle
Bücher der Route USD 0.379640); das ist aus dem Repository nicht nachrechenbar.

### Lokale Läufe und CI

Die Testergebnisse dieser Seite stammen aus Läufen auf einem Rechner (lokal); `proof/gates.md` hält je Lauf Befehl, Revision,
Datum und Ergebniszeilen fest. Der unabhängige Beleg ist der CI-Lauf zum Kopf `7f391dbc`, dessen Code dem der letzten vollen
lokalen Läufe (`5d8a0ca6`) gleicht: [Lauf 50632780426](https://github.com/erhanuenlue/tarifhub/actions/runs/50632780426),
alle acht Prüfungen bestanden. GitHub prüft bei einem Pull Request den Merge mit dem `main` dieses Moments (hier `77efa6b9`, darin #225);
darum liefen in CI 4712 Python-Tests statt der 4672 lokalen: 40 Tests mehr aus #225 (`test_handbook_passages` 13,
`test_passage_index` 24, `test_run_index_eval` 3). Playwright lief in
CI mit 115 bestandenen und 28 übersprungenen Tests (Kontrollen der Originalseite und die Bildschirmfotos für arc42), lokal mit
142 bestandenen und einem übersprungenen.

### Prüfung des Schlussberichts

Eine nur lesende Prüfung des Schlussberichts, nicht des Codes, durch Codex (`gpt-6.3-astra`, Aufwand `ultra`) in einem Klon
von `7f391dbc` ohne Remote: kein P1, fünf P2, vier P3. Eine zweite Prüfung durch Gemini lieferte nichts (Plan-Modus ohne
Shell, dann Kontingent erschöpft). Erhan ordnete die Befunde am 20. Dezember ein:

| Befund | Inhalt | Einordnung | Wo es jetzt steht |
|---|---|---|---|
| B1 (P2) | «Jede Quelle liess sich öffnen» sagte mehr, als die Treiber massen | hier korrigiert; die strenge Prüfung folgt im Ticket des Abnahmetests | «Reihenfolge, Quellen, Vergleichsweg», Punkt Quellen |
| B2 (P2) | GESPEICHERT nur gegen den Mock | späteres Ticket «stored runs», vor der Demo nötig | ebenda, Punkt «Gespeicherte Läufe» |
| B3 (P2) | lokale Testergebnisse ohne Protokoll | hier behoben | «Lokale Läufe und CI», `proof/gates.md` |
| B4 (P2) | Werte der Hashes und Digests fehlten | hier behoben | `proof/six-*.txt`, `proof/digests.txt`, «Nachrechnen» |
| B5 (P2) | «Agent nachvollziehbar evaluiert» | hier korrigiert: gemessen, nicht evaluiert | «Suchentscheid: gemessen, nicht evaluiert» |
| B6 (P3) | das Modell entscheidet auch über Suchwörter und Ausgaben | hier behoben, mit dem Satz im Produkt (`apps/tarifguard/components/analyst/AgentSearchView.tsx:21`) | «Ergebnis» |
| B7 (P3) | drei Grenzen; Schlussbericht und PR-Text nannten «USD 40 je Route statt 100» | hier behoben | «Drei Grenzen» |
| B8 (P3) | Zeiten der Produktseite beginnen vor dem Laden | hier behoben | unter der Tabelle der zwölf Antworten |
| B9 (P3) | Rot zuerst, Prüfläufe und PR-Stand nicht nachprüfbar | hier behoben, soweit Dateien bestehen | `proof/`, «Was nicht nachrechenbar ist» |

### Nachprüfung dieser Korrektur

Eine nur lesende Nachprüfung der Korrektur allein, nach AGENTS.md (Review): Codex CLI 0.179.0, `gpt-6.3-astra`, Aufwand
`ultra`, `codex exec -s read-only -c approval_policy=never`, in einem Klon ohne Remote auf `39821915`. Umfang:
`git diff 7f391dbc..HEAD -- docs/evidence/2026-12-20-agent-live apps/tarifguard`. Frage: Ist jede hinzugefügte oder geänderte
Aussage der Seite und der Satz im Produkt durch committete Dateien gestützt, überzogen oder nicht prüfbar? Ergebnis: kein P1,
drei P2, vier P3. Einmal korrigiert, ohne weitere Runde:

- P2: Dass bei jeder Öffnung ein Bild-Element oder eine Tabelle vorlag, war nicht belegt, weil die Treiber das Ergebnis des
  Wartens nicht lesen; jetzt so gesagt (Punkt Quellen).
- P2: Die Grenze von USD 40 begrenzt Reservierungen und Zulassungen, nicht das Haltebuch; jetzt so gesagt («Drei Grenzen»).
- P2: Die Kosten der Prüfmodelle stehen nur zusammengefasst in Tabelle und Kosten; die Zeile AR-A nennt jetzt die einzelnen
  Konten in `answers/V01.json` bis `V04.json`.
- P3: Im vorbereiteten Vergleich steht nur eine Ausgabe zur Wahl; jetzt gesagt («Ergebnis»). Der Satz im Produkt gilt für
  jeden Vergleich und bleibt.
- P3: Die Zeit des Vergleichswegs beginnt unmittelbar vor dem Klick; jetzt so gesagt.
- P3: Der CI-Lauf gehört zum Kopf `7f391dbc`, die letzten vollen lokalen Läufe zum gleichen Code von `5d8a0ca6`; jetzt so
  gesagt.
- P3: `green-python-1.txt` enthält einen gescheiterten Test; der Eintrag in «Was wo steht» sagt es jetzt.

### Was nicht nachrechenbar ist

- die Reihenfolge, in der die Tests liefen (Rot vor Grün): Die Protokolle tragen keine Revision; Code und Zeit stehen in
  `proof/gates.md` so, wie der Arbeitsablauf sie festhielt;
- die Prüfläufe von Codex selbst: Hier stehen nur ihre Ergebnisse;
- `77efa6b9`: die Merge-Referenz, die GitHub für den CI-Lauf 50632780426 baute, kein Commit des Branches; sie lässt sich nicht
  mehr holen, das Ergebnis des Laufs bleibt auf GitHub sichtbar;
- die Bücher, Laufdateien und Bildschirmfotos der Live-Läufe: Sie liegen in der lokalen Arbeitskopie, nicht im Repository.
  Aus den vier Laufdateien des Vergleichswegs steht nur die Antwort der API im Repository (`stored/runs/`, Abschnitt
  «Gespeicherte Läufe»); dass sie aus diesen Dateien stammt, ist ohne die Arbeitskopie nicht nachrechenbar.

## Grenzen

- Ein Bewerter, der das System kennt.
- Zwei Paare, jede Zelle einmal erzeugt, Entwicklungsmaterial.
- Keine Hochrechnung und keine Rangfolge über die Zählungen hinaus.
- Die Zeiten stammen von einem Rechner zu einer Stunde, das lokale Modell auf demselben Rechner; die Zeiten der beiden Wege
  sind nicht vergleichbar.
- Die Läufe exportierten keine Traces, weil kein Collector lief. Die Spuren der neuen Schritte sind offline geprüft
  (`test_agent_route.py`), live nicht.
- Ob die Nachsuche des Agenten bessere Belege findet und ob die Reihenfolge des Modells besser lesbar ist, ist nicht
  evaluiert; die Konsole sagt das bei jedem Suchentscheid und jeder Reihenfolge.
- Dass bei jeder Öffnung ein Bild-Element oder eine Tabelle vorlag und dass jede Quelle gezeichnet und markiert war, ist
  nicht gemessen (Punkt Quellen).
- Der Bogen zeigt 51 verschiedene Einheiten in 140 Zeilen; eine wieder gezeigte Einheit ist dasselbe Urteil, keine
  unabhängige Beobachtung (Abschnitt «Erhans Urteil»).
- Am Bogen war nur das Etikett der Route verdeckt; diese Seite nennt je Zelle Route und Zahl der freigegebenen Aussagen, die
  Route lässt sich aus der Länge eines Blocks erschliessen. Der Bogen ist nicht verblindet.

## Nachrechnen

```bash
python3 docs/evidence/2026-12-20-agent-live/scripts/table.py
python3 docs/evidence/2026-12-20-agent-live/scripts/build_sheet.py
python3 docs/evidence/2026-12-20-agent-live/scripts/check_sheet.py
python3 docs/evidence/2026-12-20-agent-live/scripts/count_sheet.py
```

`table.py` gibt die Tabelle oben aus den gespeicherten Antworten aus, `build_sheet.py` baut Bogen und Schlüssel neu, gleich
Byte für Byte. `check_sheet.py` prüft Erhans Bogen gegen `sheet.md` und endet mit 0, `count_sheet.py` gibt die beiden
Tabellen in «Erhans Urteil» aus. Die Läufe selbst wiederholen die Treiber in `scripts/live/`. `start-api.sh` startet eine API je Route,
`run-cell.py` fährt eine Zelle des Manifests gegen die Konsole ihrer Route. Ein neuer Lauf kostet wieder Geld und braucht
Erhans Entscheid.

Die sechs Inhalts-Hashes, die vier Export-Digests und der rote Lauf der committeten Testdatei, offline und ohne Modell. In zsh
schreibt man `${=RUN}` für `$RUN`.

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
RUN="uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python"
OUT="${TMPDIR:-/tmp}/agent-live-check"
mkdir -p "$OUT"
$RUN docs/evidence/2026-12-20-agent-live/proof/six_hashes.py . > "$OUT/six.txt"
diff "$OUT/six.txt" docs/evidence/2026-12-20-agent-live/proof/six-after.txt
$RUN tools/commentary_rag/decision_export.py export --write "$OUT/exports"
shasum -a 256 "$OUT"/exports/*.json
git fetch origin pull/224/head
OLD="${TMPDIR:-/tmp}/agent-live-a913cad0"
git worktree add --detach "$OLD" a913cad0
cp tools/commentary_rag/test_model_step_limit.py "$OLD/tools/commentary_rag/"
(cd "$OLD" && $RUN -m pytest tools/commentary_rag/test_model_step_limit.py -q)
git worktree remove --force "$OLD"
```

`six_hashes.py` gibt je Auswahl den Status und den Inhalts-SHA-256 vor und nach der Umordnung aus; `diff` bleibt leer. Die
vier Digests gleichen der Seite «new» von `docs/evidence/2026-12-18-demo-core/decisions/digests.json`. Der rote Lauf endet mit
5 failed, 1 passed.

PR #224 landete als ein Squash-Commit (`0f6c15a2`), darum erreicht `main` die Commits seines Branches nicht, die diese Seite
und `proof/gates.md` nennen (`34a088cc`, `5b580331`, `a913cad0`, `f3018137`, `5d8a0ca6`, `7f391dbc`, `482968ef`,
`39821915`); GitHub hält sie unter `refs/pull/224/head`, das ein Klon nicht von selbst holt. Die Zeile
`git fetch origin pull/224/head` holt sie, und auch die Bereiche von `git diff` in den Abschnitten «Prüfung» und «Nachprüfung
dieser Korrektur» brauchen sie. Eine Kopie des Repositorys auf einem anderen Host hat diese Referenz nicht und kann diesen
einen Schritt des Blocks nicht wiederholen: Für den roten Lauf hat sie `proof/red-python.txt` (die fünf Tests der
Korrekturrunde auf `a913cad0`, 3 failed, 2 passed); für 5 failed, 1 passed mit der committeten Testdatei liegt kein Protokoll
vor, nur die Ergebniszeile C1 in `proof/gates.md`.

## Was wo steht

| Datei | Inhalt |
|---|---|
| `manifest.json` | die zwölf Zellen, Routen, Modelle, Regeln, vor dem ersten Lauf geschrieben |
| `answers/<Zelle>.json` | was die Konsole zeigte, die Antworten der API (Antwort-ID, Revision, Fakten), die geöffneten Quellen |
| `views/<Zelle>.webp` | die Endansicht jeder Antwort |
| `sheet.md`, `sheet-key.json` | Erhans Bogen ohne Route, und der Schlüssel |
| `sheet-erhan.md` | Erhans ausgefüllter Bogen: `sheet.md` mit seinen Kreuzen |
| `scripts/` | Tabelle, Bogen, Prüfung und Zählung des Bogens, Treiber der Läufe |
| `proof/gates.md` | je lokalem Lauf Befehl, Revision, Datum und Ergebniszeilen, dazu der CI-Lauf derselben Revision |
| `proof/red-python.txt`, `proof/red-console.txt` | die roten Läufe der Korrekturrunde |
| `proof/green-python-1.txt`, `proof/green-python-2.txt`, `proof/green-console.txt` | die Läufe nach der Korrektur (im ersten scheiterte ein Test an seiner alten Erwartung, siehe «Prüfung») |
| `proof/six-before.txt`, `proof/six-after.txt`, `proof/six_hashes.py` | die sechs Inhalts-Hashes vor und nach den Korrekturen und das Skript, das sie ausgibt |
| `proof/digests.txt` | die vier Export-Digests vorher, nachher, auf dem Stand dieser Seite und in der Basis |
| `stored-runs.json` | die Liste der gespeicherten Läufe: SHA-256 jeder Datei, die ein Lauf liest, und der beiden Leser der Form vom 20. Dezember |
| `stored/runs/V0x.json`, `stored/briefs/<Position>.json` | die Antwort der API je Lauf des Vergleichswegs und die Briefs der vier Positionen, gezogen mit `scripts/stored_extract.py` |
| `stored/approvals-2026-12-20.json` | die Freigaben, mit denen die Belegantworten dieses Tages gebaut wurden (Byte für Byte die Datei in `0f6c15a2`) |
| `stored/proof/red-python.txt`, `stored/proof/red-console.txt` | die roten Läufe des Tickets «stored runs» mit den Lesern von `main` |

Die Protokolle in `proof/` sind unverändert bis auf eine Änderung: Pfade dieses Rechners sind ersetzt, der Worktree durch
repository-relative Pfade, temporäre Ordner durch `<tmp>`, die virtuelle Umgebung durch `<venv>`.
