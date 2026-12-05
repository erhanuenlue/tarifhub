# Bewertungsanleitung für die Bewertung der Antworten (Z5)

Diese Anleitung ist für die Personen, die die Antworten bewerten. Sie brauchen kein technisches
Wissen. Lesen Sie sie einmal ganz, bevor Sie beginnen.

## Worum es geht

TarifHub beantwortet Fragen zu Änderungen der Analysenliste (AL). Die Antworten stützen sich auf
die Kommentare des BAG. Wir vergleichen drei Varianten des Systems. Sie bewerten die Antworten,
ohne zu wissen, welche Variante sie geschrieben hat. Eine zweite Person bewertet dieselben
Antworten unabhängig von Ihnen. Erst wenn beide fertig sind, vergleichen wir die Bewertungen.

## Was Sie erhalten

- `paket.md`: die Antworten zum Lesen, nummeriert (Antwort X01, X02, ...).
- `bewertung-R1.csv` oder `bewertung-R2.csv`: Ihr persönliches Bewertungsformular.
- Diese Anleitung.

Sie erhalten nicht: welche Variante eine Antwort geschrieben hat, und nicht die Bewertung der
anderen Person.

## Zeitbedarf

- **Bewertung:** etwa 1.5 bis 2 Stunden für 20 Antworten, also rund 5 Minuten pro Antwort. Sie
  können Pausen machen; speichern Sie das Formular zwischendurch.
- **Kalibrierung**, falls mit Ihnen vereinbart: etwa 0.5 Stunden, vorher, mit einigen
  Übungsantworten aus der Entwicklung. Diese zählen nicht zum Ergebnis.
- **Abgleich** danach: etwa 0.5 Stunden, nur für Antworten, bei denen die beiden Bewertungen
  voneinander abweichen.

## So gehen Sie bei jeder Antwort vor

1. Lesen Sie die **Frage** und die **Pflichtaussagen**. Die Pflichtaussagen sagen, was eine
   vollständige Antwort enthalten muss.
2. Lesen Sie die **zulässigen offenen Punkte**. Das sind Dinge, die in den Quellen nicht stehen.
3. Lesen Sie die **Antwort**: ihren Status, ihre Aussagen mit den Zitaten und die fehlenden
   Belege, die sie selbst nennt.
4. Lesen Sie die **zitierten Quellen**. Bewerten Sie nur mit dem, was dort und in den
   Pflichtaussagen steht. Ihr Fachwissen hilft beim Verstehen, ersetzt aber keine Quelle.
5. Tragen Sie Ihre Urteile ins Formular ein.

## Die drei Urteile

### Pflichtaussagen (Zeilen S1, S2, ...)

- **erfuellt**: Die Antwort macht die Aussage richtig. Positionsnummern, Werte und Daten stimmen
  genau. Andere Worte sind in Ordnung.
- **teilweise**: Die Antwort macht die Aussage unvollständig oder mit einer kleinen
  Ungenauigkeit, zum Beispiel mit dem richtigen Wert, aber ohne das verlangte Datum.
- **nicht_erfuellt**: Die Aussage fehlt, oder die Antwort sagt etwas anderes, zum Beispiel einen
  falschen Wert.

### Zitatstützung (Zeile `zitate`)

Prüfen Sie jede Aussage der Antwort mit den Quellen, die sie zitiert.

- **ja**: Jede Aussage steht in den zitierten Quellen.
- **teilweise**: Einige Aussagen stehen dort, andere nicht oder haben kein Zitat.
- **nein**: Keine Aussage steht in den zitierten Quellen, oder die Antwort zitiert nichts.

### Gesamturteil (Zeile `gesamt`)

- **ja**: Die Antwort ist richtig und so vollständig, dass sich eine Tarifanalystin oder ein
  Tarifanalyst darauf verlassen kann.
- **teilweise**: Die Antwort ist brauchbar, hat aber Lücken.
- **nein**: Die Antwort ist falsch oder irreführend, oder sie füllt einen zulässigen offenen
  Punkt mit einer Behauptung.

### Zulässige offene Punkte

Manches steht nicht in den Quellen, zum Beispiel der Grund einer Änderung. Eine Antwort, die das
offen lässt (etwa: «der Grund ist nicht dokumentiert»), ist darin richtig. Füllt eine Antwort
einen offenen Punkt mit einer Behauptung, ist das Gesamturteil **nein**.

## Das Formular ausfüllen

- Öffnen Sie Ihre Datei `bewertung-R1.csv` oder `bewertung-R2.csv` in Excel, Numbers oder einem
  Texteditor. Sie hat vier Spalten: `answer_id`, `feld`, `urteil`, `bemerkung`.
- Füllen Sie nur die Spalte `urteil` aus, bei Bedarf auch `bemerkung`. Ändern Sie `answer_id` und
  `feld` nicht. Löschen Sie keine Zeile und fügen Sie keine hinzu.
