# VU1 reserved `0xfffffffb` / `pc=0x3ae0` analysis (round 30 extended run)

**Agent:** helper-vu1  
**Scope:** read-only analysis of `ps2recomp/ps2xRuntime` (VU files unmodified, runtime checkout `d21b8ac`) and streaming scan of `round30extended.err` / `.out`. No runtime files changed, no processes restarted.

## TL;DR

1. **`instruction=0xfffffffb` is not a VU1 microcode word.** It is a synthetic sentinel passed to `reportReservedInstruction(false, 0xFFFFFFFBu)` from `progressXgkick()` in `ps2recomp/ps2xRuntime/src/lib/vu/ps2_vu1_core.cpp:854` and `:893`. The real lower/upper instruction is never fetched for that report (the decode-reject path at `:1644-1649` passes `decoded.lower`/`decoded.upper`; the sentinel path passes a constant).
2. **`pc=0x3ae0` / `pc=0x3af0` are post-XGKICK program counters.** `m_state.pc` is advanced to the next pair before `advanceOneCycle()` calls `progressXgkick()`. `pc=0x3ae0` is consistent with an `XGKICK` at `0x3ad8` (next PC `+8`); `pc=0x3af0` is consistent with a second `XGKICK` at `0x3ae8`. The log value is the *next* PC, not a reserved word located at `0x3ae0`.
3. **It is not an infinite no-op spin.** `reportReservedInstruction` sets `m_stopRequested = true` (`ps2_vu1_core.cpp:1586`), which terminates `run()`'s loop (`:1638`). Each report is one **aborted MSCAL execution** of 45 VU1 cycles. `execute()` calls `resetScheduler()`, which clears `m_stopRequested` (`:89`) and `m_xgkick` (`:76`), so the EE re-issues `MSCAL`, the microprogram again reaches the XGKICK, `progressXgkick()` computes `tagBytes > 0x10000 - qwordOffset`, logs the sentinel and aborts. Evidence: 3,590,213 consecutive `pc=0x3ae0` reserved lines are separated by **exactly 45 cycles** each (3,590,244 total hits at that PC, 70,626 at `0x3af0`).
4. **Trigger is almost certainly the first-tag size guard at `ps2_vu1_core.cpp:893`**, not the later copy guard at `:854`: the report happens in the same VU cycle as the `XGKICK` (`startXgkick()` at `:667-669`, `advanceOneCycle()` at `:942-949`), and the reported PC is already the next pair (`0x3ae0`).
5. **Consequence:** `finishXgkick()` (`:917-927`) is never reached, so `submitGifPacket(GifPathId::Path1, ...)` never fires and no E-bit completion occurs. This matches the p1 plateau and frozen scene handler (`0x166360` from tick 207,305). The exact tag word/source address still needs a diagnostic dump to decide whether the VU1 data at `VI[is]` is bogus (unlikely/early-corrupted state) or a legitimately huge packet.
6. The 352 non-sentinel reserved lines in the log (19 upper + 333 lower, first at err line 4998, cycle 17,612,370) are **separate** genuine decode-reject events on real memory words (e.g. `pc=0x1480 instruction=0x3d76a726`, upper `pc=0x13e0 instruction=0xbf1fd635`). They are not `0xfffffffb` and are not the source of the 3.66M-line flood, but they occur just before the `0x3ae0` lock and are a secondary lead.

## 1. Runtime anchors (exact trigger + what happens next)

### `reportReservedInstruction` — prints the line and stops the VU run

`ps2recomp/ps2xRuntime/src/lib/vu/ps2_vu1_core.cpp:1577-1587`:

```cpp
1577: void VU1Interpreter::reportReservedInstruction(bool upper, uint32_t instruction)
1578: {
1579:     RUNTIME_ERROR(
1580:         "[VU" << (m_unit == Unit::VU1 ? "1" : "0")
1581:               << " reserved " << (upper ? "upper" : "lower")
1582:               << "] cycle=" << m_cycle
1583:               << " pc=0x" << std::hex << m_state.pc
1584:               << " instruction=0x" << instruction
1585:               << std::dec << '\n');
1586:     m_stopRequested = true;
1587: }
```

`run()` exits on that flag (`ps2_vu1_core.cpp:1638`):

```cpp
1638:     while (m_cycle < budgetEnd && !m_stopRequested)
```

