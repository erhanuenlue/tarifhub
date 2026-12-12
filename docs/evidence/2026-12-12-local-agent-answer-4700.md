# Change Analyst, the local agent answer on 4700.00: asked again with the schema, or refused with its reason

Record of 2026-12-12, issue #163 (found in the fresh-start review #152). On the standalone Docker installation
the first fresh answer for position 4700.00 (editions 2026-01-01 to 2026-07-01, local model
`qwen3:4b-instruct-2507-q4_K_M` on the container's CPU) ended after 374.6 s as `invalid_answer
(schema_invalid)` with no search and no source, and the run record said only "7 schema problems".

**What this shows and what it does not.** It shows the cause of that refusal, a change of the adapter that
removes it at the narrowest place, and a refusal that now names its failing checks. It does not measure a
rate: each live line below is one run, and the model's text is never quoted (it is described by kinds).

## Cause

The failed run's raw answer (read only, from the run's local folder) parses as JSON, but its top-level keys
are the keys of a JSON schema (`type`, `properties`, `required`, `additionalProperties`) and the answer sits
under `properties`. That is 3 missing keys and 4 unexpected keys, the 7 problems of the record. While the
search tool is offered Ollama cannot constrain decoding, so the adapter states the answer's form as one
system sentence that contains the schema (`TARIFHUB_ANALYST_SCHEMA_HINT=schema`), and the model copied that
schema's shape. The page of 2026-12-02 ("The local model's form") had seen the same copy for two-position
selections.

| Hypothesis | Experiment | Evidence | Verdict |
|---|---|---|---|
| (a) the model copies the schema stated in the hint | the recorded answer's top-level keys | the schema's four keys, the answer nested under `properties` | cause |
| (b) the prompt exceeds `num_ctx`, Ollama cuts the front | the run's usage block | 3'318 input tokens against `num_ctx` 8'192; the adapter refuses an overflow (HTTP 400), never truncates | ruled out |
| (c) the answer is cut off by `num_predict` | stop reason and parse | `end_turn`, 742 output tokens of at most 2'048, the text parses as JSON | ruled out |
| (d) where the seconds went | Ollama's log of run 1 below (alone on the machine) | two `/api/chat` requests: the token count (prompt evaluation, 3 min 00 s) and the one generation (4 min 00 s, 2.98 tokens a second); no search | not a cause, but a bound on any fix that adds a pass |

Switching the hint to `example` is no fix: on 2026-12-02 it repaired the two-position selections and broke
the three-position one (an invented passage ID). The form of the answer depends on the wording, the position
set and the prompt length; only constrained decoding makes it right by construction.

## Change

- **The adapter asks again** (`tools/commentary_rag/local_provider.py`). When the model answers in text while
  the search tool is offered and the text does not fit the request's answer schema (not JSON, or off the
  schema), the adapter sends the same request once more with the schema as Ollama's `format`. Ollama passes
  that schema to llama-server's grammar, so the form is right by construction. The prompt is unchanged (the
  tools stay in it), so the evaluated prefix is reused and the second pass costs its output only. The loop
  (`evidence_agent.run_case`, unchanged) checks the answer as any other: schema, and every citation must be a
  passage it supplied. Nothing is loosened; an answer off the schema twice, or citing a passage not supplied,
  is still refused. Both passes are listed beside the message as `local_passes` (form, shape, tokens,
  seconds), never with text.
- **The first pass stops early.** Measured alone, the unconstrained first answer of 4700.00 took 244 s for
  730 tokens (2.98 tokens a second) after a 3-minute prompt evaluation (run 1 below). A second full pass of
  that length would have ended the question near 690 s, beyond the agent's 600 s budget, where the loop
  refuses with `deadline`. This variant was not run live; the figure is that run's throughput times the
  second pass. So the first pass (only while the tool is offered) is streamed and stopped as soon as its
  first key is complete and lies outside the closed answer schema (`additionalProperties: false`): no text
  that follows could make that answer pass the loop's check. A first key of the schema, prose or a search
  request is read to its end as before.
- **A refusal names its kinds** (`tools/commentary_rag/analyst_api.py`, `AgentPanel.tsx`). A run that ends
  in `invalid_answer` carries `answer_problems`, the failing checks by kind and count in a closed vocabulary
  (`not_json`, `not_an_object`, `missing_key`, `unexpected_key`, `schema_copied`, `status_value`,
  `missing_evidence_shape`, `claims_shape`, `claim_shape`, `claim_type`, `citation_not_supplied`, `other`),
  in the response and in the run record, never a key or word the model chose. The loop's own record keeps
  its integer `schema_problems`. The console shows the kinds under "Keine angenommene Antwort".

Tests: `test_product_books.py` (the schema-shaped answer is stopped at its first key and asked again with
`format`; prose is read to its end and asked again; an answer starting with a schema key and a search are
not asked again; citations are still checked; off the schema twice is refused; the last call without a tool
is not asked again), `test_analyst_api.py` (each kind, no model-chosen key in the kinds, none for an accepted
answer), `tests/unit/agent-problems.test.tsx` (the panel line).

## Live runs

Standalone installation `tarifhub-fresh` (Docker Desktop on Apple silicon, CPU only, `num_ctx` 8'192, hint
`schema`), driven through the console's own proxy (`/api/analyst/agent-runs`) with the comparison the July
import persisted. Each line is one run: run id, outcome, seconds, generation calls of the loop, the adapter's
passes, the check against the brief.

**Alone on the machine (the timings).** Between 18:22 and 18:59 UTC no other session ran tests and no other
Ollama was busy. Before: the API image built from `main` at `8eed75c` (run 1) and the review's image of
`6bafff5` (run 6); between those two commits no Python, Dockerfile or compose file changed. After: the image
built from this branch.

| Run | State | Positions | Outcome | Seconds | Calls | Adapter passes | Check, kinds |
|---|---|---|---|---|---|---|---|
| 1 `ca-20261212T182303Z-8a63891b` | before | 4700.00 | `invalid_answer (schema_invalid)` | 446.1 | 1 | (none) | `missing_key` 3, `unexpected_key` 4, `schema_copied` |
| 2 `ca-20261212T183512Z-a193d7ac` | after | 4700.00 | `answer (partial)` | 156.0 | 1 | stopped after 3 tokens (0.7 s); with `format`: fits, 674 tokens (145.6 s) | consistent |
| 4 `ca-20261212T184324Z-8bb182d7` | after | 4700.00 | `answer (partial)` | 163.3 | 1 | stopped (1.3 s); with `format`: fits, 674 tokens (157.0 s) | consistent |
| 5 `ca-20261212T184635Z-113073d1` | after, Ollama restarted (cold) | 4700.00 | `answer (partial)` | 308.2 | 1 | stopped (0.5 s); with `format`: fits, 674 tokens (153.4 s) | consistent |
| 6 `ca-20261212T185233Z-3aeac273` | before, Ollama restarted (cold) | 4700.00, 1368.00, 6107.35 | `answer (partial)` | 363.7 | 1 | (none) | contradicted: 3 statements withheld (`relationship`, `change`, `position_status`) |
| 3 `ca-20261212T183801Z-8c0177df` | after | 4700.00, 1368.00, 6107.35 | `answer (partial)` | 300.9 | 1 | fits at once, 775 tokens (165.7 s): not asked again | contradicted: 1 statement withheld (`relationship`) |

- **Where the seconds went.** Every run made one call of the loop and no search (model 0, service 0 of 2).
  Run 1: the count (prompt evaluation of 3'318 tokens) 3 min 00 s, the generation 4 min 00 s. Run 5 (cold):
  the count 2 min 30 s (3'318 tokens in 146.8 s), the stopped first pass 0.5 s, the constrained pass
  153.4 s. In runs 2 and 4 the count took seconds because Ollama still held the same prompt, so 308.2 s
  (run 5) is the time of a first question on a freshly started model; it stays 292 s under the budget.
- **4700.00.** Refused before (as in #152), accepted after in three of three runs, each citing the same three
  supplied passages (`2026-07-01/p4/s2.4/1`, `p6/s2.5/2`, `p6/s2.5/5`) and consistent with the brief.
- **The control.** Both control runs are accepted by the loop (`answer`), and in both the check against the
  brief reports all three official changes reported and the commentary cited. In both it says
  "contradicted": statements of the answer that the verified evidence contradicts were withheld (shown as
  withheld, never rewritten), one relationship statement after, three statements before. The control is
  contradicted in both states; the fix does not make it worse; the cause of the difference in withheld
  claims is not established (n=1 each). The two runs ran on different images: in run 3 the streaming
  adapter read the first pass to its end (it fitted the schema, so nothing was asked again), in run 6 the
  adapter of `main` read it in one response.
- **Repeats.** Runs 2, 4 and 5 (the same input after the fix) gave the same 677 output tokens and the same
  citations. Run 1 and the #152 run (the same input before) differed: 730 and 742 output tokens, the same
  kinds.

**Measured under parallel load (not timings).**

- `ca-20261212T151534Z-b5b0a486` (#152, image of `6bafff5`): `invalid_answer (schema_invalid)`, 374.6 s,
  1 call, kinds `missing_key` 3, `unexpected_key` 4, `schema_copied` (read from the raw answer).
- A replay of that run's recorded first request against this installation's Ollama while two other sessions
  ran browser tests and this ticket's test suite ran: no answer within the client's 1'200 s.

## Limits

- One model (Qwen3-4B, q4_K_M) on the CPU of the Docker VM of one Mac (Apple silicon); six runs as listed,
  not a measured rate. The control is n=1 before and n=1 after.
- The model searched in no run; the demo's visible search decision still comes from the service's follow-up
  where a position has no passage (none here).
- The Claude route is untouched and was not run (no paid call).
- The early stop decides on the first key only; an answer that starts with a key of the schema and goes
  wrong later is read to its end, asked again, and costs a second full pass (not seen in these runs).
