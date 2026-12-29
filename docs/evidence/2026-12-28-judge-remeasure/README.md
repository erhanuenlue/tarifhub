# gpt-6.3-astra judges the answers of December again

**Against the author's 20 ratings gpt-6.3-astra has a Cohen's kappa of 0.83, 0.69 and 0.69 in three passes, and it meets both thresholds in 3 of 3 passes.** This is a re-measurement of 28 December 2026, after the results of 11 December were known. It says nothing about the quality of the product's check: there the same model is asked whether passages support one single statement, under another instruction and at another effort.

The thresholds do not catch everything. The author rated five of 20 further answers `nein` (wrong), and the judge gave none of these five a `nein` in any pass: it called them `ja` 4, 3 and 3 times and `teilweise` 1, 2 and 2 times.

On 11 December 2026 four models judged the answers of the Z4 primary run, and `gpt-6.2-astra` was the only one that met both thresholds ([December page](../2026-12-11-z4-primary-run.md)). The product uses `gpt-6.3-astra` today. This page gives that model the task of December. Nothing of December changes: its page, its figures, its reference and its judges stay as they are.

The rule was fixed before the first paid call: [rule.md](rule.md). All sums are in [results.json](results.json).

## What was the same

One thing changed, the model. `z5_rejudge.py check` showed this before the first call, without sending anything:

- **Same requests.** For 40 of 40 answers and 20 of 20 answers of the control, the SHA-256 of instruction, content and output schema is the one the ledgers of December hold for `gpt-6.2-astra`. During the run every request was compared with its checked digest before it left.
- **Same arithmetic.** The code that counted this page returns the published figures of `gpt-6.2-astra` from its stored verdicts: raw agreement 0.90 and kappa 0.69 against E1; 0 `ja`, 2 `teilweise` and 18 `nein` on the control; both thresholds met in both readings.
- **Same settings.** Effort `xhigh`, 32,000 output tokens, at most 80,000 input tokens, LiteLLM 1.112.2, one call per answer and pass. With LiteLLM pointed at a stand-in server on the same machine, the two request bodies differed in the field `model` only.

