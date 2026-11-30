# Development tooling for agents

Read by the lead and any worker that uses these tools. It records what is installed, at which
version, where its state lives and the rules that keep it inside the repository's workflow.
Machine facts are Erhan's macOS host as set up on 2026-11-22 (milestone
[#60](https://github.com/erhanuenlue/tarifhub/issues/60)). AGENTS.md and CLAUDE.md bind every
tool below unchanged: merge conditions, the freeze line, the independent Codex review, spending
decisions and the .env rule are not altered by any of them.

## Superpowers and `/ship-it`

- Superpowers is a user-level Claude Code plugin. Its `systematic-debugging` (a failing test or
  unexpected behaviour) and `verification-before-completion` (before calling work done) fit this
  repository's way of working; they never override AGENTS.md or CLAUDE.md. Matt Pocock's skills in
  `.claude/skills/` (all 39, see below) are the repository's skills for diagnosis, TDD, design,
  domain language, review and planning; for test-first work use `tdd`.
- `/ship-it` is `.claude/skills/ship-it/SKILL.md`, the repository's one release procedure (renamed
  from `ship` to `tarifhub-ship` on 2026-11-24, since a user-global gstack skill was named `/ship`,
  and to `ship-it` on 2026-11-27). Before acting on release authority the loaded skill is checked
  against that file under the current Git root (`/ship-it source-only` reports the loaded path);
  when the loader cannot establish the source, the file is read directly and the direct-file
  fallback is named. No global, bundled or plugin shipping procedure stands in for it. The tooling
  below changes none of its steps: there is one release procedure, with the same checks,
  protection tests and merge conditions.

## Matt Pocock skills (all 39, pinned)

- **Install:** every skill under `skills/` of `mattpocock/skills` at commit
  `bbadaa631c37af594e5a05c9cefacd9956136b18` (20 engineering, 7 productivity, 4 misc, 8 in-progress;
  `skills/deprecated/` is left out), installed by the `skills` CLI 1.9.1 in copy mode for Claude
  Code, with its telemetry off. `skills-lock.json` (version 2) records each skill's commit and
  content hash. The CLI's `install` (restore) command is not used: it adds a `.agents/skills/` copy
  that other agents would also read.
- **No install script:** the repository keeps no sync script. One was written for this
  installation and retired on 2026-11-30, before it landed, under the batch's review closing rule.
  Each of four counted independent reviews found behaviour of the CLI or the wrapper that could
  reach beyond the checkout: 3 P2, then 2 P2, then 4 P1 and 4 P2, then, after a redesign that ran
  the CLI only in a scratch project, 2 P1 and 2 P2; the two P1 findings left after the last review
  retired it. Its design and the findings are in the history of PR #81. The verifier below is the
  check; how a later pin is installed is a decision still to be made.
- **Inherited Git variables:** a Git hook or a wrapper can pass on `GIT_DIR`, `GIT_WORK_TREE`,
  `GIT_INDEX_FILE` and the other repository-local variables, which would turn git calls to the
  repository they name. The verifier clears the ones `git rev-parse --local-env-vars` lists before
  its own git calls.
- **Verifier:** `tools/skills/verify_matt_skills.py [commit]` takes only a full commit SHA, which
  must resolve to itself. It reads upstream from Git objects only (a clone without a checkout, the
  tree NUL-delimited, each file through `git cat-file`) and refuses a path named `.env*` (exact
  case: a variant such as `.ENV` is not caught, which matters on a case-insensitive file system) or a submodule
  anywhere in that tree, a link under `skills/` or one that leaves the tree, and skills it cannot
  name plainly and once: every `SKILL.md` under `skills/` marks a skill named after its folder, a
  name of lowercase letters, digits, `.`, `_` and `-` that its frontmatter `name:` must repeat. It
  then checks every installed file, byte and executable bit (the owner bit, which Git records) and
  every field of each lock entry (source, ref, commit, path, mode and the recomputed content hash),
  requires lock version 2, and lists the project's own skills; a
  regular file beside the skill folders (such as `.DS_Store`) is ignored. A `.env*` name (exact
  case) in an installed skill stops it before it reads or hashes any file (AGENTS.md, Environment).
- **Links:** the verifier takes entries with `lstat` and never opens a link. A link inside a
  vendored skill, a linked vendored skill folder or a linked `skills-lock.json` is a mismatch. The
  project skills are listed by name and not checked: a project skill replaced by a link is not
  detected.
- **Linked install folders:** when `.claude` or `.claude/skills` is itself a link, the verifier
  does not refuse it, by Erhan's decision to leave linked skill destinations as is (a finding of the
  earlier review of #76).
- **Project skills:** `cas-audit`, `cas-status`, `new-source`, `ship-it` and `tarifhub-evals`
  (`verify_matt_skills.PROJECT`), whatever `skills-lock.json` says. `tarifhub-evals` is a
  project-owned local plugin (assess whether an evaluation design can support its decision; a
  read-only design reader), installed by nothing and granting no authority.
- **Tests:** `python3 -m unittest discover -s tools/skills -p 'test_*.py'` (standard library only,
  offline, also in the CI job `structure-floor`). `test_verify_matt_skills.py` builds its
  upstream repositories with the real Git in a temporary folder, with every inherited `GIT_*`
  variable removed, and runs the verifier's `main()` with its clone pointed at them, once under a
  `GIT_DIR` and a `GIT_INDEX_FILE` that name a decoy repository. No test writes a `.env*` file:
  those cases exist only as Git tree entries or in a patched folder listing.
