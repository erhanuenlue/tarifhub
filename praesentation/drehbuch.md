# Drehbuch der Schlusspräsentation

Vortrag 11:45 Minuten, darin die Live-Demo mit 3:30. Bis 12:00 bleiben 15 Sekunden Reserve. Danach folgen Fragen, die Antworten dazu stehen in [fragenliste.md](fragenliste.md).

So liest du dieses Blatt: Eingerückte Zeilen sprichst du. «…» heisst: von der Seite ablesen. **Zeigen** und **Klicken** sind Anweisungen. Alle Zeiten sind geschätzt: vor dem Vortrag mit der Uhr proben.

## Zwei Blicke auf die Uhr

Die Uhr startet mit Folie 1. Zwischen den zwei Blicken nicht rechnen, einfach weiterreden.

| Uhr | Geplant | Bist du dann noch nicht so weit |
|---|---|---|
| 6:25, Folie 5 | 6:10 | Folie 10 später nur zeigen und zwei Sätze sagen: «Auch zwei Agenten habe ich neben dem Produkt ausprobiert. Das grosse Modell allein war besser.» Dann weiter. Das spart rund 15 Sekunden |
| 10:10, Folie 9 | 9:55 | Folie 9 nur zeigen und einen Satz sagen: «Ein getrenntes Experiment, ein Nachtraining für ein kleines Modell: Nach meiner vorher festgelegten Regel ist es nicht entscheidbar, und das Produkt verwendet es nicht.» Dann weiter. Das spart rund 20 Sekunden |

Nie gekürzt werden die Demo, der Code auf Folie 5, die Folien 7 und 8 und die Grenzen auf Folie 11.

## Vorbereitung

Das gehört nicht zu den 11:45.

### Am Abend davor

1. Starte den Mac neu.
2. Ist die Demo auf diesem Mac schon eingerichtet, starte sie wie gewohnt und mach bei 5 weiter. Neben «Fragen» muss «Claude, in der Cloud» stehen. Sonst starte die API für den Weg mit Claude, im Ordner des Repositorys:

   ```bash
   TARIFHUB_ANALYST_BOOKS="$(mktemp -d)" TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=25 scripts/analyst --env-file .env start
   ```

   Der Betrag ist eine Obergrenze, kein Preis. Jeder Start beginnt so mit einem leeren Kostenbuch, und Proben brauchen die Grenze nicht auf. Die Datei mit den Schlüsseln braucht auch den Schlüssel der Prüfmodelle.

3. Starte in einem zweiten Terminal die Konsole, im selben Ordner:

   ```bash
   (cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
   ```

4. Endet der Start der API mit «Missing database», führe zuerst `scripts/analyst provision --start-manifest data/manifests/bag-al-start.json` aus und starte sie nochmals. Steht auf <http://127.0.0.1:3000/change-analyst> «Noch kein vorbereiteter Vergleich gespeichert», klicke dort auf «Zum Import» und wähle «Fassung 1. Juli 2026 importieren». Der Import braucht das lokale Ollama.
5. Wärme auf, wie unten beschrieben, und geh die fünf Schritte der Demo einmal durch.
6. Den Hotspot des Telefons einschalten, den Mac damit verbinden und einmal «Fragen» anklicken. So kennt der Mac den zweiten Weg ins Netz.
7. Beende beides mit Ctrl-C.

### Am Tag selbst

1. Schliesse das Netzteil an und beende alle Programme, die der Vortrag nicht braucht. Starte den Mac an diesem Tag nicht neu.
2. Starte API und Konsole früh, etwa 30 Minuten vor dem Vortrag. Das ist eine Reserve, keine gemessene Zeit.
3. Wärme auf. Das Beenden am Abend hat das geladene Suchmodell mitgenommen, darum braucht es das noch einmal.

### Aufwärmen

