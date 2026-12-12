# Change Analyst, the three-position control: which withheld statements are false, and two true ones that stay now

Record of 2026-12-13, a follow-up of #167 (no issue of its own). On the standalone Docker installation the
control question on 4700.00, 1368.00 and 6107.35 (editions 2026-01-01 to 2026-07-01, local model
`qwen3:4b-instruct-2507-q4_K_M`) ended `answer (partial)` with the check against the brief saying
`contradicted` in both states measured on 2026-12-12: run 3 (`ca-20261212T183801Z-8c0177df`, with the fix of
#167) with one statement withheld, run 6 (`ca-20261212T185233Z-3aeac273`, without it) with three. The cause
was open: either the model states something false, or the check withholds something true.

**What this shows and what it does not.** It classifies every statement of the two recorded answers against
the brief's verified facts and the supplied passages, finds one false statement in each run that the check
withholds rightly and two true statements in run 6 that it withheld wrongly, and records the change that
lets those two stay. It does not make the control end `consistent`: the false statement is the model's and
stays withheld. It measures no rate (two recorded answers, one model, one machine).

## The data the statements are judged against

- **The two run records**, read only from the installation's volume, never changed:
  `docker run --rm -v tarifhub-fresh_analyst-data:/data:ro --entrypoint sh tarifhub-analyst:fresh -c 'cat /data/runs/<run id>.json'`.
  A record holds the answer, its verification, the five supplied passages and the facts text the model was
  given. Both runs got the same facts and the same passages.
- **The position items** are not in a run record. The committed console fixture
  `apps/tarifguard/tests/fixtures/analyst-comparison.json` (`positions[code].item` and `.excerpts`) is a
  faithful stand-in: `product_evidence.facts` over its three items gives each record's facts text character
  for character, and `product_evidence.verify` over them gives each record's verification exactly (status,
  every withheld statement with kind and reason, every per-position check), for both runs.
