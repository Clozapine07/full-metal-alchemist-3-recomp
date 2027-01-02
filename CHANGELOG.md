# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows the repository's commit scopes (`runtime:`, `recompiler:`,
`tools:`, `docs:`, `diag:`, `fix:`, `feat:`, `chore:`).

## [Unreleased]

### Added
- Project docs: `CONTRIBUTING.md`, `docs/building.md`, `docs/code-conventions.md`,
  issue forms, pull request template and this changelog.
- Minimal A/B-tested 3D verification recipe: boot to the rendered 3D scene with
  only three flags still forced (`PS2X_FORCE_MENU_CONFIRM`,
  `PS2X_FORCE_154E10_BIT8`, `PS2X_DISABLE_CONFIRM_PATH_FIX`), the seven formerly
  required flags dropped; combined run reaches tick 351,600, 45 scene transitions,
  `p1 = 134,983`, zero missing-target.
- Modern presentation env options: `PS2X_WINDOW`, `PS2X_FULLSCREEN`,
  `PS2X_FILTER`, `PS2X_ASPECT` (4:3 / 16:9), `PS2X_TEX_FILTER`, all presentation-only
  and default off.
- Visual proof of the rendered 3D battle scene and in-game area map
  (`docs/media/milestone_3d_battle_tick288360.png`,
  `milestone_3d_battle_tick314520.png`, `milestone_3d_map_tick379680.png`,
  `tools/notes/3d_visual_proof.md`), captured with the 220 s minimal recipe.
- Professional README and concise `PROJECT_STATE.md`; full chronological log archived
  at `docs/archive/project_log.md`; `AGENTS.md` working agreement for parallel
  agents.

### Changed
- Progress reporting: explicit weighted progress percentage (72% of a complete,
  playable recomp) with verified run numbers across both README and `PROJECT_STATE.md`.

## [0.1.0] - 2027-01-01

Initial bring-up. No packaged release; milestone summary of the verified work.

### Added
- **Toolchain:** Ghidra 12.2 R5900 export (`ghidra-emotionengine-reloaded`),
  `ps2_recomp.exe` generation of 43,481 translation units, CMake/Ninja game target
  attaching generated TUs to `ps2EntryRunner`.
- **EE / SIF boot:** EE CRT init, heap, SIF init handshakes answered through the
  guest's own callbacks; SIF RPC (`BIND`/`CALL`/`END`/`RDATA`) routed to `ps2xIOP`
  servers; VBlank IRQ and 10 live guest threads stable over long runs.
- **IOP and input:** IOPRP module extraction and all nine disc IRX modules load/run
  (SIO2MAN, PADMAN, MCMAN, MCSERV, LIBSD, MODMIDI, MODHSYN, MODMSIN, MUSDVD); SIO2
  edge-triggered CTRL reset and PADMAN DualShock 2 handshake reach connected state,
  Circle input registers through the real pad path.
- **Entry points / real TUs:** jump-table targets promoted to real translation units
  via `entry_points` in `config/fma3.toml` (32 entries); obsolete synthetic-entry
  runtime flags removed.
- **VU1 3D rendering:** grow-on-demand XGKICK packet buffer (64 KiB → up to 8 MiB)
  and in-flight XGKICK carried across `MSCAL`, eliminating the `0xFFFFFFFB`
  packet-overflow sentinel.
- **VIF1 fixes:** parser desync on split PATH2 GIF IMAGE (`DIRECTHL` + TTE),
  UNPACK carry handling, and VIF1 register fixes (readback, ROW/COL, STMOD/format).
- **VU branch correctness:** `JR`/`JALR` no longer use the conditional-branch VI
  delay backup (fixed jump into the copy loop at VU pc `0x600`); with the VU1/VIF1
  fixes the full 3D battle scene renders through the software GS rasteriser.
- **Boot path:** opening FMV → title → menu → story dialogue → `FUN_001b5ef0`
  subsystem → 3D scene with real VU1 microcode; long run: tick 1,506,600,
  `p1 = 730,867`, `p2 = 90,116`, zero missing-target.
- **Savestate Phase 1 + 2:** in-process checkpoint blob and cross-process
  `PS2XSNP1` file save/load (`PS2X_SAVE_STATE_AT_TICK`, `PS2X_SAVE_STATE_PATH`,
  `PS2X_SAVE_STATE_EXIT`, `PS2X_LOAD_STATE`), verified bit-identical at tick + delta
  (blob ~57.4 MB, capture ~17 ms, restore ~11 ms).
- **Diagnostics tools:** env-gated `PS2X_SCENE_WATCH`, `PS2X_VU1_TRACE`,
  `PS2X_VIF1_TRACE`, `PS2X_BRANCH_WATCH`, `PS2X_MEM_WATCH`, `PS2X_SEMA_TRACE`,
  `PS2X_THREAD_TRACE`, `PS2X_IOP_THREAD_DUMP`, `PS2X_CDVD_TRACE`,
  `PS2X_SIF_RPC_TRACE`, `PS2X_SPU2_TRACE`, pad scripting (`PS2X_PAD_SCRIPT_FILE`)
  and uncapped runs (`PS2X_UNCAPPED_FPS`); helper scripts for ELF/ISO/Ghidra/trace
  analysis under `tools/`.
- **Minimal env recipe:** down from 10+ forced flags to three forced flags plus the
  SIF stand-in and scripted pad input.
- **Repository hygiene:** `.gitignore` for game data, toolchain clones, build output
  and run artefacts; repo cleanup; `docs/media/` screenshots documenting milestones.

[Unreleased]: https://github.com/Clozapine07/full-metal-alchemist-3-recomp/commits/main
