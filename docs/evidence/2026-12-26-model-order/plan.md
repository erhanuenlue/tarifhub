# Plan: Liest sich die Reihenfolge des Modells besser als die feste?

Dieser Plan steht in der Git-Geschichte vor der ersten Anfrage an ein Modell. Die Regel hat Erhan am 24. und 25. Dezember 2026 festgelegt.
Sie steht hier Wort für Wort, auf Englisch, wie er sie festgelegt hat.

## Die Regel

Fixed on 24 December 2026, before any request.
- Cells: three answers (pair-a, 4700.00, 1368.00) on two routes (Claude, local). Each cell is asked once with the simple search. The first reply counts, whatever it is. Only a failure that the answer
  itself marks as `technical` is asked again, at most twice, and every attempt is recorded. Any other status than "ordered" is a result: not usable. It is no reason to change a prompt, a limit or a model,
  or to ask again.
- Compared are the usable orders that differ from the fixed one, and of each only the groups that differ. The same order on both routes is one comparison for both. So there are at most six. Always name
  all denominators: 6 asked, usable, different, compared.
- Erhan judges on a private page: «Bei welcher Fassung verstehst du schneller, was sich ändert und warum?» A, «Kein Unterschied», B, «Kann ich nicht entscheiden»; a tick when he recognises a version;
  free text.
- Reading over all n comparisons: model better in more than half: «häufiger besser lesbar»; fixed better in more than half: «häufiger schlechter lesbar»; otherwise «kein klarer Unterschied». «Kein
  Unterschied» and «nicht entscheidbar» stay in n and count for no side. No significance test, no general claim, no comparison of the routes. The fixed order stays the default whatever comes out.
Added on 25 December 2026, before any request:
- The comparison covers two of the 135 positions at which a model may order something, and one pair. It says nothing about the group of five descriptions that stands at the other 132. There Erhan approved the
  order of the original; it is the default, and «Modell ordnet» has to be chosen.
Limits: he judged 1368.00 and the pair in the fixed order before and may recognise it; the fixed version returns in several comparisons; one judge, who is the author; at most six comparisons; one order per cell.

## Womit gefragt wird

| | |
|---|---|
| Stand des Codes | `81d08a4b` (main vom 25. Dezember 2026), kein Produktcode geändert |
| Vergleich | Januar gegen Juli 2026, gespeicherter Vergleich `c0df10eb…` |
| Claude | `claude-opus-5-5`, Effort high (`generation.MODEL`, erster Wert von `CLAUDE_EFFORTS`) |
| lokal | `qwen3.5:9b-q4_K_M` über Ollama (`AGENT_DEFAULT_MODEL` in `local_provider.py`), Vorgaben des Produkts |
| Sätze | die freigegebenen Sätze aus `docs/evidence/2026-12-20-evidence-answer/approvals.json`, SHA-256 `4339ddef50e4…` |
| Gruppen mit zwei oder mehr Sätzen | 4700.00: drei, 1368.00: zwei, Paar: sechs |

Vor den Anfragen nachgezählt mit `evidence_order.groups`: Von 174 Antworten haben 145 eine Gruppe von zwei oder mehr Sätzen. Zehn davon, die
gesenkten Analysen, bekommt kein Modell, weil ihre Sätze nur zusammen und in dieser Reihenfolge freigegeben sind. Es bleiben 135.

## Wie gezählt wird

- **Gefragt** sind sechs Zellen. **Brauchbar** ist eine Zelle mit dem Status `ordered`. **Verschieden** ist eine brauchbare Zelle, deren
  Reihenfolge in mindestens einer Gruppe von der festen abweicht. **Verglichen** wird jede verschiedene Reihenfolge einer Antwort einmal.
- [order_code.py](order_code.py) (SHA-256 `2a83c6e968c2…`) lost Seiten und Abfolge aus, schreibt den Code für die Bewertungsseite und zählt die Urteile.
- [ask_orders.py](ask_orders.py) stellt die Fragen auf dem Weg der Produktseite: Antwort, einfache Suche, «Modell ordnet». Es hält jeden Versuch fest
  und druckt nur Anzahlen.
- [try_invented.py](try_invented.py) prüft `order_code.py` mit erfundenen Reihenfolgen: gleiche auf beiden Routen, eine unbrauchbare Zelle, gar kein
  Vergleich. Es lief vor dem ersten Aufruf ohne Fehler.

## Was bis zum Urteil verborgen bleibt

Erhan liest das Protokoll der Arbeit mit. Darum zeigen Protokoll, Commits und Pull Request bis zu seinem Urteil keine Reihenfolge, keine Route neben
einem Ergebnis und nicht, welche Fassung A und welche B ist. Vor dem Code werden nur die SHA-256 der Dateien `orders.json` und `sides.json` committet. Die Dateien
selbst folgen nach dem Urteil.
