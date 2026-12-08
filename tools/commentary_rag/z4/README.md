# Z4 answer evaluation and Z5 rating: prepared, not run

This folder prepares the end-to-end answer evaluation (Z4) and its blind human rating with a
calibrated judge (Z5) of the Change Analyst, as specified in the feasibility specification of
2026-12-02 (`SPEZIFIKATIONEN.md`, Z4 and Z5). Everything here is tested offline with synthetic
data and scripted stand-ins. **No live run took place, no model was called, no money was spent.**
A live run needs a generator adapter, a pot and Erhan's decisions listed at the end.

## Files

| File | What it is |
|---|---|
| `z4_feasibility.py`, `z4-feasibility.json` | How many unseen test families and questions the frozen split supplies without the sealed 2027 material (metadata only). |
| `z4_questions.py` | The question-set contract, its validation against the frozen split, the freeze record and the refusal of a changed set; `validate` and `freeze` on the command line. |
| `CURATOR-RULES.md` | The frozen rules an independent curator follows to write test questions from the sealed 2027 material, after Erhan's decision. Not applied. SHA-256 pinned in `z4_questions.py`. |
| `z4_books.py` | Z4's own books: `results/z4-ledger.jsonl` (judge: `results/z5-judge-ledger.jsonl`), a configurable pot pinned in the ledger, USD 0 by default. |
| `z4_runner.py` | The A/B/C runner with the `Generator` and `Extractor` interfaces. |
| `z4_dryrun.py` | The dry run: the runner end to end on a synthetic world with a scripted generator and extractor. |
| `z5_packets.py` | Blind packets, rating forms, rating files, registration by hash, rater agreement, consensus, judge metrics and unblinding; `intake` and `register` on the command line. |
| `z5_agreement.py` | Cohen's kappa, raw agreement, consensus with adjudication, judge against consensus, false acceptance, the frozen judge rule. |
| `z5_judge.py` | The judge interface, its booked runner and the calibration record and check. |
| `CALIBRATION.md` | The judge calibration protocol. |
| `BEWERTUNGSANLEITUNG.md`, `beispiel/` | The instruction sheet for the second rater (German) with a filled example on invented data. |
| `test_z4_*.py`, `test_z5_*.py` | The offline tests (pilot suite, network blocked). |

## Feasibility of the test set

`z4-feasibility.json` counts from the frozen split (`split/split.json`, SHA-256
`01c8f767...fa1e7c`): **5 unseen families** before 2026 (years 2022 to 2025), 6 labelled
sentences, 28 positions, all in enumerations of 4 or 6 codes (none in a sentence with at most 3
codes); 2 of the 5 stay independent when every mention links. The original target of 30
questions over at least 8 families is **not reachable without the sealed 2027 material**: the
family count (5 against 8) decides it before any question count. From metadata, at most 6
independent questions (one per labelled sentence) are in sight; the real number is the
independent author's. The rest needs the curated 2027 material (`CURATOR-RULES.md`) or the
amendment for the lecturer drafted with the split. The 19 exposed pool families (4 dev, 15
train) can give retrospective questions, reported apart; train families are the extractor's
training material, so variant C has seen them.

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
  (`C27-nn`, listed in `curated_families`, with `curator_rules_sha256` equal to the pinned
  hash); every source lies in the family's own years (2027 for a curated family).
  `retrospective`: only exposed families (`dev`, `train`, `excluded`), carrying their role.
  `dev`: any family that is not a test family.
- **Demo.** No primary or retrospective question, statement, quote or open point names 4700.00
  or 1368.00.
- **Author.** A primary set is written by a person (`kind: person`) who has not seen the
  material before and does not work on the system, or it declares `authorship`: a model drafted
  it, and the author, still a person, reviewed and released it. The two attestations then say
  what is true of that author. The freeze record carries the attestation and, for a declared
  set, the label "KI-gestützt entworfen, vom Autor geprüft und freigegeben" with the drafting
  model and both dates (ADR-036).
- **Structure.** Distinct IDs; at least one required statement, each naming at least one of the
  question's sources; sources within the question's editions, each with a verbatim quote and a
  page (or null for a workbook cell); a 2027 edition only in a curated family.
- **Expected abstention.** A question with `abstention_expected: true` carries no required
  statement and no source. It scores the abstention metric and no other.
- **Freeze.** `python3 tools/commentary_rag/z4/z4_questions.py freeze <set.json>` validates the
  set and writes `<set>.freeze.json` once: SHA-256 of the file's bytes, the split's and the
  curator rules' hashes, the author's attestation and, per question, its family, the family's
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
  covers `2.5`) or on one of its pages (`NotDevelopmentSnapshot`), before anything is ranked,
  sent, booked or written. A question is ranked over its editions only, and each of the four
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

### Interfaces for the live run (not built here)

