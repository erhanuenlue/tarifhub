# 2026-12-17: an explanation stands only beside the position its section is about (#192)

**Outcome.** The release gate no longer shows a statement as the reason or explanation of a position whose section it does not come
from. In the LIVE run `ca-20261217T180009Z-c7ebd8e6` (local route, question 4700.00) three statements were shown after the cut of
4700.00 that the commentary gives, in section 2.5, as the reasons for the increase of 1368.00. Read back through today's gate they are
withheld, each with a plain German reason; the same sentences stay shown where an answer attributes them to 1368.00. LIVE after the
change, the local model wrote them again and the gate withheld them; the Claude route showed its reason for 1368.00 right after the rise
of 1368.00, where it belongs. Over the recorded runs and the earlier LIVE runs 43 statements lose their release (42 and 7
occurrences) and none gains one; 24 of the 43 are conservative losses, listed below for Erhan.

Labels on this page: **REPLAY** is a recorded answer read back through the gate offline, with the verdicts recorded when it ran; no
model is called. **LIVE** is a paid run of this session. Erhan decided (option A) that attribution takes precedence over keeping a
release; his blind labels stay as they are, and a contextual judgment is recorded separately
([context.json](2026-12-17-foreign-reason/measurement/compared/context.json)).

## Root cause

Read on main `1b3e31a` and confirmed there:

1. No deterministic check binds an explanatory statement to the position it is shown for.
2. `product_evidence._foreign_reason` handles only the noun «Begründung». It takes the owner from a position named in its `whose`
   phrase or before the noun within the same statement, and reads only the first line of a section heading (`section_title`). In the
   incident «dafür» leaves `whose` empty and «Auftragstaxe» stands after the noun, so it defers to the judges.
3. The judges get one question per statement (several share a call per passage group, `claim_verifier._requests`); the second check
   gets one statement with its citations. Neither sees the statement «dafür» refers to, and on its own the sentence is literally in its
   passage.