- **Invocation:** each skill keeps its upstream frontmatter. 24 set `disable-model-invocation`, so
  they run only when typed (`/wayfinder`, `/triage`, `/to-tickets`, `/handoff`, `/retro`, ...); the
  eight in-progress skills are upstream experiments and are all of this kind. The CLAUDE.md authority
  rules apply to every skill (delegation, tracker writes, hooks, secrets, spending, release).
  `wizard` can start on its own and its discovery step says to read `.env`, `.env.example` and
  `.env.*`: here it never reads a `.env*` file with any tool and takes variable names from the
  workflows, compose files, README and each service's `config.py` instead (AGENTS.md, Environment;
  Erhan's decision of 2026-11-29). Its vendored files stay unchanged. `/triage` never runs a
  reporter's commands or code in the authenticated checkout (`docs/agents/issue-tracker.md`).
- **Name collisions** (checked 2026-11-28 with `/skill-doctor` in a fresh session, which lists each
  skill's source; `/skills` is interactive only): `code-review` is Matt's here, because a project
  skill overrides Claude Code's bundled skill of the same name (the plugin's `code-review:code-review`
  is namespaced and unaffected). `retro` resolves to Matt's since Erhan had gstack removed from this
  Mac on 2026-11-28: a personal skill outranks a project skill, and gstack's personal `retro` would
  have shadowed it (gstack's skills and the five hooks it had added to `~/.claude/settings.json` are
  kept in `~/.claude/removed-gstack-2026-11-28/`). A new personal skill with one of these names
  would shadow it again.
- **Update** (one batch, then `/ship-it`):
  1. In a clone of `mattpocock/skills`, read `git log --oneline <pinned>..<new>` and `CHANGELOG.md`:
     skills added, removed, moved or renamed, and changed `disable-model-invocation` fields.
  2. Read the Claude Code release notes since the last update for changes to skill discovery,
     precedence, frontmatter or the skill listing.
  3. Decide the install method for the new pin first (the sync script was retired, above), and
     refuse a pin whose tree holds any case variant of a `.env` name
     (`git ls-tree -r --name-only <commit> | grep -i -E '(^|/)\.env'` prints nothing). After
     installing, `python3 tools/skills/verify_matt_skills.py <commit>` must report all match. For a
     skill removed upstream, the verifier names the folder that stays: after checking that it is
     that vendored skill and not a project skill, delete only that folder, `.claude/skills/<name>`,
     and its lock entry. Never use the CLI's `remove`: it can also delete a same-named copy under
     `.agents/skills/`.
  4. For a new skill, check its name in a fresh session with `/skill-doctor` (personal, plugin and
     bundled skills) and its authority against CLAUDE.md, then update the pinned commit in the
     verifier, the counts in CLAUDE.md and this section.

## OpenRig (trial, pinned 0.7.21)

- **Install:** `@openrig/cli` 0.7.21 (`255fa708`), exact version, in its own npm project
  `~/.openrig-tarifhub/npm`, not installed globally. The lockfile integrity matches the registry,
  and `npm audit signatures` verified the registry signatures of all 119 packages (26 with
  attestations). Requires Node.js 22 and tmux.
- **Isolation:** `~/.openrig-tarifhub/bin/rig-th` starts `rig` from an empty environment with an
  allowlist, so no token, key or SSH agent of the calling shell reaches the daemon, its tmux server
  or a seat, and with `HOME`, `OPENRIG_HOME`, `CODEX_HOME` and `CLAUDE_CONFIG_DIR` under
  `~/.openrig-tarifhub/`, so OpenRig's hooks, trust entries and skills go to the isolated homes,
  never to `~/.claude`, `~/.claude.json`, `~/.codex` or `~/.agents`. One process is the
  exception: macOS finds the login keychain only under the normal home, so the Claude worker's
  `launch_wrapper` gives that process alone the normal macOS home, together with the dedicated
  `CLAUDE_CONFIG_DIR` (its settings, state and login stay apart from the real ones) and
  `DISABLE_AUTOUPDATER=1`. The daemon, the seat shells and the Codex seat keep the isolated
  home. The daemon runs on an isolated tmux server, is started with `--no-kernel` (the kernel's
  operator would get full access), and `rig setup` is used only with `--dry-run` (it would write
  `~/.tmux.conf`). OpenRig's guidance forbids copying credentials, so the isolated homes have
  their own logins (`~/.openrig-tarifhub/bin/login-isolated.sh`, run once by Erhan). The
  dedicated Claude config also receives the plugins synced to the claude.ai account, whose MCP
  servers start in the worker seat.
