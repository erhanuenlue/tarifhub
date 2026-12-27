# Fragenliste für die Diskussion

62 Fragen mit kurzen Antworten, je 20 bis 30 Sekunden gesprochen. Deck die Antwort ab und antworte selbst. Unter jeder Antwort steht die Quelle, die genaue Zeile dazu steht in `belege.json` unter derselben Nummer.

**Produktseite** heisst: Code baut die Antwort. **Vergleichsseite** heisst: Ein Modell schreibt sie, andere Modelle prüfen sie.

# Worum es geht

## F1 · Für wen ist TarifHub gedacht?

Für jemanden, der Tarifkataloge pflegt, etwa in einem Labor, einem Spital oder bei einer Versicherung. So steht es schon in meinem ersten Zwischenbericht. Diese Person will bei jeder neuen Fassung wissen, was sich geändert hat, ab wann und warum. TarifHub ist ein Prototyp und kein System für die echte Abrechnung.

Quelle: [README.md](../README.md); Zwischenbericht 1, Abschnitt 2 (nicht im Repository)

## F2 · Was ist ein Taxpunkt wert?

Einen Franken. Das steht in der Analysenliste selbst, Ziffer 3, und gilt für alle Positionen der Liste. Verrechnet das Labor im Beispiel der Demo beide Positionen je einmal, sind es vorher 59.4 plus 21.6 und nachher 64.4 plus 16.6 Taxpunkte, berechnet beide Male 81 Franken.

Quelle: Analysenliste vom 1. Juli 2026, Seite 5 (amtliches PDF, festgehalten in [data/manifests/bag-al.json](../data/manifests/bag-al.json)); [Das Ergebnis zuerst](../docs/evidence/2026-12-23-reader-first.md)

## F3 · Was passiert bei einer anderen Position?

Die Seite beantwortet jede der 174 Positionen, die sich zwischen den beiden Fassungen von 2026 geändert haben. Bei 164 zeigt sie einen Grund des BAG, bei 9 nur eine Beschreibung, und bei 1762.00 sagt sie, dass der Kommentar die Position nicht nennt. Tippe ich eine andere Nummer ein, schlägt Code sie in den vier Dateien des BAG nach. 1105 Positionen sind nachweislich unverändert, das steht dort mit dem Tarif und vier Fundstellen. Eine Nummer, die es nicht gibt, wird auch so genannt. Eine frei getippte Frage nimmt die Seite nicht an. So sieht man auch, wo die Belege aufhören.

Quelle: [Alle geänderten Positionen](../docs/evidence/2026-12-24-all-changed-positions.md), [Nachschlagen einer Position](../docs/evidence/2026-12-25-position-lookup.md)

## F4 · Seit dem 1. Januar gilt eine neue Liste. Warum zeigt ihr Juli 2026?

Das BAG hat die endgültige Liste am 23. Dezember veröffentlicht. Ich hatte 2027 vorher als Prüfmaterial reserviert und darum gesperrt. Die Demo vergleicht zwei Fassungen von 2026 und sagt das auch. 2027 ist der nächste Schritt: importieren, vergleichen, Sätze freigeben. Ohne diese Prüfung zeige ich nichts.

Quelle: [ADR-036](../docs/adr/036-evaluation-data-and-judges.md), Nachtrag vom 23. Dezember 2026

## F5 · Ändert die neue Liste eure Evaluation?

Nein. Die 20 Fragen stammen aus Kommentaren von 2022 bis 2025 und waren am 8. Dezember eingefroren. Von 2027 habe ich nur gezählt, ob es neue Testfamilien gäbe, und zwar in der Vorpublikation: keine. Die endgültige Fassung habe ich nicht nachgezählt.

Quelle: [ADR-036](../docs/adr/036-evaluation-data-and-judges.md), Nachtrag vom 23. Dezember 2026

## F6 · Was ist übernommen, und was ist neu?

Übernommen ist die Plattform, Commit 530f850 vom 3. Juli 2026: der Import, die eingefrorenen Datensätze, die Lese-API, die semantische Suche über Tarifdaten und der MCP-Server. Neu ist der Change Analyst: der Vergleich zweier Fassungen, die Suche in den Kommentaren, die Antwort aus Belegen, der Agent und die ganze Auswertung. Die Grenze lässt sich mit einem Git-Befehl nachprüfen, er steht auf Folie A6.

Quelle: [ABGRENZUNG.md](../ABGRENZUNG.md), [README.md](../README.md)

## F7 · Spart TarifHub Zeit?

Gemessen habe ich es nur an mir selbst: zwölf Aufgaben, sechs von Hand mit den Dateien des BAG und sechs mit TarifHub, immer zwei von derselben Art. In fünf von sechs Paaren brauchte ich mit TarifHub weniger Zeit, einmal allerdings nur gut eine Sekunde, und in einem Paar war es umgekehrt. Richtig waren alle zwölf Antworten. Einen ersten Durchgang habe ich nach Ansicht der Zeiten verworfen, weil das Tempo nicht dem Alltag entsprach, die Zahlen stammen aus einem neuen mit neuen Aufgaben. Ich habe das Werkzeug gebaut und kenne die Dateien. Dass es allgemein schneller geht, belegt das nicht.

Quelle: [Zeit für zwölf Aufgaben](../docs/evidence/2026-12-26-lookup-time.md)

# Wie die Antwort entsteht

## F8 · Warum schreibt bei Ihnen kein Modell mehr die Antwort?

Zuerst schrieb eines. Am 19. Dezember habe ich 71 Aussagen beurteilt, die alle Prüfungen bestanden hatten, aus sechs Auswahlen von Positionen. 35 davon waren nicht voll belegt. Seither setzt Code die Antwort aus amtlichen Werten und aus Sätzen des BAG zusammen, die ich freigegeben habe. Den früheren Weg zeige ich auf der Vergleichsseite.

Wenn jemand fragt, was fehlte: Bei 33 der 35 fehlte der Bezug zur gefragten Position oder blieb unklar.

Quelle: [Bewertungen, Eintrag 14](../docs/evidence/human-ratings.md), [ADR-037](../docs/adr/037-evidence-answer.md)

## F9 · Wo ist die KI, wenn die Produktseite ihre Sätze ohne Modell schreibt?

