# Shared split by change family and year (Z1, Z3, Z4)

One split serves the retrieval evaluation (Z1), the change extractor (Z3) and the answer
evaluation (Z4). It is frozen with SHA-256 before any further Z3 training and before the first Z1
or Z4 test run (feasibility specification of 2026-12-02, "Gemeinsame Regeln"). Everything it is
built from is vendored in this folder: building, freezing and verifying it reads no BAG document,
no model and no network.

| File | What it is |
|---|---|
| `freeze_split.py` | The script, Python standard library only: `vendor`, `build`, `freeze`, `verify`. |
| `records-meta.json` | Input: a text-free projection of the probe records of 1 December 2026 (`finetune-probe/derived/records.json`, SHA-256 `f7055d01...`: public BAG commentaries 2021 to 2026, labels derived from the workbook diff). One row per sentence and code: edition, section heading, page, sentence ID, code, codes in the sentence, edition pair, labelled or not. No sentence text. |
| `exposure-ledger.json` | The exposure ledger. `original` is the P01 ledger of 2026-12-01 (`expositionsbuch.json`, SHA-256 `0ca4ffa1...`), untouched; `entries` continue it. Append new exposures here. |
| `split.json` | The split: the rule, the input hashes, every family with its years, exposure status and role, the reserved 2027 slot, counts per role and a sensitivity check. |
| `freeze.json` | The freeze record: SHA-256 of `split.json`, of the script and of the projection, the upstream pins and the reproduction check. |
| `test_split_freeze.py` | Recomputes the hashes, rebuilds the split from the vendored inputs and checks the rule. |

## Rule

Fixed, with the seed `tarifhub-shared-split-v1`, before the first run. The script holds the same
rule (`RULE`, copied into `split.json`); the freeze record pins the script's SHA-256.

1. **Family, the unit of the split.** As in P01: commentary sections (`edition|section heading`)
   that name a common position code in a sentence with at most 3 codes form one family
   (connected components; enumerations do not link). A family keeps all its editions and years
   together, so no year of a family can land in another role. Family ID: `F-` and the first 12
   hex characters of the SHA-256 of its sorted section keys joined by newlines.
2. **Pool.** A family with a section from a 2026 commentary, or with a record that names 4700.00
   or 1368.00 (the demo positions), is `excluded`. The 2026 commentaries are exposed through the
   D, E and P4 cases and the demo and are no test source.
3. **Exposure.** A pool family is exposed when one of its sections holds a sentence that the ledger
   lists (Z3 smoke test, Z3 spike, model-selection dev set). Otherwise it is "unexposed per ledger".
4. **Test, the primary holdout.** Every pool family that is unexposed per ledger is `test`,
   assigned before any other role. No exposed family enters the test, the 18 families of the Z3
   spike included (Erhan's decision of 2026-12-02). This version has no retrospective test tier.
5. **Dev and train.** m(f) is the number of distinct labelled positions (edition pair, code) of a
   family in sentences with at most 3 codes. The dev target T is 20% of the sum of m over the
   exposed pool families, rounded up. The exposed pool families are ranked by the SHA-256 of
   `tarifhub-shared-split-v1|<family ID>` (hex, ascending). Walking that ranking, a family with
   m(f) > 0 joins `dev` if the dev total stays at or below T; the walk ends when dev holds T. A
   family larger than T therefore stays in train. Every other exposed pool family is `train`.
6. **Sealed 2027.** The BAG pre-publication for 1 January 2027 appears only as a reserved test
   slot, "sealed-2027: to be curated by an independent curator under frozen rules after Erhan's
   decision", without counts or family names. Nothing of it was opened for this split.
   **How the slot is read since 9 December 2026** (ADR-036): the words stay, because the split
   is frozen. The slot reserves every edition from 2027-01-01 as test material for Z4, never
   development material. "Sealed" still holds for the product and for every development run,
   which stay locked from it by date (below). "An independent curator" is read as the procedure
   of `z4/CURATOR-RULES-v2.md`: a script counts first, a model drafts the questions, Erhan
   reviews, corrects, releases and freezes them. The count of that day gives the material no
   new family (`z4/z4-2027-count.json`, counts only), so the slot adds nothing to the test.

The build refuses inputs whose pins differ, any record dated after 2026, and inputs that do not
reproduce P01's counts (35 families, 11 excluded, 24 in the pool, 19 exposed, 5 unexposed; 18, 5
and 3 pool families touched by the Z3 spike, the smoke test and the dev set) or the ledger's own.

## Result

Frozen on 2026-12-02 at 15:51:40 UTC. `split.json` SHA-256:
`01c8f767473fe89994a57cd65c19ab1fe2d69d378b11b4cf52d17f3fc8fa1e7c` (three builds in separate
processes with different hash seeds and working directories, byte-identical).

