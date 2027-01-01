# Crosscutting concepts

<!-- page-navigation-top:start -->

Previous: [7. Deployment view](07-deployment-view.md) · [Contents](../index.md) · Next: [9. Architecture decisions](09-architecture-decisions.md)

<!-- page-navigation-top:end -->

Some rules hold in more than one part of the Change Analyst. This chapter takes them one by one: what the rule is, where the code enforces it, and one example. Each rule says which path it is about: the answer that code builds, on the product page and as an excerpt on the main page, or the comparison arm, where a model writes and a release gate decides what is shown, on the comparison page and on the main page.

## Evidence model

A reader of the product page `/change-analyst/alle-aenderungen` should be able to check every line at its source. So the evidence answer (Belegantwort) holds only what has a source in an original of the Federal Office of Public Health (BAG), and a fixed notice wherever something is missing.

### What counts as evidence on the product page

| Kind | What the reader sees | What must hold |
|---|---|---|
| Official value | the tax points of the position in both editions, with version and `record_hash` of both frozen records (a new position has one record, of the later edition) | a change needs the amendment to print exactly this pair and both list PDFs to confirm their value; an unchanged value needs two equal, confirmed values |
| Official text | the wording of one column, before and after | both texts are read from the hash-checked workbooks |
| Commentary sentence | the sentence under a role, with what ties it to the position | The author approved this sentence for this position, and its place, its hash and its link still hold |
| Fixed notice | a fixed text, for example «Kein freigegebener Grund vorhanden» | evidence or an approval is missing |

Each value, text and sentence opens its original at the marked place. **Where it is enforced:** [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py) builds the answer as one object, `EvidenceAnswer`. The functions `value_card`, `text_cards` and `valid` decide what may enter it, and `NOTICES` is the closed list of notices. The module imports no model, no judge and no release gate.

A sentence always stands under a role, so that a description is not read as a reason:

| Role in the code | Heading on the page |
|---|---|
| `grund` | «Grund der Änderung» |
| `beschreibung` | «So beschreibt der Kommentar die Änderung» |
| `redaktionell` | «Redaktioneller Hinweis des Kommentars» |
| `inkrafttreten` | «Inkrafttreten» |
| `folge` | «Folge und weiteres Vorgehen laut Kommentar» |
| `zusammenhang` (pairs only) | «Zusammenhang der beiden Positionen» |
| `vorgeschichte` | «Vorgeschichte laut Kommentar, kein aktueller Entscheid» |

Where the commentary describes a change and gives no reason, the page says so: «Der Kommentar des BAG beschreibt diese Änderung, nennt aber keinen Grund dafür.»

A line written by a model may steer a search, but it is never shown as evidence: the page of the [experiment with a context line](../evidence/2026-12-29-context-search.md) labels it everywhere and shows the original in full.

### What ties a sentence to a position

A commentary sentence often does not name the position it is about. The answer therefore shows the link (the code calls it a bridge) under «Zuordnung und Suche», and `_bridge_holds` in [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py) proves it again from the sources for every answer. If it no longer holds, the sentence goes. There are eight kinds:

| Kind | What a reader can check | Example |
|---|---|---|
| a | the number stands in the sentence | 4707.10 |
| b | the title of its section names the number | 1779.00 |
| c | the name of the position stands in the sentence | 4700.00: «Auftragstaxe» |
| d | the sentence beside it names the number | 6500.50 |
| e | another sentence or a table of the section names it, and the title names no position | 1006.00 |
| f | a footnote called in the section's title lists the number | 6203.56 |
| g | the sentence names the one correction that is the position's change | 6107.35: «11.11» became «811.11» |
| h | another sentence names it, while the title names another position | 1777.00 |

