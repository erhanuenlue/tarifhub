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
  `.claude/skills/` (locked in `skills-lock.json`) stay the repository's TDD, design, domain and
  grilling skills; for test-first work use `tdd`.
- `/ship-it` is `.claude/skills/ship-it/SKILL.md`, the repository's one release procedure (renamed
  from `ship` to `tarifhub-ship` on 2026-11-24, since a user-global gstack skill is named `/ship`,
  and to `ship-it` on 2026-11-27). Before acting on release authority the loaded skill is checked
  against that file under the current Git root (`/ship-it source-only` reports the loaded path);
  when the loader cannot establish the source, the file is read directly and the direct-file
  fallback is named. No global, bundled or plugin shipping procedure stands in for it. The tooling
  below changes none of its steps: there is one release procedure, with the same checks,
  protection tests and merge conditions.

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
  - `python3 tools/lead/handoff.py next --pr N --head SHA [--thread read_thread.json]` prints the
    one next step for that PR head: `run_review` (with the attempt to claim), `wait_review`,
    `resolve_findings`, `send_card`, `wait`, `act`, `ask`, `done`, `closed` or `stop`.
  - `python3 tools/lead/handoff.py verify-mandate [--transcripts DIR]` checks that the stored
    copy of the latest mandate still equals the typed turn it names in this checkout's session
    transcript. It detects drift; it does not authenticate anyone.
  - Tests: `python3 -m unittest discover -s tools/lead -p 'test_*.py' -v` (CI job
    `structure-floor`).
- **What the tool enforces:** a review run is claimed per attempt with `review_started` and
  started only on `"recorded": true`; a run that ends without a counted review (failed, killed,
  or reporting another model or effort) is closed with `review_ended`, and only `gpt-6.2-sol` at
  effort `max` counts. An answer counts only from the Inbox thread read fresh; a ledger answer the
  thread contradicts gives `ask`. `mandate_closed` ends a mandate for `next` and
  `verify-mandate`. A SHA is 40 lowercase hex characters. The check and the append hold an
  `fcntl` lock beside the ledger.
- **Limits that remain** (most found by the 2026-11-29 evaluation of the tool's first version, an
  unmerged branch; the last two follow from this version's own design):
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
  - The tool cannot tell a dead review run from a slow one: the lead looks in the run folder and
    records `review_ended`.
  - A second mandate for the same PR head produces a second card; questions the Inbox marks
    superseded or orphaned are still acted on; any PR number is served, and reviews are looked up
    by SHA only.
  - A torn ledger line (a crash during an append) stops every command until it is moved aside by
    hand.
  - `verify-mandate` binds to the checkout it runs from: the turn's recorded working directory
    must be that checkout's root, so a turn typed in another checkout, or while the session sat
    in a subdirectory, does not verify. It recognizes Claude Code's current paste wrapper
    (`<pasted_content id="...">`, closed by a tag that carries the same id).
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
    not verify.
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
