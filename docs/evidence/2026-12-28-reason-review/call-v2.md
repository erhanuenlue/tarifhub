# The model call, repaired before any untouched change was read (call-v2)

[rule.md](rule.md) fixes what is measured and how it is counted. It was frozen before the author's judgement came in and has not
changed since. This file fixes something else: the technical call, that is how a request reaches a model, in which form a reading
comes back and what is stored of it. The call was repaired on 29 December 2026, after the judgement had come in and before any arm
had read one of the 30 untouched changes. Every reason for the repair comes from changes of the groups learn and select.

The runner accepts the repaired files only through this file. It must have come in by a commit that adds this file alone, at a state
of the repository without any stored answer, and it must be byte for byte what that commit brought. So nothing of the call can change
after that commit, and in particular nothing after the first answer to an untouched change.

## What did not change

Byte for byte as at the second freeze of the rule. The test
`test_rule_count_cases_judgement_and_instructions_are_byte_for_byte_those_from_before_the_restart` compares them with these SHA-256,
taken at commit `fbfdb0d1`, which brought the judgement in:

- `docs/evidence/2026-12-28-reason-review/rule.md`: `6061b966abec0ddab318fbc21526f48a684186afe81b2bdec24e17364bbb6fcb`
- `docs/evidence/2026-12-28-reason-review/score.py`: `4f2e5d5dcf9031d30cb7bf7f06699de445552d94771f9eb5a547f36372239051`
- `docs/evidence/2026-12-28-reason-review/judgement.json`: `37d4f1119257d8d0fa6dcb6c7f6b1d961e26730df5eb8267f655797300199011`
- `experiments/reason-review/data/cases.json`: `5d40801a499fe27f71a93edd1b206f774a9d72b1bd5c085a3dabcbb20de06481`
- `experiments/reason-review/data/leser-von-hand.txt`: `16f90b39dd9d069351640de202a40c2027d4cebecbbb5d8ec49df4c582be3643`
- `experiments/reason-review/data/gegenleser-von-hand.txt`: `1d610bf2aa1ff773a2d8d5bf8d44f52f77abad47ef58561f0e099b800f8771c9`
- `experiments/reason-review/data/leser-produkt.txt`: `873e6f1d61088c1c9f333dcb8cde7def1c44b1ef736f297630e4eec86ecebffa`

Also unchanged: the text of every request, the critic's schema, the three models, the parameters the rule names (temperature 0, the
seed, a context of 8192 tokens; effort medium and at most 16,000 output tokens), the three groups, GEPA's seed, budget and score, and
every other file of the rule's table.

## Why: two faults that the first search showed

The first search for a better instruction was [discarded](discarded-search/README.md). 53 of its 277 answers of the small reader could
not be read, none of them under the instruction written by hand. An unreadable answer scores 0, so the search measured in part the
call and not the instruction.

**Fault 1: answers that ran to the end of the context.** Five answers under one instruction came back with an empty text and the stop
reason `length`; request and answer together filled the 8192 tokens exactly.

- **Proof.** The same request was sent once more, with the same body and seed, and the whole response was kept
  ([repair/cause.jsonl](repair/cause.jsonl), select change c001). `message.content` is empty. `message.thinking` holds 14,358 letters:
  the model goes through the sentences in free text, writes a "final answer" in free text and then repeats a check mark 2,191 times,
  until the context is full.
- **Cause.** With a schema as `format`, Ollama 0.40.10 lets this model write a block of free text on `/api/chat` before the answer,
  and the schema binds only after that block. Ollama returns the block as `thinking`. The model is an instruct variant without a
  thinking mode; Ollama lists it as able to think all the same. Some instructions made the model start in that block and never leave it.
- **What does not help.** `think: false` on `/api/chat`: the block comes all the same (tried twice).

| How the select change c001 was asked ([repair/first-tries.jsonl](repair/first-tries.jsonl)) | Under the 12th instruction of the discarded search | Under the instruction by hand |
|---|---|---|
| `/api/chat` with the schema, `think` not set (the old call) | free block, cut at the end of the context | answer in the schema |
| `/api/chat` with the schema, `think: false` | free block, cut | answer in the schema |
| `/api/chat` without a schema | plain text as content, no block | plain text |
| `/api/generate` with the schema; `think` not set or false, with Ollama's template or raw | answer in the schema from the first token | answer in the schema |

**Fault 2: readings that left sentences out or named sentences that do not exist.** A reading was a list with one entry per sentence,
and nothing in that form forced the list to hold every sentence exactly once. 17 answers left sentences out, 14 of them under the
instruction that led when the search stopped. 31 named a sentence that the section does not have.

