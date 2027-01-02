# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project follows the repository's commit scopes (`runtime:`, `recompiler:`,
`tools:`, `docs:`, `diag:`, `fix:`, `feat:`, `chore:`).

## [Unreleased] — 2027-01-02

### Added
- **Launcher upgrade (PR #42):** Display / Input / Saves / Mods & Patches / Advanced
  / About tabs with live environment preview, status tiles and log tail; exposes
  upscaler, true 16:9, HUD, mods/patches, English translation and input-map
  options (`launcher/README.md`, refreshed `docs/media/launcher.png`).
- **Render scale (PR #43):** `PS2X_RENDER_SCALE=2..4` software GS shadow
  supersampling (`tools/patches/0009-render-scale.patch`,
  `tools/notes/render_scale.md`, A/B screenshots in `docs/media/`).
- **Guest-tick pad scripts (PR #44):** `tools/pad_scripts/make_pad_script.py`
  emits `pad_script_extended4.txt` with pulses in the EE vblank tick domain;
  real PADMAN→SIO2 guest input passes title/menu gates.
- **English translation (PR #45):** runtime AGT `FMAKamiData` text patch
  (`PS2X_TEXT_PATCH`) with VWF glyph draw/measure/cursor/center hooks, 18-page
  font atlas, 8bpp CSM1 button strip, 167-texture + 6-file `CFC.DIG` overlay
  pack, save-card title and left-stick pad-mask hooks; verified English title
  logo/menu and loading caption screenshots
  (`docs/english-translation.md`, `docs/media/english_translation_ui.png`,
  `english_translation_caption_full.png`).
- **CFC tooling (PR #35):** `CFC.DIG` codec/extractor, text storage survey
  (`tools/notes/text_storage_survey.md`), translation build scripts.
- **Consolidated runtime (this PR):** single runtime patch
  (`tools/patches/0001-runtime-diagnostics.patch`) carrying clean boot on
  real SIF / GS-IRQ paths (9 IRX, 0 missing), real PADMAN→SIO2 input,
  MCSERV/PFS memory-card saves, real-time 48 kHz SPU2 wall-clock pump with
  volume/mute/capture (`docs/audio.md`), CDVD handle fix, scene 0xD /
  `0x242e40` fix, FMV playback + soft subtitles
  (`docs/english-translation.md` §5, `tools/translation_build_subs.py`),
  upscaler / true 16:9 widescreen + HUD aspect / render scale, quicksave
  F5/F9 + HUD F2, pnach (`config/patches.example.pnach`), mod overlay +
  `CFC.DIG` entry-level overlay (`docs/modding.md`, `tools/cfc_pack.py`,
  `tools/cfc_dig_probe.py`), IOP→EE RPC bridge, rewind/turbo/pause
  hotkeys, postfx presets / F12 screenshots / F3 perf overlay, FOV / vsync /
  gamma (`docs/modern-pc-features.md` §5–7), and the automated verification
  harness.

### Changed
- **Clean boot:** retired `PS2X_DISABLE_CONFIRM_PATH_FIX`,
  `PS2X_SIF_IOP_STANDIN` and `PS2X_IRQ_THREAD_STACK` as real-path no-ops; real
  SIF / GS-IRQ paths carry boot with all 9 IRX loaded and 0 missing. Minimal
  recipe is now `PS2X_UNCAPPED_FPS=1` +
  `PS2X_PAD_SCRIPT_FILE=tools/pad_scripts/pad_script_extended4.txt`
  (+ optional `PS2X_SCENE_WATCH=1`, `PS2X_LOAD_STATE`, `PS2X_PATCH_FILE`).
  `PS2X_FORCE_MENU_CONFIRM` / `PS2X_FORCE_154E10_BIT8` are documented as
  deprecated legacy pending MCSERV directory semantics.
- **README / PROJECT_STATE:** progress recalculated to **86%** with updated
  per-workstream weights, feature table, screenshots, roadmap and env catalogue.
- **`docs/modern-pc-features.md`:** implementation status table updated to
  the consolidated runtime (all shared-branch features merged, §1b marked
  implemented, §5–7 added: rewind/turbo/pause, postfx/screenshot/perf
  overlay, FOV/vsync/gamma).
- **Docs:** new `docs/audio.md` (audio controls and content verification) and
  `docs/modding.md` (mod overlay packs + CFC.DIG entry overlay); FMV subtitle
  port and playback audit added to `docs/english-translation.md`.

## Earlier unreleased (prior to 2027-01-02)

### Added
- Project docs: `CONTRIBUTING.md`, `docs/building.md`, `docs/code-conventions.md`,
  issue forms, pull request template and this changelog.
- Modern presentation env options: `PS2X_WINDOW`, `PS2X_FULLSCREEN`,
  `PS2X_FILTER`, `PS2X_ASPECT` (4:3 / 16:9), `PS2X_TEX_FILTER`, all presentation-only
  and default off.
- Visual proof of the rendered 3D battle scene and in-game area map
  (`docs/media/milestone_3d_battle_tick288360.png`,
  `milestone_3d_battle_tick314520.png`, `milestone_3d_map_tick379680.png`,
  `tools/notes/3d_visual_proof.md`), captured with the 220 s recipe.
- Professional README and concise `PROJECT_STATE.md`; full chronological log archived
  at `docs/archive/project_log.md`; `AGENTS.md` working agreement for parallel
  agents.
- Input remap (`PS2X_INPUT_MAP`, PR #33) and the Longshot-style Windows launcher
  (PR #31).

### Changed
- Progress reporting: explicit weighted progress percentage with verified run
  numbers across both README and `PROJECT_STATE.md`.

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
