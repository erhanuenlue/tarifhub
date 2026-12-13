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
lets those two stay: one closed statement form each, not a general rule. It does not make the control end
`consistent`: the false statement is the model's and stays withheld. Three live runs on the installation
built from this branch (Live proof) repeat the recorded answers of today's `main` exactly: 4700.00 ends
consistent, and the control ends `answer (partial)` with that one false statement withheld and nothing
else. No live answer held a statement of the two forms: those are shown by the tests and by the replay of
run 6's record. It measures no rate (two recorded answers and three live runs, one model, one machine).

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
| run 6, missing 1 (`change`) | `_denied` reads "keine Änderung im Tarif" for every position the sentence names (1368.00 stands in the main clause), and as a denial of every change, because the conjunct after it names the Limitation. |
| run 6, missing 4 (`position_status`) | `_status_check` reads "der Tarif unverändert bleibt" as "the position is unchanged", because an earlier clause of the sentence names the Limitation. |

## Change

`tools/commentary_rag/product_evidence.py`, additions only: the rules of `main` are untouched. Each of the
two statements gets a closed form. A statement is shown only when the whole statement is the words of a
form, nothing before or after, and the brief confirms everything the form says. Words in brackets may be
left out, a bar separates the words a place may take, and A, B and Z are position numbers.

| Form | The whole statement | What must hold against the brief and the supplied passages |
|---|---|---|
| `LINK_OPEN_TARIFF_KEPT` | "Es fehlt eine [direkte] Erklärung für den [dokumentierten] Zusammenhang zwischen den Änderungen bei [den] Position[en] A und B, da\|weil [die] Position Z keine Änderung im Tarif hat [und die Änderung in der Limitation nur\|lediglich eine Redaktionssache ist]." | Z is A or B. The brief shows a change of A and of B. No supplied passage names A and B together (the relationship rule of the check). The brief keeps Z and shows no tax-point step of it. With the last clause: the Limitationen text of Z changed, and a supplied passage that carries this change by content calls it editorial ("redaktion...", not negated). |
| `TEXT_CHANGE_NOT_TARIFF` | "Es fehlt eine Belegung\|ein Beleg für die Aussage, dass die Änderung in der Limitation von [Position] Z eine Änderung des Tarifs darstellt, da\|weil die verifizierten Angaben besagen, dass der Tarif unverändert bleibt." | "unverändert" is stated for Z alone. The Limitationen text of Z changed. The brief keeps Z and shows no tax-point step of it. |

Any other wording, one word more or a second sentence keeps the reading of `main`. No kind, cue word or
window changed, the stated coverage of the check (README step 5, the console headline) is the same, and the
change can only drop a withholding, never add one.

## Why closed forms: the review of the first version

The first version of this change was a rule: a subordinate clause after a comma ("da", "weil", "dass") and a
conjunct that states a change were read as statements of their own, so that a denial concerned the position
its own clause names and counted as the tariff's when its own clause spoke of the tariff alone. The one
review of this ticket (Codex CLI 0.177.1, `gpt-6.3-astra`, reasoning effort `ultra`, read-only, on the diff
of `main` `53c6507` to the first version) reproduced six false statements that the check of `main`
withholds and the first version showed. All six were reproduced here before anything was changed.

| False statement the first version showed | What the rule misread |
|---|---|
| "Beim Vergleich mit 6107.35 zeigt sich für 4700.00, dass der Tarif wie bei 6107.35 nicht geändert wurde." | 6107.35 is only compared with; the denial is about 4700.00, whose tariff fell. |
| "Der Tarif von 6107.35 wurde nicht geändert; wie bei 6107.35 gilt auch für 4700.00, dass der Tarif nicht geändert wurde." | Two denials were read as one about 6107.35. |
| "Bei 6107.35 wurde der Tarif nicht geändert und es ist nicht belegt, dass die Limitation angepasst wurde." | A second negation reaches into the next clause and denies the text change. |
| "Im Brief zu 6107.35 fehlen die Änderung der Taxpunkte und die Änderung der Limitation." | One verb ("fehlen") denies both changes; the second was read as stated. |
| "Für die Limitation von 6107.35 zeigt das Änderungsdokument, dass sie wie der Tarif unverändert bleibt." | "sie" is the Limitation; "Änderungsdokument" counted as a stated change. |
| "Der Tarif von 6107.35 bleibt unverändert, da die Änderung der Limitation ausblieb." | A change said not to have happened counted as a stated change. |