The real decode-reject path is separate and passes the actual fetched word (`ps2_vu1_core.cpp:1644-1649`):

```cpp
1644:         const DecodedInstructionPair decoded = getDecodedInstructionPairForPc(vuCode, codeSize, memory, m_state.pc);
1645:         if (decoded.upperUsage.reserved || decoded.lowerUsage.reserved)
1646:         {
1647:             reportReservedInstruction(decoded.upperUsage.reserved, decoded.upperUsage.reserved ? decoded.upper : decoded.lower);
1648:             break;
1649:         }
```

### The two synthetic `0xFFFFFFFB` call sites — `progressXgkick()`

`ps2recomp/ps2xRuntime/src/lib/vu/ps2_vu1_core.cpp:843-915` (key excerpt):

```cpp
843: void VU1Interpreter::progressXgkick()
844: {
845:     if (!m_xgkick.active || !m_activeVuData || m_activeVuDataSize == 0u)
846:         return;
847:
848:     ++m_xgkick.cycleCredit;
849:     while (m_xgkick.active && m_xgkick.cycleCredit >= 2u)
850:     {
851:         m_xgkick.cycleCredit -= 2u;
852:         if (m_xgkick.copiedBytes > XgkickPipeline::kBufferSize - 16u)
853:         {
854:             reportReservedInstruction(false, 0xFFFFFFFBu);
855:             m_xgkick.active = false;
856:             return;
857:         }
...
867:         if (m_xgkick.currentTagEnd == 0u)
868:         {
869:             uint64_t tagLo = 0;
870:             std::memcpy(&tagLo, m_xgkick.packet.data() + qwordOffset, sizeof(tagLo));
871:             const uint32_t nloop = static_cast<uint32_t>(tagLo & 0x7FFFu);
872:             const uint32_t format = static_cast<uint32_t>((tagLo >> 58) & 0x3u);
873:             uint32_t nreg = static_cast<uint32_t>((tagLo >> 60) & 0xFu);
874:             if (nreg == 0u)
875:                 nreg = 16u;
876:
877:             uint64_t tagBytes = 16u;
878:             if (format == 0u)
879:                 tagBytes += static_cast<uint64_t>(nloop) * nreg * 16u;
880:             else if (format == 1u)
881:                 tagBytes += ((static_cast<uint64_t>(nloop) * nreg + 1u) & ~1ull) * 8u;
882:             else if (format == 2u || format == 3u) // FLG=3 ("disabled" in the GS manual) behaves exactly like IMAGE: NLOOP qwords of image data.
883:                 tagBytes += static_cast<uint64_t>(nloop) * 16u;
884:             else
885:             {
886:                 reportReservedInstruction(false, 0xFFFFFFF8u);
887:                 m_xgkick.active = false;
888:                 return;
889:             }
890:
891:             if (tagBytes > XgkickPipeline::kBufferSize - qwordOffset)
892:             {
893:                 reportReservedInstruction(false, 0xFFFFFFFBu);
894:                 m_xgkick.active = false;
895:                 return;
896:             }
897:             m_xgkick.currentTagEnd = qwordOffset + static_cast<uint32_t>(tagBytes);
898:             m_xgkick.currentTagEop = ((tagLo >> 15) & 1u) != 0u;
...
903:         if (m_xgkick.copiedBytes >= m_xgkick.currentTagEnd)
904:         {
905:             if (m_xgkick.currentTagEop)
906:                 finishXgkick();
```

`XgkickPipeline::kBufferSize = 0x10000u` (64 KiB) at `ps2recomp/ps2xRuntime/include/runtime/ps2_vu1.h:182`.

`startXgkick()` and `advanceOneCycle()` (`ps2_vu1_core.cpp:929-949`):

```cpp
929: void VU1Interpreter::startXgkick(uint32_t qwordAddress)
930: {
931:     if (m_unit != Unit::VU1 || !m_activeVuData || m_activeVuDataSize < 16u)
932:         return;
933:
934:     const uint32_t sourceAddress = (qwordAddress * 16u) % m_activeVuDataSize;
935:     m_xgkick = {};
936:     m_xgkick.active = true;
937:     m_xgkick.sourceAddress = sourceAddress;
938:     m_xgkick.cycleCredit = 1u; // XGKICK's issue cycle counts toward PATH1.
939:     m_xgkick.issueCycle = m_cycle;
940: }
942: void VU1Interpreter::advanceOneCycle()
943: {
944:     ++m_cycle;
945:     m_state.cycles = m_cycle;
946:     commitReadyPipelines();
947:     progressXgkick();
```

