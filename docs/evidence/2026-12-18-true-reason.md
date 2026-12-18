# 2026-12-18: every reason for a withheld statement is true, and an explanation is read by its clauses (#207, #211)

**Outcome.** A reader who sees why a statement was not taken over now reads what the check established, and nothing more. The
gate no longer says «Widerspricht den amtlichen Belegen» where the code only failed to confirm a statement: the true statement of
the LIVE run `ca-20261217T175859Z-ac1ebe75` on 1012.00 and 1745.00 (statement 2) stays withheld, now with «Das Datum 01.02.2022
steht in keiner der zitierten Passagen», which the code checked against every cited passage with its header. A judge's verdict
is worded as a judgment, a check of the code as what it could or could not confirm. And an explanation is read by its clauses:
a position named only in a fronted clause, a relative clause or a preposed reason phrase is no longer taken for the thing
explained, so the sentence of #211 and its ten known variants are withheld after the cut of 4700.00. The change only rewords
reasons and withholds more. Over every recorded and LIVE decision it releases nothing new and withholds nothing that was
released; 1560 occurrences change only their cause name or their reason.

Labels on this page: **REPLAY** is a recorded answer read back through the gate offline, with the verdicts recorded when it ran.
**Constructed** is an offline regression written for this ticket (#211 has no recorded instance). **LIVE** is a paid run of this
session. No model is called in REPLAY or constructed evidence. Gate version `answer-gate/6`; base of every comparison `5f8424f`.

## Root causes (confirmed on `5f8424f`)

- **#207.** `product_evidence._date_check` reads «die Version mit Gültigkeit ab 01.02.2026» as the change's effective date and
  withholds the statement with kind `validity_date`. That kind was missing from `answer_gate.KINDS`, and `_decide` gave every
  unknown kind the cause `contradicts_brief` («Widerspricht den amtlichen Belegen»). The same default covered eight more kinds
  (`change`, `relationship`, `reason`, `validity`, `mention`, `value`, `single_value`, `position_status`). None of these rules
  proves a contradiction: each fires on a true statement (matrix below). The date reading itself is not changed here (#212).
- **#211.** `attribution.read` took, for «begründet», the text from the start of the sentence to the verb as the thing
  explained, so a position named only in a fronted «Während ...» clause became the subject. A «wegen» phrase consumed the rest
  of the sentence before «begründet» was read. `product_evidence._foreign_reason` read the fronted clause too and withheld a
  sentence with the false reason `citation_unrelated`; with «der Grund» instead of «die Begründung» the same sentence was shown.

## The rules

**Reasons (B).** Every kind `product_evidence.verify` and `claim_verifier` can withhold with is mapped by name
(`answer_gate.KINDS`); a test reads the kinds from the code and fails on one without a cause, and an unknown kind raises in tests
and is withheld as `brief_unconfirmed` in production. The nine kinds above go to `brief_unconfirmed`: «Die Prüfung konnte diese
Angabe anhand der amtlichen Belege nicht bestätigen». `contradicts_brief` is retired (`answer_gate.RETIRED`), readable in
earlier records, grouped with `brief_unconfirmed` in `judge_v2.GROUPS`, and the reports read it under its new name.

Per statement the run record keeps four things apart: the kind the check found (`kind`), the cause the gate decided (`cause`),
the reporting group, and the reason a reader sees with its basis (`basis`). The reason is chosen after the release decision and
cannot change it. A more specific reason is shown only where it is established:

| Basis | When | Example |
| --- | --- | --- |
| `absent` | every cited passage is resolved and read whole, header included, and the exact token stands in none; a position named in the passages by its commentary name and a whole number of one or two digits are never called absent | «Das Datum 01.02.2022 steht in keiner der zitierten Passagen» |
| `cause` | otherwise: the cause's own reason, for the number check with the tokens it could not confirm | «Die Zahlenprüfung konnte diese Angabe in den zitierten Passagen nicht bestätigen: 2.2» |
| `neutral` | an attribution veto whose specific reason the corrected reading cannot establish in the final visible context | «Die Prüfung konnte die Begründung keiner Position sicher zuordnen» |
| `address` | a statement that names a page or section the cited passages are not on | «Die Aussage nennt Seite 25, die zitierten Passagen stehen auf Seite 6» |

The «missing» result of the number guard is not taken as proof of absence: it reports «2.2» missing from a passage that begins
«2.2 Positionen ...», because it excludes section numbers by design. A number of a position's form is called a position only
where the guard read it as one: «CHF 1368.00» is «Die Zahl 1368.00». The judges' reasons are worded as judgments («Kein
Prüfmodell hat die Aussage mit der erforderlichen Sicherheit bestätigt», «Nicht alle Prüfmodelle ...», «Mindestens ein
Prüfmodell bewertet ...», «Das zweite Prüfmodell bewertet ...»). The summary reads «N von M Aussagen des Modells geprüft und
übernommen»; the hints on missing evidence «N Hinweise des Modells auf fehlende Belege wurden nicht übernommen»; an empty
answer «Keine Aussage wurde übernommen.»; a second check without a usable result «Die zweite Prüfung lieferte kein verwertbares
Ergebnis.», and its notice says of a quote that did not hold «die Prüfung der zitierten Textstellen war nicht vollständig
erfolgreich»; a source check whose every call failed or was refused «Die Quellenprüfung lieferte kein verwertbares Urteil». The
console's headline reads «Jede übernommene Aussage ist bestätigt; bei jeder steht, von wem.»: the code may confirm a statement the
judges did not, so not every check passed on each. The console's legend says the same (presentation only). The full table is in the
[agent docs](../agents/change-analyst.md).

**Attribution (C).** The reading of `answer-gate/5` runs first, unchanged. Over what it left shown, a corrected reading
(`attribution.resolve`, shared by the attribution and by the reason of the earlier veto) withholds more, and both run again over
what remains until a round withholds nothing, at most n + 1 rounds (`attribution.withheld`); no round shows what an earlier one
withheld, and no model is called again.

- A position named only in a fronted subordinate clause (während, obwohl, obgleich, sobald, nachdem, wenn, als with the verb at
  the end, also behind its participle, indem, sofern, wobei, wohingegen, and a fronted weil or da), in a relative clause (also
  before a capitalised noun where its verb ends it) or in a preposed reason phrase («Mit dem Mehraufwand ...», «wegen ...») is
  not the thing explained.
- For «begründet» every object it explains counts: the one before the verb and those behind it, coordinated ones included. An
  evidence phrase («unter Verweis auf», «mit ...», «damit, dass ...») never is; one ends before an accusative object («mit dem
  Mehraufwand eine Kürzung», «... bei 1368.00 die Kürzung»). For the reason nouns the explained object is the one their phrase
  names, else the one before them.
- A reason phrase or noun never reaches into a later predicate of its own: a main clause behind «, und ...», or a coordinated
  stretch with a verb of its own («1368.00 steigt wegen A und die Auftragstaxe sinkt wegen B»). Such a predicate is read on its
  own, and an object before it in the sentence is not its object.
- An explicit subject of the main clause decides. A subject borrowed by «dies», «dafür» or «diese Kürzung» is unclear where a
  discarded referent conflicts with it (a fronted weil or da clause included), and where a withheld statement before it may be
  read to mean another position: what it names as answer-gate/5 reads it, or what the corrected reading reads it to explain. A
  shown statement that names no position does not end that look back. A withheld statement lends no subject.
- Each explanation of a statement is read on its own; one that is unclear withholds the whole statement.
- The veto of `product_evidence._foreign_reason` stays as it was, and so does which statements reach the judges. Where its
  specific reason cannot be established by the corrected reading, the reason shown is the neutral one: another subject, a
  section that is about the subject after all (the veto reads only the first heading line), or for any attribution veto a
  subject the corrected reading reads otherwise or cannot tell in the final visible context.

The run record keeps the reading and round that withheld a statement (`diagnosis`), outside `attribution`.

## Reproduction (REPLAY and constructed)

**#207, REPLAY of `ca-20261217T175859Z-ac1ebe75`** (Claude route, 1012.00 and 1745.00):

| Statement | `5f8424f` | `answer-gate/6` |
| --- | --- | --- |
| 0, 1 | shown | shown |
| 2 (kind `validity_date`) | withheld, «Widerspricht den amtlichen Belegen» | withheld, «Das Datum 01.02.2022 steht in keiner der zitierten Passagen» |
| 3 | `judges_disagree` | `judges_disagree`, reworded |
| 4 | `judge_partly` | `judge_partly`, reworded |

**The kinds that defaulted to `contradicts_brief`, constructed** (1012.00 and 1745.00 selected, citing `2026-07-01/p3/s2.2/1`;
`single_value` with 4700.00 citing `2026-07-01/p6/s2.5/5`). Each was «Widerspricht den amtlichen Belegen» on `5f8424f`; each is
now `brief_unconfirmed` with a true reason, and the test checks that the code returns the kind named:

| Kind | Statement |
| --- | --- |
| `change` | «Die zitierte Passage nennt für 1012.00 kein Inkrafttreten der Änderung.» |
| `relationship` | «1012.00 und 1745.00 werden nicht als ursächlich verknüpft beschrieben.» |
| `reason` | «Die Passage nennt keinen Grund für die Wahl des Datums bei 1012.00.» |
| `validity` | «Der Titel nennt für 1012.00 kein Inkrafttreten.» |
| `mention` | «Die Passage nennt 1012.00 nicht als gestrichene Position.» |
| `position_status` | «Bei 1012.00 bleibt die Bezeichnung unverändert.» |
| `single_value` | «4700.00 sinkt nicht auf 21.6 TP.» |
| `value` | REPLAY `ca-20261216T103852Z-f69c8cdd` statement 2 (S3 r058) |
| `validity_date` | REPLAY `ac1ebe75` statement 2 |

**#211, constructed.** After «Die Position 4700.00 sinkt von 21.6 TP auf 16.6 TP.» (shown), each sentence citing
`2026-07-01/p6/s2.5/5`, alone and with `2026-07-01/p5/s2.4/3` added, with judges that support everything, and both without a
second check and with an enforced one that accepts everything:

| Sentence | `5f8424f` | `answer-gate/6` |
| --- | --- | --- |
| «Während die Vergütung für das Neugeborenen-Screening steigt, begründet das EDI die Kürzung der Auftragstaxe damit, dass die Neugeborenen noch keine Krankenversicherung haben.» | shown | `foreign_reason` |
| «Sobald 1368.00 steigt, wird dies damit begründet, dass ...» | shown | `unclear_reason` |
| «Die Kürzung, die 1368.00 ausgleichen soll, begründet das EDI damit, dass ...» | shown | `unclear_reason` |
| «Das EDI, das 1368.00 erhöht, kürzt deshalb die Taxe.» | shown | `unclear_reason` |
| «Obwohl 1368.00 wegen des Mehraufwands steigt, begründet das EDI die Kürzung der Auftragstaxe damit, dass ...» | shown | `foreign_reason` |
| «Mit dem Mehraufwand beim Neugeborenen-Screening begründet das EDI diese Kürzung.» | shown | `foreign_reason` |
| «Das EDI, das 1368.00 erhöht, nennt den Mehraufwand als Grund für diese Kürzung.» | shown | `unclear_reason` |
| «Das EDI, das 1368.00 erhöht, führt dafür den Mehraufwand an.» | shown | `unclear_reason` |
| «Die Kürzung wird, obwohl 1368.00 steigt, damit begründet, dass ...» | shown | `unclear_reason` |
| «Das EDI erhöht 1368.00 und begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.» | shown | `foreign_reason` |
| «Das EDI begründet die Erhöhung von 1368.00 mit dem Mehraufwand und die Kürzung der Auftragstaxe mit dem fehlenden Versicherungsschutz.» | shown | `unclear_reason` |

After «Die Position 1368.00 steigt von 59.4 TP auf 64.4 TP.» with 4700.00 and 1368.00 selected, citing `p6/s2.5/5`: «Das EDI
begründet mit dem Mehraufwand die Kürzung der Auftragstaxe.» and «Dafür kürzt das EDI die Auftragstaxe.» were shown and are
`foreign_reason`; «Wenn 4700.00 sinkt, wird dies damit begründet, dass ...» was and is `foreign_reason`.

**Chains, constructed** (the rise of 1368.00 / «Wenn die Auftragstaxe sinkt, wird dies damit begründet, dass ...» / «Die
Begründung dafür ist, dass ...», both positions selected). Middle citing `p6/s2.5/5`: `5f8424f` shows [0, 2] (1 `foreign_reason`);
the reviewer's «1 shown, 2 withheld» is not reproduced. Middle citing `p5/s2.4/2`: `5f8424f` shows [0, 1] (2 `foreign_reason`).
Now both show [0]: the middle goes, and the last «dafür» cannot borrow across it. A third chain is withheld only by the corrected
reading (`diagnosis` `corrected`, round 1).

**The earlier veto, constructed.** «Obwohl 4700.00 sinkt, ist die Begründung für die Erhöhung von 1368.00 der Erhalt der gesamten
Vergütung für das Neugeborenen-Screening.» after the cut, citing `p6/s2.5/5`: withheld by `_foreign_reason` as before, now with
the neutral reason instead of `citation_unrelated`'s. With «der Grund» it is shown, as before. Two sentences of the review that
explain 1368.00 from its own section keep their veto and get the neutral reason.

**The independent review of `fec89b3`, constructed.** Codex reported sentences the rules of `fec89b3` still showed. Each was
shown on `5f8424f` too and is withheld now, in the same four settings as above (two citations, with and without the enforced
second check):

| After | Sentence | `5f8424f` and `fec89b3` | now |
| --- | --- | --- | --- |
| the cut | «Während die Vergütung für das Neugeborenen-Screening erhöht wird, begründet das EDI die Kürzung der Auftragstaxe damit, dass ...» | shown | withheld |
| the cut | «Das EDI, das Position 1368.00 erhöht, begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.» | shown | withheld |
| the cut | «1368.00 steigt wegen des Mehraufwands und die Auftragstaxe sinkt wegen des fehlenden Versicherungsschutzes.» | shown | withheld |
| the cut | «Die Erhöhung von 1368.00 hat einen Grund, und das EDI begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.» | shown | withheld |
| the cut | «Die Erhöhung von 1368.00 begründet das EDI mit dem Mehraufwand und die Kürzung der Auftragstaxe mit dem fehlenden Versicherungsschutz.» | shown | withheld |
| the cut | «Das EDI erhöht 1368.00 und es begründet die Kürzung der Auftragstaxe mit dem Mehraufwand.» | shown | withheld |
| the rise, both selected | «Das EDI begründet mit dem Mehraufwand eine Kürzung der Auftragstaxe.» | shown | withheld |
| the rise, both selected | «Das EDI begründet mit dem Mehraufwand bei 1368.00 die Kürzung der Auftragstaxe.» | shown | withheld |
| the rise, both selected | «Weil die Auftragstaxe sinkt, wird dies damit begründet, dass ...», and the same with «Da» | shown | withheld |

Two chains of the review: the rise / the sentence of #211 / «Die Begründung dafür ist, dass ...», all citing `p6/s2.5/5` with an
enforced second check, showed [0, 1, 2] on `5f8424f` and [0, 2] on `fec89b3`, now [0]. The chains above with «Die Änderung
tritt am 1. Juli 2026 in Kraft.» (citing `p5/s2.4/3`) between the middle and the last: with the middle citing `p6/s2.5/5` they
showed [0, 2, 3] on `5f8424f` and `fec89b3`, now [0, 2]; with the middle citing `p5/s2.4/2` [0, 1, 2] on `5f8424f`, [0, 2] on
`fec89b3` and now. A shown statement that names no position does not end the look back.

Reasons of the review: «Die Begründung für die Änderung von 1745.00 ist die Aktualisierung des Referenzdokumentes.» citing
`p3/s2.2/1` (1012.00 and 1745.00 selected) keeps the veto of `_foreign_reason`; its reason was «Die zitierten Passagen gehören
nicht zur genannten Position» on `5f8424f`, although section 2.2 is about 1745.00, and is neutral now. The sentence of #211
citing `p3/s2.2/1` after the cut was withheld as explaining 1368.00, read from the fronted clause; the corrected reading reads
4700.00, so its reason is neutral now. «Die Einsparungen betragen CHF 1368.00.» citing `p5/s2.4/2` is «Die Zahl 1368.00 steht in
keiner der zitierten Passagen», no longer «Die Position 1368.00 ...».

## Precision controls (kept)

Every control of `test_attribution.py` (bbbc924d 6-7, 512d3f94 10-11, 6f4e5564 9-10, ae6cf2f1 10, 5f1aa096 5-6, 32ec8af2 6-7,
cbed29ef 9 and 11, 51512cc9 4), 21e07da7 6-7 («Als Ausgleich für ...» is a phrase, not a clause), 7f5821b4 4 and 5, «Die
Erhöhung der Position 1368.00 begründet das EDI unter Verweis auf die Auftragstaxe.», «Weil die Auftragstaxe um 5 TP sinkt,
steigt die Position 1368.00 entsprechend.», `NOT_HERE` citing `p6/s2.5/5` in an answer on 1368.00, the «der Grund» wording, and
the demo statement of 4700.00 (confirmed by the brief) stay shown. No control was lost.

## Measurement (REPLAY)

The same extended exporter (`decision_export.py`) ran on a clean worktree of `5f8424f` and on this branch; `compare` and
`labelled` wrote [the comparison](2026-12-18-true-reason/measurement/compared/). Every derived report of the earlier
measurement was written again into [new](2026-12-18-true-reason/measurement/new/); the 59 files of the measurements of #204 and
#192 are pinned as they were on `5f8424f` ([pins](2026-12-18-true-reason/measurement/pins.json)), and no report command writes
into either folder.

| Export | Statements | Released, `5f8424f` | Released, now | (iv) unavailable verdict | (i) lost | (ii) gained | (iii) cause or reason |
| --- | --- | --- | --- | --- | --- | --- | --- |
| recorded families | 1351 | 675 | 675 | 0 | 0 | 0 | 294 |
| LIVE runs (15) | 155 | 69 | 69 | 0 | 0 | 0 | 26 |
| enforced replay, three passes | 3531 | 480 | 480 | 0 | 0 | 0 | 745 |
| S1, S2, S3 per pass and mode | 1332 | 796 | 796 | 0 | 0 | 0 | 495 |

Classified in the order (iv), (i), (ii), (iii). The 1305 `judge_no_verdict` occurrences of the enforced replay have no recorded
verdict before and after and are unchanged: they are replay coverage, not changes. Keys, texts, citations and selected positions,
whether each check was asked (`judged`, `second`) and, for a statement released on both sides, who confirmed it are equal on both
sides, or the comparison stops. Every export, the sets included, carries mark, who confirmed it, kind, cause, group, reason and
basis; a statement the code confirmed keeps the kind its source check gave it.

**Bucket (iii).** Every occurrence with its text, label and the label's source is in
[changed.json](2026-12-18-true-reason/measurement/compared/changed.json).

| Change | Recorded | LIVE | Enforced | Sets |
| --- | --- | --- | --- | --- |
| `contradicts_brief` to `brief_unconfirmed`, neutral reason | 12 | 1 | 33 | 24 |
| `contradicts_brief` to `brief_unconfirmed`, literal absence | 1 | 1 | 3 | 6 |
| `judges_disagree`, reworded | 134 | 16 | 354 | 94 |
| `says_nothing`, reworded | 74 | 3 | 147 | 92 |
| `source_contradicts`, reworded | 12 | 1 | 24 | 76 |
| `judge_partly`, reworded | 0 | 3 | 97 | 128 |
| `unclear_reason`, reworded | 27 | 0 | 15 | 45 |
| `number_not_in_citation`, absence not established | 19 | 1 | 39 | 0 |
| `citation_unrelated`, reworded | 7 | 0 | 15 | 18 |
| `citation_unrelated`, neutral (the earlier veto read a clause aside) | 6 | 0 | 15 | 6 |
| `foreign_reason`, neutral (a withheld statement before it may be read to mean another position) | 2 | 0 | 3 | 6 |

The two `brief_unconfirmed` reasons of the LIVE runs are `ac1ebe75` 2 (absence of 01.02.2022) and `65bc4b83` 0 (neutral). The
recorded ones with a label are 10753ece 1 (S3 r017, «teilweise»), 2198ed1c 0 (S3 r055, «belegt», #212), f69c8cdd 2 (S3
r058, «belegt», #213), f69c8cdd 0 (S3 r022, «teilweise»), 5d3c70db 0 (S3 r024, «teilweise»; «Die Position 1762.00 steht in
keiner der zitierten Passagen») and 4d298086 0 (calibration f5cb59, T). The six neutral `citation_unrelated` are the cc05fe sentence of the calibration («... wobei die
Begründung darin besteht, ...»), read back in five runs. The two neutral `foreign_reason` are 905ac164 11 (S2 r025, «belegt») and
ee9e92a4 10 (no label): «Begründet wird dies damit, dass die Argumente für die Senkung der Auftragstaxe beim
Neugeborenen-Screening nicht zutreffen», right behind a withheld statement that names both positions; the label of r025 says the
statement holds for 1368.00, which the specific reason denied. The label of an S1 statement is given with its own source.

**S2 per occurrence.** 34 occurrences of 10 statements, all withheld before and after: r001, r005, r011, r014, r019, r039 and r045
keep `judge_partly` in the enforced mode with the reworded reason (16 occurrences over three passes); r017 and r040 keep
`unclear_reason` in both modes with the neutral wording (12); r025 keeps `foreign_reason` in both modes with the neutral reason
(6). None is lost or gained.

**Records against `5f8424f`.** The baseline is the replay on `5f8424f`, not the records as they ran. Where they differ, an
earlier ticket decided it: of the LIVE runs, 51512cc9 0, f95281d4 2-4 and c7ebd8e6 2-4 (withheld since #192) and 7b281ee0 3
(no longer confirmed by the code since #204); of the recorded families, the 35 occurrences of `test_attribution.LOST` (#192)
and the seven of #204.

**Digests.** The historical digests of `test_second_check_replay.py` stay. The 232 rows of the recorded families whose cause or
reason moved are put back from the committed comparison before the digests are taken, each checked against what the gate gives
today. Product and measurement agree for every set and pass, and the reason of every withheld statement is the same in the API
response, the run record and the export, for every recorded and LIVE answer and every answer of the three sets; the console shows
it word for word for every answer of its fixture.

## Known limit: causal support (constructed, #214)

Attribution binds an explanation to the section it stands beside, not to the reason its passages give. Three constructed
statements stay shown with accepting judges: «Die Erhöhung von 1368.00 begründet das EDI damit, dass die Neugeborenen noch keine
Krankenversicherung haben.» citing `p6/s2.5/5`, the same citing `p6/s2.5/5` and `p6/s2.5/4`, and the sentence of #211 citing
only the neutral `p5/s2.4/3`. A check that binds an asserted reason to its evidence could not be built inside this ticket
without losing a precision control, so it is not shipped in part. The three cases are tests of today's behaviour, marked as the
known limit, which fail once a fix withholds them (not `xfail`: the CI job counts an `xfail` as a skipped test and fails).
Blocking issue for Erhan's decision before the freeze: #214. Correct attribution is no proof of the reason.

## Independent review

One read-only Codex review (codex-cli 0.177.1, model `gpt-6.3-astra`, reasoning effort `ultra`, sandbox read-only) of
`5f8424f..fec89b3` against the ticket and its addendum, in a fresh clone at `fec89b3` with an empty uncommitted diff, no `.env*`
file and nothing under `tools/commentary_rag/local/`. It reported 12 P1 and 8 P2. Each was reproduced offline on the pinned
passages with stub judges before it was corrected, with a failing test first, in one correction round:

| Finding | Reproduced | Correction |
| --- | --- | --- |
| P1 a participle before «wird» counted as a finite verb in a fronted «während» clause | yes | the verb cluster ends the clause |
| P1 a relative clause before a capitalised noun («das Position 1368.00 erhöht») | yes | read as relative where its verb ends it |
| P1 a reason phrase or noun consumed a later independent predicate | yes, two sentences | it ends before a coordinated predicate of its own |
| P1 a coordinated object behind «begründet» was dropped when one stood before it | yes | every object of «begründet» counts |
| P1 «und es begründet ...» took the object of the predicate before | yes | the predicate is read from where it begins |
| P1 an evidence phrase ran over «eine Kürzung» and «bei 1368.00 die Kürzung» | yes, two sentences | it ends before an accusative object |
| P1 a fronted weil or da clause did not conflict with a borrowed subject | yes, two sentences | it counts as a clause aside |
| P1 the look back across a hidden statement used the reading of answer-gate/5 | yes ([0, 2]) | also what the corrected reading reads it to explain |
| P1 a shown statement without a position ended the look back | yes ([0, 2, 3]) | it is passed |
| P1 the early veto's specific reason on a section about the subject after all | yes (1745.00 in 2.2) | neutral there |
| P1 the second check's notice said «kein Beleg» where one quote of two held | yes | «die Prüfung der zitierten Textstellen war nicht vollständig erfolgreich» |
| P1 the green headline «Jede übernommene Aussage hat alle Prüfungen bestanden.» over a statement only the code confirmed | yes (7f5821b4 0) | «Jede übernommene Aussage ist bestätigt; bei jeder steht, von wem.» |
| P2 an attribution reason kept where the corrected reading reads another subject or a hidden statement conflicts | yes | neutral there |
| P2 a refused call was «lief nicht (kein Prüfmodell hat geantwortet)» | yes | «Die Quellenprüfung lieferte kein verwertbares Urteil» |
| P2 «CHF 1368.00» called a position | yes | the noun follows the guard's reading |
| P2 the set export lacked mark, who confirmed it, citations, positions, whether each check was asked | yes | added on both revisions |
| P2 the comparison did not stop on another request or confirmation; the enforced export dropped texts | yes | it stops; texts, citations and positions kept |
| P2 a statement the code confirmed lost its check's kind in the export | yes (223 occurrences) | kept |
| P2 every changed S1 statement was labelled «S1 sheet» | yes | the label's own source |
| P2 no test compared the reason of export, API and console beyond one run | yes | tests over every recorded, LIVE and set answer, and the console fixture |

Not reproduced, and not changed: the second half of the look-back finding, that the corrected reading still reads a shown
statement before an explanation with the reading of answer-gate/5. The review gave no sentence for it and none was found; it is on
the list for Erhan. The correction changed the measurement only in bucket (iii), by eleven `foreign_reason` occurrences that now
show the neutral reason (above); nothing was lost or gained, and every precision control holds.

Recheck of the correction only: pending.

## LIVE

Pending: (a) Claude route, 1012.00 and 1745.00; (b) Claude route, 4700.00; (c) local route, 4700.00.

## Limits

- **The date of a referenced document is still read as the change's date** and such a statement is withheld (#212, next ticket
  «Datumszuordnung»). The reason is now true; the statement is still not shown.
- **A constructed «Die Änderung von 1012.00 gilt in dieser Fassung ab 01.02.2026.»** citing `p3/s2.2/1` passes the date check and
  is shown with accepting judges, on `5f8424f` as now (#212).
- **f69c8cdd 2 is wrongly withheld**: its cumulative limit 18 to 13 TP per day is read as a tariff step (#213).
- **Causal support is not checked** (#214, above).
- **The clause rules are heuristics over German wording**, not over meaning: a clause or a reason in other words is not seen,
  and an unclear reading withholds.
- **The literal absence** is said only of tokens of the statement; a position named in the cited passages by its commentary name
  counts as present, so the reason then falls back to the number check's.
- **The reporting group keeps the name `contradicts_brief`** for `brief_unconfirmed`, so that the reports stay comparable with
  the committed earlier ones.
- **LIVE samples are small**, and a target that a LIVE run does not produce is evidenced by the replay only.
- **The product freezes** only after every demonstrated unsupported release is fixed or accepted by Erhan: the date ownership
  (#212) and the causal support (#214).

## Rerun

Offline, no model. In zsh, write `${=RUN}` for `$RUN`.

```bash
export UV_PROJECT_ENVIRONMENT="${TMPDIR:-/tmp}/tarifhub-commentary-venv"
RUN="uv run --project services/ingestion --frozen --extra ai --extra dev --extra trace python"
OLD="${TMPDIR:-/tmp}/earlier"; NEW="${TMPDIR:-/tmp}/measurement"; mkdir -p "$OLD"
git show eba9c3c:tools/commentary_rag/answer_gate.py > "$OLD/answer_gate_v2.py"
git show 3f9a835:tools/commentary_rag/number_guard.py > "$OLD/number_guard_v4.py"
$RUN tools/commentary_rag/judge_eval.py tables s1 --write "$NEW"
$RUN tools/commentary_rag/judge_eval.py tables s2 --write "$NEW"
$RUN tools/commentary_rag/judge_eval.py tables s3 --write "$NEW"
$RUN tools/commentary_rag/judge_decision.py --write "$NEW"
$RUN tools/commentary_rag/second_check_replay.py --write "$NEW"
$RUN tools/commentary_rag/judge_effort.py --write "$NEW"
$RUN tools/commentary_rag/place_replay.py --against "$OLD/answer_gate_v2.py" --write "$NEW/2026-12-16-source-place/places.json"
$RUN tools/commentary_rag/claim_calibration.py report --gate --write "$NEW/2026-12-15-verify-display/results.json"
$RUN tools/commentary_rag/passage_replay.py report --write "$NEW/2026-12-15-passages/results.json"
$RUN tools/commentary_rag/guard_replay.py --against "$OLD/number_guard_v4.py" --write "$NEW/2026-12-16-facts-guard/guard.json"
diff -r "$NEW" docs/evidence/2026-12-18-true-reason/measurement/new
```

The comparison, with a worktree of `5f8424f` that gets this branch's exporter:

```bash
BASE="${TMPDIR:-/tmp}/base-5f8424f"; OUT="${TMPDIR:-/tmp}/decisions"
git worktree add --detach "$BASE" 5f8424f
cp tools/commentary_rag/decision_export.py "$BASE/tools/commentary_rag/"
(cd "$BASE" && $RUN tools/commentary_rag/decision_export.py export --write "$OUT/base")
$RUN tools/commentary_rag/decision_export.py export --write "$OUT/new"
$RUN tools/commentary_rag/decision_export.py compare "$OUT/base" "$OUT/new" --write "$OUT/compared"
$RUN tools/commentary_rag/decision_export.py labelled "$OUT/compared" --write "$OUT/compared"
diff -r "$OUT/compared" docs/evidence/2026-12-18-true-reason/measurement/compared
git worktree remove "$BASE"
```

The tests of this ticket: `python -m pytest tools/commentary_rag/test_true_reason.py -q` with `$RUN` (85 tests).
