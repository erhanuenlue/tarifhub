# The two freezes of the rule

Both stand before the judgement and before any arm. `python -m reason_review.freeze` prints the table of a state.

| | Commit in the pull request | Time (Swiss) | SHA-256 of rule.md | Reason |
|---|---|---|---|---|
| State given to the review | `0c206e02` | 28 December 2026, 21:29 | `c94fc54dfa7e1ce63d4796696b861a3f28c62ea83aaec8526256c63efdac8b94` | first version |
| First freeze | `8973e6bd` | 28 December 2026, 21:46 | `de1143c9beefab8e1523cf5eb6631e2b825cd96cb15ef2314e09aa524d7ce795` | the review had reported 19 findings; they were worked through in one round |
| Second freeze | `8e68f138` | 28 December 2026, 22:30 | `6061b966abec0ddab318fbc21526f48a684186afe81b2bdec24e17364bbb6fcb` | the recheck had left seven points open in the code; the author allowed one more round |

**What the second freeze changed.** Five files of the table: `models.py`, `freeze.py`, `runner.py`, `optimise.py` and `score.py`. In rule.md only their
SHA-256 and one dated sentence. The text from "Questions" to "The comparisons" and the limits are word for word those of the first
freeze. The cases, the three instructions and the request builder are unchanged. The old and the new `score.py` gave the same result in
every field on 60 invented, complete measurements; the new one also refuses an incomplete arm when no judgement counts, and its sentence on
A3 says what is missing.

**What the first freeze changed.** Besides the code, three sentences in "Unit and words" became more exact after the review: a field beyond the
schema is ignored, a request without an answer stops the run at once, and an arm must be complete for changes that are not counted too. In
"What is fixed" the checks were described as corrected.

**No arm had run.** Before the second freeze the stored files were checked: 22 live runs, all on the ten known changes A01 to A10, no folder of
answers, no file of a search.

The four runs of the independent review stand word for word in [review](review/runs.json): the [review](review/codex-review.txt), the
[recheck](review/codex-recheck.txt), the [recheck of the seven points](review/codex-recheck-seven.txt) and the
[recheck of the one finding it brought](review/codex-recheck-a3.txt).

## The model call, repaired afterwards

The rule was never changed after the second freeze. What changed once more is the technical call, and it has a file of its own:
[call-v2.md](call-v2.md).

| | Commit in the pull request | Time (Swiss) | What it fixes | Reason |
|---|---|---|---|---|
| Repaired call | the commit that adds `call-v2.md` alone | 29 December 2026 | seven files of the code that asks, stores and guards; not the rule, the count, the cases, the judgement or an instruction | the first search had to be [discarded](discarded-search/README.md): 53 of 277 answers of the small reader were unreadable, for two reasons that lay in the call and in the answer form |

`rule.md`, `score.py`, `cases.json`, `judgement.json` and the three instructions written by hand are byte for byte those of the
second freeze; a test compares them with their SHA-256 from before the restart. The repair came after the judgement and before any
arm had read an untouched change. Its reasons come from changes of the groups learn and select only. The runner accepts the seven
repaired files only through `call-v2.md`, which must have come in by a commit of its own at a state without any stored answer.
