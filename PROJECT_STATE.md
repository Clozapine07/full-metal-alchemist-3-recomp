# PROJECT_STATE — Fullmetal Alchemist 3 (SLPM-66073) static recomp

Current state of the bring-up. **Overall: 86% of a complete, playable recomp**
(weighted workstreams in README; verified by a 1,506,600-tick run, 730,867 VU1
GIF packets, zero missing-target). The full chronological engineering log (rounds
1–30, every measurement and command) is archived at
[`docs/archive/project_log.md`](docs/archive/project_log.md).

---

## 1. Target

| Fact | Value |
| --- | --- |
| Disc image | `Hagane no Renkinjutsushi 3 - Kami o Tsugu Shoujo (Japan).iso` |
| Boot file | `cdrom0:\SLPM_660.73;1`, ELF size 2,274,992 bytes |
| ELF SHA-256 | `33BD56710AC399DB7FF77B2F51596DB45015F35B47D4FCB68EF4456D25B3AC50` |
| Type | ELF32 LE, `ET_EXEC`, MIPS (R5900), entry `0x00100008`, stripped |
| Load segment | `vaddr=0x00100000 off=0x80 filesz=0x22B480 memsz=0x26F000` |
| Recompiled TUs | 43,481 (+6 jump-table entries; 32 `entry_points` in `config/fma3.toml`) |
| Dispatch table | `0x100008 .. 0x30DBEC`, 538,361 slots |

## 2. Where it stands

**Verified working (latest builds):**
- EE boot, heap, SIF init and RPC (`BIND/CALL/END/RDATA`) routed to `ps2xIOP`;
  real SIF/GS-IRQ paths carry boot (no SIF stand-in, no IRQ-stack flag).
- All nine disc IRX load and run: SIO2MAN, PADMAN, MCMAN, MCSERV, LIBSD,
  MODMIDI, MODHSYN, MODMSIN, MUSDVD; **0 missing**.
- Real pad delivery: PADMAN → SIO2 → guest input (`0x488c40` → `0x36c640`),
  channel model default-off, guest-tick pad scripts drive title/menu gates
  (`0x22e6b0 → 0x22e670`). At the title menu `0x22e290`, UP/DOWN (`0x10`/`0x40`
  via edge+repeat register `0x36c698`) move selection, Circle confirms, Cross
  exits the save dialog; index 1 default is the card/load dialog, index 0 is
  direct NEW GAME.
- MCSERV HLE: `GetEntSpace` returns 1024 and `GetDir` returns the real
  empty-card directory (no entries for `BISLPM-66073sv01..20`). The clean
  recipe (`pad_script_newgame.txt`, no `PS2X_FORCE_*` flags) reaches
  `0x22e290 → 0x22e220 → 0x22e1d0 → 0x22e0f0 → 0x166e50 → 0x166850 → 0x166360`
  at host tick 331686 (~205 s), 0 missing-target, 10 active threads, 0 crashes.
- Boot path: opening FMV (rendered) → title → menu → story dialogue →
  `FUN_001b5ef0` subsystem → 3D scene with real VU1 microcode.
- Last long run (`run_vufix_long`, 600 s uncapped, 3D recipe): tick 1,506,600,
  `p1 = 730,867`, `p2 = 90,116`, 10 threads, **0** `fffffffb`, **0** missing-target.
- Scene-exit teardown chain verified via pnach experiments:
  `0x166360 → 0x166be0 → 0x166b60 → 0x166ad0`.
- Audio: real-time wall-clock SPU2 pump at 48 kHz, 0 underruns; the IOP→EE RPC
  bridge replaces the audio-ready hack.
