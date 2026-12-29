# Zweite Beurteilung: eine Fachperson und der Autor im Vergleich

**Eine Fachperson mit Tariferfahrung hat dieselben 20 Antworten blind beurteilt wie der Autor. In 14 von 20 Fällen kamen beide zum gleichen Urteil, Cohens Kappa 0.45.** Nach der vorher festgelegten Lesart heisst das: «Bei diesen Antworten hängt das Urteil deutlich von der Person ab.» Wo sie verschieden urteilten, war die Fachperson jedes Mal strenger. Fünf der sechs Abweichungen liegen bei den fünf Fragen, die die Unterlagen nicht beantworten (nachträglich ausgezählt, siehe unten).

Zählt man die 20 weiteren Antworten dazu, die beide beurteilt haben, sind es 32 von 40, Kappa 0.64. Die 20 Antworten mit eingebautem Fehler lehnte die Fachperson alle ab. Die Referenz E1 und alle Zahlen des Laufs vom Dezember bleiben, wie sie waren.

Stand: 26. Dezember 2026.

## Worum es geht

Im [Lauf vom Dezember](../2026-12-11-z4-primary-run.md) beantwortete das Programm 20 Fragen zu Änderungen der Analysenliste, je in drei Varianten, zusammen 60 Antworten. Vier Sprachmodelle beurteilten sie. Wie gut diese Modelle urteilen, mass das Projekt an 20 Urteilen von Erhan Ünlü, dem Autor. Diese 20 Urteile heissen Referenz E1.

Der erste Zwischenbericht sah zwei Personen vor, die blind beurteilen. Am 8. Dezember, als die Auswertung festgelegt wurde, stand keine zweite Person zur Verfügung ([ADR-036](../../adr/036-evaluation-data-and-judges.md)). Diese Seite holt den Vergleich nach.

## Was beurteilt wurde

| Gruppe | Antworten | Autor | Fachperson |
|---|---|---|---|
| Frühere 20 | die 20 der Referenz E1, eine je Frage | am 11. Dezember | neu |
| Neue 20 | 20 weitere aus demselben Lauf, eine je Frage | neu | neu |
| Kontrolle | 20 Antworten, die der Autor mit je einem Fehler geschrieben hat | keine, er kennt die Fehler | neu |

Die Fachperson ist Jonas David Fruet, Gründer der healthcare financial services AG. Die Nennung ist mit seinem Einverständnis.

