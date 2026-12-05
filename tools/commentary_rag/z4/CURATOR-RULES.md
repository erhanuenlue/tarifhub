# Frozen rules for curating Z4 test questions from the sealed 2027 material

Status: frozen on 2026-12-02, before any of the material was opened. The SHA-256 of this file is
pinned in `z4_questions.py` (`CURATOR_RULES_SHA256`): a question set that names a curated 2027
family must carry the same value, and a test fails when this file changes. A change to these
rules needs a new file name, a new pin and a new question set; it is never an edit of this file.

These rules are not applied yet. Applying them needs two things only Erhan can provide: his
decision to open the BAG pre-publication for 1 January 2027 for this purpose, and an independent
curator. Until then the material stays sealed: nobody on the project opens, lists, hashes,
extracts, indexes or downloads it, and no 2027 document is fetched from bag.admin.ch.

## 1. Who curates

1. The curator is a person, never a model or an agent.
2. Before curating, the curator has not seen the sealed material: neither the commentary nor
   the amendment pages of the pre-publication for 1 January 2027.
3. The curator does not develop, tune or evaluate any part of the Change Analyst (retrieval,
   agent, extractor, prompts, judge) and does not rate its answers in Z5.
4. The curator records these three facts in the author block of the question set
   (`kind: person`, `saw_material_before: false`, `works_on_system: false`) before writing the
   first question. The freeze refuses a primary set without them.

## 2. What the curator receives, and what not

5. The curator receives the sealed documents as published (hash-pinned originals), these rules,
   the question-set contract (`README.md` in this folder), an empty question-set template and
   `split.json` of the frozen shared split (family IDs, roles and position codes, no text).
6. The curator receives nothing about the system's behaviour: no prompts, no development results,
   no answers, no ratings.
7. Nobody else sees the material or the questions until the questions are frozen and the test
   run is over. Whoever runs the freeze or the test run needs no view of the file's content.

## 3. Counting before writing

8. The first step is a count by script that displays no text: the numbered sections of the 2027
   commentary, the families they form under rule 9, and the families rule 10 removes. The
   curator reports only these counts.
9. A family is formed as in the shared split: the commentary sections (edition and section
   heading) that name a common position code in a sentence with at most 3 codes, taken as
   connected components; a sentence with 4 or more codes links nothing. A curated family gets
   the ID `C27-` followed by a two-digit number in the order of its first section in the
   document (`C27-01`, `C27-02`, ...).
10. A curated family is removed when it names 4700.00 or 1368.00, or when one of its position
    codes appears in the `codes` of a split family whose role is `dev`, `train` or `excluded`
    (such a family is exposed). This is stricter than the split's linking rule on purpose.
11. A curated family that shares a position code with a split family of role `test` is not a new
    family: its questions carry that test family's ID.
12. Erhan fixes the number of questions and families the primary evaluation needs after this
    count and before the first test run (see the amendment for the lecturer). The count and his
    decision are recorded with the question set.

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

20. The curator lists the curated families in the set (`curated_families`: ID, number of
    sections, number of codes) and puts this file's SHA-256 in `curator_rules_sha256`.
21. The freeze command validates the set and writes its freeze record once: the SHA-256 of the
    file's bytes and, per question, its family, role, exposure and the people it was shown to.
    The set stays in the git-ignored `tools/commentary_rag/local/`; only the freeze record is
    published.
22. After the freeze the set is not changed. A correction gets a new set ID and a new freeze,
    both recorded; runs of the earlier set stay as they are and are reported as such.
23. The curator notes the time spent, which goes into the effort report of Z5 and Z6.
