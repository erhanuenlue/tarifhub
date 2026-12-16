# Measurement plan of the second judge (#184)

Fixed before the first measured call. The freeze record (`freeze.json`) holds this file's hash; nothing here changes after it.

## Sets and passes

- **S1**: the 101 statements of `bundle/devset/statements.jsonl` (65 written, 36 altered) and the six corrected texts of `pair_texts.jsonl`. The corrected ones stand outside every figure except rule 1 and hypothesis H2.
- **S2**: the rows of `bundle/sheets/facts-guard-mixed-statements.jsonl`. **Sealed.**
- **S3**: every statement the first run of five new questions generates on each route. **Sealed.**
- Sealed: raw answers are stored and committed. Until Erhan's labels of a set exist, nothing is written about what any judge said of its statements. Calls, technical errors, cost and latency may be stated.
- Every variant (V1a, V1b, V2a, V2b) judges every statement that cites a passage in three independent passes. The smoke test counts as no pass.
- V0 (luna and astra at low effort, strict) judges each S1 statement inside the answer it came from, in three fresh passes; an altered or corrected statement stands in the place of its original. On S2 and S3 the verdicts of the live run are pass 1, two more judgings of the whole answer are passes 2 and 3.

## Decisions and readings

- A statement is insufficiently supported when its label is `partly` or `false`.
- *own*: the variant's verdict and quote check alone; for V0, whether both judges confirm. *on top*: today's whole gate with the variant on top (for V0, the gate as it is). *in place*: the gate's code checks with the variant in the place of today's judges.
- The pairs, rules 1 to 5 and H5 are read from the *own* decision. Both gate readings stand beside it for the rules.
- A sheet row carries one label for each of its places. In a route's figure it counts once, as released when one of its places in that route is released. A statement without a citation is asked of no variant and has no *own* decision.

## Statement level

Per variant, route (Claude, local) and pass, on S1 over the 65 written, the 36 altered and all 101: false releases (released of the insufficiently supported, also by defect), false withholdings (withheld of the supported, by group of causes), the precision of the releases (read on the written ones), the diagnosis in three classes, the stability (the same decision in every pass, of the statements decided in every pass), calls without a usable verdict, the three outcomes of a quote, form b's contradictions with the stricter reading beside them, and how often a variant objects to a statement the code confirmed. Three entries of S1 (d025, d058, d071) are one local sentence; the figure over distinct texts stands beside the one over entries. Proportions carry count, denominator and the 95 % Wilson interval; below 20 statements only the count.

## Fixed pairs

V1a with V1b, V2a with V2b, V1a with V2a, V1b with V2b, V0 with V1b, V0 with V2b. Each as a four-field table (both, only the left, only the right, neither) per route, over the insufficiently supported (caught) and the supported (lost). No other pair.

## Rules

Each has to hold in every pass. A variant fails when it

1. withholds fewer than five of the six originals of the pairs (d078, d001, d012, d024, d045, d046), or more than one of the six corrected texts;
2. withholds fewer than six of the seven written omissions of «im Zusammenhang mit Laboranalysen» (d003, d042, d048, d065, d073, d075, d085);
3. releases the local sentence on CHF 10 (d025, d058, d071) at any of its entries;
4. releases more than a quarter of the statements Erhan labels «teilweise» on S2;
5. withholds more than 10 % (Claude) or 5 % (local) of the statements Erhan labels «belegt», read only from 20 such statements per route on.

Rules 1 to 3 hold per variant, 4 and 5 per route and only on what Erhan judged. H5 on S1: for each model, form b withholds more «teilweise» statements than form a over both routes together, and fewer in no route. No variant is chosen here and no hypothesis is called supported.

## Answer level (S3, once the labels exist)

Shown «teilweise» and «unbelegt» statements per answer and in total; retention (shown «belegt» of all generated «belegt», undefined without one); answers with nothing shown; losses by group of causes; apart from these the refused answers, the answers without a statement and the statements per question. Counts only.

## Cost and latency

Per call and per answer (mean and maximum) from the logged tokens at the recorded prices. Within an answer the calls run side by side, so its latency is that of the slowest.
