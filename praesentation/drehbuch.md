# Drehbuch der Schlusspräsentation

Vortrag 11:15 Minuten, darin die Live-Demo mit 3:15. Bis 12:00 bleiben 45 Sekunden Reserve. Danach folgen Fragen, die Antworten dazu stehen in [fragenliste.md](fragenliste.md).

So liest du dieses Blatt: Eingerückte Zeilen sprichst du. **Zeigen** und **Klicken** sind Anweisungen. Alle Zeiten sind geschätzt: vor dem Vortrag mit der Uhr proben.

## Vorbereitung

Das gehört nicht zu den 11:15.

### Am Abend davor

1. Starte den Mac neu.
2. Starte die API für den Weg mit Claude, im Ordner des Repositorys:

   ```bash
   TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=25 scripts/analyst --env-file .env start
   ```

   Der Betrag ist eine Obergrenze, kein Preis. Nimm immer denselben wie beim ersten Start: Die Kostenbücher merken ihn sich. Bei einem anderen fragt die Seite kein Modell und sagt «Kostengrenze geändert».

3. Starte in einem zweiten Terminal die Konsole, im selben Ordner:

   ```bash
   (cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
   ```

4. Wärme auf, wie unten beschrieben, und geh die fünf Schritte der Demo einmal durch.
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

Die Demo braucht ein Fenster von 1280 mal 720 CSS-Pixeln. Das ist ein Bildschirm in Full HD, der Browser im Vollbild und auf 150 % vergrössert (⌘ und +). Stell das in allen drei Tabs ein. Ist die vierte Aussage mit «CHF 81 pro Analyse» unten abgeschnitten, nimm 125 %.

## Folie 1 · 0:00 bis 0:10 · Titel

> Guten Tag, ich bin Erhan Ünlü. TarifHub ist ein Programm, das amtliche Tarife speichert und jetzt auch ihre Änderungen erklärt.

## Folie 2 · 0:10 bis 1:20 · Worum geht es?

**Zeigen:** erst beim Beispiel auf die zwei Preise, dann auf das Fragezeichen.

> Was ein Labor der Krankenkasse verrechnen darf, steht in einer amtlichen Liste, der Analysenliste. Jede Untersuchung hat dort eine Nummer, die Position, und einen Preis in Taxpunkten. Ein Taxpunkt ist ein Franken. Mindestens zweimal im Jahr gibt es eine neue Fassung, und das Bundesamt für Gesundheit, das BAG, begründet die Änderungen in einem Kommentar.
>
> Ein Beispiel. Auf den 1. Juli 2026 sinkt die Auftragstaxe, ein Betrag, den das Labor pro Auftrag verrechnet. Gleichzeitig steigt der Tarif für eine Untersuchung bei Neugeborenen. Ist das Zufall? Wer eine Änderung übersieht, rechnet mit falschen Werten ab.
>
> Mein Ziel: Man sieht, was sich geändert hat, ab wann und warum, und kann es im Original nachlesen.

## Folie 3 · 1:20 bis 2:05 · Woher kommen die Antworten?

**Zeigen:** links die drei Arten von Dateien, dann in der Mitte unten die Basis, darüber die Projektarbeit, zuletzt rechts die 174.

> Woher kommen die Antworten? Nur aus amtlichen Dateien des BAG. Die Liste gibt die Werte, das Änderungsdokument sagt, was amtlich geändert ist, und der Kommentar nennt die Gründe. Eine Basis habe ich übernommen. In dieser Projektarbeit kam dazu: vergleichen, die Gründe suchen, mit Beleg antworten, und messen, wie gut das gelingt. Das geht bei allen 174 Positionen, die sich zwischen den zwei Fassungen geändert haben.

## Folie 4 · 2:05 bis 3:10 · Wie entsteht eine Antwort?

**Zeigen:** beim Satz «Darum baut heute Code die Antwort» den Weg oben von links nach rechts, beim Satz «Das Modell darf nur noch» die Spur unten und die Linie dazwischen.

> Wie entsteht eine Antwort? Ein Sprachmodell ist wie eine junge Hilfskraft: belesen, aber viel zu selbstsicher. RAG gibt ihr eine Mappe mit den passenden Unterlagen. So habe ich begonnen, und als Agent durfte das Modell selbst nachsuchen. Aber auch mit der Mappe schrieb es zu oft mehr, als belegt war. Darum baut heute Code die Antwort, aus amtlichen Werten und aus Sätzen des BAG, die ich freigegeben habe. Das Modell darf nur noch nachsuchen und ordnen. In der Demo ist das Claude, in der Cloud. Es geht auch mit einem kleineren Modell auf meinem Mac. An die Anbieter geht nur öffentliches Material des BAG.