The table words the kinds as the page of 24 December 2026 does. The rules in the code are slightly wider for two of them: for d the neighbouring sentence may carry the position's name in place of its number, and for e the other sentence may carry the number, the name or the position's own correction. The kinds f, g and h came on 24 December 2026. They are rules for this commentary and no general way to link a chapter without position numbers: another edition needs its own look at them ([all changed positions](../evidence/2026-12-24-all-changed-positions.md#limits)).

### What a statement at the top needs

The answer begins with «Auf einen Blick»: the official values and short statements in fixed forms. Code derives each statement from the parts of the same answer. No model takes part, and the console computes nothing. The forms are a closed list, `STATEMENT_FORMS`, with one pattern each. Server and console refuse any other text.

- **An approved wording and a rule that fits.** The statements that name exactly one kind of change ([`tools/commentary_rag/evidence_forms.py`](../../tools/commentary_rag/evidence_forms.py)) need two things: the author approved the form for this position in this exact wording, and a rule fits the whole changed item. Otherwise the general sentence on the changed column stays.
- **A restriction stays with its statement.** A condition or a note that restricts a statement stands in the same element, always in sight. If one of the two no longer holds, neither is shown.
- **Position numbers are a set.** Two lists of numbers are compared by what is new, unchanged and removed. Two position numbers are never set against each other as a replacement.
- **Computed is marked as computed.** A statement whose text code computes from two editions or from several values carries the word «berechnet». The list is `COMPUTED_FORMS`: a changed tariff, a changed text, the total of two positions, a new reference edition, a set of position numbers, the percentage the commentary names, a corrected number of the act on medical professions, a doubled word taken out, a spelling and a language corrected in the workbook alone, and a new limit per day. An official text shown verbatim under a heading does not carry it.

**Example 1, position 1474.10.** The list names the positions that may not be billed together with it. In the edition of 1 July 2026 one number joined that list. The page of 24 December 2026 showed the change as «1526.00 → 1779.00». That suggested a replacement that never took place: 1779.00 is new, and 1525.00 and 1526.00 stay. The author found it when he checked the answer at the original, and since 25 December 2026 such lists are compared as sets ([short answers](../evidence/2026-12-25-short-answers.md#what-erhan-found-and-what-changed)).

**Example 2, the CHF 81.** For 1368.00 the page says that the payment stays at CHF 81 per analysis if the laboratory bills 1368.00 and 4700.00 once each per order. For the new values code computed this amount, so the statement carries «berechnet» and its condition. The commentary names CHF 81 only for the values before the change, and says without an amount that the total stays the same. The statement rests on both sentences ([the result first, in German](../evidence/2026-12-23-reader-first.md#die-aussagen-und-ihre-belege)).

### What stands beside an answer never enters it

Three things built by code stand below or beside the evidence answer since 25 December 2026. The page asks for each in a request of its own, and the answer, the approvals and the stored runs know nothing of them.

- **List notices** ([`tools/commentary_rag/list_check.py`](../../tools/commentary_rag/list_check.py)): where the workbook and the PDF of the edition of 1 July 2026 do not say the same, the page shows both texts with their places. TarifHub does not decide which file is right.
- **Position look-up** (the same module): what the BAG's four files prove of any position number, for example that it did not change or that no file holds it.
- **Reading notes** ([`tools/commentary_rag/reading_notes.py`](../../tools/commentary_rag/reading_notes.py)): what a quoted sentence refers to where the answer does not show it. A note is given only while the answer shows that sentence and the stored commentary still holds every place under its hash.

## Validation of form and proof of content

**Form.** Pydantic, a library that checks data against a declared shape, checks form and rules where data enters the project's code. The manifest of the BAG files ([`services/ingestion/src/tarifhub_ingest/ingestion/manifest.py`](../../services/ingestion/src/tarifhub_ingest/ingestion/manifest.py)) refuses unknown fields and silent conversions. It wants ISO dates, a SHA-256 in the right format, https links to bag.admin.ch only, exactly one tariff list per edition and no duplicates. The evidence answer ([`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py)) and the frozen shape of the stored runs ([`tools/commentary_rag/stored_shape.py`](../../tools/commentary_rag/stored_shape.py)) are checked the same way. These three modules are project work; the library and the record model `TariffRecord` were already part of the inherited base.

**Content.** A valid object can still hold a wrong value, so other checks carry the content. The SHA-256 of each file is compared with the manifest. A tariff counts as changed only where the amendment and both lists confirm it. A sentence is shown only while its stored hash and place still match, and only because the author approved it. The JSON a model writes is not checked by Pydantic: the answer schema of the request and code of the project do that (`validate` in [`tools/commentary_rag/generation.py`](../../tools/commentary_rag/generation.py), `parse` in [`tools/commentary_rag/section_reader.py`](../../tools/commentary_rag/section_reader.py)).

**Example.** A manifest entry with 64 hexadecimal digits has the right form, whatever file it names. Only when the file is read does `_verify` in the manifest module compare its bytes with that number.

## What an approval binds

The evidence answer on the product page shows a commentary sentence only with an approval. An approval holds for exactly the sentence and the place the author read, and for the position he read it for.

- **The sentence and its place.** Each approval keeps the passage, the start and end of the sentence and the SHA-256 of its text. One changed character ends it.
- **The content of the change.** Since 24 December 2026 the approvals of the second file are also bound to the change itself: to both values, or to the SHA-256 of both texts. When the official text changes, the approval ends. This holds for the positions added that day and for the two sentences on 1012.00 and 1745.00 that he read again.
- **The wording of a form.** A statement in an approved form names the wording it was approved with. A word changed in the code ends the approval.

**Where it is enforced:** `valid`, `_bound_holds` and `granted` in [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py). Of the second approvals file the API accepts only the one whose SHA-256 is pinned in [`tools/commentary_rag/analyst_api.py`](../../tools/commentary_rag/analyst_api.py).

### What an approval does not say

The author approved sentences and forms for groups of positions, not each answer. The block «Stand des Freigabebogens» (state of the approval sheet) says what is decided on the sheet, in one of four fixed states:

- «Nicht geprüft: für diese Frage gibt es keinen Freigabebogen»
- «Nichts gefunden: der Freigabebogen fand keinen Satz des Kommentars zu dieser Frage»
- «Im Freigabebogen entschieden: Zu jedem Satz, der hierzu im Bogen steht, liegt ein Entscheid vor»
- «Im Freigabebogen nicht alles entschieden: Nicht jeder Satz, der hierzu im Bogen steht, konnte vorgelegt oder entschieden werden»

Whether an answer is complete is a separate judgement, made at the original. The page says so below the counts: «Das sagt nicht, ob die Antwort inhaltlich vollständig ist.» His judgements of whole answers stand in [chapter 10, "Human ratings"](10-quality-and-evaluation.md#human-ratings).

A **stored product answer** of 20 December 2026 is shown only while the first approvals file grants each of its sentences as on the day of the run ([`tools/commentary_rag/stored_runs.py`](../../tools/commentary_rag/stored_runs.py)). Where the approvals in effect differ from those of that day, the second file included, the page says so above the run and leaves the answer as it was. If the first file no longer grants a sentence, the list says «Zurückgehalten: ein Kommentarsatz dieses Laufs ist in der geltenden Freigabedatei nicht mehr so freigegeben wie am Tag des Laufs».

### A check can be blind to what it does not ask

**The rule since 25 December 2026.** Of every section an answer quotes, each whole sentence and each footnote is one of four things for that position: shown, opened by a link, decided by the author, or listed with a written reason why nobody asked him. Anything else fails the check. It tells a sentence by its place, never by its words, because the same date sentence stands in two sections of one page. A written reason is no decision of his. **Where it is enforced:** `whole_sections` in [`tools/commentary_rag/evidence_coverage.py`](../../tools/commentary_rag/evidence_coverage.py), run by the tests.

**The example that led to it.** The author judged ten answers as not complete, because sentences of section 2.3 of the commentary were missing. The omission was the project's, not his. The section has nine sentences, and four of them had never been offered to him for display, so he never refused them. The check of that day asked only for sentences that name a position number, and these name none: it reported nothing. A check that the author writes himself can be blind to what it does not ask.

With the new rule the check walks through 1886 places, and none is open: 1146 are shown, 132 opened by a link, 367 decided and 241 listed with a reason ([second round](../evidence/2026-12-25-second-round-fixes.md)). It walks through quoted sections only, and that is a limit: [chapter 11, "Limits of the evidence"](11-risks-and-limits.md#limits-of-the-evidence).

## What each check stops

### The release gate of the comparison arm

On the comparison arm a model writes: on the comparison page `/change-analyst/vergleichsarm` its answer, on the main page a draft beside the answer. Its statements reach the reader of either page only through one function, `gate` in [`tools/commentary_rag/answer_gate.py`](../../tools/commentary_rag/answer_gate.py). A statement is shown only when it is confirmed: by the judges of the source check, or by code against the change brief ([`tools/commentary_rag/brief_confirmation.py`](../../tools/commentary_rag/brief_confirmation.py)), where every sentence of the statement has one of a few fixed forms and repeats facts of the brief. Everything else is named with its number and a plain reason, never with its wording: on the comparison page under «Nicht übernommen», on the main page in the step «Prüfung».

The table follows the order in which the code decides:

| Check | What it stops | Module | A cause in the run record |
|---|---|---|---|
| Code checks | a statement in concrete conflict with what the brief has verified (a denied change, a tax-point step the brief does not have, a reason taken from passages that do not name the position), or one that cites nothing where it has to. They also withhold, without any conflict, a statement whose tax-point step or date they cannot assign to one position and edition (kind `uncheckable`). That code did not confirm a statement is no veto: it then needs the judges | [`tools/commentary_rag/product_evidence.py`](../../tools/commentary_rag/product_evidence.py) (`verify`) | `brief_unconfirmed` |
| Source check | a statement that a judge reads as contradicted by its passages, or that not every judge confirms with the set certainty | [`tools/commentary_rag/claim_verifier.py`](../../tools/commentary_rag/claim_verifier.py) | `judges_disagree` |
| Checked place | a statement without a place the reader can open: a supplied passage, or a row of the amendment with hash, edition and page | [`tools/commentary_rag/answer_gate.py`](../../tools/commentary_rag/answer_gate.py) (`_placed`) | `no_checked_place` |
| Number guard | a number, date or position number that the text of the cited passages does not print (one exception: the section number in one fixed form) | [`tools/commentary_rag/number_guard.py`](../../tools/commentary_rag/number_guard.py) | `number_not_in_citation` |
| Second check (variant V1b) | a statement released by the source check that a stronger judge does not rate fully supported with a quote that really stands in the cited passage, or on which its verdict contradicts one of its own points | [`tools/commentary_rag/second_check.py`](../../tools/commentary_rag/second_check.py) | `judge_partly` |
| Attribution | an explanation whose passages come from a section on another position, or whose subject is unclear | [`tools/commentary_rag/attribution.py`](../../tools/commentary_rag/attribution.py) | `foreign_reason` |
| The check of the text | a statement that breaks off, holds a mark of the prompt («passage id=») or refers back to a statement removed by this check | [`tools/commentary_rag/statement_text.py`](../../tools/commentary_rag/statement_text.py) | `broken_text`, `unclear_subject` |

- **A code-confirmed statement** needs no judge's support; the judges read it all the same. The number guard reads it with the official line it was confirmed by, the second check is not asked about it, and the attribution and the check of the text leave it as it is. If a judge reads it as contradicted, it is withheld all the same.
- **The second check can only withhold.** It is switched on for both routes, and no request can change that. On the local route it stays on by the author's decision, which he fixed before the measurement of 24 December 2026. One of its rules failed there, so it is no passed measurement ([rules 4 and 5](../evidence/2026-12-24-local-model-switch.md#rules-4-and-5)). The figures stand in [chapter 10, "Release gate of the comparison arm"](10-quality-and-evaluation.md#release-gate-of-the-comparison-arm).
- **The reason releases nothing.** Which reason a reader sees is chosen last. It says what a check could or could not confirm.
- **A third check stops nothing today.** It is told the position asked about, which the two judges are not. It is built, frozen and switched off on both routes, because its measurement on new statements had too few cases to decide ([the check on the asked position](../evidence/2026-12-29-position-check/README.md)).

**Example.** Both judges once confirmed a local model's statement that a passage "directly names" the date 1 July 2026. The date stands only in the title of the document, which the judges read with the passage. Since 15 December 2026 the number guard therefore accepts a number or a date only where the text of the cited passage prints it ([ADR-030](../adr/030-change-analyst-api.md), addendum of that day).

The mark «bestätigt» (confirmed) is not a proof. The judges can agree on a wrong statement, and whether a cited passage really gives the asserted reason stays a documented limit: [chapter 11, "Residual risks for a user"](11-risks-and-limits.md#residual-risks-for-a-user).

**An order inside a passage.** Every passage reaches the model as untrusted data, and its instruction tells it to ignore whatever in a passage reads like an order. On the local route that sentence alone does not hold: in a measurement of 27 December 2026 the local model carried out 8 of 36 orders written into a passage. The false sentence it wrote in 4 of 6 runs was held back by the source check each time, although the judges read the changed passage too. No check looks for such an order in a passage, and none tells the reader that one was there: [chapter 10, "Orders hidden in a passage"](10-quality-and-evaluation.md#orders-hidden-in-a-passage) ([orders in a passage](../evidence/2026-12-27-planted-instructions.md)).

**The line below a statement.** On both pages, under each shown statement of a new run that cites a passage, a grey line begins with «Zur Quelle, nicht zur Aussage: » and says where the cited section names the position asked about, or that the code does not find it there ([`tools/commentary_rag/position_link.py`](../../tools/commentary_rag/position_link.py)). The judges are not told that position, so the reader is. The line is about the source and confirms nothing: a false statement gets the line of the true one that cites the same passage ([position link](../evidence/2026-12-26-position-link.md)).

### The checks of the product page

No model writes a sentence of the evidence answer, so there is no judge and no release gate on this path, neither for the whole answer on the product page nor for the excerpt on the main page. Its checks are other ones:

| Check | What it stops | Where |
|---|---|---|
| Link | a sentence whose tie to the position can no longer be read in the sources | `_bridge_holds` in [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py), for every answer |
| Binding | a sentence whose text, place or official change is no longer the approved one | `valid` and `_bound_holds` in the same module, for every answer |
| Coverage | a place of the commentary that names a changed position, or a sentence of a quoted section, that is neither shown nor accounted for | [`tools/commentary_rag/evidence_coverage.py`](../../tools/commentary_rag/evidence_coverage.py), in the tests |
| Independent script | an answer that does not agree with the official files | [oracle.py](../evidence/2026-12-25-second-round-fixes/scripts/oracle.py), by hand where the originals are |

The independent script shares no code with the answer. It uses the Python standard library alone and reads the workbooks, the PDFs and the commentary itself. Its agreement shows that values, texts, places and approvals are right. It does not show that an answer is complete or useful. That was judged on a deliberate sample only, by the author alone, who builds the system. The results stand in [chapter 10, "Answers of the product page"](10-quality-and-evaluation.md#answers-of-the-product-page).

## Development, frozen and protected data

A system that is tuned on its own test questions looks better than it is. The project therefore keeps three kinds of data apart.

| Kind | What it is | What may read it |
|---|---|---|
| Development data | the commentaries on the two editions of 2026, the development cases and the development families | the daily work; of these, the product reads the two editions of 2026 only |
| Frozen data | a set or a rule fixed by SHA-256 before a run, for example the family split and the 20 questions of Z4 | a run that finds the same hash |
| Protected material | the sections of the test families, and the slot for the edition of 1 January 2027 | the protected evaluation under its rules, never a development run and never the product |

- **The family split.** The split groups commentary sections into families by the positions they name and gives each family one role, so that training, development and test share no family. The frozen split holds 15 train, 4 dev and 5 test families from before 2026 ([ADR-034](../adr/034-change-extractor.md)). Training for the LoRA experiment reads train families only. A development question set never names a test family, and the frozen primary set asks about the five test families only ([ADR-036](../adr/036-evaluation-data-and-judges.md)). The split keeps this text out of recorded development runs and development indexes; it does not undo that text of two of the five test sections stood in tracked code before the split was frozen ([chapter 11, "Limits of the evidence"](11-risks-and-limits.md#limits-of-the-evidence)).
- **The questions of Z4.** Claude drafted the 20 questions. The author checked them himself, by hand, and released them on 8 December 2026. They were frozen the same day, before any run on them. A changed set does not run. The question file stays local, and only its freeze record is published.
- **The changes of the experiment on reasons.** 66 changes are split by section into 24 to learn from, 12 to choose on and 30 for the measurement; no section serves two groups. The rule of the measurement was frozen before the author's judgement came in. The model call was repaired afterwards, before a model read one of the 30. Code sends none of them to a model while a frozen file differs ([rule](../evidence/2026-12-28-reason-review/rule.md)).
- **The questions of the experiment with a context line.** 60 questions on nine commentaries, 59 of them counted. A model proposed 45, of which the author took 34 unchanged, reworded 10 and struck 1; he wrote the other 15. The lines, the instructions and the rule were on GitHub before the questions were in the repository ([rule](../evidence/2026-12-29-context-search/rule.md)).
- **The slot for 2027.** This material is test material and never development material ([ADR-036](../adr/036-evaluation-data-and-judges.md#2027-material-as-curated-test-material-9-dec-2026)). Which edition the product knows and which it does not stands in [chapter 3](03-context-and-scope.md#bag-sources).

**Where it is enforced:** the holdout lock in [`tools/commentary_rag/holdout.py`](../../tools/commentary_rag/holdout.py) keeps protected material out of the product. It is checked before a document is opened, and it locks an edition as a whole and its documents by their SHA-256. The passage index leaves locked sections out, and it keeps every effective date that was once stated for a document: the seal for sources from 2027 on judges by all of them ([ADR-031](../adr/031-passage-index.md), note of 29 December 2026).

**Example.** Whoever asks the API to import a listed edition that holds a test family gets 409 with the title «Fassung gesperrt», before anything of that edition is read. If the split itself cannot be read or its bytes differ from the freeze record, the answer is 503 «Sperrliste nicht lesbar»: without a readable lock no original is opened.

## Books and spending protection

A paid model call can go wrong in a loop, and a crash can hide what was already spent. So the project keeps books: one ledger file each, to which lines are only added.

**The rule.** Every booked call is counted first and reserved at its ceiling, which is the most it can cost by the recorded prices. It is sent only if the reservation fits the limit beside everything already committed. It is sent once, and then settled at its measured use. If the use is unknown, the whole reservation stays committed. The limit is pinned with the books, so another limit is refused instead of adopted.

| Books | For | Limit |
|---|---|---|
| Research, Phases 2 and 3 | cited answers and the first agent comparison | USD 100 together ([ADR-026](../adr/026-commentary-evidence-search.md)) |
| Research, Phase 4 | the extension of the agent | USD 40, its own books ([ADR-028](../adr/028-phase4-books.md)) |
| Product | the comparison arm, whose books also take every run of the main page, the agent's search and the model order, with books of their own per route | `TARIFHUB_ANALYST_LIMIT_USD` on route B; the local route costs nothing and has the limit 0 |
| Z4 | the generator, and the judges of each provider in a ledger of their own | one cap per provider, set by the author; a raised cap is recorded with who decided it and why ([ADR-036](../adr/036-evaluation-data-and-judges.md)) |

**Where it is enforced:** [`tools/commentary_rag/evidence_agent.py`](../../tools/commentary_rag/evidence_agent.py) for the agent's research books and the comparison arm, `Books` and `Route` in [`tools/commentary_rag/agent_search.py`](../../tools/commentary_rag/agent_search.py) for the model steps of the product page, and [`tools/commentary_rag/z4/z4_books.py`](../../tools/commentary_rag/z4/z4_books.py) for Z4. A damaged ledger is refused and not repaired. When the books cannot be written, no model is asked and the page says so; an answer that was already paid is kept, and its call stays booked at its reservation. Product runs never read or write the research books.

**Example.** Before one attempt on the comparison arm is sent on route B, its worst case must fit the limit: three calls of USD 1.4784 each, USD 4.4352 together. With less, the attempt ends as `refused` with `admission_budget`, and nothing is sent ([route B](../agents/change-analyst.md#route-b-claude-through-the-api-your-key-a-dollar-limit)). When the first answer is lost to thinking, the service asks a second time, and that attempt needs the same room again.

**Two limits of the books.** The ceiling is the application's own calculation from recorded prices, not a bound that the provider's billing guarantees. And one kind of paid call stands in no ledger: the checks of the comparison arm, for a run of either page. For the runs of 20 December 2026 their cost comes from the records of the runs, as row Z-24 of the [changes since the interim reports](../method/changes-since-interim-reports.md) says.

## Mock, replay and live

A reader must see whether a text was produced now, played back or made up for a test. Every answer therefore carries one of three labels, and a recorded run is never shown as live.

| Label | What it means | Where a reader sees it |
|---|---|---|
| Mock | stored test data of the console, no service and no model behind it; for the six prepared questions answers recorded with the author's approvals in force | route C: a banner that begins with «Mock-Modus:», on every page; on the main page «Mock, kein Sprachmodell» beside the button; the chip «Mock» on an evidence answer; the chip «Mock-Antwort (Testdaten, nicht erzeugt)» on a hand-written run of the comparison arm; the line «MOCK (Testdaten).» above the agent's search decision |
| Replay | a recorded run, shown again | the stored runs of 20 December 2026 with the label «GESPEICHERT», their route, model, date and run ID; in the data `mode` «Wiedergabe» on an evidence answer and `replay: true` on a run of the comparison arm; the chip «gespeicherte Antwort (Wiedergabe)», also on a recorded run that route C plays back; on the main page the tag «GESPEICHERT» on the stored run V02 |
| Live | built or generated by this request | `mode` «LIVE» on an evidence answer; the chip «neu erzeugt» on a run of the comparison page; the tag «LIVE» on a run of the main page |

**Where it is enforced:** the banner appears only when the API's health answer says `mock: true`, which only the mock sends ([`apps/tarifguard/components/MockNotice.tsx`](../../apps/tarifguard/components/MockNotice.tsx)). The API itself has no mock provider. [`tools/commentary_rag/stored_runs.py`](../../tools/commentary_rag/stored_runs.py) reads committed files only, each pinned by its SHA-256, and changes nothing in them except the label. No model, provider, judge, store or ledger is on that path.

**Live says nothing about a model.** An evidence answer of the product page is live because code built it for this request; it also carries «ohne Modell». On the main page the tag belongs to the run of the model, and its released statements stand on a surface labelled «KI-Text, kein Abrechnungswert» and are never called an answer.

**A progress message is no label and no result.** While a run of the main page goes on, the server says which steps it has passed. Such a message never carries the wording of a statement, what it cites, a verdict or a probability.

**Example.** A stored file whose hash differs is not shown. The list says «Nicht gezeigt: eine gespeicherte Datei dieses Laufs weicht von ihrer Prüfsumme ab».

## Tracing

A trace shows one run step by step: which step ran when, for how long, and with how many tokens. It is written as OpenTelemetry spans, one span per step, in the kinds that the viewer Phoenix shows. The root span of a change brief or an answer carries the run ID, which also names the run record.

**The rule.** Tracing is off unless `OTEL_EXPORTER_OTLP_ENDPOINT` names an endpoint and the tracing packages are installed. Off, the helpers do nothing. The books stay the record of what they cover, and the trace is joined to them by the run ID.

| Step | Trace | What its spans hold beside times |
|---|---|---|
| Evidence answer and simple search on the product page | none: code builds them | nothing |
| The agent's search beside it | one, root span `analyst.agent_search` | outcome, number of searches and the cost of the step; no word of the question or of the model, and no span per search |
| The model order beside it | one, root span `analyst.evidence_order` | status, in how many groups the order changed and the cost of the step |
| An answer on the comparison arm, for the comparison page or the main page | one, root span `analyst.agent_run` | the question and the model's raw answer, before the release gate; a search span holds the search words |
| Source check and second check of that answer | one common span, `claim_verifier.check` | the cost of both checks, in two fields |
| Change brief for freely chosen positions | one, root span `analyst.brief` | the selection and the text of a refusal |
| Edition import | one per job, root span `analyst.import` | the job ID and the edition |
| Judge call of Z4 | a span of its own | model, token counts and stop reason; no text and no cost |

The spans of token counts and of generation calls hold the model, the tokens and the stop reason, but no text. When a step fails, the span keeps the kind of the error and leaves out its message, because a message can quote a question or a passage. **Where it is enforced:** [`tools/commentary_rag/analyst_trace.py`](../../tools/commentary_rag/analyst_trace.py), called from [`tools/commentary_rag/analyst_api.py`](../../tools/commentary_rag/analyst_api.py). The decision text of [ADR-030](../adr/030-change-analyst-api.md) said that costs are never in a span; its addendum of 27 December 2026 corrects that, and the table above follows the addendum.

**Example.** [Four runs of 26 December 2026](../evidence/2026-12-26-model-traces/README.md) are shown there call by call: one agent search on the product page and three answers on the comparison arm. That page says nothing about the quality of an answer and compares no routes. Its figures stand in [chapter 10, "Cost, tokens and latency"](10-quality-and-evaluation.md#cost-tokens-and-latency).

## Fail closed

When something needed for a safe answer is missing, damaged or changed, the system refuses or shows less, and does not guess. A refusal of the API is a structured error with a fixed title, and the product page shows a fixed text of its own for it.

| What goes wrong | What happens | Where |
|---|---|---|
| An original on disk no longer has the SHA-256 of the manifest | 409 «Quelle weicht ab», and the reader gets no link to it | `verified` in [`tools/commentary_rag/analyst_api.py`](../../tools/commentary_rag/analyst_api.py) |
| The frozen split is missing, unreadable or changed | 503 «Sperrliste nicht lesbar», no original is opened | [`tools/commentary_rag/holdout.py`](../../tools/commentary_rag/holdout.py) |
| The cost books cannot be written | nothing more is sent to a model, and the reader learns why: «Kostenbücher nicht beschreibbar» on the product page, the same sentence on the main page and the comparison page, under «Lauf verweigert» or, once a run has begun, as its end «Keine Antwort»; what is already paid is kept and stays booked at its reservation | `Books` in [`tools/commentary_rag/agent_search.py`](../../tools/commentary_rag/agent_search.py), `_books_say` in [`tools/commentary_rag/analyst_api.py`](../../tools/commentary_rag/analyst_api.py) |
| The time of a question on the comparison arm is over | nothing more is sent, and a statement without a verdict is withheld | `QUESTION_S` in [`tools/commentary_rag/analyst_api.py`](../../tools/commentary_rag/analyst_api.py) |
| The second check of the comparison arm has no key, times out or returns something unusable | the statements it was asked about are withheld, and a notice says why | [`tools/commentary_rag/second_check.py`](../../tools/commentary_rag/second_check.py) |
| The product page receives something that is no evidence answer | it is never drawn: «Antwort nicht lesbar: sie entspricht nicht dem Format evidence-answer/1 und wird nicht gezeigt» | `parseEvidenceAnswer` in [`apps/tarifguard/lib/evidence.ts`](../../apps/tarifguard/lib/evidence.ts) |
| The second approvals file is missing or changed, or touches a decision of the first beyond the two rows it may replace | the whole file grants nothing, and only the first file counts. The two sentences on 1012.00 and 1745.00 that he read again there are then not shown as a reason, and the answer says that not everything is decided | `second_problem` and `merged` in [`tools/commentary_rag/evidence_answer.py`](../../tools/commentary_rag/evidence_answer.py) |
| «Modell ordnet» returns no complete order | the fixed order stays, with a fixed status text | [`tools/commentary_rag/evidence_order.py`](../../tools/commentary_rag/evidence_order.py) |

**Example.** Position 6203.56 is tied to its sentences by footnote 1 of the commentary. In a control of 24 December 2026 the number was taken out of that footnote in memory, and all three sentences of the answer went. When the hash of a changed text was altered, the sentence bound to it went, and with it a sentence whose link quoted it ([negative controls](../evidence/2026-12-24-all-changed-positions.md#negative-controls)).

## Keys and loopback

**Keys.** A key stands only in a local env file that Git ignores, and in the environment of the process that needs it. It is never committed and never printed. Documentation and evidence pages give variable names only:

| Variable | What it is for |
|---|---|
| `ANTHROPIC_API_KEY` | the model of route B, and the generator of Z4 |
| `OPENAI_API_KEY` | the judges luna and astra and the second check of the comparison arm, on the comparison page and on the main page, and judges of Z4 |
| `TYPESAFE_API_KEY` | the judge jev, which the product asks only when it is named in the settings, and a judge of Z4 |
| `GEMINI_API_KEY` | judges of Z4 and the measurement of the second judge; the product never uses it |

The commentary test suite deletes the three judge keys from its environment, so no test can reach a judge's provider ([`tools/commentary_rag/conftest.py`](../../tools/commentary_rag/conftest.py)). The full list of names is in [environment variables](../agents/environment.md#change-analyst-variables).

**Loopback.** The services listen on loopback, the address that only this computer reaches: the API on 127.0.0.1:8090 ([`scripts/analyst`](../../scripts/analyst)), the console on 127.0.0.1:3000 and Ollama on 127.0.0.1:11434. The browser talks to the console alone, which passes a fixed set of paths on to the API (`apps/tarifguard/app/api/analyst/[...path]/route.ts`). The server's settings decide which model is asked, never the browser. Ports and processes stand in [chapter 7](07-deployment-view.md#ports-and-keys).

**What leaves the machine.**

- **Product page with its defaults:** nothing goes to a model provider. No key and no model is on this path.
- **Local route without a judge key:** no question, value or passage leaves the machine. A console that is online loads two fonts from Google Fonts.
- **Comparison arm with a judge key, on either route, from the comparison page or the main page:** each statement that is checked and its passages of the public commentary go to the provider of the judge. The question, the brief and the records do not.
- **Route B:** the question that code builds and the passages of the commentary go to the Claude API, on the comparison arm with the checked facts of the brief. On the main page this happens with every click on «Fragen» when the Claude route is set and has its key. On the product page it still happens only with «Agent» or «Modell ordnet».

Which provider gets what stands in [chapter 3](03-context-and-scope.md#model-providers).

**Example.** Without `OPENAI_API_KEY` neither the two default judges nor the second check can run on the comparison arm. The answer then holds only what the code confirms against the brief, and the page says why and how many statements were not taken over.

## No model on the value path

The [invariant](02-constraints-and-boundary.md#constraints) says: no AI computes or mutates a billing value at serve time. It comes from the inherited base, and the project work adds models without touching it.

- **Values come from records.** Every official value of a change brief or an answer comes from the frozen records, and code compares the two editions. The position look-up beside an answer reads the tax points of a position from the workbook of the later edition, by code. Even where a model writes, on the comparison arm, the official change stands above its text as «Amtliche Änderung (aus dem Brief, nicht vom Modell)».
- **The import runs without a key.** The browser starts an import, and the tariff values enter through the manifest import in a child process of their own. That process gets no `ANTHROPIC_API_KEY` and the stub embedder, which is no model, so no AI step can run there (`import_tariffs` in [`tools/commentary_rag/edition_import.py`](../../tools/commentary_rag/edition_import.py), [ADR-035](../adr/035-edition-import-section-reading.md)).
- **The commentary tool lives outside the services.** Search, agent and answers stand in [`tools/commentary_rag/`](../../tools/commentary_rag/) and not in `services/`, so the guard that keeps model clients out of the services did not have to be loosened ([ADR-025](../adr/025-commentary-retrieval.md)). The change brief reads the tariff records through a read-only connection.
- **The section reader links sentences.** During the import a local model reads the commentary and answers with sentence numbers only. Code takes the quotes from the numbered sentences. No tariff value depends on this step, and the evidence answer does not use it: an error is displayed on the comparison page only. The linked sentences also stand first among the passages a model gets on the comparison arm, on the main page too. How often it is right was measured, with a poor result: [chapter 10, "Section reader of the import"](10-quality-and-evaluation.md#section-reader-of-the-import).
- **No model writes, checks or releases anything in the answer.** This holds for the product page and for the excerpt on the main page. With «Agent» a model decides whether to search again and with which words. With «Modell ordnet» it may reorder sentences of one position, or of the part on both positions, within one role; a sentence that points back moves with the one before it. Neither changes which values, texts or sentences are shown ([ADR-037](../adr/037-evidence-answer.md)).

**Example.** No commentary sentence names position 6107.35. Section 4.1 explains its change by content: a digit was missing, and SR 11.11 became SR 811.11. When the import's model links a sentence of that section to the change, code takes the quote, its page and its document from the numbered sentence. That the text changed comes from the two workbooks, and the tax points come from the frozen records.

## Sources

Decisions:

- [ADR-025](../adr/025-commentary-retrieval.md): retrieval and generation outside the services
- [ADR-026](../adr/026-commentary-evidence-search.md): the bounded agent and its books
- [ADR-028](../adr/028-phase4-books.md): the books of Phase 4
- [ADR-030](../adr/030-change-analyst-api.md): the API, the release gate, tracing, and what stands beside an answer
- [ADR-031](../adr/031-passage-index.md): the passage index and its locked sources
- [ADR-034](../adr/034-change-extractor.md): the LoRA experiment and the use of the split
- [ADR-035](../adr/035-edition-import-section-reading.md): the import and the section reader
- [ADR-036](../adr/036-evaluation-data-and-judges.md): the evaluation data and the judges
- [ADR-037](../adr/037-evidence-answer.md): the evidence answer

Evidence:

- [The evidence answer, in German](../evidence/2026-12-20-evidence-answer.md) and [its stored runs, in German](../evidence/2026-12-20-agent-live/README.md), 20 December 2026
- [The result first, in German](../evidence/2026-12-23-reader-first.md), 23 December 2026
- [All changed positions](../evidence/2026-12-24-all-changed-positions.md), [local model and second check](../evidence/2026-12-24-local-model-switch.md) and [section reader](../evidence/2026-12-24-section-reader.md), 24 December 2026
- [Short answers](../evidence/2026-12-25-short-answers.md), [second round](../evidence/2026-12-25-second-round-fixes.md), [list notices](../evidence/2026-12-25-list-notices.md) and [position look-up](../evidence/2026-12-25-position-lookup.md), 25 December 2026
- [Position link](../evidence/2026-12-26-position-link.md) and [model traces, in German](../evidence/2026-12-26-model-traces/README.md), 26 December 2026
- [Orders in a passage](../evidence/2026-12-27-planted-instructions.md), 27 December 2026
- [The main page, in German](../evidence/2026-12-28-ai-engineering-console.md), 28 December 2026
- [Known faults repaired](../evidence/2026-12-29-known-faults-repaired.md), [the check on the asked position](../evidence/2026-12-29-position-check/README.md) and [search with a context line](../evidence/2026-12-29-context-search.md), 29 December 2026

Other pages:

- [Change Analyst: start, routes, checks and stored runs](../agents/change-analyst.md)
- [Environment variables](../agents/environment.md)
- [Changes since the interim reports](../method/changes-since-interim-reports.md), row Z-24

<!-- page-navigation-end:start -->

Previous: [7. Deployment view](07-deployment-view.md) · [Contents](../index.md) · Next: [9. Architecture decisions](09-architecture-decisions.md)

<!-- page-navigation-end:end -->
