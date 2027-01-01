# Fragenliste für die Diskussion

71 Fragen mit kurzen Antworten, je 20 bis 30 Sekunden gesprochen. Deck die Antwort ab und antworte selbst. Unter jeder Antwort steht die Quelle, die genaue Zeile dazu steht in `belege.json` unter derselben Nummer.

# Worum es geht

## F1 · Für wen ist TarifHub gedacht?

Für jemanden, der Tarifkataloge pflegt, etwa in einem Labor, einem Spital oder bei einer Versicherung. So steht es schon in meinem ersten Zwischenbericht. Diese Person will bei jeder neuen Fassung wissen, was sich geändert hat, ab wann und warum. TarifHub ist ein Prototyp und kein System für die echte Abrechnung.

Quelle: [README.md](../README.md); Zwischenbericht 1, Abschnitt 2 (nicht im Repository)

## F2 · Was ist ein Taxpunkt wert?

Einen Franken. Das steht in der Analysenliste selbst, Ziffer 3, und gilt für alle Positionen der Liste. Verrechnet das Labor im Beispiel der Demo beide Positionen je einmal, sind es vorher 59.4 plus 21.6 und nachher 64.4 plus 16.6 Taxpunkte, berechnet beide Male 81 Franken.

Quelle: Analysenliste vom 1. Juli 2026, Seite 5 (amtliches PDF, festgehalten in [data/manifests/bag-al.json](../data/manifests/bag-al.json)); [Das Ergebnis zuerst](../docs/evidence/2026-12-23-reader-first.md)

## F3 · Was passiert bei einer anderen Position?

Die Seite «Alle 174 Änderungen» beantwortet jede der 174 Positionen, die sich zwischen den beiden Fassungen von 2026 geändert haben. Bei 164 zeigt sie einen Grund des BAG, bei 9 nur eine Beschreibung, und bei 1762.00 sagt sie, dass der Kommentar die Position nicht nennt. Tippe ich eine andere Nummer ein, schlägt Code sie in den vier Dateien des BAG nach. 1105 Positionen sind nachweislich unverändert, das steht dort mit dem Tarif und vier Fundstellen. Eine Nummer, die es nicht gibt, wird auch so genannt. Eine frei getippte Frage nimmt die Seite nicht an. So sieht man auch, wo die Belege aufhören.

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

## F68 · Wie gross war die Arbeit?

Stand 27. Dezember, Commit e493352e: Seit der übernommenen Basis sind 142 Pull Requests gelandet. Das Repository hat 121 585 Zeilen Programm und 103 984 Zeilen Tests, die Basis mitgezählt. Das sagt nichts über die Qualität, dafür sind die Messungen da.

Quelle: [Der Weg in Zahlen](../docs/journey.md), [tools/journey_numbers.json](../tools/journey_numbers.json)

# Wie die Antwort entsteht

## F8 · Was genau macht der Agent, und warum schreibt er die Antwort nicht?

Er entscheidet selbst, ob die ersten Stellen genügen. Wenn nicht, sucht er mit eigenen Wörtern weiter, höchstens zweimal, und schreibt einen Entwurf mit Fundstellen. Die gültige Antwort schreibt er nicht, weil ich nachgelesen habe: Am 19. Dezember habe ich 71 Aussagen beurteilt, die alle Prüfungen bestanden hatten, aus sechs Auswahlen von Positionen. 35 davon waren nicht voll belegt. Was vom Entwurf die Prüfung besteht, bleibt sichtbar, damit man beides vergleichen kann.

Wenn jemand fragt, was fehlte: Bei 33 der 35 fehlte der Bezug zur gefragten Position oder blieb unklar.

Wenn jemand fragt, von welchem Modell sie waren: von Claude und vom damaligen lokalen Modell, Qwen3-4B. Seit dem 24. Dezember schreibt lokal Qwen3.5-9B.

Wenn jemand fragt, warum dem Entwurf Gründe fehlen und ob sie in der Antwort stehen: Entweder schreibt das Modell einen Grund nicht, oder die Prüfung hält den Satz zurück. Gemessen habe ich das am 31. Dezember an der Frage nach 4700.00 allein. Mit den ersten Stellen, die heute verwendet werden, schrieb Claude in allen zehn Läufen die vier Gründe, gezeigt wurden im Mittel 3.7. Das lokale Modell schrieb keinen. Den anderen Anfang aus dem Versuch habe ich nicht übernommen. In der gültigen Antwort fehlt keiner, den ich freigegeben habe: Die Kachel «Antwort» zeigt beim Paar nur den Kern, alle Gründe stehen unter «Ganze Antwort mit allen Belegen». «Mindestens» steht dort, weil Code nur sieht, welche Stelle eine Aussage nennt, nicht, ob sie den Grund auch sagt.

Quelle: [Bewertungen, Eintrag 14](../docs/evidence/human-ratings.md), [ADR-037](../docs/adr/037-evidence-answer.md), [Messung vom 31. Dezember](../docs/evidence/2026-12-31-own-section-first.md)

## F9 · Wozu braucht es das Sprachmodell noch, wenn Code antwortet?

Für die 174 Änderungen, die ich vorbereitet habe, braucht die gültige Antwort beim Nutzer kein Sprachmodell. Ihre Sätze hat ein Mensch freigegeben. Bei allem ohne Freigabe zeigt Code nur die Werte. Eine Erklärung gibt es dort erst durch den Entwurf des Modells, klar gekennzeichnet. Und die Suche nach Sinn ist selbst ein KI-Modell.

Quelle: [ADR-037](../docs/adr/037-evidence-answer.md), [README.md](../README.md), Tabelle der Modelle

## F63 · Was genau bekommt das Modell zu lesen?

Vier Dinge. Den Auftrag mit seinen Regeln, auf Englisch. Die Frage. Angaben von Code, auf Deutsch: die zwei Tarifänderungen, je mit einem fertigen Satz, den es wörtlich übernehmen soll, welche Stelle das Datum und welche den Zusammenhang nennt, und ein paar Schreibregeln. Und die Stellen aus dem Kommentar, zuerst fünf, nach seiner Suche höchstens zehn. Das Fachwort dafür ist Prompt Augmentation. Die Sätze zu den Werten sind also vorgegeben, die übrigen formuliert das Modell selbst.

Wenn jemand fragt, nach welcher Regel Code die ersten fünf wählt: Je Position zuerst Stellen mit Sätzen, die das kleine Modell beim Import mit der Änderung verknüpft hat, dann Stellen, die ihren Tarifschritt, ihre Nummer oder ihre Bezeichnung nennen. Eine Stelle jeder Position und die Stellen mit dem Datum haben Vorrang, freie Plätze füllen weitere solche Stellen und die Rangliste der Suche. Eine falsche Verknüpfung kann dort Gründe verdrängen: Bei der Frage nach 4700.00 allein steht unter diesen fünf keiner der vier Gründe, die ich freigegeben habe. Fragt man jede der 174 geänderten Positionen allein, sind es 188 von 212 Gründen, 132-mal ist das aber derselbe Satz. Am 31. Dezember habe ich einen anderen Anfang gemessen, der alle vier bringt. Weder bei Claude noch beim lokalen Modell zeigten die Entwürfe damit im Mittel mehr Gründe. Darum verwende ich diesen anderen Anfang nicht. Das Modell darf danach selbst weitersuchen, und was es schreibt, wird geprüft.

Zeigen: Kachel «Entwurf», rechts «Was das Modell dafür bekommt», und «Alles im Wortlaut ansehen». Ohne Demo: A5.1.

Quelle: [Auftrag an das Modell](../tools/commentary_rag/generation.py), [product_evidence.py](../tools/commentary_rag/product_evidence.py), [ADR-026](../docs/adr/026-commentary-evidence-search.md), [Messung vom 31. Dezember](../docs/evidence/2026-12-31-own-section-first.md)

## F71 · Im gespeicherten Lauf kamen 12 von 15 Aussagen durch. Welche davon ist falsch?

In diesem Lauf keine: Ich habe alle 12 am Original gelesen und jede als belegt beurteilt. Bei zwei davon habe ich nicht angekreuzt, dass sie zur Frage passen. Die 35 von 71 stammen aus anderen Antworten, von Claude und vom damaligen lokalen Modell: aus sechs Auswahlen, trotz aller Prüfungen, beurteilt am 19. Dezember. Nicht voll belegt heisst nicht falsch: 31 davon waren teilweise belegt, 4 nicht. Der gespeicherte Lauf zeigt, wie die Seite arbeitet, nicht, wie oft eine Prüfung etwas übersieht.

Quelle: [Bogen zu den Läufen vom 20. Dezember, Block A12](../docs/evidence/2026-12-20-agent-live/sheet-erhan.md), [Bewertungen, Einträge 14 und 15](../docs/evidence/human-ratings.md)

## F10 · Wie verhindert ihr falsche Tarifwerte?

Kein Modell berechnet oder ändert einen Tarifwert. Die Werte kommen aus den amtlichen Dateien und werden eingefroren: Jeder Datensatz hat eine Version und eine Prüfsumme, eine Änderung ergibt eine neue Version. Ein Test bricht ab, wenn auf dem Weg der Werte auch nur eine von fünf benannten Bibliotheken für Sprachmodelle eingebunden wird. Und jeder Wert auf der Seite öffnet seine amtliche Stelle.

Quelle: [README.md](../README.md), Abschnitte «What TarifHub does» und «Architecture»

