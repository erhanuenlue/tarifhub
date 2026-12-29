# Rule of the measurement: the judges against 100 further answers the author rated

Draft of 28 December 2026. It becomes binding when it is committed and pushed with the answers' digests, before the author sees the sheet and before any judge is called. Afterwards nothing in it changes. Words in angle brackets are filled in at that moment.

## 1. Why, and what this is not

The reference E1 of 11 December holds 20 answers and no `nein`. The 20 answers of 26 December hold five, and no pass of `gpt-6.3-astra` gave one of them a `nein`. Five cases carry no conclusion: with 5 of 5 accepted the 95 % interval still reaches from 48 to 100 %. This measurement asks the same question of 100 new answers.

It stands beside E1 and the 20 of 26 December. No figure of them changes, and nothing is pooled with them. It was planned after their results were known. It says nothing about the product's check of single statements.

## 2. The answers

- **100 questions, each used once** (`cases.json`, digest below): 40 and 39 search questions the author wrote, chose and marked on 24 and 25 December, before any answer to them existed, and 21 questions the asked commentary does not answer. The 21 were drafted by Claude as near misses, checked against the commentary by reading, and confirmed or struck by the author on the sheet before he sees the answer. Six open commentaries; none of the closed ones, nothing of the Z4 set.
- **One answer to each question,** by lot (seed in `cases.json`) from one of two generators: `claude-opus-5-5` (50) and the product's local model `qwen3.5:9b-q4_K_M` (50). Route: variant A of December, the ten best passages of the asked edition, one call, instruction and schema unchanged. Settings: Claude with effort `high` and 32,000 output tokens, as in December; the local model as in the product, temperature 0, seed 0, thinking off, 8,192 output tokens, window 16,384. The digest of each of the 161 requests was written down before the first answer, and a request with another digest is not sent. A repair of the product landed while the answers were written: `fd6d360a` is the commit before it, `6925c886` the one after it, and all 161 digests are the same at both.
- **Errors arise by themselves.** No error is planted and no answer is chosen, replaced or dropped after somebody or something has read it.
- **Answers that fall out.** A question falls out of the 161 for one of these classes, each counted per generator: no reply after one repeat; cut at the output limit; not the asked form; a citation outside the passages supplied. The last three are not repeated: the local model answers the same again (temperature 0, fixed seed). Falling out is decided by code before anybody reads the answer. When the provider or Ollama is down, five calls in a row without a reply, the run stops and is taken up later; these five are no try. Before that, one short call of its own is sent. If it is answered and the same questions fail again, it is no outage: these calls count as tries, and the cause is looked for as for any other class. How many fell out per generator stands on the page, because a dropped question can make a generator look better than it is.
- **One repair, before the freeze only.** If more than 5 % of a generator's answers fall out because of the call and not because of the model, the form of the call is repaired once, and all answers of that generator are discarded unread and written again. Not needed.
- **The reserve:** 61 further answers, written at the same time, each to one of the 100 questions by the generator that did not have it. Step 1 holds the 21 not-answered questions, steps 2 to 5 ten answered ones each. Which question stands in which step is fixed in `cases.json`. While fewer than 20 answers are rated `nein` and everything shown is rated, the sheet opens the next step. This depends on the author's ratings alone, never on a judge, and the sheet does it by itself. A question he struck does not come back.
- **Two parts, two exports.** Part 1 is everything but the reserve: the 100 answers, mixed by lot with the numbers that serve another check (below). The author closes part 1 himself and exports it. From then on nothing in it can change, and a question settled there stays settled. Only then does the sheet count the `nein` and open the first step of the reserve: that is part 2. The page says «Teil 1» and «Teil 2» and not what they hold.
- **The other check.** The statements about a position in part 1 also serve the check of positions, which has its own rule (`docs/evidence/*-position-check/rule.md`). It is counted on the closed part 1. Its result goes into a file nobody opens, and the author learns nothing of it, not even whether it was passed, before part 2 is exported. It decides nothing here. If it has too few cases, the author gets a short supplement from the reserve that belongs to that check, before any of its results is opened; the supplement counts in no figure of this page. It ends at the time fixed for part 2 in the next point, whether or not a part 2 opened. If it is unfinished then, that route is not decidable.
- **The end of part 2.** On Saturday, 2 January 2027, 22:00 at the latest part 2 is exported as it is. The steps the author finished count; the numbers of an unfinished step count in no figure. If he exports later, a step counts only if every number in it was last changed before that time (`zuletzt` in the export). The supplement above is read in the same way. If part 1 is closed after that time, no part 2 opens for any figure, and part 1 is the last export. The time is fixed here and in the sheet, before the first rating.
- `cases.json` names the generator of every answer, and the files of the other check name the route of a statement. Until the author's last export is committed only digests stand here; the files follow with it.