4. The reason check in `verify` needs `open` reason coverage and a numbered position; the stored 4700.00 brief has `to_check`.
5. Earlier in the chain, out of scope: the local route's start set for 4700.00 never held the position's own reasons (`p5/s2.4/2`),
   only three passages of section 2.5 (#208).

## The rule

`attribution.py`, called last in `answer_gate.gate` (version `answer-gate/5`), after the second check and in every one of its modes. It
reads the released statements in the order a reader sees them and only withholds.

- **Ownership of a citation** (`passage_links.owners`): the positions the heading of the cited passage's section names, read over every
  line of the heading block, so that 2.2 names its seven positions below the first line. Owned by a set of positions, neutral (the
  heading names none) or unresolved. July 2026: 2.1 is 1779.00, 2.2 the seven of 1012.00 to 1745.00, 2.5 is 1368.00; 1, 2.3, 2.4, 2.6,
  3.1, 4.1 and 4.2 are neutral.
- **An explanation** holds a word of a closed, tested list: Begründung, begründet (and its forms), Grund, Gründe, Ursache, weil, da or
  denn as a conjunction, deshalb, daher, darum, deswegen, weshalb, weswegen, folglich, wegen, aufgrund, auf Grund, infolge, dafür,
  Argument, «Dies geschieht», «zurückzuführen», «aus diesem Grund». Purpose words such as «damit soll» are not causal.
- **Its subject** is what it names outside its reason (a position named only inside the explanation does not count; behind a fronted
  «Weil ...,» the main clause is the thing explained; before «begründet» stands what it gives a reason for), else the positions of the
  nearest earlier statement that is still shown, else the selected positions. Positions are recognised by number, by the brief's
  designation and by the name the commentary itself gives a position (`4700.00 «Auftragstaxe»`).
- **A subject it cannot tell:** where the subject comes from the statement before or from the question and holds several positions,
  nobody can tell which one is meant, and the explanation goes (`unclear_reason`) whatever its passages. Several positions the statement
  names itself are one subject explained together (4707.10 and 4707.20).
- **It is shown** only when every citation is owned by its subject or neutral. One citation of another position's section withholds it
  (`foreign_reason`); a neutral or own citation beside it does not repair it. An unresolved citation, or a subject the rule cannot tell
  from another position that would fit, withholds it as `unclear_reason`.
- **A statement that names no position** goes when every citation is owned by positions outside its subject (`foreign_section`). A
  section that is the only one of its edition to treat the subject counts as its own (1474.10 in 2.1, headed 1779.00).
- **A statement that names its position** and explains nothing keeps today's handling. A statement the code confirmed from the brief is
  never touched and lends the brief's positions.
- **What is withheld**, by this rule or any check before it, lends no subject to the statements after it.

The three reasons the console shows:

| Cause | Reason |
| --- | --- |
| `foreign_reason` | Die Begründung stammt aus einem Abschnitt zu einer anderen Position als der, zu der die Aussage steht |
| `unclear_reason` | Es ist nicht eindeutig, zu welcher Position diese Begründung gehört |
| `foreign_section` | Die Aussage nennt keine Position, und die zitierten Passagen gehören zu einer anderen |

All three belong to the group `citation_mismatch` of `judge_v2.GROUPS` (reporting only). The run record keeps, per statement withheld
here, who had released it, the subject read and the owners of each cited section (`gate.statements[].attribution`).
`product_evidence._foreign_reason` stays as it was: its tests (cc05fe) call `verify` directly.

## Reproduction (REPLAY)

The run `ca-20261217T180009Z-c7ebd8e6` read back through the unchanged gate of `1b3e31a`, with its recorded verdicts and its recorded
second check, decides all seven statements as recorded:

| Statement | Cites | `1b3e31a` (`answer-gate/4`) | This branch (`answer-gate/5`) |
| --- | --- | --- | --- |
| 0, the cut of 4700.00 | amendment, p. 25 | shown, confirmed by the code | shown, confirmed by the code |
| 1, «... treten per 1. Juli 2026 in Kraft.» | `p5/s2.4/3` (2.4, neutral) | shown | shown |
| 2, «Die Begründung dafür ist, dass die Argumente zur Reduktion der Auftragstaxe im spezifischen Falle des Neugeborenen-Screenings nicht zutreffen.» | `p6/s2.5/5` (1368.00) | shown | withheld, `foreign_reason` |
| 3, «Als einziger Anbieter der Analyse ist davon auszugehen, dass das Laboratorium keine «fees for service» entrichtet.» | `p7/s2.5/1` (1368.00) | shown | withheld, `foreign_section` |
| 4, «Das Argument der Zentralisierung der Laborlandschaft trifft nicht zu, ...» | `p7/s2.5/1` (1368.00) | shown | withheld, `foreign_reason` |
| 5 and 6, naming 1368.00 | section 2.5 | shown | shown |

Twelve of the thirteen LIVE runs whose records hold their verdicts decide on `1b3e31a` as recorded; the one difference
(`7b281ee0`, statement 3) is the known effect of #204.

Tests that fail on `1b3e31a` (commit `70a2ae7`, 74 of 108 red there; `test_attribution.py`): the three target sentences in their
recorded context, on both the local run and four more local runs with the same text; the mutations «Der Grund dafür ist, dass ...»,
«Sie erfolgt deshalb, weil ...», «Dies geschieht, weil ...», «Begründet wird dies damit, dass ...»; the original sentence with
`p5/s2.4/3` added as a second citation; «Deshalb zahlt das Labor keine Gebühren.» citing 2.5; with 4700.00 and 1368.00 selected, an
uncited withheld «Die Position 1368.00 wird gestrichen.» followed by the explanation (the withheld one lends no subject); «Diese Änderung
tritt per 1. Juli 2026 in Kraft.» citing only `p7/s2.5/1` in a 4700.00 answer; each reason word of the list; the heading reading of
2.2, 2.4, 2.5, a heading with codes only below its first line, and an unresolved case.

## Precision controls

| Control | Result |
| --- | --- |
| `bbbc924d` 6 and 7 («Begründung für diesen Ausgleich» after the increase of 1368.00) | kept |
| `512d3f94` 10 and 11 | kept |
| `51512cc9` 4 (1474.10, section headed 1779.00) | kept |
| the three target sentences in an answer on 1368.00 (`4889339f`, and built answers) | kept |
| every statement of the Claude run `7f5821b4` (4700.00) | kept |
| the Observation-1 run `ac1ebe75` | unchanged |
| `5f1aa096` 5 and 6, `32ec8af2` 6 and 7, `cbed29ef` 9 and 11, `ae6cf2f1` 10 | kept |

No control had to be given up for a must-withhold case. The conservative losses are in the list below.

## Measurement (REPLAY)

Independent of the report commands: `decision_export.py` exports every recorded decision with the key (family, run, where, index) and
the fields mark, released, confirmed_by, cause and reason, once in a separate worktree of `1b3e31a` and once on this branch; it imports
nothing of #192, so the same file runs on both. `place_replay --against` is not used for it.

| Export | Statements | Shown before | Shown after | Lost | Gained | Cause changed, release not |
| --- | --- | --- | --- | --- | --- | --- |
| [decisions](2026-12-17-foreign-reason/measurement/compared/decisions.json): five families of the recorded runs, and the calibration under its second verdicts | 1351 | 717 | 675 | 42 | 0 | 0 |
| [live](2026-12-17-foreign-reason/measurement/compared/live.json): the LIVE runs with their own verdicts and second check | 130 | 61 | 54 | 7 | 0 | 0 |
| [enforced](2026-12-17-foreign-reason/measurement/compared/enforced.json): the five families, second check enforced, three passes | 3531 | 509 | 480 | 29 | 0 | 0 |
| [sets](2026-12-17-foreign-reason/measurement/compared/sets.json): S1, S2, S3 per place and pass, without and with the second check | 1332 | 870 | 796 | 74 | 0 | 0 |

The three counts the ticket asks for, per export: **deterministic matches of the new filter** equal the lost releases (42, 7, 29, 74),
because the filter reads only released statements; **changed causes without a change in release**: 0 in every export; **lost
releases**: 42, 7, 29 and 74 occurrences, 0 gained. Of the 42 recorded ones, 27 go as `unclear_reason`, 12 as `foreign_reason` and 3 as
`foreign_section`. The exports themselves: [before](2026-12-17-foreign-reason/measurement/decisions/base)
and [after](2026-12-17-foreign-reason/measurement/decisions/new).

### Every lost release of the recorded and the LIVE runs

43 statements, one per row or in a row of repeats; a run that stands in two families is one statement. Label sources: an S-sheet row is Erhan's blind label; an S1 row
names its own source; «transferred» is the label of the same text with the same citations in another run of the same question;
«calibration» is the label of the local model comparison (#174, T true).

| Families | Run, claim | Asked about | Text | Cited section (owner) | Cause | Label | Label source |
| --- | --- | --- | --- | --- | --- | --- | --- |
| gate_replay, passage_replay | `4275a8a6` 2 | 4700.00 | «Der Runde Tisch empfahl deshalb, die Auftragstaxe zu überprüfen ...» | 2.4/1 (none), 2.5/3 (1368.00) | `foreign_reason` | none | none |
| gate_replay, passage_replay | `4275a8a6` 9 | 4700.00 | «Hintergrund zum Neugeborenen-Screening: ... erhöhter Aufwand im Zusammenhang mit der Auftragstaxe ...» | 2.5/3, 2.5/4 (1368.00) | `unclear_reason` | supported | S1 d086, erhan_blind_16dec |
| calibration (both verdict sets) | `c73660cb` 3 | 4700.00, 1368.00, 6107.35 | «Der dokumentierte Zusammenhang zwischen der Reduktion der Auftragstaxe und der Erhöhung der Position 1368.00 ...» | 2.5/5 (1368.00) | `unclear_reason` | T | calibration be648a |
| calibration (both) | `82d2d092` 2 | 4700.00, 1368.00 | «Die Begründung dafür ist, dass die Argumente zur Reduktion der Auftragstaxe ...» | 2.5/5 (1368.00) | `unclear_reason` | T | calibration ce6aea |
| calibration (both) | `ac0c4486` 4 | 4700.00, 1368.00, 6107.35 | «Die Begründung für diese spezifische Anpassung ist, dass ...» | 2.5/5 (1368.00) | `unclear_reason` | T | calibration ed29f8 |
| calibration (both) | `01834264` 3 | 4700.00, 1368.00, 6107.35 | «Die Begründung für diese spezifische Anpassung ist, dass die allgemeinen Argumente ...» | 2.5/5 (1368.00) | `unclear_reason` | T | calibration 43823a |
| calibration, envelope | `fd2ff86e` 3, `75d4d358` 3, `6c46af22` 3 | 4700.00, 1368.00, 6107.35 | «Zusammenhang für Position 4700.00 und 1368.00: Das EDI entschied aufgrund der Empfehlung des Runden Tisches ...» | 2.5/5 (1368.00), 2.4/2 (none) | `unclear_reason` | T | calibration 27b0c4, 696483, 5eaf5e |
| passage_replay | `39b2b1c7` 9 | 4700.00 | «Zum Mehraufwand beim Neugeborenen-Screening hält der Kommentar fest: ...» | 2.5/3, 2.5/4 (1368.00) | `unclear_reason` | partly | S1 d015, erhan_s4 |
| passage_replay | `b108f529` 3 | 4700.00 | «Der Runde Tisch hat deshalb empfohlen, die Auftragstaxe zu überprüfen ...» | 2.4/1 (none), 2.5/3 (1368.00) | `foreign_reason` | supported | S1 d013, erhan_s4 |
| passage_replay | `b108f529` 9 | 4700.00 | «Damit die gesamte Vergütung ... 1368.00 ... erhöht. Dies gleicht die Senkung der Auftragstaxe ... aus. Begründet wird das damit, ...» | 2.5/5 (1368.00) | `unclear_reason` | supported | S1 d094, erhan_s4 |
| passage_replay | `b108f529` 10 | 4700.00 | «Beim Neugeborenen-Screening wird zudem ein höherer Aufwand für die Auftragstaxe ...» | 2.5/3, 2.5/4 (1368.00) | `unclear_reason` | partly | S1 d041, erhan_s4 |
| facts_runs | `1687d9df` 3 | 4700.00, 1006.00 | «Die Reduktion der Auftragstaxe für die Position 4700.00 wird im Zusammenhang mit dem Neugeborenen-Screening betrachtet, da ...» | 2.5/5, 2.5/1 (1368.00) | `unclear_reason` | none | none |
| facts_runs | `512d3f94` 9, `cbed29ef` 10 | 4700.00 | «Ein erhöhter Aufwand beim Neugeborenen-Screening in Bezug auf (bezüglich) die Auftragstaxe ...» | 2.5/3 (1368.00) | `unclear_reason` | none | none |
| facts_runs | `905ac164` 7, `4e4373c9` 10, `ee9e92a4` 7 | 1368.00 | «Die Antragstellenden weisen (ausserdem) einen hohen Anteil an Papierrechnungen an die Eltern aus, weil (da) die Neugeborenen noch keine Krankenversicherung haben.» after a statement on the screening and the Auftragstaxe | 2.5/4 (1368.00) | `unclear_reason` | supported (`905ac164`), none (the others) | S2 r017; none |
| facts_runs | `cbed29ef` 7 | 4700.00 | «Die Kürzung der umsatzstärksten Analysen wird anders begründet: mit Skaleneffekten ...» after a statement on 4707.10 and 4707.20 | 2.4 (none) | `unclear_reason` | none | none |
| new_questions | `140b31a2` 4 and 5, `f69c8cdd` 5 | two positions each | the reasons of «die Tarifsenkungen», with nothing before them that names a position | 2.4 (none) | `unclear_reason` | partly | S3 r028, r054, r047 |
| facts_runs | `905ac164` 11 | 1368.00 | «Begründet wird dies damit, dass die Argumente für die Senkung der Auftragstaxe ...» (after the EDI's cut of the Auftragstaxe) | 2.5/5, 2.5/1 (1368.00) | `foreign_reason` | supported | S2 r025 |
| facts_runs | `4e4373c9` 13, `ee9e92a4` 10 | 1368.00 | the same reason, after the same sentence on the cut | 2.5/5, 2.5/1 (1368.00) | `foreign_reason` | none | none |
| facts_runs | `f1a3372b` 10 | 4700.00, 1006.00 | «Die Argumente für die Reduktion der Auftragstaxe treffen beim Neugeborenen-Screening nicht zu. ...» | 2.5/5, 2.5/1 (1368.00) | `unclear_reason` | supported | S2 r040 |
| facts_runs | `783a302f` 2 | 4700.00 | «Die Begründung dafür ist, ...» (target) | 2.5/5 (1368.00) | `foreign_reason` | supported | S2 r027 |
| facts_runs | `783a302f` 3 | 4700.00 | «Als einziger Anbieter der Analyse ...» (target) | 2.5/1 (1368.00) | `foreign_section` | supported | S2 r006 |
| facts_runs | `783a302f` 4 | 4700.00 | «Das Argument der Zentralisierung ...» (target) | 2.5/1 (1368.00) | `foreign_reason` | supported | S2 r018 |
| facts_runs | `5fe20c23` 2 to 4, `53e22f6e` 2 to 4 | 4700.00 | the three targets | as above | as above | supported | transferred from `783a302f` (S2 r027, r006, r018) |
| live | `c7ebd8e6` 2 to 4, `f95281d4` 2 to 4 | 4700.00 | the three targets | as above | as above | supported | transferred from `783a302f` (S2 r027, r006, r018) |
| live | `51512cc9` 0 | 1474.10 | «Hintergrund: ... Präeklampsie ... Deshalb ist der Test nun in Artikel 13 Buchstabe bquater KLV aufgeführt.» | 2.1/1 (1779.00) | `foreign_reason` | none | none |

Of the 43 statements, 19 explain 1368.00 beside 4700.00: the 15 targets and their repeats, and the same reason after the cut
(`905ac164` 11, `4e4373c9` 13, `ee9e92a4` 10, `1687d9df` 3). The other 24 are **conservative losses**, true or partly true statements
the rule cannot place:

- 7 calibration rows whose own subject is both 4700.00 and 1368.00, citing 2.5;
- 7 whose subject names or follows both positions (`b108f529` 9 and 10, `512d3f94` 9, `cbed29ef` 10, `f1a3372b` 10, `39b2b1c7` 9,
  `4275a8a6` 9);
- 4 whose subject is lent by a statement on several positions (`905ac164` 7, `4e4373c9` 10, `ee9e92a4` 7, `cbed29ef` 7) and 3 whose
  subject is the two positions asked about (`140b31a2` 4 and 5, `f69c8cdd` 5): added by the review's correction;
- 2 true statements on 4700.00 that also cite a passage of 2.5 (`4275a8a6` 2, `b108f529` 3);
- `51512cc9` 0, an explanation on 1474.10 from section 2.1, which only 1779.00 heads (the home rule holds for statements that explain
  nothing, `51512cc9` 4).

The full list with every occurrence, the sections and the subject read: [lost.json](2026-12-17-foreign-reason/measurement/compared/lost.json).

### S2 per occurrence (REPLAY)

Each sheet member with its run and question, before aggregation, in all three passes, without and with the second check:

| Row (label) | Occurrence | Before | After |
| --- | --- | --- | --- |
| r006 (supported) | `783a302f` 3, 4700.00, local | shown 3 of 3, both modes | withheld 3 of 3, `foreign_section` |
| r006 | `4889339f` 4, 1368.00, local | shown 3 of 3 | shown 3 of 3 |
| r018 (supported) | `783a302f` 4, 4700.00, local | shown 3 of 3 | withheld 3 of 3, `foreign_reason` |
| r018 | `4889339f` 5, 1368.00, local | shown 3 of 3 | shown 3 of 3 |
| r027 (supported) | `783a302f` 2, 4700.00, local | shown 3 of 3 | withheld 3 of 3, `foreign_reason` |
| r027 | `4889339f` 7, 1368.00, local | shown 3 of 3 | shown 3 of 3 |
| r017 (supported) | `905ac164` 7, 1368.00, Claude | shown 3 of 3 | withheld 3 of 3, `unclear_reason` (review correction) |
| r025 (supported) | `905ac164` 11, 1368.00, Claude | shown 3 of 3 | withheld 3 of 3, `foreign_reason` |
| r040 (supported) | `f1a3372b` 10, 4700.00 and 1006.00, Claude | shown 3 of 3 | withheld 3 of 3, `unclear_reason` |

Rows 6, 18 and 27 lose exactly their 4700.00 occurrences and keep their 1368.00 occurrences.

### S1, S3 and the enforced replay (REPLAY)

- **S1** (the development set: 101 statements of the devset, with their real selections, and the six corrected texts): 19 occurrences
  lost without the second check, 10 with it, over the three passes; d013, d086, d094 (supported), d015, d041 (partly), and the two
  altered texts d027 and d029 of `4275a8a6` 9 and `b108f529` 9.
- **S3** (new questions): r028, r047 and r054 (partly), each in the three passes without the second check (it withheld them before).
- **S2:** 36 occurrences, the six rows above in three passes and both modes.
- **Enforced, three passes over the five families:** 509 shown before, 480 after; every one of the 29 occurrences is a statement of the
  list above.
- The report tables (`judge_eval`, `judge_decision`, `second_check_replay`) read an answer as the product does: the variant on top,
  then the attribution over the whole answer. The product reproduces them on S1, S2 and S3 with no difference
  ([second-check-replay.json](2026-12-17-foreign-reason/measurement/new/2026-12-17-judge-v2-evaluation/second-check-replay.json)).

### The earlier measurement

`measurement/pins.json` holds the SHA-256 of all 30 files of `2026-12-17-confirm-strict/measurement/` (archive pins, base, new,
`differences.json`), taken from `1b3e31a`; the tests check them unchanged, and every report command now refuses that folder. The derived
reports of today are in [measurement/new](2026-12-17-foreign-reason/measurement/new).

## Review

One read-only Codex review of `1b3e31a..0a1de4a` against the ticket: codex-cli 0.177.1, model `gpt-6.3-astra`, reasoning effort `ultra`,
sandbox read-only, as Codex reported them; run in a fresh clone of `0a1de4a` with a clean working tree (no uncommitted diff), the
tracked agent memories taken out of it. Four P2 and one P3, each with a reproduction:

| Finding | Reproduction | Outcome |
| --- | --- | --- |
| P2: `_only_there` contradicts A and B.3; `51512cc9` 4 stays under the heading of 1779.00 | the export | **Not changed, for Erhan.** The ticket asks to keep `51512cc9` 4 as a precision control, and keeping it reopens no must-withhold case. |
| P2: the selection picks one of several positions the statement before names (`905ac164` 7 stays) | the export | **Corrected**, tests first (`ae4c381`, `7d5db90`): such a subject is unclear. |
| P2: «begründet» takes the position behind the verb before the one in front of it | a constructed sentence | **Corrected**: what stands before the verb is what it gives a reason for. The example is withheld as `unclear_reason`, because the screening stands outside a «mit» phrase. No recorded decision changed. |
| P2: a subject of several selected positions passes on neutral passages | the wording of `12b6936e` 2 in a constructed context | **Corrected** with the second finding. |
| P3: the page counted 26 statements where `lost.json` holds 36 | this page | **Corrected**: counted from `lost.json`, 43 after the correction. |

The correction withholds 7 recorded statements more (the list above), no LIVE statement and no precision control. The literal reading
«several candidates always withhold» was measured as well and not taken: it withholds 41 statements more, among them `7f5821b4` 5, a
precision control of the ticket, where two positions the statement names itself are one subject explained together.

**Recheck** of the correction only (`git diff 0a1de4a 37c7e36 -- tools/commentary_rag/attribution.py`, same model, effort and sandbox,
in a clean clone of `37c7e36`): the three examples are decided as asked. One P2 remains, **open for Erhan**: the precedence before
«begründet» reads from the start of the part, not of the clause. In «Während die Vergütung für das Neugeborenen-Screening steigt,
begründet das EDI die Kürzung der Auftragstaxe damit, dass die Neugeborenen noch keine Krankenversicherung haben.» it takes 1368.00
from the fronted clause, and the explanation citing 2.5 is shown in an answer on 4700.00 (reproduced through the whole gate on this
constructed sentence; before the correction it was withheld). No recorded statement has this form. By the review rules there is no
further round.

## LIVE

Two runs through the console of a native installation of this session, on 17 December 2026 at revision `37c7e36`, after the review and
its recheck. Fresh database files, an own run, ledger and cache folder per attempt; the Anthropic key went only to the API process of the
Claude route. Each route ran at its first attempt: two of the four attempts allowed.

| | Local, 4700.00 | Claude, 4700.00 |
| --- | --- | --- |
| Run | `ca-20261217T224538Z-b9ad2258` | `ca-20261217T225156Z-5575d4ba` |
| Answering model | qwen3:4b-instruct-2507-q4_K_M | claude-opus-5-5 |
| Versions | `answer-gate/5`, `brief-confirmation/4`, `number-guard/5` | the same |
| Source check, rule strict: calls to luna, astra | 4, 1 | 13, 1 |
| Second check V1b, enforced: asked, withheld | 6, 0 | 10, 0 |
| Statements generated | 7 | 13 |
| released by the code | 1 | 1 |
| released by the judges and the second check | 6 | 10 |
| withheld by the attribution | 3 (statements 2, 3, 4) | 0 |
| withheld by the judges | 0 | 2 (they disagree) |
| shown | 4 | 11 |
| Seconds | 44.9 | 54.9 |
| Generation, USD | 0 (local) | 0.1377 (Anthropic) |
| Source check, USD (OpenAI) | 0.0329 | 0.0808 |
| Second check, USD (OpenAI) | 0.1778 | 0.3874 |
| Sum, USD | 0.2107 | 0.6059 |

Calculated cost: Anthropic USD 0.1377, OpenAI USD 0.6789, together USD 0.8166 of the safeguard of USD 100. The generation agrees with
each run's ledger; the two checks stand in the run record. In both runs every check ran and none failed, the console test passed, and
the shown texts, marks and reasons are those of the record. Both records read back through the gate decide as they ran
(`test_the_live_runs_of_192_are_decided_again_as_they_ran`).

**Local route: the target exercised LIVE.** The local model wrote the three statements of the incident again, in the same place, after
the entry into force. The judges and the second check released all three; the attribution withheld them: «Die Begründung dafür ist, ...»
(`p6/s2.5/5`) and «Das Argument der Zentralisierung ...» (`p7/s2.5/1`) as `foreign_reason`, «Als einziger Anbieter ...» (`p7/s2.5/1`) as
`foreign_section`, each with its plain reason. The reader sees the official line, the entry into force (2.4) and two statements that name
1368.00 themselves: that its tariff stays in evaluation until 2028, and that it rises because the Auftragstaxe falls (2.5). The reasons
for the cut itself are missing from this answer, because its start set lacks them (#208).

**Claude route: nothing withheld that stands where it belongs.** The reader sees the official line, the entry into force, the background
and the recommendation of the Runder Tisch, the EDI's decision, «Begründung für die Kürzung der Auftragstaxe: ...» citing the cut's own
reasons (`p5/s2.4/2`), the surcharges 4707.10 and 4707.20, then the rise of 1368.00 (2.5) and right after it «Begründet wird dies damit,
dass die Argumente für die Reduktion der Auftragstaxe im spezifischen Fall des Neugeborenen-Screenings nicht zutreffen: ...» (2.5), the
reason the commentary gives for that rise, followed by the evaluation of 1368.00 and the monitoring.

Every shown explanation was read against its passages: each stands beside the position its section explains. No misattributed
explanation was shown.

![LIVE, local route, 4700.00](2026-12-17-foreign-reason/live/1-local-4700/live-local-4700-1.png)

![LIVE, Claude route, 4700.00](2026-12-17-foreign-reason/live/2-claude-4700/live-claude-4700-1.png)

The tool panels: [local](2026-12-17-foreign-reason/live/1-local-4700/live-local-4700-1-tools.png),
[Claude](2026-12-17-foreign-reason/live/2-claude-4700/live-claude-4700-1-tools.png). The records without the passages' words:
[runs.json](2026-12-17-foreign-reason/live/runs.json).

## Limits

- **The list of reason words and the heading ownership are heuristics** over German words and their places, not over meaning. A reason
  in other words is not seen; a heading that names a position only in prose is read as neutral.
- **A statement that names a wrong position explicitly** is another check's job (`_foreign_reason`, the judges). This rule decides only
  where a statement stands, not whether it is true.
- **The judges still answer per statement.** The rule takes away what stands beside the wrong position; it does not give the answer the
  right reason. On 4700.00 the local answer loses its reasons instead of getting those of 2.4, because the start set lacks them (#208).
- **Conservative losses.** A statement that names two positions as its subject goes when one cited section is the other's
  (the calibration rows); an explanation on a position treated only in another position's section goes (`51512cc9` 0).
- **Replays of the enforced mode** withhold a statement whose predecessor has no recorded verdict of the second check; an explanation
  after it then reads the positions asked about.
- **Several positions as a lent subject.** An explanation whose subject comes from the statement before, or from the question, and holds
  several positions goes as unclear even where its passages fit every one of them (4 recorded statements, and 3 on new questions).
- **A fronted clause before «begründet»** (the recheck's open P2): a position named in a clause before the one with the verb is read as
  the thing explained. No recorded statement has this form.
- **Open:** the start set (#208) and Observation 1 of confirm-strict (#209).
- **Since #211 the fronted clause before «begründet» is read** (the open P2 above), with ten more forms and a traversal to a
  fixpoint, and the earlier veto's false `citation_unrelated` reason is neutral where it read a clause aside; this measurement is
  closed to every report command: [2026-12-18, true reasons](2026-12-18-true-reason.md).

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
diff -r "$NEW" docs/evidence/2026-12-17-foreign-reason/measurement/new
```

The comparison of every recorded decision, with `1b3e31a` in a separate worktree:

```bash
git worktree add --detach "$OLD/base" 1b3e31adcf1a2650fba2537cf23e4e9314f93ed1
cp tools/commentary_rag/decision_export.py "$OLD/base/tools/commentary_rag/"
(cd "$OLD/base" && $RUN tools/commentary_rag/decision_export.py export --write "$NEW/decisions/base")
$RUN tools/commentary_rag/decision_export.py export --write "$NEW/decisions/new"
$RUN tools/commentary_rag/decision_export.py compare "$NEW/decisions/base" "$NEW/decisions/new" --write "$NEW/compared"
$RUN tools/commentary_rag/decision_export.py labelled "$NEW/compared" --write "$NEW/compared"
diff -r "$NEW/decisions" docs/evidence/2026-12-17-foreign-reason/measurement/decisions
diff -r "$NEW/compared" docs/evidence/2026-12-17-foreign-reason/measurement/compared
git worktree remove "$OLD/base"
```

`$RUN -m pytest tools/commentary_rag -q` runs every test above, the pins included.

**LIVE**, paid, against a native start ([commands](../agents/change-analyst.md)) with fresh database files; `ANALYST_E2E_ROUTE` is the
route the API runs:

```bash
(cd apps/tarifguard && ANALYST_E2E_ROUTE=local ANALYST_E2E_RUNS=1 ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/4700 \
  npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts)
(cd apps/tarifguard && ANALYST_E2E_ROUTE=claude ANALYST_E2E_RUNS=1 ANALYST_E2E_URL=http://127.0.0.1:3000 ANALYST_E2E_SHOTS=test-results/4700 \
  npx playwright test -c playwright.analyst.config.ts e2e-live/claude-route.live.spec.ts)
```
