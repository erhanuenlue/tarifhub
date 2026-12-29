# 27. Dezember 2026 · Nach «Fragen» steht das Ergebnis im Fenster

**Ein Klick auf «Fragen» genügt jetzt, und bei allen sechs vorbereiteten Fragen stehen die amtlichen Werte und die ersten Aussagen dazu im Fenster.** Vorher
stand dort nach dem Klick noch das Formular. Über der Antwort sagen ein paar Zeilen, wer sie gebaut hat und was ein Taxpunkt wert ist.

Geändert sind nur Anordnung und einige Sätze um die Antwort herum. Werte, Sätze des BAG, Quellen, Regeln und Prüfungen sind dieselben
([Vergleich](#ist-der-inhalt-gleich)).

## Was schwer zu lesen war

Kann jemand die Seite lesen, der die Schweizer Analysenliste nicht kennt? Fünf Dinge standen im Weg:

- «Fragen» stand unter der ganzen Liste der 174 Positionen, und nach dem Klick geschah im Fenster nichts Sichtbares.
- Nirgends stand kurz, wer die Antwort schreibt und was «TP» bedeutet.
- Beim Paar 4700.00 und 1368.00 folgte auf den Zusammenhang noch einmal jeder Satz zu jeder einzelnen Position.
- Der Suchentscheid des Agenten bestand vor allem aus langen Listen von Kennungen, mit Zeiten in Millisekunden.
- In einem gespeicherten Lauf des Vergleichswegs kamen die offenen Punkte vor der Antwort des Modells.

## Die fünf Änderungen

| Nr. | Vorher | Jetzt |
| --- | --- | --- |
| 1 | «Fragen» am Ende des Formulars, die Seite bleibt stehen | «Suchweg» und «Fragen» direkt unter der Frage. Die Seite geht einmal je Frage zur Antwort oder zum Grund, warum es keine gibt. |
| 2 | kein Hinweis über der Antwort | Drei kurze Angaben: Code baut die Antwort, warum Code, was ein Taxpunkt wert ist. Mit «Agent» auch, was das Modell entscheidet. In einem gespeicherten Vergleichslauf: Ein Sprachmodell hat die Antwort geschrieben. |
| 3 | beim Paar 4700.00 und 1368.00 jeder Satz offen, ausser der Vorgeschichte | Die Sätze zu jeder einzelnen Position sind eingeklappt, eine Zeile je Überschrift mit der Zahl der Sätze. |
| 4 | im Suchentscheid alle Kennungen offen, Zeiten in Millisekunden | Eine Zeile je Suche mit ihrem Ergebnis, die Kennungen dahinter, Zeiten in Sekunden |
| 5 | in V01 und V02 «Offene Punkte» vor der Antwort des Modells | die Antwort zuerst. V03 und V04 haben keine offenen Punkte. |

Änderung 3 gilt nur in einem Paar, dessen gemeinsamer Teil das BAG zitiert, und nur für eine Position mit mehr als drei Sätzen. Von den vorbereiteten Fragen
trifft das auf 4700.00 mit 1368.00 zu. Offen bleiben Werte, Texte, Hinweise, der «Stand des Freigabebogens», Version und `record_hash`.

**Vorher,** das Fenster nach dem Klick auf «Fragen»:

![Vorher: nach dem Klick zeigt das Fenster das Ende des Formulars, von der Antwort ist nichts zu sehen](2026-12-27-plain-console/vorher.webp)

**Nachher,** dasselbe Fenster nach demselben Klick:

![Nachher: oben steht, dass Code die Antwort baut, darunter beide Werte, der Ausgleich und die CHF 81](2026-12-27-plain-console/nachher.webp)

**Die eingeklappten Sätze** zu 1368.00 und 4700.00 weiter unten:

![Unter jeder Position stehen vier Zeilen zum Aufklappen, darunter offen der Stand des Freigabebogens](2026-12-27-plain-console/positionen.webp)

## Gemessen

Am gebauten Stand im Browser, Fenster 1280 x 720 Pixel, mit dem gespeicherten Vergleich. Zeilen mit * laufen gegen die Test-API, weil kein Modell gefragt wurde.

| Was | Vorher | Jetzt |
| --- | ---: | ---: |
| Oberkante von «Fragen» | 929 | 410 |
| nach einem Klick im Fenster: alle Werte und die erste Aussage, sechs Fragen | 0 von 6 | 6 von 6 |
| beim Paar 4700.00 und 1368.00 im Fenster: beide Werte, der Ausgleich, die CHF 81 | nein | ja |
| dasselbe mit «Agent» * | nein | ja, mit 3 Pixeln Rand |
| Höhe der Seite, Paar 4700.00 und 1368.00 | 6278 | 4177 |
| Höhe der Seite, dasselbe Paar mit «Agent» * | 9310 | 4857 |
| Höhe des Suchentscheids * | 2951 | 575 |
| Paar 4700.00 und 1368.00: eingeklappte Sätze von 32 | 16 | 30 |
| V02: Beginn der Antwort des Modells | 895 | 359 |
| V02: erster Satz des Modells | 1421 | 785 |

Bei 1440, 768, 390 und 320 Pixel Breite lässt sich nichts seitlich schieben: Startseite, beide Paare, eine Antwort mit «Agent», eine gescheiterte Frage, P04 und V02.
Mit der Tastatur allein lässt sich fragen, ein Teil aufklappen, eine Quelle öffnen und wieder schliessen.

## Ist der Inhalt gleich?

- **Alle 174 Positionen und beide Paare,** je einmal auf dem alten und dem neuen Stand gefragt: Text mit allen geöffneten Teilen, amtliche Werte, 5865 Quellen mit
  Seite, Zelle und markierter Stelle und jede Angabe, die ohne Klick sichtbar ist. 175 der 176 Antworten sind Zeichen für Zeichen gleich.
- **Das Paar 4700.00 und 1368.00** hat zwölf Zeilen mehr: sechs Überschriften zum Aufklappen und unter jeder den Hinweis, der bei der Vorgeschichte schon stand.
  Sonst ist nichts anders. Ein Browsertest nimmt genau diese Zeilen heraus und vergleicht den Rest mit der Aufnahme der früheren Anzeige.
- **Kein Modell lief.** Server, Freigaben, Vergleich, Suchindex und gespeicherte Läufe sind unverändert.

## Erhans Urteil

Die eingeklappten Sätze brauchten sein neues Urteil zu dieser einen Antwort. Am 27. Dezember fand er sie **vollständig und brauchbar**. Es fehlt ihm nichts, und er hat
alle eingeklappten Teile geöffnet und gelesen ([Wortlaut](2026-12-27-plain-console/urteil-erhan.md), [Eintrag 46](human-ratings.md#nach-dem-umbau-der-antwort)). Erst danach
wurden die zwölf neuen Zeilen in die Aufnahme übernommen, gegen die der Browsertest die Anzeige prüft.

Es ist ein späteres Urteil derselben Person. Erhan kannte die Änderung, hatte vorher ein Bild davon gesehen und hatte die Sätze selbst freigegeben. Sein Urteil vom
[23. Dezember](2026-12-23-reader-first.md#erhans-neues-urteil) galt der früheren Anzeige und bleibt stehen.

## Unabhängige Prüfung

Codex prüfte vor Erhans Urteil den Diff `b1190db9..1c687753`, mit `gpt-6.3-astra`, Aufwand `ultra`, codex-cli 0.180.0, nur lesend. Es meldete drei Punkte der Stufe P2 und
keinen der Stufe P1. Alle drei sind im Commit `60861928` behoben, bevor Erhan urteilte. Die Commits stehen in PR #279.

| Befund | Was daraus wurde |
| --- | --- |
| Über einer Antwort, die ganz zurückgehalten wurde, stand trotzdem, wer sie gebaut hat. | Dort steht die Angabe nicht mehr. |
| Im Suchentscheid stand «Hier arbeitet ein Sprachmodell (KI)», auch wenn keines gefragt wurde. | Der Satz steht nur, wo ein Modell gefragt wurde. |
| Mit «Agent» verschob sich der Text der Antwort, wenn die Zeile zum Modell verschwand oder ihr Link dazukam. | Die Zeile behält ihren Platz. Die Angabe zur Reihenfolge eines Modells verschiebt die Antwort nur noch nach dem Hochscrollen ([Grenzen](#grenzen)). |

Danach prüfte Codex nur die Korrektur, den Diff `1c687753..d332115a`, mit demselben Modell und Aufwand: kein Punkt der Stufe P1, zwei weitere. Beide bleiben offen,
weil eine Korrekturrunde vorgesehen war. P2: das Rutschen mit «Modell ordnet» ([Grenzen](#grenzen)). P3: Ein Unit-Test findet den fertigen Link «Zum Suchentscheid»
nur über seinen Text, nicht mehr über seine Rolle.

## Grenzen

- **Ob eine Person ohne Vorwissen die Seite versteht, wurde nicht getestet.**
- **Warum die Auftragstaxe sinkt, steht beim Paar jetzt hinter einem Klick,** unter «Grund der Änderung» bei 4700.00. Offen steht nur, warum 1368.00 steigt.
- **Eine Lesehilfe unter dem Paar erklärt Wörter eines Satzes, der jetzt eingeklappt ist** («nun beschlossenen Änderungen», bei 4700.00).
- **Fachwörter bleiben.** «Auftragstaxe», «Evaluation», «transAL-2», «Freigabebogen» und die Kennungen erklärt die Seite nicht.
- **Mit «Modell ordnet» kann die Antwort beim Lesen rutschen.** Wer nach dem Sprung rund 100 Pixel oder mehr nach oben scrollt, bevor die Angabe zur Reihenfolge
  eintrifft, sieht die Antwort nach unten rutschen: um 101 Pixel bei 1280 Pixel Breite, um 181 bei 320. Vor dem Umbau war es gleich. Ohne Hochscrollen bleibt sie
  stehen, mit «Agent» auch nach dem Hochscrollen. Geprüft nur in Chrome. *Berichtigt am 27. Dezember 2026:* Hier stand, dass nichts, was später eintrifft, die Antwort verschiebt.
- **Mit «Agent» wurde am echten Stand nicht gefragt,** weil dafür ein Modell laufen müsste. Geprüft sind die Test-API und der gespeicherte Lauf P04.
- **In V04 gab die Prüfung keinen Satz des Modells frei.** Auch dort steht am Anfang, dass ein Sprachmodell die Antwort geschrieben hat.
- **Die Pixel gelten für ein Fenster von 1280 x 720.** In einem kleineren passt weniger hinein.

*Nachtrag vom 29. Dezember 2026:* Drei der Grenzen gelten nicht mehr ([Belegseite](2026-12-29-known-faults-repaired.md)). «Auftragstaxe», «Evaluation», «transAL-2» und «Freigabebogen» erklärt die Seite auf einen Klick in je
einem Satz. Mit «Modell ordnet» rutscht die Antwort nicht mehr. Version und `record_hash` stehen in einer neuen Antwort unter «Belege». Die übrigen Grenzen bleiben.
