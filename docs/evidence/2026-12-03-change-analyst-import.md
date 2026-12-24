# Change Analyst edition import (ADR-035): one click from January to the whole July 2026 edition

Record of the second milestone of the product implementation (Erhan's mandate of 2026-12-02, evening): the
standalone installation starts with the January 2026 edition, one browser action imports the approved July
2026 edition, and everything after it runs by itself ([ADR-035](../adr/035-edition-import-section-reading.md),
accepted on 2026-12-12; when this page was written it was only proposed). Captured on 2026-12-02 between 22:32 and 23:15 MEZ from the working tree of branch
`feat/change-analyst` (draft PR #87), before the commit that records it. (A branch commit cited here until 2026-12-03 was removed: only squash-merge commits are cited.) Every model call
ran on the local model in the installation (Qwen3-4B in Ollama, CPU only, USD 0); no paid API was called.

**What this shows and what it does not.** The import, the comparison, the passage index, the 174 persisted
briefs, the automatic checks and the agent's trace are measured on the real BAG originals. Which commentary
sentence states or justifies which change is the reading of a 4-billion-parameter local model, checked in code
(grounding) but not reviewed by a person: the reason statuses are not an accuracy measurement.

## Environment

| | |
|---|---|
| Machine | MacBook Pro M1 Pro, Docker Desktop (Linux ARM64 VM, 10 CPUs, 8 GB) |
| Installation | `deploy/docker-compose.analyst.yml`, Compose project `tarifhub-change-analyst`, **fresh volumes** |
| Model | `qwen3:4b-instruct-2507-q4_K_M` (blob pinned), CPU only, 8192 tokens of context, temperature 0, seed 0 |
| Embedder | multilingual-e5-large at the pinned revision, in the API container |
| Store and index | PostgreSQL 16 with pgvector (image pinned by digest), schemas `analyst` and `analyst_index` |

Provisioning downloaded the 8 originals the manifest pins and the 9 e5 files in 41.4 s; the stack was up in
105 s. It held the January edition only: 1279 positions; July 2026 was listed as approved and not imported.

## The import (job `imp-20261202T213439Z-d1d2fd6e`)

Started by the live browser test with the button «Fassung 1. Juli 2026 importieren»; 1353 s from the click to
«erledigt».

| Step | Seconds | What it did |
|---|---|---|
| Tarife importieren | 2.0 | the normal manifest import in a child process without an API key: 1280 records of July 2026 frozen, 0 flagged, 0 parse failures |
| Fassungen vergleichen | 1.7 | 174 affected positions: 12 tax-point changes, 1 added (1779.00), 0 removed, 161 text only (174 changed cells; text comparison complete) |
| Suchindex aktualisieren | 20.6 | revision 1: the commentaries of January (11 passages) and July (29), the 40 baseline passages, 39 embeddings; 6 documents listed as not indexed with the reason (workbooks, list PDFs, amendment, handbook) |
| Briefs erstellen | 10.0 | the deterministic brief of all 174 positions in one build |
| Kommentar abschnittsweise lesen | 1308 | 10 of 10 sections, 4 footnotes moved to their marker's section, 24 change groups, 10 model calls, 23,446 tokens |
| Begründungen zuordnen und speichern | 0.6 | 174 briefs stored with their reason status |

Per section (prompt tokens, output tokens, seconds): 1 (733, 8, 38.6), 2.1 (2160, 118, 110.9), 2.2 (1962, 48,
82.9), 2.3 (3688, 132, 205.1), 2.4 (2882, 92, 255.4), 2.5 (3558, 113, 360.2), 2.6 (1554, 8, 77.4), 3.1 (2571, 8,
67.5), 4.1 (2159, 92, 93.3), 4.2 (1552, 8, 15.4).

**Reason statuses:** 172 documented, 2 no reason found (1762.00, whose «Oui» became «Ja», is in no section;
1474.10, whose Kumulierbarkeit change the model did link to section 2.1, S11, but the grounding in code
dropped: the edit's distinctive words are position numbers only, and the sentence names the new position
1779.00 as «Sie»; a limit of the check, not of the model), 0 conflicting, 0 processing errors.
The grounding in code dropped 175 proposed links or sentences (counted per position), among them the MedBG
correction's link to section 2.3 and sentences that name only other positions.

## Repeated imports

| Job | Written | Model calls |
|---|---|---|
| 2 `imp-20261202T215713Z-c63f20b4` (by the live test, same image) | nothing: 0 records, passages, embeddings, revisions, readings, comparisons, briefs | 0 |
| 3 `imp-20261202T220724Z-ed512b60` (after the API code changed: the agent's seed passages, the comparison key from versions instead of file hashes) | 1 comparison with 174 briefs under the new key; 0 records, passages, embeddings, readings | 0 |
| 4 `imp-20261202T220752Z-5dd6ffbb` | nothing | 0 |

## Automatic checks (notebook section 8.4)

| Check | Checked | Passed |
|---|---|---|
| Official tax points against the workbook cells of both editions | 26 | 26 |
| Edition of every brief and of every anchor's document | 174 | 174 |
| Every document a brief or reason points at, served with the manifest's SHA-256 | 6 | 6 |
| A repeated import on unchanged files writes nothing | 1 | 1 |
| Every reason quote found on the page it is said to stand on | 45 | 45 |

## The three examples

- **4700.00 Auftragstaxe**, 21.6 → 16.6 TP (from the comparison, frozen records version and hash shown):
  documented, the section names the position (2.5, pp. 6 to 7). The reason list is too broad: besides the
  Round Table's recommendation it lists sentences about the newborn screening; three sentences that name only
  1368.00 were dropped by the check. Section 2.4, which states the cut of the Auftragstaxe by CHF 5, was not
  offered for this group because it names the position by designation only.
- **1368.00 Neugeborenen-Screening**, 59.4 → 64.4 TP: documented, section 2.5 (the application, the costs, the
  decision of the EDI).
- **6107.35**, no value changed; Limitationen «SR 11.11» → «SR 811.11»: documented **by content**: section 4.1,
  p. 8, «In einigen Positionen fehlte in der deutschen Fassung die Ziffer 8 in den Verweisen auf das
  Bundesgesetz ... (MedBG; SR 811.11)», a section that names no position. ADR-029's brief, which quotes only
  sentences naming a position, had left this reason open (D1 of 2026-12-02).

## The agent on the passage index, and its trace

Run `ca-20261202T220815Z-c168bc83` for 6107.35 on the persisted comparison: the agent started from the passage
holding the section-4.1 reason (`2026-07-01/p8/s4.1/1`, seeded from the persisted brief) and four passages of
the fresh ranking, all from index revision 1; the service's follow-up search for the number used one of the two
rounds and added nothing; the agent searched no further (0 of 1 rounds left) and answered in its first call
(`tool_choice=auto`, `stop_reason=end_turn`), 352 s on the CPU. The answer names the corrected reference and
cites p. 8; the check against the brief found no contradiction and reports the official change as named.
The trace in Phoenix (root `analyst.agent_run` with `tarifhub.stop_condition`, `retrieval.initial` with the
index revision, the follow-up `tool.search_commentary` with rounds used and left, `llm.count_tokens`,
`llm.generate`) is in the notebook's data and below.

The run before the seed fix (`ca-20261202T215758Z-a8f4735f`, same question) did not receive section 4.1 (the
follow-up search looks for the number, which the section lacks) and wrote that no change of 6107.35 was
documented; the check against the brief did not withhold it (a negation far from its verb, and «Tarifpunkte»
in the sentence restricting the check to tax-point steps). The seed fix removes the cause; the gap in the check
remains a known limitation.

![Before the import: January only](../img/change-analyst-import/10-vor-import.png)
![The import running](../img/change-analyst-import/11-import-laeuft.png)
![The import done](../img/change-analyst-import/12-import-fertig.png)
![Coverage and positions](../img/change-analyst-import/13-vergleich.png)
![4700.00: a reason sentence opened in the original](../img/change-analyst-import/14-begruendung-4700.00.png)
![1368.00: a reason sentence opened in the original](../img/change-analyst-import/14-begruendung-1368.00.png)
![6107.35: the reason found by content](../img/change-analyst-import/15-6107.png)
![The second import wrote nothing](../img/change-analyst-import/16-zweiter-import.png)
![The agent's trace in Phoenix](../img/change-analyst-import/17-spur-agent-6107.png)
![The trace's stop condition](../img/change-analyst-import/18-spur-abbruch.png)

## Tests

- Pilot suite (`tools/commentary_rag`): 1465 passed, 0 failed (junit: 0 skipped), among them the offline tests
  of the section reading (footnotes from a generated PDF read by the real pdftotext, the footnote cut by the
  token budget, grouping, grounding, candidates), of one import end to end and repeated (SQLite store and
  index, stand-in models), and of the API's import, comparison and agent-on-index routes.
- Console: lint, TypeScript, build, 56 unit tests, the mocked browser journey of the import (fixture captured
  from this run). After the first push an automated security review found that the proxy's state-changing
  POSTs (imports, agent runs) accepted cross-site requests and, later, rebound DNS names; both are refused
  now (JSON body, same origin, a loopback or configured Host), checked by unit tests and by a cross-site POST
  against the installation (403).
- Live browser test `e2e-live/change-analyst-import.live.spec.ts` against this installation: passed in
  22.7 minutes (the click, the import, coverage of 174, the three examples with their originals, the second
  import writing nothing).
- The earlier live tests (`e2e-live/change-analyst.live.spec.ts`, the ad-hoc brief now in a collapsed section)
  against the same installation: the brief journey with its anchors passed; D1 with the agent failed once when
  Ollama's llama-server ended with EOF (HTTP 500) while the VM had about 1.3 GB of its 7.75 GB free, and
  passed when repeated alone (6.8 minutes). Docker Desktop's default of 8 GB is tight for e5, Qwen3-4B,
  PostgreSQL and Phoenix together.

## Limits

- The reading takes about 22 minutes on the CPU of the Docker VM (15 to 25 prompt tokens and 1.5 to 3 output
  tokens per second). A demonstration starts the import ahead of the talk or shows a finished one.
- *2026-12-24: measured since, for ten changes and a later import: [section reader](2026-12-24-section-reader.md).*
- Precision and recall of the reading are not measured against human judgements; the examples above show one
  over-inclusive reason list (4700.00) and one correct link the grounding dropped (1474.10). Follow-ups: offer
  a group to a section that names its designation (4700.00 «Auftragstaxe» in section 2.4), accept a sentence
  naming the group's own position when the edit's words are numbers (1474.10), and raise `BRIEF_VERSION` so a
  re-import rebuilds the briefs.
- After this run the Docker VM was raised from 8 to 16 GB (Erhan's decision of 2026-12-02); the measurements
  above are on 8 GB.
- One edition pair, one model. The 2027 material stays sealed; nothing of it was read.

## Corrections of 3 December 2026, from the saved records

The review of 2026-12-03 compared this page with the run records it cites. The measurements below stay as
they were taken; these sentences of the page were wrong or said too little:

- **Section 4.1 and the run before the seed fix.** The run `ca-20261202T215758Z-a8f4735f` *did* receive
  section 4.1: its record lists `2026-07-01/p8/s4.1/1` as the fourth passage of the fresh top 5. The seed
  fix moved it to the first place and labelled it as the brief's evidence. One run before and one after,
  of the same question, do not show that the fix removed the cause. That run's answer denied the official
  change of 6107.35 twice; the check passed it as consistent and counted it as "amtliche Änderung genannt".
  Since 2026-12-03 such a denial is withheld and never counts as reporting the change.
- **Searches.** In both runs the model searched not at all: it used 0 of the 1 search left to it. The one
  search for "6107.35" was the service's follow-up, one of the two searches of the loop, and found nothing.
  Since 2026-12-03 the trace and the run record name who searched.
- **"172 of 174 documented"** is the local model's reading, checked in code, counted per position: 22 of 24
  change groups from 10 section readings, 149 of the 172 positions hanging on two groups (124 and 25). In
  38 position-changes the only "reason" was a sentence that also stated the change, and in 9 a validity
  sentence counted as a reason. It is neither correctness nor citation support.
- **"45/45"** measured where the 45 distinct quoted sentences stand: each was found on the page it names,
  through the API's own matching. It did not measure whether a sentence gives the reason, and a quote with
  1777.00 in place of 1474.10 was found too (rejected since 2026-12-03).
- **"26/26"** were 25 cell comparisons and one cell that does not exist (1779.00 in January), counted as
  passed; the notebook now reports them apart.
- **1474.10.** The dropped link was a sentence that states the change ("Sie ist auch nicht mit der Position
  1474.10 ... kumulierbar.", the "Sie" of the sentence before being 1779.00), not its reason.

## The repair of 3 December 2026

Erhan decided on 2026-12-03 what a reason is and how 6107.35's section 4.1 counts
([ADR-035, amendment](../adr/035-edition-import-section-reading.md)). The code now tells the change described,
its direct rationale, background and validity apart, links by designation, by the words of a text edit and
by immediate context, keeps the deterministic brief apart from the reading, repairs a failed reading on
retry, gives every selected position its own start evidence, names who searched and rejects a quote with a
swapped number.

**Offline replay, not a measurement.** The July 2026 import was replayed offline through the new code: the
real originals, the passage index with the local e5 model, and for the section reading the links the local
model gave on 2 December (no model call). Result: 160 positions documented, 12 described (the commentary
describes the change and gives no reason), 1 mixed (6500.56: one change documented, one described), 1 not
found (1762.00); per change 172, 14 and 1; per group 18, 5 and 1 of 24. Section 2.4 was not read again for
4700.00: a re-import of the installation reads it with the local model (one section; the others come from
the cache) before 4700.00's reason panel can show 2.4. Until then 2.4 appears in the deterministic brief,
linked by the designation "Auftragstaxe".

| Position | Official change (records) | What the commentary says (replay) |
|---|---|---|
| 6107.35 | Limitationen SR 11.11 → SR 811.11 | 4.1 p. 8 carries the correction by content («811.11»): it describes the change and gives its reason ("fehlte ... die Ziffer 8"); the brief shows the same sentence |
| 1474.10 | Kumulierbarkeit adds 1779.00; Limitationen adds the PlGF restriction | both changes described, no reason given (2.1 S11 in the context of S10, S12) |
| 4700.00 | 21.6 → 16.6 TP | direct rationale 2.5 S8 (Round Table) and S16 (EDI decision); 11 sentences on the newborn screening as background; S22 validity; 2.4 in the brief by designation |

What checked this: unit tests on real sentences of the July commentary, an API test that the ad-hoc brief
and a persisted comparison show the same section 4.1 sentence, a retry test with a failing and then a working
stand-in model, the replay of every saved agent answer through the new answer check (25 answers; only the
false denial of 6107.35 changes), every one of the 183 distinct quoted texts of the stored briefs and reasons
found on its real page under the stricter matching, and the mocked browser journey on a fixture built from
the replay. The live installation was not imported again on that day.

## The answer check and the reserved material, 3 December 2026

Three defects of the review of 3 December, repaired in one batch and checked by **offline regressions
only**: no live import, no model call, no training, no deployment, no paid inference. Every regression was
run red on the code before the batch (the head of draft PR #87 before it) for its intended reason, then green.

**The reserved evaluation material.** An ad-hoc agent run built the brief and then loaded, verified and
embedded every commentary of the manifest; only the final ranking was limited to the selected editions.
The same reach existed in the import (the child imported the whole manifest), the source routes, the
comparisons and jobs stored earlier, and a manual `--import-only`. Since this batch `holdout.py` is the
product's one reader of the frozen split: an edition that holds a test family, or that the sealed 2027 slot
covers, is locked as a whole, decided on the manifest's edition dates before any document is opened, and an
unreadable split stops the request. A selection reaching a locked edition is refused (409 "Fassung
gesperrt") before the brief, the corpus, the embedder or a provider is touched; an allowed run loads and
searches only permitted editions, cold and warm (the warm corpus is keyed on the split's SHA-256). Proof is
synthetic only (`test_holdout.py`, 32 tests, 31 red before the batch, the one green there a guard): a mixed
manifest of allowed editions, an edition holding a synthetic test family and a sealed 2027 edition, whose
documents carry a sentinel word; an audit hook records every open of a protected file in the API process and
in the import's child, with the July folder watched as its positive control; the stand-in embedder, the
stand-in model, the run records, the store and the database are searched for the sentinel. The real split
was read only through `holdout.lock()`, as metadata. In the second round (below) the lock also checks the
split's bytes against the SHA-256 that `split/freeze.json` pins (a split emptied of its test families would
otherwise lock nothing), provisioning neither fetches nor hashes a locked edition's documents and imports only
permitted editions, and the product index withdraws a locked edition's document it still holds without
opening it (9 further regressions, red on the first candidate; the analyst image now carries
`split/freeze.json` beside the split).

**Tax-point steps.** A run of stated steps now belongs to the group of positions named last before it: in
order when the group has as many positions as the run has steps ("4700.00 und 1368.00 ... beziehungsweise
..."), for each of them when one step is stated for several ("beide"), all to one position when it is named
alone. A number followed by "TP" is an amount, never a position (`1620.00 TP` no longer switched the check
off); a position the brief does not cover never exempts a selected one; an added or removed position has no
step to or from an absent value (the check raised an error on 1779.00 before); a true denial of 6107.35's tax
points beside a true step of 4700.00 stays; a step whose position the wording leaves open is withheld as not
checkable; across three editions each edition's own step counts (the April and the July step of the
synthetic three-edition brief). A pair of numbers is a step only where its sentence speaks of tax points or of
a rise or fall (a corrected legal reference "SR 11.11 → 811.11" is none); a position named in parentheses
does not take the step of the sentence's subject; a step in a statement that names no position is checked
against the one selected position (with several it is not checkable); steps stated under missing evidence
are checked as well. Positive controls that stay shown: the correctly paired two-position sentence,
its "beziehungsweise" form, and the shapes of correct answers the agent gave on 2 December (a heading naming
both positions, an unselected pair before the step, one clause per position).

**Effective dates.** A date the claim gives as the date from which the change applies ("gilt ab", "tritt per
... in Kraft", "mit Wirkung vom", "seit", "zum") must be the date from which the brief's official edition
applies that change (the edition of the stated step, else the later edition; as many dates as steps pair in
order); decision, publication and edition dates and the end of a time limit are not read as its date, and a
date before the earlier compared edition is checked only where its sentence speaks of the change ("die
Senkung gilt ab 1. Juli 2025"), not where it dates the state before it ("der seit 1. Juli 2025 geltende
Tarif"). In the January to
July comparison a claim dating 4700.00's change to 1 January is withheld though its citation names the
position; 1 July 2026 with a passage of that change stays; 1 July 2026 resting only on another change's
passage is withheld as before. Where the brief names no such date (a removed position) the date is withheld
as not checkable, and the console's headline counts such statements, and those whose citations do not
support them, apart from those the evidence contradicts. The browser test runs on a synthetic answer whose verification is the service's own
(`tests/fixtures/analyst-dates.json`, rebuilt and compared by `test_answer_check.py`).

**Regression on saved answers.** The 25 saved agent answers of 2 and 3 December, replayed offline through
the check before and after the batch (the position items completed from the console fixture): no
difference. Intermediate versions of the new rules withheld correct answers (a heading naming both positions;
"der seit 1. Juli 2025 geltende Tarif"; five answers dating the earlier tariff of 1368.00, "der per 1. Juli
2025 in Kraft getretene Tarif von 59.4 TP"); the final rules keep them.

**Second round, 4 December.** The independent review of the batch's first candidate found further gaps in
the same three areas; each was reproduced by a regression that failed on that candidate and then passed:
the pairing and date cases above that name the review's examples (a parenthetical position, a legal
reference, a step without a position, a step under missing evidence, one date per step, a step dated by an
earlier amendment, "mit Wirkung vom", a reduction dated before the window), the console's third headline
category, and the holdout gaps listed with the reserved material above.

**Third round, 4 December.** The review of the second candidate found the same kinds of gap in other
forms; this round closes them by class rather than by example, each class reproduced red on that candidate
first. One reading of a step: either form ("von ... auf", "... → ...") with either unit ("TP",
"Taxpunkte"), in any case. One subject for a date: the positions named in its own part of the statement (a
sentence end, a semicolon or a contrast ends a part), else those named in the statement, else those its
stated steps belong to; a statement that names no position and states no step ("das Handbuch tritt per
1. Juli 2026 in Kraft") dates nothing of theirs. Dates under missing evidence are checked as well. A step's
edition comes from the brief's own steps between consecutive editions of the frozen records
(`tax_point_steps`, new in the brief, `BRIEF_VERSION` 3), however the amendment prints the values (an
April amendment printing only the new value no longer dates April's step to July). A reason the citations do
not support is `reason_citation`, apart from a denied reason the brief finds, which the console counts as
contradicted. A matrix of six step forms, a named and an unnamed subject, and claims and missing evidence
(24 cases, 20 red on the second candidate) guards the class. The replay of the 25 saved answers caught a
first version that took every selected position as the subject of a statement naming none (seven correct
statements about the handbook and the round table withheld); the final rule gives no difference.

**Third round, the reserved material.** The lock also holds the documents of the test editions
themselves: by SHA-256, with every effective date they carry, as the two committed commentary manifests list
them (`holdout.py` pins those manifests' bytes; a changed manifest stops the lock, 503, until its new pin is
set). Each such date is a locked edition, and an edition that lists such a document under any date is locked
wherever it lies, decided from the manifest's entries before any document is opened (a commentary can
officially cover two edition dates); the brief builder's own check binds the lock the same way. A product
read of a passage-index revision selects only the passages of permitted documents in the query itself, so a
saved comparison's older revision never hands a locked passage to the process. Proof stays synthetic (a
protected document with a sentinel listed under an alias date and under an unrelated one, the audit hook and
a spy on the database rows): 28 further regressions in `test_holdout.py`, 27 red on the second candidate
and one guard, and the command-line brief's case, red under the builder's date-only check for a document listed under an
unrelated date.
No protected document hash appears in `data/manifests/bag-al.json` or `bag-al-start.json`.

**Correction of 4 December 2026: what the holdout audit covered.** The earlier wording on this page and in
PR #87 read as an assurance that the batch read no held-out material, among it the sentence above "The real
split was read only through `holdout.lock()`, as metadata.", which holds only for the code paths the tests
exercise. What the evidence supports (Erhan's wording): The monitored Python suite observed its permitted
positive control and zero opens of the monitored protected original paths. Three separate recursive shell
searches traversed directories containing derived holdout copies. Their returned matches showed no identified
held-out passage. Those searches were outside the Python audit. No disclosure was demonstrated.

Found later on 4 December, and also outside what the audit watched: the suite's shared fixtures `env`
(`test_change_brief.py`, also used by `test_answer_check.py`) and `isolated` (`test_run_question.py`,
`test_run_comparison.py`) listed every file under the git-ignored `tools/commentary_rag/local/` and read it
into a SHA-256 before and after each test, to check that the test left the folder unchanged. The audited runs
ran in the main checkout, where that folder holds derived holdout copies, so those copies were read into
digests inside the test process, as in every run of those tests there; a failed check could have shown file
paths and digests, not content. `isolated` came with df5d20d (19 November 2026, #55) and `env` with the
Change Brief branch (#86), so every local run of those tests in the main checkout did the same. The session
records of 2 to 4 December show such runs by the lead: 2 December, one focused run and one full suite;
3 December, 12 focused and 3 full; 4 December, 14 focused and 5 full up to 03:55 UTC (the audited runs among
them) and one focused run at 09:22 UTC, the last before the guard. Local runs between 19 November and
2 December are not counted. Pytest's default collection also descended into that folder in the full-suite
runs from the main checkout: the configuration had no `collect_ignore` and no `norecursedirs` (reproduced with
a synthetic folder; no audit recorded it). Both are closed in the section of 4 December below. This note
corrects the statement and is not a new test result; the run records are kept as they were written.
(Corrected on 4 December 2026 in Round 5: the earlier wording named one focused run and said the collection
"would" have descended, "not observed in a run".)

**Tests (JUnit).** Commentary pilot 1627 passed, 0 failed, 0 skipped; ingestion 346, 0 failed, 4 skipped
(Postgres legs without a disposable database, one Linux-only test); console Vitest 81 passed, Playwright 9
passed and 1 skipped (the screenshot capture). The measurements of Z4 and Z5 and every earlier measurement on
this page are unchanged.

## The provenance and statement checks, 4 December 2026

Six findings of the independent review of the third round, closed with synthetic regressions only.

- **Stored comparisons.** A stored comparison is served only when the documents its own record names
  (`summary.sources`: SHA-256, edition, stated effective date) are permitted by the lock, whatever the
  manifest in force lists under those dates (`holdout.Lock.provenance`). Reproduced first: a comparison built
  under a manifest that listed a protected synthetic commentary as July's, requested under the corrected
  manifest with the same edition dates, was served with its sentinel by the comparison, list and position
  routes; it is now refused (409 "Fassung gesperrt") and left out of the list. A record that names no sources,
  an empty list, a source without a SHA-256, with a short one or without an edition is not served (5 cases).
  A comparison of permitted documents built under an earlier manifest is still served (control), as is one
  whose commentary title states two effective dates.
- **Index withdrawal.** The ingest decides what to withdraw from passage metadata (key, document, page,
  locator) and never selects passage text. A spy on the index's only database read saw a row with the locked
  document's text before the fix, on SQLite and on a disposable PostgreSQL 16 with pgvector, and sees none
  after; the same spy sees a permitted document's text when that is read (control).
- **Recorded answers.** A recorded answer is replayed only when the documents its run record names are
  permitted. An answer whose run read a protected document listed under an alias date, and one whose record
  names no documents or cannot be checked (5 cases), are withheld unread; an answer whose run read only
  permitted documents is replayed (control).
- **Net change across editions.** With three editions (21.6, 19.0 and 16.6 TP), a stated step that is no
  edition's own step is verified only where its clause marks the span ("insgesamt", from the first to the last
  edition), contradicted where its clause dates it by one full effective date, and otherwise, a bare one
  included, not checkable. An edition's own step stays verified with or without its date.
- **Dates per clause.** A date is bound to the step of its own clause only where every clause that states a
  step states one step and one date; the same position twice with its two dates is verified, the swapped dates
  are contradicted, and a date behind a comma after its step stays not checkable in either order.
- **Signs.** A sign written directly before an amount is part of it, so "-21.6 TP → 16.6 TP" is contradicted
  against 21.6 → 16.6, the minus sign and the hyphen alike; the hyphen of an arrow, an explicit plus and a
  bullet keep valid statements verified; a dash whose role is open leaves the step not checkable unless it is
  wrong under every reading; a dash joins two amounts only when both are tax-point amounts, never a position
  number.

Red before green: the 13 regressions of the first pass (21 cases) failed at the head before this round
except the four controls. Twelve of them pass now; the thirteenth,
`test_a_net_change_across_editions_carries_no_edition_and_no_date`, was removed in the second pass and its
claims became rows of the answer-check table that followed (55 cases in eight test functions, one per
statement form). Four of the table's eight functions are first-pass regressions, so the 21 and the 55 cases
overlap. The table has 31 cases red at that head and 21 red against the first pass, the others pins of
statements the check already judged right. (Corrected on 4 December 2026 in Round 5: the earlier wording said
all 13 "pass now".) Two holdout guards were added to the test suite
itself: collection skips the git-ignored `local/` folder, and an audit hook in `conftest.py` refuses every
open, listing and file operation under it (red with a synthetic folder: the shared fixtures `env` and
`isolated` listed and hashed it, see the correction above). Import jobs record no documents and stay filtered
by edition date; a sentinel in a section title of a protected document never reaches the job routes (a job
holds section keys, counts and editions; green before and after, red under a mutation that put the title
into the key).

**Audit of this round.** The full suite ran in a git-archive export of the candidate tree whose `local/`
held only the audit's control file, under an audit hook (open, listing, scan, glob, copy, change of directory,
child process) plus wrapped `os.stat`, `os.lstat` and `os.access`. The control was observed (a listing, a
stat and an open of the control file); during the suite the only open and listing attempted under `local/` were the guard test's own two probes,
refused before the system call; there was none under `data/raw` and no reference to the sealed or delivery
folders, and the only stat calls under `local/` were the scoring tool's placement checks of the folder itself
and of a folder that does not exist, and the guard's own resolution of the paths it refuses.
The hook sees the test process and the arguments of the child processes it starts, not file access inside
those children.

**Limits.** Comma-form dates and a bare net change across three editions are not checkable. "Per 1. Juli 2026
... insgesamt von 21.6 TP auf 16.6 TP" counts as contradicted, though "per" can read as "as of" there; open. A
second effective date a commentary title states is not recorded, so the provenance check sees the first one.
The SHA-256 lock covers the documents of the test editions; the sealed 2027 slot is locked by date only, so a
commentary listed under a permitted date whose title also states a 2027 date is covered by neither (issue
#103, item 4). (Corrected on 4 December 2026 in Round 5: the earlier wording said the SHA-256 lock "still
covers every protected document". The gap is closed on the draft branch, see "The holdout lock by document
identity and every effective date" below.) A failed import step records its exception text;
whether such a text can quote a document is not tested. A comparison stored without a checkable record keeps
its key, so a re-import of the same editions reports it as present and it stays refused. Not run: the replay of
recorded answers (it reads run records in `local/`), any live import, model call or evaluation.

**Tests (JUnit).** Commentary pilot 1703 passed in 48 files, 0 failed, 0 skipped (the audited export run);
`test_holdout.py`, `test_passage_index.py` and the guard's test with the PostgreSQL legs against a disposable
PostgreSQL 16 with pgvector, 136 passed, 20 of them on PostgreSQL. No service changed in this round.

## The holdout lock by document identity and every effective date, Round 5 of 4 December 2026

Five findings of the independent review of the branch head before this round (the head the review of Round 4 of PR #87 read; issue #103, items 1 to 4 and P2 item 5) and the
single-edition import (issue #92), closed with synthetic regressions only: every repository, manifest, split,
PDF and workbook in these tests is written by the test, and no real held-out, sealed or delivery material is
read. "Red" below means a run of the regression against that head before the production change; a later replay
is named as such.

- **A document moved to a locked edition (#103, item 1).** Under a first manifest a commentary X is July's;
  the import stores a comparison, the index holds X and a recorded answer read X. A corrected manifest lists X
  under the test edition or the sealed slot and July's own commentary Y under July. The lock now protects by
  SHA-256 every document a manifest lists under a locked date, and judges stored artifacts by the identity of
  their documents (`Lock.within`, repeated until nothing changes), so the comparison is refused, the index
  revision withholds X and the answer is withheld (6 cases, red at that head for the intended reasons). Y, an
  unrelated permitted comparison and a recorded answer that read Y stay usable, and a record naming no
  documents stays refused (2 neighbours, passing before and after).
- **The manifest changes between approval and use (#103, item 2).** Each product operation now approves the
  manifest once (`holdout.approve`: the split, then one read of the bytes with their SHA-256, the lock bound
  to that parse) and reads everything after its check from it, the edition comparison included (it takes
  the approved parse, `compare_editions(..., loaded=...)`); the child import, the one reader of the manifest
  by its path, gets that SHA-256 (`--manifest-sha256`) and refuses other bytes before parsing them. A
  deterministic seam replaces the manifest after the approval (no sleep): the question corpus, the agent run,
  the brief route and the brief's comparison finish on the approved snapshot; a job whose manifest changes
  before its child reads it fails before anything is imported; a job whose manifest changes after its child
  returned finishes on its approval, its stored comparison naming the approved documents. Red at that head
  for the corpus, agent, brief route, brief comparison, child replacement and child under another split (each
  opened a document only the replacement lists); the child's new flag and the ingestion loader's digest were
  red on their missing interface only; the steps after the child have a later replay against an export of
  that head only. One variant was not reproduced at that head: a child under the same lock as its parent
  refused the protected edition already. In the first integrated version the comparison read the manifest by
  its path again with the approved SHA-256, so a job whose manifest changed after its child returned failed
  at its comparison or briefs after its tariffs and index revision were written; the review of the round found
  it, and the tests that now require the job and the brief to finish on their approval were red on that
  version, then green.
- **Startup with a stale selection (#103, item 3).** The full manifest lists a protected commentary under a
  date the start manifest offers with its workbook alone. Startup now checks the start selection against the
  full manifest's lock and entries before it fetches, opens or imports anything; red at that head (the workbook
  was opened), and three variants of a selection the full manifest does not list (document, date, supporting
  document) are refused. A selection that agrees with the full manifest still starts (control, passing before
  and after).
- **A commentary with two effective dates (#103, item 4).** A manifest document may carry the title of its
  BAG publication (ADR-021, optional); the lock reads a commentary's effective dates from it before the
  document is opened. Every date it names counts except the decision date ("vom ... per") and the dates
  inside its publication reference ("(AS ...)"). A title stating July 2026 and 1 January 2027 locks the
  edition in both orders, with nothing opened, for the brief, the agent, the source route, the import and the
  index (red at that head in both orders: the commentary was opened before any refusal, or not refused; of the
  27 cases then, 10 were red for that reason, 2 because the second of two permitted dates was not carried
  (the positive control), 9 only because `effective_dates` did not exist, 2 because that head's manifest schema
  refused the `title` field, and 4 passed). Only a
  stored comparison whose summary names the sealed date first was already refused there; it is kept as a
  neighbour. The dates are carried into the comparison summary, the product index and a run's record
  (`effective_dates`), so a stored comparison or recorded answer naming a sealed date is refused. A permitted
  commentary without a dated title stops the request (503). Controls: a commentary with two permitted dates
  (July and October 2026) is imported, indexed with both dates, served and replayed, and seen opened in the
  API process and in the import's child; a title naming 2027 only as its publication is served. A commentary
  whose own title states an effective date its entry does not declare is refused for a brief and an agent run
  (409); there is no contemporaneous red for this rule, since that head refuses any entry with a title.
- **The scorer's placement test and existence checks (#103, P2 item 5).** At that head the placement test made
  21 `os.stat` and `os.lstat` calls on the repository's `local/` folder and on a folder name under it, and
  importing `conftest.py` made one `os.lstat` of `local/` (wrapped calls, a red at that head). The test now runs
  against a synthetic repository, and the guard refuses a path written under `local/` before it resolves it:
  zero such calls, with the probe's own control seeing its stat calls. Existence checks still have no audit
  event, so the guard cannot refuse them in general.
- **A browser import touches only its edition (#92).** With January stored and April and July permitted, a
  job of April imports April alone, compares it with the stored January and opens no document of July, in the
  API process or in the import's child (each process watched; April seen read in both); a retry adds nothing,
  and July then imports alone. With July's commentary missing or unreadable, April still imports, since the
  job loads the e5 model alone and builds no corpus. July requested while April is not stored is refused
  before the child starts, naming April (the manifest import refuses an edition older than a stored one, so
  April could not follow); an edition already stored is reported as present. Red at that head: the job read
  July's commentary, failed on a missing one and started a child for July.

A refusal now says why an edition is locked: one locked only because it lists a document the lock protects
(by its identity or an effective date its entry states) is named so (`Lock.cause`), no longer as an edition
holding test families of the frozen split, as since Round 4 (red, then green, in `test_holdout_dates.py`).

The red runs at that head used that head's code throughout (its ingestion package included) and the test
files as they stood then, in which a commentary entry carried a title only where a test declared one. The
committed tests give every commentary entry a title, as the lock now requires; that head's schema refuses
the field, so replayed there they fail on that refusal (503 "Manifest nicht lesbar") instead.

The two committed product manifests now carry the titles of their two commentaries, as the retrieval records
of 14 November already quote them (`results/2026-11-14-retrieval.json`); no document was opened to record them.

**Audit of this round.** The full suite ran in a git-archive export of the code commit (tracked files only:
no `local/`, no `data/raw`), with an audit hook in the test process (open, listing, scan, glob, change of
directory, file operations and child starts under the repository checkout, the delivery folder and the
downloads folder) and its positive control observed. It recorded nothing under those folders. The import's
child processes are covered by the tests' own child watch, each with a document seen read as its control.

**Tests (JUnit).** Commentary pilot 1769 passed in 52 files, 0 failed, 0 skipped (the audited export run);
`test_holdout.py`, `test_holdout_moved.py`, `test_holdout_dates.py`, `test_holdout_snapshot.py`,
`test_edition_scope.py`, `test_passage_index.py`, `test_run_index_eval.py` and the guard's test with the
PostgreSQL legs against a disposable PostgreSQL 16 with pgvector, 212 passed, 25 of them on PostgreSQL; ingestion 514 with its PostgreSQL legs (158 cases on PostgreSQL), 0 failed, 2 skipped
(file names that differ only in normalisation, which macOS does not keep apart). Not run: any live import,
re-import, model call, evaluation or provider token count.
