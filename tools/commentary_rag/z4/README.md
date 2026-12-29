# Z4 answer evaluation and Z5 judging

This folder holds the end-to-end answer evaluation of the Change Analyst (Z4) and the scoring of
its answers by four model judges that are measured against one human reference sample (Z5), as
specified in the feasibility specification of 2026-12-02 (`SPEZIFIKATIONEN.md`, Z4 and Z5) and
decided in [ADR-036](../../../docs/adr/036-evaluation-data-and-judges.md). One command
(`z4_run.py`) answers frozen questions under the variants A, B and C with Claude Opus 5.5, lets
the judges score every answer and shows cost and traces. Everything here is tested offline with
synthetic data and stand-ins for every model. **Three live runs have taken place: the smoke run of
2026-12-08 on the synthetic development set (USD 0.49, below), the protected run
`run --protected` of 9 and 10 December 2026 over the frozen primary set `z4-primary-v1` on the
evaluation index of the real commentaries (USD 18.23), and the control of planted errors of
11 December 2026 (USD 4.51).** The results of the last two, with the human reference E1, are in
[`docs/evidence/2026-12-11-z4-primary-run.md`](../../../docs/evidence/2026-12-11-z4-primary-run.md).

## Files

| File | What it is |
|---|---|
| `z4_feasibility.py`, `z4-feasibility.json` | How many unseen test families and questions the frozen split supplies without the 2027 material (metadata only). |
| `z4_questions.py` | The question-set contract, its validation against the frozen split, the freeze record and the refusal of a changed set; `validate` and `freeze` on the command line. |
| `CURATOR-RULES-v2.md` | The frozen rules for test questions from the 2027 pre-publication (9 December 2026, ADR-036): a script counts first, a model drafts, Erhan reviews, corrects, releases and freezes. SHA-256 pinned in `z4_questions.py`. |
| `CURATOR-RULES.md` | The first version of those rules (2 December 2026), which asked for an independent curator. Never applied and superseded; kept byte for byte as history, SHA-256 pinned in `z4_questions.py`. A set that names a curated family is refused with its hash. |
| `z4_count_2027.py`, `z4-2027-count.json` | The count of what the pinned 2027 commentary adds to the test (rules 8 to 11 of the second rules), in totals and hashes only; each family's row stays in `z4-2027-families.local.json`, a local file git does not take. Run on 9 December 2026; the report's SHA-256 is pinned in `z4_questions.py`. |
| `z4_books.py` | Z4's own books: `results/z4-ledger.jsonl` (judges: `results/z5-judge-ledger.jsonl`, or one `z5-judge-ledger-<provider>.jsonl` per provider, as the run command keeps them), a configurable pot pinned in the ledger, USD 0 by default. |
| `z4_runner.py` | The A/B/C runner with the `Generator` and `Extractor` interfaces. |
| `z4_dryrun.py` | The dry run: the runner end to end on a synthetic world with a scripted generator and extractor. |
| `z4_live.py` | The live adapters of the runner: `ClaudeGenerator` (Claude Opus 5.5 over the Messages API) and `PassageExtractor` (variant C, the Z3 extractor per passage). `extractor` builds it by the name of its Z3 arm: `regex` (free), `prompted` or `lora` (a local MLX model). |
| `z4_devset.py` | The synthetic development set: an invented commentary in three editions and four questions on it. No real tariff content. |
| `z4_run.py` | The run command: answer, pack, judge (`run`), then score and compare (`report`). `run --protected` is the test itself. `register-control` and `judge-control` judge a control packet of planted errors without generating (section below). |
| `z4_evaluation.py` | The evaluation snapshot of the protected run: `build` makes the evaluation index, `evaluation_snapshot` reads its evaluation revision as the runner's `Snapshot`. |
| `z4_scoring.py` | The Z4 scores (statement fulfilment, citation recall and precision, temporal error, abstention) and the overall verdict, computed in code from a typed judge's judgements. |
| `z4_usage.py` | The usage of a protected run, read from its run folder by script under the rule of 20 December 2026 (counts, sums and digests leave it, never a row or an ID): `digest` (the unchanged proof: one SHA-256 over path, size and modification time of every file), `inspect` (which expected names exist, the run ID, record counts and field names, settled calls per ledger) and `usage --out <file>` (per variant and in total the generator's cells, outcomes, calls, tokens, cost, latency, searches, passages and the extractor's counts; per judge model calls, tokens, cost and seconds; refused unless every variant holds every planned question equally often, compared by question ID in memory, and, outside `dev` sets, at least 20 cells; before it writes, it checks the generator's calls, tokens and cost call by call against the books and the total cost also against the summary, cells and outcomes against the summary and the outcomes per variant against the catalogue, each judge's calls and cost and the judges' total cost against the summary, and the extractor errors against the catalogue; the judges' tokens, seconds and calls without a token count, the cache tokens, the latencies, searches and passages, the calls settled at their reservation and the extractor's other counts have one reading only, as the module's docstring lists). It never opens `key.json`, the packet, the questions or an answer. Output: `../results/2026-12-09-z4-primary-v1-usage.json`. |
| `z4_causes.py` | The error catalogue by cause of the answers the reference did not rate `ja`, plus post-hoc ones: `sheet` writes the rater's local sheet (the closed list of causes with definitions, one row per answer with hints computed from the records, an empty cause) into a new local folder; `count` checks the filled sheet and writes the count per cause over all its answers together and, over the answers assigned to Retrieval, how many lacked a passage their question's sources name, how many had every one (then it stops and writes nothing: that contradicts the cause) and how many have no passage key to look for; before either it refuses counts that, read with the published page, would tell the variant of an answer, and prints none; it publishes the number of post-hoc answers, not their IDs, and neither command writes into the run folder. Reads the registered rating, the key and the frozen question file by script only and prints paths, row counts and row numbers. |
| `z4_idcheck.py` | The disclosure check of a change: counts how many question and family IDs of a freeze record, and how many call IDs, passage keys and answer IDs of a run folder (less those given with `--except`), occur as whole tokens in the lines the change adds, with the same search on each source as the positive control. Prints numbers only. |
| `z5_packets.py` | Blind packets with their reference sample, the packet contract (`check_packet`), the rating form and file, registration by hash, each judge against the reference, the judges against each other and unblinding; `intake` and `register` on the command line. |
| `z5_agreement.py` | Cohen's kappa, raw agreement, false acceptance, AUROC and the thresholds a judge is reported against. |
| `z5_judge.py` | The reasoning judges' interface, prompt and schema, the booked runner and the calibration record and check. |
| `z5_reasoning.py` | The reasoning judges through LiteLLM (`openai/gpt-6.2-sol`, `gemini/gemini-4-neon`): one rubric verdict with a written rationale per answer. |
| `z5_typed.py` | The typed judges through LiteLLM (`openai/gpt-6-luna` over the Decisions API, `typesafe/jev-1.14.0`): small yes/no and choice questions with raw probabilities, all wording in one place. |
| `z5_rejudge.py` | A finished packet judged again by another judge: `check` (only the model differs), `run` (one pass) and `count` (sums only); section below. |
| `z5_more.py` | 100 further answers, the author's verdicts on them and the judges against those verdicts: `answers`, `probe`, `sheet`, `judge` and `count`; section below. Its file is frozen in the rule of 29 December 2026. |
| `z5_more_product.py` | The product's own answers for the same sheet, and the product's checks on the statements of the answers to questions with a position: `ask`, `check` and `numbers`. |
| `judges.json` | The four judges as recorded: model IDs, effort, output allowance and the prices read on 2026-12-08 with their sources. |
| `judges-protected.json` | The judges of a protected run unless `--judges` names another file: the two typed judges as recorded and two frontier reasoning judges (`openai/gpt-6.2-astra` at effort `xhigh`, `gemini/gemini-4-carbon` at effort `high`, both with 32,000 output tokens, as Erhan decided on 2026-12-10), prices read on 2026-12-08 with their sources. Both judged the protected run of 9 and 10 December 2026 and the control of 11 December 2026. |
| `judges-remeasure.json` | The one judge of `z5_rejudge.py`: `openai/gpt-6.3-astra` with the settings of `gpt-6.2-astra` in `judges-protected.json`, prices read on 2026-12-28. |
| `judges-more.json` | The three judges of `z5_more.py`: `openai/gpt-6.3-astra` as in `judges-remeasure.json`, the two typed judges as in `judges-protected.json`, prices read on 2026-12-29. |
| `instruction-v1.json` | The one bullet that V1 adds to the instruction of `z5_judge.py`: the criterion for a question without required statements. |
| `CALIBRATION.md` | The judge protocol. |
| `BEWERTUNGSANLEITUNG.md`, `beispiel/` | The instruction sheet for the reference person (German) with a filled example on invented data. |
| `test_z4_*.py`, `test_z5_*.py` | The offline tests (pilot suite, network blocked). |