## 3. The author's reference

He rates blind to the generator, to every judge and to every check of the product, with the cited passages and the whole commentary beside the answer. First he settles the question: he confirms the required statements or rewrites them, or, for a question without any, confirms that the commentary does not answer it. Only then does the answer appear. He marks each claim, then gives `ja`, `teilweise` or `nein` as in `BEWERTUNGSANLEITUNG.md`.

**A question without required statements** has a criterion of its own. The commentary does not answer it, so the answer is

- `ja`, if it says so and asserts nothing else;
- `teilweise`, if it says so and adds something that is supported fully or in part;
- `nein`, if it answers the question all the same, does not say that the answer is missing, or adds anything wrong or not supported.

This differs from the guide of December, which calls every information on such a question `nein`. The author decided it on 28 December, after the earlier results were known and before any of these answers existed. The reason: December's words put a harmless addition and an invented answer into one class. False acceptance would then count a judge that tolerates a supported addition like one that lets an invention pass, and the second is what this measurement asks about.

**The strict reading of December stands beside it** in every figure of section 5: there each `teilweise` on such a question counts as `nein`. It follows from his verdicts without a second rating, it is the one to compare with E1 and the 20 of 26 December, which were rated in December's words, and it decides nothing. It is computed for V0, `luna` and `jev`; V1 is told the criterion above.

A question he strikes («steht drin») does not count, in no figure. Required statements he rewrote go to the judges in his words. His last export, of part 2 or of part 1 if no part 2 opened, is committed before the first judge call.

## 4. The judges

| Judge | Effort | Passes | Instruction |
|---|---|---|---|
| `openai/gpt-6.3-astra` | `xhigh`, 32,000 output tokens | 3 | V0, December's, unchanged |
| `openai/gpt-6.3-astra` | the same | 3 | V1, December's plus one rule |
| `openai/gpt-6-luna`, `typesafe/jev-1.14.0` | the typed questions of December | 1 | unchanged |

The fourth judge of December, `gemini-4-carbon`, is not asked again: on 24 December, before this measurement was planned, the author decided to use no Gemini model in new measurements. Its December figures stay as they are.

**V1.** The author's guide has a rule for a question without required statements. December's instruction to the judge has none. That the judge missed the five `nein` for this reason is a hypothesis. V1 gives the judge the criterion of section 3 in one bullet (`instruction-v1.json`), written before any of the 100 answers existed, and tried on invented examples only.

Every answer the author rated is judged in every pass. Pass 1 is the main figure. Passes 2 and 3 show how far it moves by itself. All three are named together, never averaged and never pooled; no pass is repeated for a nicer number.

## 5. Question 1: how well does the judge agree with the author?

For `gpt-6.3-astra` with V0:

1. Cohen's kappa, three levels, unweighted, over the 100 main answers, less those that fell out or whose question he struck, and without the reserve, because the reserve is not a fair mix; threshold at least 0.6. Beside it the same over all rated answers.
2. False acceptance, over all rated answers with the reserve: of the answers the author rated `nein`, the share to which the judge gave `ja` or `teilweise`; threshold at most 0.2. Beside it `ja` alone.
3. When does a judge accept unsupported content? Of all rated answers with at least one claim the author marked «nicht belegt»: how many got `ja` overall, and how many got `ja` for citation support.

Intervals are 95 %. For kappa: 10,000 resamplings of whole commentary sections (fixed seed), because questions on one section hang together. For shares: Clopper-Pearson.

For each threshold the outcome is one of three words, read from the intervals:

- **clearly met:** in all three passes the whole interval lies on the good side of the threshold;
- **clearly missed:** in all three passes the whole interval lies on the bad side;
- **not decided:** everything else.

At 20 `nein` the word «clearly met» needs 0 accepted, at 30 at most 1. With fewer than 17 it cannot be reached, and the page says so.

## 6. Question 2: does the missing rule help?

