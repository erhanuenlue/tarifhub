- Upstream of every folder here except the project skills `new-source` and `tarifhub-evals`: https://github.com/mattpocock/skills
- Pinned commit: `bbadaa631c37af594e5a05c9cefacd9956136b18`
- Update by copying the folder from upstream at a new commit.

Local patches (re-apply after every refresh from upstream):

- `code-review/SKILL.md`, `to-spec/SKILL.md`, `to-tickets/SKILL.md`: the pointer to the upstream setup command (not installed here) is replaced by `docs/agents/issue-tracker.md`; to-spec and to-tickets apply no triage label, since none is adopted.
- `diagnosing-bugs/SKILL.md`: the pressure line "Be aggressive. Be creative. Refuse to give up." is removed (it causes over-work).
- `implement/SKILL.md`: ends with the AGENTS.md definition-of-done evidence and calls `code-review` only on Erhan's request (AGENTS.md, Review); commits go to the ticket branch, never `main`.
