## Declaration of AI use and third-party material (Hilfsmittelverzeichnis)

This section is also the list of aids (Hilfsmittelverzeichnis). It names every AI tool used for this work with its model, its purpose, its period and the place where its work shows, then the third-party material and the sources. "ID not recorded" means that the service did not show the exact model or nobody wrote it down. The models that TarifHub itself calls are listed under [Models used](#models-used). How the AI in TarifHub works, step by step: [How the AI works](#how-the-ai-works).

In short: AI tools wrote most of the code, the tests and the documentation, under the author's direction. Claude Code did the largest part, OpenAI Codex wrote six pull requests, led nine more on files prepared by Claude and reviewed most of the others, and a claude.ai project planned the work and prepared texts, scripts and prototypes. The author set the goals and constraints, took the decisions in `docs/adr/`, made every rating and approval in the evidence sheets except entry 45 of the [inventory of ratings](docs/evidence/human-ratings.md), which is a second person's, and is responsible for the result.

| Tool | Model ID | Purpose | Where it shows |
|---|---|---|---|
| Claude Code (Anthropic), in the terminal, since December 2026 also in T3 Code | `claude-opus-4-8` until 29 October 2026; `claude-opus-5-5` until 21 December 2026; `claude-opus-5-6` since | wrote and changed code, tests, measurements, both notebooks, documentation and slides | whole repository; the commits name the model as co-author, those of #241 to #255 only "Claude Code" |
| Claude Code, single pull requests with another model | `claude-fable-5-2`; `claude-sonnet-5-6`; Claude Fable 5, ID not recorded | Fable 5.2: in four pull requests of 13 to 15 December 2026, the lead of the architecture chapters on 27 December, with helper agents on Opus 5.6, and on 29 December the larger part of the experiment with a reader and a critic. Sonnet 5.6, on 29 and 30 December: put in the marks on the comparison page and the six pictures with their two German versions for the notebook, all from the claude.ai project, and extended the pictures' checks (#296, #298), rebuilt the slides around the AI steps (#301), wrote the beginning of this page (#302), carried a result into pages and slides (#306). Fable 5: the inherited base and one pull request in July | #171, #172, #174, #181; #280, #281, #289; #292; #296, #298, #301, #302, #306; #49 |
| Claude Code, helper agents and small calls | `claude-opus-5-6`; `claude-sonnet-5-6`; `claude-haiku-5-5`; Claude Sonnet and others, IDs not recorded | Opus 5.6: wrote parts of the architecture chapters (#280, #281) and tested openings as two readers who knew the project (#299). Sonnet 5.6: started Codex for reviews (#298), helped with pages (#306). Sonnet, ID not recorded: tests and checks on 12 June 2026, a check of 40 figures (#289), long runs (#292), searches (#297, #300), a check of figures and two test readers (#302), a search for sentences that contradict each other (#312). Not recorded: read a price page and started Codex (#293). Haiku: small steps that Claude Code calls by itself in some reviews | the inherited base; #280, #281, #289, #292, #293, #297 to #300, #302, #306, #312; Haiku: #303, #307, #308, #310, #311, #313 |
| Claude Code, as reviewer | `claude-opus-5-6`, at effort high for the reviews and xhigh for the audit | reviewed, read-only, the branches that Codex led up to #313; on 22 December 2026 an audit of the agent's loops by two guides and a section of a third from the skill `claude-api`, which comes with Claude Code | #303, #305, #307 to #311, #313; [audit](docs/evidence/2026-12-22-harness-audit.md) |
| OpenAI Codex in T3 Code, as author | `gpt-6.3-astra`, at effort xhigh for the integration in #313 and high for #314 | wrote six pull requests on 21 and 22 December 2026 and led nine from 29 December 2026 on, with files prepared in the claude.ai project; each is described below the table | #235 to #240; #303, #305, #307 to #311, #313, #314. Their commits name no model |
| A claude.ai project of the author (Anthropic), since 6 December 2026 | `claude-fable-5-2`, `claude-opus-5-5`, Claude Sonnet 5.5 (ID not recorded); `claude-opus-5-6` since 21 December | planned the work, researched, wrote the prompts of the working sessions and checked their reports; drafted interim reports 3 and 4 and evidence pages; built the sheets the author filled in; wrote scripts, patches, prototypes of product code and pictures that the working sessions took over | listed by pull request and by file below the table; pull request #144 |
| OpenAI Codex CLI, as reviewer | `gpt-5.5`; `gpt-5.6-sol` from 15 July 2026 (ADR-020); `gpt-6.1-sol` from 27 October; `gpt-6.2-sol` from 22 November (#59); `gpt-6.2-astra` for code from 5 December; `gpt-6.3-astra` at effort ultra from 13 December (#170) | independent, read-only reviews of prompts and changes, in the inherited base also of its final document, with second opinions on assessments of the base; also the author's own reviews of session prompts from 16 to 19 December; in June and July 2026 it also rewrote the project's journal and notes, which are not in the folder handed in | findings and corrections in the pull requests; "Independent review" on the evidence pages; two reviews word for word in [one folder](docs/evidence/2026-12-24-section-reader/review/) |
| OpenAI Codex CLI, as first reader of ratings | not recorded by the run; the pin at the time was `gpt-6.2-sol` | pre-rated the blinded packet of the Phase 4 pilot; the author checked and confirmed every line before the key was opened | [Phase 4 record](docs/evidence/2026-12-12-commentary-pilot-run-narratives.md) |
| Other independent reviews, read-only | 11, 12 and 19 December 2026: Codex in the ChatGPT desktop app, `gpt-6.3-astra`, and Gemini in Antigravity, `gemini-4-carbon`; 19 December also a temporary ChatGPT chat and Perplexity in research mode, IDs not recorded; 21 December: Gemini, ID not recorded, and `claude-opus-5-6` in T3 Code; 22 December: Codex, `gpt-6.3-astra`, and `claude-opus-5-6`; 24 December: Codex, `gpt-6.3-astra`, and Perplexity Computer three times, with the lead models GLM 5.3, Gemini 4 Neon and Kimi K3 | read the state of the project, its architecture and its conclusions, on 21 December two pull requests of Codex; wrote no code | issues #135 to #140; #238 with [its page](docs/evidence/2026-12-21-footnote-page-check.md) and #239; corrections in #245, #247, #262 and #278 |
| Claude, readings and sorting beside the author's ratings | ID not recorded on these pages | read answers or labelled statements on 15 November and on 14, 15, 24 and 26 December 2026, and sorted the author's remarks on 29 December. These are aids and no ratings of the author: each page says whose reading it is, and his verdicts stand apart. The two models of the source check were chosen on such labels (14 December); he judged a sample of twelve of them blind, and some of the labels went into the first development set of the second check. For his ratings of 15 and 21 November an AI assistant, not named on the pages, presented the material and recorded his choices; it made no rating. On 29 December the session of #294, whose commits name Claude Opus 5.6, read twenty lines of context beside their passages | [15 November](docs/evidence/2026-11-15-commentary-generation.md), [21 November](docs/evidence/2026-11-20-phase3-d1-agent-run.md), [14 December](docs/evidence/2026-12-14-claim-verifier-calibration.md), [15 December](docs/evidence/2026-12-15-verify-display.md) and [the same day](docs/evidence/2026-12-15-passages.md), [24 December](docs/evidence/2026-12-24-local-model-switch.md), [26 December](docs/evidence/2026-12-26-position-link.md), [29 December](docs/evidence/2026-12-29-judge-more-answers/README.md), [lines of context](docs/evidence/2026-12-29-context-search.md) |
| Proposals and drafts | 16 December 2026: `gpt-6.3-astra`, service not recorded; 24 December: ChatGPT with GPT-6.3 Astra, Gemini Neon Deep Research and NVIDIA Nemotron in Perplexity, IDs not recorded; 25 December: Codex CLI with `gpt-6.3-astra` and Antigravity CLI with `gemini-4-neon` | 16 December: a design with sample code for the second check, partly adopted. 24 December: ideas for the local model, the PDFs and the search; no page or pull request records a use, and the one by Nemotron was obtained and not used. 25 December: one architecture draft each from the problem statement alone, to compare with this architecture | second check (`tools/commentary_rag/judge_v2.py`); no code and no diagram of the others |
| Design feedback on the slides, 27 December 2026 | `gpt-6.3-astra` at effort ultra in Codex, with one subagent of the same model; `gemini-4-carbon` at effort high in Antigravity | looked at the design and the clarity of the 12 slides and drew six drafts each; the author compared and chose, and a Claude Code session redrew the chosen ideas (#282). The new slides of 29 December (#301) replaced the five after Gemini's drafts (3, 4, 7, 8, 9); of GPT's draft for slide 10 the arrangement stayed, drawn anew. Figures and limits come from the project's own sources, not from the drafts. The slides were drawn anew afterwards (#313) | [`praesentation/`](praesentation/README.md) |
| Reading of the slides as a listener, 29 December 2026 | `gemini-4-carbon` at effort high, in the CLI called gemini-4-carbon-high | in the Antigravity CLI, read slides 2 to 12 and the spoken text without prior knowledge and named what was unclear; it helped the wording and is no user test. The slides were drawn anew afterwards (#313) | [`praesentation/`](praesentation/README.md) (#301) |
| Presentations made separately, 31 December 2026 | `gpt-6.3-astra` at effort ultra in Codex in T3 Code, with three helping agents of the same model and effort for Understand-Anything; `gemini-4-carbon` at thinking level high, through Antigravity in T3 Code, with six helping agents of the same model, one that listed the files and five that began to read them for Understand-Anything | OpenAI Codex read the finished work in a copy of its own and made a whole deck with the spoken text; the slides of this project were left out of that copy. Gemini began the same task in a copy of its own and read the main documents and began Understand-Anything; after about ten minutes it reached its usage limit, before a map or a slide existed, and nothing of it was used. The author compared the deck with the slides of this project, kept the structure of these and took over content and picture ideas from it on eight of the eleven slides: 1, 2, 5 to 9 and 11. Every figure comes from the project's own sources | on a copy built from `27d8a6ca`; [`praesentation/`](praesentation/README.md) (#313) |
| Drawings of the slides, 1 January 2027 | `gpt-6.3-astra` at effort ultra in Codex in T3 Code, with two helping agents of the same model and effort that read the finished pages, one slides 1 to 11, one the appendix; `claude-opus-5-6` at effort high in Claude Code in T3 Code, for two of the four drafts | each drew the same two slides in two directions from the same task; of the four drafts, shown without the names of the models, the author chose one of OpenAI Codex. OpenAI Codex then drew slides 1 to 11 and the appendix. Claude Opus 5.6 in the claude.ai project corrected small things on slides 2 and 4 to 7 and on page A1, no figure and no spoken word. The words and figures of the slides with the evidence, the contents of the appendix, the script, the question list and the checks were prepared in the claude.ai project | [`praesentation/`](praesentation/README.md) (#313) |
| Last check of the folder, 31 December 2026 and 1 January 2027 | `gpt-6.3-astra` at effort high in Codex in T3 Code, no subagent; `gemini-4-carbon` at thinking level high, through Antigravity in T3 Code, no subagent recorded | OpenAI Codex, in a copy of its own: read both notebooks and ran them again, and started the mock, the local route and the route with the Claude API by the instructions of the README, with two paid runs of Claude. Gemini did the same task in a copy of its own, in two parts because its usage limit ended the first one: without a key it ran every code cell of both notebooks, steps 6 to 8 of the pipeline notebook from the stored run, ran the check of the slides, and checked links and contents of the folder with scripts of its own. It did not start the console, the API or a local model. After the corrections OpenAI Codex repeated, in a new copy, what they touched, and started all four ways again, with one paid run of Claude. Neither changed anything in the project | on a copy built from `27d8a6ca`; the eleven findings of OpenAI Codex were confirmed at their sources and corrected in #313; of the twelve findings of Gemini eleven were confirmed, one of them in part: nine are corrected in #313, one there in part and in #314 to its end, one in #314. The repeated check, on a copy built from `b9dcd117`, left four findings, among them these two of Gemini; all four were confirmed and are corrected in #314 |
| Research on open problems, 23 December 2026 | ChatGPT with GPT-6.3 Astra Pro in the first run, noted that day. The other runs as the author named them on 27 December, not per run: ChatGPT with GPT-6.3 Astra, Gemini Neon (High) in Deep Research, Perplexity's Deep Research with Claude Opus 5.6 (high). Exact IDs not recorded. The check of the papers in Claude Desktop: not recorded; Claude in the claude.ai project wrote the prompts, compared the reports and drafted the page | collected and checked literature, proposed solutions | [research page](docs/method/research-on-open-problems.md), with each run |
| NotebookLM (Google), 23 December 2026 | not recorded | held the author's own collection of papers and books, which the Gemini runs of that day used as a source beside the web | the research page; the collection itself is private and not part of this work |
| OpenAI Codex in T3 Code, assessment of the folder | `gpt-6.3-astra` at effort ultra, with three subagents of the same model and effort; on 1 January 2027, twice, `gpt-6.3-astra` at effort ultra, each time with three subagents of the same model and effort | read-only assessment of the whole work before it was handed in, three times, each time in a session of its own; changed nothing. The second and the third time it and its subagents had a map of the project by Understand-Anything for finding things; what it reported had to stand in the files themselves | 30 December 2026, on a copy built from `35653bca`; the corrections that followed are in #311 and #312; 1 January 2027, on a copy built from `bc9bceff` and later on one built from `5337142d`, both of #313; what was confirmed is corrected in #313 |
| Gemini, assessment of the folder | `gemini-4-carbon` at thinking level high, through Antigravity in T3 Code | the same task, separately, twice, each time on a copy of its own; changed nothing. The second time it had the map for finding things, too, and worked without subagents. Its weekly usage limit was nearly reached when it had read the work; the author then asked it to write its report at once from what it had checked | 30 December 2026, on a copy built from `35653bca`; the corrections that followed are in #311 and #312; 1 January 2027, on a copy built from `5337142d` of #313, what was confirmed is corrected in #313 |
| OpenAI Codex CLI, last check of the content | `gpt-6.3-astra` at effort ultra | read-only check of the commitments of the interim reports, the numbers, and the tools and third-party material against repository and evidence; changed nothing | 27 December 2026, three runs; corrections in #283, #289, #311 and #312 |
| OpenAI Codex, logic check of the whole project | `gpt-6.3-astra` at effort ultra | read the project, read-only, for faults of logic and approach; changed nothing itself | 29 December 2026, on `446a0d81`; [its findings, reproduced and corrected](docs/evidence/2026-12-29-logic-check.md) in #307 |
| OpenAI Codex in T3 Code, start test of the folder | `gpt-6.3-astra` at effort high | followed the start instructions of this page in a copy of the folder, on the author's computer; changed nothing in the project | trial on 30 December 2026, on a copy built from `4287f49f`; the last test follows the last commit, so no commit shows it |
| Advice on the outlook, 27 December 2026 | GPT-6.3 Astra twice, in Codex and in the ChatGPT desktop app, and Gemini Neon (High) in Deep Research, as the author named it, exact IDs not recorded; Claude in the claude.ai project wrote the prompts, checked the answers and drafted the text | the steps that could follow this work; the author chose the version | [chapter 11, "Outlook"](docs/architecture/11-risks-and-limits.md#outlook), appendix A8 of the slides |
| Questions for the evaluation | `claude-opus-5-5`; Claude in the claude.ai project, `claude-opus-5-6` for the 21 questions of 29 December, else not recorded; `claude-opus-5-6` in Claude Code; for 12 questions the tool is not recorded | drafted questions and cases, each set described below the table; the author checked, corrected and released each of the frozen Z4 questions and of the search questions; for the development cases see there | [freeze record](tools/commentary_rag/results/2026-12-08-z4-primary-v1.freeze.json) (ADR-036); [search questions](docs/evidence/2026-12-25-search-questions/README.md); [entry 48, in German](docs/evidence/human-ratings.md); [100 new answers](docs/evidence/2026-12-29-judge-more-answers/README.md) |
| Four judges of the Z4 evaluation | `gpt-6.2-astra` and `gemini-4-carbon` (reasoning), `gpt-6-luna` and `jev-1.14.0` (typed); `gpt-6.2-sol` and `gemini-4-neon` only in a trial run of 8 December on made-up material; `gpt-6.3-astra` only for the third check on the position asked about, which is switched off, in the repeated measurement of 28 December and, with `gpt-6-luna` and `jev-1.14.0`, in the measurement on 100 new answers of 29 December | scored the Z4 answers and the control; measured against the author's ratings, one of the four, `gpt-6.2-astra`, meets the thresholds (kappa 0.69; against a second person's ratings of the same 20 answers, 14 of them equal to the author's, kappa 0.45, it reaches 0.36). In the repeated measurement `gpt-6.3-astra` judged 40 of these answers and the 20 with a planted error again. The measurement of the third check on new statements had too few cases to decide. On 100 new answers and 60 of a reserve, written by Claude Opus 5.5 and Qwen3.5-9B and rated by the author, `gpt-6.3-astra` clearly misses both thresholds: kappa over the 100, and the 20 wrong answers it should recognise, 9 of the 100 and 11 of the reserve | [Z4 evidence](docs/evidence/2026-12-11-z4-primary-run.md), [second rating](docs/evidence/2026-12-26-second-rating/README.md), [re-measurement](docs/evidence/2026-12-28-judge-remeasure/README.md) (#293), [third check](docs/evidence/2026-12-29-position-check/README.md) (#295), [100 new answers](docs/evidence/2026-12-29-judge-more-answers/README.md) (#304) |
| diagram-design and Archify (Claude Code skills, run locally) | the Claude Code model of the day | drew the earlier diagrams of the project work. The six pictures the documentation shows now replaced them on 29 December 2026 (#299): scripts of this project draw them, written by Claude Opus 5.6 in the claude.ai project | one drawing of 12 December, `docs/diagrams/z4-evaluation.svg`, with its source beside it; the others are only in the repository on GitHub; the new pictures: `docs/diagrams/`, their scripts: `tools/drawings/` (#298) |
| Eraser | the service's own, not stated | drew diagrams of the inherited base | only in the repository on GitHub |
| Graphify, June and July 2026 | Claude Fable and Claude Sonnet as its helper agents, IDs not recorded | built a graph of code and documents for finding things | `tools/hooks/`, only in the repository on GitHub |
| Understand-Anything, 31 December 2026 and 1 January 2027 | none of its own: the model that runs it, here the two of the presentations | a skill that maps files and how they connect. It ran on a chosen part of the copies before the presentations were made; with OpenAI Codex it covered 55 files, 47 of code and 8 documents, to its end; with Gemini it stopped before a map existed; on 1 January 2027 OpenAI Codex ran it at effort high, with nine helping agents of the same model, over 502 chosen files of a folder built from `27d8a6ca`. Such a map helps to find things and is never evidence | [KnowifyLab/Understand-Anything](https://github.com/KnowifyLab/Understand-Anything) at commit `c52a8315` (MIT licence); outside the repository, no file of its own |
| Context7 | none: a documentation service | looked up library documentation | no file of its own |
| OpenRig and the Claude Code plugin `security-guidance` | not recorded | OpenRig 0.7.21 handed one task from Claude Code to a Codex reviewer, in a trial outside the repository on 22 November 2026. The plugin commented on commits of 7 December 2026 by itself; the session checked its points. The plugin Superpowers was turned off for this project on 11 December 2026 (#131); no commit or pull request records a use of it | the texts of #64 and #107; no file of their own |

**What Codex wrote and led.**

- #235 to #240: the start check of the Change Analyst, two updates of the evaluation notebook, a message of the console when tariff data cannot be reached, the footnote marks on the approval sheet, the comparison of the search ways.
- #303, a second reader with a critic for the import, built and switched off: it put in the program of the claude.ai project, repaired it, ran the measurement and wrote the result.
- #305, the check whether the text of a statement is whole: repaired and extended from a patch of that project; a check of amounts, written anew, was left out after the review. Two helping agents ran test commands and the mock, model not reported.
- #307, the code and the tests of two corrections after the logic check, with words of that project that it checked and partly changed. One helping agent read, model not reported.
- #308, one development trial of two revised instructions for the reader of #303, prepared by that project: it corrected a count, ran the trial and wrote the result; the reader stayed switched off.
- #309, how code picks the short answer of the main page: it tried a patch of that project on cases of its own, repaired it, and wrote the code for lists from that project's rule.
- #310, one measurement of a change to the first passages a model gets for its draft: it clarified the rule and corrected the programs of that project before the first run, ran the measurement, read every statement shown and wrote the result; the change was not taken over.
- #311, the corrections after the two assessments and other checks: it put in eight patches of that project, added an exception to one of them with a test, and corrected the other findings on that project's list in the documentation, the notebook of the evaluation and the slides.
- #313, the last corrections: in a session of its own it drew slides 1 to 11 and the appendix anew, from words, figures and evidence that project had prepared. In a second one it put in that project's patches, which it read and tested, and its texts on the presentations made separately and on the last check of the folder, and corrected the findings of that check and of the three assessments of 1 January 2027.
- #314, the corrections after the repeated check of the folder: it read and tested a patch of that project, clarified the wording of step 8 and added a test and a safeguard so the folder check skips running the slide checker if the files differ from the commit. Three figures of slide 2 have a source that is in the folder, the build of the folder runs the check of the slides inside the folder, and the pipeline notebook says for the machine at hand who works in steps 4 and 8.

**What came from the claude.ai project, by pull request.**

- **Product code:** prototypes for #261, #275 and #279; the clickable design and the words of the main page (#291); a draft of the fifth bar on the page «Messung» (#293); 17 patches with their tests for known faults (#297); wording, first code, draft of the rule and known cases of the third check (#295); the marks on the comparison page (#296); seven patches with their tests for small repairs and for the training data of the fine-tuning experiment (#300); two patches with the second reader of the import, its tests, rule, cases and count, and with repairs of what #300 left open (#303); the first patch with its tests for the check of the text (#305) and for the short answer (#309), there also the later rule for lists; eight patches, most with tests, and the list of findings for #311; the note in the console's mock mode that the agent's search decision is test data, with its tests, the line with which `scripts/analyst` finds the poppler of the guide, with its test, and one sentence on the page «Messung» (#313).
- **Measurements:** the pages on the second rating and on the time of a look-up (#277); plan, cases, script and page text of #288, checked and changed there; the 66 changes and the first instructions of reader and critic (#292); the prepared data, the instruction for the lines, the exact test and a sheet with 45 proposed questions (#294); rule, the builder and the template of the rating sheet, of which the session edited the template, and 21 questions of #304; rule, four instructions and programs of the trial in #308; the change, the programs and the first version of the rule for #310; the page, the rule and the scripts for the author's ratings of the six short answers (#311).
- **Own checks, not independent:** the project counted the results of #304 again with code of its own and compared the final state of #309 with its own patch.
- **Pictures, pages and slides:** the script that counts the work of the project, with its test (#286, changed in #299); the six pictures and their two German versions for the notebook, taken over unchanged, with the scripts that draw and check them, for which the project read the skill `dataviz` of Claude Code and took no code or colour from it, corrections of the pipeline notebook and dated notes on older evidence pages (#298); a patch for the check of these pictures and words for the documentation (#299); the drawings of five slides and the German texts of the talk, set into the page by the session (#301) (The slides were drawn anew afterwards (#313)); a first draft of the beginning of this page and four corrections to it (#302); the result of #304 in this page, the chapters, the slides and «Messung» (#306); the words, the page and the recount after the logic check (#307); a draft of this declaration, the patch for the links and colours of the folder's view in GitLab, the one that raised the console's test tools and the one for a test with real models that was out of date (#312); the tasks for the two presentations, for the runs of Understand-Anything and for the last check of the folder, the list of confirmed findings of that check, the page on the recorded cost of the model calls and the words on the cost of the project, the table of the keys under "Start", the corrections of both notebooks after that check, and the words of the new rows, the plan, the words, the figures and the evidence of the slides drawn anew and of their appendix, the task for the drawings and small corrections to them, and the script, the question list and the changes to `praesentation/check.py` that go with them, the tasks for the three assessments of 1 January 2027, the lists of their confirmed findings and a patch that corrects words, one amount in the pipeline notebook with its test and two lines on a slide, and adds the overview of `tools/commentary_rag/` (#313); the patch for the corrections after the repeated check, with its tests (#314).

**Files from the claude.ai project that stand in the repository word for word.** Under [`docs/evidence/`](docs/evidence/README.md) 33 scripts:

| Folder | Scripts |
|---|---|
| `2026-12-21-search-ways/` | `scripts/equal_amount.py` |
| `2026-12-24-section-reader/` | `score.py` |
| `2026-12-26-forty-sentences/` | `auswerten.py`, `nachgeprueft.py`, `ziehen.py` |
| `2026-12-26-lookup-time/` | `check.py`, and the page beside the folder |
| `2026-12-26-model-order/` | `order_code.py` |
| `2026-12-26-position-link/` | `scripts/recount.py` |
| `2026-12-26-product-answers/` | `sample_state.py`, `24-december/answer_state.py`, `round-1/draw_sample.py` |
| `2026-12-26-reversed-meaning/` | `scripts/reversed_meaning.py` |
| `2026-12-26-second-rating/` | `zaehlen.py`, `test_zaehlen.py` |
| `2026-12-29-judge-more-answers/` | `bogen_bauen.py`, `fragen_bauen.py` |
| `2026-12-29-known-faults-repaired/` | `marked_signs.py` |
| `2026-12-29-reviewed-reader/` | `describe.py`, `inputs.py`, `one_import.py`, `same_answers.py`, `score.py`, `test_describe.py`, `test_score.py` |
| `2026-12-30-reader-history/` | `demo_passages.py`, `load_first_pass.py`, `one_import.py`, `repeat.py`, and beside them `counter-check.json` and four instructions in `variants/` |
| `2026-12-30-short-answers-judged/` | `excerpt.py`, `count/auszug.py`, `count/zaehlen.py`, `count/zaehlen.sh` |
| `2026-12-31-own-section-first/` | `start.py` |

Seven of the rules beside them come from there too, `rule.md`, `regel.md` or `regel-nachtraeglich.md` of the folders 2026-12-24-section-reader, 2026-12-26-forty-sentences, 2026-12-26-second-rating, 2026-12-29-judge-more-answers (with additions), 2026-12-29-reviewed-reader, 2026-12-30-reader-history and 2026-12-30-short-answers-judged. Under `experiments/`: the cases and the first two instructions in `reason-review/data/` (there called "by hand", because no program optimised them), and in `context-search/` eight files in `data/` beside Anthropic's published instruction, `wilcoxon.py` and `tests/trial-ranks.json`.

**Questions and cases drafted with AI.** `claude-opus-5-5`: the 20 Z4 questions and the development cases of phases 2 to 4 with the answer rubric. The author reviewed the eight cases of phase 2 and decided on the sets of phases 3 and 4 as a whole; a verifier agent of Claude Code that had not drafted them checked the six cases of phase 3; the drafts of the 19 cases of phase 4 were also checked by Claude, not case by case by a person. Claude in the claude.ai project: 67 of the 79 search questions (the other 12 were worded with AI, tool not recorded); 45 proposed questions for the experiment with a line of context, of which the author took over 34, reworded 10 and struck 1, and wrote 15 himself; the 48 practice questions of that experiment; and with `claude-opus-5-6` the 21 new questions of the measurement on 100 new answers, each confirmed by the author, one required statement worded more exactly by him. `claude-opus-5-6` in the session of #295: the constructed ones among the development cases of the third check. Claude, ID not recorded on that page: the 40 constructed statements that served as controls in the measurement of the third check ([29 December](docs/evidence/2026-12-29-judge-more-answers/position/README.md)); the author did not know that they were on his sheet.

Texts that a model wrote inside an experiment lie beside its results: the lines of context for the search (`claude-opus-5-6`, once more with the small local model) and the instructions of the GEPA search (`claude-opus-5-6`). Models that were only measured, never used as a tool, stand under [Models used](#models-used), "Measured only", and on the evidence page of their measurement. Where model output was accepted, corrected or rejected is recorded in the pull requests and in `docs/evidence/`.

**Third-party material.** Libraries are installed from the lockfiles (`services/*/uv.lock`, `apps/*/package-lock.json`, `experiments/reason-review/uv.lock`) and from `notebooks/ai-pipeline/requirements.txt`, and are not copied. Copied files, each with its licence where one is recorded:

- `tools/commentary_rag/templates/qwen3-4b-instruct-2507-4bit-50d42775.jinja`: the chat template of the model `mlx-community/Qwen3-4B-Instruct-2507-4bit` at revision `50d4277`, unchanged (Apache-2.0, Copyright 2024 Alibaba Cloud); origin, licence and retrieval date in [`tools/commentary_rag/templates/NOTICE`](tools/commentary_rag/templates/NOTICE).
- `tools/drawings/fonts/`: the font files of Inter and JetBrains Mono (SIL Open Font License 1.1), licence texts beside them (`OFL-inter.txt`, `OFL-jetbrainsmono.txt`); the pictures in `docs/diagrams/` and `notebooks/ai-pipeline/bilder/` embed parts of them.
- `praesentation/schriften.css`: the fonts Inter and JetBrains Mono (SIL Open Font License 1.1), licence texts beside it (`OFL-inter.txt`, `OFL-jetbrainsmono.txt`); the PDF of the slides embeds parts of them and no other font.
- `experiments/reason-review/page/fonts/` and `experiments/context-search/page/`: the font files of Inter and JetBrains Mono for the pages of the experiments (SIL Open Font License 1.1), licence texts beside them.
- `experiments/context-search/data/published-instruction.txt`: the instruction that Anthropic published with its method Contextual Retrieval in September 2024, unchanged, licence not recorded; the experiment adds "Answer in German." at run time and compares it with an instruction of its own ([evidence](docs/evidence/2026-12-29-context-search.md)).
- `data/raw/bag/al/`, only in the folder on the university's GitLab: unchanged copies of the seven BAG documents the product reads, the Analysenliste as workbook and as PDF and the commentary, each for 1 January and 1 July 2026, and the amendment of 1 July 2026; publisher Federal Office of Public Health (BAG), addresses and SHA-256 in `QUELLE.md` beside them. They are not under this project's MIT licence; [the author's assessment of the rights](docs/evidence/2026-12-03-z3-change-extractor.md#usage-rights-of-the-bag-texts) says what is open.
- `services/ingestion/sample-data/`: three records of the Spezialitätenliste (BAG, CC0-1.0). The small workbook beside them has the layout of the Analysenliste and five made-up rows; it is no BAG document.
- Extracts of the same public BAG documents, in these places:
  - test files: `services/ingestion/tests/fixtures/`, `services/serving/tests/fixtures/`, `apps/tarifguard/e2e-live/reference/`;
  - prepared data in `tools/commentary_rag/` and, in the console, two page pictures (`apps/tarifguard/public/vorbereitung/`), `apps/tarifguard/lib/preparation.json` and the recorded answers and tests (`apps/tarifguard/tests/`, `apps/tarifguard/e2e/`);
  - quotations and page pictures on the evidence pages and in the appendix of the slides, sentences and one page picture in both executed notebooks and in their stored outputs and inputs (`notebooks/ai-pipeline/gespeichert/`, `notebooks/z6-change-analyst/daten/`), quotations in `praesentation/belege.json`;
  - sentences of eleven editions of the commentary, 2021 to 2026, in the experiment with a reader and a critic (`experiments/reason-review/data/cases.json`, `page/stored.js`);
  - sentences and passages of nine editions, July 2022 to July 2026, in the experiment with a line of context (`experiments/context-search/data/`, `page/stored.js`);
  - sentences of six editions, July 2022 to July 2026, in the measurement on 100 new answers (`docs/evidence/2026-12-29-judge-more-answers/`);
  - sections of the two commentaries of 2026 and changed texts of three lists, July 2025 to July 2026, in the measurement of the second reader of the import (`docs/evidence/2026-12-29-reviewed-reader/`).
- `data/manifests/index-dates/`: the list on the BAG's publication page as the Internet Archive kept it on 28 July 2026.
- The console asks Google Fonts for Inter and JetBrains Mono (SIL Open Font License 1.1) when it is online. No font file is copied into it; without a network it uses the system's fonts.
- `apps/tarifguard/next-env.d.ts`: written by Next.js from its own template (MIT).
- An idea without code: the lines through all steps on the main page follow the [Transformer Explainer](https://github.com/poloclub/transformer-explainer) (Polo Club of Data Science, MIT).
- Four scripts in `tools/commentary_rag/probe_records/` are called "vendored" there: they come from an earlier probe of the author, not from a third party.
- Only in the repository on GitHub, not in the folder handed in: `.claude/skills/` with agent skills from [mattpocock/skills](https://github.com/mattpocock/skills) (MIT, five of them slightly changed; Claude Code worked by them, for example by `tdd` in #73; `new-source` and `tarifhub-evals` are the project's own), of which the skill `pr` reproduces the menu of visuals of the `show-me` skill from [humanlayer/humanlayer](https://github.com/humanlayer/humanlayer) (Apache-2.0); the hook `tools/hooks/post-commit-graphify`, changed from [Graphify](https://github.com/safishamsi/graphify) (MIT); reveal.js (MIT), whose notes plugin holds the Markdown parser [Marked](https://github.com/markedjs/marked) (MIT), with the fonts Inter and JetBrains Mono (SIL Open Font License 1.1) in the slides of the inherited base; the Archify viewer inside one earlier diagram (Apache-2.0 and MIT, its font JetBrains Mono under the SIL Open Font License 1.1, notices in the file); `next-env.d.ts` of Next.js in the two placeholder apps.

**Sources.** The data are public documents of the BAG: the Analysenliste with its amendments, its commentaries and its handbook, pinned by address and SHA-256 in [`data/manifests/`](data/manifests/), and the export of the Spezialitätenliste. On GitHub the documents are not committed, the application downloads them; the folder on the university's GitLab holds unchanged copies of the seven it reads, in `data/raw/bag/al/`, with their sources in `QUELLE.md`. 30 older documents of the LoRA experiment, two of which the comparison of text recognition used too, are pinned in `tools/commentary_rag/probe_records/inputs.json`. The Analysenliste of 1 July 2025 was read for the data of the LoRA experiment and for the measurement of the second reader of the import; the product does not show it. The documentation and literature behind a decision are cited in its ADR (`docs/adr/`) and evidence page (`docs/evidence/`); the publications behind the open problems on the [research page](docs/method/research-on-open-problems.md).

## Project structure

```
(this folder)
├─ README.md                  this page
├─ ABGRENZUNG.md              INHERITED and NEW per folder, with counts (German)
├─ apps/tarifguard/           EXTENDED   the console (Next.js); the pages under /change-analyst are new
├─ data/
│  ├─ manifests/              NEW        address and SHA-256 of the BAG documents of the product and the search
│  └─ raw/bag/al/             the BAG originals themselves: third-party files, see "Scope and licence"
├─ db/                        INHERITED  schema and forward-only migrations
├─ docs/                      EXTENDED   start with docs/index.md; architecture/, adr/, evidence/, method/,
│                                        diagrams/, img/, agents/, brand/
├─ experiments/               NEW        tried beside the product, not part of it
│  ├─ reason-review/          NEW        a reader and a critic look for the reason of a change
│  └─ context-search/         NEW        does a line that a model writes in front of each passage help the search
├─ notebooks/ai-pipeline/     NEW        the executed notebook that runs the pipeline, from the PDF to the answer
├─ notebooks/z6-change-analyst/  NEW     the executed notebook: cost, tokens, latency, traces, Z4 and Z5
├─ praesentation/             NEW        slides of the final presentation (PDF), their source, speaking notes, questions
├─ scripts/                   INHERITED  three helpers for the tariff database; NEW: analyst, which starts the Change Analyst
├─ services/
│  ├─ ingestion/              EXTENDED   import and freeze; new: import of dated editions, comparison of two editions
│  ├─ serving/                INHERITED  read API (REST, FHIR R4) and semantic search over the tariff records
│  ├─ mcp/                    INHERITED  read-only MCP tools over the read API
│  └─ intelligence/           INHERITED  rule checks without a language model
├─ tools/
│  ├─ commentary_rag/         NEW        the AI part, the Change Analyst: answer, search, agent, checks, API, evaluation
│  ├─ search_eval/, bench/    INHERITED  measurements of the semantic search
│  ├─ drawings/               NEW        draws the pictures of the AI steps from the evidence and checks them
│  └─ *.py                    NEW        write the navigation of docs/ and count the work
├─ .github/workflows/         EXTENDED   tests and website on GitHub
├─ .gitlab-ci.yml             NEW        website on GitLab: needs a runner and, below a repository root, its path in the CI settings
├─ AGENTS.md, CLAUDE.md, .claude/, .mcp.json   working rules and settings of the coding agents
└─ LICENSE, .env.example, .gitattributes, .gitignore, .gitleaks.toml, .gitleaksignore   licence, names of the settings, Git and secret scan
```

NEW, EXTENDED and INHERITED compare with the inherited base (commit 530f850). A service counts as extended only where its product code changed or grew. Each module of `tools/commentary_rag/`: [map of the commentary tool](docs/architecture/05-building-block-view.md#map-of-the-commentary-tool). Only on GitHub, and why: [ABGRENZUNG.md, "Nicht in diesem Ordner"](ABGRENZUNG.md#nicht-in-diesem-ordner).

## How the AI works

The Analysenliste, the official Swiss list of laboratory analyses, says what a laboratory may charge, and new editions change it several times a year. The reasons stand in a separate PDF, the commentary. For example: *what changed on 1 July 2026 for 4700.00 (order fee) and 1368.00 (newborn screening), and why?*

A search model, which turns text into numbers and writes nothing, makes the PDF searchable. A language model, an AI that reads and writes text, reads the passages found, decides whether to search again and writes a draft, and other models check the draft against its sources. This is retrieval-augmented generation (RAG) with an agent. The answer that counts does not use the draft: code builds it, and the draft stands beside it, labelled as AI text. Why code: of 71 statements that had passed every check, the author found 35 not fully supported (step 7).

[![One stored run of 20 December 2026 on tariff positions 4700.00 and 1368.00. Code picks 5 of the 31 passages of the commentary. The model finds them not enough, searches by word and meaning in its own words and gets 5 more. It writes 15 statements, each tied to passages. Code and two judge models let 12 pass and hold 3 back. The answer does not use this draft: code takes the official values and quotes sentences that a person approved.](docs/diagrams/ai-pipeline.svg)](docs/diagrams/ai-pipeline.svg)

*One stored run with Claude Opus 5.5, 20 December 2026. Filled boxes are code alone; in the dashed ones a language model works. Right of the vertical line: the answer code builds today.*

| Step | What happens, and who does it | What was measured |
|---|---|---|
| 1 **PDF** (parsing) | Code reads only the PDF with the pinned fingerprint (SHA-256). | no measurement of its own |
| 2 **Passages** (chunking) | Code cuts at sections and sentences, running text to 256 tokens (pieces of words) at most. | only through the search: better cuts raised Recall@5, the share of the evidence among the first five passages, from 0.667 to 0.833 on six development cases, the same that had led to the correction ([evidence](docs/evidence/2026-11-14-commentary-retrieval.md)) |
| 3 **Vectors** (embedding) | The search model `multilingual-e5-large`, on your computer, turns each text into [1024 numbers](notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb): similar meaning, similar numbers. | only with the search; no other model compared |
| 4 **Index** (vector index and BM25) | Code stores them in SQLite, searching only the editions asked about. | in a development index, the same first ten passages as the pilot (an earlier command-line program) in 63 of 63 rankings; without the limit to an edition, the product's ranking took 22 of 40 first passages from a wrong one (16 commentaries) ([evidence](docs/evidence/2026-12-03-z1-passage-index.md)) |
| 5 **Search** (hybrid retrieval) | Code and the search model rank passages by words (BM25) and meaning; code joins both. | all marked evidence among the first five for 73 of 76 easy questions ([evidence](docs/evidence/2026-12-25-search-questions/README.md)). The first passages that code picks (step 6) were counted: with each of the 174 changed positions asked alone they hold 188 of 212 approved reasons, 132 of these one sentence that explains 132 positions ([evidence](docs/evidence/2026-12-31-own-section-first.md#the-start-without-asking-a-language-model)); for 1368.00 three of three, for 4700.00 none of four, for the pair two of seven ([evidence](docs/evidence/2026-12-30-short-answers-judged.md#what-the-model-gets-first)) |
| 6 **Agent** (tool use) | A language model gets the question and up to five passages chosen by code (position, date), decides whether something is missing and searches in its own words; code allows two searches, ten passages per attempt. | in the pilot, one run, the ranking choosing the first passages: 18 of 19 cases solved, as many as a fixed search with ten passages; no advantage shown ([chapter 10](docs/architecture/10-quality-and-evaluation.md#phase-4-extension)) |
| 7 **Draft** (generation) | The same model writes single statements and cites the passages it uses. | on the comparison arm (a model writes the answer there; the main page runs it too), with Claude and the local model of that time: 36 of 71 statements that passed every check were fully supported, 35 not; six selections, 19 December 2026 ([entry 14, in German](docs/evidence/human-ratings.md), [chapter 10](docs/architecture/10-quality-and-evaluation.md#release-gate-of-the-comparison-arm)) |
| 8 **Check** (LLM-as-a-judge) | Code compares numbers, dates and positions; models of another provider, two checks in a row, read the statements beside their passages. A statement code cannot confirm needs their yes; otherwise it is withheld, its wording hidden. Without their key only code-confirmed statements show. | none of 40 made-up reasons passed; but 2 of 11 true reasons were withheld too ([evidence](docs/evidence/2026-12-25-causal-judges.md)). Passing is no proof (step 7) |
| 9 **Answer** | Code builds it from official values and from sentences of the Federal Office of Public Health (BAG) that the author approved; no model writes it. | a second program sharing no code agreed with 174 of 174 answers on values, wording and places ([evidence](docs/evidence/2026-12-25-second-round-fixes.md)); the author judged whole answers on samples; he judged all six short answers of the main page: 2 of 6 passed, after a correction 3 of the other 4, and the last one, 4700.00, after a second correction ([evidence](docs/evidence/2026-12-30-short-answers-judged.md)) |
| 10 **Measurement** (evaluation) | Code counts, people and judge models rate, judges are measured against people. | of four judge models one, `gpt-6.2-astra`, agrees closely enough with the author on 20 whole answers: kappa (agreement beyond chance, 1 is full) 0.69, but 0.36 against a second person ([first run](docs/evidence/2026-12-11-z4-primary-run.md), [second rating](docs/evidence/2026-12-26-second-rating/README.md)). Of five further answers the author rated wrong, it called none wrong ([evidence](docs/evidence/2026-12-28-judge-remeasure/README.md)). On 100 new answers of 29 December the newer `gpt-6.3-astra` agrees too little with the author: kappa 0.26, 0.39 and 0.33 in three passes, where at least 0.6 is asked ([evidence](docs/evidence/2026-12-29-judge-more-answers/README.md)) |

Numbers as in the [pipeline notebook](notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb). File, decision and measurement per step: [chapter 6](docs/architecture/06-runtime-view.md#the-steps-at-a-glance); figures with limits: [Evaluation](#evaluation).

**Fine-tuning** and an OCR diagnostic were tried beside the pipeline and are not part of it. A small model with a LoRA adapter, an add-on learned from examples, should list the changes in a sentence: on the corrected data set its three runs named the position of 0, 7 and 10 of 17 entries, which by the rule fixed before is not decidable ([evidence](docs/evidence/2026-12-23-z3-dataset-v2.md), ADR-034).

**A reader and a critic** ([`experiments/reason-review/`](experiments/reason-review/README.md)) were tried too: in a LangGraph graph, a small local model marks the sentences that give a change's reason, a larger one, the critic, tries to refute them, a person decides. Of 30 changes kept apart, the larger model alone read 23 without error, the small one 7, the small one with the critic 13 ([evidence](docs/evidence/2026-12-28-reason-review.md)). On 29 December 2026 it was built into the import, with `claude-sonnet-5-6` in both roles. It [passed all five conditions](docs/evidence/2026-12-29-reviewed-reader.md), with 19 of 30 changes error-free in at least two of three passes, but failed the check of the passages the demo starts with. In a [development trial](docs/evidence/2026-12-30-reader-history.md) on 30 December neither of two revised instructions met the rule. So it stays off: on the local and the Claude route the import still reads the commentary with the small local model.

**A line of context** that a model writes before each passage (Contextual Retrieval, [`experiments/context-search/`](experiments/context-search/README.md)) was tried for the search: on 59 questions across nine commentaries, fewer passages (counted up to 30) had to be read than with today's search in 25, more in 7; not measured within one edition, as the product asks ([evidence](docs/evidence/2026-12-29-context-search.md)).

### Read the code in five files

All in [`tools/commentary_rag/`](tools/commentary_rag/), in this order:

1. [`retrieval.py`](tools/commentary_rag/retrieval.py): the search. `Retriever.rank` orders passages by words and by meaning, `fuse` joins the rankings.
2. [`evidence_search.py`](tools/commentary_rag/evidence_search.py): the same search as a tool for the model; `SearchLimits` holds the bounds.
3. [`evidence_agent.py`](tools/commentary_rag/evidence_agent.py): the agent's loop, `run_case`; `INSTRUCTION` says when to search again.
4. [`generation.py`](tools/commentary_rag/generation.py): what the model is told, `SYSTEM_PROMPT`, and the form of its answer.
5. [`answer_gate.py`](tools/commentary_rag/answer_gate.py): `gate` decides which statements a reader may see.

[`analyst_api.py`](tools/commentary_rag/analyst_api.py) joins them for the console; [`evidence_answer.py`](tools/commentary_rag/evidence_answer.py) builds the answer without a model.

## Start

**Start with the notebook** to see the AI work step by step. The console is the web application: its main page shows the same steps for a question, its product page the whole answer by code, its comparison page a model's answer.

| | Notebook | Mock mode | Local route | Claude API route |
|---|---|---|---|---|
| Shows | the ten steps | recorded and test data, one stored AI run on the main page | the whole application, no key | the same, with Claude |
| You need | uv | Node.js 22 | uv, Node.js 22, poppler, Ollama with two models | the same with one model, and a key |
| Download, about | 3 GB (Linux 5.5 GB) | 0.15 GB (0.5 GB on the disk) | 12 GB, Linux more | 5 GB, Linux more |
| Cost | none; Claude: about USD 0.15 a run; AI checks USD 0.50 to 0.60 more, 0.15 on a local draft | none | none; with a key for the AI checks these are paid | each «Fragen» on the main page: USD 0.22 to 0.91 in six runs, mostly AI checks |
| Computed now | steps 1 to 5, 9, 10; with a model (Ollama or a Claude key) 6 to 8, AI checks with an OpenAI key | only the hits of «Agent»'s scripted searches | import, search, answers, models | the same |
| Stored or invented | without a model, steps 6 to 8 from a stored real run, labelled | every answer | only stored runs, measurements and «Vorbereitung» | the same |
| Tried on | macOS (Apple silicon); Windows Server 2025 and Ubuntu 26.04 servers, not a laptop (no language model) | macOS, Ubuntu 24.04 | macOS (Apple silicon, 32 GB); parts on Ubuntu 24.04 | macOS |

**Which key you need.** One is enough for the paid route: Anthropic's. OpenAI and Google models write no answer here.

| You have | Who writes the draft | AI checks | Shown of the draft |
|---|---|---|---|
| no key | the local model, through Ollama | off | only what code confirms |
| `ANTHROPIC_API_KEY` | Claude | off | only what code confirms |
| `OPENAI_API_KEY` | the local model, through Ollama | on | also what both checks release |
| both | Claude | on | also what both checks release |
| a Gemini key only | as without a key: Google's models were asked in measurements only | off | only what code confirms |

In every row code builds the answer that counts, complete and the same. The quickest real run with only a key of Anthropic is the notebook: it needs no Ollama. The console needs Ollama on both routes, because a small local model reads the commentary at the import. In the console the start command chooses who writes, in the notebook the key does.

**Run every command in the folder that holds this README** (on the university's server: `projektarbeit/`, not the clone's root).

### Notebook of the AI pipeline

[`notebooks/ai-pipeline/`](notebooks/ai-pipeline/README.md) is German, with outputs of a real run of 28 December 2026, so [reading it](notebooks/ai-pipeline/TarifHub_AI_Pipeline.ipynb) needs nothing. To run it, follow the three commands of its [README](notebooks/ai-pipeline/README.md).

### Mock mode: no key, no model

You need [Node.js](https://nodejs.org/) 22 with npm 10.

```bash
(cd apps/tarifguard && npm ci)
(cd apps/tarifguard && npm run dev:mock)
```

1. Open <http://localhost:3000/change-analyst>: «Vorbereitung» and «Messung» show committed data, and at 4700.00 with 1368.00 «Früheren Lauf ansehen, ohne Modellaufruf» opens a stored real run with Claude Opus 5.5 of 20 December 2026. Its first four steps («Suche», «Agent», «Entwurf», «Prüfung») open now; «Antwort» opens after steps 2 and 3.
2. The main page says «Noch kein vorbereiteter Vergleich gespeichert.» At <http://localhost:3000/change-analyst/vergleichsarm> choose «Fassung 1. Juli 2026 importieren»: a recorded import plays back in a few seconds. It is an earlier import with 40 passages; «Vorbereitung» shows today's 43, because footnotes have become passages of their own.
3. On the main page choose «Fragen»: the answer by code appears, with the reason the author approved; the four step boxes before it say «nicht gelaufen».

A «Mock-Modus:» banner stands above every page; no model runs and no answer is built. The six prepared questions and 19 other changed positions (1779.00, 1762.00) show answers recorded from the real API with the author's approvals. On the comparison page seven of the 174 positions open after the import: the runs for 4700.00 and 1368.00 are hand-written and are labelled «MOCK (Testdaten)»; 1006.00, 1012.00, 1474.10, 6107.35 and 6203.56 play one and the same recorded run, that of 6107.35. The others answer «Position unbekannt». With «Agent» only the hits of two scripted searches are counted now; time and price are examples. On the product page the rest of the list answers «Antwort unbekannt»; of other numbers it knows a few (1021.00, 1999.00) and says it could not check the rest. `/change-analyst/gespeichert` lists twelve stored runs; four open (P04, P05, V01, V02). `/search`, `/explain`, `/coding-check` and `/review` show invented records. Ctrl-C stops it.

### Before a real start

Both real routes need, once:

1. **[uv](https://docs.astral.sh/uv/getting-started/installation/) 0.11 or newer and Node.js 22 with npm 10.**
2. **Ollama** (it runs models locally), running (or the app from [ollama.com](https://ollama.com)). The check has to print a version, else an import ends as «teilweise».

   ```bash
   brew install ollama
   brew services start ollama
   ```

   ```bash
   curl -fsS http://127.0.0.1:11434/api/version
   ```

   Both routes need the first model (2.5 GB); it reads the commentary when a page imports an edition. Only the local route needs the second (6.6 GB):

   ```bash
   ollama pull qwen3:4b-instruct-2507-q4_K_M
   ollama pull qwen3.5:9b-q4_K_M
   ```

3. **poppler**, which reads the PDFs. Tested is 26.02.0; a newer one (`brew install poppler`) gives the same answers, but the simple search then reads «nicht ermittelt». [How to get 26.02.0](docs/agents/change-analyst.md#before-you-start).

**Memory and download.** The API holds about 3.8 GB for its search model, the local language model needs its own (M1 Pro, 32 GB). Download: see the table; the Ollama models are 2.5 and 6.6 GB.

**Other systems.** The console was not tried on Windows: mock mode needs only Node.js (in PowerShell change into `apps/tarifguard` and run both npm commands there), the API needs WSL 2. On a Mac the notebook and both real routes need Apple silicon and macOS 14 or newer.

### Local route: no key, no cost

First terminal: import January once, start the API.

```bash
env -u ANTHROPIC_API_KEY scripts/analyst provision --start-manifest data/manifests/bag-al-start.json
scripts/analyst start
```

Second terminal:

```bash
(cd apps/tarifguard && npm ci && ANALYST_BASE_URL=http://127.0.0.1:8090 SERVING_BASE_URL=http://127.0.0.1:8000 npm run dev -- -H 127.0.0.1)
```

1. Open <http://127.0.0.1:3000/change-analyst/vergleichsarm> and choose «Fassung 1. Juli 2026 importieren»: about two minutes on an M1 Pro.
2. Open <http://127.0.0.1:3000/change-analyst>, choose a question and «Fragen». The answer by code appears after a few seconds; beside it one run of the model starts, at most 870 seconds (recorded runs: 84 seconds with the local model, 31 to 75 with Claude). Here the model costs nothing, and no question, value or passage leaves the computer unless a key for the AI checks is set. Without `OPENAI_API_KEY` this page and the comparison page show only what code confirms (2 of 15 statements in a recorded Claude run): no fault.
3. On the [product page](http://127.0.0.1:3000/change-analyst/alle-aenderungen) «Agent» (search again) and «Modell ordnet» (reorder sentences) add a model; by default it asks none.

**Without a language model:** <http://127.0.0.1:3000/change-analyst/gespeichert> opens twelve real runs of 20 December 2026 from stored files. It needs the console and the API, which starts only after `provision` has run once; no July import, key or Ollama.

### Claude API route: your key, a limit

Prepare and import as locally, without `qwen3.5:9b-q4_K_M`. Keys go into `.env` in this folder, one per line; Git ignores it.

| Line in `.env` | Used for |
|---|---|
| `ANTHROPIC_API_KEY=...` | the model of this route |
| `OPENAI_API_KEY=...` | both checks of the comparison arm, on either route; without it that page shows only what code confirms, and so does the main page |
| `TYPESAFE_API_KEY=...` | one more model for the first check, only when a setting names it |

Then, instead of `scripts/analyst start`:

```bash
TARIFHUB_ANALYST_PROVIDER=claude TARIFHUB_ANALYST_LIMIT_USD=25 scripts/analyst --env-file .env start
```

Each «Fragen» on the main page is then paid (single runs, no forecast): with both keys USD 0.65 to 0.91 for 4700.00 with 1368.00, USD 0.22 and 0.27 for 1012.00 with 1745.00 ([28 December, in German](docs/evidence/2026-12-28-ai-engineering-console.md), [29 December](docs/evidence/2026-12-29-known-faults-repaired.md#real-runs-on-29-december)), mostly for the OpenAI checks, which the limit does not cover.

- **25 is a ceiling, not a price,** for this route's Claude calls together.
- **Do not set it much lower.** Before asking, the comparison arm sets aside one attempt's worst case, USD 4.4352; with less left it refuses every question.
- **Keep the value.** The cost books remember the first limit; with another, no model is asked («Kostengrenze geändert, die Kostenbücher gelten noch für die alte»). A new limit needs a new folder: `TARIFHUB_ANALYST_BOOKS=$HOME/.local/share/tarifhub/books-2`.

For AI checks on the local route use `scripts/analyst --env-file .env start`. On the Claude route, without its key or with a limit of 0, the comparison arm answers «Claude nicht freigegeben»; code's answer still works.

Details: [commands](docs/agents/change-analyst.md#start) and [variables](docs/agents/environment.md).

## What TarifHub does

A Swiss laboratory may bill an analysis only as the **Analysenliste** allows. The Federal Office of Public Health (BAG) publishes this list. Each analysis has a position number and tax points (Taxpunkte, TP), one worth one franc. Editions come as workbooks and PDFs of over 1000 pages.

**No language model computes or changes a tariff value.** Values come from the official workbook through plain code.

### What you can ask

The console, in German, compares the editions of 1 January and 1 July 2026, in which **174 positions changed**:

| Page | What it shows | Who writes the words |
|---|---|---|
| Main page, `/change-analyst` | how the AI works: «Vorbereitung» (passages, vectors, index), «Frage» (the steps of a question), «Messung» (what each step was measured to do) | a model writes the draft, labelled as AI text; code builds the answer |
| Product page, `/change-analyst/alle-aenderungen` | all 174 changed positions, the search for a position number, the whole answer with every source | code, from official values and sentences of the BAG |
| Comparison page, `/change-analyst/vergleichsarm` | a model's answer to the same kind of question, and the import of an edition; the **comparison arm** here, whose agent also runs on the main page | a model, labelled as model text |

On the **main page** choose one of six prepared questions and «Fragen». With a configured model you see passages, search words, the number of statements and the check; the statements appear only after it. In a wide window lines join a passage to the statements that cite it, which proves nothing. The valid answer, by code, stands under «Antwort» ([evidence, in German](docs/evidence/2026-12-28-ai-engineering-console.md)).

On the **product page** the six prepared questions stand first, for example «4700.00 Auftragstaxe»; two of them join a pair of positions with +. Every other changed position is in the list below «Fragen» ([evidence](docs/evidence/2026-12-24-all-changed-positions.md)), and any other number can be typed into the search field; the page says what the files prove, for example that 1105 of the 1280 did not change ([evidence](docs/evidence/2026-12-25-position-lookup.md)). Above each answer: «Diese Antwort baut Code, kein Sprachmodell (KI), aus amtlichen Werten und Sätzen des BAG.» ([evidence, in German](docs/evidence/2026-12-27-plain-console.md)). It begins with what changed, in wording the author approved ([evidence](docs/evidence/2026-12-25-short-answers.md)), then values, texts of both editions and sentences of the commentary, linked to the original. For 164 of the 174 positions the commentary gives a reason, for 9 it only describes the change, for 1762.00 it names none.

At 30 of the 174 positions workbook and PDF of July differ; the page shows both, deciding nothing ([evidence](docs/evidence/2026-12-25-list-notices.md)). The comparison reads the workbooks, so 6299.50, corrected in the PDF alone, is not among them and has its own note. The 2027 edition is not imported but reserved as test material ([ADR-036](docs/adr/036-evaluation-data-and-judges.md)).

## Boundary: the inherited base and the project work

The project builds on an existing platform, the inherited base (commit 530f850 of 3 July 2026). Taken over were import and freeze of the two lists, the read API with semantic search, the MCP server, rule checks, database schema and console. Everything after that commit is project work: above all the **Change Analyst** and its evaluation.

To check it: [`ABGRENZUNG.md`](ABGRENZUNG.md), [every change since the base](https://github.com/erhanuenlue/tarifhub/compare/530f850...main), [the steps](docs/agents/cas-ai-engineering.md) and [changes since the interim reports](docs/method/changes-since-interim-reports.md).

## Models used

The comparison arm is the agent that also writes. It runs on the comparison page and, beside the answer, on the main page.

| Route or role | Model ID | What it does | Read from `tools/commentary_rag/` |
|---|---|---|---|
| Product page, answer (default on every route) | none | code builds it from records, official texts, approved sentences | `evidence_answer.py`, `MODEL` |
| Local route (the default): agent, model order and comparison arm | `qwen3.5:9b-q4_K_M` (Qwen3.5-9B through Ollama), since 24 December 2026 ([evidence](docs/evidence/2026-12-24-local-model-switch.md), ADR-033) | «Agent», «Modell ordnet», the answer of the comparison arm | `local_provider.py`, `AGENT_DEFAULT_MODEL`; `analyst_api.py`, `_local_model` |
| Claude API route: agent, model order and comparison arm | `claude-opus-5-5` | the same three roles | `generation.py`, `MODEL` |
| Section reading of every import, on both routes | `qwen3:4b-instruct-2507-q4_K_M` | reads the commentary section by section (ADR-035) | `analyst_api.py`, `_reader`; `local_provider.py`, `DEFAULT_MODEL` |
| Embedding of the commentary passages | `intfloat/multilingual-e5-large`, revision `3d7cfbdacd47fdda877c5cd8a79fbcc4f2a574f3` | ranks passages with BM25; the product page's 176 questions were embedded once, offline | `analyst_provision.py`, `E5_MODEL`, `E5_REVISION`; `evidence_queries*.json`, `model` |
| First check of the comparison arm, the source check, with `OPENAI_API_KEY` | `openai/gpt-6-luna` and `openai/gpt-6.3-astra` by default, `typesafe/jev-1.14.0` on request | reads each statement of a model-written answer that code has not withheld already, against its passages | `claim_verifier.json`, `default`, `judges` |
| Second check of the comparison arm, both routes, with `OPENAI_API_KEY` | `gpt-6.3-astra`, effort `high` (variant V1b) | can only withhold what the source check released ([Evaluation](#evaluation)) | `second_check.json`, `judge_v2.json`: `variant`, `providers` |
| Field proposals before the freeze (inherited base) | `claude-opus-4-8` | proposes fields that are no tariff values; without a key a fixed mapping runs | `services/ingestion`: `config.py`, `DEFAULT_AI_MODEL` |
| Semantic search over the tariff records (inherited base) | `intfloat/multilingual-e5-large` | ranks records; the tests use a fixed stand-in | `services/ingestion`: `embedder.py`, `_build_e5_embedder` |
| Built and switched off: the second reader of the import | `claude-sonnet-5-6`, effort `medium` | reads one official change and one section at a time; the same model as critic, in a request of its own, can only strike a sentence called a reason ([evidence](docs/evidence/2026-12-29-reviewed-reader.md)) | `reviewed_reader.py`, `MODEL`; `import_reader.json`, `decision` |
| Evaluation only: the third check of the comparison arm, built and switched off | `gpt-6.3-astra`, effort `high` | is told the position asked about; its measurement had too few cases to decide ([evidence](docs/evidence/2026-12-29-position-check/README.md)) | `position_check.json`, `judge`, `modes` |
| Evaluation only: the Z4 answers | `claude-opus-5-5`, effort `high` | answered the frozen questions under the variants A, B and C | `z4/z4_live.py`, `generation.MODEL`; `generation.py`, `MODEL` |
| Evaluation only: the 100 new answers of 29 December 2026 and their reserve | `claude-opus-5-5`; `qwen3.5:9b-q4_K_M` | answered 100 open questions, 21 of them without an answer in the commentary, for the judges | `z4/z5_more.py`, `MODELS` |
| Evaluation only: the Z4 judges | `openai/gpt-6.2-astra`, `gemini/gemini-4-carbon`, `openai/gpt-6-luna`, `typesafe/jev-1.14.0`; `openai/gpt-6.3-astra` in the repeated measurement of 28 December 2026 and, with `openai/gpt-6-luna` and `typesafe/jev-1.14.0`, on the 100 new answers of 29 December | scored the answers against the human reference | `z4/judges-protected.json`, `z4/judges-remeasure.json`, `z4/judges-more.json`, `model` |
| Experiment only: the Z3 LoRA extractor | `mlx-community/Qwen3-4B-Instruct-2507-4bit`, revision `50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b` | base model of the LoRA experiment (ADR-034) | `change_extractor.py`, `MODEL`, `MODEL_REVISION` |

**Measured only, in no step of the product:** the reranker `BAAI/bge-reranker-v2-m3` (local, not adopted); for scanned pages Docling with RapidOCR (PP-OCRv6 German) and TableFormer, and PaddleOCR-VL-1.6 (local, not implemented, [ADR-032](docs/adr/032-intake-parser-routing.md)), and as a diagnostic LiteParse with OCRia-nano-1 (local); the local models compared on 13 December 2026, `gemma4:12b-it-q4_K_M` and `gemma4:26b-a4b-it-q4_K_M` ([evidence](docs/evidence/2026-12-13-local-model-comparison.md)), and three runs each of `mistral:latest` and `MichelRosselli/apertus:latest` that day ([evidence](docs/evidence/2026-12-13-demo-claude-runs.md)); Apertus-8B-Instruct-2509 ([ADR-033](docs/adr/033-local-models.md)); `claude-opus-5-5` for the answers of the pilot; `gemini-4-carbon` in the measurements of the second check; `gpt-6.2-sol` and `gemini-4-neon` in the trial run of the judges on 8 December ([notebook](notebooks/z6-change-analyst/README.md)); in the two experiments `claude-sonnet-5-6` as reader and critic, `claude-opus-5-6` as writer of instructions and of lines of context, and the small local model `qwen3:4b-instruct-2507-q4_K_M` for both. Each with its measurement: [chapter 10, "Every place where a model works"](docs/architecture/10-quality-and-evaluation.md#every-place-where-a-model-works).

The providers called are Anthropic (the Claude API route; in measurements the Z4 answers, answers of the 100 new ones, both experiments, and the second reader of the import with its trial, which sent official changes and sections of the public commentary), OpenAI (both checks of the comparison arm; in measurements the third check and judges of Z4 and of the 100 new answers), TypeSafe (the first check when a setting names it; in measurements a judge of Z4 and of the 100 new answers) and Google (never in the product: a Z4 judge, two variants in the measurements of the second check, a judge in a trial run). On the local route without a key for the checks no question, value or passage leaves the computer, because Ollama runs locally; a console that is online loads two fonts from Google Fonts.

What is sent is public BAG material and what was written about it: questions, statements and answers of the models and, in evaluations, the required statements of a right answer, partly in the author's words, and his marks of the sentences that give a reason. Personal or patient data is never sent.

| Provider | Used for | Training on what is sent | How long it is kept | Source, read on 31 December 2026 |
|---|---|---|---|---|
| Anthropic, `api.anthropic.com` | the Claude API route, measurements | "Anthropic may not train models on Customer Content from Services." | inputs and outputs are deleted within 30 days, except with a service of longer retention under one's own control, under another agreement, to enforce the usage policy, or where the law asks for it | [Commercial Terms of Service](https://assets.claude.com/cbc0cee5a5580ef30c81ccf745ef439aa7c47921.pdf), effective 17 June 2025; [retention](https://privacy.claude.com/en/articles/7996866) |
| OpenAI, `api.openai.com` | both checks, measurements | "data sent to the OpenAI API is not used to train or improve OpenAI models (unless you explicitly opt in to share data with us)"; sharing is off by default. Separately, "for a limited subset of API customers who do not have modified retention enabled and are not managed by our sales team", OpenAI "may use API content to train safety classifiers and conduct safety evaluations" | abuse monitoring logs for up to 30 days, unless the law or protection from harm requires longer. The second check sends `store: false`; for the source check the setting of the OpenAI project decides whether a completion is saved | [your data](https://developers.openai.com/api/docs/guides/your-data), [sharing](https://help.openai.com/en/articles/10306912) |
| Google, `generativelanguage.googleapis.com` | measurements only | for paid services Google "doesn't use your prompts [...] or responses to improve our products"; for users in Switzerland the same terms hold for the free quota | logged "for a limited period of time, solely for detecting and preventing violations" of its use policy and for disclosures the law requires | [Gemini API terms](https://ai.google.dev/gemini-api/terms), effective 23 March 2026 |
| TypeSafe, `api.typesafe.ai` | the first check on request, measurements | "Jev is not trained on customer inputs or outputs." | no fixed period is published: "only as long as reasonably necessary to provide the services"; deletion on request | [help page](https://help.typesafe.ai/articles/5974925716) |

By the author's statement, sharing was disabled in his OpenAI account on 27 December 2026. On 1 January 2027, also by his statement, its page on data retention showed neither Zero Data Retention nor Modified Abuse Monitoring, and API call logging was set to "Enabled per call": a chat completion sent without `store` is then not saved for later retrieval, distillation or evaluations. This setting does not affect abuse monitoring logs. No call in this repository goes to OpenAI's Responses API, which saves by default. Sharing concerns the training of models. The separate use for safety classifiers and safety evaluations does not require an opt-in to model training, and OpenAI does not say which accounts it concerns, so it cannot be ruled out for what this project sent to OpenAI, the author's own required statements among it. By these terms it is excluded only for accounts with modified retention, which OpenAI has to approve, and for accounts its sales team manages. Requesting modified retention is the next step before further texts of the author's own go there.

## Architecture

| Layer | What it does | Where | Origin |
|---|---|---|---|
| Ingestion | reads, maps, checks and freezes the official files; dated editions, comparison | `services/ingestion/` | inherited, extended |
| Serving | read-only REST and FHIR R4 API: record at a date, versions, semantic search | `services/serving/` | inherited |
| MCP | three read-only tools for AI agents: `search_tariffs`, `get_tariff`, `explain_record` | `services/mcp/` | inherited |
| Intelligence | rule checks over frozen records | `services/intelligence/` | inherited |
| Console | search, record detail, review, rule explanation, coding check, the Change Analyst's pages | `apps/tarifguard/` | inherited, extended |
| Change Analyst | change brief, answer, search, agent, checks, API and evaluation | `tools/commentary_rag/` | **new** |

A frozen record carries a SHA-256 hash over its content, and each change adds a version. A test in CI fails as soon as code on the path of a value can import a client for a language model.

### How the Change Analyst answers

The steps of [How the AI works](#how-the-ai-works) by page; how they run: [chapter 5](docs/architecture/05-building-block-view.md), [chapter 6](docs/architecture/06-runtime-view.md).

- **Main page:** «Vorbereitung» shows steps 1 to 4, «Messung» step 10; «Fragen» runs steps 5 to 9, the 9th by code beside the model's run.
- **Product page** ([ADR-037](docs/adr/037-evidence-answer.md)): step 9, then the simple search of step 5 beside it. «Agent» and «Modell ordnet» can add a model. At 135 of the 174 positions there is something to order, and at the ten lowered analyses no model is asked. Their benefit was measured on the prepared questions only.
- **Comparison page:** steps 1 to 4 at an edition's import, then 5 to 8 for a question about any position.

The author approved the prepared questions' sentences one by one, and for the other 170 positions sentences and forms for groups of them; code proves for each answer why a sentence belongs to the position ([evidence, in German](docs/evidence/2026-12-20-evidence-answer.md)). Each judge model's support threshold was chosen on judged development examples; whether 0.9 is right nine times in ten was not examined ([evidence](docs/evidence/2026-12-14-claim-verifier-calibration.md)).

### How the judges were measured (Z4)

[![Agreement on 20 answers, Cohen's kappa, required at least 0.6. Against the author: astra 0.69, carbon 0.41, jev 0.26, luna 0.13. Against a second person: astra 0.36, carbon 0.30. Planted errors accepted at least partly, allowed at most 20 percent: astra 2 of 20, carbon 0 of 17, jev 4 of 20, luna 4 of 20. Measured later, on 28 December 2026, with the same answers: gpt-6.3-astra, kappa 0.83, 0.69 and 0.69 in three passes, planted errors accepted 1, 2 and 1 times. Neither measure shows this: of five further answers that the author rated wrong, neither version of astra called one wrong.](docs/diagrams/judge-models.svg)](docs/evidence/2026-12-11-z4-primary-run.md)

In Z4 a model answered 20 frozen questions in three variants; four other models judged them, measured against the author's ratings. A specialist with tariff experience rated the same 20 answers blind: 14 of 20 verdicts are the same, Cohen's kappa 0.45. One judge, `gpt-6.2-astra`, meets both limits against the author's ratings (0.69); against the specialist's ratings it reaches 0.36. On 28 December 2026, after these results were known, the newer `gpt-6.3-astra` judged the same answers in three passes: kappa 0.83, 0.69 and 0.69 against the author's ratings, both limits met in 3 of 3. This is about whole answers and says nothing about the product's check of single statements. The limits also miss something: the author had rated five of 20 further answers wrong, and neither of the two models called one of them wrong ([re-measurement](docs/evidence/2026-12-28-judge-remeasure/README.md)).

On 29 December 2026 `gpt-6.3-astra` judged 100 new answers, and 60 of a reserve in which errors are more likely; the author had rated all of them blind. With December's instruction it clearly misses both limits: kappa 0.26, 0.39 and 0.33 in three passes, and of the 20 answers he rated wrong or misleading it did not recognise 14, 12 and 12 as wrong; in each pass it called 3 of them right. One rule added to the instruction is not shown to help. This too is about whole answers, not about the product's check of single statements ([evidence](docs/evidence/2026-12-29-judge-more-answers/README.md)).

## Evaluation

**Strongest and weakest result per step:**

- **Search:** all evidence in the first five for 73 of 76 easy questions; weakest, the import's reasons (3 of 8).
- **Agent:** Claude found 25 of 27 sentences the simple search left open, which with as many passages closes 22 of them; weakest, no answer changed, no advantage shown.
- **Drafts and checks:** no made-up reason passed (0 of 40); weakest, 35 of 71 statements not fully supported, a rule missed locally by the second check.
- **Answer by code:** a second program agreed on all 174; weakest, completeness was judged by the author on samples, so read the original.
- **Judges:** on 20 answers one of four agrees closely enough with the author, kappa 0.69; weakest, not with a second person, 0.36 (the two people gave the same verdict on 14 of the 20, kappa 0.45), and it missed all five wrong answers among 20 others. On new answers of 29 December its newer version misses both limits.

Rows are never added up. Judge names: [Models used](#models-used). Evidence is often German.

| What | Measured on | Result | Limit | Page |
|---|---|---|---|---|
| **Search and import, steps 1 to 5** |
| Phase 2, retrieval | 8 development cases (6 with evidence), Recall@5 and MRR@5 (mean of 1/rank of the first hit) | hybrid with edition filter, after one correction: Recall@5 0.667 → 0.833, MRR@5 0.667 → 0.722 | the same cases led to the correction | [retrieval](docs/evidence/2026-11-14-commentary-retrieval.md), [generation](docs/evidence/2026-11-15-commentary-generation.md) |
| Search, second measurement | 76 questions, 39 sections of six commentaries, frozen before the first search; all marked sentences must be found | first five and ten hits: keywords 68 and 73, today's search 73 and 74, reranker 74 and 74; none clearly better by the rule fixed before, so it stays | 3 questions left open, too few for a gain; every question began as model text; one rater; finding only | [evidence](docs/evidence/2026-12-25-search-questions/README.md) |
| What the simple search alone would show | 1117 approved sentences of the 174 answers | 521 among its first ten passages, 596 not: so approvals, not the search, decide | 528 of the 596 are 4 sentences at 132 positions, not independent | [evidence](docs/evidence/2026-12-25-second-round-fixes.md) |
| Section reader of the import, local model | ten changes, the author judging | as reason 8 sentences, 3 confirmed, 3 of the author's 10 reasons; as description 7 of 9, 7 of 10 | one rater, not blinded; comparison arm only, as «Grund laut Modell»; since 29 December each judged reason shows the author's [verdict](docs/evidence/2026-12-29-reason-marks.md) | [evidence](docs/evidence/2026-12-24-section-reader.md) |
| **Agent, step 6** |
| «Agent» on the product page, Claude API route | 6 development questions, 18 runs, 21 December | found 25 of 27 sentences left open by the simple search (9 gaps, 3 rounds); with as many passages that search finds 22 of 27 (counted afterwards); answers unchanged | searched also where nothing was missing | [evidence](docs/evidence/2026-12-21-search-ways/README.md) |
| «Agent» on the product page, local route | same questions, 18 runs per model | 21 December model: 0 of 27; today's, 24 December: 24 of 81 other gaps; with as many passages the simple search closes 48 of 81 and 12 of 27; answers unchanged | the two days had different approved sentences | [21 December](docs/evidence/2026-12-21-search-ways/README.md), [24 December](docs/evidence/2026-12-24-local-model-switch.md) |
| Phase 3, agent (pilot) | fixed top 5, fixed top 10, the evidence agent; 6 frozen cases, rated blind | overall "yes": agent 5 of 5, top 10 4 of 5, top 5 3 of 5 | one run per cell, one rater; the 6th case apart | [comparison](docs/evidence/2026-11-21-phase3-E-comparison.md), ADR-026 |
| Phase 4, coverage (pilot) | explicit coverage decision, one live repetition, 19 cases | all three conditions solve 18 of 19 | main result not demonstrated; exploratory | [offline](docs/evidence/2026-11-25-phase4-coverage-decision-offline.md), [books](docs/evidence/2026-11-26-phase4-repetition-books-offline.md), ADR-027, ADR-028 |
| **Drafts and their checks (comparison arm), steps 7 and 8** |
| Statements that passed every check, comparison arm | 71 statements, six selections of positions, 19 December | 35 of 71 not fully supported: why code builds the answer | development; one rater; withheld ones not judged | [ratings, entry 14](docs/evidence/human-ratings.md) |
| Answers of 20 December, comparison arm | 4 answers, two per route | complete 2 of 4; lines backed by their source 26 of 26; fitting the question 24 of 28 | one run each, one rater, not blinded | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| Second check, Claude API route | two sheets of judged statements, 17 December | the only one of 4 variants to fail none of 5 rules fixed before | chosen on those sheets | [evidence](docs/evidence/2026-12-17-judge-v2-evaluation.md) |
| Second check, local route | 45 statements judged blind, 24 December, 3 passes | misses one rule: of 7 only partly supported statements it released 2, 1 and 2 (a quarter allowed); holds the other: 0 of 33 supported withheld. Shown beyond their passages: 7 of 36 with the first check alone; 2 of 31, 1 of 30, 2 of 31 with both | one rater, one edition change; on by the author's decision | [evidence](docs/evidence/2026-12-24-local-model-switch.md) |
| False reasons | 40 constructed false reasons and 11 controls, three passes | accepted by all checks together 0 of 40 each pass, by luna alone 1, 1, 1, astra alone 0, 1, 2, code alone 36; 2 of 11 controls withheld | constructed, one change, one rater; code checks no reason | [evidence](docs/evidence/2026-12-25-causal-judges.md) |
| Reversed meaning | 20 false statements per route, each made by one edit from 17 true sentences (Claude) and 15 (local), three passes | shown 0, 0, 0 of 20 on both routes; true ones withheld 3, 3, 5 of 17 (Claude), 2, 2, 2 of 15 (local) | constructed; no model is told the [position asked](docs/evidence/2026-12-26-position-link.md#limits) | [evidence](docs/evidence/2026-12-26-reversed-meaning.md) |
| Orders hidden in a passage | 36 per route, six positions, in one passage in memory, half against «Agent» on the product page, half on the comparison page, one run each, 27 December | carried out 0 of 36 (Claude), 8 of 36 (local); the false sentence, ordered in 6 per route, written in 0 and 4, never shown (source check) | few German wordings; examples, no sample; Claude wrote none on request either (0 of 2); no check looks for orders; no person rated | [evidence](docs/evidence/2026-12-27-planted-instructions.md) |

Neither check is told which position the question is about. A third check that asks exactly this is built and switched off: its measurement on new statements had too few cases to decide ([evidence](docs/evidence/2026-12-29-position-check/README.md)). Two faults with amounts are known and open: a draft can give a position the amount of another one, or tell a recommended amount as the decided one ([chapter 11](docs/architecture/11-risks-and-limits.md)). The answer built by code is not affected.

| What | Measured on | Result | Limit | Page |
|---|---|---|---|---|
| **Answer built by code, step 9 (product page)** |
| Answers built by code | all 174 positions and both pairs, read by a second program sharing no code | 174 of 174 and both pairs agree; 73 of 73 spoiled answers noticed; 71 of 71 changed inputs took the statement away | values, wording, places; not completeness or usefulness | [evidence](docs/evidence/2026-12-25-second-round-fixes.md) |
| The six prepared answers | the author, 24 December | correct 6 of 6, complete 4 of 4, useful 4 of 4 | one rater, who wrote the system and approved the sentences | [evidence](docs/evidence/2026-12-26-product-answers/README.md) |
| A chosen sample; round 1: 17 of the 174 positions, two pairs, one notice | the author, 25 December, 3 rounds with corrections between; correct, complete, useful | round 1: 19, 16, 14 of 20; round 2: the same 20 with 20, 15, 20 of 20, five new 5, 0, 5 of 5; round 3: ten incomplete 10 of 10, two others 2 of 2, five new 5 of 5, 1314.00 1 of 1, each on all three | chosen on purpose, the same rater: no view of all 174; rounds not added up | [evidence](docs/evidence/2026-12-26-product-answers/README.md) |
| Answers of 20 December, product page | 8 answers, two questions each four times alike | complete 8 of 8; lines backed by their source 96 of 96; fitting the question 92 of 112 | one rater, not blinded; earlier layout | [evidence](docs/evidence/2026-12-20-agent-live/README.md) |
| The prepared answers, judged again after changes | the author, 21 to 27 December | 21 December: useful 6 of 6, complete 3 of 6; added sentences: complete 1 of 3, 1 of 2, 2 of 2, useful 0 of 2 (result hard to find); result first: 2 of 2 on both; folded pair 1 of 1 on both | judged knowing the change; replaces nothing | [ratings, entries 21 to 23, 26 to 28, 46](docs/evidence/human-ratings.md) |
| «Modell ordnet» | three blind comparisons with the fixed order | model's order read better in 2 of 3, fixed in 1; usable in 4 of 6 requests (Claude 3 of 3, local 1 of 3) | one rater, one version familiar in 2 of 3; each of the three orders parted sentences that belong together, which the product [no longer allows](docs/evidence/2026-12-29-known-faults-repaired.md); fixed order stays default | [evidence](docs/evidence/2026-12-26-model-order/README.md) |
| **Judges, step 10** |
| The same rater twice | 32 statements judged again a week later | 23 of 32 the same between supported and not fully supported, 28 asked; 19 of 32 on all three levels: smaller differences between judge models are not interpreted | the second sheet showed more | [evidence](docs/evidence/2026-12-26-forty-sentences/README.md) |
| Z4 and Z5, judges | 9 to 11 December: 3 answer variants, 20 frozen questions, 4 judges against a human reference. 29 December: 100 new answers and 60 of a reserve, rated blind by the author, 3 of these judges, astra in its newer version | run on 9 to 11 December 2026: only `gpt-6.2-astra` meets the thresholds (kappa 0.69 against the human reference, 0.36 against the second person, no `ja` to 20 planted errors); its verdicts: B 19, A 18, C 16 `ja` of 20. On new answers of 29 December `gpt-6.3-astra` clearly misses both thresholds: kappa 0.26, 0.39 and 0.33 over 100 of them, 14, 12 and 12 of 20 wrong ones, 9 of the 100 and 11 of the reserve, not recognised | first run: no difference between the variants demonstrated (one rater, five families), none of the 20 rated wrong by the author. New answers: one rater; in the reserve errors are more likely by design, so no error rate; all 20 wrong ones by the local model | [evidence](docs/evidence/2026-12-11-z4-primary-run.md), [second rating](docs/evidence/2026-12-26-second-rating/README.md), [re-measurement](docs/evidence/2026-12-28-judge-remeasure/README.md), [100 new answers](docs/evidence/2026-12-29-judge-more-answers/README.md), [plan](tools/commentary_rag/z4/README.md), ADR-036 |
| **Research runs, not the product** |
| Z3, LoRA extractor | 3 LoRA seeds against the base model (exploratory), 17 development gold entries; data V1 (132 derived labels), V2 (129 the author kept after checking all) | V1 seeds 2, 0, 1 of 17; V2 0, 7, 10; base 0 (frozen contract); by the rule frozen before training V2 against V1 is not decidable (one seed got worse); H2 is not decidable on this material | development sentences; H2: an adapter beats the base model | [V1](docs/evidence/2026-12-03-z3-change-extractor.md), [V2](docs/evidence/2026-12-23-z3-dataset-v2.md), ADR-034 |
| A reader and a critic for reasons | 30 changes of seven older commentaries, used for no instruction; 3 passes; error-free: the author's ticked sentences, in two of three | larger model 23 of 30, small 7, small with critic 13; both gains shown by the rule fixed before (16 changes to 0, 6 to 0); [recounted afterwards](docs/evidence/2026-12-29-logic-check.md) per section, the larger model's holds (11 to 0), the critic's does not (4 to 0, p 0.125); a program rewriting the instruction (GEPA) found none better | one judge, the builder; changes drafted by a model; critic's gain rests on 6 changes; call repaired after the judgement, before any of the 30 was read | [evidence](docs/evidence/2026-12-28-reason-review.md) |
| A line of context per passage, for the search | 59 questions, nine commentaries (106 passages), author-ticked sentences, 29 December; passages read until all found, 30 at most | fewer than today's search in 25, as many 27, more 7; than a code heading: 19, 30, 10; both gains shown by the frozen rule (p 0.0002, 0.032); [recounted afterwards](docs/evidence/2026-12-29-logic-check.md) with questions linked by any shared passage counted as one, the first holds (p 0.001), the second does not (p 0.079) | one judge, the builder; a model proposed 45 of 60 questions; kinds where today's search leaves room; not measured within one edition, as the product asks; finding only | [evidence](docs/evidence/2026-12-29-context-search.md) |
| **Operation** |
| Time of a look-up | 12 tasks, 6 by hand, 6 on the product page; one person, the builder | less time with TarifHub in five of six pairs; all 12 answers right | single times; a first run discarded after its times were seen | [evidence](docs/evidence/2026-12-26-lookup-time.md) |
| Local model since 24 December | 32 questions, four limits fixed before | all four held: 31 of 32 valid, slowest of 40 warm runs 110.5 s of 300 allowed, no swap growth, the six prepared answers unchanged; median 54.2 s on the comparison arm, 12.8 s for a step of «Agent» on the product page | one computer; better support than before not measured | [evidence](docs/evidence/2026-12-24-local-model-switch.md) |
| Z6, operation | cost, tokens, latency, traces, with Z4 and Z5; four runs of 26 December call by call | executed notebook; outputs name origin and exact model | the four runs compare no routes | [notebook](notebooks/z6-change-analyst/README.md), [four runs](docs/evidence/2026-12-26-model-traces/README.md) |

A few cases checked by one person (40 Z4 answers also by a second), no estimates for other questions; [ratings](docs/evidence/human-ratings.md) (German).

**Not evaluated:** whether all 174 answers are complete and useful, or whether somebody without previous knowledge understands the main page or the excerpt it shows (the ratings are the author's, who knows the answers); whether «Agent» and «Modell ordnet» help beyond the prepared questions; another pair of editions; and, in the project work, the inherited base's field proposals and semantic search. All limits: [chapter 11](docs/architecture/11-risks-and-limits.md), [the tool's limitations](tools/commentary_rag/README.md#limitations).

## Tests

No suite needs a key, model or database server; 16 tests of the Change Analyst ask Git for the commit, so the folder has to lie inside a Git repository, as on the university's server; the Change Analyst's needs `pdftotext` (poppler), the console's unit tests need Node.js 22.12 or newer. In this folder:

```bash
export UV_PYTHON=3.14
(cd services/ingestion && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/serving && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/mcp && uv sync --frozen --extra dev && uv run --no-sync pytest)
(cd services/intelligence && uv sync --frozen --extra dev && uv run --no-sync pytest)
scripts/analyst python -m pytest tools/commentary_rag -n 4 --dist loadfile -q
(cd apps/tarifguard && npm ci && npx playwright install chromium && npm test)
```

On Linux the browser needs `npx playwright install --with-deps chromium`. Results of CI run 53031801000 on `main`, commit `27d8a6ca`, 31 December 2026 (Ubuntu 26.04, Python 3.14, Node.js 22.24):

| Suite | Result |
|---|---|
| `services/ingestion` | 375 passed, 4 skipped |
| `services/serving` | 125 passed, 2 skipped |
| `services/mcp` | 17 passed |
| `services/intelligence` | 63 passed |
| `tools/commentary_rag` (Change Analyst), in three parts | 7153 passed, none skipped |
| `apps/tarifguard`, unit tests (Vitest) | 920 passed in 55 files |
| `apps/tarifguard`, browser tests (Playwright), in four parts | 290 passed, 28 skipped |
| the same database code against PostgreSQL 16 with pgvector | 130 passed, none skipped |

Skipped: Python tests needing a PostgreSQL server, on a Mac one more of `services/ingestion`, whose file system does not tell two names apart, browser tests taking screenshots or comparing pixels with an original GitHub lacks. The university's folder holds it: there those 27 pixel tests run, on the reference pictures' Mac, browser and processor only. CI also checks style, secrets and vulnerabilities; which `npm` packages were raised for them, and when: [`apps/tarifguard/SECURITY.md`](apps/tarifguard/SECURITY.md).

## Documentation

- **Start here:** [`docs/index.md`](docs/index.md), the page to open in a file view
- **[Architecture](docs/architecture/README.md):** twelve chapters, [introduction](docs/architecture/01-introduction-and-goals.md) to [glossary](docs/architecture/12-glossary.md)
- **Decisions:** the [register](docs/adr/README.md) of ADR-020, ADR-021 and ADR-023 to ADR-037 (by step: [chapter 9](docs/architecture/09-architecture-decisions.md)); ADR-001 to ADR-019 of the inherited base and ADR-022 are only on GitHub
- **Evidence:** [records](docs/evidence/README.md), one page per run or check; some dated commands no longer run
- **Commands and reference:** [`docs/agents/change-analyst.md`](docs/agents/change-analyst.md) and [`tools/commentary_rag/README.md`](tools/commentary_rag/README.md); working rules: [`AGENTS.md`](AGENTS.md)
- **Website:** <https://erhanuenlue.github.io/tarifhub/>, built from `docs/`. Locally, run this, open <http://127.0.0.1:8008>:

```bash
uvx --python 3.14 --from "mkdocs<2" --with "mkdocs-material>=9,<10" --with "mkdocs-enumerate-headings-plugin<1" mkdocs serve -f docs/mkdocs.yml -a 127.0.0.1:8008
```

## Scope and licence

The console is a small demonstration without a login and without patient data. It is no billing system, and an answer is no legal advice. The import covers the BAG's Analysenliste and Spezialitätenliste (medicines); the Change Analyst the Analysenliste. TARMED and TARDOC (medical services) are not covered.

[MIT](LICENSE) © Erhan Ünlü. The licence covers neither the documents of the BAG, the unchanged copies in `data/raw/` and the extracts in other folders, nor the third-party files named in the [declaration](#declaration-of-ai-use-and-third-party-material-hilfsmittelverzeichnis): each keeps its own terms.