A rule over words cannot tell which clause a negation, a pronoun or a comparison reaches into, and each
patch of the rule leaves the next wording open ("... da auch die Position 6107.35 keine Änderung im Tarif
hat", "Dasselbe gilt für 4700.00." as a next sentence). So the rule was taken back in full, and the two
statements are read by their whole wording instead. What a closed form shows is true whenever its conditions
hold, because every word of the statement belongs to the form and each thing the form says is checked.

The recheck of this correction (one run, the same model and effort, on the diff of
`tools/commentary_rag/product_evidence.py` against `main` `0f514d5`: 95 lines added, none removed) reported
no finding. The review contract allows no further round.

## Tests

`tools/commentary_rag/test_answer_check.py`, at the seam `product_evidence.verify`, with the passages the
control supplied (the commentary on 4700.00 and 1368.00, and section 4.1):

- the two true statements of run 6, verbatim, are shown, and so are three statements in the other words
  their forms leave open;
- the false statement of runs 3 and 6, verbatim, stays withheld as `relationship`;
- 32 false statements stay withheld, each with its kind: the plain forms (a denied link of 4700.00 and
  1368.00, a changed position called unchanged, a kept position called struck, a wrong single value, a
  denied change), "unverändert" said of a tariff that changed or of the text, another clause saying that the
  text stays or denying its change, a denied change that covers the text too, a denied tariff change of a
  position whose tariff changed, the six statements of the review, the words of a form with one fact of the
  brief against them, a form with one word more ("wie 1368.00", "auch"), and a form followed by a sentence
  that carries its denial on;
- the verbatim statement of run 6 stays withheld against other passages: one that names 1368.00 and 6107.35
  together, and one that carries the change without calling it editorial.

Red, the committed test file on the check of `main` (`0f514d5`):

```text
FAILED test_an_unchanged_tariff_said_in_its_own_subordinate_clause_stays
FAILED test_a_denied_tariff_change_in_its_own_subordinate_clause_stays
FAILED test_the_two_statements_stay_in_the_other_words_of_their_forms
3 failed, 161 passed
```

Red, the same test file on the first version of this change (the reviewed one): 11 failed, 153 passed. The
eleven are the six statements of the review, the two forms with "auch", the two forms followed by another
sentence, and the test against other passages.

Green, with the change: `pytest tools/commentary_rag -q -rs`, counts read from the junit file: 2282 tests,
0 failures, 0 errors, 0 skipped (2245 on `main`, plus 37 new). `ruff check` on the two touched paths: clean.

## Old check against new check

The check of `main` and the changed one, run over the same inputs.

| Inputs | Withheld before | Withheld after | Dropped | Added |
|---|---|---|---|---|
| every `verify` call of the suite (248 calls, logged by a pytest plugin) | 232 | 227 | 5 | 0 |
| the two control runs | 4 | 2 | 2 | 0 |
| the 21 recorded answers of #144 (214 statements), the method of #144: the three test-fixture positions, no earlier edition | 21 | 21 | 0 | 0 |
| the same 21, over the console fixture's items of the positions each question names | 15 | 15 | 0 | 0 |
| every recorded answer of the repository (31 answers, 309 statements) | 31 | 31 | 0 | 0 |

- The five dropped in the suite are the five true statements of the new tests (the two of run 6 and the
  three in the other words of their forms). The two dropped in the control runs are missing 1 and missing 4
  of run 6. No other result differs: every other call returns the same status, the same withheld statements
  with the same reasons and the same per-position checks.
- Run 3's answer is checked exactly as before: one statement withheld, the false one.
- One-step changes of the two statements: every single word left out, each of 39 words or word groups put
  in at every place and at the end, neighbours swapped, every position number replaced by each of four, a
  sentence put before or after. That gives 2891 statements, each checked as missing evidence and as a claim
  with citations. The changed check shows ten of them that the check of `main` withholds: each is a wording
  of a form whose conditions hold (an optional word left out, "weil", the pair 4700.00 and 6107.35, the two
  numbers in the other order), and each is true. Nothing else differs.

## Live proof

Three live runs on 2026-12-13 between 11:19 and 11:44 UTC on the standalone installation `tarifhub-fresh`
(Docker Desktop on Apple silicon, CPU only, ten CPUs for the Docker VM, `num_ctx` 8192, hint `schema`),
built from this branch at `7027a81` and started on the installation's existing volumes (the July comparison
imported on 2026-12-12, no new import):

