<p align="center">
  <img src="docs/media/logo.png" alt="Fullmetal Alchemist 3: The Girl who Succeeds God" width="760">
</p>

<h1 align="center">Fullmetal Alchemist 3 — Recomp</h1>

<p align="center">
  A native Windows static recompilation of <strong>Fullmetal Alchemist 3: Kami o Tsugu Shoujo</strong><br>
  <em>Hagane no Renkinjutsushi 3</em> · PlayStation 2 · Japan · <code>SLPM-66073</code><br>
  <strong>Recompiled from your own disc — no emulator in the loop.</strong>
</p>

<p align="center">
  <a href="#status">Status</a> ·
  <a href="#progress">Progress</a> ·
  <a href="#features">Features</a> ·
  <a href="#the-target">Target</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#runtime-notes">Runtime notes</a> ·
  <a href="#roadmap">Roadmap</a> ·
  <a href="PROJECT_STATE.md">Project state</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-f2c94c" alt="License: GPL-3.0-only"></a>
  <img src="https://img.shields.io/badge/status-bring--up-b33a3a" alt="Status: bring-up">
  <img src="https://img.shields.io/badge/target-SLPM--66073-2ea44f" alt="Target: SLPM-66073">
  <img src="https://img.shields.io/badge/platform-Windows%2011%20x64-0a66c2" alt="Platform: Windows 11 x64">
  <img src="https://img.shields.io/badge/engine-ps2recomp-6f42c1" alt="Engine: ps2recomp">
</p>

---

## Progress: 86% of a complete, playable recomp

```
███████████████████████████████████████████░░░░░░░   86 / 100
```

Weighted across the workstreams below (toward an env-free, playable Windows
recomp with 16:9 / modern presentation). Not a line count — each figure is
backed by a verified run (latest: 1,506,600 ticks, 730,867 VU1 GIF packets,
zero missing-target; clean boot with all 9 disc IRX loaded, 0 missing).

| Workstream | Weight | Done | State |
| --- | ---: | ---: | --- |
| Toolchain, Ghidra R5900 export, recompiler, build | 15% | 100% | 43,481 TUs, clean regenerate → build → run |
| EE boot, heap, SIF init + RPC | 12% | 95% | Handshakes through the guest's own callbacks; IOP→EE RPC bridge |
| IOP modules + input | 12% | 95% | 9 disc IRX load/start; real pad delivery through PADMAN/SIO2, channel model default-off, real empty-card MCSERV `GetEntSpace`/`GetDir`; scripted pad drives NEW GAME |
| Display / GS / VU1 3D rendering | 15% | 95% | FMV + 3D scene render; VU1 microcode runs; render scale, upscaler, true 16:9 |
| Boot path to the 3D scene | 10% | 95% | FMV → title → menu → story dialogue → `FUN_001b5ef0` → 3D scene, verified |
| Clean env-free boot | 10% | 85% | Real SIF/GS-IRQ paths carry boot (no forced boot flags); scripted pad + real MCSERV empty-card directory drives title → menu → NEW GAME |
| Gameplay / scene logic past the intro | 12% | 52% | 3D scene renders and advances through real pad input; scene-exit teardown chain verified; full walk-through not yet proven |
| Disc / file I/O | 5% | 40% | Boot files, IRX and mod/translation overlays served; general IOMAN/CDVD I/O partial |
| Audio / SPU2 | 4% | 90% | Real-time wall-clock SPU2 pump at 48 kHz, 0 underruns; audio-ready hack retired |
| Modern PC features | 3% | 85% | 16:9, render scale 2–4, upscaler, translation, quicksave/HUD, pnach, mod packs |
| Diagnostics + savestate | 2% | 100% | Cross-process checkpoint verified bit-identical (blob v2); broad env-gated traces |

**What remains to reach 100%:** MCSERV save-card write semantics, story dialogue
progression past the post-caption load, FMV subtitles, the remaining scene
triggers, and consolidation of the feature branch into main.

## Status

> [!NOTE]
> This is an **unofficial fan project** in active bring-up. You need your own copy
> of the game; no game files or game code are included here, and none ever will be.

