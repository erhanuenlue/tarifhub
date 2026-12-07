# Change Analyst (UC1, Z7): the browser journey in TarifHub and in a standalone installation

Record of the first milestone of the product implementation (mandate of 2026-12-02): the change brief of
[ADR-029](../adr/029-change-brief.md) behind the read-only Change Analyst API of
[ADR-030](../adr/030-change-analyst-api.md) (accepted by Erhan on 2026-12-02), shown on the TarifGuard page `/change-analyst`, in
TarifHub (native, M1 Pro) and in the standalone Compose installation (Linux ARM64 containers on the same
machine). Captured on 2026-12-02 from the working tree of branch `feat/change-analyst` on top of
`2961a39` (the change brief, draft PR #86), before any commit. The brief calls no generative model. The fresh answers of the morning ran on a local model
(Qwen3-4B in Ollama, USD 0, booked in product books outside `results/`); in the afternoon, on Erhan's budget
decision of the same day, Claude answered as well (product ledger, USD 6.217820 in all; see the D1 section).

**What this shows and what it does not.** A person selects two editions and three positions, reads one
brief that keeps official values, official documents, the commentary's own words and open points apart,
and opens every claim at its page or cell of the hash-checked original. The brief is the deterministic
one of ADR-029: no answer is generated here (the bounded agent's fresh answer is the separate step described below). The values below are the BAG's own figures, read by hand from the originals on
2026-12-01 (feasibility probe P02), and the browser test asserts them as literals.

## Environment

| | Native (TarifHub) | Standalone (Compose) |
|---|---|---|
| Machine | Apple M1 Pro, macOS 15.8.3 | Docker 29.9.3 on the same machine, linux/arm64 |
| Python, poppler | 3.13.12, pdftotext 26.02.0 | 3.12.13, pdftotext 25.03.0 |
| Data | `data/raw/bag/al` of the checkout, SQLite imported from `data/manifests/bag-al.json` | fresh volumes, provisioned from the BAG URLs the manifest pins (SHA-256 checked) |
| e5 | `intfloat/multilingual-e5-large` revision `3d7cfbda`, local cache, offline | the same revision, downloaded into the volume, then offline |
| Console | `next dev` on 127.0.0.1:3000 | `tarifhub-console:local` on 127.0.0.1:3300 |

Manifest SHA-256 `3a3c98567a51dacaae6eef2abe976d789179f297fc3a612a82c6a51622e986b9`.

## Commands

```bash
# Standalone, from an empty state (volumes removed first)
docker compose -f deploy/docker-compose.analyst.yml down -v
docker compose -f deploy/docker-compose.analyst.yml up -d --build
# The live browser test against a running console (real API, real originals)
cd apps/tarifguard && ANALYST_E2E_URL=http://127.0.0.1:3300 npx playwright test -c playwright.analyst.config.ts
```

## Results

| Check | Native | Standalone |
|---|---|---|
| Live browser test `e2e-live/change-analyst.live.spec.ts`, every one of the 35 anchors opened | passed (29 s), run `ca-20261202T112248Z-e7ba516c` | passed on fresh volumes (39 s, run `ca-20261202T111945Z-06de36e1`) and after the restart below (35 s, `ca-20261202T112053Z-855751df`) |
| Provisioning on fresh volumes | not needed | 8 originals downloaded from bag.admin.ch and 9 e5 files from Hugging Face, every SHA-256 as pinned, 25.7 s; the stack healthy after 39 s |
| Restart with the volumes kept | | `ANALYST_OFFLINE=1`: provisioning opened no connection and downloaded nothing (2.4 s), the stack up in 15 s. The restart itself ran on the normal Compose networks; separately, the provisioning check ran in a container with `--network none` (0 downloads, 2.4 s), and inside `analyst-api` `urlopen('https://www.bag.admin.ch')` fails with "Temporary failure in name resolution" (internal network, no route out) |
| Brief of 4700.00 and 1368.00, warm, 5 requests through the console | 7.35, 7.84, 7.56, 7.52, 7.53 s (median 7.53 s) | 19.41, 18.16, 17.94, 17.72, 17.72 s (median 17.94 s, reported only) |
| First (cold) brief of three positions | 13.1 to 14.5 s | 18.6 to 25.1 s |

Erhan decided the latency threshold on 2026-12-02: a warm deterministic brief of two positions within
15 s natively, met with a median of 7.53 s. The cold brief, the standalone installation and the
generated answer are reported separately and are not judged against it. The "warm" qualifier was
added after the first profile showed 18.5 s for a cold and 9.4 s for a warm in-process build. The provisioning record keeps the first provisioning in
`/data/provision.json` and every run, the first included, in `/data/provision.runs.jsonl`.

The journey the browser test walks, with what it asserts:

1. Editions 1 January and 1 July 2026, positions 4700.00, 1368.00 and 6107.35; the loading state with its
   seconds counter, then the brief with its run ID.
2. Official values in the frozen-value style: 4700.00 "21.6 → 16.6", 1368.00 "59.4 → 64.4", with the
   version and record-hash chips of both editions' frozen records.
3. 4700.00, amendment of 1 July 2026: the viewer shows "Seite 25 von 210" with three marks (the position
   number, 21.6 and 16.6 on its line); the local original is served as `application/pdf`, and the SHA-256
   of the bytes served, computed in the test, equals the one the manifest pins.
4. 1368.00: "Seite 11 von 210" with three marks; the commentary heading of section 2.5 on page 6 and the
   evaluation sentence (until 30 June 2028) on page 7, each found on its page.
5. 4700.00, July workbook: row 1007 of sheet "Deutsch", cell C1007 stored as `16.600000000000001`, value
   after the decimal contract `16.6`.
6. 6107.35: no value change; the Limitationen text changed from "SR 11.11" to "SR 811.11"; the reason
   "offen", and no commentary sentence names the position.
7. Every anchor of the brief (35: the amendment and list pages of all three positions, every commentary
   quote, all six workbook rows) opens at the page its button names with its region found, or at the
   row whose TP cell holds the value the original stores (for example `64.400000000000006` for 1368.00 in
   July, contract value 64.4).
8. An unknown position (9999.99) is refused with the API's problem ("Auswahl nicht möglich").

![Brief](../img/change-analyst/02-brief.png)
![Amendment page 25 with the line of 4700.00 marked](../img/change-analyst/03-aenderung-4700-s25.png)
![Commentary section 2.5 on page 6](../img/change-analyst/05-kommentar-2-5-s6.png)
![Workbook row of 4700.00 with cell C1007](../img/change-analyst/06-arbeitsmappe-4700-C1007.png)
![6107.35: the changed legal reference, its reason open](../img/change-analyst/07-6107-offen.png)

Screenshots from the standalone installation (run `ca-20261202T111945Z-06de36e1`); the loading and error
states are in `01-laden.png` and `08-fehler.png` beside them.

## A fresh answer of the bounded agent, local (native)

The second test of the live spec builds the brief of 4700.00 and 1368.00 (D1's question verbatim; a
recorded answer of 2026-11-20 exists and is not shown) and asks for a fresh answer
(`POST /api/v1/agent-runs`, provider `local`: Qwen3-4B-Instruct-2507 Q4_K_M in Ollama 0.40.10 on the M1
Pro, through `local_provider.py`). Run `ca-20261202T114422Z-d4efb1a9`: answer shown after 18.9 s (18.7 s
in the API), one generation call (2,552 input and 551 output tokens), no search, status `partial`, cost
USD 0.000000 in the product books; all five citations open their page with the cited passage found.

**What the answer says is weak.** The fixed top 5 of D1's question do not contain section 2.5 (D1's known
retrieval miss), and the local model did not search: it answered that no change of 4700.00 and 1368.00
is documented, which the brief on the same page contradicts with the amendment and the commentary. The
answer is labelled as generated and as partial; it changes no value. Run once more without the
adapter's one schema sentence (`ca-20261202T122743Z-efa4804d`, 62 s), the model did not search either
and its free-text answer failed the schema (`invalid_answer`): the missing search is the model's. With Claude, on 2026-11-20, the
same loop searched once and cited one of the two missing passages; fresh Claude runs followed
in the afternoon (D1 section below).

![The fresh local answer on the labelled AI surface](../img/change-analyst/09-agent-lokal.png)

**Standalone, with local inference.** The standalone installation now also runs Ollama (image
`ollama/ollama:0.40.10`, pinned by digest): `ollama-provision` pulls the model once into a volume and
checks its blob against the pinned SHA-256 `85e4a5b7...18b9` (OK), then `ollama` serves it on the
internal network. On fresh volumes (originals, e5 and the model downloaded, everything checked) the
stack was healthy after 72 s. Both live tests passed against it: the brief with all 35 anchors (run
`ca-20261202T115140Z-99cf664a`) and a fresh local answer (run `ca-20261202T115237Z-39a88d6c`): shown
after 220 s on the container's CPU (Docker on macOS has no Metal), USD 0, all five citations open.
The brief's run and the answer's run are two runs; the answer's record names the brief's run ID.

![The fresh local answer in the standalone installation](../img/change-analyst/09-agent-standalone.png)

**Restart without downloads, final stack.** `docker compose down` with the volumes kept, then
`ANALYST_OFFLINE=1 docker compose up -d`: `analyst-provision` opened no connection (0 downloads, 3.9 s),
`ollama-provision` pulled nothing and found the model blob as pinned (OK), the stack was up in 26 s, and
the `ollama` container has no route out. The brief test passed (35 anchors, `ca-20261202T123113Z-89dcb9e7`).
The agent test first stopped at its own 300-second limit while the cold model was still working (that
answer completed and was recorded, `ca-20261202T123217Z-207d2dcb`); with the agent test's limit raised
to 15 minutes it passed (`ca-20261202T124452Z-f652e742`, answer after 109 s, USD 0, five citations open).

## Traces named by the run ID

With `OTEL_EXPORTER_OTLP_ENDPOINT` set, each brief and each answer is one trace in Phoenix 20.26 whose
root span carries `tarifhub.run_id`. Read back over Phoenix's REST API (project
`tarifhub-change-analyst`):

