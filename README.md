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
  <a href="#the-target">Target</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#runtime-notes">Runtime notes</a> ·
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

## Progress: 72% of a complete, playable recomp

```
███████████████████████████████░░░░░░░░░░░   72 / 100
```

Weighted across the workstreams below (toward an env-free, playable Windows
recomp with 16:9 / modern presentation). Not a line count — each figure is
backed by a verified run (latest: 1,506,600 ticks, 730,867 VU1 GIF packets,
zero missing-target).

| Workstream | Weight | Done | State |
| --- | ---: | ---: | --- |
| Toolchain, Ghidra R5900 export, recompiler, build | 15% | 100% | 43,481 TUs, clean regenerate → build → run |
| EE boot, heap, SIF init + RPC (BIND/CALL/END/RDATA) | 12% | 95% | Handshakes through the guest's own callbacks; RPC routed to ps2xIOP servers |
| IOP modules + input | 12% | 90% | 9 disc IRX load/start; SIO2/PADMAN reach `CONNECTED`, Circle registers |
| Display / GS / VU1 3D rendering | 15% | 85% | Opening FMV + 3D scene render; VU1 microcode runs (XGKICK 730k+ per run) |
| Boot path to the 3D scene | 10% | 95% | FMV → title → menu → story dialogue → `FUN_001b5ef0` → 3D scene, verified |
| Clean env-free boot | 10% | 40% | Down to **3 forced flags** (from 10+); SIF stand-in still needed |
| Gameplay / scene logic past the intro | 12% | 25% | 3D scene renders, sits in handler `0x166360`; scripted walk-through not yet proven |
| Disc / file I/O | 5% | 20% | Boot files + IRX served; general IOMAN/CDVD I/O partial |
| Audio / SPU2 | 4% | 60% | Voices + ADMA work; IOP buffer-ready completion still a workaround |
| Modern PC features (16:9, upscaling, filters) | 3% | 20% | Plan merged; presentation patch (window/filter/16:9) in review |
| Diagnostics + savestate | 2% | 100% | Cross-process checkpoint verified bit-identical; broad env-gated traces |

**What remains to reach 100%:** the 3D scene must advance past handler `0x166360`
with real input; the last 3 forced flags and the SIF stand-in must be replaced by
real producers (clean boot); disc I/O and the audio completion path need the real
implementations; gameplay must be walked end-to-end; then the modern presentation
features land on top.

## Status

> [!NOTE]
> This is an **unofficial fan project** in active bring-up. You need your own copy
> of the game; no game files or game code are included here, and none ever will be.

**Working today:** the recompiled executable boots through EE initialisation, SIF
RPC, the opening FMV, title screen, menu, story dialogue and the `FUN_001b5ef0`
subsystem, and reaches the 3D scene where VU1 executes the game's microcode and
submits Path1 GIF packets to the software GS rasteriser (last verified run:
1,506,600 VSync ticks, `p1 = 730,867` packets, zero missing-target events).
A 220 s minimal-recipe run captures the rendered 3D battle scene (ticks
288,360-314,520) and the in-game area map (tick 379,680); see
`tools/notes/3d_visual_proof.md`.

![3D battle scene: Edward and Alphonse in a cobblestone street facing an enemy, HUD 100/100 and 120/120](docs/media/milestone_3d_battle_tick314520.png)

**Not finished yet:** booting and reaching the 3D scene still requires a set of
scripted/forced runtime flags (`PS2X_FORCE_*`, SIF stand-in, scripted pad input),
general disc I/O is partial, audio uses a workaround for the IOP buffer-ready
notification, and gameplay beyond the intro scenes is still being verified. The
3D scene currently settles in scene handler `0x166360`; what advances it is the
open question.

## Progress

| Stage | State |
| --- | --- |
| Ghidra R5900 export | 6,569 functions / 36,911 labels, 89.8% of image decoded |
| Recompilation and build (43,481 TUs) | clean regenerate → build → run reproducible |
| EE CRT init, heap, SIF init | runs to SIF; handshake answered through the guest's own callbacks |
| SIF RPC (`BIND`/`CALL`/`END`/`RDATA`) | EE packets routed to `ps2xIOP`; CDVD/LOADFILE/IOP-heap routes; real IRX servers answer |
| IOP modules (SIO2MAN, PADMAN, MCMAN, MCSERV, LIBSD, MOD*, MUSDVD) | all nine disc IRX load, start and register RPC servers; SIO2 pad handshake reaches connected state |
| VBlank + threading | VBlank IRQ fires, 10 live guest threads, stable over long runs |
| Display / GS | GsPutIMR, GsSetCrt, GIF DMA (Path1/Path2) active; opening FMV and 3D scene render through the software GS rasteriser |
| Title / menu / dialogue | title → menu → story dialogue → `FUN_001b5ef0` subsystem reached with scripted input |
| VU1 3D rendering | game microcode runs; Path1 XGKICK packets flow (730k+ per run); XGKICK overflow / VIF1 desync / JR-JALR hazards fixed |
| Savestate | in-process and cross-process checkpoints (`PS2XSAVE`/`LOAD`) verified bit-identical at tick + delta |
| Disc / file I/O | CDVD HLE serves boot files and disc IRX; general file I/O partial |
| Audio | SPU2 voices and ADMA work; IOP buffer-ready completion is a workaround |
| Modern PC features | planned: window size, fullscreen, bilinear present filter, 16:9 present rect (`docs/` notes) |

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
   upstream (EE thread/scheduler fixes, SIF/DMA/INTC stand-ins, SIO2/PADMAN,
   VIF1/VU1 correctness, savestate, diagnostics). Upstream `ps2recomp/` stays
   untouched; patches are applied to a clone.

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

