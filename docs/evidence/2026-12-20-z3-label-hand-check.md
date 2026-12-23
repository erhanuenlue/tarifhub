# Z3 hand check of the silver labels: the 28 sampled rows

**Status: done on 2026-12-20 by Erhan, 15 `richtig`, 13 `korrigieren`, 0 `verwerfen` of 28 (see [Result](#result)).**

Interim report 1 (section 4.1) promised that at least 20 percent of the silver labels of the change extractor are checked by hand, and that wrong records are corrected or discarded. It holds only training and development material: no sentence of a test family and nothing dated after 2026.

## How this sheet was made

- Command, run on 2026-12-20: `python3 -I tools/commentary_rag/extractor_dataset.py check-sheet --records <records.json> --out <sheet.csv>`, after `python3 -I tools/commentary_rag/split/freeze_split.py verify` ("split verified").
- Inputs: the probe records of 1 December 2026, SHA-256 `f7055d0197e08eb13509485bdc8f35d875baa55cde996da927e4f64dadd794df` (the script refuses any other file), and the frozen split, SHA-256 `01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c`.
- Output: the full sheet, 132 rows (111 changes, 21 named-unchanged positions), SHA-256 `5eb6b13aa2fd31739a78ce6a7e2cf79115f5f6138d2f7216da292b99ec061eea`. It is not committed; the same command writes it again byte for byte.
- Role check: `check-sheet` asks only for the roles train and dev (`DATASET_ROLES`), and `RoleGuard` refuses any other sentence. Each of the 132 rows was looked up again in the frozen split: 100 train, 32 dev, none of another role.
- Sample: the script marks the first 20 percent, rounded up, of each kind of label, ranked by the SHA-256 of seed, sentence and position: ceil(0.2 x 111) = 23 changes and ceil(0.2 x 21) = 5 named-unchanged positions, 28 rows (20 train, 8 dev). The Z3 page said 27 rows until 2026-12-19; the script marks 28.

## What to check

The criteria are the gold rules of `tools/commentary_rag/extractor_dataset.py` (module docstring, rules 4 to 7, E and R). The label and `art` come from the workbook diff, not from the sentence; the sentence often does not say what changed. Count only a contradiction with the sentence as an error, not a missing cue.

1. **Label.** `Aenderung`: the list changed this position in this edition. `keine Aenderung`: the sentence names the position, the list did not change it. Wrong if the sentence contradicts it or is not about this position.
2. **art.** `tarif` (tax-point value), `neu` (new position), `gestrichen` (removed position), `text` (a text column such as a limitation). Wrong only if the sentence contradicts it.
3. **TP values.** Filled only where the sentence writes the number as a token; otherwise none.
4. **Evidence span (rule E).** The clause around the position's mention. Wrong if it does not hold the statement about this position.
5. **Reason span (rule R).** The clause with the first reason cue (da, weil, um ... zu, aufgrund, veraltet, ...), else none. Wrong if it is no reason, or if the sentence states a reason the rule missed.

Verdict per row, one word: `richtig` (all five right), `korrigieren` (name the field and the right value in the note), `verwerfen` (the record cannot be used, for example the sentence is not about this position). About 40 seconds per row.

Die Korrekturen beziehen sich auf den jeweils zitierten Satz. Die Zeichen zählen ab 0. Bei `[Start, Ende)` ist der Start eingeschlossen und das Ende ausgeschlossen.

## The rows

### 1. Sheet row 19: position 1734.00, edition 2022-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2022-01-01/p4/n20` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-127 | Für medizinische Laboratorien (Position 1734.00) sind hochsensitive Messmethoden auf dem Markt verfügbar und werden eingesetzt. |
| Reason span (rule R) | none |

> Für medizinische Laboratorien (Position 1734.00) sind hochsensitive Messmethoden auf dem Markt verfügbar und werden eingesetzt.

Verdict (richtig / korrigieren / verwerfen): richtig

Note: Der Satz beschreibt die verfügbaren Messmethoden für 1734.00. Er widerspricht der im Blatt angegebenen Textänderung nicht, nennt sie aber auch nicht ausdrücklich.

### 2. Sheet row 29: position 3186.10, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2022-07-01/p3/n13` |
| Label | `Aenderung` |
| art | `neu` |
| TP old to new | none |
| Evidence span (rule E), characters 25-157 | dass die Position «3186.10 SARS-Coronavirus-2 (SARS-CoV-2), zusätzlicher Keim» ab dem 1. Juli 2022 eine Pflichtleistung der OKP ist. |
| Reason span (rule R) | none |

> Das EDI hat entschieden, dass die Position «3186.10 SARS-Coronavirus-2 (SARS-CoV-2), zusätzlicher Keim» ab dem 1. Juli 2022 eine Pflichtleistung der OKP ist.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 3. Sheet row 35: position 1563.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-aae6b0c1a74c`, `2022-07-01/p4/n26` |
| Label | `Aenderung` |
| art | `neu` |
| TP old to new | none |
| Evidence span (rule E), characters 87-184 | ist die Vergütung der Position 1563.00 beschränkt auf Quantifizierungsmethoden von Methoxytyramin |
| Reason span (rule R), characters 0-37 | Da es sich um einen Biomarker handelt |

> Da es sich um einen Biomarker handelt, der in sehr geringen Mengen im Blut zirkuliert, ist die Vergütung der Position 1563.00 beschränkt auf Quantifizierungsmethoden von Methoxytyramin, die hochempfindlich, aber teurer sind.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[87, 224)` ab «ist die Vergütung» bis «aber teurer sind.» Erst der Relativsatz präzisiert, welche Methoden vergütet werden. Reason span `[0, 85)` «Da es sich um einen Biomarker handelt, der in sehr geringen Mengen im Blut zirkuliert». Die geringe Konzentration erklärt die erforderliche Empfindlichkeit.

### 4. Sheet row 36: position 6241.55, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-aae6b0c1a74c`, `2022-07-01/p4/n30` |
| Label | `keine Aenderung` |
| art | none |
| TP old to new | none |
| Evidence span (rule E) | none |
| Reason span (rule R) | none |

> Die Positionen der Analysenliste (AL) zur Bestimmung von familiären BRCA1/2-Mutationen (6241.55 und 6241.56) können in den präventiven Indikationen verrechnet werden.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 5. Sheet row 41: position 1637.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-f5a014432ede`, `2022-07-01/p5/n34`, enumeration |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 446-548 | 1637.00 «Protein-Elektrophorese nach Anreicherung» und Streichung der Positionen 1326.00 «Fibronectin» |
| Reason span (rule R) | none |

> 2.5 Ergänzung des Laborbereichs Klinische Immunologie zu den Positionen 1530.00 «Leukozyten-Verträglichkeit, jeder weitere Spender», 1531.00 «Leukozyten-Verträglichkeit, erster Spender», 1636.00 «Protein-Elektrophorese», 1637.00 «Protein-Elektrophorese nach Anreicherung», Korrekturen in der Rubrik «Analysetechnik» der Positionen 1530.00 «Leukozyten-Verträglichkeit, jeder weitere Spender», 1531.00 «Leukozyten-Verträglichkeit, erster Spender», 1637.00 «Protein-Elektrophorese nach Anreicherung» und Streichung der Positionen 1326.00 «Fibronectin», 1369.00 «Haemopexin», 1422.00 «Homocystein» und 6700.90/6701.90 «Ersttrimester-Test» aus dem Laborbereich Klinische Immunologie.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[4, 496)` ab «Ergänzung des Laborbereichs» bis zum Ende der zweiten Nennung von 1637.00. Bei dieser Position wird der Laborbereich ergänzt und die Rubrik «Analysetechnik» korrigiert. Die anschliessende Streichung betrifft andere Positionen.

### 6. Sheet row 43: position 1369.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-f5a014432ede`, `2022-07-01/p5/n34`, enumeration |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 550-570 | 1369.00 «Haemopexin» |
| Reason span (rule R) | none |

> 2.5 Ergänzung des Laborbereichs Klinische Immunologie zu den Positionen 1530.00 «Leukozyten-Verträglichkeit, jeder weitere Spender», 1531.00 «Leukozyten-Verträglichkeit, erster Spender», 1636.00 «Protein-Elektrophorese», 1637.00 «Protein-Elektrophorese nach Anreicherung», Korrekturen in der Rubrik «Analysetechnik» der Positionen 1530.00 «Leukozyten-Verträglichkeit, jeder weitere Spender», 1531.00 «Leukozyten-Verträglichkeit, erster Spender», 1637.00 «Protein-Elektrophorese nach Anreicherung» und Streichung der Positionen 1326.00 «Fibronectin», 1369.00 «Haemopexin», 1422.00 «Homocystein» und 6700.90/6701.90 «Ersttrimester-Test» aus dem Laborbereich Klinische Immunologie.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[501, 678)` ab «Streichung der Positionen» bis «aus dem Laborbereich Klinische Immunologie.» Die Streichung betrifft nur die Zuordnung von 1369.00 zu diesem Laborbereich. `art` bleibt `text`.

### 7. Sheet row 46: position 6701.90, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-f5a014432ede`, `2022-07-01/p5/n34`, enumeration |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 572-678 | 1422.00 «Homocystein» und 6700.90/6701.90 «Ersttrimester-Test» aus dem Laborbereich Klinische Immunologie. |
| Reason span (rule R) | none |

> 2.5 Ergänzung des Laborbereichs Klinische Immunologie zu den Positionen 1530.00 «Leukozyten-Verträglichkeit, jeder weitere Spender», 1531.00 «Leukozyten-Verträglichkeit, erster Spender», 1636.00 «Protein-Elektrophorese», 1637.00 «Protein-Elektrophorese nach Anreicherung», Korrekturen in der Rubrik «Analysetechnik» der Positionen 1530.00 «Leukozyten-Verträglichkeit, jeder weitere Spender», 1531.00 «Leukozyten-Verträglichkeit, erster Spender», 1637.00 «Protein-Elektrophorese nach Anreicherung» und Streichung der Positionen 1326.00 «Fibronectin», 1369.00 «Haemopexin», 1422.00 «Homocystein» und 6700.90/6701.90 «Ersttrimester-Test» aus dem Laborbereich Klinische Immunologie.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[501, 678)` ab «Streichung der Positionen» bis «aus dem Laborbereich Klinische Immunologie.» Erst der Anfang der Aufzählung zeigt, dass die Zuordnung von 6701.90 zu diesem Laborbereich entfällt. `art` bleibt `text`.

### 8. Sheet row 57: position 1531.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-f5a014432ede`, `2022-07-01/p5/n38` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 52-107 | 1531.00 und 1637.00 wird redaktionell leicht angepasst. |
| Reason span (rule R) | none |

> Die Rubrik «Analysetechnik» der Positionen 1530.00, 1531.00 und 1637.00 wird redaktionell leicht angepasst.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 107)` umfasst den ganzen Satz. Am Anfang steht, welche Rubrik bei 1531.00 redaktionell angepasst wird («Analysetechnik»).

### 9. Sheet row 61: position 1901.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-f5a014432ede`, `2022-07-01/p5/n40` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-89 | Der Wortlaut der Rubrik «Analysematerial» der Positionen 1901.00 - 1901.40 wird angepasst |
| Reason span (rule R), characters 91-176 | da die Begriffe «humanes Gewebe» und «humane Zellen» Interpretationsspielraum bieten. |

> Der Wortlaut der Rubrik «Analysematerial» der Positionen 1901.00 - 1901.40 wird angepasst, da die Begriffe «humanes Gewebe» und «humane Zellen» Interpretationsspielraum bieten.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 10. Sheet row 70: position 3422.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-b30ad653c34f`, `2022-07-01/p6/n53` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-84 | 3.2 Position 3422.00 «Diphtherie-Toxin» Die Bezeichnung der Position wird angepasst. |
| Reason span (rule R) | none |

> 3.2 Position 3422.00 «Diphtherie-Toxin» Die Bezeichnung der Position wird angepasst.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 11. Sheet row 71: position 3432.00, edition 2022-07-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-8504b30e3477`, `2022-07-01/p6/n56` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-131 | 3.3 Position 3432.00 «Helicobacter pylori» und 3433.00 «Helicobacter pylori, inkl. 13C-Harnstoff» Die Version des Epidemiengesetzes |
| Reason span (rule R) | none |

> 3.3 Position 3432.00 «Helicobacter pylori» und 3433.00 «Helicobacter pylori, inkl. 13C-Harnstoff» Die Version des Epidemiengesetzes, auf die sich diese Positionen beziehen, wurde aktualisiert.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 192)` umfasst den ganzen Satz bis «wurde aktualisiert.» Im bisherigen Ausschnitt fehlt die Aussage zur Aktualisierung des Gesetzesverweises.

### 12. Sheet row 74: position 6401.58, edition 2023-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-bbc0479e500e`, `2023-01-01/p3/n16` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 66-151 | wenn sie mittels Sequenzierung nach Sanger erfolgen (Positionen 6400.58 und 6401.58). |
| Reason span (rule R) | none |

