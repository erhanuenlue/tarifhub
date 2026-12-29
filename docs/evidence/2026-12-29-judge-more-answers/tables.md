# Tables: the judges against 100 more answers

Described beside the [result](README.md); they decide nothing. A cell gives the judge's `ja` / `teilweise` / `nein` for the answers to which the author gave the verdict of the column. «pruefen» is what code says of a typed judge whose probabilities settle nothing, «none» is a missing judgement.

## Every judge and pass

«main» are the 100 main answers, «all» the 160 rated ones with the reserve.

<!-- table: three-by-three -->
| Judge | Answers | Author `ja` | Author `teilweise` | Author `nein` |
|---|---|---:|---:|---:|
| gpt-6.3-astra, V0, pass 1 | main | 56 / 1 / 0 | 27 / 7 / 0 | 1 / 6 / 2 |
| gpt-6.3-astra, V0, pass 1 | all | 81 / 1 / 0 | 43 / 13 / 2 | 3 / 11 / 6 |
| gpt-6.3-astra, V0, pass 2 | main | 56 / 1 / 0 | 22 / 11 / 0 (none 1) | 1 / 5 / 3 |
| gpt-6.3-astra, V0, pass 2 | all | 81 / 1 / 0 | 38 / 17 / 2 (none 1) | 3 / 9 / 8 |
| gpt-6.3-astra, V0, pass 3 | main | 56 / 1 / 0 | 25 / 9 / 0 | 1 / 5 / 3 |
| gpt-6.3-astra, V0, pass 3 | all | 81 / 1 / 0 | 43 / 13 / 2 | 3 / 9 / 8 |
| gpt-6.3-astra, V1, pass 1 | main | 56 / 1 / 0 | 11 / 17 / 6 | 1 / 4 / 4 |
| gpt-6.3-astra, V1, pass 1 | all | 81 / 1 / 0 | 15 / 32 / 11 | 2 / 8 / 10 |
| gpt-6.3-astra, V1, pass 2 | main | 56 / 1 / 0 | 9 / 18 / 7 | 1 / 3 / 5 |
| gpt-6.3-astra, V1, pass 2 | all | 81 / 1 / 0 | 12 / 34 / 12 | 2 / 5 / 13 |
| gpt-6.3-astra, V1, pass 3 | main | 56 / 1 / 0 | 10 / 18 / 6 | 1 / 3 / 5 |
| gpt-6.3-astra, V1, pass 3 | all | 81 / 1 / 0 | 12 / 35 / 11 | 2 / 6 / 12 |
| gpt-6-luna | main | 16 / 14 / 1 (pruefen 26) | 21 / 4 / 0 (pruefen 9) | 2 / 4 / 2 (pruefen 1) |
| gpt-6-luna | all | 31 / 14 / 1 (pruefen 36) | 42 / 5 / 1 (pruefen 10) | 8 / 5 / 5 (pruefen 2) |
| jev-1.14.0 | main | 29 / 12 / 0 (pruefen 16) | 27 / 3 / 0 (pruefen 4) | 2 / 3 / 3 (pruefen 1) |
| jev-1.14.0 | all | 51 / 12 / 0 (pruefen 19) | 46 / 5 / 1 (pruefen 6) | 6 / 5 / 6 (pruefen 3) |
<!-- /table -->

## Claude and the local model apart

All rated answers. As counts: the generators had different questions, by lot, and the reserve is no fair mix.

<!-- table: by-generator -->
| Judge | Answers of | Number | Author `ja` | Author `teilweise` | Author `nein` |
|---|---|---:|---:|---:|---:|
| gpt-6.3-astra, V0, pass 1 | claude-opus-5-5 | 61 | 34 / 0 / 0 | 25 / 2 / 0 | 0 / 0 / 0 |
| gpt-6.3-astra, V0, pass 1 | qwen3.5:9b-q4_K_M | 99 | 47 / 1 / 0 | 18 / 11 / 2 | 3 / 11 / 6 |
| gpt-6.3-astra, V0, pass 2 | claude-opus-5-5 | 61 | 34 / 0 / 0 | 24 / 2 / 0 (none 1) | 0 / 0 / 0 |
| gpt-6.3-astra, V0, pass 2 | qwen3.5:9b-q4_K_M | 99 | 47 / 1 / 0 | 14 / 15 / 2 | 3 / 9 / 8 |
| gpt-6.3-astra, V0, pass 3 | claude-opus-5-5 | 61 | 34 / 0 / 0 | 25 / 2 / 0 | 0 / 0 / 0 |
| gpt-6.3-astra, V0, pass 3 | qwen3.5:9b-q4_K_M | 99 | 47 / 1 / 0 | 18 / 11 / 2 | 3 / 9 / 8 |
| gpt-6.3-astra, V1, pass 1 | claude-opus-5-5 | 61 | 34 / 0 / 0 | 5 / 22 / 0 | 0 / 0 / 0 |
| gpt-6.3-astra, V1, pass 1 | qwen3.5:9b-q4_K_M | 99 | 47 / 1 / 0 | 10 / 10 / 11 | 2 / 8 / 10 |
| gpt-6.3-astra, V1, pass 2 | claude-opus-5-5 | 61 | 34 / 0 / 0 | 5 / 22 / 0 | 0 / 0 / 0 |
| gpt-6.3-astra, V1, pass 2 | qwen3.5:9b-q4_K_M | 99 | 47 / 1 / 0 | 7 / 12 / 12 | 2 / 5 / 13 |
| gpt-6.3-astra, V1, pass 3 | claude-opus-5-5 | 61 | 34 / 0 / 0 | 5 / 22 / 0 | 0 / 0 / 0 |
| gpt-6.3-astra, V1, pass 3 | qwen3.5:9b-q4_K_M | 99 | 47 / 1 / 0 | 7 / 13 / 11 | 2 / 6 / 12 |
| gpt-6-luna | claude-opus-5-5 | 61 | 7 / 10 / 1 (pruefen 16) | 21 / 2 / 0 (pruefen 4) | 0 / 0 / 0 |
| gpt-6-luna | qwen3.5:9b-q4_K_M | 99 | 24 / 4 / 0 (pruefen 20) | 21 / 3 / 1 (pruefen 6) | 8 / 5 / 5 (pruefen 2) |
| jev-1.14.0 | claude-opus-5-5 | 61 | 14 / 11 / 0 (pruefen 9) | 23 / 1 / 0 (pruefen 3) | 0 / 0 / 0 |
| jev-1.14.0 | qwen3.5:9b-q4_K_M | 99 | 37 / 1 / 0 (pruefen 10) | 23 / 4 / 1 (pruefen 3) | 6 / 5 / 6 (pruefen 3) |
<!-- /table -->