## What was changed

1. **The small model is asked through `/api/generate`**, with the request between the model's own chat marks (`raw`), `think: false`
   and the schema as `format`. Built that way the request has the same number of tokens and gets the same answer as with Ollama's own
   template (tries B1 and B2), and the response holds no copy of all token numbers.
2. **The output has an explicit ceiling**, `num_predict` 4096. The longest of the 108 answers in the test of the repair has 912 tokens, and the reading of 20 invented sentences has 750. An answer that reaches the ceiling
   ends with the stop reason `length` and is unreadable, as the rule says of an answer that was cut.
3. **A reading has exactly one entry per sentence.** The schema is an object with one required key per sentence number of the section,
   S1 to Sn, and no optional key. Each entry holds `gilt_fuer`, `grund` and `aenderung`, as before. **All readers got the same new
   form:** the small and the large one, in the flow, in the runner, in the search and on the page. The text of the request is
   unchanged; its last line already asked for exactly one entry per sentence.
4. **Every answer is kept whole.** The field `response` holds everything the provider sent: for Ollama the whole response with its
   stop reason, its counts and any `thinking`; for Claude the whole message with every block, the stop reason and the usage.
5. **The count reads what it always read.** `score.py` is unchanged and reads the field `raw` as rows. For a reading,
   `request.old_form` makes these rows from the answer: one row per key, in the order the keys came, each under the number of its
   key, and nothing else. A text that is no JSON object stays as it came and so stays unreadable. A test makes the rows of every stored
   answer again from `response` and compares.
6. **The freeze knows this file.** `freeze.check` takes the SHA-256 of the seven repaired files from the table below and of every
   other frozen file from the rule's table. It refuses unless this file came in by a commit of its own, is unchanged since, and no
   commit up to that one ever held a stored answer, also none that was taken away again.
7. **Nothing passes from one call to the next.** Every stored answer carries the SHA-256 of this file. The runner starts no arm
   while any stored answer of any arm carries another one or none. The search refuses its stored answers in the same way, and it keeps
   its own saved state in a folder named after this SHA-256, so it cannot go on from the state of the discarded search.
8. **A run on the page keeps every answer whole** in its saved state, the critic's answers and unreadable ones too. They are not
   shown on the page and not written to the trace.

## What changes with it

- **The order of the fields.** On `/api/chat` Ollama made the small model write the fields of an entry in alphabetical order:
  `aenderung`, `gilt_fuer`, `grund`. On `/api/generate` it keeps the order of the schema: `gilt_fuer`, `grund`, `aenderung`, the order
  the large model always had. So the small reader now says what a sentence is about before it says whether it gives the reason. This
  holds for every arm with the small reader alike.
- **The small model as critic**, one of the described arms, goes through the same repaired call. Its schema is unchanged.
- **The large model's call is as it was**, but for the schema and the stored response. Claude counts a schema as input, so a long
  section costs more input tokens than before.
- **Earlier numbers belong to the old call**: what the pull request said about the ten known changes, and the runs stored for the page
  on 28 December 2026.

## How the repair was tested

- **Offline**, without a model: `tests/test_repair.py` and the new tests of `tests/test_freeze.py`. Among them: the runner accepts a
  repaired file only through this file; it refuses when this file came in after a stored answer; and after the first untouched answer
  it refuses every change, also one that brings a fitting table. Five more tests belong to the findings of the independent recheck below.
- **Four real requests** ([repair/form-tests.jsonl](repair/form-tests.jsonl)): one to the small and one to the large reader with a
  change of the group learn, and one to each with 20 invented sentences, because the author named 20 as the length of the longest
  untouched section and a schema with many keys can be refused as too complex. All four answers came in the new form and could be read.
- **Every learn and select change under three instructions** ([repair/after.jsonl](repair/after.jsonl), made by
  [repair/try_repair.py](repair/try_repair.py)): the one by hand and the 7th and 12th of the discarded search, the two under which
  the faults had shown. The old instructions serve here to test the repair and for nothing else.

| Instruction | Call | Answers | Unreadable | At the ceiling | Sentences left out | A sentence that does not exist | Longest answer |
|---|---|---:|---:|---:|---:|---:|---:|
| by hand | old | 30 | 0 | 0 | 0 | 0 | 558 tokens |
| by hand | repaired | 36 | 0 | 0 | 0 | 0 | 912 tokens |
| the 7th of the discarded search | old | 40 | 14 | 0 | 14 | 0 | 3264 tokens |
| the 7th of the discarded search | repaired | 36 | 0 | 0 | 0 | 0 | 764 tokens |
| the 12th of the discarded search | old | 22 | 11 | 5 | 3 | 3 | 6427 tokens |
| the 12th of the discarded search | repaired | 36 | 0 | 0 | 0 | 0 | 827 tokens |