> Diese Untersuchungen können zulasten der OKP durchgeführt werden, wenn sie mittels Sequenzierung nach Sanger erfolgen (Positionen 6400.58 und 6401.58).

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 151)` umfasst den ganzen Satz. Der Hauptsatz nennt die Kostenübernahme durch die OKP. Die Sanger-Sequenzierung ist die Bedingung dafür. Reason span bleibt `none`.

### 13. Sheet row 77: position 3332.00, edition 2023-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-fe7194bf26da`, `2023-01-01/p3/n9` |
| Label | `keine Aenderung` |
| art | none |
| TP old to new | none |
| Evidence span (rule E) | none |
| Reason span (rule R) | none |

> 2.1 Position 3344.00 «Quantitative Bakteriologie»: Aufhebung der Nichtkumulierbarkeitsregel Das Kumulationsverbot der Position 3344.00 «Quantitative Bakteriologie» mit den Positionen 3330.00 «Urin, Eintauch-Objektträger» und 3332.00 «Urin, nativ oder konserviert inkl. Keimzählung» wird gestrichen, weil diese Position nur für andere Materialien als Urin und die Positionen 3330.00 oder 3332.00 nur für Urin zu Lasten der obligatorischen Krankenpflegeversicherung (OKP) verrechnet werden dürfen.

