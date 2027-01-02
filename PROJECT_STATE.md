# PROJECT_STATE — Fullmetal Alchemist 3 (SLPM-66073) static recomp

Current state of the bring-up. **Overall: 72% of a complete, playable recomp**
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
- EE boot, heap, SIF init and RPC (`BIND/CALL/END/RDATA`) routed to `ps2xIOP`.
- All nine disc IRX load and run: SIO2MAN, PADMAN, MCMAN, MCSERV, LIBSD,
  MODMIDI, MODHSYN, MODMSIN, MUSDVD; pads complete the DualShock 2 detect/config
  handshake and report input.
- VBlank IRQ, 10 guest threads, GIF Path1/Path2 traffic.
- Boot path: opening FMV (rendered) → title → menu → story dialogue →
  `FUN_001b5ef0` subsystem → 3D scene with real VU1 microcode.
- Last long run (`run_vufix_long`, 600 s uncapped, 3D recipe): tick 1,506,600,
  `p1 = 730,867`, `p2 = 90,116`, 10 threads, **0** `fffffffb`, **0** missing-target.
- Savestate: in-process checkpoint and cross-process `PS2XSNP1` file save/load
  verified bit-identical at tick + delta (blob ~57.4 MB, capture ~17 ms, restore
  ~11 ms).
- IOP→EE RPC callbacks: `sceSifBindRpc`/`sceSifCallRpc` in ps2xIOP now map the
  client SID and forward payloads to `PS2Runtime::submitIopRpcToEe`, which walks
  the guest EE RPC registry, copies into the server buffer and queues the real
  handler (`FUN_00152190`). With `PS2X_DISABLE_AUDIO_READY_FIX=1`,
  `PS2X_DISABLE_RESLIST_READY_FIX=1` and no `PS2X_FIX_JOBQUEUE_BUSYFLAG`, a
  200 s minimal-recipe run reached tick 263,400, 42 scene transitions, handler
  `0x166360` at tick 196,848, `p1=31,596`, 0 missing-target; the bridge-disabled
  control never sets buffer-ready bit 2 (`activeStatus` stays 0).

**Active frontier:**
- The 3D scene renders continuously but the scene handler stays at `0x166360`
  since tick ~186k (last of 42 transitions in the 600 s run). Whether it is an
  input-gated field scene or a new gate is under analysis.
- A/B testing the minimal env flag set (which `FORCE_*` flags can be dropped now
  that the real producers/fixes exist).

**Known gaps:**
- Boot to 3D still needs scripted/forced env flags (see §4); clean run without
  them is the goal.
- General disc/file I/O beyond boot files is partial (IOMAN/CDVD).
- Audio: SPU2 voices/ADMA work; IOP MUSDVD→EE SID 0x1011 RPC callbacks now
  invoke the guest handler `FUN_00152190` and the stream pump sets buffer-ready
  naturally; the old timer force is opt-in (`PS2X_ENABLE_AUDIO_READY_FIX`).
- Modern PC features (window/fullscreen/filter/16:9) are planned, not built;
  internal-resolution scaling is high-risk (software rasteriser writes guest
  VRAM at fixed stride).

## 3. Runtime fixes carried in `tools/patches/`

| Patch | Purpose |
| --- | --- |
| `0001-runtime-diagnostics.patch` | Main runtime deviation (raw UTF-8, apply to `ps2recomp` at `d21b8ac`): EE thread/scheduler and SIF/IOP stand-in, SIO2/PADMAN, VU1 XGKICK buffer + in-flight carry, VU1 JR/JALR branch hazard, VIF1 UNPACK carry and parser desync fix, VIF1 register readback/ROW/COL, STMOD/format fixes, savestate (`ps2_savestate.*`, `state_io.h`), env-gated diagnostics |
| `0002-ee-thread-priority0.patch` | EE thread priority-0 fix |
| `0003-zerofill-watch-probe.patch` | Zero-fill watch probe |
| `0004`–`0007` | Recompiler ELF/emitter fixes (return reachability, pointer flow, COP branches, JALR with `rd=0`) |
| `0008-gif-arbiter-order.patch` | GIF arbiter per-path FIFO ordering |

Apply order: `cd ps2recomp && git checkout -- . && git apply ../tools/patches/0001-runtime-diagnostics.patch`
(plus `0002`–`0008` as needed). `0001` is generated with raw redirection
(`cmd /c "git diff > ..."`), never PowerShell `>` (UTF-16 breaks `git apply`).

