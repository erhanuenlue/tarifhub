# Was bringt die Nachsuche auf der Produktseite?

**«Einfache Suche» bleibt die Vorgabe.** Auf der Seite `/change-analyst` zeigten alle 36 Agent-Läufe
dieselben Aussagen mit denselben Quellen, demselben Prüfstand und derselben Reihenfolge wie die einfache Suche.
Der Agent bleibt wählbar. Mit Claude fand er bei allen neun von neun Versuchen mit einer Lücke zusätzliche
Belege für bereits gezeigte Sätze. Mit Qwen gelang das in keinem von neun Versuchen.

Erhan bewertete 6 von 6 Antworten als brauchbar und 3 von 6 als vollständig. In Version 2 markierte er
unter den zusätzlichen Treffern 2 von 51 bei Claude und 0 von 18 bei Qwen mit «fehlt in der Antwort».
In Version 1 waren es bei Claude 4 von 51. Die beiden Treffer von Claude in Version 2 betreffen dieselbe
Folge der gekürzten Auftragstaxe in zwei Antworten.

**Wie kann die Suche mehr finden, während die Antwort gleich bleibt?** Bei 4700.00 stehen sechs freigegebene Kommentarsätze
auf der Seite. Die [einfache Suche](answers/S37.json) fand für zwei davon alle nötigen Passagen unter den ersten
zehn Treffern. [Claude](answers/S38.json) fand nach zwei Nachsuchen für fünf der sechs Sätze alle Passagen.
Auch der sechste Satz war von Anfang an lesbar. Er war bereits anhand seiner Originalquelle geprüft und freigegeben.
Die Nachsuche meldet zusätzliche Treffer im Suchprotokoll. Sie schreibt keinen Satz und ändert keinen Wert.

## Was wir verglichen haben

Die Frage ist, was sich in der Analysenliste vom 1. Januar zum 1. Juli 2026 geändert hat. Der Code baut die
Belegantwort aus geprüften Quellen und Erhans Freigaben. Die einfache Suche verwendet den gespeicherten
Fragevektor und meldet, welche Teile der angezeigten Kommentarsätze sie in den ersten zehn Passagen findet.
Der Agent erhält dieselben Treffer. Das Modell kann bis zu zweimal eine neue Suche mit je zehn Treffern
anfordern. Die API hat die zweite Fassung der Belegantwort schon vor dem Modellaufruf gebaut.

