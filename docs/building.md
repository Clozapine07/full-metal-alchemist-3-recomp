# Building

End-to-end guide for turning your own copy of **Fullmetal Alchemist 3: Kami o Tsugu
Shoujo** (`SLPM-66073`, Japan) into a native Windows x64 executable.

The pipeline is:

```
your disc -> extracted ELF -> Ghidra R5900 export (config/fma3.*)
          -> ps2_recomp.exe -> recomp_out_r5900/ (43k+ C++ TUs)
          -> CMake/Ninja + ps2recomp runtime (with tools/patches applied)
          -> build/game_r5900/.../ps2EntryRunner.exe
```

No game files are stored in this repository; you need your own disc image.

## 1. Prerequisites

Versions used and verified on the current tree (from `README.md` and the archived
toolchain table in `docs/archive/project_log.md`):

| Component | Version used | Notes |
| --- | --- | --- |
| Windows | 11 x64 | batch / PowerShell scripts |
| Visual Studio | 2022 Build Tools or 2026/VS18 Community | MSVC 19.52, toolset 14.52 |
| Windows SDK | 10.0.26100 | |
| CMake | 4.3.1 | VS-bundled copy works |
| Ninja | 1.13 | VS-bundled copy works |
| JDK | 21+ | Ghidra 12.2 requires 21 |
| Ghidra | 12.2 PUBLIC | unpacked to `tools\ghidra\ghidra_12.2_PUBLIC` |
| Ghidra extension | `ghidra-emotionengine-reloaded` for Ghidra 12.2 (release v2.1.39) | **mandatory**; `extension.properties` must report `version=12.2` |
| Python | 3.12 | with `pycdlib`, `capstone` (helper tools only) |
| Git | any recent | for patches and worktrees |

`tools\env.bat` hard-codes the Visual Studio path
`C:\Program Files\Microsoft Visual Studio\18\Community`. If your VS/CMake/Ninja live
elsewhere, edit `tools\env.bat` to point `VSROOT`, `CMAKE` and `NINJA_DIR` at your
install before running any `tools\*.bat`.

### Get the sources

```bash
git clone https://github.com/Clozapine07/full-metal-alchemist-3-recomp.git
cd full-metal-alchemist-3-recomp
```

The upstream recompiler is **not vendored** — clone it next to this repo as
`ps2recomp/` (gitignored):

```bash
git clone https://github.com/ran-j/ps2recomp.git ps2recomp
```

Keep `ps2recomp/` pure upstream except for the patches in `tools/patches/`.

## 2. Extract the game ELF from your disc

```bat
python tools\iso_probe.py   "path\to\your.iso"
python tools\iso_extract.py "path\to\your.iso" game SLPM_660.73 SYSTEM.CNF
python tools\elf_info.py    game\SLPM_660.73
```

Confirm `game\SLPM_660.73` matches the target facts in `README.md` (size 2,274,992
bytes, SHA-256 `33BD56710AC399DB7FF77B2F51596DB45015F35B47D4FCB68EF4456D25B3AC50`).
A different region or patched ELF is a different target; every address will shift.

## 3. Build the upstream host tools

```bat
cmd /c tools\build.bat
```

This configures `ps2recomp/` into `build\ps2x` with Ninja, RelWithDebInfo,
`PS2X_BUILD_STUDIO=OFF`, `PS2X_BUILD_TEST=OFF`, and builds:

- `build\ps2x\ps2xRecomp\ps2_recomp.exe` (the recompiler)
- `build\ps2x\ps2xAnalyzer\ps2_analyzer.exe` (analyzer)
- the runtime library and runner

Success prints `BUILD_OK`. Common failures:

- `E_VCVARS: ...` — Visual Studio path in `tools\env.bat` is wrong.
- `E_CONFIGURE: ...` / `E_BUILD: ...` — see the CMake/Ninja output above the marker.

## 4. Install Ghidra 12.2 + the R5900 extension and export boundaries

