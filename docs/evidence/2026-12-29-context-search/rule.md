# The rule, fixed before the questions are in

This file was committed before the judged questions existed in this repository. Nothing in it changes afterwards. The runner (`experiments/context-search/run.py`) reads an export only if every file listed at the end is unchanged, the working tree is clean and the commit of this file is on GitHub.

## The two questions

A passage taken out of its document often does not say what it is about. A model reads the whole commentary once and writes one line per passage that says where it belongs. The search reads the line and the passage.

- **B1:** does the line help against today's search? K against T.
- **B2:** does it help against a heading that code puts in front for free? K against U. In other words: does this need a model at all?

## The arms

Every arm ranks all 106 passages of nine editions of the BAG commentary for the question alone. Nothing is said to the search about the edition. The passages, BM25, multilingual-e5, the fusion by rank and all constants are the product's (`tools/commentary_rag/retrieval.py`); what differs is the text that BM25 and e5 read.

- **T, today:** the passage.
- **U, heading:** the heading of `headings.json`, a blank, the passage.
- **K, context line:** the line, a blank, the passage.

"Today" means today's ranking method asked across nine commentaries. The product's page asks within one edition, where 73 of 76 questions were complete in the first five passages on 25 December 2026.

Described only, without a test:

- T-e5, U-e5, K-e5: T, U and K with e5 alone.
- K-other: K with the lines of the other instruction.
- K-local: K with lines of the local model qwen3:4b-instruct-2507-q4_K_M, written with the instruction of K (temperature 0, seed 1, 16,384 tokens of context, thinking off; seed 2 for the second attempt). A passage whose line failed the check twice goes without a line. That is so for one of the 106, `2026-07-01/p4/s2.4/4`: with either line it would be longer than e5 reads. This arm exists only if its file of lines is in the list at the end.
- K-swapped: a counter-check in which every passage carries the line of another passage, drawn once with seed 20261228; none keeps its own.
- T-dates: T with a filter in plain code. A year named in the question, or a month and a year, restricts the editions. Two different years, none, or a date without an edition restrict nothing. A needed passage outside the restriction counts as 30.

## The lines

Written by claude-opus-5-6 with effort medium, one request per passage, for two instructions: ours (`line-instruction.txt`, as the system prompt) and the wording Anthropic published in September 2024 (`published-instruction.txt`, unchanged, with the one addition "Answer in German."). Code checks each line: one paragraph, not empty, finished, for our instruction at most 90 words, and line and passage together at most 512 tokens for e5. A line that fails is asked for once more, no other line is asked for twice, none is corrected by hand.

## The one choice on the development questions

48 development questions, written by a model and judged by nobody, were ranked with the lines of both instructions. The instruction with the lower mean of the number below became K, on a tie ours; `choice.json` holds the result. Nothing else was chosen there, and T, U and K were not compared there again. There the two sums were equal, 178 passages for each instruction, so ours became K by the rule for a tie. The page shows these questions as practice material, each with both searches side by side, and says how many are found earlier, at the same place or later with the line; no number of it is evidence and nothing was chosen from it.

The measure, the cap at 30 and the order of the two tests were fixed after a trial on these 48 questions, in which T, U and K had been compared with other lines. The numbers of that trial are no evidence.

## The number

The unit is one question. The number is how many passages must be read, from the top, until everything needed is there:

- a sentence is there when all passages of one of its places (`places.json`) are read,
- a selection when all its sentences are,
- the question when one of its selections is.

More than 30 counts as 30.

A question counts if it is marked as finished, is not struck, has wording and has at least one selection with a sentence.

## The tests

B1 and B2 each use the Wilcoxon signed-rank test for pairs, exact, two-sided, zero differences left out (`wilcoxon.py`). "Shown" means p below 0.05. If B1 is shown, in either direction, B2 is tested; otherwise B2 is a hint only. The direction is named: that of the larger sum of ranks. With fewer than 30 questions nothing is tested, only described.

## Always beside it

- in how many questions K needs fewer passages, more, and the same number;
- mean and median, and how many questions are complete in the first 5 and the first 10;
- the same per kind of question, and for proposed and self-written questions apart;
- U against T with the same counts and no test;
- both comparisons once more without questions that resemble each other: in the order of the sheet, a question is kept if no section of any of its selections belongs to a question kept before (counts only).

Described arms get counts and no test.

## Limits