1. Warte, bis im Terminal der API «search model loaded» steht. Am 26. Dezember 2026 dauerte das etwa 11 s, beim allerersten Start 34 s. Steht dort «search model not loaded at start», stell die Frage im nächsten Schritt trotzdem: Sie lädt das Modell.
2. Öffne <http://127.0.0.1:3000/change-analyst>, klicke «Fragen» und schau auf die Kachel «Prüfung», solange sie arbeitet, wie unten beschrieben. Ein Klick fragt Claude und die Prüfmodelle und kostet Geld: Drei Läufe zu dieser Frage kosteten USD 0.65 bis 0.91. Was dein Lauf gekostet hat, steht danach unten auf der Seite. Ohne Klick zeigt die Seite nicht, ob Schlüssel und Anbieter antworten.
3. Kommt ein Fehler, starte die API noch einmal und beginne bei 1.
4. Lade die Seite neu. Danach API und Konsole nicht mehr neu starten.

### Fenster

Stell den Browser in beiden Tabs auf 100 % (⌘ und 0) und das Fenster auf Vollbild. Die Seite wird in einem grossen Fenster von selbst grösser und passt ganz hinein, solange es mindestens 1280 mal 720 CSS-Pixel hat. Vergrössere den Browser nicht, sonst kann unten etwas abgeschnitten sein. Ist auf dem Beamer trotzdem etwas abgeschnitten, verkleinere mit ⌘ und −, bis alles im Bild ist.

## Im Raum

1. Netzteil und Adapter für den Beamer anschliessen. Auf dem Beamer nachsehen, ob Folien und Demo ganz im Bild sind.
2. «Nicht stören» einschalten, am Mac und am Telefon. Alle anderen Programme schliessen.
3. Das Netz prüfen, mit einer echten Frage: zuerst über den Hotspot, dann im Netz des Raums. Klappt es im Netz des Raums nicht oder dauert es viel länger, trägst du über den Hotspot vor. Das Telefon bleibt eingesteckt neben dem Mac. Die letzte Frage stellst du immer in dem Netz, in dem du vorträgst.
4. Erst jetzt die zwei Tabs bereitstellen, wie unten beschrieben: im ersten die Frage, im zweiten der gespeicherte Lauf vom 20. Dezember, schon offen. Danach keinen Tab neu laden und das Netz nicht mehr wechseln.
5. Das PDF der Folien liegt auf dem Mac und ist offen. Eine Uhr, die mit Folie 1 startet, liegt sichtbar daneben.

## Folie 1 · 0:00 bis 0:30 · Titel

**Zeigen:** bei «Zehn Franken» den Betrag 10, bei «fünf beschlossen» den Betrag 5.

> Guten Tag, ich bin Erhan Ünlü. Meine Frage war: Kann KI amtliche PDFs erklären, ohne etwas zu erfinden? Die kurze Antwort: allein nicht. Die lange dauert zwölf Minuten. Ein Beispiel: Im amtlichen Kommentar stehen zur gleichen Kürzung zwei Beträge. Zehn Franken wurden empfohlen, fünf beschlossen. Wer das verwechselt, zitiert richtig und liegt trotzdem falsch.

## Folie 2 · 0:30 bis 1:15 · Zwei Tarife

**Zeigen:** bei «Die Auftragstaxe» die obere Zeile mit dem Schritt nach unten, bei «steigt der Tarif» die untere mit dem Schritt nach oben, bei «Warum?» beide.

> Mein Beispiel ist die Analysenliste des Bundesamts für Gesundheit, kurz BAG. Darin steht, was ein Labor der Krankenkasse verrechnen darf. Auf den 1. Juli 2026 ändern sich 174 Positionen, hier sind zwei davon. Die Auftragstaxe, ein Betrag, den das Labor pro Auftrag verrechnet, sinkt um 5 Franken. Gleichzeitig steigt der Tarif für eine Untersuchung bei Neugeborenen. Warum? Die Software, die ich als Basis übernommen habe, kennt die Werte, aber nicht die Gründe. Neu ist: Man kann nach dem Warum fragen und sieht den Beleg im Original.