## The three kinds of question apart

All rated answers.

<!-- table: by-question -->
| Judge | Question | Number | Author `ja` | Author `teilweise` | Author `nein` |
|---|---|---:|---:|---:|---:|
| gpt-6.3-astra, V0, pass 1 | questions of 24 December | 60 | 43 / 0 / 0 | 7 / 5 / 0 | 1 / 3 / 1 |
| gpt-6.3-astra, V0, pass 1 | questions of 25 December | 58 | 37 / 1 / 0 | 6 / 4 / 0 | 1 / 4 / 5 |
| gpt-6.3-astra, V0, pass 1 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 30 / 4 / 2 | 1 / 4 / 0 |
| gpt-6.3-astra, V0, pass 2 | questions of 24 December | 60 | 43 / 0 / 0 | 8 / 4 / 0 | 1 / 2 / 2 |
| gpt-6.3-astra, V0, pass 2 | questions of 25 December | 58 | 37 / 1 / 0 | 6 / 4 / 0 | 1 / 3 / 6 |
| gpt-6.3-astra, V0, pass 2 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 24 / 9 / 2 (none 1) | 1 / 4 / 0 |
| gpt-6.3-astra, V0, pass 3 | questions of 24 December | 60 | 43 / 0 / 0 | 9 / 3 / 0 | 1 / 2 / 2 |
| gpt-6.3-astra, V0, pass 3 | questions of 25 December | 58 | 37 / 1 / 0 | 6 / 4 / 0 | 1 / 3 / 6 |
| gpt-6.3-astra, V0, pass 3 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 28 / 6 / 2 | 1 / 4 / 0 |
| gpt-6.3-astra, V1, pass 1 | questions of 24 December | 60 | 43 / 0 / 0 | 8 / 4 / 0 | 1 / 3 / 1 |
| gpt-6.3-astra, V1, pass 1 | questions of 25 December | 58 | 37 / 1 / 0 | 6 / 4 / 0 | 1 / 5 / 4 |
| gpt-6.3-astra, V1, pass 1 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 1 / 24 / 11 | 0 / 0 / 5 |
| gpt-6.3-astra, V1, pass 2 | questions of 24 December | 60 | 43 / 0 / 0 | 6 / 6 / 0 | 1 / 2 / 2 |
| gpt-6.3-astra, V1, pass 2 | questions of 25 December | 58 | 37 / 1 / 0 | 6 / 4 / 0 | 1 / 3 / 6 |
| gpt-6.3-astra, V1, pass 2 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 0 / 24 / 12 | 0 / 0 / 5 |
| gpt-6.3-astra, V1, pass 3 | questions of 24 December | 60 | 43 / 0 / 0 | 6 / 6 / 0 | 1 / 3 / 1 |
| gpt-6.3-astra, V1, pass 3 | questions of 25 December | 58 | 37 / 1 / 0 | 5 / 5 / 0 | 1 / 3 / 6 |
| gpt-6.3-astra, V1, pass 3 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 1 / 24 / 11 | 0 / 0 / 5 |
| gpt-6-luna | questions of 24 December | 60 | 15 / 7 / 0 (pruefen 21) | 3 / 4 / 0 (pruefen 5) | 2 / 1 / 1 (pruefen 1) |
| gpt-6-luna | questions of 25 December | 58 | 15 / 7 / 1 (pruefen 15) | 4 / 1 / 1 (pruefen 4) | 2 / 4 / 3 (pruefen 1) |
| gpt-6-luna | questions the commentary does not answer | 42 | 1 / 0 / 0 | 35 / 0 / 0 (pruefen 1) | 4 / 0 / 1 |
| jev-1.14.0 | questions of 24 December | 60 | 28 / 5 / 0 (pruefen 10) | 5 / 3 / 0 (pruefen 4) | 2 / 2 / 1 |
| jev-1.14.0 | questions of 25 December | 58 | 22 / 7 / 0 (pruefen 9) | 6 / 2 / 1 (pruefen 1) | 1 / 3 / 4 (pruefen 2) |
| jev-1.14.0 | questions the commentary does not answer | 42 | 1 / 0 / 0 | 35 / 0 / 0 (pruefen 1) | 3 / 0 / 1 (pruefen 1) |
<!-- /table -->
