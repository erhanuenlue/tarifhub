# Findet eine andere Rangfolge die Belege häufiger?

<!-- count: decision -->

**Kein klarer Unterschied, darum bleibt der heutige Standard.**

Die heutige Suche fand unter den ersten fünf Treffern bei 73 von 76 Fragen alle Sätze, die Erhan als Beleg markiert hatte. Die reine Stichwortsuche schaffte 68, die heutige Suche mit nachgeschaltetem Reranker 74. Entschieden hat eine Regel, die vor der ersten Suche feststand: Eine andere Rangfolge muss in deutlich mehr Abschnitten gewinnen als verlieren. Das gelang keiner.

| Gegen die heutige Suche, erste 5 | Abschnitte gewonnen | verloren | gleich | p | p nach Holm | Differenz in Fragen | 95-%-Intervall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| K, nur Stichwörter | 0 | 5 | 34 | 0.0625 | 0.125 | −5 | −9 bis −1 |
| R, H mit Reranker | 2 | 1 | 36 | 1 | 1 | +1 | −2 bis +4 |

<!-- /count -->

Das heisst nicht, dass die drei Rangfolgen gleich gut sind. Es heisst, dass dieser Vergleich keine bessere gefunden hat. Am Produkt ändert sich nichts.

## Worum es geht

Das Bundesamt für Gesundheit (BAG) erklärt jede Änderung der Analysenliste in einem Kommentar. Das Produkt durchsucht ihn, wenn jemand nach einer Änderung fragt. Der Kommentar ist dafür in
Passagen zerlegt, kurze Stücke von einem oder wenigen Absätzen. Die Suche ordnet diese Passagen nach der Frage und nimmt die ersten zehn. Steht der entscheidende Satz weiter hinten, fehlt er.

Verglichen sind drei Rangfolgen, mit denselben Fragen über dieselben Passagen der Ausgabe, um die es in der Frage geht:

- **K** ordnet nur nach gemeinsamen Wörtern (Verfahren BM25).
- **H** ist die heutige Suche. Sie verbindet K mit einem Sprachmodell, das ähnliche Bedeutungen erkennt (multilingual-e5). Gemessen ist sie auf den Passagen des Messindex. Das Produkt
  schneidet Juli 2025, Januar 2026 und Juli 2026 etwas anders, dort liegen 34 der 76 Fragen. Eine [Gegenprobe](#gegenprobe-mit-den-passagen-des-produkts) auf seinen Passagen fand dieselben
  Fragen vollständig.
- **R** nimmt die ersten 20 Treffer von H und lässt sie von einem zweiten Modell neu ordnen, dem Reranker `BAAI/bge-reranker-v2-m3`.

Eine Frage gilt als **vollständig** gefunden, wenn alle Sätze, die Erhan für die Antwort markiert hat, ganz in den ersten 5 Treffern stehen, jeder in seinem eigenen Abschnitt. Dieselbe
Zählung gibt es für die ersten 10. Fehlt einer von drei Sätzen, ist die Frage nicht vollständig, denn der fehlende kann die Bedingung sein, auf die es ankommt.

## Die Fragen und ihre Herkunft

Beide Fragensätze waren eingefroren, bevor eine Suche sie sah.

- **Satz A, 40 Fragen:** «28 Fragen hat Claude entworfen und Erhan geprüft: 14 übernommen, 14 präzisiert. 12 Fragen sind mit KI formuliert. Die Belegsätze aller 40 hat Erhan markiert, bei
  8 der 28 hat er den Entwurf korrigiert.» ([Fragen](set-a.json), [Export](export-a.json), [Nachricht](message-a.md))
- **Satz B, 39 Fragen:** «39 Fragen hat Claude am 25. Dezember 2026 entworfen und Erhan geprüft: 28 übernommen, 11 umformuliert, keine gestrichen. Die Belegsätze hat Erhan markiert, bei
  12 Fragen hat er die vorgeschlagene Auswahl erweitert.» ([Fragen](set-b.json), [Export](export-b.json), [Nachricht](message-b.md))

Bei 36 Fragen aus Satz B sagte Erhan, dass die markierten Sätze die Frage ganz beantworten. Nur sie zählen mit. Die drei anderen (n02, n09, n29) stehen
[weiter unten](#drei-fragen-die-der-kommentar-nicht-ganz-beantwortet) in Worten. Zusammen sind es 76 Fragen in 39 Abschnitten aus sechs Kommentaren: Juli 2022, 2023, 2024 und 2025, Januar
und Juli 2026. Seine Markierungen sind die [Einträge 35 und 36](../human-ratings.md#die-fragen-fur-die-suchmessung) seiner Bewertungen.

## Die Regeln

Der [Plan](plan.md) enthält die drei Regeltexte Wort für Wort. Er kam mit Fragen und Zählskript am 25. Dezember um 17:21 Uhr in den
[Commit 3b912b8c](https://github.com/erhanuenlue/tarifhub/commit/3b912b8c3d32b4d8aaaaadf2249e44dbd85c8f99), der eine Messlauf folgte danach
([Commit d9f6009d](https://github.com/erhanuenlue/tarifhub/commit/d9f6009d14d720c4e71f262649e5b8e73fac0815)). Gemessen ist der Stand `ac3781f9` des Produkts. An Fragen, Belegsätzen, Regeln und
Messskript wurde seither nichts geändert. Am Zählskript sind zwei Fehler behoben, die den Vergleich nicht berühren, und der ganze Lauf ist danach wiederholt
([Unabhängige Prüfung](#unabhangige-prufung)).

Gezählt wird nach Abschnitten, weil sich Fragen zum selben Abschnitt gleichen. Ein Abschnitt ist gewonnen, wenn eine Rangfolge dort mehr Fragen vollständig findet als H, und verloren, wenn
es weniger sind. Eine Rangfolge ist nur dann «deutlich besser», wenn drei Dinge zutreffen:

1. Der Vorzeichentest über gewonnene und verlorene Abschnitte bleibt unter 0.05, korrigiert nach Holm, weil es zwei Vergleiche sind.
2. Auf den ersten 10 findet sie mindestens so viele Fragen vollständig wie H.
3. In keinem der beiden Fragensätze verliert sie mehr Fragen, als sie gewinnt.

Sonst bleibt der heutige Standard. «Deutlich schlechter» heisst: derselbe Test unter 0.05, mit mehr verlorenen Abschnitten.

## Ergebnis

<!-- count: parts -->

| Vollständig gefundene Fragen | von | K, erste 5 | H, erste 5 | R, erste 5 | K, erste 10 | H, erste 10 | R, erste 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **alle** | 76 | 68 | 73 | 74 | 73 | 74 | 74 |
| Satz A | 40 | 37 | 38 | 39 | 38 | 38 | 39 |
| Satz B | 36 | 31 | 35 | 35 | 35 | 36 | 35 |
| A, von Claude entworfen, von Erhan geprüft | 28 | 26 | 27 | 28 | 27 | 27 | 28 |
| A, mit KI formuliert | 12 | 11 | 11 | 11 | 11 | 11 | 11 |
| B, Frage ohne Position | 26 | 23 | 25 | 25 | 25 | 26 | 25 |
| B, Position steht nicht im Beleg | 9 | 8 | 9 | 9 | 9 | 9 | 9 |
| ein Belegsatz | 32 | 29 | 32 | 31 | 32 | 32 | 31 |
| mehrere Belegsätze | 44 | 39 | 41 | 43 | 41 | 42 | 43 |
| Abschnitte, in denen die ersten 10 abweichen können | 59 | 53 | 56 | 57 | 56 | 57 | 57 |

<!-- /count -->

Die Gruppen stehen nur zur Beschreibung da, ohne eigenen Test. In den Ausgaben vom Juli 2023 und Juli 2025 geben die ersten 10 Treffer den ganzen Kommentar zurück, dort kann sich erst auf den
ersten 5 etwas unterscheiden. In Satz B fehlt in den beiden Gruppen eine Frage: Nur bei n34 nennt ein Belegsatz die Position der Frage, darum ist sie ein einzelner Fall. H und R finden ihre drei
Belegsätze auf den ersten 5, K erst danach.

<!-- count: sentences -->

| Einzelne Belegsätze gefunden | von | K, erste 5 | H, erste 5 | R, erste 5 | K, erste 10 | H, erste 10 | R, erste 10 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **alle** | 138 | 126 | 135 | 136 | 135 | 136 | 136 |
| Satz A | 70 | 67 | 68 | 69 | 68 | 68 | 69 |
| Satz B | 68 | 59 | 67 | 67 | 67 | 68 | 67 |

<!-- /count -->

### Was offen bleibt

<!-- count: intervals -->

- **Reranker:** Das Intervall reicht von −2 bis +4 Fragen (−2.9 bis +5.6 Prozentpunkte). Ein kleiner Gewinn bleibt möglich, ein kleiner Verlust auch.
- **Stichwörter:** K fand 5 Fragen weniger und gewann keine. Das Intervall liegt ganz unter null (−9 bis −1 Fragen, −12.8 bis −1.4 Prozentpunkte). Der festgelegte Test nennt K trotzdem nicht «deutlich schlechter»: Nur 5 Abschnitte unterscheiden sich, und unter sechs kann er nichts entscheiden. Das spricht gegen K, beweist es aber nicht.

<!-- /count -->

Vor der ersten Suche war mit Simulationen berechnet, was dieser Fragensatz erkennen kann. Die Zahlen stammen aus dem [zweiten Nachtrag](plan.md#zweiter-nachtrag-25-dezember-2026) und sind hier nicht neu
gerechnet. Sie nennen die Chance, einen Gewinn von 20 Prozentpunkten zu finden:

| Der Arm verliert von den Fragen, die H findet | einzelner Vergleich | strengerer Schritt nach Holm |
|---|---:|---:|
| 3 % | 78 bis 86 % | 69 bis 79 % |
| 6 % | 66 bis 74 % | 54 bis 64 % |
| 10 % | 53 bis 61 % | 41 bis 49 % |

Einen Gewinn von 10 Punkten fände er höchstens in 38 % der Fälle.

<!-- count: room -->

**Nach oben war kaum Platz.** Das wurde erst nach dem Lauf gerechnet und entscheidet nichts: H liess auf den ersten 5 nur 3 von 76 Fragen offen, in 3 Abschnitten. Selbst eine fehlerlose Rangfolge hätte also höchstens 3 Abschnitte gewonnen, und mit 3 zu 0 ist p = 0.25. Mit diesen Fragen konnte keine Rangfolge «deutlich besser» werden. Die Messung zeigt, dass die heutige Suche hier wenig offen lässt. Sie zeigt nicht, wie die drei bei schwierigeren Fragen abschneiden.

<!-- /count -->

## Welche Belege fehlten

Die Tabelle zeigt jeden Belegsatz, der in mindestens einer Rangfolge nicht unter den ersten 5 war. Fett sind die Ränge hinter 5.
[Alle 79 Fragen mit dem Rang jedes Belegsatzes](questions.md) stehen auf einer eigenen Seite.

<!-- count: missing -->

| Nr. | Frage | Belegsatz im Wortlaut | Rang K | Rang H | Rang R |
| --- | --- | --- | ---: | ---: | ---: |
| q20 | Eine Praxis will Procalcitonin selbst messen. Bezahlt das die Krankenkasse? | S17: Da die Kriterien Wirksamkeit, Zweckmässigkeit und Wirtschaftlichkeit derzeit nicht erfüllt sind, wird der Antrag auf Verrechnung der Procalcitonin-Messung im Praxislaboratorium zulasten der OKP abgelehnt. | **7** | 3 | 2 |
| q28 | Welches Dokument gilt neu für die Hochdurchsatz-Sequenzierung, und warum musste es überarbeitet werden? | S8: In der AL wird die Referenzierung in den entsprechenden Positionen1 angepasst. | **24** | **13** | 2 |
| q40 | Wir aktualisieren die Arbeitsanweisung für die Bestimmung des RH- und KEL1-Phänotyps. Seit wann gilt die neue Fassung der Empfehlungen und ab wann verweist die Analysenliste darauf? | S3: Diese Änderungen treten per 1. Juli 2026 in Kraft. | **27** | **23** | **23** |
| n03 | Welche Analysen zur Abklärung eines Neuroblastoms wurden angepasst, und ändert sich ihr Preis? | S1: - Neue Positionen 1563.00 «freie Metanephrine» und 1564.00 «Metanephrine gesamt», - Anpassung der Positionen 1011.00 «5-Hydroxyindolacetat (HIA), 1424.00 «Homovanillinsäure (HVA)», 1489.00 «Katecholamine» und 1742.00 «Vanillinmandelsäure (VMA)» an den aktuellen Stand der Wissenschaft und der Labortechnik. - Streichung der Position 1562.00 «Metanephrin plus Normetanephrin, frei und konjugiert». | **8** | 2 | 2 |
| n03 | Welche Analysen zur Abklärung eines Neuroblastoms wurden angepasst, und ändert sich ihr Preis? | S6: Die Positionen 1011.00, 1424.00, 1489.00 und 1742.00 für die Diagnose von Neuroblastomen werden parallel dazu ohne Tarifänderung aktualisiert. | **15** | **6** | 1 |
| n10 | Was hat sich bei den Tests auf das Magenbakterium in der Analysenliste geändert? | S1: 13C-Harnstoff» Die Version des Epidemiengesetzes, auf die sich diese Positionen beziehen, wurde aktualisiert. | **7** | 3 | **13** |
| n25 | Wie stand «eine Vergiftung» früher in der italienischen Analysenliste, und wie heisst es jetzt? | S1: italienischen Version In der italienischen Fassung der Position 1690.00 ist der Teil «una avvelenamento» orthographisch nicht korrekt. | **6** | 3 | 1 |
| n25 | Wie stand «eine Vergiftung» früher in der italienischen Analysenliste, und wie heisst es jetzt? | S2: Er wird durch «un avvelenamento» ersetzt. | **6** | 3 | 1 |
| n33 | Wir finden eine Genvariante, deren Bedeutung unklar ist. Macht das neue Referenzdokument dazu genauere Vorgaben? | S7: Auch der Umgang mit Varianten von unklarer klinischer Bedeutung und die Anforderungen an Datenspeicherung, -löschung und -schutz wurden präzisiert und an geltende Datenschutzgesetze angepasst. | **10** | 2 | 2 |
| n34 | Warum wurde gerade der Tarif für das TSH gekürzt? | S7: Die folgenden umsatzstärksten Analysepositionen sind von der Kürzung betroffen: Bezeichnung Pos.-Nr. Kürzung um (in %) Vitamin D 1006.00 20 Holotranscobalamin (Holo TC) 1727.10 20 Vitamin B12 bzw. Cobalamin 1749.00 20 C-reaktives Protein (CRP) 1245.00 10 Ferritin 1314.00 10 Hämatogramm V: Erythrozyten, Hämoglobin, Hämatokrit, Indices, Leukozyten, 5 oder mehr Leukozyten-Subpopulationen und flowzytometrische Differenzierung der Leukozyten und Thrombozyten 1374.00 10 Spezifisches IgE oder IgG, Einzelallergene oder Allergenmischungen ohne Unterscheidung einzelner spezifischer IgE/IgG 1446.10 10 Thyreotropin (TSH) 1718.10 10 Urin, nativ oder konserviert inkl. Keimzählung 3333.00 10 Chlamydia trachomatis, 1 Keim oder 1. Keim 3396.00 10 Die Gründe für die Tarifsenkungen sind folgende: | **8** | 3 | 2 |
| n34 | Warum wurde gerade der Tarif für das TSH gekürzt? | S11: Die Skaleneffekte, welche sich durch diese Mengenausweitung bei den Laboranalysen ergeben, werden möglichst verursachergerecht bei den umsatzstärksten automatisierten Analysen abgebildet. | **8** | 3 | 2 |
| n34 | Warum wurde gerade der Tarif für das TSH gekürzt? | S12: Nebst den Skaleneffekten profitieren diese Analysen am stärksten von der fortgeschrittenen Automatisation und der zunehmenden Zentralisierung der Laborlandschaft. | **8** | 3 | 2 |

<!-- /count -->

Vier Dinge fallen auf:

- **Ein Satz allein auf einer neuen Seite (q40).** Der Seitenumbruch trennt das Datum vom Rest des Abschnitts. Die Passage besteht nur aus diesem einen Satz, und keine Rangfolge bringt sie nach
  vorn. Dieselben Worte stehen in zwei anderen Abschnitten und meinen dort eine andere Änderung, darum zählen sie nicht.
- **Ein Satz, der allein wenig sagt (q28).** Er hält nur fest, dass die Analysenliste neu auf das Dokument verweist, und teilt mit der Frage kaum ein Wort. Der Reranker findet ihn, H nicht. Die
  «1» in seinem Wortlaut ist das Zeichen einer Fussnote.
- **Andere Wörter als im Kommentar.** Die Fragen sagen «Magenbakterium» (n10), «Genvariante» (n33) oder «Vergiftung» (n25), der Kommentar «Helicobacter pylori», «Varianten» oder «avvelenamento». Dort
  fällt die Stichwortsuche hinter H zurück. Das ist eine Lesart dieser Fälle, keine eigene Messung.
- **Der Reranker kann auch schaden (n10).** Er schiebt die richtige Passage hinter die ersten 10, bei H steht sie unter den ersten 5.

## Drei Fragen, die der Kommentar nicht ganz beantwortet

Diese drei gehen in keine Zahl ein, auch nicht in den Test.

<!-- count: three -->

| Nr. | Frage | Belegsatz im Wortlaut | Rang K | Rang H | Rang R |
| --- | --- | --- | ---: | ---: | ---: |
| n02 | Von einer Patientin mit Verdacht auf Demenz gibt es schon ein PET des Gehirns. Was bringt die Untersuchung des Nervenwassers zusätzlich? | S5: Da die Aussagen von Liquormarkern und FDG-PET teilweise überlappend und teilweise ergänzend sind, ist ein schrittweises Vorgehen vorgesehen. | 1 | 1 | 1 |
| n09 | Was müssen wir beim Nachweis des Diphtheriegifts in unserem Laborkatalog anpassen? | S1: Die Bezeichnung der Position wird angepasst. | 12 | 7 | 1 |
| n09 | Was müssen wir beim Nachweis des Diphtheriegifts in unserem Laborkatalog anpassen? | S2: Ebenso die Rubrik «Resultat», wo der Begriff «positiv» durch «qualitativ» ersetzt wird. | 12 | 7 | 1 |
| n29 | Wir haben Facharzttitel und Links aus der Analysenliste in unseren Katalog übernommen. Müssen wir sie für Januar 2026 prüfen? | S5: Weitere redaktionelle Änderungen werden vorgenommen, darunter eine Vereinheitlichung der Facharzttitel, die Angleichung von Rechtszitaten, die Aktualisierung von Krankheitsbezeichnungen, die Aktualisierung und Vereinheitlichung der Links zu Referenzdokumenten, die Vereinheitlichung des Inhaltsverzeichnisses sowie Korrekturen an Rechtschreibung, Grammatik und Formatierung. | 1 | 1 | 1 |
| n29 | Wir haben Facharzttitel und Links aus der Analysenliste in unseren Katalog übernommen. Müssen wir sie für Januar 2026 prüfen? | S6: Diese Änderungen treten per 1. Januar 2026 in Kraft. | 1 | 1 | 1 |

<!-- /count -->

- **n02:** Alle drei Rangfolgen setzen den markierten Satz an die erste Stelle. Es fehlt kein Beleg, es fehlt Inhalt. Erhan schrieb: «Der Text nennt nur eine teilweise Ergänzung beim FDG-PET.
  Welche zusätzliche Information die Liquoruntersuchung liefert, bleibt offen.»
- **n09:** Die Frage sagt «Diphtheriegift», der Kommentar «Diphtherie-Toxin». Der Reranker setzt den Abschnitt an die erste Stelle. Bei H fehlen beide Sätze auf den ersten 5, sind aber unter den ersten
  10. Bei K fehlen beide auch dort. Und selbst mit dem Abschnitt bleibt eine Lücke. Erhan schrieb: «Für die Umsetzung im Laborkatalog fehlt der eindeutige neue Wortlaut der Bezeichnung. Nur bei «Resultat» steht der
  genaue Wechsel von «positiv» zu «qualitativ».»
- **n29:** Alle drei finden beide Sätze sofort. Erhan schrieb: «Facharzttitel und Links ändern sich per 1. Januar 2026. Ein Abgleich des eigenen Katalogs ist sinnvoll. Eine Prüfpflicht für das
  Labor nennt der Abschnitt nicht.»

Über erfundene Antworten sagt das nichts. Die Messung endet beim gefundenen Text, eine Antwort hat niemand geschrieben.

## Die Regel vom 2. Dezember für den Reranker

Seit dem 2. Dezember 2026 wartete eine ältere Regel auf einen grösseren Fragensatz: Der Reranker wird übernommen, wenn der mittlere Recall@5 um mindestens 0.05 steigt und die zeitliche
Fehlerrate nicht ([Seite vom 3. Dezember](../2026-12-03-z1-passage-index.md)). Recall@5 ist der Anteil der Belegsätze einer Frage, die auf den ersten 5 stehen.

<!-- count: december -->

| Mittlerer Recall@5 | H, heutige Suche | R, mit Reranker |
| --- | ---: | ---: |
| **alle 76 Fragen** | 0.985 | 0.982 |
| Satz A | 0.983 | 0.992 |
| Satz B | 0.986 | 0.972 |

Verlangt ist ein Gewinn von mindestens 0.05. Gemessen sind −0.002. **Die Regel ist nicht erfüllt, der Reranker wird nicht übernommen.** Die zweite Hälfte der Regel hält durch die Bauart: Gesucht wird nur in der Ausgabe der Frage, darum kann keine Passage einer anderen Ausgabe auftauchen (0 von 380 bei H, 0 von 380 bei R). Beide Regeln kommen zum gleichen Schluss.

<!-- /count -->

## Nachschlagen gegen die heutige Suche, Satz A

Nennt eine Frage eine Position, geht es auch ohne Suche: Man schlägt alle Abschnitte auf, die diese Nummer oder ihre Bezeichnung nennen (N). Nennt sie kein Abschnitt, bleibt der ganze Kommentar.
Das ist ein eigener Vergleich mit eigenem Test, festgelegt am 24. Dezember.

<!-- count: lookup -->

Das Nachschlagen fand bei 40 von 40 Fragen alle Belege, die heutige Suche mit zehn Treffern bei 38. Nach Abschnitten: 2 gewonnen, 0 verloren, 27 gleich, p = 0.5. Die Differenz ist +2 Fragen, das 95-%-Intervall reicht von 0 bis +5. **Weniger als sechs Abschnitte unterscheiden sich, darum entscheidet dieser Satz den Vergleich nicht.**

| Weg, Satz A | vollständig von 40 | von 28 | von 12 | Belegsätze von 70 | Wörter, Median | Wörter, grösster Wert | Anteil markierter Sätze | nicht markierte ganze Sätze |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| S5: heutige Suche, erste 5 | 38 | 27 | 11 | 68 | 506 | 604 | 9.1 % | 736 |
| S10: heutige Suche, erste 10 | 38 | 27 | 11 | 68 | 922 | 1067 | 4.9 % | 1469 |
| R5: mit Reranker, erste 5 | 39 | 28 | 11 | 69 | 456.5 | 574 | 10.0 % | 651 |
| N: Position nachschlagen | 40 | 28 | 12 | 70 | 283 | 1323 | 11.7 % | 557 |
| G: ganzer Kommentar | 40 | 28 | 12 | 70 | 1323 | 2631 | 3.0 % | 2476 |

Von den Wegen, die mindestens 38 der 40 Fragen vollständig bedienen, braucht das Nachschlagen am wenigsten Text: im Median 283 Wörter. Nach der Regel vom 24. Dezember ist es damit der empfohlene Weg, einer Antwort ihren Text zu geben. Das ist ein Befund, das Produkt ändert sich hier nicht.

<!-- /count -->

«Nicht markiert» heisst: für diese eine Frage nicht nötig. Falsch sind diese Sätze nicht. Dass das Nachschlagen gut abschneidet, liegt auch an den Fragen, denn jede stammt aus einem Abschnitt
über ihre eigene Position. Die zwei Fragen, bei denen S10 eine Lücke hat, sind q28 und q40, siehe [oben](#welche-belege-fehlten).

<!-- count: lookup-groups -->

| Eigens gezählt | Fragen | Anzahl | S5 | S10 | R5 | N |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| Fragen zu abgelehnten Anträgen | q15, q16, q20, q27, q34, q35 | 6 | 6 | 6 | 6 | 6 |
| Position nur mit ihrer Bezeichnung genannt | q15, q34 | 2 | 2 | 2 | 2 | 2 |
| Position für die Regel gar nicht genannt | q02, q08 | 2 | 2 | 2 | 2 | 2 |

Ohne Nummer und Bezeichnung, nur mit der Frage selbst, findet die heutige Suche auf den ersten 5 38 und auf den ersten 10 38 von 40 Fragen vollständig.

<!-- /count -->

Ferritin (q15, q34) nennt der Kommentar nur beim Namen. Bei q02 druckt er «1776» statt 1776.00, und die Bezeichnung ist ein Zeichen zu lang für die Regel. Bei q08 steht nur der Bereich
«1901.00 - 1901.40». In diesen zwei Fällen reicht das Nachschlagen den ganzen Kommentar weiter.

### Eine Nummer, mehrere Abschnitte

Zwei Positionen kommen im selben Kommentar mehrfach vor, einmal mit einer Änderung und einmal mit einem abgelehnten Antrag. Hier genügt die richtige Nummer nicht.

<!-- count: five-cases -->

| Nr. | Position | Beleg in | Rang H / R | S5, Passagen | S10, Passagen | R5, Passagen | N, Sätze |
| --- | --- | --- | --- | --- | --- | --- | --- |
| q13 | 1368.00 | 2.1 | S9: 4 / 4 | 2.1 (2), 2.2 (2), 3.2 (1) | 2.1 (2), 2.2 (2), 3.1 (3), 3.2 (2), 4.1 (1) | 2.1 (2), 2.2 (2), 3.2 (1) | 2.1 (9), 2.2 (8), 3.2 (6) |
| q16 | 1368.00 | 3.2 | S5: 4 / 1; S6: 4 / 1 | 2.1 (2), 2.2 (1), 3.2 (2) | 2.1 (2), 2.2 (2), 2.3 (1), 3.1 (3), 3.2 (2) | 2.1 (1), 2.2 (2), 3.2 (2) | 2.1 (9), 2.2 (8), 3.2 (6) |
| q19 | 1619.00 | 2.2 | S3: 1 / 1 | 2.1 (1), 2.2 (1), 3.1 (3) | 1 (1), 2.1 (3), 2.2 (1), 3.1 (3), 4.1 (1), 4.2 (1) | 2.2 (1), 3.1 (3), 4.2 (1) | 2.2 (4), 3.1 (19) |
| q20 | 1619.00 | 3.1 | S17: 3 / 2 | 2.1 (1), 2.2 (1), 3.1 (3) | 1 (1), 2.1 (3), 2.2 (1), 3.1 (3), 4.1 (1), 4.2 (1) | 1 (1), 2.2 (1), 3.1 (3) | 2.2 (4), 3.1 (19) |
| q35 | 1619.00 | 3.1 | S10: 3 / 1; S11: 3 / 1 | 2.1 (1), 2.2 (1), 3.1 (3) | 1 (1), 2.1 (3), 2.2 (1), 3.1 (3), 4.1 (1), 4.2 (1) | 2.1 (1), 2.2 (1), 3.1 (3) | 2.2 (4), 3.1 (19) |

In Klammern steht, wie viele Passagen oder Sätze eines Abschnitts mitkamen. Sonst findet das Nachschlagen auf Satz A die Position nur noch bei einer Frage in mehreren Abschnitten: q40 (Abschnitte 2.2 und 4.1).

<!-- /count -->

- **q13, ist das Screening auf schwere Immundefekte noch befristet?** Nein, das steht in 2.1. Mit derselben Nummer kommen 2.2 (neu auch Spinale Muskelatrophie) und 3.2 (abgelehnter Antrag zum
  Tarif) mit. Wer nur auf die Nummer achtet, kann das «abgelehnt» aus 3.2 für die Antwort halten. Es betrifft nur den Tarif.
- **q16, wie wurde über den Tarifantrag entschieden?** Der Entscheid und sein Grund stehen in 3.2. Wer bei 2.1 und 2.2 aufhört, liest zwei Zusagen zur selben Position und erfährt nicht, dass ein
  Antrag abgelehnt wurde.
- **q19, was heisst «sensitive Methode»?** Die Präzisierung steht in 2.2. Aus 3.1 kommt viel Text zum abgelehnten Antrag der Praxislabors mit. Wer beides mischt, hält die Präzisierung der Methode
  für abgelehnt.
- **q20, bezahlt die Kasse Procalcitonin in der Praxis?** Nein, das steht in 3.1. Der Abschnitt 2.2 trägt die Nummer im Titel und sagt davon nichts. Wer nur ihn liest, übersieht die Ablehnung.
- **q35, unter welcher Position rechnet das Auftragslabor ab?** Die Antwort steht ausgerechnet unter «Abgelehnte Anträge» in 3.1, mit Nummer und Taxpunkten. Wer den Abschnitt wegen seines Titels
  übergeht, verpasst sie. Wer nur «abgelehnt» liest, glaubt, die Analyse werde gar nicht bezahlt.

Alle Wege fanden bei diesen fünf Fragen den Beleg. Alle reichten aber auch den anderen Abschnitt weiter. Das Auseinanderhalten bleibt dem, der liest.

<!-- count: set-b -->

Auf Satz B lässt sich das Nachschlagen nur beschreiben. 26 der 36 Fragen nennen keine Position, dort gibt es den ganzen Kommentar zurück. Bei den 10 anderen lagen die Belege in 10 Fällen in den nachgeschlagenen Abschnitten.

<!-- /count -->

## Gegenprobe mit den Passagen des Produkts

Gemessen sind die Passagen des Messindex, auf denen auch die Regeltexte beruhen. Das Produkt schneidet drei der sechs Ausgaben etwas anders, weil es jede Fussnote zu einer eigenen Passage macht.
Darum liefen alle drei Rangfolgen auch auf seinen Passagen. Diese Gegenprobe stand vor dem Lauf im Plan, gehört aber nicht zu den Regeltexten und entscheidet nichts.

<!-- count: product -->

| Vollständig von 76 | K, erste 5 | H, erste 5 | R, erste 5 | K, erste 10 | H, erste 10 | R, erste 10 | Abschnitte K gegen H | Abschnitte R gegen H |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| gemessene Passagen | 68 | 73 | 74 | 73 | 74 | 74 | 0 zu 5 | 2 zu 1 |
| Passagen des Produkts | 68 | 73 | 74 | 73 | 74 | 74 | 0 zu 5 | 2 zu 1 |

<!-- /count -->

Einzelne Ränge verschieben sich, die Zahl der vollständigen Fragen bleibt in jeder Spalte gleich, der Entscheid auch.

## Nebenbei gemessen

<!-- count: aside -->

- **Wortüberschneidung:** Von den verschiedenen Wörtern einer Frage stehen im Mittel 29.5 % (Satz A) und 28.0 % (Satz B) auch in ihren Belegsätzen, ab fünf Buchstaben 20.6 % und 19.6 %. Von solchen Überschneidungen lebt die Stichwortsuche.
- **Zeit je Suche** auf diesem Mac über die 76 Fragen, Median und grösster Wert: K 0.028 und 0.067 s, H 0.028 und 0.066 s, R 1.127 und 2.396 s. Der Index berechnet auch für K den Vektor der Frage, eine reine Stichwortsuche wäre also schneller.

<!-- /count -->

## Unabhängige Prüfung

Ein zweites Modell, `gpt-6.3-astra` von OpenAI auf der Stufe «ultra», hat die ganze Änderung nur lesend geprüft (Stand `ee9d8964`). Es zählte den Vergleich selbst nach und kam auf dieselben Fragen,
Abschnitte, Intervalle und denselben Entscheid. Es fand drei Fehler, keiner berührt den Entscheid:

- Die Zeiten enthielten auch n02, n09 und n29, die in keine gemeinsame Zahl gehören. Jetzt zählen nur die 76 Fragen.
- «Wörter ab fünf Buchstaben» zählte auch Positionsnummern. Jetzt zählen nur Wörter aus Buchstaben.
- Das Skript, das die Zahlen in die Seite setzt, rechnete einige Werte selbst. Jetzt zählt sie `count.py`, und was erst nach dem Lauf gerechnet wurde, steht getrennt in
  [afterwards.json](afterwards.json).

Die ersten zwei waren Fehler des Zählskripts. Der Plan verlangt dafür einen eigenen Commit
([60b6eaa8](https://github.com/erhanuenlue/tarifhub/commit/60b6eaa811acf7b60459e0f4cf2981f4b0914019)) und den ganzen Lauf noch einmal. Diese Seite zeigt den zweiten Lauf.

<!-- count: runs -->

Auch das wurde erst nach dem Lauf verglichen und entscheidet nichts: Beide Läufe stellten dieselben 382 Suchen. Bei 382 von 382 ist die Reihenfolge gleich, bei 382 von 382 sind es auch die Punkte. Der erste Lauf liegt als [rankings-first-run.json](rankings-first-run.json) daneben.

<!-- /count -->

Was die Nachprüfung der Korrekturen ergab, steht im Pull Request.

*Nachtrag vom 26. Dezember 2026:* Dasselbe Modell auf derselben Stufe prüfte am Stand `a79d9116` nur die Korrekturen. Zwei der drei hielten, und alle 382 Suchen beider Läufe stimmten in Reihenfolge und
Punkten überein. Am Skript der Seite blieben zwei Punkte offen, ohne eine falsche Zahl: Die Spalte «Anzahl» zählte es selbst, und beim Vergleich der zwei Läufe fehlte der Hinweis, dass er nachträglich ist.
Beides ist mit diesem Nachtrag behoben, je mit einem Test.

## Grenzen

- **Die Fragen sind für H leicht.** Eine Rangfolge, die erst bei schweren Fragen besser ist, fällt hier nicht auf. Kleine Unterschiede kann der Fragensatz ohnehin nicht zeigen: 39 Abschnitte sind
  alles, was die offenen Ausgaben hergeben, und das reicht für Unterschiede von etwa 20 Prozentpunkten. Für einen solchen Gewinn liess H hier keinen Platz.
- **Alle Fragen begannen als Text eines Modells.** Claude entwarf die 28 und die 39 Fragen und schlug auch das Nachschlagen vor.
- **Ein Bewerter.** Erhan hat alle Belege allein markiert, und er baut das System. Ein anderer Satz mit demselben Inhalt zählt als Fehlen.
- **Das Nachschlagen ist begünstigt.** Jede Frage aus Satz A stammt aus einem Abschnitt über ihre eigene Position. Über Fragen, deren Antwort anderswo steht, sagt der Vergleich nichts.
- **Die Abschnitte sind nicht ganz unabhängig.** Mehrere behandeln dieselbe Position in verschiedenen Ausgaben und gleichen sich, und Abschnitte eines Kommentars gehören zusammen.
- **Gemessen ist nur das Finden,** nicht die geschriebene Antwort.
- **Gemessen sind die Passagen des Messindex,** nicht die des Produkts. Für 34 der 76 Fragen, zu Juli 2025, Januar 2026 und Juli 2026, schneidet das Produkt etwas anders. Die Gegenprobe auf
  seinen Passagen fand dieselben Fragen vollständig. Sie gehört nicht zu den Regeln und entscheidet nichts.
- **Nur offene Ausgaben.** Mit den geschützten Fragen des Projekts ist nichts verglichen.
- **Juli 2023 ist gröber zerlegt.** Der Kommentar druckt die Nummern 2.1 bis 2.3 in einer Form, die das Programm nicht liest. Alle Passagen des Kapitels 2 sind darum unter «2» abgelegt, und zwei der
  acht Passagen enthalten das Ende eines Unterabschnitts und den Anfang des nächsten. Beispiel ist `2023-07-01/p3/s2/3`: Der erste Satz setzt die neuen Positionen zur Bakterien-DNA in Kraft, danach
  beginnt 2.2 zur HLA-Typisierung. Text geht keiner verloren. In der zweiten dieser Passagen (`2023-07-01/p4/s2/2`) liegen Belegsätze von q11, q32 und n13. Sie stehen dort ganz und zählen normal. Der
  zweite Nachtrag nennt auch q31, mit `pdftotext` 26.02.0 liegen diese Sätze aber in anderen Passagen. Die anderen fünf Ausgaben haben keine solche Passage, auch Januar und Juli 2026 nicht, die das
  Produkt live vergleicht. Bekannt ist das seit der [Bestandsaufnahme vom 23. November](../2026-11-23-phase4-older-commentaries-inventory.md).
- **n32:** Auf dem Bogen war ein zitierter Titel an seinem Punkt abgeschnitten. Die Passage enthält ihn ganz, laut dem zweiten Nachtrag auch die Antwort des Produkts.
- **Eine Zahl im Regeltext hängt am Werkzeug.** Der Nachtrag zählte mit `pdftotext` 24.02.0 zehn Fragen, deren Belege in zwei Passagen liegen. Hier sind es mit 26.02.0 elf: q01, q03, q06, q17, q28,
  q40, n03, n14, n21, n34 und n35. Gemessen ist mit 26.02.0.

## Nachrechnen und wiederholen

Diese Befehle brauchen kein Modell und keine BAG-Dateien, nur Python ab 3.10. Die ersten zwei sind Tests: das Zählen an erfundenen Ranglisten, und dass die Seite nur wiedergibt, was gezählt ist. Der
dritte rechnet alle [Zählwerte](results.json) neu, der vierte die [nachträglichen](afterwards.json). Der letzte vergleicht diese Seite, die [Fragenseite](questions.md) und die Prüfsummen damit.

```bash
python3 docs/evidence/2026-12-25-search-questions/scripts/test_count.py
python3 docs/evidence/2026-12-25-search-questions/scripts/test_page.py
python3 docs/evidence/2026-12-25-search-questions/scripts/count.py
python3 docs/evidence/2026-12-25-search-questions/scripts/afterwards.py
python3 docs/evidence/2026-12-25-search-questions/scripts/page.py
```

Den Messlauf wiederholt `scripts/analyst python docs/evidence/2026-12-25-search-questions/scripts/rank.py run`. Er braucht die sechs Kommentare unter `data/raw/`, beide Modelle im lokalen Speicher und
einen sauberen Arbeitsbaum ohne `rankings.json`. Kosten fallen keine an. Gelaufen ist er am 25. Dezember 2026 auf einem Mac mit Apple M1 Pro, mit transformers 5.25.1, sentence-transformers 5.6.1 und
torch 2.12.0. Ein anderer Rechner kann bei fast gleichen Punkten anders runden.

| Datei | Inhalt |
|---|---|
| [plan.md](plan.md) | Regeln und Lesarten, vor der ersten Suche festgelegt |
| [set-a.json](set-a.json), [set-b.json](set-b.json) | die eingefrorenen Fragen mit Erhans Belegsätzen |
| [export-a.json](export-a.json), [export-b.json](export-b.json), [message-a.md](message-a.md), [message-b.md](message-b.md) | was Erhan exportierte und schrieb, unverändert |
| [dev-check.json](dev-check.json) | die sechs Entwicklungsfälle vom 23. Dezember, vor dem Öffnen der Fragen wiederholt |
| [texts.json](texts.json), [checks.json](checks.json) | Passagen und Abschnitte der sechs Kommentare, und die Kontrollen ohne Suche |
| [rankings.json](rankings.json) | jede Rangliste des gültigen Laufs mit Punkten, Zeiten, Versionen und Prüfsummen |
| [rankings-first-run.json](rankings-first-run.json) | der erste Lauf, vor der Korrektur des Zählskripts |
| [results.json](results.json), [questions.md](questions.md) | alle Zählwerte, und jede Frage mit ihren Rängen |
| [afterwards.json](afterwards.json) | was erst nach dem ersten Lauf gerechnet wurde |
| `scripts/` | `rank.py` misst, `count.py` und `afterwards.py` zählen, `page.py` setzt die Zahlen ein, `test_count.py` und `test_page.py` prüfen |