| Where | Run | Spans |
|---|---|---|
| Native (Phoenix on 127.0.0.1:6016) | brief `ca-20261202T120129Z-e0859737` | analyst.brief, change_brief.build, analyst.anchors_and_records |
| Native | answer `ca-20261202T120148Z-8f0f6e54` (its record names the brief above) | analyst.agent_run, retrieval.initial, llm.count_tokens, llm.generate |
| Standalone (Phoenix service, UI on 127.0.0.1:6006) | brief `ca-20261202T120750Z-f3ee53d4` (live test, 35 anchors) | as above |
| Standalone | answer `ca-20261202T120846Z-97f7d2bb` (233 s on the container CPU, USD 0) | as above |
| Standalone | the refused brief of 9999.99, `ca-20261202T120824Z-6601d05e` | analyst.brief, change_brief.build, with the refusal on the root span |

No span carries a cost: the product books are the spending record, joined to a trace by the run ID.

## D1 fixed: the agent starts from the brief's evidence (2026-12-02, afternoon)

Erhan's request of 2026-12-02 made the D1 contradiction the first product issue: give the product
agent the brief's verified evidence, use a bounded follow-up search where coverage is incomplete,
check a negative claim against the verified evidence before it is shown, keep the research
baseline unchanged, and test fresh Qwen and Claude answers on the same inputs. Built in
`product_evidence.py` and the agent route of `analyst_api.py` (ADR-030, "Evidence for the
answer"); the loop, prompts, bounds, checks and research books of ADR-026 are unchanged. Claude
ran on Erhan's budget of the same day (USD 30 for development and demo runs, product ledger
`analyst-claude-ledger.jsonl` with its limit pinned at USD 30).

