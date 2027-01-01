# VU1 XGKICK tag chain analysis (issue #1, helper-vu1-tags)

**Agent:** helper-vu1-tags
**Scope:** read-only static analysis of `game/SLPM_660.73` and `ps2recomp/ps2xRuntime` (VU1 core/lower/upper, VIF1 interpreter) plus existing `xg_*`/`run_xg_overflow` logs. No runtime files changed, no rebuilds.

## 1. VU1 microcode in the ELF

The VU1 microcode library is a contiguous block in `game/SLPM_660.73` at file offsets **0x208988..0x20c688** (EE vaddr `0x308908..0x30C608`, PH0 mapping `vaddr = file + 0xFFF80`).

- **0x208988..0x208d18** is a 56-entry trampoline table. Each 16-byte entry is
  `B 0x3a0` lower + `NOP` upper, then delay-slot `IADDIU vi1, vi0, <entry*8>` + `NOP`
  (e.g. stub0 @0x208988 sets `vi1=120 -> PC 0x3c0`; stub9 @0x208a18 sets `vi1=1354 -> PC 0x2a50`; stub44/45/49 set `vi1=1401/1378/1409 -> PC 0x2bc8/0x2b10/0x2c08`).
- **0x208d28** is the shared dispatcher: `JR vi1` (lower) with delay slot `XTOP vi10` (0x208d30; reads VIF1 TOP into VI10), followed by `ILW vi1, 0(vi10) comp4` for fall-through users.
- The rest (0x208d48..0x20c688) is routine code. 10 XGKICK sites are present.

XGKICK lower-word encoding used by the runtime (`ps2_vu1_lower.cpp:386-428,667-669`):
`opHi == 0x40`, `funct2 = (w & 3) | ((w >> 4) & 0x7C) == 0x6C`, i.e. **`(w & 0xFE0007FF) == 0x800006FC`**, `viS = (w >> 11) & 0xF`.

| file offset | EE vaddr | raw word | viS |
|---|---|---|---|
| 0x209a78 | 0x3099f8 | 0x80000efc | vi1 |
| 0x209da0 | 0x309d20 | 0x80000efc | vi1 |
| 0x20a0b8 | 0x30a038 | 0x80005efc | vi11 |
| 0x20a2a0 | 0x30a220 | 0x80005efc | vi11 |
| 0x20b490 | 0x30b410 | 0x80002efc | vi5 |
| 0x20b548 | 0x30b4c8 | 0x80002efc | vi5 |
| 0x20b588 | 0x30b508 | 0x80000efc | vi1 |
| 0x20b5b8 | 0x30b538 | 0x80000efc | vi1 |
| 0x20c1e0 | 0x30c160 | 0x80001efc | vi3 |
| 0x20c488 | 0x30c408 | 0x80000efc | vi1 |

### ELF vs runtime PC mapping

Observed runtime XGKICK PCs in the winning run are `0x2af0` and `0x10f0`:

- `0x2af0` maps to ELF **0x20b490** (copy/kick helper, E-bit at 0x20b4a0 -> post pc 0x2b08/0x2b10, matching trace finishes `0x2b08`, `0x2b10`).
- `0x10f0` maps to ELF **0x209a78** (vertex generator, E-bit at 0x209a90 = runtime pc 0x1108 -> post pc 0x1118, matching trace finishes `0x1118`).

A single base does not map both (0x18-byte delta: file 0x2089a0 -> pc0 matches the 0x2a50..0x2c38 routines and stub targets, file 0x208988 -> pc0 matches the 0x10f0 site/E-bit pcs). The ELF blob also contains seven in-code marker pairs `lo=0x00000000, hi=0x4a000N00` (`0x4a000100` @0x209178, `0x4a000200` @0x209980, `0x4a000300` @0x20a188, `0x4a000400` @0x20a990, `0x4a000500` @0x20b198, `0x4a000600` @0x20b9a0, `0x4a7c0700` @0x20c1a8) that decode as E-bit instructions in straight-line paths (e.g. `NOPE` with non-zero FD), so the game's loader patches/relocates this template before VIF1 MPG. Use ELF offsets for code semantics; absolute runtime PCs carry a per-region relocation delta.

