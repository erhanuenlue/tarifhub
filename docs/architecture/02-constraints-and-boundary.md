# Constraints and inherited base

<!-- page-navigation-top:start -->

Previous: [1. Introduction and goals](01-introduction-and-goals.md) · [Contents](../index.md) · Next: [3. Context and scope](03-context-and-scope.md)

<!-- page-navigation-top:end -->

This chapter names the frame of the project work and the rules it had to keep. It then says what was taken over from an earlier platform, the inherited base, where the boundary to the project work lies, and how a reader checks that boundary. No other chapter describes the inherited base.

## Frame

TarifHub's Change Analyst is an individual project in the module CAS AI Engineering, to be submitted on 8 January 2027. It has one author, Erhan. He builds the system, approves the commentary sentences the product page shows, and rates answers; his ratings are the reference against which the model judges are measured ([ADR-036](../adr/036-evaluation-data-and-judges.md)). That one person holds all three roles limits what the evidence can show, and each chapter says so where it matters.

The project work does not start from nothing. It is built on the platform submitted on 3 July 2026, the inherited base (commit 530f850). This documentation describes only the project work. The inherited base appears in this chapter, once, as what was taken over.

## Constraints

The project work keeps the rules below. Each has a section in [chapter 8](08-crosscutting-concepts.md) that says where the code enforces it.

