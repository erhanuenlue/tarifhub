# Regel: Urteil über die sechs Kurzantworten und Auszählung der ersten Stellen

Festgehalten am 30. Dezember 2026, bevor der Beurteilungsbogen ausgegeben und bevor das Zählskript auf den echten Daten gelaufen ist. Stand des Produkts: main `35653bca6f6daf3826cc2596200902f98e4ec301`. Die Regel wird danach nicht mehr geändert. Was sich als falsch herausstellt, steht als datierter Nachtrag darunter.

## Teil 1: Das Urteil über die Kurzantworten

**Gegenstand.** Die Hauptseite des Change Analyst bietet sechs feste Fragen an. Unter «Antwort» zeigt sie zu jeder einen Auszug aus der ganzen Antwort, hier «Kurzantwort» genannt. Code wählt den Auszug aus, kein Sprachmodell. Beurteilt werden alle sechs Kurzantworten, also alles, was die Hauptseite an dieser Stelle anbietet. Es ist keine Stichprobe.

| Nr. | Frage auf der Seite | Positionen |
|---|---|---|
| 1 | Zwei Tarife ändern sich am selben Tag. Warum? | 4700.00 und 1368.00 |
| 2 | Was hat sich geändert, und warum? | 1012.00 und 1745.00 |
| 3 | Was hat sich geändert, und warum? | 4700.00 |
| 4 | Was hat sich geändert, und warum? | 1368.00 |
| 5 | Was hat sich geändert, und warum? | 1012.00 |
| 6 | Was hat sich geändert, und warum? | 1745.00 |

Die ganzen Antworten zu diesen Fragen sind schon beurteilt (23. bis 25. Dezember 2026). Der Auszug wurde bisher nicht beurteilt. Die sechs Kurzantworten lagen beim Schreiben dieser Regel vor.

**Wer urteilt.** Erhan, Autor des Projekts und menschliche Referenz. Er hat die Sätze, aus denen die Antworten bestehen, früher selbst freigegeben. Das Urteil ist darum nicht unabhängig.

**Was er sieht.** Die Frage, das Bild der Kurzantwort und daneben die Originale des BAG (Kommentar, amtliche Änderung, beide Fassungen der Analysenliste), im Kommentar sind für alle sechs Fragen nach derselben Regel die Sätze markiert, die für die Position freigegeben sind. Der Bogen enthält keine Einschätzung anderer.

**Drei Fragen je Kurzantwort.** Antworten: «Ja», «Nein», «Kann ich nicht entscheiden».

| Frage | Bedeutung |
|---|---|
| Korrekt? | Alles, was dasteht, stimmt mit dem Original des BAG überein, und nichts davon führt in die Irre. |
| Vollständig? | Die Kurzantwort beantwortet die gestellte Frage. Was man dafür aus dem Material des BAG braucht, steht hier. Weitere Einzelheiten dürfen erst in der ganzen Antwort stehen. |
| Brauchbar? | Man findet und versteht ohne Umwege, was sich ändert und warum, und kann damit arbeiten. |

«Korrekt» und «Brauchbar» haben denselben Wortlaut wie bei den ganzen Antworten. «Vollständig» ist auf die gestellte Frage bezogen: Einzelheiten dürfen fehlen und erst in der ganzen Antwort stehen, die unter «Ganze Antwort mit allen Belegen» einen Klick entfernt ist. Fehlt etwas, das man zur Beantwortung der Frage braucht, gilt der Klick nicht als Ersatz.

**Bestanden** ist eine Kurzantwort, wenn alle drei Fragen mit «Ja» beantwortet sind. Berichtet wird je Frage, wie viele der sechs ein «Ja» haben, dazu jedes «Nein» mit der Bemerkung im Wortlaut. «Kann ich nicht entscheiden» zählt nicht als bestanden und wird einzeln genannt.

**Was bei einem «Nein» geschieht.**

1. «Korrekt: Nein»: Die Kurzantwort ist falsch oder führt in die Irre. Sie wird behoben und danach neu beurteilt. Sie bloss als Grenze zu notieren, genügt nicht.
2. «Vollständig: Nein»: Eine wichtige Angabe fehlt. Sie wird ergänzt, danach wird neu beurteilt.
3. «Brauchbar: Nein»: Wird behoben, danach wird neu beurteilt.
4. «Kann ich nicht entscheiden»: Die offene Stelle wird am Original geklärt, danach wird neu beurteilt.

Behoben wird die Ursache im Code, nicht der einzelne Text. Ändert die Behebung auch andere der sechs Kurzantworten, werden auch diese neu beurteilt. Massgebend ist die Prüfsumme über alles, was die Kurzantwort inhaltlich zeigt: Überschrift, Summensatz, Werte, Fingerabdrücke, Hinweise und die gezeigte Stelle des BAG. Bringt eine Behebung einen neuen Teil in die Kurzantwort, kommt er zuerst in die Prüfsumme. Im Zweifel werden alle sechs neu beurteilt.

**Wann eine Runde gilt.** Die erste Runde ist der erste Text mit allen sechs Urteilen, den Erhan einfügt. Was bis zur Abgabe nicht behoben und neu beurteilt ist, bleibt ein «Nein».