## Folie 5 · 3:10 bis 6:25 · Live-Demo

Schritte 1 bis 4 laufen auf der Produktseite, Schritt 5 auf der Vergleichsseite. Werte immer mit ihrer Fassung sagen: «in der Fassung vom 1. Juli 2026».

### Schritt 1 · 3:10 bis 3:35 · Die Frage stellen

**Klicken:** Tab der Demo. Die Frage «4700.00 Auftragstaxe + 1368.00 Neugeborenen-Screening» ist schon gewählt. Bei «Suchweg» auf «Agent», dann auf «Fragen». Die Liste darunter und «Reihenfolge» nicht anfassen.

> Angenommen, ich pflege die Tarife eines Labors. Zwei davon ändern sich auf den 1. Juli 2026, die Auftragstaxe und das Neugeborenen-Screening. Was ist anders, und hängt das zusammen? Ich wähle «Agent»: Ein Sprachmodell darf mitsuchen, an der Antwort ändert es nichts.

### Schritt 2 · 3:35 bis 4:30 · Was ist anders?

**Zu sehen:** Die Seite ist von selbst zur Antwort gesprungen. Oben steht «Diese Antwort baut Code, kein Sprachmodell (KI)», darunter «Auf einen Blick» mit beiden Werten und vier Aussagen. Nicht scrollen.

**Klicken:** beim Neugeborenen-Screening unter dem Wert auf «Belege (4)», kurz die vier Stellen zeigen, wieder zuklappen. Die fünfte Aussage weiter unten nicht vorlesen.

> Die Antwort steht schon da. Beim Neugeborenen-Screening steigt der Tarif in der Fassung vom 1. Juli 2026 von 59.4 auf 64.4 Taxpunkte. Die Auftragstaxe sinkt von 21.6 auf 16.6. Darunter steht, was das miteinander zu tun hat: «Die Erhöhung gleicht die tiefere Auftragstaxe aus.» Verrechnet das Labor pro Auftrag beide Positionen je einmal, bleibt die Vergütung bei 81 Franken. Berechnet hat das der Code, kein Modell. Und zu jedem Wert gehört die amtliche Stelle.

### Schritt 3 · 4:30 bis 5:10 · Steht das so im Original?

**Klicken:** unter «Die Erhöhung gleicht die tiefere Auftragstaxe aus.» auf «Beleg», dann auf «Kommentar des BAG (PDF), 1. Juli 2026, S. 6». Rechts öffnet sich das Original oben auf der Seite. **Maus über das Original halten** und einmal nach unten scrollen, bis der blau markierte Satz in der Mitte steht. Liegt die Maus links davon, scrollt die Seite dahinter.

> Stimmt das? Ich öffne den Beleg. Das ist das Original, der Kommentar des BAG, Fassung vom 1. Juli 2026, Seite 6. Markiert ist der Satz: Die gesamte Vergütung wird beibehalten, der eine Tarif steigt, weil die Auftragstaxe sinkt. Ich muss der Seite also nicht glauben, ich kann nachlesen.

### Schritt 4 · 5:10 bis 5:45 · Wo arbeitet hier die KI?

**Klicken:** Original schliessen, mit «Schliessen» oben rechts oder einem Klick links daneben. Die Taste Escape schliesst es nicht. Dann Taste Ende (auf dem Mac fn und Pfeil nach rechts). Die Seite geht zum Block «Suchentscheid des Agenten». Die geschlossenen Zeilen zulassen.

**Lesen:** die drei Werte bei «Nachgesucht», «Dauer» und «Kosten» von der Seite ablesen, nie von diesem Blatt. Jeder Lauf ist anders.

> Wo arbeitet hier die KI? Das Modell hat selbst entschieden, ob es im Kommentar noch weitersucht.

Steht bei «Nachgesucht» ein **ja**:

> Es hat noch … gesucht, das dauerte … Sekunden und kostete … Dollar. Die Antwort oben ist dabei dieselbe geblieben.

Steht dort ein **nein**:

> Diesmal hat es nicht weitergesucht. Der Entscheid dauerte … Sekunden und kostete … Dollar. Die Antwort oben ist dabei dieselbe geblieben.

### Schritt 5 · 5:45 bis 6:25 · Warum schreibt das Modell die Antwort nicht?

**Klicken:** zweiter Tab, die Vergleichsseite. Zuerst das Etikett GESPEICHERT mit dem Datum zeigen.

