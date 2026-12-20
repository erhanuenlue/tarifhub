# Read-only review of one ticket diff (TarifHub, evidence answer)

You are the one independent, read-only review that this repository's AGENTS.md (section "Review") allows for
this ticket. The working directory is a throwaway repository with two commits: `HEAD~1` is the base
(main at dddb2334), `HEAD` is the ticket's head (05aad5cc). Review only `git diff HEAD~1 HEAD` against the
acceptance criteria below. Write no file. Do not run anything that writes outside a temporary folder.

Do not open or search for: anything under `tools/commentary_rag/local/`, `data/raw/`, any edition or manifest
dated 2027, frozen or protected evaluation question sets, or holdout material of the family split. None of it is
needed. The BAG originals are not in this repository; the recorded inputs `tools/commentary_rag/evidence_block1.json`
and the console fixtures `apps/tarifguard/tests/fixtures/evidence/*.json` stand for them.

## Context

The evidence answer (`tools/commentary_rag/evidence_answer.py`) is built by code from stored, checked evidence. No
model writes, orders or judges it. A commentary sentence is shown only with an approval from
`docs/evidence/2026-12-20-evidence-answer/approvals.json`, which `tools/commentary_rag/approval_sheet.py read` derives
from the author's filled sheet `approval-sheet.md` and the generated `sheet-state.json`. Every approval binds one
sentence, one position or pair, one role, and one bridge per position that makes its link to the position visible.
The answer checks each bridge again when it is built (`_bridge_holds`); an approval whose bridge no longer holds is void.

## Acceptance criteria

A. Entry into force (commit 1)
- A fifth bridge kind "e" (section bridge) is offered for a position only where the bridges a to d offer nothing, and
  only if the title of the sentence's own section names no position number. A section whose title names a position
  belongs to that position; its sentences get no bridge e to another position.
- The bridge is one other sentence of the same section and document, without problems, that carries the position by
  its number or by the workbook row's designation (as kind c reads it). Each such sentence is one option, printed in
  full with its page; the author must confirm it ("Brückensatz stimmt"), as for kind d.
- The printed text says what the bridge shows and what it does not.
- `_bridge_holds` checks kind e again: the bridge sentence's segments hold (span and hash), it lies in the same
  document and section as the approved sentence, the section title bound in the bridge still names no position, and
  the bridge sentence still carries the number or the designation re-read from the workbook row.
- The reader (`_decide`) demands the confirmation for e as for d. The console (`apps/tarifguard/lib/evidence.ts`,
  `components/analyst/EvidenceAnswerView.tsx`) knows kind e and still refuses an unknown kind.
- In block 1 exactly one row (Z05) changed, from blocked to open; every other row kept its checksum; the author's ticks
  were carried over mechanically only to blocks whose checksum is unchanged.

B. Notices (commit 2)
- Where a role has no approved sentence, and once per position block and pair block, the answer states the state of
  the check, computed from the rows the approvals file keeps for that target: nothing found; complete (every found
  sentence decided, none under this role); incomplete (counts by class of reason, or undecided).
- Texts fixed and in a closed list shared by code and console; counts are structured fields; no text, page or row ID of
  a sentence that is not approved appears anywhere in the answer; `approval_void` keeps its meaning; schemas strict.
- Added beyond the three cases: "not checked" for a target the sheet did not search.

C. Text difference (commit 3)
- A text card names what changed between from_text and to_text (the hash-checked workbook cells), by words; a line
  break or spacing is no difference; few and short runs are shown, otherwise one fixed statement; marked "berechnet";
  both wordings stay printed in full. On the recorded rows, 1012.00 (J8) and 1745.00 (J526) each show exactly
  "01.02.2022" -> "01.02.2026". The console renders it under a strict schema.

## Questions

1. Can a row be approved, or stay approved in the answer, whose link to the position the data does not show?
2. Can bridge e reach a sentence of a section that belongs to another position?
3. Can the notices' counts or cases disagree with the approvals file?
4. Can the text difference show words that are in neither cell?

## Reporting rules

- Report only defects that break one of the acceptance criteria above or an invariant of the repository: an AI on the
  value path, holdout content exposed, a secret in the repository. Skip style, hardening, refactoring and inputs that
  the pinned project data cannot produce.
- A finding counts only with a reproduction on the pinned data (the recorded inputs, the fixtures, the committed
  approvals) or with a failing test you describe exactly (file, inputs, expected and actual result).
- Propose a severity (P1, P2, P3); the author decides it.
- For each finding: id, severity proposal, file:line, the criterion or invariant it breaks, the reproduction, and a
  one-line suggested correction. If you find nothing, say so per question.
- Answer in English, plainly, without an em-dash.