Verdict (richtig / korrigieren / verwerfen): richtig

Note: Der «weil»-Satz erklärt die Aufhebung des Kumulationsverbots bei 3344.00. Die Position 3332.00 dient als Vergleich. Für sie bleiben beide Spans `none`.

### 14. Sheet row 80: position 1749.00, edition 2023-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-15c3a0b926d9`, `2023-01-01/p4/n27` |
| Label | `keine Aenderung` |
| art | none |
| TP old to new | none |
| Evidence span (rule E) | none |
| Reason span (rule R) | none |

> 2.4 Position 1749.00 «Vitamin B12 bzw. Cobalamin»: Evaluation von Einschränkungen zur Kostenübernahme Die Anzahl der Bestimmungen des Vitamin B12 Spiegels in der Schweiz ist, ohne klar erkennbare Änderung der medizinischen Notwendigkeit, stark angestiegen.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 15. Sheet row 81: position 3191.00, edition 2023-03-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-edf6f27393b5`, `2023-03-01/p3/n12` |
| Label | `Aenderung` |
| art | `neu` |
| TP old to new | none |
| Evidence span (rule E), characters 0-110 | 2.1 Neue Positionen 3191.00 und 3191.10 Affenpockenvirus (Monkeypox virus) Die Affenpocken sind eine Krankheit |
| Reason span (rule R) | none |

> 2.1 Neue Positionen 3191.00 und 3191.10 Affenpockenvirus (Monkeypox virus) Die Affenpocken sind eine Krankheit, die normalerweise von Tieren auf Menschen übertragen wird und für Einzelfälle und kleine Epidemien in Afrika verantwortlich ist.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 16. Sheet row 89: position 6605.64, edition 2023-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2023-07-01/p4/n31` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-153 | Die Position 6605.64 wird wie folgt geändert: - Sie ist nicht mehr mit den Positionen zur serologischen HLA-Typisierung (1419.00 und 1420.00) kumulierbar |
| Reason span (rule R) | none |

