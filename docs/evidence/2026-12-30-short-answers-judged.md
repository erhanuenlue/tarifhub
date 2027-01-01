# The six short answers of the main page, judged by the author

**On 30 December 2026 the author judged all six short answers that `/change-analyst` shows under «Antwort». All six were correct; two were also complete and useful. The four others left something out: 4700.00 did not give the reason, and 1012.00, 1745.00 and the pair of the two did not say what the changed date refers to. The code was changed, and he judged those four again on 31 December: three passed, 4700.00 was correct and complete but not useful, because the reason stood too far down. The code was changed once more, and in a third round 4700.00 passed. All three rounds stand below.**

| | |
|---|---|
| Question | Is each short answer correct, complete for the question asked, and useful? |
| Who | Erhan Ünlü, author of the project and its human reference. He approved the sentences himself earlier and knows the answers. |
| Cases | all six questions of the main page, no sample |
| Rule | [rule.md](2026-12-30-short-answers-judged/rule.md), in German, fixed before the sheet was handed out and not changed since (sha256 `53f8cc49…`). Passed means three times «Ja» |
| Round 1 | 30 December 2026, copied from the sheet at 20:14 (Swiss time), console at `35653bca` ([his export](2026-12-30-short-answers-judged/round-1.txt); on 1 January 2027 the author had one sentence taken out of his first remark, because by his account it was not true; the ratings and everything else are unchanged) |
| Round 2 | 31 December 2026, copied from the sheet at 08:57 (Swiss time), console at `55caba9a` ([his export, unchanged](2026-12-30-short-answers-judged/round-2.txt)) |
| Round 3 | 31 December 2026, copied from the sheet at 10:18 (Swiss time), console at `48535a36` ([his export, unchanged](2026-12-30-short-answers-judged/round-3.txt)) |

## Result

| Question | Round 1: correct | complete | useful | passed | Round 2: correct | complete | useful | passed |
|---|---|---|---|---|---|---|---|---|
| 4700.00 with 1368.00 | yes | yes | yes | yes | unchanged, not judged again | | | |
| 1012.00 with 1745.00 | yes | no | no | no | yes | yes | yes | yes |
| 4700.00 | yes | no | no | no | yes | yes | no | no |
| 1368.00 | yes | yes | yes | yes | unchanged, not judged again | | | |
| 1012.00 | yes | no | no | no | yes | yes | yes | yes |
| 1745.00 | yes | no | no | no | yes | yes | yes | yes |
| **Yes** | **6 of 6** | **2 of 6** | **2 of 6** | **2 of 6** | **4 of 4** | **4 of 4** | **3 of 4** | **3 of 4** |

**Round 3** held only what had changed after round 2, one answer:

| Question | Round 3: correct | complete | useful | passed |
|---|---|---|---|---|
| 4700.00 | yes | yes | yes | yes |