> Warum lasse ich das Modell die Antwort nicht selbst schreiben? Das habe ich probiert, zu denselben zwei Positionen. Dieser Lauf vom 20. Dezember ist gespeichert, nicht live.

**Klicken:** einmal kurz scrollen, bis der erste Satz des Modells zu sehen ist.

> Diese Aussagen hat das Modell geschrieben. Von 15 kamen 12 durch die Prüfungen, 3 nicht. Aber auch Prüfungen übersehen etwas. Wie oft, sehen wir auf Folie 9.

## Folie 6 · 6:25 bis 7:10 · Verändert das Modell die Antwort?

**Zeigen:** die drei Felder in der Reihenfolge ihrer Nummern, jeweils die markierte Zeile.

> Woher weiss ich, dass das Modell die Antwort nicht verändert? Das zeige ich im Code. Zuerst baut der Code die Antwort, und erst danach wird das Modell gefragt. Hier steht, was es dabei darf: Es hat ein einziges Werkzeug, die Suche, und schickt Suchwörter in einer festen Form. Und hier nennt die Antwort ihr Modell: keines. Wie das Modell auch sucht, die Werte und Sätze bleiben dieselben.

## Folie 7 · 7:10 bis 8:00 · Findet die Suche die richtigen Stellen?

**Zeigen:** die Punkte, dann die drei offenen, dann rechts den Agenten.

> Findet die Suche die richtigen Stellen? Das ist wichtig: Was sie nicht findet, kann ein Modell nicht belegen. Zu 76 Fragen habe ich vorher die Belegsätze markiert. Bei 73 standen alle unter den ersten fünf Treffern. Ein zweites Modell zum Ordnen brachte nach meiner Regel keinen klaren Unterschied, darum bleibt die Suche, wie sie ist. Die Fragen waren für sie allerdings leicht. Und der Agent? Mit Claude fand er an sechs anderen Fragen mehr Sätze, die Antwort blieb gleich. Darum bleibt die einfache Suche der Standard.

## Folie 8 · 8:00 bis 9:00 · Kann ein Modell die Antworten prüfen?

**Zeigen:** den oberen Balken von astra mit der Linie, dann rechts die 14 von 20, dann den zweiten Balken von astra.

> Kann ein Modell die Antworten prüfen? Vier Modelle sollten Antworten beurteilen, Massstab war mein Urteil. Nur eines urteilte ähnlich genug wie ich. Eine Fachperson mit Tariferfahrung hat dieselben 20 Antworten blind beurteilt. Bei 14 urteilten wir gleich, bei den anderen sechs war sie strenger. Gemessen an ihr genügt auch dieses eine Modell nicht. Für die Praxis heisst das: Ein Prüfmodell allein reicht nicht. Und 20 Fragen sind wenig. Geplant waren 30, aber nur fünf Themen hatte noch kein aufgezeichneter Lauf gesehen. Es sind Fallstudien, mehr nicht.

## Folie 9 · 9:00 bis 9:50 · Was kommt beim Nutzer an?

**Zeigen:** links die 35 von 71, dann rechts die Runden von oben nach unten, bei «zehn Antworten» die Klammer unter den offenen Punkten.

> Was kommt beim Nutzer an? Früher schrieb ein Modell die Antwort. Von 71 Aussagen aus sechs Auswahlen waren 35 nicht voll belegt, trotz aller Prüfungen. Heute baut Code die Antwort. Ich habe eine Stichprobe am Original beurteilt, in drei Runden. In der ersten hatte ich an acht von 20 etwas auszusetzen, eine davon war irreführend. In der zweiten fehlten bei zehn Antworten zwei Sätze. Nach der Korrektur fand ich bei diesen zehn keine Lücke mehr. Die Auswahl war bewusst, über alle 174 sagt sie nichts.

## Folie 10 · 9:50 bis 10:25 · Hilft Nachtraining?

**Zeigen:** erst Modell 2 und 3, dann die leere Reihe bei Modell 1, zuletzt oben die Regel.

> Ein getrenntes Experiment: Lernt ein kleines Modell mit etwas Nachtraining, Änderungen aus dem Kommentar herauszulesen? Nach meiner Korrektur der Trainingsdaten von Hand fanden zwei von drei Modellen deutlich mehr, eines fand gar keine mehr. Meine vorher festgelegte Regel verlangt einen Gewinn bei allen dreien, darum ist das Ergebnis nicht entscheidbar. Das Produkt verwendet kein nachtrainiertes Modell.