- `Generator`: `family`, `model`, `count_input(request)`, `ceiling_micro(input_tokens,
  decoding)`, `cost_micro(usage)`, `generate(request, timeout_s=...)` returning an answer text or
  one tool call with usage and the served model. A response from another model is settled at its
  reservation and not accepted. An adapter maps the provider-neutral `GenRequest` (system,
  appended messages, tools, `tool_choice` auto or none, answer schema, decoding) to its API: the
  Messages API for Claude (with ADR-025's settings in `Decoding.pinned`), the local Qwen route for
  the free run.
- `Extractor` (variant C, built by the Z3 work): `extract(text, edition)` returning the Z3 JSON
  `{"aenderungen": [{"position", "art", "gueltig_ab", "tp_alt", "tp_neu", "beleg",
  "begruendung"}]}`, `art` one of tarif, neu, gestrichen, text, `beleg` and `begruendung` as
  `[start, end]` character offsets into the passage, positions and values only when they appear
  in the passage (`validate_records`). The seam takes a passage, not a sentence.
- `Snapshot`: passage records by ID and a retriever over them: the frozen evaluation index for
  a `primary` set, a development snapshot without the test families' sections and pages for a
  `dev` or `retrospective` set (the snapshot rule above). Every record carries `edition`,
  `section` and `page`. The rule reads every record as a commentary passage: in a snapshot that
  mixes document kinds, a passage of another document on a test family's page number of the
  same edition is refused too (it fails closed). The product's corpus (the 2026 manifest) is
  not touched: nothing here lets a product run retrieve a test-family passage.

## Z5: blind rating

1. `z5_packets.select_questions` picks questions round-robin over families in a seeded order;
   `build_packet` takes every selected question's answers under A, B and C (at least 20),
   shuffles them with the seed and numbers them X01, X02, ... The packet shows the question,
   editions, required statements, allowed open points, the answer and the text of its cited
   passages only. The key (answer ID to question, variant, run, answer hash, the seed and the
   generator) is written apart, locally only, never in the packet folder.
2. `write_packet` writes `paket.json`, `paket.md` (German reading copy) and one form per rater,
   `bewertung-R1.csv` and `bewertung-R2.csv` (`answer_id;feld;urteil;bemerkung`, one row per
   required statement, `zitate` and `gesamt`).
3. Each person rates independently (`BEWERTUNGSANLEITUNG.md`, about 1.5 to 2 hours for 20
   answers). `python3 tools/commentary_rag/z4/z5_packets.py intake <form> --packet ... --rater
   R2 --out <rating.json>` checks the form (every field once, valid codes) and writes the rating
   file; `register <rating.json> --packet ... --register <register.jsonl>` fixes it by its
   SHA-256 and time before any reconciliation.
4. `evaluate`: kappa and raw agreement between the raters per field group; the consensus, where
   every disagreement needs a documented adjudication (`tarifhub-z5-adjudication/1`, Erhan or a
   third person, with a reason), otherwise the evaluation is refused; with the judge's
   judgements, kappa and raw agreement against the consensus (a missing judgement counts as its
   own category) and false acceptance (undefined without a human-rejected answer; a missing
   judgement is never an acceptance) with the frozen rule (kappa at least 0.6, false acceptance
   at most 0.2). `unblind` then counts the consensus per variant through the key.
5. The judge (`z5_judge`, protocol in `CALIBRATION.md`): another model family than the
   generator, the same rubric JSON as the raters, invalid output counted as no judgement, every
   call booked in its own ledger (USD 0 by default).

Every measure is checked on toy data against a hand calculation (`test_z5_agreement.py`).

## Open decisions (Erhan)

- **k of variant A**: 10 (ADR-026's recommended single-call baseline, equal to B's passage
  budget) or 5 (Phase 3's fixed top 5).
- **"teilweise" as acceptance** in false acceptance: counted as accepted, as in probe P15.
- **Unit of kappa**: the overall verdict per answer as the primary measure; statements and
  citation support reported beside it.
- **Share of fulfilled statements** for the H1 rule: whether "teilweise" counts 0, 0.5 or 1
  (`unblind` reports the counts, not a share).
- **Selection**: the seed for the packet (at least 20 answers, whole questions under A, B and C)
  and for the variance sample (10 test questions, 2 repetitions per variant).
- **Granularity at the extractor seam**: passages (as built) or sentences (the Z3 contract's
  unit).
- **Test material**: the 2027 release for an independent curator and the amendment for the
  lecturer; who writes the questions; who rates second; who adjudicates.

## Not built

The live adapters (Claude, local Qwen), the evaluation index snapshot, the scoring of the Z4
metrics (statement fulfilment, citation recall and precision, temporal error, abstention) with
the family-level bootstrap and the H1 rule, and Phase 4's recovery of interrupted cells (a call
interrupted on the wire stays open at its reservation and its cell is never sent again).