- Display: render scale 2–4 (`PS2X_RENDER_SCALE`, PR #43), true 16:9 projection
  (`PS2X_ASPECT_WIDE=1`), present upscaler (`PS2X_UPSCALER`), window/filter/aspect
  options (PR #29).
- English translation (PR #45): AGT text/font/asset overlay renders the English
  title logo, translated title menu and loading captions; save-title and
  left-stick pad hooks registered. See [`docs/english-translation.md`](docs/english-translation.md).
- Savestate: cross-process `PS2XSNP1` file save/load (blob v2) verified
  bit-identical at tick + delta; quicksave F5 / quick-load F9; HUD F2.
- Modding: pnach patch files (`PS2X_PATCH_FILE`), whole-disc overlay packs
  (`PS2X_MODS` / `PS2X_MOD_DIR`), input remap (`PS2X_INPUT_MAP`).

**Active frontier:**
- MCSERV save-card write semantics beyond the real empty-card
  `GetEntSpace`/`GetDir` (empty directory, space 1024); the NEW GAME confirm
  chain (`0x22e000`) now runs clean without any `FORCE_*` flags.
- Story dialogue progression: scripted run reaches title/menu and the loading
  transition (`0x166e50` → `0x166xxx`), but the visible frame stays on
  `Now Loading`; post-caption load stall is the open blocker.
- Walking the 3D scene through real pad input along the verified teardown chain.

**Known gaps:**
- The two `PS2X_FORCE_*` flags (`FORCE_MENU_CONFIRM`, `FORCE_154E10_BIT8`) are
  retired legacy no longer needed by the clean recipe (see §4).
- General disc/file I/O beyond boot files, IRX and overlay packs is partial
  (IOMAN/CDVD).
- FMV subtitles are not implemented (runtime movie-name hook + `subs` frame
  table/font + GS overlay).
- Story dialogue box, end-to-end save-browser text and the left-stick hook are
  not yet exercised on-screen.
- Several modern features (true 16:9, upscaler, quicksave/HUD, pnach, mod packs,
  savestate v2, audio pump) are on the shared integration branch, pending merge
  into `main`.

## 3. Runtime fixes carried in `tools/patches/`

| Patch | Purpose |
| --- | --- |
| `0001-runtime-diagnostics.patch` | Main runtime deviation (raw UTF-8, apply to `ps2recomp` at `d21b8ac`): EE thread/scheduler fixes, real SIF/DMA/INTC paths, SIO2/PADMAN, VU1 XGKICK buffer + in-flight carry, VU1 JR/JALR branch hazard, VIF1 UNPACK carry and parser desync fix, VIF1 register readback/ROW/COL, STMOD/format fixes, audio wall-clock SPU2 pump, savestate (`ps2_savestate.*`, `state_io.h`, blob v2), text patch (`ps2_text_patch.*`), presentation/upscaler/true 16:9, quicksave/HUD, mod overlay, pnach, env-gated diagnostics |
| `0002-ee-thread-priority0.patch` | EE thread priority-0 fix |
| `0003-zerofill-watch-probe.patch` | Zero-fill watch probe |
| `0004`–`0007` | Recompiler ELF/emitter fixes (return reachability, pointer flow, COP branches, JALR with `rd=0`) |
| `0008-gif-arbiter-order.patch` | GIF arbiter per-path FIFO ordering |
| `0009-render-scale.patch` | Software GS shadow supersampling (`PS2X_RENDER_SCALE=2..4`, PR #43) |

Apply order: `cd ps2recomp && git checkout -- . && git apply ../tools/patches/0001-runtime-diagnostics.patch`
(plus `0002`–`0009` as needed). `0001` is generated with raw redirection
(`cmd /c "git diff > ..."`), never PowerShell `>` (UTF-16 breaks `git apply`).

## 4. Env flag catalogue (current)

**Minimal clean recipe:** `PS2X_UNCAPPED_FPS=1`,
`PS2X_PAD_SCRIPT_FILE=<repo>\tools\pad_scripts\pad_script_newgame.txt` (title
menu NEW GAME) or `pad_script_extended4.txt` (title/menu exploration).
Optional: `PS2X_SCENE_WATCH=1`, `PS2X_LOAD_STATE=<file>`,
`PS2X_PATCH_FILE=<file.pnach>` (auto-loads `game\patches.pnach` when empty and
present). No forced boot/menu flags and no SIF stand-in.
Pad scripts: `make_pad_script.py --mode newgame` regenerates
`pad_script_newgame.txt` (guesttick_left prefix through tick 890, UP held
950–957, Circle at 1015/1060/1100/1150/1200/1300/1400); default `extended4`
mode regenerates `pad_script_extended4.txt`.

**Retired as real-path no-ops:** `PS2X_DISABLE_CONFIRM_PATH_FIX`,
`PS2X_SIF_IOP_STANDIN`, `PS2X_IRQ_THREAD_STACK`, `PS2X_SIF_BOOT_READY`.
**Retired legacy (no longer needed, do not add to new recipes):**
`PS2X_FORCE_MENU_CONFIRM`, `PS2X_FORCE_154E10_BIT8` — real pad input and
MCSERV empty-card `GetDir`/`GetEntSpace` replaced them.

**Obsolete:** `PS2X_FIX_JOBQUEUE_BUSYFLAG`, `PS2X_FORCE_161090_10_EMPTY`,
`PS2X_FORCE_NODE90_BIT20_REAL`, `PS2X_FORCE_161090_7000_EMPTY`,
`PS2X_FORCE_15FC90_ZERO`, `PS2X_FORCE_2342D0_NONZERO`,
`PS2X_FIX_MISSING_ENTRY_296860/_294ed0/_1B5C90`.

**Never enable:** `PS2X_FORCE_NODE90_BIT08_REAL` (diverts the scene into a dead
end at tick ~136k).

**Display / presentation:** `PS2X_WINDOW`, `PS2X_FULLSCREEN`,
`PS2X_FILTER`, `PS2X_TEX_FILTER`, `PS2X_ASPECT`, `PS2X_ASPECT_WIDE`,
`PS2X_RENDER_SCALE`, `PS2X_UPSCALER`, `PS2X_HUD` (F2 toggle).

**Content / mods:** `PS2X_TEXT_PATCH`, `PS2X_TEXT_TRACE`, `PS2X_MODS`,
`PS2X_MOD_DIR`, `PS2X_MOD_TRACE`, `PS2X_PATCH_FILE`, `PS2X_PATCH_VERIFY`,
`PS2X_INPUT_MAP`, `PS2X_INPUT_MAP_TRACE` (see
[`docs/english-translation.md`](docs/english-translation.md)).

**Diagnostic / input:** `PS2X_UNCAPPED_FPS`, `PS2X_PAD_SCRIPT_FILE=<path>`,
`PS2X_SCENE_WATCH`, `PS2X_VU1_TRACE`, `PS2X_VIF1_TRACE`,
`PS2X_BRANCH_WATCH=<addr,...>`, `PS2X_MEM_WATCH=<addr[:w],...>`,
`PS2X_SEMA_TRACE`, `PS2X_THREAD_TRACE`, `PS2X_IOP_THREAD_DUMP`,
`PS2X_CDVD_TRACE`, `PS2X_SIF_RPC_TRACE`, `PS2X_SPU2_TRACE`,
`PS2X_IOP_RPC_TRACE`.

**Savestate / quicksave:** `PS2X_SAVE_STATE_AT_TICK=<n>`,
`PS2X_SAVE_STATE_PATH=<file>`, `PS2X_SAVE_STATE_EXIT=<0|1>`,
`PS2X_LOAD_STATE=<file>`, `PS2X_SAVESTATE_DIGEST_TICK=<n>`,
`PS2X_QUICKSAVE_PATH=<file>` (F5 save / F9 load).

## 5. Key facts for the next pass

- **VU1 3D wall (fixed):** the `0xFFFFFFFB` sentinel was an XGKICK packet
  overflow, not a VU instruction. Real causes: 64 KiB packet buffer (now
  grow-on-demand up to 8 MiB, in-flight kick survives MSCAL), VIF1 parser desync
  on split PATH2 GIF IMAGE packets (`DIRECTHL` + TTE), and a VU `JR`/`JALR`
  hazard (`JR`/`JALR` wrongly used the conditional-branch VI delay backup →
  jumped into the copy loop at VU pc `0x600`). Fixed in `ps2_vu1_lower.cpp` and
  `ps2_vif1_interpreter.cpp`.
- Scene handler family: `0x166xxx` (dialogue / scene), 3D renderer packs at VU1
  microcode file offset `0x208880` (template qaddr 656 = `0x1000000000008001`),
  ping-pong slots `0x680`/`0xf90`, pointer state qaddr 996.
- Scene-exit teardown chain (verified via pnach experiments):
  `0x166360 → 0x166be0 → 0x166b60 → 0x166ad0`.
- Missing-function class: jump-table targets are enumerated by
  `tools/jump_table_targets.py` and promoted to real TUs by adding them to
  `entry_points` in `config/fma3.toml` and re-running `ps2_recomp.exe`.
- Translation: `text_patch.bin` keys are `(FNV-1a64 of the whole .txt string
  table, string index)`; asset overlay `CFC.DIG` auto-enabled via `PS2X_MOD_DIR`.

## 6. Working rules

- `ps2recomp/` stays a pristine upstream clone; every deviation lives in
  `tools/patches/` and is regenerated raw UTF-8.
- Do not bulk-list/grep `recomp_out*/`, `build/`, `ghidra_proj/`.
- Never guess an address, flag or crash cause without a source (ELF, Ghidra
  decompile, CSV/TOML, build or run log).
- Verification is uncapped runs with explicit numbers (tick, `p1`/`p2`,
  missing-target, sentinels); update this file and README after each verified fix.
