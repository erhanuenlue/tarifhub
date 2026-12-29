# A search that was discarded

On 28 December 2026 at 22:39 GEPA started to search for a better instruction, as [rule.md](../rule.md) describes it. The author
stopped it on 29 December 2026 at 00:36, after 252 of its 500 metric calls: 277 answers of the small reader, 16 of the writer,
USD 1.10. **None of its candidates and none of its scores is used again**, neither as a start of the new search nor as a result.
The files stay here only to show why.

## Why it was discarded

53 of the 277 answers of the small reader could not be read, and an unreadable answer scores 0. So the scores of the candidates
measured in part the model call and not the instruction.

| What made the answer unreadable | Answers | Under which instruction |
|---|---:|---|
| it ran to the end of the context of 8192 tokens | 5 | all under one instruction, the 12th the writer returned; all on changes of the group select |
| it left sentences out | 17 | 14 under the 7th, which was the best candidate when the search stopped, and 3 under the 12th |
| it named a sentence that the section does not have | 31 | under seven instructions |
| **unreadable** | **53 of 277** | none of the 30 answers under the instruction written by hand |

The 12th instruction stood 0.0099 points behind the 7th and had lost one change to the end of the context, twice. The ceiling
may have decided which of the two led.

## The cause

It is proven and described in [call-v2.md](../call-v2.md): on Ollama's `/api/chat` this model may write a free block of text
before the answer that the schema binds, and some instructions made it write there until the context was full. The answer form
of that time, a list with one entry per sentence, let the model leave entries out or add some. Both were repaired before the
search started again, and before any arm read an untouched change.

## What lies here

- `readings.jsonl`: every answer of the small reader, one line each. Only changes of the groups learn and select.
- `writer.jsonl`: every answer of the writer of new instructions (`claude-opus-5-6`). It saw changes of the group learn only.
- `gepa.log`: what the search printed. In its last line the path of a local folder is shortened to `~`.

The instructions are numbered here in the order in which the writer returned them, 0 being the one written by hand. GEPA's own
numbers in the log differ, because it does not keep every instruction. The old call kept the text of an answer only (`raw`), not
the whole response. That is one of the things the repair changed.