Die [Präregistrierung](manifest.json) wurde im [eigenen Commit c9f1f913](https://github.com/erhanuenlue/tarifhub/commit/c9f1f9137a698bafbfef8545c0dce3c9311fce71)
vor dem ersten gezählten Lauf veröffentlicht. Sie enthält Fragen, Reihenfolge, Messgrössen, Hypothesen,
Entscheidungsregel und Prüfsummen. Gemessen wurde auf `4851e604` mit dem Produktcode von `2c1e933a`.
Damit gelten die [Seitenprüfung und Freigaben für Z04 und Z10](../2026-12-21-footnote-page-check.md).

Beide Routen erhielten getrennte Kopien von `store.db` und `al.db` aus der Sicherung vom 20. Dezember.
Beide APIs bestätigten denselben Vergleich `c0df10eba550…`. Die Prüfsummen der Originale wurden mit den
Manifesten für die Analysenliste und die Kommentare abgeglichen.

Am 21. Dezember 2026 öffnete Playwright pro Lauf einen neuen Browser, wählte Vergleich, Frage, Suchweg und
«Feste Reihenfolge» und wartete auf die fertige Seite. Je Route liefen sechs vorbereitete Entwicklungsfragen
über beide Suchwege in drei Runden. Alle 72 von 72 geplanten Läufe waren erfolgreich. Es gab keine Wiederholung
wegen eines Fehlers. Zuerst liefen die 36 lokalen Versuche, dann die 36 über die Claude API, immer einzeln.
Pro Runde wurde die Reihenfolge der Fragen mit dem registrierten Startwert gemischt. Die einfache Suche begann
in der ersten und dritten Runde, der Agent in der zweiten.

| Route und Suchweg | Läufe | Ganz gefundene Satzvorkommen | Nachsuchen bei vorhandener Lücke | Nachsuchen ohne Lücke | Browserzeit, Median je Lauf | USD gesamt |
|---|---:|---:|---:|---:|---:|---:|
| Lokal, einfach, ohne Modell | 18/18 | 87/114 | entfallen | entfallen | 0.313 s | 0 |
| Lokal, Agent LIVE | 18/18 | 87/114 | 15/33 | 18/33 | 8.716 s | 0 |
| Claude API, einfach, ohne Modell | 18/18 | 87/114 | entfallen | entfallen | 0.314 s | 0 |
| Claude API, Agent LIVE | 18/18 | 112/114 | 12/28 | 16/28 | 7.155 s | 1.293448 |

Die 114 Satzvorkommen je Zeile ergeben sich aus 38 angezeigten Kommentarsätzen über sechs Fragen, dreimal
gezählt. Die 27 anfangs offenen Vorkommen entsprechen neun Lücken pro Runde. Claude schloss 25 von 27,
Qwen 0 von 27. Wiederholte Anzeigen desselben Satzes sind keine unabhängigen neuen Fragen.

## Hypothesen und Entscheidung

- **H1 bestätigt.** Für jede Frage dient die erste lokale einfache Suche als Referenz. Alle 36 von 36 einfachen
  Antworten und 36 von 36 Agent-Antworten stimmen damit überein, einschliesslich der sechs Referenzen selbst.
  Verglichen wurden der vollständige Antwortinhalt der zweiten Fassung und die angezeigten Karten.
  Nur Antwort-ID und Erstellzeit der Belegantwort bleiben unberücksichtigt. So zeigen [S11](answers/S11.json)
  und [S42](answers/S42.json) bei Paar A dieselben 21 von 21 Einheiten, obwohl Claude vier weitere Sätze
  vollständig fand. Schon eine Abweichung hätte die Messung ohne Entscheidung gestoppt.
- **H2 für Claude bestätigt, lokal widerlegt.** Erforderlich waren pro Lückenfrage mindestens zwei Verbesserungen
  in drei Läufen. Claude erreichte die Schwelle bei drei von drei Fragen, Qwen bei keiner von drei.
  Bei 4700.00 fand Claude in den drei Runden fünf, fünf und sechs von sechs Sätzen vollständig,
  Qwen jeweils zwei von sechs.
- **H3 auf beiden Routen widerlegt.** Waren alle Sätze schon abgedeckt, sollte das Modell keinen Suchauftrag
  erteilen. Auf jeder Route verzichtete es in null von neun solchen Läufen auf die Nachsuche.
  Bei Paar B genügten schon die ersten zehn Passagen für fünf von fünf Sätzen. Trotzdem suchte
  [Qwen](answers/S02.json) zweimal und [Claude](answers/S48.json) einmal nach.
  Das war nach den [Beobachtungen vom 20. Dezember](../2026-12-20-agent-live/README.md) zu erwarten.
- **H4 beschreibt Aufwand und Zeit.** Auf beiden Routen dauerte die Antwort mit Agent im Median länger.
  Beispielsweise brauchte der Browser bei Paar A über die Claude API in [S41](answers/S41.json) ohne Modell
  0.413 s und in [S42](answers/S42.json) mit Agent 5.525 s. Die Nachsuche kostete in diesem Lauf USD 0.069008.
  Für H4 war keine Schwelle festgelegt.

Nach der vorab festgelegten Regel entscheidet H1 über die heutige Vorgabe. Die einfache Suche zeigt die gleiche
Belegantwort, benötigt weniger Zeit und spart auf der Claude-Route die API-Gebühr. Weil der Agent nicht
zur Vorgabe wird, gibt es keine zweite Bewertung durch eine weitere Person. Erst wenn eine spätere
Version neue Passagen nach Erhans Freigabe in die Antwort übernehmen könnte, wäre die Vorgabe neu zu prüfen.
Dazu müssten pro Route H2 und H3
gelten, alle drei Runden ohne technischen Fehler bleiben und mindestens eine nur vom Agenten gefundene Passage
als «fehlt in der Antwort» bewertet sein. Die drei Runden blieben auf beiden Routen fehlerfrei.
Nur Claude erfüllte die Bedingung zu den fehlenden Inhalten. H3 scheitert auf beiden Routen.

## Vorprüfung ohne Modell

Für den Produktstand `2c1e933a` stimmen die ersten zehn Treffer der vollständigen Rangliste bei
allen sechs von sechs Fragen mit der einfachen Suche überein. Die Ranglisten beruhen auf den gespeicherten
Fragevektoren. «Ganz gefunden» verlangt für einen Satz sämtliche Passagen seiner Teile.
Der letzte Rang nennt bei einer Lücke die Stelle, an der der Satz erstmals vollständig belegt ist.

| Frage | Alle angezeigten Einheiten | Ganz gefundene Kommentarsätze in den ersten zehn | Erst später vollständig, je Satz ein Rang |
|---|---:|---:|---|
| Paar A, 4700.00 und 1368.00 | 21 | 12 von 16 | 13, 13, 16 und 17 |
| Paar B, 1012.00 und 1745.00 | 15 | 5 von 5 | keine |
| 4700.00 | 8 | 2 von 6 | 11, 15, 16 und 19 |
| 1368.00 | 9 | 6 von 7 | 11 |
| 1012.00 | 6 | 2 von 2 | keine |
| 1745.00 | 6 | 2 von 2 | keine |
| Summe der sechs Antworten | 65 | 29 von 38 | 9 von 38 Sätzen bei 3 von 6 Fragen |

Jede Anzeige zählt einmal pro Frage. Derselbe Satz kann im Paar und bei einer Einzelfrage vorkommen.
Die übrigen Einheiten sind Werte, Wortlaut, Hinweise und der Stand der Prüfung. Die Suchquote bezieht sich
nur auf die Kommentarsätze. Die vollständigen ersten Ränge und die Ränge für alle Teile stehen in [offline.json](offline.json).

## Nachsuchen, Treffer und Stabilität

Die Tabellen lesen sich von links nach rechts. «Einfach» zeigt die in allen drei Runden gleiche Zahl
vollständig gefundener Sätze pro Antwort. Die drei Agent-Werte stehen in der Reihenfolge der Runden.
«Nötig» bedeutet, dass vor der jeweiligen Nachsuche mindestens ein Satz noch nicht ganz abgedeckt war.
Auch eine erfolglose Suche kann so nötig sein. «Unnötig» heisst, dass bereits alle angezeigten Sätze abgedeckt
waren. Beide Anteile beziehen sich auf die ausgeführten Nachsuchen derselben Frage.
«Verpasst» zählt von drei Läufen diejenigen, in denen das Modell trotz einer Lücke und einer noch möglichen
Nachsuche freiwillig aufhörte. «Mengen» zählt, wie viele unterschiedliche Mengen von Passagen die drei
Agent-Läufe insgesamt lieferten. Reihenfolge und doppelte Treffer innerhalb eines Laufs zählen dafür nicht.

Die Trefferquote (Recall@10) verlangt alle Teile eines Satzes, zuerst in den ersten zehn Treffern, beim Agenten
zusätzlich in der Vereinigung mit den zehn Treffern jeder ausgeführten Nachsuche. Die mittlere reziproke
Rangposition (MRR) misst dagegen, wie früh der erste Teil eines Satzes auftaucht. Ein erster Treffer auf
Rang zwei zählt als 1/2, kein Treffer als null. Der Mittelwert umfasst alle angezeigten Kommentarsätze
der Frage in drei Runden. Die Rangplätze der Nachsuchen schliessen an die ersten zehn an, auch wenn
eine Passage schon vorkam. Beide Messgrössen beziehen sich auf die Belege der sichtbaren Sätze.

### Lokale Route mit Qwen

Das Modell `qwen3:4b-instruct-2507-q4_K_M` lief nativ mit Ollama 0.40.10. Von 18 Agent-Läufen
führten 0 keine, 3 eine und 15 zwei Nachsuchen aus. Von 33 Aufträgen wurden 33 ausgeführt und 0 abgelehnt.
Bei 1368.00 hörte Qwen in drei von drei Läufen mit einer Lücke nach der ersten Nachsuche auf.
Bei allen sechs von sechs Fragen blieben die Zahl der Nachsuchen, die Trefferzahl und die Passagenmenge
in den drei Läufen gleich.

| Frage | Einfach | Agent je Runde | Nachsuchen je Runde | Nötig | Unnötig | Verpasst | Mengen | MRR einfach / Agent |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Paar A | 12/16 | 12 · 12 · 12 von 16 | 2 · 2 · 2 | 6/6 | 0/6 | 0/3 | 1 von 3 | 0.152 / 0.152 |
| Paar B | 5/5 | 5 · 5 · 5 von 5 | 2 · 2 · 2 | 0/6 | 6/6 | 0/3 | 1 von 3 | 0.667 / 0.667 |
| 4700.00 | 2/6 | 2 · 2 · 2 von 6 | 2 · 2 · 2 | 6/6 | 0/6 | 0/3 | 1 von 3 | 0.188 / 0.188 |
| 1368.00 | 6/7 | 6 · 6 · 6 von 7 | 1 · 1 · 1 | 3/3 | 0/3 | 3/3 | 1 von 3 | 0.417 / 0.417 |
| 1012.00 | 2/2 | 2 · 2 · 2 von 2 | 2 · 2 · 2 | 0/6 | 6/6 | 0/3 | 1 von 3 | 0.562 / 0.562 |
| 1745.00 | 2/2 | 2 · 2 · 2 von 2 | 2 · 2 · 2 | 0/6 | 6/6 | 0/3 | 1 von 3 | 0.583 / 0.583 |

### Claude API

Das Modell `claude-opus-5-5` lief mit `effort=high`. Von 18 Agent-Läufen führten 0 keine, 8 eine und
10 zwei Nachsuchen aus. Von 28 Aufträgen wurden 28 ausgeführt und 0 abgelehnt. Die Passagenmengen
variierten bei allen sechs Fragen. Bei drei von sechs Fragen blieb die Zahl der Nachsuchen gleich,
bei fünf von sechs die Zahl ganz gefundener Sätze.
Bei 4700.00 fehlte der Beleg für Z05 nach den Nachsuchen in [S38](answers/S38.json) und [S57](answers/S57.json).
In [S66](answers/S66.json) lag er auf Rang fünf der zweiten Nachsuche, insgesamt auf Rang 25.

| Frage | Einfach | Agent je Runde | Nachsuchen je Runde | Nötig | Unnötig | Verpasst | Mengen | MRR einfach / Agent |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Paar A | 12/16 | 16 · 16 · 16 von 16 | 1 · 1 · 1 | 3/3 | 0/3 | 0/3 | 3 von 3 | 0.152 / 0.168 |
| Paar B | 5/5 | 5 · 5 · 5 von 5 | 1 · 2 · 1 | 0/4 | 4/4 | 0/3 | 3 von 3 | 0.667 / 0.667 |
| 4700.00 | 2/6 | 5 · 5 · 6 von 6 | 2 · 2 · 2 | 6/6 | 0/6 | 0/3 | 3 von 3 | 0.188 / 0.219 |
| 1368.00 | 6/7 | 7 · 7 · 7 von 7 | 2 · 1 · 1 | 3/4 | 1/4 | 0/3 | 2 von 3 | 0.417 / 0.428 |
| 1012.00 | 2/2 | 2 · 2 · 2 von 2 | 2 · 2 · 2 | 0/6 | 6/6 | 0/3 | 3 von 3 | 0.562 / 0.562 |
| 1745.00 | 2/2 | 2 · 2 · 2 von 2 | 2 · 2 · 1 | 0/5 | 5/5 | 0/3 | 3 von 3 | 0.583 / 0.583 |

## Zeit und Kosten je Frage

Alle Werte beziehen sich auf jeweils drei Läufe. Vor der Klammer steht der Median, in Klammern stehen
Minimum und Maximum. Ein einzelner Wert gilt für alle drei Läufe. Die Serverzeit addiert die Dauer der
beiden API-Anfragen für Aufbau und Suche. Die Browserzeit beginnt vor dem Laden der Seite und endet mit
der fertigen Ansicht. Beim ersten Agent-Aufruf pro Route kommt das Laden des Suchmodells hinzu.
Diese Laufzeiten gelten für die verwendete Maschine und die gemessene Reihenfolge.

### Lokal, drei Läufe je Zeile

| Frage | Weg | Server (s) | Browser (s) | Tokens ein | Tokens aus | USD je Lauf |
|---|---:|---:|---:|---:|---:|---:|
| Paar A | Einfach | 0.059 (0.057 bis 0.060) | 0.323 (0.296 bis 0.325) | 0 | 0 | 0 |
| Paar A | Agent | 8.470 (8.389 bis 19.404) | 8.749 (8.682 bis 19.679) | 10146 | 131 | 0 |
| Paar B | Einfach | 0.051 (0.051 bis 1.401) | 0.324 (0.322 bis 1.738) | 0 | 0 | 0 |
| Paar B | Agent | 7.528 (7.494 bis 50.384) | 7.820 (7.766 bis 50.693) | 8923 | 146 | 0 |
| 4700.00 | Einfach | 0.047 (0.045 bis 0.510) | 0.312 (0.295 bis 0.743) | 0 | 0 | 0 |
| 4700.00 | Agent | 7.899 (7.891 bis 18.194) | 8.361 (8.193 bis 18.501) | 9478 | 134 | 0 |
| 1368.00 | Einfach | 0.049 (0.048 bis 0.183) | 0.300 (0.295 bis 0.426) | 0 | 0 | 0 |
| 1368.00 | Agent | 13.351 (13.149 bis 23.356) | 13.645 (13.439 bis 23.653) | 11704 | 74 | 0 |
| 1012.00 | Einfach | 0.049 (0.044 bis 0.060) | 0.305 (0.305 bis 0.313) | 0 | 0 | 0 |
| 1012.00 | Agent | 7.947 (7.907 bis 18.566) | 8.222 (8.204 bis 18.868) | 9488 | 154 | 0 |
| 1745.00 | Einfach | 0.046 (0.045 bis 0.059) | 0.305 (0.296 bis 0.322) | 0 | 0 | 0 |
| 1745.00 | Agent | 6.532 (6.491 bis 16.993) | 6.820 (6.762 bis 17.282) | 9426 | 127 | 0 |

### Claude API, drei Läufe je Zeile

| Frage | Weg | Server (s) | Browser (s) | Tokens ein | Tokens aus | USD je Lauf |
|---|---:|---:|---:|---:|---:|---:|
| Paar A | Einfach | 0.058 (0.057 bis 0.189) | 0.321 (0.302 bis 0.413) | 0 | 0 | 0 |
| Paar A | Agent | 5.225 (4.527 bis 6.096) | 5.525 (4.807 bis 6.380) | 16512 (15942 bis 16928) | 262 (199 bis 363) | 0.070028 (0.069008 bis 0.074972) |
| Paar B | Einfach | 0.051 (0.050 bis 0.057) | 0.298 (0.297 bis 0.308) | 0 | 0 | 0 |
| Paar B | Agent | 7.530 (6.861 bis 8.792) | 7.813 (7.145 bis 9.081) | 14524 (14419 bis 15099) | 455 (418 bis 585) | 0.069376 (0.066456 bis 0.069496) |
| 4700.00 | Einfach | 0.050 (0.048 bis 0.886) | 0.321 (0.299 bis 1.140) | 0 | 0 | 0 |
| 4700.00 | Agent | 7.061 (6.255 bis 18.571) | 7.352 (6.539 bis 18.878) | 15697 (14760 bis 16890) | 397 (395 bis 446) | 0.071708 (0.066980 bis 0.075460) |
| 1368.00 | Einfach | 0.051 (0.050 bis 0.054) | 0.313 (0.302 bis 0.314) | 0 | 0 | 0 |
| 1368.00 | Agent | 5.826 (5.747 bis 9.390) | 6.113 (6.051 bis 9.680) | 16456 (16448 bis 17101) | 331 (323 bis 582) | 0.072444 (0.072252 bis 0.080044) |
| 1012.00 | Einfach | 0.048 (0.047 bis 0.465) | 0.312 (0.306 bis 0.713) | 0 | 0 | 0 |
| 1012.00 | Agent | 6.878 (6.718 bis 6.935) | 7.164 (7.022 bis 7.209) | 15794 (14770 bis 16084) | 454 (450 bis 514) | 0.072256 (0.068080 bis 0.074616) |
| 1745.00 | Einfach | 0.062 (0.046 bis 0.589) | 0.326 (0.323 bis 0.828) | 0 | 0 | 0 |
| 1745.00 | Agent | 7.554 (4.625 bis 8.319) | 7.854 (4.918 bis 8.619) | 16013 (14672 bis 16998) | 592 (287 bis 598) | 0.076012 (0.064428 bis 0.079832) |

Die Kosten beruhen auf der vom Anbieter gemeldeten Nutzung und den im Projekt festgehaltenen Preisen.
Die Nachzählung berechnet den Betrag jedes Schritts aus den Tokens neu und prüft ihn gegen die API.
Für die 18 gezählten Agent-Läufe über die Claude API waren es 285107 Eingabe- und 7651 Ausgabetokens,
zusammen USD 1.293448. Der Median pro Agent-Lauf betrug USD 0.071980, die Spanne USD 0.064428 bis 0.080044.
Für die 18 lokalen Agent-Läufe waren es 177495 Eingabe- und 2298 Ausgabetokens bei USD 0 API-Gebühr.
Die 36 einfachen Suchen liefen ohne Modell. Inklusive der drei separat ausgewiesenen Probeläufe
ergibt sich ein berechneter Gesamtbetrag von USD 1.370596 bei einer Grenze von USD 25.
Die Rechnung erfasst weder lokale Stromkosten noch eine Abrechnung des Anbieters.

## Wie Erhan die Antworten beurteilt hat

Alle Urteile stammen von Erhan Ünlü. Version 1 und Version 2 liegen beide bei. Sie unterscheiden sich nur bei C09 und C39. Massgebend ist Version 2, die Zahlen von Version 1 stehen daneben.

Die [erste Fassung](sheet-erhan-v1.md) und die [endgültige Fassung](sheet-erhan.md) unterscheiden sich
vom [leeren Bogen](sheet.md) ausschliesslich in den Kästchen. Der [Nachtrag](evidenz-nachtrag-erhan-v2.md)
verwendet noch die Dateinamen vom Zeitpunkt der Prüfung. Hier heisst Version 1 `sheet-erhan-v1.md`
und Version 2 `sheet-erhan.md`. Die Urteile gelten für beide Suchwege und beide Routen gemeinsam,
weil immer dieselbe Belegantwort erschien. Jede der sechs Antworten zählt einmal.

### Teil A und B, einzelne Einheiten und ganze Antworten

Für 22 von 36 verschiedenen Einheiten galt das [Urteil vom 20. Dezember](../2026-12-20-agent-live/sheet-erhan.md).
Der sichtbare Wortlaut, die Quellen und die angesprochenen Positionen mussten übereinstimmen.
Der Suchstatus eines Satzes und die Kennung des Freigabebogens spielten dafür keine Rolle.
Die übernommenen Einheiten stehen im Bogen in einer eigenen Tabelle. Die übrigen 14 von 36 legte der Bogen Erhan neu vor.

In beiden Fassungen fehlte das Kreuz «belegt» bei **0 von 27 verschiedenen Einheiten mit Quelle**.
Über die sechs Antworten sind das 0 von 50 Anzeigen mit Quelle. Bei 25 von 27 verschiedenen Einheiten
mit Quelle kreuzte Erhan auch «passt zur Frage» an. Die beiden Ausnahmen U05 und U06 betreffen die
Vorgeschichte von 1368.00. Für die 9 Hinweise und Prüfstände unter den 36 verschiedenen Einheiten ist «belegt»
nicht vorgesehen. Sie machen alle 15 von 65 Anzeigen ohne dieses Kreuz aus. Bei 0 von 9 verschiedenen
Hinweisen und Prüfständen ist «Hinweis unvollständig» angekreuzt.
Diese neun Zeilen tragen gar kein Kreuz. Der Bogen verlangte dort keines, darum lässt sich «kein Mangel»
nicht von «nicht beurteilt» unterscheiden.

| Frage im Bogen | Ohne «belegt» von Anzeigen mit Quelle | Prüfstände vollständig | Antwort vollständig | Antwort brauchbar |
|---|---:|---:|---:|---:|
| B01 Paar A | 0/18 | 1/3 | 0/1 | 1/1 |
| B02 Paar B | 0/9 | 3/3 | 1/1 | 1/1 |
| B03 4700.00 | 0/7 | 0/1 | 0/1 | 1/1 |
| B04 1368.00 | 0/8 | 1/1 | 0/1 | 1/1 |
| B05 1012.00 | 0/4 | 1/1 | 1/1 | 1/1 |
| B06 1745.00 | 0/4 | 1/1 | 1/1 | 1/1 |
| Beide Fassungen, je sechs Antworten | 0/50 | 7/10 | 3/6 | 6/6 |

Der Prüfstand zählt für jede Position und bei den Paaren zusätzlich für deren Zusammenhang.
Offen blieben 3 von 10 Prüfständen, bei 4700.00 einzeln und im Paar sowie beim Zusammenhang von Paar A.

Am [20. Dezember](../2026-12-20-agent-live/sheet-erhan.md) galt Paar A auf der Produktseite als vollständig
(A01, A05, A07 und A11), im [aktuellen Bogen](sheet-erhan.md) gilt die Antwort B01 wegen der fehlenden
Angaben zu den Zuschlägen (C08) und zur [Evaluation von 1368.00](evidenz-nachtrag-erhan-v2.md) als unvollständig.

### Teil C, Herkunft verdeckt

Teil C fragt, ob in der Antwort etwas aus einer weiteren Passage des BAG fehlt. Jede Passage zählt
pro Frage einmal, auch wenn sie in mehreren Läufen vorkam. Passagen der gezeigten Sätze und ihrer
sichtbaren Verbindungen schieden vor der Auswahl aus. Unter den übrigen Passagen haben Treffer der
einfachen Suche Vorrang, auch wenn der Agent sie ebenfalls fand. Bei den anderen zählt jede Route,
die sie fand. Im Bogen fehlten Herkunft und Rang. Der [Schlüssel](sheet-key.json) ordnet jede Zeile
ihrer Frage, den Suchwegen, Läufen und Rängen zu.

**Änderung gegenüber der Präregistrierung.** Die Grenze von 60 Zeilen wurde auf 81 erhöht, nachdem die
Anzahl der Treffer bekannt war, aber vor jedem Urteil auf dem neuen Bogen. Erhan wollte alle 61 von 61
nur vom Agenten gefundenen Frage-Passage-Paare vollständig beurteilen. Aus den Treffern der einfachen
Suche wurden mit dem registrierten Startwert `20261221` zufällig **20 von 44** ausgewählt. Die Auswahl
und die Reihenfolge lassen sich mit demselben Startwert wiederherstellen. Das Manifest bleibt unverändert.
Auch die zweite Bewertungsrunde war in der Präregistrierung nicht vorgesehen. Version 2 entstand nach einer
erneuten Prüfung am Original und ist kein unabhängiger Erstbefund. Anlass und Begründung stehen im
[Nachtrag](evidenz-nachtrag-erhan-v2.md).

Die Tabelle zeigt die Urteile je Herkunft. Für jedes Urteil steht **Version 2 vor Version 1**.
Die Routen dürfen nicht addiert werden. Ein Teil der zusätzlichen Treffer kam auf beiden Routen vor.
Die Stichprobe der einfachen Suche gilt für beide Routen.

| Herkunft | Fehlt V2 | Fehlt V1 | Nicht nötig V2 | Nicht nötig V1 | Unklar V2 | Unklar V1 |
|---|---:|---:|---:|---:|---:|---:|
| Nur Agent, lokal | 0/18 | 0/18 | 18/18 | 18/18 | 0/18 | 0/18 |
| Nur Agent, Claude API | 2/51 | 4/51 | 49/51 | 47/51 | 0/51 | 0/51 |
| Nur Agent, beide Routen zusammen, ohne Doppelzählung | 2/61 | 4/61 | 59/61 | 57/61 | 0/61 | 0/61 |
| Einfache Suche, Stichprobe | 1/20 | 1/20 | 19/20 | 19/20 | 0/20 | 0/20 |

Pro Frage steht «fehlt in der Antwort» jeweils über der Zahl der bewerteten Passagen dieser Herkunft.

| Frage | Nur Agent lokal V2 | V1 | Nur Agent Claude V2 | V1 | Einfach V2 | V1 |
|---|---:|---:|---:|---:|---:|---:|
| B01 Paar A | 0/4 | 0/4 | 1/4 | 2/4 | 0/2 | 0/2 |
| B02 Paar B | 0/1 | 0/1 | 0/8 | 0/8 | 0/6 | 0/6 |
| B03 4700.00 | 0/2 | 0/2 | 1/8 | 1/8 | 1/2 | 1/2 |
| B04 1368.00 | 0/3 | 0/3 | 0/6 | 1/6 | 0/5 | 0/5 |
| B05 1012.00 | 0/7 | 0/7 | 0/12 | 0/12 | 0/2 | 0/2 |
| B06 1745.00 | 0/1 | 0/1 | 0/13 | 0/13 | 0/3 | 0/3 |

- **C08 und C32** betreffen dieselbe Passage zu den Zuschlägen 4707.10 und 4707.20, für Paar A und
  für 4700.00. Nur Claude fand sie zusätzlich. Erhan beurteilt die Folge der gekürzten Auftragstaxe
  in beiden Fassungen als fehlend. Im [Bogen von #227, A12.09](../2026-12-20-agent-live/sheet-erhan.md)
  hatte er beim Vergleichsweg «belegt» angekreuzt und «passt zur Frage» offen gelassen.
  Das frühere Urteil bleibt unverändert.
- **C30** lag bei 4700.00 bereits auf Rang 6 der einfachen Suche. Erhan vermisste in beiden Fassungen
  den aktuellen Ausgleich der tieferen Auftragstaxe durch die Erhöhung bei 1368.00.
- **C09 und C39** betreffen denselben Hintergrund zu Papierrechnungen und Geburtenzahlen, für Paar A
  und für 1368.00. Erhan änderte beide Urteile von «fehlt in der Antwort» auf «nicht nötig».
  Seine Begründung steht im [Nachtrag](evidenz-nachtrag-erhan-v2.md).

### Warum die Evaluation von 1368.00 in der Antwort fehlt

**«Alle gefundenen Sätze geprüft» bedeutet nicht «Antwort inhaltlich vollständig».** Bei 1368.00
waren 9 von 9 gefundenen Sätzen entschieden. Die Konsole zeigte 7 von 9, für 2 von 9 galt «nicht zeigen».
Erhan bewertete sowohl Paar A als auch die Einzelantwort zu 1368.00 als brauchbar und unvollständig.

Im [BAG-Kommentar, Abschnitt 2.5 auf Seite 7](https://www.bag.admin.ch/dam/de/sd-web/4UyRNXXha5kI/Kommentar%20zu%20den%20%C3%84nderungen%20des%20Anh.%203%20KLV%20per%2001.07.26_final.pdf#page=7)
steht, dass der Tarif von 1368.00 bis zum 30. Juni 2028 in Evaluation bleibt. Derselbe Satz verlangt
eine Neuberechnung auf Grundlage des neuen Tarifmodells im Rahmen von transAL-2. Einen Termin für
die Neuberechnung nennt das BAG dort nicht.

Die einfache Suche fand diese Passage bei [Paar A auf Rang 5](answers/S11.json) und bei
[1368.00 auf Rang 1](answers/S07.json). Der [Freigabebogen, Z24](../2026-12-20-evidence-answer/approval-sheet.md)
markiert den betreffenden Satz T17 mit «nicht zeigen». Laut [Prüfnotiz zu Z24](../2026-12-20-evidence-answer/approval-sheet-pruefnotizen.md)
begrenzt das Datum die Evaluation und sagt nichts über den Beginn der Tarifänderung aus.
Die Belegantwort übernimmt nur freigegebene Sätze. Eine Nachsuche kann diese Entscheidung nicht ändern.

**Nachtrag vom 22. Dezember 2026.** Erhan hat Z24 und zwei Zeilen zu 4700.00 unter einer neuen Rolle freigegeben
([Nachweis](../2026-12-22-missing-sentences.md)). Diese Messung behält den Stand vom 21. Dezember und liest ihn aus
[approvals-2026-12-21.json](approvals-2026-12-21.json).

**Grenze von Teil C.** Teil C erfasst nur ganze Passagen ausserhalb der gezeigten Einheiten.
Im Positionsblock zu 1368.00 stammen Z23 und Z25 (U03 und U04) aus derselben Passage wie Z24.
Damit entfiel die Passage für B01 und B04 schon vor der Stichprobe. Die fehlende Aussage innerhalb
der teilweise gezeigten Passage erscheint deshalb im Nachtrag und zählt nicht als zusätzliches C-Urteil.

## Grenzen

Die Ergebnisse gelten für diese sechs vorbereiteten Entwicklungsfragen, diesen einen Vergleich und die
beiden genannten Modelle, darunter ein lokales Modell. Die drei Wiederholungen messen die Stabilität
für dieselben Fragen. Sie erlauben keine Aussage über unbekannte Fragen.
Der gesonderte Vergleichsweg `/change-analyst/vergleichsarm` bietet keine feste Top-10-Option, dort schreibt das Modell die Antwort.
«Modell ordnet» würde einen weiteren Modellschritt und eine andere Reihenfolge einführen.
Beide blieben ausgeschlossen. Die zusätzlichen Passagen des Agenten gelangen nicht in die Belegantwort.
Für das Urteil über fehlende Inhalte ist Erhan der einzige Bewerter. Im Bogen war die Herkunft
der Passagen verdeckt. Er kennt die Entwicklungsfragen und hat die Freigaben selbst erteilt.

## Drei Probeläufe durch die Konsole, alle von der Zählung ausgeschlossen

Die Probeläufe fanden auf `3b8ad912` vor den beiden neuen Freigaben statt. Deshalb hat Paar A hier zwei Sätze weniger.
Playwright hat für jeden Probelauf einen neuen Browser geöffnet, den vorbereiteten Vergleich und Paar A gewählt,
den Suchweg und «Feste Reihenfolge» angeklickt und die fertige Seite sowie die Antworten der API erfasst.
Alle drei Ansichten zeigten dieselben 19 von 19 Einheiten in derselben Reihenfolge. Beide Agent-Antworten
stimmten einschliesslich Quellen und Prüfstand mit der einfachen Suche überein. Nur Antwort-ID und Zeitstempel
bleiben beim Vergleich der Belegantworten unberücksichtigt.

| Probelauf, jeweils Paar A | Ganz gefunden, vorher und nachher | Nachsuchen, ausgeführt von erlaubt | Tokens ein / aus | USD aus Nutzung | Server in s | Browser in s |
|---|---|---|---:|---:|---:|---:|
| [dry-1](dry/dry-1.json), lokal, einfache Suche ohne Modell | 12 von 14, unverändert | keine vorgesehen | 0 / 0 | 0 | 0.618 | 0.926 |
| [dry-2](dry/dry-2.json), lokal, Agent mit Qwen | 12 von 14, unverändert | 2 von 2 | 10146 / 131 | 0 | 51.403 | 51.677 |
| [dry-3](dry/dry-3.json), Claude API, Agent | 12 von 14 auf 14 von 14 | 1 von 2 | 17587 / 340 | 0.077148 | 17.705 | 18.022 |

Für alle drei Probeläufe zusammen ergeben sich USD 0.077148 aus der gemeldeten Nutzung.
Das ist ein berechneter Betrag. Die lokale Inferenz hat keine API-Gebühr. Die Serverzeit addiert die Dauer der
beiden Anfragen für Aufbau und Suche. Die Browserzeit läuft vom Aufruf der Seite bis zur fertigen Ansicht.
Beim ersten Agent-Aufruf je Route kommt das Laden des Suchmodells hinzu. Ein Probelauf pro Kombination
reicht für keine Aussage zur Stabilität.

## Frühere Messungen

[ADR-027](../../adr/027-coverage-decision.md) beschreibt die Phasen 3 und 4. In Phase 3 zeigte sich ein
Vorteil nur bei Belegen jenseits von Rang zehn. In Phase 4 blieb die Prüfung für solche Belege offen.
Beim [Z4-Lauf vom 11. Dezember, Abschnitt 4](../2026-12-11-z4-primary-run.md) schrieb ein Modell die Antwort.
Ein Vorteil des Agenten liess sich dort nicht zeigen. Die [Messung vom 20. Dezember](../2026-12-20-agent-live/README.md)
dokumentierte im Abschnitt «Suchentscheid» die Aufträge und Treffer auf der Produktseite.
Der Vergleich mit der einfachen Suche stand noch aus. Keine dieser früheren Messungen zählt hier mit.

## Nachtrag vom 29. Dezember 2026: gleich viele Stellen

Der Agent holte mehr Stellen als die einfache Suche: mit Claude je Lauf 13 bis 22 verschiedene Passagen
gegen zehn. Dieser Nachtrag gibt der einfachen Suche in jedem Lauf gleich viele Passagen wie dem Agenten.

| Agent, je 18 Läufe | Passagen je Lauf | Einfache Suche, erste zehn | Agent | Einfache Suche, gleich viele | Einfache Suche, zwanzig |
|---|---:|---:|---:|---:|---:|
| Claude API, `claude-opus-5-5` | 13 bis 22, Median 17.5 | 87/114 | 112/114 | 109/114 | 114/114 |
| Lokal, `qwen3:4b-instruct-2507-q4_K_M` | 11 bis 17, Median 13 | 87/114 | 87/114 | 99/114 | 114/114 |

*Berichtigt am 1. Januar 2027: Bis dahin stand hier, der Agent habe mehr zu lesen bekommen.* Gezählt ist, was die Suchen holten. Nach der letzten erlaubten Suche wird das Modell nicht mehr gefragt, deren Treffer sieht es also nicht: mit Claude in 10 von 18 Läufen, lokal in 15 von 18. Vor sich hatte es im Median 15.5 und 12 Passagen. Am Vergleich der Treffer ändert das nichts.

Für diese vier Angaben wurden die Agent-Läufe in `answers/S01.json` bis `answers/S72.json` getrennt nach Route nachgezählt. Pro Lauf zählt jede `passage_id` in `agent.searches` einmal. Bei `agent.outcome = searches_used` fällt für die Zahl der sichtbaren Passagen die letzte Suche weg, weil [der Agent dort aufhört](../../../tools/commentary_rag/agent_search.py).

Der Unterschied zwischen 87 und 112 kommt also zum grössten Teil mit der Menge. Er belegt nicht, dass ein Modell
besser sucht. H2 bleibt so bestätigt, wie sie festgelegt war, nämlich gegen die ersten zehn. Der Entscheid bleibt,
er stützt sich auf H1.

Die Zahlen der Tabelle wurden nachträglich aus den gespeicherten Läufen gezählt, ohne neuen Modellaufruf
([equal_amount.py](scripts/equal_amount.py)). Es sind dieselben sechs Entwicklungsfragen, dreimal gezählt. Der
durchsuchte Kommentar hat 31 Passagen, zwanzig sind also rund zwei Drittel davon. Wie viele Passagen der Agent holt,
weiss man erst nach seinem Lauf.

## Offline nachrechnen

Im Repository-Stamm mit Python ab 3.10 und seiner Standardbibliothek ausführen.
Der erste Befehl gibt die vollständige Nachzählung als JSON aus. Er benötigt weder Datenbank noch
Modell noch Netzwerk. Er prüft auch die gespeicherten Eingaben, rekonstruiert Bogen und Schlüssel und
akzeptiert in beiden Fassungen nur Änderungen in den Kästchen. Die Zahlen der Seite stehen unter
`offline_totals`, `offline`, `counted.routes`, `displayed`, `per_run`, `ratings` und `dry`.
Zeiten stehen dort in Millisekunden. Die Tabellen zeigen Sekunden, auf drei Nachkommastellen gerundet.

```sh
python3 docs/evidence/2026-12-21-search-ways/scripts/recount.py
python3 docs/evidence/2026-12-21-search-ways/scripts/equal_amount.py
python3 -m unittest discover -s docs/evidence/2026-12-21-search-ways/scripts -v
```

Die Skripte in `scripts/live/` zeigen, wie die 72 Läufe entstanden, und nehmen keinen weiteren an. Sie öffnen
`/change-analyst`, wo die Produktseite am Tag der Messung lag. Seit dem 28. Dezember 2026 liegt sie unter
`/change-analyst/alle-aenderungen`. Der Treiber `product-page.cjs` öffnet sie dort, wenn seine erste Angabe mit
diesem Pfad und dem Zeichen `#` endet.

| Datei | Was sie belegt |
|---|---|
| [manifest.json](manifest.json) | Messplan mit Fragen, Reihenfolge, Hypothesen, Regeln, Modellversionen, Ports und Prüfsummen |
| [offline-inputs.json](offline-inputs.json), [rankings.json](rankings.json), [offline.json](offline.json) | Für die Rechnung nötige Felder der sechs Antworten, vollständige Ranglisten und daraus berechnete Ausgangswerte |
| `answers/S01.json` bis `answers/S72.json`, [counts.json](counts.json) | Die 72 Antworten in registrierter Reihenfolge mit der Ansicht jeder Karte, den Suchfakten, Zeiten und der nachrechenbaren Auswertung |
| [passages.json](passages.json) | Text, Seite und Quelle der im Juli-Kommentar indexierten Passagen für den Bewertungsbogen |
| `dry/` | Drei getrennt markierte Probeläufe mit der gelieferten Belegantwort, den angezeigten Einheiten, Zeiten und Nutzungsdaten |
| `scripts/live/` | Kopie und Prüfung der Originale, Offline-Ranglisten, API- und Konsolenstart, Messplan und Playwright-Treiber |
| `scripts/metrics.py`, `scripts/audit.py`, `scripts/recount.py`, `scripts/equal_amount.py` | Treffer, Entscheidungen, Gleichheit, Zeit, unabhängige Nachrechnung der Kosten und der Vergleich bei gleich vielen Passagen |
| `scripts/sheet.py`, [sheet.md](sheet.md), [sheet-key.json](sheet-key.json) | Bewertungsbogen, Verfahren und Zuordnung der Urteile und Suchtreffer |
| [Version 2](sheet-erhan.md), [Version 1](sheet-erhan-v1.md), [Nachtrag](evidenz-nachtrag-erhan-v2.md) | Erhans endgültige und erste Urteile sowie die Begründung der Änderungen und die Grenze von Teil C |
| `scripts/test_*.py`, `scripts/fixtures/` | Tests mit erfundenen Beispieldaten |