An fünf Stellen. Beim Weg «Agent» entscheidet ein Sprachmodell, ob und wonach im Kommentar nachgesucht wird. Auf Wunsch ordnet es die Kommentarsätze («Modell ordnet»). Für die Vergleichsseite ordnet das lokale Modell beim Import Sätze des Kommentars den Änderungen zu. Dort schreibt ein Modell die ganze Antwort, und andere Modelle prüfen sie. Dazu kommt die Suche selbst, die mit einem Einbettungsmodell nach Bedeutung sucht. Den Standardtext baut Code, weil von 71 Aussagen aus sechs Auswahlen, die ein Modell schrieb und die Freigabe durchliess, 35 nicht voll belegt waren.

Quelle: [ADR-037](../docs/adr/037-evidence-answer.md), [README.md](../README.md), Tabelle der Modelle

## F10 · Wie verhindert ihr falsche Tarifwerte?

Kein Modell berechnet oder ändert einen Tarifwert. Die Werte kommen aus den amtlichen Dateien und werden eingefroren: Jeder Datensatz hat eine Version und eine Prüfsumme, eine Änderung ergibt eine neue Version. Ein Test bricht ab, wenn auf dem Weg der Werte auch nur eine Bibliothek für Sprachmodelle eingebunden wird. Und jeder Wert auf der Seite öffnet seine amtliche Stelle.

Quelle: [README.md](../README.md), Abschnitte «What TarifHub does» und «Architecture»

## F11 · Stimmen die Antworten zu allen 174 Positionen?

Mit den amtlichen Dateien und mit meinen Freigaben stimmen sie überein, 174 von 174. Das hat ein eigenes Programm geprüft, das die Dateien des BAG selbst liest und keinen Code mit der Antwort teilt. Nicht für jede Antwort beurteilt ist, ob sie vollständig und brauchbar ist. Ich habe Sätze und Formen für Gruppen von Positionen freigegeben und nicht jede Antwort einzeln beurteilt. In einer Stichprobe vom 25. Dezember waren in der ersten Runde 19 von 20 korrekt, 16 vollständig und 14 brauchbar. Was ich beanstandete, ist korrigiert. Die Auswahl war bewusst, über alle 174 sagt sie nichts.

Wenn jemand fragt, wer das Programm schrieb: Es kam mit demselben Pull Request wie die Antwort. Geprüft ist es mit 73 absichtlich verdorbenen Antworten, es bemerkte alle, und Codex hat die Änderung geprüft.

Quelle: [Zweite Runde](../docs/evidence/2026-12-25-second-round-fixes.md), [Antworten des Produkts](../docs/evidence/2026-12-26-product-answers/README.md)

## F12 · Würde die Suche allein die richtigen Sätze finden?

Nicht alle, und darum hängt die Antwort nicht an ihr: Die freigegebenen Sätze setzt Code ein, in keiner Antwort fehlt einer. Gezählt habe ich es trotzdem. Die 174 Antworten zeigen 59 verschiedene Sätze, zusammen 1117-mal. 521-mal lag der Satz unter den ersten zehn Treffern, 596-mal nicht. 528 davon sind vier Sätze aus derselben Passage, die bei allen 132 genetischen Positionen gleich stehen. Das gilt für die einfache Suche. Den Agenten habe ich an diesen Positionen nicht gemessen.

Quelle: [Ergebnisse der zweiten Runde](../docs/evidence/2026-12-25-second-round-fixes/results.json)

## F13 · Wer hat die Sätze am Anfang der Antworten geschrieben?

Beim Beantworten schreibt kein Modell. Die Wortlaute stehen fest im Code. Ich habe sie auf einem Bogen freigegeben, einen Teil selbst formuliert, und zwei Vorschläge habe ich abgelehnt und durch eigene Worte ersetzt. Code setzt nur die amtlichen Werte ein. Passt eine Änderung nicht genau auf eine Form, steht dort nur, dass sich der Text ändert.

Wenn jemand fragt, woher die Vorschläge kamen: Sie kamen mit dem Code, vom Programmierwerkzeug, das im README deklariert ist.

Quelle: [Kurze Antworten](../docs/evidence/2026-12-25-short-answers.md), Abschnitt «Who approved what»

## F14 · 174 von 174 stimmten. Warum haben Sie danach noch etwas geändert?

Weil richtig abgeschrieben noch nicht richtig verstanden heisst. Ich habe Antworten am Original beurteilt. Bei 1474.10 standen zwei Nummern so nebeneinander, dass die eine wie ein Ersatz für die andere aussah. In Wahrheit kam eine dazu, und die anderen blieben. Bei der neuen Position 1779.00 fehlten die Bedingungen. In der zweiten Runde fehlten bei zehn Antworten dieselben zwei Sätze des BAG, sie waren mir nie vorgelegt worden. Jetzt stehen sie da, und ein Programm schlägt an, wenn ein Satz eines zitierten Abschnitts weder gezeigt noch entschieden ist. Ob eine Leserin richtig versteht, muss trotzdem ein Mensch beurteilen.

Wenn jemand nach Zahlen fragt: Vollständig waren in der ersten Runde 16 von 20, in der zweiten, strenger beurteilt, 15 von denselben 20 und keine von fünf neuen, nach der Korrektur alle zehn, die vorher unvollständig waren.

Quelle: [Antworten des Produkts](../docs/evidence/2026-12-26-product-answers/README.md), [Zweite Runde](../docs/evidence/2026-12-25-second-round-fixes.md)

## F15 · Ihr zeigt wörtliche Zitate. Kann ein wörtliches Zitat trotzdem irreführen?

Ja. Ein Satz des BAG lautet: «Sie ist auch nicht mit der Position 1474.10 … kumulierbar.» Wer nur 1474.10 anschaut, weiss nicht, wer «Sie» ist. Gemeint ist 1779.00. Ich habe den Satz darum nur zusammen mit dem Satz davor freigegeben. Das zweite Beispiel ist mein eigener Fehler: Bei 1012.00 und 1745.00 stand ein Satz unter «Grund der Änderung», der die Änderung nur beschreibt. So hatte ich ihn zuerst freigegeben, am 24. Dezember habe ich es korrigiert. Darum prüfe ich nicht nur den Wortlaut, sondern auch den Bezug zur Position und die Überschrift.

Quelle: [Alle geänderten Positionen](../docs/evidence/2026-12-24-all-changed-positions.md)

## F16 · Was macht ihr, wenn sich amtliche Dokumente widersprechen?

Das kommt vor, und TarifHub zeigt es. Bei der Liste vom Juli 2026 vergleicht Code alle 1280 Positionen in der Excel-Datei und im PDF. Die Taxpunkte sind überall gleich, der Wortlaut weicht bei 76 Positionen ab. Das meiste ist Schreibweise, aber nicht alles: Bei 3451.00 steht in der Excel-Datei «1 pro Antibiotikum, maximal 5», im PDF fehlt «maximal 5». Die Seite zeigt beide Stellen und entscheidet nicht, welche gilt. Der Schluss daraus: Zu jeder Aussage gehört die genaue Datei mit Seite oder Zelle.

