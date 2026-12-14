# AGENTS.md — repo rules

Follow these rules in this repository. CI enforces them; violations are auto-reverted.

Set up the environment with `uv sync` before running anything; never commit `.env` files or tokens.

## Branches

- Create a branch before changing files: `<actor>/<task-slug>` (e.g. `codex/add-validation`).
- Already on a dedicated work branch (not `main`)? Commit directly on it — do not stack another branch.
- Never commit to `main`. Never push to `main`. Never work in someone else's branch.
- If a push is rejected (non-fast-forward): `git fetch origin && git rebase origin/<your-branch>`, then push again.
- Never run `git push --force` or `git push --force-with-lease`.


## Pull requests

- Land work via PR: push the branch, then `gh pr create --fill`
  (or `https://github.com/<org>/<repo>/compare/main...<your-branch>`).
- Merge a PR only when: CI is green on its head commit, the checklist is filled,
  and someone other than you reviewed it. Never approve or merge your own PR.
- Delete your branch after merge.


## Commits

- Format: `type(scope): subject` — lowercase type, imperative, ≤72 chars,
  one logical change per commit (e.g. `fix(ui): correct date parsing`).
- Never commit secrets, tokens, `.env` files, or conflict markers.
- Never rewrite pushed history. Fix errors with a new commit.


## Conflicts

- Resolve locally: fetch, rebase, fix markers, run tests, push.
  - Blocked longer than 10 minutes: post on the PR and ask.
  Never resolve by overwriting the other side.


## CI

- Red CI on your PR means fix your branch.
- Never weaken, skip, or delete a test to make CI green.
- Run `bash checks/check-discipline.sh` before requesting review.