- **The verified facts** (the record's facts text and the items): 4700.00 Auftragstaxe 21.6 to 16.6 tax
  points (amendment p. 25); 1368.00 Neugeborenen-Screening 59.4 to 64.4 (p. 11); 6107.35 keeps its tax points
  (1620 in the January list, the July list and the amendment) and only the text of its column Limitationen
  changed, "SR 11.11" to "SR 811.11" (p. 28).
- **The supplied passages** (`product_evidence.names` over each): `2026-07-01/p6/s2.5/3`, `/5` and `/2` name
  4700.00 and 1368.00 together, `/4` names 4700.00, and `2026-07-01/p8/s4.1/1` names none of the three. No
  passage names 6107.35 and none links it to the other two. Passage `p6/s2.5/5` states the link of the other
  two in one sentence: "... indem der Tarif für die Position 1368.00 von 59.4 TP auf 64.4 TP erhöht wird, da
  die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert wird."

## Classification

One sentence of each statement is quoted. "Shown" means the check withheld nothing. A statement is judged
against the data above; where only a detail is false, the row says which.

**Run 3, `ca-20261212T183801Z-8c0177df` (with the fix of #167): 8 statements, 1 withheld.**

| Where | Statement | Check | Against the data |
|---|---|---|---|
| claims 0 | "Bei der Position 1368.00 [...] wurde der Tarif von 59.4 TP auf 64.4 TP erhöht, während die Auftragstaxe von 21.6 TP auf 16.6 TP reduziert wurde." | shown | TRUE (both steps, the link of `p6/s2.5/5`). Its second sentence gives that passage's reason and adds a cost clause that reads `p6/s2.5/2` loosely. |
| claims 1 | "Die Position 4700.00 «Auftragstaxe» wurde von 21.6 TP auf 16.6 TP reduziert, was eine Reduktion um 5 TP darstellt." | shown | TRUE |
| claims 2 | "Allerdings wurde die Bezeichnung im Abschnitt 4.1 des Dokuments geändert: der Verweis auf das Medizinalberufegesetz (MedBG) wurde von SR 11.11 auf SR 811.11 korrigiert." | shown | TRUE in the correction, FALSE in one detail: the changed column is Limitationen, not the designation. The check does not read which column a statement names. |
| missing 0 | "Der dokumentierte Zusammenhang zwischen den Änderungen bei Positionen 4700.00 und 1368.00 wird nur indirekt durch die Begründung in der Passage 2026-07-01/p6/s2.5/5 erklärt, aber keine explizite Verknüpfung zwischen den beiden Positionen wird direkt dargelegt." | withheld, `relationship`: "Passage 2026-07-01/p6/s2.5/3 nennt 4700.00 und 1368.00 zusammen." | **FALSE.** The passage it names links the two positions explicitly (the sentence quoted above), and claim 0 of the same answer states that link. **Model defect, rightly withheld.** |
| missing 1 | "Es fehlt eine direkte Aussage über die Gültigkeit der Änderungen für die Position 6107.35 hinsichtlich der tatsächlichen Auswirkungen auf die Kosten oder den Aufwand." | shown | TRUE (no passage speaks of cost or effort) |
| missing 2 | "Es gibt keine Belege für die Aussage, dass die Änderung in der Position 6107.35 in Bezug auf die Limitationen eine neue Regelung für den Einsatz im medizinischen Kontext bedeutet." | shown | TRUE (section 4.1 calls it an editorial correction) |
| missing 3 | "Die Begründung für die Erhöhung der Position 1368.00 wird auf die Kosten des Laboratoriums zurückgeführt, aber es fehlt eine explizite Quelle für die Gesamtkosten oder die Berechnung der 64.4 TP." | shown | TRUE as an open point (no passage gives the total costs or a cost calculation); its first half reads `p6/s2.5/2` loosely. |
| missing 4 | "Es fehlt eine Aussage über die Gültigkeit der Änderungen für die Position 6107.35 hinsichtlich der Anwendung in der Praxis oder der Auswirkungen auf die medizinische Versorgung." | shown | TRUE |

**Run 6, `ca-20261212T185233Z-3aeac273` (without the fix of #167): 8 statements, 3 withheld.**

| Where | Statement | Check | Against the data |
|---|---|---|---|
| claims 0 | "Dies erfolgte aufgrund der Argumentation, dass die Reduktion der Auftragstaxe im spezifischen Falle des Neugeborenen-Screenings nicht zutreffen würde, da das Labor kostendeckend arbeitet und die flächendeckende Durchführung des Screenings gefährdet wäre." | shown | Its first sentence (both steps) is TRUE. This one is FALSE in a detail: `p6/s2.5/2` says the tariff of the time was not cost-covering. Not a kind the check reads. |
| claims 1 | "Diese Änderung erfolgte im Rahmen einer Reduktion der Auftragstaxe um 5 TP, wie in der Medienmitteilung vom 27. Oktober 2025 erwähnt, und wurde im Kontext der Kostendämpfung im Gesundheitswesen verankert." | shown | Its first sentence (the step) is TRUE. This one is FALSE in a detail: the media release carries the round table's CHF 10.- (`p6/s2.5/3`), the 5 TP are the EDI's decision (`p6/s2.5/4`). Not a kind the check reads. |
| claims 2 | "Die Position 6107.35 [...] hat keine Änderung im Tarif, jedoch wurde in der Spalte Limitationen der Verweis auf das Medizinalberufegesetz (MedBG) von SR 11.11 auf SR 811.11 korrigiert." | shown | TRUE |
| missing 0 | "Der dokumentierte Zusammenhang zwischen den Änderungen bei Position 4700.00 und 1368.00 wird nur indirekt durch die Begründung in der Passage 2026-07-01/p6/s2.5/5 erwähnt, aber keine explizite Verknüpfung zwischen den beiden Positionen wird dargestellt." | withheld, `relationship` (the same reason as in run 3) | **FALSE**, as in run 3. **Model defect, rightly withheld.** |
| missing 1 | "Es fehlt eine direkte Erklärung für den dokumentierten Zusammenhang zwischen den Änderungen bei Position 1368.00 und 6107.35, da die Position 6107.35 keine Änderung im Tarif hat und die Änderung in der Limitation nur eine Redaktionssache ist." | withheld, `change`: the reason lists the changes of 1368.00 and 6107.35 | **TRUE.** No passage links 1368.00 and 6107.35, the tariff of 6107.35 did not change, and section 4.1 files its text change under editorial changes. **Check defect.** |
| missing 2 | "Die Gültigkeit der Änderungen für die Position 6107.35 wird nicht explizit bestätigt, da keine Positionsspezifische Begründung für die Änderung der Limitationen angegeben ist." | shown | TRUE (the brief leaves the reason and the date of 6107.35 to check: section 4.1 does not name the position) |
| missing 3 | "Es fehlt eine Bestätigung, ob die Änderung der Auftragstaxe (4700.00) und die Erhöhung von 1368.00 tatsächlich auf eine gemeinsame Begründung zurückgeführt wird, wie in der verifizierten Angabe des Briefs behauptet." | shown | FALSE in its premise: the brief's facts state the two steps and no common reason. An open question ("ob"), which the check does not read as a denial. |
| missing 4 | "Es fehlt eine Belegung für die Aussage, dass die Änderung in der Limitation von 6107.35 eine Änderung des Tarifs darstellt, da die verifizierten Angaben besagen, dass der Tarif unverändert bleibt." | withheld, `position_status`: the reason names the text change of 6107.35 | **TRUE.** The tax points of 6107.35 are the same in both editions. **Check defect.** |

**The recorded Claude answers of 2 December 2026** (`notebooks/z6-change-analyst/daten/native-runs/`, nine
runs of `claude-opus-5-5`, seven with an answer, 171 statements; replayed through today's check over the
fixture items of the positions each question names, no new call).

- At the time three of the nine ended `contradicted` with six statements withheld (`e7739eec` missing 0 and
  5, `e8c8d6cb` claims 3 and 12 and missing 3, `0afa5498` missing 3; kinds `mention`, `validity`,
  `relationship`). Each was a true statement, the check was corrected on 2 and 3 December, and the tests
  that name these runs pin all six as true. Today's check withholds none of the six for those kinds
  (claims 3 of `e8c8d6cb` only as `uncited`, see below).
- Today's check withholds nine statements in four of the seven answers, every one as `uncited` ("Die Aussage
  zitiert keine Passage; sie ist nicht belegt."): `1d997522` claims 2; `e8c8d6cb` claims 0, 1, 2 and 3;
  `0afa5498` claims 2 and 3; `f9db4e4d` claims 2 and 3. Each restates the brief's verified facts and says
  so, for example "Änderung 4700.00 (Auftragstaxe): Die Taxpunkte sinken von 21.6 auf 16.6
  (Änderungsdokument S. 25)." and "Fundstellen im Änderungsdokument laut verifiziertem Brief (nicht aus den
  Kommentarpassagen): 4700.00 auf S. 25, 1368.00 auf S. 11 und 6107.35 auf S. 28." All nine are TRUE against
  the facts their run was given. They are neither a model defect nor a defect of the check's reading: #135
  decided that a claim without a citation is withheld, and the facts text tells the model that the verified
  facts "sind keine Passagen und werden nicht zitiert". The two rules meet in these nine statements.
- The other three answers (`d7cc5518`, `a44ded43`, `e7739eec`) end `consistent`.

## Cause of the two wrong withholdings

Both statements say something true about the tariff of 6107.35 in a subordinate clause, in a sentence whose
other clauses name another position or the changed column.

| Statement | Where the wrong reading starts |
|---|---|
| run 6, missing 1 (`change`) | `_denied` read "keine Änderung im Tarif" for every position the sentence names (1368.00 stands in the main clause), and as a denial of every change, because the conjunct after it names the Limitation. |
| run 6, missing 4 (`position_status`) | `_status_check` read "der Tarif unverändert bleibt" as "the position is unchanged", because an earlier clause of the sentence names the Limitation. |

## Change

`tools/commentary_rag/product_evidence.py`. A subordinate clause after a comma ("da", "weil", "dass") and a
conjunct after "und" whose subject is a change itself ("... und die Änderung in der Limitation nur eine
Redaktionssache ist", without a negation) are read as statements of their own, for two questions only:

- **Which positions a denied change concerns.** Where the statement that carries the denial names a position
  that the sentence also names outside it, the denial concerns that position. A position named only inside
  the denial may be a comparison ("... bei 4700.00 nichts, da wie bei 6107.35 keine Änderung ...") and
  narrows nothing.
- **Whether a denial or an "unverändert" is about the tariff alone.** It is when its own statement speaks of
  the tariff and of no text, and every other statement of the sentence that speaks of a text states that
  text's change, without a negation. A text said to stay ("..., da die Limitation dieselbe ist") is not set
  apart.

Where no statement carries the whole denial by itself (for example "Es gibt keine Belege dafür, dass sich
... geändert hat"), the old reading applies. No kind, cue word or window changed, the stated coverage of the
check (README step 5, the console headline) is the same, and by construction the change can only drop a
withholding, never add one.

## Tests

`tools/commentary_rag/test_answer_check.py`, at the seam `product_evidence.verify`:

- the two true statements of run 6, verbatim, are shown, and so is the same shape in three other wordings;
- the false statement of runs 3 and 6, verbatim, stays withheld as `relationship`;
- 18 false statements of the kinds the change touches stay withheld with their kind: the plain forms (a
  denied link of 4700.00 and 1368.00, a changed position called unchanged, a kept position called struck, a
  wrong single value, a denied change), "unverändert" in a clause of its own said of a tariff that changed
  or of the text, another clause saying that the text stays or denying its change, a denied change that
  covers the text too, and a denied tariff change of a position whose tariff changed.

Red, the committed test file (`1b26d45`) on the check of `main` (`554be9c`):

```text
FAILED test_answer_check.py::test_an_unchanged_tariff_said_in_its_own_subordinate_clause_stays
FAILED test_answer_check.py::test_a_denied_tariff_change_in_its_own_subordinate_clause_stays
FAILED test_answer_check.py::test_a_tariff_statement_beside_a_stated_text_change_stays
3 failed, 146 passed
```

Green, with the change (`1bc0f80`): `pytest tools/commentary_rag -q -rs`, counts read from the junit file:
2267 tests, 0 failures, 0 errors, 0 skipped (2245 before, plus 22 new). `ruff check` on the two touched
paths: clean.

## Old check against new check

The check of `main` (`554be9c`) and the changed one, run over the same inputs.

| Inputs | Withheld before | Withheld after | Dropped | Added |
|---|---|---|---|---|
| every `verify` call of the suite (232 calls, logged by a pytest plugin) | 216 | 211 | 5 | 0 |
| the two control runs | 4 | 2 | 2 | 0 |
| the 21 recorded answers of #144 (214 statements), the method of #144: the three test-fixture positions, no earlier edition | 21 | 21 | 0 | 0 |
| the same 21, over the console fixture's items of the positions each question names | 15 | 15 | 0 | 0 |
| every recorded answer of the repository (31 answers, 309 statements) | 31 | 31 | 0 | 0 |

- The five dropped in the suite are the five true statements of the new tests (the two of run 6 and the
  three other wordings). The two dropped in the control runs are missing 1 and missing 4 of run 6. No other
  result differs: every other call returns the same status, the same withheld statements with the same
  reasons and the same per-position checks.
- Run 3's answer is checked exactly as before: one statement withheld, the false one.

## Live proof

Not run at the time of this commit: the live runs need the machine alone. They are added here when done.

## Findings

- **The control still ends with one statement withheld, and rightly.** In both recorded answers the local
  model writes under missing evidence that the passages lay out no explicit link between 4700.00 and
  1368.00, while it cites the passage that states the link and states it in its own first claim. The check
  cannot make that statement true. What can change it is outside this check: the wording of the facts text
  (`product_evidence.facts`, a product decision), the prompt or schema (shared with the frozen evaluation),
  another model, or accepting it as what the demo shows (a false statement withheld with its reason).
- **The headline says the right thing for this control.** The API's status is `contradicted` as soon as any
  statement is withheld, whatever the kind. The console headline words the kinds apart; for this control it
  reads that one statement is withheld because the verified evidence contradicts it, which is the case. For
  the recorded Claude answers the status would also read `contradicted`, while the headline says that the
  statements cite no passage.
- **False details pass where the check has no kind for them**: the column named "Bezeichnung" (run 3,
  claims 2), the cost-covering laboratory and the content of the media release (run 6, claims 0 and 1), a
  false premise in an open question (run 6, missing 3). The console headline says that other content is not
  checked.

## Limits

- Two recorded answers of one model (Qwen3-4B, q4_K_M) on one machine; no rate.
- The position items are the committed fixture's, shown equal to the records' in everything `facts` and
  `verify` read; the persisted comparison itself was not read (no stack ran).
- True statements of the same family that are still withheld, because no run showed them and each would
  need a narrowing of its own: the facts line restated with a comma ("6107.35: Taxpunkte unverändert, Text
  der Limitationen geändert."), and a text change worded without a change word of the check ("..., weil nur
  die Limitation korrigiert wurde").
- False statements that passed before and pass now, unchanged by this ticket: a denial that reads as the
  tariff's because a tariff word stands anywhere in its clause ("Zum Tarif gibt es eine Angabe, dass die
  Position 6107.35 unverändert bleibt."), "weder ... noch", a text said to stay without a cue word ("Die
  Limitation von 6107.35 bleibt gleich.").
- The Claude route was not run (no paid call); its nine answers are the recorded ones of 2 December 2026.
