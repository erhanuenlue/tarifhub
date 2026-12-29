# Each judged reason says what the author found

**The comparison page now says beside every judged sentence what Erhan found. Before, it gave only the sum, 3 of 8 confirmed, and a
reader of one position could not see whether its reason was one of the 3.**

On 24 December 2026 Erhan read ten changes of January to July 2026 and compared the reader of the import with his own reading
([record](2026-12-24-section-reader.md)). Of the 8 sentences the reader shows as a reason he confirmed 3. The other 5 stand at 13
positions. Vitamin D (1006.00) is one of them: the page gives as the reason of its lower tariff a sentence that speaks of the
Auftragstaxe, another position.

## What a reader sees

| Under the sentence | Meaning | Sentences at positions |
|---|---|---:|
| «Vom Autor geprüft: Grund bestätigt» | he read the sentence as a reason of this change | 159 |
| «Vom Autor geprüft: nicht der Grund dieser Änderung» | he read the section or the row and did not take the sentence as a reason of this change | 30 |
| «Vom Autor für diese Position nicht freigegeben» | he kept it out of the product answer and said nothing about its role | 1 |

The sentence with the sum has an ending of its own: «Die anderen 5 betreffen 13 Positionen und sind dort gekennzeichnet.»

**The 13 positions** are 1779.00 (one of its two sentences), the ten with a lower tariff (1006.00, 1245.00, 1314.00, 1374.00, 1446.10,
1718.10, 1727.10, 1749.00, 3333.00, 3396.00), and 4707.10 and 4707.20.

**4700.00 and 1368.00 carry marks as well and are not among the 13:** their sentences were not on the sheet of 24 December, Erhan had
filed them before on the approval sheet of the product answer (part B of that record). So every sentence that the judged reading shows
as a reason carries a mark, at 161 positions.

![The reason panel of 1006.00: under each of the two sentences stands that it is not the reason of this change](2026-12-29-reason-marks/reason-panel-1006.00.webp)

*The picture is not taken from a running comparison. The console shows the brief of 1006.00 that was captured from the real API on
16 December 2026 (`apps/tarifguard/tests/fixtures/analyst-amendment.json`), behind the mock server, with the answer «this is the
judged reading» set for the picture. For 1006.00 its sentences and sentence numbers equal those of the judged reading.*

## Where the marks come from

`apps/tarifguard/tests/section-reader-source.ts` reads them from three committed files of 24 December: `result.json`,
`44-urteil-erhan.json` and `reading.json`. It writes `apps/tarifguard/lib/section-reader.json`, and a unit test fails when the two
differ. Nothing is typed by hand. The script stops when the reading shows a reason that nobody judged.

A mark stands only beside the reading that was judged. The API recognises that reading by its content, as it did for the sum
(`judged_reading.py`). Beside any other reading the page says «Für diesen Vergleich nicht geprüft.» and shows no mark.

## What did not change

- **The reader:** its model, its instruction, its rules and its checks. It still shows the same sentences, the wrong ones too. The marks
  repeat judgements that exist. They are no new measurement, and the figures of 24 December stay as they are.
- **The words around it:** «Grund laut Modell» for the role and «Grund genannt» for the status, as the rule of 24 December fixed them.
- **The stored comparison, its key and the approvals:** the pull request touches only the console and this documentation.
- **The answers of the product page:** they take their reasons from approved sentences, not from the reader ([ADR-037](../adr/037-evidence-answer.md)).

## Limits

- **Not checked at the stored comparison.** On 29 December 2026 the author's machine held no stored comparison at the documented
  place (`~/.local/share/tarifhub/`), so no position was opened on it. The marks were checked against `reading.json`, the committed
  copy of 24 December, and in unit and browser tests.
- One judge, one pair of editions, and the judgement was not blinded.
- The marks help with this one comparison. A comparison of other editions, or a new reading of this one with other sentences, carries none.

## Run it again

```bash
cd apps/tarifguard && npm ci
npx vitest run tests/unit/section-reader.test.ts tests/unit/analyst-panels.test.tsx
npx playwright test e2e/reading-judged.spec.ts
```
