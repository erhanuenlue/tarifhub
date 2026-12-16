# Judge v2, ticket 1 (#184): development set, question forms and blind sheet

State: 16 December 2026. Prepared in the analysis thread for the session that builds and measures the judge variants.
Everything here is development material from the editions 2026-01-01 and 2026-07-01. Nothing comes from the holdout,
from the Z4 question sets or from 2027 material.

## devset/

| File | Content |
| --- | --- |
| `statements.jsonl` | 101 statements, one per line: `id` (d001 to d101, shuffled with seed 20261215), `route` (claude or local), `text`, `citations`. No label, run or origin. This is all a judge may see of a statement, without `id` and `route`. |
| `passages.json` | 13 passage envelopes by citation ID, each exactly `generation._passage(record)` of the record the statement's run had. |
| `passage_variants.json` | Two passages differ between the passage cuts before and after #186 by one footnote digit. Both cuts are cited, so they appear as `...#a` and `...#b`; the envelope's `id` attribute is the variant ID. |
| `labels.json` | Per statement: `label` (supported, partly, false), `label_source`, `defect`, `origin` (run ID and index in the committed run records, and for an altered statement the `mutation` with its recipe). Keep this file away from every judge call. |
| `pair_texts.jsonl` | The six corrected texts of Erhan's contrast pairs in the format of `statements.jsonl` (`id` cp1c, cp2c, cp3c, cp4c, cp7c, cp8c; `route` is the route of the pair's original). No label. This is the file a judge call reads for them. |
| `contrast_pairs.json` | Erhan's six corrected versions of 16 December with their originals: same citations, the original judged «teilweise», the corrected text judged «belegt» by him. Measuring cases only. It carries his verdicts and reasons: keep it away from every judge call, like `labels.json`. |

Counts, to be used the same way in every text and table: 101 statements = 65 written by a route (claude 31: 21 supported,
10 partly; local 34: 18 supported, 15 partly, 1 false) + 36 altered (all claude; an entry is altered when its `origin` has a
`mutation`). Over all 101: 47 supported, 53 partly, 1 false. The 65 come from 33 committed runs on the demo question
(position 4700.00), 20 of which contribute one statement, so they carry no answer-level figure. The unit of every figure is
the entry, with the denominators 65, 36 and 101. One local sentence stands in three runs (d025, d058, d071), so the set
holds 99 distinct texts (local written: 34 entries, 32 distinct texts). Say so beside the figures; rule 3 counts that
sentence as one text.

`label_source`:

| Value | Count | Meaning | Binds a decision rule |
| --- | --- | --- | --- |
| `erhan_blind_16dec` | 9 | Erhan's blind verdict of 16 December on exactly this text | yes |
| `erhan_open_16dec` | 3 | Erhan's verdict of 16 December on the local sentence (one text in three runs), not blind | yes |
| `erhan_s4` | 20 | Erhan's verdict on the S4 sheet of 15 December. The 17 «belegt» among them were not judged again under his stricter line of 16 December; d082 is flagged in `recheck_16dec` (three altered statements carry that flag too: d008, d029, d087) | only where a rule below names the statement |
| `derived_from_s4_precedent` | 10 | the lead's transfer of one of Erhan's S4 verdicts to a statement of the same kind (the same restriction kept or dropped) | only where a rule below names the statement |
| `calibration_13dec` | 28 | the label of the committed calibration set of 13 December (T, D, F as supported, partly, false) | no |
| `by_construction` | 31 | an altered statement whose label follows from how it was built | no |

Statements the fixed decision rules name:

| Rule | Statements |
| --- | --- |
| 1, the six pairs | originals d078, d001, d012, d024 (claude) and d045, d046 (local); corrected texts in `pair_texts.jsonl` (cp1c, cp2c, cp4c, cp8c from claude originals, cp3c, cp7c from local ones; same citations as their originals) |
| 2, the seven written omissions of «im Zusammenhang mit Laboranalysen» | d003, d042, d048, d065, d073, d075, d085 (all claude; d065 judged by Erhan on the S4 sheet, the six others of the same kind) |
| 3, the local sentence on CHF 10 | d025, d058, d071 (local; one text in three runs) |
| 5, Erhan's «belegt» under the line of 16 December, so far | d006, d086, d095 (all claude) |

Rules 1 to 3 are counted over the named statements whatever their route; rules 4 and 5 are counted per route.

No statement, pair or passage of this set may appear as an example in an instruction to a judge or to a generating model.

## wording/

| File | Content |
| --- | --- |
| `form_a_system.txt` | Form a, the overall verdict: Erhan's verifier instruction of 16 December, verbatim, with his line breaks. The same text for every provider. |
| `form_a_schema.json` | Form a's output: his model `Verdict` (`urteil`, `begruendung`, `belege` with `id` and `zitat`, `grenzfall`) as a JSON Schema. No field per check point. |
| `form_b_addendum.txt` | Form b, source sentence and single check points: this text is appended to form a's text after one empty line. Policy, class rules and the ten check points stay word for word those of form a. |
| `form_b_schema.json` | Form b's output, in the order the work instruction asks for: `belege`, `einschraenkungen`, `pruefpunkte` (p01 to p10, in the order of form a's list), then form a's `urteil`, `begruendung`, `grenzfall`. |

The user message of both forms is the JSON object `{"aussage": <statement text>, "passagen": {<citation ID>: <envelope>}}`.

## sheets/

| File | Content |
| --- | --- |
| `facts-guard-mixed.md` | The released statements of `docs/evidence/2026-12-16-facts-guard/blind-sheet.md` (main a6d4878), shuffled, without route, question or run, identical statements once: 45 rows from 52. This is the copy Erhan judges, with belegt, teilweise or unbelegt. |
| `facts-guard-mixed-statements.jsonl` | The same 45 rows as data, one per line: `nr`, `text`, `citations`. No route, question or run. This is the file a judge call reads for them. The passages these rows cite are not in this bundle: the session builds their envelopes from its own store. |
| `facts-guard-mixed-key.json` | Row number to run and number on the original sheet (which names route and question). Not for Erhan before he has judged, and not for the code that builds a judge call. |

`SHA256SUMS` lists every file of this folder.