1. Download/unpack **Ghidra 12.2 PUBLIC** to `tools\ghidra\ghidra_12.2_PUBLIC`
   (so `tools\ghidra\ghidra_12.2_PUBLIC\support\analyzeHeadless.bat` exists) and use
   JDK 21+.
2. Install **`ghidra-emotionengine-reloaded`** into
   `tools\ghidra\ghidra_12.2_PUBLIC\Ghidra\Extensions\ghidra-emotionengine-reloaded`.
   Verify its `extension.properties` reports `version=12.2` (matching this Ghidra
   install). **Version mismatch is the #1 silent failure**: the extension does not
   load, the `r5900:LE:32:default` language is unavailable, and the export fails or
   produces nothing.
3. Create the empty project directory `ghidra_proj` at the repo root (it must exist
   before running; the script checks for it).
4. Run the headless export:

   ```bat
   cmd /c tools\export_ghidra.bat
   ```

   This imports `game\SLPM_660.73` with `-processor r5900:LE:32:default`, runs
   `tools\ghidra_scripts\ExportPS2FunctionsAuto.java` with the upstream Ghidra
   script path, and writes `config\fma3.toml` and `config\fma3.csv`. Success prints
   `GHIDRA_EXPORT_OK`. `analyzeHeadless` can exit 0 after a failed import, so the
   script trusts the existence of `config\fma3.csv` instead of the exit code.

   Expected export scale: ~6,569 functions, ~36,911 labels, ~43,480 CSV records
   (89.8% of image decoded).

**Redoing an export:** delete `ghidra_proj` contents (the import refuses to
overwrite an existing program) but keep the `ghidra_proj` folder itself present.
`tools\ghidra_process.bat <Script.java> [args]` runs a small script against the
already-imported program without re-analysis.

`config/fma3.toml` and `config/fma3.csv` are gitignored local artefacts. The
template in `templates/game.toml.example` shows the field meanings; the exported
`fma3.toml` contains the Ghidra-generated `stubs` list plus your local absolute
`input`, `output` and `ghidra_output` paths — edit those paths for your machine.

### `entry_points` note

The export does not know about jump-table-only entry points that Ghidra missed.
The project's verified list lives in `entry_points` under `[general]` in
`config\fma3.toml` and currently has **32 entries** (including `0x296860`,
`0x294ed0`, the six jump-table targets `0x181490`, `0x1814D0`, `0x199E30`,
`0x1B5C90`, `0x1B5CB0`, `0x2A1C10`, and the interior-label hints). If you
regenerate `config\fma3.toml` from Ghidra, re-add the `entry_points` list (see
`tools/entrypoint_candidates.md` and `tools/notes/synthetic_entry_promotion.md`).

Adding verified addresses to `entry_points` and re-running `ps2_recomp.exe` is the
supported way to promote a missing entry to a real translation unit. The old
runtime synthetic-entry workaround flags (`PS2X_FIX_MISSING_ENTRY_296860`,
`_294ed0`, `_1B5C90`) are obsolete.

## 5. Apply the runtime patches

From the `ps2recomp/` clone:

```bat
cd ps2recomp
git checkout -- .
git apply ..\tools\patches\0001-runtime-diagnostics.patch
git apply ..\tools\patches\0002-ee-thread-priority0.patch
git apply ..\tools\patches\0004-elf-return-reachability.patch
git apply ..\tools\patches\0005-elf-pointer-flow.patch
git apply ..\tools\patches\0006-elf-cop-branches.patch
git apply ..\tools\patches\0007-jalr-zero-link.patch
git apply ..\tools\patches\0008-gif-arbiter-order.patch
cd ..
```

Notes:

- `0001-runtime-diagnostics.patch` is the large cumulative runtime deviation
  (EE scheduler/threads, SIF/IOP stand-in, SIO2/PADMAN, VU1/VIF1 fixes, savestate,
  env diagnostics, modern presentation env options). It is generated against the
  pinned upstream base and must be regenerated with **raw UTF-8** redirection
  (`cmd /c "git diff > ..\tools\patches\0001-runtime-diagnostics.patch"`), never
  PowerShell `>`.
- `0003-zerofill-watch-probe.patch` is a prose design note about a probe already in
  the cumulative patch — **not a unified diff**, do not `git apply` it.
- `0004`–`0007` patch the recompiler sources (`elf_parser.cpp`,
  `control_flow_emitter.cpp`); `0008` patches the GIF arbiter ordering in the
  runtime. Apply before building host tools so `ps2_recomp.exe` includes them.

After applying, rebuild the host tools so the recompiler fixes take effect:

```bat
cmd /c tools\build.bat
```

## 6. Recompile the game

```bat
build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml
```

Output goes to the `output` path in `config/fma3.toml` (the README workflow uses
`recomp_out_r5900`). Expect ~43,481 `.cpp` translation units plus
`register_functions.cpp`, `ps2_recompiled_functions.h` and
`ps2_recompiled_stubs.h`. The recompiler logs function/stub/warning counts; a
healthy run reports 0 errors, 0 decode failures.

Keep generated output out of git (`recomp_out*/` is ignored). **Never edit generated
TUs** — fix `entry_points`, the TOML, or a recompiler patch and regenerate.

## 7. Build the game executable

```bat
python tools\check_build.py --build-dir build\game_r5900 --generated-dir recomp_out_r5900
cmd /c "tools\build_game.bat game_r5900 <abs path>\recomp_out_r5900"
```

