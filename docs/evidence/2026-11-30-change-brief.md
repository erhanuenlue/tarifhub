# Change brief (UC1): offline demonstration on the January and July 2026 editions

Record of the change brief of [ADR-029](../adr/029-change-brief.md) (accepted on 2026-12-01) on the real BAG
editions of 1 January and 1 July 2026. Captured on 2026-11-30 and 2026-12-01 on the macOS host from the
working tree of branch `feat/change-brief` on top of `main` at `c77c91a`, before its commit:
Python 3.13.12, pdftotext 26.02.0, `intfloat/multilingual-e5-large` from the local Hugging Face
cache (revision `3d7cfbda`, offline). No model was called and nothing was booked: the brief
builds no model client and `ANTHROPIC_API_KEY` was unset. The results below are from the code of
that commit.

**What this shows and what it does not.** The brief joins deterministic values, official
documents and verbatim commentary sentences, each checked by code. It quotes; it does not judge
whether a quote explains the change. The recorded model answer it shows for D1 is the answer of
2026-11-20, not a new run; a fresh fixed-top-10 answer for D1 has not been generated.

## Commands

```bash
# Once: the editions into a scratch SQLite database (offline, stub embedder, key unset)
export TARIFHUB_DB_URL="sqlite:///<scratch>/al.db"
env -u ANTHROPIC_API_KEY UV_PROJECT_ENVIRONMENT=<commentary venv> uv run --project services/ingestion \
  --frozen --offline --extra ai --extra dev python -m tarifhub_ingest.cli --manifest data/manifests/bag-al.json
# The brief (Markdown; --format json for the machine-readable form)
HF_HUB_OFFLINE=1 UV_PROJECT_ENVIRONMENT=<commentary venv> uv run --project services/ingestion \
  --frozen --offline --extra ai --extra dev python tools/commentary_rag/change_brief.py \
  --position 4700.00 --position 1368.00 --from 2026-01-01 --to 2026-07-01
```

The import froze 1279 January and 1280 July positions, none flagged, no parse failure. The
manifest (`data/manifests/bag-al.json`, SHA-256 `3a3c98567a51...`) pins every document read.

## D1: 4700.00 and 1368.00, 1 January to 1 July 2026

| | 4700.00 Auftragstaxe | 1368.00 Neugeborenen-Screening |
|---|---|---|
| Values (computed from the frozen records) | 21.6 to 16.6 TP | 59.4 to 64.4 TP |
| Official amendment (sheet found, TP compared) | p. 25: 21.6, 16.6, confirmed | p. 11: 59.4, 64.4, confirmed |
| Full-list PDFs, January / July | p. 1377: 21.6 / p. 1384: 16.6, confirmed | p. 320: 59.4 / p. 320: 64.4, confirmed |
| Commentary's own figures | p. 6: "von 21.6 TP auf 16.6 TP" (and "von 59.4 TP auf 64.4 TP" from the same sentence), quoted beside the frozen step and left to check | p. 6: "von 59.4 TP auf 64.4 TP" (and "von 21.6 TP auf 16.6 TP"), quoted beside the frozen step and left to check |
| Commentary quotes, all found on their page | 11 (2 by number, 9 by the designation "Auftragstaxe"), pages 4 to 6, sections 2.4 and 2.5, neither of them the position's own | 6 by number (the heading of its own section 2.5 and 5 sentences), pages 6 and 7 |
| In force, per the commentary | section 2.4, p. 5, and section 2.5, p. 7: "per 1. Juli 2026", both from sections that only mention 4700.00 | its own section 2.5, p. 7: "Diese Änderung tritt per 1. Juli 2026 in Kraft." |
| Reason and in-force date | to check: no section is the position's own | reason found in its own section (page-checked quotes); in-force date supported |
| Open or noted | three points to check, named in the brief | one point to check (the shared sentence); noted: the tariff stays in evaluation until 30 June 2028 (p. 7) |

Dates by role: the official lists apply from their edition date; the July commentary's title
gives the decision of 9 June 2026, the publication in AS 2026 336 of 24 June 2026 and the
effective date of 1 July 2026, equal to the edition date.

The fresh offline ranking used the question the brief builds from the selection, which for this
selection is dev case D1's question verbatim (SHA-256 `e35d33da1135...`). Its top 10 equals D1's
recorded hybrid ranking with the edition filter in IDs, order and scores
(`tools/commentary_rag/results/2026-11-14-retrieval-corrected.json`, compared on 2026-11-30):
`p6/s2.5/5` and `p7/s2.5/1` stand at ranks 6 and 7, just outside the top 5 of the
[Phase 2 run](2026-11-15-commentary-generation.md). Five of the ten passages hold a sentence the
brief quotes.

