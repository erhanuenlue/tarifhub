# Research on the open problems

<!-- page-navigation-top:start -->

Previous: [Changes since the interim reports](changes-since-interim-reports.md) · [Contents](../index.md) · Next: [Way of the project and lessons](../journey.md)

<!-- page-navigation-top:end -->

**The research gave no reason to change the product.** Both models confirm three decisions already taken. The research also found one training setting that the documentation had not named, and showed which limits a reader should know. This page says which problems were researched, who said what, which sources were checked in the original, what was decided and what stays open. State on 23 December 2026. What has happened since stands under [Since then](#since-then).

Five labels keep the kinds of statement apart:

- **Measured** is a result of this project, with a link to its evidence page.
- **Models say** is what GPT or Gemini wrote. It is an opinion with sources, not evidence.
- **Checked source** is a publication or source code that was opened and compared with the statement.
- **Decided** names a decision with its date.
- **Open** is what nobody has decided or measured.

## How the research was done

Erhan asked for this research and wanted two independent opinions. He ran the searches in Perplexity, the check of the papers in Claude Desktop and all runs with GPT and Gemini himself. Claude turned the six problems below into 29 questions and wrote the prompts. Three steps followed, all on 23 December 2026:

1. **Finding sources.** Erhan ran seven searches with Perplexity, which collected studies on the six problems.
2. **Checking sources.** Erhan had the papers from these searches checked with an arXiv tool in Claude Desktop: 76 papers from the list and 16 found on the way. In three papers the check did not find figures that the search results had given; for one of the three, two of these figures turned up later in the full text. 17 sources are not on arXiv and were not checked in this step.
3. **Two independent opinions.** GPT and Gemini received the same facts and the same questions, and neither prompt contained the answer of the other. The prompts did not name the project, its repository or its author.

Afterwards Claude read every report in full, recomputed the figures about this project against the repository and opened the publications that carry a proposal. The [table of checked sources](#checked-sources) lists them. Claude also drafted this page. What follows from the research is Erhan's decision.

| Run | Model | Mode | Date |
|---|---|---|---|
| Perplexity, seven searches | Claude Opus 5.6, high * | Deep Research of Perplexity * | 23 December 2026 |
| Check of the papers with the arXiv tool | not recorded | Claude Desktop | 23 December 2026 |
| GPT, extractor, first run | 6.3 Astra Pro | normal chat, so earlier conversations may have had an influence | 23 December 2026 |
| GPT, extractor, second run | GPT-6.3 Astra * | temporary chat; counts as the independent opinion | 23 December 2026 |
| GPT, source check and small numbers | GPT-6.3 Astra * | temporary chat | 23 December 2026 |
| GPT, search, PDF and completeness | GPT-6.3 Astra * | temporary chat | 23 December 2026 |
| Gemini, three reports | Gemini Neon, High * | Deep Research *; the reports cite a notebook as one of their sources: Erhan's private NotebookLM collection of papers and books * | 23 December 2026 |

\* Named by Erhan on 27 December 2026 for his runs of this kind. It was not noted during the run and is not given per run.

The prompts asked for research and proposals. They contained no protected or frozen test question and no test sentence.

## 1. The small model answers "no change" too often

**The problem.** A small language model was trained to read a sentence of the official commentary and to list the changes it reports. This LoRA experiment stands beside the product and is not part of it. Its data has two versions. In version 1 fixed rules wrote the labels. For version 2 Erhan checked all 132 labels of the training and development sentences by hand and corrected or discarded the wrong ones.

**Measured.** Each version was trained three times, and each result was tested on the same 17 entries of the development set.

- Version 1 found 2, 0 and 1. It also stayed silent on its own training data: the first run gave a non-empty answer for 7 of 66 sentences, where 55 would have been right ([change extractor](../evidence/2026-12-03-z3-change-extractor.md)).
- Version 2 found 0, 7 and 10. By the rule fixed before the training this is not decidable, because one of the three runs was worse than before. The run with 10 hardly ever answers "no change": on its 65 training sentences it gave that answer once in a valid form, and it would have been right for 8 ([data set V2](../evidence/2026-12-23-z3-dataset-v2.md)).

**Models say.**

- Both see the same weak point: the model decides at a single position whether it opens an entry or closes the list.
- Both name the same likely cause. The training averages the error over the length of each answer, so the short answer "no change" weighs more than a long one.
- Gemini adds a second one: the optimiser, the rule that adjusts the model after each example, runs without its usual bias correction, which makes its steps larger.
- They explain the jump between the runs of version 2 differently. Gemini names the missing bias correction and three empty answers that it takes for removed sentences. GPT names the single deciding position, where a small difference tips the whole answer.
- Both advise against character positions as evidence and for quoted text, and both would train only on what the sentence itself says.
- They disagree on the way forward. Gemini would use the untrained model with a few examples in the prompt. GPT would first measure the cause.

**Checked source.**

- The weighting was recomputed from the training targets. At the deciding position of version 1, the 11 empty answers together pull 1.84 times as hard as the 55 others. In version 2, 8 empty answers pull 1.28 times as hard as 57 others. This is a calculation, not a training run.
- Gemini's three sentences were not removed. Their labels were corrected and now carry a change. More than that changed: 43 of the 64 training sentences whose text is the same in both versions have another target, so the jump cannot be traced to one of these changes.
- The missing correction is real, and it concerns both versions. `tools/commentary_rag/extractor_mlx.py` calls the Adam optimiser with the learning rate only, and MLX 0.32.5 leaves the bias correction off unless it is asked for. By the formula and with the same gradients, the updates are up to about 6.6 times larger than with it (step 12) and still about 2.4 times larger at the end of the training. A study on BERT found that short training without the correction often fails [1]. That was another model and another task, and in its failed runs the training error stood still, while ours fell.
- Quotes do work better than character positions in two recent studies, one of them after LoRA training of small models [2, 3].
- One study sees LoRA ahead of examples in the prompt from about 50 training sentences on average, and reliably from 100 for a model of our size [4]. That speaks partly against Gemini's proposal.

Both causes fit the results. Neither has been tested, so neither is a finding.

**Decided.** The extractor stays an experiment outside the product, and the hypothesis that training improves it (H2) counts as not decidable on this material ([ADR-034](../adr/034-change-extractor.md), 2 December 2026, unchanged after version 2). On 23 December 2026 Erhan decided that there is no further training run before the submission. Both causes stay in the documentation as untested hypotheses.

**Open.** Which of the two causes is at work, if any. A control training that changes one setting at a time could test that on sentences the project already knows. It would say something about the cause and nothing about new sentences. A third attempt with new sentences, as both models propose it, is not possible with the material at hand. Outside the test families, the official lists give only 17 sentences with at most three positions and no change. 11 of them are training data already, and three of these 11 carry a change since Erhan's check. All 35 families have a fixed role: 15 training, 4 development, 5 test, and 11 excluded because they belong to the commentaries of 2026 or to the demo positions. The material of 2027 stays sealed.

## 2. A checker accepts wrong connections and holds back true statements

**The problem.** On the comparison page a language model writes statements, and other models check whether the source supports each one. Such a check can fail in two directions.

**Measured.** On 19 December, 35 of 71 released statements were not fully supported in Erhan's reading: 31 partly, 4 not at all. In six other runs, judged later, none of 21 released statements had a flaw, but 8 of the 11 withheld ones were fully supported ([human ratings](../evidence/human-ratings.md), entries 14 and 25). Seen the other way round, 8 of all 29 fully supported statements were held back, about 28 percent.

**Models say.**

- Both name the same gap: single details are right, but the connection between them is wrong, for example a true reason attached to the wrong change. Both would ask for that connection explicitly.
- Both would look for a better passage in the same edition when a statement is right but cites the wrong place, and then check the new pair from the start.
- Gemini would take the majority of three runs. GPT warns against asking until a "yes" comes.

**Checked source.**

- Models that check citations often rate an overstated sentence at least as well supported as the careful one: in 47.2 percent of the pairs of one benchmark, and still in 24.5 percent with a better prompt [5].
- Two studies find errors in opposite directions, one too strict, one too lenient [6, 7]. A checker therefore has to be measured on the material it is used for.
- Gemini's strongest figure for a separate check of connections could not be confirmed and is not used here.

**Decided.** Since 20 December 2026 the product page shows no sentence written by a model. Code builds the answer from checked sources and from sentences that Erhan approved one by one ([evidence answer](../evidence/2026-12-20-evidence-answer.md)). Both models recommend keeping it that way.

**Open.** The explicit check of connections and the search for a better passage. Both would concern the comparison page only.

## 3. What such small numbers allow

**The problem.** 20 test questions, 17 development entries, one person who judges. How much can they say?

**Measured.** The 20 test questions come from five families of changes and share their sources within a family ([Z4 primary run](../evidence/2026-12-11-z4-primary-run.md)).

**Models say.** Both separate what was observed from what may be generalised, both call three training runs too few, and both would add a second person. They disagree on intervals: Gemini would put them into the report, GPT only as an illustration, because the cases depend on each other.

**Checked source.** The usual interval becomes too narrow with few cases and shrinks to nothing when no error was seen [8]. Many questions from few sources pretend a precision that is not there [9].

**In plain words.** We looked at few cases, and many of them come from the same few documents. One person judged them. When we saw no error, that does not show that there is none: even if 20 cases were independent of each other, zero errors would still fit a true error rate of up to about 14 percent. To push that limit below 5 percent, at least 59 independent cases without an error would be needed.

**Decided.** No interval and no significance over the test questions; the results are read as five case studies ([ADR-036](../adr/036-evaluation-data-and-judges.md)). The figure of 14 percent above is an illustration, not a result.

**Open.** A second person as judge, and a control set with as many right as wrong statements.

## 4. When a searching agent pays off

**The problem.** The agent may search again when it thinks something is missing. Is that better than one simple search?

**Measured.** In 36 of 36 agent runs the answer was the same as with simple search. The agent also searched again when nothing was missing. 9 of the 38 commentary sentences shown were not completely among the first ten hits, and all nine were complete by rank 19 ([search ways](../evidence/2026-12-21-search-ways/README.md)).

**Models say.** Both keep simple search as the default. Both name the same condition for an agent: the second search has to depend on what the first one found. With a known position number that is rarely so. Both would try simpler steps first, a longer list of hits or a second model that reorders them. Gemini would build the reordering now and switch the agent off for the small model, GPT would compare first.

**Checked source.**

- On large English collections, a good fixed search with reordering beat the agent at ranking the hits (49.5 to 43.9), while the agent was better at rephrasing questions (55.6 to 52.8) [10].
- A study with a model of the size of ours found that the agent never asked for more evidence [11].
- One study points the other way: on small collections an agent that reads files leads, at 39 times the tokens [12].

**Decided.** Simple search stays the default, the agent stays selectable (21 December 2026). A longer list would not change the answer, because the approved sentences are linked to their place in the original and do not depend on the search.

**Open.** The reordering step. It was measured on six development questions, where it raised the share of needed passages among the first five hits from 0.833 to 1.000. The rule for switching it on asks for a larger set of questions, which does not exist ([passage index](../evidence/2026-12-03-z1-passage-index.md)).

## 5. Sentences that a PDF breaks apart

**The problem.** A PDF stores lines, not sentences. When the text is put together again, a sentence can be joined across a page or a heading by mistake, and a hyphen can get lost.

**Measured.** In version 1 of the training data two sentences were found that had been joined wrongly, one across a page and one across the start of a new section. Version 2 corrects them by hand, the cause is still in the code ([data set V2](../evidence/2026-12-23-z3-dataset-v2.md), issue #257). In the product a lost hyphen showed up in the word "Neugeborenen-Screening". It has been printed as in the original since 23 December ([two sentences](../evidence/2026-12-23-two-sentences.md)).

**Models say.** Both keep the present PDF reader and would run a second check beside it that marks suspicious joins for a person. GPT would record every join in a table, Gemini would add five automatic warning signs. Gemini also states that simply deleting hyphens at line ends is wrong in about 30 percent of the cases.

**Checked source.**

- The 30 percent do not hold for German legal text. The benchmark of the tool dehyphen on three German laws gives 0.4 to 5.2 percent. Looking first at how the word is written elsewhere in the document lowers that to 0.4 to 1.9 percent [13]. The line breaks in that benchmark are artificial, and its authors expect lower values on real documents.
- Ready-made tools find sentence ends in German laws with an F1 of 64 to 74, trained ones reach about 97 [14]. No tool can be adopted without a test on our own texts.

**Decided.** The PDF reader stays, and every value is checked against the official workbook ([ADR-032](../adr/032-intake-parser-routing.md)). In the answer, a sentence of the commentary appears only after Erhan has approved it, and it links to its place in the original.

**Open.** The check for wrong joins in the training material (issue #257). Added 29 December 2026: a second build of the training records joins neither across a page nor across a heading ([the training records](../evidence/2026-12-29-known-faults-repaired.md#the-training-records)).

## 6. Nobody notices what is missing from a list

**The problem.** The product shows only approved sentences. If an important sentence never reaches the approval list, nothing in the product points to it. The approved explanations cover four positions, while the edition of July 2026 affects 174 ([complete passages](../evidence/2026-12-15-passages.md)).

**Measured.** On 21 December Erhan found 6 of 6 answers useful but only 3 of 6 complete ([search ways](../evidence/2026-12-21-search-ways/README.md)). Two causes came to light. For three sentences the approval list offered no fitting role ([missing sentences](../evidence/2026-12-22-missing-sentences.md)). And six full sentences of section 2.4 had never been put before him. Of the twenty full sentences of section 2.5, eleven had never been put before him for 1368.00; three of the eleven were already on the sheet for 4700.00. The figures are those of 21 December. Later ratings of the changed answers are in the [human ratings](../evidence/human-ratings.md), entries 22, 23 and 26 to 28. On 23 December he found the answers on 1368.00 and on the pair 4700.00 and 1368.00 complete but not useful (entry 27). After the page had been rearranged so that the result comes first, he found both complete and useful (entry 28, [reader first](../evidence/2026-12-23-reader-first.md)). He knew the change when he judged, so this is no independent measurement.

**Models say.** Both draw the same conclusion: go through the whole section, not through a list of suggestions, and say in the product what was read. Both reject a statistical estimate of what is missing, because almost everything would have to be read for it. For 174 positions GPT estimates about 25 hours of approval work and Gemini 3 to 5.5 hours. Both figures are estimates by the models, not measurements.

**Checked source.** A list alone can never show that nothing is missing. Somebody has to look at a sample of what was left out [15].

**Decided.** Since 23 December every full sentence in the main text of the two sections, on positions 4700.00 and 1368.00, is on the list, and Erhan has decided each one ([section 2.4](../evidence/2026-12-23-section-sentences.md), [section 2.5](../evidence/2026-12-23-section-2-5.md)). Since the same day the product says that its status describes the approval list and not whether the answer is complete.

**Open.** The way to more positions, and a line in the product that names the sections that were read in full.

## What the research changed

| Result | Consequence |
|---|---|
| Simple search as the default, no free model text in the product, the present PDF reader | confirmed by both models, unchanged |
| No intervals over the test questions | GPT agrees, Gemini does not; unchanged |
| Missing bias correction of the optimiser | now named as a setting and as a possible cause, untested |
| Weight of the short answer in the training | now calculated for both versions of the training data, a possible cause, untested |
| Share of true statements held back | now given both ways, 8 of 11 and 8 of 29 |
| Control training for the LoRA experiment | not before the submission (decided on 23 December 2026), named as further work |
| Other proposals for new checks, tests and training | listed above as open |

## Since then

Added on 27 December 2026. The text above stays as it was on 23 December 2026. Four of its open points have moved on:

| Open on 23 December | What has happened since |
|---|---|
| The reordering step (section 4) | Measured on 25 December on 76 search questions. The rule for switching it on is not met, so it was not adopted. The questions were easy for today's search, so nothing follows for harder ones ([search questions, in German](../evidence/2026-12-25-search-questions/README.md)). |
| The way to more positions (section 6) | Since 24 December the product page answers for all 174 changed positions. Erhan approved the sentences for groups of positions, not each answer ([all changed positions](../evidence/2026-12-24-all-changed-positions.md)). He judged whole answers on a sample chosen on purpose, in three rounds; nothing follows from it for the 174 as a whole ([answers of the product page, in German](../evidence/2026-12-26-product-answers/README.md)). |
| The explicit check of connections (section 2) | Not built. On 25 December the existing checks of the comparison page read 40 constructed statements with a false reason. All of them together accepted none, single models accepted some. On 26 December they read 40 constructed sentences whose meaning was reversed and showed none, but they also withheld some true ones. Neither is a proof beyond these sentences ([false reasons](../evidence/2026-12-25-causal-judges.md), [reversed meaning](../evidence/2026-12-26-reversed-meaning.md)). |
| A second person as judge and a balanced control set (section 3) | A second person exists since 26 December for the 20 rated answers of the frozen questions: a specialist with tariff experience rated them blind, 14 of 20 verdicts are the same, Cohen's kappa 0.45 ([second rating](../evidence/2026-12-26-second-rating/README.md)). A balanced control set does not exist: the constructed statements of 25 and 26 December hold more false ones than true ones, and no second person judged them. |

The local model is another one since 24 December, Qwen3.5-9B. The local results in the text of 23 December were measured with Qwen3-4B ([local model switch](../evidence/2026-12-24-local-model-switch.md)).

## Limits of this research

- GPT and Gemini are not independent experts. They may have learned from the same texts, and agreement between them is not evidence.
- The prompts described the problems in the words of this project. A gap in that description is a gap in both answers.
- Most models were named afterwards, on 27 December 2026, and not noted during the run; the model of the check in Claude Desktop is not recorded. So the runs cannot be repeated exactly.
- Several reports contained errors about this project's own figures. They were corrected here and not carried over. One chart, for example, showed no unsupported statement among the 71 released ones, where there were four.
- Most of the checked studies use English text, larger collections or other tasks. How far they apply is said at each place.

## Checked sources

"Claude, original" means that Claude opened the publication or the code on 23 December 2026 and found the figure there. "arXiv check" means the check in Claude Desktop described above.

| No. | Source | Used for | Checked by |
|---|---|---|---|
| 1 | Mosbach, Andriushchenko, Klakow (2020), [On the Stability of Fine-tuning BERT](https://arxiv.org/abs/2006.04884) | missing bias correction | Claude, original |
| 2 | Zhan, Wang, Huang (2026), [Assessment of Generative Named Entity Recognition in the Era of Large Language Models](https://arxiv.org/abs/2601.17898) | quotes instead of positions, after LoRA training | Claude, original |
| 3 | Semin, Dušek, Kasner (2026), [Strategies for Span Labeling with Large Language Models](https://arxiv.org/abs/2601.16946) | quotes instead of positions | Claude, original |
| 4 | Spiegelhalter, Franke, Hutter (2026), [When Does Fine-Tuning Overtake Prompting?](https://arxiv.org/abs/2612.05231) | training or examples in the prompt | Claude, original |
| 5 | Qian and others (2026), [Relevant Is Not Warranted](https://arxiv.org/abs/2605.28044) | overstated sentences | Claude, original |
| 6 | Leung and others (2026), [Do You Need a Frontier Model as a Citation Verifier?](https://arxiv.org/abs/2607.08700) | checkers that are too strict | arXiv check |
| 7 | Demir, Canbaz (2026), [When Citations Mislead?](https://arxiv.org/abs/2610.10971) | checkers that are too lenient | arXiv check |
| 8 | Bowyer, Aitchison, Ivanova (2025), [Don't Use the CLT in LLM Evals With Fewer Than a Few Hundred Datapoints](https://arxiv.org/abs/2503.01747) | intervals with few cases | Claude, original |
| 9 | Qiu (2026), [How Many Sources, Not Just How Many Problems](https://arxiv.org/abs/2611.33622) | many questions from few sources | arXiv check |
| 10 | Ferrazzi and others (2026), [Is Agentic RAG worth it?](https://arxiv.org/abs/2601.07711) | agent against fixed search | Claude, original |
| 11 | Khaybullina (2026), [Building Reliable Enterprise AI Systems](https://arxiv.org/abs/2612.33978) | small model as agent, 32 questions | arXiv check |
| 12 | Wang and others (2026), [BM25 Wins at Scale](https://arxiv.org/abs/2607.26497) | the opposite case, small collections | arXiv check |
| 13 | dehyphen, benchmark in the folder `bench` of [its repository](https://github.com/pd3f/dehyphen), measured on 27 October 2026 | hyphens in German laws | Claude, original |
| 14 | Brugger, Stürmer, Niklaus (2023), [MultiLegalSBD](https://arxiv.org/abs/2305.01211) | sentence ends in German laws | Claude, original |
| 15 | Anthony, Salehzadeh Nobari (2026), [Finite-Sample Coverage Audits for High-Recall Candidate Generation](https://arxiv.org/abs/2607.21480) | what a list cannot show | arXiv check |

The two software statements in section 1 were read in the source code: mlx-lm 0.32.2 for the averaging over the answer and MLX 0.32.5 for the default of the bias correction.

<!-- page-navigation-end:start -->

Previous: [Changes since the interim reports](changes-since-interim-reports.md) · [Contents](../index.md) · Next: [Way of the project and lessons](../journey.md)

<!-- page-navigation-end:end -->