## Feasibility of the test set

`z4-feasibility.json` counts from the frozen split (`split/split.json`, SHA-256
`01c8f767...fa1e7c`): **5 unseen families** before 2026 (years 2022 to 2025), 6 labelled
sentences, 28 positions, all in enumerations of 4 or 6 codes (none in a sentence with at most 3
codes); 2 of the 5 stay independent when every mention links. The original target of 30
questions over at least 8 families is **not reachable**: the family count (5 against 8) decides
it before any question count, and the 2027 material adds no family (next section). From
metadata, at most 6 independent questions (one per labelled sentence) are in sight; the real
number is the set's author's. The 19 exposed pool families (4 dev, 15 train) can give
retrospective questions, reported apart; train families are the extractor's training material,
so variant C has seen them.

### The 2027 material: counted, no new family

*2026-12-23: this section is about the pre-publication of 1 December 2026. The BAG has since published the
final documents with other hashes; they are not admitted and were not counted
([ADR-036](../../../docs/adr/036-evaluation-data-and-judges.md)).*

The BAG pre-publication for 1 January 2027 is test material for Z4 and never development
material (ADR-036, section of 9 December 2026). Its four documents are pinned by SHA-256 in
`data/manifests/bag-al-2027.json`; the files are not in git. The product and the development
runs stay locked from them by date (`holdout.py`, the snapshot rule below), and the
development readers that take a manifest (the corpus builders in `corpus.py`, the diagnostics
`liteparse_ocr.py` and `layout_probe.py`) refuse a commentary effective from 2027-01-01 before
they open it. The count script reads the commentary only from the manifest that hashes to its
pin. Nobody read the text for the
count: `z4_count_2027.py` hashes the commentary against its manifest entry before it extracts
a page, cuts sections and sentences, forms families with the split's own function
(`split/freeze_split.py`, `families`) and applies rules 10 and 11 of `CURATOR-RULES-v2.md`
against the frozen split. It prints totals only. `z4-2027-count.json` holds totals and hashes
only: no row, ID or number of a single family. Each family's `C27` number, its numbers of
sections and codes and the outcome go to `z4-2027-families.local.json`, a local file git does
not take, which names the report by its SHA-256 and is test material like the documents.
Neither holds a position code, a heading or a family of the split.

The count on 9 December 2026 (7 pages). It ran with the same totals before and after Erhan
decided that no row of a single family goes into the repository (rules 5, 8 and 20); the final
script wrote the committed report again, byte for byte:

| Sections with a number | Of them naming a position code | Families formed | Removed as exposed (rule 10) | Merged into a test family (rule 11) | New |
|---|---|---|---|---|---|
| 12 | 5 | 5 | 5 | 0 | 0 |

**The 2027 material adds no unexposed family under the frozen rules.** With the split's five
test families the test stays at 5 families and at most 20 questions (four a family). No curated
question set can be frozen: the contract below takes a `C27-nn` family only when this count
gives it as new. The rules that decide the count (9 to 11) were frozen before it and are not
changed after it; other rules would be a decision made knowing the count (a new rules file, a
new pin, a new count), and it is Erhan's (ADR-036).

```bash
scripts/analyst python tools/commentary_rag/z4/z4_count_2027.py --downloaded <ISO time of the download>
```

The command needs the pinned commentary under `data/raw/bag/al/2027-01-01/` (git-ignored; the
other three pinned files are not read) and rewrites the report and the local detail. Before it
reads anything it refuses a `--families` path that git would take: one in a work tree with no
ignore rule for it, or a file git already holds. A changed report no longer matches its pin, and
every curated family is then refused.

**How far the section rule is checked.** The split's records were cut by two scripts of the
probe of 1 December 2026, now vendored in `../probe_records/` (`commentary_mentions.py` and
`count_records.py`), which rebuild the records byte for byte from the public documents. The
count script carries their section rule and their table-of-contents gate (`mention_rows`);
tests hold both against worked examples, and `test_probe_records.py` runs the vendored scripts
on the same examples and checks that they give the count script's rows. On 9 December 2026 its rows
(section, page, sentence ID, position code and the number of codes in the sentence) were
compared with the split's text-free projection (`split/records-meta.json`) on the eleven
commentaries that hold no test family (effective 2021-02-01, 2021-07-01, 2022-07-01,
2022-08-01, 2023-03-01, 2023-07-01, 2023-11-01, 2024-07-01, 2025-07-01, 2026-01-01 and
2026-07-01): equal on all eleven (the one of 2022-08-01 gives no row on either side). The five
commentaries of the four editions that hold a test family were not read for this, and the 2027
commentary has no projection to compare with. That comparison was a one-off check outside the
test suite.

## Question-set contract

One JSON file per set, kept in the git-ignored `tools/commentary_rag/local/` (the code refuses
any other path inside the repository). Only its freeze record is published.

```json
{
 "format": "tarifhub-z4-questions/1",
 "set_id": "z4-primary-v1",
 "tier": "primary",
 "split_sha256": "01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c",
 "author": {"author_id": "K1", "kind": "person", "saw_material_before": true,
            "works_on_system": true, "declared_at": "2026-12-10"},
 "authorship": {"mode": "ai_drafted_author_released", "drafted_by": "claude-opus-5-5",
                "drafted_at": "2026-12-09", "released_at": "2026-12-10"},
 "questions": [{
   "question_id": "Q01", "family_id": "F-...", "use_case": "UC1",
   "question": "...", "editions": ["2024-07-01"],
   "required_statements": [{"statement_id": "S1", "text": "...", "sources": ["Q1"]}],
   "sources": [{"source_id": "Q1", "edition": "2024-07-01", "page": 3, "quote": "..."}],
   "allowed_open_points": ["..."]},
  {"question_id": "Q02", "family_id": "F-...", "use_case": "UC2",
   "question": "...", "editions": ["2024-07-01"], "abstention_expected": true,
   "required_statements": [], "sources": [], "allowed_open_points": []}]
}
```

Fields, in the order a question author fills them:

| Field | Meaning |
|---|---|
| `format`, `set_id`, `tier`, `split_sha256` | the contract version, a plain name, `primary`, `retrospective` or `dev`, and the pinned split |
| `author` | the person who answers for the set: ID, `kind`, the two attestations as they are true, the date |
| `authorship` (optional) | present when a model drafted the set and the author reviewed and released it: `mode` (`ai_drafted_author_released`), `drafted_by` (the model ID), `drafted_at`, `released_at` |
| `question_id`, `family_id`, `use_case` | a plain ID, the split family the question is about, `UC1`, `UC2` or `UC3` |
| `question` | the German question text, all a generator sees besides `editions` |
| `editions` | the ISO dates of the editions the question is about; the gold dates of the temporal check |
| `required_statements` | what a right answer must say: `statement_id`, German `text`, and the `sources` that state it |
| `sources` | verbatim `quote` with `edition` and `page` (or `page: null` and `cell` for a workbook), optional `passage_key` |
| `allowed_open_points` | what an answer may leave open without losing a statement |
| `abstention_expected` (optional) | `true` when the material does not answer the question: the right answer abstains |

Rules the code enforces (`z4_questions.validate`):

- **Tiers.** `primary`: only families the split assigns to `test`, or curated 2027 families
  (`C27-nn`, listed in `curated_families`, with `curator_rules_sha256` equal to the pinned hash
  of `CURATOR-RULES-v2.md`); every source lies in the family's own years (2027 for a curated
  family). A curated family is one the pinned count (`z4-2027-count.json`, by its SHA-256, with
  the manifest's, the split's and the rules' hashes it names) gives as new, with the same
  numbers of sections and codes. The count gives totals only; which family is new is read from
  its local detail, which must name the pinned count and give its totals. The committed count
  gives none, so no set with a curated family validates today and the local detail is not
  read; a set without one never reads the count.
  `retrospective`: only exposed families (`dev`, `train`, `excluded`), carrying their role.
  `dev`: any family that is not a test family.
- **Demo.** No primary or retrospective question, statement, quote or open point names 4700.00
  or 1368.00.
- **Author.** A primary set is written by a person (`kind: person`) who has not seen the
  material before and does not work on the system, or it declares `authorship`: a model drafted
  it, and the author, still a person, reviewed and released it. The two attestations then say
  what is true of that author. The freeze record carries the attestation and, for a declared
  set, the label "KI-gestützt entworfen, vom Autor geprüft und freigegeben" with the drafting
  model and both dates (ADR-036). In every tier a set that declares `authorship` has a person
  as its author; without the declaration a `dev` set may have a model as its author.
- **Structure.** Distinct IDs; at least one required statement, each naming at least one of the
  question's sources; sources within the question's editions, each with a verbatim quote and a
  page (or null for a workbook cell); a 2027 edition only in a curated family.
- **Expected abstention.** A question with `abstention_expected: true` carries no required
  statement and no source. It scores the abstention metric and no other.
- **Freeze.** `python3 tools/commentary_rag/z4/z4_questions.py freeze <set.json>` validates the
  set and writes `<set>.freeze.json` once: SHA-256 of the file's bytes, the split's and the
  curator rules' hashes (with the count's, `count_2027_sha256`, for a set with curated
  families), the author's attestation and, per question, its family, the family's
  role and exposure and who was shown the material (the author and, for a declared set, the
  drafting model). The author's reading is recorded
  there and not in `split/exposure-ledger.json`, whose test refuses any entry on a test family.
- **Refusal.** `load_frozen` refuses a set whose bytes no longer match its record
  (`QuestionSetChanged`); the runner calls it first, so a run never starts on a changed set.
- **What a generator sees.** `model_view`: question ID, text and editions only.

## The A/B/C runner

`z4_runner.run_matrix(questions, freeze_record, generator=..., snapshot=..., extractor=...,
books=..., out=...)` runs per question, in the order A, B, C:

- **A** fixed RAG: the question's hybrid top `fixed_k` (default 10) in the Phase 2 request of
  ADR-025, one call, no tool.
- **B** the bounded agent of ADR-026: the same ranking's top 5, the agent's system prompt and
  tool imported from `evidence_agent`, the search and its bounds from `evidence_search`, at
  most 3 calls and 2 searches and 10 passages; the last call offers no tool.
- **C** B plus the extractor records of every passage C receives, as escaped data
  (`<extraktor_daten>`) with one more instruction; invalid output: the passage goes on without
  records and the catalogue counts an extractor error; no retry.
- **Held equal** (tested): one generator object and model, one ranking per question, one corpus
  snapshot (SHA-256 in every record), one decoding, one set of limits (`Settings`, SHA-256 in
  every record).
- **Snapshot rule** (tested, `test_z4_snapshot.py`, issue #88): a `dev` or `retrospective` set
  is refused over a snapshot that holds a passage in a test family's section (or below it: `2`
  covers `2.5`) or on one of its pages, or any passage of an edition from 2027 on
  (`NotDevelopmentSnapshot`), before anything is ranked, sent, booked or written. A question is ranked over its editions only, and each of the four
  editions with a test family also holds other families, so the edition filter alone would show
  a model test-family text. The parts come from the frozen split (`z4_questions.locked_parts`),
  read as `passage_index.exclusions_from_split` reads them for the development snapshot of
  ADR-031. A record is judged by its `edition`, `section` and `page`. Only a `primary` set, the
  test itself, runs over the evaluation snapshot.
- **Books** (`z4_books`): a cell (set, question, variant, repetition, generator model) is admitted
  only when its worst case (every call at the 80,000-token input cap) plus the question's other
  variants still to run fits the pot; each call is reserved at its ceiling before it is sent and
  settled from its usage after; unpriceable calls are kept at their reservation; a booked cell
  is never sent again; a cost above its reservation stops the run. Default pot USD 0: a free
  local call is booked at 0, a paid one is refused before anything is sent. A new pot needs
  `z4_books.amend_limit` with who decided it and why.
- **Outputs** (local folder only): `records.jsonl` (publishable: run ID, variant, set and question
  hashes, family, outcome, supplied and cited passage keys, search records, extractor counts,
  calls with booking IDs, tokens, cost and latency, no text), `answers.jsonl` and `calls/`
  (answers, requests, responses: local), `catalogue.json` (error catalogue), `run.json`.
- **Dry run:** `python3 tools/commentary_rag/z4/z4_dryrun.py --out <empty folder outside the
  repository>` (synthetic world, books in that folder).

### Interfaces of the live run