## Folie 3 · 1:15 bis 1:50 · Zu Zahlen

**Zeigen:** links die beiden Dokumente, vom markierten Strich zum Zitat, darunter die Zahlen, zuletzt rechts den getrennten Tarifwert.

> Zuerst zerlegt Code die zwei Kommentare des BAG von 2026 in 43 kurze Stellen. Jede behält Seite und Abschnitt, darum führt später jeder Satz zurück ins Original. Dann macht ein KI-Modell auf meinem Mac aus jeder Stelle 1024 Zahlen, einen Vektor. Ähnlicher Sinn ergibt ähnliche Zahlen. Genau so ist es gespeichert: Dokument, Stelle, Vektor. Die Tarifwerte liegen getrennt davon. Sie werden nachgeschlagen, nie geraten.

## Folie 4 · 1:50 bis 6:10 · Ein Lauf, dann live

**Zeigen:** links die fünf dunklen Striche, bei «Fünf reichen nicht» die Suchwörter und die hellblauen Striche, dann die 15 Aussagen und die drei Stopps. Die unabhängige Antwort steht unten rechts.

> Und das passiert bei einer Frage, hier an einem gespeicherten Lauf. Ein LLM, also ein Sprachmodell wie Claude, ist wie eine junge Hilfskraft: belesen, aber viel zu selbstsicher. Kündigen wollte ich ihr nicht, also bekommt sie eine Mappe mit passenden Stellen. Das heisst RAG. Code legt fünf hinein, hier dunkel. Das Modell entscheidet: Fünf reichen nicht. Es sucht mit eigenen Wörtern weiter und findet fünf neue, hier hellblau. Ein Modell, das so selbst entscheidet, heisst Agent. Dann schreibt es einen Entwurf, 15 Aussagen. Drei hält die Prüfung zurück, zu ihnen speichert der Lauf keinen Beleg.

Dann vom PDF in den ersten Tab der Demo wechseln.

### Schritt 1 · 2:40 bis 3:05 · Eine Frage, ein Klick

**Klicken:** Tab der Demo, Ansicht «Frage». Neben «Fragen» steht «Claude, in der Cloud». Auf «Fragen», dann sofort auf die Kachel «Suche». So bleibt die Seite beim Schritt, über den du sprichst.

> Das sehen wir jetzt live. Dieselbe Frage: Zwei Tarife ändern sich am selben Tag, warum? Ein Klick auf «Fragen», und ein echtes Sprachmodell beginnt zu arbeiten. Hier ist es Claude, in der Cloud. Es ginge auch mit einem kleineren auf meinem Mac.

### Schritt 2 · 3:05 bis 3:40 · Suche

**Zu sehen:** Kachel «Suche», links oben die ersten fünf Stellen, jede mit ihrer Seite. Hat das Modell inzwischen weitergesucht, stehen darunter schon sein gestrichelter Kasten und neue Stellen. Davon sprichst du erst beim nächsten Schritt.

> Zuerst die Suche. Hier oben sind die ersten fünf Stellen aus dem Kommentar, jede mit ihrer Seite. Code hat sie gewählt, wie vorhin im Bild. Das ist die Mappe. Mehr aus dem Kommentar hatte das Modell am Anfang nicht vor sich. Und in seinem Auftrag steht: Verwende nur, was in diesen Stellen steht.

### Schritt 3 · 3:40 bis 4:30 · Agent

**Klicken:** Kachel «Agent», dann links auf den gestrichelten Kasten. Rechts stehen jetzt die Suchwörter ganz und darunter, wie viele neue Stellen Code damit fand. Von den Wörtern genügen zwei oder drei. Gibt es keinen Kasten, hat das Modell nicht weitergesucht.

> Jetzt entscheidet das Modell selbst: Genügt das?

Hat es weitergesucht:

> Diesmal nicht. Hier stehen seine eigenen Suchwörter: … Gesucht wird nach Wörtern und nach Sinn, mit den Zahlen von vorhin. Das brachte … neue Stellen, sie stehen gleich darunter. Das ist der Agent: Er entscheidet selbst, ob und wonach er sucht.

Hat es nicht weitergesucht:

> Diesmal ja, es sucht nicht weiter. Auch das ist ein Entscheid, und er kann beim nächsten Mal anders ausfallen. Im gespeicherten Lauf von vorhin hat es weitergesucht.

### Schritt 4 · 4:30 bis 5:25 · Entwurf und Prüfung

**Klicken:** Kachel «Entwurf», mit dem Finger einer Linie folgen, dann Kachel «Prüfung», dort auf eine durchgestrichene Nummer. Zahlen ablesen, nie vorher ankündigen. Den Wortlaut einer zurückgehaltenen Aussage zeigt die Seite nicht, nur Nummer und Grund. Unter der Überschrift steht dort klein auch die Zahl von Folie 8, 35 von 71. Hier nicht vorlesen.

> Aus diesen Stellen hat das Modell einen Entwurf geschrieben, … Aussagen. Jede Linie zeigt, welche Stelle es als Beleg nennt. Das ist ein KI-Text und noch keine Antwort. Denn ob die Stelle das wirklich sagt, wurde erst danach geprüft. Code vergleicht Zahlen und Fundstellen. Dann lesen zwei andere Modelle nach. … haben bestanden, … werden zurückgehalten. Hier zum Beispiel, und das ist der Grund: …

Wurde nichts zurückgehalten, fällt der letzte Satz weg.

Steht rechts neben der Überschrift, dass freigegebene Gründe fehlen:

> Und Code zählt nach: Nicht alle Gründe für die Tarifänderung, die ich freigegeben habe, stehen hier.

Steht die Zeile nicht da, fällt der Satz weg. Die Zahl nie vorher ankündigen, und bei Schritt 5 nicht sagen, dass dort alle Gründe stehen: Die Kachel «Antwort» zeigt einen Auszug, alle stehen unter «Ganze Antwort mit allen Belegen».

### Schritt 5 · 5:25 bis 6:10 · Antwort und Original

**Klicken:** Kachel «Antwort». Rechts ist der Satz im Original schon markiert. Beim letzten Satz «Original öffnen», dann steht die ganze Seite da.

> Und jetzt kommt das Wichtigste: Dieser Entwurf ist nicht die Antwort. Auch was alle Prüfungen besteht, ist nicht immer belegt. Die Zahl dazu stand eben auf der Seite, ich komme darauf zurück. Darum baut Code die Antwort, aus amtlichen Werten und aus Sätzen, die ich freigegeben habe. Hier steht sie: Die Erhöhung gleicht die tiefere Auftragstaxe aus. Und hier ist der Satz im Original, im Kommentar des BAG, Seite 6.

## Folie 5 · 6:10 bis 6:45 · Der Code

**Blick auf die Uhr:** 6:25, geplant 6:10. Bist du dann noch nicht so weit, sagst du bei Folie 10 nur die zwei Sätze aus der Tabelle oben.

Zurück zum PDF, Folie 5.

**Zeigen:** bei «die zweite Zeile» auf buildAnswer, bei «die dritte» auf die Bedingung, bei «hat es frei» auf off.

> Und so sieht das im Code aus, beim Klick auf «Fragen». Die zweite Zeile verlangt die Antwort: Code baut sie aus Tarifwerten und freigegebenen Sätzen. Erst die dritte fragt, ob überhaupt ein Modell eingerichtet ist. Wenn nicht, hat es frei, und die Antwort kommt trotzdem. Das Modell darf also suchen und entwerfen, aber die Antwort hängt nicht von ihm ab.

## Folie 6 · 6:45 bis 7:50 · Suche und Agent

**Zeigen:** bei «nach Wörtern» und «nach Sinn» die zwei Wege, dann die ersten fünf Treffer, ab «Drei Wege» die drei gleich langen Reihen.

