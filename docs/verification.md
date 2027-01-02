# Verification harness

`tools/verify_harness.ps1` wraps `tools/run_game.ps1` with log parsing,
configurable PASS/FAIL criteria and a JSON/text report. One command, one exit
code, one report: `0` = PASS, `1` = check failed, `2` = usage or launch error.

It only ever kills the runner process it started itself. Other
`ps2EntryRunner` instances are never touched; `-WaitIdle` only waits for them
(and for `cl` / `ninja` / `link`) to finish before launching.

## Prerequisites

- Windows PowerShell 5.1 (the default `powershell -File ...` host).
- A built runner at `build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe`
  and the game data directory `game\` under the repository root. Use `-Exe` and
  `-WorkDir` to point elsewhere (for example from a git worktree that has no
  ignored `build\`/`game\` directories).
- No build or run in progress, or pass `-WaitIdle` (waits up to
  `-WaitTimeoutSeconds`, default 300; never kills).

## Commands

### `smoke` — base-environment boot check

20 s run with **all `PS2X_*` environment variables stripped** from the child
process (variables already set in your shell are cleared for the run and
restored afterwards). Passing `-Env`/`-EnvFile` to `smoke` is rejected: use
`recipe` for feature environments.

Default PASS criteria:

| Check | Default | Meaning |
| --- | --- | --- |
| `loadfile_count>=9` | `-MinLoadfile 9` | Nine IOP IRX modules (`SIO2MAN`, `PADMAN`, `MCMAN`, `MCSERV`, `LIBSD`, `MODMIDI`, `MODHSYN`, `MODMSIN`, `MUSDVD`) loaded |
| `missing_target==0` | `-MaxMissingTarget 0` | No `[guest-branch:missing-target]` events |
| `no_crash_or_error_lines` | on | No runtime failure signatures (`LOAD FAIL`, `bad blob`, `fatal`, `panic`, access violation, `match=0`, ...) |
| `tick>=1` | `-MinTick 1` | Guest VBlank ticks advanced |
| `no_early_exit` | on | Runner did not exit before the timeout |

```powershell
powershell -File tools\verify_harness.ps1 smoke
powershell -File tools\verify_harness.ps1 smoke -Seconds 30 -KeepLogs -Format both
```

### `recipe` — feature-environment run with early stop

Runs the game with an environment supplied as a JSON file or a hashtable, then
checks markers in the combined `.out`/`.err` logs. Without `-UntilTick` /
`-UntilPattern` it delegates to `tools\run_game.ps1` for the full `-Seconds`
(default 120). With `-UntilTick` and/or `-UntilPattern` the harness launches the
runner itself with the same defaults as `run_game.ps1` and polls the logs every
250 ms, stopping early once the tick is reached or the regex appears (or on
timeout / process exit), killing only its own child. Early stop is intentionally
inline because `run_game.ps1` has no marker/tick stop hook.

Example environment file (`recipe_3d.json`):

```json
{
  "PS2X_UNCAPPED_FPS": "1",
  "PS2X_PAD_SCRIPT_FILE": "tools/pad_scripts/pad_script_extended4.txt",
  "PS2X_FORCE_MENU_CONFIRM": "1",
  "PS2X_FORCE_154E10_BIT8": "1",
  "PS2X_SCENE_WATCH": "1"
}
```

Relative paths in `PS2X_PAD_SCRIPT_FILE`, `PS2X_LOAD_STATE`,
`PS2X_SAVE_STATE_PATH` and `PS2X_PATCH_FILE` are resolved against the repository
root (or the current directory) when the file exists there. `PS2X_SCENE_WATCH=1`
is what emits `[scene] ... handler=0x...` lines; leave it out for a pure
performance run, include it when `-ExpectHandler` is used.

The same environment as a hashtable (PowerShell invocation):

```powershell
$envMap = @{
    PS2X_UNCAPPED_FPS        = '1'
    PS2X_PAD_SCRIPT_FILE     = 'tools/pad_scripts/pad_script_extended4.txt'
    PS2X_FORCE_MENU_CONFIRM  = '1'
    PS2X_FORCE_154E10_BIT8   = '1'
    PS2X_SCENE_WATCH         = '1'
}
.\tools\verify_harness.ps1 recipe -Env $envMap -Seconds 120 -UntilTick 200000 -ExpectHandler 0x166360 -MinP1 1
```

`-Env` also accepts a string from `powershell -File`:
`-Env "PS2X_UNCAPPED_FPS=1;PS2X_FORCE_MENU_CONFIRM=1;PS2X_SCENE_WATCH=1"` or a
JSON object string. Passing a real PowerShell hashtable only works when the
script is invoked inside a PowerShell session (if execution policy blocks direct
script invocation, start that session with `-ExecutionPolicy Bypass`, or pass
the environment as a JSON string/file with `-File`).

Recipe checks (all configurable):

| Option | Check |
| --- | --- |
| `-UntilTick N` | Stops when `tick>=N`; adds `reached_until_tick` (`tick>=N`) |
| `-UntilPattern <regex>` | Stops when the regex first appears; adds `reached_until_pattern` |
| `-ExpectHandler 0x166360` | `handler_seen[0x166360]` (repeatable via array/comma list) |
| `-MinP1 N` / `-MinP2 N` | `p1>=N` / `p2>=N` on the maximum `[run:tick]` counter value (`p1`/`p2` are Path1/Path2 GIF packet totals) |
| `-ExpectPattern <regex>` | `expect_pattern[...]` matched at least once (repeatable) |
| `-MinPatchApplied N` | `patch_applied>=N` from `[patch] applied N patches` |
| `-MinLoadfile N`, `-MinTick N`, `-MaxMissingTarget N` | Common checks (defaults 9, 1, 0) |
| `-IgnoreErrorLines`, `-AllowEarlyExit` | Relax crash-line / early-exit checks for diagnostics |

A typical 3D-scene gate:

```powershell
powershell -File tools\verify_harness.ps1 recipe -EnvFile recipe_3d.json `
  -Seconds 120 -UntilTick 200000 -ExpectHandler 0x166360 -MinP1 1 -Format both
```

