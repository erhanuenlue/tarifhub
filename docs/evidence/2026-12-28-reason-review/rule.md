# Reader, critic and a rewritten instruction: rule fixed before any untouched section was read

Written on 28 December 2026, before any arm had run on an untouched section and before the author's answers were in.
Nothing in this file changes afterwards.

## Questions

For one change of the Analysenliste and one section of the BAG commentary, which sentences give the reason?

- **A1:** does a larger model as the reader help?
- **A2:** does a second model, the critic, help?
- **A3:** does a program (GEPA) write a better instruction for the reader than we did by hand?

Any answer is a result. "Not shown" is one of them.

## Material and reference

66 changes in 42 sections of eleven editions of the commentary (`experiments/reason-review/data/cases.json`). Three groups:

| Group | Changes | Sections | Used for |
|---|---:|---:|---|
| learn | 24 | 13 | GEPA learns from them. By rule the editions from July 2025 on, the ten changes judged on 24 December 2026 among them |
| select | 12 | 10 | GEPA chooses the best instruction on them |
| untouched | 30 | 19 | the measurement: no instruction was written with, improved with or chosen with them |

The older sections were split by a script with a fixed seed, those on 1368.00 set to select, before anybody had judged one of the 56 new
changes. Sections stay whole. Of the 30 untouched changes 21 are clear and 9 borderline ("one change or two?").

The reference is the author's judgement on a sheet that shows each section as numbered sentences, with the printed page beside it, and no
answer of a model. A reason explains why the particular change occurred (ADR-035). A sentence may both describe the change and give its
reason. A sentence that only repeats the change is no reason. A change counts as judged only if he confirmed that he read it.

- A change marked «nicht entscheidbar» is left out and counted.
- A change he did not finish is left out and counted.
- A reason he names elsewhere is only reported.

## Unit and words

**The unit is one change.** *Error-free* («fehlerfrei gelesen»): the set of sentences an arm shows as the reason equals the set he ticked;
both empty counts as equal.

- Every arm of the comparison has three passes. A pass is error-free if its set equals his. A change is error-free in an arm if at least
  two of its three passes are. Sentences are never voted on.
- An answer is *unreadable* if it was cut or refused, is no JSON of the schema, leaves a sentence out, names one twice or invents one. A
  field beyond the schema is ignored. An unreadable answer, of the reader or of the critic, is asked for once more (the small model with seed + 100). If the second one is
  unreadable too, the pass is not error-free and is listed. An unreadable reading shows no sentence. A sentence whose check is unreadable is
  not shown.
- A request that brings no answer at all (no connection, a server error) is not an answer. It stops the run at once, and the same command
  goes on with what is missing. This holds for GEPA too, where such an error must not count as a score of 0.
- Sentences wrongly shown and wrongly missed are summed over the three passes.
- `score.py` refuses an arm with a missing answer, also for a change that is not counted.

## The arms

All readers get the same request, built by one function: the instruction, the change, its positions, the date, the section as numbered
sentences with their page, and one fixed last line. The critic gets one request for each marked sentence: its instruction, the change, the
section's title, the sentence with up to three before and two after it, and a line of code that sets the positions the sentence names
against those of the change. The critic can only strike a sentence, it cannot add one. «bleibt» stays; «weg» and «unklar» are not shown.

| Arm | Reader | Instruction | Critic | Passes |
|---|---|---|---|---:|
| S | small, `qwen3:4b-instruct-2507-q4_K_M` | by hand | none | 3 |
| L | large, `claude-sonnet-5-6` | by hand | none | 3 |
| SC | the stored answers of S, pass by pass | by hand | `claude-sonnet-5-6`, with code's line, no second reading | 3 |
| SG | small | GEPA's | none | 3 |

Parameters: the small model with temperature 0, seed = number of the pass, a context of 8192 tokens and the JSON schema as the format; the
large one with effort medium, 16,000 output tokens at most and the same schema.

**Described only**, one pass each, after the four arms: today's instruction of the product, adapted to this request; L with the critic; the
small model as its own critic; the critic without code's line; a second reading allowed. They get no test, and no word like "better" is
drawn from them.

## GEPA

It starts from the instruction by hand, learns on learn and chooses on select. Score of one change: F1 over the reason sentences, 1 if both
sets are empty, 0 if the answer is unreadable. The writer of new instructions is `claude-opus-5-6`, effort high; it sees cases of learn
only. A new instruction is German, has at most 4,000 characters, no position number and no quotation of ten or more words from a section;
code rejects others. At most 500 metric calls, mini-batches of 3, seed 0. The highest score on select wins, on a tie the earlier
candidate. That score is no result, because it chose the winner.

GEPA needs at least 16 judged changes in learn and 7 in select, counted after leaving out the undecidable ones; the ten of 24 December
count. Otherwise it does not run, and A3 is reported as not carried out. If it keeps the instruction by hand, A3 reads: it found nothing
better, and SG is not run.

## The comparisons

In this order, each with the exact two-sided sign test over the changes where exactly one of the two arms is error-free:

1. A1: L against S
2. A2: SC against S
3. A3: SG against S

*Shown* means p below 0.05, for example 6 to 0, 8 to 1, 10 to 2 or clearer; 5 to 0 is not enough. Shown in either direction opens the next
comparison, and the direction is named. If one is not shown, those after it are hints only. With fewer than 20 judged untouched changes
nothing is tested, only described.

