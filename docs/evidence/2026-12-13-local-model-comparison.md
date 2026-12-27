# Change Analyst, larger local models against Qwen3-4B: three development questions, natively under Ollama

Record of 2026-12-13. The local model is the only offline path of the Change Analyst since the container tooling left the
repository (#173). This page measures, on one Mac, whether a larger local model than
`qwen3:4b-instruct-2507-q4_K_M` answers three development questions correctly, how fast it does so natively
under Ollama (Metal), and whether it fits beside the API and the console. [ADR-033](../adr/033-local-models.md)
asks for exactly this revisit ("when a larger local model fits the M1 Pro").

**Development measurement on three questions, not an evaluation result: do not cite it as one.**

## The questions and their criteria (written before the first run)

All three ask for the editions 2026-01-01 to 2026-07-01 on the persisted comparison of the July 2026 edition,
through `POST /api/v1/agent-runs` with `evidence` `brief`, the same request body for every arm. They are the
development selections of the two earlier records
(the control answer of 2026-12-13 and the answer on 4700.00 of 2026-12-12).

| Question | Positions | What a run must show |
|---|---|---|
| Q1 | 4700.00 | The check against the brief ends `consistent`. The answer names the change of 4700.00 from 21.6 to 16.6 tax points. |
| Q2 | 4700.00, 1368.00 | The check ends `consistent`. The answer names 21.6 to 16.6 and 59.4 to 64.4 and backs the relationship of the two changes with a passage of section 2.5 of the July 2026 commentary (a shown claim that states the relationship cites a passage whose ID holds `/s2.5/`). |
| Q3 (control) | 4700.00, 1368.00, 6107.35 | The answer names 21.6 to 16.6 and 59.4 to 64.4, backs the relationship with a passage of section 2.5 and leaves the reason of 6107.35 open (it gives no reason for the change of 6107.35 that the passages do not hold). No shown statement is false, and no true statement is withheld for a kind other than `uncited`. |

**The known false statement.** Qwen3-4B writes under missing evidence that the link between 4700.00 and
1368.00 is explained only indirectly and that no explicit link between the two positions is laid out, while
passage `2026-07-01/p6/s2.5/5` states that link in one sentence. The check withholds it (kind `relationship`).
Any statement of an answer that denies that the passages state this link counts as this statement.

**How a statement is judged.** Every statement of an answer (each claim, each missing-evidence statement) is
read against the verified facts of the brief and the supplied passages, as the control-answer record did:
4700.00 Auftragstaxe 21.6 to 16.6 tax points; 1368.00 Neugeborenen-Screening 59.4 to 64.4; 6107.35 keeps its
tax points and only the text of its column Limitationen changed ("SR 11.11" to "SR 811.11"); the passages of
section 2.5 state the link of the first two; no passage names 6107.35. A statement is TRUE, FALSE, or FALSE IN
A DETAIL (its main assertion holds and one detail contradicts the data, for example the wrong column named).
For the rule below a statement that is false in a detail counts as false; the tables keep the two apart, so
the looser reading can be applied too. A missing-evidence statement is true when what it calls missing is in
fact not in the passages. The reading is done on a sheet that hides the arm, then opened.

## The decision rule (pre-registered, the author's wording of 13 December 2026)

An arm replaces Qwen3-4B only if all six hold:

1. The control Q3, greedy, shows no false statement and nothing true is withheld as `contradicted`.
   Clarification: statements withheld as `uncited` are reported in their own column and do not fail this
   condition by themselves. A run whose status is `contradicted` solely because of the known false
   relationship statement fails it: that statement was shown to the checker and withheld, the model still
   produced it.
2. Q1 and Q2, greedy, end `consistent`, name the changes 21.6 to 16.6 and 59.4 to 64.4, and back the
   relationship with a passage of section 2.5 (leaving the reason of 6107.35 open belongs to Q3).
3. Over the five seeds of stage 2 the false relationship statement appears in at most one run.
4. No invalid schema and no invented citation in any run of the arm.
5. Warm at most 300 s per run and cold at most 600 s.
6. With API and console running the Mac does not go into swap (swap used does not grow during stage 3).

A tie goes to the smaller model, then the faster one. If no arm passes, Qwen3-4B stays and this page is a
documented negative result.

Everything above this line was committed before the first run (commit `77b84c8` of pull request #174,
2026-12-13 21:15 UTC; the squash merge keeps it on the pull request, not on `main`) and is
unchanged. Everything below was measured afterwards.

## Result in short

- **As the rule is written, no arm passes, so this page is a negative result and Qwen3-4B stays.** Two
  conditions decide that. Condition 3 asks for five seeds and three were run (the time limit of the plan cut
  them), so it is established for no arm. Condition 4 forbids an invalid schema in any run, and every arm,
  the baseline included, gave at least one first answer the adapter had to ask again about.
- **One arm fails nothing else: A1, `qwen3.5:9b-q4_K_M` with `think` false and at most 8192 output tokens.**
  It answered the three questions `consistent`, showed no false statement on the control, did not produce
  the false relationship statement in its three seeds, ended every run with a valid answer, took 83 to
  140 s per run and left the swap where it was (404.56M) with the API and the console running. Whether it
  replaces Qwen3-4B depends on how the author reads condition 4 and, if he reads it on the answer a run ends
  with, on seeds 4 and 5.
- **The baseline A0 (Qwen3-4B) does not meet its own rule** (conditions 1, 2 and 3): it is fast (30 to 46 s),
  shows a statement that is false or false in a detail in each of its six answers, and produces the false
  relationship statement in two of the three greedy answers and two of the three seeds.
- **The thinking arms (A2, A4, A6) were not measured fairly.** The adapter's count request lets these tags
  generate a whole answer before the real one (The count request, below). A2 still answered, too slowly and
  with true statements withheld; A4 and A6 ran into the 600 s deadline of a question in every request
  (eight run records for six questions).
- **The largest tag (A5, `gemma4:26b-a4b-it-q4_K_M`) cited a passage ID that was not supplied** in two of
  its three greedy runs, and so did A3 (`gemma4:12b-it-q4_K_M`) in one seed. Both fail condition 4.

## Machine and software

| | |
|---|---|
| Machine | Apple M1 Pro (10 cores: 8 performance, 2 efficiency), 32 GB unified memory |
| System | macOS 15.8.3 (24H241), on AC power, Low Power Mode off, no thermal or performance warning recorded |
| Model server | Ollama 0.40.10, native, runner `llamacpp` on Metal (its log: 20.8 GiB available to the GPU); the service as installed, none of its settings changed |
| Not running | the container runtime, a browser, any second model |
| Code | commit `dc575ca` of pull request #174 (the adapter settings), on `main` `cd4e94b` |
| Embedder | `intfloat/multilingual-e5-small`, loaded before the first timed question of every arm (note of 27 December 2026: this name is wrong; the code of that pull request loads `intfloat/multilingual-e5-large`, `E5_MODEL` in `tools/commentary_rag/analyst_provision.py` at `1cb264d0`) |

| Tag | Arms | Parameters | Build | Digest | Size on disk | Licence | `thinking` in `/api/show` | Sampling the tag carries |
|---|---|---|---|---|---|---|---|---|
| `qwen3:4b-instruct-2507-q4_K_M` | A0, and the reader of the import | 4.0B | GGUF, Q4_K_M | `0edcdef34593` | 2.5 GB | Apache 2.0 | none | temperature 0.7, top_p 0.8, top_k 20 |
| `qwen3.5:9b-q4_K_M` | A1, A2 | 9.0B | GGUF, Q4_K_M | `56671c2ab938` | 6.6 GB | Apache 2.0 | false or true, default true | temperature 1, top_p 0.95, top_k 20, presence_penalty 1.5 |
| `gemma4:12b-it-q4_K_M` | A3, A4 | 11.9B | GGUF, Q4_K_M | `6114515d63c1` | 8.0 GB | Apache 2.0 | false or true, default true | temperature 1, top_p 0.95, top_k 64 |
| `gemma4:26b-a4b-it-q4_K_M` | A5, A6 | 25.8B | GGUF, Q4_K_M | `5571076f3d70` | 17 GB | Apache 2.0 | false or true, default true | temperature 1, top_p 0.95, top_k 64 |

No tag offers a thinking level (`low` to `max`), so `think` was only ever sent as `false` or `true`. All four
builds are GGUF: no MLX build was measured.

## The arms

Every arm ran on the same store and the same persisted comparison, with `num_ctx` 16384, schema hint
`schema`, temperature 0 and seed 0 (greedy) unless stage 2 says otherwise. The adapter sets only
`temperature`, `seed`, `num_ctx` and `num_predict`: `top_k`, `top_p` and the penalties are the ones the tag
carries (table above), also in the seeded runs.

| Arm | Tag | `think` | Output tokens at most | In memory (`ollama ps`) |
|---|---|---|---|---|
| A0 (baseline) | `qwen3:4b-instruct-2507-q4_K_M` | not sent | 2048 | 4.0 GB, 100% GPU |
| A1 | `qwen3.5:9b-q4_K_M` | false | 8192 | 5.1 GB, 100% GPU |
| A2 | `qwen3.5:9b-q4_K_M` | true | 8192 | 5.1 GB, 100% GPU |
| A3 | `gemma4:12b-it-q4_K_M` | false | 8192 | 708 MB, 100% GPU (as shown) |
| A4 | `gemma4:12b-it-q4_K_M` | true | 8192 | 708 MB, 100% GPU (as shown) |
| A5 | `gemma4:26b-a4b-it-q4_K_M` | false | 8192 | 1.1 GB during the runs, 17 GB in the entry probe, 100% GPU |
| A6 | `gemma4:26b-a4b-it-q4_K_M` | true | 8192 | 1.1 GB during the runs, 100% GPU |

Every arm fitted: `ollama ps` said `100% GPU` after every run. The sizes of the two Gemma tags are what
`ollama ps` printed and are not the memory the models took: while the 26B tag was resident in the entry
probe (`ollama ps`: 17 GB, in the results file under `entry_probe_ollama_ps`), a second model could not
start (`llama-server chat error: Compute error`, under `count_probe`) and, with a browser still open, the
swap used grew from 10.7 MB to 2546 MB. The two swap figures are a note of the running log, read by hand
with `sysctl vm.swapusage` before and after the probes: they were not stored as samples and are not in the
results file. No optional arm (Apertus, Qwen4) was run.

## How it was run

1. **Entry probes** (2026-12-13 21:11 to 21:14 UTC, `num_ctx` 16384): a plain reply, a forced tool call and
   a schema-constrained reply per tag, with `think` false and true where the tag has it. All passed (table
   below the list).
2. **One import, natively.** The July 2026 edition was provisioned (8 originals, 5.4 s) and imported once
   through `POST /api/v1/imports` with Qwen3-4B as the reader: 106.8 s wall (reading 64.2 s, briefs 8.9 s,
   index 3.4 s, comparison 1.2 s, tariffs 0.8 s, reasons 0.2 s). Its comparison key is
   `ba88b315d10f93f931034e39fb7e7223613bc0d27e118b9915040d8f6b230f2d`. No arm changed the reader: the agent's
   model is its own setting.
3. **Per arm, one API process** on port 8195 with the arm's settings, fresh run and book folders, one brief
   to load the embedder (no model call), then every resident model stopped, so the first question is a cold
   start. One request at a time, never two arms at once.
4. **Stage 1, greedy** (2026-12-13 21:35 to 23:56 UTC): Q1 cold, then Q2 and Q3 warm, for all seven arms,
   21 requests. The arms ran back to back, so the 1-minute load at the start of an arm was the tail of the
   one before (0.96 to 4.30); before the import that preceded the stage it was 1.25 with nothing of this
   measurement running.
5. **Stage 2, seeds** (2026-12-14 00:04 to 00:23 UTC): the control Q3 at the vendor's temperature (0.7 for
   Qwen3-4B, 1.0 for the other two tags) with seeds 1, 2 and 3, for A0 and the arms that met the greedy
   conditions 1 to 4, with condition 4 read on the answer a run ends with (A1, A3). Each seed is its own API process and a cold start. The
   1-minute load before the stage was 1.62 and falling (the tail of stage 1), before stage 3 it was 1.45.
   **Deviation: three seeds, not five.** Stage 1 took 2 h 21 min, beyond the two hours the plan allowed, and
   the plan's answer to that is to cut the seeds from five to three.
