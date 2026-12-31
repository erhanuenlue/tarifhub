# Change Analyst source check: calibration of three judges on the development set

Record of 2026-12-14 for #176. **A development measurement, not an evaluation result.** It chose the thresholds and
the default judges of the source check (`tools/commentary_rag/claim_verifier.py`) on labelled statements of earlier
local runs. Nothing frozen was touched: no Z4 set, no holdout, no 2027 material, no path of the freeze line, no
check of `product_evidence.py` and nothing of `evidence_agent.py`. The results file beside this page,
[`2026-12-14-claim-verifier-calibration/results.json`](2026-12-14-claim-verifier-calibration/results.json), holds
statement IDs, labels and every judge's verdict and probability, and no passage text.

**The question.** `product_evidence.verify` checks an answer against the brief in code. It cannot read prose: the six
statements of the local Qwen3-4B runs that deny the link between 4700.00 and 1368.00, which passage
`2026-07-01/p6/s2.5/5` states, all pass it (`consistent`, reproduced on 2026-12-14 with the positions `[4700.00]`,
`[4700.00, 1368.00]` and the three-position control). Can typed decision models, reading each statement against the
verbatim passages, catch those six without withholding the true statements of the greedy Qwen3.5-9B control?

## What the check does

After the code checks, every statement they left standing goes to each configured judge in parallel: a claim with its
cited passages taken together (an uncited claim with every supplied passage), a missing-evidence entry with each
supplied passage. Each reading is a probability over supports, contradicts and says nothing.

- A statement any judge reads as contradicted at or above its threshold is withheld like the code checks' own, with
  the passage and the probability (`source_contradicts`; for a missing-evidence entry a passage that states what the
  entry calls missing, `gap_stated_by_source`).
- Strict policy (the default): a statement is confirmed only when every judge supports it. Lenient: at least one
  supports and none contradicts. Everything else is listed as "Nicht durch die Quelle bestätigt" and is not shown as
  established.
- A judge that fails, refuses, answers another model or answers after its timeout confirms nothing.

| Judge | Model | Route | Request |
|---|---|---|---|
| luna | `gpt-6-luna` | OpenAI Decisions, `POST /v1/decisions` | one per distinct passage group, one typed question per statement |
| jev | `jev-1.14.0` | TypeSafe System One, `POST /v1/systemone` | the same questions, through the imported Z4 classes |
| astra | `gpt-6.3-astra`, effort `low` | OpenAI Chat Completions, strict JSON schema | one per answer, one verdict per statement |

The instructions are English and phrased positively; their hash (wording and the chat schema together) is
`700830abfd0e636020078b66ade3fd39147e9a3dccbf50541c895fb8bf699ce9`, recorded with every run. The transport is plain
`httpx`, already a dependency; no package and no lock changed.

## Data and rule