| Role | Families | With labels | Positions | Of them in sentences with at most 3 codes | Labelled sentences | Years |
|---|---|---|---|---|---|---|
| `test`, primary holdout | 5 | 5 | 28 | 0 | 6 | 2022, 2023, 2024, 2025 |
| `dev` | 4 | 4 | 15 | 10 (the target) | 12 | 2022, 2025 |
| `train` | 15 | 10 | 114 | 39 | 65 | 2021 to 2025 |
| `excluded` | 11 | 10 | 180 | 19 | 48 | 2021, 2023 to 2026 |
| `sealed-2027` | reserved slot | | | | | |

What follows from it:

- The five test families hold only enumeration sentences (4 or 6 codes each). Under the stricter
  family rule (every mention links), 2 of them stay independent and unexposed
  (`sensitivity` in `split.json`).
- Z4's target of 30 questions over at least 8 families cannot be met from the test families
  alone, and the 2027 material adds no family (count of 9 December 2026, rule 6): the target is
  not reached.
- The three families of the model-selection dev set (P13) are `train`. Their sentences may now
  be trained on, so dev checks after this freeze use the `dev` families.
- The largest family (22 of the 49 positions in sentences with at most 3 codes) is larger than
  the dev target and is `train`.

## Use of each role

- `test`: the Z3 test and the primary Z4 questions, together with the curated 2027 material once
  it exists. Never training, dev, prompt or retrieval tuning, model selection, OCR fixtures or a
  development snapshot of the passage index (Z1 indexes these sections only for the final
  retrieval under frozen settings). The Z4 questions are written by a person who has not seen the
  material. Showing a test family's text to a model or a person before the test is an exposure:
  append it to the ledger and tell Erhan.
- `dev`: Z3 development (stopping, prompt, template and decoding checks).
- `train`: the Z3 training records, primarily sentences with at most 3 codes.
- `excluded`: no role in this split. Already exposed through the 2026 material, never a test
  source and not Z3 training (outside P01's pool); a release for training needs Erhan's decision
  and a new split version.
- Z1 and Z4 development may use any family that is not `test`. A retrospective Z4 question
  (exposed material, reported separately) carries its family's role.

## Enforcement in the Change Analyst

The product (the Change Analyst API, its briefs, corpus, edition import, product index and the documents it
serves) enforces this split through `tools/commentary_rag/holdout.py`. The evaluation tools (run_eval, the Z3
and Z4 runners, training_inventory) read test material by design and do not use it. The Z4 runner has its
own rule for the runs that are not the test: a `dev` or `retrospective` question set is refused over a
snapshot that holds a passage of a test family's section or page (`z4_runner.NotDevelopmentSnapshot`,
`z4/README.md`, "Snapshot rule").

- The lock is read from `split.json` whenever it is needed, after its bytes are checked against the SHA-256
  that `freeze.json` pins; a missing, unreadable or changed split stops the request.
- Editions: every edition that holds a test family is locked, and every edition from 2027-01-01 (the
  reserved slot `sealed-2027`).