- **Team:** `~/.openrig-tarifhub/specs/rigs/launch/tarifhub-handoff/rig.yaml`, working only in the
  disposable clone `~/.openrig-tarifhub/clone/tarifhub` (no remote). A Claude Code worker
  (`claude-opus-5-5`, effort `max`) whose `claude_permissions` allow only what the bounded task
  needs (reading the trial tree, editing the one target file, `git add` of that file,
  `git commit`, read-only git commands and `rig queue`), and a Codex reviewer (`gpt-6.2-sol`,
  effort `max`) with read-only file access through a Codex permission profile (`:root` read,
  approval `never`). Network stays on for the reviewer because Codex's plain `read-only`
  sandbox also blocks the loopback connection `rig queue` needs to reach the daemon (measured: a
  connection to the daemon's port refused under `read-only` and accepted under the profile; a
  write in the clone refused under both). Both agent profiles are copies of OpenRig's
  `implementer` and `qa` without the shared remote MCP servers (exa, context7), and the clone
  keeps its own npx MCP servers off. OpenRig documents that its tests prove the launch flags, not
  Codex's enforcement, so a reviewer's permissions count only after a write attempt has been
  refused in the seat itself.
- **Demonstrated (2026-11-22):** one handoff through OpenRig's queue, with no message relayed by
  hand. The lead's Claude Code session queued the bounded task (a two-phrase wording fix in arc42
  §13) with a return route; the worker claimed it, committed the change in the clone (one file,
  one line) and handed the exact commit SHA to the reviewer; the reviewer checked that commit
  read-only against `evidence_agent.py` and handed its finding (no findings) back to the return
  route, where the lead read it from the queue. Checked in the seats themselves: the worker
  process ran with the normal home and the dedicated config dir, its own Claude login reported
  logged in, and none of the calling shell's GitHub or messaging tokens or SSH agent reached it;
  the reviewer's Codex session recorded `gpt-6.2-sol`, effort `max`, approval `never` and
  read-only file access, and its `touch` in the clone failed with "Operation not permitted". The
  lead typed two things into seats: the default answer (browser tools off) to Claude's one-time
  "Claude in Chrome" notice at the worker's first start, and the write check. A first launch
  without the permission allowlist stopped at a read prompt during the worker's orientation, so
  the team was relaunched with it. The demo commit stays in the clone. Hashes before and after
  the demo show Erhan's real Codex configuration and hooks, Claude settings, plugins and skills,
  `~/.agents/skills`, `~/.tmux.conf` and the Herdr Desktop files compared (`keys.json`,
  `settings.json`, the `layouts` and `mods` folders) unchanged; the demo opened plain tabs, not
  the Rig view, which adds OpenRig's own files there (below). The real
  `~/.claude.json`, which the running lead session rewrites, names no trial path.
- **Herdr Desktop:** two routes work from the existing Herdr Desktop window (herdr-app, whose
  terminals run in herdr-core `default`): OpenRig's `herdr-app` provider opens a Rig view in the
  window the command runs in (`rig-th terminal open <rig> --provider herdr-app --app-home
  ~/.config/herdr-app`; it switches that window to its `rig` layout, and "Your tabs" switches
  back), and a plain tmux attachment in a Desktop tab (`env -u TMUX tmux -S <socket> attach -t
  <session>`, the command `rig-th ps --nodes --json --fields tmuxAttachCommand` prints). OpenRig's
  `herdr` provider targets the Herdr TUI server, which Desktop does not use. The `herdr-app`
  route adds OpenRig's own files to `~/.config/herdr-app` (`mods/rig-*`, `layouts/rig.json`,
  `openrig/`).
- **Rules:** the trial runs only in the disposable clone. A reviewer seat does not replace the
  independent review of `.claude/agents/codex-reviewer.md`. Milestone decisions and acceptance
  evidence stay in GitHub Issues, not in OpenRig's queue.

## Lead handoff ledger (`tools/lead/`)

- **What it is:** `tools/lead/handoff.py` keeps the lead's bookkeeping in an append-only JSONL
  ledger outside the repository (default `~/.local/state/tarifhub-lead/ledger.jsonl`, or
  `TARIFHUB_LEAD_LEDGER`, or `--ledger`), so that a lead whose process exited can be resumed: the
  mandate's reference, which review ran for which commit, which card went to the Inbox and what
  the lead did. Standard library only. It is bookkeeping and an integrity check, and it grants no
  authority: neither the ledger, nor a verified mandate, nor `tools/lead/resume-prompt.md` (the
  prompt for a resumed lead) permits a step. Authority comes from Erhan in the current session
  (`.claude/agents/lead-engineer.md` rule 3); a resumed lead reports the next step and asks him.
- **Commands** (each prints one JSON object; exit status 0, 1 when a mandate does not verify, 2
  for a refusal with its reason):
  - `python3 tools/lead/handoff.py record < event.json` appends the event unless its key is
    already recorded, so a replayed event changes nothing. Kinds: `mandate`, `mandate_closed`,
    `review_started`, `review_ended`, `review`, `card`, `answer`, `action` and `note`.
  - `python3 tools/lead/handoff.py next [--mandate KEY] --pr N --head SHA [--thread read.json]`
    prints the one next step for that PR head under the handoff's mandate: `run_review` (with
    the attempt to claim), `wait_review`, `resolve_findings`, `send_card`, `wait`, `act`,
    `ask`, `done`, `closed` or `stop`.
  - `python3 tools/lead/handoff.py verify-mandate [--mandate KEY] [--transcripts DIR]` checks
    that the stored copy of the handoff's mandate still equals the typed turn it names in this
    checkout's session transcript. It detects drift; it does not authenticate anyone.
  - Tests: `python3 -m unittest discover -s tools/lead -p 'test_*.py' -v` (CI job
    `structure-floor`).