> Funktioniert das auch? Was die Suche nicht findet, kann kein Modell belegen. Gesucht wird doppelt: nach Wörtern, gut für Nummern, und nach Sinn, gut für Umschreibungen. Zu 76 Fragen habe ich vorher die Belegsätze markiert. Bei 73 standen alle unter den ersten fünf Treffern. Die Fragen waren aber leicht. Und der Agent? Drei Wege bekamen dieselben 19 Fragen: eine feste Suche mit zehn Stellen, der Agent, und ein erweiterter Agent, der zuerst aufschreibt, was die Frage verlangt. Jeder löste 18. Auch bei 20 anderen Fragen zeigte sich kein Vorteil. Die Antwort, die Code baut, blieb mit einem Agenten in 36 von 36 Läufen gleich. Die fertige Ansicht kam im Median später. Darum ist bei den 174 Änderungen die einfache Suche voreingestellt.

## Folie 7 · 7:50 bis 9:05 · Das Prüfmodell

**Zeigen:** bei «Eine davon sagt richtig» das Beispiel, bei «dreimal Ja» das Ja, dann die drei Reihen von oben nach unten, bei «erlaubt waren vier» die Linie. Bis dahin nichts zeigen.

> Kann ein Modell ganze Antworten prüfen? An 20 Antworten von Claude habe ich vier Prüfmodelle gemessen. Nur eines urteilte ähnlich genug wie ich. Eine Fachperson mit Tariferfahrung urteilte blind, bei 14 gleich wie ich, sonst strenger. Gemessen an ihr genügt auch dieses nicht. Ich fand keine davon falsch. Darum beurteilte ich neue Antworten, bis 20 falsche oder irreführende da waren. Eine davon sagt richtig, dass der gefragte Grenzwert im Kommentar fehlt. Daneben ordnet sie einen Labortest falsch zu. Die neuere Version des Prüfmodells sagte dreimal Ja. Von den 20 bekamen in jedem der drei Durchgänge drei ein volles Ja. Ganz oder teilweise richtig nannte sie 14, 12 und 12, erlaubt waren vier. Das ist klar zu viel: Ein Prüfmodell allein genügt nicht. Im Produkt prüft sie einzelne Aussagen, eine andere Aufgabe. 20 Fragen sind wenig, geplant waren 30. Nur fünf Themen hatte noch kein aufgezeichneter Lauf gesehen.

## Folie 8 · 9:05 bis 9:55 · Was beim Nutzer ankommt

**Zeigen:** zuerst die drei Gruppen ganzer, halber und offener Kreise, ab «Heute baut Code» die drei Runden von oben nach unten.

> Was kommt beim Nutzer an? Früher schrieb das Modell die Antwort, gezeigt wurde nur, was alle Prüfungen bestand. Trotzdem waren 35 von 71 Aussagen nicht voll belegt, die Zahl von vorhin. Meist blieb der Bezug zur gefragten Position offen. Heute baut Code die Antwort. Bewusst ausgewählte Antworten beurteilte ich am Original, in drei Runden: korrekt, vollständig, brauchbar? In der ersten hatte ich an acht von 20 etwas auszusetzen, eine war irreführend. In der zweiten fehlten bei zehn Antworten zwei Sätze. Nach der Korrektur fand ich dort keine Lücke mehr. Über alle 174 sagt das nichts.

## Folie 9 · 9:55 bis 10:30 · LoRA

**Blick auf die Uhr:** 10:10, geplant 9:55. Bist du dann noch nicht so weit, sagst du nur den einen Satz aus der Tabelle oben.

**Zeigen:** zuerst die Regel, dann Modell 2 und 3, dann Modell 1, das weniger fand, zuletzt den Satz zum Produkt.