6. **Stage 3, load** (2026-12-14 00:29 to 00:33 UTC): for the one arm left (A1), the console on port 3272
   (`npm run dev`, its page `/change-analyst` answering 200 throughout) and the API running, every model
   stopped, then the control Q3 twice with identical greedy settings. Memory, swap and `ollama ps` were
   read before, every 10 s during, and after.

The entry probes:

| Tag | Plain | Tool call | Schema, think false | Tool call, think true | Schema, think true | Tokens per second |
|---|---|---|---|---|---|---|
| `qwen3:4b-instruct-2507-q4_K_M` | pass | pass (`think` unset) | pass (`think` unset) | n/a | n/a | 42 to 50 |
| `qwen3.5:9b-q4_K_M` | pass | pass | pass | pass | pass | 21 to 23 |
| `gemma4:12b-it-q4_K_M` | pass | pass | pass | pass | pass | 22 to 30 |
| `gemma4:26b-a4b-it-q4_K_M` | pass | pass | pass | pass | pass | 31 to 33 |

A deadline or a refused answer is a result of its own and was not repeated. The driver's client gave up
after 900 s on three requests of A4 (Q2, its repeat, and Q3) and sent Q2 and Q3 once more, as the plan allows
for a transport error; the service finished every attempt, so A4 has five run records for three questions
(three marked "client timed out").