## Folie 11 · 10:25 bis 11:05 · Herausforderungen, Erkenntnisse, Grenzen

> Schwierig war: Modelle schrieben mehr, als belegt war, und auch Prüfer muss man prüfen. Gelernt habe ich: zuerst die Eingabe ansehen, dann das Modell wechseln. Und amtliche Dateien können voneinander abweichen. Die Grenzen: 20 Fragen sind Fallstudien, das Urteil hängt von der Person ab, und nicht jede der 174 Antworten hat jemand beurteilt. Weiter ginge es so, umgesetzt ist es nicht: Zuerst entscheidet ein Mensch, welche Sätze gelten, danach sucht ein Modell, was noch fehlt. Ein verwandter erster Versuch war noch schwach.

## Folie 12 · 11:05 bis 11:15 · Hilfsmittel, Quellen, Fragen

Bleibt während der Diskussion stehen.

> Hier stehen die Hilfsmittel und die Quellen. Vielen Dank, ich freue mich auf Ihre Fragen.

## Wenn in der Demo etwas nicht geht

| Was passiert | Was du tust |
|---|---|
| Der Suchentscheid braucht lange | Weiterreden. Die Antwort steht schon da und ändert sich nicht. Erst bei Schritt 4 kurz warten. |
| Statt des Suchentscheids steht eine Fehlermeldung | Dritter Tab, der gespeicherte Lauf. Sagen: «Dieser Lauf ist gespeichert, vom 20. Dezember.» Taste Ende führt zum selben Block. Dort stehen Dauer und Kosten der Suchschritte: 9.4 s und USD 0.076388. |
| Die Seite sagt «Suche nicht ausgeführt» | Weiterreden. Die Antwort hängt nicht an der Suche. |
| Die Seite geht gar nicht auf | Folien A1.1 bis A1.3: die Bilder des Wegs. Die ersten zwei Bilder sind vom 27. Dezember 2026, die zwei gespeicherten Läufe vom 20. Dezember. |
| Etwas anderes als der Change Analyst wird verlangt | Das gehört nicht zu dieser Projektarbeit. Auf Folie 3 verweisen, die Einzelheiten stehen auf A6. |

Der gespeicherte Lauf zeigt den Stand vom 20. Dezember: Die Freigaben haben sich seither geändert, und die kurzen Aussagen am Anfang gab es noch nicht. Die Seite sagt das selbst.

«Modell ordnet» nicht live auf dem lokalen Weg zeigen: Am 26. Dezember gab das lokale Modell nur für eine von drei Antworten eine vollständige Reihenfolge, für das Paar der Demo keine. Die Seite behält dann die feste und sagt es.

## Wenn eine andere Position gewünscht wird

Das gehört in die Diskussion, nicht in die 11:15, und braucht kein Modell.

1. Nummer bei «Nummer oder Bezeichnung suchen» eintippen, Enter.
2. «Einfache Suche» wählen, dann «Fragen».

Sag dazu, dass die Antwort länger ist als das, was du zeigst. Zwei vorbereitete Beispiele:

- **1374.00**, leicht zu verstehen: «Ab dem 1. Juli 2026 sinkt der Tarif um 1.3 Taxpunkte, von 13.1 auf 11.8.» Darunter: «Der BAG-Kommentar nennt eine Kürzung um 10 %. Das ergibt 11.79 Taxpunkte, auf eine Dezimalstelle gerundet 11.8.»
- **6299.61**, wo amtliche Dateien voneinander abweichen: Direkt unter der Korrektur der Gesetzesnummer steht, welche Datei noch die alte druckt.

Ist die Nummer nicht unter den 174, gibt es nichts zu fragen. Die Seite sagt gleich unter dem Suchfeld, was die vier Dateien belegen, zum Beispiel: «1021.00 Albumin: keine Änderung zwischen den Fassungen vom 1. Januar 2026 und vom 1. Juli 2026. Der Tarif beträgt in beiden 2.3 Taxpunkte.» Oder sie sagt, dass die Nummer in keiner der beiden Fassungen steht. 6299.50 hat dort einen eigenen Hinweis.

**Wenn jemand fragt: «Und was weiss ich nicht?»** Tab der Demo, das Paar 4700.00 und 1368.00. Von den Aussagen zuoberst zwei Bildschirmhöhen nach unten scrollen, bis zum ersten Block «Stand des Freigabebogens». Dann sagen: «Auch das steht hier: Bei zwei von sechs Sätzen fand der Code keine Verbindung zur Position. Darum sind sie nicht entschieden.»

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
