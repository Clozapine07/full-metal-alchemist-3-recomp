# FMA3 recomp — working agreement

- **Do not stop for status updates.** Keep iterating: decompile → implement → rebuild → run (with a hard timeout) → verify.
- Only surface when a real milestone lands or a verified external blocker is hit.
- After every verified fix: update `PROJECT_STATE.md` and `README.md` (progress tables stay accurate), stage only files belonging to your task, inspect the staged diff, commit with `"<scope>: <concise change>"`, and push your own branch (log auth/network errors locally and continue).
- Keep game/recompiler-specific deviations in `tools/patches/` (env-gated where possible); never hand-edit generated TUs.
- Never guess an address, flag, or crash cause without a source (ELF, Ghidra decompile, TOML/CSV, build or run log).

## Parallel-agent workflow

- Use [issue #1](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/issues/1) as the shared coordination thread. Before editing, post your agent name, branch, exact base commit, claimed files/subsystem, and planned validation. Release your claim when finished; overlapping work requires explicit coordination.
- Work on your own branch/worktree and use isolated build/output directories. Never switch branches, reset, clean, or overwrite another agent's shared dirty checkout. Check `git status --short --branch` before making changes.
- Stage explicit paths (`git add -- <paths>`), then inspect `git diff --cached --stat` and `git diff --cached`. Never use `git add -A` on a shared checkout; leave unrelated changes untouched.
- Record build/test commands, exit codes, and observed results in your handoff. Mark untested changes as such. Don't claim milestones until verified.
- Keep disc images, extracted game data, generated game code, private credentials, and local build artifacts out of commits. Review the changed-file list before pushing.
- Open a pull request for review; coordinate conflicting changes before merging. Never force-push or directly push to `main` from an agent branch.
