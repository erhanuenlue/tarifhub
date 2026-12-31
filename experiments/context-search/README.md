# Experiment: search with a context line

A passage taken out of its document often does not say what it is about. "This application is rejected" names neither the test nor the year. In this experiment the model gets the whole commentary of the Federal Office of Public Health (BAG) with each passage, one request per passage, and writes one line saying where that passage belongs. The search uses the line and the passage. A click shows both. Only the original counts as evidence. The method is Contextual Retrieval, published by Anthropic in September 2024.

Two questions are measured, in this order: does the line help against today's search, and does it help against a heading that code puts in front for free? The rule was fixed before the questions were in the repository: [rule.md](../../docs/evidence/2026-12-29-context-search/rule.md). What came out: [the evidence page](../../docs/evidence/2026-12-29-context-search.md).

The product and its index do not change. This folder is an experiment beside them ("Versuch" in German).

## Look at it

- **Without anything:** open [page/index.html](page/index.html) in a browser. It shows stored results, marked «gespeichert» with their date.
- **With your own question:** from the root of the repository, with the environment of the Change Analyst and multilingual-e5 in the cache (see the [README](../../README.md)):

  ```bash
  scripts/analyst python experiments/context-search/serve.py
  ```

  Then open <http://127.0.0.1:8060>. After about 20 seconds the page searches live, marked «live». This needs no key and no network: the lines are stored, and the search runs on this computer.

Only one step ever needs a key: writing the lines (`lines.py ours` and `lines.py published`, variable `TARIFHUB_ANTHROPIC_KEY`). They are written and stored, so nobody has to repeat it.

## What is live and what is stored

| Part | Live or stored |
| --- | --- |
| The lines of claude-opus-5-6, with model, tokens and time | stored in `data/lines-ours.json` and `data/lines-published.json` |
| The lines of the small model on this computer, for a described comparison | stored in `data/lines-local.json` |
| The questions on the page and their two rankings | stored in `page/stored.js`, written by `page_data.py` |
| A question you type | searched live by `serve.py` |
| The measurement | stored in [docs/evidence/2026-12-29-context-search](../../docs/evidence/2026-12-29-context-search/) |

## The files

| File | What it does |
| --- | --- |
| `data/` | nine commentaries as 106 passages and as 382 numbered sentences, in which passages each sentence stands, the headings, both instructions, the lines |
| `common.py` | where the files lie, and every model by its exact ID |
| `lines.py` | asks for the lines, one request after the other; code checks each one |
| `arms.py` | the arms: the same passages and the product's own ranking, another text in front |
| `prepare.py` | once before the freeze: today's arm against the stored rankings of 25 December 2026, and the choice between the two instructions |
| `run.py` | the measuring run; it refuses if anything differs from `rule.md`, and asks the GitHub API (`gh`) whether the freeze commit is in this repository |
| `wilcoxon.py` | the exact test, standard library only |
| `page/`, `page_data.py`, `serve.py` | the page, its stored data and its small server |
| `tests/` | offline: no key, no network, no model |

`score.py`, which computes every number, lies beside the rule in the evidence folder. So does `afterwards.py`, which only counts two groups of questions that were not part of the rule.

```bash
scripts/analyst python -m pytest experiments/context-search/tests -q --disable-socket --allow-unix-socket
```

One test compares the 106 passages with what the product's cutter makes of the nine PDFs of the BAG. The PDFs are not in Git; without them this test is skipped by name. The fonts in `page/` are Inter and JetBrains Mono under the SIL Open Font License ([FONTS-LICENSE.txt](page/FONTS-LICENSE.txt)).
