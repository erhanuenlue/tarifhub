# Data of the experiment

| File | What it is |
|---|---|
| `cases.json` | 66 changes in 42 sections of eleven editions of the BAG commentary, as numbered sentences with their page, the pinned document of each edition, and every correction made where the project's cutter breaks a printed heading |
| `leser-von-hand.txt`, `gegenleser-von-hand.txt` | the first instructions of the reader and the critic. They came from the claude.ai project, drafted with Claude; "by hand" here and in the file names means: without the optimising program GEPA. Both were written with the ten known changes A01 to A10 in view and tried on them, so numbers on those ten are too favourable for both |
| `leser-produkt-original.txt` | the instruction of the product's section reader, copied from `_INSTRUCTIONS` in `tools/commentary_rag/section_reader.py`; a test compares it with the original |
| `leser-produkt.txt` | the same instruction, adapted to one change per request and one answer per sentence |

The PDFs are not in Git. They lie below `data/raw/` of the repository at the paths `cases.json` names.