`XGKICK` decode/execute (`ps2_vu1_lower.cpp:667-669`):

```cpp
667:             case 0x6C: // XGKICK - send GIF packet from VU1 data memory
668:                 startXgkick(static_cast<uint32_t>(static_cast<uint16_t>(m_state.vi[viS])));
669:                 return;
```

The reporting cycle ordering: in `run()`, after executing the instruction pair, `m_state.pc` is advanced to the next pair (`ps2_vu1_core.cpp:1784-1787`) before `advanceOneCycle()` (`:1830`). Thus an `XGKICK` at `0x3ad8` reports `pc=0x3ae0`; the second site at `0x3ae8` reports `pc=0x3af0`.

### Why it repeats millions of times instead of staying stopped

`resetScheduler()` clears both the stop flag and XGKICK state (`ps2_vu1_core.cpp:67-92`):

```cpp
67: void VU1Interpreter::resetScheduler()
68: {
...
76:     m_xgkick = {};
...
89:     m_stopRequested = false;
```

`execute()` calls `resetScheduler()` (`ps2_vu1_core.cpp:1589-1611`), while `resume()` (`:1613-1623`) does not. VIF1 `MSCAL` calls the `m_vu1.execute` callback; VIF1 `MSCNT` calls the `m_vu1.resume` callback (`ps2_runtime.cpp:905-940`, `ps2_vif1_interpreter.cpp:407-443`):

```cpp
// ps2_runtime.cpp:916-922
m_vu1.execute(m_memory.getVU1Code(), PS2_VU1_CODE_SIZE,
              m_memory.getVU1Data(), PS2_VU1_DATA_SIZE,
              m_gs, &m_memory, startPC, top, itop, 65536);
```

So each repeated hit is a fresh `MSCAL` (`execute` -> `resetScheduler` -> 45 VU cycles -> XGKICK -> sentinel -> stop). If the same sentinel ever fired on an `MSCNT` path, `resume()` would leave `m_stopRequested=true` and poison all later resumes until a `MSCAL`; that is worth keeping in mind for a narrower reproduction.

## 2. What is `0xfffffffb` under the runtime's VU lower decode?

`0xfffffffb` is **not** a valid lower instruction word, and the runtime never fetched it as one in the 3.66M sentinel lines. For completeness, if one fed `0xFFFFFFFB` into the lower decoder:

- `opHi = (0xFFFFFFFB >> 25) & 0x7F = 0x7F`. The lower primary-op switch handles `0x00,0x01,0x04,0x05,0x08,0x09,0x10-0x17,0x18,0x1A-0x1C,0x20,0x21,0x24,0x25,0x28,0x29,0x2C-0x2F,0x40` (`ps2_vu1_lower.cpp:78-82` and cases in that switch). `decodeLowerUsage()` has the same `default: usage.reserved = true` at `ps2_vu1_core.cpp:1288-1290`; `execLower()` falls to `default: reportReservedInstruction(false, instr)` at `ps2_vu1_lower.cpp:788-790`.
- A real `XGKICK` is under primary op `0x40` (lower1/special), `funct2 = (instr & 3) | ((instr >> 4) & 0x7C) == 0x6C` (`ps2_vu1_lower.cpp:386, 425, 667`), not `0x7F` or `0xfffffffb`.
- That `XGKICK` exists in the same `ps2_vu1_lower.cpp` decode table quoted above rules out "runtime rejects a legitimate instruction class" for the sentinel lines. Comparisons with the repo's VU references (`tools/ref/ps2sdk/ee/draw/samples/vu1/draw_3D.vcl:58` uses `XGKICK`; `tools/ref/ps2sdk/ee/packet2/include/packet2_types.h` documents E-bit after XGKICK) also place XGKICK as normal lower special op, not all-ones.

