# VU1 XGKICK lifecycle audit (post PR #21 grow-on-demand)

**Agent:** helper-xgkick-audit
**Target:** `ps2recomp/ps2xRuntime` (read-only; anchors are `src/lib/vu/ps2_vu1_core.cpp`, `include/runtime/ps2_vu1.h`, `src/lib/ps2_runtime.cpp`)
**Verdict:** PR #21 is sufficient for >64 KiB kicks that reach E-bit in the same `execute()` (including single tags up to the full 8 MiB cap). One real lifecycle gap remains: if `run()` exits on the 65536-cycle MSCAL budget (or `m_stopRequested`) while an XGKICK is still active, the in-flight packet is silently dropped by the next MSCAL's `resetScheduler()`.

## 1. Callers of `resetScheduler()` and partial-kick fate

- `resetScheduler()` (`ps2_vu1_core.cpp:69-94`) clears every pipeline, `m_xgkick.clear()` (`:78`), ready/latest-write tables, sequence, clip/branch backup, and `m_stopRequested` (`:91`).
- Callers: `execute()` at `ps2_vu1_core.cpp:1623` (VU1 MSCAL callback at `ps2_runtime.cpp:916-918`, VU0 execute at `:3563`) and `reset()` at `ps2_vu1_core.cpp:103` (constructor `:66`; runtime `syncCoreSubsystems()` at `ps2_runtime.cpp:943`).
- `resume()` (`ps2_vu1_core.cpp:1641-1651`, MSCNT callback at `ps2_runtime.cpp:934-936`) does **not** call `resetScheduler()`.
- E-bit / D/T halt: `run()` sets `programEnded` at `:1835-1848`, advances one cycle (`:1858`), breaks (`:1859-1860`), then `if (programEnded) flushPipelines();` (`:1863-1870`). `flushPipelines()` (`:1011-1015`) loops while `pipelinesPending()`; `pipelinesPending()` returns true while `m_xgkick.active` (`:988`); each `advanceOneCycle()` calls `progressXgkick()` (`:970-978`). **So an E-bit/stop does drain the kick to completion until `finishXgkick()` (`:907`, `:918-941`), with no cycle cap.**
- Budget exhaustion without `programEnded`: `run()` exits via `while (m_cycle < budgetEnd && !m_stopRequested)` (`:1666`), the `readyCycle >= budgetEnd` branch `advanceTo(budgetEnd); break;` (`:1682-1685`) plus `:1690-1691`, or decode-reject break (`:1673-1677`). `programEnded` stays false, so `flushPipelines()` is skipped. `run()` returns with `m_xgkick.active == true` and partially filled `packet`. The next MSCAL `execute()` calls `resetScheduler()` (`:1623`), whose `m_xgkick.clear()` (`:78`; `ps2_vu1.h:199-210`) zeroes `active`, `copiedBytes`, `currentTagEnd`, `currentTagEop`, `totalBytes`, `sourceAddress`, and clears `packet`. The tail is lost and `finishXgkick()`/`submitGifPacket(Path1, ...)` never runs. Only a following `resume()` (MSCNT) would continue it.

## 2. Max bytes drained per execute() vs. budget

- `startXgkick()` sets `cycleCredit = 1` (`:966`); `progressXgkick()` increments credit 1/cycle and consumes 2 per 16-byte qword (`:850-862`). First qword drains 1 cycle after issue, then one qword every 2 cycles.
- In the main loop (65536-cycle budget), max drain = 32768 qwords = **524,288 bytes (512 KiB)**.
- If the program reaches E-bit/halt, `flushPipelines()` is unbounded by budget: a full 8 MiB packet (`524,288` qwords) takes ~1,048,576 cycles and still completes in the same `execute()` via `flushPipelines()`.
- Legitimate single tags fit under `kMaxPacketBytes = 8 MiB = 0x800000`: max PACKED tag = `16 + 32767*16*16 = 0x7FFF10` (8,388,368 B, 240 B headroom); max REGLIST = `16 + ceil(32767*16/2)*16 = 4,194,192 B` (0x3FFF90); max IMAGE/FLG3 = `524,288 B`. Chained tags totaling >8 MiB are rejected at `:888-894`.
- >512 KiB kick followed by a long non-terminating/stalling program and no E-bit before budget end: current code **silently drops the tail on next MSCAL** (not works). State needed across MSCAL: the whole `XgkickPipeline` (`active`, `sourceAddress`, `totalBytes`, `copiedBytes`, `currentTagEnd`, `currentTagEop`, `cycleCredit`, `issueCycle`, `packet` contents). Because `m_cycle` is not reset by `resetScheduler()`, preserving these keeps timing correct; `calculatePairReadyCycle()` already stalls a new XGKICK while `m_xgkick.active` (`:1060-1061`), so the old kick drains before any new one starts.