Wenn jemand nach dem Satz auf Folie 11 fragt, dass amtliche Dateien voneinander abweichen: Bei sechs Positionen stand in der einen Datei SR 11.11, in der anderen SR 811.11, die richtige Nummer des Medizinalberufegesetzes. Um einen Tarifwert ging es nicht.

Quelle: [Hinweise zu den Dateien](../docs/evidence/2026-12-25-list-notices.md), [Alle geänderten Positionen](../docs/evidence/2026-12-24-all-changed-positions.md)

## F17 · Warum steht beim Paar der Demo «nicht alles entschieden»?

Weil es stimmt. Zum Paar stehen sechs Sätze auf meinem Bogen. Drei zeigt die Antwort, einen habe ich gelesen und lasse ihn weg. Zwei konnte mir der Code gar nicht vorlegen: Sie nennen die Auftragstaxe weder mit der Nummer noch mit dem Namen. Ohne sichtbare Verbindung zur Position darf ich einen Satz nicht freigeben, das ist die Regel. Die Seite sagt das lieber, als vollständig zu wirken.

Quelle: [Freigabebogen](../docs/evidence/2026-12-20-evidence-answer/approval-sheet.md), [Abschnitt 2.5](../docs/evidence/2026-12-23-section-2-5.md)

## F18 · Taugt die Reihenfolge, die das Modell wählt?

Etwas spricht dafür, ein Nachweis ist es nicht. Ich habe am 26. Dezember drei Paare verglichen und nicht gesehen, welche Fassung vom Modell stammt. In zwei las sich die Reihenfolge des Modells besser, in einem die feste. Bei zwei der drei habe ich allerdings Passagen wiedererkannt. Von sechs Anfragen gaben vier eine vollständige Reihenfolge, beim lokalen Modell eine von drei. Die feste Reihenfolge bleibt die Vorgabe, das stand vor der ersten Anfrage fest.

Quelle: [Reihenfolge des Modells](../docs/evidence/2026-12-26-model-order/README.md)

# Die Suche

## F19 · Warum die kombinierte Suche und nicht einfach Stichwörter?

Der Grund steht im Zwischenbericht 2: Eine Positionsnummer wie 1368.00 findet die Wortsuche, eine Umschreibung findet die Suche nach Bedeutung. An 76 Fragen, die vorher eingefroren waren, fand die kombinierte Suche bei 73 alle Belege unter den ersten fünf Treffern, die Wortsuche bei 68. Dazugewonnen hat die Wortsuche keine. Ein Beweis ist das nicht: Nur fünf Abschnitte unterscheiden sich, und mein vorher festgelegter Test verlangt mindestens sechs. Die Fragen waren für diese Suche leicht. An den sechs Fällen, mit denen ich die Suche entwickelt habe, lag die Wortsuche unter den ersten fünf sogar knapp vorn, 0.875 gegen 0.833. Sechs Fälle sind zu wenige für einen Entscheid.

Wenn jemand fragt, wo Wörter versagen: Eine Frage sagt «Magenbakterium», der Kommentar «Helicobacter pylori». Das ist eine Lesart der Fälle, keine eigene Messung.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md), [Suchbibliothek](../docs/evidence/2026-12-23-search-library.md); Zwischenbericht 2, Tabelle 2 (nicht im Repository)

## F20 · Warum sucht ihr überhaupt, wenn der ganze Kommentar in eine Anfrage passt?

Das stimmt, die zwei Kommentare des Vergleichs haben nur 5 und 8 Seiten. Eine Aussage lässt sich aber an einer einzelnen Stelle mit Seite prüfen, und dieselbe Suche läuft auch über alle 16 Kommentare seit 2021. Den Preis habe ich an 40 Fragen zu einer bestimmten Position gemessen. Der ganze Kommentar enthält immer alle Belege, im Median sind das 1323 Wörter. Die Suche fand mit zehn Treffern bei 38 Fragen alle, mit 922 Wörtern. Schlägt man die Abschnitte zur Position nach, waren es alle 40, mit 283 Wörtern. Nach meiner Regel ist das der empfohlene Weg, einer Antwort ihren Text zu geben. Bewiesen besser ist er nicht, nur zwei Abschnitte unterscheiden sich, und die Fragen kommen ihm entgegen. Eingebaut ist er nicht. An der Antwort der Produktseite ändert die Suche nichts.

Wenn jemand sagt, lange Kontexte ersetzten RAG: Diese Prognose gibt es, zum Beispiel von Sebastian Raschka Ende 2025. Es ist eine Prognose, keine Messung. Welche Antwort ein Modell aus dem ganzen Kommentar schriebe, habe ich nicht gemessen.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md), [Passagenindex](../docs/evidence/2026-12-03-z1-passage-index.md); S. Raschka, «The State Of LLMs 2025», 30. Dezember 2025, magazine.sebastianraschka.com/p/state-of-llms-2025

## F21 · Wie gut findet eure Suche die richtigen Stellen?

Gemessen habe ich es an 76 Fragen aus sechs Kommentaren des BAG, eingefroren, bevor eine Suche sie sah. Zu jeder habe ich markiert, welche Sätze eine vollständige Antwort braucht. Bei 73 standen alle unter den ersten fünf Treffern, bei 74 unter den ersten zehn. Einmal steht der fehlende Satz allein auf einer neuen Seite, einmal sagt er allein zu wenig. Die Grenzen: Alle Fragen begannen als Text eines Modells, die Belege habe nur ich markiert, und für diese Suche waren die Fragen leicht. Wie sie bei schwierigeren abschneidet, weiss ich nicht. Und gefunden heisst noch nicht richtig beantwortet.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md)

## F22 · Warum benutzt ihr keinen Reranker?

Weil er meine Regel nicht erfüllt. Seit dem 2. Dezember stand fest: Er kommt nur dazu, wenn der mittlere Recall@5 um mindestens 0.05 steigt. An sechs Entwicklungsfällen sah er gut aus, 1.000 statt 0.833. An 76 Fragen, die vorher eingefroren waren, stand es 0.982 mit und 0.985 ohne ihn. Alle Belege unter den ersten fünf hatte er bei 74 Fragen, die heutige Suche bei 73. In einem Fall schob er die richtige Stelle sogar hinter die ersten zehn. Dass er nichts bringt, heisst das nicht: Die heutige Suche liess nur drei Fragen offen, da konnte keine Rangfolge klar besser werden. Wie es bei schwierigeren Fragen wäre, ist nicht gemessen.