> Die Position 6605.64 wird wie folgt geändert: - Sie ist nicht mehr mit den Positionen zur serologischen HLA-Typisierung (1419.00 und 1420.00) kumulierbar, und - Der Auflösungsgrad wird bei der maximalen Anzahl der Male berücksichtigt, die die Position 6605.64 pro Primärprobe verrechnet werden kann (max. 9 bei niedriger bis mittlerer Auflösung bzw. 14 bei hoher Auflösung).

Verdict (richtig / korrigieren / verwerfen): richtig

Note: Der Ausschnitt belegt die aufgehobene Kumulierbarkeit vollständig. Die Obergrenzen je Primärprobe sind eine zweite, eigenständige Regel. 9 und 14 sind Anzahlen.

### 17. Sheet row 90: position 1419.00, edition 2023-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2023-07-01/p4/n31` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 46-153 | - Sie ist nicht mehr mit den Positionen zur serologischen HLA-Typisierung (1419.00 und 1420.00) kumulierbar |
| Reason span (rule R) | none |

> Die Position 6605.64 wird wie folgt geändert: - Sie ist nicht mehr mit den Positionen zur serologischen HLA-Typisierung (1419.00 und 1420.00) kumulierbar, und - Der Auflösungsgrad wird bei der maximalen Anzahl der Male berücksichtigt, die die Position 6605.64 pro Primärprobe verrechnet werden kann (max. 9 bei niedriger bis mittlerer Auflösung bzw. 14 bei hoher Auflösung).

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 153)` ab «Die Position 6605.64» bis «kumulierbar». Erst der Satzanfang klärt, auf welche Position sich «Sie» bezieht und womit 1419.00 nicht mehr kumulierbar ist.

### 18. Sheet row 92: position 6605.64, edition 2023-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2023-07-01/p4/n32` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-65 | Die so geänderte Position 6605.64 tritt am 1. Juli 2023 in Kraft. |
| Reason span (rule R) | none |