**The assertions** (hand-read literals, checked on the answer as shown, by `d1check` in the
session and by the new live test `D1: ...` of `e2e-live/change-analyst.live.spec.ts`), on the
selection 4700.00, 1368.00 and 6107.35 from January to July 2026: a claim names 4700.00 (or the
Auftragstaxe) with 21.6 and 16.6; a claim names 1368.00 with 59.4 and 64.4; a claim naming both
cites a passage of section 2.5 of the July 2026 commentary; the check reports the reason of
6107.35 as kept open.

| Run | Model | Evidence | Outcome | Assertions | Check against the brief |
|---|---|---|---|---|---|
| `ca-20261202T114422Z-d4efb1a9` (before, kept) | Qwen3-4B | fresh top 5, 4700.00 and 1368.00 | partial | values missing, "keine spezifischen Änderungen dokumentiert" | (did not exist) |
| `ca-20261202T152522Z-12c014db` (before) | Qwen3-4B | fresh top 5 | partial | fail | recomputed: 5 statements withheld (denied changes) |
| `ca-20261202T152303Z-a44ded43` (before) | Claude | fresh top 5, one search found section 2.5 | partial | pass | recomputed: consistent |
| `ca-20261202T154318Z-501cc09c` (first after) | Qwen3-4B | the brief's passages | partial | **pass** | recorded: 1 statement withheld by a first rule that was too coarse; consistent under the final rules |
| `ca-20261202T154419Z-1d997522` | Claude | the brief's passages, one search | partial | **pass** | consistent |
| `ca-20261202T164503Z-aa555ec4` (final code) | Qwen3-4B | the brief's passages, follow-up for 6107.35 found nothing | partial | **pass** | consistent |
| `ca-20261202T163618Z-0afa5498` (final code) | Claude | the brief's passages, one search | partial | **pass** | recorded: 1 statement withheld; consistent under the final rules |

The first fresh answer that passed every assertion was Qwen's `ca-20261202T154318Z-501cc09c`
(15:43 UTC, 59 s, USD 0); Claude's `ca-20261202T154419Z-1d997522` passed a minute later
(289 s, USD 0.758616) with nothing withheld.

