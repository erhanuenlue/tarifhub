# Drehbuch der Schlusspräsentation

Vortrag 12:00 Minuten, darin die Live-Demo mit 3:30. Danach folgen Fragen, die Antworten dazu stehen in [fragenliste.md](fragenliste.md).

So liest du dieses Blatt: Eingerückte Zeilen sprichst du. **Zeigen** und **Klicken** sind Anweisungen. Alle Zeiten sind geschätzt: vor dem Vortrag mit der Uhr proben.

## Vorbereitung

Das gehört nicht zu den 12:00.

### Am Abend davor

1. Starte den Mac neu.
2. Starte die API für den Weg mit Claude, im Ordner des Repositorys:

   ```bash
   TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=2 scripts/analyst --env-file .env start
   ```

3. Starte in einem zweiten Terminal die Konsole, im selben Ordner:

   ```bash
   (cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
   ```

4. Wärme auf, wie unten beschrieben, und geh die sechs Schritte der Demo einmal durch.
5. Beende beides mit Ctrl-C.

### Am Tag selbst

1. Schliesse das Netzteil an und beende alle Programme, die der Vortrag nicht braucht. Starte den Mac an diesem Tag nicht neu.
2. Starte API und Konsole früh, etwa 30 Minuten vor dem Vortrag. Das ist eine Reserve, keine gemessene Zeit.
3. Wärme auf. Das Beenden am Abend hat das geladene Suchmodell mitgenommen, darum braucht es das noch einmal.

### Aufwärmen

1. Warte, bis im Terminal der API «search model loaded» steht. Am 26. Dezember 2026 dauerte das etwa 11 s, beim allerersten Start 34 s. Steht dort «search model not loaded at start», stell die Frage im nächsten Schritt trotzdem: Sie lädt das Modell.
2. Öffne <http://127.0.0.1:3000/change-analyst>, wähle bei «Suchweg» **«Agent»** und klicke «Fragen». Warte, bis ganz unten «Suchentscheid des Agenten» ein Ergebnis zeigt. Dieser Schritt fragt Claude einmal und kostet etwas. «Einfache Suche» genügt nicht: Sie fragt kein Modell und zeigt darum nicht, ob Schlüssel und Anbieter antworten.
3. Kommt ein Fehler, starte die API noch einmal und beginne bei 1.
4. Öffne im zweiten Tab <http://127.0.0.1:3000/change-analyst/vergleichsarm/gespeichert/V02> und im dritten <http://127.0.0.1:3000/change-analyst/gespeichert/P04>. Der dritte ist die Reserve.
5. Lade die Seite der Demo einmal neu. Jetzt steht dort wieder das Formular mit «Einfache Suche».
6. Danach API und Konsole nicht mehr neu starten.

### Fenster

Die Demo braucht ein Fenster von 1280 mal 720 CSS-Pixeln. Das ist ein Bildschirm in Full HD, der Browser im Vollbild und auf 150 % vergrössert (⌘ und +). Stell das in allen drei Tabs ein.

## Folie 1 · 0:00 bis 0:10 · Titel

> Guten Tag, ich bin Erhan Ünlü. TarifHub ist ein Programm, das amtliche Tarife speichert und jetzt auch ihre Änderungen erklärt.

## Folie 2 · 0:10 bis 1:10 · Ausgangslage

**Zeigen:** die Frage links, dann die Wörter rechts. Nicht vorlesen.

