# Synthetic runtime entries `0x296860` / `0x294ed0` — promotion check

**Agent:** helper-entry-sweep  
**Base:** `origin/main` at `8fed70a26719d1b2763c43bd65c61a5763f848e2`  
**Scope:** read-only inspection of `ps2recomp/ps2xRuntime` and `config/fma3.csv`, static ELF disassembly, and a temp-directory `ps2_recomp.exe` run. No runtime code changed, no config file in this repo changed, `recomp_out_r5900` untouched.

## TL;DR

| Guest address | Runtime synthetic entry | CSV ownership | Temp recompiler result | Promotable to `entry_points`? |
| --- | --- | --- | --- | --- |
| `0x00296860` | `syntheticEntry_0x296860` (`ps2_runtime.cpp:979-995`, gated by `PS2X_FIX_MISSING_ENTRY_296860` at `:1068-1075`) | interior of `entry_00296840` (`0x296840..0x296880`) | No new `.cpp`; existing `entry_00296840_0x296840.cpp` gains `switch (ctx->pc) { case 0x296860u: goto label_296860; }`, and `register_functions.cpp` gains slot `416278 -> entry_00296840_0x296840` | **Yes** — clean, zero errors; becomes a resumable entry of the owning TU, not a standalone TU |
| `0x00294ed0` | `syntheticEntry_0x294ed0` (`ps2_runtime.cpp:1010-1016`, gated by `PS2X_FIX_MISSING_ENTRY_294ed0` at `:1076-1083`) | gap `0x294EC4..0x294EE0` between `FUN_00294e90` (`0x294E90..0x294EC4`) and `entry_00294ee0` (`0x294EE0..0x294EF0`) | New standalone TU `entry_294ed0_0x294ee0.cpp`; declared in `ps2_recompiled_functions.h`; registered at slot `414642` | **Yes** — clean standalone TU (`jr ra` / `nop`) |

Both addresses are genuine, independent code entry points referenced by static function-pointer tables at `0x320458` / `0x320468` and reached only through computed `JALR` callbacks. Neither is found by `tools/jump_table_targets.py` because the references are literal pointer tables, not switch jump tables.

## 1. Runtime source anchors

### `syntheticEntry_0x296860`

`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp:950-995` (forward declaration at `:954`, synthetic body at `:979-995`):

```cpp
979: void syntheticEntry_0x296860(uint8_t *rdram, R5900Context *ctx, PS2Runtime *runtime)
980: {
981:     // 0x296860: lw v0, 0x0(a0)
982:     ctx->pc = 0x296860u;
983:     SET_GPR_S32(ctx, 2, (int32_t)READ32(ADD32(GPR_U32(ctx, 4), 0)));
984:     // 0x296864: sll v1, a1, 6
985:     ctx->pc = 0x296864u;
986:     SET_GPR_S32(ctx, 3, (int32_t)SLL32(GPR_U32(ctx, 5), 6));
987:     // 0x296868: addu a0, v0, v1
988:     ctx->pc = 0x296868u;
989:     SET_GPR_S32(ctx, 4, (int32_t)ADD32(GPR_U32(ctx, 2), GPR_U32(ctx, 3)));
990:     // 0x29686c: j func_146B10 (delay slot: lw a1, 0x34(a0))
991:     ctx->pc = 0x29686Cu;
992:     SET_GPR_S32(ctx, 5, (int32_t)READ32(ADD32(GPR_U32(ctx, 4), 52)));
993:     ctx->pc = 0x146B10u;
994:     FUN_00146b10_0x146b10(rdram, ctx, runtime);
995: }
```

Registered in `PS2Runtime::initialize` at `ps2_runtime.cpp:1068-1075` only when env `PS2X_FIX_MISSING_ENTRY_296860` is set:

```cpp
1068: if (std::getenv("PS2X_FIX_MISSING_ENTRY_296860") != nullptr)
1069: {
1070:     if (!registerFunction(0x296860u, syntheticEntry_0x296860))
```

It replicates the 0x20-byte body at `0x296860..0x296880`: `lw v0,0(a0)`, `sll v1,a1,6`, `addu a0,v0,v1`, `j 0x146B10` with delay-slot `lw a1,0x34(a0)`, then three `nop`s. The comment at `ps2_runtime.cpp:958-978` documents that CSV merged this address into TU `entry_00296840` (`0x296840..0x296880`) after the preceding body ends in an unconditional tail call `j 0x128B00` at `0x296850`.

### `syntheticEntry_0x294ed0`

`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp:997-1016`:

```cpp
1010: void syntheticEntry_0x294ed0(uint8_t *rdram, R5900Context *ctx, PS2Runtime *runtime)
1011: {
1012:     (void)rdram;
1013:     (void)runtime;
1014:     // 0x294ed0: jr ra (delay slot: nop) -- no real work, just return to the caller.
1015:     ctx->pc = 0x294ed0u;
1016: }
```

Registered at `ps2_runtime.cpp:1076-1083` only when env `PS2X_FIX_MISSING_ENTRY_294ed0` is set. It implements the empty callback slot at `0x294ed0` (`jr ra`; `nop`), reached by `FUN_00294dd0`'s per-node indirect callback dispatch (`JALR` at `0x294e3c`). The comment at `:997-1009` identifies it as a deliberate no-op callback in static vtable `0x320468`.

(For comparison, the already-promoted `0x1B5C90` synthetic entry remains at `ps2_runtime.cpp:1032-1044`, gated by `PS2X_FIX_MISSING_ENTRY_1B5C90` at `:1084-1091`.)

## 2. Static analysis

Mapping: ELF `PT_LOAD` at file offset `0x80`, vaddr `0x100000` (`file_off = vaddr - 0x100000 + 0x80`). Words below are raw little-endian ELF instructions; capstone has no R5900 `sq`/`sd`, so those words were read directly from the image.

### `0x296860` — raw code

```text
00296840: 8C820000  lw   v0, 0(a0)
00296844: 00051980  sll  v1, a1, 6
00296848: 00431021  addu v0, v0, v1
0029684C: 8C450000  lw   a1, 0(v0)
00296850: 0804A2C0  j    0x128B00
00296854: 8C440034  lw   a0, 0x34(v0)      ; delay slot
00296858: 00000000  nop
0029685C: 00000000  nop
00296860: 8C820000  lw   v0, 0(a0)         ; <-- synthetic target
00296864: 00051980  sll  v1, a1, 6
00296868: 00432021  addu a0, v0, v1
0029686C: 08051AC4  j    0x146B10
00296870: 8C850034  lw   a1, 0x34(a0)      ; delay slot
00296874: 00000000  nop
00296878: 00000000  nop
0029687C: 00000000  nop
00296880: 8C820000  lw   v0, 0(a0)         ; next entry_00296880
```

- CSV row: `entry_00296840, 0x00296840, 0x00296880, 64`; `0x296860` is not a CSV start or label, it lies at `+0x20` inside the TU.
- The preceding body ends in `j 0x128B00` at `0x296850` and never falls through; the three `nop`s are alignment padding before the second body.
- `0x296860` is 4-byte aligned and lands on a clean instruction boundary.

### `0x294ed0` — raw code

```text
00294E90: 27BDFFE0  addiu sp, sp, -0x20
00294E94: 00051980  sll   v1, a1, 6
00294E98: FFBF0010  sd    ra, 0x10(sp)        ; R5900 (capstone stops here)
00294E9C: 7FB00000  sq    s0, 0(sp)          ; R5900
00294EA0: 8C820000  lw    v0, 0(a0)
00294EA4: 00438021  addu  v0, v0, v1
00294EA8: 0C04AFA8  jal   0x13BEA0
00294EAC: 8E040000  lw    a0, 0(a0)         ; delay slot
00294EB0: AE020000  sw    v0, 0(s0)
00294EB4: DFBF0010  ld    ra, 0x10(sp)
00294EB8: 7BB00000  lq    s0, 0(sp)
00294EBC: 03E00008  jr    ra
00294EC0: 27BD0020  addiu sp, sp, 0x20      ; delay slot
00294EC4: 00000000  nop
00294EC8: 00000000  nop
00294ECC: 00000000  nop
00294ED0: 03E00008  jr    ra                 ; <-- synthetic target
00294ED4: 00000000  nop                    ; delay slot
00294ED8: 00000000  nop
00294EDC: 00000000  nop
00294EE0: ...                              ; entry_00294ee0
```

- CSV rows: `FUN_00294e90, 0x00294E90, 0x00294EC4, 52` and `entry_00294ee0, 0x00294EE0, 0x00294EF0, 16`; `0x294ed0` lies in the unowned gap `0x294EC4..0x294EE0`.
- `FUN_00294e90` ends in `jr ra` at `0x294EBC` and never falls through to `0x294ED0`.
- `0x294ED0` is 4-byte aligned and decodes as `jr ra` with a `nop` delay slot, matching the runtime synthetic entry.

### Literal pointer references and jump-table scan