> Die so geänderte Position 6605.64 tritt am 1. Juli 2023 in Kraft.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 19. Sheet row 102: position 1734.01, edition 2023-11-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2023-11-01/p4/n32` |
| Label | `Aenderung` |
| art | `tarif+text` |
| TP old to new | none to 29.1 |
| Evidence span (rule E), characters 0-154 | Die Position 1734.01 bleibt noch bis zum 31. Dezember 2024 für den Ausschluss eines Myokardinfarkts ohne ST-Streckenhebung zu 29.1 Taxpunkten verrechenbar |
| Reason span (rule R) | none |

> Die Position 1734.01 bleibt noch bis zum 31. Dezember 2024 für den Ausschluss eines Myokardinfarkts ohne ST-Streckenhebung zu 29.1 Taxpunkten verrechenbar, jedoch nur bei Symptomen, die seit mehr als 6 Stunden auftreten, dies in Verbindung mit einem völlig normalen Elektrokardiogramm (EKG) und einem schwachen Verdacht auf einen akuten Myokardinfarkt.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 352)` umfasst den ganzen Satz. Der Zusatz «jedoch nur» schränkt die Verrechenbarkeit ein. Symptomdauer, EKG und Verdachtsgrad gehören deshalb zum Beleg. TP bleibt `none to 29.1`. Der Satz nennt keinen Grund für die Änderung.

### 20. Sheet row 106: position 3189.00, edition 2024-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2024-01-01/p3/n9` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 56-115 | Genotypisierung und 3189.00 SARS-Coronavirus-2 (SARS-CoV-2) |
| Reason span (rule R) | none |

> 2.1 Positionen 3188.00 SARS-Coronavirus-2 (SARS-CoV-2), Genotypisierung und 3189.00 SARS-Coronavirus-2 (SARS-CoV-2), Ig oder IgG: Definitive Aufnahme in die Analysenliste (AL) Die Positionen 3188.00 SARS-Coronavirus-2 (SARS-CoV-2), Genotypisierung und 3189.00 SARSCoronavirus-2 (SARS-CoV-2), Ig oder IgG wurden am 1. Januar 2022 in die AL aufgenommen.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 175)` umfasst die Überschrift bis «Definitive Aufnahme in die Analysenliste (AL)». Sie nennt «Ig oder IgG» und die definitive Aufnahme. Die erste Aufnahme erfolgte laut Folgesatz bereits 2022. `art` bleibt `text`.

### 21. Sheet row 109: position 6241.55, edition 2024-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-aae6b0c1a74c`, `2024-07-01/p4/n35` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-22 | 2.4 Positionen 6241.55 |
| Reason span (rule R) | none |

