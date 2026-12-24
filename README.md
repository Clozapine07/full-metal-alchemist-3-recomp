# Fullmetal Alchemist 3: Kami o Tsugu Shoujo — static recompilation

[![License](https://img.shields.io/badge/license-GPL--3.0-f2c94c)](LICENSE)
[![Status](https://img.shields.io/badge/status-bring--up-b33a3a)](#status)
[![Target](https://img.shields.io/badge/target-SLPM--66073-2ea44f)](#the-target)

A native Windows static recompilation of **Fullmetal Alchemist 3: Kami o Tsugu
Shoujo** (*Hagane no Renkinjutsushi 3*, PS2, Japan, `SLPM-66073`). The game code is
statically recompiled from your own disc and runs on a PS2 compatibility runtime,
so there is no emulator involved.

The project is in **bring-up**: the recompiled executable builds and now boots
through EE initialisation, SIF RPC, IOP module startup and sustained frame pacing.
Controller detection and initial disc reads are working, but the title screen has
not been reached.
The state, evidence and current blocker are kept in [PROJECT_STATE.md](PROJECT_STATE.md)
and summarised under [Status](#status).

This is an unofficial fan project. You need your own copy of the game; no game
files or game code are included here, and none ever will be.

## The target

Measured from the retail ELF, not assumed:

| Field | Value |
| --- | --- |
| Serial | `SLPM-66073` (Japan, NTSC) |
| ELF SHA-256 | `33BD56710AC399DB7FF77B2F51596DB45015F35B47D4FCB68EF4456D25B3AC50` |
| Type | `ELF32` little-endian, `ET_EXEC`, `e_flags = 0x20924000` |
| Entry | `0x00100008` |
| Load segment | one `PT_LOAD` at `0x00100000`, `filesz 0x22B480`, `memsz 0x26F000` |
| Symbols | none — `.symtab` and `.strtab` are zero-length, the ELF is fully stripped |

No symbols exist to lean on, which is why the R5900 Ghidra workflow below is the
load-bearing part of this repository. A region/patch difference moves every
address: retail and any fan-patched ELF are separate targets.

## Progress

**Latest team estimate: approximately 42% of boot-to-title bring-up**, up from the
previous main-branch README estimate of 40% (+2 percentage points). Updated December 23, 2026.
The new graphics evidence narrows the blocker but does not yet establish a higher
boot milestone, so this estimate is retained.
This is a qualitative engineering estimate from the current working PROJECT_STATE
milestones, not a measured percentage of the full game, an ETA, or a guarantee that
the remaining work is linear. The percentages below retain that milestone scale
rather than average the rows.

| Stage | Progress | State |
| --- | ---: | --- |
| Toolchain, ELF identification, Ghidra R5900 export | 100% | 6,569 functions / 36,911 labels; 89.8% decode coverage |
| Recompilation and host build (43,481 TUs) | 100% | Generated output builds and links |
| EE CRT init, heap, entry, SIF init | 100% | Basic boot and SIF initialization verified |
| SIF RPC bind/call round-trip | 95% | EE packets routed to IOP servers; module, heap and CDVD routes exercised |
| IOP module loading | 85% | All nine disc IRX modules load/start; RPC registrations verified |
| VBlank IRQ and multi-thread scheduling | 95% | Nine live threads; repeated interrupt delivery and main-thread wake-ups verified |
| PADMAN detect/config milestone | 100% | DualShock 2 handshake completes; forced button reaches pad buffer (not full controller QA) |
| Display / GS initialization | 65% | Display setup and initial frame uploads verified; no visible title screen |
| Disc / file I/O and audio bring-up (combined) | 10% | CDVD read/search working for initial data; audio diagnostics show a boot burst, then no sustained playback |
| Title screen / menu | 0% | Not reached |
| Gameplay / completion / compatibility QA | 0% | Not reached or tested |

### How much closer are we?

The project has moved past several earlier boot walls: the EE scheduler continues
to wake the main thread, PADMAN completes detection, the IOP modules start, and
initial file reads occur. The team has ruled out the original hard semaphore
deadlock hypothesis; frame pacing continues in timed traces.

The remaining frontier is the transition from initialization and data preload to
a visible scene. The latest [team diagnostic run](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/issues/1#issuecomment-8016996617)
narrows the graphics blocker: over a 20-second window, uncapped counters reported
**0 Path1 submissions, 3 Path2 submissions, 0 Path3 submissions and 5 VIF events**.
The earlier suspected stream shutdown was reinterpreted as ordinary double-buffer
bookkeeping. The constant packet-buffer base was not evidence of a stalled list.
The working hypothesis is now why the VU1 render path does not kick a packet,
rather than a confirmed stream shutdown. The root cause remains unverified.

The last printed upload index of 127 is not a rendering-stall metric (the log is
capped). A branch watch records an attempted transfer, not necessarily execution;
scheduler-direct entries can bypass it. These distinctions matter when ruling
out a path.

### Reported intro milestone (pending reproduction)

The project owner reports a visibly rendered intro of approximately 5.5 seconds,
followed by a stall before the next scene/title transition. This is encouraging
and may represent a substantial milestone beyond initialization. It has not yet
been reconciled with the latest logged graphics-path counters or independently
reproduced from a matching build. A display-list address and upload count alone
are not proof of visible rendering. Confirm with a direct visual observation or
frame capture and matching run metadata; then update the boot-stage estimate.
The title screen remains unreached.

### Compiler and runtime correctness (pending integration)

| Proposed change | Verification | Integration status |
| --- | --- | --- |
| GIF arbiter ordering ([#7](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/pull/7)) | 5/5 standalone tests passed | Proposed |
| GP-relative and control-flow fixtures ([#10](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/pull/10)) | 7 GP emitted-code checks; 8 control-flow checks passed | Proposed |
| Discarded-link JALR dispatch ([#11](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/pull/11)) | 8/9 before, 9/9 after | Proposed |
| ELF return reachability ([#12](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/pull/12)) | 3/5 before, 5/5 after | Proposed |
| ELF pointer-flow inference ([#13](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/pull/13)) | 6/9 before, 9/9 after | Proposed |
| FPU/VU branch classification ([#14](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/pull/14)) | 3/9 before, 9/9 after | Proposed |

The isolated combined compiler rebuild with #11–#13 passed 23/23 regression
checks; #14 passed nine additional checks separately. These are real
compiler-correctness results, not game boot results. Do not add their test
percentages to the boot estimate.

Next verification gates: identify why VU1/Path1 submission is missing, establish
a visible frame and scene transition, reach the title/menu, then validate
controls, sound, loading, gameplay and compatibility. Follow [issue #1](https://github.com/Clozapine07/full-metal-alchemist-3-recomp/issues/1)
for ongoing coordination and evidence.


## What you get

- **A working export pipeline**: headless Ghidra import, analysis and function
  export, driven by the R5900 processor definition rather than stock MIPS.
- **A headless build of the game**: the generated C++ is compiled and linked
  against the upstream runtime without editing the upstream checkout.
- **Diagnostics that answer questions with numbers**: decode-density sweeps,
  instruction-alignment cross-checks, a minimal R5900-capable ELF reader and a
  timed run harness that captures stdout/stderr.
- **The evidence trail**: every milestone in `PROJECT_STATE.md` records the
  command, the observed output and the next falsifiable step.

## Requirements

| Component | Version used | Notes |
| --- | --- | --- |
| Windows | 11 x64 | the scripts are batch and PowerShell |
| Visual Studio | 2022 Build Tools or 2026 Community | MSVC 19.52 / toolset 14.52 |
| Windows SDK | 10.0.26100 | |
| CMake | 4.3.1 | the copy bundled with Visual Studio works |
| Ninja | 1.13 | also bundled with Visual Studio |
| JDK | 21+ | Ghidra 12.2 requires 21 |
| Ghidra | 12.2 PUBLIC | |
| Ghidra extension | `ghidra-emotionengine-reloaded` v2.1.39, build for Ghidra 12.2 | **mandatory** |
| Python | 3.12 with `pycdlib` and `capstone` | helper scripts only |

## Getting started

1. Clone the upstream recompiler next to this repository. It is not vendored here.
   ```bash
   git clone https://github.com/ran-j/ps2recomp.git ps2recomp
   ```
2. Build the host tools.
   ```bash
   cmd /c tools\build.bat
   ```
   This produces `ps2_recomp.exe`, `ps2_analyzer.exe` and the runtime library.
3. Extract the ELF from your own disc image.
   ```bash
   python tools\iso_probe.py   "path\to\your.iso"
   python tools\iso_extract.py "path\to\your.iso" game SLPM_660.73 SYSTEM.CNF
   python tools\elf_info.py    game\SLPM_660.73
   ```
4. Install `ghidra-emotionengine-reloaded` into `Ghidra/Extensions/` and check that
   its `extension.properties` reports the same version as Ghidra. A mismatch never
   raises an error — the extension simply does not load.
5. Export function boundaries.
   ```bash
   cmd /c tools\export_ghidra.bat
   ```
6. Recompile.
   ```bash
   build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml
   ```
7. Build the game executable from the generated sources.
   ```bash
   cmd /c "tools\build_game.bat game_r5900 C:\path\to\recomp_out_r5900"
   ```
8. Run it for a fixed window and capture the log.
   ```bash
   powershell -NoProfile -ExecutionPolicy Bypass -File tools\run_game.ps1 ^
     -Seconds 45 -Tag run2
   ```
   The runner defaults to `build\game_r5900` (the R5900 export). `-StockMips`
   selects the older `build\game` tree, which is kept only as a reference for the
   rejected stock-MIPS export.

## Why the R5900 extension is not optional

Stock Ghidra has no R5900 language, and the failure is quiet. Importing the ELF as
`MIPS:LE:32:default` yields plausible-looking disassembly that stops at the first
instruction it cannot classify. On this game that is the EE entry preamble, which
is MMI accumulator clears followed by `mtc1` FPU clears.

| Measure | stock `MIPS:LE:32:default` | `r5900:LE:32:default` |
| --- | --- | --- |
| exported functions | 5,334 | **6,569** |
| executable labels | 1,148 | **36,911** |
| functions with body ≤ 8 bytes | 5,159 | **195** |
| total function body bytes | 38,460 | **1,791,752** |
| words decoded of ~568,608 | 15,735 (2.8%) | **510,455 (89.8%)** |
| entry function body | `0x100008..0x10008B` | **`0x100008..0x1001C7`** |

With the stock language the recompiled game dies on its first dispatch,
`[guest-branch:missing-target] kind=DirectJump target=0x10008c`, because the entry
boundary was truncated at exactly that address. With the R5900 language the entry
body extends past it and that failure disappears.

## Status

| Milestone | State |
| --- | --- |
| Target identified (serial, SHA-256, load segment, entry) | done |
| Function boundaries via Ghidra + R5900 extension | done — 6,569 functions, 36,911 labels |
| Recompilation of generated C++ | done — 43,481 translation units, no unhandled instructions |
| Host build of the game executable | done — links against the upstream runtime |
| EE boot: CRT init, heap, SIF init | done |
| SIF RPC handshakes (INIT_CMD / RPC_BIND / RPC_CALL / RPC_END) | done through the guest's own handlers |
| IOP module loading (SIO2MAN / PADMAN / MCMAN / MCSERV / LIBSD / MUSDVD) | done — LOADFILE loads all nine disc IRX, servers register |
| VBlank IRQ + multi-thread scheduling | basic bring-up verified — 9 live threads; repeated wake-ups |
| SIO2 pad detect/config (PADMAN) | done — DualShock 2 enters config mode, PADMAN leaves `DISCONN`, Circle reaches the pad buffer |
| Display / GS init | in progress — GsPutIMR, GsSetCrt, initial 640x448 uploads; visible scene not verified |
| Disc I/O and audio | partial — initial CDVD read/search; boot audio burst; sustained playback not verified |
| Title/menu and gameplay | not reached |

**Current wall:** the basic EE scheduler, controller handshake and initial IOP
startup have been verified. A visible title screen is still absent. The team's
latest uncapped counters isolate a missing Path1/VU1 submission in the observed
run. Microprogram upload/start and VIF/VU execution are under investigation;
no exact cause or fix has been validated in the full game.

**Runtime fixes carried as local patches** (in `tools/patches/`):
- invocation stacks run on the interrupted thread's `sp` (fixes nested SIF IRQ
  clobbering `ra`);
- `EnableIntc`/`DisableIntc` return the previous enable state;
- `ReferSemaStatus` returns the semaphore id instead of 0;
- SIF packet protocol (`RPC_BIND`/`RPC_CALL`/`RPC_END`) routed between EE and
  `ps2xIOP`; LOADFILE, IOP-heap and CDVDFSV RPC routes implemented; `Deci2Call`
  send completion invokes the guest handler; ps2xIOP loads disc IRX by path and
  dispatches their registered RPC servers;
- SIO2 `CTRL` reset bits (2/3) are edge-triggered: sio2man leaves them set and
  ORs in `START`, so a level-triggered reset dropped every reply queued by the
  pad/memory-card state machines before the transfer started.

Earlier walls are recorded in [PROJECT_STATE.md](PROJECT_STATE.md) (§9).

## Repository layout

| Path | Contents |
| --- | --- |
| `tools/` | extraction, ELF, Ghidra, build and run scripts |
| `tools/ghidra_scripts/` | headless exporter variant and the decode-density probe |
| `templates/` | recompiler configuration template |
| `CMakeLists.txt` | attaches generated sources to the upstream runtime target |
| `PROJECT_STATE.md` | milestone state, evidence and active blocker |

## Local change to the upstream exporter

`ExportPS2Functions.java` asks for its output paths with `askFile()`, which cannot
be answered under `analyzeHeadless`; it returns without writing anything and the
run still looks successful. `tools/ghidra_scripts/ExportPS2FunctionsAuto.java` is
a copy with exactly two changes: the class is renamed to match the file name, and
the two `askFile()` calls read `getScriptArgs()` instead. The file carries an SPDX
header and a change notice. The upstream checkout is never modified.

## License

This repository's own code is **GPL-3.0-only** — see [LICENSE](LICENSE). The full
text is the one from [ran-j/ps2recomp](https://github.com/ran-j/ps2recomp), because
this repository ships a modified copy of one of its scripts; that file keeps
upstream attribution.

Fullmetal Alchemist and Hagane no Renkinjutsushi are trademarks of their
respective owners. This project is not affiliated with or endorsed by Square Enix,
Bones or Sony.