Always beside it:

- the number of L next to A2, or it would look as if working together helped where only the stronger model did;
- the count over sections, because changes of one section hang together: per section the arm with more error-free changes wins, ties drop
  out, described only;
- the count over the clear changes;
- sentences wrongly shown and wrongly missed;
- time, tokens and cost of each arm over the counted changes, the borrowed answers of S included.

## What is fixed, and how it is kept

One function sends every request, for the page, the runner and GEPA alike. It takes the group from the change and from the words of the
request. It refuses an untouched section while a file of the table differs, while the judgement file is missing or not committed, while
this file or the judgement differs from the commit that brought the judgement in, while that commit changed any other file, or while the
tree holds a change outside the folder of the stored answers. A request to the local model is checked once more when its turn comes. The
SHA-256 of this file stands in the pull request before the judgement comes in. GEPA's winner joins by a commit that adds this one file, and
the runner compares it with the stored search and with that commit.

The runner writes each answer once and never asks again for a stored one. No run is repeated for a nicer number. If all runs together reach
USD 40, they stop, the local ones too.

*28 December 2026: frozen a second time, before any arm had run and before the judgement came in, because a recheck had left seven points
open in the code that sends, stores and reports, and correcting them changed five of the files below.*

## Limits known in advance

- **One judge.** The author is the only judge, and he has read most of these commentaries for other questions.
- **The changes were drafted by a model.** Each one is given as one sentence that a model drafted and that was checked against the PDF. In
  the product it comes from the official list. A model had read all sections before, to draft that list; neither instruction, GEPA nor this
  repository uses anything else from that reading.
- **The judge saw more.** He also saw the printed page; the readers get the numbered sentences only.
- **30 changes find only a large effect.**
- **The passes of the small model are hardly independent.** At temperature 0 another seed changes little.
- **Both instructions by hand were written with the ten known changes in view** and tried on them. Every number on those ten is too
  favourable for both.
- **One language, one kind of document.**

## The frozen files

SHA-256 of each file, from `python -m reason_review.freeze`:

| File | SHA-256 |
|---|---|
| `experiments/reason-review/data/cases.json` | `5d40801a499fe27f71a93edd1b206f774a9d72b1bd5c085a3dabcbb20de06481` |
| `experiments/reason-review/data/gegenleser-von-hand.txt` | `1d610bf2aa1ff773a2d8d5bf8d44f52f77abad47ef58561f0e099b800f8771c9` |
| `experiments/reason-review/data/leser-produkt.txt` | `873e6f1d61088c1c9f333dcb8cde7def1c44b1ef736f297630e4eec86ecebffa` |
| `experiments/reason-review/data/leser-von-hand.txt` | `16f90b39dd9d069351640de202a40c2027d4cebecbbb5d8ec49df4c582be3643` |
| `experiments/reason-review/reason_review/__init__.py` | `7508ea49f17fcc4734db34c0d979fe6224318516730651817b95c1301bafdf3e` |
| `experiments/reason-review/reason_review/cases.py` | `03615c4ffd19ffbf91790587da5527545f6751aaf7f02a9e9177acbcf2a07b2f` |
| `experiments/reason-review/reason_review/config.py` | `068d0b139eb995bd25c4b17474a98f04e87d960f16ca53ac97fdac31728fafd6` |
| `experiments/reason-review/reason_review/flow.py` | `9e77438536638aa577926721c3ca21af593e4c88d0fb187f261d5ade2dbbd430` |
| `experiments/reason-review/reason_review/freeze.py` | `9d322d20c20d5f56c3364bfe630c63194e4cb6d4c2d4e29f340ae676e30941e5` |
| `experiments/reason-review/reason_review/judgement.py` | `52ebc8997fcf05dcfafb8092d631e08a8dee6ee0c073f1c0820f406ba60401ad` |
| `experiments/reason-review/reason_review/models.py` | `965136326674c4322f8a0ee60e9f25cecfbdb2cb2fb8cb0ba9be80963f5d7ad9` |
| `experiments/reason-review/reason_review/optimise.py` | `f1e3d8c746443c92dedd75b78d7a737deb22e502120da0ddeb7c6bea7ab961b8` |
| `experiments/reason-review/reason_review/request.py` | `6d49f98d6bbb842ffafa93cb77d6e02aae1862b4fa9cc84e14e053a060bdc611` |
| `experiments/reason-review/reason_review/runner.py` | `5eeb204f160e10ed899aaa176175a07a634451356a605d6495013a25e65ff46c` |
| `experiments/reason-review/reason_review/trace.py` | `586d4bdf2f150789b9ca7f878f1fb41624a49c431cbaeb2e7b40f6932527d383` |
| `experiments/reason-review/pyproject.toml` | `c6cb6dc4937a13216c0c2679b7235212feacd1c3d2e5b3a2f42fc7e0a9cbbe14` |
| `experiments/reason-review/uv.lock` | `9a93f9a133dc7959a399b869c1868bdaebb23907ed9208f44f98aafcd3d24c37` |
| `docs/evidence/2026-12-28-reason-review/score.py` | `4f2e5d5dcf9031d30cb7bf7f06699de445552d94771f9eb5a547f36372239051` |