> 2.4 Positionen 6241.55, 6241.56, 6241.60 «Hereditärer Brust- und Eierstockkrebs, Gene BRCA1 und BRCA2»: Erweiterung auf zielgerichtete Therapien Die häufigste vorkommende Erbkrankheit in Zusammenhang mit Brust- und Eierstockkrebs ist das Brust- und Eierstockkrebssyndrom welches bei Frauen ein erhöhtes Risiko für Brust- und Eierstockkrebs, sowie bei Männern ein erhöhtes Risiko für Prostata- und Brustkrebs verursacht.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 144)` umfasst die Überschrift ab «2.4 Positionen» bis «Erweiterung auf zielgerichtete Therapien». Erst damit ist die Erweiterung für 6241.55 belegt.

### 22. Sheet row 110: position 6241.56, edition 2024-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-aae6b0c1a74c`, `2024-07-01/p4/n35` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 24-31 | 6241.56 |
| Reason span (rule R) | none |

> 2.4 Positionen 6241.55, 6241.56, 6241.60 «Hereditärer Brust- und Eierstockkrebs, Gene BRCA1 und BRCA2»: Erweiterung auf zielgerichtete Therapien Die häufigste vorkommende Erbkrankheit in Zusammenhang mit Brust- und Eierstockkrebs ist das Brust- und Eierstockkrebssyndrom welches bei Frauen ein erhöhtes Risiko für Brust- und Eierstockkrebs, sowie bei Männern ein erhöhtes Risiko für Prostata- und Brustkrebs verursacht.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 144)` umfasst die Überschrift ab «2.4 Positionen» bis «Erweiterung auf zielgerichtete Therapien». Die Nummer 6241.56 allein enthält keine Aussage.

### 23. Sheet row 111: position 6241.60, edition 2024-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-aae6b0c1a74c`, `2024-07-01/p4/n35` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 33-339 | 6241.60 «Hereditärer Brust- und Eierstockkrebs, Gene BRCA1 und BRCA2»: Erweiterung auf zielgerichtete Therapien Die häufigste vorkommende Erbkrankheit in Zusammenhang mit Brust- und Eierstockkrebs ist das Brust- und Eierstockkrebssyndrom welches bei Frauen ein erhöhtes Risiko für Brust- und Eierstockkrebs |
| Reason span (rule R) | none |

> 2.4 Positionen 6241.55, 6241.56, 6241.60 «Hereditärer Brust- und Eierstockkrebs, Gene BRCA1 und BRCA2»: Erweiterung auf zielgerichtete Therapien Die häufigste vorkommende Erbkrankheit in Zusammenhang mit Brust- und Eierstockkrebs ist das Brust- und Eierstockkrebssyndrom welches bei Frauen ein erhöhtes Risiko für Brust- und Eierstockkrebs, sowie bei Männern ein erhöhtes Risiko für Prostata- und Brustkrebs verursacht.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 24. Sheet row 112: position 6241.55, edition 2024-07-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-aae6b0c1a74c`, `2024-07-01/p4/n44` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-53 | In der Analysenliste fungieren die Positionen 6241.55 |
| Reason span (rule R) | none |

> In der Analysenliste fungieren die Positionen 6241.55, 6241.56 und 6241.60 «Hereditärer Brust- und Eierstockkrebs, Gene BRCA1 und BRCA2» zum Nachweis von Keimbahnmutationen bei Verdacht auf das Vorliegen einer Prädisposition für eine familiäre Krebserkrankung bei Patienten und Patientinnen und deren Angehörigen ersten Grades.

Verdict (richtig / korrigieren / verwerfen): korrigieren

Note: Evidence span `[0, 327)` umfasst den ganzen Satz bis «Angehörigen ersten Grades.» Erst der vollständige Satz nennt den Zweck von 6241.55 und den betroffenen Personenkreis. Eine Änderung wird hier nicht ausdrücklich beschrieben.

### 25. Sheet row 118: position 1734.01, edition 2025-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-0a8b8a068359`, `2025-01-01/p3/n13` |
| Label | `Aenderung` |
| art | `gestrichen` |
| TP old to new | none |
| Evidence span (rule E), characters 0-77 | Nach diesem Datum wird die Position 1734.01 aus der Analysenliste gestrichen. |
| Reason span (rule R) | none |