"Old" are the answers of the discarded search to the same instruction, as far as it had asked. "Repaired" are all 36 learn and select
changes, each read at the first try; no second try was needed. No answer of the repaired call holds a free block before the answer.
As expected: no sentence left out, no answer at the ceiling.

## The independent recheck

Codex (`gpt-6.3-astra`, effort ultra, read-only) read the diff of the repair against eight criteria; its report stands
[word for word](review/codex-recheck-repair.txt). It found no defect in four of them: the rule, the count, the cases, the judgement and
the instructions are unchanged; every reading path uses the same form; the conversion to rows is faithful (both parsers agreed on all
repaired readings); and the repair uses nothing of the untouched changes or their judgements. It demonstrated five defects. All five
concern leftovers of the old call, none the rule or the count. Each was corrected with a test that failed first, and they were not
rechecked again.

| Priority | What the recheck demonstrated | Correction |
|---|---|---|
| 1 | An arm could start although stored answers of another arm had been made under another call | the runner checks every stored answer of every arm before its first request |
| 1 | Answers committed and taken away again before this file came in would have gone unnoticed | the freeze reads the whole history up to the commit of this file |
| 1 | GEPA would have gone on from the saved state of the discarded search if its folder had stayed in place | the state lies in a folder named after this file's SHA-256 |
| 1 | The search recognised a stored answer by the text of the request and the seed alone, which the repair did not change | every stored answer of the search carries the call, and others are refused |
| 2 | A run on the page kept the critic's answers only in parts | point 8 above |

In this repository no such leftover existed: the answers and the saved state of the discarded search had been moved away before the
repair. The corrections make the code refuse them, so that this does not rest on a folder having been moved.

On whether the repair can favour an arm, the recheck named one way: leftovers of the discarded search could have reached the arm with
GEPA's instruction alone. The third and the fourth correction close it.

## Does the repair use anything of the 30 untouched changes?

No request with an untouched section was sent, and no judgement of an untouched change was read for the repair. One number came
from the author: the longest untouched section has 20 sentences. It set the size of the invented section in the four real requests and
nothing else. The ceiling of 4096 tokens was chosen from the answers to learn and select changes.

## Can it favour an arm?

- **Small against large reader (A1).** Both get the same form. The call of the small reader was faulty and the call of the large one was
  not, so the repair takes a handicap from the small reader that showed only under some rewritten instructions, never under the one
  written by hand.
- **Small reader with and without the critic (A2).** The critic reads the stored answers of the small reader, pass by pass. Whatever the
  repair changes in a reading, it changes for both.
- **The instruction by hand against GEPA's (A3).** Here the repair matters most. The rewritten instructions were the ones that ran into
  both faults, and under the old call an instruction could lose because its answers were unreadable and not because it marked the
  wrong sentences. With the repair both instructions are read through the same call and the same form.
- The repair was decided and tested without an answer to an untouched change, so nobody could know which arm it helps.

## The repaired files

SHA-256 of each file after the repair. For these seven files this table stands in place of the rule's table.

| File | SHA-256 |
|---|---|
| `experiments/reason-review/reason_review/config.py` | `fb64783a44c5af2197d7f1fe30c2893377b3c8f7a6909d8fbe95ce5da4c63439` |
| `experiments/reason-review/reason_review/flow.py` | `64d09ae0e50038ba151b349b7e20da84a285a4523d7654fcde54d1deb42ac046` |
| `experiments/reason-review/reason_review/freeze.py` | `31a0f49299962c5cc25c9eeda250a2b15d57b77afc27a1dbe701129fd0e03c5d` |
| `experiments/reason-review/reason_review/models.py` | `903cf6446448d187215cbab96127082ba776a75b7afc2b2f9c545b5c41cf3a8a` |
| `experiments/reason-review/reason_review/optimise.py` | `51e6a0f11967195e78be4874aea76800a9635f4299e067ae852ba9f9b7e4e1e8` |
| `experiments/reason-review/reason_review/request.py` | `e714e0ed533cde3cceae156aeef0682cc971e474d86c504f999cf0f1aa26b752` |
| `experiments/reason-review/reason_review/runner.py` | `b999bd1fcdf68d1b737ed47df33511e1429bdd8ea296283d47c7d7349269af8a` |

## The diff

Against commit `fbfdb0d1`, which brought the judgement in. The tests and the files of the proof are not listed here; they are in the
same pull request.

