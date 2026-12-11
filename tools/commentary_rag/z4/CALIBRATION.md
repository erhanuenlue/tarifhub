# Judge protocol (Z5)

Agents score every answer; one person rates a small sample of them, and that sample is the
reference the judges are measured against (ADR-036). No judge result is reported without its
agreement with the reference next to it. The code is `z5_typed.py` (typed judges),
`z5_reasoning.py` and `z5_judge.py` (reasoning judges), `z4_scoring.py` (scores) and
`z5_packets.py` with `z5_agreement.py` (reference and measures).

## Fixed before anything is judged

1. **Judges.** Four, none of the generator's model family (the generator is Claude Opus 5.5):
   two reasoning judges that read a whole answer and write a rubric verdict with a rationale
   (`openai/gpt-6.2-sol`, `gemini/gemini-4-neon`), and two typed judges that answer small yes/no
   and choice questions with a probability each (`openai/gpt-6-luna` over the Decisions API,
   `typesafe/jev-1.14.0`). `run_judge` and `run_typed` refuse a judge of the generator's family.
   IDs, effort and dated prices are in `judges.json`.
2. **What a judge sees.** Exactly what the reference person sees (question, editions, required
   statements, allowed open points, the answer, the text of the cited passages); never the
   variant, the run or another judge's output. A typed question sees only the part it is about.
3. **Wording.** The reasoning prompt (`JUDGE_SYSTEM`) and the typed questions (`WORDING`) are
   pinned by SHA-256 in every run record. Anything a judge returns outside its schema is no
   judgement. No judgement never counts as an acceptance; in kappa it is its own category.
4. **Bands.** A typed judge's probability is kept raw. Until they are calibrated on a reference
   sample, the default bands apply: 0.7 or more is yes, 0.3 or less is no, between is `pruefen`
   (review). `pruefen` is its own category and is never counted as a yes or a no.
5. **Reference sample.** 20 answers of the packet, one per question, chosen by the packet's
   seed when the packet is built, so before any judge ran. The person rates each as `ja`
   (correct), `teilweise` (partial) or `nein` (wrong), blind to the variant and to the judges.
   The file is registered by SHA-256 before any comparison.
6. **Spending.** Every judge call is booked in a judge ledger (`z5-judge-ledger.jsonl`: the one
   in `results/` by default, the run folder's own for a run of `z4_run.py`). The pot is USD 0
   until Erhan sets one (`z4_books.amend_limit`, or the pot given to the run command).

## What is reported

7. Per judge, against the reference on the sample: Cohen's kappa and raw agreement of the
   overall verdict, and false acceptance (the share of answers the reference rejected that the
   judge did not reject). "teilweise" counts as acceptance, as in probe P15.
8. Per typed judge: the AUROC of its score (the mean probability of the statement questions, or
   the abstention probability where an abstention is expected), correct against the rest and
   usable against wrong. It is undefined when the sample holds one class only.
9. Between every two judges: kappa and raw agreement over the answers both judged, with the
   number of answers left out because one of the two gave no verdict. Two judges that both
   gave none have not agreed; with no answer both judged, the measures are undefined.
10. The thresholds each judge is held against: kappa at least 0.6 and false acceptance at most
    0.2. With 20 answers both measures are still coarse: one answer moves raw agreement by 5
    percentage points, and false acceptance by more, because it counts only the answers the
    reference rejected. An undefined measure does not meet the thresholds. A judge below them
    is reported with that stated; its scores are then not presented as validated.
11. Every judge call's cost and latency, whatever the result, and each judge's stability: the
    first answers of the reference sample are judged a second time (the providers take no seed),
    and the report says how many kept their verdict and, for a typed judge, how many single
    judgements could be compared (both passes gave one), how many kept their band and their
    chosen option, and the largest shift of any one probability.

## Calibration on dev answers, check on test answers

12. On the dev question set (tier `dev`: never a test family), the prompt, the typed wording and
    the bands may be revised. Every attempt is kept with its hashes and measures; no test answer
    is shown to a judge or to the person revising.
13. `calibrate` writes the record of a reasoning judge once, before any test answer is judged:
    the prompt's SHA-256, the judge's family and model, the thresholds and the dev measures.
14. `check` then runs once on the test packet against its own registered reference. It refuses
    dev answers, a packet of the calibration's question set, another judge model or a prompt that
    changed after calibration.
