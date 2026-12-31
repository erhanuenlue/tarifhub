# Drehbuch der Schlusspräsentation

Vortrag 11:45 Minuten, darin die Live-Demo mit 3:30. Bis 12:00 bleiben 15 Sekunden Reserve. Danach folgen Fragen, die Antworten dazu stehen in [fragenliste.md](fragenliste.md).

So liest du dieses Blatt: Eingerückte Zeilen sprichst du. «…» heisst: von der Seite ablesen. **Zeigen** und **Klicken** sind Anweisungen. Alle Zeiten sind geschätzt: vor dem Vortrag mit der Uhr proben.

## Zwei Blicke auf die Uhr

Die Uhr startet mit Folie 1. Zwischen den zwei Blicken nicht rechnen, einfach weiterreden.

| Uhr | Geplant | Bist du dann noch nicht so weit |
|---|---|---|
| 6:30, Folie 6 | 6:15 | Auf Folie 7 nach «Die Fragen waren aber leicht.» direkt weiter mit «Und der Agent?». Der Versuch steht im Bild und auf A8. Das spart rund 16 Sekunden |
| 10:20, Folie 10 | 10:05 | Folie 10 nur zeigen und einen Satz sagen: «Ein getrenntes Experiment, ein Nachtraining für ein kleines Modell: Nach meiner vorher festgelegten Regel ist es nicht entscheidbar, und das Produkt verwendet es nicht.» Dann weiter. Das spart rund 20 Sekunden |

Nie gekürzt werden die Demo, der Code auf Folie 6, die Folien 8 und 9 und die Grenzen auf Folie 11.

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

4. Endet der Start der API mit «Missing database», führe zuerst `scripts/analyst provision --start-manifest data/manifests/bag-al-start.json` aus und starte sie nochmals. Steht auf <http://127.0.0.1:3000/change-analyst> «Noch kein vorbereiteter Vergleich gespeichert», importiere unter «Neue Ausgabe importieren» die Fassung vom 1. Juli 2026. Der Import braucht das lokale Ollama.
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

## Folie 1 · 0:00 bis 0:10 · Titel

**Zeigen:** noch nichts, du stellst dich vor.

> Guten Tag, ich bin Erhan Ünlü. Meine Frage war: Kann KI amtliche PDFs erklären, ohne etwas zu erfinden?

## Folie 2 · 0:10 bis 1:05 · Zwei Tarife

**Zeigen:** bei «hier sind zwei davon» die zwei Namen links, bei «Die Auftragstaxe sinkt» den oberen Balken mit dem leeren Stück, bei «steigt der Tarif» den unteren mit dem blauen Stück, bei «Warum?» beide Stücke.

> Ein Amt veröffentlicht neue PDFs, und jemand muss wissen, was sich geändert hat und warum. Mein Beispiel ist die Analysenliste des Bundesamts für Gesundheit, kurz BAG. Darin steht, was ein Labor der Krankenkasse verrechnen darf. Auf den 1. Juli 2026 ändern sich 174 Positionen, hier sind zwei davon. Die Auftragstaxe sinkt, ein Betrag, den das Labor pro Auftrag verrechnet. Gleichzeitig steigt der Tarif für eine Untersuchung bei Neugeborenen. Warum? Wer das falsch versteht, rechnet falsch ab. Die Software, die ich als Basis übernommen habe, kennt die Werte, aber nicht die Gründe. Neu ist: Man kann nach dem Warum fragen und sieht den Beleg im Original.

## Folie 3 · 1:05 bis 1:50 · Zu Zahlen

**Zeigen:** von links nach rechts: die zwei Stapel der PDF, die hervorgehobene Stelle mit Seite und Abschnitt, die vier Zahlen, die zwei Suchen mit ihren Plätzen, zuletzt unten rechts den Tarifwert.

> Damit KI in PDFs suchen kann, müssen sie vorbereitet sein. Code zerlegt die zwei Kommentare des BAG von 2026 in 43 kurze Stellen. Jede behält Seite und Abschnitt, darum führt später jeder Satz zurück ins Original. Dann macht ein KI-Modell auf meinem Mac aus jeder Stelle 1024 Zahlen, einen Vektor. Ähnlicher Sinn ergibt ähnliche Zahlen. Gesucht wird doppelt: nach Wörtern, gut für Nummern, und nach Sinn, gut für Umschreibungen. Die Tarifwerte liegen getrennt davon, in der übernommenen Software. Werte werden nachgeschlagen, nie geraten.

## Folie 4 · 1:50 bis 2:45 · Agent und Prüfung