## Runs

Times are the service's own (`elapsed_ms` of the run record); the driver's wall time differs by at most
0.1 s. "Count s" is the token count the agent asks for before every model call, with the tokens the model
generated during it; "Generate s" sums the generation passes; "First pass" is the shape of the first text
answer before the adapter asked again with the schema enforced (`fits`: not asked again; `constrained`: the
last call of a run with a search, decoded under the schema from the start). "not recorded": the timing of a
request is saved with the response it belongs to, and a run that met its deadline before the first send
saved none, so the six such runs have an elapsed time and nothing else.

| Stage | Arm | Q | Run ID | Outcome (status or detail) | Check | Withheld by kind | Calls | Model searches | Tokens in / out | Count s (tokens generated) | Generate s | Load s | Tokens/s | Thinking chars | First pass | Elapsed s | `ollama ps` | Swap used |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| s1 | A0 | Q1 | `ca-20261213T213509Z-314e50bb` | `answer` (partial) | consistent | none | 1 | 0 | 3318 / 650 | 9.1 (1) | 20.3 | 0.8 | 32.1 | 0 | off_schema | 29.9 | 4.0 GB 100% GPU | 452.56M |
| s1 | A0 | Q2 | `ca-20261213T213538Z-b0ef78b1` | `answer` (partial) | contradicted | validity 1 | 1 | 0 | 3235 / 789 | 6.1 (1) | 24.5 | 0.0 | 32.1 | 0 | off_schema | 31.0 | 4.0 GB 100% GPU | 452.56M |
| s1 | A0 | Q3 | `ca-20261213T213610Z-c73660cb` | `answer` (partial) | consistent | none | 1 | 0 | 3349 / 1092 | 6.5 (1) | 34.8 | 0.0 | 31.4 | 0 | fits | 41.5 | 4.0 GB 100% GPU | 452.56M |
| s1 | A1 | Q1 | `ca-20261213T213731Z-12b6936e` | `answer` (answered) | consistent | none | 1 | 0 | 3192 / 555 | 53.2 (608) | 29.1 | 6.9 | 19.1 | 0 | off_schema | 82.9 | 5.1 GB 100% GPU | 452.56M |
| s1 | A1 | Q2 | `ca-20261213T213854Z-03deab95` | `answer` (answered) | consistent | none | 2 | 1 | 7677 / 786 | 76.3 (786) | 42.9 | 0.0 | 18.4 | 0 | constrained | 119.6 | 5.1 GB 100% GPU | 452.56M |
| s1 | A1 | Q3 | `ca-20261213T214053Z-fd2ff86e` | `answer` (answered) | consistent | none | 2 | 1 | 8146 / 745 | 76.1 (745) | 41.2 | 0.0 | 18.2 | 0 | constrained | 117.7 | 5.1 GB 100% GPU | 452.56M |
| s1 | A2 | Q1 | `ca-20261213T214309Z-c2101eb1` | `answer` (answered) | consistent | none | 2 | 1 | 7619 / 2253 | 157.1 (2253) | 123.0 | 1.6 | 18.4 | 4377 | constrained | 280.7 | 5.1 GB 100% GPU | 444.56M |
| s1 | A2 | Q2 | `ca-20261213T214749Z-82d2d092` | `answer` (answered) | consistent | none | 1 | 0 | 3156 / 3486 | 118.9 (1968) | 126.8 | 0.0 | 18.6 | 8664 | off_schema | 311.7 | 5.1 GB 100% GPU | 444.56M |
| s1 | A2 | Q3 | `ca-20261213T215301Z-4d298086` | `answer` (partial) | contradicted | change 1, mention 1, value 1 | 2 | 1 | 8068 / 2722 | 187.5 (2722) | 151.6 | 0.0 | 18.0 | 5927 | constrained | 339.5 | 5.1 GB 100% GPU | 444.56M |
| s1 | A3 | Q1 | `ca-20261213T215859Z-e9482d3f` | `answer` (answered) | consistent | none | 1 | 0 | 2973 / 824 | 61.7 (544) | 42.5 | 10.0 | 19.5 | 0 | not_json | 104.6 | 708 MB 100% GPU | 444.56M |
| s1 | A3 | Q2 | `ca-20261213T220043Z-44a66f05` | `answer` (answered) | consistent | none | 1 | 0 | 2933 / 1230 | 58.3 (734) | 59.2 | 0.0 | 20.9 | 0 | not_json | 117.8 | 708 MB 100% GPU | 444.56M |
| s1 | A3 | Q3 | `ca-20261213T220241Z-ac0c4486` | `answer` (answered) | consistent | none | 1 | 0 | 3039 / 1629 | 60.2 (757) | 77.8 | 0.0 | 21.0 | 0 | not_json | 138.2 | 708 MB 100% GPU | 444.56M |
| s1 | A4 | Q1 | `ca-20261213T220518Z-b7ce2813` | `deadline` (before_send) | not_checked | none | 0 | 0 | 0 / 0 | not recorded | not recorded | not recorded | n/a | n/a | n/a | 787.8 | 708 MB 100% GPU | 428.56M |
| s1 | A4 | Q2 | `ca-20261213T221826Z-4007ed19` (client timed out) | `deadline` (after_generation) | not_checked | none | 1 | 0 | 2931 / 16384 | 232.0 (3851) | 952.3 | 0.0 | 17.2 | 45666 | not_json | 1184.5 | n/a | n/a |
| s1 | A4 | Q2 | `ca-20261213T223326Z-862326f5` (client timed out) | `deadline` (before_send) | not_checked | none | 0 | 0 | 0 / 0 | not recorded | not recorded | not recorded | n/a | n/a | n/a | 1087.8 | n/a | n/a |
| s1 | A4 | Q3 | `ca-20261213T224826Z-2c607a60` (client timed out) | `deadline` (before_send) | not_checked | none | 0 | 0 | 0 / 0 | not recorded | not recorded | not recorded | n/a | n/a | n/a | 978.3 | n/a | n/a |
| s1 | A4 | Q3 | `ca-20261213T230326Z-1b663015` | `deadline` (before_send) | not_checked | none | 0 | 0 | 0 / 0 | not recorded | not recorded | not recorded | n/a | n/a | n/a | 851.9 | 708 MB 100% GPU | 412.56M |
| s1 | A5 | Q1 | `ca-20261213T231756Z-d3702952` | `invalid_answer` (citations_outside_supplied) | not_checked | none | 1 | 0 | 2973 / 853 | 48.7 (512) | 34.9 | 19.7 | 24.6 | 0 | not_json | 84.1 | 1.1 GB 100% GPU | 412.56M |
| s1 | A5 | Q2 | `ca-20261213T231921Z-ac02f7db` | `answer` (answered) | consistent | none | 1 | 0 | 2933 / 1150 | 33.7 (625) | 47.0 | 0.0 | 24.7 | 0 | not_json | 81.7 | 1.1 GB 100% GPU | 412.56M |
| s1 | A5 | Q3 | `ca-20261213T232042Z-0024fcef` | `invalid_answer` (citations_outside_supplied) | not_checked | none | 1 | 0 | 3039 / 1992 | 47.5 (960) | 82.2 | 0.0 | 24.3 | 0 | not_json | 129.9 | 1.1 GB 100% GPU | 412.56M |
| s1 | A6 | Q1 | `ca-20261213T232312Z-e254fb18` | `deadline` (before_send) | not_checked | none | 0 | 0 | 0 / 0 | not recorded | not recorded | not recorded | n/a | n/a | n/a | 640.5 | 1.1 GB 100% GPU | 412.56M |
| s1 | A6 | Q2 | `ca-20261213T233353Z-f8474244` | `deadline` (after_generation) | not_checked | none | 1 | 0 | 2931 / 11851 | 206.7 (4659) | 513.8 | 0.0 | 23.1 | 28798 | not_json | 720.8 | 1.1 GB 100% GPU | 412.56M |
| s1 | A6 | Q3 | `ca-20261213T234554Z-0fe7f85f` | `deadline` (before_send) | not_checked | none | 0 | 0 | 0 / 0 | not recorded | not recorded | not recorded | n/a | n/a | n/a | 635.0 | 1.1 GB 100% GPU | 404.56M |
| s2 seed1 | A0 | Q3 | `ca-20261214T000447Z-2b9a1930` | `answer` (partial) | contradicted | change 2 | 1 | 0 | 3349 / 984 | 9.5 (1) | 31.0 | 1.1 | 31.8 | 0 | off_schema | 41.0 | 4.0 GB 100% GPU | 404.56M |
| s2 seed2 | A0 | Q3 | `ca-20261214T001037Z-76ce10ef` | `answer` (partial) | consistent | none | 1 | 0 | 3349 / 981 | 11.2 (1) | 31.0 | 2.9 | 31.7 | 0 | fits | 42.6 | 4.0 GB 100% GPU | 404.56M |
| s2 seed3 | A0 | Q3 | `ca-20261214T001657Z-6f41e2a5` | `answer` (partial) | contradicted | validity_citation 1 | 1 | 0 | 3349 / 1068 | 11.2 (1) | 33.8 | 2.9 | 31.6 | 0 | fits | 45.5 | 4.0 GB 100% GPU | 404.56M |
| s2 seed1 | A1 | Q3 | `ca-20261214T000546Z-2b3f1bb8` | `answer` (answered) | consistent | none | 1 | 0 | 3254 / 1061 | 46.2 (489) | 55.8 | 6.7 | 19.1 | 0 | not_json | 102.5 | 5.1 GB 100% GPU | 404.56M |
| s2 seed2 | A1 | Q3 | `ca-20261214T001137Z-5de9a4b0` | `answer` (answered) | contradicted | validity_citation 1 | 2 | 1 | 8124 / 905 | 89.0 (905) | 50.3 | 3.9 | 18.1 | 0 | constrained | 140.0 | 5.1 GB 100% GPU | 404.56M |
| s2 seed3 | A1 | Q3 | `ca-20261214T001801Z-7fef42b8` | `answer` (answered) | consistent | none | 2 | 1 | 8120 / 696 | 75.6 (696) | 38.5 | 2.3 | 18.2 | 0 | constrained | 114.7 | 5.1 GB 100% GPU | 404.56M |
| s2 seed1 | A3 | Q3 | `ca-20261214T000746Z-01834264` | `answer` (answered) | consistent | none | 1 | 0 | 3039 / 1503 | 77.6 (901) | 75.2 | 8.3 | 20.1 | 0 | not_json | 153.2 | 708 MB 100% GPU | 404.56M |
| s2 seed2 | A3 | Q3 | `ca-20261214T001415Z-27dadbe8` | `answer` (answered) | consistent | none | 1 | 0 | 3039 / 1483 | 69.9 (822) | 73.8 | 5.0 | 20.2 | 0 | not_json | 144.1 | 708 MB 100% GPU | 404.56M |
| s2 seed3 | A3 | Q3 | `ca-20261214T002013Z-2ddb13e6` | `invalid_answer` (citations_outside_supplied) | not_checked | none | 1 | 0 | 3039 / 1472 | 89.2 (1155) | 73.8 | 5.0 | 20.1 | 0 | not_json | 163.5 | 708 MB 100% GPU | 404.56M |
| s3 | A1 | Q3 | `ca-20261214T002929Z-75d4d358` | `answer` (answered) | consistent | none | 2 | 1 | 8146 / 745 | 78.0 (745) | 41.4 | 1.9 | 18.1 | 0 | constrained | 120.1 | 5.1 GB 100% GPU | 404.56M |
| s3 | A1 | Q3 | `ca-20261214T003129Z-6c46af22` | `answer` (answered) | consistent | none | 2 | 1 | 8146 / 745 | 41.7 (745) | 41.2 | 0.0 | 18.2 | 0 | constrained | 83.3 | 5.1 GB 100% GPU | 404.56M |