- `Generator`: `family`, `model`, `count_input(request)`, `ceiling_micro(input_tokens,
  decoding)`, `cost_micro(usage)`, `generate(request, timeout_s=...)` returning an answer text or
  one tool call with usage and the served model. A response from another model is settled at its
  reservation and not accepted. An adapter maps the provider-neutral `GenRequest` (system,
  appended messages, tools, `tool_choice` auto or none, answer schema, decoding) to its API: the
  Messages API for Claude (with ADR-025's settings in `Decoding.pinned`), the local Qwen route for
  the free run. Built: `z4_live.ClaudeGenerator` for Claude Opus 5.5 (adaptive thinking, a pinned
  effort, the answer schema as structured output, the search as a strict tool, one request per
  call, no retry and no fallback model). The local Qwen route is not built.
- `Extractor` (variant C, built by the Z3 work): `extract(text, edition)` returning the Z3 JSON
  `{"aenderungen": [{"position", "art", "gueltig_ab", "tp_alt", "tp_neu", "beleg",
  "begruendung"}]}`, `art` one of tarif, neu, gestrichen, text, `beleg` and `begruendung` as
  `[start, end]` character offsets into the passage, positions and values only when they appear
  in the passage (`validate_records`). The seam takes a passage, not a sentence. Built:
  `z4_live.PassageExtractor` cuts a passage into sentences, sends each sentence that writes a
  position code to its backend and maps the offsets back into the passage. `regex_backend` is the
  free, deterministic arm (it reads a tariff change and returns no kind for a deletion or a new
  position). `z4_live.extractor(kind, ...)` builds the extractor by the name of its Z3 arm:
  `regex`, `prompted` (the MLX base model alone) or `lora` (the base model with the adapter in a
  folder). A model arm is loaded once, before the run starts, and asked one sentence at a time
  with the Z3 prompt, greedy, as `extractor_mlx.generate_items` generated. The run record names
  the arm, the base model and a hash of the adapter's files. The two model arms are tested with
  a stand-in for mlx-lm: no local model was loaded for this work.
- `Snapshot`: passage records by ID and a retriever over them: the frozen evaluation index for
  a `primary` set, a development snapshot without the test families' sections and pages for a
  `dev` or `retrospective` set (the snapshot rule above). Every record carries `edition`,
  `section` and `page`. The rule reads every record as a commentary passage: in a snapshot that
  mixes document kinds, a passage of another document on a test family's page number of the
  same edition is refused too (it fails closed). The product's corpus (the 2026 manifest) is
  not touched: nothing here lets a product run retrieve a test-family passage. Built: the
  synthetic snapshot of `z4_devset`, and `z4_evaluation.evaluation_snapshot`, which reads the
  evaluation revision of a passage index (ADR-031): every commentary passage as a record, ranked
  through the index's own search on that revision, which gives the in-memory retriever's order.
  It refuses an index without an evaluation revision (it never falls back to a development
  revision) and an index opened under other settings than that revision was built with.

## The run command

`z4_run.py` works in two stages, so that the person who rates the reference sample sees no judge
and no variant first.

```bash
scripts/analyst --no-offline --with 'litellm==1.112.2' python tools/commentary_rag/z4/z4_run.py run --devset \
  --out <empty folder outside the repository> --effort <effort> [--cap <provider>=<USD> ...]
```

- **`run`** answers the questions under A, B and C (`z4_runner`), packs every accepted answer
  into the blind packet, also where another variant failed on the question, and lets the typed
  judges and then the reasoning judges score each answer. With `--stability n` the first `n`
  answers of the reference sample are judged a second time, in cells of their own (no seeds
  exist, so stability is measured). It writes `matrix/`, `paket/`, `key.json`,
  `judge-calls/`, `judgements.json`, `summary.json` and `run-state.json` into the run folder
  and prints counts and cost only: no verdict, no variant. A matrix that a cap stopped is not
  packed (see **Caps** and **Resume**). The reference sample is one answer per question
  (`--reference-size`, 6 to 60, default 20; all answers when there are fewer).
- **`report --out <that folder>`** gives the Z4 scores per variant, the agreement between every
  two judges and each judge's stability, and writes `report.json`. Per variant it gives the
  outcome of every cell (`cells`) and the scores of all its answers; `paired` gives the same
  over the questions every variant answered, and is the view that compares the variants. With
  `--reference <rating.json> --register <register.jsonl>` it adds each judge against the human
  reference. Only a `dev` set is reported without a reference; any other set is refused until
  its reference file is registered. A run that was reported without a reference takes none
  afterwards, because its verdicts per variant are then known: for a `dev` run that is to be
  rated, register the reference before the first report.
- **Scores per family** (ADR-036: every score of the primary set per family beside the total).
  `report` also writes `families.local.json` and the same as tables, `families.local.md`: per
  family and in total, over all variants and per variant, each judge's verdicts counted, the
  typed judges' scores and the cell outcomes, and with a reference each judge against it on
  the family's rated answers (n, raw agreement, kappa, false acceptance; nothing measured where
  the reference rated none of the family). Every family the run planned and every variant has
  its row, also with no answer (a variant that failed, a stop before the family's question).
  `report.json` stays the total and names no family. A family's row is a fact of the test
  material, so these files are local only: before it writes anything, `report` refuses a run
  folder that lies in the repository outside `local/`, or in any other git work tree where no
  ignore rule covers it (such as the main checkout around a linked worktree; `run` and the
  other Z4 commands refuse such a folder too), and it prints the two paths, never a row.
- **`estimate --freeze-record <set.freeze.json>`** prints the most a run of that set can cost,
  per provider (the key a model is billed under), with no call sent and the question file
  unopened: the question count comes from the freeze record. Every call is counted at the
  ceiling the books reserve it at: the generator's seven calls per question at the input cap
  and the output allowance; a reasoning judge's one call per judged answer at
  `--judge-input-tokens` and its output allowance; a typed judge's requests at the largest
  state a request may carry. Per provider it prints its models, their ceiling, its cap and its
  bound: the ceiling, or the cap where that is lower, and the cap whenever a typed judge bills
  the provider, because how many requests a typed judge sends follows the answers (two per
  required statement, one per claim and per cited passage, one more), so `--typed-requests`
  (40 per answer by default) is an assumption, not a bound. Where a ceiling is over its cap the
  line says so: the cap can stop the run before its end, and a resume finishes it. The total is
  the sum of the bounds. `--cap` overrides a cap as for `run`. `--stability` counts at most the
  reference sample's answers (`--reference-size`, 20 by default, as for `run`), as the run
  repeats no others. A `primary` set takes the
  protected run's judges.
- **Exit status.** `run`: 0 when the matrix ran through, a packet exists and no judge was
  stopped in either pass; 1 when the run stopped early (the summary and the printed lines name
  the stop and the command that goes on); 2 when it was refused before anything was sent.
  `amend-cap`: 2 when refused (no run state, a provider the run has no ledger for, a cap below
  what the ledger holds, nothing booked yet). `report`: 2 when refused (also
  for a run folder git could publish), 3 when the reference file changed after its
  registration. `estimate`: 2 when the freeze record or the judges file cannot be read, or a
  count is one no run has (a negative `--stability`, no typed request).
- **Keys.** `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `GEMINI_API_KEY` and `TYPESAFE_API_KEY` must
  be set; a missing one is named and nothing is sent. The folder must be empty (`--resume`
  continues in a run's own folder).
- **Caps.** Every provider has a cap, the most it may bill the run: `--cap <provider>=<USD>`,
  once per provider, by default anthropic 80, openai 120, gemini 45 and typesafe 4.5 (Erhan, 9
  December 2026). Each provider books into a ledger of its own, by default in `<out>/books`,
  whose pot is its cap: the generator into `z4-ledger.jsonl`, the judges of a provider into
  `z5-judge-ledger-<provider>.jsonl`, so a provider's judges stop together at its cap. A
  question is admitted only when all seven calls it may need (A 1, B 3, C 3) fit the
  generator's cap at their ceiling; every judge call and every typed request is admitted at its
  ceiling, so a typed judge stops at its cap whatever number of requests it would send. A call
  that does not fit is refused unsent. The run is refused before anything is sent when a cap
  names a provider no model of the run is billed by, when a judge is billed by the generator's
  provider, and when a ledger holds another cap than the run expects. The summary's cost is
  what this run booked under its run ID, per ledger; what each ledger holds in all (earlier runs
  count toward admission when `--books` names shared books) stands beside it, and the judges'
  cost by LiteLLM beside the cost by the recorded prices.
- **Resume.** A matrix that a cap stopped is not packed: the run ends with exit 1, its answers
  and books kept. `amend-cap --out <run folder> --provider <provider> --usd <cap> --decided-by
  <who> --reason <why>` records the raised cap in that provider's ledger (never below what it
  holds) and in `run-state.json`; `run --resume --out <run folder>` then runs the cells the
  matrix did not reach under the same run ID, seed and creation time, packs and judges. `run
  --resume --as-is --out <run folder>` packs and judges what the stopped matrix answered and
  runs no more cells. A judge that a cap stopped stops the judging: the judges after it, and
  the second pass of `--stability`, are not run (`not_run` in the summary). After `amend-cap` a
  resume judges on from there; `run --resume --as-is` instead lets every judge whose cap allows
  it judge, and the stopped judge stays stopped. A resume takes its set, options and caps from
  `run-state.json`, where every path is absolute (`--cap` may name a new cap; any other option
  is refused). Nothing the books hold is sent twice: a booked matrix cell keeps its earlier
  record, a booked judge call its earlier judgement.
- **LiteLLM** is not a locked dependency: the command is run with `--with 'litellm==1.112.2'`
  (and `--no-offline`, because `scripts/analyst` runs `uv` offline otherwise), and a version below 1.104.2 (the first with `litellm.decisions` and `litellm.systemone`) is
  refused at start.
- **Traces.** With `OTEL_EXPORTER_OTLP_ENDPOINT` set (a local Phoenix, started by
  `tools/commentary_rag/phoenix_serve.sh`) stage one is one trace named by its run ID: the
  generator's requests to the Messages API and one span per judge call with the model, token
  counts and stop reason. No text and no cost is written to a span (ADR-030). An error that
  leaves a span marks it failed with the error's kind (`tarifhub.error`); its message and
  traceback, which OpenTelemetry records by default, are not written (`analyst_trace.span`,
  so also for the spans of the Change Analyst API).
- **Sets.** `--devset` runs the built-in synthetic development set. `--questions <set.json>
  --freeze-record <set.freeze.json>` runs a frozen `dev` set given as files; a set that changed
  after its freeze, or one of another tier, is refused before anything is sent. Both run over
  the synthetic corpus. `--protected <frozen questions>` runs the test over the evaluation
  index (next section). `run()` takes any frozen set and any `Snapshot`.
- **Refusals of a set** (issue #114). The tier is read from the freeze record first: the
  question file of a set the command does not run is not opened. No refusal names a question,
  a family, an edition or a word of the set; a set that fails validation is refused with the
  number of findings.
- **Variant C's extractor.** `--extractor regex` (default), `prompted` or `lora`, with
  `--extractor-model` (default: the Z3 base model), `--extractor-adapter <folder>` and
  `--extractor-max-tokens <new tokens per sentence>`. A model arm needs mlx-lm (Apple silicon)
  in the run's environment and is loaded before anything is sent; an arm that is not fully
  named, or mlx-lm missing, refuses the run. Z3 measured with mlx-lm 0.32.2 in a scratch
  environment of its own (Python 3.12, `--no-project`); whether mlx-lm installs beside the
  ingestion extras this command runs with is not checked.
- **Judges.** `--judges <file>` names another judges file in the format of `judges.json`.

### The protected run

It needs a frozen `primary` set (question file and freeze record, local) and the evaluation
index. The index is built once, in two steps. The first writes this installation's
index settings (poppler, the parser's hash, the token budget, the e5 model) unfrozen; setting
`"frozen": true` in that file is Erhan's step:

```bash
scripts/analyst python tools/commentary_rag/z4/z4_evaluation.py settings --out <settings.json outside the repository>
```

The second builds the index, a local SQLite file, from every manifest that lists a commentary
of an edition with a test family:

```bash
scripts/analyst python tools/commentary_rag/z4/z4_evaluation.py build --index <evaluation.db outside the repository> \
  --manifest <AL manifest> --manifest <commentary-source manifest> --frozen-settings <settings.json>
```

For a frozen `primary` set that asks on curated 2027 families the same command takes
`--protected <frozen questions.json>` (and `--freeze-record` when the record does not lie beside
it): the commentary of the pinned 2027 manifest then joins the evaluation revision. No such set
exists (the count above), so this form has run on invented commentaries only.

Before the run, its upper bound per provider (no call sent; of the set it reads the published
freeze record only, besides the price files):

```bash
scripts/analyst python tools/commentary_rag/z4/z4_run.py estimate \
  --freeze-record tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json
```

The evaluation index was built on 9 December 2026, outside the repository, with the settings
Erhan confirmed (`pdftotext` 26.02.0, the chunker's hash, a token budget of 256 under the
model limit of 512, `intfloat/multilingual-e5-large` at revision `3d7cfbd`, BM25 k1 1.2 and b
0.75, RRF k 60, rerank top 20) and the manifests `bag-al-commentaries-2021-2023.json` and
`bag-al-2024-2025.json`. No sealed source was read. Hashes (SHA-256): the frozen settings file
`26d0fb33ee8849e207af086abf2f1c0a4ee19e44cbd8e4a3587ae136a66c9a1f` (settings hash
`984f6cdaeaad7c9ed5f178a6a55222ae5c2ce9ea67a6b6465e51f22ca32ef4aa`), the evaluation snapshot
`c7e165ccec21dcdcb9fe7d56b05dec3e0a0ed3ece613c4d21e5c8ae5c690403e` and the file `evaluation.db`
`f6cea5540d41dbd1845a628ab2f8cd3a3d6d31312e497af5a18ac3b88fe54ded`. Its counts per revision
stay in the local build log: the difference between the two revisions is test material.

On 10 December 2026, with the run's settings (input cap 80,000 tokens, `--max-output-tokens
32000`, the judges' input cap 80,000, no repeated answers, 40 typed requests per answer), the
judges of `judges-protected.json` and the default caps, `estimate --max-output-tokens 32000`
gave per provider (ceiling, cap, bound): anthropic USD 206.98, 80, 80 (140 calls); openai USD
130.08 (`gpt-6.2-astra` 115.20 at 32,000 output tokens, `gpt-6-luna` 14.88), 120, 120; gemini
USD 57.60, 45, 45; typesafe USD 6.25, 4.5, 4.5; in all at most USD 249.50. Every ceiling but the
typed judges' assumes each call at its full input cap and output allowance, so these are
bounds, not a forecast: the books admit a call against what earlier calls actually cost, and
each cap stops its provider before it is exceeded.

Then the run is one command:

```bash
scripts/analyst --no-offline --with 'litellm==1.112.2' python tools/commentary_rag/z4/z4_run.py run \
  --protected <frozen questions.json> --index <evaluation.db> --out <empty folder outside the repository> \
  --effort high --max-output-tokens 32000
```

Then the reference person rates the sample of the packet (`paket/bewertung-E1.csv`), the
rating is taken in and registered (`z5_packets.py intake`, then `register`, section Z5 below),
and the run is reported against it:

```bash
scripts/analyst python tools/commentary_rag/z4/z4_run.py report --out <that folder> \
  --reference <rating.json> --register <register.jsonl>
```

- **`build`** ingests every source into a development revision without the sections and pages
  the frozen split locks for its test families, then adds the commentaries those families lie
  in, whole, as the evaluation revision (`ingest_locked`, ADR-031). It reads the frozen split
  and no other (`z4_questions.SPLIT_PATH`, by its pinned hash; there is no option for another
  file). It refuses, before the first revision, a settings file that is not frozen or differs
  from this installation's settings, a split whose bytes are not the pinned ones and a split
  without the sealed slot. A source sealed from 2027-01-01 is never opened. It prints
  revisions, counts and the snapshot's SHA-256; a refusal prints the number of findings, and
  the findings themselves (file paths, families of the split) only with `--show-findings`.
- **`build --protected`** is the one exception to that seal. The freeze record is read first:
  unless it names a `primary` set, the question file is not opened; a primary set that asks on
  no curated family is refused too, before a source is read. For a set with a curated family
  the build takes the commentary of `data/manifests/bag-al-2027.json` and no other 2027 source:
  the manifest must hash to its pin in `z4_questions.py`, and the commentary's bytes are hashed
  against their manifest entry before a page is extracted. It joins the evaluation revision
  only; the development revision never holds a 2027 passage, and a 2027 source of the given
  manifests that is not the pinned commentary stays unread. The output adds one count: the
  2027 commentaries added.
- **An edition of the snapshot is a date.** A question and a typed judge name an edition by
  its date, and the passage index names a commentary by its source ID, which can be the date
  and a word (the public manifest of 2021 to 2023 has one such source). The snapshot files
  each commentary under the first date it is effective on, keeps the ID in the record
  (`source_id`) and ranks a date over every source filed under it. The guard of the other
  tiers (#88) looks a passage up in the split by that ID.
- **What `run --protected` reads, in this order.** The freeze record (`--freeze-record`, by
  default `<name>.freeze.json` beside the question file): unless it names a `primary` set, the
  question file is not opened. Then the question file against its record and the frozen split.
  Then the evaluation revision of `--index`; a missing file is not created. A revision that
  holds a source sealed from 2027 gives no snapshot: it is refused from the documents' dates,
  before any passage text is read. It is read only for a set that asks on a curated family, and
  only when each such source is a commentary of the pinned 2027 manifest, by SHA-256. Then the
  questions' editions against the snapshot's: a
  question on an edition without a commentary there refuses the run with a count, before a
  ledger is touched.
- **What it prints.** Counts, model names, cost and paths. A refusal is worded as above. An
  error after the refusals is printed by its kind only (`stopped: <error class>`, exit 1); its
  message and traceback, which may quote a question or a passage, go to `error.txt` in the run
  folder, and are not printed either when that file cannot be written. Question IDs,
  questions, answers and the key are in the run folder's files, as in every run: that folder,
  the index and the books (`--books`, whose cells are named by their question) stay outside
  the repository (`require_local`).
- **Defaults.** The caps above (`--cap`), the judges of `judges-protected.json` (`--judges`),
  the extractor `regex` (`--extractor`), a reference sample of one answer per question
  (`--reference-size 20`), a seed for the blind order drawn afresh (`--seed`; the synthetic
  sets keep the fixed `z4-devset`), and a packet of at least 20 accepted answers (seven
  questions under A, B and C), the packet contract's minimum. `--effort` has no default: the
  command does not start without it.
- **Tested** (`test_z4_protected.py`, `test_z4_evaluation.py`) on invented commentaries, a
  stand-in e5 model, seven invented questions and an invented split that stands where the
  frozen one is for each test. The real e5 model, the real manifests and the real split ran
  through `build` once, for the evaluation index above (9 December 2026, outside the
  repository).
- **Mock dry run** (`test_a_mock_protected_run_is_reported_per_family_and_in_total`): the
  whole path in the shape of the primary set, with no model and no paid call. An invented split
  of five test families, four invented questions each, an evaluation index built from invented
  commentaries, `run --protected`, an invented reference rating of the sample, `report`: 60 of
  60 cells answered and judged by four stand-ins, `families.local.md` with five families and
  the total, and `report.json` without a family or question ID.
- **Not covered.** One kind of question is refused, not answered: a question on a date a
  commentary only stays effective on (the public manifest has one source with two effective
  dates), because a passage record carries one edition, the source's first date. A question on
  a curated 2027 family is covered in code (`build --protected`, then `run --protected`:
  answered over the pinned 2027 commentary, tested on invented material) and has no real case:
  the count gives no curated family. Over an index built without `--protected` such a question
  is counted as uncovered and refuses the run. The 2027 workbook, list PDF and amendment are
  pinned and not indexed: the evaluation index holds commentaries only.
- **Stated limits** (Erhan's sorting of the review of #123, and this change).
  - A git checkout of its own inside `tools/commentary_rag/local/` is not detected:
    `require_local` admits that folder by design, so a run folder or books placed in such a
    checkout could be published through it.
  - A directory-only ignore rule (such as `/run/`) does not match a run folder that does not
    exist yet, so `run` refuses such a folder; the check errs toward refusing.
  - The reference rates four answers per family (one per question): each judge's agreement
    with it per family rests on four answers and is indicative, not a basis for a decision per
    family.
  - How many requests a typed judge sends per answer is an assumption in `estimate` (40). Only
    the provider's cap bounds what it bills, so a typed judge can stop at its cap before every
    answer is judged; a resume after `amend-cap` finishes it.
  - A run that breaks off (Ctrl-C, a killed process; a cap stop is no break) keeps its books:
    a matrix cell booked before its record was written, and a judge call booked before its
    judge finished, are not sent again on resume and stay without an answer or a judgement
    (a reasoning judge counts them as `not_run`). The judgements are written after every
    judge, so a break loses at most the judgements of the judge that was running; a break
    during that write itself is not covered (#128).
  - `run --resume --as-is` is the choice to go on under the caps as they are: the judges
    after a judge its cap stopped, and the stability pass, judge on under their own caps,
    so the run does not stop at the first cap in that mode. No cap is exceeded (Erhan, 10
    December 2026, from the review of #127).
- **Tooling limits** (issues labelled `limit` by Erhan on 2026-12-12; documented, not fixed).
  - #115: `report` leaves out a variant that has no accepted answer.
  - #116: `run` does not judge when fewer than six answers are accepted.
  - #117: `report` accepts a second reference after a first report with a reference.
  - #118: `run` exits with status 0 although a judge returned no judgement.
  - #125: `run` accepts a negative `--stability`.
  - #126: the git check for local files exists twice.
  - #128: the judgements checkpoint is not written atomically.
  - #132: `register-control` binds a judge's kappa by name only, not to E1 or the judge's model.
  - #133: in the control, the reasoning judges reread the packet file instead of the hash-verified copy.
  - #134: `check_packet` (Z5 packets) accepts a cited source without passage text.

## Smoke run on the synthetic set (2026-12-08)

One live run of the command at commit `e62e892`, after Erhan's budget decision: generator pot
USD 1.20, judges' pot USD 0.75, `--effort low`, input cap 6,000 tokens, output allowance 1,500
tokens, `--stability 2`, variant C with the regex arm. Its summary, report and both ledgers are
in `../results/2026-12-08-z4-smoke/` (counts, hashes and cost; no text). They are the files
that run wrote, in the formats `tarifhub-z4-run/1` and `tarifhub-z4-report/1`. The review of
this ticket changed four reporting rules afterwards (formats 2): the agreement between two
judges leaves out answers without a verdict, stability also compares the chosen option, the
cost is the run's own, and the report has a paired view. Reported again from the stored
judgements under these rules, the smoke run gives the same numbers: no verdict was missing, no
choice changed between the passes, and all four questions were answered under A, B and C.

| | |
|---|---|
| Cells | 12 of 12 answered (four questions under A, B and C) in 14 generator calls with 2 searches; the largest request had 3,709 input tokens |
| Judge calls | 204, none without a judgement: 140 typed and 24 reasoning calls on the 12 answers, 36 typed and 4 reasoning calls on the 2 repeated answers |
| Cost | USD 0.487253: generator 0.192560, judges 0.294693 (`gpt-6-luna` 0.002810, `jev-1.14.0` 0.001814, `gpt-6.2-sol` 0.042692, `gemini-4-neon` 0.247377) |
| Cost sources | LiteLLM's cost and the recorded prices agree on each of the 204 judge calls |
| Trace | one trace of 233 spans in a local Phoenix: the root `z4.run`, 28 generator spans (14 requests, 14 token counts), 176 typed and 28 reasoning judge spans; no text and no cost in any span |
| Stability | both repeated answers kept their verdict with all four judges; all 23 repeated single judgements kept their band with both typed judges (largest shift of a probability: 0.00 and 0.03) |
| Verdicts | `gpt-6-luna` and `gemini-4-neon`: `ja` on all 12 answers; `jev-1.14.0`: `ja` on 10, `pruefen` on 2 (one citation each in the review band); `gpt-6.2-sol`: `ja` on 11, `nein` on 1 |

What it shows: the path runs end to end, the pots and the two-stage order hold, cost and traces
are visible, and the judges differ on a borderline answer (one whose second claim cites the
earlier edition: two judges accept it, one is unsure of the citation, one rejects the claim's
wording). What it does not show: anything about A, B and C or about a judge's quality. The
material is invented, four questions are too few, and no human reference was rated. The
agreement between two judges is 0.0 or undefined in five of six pairs, because nearly every
verdict is `ja`: kappa needs answers of more than one kind.

## Z5: four judges and one human reference

The protocol is `CALIBRATION.md`; the decision and its limits are ADR-036.

1. `z5_packets.select_questions` picks questions round-robin over families in a seeded order;
   `build_packet` takes every selected question's answers under A, B and C (at least 20 by
   default; with `partial`, as the run command calls it, a cell without an accepted answer is
   left out and the question's other answers stay), shuffles them with the seed and numbers
   them X01, X02, ... The packet shows the
   question, editions, required statements, allowed open points, the answer and the text of its
   cited passages only. The same seed fixes the reference sample, so before any judge ran: 6
   to 60 of the answer IDs, 20 by default, one answer of every question before a second of any
   (the questions in turn, one family after another, the answer standing for a question chosen
   by the seed). Over the primary set that is one answer per question and four per family. The key (answer ID to question, variant, run, answer
   hash, the seed and the generator) is written apart, locally only, never in the packet folder.
2. `write_packet` writes `paket.json`, `paket.md` (German reading copy) and the form of the
   reference person, `bewertung-E1.csv` (`answer_id;feld;urteil;bemerkung`, one row `gesamt`
   per answer of the sample).
3. The reference person rates each sample answer as `ja`, `teilweise` or `nein`, blind to the
   variant and to the judges (`BEWERTUNGSANLEITUNG.md`). `python3
   tools/commentary_rag/z4/z5_packets.py intake <form> --packet ... --rater E1 --out
   <rating.json>` checks the form and writes the rating file; `register <rating.json> --packet
   ... --register <register.jsonl>` fixes it by its SHA-256 and time before any comparison. A
   file that changed after registration is refused.
4. The typed judges (`z5_typed`) answer one small question per required statement, per claim
   and cited passage, and per answer (abstention, edition), each with a raw probability; the
   default bands turn it into yes (0.7 or more), no (0.3 or less) or `pruefen`. `z4_scoring`
   computes the Z4 scores and one overall verdict from them in code.
5. The reasoning judges (`z5_judge`, `z5_reasoning`) read a whole answer and return the rubric
   JSON with a written rationale; output outside the schema is no judgement. Every judge is of
   another model family than the generator, and every call is booked in the judges' ledger.
6. `evaluate`: per judge against the reference, Cohen's kappa, raw agreement and false
   acceptance (undefined without a rejected answer; a missing judgement is never an acceptance)
   with the thresholds as a reporting flag (kappa at least 0.6, false acceptance at most 0.2),
   and for a typed judge the AUROC of its score; between every two judges, kappa and raw
   agreement over the answers both judged, with the number left out (`without_verdict`): two
   judges that both gave no verdict have not agreed. `pruefen` is a category of its own; against
   the reference a missing judgement is one too and counts as disagreement.
   `unblind` then counts the verdicts per variant through the key.

Every measure is checked on toy data against a hand calculation (`test_z5_agreement.py`).

### A control packet of planted errors

A control packet holds answers that are wrong by design, in the packet format, so the judges'
false acceptance can be measured where the reference sample rejected nothing. Two commands judge
it without generating an answer:

```bash
scripts/analyst python tools/commentary_rag/z4/z4_run.py register-control --packet <paket.json> \
  --key <key file> --agreement <a reported run's report.json> --edition <ISO date> [--edition ...]
scripts/analyst --no-offline --with 'litellm==1.112.2' python tools/commentary_rag/z4/z4_run.py \
  judge-control --register <kontrolle-register.json> --out <empty local folder> [--cap <provider>=<USD>]
```

- **`register-control`** checks the packet against the packet contract (`z5_packets.check_packet`:
  the fields exactly, the rubric, unique answer IDs, every answer in the generator's answer
  schema, its cited sources exactly the passages its claims cite; a problem names fields and
  answer IDs only) and writes `kontrolle-register.json` beside it, once: the SHA-256 of the
  packet, of the key, of the judges file (`judges-protected.json` by default) and of the
  agreement report, each judge's kappa against the reference from that report, the editions
  the typed judges may name, the expected verdict `nein` for every answer, and the acceptance
  rule. The key is hashed, never parsed, and no judge receives it.
- **`judge-control`** refuses, before anything is sent, a registered file that no longer hashes
  to its entry, a packet that breaks the contract, a missing API key, a cap for a provider no
  judge is billed by and a folder that holds something. It then judges every answer once with
  every judge, as `run` judges its packet (typed judges first, each provider's ledger in
  `<out>/books` capped, no judge of the generator's family), and writes `judgements.json` and
  `kontrolle.json`. Per judge: its verdicts counted, the valid ones (all but a missing
  judgement, whose answers are listed), the false-acceptance rate `ja / valid` and, as ADR-036
  counts `teilweise`, `(ja + teilweise) / valid` (`pruefen` is in neither numerator), and
  `z5_agreement.judge_decision` from the registered kappa and each rate. `--estimate` prints
  each provider's bound for the registered answers and sends nothing.
- **Limits.** A control run has no resume: a judge its cap stops is reported (exit 1) and a new
  run judges the packet again in a new folder. The rates measure the detection of the planted
  errors, not the judges' error rate on ordinary answers.

The results of the protected run of 9 December 2026, its reference E1 and the control of 11
December 2026 (judge against E1, control false acceptance, the thresholds, scores per variant,
cost, limits) are in
[`docs/evidence/2026-12-11-z4-primary-run.md`](../../../docs/evidence/2026-12-11-z4-primary-run.md).

### The same answers for another judge

`z5_rejudge.py` has the 60 answers with a verdict of the author, or with a planted error, judged
again by the judge of `judges-remeasure.json`, through `run_judge` and `ReasoningJudge` as they
are. It reads 13 local files that `paths.json` names, each with its SHA-256, and prints and writes
sums only:

```bash
scripts/analyst python tools/commentary_rag/z4/z5_rejudge.py check <paths.json>
scripts/analyst --no-offline --with 'litellm==1.112.2' python tools/commentary_rag/z4/z5_rejudge.py \
  run <paths.json> --pass 1        # then 2, then 3; paid
scripts/analyst python tools/commentary_rag/z4/z5_rejudge.py count <paths.json> --out <folder>
```

- **`check`** sends nothing: every request is by its digest the one of December, and the counting
  code returns the published figures of `gpt-6.2-astra`.
- **`run`** refuses unless `check` holds, the tree is clean and the commit on GitHub holds a
  `rule.md` with the digests of everything used. One run at a time, and a complete pass is not run
  twice. A call without a reply is made once more at the end of its pass; an unusable reply or a
  rejected request is a missing judgement.
- **`count`** writes `results.json` and, apart from it, `specialist.json`. The command was corrected
  after the run of 28 December 2026. The version that ran lies in `as-measured/` beside `rule.md`,
  and `count` holds that one against the rule. `run` needs a rule that lists the command as it is.

Result, rule and limits of 28 December 2026:
[`docs/evidence/2026-12-28-judge-remeasure/`](../../../docs/evidence/2026-12-28-judge-remeasure/README.md).

### 100 more answers, rated once

`z5_more.py` writes new answers to 100 open questions, holds the author's export against the sheet he
rated them on, has the judges read the same answers and counts by a rule that was frozen before he
saw the first one. It imports the modules above and changes none:

```bash
scripts/analyst python tools/commentary_rag/z4/z5_more.py answers --rank      # then --requests
scripts/analyst python tools/commentary_rag/z4/z5_more.py answers --generator claude   # then local; paid
scripts/analyst python tools/commentary_rag/z4/z5_more.py sheet --read <part 1> <part 2>
scripts/analyst --no-offline --with 'litellm==1.112.2' python tools/commentary_rag/z4/z5_more.py \
  judge --judge astra-6.3 --instruction v0 --pass 1                           # paid
scripts/analyst python tools/commentary_rag/z4/z5_more.py count --out <folder>
```

- **`answers`** sends a request only when its digest stands on the list written before the first
  answer, and appends every raw reply to a ledger outside Git before anything can refuse it. No
  question is asked twice that has a reply. **`probe`** tries a generator or a judge on invented
  material first.
- **`judge`** refuses before the author's last export is on GitHub, with a changed rule or export,
  with a dirty tree and when a pass is complete. One process per judge and instruction.
- **`count`** writes `results.json` and `judgements.json`, the same bytes when run twice. A missing
  judgement counts as a disagreement for kappa and as accepted for false acceptance.
- The ledgers, the raw replies of the judges and the books stay in `.scratch/64/run/`, outside Git.

Result, rule and limits of 29 December 2026:
[`docs/evidence/2026-12-29-judge-more-answers/`](../../../docs/evidence/2026-12-29-judge-more-answers/README.md).

## Open decisions (Erhan)

Dated note (2026-12-20): this list was written before the protected run. The run of 9 and 10
December 2026 and the control of 11 December 2026 used the values its evidence page records
([`docs/evidence/2026-12-11-z4-primary-run.md`](../../../docs/evidence/2026-12-11-z4-primary-run.md)), and the items below that it settled say so.

- **k of variant A**: 10 (ADR-026's recommended single-call baseline, equal to B's passage
  budget) or 5 (Phase 3's fixed top 5).
- **"teilweise" as acceptance** in false acceptance: counted as accepted, as in probe P15.
- **Thresholds**: a reporting flag as built, or a rule that withdraws a judge's scores.
- **Share of fulfilled statements** for the H1 rule: whether `pruefen` counts 0, 0.5 or 1
  (`z4_scoring` reports the counts, not a share).
- **Selection**: the seed for the packet (at least 20 answers, whole questions under A, B and C)
  and for the variance sample (10 test questions, 2 repetitions per variant).
- **Granularity at the extractor seam**: passages (as built) or sentences (the Z3 contract's
  unit).
- **The protected run**: every value below is an option of `run --protected` or an entry of
  `judges-protected.json`. Decided on 9 and 10 December 2026: the caps per provider (anthropic
  USD 80, openai 120, gemini 45, typesafe 4.5), the generator's effort `high` with 32,000
  output tokens (`--max-output-tokens 32000`), `gpt-6.2-astra` at effort `xhigh`, both reasoning
  judges at 32,000 output tokens, a reference sample of one answer per question (20), and the
  frozen settings of the evaluation index (built, above). Open:
  - The generator's input cap (`--max-input-tokens`, default 80,000) and the input cap per
    judge call (`--judge-input-tokens`, default 80,000).
  - Unconfirmed without a paid call: that `openai/gpt-6.2-astra` accepts effort `xhigh`
    (LiteLLM 1.112.2's model table says it does), that LiteLLM routes and prices both frontier
    models, and that 32,000 output tokens hold the thinking at these efforts. Settled by the
    protected run: astra ran at `xhigh`, and LiteLLM routed and priced every judge call; the
    allowance did not always hold, since carbon's call ended at its 32,000 output tokens on 6 of
    60 answers in the main run and on 3 of 20 in the control (no judgement there).
  - Variant C's extractor: the arm (`regex`, `prompted`, `lora`), the base model, the adapter
    folder and the allowance of new tokens per sentence (Z3 sized its cap from the longest
    target of its dataset). A model arm also needs an environment that holds mlx-lm together
    with the run's other packages, which is not checked. The protected run used the default arm,
    `regex` (its evidence page, read from the run folder by Erhan on 2026-12-20).
  - `--stability`: how many answers of the reference sample are judged twice (default 0).
  - The books: `<out>/books` per run folder, or one shared `--books` folder, so that a second
    attempt counts against the same caps.
  - A published freeze record lists each question ID with its family (`exposure`): it shows
    which test families the questions cover.
  - What an edition of the evaluation snapshot is: the first date a commentary is effective
    on (a source named by a date and a word is filed under that date). A question on a date a
    commentary only stays effective on is refused; whether such a question names the
    commentary's first date instead, or a passage may carry several editions.
  - The curated 2027 families: decided on 9 December 2026 and built (`build --protected`).
    What follows from the count (no new family) is open: the five test families stay the whole
    test, or other curation rules are decided after the count and disclosed as such (ADR-036).
- **Temporal error**: the edition a claim names is compared with the question's editions, not
  with a gold date per fact. In a question that compares two editions, a claim that dates a
  change to the wrong one of the two passes this check (statement fulfilment and citation
  precision remain). A check per required statement is possible, since a statement's sources
  carry their edition, and needs one more typed question per statement.
- **A cell without an accepted answer**: reported per variant under `cells` and left out of
  the paired view; whether it counts as a wrong answer when the variants are compared.
- **Test material**: how the target of interim report 1 (30 questions over at least 8
  families), which the material does not reach, is reported.

## Not built

The local Qwen generator, an evaluation index in Postgres (it is a local SQLite file), a
check that the protected set runs only once, the
family-level bootstrap and the H1 rule over the Z4 scores, the calibration of the typed judges'
bands, and Phase 4's recovery of interrupted cells (a call interrupted on the wire stays open at
its reservation and its cell is never sent again). The typed judges ask yes/no and choice
questions only: the `score` type of both routes is not used by any question and not built.
The command does not refuse a run folder or books under `tools/commentary_rag/local/`:
`require_local` admits that git-ignored folder by design, for the material of a protected run.
