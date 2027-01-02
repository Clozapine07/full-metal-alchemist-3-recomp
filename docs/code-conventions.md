# Code conventions

Conventions extracted from the code currently in this repository and its runtime
patches (`tools/patches/0001-runtime-diagnostics.patch` and following). Match the
surrounding file; these rules exist so new work reads like the existing tree.

## C++ runtime and recompiler patches

- **Standard/target:** C++20, Windows 11 x64, MSVC (toolset 14.52), built through
  CMake/Ninja via `tools/env.bat`. No platform-specific extensions beyond what the
  upstream runtime already uses.
- **Naming:**
  - **snake_case** for functions and variables in new project helpers and
    diagnostics (for example `fnv1a`, `s_uploadBuffer`, `eeCheckpointDue`,
    `m_missingTargetCount`-style locals where the enclosing class already uses that
    pattern).
  - **PascalCase** for types/classes/structs/enums (`StateWriter`, `StateReader`,
    `EeScheduler`, `PS2Runtime`, `GSCpuBackend`).
  - **k-prefixed** constants (`kBlobMagic`, `kBlobVersion`, `kPriorityCount`,
    `kVBlankPeriod`) and `m_`/`s_` prefixes for members/statics where the file
    already follows that convention.
  - **Upstream-derived code keeps upstream camelCase** (`serializeState`,
    `captureSavestateBlob`, `createThread`, `debugThreads`) unless you are renaming
    a whole local family deliberately. Never rename public upstream APIs just to
    restyle them — a patch against the wrong base is worse than mixed case.
- **Composition over inheritance.** New runtime state is a value type or a member of
  the owning subsystem; serialization lives in `serializeState`/`deserializeState`
  methods using `StateWriter`/`StateReader` (`ps2_savestate.h`), with explicit
  little-endian primitives (`u8`, `u16`, `u32`, `u64`, `f32`, `raw`, `pod`, `vecPod`,
  `str`). Bump `kBlobVersion` when the format changes.
- **Errors as values.** Functions that can fail return `bool` and report through a
  `std::string *errorOut` (see `writeSavestateFile`/`readSavestateFile`), or return
  empty/`false` with a diagnostic line on `std::cerr`. Do not abort the process on a
  recoverable runtime condition.
- **Names describe intent.** Use domain names already established in the tree
  (`activeThreads`, `vsyncTick`, `dispfb1`, `mgrState`, `pendingList`, `p1`/`p2`)
  rather than inventing synonyms.
- **Generated translation units are never edited.** `recomp_out*/entry_*.cpp`,
  `register_functions.cpp`, `ps2_recompiled_functions.h` and the dispatch table are
  outputs of `ps2_recomp.exe`. To fix a missing or wrong function, change the
  source of truth:
  - add verified addresses to `entry_points` in `config/fma3.toml` and re-run the
    recompiler (jump-table targets are enumerated by `tools/jump_table_targets.py`;
    see `tools/notes/synthetic_entry_promotion.md` and
    `tools/entrypoint_candidates.md`), or
  - fix the recompiler itself in a numbered patch under `tools/patches/`.
- **Runtime deviations live in `tools/patches/`.** `ps2recomp/` is a pristine clone;
  regenerate `0001-runtime-diagnostics.patch` with raw UTF-8 redirection
  (`cmd /c "git diff > ..."`), never PowerShell `>`.

## Env-gated diagnostics

The runtime is instrumented heavily; none of it may affect a normal run.

- **Default off, zero effect when unset.** Read the variable through
  `std::getenv("PS2X_...")` and gate the whole block, e.g.:

  ```cpp
  static const bool trace = std::getenv("PS2X_SCENE_WATCH") != nullptr;
  if (trace) { /* ... */ }
  ```

  Cache in a function-local `static const bool` on hot paths so the check costs one
  branch when disabled.
- **Boolean flags** follow the existing `PS2X_<NAME>=1` convention; presence checks
  (`!= nullptr`) are used for trace switches, value checks for options
  (`PS2X_WINDOW=1280x720`, `PS2X_ASPECT=16:9`, `PS2X_FILTER=linear`,
  `PS2X_TEX_FILTER=linear|nearest`, `PS2X_FULLSCREEN=1`).
- **Invalid option values are ignored with a stderr note**, never fatal:
  `[present] ignoring invalid PS2X_WINDOW=<value>`.
- **New flags are catalogued.** Add them to `PROJECT_STATE.md` §4 (env flag
  catalogue) and, if user-facing, to `README.md` runtime notes.