**Beide Urteile bleiben sichtbar.** Das erste Urteil wird nicht überschrieben. Der Nachweis zeigt beide Runden mit Datum, Stand des Codes und Prüfsumme der beurteilten Anzeige. Ein «Ja» in der zweiten Runde macht aus der ersten kein «Ja».

**Grenzen.** Ein Beurteiler, der das System baut. Er kennt die Antworten. Sechs Fragen zu vier Positionen und einem Paar von Fassungen. Zwei Kurzantworten (1012.00 und 1745.00) sind fast gleich, sechs Urteile sind darum nicht sechs unabhängige Fälle. Das Ergebnis sagt nichts über die übrigen der 174 geänderten Positionen.

## Teil 2: Die Auszählung der ersten Stellen

**Frage.** Bevor das Sprachmodell einen Entwurf schreibt, gibt ihm der Code höchstens fünf Stellen aus dem Kommentar des BAG. Wie viele der Sätze, die den Grund nennen, liegen schon darin?

**Fälle.** Dieselben sechs Fragen, Vergleich vom 1. Januar 2026 auf den 1. Juli 2026.

**Was gezählt wird.** Ein freigegebener Satz aus dem Kommentar mit der Rolle «Grund», je Position. Er zählt als enthalten, wenn sein ganzer Wortlaut in den gegebenen Stellen steht. Liegt er auf zwei Stellen verteilt, müssen beide dabei sein. Bei zwei Positionen zählen die Sätze beider Positionen zusammen. Derselbe Satz, der für beide Positionen freigegeben ist, zählt dabei für jede Position einmal. Das betrifft 1012.00 mit 1745.00: Dort ist es ein einziger Satz, zweimal gezählt. Zu 1012.00 und 1745.00 gibt es keinen freigegebenen Grund, weil der Kommentar keinen nennt. Dort wird stattdessen der Satz mit der Rolle «Beschreibung» gezählt und getrennt ausgewiesen, nie mit den Gründen zusammengezählt.

**Drei Wege.**

| Weg | Stellen |
|---|---|
| A, das Produkt | die ersten Stellen, wie sie das Modell heute bekommt |
| B, die einfache Suche | die ersten Treffer der Suche zur selben Frage, gleich viele wie in A |
| C, ohne Vorauswahl | wie A, aber ohne die Stellen, die der Leser beim Import nach vorne stellt |

Weitere Suchen des Agenten zählen nicht mit: Hier geht es um den Start, nicht um das Ergebnis eines ganzen Laufs. Dazu wird berichtet, welche Stellen es sind, damit man jede Zahl nachprüfen kann.

**Bedeutung.** Nur eine Beschreibung. Sechs Fragen, die sich überschneiden, beweisen keinen Vorteil eines Wegs. Es gibt keine Schwelle und keinen Test. Bringt das Produkt bei einer Frage weniger Sätze als ein anderer Weg, wird die Ursache gesucht und offen berichtet. Eine Änderung an der Auswahl der Stellen braucht danach eine eigene Messung.

**Wirkung auf Nutzer.** Die ersten Stellen betreffen den Entwurf des Modells. Die gültige Antwort baut Code aus freigegebenen Sätzen, unabhängig von diesen Stellen.

**Was vorher bekannt war.** Das Mass wurde am 30. Dezember 2026 festgelegt, bevor das Skript auf den echten Daten lief. Die Auszählung ist trotzdem keine blinde Messung, denn beim Schreiben lagen schon vor:

- die Treffer der einfachen Suche zu allen sechs Fragen, gespeichert mit den Antworten,
- der Start zu den beiden Paaren vom 28. Dezember, also vom heutigen Ablauf,
- ältere Starts zu 4700.00 (13. bis 16. Dezember) und zu 1368.00 (15. Dezember), bevor der Ablauf seine heutige Form hatte.

Daraus lässt sich von Hand zählen, wie viele Sätze zum Grund enthalten sind:

| Frage | Start des Produkts | Einfache Suche, erste fünf |
|---|---|---|
| 4700.00 mit 1368.00 | 2 von 7 (28. Dezember) | 4 von 7 |
| 4700.00 | 2 von 4 (13. bis 15. Dezember), 0 von 4 (Abend des 15. Dezember) | 2 von 4 |
| 1368.00 | 3 von 3 (15. Dezember) | 0 von 3 |

Beim Paar enthielt der Start also weniger Gründe als die einfache Suche, bei 1368.00 mehr. Bei 4700.00 kommt es auf den Stand des Ablaufs an. Welche Zahl heute gilt, zeigt erst das Skript.

**Ausführung.** Auf einer Kopie der Daten, ohne Schlüssel, ohne Sprachmodell und ohne Netz. Das Skript vergleicht vor dem Zählen, ob die sechs Kurzantworten aus der Kopie dieselben Texte zeigen wie der Bogen. Stimmt eine nicht überein, wird das gemeldet, und für diese Frage gilt das Urteil aus dem Bogen nicht als Urteil über die Anzeige auf dem Mac.