> Was ein Labor der Krankenkasse für eine Untersuchung verrechnen darf, steht in einer amtlichen Liste, der Analysenliste. Jede Untersuchung hat dort eine Nummer und einen Preis in Taxpunkten. Ein Taxpunkt ist ein Franken. Diese Liste ändert sich mindestens zweimal im Jahr, und die Begründung steht in einem eigenen PDF. Wer Tarife pflegt, in einem Labor, einem Spital oder einer Versicherung, fragt sich also jedes Mal: Was ist anders, ab wann, und warum?
>
> Ein Beispiel. Auf den 1. Juli 2026 sinkt die Auftragstaxe, ein Betrag, den das Labor pro Auftrag verrechnet. Gleichzeitig steigt der Tarif für eine Untersuchung bei Neugeborenen. Ist das Zufall? Wer eine Änderung übersieht, rechnet mit falschen Werten ab.
>
> Diese Frage konnte TarifHub vor dieser Arbeit nicht beantworten. Jetzt geht das, und die Originalstelle steht daneben.

## Folie 3 · 1:10 bis 1:40 · Ziel und Abgrenzung

> Mein Ziel: Man sieht, was sich geändert hat, kann die amtliche Stelle öffnen und erfährt auch, wo die Belege enden. Das geht bei allen 174 Positionen, die sich zwischen den zwei Fassungen von 2026 geändert haben. Lieber keine Aussage als eine ohne Beleg. Links steht die Basis, die ich übernommen habe, rechts, was in dieser Projektarbeit dazugekommen ist.

## Folie 4 · 1:40 bis 2:10 · Daten

> Woher kommen die Antworten? Nur aus amtlichen Dateien des BAG. Die Liste gibt die Werte, das Änderungsdokument sagt, was amtlich geändert ist, und der Kommentar nennt die Gründe. Erfasst sind 16 Kommentare seit 2021. Jede Datei ist mit Adresse und Prüfsumme festgehalten. Die 20 Fragen für die Prüfung waren eingefroren, bevor der erste Lauf startete. Entwickelt habe ich an anderen Beispielen.

## Folie 5 · 2:10 bis 3:00 · Vorgehen und Entscheide

**Zeigen:** erst die Zeitleiste, dann den Weg der Antwort: oben der Code, unten das Modell.

> Ein Sprachmodell ist wie eine junge Hilfskraft: belesen und sprachgewandt, aber viel zu selbstsicher. RAG gibt ihr eine Mappe mit den passenden Unterlagen. Auch mit der Mappe schrieb sie zu oft mehr, als belegt war. Darum darf sie auf der Produktseite nur noch nachsuchen und ordnen. Den Text stellt Code aus Sätzen des BAG zusammen, die ich freigegeben habe.
>
> So kam es dazu: Zuerst baute ich die Suche, dann einen Agenten, der selbst höchstens zweimal nachsucht. Getrennt davon lief ein Experiment mit Nachtraining. Kurz vor Weihnachten kam die Wende: Der Code baut die Antwort. Und nie berechnet ein Modell einen Tarifwert.

## Folie 6 · 3:00 bis 3:30 · Modelle und warum

> Welches Modell hilft beim Suchen, und wohin gehen dabei die Daten? In der Demo hilft Claude, ein Modell von Anthropic. Es geht auch ohne Cloud, mit einem kleineren Modell auf meinem Mac. Dieses habe ich am 24. Dezember gewechselt: Das neue war schnell genug, brauchte nicht zu viel Speicher und gab gültige Antworten. An die Anbieter geht nur öffentliches Material des BAG, keine Personendaten und keine Patientendaten.

## Folie 7 · 3:30 bis 7:00 · Live-Demo

Schritte 1 bis 5 laufen auf der Produktseite, Schritt 6 auf der Vergleichsseite. Werte immer mit ihrer Fassung sagen: «in der Fassung vom 1. Juli 2026».

### Schritt 1 · 3:30 bis 4:00 · Die Frage stellen

**Klicken:** Tab der Demo. Die Frage «4700.00 Auftragstaxe + 1368.00 Neugeborenen-Screening» ist schon gewählt. Bei «Suchweg» auf «Agent», dann auf «Fragen». Die Liste darunter und «Reihenfolge» nicht anfassen.