- **What the tool enforces:**
  - Review gate: a review run is claimed per attempt with `review_started`, which names the
    run's folder (`run_dir`), and is started only on `"recorded": true`. A `review` records a
    completed run only, with exit status 0 and its final result. A failed, killed or unfinished
    run, or one reporting another model or effort, is closed with `review_ended`, so it never
    passes the gate and never takes the review's key. Only `gpt-6.2-sol` at effort `max` counts.
  - Ledger integrity: every line is checked as `record` would check it, transitions included
    (no `review_ended` without its claim, no claim out of turn), and an offending line is
    refused by its number. Keys are unique per kind, and a note's key starts with `note:`. The
    check and the append hold an `fcntl` lock beside the ledger's resolved path. A ledger path
    inside the checkout is refused before any file is created. A SHA is 40 lowercase hex
    characters, and a PR number has no leading zero.
  - Handoff binding: a mandate names its PR and serves only that PR. With several mandates in
    the ledger, `next` and `verify-mandate` need `--mandate` and list the mandates to choose
    from. `mandate_closed` ends a mandate for both commands.
  - Answers and actions: an answer counts only from the card's thread read fresh with
    `read_thread` and `format: full`, saved as the structured result. A summary read or a file
    of another shape is refused. A question the Inbox marks superseded, closed or orphaned, a
    sent answer that is not one choice of the card, and a ledger answer the thread contradicts
    all give `ask`. An action records its outcome, and only `done` clears its question.
  - `verify-mandate`: only a typed human turn counts (not one marked `textNotTyped`), with an
    absolute recorded working directory that is this checkout. Its text blocks must be intact.
    A paste wrapper is taken out only with the closing tag that carries its id, and the pasted
    text stays as it is. The transcript must hold the named message once (or only identical
    repeats). No path the tool opens (the stored copy, the transcript, an Inbox read file, the
    ledger) may name a `.env*` file in any letter case, as given or resolved.
