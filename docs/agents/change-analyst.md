# Change Analyst: commands for agents

Read this before you test or start the Change Analyst: `tools/commentary_rag/` and the console pages under `/change-analyst`,
both started natively. It holds only the commands that cannot be guessed. The full reference is
`tools/commentary_rag/README.md`; the decisions are ADR-029 (change brief), ADR-030 (API), ADR-033 (local models),
ADR-035 (edition import) and ADR-037 (the answer built by code). Variable names are in `environment.md`.

## Test and lint

Run both from the repository root. Each checkout has its own editable installation in `~/.local/share/tarifhub/venvs/<folder>-<hash>`.
The hash is the first eight hex digits of SHA-256 over the absolute checkout path. Set `TARIFHUB_VENV_ROOT`
to override the parent directory. Keep the environment outside `$TMPDIR`, where macOS can remove unused
files after three days, and outside `~/Documents`, where sync can offload files. A fresh installation
needs the uv cache or network access. To rebuild explicitly run `scripts/analyst repair`.

```bash
scripts/analyst python -m pytest tools/commentary_rag -n 4 --dist loadfile -q
uvx ruff check --config services/ingestion/pyproject.toml tools/commentary_rag
```

- The suite needs `--extra trace` beside `--extra ai` and `--extra dev` (the helper installs all three):
  `test_analyst_api.py` imports OpenTelemetry, which only that extra installs.
- `-n 4 --dist loadfile` (pytest-xdist) runs the suite in four worker processes; a test file stays whole in one worker. CI
  does the same on three runners with a third of the files each (`commentary-tests`). Without the two options the same
  tests run in one process. An environment built before 25 December 2026 answers `unrecognized arguments: -n`: run
  `scripts/analyst repair` once.
- The run stops before the first test when the `anthropic` client, `pytest-socket` or poppler's `pdftotext` is missing.
  Each test runs with Python sockets blocked (Unix sockets excepted), in every worker process.
- CI (the required check `commentary-rag`) fails when a part failed, on any skipped test and on any `test_*.py` under
  `tools/commentary_rag` that ran no test. Check the same locally with `-rs --junitxml=<file>` and read the suite attributes.

## Start

The API, the console and the local model run as native processes.

### Before you start

- poppler: tested is 26.02.0. `brew install poppler` installs a newer one (26.12.0 on 27 December 2026). Answers are the same with it, but the stored search data belong to 26.02.0, so the page reports the result of the simple search as «nicht ermittelt». The tested version comes from conda-forge; these lines were tried on a Mac with Apple silicon and put it into a folder of its own:

  ```bash
  mkdir -p ~/.local/share/tarifhub/poppler
  curl -fsSL https://micro.mamba.pm/api/micromamba/osx-arm64/latest | tar -xj -C ~/.local/share/tarifhub/poppler bin/micromamba
  ~/.local/share/tarifhub/poppler/bin/micromamba create -y -r ~/.local/share/tarifhub/poppler/root -p ~/.local/share/tarifhub/poppler/env -c conda-forge poppler=26.02.0
  export PATH="$HOME/.local/share/tarifhub/poppler/env/bin:$PATH"
  pdftotext -v
  ```

  The last line has to print `pdftotext version 26.02.0`. `scripts/analyst` finds this folder by itself; the `export` is for the other commands of this terminal. On Linux the file is `linux-64` (x86-64) or `linux-aarch64` (ARM, not tried) in place of `osx-arm64`.
