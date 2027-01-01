# ADR-037: The answer on the product page is built by code from checked evidence and approved sentences

<!-- page-navigation-top:start -->

Previous: [ADR-036: Z4 answers are scored by four model judges and measured against one human reference sample](036-evaluation-data-and-judges.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [Evidence records](../evidence/README.md)

<!-- page-navigation-top:end -->

*Status: Accepted (Erhan, 2026-12-19; implemented 2026-12-20, #220; written down on 2026-12-27) · Date: 2026-12-19 · Decider: Erhan (+ draft by a coding agent)*

## Context
The Change Analyst says what changed in the BAG Analysenliste and why. Until 20 December 2026 a model wrote that answer, and a release gate showed only the statements its checks confirmed ([ADR-026](026-commentary-evidence-search.md), [ADR-030](030-change-analyst-api.md)).

On 19 December the author judged 71 statements the gate had let through, 68 after both checks by models and 3 confirmed by code: 36 supported, 31 partly, 4 not, so 35 of 71 were not fully supported ([entry 14](../evidence/human-ratings.md#14--71-freigegebene-aussagen-bogen-zu-paar-b-19-dezember-2026)). The limits of this reading: development material, one reader, who builds the system, and no pass rate, because withheld statements were not judged. 33 of the 35 remarks name a missing or unclear link to the position asked about, which the judges were not told.

On 20 December he judged twelve answers of the running product, eight of them the first evidence answers and four written by a model: 122 of 122 rows with a source were supported, and 10 of 12 answers were complete ([entry 15](../evidence/human-ratings.md#15--zwölf-antworten-des-laufenden-produkts-20-dezember-2026)). This reading was not blinded, and repeated rows are one judgement, not several.

## Decision
We build the answer on the product page `/change-analyst` with code, from stored and checked evidence, and let no model write, check or release anything in it ([record, in German](../evidence/2026-12-20-evidence-answer.md)).

- **What it shows.** The tax points of the two frozen records (the tariff store is part of the inherited base), the official texts before and after, and sentences of the BAG commentary that Erhan approved one by one, each under a role. Where evidence or an approval is missing, a fixed notice says so. Each piece of evidence opens its original at the marked place.
- **What an approval holds for.** Exactly the sentence and the place Erhan read. Since 24 December 2026 the approvals for the positions added that day are bound to the content of the change as well, and end when the official text changes. That binding, the kinds of link between a sentence and a position and the second approvals file stand in the addendum of that day in [ADR-030](030-change-analyst-api.md).
- **Defaults.** «Einfache Suche» and «Feste Reihenfolge». «Agent» and «Modell ordnet» stand beside them as a choice ([20 December, in German](../evidence/2026-12-20-agent-live/README.md)).
- **The model-written answer stays as the comparison arm,** labelled «Modell schreibt (Vergleichsweg)», on `/change-analyst/vergleichsarm`, behind its release gate.

What was added since:

- *2026-12-23:* since #261 short statements in fixed forms, put together by code, stand first ([the result first, in German](../evidence/2026-12-23-reader-first.md)).
- *2026-12-24:* since #264 the page answers for each of the 174 positions that changed between the editions of 1 January and 1 July 2026, and for two pairs; until then it answered six prepared questions on four positions ([all changed positions](../evidence/2026-12-24-all-changed-positions.md), addendum in [ADR-030](030-change-analyst-api.md)).
- *2026-12-25:* since #265 forms that Erhan approved say at the top what changed ([short answers](../evidence/2026-12-25-short-answers.md), addendum in [ADR-030](030-change-analyst-api.md)).
- *2026-12-25:* since #269 every whole sentence and footnote of a section that an answer quotes is shown, opened by a link, decided by Erhan, or listed with a written reason why nobody asked him; a written reason is no decision of his ([second round](../evidence/2026-12-25-second-round-fixes.md)).
- *2026-12-25:* since #270 to #272 three things built by code stand beside the answer and never in it: notices where the two files of the BAG's July list do not say the same, the look-up of any position number, and reading notes ([list notices](../evidence/2026-12-25-list-notices.md), [position look-up](../evidence/2026-12-25-position-lookup.md), three addenda of that day in [ADR-030](030-change-analyst-api.md)).

## Where a model works in the running application
- **Product page, by default: no model call.** Code builds the answer. The simple search ranks passages with a vector of the question that was recorded once with the embedding model (`tools/commentary_rag/evidence_queries.json` for the six prepared questions, `evidence_queries_changed.json` for the other positions). Since #275 the API loads that embedding model beside its start, for the agent's searches; the simple search does not run it ([start of the API](../agents/change-analyst.md#steps)).
- **Product page, on request.** With «Agent» a model decides whether to search again and with which words, at most twice. With «Modell ordnet» a model may reorder sentences that stand under the same role of one position, or of the part on both positions of a pair. What is shown did not change in 36 of 36 agent runs on the six prepared questions ([search ways, in German](../evidence/2026-12-21-search-ways/README.md)). The model's order read better in 2 of 3 blind comparisons and the fixed order in 1; the fixed order stays the default, as the rule had said before the first request ([model order, in German](../evidence/2026-12-26-model-order/README.md)).
- **Comparison arm.** A model writes the answer, and other models check it where the server holds a key for them; without a key the release gate shows only what code confirms ([release gate](../agents/change-analyst.md#what-bestätigt-means-and-the-release-gate-both-routes)). Code builds the question from position numbers: one selected position or a pair of an imported comparison, or the positions a reader enters for a brief without a stored comparison. So the two pages have two scopes: the product page covers the 174 changed positions and two pairs of one prepared comparison, the comparison arm any position of an imported comparison ([ADR-030](030-change-analyst-api.md)). No page of the Change Analyst takes a question in free text: its fields take position numbers or filter a list.
- **Import.** A local model links sentences of the commentary to the official changes ([ADR-035](035-edition-import-section-reading.md)), with a poor result: of the 8 sentences it shows as a reason Erhan confirmed 3, and of the 10 reasons he found it shows 3 ([section reader](../evidence/2026-12-24-section-reader.md)). This concerns the comparison page, not the answers of the product page.

**Why the default shows no sentence a model wrote:** of the 71 statements above, from six selections of positions, all of which had passed every check, 35 were not fully supported in the author's reading (development, one reader). **The price:** one prepared comparison, and a human approval for each sentence.

## Alternatives weighed
- **The model-written answer behind the release gate as the default:** entry 14 above. It stays as the comparison arm.
- **The agent's search as the default:** by a rule registered before the first counted run the simple search stays, because both showed the same answer and the agent took longer; on the Claude API route it also costs money ([search ways](../evidence/2026-12-21-search-ways/README.md)).
- **More rows in the first approvals file** (24 December, [ADR-030](030-change-analyst-api.md)): the stored runs of 20 December are held to that file, and a freeze record names it.
- **A model that proposes the link between a sentence and a position** (24 December, [ADR-030](030-change-analyst-api.md)): a reader could not check it at a marked place.
- **A general sentence that a model shortens for the top of the answer** (25 December, [ADR-030](030-change-analyst-api.md)): no code could check it.

## Consequences
- (+) No sentence a model wrote reaches the reader on the product page. Values, texts, places and approvals can be checked by code: an independent script that shares no code with the answer read the official files and agreed on 174 of 174 answers and both pairs ([24 December](../evidence/2026-12-24-all-changed-positions.md), and again after each later change of the answers, [25 December](../evidence/2026-12-25-second-round-fixes.md)). That does not show that an answer is complete or useful.
- (+) The search changes nothing that is shown; it only reports whether it found the passages of the sentences shown.
- (-) Every sentence needs a human approval, so the path covers one prepared comparison. A new edition needs a new sheet, and its own look at how sentences without a position number are linked.
- (-) Erhan approved sentences and forms for groups of positions, not each answer. Whole answers were judged on a deliberate sample only, in three rounds, by the author alone, who builds the system; nothing follows from it for the 174 as a whole ([answers of the product page, in German](../evidence/2026-12-26-product-answers/README.md)).
- (-) An answer can be supported and still incomplete. On 21 December 6 of 6 answers were useful and 3 of 6 complete ([entry 21](../evidence/human-ratings.md#21--einfache-suche-und-agent-21-dezember-2026)). On 25 December two sentences of the commentary were missing in ten judged answers ([entry 40](../evidence/human-ratings.md#40--stichprobe-runde-2-25-dezember-2026)); they were added the same day.
- (-) The sheets are not the whole commentary: 35 sentences without a number are on none, all in sections no answer quotes ([second round](../evidence/2026-12-25-second-round-fixes.md#limits)). For one changed position, 1762.00, the commentary says nothing.
- (-) «Agent» was measured on the six prepared questions only, «Modell ordnet» on three of their answers.
- Revisit when a second pair of editions is to be answered.

*2026-12-28 (decided by Erhan): the first consequence above, "No sentence a model wrote reaches the reader on the product page", no longer holds. The page `/change-analyst` now shows how the system works, and on its stages «Entwurf» and «Prüfung» stand statements a model wrote: only those the release gate of [ADR-030](030-change-analyst-api.md) let through, only after the whole gate, as slate text on a surface labelled «KI-Text, kein Abrechnungswert», and never called an answer. The answer stays the one built by code: the stage «Antwort» shows an excerpt of it and nothing a model wrote, and the whole answer with every source stands under `/change-analyst/alle-aenderungen`, where the simple search stays the default. That run is the comparison arm's agent (`evidence_agent.py`), which starts with five passages, not the search way «Agent» (`agent_search.py`), which starts with ten. Entry 14 still says what such statements are worth: 35 of 71 that had passed every check were not fully supported in the author's reading. The view «Messung» says so on its page «Entwurf» ([evidence, in German](../evidence/2026-12-28-ai-engineering-console.md)).*

<!-- page-navigation-end:start -->

Previous: [ADR-036: Z4 answers are scored by four model judges and measured against one human reference sample](036-evaluation-data-and-judges.md) · [Contents](../index.md) · [Decision register](README.md) · Next: [Evidence records](../evidence/README.md)

<!-- page-navigation-end:end -->