> Ein getrenntes Experiment, neben dem Produkt: Ein kleines Modell bekam ein Nachtraining, LoRA genannt, damit es Änderungen aus dem Kommentar herausliest. Hilft es, wenn ich die Trainingsdaten von Hand korrigiere und neu trainiere? Zwei von drei Modellen nannten danach deutlich mehr betroffene Positionen, eines keine mehr. Meine vorher festgelegte Regel verlangt einen Gewinn bei allen dreien, darum ist das Ergebnis nicht entscheidbar. Das Produkt verwendet kein nachtrainiertes Modell.

## Folie 10 · 10:30 bis 10:55 · Zwei Agenten

**Zeigen:** die drei Reihen von oben nach unten, zuletzt die des grossen Modells allein.

> Noch ein Versuch neben dem Produkt, mit zwei Agenten: Ein kleines Modell sucht im Kommentar den Grund einer Änderung, ein grosses streicht, was nicht passt. Zusammen lasen sie 13 von 30 Änderungen fehlerfrei, das kleine allein nur 7. Das grosse allein schaffte aber 23. Mehr Agenten heisst also nicht automatisch besser.

## Folie 11 · 10:55 bis 11:45 · Was schwierig war, was bleibt

**Zeigen:** «Schwierig» beim ersten Satz, «Gelernt» bei «zuerst die Eingabe», «Grenze» bei «Die Grenzen», ganz am Schluss den Balken, der aus dem Bild läuft.

> Kann KI amtliche PDFs erklären, ohne etwas zu erfinden? Allein nicht: Modelle schrieben mehr, als belegt war, und auch Prüfer muss man prüfen. Darum baut Code die Antwort. Gelernt habe ich: zuerst die Eingabe ansehen, dann das Modell wechseln. Amtliche Dateien können voneinander abweichen. Die Grenzen: Das Urteil hängt von der Person ab, und nicht alle 174 Antworten sind beurteilt. Die Kosten: Die Auftragstaxe sinkt um 5 Franken. Mein Kontostand sank um rund 600 Franken. Und da sind die Abos noch nicht dabei. Vielen Dank, ich freue mich auf Ihre Fragen.

## Danach: die Diskussion

Ohne Zeitangabe, das gehört nicht zu den 11:45. Folie 11 bleibt stehen. Der Anhang steht nur im PDF. Fragt jemand nach den Hilfsmitteln oder den Quellen: A9, die letzte Seite.

> Darf ich mit einer Frage an Sie beginnen? Welche Entscheidung würden Sie dem Modell überlassen, und welchen Beleg würden Sie dafür verlangen?

Antwortet niemand, gib deine eigene Antwort. Ein Vorschlag, sag es in deinen Worten:

> Ich würde ihm die Suche überlassen, den Entscheid nicht. Und als Beleg verlange ich den Satz im Original.

## Wenn in der Demo etwas nicht geht

Am Tag selbst einmal zum Aufwärmen «Fragen» anklicken und auf die Kachel «Prüfung» schauen, solange sie arbeitet: Dort muss «Code und zwei Prüfmodelle in der Cloud» stehen. Steht dort nur «Code», fehlt der Schlüssel der Prüfmodelle, und die Seite zeigt fast keine Aussage. Ein Lauf mit dieser Frage dauert mit Claude etwas über eine Minute. Danach die Seite neu laden.

Vor dem Vortrag zwei Tabs mit der Demo öffnen. Im ersten steht die Frage da, «Fragen» ist noch nicht angeklickt. Im zweiten «Früheren Lauf ansehen, ohne Modellaufruf» anklicken und den Tab so stehen lassen. Während ein Lauf läuft, zeigt die Seite diesen Link nämlich nicht. «Fragen» nur im ersten Tab anklicken, nie in beiden: Ein zweiter Lauf wartet, bis der erste fertig ist.

