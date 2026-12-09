# Frozen rules for curating Z4 test questions from the 2027 pre-publication (version 2)

Status: frozen on 2026-12-09, before a person or a model read any of the material. Rules 9 to
11, which decide the count of rule 8, stand as they stood when that count first ran. After that
run Erhan decided that no row of a single family goes into the repository: rules 5, 8 and 20
now say where those rows go, and the count ran again under this text. The SHA-256 of this file is
pinned in `z4_questions.py` (`CURATOR_RULES_V2_SHA256`): a question set that names a curated 2027
family must carry the same value, and a test fails when this file changes. A change to these
rules needs a new file name, a new pin and a new question set; it is never an edit of this file.

This file supersedes `CURATOR-RULES.md` (version 1, 2026-12-02), which stays in the repository
byte for byte as history. Version 1 asked for an independent curator, a person who has not seen
the material and does not work on the system, and pointed to an amendment for the lecturer. A
delegated worker wrote it (commit `747b8f9`, on `main` since 2026-12-07); Erhan never decided
it, no such curator is available and no amendment was written. Version 1 was never applied: no
question set carries its hash, and a set that names a curated family is refused with it.

On 2026-12-09 Erhan decided: the BAG pre-publication for 1 January 2027 is test material for
Z4. A model drafts the questions; he reviews, corrects, releases and freezes them. The material
is never development material: the product and every `dev` and `retrospective` run stay locked
from it (`holdout.py`, `SEALED_FROM`). Its text is read by the count script (rule 8), by the
drafting session (rule 1), by Erhan in his review (rule 2) and by the protected run (its
evaluation index, the generator and the judges it shows passages to), and by nothing else.

The documents are the four the BAG published on 2026-12-01 and `data/manifests/bag-al-2027.json`
pins by SHA-256: the Analysenliste for 1 January 2027 as PDF and as workbook, the amendments to
Annex 3 KLV of 27 November 2026 and the commentary on them. A file whose bytes do not hash to
its manifest entry is refused before it is opened.

## 1. Who drafts and who releases

1. A model drafts the questions, in a fresh session that receives the inputs of rule 5 and
   nothing else.
2. Erhan reads every question, required statement, quote and open point against the pinned
   documents, corrects what is wrong, releases the set and freezes it. He is its author
   (`kind: person`).
3. He declares the two attestations as they are true of him: `works_on_system` is `true`, and
   `saw_material_before` says whether he had read the 2027 documents before he began this
   review.
4. The set declares `authorship` with the mode `ai_drafted_author_released`, the drafting
   model, the date of the draft and the date of the release. The freeze record carries them
   with the label «KI-gestützt entworfen, vom Autor geprüft und freigegeben».

## 2. What the drafting session receives, and what not

5. The drafting session receives the pinned 2027 documents, these rules, the question-set
   contract (`README.md` in this folder), an empty question-set template, the count of rule 8
   (`z4-2027-count.json` and its local detail) and, of `split.json` of the frozen shared split,
   the family IDs, the roles and the position codes (no text).
6. It receives nothing about the system: no prompts, no development results, no answers, no
   ratings and no code of the system.
7. Nobody but the drafting session and Erhan sees the questions until they are frozen and the
   test run is over. Whoever runs the freeze or the test run needs no view of the file's
   content.

## 3. Counting before writing

8. The first step is a count by script that displays no text (`z4_count_2027.py`): the numbered
   sections of the 2027 commentary, the families they form under rule 9, and what rules 10 and
   11 decide for each. It writes `z4-2027-count.json` with totals and hashes only: no row, ID or
   number of a single family. Per family its `C27` number, the number of its sections and codes
   and the outcome go to a local file git does not take (`z4-2027-families.local.json`), which
   names the count by its SHA-256 and is test material like the 2027 documents. Neither file
   holds a code or a title.
9. A family is formed as in the shared split, by the split's own function: the commentary
   sections (edition and section heading) that name a common position code in a sentence with
   at most 3 codes, taken as connected components; a sentence with 4 or more codes links
   nothing. A curated family gets the ID `C27-` followed by a two-digit number in the order of
   its first section in the document (`C27-01`, `C27-02`, ...).
10. A curated family is removed when it names 4700.00 or 1368.00, or when one of its position
    codes appears in the `codes` of a split family whose role is `dev`, `train` or `excluded`
    (such a family is exposed). This is stricter than the split's linking rule on purpose.
11. A curated family that is not removed and shares a position code with a split family of role
    `test` is not a new family: it belongs to that test family and adds nothing to the family
    count. The question-set contract takes a 2027 edition in a curated family only, so a set
    under these rules asks no question on it.
12. Erhan fixes the number of questions and families the primary evaluation needs after this
    count and before the first test run. The count and his decision are recorded with the
    question set.

## 4. Writing the questions

13. Each family gets at least 1 and at most 4 questions, so that no family dominates the
    family-level uncertainty. The set aims at 30 questions over at least 8 families, together
    with the 5 unexposed families of the split.
14. A question is what a tariff analyst would ask, in German, without hinting at the wording of
    the answer. Use case UC1 asks what changed and why, UC2 needs evidence beyond the most
    obvious passage, UC3 asks which value or version applies on a given date. Where the material
    allows, every use case has at least 5 questions in the whole set.
15. Each question lists its editions: the editions an answer may draw on.
16. A required statement is one checkable statement that the sources state explicitly. Position
    codes, values and dates are copied exactly. Each statement names its sources.
17. A source is a verbatim quote with its edition and PDF page (a workbook cell where the value
    comes from the workbook). Sources of a question on a curated family are 2027 documents only.
18. An allowed open point is something the material does not state, for example an undocumented
    reason. An answer that leaves it open is correct; an answer that fills it is not.
19. No question, statement, quote or open point names 4700.00 or 1368.00.

## 5. Freezing

20. The set lists its curated families (`curated_families`: ID, number of sections, number of
    codes) as the count's local detail gives them and puts this file's SHA-256 in
    `curator_rules_sha256`. A draft whose families do not reproduce the count is not released.
21. The freeze command validates the set and writes its freeze record once: the SHA-256 of the
    file's bytes and, per question, its family, role, exposure and who it was shown to (the
    author and the drafting model). The set stays outside git (outside the repository or in the
    git-ignored `tools/commentary_rag/local/`); only the freeze record is published.
22. After the freeze the set is not changed. A correction gets a new set ID and a new freeze,
    both recorded; runs of the earlier set stay as they are and are reported as such.

## 6. The limit of these rules

The drafting model belongs to the generator's family (Claude drafts, Claude answers), so a
question may favour the answers that family writes. The author who releases the questions works
on the system they test, and he also rates the reference sample of Z5. Neither is removed by
these rules. Both are disclosed: in the freeze record (the `authorship` declaration and the two
attestations) and in ADR-036. What limits them is the release by a person who reads every
question against the documents, judges of other model families, and material that was published
on 1 December 2026 and that no development run has read.