## F11 · Stimmen die Antworten zu allen 174 Positionen?

Mit den amtlichen Dateien und mit meinen Freigaben stimmen sie überein, 174 von 174. Das hat ein eigenes Programm geprüft, das die Dateien des BAG selbst liest und keinen Code mit der Antwort teilt. Nicht für jede Antwort beurteilt ist, ob sie vollständig und brauchbar ist. Ich habe Sätze und Formen für Gruppen von Positionen freigegeben und nicht jede Antwort einzeln beurteilt. In einer Stichprobe vom 25. Dezember waren in der ersten Runde 19 von 20 korrekt, 16 vollständig und 14 brauchbar. Was ich beanstandete, ist korrigiert. Die Auswahl war bewusst, über alle 174 sagt sie nichts.

Wenn jemand fragt, ob ich auch die Seite der Demo beurteilt habe: Beurteilt habe ich die ganze Antwort auf der Produktseite. Die Hauptseite zeigt davon einen Auszug, die Kurzantwort. Alle sechs habe ich am 30. Dezember beurteilt: Alle waren korrekt, vier noch nicht vollständig und brauchbar. Bei 4700.00 fehlte der Grund, bei den drei anderen, worauf sich das neue Datum bezieht. Das ist behoben, und ich habe diese vier noch einmal beurteilt: 3 von 4 bestanden. Die letzte, 4700.00, bestand am 31. Dezember nach einer zweiten Korrektur.

Wenn jemand fragt, wer das Programm schrieb: Es kam mit demselben Pull Request wie die Antwort. Geprüft ist es mit 73 absichtlich verdorbenen Antworten, es bemerkte alle, und Codex hat die Änderung geprüft.

Quelle: [Zweite Runde](../docs/evidence/2026-12-25-second-round-fixes.md), [Antworten des Produkts](../docs/evidence/2026-12-26-product-answers/README.md), [Kurzantworten der Hauptseite](../docs/evidence/2026-12-30-short-answers-judged.md), [Architektur, Kapitel 10](../docs/architecture/10-quality-and-evaluation.md)

## F12 · Würde die Suche allein die richtigen Sätze finden?

Nicht alle, und darum hängt die Antwort nicht an ihr: Die freigegebenen Sätze setzt Code ein, in keiner Antwort fehlt einer. Gezählt habe ich es trotzdem. Die 174 Antworten zeigen 59 verschiedene Sätze, zusammen 1117-mal. 521-mal lag der Satz unter den ersten zehn Treffern, 596-mal nicht. 528 davon sind vier Sätze aus derselben Passage, die bei allen 132 genetischen Positionen gleich stehen. Das gilt für die einfache Suche. Den Agenten habe ich an diesen Positionen nicht gemessen.

Quelle: [Ergebnisse der zweiten Runde](../docs/evidence/2026-12-25-second-round-fixes/results.json)

## F13 · Wer hat die Sätze am Anfang der Antworten geschrieben?

Die Sätze der gültigen Antwort schreibt kein Modell. Die Wortlaute stehen fest im Code. Ich habe sie auf einem Bogen freigegeben, einen Teil selbst formuliert, und zwei Vorschläge habe ich abgelehnt und durch eigene Worte ersetzt. Code setzt nur die amtlichen Werte ein. Passt eine Änderung nicht genau auf eine Form, steht dort nur, dass sich der Text ändert.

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

Das steht auf der Seite «Alle 174 Änderungen», weil es stimmt. Zum Paar stehen sechs Sätze auf meinem Bogen. Drei zeigt die Antwort, einen habe ich gelesen und lasse ihn weg. Zwei konnte mir der Code gar nicht vorlegen: Sie nennen die Auftragstaxe weder mit der Nummer noch mit dem Namen. Ohne sichtbare Verbindung zur Position darf ich einen Satz nicht freigeben, das ist die Regel. Die Seite sagt das lieber, als vollständig zu wirken.

Quelle: [Freigabebogen](../docs/evidence/2026-12-20-evidence-answer/approval-sheet.md), [Abschnitt 2.5](../docs/evidence/2026-12-23-section-2-5.md)

## F18 · Taugt die Reihenfolge, die das Modell wählt?

Etwas spricht dafür, ein Nachweis ist es nicht. Ich habe am 26. Dezember drei Paare verglichen und nicht gesehen, welche Fassung vom Modell stammt. In zwei las sich die Reihenfolge des Modells besser, in einem die feste. Bei zwei der drei habe ich allerdings Passagen wiedererkannt. Seit dem 29. Dezember bleiben Sätze zusammen, die aufeinander verweisen. Keine der drei Reihenfolgen entstünde heute so. Meine Urteile gelten den damaligen. Von sechs Anfragen gaben vier eine vollständige Reihenfolge, beim lokalen Modell eine von drei. Die feste Reihenfolge bleibt die Vorgabe, das stand vor der ersten Anfrage fest.

Quelle: [Reihenfolge des Modells](../docs/evidence/2026-12-26-model-order/README.md)

# Die Suche

## F19 · Warum die kombinierte Suche und nicht einfach Stichwörter?

Der Grund steht im Zwischenbericht 2: Eine Positionsnummer wie 1368.00 findet die Wortsuche, eine Umschreibung findet die Suche nach Bedeutung. An 76 Fragen, die vorher eingefroren waren, fand die kombinierte Suche bei 73 alle Belege unter den ersten fünf Treffern, die Wortsuche bei 68. Dazugewonnen hat die Wortsuche keine. Ein Beweis ist das nicht: Nur fünf Abschnitte unterscheiden sich, und mein vorher festgelegter Test verlangt mindestens sechs. Die Fragen waren für diese Suche leicht. An den sechs Fällen, mit denen ich die Suche entwickelt habe, lag die Wortsuche unter den ersten fünf sogar knapp vorn, 0.875 gegen 0.833. Sechs Fälle sind zu wenige für einen Entscheid.

Wenn jemand fragt, wo Wörter versagen: Eine Frage sagt «Magenbakterium», der Kommentar «Helicobacter pylori». Das ist eine Lesart der Fälle, keine eigene Messung.

Zeigen: A5.1, unten.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md), [Suchbibliothek](../docs/evidence/2026-12-23-search-library.md); Zwischenbericht 2, Tabelle 2 (nicht im Repository)

## F20 · Warum sucht ihr überhaupt, wenn der ganze Kommentar in eine Anfrage passt?

Das stimmt, die zwei Kommentare des Vergleichs haben nur 5 und 8 Seiten. Eine Aussage lässt sich aber an einer einzelnen Stelle mit Seite prüfen, und dieselbe Suche läuft auch über alle 16 Kommentare seit 2021. Den Preis habe ich an 40 Fragen zu einer bestimmten Position gemessen. Der ganze Kommentar enthält immer alle Belege, im Median sind das 1323 Wörter. Die Suche fand mit zehn Treffern bei 38 Fragen alle, mit 922 Wörtern. Schlägt man die Abschnitte zur Position nach, waren es alle 40, mit 283 Wörtern. Nach meiner Regel ist das der empfohlene Weg, einer Antwort ihren Text zu geben. Bewiesen besser ist er nicht, nur zwei Abschnitte unterscheiden sich, und die Fragen kommen ihm entgegen. Eingebaut ist er nicht. An der gültigen Antwort ändert die Suche nichts.

Wenn jemand sagt, lange Kontexte ersetzten RAG: Diese Prognose gibt es, zum Beispiel von Sebastian Raschka Ende 2025. Es ist eine Prognose, keine Messung. Welche Antwort ein Modell aus dem ganzen Kommentar schriebe, habe ich nicht gemessen.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md), [Passagenindex](../docs/evidence/2026-12-03-z1-passage-index.md); S. Raschka, «The State Of LLMs 2025», 30. Dezember 2025, magazine.sebastianraschka.com/p/state-of-llms-2025

## F64 · Wie sind die Daten vektorisiert, und wie sieht das Datenmodell aus?

Code liest den Text aus den PDFs und schneidet ihn an Überschriften und Sätzen in kurze Stellen. Jede behält Seite, Abschnitt und die Nummern der Positionen darin. multilingual-e5-large macht daraus 1024 Zahlen. Gespeichert sind Dokument, Stelle, Vektor und der Stand des Index in einfachen Tabellen. Im Produkt sind es 43 Stellen aus zwei Kommentaren, im Index für Messungen 140 aus 16. Zur Frage der Demo durchsucht Code nur die 31 Stellen des Kommentars zum 1. Juli 2026. Die Tarifwerte liegen getrennt davon, Code schlägt sie mit Nummer und Fassung nach.

Wenn jemand nach der Vektordatenbank fragt: In der Demo ist es eine SQLite-Datei, Python vergleicht alle Stellen der gewählten Fassung. Derselbe Index lässt sich auch in PostgreSQL mit pgvector speichern. Am 2. Dezember habe ich beide verglichen: In 87 von 87 Rangfolgen waren die ersten zehn Stellen gleich. Die Tests in der CI prüfen den Index nur mit SQLite.

Zeigen: Ansicht «Vorbereitung».

Quelle: [Passagenindex](../docs/evidence/2026-12-03-z1-passage-index.md), [Passagen](../docs/evidence/2026-12-15-passages.md), [passage_index.py](../tools/commentary_rag/passage_index.py)

## F21 · Wie gut findet eure Suche die richtigen Stellen?