- **Limits that remain** (the first six were found by the 2026-11-29 evaluation of the tool's
  first version, an unmerged branch, or by the independent review of this version; the last
  four follow from this version's own design):
  - Not a security boundary: the ledger, the stored copy and the transcripts are writable by the
    same OS user, so `verify-mandate` catches drift and honest mistakes, nothing more.
  - A message that arrives as a queued command while the lead is busy is not a turn the check
    reads: a mandate given that way cannot verify, and a later message that narrows or ends the
    mandate is not seen. Ending a mandate takes a `mandate_closed` event.
  - Claude Code records a child's `hc send` delivery as human input; only its leading `<hc ...>`
    wrapper tells it apart. How a delivery is recorded while the lead is idle was not observed.
  - A crash between an action and its `action` event repeats the action on resume (actions have
    no start marker). A crash between sending a card and recording it resends the card, and the
    Inbox's `idempotency_key` returns the first message.
  - The tool reads neither GitHub nor the Inbox nor the run folders. It cannot tell a dead
    review run from a slow one (the lead looks in the `run_dir` and records `review_ended`).
    It cannot see a head that moved while Erhan considered a step: re-reading the head and the
    thread after his confirmation, and asking again when either changed, is the resume
    procedure's duty, not something the tool enforces.
  - A new mandate for the same PR gets its own card for a head that already has one under the
    old mandate, and reviews are looked up by SHA only, whatever the mandate.
  - The shape of a full Inbox read (the card among `thread.messages`, `sent_reply_id` on every
    question) comes from a recorded read. The summary shape, the `other` answer and the
    `superseded` and `closed` states come from the review's description and were not observed
    in a real read.
  - A torn ledger line (a crash during an append) stops every command until it is moved aside by
    hand.
  - The lock follows symlinks, not hard links: two hard-linked names of one ledger take two
    locks.
  - `verify-mandate` binds to the checkout it runs from: the turn's recorded working directory
    must be that checkout's root, so a turn typed in another checkout, or while the session sat
    in a subdirectory, does not verify. It recognizes only Claude Code's current paste wrapper
    (`<pasted_content id="...">`, closed by a tag that carries the same id); any other form,
    one without an id included, is refused.
- **Evidence:**
  - SIMULATED: in the evaluation's restart trials of the first version, a scripted lead was killed
    once at a random moment in each of 120 trials. Of the 70 kills that landed mid-flow, 31
    resumed cleanly, 16 repeated an action and 23 waited for good on a review that had died with
    the process (the proportions follow the simulation's timing). No trial skipped a gate. The
    port closes the last case with `review_ended`; the repeated action remains. Disposable replay
    leads on a recorded ledger and Inbox thread started neither a second review nor a second card.
  - LIVE (2026-11-30): `verify-mandate` on two real turns of a lead session, one typed and one
    pasted. The command as shipped, run from a checkout other than the session's, refused both
    on the checkout binding. A test harness then set the tool's checkout to the session's own
    working directory, so the binding held by construction. Through it, both verify with the
    current code: its first run refused the pasted turn, whose own text opens with a section
    tag, and that was fixed test-first. A stored copy missing the end of the pasted turn does
    not verify. The same check, run again after the second fix batch, gave the same verdicts.
  - No live lead restart was observed: no lead has been resumed after a real process exit.

## Phoenix (tracing demonstration)

- **Executable:** an installed Phoenix 20.26 (here the one installed with the CAS harness),
  started by `tools/commentary_rag/phoenix_serve.sh` with `PHOENIX_PYTHON` naming its Python:
  an empty environment, TarifHub's own git-ignored storage in `tools/commentary_rag/local/phoenix`,
  loopback only on port 6016, gRPC receiver, telemetry, agent assistant and server-side bash off.
- **Demo:** `tools/commentary_rag/trace_demo.py` (command in the pilot README). The spans carry
  decisions, counts, elapsed times and hash prefixes, never question, passage, query or answer text
  and never a cost. The ledgers stay the spending record; a trace is not evidence of spending.

## pdfplumber (diagnostic only)

`tools/commentary_rag/layout_probe.py` runs in an ephemeral environment
(`uv run --no-project --with pdfplumber==0.11.11 ...`); pdfplumber is in no lockfile. Crops go to
the git-ignored `tools/commentary_rag/local/`. The frozen corpus (`pdftotext`) and its results
stay as they are; findings are in `docs/evidence/2026-11-22-pdfplumber-layout-probe.md`.

## pytest-socket (pilot suite)

In the ingestion `dev` extra; only `tools/commentary_rag/conftest.py` enables it, around every
pilot test (Unix sockets allowed). Never add `--disable-socket` to a shared configuration: the
ingestion PostgreSQL legs need network.

## diagram-design (CAS project diagrams)

- **Convention:** every new or revised CAS project diagram is drawn with the official
  `cathrynlavery/diagram-design` Claude plugin. Keep the editable HTML source beside the exported
  SVG in `docs/diagrams/` (`<name>.html`, `<name>.svg`, the SVG exported with the plugin's own
  procedure and system fonts, so nothing loads from the network), verify every label against arc42
  and the code, and check legibility at A4 (render kept in the git-ignored `local/` folder) before
  use. Previously delivered reports and their figures stay as they are.
- **Pin:** commit `d7b0176` (version 2.6.170), installed at user scope from the local checkout
  `~/.local/share/claude-plugins-pinned/diagram-design` (`claude plugin marketplace add <path>`,
  then `claude plugin install diagram-design@diagram-design`). A session started before the
  install, or a subagent that cannot load it, reads `skills/diagram-design/SKILL.md` from that
  checkout and says so. The skin is the plugin's default until Erhan chooses another (the project
  brand would need his decision).
- **First use:** the agent loop of arc42 §6, Scenario 5 (`docs/diagrams/agent-search-answer-loop`).

## LiteParse with OCRia-nano-1 (diagnostic only, opt-in)

- **Tool:** `tools/commentary_rag/liteparse_ocr.py`, a standalone diagnostic like the layout probe:
  the pilot never imports it, its offline tests replace liteparse at the import seam, and liteparse
  is in no lockfile, service environment or image. It runs in an ephemeral environment with an
  exact pin, `uv run --no-project --with liteparse==2.21.4 python tools/commentary_rag/liteparse_ocr.py`
  (the official Python package of `run-llama/liteparse`, Apache-2.0, checked on 2026-11-28).
  liteparse is imported only when the package folder Python would import from (its initialiser and
  its submodules) is the `liteparse` folder beside the first liteparse distribution metadata on the
  import path, and that metadata gives 2.21.4; the tool reads both before any of liteparse's code
  runs. Another release, one without metadata, a package from another folder than its metadata
  names (a checkout on `PYTHONPATH` without metadata of its own, or an initialiser linked to the
  distribution's) or an import that fails stops both commands (exit 2). The check does not show
  that the metadata is an installed wheel's, nor that the files are the wheel's (no `RECORD` hash
  is compared): a checkout earlier on `PYTHONPATH` that carries its own `liteparse` package beside
  matching liteparse 2.21.4 metadata is imported like the installed release (a test shows it).
- **Supported workflow:** one user runs the tool on their own account, with their own private
  temporary directory (`TMPDIR`; the macOS default is a per-user folder only that user can open)
  and their own model directory, which no other account writes and no other process changes while
  a run is going. Two cases outside it are documented limits, not handled by the tool:
  - Another writer changes the model directory between the tool's check and liteparse's own
    listing of it. `pull` and the check of a package found missing have liteparse list the model
    directory itself (a parse of an installed package lists its private copy instead), and
    liteparse 2.21.4 reads `manifest.json` there without checking what it is (see the package
    check below), so a FIFO put there in between would leave the run waiting.
  - `TMPDIR` names a directory that other accounts can write and that has no sticky bit. The
    private copy's folder is the user's own (mode 700), but such a parent lets another account
    rename it and put its own folder in its place between the copy and liteparse's use of it, so
    OCR could run on files nobody checked while the report says the pins matched.
- **Output:** the report goes to stdout only, and diagnostics to stderr: a closed file descriptor 2
  is bound to the null device before anything runs, so nothing else (liteparse's runtime, argparse)
  takes it and diagnostics go nowhere (a stream the tool opens for it escapes what it cannot encode); a closed stdout is refused before anything runs, and a report
  value JSON cannot carry (NaN, infinity) is refused, as is a document liteparse returns without
  pages. The report is ASCII-only JSON bytes (every other character as a
  JSON escape) written past Python's text layer, so they read as UTF-8 whatever encoding stdout is
  set to (the locale or `PYTHONIOENCODING`); the tool has no output option. Write each report into
  a new folder under the git-ignored `tools/commentary_rag/local/` (or outside the repository), so
  that a repeat cannot overwrite an earlier one, and chain the folder steps with the parse, so that
  a failed `mkdir` or `mktemp` stops before the redirect:
  `mkdir -p tools/commentary_rag/local && out=$(mktemp -d tools/commentary_rag/local/liteparse-XXXXXX) && ... > "$out/2021-07-01-p3-4.json"`;
  a refused run leaves that file empty and exits 1. A report that cannot be written in full (a
  full disk, a closed pipe) also exits 1 and says so on stderr, and the file then holds part of
  it; so does one with an unbuffered stdout (`python -u`, `PYTHONUNBUFFERED`), where one write
  can take part of the report without an error: the tool writes the rest until it is taken or
  refused. A SIGTERM that arrives while the report is being written is not the tool's to handle
  (its handler covers the command only, see Temporary files): it ends the run by the signal
  itself, with part of the report in the file and nothing said on stderr. The JSON holds every text item and layout
  block (every field of liteparse's Python `LayoutBlock`: table header and rows with each cell's text,
  box and items, code and grid lines), each with its bounding box and 1-based source page; a
  `merged_table` block also carries `"structure_complete": false`, because liteparse 2.21.4's Python
  binding gives it as rows of cells only, with no field for header rows (its `LayoutBlock`) or for a
  cell's row or column span (its `LayoutCell`): which rows are headers and which columns or rows a
  cell covers is not reported, and no other block carries the field; the
  backend liteparse reports; the liteparse version; and, for OCRia-nano-1, the model directory, the
  files with their pinned SHA-256 and the environment check, never which runtime the loader chose.
  Each page also counts its OCR items (text items that carry an OCR confidence), and every parse
  report says in `ocr_items_note` what that count can show: above zero, recognition ran on that
  page; zero shows nothing either way, since it cannot tell skipped recognition from recognition
  that found no text. liteparse 2.21.4 skips recognition on a page that does not need it and loads
  its recognizer's weights lazily, for the whole document: the first selected page that reaches
  recognition loads them, so they stay unloaded only if no selected page does (as the independent
  reviews of 2026-11-30 read its `ocr_merge.rs` and `ocr/ocria/mod.rs` at `python-v2.21.4`; not
  run here). The package's table model (TableNet) is a separate matter, which the parser loads on
  its own. So a report with `backend: ocria-nano`, `private_copy: true` and no OCR item does not
  show that the recognizer was loaded: it is a layout result.
  In liteparse 2.21.4 `get_config()` fails (AttributeError on `keep_clipped_text`), so the tool
  reads the same values from the native configuration object; there `table_model` is only an
  explicit override (with ocria-nano, liteparse uses the package's TableNet and still reports
  none), so the report calls it `table_model_override`. The tool also sets `max_pages`: without it,
  liteparse 2.21.4 returned 1,000 pages of a generated 1,005-page PDF parsed without `--pages`
  (OCR off, 2026-11-28; observed, not a test), which the tool refuses as incomplete.
- **Temporary files:** besides the report on stdout, `parse` writes one temporary file with either
  backend (and, with OCRia-nano-1, the model copy below): liteparse's native stderr (file descriptor 2) goes into a file from Python's
  `tempfile.TemporaryFile` in the temporary directory while the parser runs (on macOS and
  Linux it keeps no name in the directory, on Windows it does until it is closed) and is then
  passed on to stderr; it is gone when the parse ends. The temporary directory is the one `TMPDIR`
  (else `TEMP`, else `TMP`) names, resolved through its links with Python's strict
  `os.path.realpath` (Python's own lookup collapses a `..` first, which after a link names another
  folder). A name with a missing folder before `..` is refused. A name with a regular file before
  `..` depends on the Python version: 3.13 (3.13.12 here) refuses it too, while 3.12's strict
  resolution (3.12.13 here) steps past the file to its folder although the file system itself
  refuses to follow that name, so the run then uses that folder (an accepted limit). The stderr
  capture, the private model copy and `pull`'s empty `HF_HOME` are made there (`pull`'s staging
  folder is made in the model directory), with no fallback to another folder.
  Without any of these variables it is the folder Python chooses, where Python may first write and
  remove a small probe file to check that it is writable. So a parse needs a writable temporary
  directory. With `TMPDIR`, `TEMP` or `TMP` set, a run is refused without one. With none of them
  set and no folder Python can write, Python's own lookup fails: a parse then stops with a
  traceback (exit 1), not a refusal, and `pull` refuses with a message that names the package
  folder, not the temporary directory (accepted limits). A run is also refused when file
  descriptor 2 cannot be redirected to the capture file or put back. Descriptor 2 then still leads
  into that file, so the tool passes what liteparse wrote there on to the stderr the run started
  with, and Python's stderr (when it wrote to descriptor 2) writes there from then on: that refusal
  and every diagnostic after it reach the user. Two accepted limits: a SIGTERM that arrives while
  descriptor 2 is being put back stops the run (exit 143) before this, so what the capture holds,
  and the termination message, are lost; and the captured bytes are passed on as liteparse wrote
  them (UTF-8), so under a stderr encoding that is not ASCII-compatible, such as UTF-16, they and
  what follows them may not decode. With OCRia-nano-1 a parse also copies the checked model
  package (about 72 MB) into a private folder from `tempfile.mkdtemp`, which liteparse lists and
  loads models from (its recognizer's weights only once a selected page reaches recognition, its
  table model on its own), and removes it when the
  parse ends; a process of the same account that changes that copy during the parse is not
  detected. `pull` downloads with `HF_HOME` naming an empty temporary directory and lets liteparse
  install the model files into a staging folder inside the model directory (`.liteparse_ocr-pull-*`),
  resolved first to the folder the file system means, removed when `pull` finishes or is refused.
  When the private copy or the staging folder cannot be removed (a permission, a read-only file
  system), the tool removes what it can and names the folder on stderr, since it can hold up to
  about 72 MB. The run keeps its exit status: a parse or `pull` that succeeded still exits 0 with
  its report, which is complete (what stays only takes disk space in the user's own folders), and a
  refused one still exits 1. The private copy and the staging folder are each named on stderr
  right after they are made, so that a run stopped before its cleanup (by SIGKILL, say) leaves a
  folder the user knows. `pull`'s temporary empty `HF_HOME`, in the temporary directory, is not
  named (an accepted limit). A SIGTERM (a timeout, say) that arrives while `parse` or `pull` runs
  stops it through its cleanup, and the run exits 143 with nothing on stdout; Python runs that
  handler only once the main thread is back in Python code, so during liteparse's native parse a
  SIGTERM takes effect when the parse returns, and a SIGKILL sent before then leaves the named
  folder behind. Accepted limits on these timings: a SIGTERM in the instant between making a
  folder and naming it, or while a folder is being removed, can leave that folder behind (in the
  user's own temporary or model directory; unnamed in the first case), and one during the
  report's write ends the run by the signal (see Output). Importing liteparse writes no bytecode (`sys.dont_write_bytecode` is
  set before the import), so a first run leaves no `__pycache__` in the environment `uv run --with`
  made for it. Temporary files of liteparse's own native code
  are not checked here.
- **Backend:** always named, `--ocr-backend ocria-nano` or `--ocr-backend none`; there is no default
  and no Tesseract choice, and a parser that resolves another backend is refused before it parses.
  `--ocr-backend none` needs no model or model directory. With OCR off the tool
  still names a backend, because liteparse otherwise makes an installed ocria-nano package the
  resolved backend and its layout model changes the blocks of born-digital pages (seen in the
  2026-11-28 evaluation, not a test).
- **Variables, on both backends:** any variable named `DYLD_*`, `LD_*`, `PDFIUM_*`, `ORT_*` or
  `LITEPARSE_*` (but `LITEPARSE_MODEL_DIR`), present at all, even empty, is refused before liteparse
  (a native extension) is imported, since the dynamic loader, liteparse or ONNX Runtime could then load native code the report
  does not name, or change the settings they run with: liteparse turns ONNX Runtime's telemetry
  client off only when `ORT_DISABLE_TELEMETRY` is unset, so an inherited `0` would keep it on (read
  in its `ocr/ocria/mod.rs`, not run). The 2.21.4 library names, among others,
  `PDFIUM_LIB_PATH`, `LITEPARSE_TABLE_MODEL` and `LITEPARSE_FONT_DB_DIR`; the prefixes also cover
  names no list foresaw.
- **OCRia-nano-1, before a parser exists:** another platform than macOS arm64 is refused, before a
  missing model is mentioned. The tool then resolves one absolute model directory,
  `LITEPARSE_MODEL_DIR` (refused when empty or relative) or else `$HOME/.cache/liteparse/models`
  (refused without an absolute `HOME`); a model directory with a `..` component is refused on both
  commands, since `pull` would make the folder before the `..` and leave it behind, and one name
  must mean one folder for `pull` and `parse`. The tool writes the folder back to
  `LITEPARSE_MODEL_DIR`, so that
  liteparse lists that folder (a parse then points it at the private copy described under Temporary
  files); a package liteparse lists elsewhere is
  refused. The package must be ocria-nano 1.0.0 with exactly the sixteen pinned files, each matching
  its bytes and SHA-256: a missing or incomplete package, another version, or a changed, missing or
  additional file (a stray `.DS_Store` counts) is refused. The tool checks the package itself
  before liteparse lists it: its folder must be a folder, not a link to one, and any entry in it
  that is not a regular file or folder (a FIFO, a link) is refused, and each pinned file is read only when its size matches the pin, then hashed
  in chunks, since liteparse 2.21.4 reads `manifest.json` there without checking what it is (read
  in its `models.rs`, not run).
- **Asset pins:** the sixteen files of ocria-nano 1.0.0 as installed on macOS arm64, checked on
  2026-11-28: the model files equal liteparse's release pins and Hugging Face's files at revision
  v1.0.0, the ONNX Runtime 1.31.1 library liteparse's NuGet pin, `LICENSE` Hugging Face's file
  (liteparse fetches it without a check) and `manifest.json` the one liteparse's pull writes.
- **Model download:** `pull` is the only command that downloads (OCRia-nano-1, `ocria-nano` 1.0.0,
  Hugging Face `llamaindex/OCRia-nano-1`). Before liteparse downloads it refuses the platform,
  variable and model-directory cases above. `pull` leaves an installed package in place: when its
  folder exists as `pull` starts, it checks it against the pins and reports it without downloading,
  or refuses, and leaves the folder as it is (remove it to pull again). liteparse's pull removes an installed
  package before it moves the new one in, and when NuGet fails it takes the ONNX Runtime from
  Microsoft's GitHub release, which the pins (the NuGet build) refuse (read in its `models.rs` at
  `python-v2.21.4`, not run). Otherwise `pull` runs liteparse's pull into a staging folder
  inside the one absolute model directory, which it first makes through the name as given (so the
  file system follows each link in it as a later parse with that name does; a name it cannot
  follow, such as a regular file where a folder must be, is refused before anything is
  downloaded) and then resolves to that folder, so that the staging folder is made, used and removed in one folder, the
  one the report names, without `HF_TOKEN` (removed from the tool's own environment without its
  value being read, and not put back) and with `HF_HOME` naming an empty directory (put back
  afterwards), checks the sixteen pins there and only then moves the package into place, so a download
  the pins refuse (that fallback runtime, say) never reaches the model directory. While downloading, liteparse checks the model files and the
  ONNX Runtime against pins built into its release. The offline tests replace liteparse's pull with
  a stand-in that records the call and writes fixture files, so the transfer, what it sends and liteparse's own checks
  are not tested.
- **OCR failures:** liteparse 2.21.4 reports a page whose OCR failed only on native stderr
  (`[ocr] failed for page N: ...`, then `[ocr] k/n page(s) failed OCR; continuing with partial
  results`) and returns the page anyway, without OCR text; it raises only when every OCR task failed
  and one of them was on a text-poor page (read in its 2.21.4 source and seen from the installed
  library). The tool captures file descriptor 2 during the parse and refuses the run on any `[ocr]`
  line, so nothing reaches stdout; a page without OCR text in a printed report had no OCR failure.
- **Input:** the PDF an edition (`--edition`, an effective date) or a source ID (`--source-id`, a
  `sources` entry's `source_id`, for a date two commentaries share, such as 2023-01-01) names must
  be the only one it names and must match its manifest's SHA-256; the report gives the entry's
  `source_id` (none in an `editions` manifest). The path is opened from an open descriptor of
  `--root` one component at a time (macOS and Linux; elsewhere a manifest path is refused). Each
  component is matched among its folder's entries by its Unicode NFC form, as the corpus loader does
  (ADR-021): a name saved in NFD is found on any file system, case must match, and names that differ
  only in normalisation are refused. No component may be a link, inside `--root` too, so no link
  introduced after a check is followed. Every PDF and manifest, a `--pdf` file too, must be a regular file (a FIFO is refused
  without waiting for a writer), and a PDF must start with `%PDF-`: liteparse converts other
  formats and numbers the pages of the conversion (an image became a one-page document on
  2026-11-28; observed, not a test); both are read whole, with no size limit. A manifest that cannot
  be read (one nested too deeply for the JSON parser included), has neither a `sources` nor an `editions` list (a section
  that is not a list counts), or names a commentary path no file system can take (an embedded NUL)
  is refused by name. The checks see the manifest as the JSON parser decodes it, in which a
  repeated key keeps only its last value. `sources` and `editions`, whichever it holds, are each
  checked by their own structure, so a valid `sources` section cannot hide an `editions` section
  that fails its checks: `sources` is a list of objects with a string path without NUL, a string
  SHA-256, a list of effective dates and, when the key is present, a string `source_id` (a null is
  refused);
  `editions` is a list of objects, each with a `documents` list, in which every document is an
  object with a `kind`, every commentary document has a string path without NUL and a string
  SHA-256, and every edition holding a commentary document has an `effective_date`. Paths of other
  document kinds and the values of the dates are not checked. With both sections valid, the PDF
  comes from `sources`.
- **Network:** `parse` never downloads a model. `uv run --with` fetches liteparse itself when uv's
  cache lacks it, and `uv --offline` stops only uv's own fetches, not the parser process (liteparse
  turns ONNX Runtime's telemetry off only when `ORT_DISABLE_TELEMETRY` is unset, which the refusal
  of every `ORT_*` variable ensures). A parse without network is therefore the one run, with a warm cache,
  under the network-denying sandbox, as on 2026-11-28 (observed, not a test):
  `sandbox-exec -p "(version 1)(allow default)(deny network*)" uv run --offline --no-project --with liteparse==2.21.4 ...`.
- **Licence:** the weights are not under LiteParse's licence but under the OCRia-nano-1 Model License
  (a modified OpenRAIL-M; pulling accepts it). Its Attachment A restricts use above revenue or
  funding thresholds and in competing document-parsing services, except for Research Purposes,
  which include evaluating and benchmarking the model. Treat the weights and their output as
  evaluation material: they stay out of the corpus and out of any product path until Erhan decides
  otherwise.
- **Local material:** model files, renders, parser output and scores stay in scratch or git-ignored
  folders (`tools/commentary_rag/local/`); none of it is committed.