Wenn jemand nach der Zeit fragt: im Median 1.1 s je Suche mit ihm, 0.03 s ohne, auf einem Mac. Das war kein Grund für den Entscheid.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md), [Suchbibliothek](../docs/evidence/2026-12-23-search-library.md)

## F23 · Hat die neue Version der Suchbibliothek die Suche verändert?

Nein. Am 23. Dezember habe ich die alte und die neue Version auf demselben Mac mit denselben Daten verglichen: gleiche Vektoren, gleiche Punkte, gleiche Rangfolgen, bis auf die letzte Stelle. Der Wechsel war fällig, weil eine Sicherheitsmeldung alle älteren Versionen betrifft. Die Regel, wann er zulässig ist, stand vor der ersten Zahl fest.

Quelle: [Suchbibliothek](../docs/evidence/2026-12-23-search-library.md)

## F24 · Woher kommen eure Einstellungen: 256 Tokens, fünf Passagen, Rang 8?

Aus Gründen, die in den Zwischenberichten stehen. Kurze Passagen erlauben ein Zitat genau auf die Seite, und das Suchmodell liest höchstens 512 Tokens. Mit fünf Passagen bleibt der Text, den das Modell bekommt, prüfbar. Bei 73 von 76 Suchfragen standen alle Belege darin, die Fragen waren für diese Suche allerdings leicht. Der Preis: In einem Entwicklungsfall lag der Beleg auf Rang 6 und 7. Rang 8 liegt im Bereich, der laut Fachbuch oft genügt, und stand vor dem ersten Lauf fest. Nach der besten Kombination habe ich nicht gesucht.

Nicht festgehalten ist, warum diese Lernrate, dieser Faktor und drei Epochen, und warum e5 und kein anderes Suchmodell. Wenn jemand fragt: genau das sagen.

Quelle: Zwischenbericht 2, Tabelle 2, und Zwischenbericht 4, Abschnitt 4.4 (Huyen 2025, S. 343), beide nicht im Repository; [Passagenindex](../docs/evidence/2026-12-03-z1-passage-index.md), [LoRA, V1](../docs/evidence/2026-12-03-z3-change-extractor.md)

## F25 · Habt ihr RAGAS benutzt?

Nein, weder RAGAS noch TrueLens. Ich habe Entsprechendes mit eigenen Massen gemessen. Auf der Produktseite waren am 20. Dezember bei zwei Fragen alle 24 Einheiten mit Quelle dort belegt, das entspricht Faithfulness. 23 von 28 passten zur Frage, das entspricht Answer Relevance. Die Suche fand an 76 Fragen unter den ersten fünf Treffern im Mittel 0.985 der markierten Belegsätze, das entspricht Context Recall. Die Fragen waren für sie leicht. Der Unterschied: Bei RAGAS urteilt meist ein Modell, hier habe ich die Antworten selbst beurteilt.

Warum ich RAGAS nicht nahm, steht auf keiner Seite. Aus heutiger Sicht spricht für den eigenen Weg, dass ein Mensch die Referenz ist und das Prüfmodell selbst daran gemessen wird.

Quelle: [Läufe vom 20. Dezember](../docs/evidence/2026-12-20-agent-live/README.md), [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md); docs.ragas.io, gelesen am 24. Dezember 2026

# Der Agent

## F26 · Hilft der Agent?

Er findet mehr, aber die Antwort wird dadurch keine andere. Am 21. Dezember habe ich auf der Produktseite sechs Fragen je dreimal mit beiden Suchwegen gestellt. Mit Claude fand der Agent 112 von 114 Sätzen, die einfache Suche 87. Mit dem lokalen Modell von damals, Qwen3-4B, blieb es bei 87. Die Antwort war in allen 72 Läufen dieselbe, in 36 von 36 einfachen und in 36 von 36 mit dem Agenten, weil Code sie baut. Nach meiner vorher festgelegten Regel bleibt darum die einfache Suche die Vorgabe. Der Agent sucht auch dort nach, wo nichts fehlt.

Quelle: [Vergleich der Suchwege](../docs/evidence/2026-12-21-search-ways/README.md)

## F27 · Was hat die Prüfung der Agent-Schleifen ergeben?

Ich habe den Code mit den Leitfäden von Anthropic vergleichen lassen, das ergab zehn Befunde. Keiner änderte eine Tarifzahl oder eine gezeigte Aussage. Drei sind behoben: Die Konsole zählte bei einem zweiten Versuch nur dessen Suchen, sie nannte «Kostengrenze erreicht» auch aus anderen Gründen, und eine gescheiterte Suche liess sich nicht wiederholen. Einer ist jetzt richtig beschrieben: Zeit- und Suchgrenze gelten je Versuch. Sechs lasse ich als Grenzen stehen, weil eine Änderung die gemessenen Anfragen verändern würde. Geprüft hat ein Modell, kein zweiter Mensch.

Quelle: [Audit der Agent-Schleifen](../docs/evidence/2026-12-22-harness-audit.md)

# Wer urteilt, und wie verlässlich ist das

## F28 · Warum 20 Fragen und nicht 30?

Geplant waren 30 Fragen in mindestens 8 Familien. Eine Familie sind vier Fragen zum selben Abschnitt eines Kommentars. Nur fünf Familien kamen vorher in keinem aufgezeichneten Modelllauf vor. Text aus zwei der fünf Abschnitte stand allerdings schon vorher im Code. Für mehr hätte ich Text nehmen müssen, der in der Entwicklung schon vorkam. Die Folge: fünf Fallstudien, kein Nachweis eines Unterschieds. Der Text der Kommentare ist öffentlich, ein Modell kann ihn aus dem Training kennen.

Quelle: [Änderungen gegenüber den Zwischenberichten](../docs/method/changes-since-interim-reports.md), [ADR-036](../docs/adr/036-evaluation-data-and-judges.md)

## F29 · Hat noch jemand beurteilt?

Ja. Eine Fachperson mit Tariferfahrung hat dieselben 20 Antworten beurteilt, blind, ohne meine Urteile zu sehen. Bei 14 von 20 urteilten wir gleich, Cohens Kappa 0.45. Bei den anderen sechs war die Fachperson jedes Mal strenger. Nach der Lesart, die vorher feststand, hängt das Urteil bei diesen Antworten deutlich von der Person ab. Mit 20 weiteren Antworten zusammen sind es 32 von 40, Kappa 0.64, das ersetzt die erste Zahl nicht. Die 20 Antworten mit eingebautem Fehler hat sie alle abgelehnt.

