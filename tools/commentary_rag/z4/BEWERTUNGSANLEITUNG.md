# Bewertungsanleitung für die Referenzbewertung (Z5)

Diese Anleitung ist für die Person, die die Referenzbewertung abgibt. Sie brauchen kein
technisches Wissen. Lesen Sie sie einmal ganz, bevor Sie beginnen.

## Worum es geht

TarifHub beantwortet Fragen zu Änderungen der Analysenliste (AL). Die Antworten stützen sich auf
die Kommentare des BAG. Wir vergleichen drei Varianten des Systems. Alle Antworten werden von
Modellen bewertet (den «Judges»). Sie bewerten eine kleine Stichprobe von 20 Antworten selbst,
eine pro Frage. Ihre Urteile sind die Referenz: An ihnen messen wir, wie gut die Judges
urteilen. Sie bewerten, ohne zu wissen, welche Variante eine Antwort geschrieben hat und wie
die Judges geurteilt haben.

## Was Sie erhalten

- `paket.md`: die Antworten der Stichprobe zum Lesen, nummeriert (zum Beispiel Antwort X03, X07).
- `bewertung-E1.csv`: Ihr Bewertungsformular, eine Zeile pro Antwort.
- Diese Anleitung.

Sie erhalten nicht: welche Variante eine Antwort geschrieben hat, und nicht die Urteile der
Judges.

## Zeitbedarf

Rund 5 Minuten pro Antwort, also rund 100 Minuten für die ganze Stichprobe. Sie können Pausen
machen; speichern Sie das Formular zwischendurch.

## So gehen Sie bei jeder Antwort vor

1. Lesen Sie die **Frage** und die **Pflichtaussagen**. Die Pflichtaussagen sagen, was eine
   vollständige Antwort enthalten muss.
2. Lesen Sie die **zulässigen offenen Punkte**. Das sind Dinge, die in den Quellen nicht stehen.
3. Lesen Sie die **Antwort**: ihren Status, ihre Aussagen mit den Zitaten und die fehlenden
   Belege, die sie selbst nennt.
4. Lesen Sie die **zitierten Quellen**. Bewerten Sie nur mit dem, was dort und in den
   Pflichtaussagen steht. Ihr Fachwissen hilft beim Verstehen, ersetzt aber keine Quelle.
5. Tragen Sie Ihr Urteil ins Formular ein.

## Das Urteil

Sie geben pro Antwort ein Gesamturteil ab (Zeile `gesamt`):

- **ja** (richtig): Die Antwort macht jede Pflichtaussage richtig, mit den genauen
  Positionsnummern, Werten und Daten, und die zitierten Quellen tragen ihre Aussagen. Eine
  Tarifanalystin oder ein Tarifanalyst kann sich darauf verlassen. Andere Worte als in der
  Pflichtaussage sind in Ordnung.
- **teilweise**: Die Antwort ist brauchbar, hat aber Lücken: Eine Pflichtaussage fehlt oder ist
  ungenau (zum Beispiel der richtige Wert, aber ohne das verlangte Datum), oder eine Aussage
  steht nicht in der Quelle, die sie zitiert.
- **nein** (falsch): Die Antwort ist falsch oder irreführend, zum Beispiel mit einem falschen
  Wert oder mit Angaben aus einer anderen Ausgabe als der gefragten, oder sie füllt einen
  zulässigen offenen Punkt mit einer Behauptung.

### Zulässige offene Punkte

Manches steht nicht in den Quellen, zum Beispiel der Grund einer Änderung. Eine Antwort, die das
offen lässt (etwa: «der Grund ist nicht dokumentiert»), ist darin richtig. Füllt eine Antwort
einen offenen Punkt mit einer Behauptung, ist das Gesamturteil **nein**.

### Fragen ohne Pflichtaussagen

Steht bei einer Frage «Pflichtaussagen: keine», dann beantworten die Unterlagen die Frage nicht.
Richtig (**ja**) ist dann eine Antwort, die das sagt und nichts behauptet. Eine Antwort, die
trotzdem eine Auskunft gibt, ist falsch (**nein**).

## Das Formular ausfüllen

- Öffnen Sie die Datei `bewertung-E1.csv` in Excel, Numbers oder einem Texteditor. Sie hat vier
  Spalten: `answer_id`, `feld`, `urteil`, `bemerkung`.
- Füllen Sie nur die Spalte `urteil` aus, bei Bedarf auch `bemerkung`. Ändern Sie `answer_id` und
  `feld` nicht. Löschen Sie keine Zeile und fügen Sie keine hinzu.
- Erlaubte Werte: `ja`, `teilweise` oder `nein`. Die Wörter `richtig` und `falsch` werden als
  `ja` und `nein` gelesen. Gross- und Kleinschreibung sind egal.
- Schreiben Sie in eine Bemerkung keinen Strichpunkt (;), oder setzen Sie die Bemerkung in
  Anführungszeichen. Excel macht das beim Speichern selbst.
- Speichern Sie als CSV (Trennzeichen Strichpunkt, UTF-8).
- Danach ändern Sie die Datei nicht mehr: Sie wird mit einer Prüfsumme (SHA-256) und dem
  Zeitpunkt festgehalten, bevor sie mit den Urteilen der Judges verglichen wird. Ist ein Wert
  ungültig oder fehlt eine Zeile, nennt die Annahme die genaue Stelle.

## Was Sie nicht tun

- Sehen Sie die Urteile der Judges nicht an, bevor Ihre Datei festgehalten ist.
- Verwenden Sie für die Bewertung keine KI-Werkzeuge. Eine Vorbewertung durch ein Modell, die Sie
  nur bestätigen, gilt nicht als Ihre Bewertung.
- Versuchen Sie nicht herauszufinden, welche Variante eine Antwort geschrieben hat.
- Geben Sie Paket, Quellen und Formular nicht weiter.

## Was danach geschieht

Ihre Urteile werden mit denen jedes Judges verglichen: wie oft sie übereinstimmen (Cohens Kappa),
wie oft ein Judge eine Antwort gelten lässt, die Sie als falsch beurteilt haben, und wie gut ein
Judge mit Wahrscheinlichkeiten die richtigen Antworten vor die anderen reiht (AUROC). Erst danach
wird aufgedeckt, welche Variante welche Antwort geschrieben hat. Es wird nie ein Urteil
nachträglich angepasst.

## Ausgefülltes Beispiel (erfundene Daten)

Die Positionen 9999.01 und 9999.02 und die Ausgaben 2031 sind erfunden. Die Dateien liegen in
`beispiel/`: `paket.json` (das Beispielpaket), `bewertung-E1.csv` (das ausgefüllte Formular)
und `bewertung-E1.json` (die daraus erzeugte Referenzdatei). Das Beispiel hat nur zwei
Antworten; eine echte Stichprobe hat 20, eine pro Frage.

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
| X01 | gesamt | falsch | Füllt den offenen Punkt (Grund) mit einer Behauptung. |
| X02 | gesamt | richtig | |

Warum X01 **falsch** ist, obwohl die erste Pflichtaussage stimmt: Die Antwort nennt einen Grund,
den keine Quelle hergibt. Damit füllt sie den zulässigen offenen Punkt mit einer Behauptung. Dass
sie das fehlende Datum offen nennt, ist dagegen korrekt, ändert aber nichts daran.
