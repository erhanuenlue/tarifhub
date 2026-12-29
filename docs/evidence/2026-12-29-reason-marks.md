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

*From the running console at a copy of the stored comparison on 29 December 2026, 1280 px wide.*

## Where the marks come from

`apps/tarifguard/tests/section-reader-source.ts` reads them from three committed files of 24 December: `result.json`,
`44-urteil-erhan.json` and `reading.json`. It writes `apps/tarifguard/lib/section-reader.json`, and a unit test fails when the two
differ. Nothing is typed by hand. The script stops when the reading shows a reason that nobody judged.

A mark stands only beside the reading that was judged. The API recognises that reading by its content, as it did for the sum
(`judged_reading.py`). Beside any other reading the page says «Für diesen Vergleich nicht geprüft.» and shows no mark.

## Checked at the stored comparison

On 29 December 2026 the console ran on a copy of `~/.local/share/tarifhub-demo/vergleich.db`, taken read only. The SHA-256 of that
file (`20b661777bae…`) is the one `reading.json` records for the store it was copied from, and `check_reading.py` of 24 December
found one difference on the copy, its bytes, with the content hash of the judged reading (`0f3e500374f5…`).

A script that is not committed opened 19 positions and compared the mark under every sentence shown as a reason: the 13 positions,
4700.00, 1368.00, and 6107.35, 6203.56, 6230.56 and 6237.56 for the confirmed sentences. All 19 showed the expected marks. The other
142 of the 161 positions were not opened; for them the marks rest on `reading.json` and the tests.

## What did not change

- **The reader:** its model, its instruction, its rules and its checks. It still shows the same sentences, the wrong ones too. The marks
  repeat judgements that exist. They are no new measurement, and the figures of 24 December stay as they are.
- **The words around it:** «Grund laut Modell» for the role and «Grund genannt» for the status, as the rule of 24 December fixed them.
- **The stored comparison, its key and the approvals:** the pull request touches only the console and this documentation.
- **The answers of the product page:** they take their reasons from approved sentences, not from the reader ([ADR-037](../adr/037-evidence-answer.md)).

## Limits

- One judge, one pair of editions, and the judgement was not blinded.
- The marks help with this one comparison. A comparison of other editions, or a new reading of this one with other sentences, carries none.

## Run it again

```bash
cd apps/tarifguard && npm ci
npx vitest run tests/unit/section-reader.test.ts tests/unit/analyst-panels.test.tsx
npx playwright test e2e/reading-judged.spec.ts
```