Quelle: [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md)

## F30 · Warum nur 14 von 20 gleich?

Das habe ich erst nachträglich ausgezählt. Bei Fragen, die die Unterlagen beantworten, urteilten wir in 14 von 15 Fällen gleich. Die anderen fünf Abweichungen liegen alle bei Fragen, auf die es in den Unterlagen keine Antwort gibt. Warum wir verschieden urteilten, zeigen die Zahlen nicht. Bei 20 weiteren Antworten waren wir uns in diesen Fällen einig.

Quelle: [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md), Abschnitt «Nachträgliche Auszählung»

## F31 · Urteilst du selbst immer gleich?

Nicht immer. Am 26. Dezember habe ich 32 Sätze ein zweites Mal beurteilt. 23-mal fiel das Urteil gleich aus, 9-mal anders, jedes Mal zuerst «teilweise» und dann «belegt». Der zweite Bogen zeigte allerdings mehr als der erste, dort liess sich die ganze Seite aufklappen. Was davon den Unterschied machte, lässt sich nicht trennen. Kleine Abstände zwischen Prüfmodellen deute ich darum nicht. Die ersten Urteile gelten weiter.

Quelle: [40 Sätze, davon 32 zum zweiten Mal](../docs/evidence/2026-12-26-forty-sentences/README.md)

## F32 · Was hast du selbst beurteilt?

Alles, was als menschliches Urteil gezählt wird, mit einer Ausnahme: der zweiten Beurteilung durch die Fachperson, sie stimmte bei 14 von 20 Antworten mit mir überein. Das Verzeichnis hat 46 Einträge, jeder mit Datum, Umfang und Ergebnis, alle in docs/evidence/human-ratings.md. Das sind Antworten, einzelne Aussagen, Trainingsdaten, Suchfragen und die Sätze, die das Produkt zeigen darf. Die Einträge überschneiden sich, darum zähle ich sie nie zusammen. 19 der 60 Antworten aus der Auswertung mit den 20 Fragen hat niemand beurteilt.

Quelle: [Bewertungen](../docs/evidence/human-ratings.md)

## F33 · Wie verlässlich ist das Prüfmodell, und welche Version prüft im Produkt?

In der Auswertung mit den 20 Fragen stimmte eines von vier Prüfmodellen genug mit mir überein, astra mit Kappa 0.69, verlangt waren 0.6. Gemessen an der Fachperson, die bei 14 von 20 Antworten gleich urteilte wie ich, kommt astra nur auf 0.36. Es stimmt also mit einem bestimmten Leser überein. Geprüft wurde dort `gpt-6.2-astra`. Die Vergleichsseite benutzt die neuere Version `gpt-6.3-astra`, die eigene Messungen hat. Auf der Produktseite prüft kein Modell.

Quelle: [Auswertung mit 20 Fragen](../docs/evidence/2026-12-11-z4-primary-run.md), [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md)

## F34 · Woher wisst ihr, ob ein Prüfmodell eine falsche Antwort durchlässt?

In meiner ersten Stichprobe hatte ich keine Antwort mit «nein» beurteilt. Dafür gab es 20 Antworten mit eingebautem Fehler. Keines der vier Prüfmodelle sagte dazu «ja». Eines sagte zweimal «teilweise», zwei andere je viermal. Das vierte gab nur bei 17 von 20 ein Urteil ab und nahm keine davon an. Wie sie auf echte falsche Antworten reagieren, ist damit nicht gemessen.

Wenn jemand nachfragt: In der Hauptzahl urteilten die Fachperson und ich bei 14 von 20 Antworten gleich. Von 20 weiteren bekamen fünf von uns beiden ein «nein». Wie oft ein Prüfmodell diese fünf annahm, ist nicht ausgezählt.

Quelle: [Auswertung mit 20 Fragen](../docs/evidence/2026-12-11-z4-primary-run.md)

## F35 · Und bei einzelnen falschen Sätzen?

Das betrifft nur die Vergleichsseite. Von 40 Aussagen mit einem falschen Grund oder einer falschen Zuordnung, gebaut für diesen Test, nahm ein einzelnes Modell drei mindestens einmal an, alle Prüfungen zusammen keine. Auch von Sätzen mit umgedrehtem Sinn, je 20 auf dem Weg mit Claude und dem lokalen, kam in drei Durchgängen keiner durch. Dafür hielten sie auch wahre zurück, mit Claude 3, 3 und 5 von 17, lokal 2, 2 und 2 von 15. Bei Sätzen, die wirklich ein Modell schrieb, war es früher schlechter: Am 19. Dezember waren von 71 Sätzen aus sechs Auswahlen, welche die Freigabe durchliess, 35 nicht voll belegt. Darum baut heute Code die Antwort der Produktseite.

Quelle: [Falsche Gründe](../docs/evidence/2026-12-25-causal-judges.md), [Umgedrehter Sinn](../docs/evidence/2026-12-26-reversed-meaning.md), [Bewertungen, Eintrag 14](../docs/evidence/human-ratings.md)

## F36 · Euer Prüfmodell luna hat die eigene Schwelle verfehlt. Warum prüft es trotzdem?

In der Auswertung mit den 20 Fragen bewertete luna ganze Antworten und stimmte zu wenig mit mir überein: 0.13, verlangt waren 0.6. Auf der Vergleichsseite hat es eine andere Aufgabe: Es liest einen einzelnen Satz gegen die zitierte Stelle. Dafür wählte eine vorher festgelegte Regel das Paar luna und astra, mit 2 Fehlern bei 166 Aussagen. Luna allein machte 9, astra allein 3. Luna genügt nie allein: astra muss zustimmen, und danach kommt noch die zweite Prüfung. Die Abstände sind klein, ich deute sie nicht als Rangliste. Die Grenze: Die Labels dieser Messung schrieb die Sitzung, die auch den Code schrieb. Von zwölf, die ich blind nachprüfte, stimmten sechs genau.

Quelle: [Änderungen gegenüber den Zwischenberichten](../docs/method/changes-since-interim-reports.md), [Wahl der Prüfmodelle](../docs/evidence/2026-12-14-claim-verifier-calibration.md)

## F37 · Was ist Jev, und warum vertraut ihr seiner Wahrscheinlichkeit nicht einfach?