**Zeigen:** links die fünf dunklen Striche, dann den Kasten «Agent» mit den Suchwörtern und den blauen Strichen, dann die Kurven zu den Punkten, zuletzt rechts die drei «zurückgehalten».

> Ein Sprachmodell ist wie eine junge Hilfskraft: belesen, aber viel zu selbstsicher. RAG gibt ihr eine Mappe mit passenden Unterlagen. Das ist ein gespeicherter Lauf zu unserer Frage. Jeder Strich links ist eine Stelle aus dem Kommentar zum 1. Juli. Code legt fünf davon in die Mappe, sie nennen unsere Tarife oder das Datum. Das Modell entscheidet: Fünf reichen nicht. Es sucht mit eigenen Wörtern weiter und findet fünf neue, hier hellblau. Ein Modell, das so selbst entscheidet, heisst Agent. Dann schreibt es einen Entwurf, 15 Aussagen mit Fundstellen. Und dann wird geprüft: Code vergleicht Zahlen und Fundstellen, zwei andere Modelle lesen nach. Drei Aussagen werden zurückgehalten.

## Folie 5 · 2:45 bis 6:15 · Live: eine Frage, fünf Schritte

**Zeigen:** die fünf Kacheln einmal von links nach rechts, während du den ersten Satz sagst, dann zum ersten Tab der Demo.

### Schritt 1 · 2:45 bis 3:10 · Eine Frage, ein Klick

**Klicken:** Tab der Demo, Ansicht «Frage». Neben «Fragen» steht «Claude, in der Cloud». Auf «Fragen», dann sofort auf die Kachel «Suche». So bleibt die Seite beim Schritt, über den du sprichst.

> Das sehen wir jetzt live. Dieselbe Frage: Zwei Tarife ändern sich am selben Tag, warum? Ein Klick auf «Fragen», und ein echtes Sprachmodell beginnt zu arbeiten. Hier ist es Claude, in der Cloud. Es ginge auch mit einem kleineren auf meinem Mac.

### Schritt 2 · 3:10 bis 3:45 · Suche

**Zu sehen:** Kachel «Suche», links oben die ersten fünf Stellen, jede mit ihrer Seite. Hat das Modell inzwischen weitergesucht, stehen darunter schon sein gestrichelter Kasten und neue Stellen. Davon sprichst du erst beim nächsten Schritt.

> Zuerst die Suche. Hier oben sind die ersten fünf Stellen aus dem Kommentar, jede mit ihrer Seite. Code hat sie gewählt, wie vorhin im Bild. Das ist die Mappe. Mehr aus dem Kommentar hatte das Modell am Anfang nicht vor sich. Und in seinem Auftrag steht: Verwende nur, was in diesen Stellen steht.

### Schritt 3 · 3:45 bis 4:35 · Agent

**Klicken:** Kachel «Agent», dann links auf den gestrichelten Kasten. Rechts stehen jetzt die Suchwörter ganz und darunter, wie viele neue Stellen Code damit fand. Von den Wörtern genügen zwei oder drei. Gibt es keinen Kasten, hat das Modell nicht weitergesucht.

> Jetzt entscheidet das Modell selbst: Genügt das?

Hat es weitergesucht:

> Diesmal nicht. Hier stehen seine eigenen Suchwörter: … Gesucht wird nach Wörtern und nach Sinn, mit den Zahlen von vorhin. Das brachte … neue Stellen, sie stehen gleich darunter. Das ist der Agent: Er entscheidet selbst, ob und wonach er sucht.

Hat es nicht weitergesucht:

> Diesmal ja, es sucht nicht weiter. Auch das ist ein Entscheid, und er kann beim nächsten Mal anders ausfallen. Im gespeicherten Lauf von vorhin hat es weitergesucht.

### Schritt 4 · 4:35 bis 5:30 · Entwurf und Prüfung

**Klicken:** Kachel «Entwurf», mit dem Finger einer Linie folgen, dann Kachel «Prüfung», dort auf eine durchgestrichene Nummer. Zahlen ablesen, nie vorher ankündigen. Den Wortlaut einer zurückgehaltenen Aussage zeigt die Seite nicht, nur Nummer und Grund. Unter der Überschrift steht dort klein auch die Zahl von Folie 9, 35 von 71. Hier nicht vorlesen.

> Aus diesen Stellen hat das Modell einen Entwurf geschrieben, … Aussagen. Jede Linie zeigt, welche Stelle es als Beleg nennt. Das ist ein KI-Text und noch keine Antwort. Denn ob die Stelle das wirklich sagt, wurde erst danach geprüft. Code vergleicht Zahlen und Fundstellen. Dann lesen zwei andere Modelle nach. … haben bestanden, … werden zurückgehalten. Hier zum Beispiel, und das ist der Grund: …