| Was passiert | Was du tust |
|---|---|
| Bei Schritt 3 steht noch «Das Modell liest und entscheidet» | «Es liest gerade.» Höchstens zehn Sekunden warten, dann zum zweiten Tab wechseln, wie in der nächsten Zeile |
| Bei Schritt 4 läuft die Prüfung noch | «Das Modell arbeitet noch. Ich zeige so lange einen früheren Lauf.» Zum zweiten Tab wechseln. Unten steht dort GESPEICHERT mit Datum. Gleiche Kacheln, gleicher Text, Zahlen ablesen |
| Fehlermeldung, kein Netz, kein Anbieter | auch zum zweiten Tab, dazu: «Dieser Lauf ist gespeichert, vom 20. Dezember.» Die Kachel «Antwort» braucht kein Modell |
| Das Modell hat keine Aussage durch die Prüfung gebracht | «Diesmal ist nichts durchgekommen. Lieber keine Aussage als eine falsche.» Dann weiter zu «Antwort» |
| Unter «Prüfung» steht eine Aussage, nach der 10 Franken Kürzung beschlossen seien | «Hier sieht man, warum das nur ein Entwurf ist: Zehn Franken waren die Empfehlung, beschlossen sind fünf. Das Modell hat beides verwechselt, und die Prüfung hat es nicht gemerkt.» Dann «Antwort» anklicken: «Hier steht der amtliche Wert, von 21.6 auf 16.6 Taxpunkte, also fünf Franken.» |
| Dort steht, zehn Franken seien empfohlen worden | Das stimmt. Nichts sagen. Fragt jemand: «Zehn Franken hat der Runde Tisch empfohlen, beschlossen sind fünf.» |
| Es sind mehr als 20 Aussagen, darum keine Linien | Eine Aussage anklicken: «Zu jeder Aussage nennt es die Stelle.» Die Seite lässt sich nach unten schieben |
| Unter «Prüfung» steht ein Hinweis statt 35 von 71 | Bei Schritt 5 statt «Die Zahl dazu stand eben auf der Seite, ich komme darauf zurück» sagen: «Wie oft, zeige ich gleich.» Bei Folie 8 fällt «die Zahl von vorhin» weg |
| Die Seite geht gar nicht auf | Folie 4, dann A1 |
| Etwas ausserhalb des Change Analyst wird verlangt | «Das gehört nicht zu dieser Projektarbeit.» Einzelheiten auf A6 |
| Jemand will die Versuche sehen | Folie 10 und A4. Die Seiten der zwei Versuche öffnen als Datei, ohne Modell und ohne Schlüssel: `experiments/reason-review/page/index.html` und `experiments/context-search/page/index.html` |

## Wenn eine andere Position gewünscht wird

Das gehört in die Diskussion, nicht in die 11:45, und braucht kein Modell.

1. Unten auf «Alle 174 Änderungen» klicken.
2. Nummer bei «Nummer oder Bezeichnung suchen» eintippen, Enter.
3. «Einfache Suche» wählen, dann «Fragen».

Sag dazu, dass die Antwort länger ist als das, was du zeigst. Zwei vorbereitete Beispiele:

- **1374.00**, leicht zu verstehen: «Ab dem 1. Juli 2026 sinkt der Tarif um 1.3 Taxpunkte, von 13.1 auf 11.8.» Darunter: «Der BAG-Kommentar nennt eine Kürzung um 10 %. Das ergibt 11.79 Taxpunkte, auf eine Dezimalstelle gerundet 11.8.»
- **6299.61**, wo amtliche Dateien voneinander abweichen: Direkt unter der Korrektur der Gesetzesnummer steht, welche Datei noch die alte druckt.

Ist die Nummer nicht unter den 174, gibt es nichts zu fragen. Die Seite sagt gleich unter dem Suchfeld, was die vier Dateien belegen, zum Beispiel: «1021.00 Albumin: keine Änderung zwischen den Fassungen vom 1. Januar 2026 und vom 1. Juli 2026. Der Tarif beträgt in beiden 2.3 Taxpunkte.» Oder sie sagt, dass die Nummer in keiner der beiden Fassungen steht. 6299.50 hat dort einen eigenen Hinweis.