Jev ist ein Bewertungsmodell der Firma TypeSafe. Es schreibt keinen Text, es beantwortet eine kurze Frage mit einer Wahrscheinlichkeit. Aufbau und Trainingsdaten sind nicht öffentlich. Ein hoher Wert ist kein Beweis: In meiner Messung bestätigte Jev vier Aussagen mit einem falschen Detail, mit Werten von 0.72 bis 0.99. Die Schwellen, ab denen ein Wert zählt, habe ich an beurteilten Beispielen gewählt. Ob 0.9 auch in neun von zehn Fällen stimmt, ist nicht geprüft. Auf der Vergleichsseite prüfen luna und astra, und Jev nur auf Wunsch. Auch bei ganzen Antworten stimmte es zu wenig mit mir überein: 0.26, verlangt waren 0.6. Das alles gilt für die Version 1.14.

Wenn jemand nach 1.16 fragt: Die Version gibt es seit dem 16. Dezember. Ob sie bei meinen Sätzen weniger Fehler macht, habe ich nicht gemessen. Meine Schwellen habe ich mit 1.14 gewählt, ein Wechsel bräuchte eine neue Messung.

Quelle: [Wahl der Prüfmodelle](../docs/evidence/2026-12-14-claim-verifier-calibration.md); docs.typesafe.ai/changelog und S. Raschka, «Language Models for Text Classification: From Bag-of-Words to Jev», 29. September 2026, beide gelesen am 24. Dezember 2026

## F38 · Was leistet die zweite Prüfung beim lokalen Modell?

Sie hilft, aber eine ihrer fünf Regeln besteht sie dort nicht. Ich habe 45 Sätze des neuen Modells beurteilt, bevor die zweite Prüfung lief. Unter 36, welche die erste Prüfung freigab, waren 7 nur teilweise belegt. Davon liess die zweite in drei Durchgängen 2, 1 und 2 durch, erlaubt war höchstens ein Viertel. Voll belegte Sätze hielt sie keine zurück, 0 von 33. Ohne sie sähe man 7 von 36 Sätzen, die zu weit gehen, mit ihr 1 oder 2. Sie bleibt darum eingeschaltet, das stand vor den Läufen fest. Betroffen ist nur die Vergleichsseite.

Quelle: [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md)

## F39 · Prüft ein Modell, ob eine Aussage für die gefragte Position gilt?

Nein. Das betrifft nur die Vergleichsseite. Die Prüfmodelle sehen die Aussage und die zitierte Stelle, nicht die gefragte Position. Darum steht dort seit dem 26. Dezember bei neuen Läufen unter jeder gezeigten Aussage, die den Kommentar zitiert, wo der zitierte Abschnitt die Position nennt. Diese Zeile schreibt Code. Sie bestätigt nichts, das Urteil bleibt beim Leser. Warum ich es den Modellen nicht einfach sage: Ihre Schwellen habe ich mit dem heutigen Auftrag gewählt. Ein neuer Auftrag bräuchte eigene Urteile und eine eigene Messung. Das ist ein Ausblick, geplant ist es nicht.

Quelle: [Wo der Abschnitt die Position nennt](../docs/evidence/2026-12-26-position-link.md)

## F40 · Was hast du bei den Modellantworten nicht untersucht?

Ob eine andere Art zu fragen bessere Antworten gibt, zum Beispiel zuerst die Belege sammeln und erst dann schreiben. Das betrifft nur die Vergleichsseite. Auf der Produktseite schreibt kein Modell. Darum steht es als Grenze in der Dokumentation.

Quelle: [Bewertungen, Eintrag 25](../docs/evidence/human-ratings.md)

# Modelle, Daten und Kosten

## F41 · Welche Daten gehen an welchen Anbieter?

Nur öffentliches Material des BAG. An Anthropic gehen die Frage zur Position, Werte und Passagen, wenn Claude nachsucht oder auf der Vergleichsseite schreibt. An OpenAI, und auf Wunsch an TypeSafe, gehen für die Prüfungen der Vergleichsseite die Sätze des Modells und die Passagen dazu. Google bekam solches Material nur in Auswertungen, nie im Produkt. Personendaten oder Patientendaten gibt es in TarifHub nicht.

Quelle: [README.md](../README.md), Abschnitt «Models used»; [Architektur, Kapitel 3](../docs/architecture/03-context-and-scope.md); [zweite Prüfung](../docs/evidence/2026-12-16-judge-v2.md)

## F42 · Läuft es ohne Cloud?

Ja. Die Antwort der Produktseite braucht gar kein Sprachmodell. Für das Nachsuchen gibt es ein lokales Modell, Qwen3.5-9B, das über Ollama auf meinem Mac läuft. Ohne Schlüssel für die Prüfmodelle verlässt dann nichts den Rechner. Die Vergleichsseite zeigt in diesem Fall nur, was der Code selbst bestätigen kann.

Quelle: [README.md](../README.md), Abschnitte «Models used» und «Evaluation»

## F43 · Warum habt ihr das lokale Modell so spät gewechselt?

Am 15. Dezember blieb ich beim kleinen Modell. Der Grund, der damals im Entscheid stand, war schon überholt: Zwei Läufe, die angeblich fehlten, gab es seit dem Vortag. Am 24. Dezember habe ich den Wechsel entschieden und vor dem ersten Lauf vier Grenzen festgelegt. Das neue Modell hielt alle vier. Der Agent schloss damit 24 von 81 Lücken, mit dem alten Modell keine. Nötig ist nicht jeder Fund: Von sechs, die ich schon beurteilt hatte, waren es fünf nicht. Ob es besser belegte Sätze schreibt, habe ich nicht verglichen. Und nach meiner älteren Regel vom 13. Dezember würde es wegen eines falschen Details nicht bestehen.

Quelle: [ADR-033](../docs/adr/033-local-models.md), [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md)

## F44 · Warum kein grösseres lokales Modell, zum Beispiel Qwen4 35B?

Auf ein grösseres habe ich am 24. Dezember gewechselt, Qwen3.5 mit 9 Milliarden Parametern. Noch grösser wird eng: Mein Mac hat 32 GB Speicher, Ollama kann davon rund zwei Drittel für Modelle nutzen, und daneben laufen Suchmodell, API, Konsole und Browser. Das grösste, das ich ausprobiert habe, war Gemma 4 mit 26 Milliarden Parametern und 17 GB. Es lief, aber daneben startete kein zweites Modell, und mit offenem Browser lagerte der Mac Speicher auf die Platte aus. Verlässlich war es auch nicht: In zwei von drei Läufen nannte es eine Quelle, die es nie bekommen hatte. Qwen4 ist noch grösser, gemessen habe ich es nicht. Die Antwort der Produktseite ändert kein Modell, die baut Code.