- The API calls `pdfinfo`, `pdftotext -bbox` and `pdftoppm` and does not check for
  them before it calls them. Without `pdftotext` a brief answers 409 "Brief verweigert" ("pdftotext not found: install
  poppler") and the test suite does not start; without `pdftoppm` a page image answers 503 "Darstellung nicht
  verfügbar"; without `pdfinfo` a page request fails with a server error.
- [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.11 or newer, and Node.js 22 with npm 10.
- Ollama, running (`brew install ollama` installs it and `brew services start ollama` starts it in the background; the app from ollama.com does the same while it is open; without a running Ollama the models cannot be fetched), and two models, each pulled once. For the section reading of
  every import, on both routes (2.5 GB): `ollama pull qwen3:4b-instruct-2507-q4_K_M`. For the agent, the model order and the
  comparison page of route A below (6.6 GB): `ollama pull qwen3.5:9b-q4_K_M`; `ollama list` shows it with the ID
  `56671c2ab938`. Optional integrity check of the first: `ls ~/.ollama/models/blobs | grep 85e4a5b7` shows the blob
  `sha256-85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9`, and
  `shasum -a 256 ~/.ollama/models/blobs/sha256-85e4a5b7b8ef0e48af0e8658f5aaab9c2324c76c1641493f4d1e25fce54b18b9`
  prints the digest the file name carries. ADR-033 pins it as `85e4a5b7…8b9`: compare the first eight and the last
  three characters.
- Memory and download, measured on a MacBook Pro with M1 Pro and 32 GB; a smaller machine was not tested. The API holds
  about 3.8 GB for its search model, and the local language model needs its own memory beside it. To download are 2.5 GB
  and 6.6 GB for the two Ollama models, 2.1 GB for the search model (multilingual-e5-large), and the packages of Python and
  Node.js (about 0.8 GB and 0.5 GB on the disk). The BAG originals are 24 MB. The folder handed in already holds the seven
  files the product reads, so only a handbook of 0.5 MB is fetched; a clone from GitHub fetches all eight.
- Other systems: on Ubuntu 24.04 (x86_64) these parts ran: mock mode, the download, the import of January, the API with
  the stored runs, and the notebook in `notebooks/z6-change-analyst/`. The search model, the import of July and the answers
  of a model were not tried there. On Windows the API and the console were not tried: mock mode needs only Node.js (in
  PowerShell change into `apps/tarifguard` first), and the API needs WSL 2 with this folder inside its Linux file system.
  On a Mac the Python installs need Apple silicon and macOS 14 or newer (the locked PyTorch has no package for Intel or an older macOS); the LoRA experiment needs Apple silicon too.

### Steps

From a fresh clone: run the steps in this order, the first three in one terminal from the repository root. The times
were measured on two fresh clones on 2026-12-12 (macOS, Apple silicon, uv and npm caches warm, a fast connection).

Step 1, both databases as SQLite files: the tariff records and the store (comparisons, briefs, import jobs, passage index).
Without these lines `scripts/analyst` takes the same two files; a value already set in your terminal is used.

```bash
export TARIFHUB_DB_URL="${TARIFHUB_DB_URL-sqlite:///$HOME/.local/share/tarifhub/tarifhub-al.db}"
export TARIFHUB_ANALYST_STORE_URL="${TARIFHUB_ANALYST_STORE_URL-sqlite:///$HOME/.local/share/tarifhub/tarifhub-analyst-store.db}"
```

Step 2, once, without a key or a model call:

```bash
env -u ANTHROPIC_API_KEY scripts/analyst provision --start-manifest data/manifests/bag-al-start.json
```

Step 3, start the API:

```bash
scripts/analyst start
```

Step 4, in a second terminal from the repository root, the console on loopback. Then open
<http://127.0.0.1:3000/change-analyst/vergleichsarm> for the first import:

```bash
(cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
```

- Step 2 downloads exactly the documents `data/manifests/bag-al.json` pins (https on bag.admin.ch, no redirect, each
  kept only with its SHA-256) into `data/raw/`, which Git ignores; an edition the frozen holdout locks is neither
  fetched nor opened. It then fetches the pinned e5 revision into the Hugging Face cache (`HF_HOME`) and imports the
  January edition. Measured: 27 to 28 s, 8 originals (24 MB) and 9 e5 files (2.1 GB). A second run downloads nothing. The folder handed in already
  holds seven of the eight originals, so only the handbook is fetched there.
  Its record goes to `tarifhub-analyst-provision.json` in the system temp directory (`$TMPDIR` on macOS); `--record
  <file>` or `TARIFHUB_ANALYST_PROVISION_RECORD` names another file, and a target that cannot be written stops the run
  before anything is fetched.
- When step 2 cannot get an original: a download that breaks off is tried three times. The handbook 2.0
  (`data/raw/bag/al/Anh. 3_Handbuch_LA_V2.0_2026.pdf`) may be missing, because the product does not read it and the BAG's
  page lists version 2.1 only: step 2 prints a notice, names it under `absent` in its last line and goes on, and so does
  the import of July. For any of the seven other files step 2 stops and prints its path, address, reason and SHA-256: put
  a copy of the file at that path and run step 2 again, a file with another SHA-256 is refused. A handbook file with
  other bytes that cannot be replaced stops step 2 as well: remove or replace it.
- Step 3 is up in 2 to 6 s. Beside its start the API loads the search model e5 (11 s, or 34 s when the file comes from the disk) and
  answers meanwhile; from then on it holds about 3.8 GB of memory on a Mac ([measured](../evidence/2026-12-26-model-traces/README.md)). If the
  loading fails, one line in the terminal says so, everything that needs no e5 works, and the next request that needs it tries again. Step 2 also creates the empty store on a fresh installation. If either SQLite file
  is missing at start, check both URLs and repeat step 2. Existing files stay in place.
- Step 4: `next dev` listens on every interface unless `-H 127.0.0.1` keeps it on loopback. `npm ci` took 31 to 72 s
  (506 packages, 511 MB), the console then answered in 3 to 8 s. The page
  `/change-analyst/vergleichsarm` lists both editions and offers "Fassung 1. Juli 2026 importieren"; the page `/change-analyst` has no
  such button and says «Noch kein vorbereiteter Vergleich gespeichert.» with a link to it until the import is done. On the Mac named above the import of July took one and a half to two minutes. The import job reads the originals of step 2 and downloads nothing. Its section
  reading needs the local Ollama of route A, whichever route the agent uses. The steps before it (records, comparison,
  index, briefs) took 35 s; an import that begins while the API still loads e5 waits for it.
- `/search`, `/explain` and `/coding-check` of the console need the data service of the inherited base on port 8000,
  which this start does not run: `/search` then says «Die Tarifdaten sind nicht erreichbar». The Change Analyst does not
  use it.

### After an update from before 24 December 2026

The local route asks another model since then. Pull it once (`ollama pull qwen3.5:9b-q4_K_M`, 6.6 GB) and restart the API. The stored
comparison, its key and the approvals stay valid, because the section reader keeps its model.

### After an update from before 15 or before 19 December 2026

The commentary passages are cut anew into a new part of the store file: since 15 December each footnote apart, since 19 December
(brief version 5, index `analyst_index_v3`) a heading printed over two lines as one title, and a sentence that ends its page open
carried on with the next page's words. Import the edition once more:

1. Stop the API, update the code and start it again (steps 3 and 4) with the same `TARIFHUB_DB_URL` and
   `TARIFHUB_ANALYST_STORE_URL` as before.
2. On `/change-analyst/vergleichsarm`, choose «Fassung 1. Juli 2026 erneut importieren (Prüfung: nichts doppelt)», or with the API running:

```bash
curl -sS -X POST -H 'content-type: application/json' -d '{"edition": "2026-07-01"}' http://127.0.0.1:8090/api/v1/imports
curl -sS http://127.0.0.1:8090/api/v1/imports/latest
```

The import indexes January as well. It took 21 s and read no section again: the stored readings stay valid. Until then an answer
to the old comparison is refused with "Vergleich veraltet" and this command; a comparison of an earlier brief version is refused in
the same way, never mixed with the current one. The old comparison and the old index stay in the file, unused.

### Route A: a local model through Ollama (the default: no key, no cost)

The API uses it while `TARIFHUB_ANALYST_PROVIDER` is unset or `local`. It reaches Ollama at `TARIFHUB_ANALYST_OLLAMA`
(default `http://127.0.0.1:11434`) with the context size `TARIFHUB_ANALYST_NUM_CTX` (default 16384). Without a model setting it asks two
models, each for its own work:

| Work | Model without a setting | Settings of the request |
|---|---|---|
| the agent, «Modell ordnet» and the comparison page | `qwen3.5:9b-q4_K_M` | `think` false, at most 8192 output tokens, temperature 0, seed 0 |
| the section reading of an import | `qwen3:4b-instruct-2507-q4_K_M` | `/api/generate`, `think` false, at most 4096 output tokens, temperature 0, seed 0 |

- `TARIFHUB_ANALYST_AGENT_MODEL` changes the first line alone.
- `TARIFHUB_ANALYST_LOCAL_MODEL` changes both lines. It then also changes the section reader, whose name is part of the comparison key: an
  import under this setting makes a new comparison, and the approvals of the product page do not hold for it.
- `TARIFHUB_ANALYST_THINK` and `TARIFHUB_ANALYST_MAX_OUTPUT` win over the first line's settings. Any other tag is asked without `think` and
  with at most 2048 output tokens unless they are set.

Whether Ollama is up: `curl -fsS http://127.0.0.1:11434/api/version`.

**The local model, natively.** On a Mac with Apple silicon Ollama runs the model on the GPU through Metal ("Ollama
supports GPU acceleration on Apple devices via the Metal API", [Ollama: Hardware support](https://docs.ollama.com/gpu)).
To choose another model for the agent, run `ollama pull <tag>`, set `TARIFHUB_ANALYST_AGENT_MODEL=<tag>` (and
`TARIFHUB_ANALYST_NUM_CTX` when the model needs another context size) in the environment of the API process of step 3,
and restart the API. Any other tag is your own experiment.

**Why this model.** Erhan decided on 24 December 2026 to change from `qwen3:4b-instruct-2507-q4_K_M` if the larger model held four limits fixed
before the runs, and it did ([measurement](../evidence/2026-12-24-local-model-switch.md)). On a MacBook Pro with M1 Pro and 32 GB its 31
answers on the comparison page took a median of 58.2 s and at most 110.5 s with the source check and without V1b, which comes on top (added on 26 December 2026: with both checks on, one question took 83.1 s with the model not loaded and 51.1 s right after, one run each, [measurement](../evidence/2026-12-26-model-traces/README.md)); the agent step on the product page took a median of 12.8 s and at most 44.2 s. In the
one run with «Modell ordnet» it returned no complete reordering, and the page kept the fixed order. Asked once each on 26 December, it gave a complete one for 4700.00 and
none for 1368.00 and the pair ([comparison](../evidence/2026-12-26-model-order/README.md)).

When the model answers in text that does not fit the answer
schema while a tool is offered, the local adapter (`local_provider.py`) sends the request once more with the schema as
Ollama's `format`; the agent loop checks that answer as it checks any other, and an answer that still fails the checks
ends the run with the outcome `invalid_answer` and its failing checks by kind (`answer_problems`), without an answer.

### Route B: Claude through the API (your key, a dollar limit)

Start the API of step 3 with `TARIFHUB_ANALYST_PROVIDER=claude`, `TARIFHUB_ANALYST_LIMIT_USD=25` and
`ANTHROPIC_API_KEY`, the key only from your local, git-ignored env file through `scripts/analyst --env-file .env start` (passed to uv). The 25 is a ceiling, not a price:
four recorded runs, two of them with Claude, cost USD 1.0041 in all ([measured](../evidence/2026-12-26-model-traces/README.md)). Without the
key or with a limit of 0 an agent run answers 503 "Claude nicht freigegeben". The route's cost books keep the limit they
were opened with: when the setting differs from it, no model is called and the product page says «Kostengrenze geändert, die
Kostenbücher gelten noch für die alte». When the books cannot be written (a full disk, a folder without the right to write), no model
is called either: the product page says «Kostenbücher nicht beschreibbar», and a call already sent stays booked at its reservation.
The main page and the comparison page say the same sentences, under «Lauf verweigert» (status 409) or, where a line cannot be written
after a run has begun, as its end «Keine Antwort»; the API's terminal names the cause (for example `budget_changed`,
`books_unwritable`, `ledger_damaged` or `reservation_not_saved`). The
import's section reading still uses
the local section reader (`_reader()` in `analyst_api.py` always asks Ollama), so route B needs Ollama, the model
`qwen3:4b-instruct-2507-q4_K_M` and the network.
A larger reader for the import on this route is built and switched off: [below](#the-reviewed-reader-of-the-import-built-switched-off).

Set the limit with the comparison page in mind. Before one attempt there is sent, its worst case must fit the limit: three calls
of USD 1.4784 each, USD 4.4352 together (`CONDITIONS["agent"].calls` times `_ceiling` at `MAX_INPUT_TOKENS`, `evidence_agent.py`),
beside everything the route's books hold already. With less, the attempt ends as `refused` with `admission_budget`, nothing is
sent, and both pages say «Lauf verweigert: Kostengrenze erreicht: kein weiterer Modellaufruf.» A question whose answer is lost to thinking is asked a second time, and that attempt needs the same room again. All of a
question's time together, the wait for an earlier run, the attempts and the checks, is 870 seconds from its arrival (`QUESTION_S`,
`analyst_api.py`), less than the 900 the console waits; a question that spent it waiting is refused with 503 and books nothing. 25 is a
workable value. The product page needs far less: a model step reserves one call at a time, at the input counted for it, so at most
USD 1.4784. To set another limit, name a new folder in `TARIFHUB_ANALYST_BOOKS` as well, because the limit is pinned with the books.

### What "bestätigt" means, and the release gate (both routes)

A statement of the model is shown only when it is confirmed (`answer_gate.py`, #182): every judge of the source check
below finds it in its cited passages, or the code confirms it (`brief_confirmation.py`, mark "bestätigt (Code,
Änderungsdokument S. N)"): every sentence has one of a few fixed forms, and every position, step and date in it is that
of the brief, as the next paragraph says. A sentence of any other form is left to the judges, and then every
number, date and position number in it must be printed in the text of a passage it cites (`number_guard.py`, #186). The
header the judges read with a passage (edition, document title, page, section, table header) is no evidence, and the
official line counts only for a statement the code confirmed.

What the code confirms (`brief-confirmation/4`, #204), each time against the brief:

- **A change**, where the brief shows one: a published text with other words before and after, a compared field with two different
  values, the step the amendment prints, or a new admission. That the amendment lists the position is no change.
- **A step or a change of the tariff**, where the amendment of that very edition prints two different values for the position.
- **A date** beside such a change: the reference date of the edition whose amendment document lists the position. It is not confirmed
  when a stored sentence of that edition's commentary says of an entry into force anything but exactly this date in a few affirmative
  wordings; the commentary's silence does not block. The code reads no effective date of a single position from an official document.
- **A step "Laut Kommentar"**, where the stored commentary sentence states the pair and its direction, without a word of a closed list
  that denies, restricts or only proposes it. That list is a heuristic.
- **Never an entry into force** ("tritt per 1. Juli 2026 in Kraft"). Only the commentary states one, and the amendment's page the code
  could show does not. Such a statement takes the normal course: a cited passage, the source check and the second check.

A refusal only ends the code's confirmation; the statement then goes to the judges like any other.

Every shown statement also has a place that code has checked and the reader can open (`answer_gate._placed`, #194). One the
judges confirm cites at least one passage, and only passages the model was given. One the code confirms stands on the row of
the amendment, with the document's hash, its edition and its page; it needs no passage. A passage it cites beside that row is
shown only when the passage's own text prints every number, date and position number of the statement; otherwise the run
record keeps it under `dropped_citations` with the reason, and the statement stays. Anything without a place is withheld with
"Die Prüfung konnte für die Aussage keinen prüfbaren Quellenort feststellen"; a statement that cites nothing at all keeps its own reason. The sheet a person judges released statements on names the same places
(`facts_runs.py places`), and `place_replay.py` counts them over every recorded run.

One number needs no print (#189): the commentary section in the one form "Abschnitt 2.4", in a sentence that names no
other source. It is compared with the `section` of the cited passages' records, and every one of them must stand in that
section. Every other form ("Kapitel 2.4", "Abschnitt «2.4»", "die Abschnitte 2.4 und 2.5") is a number like any other.
The statement must begin with one of three fixed sentences (`number_guard._OWN_FORMS`), for example "Die Änderungen aus
Abschnitt 2.4 treten per 1. Juli 2026 in Kraft." One other word in it ends the exception, because it could name another
source, an amount or a further section. Behind it only the words of `MAY_FOLLOW` may stand, none a number, a date or an
address. A new wording needs a new form or word, and its tests. A section's number is never a value, also not
where a passage refers to another section, and a section of another document ("Ziffer 2.4 der Analysenliste") is refused.
The edition, the page and the document title stay refused, because a true label and a false claim look the same there ("gilt
ab der neuen Ausgabe 2026-07-01"): a page or an edition must be printed in a cited text like any number and, besides, be
that of the cited passages. A statement that names a passage by its ID must find its numbers in that passage.

The facts sent beside the question (`product_evidence.facts`) help the model to write statements that pass: the official
change as one sentence the code confirms, the supplied passage that dates the change with its own sentence, and rules on
sources, restrictions and reasons. Their version is in the run's evidence (`facts_version`), with the positions whose dating
passage found no place among the five starting passages (`dates_without_place`).

Every model that reads a passage of a chapter of refused applications («Abgelehnte Anträge») is told so: where the passage's own
text does not hold the chapter's heading, the heading stands before the section's title (`passage_links.under_refused`, read from
the headings the document prints). The index, its ranking and every other passage stay byte for byte what they were. The section
reading of an import gets the same title, so the one section concerned is read once more at the next import.

The rest is "Nicht übernommen": the API and the console give its number, a mark and a plain reason, never its wording. Entries the
model lists as missing evidence are only counted. The raw answer, every verdict with its judge and probability, and the
gate's decision per statement stay in the run record (`TARIFHUB_ANALYST_RUNS/<run_id>.json`).

Without `OPENAI_API_KEY`, with the check switched off, or when every judge fails, only code-confirmed facts are shown, and
the console says why and how many statements were not taken over. The keys live in the `.env` of the main checkout, which
Git ignores; they are never committed. The first line of the answer view, "Amtliche Änderung", comes from the brief and
needs neither a model nor a key.

That line (`officialLine` in `apps/tarifguard/lib/analyst.ts`, #199) reads the brief and its anchors, nothing of the run:

- A tax-point step the amendment confirms: "Taxpunkte 21.6 → 16.6, gültig ab 1. Juli 2026".
- A changed published text with unchanged tax points: where the wording stands in the brief, and "gültig ab 1. Juli 2026 (Stichtag
  der Fassung)". Both dates are the later edition's (`valid_from`). They do not say when one position's change enters into force,
  nor that the amendment confirms the new wording: the brief compares the tax points the amendment prints, not a text.
- No date, with one plain reason, where a text change is shown and the amendment does not list the position or the brief has no
  confirmed place in it, the brief supports no edition date, or the commentary's own section states another date (coverage part
  `in_force` in conflict). A step line shows no date in that last case either. A position without a change and a removed one show
  neither date nor reason.

After all of that comes the second check (section "The second check" below): in its committed mode a statement of the judges' path is shown
only when a second, stronger judge finds it fully supported too.

"Bestätigt" is not a proof: the judges can agree on a wrong statement, and a number that stands in the passages but is
given to the wrong thing is caught by the judges only. The button beside each statement opens the original page.

Below the mark and the buttons stands «Zur Quelle, nicht zur Aussage: …» (`position_link.py`, [evidence](../evidence/2026-12-26-position-link.md)):
where the cited section names each position asked about, or that the code does not find it there. The judges are not told the position, so the
reader is. The line is read after the gate from the passages of the whole commentary, never from the statement's text: a false statement gets the
line of the true one that cites the same passage. Never use it as a check, give it a colour, a tick or an icon, or add it to a stored run (its
response has no `position_links`). Its words are Erhan's.

### The source check (both routes, off without a key)

After the code checks of `product_evidence.verify`, `claim_verifier.py` (#176) gives each statement the code checks
left standing to typed decision models, in parallel: a claim with its cited passages taken together, a
missing-evidence entry with each supplied passage. A statement a judge reads as contradicted is withheld like any other
(kinds `source_contradicts` and `gap_stated_by_source`, with the passage and the probability in the run record); a
statement the judges do not all confirm is `unconfirmed`. Neither is released. A judge that fails or answers late confirms
nothing. The judges, their thresholds and the default set are in
`tools/commentary_rag/claim_verifier.json`, chosen by the calibration of
[2026-12-14](../evidence/2026-12-14-claim-verifier-calibration.md).

- Switch: `TARIFHUB_ANALYST_VERIFIER` in the API's environment: unset or `auto` runs the default judges (`luna`,
  `astra`) whose key is set; `off` runs none; `luna,jev,astra` or any subset runs those (an unknown name refuses the
  run with 503 before any model call; a listed judge without its key confirms nothing, and a list none of
  whose judges has its key leaves the check off).
- Keys: `OPENAI_API_KEY` (luna through OpenAI Decisions, astra through Chat Completions) and `TYPESAFE_API_KEY` (jev),
  only from your local, git-ignored env file through `uv run --env-file <file>`. They are never committed.
- What leaves the machine: each judged statement and its passages as the answering model read them (edition, document title,
  page, section, table header and the verbatim text of the BAG commentary, all public), sent
  to `api.openai.com` and `api.typesafe.ai`. The question, the brief and the records are not sent. With the local
  route and no judge key, no question, value or passage leaves the machine: set `TARIFHUB_ANALYST_VERIFIER=off` to make that explicit.
  A console that is online loads two fonts from Google Fonts.
- Cost and time: measured on the development set, per answer about USD 0.02 to 0.05 for astra, under USD 0.001 for luna
  and jev; astra adds about 3 to 7 s, luna and jev under 2.5 s. The run's verification records the judges that ran,
  each statement's verdict, the latency and the calculated cost (`source_check`).
- In the console: the released statements stand on the AI surface with their original numbers and who confirmed them,
  "bestätigt (Prüfmodelle)" or "bestätigt (Code, Änderungsdokument S. N)". Below, "Nicht übernommen" lists the others with
  a mark and a reason: "zurückgehalten" (a check of the code holds it back: it could not confirm it against the official
  records, or its citations do not carry it), "nicht bestätigt" (no judge, or not every judge, confirmed it with the
  required certainty, or the second judge rated it otherwise) or "nicht geprüft" (no judge read it). The console says in plain words what each mark it used
  means; it names no judge and shows no probability. On the Claude route the console also lists each attempt (effort, how it
  ended, cost); a run that ends without an answer shows the API's notice in place of the answer.

### The reviewed reader of the import (built, switched off)

The import can let a larger model read the commentary in place of the small local one (`tools/commentary_rag/reviewed_reader.py`,
[ADR-035](../adr/035-edition-import-section-reading.md)): `claude-sonnet-5-6` answers for one official change and one section whether each sentence
gives the reason, and a second request, the critic, can strike a sentence it called a reason. `tools/commentary_rag/import_reader.json` holds the
decision in its key `decision`: `local`, the small model, or `reviewed`. It stands on `local`. What decides is a rule written before the
measurement: [2026-12-29](../evidence/2026-12-29-reviewed-reader.md). On 29 December 2026 the [larger reader with a critic](../evidence/2026-12-29-reviewed-reader.md) built into the import passed all five conditions (19 of 30 changes error-free in at least two of three passes, compared with 7 of 30 for the small reader in the experiment of 28 and 29 December), but it remains switched off because the demo passage check failed. On 30 December 2026 both wordings with two added rules lost a required reason too often and showed more wrong sentences in the [development trial](../evidence/2026-12-30-reader-history.md), so the larger reader stays off on both routes.

| Decision | Route the API runs | Who reads at an import |
| --- | --- | --- |
| `local` | either | the local model through Ollama, as before |
| `reviewed` | Claude, set up (`TARIFHUB_ANALYST_PROVIDER=claude`, `ANTHROPIC_API_KEY`, `TARIFHUB_ANALYST_LIMIT_USD` above 0) | the reviewed reader |
| `reviewed` | local, or Claude without a key or with a limit of 0 | the local model, and the page says «lokales Modell». A comparison the reviewed reader has read is kept, and nobody reads |

- Switch for a trial on a copy of the data: `TARIFHUB_ANALYST_IMPORT_READER` (`local` or `reviewed`) in the API's environment goes before the file.
  Any other value fails the import with `setup_failed`, before anything is read.
- What leaves the machine when it reads: the official change as code tells it from the public lists, and the heading and the sentences of the public
  commentary's section, to `api.anthropic.com`. No question, no record of a user, no approval. With `local`, or on the local route, nothing does.
- The comparison key stays the one of the default local model, so the approvals and the stored runs hold under either reader. Who has read stands in the
  stored comparison (`summary.reading.reader`) and on the page.
- When Claude gives no answer, or the limit is reached, the import fails with `reader_unavailable`. The stored comparison stays as it is, and the
  next import goes on with what has come. The limit holds for each import by itself, and the cost of each reading stands in the store (`model_call.cost_usd`).

### The second check (both routes, enforced)

After the release gate's own checks, `second_check.py` (#184) asks one stronger model, the variant V1b of the second judge
(`judge_v2.py`: gpt-6.3-astra, effort high, the question form with check points), about every statement the gate would show on the
judges' word, with the passages it cites as the answering model read them. It can only withhold. It never reads a statement the code
confirmed, one already withheld, one without a citation, or an entry on missing evidence. Three modes, set on the server per route:

| Mode | What it does |
| --- | --- |
| `enforced` | the committed mode of both routes: such a statement is shown only with the overall verdict «belegt» and at least one quote, every quote found in the cited passage it names. No key, an HTTP error after the retries, a timeout, an answer cut off or outside the schema, a «belegt» beside one of its own points at `unsupported`, a quote that is not there: the statement is withheld with its cause, and the notice says why the verdict was unusable |
| `shadow` | it is asked, the run record keeps what it would have done, and the response is that of `baseline` apart from the mode's name and how the check ended, how long it took and what it cost; «Trace und Kosten» shows that as a row of its own |
| `baseline` | it is not called: today's gate alone |

- Switch: `TARIFHUB_ANALYST_SECOND_CHECK` in the API's environment sets the mode for the route the API runs; unset, the route's mode
  in `tools/commentary_rag/second_check.json` holds. An unknown value refuses the run with 503 before any model call. No field of a
  request, no value of `TARIFHUB_ANALYST_VERIFIER` and no missing key changes the mode: without `OPENAI_API_KEY` only
  code-confirmed statements are shown.
- Why the two routes are `enforced`, and what the measurement says and cannot say about each:
  [2026-12-17](../evidence/2026-12-17-judge-v2-evaluation.md), section "Product decision". On the local route it is Erhan's product decision,
  not a passed measurement: on 24 December 2026 the check failed one of its rules there. In three passes
  it released 2, 1 and 2 of the 7 statements that the source check had let through and Erhan found only partly supported,
  where a quarter is allowed. It withheld 0 of 33 supported ones in each pass. The mode stays, as he
  had fixed before the runs ([measurement](../evidence/2026-12-24-local-model-switch.md#rules-4-and-5)).
- What leaves the machine: each asked statement and its cited passages (public BAG commentary), to `api.openai.com`. With the local
  route and `baseline` and the source check `off`, nothing does.
- Cost and time, measured per answer on two blind sheets, calls side by side: USD 0.23 to 0.41 and 14 to 17 s on the Claude route, USD
  0.14 to 0.21 and 10 to 12 s on the local route, then with Qwen3-4B (17 December 2026). In `shadow` the response waits for it as well, because the run record is written
  before the response is sent.
- The run record keeps, under `second_check`, the mode, the hashes of the question, and for every statement whether it was asked, the
  judge's answer with its reason and quotes, how each quote compared, tokens, cost, latency and the decision with its cause. The
  response carries the mode, counts, causes and fixed German reasons, never a word of the judge. "bestätigt (Prüfmodelle)" in the
  console stands for both checks only in `enforced`, and the legend says so.
- `second_check_replay.py --write <folder>` reads the measured answers back through the product (offline), against the tables in the same
  folder; `second_check_runs.py` exports and counts live runs. The order of all report commands is in
  [the tool's README](../../tools/commentary_rag/README.md).

### The third check: does the statement apply to the position asked about? (both routes, off)

Neither the judges nor the second check are told which position was asked. `position_check.py` is. `position_tie.py` first looks for the
place where the commentary ties the cited passages to the asked position and completes the evidence with the rest of the cited sections
and every place of the edition that prints the position. Where the cited section does not name the position at all, the statement is withheld
without a call. Every other statement goes to gpt-6.3-astra (effort high) with one question, «gilt der Satz für die gefragte Position?», and passes only
with «ja» and at least one quoted tie, every quoted tie found in the passage it names. It can only withhold.

- **Both routes stand on `baseline`: it asks nothing and changes no answer.** Only a passed measurement on new statements that the author judges blind
  switches a route on. Development, limits and the frozen rule: [2026-12-29](../evidence/2026-12-29-position-check/README.md).
- Switch: the modes in `tools/commentary_rag/position_check.json`, or `TARIFHUB_ANALYST_POSITION_CHECK` in the API's environment for the route it
  runs; the modes mean what they mean for the second check, except that in `shadow` the response does not mention it. No request can set it. An unknown value refuses the run with 503.
- `enforced`, it is asked about every statement the judges released, at the same time as the second check and within the same time of the question. Where both withhold a
  statement, the reader sees the second check's reason, and both count it. The response then carries `position_check` with the fields of `second_check`.
- The run record keeps, under `position_check`, per statement the class of the tie, the passages that completed the evidence, the SHA-256 of the request, the outcome,
  the model's answer and how each quote compared.
- `position_check.py`, its settings without the keys `modes` and `decision`, its wording and the measuring scripts are frozen by SHA-256
  (`freeze.json` beside the evidence page). A change to one of them needs a new development and a new freeze.

### The attribution (both routes, every mode)

After the second check, over what every other check left, `attribution.py` (#192) reads the shown
statements in the order a reader sees them. Each judge reads one statement alone, so a sentence of the commentary that is
literally in its passage can still stand beside the wrong position («Die Begründung dafür ist, ...» right after the cut of
4700.00, from the section on 1368.00). It can only withhold; what it withholds lends no position to the statements after it.

- **An explanation** (one word of a closed list: Begründung, begründet, Grund, Gründe, Ursache, weil, da or denn as a
  conjunction, deshalb, daher, darum, deswegen, weshalb, weswegen, folglich, wegen, aufgrund, infolge, dafür, Argument, «Dies
  geschieht», «zurückzuführen»; «damit soll» is no reason) is shown only when every passage it cites is from a section whose
  heading names its subject, or names no position. Its subject is what it names itself outside its reason, else what the
  nearest statement before it that is still shown names, else the positions asked about; before «begründet» stands what it
  gives a reason for. A citation of another position's section withholds it (`foreign_reason`), also beside a citation of its
  own; one the rule cannot place, or a subject it cannot tell from another, withholds it too (`unclear_reason`). A subject taken
  from the statement before or from the question that holds several positions is such a subject, whatever the passages.
- **A statement that names no position** goes when every passage it cites is from a section about other positions than its
  subject (`foreign_section`). A section that is the only one of its edition to treat the subject counts as its own (1474.10 in
  2.1, headed 1779.00).
- **A statement that names its position** and explains nothing is left to the other checks. A code-confirmed statement is never
  touched and lends its positions.
- Which positions a section is about says its heading, read over every line (`passage_links.owners`): 2.2 names seven
  positions below its first line. Both lists are heuristics over German words and their places, not over meaning.

The run record keeps, per statement it withheld, who had released it, the subject it read and the owners of each cited section
(`gate.statements[].attribution`). Evidence: [2026-12-17](../evidence/2026-12-17-foreign-reason.md).

Since `answer-gate/6` (#207, #211) the attribution reads a statement in clauses before it asks what an explanation is about.
A position named only in a fronted subordinate clause (während, obwohl, sobald, nachdem, wenn, als, indem, sofern, wobei,
wohingegen, a fronted weil or da), in a relative clause or in a preposed reason phrase («Mit dem Mehraufwand ...», «wegen
...») is not the thing explained. For «begründet» and the reason nouns the explained object is the one before the verb, else
the one behind it; an evidence phrase («unter Verweis auf», «mit», «damit, dass») never is. Each explanation of a statement is
read on its own, and one that is unclear withholds the whole statement. This reading runs after the one of `answer-gate/5`,
only over what that one left shown, and again over what remains until a round withholds nothing (at most n + 1 rounds); it
never shows what an earlier round withheld. A statement it withholds lends no subject, and a later «dafür» or «dies» is
unclear where a withheld statement before it may be read to mean another position than the one it would borrow; a shown
statement that names no position does not end that look back. Read clause by clause, a reason phrase never reaches into a later
predicate of its own, and every object of «begründet» counts, before and behind the verb. Behind a statement this reading
withheld that `answer-gate/5` showed, each shown statement that names no position of its own goes too, until one names a
position (`unclear_subject`, «Die Prüfung konnte die Aussage keiner Position sicher zuordnen»): its position came from the
withheld one, and the reader would take the one before it («Sie wird um CHF 5 gekürzt.» behind the rise of 1368.00). An
amount of a position's form («1368.00 Schweizer Franken», «CHF 1368.00», «1368.00 TP») names no position. A code-confirmed
statement stays, and behind a veto of `answer-gate/5` nothing more goes. The run record keeps which reading
withheld it (`diagnosis`: `answer-gate/5`, `corrected` or `context`, and the round).

### The check of the text (both routes)

On both product routes, `answer_gate.PRODUCT` preserves the attribution vetoes first. Then `statement_text.py`
withholds a statement that ends mid-sentence, leaves a quotation or bracket open or contains a mark of the prompt
such as `<passage id=` (`broken_text`). After removing a statement it follows references in the first sentence
of each following statement until the chain ends (`unclear_subject`). A reference such as «Mit dieser Reduktion»
can occur inside the sentence. The check skips statements confirmed against the brief and never rewrites text.

Attribution and the check of the text repeat until nothing more disappears. Replays keep `answer_gate.RECORDED`,
the attribution alone, as the default. See [the check of the text](../evidence/2026-12-29-text-and-amounts.md).

### Causes and reasons (`answer-gate/6`)

Each withheld statement keeps four things apart: the kind the check found (`kind`), the cause the gate decided (`cause`),
its reporting group (`judge_v2.GROUPS`) and the reason a reader sees with what it rests on (`basis`). The reason never
decides a release.

| Who decided | Cause | Reason shown |
| --- | --- | --- |
| Code, against the brief | `brief_unconfirmed` (every kind `product_evidence.verify` withholds without a proven contradiction) | «Die Prüfung konnte diese Angabe anhand der amtlichen Belege nicht bestätigen», or, where every complete cited passage was read with its header, which of its numbers and dates stand in none of them («Das Datum 01.02.2022 steht in keiner der zitierten Passagen») |
| Code, numbers | `number_not_in_citation`, `not_in_named_passage` | «Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen: ...», or the literal absence where it is established («Die Zahl 52,5 steht in keiner der zitierten Passagen») |
| Code, place | `uncited`, `citation_unrelated`, `place_not_cited`, `no_checked_place` | what the code could not confirm of the citation or the place |
| Code, attribution | `foreign_reason`, `foreign_section`, `unclear_reason`, `unclear_subject` | the section's owner where the corrected reading reads the same subject and the section is not about it, else «Die Prüfung konnte die Begründung keiner Position sicher zuordnen» (of a statement that explains nothing: «... die Aussage ...») |
| Code, the check of the text | `broken_text`, `unclear_subject` | «Der Text der Aussage ist abgebrochen oder enthält technische Zeichen» or the neutral reason for an unclear subject |
| Judges | `says_nothing`, `judges_disagree`, `source_contradicts`, `code_judge_disagree` | a judgment: «Kein Prüfmodell hat ...», «Nicht alle Prüfmodelle haben ...», «Mindestens ein Prüfmodell bewertet ...» |
| Second judge | `judge_partly`, `judge_unsupported`, `judge_quote_invalid`, `judge_no_verdict` | «Das zweite Prüfmodell bewertet ...», or that the second check gave no usable result; its notice says of a quote that did not hold only that the check of the quotes was not fully successful |
| Nobody | `not_judged`, `call_failed`, `no_judge_answered` | that no judge gave a usable verdict («Die Quellenprüfung lieferte kein verwertbares Urteil» where every call failed or was refused) |

A number of a position's form is called a position only where the statement calls it one («Position 1368.00», «Positionen
4700.00 und 1368.00»), not as a rate («pro Position 1368.00») and not where the words beside it make it an amount («Position
1368.00 Schweizer Franken»); where the number guard reads an amount it is a number («CHF 1368.00»), else an «Angabe» («Die
Angabe 1368.00 steht in keiner der zitierten Passagen» for «bei 1368.00 Schweizer Franken»).
The console's headline over a non-empty answer says only that each shown statement is confirmed and that its mark names by whom.

`contradicts_brief` («Widerspricht den amtlichen Belegen») is retired: no rule of the code proves a contradiction, so the gate
no longer gives it; earlier run records keep it, and the reports read it as `brief_unconfirmed`. A kind the gate does not
know raises in tests and is withheld as `brief_unconfirmed` otherwise. Evidence: [2026-12-18](../evidence/2026-12-18-true-reason.md).

### The evidence answer (Belegantwort): no model, no judge

The page `/change-analyst/alle-aenderungen` («Alle 174 Änderungen», until 28 December 2026 at `/change-analyst`) answers with the evidence
answer; `/change-analyst` shows an excerpt of the same answer ([below](#the-page-that-shows-the-ai-system-change-analyst)). `?frage=<id of SELECTIONS>` chooses a question and asks it once. Six prepared questions stand first, the search way and «Fragen» directly
under them; below the button the reader picks any changed position of the stored comparison (`QuestionPicker.tsx`), from `GET /api/v1/comparisons/<key>/questions`
(`evidence_questions.py`: groups by what changed, read from the stored briefs, and the note on 6299.50, whose correction stands in the
PDF alone; it names its cells, its pages and the number of changes, and stands only while all of them hold). `POST /api/v1/evidence-answers` with
`{"comparison": "<key>", "positions": ["4700.00", "1368.00"]}` builds revision 1 (values, texts, approved sentences,
fixed notices) from the stored comparison, its index revision and the checked originals; `POST
/api/v1/evidence-answers/<answer_id>/search` adds the simple search's ranks as revision 2 (one hybrid ranking of 10
passages for the question asked, a pair being one question; no follow-up search; it decides nothing shown). The
question's vector is read from `tools/commentary_rag/evidence_queries.json` (the six prepared questions, pinned by a notebook: never
record it again) or `evidence_queries_changed.json` (the other 170, float32 as base64), recorded once offline with the index's e5
model for exactly that index revision and its settings: no embedding model runs for it, and a question,
index revision or setting the file does not hold gives the search state `nicht ermittelt`. No provider, key, release
gate, judge or language model is on this path. The old answer path (`agent-runs`) is the comparison arm on
`/change-analyst/vergleichsarm`.

Around the answer, never in it ([2026-12-27](../evidence/2026-12-27-plain-console.md)):

- Once per question the page brings what came of it into view, the answer or the reason why there is none (`came` in `alle-aenderungen/page.tsx`). Revision 2, the order, the notes
  and the check of the list arrive later and never scroll. No smooth scrolling, and the focus stays on the button. Never hang another state on that effect.
- `WhoWrites.tsx` stands above every evidence answer, a stored one too: code builds it, why code (the two numbers from `lib/why-panel.json`), what a tax point is
  worth. With «Agent» it adds what the model decides, and a link to «Suchentscheid» once a decision stands. After a failed request, a technical failure or without
  any model step it shows nothing of a model but keeps the place, and above an answer withheld whole it stands not at all. The block opts out of the browser's
  scroll anchoring, so the answer stays where it is after the jump when the order of a model arrives. Erhan approved the words: change none without asking him.
- The line on the order above a live answer is one line high from the start (`OrderLine`); its facts stand below the answer (`OrderView`). Put nothing above the answer that grows when
  the order arrives: until 28 December it moved the answer by 101 px at 1280 px width, by 181 at 320. What loads into the form above the answer (the list of positions, the
  general change) is drawn through `above` in the page, which keeps the answer in its place.
- «Auftragstaxe», «Evaluation», «transAL-2» and «Freigabebogen» are buttons in the page's own texts and headings, each with one sentence under it (`components/analyst/terms.tsx`, with the
  sources). The text itself stays the same character by character. Never put them into a sentence of the BAG that Erhan approved in its exact form. A new word needs a source and his yes.
- In «Suchentscheid» the passage IDs of each search are closed under the line that gives its status, and durations stand in seconds (the API's fields stay in
  milliseconds). «Hier arbeitet ein Sprachmodell (KI).» stands only where a model was asked. In the mock, a line above the first value says that this is test data, that no LLM was called and that time, tokens and cost are example values. Result, further searches, cost and run ID are never closed.

A sentence is shown as the original prints it: a hyphen that the stored passage lost at a line break before a capital
(`Neugeborenen-` / `Screening`) is restored from the page's own lines; spellings are never normalised (the commentary's
«SVMT» stays beside the lists' «SVTM»). The heading and the neighbouring sentence of a bridge (b, d, e) are printed the same way
as the sentence of the card. Only the shown text is the printed one: the approval, every hash and checksum, the check whether a
bridge still holds and the search in the original (`find`) stay on the stored text and its SHA-256. A text card of the
remarks column names the amendment PDF's row next to the two workbooks when the brief confirmed it for the edition.

The answer begins with `overview` (`evidence_answer._overview`): per asked position with a confirmed value its name, and
statements in fixed forms, each with the approvals it rests on and its originals. The server derives them from the answer's
own cards, the console draws them and computes nothing. A stored answer has no `overview` and is drawn as before.

| Form | Says | Comes from |
| --- | --- | --- |
| `value_changed`, `value_unchanged` | the tariff rises, falls or stays | the value card |
| `value_new` | the position is new in the list, with its tax points, never «von 0 auf» | the card of a new position |
| `text_changed` | a column's text changed, one replaced run of words named | the text card |
| `offset` | the increase offsets the other position's reduction | one approved sentence that states both steps |
| `total` | what the laboratory receives, before and after | that sentence and the one that states the total before |
| `evaluation` | until when the tariff stays in evaluation | an approved sentence of the role `folge` |
| the nine forms of `evidence_forms.WORDING` | what exactly one kind of change is | the two cells, or the tariff and the commentary's table, and an approved form (below) |

- `STATEMENT_FORMS` is a closed list with one pattern each, the same in `evidence_answer.py` and `lib/evidence.ts`; both schemas refuse
  any other text, a computed statement (`COMPUTED_FORMS`) without «berechnet», and one that names too few or no shown approvals.
- The date of a change comes only from an approved sentence bound to that change. Without it the change stands undated.
- Of one position the tariff stands first, then what changes in substance, then, set apart, corrections and what concerns the workbook alone
  (`evidence_forms.EDITORIAL`). `text_changed` stays where a change is no approved form.
- A pattern matches the whole sentence of the commentary, so a negation, a condition or an exception gives no statement. Never loosen
  one with `.*`, and never write a statement or a pattern for one position. The same holds for the rules of `evidence_forms.py`. A sentence worded otherwise stands below as always.
- `offset` and `total` need every number of the sentence to equal the official values. Two asked positions have to be the pair of the
  sentence. For one asked position the other's brief is read (`_evidence_companion`, the same check of currency); stale or missing,
  both stay away.
- Drawn in this order: overview with the value cards, the pair's block, each position's block. Closed by default: the history of a
  block, per sentence «Zuordnung und Suche» (bridges and search hit), and the originals of the overview. In a pair whose part «Beide Positionen» quotes the
  BAG, a position that quotes more than three sentences (`SHORT_PART`) closes its other roles as well, each under its own heading with the number of its
  sentences: what joins the two stands above, and the page of that pair was 6278 px high instead of 4177. Of the prepared questions that is
  4700.00 with 1368.00 alone. Values, texts, notices and the state of the sheet are never closed, and the original of a
  sentence always stands with it. The version and `record_hash` chips stand under «Belege» of their value, one click away. A stored answer closes nothing. Evidence: [2026-12-23](../evidence/2026-12-23-reader-first.md),
  [2026-12-27](../evidence/2026-12-27-plain-console.md).

Where the text of a bridge equals the text of a commentary card that stands above it in the same block, the console shows
«Dieser Satz steht weiter oben als eigener Beleg: «<first eight words> …»» instead of repeating it (`EvidenceAnswerView.tsx`).
Label and sources of the bridge stay. In a pair, a sentence that the part «Beide Positionen» quotes is not repeated in the part of a
position, neither on its card nor beside one: a line points there («Dieser Satz steht weiter oben unter «Beide Positionen»: …», with «in der
eingeklappten Vorgeschichte» where it stands closed), and the card keeps its heading, sources and proof. A sentence that stands only below, or
in the other position's block, is shown in full, and so is every
sentence of a stored answer. Links side by side that would read the same also show the first words of their marked place, as many as tell them
apart (`tellingWords`). The server's answer always holds the whole text. `tests/evidence-expect.ts` states these rules itself:
change both together, never import one into the other.

A commentary sentence is shown only with an approval in the approvals file (`TARIFHUB_EVIDENCE_APPROVALS`, in
`environment.md`). The approval sheet and the file are written from the store, the index revision and the originals:

```bash
python tools/commentary_rag/approval_sheet.py build   # a blank docs/evidence/2026-12-20-evidence-answer/approval-sheet.md
python tools/commentary_rag/approval_sheet.py rebuild # the same, the ticks of every block with an unchanged checksum kept
python tools/commentary_rag/approval_sheet.py read    # the ticks into approvals.json
python tools/commentary_rag/evidence_fixtures.py console   # the console's fixtures, TEST approvals only
python tools/commentary_rag/evidence_fixtures.py block1    # tools/commentary_rag/evidence_block1.json for the tests
python tools/commentary_rag/evidence_queries.py record     # the six questions' vectors, once, with the local e5 model
```

All of them run with the commentary venv and the API's `TARIFHUB_ANALYST_STORE_URL` and `TARIFHUB_DB_URL`; only
`record` loads e5 (offline, `HF_HUB_OFFLINE=1`), and only for a new index revision. Evidence: [2026-12-20](../evidence/2026-12-20-evidence-answer.md).

- On the filled sheet use `rebuild`, never `build`. Only Erhan ticks a box. Where he decided in a file instead of on the sheet, a
  script may transfer his ticks: it checks the file's SHA-256 and each entry's position, checksum and text hash, sets exactly the
  boxes named and writes nothing at a mismatch. Never add, drop or repair a tick.
- The roles in the order shown: `grund`, `beschreibung`, `inkrafttreten`, `folge`, `vorgeschichte` for a position; `zusammenhang`,
  `vorgeschichte` for a pair. `redaktionell` stands behind `beschreibung`. Both are offered by the second file only, never by the sheet. `evidence_answer.py` and `apps/tarifguard/lib/evidence.ts` hold the same list.
- Within a role the sentences stand in the order of the commentary (page, section, passage, start), not of the rows. One exception: the
  reasons of a changed value begin with the sentence that names the position and both its values; those after it follow, then those
  before it (`_own_step_first`).
- `folge` («Folge und weiteres Vorgehen laut Kommentar») is offered on twenty rows, all declared in `approval_sheet.py` by
  position and text hash: the three of `FOLLOW_UPS` and the seventeen of `SECTION_SENTENCES`. A block's checksum covers its roles,
  so an offer on every row would drop the ticks made on them. Without an approved sentence it gives no card and no notice.
  Evidence: [2026-12-22](../evidence/2026-12-22-missing-sentences.md), 2026-12-23 ([section 2.4](../evidence/2026-12-23-section-sentences.md),
  [section 2.5](../evidence/2026-12-23-section-2-5.md), [two of its rows decided again](../evidence/2026-12-23-two-sentences.md)).
- The page says what was measured of the two model steps: `AGENT_NOT_EVALUATED` (`lib/agent-search.ts`) at every search decision, `ORDER_EVALUATION`
  (`lib/evidence-order.ts`) at every order a model was asked for, with `ORDER_SINCE` on what a model may no longer part, `NOT_MEASURED` (`lib/evidence.ts`) beside every position outside the six questions. Unit tests hold the first two to the
  recorded files. Erhan confirmed the wording: after a new measurement ask him, and never set a count of Claude beside one of another day.
- The sheet is not the whole commentary. A sentence comes on it by a hit of the position's brief, by a passage that names
  both numbers of a pair, or by an entry in `approval_sheet.SECTION_SENTENCES`. To add one, append an entry (position,
  SHA-256 of the sentence as `evidence_cut` cuts it, reason), run `rebuild` and check that it carries every tick, then `read`,
  `block1` and `console`. The build stops where an entry is not exactly one sentence that is no candidate of the same position,
  with a bridge the rules find and a certain cut. A sentence that is a candidate of another position only may be declared: it
  gets a row of its own, the text entry stays one, and the other position's row and decision stay. Footnotes are never cut into
  sentences. Erhan then ticks the new blocks.
- No text of the console may call an answer complete because its sheet is decided. «Stand des Freigabebogens» describes the work on
  the sheet: whether every row of the block's own target has a decision. It says nothing about sentences of the commentary that stand
  on no row. Whether an answer is complete is judged apart, by Erhan at the original, and the line below the counts says so
  (`CHECK_SCOPE`). Until 23 December 2026 the block said «Vollständig geprüft», and he named that his main finding
  ([his words](../evidence/2026-12-23-section-sentences/urteil-erhan.md)).
- Row and text IDs are only ever appended: a stored run and every approval name a row by its ID. Never put an entry of
  `SECTION_SENTENCES` before another or take one out; `test_stored_runs.py` shows that renumbered rows withhold every product run.
- Dated states of the approvals file are kept as copies, and counts and tests read them there. Never replace
  `docs/evidence/2026-12-21-search-ways/approvals-2026-12-21.json` (read by the search comparison of 2026-12-21),
  `docs/evidence/2026-12-22-missing-sentences/approvals-2026-12-22.json`,
  `docs/evidence/2026-12-23-section-sentences/approvals-2026-12-23.json` or
  `docs/evidence/2026-12-23-section-2-5/approvals-2026-12-23-53-zeilen.json` (the last three read by `human-ratings/recount.py`).
  Before `approvals.json` changes, keep the state it has in the same way, and name the rows decided again in `recount.py`: it refuses
  every other change of an earlier decision. Two states of one day with equally many rows are told apart by those rows.

### The other 170 changed positions: the second approvals file

The file in effect is `docs/evidence/2026-12-25-second-round-fixes/approvals.json`. It stands beside the first file and holds the rows, notices and forms of
`docs/evidence/2026-12-25-short-answers/approvals.json` and what Erhan decided on sheet 48b; the folders of 24 December and of the short answers stay as records. `_evidence_approvals` reads both files in effect and
`evidence_answer.merged` joins them; `TARIFHUB_EVIDENCE_APPROVALS` replaces both. Never edit it by hand: `scripts/build_approvals.py` of that
folder writes it from the earlier file and his answers, and stops where a row does not hold in the sources. The API reads only the file whose
SHA-256 `analyst_api._EVIDENCE_APPROVALS_CHANGED_SHA256` pins: after a new decision, pin the one the script prints.

- The second file may name no position of the first in a row, a notice or a target. The one exception: two rows replace Z26 and Z28, equal in
  everything but the role (`REPLACEABLE`). Anything else voids the whole file (`second_problem`), and a test fails while the committed one is void.
- A row binds the change before and after (`bound`: values, or the SHA-256 of both texts, null for an empty cell). `needs` names the rows and
  notices it may not stand without: Q16 (F09's sentence with footnote 3), F10 and F11 together and in their order (`in_order`, so «Modell ordnet» answers
  «Nichts zu ordnen»), and a note about the files with both its sentences. A sentence that points back («Auch ...», «Diese Eigenheiten ...») needs no such
  mark: `evidence_order.groups` offers it to a model only together with the sentence before it, and one that opens its role, or speaks of a sentence of another section, keeps its place. `superseded_by` names the later question; its row alone is then shown and counted.
- A refusal of sheet 48b has no link and says `counted: false`: it decides the sentence for the position in `evidence_coverage.py` and stands in no count of the
  page. `remark` is Erhan's own record and never reaches an answer.
- The reach of a sentence is proven per sentence: through footnote 1, the section's title, a number or an approved neighbour. The same section or a similar
  wording is no link: 6500.56 stands in footnote 1, 6500.53 does not.
- Links beyond a to e: f (a footnote the section's title calls, its call verified on the page, lists the number), g (the sentence names «Ziffer 8»
  and «SR 811.11», and the position's one change is «11.11» to «811.11»), h (another sentence names the position in a section titled with another one;
  no rule offers it, the row says so itself). They fit this commentary. Before you use one for another, ask Erhan.
- A link that quotes another sentence (d, e, h) quotes only one that stands approved at the same position itself.
- The fixed notices (`FIXED`) have the wording of his sheets and stand only from an approved entry whose proof is read again: the section that
  describes the change, or each file of the BAG a note names at the place that prints the reference (`file_sources`). One that says something is
  absent has no place.
- `evidence_cut.py` accepts a raised bis, ter, quater or quinquies right behind a single letter («b» + «quater»), nothing wider.
- An empty cell is shown as «(leer)» only where the workbook holds the cell without a value and the brief says so too. A missing cell or row stays
  unconfirmed.

- `forms` holds the approved statements at the top: per form its exact wording with named slots, its positions, the status, and the source where Erhan worded it
  himself. A statement needs its form approved for the position (`granted`: the wording has to equal `evidence_forms.WORDING`) and a rule that fits the change
  exactly. Otherwise `text_changed` stays. To change a word, ask Erhan, change `WORDING` and `STATEMENT_FORMS` in `lib/evidence.ts` together, rebuild and pin.
- Two refusals stay on record as `nicht zeigen` beside his own wording (P13, P14). Never show or repair them.
- What restricts a statement stands in the same element of the JSON and of the page, never in a closed part: the condition in the text of `reference_edition`, the
  `note` of an `sr_number`, the `list_text` below the sentence on PlGF, the `note` of the role `redaktionell`. Where one part does not hold, neither is shown.
- Position numbers are a set (`evidence_forms.position_sets`). Never name a changed run of words that holds one, in no column, and never write «ersetzt» or an arrow
  between two numbers.
- A new position shows Limitationen, Kumulierbarkeit and Bemerkungen verbatim at the top and every other filled cell of its row closed. `READABLE_COLUMNS` decides
  only which text changes are offered.
- `evidence_coverage.py` walks through every passage of the commentary and shares no list with the answers. If it reports a place, put the sentence before Erhan;
  never teach the check to pass over it.
- `evidence_coverage.whole_sections` asks for every sentence: of each section an answer cites, each whole sentence and footnote is shown, decided for this position
  or listed with a written reason in `docs/evidence/2026-12-25-second-round-fixes/not-asked.json`; anything else exits 1. It tells a sentence by its place, never by
  its words. A reason says why nobody asked Erhan. It is no approval, and only a new sheet turns it into a decision.
- The six prepared answers are recorded in `evidence_prepared.json` and `apps/tarifguard/tests/fixtures/prepared-answers.json`. Only a new judgement of Erhan's changes
  them. A rule that would change one of the six gives way. His of 27 December added twelve lines to the text of 4700.00 with 1368.00 on the page, nothing to its JSON.

```bash
N=docs/evidence/2026-12-25-second-round-fixes
S=docs/evidence/2026-12-25-short-answers                                  # its recorder and its rule proofs are used as they are
scripts/analyst python $N/scripts/build_approvals.py --check              # the committed files are what his answers give, and every row holds
scripts/analyst python tools/commentary_rag/evidence_fixtures.py changed  # tools/commentary_rag/evidence_changed.json for the tests
scripts/analyst python $S/scripts/ask_all.py answers /tmp/answers.json    # all 174 answers and both pairs
scripts/analyst python $N/scripts/ask_all.py /tmp/controls.json           # the negative controls
python3 $N/scripts/oracle.py /tmp/answers.json /tmp/controls.json <store.db> --write $N/results.json   # standard library only, reads the originals itself
python3 $N/scripts/mutate.py /tmp/answers.json <store.db>                 # does the oracle see a wrong answer?
scripts/analyst python $S/scripts/prove_rules.py /tmp/answers.json        # the rules with one position, tried on the rest of both workbooks
```

The oracle shares no code with `evidence_answer.py`. Keep it so, and never adjust it to an answer: name the cause of a difference instead.

### The two files of the list (`list_check.py`): no model, beside the answer

The BAG publishes the list as a workbook and as a PDF, and they do not say the same everywhere. `GET /api/v1/comparisons/<key>/list-check`
compares them for the edition the comparison ends with: with one or more `?position=<code>` it gives per position the columns that
differ, both texts with their places, or the state `nicht verglichen`; the general change of the list stands in every response.
The page asks for it after the answer (`ListNotices.tsx`) and once with the list of positions (`GeneralChangeView.tsx`).

The same route says of any position number what the four files of both editions prove (`status`): `unverändert`, `nicht in der Liste`, `keine Position`,
`nicht prüfbar`, `nur im PDF geändert`, `offen`, or what the stored comparison holds of it. The page asks for it when the search is exactly one number that is not among the
changed ones (`NumberLookup.tsx`).

- «Unverändert» has a stricter rule than the notice: every filled cell and every word of the printed entry. Never loosen it. The stored comparison calls
  `unchanged` a position whose text alone changed, so its own word never means «unverändert».
- `keine Position` is a number that no file holds as a position and that both editions print at the same place (2520.00, 2610.00, 6225.56, 6230.61). `stands_at`
  gives the positions and the column. A rule decides it (`_no_position`): never name a number in it, and leave every mixture `offen`.
- `offen` and a request that failed have a sentence each and no link. Only `nur im PDF geändert` without the approved note has none, and the place stays empty.

- One rule for all positions, in the head of `list_check.py`. Never add an exception for a position, and never adjust the rule to a result: look at the
  printed page and name the cause.
- Nothing of it enters an evidence answer, an approval or the store. The answer never waits for it, and a request that fails says «konnten nicht verglichen werden».
- An entry of the PDF is compared only when it was read whole: its number, its tax points and every label once and in order. Never make a reading more tolerant
  without a printed page that needs it: a wrong reading must not look like two equal texts.
- The first request after a start reads the PDFs of both editions (about 3 s each); what was read is kept by the file's SHA-256, a failed reading is not kept. That the files
  are there with their SHA-256 is checked on every request, those of the general change as well.
- What is marked in a printed page is found by its words (`mark_text` in `analyst_api.py`); the signs that stand alone get their boxes afterwards and never decide a match.
- The texts of the notice and of the general change are Erhan's (`lib/list-check.ts`, `GENERAL` in `list_check.py`). To change a word, ask him.

```bash
L=docs/evidence/2026-12-25-list-notices
scripts/analyst python $L/scripts/check.py run $L/results.json   # all 1280 positions against the second opinion, every place opened, the controls
scripts/analyst python $L/scripts/check.py record                # the recorded pages of the tests and the console's fixture, from the originals
(cd apps/tarifguard && node ../../$L/scripts/look.mjs http://127.0.0.1:3000 ../../.scratch/shots 390)   # the built page, all 174 and the six
```

```bash
P=docs/evidence/2026-12-25-position-lookup
scripts/analyst python $P/scripts/check.py run $P/results.json   # the status of all 1280 positions, the controls, the reading notes
scripts/analyst python $P/scripts/check.py record                # the recorded pages of both editions and the console's two fixtures
(cd apps/tarifguard && node ../../$P/scripts/look.mjs http://127.0.0.1:3000 ../../.scratch/shots 390)   # the search field and the notes
```

All need the originals and the API's `TARIFHUB_ANALYST_STORE_URL` and `TARIFHUB_DB_URL`. After a change of `results.json` or `erwartet.json` renew that folder's
`SHA256SUMS`. Evidence: 2026-12-25 ([list notices](../evidence/2026-12-25-list-notices.md), [position look-up](../evidence/2026-12-25-position-lookup.md)).

### The reading notes (`reading_notes.py`): no model, below the answer

At 14 positions a quoted sentence points to something the answer does not show. `GET /api/v1/comparisons/<key>/reading-notes?position=<code>` gives the notes of
that answer, and the page shows them below it (`ReadingNotesView.tsx`). Nothing of them enters the answer, and a stored run has none.

- Texts, positions and places live in `reading_notes.json` alone. The texts are Erhan's: to change a word or a position, ask him.
- A note stands only while the answer shows the sentence it explains and the stored commentary holds every place under its SHA-256. The words of the BAG are
  read from there, never written into the file. Never make a note a card or a reason of an answer.

### The page that shows the AI system: `/change-analyst`

Since [28 December 2026](../evidence/2026-12-28-ai-engineering-console.md), in German, with its own header. `?ansicht=` names the view (`vorbereitung`, `frage`, `messung`; «Frage»
without it), `teil=` the open step of the first and the last. `components/ai/` draws, `lib/ai-*.ts` decides; the words are Erhan's: change none without asking him.

**«Frage».** A click on «Fragen» starts two requests: `POST evidence-answers` (revision 1, no model) and one `POST agent-runs` over the stored comparison,
on the route the API is set to. **On the Claude route each click costs money** (USD 0.65 to 0.91 for the pair 4700.00 and 1368.00, three runs on 28 and 29 December). Without a configured
model, and with the mock, only the first runs, and the four tiles before «Antwort» say «nicht gelaufen».

- The agent here is the comparison arm's (`evidence_agent.py`, five passages at the start, its search words may be shown). The search way «Agent» of
  `alle-aenderungen` is another one (`agent_search.py`, ten passages, its words stay hidden). Never mix them.
- `lib/ai-run.ts` builds the picture from the steps of the server while a run goes on and from the response at its end. `statements` is null until the response
  is there: nothing of a draft, no line and no sign of what is withheld can be in the page before the release gate is through. Keep it so.
- `reasonGap` in `lib/ai-run.ts` counts, for «Prüfung», the approved reasons that no shown statement cites. It is a lower bound: a reason in two passages needs one of them, the EDI's decision
  told in sections 2.4 and 2.5 needs one of the two, and a statement that code confirmed at the amendment counts for none. At zero the page says nothing. Never turn that into «vollständig».
- A line of the picture is one entry of `answer.claims[].citations`, nothing else. A withheld statement has none, because the response does not say what it cited.
- `GET /api/v1/agent-runs/progress/<uuid>` (`run_progress.py`) tells the steps, asked every 500 ms; the page sends the UUID as `progress` of its `POST agent-runs`. What
  it can say is the closed list `STEPS`. The recorder only listens: `test_run_progress.py` holds the requests to every provider to those without a token. A new step
  must carry no wording, citation, verdict or total. The console's proxy admits the route and the field by their patterns (`app/api/analyst/[...path]/route.ts`).
- `GET /api/v1/health` says `route`, `model` and `configured`, from the settings alone.
- «Antwort» is an excerpt (`lib/ai-answer.ts`). If the headline rests on a reason, description or link between positions, keep its page cut-out.
  Otherwise show every approved reason per position, or the descriptions if there is no reason. Lead with lists where a point contains the
  position number (bridge `a`) or its trimmed name (bridge `c`). Keep the introduction and all matching points whole and indicate any omission.
  Other lists stay whole. History stays in the whole answer. End with the headline evidence. Preserve all source markers and combine quotations
  only when role, displayed words and all locations agree ([short answers](../evidence/2026-12-30-short-answer-reasons.md)).
- «Früheren Lauf ansehen» opens the stored run V02, marked GESPEICHERT and never by itself; the models of its checks come from `answers/V02.json`
  (`lib/v02-check-models.json`, written with `WRITE_V02=1 npx vitest run tests/unit/ai-stored.test.ts`).
- «Was das Modell bekommt» shows lines of the prompts themselves: `python tools/commentary_rag/console_rules.py write` after a change to one of them.

**«Vorbereitung»** shows the index of 1 July 2026 from `lib/preparation.json` and two pictures, written by
`scripts/analyst python tools/commentary_rag/console_preparation.py write` (`check` compares). It needs the originals; CI has none and holds the committed file to
the manifest, the recorded index and the recorded vector.

**«Messung»** shows committed results and starts nothing. `tests/measurements-source.ts` finds every number of `lib/measurements.json` in its evidence file and
fails when it is gone: `WRITE_MEASUREMENTS=1 npx vitest run tests/unit/measurements.test.ts` writes it afresh. A new measurement gets its row there, never by hand.

**Tests.** `e2e/ai-page.spec.ts` and `e2e/ai-views.spec.ts` run offline. Only a test can make the mock behave like a configured API with a scripted run:
`PUT /api/v1/mock/live-run` with `{"run": "<name in tests/mock-live.mjs>", "step_ms": 300}`. The live test asks one question in a real console, holds every number on the page to
the response and keeps the steps with their times and pictures. It is paid on the Claude route; run it from `apps/tarifguard`:

```bash
AI_PAGE_CASE=claude AI_PAGE_QUESTION=pair-a ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/ai-page npx playwright test -c playwright.analyst.config.ts e2e-live/ai-page.live.spec.ts
```

`AI_PAGE_CASE` is `claude`, `local`, `no-checks` or `no-key`, as the API is configured.

### Stored runs: the runs of 20 December 2026, no model, no key

`/change-analyst/gespeichert` lists the twelve live runs of
[2026-12-20](../evidence/2026-12-20-agent-live/README.md) and opens each one labelled GESPEICHERT (route, model, date, ID): a
product run under `/change-analyst/gespeichert/P0x`, a comparison run under `/change-analyst/vergleichsarm/gespeichert/V0x`. It is
the fallback when Claude or Ollama fails in the room: it needs the API of step 3 and nothing else (no key, no Ollama, any store or
none; the originals only to open a source).

- A comparison run says at its head that a model wrote its answer. The answer stands before the run's cost and attempts and before «Offene Punkte»; the live
  panel of the comparison page keeps its own order (`stored` in `AgentPanel.tsx`).
- `GET /api/v1/stored-runs` and `/api/v1/stored-runs/<cell>` (`stored_runs.py`) read committed files only, each pinned by its
  SHA-256 in `docs/evidence/2026-12-20-agent-live/stored-runs.json`; a file whose hash differs is not shown. No model, provider,
  judge, store or book is on this path (`test_stored_runs.py` runs all twelve with every model entry point failing).
- A stored body keeps its keys and values. The one change: an evidence answer says `mode` "Wiedergabe" where its file says "LIVE",
  a comparison run carries `replay: true`.
- The product bodies are read with `stored_shape.py` and `apps/tarifguard/lib/stored-shape.ts`, the shape of that day frozen
  (their hashes stand in the list). Never pass a stored body through `evidence_answer.EvidenceAnswer`: it fills in the fields
  PR #229 added. A change to either reader changes its hash: run `python tools/commentary_rag/stored_runs.py pin` and say why.
- A stored product answer is shown only while each of its commentary sentences is approved in the first approvals file
  (or the one `TARIFHUB_EVIDENCE_APPROVALS` names) as on the day of the run: the same row ID, target, text hash, role, changes, segments and
  bridges (the sheet ID does not count). Otherwise it is withheld with a fixed text.
- `approvals_changed` compares that day with the approvals in effect, both files joined as the evidence answer joins them. All eight product runs say so
  today: 4700.00 gained a sentence, and the sentence at 1012.00 and 1745.00 is a description since 24 December, while the run keeps the heading
  «Grund der Änderung» of its day. Never let the second file decide what is shown: it replaces Z26 and Z28, and P05 to P08 would be withheld.
- The console's offline fixtures of these responses: `python tools/commentary_rag/stored_runs.py fixture`; the journey on a real
  stack: `e2e-live/stored-runs.live.spec.ts`.

### Route C: the console's mock (stored fixtures, no model)

```bash
(cd apps/tarifguard && npm ci && npm run dev:mock)
```

Open <http://localhost:3000/change-analyst>. The script starts two mock APIs and the console: no Change Analyst API,
no Ollama and no key. The Change Analyst API itself has no mock provider:
`TARIFHUB_ANALYST_PROVIDER` accepts only `local` and `claude`. The mock calls no model: its answers are stored fixtures
in `apps/tarifguard/tests/fixtures/`, recorded from runs of the real API or hand-written, all in the form the release gate
gives them (each file's `_provenance` or `note`, and the `run_id` and `provider` of its runs, say which),
never a live model answer. While it runs, the console shows a banner that starts with "Mock-Modus:" and marks an agent
answer it plays back with the chip "gespeicherte Antwort (Wiedergabe)"; its check
results are the recorded ones. The hand-written Claude-route runs of `analyst-claude-cases.json` (attempts, notices, marks)
the gated runs of `analyst-gate.json`, which `gate_replay.py fixture` writes, and the recorded runs of the demo gate in
`analyst-demo.json`, which `build_console_fixture.py demo` reads from a running API, are served only when a test picks one.
A hand-written run carries the chip "Mock-Antwort (Testdaten, nicht erzeugt)".

### The live browser test and the notebook

```bash
# The live browser test against a running console of step 4:
(cd apps/tarifguard && ANALYST_E2E_URL=http://127.0.0.1:3000 npx playwright test -c playwright.analyst.config.ts)
# The demo question on 4700.00 with screenshots, paid (judges, and Claude on route B): ANALYST_E2E_ROUTE=local or claude
(cd apps/tarifguard && ANALYST_E2E_ROUTE=claude ANALYST_E2E_RUNS=1 ANALYST_E2E_URL=http://127.0.0.1:3000 \
  ANALYST_E2E_SHOTS=test-results/claude npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts)
```

- The demo gate, paid (Claude, the source judges and the second check): both demo pairs (4700.00 with 1368.00, 1012.00
  with 1745.00) asked in the stored comparison, each answer held to `e2e/demo-gate.ts`, the accounting per provider read
  from the API's run record. `ANALYST_E2E_RUNS_DIR` is the API's `TARIFHUB_ANALYST_RUNS`. Run it from `apps/tarifguard`:

```bash
ANALYST_E2E_ROUTE=claude ANALYST_E2E_RUNS_DIR="$TARIFHUB_ANALYST_RUNS" ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/demo-gate npx playwright test -c playwright.analyst.config.ts e2e-live/demo-gate.live.spec.ts
```

- The Z6 notebook runs in place: `cd notebooks/z6-change-analyst`, then
  `uv run --no-project --with nbclient --with nbformat --with ipykernel python ausfuehren.py`.

The container packaging of the standalone installation was removed on 13 Dec 2026, see the ADR-030 addendum.
