# Audit der Agent-Schleifen des Change Analyst nach Anthropics Leitfäden

*Nachtrag vom 23. Dezember 2026: B2, B3 und B8 sind behoben, B1 ist jetzt richtig beschrieben, siehe [am Ende der Seite](#nachtrag-vom-23-dezember-2026).*

**Ergebnis.** Der Vergleich des Codes mit Anthropics Leitfäden für Agent-Schleifen und Prompts ergab zehn Befunde: acht tragen
die Marke «eingefroren, Entscheid nötig», zwei die Marke «nicht eingefroren». Drei stehen zuerst, weil eine Grenze anders gilt
als beschrieben oder die Konsole etwas Falsches sagt: Ein zweiter Versuch beginnt mit neuer Zeit und neuen Suchen (B1), die
Konsole zeigt dann nur die Suchen des letzten Versuchs (B2), und «Kostengrenze erreicht» steht auch da, wo sie nicht erreicht
ist (B3). Keiner der drei Fälle ändert eine Tarifzahl oder eine gezeigte Aussage, und in den hier gelesenen Läufen der
Claude-Route trat keiner ein. Was der Leitfaden sonst verlangt, erfüllen beide Schleifen in den meisten Punkten.

| Nr. | Befund | Weg | Marke | Vorschlag |
|---|---|---|---|---|
| B1 | Zeit- und Suchgrenze gelten je Versuch, nicht je Frage | Vergleichsweg | eingefroren, Entscheid nötig | so lassen |
| B2 | Die Konsole zählt nur die Suchen des letzten Versuchs | Vergleichsweg | nicht eingefroren | ändern und neu messen |
| B3 | «Kostengrenze erreicht» auch aus anderen Gründen | Produktseite | nicht eingefroren | ändern und neu messen |
| B4 | «Nur die Passagen» gegen «nenne die amtliche Änderung» | Vergleichsweg | eingefroren, Entscheid nötig | so lassen |
| B5 | Der Prompt verlangt mehr Teile, als die Frage nennt | Produktseite | eingefroren, Entscheid nötig | ändern und neu messen |
| B6 | Die Werkzeugtexte sagen nicht, wie gesucht und gezählt wird | beide | eingefroren, Entscheid nötig | so lassen |
| B7 | «Noch eine Suche», obwohl keine mehr möglich ist | Vergleichsweg | eingefroren, Entscheid nötig | so lassen |
| B8 | Eine gescheiterte Suche sperrt ihre eigene Wiederholung | Produktseite | eingefroren, Entscheid nötig | ändern und neu messen |
| B9 | Die Denkstufe der Produktseite ist übernommen, nicht gemessen | Produktseite | eingefroren, Entscheid nötig | so lassen |
| B10 | Vier Grenzen, die das Modell nicht kennt | beide | eingefroren, Entscheid nötig | so lassen |

Die Vorschläge sind keine Entscheide. Es entscheidet Erhan.

## Was geprüft wurde und wie

**Frage.** Passen die beiden Schleifen, in denen ein Modell selbst nachsuchen darf, zu dem, was Anthropic für dieses Modell
empfiehlt? Und welche Änderung würde etwas berühren, womit schon gemessen wurde?

Eine Agent-Schleife ist Code, der ein Sprachmodell fragt, ein Werkzeug für das Modell ausführt, ihm das Ergebnis zurückgibt und
das wiederholt, bis das Modell aufhört oder eine Grenze greift. Längen misst man dabei in Tokens, kurzen Textstücken. Der Change Analyst
hat zwei solche Schleifen:

| | Produktseite `/change-analyst` | Vergleichsweg `/change-analyst/vergleichsarm` |
|---|---|---|
| Was das Modell tut | Es entscheidet, ob es im BAG-Kommentar noch einmal sucht (höchstens zweimal). In einem eigenen Aufruf darf es freigegebene Sätze ordnen. Es schreibt kein Wort der Seite. | Es sucht nach und schreibt die Antwort mit Zitaten. Gezeigt wird nur, was die Prüfungen danach bestätigen. |
| Code | `agent_search.py`, `evidence_order.py` | `evidence_agent.py`, `evidence_search.py`, `generation.py` |
| Gemessen mit | [72 Läufe vom 21. Dezember](2026-12-21-search-ways/README.md), [12 Antworten vom 20. Dezember](2026-12-20-agent-live/README.md) | dieselbe Schleife in [Phase 3](2026-11-21-phase3-E-comparison.md) und Phase 4 ([ADR-027](../adr/027-coverage-decision.md)). Der [Z4-Lauf](2026-12-11-z4-primary-run.md) nutzte ihre Texte in einer eigenen Schleife. |

Die Einstellungen beider Wege stehen in `analyst_api.py`. Dateinamen ohne Ordner liegen auf dieser Seite unter
`tools/commentary_rag/`.

- **Stand:** Commit `cbc1a8eb`, Zielmodell `claude-opus-5-5`, Claude-Route. Die lokale Route, die Prüfmodelle und der
  Extraktor waren nicht Teil des Audits.
- **Leitfäden:** `harness-audit.md` (SHA-256 `e624069ded89…`) und `prompt-audit.md` (`2fa469699843…`) aus dem Skill `claude-api`,
  der mit Claude Code 2.1.353 kommt, dazu der Abschnitt «Migrating to Claude Opus 5.5» aus `model-migration.md` (`8cab2dbdd0b7…`).
- **Prüfer:** ein Modell, `claude-opus-5-6` mit der Stufe `xhigh`, in einer Sitzung am 22. Dezember 2026. Niemand sonst hat das
  Audit geprüft. Nach dem Schreiben wurde jeder Befund noch einmal am Code gelesen, mit dem Ziel, ihn zu widerlegen.
- **Daten:** kein Lauf und kein Fragensatz, nur der Code und die gespeicherten Entwicklungsläufe. Einheit ist ein Befund.
  Etikett: **gelesen, kein Lauf**. B1, B2, B3, B7 und B8 sind zusätzlich in einem Wegwerf-Test mit nachgestelltem Anbieter
  nachgebaut, ohne Modell, ohne Netz und ohne Schlüssel.
- **Herkunft zuerst:** Vor dem Audit wurde aus Git, Kommentaren, ADRs und Evidenzseiten notiert, warum jede Grenze und Anweisung da
  ist. Der Leitfaden selbst liest in einem Git-Worktree keine Historie.

**Die zwei Marken.** «Eingefroren, Entscheid nötig» heisst: Die Änderung würde verändern, was das Modell erhält oder was einen Lauf
begrenzt, auf einem Weg, dessen Messung eine Seite dieses Repositorys berichtet. Das gilt auch, wenn kein Test es festhält.
«Nicht eingefroren» heisst: Jede Anfrage und jede Grenze bleiben, wie sie sind.

**Wiederholen.** In Claude Code 2.1.353, im Stammordner des Repositorys, mit diesen zwei Befehlen. Ein Modell kann beim nächsten Mal
andere Befunde nennen.

```text
/claude-api harness-audit tools/commentary_rag: agent_search.py, evidence_order.py, evidence_agent.py, evidence_search.py, generation.py und in analyst_api.py AGENT_BUDGET_S, CLAUDE_EFFORTS, _provider, _agent_run, _evidence_order, _agent_search. Zielmodell claude-opus-5-5. Nur Bericht.
/claude-api prompt-audit tools/commentary_rag: agent_search.py, evidence_order.py, evidence_agent.py, evidence_search.py, generation.py und in analyst_api.py AGENT_BUDGET_S, CLAUDE_EFFORTS, _provider, _agent_run, _evidence_order, _agent_search. Zielmodell claude-opus-5-5. Nur Bericht.
```

Die Zahlen zur Produktseite, die hier aus den gespeicherten Antworten gezählt sind, gibt dieser Befehl aus:

```bash
jq -s '[.[]|select(.way=="agent" and .route=="claude")|.agent]|{laeufe:length,ausgang:(group_by(.outcome)|map({(.[0].outcome):length})|add),aufrufe:([.[].steps[]]|length),ausgabe_min:([.[].steps[].output_tokens]|min),ausgabe_max:([.[].steps[].output_tokens]|max),eingabe_max:([.[].steps[].input_tokens]|max),dauer_max_ms:([.[].elapsed_ms]|max)}' docs/evidence/2026-12-21-search-ways/answers/S*.json
```

## Zuerst: wo eine Grenze oder eine Anzeige nicht stimmt

### B1: Zeit- und Suchgrenze gelten je Versuch, nicht je Frage

**Was heute geschieht.** Der Vergleichsweg fragt Claude mit der Denkstufe `high`. Verbraucht das Modell die ganze erlaubte Ausgabe mit
Nachdenken, fragt der Dienst dieselbe Frage noch einmal mit `low`. Dieser zweite Versuch beginnt mit neuen 600 Sekunden und mit
neuen zwei Suchen. Der Kommentar im Code nennt die 600 Sekunden eine Grenze für eine Frage, ebenso
[ADR-026](../adr/026-commentary-evidence-search.md). Der zweite Versuch kam später dazu (15. Dezember 2026, #179). Die Konsole
wartet 900 Sekunden, der Dienst kann bis zu zweimal 600 brauchen.

- `analyst_api.py:1359-1361`: `AGENT_BUDGET_S = ( 600.0 # the agent's deadline for one question (pinned with the product books) )`
- `analyst_api.py:1989`: `for effort in efforts:`
- `analyst_api.py:2007`: `budget_s=AGENT_BUDGET_S,`
- `analyst_api.py:2013`: `limits=limits,`
- `evidence_agent.py:1124-1125`: `started = clock() deadline = started + budget_s`
- `apps/tarifguard/app/api/analyst/[...path]/route.ts:168`: `const AGENT_TIMEOUT_MS = 900_000;`

**So lässt es sich sehen.** In `test_analyst_api.py:813` steht ein Test mit nachgestelltem Anbieter, der den zweiten Versuch auslöst. Lässt
man diesen Anbieter in jedem Versuch einmal suchen und die Uhr des Dienstes je Aufruf um 250 Sekunden vorrücken, dann nimmt der Dienst
nach 1000 Sekunden eine Antwort an. Mit 150 Sekunden je Aufruf und zwei Suchen je Versuch sind es 900 Sekunden und vier Suchen.

**Warum der Leitfaden das beanstandet.** Er sucht Grenzen, die nach einer Änderung nicht mehr begrenzen, was sie nennen (Gruppe H3).
**Zuversicht:** hoch, weil der Code seinem eigenen Kommentar widerspricht.

**Marke: eingefroren, Entscheid nötig.** Eine gemeinsame Grenze würde ändern, was einen Lauf begrenzt. Gehalten durch die Messungen
[vom 14. Dezember](2026-12-14-local-answer-input.md) (Schritt C2) und [vom 20. Dezember](2026-12-20-agent-live/README.md), die unter
der heutigen Regel liefen. Ein Test hält sie nicht fest: Der genannte prüft den zweiten Versuch, nicht die Zeit.

**Vorschlag: so lassen.** Der zweite Versuch soll eine verlorene Antwort retten, mit weniger Zeit könnte er das schlechter. In Schritt C2
antwortete Claude in 12 von 12 Läufen beim ersten Versuch, nach 18 bis 33 Sekunden. Die Grenze sollte aber überall «je Versuch» heissen;
für die Konsole siehe B2.

### B2: Die Konsole zählt nur die Suchen des letzten Versuchs

**Was heute geschieht.** Der Vergleichsweg sagt «höchstens zwei Suchen insgesamt» und listet darunter die Suchen des Modells. Gab es
zwei Versuche, stammt diese Liste nur aus dem letzten. Kosten und Aufrufe zeigt die Seite für beide. Der Satz ist vom 2. Dezember 2026,
also älter als der zweite Versuch.

- `analyst_api.py:2093-2095`: `for public, private in zip( result.record.get("searches", []), result.local.get("searches", []),`
- `apps/tarifguard/components/analyst/AgentPanel.tsx:157`: `(höchstens zwei Suchen insgesamt)`
- `apps/tarifguard/components/analyst/AgentPanel.tsx:291`: `Suchen des Modells: {run.searches.length}`

**So lässt es sich sehen.** Im selben Aufbau wie bei B1: Das Modell suchte zweimal, die Antwort des Dienstes nennt eine Suche und
eine verbleibende. Im Aufbau mit vier Suchen nennt sie zwei.

**Warum der Leitfaden das beanstandet.** Er verlangt, dass ein Neustart nicht verschwiegen wird, spricht dabei aber vom Modell und nicht
von der Person vor der Seite (Gruppe H4). **Zuversicht:** hoch, am Code belegt.

**Marke: nicht eingefroren.** Die Liste entsteht nach dem letzten Aufruf, der Satz steht nur in der Konsole. Keine Anfrage und
keine Grenze ändert sich.

**Vorschlag: ändern und neu messen.** Die Seite sollte «je Versuch» sagen und die Suchen aller Versuche zeigen. Neu zu messen ist kein
Modelllauf, ein Offline-Test mit zwei Versuchen genügt.

### B3: «Kostengrenze erreicht» auch aus anderen Gründen

**Was heute geschieht.** Die Produktseite meldet «Kostengrenze erreicht: kein weiterer Modellaufruf» in drei Fällen: wenn das Geld nicht
reicht, wenn die Kostenbücher beschädigt sind oder unter einer anderen Grenze eröffnet wurden, und wenn eine Anfrage mehr als 80 000
Eingabe-Tokens hätte. In den letzten beiden Fällen stimmt der Satz nicht. Dass kein Aufruf stattfindet, ist richtig. Der dritte Fall ist
mit den heutigen Daten fern: Die längste Eingabe in den 36 Aufrufen der 18 Claude-Läufe [vom 21. Dezember](2026-12-21-search-ways/README.md)
hatte 10 893 Tokens.

- `agent_search.py:486-487`: `if tokens > MAX_INPUT_TOKENS: return "budget", 0.0`
- `agent_search.py:489-490`: `if not books.reserve(run_id, step, reserved): return "budget", 0.0`
- `agent_search.py:62`: `"budget": "Kostengrenze erreicht: kein weiterer Modellaufruf",`
- `evidence_order.py:35`: `"budget": "Kostengrenze erreicht: feste Reihenfolge",`

**So lässt es sich sehen.** Den Dienst mit `TARIFHUB_ANALYST_LIMIT_USD=10` starten, einmal mit «Agent» fragen, dann mit demselben
Bücherordner und dem Wert 11 neu starten und wieder fragen. Ohne Modell: `agent_search.run` mit Büchern aufrufen, deren festgehaltene
Grenze 10 und deren eingestellte Grenze 11 ist. Beides endet mit «Kostengrenze erreicht», auch wenn fast nichts ausgegeben ist.

**Warum der Leitfaden das beanstandet.** Er bemängelt einen festen Satz für verschiedene Fehler (Gruppe H4), meint aber Meldungen an das
Modell. **Zuversicht:** hoch, am Code belegt.

**Marke: nicht eingefroren.** Der Satz entsteht, bevor etwas gesendet wird. Auch kein gelesener Lauf endete so: Von den 18 Claude-Läufen
vom 21. Dezember endeten 10 mit gebrauchten Suchaufträgen und 8, weil das Modell aufhörte.

**Vorschlag: ändern und neu messen.** Je Grund ein eigener Satz, in Dienst und Konsole. Neu zu messen ist kein Modelllauf. Die
Offline-Tests, die heute in allen Fällen denselben Status erwarten, wären anzupassen (`test_agent_search.py:370` und `:394`).

## Die übrigen Befunde

### B4: «Nur die Passagen» gegen «nenne die amtliche Änderung»

**Was heute geschieht.** Auf dem Vergleichsweg erhält das Modell zwei Texte zusammen. Der ältere (November) sagt, es dürfe nur die
mitgeschickten Kommentarstellen verwenden. Der jüngere (Dezember) steht neben der Frage und gibt ihm geprüfte amtliche Angaben, die
ausdrücklich keine Passagen sind. Ändern sich Taxpunkte, sagt er auch, mit welchem Satz das Modell sie nennen soll und dass die
Zitierung leer bleiben darf. Ändert sich nur ein Wortlaut, fehlt eine solche Regel.

- `generation.py:71-72`: `- Use only the passages inside <passagen>. Do not add knowledge from elsewhere, from other editions or from memory.`
- `product_evidence.py:933-934`: `Verifizierte Angaben des Briefs (deterministisch aus den amtlichen Dokumenten geprüft; sie sind keine Passagen und werden nicht zitiert):`
- `product_evidence.py:840`: `Nenne die amtliche Änderung einer Position genau mit ihrem Satz in fester Form, als eigene`
- `product_evidence.py:842-843`: `nennt ihn keine, lass die Zitierung leer.`
- `analyst_api.py:1970`: `question=f"{question}\n\n{facts}",`

**Warum der Leitfaden das beanstandet.** Zwei Regeln zum selben Punkt, von denen keine die andere als Ausnahme nennt. Neuere Modelle
halten sich dann oft an die vorsichtigere (Gruppe 2). **Zuversicht:** hoch.

**Marke: eingefroren, Entscheid nötig.** Den älteren Text hält `test_coverage_condition.py` mit einem Hash fest, er stand in den Messungen
der Phasen 2 bis 4 und in Z4. Den jüngeren hält `test_source_place.py:278`, gemessen am [16. Dezember](2026-12-16-facts-guard.md).

**Vorschlag: so lassen.** Für Taxpunkte ist der Widerspruch geklärt: Claude nannte die Änderung in 12 von 12 Läufen in der Form, die der
Code bestätigt ([Regel R2](2026-12-16-facts-guard.md)). Für den Wortlaut gibt es einen bekannten offenen Punkt: Die Antworten zu 1012.00 und
1745.00 nennen das geänderte Referenzdatum nicht, je 1 von 1 auf beiden Routen ([20. Dezember, Punkt a](2026-12-20-agent-live/README.md)). Ob
der Widerspruch der Grund ist, zeigt das Audit nicht. Die Produktseite zeigt beide Wortlaute.

### B5: Der Prompt verlangt mehr Teile, als die Frage nennt

**Was heute geschieht.** Der Prompt der Produktseite sagt dem Modell, es solle nachsuchen, wenn die Passagen nicht jeden Teil der Frage
abdecken, und zählt fünf Teile auf. Die Frage selbst verlangt keine Vorgeschichte, und bei einer einzelnen Position gibt es keinen
Zusammenhang zwischen Positionen. Der Prompt sagt auch nicht, dass der Kommentar zu einem Teil nichts enthalten kann.

- `agent_search.py:97-99`: `If these passages do not cover every part of the question (the change of each position, its reason, its entry into force, how the positions are connected, what came before), search with the tool search_commentary for what is missing.`
- `change_brief.py:1408-1409`: `Erkläre den dokumentierten Zusammenhang und zeige Belege, Gültigkeit und offene Prüfpunkte.`

Dass der Agent oft unnötig nachsucht, ist bekannt und nicht neu: auf der Claude-Route 16 von 28 Nachsuchen, lokal 18 von 33
([21. Dezember](2026-12-21-search-ways/README.md)). Neu ist die mögliche Ursache im Text. In 9 von 9 Claude-Läufen ohne Lücke suchte das
Modell trotzdem, und in denselben neun Läufen meldet die Belegantwort «Keine freigegebene Vorgeschichte vorhanden». Ein Beweis ist
das nicht: Womit das Modell suchte, ist nicht gespeichert, und es suchte auch in 9 von 9 Läufen mit Lücke.

**Warum der Leitfaden das beanstandet.** Neuere Modelle nehmen eine Aufzählung wörtlich, darum soll ein Prompt das Ziel beschreiben und
nicht mehr verlangen als die Aufgabe (Gruppe 1c). **Zuversicht:** mittel.

**Marke: eingefroren, Entscheid nötig.** Gehalten durch `docs/evidence/2026-12-21-search-ways/scripts/recount.py`, das bei einem anderen
Prompt mit «Changed measurement input» abbricht, und durch die Läufe vom 20. und 21. Dezember.

**Vorschlag: ändern und neu messen,** aber erst, wenn der Agent mehr sein soll als eine Wahl neben der einfachen Suche. Heute ändert
er keine Antwort. Neu zu messen wären die 36 Agent-Läufe vom 21. Dezember, 18 je Route, weil beide Routen denselben Prompt erhalten.

### B6: Die Werkzeugtexte sagen nicht, wie gesucht und gezählt wird

**Was heute geschieht.** Das Modell erfährt, dass sein Werkzeug den Kommentar durchsucht, aber nicht, dass Wörter und Bedeutung zusammen
gewertet werden. Auf dem Vergleichsweg muss es zusätzlich angeben, was ihm fehlt (`seeking`). Der Code hält das fest, sucht aber
nur mit den Suchwörtern. Auf der Produktseite steht nirgends, dass ein abgelehnter oder gescheiterter Auftrag eine der zwei Suchen
verbraucht, und nicht, dass das Modell das Ergebnis seiner letzten erlaubten Suche nicht mehr erhält.

- `agent_search.py:523-525`: `Search the selected editions of the BAG commentary. A search ranks the commentary`
- `agent_search.py:760-761`: `if len(runs) - 1 >= settings.max_searches: return finish("searches_used")`
- `evidence_agent.py:838`: `What the passages received so far do not state; at most`
- `evidence_search.py:114`: `ranking = retriever.rank(arguments["query"], method=METHOD, editions=editions)`

**Warum der Leitfaden das beanstandet.** Eine Werkzeugbeschreibung soll genau sagen, was das Werkzeug tut, was jede Angabe bewirkt und was
nicht zurückkommt (Gruppe 3). **Zuversicht:** mittel.

**Marke: eingefroren, Entscheid nötig.** Das Werkzeug des Vergleichswegs hält `test_coverage_condition.py` mit einem Hash fest. Das der
Produktseite hält kein Hash, aber die Läufe [vom 20.](2026-12-20-agent-live/README.md) und
[21. Dezember](2026-12-21-search-ways/README.md) entstanden damit.

**Vorschlag: so lassen.** Ein Zeichen, dass Claude das Werkzeug missversteht, fand sich nicht: In den acht gespeicherten Suchaufträgen
[vom 13. Dezember](2026-12-13-demo-claude-runs.md) standen Positionsnummer und Fachwörter 8 von 8 Mal im Suchfeld. Auf der Produktseite liefen
28 von 28 Aufträgen der Claude-Läufe vom 21. Dezember, keiner wurde abgelehnt.

### B7: «Noch eine Suche», obwohl keine mehr möglich ist

**Was heute geschieht.** Auf dem Vergleichsweg darf das Modell höchstens zweimal suchen und höchstens zehn Passagen erhalten. Es beginnt mit
bis zu fünf, und eine Suche bringt bis zu fünf neue. Nach einer vollen Suche ist der Platz aufgebraucht, und der Code bietet das Werkzeug nicht
mehr an. Das Suchergebnis meldet dem Modell trotzdem eine verbleibende Suche, neben null verbleibenden Passagen.

- `evidence_agent.py:828-829`: `a question may have at most {limits.max_rounds} searches and {limits.max_passages} passages in all.`
- `evidence_search.py:136-137`: `verbleibende_suchen="{record["rounds_left"]}" verbleibende_passagen="{record["passages_left"]}"`
- `evidence_agent.py:1231-1233`: `searching = (chosen.search and call < chosen.calls and state.rounds_used < limits.max_rounds and len(state.supplied) < limits.max_passages)`

Der Fall ist die Regel: Auf der Claude-Route füllte die erste Suche den Platz in 8 von 8 Läufen
[vom 13. Dezember](2026-12-13-demo-claude-runs.md) und in 6 von 6 Agent-Läufen der [Phase 3](2026-11-21-phase3-E-comparison.md). Für die
Messungen im November hält [ADR-026](../adr/026-commentary-evidence-search.md) fest, dass kein Lauf eine zweite Suche machte.

**Warum der Leitfaden das beanstandet.** Das Modell soll nichts gesagt bekommen, was der Code anders handhabt (Gruppe H4).
**Zuversicht:** mittel.

**Marke: eingefroren, Entscheid nötig.** Gehalten durch `test_coverage_condition.py`, das ganze Anfragen samt Suchergebnis vergleicht, und
durch die eingefrorenen Bedingungen der Phase 4 (`phase4/conditions.md`).

**Vorschlag: so lassen.** Nach einer vollen Suche kann das Modell nur noch antworten, der falsche Rest ändert daran nichts. Wer die Seite
liest, sollte wissen, dass «höchstens zwei Suchen» in der Praxis meist eine ist.

### B8: Eine gescheiterte Suche sperrt ihre eigene Wiederholung

**Was heute geschieht.** Auf der Produktseite merkt sich der Code einen Suchauftrag, bevor er ihn ausführt. Scheitert die Suche technisch und
versucht das Modell dieselben Wörter noch einmal, lehnt der Code das als Wiederholung ab, obwohl nie etwas gesucht wurde. Beide Suchen sind dann
verbraucht. Auf dem Vergleichsweg ist es umgekehrt entschieden und getestet: Eine gescheiterte Suche darf wiederholt werden
(`test_evidence_search.py:304`).

- `agent_search.py:796-797`: `if key in searched: return "refused_repeat", None, "Search refused: this search repeats an earlier one."`
- `agent_search.py:798-799`: `searched.add(key) try:`
- `agent_search.py:802`: `return "tool_error", None, "Search failed: this search could not be run and returned no passages."`

**Warum der Leitfaden das beanstandet.** Ein Fehler soll dem Modell einen Weg lassen, sich zu erholen (Gruppe H4). **Zuversicht:** mittel.

**Marke: eingefroren, Entscheid nötig.** Nach einem Fehler erhielte das Modell ein anderes Ergebnis. Kein Test und kein Hash hält das fest,
aber die Läufe [vom 20.](2026-12-20-agent-live/README.md) und [21. Dezember](2026-12-21-search-ways/README.md) entstanden mit diesem Code.

**Vorschlag: ändern und neu messen.** Der Aufwand ist klein. Kein gespeicherter Lauf erreichte die Stelle: Am 21. Dezember liefen
28 von 28 Suchen auf der Claude-Route und 33 von 33 lokal, am 20. Dezember 8 von 8 auf beiden Routen zusammen. Darum genügt
für den geänderten Zweig ein Offline-Test wie der des Vergleichswegs.

### B9: Die Denkstufe der Produktseite ist übernommen, nicht gemessen

**Was heute geschieht.** Eine Stufe (`effort`) steuert, wie viel Claude nachdenkt. Die Produktseite verwendet für Suchentscheid und
Reihenfolge dieselbe Stufe `high` wie der Vergleichsweg. Dort ist sie begründet: Mit `max` ging in 3 von 6 Läufen die Antwort verloren, mit
`high` in 0 von 12 ([14. Dezember](2026-12-14-local-answer-input.md)). Für die kleineren Aufgaben der Produktseite wurde keine andere Stufe
verglichen.

- `analyst_api.py:1368`: `CLAUDE_EFFORTS = ("high", "low")`
- `analyst_api.py:1366`: `the documented floor for intelligence-sensitive work`
- `analyst_api.py:3243`: `effort=config.effort if route == "claude" else None,`

**Warum der Leitfaden das beanstandet.** Eine Stufe soll je Aufgabe gemessen werden (Gruppe H3). Für `claude-opus-5-5` nennt er `medium` als
Voreinstellung und als Ausgangspunkt. **Zuversicht:** mittel. Einen neuen Wert schlägt er ausdrücklich nicht vor.

**Marke: eingefroren, Entscheid nötig.** Gehalten durch die Messungen vom 20. und 21. Dezember, die `high` im Messplan nennen, und durch
einen Verhaltenstest (`test_analyst_api.py:827`).

**Vorschlag: so lassen.** Viel zu gewinnen ist nicht: Die 36 Aufrufe der 18 Claude-Läufe [vom 21. Dezember](2026-12-21-search-ways/README.md)
schrieben je 7 bis 411 Ausgabe-Tokens, zusammen 7651. Das sind rund USD 0.15 von USD 1.29.

### B10: Vier Grenzen, die das Modell nicht kennt

**Was heute geschieht.** Beide Schleifen enden auch an einer Zeitgrenze (600 Sekunden), an der Länge der Ausgabe (32 000 Tokens je Aufruf), an
der Länge der Eingabe (80 000) und an der Kostengrenze. Keine davon steht in einem Prompt, einer Werkzeugbeschreibung oder einem Suchergebnis.
Bekannt ist dem Modell nur die Zahl der Suchen, auf dem Vergleichsweg auch die der Passagen. Die Anfragen laufen ohne Streaming, eine
Antwort kommt also ganz oder gar nicht.

- `analyst_api.py:1359-1361`: `AGENT_BUDGET_S = ( 600.0 # the agent's deadline for one question (pinned with the product books) )`
- `generation.py:93`: `max_tokens: int = 32_000`
- `evidence_agent.py:145`: `MAX_INPUT_TOKENS = 80_000`
- `agent_search.py:697`: `reply = send(body, min(settings.timeout_s, left))`

**Warum der Leitfaden das beanstandet.** Ein Modell kann nicht mit einer Grenze planen, die es nicht sieht (Gruppe H3). Er verlangt zuerst
eine Messung und nennt das Zeigen der Grenze als Änderung, die zu prüfen wäre. **Zuversicht:** mittel.

**Marke: eingefroren, Entscheid nötig.** Eine gezeigte Grenze ändert, was das Modell erhält. Gehalten durch `recount.py` für den Prompt der
Produktseite und durch `test_coverage_condition.py` für den Vergleichsweg.

**Vorschlag: so lassen.** Mit der heutigen Denkstufe kam kein gelesener Claude-Lauf einer Grenze nahe. Auf der Produktseite dauerte der längste
der 18 Agent-Läufe [vom 21. Dezember](2026-12-21-search-ways/README.md) 9.3 Sekunden. Auf dem Vergleichsweg brauchte der längere der beiden Läufe
[vom 20. Dezember](2026-12-20-agent-live/README.md) 62.6 Sekunden samt Prüfmodellen, seine Antwort hatte
[4172 Ausgabe-Tokens](2026-12-20-agent-live/stored/runs/V02.json). Bekannt ist, dass mit der früheren Stufe `max` Antworten beim Nachdenken
verloren gingen (B9).

## Was geprüft wurde und richtig ist

- **Grenzen stehen im Code, nicht im Prompt.** Zahl der Suchen, Fassungen, Länge der Suchwörter und Wiederholungen prüft der Code
  (`agent_search.py:776-797`, `evidence_search.py:69-92`). Das Modell kann sie nicht übergehen.
- **Das Gespräch wächst nur am Ende.** Jede Antwort des Modells geht unverändert zurück, samt ihren Denkblöcken (`agent_search.py:754`,
  `evidence_agent.py:1365`). Für `claude-opus-5-5` ist das Pflicht, weil Denkblöcke an ihr Gespräch gebunden sind.
- **Nichts, was das Modell ablehnt.** Keine erzwungene Werkzeugwahl, kein festes Denkbudget, keine Temperatur
  (`agent_search.py:680-681`, `evidence_agent.py:1236-1237`).
- **Fremder Text bleibt Daten.** Die Prompts nennen Passagen nicht vertrauenswürdig, der Code maskiert sie (`generation.py:176`). Die Schranke
  dahinter ist baulich: ein einziges Werkzeug, das nur liest.
- **Abbrüche haben eigene Namen.** Ablehnung, abgeschnittene Antwort, Zeitgrenze und falsches Modell sind eigene Ausgänge und
  gelten nie als Antwort (`agent_search.py:738-746`, `evidence_agent.py:1345-1350`).
- **Jeder Aufruf ist verbucht,** mit Tokens und Kosten, bevor der nächste folgt (`agent_search.py:714`, `evidence_agent.py:1328`).
- **Kein altes Gerüst.** Die Suchmuster der Leitfäden nach Planungswerkzeugen, Unteragenten, Aufforderungen zur Selbstkontrolle,
  Zwischenberichten, eingestreuten Erinnerungen, Grossbuchstaben-Befehlen und «denke Schritt für Schritt» fanden in den fünf Dateien
  der Schleifen 0 Stellen.
- **Der Werkzeugname im Prompt bleibt.** Sonst rät der Leitfaden davon ab, für dieses Modell empfiehlt er es, weil ein Aufruf nicht
  erzwungen werden kann.
- **Die Deckungsprüfung der Phase 4** (`COVERAGE_*` in `evidence_agent.py`) ist sehr schrittweise formuliert. Sie war der Gegenstand eines
  abgeschlossenen Versuchs, das Produkt verwendet sie nicht ([ADR-027](../adr/027-coverage-decision.md)).

**Fallen gelassen,** je mit Grund:

- Kein Ersatzmodell bei einer Ablehnung: [ADR-025](../adr/025-commentary-retrieval.md) schliesst es aus.
- Kein Zwischenspeicher für Prompts: Der Leitfaden rügt zerstörte Zwischenspeicher, nicht fehlende, und ADR-026 hält den Verzicht fest.
- «Nur das JSON-Objekt» im Prompt der Reihenfolge, obwohl ein Schema es erzwingt: doppelt, aber ohne Widerspruch, und die lokale Route
  erhält denselben Text.
- Pflichtangabe `seeking` als verlangtes Nachdenken: Sie nennt eine Lücke, keinen Gedankengang.

## Grenzen und Ausblick

Am 22. Dezember 2026 verglich ein Sprachmodell den Code der beiden Agent-Schleifen des Change Analyst mit Anthropics Leitfäden
für Agent-Schleifen und Prompts; es las nur und liess kein Modell der Anwendung laufen. Das Audit zeigt darum, wo Texte, Grenzen
und Code nicht zusammenpassen, aber nicht, wie sich das auf Antworten auswirkt; es gilt nur für die Claude-Route, stammt von
einem einzigen Prüfer, und die Suchwörter des Modells auf der Produktseite sind absichtlich nicht gespeichert. Auf der
Produktseite entscheidet das Modell nur, ob und womit es im Kommentar des BAG noch einmal sucht; es kennt die Höchstzahl von
zwei Suchen, erfährt aber nicht, dass auch ein abgelehnter Auftrag zählt und dass es das Ergebnis der letzten Suche nicht mehr
sieht. Auf dem Vergleichsweg, wo das Modell die Antwort schreibt, meldet ihm jedes Suchergebnis die verbleibenden Suchen und
Passagen, doch nach einer vollen Suche ist der Platz für Passagen aufgebraucht und eine zweite Suche nicht mehr möglich. Geht
dort eine Antwort beim Nachdenken verloren, beginnt ein zweiter Versuch mit neuer Zeit und neuen Suchen, die Grenzen gelten also
je Versuch und nicht je Frage. Zwei Ideen blieben bewusst liegen, weil sie ändern, was das Modell sieht: Keine der beiden
Schleifen zeigt ihm verbleibende Zeit oder verbleibendes Budget, und keine gibt ihm ein Werkzeug, um ein Problem zu melden; auf
dem Vergleichsweg kann es fehlende Belege nennen, auf der Produktseite liest niemand seinen Text. Der Leitfaden rät, solche
Grenzen zuerst zu messen, und kein gelesener Lauf mit der heutigen Einstellung kam ihnen nahe; ein Meldewerkzeug schlägt er nur
für unbeaufsichtigte Läufe vor, hier wartet eine Person auf die Antwort. Geändert wurde nichts, weil fast jede Änderung an
Texten, Werkzeug oder Grenzen das verändert, womit die berichteten Messungen entstanden. Eine Änderung am Suchentscheid der
Produktseite bräuchte die 36 Agent-Läufe vom 21. Dezember 2026 auf beiden Routen erneut, eine am Vergleichsweg neue Läufe mit
einer Beurteilung jeder Aussage, und für mehr als die vorbereiteten Entwicklungsfragen bräuchte es neue Fragen. Ob eine solche
Änderung etwas verbessert, ist offen.

## Nachtrag vom 23. Dezember 2026

Erhan hat entschieden: B2, B3 und B8 werden behoben, B1 wird richtig beschrieben, die übrigen sechs Befunde bleiben, wie sie sind.
Geändert wurde das im Pull Request #254. Der Stand davor, auf dem die neuen Tests zu B2, B3 und B8
scheitern, ist Commit `9e61ad89`. Der Text oben bleibt, seine Codestellen nennen weiterhin Commit `cbc1a8eb`. Etikett: **Offline-Test, kein Lauf**. Den Anbieter spielt ein nachgestelltes Programm, ohne
Modell, ohne Netz und ohne Schlüssel. Dateinamen ohne Ordner liegen unter `tools/commentary_rag/`.

**B1: beschrieben, nicht geändert.** Zeit- und Suchgrenze gelten weiterhin je Versuch. Der Kommentar bei `AGENT_BUDGET_S` sagt das jetzt,
und ein Nachtrag in [ADR-026](../adr/026-commentary-evidence-search.md) nennt, was es für eine Frage höchstens bedeutet: zwei
Zeitgrenzen von je 600 Sekunden, vier Suchen, sechs Aufrufe des Modells.

- Test: `test_the_deadline_and_the_two_searches_hold_for_each_attempt_and_not_for_the_question` in `test_analyst_api.py` hält das
  Verhalten fest. Mit einer nachgestellten Uhr nimmt der Dienst nach 800 und nach 900 Sekunden eine Antwort an, im zweiten Fall
  nach vier Suchen. Ein zweiter Versuch, der allein mehr als 600 Sekunden braucht, endet ohne Antwort.
- Es bleibt: Die Konsole wartet 900 Sekunden. Käme die Antwort des zweiten Versuchs später, wären ihre Aufrufe verbucht, zu sehen
  wäre sie nicht. Das folgt aus dem Code, ein Test dazu lief nicht.

**B2: behoben.** Die Antwort des Dienstes, die Laufdatei und das technische Protokoll (Trace) zählen die Suchen des Modells über alle
Versuche und nennen zu jeder Suche den Versuch. Die Seite sagt «höchstens zwei Suchen je Versuch», zeigt die Summe und führt die
Suchwörter unter ihrem Versuch auf, auch wenn ein Versuch keine Suche verlangte.

- Test: `test_the_searches_of_every_attempt_are_counted_once_and_named_by_their_attempt` in `test_analyst_api.py`, für 1 und 0, 1 und 1,
  2 und 2 Suchen und für 1 und 1 neben einer Nachsuche des Dienstes. Dieselben Fälle prüft
  `apps/tarifguard/tests/unit/agent-claude-route.test.tsx` auf der Seite, dazu ein Testlauf im Browser
  (`apps/tarifguard/e2e/claude-route.spec.ts`).
- Es bleibt: Was ein verlorener Versuch fand, erhielt der nächste nicht. Die gezeigten Passagen sind darum die des letzten Versuchs.
  Ein Lauf mit einem Versuch liest sich wie vorher. Die gespeicherten Läufe zeigen, was sie an ihrem Tag zeigten: Für die vier Läufe des
  Vergleichswegs vom 20. Dezember (V01 bis V04) ist der erzeugte Seiteninhalt vor und nach der Änderung Zeichen für Zeichen gleich.

**B3: behoben.** Jeder Grund hat einen eigenen Satz, im Dienst und in der Konsole. Beim Ordnen der Sätze endet er mit «feste Reihenfolge»
statt «kein weiterer Modellaufruf».

| Grund | Satz beim Suchentscheid | Gilt als |
|---|---|---|
| Das Geld reicht nicht | «Kostengrenze erreicht: kein weiterer Modellaufruf» | kein technischer Fehler |
| Die Kostenbücher gelten für eine andere Grenze | «Kostengrenze geändert, die Kostenbücher gelten noch für die alte: kein weiterer Modellaufruf» | technischer Fehler |
| Die Kostenbücher sind nicht lesbar oder beschädigt | «Kostenbücher nicht lesbar: kein weiterer Modellaufruf» | technischer Fehler |
| Die Anfrage hat mehr als 80 000 Eingabe-Tokens | «Anfrage zu lang: kein weiterer Modellaufruf» | kein technischer Fehler |

- Test: `test_each_reason_a_model_step_is_not_admitted_is_named_and_nothing_is_sent_or_booked` in `test_agent_route.py`, für beide Schritte und
  auf jeder Route, auf der es den Grund gibt. Auf der lokalen Route kostet nichts und wird nichts gezählt, darum gibt es dort nur die
  beiden Gründe der Bücher. Dass Dienst und Konsole dieselben Listen haben, prüft
  `test_the_console_holds_the_same_codes_texts_and_technical_flags` in `test_evidence_order.py`.
- Es bleibt: Wie vorher wird in keinem der vier Fälle das Modell gefragt oder etwas verbucht. Treffen mehrere Gründe zu, nennt die Seite nur den
  zuerst geprüften: Länge, Lesbarkeit der Bücher, deren Grenze, Geld. Ein Lauf vom 20. oder 21. Dezember behält seine alten Texte.

**B8: behoben.** Der Code merkt sich eine Suche erst, wenn sie gelaufen ist. Scheitert sie, darf das Modell dieselben Wörter noch einmal
verlangen. Die gescheiterte Suche verbraucht weiterhin einen der zwei Aufträge.

- Test: `test_a_search_that_failed_may_be_asked_for_again_and_used_up_a_request` in `test_agent_search.py`. Nach einem Fehler läuft dieselbe
  Suche, zwei Fehler ergeben zweimal «Fehler», und eine Suche, die lief, wird bei Wiederholung weiterhin abgelehnt.
- Keine neue Messung: Anders ist nur, was mit einer Suche geschieht, die das Modell nach einem Fehler noch einmal verlangt, und keine
  gespeicherte Suche scheiterte. Am [21. Dezember](2026-12-21-search-ways/README.md) liefen 28 von 28 Suchen der Claude-Route und
  33 von 33 lokal, am [20. Dezember](2026-12-20-agent-live/README.md) 8 von 8 auf beiden Routen zusammen. Auch nach einem Fehler erhält das
  Modell nichts anderes als vorher: Die Wiederholung ist sein zweiter und letzter Auftrag, danach wird es nicht mehr gefragt. In acht
  nachgestellten Läufen, zwei davon mit gescheiterter Suche, sind die Anfragen an das Modell vor und nach der Änderung Byte für Byte
  gleich, und das [Nachzählen vom 21. Dezember](2026-12-21-search-ways/scripts/recount.py) gibt dasselbe aus wie vorher.
- Es bleibt: Ob ein Modell eine gescheiterte Suche tatsächlich wiederholt, ist nicht gemessen.

**B4, B5, B6, B7, B9 und B10:** unverändert, so entschieden von Erhan.

Die Tests des Dienstes laufen im Stammordner des Repositorys mit diesem Befehl:

```bash
scripts/analyst python -m pytest tools/commentary_rag/test_analyst_api.py tools/commentary_rag/test_agent_route.py tools/commentary_rag/test_agent_search.py tools/commentary_rag/test_evidence_order.py -q
```

*Nachtrag vom 29. Dezember 2026:* Was bei B1 offen blieb, ist behoben. Eine Frage endet jetzt 870 Sekunden nach ihrem Eingang, Warten, beide Versuche und
Prüfung zusammen. Der erste Versuch behält seine 600 Sekunden, der zweite bekommt den Rest. Entscheid von Erhan am 28. Dezember
([ADR-026](../adr/026-commentary-evidence-search.md), Notiz vom 29. Dezember). Der Test bei B1 heisst jetzt
`test_one_deadline_holds_for_the_whole_question_and_the_two_searches_for_each_attempt`.