## 3. Grow-on-demand edge cases

- **Overflow:** `tagBytes` is `uint64_t` and all multiplicities cast before multiply (`:874-880`). `qwordOffset` is `uint32_t` (`copiedBytes`) bounded by the `kMaxPacketBytes` check (`:888-889`); `qwordOffset + tagBytes` is computed in `uint64_t`, then cast to `uint32_t` at `:898` only after `<= 0x800000` check. Safe.
- **>kMax branch:** `:891` calls `reportReservedInstruction(false, 0xFFFFFFFBu)`, which emits `RUNTIME_ERROR` and sets `m_stopRequested = true` (`:1605-1615`), then `m_xgkick.active = false` (`:892`) and returns. `run()` exits on `m_stopRequested` at `:1666` without flush; next MSCAL `resetScheduler()` clears `m_stopRequested` (`:91`), so a >8 MiB chain retries forever (same class as old 64 KiB spin, but only for >8 MiB chained tags now). Format-else at `:881-886` is unreachable (`format` is masked `& 3`) but likewise sets stop.
- **Pointer invalidation:** none. Resize at `:855-856` happens before indexing `packet[...]`; tag read `packet.data()+qwordOffset` at `:867` is re-fetched after resize; resize at `:896-897` happens after `tagLo` copied; `finishXgkick()` uses `packet.data()` (`:937`/`:939`) with no further resize, and `PS2Memory::submitGifPacket` → `GifArbiter::submit` copies into its own vector (`ps2_gif_arbiter.cpp:31-33`) before `drain()`. `processGIFPacket` processes synchronously.
- **Reserve/clear:** `reserve(kInitialReserve)` only in `startXgkick()` (`:962-963`); `clear()` uses `packet.clear()` (`ps2_vu1.h:209`), which keeps capacity across kicks/MSCAL resets (only full `reset()`/destruction releases it). No per-kick realloc after a large kick. Minor: `:855-856` can resize to `kMaxPacketBytes+16` for one qword before the `:888-889` check rejects a chain exactly at the cap; harmless 16 B overshoot.
- **Second XGKICK while active:** decode stall at `:1060-1061` normally prevents reaching `startXgkick()`; `startXgkick()` still does unconditional `m_xgkick.clear()` at `:961`, which would drop an active packet if that guard were ever bypassed.

## 4. E-bit vs. earlier Path1 finalization contract

`finishXgkick()` is called only from `progressXgkick()` at `:906-907` when `copiedBytes >= currentTagEnd` and `currentTagEop`; `totalBytes` is only latched when the EOP tag header is parsed (`:900-901`). On E-bit, `run()` executes the delay slot, breaks, then `flushPipelines()` advances cycles through `progressXgkick()` until that condition fires — so E-bit path matches the Path1 contract and emits the full packet. On budget/stop exit, no drain occurs, so that contract is violated only on those early exits.

## Minimal patch (not applied)

Keep an in-flight kick across `execute()`/MSCAL; clear it only on full `reset()`.

```diff
--- a/src/lib/vu/ps2_vu1_core.cpp
+++ b/src/lib/vu/ps2_vu1_core.cpp
@@ -75,7 +75,9 @@ void VU1Interpreter::resetScheduler()
     m_vfWritePipeline = {};
     m_viWritePipeline = {};
     m_accWritePipeline = {};
-    m_xgkick.clear();
+    // Preserve an in-flight XGKICK across MSCAL/execute; it is only discarded
+    // by a full reset(). The decode stall at PipelineXgkick already prevents a
+    // new XGKICK from overwriting it, and run() keeps advancing its qwords.
     m_vfReady = {};
     m_viReady = {};
     m_accReady = {};
@@ -100,6 +102,7 @@ void VU1Interpreter::reset()
     m_state.r = 0x3F800000u;
     m_cycle = 0;
     resetScheduler();
+    m_xgkick.clear();
 }
```

Alternative (delivers before returning from the same MSCAL but can overrun the 65536-cycle budget by up to ~1.05M cycles for an 8 MiB kick): after the main loop in `run()` (`:1863-1870`), `if (!programEnded && m_xgkick.active) while (m_xgkick.active) advanceOneCycle();`. The preserve-across-MSCAL diff is smaller and preserves budget semantics; preserving assumes VU1 data memory base/size is unchanged between calls (true in `ps2_runtime.cpp:916-918`).

**Bottom line:** current fix sufficient for >64 KiB single kicks that finish via E-bit within one MSCAL (full 8 MiB drains through `flushPipelines`); fixable gap remains for budget/stop exits with an active kick because `resetScheduler()` clears `m_xgkick`.