So each of the six has passed in the last round that judged it: two in round 1, three in round 2, one in round 3. What he judged in round 3 landed unchanged as `c4c682ff` ([#309](https://github.com/erhanuenlue/tarifhub/pull/309)): the two commits hold the same files.

A later yes does not turn an earlier no into a yes. The rounds are not added up: each later round holds only the answers whose display had changed. The rule sets no limit to the number of rounds.

**What was missing in round 1,** in his words (extracts, the whole remarks stand in the export):

- 4700.00: «Der Ausschnitt zu transAL-2 nennt nur den Zeitpunkt. Für das Warum muss man den Kommentar nachlesen.»
- 1012.00 with 1745.00: «Beide Tarife und Daten stimmen. Wofür die Daten stehen, fehlt.»

**What was not useful in round 2,** again in his words (extract):

- 4700.00: «Der Tarifwechsel von 21.6 auf 16.6 TP ist sofort klar. Warum gerade CHF 5 gekürzt werden, erfährt man erst unter dem zweiten «Grund der Änderung», nach der früheren Empfehlung von CHF 10.»

**What followed.** The cause and the general rule that replaced it stand in [a record of their own](2026-12-30-short-answer-reasons.md). Which answers had to be judged again was decided by a checksum over everything the display says ([excerpt.py](2026-12-30-short-answers-judged/excerpt.py)). What was new each time went into the checksum first: the sentences that give the reason or describe the change before round 2, the note under a shortened list before round 3. Where the checksum did not change, the pictures are the same to the pixel: 4700.00 with 1368.00 and 1368.00 in round 2, all but 4700.00 in round 3.

**What he left as an option in round 3:** «Den ausführlichen EDI-Entscheid könnte man für bessere Lesbarkeit in die ganze Antwort verschieben.» This was not done: the answer had passed, and every change of the display needs a new round. The exports of rounds 2 and 3 also hold his yes to the three new wordings on the console, asked apart from the judgement.

| Question | Checksum in round 1 | Checksum in round 2 | Checksum in round 3 |
|---|---|---|---|
| 4700.00 with 1368.00 | `82b85675` | `82b85675` | `82b85675` |
| 1012.00 with 1745.00 | `b4df94fb` | `c8383eea` | `c8383eea` |
| 4700.00 | `ad39e20a` | `220192d5` | `61a3ec41` |
| 1368.00 | `a3911ec0` | `a3911ec0` | `a3911ec0` |
| 1012.00 | `65b5ba71` | `a919ca67` | `a919ca67` |
| 1745.00 | `442b9e13` | `81130317` | `81130317` |

## What the model gets first

The same day a script counted, for the same six questions, how many of the approved sentences that explain a change already lie in the passages the model gets before it writes ([result.txt](2026-12-30-short-answers-judged/count/result.txt)). It ran on the author's Mac at `35653bca`, on the stored comparison of the demo, with the embedding model of the product and without a language model.

| Question | The product | Simple search, same number of passages | The product without the pick of the section reader |
|---|---|---|---|
| 4700.00 with 1368.00, sentences approved as reason | 2 of 7 | 3 of 7 | 2 of 7 |
| 4700.00, sentences approved as reason | 0 of 4 | 2 of 4 | 2 of 4 |
| 1368.00, sentences approved as reason | 3 of 3 | 0 of 3 | 2 of 3 |
| 1012.00 with 1745.00, the describing sentence, counted once for each position | 2 of 2 | 2 of 2 | 2 of 2 |
| 1012.00, the describing sentence | 1 of 1 | 1 of 1 | 1 of 1 |
| 1745.00, the describing sentence | 1 of 1 | 1 of 1 | 1 of 1 |

- **It describes, it does not decide.** The questions overlap, so there is no total, and no threshold was set. The figures of the product were largely foreseeable: the rule names earlier starts, and a rehearsal had already matched the four of them that were stored.
- **Why the simple search shows 3 of 7 for the pair and the rule 4 of 7.** The rule took its figure from the search stored with the answer. That one sorts the two numbers and asks for «1368.00 und 4700.00»; a run of the main page, and so this count, asks for «4700.00 und 1368.00». The embedding model reads the whole question, and with the other order it ranks differently. `result.txt` reports it as «Suche wie gespeichert: NEIN». The rule was not changed afterwards. Both figures are above the 2 of 7 of the product.
- **Why 4700.00 starts without a reason.** The section reader assigns to 4700.00 three sentences of section 2.5, which belongs to 1368.00 and only mentions 4700.00. They take the places before section 2.4, where the reason stands.
- **What it means for a user.** Only the draft of the model depends on these passages, and the model may search again. The short answer and the whole answer do not: code builds both from approved sentences. On 31 December the same was counted with each of the 174 changed positions asked alone: they hold 188 of the 212 sentences approved as reasons, 132 of these one sentence that explains 132 positions ([record](2026-12-31-own-section-first.md#the-start-without-asking-a-language-model)). A start with the reasons of 4700.00 in front was measured on drafts. It did not meet its rule and is not in use ([record](2026-12-31-own-section-first.md)).

## Limits

- One judge, who builds the system and knows the answers. The judgement is not independent.
- Six questions on four positions and one pair of editions. The answers to 1012.00 and 1745.00 are nearly the same, so six judgements are not six independent cases. They say nothing about the other changed positions.
- In rounds 2 and 3 he knew what had been missing and what had been changed. An answer that is repaired until it passes shows that the named fault is gone, not how a new answer would fare.
- Whether a person without prior knowledge understands the short answers was not tested.

## Commands

From the root of the repository, this prints for each question the checksum of round 1 and that of the last round, computed from the stored answers:

```bash
python3 -B - <<'PY'
import json, sys
sys.path[:0] = [f"docs/evidence/2026-12-30-short-answers-judged{part}" for part in ("", "/count")]
import auszug, excerpt
for name, positions in excerpt.FRAGEN.items():
    with open(f"apps/tarifguard/tests/fixtures/evidence/real-{name}.json", encoding="utf-8") as f:
        answer = json.load(f)[0]
    print(name, *(form.pruefsumme(form.auszug(answer, positions))[:8] for form in (auszug, excerpt)))
PY
```

The checksum `220192d5` of 4700.00 in round 2 comes from the form `excerpt.py` had before round 3. That form is not kept here.

The count needs the files of the BAG in `data/raw/bag/al/` and the comparison store of the demo; `DEMO_SPEICHER` names the store if it lies elsewhere:

```bash
TARIFHUB_REPO="$PWD" bash docs/evidence/2026-12-30-short-answers-judged/count/zaehlen.sh
```

It works on a copy and calls no language model. Since the run of 30 December only a comment and three messages of this script were shortened, and its checksum list was written anew; what it counts is the same. `result.txt` is the output of that run without its last line, which named a file on the author's computer.
