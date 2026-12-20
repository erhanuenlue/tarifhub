# Recheck of one correction round (read-only)

This is the one recheck that this repository's AGENTS.md (section "Review") allows after a correction round. The
working directory is a throwaway repository: `HEAD~2` is the base (main at dddb2334), `HEAD~1` the reviewed head
(05aad5cc), `HEAD` the correction (d395d42a). Recheck only `git diff HEAD~1 HEAD` against the three findings of the
review below. Report whether each correction holds, and only a new defect that the correction itself introduces and
that breaks one of the ticket's acceptance criteria or an invariant (an AI on the value path, holdout content exposed,
a secret in the repository). Do not re-review the rest of the ticket. Write no file.

Do not open or search for: anything under `tools/commentary_rag/local/`, `data/raw/`, any edition or manifest dated
2027, frozen or protected evaluation question sets, or holdout material of the family split.

## The findings

- B-01 (P2), `tools/commentary_rag/evidence_answer.py`: an approvals file without the new `targets` field (the base
  file `HEAD~2:docs/evidence/2026-12-20-evidence-answer/approvals.json`) made 4700.00 read `not_checked` instead of
  `incomplete` with 16 found, 3 shown, 7 read and not shown, 4 without a link, 2 page check. Suggested correction:
  infer coverage from existing target rows when `targets` is absent.
- B-02 (P3): withheld blocks (stale or missing position, and the pair) carry no check. Suggested correction: supply a
  check, or define withheld blocks explicitly as exempt.
- C-01 (P3), `apps/tarifguard/lib/evidence.ts`: the console validated a text run as a substring, so
  `{"before":"Labor","after":"Patient"}` on the text card of `FIXTURES["test-1012.00"][1]` parsed. Suggested
  correction: validate runs against complete word tokens using the server's tokenization rules.

## Reporting rules

- Per finding: holds / does not hold, with the evidence (a reproduction on the pinned data or a test).
- A new finding counts only with a reproduction on the pinned data or a failing test you describe exactly. Skip style,
  hardening and inputs that the pinned project data cannot produce. Propose a severity; the author decides it.
- Answer in English, plainly, without an em-dash.