**Log evidence that `0xfffffffb` is a generated constant, not a fetched word:**
- 28 distinct `(kind, pc, instruction)` triples across 3,662,045 reserved lines.
- **20 distinct PCs** all print the exact same `instruction=0xfffffffb` (3,661,693 lines). Different PCs cannot all hold the same library sentinel word in microcode; in particular `pc=0x3ae0` and `pc=0x3af0` are 16 bytes apart yet both report `0xfffffffb`, consistent with two XGKICK sites and the runtime's `reportReservedInstruction(false, 0xFFFFFFFBu)` constant at `:854/:893`.
- The only real-word reserved hits are the remaining 352 lines (19 upper, 333 lower), which print varied bit patterns (`0x3d76a726`, `0x3f580000`, `0xbf1fd635`, ...).

## 3. `round30extended.err` streaming scan results

Scanned with Python line-by-line (`open(..., errors='replace')`), not `Get-Content`.

### Counts

| Metric | Count / value |
|---|---:|
| Total lines in `.err` | 3,668,509 |
| Lines containing `[VU1 reserved lower]` or `[VU1 reserved upper]` | 3,662,045 |
| Sentinel `instruction=0xfffffffb` lines | 3,661,693 |
| Non-sentinel real-word reserved lines | 352 |
| Distinct `(kind, pc, instruction)` triples | 28 |
| First reserved line (any instruction) | line **4954**, `cycle=225900`, `pc=0x2b10`, `instruction=0xfffffffb` |
| First `pc=0x3af0` sentinel | line **6134**, `cycle=117606324` |
| First `pc=0x3ae0` sentinel (matches issue comment) | line **6414**, `cycle=119444625` |
| Last reserved line | line **3668509**, `cycle=958410999`, `pc=0x3ae0` |
| Consecutive reserved delta = 45 cycles | 3,590,213 occurrences (`pc=0x3ae0` after line 6414) |

The issue comment count `3,661,999` differs from 3,662,045 by 46 lines due to concurrently interleaved stderr writes / how a line-oriented grep counted merged lines; the per-PC counts below are from a single Python parse of the current 3,668,509-line file.

### Histogram: distinct PCs / instructions in `[VU1 reserved ...]`

| Kind | PC | Instruction | Count | Note |
|---|---|---:|---:|---|
| lower | `0x3ae0` | `0xfffffffb` | 3,590,244 | XGKICK sentinel (dominant) |
| lower | `0x3af0` | `0xfffffffb` | 70,626 | XGKICK sentinel (second site) |
| lower | `0x2b10` | `0xfffffffb` | 480 | sentinel |
| lower | `0x1480` | `0x3d76a726` | 176 | **real decode reject** |
| lower | `0x2c08` | `0xfffffffb` | 154 | sentinel |
| lower | `0x1270` | `0x3f580000` | 76 | real decode reject |
| lower | `0x1270` | `0x3eb00000` | 75 | real decode reject |
| lower | `0x2bc8` | `0xfffffffb` | 114 | sentinel |
| lower | `0x2c38` | `0xfffffffb` | 17 | sentinel |
| lower | `0x2af8` | `0xfffffffb` | 14 | sentinel |
| upper | `0x13e0` | `0xbf1fd635` | 8 | real decode reject |
| upper | `0x13f0` | `0xbecd84f1` | 7 | real decode reject |
| lower | `0x2bc0`, `0x2bf0`, `0x2bb0` | `0xfffffffb` | 8 each | sentinel |
| upper | `0x13e8` | `0xbe93627b` | 3 | real decode reject |
| lower | `0x10`, `0x2c00` | `0xfffffffb` | 4 each | sentinel |
| lower | `0x12e8` | `0x6c018000` | 4 | real decode reject |
| upper | `0x1350` | `0x00000078` | 1 | real decode reject |
| lower | `0x3838`, `0x1738` | `0xfffffffb` | 3 each | sentinel |
| lower | `0x1300` | `0x68018000` | 2 | real decode reject |
| lower | `0x15a0` | `0xfffffffb` | 2 | sentinel |
| lower | `0x1910`, `0x2c30`, `0x3848`, `0x2c20` | `0xfffffffb` | 1 each | sentinel |

(There are also lower `0x2c...` sentinel PCs with counts 1–8; total sentinel = 3,661,693, total non-sentinel = 352.)

### First occurrence context (`err` line 4954, `cycle=225900`)

Nearest tick markers in `.err` are `[screenshot] tick=200000` at line 3386 and `[screenshot] tick=250000` at line 5662. `[run:tick]` lines go to `.out`, not `.err`.

Lines 4945–4953 immediately before are all `[sceSifSetDma:*]` (repeating `list=0x369fc0`, `src=0x36bd40..0x36bdc0`, `dst=0x669e0`, `size=0x40`), e.g.:

```text
4945: [sceSifSetDma:CALL] pc=0x10b5ac ra=0x10b5ac list=0x369fc0 count=2
4946: [sceSifSetDma:DESC] i=0 src=0x36bd40 dst=0x669e0 size=0x40 attr=0x0 pc=0x10b5ac ra=0x10b5ac
...
4953: [sceSifSetDma:DESC] i=1 src=0x2032cc00 dst=0x0 size=0x40 attr=0x44 pc=0x10b5ac ra=0x10b5ac
4954: [VU1 reserved lower] cycle=225900 pc=0x2b10 instruction=0xfffffffb
```

Lines 4954–4994 (first 40 reserved lines / after-context) are all `[VU1 reserved ...]` sentinel lines, starting:

```text
4954: [VU1 reserved lower] cycle=225900 pc=0x2b10 instruction=0xfffffffb
4955: [VU1 reserved lower] cycle=7577699 pc=0x2b10 instruction=0xfffffffb
4956: [VU1 reserved lower] cycle=7585878 pc=0x2b10 instruction=0xfffffffb
4957: [VU1 reserved lower] cycle=11624326 pc=0x2c08 instruction=0xfffffffb
4958: [VU1 reserved lower] cycle=11894351 pc=0x2bc8 instruction=0xfffffffb
4959: [VU1 reserved lower] cycle=11894742 pc=0x2b10 instruction=0xfffffffb
4960: [VU1 reserved lower] cycle=11896048 pc=0x2c08 instruction=0xfffffffb
4961: [VU1 reserved lower] cycle=12076337 pc=0x2bc8 instruction=0xfffffffb
4962: [VU1 reserved lower] cycle=12080698 pc=0x2c08 instruction=0xfffffffb
4963: [VU1 reserved lower] cycle=12561354 pc=0x2c08 instruction=0xfffffffb
4964: [VU1 reserved lower] cycle=13167075 pc=0x2b10 instruction=0xfffffffb
4965: [VU1 reserved lower] cycle=13175202 pc=0x2c08 instruction=0xfffffffb
4966: [VU1 reserved lower] cycle=13652798 pc=0x2b10 instruction=0xfffffffb
4967: [VU1 reserved lower] cycle=13653202 pc=0x2c08 instruction=0xfffffffb
4968: [VU1 reserved lower] cycle=13669549 pc=0x10 instruction=0xfffffffb
...
4998: [VU1 reserved lower] cycle=17612370 pc=0x1480 instruction=0x3d76a726   <- first non-sentinel real-word reject
```

### Around issue line 6414 (first `pc=0x3ae0`)

Line 6134 is first `pc=0x3af0` (`cycle=117606324`). Lines 6374–6413 are a run of `pc=0x3af0` sentinel lines (with varying cycle deltas as other routines/VU work interleave); at line 6414 the report switches to `pc=0x3ae0` and then locks to an exact 45-cycle cadence:

```text
6394: [VU1 reserved lower] cycle=119371752 pc=0x3af0 instruction=0xfffffffb
6395: [VU1 reserved lower] cycle=119373970 pc=0x3af0 instruction=0xfffffffb
...
6412: [VU1 reserved lower] cycle=119442218 pc=0x3af0 instruction=0xfffffffb
6413: [VU1 reserved lower] cycle=119444580 pc=0x3af0 instruction=0xfffffffb
6414: [VU1 reserved lower] cycle=119444625 pc=0x3ae0 instruction=0xfffffffb
6415: [VU1 reserved lower] cycle=119444670 pc=0x3ae0 instruction=0xfffffffb   (+45)
6416: [VU1 reserved lower] cycle=119444715 pc=0x3ae0 instruction=0xfffffffb   (+45)
6417: [VU1 reserved lower] cycle=119444760 pc=0x3ae0 instruction=0xfffffffb   (+45)
6418: [VU1 reserved lower] cycle=119444805 pc=0x3ae0 instruction=0xfffffffb   (+45)
```

Line 6414 lies between the `.err` tick markers `tick=250000` (line 5662) and `tick=300000` (line 71633). Before `tick=250000` there were only 704 reserved lines total (last cycle `76,250,073`); between 250k and 300k another 65,953 reserved lines accumulated; by the end cycle `958,410,999`, `pc=0x3ae0` has 3,590,244 hits. This refines the issue wording: sentinel reports start between tick 200k–250k at other PCs, and the tight 45-cycle `pc=0x3ae0` lock starts between tick 250k–300k.