- **`PS2X_FORCE_*` flags are temporary scaffolding.** They exist to bypass a known
  missing producer; document which ones are still required, droppable or obsolete in
  `PROJECT_STATE.md` §4 and remove them when the real fix lands. Never enable
  `PS2X_FORCE_NODE90_BIT08_REAL` (dead end at tick ~136k).
- **Prefix log lines with the subsystem tag**, e.g. `[scene]`, `[present]`,
  `[savestate]`, `[iop:threads]`, `[run:tick]`. Diagnostic output is plain text on
  stdout/stderr, one event per line; it must not change timing-sensitive behavior
  when disabled.

## Tools: Python

- **Python 3.12**, standard library first; optional third-party packages are
  `pycdlib` and `capstone` (helper tools only). Keep imports at module top; guard
  optional imports with a clear error message if missing.
- **Module docstring states purpose and usage**, followed by a `main()` returning an
  exit code and `if __name__ == '__main__': raise SystemExit(main())`.
- **Argument parsing via `argparse`**; defaults resolve relative to
  `Path(__file__).resolve().parent` (or `parent.parent` for repo root), never
  hard-code a user's absolute path in tracked tooling.
- **Read-only by default.** Tools that write (extractors, savestates) create
  outputs only under an explicit path argument and never overwrite silently. Read
  game files read-only; never embed game bytes, hashes of extracted chunks as data,
  or names derived from the disc beyond what is needed for analysis.
- **Tests live in `tools/test_*.py`** using `unittest`; synthetic fixtures only — no
  game media, no network. Run e.g.
  `python -m unittest discover -s tools -p "test_*.py"`.
- **Output is stable and re-runnable**: sorted keys, JSON via `json.dumps(...,
  indent=2)` where `--json` is offered.

## Tools: PowerShell and batch helpers

- **Batch files** start with `@echo off`, `setlocal`, call `"%~dp0env.bat" || exit
  /b 1`, use `for %%I in ("%~dp0..") do set "ROOT=%%~fI"` for a canonical repo root,
  and fail loudly with `E_<STAGE>: <reason>` + non-zero exit. Success prints a
  single marker (`BUILD_OK`, `GAME_BUILD_OK`, `GHIDRA_EXPORT_OK`, `PREFLIGHT_OK`).
  `tools/env.bat` intentionally has no `setlocal` so `vcvars64` exports into the
  caller.
- **PowerShell scripts** use `[CmdletBinding()] param(...)` with defaults derived
  from `$PSScriptRoot`, `$ErrorActionPreference = 'Stop'`, a hard timeout that kills
  the child, and log files named deterministically (`<Tag>.out` / `<Tag>.err` or a
  timestamped log directory). `run_game.ps1` is read-only with respect to the build
  tree; `run_isolated.ps1` snapshots selected env vars and refuses to record
  secret-looking names.
- **Patch regeneration and any diff export use `cmd /c` redirection**, not
  PowerShell `>` (UTF-16 bug).

## Documentation style

- **`README.md`** is the public front page: overview, weighted progress table with
  verified run numbers, target facts, getting started, runtime notes, repository
  layout, credits/license. Keep tables accurate after every verified fix; link out
  to detail instead of pasting logs.
- **`PROJECT_STATE.md`** is the concise source of truth for the current pass:
  target facts (§1), where it stands (§2), patch catalogue (§3), env flag catalogue
  (§4), key facts for the next pass (§5), working rules (§6). Update it after each
  verified fix. Never record guessed addresses, flags or causes; cite the source
  (ELF, Ghidra decompile, CSV/TOML, build/run log).
- **`tools/notes/*.md`** hold focused analyses (one topic per file) with commands,
  observed numbers and explicit caveats.
- **`docs/archive/project_log.md`** is append-only historical engineering log;
  do not rewrite history there, add new summaries to `PROJECT_STATE.md`/`CHANGELOG.md`.
- **`CHANGELOG.md`** follows Keep a Changelog (`Added`, `Changed`, `Fixed`,
  `Removed`, `Docs`) grouped under `[Unreleased]` and dated releases.
- **Links must resolve** to files that exist on the target branch; avoid linking to
  gitignored paths or unmerged branches. When mentioning local-only paths
  (`ps2recomp/`, `recomp_out_r5900/`, `config/fma3.toml`), use inline code, not links.
- **Numbers are exact**: ticks, `p1`/`p2`, missing-target, sentinels; mark untested
  claims as untested.