- **Statements.** The labelled statements of PR #174 (local model comparison, 13 and 14 December): 34 runs, 23 with
  an answer, 174 statements, of them 152 true (T), 13 false in a detail (D) and 9 false (F). The six relationship
  denials are among the F. The control is the three greedy Qwen3.5-9B runs `fd2ff86e`, `75d4d358` and `6c46af22`,
  six true statements each. The labels are one reader's, written in the session of #174; Erhan's check of a sample
  of twelve is pending. The passage texts come from the local run records and stay local.
  *Added 2026-12-22: the check is done. Erhan judged the twelve blind on 14 December; 6 of 12 agree exactly, in 4 of 12 the label was too lenient ([human reference](2026-12-14-local-answer-input.md#human-reference-erhans-blind-sample)).*
- **Halves.** The 23 runs are split by `sha256(run_id)`: 12 in the first half, 11 in the second. Thresholds and the
  default set are chosen on the first half; both halves are reported.
- **Counted.** Only statements the code checks showed (166 of 174: 146 T, 13 D, 7 F). An error is a D or F statement
  confirmed, or a T statement withheld. A T statement left unconfirmed is not an error but a cost: the user sees it
  apart from the answer.
- **Rule** (written into `claim_calibration.py` before the full collection): per judge alone, the threshold of
  0.5 to 0.9 with the fewest errors on the first half, then most T confirmed, then nearest 0.7; then over every
  non-empty set of judges under the strict policy, the fewest errors, then most T confirmed, then fewer judges, then
  the lower p95 latency.

## Result

The rule chose the thresholds luna 0.9, jev 0.7, astra 0.9 and the **default set luna and astra, strict**. It is in
`claim_verifier.json`.

Strict policy, shown statements, both halves together (first half + second half in the error column):

| Set | Errors | T confirmed | T unconfirmed | T withheld | D confirmed | F confirmed | Six denials |
|---|---|---|---|---|---|---|---|
| luna | 9 (3 + 6) | 77 | 68 | 1 | 5 | 3 | 3 confirmed |
| jev | 7 (2 + 5) | 103 | 40 | 3 | 4 | 0 | all withheld |
| astra | 3 (2 + 1) | 118 | 27 | 1 | 2 | 0 | all withheld |
| luna + jev | 7 (2 + 5) | 69 | 74 | 3 | 4 | 0 | all withheld |
| **luna + astra** | **2 (1 + 1)** | **75** | **70** | **1** | **1** | **0** | **all withheld** |
| jev + astra | 4 (2 + 2) | 101 | 42 | 3 | 1 | 0 | all withheld |
| luna + jev + astra | 4 (2 + 2) | 69 | 74 | 3 | 1 | 0 | all withheld |

The lenient policy beside it, for the same sets with more than one judge:

| Set | Errors | T confirmed | D confirmed |
|---|---|---|---|
| luna + jev | 8 (3 + 5) | 111 | 5 |
| luna + astra | 6 (3 + 3) | 120 | 5 |
| jev + astra | 7 (3 + 4) | 120 | 4 |
| luna + jev + astra | 8 (4 + 4) | 122 | 5 |

- **The six denials of PR #174.** All six are missing-evidence entries. luna and astra withhold all six (two in the
  first half, four in the second) as `gap_stated_by_source`: astra reads five as stated by passage
  `2026-07-01/p6/s2.5/5` and one by `p6/s2.5/3` (0.99 to 1.0). luna alone confirms three of them; every other set
  withholds all six.
- **The control.** No set withholds a true control statement. Under luna and astra strict, 6 of the 18 are confirmed
  and 12 are listed as not confirmed; under astra or jev alone, and under the lenient policy, 12 are confirmed.
- **Figures.** Five D statements err in a tax-point figure or a number (`a7a76f`, `85b106`, `2a5983`, `7b67f0`,
  `02c77f`, my reading of the notes; none errs in a date). luna and astra strict confirm none of them; astra alone
  confirms `7b67f0`, luna alone `02c77f` and `a7a76f`. The instructions leave figures to the code checks, so this is
  not a figure check.

**Latency** (wall time on this machine from Switzerland, per answer the slowest judge of the set; nearest-rank):

| Judge alone | p50 first / second | p95 first / second |
|---|---|---|
| luna | 0.28 / 0.31 s | 0.53 / 2.34 s |
| jev | 0.20 / 0.21 s | 0.29 / 0.28 s |
| astra | 3.85 / 5.22 s | 6.14 / 7.09 s |

For answers of at most 8 statements luna and astra add 5.59 s (first half) and 6.13 s (second half) at p95. **The
target of at most 3 s is missed by every set with astra**; luna, jev and luna with jev meet it (2.34 s at most).

**Tokens and cost**, calculated from the reported usage and the prices in `claim_verifier.json` (standard tier, no
cache discount; not an invoice). All 23 answers: luna 120 requests, 130,733 input tokens, USD 0.0131; jev 120
requests, 139,383 input tokens, USD 0.0059; astra 23 requests, 54,701 input and 6,734 output tokens, USD 0.7070.
Per answer luna and astra cost about USD 0.03, nearly all of it astra.

## Decision left to Erhan

The rule's choice has the fewest errors but adds about 6 s and lists many true statements as not confirmed (70 of
146). Two alternatives, measured on the same statements:

- **astra alone**: errors 3 instead of 2, 118 instead of 75 true statements confirmed, the same latency.
- **luna and jev** (strict): within the 3 s target and under USD 0.001 per answer, but errors 7 and 69 true
  statements confirmed.
- **luna and astra lenient**: errors 6, 120 true statements confirmed.

The default stays the rule's choice until Erhan decides; `TARIFHUB_ANALYST_VERIFIER` selects any other set without a
code change. The strict policy was not loosened.

*Added on 26 December 2026:* the sets are at most 7 errors in 166 statements apart, against the labels of one reader who is not Erhan, and differences this small between judge models are not
interpreted since he judged 32 statements a second time and 9 verdicts fell differently ([40 sentences, in German](2026-12-26-forty-sentences/README.md)): the rule, fixed before the measurement, chose luna and astra, and the margin does not show that
they judge better.

## Wording

The results were looked at before deciding on a revision: one probe answer (`314e50bb`, all three judges) before the
full collection, then the full report. The wording was not revised. The two remaining errors are not a matter of
wording: `cc05fe` (D) gives the reason of the increase of 1368.00 as the reason of the reduction of 4700.00 and all
three judges support it (0.96 to 0.99); `85ea61` (T) is the subject of the next section. Six of the 70 unconfirmed
true claims were read in full against their cited passages:

- two rest on passages that lack part of the claim (the step of 1368.00 to 64.4 TP; the position 6107.35). Not
  confirming those is what the check is for;
- three state only the date of entry into force, which their cited passages do state. The instructions leave
  figures and dates to the code checks ("exact figures and dates are checked by other means"), which already check
  an effective date against the brief, and the judges read these claims as saying nothing;
- one generalises the reach of the reduction to every laboratory.

Dropping the scope sentence might confirm such date claims, but it would ask the judges to read figures and dates,
which TypeSafe names among jev's weak spots and which the code checks decide. It was not tried: it was chosen after
seeing these cases, and the result could only be measured on the same statements.

## Findings

- **One true statement withheld.** `85ea61` is a missing-evidence entry whose text says the evidence for the change of
  4700.00 is documented. The reader labelled its content true; read as an entry of missing evidence, it says the
  passage leaves out what the passage states, and all three judges withhold it (`gap_stated_by_source`, 0.93 to
  0.99). The label and the check disagree on what an entry in that list asserts; the label was not changed.
- **jev contradicts true missing-evidence entries.** `b8da0c` and `ca17c4` (the date of entry into force) are read as
  stated by the passage at 0.93; luna and astra read them as saying nothing. TypeSafe lists negation and dates among
  the model's weak spots.
- **luna is the cautious reader.** It leaves 68 true statements unconfirmed and confirms three of the six denials:
  alone it is not usable, beside astra it removes one D confirmation and costs 43 true confirmations.