Gemessen habe ich es an 76 Fragen aus sechs Kommentaren des BAG, eingefroren, bevor eine Suche sie sah. Zu jeder habe ich markiert, welche Sätze eine vollständige Antwort braucht. Bei 73 standen alle unter den ersten fünf Treffern, bei 74 unter den ersten zehn. Einmal steht der fehlende Satz allein auf einer neuen Seite, einmal sagt er allein zu wenig. Die Grenzen: Alle Fragen begannen als Text eines Modells, die Belege habe nur ich markiert, und für diese Suche waren die Fragen leicht. Zu schwierigeren Fragen siehe die nächste Frage. Und gefunden heisst noch nicht richtig beantwortet.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md)

## F65 · Und bei schwierigeren Fragen?

Dafür gab es einen eigenen Versuch, Contextual Retrieval. Eine einzelne Stelle sagt oft nicht, wovon sie handelt: Wird ein Antrag abgelehnt, fehlen in der Stelle vielleicht die Untersuchung und das Jahr. Darum bekommt ein Modell zu jeder Stelle den ganzen Kommentar mit und schreibt eine Zeile dazu. Die Suche liest beides, als Beleg zählt nur das Original. Gezählt habe ich, wie viele Stellen man lesen muss, bis alles da ist, an 59 Fragen über neun Kommentare zusammen. Mit der Zeile stand das Nötige bei 25 Fragen früher da, bei 27 gleich und bei 7 später. Die Regel stand fest, bevor die Fragen ins Programm kamen, und nach ihr ist der Vorteil gezeigt. Er hält auch, wenn ich Fragen, die über eine mögliche Belegstelle miteinander verbunden sind, als eine zähle. Das habe ich nachträglich gerechnet. Gegen eine einfache Überschrift, die Code ohne Modell davorsetzt, waren es 19 Fragen früher, 30 gleich, 10 später. Nach der Regel war auch das gezeigt, aber knapp, und bei der strengeren Zählung hält es nicht. Ob es dafür ein Modell braucht, ist also offen. Mehr als 30 Stellen zählen dabei als 30.

Die Grenzen: Die Arten von Fragen sind so gewählt, dass die heutige Suche Mühe damit hat. Das Ergebnis gilt für diese Mischung, nicht für den Alltag. Die meisten schlug ein Modell vor, 15 schrieb ich selbst. Beurteilt habe nur ich.

Wenn jemand ein Beispiel will: «Was wurde im Juli 2022 bei den Enzymtests und im Januar 2026 bei den Gentests auf seltene Krankheiten angepasst?» Drei Stellen sind nötig. Heute sind alle drei nach 10 Stellen da, mit der Zeile nach 3. Es ist die mittlere der 25 Fragen, bei denen die Zeile half, nicht die beste. Bei ihr hätte auch die einfache Überschrift genügt, ebenfalls nach drei Stellen.

Wenn jemand fragt, warum das nicht im Produkt ist: Die Seite sucht nur im Kommentar der gewählten Fassung, und dort standen bei 73 von 76 leichteren Fragen schon alle Belege unter den ersten fünf. Mit der Zeile ist das dort nicht gemessen. Sie wäre ein neuer Index, und dessen Messungen müsste ich zuerst wiederholen.

Zeigen: A4.

Quelle: [Suche mit Kontextzeile](../docs/evidence/2026-12-29-context-search.md), [ADR-031](../docs/adr/031-passage-index.md)

## F22 · Warum benutzt ihr keinen Reranker?

Weil er meine Regel nicht erfüllt. Seit dem 2. Dezember stand fest: Er kommt nur dazu, wenn der mittlere Recall@5 um mindestens 0.05 steigt. An sechs Entwicklungsfällen sah er gut aus, 1.000 statt 0.833. An 76 Fragen, die vorher eingefroren waren, stand es 0.982 mit und 0.985 ohne ihn. Alle Belege unter den ersten fünf hatte er bei 74 Fragen, die heutige Suche bei 73. In einem Fall schob er die richtige Stelle sogar hinter die ersten zehn. Dass er nichts bringt, heisst das nicht: Die heutige Suche liess nur drei Fragen offen, da konnte keine Rangfolge klar besser werden. Wie es bei schwierigeren Fragen wäre, ist nicht gemessen.

Wenn jemand nach der Zeit fragt: im Median 1.1 s je Suche mit ihm, 0.03 s ohne, auf einem Mac. Das war kein Grund für den Entscheid.

Quelle: [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md), [Suchbibliothek](../docs/evidence/2026-12-23-search-library.md)

## F23 · Hat die neue Version der Suchbibliothek die Suche verändert?

Nein. Am 23. Dezember habe ich die alte und die neue Version auf demselben Mac mit denselben Daten verglichen: gleiche Vektoren, gleiche Punkte, gleiche Rangfolgen, bis auf die letzte Stelle. Der Wechsel war fällig, weil eine Sicherheitsmeldung alle älteren Versionen betrifft. Die Regel, wann er zulässig ist, stand vor der ersten Zahl fest.

Quelle: [Suchbibliothek](../docs/evidence/2026-12-23-search-library.md)

## F24 · Woher kommen eure Einstellungen: 256 Tokens, fünf Passagen, Rang 8?

Aus Gründen, die in den Zwischenberichten stehen. Kurze Passagen erlauben ein Zitat genau auf die Seite, und das Suchmodell liest höchstens 512 Tokens. Mit fünf Passagen bleibt der Text, den das Modell bekommt, prüfbar. Bei 73 von 76 Suchfragen standen alle Belege darin, die Fragen waren für diese Suche allerdings leicht. Der Preis: In einem Entwicklungsfall lag der Beleg auf Rang 6 und 7. Rang 8 liegt im Bereich, der laut Fachbuch oft genügt, und stand vor dem ersten Lauf fest. Nach der besten Kombination habe ich nicht gesucht.

Nicht festgehalten ist, warum diese Lernrate, dieser Faktor und drei Epochen, und warum e5 und kein anderes Suchmodell. Wenn jemand fragt: genau das sagen. Dazu gehört: Rang und Faktor sind zugleich die Vorgabewerte der Trainingsbibliothek, die Lernrate ist zehnmal so hoch wie deren Vorgabe.

Quelle: Zwischenbericht 2, Tabelle 2, und Zwischenbericht 4, Abschnitt 4.4 (Huyen 2025, S. 343), beide nicht im Repository; [Passagenindex](../docs/evidence/2026-12-03-z1-passage-index.md), [LoRA, V1](../docs/evidence/2026-12-03-z3-change-extractor.md)

## F25 · Habt ihr RAGAS benutzt?

Nein, weder RAGAS noch TrueLens. Ich habe Entsprechendes mit eigenen Massen gemessen. Bei den Antworten von Code waren am 20. Dezember bei zwei Fragen alle 24 Einheiten mit Quelle dort belegt, das entspricht Faithfulness. 23 von 28 passten zur Frage, das entspricht Answer Relevance. Die Suche fand an 76 Fragen unter den ersten fünf Treffern im Mittel 0.985 der markierten Belegsätze, das entspricht Context Recall. Die Fragen waren für sie leicht. Der Unterschied: Bei RAGAS urteilt meist ein Modell, hier habe ich die Antworten selbst beurteilt.

Warum ich RAGAS nicht nahm, steht auf keiner Seite. Aus heutiger Sicht spricht für den eigenen Weg, dass ein Mensch die Referenz ist und das Prüfmodell selbst daran gemessen wird.

Quelle: [Läufe vom 20. Dezember](../docs/evidence/2026-12-20-agent-live/README.md), [Suchfragen](../docs/evidence/2026-12-25-search-questions/README.md); docs.ragas.io, gelesen am 24. Dezember 2026

# Der Agent

## F26 · Hilft der Agent?

Beim Finden manchmal, an der gezeigten Antwort ändert er nichts. An vier Fragen, je ein Lauf, lagen dem Modell mit ihm alle 13 nötigen Belege vor, mit zehn festen Stellen elf. In zwei grösseren Messungen mit 19 und 20 Fragen war kein Vorteil zu sehen.

Eine andere Messung, am 21. Dezember, mit einem Agenten, der nur sucht und mit zehn Stellen beginnt, nicht mit dem der Demo: Mit Claude fand er an sechs Fragen, je dreimal gefragt, 112 von 114 Sätzen, die einfache Suche 87. Er holte aber auch mehr Stellen. Mit gleich vielen Stellen findet die einfache Suche 109.

Wenn jemand nach der Erweiterung fragt: Das Modell musste zuerst aufschreiben, was die Frage verlangt und was davon noch fehlt. Am 29. November löste es so in einem Lauf 18 von 19 Fällen, gleich viele wie ohne diesen Schritt und wie die einfache Suche mit zehn Stellen. In diesem Lauf suchte es mit dem zusätzlichen Schritt seltener unnötig. Offen blieb, ob es dafür mehr nützliche Suchen ausliess. Ein Vorteil insgesamt ist damit nicht belegt. Die Erweiterung ist nicht im Produkt.

Wenn jemand sagt «Gleiche Antwort in 36 von 36 Läufen, das ist doch logisch»: Ja, so ist es gebaut, Code setzt die Antwort zusammen. Die Messung prüft, ob es im Betrieb auch stimmt.

Wenn jemand nach dem lokalen Agenten fragt: Am 24. Dezember fand Qwen3.5-9B 153 von 210 Sätzen, die einfache Suche mit gleich vielen Stellen 177. Das ist nachträglich gerechnet, an denselben sechs Entwicklungsfragen.

