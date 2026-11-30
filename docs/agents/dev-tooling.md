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
  protection tests and merge conditions. Its merge guard has a test:
  `python3 -m unittest discover -s tools/skills -p 'test_*.py'` (standard library only, also in the
  CI job `structure-floor`) runs the block from the file unchanged under bash, zsh and sh against a
  stubbed `gh` that accepts only the exact lookups the block must make, and checks that the nine
  CI jobs the block requires are the job ids of `.github/workflows/ci.yml`. The same command runs
  the offline tests of the sync and the verifier below.

## Matt Pocock skills (all 39, pinned)

- **Install:** every skill under `skills/` of `mattpocock/skills` at commit
  `bbadaa631c37af594e5a05c9cefacd9956136b18` (20 engineering, 7 productivity, 4 misc, 8 in-progress;
  `skills/deprecated/` is left out), installed by the `skills` CLI 1.9.1 in copy mode for Claude
  Code, with its telemetry off. `skills-lock.json` (version 2) records each skill's commit and
  content hash. `tools/skills/sync_matt_skills.sh` is the one install method. The CLI's `install`
  (restore) command is not used: it adds a `.agents/skills/` copy that other agents would also read.
- **Sync:** the CLI never runs in the checkout or with the real home. The script clones the pinned
  tree without a checkout and checks it from Git objects with the verifier's inventory; the CLI then
  installs the skills into an empty, git-initialised scratch project with a scratch home and a
  minimal environment (`env -i`: no `GH_HOST`, no `GITHUB_*`, no Git variables), each name passed as
  `--skill=<name>`; the verifier checks that result against the pinned objects (every requested
  skill and nothing else); only then does the script copy the verified folders and
  `skills-lock.json` into the checkout that holds it (the script file itself, links resolved,
  wherever it is run from). It replaces only folders that the checkout's `skills-lock.json` records
  and never a project skill, whatever the lock says. Exits: 2, the argument is not a full
  40-character commit SHA (an empty argument included; no argument means the pin); 3, the pinned
  tree or a skill in it is refused, or a skill would land on a project skill or on a folder the lock
  does not record; 4, that checkout cannot be found; 5, the CLI's result does not match the pinned
  tree, and nothing is copied. A run with the same commit changes nothing.
- **Inherited Git variables:** a Git hook or a wrapper can pass on `GIT_DIR`, `GIT_WORK_TREE`,
  `GIT_INDEX_FILE` and the other repository-local variables, which would turn git calls to the
  repository they name. The sync script and the verifier clear the ones
  `git rev-parse --local-env-vars` lists before their own git calls, so neither they nor the CLI
  act on that repository.
- **Verifier:** `tools/skills/verify_matt_skills.py [commit]` takes only a full commit SHA, which
  must resolve to itself. It reads upstream from Git objects only (a clone without a checkout, the
  tree NUL-delimited, each file through `git cat-file`) and refuses a `.env*` path or a submodule
  anywhere in that tree, a link under `skills/` or one that leaves the tree, and skills it cannot
  name plainly and once: every `SKILL.md` under `skills/` marks a skill named after its folder, a
  name of lowercase letters, digits, `.`, `_` and `-` that its frontmatter `name:` must repeat. It
  then checks every installed file, byte and executable bit (the owner bit, which Git records) and
  every field of each lock entry (source, ref, commit, path, mode and the recomputed content hash),
  requires lock version 2, and lists the project's own skills, which the sync never touches; a
  regular file beside the skill folders (such as `.DS_Store`) is ignored. A `.env*` name in an
  installed skill stops it before it reads or hashes any file (AGENTS.md, Environment).
- **Links:** both tools take entries with `lstat` and never open a link. A link inside an installed
  skill, a linked skill folder or a linked `skills-lock.json` is a mismatch.
- **Linked install folders:** when `.claude` or `.claude/skills` is itself a link, neither tool
  refuses it, by Erhan's decision to leave linked skill destinations as is (a finding of the earlier
  review of #76); the sync's copy then writes through that link. The CLI's own delete-then-copy no
  longer runs in the checkout.
- **Project skills:** `cas-audit`, `cas-status`, `new-source`, `ship-it` and `tarifhub-evals`
  (`verify_matt_skills.PROJECT`), whatever `skills-lock.json` says. `tarifhub-evals` is a
  project-owned local plugin (assess whether an evaluation design can support its decision; a
  read-only design reader), installed by nothing and granting no authority.
- **Tests:** `python3 -m unittest discover -s tools/skills -p 'test_*.py'` (standard library only,
  offline, also in the CI job `structure-floor`). `test_sync_matt_skills.py` runs a copy of the
  sync script in fixture checkouts with the real Git, through a logging shim, against a fixture
  upstream that the run's Git configuration puts in place of GitHub, and a stub CLI that records
  its full argument list, folder, home and environment. `test_verify_matt_skills.py` builds its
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
  3. Pass the new commit: `tools/skills/sync_matt_skills.sh <commit>`, then
     `python3 tools/skills/verify_matt_skills.py <commit>` (all match), and run the sync again: no
     diff. A skill removed upstream loses its lock entry with the sync, and the verifier names the
     folder that stays: after checking that it is that vendored skill and not a project skill,
     delete only that folder, `.claude/skills/<name>`. Never use the CLI's `remove`: it can also
     delete a same-named copy under `.agents/skills/`.
  4. For a new skill, check its name in a fresh session with `/skill-doctor` (personal, plugin and
     bundled skills) and its authority against CLAUDE.md, then update the pinned commit in both
     scripts, the counts in CLAUDE.md and this section.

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