### Non-sentinel reserved lines (real decoded words)

These are genuine `run()` decode checks at `ps2_vu1_core.cpp:1644-1649` (or `execLower`/`execUpper` fallthrough):

- Upper: `0xbf1fd635` (`&0x3F = 0x35`), `0xbecd84f1` (`0x31`), `0xbe93627b` (`0x3B`), `0x00000078` (`0x38`) — all fall into the runtime's unhandled upper op range 0x30–0x3B (`ps2_vu1_upper.cpp:498-504`; upper valid handles `0x00-0x2F` FMAC + `0x3C-0x3F` special). They look like float/data bit patterns, not valid VU upper instructions.
- Lower: `0x3d76a726` (`opHi=0x1E`), `0x3f580000`/`0x3eb00000` (`opHi=0x1F`), `0x6c018000` (`opHi=0x36`), `0x68018000` (`opHi=0x34`) — all have lower primary opcodes the runtime does not implement (and that are outside the normal lower op table), again consistent with data/invalid words reached by a bad branch/PC or an upload issue, not with a skipped valid instruction class. First appears line 4998, cycle 17,612,370; up through ~cycle 115M, while the 0x3ae0 flood dominates afterwards.

## 4. Hypothesis and cheapest fix/test

### What is actually happening

The failing code path is **XGKICK oversized-GIFtag handling**, not a reserved opcode in microcode:

1. `run()` reaches an `XGKICK` instruction (almost certainly at VU1 code byte offset `0x3ad8`, producing next PC `0x3ae0`; second site at `0x3ae8` producing `0x3af0`).
2. `execLower` calls `startXgkick(VI[viS])` (`ps2_vu1_lower.cpp:667-668`), setting `m_xgkick.sourceAddress = (VI[viS] * 16) % 0x4000` and `cycleCredit=1` (`ps2_vu1_core.cpp:929-940`).
3. `advanceOneCycle()` immediately calls `progressXgkick()` (`:947-949`); the first loop iteration copies the first qword (the candidate GIFtag) and parses `NLOOP/FLG/NREG`. If computed `tagBytes > 0x10000 - 0`, line `:891-895` calls `reportReservedInstruction(false, 0xFFFFFFFBu)`, sets `m_xgkick.active=false`, and `reportReservedInstruction` sets `m_stopRequested=true`.
4. `run()` returns immediately after 45 VU cycles, before E-bit / before `finishXgkick()` can call `submitGifPacket(Path1)`. The microprogram's PC never reaches its normal end.
5. On the next EE `MSCAL`, `execute()` -> `resetScheduler()` clears `m_stopRequested` and `m_xgkick`, so the same 45-cycle attempt repeats. That is the 3.59M-line log and the p1 freeze.

Why the GIFtag looks oversized still needs one measurement: either (a) `VI[viS]` points at stale/bogus VU1 data (possibly because earlier real reserved stops at 0x1270/0x1300/0x1480 left VU1 state/data half-written or because VIF1 UNPACK did not write the expected region), or (b) the packet really declares >64KB (`NLOOP*NREG*16 > 64 KiB`) and the runtime's fixed 64 KiB buffer is too small, or (c) an encoding bug in the tag parse (unlikely: the same `NLOOP/EOP/FLG/NREG` bit layout is used consistently in `gs_frontend.cpp:64-66`, `ps2_vif1_interpreter.cpp:48-50`, `ps2_memory.cpp:235-238`, and `ps2_vu1_core.cpp:871-875`).

### VU1 code/data address-space facts for 0x3ae0

- VU1 micro code memory is 16 KiB at EE physical `0x11008000` (`PS2_VU1_CODE_BASE`, `PS2_VU1_CODE_SIZE = 16*1024`, `ps2recomp/ps2xRuntime/include/runtime/ps2_memory.h:43-47`), zero-initialized in `ps2_memory.cpp:405-408`.
- It is filled from VIF1 `MPG` in `ps2_vif1_interpreter.cpp:471-486`:
  ```cpp
  471:         else if (opcode == VIF_MPG)
  472:         {
  473:             const uint32_t destAddr =
  474:                 (static_cast<uint32_t>(imm) * 8u) & (PS2_VU1_CODE_SIZE - 1u);
  475:             const uint32_t instructionCount = (num == 0u) ? 256u : static_cast<uint32_t>(num);
  476:             const uint32_t mpgBytes = instructionCount * 8u;
  ...
  480:             if (m_vu1Code)
  481:             {
  482:                 uploadMicroMemory(m_vu1Code, PS2_VU1_CODE_SIZE, destAddr, data + pos, mpgBytes);
  483:                 markVU1CodeModified();
  484:             }
  ```