- Documents: the documents of those test editions are locked by SHA-256 together with all their effective
  dates, as the two committed commentary manifests list them (their bytes are pinned in `holdout.py`).
  Since Round 7 (2026-12-05) the pinned documents and intake records are closed to a fixed point before any
  product manifest is bound (`holdout.lock`): a pinned document effective on a locked date (a test
  edition's, a date already locked this way, or one in the sealed slot) is protected and every other date
  it is effective on is locked, until neither changes, in any order of the listing. For
  each product manifest, before any document is opened, the lock also protects by SHA-256 every document the
  manifest lists under a locked date (a test edition or the sealed slot), every commentary whose verified
  intake record states a locked effective date, and every commentary no verified intake record admits
  (below). An edition that lists a protected document is locked as a whole and its documents are protected
  in turn; a protected supporting document of the manifest, which every import verifies, locks every
  edition. The lock repeats this until neither the protected documents nor the locked editions change, in
  any order of the entries (`Lock.within`). An edition is locked because it lists a locked document, not
  because a locked commentary's record names its date: a commentary that a product manifest lists under a
  test edition does not lock the other dates its record states (the documents of the two committed
  commentary manifests do, as above). So the sealed slot's documents are covered by hash as far as a
  manifest or an intake record relates them to 2027; a document nothing relates to 2027 is locked by date
  only.
- Intake records (since Round 6, 2026-12-05): a commentary, an edition's or a supporting one, is admitted
  only on a verified intake record, an entry of a `commentary_sources` manifest whose bytes
  `holdout.DOCUMENTS` pins (today `data/manifests/bag-al-commentaries-2021-2023.json` and, since
  2026-12-06, `data/manifests/bag-al-commentaries-2026.json`) naming its SHA-256
  with every effective date it applies from. Since Round 7 a record counts only when its own `title` states
  exactly its `effective_dates` (read as below): a record whose title states another date, one that cannot
  be read, none, or that has no title, admits nothing (its dates still lock, above), and a pinned date that
  is no calendar date stops the request. It is admitted when such a record names its exact bytes,
  states the date the manifest lists it under, and, where its entry declares a `title`, states exactly the
  dates that title states. Any other commentary is withheld: no product operation fetches, hashes or opens
  it, and every edition that lists it is locked (409 "Fassung gesperrt", naming the missing record). That
  covers a commentary without a record, a record for other bytes, a record without the listed date, a
  record that disagrees with the entry's title and an entry title whose dates cannot be read. An AL manifest
  that lists a commentary is no record of it, and a record file changed without its new pin stops the
  request (503). The decision is made from the approved snapshot's entries and the pinned records alone and
  reaches provisioning, the import's child process, the original-file endpoint, the product index, the
  corpus, the brief and the replay of stored output.
- Readiness of the real documents: since 2026-12-06 the two 2026 commentaries the product manifests list
  (`bag-al.json`, `bag-al-start.json`) each have a verified intake record, in
  `data/manifests/bag-al-commentaries-2026.json`, pinned in `holdout.DOCUMENTS` by its SHA-256. A record
  states the SHA-256 of the BAG's file, its one effective date (1 January 2026, 1 July 2026), its title,
  which names exactly that date, and its source URL. Erhan approved both as curator on 2026-12-06. The
  SHA-256 of each downloaded file was recomputed for its record; title, date and URL are those `bag-al.json`
  has listed since the manifest was made, and no text of either PDF was read to make a record. Both
  families are `excluded` (rule 2), not `test`, and both dates lie before the sealed slot, so the records
  admit the two commentaries and lock nothing: both editions are served, provisioning imports the edition
  of 1 January 2026 and the page imports that of 1 July 2026. Until 2026-12-06 no record existed, both
  editions were locked and provisioning stopped before it fetched or read anything ("the frozen holdout
  locks every edition it lists"). To admit another commentary, a curator records its BAG publication
  (SHA-256, every effective date, title and source URL) in a `commentary_sources` manifest that is
  committed and pinned in `holdout.DOCUMENTS` by its SHA-256 through a reviewed change. Nothing in the
  product creates or edits a record. The Round 6 tests verify the rule with synthetic documents and
  records only; two guards read the committed records' metadata against the product manifests.
- Effective dates: a commentary title's effective dates are every date it names, written ("1. Juli 2026")
  or numeric ("01.07.2026"), except the decision date ("vom <Datum> per"), the dates inside its
  publication reference in the forms the committed titles write it ("(AS 2026 336 vom 24. Juni 2026)",
  "(AS 2021 885 und 886, Nr. 203 vom 17. Dezember 2021)") and the number of the annex it comments
  ("Anhang 3"), so an incidental 2027 publication date locks nothing. A title whose dates cannot all be
  read has no date set, and its commentary is withheld: a date that is not a calendar date, or, since
  Round 7, anything left once those parts are read that holds a digit, a month written out or abbreviated
  or a spelled-out year (an allow-list: "per 1. und 15. Juli 2026", "ab 01 / 01 / 27", a date in a
  parenthesis of another form). A commentary's dates are those its intake
  record states: its entry's `title` can withhold it, never add a date or take one away. The brief, the
  comparison summary, the product index and a run's record carry every effective date (`effective_dates`),
  so a later read is judged by each. A commentary whose own title, read for a brief or an agent run, states
  an effective date its record does not, or a date that cannot be read, is refused (409 "Brief verweigert")
  before a brief or a model request is made from it (the corpus has read it by then; the product index does
  not compare the two titles). Since Round 7 an agent run over a persisted comparison makes the same check
  (`holdout.Lock.states`) on each commentary it searches in the comparison's index revision, against the
  title the run's corpus read from its bytes or, for a commentary the manifest in force no longer lists,
  the title the index read from its checked bytes when it indexed it, before it reads a passage or calls
  a model. A commentary of which no title is known (none on its first page, or none kept) is refused on
  both paths: nothing could be checked.
- Snapshot: each product operation (a brief, an agent run, a question, an import job and its child,
  provisioning) approves the manifest once (`holdout.approve`: the split first, then one read of the
  manifest's bytes, the lock bound to that parse) and reads everything after its check from that approval.
  The edition comparison takes the approved parse; the one step that reads the manifest by its path again,
  the import's child process (`--manifest-sha256`), refuses other bytes than approved before any document
  is read; after a failed child the job hashes the file once more, parsing nothing, only to name the
  failure. Startup checks its
  start selection against the full manifest's lock and entries before it fetches or opens anything.
  Since Round 7 every original-file route (the file, a page's word boxes and image, a workbook's row) and
  the import's footnote reader consume the very bytes they checked: read once, hashed and then served or
  parsed from memory (poppler reads them on its standard input), never the file opened again by its path
  and never a cache keyed by path, size and time; a page image is cached only as rendered from checked
  bytes.
- Identity: a stored comparison, an index revision and a recorded answer are judged by the SHA-256 of the
  documents they were built from. When a corrected manifest moves a document to a locked edition, an
  artifact built from it earlier under a permitted date is refused or withheld, while its replacement and
  unrelated permitted artifacts stay usable.
- Saved comparisons and recorded answers are served or replayed only when the source documents their own
  record names are permitted by the active lock; a comparison or answer whose record names none, or one that
  cannot be checked, is not served. A commentary among those sources also needs a verified intake record
  that states each date the stored record names; without one the comparison or answer is not served
  ("unverifiable"). Since Round 7 a run's record also says whether the run could read each commentary's
  title dates (`title_dates`); a recorded answer whose record says it could not is not replayed
  ("unverifiable"). A record written before Round 7 says nothing: it is replayed only when the title the
  brief's corpus reads now from the same checked bytes states no date the commentary's intake record does
  not (`holdout.Lock.states`), else it is unverifiable too. Import jobs record no documents and are
  filtered by edition date only;
  they hold counts, section keys and editions, no document text. Since Round 6 a failed job records only a
  code of a fixed catalogue and safe facts, and every route shows a job through one allow-list, also a job
  stored earlier with raw text (its stored row is not rewritten). The product index decides what to withdraw
  from passage metadata alone, and its reads select only the passages of permitted documents. Since Round 7
  it decides which documents to read from their SHA-256 and dates alone (`PassageIndex.held`), reads the
  page rows of permitted documents only, and stores a page's status as a fixed code, never a heading's
  words (a row an earlier index stored with them is read as its code). A document's title (text of its
  first page) is selected only for a document a caller has admitted (`PassageIndex.titles`), never with
  the metadata a revision's documents are judged by.

## Continuing the ledger

Append one entry to `entries` in `exposure-ledger.json` for every run that shows a model or a
question author pre-2026 commentary text: `at`, `event` ("exposure"), `run`, and the
`sentence_ids` or `sections` it showed. The test fails when such an entry names a sentence or a
section of a test family. Only a new split version may change a role.

## Reproduce

```bash
python3 -I tools/commentary_rag/split/freeze_split.py verify
UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv" uv run --project services/ingestion \
  --frozen --extra ai --extra dev --extra trace python -m pytest tools/commentary_rag/split -q
```

`vendor` needs the probe records and the P01 ledger from outside the repository and was run once;
`build`, `freeze` and `verify` read only this folder.

## Limits

- Families come from position mentions with a heuristic section assignment (P01), not from a
  domain annotation.
- Exposure is what the ledger records: model runs on pre-2026 commentary sentences. "Unexposed per
  ledger" is not a proof that nobody has read the text.
- The repository's Phase 4 training inventory (`results/2026-11-23-training-inventory.json`)
  groups families by codes or named projects; it is not this split's unit.
- An intake record is verified by its pin alone: a reviewed change commits the `commentary_sources`
  manifest and pins its bytes in `holdout.DOCUMENTS`; the format carries no verifier or evidence field. The
  one record file pinned today was written for the Phase 4 training measurement (#68). A record whose title
  and dates agree but both miss an effective date of its publication still admits the commentary to the
  original-file endpoint and the product index; only a brief or an agent run compares the document's own
  title with the record, after reading it, and refuses it then.
- Kind (open, Round 7): only an entry the product manifest declares as `commentary_pdf` needs an intake
  record. A commentary that a manifest lists under another kind (a full list or an amendment PDF, a
  handbook) is admitted on its listed date alone; binding that role to committed metadata waits for the
  owner's decision which metadata records a non-commentary document.
- An index database built before Round 7 kept no title for a product commentary, and a document row is
  reused by its SHA-256 at every later ingest: there, an agent run over a persisted comparison whose
  commentary the manifest in force no longer lists is refused (no title to check) until the index is
  built in a new database.
- The closure runs from documents to the editions that list them: a commentary that a product manifest
  lists only under a locked edition does not lock the other dates its record states (the documents of the
  two committed commentary manifests do).