**Working today:** the recompiled executable boots through clean real SIF / GS-IRQ
paths (the former SIF stand-in and IRQ stack flags are gone) through EE
initialisation, SIF RPC, the opening FMV, title screen, menu, story dialogue and
the `FUN_001b5ef0` subsystem, and reaches the 3D scene where VU1 executes the
game's microcode and submits Path1 GIF packets to the software GS rasteriser.
Real PADMAN → SIO2 → guest input delivers button and analog state; audio runs on
a real-time 48 kHz SPU2 pump; the AGT English translation renders the title logo,
menu and loading captions in English; true 16:9, render supersampling and
present upscalers modernise the picture.

![3D battle scene: Edward and Alphonse in a cobblestone street facing an enemy, HUD 100/100 and 120/120](docs/media/milestone_3d_battle_tick314520.png)

**Not finished yet:** the scripted NEW GAME flow reaches the `0x166xxx` scene
chain using real pad input and the real MCSERV empty-card directory/space calls
(no `PS2X_FORCE_*` flags); save-card write semantics beyond the empty card are
not implemented yet. Story dialogue has not been walked box-by-box, general disc
I/O is partial, FMV subtitles are not implemented, and gameplay beyond the intro
scenes is still being verified. Several modern features listed below live on the
shared integration branch and are pending merge into `main`.

## Progress

| Stage | State |
| --- | --- |
| Ghidra R5900 export | 6,569 functions / 36,911 labels, 89.8% of image decoded |
| Recompilation and build (43,481 TUs) | clean regenerate → build → run reproducible |
| EE CRT init, heap, SIF init | runs to SIF on real paths; handshake answered through the guest's own callbacks |
| SIF RPC (`BIND`/`CALL`/`END`/`RDATA`) | EE packets routed to `ps2xIOP`; CDVD/LOADFILE/IOP-heap routes; real IRX servers answer |
| IOP modules (SIO2MAN, PADMAN, MCMAN, MCSERV, LIBSD, MOD*, MUSDVD) | all nine disc IRX load, start and register RPC servers; MCSERV `GetEntSpace`/`GetDir` return real empty-card values (no entries for `BISLPM-66073sv01..20`, space 1024) |
| VBlank + threading | VBlank IRQ fires, 10 live guest threads, stable over long runs |
| Display / GS | GIF DMA (Path1/Path2) active; FMV and 3D scene render through the software GS rasteriser; render scale 2–4, upscaler, true 16:9 |
| Title / menu / dialogue | title → menu → NEW GAME reached with real pad input (UP moves selection, Circle confirms) → `0x166e50 → 0x166850 → 0x166360` at host tick 331686; guest-tick pad scripts drive Start/Circle/Left/Cross through the real pad path |
| VU1 3D rendering | game microcode runs; Path1 XGKICK packets flow (730k+ per run); XGKICK overflow / VIF1 desync / JR-JALR hazards fixed |
| Audio | real-time wall-clock SPU2 pump (48 kHz, 0 underruns); IOP→EE RPC bridge replaces the audio-ready hack |
| Savestate | in-process and cross-process checkpoints (`PS2XSAVE`/`LOAD`, blob v2) verified bit-identical; quicksave F5 / quick-load F9 |
| Disc / file I/O | CDVD HLE serves boot files, disc IRX and overlay packs (translation / mods); general file I/O partial |
| Modern PC features | window/fullscreen/filter/aspect/tex-filter, render scale, upscaler, true 16:9, HUD, pnach, mod packs, English translation, input remap |

## Features

