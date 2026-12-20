## Review verdict

Three findings. No P1 reproduced. The current committed approvals produce the expected counts for all six targets.

### Q1. Can an unsupported link be approved?

**No finding on the pinned data.** All 63 offered bridges held against the recorded inputs. All three Z05 options required confirmation. Invalidating the bridge sentence or heading span correctly produced `approval_void`.

### Q2. Can bridge e cross into another position's section?

**No finding.** Section 2.5 correctly rejected bridge e even with a valid sentence carrying 4700.00. Only Z05 changed from blocked to open. All other 35 rows remained identical, and all 28 previously ticked blocks carried over exactly.

### Q3. Can notice counts or cases disagree with the approvals?

**B-01 · P2 · Criterion B**  
`tools/commentary_rag/evidence_answer.py:1149-1155`

The actual base approvals file produces an incorrect `not_checked` state because it lacks the new `targets` field.

**Reproduction:** Load `HEAD~1:docs/evidence/2026-12-20-evidence-answer/approvals.json` and pass it unchanged to `test_evidence_block1.answer(["4700.00"], approvals)`.

| | Expected | Actual |
|---|---|---|
| Check | `incomplete` | `not_checked` |
| Found | 16 | No counts |
| Shown | 3 | Three cards displayed |
| Entry-into-force notice | `incomplete` | `not_checked` |

The regression test at `test_evidence_block1.py:251-261` reconstructs the previous decisions while retaining the new `targets` field, which masks this discrepancy.

**Correction:** Infer coverage from existing target rows when `targets` is absent.

**B-02 · P3 · Criterion B**  
`tools/commentary_rag/evidence_answer.py:1231-1236,1270-1277`

The missing and stale position branches omit the check entirely.

**Reproduction:** Both `missing-position.json` and `stale-position.json` contain three blocks. Rendering either recorded response produces only one check. Position 1368.00 and the pair each have `check: null`.

Criterion B requires one check per position and pair block without specifying an exception for withheld blocks.

**Correction:** Preserve withholding while supplying the required aggregate check, or explicitly define withheld blocks as exempt from this criterion.

### Q4. Can the text difference show words in neither cell?

**C-01 · P3 · Criterion C, console schema**  
`apps/tarifguard/lib/evidence.ts:366-368`

The console validates substrings instead of complete words.

**Failing test:** In `apps/tarifguard/tests/unit/evidence-answer.test.tsx`, clone `FIXTURES["test-1012.00"][1]` and replace only the text card's `difference.runs` with:

```json
[{"before":"Labor","after":"Patient"}]
```

Expected `parseEvidenceAnswer()` to return `null`. Actual parsing succeeds, and the component renders `«Labor» → «Patient»` as calculated. Neither is a standalone word in either cell.

I reproduced this with both recorded text cards. This is a console validation defect demonstrated by a modified fixture. The Python builder rejects that difference and generates the correct date change for both original inputs.

**Correction:** Validate runs against complete word tokens using the server's tokenization rules.

## Verification

- **104 focused Python tests passed.**
- All 29 recorded console responses parsed successfully.
- Both J8 and J526 produced exactly `01.02.2022` → `01.02.2026`.
- Unknown bridge kind `f` was rejected.
- No frozen paths changed. Working tree remained clean.

The review used the recorded inputs and console fixtures. I did not access BAG originals or protected material, run live services, or write files.