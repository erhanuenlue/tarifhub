# TarifHub evaluation preflight

A local Claude Code plugin for checking whether a proposed evaluation can support its intended decision. It contains one method. The existing lead can use the skill directly. The optional design reader uses that same skill when an independent opinion is requested.

The plugin lives in `.claude/skills/tarifhub-evals/` and is discovered from the TarifHub repository root without flags. Start there:

```sh
claude --agent lead-engineer --effort xhigh
```

Use `/tarifhub-evals:assess-design` followed by the study question, rubric and permitted design facts. Use `tarifhub-evals:design-reader` for an independent opinion instead. The reader has only the Read tool. If some files must be technically inaccessible, give it the approved extracts in a separate clean workspace. A tool allowlist alone does not restrict read paths.

Example request:

> Before we freeze this new study, assess whether the data we are allowed to use can support adoption. Each repetition must contain six qualifying actions in the experimental arm. Three eligible cases can each yield at most one action. We have two repetitions and rules are assessed per repetition. Show the calculation and which conclusions remain available.

## Sources and design choices

- Robsky, Lavitas and Wang, *Reliable Evaluations for LLMs and AI Agents*, §§3.1.3.1, 3.1.4.5, 3.1.6.4 and 3.3.5–3.3.8 (printed pp. 42–44, 55, 70–71 and 91–95). These sections distinguish objectives from constraints, discuss sensitivity and distinguish tasks, trials and ratings.
- Pietro Montaldo, *Building Claude Skills*, chapter 4 (PDF pp. 64–71). We used qualifying and near-miss requests and checkable outputs to test the skill.
- The upper-bound calculation, the requirement to show a feasible assignment, and the handling of the pre-freeze ranking embargo are adaptations to TarifHub. The historical case refers to `tools/commentary_rag/phase4/rubric-and-thresholds.md` and `docs/evidence/2026-11-25-phase4-coverage-decision-offline.md` in the product repository. Phase 4 is closed.

## Verification of 0.1.0

Version 0.1.0 was first checked with a temporary `--plugin-dir` load, in which Claude Code 2.1.332 discovered both components. A local simulated provider exercised actual subagent delegation: the child received the preloaded skill and only `Read`, with `Bash`, `Edit` and `Write` available to the parent. No external provider was contacted for this test. Two independent Codex readers applied the instructions to six requests covering shared budgets, mutually exclusive strata, a pre-freeze embargo, conditional baseline failure, a code-review near miss and the closed Phase 4 example. This checks the wiring and examples. Production quality or time savings have yet to be measured.

On 2026-11-30, from the repository root and without flags, `claude plugin list` (Claude Code 2.1.332) listed `tarifhub-evals@skills-dir` (version 0.1.0, project scope) as loaded.