| Constraint | What it means | Where to read |
|---|---|---|
| The invariant | No AI computes or mutates a billing value at serve time. A model may only run before a record is frozen, on fields that are no billing value, and in functions that explain or search and never alter a value. | [`AGENTS.md`](../../AGENTS.md); [chapter 8](08-crosscutting-concepts.md#no-model-on-the-value-path) |
| The freeze line | Some paths are closed to every change: the code that freezes and versions a record and writes its audit trail ([`services/ingestion/src/tarifhub_ingest/versioning/`](../../services/ingestion/src/tarifhub_ingest/versioning/) and [`services/ingestion/src/tarifhub_ingest/audit/`](../../services/ingestion/src/tarifhub_ingest/audit/)), every applied migration under [`db/migrations/`](../../db/migrations/), and the two boundary tests `test_determinism_boundary.py` and `test_serving_boundary.py`. The project work changed none of them; the dated import, for example, was built without touching the audit module ([ADR-021](../adr/021-al-manifest-import.md)). | [`AGENTS.md`](../../AGENTS.md) |
| Development data apart from frozen and protected data | What is used to build and tune is kept apart from what is used to test. A frozen split by family decides it, a lock keeps test material out of the product and out of every recorded development run and development index, and the edition of 1 January 2027 is reserved as test material. What this rule does not undo stands in [chapter 11, "Limits of the evidence"](11-risks-and-limits.md#limits-of-the-evidence): text of two of the five test sections stood in tracked code before the split was frozen. | [ADR-036](../adr/036-evaluation-data-and-judges.md), [ADR-031](../adr/031-passage-index.md); [chapter 8](08-crosscutting-concepts.md#development-frozen-and-protected-data) |
| Keys only local | A key of a model provider lives in a local env file that Git ignores. No key is committed, and the documentation gives variable names only. | [environment variables](../agents/environment.md); [chapter 8](08-crosscutting-concepts.md#keys-and-loopback) |
| Native processes | The Change Analyst runs as native processes on one Mac, on the loopback address. Natively the local model uses the Mac's GPU ([ADR-030](../adr/030-change-analyst-api.md), addendum of 13 December 2026). | [chapter 7](07-deployment-view.md) |
| Every paid run in its books | A call to a paid model that goes through the books is counted, reserved at its ceiling and settled in a ledger with a fixed limit, before and after it is sent. A paid run needs the author's budget decision first. One exception is recorded: the paid checks of the comparison page stand in no ledger; their cost is read from the run records. | [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-028](../adr/028-phase4-books.md); [chapter 8](08-crosscutting-concepts.md#books-and-spending-protection) |
| Public sources only | The Change Analyst reads public documents of the BAG, each pinned by its SHA-256 in a manifest. The originals are not committed to the repository on GitHub. | [ADR-021](../adr/021-al-manifest-import.md); [chapter 3](03-context-and-scope.md#bag-sources) |
| One machine | Everything was built and measured on one Mac with an M1 Pro ([ADR-030](../adr/030-change-analyst-api.md), Consequences). Times measured there say nothing about other hardware. | [chapter 7](07-deployment-view.md) |

## Inherited base

**The boundary.** The inherited base is the commit `530f8501a288f8e99cb7480ace326d42bef9a9c8` of 3 July 2026. The project work is the range `530f850..main`: every commit after it, so everything that was added or changed since.

**What was taken over,** as [`ABGRENZUNG.md`](../../ABGRENZUNG.md) names it:

- [`services/ingestion/`](../../services/ingestion/): the import of the Analysenliste from one file and of the Spezialitätenliste (the list of reimbursed medicines), the AI mapping before the freeze (`ai_map`), and frozen, versioned records with a hash;
- [`services/serving/`](../../services/serving/): the read API (REST and FHIR R4) with a reference date and a comparison of versions, the rule-based explanation without a language model, and the semantic search over the tariff data (pgvector, the e5 embedder);
- [`services/mcp/`](../../services/mcp/): the MCP server with read-only tools;
- [`services/intelligence/`](../../services/intelligence/): TarifIQ, rule checks without a language model;
- `apps/`: the console TarifGuard and two placeholders;
- `db/`: the database schema;
- [`tools/search_eval/`](../../tools/search_eval/): the evaluation of the semantic search.

The semantic search over the tariff data and the MCP server are inherited base, also where later commits in their folders show maintenance or small additions.

**What is project work inside these folders.** Two folders of the base hold project work beside what was taken over: [`services/ingestion/`](../../services/ingestion/) gained the import of dated editions from a manifest and the edition comparison, and [`apps/tarifguard/`](../../apps/tarifguard/) gained the page `/change-analyst` with its sub-pages. Everything else of the project work lies in folders the base does not have: [`tools/commentary_rag/`](../../tools/commentary_rag/), [`data/manifests/`](../../data/manifests/), the two notebooks [`notebooks/ai-pipeline/`](../../notebooks/ai-pipeline/) and [`notebooks/z6-change-analyst/`](../../notebooks/z6-change-analyst/), and the two experiments in [`experiments/`](../../experiments/). [`ABGRENZUNG.md`](../../ABGRENZUNG.md) maps every folder and module to one side of the boundary.

**Rules of the base that the project work keeps:**

- **The invariant.** No AI computes or mutates a billing value at serve time.
- **One seam for a language model inside the services.** Inside the services a client of a language model is allowed in one place only, the mapping before the freeze. The project work therefore keeps its language models outside the services, in [`tools/commentary_rag/`](../../tools/commentary_rag/).
- **Frozen records.** A record is frozen with a version and a hash and never rewritten; an update is a new version. The Change Analyst reads these records and writes tariff values only through the base's own import and freeze.
- **One store.** PostgreSQL with pgvector is the store of the platform, mirrored in SQLite for offline use. The passage index of the project work follows it and adds no separate vector database.
- **The decimal contract.** A tariff value is read from a workbook cell by one fixed rule. The Change Analyst shows a cell's stored text beside the value after that rule.
- **One error format.** Every refusal of an API is an RFC 7807 problem. The Change Analyst's API follows it.
- **The scope of the console.** The console has a fixed set of surfaces. The project work adds one, the Change Analyst page, by a decision of its own ([ADR-030](../adr/030-change-analyst-api.md)).

Where a later chapter names a part of the base that the project work uses, for example the tariff store or the console, it marks it in a few words as part of the inherited base and says nothing more about it.

## How to check the boundary

A reader can check the boundary with Git. The commands need the history, so they run in a clone of the repository on GitHub; a folder handed in as a copy does not carry this history. All of them were run for this chapter on 27 December 2026.

```bash
git clone https://github.com/erhanuenlue/tarifhub.git
cd tarifhub

# The boundary commit and its date: prints 530f8501a288f8e99cb7480ace326d42bef9a9c8 2026-07-03
git log -1 --date=short --format='%H %ad' 530f850

# The boundary lies on main: prints the sentence only if 530f850 is an ancestor of main
git merge-base --is-ancestor 530f850 main && echo "530f850 is an ancestor of main"

# The project work, step by step: every commit on main after the boundary
git log --oneline --first-parent 530f850..main

# A folder of the project work does not exist at the boundary: prints nothing
git ls-tree --name-only 530f850 tools/commentary_rag

# What the project work added or changed in one folder of the base, here the import service
git diff --stat --no-renames --diff-filter=AM 530f850..main -- services/ingestion

# The file as it stood at the boundary, to compare with today's
git show 530f850:services/ingestion/src/tarifhub_ingest/ingestion/pipeline.py | head
```

[`ABGRENZUNG.md`](../../ABGRENZUNG.md) holds the mapping per folder and module, derived from Git, with the command that checks it against a commit. This chapter repeats none of its counts: they change with every commit.

## Sources

- The boundary and the mapping per folder and module: [`ABGRENZUNG.md`](../../ABGRENZUNG.md)
- The invariant, the freeze line and the hard rules: [`AGENTS.md`](../../AGENTS.md)
- Steps of the project work with their pull requests and commits: [CAS AI Engineering: the steps of the project work](../agents/cas-ai-engineering.md)
- Decisions named in this chapter: [ADR-021](../adr/021-al-manifest-import.md), [ADR-026](../adr/026-commentary-evidence-search.md), [ADR-028](../adr/028-phase4-books.md), [ADR-030](../adr/030-change-analyst-api.md), [ADR-031](../adr/031-passage-index.md), [ADR-036](../adr/036-evaluation-data-and-judges.md)

<!-- page-navigation-end:start -->

Previous: [1. Introduction and goals](01-introduction-and-goals.md) · [Contents](../index.md) · Next: [3. Context and scope](03-context-and-scope.md)

<!-- page-navigation-end:end -->
