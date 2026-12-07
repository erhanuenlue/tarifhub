# Judge calibration protocol (Z5)

The judge is an auxiliary measure. It may be reported only if, on the test answers, it agrees
with the human consensus well enough under a rule frozen before it is checked. Otherwise only the
human ratings count. The code is `z5_judge.py`; the measures are `z5_agreement.py`.

## Fixed before anything is judged

1. **Judge model.** Another model family than the generator (ZB1 p. 8): with a local Qwen
   generator the judge is Claude; with a Claude generator it is a local model (Qwen) or a Codex
   model. `run_judge` refuses a judge of the generator's family.
2. **Interface.** The judge receives exactly what a rater sees (question, editions, required
   statements, allowed open points, the answer, the text of the cited passages; `judge_content`)
   and must answer with the raters' rubric JSON (`judge_schema`). Anything else is no judgement.
   No judgement never counts as an acceptance; in kappa it is its own category.
3. **Rule** (SPEZIFIKATIONEN Z5): the judge may be reported if, on the test answers, Cohen's kappa
   of its overall verdict against the human consensus is at least 0.6 and its false acceptance
   (the share of human-rejected answers it accepted) is at most 0.2. An undefined measure fails
   the rule. "teilweise" counts as acceptance, as in probe P15, unless Erhan decides otherwise
   before calibration.
4. **Spending.** Every judge call is booked in `results/z5-judge-ledger.jsonl`. The pot is USD 0
   until Erhan sets one (`z4_books.amend_limit`); a local judge is booked at 0.

## Calibration on dev answers

5. Run the Z4 runner on the dev question set (tier `dev`: never a test family). Build a packet of
   its answers. Two people rate it with the same instruction sheet, and every disagreement is
   adjudicated. This gives the dev consensus.
6. Run the judge on the dev packet and compute the measures (`calibrate`). The prompt
   (`JUDGE_SYSTEM`) may be revised on dev answers only. Every attempt is kept with its prompt
   hash and measures; no test answer is shown to the judge or to the person revising the prompt.
7. Freeze: `write_calibration` writes the calibration record once, before any test answer is
   judged: the prompt's SHA-256, the judge's family and model, the thresholds and the dev
   measures.

## Check on test answers

8. Run the judge once on the test packet. The humans rate the same packet independently; the
   judge's output is not shown to them.
9. After both rating files are registered by hash and every disagreement is adjudicated,
   `check` computes kappa, raw agreement and false acceptance against the consensus and applies
   the frozen rule. It refuses dev answers, a packet of the calibration's question set, another
   judge model or a prompt that changed after calibration.
10. Report the measures, the decision and every judge call's cost and latency, whatever the
    decision. A judge that fails the rule is reported as not reliable; the Z4 results then rest
    on the human ratings alone.
