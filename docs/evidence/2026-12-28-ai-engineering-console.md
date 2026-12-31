# 28. Dezember 2026 · Eine Seite zeigt, wie das KI-System arbeitet

**`/change-analyst` zeigt neu auf einer Seite, wie das KI-System arbeitet, und jeder Schritt trägt den Namen, den er im AI Engineering hat.** Eine Frage zu den Tarifen ist
das Beispiel. Nach einem Klick auf «Fragen» laufen fünf Schritte sichtbar ab, und jede Bewegung folgt einer Meldung des Servers.

Neu sind nur Anzeige, Navigation und eine Meldung über den Fortschritt. Antwort, Suche, Prompts, Modelle, Prüfungen, Freigaben und gespeicherte Messungen sind
dieselben ([Vergleich](#ist-das-system-dasselbe)). Die bisherige Seite steht ganz unter `/change-analyst/alle-aenderungen`.

## Was sich ändert

| Ansicht | Was man sieht | Begriff |
| --- | --- | --- |
| «Vorbereitung» | wie aus dem PDF des BAG Stellen, Vektoren und ein Index werden, am echten Index der Fassung vom 1. Juli 2026 | Chunking, Embedding, Vektorindex |
| «Frage» | Suche, Agent, Entwurf, Prüfung und Antwort nach einem Klick auf «Fragen» | Retrieval, Tool Use, Generation, LLM-as-a-Judge |
| «Messung» | was jeder Schritt gemessen leistet, mit Zahl, Grenze und Nachweis, auch das Finetuning | Evaluation, Finetuning |

**Vorher,** das Fenster nach dem Klick auf «Fragen»:

![Vorher: die Seite springt zur Antwort, die Code gebaut hat; vom KI-System ist nichts zu sehen](2026-12-28-ai-engineering-console/vorher.webp)

**Nachher,** während das Modell den Entwurf schreibt, und nach der Prüfung (Lauf mit Claude vom 28. Dezember):

![Während des Laufs: links die Stellen, die das Modell liest, dazwischen seine eigenen Suchwörter, die Kachel «Entwurf» läuft](2026-12-28-ai-engineering-console/lauf.webp)

![Nach dem Lauf: Linien von den Stellen zu den bestandenen Aussagen, zurückgehaltene Nummern durchgestrichen, rechts die gewählte Aussage mit ihren Belegen](2026-12-28-ai-engineering-console/pruefung.webp)

**Die gültige Antwort** baut weiterhin Code:

![Antwort: die eingefrorenen Werte mit Version und Prüfsumme, daneben die Seite des BAG mit der markierten Stelle](2026-12-28-ai-engineering-console/antwort.webp)

**«Vorbereitung» und «Messung»:**

![Vorbereitung: Seite 6 des Kommentars, in Stellen geschnitten](2026-12-28-ai-engineering-console/vorbereitung.webp)

![Messung, Schritt Prüfung: was die Prüfmodelle finden und was nicht](2026-12-28-ai-engineering-console/messung.webp)

## Was eine Linie heisst

Eine Linie heisst: Das Modell nennt diese Stelle als Beleg für diese Aussage, und die Aussage hat die ganze Prüfung bestanden. Sie heisst nicht, dass die Aussage stimmt.
Von 71 Aussagen, die alle Prüfungen bestanden hatten, waren nach dem Urteil des Autors 35 nicht voll belegt ([Eintrag 14](human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)). Das sagt auch die Seite, unter
«Messung», «Entwurf». Zu einer zurückgehaltenen Aussage stehen nur ihre Nummer und der Grund: Was sie zitiert hat, sagt die Antwort der API nicht.

Während des Laufs meldet der Server nur, was geschehen ist: gefundene Stellen, die Suchwörter des Modells, wie viele Aussagen geschrieben sind, wie viele Antworten der Prüfmodelle da sind.
Den Wortlaut einer Aussage, ihre Belege und ihr Ergebnis zeigt die Seite erst nach der ganzen Prüfung.

Die Idee, Linien durch alle Schritte eines Modells laufen zu lassen, stammt vom [Transformer Explainer](https://github.com/poloclub/transformer-explainer) (Polo Club of Data Science,
MIT-Lizenz); übernommen ist nur die Idee, kein Code.

## Gemessen

**Live,** am gebauten Stand, mit einem Browser an der Konsole (Fenster 1280 x 720 Pixel). Je Fall ein Lauf. Ein Test verglich danach jede Zahl der Seite, jede Linie und jeden
gezeigten Text mit der Antwort der API.

| Was eingerichtet war | Frage | Dauer | Kosten | Aussagen geschrieben | davon gezeigt |
| --- | --- | ---: | ---: | ---: | ---: |
| Claude (`claude-opus-5-5`) | 4700.00 mit 1368.00 | 69.5 s | USD 0.74 | 14 | 9 |
| Claude (`claude-opus-5-5`) | 1012.00 mit 1745.00 | 35.8 s | USD 0.27 | 5 | 2 |
| lokales Modell (`qwen3.5:9b-q4_K_M`) | 4700.00 mit 1368.00 | 84.2 s | USD 0.11, nur Prüfung | 8 | 3 |
| Claude, ohne Schlüssel für die Prüfmodelle | 4700.00 mit 1368.00 | 42.9 s | USD 0.17 | 15 | 2, von Code bestätigt |
| kein Schlüssel | 4700.00 mit 1368.00 | nur die Antwort von Code | keine | | |

Die gemeldeten Schritte mit ihren Zeiten stehen in [laeufe.json](2026-12-28-ai-engineering-console/laeufe.json). Der vierte Fall lief zweimal: Beim ersten Mal (2 von 14 Aussagen gezeigt) ragte die Seite über das Fenster
hinaus, das ist korrigiert. Davor wurde er einmal abgelehnt, weil zwei Testdienste dasselbe Kostenbuch benutzten, ohne Modellaufruf. Ein weiterer Lauf mit Claude fand während des Baus statt (11 von 15 gezeigt, USD 0.76). Nach den
Korrekturen aus der unabhängigen Prüfung lief 1012.00 mit 1745.00 am Endstand noch einmal: 30.9 s, USD 0.22, 2 von 4 gezeigt. Alle Läufe zusammen kosteten USD 2.41.

Die Läufe zeigen, dass die Seite dem Server folgt. Sie sagen nichts über die Qualität eines Modells: Ein Lauf ist kein Vergleich.

**Offline,** gegen die Test-API, spielen 17 erfundene Läufe jeden Fall durch: ohne Suche, mit einer und mit zwei Suchen, mit 20 und 23 Aussagen, ohne gezeigte Aussage, gescheitert, vor jedem Aufruf abgelehnt,
wartend und ohne Meldungen des Servers. Vor dem Ende eines Laufs steht nie ein Satz des Modells, eine Linie oder ein Zeichen auf der Seite, welche Aussage zurückgehalten wird, auch nicht in den Attributen.
Am Ende sind die Linien genau die Belege der Antwort. Alle sechs Fragen passen bei 1280 x 720 Pixel ohne Schieben ins Fenster; geprüft sind auch 1024, 768 und 390 Pixel Breite und die Einstellung für
weniger Bewegung. Zwei gleichzeitige Läufe sehen nichts voneinander.
*Nachtrag vom 31. Dezember 2026:* Seit die Kurzantworten den Grund zeigen, muss man bei 4700.00 schieben ([Evidenzseite](2026-12-30-short-answer-reasons.md#limits)).

## Ist das System dasselbe?

- **Antwort von Code:** Bei allen sechs vorbereiteten Fragen ist das JSON von `POST /api/v1/evidence-answers` Zeichen für Zeichen gleich wie auf `main` (`40690cf0`), ohne IDs und Zeiten.
- **Anfragen an Modelle:** Mit einem Transport, der feste Antworten gibt, sind alle Anfragen gleich: auf `main`, auf diesem Stand ohne Kennung für den Fortschritt und mit einer. Je Route sind das 4 Anfragen an das
  antwortende Modell und 12 an die Prüfmodelle, einmal für Claude und einmal für das lokale Modell. Nicht verglichen ist die Kopfzeile, in der der Client die verbleibende Zeit nennt.
- **Unberührt** sind Prompts, Suche, Freigabe, gespeicherte Läufe und die Aufnahmen der vorbereiteten Antworten.

## Was nicht gemessen ist

- **Ob eine Person ohne Vorwissen die Seite versteht, wurde nicht getestet.**
- **Den Ausschnitt der Antwort auf der neuen Seite hat niemand beurteilt.** Erhans Urteil «brauchbar» vom [27. Dezember](2026-12-27-plain-console.md#erhans-urteil) gilt der ganzen Antwort, die jetzt unter
  `/change-analyst/alle-aenderungen` steht. *Nachtrag vom 31. Dezember 2026:* Seither hat Erhan alle sechs Ausschnitte beurteilt, vier davon nach einer Änderung ein zweites
  und einen ein drittes Mal ([Evidenzseite](2026-12-30-short-answers-judged.md)).
- **Die Messungen unter «Messung» sind nicht neu.** Die Seite zeigt abgeschlossene Auswertungen und startet keine. Ein Test findet jede Zahl in ihrer Quelle.

## Grenzen

- **Ein Klick auf «Fragen» startet einen Lauf des Modells.** Mit Claude kostet er Geld, mit dem lokalen Modell nur die Prüfung. Die Antwort von Code steht vorher da und braucht keinen.
- **Solange das Modell noch suchen darf, weiss niemand, ob es sucht oder schreibt.** Dann steht auf der Kachel «liest …».
- **Die Zahl der Antworten der Prüfmodelle ist keine Zahl von Aussagen:** Eine Antwort kann mehrere Aussagen betreffen. Die Seite nennt darum keine erwartete Gesamtzahl.
- **Der Fortschritt steht nur im Arbeitsspeicher der API.** Nach einem Neustart oder 30 Minuten nach dem Ende des Laufs ist er weg, der Lauf selbst bleibt aufgezeichnet.
- **Bei mehr als 20 Aussagen** steht das Bild untereinander wie in einem schmalen Fenster, ohne Linien, und die Seite lässt sich nach unten schieben.
- **Geprüft wurde in Chromium.** Andere Browser wurden nicht geprüft.
- **Die Antworten der Live-Läufe liegen nicht im Repository,** nur die Bilder, die Tabelle und die gemeldeten Schritte.

## Unabhängige Prüfung

Codex prüfte den Diff `40690cf0..784bf627`, mit `gpt-6.3-astra`, Aufwand `ultra`, codex-cli 0.180.0, nur lesend: kein Punkt der Stufe P1, sechs der Stufe P2, zwei der Stufe P3.
Es fand keine geänderte Anfrage an ein Modell, keine geänderte Freigabe und keine Aussage, die vor der ganzen Prüfung sichtbar wird. Die Commits stehen in PR #291.

| Befund | Was daraus wurde |
| --- | --- |
| P2: Bei mehr als 32 Läufen zugleich verlor ein laufender Lauf seine Aufzeichnung, und ein anderer konnte seine Kennung übernehmen. | Ein laufender Lauf behält beides bis zu seinem Ende. |
| P2: Nach einer leeren Antwort des Modells stand unter «Agent», die Stellen reichten ihm. | Ohne Suche und ohne Entwurf behauptet die Seite keinen Entscheid. |
| P2: Scheiterte das Speichern, stand trotzdem, der Lauf sei vollständig verbucht. | Dann steht dort, dass er es nicht ist. |
| P2: Bei einem veralteten Vergleich stand auf der Kachel «nur Werte», obwohl es keine gab. | Dort steht «nicht verfügbar». |
| P2: Die API meldete ein lokales Modell als eingerichtet, das eine falsche Einstellung ablehnen würde. | Beide Stellen prüfen jetzt gleich. |
| P2: Der Live-Test hätte nach einem Fehlschlag die Kennung in seiner Netzwerkaufnahme behalten. | Er macht keine Aufnahme mehr. |
| P3: «sechs Auswahlen» stand fest im Text statt aus der Quelle. | Die Zahl kommt aus Kapitel 10. |
| P3: «1. Trainingslauf» steht für ein Paar aus zwei trainierten Modellen. Die Quelle nennt die Paarung nach Startwert eine Konvention. | Offen: Die Wörter der Seite hat Erhan freigegeben, er entscheidet. |

Danach prüfte Codex nur die Korrektur, den Diff `784bf627..b93ca6e8`, mit demselben Modell und Aufwand: Ein Punkt der Stufe P2 bleibt offen, weil eine Korrekturrunde vorgesehen war. Laufen schon 32 Läufe,
bekommt ein weiterer keine Aufzeichnung, und seine Kennung ist nicht reserviert. Schickte ein späterer Lauf genau dieselbe Kennung, sähe die Seite des 33. dessen Schritte. Die Seite würfelt jede Kennung neu
(UUID, 122 zufällige Bits), und mit der eigenen Kennung fragt nur sie selbst.

## Nachtrag vom 28. Dezember 2026

Nach der Landung behoben, je mit einem Test, der vorher rot war:

- **Der offene Punkt der Stufe P2 (33. Lauf zugleich).** Ursache: Die Obergrenze von 32 Aufzeichnungen zählte auch die laufenden Läufe. Jetzt hat jeder Lauf mit Kennung seine Aufzeichnung, vom Eingang bis zum Ende, und
  seine Kennung ist reserviert. Die Obergrenze gilt nur noch für beendete Läufe. Mit 33 Läufen zugleich zeigten vorher 32 ihren Fortschritt, jetzt alle 33.
- **Ein zweiter Fehler dahinter.** Ein wartender Lauf belegte einen der 40 Threads, mit denen der Server auch alle übrigen synchronen Routen beantwortet. Bei 45 wartenden Läufen antwortete `/api/v1/health` innert 5 Sekunden nicht,
  und 13 Läufe blieben ohne Fortschritt. Jetzt warten die Läufe in eigenen Threads: Alle 45 melden sich, und `/api/v1/health` antwortet. Weiterhin rechnet immer nur ein Lauf.
- **Der offene Punkt der Stufe P3.** Erhan hat am 28. Dezember entschieden: Unter «Finetuning» steht «1. Paar» statt «1. Trainingslauf».
- **Die Zeile zur Quelle.** Die API liefert mit jedem neuen Lauf, ob die zitierte Stelle die gefragte Position nennt («Zur Quelle, nicht zur Aussage: …»). Die Vergleichsseite zeigte es, die Hauptseite nicht. Jetzt zeigen es beide.
- **Der Mock.** `npm run dev:mock` zeigt die Antworten mit den geltenden Freigaben und die Zahl der Stellen aus dem heutigen Index (31 statt 29).
- **Die Kopfzeile unter 1280 Pixeln Breite.** Das Zeichen des Modells lag bei 1000 Pixeln auf dem Pfeil der Frageliste. Jetzt bleibt immer ein Abstand.
- **«Messung», Schritt «Prüfung».** Dort steht jetzt auch, was die Kappa-Werte nicht zeigen: Die 5 falschen Antworten erkannte kein astra-Modell als falsch ([Beleg](2026-12-28-judge-remeasure/README.md)).