| Feature | How |
| --- | --- |
| **Launcher** | WinForms front end (`launcher/`): Play page with status tiles and big Play button, Display / Input / Saves / Mods & Patches / Advanced / About tabs, live environment preview, log tail. See [launcher/README.md](launcher/README.md). |
| **English translation** | AGT `FMAKamiData` text + font + texture overlay driven in the runtime via `PS2X_TEXT_PATCH=<dir>` (no disc patch). See [docs/english-translation.md](docs/english-translation.md). |
| **Widescreen / upscaling** | True 16:9 projection (`PS2X_ASPECT_WIDE=1`), presentation aspect (`PS2X_ASPECT=16:9`), software GS supersampling (`PS2X_RENDER_SCALE=2..4`, [tools/notes/render_scale.md](tools/notes/render_scale.md)), present upscaler (`PS2X_UPSCALER=nearest\|linear\|fsr\|easu\|integer`). |
| **Saves** | Cross-process savestate (`PS2X_SAVE_STATE_*` / `PS2X_LOAD_STATE`), quicksave F5 / quick-load F9 (`PS2X_QUICKSAVE_PATH`), on-screen HUD toggle F2 (`PS2X_HUD=1`). |
| **Patching** | pnach patch files (`PS2X_PATCH_FILE`, auto `game\patches.pnach`, optional `PS2X_PATCH_VERIFY=1`). |
| **Mod packs** | Whole-disc overlay folders via `PS2X_MOD_DIR` / `PS2X_MODS=1` (later packs override earlier ones). |
| **Input** | Keyboard/gamepad remap INI (`PS2X_INPUT_MAP`, sample `config/input.example.ini`), guest-tick pad scripts (`PS2X_PAD_SCRIPT_FILE`), generator in `tools/pad_scripts/`. |
| **Diagnostics** | Env-gated scene/VU1/VIF1/branch/memory/SIF/SPU2 traces and hardware-watch tools; zero cost when off. |

<p align="center">
  <img src="docs/media/launcher.png" alt="FMA3 Launcher — Play page" width="720">
</p>

<p align="center">
  <img src="docs/media/english_translation_ui.png" alt="English title screen: FULLMETAL ALCHEMIST 3 logo and translated menu" width="420">
  <img src="docs/media/english_translation_caption_full.png" alt="English loading caption: Valdolla: 1st District" width="420">
</p>

## The target

| Field | Value |
| --- | --- |
| Serial | `SLPM-66073` (Japan, NTSC) |
| ELF SHA-256 | `33BD56710AC399DB7FF77B2F51596DB45015F35B47D4FCB68EF4456D25B3AC50` |
| Type | `ELF32` little-endian, `ET_EXEC`, `e_flags = 0x20924000` |
| Entry | `0x00100008` |
| Load segment | one `PT_LOAD` at `0x00100000`, `filesz 0x22B480`, `memsz 0x26F000` |
| Symbols | none — `.symtab`/`.strtab` are zero-length (fully stripped) |

No symbols exist to lean on, which is why the R5900 Ghidra workflow below is
load-bearing. A region/patch difference moves every address: retail and any
fan-patched ELF are separate targets.

## How it works

1. **Ghidra + `ghidra-emotionengine-reloaded`** imports the retail ELF with the
   R5900 language (`r5900:LE:32:default`) and exports function boundaries to
   `config/fma3.csv`.
2. **`ps2_recomp.exe`** turns each function into a C++ translation unit
   (`recomp_out_r5900/`), with a dispatch table covering every function address.
3. **`ps2xRuntime`** links those TUs against the upstream runtime, plus the IOP
   emulator (`ps2xIOP`) that boots the disc's IRX modules on a R3K interpreter.
4. **Runtime patches** in `tools/patches/` carry every local deviation from
   upstream (EE thread/scheduler fixes, SIF/DMA/INTC paths, SIO2/PADMAN,
   VIF1/VU1 correctness, audio pump, savestate, text overlay, presentation,
   diagnostics). Upstream `ps2recomp/` stays untouched; patches are applied to a clone.

## Requirements

| Component | Version used | Notes |
| --- | --- | --- |
| Windows | 11 x64 | scripts are batch / PowerShell |
| Visual Studio | 2022 Build Tools or 2026 Community | MSVC 19.52 / toolset 14.52 |
| Windows SDK | 10.0.26100 | |
| CMake | 4.3.1 | bundled copy works |
| Ninja | 1.13 | bundled copy works |
| JDK | 21+ | Ghidra 12.2 requires 21 |
| Ghidra | 12.2 PUBLIC | |
| Ghidra extension | `ghidra-emotionengine-reloaded` v2.1.39 (Ghidra 12.2 build) | **mandatory** — version must match or it silently does not load |
| Python | 3.12 with `pycdlib`, `capstone` | helper tools only |

## Getting started

1. Clone the upstream recompiler next to this repository (it is not vendored):
   ```bash
   git clone https://github.com/ran-j/ps2recomp.git ps2recomp
   ```
2. Build the host tools: `cmd /c tools\build.bat`
   (produces `ps2_recomp.exe`, `ps2_analyzer.exe`, the runtime lib and runner).