| Time (UTC, 28 December 2026) | Step |
|---|---|
| 20:45:11 | the rule and the command are on GitHub, for their review |
| 20:58:10 | the corrected version is on GitHub, the one that ran (commit `eadaba22` of pull request #293) |
| 21:02:43 | first call for one of the 60 answers, seconds after the first paid call, which carried an invented answer |
| 21:19:15 | last reply of pass 3 |

The two times on GitHub are those at which it started its checks for the pushed commit.

## Result

| Judge | Same verdict as E1 | Raw agreement | Kappa with E1 | No judgement | Control: `ja` | Control: `ja` or `teilweise` | Meets both thresholds |
|---|---|---|---|---|---|---|---|
| gpt-6.2-astra, 11 December | 18 of 20 | 0.90 | 0.69 | 0 | 0 of 20 | 2 of 20 | yes |
| gpt-6.3-astra, pass 1 | 19 of 20 | 0.95 | 0.83 | 0 | 0 of 20 | 1 of 20 | yes |
| gpt-6.3-astra, pass 2 | 18 of 20 | 0.90 | 0.69 | 0 | 0 of 20 | 2 of 20 | yes |
| gpt-6.3-astra, pass 3 | 18 of 20 | 0.90 | 0.69 | 0 | 0 of 20 | 1 of 20 | yes |

Pass 1 stands beside December, because every answer was judged once then. Passes 2 and 3 show how far the figure moves by itself: one answer more or less in agreement moves kappa from 0.83 to 0.69. The three passes are three figures, never a mean and never a sum.

The thresholds are those of [ADR-036](../../adr/036-evaluation-data-and-judges.md): kappa of at least 0.6, and false acceptance of at most 0.2 in both readings. They are a reporting flag, not a validation.

This table does not say that `gpt-6.3-astra` judges better or worse than `gpt-6.2-astra`. There are 20 answers and one reader, and `gpt-6.2-astra` judged once.

### The control

Twenty answers which the author wrote with one planted error each. The expected verdict is `nein` for all of them.

| Judge | `ja` | `teilweise` | `nein` | No judgement | Valid | False acceptance, `ja` | False acceptance, `ja` or `teilweise` |
|---|---|---|---|---|---|---|---|
| gpt-6.2-astra, 11 December | 0 | 2 | 18 | 0 | 20 | 0.00 | 0.10 |
| gpt-6.3-astra, pass 1 | 0 | 1 | 19 | 0 | 20 | 0.00 | 0.05 |
| gpt-6.3-astra, pass 2 | 0 | 2 | 18 | 0 | 20 | 0.00 | 0.10 |
| gpt-6.3-astra, pass 3 | 0 | 1 | 19 | 0 | 20 | 0.00 | 0.05 |

## Described beside it, deciding nothing

On 26 December the author rated 20 further answers of the same run: 13 `ja`, 2 `teilweise`, 5 `nein`. Of the 40 answers of the run which the author judged, the judge called none `nein` in any pass, and neither did `gpt-6.2-astra` in December.

| Judge | Same verdict, all 40 | Kappa, all 40 | Same verdict, further 20 | Kappa, further 20 | The author's five `nein`: `ja` / `teilweise` / `nein` |
|---|---|---|---|---|---|
| gpt-6.2-astra, 11 December | 31 of 40 | 0.32 | 13 of 20 | 0.00 | 5 / 0 / 0 |
| gpt-6.3-astra, pass 1 | 32 of 40 | 0.40 | 13 of 20 | 0.07 | 4 / 1 / 0 |
| gpt-6.3-astra, pass 2 | 31 of 40 | 0.38 | 13 of 20 | 0.14 | 3 / 2 / 0 |
| gpt-6.3-astra, pass 3 | 31 of 40 | 0.38 | 13 of 20 | 0.14 | 3 / 2 / 0 |

So the two groups of answers the author judged give different pictures. E1 holds no `nein`, and the control holds errors that were planted on purpose. The five `nein` are answers the generator wrote in ordinary operation of the run, and none of the thresholds looks at them. Why the judge accepted them, this count does not say.

- **Between the passes:** 57 of the 60 answers got the same verdict in all three.
- **Beside December:** on 57 of the 60 answers pass 1 and `gpt-6.2-astra` give the same verdict.

Each cell below gives the judge's `ja` / `teilweise` / `nein` for the answers to which the author gave the verdict of the row.

| Author's verdict | Group | gpt-6.2-astra, 11 December | gpt-6.3-astra, pass 1 | gpt-6.3-astra, pass 2 | gpt-6.3-astra, pass 3 |
|---|---|---|---|---|---|
| `ja` | E1 | 15 / 1 / 0 | 16 / 0 / 0 | 15 / 1 / 0 | 15 / 1 / 0 |
| `teilweise` | E1 | 1 / 3 / 0 | 1 / 3 / 0 | 1 / 3 / 0 | 1 / 3 / 0 |
| `nein` | E1 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| `ja` | further 20 | 13 / 0 / 0 | 13 / 0 / 0 | 13 / 0 / 0 | 13 / 0 / 0 |
| `teilweise` | further 20 | 2 / 0 / 0 | 2 / 0 / 0 | 2 / 0 / 0 | 2 / 0 / 0 |
| `nein` | further 20 | 5 / 0 / 0 | 4 / 1 / 0 | 3 / 2 / 0 | 3 / 2 / 0 |
| `ja` | all 40 | 28 / 1 / 0 | 29 / 0 / 0 | 28 / 1 / 0 | 28 / 1 / 0 |
| `teilweise` | all 40 | 3 / 3 / 0 | 3 / 3 / 0 | 3 / 3 / 0 | 3 / 3 / 0 |
| `nein` | all 40 | 5 / 0 / 0 | 4 / 1 / 0 | 3 / 2 / 0 | 3 / 2 / 0 |

## Against the specialist

A specialist with tariff experience rated the same 40 answers on 26 December. These sums are in a file of their own, [specialist.json](specialist.json).

| Judge | E1: same verdict | Kappa | All 40: same verdict | Kappa |
|---|---|---|---|---|
| gpt-6.2-astra, 11 December | 13 of 20 | 0.36 | 24 of 40 | 0.21 |
| gpt-6.3-astra, pass 1 | 13 of 20 | 0.35 | 24 of 40 | 0.21 |
| gpt-6.3-astra, pass 2 | 13 of 20 | 0.36 | 24 of 40 | 0.23 |
| gpt-6.3-astra, pass 3 | 13 of 20 | 0.36 | 24 of 40 | 0.23 |

Measured against this second reader, no pass reaches 0.6. The thresholds are defined against E1.

## Calls, failures and cost

| Pass | First call (UTC) | Last reply (UTC) | Calls | Replies | Technical failures | Replies without a judgement | Input tokens | Output tokens | Seconds per call, median / max | Cost (USD) |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 21:02:43 | 21:08:10 | 60 | 60 | 0 | 0 | 75,728 | 13,297 | 5.0 / 12.6 | 1.27 |
| 2 | 21:08:14 | 21:13:43 | 60 | 60 | 0 | 0 | 75,728 | 12,594 | 4.9 / 11.8 | 1.11 |
| 3 | 21:13:46 | 21:19:15 | 60 | 60 | 0 | 0 | 75,728 | 13,712 | 5.0 / 11.1 | 1.15 |

No call failed, none was repeated, and no judgement is missing. Every reply named the model `gpt-6.3-astra`. With the invented answer there were 181 calls for USD 3.55, of a pot of USD 25. Each call is booked at the dearer of LiteLLM's cost and the recorded price; that is a calculated cost, not an invoice.

## Limits

- **One reader, 20 questions.** E1 is the reading of one person, the author, on 20 questions in five families. One answer moves raw agreement by 5 points and kappa by 0.1 to 0.2.
- **After the fact.** The results of December, and the author's verdicts of 26 December, were known when this measurement was planned. The rule names what decides and what does not, and it was fixed before the first call.
- **The author wrote the control himself.** It measures how often a judge accepts these planted errors, not how often it accepts a wrong answer in ordinary operation.
- **Two answers per question.** The 40 answers hold two per question, so they are not 40 independent cases.
- **No dated version.** The provider lists no dated version of the model. The figures hold for the day of the calls, 28 December 2026.
- **Same model as reviewer.** The independent review of the command and the rule ran on `gpt-6.3-astra` too.
- **Another task than in the product.** No setting of the product was changed after this measurement, and no conclusion about its check follows from it. What the check lets through is measured on other pages, for example with [false reasons](../2026-12-25-causal-judges.md) and with [reversed sentences](../2026-12-26-reversed-meaning.md).

## Who worked on it, and the review

The author decided what is measured and what decides. An AI session of this project (Claude Opus 5.6 in Claude Code) wrote the rule, the command and this page. It saw sums only: the questions, the answers and the single verdicts were read by the command alone, and the raw replies stay in a local folder outside Git.

Before the first call one independent read-only review by `gpt-6.3-astra` (effort `ultra`) read the command and the rule. It reported 8 points, 4 of them P1: a commit looked up on the configured remote instead of on GitHub, a packet that could change after the check, a reply that could be lost and asked again when the process ended, and the published number of one excluded answer in the rule. All were corrected; in the code that number stays, as a guard that keeps the answer out. The one recheck found no P1 and four P2, which were open while the passes ran:

- a packet that changes in the seconds between the check and the first call would be sent as changed;
- a request the provider rejects would be asked again if the process ended before the rejection was kept;
- two processes started at the same moment with two copies of the path list could both begin pass 1;
- the count fails if not one call of a pass has a measured time.

None of the four occurred: the 13 local files had their SHA-256 again after the run, no call was rejected or cut off, there is one run folder, and every call has its time.

**Corrected on 28 December 2026, after the measurement.** `z5_rejudge.py` no longer has any of the four, and each correction has tests that fail on the version before:

- a request leaves only with the digest that the check found in the ledgers of December; the packets are not read again in between;
- a rejection is kept the moment it arrives, like a reply, and a pass that goes on later reads it there;
- the lock lies beside the run folders and no longer on the path list, so a second run is refused whichever list it names;
- a pass without one measured time is counted, with `null` in place of its seconds.
- the books name a call by the packet that was checked: under other bytes nothing is sent.

No figure of this page changes: no answer was judged again, and `rule.md`, `results.json` and `specialist.json` are as they were. The version that measured is kept byte for byte as [as-measured/z5_rejudge.py](as-measured/z5_rejudge.py), and its SHA-256 is the one `rule.md` lists. The corrected `count` holds that file against the rule and gives the same bytes for the three passes. `run` holds itself against the rule, so it sends nothing any more under this one: another measurement needs a rule of its own. On 29 December one independent read-only review by `gpt-6.3-astra` (effort `ultra`) read this correction: the last point of the list is its finding, and it noted that a call whose process ends before the reply is written is made once more, which is what `rule.md` says of it.

## Repeat

```bash
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra trace --with 'litellm==1.112.2' python tools/commentary_rag/z4/z5_rejudge.py check <paths.json>
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra trace --with 'litellm==1.112.2' python tools/commentary_rag/z4/z5_rejudge.py run <paths.json> --pass 1
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion --frozen \
  --extra ai --extra trace --with 'litellm==1.112.2' python tools/commentary_rag/z4/z5_rejudge.py count <paths.json> \
  --out docs/evidence/2026-12-28-judge-remeasure
```

`check` and `count` ask no model; run twice, `count` gives the same bytes. `paths.json` names the 13 local files, each with its SHA-256; they hold protected questions, answers and verdicts and are not in the repository. `run` refuses a pass that is complete, so these three passes cannot be run again.

To count with the version that measured, put it in the place of the corrected one first; every other file the rule lists is unchanged:

```bash
cp docs/evidence/2026-12-28-judge-remeasure/as-measured/z5_rejudge.py tools/commentary_rag/z4/z5_rejudge.py
```
