# Rule of the re-measurement: gpt-6.3-astra judges the answers of December again

Fixed before the first paid call: this file and the command were pushed first, and `z5_rejudge.py run` refuses to send anything unless the commit that holds this file is on GitHub and every digest below still fits. Nothing in this file changes afterwards.

On 11 December 2026 four models judged 60 answers of the Z4 primary run and 20 answers with one planted error each ([evidence](../2026-12-11-z4-primary-run.md)). The judge that met both thresholds of [ADR-036](../../adr/036-evaluation-data-and-judges.md) was `gpt-6.2-astra`. The product uses `gpt-6.3-astra` today, for another task. This measurement gives `gpt-6.3-astra` the task of December.

## 1. What this is, and the one thing that changes

This is a re-measurement after the results of December were known. One thing changes: the model, `openai/gpt-6.3-astra` instead of `openai/gpt-6.2-astra`. The answers, the instruction, the output schema, the effort (`xhigh`), the output allowance (32,000 tokens), the input cap (80,000 tokens), the time limit and LiteLLM's version are those of December. Every request is compared with its checked digest before it leaves. `z5_rejudge.py check` holds the digest of each of the 60 requests against the ledgers of December, and its counting code against the published figures of `gpt-6.2-astra`.

Judged are 60 answers in three groups of 20:

- **E1:** the 20 answers of the registered reference, rated by the author on 11 December (16 `ja`, 4 `teilweise`, 0 `nein`);
- **the further 20:** rated by the author on 26 December (13 `ja`, 2 `teilweise`, 5 `nein`);
- **the control:** 20 answers the author wrote with one planted error each; the expected verdict is `nein`.

The one answer that was rechecked after the registration of E1 ([December page](../2026-12-11-z4-primary-run.md), section 7) is not among them.

| What | SHA-256, or version |
|---|---|
| packet of the 60 answers | `c3f721948e5a73ee85627905df2f38e489a6c311c2b93f2dfeaca45a572909e6` |
| packet of the control | `56f731a5d438bd6a43e4eba17e58be44987953d60f7754dad6aff1cb2c89e9e3` |
| reference E1 | `f8b7d7450c14cb5735abd6eefff299587f975d33cc5c6a625ae36bb6de27a12b` |
| author's file of 26 December | `86dab2f3351a37a3659098bfee038ea79fced66ed538a5a899ea881717dcd0f3` |
| specialist's file | `2ece4a530eaccec0908945687abd73f1472873ad476b5603c34594e9cab47e48` |
| selection | `2ae177cc1772f2a9d876578470df64a7d528014109a692bab8522455f77820e1` |
| system prompt | `a68ecf672b359e81c0989f973bfe7b578e380c470deb1ecb5cd38870b7fe0034` |
| judges-remeasure.json | `4906cf1efe0b7165c917045fb176df48f62e12eb56c69fa9e466e3af1f4af66e` |
| z5_judge.py | `a60d2fbe833fec9fb026d395727d769948fc9111fa3c7fa79355c77187787ce4` |
| z5_reasoning.py | `518a602525b9a65c20958ea2a6c99f27c9a6616e8c5ba950bf29e5d5c5a2b4a9` |
| z5_agreement.py | `82e73ce51d887f9783a703bad20738333ef4cc5ab5111589c3e4075f6539f27c` |
| z5_rejudge.py | `992eefdd350dc2efd513e217ca3918a6d505a5141d3debbfde6a4f79fdee1976` |
| LiteLLM | `1.112.2` |

All other code is that of the commit that holds this file.

## 2. Three passes

There are three complete passes over the 60 answers. Pass 1 is the figure that stands beside December, because every answer was judged once then. Passes 2 and 3 show how far the figure moves by itself. All three are always named together. They are never averaged and never pooled, and no pass is repeated for a nicer number. The command refuses a pass that is complete.

## 3. Main figure and second figure

- **Main figure:** Cohen's kappa against E1, three levels, 20 answers, unweighted.
- **Second figure:** how many of the 20 control answers the judge accepted, in the two readings of December: `ja` alone, and `ja` or `teilweise`. The rate is taken over the valid verdicts.

## 4. When a pass meets the thresholds

A pass meets the thresholds of ADR-036 with a kappa of at least 0.6, unrounded, and a false acceptance of at most 0.2 in both readings. The sentence of the result is "meets both thresholds in n of 3 passes", for every n from 0 to 3. The bar on the page «Messung» is dark only for 3 of 3.

## 5. Described beside it, deciding nothing

- Agreement and kappa over all 40 answers the author judged.
- How many of the author's five `nein` the judge accepted, as `ja` and as `teilweise`.
- How many of the 60 answers got the same verdict in all three passes.
- On how many of the 60 pass 1 and `gpt-6.2-astra` agree.
- For E1, for the further 20 and for all 40: the 3 x 3 table of counts, author against judge.

The same figures are counted for the stored verdicts of `gpt-6.2-astra`, as far as one judgement per answer allows them.

## 6. Against the specialist

In a file (`specialist.json`) and a section of their own: agreement and kappa against the specialist's verdicts on the 20 answers of E1 and on all 40, per pass. The specialist may withdraw until 6 January 2027. Then this file and this section go, and nothing else on the page refers to them.

## 7. The result is reported however it turns out

In the same place, with the same words, also if it is worse than December's.

## 8. What no sentence says

- No sentence says that `gpt-6.3-astra` judges better or worse than `gpt-6.2-astra`: 20 answers, one reader, and `gpt-6.2-astra` judged once. One answer moves raw agreement by 5 points and kappa by 0.1 to 0.2.
- No sentence draws a conclusion for the product, and no setting of the product is changed after it.

## Calls that fail, and replies that are no judgement

- **Technical failure:** no reply arrived (time-out, broken connection, status 429 or 5xx, access refused, or the process ended while the call was out). The call is made once more at the end of its pass, and both are listed by class. If the second call fails too, the answer has no judgement in this pass.
- **No judgement:** a reply that arrived and is unusable (cut, refused, not the asked form, or from another model), or a request the provider rejects as such (status 400 or 422). It is not asked again. A reply is kept the moment it arrives, so a process that ends right after it leaves nothing to ask again.
- **How a missing judgement counts:** as in December. Against a person it is a disagreement; on the control it is outside the denominator and is named beside the rate. It is never "the same verdict". It is not always the worst case for kappa: `no judgement` is a category the author never uses, so it can leave kappa slightly higher than a wrong verdict would. The number of missing judgements therefore stands beside every kappa.
- **Stops:** three technical failures in a row stop the run. A stopped pass goes on where it ended; an answer that was judged is not asked again. The books hold a pot of USD 25 and refuse a call that does not fit.
- **Before pass 1:** one invented answer is sent, to see that the model accepts the effort and which model ID comes back. If it is not judged, none of the 60 is sent. If effort `xhigh` is refused, the measurement ends there; no other effort is chosen.

## Limits known beforehand

- The reference is one person's reading of 20 questions in five families.
- The author wrote the control himself.
- The 40 answers hold two per question, so they are not 40 independent cases.
- The provider lists no dated version of the model, so the figure holds for the days of the calls.
- The independent review of this work ran on the same model.
