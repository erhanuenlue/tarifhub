# Search with a context line: does it find the right passage earlier?

**Not measured yet: rule, lines and programs are frozen, the judged questions are still to come.** This page is completed after the one run.

| | |
|---|---|
| Question B1 | Does a line that a model wrote in front of each passage help against today's search? |
| Question B2 | Does it help against a heading that code puts in front for free? |
| Material | 106 passages of nine editions of the BAG commentary, ranked by the product's own search |
| Rule | [rule.md](2026-12-29-context-search/rule.md), with the SHA-256 of every file that decides a number |
| Page and programs | [experiments/context-search](../../experiments/context-search/README.md) |

A passage taken out of its document often does not say what it is about. In this experiment a model reads a whole commentary once and writes one line per passage that says where it belongs. The search reads the line and the passage; a reader is only ever shown the original. The method is Contextual Retrieval, published by Anthropic in September 2024. The product, its index and its answers do not change.

By starting this work on 28 December 2026 Erhan admitted the commentary of 1 August 2022 for this experiment only, not for the product's index.

## The lines

| Lines | Passages with a line | Asked twice | Words | Tokens: input, cache written, cache read, output | Time |
|---|---:|---:|---|---|---:|
| our instruction, `claude-opus-5-6` with effort medium | 106 of 106 | 0 | 40 to 59 | 38,971 / 41,706 / 648,757 / 23,258 | 277 s |
| the wording Anthropic published, with "Answer in German." added, same model | 106 of 106 | 0 | 50 to 107 | 47,557 / 37,728 / 605,883 / 29,712 | 322 s |
| our instruction, the local model `qwen3:4b-instruct-2507-q4_K_M` | 105 of 106 | 1 | 19 to 54 | 501,131 / none / none / 10,625 | 668 s |

**One passage has no line of the local model.** It is `2026-07-01/p4/s2.4/4`, a piece of a long list of position numbers. In both attempts the model copied 50 position numbers into its line. With the passage that makes 541 and 538 tokens, and multilingual-e5 reads at most 512; it would have cut off the end without a word. By the rule a line is asked for twice at most and never corrected by hand, so the search reads this passage alone in the arm with the local lines. That arm is described only and decides nothing.

Code compared every line with its commentary. One line names a position number that stands nowhere in it: the local model wrote 3101.10 for `2023-03-01/p3/s2/1`. It stays, because a line only steers the search and nobody is shown it as evidence.

## What was checked before the questions came

- Today's arm gives the stored rankings of 25 December 2026 in 79 of 79 questions ([december-check.json](../../experiments/context-search/data/december-check.json)).
- The runner reads every frozen file once and computes from these bytes only. It refuses if one of them, the commit, the working tree or a file of the embedding model is not what rule.md froze, before the run and once more before anything is stored.
- It asks the GitHub API whether the commit that froze the rule is in this repository, and stops if there is no answer.