Quelle: [Vergleich lokaler Modelle](../docs/evidence/2026-12-13-local-model-comparison.md)

## F45 · Was kostet eine Frage?

Auf der Produktseite mit der einfachen Suche nichts, Code baut die Antwort. Mit dem Agenten und Claude kostete das Nachsuchen zur Frage der Demo in einem Lauf vom 26. Dezember 0.0733 Dollar. Auf der Vergleichsseite mit Claude waren es 0.1656 für das Modell und 0.4594 für die Prüfungen. Das sind einzelne Läufe, aus den Tokens gerechnet, keine Rechnung. Mit dem lokalen Modell kostet das Nachsuchen nichts.

Quelle: [Spuren der Modelle](../docs/evidence/2026-12-26-model-traces/README.md)

## F62 · Warum Claude in der Demo und nicht das lokale Modell?

Für die Demo wollte ich das stärkere Modell, so habe ich es am 12. Dezember entschieden. Es geht auch lokal, ohne Schlüssel und ohne Kosten, und das ist sogar die Vorgabe der Software. An der Antwort ändert die Wahl nichts, die baut Code. Verschieden ist nur, was das Modell beim Nachsuchen findet.

Quelle: [Architektur, Kapitel 4](../docs/architecture/04-solution-strategy.md), Tabelle der Entscheide; [ADR-033](../docs/adr/033-local-models.md)

# Die Fallstudie zum lokalen Modell

## F46 · Lag der Fehler wirklich in der Eingabe? Warum nicht einfach ein grösseres Modell?

Beides hat geholfen, darum sage ich nicht «nur die Eingabe». Geändert habe ich eine Zeile in der Eingabe, und beim gleichen kleinen Modell war der Fehler auf diesen Fragen weg. Grössere Modelle machten ihn auch ohne die Zeile nicht. Das grössere lokale Modell brauchte aber etwa doppelt so lange. Es ist die am besten gestützte Erklärung, kein Beweis: eine Entwicklungsmessung an zwei Fragen, auf einem Mac. Seit dem 24. Dezember benutzt der lokale Weg das grössere Modell, die Zeile ist geblieben.

Quelle: [Eingabe des lokalen Modells](../docs/evidence/2026-12-14-local-answer-input.md)

## F47 · Was war in der Eingabe sonst noch falsch?

Zwei Dinge, gefunden am 15. Dezember in 9 aufgezeichneten Läufen der Vergleichsseite. Die Stelle mit dem Datum der Änderung fehlte in jedem dieser Läufe am Anfang, danach war sie in 9 von 9 dabei. Und in 5 von 9 Läufen standen Positionsnummern aus einer Fussnote mitten im Text eines Abschnitts, danach in keinem. Beides sind Fehler beim Zerlegen und Auswählen des Textes, nicht des Modells.

Quelle: [Passagen](../docs/evidence/2026-12-15-passages.md)

## F48 · Was hat die Korrektur gekostet?

Neue Fehler und kürzere Antworten. An vier Fragen, für die ich die Zeile nicht gebaut hatte, verschwanden die falschen Lückenmeldungen, 3 auf 0. Aber Aussagen mit einem falschen Detail stiegen von 2 auf 6. Darum zitiert die Zeile jetzt nur ganze Sätze. Diese Fassung habe ich an einem anderen Satz von Fragen gezählt: an den vier, bei denen die Zeile überhaupt wirkte. Zwei davon gehören zu den Fragen, an denen ich sie entwickelt hatte. Dort sanken die falschen Lückenmeldungen von 5 auf 0, die gezeigten richtigen Aussagen von 24 auf 16, weil die Antworten auch kürzer wurden, und die falschen von 7 auf 0. Ohne die Prüfung an anderen Fragen hätte ich das nicht gesehen.

Quelle: [Eingabe des lokalen Modells](../docs/evidence/2026-12-14-local-answer-input.md)

## F49 · Wo wirkt die Korrektur heute?

Auf der Vergleichsseite, wo ein Modell die Antwort schreibt. Dort zählt die Konsole die Lückenmeldungen nur noch und zeigt sie nicht mehr. Auf der Produktseite setzt Code die freigegebenen Sätze des BAG ein, dort meldet kein Modell eine Lücke.

Quelle: [lib/analyst.ts](../apps/tarifguard/lib/analyst.ts), [product_evidence.py](../tools/commentary_rag/product_evidence.py)

# Das LoRA-Experiment

## F50 · Was zeigt das LoRA-Experiment, und warum ist es nicht entscheidbar?

Ich wollte wissen, ob ein kleines Modell mit Nachtraining Änderungen besser aus dem Kommentar liest. Mit den Trainingsdaten, die ich von Hand korrigiert habe, fanden die drei Läufe 0, 7 und 10 von 17 Änderungen, mit den alten Daten 2, 0 und 1. Zwei gewannen also deutlich, einer verlor. Meine Regel stand vor dem Training fest und verlangt einen Gewinn bei allen dreien. Darum heisst das Ergebnis «nicht entscheidbar». Nach den Läufen hat Codex die gespeicherten Antworten mit einem eigenen Skript nachgezählt und kam auf dieselben Zahlen und dasselbe Ergebnis.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F51 · Warum benutzt das Produkt keinen Adapter?

Weil kein Nutzen gezeigt ist. Das Experiment ist nicht entscheidbar, und die Modelle setzen die Belegstelle schlechter, als wenn man einfach den ganzen Satz nähme. Der Extraktor war von Anfang an ein Experiment ausserhalb des Wegs der Tarifwerte. Das Produkt braucht ihn nicht: Was sich ändert, vergleicht Code in den amtlichen Listen.