```bash
ANALYST_IMAGE_TAG=control ANALYST_OFFLINE=1 ANALYST_CONSOLE_PORT=3310 ANALYST_PHOENIX_PORT=6016 \
  docker compose -p tarifhub-fresh -f deploy/docker-compose.analyst.yml up --build -d
```

**The images.** `ANALYST_IMAGE_TAG` did what the compose file documents: the three built services
(`analyst-provision`, `analyst-api`, `analyst-console`) ran on `:control`, none pointed at another tag, and
the tags of earlier work kept their ids.

| Image | Before the build | After the runs |
|---|---|---|
| `tarifhub-analyst:control` | (none) | `e282625e0006` |
| `tarifhub-console:control` | (none) | `24478ba9b2c5` |
| `tarifhub-analyst:local`, `tarifhub-console:local` | `1fde070b8421`, `617cb1f1ea52` | the same |
| `tarifhub-analyst:fresh`, `tarifhub-console:fresh` | `4276fe03884b`, `2915382f4077` | the same |
| `tarifhub-analyst:agent`, `tarifhub-console:agent` | `957deb73d86b`, `0d854c0e35c7` | the same |

The check inside the API container is this branch's: the SHA-256 of
`/app/tools/commentary_rag/product_evidence.py` in the container is `77a9800cdcf9...`, the same as the
branch's file; the file of `main` (`0f514d5`) gives `7cd86d10f742...`.

**How a run was asked.** Through the console's own proxy, as the page sends it and as #167 did:
`POST /api/analyst/agent-runs` on `127.0.0.1:3310` with the positions, `from` 2026-01-01, `to` 2026-07-01
and the key of the persisted comparison (`ba88b315d10f...`, created 2026-12-12, current). One request per
run, no retry.

**The machine.** Before the build (11:17:59 UTC): load averages 1.93, 2.51, 2.45, no container running, no
test, build, Playwright or model process of any session. One other Claude Code session was open the whole
time; by the author's word it only reads files and runs no test, build or container, so it was not waited
for. Six agent processes of an older session were open and near idle (each under 5 % of one core whenever
sampled). A host-native Ollama (0.40.10) listens on `127.0.0.1:11434` with no model loaded: it is not the
one the stack uses, the API talks to its own `ollama` service on the internal Docker network, which is not
published on the host. During a run the Docker VM took 880 to 960 % CPU (the model on ten cores) and the
load average rose above 60, more than ten busy cores explain. No process of another session was among the
busy ones: after L1 macOS's own services (Spotlight, a contacts sync) were busy for about two minutes, and
L2 started when they had settled.

**The runs**, one line each. Every run made one generation call of the loop and no search (model 0 of 2,
service follow-ups 0).

| Run | Positions | Outcome | Seconds | Calls | Model searches | Service follow-ups | Check against the brief |
|---|---|---|---|---|---|---|---|
| L1 `ca-20261213T111930Z-48c6e25c` | 4700.00 (the first request after the start, model cold) | `answer (partial)` | 369.5 | 1 | 0 | 0 | `consistent`: nothing withheld |
| L2 `ca-20261213T112753Z-d23ad84a` | 4700.00, 1368.00, 6107.35 | `answer (partial)` | 438.9 | 1 | 0 | 0 | `contradicted`: 1 statement withheld |
| L3 `ca-20261213T113545Z-65cf8da1` | 4700.00, 1368.00, 6107.35 | `answer (partial)` | 462.6 | 1 | 0 | 0 | `contradicted`: 1 statement withheld |

**The withheld statement**, the same in L2 and L3 (missing evidence 0):

- kind `relationship`, reason "Passage 2026-07-01/p6/s2.5/3 nennt 4700.00 und 1368.00 zusammen.";
- text: "Der dokumentierte Zusammenhang zwischen den Änderungen bei Positionen 4700.00 und 1368.00 wird nur
  indirekt durch die Begründung in der Passage 2026-07-01/p6/s2.5/5 erklärt, aber keine explizite
  Verknüpfung zwischen den beiden Positionen wird direkt dargelegt."

It is the false statement of run 3, word for word. The other seven statements of each control answer are
shown.

