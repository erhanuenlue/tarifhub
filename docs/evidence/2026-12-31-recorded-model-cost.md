# What the recorded model calls cost

State on 1 January 2027. This page adds up the cost of the paid model calls that the evidence records of this project name. The amounts were calculated from the tokens the provider reported and from recorded prices. One exception: in the evaluation Z4 and in the repetition of 28 December ("Judge measured again") each call of a judge was booked at the dearer of the cost its client library reported and the recorded price. None is an invoice.

**Together USD 669.96, from 43 records.** It is not the bill: trials without a record are missing, and some records count cached input at the full price. Subscriptions are not in it either. One record, the comparison of 16 December, holds USD 394.62 of it, and USD 338.73 of that was for `gemini-4-carbon`.

| Date, 2026 unless stated | Record | USD |
|---|---|---:|
| 15 November | [First eight answers](2026-11-15-commentary-generation.md) | 1.93 |
| 20 November | [First agent run](2026-11-20-phase3-d1-agent-run.md) | 0.56 |
| 21 November | [Fixed search against agent](2026-11-21-phase3-E-comparison.md) | 4.57 |
| 29 November | [Fixed search, code condition and agent, 19 cases](2026-12-12-commentary-pilot-run-narratives.md) | 11.78 |
| 2 December | First Change Analyst answers (this record is only in the repository on GitHub) | 6.22 |
| 8 December | [Z4 smoke run](../adr/036-evaluation-data-and-judges.md) | 0.49 |
| 9 to 11 December | [Z4 main run and control](2026-12-11-z4-primary-run.md) | 22.74 |
| 13 December | [Claude runs for the demo](2026-12-13-demo-claude-runs.md) | 5.30 |
| 14 December | [Calibration of the source check](2026-12-14-claim-verifier-calibration.md) | 0.84 |
| 14 December | [Input of the local model](2026-12-14-local-answer-input.md) | 7.00 |
| 15 December | [Whole passages](2026-12-15-passages.md) | 2.58 |
| 15 December | [Display of the check](2026-12-15-verify-display.md) | 0.65 |
| 16 December | [Place of the source](2026-12-16-source-place.md) | 0.52 |
| 16 December | [Facts and guard, 44 runs](2026-12-16-facts-guard.md) | 6.56 |
| 16 December | [Four variants of a second judge](2026-12-16-judge-v2.md) | 394.62 |
| 17 December | [Second judge switched on](2026-12-17-judge-v2-evaluation.md) | 2.10 |
| 17 December | [Entry into force](2026-12-17-confirm-strict.md) | 1.07 |
| 17 December | [Foreign reason](2026-12-17-foreign-reason.md) | 0.82 |
| 17 December | [Official date](2026-12-17-official-date.md) | 0.77 |
| 18 December | [Demo core](2026-12-18-demo-core.md) | 0.85 |
| 18 December | [Second pair of the demo](2026-12-18-pair-b.md) | 6.33 |
| 18 December | [True reason](2026-12-18-true-reason.md) | 1.04 |
| 20 December | [Twelve live runs of the agent](2026-12-20-agent-live/README.md) | 1.30 |
| 21 December | [Two search ways, with trials](2026-12-21-search-ways/README.md) | 1.37 |
| 24 December | [Change of the local model](2026-12-24-local-model-switch.md) | 7.98 |
| 25 December | [False reasons](2026-12-25-causal-judges.md) | 8.30 |
| 26 December | [Reversed meaning](2026-12-26-reversed-meaning.md) | 10.14 |
| 26 December | [Traces](2026-12-26-model-traces/README.md) | 1.00 |
| 26 December | [Order by a model](2026-12-26-model-order/README.md) | 0.06 |
| 27 December | [Planted instructions](2026-12-27-planted-instructions.md) | 14.75 |
| 28 December | [Main page, first runs](2026-12-28-ai-engineering-console.md) | 2.41 |
| 28 December | [Judge measured again](2026-12-28-judge-remeasure/README.md) | 3.55 |
| 28 and 29 December | [Reader and critic](2026-12-28-reason-review.md) | 6.71 |
| 28 December | [Runs stored for the pipeline notebook](../../notebooks/ai-pipeline/README.md) | 0.91 |
| 29 December | [Lines of context for the search](2026-12-29-context-search.md) | 2.05 |
| 29 December | [Position check](2026-12-29-position-check/README.md) | 24.65 |
| 29 December | [100 more answers: answers, the product's checks, three judges](2026-12-29-judge-more-answers/README.md) | 43.67 |
| 29 December | [100 more answers, position check](2026-12-29-judge-more-answers/position/README.md) | 23.57 |
| 29 December | [Known faults, browser runs](2026-12-29-known-faults-repaired.md) | 1.65 |
| 29 December | [Reviewed reader](2026-12-29-reviewed-reader.md) | 7.45 |
| 30 December | [Reader with earlier wording](2026-12-30-reader-history.md) | 14.89 |
| 31 December | [Own section first](2026-12-31-own-section-first.md) | 13.51 |
| 1 January 2027 | [Tokens of the source check](2026-12-26-model-traces/README.md) | 0.70 |
| | **Sum, rounded once at the end** | **669.96** |

*Corrected on 1 January 2027: until then this page said USD 646.52, from 41 records. Missing were the product's own answers and checks in the measurement of 29 December (21.82) and the runs stored for the pipeline notebook (0.91). That made USD 669.26, from 42 records; the cent left over is rounding. The run of 1 January 2027 came after it.*

**How an amount was read.** Where a record names its own total, the row holds that total. Where it names only parts, the row is their sum. In the record of 16 December the parts are already rounded to cents; its raw logs and its ten live runs, added without rounding, come to USD 394.60, two cents less than the row. The amounts of a limit, a reservation or a forecast are not counted. The records were checked for runs counted twice; none was found.

**Where the amounts of three rows stand.** The USD 6.22 of 2 December are 18 calls of that day, each with its amount, in [`native-analyst-claude-ledger.jsonl`](../../notebooks/z6-change-analyst/daten/books/native-analyst-claude-ledger.jsonl). The USD 0.91 of 28 December are the fields `kosten_usd` of three files in `notebooks/ai-pipeline/gespeichert/`: 0.160740 in `schritt-07.json`, 0.602005 in `schritt-08.json` and 0.148099 in `schritt-08-lokal.json`. Of the USD 43.67 of 29 December the table of that page holds the new answers and the three judges, 21.85. The other 21.82, the product's own answers and checks, stand in its [`results.json`](2026-12-29-judge-more-answers/results.json) under `product`.

**Known only as a sum.** Not every amount can be followed down to the single call. Three examples: On 28 December the first try of one run has no amount of its own; what is left of the total of that page is about USD 0.15. On 27 December the cost of the checking models, USD 6.44 and USD 3.88, was read from run records that are not in the repository. And for the source check the records up to 31 December name number, time and cost per model, but no tokens; the run of 1 January 2027 shows the tokens of every call for one question ([traces, addendum](2026-12-26-model-traces/README.md)).