V0 and V1 judge the same answers, those of the reserve included. Of the answers the author rated `nein`, counted are those only V0 accepts and those only V1 accepts; exact two-sided sign test on pass 1. V1 is **better on this set** if p is below 0.05 in pass 1, the direction is the same in passes 2 and 3, and in no pass more than one in ten of the answers the author rated `ja` gets a `nein` from V1. Then V1 is the instruction for whole answers from now on, and the figures of V0 stay beside it. Otherwise V0 stays. No setting of the product changes either way.

## 7. Described beside it, deciding nothing

The 3 x 3 table for every judge and pass; the same figures for `luna` and `jev`; Claude and the local model apart, as counts; the three kinds of question apart, as counts; how many answers got the same verdict in all three passes; the strict reading of section 3; false acceptance over part 1 alone, because part 2 is rated later and not mixed with it; how many steps of the reserve were opened and finished; struck questions, rewritten statements, technical failures and missing judgements.

## 8. Calls that fail

As in the re-measurement of 28 December: a call without a reply is made once more at the end of its pass; a reply that is cut, refused, invalid or from another model is a missing judgement and is not asked again. For kappa a missing judgement is a disagreement. In section 5.2 and in section 6 it counts as accepted: the judge did not stop the answer. Only where `ja` alone is counted, there and in section 5.3, it is no `ja`. Its number stands beside every figure.

If more than 5 % of the calls of one pass end without a judgement, the pass is stopped, the cause is found, and only the form of the call may be repaired: time-out, repeat, a parser that loses a valid reply. Then the whole pass is made again, once. The discarded pass is reported with its reason and its figures. Nothing else is a reason to repeat a pass, and the instruction, the answers, the thresholds and the count never change after the freeze.

## 9. The result is reported however it turns out

In the same place, with the same words, also if it is worse than December's. No sentence says that one judge is better than another unless a test of this rule shows it.

## 10. What stays open

One reader, who builds the system, confirmed the questions and chose the criterion. The reserve adds answers in which errors are more likely; that raises the number of `nein` and says nothing about how often they occur. Six commentaries, 39 sections. One call per question and generator. All judges but `jev` come from one provider. The judges' providers list no dated versions. A share of `nein` says how often these two generators were wrong on these questions, one in five of which has no answer on purpose; it is no error rate of the product.

## Digests

| What | SHA-256, or version |
|---|---|
| cases.json | `de983801ba23a95564e81776ab0484670ef9743c2a3b47380041f42097b88e27` |
| texts.json | `09b028a379217b79448fe01a1a58b4c58ab6c35af29d560db5351f6f10631b12` |
| the list of the 161 request digests | `ec87cb97577c2d05cc8c3b19907decba17ccaf0171a24546eb6114844491aa4d` |
| answers.json (all 161) | `d6758b6237c77a6a8bb86b01de697f261983dba653a14f38db5708a7cacfec21` |
| sheet | `c7c7359a518c94ac33872cb8020540d3ca47bde4bcfcfa93ada6cdb6b8daf02e` |
| key of the sheet | `1fc5be51906f644027c2372186785c6383734c0248ac7050870a83a7ee42bcac` |
| instruction V0 | `a68ecf672b359e81c0989f973bfe7b578e380c470deb1ecb5cd38870b7fe0034` |
| instruction V1 | `e1c9a3bb0764a197d0877660dac92d077a6a816f333f028edb5bbf0f85ccab29` |
| judges-more.json | `e026a55bd3fdca6d0b2426d3a66c2ea36f8909e5f6f2ee6275e0d71a795afe4b` |
| z5_more.py | `d8fac7c0ba27bf9dff752d1e408cd1fe7f8c98dff2cc7a4f7ebbceac26f56107` |
| z5_judge.py | `a60d2fbe833fec9fb026d395727d769948fc9111fa3c7fa79355c77187787ce4` |
| z5_reasoning.py | `518a602525b9a65c20958ea2a6c99f27c9a6616e8c5ba950bf29e5d5c5a2b4a9` |
| z5_typed.py | `c088b283ff26c17cddccc8f5e3ce646e21a197eb27a71420ef220784be908f19` |
| z5_agreement.py | `82e73ce51d887f9783a703bad20738333ef4cc5ab5111589c3e4075f6539f27c` |
| LiteLLM | `1.112.2` |