Searching the whole image for the 32-bit little-endian constants finds exactly one literal reference to each address:

- `0x00296860` at guest address `0x0032045C`; neighbors `0x00320458..0x00320460` = `[0x296840, 0x296860, 0x296880]`.
- `0x00294ED0` at guest address `0x0032046C`; neighbors `0x00320468..0x00320470` = `[0x294E90, 0x294ED0, 0x294EE0]`.

These are static callback/function-pointer tables. Re-running `python tools\jump_table_targets.py game\SLPM_660.73 config\fma3.csv config\fma3.toml` reports 89 tables and 46 unregistered targets; neither `0x296860` nor `0x294ed0` appears, because the scanner's pattern matches jump-table layouts and these are two-entry pointer tables at `0x320458`/`0x320468`.

## 3. Temp recompiler test

A copy of `config/fma3.toml` was written to `%TEMP%\synthetic_entry_sweep\fma3_ep_test2.toml` with:

- `output = "C:/Users/lucky/AppData/Local/Temp/synthetic_entry_sweep/recomp_out2"`
- `ghidra_output` left pointing at `config/fma3.csv`
- the existing 30 `entry_points` with `"0x296860"` and `"0x294ed0"` prepended (32 total)

Command:

```text
build\ps2x\ps2xRecomp\ps2_recomp.exe %TEMP%\synthetic_entry_sweep\fma3_ep_test2.toml
```

Result (Python `subprocess`, wall clock):

- Exit code: **0**; elapsed **62.22 s**; stderr empty.
- Log: `synthesized 7 standalone configured guest entry point(s)` (was 6 in PR #18 baseline; the new standalone TU is `0x294ed0`); `collected 73974 resumable entry point(s) across 8898 owner function(s)`; `Functions processed: 43480, recompiled: 43429, stubs: 51, skipped: 0, decode failures: 0`; `Additional entrypoints: 73981`; `Warnings: 743, errors: 0`; `Recompilation completed successfully`.

### SHA-256 comparison against `recomp_out_r5900`

- Baseline: **43,489** files; temp: **43,490** files.
- New files (**1**): `entry_294ed0_0x294ee0.cpp`
- Missing files: **none**
- Changed files (**3**):
  - `entry_00296840_0x296840.cpp` — adds entry dispatch `switch (ctx->pc) { case 0x296860u: goto label_296860; default: break; }` at function top and `label_296860:` before the `0x296860` instruction. The new body is byte-for-byte the synthetic implementation's semantics.
  - `register_functions.cpp` — adds `g_ps2RecompiledFunctionTable[414642] = entry_294ed0_0x294ee0; // 0x294ed0` and `g_ps2RecompiledFunctionTable[416278] = entry_00296840_0x296840; // 0x296860`.
  - `ps2_recompiled_functions.h` — adds `void entry_294ed0_0x294ee0(uint8_t* rdram, R5900Context* ctx, PS2Runtime *runtime);`
- All other 43,486 files are byte-identical to baseline.

Generated new TU:

```cpp
// Function: entry_294ed0
// Address: 0x294ed0 - 0x294ee0
void entry_294ed0_0x294ee0(uint8_t* rdram, R5900Context* ctx, PS2Runtime *runtime) {
    ctx->pc = 0x294ed0u;
    // 0x294ed0: 0x3e00008  jr $ra
    ctx->pc = 0x294ED0u;
    { const uint32_t jumpTarget = GPR_U32(ctx, 31); ctx->pc = jumpTarget; return; }
    // (unreachable tail nops 0x294ed8, 0x294edc, then ctx->pc = 0x294ee0u)
}
```

## 4. Promotion notes

- Both addresses can be added to `[general].entry_points` in `config/fma3.toml`:

  ```toml
  entry_points = ["0x296860", "0x294ed0", ...existing 30...]
  ```

- `0x294ed0` produces a standalone real TU and a direct function-table slot, matching the `0x1B5C90`/`0x1B5CB0` promotion pattern.
- `0x296860` does not split the existing TU (it is inside `entry_00296840`'s byte range); the recompiler instead emits an internal resume dispatch and populates table slot `416278`. `PS2Runtime::hasFunction(0x296860)` will therefore return true from the generated table, and calls through that slot dispatch directly to `label_296860`. This is the intended behavior for an interior entry candidate in PR #18's terminology, and it removes the need for `PS2X_FIX_MISSING_ENTRY_296860`.
- Validation stopped at static disassembly and recompiler output; the new TUs were not compiled or executed with `ps2EntryRunner`, and this PR does not modify `config/fma3.toml` or runtime code.