**Follow-up search that supplies missing evidence.** With `"evidence": "search_only"` (the fresh
top 5 alone, as before the fix) on D1's two positions, no supplied passage names 1368.00; the
service's follow-up search for "1368.00" adds `2026-07-01/p7/s2.5/1`, `p6/s2.5/5` and
`p6/s2.5/1`, none of them in the fresh top 5, and the answers cite them for the values and the
relationship: Qwen `ca-20261202T162252Z-d41d66b1` (with the adapter's example form, below) and
Claude `ca-20261202T155505Z-e7739eec` (USD 0.654816). Without the follow-up, the same selection
gave the preserved negative answer above. Two further Claude runs of this case stopped at the
32,000-token output limit after about 31,500 thinking tokens (`stop_max_tokens`, USD 0.78 and
0.77) and showed no answer.

**The local model's form.** While the search tool is offered Ollama cannot constrain the answer
to the schema, so the adapter states the form in one system sentence. Qwen3-4B depends on its
wording (each line one run, temperature 0):

| Adapter sentence | 4700.00, 1368.00, 6107.35 | 4700.00, 1368.00 | the same, `search_only` |
|---|---|---|---|
| the schema (`schema`, default) | 3 of 4 accepted and passing (the fourth, with an extra facts sentence since removed, cited an invented passage ID) | 0 of 1: copied the schema's shape | 0 of 1: the same |
| an example object (`example`) | 0 of 3: cited an invented passage ID (`p6/s2.5/6`) | 3 of 3 | 4 of 4 |

On the standalone installation (the same model on the container's CPU, `num_ctx` 8192) the two-position
selection with the default form was accepted and passed the value and section 2.5 assertions
(`ca-20261202T173007Z-f1c0b868`, 432 s); natively the same selection had been refused at 15:53 UTC.
Every failure was refused by the loop's own checks (`schema_invalid`,
`citations_outside_supplied`) and shown as "no accepted answer"; none showed a false statement.
The default stays `schema`, which carries the demo's three positions.

**The check against the brief.** Over the 21 recorded answers of the day, the final rules withhold
statements only in the negative answer from before the fix. They were sharpened on these same
answers (a pronoun, an adjective "gültige", a question clause "nennen nicht, welche", a quoted
wording and a position label each caused one false alarm under an earlier rule), so this is a
development result, not a measured precision.

**A concurrency fault found on the way.** A brief requested while an answer was being prepared
failed with HTTP 500 ("RuntimeError: Already borrowed"): the brief and the agent used the e5
tokenizer from two threads. Every brief build and every ranking of an answer, the building of
the retriever included, now takes one lock; with it, a brief requested during the final Qwen run
returned normally.

**In the browser.** The new live test passed in both deployments on the final code: standalone,
on the container's CPU, Qwen `ca-20261202T171140Z-c4e3647d` (answer shown after 314 s, USD 0,
nothing withheld); natively through the console, Claude `ca-20261202T171806Z-f9db4e4d` (307 s,
USD 0.819428, nothing withheld). The first standalone attempt failed in the console's proxy, not
in the API: Node's built-in fetch stops waiting for response headers after 300 s whatever its
abort signal says, and the longer prompt made the container answer slower than that. The proxy now
posts the agent run with node:http, whose 900-second idle limit is the only one.

**Latency of a fresh answer (native, M1 Pro, reported, not judged):** Qwen 41 to 71 s, Claude
129 to 306 s. Between 15:56 and 16:16 UTC an OCR comparison of another worker held about 12 GiB
of memory on the same machine. **Spending:** the Claude product ledger holds 18 settled calls,
USD 6.217820 of the USD 30 limit (all Claude runs of the day, before and after the fix).

## Found and fixed on the way

- Opening every anchor found one quote (4700.00, commentary page 6) whose region was not fully marked:
  the corpus attaches a footnote to that sentence (ADR-029 names this), and the footnote stands at the
  foot of the page. The marker now lets a quote continue in another region of the same page.
- The console showed the official values without the version and record-hash chips the console's
  visual law asks for; the API now names both editions' frozen records and the page shows the chips.

- The provisioning first stopped: the manifest's supporting document (the handbook) is part of the
  import's checks, so provisioning now fetches every document the manifest pins, supporting ones included.
- The console image served its two logos with mode 600 owned by root, unreadable for the runtime user,
  because a host checkout under umask 077 had left them so: the build stage now makes `public/` readable.
  This also concerns the existing deployment of the console.

## Limitations

- One machine, one run of each kind; latencies are wall-clock times through the console's proxy.
- The standalone image is 3.12 GB (torch for e5). On Linux x86_64 the locked torch wheel brings CUDA
  libraries; that platform is not measured.
- The marks are found by words; a quote whose words the page's text layer splits differently is shown with
  a "not fully found" notice (none of the 35 anchors of this run).
- The "Quelle weicht ab" state (an original whose bytes no longer match the manifest) is tested in the API
  tests and in the mocked browser test, not against a tampered volume.
- The other console screens need the serving API, which the standalone installation does not run.