Wurde nichts zurückgehalten, fällt der letzte Satz weg.

Steht rechts neben der Überschrift, dass freigegebene Gründe fehlen:

> Und Code zählt nach: Nicht alle Gründe für die Tarifänderung, die ich freigegeben habe, stehen hier.

Steht die Zeile nicht da, fällt der Satz weg. Die Zahl nie vorher ankündigen, und bei Schritt 5 nicht sagen, dass dort alle Gründe stehen: Die Kachel «Antwort» zeigt einen Auszug, alle stehen unter «Ganze Antwort mit allen Belegen».

### Schritt 5 · 5:30 bis 6:15 · Antwort und Original

**Klicken:** Kachel «Antwort». Rechts ist der Satz im Original schon markiert. Beim letzten Satz «Original öffnen», dann steht die ganze Seite da.

> Und jetzt kommt das Wichtigste: Dieser Entwurf ist nicht die Antwort. Auch was alle Prüfungen besteht, ist nicht immer belegt. Die Zahl dazu stand eben auf der Seite, ich komme darauf zurück. Darum baut Code die Antwort, aus amtlichen Werten und aus Sätzen, die ich freigegeben habe. Hier steht sie: Die Erhöhung gleicht die tiefere Auftragstaxe aus. Und hier ist der Satz im Original, im Kommentar des BAG, Seite 6.

## Folie 6 · 6:15 bis 6:50 · Der Code

**Blick auf die Uhr:** 6:30, geplant 6:15. Bist du dann noch nicht so weit, lässt du auf Folie 7 den Versuch weg, siehe die Tabelle oben.

**Zeigen:** oben den Auftrag, bei «Nimm nur die Stellen» die erste Zeile, bei «nenne zu jeder Aussage die Stelle» die Zeile mit den citations, dann in der Mitte das Werkzeug mit query und seeking, zuletzt unten _bm25 und _dense.

> So sieht das im Code aus. Oben der Auftrag an das Modell: Nimm nur die Stellen, die du bekommst, und nenne zu jeder Aussage die Stelle. In der Mitte sein Werkzeug, die Suche. Das Modell muss angeben, womit es sucht und was ihm noch fehlt. Unten sucht Code damit doppelt, nach Wörtern und nach Sinn. Das Modell kann seinen Auftrag aber verletzen. Darum wird danach geprüft.

## Folie 7 · 6:50 bis 8:10 · Die Suche

**Zeigen:** links die Punkte, dann die drei offenen, dann «Die Fragen waren leicht», dann rechts die drei Reihen von oben nach unten, zuletzt unten rechts «kein Vorteil gezeigt».

> Funktioniert das auch? Was die Suche nicht findet, kann kein Modell belegen. Zu 76 Fragen habe ich vorher die Belegsätze markiert. Bei 73 standen alle unter den ersten fünf Treffern. Die Fragen waren aber leicht. Für schwierigere, über neun Kommentare, gibt es einen Versuch neben dem Produkt: Ein Modell schreibt zu jeder Stelle, wovon sie handelt. Das half bei 25 von 59 Fragen, bei 7 schadete es. Und der Agent? Vier andere Fragen brauchten zusammen 13 Belege. Zehn feste Stellen brachten elf davon, der Agent mit höchstens zehn alle 13. Zwei grössere Messungen, mit 19 und 20 Fragen, zeigten aber keinen Vorteil. Bei den 19 auch nicht mit einem erweiterten Agenten, der zuerst aufschreibt, was die Frage verlangt. An der Antwort, die Code baut, änderte ein Agent, der nur sucht, in 36 von 36 Läufen nichts, er war langsamer. Darum ist bei den 174 Änderungen die einfache Suche voreingestellt.

## Folie 8 · 8:10 bis 9:15 · Die Prüfmodelle

**Zeigen:** links die vier Zeilen und die Linie «verlangt: 0.6», dann den Punkt von astra rechts der Linie, dann die offenen Punkte links der Linie, bei «fünf andere falsche» die Zeile unter der langen Linie, ab «Darum beurteilte ich» rechts die drei Gruppen von oben nach unten.

> Kann ein Modell ganze Antworten prüfen? An 20 Antworten von Claude habe ich vier Prüfmodelle gemessen. Nur eines urteilte ähnlich genug wie ich. Eine Fachperson mit Tariferfahrung urteilte blind, bei 14 gleich wie ich, sonst strenger. Gemessen an ihr genügt auch dieses nicht. Ich fand keine davon falsch, und fünf andere falsche erkannte es nicht. Darum beurteilte ich neue Antworten, bis 20 falsche oder irreführende da waren. Die neuere Version erkannte in drei Durchgängen 14, 12 und 12 davon nicht, erlaubt waren vier. Das ist klar zu viel: Ein Prüfmodell allein genügt nicht. Auch im Ganzen wich sie zu stark von mir ab. Im Produkt prüft sie einzelne Aussagen, eine andere Aufgabe. 20 Fragen sind wenig, geplant waren 30. Nur fünf Themen hatte noch kein aufgezeichneter Lauf gesehen.