```diff
diff --git a/experiments/reason-review/reason_review/config.py b/experiments/reason-review/reason_review/config.py
index 393bc21e..67e5a00e 100644
--- a/experiments/reason-review/reason_review/config.py
+++ b/experiments/reason-review/reason_review/config.py
@@ -17,6 +17,8 @@ MODELS = {"small": SMALL, "large": LARGE}  # what a reader or critic may be; the
 
 OLLAMA = "http://127.0.0.1:11434"
 NUM_CTX = 8192
+NUM_PREDICT = 4096  # the most the small model may write: several times a long reading, and far from the end of the context
+SMALL_TURN = ("<|im_start|>user\n", "<|im_end|>\n<|im_start|>assistant\n")  # its own chat marks around one request
 EFFORT = {LARGE: "medium", WRITER: "high"}
 MAX_TOKENS = 16000
 USD_PER_MILLION = {LARGE: (2.0, 10.0), WRITER: (4.0, 20.0)}  # input, output; Anthropic's list prices of December 2026
diff --git a/experiments/reason-review/reason_review/flow.py b/experiments/reason-review/reason_review/flow.py
index fb5196a4..1453325d 100644
--- a/experiments/reason-review/reason_review/flow.py
+++ b/experiments/reason-review/reason_review/flow.py
@@ -33,6 +33,7 @@ class Case(TypedDict, total=False):
     round: int  # 1, or 2 for the second reading
     tries: int  # unreadable answers of the reader in this round
     answer: dict  # the reader's last answer, as it came
+    answers: Annotated[list, operator.add]  # every answer of a model, whole and as it came; never shown and never traced
     marked: list | None  # sentences the reader calls a reason; None while its answer cannot be read
     rows: list  # the reader's answer per sentence, with the positions code found
     verdicts: Annotated[list, operator.add]  # one per answer of the critic
@@ -72,12 +73,13 @@ def result(case: Case) -> dict:
 def build(ask: Callable[..., dict], saver):
     """``ask(role, model, text, schema, change_id, seed, at)`` answers one request; ``at`` says where in the run it stands."""
 
-    def call(role: str, model: str, text: str, schema: dict, case: Case, at: dict) -> tuple[dict, dict]:
+    def call(role: str, model: str, text: str, schema: dict, case: Case, at: dict) -> tuple[dict, dict, dict]:
+        """The answer, what the page shows of the call, and the answer whole with its place in the run."""
         switches = case["switches"]
         full = {"role": role, "pass": switches["pass"], **at}
         answer = ask(role, config.MODELS[model], text, schema, case["change"], seed(switches, at["attempt"]), full)
         kept = ("model", "seconds", "waited_s", "input_tokens", "output_tokens", "cost_usd", "stop")
-        return answer, full | {key: answer[key] for key in kept}
+        return answer, full | {key: answer[key] for key in kept}, full | answer
 
     def reader(case: Case) -> dict:
         again = case.get("marked") is not None  # a readable reading lies behind us, so this is the second one
@@ -89,10 +91,9 @@ def build(ask: Callable[..., dict], saver):
         )
         name = "Leser" if round_ == 1 else "Leser (zweiter Blick)"
         with _step(name, "invoke_agent", case, gen_ai__agent__name=name):
-            answer, record = call(
-                "reader", case["switches"]["reader"], text, request.READER_SCHEMA, case, {"round": round_, "attempt": attempt}
-            )
-        return {"round": round_, "answer": answer, "marked": None, "calls": [record], "path": [_at("reader")]}
+            schema = request.reader_schema(cases.sids(case["change"]))
+            answer, record, whole = call("reader", case["switches"]["reader"], text, schema, case, {"round": round_, "attempt": attempt})
+        return {"round": round_, "answer": answer, "answers": [whole], "marked": None, "calls": [record], "path": [_at("reader")]}
 
     def code(case: Case) -> dict:
         with _step("Satznummern prüfen", "execute_tool", case, gen_ai__tool__name="Satznummern prüfen"):
@@ -113,10 +114,10 @@ def build(ask: Callable[..., dict], saver):
         text = request.critic_text(config.instruction("critic"), case["change"], sid, switches["code_line"])
         with _step("Gegenleser", "invoke_agent", case, gen_ai__agent__name="Gegenleser", reason_review__sentence=sid):
             at = {"round": case["round"], "attempt": attempt, "sid": sid}
-            answer, record = call("critic", switches["critic"], text, request.CRITIC_SCHEMA, case, at)
+            answer, record, whole = call("critic", switches["critic"], text, request.CRITIC_SCHEMA, case, at)
         read, problem = request.read_critic(answer)
         verdict = {"sid": sid, "round": case["round"], "attempt": attempt, **(read or {"urteil": "unlesbar"})}
-        return {"verdicts": [verdict], "calls": [record], "path": [_at("critic", sid=sid, problem=problem)]}
+        return {"verdicts": [verdict], "answers": [whole], "calls": [record], "path": [_at("critic", sid=sid, problem=problem)]}
 
     def person(case: Case) -> dict:
         decision = interrupt({"change": case["change"], **result(case)})
diff --git a/experiments/reason-review/reason_review/freeze.py b/experiments/reason-review/reason_review/freeze.py
index 3935cdf1..0573d0f5 100644
--- a/experiments/reason-review/reason_review/freeze.py
+++ b/experiments/reason-review/reason_review/freeze.py
@@ -1,6 +1,9 @@
 """What was fixed before an untouched section was read, and the check that nothing of it differs.
 
-    python -m reason_review.freeze      prints the table of SHA-256 for rule.md
+    python -m reason_review.freeze      prints the table of SHA-256 of every frozen file
+
+rule.md fixes what is measured and how it is counted. call-v2.md fixes the model call as it was repaired afterwards, before
+any untouched section was read: it speaks for the files of REPAIRED and for no other.
 """
 
 import fcntl
@@ -14,6 +17,7 @@ from pathlib import Path
 from . import config, judgement
 
 RULE = config.EVIDENCE / "rule.md"
+CALL = config.EVIDENCE / "call-v2.md"
 JUDGEMENT = config.EVIDENCE / "judgement.json"
 PACKAGE = "experiments/reason-review/"
 FROZEN = (
@@ -31,6 +35,9 @@ FROZEN = (
 )
 
 
+REPAIRED = tuple(PACKAGE + f"reason_review/{name}.py" for name in ("config", "flow", "freeze", "models", "optimise", "request", "runner"))
+
+
 class Refused(Exception):
     """Nothing was sent, and this is why."""
 
@@ -56,9 +63,9 @@ def sha256(path: str) -> str:
     return hashlib.sha256(file.read_bytes()).hexdigest() if file.is_file() else "missing"
 
 
-def table() -> dict[str, str]:
-    """The files and SHA-256 that rule.md lists."""
-    text = RULE.read_text(encoding="utf-8") if RULE.is_file() else ""
+def table(file: Path) -> dict[str, str]:
+    """The files and SHA-256 that rule.md or call-v2.md lists."""
+    text = file.read_text(encoding="utf-8") if file.is_file() else ""
     return dict(re.findall(r"^\| `([^`]+)` \| `([0-9a-f]{64})` \|$", text, re.MULTILINE))
 
 
@@ -79,13 +86,21 @@ def commit() -> str:
     return git("rev-parse", "HEAD").stdout.strip()
 
 
+def call() -> str:
+    """The SHA-256 of call-v2.md: every stored answer carries it, and none made under another call is used."""
+    return sha256(str(CALL.relative_to(config.REPO)))
+
+
 def check() -> None:
-    """Refuse while a frozen file differs, the judgement is missing or did not come in alone, or the tree is dirty."""
-    fixed = table()
+    """Refuse while a frozen file differs, the judgement is missing or did not come in alone, the repaired call did not
+    come in alone and before every stored answer, or the tree is dirty."""
+    fixed, repaired = table(RULE), table(CALL)
     if set(fixed) != set(FROZEN):
         raise Refused("rule.md is missing or does not list exactly the frozen files")
-    if changed := [path for path in FROZEN if sha256(path) != fixed[path]]:
-        raise Refused(f"differs from rule.md: {', '.join(changed)}")
+    if set(repaired) != set(REPAIRED):
+        raise Refused("call-v2.md is missing or does not list exactly the repaired files")
+    if changed := [path for path in FROZEN if sha256(path) != (fixed | repaired)[path]]:
+        raise Refused(f"differs from rule.md or call-v2.md: {', '.join(changed)}")
     if not JUDGEMENT.is_file():
         raise Refused("the judgement file is missing")
     judgement.load(JUDGEMENT)
@@ -96,6 +111,15 @@ def check() -> None:
     if files_of(added) != [names[1]]:  # so rule and frozen files are those of the commit before
         raise Refused("the commit that brought the judgement in changed other files too")
     stored = str(config.ANSWERS.relative_to(config.REPO)) + "/"
+    call = str(CALL.relative_to(config.REPO))
+    came = first_commit(call)
+    if not came or git("diff", "--quiet", came, "--", call).returncode:
+        raise Refused("call-v2.md differs from the commit that brought it in")
+    if files_of(came) != [call]:
+        raise Refused("the commit that brought call-v2.md in changed other files too")
+    held = git("log", "--full-history", "--format=%H", came, "--", stored)
+    if held.returncode or held.stdout.strip():  # no commit up to this one ever held an answer, also none that was taken away again
+        raise Refused("call-v2.md came in after an answer was stored")
     status = git("status", "--porcelain", "--untracked-files=all", "--no-renames")
     dirty = [line[3:] for line in status.stdout.splitlines() if not line[3:].strip('"').startswith(stored)]
     if status.returncode or dirty:
diff --git a/experiments/reason-review/reason_review/models.py b/experiments/reason-review/reason_review/models.py
index 81791536..ea6501af 100644
--- a/experiments/reason-review/reason_review/models.py
+++ b/experiments/reason-review/reason_review/models.py
@@ -9,7 +9,7 @@ import urllib.request
 from collections.abc import Callable
 from functools import cache
 
-from . import cases, config, freeze, trace
+from . import cases, config, freeze, request, trace
 
 
 def send(
@@ -21,7 +21,8 @@ def send(
     seed: int = 1,
     waiting: Callable[[bool], None] = lambda now: None,
 ) -> dict:
-    """Ask a model once and return its raw answer with model, stop reason, tokens, times and cost.
+    """Ask a model once and return its answer with model, stop reason, tokens, times and cost. ``response`` is everything
+    the provider sent, as it came. ``raw`` is the text of the answer; for a reading it is that text as rows (request.old_form).
 
     ``change_id`` None is the writer of instructions, which may see the group learn only. The group is taken from the
     change AND from the sentences found in the text itself. An untouched section passes only after freeze.check(). Freeze
@@ -47,6 +48,8 @@ def send(
             file.write(json.dumps({"model": model, "cost_usd": answer["cost_usd"], "at": answer["started_ns"]}) + "\n")
     else:
         answer = _ask_ollama(model, text, schema, seed, waiting, guard)
+    if request.for_sentences(schema):
+        answer["raw"] = request.old_form(answer["raw"])
     trace.chat(answer)
     return answer
 
@@ -91,10 +94,15 @@ def _digest(model: str) -> str:
 
 
 def _ask_ollama(model: str, text: str, schema: dict, seed: int, waiting: Callable[[bool], None], guard: Callable[[], None]) -> dict:
-    options = {"temperature": 0, "seed": seed, "num_ctx": config.NUM_CTX}
+    options = {"temperature": 0, "seed": seed, "num_ctx": config.NUM_CTX, "num_predict": config.NUM_PREDICT}
     body = {
         "model": model,
-        "messages": [{"role": "user", "content": text}],
+        # The request and nothing else, between the model's own chat marks, sent to /api/generate. On /api/chat Ollama lets
+        # this model write a free block before the answer, also with think false; the schema binds only after it, and an
+        # instruction can make the model write there until the context is full (repair/cause.jsonl).
+        "prompt": text.join(config.SMALL_TURN),
+        "raw": True,
+        "think": False,
         "stream": False,
         "format": schema,
         "options": options,
@@ -110,7 +118,7 @@ def _ask_ollama(model: str, text: str, schema: dict, seed: int, waiting: Callabl
         digest = _digest(model)
         guard()  # the last thing before the request
         started = time.time_ns()
-        data = _ollama("/api/chat", body)
+        data = _ollama("/api/generate", body)
         ended = time.time_ns()
     return _answer(
         model,
@@ -118,11 +126,12 @@ def _ask_ollama(model: str, text: str, schema: dict, seed: int, waiting: Callabl
         started,
         ended,
         (data["prompt_eval_count"], data["eval_count"]),
-        raw=data["message"]["content"],
+        raw=data["response"],
         stop=data["done_reason"],
         answered_by=data["model"],
         digest=digest,
-        parameters=options,
+        parameters=options | {"think": False},
+        response=data,
         waited_s=round((started - asked) / 1e9, 3),
         load_s=round(data.get("load_duration", 0) / 1e9, 3),
     )
@@ -162,4 +171,5 @@ def _ask_claude(model: str, text: str, schema: dict) -> dict:
         digest=None,
         parameters=parameters,
         waited_s=0.0,
+        response=message.to_dict(mode="json"),
     )
diff --git a/experiments/reason-review/reason_review/optimise.py b/experiments/reason-review/reason_review/optimise.py
index f597813a..88799a67 100644
--- a/experiments/reason-review/reason_review/optimise.py
+++ b/experiments/reason-review/reason_review/optimise.py
@@ -50,7 +50,8 @@ def read(instruction: str, change_id: str, send: Callable = models.send) -> tupl
     text = request.reader_text(instruction, change_id)
     rows, problem = None, ""
     for attempt, seed in ((1, 1), (2, 101)):
-        answer = _stored("readings", {"change": change_id, "attempt": attempt}, config.SMALL, text, request.READER_SCHEMA, change_id, seed, send)
+        schema = request.reader_schema(cases.sids(change_id))
+        answer = _stored("readings", {"change": change_id, "attempt": attempt}, config.SMALL, text, schema, change_id, seed, send)
         rows, problem = request.read_reader(answer, cases.sids(change_id))
         if rows is not None:
             break
@@ -64,8 +65,26 @@ def abort(error: Exception) -> None:
     os._exit(3)
 
 
+def call() -> str:
+    return freeze.call()
+
+
+def log_dir() -> Path:
+    """Where GEPA keeps its own state, from which it goes on after a stop: a folder per call, so that a search never goes on
+    from the state of a search under another call."""
+    return config.RUNS / f"gepa-{call()[:12]}"
+
+
+def check_books() -> None:
+    """Refuse stored answers of the search that were made under another call, or before answers carried their call."""
+    for book in ("readings", "writer"):
+        if any(record.get("call") != call() for record in _book(str(FOLDER / f"{book}.jsonl")).values()):
+            raise freeze.Refused(f"{book}.jsonl holds answers of another call: a search starts with none of them")
+
+
 def _stored(book: str, at: dict, model: str, text: str, schema: dict, change_id: str | None, seed: int, send: Callable) -> dict:
     key = hashlib.sha256(json.dumps([text, seed]).encode()).hexdigest()
+    check_books()
     found = _book(str(FOLDER / f"{book}.jsonl"))
     if key not in found:
         FOLDER.mkdir(parents=True, exist_ok=True)
@@ -74,7 +93,7 @@ def _stored(book: str, at: dict, model: str, text: str, schema: dict, change_id:
         except Exception as error:  # no answer came, or the request was refused
             abort(error)
             raise
-        found[key] = at | {"request_sha256": key} | answer
+        found[key] = at | {"request_sha256": key, "call": call()} | answer
         with (FOLDER / f"{book}.jsonl").open("a", encoding="utf-8") as file:
             file.write(json.dumps(found[key], ensure_ascii=False) + "\n")
     return found[key]
@@ -256,7 +275,11 @@ def main() -> None:
     if len(train) < NEEDED["learn"] or len(select) < NEEDED["select"]:
         raise SystemExit(f"NOT RUN: {len(train)} judged changes in learn, {len(select)} in select, needed {NEEDED}")
     with freeze.alone(FOLDER):
-        found = search(train, select, config.RUNS / "gepa")
+        try:
+            check_books()
+        except freeze.Refused as why:
+            raise SystemExit(f"REFUSED: {why}") from None
+        found = search(train, select, log_dir())
     (FOLDER / "candidates.json").write_text(json.dumps(found, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
     best = found["candidates"][found["winner"]]
     if found["winner"]:
diff --git a/experiments/reason-review/reason_review/request.py b/experiments/reason-review/reason_review/request.py
index 26559d71..8b5d2147 100644
--- a/experiments/reason-review/reason_review/request.py
+++ b/experiments/reason-review/reason_review/request.py
@@ -1,28 +1,14 @@
 """What a model is asked, and whether its answer can be read. The same text for every reader, measured or inside GEPA."""
 
 import json
+import re
 
 from . import cases
 
-READER_SCHEMA = {
+_ENTRY = {
     "type": "object",
-    "properties": {
-        "saetze": {
-            "type": "array",
-            "items": {
-                "type": "object",
-                "properties": {
-                    "s": {"type": "string"},
-                    "gilt_fuer": {"type": "string"},
-                    "grund": {"type": "boolean"},
-                    "aenderung": {"type": "boolean"},
-                },
-                "required": ["s", "gilt_fuer", "grund", "aenderung"],
-                "additionalProperties": False,
-            },
-        }
-    },
-    "required": ["saetze"],
+    "properties": {"gilt_fuer": {"type": "string"}, "grund": {"type": "boolean"}, "aenderung": {"type": "boolean"}},
+    "required": ["gilt_fuer", "grund", "aenderung"],
     "additionalProperties": False,
 }
 _YES_NO = {"type": "string", "enum": ["ja", "nein", "unklar"]}
@@ -39,6 +25,46 @@ CRITIC_SCHEMA = {
 }
 
 
+def reader_schema(sids: list[str]) -> dict:
+    """The form of every reading, for the small and the large reader alike: one required key per sentence of the section
+    and no other, so that an answer of this form cannot leave a sentence out or invent one."""
+    return {"type": "object", "properties": dict.fromkeys(sids, _ENTRY), "required": list(sids), "additionalProperties": False}
+
+
+def _numbered(key: str) -> bool:
+    return re.fullmatch(r"S\d+", key) is not None
+
+
+def for_sentences(schema: dict) -> bool:
+    """Whether a schema is that of a reading."""
+    keys = list(schema.get("properties", {}))
+    return bool(keys) and keys == schema.get("required") and all(map(_numbered, keys))
+
+
+class _Object(list):
+    """A JSON object as its pairs in the order they came, so that a key written twice is still there twice."""
+
+
+def _plain(value):
+    if isinstance(value, _Object):
+        return {key: _plain(inner) for key, inner in value}
+    return [_plain(inner) for inner in value] if isinstance(value, list) else value
+
+
+def old_form(text: str) -> str:
+    """A reading with one key per sentence, as the rows that read_reader and score.py read: one row per sentence number, in
+    the order the keys came, each under the number of its key. A key that is no sentence number is a field beyond the schema
+    and is left out, as the rule says. A text that is no JSON object stays as it came, and so stays unreadable."""
+    try:
+        data = json.loads(text, object_pairs_hook=_Object)
+    except ValueError:
+        return text
+    if not isinstance(data, _Object):
+        return text
+    rows = [(_plain(entry) if isinstance(entry, _Object) else {"eintrag": _plain(entry)}) | {"s": sid} for sid, entry in data if _numbered(sid)]
+    return json.dumps({"saetze": rows}, ensure_ascii=False)
+
+
 def _change_lines(change: dict) -> list[str]:
     return [
         f"ÄNDERUNG: {change['title']}. {change['change']}",
diff --git a/experiments/reason-review/reason_review/runner.py b/experiments/reason-review/reason_review/runner.py
index 0bc5c8cf..13caa4d6 100644
--- a/experiments/reason-review/reason_review/runner.py
+++ b/experiments/reason-review/reason_review/runner.py
@@ -63,22 +63,22 @@ def source(arm: str, at: dict) -> str:
 
 def asker(arm: str, answers: Answers, send=models.send, errors: list | None = None):
     """``errors`` holds the first error of the run: after it nothing more is sent, also not by a case already under way."""
-    commit = freeze.commit()
+    commit, call = freeze.commit(), freeze.call()
 
     def ask(role, model, text, schema, change_id, seed, at) -> dict:
         origin = source(arm, at)
         key = answers.key(origin, change_id, at)
         request = hashlib.sha256(text.encode()).hexdigest()
         if stored := answers.found.get(key):
-            if (stored["request_sha256"], stored["model"]) != (request, model):
-                raise freeze.Refused(f"the stored answer {key} belongs to another request")
+            if (stored["request_sha256"], stored["model"], stored.get("call")) != (request, model, call):
+                raise freeze.Refused(f"the stored answer {key} belongs to another request or to another call")
             return stored
         if origin != arm:
             raise freeze.Refused(f"arm {origin} holds no answer {key}: run it first")
         if errors:
             raise freeze.Refused("stopped after an error")
         answer = send(model, text, schema, change_id=change_id, seed=seed)
-        record = {"arm": arm, "change": change_id, **at, "request_sha256": request, "commit": commit, **answer}
+        record = {"arm": arm, "change": change_id, **at, "request_sha256": request, "commit": commit, "call": call, **answer}
         answers.write(arm, record)
         answers.found[key] = record
         return record
@@ -94,11 +94,13 @@ def run(arm: str, folder: Path, send=models.send, say=print) -> None:
 def _run(arm: str, answers: Answers, send, say) -> None:
     given = ARMS[arm]
     freeze.check()
+    if strangers := sorted({key[0] for key, record in answers.found.items() if record.get("call") != freeze.call()}):
+        raise freeze.Refused(f"stored answers of {', '.join(strangers)} belong to another call")  # of any arm, borrowed or not
     if given.get("instruction") == "gepa":
         optimise.check_winner()
     answers.folder.mkdir(parents=True, exist_ok=True)
     instruction = config.INSTRUCTIONS[given.get("instruction", "hand")]
-    files = {"cases": config.CASES, "rule": freeze.RULE, "reader": instruction, "critic": config.INSTRUCTIONS["critic"]}
+    files = {"cases": config.CASES, "rule": freeze.RULE, "call": freeze.CALL, "reader": instruction, "critic": config.INSTRUCTIONS["critic"]}
     hashes = {name: hashlib.sha256(file.read_bytes()).hexdigest() for name, file in files.items()}
     answers.write(arm, {"arm": arm, "start": {"commit": freeze.commit(), "sha256": hashes, "switches": given}})
     errors: list[BaseException] = []
```
