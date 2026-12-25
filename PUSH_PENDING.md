# Pending push

`d60bee6` (docs: prove the IPU path is unreachable and the boot init runs a frame loop)
is committed locally but **not** on `origin/main`.

- Remote `refs/heads/main` = `c3b7200`
- Local `HEAD` = `d60bee6`
- Worktree clean

## Failure

Four push attempts (`3e9bd086`, `ffcbf443`, `e6f3537f`, plus a foreground `-v` run) each
hung with **zero output** and never completed. `git ls-remote origin main` succeeds and
returns `c3b7200`, so reads work and the stall is on the upload path, not DNS or auth.
`GIT_TERMINAL_PROMPT=0` was set on every attempt, so it is not a credential prompt.
No `.git/*.lock` files were present.

## To finish

```bash
git push origin main
```

Then verify:

```bash
git ls-remote origin main   # expect d60bee6
```