- **The 9 of 171 `uncited` interaction.** In the seven recorded Claude answers of 2 December
  (record of 2026-12-13), today's code check withholds nine true
  statements as `uncited` (`1d997522` claims 2; `e8c8d6cb` claims 0 to 3; `0afa5498` claims 2 and 3; `f9db4e4d`
  claims 2 and 3). They are withheld before the source check, which skips them, so on the Claude route they stay
  withheld whatever a judge would say. Measured anyway against every supplied passage of their run (USD 0.11): no judge
  contradicts any of them; luna and astra strict would confirm one (`e8c8d6cb` claims 1), lenient three (`e8c8d6cb`
  claims 0, 1 and 3); the other six no judge supports. So passing uncited statements on to the source check would show
  at most one of the nine as confirmed under the default. Reported, not changed (#135 decided the rule).

## Spend

OpenAI USD 0.8297 (cap USD 5), TypeSafe USD 0.0064 (cap USD 1.5), counted in a local ledger before each call and
including the probe and the nine uncited statements. No Anthropic or Gemini call, no model download, no container.

## What the numbers cannot show

- One reader's labels, unchecked by a second reader; one question (4700.00 and its neighbours) in one comparison
  (January to July 2026) on one edition of the commentary.
- Small n: 23 answers, 146 true and 20 false statements shown, six relationship denials. Read "all six" as these six.
- Halves of 12 and 11 runs of the same arms, not independent samples; the thresholds were chosen on half of the data
  that also shows the result.
- The judges are of other families (OpenAI, TypeSafe) than the generators measured (Qwen), and no answer of Claude was
  judged except the nine uncited statements; how they read Claude's prose is not measured.
- One call per statement and judge: whether a judge gives the same verdict twice was not measured.
- Latency is wall time measured here, from one network on one afternoon, not the vendor's reported figure; astra at
  effort `low` only.

## Review

One independent read-only Codex review (AGENTS.md, Review) of the ticket diff `cd4e94b..8cc0d65` (19 files) against
the acceptance criteria of #176 and the invariant: Codex CLI 0.177.1, model `gpt-6.3-astra`, reasoning effort
`ultra`, sandbox read-only (as the CLI reported them). It reported seven findings, each with an offline reproduction;
all seven were corrected in one round, each with a test that failed before the correction:

1. An answer whose every statement the code checks withheld raised an error with judges configured; now the judges are
   not asked and the source check is `not_checked` ("no statement left after the code checks").
2. A judge that finished after its own timeout while an earlier judge was awaited still counted; now its finishing
   time is compared with its own deadline.
3. A missing-evidence entry lost a contradiction by one passage when another passage had no reading; now the
   contradiction stands.
4. A claim two cited passages contradict together named them in one string the console could not open; now
   `passage_ids` names each and the console opens each.
5. An explicit judge list of which no judge has its key ran and failed; now the check is off ("no judge key set").
6. A replayed answer whose record holds judge verdicts showed "Nur Code-Prüfungen" above those verdicts; now its line
   says the verdicts are the recorded ones and were not run again.
7. The cost of astra on this page read USD 0.7071; the results file and the tokens give USD 0.706968 (corrected
   to 0.7070).

The results file recomputed with the corrected code is byte-identical: no call of the collection failed, so
correction 3 changes no reading here.

One targeted recheck of the corrections only (`8cc0d65..7233cd9`, same CLI, model and effort) found corrections 1
and 3 to 7 fixed. For correction 2 it reports one P2 with an offline reproduction: a judge that answers after its
timeout is no longer counted, but its run is replaced by a failed one, so the record loses that call's cost and
latency (two stub judges: total cost 0.03 instead of 0.0301, the late judge 0 calls). The verdict is right; the
recorded cost of a late call is too low. AGENTS.md allows no further round: the item is on Erhan's list in PR #177.

*Added on 26 December 2026, from that pull request:* both runs used `gpt-6.3-astra` at effort `ultra`, read-only, with Codex CLI 0.177.1. The text lists this P2 as open, for Erhan to sort. It records no decision on it.

*Fixed on 31 December 2026. If the late reply has arrived, the record now keeps its cost, latency and call count. All those calls count as failed and their readings remain timeouts. A call that never returned still has no known cost. The recorded measurement is unchanged.*

## Reproduce

The report recomputes offline from the raw readings; collecting them needs the keys and the local run records of
PR #174, which are not in git.

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra dev --extra trace python tools/commentary_rag/claim_calibration.py report \
  --results <results.json of PR #174> --runs <local run records> --raw .scratch/claim-verifier/raw \
  --write docs/evidence/2026-12-14-claim-verifier-calibration/results.json
```

Added on 27 December 2026: words naming the tooling of an installation removed on 13 December 2026 were replaced in 1 line of this page, and one link to a run record of that installation became plain text. Nothing measured changed. Commit `49531197` holds the page before the edit.
