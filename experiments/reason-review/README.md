# Experiment: does a second agent help to find the reason of a tariff change?

An experiment beside the product. The product does not use this folder, and nothing here computes or changes a tariff value.

The BAG changes the tariff or the rule of a laboratory analysis and explains many of these changes in a commentary. The
question here is small: **which sentences of a section give the reason for one change?**

```
change + section ──> reader ──> code ──> critic ──> person
                       ^          |         |
                       └──────────┴─────────┘  once more, if an answer cannot be read;
                                               a second reading, if the critic left no sentence
```

| Step | Who | What it may do |
|---|---|---|
| Reader | a small local model (`qwen3:4b-instruct-2507-q4_K_M` through Ollama) or `claude-sonnet-5-6` | says for every sentence whether it gives the reason |
| Code | no model | accepts an answer only if every sentence is answered exactly once and none is invented; finds the position numbers in each sentence |
| Critic | `claude-sonnet-5-6` | tries to refute every marked sentence; it can only strike one, never add one |
| Person | you | has the last word; without a decision a run stays «wartet auf dich» |

Each completed step is saved to SQLite before the next one starts. A killed run resumes after the last saved step. It repeats a call interrupted in the middle and skips calls whose results were saved.
That saved state is the only memory: no agent learns from an earlier case.

A program ([GEPA](https://github.com/gepa-ai/gepa)) then rewrites the reader's instruction from its own mistakes. Whether the larger
model, the critic and the new instruction help is measured by a rule that was fixed first:
[rule.md](../../docs/evidence/2026-12-28-reason-review/rule.md).

The rule never changed. The technical call was repaired once afterwards, before any model had read a section of the measurement: the
small model is now asked so that the answer form binds from its first token, and a reading has exactly one entry per sentence. What was
wrong, how it was proven and what changed stands in [call-v2.md](../../docs/evidence/2026-12-28-reason-review/call-v2.md).

## Look at it

**Without a key and without Ollama:** open `page/index.html` as a file. It shows stored runs, marked «gespeichert» with
date and duration. A stored run is open, it cannot be decided there.

**Live:** with Ollama running, from this folder:

```bash
unset UV_PYTHON  # This experiment needs Python 3.12 even if the repository tests selected 3.14.
uv sync --frozen
uv run --no-sync python -m reason_review.server
```

Then open <http://127.0.0.1:8059>. Runs started there are marked «live». The critic needs `TARIFHUB_ANTHROPIC_KEY` in the environment;
without it the critic is off and the page says so. One run costs about one US cent. The local model is shared through a lock file, so a
run can wait: «wartet auf das lokale Modell».

Every step and every model call is written as an OpenTelemetry span to `runs/spans.jsonl`, with the names of the GenAI semantic convention.
That convention is still in development, so names may change. `REASON_REVIEW_OTLP=http://127.0.0.1:6006/v1/traces` also sends the spans to a
Phoenix on this computer. A span holds no text, no key and no header.

## Test it

```bash
uv run --no-sync pytest -q
```

No test reaches a model. The page tests need Chromium (`uv run --no-sync playwright install chromium`). One test compares all 301 sentences
with the pinned PDFs; the PDFs are not in Git, so elsewhere it is skipped by name.

## Measure it

```bash
uv run --no-sync python -m reason_review.optimise       # GEPA, one to two hours
uv run --no-sync python -m reason_review.runner S       # one arm; then L, SC, SG and the described ones
python3 ../../docs/evidence/2026-12-28-reason-review/score.py
```

The first two refuse to send anything of an untouched section while a frozen file differs from what `rule.md` and `call-v2.md` list, the
judgement is missing or the tree is dirty.
The last one needs no model: it recounts every number from the stored answers.

On `main`, and in any copy without the history of pull request #292, the first two commands always refuse. The pull request landed as one
commit, and the lock checks that the judgement and the repaired call each came in by a commit of its own. To repeat the measurement, use
the history of the pull request in a clone from GitHub. Move the stored answers away first, because a stored answer is never asked for again:

```bash
git fetch origin refs/pull/292/head
git worktree add --detach ../tarifhub-292 FETCH_HEAD
cd ../tarifhub-292/experiments/reason-review
mkdir ../../../answers-292
mv ../../docs/evidence/2026-12-28-reason-review/answers/*.jsonl ../../../answers-292/
unset UV_PYTHON  # This experiment needs Python 3.12 even if the repository tests selected 3.14.
uv sync --frozen
uv run --no-sync python -m reason_review.runner S
```

## What is where

| Path | What it is |
|---|---|
| `reason_review/request.py` | the one request text of every reader, the critic's request, the schemas, and the check of an answer |
| `reason_review/models.py` | the one function that sends a request, and what it refuses |
| `reason_review/flow.py` | the graph |
| `reason_review/freeze.py`, `judgement.py` | what is fixed, and what an export of the sheet must look like |
| `reason_review/runner.py`, `optimise.py` | the arms, and GEPA |
| `reason_review/run.py`, `server.py`, `view.py`, `stored.py` | a live run as a process, the page's server, and the stored runs |
| `data/` | the [cases and instructions](data/README.md) |
| `page/` | the page; the fonts Inter and JetBrains Mono are under the SIL Open Font Licence ([Inter](page/fonts/OFL-inter.txt), [JetBrains Mono](page/fonts/OFL-jetbrainsmono.txt)) |
