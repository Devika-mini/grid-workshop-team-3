# <Project name>

Rules: [AGENTS.md](AGENTS.md). CI enforces them.

## Setup

1. `git clone <repo-url> && gh auth login`
2. Claude Code / Codex / OpenCode: read `AGENTS.md` automatically (`CLAUDE.md` imports it).
3. Other harnesses: put "Read and follow AGENTS.md before any work" in the kickoff prompt.
4. Humans: same rules. Open PRs; fill the checklist honestly.

## Enforcement

- Direct or force pushes to `main` → `main-guard` workflow auto-reverts + reports.
- Every PR → `ci` runs `bash checks/check-discipline.sh`. Run it locally first.

## Organizer settings

Merge method: "Squash and merge" or "Merge commit" — not "Rebase and merge"
(the guard accepts merges only by their `(#N)` reference).