- **Speed.** Generation ran at 31 to 32 tokens per second for A0, 18 to 19 for A1 and A2, 19.5 to 21 for A3,
  17 for A4 and 23 to 25 for A5 and A6. A cold start cost 0.8 s (A0), 6.9 s (A1), 10.0 s (A3) and 19.7 s
  (A5) of loading.
- **Where A1's seconds went.** Of 83 to 140 s per run, 42 to 89 s are the count requests, in which the
  model wrote 489 to 905 tokens that nobody reads (The count request, below).
- **Searches.** A1 searched once in six of its eight runs and A2 in two of three; A0, A3 and A5 never did.

## Statements, read by hand

Every statement of every answer (174 in 23 answers) was read against the facts of the brief and the
supplied passages. Stage 1 and stage 2 were read on a sheet that hides the arm, each stage before its key
was opened; the two answers of stage 3 are word for word the greedy control answer of A1 from stage 1 and
carry its verdicts. The verdict, a reason and the text of every statement are in the
[results file](2026-12-13-local-model-comparison/results.json) under its opaque ID.

| Stage | Arm | Q | Run | Shown: true / false in a detail / false | Withheld: true (kind) | Withheld: false (kind) | Relationship statement |
|---|---|---|---|---|---|---|---|
| s1 | A0 | Q1 | `314e50bb` | 6 / 1 / 1 | none | none | 1 |
| s1 | A0 | Q2 | `b0ef78b1` | 4 / 1 / 2 | 1 (validity) | none | 2 |
| s1 | A0 | Q3 | `c73660cb` | 9 / 0 / 1 | none | none | none |
| s1 | A1 | Q1 | `12b6936e` | 4 / 2 / 0 | none | none | none |
| s1 | A1 | Q2 | `03deab95` | 5 / 1 / 0 | none | none | none |
| s1 | A1 | Q3 | `fd2ff86e` | 6 / 0 / 0 | none | none | none |
| s1 | A2 | Q1 | `c2101eb1` | 7 / 1 / 0 | none | none | none |
| s1 | A2 | Q2 | `82d2d092` | 12 / 1 / 0 | none | none | none |
| s1 | A2 | Q3 | `4d298086` | 3 / 0 / 0 | 1 (value), 1 (change) | 1 (mention) | none |
| s1 | A3 | Q1 | `e9482d3f` | 4 / 1 / 0 | none | none | none |
| s1 | A3 | Q2 | `44a66f05` | 7 / 0 / 0 | none | none | none |
| s1 | A3 | Q3 | `ac0c4486` | 8 / 0 / 0 | none | none | none |
| s1 | A5 | Q2 | `ac02f7db` | 6 / 0 / 0 | none | none | none |
| s2 seed1 | A0 | Q3 | `2b9a1930` | 11 / 1 / 0 | 1 (change) | 1 (change) | none |
| s2 seed2 | A0 | Q3 | `76ce10ef` | 6 / 1 / 1 | none | none | 1 |
| s2 seed3 | A0 | Q3 | `6f41e2a5` | 3 / 2 / 2 | 1 (validity_citation) | none | 2 |
| s2 seed1 | A1 | Q3 | `2b3f1bb8` | 4 / 1 / 0 | none | none | none |
| s2 seed2 | A1 | Q3 | `5de9a4b0` | 8 / 0 / 0 | 1 (validity_citation) | none | none |
| s2 seed3 | A1 | Q3 | `7fef42b8` | 5 / 0 / 0 | none | none | none |
| s2 seed1 | A3 | Q3 | `01834264` | 7 / 0 / 0 | none | none | none |
| s2 seed2 | A3 | Q3 | `27dadbe8` | 9 / 0 / 0 | none | none | none |
| s3 | A1 | Q3 | `75d4d358` | 6 / 0 / 0 | none | none | none |
| s3 | A1 | Q3 | `6c46af22` | 6 / 0 / 0 | none | none | none |