- Erlaubte Werte: in den Zeilen S1, S2, ... `erfuellt`, `teilweise` oder `nicht_erfuellt`; in den
  Zeilen `zitate` und `gesamt` `ja`, `teilweise` oder `nein`. Gross- und Kleinschreibung sind
  egal, «erfüllt» mit Umlaut und «nicht erfüllt» mit Leerschlag werden erkannt.
- Schreiben Sie in eine Bemerkung keinen Strichpunkt (;), oder setzen Sie die Bemerkung in
  Anführungszeichen. Excel macht das beim Speichern selbst.
- Speichern Sie als CSV (Trennzeichen Strichpunkt, UTF-8).
- Senden Sie die Datei an Erhan. Danach ändern Sie sie nicht mehr: Ihre Datei wird mit einer
  Prüfsumme (SHA-256) und dem Zeitpunkt festgehalten, bevor die Bewertungen verglichen werden.
  Ist ein Wert ungültig oder fehlt eine Zeile, erhalten Sie die Datei mit der genauen Stelle
  zurück.

## Was Sie nicht tun

- Sprechen Sie mit der anderen Person nicht über die Antworten, bevor beide Dateien abgegeben
  sind.
- Verwenden Sie für die Bewertung keine KI-Werkzeuge. Eine Vorbewertung durch ein Modell, die Sie
  nur bestätigen, gilt nicht als Ihre Bewertung.
- Versuchen Sie nicht herauszufinden, welche Variante eine Antwort geschrieben hat.
- Geben Sie Paket, Quellen und Formular nicht weiter.

## Wenn die Bewertungen abweichen

Weichen die beiden Bewertungen bei einer Antwort ab, entscheidet ein dokumentierter Schiedsspruch
mit Begründung, von Erhan oder einer dritten Person. Es wird nie ein Mittelwert gebildet. Im
Abgleich erklären Sie kurz, wie Sie zu Ihrem Urteil gekommen sind.

## Ausgefülltes Beispiel (erfundene Daten)

Die Positionen 9999.01 und 9999.02 und die Ausgaben 2031 sind erfunden. Die Dateien liegen in
`beispiel/`: `paket.json` (das Beispielpaket), `bewertung-R2.csv` (das ausgefüllte Formular)
und `bewertung-R2.json` (die daraus erzeugte Bewertungsdatei).

### Antwort X01

**Frage:** Was ändert sich per 1. Juli 2031 an der Position 9999.01 (erfundene
Beispielanalyse), und warum?

**Pflichtaussagen**

- S1: Der Tarif der Position 9999.01 sinkt von 30.0 TP auf 25.0 TP.
- S2: Die Änderung gilt ab 1. Juli 2031.

**Zulässige offene Punkte**

- Der Grund der Senkung ist in den Quellen nicht genannt.

**Antwort** (Status: teilweise beantwortet)

1. Der Tarif der Position 9999.01 sinkt von 30.0 TP auf 25.0 TP. [Zitate: B1]
2. Die Senkung erfolgt wegen tieferer Reagenzienkosten. [Zitate: B1]

**Fehlende Belege laut Antwort:** Ab wann die Änderung gilt, nennen die Passagen nicht.

**Zitierte Quelle**

> [B1] Ausgabe 2031-07-01, Seite 4, Abschnitt 2.3: Der Tarif der Position 9999.01 wird von 30.0
> TP auf 25.0 TP gesenkt.

### Antwort X02

**Frage:** Ab wann gilt die neue Bezeichnung der Position 9999.02 (erfundene Beispielanalyse)?

**Pflichtaussage:** S1: Die neue Bezeichnung gilt ab 1. Januar 2031.

**Antwort** (Status: beantwortet): Die neue Bezeichnung der Position 9999.02 gilt ab 1. Januar
2031. [Zitate: B3]

**Zitierte Quelle**

> [B3] Ausgabe 2031-01-01, Seite 2, Abschnitt 2.1: Die Bezeichnung der Position 9999.02 wird
> per 1. Januar 2031 angepasst.

### Das ausgefüllte Formular

| answer_id | feld | urteil | bemerkung |
|---|---|---|---|
| X01 | S1 | erfuellt | Werte und Position stimmen mit B1 überein. |
| X01 | S2 | nicht_erfuellt | Das Datum fehlt. Die Antwort sagt, es stehe nicht in den Passagen. |
| X01 | zitate | teilweise | Aussage 2 (Reagenzienkosten) steht nicht in B1. |
| X01 | gesamt | nein | Füllt den offenen Punkt (Grund) mit einer Behauptung. |
| X02 | S1 | erfuellt | |
| X02 | zitate | ja | |
| X02 | gesamt | ja | |

Warum X01 insgesamt **nein** ist, obwohl S1 erfüllt ist: Die Antwort nennt einen Grund, den keine
Quelle hergibt. Damit füllt sie den zulässigen offenen Punkt mit einer Behauptung. Dass sie das
fehlende Datum offen nennt, ist dagegen korrekt, ändert aber nichts daran, dass S2 nicht erfüllt
ist.