Quelle: [ADR-034](../docs/adr/034-change-extractor.md), [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F52 · Was hat die zweite Fassung der Trainingsdaten geändert, und warum lohnte sich ein zweiter Lauf?

Ich habe alle 132 Zeilen von Hand geprüft: 111 bestätigt, 18 korrigiert, 3 verworfen. Am meisten änderte sich die Belegstelle, in 85 Zeilen. Fünf Zeilen waren falsch als unverändert eingeordnet. Der zweite Lauf lohnte sich, weil sich damit eine Frage prüfen liess: Lag das schwache erste Ergebnis an den Trainingsdaten? Modell, Einstellungen und Startwerte blieben gleich. Weil sich an den Daten mehreres zugleich änderte, kann niemand sagen, welche Korrektur wirkte.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F53 · Der dritte Lauf fand 10 von 17. Ist das nicht gut?

Der dritte Lauf fand am meisten, sagte aber fast nie «keine Änderung». Ob er Änderungen wirklich erkennt, zeigt das nicht. Er antwortet fast immer: Von seinen 65 Trainingssätzen beantwortete er 57 mit einem Eintrag und 7 mit einer Antwort in falscher Form. 8 der Sätze enthalten keine Änderung. Wie viel seines Ergebnisses davon kommt, ist nicht gemessen.

Wenn jemand fragt, wie es weiterginge: Zwei ungetestete Ursachen stehen auf der Seite, kurze Antworten zählen im Training mehr, und die Schritte des Trainings sind am Anfang vielleicht zu gross. Ein Kontrolltraining, das nur eine Einstellung ändert, könnte das prüfen. Es lief nicht.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F54 · Warum ein LoRA auf einem anderen Modell als im Produkt?

Weil beide Trainings vor dem Wechsel liefen, auf Qwen3-4B, dem lokalen Modell von damals. Daten, Adapter und Ergebnisse gehören zu diesem Modell. Das Experiment ist vom Produkt getrennt, dort läuft kein Adapter. Der Wechsel ändert darum am Ergebnis nichts. Wie dasselbe Training auf dem grösseren Modell ausginge, ist nicht gemessen.

Wenn jemand fragt, warum der Import noch Qwen3-4B benutzt: Meine Freigaben gelten für einen Vergleich, zu dem auch der Name dieses Modells gehört. Ein anderes bräuchte einen neuen Vergleich und neue Freigaben.

Quelle: [ADR-033](../docs/adr/033-local-models.md), [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md)

## F55 · Warum Rang 8, habt ihr andere Werte probiert?

Nein. Der Rang bestimmt, wie viel das LoRA-Training am Modell verändern kann. Acht liegt im Bereich, der laut Fachbuch oft genügt, und stand wie alle Einstellungen vor dem ersten Lauf fest. Es gibt auch die andere Ansicht: Sebastian Raschka schreibt, man müsse den Rang für jedes Modell und jeden Datensatz ausprobieren. Das habe ich nicht getan, und das ist eine Grenze des Experiments. Ob ein anderer Rang etwas geändert hätte, weiss ich nicht.

Quelle: [LoRA, V1](../docs/evidence/2026-12-03-z3-change-extractor.md); Zwischenbericht 4, Abschnitt 4.4 (Huyen 2025, S. 343, nicht im Repository); S. Raschka, «Practical Tips for Finetuning LLMs Using LoRA», 19. November 2023, magazine.sebastianraschka.com/p/practical-tips-for-finetuning-llms

## F56 · Hätte eine grössere GPU beim Training geholfen?

Eine grössere GPU hätte grössere Modelle erlaubt. Ich habe mich dagegen entschieden, weil mir eher geprüfte Beispiele fehlten als Rechenleistung: Das Training auf meinem Mac dauert Minuten. Gemessen habe ich das nicht.

Quelle: [ADR-033](../docs/adr/033-local-models.md)

## F57 · Eine einfache Textregel findet 17 von 17. Wozu dann ein trainiertes Modell?

Die Regel gibt jede Positionsnummer zurück, die im Satz steht, und die Referenz besteht aus genau diesen Nummern. Darum findet sie zwangsläufig alle. Was sich ändert, sagt sie nie: Die Art der Änderung nennt sie in keinem Fall. 17 von 17 misst also nicht, ob jemand den Satz versteht. Das Experiment fragte etwas anderes: ob ein LoRA-Training das kleine Modell bei dieser Aufgabe verbessert. Das blieb nicht entscheidbar. Im Produkt läuft kein Adapter.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

# Der Import

## F58 · Wie gut ordnet der Import die Gründe den Änderungen zu?

Schwach. Ein lokales Modell verbindet beim Import Sätze des Kommentars mit den Änderungen. Bei zehn Änderungen habe ich 3 von 8 Sätzen bestätigt, die es als Grund zeigt. Von meinen 10 Gründen zeigt es 3. Beschreibungen trifft es besser, 7 von 9. Ein Beispiel ist Vitamin D: Als Grund stehen dort zwei Sätze, die von der Auftragstaxe handeln. Die Antworten der Produktseite sind nicht betroffen, sie zeigen nur Sätze, die ich einzeln freigegeben habe. Die Vergleichsseite sagt darum «Grund laut Modell» und nennt die 3 von 8. Die Grenze: ein Vergleich, ein Bewerter, nicht verblindet.

Quelle: [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md)

## F59 · Warum habt ihr den Leser danach nicht verbessert?

Weil ich es nicht hätte prüfen können. Das betrifft die Vergleichsseite. Im Projekt gibt es kein zweites Paar von Ausgaben, an dem sich zeigt, ob eine Änderung wirklich hilft oder nur zu diesen zehn Fällen passt. Die Regel dazu stand fest, bevor ich geurteilt habe. Was heute schon hilft, ist die Prüfung im Code: Bei vier Änderungen steht im Kommentar kein Grund. Das Modell nannte trotzdem einen, und der Code hielt ihn jedes Mal zurück.

Quelle: [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md)

# Wie es weiterginge

## F60 · Wie ginge es nach der Abgabe weiter?

Zuerst würde ich aufschreiben, wann ein Satz des BAG für eine Position gilt. Dann würde ich den ganzen Kommentar erfassen, nicht nur die Abschnitte, die eine Antwort zitiert. Entscheiden würde weiterhin ein Mensch am Original, und erst danach würde ein Modell suchen, was fehlt oder nicht passt. Dazu kämen mehr Fälle und eine zweite Person, die blind urteilt. Im Betrieb würde ich Dauer, offene Sätze, Korrekturen und Rückmeldungen beobachten. Zugesagt ist davon nichts.

Quelle: [Zweite Runde](../docs/evidence/2026-12-25-second-round-fixes.md), [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md)

## F61 · Kann das Modell die Freigabe nicht gleich selbst übernehmen?

Nein, und ich würde es auch nicht zuerst vorschlagen lassen. In einem verwandten Versuch für die Vergleichsseite sollte das kleine lokale Modell bei zehn Änderungen den Grund im Kommentar finden. Von den 8 Gründen, die es zeigte, habe ich 3 bestätigt, und von meinen 10 Gründen zeigte es 3. Schlägt ein Modell zuerst vor, fällt vielleicht nie auf, was es weglässt. Darum würde zuerst der Mensch entscheiden. Danach lässt sich zählen, was das Modell richtig findet und was es übersieht.

Quelle: [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md)