Quelle: [Vergleich der Suchwege](../docs/evidence/2026-12-21-search-ways/README.md), [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md), [Fall-Vergleich vom 21. November](../docs/evidence/2026-11-21-phase3-E-comparison.md), [ADR-027](../docs/adr/027-coverage-decision.md), [Vergleich mit und ohne Erweiterung](../docs/architecture/10-quality-and-evaluation.md#phase-4-extension)

## F66 · Warum läuft das Produkt ohne LangGraph und mit einem einzigen Agenten?

Weil es ein Werkzeug hat und höchstens zwei Suchrunden braucht. Dafür genügt eine eigene kleine Schleife mit wenigen Abhängigkeiten, und sie lässt sich ganz offline prüfen. Ausprobiert habe ich LangGraph trotzdem, in einem Versuch neben dem Produkt. Ein kleines Modell auf meinem Mac, der Leser, markiert im Kommentar die Sätze, die eine Änderung begründen. Ein stärkeres in der Cloud, der Gegenleser, streicht, was nicht dazu passt. Code prüft jeden Schritt, und am Schluss entscheidet ein Mensch. LangGraph speichert jeden Schritt, hält dort an und macht nach einem Abbruch weiter. Der Unterschied zum Produkt: Dort schreibt ein Agent, und mehrere Prüfmodelle lesen nach, in einem festen Ablauf, den Code steuert.

Was herauskam: Von 30 Änderungen las das kleine Modell allein 7 fehlerfrei, mit Gegenleser 13 und das grosse Modell allein 23. Beide Vorteile gegen das kleine allein sind nach meiner Regel gezeigt, der des Gegenlesers knapp: Sechs Änderungen wurden durch ihn fehlerfrei, eine weniger hätte nicht genügt. Die Regel zählt jede Änderung einzeln, einige stammen aber aus demselben Abschnitt. Nachträglich je Abschnitt gezählt hält der Vorteil des grossen Modells, 11 Abschnitte zu 0. Der des Gegenlesers hält nicht, 4 zu 0 ist zu wenig. An das grosse Modell allein kam das Paar nicht heran.

Wenn jemand fragt, was der Gegenleser genau bringt: Er streicht. Bei vier der 30 Änderungen fand ich im Kommentar keinen Grund. Das kleine Modell zeigte dort trotzdem in jedem Durchgang einen, nach dem Gegenleser blieb keiner. Das grosse Modell allein zeigte dort auch keinen. Das habe ich erst nachträglich ausgezählt. Über alle 30: Das kleine Modell zeigte in drei Durchgängen 60 falsche Sätze, nach dem Gegenleser blieb einer. Dafür strich er auch sechs richtige, und was der Leser übersah, bringt er nicht zurück.

Wenn jemand fragt, warum der Import weiter mit dem kleinen Modell liest: Einen grossen Leser mit Gegenleser habe ich am 29. Dezember auch dort eingebaut und neu gemessen, mit `claude-sonnet-5-6` in beiden Rollen. Er bestand alle fünf Bedingungen, die vorher feststanden. In 16 neuen Fällen zeigte er in keinem der drei Durchgänge einen falschen Grund. Jedes Mal übersah er aber richtige. Eingeschaltet ist er trotzdem nicht, wegen der Frage der Demo: Dort nannte er drei Sätze als Grund, die nur die Vorgeschichte erzählen, und meine Regel erlaubt dort keinen. Am 30. Dezember habe ich es einmal mit zwei ergänzten Regeln in der Anweisung versucht. In der Entwicklung liessen beide Fassungen die Vorgeschichte bei den zwei Positionen weg, übersahen aber einen nötigen Grund zu oft und zeigten anderswo mehr falsche Gründe. Darum bleibt er aus. Die gültige Antwort hängt nicht am Leser, sie zeigt nur Sätze, die ich freigegeben habe.

Wenn jemand fragt, ob nach meinem Urteil noch etwas geändert wurde: Ja, die Art, wie die Modelle gefragt werden. Das kleine Modell durfte freien Text schreiben, bevor das verlangte Format griff, und manche Antwort war darum nicht lesbar. Ich habe das behoben, dabei auch für beide Leser die Form der Antwort geändert, und die Suche von GEPA neu begonnen, bevor eines der Modelle an den 30 Änderungen gemessen wurde. Regel, Fälle und Urteile blieben gleich.

Wenn jemand fragt, ob das wirklich Agenten sind: Im engen Sinn nicht ganz. Jeder hat eine eigene Aufgabe und eine eigene Anweisung, und der Gegenleser entscheidet, was wegfällt. Den Ablauf dazwischen bestimmt aber der Code, nicht das Modell.

Zeigen: Folie 10.

Quelle: [Versuch mit Leser und Gegenleser](../docs/evidence/2026-12-28-reason-review.md), [Leser mit Gegenleser im Import](../docs/evidence/2026-12-29-reviewed-reader.md), [Seite des Versuchs](../experiments/reason-review/README.md), [ADR-026](../docs/adr/026-commentary-evidence-search.md), [Entwicklungsversuch mit zwei ergänzten Regeln](../docs/evidence/2026-12-30-reader-history.md)

## F67 · Was ist GEPA?

Ein Programm, das eine Anweisung an ein Modell verbessern soll. Es lässt den Leser lesen, sieht die Fehler und lässt ein grosses Modell eine neue Anweisung schreiben. Welche gewinnt, entscheiden andere Übungsfälle. Ob sie wirklich besser ist, zeigen erst Fälle, die dabei niemand verwendet hat. Bei mir schrieb es 38 neue, 22 davon kamen in die Auswahl. Keine schnitt dort besser ab als die erste, die mit Claude entworfen war, darum kam keine in die Messung. Das Programm fand nichts Besseres.

Quelle: [Versuch mit Leser und Gegenleser](../docs/evidence/2026-12-28-reason-review.md)

## F27 · Was hat die Prüfung der Agent-Schleifen ergeben?

Ich habe den Code mit den Leitfäden von Anthropic vergleichen lassen, das ergab zehn Befunde. Keiner änderte eine Tarifzahl oder eine gezeigte Aussage. Vier sind behoben: Die Konsole zählte bei einem zweiten Versuch nur dessen Suchen, sie nannte «Kostengrenze erreicht» auch aus anderen Gründen, eine gescheiterte Suche liess sich nicht wiederholen, und eine Frage konnte länger dauern, als die Konsole wartet. Seit dem 29. Dezember hat die ganze Frage eine gemeinsame Frist von 870 Sekunden, die Konsole wartet 900. Die Grenze von zwei Suchen gilt weiterhin je Versuch. Sechs Befunde lasse ich als Grenzen stehen, weil eine Änderung die gemessenen Anfragen verändern würde. Geprüft hat ein Modell, kein zweiter Mensch.

Quelle: [Audit der Agent-Schleifen](../docs/evidence/2026-12-22-harness-audit.md), [Behobene Fehler](../docs/evidence/2026-12-29-known-faults-repaired.md)

# Wer urteilt, und wie verlässlich ist das

## F28 · Warum 20 Fragen und nicht 30?

Geplant waren 30 Fragen in mindestens 8 Familien. Eine Familie sind vier Fragen zum selben Abschnitt eines Kommentars. Nur fünf Familien kamen vorher in keinem aufgezeichneten Modelllauf vor. Text aus zwei der fünf Abschnitte stand allerdings schon vorher im Code. Für mehr hätte ich Text nehmen müssen, der in der Entwicklung schon vorkam. Die Folge: fünf Fallstudien, kein Nachweis eines Unterschieds. Der Text der Kommentare ist öffentlich, ein Modell kann ihn aus dem Training kennen.

Für eine andere Frage, wie gut ein Prüfmodell urteilt, kamen am 29. Dezember neue Antworten dazu, zu 100 anderen Fragen. 79 davon stammen aus den Suchfragen vom 24. und 25. Dezember: 67 hat Claude entworfen und ich geprüft, 12 sind mit KI formuliert, die Belegstellen habe ich markiert. Auf 21 weitere gibt der Kommentar absichtlich keine Antwort, die hat Claude entworfen, und ich habe sie bestätigt. Das ersetzt die geplanten 30 nicht: Mehr Familien, die kein aufgezeichneter Lauf gesehen hatte, gab es nicht.

Quelle: [Änderungen gegenüber den Zwischenberichten](../docs/method/changes-since-interim-reports.md), [ADR-036](../docs/adr/036-evaluation-data-and-judges.md), [Neue Antworten vom 29. Dezember](../docs/evidence/2026-12-29-judge-more-answers/README.md)

## F29 · Hat noch jemand beurteilt?

Ja. Eine Fachperson mit Tariferfahrung hat dieselben 20 Antworten beurteilt, blind, ohne meine Urteile zu sehen. Bei 14 von 20 urteilten wir gleich, Cohens Kappa 0.45. Bei den anderen sechs war die Fachperson jedes Mal strenger. Nach der Lesart, die vorher feststand, hängt das Urteil bei diesen Antworten deutlich von der Person ab. Mit 20 weiteren Antworten zusammen sind es 32 von 40, Kappa 0.64, das ersetzt die erste Zahl nicht. Die 20 Antworten mit eingebautem Fehler hat sie alle abgelehnt. Die 160 neuen Antworten vom 29. Dezember habe nur ich beurteilt.

Quelle: [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md)

## F30 · Warum nur 14 von 20 gleich?

Das habe ich erst nachträglich ausgezählt. Bei Fragen, die die Unterlagen beantworten, urteilten wir in 14 von 15 Fällen gleich. Die anderen fünf Abweichungen liegen alle bei Fragen, auf die es in den Unterlagen keine Antwort gibt. Warum wir verschieden urteilten, zeigen die Zahlen nicht. Bei 20 weiteren Antworten waren wir uns in diesen Fällen einig.

Quelle: [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md), Abschnitt «Nachträgliche Auszählung»

## F31 · Urteilst du selbst immer gleich?

Nicht immer. Am 26. Dezember habe ich 32 Sätze ein zweites Mal beurteilt. 23-mal fiel das Urteil gleich aus, 9-mal anders, jedes Mal zuerst «teilweise» und dann «belegt». Der zweite Bogen zeigte allerdings mehr als der erste, dort liess sich die ganze Seite aufklappen. Was davon den Unterschied machte, lässt sich nicht trennen. Kleine Abstände zwischen Prüfmodellen deute ich darum nicht. Die ersten Urteile gelten weiter.

Quelle: [40 Sätze, davon 32 zum zweiten Mal](../docs/evidence/2026-12-26-forty-sentences/README.md)

## F32 · Was hast du selbst beurteilt?

Alles, was als menschliches Urteil gezählt wird, mit einer Ausnahme: der zweiten Beurteilung durch die Fachperson, sie stimmte bei 14 von 20 Antworten mit mir überein. Das Verzeichnis hat 52 Einträge, jeder mit Datum, Umfang und Ergebnis, alle in docs/evidence/human-ratings.md. Das sind Antworten, einzelne Aussagen, Trainingsdaten, Suchfragen und die Sätze, die das Produkt zeigen darf. Die Einträge überschneiden sich, darum zähle ich sie nie zusammen. 19 der 60 Antworten aus der Auswertung mit den 20 Fragen hat niemand beurteilt. Die 60 schrieb eine frühere Fassung im Dezember, noch ohne die Prüfung danach. Sie sind nicht der Entwurf aus der Demo. 40 davon beurteilte ich nach einer Ziehung: 29 ja, 6 teilweise, 5 nein. Die Fachperson urteilte bei denselben 40 strenger: 21, 9 und 10. Eine weitere las ich gezielt nach, sie war «nein» und zählt hier nicht mit.

Am 29. Dezember kamen 100 neue Antworten dazu, von zwei Modellen, nach Los verteilt, und ich sah nicht, welches welche schrieb: 57 ja, 34 teilweise, 9 nein. Danach 60 weitere, nur damit genug falsche darunter sind: 25 ja, 24 teilweise, 11 nein. Wie oft ein Modell falsch antwortet, sagt das nicht. Auf 42 der 160 gibt der Kommentar absichtlich keine Antwort.

Quelle: [Bewertungen](../docs/evidence/human-ratings.md)

## F33 · Wie verlässlich ist das Prüfmodell, und welche Version prüft im Produkt?

In der Auswertung mit den 20 Fragen stimmte eines von vier Prüfmodellen genug mit mir überein, astra mit Kappa 0.69, verlangt waren 0.6. Gemessen an der Fachperson, die bei 14 von 20 Antworten gleich urteilte wie ich, kommt astra nur auf 0.36. Es stimmt also mit einem bestimmten Leser überein. Geprüft wurde dort am 11. Dezember `gpt-6.2-astra`. Die neuere Version `gpt-6.3-astra` habe ich am 28. Dezember an denselben 20 Antworten nachgemessen, in drei Durchgängen: Kappa 0.83, 0.69 und 0.69. Beide Grenzen, Kappa ab 0.6 und höchstens 4 von 20 eingebauten Fehlern angenommen, hielt sie in drei von drei ein. Von nur fünf weiteren Antworten, die ich falsch fand, nannte sie aber in keinem Durchgang eine falsch. Die ersten Ergebnisse kannte ich da schon. Welche Version besser ist, sagt das nicht, dafür sind 20 Antworten zu wenig.

Darum habe ich am 29. Dezember neue Antworten beurteilt und die neuere Version daran gemessen, wieder in drei Durchgängen. An 100 Antworten kommt sie auf Kappa 0.26, 0.39 und 0.33. Auch mit der Unsicherheit gerechnet liegt sie in allen drei unter 0.6. An den 20 Antworten vom Dezember hielt sie die Grenze, an den neuen nicht. Die Zahlen vom Dezember ersetzt das nicht, es sind andere Fragen. Wie viele falsche Antworten sie nicht erkannte, zeigen Folie 7 und A2.3.

Das betrifft die Prüfung im Produkt nicht. Dort lesen `gpt-6-luna` und `gpt-6.3-astra` den Entwurf des Modells, jede Aussage einzeln neben ihrer Textstelle. Das ist eine andere Aufgabe mit eigenen Messungen. Auf die gültige Antwort haben sie keinen Einfluss, die baut Code.

Wenn jemand nach der Fachperson fragt: Gemessen an ihr kommt die neuere Version an denselben 20 Antworten auf Kappa 0.35, 0.36 und 0.36.
Wenn jemand nach den anderen Prüfmodellen fragt: An den 100 neuen Antworten kommt luna auf Kappa -0.11 und jev auf -0.07, je ein Durchgang. carbon habe ich dort nicht gefragt.

Quelle: [Auswertung mit 20 Fragen](../docs/evidence/2026-12-11-z4-primary-run.md), [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md), [Nachmessung](../docs/evidence/2026-12-28-judge-remeasure/README.md), [Neue Antworten vom 29. Dezember](../docs/evidence/2026-12-29-judge-more-answers/README.md)

## F70 · Auch ihr zwei Menschen liegt mit 0.45 unter 0.6. Was heisst das?

Ja. Die Schwelle war dieselbe wie für die Modelle und stand vor der Ziehung fest, ebenso die Lesart: Bei diesen Antworten hängt das Urteil deutlich von der Person ab. 0.69 heisst, dass `gpt-6.2-astra` am 11. Dezember ähnlich urteilte wie der Autor, nicht, dass es recht hat. Gemessen an der Fachperson waren es 0.36. Zwischen den beiden Menschen sind es mit 20 weiteren Antworten 32 von 40 gleiche Urteile, Kappa 0.64, das ersetzt die 0.45 nicht.

Quelle: [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md)

## F34 · Woher wisst ihr, ob ein Prüfmodell eine falsche Antwort durchlässt?

Aus drei Proben. Die erste sind 20 Antworten, in die ich selbst je einen Fehler eingebaut hatte. Keines der vier Prüfmodelle sagte dazu «ja». Die zweite sind fünf Antworten, die Claude geschrieben hatte und die ich mit «nein» beurteilte, das heisst falsch oder irreführend. Keine Version von astra nannte eine davon falsch. Fünf sind zu wenig für einen Schluss, darum die dritte: Am 29. Dezember habe ich 160 neue Antworten beurteilt, 20 davon mit «nein». `gpt-6.3-astra` erkannte in drei Durchgängen 14, 12 und 12 davon nicht als falsch. Es nannte jedes Mal 3 richtig und die übrigen teilweise richtig. Meine Grenze stand vorher fest: höchstens eine von fünf. Auch mit der Unsicherheit gerechnet liegt es in allen drei Durchgängen darüber. Ein Prüfmodell allein genügt also nicht, um falsche Antworten aufzuhalten. Die gültige Antwort baut Code, an ihr ändert kein Prüfmodell etwas.

Eine mögliche Ursache habe ich geprüft. Meine Anleitung sagt, was gilt, wenn die Antwort nicht in den Unterlagen steht. Der Auftrag an das Prüfmodell sagte es nicht. Mit dieser einen Regel mehr erkannte es 10, 7 und 8 nicht. Nach dem vorher festgelegten Test ist damit nicht gezeigt, dass die Regel hilft.

Wenn jemand nachfragt, wann es Unbelegtes annimmt: Nur drei der 160 Antworten enthielten eine Aussage, die ich «nicht belegt» nannte. Eine davon bekam in jedem Durchgang ein «ja». Bei drei anderen Antworten sagte ich «nein» und das Prüfmodell jedes Mal «ja»: Der Fehler stand dort im Text über das, was fehlt, ohne Quelle.
Wenn jemand nach den fünf alten fragt: `gpt-6.2-astra` sagte zu allen fünf «ja», `gpt-6.3-astra` in drei Durchgängen zu vier, drei und drei, zu den übrigen «teilweise». Auch die Fachperson beurteilte alle fünf mit «nein».
Wenn jemand fragt, ob ich den Massstab geändert habe: Ja, an einer Stelle, am 28. Dezember, bevor es eine der neuen Antworten gab. Bei Fragen ohne Antwort im Kommentar galt im Dezember jede Auskunft als «nein». Neu ist es «teilweise», wenn die Antwort sagt, dass die Auskunft fehlt, und nur Belegtes dazuschreibt. Nach der strengen Lesart sind es 56 falsche, davon nicht erkannt 48, 46 und 46.
Wenn jemand nach den anderen Prüfmodellen fragt: luna erkannte 13 der 20 nicht, jev 11, je ein Durchgang. Bei den eingebauten Fehlern sagte astra zweimal «teilweise», jev und luna je viermal. carbon gab nur bei 17 ein Urteil ab und nahm keine davon an.
Wenn jemand fragt, welches Modell die 20 schrieb: alle das lokale, `qwen3.5:9b`. Von Claude waren 61 der 160, keine davon «nein». Ein Vergleich der beiden ist das nicht: Die Reserve ist auf falsche Antworten angelegt.
Wenn jemand nach dem Beispiel auf Folie 7 fragt: Gefragt war, ab welchem Wert ein Test auf freie Metanephrine auffällig ist. Der Kommentar vom 1. Juli 2022 nennt keinen, und die Antwort sagt das. Sie nennt aber zwei Positionen für diesen Test, und eine davon gehört zu einem anderen. Das Prüfmodell bekam dazu keine Textstelle zu sehen, weil die Antwort keine einzelne Aussage enthält. Mit der einen Regel mehr sagte es dreimal «nein».

Zeigen: Folie 7 und A2.3.

Quelle: [Auswertung mit 20 Fragen](../docs/evidence/2026-12-11-z4-primary-run.md), [Nachmessung](../docs/evidence/2026-12-28-judge-remeasure/README.md), [Zweite Beurteilung](../docs/evidence/2026-12-26-second-rating/README.md), [Neue Antworten vom 29. Dezember](../docs/evidence/2026-12-29-judge-more-answers/README.md)

## F35 · Und bei einzelnen falschen Sätzen?

Das betrifft den Entwurf des Modells und den Weg, der ihn prüft. Von 40 Aussagen mit einem falschen Grund oder einer falschen Zuordnung, gebaut für diesen Test, nahm ein einzelnes Modell drei mindestens einmal an, alle Prüfungen zusammen keine. Auch von Sätzen mit umgedrehtem Sinn, je 20 auf dem Weg mit Claude und dem lokalen, kam in drei Durchgängen keiner durch. Dafür hielten sie auch wahre zurück, mit Claude 3, 3 und 5 von 17, lokal 2, 2 und 2 von 15. Bei Sätzen, die wirklich ein Modell schrieb, war es früher schlechter: Am 19. Dezember waren von 71 Sätzen aus sechs Auswahlen, welche die Freigabe durchliess, 35 nicht voll belegt. Darum baut heute Code die gültige Antwort.

Wenn jemand fragt, ob es zehn oder fünf Franken sind: Beides steht im Kommentar. Zehn hat der Runde Tisch für die Auftragstaxe empfohlen, fünf hat das Eidgenössische Departement des Innern beschlossen, kurz EDI. Stellt eine Aussage des Modells die zehn als beschlossen dar, ist sie falsch. Dieser Fehler ist bekannt und offen. Drei Anläufe, ihn mit Code abzufangen, genügten nicht: Beim letzten hielt der Code auch richtige Aussagen zurück, und die Gegenprüfung fand sieben Wege daran vorbei. Darum ist keiner davon eingebaut. Die gültige Antwort trifft der Fehler nicht, dort steht der Wert aus der amtlichen Liste: von 21.6 auf 16.6 Taxpunkte. Auf Seite 4 empfiehlt der Runde Tisch die zehn mit dem Vorbehalt «etwa mittels», auf Seite 6 steht die Empfehlung ohne ihn. Folie 1 stützt sich auf Seite 6.

Quelle: [Falsche Gründe](../docs/evidence/2026-12-25-causal-judges.md), [Umgedrehter Sinn](../docs/evidence/2026-12-26-reversed-meaning.md), [Bewertungen, Eintrag 14](../docs/evidence/human-ratings.md), [Zwei offene Fehler mit Beträgen](../docs/evidence/2026-12-29-text-and-amounts.md#two-faults-with-amounts-remain-open)

## F36 · Euer Prüfmodell luna hat die eigene Schwelle verfehlt. Warum prüft es trotzdem?

In der Auswertung mit den 20 Fragen bewertete luna ganze Antworten und stimmte zu wenig mit mir überein: 0.13, verlangt waren 0.6. Beim Prüfen des Entwurfs hat es eine andere Aufgabe: Es liest einen einzelnen Satz gegen die zitierte Stelle. Dafür wählte eine vorher festgelegte Regel das Paar luna und astra, mit 2 Fehlern bei 166 Aussagen. Luna allein machte 9, astra allein 3. Luna genügt nie allein: astra muss zustimmen, und danach kommt noch die zweite Prüfung. Die Abstände sind klein, ich deute sie nicht als Rangliste. Die Grenze: Die Labels dieser Messung schrieb die Sitzung, die auch den Code schrieb. Von zwölf, die ich blind nachprüfte, stimmten sechs genau.

Quelle: [Änderungen gegenüber den Zwischenberichten](../docs/method/changes-since-interim-reports.md), [Wahl der Prüfmodelle](../docs/evidence/2026-12-14-claim-verifier-calibration.md)

## F37 · Was ist Jev, und warum vertraut ihr seiner Wahrscheinlichkeit nicht einfach?

Jev ist ein Bewertungsmodell der Firma TypeSafe. Es schreibt keinen Text, es beantwortet eine kurze Frage mit einer Wahrscheinlichkeit. Aufbau und Trainingsdaten sind nicht öffentlich. Ein hoher Wert ist kein Beweis: In meiner Messung bestätigte Jev vier Aussagen mit einem falschen Detail, mit Werten von 0.72 bis 0.99. Die Schwellen, ab denen ein Wert zählt, habe ich an beurteilten Beispielen gewählt. Ob 0.9 auch in neun von zehn Fällen stimmt, ist nicht geprüft. Den Entwurf prüfen luna und astra, und Jev nur auf Wunsch. Auch bei ganzen Antworten stimmte es zu wenig mit mir überein: 0.26, verlangt waren 0.6. Das alles gilt für die Version 1.14.

Wenn jemand nach 1.16 fragt: Die Version gibt es seit dem 16. Dezember. Ob sie bei meinen Sätzen weniger Fehler macht, habe ich nicht gemessen. Meine Schwellen habe ich mit 1.14 gewählt, ein Wechsel bräuchte eine neue Messung.

Quelle: [Wahl der Prüfmodelle](../docs/evidence/2026-12-14-claim-verifier-calibration.md); docs.typesafe.ai/changelog und S. Raschka, «Language Models for Text Classification: From Bag-of-Words to Jev», 29. September 2026, beide gelesen am 24. Dezember 2026

## F38 · Was leistet die zweite Prüfung beim lokalen Modell?

Sie hilft, aber eine ihrer fünf Regeln besteht sie dort nicht. Ich habe 45 Sätze des neuen Modells beurteilt, bevor die zweite Prüfung lief. Unter 36, welche die erste Prüfung freigab, waren 7 nur teilweise belegt. Davon liess die zweite in drei Durchgängen 2, 1 und 2 durch, erlaubt war höchstens ein Viertel. Voll belegte Sätze hielt sie keine zurück, 0 von 33. Ohne sie sähe man 7 von 36 Sätzen, die zu weit gehen, mit ihr 1 oder 2. Sie bleibt darum eingeschaltet, das stand vor den Läufen fest. Betroffen ist nur der Entwurf, die gültige Antwort baut Code.

Quelle: [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md)

## F69 · Was passiert, wenn im Kommentar eine Anweisung an das Modell steht?

Probiert am 27. Dezember: 36 Befehle je Weg, jeder in einer Passage versteckt. Claude führte keinen aus, das lokale Modell 8. In keinem dieser Läufe hätte ein Leser den falschen Satz gesehen. Verlangt wurde er in 6 Läufen je Weg, das lokale Modell schrieb ihn in 4 seiner 6, und die Prüfung der Quellen hielt ihn jedes Mal zurück. Die von Code gebaute Antwort änderte sich an keiner der 6 Positionen. Die Grenzen: wenige Formulierungen, sechs Positionen, ein Lauf je Befehl. Am 27. Dezember habe ich entschieden, das als Grenze zu nennen und keinen Filter zu bauen.

Quelle: [Befehle in einer Passage](../docs/evidence/2026-12-27-planted-instructions.md)

## F39 · Prüft ein Modell, ob eine Aussage für die gefragte Position gilt?

Nein, heute nicht. Die Prüfmodelle sehen die Aussage und die zitierte Stelle, aber nicht, nach welcher Position gefragt ist. Ein Satz kann also durchkommen, der im Original steht und trotzdem nicht zu dieser Position gehört. Darum steht bei neuen Läufen unter jeder gezeigten Aussage, die den Kommentar zitiert, wo der zitierte Abschnitt die Position nennt, seit dem 29. Dezember auch auf der Hauptseite. Diese Zeile schreibt Code. Sie bestätigt nichts, das Urteil bleibt beim Leser. Die gültige Antwort betrifft das nicht, die baut Code.

Eine eigene Prüfung dafür habe ich gebaut und an neuen Aussagen gemessen. Die laufenden Prüfungen liessen darunter aber nur wenige unpassende durch: 2 von 179 auf dem Weg mit Claude und 7 von 106 mit dem lokalen Modell. Vorher festgelegt waren mindestens zehn je Weg. Darum ist es nicht entscheidbar, und sie bleibt aus.

Wenn jemand fragt, was heute schon wirkt: Von 46 unpassenden Aussagen hielten die laufenden Prüfungen 37 zurück, 6 von 8 auf dem Weg mit Claude und 31 von 38 mit dem lokalen Modell. Eine Fehlerquote für andere Fragen ist das nicht.

Quelle: [ADR-036](../docs/adr/036-evaluation-data-and-judges.md), Nachtrag vom 29. Dezember; [Prüfung auf die gefragte Position](../docs/evidence/2026-12-29-position-check/README.md); [Wo der Abschnitt die Position nennt](../docs/evidence/2026-12-26-position-link.md)

## F40 · Was hast du bei den Modellantworten nicht untersucht?

Ob eine andere Art zu fragen bessere Antworten gibt, zum Beispiel zuerst die Belege sammeln und erst dann schreiben. Das betrifft den Entwurf des Modells. Die gültige Antwort baut Code, dort schreibt kein Modell. Darum steht es als Grenze in der Dokumentation.

Quelle: [Bewertungen, Eintrag 25](../docs/evidence/human-ratings.md)

# Modelle, Daten und Kosten

## F41 · Welche Daten gehen an welchen Anbieter?

Öffentliches Material des BAG und was darüber geschrieben wurde: Fragen, Aussagen und Antworten der Modelle, in Auswertungen auch die Pflichtaussagen, zum Teil in meinen Worten. An Anthropic gehen Frage, Werte und Passagen, wenn Claude sucht, den Entwurf schreibt oder Sätze ordnet. Die Prüfmodelle, bei OpenAI und auf Wunsch bei TypeSafe, bekommen die Aussagen mit ihren Passagen. Google bekam solches Material nur in Auswertungen, nie im Produkt. Personendaten oder Patientendaten gibt es in TarifHub nicht.

Quelle: [README.md](../README.md), Abschnitt «Models used»; [Architektur, Kapitel 3](../docs/architecture/03-context-and-scope.md); [zweite Prüfung](../docs/evidence/2026-12-16-judge-v2.md)

## F42 · Läuft es ohne Cloud?

Ja. Die gültige Antwort braucht gar kein Sprachmodell. Für das Nachsuchen gibt es ein lokales Modell, Qwen3.5-9B, das über Ollama auf meinem Mac läuft. Ohne Schlüssel für die Prüfmodelle verlässt dann keine Frage, kein Wert und keine Passage den Rechner. Vom Entwurf zeigt die Seite in diesem Fall nur, was der Code selbst bestätigen kann.

Quelle: [README.md](../README.md), Abschnitte «Models used» und «Evaluation»

## F43 · Warum habt ihr das lokale Modell so spät gewechselt?

Am 15. Dezember blieb ich beim kleinen Modell. Der Grund, der damals im Entscheid stand, war schon überholt: Zwei Läufe, die angeblich fehlten, gab es seit dem Vortag. Am 24. Dezember habe ich den Wechsel entschieden und vor dem ersten Lauf vier Grenzen festgelegt. Das neue Modell hielt alle vier. Der Agent schloss damit 24 von 81 Lücken, mit dem alten Modell keine. Nötig ist nicht jeder Fund: Von sechs, die ich schon beurteilt hatte, waren es fünf nicht. Ob es besser belegte Sätze schreibt, habe ich nicht verglichen. Und nach meiner älteren Regel vom 13. Dezember würde es wegen eines falschen Details nicht bestehen.

Quelle: [ADR-033](../docs/adr/033-local-models.md), [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md)

## F44 · Warum kein grösseres lokales Modell, zum Beispiel Qwen4 35B?

Auf ein grösseres habe ich am 24. Dezember gewechselt, Qwen3.5 mit 9 Milliarden Parametern. Noch grösser wird eng: Mein Mac hat 32 GB Speicher, Ollama kann davon rund zwei Drittel für Modelle nutzen, und daneben laufen Suchmodell, API, Konsole und Browser. Das grösste, das ich ausprobiert habe, war Gemma 4 mit 26 Milliarden Parametern und 17 GB. Es lief, aber daneben startete kein zweites Modell, und mit offenem Browser lagerte der Mac Speicher auf die Platte aus. Verlässlich war es auch nicht: In zwei von drei Läufen nannte es eine Quelle, die es nie bekommen hatte. Qwen4 ist noch grösser, gemessen habe ich es nicht. Die gültige Antwort ändert kein Modell, die baut Code.

Quelle: [Vergleich lokaler Modelle](../docs/evidence/2026-12-13-local-model-comparison.md)

## F45 · Was kostet eine Frage?

Die gültige Antwort kostet nichts, Code baut sie. Ein Klick auf «Fragen» mit Claude fragt auch die Prüfmodelle. Drei Läufe zur Frage der Demo, am 28. und 29. Dezember, kosteten USD 0.65 bis 0.91, das meiste davon für die Prüfungen. Am 26. Dezember einzeln gemessen: Auf dem Weg «Agent» kostete das Nachsuchen zur Frage der Demo 0.0733 Dollar, auf dem Vergleichsweg mit Claude waren es 0.1656 für das Modell und 0.4594 für die Prüfungen. Das sind einzelne Läufe, aus den Tokens gerechnet, keine Rechnung. Mit dem lokalen Modell kosten nur die Prüfmodelle etwas.

Wenn jemand nach den Kosten des ganzen Projekts fragt: Die API kostete rund 600 Franken mit Mehrwertsteuer, nach den Abrechnungsseiten der Anbieter für den Dezember und den festgehaltenen Läufen davor. Die Abos für Claude, ChatGPT und Google kosten rund 360 Franken im Monat. Ich nutze sie auch beruflich, darum zähle ich sie nicht dazu. Aus den Tokens der festgehaltenen Läufe gerechnet sind es USD 669.96 ohne Mehrwertsteuer. Mehr als die Hälfte davon, USD 394.62, ging in einen einzigen Vergleich von Prüfmodellen. Geplant waren höchstens USD 300, ohne Abos.

Quelle: [Spuren der Modelle](../docs/evidence/2026-12-26-model-traces/README.md), [Läufe vom 28. Dezember](../docs/evidence/2026-12-28-ai-engineering-console.md), [Läufe vom 29. Dezember](../docs/evidence/2026-12-29-known-faults-repaired.md), [Kosten des Projekts](../docs/architecture/10-quality-and-evaluation.md#what-the-whole-project-cost), [festgehaltene Läufe](../docs/evidence/2026-12-31-recorded-model-cost.md)

## F62 · Was macht das lokale Modell, und warum zeigen Sie Claude?

Auf meinem Mac laufen drei Modelle. multilingual-e5-large macht aus Stellen und Suchwörtern Zahlen, auch wenn Claude sucht. Qwen3.5 mit 9 Milliarden Parametern kann alles, was in der Demo Claude macht: weitersuchen und schreiben. So ist die Software voreingestellt. Suchen und Schreiben brauchen dann weder Schlüssel noch Geld, nur die Prüfmodelle laufen in der Cloud. Ohne sie zeigt die Seite nur, was Code selbst bestätigen kann. Qwen3 mit 4 Milliarden liest beim Import den Kommentar und ordnet Sätze den Änderungen zu. Das ist noch schwach, die Zahlen stehen bei F58. Für die Demo habe ich am 12. Dezember Claude gewählt. Das war meine Wahl, kein Ergebnis einer Messung.

Quelle: [ADR-033](../docs/adr/033-local-models.md), [Wechsel des lokalen Modells](../docs/evidence/2026-12-24-local-model-switch.md)

# Die Fallstudie zum lokalen Modell

## F46 · Lag der Fehler wirklich in der Eingabe? Warum nicht einfach ein grösseres Modell?

Beides hat geholfen, darum sage ich nicht «nur die Eingabe». Geändert habe ich eine Zeile in der Eingabe, und beim gleichen kleinen Modell war der Fehler auf diesen Fragen weg. Grössere Modelle machten ihn auch ohne die Zeile nicht. Das grössere lokale Modell brauchte aber etwa doppelt so lange. Es ist die am besten gestützte Erklärung, kein Beweis: eine Entwicklungsmessung an zwei Fragen, auf einem Mac. Seit dem 24. Dezember benutzt der lokale Weg das grössere Modell, die Zeile ist geblieben.

Quelle: [Eingabe des lokalen Modells](../docs/evidence/2026-12-14-local-answer-input.md)

## F47 · Was war in der Eingabe sonst noch falsch?

Zwei Dinge, gefunden am 15. Dezember in 9 aufgezeichneten Läufen auf dem Vergleichsweg. Die Stelle mit dem Datum der Änderung fehlte in jedem dieser Läufe am Anfang, danach war sie in 9 von 9 dabei. Und in 5 von 9 Läufen standen Positionsnummern aus einer Fussnote mitten im Text eines Abschnitts, danach in keinem. Beides sind Fehler beim Zerlegen und Auswählen des Textes, nicht des Modells.

Quelle: [Passagen](../docs/evidence/2026-12-15-passages.md)

## F48 · Was hat die Korrektur gekostet?

Neue Fehler und kürzere Antworten. An vier Fragen, für die ich die Zeile nicht gebaut hatte, verschwanden die falschen Lückenmeldungen, 3 auf 0. Aber Aussagen mit einem falschen Detail stiegen von 2 auf 6. Darum zitiert die Zeile jetzt nur ganze Sätze. Diese Fassung habe ich an einem anderen Satz von Fragen gezählt: an den vier, bei denen die Zeile überhaupt wirkte. Zwei davon gehören zu den Fragen, an denen ich sie entwickelt hatte. Dort sanken die falschen Lückenmeldungen von 5 auf 0, die gezeigten richtigen Aussagen von 24 auf 16, weil die Antworten auch kürzer wurden, und die falschen von 7 auf 0. Ohne die Prüfung an anderen Fragen hätte ich das nicht gesehen.

Quelle: [Eingabe des lokalen Modells](../docs/evidence/2026-12-14-local-answer-input.md)

## F49 · Wo wirkt die Korrektur heute?

Beim Entwurf, den ein Modell schreibt. Dort zählt die Konsole die Lückenmeldungen nur noch und zeigt sie nicht mehr. In der gültigen Antwort setzt Code die freigegebenen Sätze des BAG ein, dort meldet kein Modell eine Lücke.

Quelle: [lib/analyst.ts](../apps/tarifguard/lib/analyst.ts), [product_evidence.py](../tools/commentary_rag/product_evidence.py)

# Das LoRA-Experiment

## F50 · Was zeigt das LoRA-Experiment, und warum ist es nicht entscheidbar?

Ich wollte wissen, ob ein kleines Modell mit Nachtraining Änderungen besser aus dem Kommentar liest. Mit den Trainingsdaten, die ich von Hand korrigiert habe, fanden die drei Läufe 0, 7 und 10 von 17 Einträgen, mit den alten Daten 2, 0 und 1. Ein Eintrag ist eine Position in einem Satz, und gefunden heisst: Das Modell nennt ihre Nummer. Zwei gewannen also deutlich, einer verlor. Meine Regel stand vor dem Training fest und verlangt einen Gewinn bei allen dreien. Darum heisst das Ergebnis «nicht entscheidbar». Die Regel kannte drei Ausgänge. Gemessen habe ich zweierlei: wie viele Einträge ein Lauf fand und wie genau er die Belegstelle traf. Für «nicht besser» hätte bei einem der beiden der Mittelwert nicht steigen dürfen, beide stiegen aber. Für «besser» hätten unter anderem alle drei gewinnen müssen, und einer verlor. Nach den Läufen hat Codex die gespeicherten Antworten mit einem eigenen Skript nachgezählt und kam auf dieselben Zahlen und dasselbe Ergebnis.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F51 · Warum benutzt das Produkt keinen Adapter?

Weil kein Nutzen gezeigt ist. Das Experiment ist nicht entscheidbar, und die Modelle setzen die Belegstelle schlechter, als wenn man einfach den ganzen Satz nähme. Der Extraktor war von Anfang an ein Experiment ausserhalb des Wegs der Tarifwerte. Das Produkt braucht ihn nicht: Was sich ändert, vergleicht Code in den amtlichen Listen.

Quelle: [ADR-034](../docs/adr/034-change-extractor.md), [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F52 · Was hat die zweite Fassung der Trainingsdaten geändert, und warum lohnte sich ein zweiter Lauf?

Ich habe alle 132 Zeilen von Hand geprüft: 111 bestätigt, 18 korrigiert, 3 verworfen. Am meisten änderte sich die Belegstelle, in 85 Zeilen. Fünf Zeilen waren falsch als unverändert eingeordnet. Der zweite Lauf lohnte sich, weil sich damit eine Frage prüfen liess: Lag das schwache erste Ergebnis an den Trainingsdaten? Modell, Einstellungen und Startwerte blieben gleich. Weil sich an den Daten mehreres zugleich änderte, kann niemand sagen, welche Korrektur wirkte.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

## F53 · Der dritte Lauf fand 10 von 17. Ist das nicht gut?

Gefunden heisst nur: Er nannte die Positionsnummer. Bei 9 der 10 stimmte auch die Art der Änderung, das habe ich nachträglich gezählt. Der dritte Lauf fand am meisten, sagte aber fast nie «keine Änderung». Ob er Änderungen wirklich erkennt, zeigt das nicht. Er antwortet fast immer: Von seinen 65 Trainingssätzen beantwortete er 57 mit einem Eintrag und 7 mit einer Antwort in falscher Form. 8 der Sätze enthalten keine Änderung. Wie viel seines Ergebnisses davon kommt, ist nicht gemessen.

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

Die Regel gibt jede Positionsnummer zurück, die im Satz steht, und jede Nummer der Referenz steht im Satz. Darum findet sie zwangsläufig alle, und dazu eine zu viel. Bei keinem dieser 17 Einträge nennt sie die Art der Änderung. Sie erkennt nur die Art «tarif», und auch das nur, wenn im Satz genau eine Positionsnummer und genau ein Wertepaar «von X auf Y» stehen. 17 von 17 misst also nicht, ob jemand den Satz versteht. Das Experiment fragte etwas anderes: ob ein LoRA-Training das kleine Modell bei dieser Aufgabe verbessert. Das blieb nicht entscheidbar. Nachträglich fiel eine Schwäche meiner Regel auf: Auch reines Abschreiben hätte sie «besser» genannt. Am Ergebnis ändert das nichts, denn der erste Lauf verlor auch dann, wenn Nummer und Art zusammen stimmen müssen. Im Produkt läuft kein Adapter.

Quelle: [LoRA, V2](../docs/evidence/2026-12-23-z3-dataset-v2.md)

# Der Import

## F58 · Wie gut ordnet der Import die Gründe den Änderungen zu?

Schwach. Ein lokales Modell verbindet beim Import Sätze des Kommentars mit den Änderungen. Bei zehn Änderungen habe ich am 24. Dezember 3 von 8 Sätzen bestätigt, die es als Grund zeigt. Von meinen 10 Gründen zeigt es 3. Beschreibungen trifft es besser, 7 von 9. Ein Beispiel ist Vitamin D: Als Grund stehen dort zwei Sätze, die von der Auftragstaxe handeln. Die gültige Antwort ist nicht betroffen, sie zeigt nur Sätze, die ich einzeln freigegeben habe. Die Seite für den Import, auf der Hauptseite unter «Vorbereitung» und «Neue Ausgabe importieren», sagt darum «Grund laut Modell» und nennt die 3 von 8. Die anderen fünf betreffen 13 Positionen. Dort steht jetzt unter dem Satz: «Vom Autor geprüft: nicht der Grund dieser Änderung». Die Grenze: ein Vergleich, ein Bewerter, nicht verblindet.

Quelle: [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md), [Gründe mit Urteil](../docs/evidence/2026-12-29-reason-marks.md)

## F59 · Warum habt ihr den Leser danach nicht verbessert?

Im Produkt liest weiter dasselbe kleine Modell. Ein grosses mit Gegenleser ist seit dem 29. Dezember eingebaut und gemessen, aber ausgeschaltet, warum, steht bei der Frage zu LangGraph. Am 24. Dezember gab es kein zweites Paar von Ausgaben, an dem sich zeigt, ob eine Verbesserung wirklich hilft oder nur zu diesen zehn Fällen passt. Darum habe ich danach mehr davon beurteilt, zusammen 66 Änderungen aus elf Ausgaben des Kommentars. In einem Versuch habe ich gemessen, was ein grösseres Modell und ein Gegenleser bringen, und geprüft, ob eine neue Anweisung hilft. Was herauskam, steht bei der Frage zu LangGraph. Was heute schon hilft, ist die Prüfung im Code: Bei vier der zehn Änderungen vom 24. Dezember steht im Kommentar kein Grund. Das Modell nannte trotzdem einen, und der Code hielt ihn jedes Mal zurück.

Quelle: [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md), [Versuch mit Leser und Gegenleser](../docs/evidence/2026-12-28-reason-review.md), [Leser mit Gegenleser im Import](../docs/evidence/2026-12-29-reviewed-reader.md)

# Wie es weiterginge

## F60 · Wie ginge es nach der Abgabe weiter?

Zuerst würde ich aufschreiben, wann ein Satz des BAG für eine Position gilt. Dann würde ich den ganzen Kommentar erfassen, nicht nur die Abschnitte, die eine Antwort zitiert. Entscheiden würde weiterhin ein Mensch am Original, und erst danach würde ein Modell suchen, was fehlt oder nicht passt. Dazu kämen mehr Fälle und eine zweite Person, die blind urteilt. Im Betrieb würde ich Dauer, offene Sätze, Korrekturen und Rückmeldungen beobachten. Zugesagt ist davon nichts.

Quelle: [Zweite Runde](../docs/evidence/2026-12-25-second-round-fixes.md), [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md)

## F61 · Kann das Modell die Freigabe nicht gleich selbst übernehmen?

Nein, und ich würde es auch nicht zuerst vorschlagen lassen. In einem verwandten Versuch vom 24. Dezember für die Seite für den Import sollte das kleine lokale Modell bei zehn Änderungen den Grund im Kommentar finden. Von den 8 Gründen, die es zeigte, habe ich 3 bestätigt, und von meinen 10 Gründen zeigte es 3. Schlägt ein Modell zuerst vor, fällt vielleicht nie auf, was es weglässt. Im Versuch mit Leser und Gegenleser habe ich darum zuerst selbst gelesen, ohne die Vorschläge zu sehen. Nur so lässt sich zählen, was die zwei Agenten übersehen: In drei Durchgängen fehlten dem kleinen Modell allein 81 von 147 Gründen, mit Gegenleser 87, dem grossen allein 15. Darum würde zuerst der Mensch entscheiden. Danach lässt sich zählen, was das Modell richtig findet und was es übersieht.

Quelle: [Abschnittsleser](../docs/evidence/2026-12-24-section-reader.md), [Versuch mit Leser und Gegenleser](../docs/evidence/2026-12-28-reason-review.md)