A pnach check (patch applied at startup):

```powershell
powershell -File tools\verify_harness.ps1 recipe -EnvFile recipe_3d.json `
  -Env "PS2X_PATCH_FILE=C:\path\test.pnach;PS2X_PATCH_VERIFY=1" `
  -Seconds 20 -MinPatchApplied 1 -ExpectPattern "\[patch\] verify tick=\d+ count=\d+"
```

### `load-state <path>` — savestate restore check

Runs with `PS2X_LOAD_STATE=<absolute path>` (the argument wins over any value in
`-Env`). Before launching, the file's 56-byte `PS2XSNP1` header is read and
reported (`savestate_blob.magic`, `header_version`, `bytes`, `tick`,
`looks_legacy_v1`). A missing file fails fast without launching the game.

Default PASS criteria (in addition to the common no-crash / no-early-exit /
missing-target / tick checks, with `-MinLoadfile` defaulting to 0 for this
command since IRX `loadfile` lines are not printed when a state is restored):

| Check | Meaning |
| --- | --- |
| `state_file_exists` | Path exists |
| `savestate_load_ok` | `[savestate] load file=... ok=1` |
| `savestate_restored_tick` | `[savestate] load restored tick=<n>` with `n > 0` |
| `tick>=1` | Guest ticks continue after restore |

```powershell
powershell -File tools\verify_harness.ps1 load-state C:\Users\me\AppData\Local\Temp\opencode\savestate_3d_v2.bin `
  -Env "PS2X_SCENE_WATCH=1" -Seconds 20 -ExpectHandler 0x166360 -Format both
```

Pnach + savestate (patches are re-applied after load):

```powershell
powershell -File tools\verify_harness.ps1 load-state C:\path\savestate_3d_v2.bin `
  -Env "PS2X_SCENE_WATCH=1;PS2X_PATCH_FILE=C:\path\test.pnach;PS2X_PATCH_VERIFY=1" `
  -Seconds 20 -MinPatchApplied 3 -ExpectPattern "\[patch\] verify addr=.*match=1"