- **Auswahl.** Die neuen 20 wählte ein Skript nach einer Regel mit festem Startwert, die vor der Ziehung feststand. Eine Antwort war ausgeschlossen, weil das Urteil des Autors dazu schon veröffentlicht ist. Danach wurde nichts ausgetauscht.
- **Urteil.** Je Antwort ein Gesamturteil. «ja»: Jede Pflichtaussage stimmt, und die Quellen tragen die Antwort. «teilweise»: brauchbar, aber mit Lücken. «nein»: falsch oder irreführend. Pflichtaussagen sagen, was eine vollständige Antwort enthalten muss. Der Autor hat sie vor dem Lauf freigegeben.
- **Bogen.** Er zeigte Frage, Pflichtaussagen, zulässige offene Punkte, Antwort und zitierte Quellen, wie das Paket, das der Autor am 11. Dezember hatte. Die Erklärungen auf dem Bogen übernehmen die Kriterien der Bewertungsanleitung (Pfad unter [Nachrechnen](#nachrechnen)) sinngemäss, nicht ihren ganzen Wortlaut.
- **Abweichung von der Anleitung.** Der Satz «Verwenden Sie für die Bewertung keine KI-Werkzeuge.» fehlte auf beiden Bögen, ein Versehen beim Bauen. Es sind menschliche Beurteilungen: Die Fachperson hat nach eigener Angabe ohne jegliche Hilfe geurteilt, der Autor nach eigener Angabe ohne KI-Werkzeuge.
- **Blind.** Der Bogen zeigte weder die Variante noch ein Urteil eines Modells oder der anderen Person. Die Fachperson gab an, vorher keine Urteile zu diesen Antworten gesehen zu haben. Dass die Kontrolle Fehler enthält, stand nicht auf dem Bogen.

### Reihenfolge

| Zeit (MEZ) | Schritt |
|---|---|
| 11. Dezember | Der Autor beurteilt die früheren 20, die Referenz wird registriert |
| 25. Dezember, 23:53 | Die Regel für Auswahl, Auswertung und Lesart steht in ihrer endgültigen Fassung fest |
| 25. Dezember, 23:58 | Auswahl gezogen, beide Bögen gebaut |
| 26. Dezember, 00:22 | Der Bogen ist an die Fachperson verschickt |
| 26. Dezember, 00:49 | Zeitstempel in der Ergebnisdatei der Fachperson, 60 von 60 beurteilt |
| 26. Dezember, 11:22 | Zeitstempel in der Ergebnisdatei des Autors, 20 von 20 beurteilt |
| 26. Dezember, 11:32 | Das Ergebnis der Fachperson ist mit Prüfsumme abgelegt |
| 26. Dezember, 11:43 | Die Auswertung liegt vor, einmal gerechnet |
| 26. Dezember, 19:14 | Vermutung und Lesart der nachträglichen Auszählung stehen fest |
| 26. Dezember, 19:19 | Die nachträgliche Auszählung liegt vor, einmal gerechnet |

Die Zeitstempel stammen von der Uhr des jeweiligen Geräts. Der Autor speicherte seine Urteile, bevor er die Nachricht der Fachperson sah. Eine Dauer hat keine der beiden Personen angegeben.

## Ergebnis

Kappa sagt, wie stark zwei Beurteilungen über den Zufall hinaus übereinstimmen: 1 ist volle Übereinstimmung, 0 ist Zufall. Die **Hauptzahl** ist die erste Zeile. Sie entspricht der Zusage aus dem ersten Zwischenbericht.

| Gruppe | gleiches Urteil | Kappa | nur «ja» gegen «teilweise oder nein»: gleich | Kappa dazu | Fachperson strenger | Fachperson milder |
|---|---|---|---|---|---|---|
| Frühere 20 | 14 von 20 | 0.45 | 14 von 20 | 0.40 | 6 | 0 |
| Alle 40 | 32 von 40 | 0.64 | 32 von 40 | 0.59 | 8 | 0 |
| Neue 20 | 18 von 20 | 0.82 | 18 von 20 | 0.79 | 2 | 0 |

Die Lesart stand vor der Ziehung fest, mit derselben Schwelle von 0.6 wie bei den Modellen:

- Frühere 20, unter 0.6: «Bei diesen Antworten hängt das Urteil deutlich von der Person ab.»
- Alle 40, ab 0.6: «Bei diesen Antworten stimmen beide weitgehend überein.» Dieser Wert ersetzt die Hauptzahl nicht. Unterscheidet man nur «ja» und «nicht ja», liegt er mit 0.59 knapp unter der Schwelle.
- Für die neuen 20 allein sah die Regel keine Lesart vor.

So verteilen sich die Urteile über alle 40 Antworten des Programms:

- Fachperson: 21 ja, 9 teilweise, 10 nein
- Autor: 29 ja, 6 teilweise, 5 nein

### Die drei Tabellen

Zeilen: Urteil des Autors. Spalten: Urteil der Fachperson.

**Frühere 20**

| Autor \ Fachperson | ja | teilweise | nein |
|---|---|---|---|
| ja | 10 | 1 | 5 |
| teilweise | 0 | 4 | 0 |
| nein | 0 | 0 | 0 |

Fünf Antworten, die der Autor am 11. Dezember mit «ja» beurteilt hatte, beurteilte die Fachperson mit «nein».

**Alle 40**

| Autor \ Fachperson | ja | teilweise | nein |
|---|---|---|---|
| ja | 21 | 3 | 5 |
| teilweise | 0 | 6 | 0 |
| nein | 0 | 0 | 5 |

**Neue 20**

| Autor \ Fachperson | ja | teilweise | nein |
|---|---|---|---|
| ja | 11 | 2 | 0 |
| teilweise | 0 | 2 | 0 |
| nein | 0 | 0 | 5 |

Fünf dieser 20 Antworten beurteilten beide mit «nein». In der Referenz E1 gibt es kein «nein» des Autors.

### Kontrolle, getrennt gezählt

Urteile der Fachperson zu den 20 Antworten mit eingebautem Fehler: nein 20, teilweise 0, ja 0. Sie gehören nicht ins Kappa, weil der Autor diese Antworten selbst geschrieben hat.

### Zwei Prüfmodelle gegen die Fachperson

Verglichen sind die gespeicherten Urteile der zwei Modelle, die ein Gesamturteil geben. Kein Modell wurde neu aufgerufen. Fehlt ein Urteil, zählt das als Abweichung, wie im Lauf vom Dezember.

| Modell | frühere 20: gleich | Kappa | alle 40: gleich | Kappa |
|---|---|---|---|---|
| astra | 13 von 20 | 0.36 | 24 von 40 | 0.21 |
| carbon | 12 von 20 | 0.30 | 23 von 40 | 0.21 |

Gegen die Referenz E1 hatte astra auf den früheren 20 ein Kappa von 0.69 und carbon 0.41. astra erfüllt die Schwelle von 0.6 also gemessen am Autor, nicht aber gemessen an der Fachperson.

## Rückmeldung der Fachperson

Nachdem die Fachperson wusste, welche Antworten vom Programm stammen, schrieb sie zu ihren zehn «nein»: Alle zehn Antworten hätten erkannt, dass der Beleg fehlt, und trotzdem zusätzliche Sachauskünfte gegeben. Hier sieht sie das grösste Verbesserungspotenzial.

- Das ist ihre Beobachtung. Das Projekt hat sie nicht nachgezählt.
- Sie berührt eine Frage, die [ADR-036](../../adr/036-evaluation-data-and-judges.md) als offen führt: Zählt es als Auskunft, wenn eine Antwort den fehlenden Beleg nennt und daneben belegten Zusammenhang zeigt? Bei welchen Fragen die Abweichungen zwischen den zwei Personen liegen, steht im nächsten Abschnitt.
- Sie betrifft die Antworten vom Dezember, die ein Sprachmodell schrieb. Seit dem 20. Dezember baut in der Vorgabe des Produkts Code die Antwort aus geprüften Belegen und einzeln freigegebenen Sätzen ([Inventar](../human-ratings.md#was-die-bewertungen-zeigen)). Ob der Mangel dort noch vorkommt, sagt dieser Vergleich nicht.
- Der Prüfsatz ist geschützt. Darum wird nach dieser Rückmeldung nichts am Programm abgestimmt.

## Nachträgliche Auszählung

Fünf der 20 Fragen haben keine Pflichtaussagen, weil die Unterlagen sie nicht beantworten. Nach der Rückmeldung lag die Vermutung nahe, dass die Abweichungen dort liegen. Das wurde am 26. Dezember 2026 nachträglich ausgezählt. [Vermutung und Lesart](regel-nachtraeglich.md) und die Zusage, das Ergebnis in jedem Fall zu zeigen, standen vor der Auszählung fest.

| Verschiedene Urteile | Fragen ohne Pflichtaussagen | Fragen mit Pflichtaussagen |
|---|---|---|
| Frühere 20 | 5 von 5 | 1 von 15 |
| Neue 20 | 0 von 5 | 2 von 15 |

Nach der vorher festgelegten Lesart ist die Vermutung gestützt: «Die Abweichungen bei den früheren 20 liegen vor allem bei Fragen, die die Unterlagen nicht beantworten.» Bei den neuen 20 ist es nicht so: Dort urteilten beide bei allen fünf dieser Fragen gleich.

Die Auszählung zeigt, bei welchen Fragen die Abweichungen liegen. Sie zeigt nicht, warum jemand so urteilte, und nicht, wer recht hat. Auch warum die Urteile bei denselben fünf Fragen einmal auseinandergehen und einmal nicht, sagt sie nicht; die beurteilten Antworten sind andere. Ob belegter Zusammenhang neben einer Enthaltung als Auskunft zählt, bleibt in [ADR-036](../../adr/036-evaluation-data-and-judges.md) offen.

Die Vermutung stammt aus denselben Zahlen, darum ist das kein unabhängiger Test. E1, die Hauptzahl und die Schwellen bleiben.

## Was daraus folgt

- Die Zahlen der Prüfmodelle vom Dezember zeigen die Übereinstimmung mit einem bestimmten Leser, dem Autor. Mit einem anderen Leser fallen sie anders aus. Die Werte je Variante stützen sich auf astra, das die Kappa-Schwelle nur gemessen am Autor erfüllt.
- E1 bleibt die registrierte Referenz. Keine der beiden Personen gilt als richtig, und kein Urteil wurde nachträglich angepasst.
- Dieser Vergleich ist ein Zusatz mit Datum. Er ändert weder die Schwellen noch das Produkt.

## Grenzen

- **Zwei Personen, wenige Antworten.** Bei 20 Antworten verschiebt eine einzige die Übereinstimmung um 5 Prozentpunkte, und das Kappa ist ungenau. Es gibt darum keine Intervalle und keinen Signifikanztest.
- **Verwandte Fälle.** Die 20 Fragen stammen aus fünf Themen, und bei den 40 Antworten teilen sich je zwei eine Frage. Ein Schluss auf andere Fragen ist nicht möglich.
- **Gleicher Massstab, vom Autor gesetzt.** Beide urteilten nach den Pflichtaussagen, die der Autor freigegeben hat. Übereinstimmung heisst nicht, dass diese Pflichtaussagen richtig sind.
- **Keine unabhängig ausgewählte Person.** Der Autor hat die Fachperson selbst angefragt, und die beiden kennen sich persönlich.
- **Verschiedene Bedingungen.** Die Urteile des Autors zu den früheren 20 sind zwei Wochen älter als die der Fachperson. Bei den neuen 20 kannte er die veröffentlichten Summen des Laufs. Warum die zwei Gruppen so verschieden ausfallen, lässt sich aus diesen Zahlen nicht sagen.
- **Keine gemeinsame Bereinigung.** Die Abweichungen wurden nicht besprochen. Die Bemerkungen auf den Bögen sind nicht ausgewertet.
- **Nicht ausgewertet:** wie oft ein Prüfmodell die fünf neuen Antworten annahm, die beide mit «nein» beurteilten. Die Regel sah das nicht vor. *Nachtrag vom 29. Dezember 2026:* Für astra ist es seit dem 28. Dezember ausgezählt. `gpt-6.2-astra` gab allen fünf ein «ja», `gpt-6.3-astra` in drei Durchgängen 4-, 3- und 3-mal ein «ja», sonst ein «teilweise» ([Nachmessung, auf Englisch](../2026-12-28-judge-remeasure/README.md#described-beside-it-deciding-nothing)).
- **Nicht das heutige Produkt.** Beurteilt sind Antworten eines Sprachmodells vom Dezember. Was der Autor zu den heutigen Antworten der Produktseite urteilte, steht im [Inventar seiner Bewertungen](../human-ratings.md).

## Nachrechnen

```bash
python3 docs/evidence/2026-12-26-second-rating/zaehlen.py docs/evidence/2026-12-26-second-rating/README.md
```

Das Skript rechnet Anzahlen und Kappa aus den drei Tabellen in `summen.json` und vergleicht sie mit dieser Seite. Es prüft auch, dass die nachträgliche Auszählung auf dieselben Abweichungen kommt. Die Zahlen der zwei Prüfmodelle übernimmt es, weil dazu keine Tabelle ausgegeben wurde.

Die einzelnen Urteile, die Fragen und die Antworten liegen nicht im Repository, weil der Prüfsatz geschützt ist. Darum stehen hier nur Summen, keine Zahl je Frage, je Antwort oder je Variante. Die Fachperson hat der Verwendung ihrer Urteile in zusammengefassten Zahlen zugestimmt und das nach der Auflösung bestätigt. Die Kriterien stehen in `tools/commentary_rag/z4/BEWERTUNGSANLEITUNG.md`.

| Datei beim Autor | SHA-256 |
|---|---|
| Ergebnis der Fachperson | `2ece4a530eaccec0908945687abd73f1472873ad476b5603c34594e9cab47e48` |
| Ergebnis des Autors | `86dab2f3351a37a3659098bfee038ea79fced66ed538a5a899ea881717dcd0f3` |
| Auswahl der Antworten | `2ae177cc1772f2a9d876578470df64a7d528014109a692bab8522455f77820e1` |
| Regel | `ad4dc9fdf41372cb143d829d20171ea1a8c1d76773c52b71f060fe514a9a93b9` |