- Erhan is the only judge.
- A model proposed 45 of the 60 questions, and he saw the sections it drew them from, so other places that would answer too may be missing. He wrote the other 15 with a section in front of him, so they may borrow its words.
- A part of a gain can come from everyday words in the lines that the official text lacks. That is wanted, but it is a synonym effect and not an understanding of the document.
- The headings rest on section borders corrected by hand (the product's heading reader finds none in two of the nine commentaries), so U is somewhat favoured.
- 106 passages are few.
- The kinds of question were chosen where today's search leaves room, and our instruction names what they need (edition, rejection, everyday words). The result holds for this mix and not for average use.
- If B2 is not shown, that does not prove the heading as good: sixty questions show only a clear difference.
- Measure, cap and order of the tests were fixed after the trial named above.
- Only the finding is measured, not an answer.
- One language, one kind of document.

## The run

The runner reads every file of the list below once and computes only from the bytes whose SHA-256 it has compared. The files of multilingual-e5 (`e5/` in the list, they lie in the cache of the computer and not in Git) it compares directly before the library loads them. Before anything is stored it compares all of them once more, and the commit and the working tree with those at the start; if one differs, nothing is stored.

It runs once and stores the full ranking of every arm and question. No run is repeated for a nicer number. If a defect forces a second run, the first is kept and the change is named. `score.py` computes every number from the stored rankings, the export and `places.json`, without a model; it refuses if the export, `places.json`, `wilcoxon.py`, this file or itself is not what the run and the list below name.

## What is frozen

multilingual-e5-large at revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3`; the runner also compares the library versions and the device with those in `choice.json`. SHA-256 of every file that decides a number:

<!-- frozen files -->
```text
3f9337832a180bfc2d6f8839dbe0badff337c8aa6962c7ddbb8279d0e0f8ab81  experiments/context-search/data/passages.json
1a604b0a90d3675f7d06007df67e387cdc2e48ae7caa94c81307927c2149bfed  experiments/context-search/data/texts.json
999f8171c4dabe318e599c75bfea3768fafce6b21568a0adab115824c9b1052a  experiments/context-search/data/places.json
1e715402424723bba24c9f4c1994873f29fd9fa2c64117700b1422cc628254eb  experiments/context-search/data/headings.json
3900b0bdee1ecd74fbb02c23fbf65727b54e6cdfdbd3433b01fa9fcc062f3a5c  experiments/context-search/data/choice.json
c88d80b58d8d2ba2dcd4fcc40516fa9ab5ef4c8fbe011b2e5f066ebfbbb9ce09  experiments/context-search/data/line-instruction.txt
1e487105564441e1668e426ad03b257bf7d37596a63dc5a5eeffdbab66d40a41  experiments/context-search/data/published-instruction.txt
43d3f9d05d56cf0e3ef57112e9b07d8d718d148a4773d7c6b6ad57a5ac412009  experiments/context-search/common.py
99900d084252121b3cc8f0b6c3ac2ce9dd682303fb82df4ef86174ceda29318f  experiments/context-search/arms.py
898a00bc08188b96f06f4e7f509fe3012a40da85d8ac008db49237f1e052165d  experiments/context-search/lines.py
4d0aecfec39f40f917bceffaab7d39faf99992bab6380ad0cbac97fffbf63f8a  experiments/context-search/run.py
45eeb3ec89967e303909b846acc0332b71de96c7c9430aaa0aefe04ccdd23c86  experiments/context-search/wilcoxon.py
3c4b02e2fe1b521a51fcdc2fa155f56ed8a0d9ed661858954b399c941ad5e236  docs/evidence/2026-12-29-context-search/score.py
7803c83d4f0a3a9e4bcdb94450587878b64d715fd6d77e8176fc50b9f3cf0d5a  tools/commentary_rag/retrieval.py
2eee3d471606a7a685b6191ce2f209bc372a7db59152d0ad38f9a33482d9430c  tools/commentary_rag/run_eval.py
2feff87ab40a2f8b6da60596c116a8e93a0fb2d06984ebdc26b427687ceb2fa3  services/ingestion/src/tarifhub_ingest/embeddings/embedder.py
4fd451e9ad84122e95cf3ae2fa3d6db967184f5aa5498336848591b1682bec0a  experiments/context-search/data/lines-local.json
e7d2d356a71979e08582a44119520b3f9eb3d15f21914474a85be55bd32203ca  experiments/context-search/data/lines-ours.json
3413e6687526fae9f7508cf1c59fa407843063dcacd2815b126a3c96861601d7  experiments/context-search/data/lines-published.json
56c469dba9e31869bb7dfceb9b3d76ac06549d1ba869509d8eb4e8aeb31d62d1  e5/1_Pooling/config.json
7d7af14813a22388e183b0ac3276e13887c7eb644d0a13af7c6252217066e43f  e5/README.md
e42d98d0c211928d788467aa951000391017f647c76ca8ce2ef6dd8d0c9ce5ca  e5/config.json
020afdebf2762b29fcaf286629a96c3b3b65af241f6a08226b1cfee60a21def6  e5/model.safetensors
c6e29747481e8b5dd2b58401966aeac910de39092f90cda9a704b1545f902b04  e5/modules.json
948201d8329907aae938fa62f9ceeed53f5694dacc2b87b9f3b78b37ee986529  e5/sentence_bert_config.json
cfc8146abe2a0488e9e2a0c56de7952f7c11ab059eca145a0a727afce0db2865  e5/sentencepiece.bpe.model
06e405a36dfe4b9604f484f6a1e619af1a7f7d09e34a8555eb0b77b66318067f  e5/special_tokens_map.json
62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626  e5/tokenizer.json
efb5c0d09722e5fe59a462cd2a9976ee216d55b037597d997cd3fe833216da15  e5/tokenizer_config.json
```
<!-- /frozen files -->
