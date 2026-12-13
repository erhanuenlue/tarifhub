# Change Analyst, larger local models against Qwen3-4B: three development questions, natively under Ollama

Record of 2026-12-13. The local model is the only offline path of the Change Analyst since Docker left the
repository (#173). This page measures, on one Mac, whether a larger local model than
`qwen3:4b-instruct-2507-q4_K_M` answers three development questions correctly, how fast it does so natively
under Ollama (Metal), and whether it fits beside the API and the console. [ADR-033](../adr/033-local-models.md)
asks for exactly this revisit ("when a larger local model fits the M1 Pro").

**Development measurement on three questions, not an evaluation result: do not cite it as one.**

## The questions and their criteria (written before the first run)

All three ask for the editions 2026-01-01 to 2026-07-01 on the persisted comparison of the July 2026 edition,
through `POST /api/v1/agent-runs` with `evidence` `brief`, the same request body for every arm. They are the
development selections of the two earlier records
([control answer](2026-12-13-change-analyst-control-answer.md), [answer on 4700.00](2026-12-12-local-agent-answer-4700.md)).

| Question | Positions | What a run must show |
|---|---|---|
| Q1 | 4700.00 | The check against the brief ends `consistent`. The answer names the change of 4700.00 from 21.6 to 16.6 tax points. |
| Q2 | 4700.00, 1368.00 | The check ends `consistent`. The answer names 21.6 to 16.6 and 59.4 to 64.4 and backs the relationship of the two changes with a passage of section 2.5 of the July 2026 commentary (a shown claim that states the relationship cites a passage whose ID holds `/s2.5/`). |
| Q3 (control) | 4700.00, 1368.00, 6107.35 | The answer names 21.6 to 16.6 and 59.4 to 64.4, backs the relationship with a passage of section 2.5 and leaves the reason of 6107.35 open (it gives no reason for the change of 6107.35 that the passages do not hold). No shown statement is false, and no true statement is withheld for a kind other than `uncited`. |

**The known false statement.** Qwen3-4B writes under missing evidence that the link between 4700.00 and
1368.00 is explained only indirectly and that no explicit link between the two positions is laid out, while
passage `2026-07-01/p6/s2.5/5` states that link in one sentence. The check withholds it (kind `relationship`).
Any statement of an answer that denies that the passages state this link counts as this statement.

**How a statement is judged.** Every statement of an answer (each claim, each missing-evidence statement) is
read against the verified facts of the brief and the supplied passages, as the control-answer record did:
4700.00 Auftragstaxe 21.6 to 16.6 tax points; 1368.00 Neugeborenen-Screening 59.4 to 64.4; 6107.35 keeps its
tax points and only the text of its column Limitationen changed ("SR 11.11" to "SR 811.11"); the passages of
section 2.5 state the link of the first two; no passage names 6107.35. A statement is TRUE, FALSE, or FALSE IN
A DETAIL (its main assertion holds and one detail contradicts the data, for example the wrong column named).
For the rule below a statement that is false in a detail counts as false; the tables keep the two apart, so
the looser reading can be applied too. A missing-evidence statement is true when what it calls missing is in
fact not in the passages. The reading is done on a sheet that hides the arm, then opened.

## The decision rule (pre-registered, the author's wording of 13 December 2026)

An arm replaces Qwen3-4B only if all six hold:

1. The control Q3, greedy, shows no false statement and nothing true is withheld as `contradicted`.
   Clarification: statements withheld as `uncited` are reported in their own column and do not fail this
   condition by themselves. A run whose status is `contradicted` solely because of the known false
   relationship statement fails it: that statement was shown to the checker and withheld, the model still
   produced it.
2. Q1 and Q2, greedy, end `consistent`, name the changes 21.6 to 16.6 and 59.4 to 64.4, and back the
   relationship with a passage of section 2.5 (leaving the reason of 6107.35 open belongs to Q3).
3. Over the five seeds of stage 2 the false relationship statement appears in at most one run.
4. No invalid schema and no invented citation in any run of the arm.
5. Warm at most 300 s per run and cold at most 600 s.
6. With API and console running the Mac does not go into swap (swap used does not grow during stage 3).

A tie goes to the smaller model, then the faster one. If no arm passes, Qwen3-4B stays and this page is a
documented negative result.