## 4. Env flag catalogue (current)

**Structural:** `PS2X_IRQ_THREAD_STACK=1`, `PS2X_SIF_IOP_STANDIN=1` (also satisfies
the old `PS2X_SIF_BOOT_READY`).

**Minimal working recipe (A/B-tested):** `PS2X_IRQ_THREAD_STACK=1`,
`PS2X_SIF_IOP_STANDIN=1`, `PS2X_UNCAPPED_FPS=1`,
`PS2X_PAD_SCRIPT_FILE=<repo>\pad_script_extended3.txt`,
`PS2X_FORCE_MENU_CONFIRM=1`, `PS2X_FORCE_154E10_BIT8=1`,
`PS2X_DISABLE_CONFIRM_PATH_FIX=1`. Combined run without every other flag: tick
351,600, 45 scene transitions, `p1=134,983`, zero missing-target.

**Still required (each fails alone):** `PS2X_FORCE_154E10_BIT8` (title gate
`0x22e6b0`), `PS2X_FORCE_MENU_CONFIRM` (menu idle `0x22e000`),
`PS2X_DISABLE_CONFIRM_PATH_FIX` (legacy default-on confirm-path fix diverts
`0x22a5b0 → 0x22a590`; deleting the hack removes the flag).

**Now droppable (A/B-tested on the current tree):** `PS2X_SIF_BOOT_READY`
(redundant with the stand-in), `PS2X_FIX_JOBQUEUE_BUSYFLAG`,
`PS2X_FORCE_161090_10_EMPTY`, `PS2X_FORCE_NODE90_BIT20_REAL`,
`PS2X_FORCE_161090_7000_EMPTY`, `PS2X_FORCE_15FC90_ZERO`,
`PS2X_FORCE_2342D0_NONZERO`.

**Obsolete:** `PS2X_FIX_MISSING_ENTRY_296860`, `_294ed0`, `_1B5C90` (real TUs
generated via `entry_points`).

**Never enable:** `PS2X_FORCE_NODE90_BIT08_REAL` (diverts the scene into a dead
end at tick ~136k).

**Retired / diagnostic:** `PS2X_ENABLE_AUDIO_READY_FIX=1` opts back into the legacy
audio-ready timer force (default-off now that the real IOP→EE RPC path sets bit 2);
`PS2X_DISABLE_IOP_RPC_BRIDGE=1` disables the new IOP→EE RPC forwarding for A/B
controls; `PS2X_IOP_RPC_TRACE=1` logs `[iop:rpc->ee]`. `PS2X_DISABLE_AUDIO_READY_FIX`
is obsolete (the force is already off by default).

**Diagnostic / input:** `PS2X_UNCAPPED_FPS`, `PS2X_PAD_SCRIPT_FILE=<path>`,
`PS2X_SCENE_WATCH`, `PS2X_VU1_TRACE`, `PS2X_VIF1_TRACE`,
`PS2X_BRANCH_WATCH=<addr,...>`, `PS2X_MEM_WATCH=<addr[:w],...>`,
`PS2X_SEMA_TRACE`, `PS2X_THREAD_TRACE`, `PS2X_IOP_THREAD_DUMP`,
`PS2X_CDVD_TRACE`, `PS2X_SIF_RPC_TRACE`, `PS2X_SPU2_TRACE`.

**Savestate:** `PS2X_SAVE_STATE_AT_TICK=<n>`, `PS2X_SAVE_STATE_PATH=<file>`,
`PS2X_SAVE_STATE_EXIT=<0|1>`, `PS2X_LOAD_STATE=<file>`,
`PS2X_SAVESTATE_DIGEST_TICK=<n>`.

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
- Missing-function class: jump-table targets are enumerated by
  `tools/jump_table_targets.py` and promoted to real TUs by adding them to
  `entry_points` in `config/fma3.toml` and re-running `ps2_recomp.exe`.

## 6. Working rules

- `ps2recomp/` stays a pristine upstream clone; every deviation lives in
  `tools/patches/` and is regenerated raw UTF-8.
- Do not bulk-list/grep `recomp_out*/`, `build/`, `ghidra_proj/`.
- Never guess an address, flag or crash cause without a source (ELF, Ghidra
  decompile, CSV/TOML, build or run log).
- Verification is uncapped runs with explicit numbers (tick, `p1`/`p2`,
  missing-target, sentinels); update this file and README after each verified fix.