## 2. Disassembly around the kick sites

### A. Copy/kick helper: ELF 0x20b3f0..0x20b4a0 (runtime PC 0x2a50..0x2b00 under base 0x2089a0; XGKICK vi5 @0x2af0)

```
2a50  ILW vi4, 996(vi0) comp8        ; vi4 = uint16 at VU data qword 996 (byte 0x3e40) = buffer pointer
2a58  LQI vf1.xyzw, (vi10++)         ; load input qword0 from VIF1 TOP, vi10++
2a60  IADDIU vi2, vi0, 104           ; 0x68
2a70  IBNE vi2, vi4, 0x2a88          ; if ptr != 0x68 skip next 2 instrs (delay slot executes!)
2a78  ILW vi3, -1(vi10) comp8        ; vi3 = input qword0 low16 (NLOOP|EOP)
2a80  IADDIU vi2, vi0, 249           ; 0xf9
2a88  ISW vi2, 996(vi0) comp8        ; pointer = other slot (0x68<->0xf9)
2a90  IADD vi5, vi4, vi0             ; vi5 = old ptr = kick source
2a98  IADDIU vi1, vi0, 0x7fff        ; vi1 = 0x7fff
2aa0  IAND vi3, vi3, vi1             ; vi3 &= 0x7fff -> NLOOP (EOP bit cleared for count)
2aa8  SQI vf1.xyzw, (vi4++)          ; copy tag qword to buffer start
2ab0  LQI vf1.xyzw, (vi10++)         ; loop: copy payload qwords
2ab8  IADDI vi3, vi3, -1
2ac8  IBNE vi0, vi3, 0x2ab0
2ad0  SQI vf1.xyzw, (vi4++)          ; final payload qword
2af0  XGKICK vi5                     ; 0x80002efc
2af8  NOP
2b00  NOP | NOPE (E-bit, hi=0x400002ff)
```

The helper copies NLOOP+1 qwords from VIF1 TOP input to the output buffer and kicks it. **It does not synthesize the tag**: output qword0 is a verbatim copy of input qword0, so the input must be a GIFtag with EOP=1 at bit15 (and NREG/FLG payload qwords = NLOOP, NREG=1 PACKED style, which is what the 32/80-byte finishes show).

### B. Vertex generator: ELF 0x209800..0x209a90 (runtime XGKICK vi1 @0x10f0)

Key instructions (file offsets):

```
0x209800  ILW vi1, 0(vi10) comp4     ; input qword0 y-word low16 = matrix/offset index
0x209820  LQ vf28..vf31, (682..685)(vi1) ; four matrix rows
0x209840  ILW vi4, 996(vi0) comp8    ; vi4 = current buffer pointer (0x68/0xf9)
0x209848  LQ vf22.y, 996(vi0)
0x209850  IADDIU vi2, vi0, 104
0x209860  IBNE vi2, vi4, 0xed8       ; delay slot:
0x209868  ILW vi3, 0(vi10) comp8     ; vi3 = input qword0 x-word low16 = NLOOP/count (always executes)
0x209870  IADDIU vi2, vi0, 249
0x209878  ISW vi2, 996(vi0) comp8    ; toggle pointer 0x68<->0xf9
0x209880  MFIR vf22.z, vi4           ; save buffer start pointer in vf22.z
0x209888  IADD vi9, vi3, vi0         ; vi9 = NLOOP
0x209890  SQ vf3.xyzw, 0(vi4)        ; vf3 = LQ 650(vi0) = qword 650 (byte 0x28a0) tag template
0x209898  IADDIU vi4, vi4, 1         ; payload starts at buffer+1
0x2098a0  IADDIU vi10, vi10, 1       ; skip count word
...       per-vertex loop: 8x SQI vf*, (vi4++) at 0x2099e8..0x209a20
0x209a28  IBNE vi0, vi3, 0xf58       ; loop while vi3 != 0 (IADDI vi3,-1 @0x209990)
0x209a30  SQI vf11.xyzw, (vi4++)     ; final qword
0x209a38  MTIR vi1, vf22.2           ; vi1 = buffer start pointer
0x209a40  IADDIU vi9, vi9, 0x7fff    ; 0x11e94fff
0x209a48  IADDIU vi9, vi9, 1         ; 0x10094801  -> vi9 = NLOOP + 0x8000 (sets EOP bit15)
0x209a58  ISW vi9, 0(vi1) comp8      ; 0x0b090800 -> patch tagLo low32 at buffer start
0x209a78  XGKICK vi1                 ; 0x80000efc
0x209a80  IBNE vi0, vi15, 0x1528     ; if vi15 != 0 continue elsewhere (multi-pass)
0x209a88  IADD vi1, vi15, vi0
0x209a90  NOP | NOPE (E-bit)
```

