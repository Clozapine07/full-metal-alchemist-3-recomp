## Summary

What does this PR change and why? Link any related issue (use issue #1 for coordination).

## Validation

Commands run and observed results (exact numbers, not prose):

- Executable / build directory:
- Env flags:
- Run duration / wall time:
- Final VSync tick:
- `p1` / `p2`:
- Missing-target:
- Sentinels (`0xFFFFFFFB` etc.):

```text
paste commands and key log lines here
```

Mark anything not run as untested.

## Scope / untouched files

- Files touched:
- Explicitly untouched (e.g. `ps2recomp/`, generated TUs, game data):
- If runtime patches changed: confirm `0001-runtime-diagnostics.patch` was regenerated
  with raw UTF-8 redirection (`cmd /c "git diff > ..."`), not PowerShell `>`.

## Checklist

- [ ] Built from current `origin/main`; staged explicit paths only (`git add -- <paths>`).
- [ ] No game data, disc images, generated TUs, logs or local artifacts added.
- [ ] `ps2recomp/` left pristine; deviations are in `tools/patches/`.
- [ ] Generated TUs were not hand-edited (config/toml or recompiler patch changed instead).
- [ ] New env flags are catalogued in `PROJECT_STATE.md` §4, default off with no effect when unset.
- [ ] `PROJECT_STATE.md` and `README.md` updated if a verified fix moved state/numbers.
- [ ] `CHANGELOG.md` updated for user-visible changes.
- [ ] Docs links resolve to files present on the target branch.
