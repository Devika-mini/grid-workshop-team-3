# Working together: one agent per participant

Every participant arrives with their own coding agent on their own account. Split the rungs
between your agents: one agent per module file (`r1_regime.py`, `r2_propose_arbitrate.py`,
`r3_verify_commit.py`, `r4_fallback.py`), so each lane touches a different file and two
agents never edit the same module.

- **Branch per participant.** Each agent works on its own branch for its module; never commit
  to `main` directly. Branch names follow the repo's AGENTS.md rules.
- **Disjoint module lanes.** Lanes that own different files merge without textual conflicts;
  the real risk is cross-module, and that is what the rung checks catch.
- **Sync before you PR.** If your branch is older than ~30 minutes, `git fetch origin` and
  rebase onto your branch's upstream before opening the pull request.
- **Open a PR, let CI run.** The PR runs the discipline check in CI. The author never merges
  their own PR: a teammate who did not write it merges once CI is green.
- **Verify on merged main.** The rung check that counts runs on merged `main`, not in your
  branch — a module can pass alone and fail once the other lanes land.
- **Conflict drill.** If a rebase leaves conflict markers, stop, fetch, rebase, fix the
  markers, run the tests, and push again — never overwrite the other side.

See [tasks/README.md](tasks/README.md) for the rung briefs and the spoken rule discussion
that precedes each build.