It auto-detects the runner exe, `game\SLPM_660.73`, `pad_script_extended3.txt` and an
optional disc image, launches from a Play landing page with a big **Play** button
(minimal 3D recipe environment, streaming output into `launcher\logs\run_*.out/.err`),
and splits options into **Display / Input / Saves / Advanced / About** tabs with a live
environment preview, status tiles, and a persistent **YOUR BUILD** strip. See
[launcher/README.md](launcher/README.md) for the full env-var mapping and
`docs/media/launcher.png` for a screenshot.

## Runtime notes

**Minimal working 3D verification recipe** (A/B-tested; only three flags are still
forced — see `PROJECT_STATE.md` §4):

```powershell
$env:PS2X_IRQ_THREAD_STACK=1; $env:PS2X_SIF_IOP_STANDIN=1; $env:PS2X_UNCAPPED_FPS=1
$env:PS2X_PAD_SCRIPT_FILE="<repo>\pad_script_extended3.txt"
$env:PS2X_FORCE_MENU_CONFIRM=1; $env:PS2X_FORCE_154E10_BIT8=1
$env:PS2X_DISABLE_CONFIRM_PATH_FIX=1
# optional: $env:PS2X_SCENE_WATCH=1
```

Seven formerly-required flags (`SIF_BOOT_READY`, `FIX_JOBQUEUE_BUSYFLAG`,
`FORCE_161090_10_EMPTY`, `FORCE_161090_7000_EMPTY`, `FORCE_NODE90_BIT20_REAL`,
`FORCE_15FC90_ZERO`, `FORCE_2342D0_NONZERO`) are no longer needed — the combined
minimal run reaches tick 351,600, 45 scene transitions, `p1 = 134,983`, zero
missing-target.

**Savestate** (cross-process checkpoints, verified bit-identical at tick + delta):

```powershell
# save at EE VSync tick 200000 and exit
$env:PS2X_SAVE_STATE_AT_TICK=200000; $env:PS2X_SAVE_STATE_PATH="<file>" ; $env:PS2X_SAVE_STATE_EXIT=1
# resume in a fresh process
$env:PS2X_LOAD_STATE="<file>"
```

**Quick savestate, quick load and HUD**:

- **Quick savestate slots**: `F5` captures a savestate at the next VBlank safe
  point and writes it to `<exe dir>/savestate_slot1.bin` (override with
  `PS2X_QUICKSAVE_PATH`); `F9` restores that slot mid-run using the same
  capture/restore flow as `PS2X_LOAD_STATE` and resumes without exiting. Both log
  `[quick] saved <path>` / `[quick] loaded <path>` and show a 1 s on-screen toast.
- **Overlay HUD**: `F2` toggles a semi-transparent top-left strip showing
  `FMA3 Recomp | FPS <n> | 640x448 | <window WxH>` plus the last quick-save/load
  state; `PS2X_HUD=1` enables it at startup (off by default). It is drawn over the
  presented frame and beneath the debug UI (`F1`), so normal rendering and the
  debug panel are unchanged.
- Quick save/load only adds an on-demand next-VBlank stop to `EeScheduler`; the
  existing `PS2X_SAVE_STATE_AT_TICK`, `PS2X_SAVESTATE_SELFTEST_TICK`,
  `PS2X_SAVESTATE_DIGEST_TICK` and `PS2X_LOAD_STATE` env paths are unchanged.

**Diagnostics** (all env-gated, zero cost when off): `PS2X_SCENE_WATCH`,
`PS2X_VU1_TRACE`, `PS2X_VIF1_TRACE`, `PS2X_BRANCH_WATCH=<addr,...>`,
`PS2X_MEM_WATCH=<addr[:w],...>`, `PS2X_SEMA_TRACE`, `PS2X_THREAD_TRACE`,
`PS2X_IOP_THREAD_DUMP`, `PS2X_CDVD_TRACE`, `PS2X_SIF_RPC_TRACE`, `PS2X_SPU2_TRACE`.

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

## Repository layout

| Path | Contents |
| --- | --- |
| `tools/` | extraction, ELF, Ghidra, build, run and analysis scripts |
| `tools/ghidra_scripts/` | headless exporter variant, `DecompileAt`, `FindCallers`, `ProbeProgram` |
| `tools/patches/` | every runtime deviation from upstream (`0001` diagnostics/runtime, `0002`–`0008` recompiler/GIF fixes) |
| `tools/notes/` | short analyses (VU1/XGKICK, synthetic-entry promotion, lifecycle audit) |
| `docs/` | building guide, code conventions, modern-PC plan, media, archived bring-up log (`docs/archive/project_log.md`) |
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