**Wenn jemand fragt: «Und was weiss ich nicht?»** «Alle 174 Änderungen», das Paar 4700.00 und 1368.00, «Fragen». Von den Aussagen zuoberst zwei Bildschirmhöhen nach unten scrollen, bis zum ersten Block «Stand des Freigabebogens». Dann sagen: «Auch das steht hier: Bei zwei von sechs Sätzen fand der Code keine Verbindung zur Position. Darum sind sie nicht entschieden.»

«Modell ordnet» nicht live auf dem lokalen Weg zeigen: Am 26. Dezember gab das lokale Modell nur für eine von drei Antworten eine vollständige Reihenfolge, für das Paar der Demo keine. Die Seite behält dann die feste und sagt es.

## Glossar

| Wort | Was es heisst |
|---|---|
| KI | Programme, die aus Beispielen gelernt haben |
| PDF | ein Dateiformat für Dokumente |
| BAG | das Bundesamt für Gesundheit |
| Analysenliste | die amtliche Liste, was ein Labor der Krankenkasse verrechnen darf |
| Position | die Nummer einer Untersuchung in dieser Liste |
| Taxpunkt, TP | die Einheit des Preises, ein Taxpunkt ist ein Franken |
| Tarif, Tarifwert | der Preis einer Position, in Taxpunkten |
| Fassung | die Liste, wie sie ab einem bestimmten Tag gilt |
| Kommentar | das PDF, in dem das BAG die Änderungen begründet |
| Auftragstaxe | ein Betrag, den das Labor pro Auftrag verrechnet. In der Liste steht bei 4700.00: «Einmal pro Auftrag und pro Tag verrechenbar.» |
| Neugeborenen-Screening | die Untersuchung von Neugeborenen auf angeborene Krankheiten |
| Beleg, Fundstelle | die Stelle im Original |
| Code | ein gewöhnliches Programm, das nach festen Regeln arbeitet |
| Parsing | den Text aus dem PDF lesen |
| Stelle, Chunking | ein kurzes Stück Text; das Zerschneiden in solche Stücke |
| Embedding, Vektor | aus Text werden Zahlen; die Zahlenreihe heisst Vektor |
| Suchmodell | ein Modell, das Text in Zahlen verwandelt und selbst nichts schreibt |
| Vektorindex, Index | die Sammlung der Stellen mit ihren Zahlen, in der gesucht wird |
| BM25 | ein bewährtes Verfahren, das nach Wörtern sucht |
| Hybridsuche, Retrieval | nach Wörtern und nach Sinn suchen; das Holen der passenden Stellen |
| LLM, Sprachmodell, Modell | ein Programm, das Text liest und schreibt, zum Beispiel Claude |
| Prompt | der Auftrag an das Modell, in Worten |
| RAG | dem Sprachmodell werden passende Unterlagen mitgegeben |
| Agent | ein Sprachmodell, das selbst entscheidet, ob es noch einmal sucht |
| Tool, Tool Use | ein Werkzeug, das das Modell aufrufen darf; hier die Suche |
| ReAct | ein Muster: das Modell überlegt, handelt, sieht das Ergebnis |
| Generation, Entwurf | das Schreiben des Modells; sein Text heisst hier Entwurf |
| Prüfmodell, LLM-as-a-Judge | ein zweites Modell, das nachliest und urteilt |
| astra, carbon, jev, luna | die Kurznamen der vier gemessenen Prüfmodelle |
| Kappa | ein Mass dafür, wie oft zwei gleich urteilen, der Zufall abgezogen |
| Freigabe | ein Mensch hat einen Satz geprüft und zugelassen |
| Kontext | was das Modell zu einer Stelle mitbekommt |
| LoRA, Nachtraining | ein kleines zusätzliches Training eines Modells |
| Trainingsdaten | die Beispiele, aus denen beim Nachtraining gelernt wird |
| Leser, Gegenleser | im Versuch: ein Modell liest, ein zweites streicht |
| Prüfsumme | eine Zahl, die sich ändert, sobald sich die Datei ändert |
