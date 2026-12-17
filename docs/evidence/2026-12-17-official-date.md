# Change Analyst: the official line names the edition's date for a text-only change

Record of 2026-12-17, issue [#199](https://github.com/erhanuenlue/tarifhub/issues/199) (the date half, as a display fix), on main
`3b0806e`. The line "Amtliche Änderung (aus dem Brief, nicht vom Modell)" of an answer showed a date only where the tax points
changed. For 1012.00 and 1745.00, whose remarks change, the date therefore stood neither on that line nor, in the recorded runs,
in a released statement.

**Development check, not an evaluation result.** Only the console changed. No holdout, no frozen Z4 question and no 2027 material was
opened. The release gate, the code confirmation, the judges, the second check and the facts sent to the model are unchanged.

## Result in short

- **REPLAY, 19 development positions:** nine of the ten text-only lines now carry "gültig ab 1. Juli 2026 (Stichtag der Fassung)",
  1762.00 says why it has none, and the nine step lines are unchanged.
- **LIVE, both routes:** the lines of 1012.00 and 1745.00 show that date, also on the local route, where no statement of the model was
  released. Their buttons open the amendment on pages 5 and 19, with the position's row marked.
- **LIVE, control:** the line of 4700.00 is unchanged.
- Three live runs, USD 0.77 in total.

## The rule

| What the brief says | What the line shows |
| --- | --- |
| tax-point step, confirmed by the amendment | the step and the date, as before; no date where the commentary's own section states another one |
| changed text, confirmed place in the amendment, supported edition date, no such contradiction | "gültig ab 1. Juli 2026 (Stichtag der Fassung)" |
| changed text, the commentary's own section states another date | "kein Datum, weil der Kommentar ein anderes Datum nennt als die Fassung (siehe «Abdeckung»)" |
| changed text, no supported edition date | "kein Datum, weil der Brief kein Datum der Fassung belegt" |
| changed text, the amendment does not list the position | "kein Datum, weil das Änderungsdokument die Position nicht aufführt" |
| changed text, otherwise no confirmed place in an amendment | "kein Datum, weil der Brief keine bestätigte Stelle im Änderungsdokument hat" |
| no change, or a removed position | neither date nor reason, as before |

The fourth reason exists because the third would be false where the brief holds no amendment document at all. No development position
is in that state. The line is a function of the brief and its anchors; a test renders it with every recorded and hand-written run of
the fixtures and gets the same text.

## The reproduction

The first commit of this change holds only the test. On the code of main `3b0806e` it fails because the line has no date, and
the other 142 unit tests pass:

```text
Expected: "gültig ab 1. Juli 2026 (Stichtag der Fassung)"
Received: "Position 6107.35:Taxpunkte unverändert; veröffentlichter Text geändert (Limitationen), Wortlaut vorher und nachher
           im Brief obenÄnderungsdokument S. 28 öffnen"
```

With the change all 182 unit tests pass. No assertion that pins the earlier wording was changed.

## The 19 development positions (REPLAY)

From the committed briefs, read in place by `tests/unit/official-line.test.tsx`. For every position `valid_from` is 2026-07-01, and
each of the 18 anchors belongs to the amendment of that edition.

| Position | Change | Date on the line | Amendment page | `in_force` |
| --- | --- | --- | --- | --- |
| 1006.00 | 47.7 → 38.2 | as before | 4 | to_check |
| 1245.00 | 9 → 8.1 | as before | 7 | to_check |
| 1368.00 | 59.4 → 64.4 | as before | 11 | supported |
| 1374.00 | 13.1 → 11.8 | as before | 12 | to_check |
| 1727.10 | 54.9 → 43.9 | as before | 17 | to_check |
| 1749.00 | 22.5 → 18 | as before | 20 | to_check |
| 1779.00 | new, 73.3 | as before | 22 | supported |
| 3396.00 | 47.7 → 42.9 | as before | 24 | to_check |
| 4700.00 | 21.6 → 16.6 | as before | 25 | to_check |
| 1012.00 | text | new: 1 July 2026 | 5 | supported |
| 1474.10 | text | new: 1 July 2026 | 14 | to_check |
| 1653.00 | text | new: 1 July 2026 | 15 | to_check |
| 1745.00 | text | new: 1 July 2026 | 19 | to_check |
| 1762.00 | text | none: the amendment does not list the position | none | open |
| 4707.10 | text | new: 1 July 2026 | 26 | to_check |
| 4707.20 | text | new: 1 July 2026 | 27 | to_check |
| 6107.35 | text | new: 1 July 2026 | 28 | to_check |
| 6203.56 | text | new: 1 July 2026 | 29 | to_check |
| 6500.50 | text | new: 1 July 2026 | 205 | to_check |

## The console (MOCK)

The line of 6107.35 on a recorded run that releases nothing. The button requests page 28 of the document `ea19b151…`. The mock
answers "found" for every page it does not know, so it proves the request, not that the position stands there.

![The official line of 6107.35, MOCK](2026-12-17-official-date/mock-official-date-6107.35.png)

## Live runs (LIVE)

Through the console of a native installation of this session, both checks in their committed mode.

| | Claude, 1012.00 and 1745.00 | Local, 1012.00 and 1745.00 | Claude, 4700.00 (control) |
| --- | --- | --- | --- |
| Run | `ca-20261217T092652Z-4b102da1` | `ca-20261217T092920Z-4c48f9f0` | `ca-20261217T092745Z-c55cccbe` |
| Date on the official line | 1 July 2026 on both | 1 July 2026 on both | 1 July 2026, text unchanged |
| Button opens | page 5 and page 19 of 210 | page 5 and page 19 of 210 | page 25 of 210 |
| Statements generated, released, withheld | 5, 2, 3 | 3, 0, 3 | 13, 10, 3 |
| Source check: calls to luna, astra | 11, 1 | 5, 1 | 13, 1 |
| Second check: statements asked, withheld | 1, 0 | 0 (none left to ask) | 9, 0 |
| Seconds | 39.5 | 42.8 | 56.4 |
| Generation, USD | 0.0833 | 0 | 0.1379 |
| Source check, USD | 0.0515 | 0.0287 | 0.0772 |
| Second check, USD | 0.0393 | 0 | 0.3517 |
| Sum, USD | 0.1741 | 0.0287 | 0.5668 |

Calculated cost by provider: Anthropic USD 0.2212 (generation), OpenAI USD 0.5484 (source check 0.1574, second check 0.3910), in all
USD 0.7696 of the safeguard of USD 50. No run was repeated.

Both routes show the same text for the two positions: "Taxpunkte unverändert; veröffentlichter Text geändert (Bemerkungen), Wortlaut
vorher und nachher im Brief oben; gültig ab 1. Juli 2026 (Stichtag der Fassung)".

![The official lines on the Claude route, LIVE](2026-12-17-official-date/live-claude-1012-1745.png)

![The official lines on the local route, LIVE](2026-12-17-official-date/live-local-1012-1745.png)

The opened pages: [page 5](2026-12-17-official-date/live-claude-1012-1745-page-5.png) and
[page 19](2026-12-17-official-date/live-claude-1012-1745-page-19.png), Claude route.

## Limits

- **One pair of editions.** All 19 positions compare 1 January with 1 July 2026. Over a longer span the line names the later edition's
  date, which is tested only on an altered copy of a brief.
- **The button shows where the amendment lists the position.** The brief compares the tax points the amendment prints, not a text's
  wording. The line does not say that the amendment confirms the new wording.
- **The model's own date sentences are still decided by the gate.** In the recorded runs on this question they were withheld. In the
  Claude run above the code released "Die Änderungen treten per 1. Juli 2026 in Kraft.", because that wording is one of its fixed
  forms. Whether such a sentence appears depends on the model's wording, the official line does not.
- **Not judged by a person yet.** Erhan has not read the lines of 1012.00 and 1745.00 against the BAG original.

## Rerun

```bash
(cd apps/tarifguard && npm ci && npm run lint && npm run typecheck && npm run build && npm test)
(cd apps/tarifguard && npx vitest run tests/unit/official-line.test.tsx)
```

LIVE and paid, against a native start ([commands](../agents/change-analyst.md)) with July 2026 imported, `ANALYST_E2E_ROUTE` being the
route the API runs:

```bash
(cd apps/tarifguard && ANALYST_E2E_ROUTE=claude ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/official-date \
  npx playwright test -c playwright.analyst.config.ts e2e-live/official-date.live.spec.ts)
```
