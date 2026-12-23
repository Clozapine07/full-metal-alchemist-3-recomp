# FMA3 recomp — working agreement

- **Do not stop for status updates.** Keep iterating: decompile → implement → rebuild → run (with a hard timeout) → verify.
- Only surface when a real milestone lands or a verified external blocker is hit.
- After every verified fix: update `PROJECT_STATE.md` and `README.md` (progress tables stay accurate), then
  `git add -A && git commit -m "<scope>: <concise change>" && git push` (log auth/network errors locally and continue).
- Keep game/recompiler-specific deviations in `tools/patches/` (env-gated where possible); never hand-edit generated TUs.
- Never guess an address, flag, or crash cause without a source (ELF, Ghidra decompile, TOML/CSV, build or run log).
