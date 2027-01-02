# FMA3 Launcher

A single-file Windows WinForms front end for the recompiled **Fullmetal Alchemist 3**
(`SLPM_660.73`) runner, styled after the Longshot Launcher: hero header with the keyed
logo, a Play landing page with status tiles and a big **Play** button, settings split
into tabs, a live environment preview, and a persistent **YOUR BUILD** strip.

![Launcher screenshot](../docs/media/launcher.png)

## Build

Requires only the .NET Framework 4.x compiler that ships with Windows
(`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`). From the repository root:

```bat
launcher\build_launcher.bat
```

Compiles `launcher\FMA3Launcher.cs` into `launcher\FMA3Launcher.exe` (winexe, ~75 KB).
The exe, `settings.ini` and `logs\` are git-ignored.

### Screenshot flag

`FMA3Launcher.exe --screenshot <out.png> [--tab <n>]` renders the form to a PNG and
exits without launching the game (`--tab` selects the page: 0 Play, 1 Display,
2 Input, 3 Saves, 4 Mods & Patches, 5 Advanced, 6 About). Used to refresh
`docs/media/launcher.png`.

## UI tour

- **Hero header** — keyed `docs/media/logo.png` (white background removed at runtime),
  headline "Fullmetal Alchemist 3 — Recomp", subtitle.
- **Tab strip** — `Play`, `Display`, `Input`, `Saves`, `Mods & Patches`, `Advanced`, `About`.
- **Play (landing)** — four status tiles (Runner exe, Game ELF · SLPM_660.73, Pad
  script, optional Disc image). Each tile turns green **Found ✓** or red **Missing**;
  **Choose file…** / **Change…** opens a file picker. Below: the big gold **Play**
  button, **Stop**, live status (Ready / Running · elapsed / Exited code N · elapsed),
  a short "How it works" line, and the **LIVE LOG** tail card (last 200 lines,
  toggle with **Show tail**).
- **Settings tabs** share a read-only **Environment preview** card on the right that
  updates live with every option.
- **About & Status** — repository path, git branch @ short commit (with
  `(local changes)` if the working tree is dirty), minimal-recipe summary, all four
  paths, **Open logs**, **Open repo**, **Save log…** and the log folder path.
- **YOUR BUILD strip** (always visible) — runner exe path, build date/size, and the
  last run exit code / elapsed time / timestamp.

## Path auto-detection

The launcher walks up from its own folder, the current directory and the app base
directory to find the repository root (markers: `tools\run_game.ps1`,
`pad_script_extended3.txt`, `game\`, `build\game_r5900\`, `docs\media\`, `.git`).
Defaults:

| Item | Default path |
| --- | --- |
| Runner exe | `build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe` |
| Game ELF | `game\SLPM_660.73` |
| Pad script | `pad_script_extended3.txt` |
| Input map (optional) | none by default (see `config\input.example.ini`) |
| English translation folder | `tools\ref\AGT\FMAKamiData` when it exists |
| Mod pack folders (optional) | none by default (`;`-separated) |
| Pnach patch (optional) | empty = runtime auto-loads `game\patches.pnach` if present |
| Disc image (optional) | first `*.iso` in the repo root or `disc\` (informational only; no env var) |

Paths and all options are saved to `launcher\settings.ini` on exit. Saved paths are
kept when they still exist or when no default exists.

## Launch behaviour

**Play** requires the Runner exe, Game ELF and Pad script to exist, then starts the
runner with `WorkingDirectory = <folder containing SLPM_660.73>`, argument
`SLPM_660.73`, and `CreateNoWindow` + stdout/stderr redirected. Inherited `PS2X_*`
variables are stripped from the child environment first, so the GUI is the single
source of truth. **Stop** kills the process tree with `taskkill /PID <pid> /T /F`
(falling back to `Process.Kill`).

## Options to environment variables

### Always set (minimal working recipe core)

| Env var | Value |
| --- | --- |
| `PS2X_IRQ_THREAD_STACK` | `1` |
| `PS2X_SIF_IOP_STANDIN` | `1` |
| `PS2X_UNCAPPED_FPS` | `1` while **Uncapped FPS** is checked (Input tab, default on) |
| `PS2X_PAD_SCRIPT_FILE` | pad script path |
| `PS2X_INPUT_MAP` | optional input map `.ini` path (Input tab; sent when set) |

### Advanced tab — forced flags (on when **Use minimal working recipe** is checked, default on)

| Env var | Option |
| --- | --- |
| `PS2X_FORCE_MENU_CONFIRM=1` | Force menu confirm |
| `PS2X_FORCE_154E10_BIT8=1` | Force 154E10 bit8 |
| `PS2X_DISABLE_CONFIRM_PATH_FIX=1` | Disable confirm-path fix |

Unchecking **Use minimal working recipe** enables the three checkboxes so they can be
toggled individually.

### Advanced tab — diagnostics (runtime-optional, zero cost when off)

| Env var | Option |
| --- | --- |
| `PS2X_SCENE_WATCH=1` | Scene watch |
| `PS2X_VU1_TRACE=1` | VU1 trace |
| `PS2X_VIF1_TRACE=1` | VIF1 trace |

### Saves tab

| Env var | Option |
| --- | --- |
| `PS2X_SAVE_STATE_AT_TICK` | **Save at tick** + positive integer tick (e.g. `200000`) |
| `PS2X_SAVE_STATE_PATH` | Save file path (empty defaults to `launcher\savestate_<tick>.bin`) |
| `PS2X_SAVE_STATE_EXIT=1` | Set together with **Save at tick** so the run exits at the tick |
| `PS2X_LOAD_STATE` | **Load savestate on launch** + save file path |
| `PS2X_QUICKSAVE_PATH` | **Quick save (.bin)** path; empty uses `<runner exe dir>\savestate_slot1.bin` (F5 quick save / F9 quick load) |

### Display tab (runtime-optional — harmless if the current runtime build ignores them)

| Env var | Option / values |
| --- | --- |
| `PS2X_WINDOW` | Window size combo: `1280x896` or `1920x1080` (Default sends nothing, 640x448) |
| `PS2X_FULLSCREEN=1` | Fullscreen checkbox (F11 toggles fullscreen in-game) |
| `PS2X_FILTER` | Present filter combo: `linear` or `nearest` (Default sends nothing) |
| `PS2X_ASPECT` | Aspect combo: `16:9` for 16:9 stretched (4:3 native sends nothing) |
| `PS2X_TEX_FILTER` | Texture filter combo: `linear` or `nearest` (Default sends nothing) |
| `PS2X_UPSCALER` | Upscaler combo: `nearest`, `linear`, `fsr`, `easu` or `integer` (Default sends nothing) |
| `PS2X_ASPECT_WIDE=1` | **True 16:9 widescreen (3D)** checkbox (wider projection; pair with Aspect 16:9) |
| `PS2X_HUD=1` | **HUD enabled** checkbox |

### Mods & Patches tab (env-gated, off by default)

| Env var | Option |
| --- | --- |
| `PS2X_TEXT_PATCH` | **English translation (AGT text patch)** + AGT data folder (default `tools\ref\AGT\FMAKamiData`; toggle is enabled only when the folder exists) |
| `PS2X_MODS=1` | **Mod overlay** checkbox |
| `PS2X_MOD_DIR` | Optional mod pack folders separated by `;` (**Add folder…** appends) |
| `PS2X_PATCH_FILE` | **Patch file (.pnach)** picker; empty = runtime auto-loads `game\patches.pnach` if present |
| `PS2X_PATCH_VERIFY=1` | **Verify patches** checkbox |
| `PS2X_MOD_TRACE=1` | **Mod trace** diagnostic checkbox |
| `PS2X_IOP_RPC_TRACE=1` | **IOP RPC trace** diagnostic checkbox |

The Environment preview card (Display / Input / Saves / Mods & Patches / Advanced)
shows exactly what will be passed, sorted by key.

## Logs

Every run writes to `launcher\logs\`:

- `run_<yyyyMMdd_HHmmss>.out` — launch header (exe, args, cwd, environment) plus stdout
- `run_<yyyyMMdd_HHmmss>.err` — stderr

The **LIVE LOG** card shows the last 200 lines (stderr prefixed `[err]`); output files
are written even when the tail is hidden. **Save log…** on the About tab writes the
current tail to a file of your choice.