- `build_game.bat` arguments: `%1` = build subdirectory under `build\` (use
  `game_r5900`), `%2` = absolute path to the generated C++ directory.
- It configures the repo's root `CMakeLists.txt` (which attaches the generated TUs
  to the upstream `ps2EntryRunner` target), builds RelWithDebInfo with Ninja and
  `PS2X_RUNNER_UNITY_BUILD_BATCH_SIZE=64`, and prints `GAME_BUILD_OK`.
- `check_build.py` is an optional read-only preflight that verifies cache
  paths/settings and required generated files (`register_functions.cpp`,
  `ps2_recompiled_functions.h`, `ps2_recompiled_stubs.h`) and prints
  `PREFLIGHT_OK` or `PREFLIGHT_FAILED`.
- The runner lands at
  `build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe`.

## 8. Run

```powershell
powershell -File tools\run_game.ps1 -Seconds 220 -Tag run1
```

`run_game.ps1` starts `build\game_r5900\...\ps2EntryRunner.exe` with working
directory `game\` and argument `SLPM_660.73`, captures `run1.out` / `run1.err`, kills
it after the timeout, and prints the exit status plus stderr and the last 20 stdout
lines. `-Exe` overrides the executable path, `-Seconds` the timeout, `-Tag` the log
prefix. `-StockMips` opts into the legacy `build\game` export — **do not use it**;
only the R5900 build's dispatch table covers the entry preamble.

For a minimally forced 3D run (A/B-tested recipe, see `README.md` and
`PROJECT_STATE.md` §4):

```powershell
$env:PS2X_IRQ_THREAD_STACK=1
$env:PS2X_SIF_IOP_STANDIN=1
$env:PS2X_UNCAPPED_FPS=1
$env:PS2X_PAD_SCRIPT_FILE="<repo>\pad_script_extended3.txt"
$env:PS2X_FORCE_MENU_CONFIRM=1
$env:PS2X_FORCE_154E10_BIT8=1
$env:PS2X_DISABLE_CONFIRM_PATH_FIX=1
powershell -File tools\run_game.ps1 -Seconds 220 -Tag run_3d
```

The scripted pad-input file (`PS2X_PAD_SCRIPT_FILE`) is local test input and is not
tracked in this repository — provide your own script or run without input. The full
env flag catalogue (diagnostics, savestate, presentation options `PS2X_WINDOW`,
`PS2X_FULLSCREEN`, `PS2X_FILTER`, `PS2X_ASPECT`, `PS2X_TEX_FILTER`) is in
`PROJECT_STATE.md` §4.

### Launcher (when present)

Some branches carry a Windows GUI launcher under `launcher/`. If `launcher\` exists
in your checkout:

```bat
launcher\build_launcher.bat
launcher\FMA3Launcher.exe
```

It wraps the runner with the minimal recipe environment, savestate controls and a
log tail; see `launcher\README.md` in that branch for options. On `main` without
`launcher/`, use `tools\run_game.ps1`.

## 9. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| Ghidra export produces no CSV; `r5900:LE:32:default` unavailable | `ghidra-emotionengine-reloaded` not installed for this Ghidra version, or `extension.properties` version differs | Install the extension build matching the Ghidra version (12.2 for this tree); confirm `version=12.2` in `tools\ghidra\ghidra_12.2_PUBLIC\Ghidra\Extensions\ghidra-emotionengine-reloaded\extension.properties`. Re-run `tools\export_ghidra.bat`. |
| Export fails on project path | `ghidra_proj` missing, or paths contain `..` | Create the empty `ghidra_proj` folder at repo root; use canonical absolute paths (the batch file resolves `ROOT` via `%%~fI`). Delete project contents (not the folder) to redo an import. |
| `git apply` fails with garbled/UTF-16 errors on `0001-runtime-diagnostics.patch` | Patch regenerated with PowerShell `>` (UTF-16) instead of raw redirection | Regenerate with `cmd /c "git diff > ..\tools\patches\0001-runtime-diagnostics.patch"` from a clean `ps2recomp/` tree at the pinned base; re-apply with `git apply`. |
| `git apply` fails on `0003-zerofill-watch-probe.patch` | It is a prose note, not a unified diff | Do not apply it; the probe is already in `0001`. |
| `LNK1104: cannot open file ... ps2EntryRunner.exe` | Previous runner (or launcher) still running, or one process holds the exe | Close the game window/launcher, or `taskkill /IM ps2EntryRunner.exe /F`, then rebuild. |
| Run exits immediately or dies at the entry jump | Wrong executable: legacy stock-MIPS build `build\game` used instead of `build\game_r5900` | Build with `tools\build_game.bat game_r5900 <abs>\recomp_out_r5900` and run `build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe` (default of `run_game.ps1`; do not pass `-StockMips`). |
| `CMake Error: recomp_out/register_functions.cpp missing` | Game configured before running `ps2_recomp.exe`, or wrong `-DFMA3_RECOMP_DIR` | Run step 6, then pass the absolute generated directory to `build_game.bat`; check with `python tools\check_build.py --generated-dir <dir>`. |
| `PS2X_...` flags seem ignored / wrong presentation | Stale executable not rebuilt after applying `0001` (which now carries presentation env options) | Rebuild with `tools\build.bat` (host/runtime) and `tools\build_game.bat`; verify `build\game_r5900` timestamp. |
| `E_VCVARS` / CMake or Ninja not found | `tools\env.bat` points at a Visual Studio install that does not exist | Edit `VSROOT`/`CMAKE`/`NINJA_DIR` in `tools\env.bat`. |
| Run produces no visible 3D scene | Missing minimal recipe env flags or pad script | Use the recipe in §8; check `PROJECT_STATE.md` §4 for still-required flags (`PS2X_FORCE_154E10_BIT8`, `PS2X_FORCE_MENU_CONFIRM`, `PS2X_DISABLE_CONFIRM_PATH_FIX`). |

## Verification checklist

Record for every run: executable path, env flags, wall time/seconds, final VSync
tick, `p1`/`p2`, active threads, missing-target count (expect 0), sentinel count
(expect 0), and the log file names. Update `PROJECT_STATE.md` and `README.md` after a
verified change.
