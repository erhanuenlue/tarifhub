# The proof of the cause and the test of the repair

What these files show is told in [call-v2.md](../call-v2.md). Every request here used a change of the groups learn or select, or
invented sentences. No untouched section was sent to a model. Each line of a `.jsonl` file is one request with the whole response of
the provider.

| File | What it holds |
|---|---|
| `cause.jsonl` | The proof. One request of the [discarded search](../discarded-search/README.md) sent once more as it had been sent: select change c001 under the 12th instruction, seed 1, the old call. `stored_then` is what the search had kept of that answer, `response` is everything Ollama returned this time |
| `first-tries.jsonl` | 19 tries on the same change c001, under the 12th instruction and under the one written by hand, to find what keeps the model inside the schema. Each line says how it was asked: the endpoint (`/api/chat` where none is named), `think`, the form of the schema and the options. Most tries end after 300 or 400 tokens by a limit of their own, because only the beginning mattered |
| `form_tests.py`, `form-tests.jsonl` | Four real requests through the repaired code: one to each reader with the learn change A09, one to each with 20 invented sentences |
| `try_repair.py`, `after.jsonl` | The test of the repair: every learn and select change under three instructions, through the repaired code. The script prints the counts before and after |

What the tries showed, line by line of `first-tries.jsonl`:

| Lines | How c001 was asked | 12th instruction | By hand |
|---|---|---|---|
| 1, 2, 18, 19 | `/api/chat`, schema, `think: false` | free block as `thinking`, no content, cut | answer in the schema |
| 3, 6 | `/api/chat`, schema, `think` not set | free block as `thinking`, no content | answer in the schema |
| 4, 5, 7 | `/api/chat`, no schema | plain text as content | plain text as content |
| 8, 9 | `/api/chat`, schema, an empty turn of the assistant after the request | answer in the schema | answer in the schema |
| 10 to 17 | `/api/generate`, schema; raw or with Ollama's template, `think` not set or false | answer in the schema, the same text in all four ways | answer in the schema, the same text in all four ways |

The empty turn (lines 8 and 9) also worked. It was not chosen, because it rests on how the model's template writes an empty turn,
and because `/api/chat` keeps writing the fields in alphabetical order.

The instructions of the discarded search are numbered in the order in which its writer returned them; 0 is the one written by hand.
`try_repair.py` prints the first letters of the SHA-256 of each text it used.