- `0x3ae0` is byte offset `0x3ae0` within that 16 KiB microcode (qword index `0x75C` = 1884, last 1.3 KiB of the 16 KiB VU1 code space). It is **not** a VIF1 MPG boundary; it is simply the next PC after an `XGKICK` at `0x3ad8` (and `0x3af0` is next after `0x3ae8`). Because the true VU code bytes at `0x3ad8`/`0x3ae8` are not in the log, the diagnostic below should dump them to confirm they match the runtime's XGKICK encoding and to read the `VI[is]` source register.

### Minimal runtime change proposal (env-gated; not applied here)

Do not change decoder dispatch for `0xfffffffb` — it is never a code word. Change XGKICK failure reporting and test non-fatal handling:

1. **Stop misreporting XGKICK as a reserved VU instruction.** Replace the three `reportReservedInstruction(false, 0xFFFFFFFB/F8u)` calls at `ps2_vu1_core.cpp:854`, `:886`, `:893` with a dedicated, rate-limited XGKICK diagnostic that logs the actual tag/source/PC and optionally dumps code+data words. Sketch (inside `VU1Interpreter::progressXgkick()`, where the members are already in scope):

```cpp
// ps2_vu1_core.cpp:891-895 (proposed; env-gated, default unchanged)
if (tagBytes > XgkickPipeline::kBufferSize - qwordOffset)
{
    static const bool diag = std::getenv("PS2X_XGKICK_DIAG") != nullptr;
    static bool dumped = false;
    if (diag && !dumped)
    {
        dumped = true;
        std::cerr << "[VU1 xgkick-overflow] cycle=" << m_cycle
                  << " pc=0x" << std::hex << m_state.pc
                  << " src=0x" << m_xgkick.sourceAddress
                  << " qword=" << std::dec << qwordOffset
                  << " tagLo=0x" << std::hex << tagLo
                  << " nloop=" << std::dec << nloop
                  << " nreg=" << nreg << " flg=" << format
                  << " eop=" << ((tagLo >> 15) & 1u) << '\n';
        // Also dump 8 code qwords around (m_state.pc - 16) and 64 bytes of
        // m_activeVuData at m_xgkick.sourceAddress here (vuCode is not a member;
        // pass it in or dump via the active memory pointer).
    }
    m_xgkick.active = false;
    if (std::getenv("PS2X_XGKICK_DROP_NONFATAL") == nullptr)
        m_stopRequested = true; // legacy behavior for A/B comparison
    return;
}
```

   (Same diagnostic treatment for `:852-856` and `:884-889`; `tagLo` is not in scope at `:852-856`, so log the guard reason and read/dump `m_activeVuData` at `sourceAddress` directly. Passing `vuCode` into `progressXgkick()` or dumping it from `run()` at the report point lets the diagnostic dump the real bytes at `0x3ad0..0x3b00`; also log `VI[is]` at `ps2_vu1_lower.cpp:667-668` for the first few XGKICKs.)

2. **Test A/B (`PS2X_XGKICK_DROP_NONFATAL=1`):** on overflow, deactivate XGKICK and **do not set `m_stopRequested`**. The VU1 microprogram continues past the XGKICK, reaches its E-bit / halt bit, and `execute()` returns normally. Compare with current behavior on the same run:
   - Expected if this is the wall: the 3.66M `[VU1 reserved lower]` lines disappear (or drop to one diagnostic), EE proceeds past the scene handler at `0x166360` / PATH1 resumes, and the tick loop no longer degrades to the late freeze.
   - If the tag is actually a legitimate >64 KiB packet, instead make `XgkickPipeline::packet` dynamic (`std::vector<uint8_t>`) or stream qwords to `submitGifPacket`/`processGIFPacket` incrementally, with a sane upper cap (e.g. 16 MiB) and a single warning; do not silently corrupt valid packets.

