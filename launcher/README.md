# FMA3 Launcher

A single-file Windows WinForms front end for the recompiled **Fullmetal Alchemist 3**
(`SLPM_660.73`) runner. Dark theme, auto-detected paths, one-click launch with the
minimal 3D recipe environment, streaming log tail, and savestate controls.

![Launcher screenshot](../docs/media/launcher.png)

## Build

Requires only the .NET Framework 4.x compiler that ships with Windows
(`C:\Windows\Microsoft.NET\Framework64\v4.0.30319\csc.exe`). From the repository root:

```bat
launcher\build_launcher.bat
```

This compiles `launcher\FMA3Launcher.cs` into `launcher\FMA3Launcher.exe`
(winexe, ~45 KB). The exe, `settings.ini` and `logs\` are git-ignored.

## Run

Double-click `launcher\FMA3Launcher.exe`. It walks up from its own folder (and the
current directory) to find the repository root and auto-detects:

| Item | Default path |
| --- | --- |
| Runner exe | `build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe` |
| Game ELF | `game\SLPM_660.73` |
| Pad script | `pad_script_extended3.txt` |

The three status chips in the header turn green when a path exists; click a chip
to pick a different file. Last-used paths and options are saved to
`launcher\settings.ini` on exit.

**Launch Game** starts the runner with `WorkingDirectory = <folder of SLPM_660.73>`,
passes `SLPM_660.73` as its argument, and injects the environment variables below.
**Stop** kills the whole process tree (`taskkill /T /F`).

## Options to environment variables

### Always set (minimal recipe core)

| Env var | Value |
| --- | --- |
| `PS2X_IRQ_THREAD_STACK` | `1` |
| `PS2X_SIF_IOP_STANDIN` | `1` |
| `PS2X_UNCAPPED_FPS` | `1` while **Uncapped FPS** is checked (default on) |
| `PS2X_PAD_SCRIPT_FILE` | pad script path |

### Advanced — forced flags (on when **Use minimal-recipe defaults** is checked)

| Env var | Option |
| --- | --- |
| `PS2X_FORCE_MENU_CONFIRM=1` | Force menu confirm |
| `PS2X_FORCE_154E10_BIT8=1` | Force 154E10 bit8 |
| `PS2X_DISABLE_CONFIRM_PATH_FIX=1` | Disable confirm-path fix |

Unchecking **Use minimal-recipe defaults** enables the three individual checkboxes
so they can be toggled independently.

### Diagnostics (runtime-optional, zero cost when off)

| Env var | Option |
| --- | --- |
| `PS2X_SCENE_WATCH=1` | Scene watch |
| `PS2X_VU1_TRACE=1` | VU1 trace |
| `PS2X_VIF1_TRACE=1` | VIF1 trace |

### Savestate

| Env var | Option |
| --- | --- |
| `PS2X_SAVE_STATE_AT_TICK` | **Save at tick** + tick number (positive integer, e.g. `200000`) |
| `PS2X_SAVE_STATE_PATH` | Save file path (defaults to `launcher\savestate_<tick>.bin` when empty) |
| `PS2X_SAVE_STATE_EXIT=1` | Set together with **Save at tick** so the run exits at the tick |
| `PS2X_LOAD_STATE` | **Load savestate on launch** + save file path |

### Display (runtime-optional — harmless if the current runtime build ignores them)

| Env var | Option / values |
| --- | --- |
| `PS2X_WINDOW` | Window size combo: `1280x896` or `1920x1080` (Default sends nothing, 640x448) |
| `PS2X_FULLSCREEN=1` | Fullscreen checkbox |
| `PS2X_FILTER` | Present filter combo: `linear` or `nearest` (Default sends nothing) |
| `PS2X_ASPECT` | Aspect combo: `16:9` for 16:9 stretched (4:3 native sends nothing) |
| `PS2X_TEX_FILTER` | Texture filter combo: `linear` or `nearest` (Default sends nothing) |

Inherited `PS2X_*` variables from the launcher's own environment are stripped from
the child process first, so the GUI is the single source of truth for a run.

## Logs

Every run writes to `launcher\logs\`:

- `run_<yyyyMMdd_HHmmss>.out` — launch header (exe, args, cwd, environment) plus stdout
- `run_<yyyyMMdd_HHmmss>.err` — stderr

The **LOG** card shows the last 200 lines of both streams (stderr lines prefixed
`[err]`); untick **Show log tail** to hide it. Output files are written either way.
The status line shows `Running · h:mm:ss`, then `Exited (code N) · h:mm:ss` with the
elapsed time.