> Angenommen, ich pflege die Tarife eines Labors. Auf den 1. Juli 2026 ändern sich zwei davon, die Auftragstaxe und das Neugeborenen-Screening. Meine Frage: Was ist anders, und hängt das zusammen? Ich wähle «Agent»: Ein Sprachmodell darf mitsuchen, an der Antwort ändert es nichts.

### Schritt 2 · 4:00 bis 5:00 · Was ist anders?

**Zu sehen:** Die Seite ist von selbst zur Antwort gesprungen. Oben steht «Diese Antwort baut Code, kein Sprachmodell (KI)», darunter «Auf einen Blick» mit beiden Werten und vier Aussagen. Nicht scrollen.

**Klicken:** beim Neugeborenen-Screening unter dem Wert auf «Belege (4)», kurz die vier Stellen zeigen, wieder zuklappen. Die fünfte Aussage weiter unten nicht vorlesen.

> Was ist anders? Die Antwort steht schon da, das Ergebnis zuoberst. Beim Neugeborenen-Screening steigt der Tarif in der Fassung vom 1. Juli 2026 um 5.0 Taxpunkte, von 59.4 auf 64.4. Die Auftragstaxe sinkt um 5.0 Taxpunkte, von 21.6 auf 16.6. Darunter steht, was das miteinander zu tun hat: «Die Erhöhung gleicht die tiefere Auftragstaxe aus.» Für die Abrechnung heisst das: «Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei CHF 81 pro Analyse.» Berechnet hat das der Code, kein Modell. Und zu jedem Wert gehört die amtliche Stelle.

### Schritt 3 · 5:00 bis 5:35 · Steht das so im Original?

**Klicken:** unter «Die Erhöhung gleicht die tiefere Auftragstaxe aus.» auf «Beleg», dann auf «Kommentar des BAG (PDF), 1. Juli 2026, S. 6». Rechts öffnet sich das Original oben auf der Seite. **Maus über das Original halten** und einmal nach unten scrollen, bis der blau markierte Satz in der Mitte steht. Liegt die Maus links davon, scrollt die Seite dahinter.

> Stimmt das mit dem Ausgleich? Ich öffne den Beleg darunter. Das ist das Original, der Kommentar des BAG, Fassung vom 1. Juli 2026, Seite 6. Markiert ist der Satz: Die gesamte Vergütung wird beibehalten, der eine Tarif steigt, weil die Auftragstaxe sinkt. Ich muss der Seite also nicht glauben, ich kann nachlesen.

### Schritt 4 · 5:35 bis 5:50 · Und was weiss ich nicht?

**Klicken:** Original schliessen, mit «Schliessen» oben rechts oder einem Klick links daneben. Die Taste Escape schliesst es nicht. Dann zwei Bildschirmhöhen nach unten scrollen, bis zum ersten Block «Stand des Freigabebogens».

> Und was weiss ich nicht? Auch das steht hier: Bei zwei von sechs Sätzen fand der Code keine Verbindung zur Position. Darum sind sie nicht entschieden.

### Schritt 5 · 5:50 bis 6:20 · Wo arbeitet hier die KI?

**Klicken:** Taste Ende (auf dem Mac fn und Pfeil nach rechts). Die Seite geht zum Block «Suchentscheid des Agenten». Die geschlossenen Zeilen zulassen.

**Lesen:** die drei Werte bei «Nachgesucht», «Dauer» und «Kosten» von der Seite ablesen, nie von diesem Blatt. Jeder Lauf ist anders.

> Wo arbeitet hier die KI? Das Modell hat selbst entschieden, ob es im Kommentar noch nach weiteren Fundstellen sucht. Hier steht, wie oft es gesucht hat, wie lange das dauerte und was es kostete.

Steht bei «Nachgesucht» ein **ja**:

> Es hat noch … gesucht, das dauerte … Sekunden und kostete … Dollar. Die Antwort oben ist dabei dieselbe geblieben.

Steht dort ein **nein**:

> Diesmal hat es nicht weitergesucht. Der Entscheid dauerte … Sekunden und kostete … Dollar. Die Antwort oben ist dabei dieselbe geblieben.

### Schritt 6 · 6:20 bis 7:00 · Warum schreibt das Modell die Antwort nicht?

**Klicken:** zweiter Tab, die Vergleichsseite. Zuerst das Etikett GESPEICHERT mit dem Datum zeigen, dann einmal kurz scrollen, bis der erste Satz des Modells zu sehen ist.

> Warum lasse ich das Modell die Antwort nicht selbst schreiben? Das habe ich probiert, hier auf der Vergleichsseite. Dieser Lauf vom 20. Dezember ist gespeichert, nicht live, zu denselben zwei Positionen.

Nach dem Scrollen:

> Diese Aussagen hat das Modell geschrieben, und bevor sie erscheinen, gehen sie durch mehrere Prüfungen. Von 15 kamen 12 durch, 3 nicht. Aber auch Prüfungen übersehen etwas. Wie oft, sehen wir auf Folie 12. Darum baut auf der Produktseite Code die Antwort.

## Folie 8 · 7:00 bis 7:50 · Code-Einblick

**Zeigen:** die drei Auszüge von oben nach unten.

> Woher weiss ich, dass das Modell die Antwort nicht verändert? Das zeige ich im Code. In der ersten Zeile oben baut der Code die Antwort. Erst danach wird das Modell gefragt. Es bekommt die fertige Antwort nicht zum Schreiben, der Code zählt daran nur, welche Sätze die Suche gefunden hat.
>
> In der Mitte steht, was das Modell überhaupt darf. Es hat ein einziges Werkzeug, die Suche im Kommentar. Es schickt Suchwörter in einer festen Form, und sonst nichts. Unten steht, was die Antwort über sich selbst sagt: ohne Modell. Für den Nutzer heisst das: Wie das Modell auch sucht, die Werte und Sätze bleiben dieselben.

## Folie 9 · 7:50 bis 8:20 · Evaluation: Suche

Die Zeile zum Filter nicht vorlesen.

> Findet die Suche die richtigen Stellen? Zu 76 Fragen habe ich vorher die Belegsätze markiert. Bei 73 standen alle unter den ersten fünf Treffern, nur mit Stichwörtern bei 68, mit einem zweiten Modell zum Ordnen bei 74. Nach meiner vorher festgelegten Regel ist das kein klarer Unterschied, darum bleibt der Standard. Die Fragen waren für diese Suche leicht, über schwierigere sagt das nichts.

## Folie 10 · 8:20 bis 9:20 · Evaluation: Fachfragen und Bewerter

**Zeigen:** links die Balken mit der gestrichelten Linie, dann den Kasten darunter, dann rechts den Agenten.

> Stimmen die Antworten auf Fachfragen, und wer prüft das? 20 Fragen aus fünf Themen habe ich vorher eingefroren. Geplant waren 30, aber nur diese fünf hatte noch kein aufgezeichneter Lauf gesehen. Einen Unterschied zwischen den Varianten zeigt das nicht.
>
> Vier Modelle sollten die Antworten beurteilen, Massstab war mein Urteil. Nur eines stimmte genug mit mir überein. Eine Fachperson mit Tariferfahrung hat dieselben 20 Antworten blind beurteilt. Bei 14 urteilten wir gleich, bei den anderen sechs war sie strenger. Gemessen an ihr genügt auch dieses eine Modell nicht.
>
> Der Agent fand mit Claude mehr Stellen, die Antwort blieb gleich, darum bleibt die einfache Suche der Standard. Für die Praxis heisst das: Ein Prüfmodell allein reicht nicht, darum schreibt auf der Produktseite kein Modell die Antwort.

## Folie 11 · 9:20 bis 10:00 · Fallstudie