3. **Secondary follow-up (separate bug class):** inspect the 352 real reserved lines, especially `pc=0x1480 word=0x3d76a726` (176 hits) and upper `0x13e0/0x13f0/0x13e8/0x1350` (19 hits). They look like float/data words being executed and could mean a VU1 branch/delay-slot or VIF1 MPG layout issue that corrupts VU1 state before the XGKICK. They are *not* the source of `0xfffffffb`, but if `PS2X_XGKICK_DROP_NONFATAL` unfreezes the scene, check whether these also correspond to real guest state divergence.

### Fast reproduction command / environment

Entry binary used for the round-30 run (working dir `game/`):

```powershell
# from repo root; game/SLPM_660.73 is the boot arg, cwd = game
.\build\ps2x\ps2xRuntime\ps2EntryRunner.exe SLPM_660.73
```

Round-30 extended run env (uncapped + screenshot cadence + pad script + the round-16-28 force/fix set from `PROJECT_STATE.md` §9.59 CX continued 34; reconstructed from the documented rounds because the runtime does not echo env vars):

```powershell
$env:PS2X_UNCAPPED_FPS = '1'
$env:PS2X_SCREENSHOT_EVERY_TICKS = '50000'
$env:PS2X_PAD_SCRIPT_FILE = (Resolve-Path 'pad_script_extended3.txt').Path
# round-16-28 fixes/forces (PROJECT_STATE rounds 11-29):
$env:PS2X_FIX_MISSING_ENTRY_296860 = '1'
$env:PS2X_FIX_MISSING_ENTRY_294ed0 = '1'
$env:PS2X_FIX_JOBQUEUE_BUSYFLAG = '1'
$env:PS2X_FIX_MISSING_ENTRY_1B5C90 = '1'
$env:PS2X_FORCE_NODE90_BIT20_REAL = '1'
$env:PS2X_FORCE_161090_10_EMPTY = '1'
$env:PS2X_FORCE_161090_2010_2011_READY = '1'
$env:PS2X_FORCE_136D80_ZERO = '1'
$env:PS2X_FORCE_2342D0_NONZERO = '1'
$env:PS2X_FORCE_2342E0_NONZERO = '1'
$env:PS2X_FORCE_15FC90_ZERO = '1'
$env:PS2X_FORCE_15FD70_NONZERO = '1'
$env:PS2X_FORCE_154E10_BIT8 = '1'
$env:PS2X_FORCE_MENU_CONFIRM = '1'
# do NOT set PS2X_FIX_DIALOGUE_LINE_TIMEOUT (round 27 removed it)
# optional, for the proposed diagnostic build: PS2X_XGKICK_DIAG=1 PS2X_XGKICK_DROP_NONFATAL=1
```

Repro timing: round 25 measured uncapped `PS2X_UNCAPPED_FPS=1` at ~168,000 ticks in 90 s (~1,870 ticks/s). Tick 200,000 is reached before the first sentinel (first sentinel at `.err` line 4954, between tick markers 200k and 250k); tick 250,000 is the screenshot marker at line 5662 (704 sentinel lines just before it in round 30); the tight `pc=0x3ae0` 45-cycle loop starts at line 6414 just after tick 250k (before tick 300k marker line 71633). So ~2–2.5 minutes uncapped reaches tick ~250k–300k; with the current 221/260 MB stderr flood and SIF DMA logging it slows drastically after 250k. For the diagnostic test, kill after the first `[VU1 xgkick-overflow]` line or after tick ~300,000 (the existing 1800 s harness is far more than needed).

### Predictions to check in the proposed test

- `[VU1 xgkick-overflow]` should print `tagLo` with `nloop`/`nreg` implying `tagBytes > 65536`; if `tagLo` looks like random/stale data, inspect the 64-byte VU1 data dump at `sourceAddress` and the `VI[is]` register/`pc=0x3ad8` instruction dump.
- `PS2X_XGKICK_DROP_NONFATAL=1` should eliminate the 45-cycle 3.59M-line cadence and allow the VU1 program to reach E-bit; this is the cheapest test of whether the XGKICK abort is what freezes the VU1/scene path.
- If the drop test unfreezes the scene but rendering is still missing Path1 packets, switch the 64 KiB fixed buffer to a bounded dynamic/streaming packet path so valid oversized packets are still submitted.