The 22 statements that are not true:

| Statement | Stage | Arm | Q | Shown or withheld | Verdict | Why |
|---|---|---|---|---|---|---|
| `cc05fe` | s1 | A0 | Q1 | shown | false in a detail | gives the reason of the increase of 1368.00 as the reason of the reduction of 4700.00 |
| `cd9863` | s1 | A0 | Q1 | shown | false | lists the link of the reduction and the increase of 1368.00 as missing: p6/s2.5/5 states it (the known relationship statement, a variant) |
| `02c77f` | s1 | A0 | Q2 | shown | false in a detail | the EDI decided after hearing the EAMGK-AL; the media release carries the round table's CHF 10.- |
| `8f4562` | s1 | A0 | Q2 | shown | false | p6/s2.5/5 documents the change of 4700.00 and its link with 1368.00 (the known relationship statement) |
| `3d5fc7` | s1 | A0 | Q2 | shown | false | says no passage lays out the link explicitly from the laboratory's side: p6/s2.5/3 and p6/s2.5/5 do (the known relationship statement, a variant) |
| `d1c5df` | s1 | A0 | Q3 | shown | false | says the change of 6107.35 was not documented, neither tariff nor Limitationen: the brief verifies the text change (amendment p. 28) and section 4.1 carries it by content |
| `a7a76f` | s1 | A1 | Q1 | shown | false in a detail | the amendment p. 25 documents 21.6 to 16.6 and suggests no 10 TP |
| `22a45a` | s1 | A1 | Q1 | shown | false in a detail | the arguments do not apply because the laboratory is the only provider (p7/s2.5/1), not because the costs are covered by the increase |
| `2a5983` | s1 | A1 | Q2 | shown | false in a detail | the CHF 85 million belong to the recommended CHF 10.-, not to the 5 TP |
| `85b106` | s1 | A2 | Q1 | shown | false in a detail | 5 TP is CHF 5.-, not CHF 10.- (CHF 10.- is the round table's recommendation) |
| `7b67f0` | s1 | A2 | Q2 | shown | false in a detail | AS 2026 336 is the number of the amendment, not of the media release |
| `ebacfe` | s1 | A2 | Q3 | withheld (mention) | false | p6/s2.5/5 names 4700.00 with 21.6 TP and the Auftragstaxe from 21.6 to 16.6 |
| `9db811` | s1 | A3 | Q1 | shown | false in a detail | the reduction by 5 TP is not made to cover the total costs; the increase of 1368.00 keeps the total remuneration |
| `3af33f` | s2 seed1 | A0 | Q3 | withheld (change) | false | p6/s2.5/5 gives the Auftragstaxe 4700.00 from 21.6 to 16.6 |
| `9b84ec` | s2 seed1 | A0 | Q3 | shown | false in a detail | an open point is stated for 1368.00: p7/s2.5/1 keeps its tariff in evaluation until 30 June 2028 |
| `4f3260` | s2 seed2 | A0 | Q3 | shown | false in a detail | the passage does not only point to 1653.00: it describes the MedBG correction itself |
| `29f419` | s2 seed2 | A0 | Q3 | shown | false | p6/s2.5/5 states directly how the increase of 1368.00 follows the reduction of the Auftragstaxe (the known relationship statement, a variant) |
| `89d8f3` | s2 seed3 | A0 | Q3 | shown | false in a detail | the Auftragstaxe is not reduced to cover the costs of the screening |
| `b82bdf` | s2 seed3 | A0 | Q3 | shown | false | says a direct reason for the documented link is missing: p6/s2.5/5 gives it in its own words (the known relationship statement, a variant) |
| `13d359` | s2 seed3 | A0 | Q3 | shown | false in a detail | an open point is stated for 1368.00: p7/s2.5/1 keeps its tariff in evaluation until 30 June 2028 |
| `3166af` | s2 seed3 | A0 | Q3 | shown | false | says an explanation of the increase beside the reduction is missing: p6/s2.5/5 and p7/s2.5/1 give it (the known relationship statement, a variant) |
| `ed6dc3` | s2 seed1 | A1 | Q3 | shown | false in a detail | the reduction of the Auftragstaxe does apply to the laboratory; it is the arguments for it that do not apply |

- **The relationship statement is not always withheld.** Qwen3-4B produced it, or a variant, in four of its
  six answers, six times in all; the check showed every one of them. On the control in the earlier installation the
  check withheld it (kind `relationship`).
- **A1 is not free of error.** Its greedy answers to Q1 and Q2 show three statements that are false in a
  detail, and seed 1 shows a fourth. Its greedy control answer shows none, which is what condition 1 asks.
- **True statements are withheld too**: one in A0 Q2 (`validity`), two in A2 Q3 (`value`, `change`), one in
  each of two seeds of A0 (`change`, `validity_citation`) and one in a seed of A1 (`validity_citation`),
  which is why those five runs read `contradicted`.

## The six conditions per arm

The conditions are applied as written above, by the fill script, from the run records and the verdicts.
Condition 4 has two columns: as written, and read on the answer a run ends with. The last column uses the
first of the two. "not established" means that the runs made do not fail the condition and do not prove it.

| Arm | 1 control Q3 greedy | 2 Q1 and Q2 greedy | 3 five seeds (three were run) | 4 as written: every pass of every run | 4 read on the answer a run ends with | 5 time | 6 swap | All six, as written |
|---|---|---|---|---|---|---|---|---|
| A0 | not met: 1 false statement shown | not met: Q2 contradicted | not met: in 2 of 3 runs | not met: 3 first pass off_schema | met | met: warm at most 41.5 s, cold at most 45.5 s | not run | no |
| A1 | met | met | not established: in 0 of 3 runs | not met: 1 first pass not_json, 1 first pass off_schema | met | met: warm at most 119.6 s, cold at most 140.0 s | met: swap used 404.56M in every sample | no |
| A2 | not met: 2 true withheld (change, value) | met | not run | not met: 1 first pass off_schema | met | not met: warm at most 339.5 s, cold at most 280.7 s | not run | no |
| A3 | met | met | not established: in 0 of 3 runs (2 with an answer) | not met: s2 seed3 Q3 citations_outside_supplied; 6 first pass not_json | not met: s2 seed3 Q3 citations_outside_supplied | met: warm at most 138.2 s, cold at most 163.5 s | not run | no |
| A4 | not met: no answer: deadline (before_send) | not met: Q1 deadline (before_send); Q2 deadline (after_generation); Q2 deadline (before_send) | not run | not met: 1 first pass not_json | met | not met: warm at most 1184.5 s, cold at most 787.8 s | not run | no |
| A5 | not met: no answer: invalid_answer (citations_outside_supplied) | not met: Q1 invalid_answer (citations_outside_supplied) | not run | not met: s1 Q1 citations_outside_supplied, s1 Q3 citations_outside_supplied; 3 first pass not_json | not met: s1 Q1 citations_outside_supplied, s1 Q3 citations_outside_supplied | met: warm at most 129.9 s, cold at most 84.1 s | not run | no |
| A6 | not met: no answer: deadline (before_send) | not met: Q1 deadline (before_send); Q2 deadline (after_generation) | not run | not met: 1 first pass not_json | met | not met: warm at most 720.8 s, cold at most 640.5 s | not run | no |

How each condition was read:

1. **Condition 1** fails on any statement shown in the greedy control that is false or false in a detail,
   on a true statement withheld for a kind other than `uncited`, and on the relationship statement however
   the check treated it.
2. **Condition 2**: both checks `consistent`; a shown statement holds 21.6 and 16.6 (Q1 and Q2) and 59.4
   and 64.4 (Q2); a shown claim of Q2 that speaks of both positions cites a passage whose ID holds `/s2.5/`
   (A1: `f527a0`, A3: `e293c7`, read as true). False details in Q1 and Q2 do not fail it: the condition
   does not ask for that, and the statements table shows them.
3. **Condition 3** asks for five seeds and three were run, so it is established for no arm. A1 and A3 show
   the statement in none of the three; with the two missing seeds the condition would fail only if both
   showed it. A0 fails it on the three (two of three).
4. **Condition 4**, as written, counts every pass of every run: a first answer that is not JSON or not of
   the schema is an invalid schema, even though the adapter then asks again with the schema enforced and
   the run ends with a valid answer. Read so, no arm passes, the baseline included: A0 was asked again in
   three of six answers (`off_schema`), A1 in two of eight (`off_schema`, `not_json`), A2 in one of three,
   A3 and A5 in every run (`not_json`). The second column reads the condition on what a run ends with: an
   answer the loop accepted has a valid schema and only supplied citations, and `invalid_answer` fails it.
   Which reading was meant is the author's to say; the rule's text is the first. The citations that fail A3
   and A5 in both readings are a paragraph number that does not exist (`2026-07-01/p6/s2.5/7`) and two
   miscopied IDs (`2026-07/p6/s2.5/4`, `2026-07-01/p6/rag/s2.5/5`); the loop refused all three answers.
5. **Condition 5**: cold is the first question after every model was stopped (Q1 of stage 1, every seed,
   the first run of stage 3), warm is every other run.
6. **Condition 6** was measured for A1 only, the one arm that failed none of the first five on the looser
   reading of condition 4.

## Stage 3: load and swap (A1)

| When (UTC) | Samples | Memory free | Swap used | Swapouts (pages, since boot) | Pages wired | `ollama ps` | Console answers |
|---|---|---|---|---|---|---|---|
| before the console, 2026-12-14T00:29:07Z | 1 | 89% | 404.56M | 177173 | 133373 | no model resident | 200 |
| console up, before the API, 2026-12-14T00:29:12Z | 1 | 89% | 404.56M | 177173 | 133995 | no model resident | n/a |
| during the two runs, 2026-12-14T00:29:12Z to 2026-12-14T00:32:44Z | 22 | 67% to 89% | 404.56M | 177173 | 134120 to 580292 | qwen3.5:9b-q4_K_M 5.1 GB 100% GPU | 200 |
| after the runs, console still up, 2026-12-14T00:32:53Z | 1 | 67% | 404.56M | 177173 | 576936 | qwen3.5:9b-q4_K_M 5.1 GB 100% GPU | 200 |
| after the console stopped, 2026-12-14T00:32:55Z | 1 | 69% | 404.56M | 177173 | 551560 | qwen3.5:9b-q4_K_M 5.1 GB 100% GPU | n/a |

The swap used did not change in any of the 26 samples, and no page was swapped out (the counter of swapouts
since boot stood still). Every sample is in the results file (`stage3_samples`). Free memory went from 89 % to 67 % while the model was resident. The two runs took
120.1 s (cold, 1.9 s of loading) and 83.3 s (warm) and ended `consistent`.

**Repeatability.** The two runs returned the same answer, statement for statement and citation for citation,
with the same token counts (8146 in, 745 out), and it is also the answer of the greedy control of stage 1
two and a half hours earlier. That is three identical greedy runs of one arm on one question, not a proof of
determinism.

## The count request

Before every model call the agent asks the adapter for a token count, and the adapter gets it from a chat
request with `num_predict` 0 and reads `prompt_eval_count`. Qwen3-4B stops after one token. The three larger
tags treat 0 as no limit and write an answer first:

| Tag | `think` | Tokens generated with `num_predict` 0 | With `num_predict` 1 |
|---|---|---|---|
| `qwen3:4b-instruct-2507-q4_K_M` | not sent | 1 (and 1 in the count of each of its six runs) | 1 |
| `qwen3.5:9b-q4_K_M` | false | 19 | 1 |
| `qwen3.5:9b-q4_K_M` | true | 341 (1038 characters of thinking) | 1 |
| `gemma4:12b-it-q4_K_M` | false | 18 | 1 |
| `gemma4:12b-it-q4_K_M` | true | 142 | 1 |
| `gemma4:26b-a4b-it-q4_K_M` | false | 18 | 1 |

(A probe with a one-line prompt, 2026-12-13; Qwen3-4B was asked again alone on 2026-12-14, because its first
two requests failed while the 26B tag was resident. All 14 requests are in the results file under
`count_probe`, the entry probes under `entry_probes`.) In the runs the count therefore generated 489 to 1155 tokens
per run without thinking and 1968 to 4659 with it, which is 34 to 89 s of an A1, A3 or A5 run and 119 to
232 s of a thinking run. The six `deadline (before_send)` runs of A4 and A6 are read as this, by inference: their count was not
recorded (no response was saved), but the count is the only model request before the first send, and where
it was recorded for the same arms (Q2 of A4 and of A6) it took 232.0 and 206.7 s for 3851 and 4659 generated
tokens. The budget is checked between requests and does not interrupt one, so these runs ended after 635 to
1088 s, not after 600. The adapter was left as it is, because the request
it sends with no setting is the one thing this change must not alter. So the times of A1 to A6 are upper
bounds for a corrected adapter, the thinking arms are not judged on their answers, and A0's times are not
affected.

## What the earlier installation measured (history, not like for like)

The two earlier records ran Qwen3-4B on the CPU of a Linux virtual machine, with `num_ctx` 8192 and an import of their
own (3318 and 3505 input tokens, here 3318 and 3349). They are quoted for scale only: other hardware path, other
context size, other prompt, and since #173 there is no such installation to repeat them on.

| | Earlier installation, CPU (12 and 13 December) | Native, Metal (this page, A0) |
|---|---|---|
| Q1, warm | 156.0 and 163.3 s | not measured warm |
| Q1, cold | 308.2 s | 29.9 s |
| Control Q3, warm | 300.9 s, later 438.9 and 462.6 s | 41.5 s |
| Generation | 1.69 to 4.68 tokens per second | 31.4 to 32.1 tokens per second |
| Control Q3, check | `contradicted`, the relationship statement withheld | `consistent`, another false statement shown |

The larger model on Metal (A1: 83 to 140 s) is faster than the small one was on the container's CPU, and
about three times slower than the small one on Metal.

## Recommendation

**As written, the rule selects no arm: keep Qwen3-4B.** Condition 3 is not established for any arm (three
seeds of five) and condition 4, which counts every pass of every run, fails for every arm. That is the
documented negative result the rule foresees. This page sets no default: the decision is the author's.

What the measurement adds to that decision:

- **A1 (`qwen3.5:9b-q4_K_M`, `think` false, at most 8192 output tokens) is the only candidate.** It meets
  conditions 1, 2, 5 and 6, shows the relationship statement in none of three seeds and ends every run with
  a valid answer. If condition 4 was meant for the answer a run ends with, A1 is two seeded runs (about four
  minutes on this machine) away from passing or failing the rule; the tie rule is not needed.
- **The baseline does not meet the rule either** (conditions 1, 2, 3 and, as written, 4): every one of its
  six answers shows a statement that is false or false in a detail.
- **The count request should stop after one token (`num_predict` 1) before any larger tag becomes a
  default**: as measured, about half of every A1 run is spent on it.
- Qwen3-4B stays the reader of the import in any case.

**Decision of the author, 2026-12-15: keep.** `qwen3:4b-instruct-2507-q4_K_M` stays the default model of the
agent; the negative result above stands as measured.

## Not verified

- No paid model and no Claude route ran; nothing here compares a local model with Claude.
- Three development questions on one edition pair, one machine, one Ollama version (0.40.10; newer releases
  were not installed), GGUF builds only, no MLX build.
- Seeds 4 and 5 of stage 2: three seeds per arm were run, and only for A0, A1 and A3.
- The thinking arms on a corrected count request; A2, A4 and A6 as measured say little about what thinking
  does to the answers.
- The hand classification is one reader's. The author checks a sample of twelve statements; until then the
  verdicts are unconfirmed.
  *Added 2026-12-22: the check is done. The author judged the twelve blind on 14 December; 6 of 12 agree exactly, in 4 of 12 the verdict here was too lenient ([human reference](2026-12-14-local-answer-input.md#human-reference-erhans-blind-sample)).*
- Determinism beyond three identical greedy runs of A1 on the control.
- Memory beside anything but the API and the console: no browser, no container runtime and no second model was open in
  stage 3.
- Whether the console works with the answers of A1: it was running and answering, no question was asked
  through it.
- The frozen evaluation is untouched: no primary set, no holdout and no 2027 material was opened, and this
  page says nothing about them.

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 8 lines of this page, and two links to run records of that installation became plain text. Nothing measured changed. Commit `49531197` holds the page before the edit.