## Folie 9 · 9:15 bis 10:05 · Was beim Nutzer ankommt

**Zeigen:** links die 35 und die zwei Gruppen von Kästchen, dann rechts die Runden von oben nach unten.

> Was kommt beim Nutzer an? Früher schrieb das Modell die Antwort, gezeigt wurde nur, was alle Prüfungen bestand. Trotzdem waren 35 von 71 Aussagen nicht voll belegt, die Zahl von vorhin. Meist blieb der Bezug zur gefragten Position offen. Heute baut Code die Antwort. Bewusst ausgewählte Antworten beurteilte ich am Original, in drei Runden: korrekt, vollständig, brauchbar? In der ersten hatte ich an acht von 20 etwas auszusetzen, eine war irreführend. In der zweiten fehlten bei zehn Antworten zwei Sätze. Nach der Korrektur fand ich dort keine Lücke mehr. Über alle 174 sagt das nichts.

## Folie 10 · 10:05 bis 10:40 · LoRA

**Blick auf die Uhr:** 10:20, geplant 10:05. Bist du dann noch nicht so weit, sagst du nur den einen Satz aus der Tabelle oben.

**Zeigen:** oben die Regel, dann die Reihen von Modell 2 und 3, links vor und rechts nach der Korrektur, dann die leere Reihe von Modell 1, zuletzt unten den Satz zum Produkt.

> Ein getrenntes Experiment, neben dem Produkt: Ein kleines Modell bekam ein Nachtraining, LoRA genannt, damit es Änderungen aus dem Kommentar herausliest. Hilft es, wenn ich die Trainingsdaten von Hand korrigiere und neu trainiere? Zwei von drei Modellen nannten danach deutlich mehr betroffene Positionen, eines keine mehr. Meine vorher festgelegte Regel verlangt einen Gewinn bei allen dreien, darum ist das Ergebnis nicht entscheidbar. Das Produkt verwendet kein nachtrainiertes Modell.

## Folie 11 · 10:40 bis 11:35 · Was schwierig war, was bleibt

**Zeigen:** die vier Spalten von links nach rechts: «Schwierig» beim ersten Satz, «Gelernt» bei «zuerst die Eingabe», «Grenze» bei «Das Urteil hängt von der Person ab», «Versuch» bei «In einem Versuch neben dem Produkt».

> Kann KI amtliche PDFs erklären, ohne etwas zu erfinden? Allein nicht: Modelle schrieben mehr, als belegt war, und auch Prüfer muss man prüfen. Darum baut Code die Antwort. Gelernt habe ich: zuerst die Eingabe ansehen, dann das Modell wechseln. Und amtliche Dateien können voneinander abweichen. Die Grenzen: Das Urteil hängt von der Person ab, und nicht jede der 174 Antworten hat jemand beurteilt. In einem Versuch neben dem Produkt lesen zwei Agenten: Ein kleines Modell sucht den Grund einer Änderung, ein grosses streicht, was nicht passt. Bei vier von 30 fand ich keinen. Das kleine nannte trotzdem einen, das grosse strich ihn.

## Folie 12 · 11:35 bis 11:45 · Hilfsmittel, Quellen, Fragen

Bleibt während der Diskussion stehen.

> Hier stehen die Hilfsmittel und die Quellen. Vielen Dank, ich freue mich auf Ihre Fragen.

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
| Unter «Prüfung» steht ein Hinweis statt 35 von 71 | Bei Schritt 5 statt «Die Zahl dazu stand eben auf der Seite, ich komme darauf zurück» sagen: «Wie oft, zeige ich gleich.» Bei Folie 9 fällt «die Zahl von vorhin» weg |
| Die Seite geht gar nicht auf | Folien A1.1 bis A1.3 |
| Etwas ausserhalb des Change Analyst wird verlangt | «Das gehört nicht zu dieser Projektarbeit.» Einzelheiten auf A6 |
| Jemand will die Versuche sehen | A8. Die Seiten der zwei Versuche öffnen als Datei, ohne Modell und ohne Schlüssel: `experiments/reason-review/page/index.html` und `experiments/context-search/page/index.html` |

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
| Sprachmodell, Modell | ein Programm, das Text liest und schreibt, zum Beispiel Claude |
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