The recorded answer shown is the 2026-11-20 agent run of the same question and edition
([evidence](2026-11-20-phase3-d1-agent-run.md)): status `partial`, 17 claims, 6 missing-evidence
items, shown with its text in the development checkout, which holds the local `answer.json` whose
SHA-256 (`aa9ea546...`) the public record names; a fresh clone holds no local answers, so its
briefs (the review copies among them) show the metadata only. The text stays local, as the run's
privacy rule requires. That run never received `p7/s2.5/1`; the brief quotes the in-force
sentences of sections 2.4 (p. 5) and 2.5 (p. 7), each checked on its page.

## Second input: 1006.00, 4707.10 and 6107.35

Requested as `1006`, `4707.10` and `6107.35` (stored as `1006`, `4707.1` and `6107.35`):

- **1006.00 Vitamin D:** 47.7 to 38.2 TP, confirmed on the amendment (p. 4) and both list PDFs
  (p. 68). The commentary names it in the table of the ten highest-turnover positions (section
  2.4, p. 5) with a percentage, not with TP, so "Werte im Kommentar" stays open, and its reason and
  in-force date are to check (section 2.4 is not its own).
- **4707.10:** no change in the compared fields; its published `Kumulierbarkeit` text changes from
  "bis maximal 18 Taxpunkte pro Tag" to "13". The commentary sentence naming 4707.10 (p. 4) and the
  in-force sentence of its section (p. 5) are quoted and left to check (the section is not its
  own); that sentence's "von 18 auf 13 Taxpunkte" (the daily cap) is quoted as a pair left to
  check, since the sentence names 4707.20 too; TP 1.8 is confirmed on the amendment (p. 26) and
  both lists.
- **6107.35:** a `Limitationen` text change that no commentary sentence names: the brief marks the
  reason and the in-force statement as open and says so in words. This is the real missing-evidence
  case; a contradicting official sheet is exercised by the offline tests.

## Links, repeatability and side effects

- On 2026-11-30 each of the six BAG URLs the briefs cite answered HTTP 200 with bytes whose SHA-256
  equals the manifest. The 42 page links of the two briefs that carry a quote, an in-force sentence
  or an official sheet were checked on those downloaded bytes: 42 found on the linked page. The 20
  links of the ranked passages carry no text of their own; they were verified on the local bytes
  as part of the independent review.
- The D1 brief, run twice, was byte-identical (SHA-256 `6fa7dfeb68d4...`).
- `git status --porcelain --ignored` of the repository was the same before and after the runs.
- A malformed position (`47x0`) exits 2 before the model loads.

## Tests

`tools/commentary_rag/test_change_brief.py`: 61 offline tests through `change_brief.main`, on the
committed ingestion fixture workbooks (real BAG rows for 1000, 1368, 4700 and 1779, and the text
fixtures with 4707.1) imported by the real manifest import, generated PDFs read by the real
`pdftotext` and a stand-in e5. They cover the values, the verified quotes and links, the roles and
dates, the value checks with a contradicting official sheet and missing evidence, commentary figures
always left to check, the text changes, the
ranking and D1's question, recorded answers with a matching and a tampered text, the Markdown and
its escaping, the refusals, no model client and no write; and one test per finding of the
independent reviews, each shown to fail on the revision that was reviewed before its fix. Pilot
suite: 1137 passed, 0 skipped.

## Independent review

The independent reviews of this change (OpenAI Codex, `gpt-6.2-sol` at effort `max`, read-only
sandbox, each on a fresh clone) and what was done with each finding are recorded in the pull
request that adds this page, not here, so that a later reviewer of this page reads no earlier
verdict.

## Limits

- UC1: the brief quotes; it does not explain in its own words. A sentence is linked to a position
  only by its literal number or German designation; a designation can stand in a sentence about a
  related position (each quote says how it was linked).
- UC3: dates are separated by role and checked against the edition, but source roles are only the
  manifest's (lists, amendment, commentary); the handbook is not read, contradictions between
  sources are detected only for TP, and the brief's own question is limited to the later edition's
  commentary.
- Z7: links are the BAG download URLs with `#page=N`; whether a viewer opens the page depends on the
  viewer. There is no interface beyond Markdown and JSON on the command line.