> Nach diesem Datum wird die Position 1734.01 aus der Analysenliste gestrichen.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 26. Sheet row 119: position 6402.54, edition 2025-01-01

| Field | Value |
|---|---|
| Role, family, sentence | dev (Dev-Auswertung), `F-ef8e42c180d9`, `2025-01-01/p3/n15` |
| Label | `Aenderung` |
| art | `text` |
| TP old to new | none |
| Evidence span (rule E), characters 0-318 | 2.3 Position 6402.54 «Polymorphismusbestimmung bei Chimärismusüberwachung nach Stammzelltransplantation»: Wiederherstellung des Fachbereich Klinische Immunologie Rund 300 Hämatopoetische Stammzelltransplantationen werden in der Schweiz jährlich zur kurativen Therapie diverser hämatologischer Erkrankungen durchgeführt |
| Reason span (rule R) | none |

> 2.3 Position 6402.54 «Polymorphismusbestimmung bei Chimärismusüberwachung nach Stammzelltransplantation»: Wiederherstellung des Fachbereich Klinische Immunologie Rund 300 Hämatopoetische Stammzelltransplantationen werden in der Schweiz jährlich zur kurativen Therapie diverser hämatologischer Erkrankungen durchgeführt, wobei bei Empfängern von allogenen hämatopoetischen Stammzellen zur Einschätzung des Rezidivrisikos und um eine mögliche Transplantationsabstossung festzustellen, regelmässig eine Chimärismusüberwachung gemacht wird.

Verdict (richtig / korrigieren / verwerfen): richtig

Note: Reason span bleibt `none`. Die Einschätzung des Rezidivrisikos und das Erkennen einer Abstossung erklären den Zweck der Überwachung. Der Satz lässt offen, warum der Fachbereich Klinische Immunologie wiederhergestellt wurde.

### 27. Sheet row 128: position 6011.08, edition 2025-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-26ae0e7e5ac6`, `2025-01-01/p4/n31` |
| Label | `keine Aenderung` |
| art | none |
| TP old to new | none |
| Evidence span (rule E) | none |
| Reason span (rule R) | none |

> Weitere Ausnahmen sind die Positionen 6010.08, 6011.08 und 6012.08 «Nachträgliche bioinformatische Auswertung von Sequenzierdaten inkl. Resultaterstellung» für die unterschiedliche Anzahl von Genen welche nachträglich bioinformatisch ausgewertet werden.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

### 28. Sheet row 129: position 6012.08, edition 2025-01-01

| Field | Value |
|---|---|
| Role, family, sentence | train (Training), `F-26ae0e7e5ac6`, `2025-01-01/p4/n31` |
| Label | `keine Aenderung` |
| art | none |
| TP old to new | none |
| Evidence span (rule E) | none |
| Reason span (rule R) | none |

> Weitere Ausnahmen sind die Positionen 6010.08, 6011.08 und 6012.08 «Nachträgliche bioinformatische Auswertung von Sequenzierdaten inkl. Resultaterstellung» für die unterschiedliche Anzahl von Genen welche nachträglich bioinformatisch ausgewertet werden.

Verdict (richtig / korrigieren / verwerfen): richtig

Note:

## Result

Checked by: Erhan Uenlue

Date: 2026-12-20

Count: 15 of 28 `richtig`, 13 `korrigieren`, 0 `verwerfen`.

Added 23 December 2026: Erhan judged the other 104 rows on 22 and 23 December. The data set corrected by all 132 judgements is [V2](2026-12-23-z3-dataset-v2.md); it keeps 129 of the rows.