**Against the recorded runs.** Sampling is deterministic (temperature 0, seed 0), and the live runs repeat
the records exactly. The request of L1 has the SHA-256 of run 5 of #167
(`ca-20261212T184635Z-113073d1`, `6795c12d03f2...`), the requests of L2 and L3 that of run 3
(`397fa396e60d...`). In each case the answer and the verification in the run record equal the earlier
record's field for field: eight statements with their citations, the same facts text, the same five
passages, 3318 input and 677 output tokens for L1, 3505 and 775 for L2 and L3. L2 and L3 equal each other.
So the classification of run 3 above is the classification of the live control: one statement withheld,
and it is false; nothing true is withheld.

**What the live runs do not show.** No live answer held one of the two statements the closed forms read.
Those come from run 6, whose request had the same SHA-256 as run 3's but whose answer the adapter without
the fix of #167 read differently. On today's code a live answer therefore did not exercise the forms: they
are shown by the tests and by the replay of run 6's record (Old check against new check).

**Where the seconds went** (the model server's log; a run is one count of the prompt and one generation):

| Run | Count (prompt evaluation) | Generation |
|---|---|---|
| run 5 of #167 (2026-12-12, cold) | 3318 tokens in 146.8 s (22.6 per second) | 674 tokens in 152.8 s (4.40 per second) |
| L1 (cold) | 3318 tokens in 164.0 s (20.2 per second) | 674 tokens in 186.9 s (3.60 per second) |
| L2 | 2638 tokens in 132.8 s (19.9 per second; the start of the prompt was still held from L1) | 775 tokens in 303.9 s (2.55 per second) |
| L3 | 2.6 s (the same prompt was still held) | 775 tokens in 457.9 s (1.69 per second) |

The same tokens were generated as on 2026-12-12 (run 3: 775 tokens in 165.7 s, the #167 page), so the work
was the same, but the generation was 1.2, 1.8 and 2.8 times slower and slower from run to run, while the
count kept its speed. The cause is not established: macOS recorded no thermal or performance warning, the
Mac was on AC power, its swap was nearly full (13.5 of 14.3 GB used after L1), the load average stood far
above the VM's ten cores, and another session was open. Both control runs ended inside the 600 s deadline
of a question (161 s and 137 s to spare). The
control as the first question after a start was not run on this image: a full count of its 3505 tokens
takes about 175 s at 20 tokens per second, and with L3's generation that sum would pass the deadline;
whether it does was not measured.

**Afterwards.** The containers were stopped (`docker compose -p tarifhub-fresh ... stop`), nothing was
removed. The stack itself wrote one line to `provision.runs.jsonl` and three run records into the data
volume (12 run records now); nothing in a volume was changed by hand.

## Findings

- **The control still ends with one statement withheld, and rightly.** In both recorded answers and in
  both live control runs the local model writes under missing evidence that the passages lay out no
  explicit link between 4700.00 and 1368.00, while it cites the passage that states the link and states it
  in its own first claim. The check cannot make that statement true. What can change it is outside this
  check: the wording of the facts text (`product_evidence.facts`, a product decision), the prompt or schema
  (shared with the frozen evaluation), another model, or accepting it as what the demo shows (a false
  statement withheld with its reason). The author's decision of 2026-12-13: it is a known limit of the
  local model and is recorded as one (Limits); this ticket changes none of the three.
- **The two wrongly withheld statements come from the arm without the fix of #167.** The recorded answer of
  today's `main` (run 3) holds neither of them, so the two forms change nothing in it. Whether a live answer
  words a true tariff statement in a clause of its own again was for the live runs to show: the three of
  2026-12-13 held none (Live proof), because the same request gives the same answer.
- **A word rule for such clauses is not safe.** The review and the tests above show that a rule which reads
  the tariff's clause apart also lets false statements pass. True statements in other words therefore stay
  withheld (Limits). Reading them would need the grammar of the sentence, not its words, or an answer whose
  statements name their position and column as fields (the answer schema is shared with the frozen
  evaluation and was not touched).
- **The headline says the right thing for this control.** The API's status is `contradicted` as soon as any
  statement is withheld, whatever the kind. The console headline words the kinds apart; for this control it
  reads that one statement is withheld because the verified evidence contradicts it, which is the case. For
  the recorded Claude answers the status would also read `contradicted`, while the headline says that the
  statements cite no passage. The live control confirms it: its one withheld statement has the kind
  `relationship`, which the verified evidence contradicts, so the word `contradicted` does not mislead for
  this control. It would for an answer whose withheld statements are all `uncited` or of a kind the brief
  cannot check.
- **The live generation was slower than the day before, for the same answer.** The three live runs
  generated the tokens of the recorded runs at 3.60, 2.55 and 1.69 tokens per second (4.40 to 4.68 on
  2026-12-12), slower from run to run, with the cause not established (Live proof). The control took 438.9
  and 462.6 s of the 600 s a question may take.
- **False details pass where the check has no kind for them**: the column named "Bezeichnung" (run 3,
  claims 2), the cost-covering laboratory and the content of the media release (run 6, claims 0 and 1), a
  false premise in an open question (run 6, missing 3). The console headline says that other content is not
  checked.
- **The console's live test reads denials by the sentence.** `apps/tarifguard/e2e-live/denials.ts` mirrors
  the denial rule for the live D1 test without the clause split of the service, so it counts a shown, true
  claim such as claims 2 of run 6 ("... hat keine Änderung im Tarif, jedoch wurde in der Spalte Limitationen
  ... korrigiert.") as a denied change of 6107.35. That difference is on `main` already, is not changed
  here (out of scope), and matters only when the live test is run by hand.

## Limits

- Two recorded answers and three live runs (4700.00 once, the control twice) of one model (Qwen3-4B,
  q4_K_M) on the CPU of the Docker VM of one Mac. The two live control runs are one deterministic answer
  given twice, not two samples; no rate.
- **A known limit of the local model: it denies a link that the passage it names states.** In run 3
  (`ca-20261212T183801Z-8c0177df`), run 6 (`ca-20261212T185233Z-3aeac273`) and the live runs L2
  (`ca-20261213T112753Z-d23ad84a`) and L3 (`ca-20261213T113545Z-65cf8da1`) the model writes under missing
  evidence that the link between 4700.00 and 1368.00 is explained only indirectly by passage
  `2026-07-01/p6/s2.5/5` and that no explicit link between the two positions is laid out ("... aber keine
  explizite Verknüpfung zwischen den beiden Positionen wird direkt dargelegt."). The data says the
  opposite: that passage states the link in one sentence ("... indem der Tarif für die Position 1368.00
  von 59.4 TP auf 64.4 TP erhöht wird, da die Auftragstaxe um 5 TP von 21.6 TP auf 16.6 TP reduziert
  wird."), and the first claim of the same answer states it too. The check withholds the statement with
  its reason (kind `relationship`: "Passage 2026-07-01/p6/s2.5/3 nennt 4700.00 und 1368.00 zusammen.").
  This is a limit of the model, not a defect of the check, and this ticket changes neither the facts text
  nor the prompt nor the answer schema. What the demo shows: the control ends `answer (partial)` with this
  one statement withheld, listed as withheld with its reason and never rewritten; the other seven
  statements are shown.
- The live runs ran without any other session's test, build, Playwright, Docker or model process, but not
  on an idle machine: one other session was open (reading only), and the generation slowed from run to run
  with the cause not established. Their seconds are those of this Mac in that half hour, not a timing.
- The two closed forms were not exercised by a live answer (Live proof), and the control as the first
  question after a start was not run on this image.
- The console page was not opened in a browser for the live runs: they were asked through its proxy, and
  what the page shows of a withheld statement is read from its code (`verificationText` in
  `apps/tarifguard/lib/analyst.ts`, `AgentPanel.tsx`).
- The position items of the classification and the replays are the committed fixture's, shown equal to the
  records' in everything `facts` and `verify` read. The live runs read the persisted comparison itself and
  gave the same facts text and the same verification as the records.
- The two forms are tied to the wording of run 6. True statements in other words are withheld as on `main`,
  for example "Zu 6107.35 ist belegt, dass der Tarif unverändert bleibt und die Änderung in der Limitation
  nur eine Redaktionssache ist.", "Die Position 6107.35 hat keine Änderung im Tarif und die Änderung in der
  Limitation ist redaktionell.", the facts line restated with a comma ("6107.35: Taxpunkte unverändert,
  Text der Limitationen geändert.") and "Der Tarif von 6107.35 bleibt unverändert, weil nur die Limitation
  korrigiert wurde.".
- "Nur eine Redaktionssache" is confirmed by a word of the passage ("redaktion...", not negated), not by
  its meaning.
- False statements that passed before and pass now, unchanged by this ticket: a denial that reads as the
  tariff's because a tariff word stands anywhere in its clause ("Zum Tarif gibt es eine Angabe, dass die
  Position 6107.35 unverändert bleibt."), "weder ... noch", a text said to stay without a cue word ("Die
  Limitation von 6107.35 bleibt gleich.").
- The Claude route was not run (no paid call); its nine answers are the recorded ones of 2 December 2026.