> Erinnern wir uns an die Demo: Die zwei Tarife hängen zusammen. Am 14. Dezember schrieb das lokale Modell, dieser Zusammenhang sei nicht beschrieben, und der Satz des BAG stand daneben. Das geschah achtmal in fünf von sieben Antworten. Ich ergänzte eine Zeile in der Eingabe, danach kam es nicht mehr vor, mit demselben Modell. An anderen Fragen brachte die erste Fassung neue Fehler in Details, darum zitiert die Zeile jetzt nur ganze Sätze. Ein Fehler war damit weg. Zuverlässig wurden die Antworten des Modells dadurch nicht.

## Folie 12 · 10:00 bis 10:40 · Was beim Nutzer ankommt

> Früher schrieb ein Modell die Antwort. Von 71 freigegebenen Aussagen aus sechs Auswahlen waren 35 nicht voll belegt. Heute baut Code die Antwort aus Sätzen des BAG. Am 25. Dezember habe ich eine Stichprobe am Original beurteilt, in drei Runden. In der ersten war eine von 20 irreführend, in der zweiten fehlten bei zehn Antworten zwei Sätze. Nach der Korrektur fand ich bei diesen zehn keine Lücke mehr. Die Auswahl war bewusst, über alle 174 sagt sie nichts. Mit den amtlichen Dateien stimmen alle 174 überein.

## Folie 13 · 10:40 bis 11:10 · LoRA-Experiment

> Ein getrenntes Experiment: Lernt ein kleines Modell mit etwas Nachtraining, Änderungen aus dem Kommentar herauszulesen? Nach meiner Korrektur der Trainingsdaten von Hand fanden zwei von drei trainierten Modellen deutlich mehr Änderungen, das dritte fand keine einzige. Meine vorher festgelegte Regel verlangt einen Gewinn bei allen dreien, darum ist nicht entscheidbar, ob die Korrektur hilft. Für den Nutzer ändert das nichts, das Produkt verwendet kein nachtrainiertes Modell.

## Folie 14 · 11:10 bis 11:50 · Herausforderungen, Erkenntnisse, Grenzen

> Was war schwierig, was habe ich gelernt, und was kann TarifHub nicht? Schwierig war, dass Modelle mehr schrieben, als belegt war, und dass man auch die Prüfmodelle prüfen muss. Gelernt habe ich: zuerst die Eingabe ansehen, dann das Modell wechseln. Und sogar ein wörtliches Zitat kann irreführen. Die Grenzen: 20 Fragen sind Fallstudien, das Urteil hängt von der Person ab, und nicht jede der 174 Antworten hat jemand beurteilt. Weiter ginge es so: Zuerst entscheidet ein Mensch, welche Sätze gelten, und danach sucht ein Modell, was noch fehlt.

## Folie 15 · 11:50 bis 12:00 · Hilfsmittel, Quellen, Fragen

Bleibt während der Diskussion stehen.

> Womit ich gearbeitet habe und woher die Daten kommen, steht hier. Ich freue mich auf Ihre Fragen.

## Wenn in der Demo etwas nicht geht

| Was passiert | Was du tust |
|---|---|
| Der Suchentscheid braucht lange | Weiterreden. Die Antwort steht schon da und ändert sich nicht. Erst bei Schritt 5 kurz warten. |
| Statt des Suchentscheids steht eine Fehlermeldung | Dritter Tab, der gespeicherte Lauf. Sagen: «Dieser Lauf ist gespeichert, vom 20. Dezember.» Taste Ende führt zum selben Block. Er dauerte 9.4 s und kostete USD 0.076388. |
| Die Seite sagt «Suche nicht ausgeführt» | Weiterreden. Die Antwort hängt nicht an der Suche. |
| Die Seite geht gar nicht auf | Folien A1.1 bis A1.3: die Bilder des Wegs. Die ersten drei Bilder sind vom 27. Dezember 2026, die zwei gespeicherten Läufe vom 20. Dezember. |
| Etwas anderes als der Change Analyst wird verlangt | «Search», «Explain» und «Review» gehören zur übernommenen Basis. «Search» und «Explain» brauchen den Basisdienst auf Port 8000, der im Vortrag nicht läuft. |