```

### `grep` and `assert` — existing log checks

Line-based regex scanning of any log file (no game launch). Counts matching
lines/matches; with `-NotPattern` fails if any forbidden pattern appears.

```powershell
powershell -File tools\verify_harness.ps1 grep run1.out "loadfile" "missing-target"
powershell -File tools\verify_harness.ps1 grep run1.err "savestate] load file=.* ok=1" -NotPattern "LOAD FAIL"
powershell -File tools\verify_harness.ps1 assert run1.err -Pattern "loadfile 'cdrom0" -MinCount 9
powershell -File tools\verify_harness.ps1 assert run1.err -Pattern "[scene].*handler=0x166360" -NotPattern "missing-target"
```

Options: `-Any` (at least one pattern matches), `-MinCount N` (default 1 per
pattern), `-IgnoreCase`, multiple positional patterns after the log path, or
`-Pattern` array for `assert`. `grep` also accepts `-NotPattern`.

## Environment override reference

- `-EnvFile <json>`: path to a JSON object of `"NAME": "value"` pairs. Values
  are converted to strings.
- `-Env <hashtable>` / `-Env "K=V;K2=V2"` / `-Env '{"K":"V"}'`: merged on top of
  `-EnvFile` (if both are given).
- Every run starts from a clean `PS2X_*` slate: pre-existing `PS2X_*` variables
  in the calling shell are recorded in `cleared_ps2x_env`, removed for the child
  process, and restored in the harness process afterwards.
- Non-`PS2X_*` variables are inherited unchanged.

## Report

Default report path is `%TEMP%\verify_report.json` (`verify_report.txt` with
`-Format text`). `-ReportPath` overrides it; `-Format both` writes JSON at the
given path and a sibling `.txt`.

Top-level JSON fields: `schema`, `tool`, `command`, `started_utc`,
`duration_ms`, `repo_root`, `result` (`PASS`/`FAIL`), `checks_passed`,
`checks_total`, `checks[]` (`name`, `pass`, `expected`, `actual`, `detail`),
`exe`, `exe_sha256`, `work_dir`, `tag`, `seconds_requested`, `env`,
`cleared_ps2x_env`, `run` (`exited_early`, `exit_code`, `stop_reason`,
`elapsed_ms`, `used_run_game_ps1`), `logs` (`out`, `err`, `kept`), optional
`savestate_blob`, and `metrics`:

- `tick`, `tick_last`, `out_lines`, `err_lines`
- `loadfile_count`, `loadfiles[]`
- `missing_target_count`
- `handlers[]` (`handler`, `count`), `handler_events`
- `p1_max`, `p2_max`, `p1_last`, `p2_last`
- `patch_applied`, `patch_applied_events`, `patch_verify_count`,
  `patch_verify_tick`, `patch_verify_mismatch`, `patch_errors`
- `savestate_load_ok`, `savestate_blob_bytes`, `savestate_restored_tick`,
  `savestate_saved`
- `text_patch_count`, `present_upscaler`, `render_scale`, `audio_rate`,
  `mc_count`
- `error_count`, `error_lines[]` (first 50), `error_lines_truncated`
- `custom_matches[]` (`pattern`, `count`, `sample`) for `-ExpectPattern` and
  `-UntilPattern`

Console output prints the same summary plus `VERIFY PASS` / `VERIFY FAIL`.
Log tags default to `verify_<command>_<utcstamp>_<pid>` and the harness deletes
its own `<repo>\<tag>.out` / `.err` after parsing; pass `-KeepLogs` to keep them
(paths are always recorded in the report).

## Verification matrix

| Check / command | What it proves | What it does not prove |
| --- | --- | --- |
| `smoke` `loadfile_count>=9` | All nine disc IRX modules were loaded by the IOP stand-in | Modules executed correctly past load |
| `smoke` `missing_target==0` | No sampled `[guest-branch:missing-target]` event occurred | No untaken missing branch exists in later scenes |
| `smoke` `no_crash_or_error_lines` + `no_early_exit` | Process stayed alive for the window with no detected failure signature | Absence of hangs, deadlocks, or wrong guest state |
| `smoke` `tick>=1` | EE VBlank scheduler advanced | Real-time performance (uncapped vs capped) |
| `recipe` `-UntilTick`/`-UntilPattern` | Guest reached a target tick or marker within the timeout | Visual quality of the frame |
| `recipe` `-ExpectHandler 0x166360` (with `PS2X_SCENE_WATCH=1`) | Scene handler family visited (dialogue/3D scene path) | Correct rendering of that handler |
| `recipe` `-MinP1 1` / `-MinP2 N` | Path1/Path2 GIF packet counters are non-zero (3D packets submitted) | Pixels on screen (use screenshots for that) |
| `recipe` `-MinPatchApplied N` / `[patch] verify ... match=1` | Runtime pnach patches were parsed/applied and read back equal | Gameplay effect of the patched values |
| `recipe` `render_scale` / `present_upscaler` metrics | Presentation env flags were accepted and echoed | Image quality |
| `load-state` `savestate_load_ok` + `savestate_restored_tick` | Blob validated and restored in-process; execution resumed at saved tick | Bit-exact replay equality (use the runtime's selftest/digest env) |
| `load-state` pnach pattern | Patches re-applied after restore | — |
| `grep` / `assert` | Deterministic, repeatable checks on existing logs | Anything not present in the parsed text |

## Known gaps and caveats

- **Legacy savestate v1 is rejected.** The current runtime expects the blob v2
  format (`PS2XSNP1` header, `header_version = 2`, e.g. a ~48.8 MB 3D state).
  Older ~57 MB states with `header_version = 1` (for example
  `savestate_3d_t200k.bin`) fail with `unsupported version 1` /
  `[savestate] LOAD FAIL`; the harness reports `savestate_blob.looks_legacy_v1`
  and the header version so this is immediately visible. Loaded ELF CRC32 and
  size must also match the saved state (the header exposes the saved CRC/ELF
  size for reference).
- **`[scene]`/handler markers are env-gated.** Add `PS2X_SCENE_WATCH=1` to the
  environment when using `-ExpectHandler`; without it the run can pass all other
  checks while reporting zero handlers.
- **`p1`/`p2` are totals, not per-frame rates.** They are sampled from the last
  `[run:tick]` line; the report keeps both max and last values.
- **Log-based checks are heuristic.** Error signatures are a fixed regex set
  (`missing-target`, savestate/load/save failures, pnach parse/verify failures,
  fatal/panic/access violation/etc.). A crash with no matching text (silent
  hang) is only caught by tick/handler/timeout checks. Use `-IgnoreErrorLines`
  when a diagnostic run intentionally prints one of those strings.
- **No pixel/audio assertions.** The harness proves process behavior and log
  markers only; screenshot comparison and audio checks remain manual.
- **Early-stop runs bypass `run_game.ps1`.** Runs with `-UntilTick` or
  `-UntilPattern` launch the runner directly (same exe/workdir conventions,
  only the own child is killed) because `run_game.ps1` always waits the full
  `-Seconds`. All other run commands invoke `tools\run_game.ps1` directly.
- **Worktrees need explicit paths.** A git worktree has no ignored `build\` or
  `game\`; pass `-Exe <main repo>\build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe`
  and `-WorkDir <main repo>\game` when testing from a worktree.
- **Timing is machine dependent.** Uncaught timeouts (`stop_reason=timeout`
  without `-UntilTick` reached) fail `reached_until_tick`; raise `-Seconds` on
  slower hosts.
- **Pad scripts are test input.** `tools/pad_scripts/pad_script_extended4.txt`
  is the current generated guest-tick script; recipe runs that need menu
  navigation must point `PS2X_PAD_SCRIPT_FILE` at it (or your own script).