So the vertex routine **explicitly sets EOP=1** via `vi9 = NLOOP + 0x8000` and patches tagLo low32 with `ISW`; the tag template (PRIM/FLG/NREG high bits) lives at VU data qword 650 (byte 0x28a0) and is written by SQ first. Other XGKICK sites use the same idiom (`+0x7fff;+1; IOR viN,viN,viM; ISW` at 0x20a0b8/0x20a2a0, `+0x8000; ISW` at 0x20c488/0x20c1e0).

### Buffer scheme

- Persistent pointer state: VU data qword 996 = byte **0x3e40**, low16 toggled between **0x68 (byte 0x680)** and **0xf9 (byte 0xf90)** by both routines (`ISW vi2, 996(vi0) comp8`, 0x0b0203e4).
- Input data: VIF1 UNPACK area addressed by `XTOP vi10` (dispatcher 0x208d30).
- Slots are 0x910 bytes (145 qwords) apart: 0x680, 0xf90, next region 0x18a0.
- The vertex routine uses 8 payload qwords per loop iteration + 1 final SQI after the loop; the copy helper copies NLOOP+1 qwords.

## 3. What the dump says / most likely cause

Dump lines:

- n=0: `tagLo=0xc469277a448e5f67 nloop=24423 nreg=12 fmt=1 eop=0 tagBytes=2344624 qwordOffset=7446368 copied=7446384 src=0x680 pc=0x2b10`
- n=4: `tagLo=0x7f7fffff nloop=32767 nreg=16 eop=1 tagBytes=8388368 qwordOffset=256 copied=272 src=0x680 pc=0x2bc8`
- n=3/5/6/7: `tagLo=0x5`, `0xf9`, `0x68`, `0xf9` at `qwordOffset` values that land on qword 996 (0x3e40) / buffer starts

Findings:

1. **(b) VI[is] wrong is ruled out.** Trace qaddr sequence `18 (0x120) -> 104 (0x680) -> 249 (0xf90) -> 104 -> 249 -> 104 ...` is exactly the 0x3e40 pointer ping-pong. The microcode computes `vi5`/`vi1` = old pointer and toggles the state before kicking.
2. **(a) store-not-committed at kick time is ruled out for these sites.** `queueStore` uses `readyCycle = m_cycle + 1`; `advanceOneCycle()` calls `commitReadyPipelines()` before `progressXgkick()`, and every tag writer (ISW/SQ/SQI) is followed by 3-4 NOP pairs before XGKICK (e.g. ISW @0x209a58 -> NOPs 0x209a60/68/70 -> XGKICK 0x209a78). The tag is committed before the first kick cycle.
3. **(c) rejected.** Every kick routine writes EOP=1 (or copies an input tag that must carry EOP=1). A missing EOP is not intentional; real hardware would also wrap the 16 KiB VU data ring and parse floats as tags.
4. **(d) most likely: the qword at the kick source at kick time was not the tag the routine wrote** — the dump's tagLo values (`0xc469277a448e5f67` = float pair, `0x7f7fffff` = FLT_MAX, `0x68/0xf9` = pointer state) are vertex float/state data read as tags during ring traversal. Two concrete static candidates:
   - **Wrong/stale VIF1 TOP input** (copy helper copies input verbatim; vertex routine reads count `vi3` from input qword0 and sets EOP by arithmetic `vi3 + 0x8000`, which clears bit15 instead of setting it if the low16 has bit15 already set/garbage). `processVIF1Data` UNPACK skips writing when `pos + totalBytes > sizeBytes` and has no partial-command carry state (`ps2_vif1_interpreter.cpp:575`), and the TOP/TOPS double-buffer only toggles on MSCAL/MSCNT (`:407-443`); any split/truncated UNPACK or TOP mismatch leaves stale data at TOP.
   - **Buffer overrun / clobber**: slots 0x680 and 0xf90 are only 0x910 bytes apart. The vertex loop writes 8 qwords/iteration + final SQI; >=18 iterations (or a wrongly enlarged loop count) overwrites the other slot's tag qword with vertex floats. Also check VU branch hazards: `FMAND vi1, vi8` at 0x2099c0 is immediately followed by `IBNE vi0, vi1, ...` at 0x2099c8, while `decodeLowerUsage` omits `delaysNextBranchRead` for 0x10-0x1C VI-writing ops (FMAND/FCAND/etc) unlike the integer ops; if hardware's branch-delay VI read differs, loop/branch behavior can diverge.
5. Additional VU core fidelity issues found while checking: E-bit executes one extra instruction pair before breaking (`run()` checks `m_state.ebit` after executing the next pair, lines ~1856-1881), so `m_state.pc` ends at E-bit+16 instead of E-bit+8 (wrong for MSCNT resume), and VIF1 UNPACK has no partial-packet continuation across `processVIF1Data` calls.

## 4. Minimal fix proposal (not applied)

1. `ps2_vu1_core.cpp` `progressXgkick()` / `startXgkick()`:
   - At kick start, dump qword0 (tagLo) and 3 following qwords at `sourceAddress` plus `vi[is]` and `m_state.pc` (env-gated) to see whether the tag was ever written.
   - Bound an EOP-less chain: track chain bytes; if `copiedBytes` exceeds `m_activeVuDataSize` (16 KiB, one full ring pass) without an EOP tag, or on the 8 MiB overflow, log a rate-limited `[vu1:xgkick-no-eop]` dump and set `m_xgkick.active = false` **without** `reportReservedInstruction`/`m_stopRequested` (do not emit the `0xFFFFFFFB` sentinel). This converts each failing retry from ~1.05M cycles (8 MiB at 2 cycles/qword) into a bounded ~2048-cycle drop and lets the VU1 program continue. Valid packets in this microcode are EOP-terminated and a few hundred bytes; a real ring-stream design would not trip at 16 KiB.
2. In `run()` fix E-bit: after executing a pair with `decoded.eBit`, set `programEnded=true` before the next iteration (and break after `advanceOneCycle()`), not after executing the following pair. This also makes `m_state.pc = E-bit + 8` for MSCNT.
3. In `startXgkick()` / first tag read, call `commitReadyPipelines()` before reading VU data (belt-and-braces; current `advanceOneCycle()` already commits before `progressXgkick()`).
4. VIF1: keep a persistent partial VIF command/UNPACK buffer across `processVIF1Data()` calls so UNPACK spanning transfer chunks is not dropped; log TOP/TOPS and first UNPACK destination at MSCAL to verify TOP input.
5. Optionally audit `decodeLowerUsage` `delaysNextBranchRead` coverage for 0x10-0x1C (FCAND/FCOR/FMEQ/FMAND/FMOR) against hardware branch-read timing.