Der gespeicherte Lauf zeigt den Stand vom 20. Dezember: Die Freigaben haben sich seither geändert, und die kurzen Aussagen am Anfang gab es noch nicht. Die Seite sagt das selbst.

«Modell ordnet» nicht live auf dem lokalen Weg zeigen: Am 26. Dezember gab das lokale Modell nur für eine von drei Antworten eine vollständige Reihenfolge, für das Paar der Demo keine. Die Seite behält dann die feste und sagt es.

## Wenn eine andere Position gewünscht wird

Das gehört in die Diskussion, nicht in die 12:00, und braucht kein Modell.

1. Nummer bei «Nummer oder Bezeichnung suchen» eintippen, Enter.
2. «Einfache Suche» wählen, dann «Fragen».

Sag dazu, dass die Antwort länger ist als das, was du zeigst. Zwei vorbereitete Beispiele:

- **1374.00**, leicht zu verstehen: «Ab dem 1. Juli 2026 sinkt der Tarif um 1.3 Taxpunkte, von 13.1 auf 11.8.» Darunter: «Der BAG-Kommentar nennt eine Kürzung um 10 %. Das ergibt 11.79 Taxpunkte, auf eine Dezimalstelle gerundet 11.8.»
- **6299.61**, wo amtliche Dateien voneinander abweichen: Direkt unter der Korrektur der Gesetzesnummer steht, welche Datei noch die alte druckt.

Ist die Nummer nicht unter den 174, gibt es nichts zu fragen. Die Seite sagt gleich unter dem Suchfeld, was die vier Dateien belegen, zum Beispiel: «1021.00 Albumin: keine Änderung zwischen den Fassungen vom 1. Januar 2026 und vom 1. Juli 2026. Der Tarif beträgt in beiden 2.3 Taxpunkte.» Oder sie sagt, dass die Nummer in keiner der beiden Fassungen steht. 6299.50 hat dort einen eigenen Hinweis.

## Glossar

| Wort | Was es heisst |
|---|---|
| Analysenliste | die amtliche Liste, was ein Labor der Krankenkasse verrechnen darf |
| Position | die Nummer einer Untersuchung in dieser Liste |
| Taxpunkt | ein Taxpunkt ist ein Franken |
| Fassung | die Liste, wie sie ab einem bestimmten Tag gilt |
| Kommentar | das PDF, in dem das BAG die Änderungen begründet |
| Auftragstaxe | ein Betrag, den das Labor pro Auftrag verrechnet. In der Liste steht bei 4700.00: «Einmal pro Auftrag und pro Tag verrechenbar.» |
| Beleg | die Stelle im Original |
| Freigabebogen | die Liste der Sätze, die ich geprüft habe |
| Suchentscheid, Suchlauf | ob das Modell weitersucht |
| Agent | ein Sprachmodell, das selbst entscheidet, ob es noch einmal sucht |
| RAG | dem Sprachmodell werden passende Unterlagen mitgegeben |
| Prüfmodell | ein zweites Modell, das nachliest |
| Kappa | ein Mass dafür, wie oft zwei gleich urteilen, der Zufall abgezogen |
| Reranker | ein zweites Modell, das die Treffer neu ordnet |
| Embedding | macht aus Text Zahlen, damit ähnliche Stellen gefunden werden |
| Recall@5 | welcher Anteil der Belegsätze unter den ersten fünf Treffern steht |
| Schema | die feste Form, in der das Modell fragen darf |
| LoRA | ein kleines Nachtraining |
| Seed | der Startwert eines Trainings; dasselbe Training mit anderem Startwert gibt ein anderes Modell |
| transAL-2 | die laufende Überarbeitung der Analysenliste, nur wenn jemand fragt |