3. Extract from your own disc:
   ```bash
   python tools\iso_probe.py   "path\to\your.iso"
   python tools\iso_extract.py "path\to\your.iso" game SLPM_660.73 SYSTEM.CNF
   python tools\elf_info.py    game\SLPM_660.73
   ```
4. Install `ghidra-emotionengine-reloaded` into `tools\ghidra\...\Ghidra\Extensions\`
   and check `extension.properties` matches the Ghidra version.
5. Export boundaries: `cmd /c tools\export_ghidra.bat`
6. Apply the runtime patches to the `ps2recomp` clone (see `tools/patches/`),
   recompile with `build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml`, and
   build the game: `cmd /c "tools\build_game.bat game_r5900 <abs path>\recomp_out_r5900"`
7. Run for a fixed window (hard timeout): `powershell -File tools\run_game.ps1 -Seconds 220 -Tag run1`
   (defaults to `build\game_r5900`; `-StockMips` selects the old stock-MIPS build).

### Launcher

A GUI front end for the runner lives in `launcher/`:

```bat
launcher\build_launcher.bat
launcher\FMA3Launcher.exe
```

It auto-detects the runner exe, `game\SLPM_660.73`, the pad script and an
optional disc image, launches from a Play landing page with a big **Play** button,
and splits options into **Display / Input / Saves / Mods & Patches / Advanced / About**
tabs with a live environment preview, status tiles, and a persistent **YOUR BUILD**
strip. See [launcher/README.md](launcher/README.md) for the full env-var mapping
and `docs/media/launcher.png` for a screenshot.

## Runtime notes

**Minimal clean verification recipe** — real pad input, real MCSERV
empty-card directory, no forced boot/menu flags, no SIF stand-in:

```powershell
$env:PS2X_UNCAPPED_FPS=1
# menu NEW GAME (title menu UP -> index 0, Circle confirms):
$env:PS2X_PAD_SCRIPT_FILE="<repo>\tools\pad_scripts\pad_script_newgame.txt"
# or title/menu exploration:
# $env:PS2X_PAD_SCRIPT_FILE="<repo>\tools\pad_scripts\pad_script_extended4.txt"
# optional:
$env:PS2X_SCENE_WATCH=1
# resume from a checkpoint:
$env:PS2X_LOAD_STATE="<file>"
# pnach patches (empty = auto-load game\patches.pnach if present):
$env:PS2X_PATCH_FILE="<file.pnach>"
```

With `PS2X_PAD_SCRIPT_FILE=tools/pad_scripts/pad_script_newgame.txt` (and
optional `PS2X_SCENE_WATCH=1`) the clean run reaches the title menu `0x22e290`,
moves with UP, and follows `0x22e290 → 0x22e220 → 0x22e1d0 → 0x22e0f0 →
0x166e50 → 0x166850 → 0x166360` at host tick 331686 (~205 s uncapped),
0 missing-target, 10 active threads, 0 crashes.

Retired as real-path no-ops: `PS2X_DISABLE_CONFIRM_PATH_FIX`,
`PS2X_SIF_IOP_STANDIN`, `PS2X_IRQ_THREAD_STACK`, `PS2X_SIF_BOOT_READY`.
**Retired legacy (no longer needed, do not add to new recipes):**
`PS2X_FORCE_MENU_CONFIRM`, `PS2X_FORCE_154E10_BIT8` — the pad lane and real
MCSERV directory semantics replaced them.

**Title menu navigation (real pad, channel force default off):** at the title
menu `0x22e290`, UP (`0x10`) / DOWN (`0x40`) move the selection through the
edge+repeat register `0x36c698`; index 1 (default) is the card/load dialog,
index 0 is direct NEW GAME. Circle (`0x2000`) confirms. Cross (`0x4000`) exits
the save dialog.

**MCSERV HLE:** `GetEntSpace` returns 1024 and `GetDir` returns the real
empty-card directory (no entries for `BISLPM-66073sv01..20`), which is what lets
the menu confirm chain reach NEW GAME without any force flags.

**Guest-tick pad scripts:** `tools/pad_scripts/make_pad_script.py` has two modes:
`--mode extended4` (default) reads `pad_script_extended3.txt` and emits
`tools/pad_scripts/pad_script_extended4.txt`; `--mode newgame` emits
`tools/pad_scripts/pad_script_newgame.txt` (the compact verified NEW GAME
timeline: `guesttick_left` prefix through tick 890, UP held ticks 950–957,
Circle pulses from tick 1015). Regenerate with:

```powershell
python tools\pad_scripts\make_pad_script.py --mode newgame
```

Pulses are placed in the **EE vblank tick domain** (`g_ps2CurrentVSyncTick`,
counted from tick 0) — not the host-loop monitor `tick=` printed by
`[run:tick]`/`[scene]` logs, which runs hundreds of times faster in uncapped
runs. Verified with real PADMAN→SIO2→`0x488c40`→`0x36c640` input: passes
`0x1644c0`, `0x163d80→0x163d40`, the title Start gate `0x22e6b0→0x22e670`, and
the title menu `0x22e290 → 0x22e220 → 0x22e1d0 → 0x22e0f0 → 0x166e50 → 0x166850
→ 0x166360`.

**Savestate** (cross-process checkpoints, blob v2, verified bit-identical at tick + delta):

```powershell
# save at EE VSync tick 200000 and exit
$env:PS2X_SAVE_STATE_AT_TICK=200000; $env:PS2X_SAVE_STATE_PATH="<file>"; $env:PS2X_SAVE_STATE_EXIT=1
# resume in a fresh process
$env:PS2X_LOAD_STATE="<file>"
```

**Display / modern presentation** (all optional, default off):

| Env var | Values | Effect |
| --- | --- | --- |
| `PS2X_WINDOW` | `1280x896`, `1920x1080` | Initial window size (default 640x448) |
| `PS2X_FULLSCREEN` | `1` | Start fullscreen (F11 toggles in-game) |
| `PS2X_FILTER` | `nearest`, `linear` | Present filter |
| `PS2X_TEX_FILTER` | `ps2`, `linear`, `nearest` | Guest texture filter override |
| `PS2X_ASPECT` | `4:3`, `16:9` | Presentation aspect |
| `PS2X_ASPECT_WIDE` | `1` | True 16:9 projection (pair with `PS2X_ASPECT=16:9`) |
| `PS2X_RENDER_SCALE` | `2`–`4` | Software GS shadow supersampling ([notes](tools/notes/render_scale.md)) |
| `PS2X_UPSCALER` | `nearest`, `linear`, `fsr`, `easu`, `integer` | Present upscaler shader |
| `PS2X_HUD` | `1` | On-screen HUD (F2 toggles) |

**Translation, patches, mods:** `PS2X_TEXT_PATCH=<AGT data dir>` enables the
English translation (see [docs/english-translation.md](docs/english-translation.md));
`PS2X_PATCH_FILE=<file.pnach>` loads pnach patches (`PS2X_PATCH_VERIFY=1` to
verify); `PS2X_MODS=1` / `PS2X_MOD_DIR=<dir>[;<dir>...]` overlays whole disc
files from mod pack folders.

**Diagnostics** (all env-gated, zero cost when off): `PS2X_SCENE_WATCH`,
`PS2X_VU1_TRACE`, `PS2X_VIF1_TRACE`, `PS2X_BRANCH_WATCH=<addr,...>`,
`PS2X_MEM_WATCH=<addr[:w],...>`, `PS2X_SEMA_TRACE`, `PS2X_THREAD_TRACE`,
`PS2X_IOP_THREAD_DUMP`, `PS2X_CDVD_TRACE`, `PS2X_SIF_RPC_TRACE`,
`PS2X_SPU2_TRACE`, `PS2X_TEXT_TRACE`, `PS2X_MOD_TRACE`, `PS2X_IOP_RPC_TRACE`.

**Input remap** (`PS2X_INPUT_MAP=<ini path>`): optional INI file remapping keyboard
and gamepad bindings in the shared `hostPadButtons()` path used by both the EE pad
stubs and the IOP's SIO2 DualShock2 state. Sections: `[keyboard]` (`Cross=X`, raylib
`KEY_*` names, prefix optional), `[gamepad]` (`Cross=RIGHT_FACE_DOWN`, raylib
`GAMEPAD_BUTTON_*` names), `[analog]` (`LeftX=A/D`, `LeftY=W/S`, `RightX=...`,
`RightY=...`, `deadzone=0.15`; keyboard stick axes feed the EE libpad analog read
path, while the IOP DualShock2 path is button-only). Unset keeps the built-in
bindings unchanged; `[padmap]` logs the loaded mapping count and warns on unknown
names. Sample: `config/input.example.ini`. `PS2X_INPUT_MAP_TRACE=1` logs
`hostPadButtons` transitions.

## Roadmap

| Open item | What it needs |
| --- | --- |
| MCSERV save-card semantics | Save-card write/create flows beyond the real empty-card `GetEntSpace` / `GetDir` (empty directory, space 1024) so saves round-trip. |
| Story dialogue progression | Fix the post-caption load stall so the scripted run reaches a visible story dialogue box with the English text/font overlay. |
| FMV subtitles | Runtime movie-name hook plus the `.ass` → `subs` frame table/font data and a GS packet or post-FMV overlay. |
| Remaining scene triggers | Walk the scene-exit teardown chain (`0x166360 → 0x166be0 → 0x166b60 → 0x166ad0`) through real input into full gameplay. |
| Consolidation | Merge the shared feature branch (clean boot, audio pump, true 16:9, upscaler, quicksave/HUD, pnach, mod packs, savestate v2) into `main` and simplify the flag surface. |

## Repository layout

| Path | Contents |
| --- | --- |
| `tools/` | extraction, ELF, Ghidra, build, run, translation and analysis scripts |
| `tools/ghidra_scripts/` | headless exporter variant, `DecompileAt`, `FindCallers`, `ProbeProgram` |
| `tools/pad_scripts/` | guest-tick pad script generator, `pad_script_newgame.txt` and `pad_script_extended4.txt` |
| `tools/patches/` | every runtime deviation from upstream (`0001` diagnostics/runtime, `0002`–`0008` recompiler/GIF fixes, `0009` render scale) |
| `tools/notes/` | short analyses (VU1/XGKICK, render scale, synthetic-entry promotion, lifecycle audit) |
| `launcher/` | WinForms GUI front end for the runner |
| `docs/` | building guide, code conventions, modern-PC features, English translation, media, archived bring-up log (`docs/archive/project_log.md`) |
| `CONTRIBUTING.md` | how to contribute: layout, build/test, patch workflow, verification |
| `CHANGELOG.md` | concise milestone history (Keep a Changelog style) |
| `CMakeLists.txt` | attaches generated sources to the upstream runner target |
| `PROJECT_STATE.md` | current state, verified milestones, active frontier |
| `AGENTS.md` | working agreement for contributors/agents |

## Contributing

Contributions are welcome. Start with [CONTRIBUTING.md](CONTRIBUTING.md) for the
patch-based runtime workflow and verification expectations, then see
[docs/building.md](docs/building.md) for the full build-from-source guide and
[docs/code-conventions.md](docs/code-conventions.md) for runtime, tool and
documentation conventions. Milestone history lives in [CHANGELOG.md](CHANGELOG.md).

You must own a copy of the game; never commit game data or generated translation
units. Parallel work is coordinated in
[issue #1](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/issues/1).

## Credits

- **[ran-j/ps2recomp](https://github.com/ran-j/ps2recomp)** — the PS2 static recompiler and runtime this project builds on.
- **[ghidra-emotionengine-reloaded](https://github.com/chaoticgd/ghidra-emotionengine-reloaded)** — the R5900 / EE language extension for Ghidra.
- **[Ghidra](https://ghidra-sre.org/)** — disassembler/decompiler driving the headless export.
- **[AGTTeam/FMAKamiTranslation](https://github.com/AGTTeam/FMAKamiTranslation)** / **[FMAKamiData](https://github.com/AGTTeam/FMAKamiData)** — MIT-licensed English translation data applied at runtime.
- **[PCSX2](https://pcsx2.net/)** — ground-truth reference for hardware behaviour.

## License

This repository's own code is **GPL-3.0-only** — see [LICENSE](LICENSE). The full
text is the one from [ran-j/ps2recomp](https://github.com/ran-j/ps2recomp), because
this repository ships a modified copy of one of its scripts; that file keeps
upstream attribution.

Fullmetal Alchemist and Hagane no Renkinjutsushi are trademarks of their respective
owners. This project is not affiliated with or endorsed by Square Enix, Bones or
Sony. The license does not cover the original game executable or its assets, and no
game data is distributed here.
