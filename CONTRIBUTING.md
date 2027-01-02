# Contributing

Thanks for helping bring **Fullmetal Alchemist 3 (SLPM-66073)** up as a native
Windows recompilation. This project is an unofficial fan effort in active bring-up;
read [AGENTS.md](AGENTS.md) for the working agreement and
[PROJECT_STATE.md](PROJECT_STATE.md) for the current verified state before you start.

## Ground rules

- **You must own a copy of the game.** Never commit disc images, extracted ELFs,
  IRX modules, generated game code, savestates or any other game-derived data.
  `.gitignore` blocks the common extensions, but review `git status` yourself.
- **Never hand-edit generated translation units** (`recomp_out*/`, `recomp_out_*/`).
  They are outputs of `ps2_recomp.exe`; fix the input, the recompiler patch or
  `config/fma3.toml` instead.
- **`ps2recomp/` stays pristine.** It is a gitignored upstream clone. Every
  runtime/recompiler deviation lives in `tools/patches/` (env-gated where possible)
  and is applied to a clean clone.
- **Evidence first.** Never guess an address, env flag or crash cause without a
  source: the ELF, a Ghidra decompile, `config/fma3.csv`/`fma3.toml`, or a build/run
  log.
- Keep local run artefacts (`*.out`, `*.err`, `*.log`, `pad_script*.txt`, scratch
  probes) out of commits.

## Repository layout

| Path | Contents |
| --- | --- |
| `tools/` | extraction, ELF, Ghidra, build, run and analysis scripts (Python 3.12, PowerShell, batch) |
| `tools/ghidra_scripts/` | headless exporter variant, `DecompileAt`, `FindCallers`, `FindOffsetWriters`, `ProbeProgram` |
| `tools/patches/` | every runtime/recompiler deviation from upstream (`0001`–`0008`) |
| `tools/notes/` | short analyses (VU1/XGKICK, synthetic-entry promotion, 3D visual proof) |
| `docs/` | building guide, code conventions, modern-PC feature plan, media, archived log (`docs/archive/project_log.md`) |
| `templates/game.toml.example` | config template (no absolute paths or game data) |
| `CMakeLists.txt` | attaches generated sources to the upstream `ps2EntryRunner` target |
| `PROJECT_STATE.md` | current state, runtime fix catalogue, env-flag catalogue |
| `README.md` | project overview, progress table, target facts, getting started |
| `CHANGELOG.md` | milestone history (Keep a Changelog style) |
| `AGENTS.md` | working agreement, including the parallel-agent workflow |

Everything not tracked here (`ps2recomp/`, `game/`, `config/*.toml`, `config/*.csv`,
`recomp_out*/`, `build/`, `ghidra_proj/`, `tools/ghidra/`) is local toolchain,
generated output or game data.

## Build and test

Full setup, toolchain versions and troubleshooting live in
[docs/building.md](docs/building.md). The short path:

```bat
:: 1. build upstream host tools (needs ps2recomp/ cloned next to this repo)
cmd /c tools\build.bat

:: 2. export function boundaries from Ghidra (needs game\SLPM_660.73 + extension)
cmd /c tools\export_ghidra.bat

:: 3. apply runtime patches to the clean ps2recomp clone
cd ps2recomp && git checkout -- . && git apply ../tools/patches/0001-runtime-diagnostics.patch

:: 4. recompile the game
build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml

:: 5. build the game executable
cmd /c "tools\build_game.bat game_r5900 <abs path>\recomp_out_r5900"
```

Preflight / helper checks (read-only unless noted):

```bat
python tools\check_build.py --build-dir build\game_r5900 --generated-dir recomp_out_r5900
python -m unittest discover -s tools -p "test_check_build.py"
python -m unittest discover -s tools -p "test_gp_refs.py"
```

Recompiler fixture tests (`test_recompiler_branch_fixture.py`,
`test_recompiler_gp_fixture.py`) need a built host toolchain and a synthetic ELF;
they do not read game media. C++ probe sources in `tools/test_*.cpp` are standalone
reproducers for recompiler/runtime fixes.

## Patch-based runtime workflow

All local deviations from upstream `ps2recomp` are carried as patches:

1. Clone upstream `ps2recomp` next to this repo and keep it clean. `PROJECT_STATE.md`
   records the pinned base commit.
2. Apply patches in order from inside `ps2recomp/`:
   `git apply ../tools/patches/0001-runtime-diagnostics.patch`, then `0002`, then
   `0004`–`0008`. (`0003-zerofill-watch-probe.patch` is a prose design note, not a
   unified diff — do not pass it to `git apply`.)
3. Make changes in `ps2recomp/`, verify them, then regenerate the affected patch
   from `ps2recomp/` with **raw UTF-8** redirection:

   ```bat
   cd ps2recomp
   cmd /c "git diff > ..\tools\patches\0001-runtime-diagnostics.patch"
   ```

   Never use PowerShell `>` for this: Windows PowerShell 5 writes UTF-16, which
   breaks `git apply`. Regenerate the whole `0001` patch, not a partial hunk.
4. Do not commit `ps2recomp/` itself.

`0001` is the cumulative runtime deviation (EE thread/scheduler, SIF/IOP stand-in,
SIO2/PADMAN, VU1/VIF1 correctness, savestate, diagnostics, modern presentation env
options). `0002`–`0008` cover EE priority-0 and recompiler/GIF fixes; see the table
in `PROJECT_STATE.md` §3.

## Verification expectations

A change is only verified when a bounded run produces explicit numbers. Use
uncapped runs with a hard timeout (for example
`powershell -File tools\run_game.ps1 -Seconds 220 -Tag run1`) and record:

- final **VSync tick** reached,
- **`p1` / `p2`** counts (Path1 / Path2 GIF packets),
- **missing-target** count (expect `0`),
- sentinel violations (for example `fffffffb` / `0xFFFFFFFB`),
- active threads / scene transitions where relevant.

Use the minimal environment recipe from README/PROJECT_STATE §4 for repeatable
comparisons, state every env flag you set, and note the exact executable path
(`build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe` — not the legacy
`build\game` stock-MIPS build). Mark anything you did not run as untested.

After a verified fix, update `PROJECT_STATE.md` and `README.md` (progress tables and
verified numbers) and add a `CHANGELOG.md` line if the change is user-visible.

## Code conventions

See [docs/code-conventions.md](docs/code-conventions.md) for C++ runtime style,
env-gated diagnostic rules, generated-TU policy, Python/PowerShell/batch tool style
and documentation conventions.

## Commits and pull requests

- Branch off current `origin/main`; use a worktree and isolated build/output
  directories for parallel work.
- Stage explicit paths only (`git add -- <paths>`); never `git add -A` on a shared
  checkout. Inspect `git diff --cached --stat` and `git diff --cached`.
- Commit messages: `<scope>: <concise change>`, where scope is one of `runtime:`,
  `recompiler:`, `tools:`, `docs:`, `diag:`, `fix:`, `feat:`, `chore:` (matching the
  existing history).
- Open a pull request into `main` using the PR template: summary, validation
  commands with observed numbers, scope and untouched files, checklist. Do not merge
  or force-push `main` from a feature branch.
- Use [issue #1](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/issues/1)
  as the shared coordination thread: state agent name, branch, base commit, claimed
  files/subsystem and planned validation before editing; release the claim when done.
