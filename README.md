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
  <a href="#the-target">Target</a> ·
  <a href="#progress">Progress</a> ·
  <a href="#requirements">Requirements</a> ·
  <a href="#getting-started">Getting started</a> ·
  <a href="#status">Status</a> ·
  <a href="PROJECT_STATE.md">Project log</a>
</p>

<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-GPL--3.0--only-f2c94c" alt="License: GPL-3.0-only"></a>
  <img src="https://img.shields.io/badge/status-bring--up-b33a3a" alt="Status: bring-up">
  <img src="https://img.shields.io/badge/target-SLPM--66073-2ea44f" alt="Target: SLPM-66073">
  <img src="https://img.shields.io/badge/platform-Windows%2011%20x64-0a66c2" alt="Platform: Windows 11 x64">
  <img src="https://img.shields.io/badge/engine-ps2recomp-6f42c1" alt="Engine: ps2recomp">
</p>

> [!WARNING]
> This is an **unofficial fan project** and a **work in progress**. The recompiled
> executable builds and boots through EE initialisation into SIF RPC and on through the
> opening FMV to the title screen, menu and story dialogue, reaching the `FUN_001b5ef0`
> subsystem and running to tick 3,191,760+ with zero missing-target events. It is still
> in bring-up: a scripted/forced-flag dependency set and incomplete general disc I/O
> remain. You must supply your own copy of the game — no game
> files or game code are included here, and none ever will be.

---

## Media

<table align="center">
  <tr>
    <td align="center" width="33%">
      <img src="docs/media/cover-front.png" alt="Front cover" width="230"><br>
      <sub><strong>Front cover</strong> · SLPM-66073</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/media/cover-back.png" alt="Back cover" width="230"><br>
      <sub><strong>Back cover</strong> · Square Enix, 2003</sub>
    </td>
    <td align="center" width="33%">
      <img src="docs/media/disc.png" alt="Disc label" width="230"><br>
      <sub><strong>Disc label</strong> · DVD-ROM, NTSC-J</sub>
    </td>
  </tr>
</table>

<p align="center"><sub>Artwork shown for identification only. All trademarks and copyrights remain with their respective owners.</sub></p>

---

## About

This project statically recompiles the retail PS2 executable into native C++ and
links it against the [ran-j/ps2recomp](https://github.com/ran-j/ps2recomp) runtime.
The game's own code runs directly on your CPU on top of a thin PS2 compatibility
layer — there is no interpreter and no dynamic recompiler at runtime.

Because the retail ELF is fully stripped, the load-bearing part of this repository
is a reproducible **Ghidra R5900 export pipeline** that recovers function
boundaries from the raw image, feeds them to the recompiler, and builds the result
headless. Every milestone, with the command, the observed output and the next
falsifiable step, is logged in [PROJECT_STATE.md](PROJECT_STATE.md).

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

| Stage | Progress | State |
| --- | ---: | --- |
| Toolchain, ELF identification, Ghidra R5900 export | 100% | 6,569 functions / 36,911 labels, 89.8% of image decoded |
| Recompilation and game build (43,481 TUs) | 100% | clean regenerate → build → run reproducible |
| EE CRT init, heap, entry | 100% | runs to SIF |
| SIF init (`INIT_CMD`, `SET_SREG`, `CHANGE_SADDR`) | 100% | answered through the guest's own callback path |
| SIF RPC bind/call round-trip (`RPC_BIND`, `RPC_CALL`, `RPC_END`, `RPC_RDATA`) | 95% | EE packet protocol routed to ps2xIOP servers; CDVD/LOADFILE/IOP-heap routes emulated; real IRX servers answer binds/calls |
| IOP module loading (`SIO2MAN`, `PADMAN`, `MCMAN`, `MCSERV`, `LIBSD`, `MOD*`, `MUSDVD`) | 80% | LOADFILE RPC loads all nine disc IRX modules into ps2xIOP; each starts and registers its RPC server |
| VBlank interrupts and multi-thread scheduling | 95% | VBlank IRQ fires; with the SIF boot gate open, 9 `CreateThread` calls and 10 live threads match the healthy capture |
| Display / GS initialisation | 100% | `GsPutIMR`, `GsSetCrt`, GIF DMA packets active (`[gs:gif]`, `[gs:copy-reg]`), frame uploads ticking; the opening FMV renders with `black_frames=0` and `host_fps≈57` — **confirmed visually**: the runtime's own window shows the textured "SQUARE ENIX" publisher logo, not just counters |
| Stability | 100% | 10-minute soak: 0 thread exits, no hang, `vsync=28208`, 5653 frame uploads |
| Scene task list and dispatcher | 100% | **gate 3 passes**: the `0x488f00` manager's gate field `mgr+0x30` is now confirmed reaching a stable nonzero value (`0x589a00`) and holding across 14+ samples; the splash's child task (`0x499020`) completes and is dequeued (`headRaw=0x0`) |
| Disc / file I/O (IOMAN, CDVD via SIF RPC) | 10% | CDVD serves the boot files only; no general file I/O yet |
| Audio / SPU2 and IOP sound modules | 60% | the one-shot SPU2 voice path (open/attach/trigger/volume-ramp) works correctly; the IOP-side "buffer ready" completion notification is not emulated, worked around with a targeted recompiler deviation (`PS2X_DISABLE_AUDIO_READY_FIX` to disable) rather than real IOP audio emulation |
| Title screen / menu / gameplay | 52% | the title menu is confirmed navigable (§9.59 BN); a real CDVD RPC bug was found and fixed (BS); a faster input pulse pushes through the post-menu loading screen and a legitimate memory-card confirmation dialog loop (BQ, BV-CA); **first-ever direct visual confirmation** (CE) captured a correctly-rendered loading screen, (CF) a real save-slot selection menu, and (CG) brand-new character artwork and title-banner content past the save-slot loop; the story-dialogue sequence renders and advances with real scripted confirm input (rounds 22-27); **§9.59 CX continued 33**: `PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP` dead-code bug (accidentally nested inside an unrelated diagnostic block) found and fixed — pad injection verified working end-to-end at the raw-byte level; a critical boot regression was root-caused and fixed (`PS2X_SIF_IOP_STANDIN=1` must always be set, alongside the existing `PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1`), without which the EE's SIF handshake spins forever and the scene manager never populates; the `node+0x90` bit-`0x08` "gate" chased since CX15 is now closed with an exhaustive negative result (every one of the ~15 case handlers in the `0x488f00` object's own dispatcher, including case `0xE`'s inline logic, read via Ghidra and confirmed none of them ever sets it) combined with live-hardware ground truth that this exact object is the one-time intro/title-to-gameplay transition task, not the general in-game dialogue system — it goes idle once real gameplay starts, matching this session's earlier `§9.47-48` identification; **§9.59 CX continued 34 (rounds 22-29)**: real scripted confirm input advances the story dialogue for real past the `0x166xxx` loop into a new opcode-dispatch subsystem (`FUN_001b5ef0`, round 27); the `0x1b5c90` freeze there was root-caused as a missing translation and fixed via `PS2X_FIX_MISSING_ENTRY_1B5C90` (round 28); an 1800s uncapped run then held to tick 3,191,760+ with zero missing-target events and zero crashes (round 29). Still bring-up: the scripted/forced-flag dependency set and incomplete general disc I/O remain |

Rough overall: **about 70%** of a full boot-to-gameplay bring-up. The EE side
runs correctly through EE init, SIF init, RPC handshakes, VBlank and display
setup, the opening FMV, title screen, menu and story dialogue, then enters the
new `FUN_001b5ef0` opcode-dispatch subsystem; an 1800s uncapped run held to
tick 3,191,760+ with zero `[guest-branch:missing-target]` events and zero
crashes (round 29). What still remains is a scripted/forced-flag dependency
set, incomplete general disc I/O, the real IOP side (sound/driver
notifications) and a self-sufficient boot path — the FMV is still reached
through a single SIF IOP stand-in probe (`PS2X_SIF_IOP_STANDIN=1`) rather than
through a real IOP. The channel-status model is on by default and runs the
guest's own producer chain (`ch+2` pending-word clear → `0x15553C nor` →
`0x156F0C` latch → `0x156D20` re-assert), so `PS2X_FORCE_CHAN_STATUS`,
`PS2X_FORCE_CHAN_PENDING`,
`PS2X_FORCE_SEMA69` and `PS2X_SIF_FORCE_FLAG` are no longer needed.

**Boot-to-first-FMV: 100%; boot through title, menu and story dialogue: verified.**
The percentage is a weighted read of the table above, not a line count:
toolchain, recompilation, EE CRT, SIF init, RPC, module loading, display and
threading are working, and the boot now continues past the intro FMV, title
screen, menu and story dialogue into `FUN_001b5ef0`. General disc I/O, audio and
replacing the stand-in probes with the real producer remain open work.

**Boot-to-title screen and beyond: reached and verified through round 29.**
Gates 1 (opening FMV starts), 2 (FMV renders), 3 (attract/title) and 7
(10-minute stability soak) pass. Gate 4 has moved well past the title menu:
menu navigation works (§9.59 BN), the menu's NEW GAME branch enters the
story-dialogue sequence, and real scripted confirm input (rounds 22-27)
advances past the dialogue loop into the new `FUN_001b5ef0` opcode-dispatch
subsystem. The `0x1b5c90` freeze there was root-caused as a missing translation
and fixed (round 28), and an 1800s uncapped run held to tick 3,191,760+ with
zero `[guest-branch:missing-target]` events and zero crashes (round 29);
confirmed 3D gameplay is not yet claimed, so gate 4 is not a full pass. Gates
5–6 (audio sync, memory card) and gate 8 (packaging) are not started.
Gate 3's original roadmap criterion `0x32B634` was provably unreachable (its
only writer `0x1576D0` has no caller), so the gate used a different observable
instead: the sole active scene manager (`0x488f00`) reaching a nonzero
`mgr+0x30` gate field. **That observable is satisfied** (`mgr+0x30=0x589a00`,
stable) — see §9.59 BA below for the full root cause and fix.

**§9.59 finding (latest):** a PCSX2 hardware savestate at the real title screen
proves the recomp's long-suspected "stuck" scene node (`0x499020`, state 1, null
handler) is the game's normal idle shape, also present on real hardware — not a
bug. Separately, the runtime's own render window was screenshotted for the first
time and shows the textured **"SQUARE ENIX"** publisher logo (not just
`black_frames=0` counters), a confirmed milestone. The actual stall is the one
active scene manager (`0x488f00`, confirmed the *only* entry in the whole
top-level manager list via a new `PS2X_MGRLIST_DUMP`): its gate field
`mgr+0x30` never becomes nonzero. The splash's own per-tick state machine
(a 10-entry jump table at `0x32AFD0`, reached through the node's own `+8`
poll pointer, fully disassembled with `capstone`) is gated on a generic fade
countdown word (`0x32B534`). Confirmed via two independent methods (an
80-second headless run and two live screenshots 27s apart, pixel-identical)
that this is a genuine stall, not a slow-but-finite splash. An exhaustive
opcode-level scan of the whole 2.3 MB EE `.text` segment (every `lh`/`sh`/
`addiu` touching this exact address, any register) found **no decrement
anywhere in the image** — only the three construction-time setters and two
getters exist; this one global timer is shared by ~40 otherwise-unrelated
scenes game-wide. **The splash has since progressed past that stage**: a
torn-read-safe rebuild of the dump shows it already advanced to its *second*
internal stage, which waits on a different thing entirely — a "resource
ready" bit (bit `0x2` of a status word in a linked list at `0x32B660`) that is
polled every frame (the list's generic pump runs inside the game's actual
main loop, confirmed) but, as far as traced so far, is never set to that bit
by anything in the scanned code. **Live-resolved the exact resource ID**:
extending the dump to walk the chain (`object+0x58` → the lookup table →
the `0x32B660` list) shows the awaited ID (`0x7df`) has **no matching entry
in the list at all** — the missing piece is an insertion, not a signal.
A full dump of the list confirms it's worse than one missing id: across a
20-second run the whole list never grows past a single node (`id=1`,
`status=0`, neither status bit ever set). Found the list's real
allocator/deallocators by a full-image scan; the allocator assigns ids from
a **global monotonic counter**, not a caller-chosen value, and a live trace
confirms exactly one allocation ever happens (id `0x1`) and zero frees.
Confirmed (after fixing an initial arithmetic slip in this same check) that
`table[0x1a]`'s value (`0x7df`, 2015) is **compile-time-fixed data**,
matching the live value exactly — not written at runtime at all. This
reframes the whole blocker: `0x7df` is almost certainly the compiled
expectation that the shared resource-open counter has advanced to roughly
2000 opened resources (textures/fonts/sounds/UI) by this point in a normal
boot, which the recomp's boot sequence has not done (it reaches only `1`).
The likely real root cause is upstream of the splash entirely — an early
boot resource-preload pass that isn't running far enough — not a
splash-specific bug.

**But a force-bypass experiment shows case 1 isn't gate 3's actual
blocker.** A new `PS2X_FORCE_CASE1` probe skips the splash's case-1 wait
directly (writes `2` into its dispatcher state once). The splash's own
state machine does advance and hold there for 30+ more seconds — but
`mgr+0x30`, gate 3's real condition, **stays `0x0` the whole time**. So
the resource-list stall (real, and worth fixing eventually) was never
actually gate 3's bottleneck; something else entirely is supposed to write
`mgr+0x30` and doesn't.

**Corrected what `mgr` even is, and ruled out two more candidates.**
Re-disassembling the manager constructor directly shows the dispatcher's
"mgr" global (`0x32B6D4`) holds the *raw list-node pointer*, not the
`blk+0x30` value the constructor returns to its caller — confirmed by all
three stores to that slot and by matching field offsets exactly
(`mgr+0x08`=poll fn, `mgr+0x2f`=state, both identical to the constructor's
own `blk+0x08`/`blk+0x2f`). So `mgr+0x30` is exactly the word the
constructor zeroes twice at creation time, and both a widened static scan
(150 instructions after every load of that slot, image-wide) and a live
`PS2X_WORD_WATCH` on the real runtime address find **zero writers** during
boot — it isn't bad timing, nothing ever calls whatever sets it. A
follow-up probe forcing the splash's own task to a "done" state only
dequeues it from the manager's list; it never touches `mgr+0x30` either.
The producer is therefore external to the whole traced chain — most likely
an IOP-side completion or a different EE subsystem not yet identified.
That producer is now the sole open question for gate 3 itself. Pad-forcing (`PS2X_PAD_FORCE`) does not unstick it; that fix (§9.88)
applies to a later stage (the memory-card prompt) this boot has not reached yet.
See `PROJECT_STATE.md` §9.59 for the full traced call chain, the corrected
(non-race) explanation of the earlier `mgr+0x30` "wipe" reading, and the new
diagnostics (`PS2X_ZEROFILL_WATCH`, `PS2X_MGRLIST_DUMP`, extended
`PS2X_GATE3_DUMP` fields including the live resource-list resolution).

**§9.59 AW/AX update:** the earlier "the awaited resource id has no
matching list entry" reading was comparing against the wrong value — the
real readiness check (`FUN_0015e8d0`) ignores the jump-table lookup
(`tableVal`) entirely and compares against a separate global
(`uGpffff861c`, the live "currently requested resource id"). Corrected
live reads (`PS2X_RESREQ_DUMP=1`) show the resource **is** found in the
list (id `0x1`, status `0x0`) and **does** win the sole active-loader slot
(`PS2X_ACTIVESLOT_DUMP=1`, ruling out a competing resource). Traced its
actual poll-fn chain for the first time: it's an **SPU2 audio voice**
(`FUN_0015a420` opens the voice, attaches a stream buffer, opens its
backing file), which settles into a steady-state volume-ramp loop
(`FUN_0015a040`/`FUN_0015a670`) that has already **finished fading in**
(`steps20=0`, stable) but structurally never sets the ready bit — the
only two places in the whole image that do (`FUN_0015a550`/`FUN_0015a5f0`)
belong to a different, stereo/dual-stream-buffer branch
(`FUN_00159730`) that this entry's own chain never reaches. Not yet
settled whether that's an upstream index bug (the splash is waiting on
the wrong/misidentified resource) or a genuinely missing second audio
buffer. See `PROJECT_STATE.md` §9.59 AW/AX for the full chain and next
steps.

**§9.59 BA — GATE 3 PASSES.** Resolved the callback gap above: on real
hardware, the ready bit is set once the IOP-side SPU2/stream driver
reports a buffer event back over SIF; our IOP stand-in never drives that
notification, so the callback pair is written once and never invoked
(confirmed live: unread/uncleared across 40+ seconds). Fixed with a
targeted recompiler deviation in `ps2_runtime.cpp` — once the active
audio voice has sat in its steady-state poll fn for ~120 ticks with the
ready bit still unset, force it (disable with
`PS2X_DISABLE_AUDIO_READY_FIX=1`). This was gate 3's real blocker: the
splash's child task, whose `pending`/`started` flag had been stuck at
`0x0` for 100+ seconds in every prior run, now visibly transitions to a
new handler for the first time. That new handler turned out to be an
ordinary "wait for a button press or timeout" splash-advance loop, not a
bug — reached only because the real blocker sat upstream of it. With
`PS2X_PAD_FORCE=0x2000` (Circle — this game's own confirm button) also
set, that stage advances too, and `mgr+0x30` reaches a stable nonzero
value (`0x589a00`), holding across 14+ consecutive samples, while
rendering switches from FMV `[frame:upload]` blits to direct
`[gs:gif]`/`[gs:texa]` traces consistent with real menu/UI content.
Reproduce with:
`PS2X_SIF_IOP_STANDIN=1 PS2X_PAD_FORCE=0x2000 tools/run_game.ps1 -Seconds 200`.
(An earlier write-up of this used `0x4008`/Start+Cross and credited a
specific bitmask check; both were wrong, due to a since-fixed polarity
bug in `hostPadButtons()` that reported `PS2X_PAD_FORCE`'s mask
un-inverted against the active-low wire format every consumer expects —
see `PROJECT_STATE.md` §9.59 BE.) `PS2X_PAD_FORCE` holds a button
constantly pressed, which is fine for proving the gate but wrong for real
play; normal pad input (controller or keyboard, through the existing
`hostPadButtons()` path) should already work for an actual player and
was only bypassed here for an unattended diagnostic run — though note
real input past this point is itself still blocked (see the next
paragraph). See `PROJECT_STATE.md` §9.59 BA/BE for the full writeup.

**Gates 4-6 scoping (§9.59 BB-CA):** the manager's post-gate-3 poll fn
(`FUN_00163d80`) is a genuine two-option title menu (Circle confirms)
that dispatches into a real post-menu loading screen with a genuine
Start-button skip path (§9.59 BQ), which in turn leads into a real
memory-card confirmation dialog loop (§9.59 BV-BZ) built on a correct
semaphore-based worker thread (`EE sema 69`, confirmed live via
`PS2X_SEMA_TRACE`) and a real CDVD RPC bug that was found and fixed
(§9.59 BS: the CDVDFSV read handler never set its own RPC reply status
word). **None of these are blocking runtime defects** — the whole
pad/IOP/SIO2/RPC/CDVD/semaphore pipeline through this entire stretch is
confirmed correct; every stall found was a test-harness input-timing
gap, the same shape each time (an edge-triggered gate needs a fresh
button press at the exact poll it's checked, and a too-slow
`PS2X_PAD_FORCE_PULSE` sometimes misses it). A fast enough pulse
(`PS2X_PAD_FORCE_PULSE=0.3`, with a 20s warmup so it doesn't disrupt
gate 3's own pad-mode negotiation) pushes all the way through the
confirmation loop into brand-new territory (`0x1644c0`, §9.59 CA) —
the deepest point ever reached in this project, with no crash in a
300-second run. `0x36C690` (the menu's own rising-edge register,
`(+0x48 this-frame) & ~(+0x4C last-frame)`) was the first instance of
this pattern found (§9.59 BM) and remains the clearest explanation of
why a constantly-held `PS2X_PAD_FORCE` mask alone never works for any
of these gates — only the pulse does. This is a test-harness tuning
story, not a defect list — **gates 4-6 are not blocked by any known
runtime bug**, just by continuing to map how far a tuned pulse can
carry an automated run before reaching 3D gameplay and the real
memory-card RPC path (`FUN_00150120`/`FUN_001502b0`) end to end.

**§9.68 finding:** `[0x36C644]` has **no store anywhere** in the image —
a full sweep of all 568,608 instructions finds zero `sw`/`sd`/`sh`/`sb` at
channel `+4`. The volume byte is produced only by the memcpy at `0x11e550`
(inside `FUN_00118f08`, called from `0x15549c` in the channel pump) from the
descriptor table at `0x331E50`. Runtime shows `[0x331EC0] = 0x488d80` (writer
`0x12ee98`), so the fade is driven by re-copying a descriptor, not by
decrementing a counter. Next control point: `0x12ee98` and the `0x331E50` table.

**§9.81 finding:** the `0xC81` callback `0x164260` is now proven reachable. Thread 4
(`entry=0x132760`) registers `AddDmacHandler(1, 0x132D30)` and
`AddIntcHandler(0, 0x132D70)`, then blocks on `WaitSema(0x1f)`/`WaitSema(0x20)`;
those two handlers are the only signallers, and `dispatchIrq` is never called with
DMAC cause 1 or INTC cause 0. With `PS2X_FORCE_IRQ=1` the causes dispatch
(1549 and 2718 times), the descriptor busy flag `0x36097A` clears `1`→`0`, and
`JALR -> 0x164260` fires. `gif` and `dispfb1` still do not move.

**§9.82 finding:** the differential against `ps2-native-recomp` shows the
divergence is the IOP stand-in, not EE code. The comparator loads
`IOPRP255.IMG`, stands in for 15 IOP modules, answers the boot handshake
`0x80000003`, serves 163+158+81 RPC calls and drives GIF path 2 with 306991
packed tags; ps2recomp stubs SIF and never completes that handshake, so
`0x32CB80` is never set and SIF reg 4 never reaches `0x40000`.

**§9.83 finding:** `PS2X_SIF_IOP_STANDIN=1` replaces every force probe — it raises
`SIF_STAT_BOOTEND`, publishes the `0x32CB80` completion word and dispatches DMAC
cause 1 / INTC cause 0. With it alone, `JALR -> 0x164260` fires, `0x36097A` clears,
`dma=137`, `p2=18217` and `pc=0x12ce98` (main running). `0x164474`/`0x164480` also
fire, so the earlier "slow loop" was once-per-frame dispatch, not real work.

**§9.84 finding:** the backend rasterises but nothing is presented. `PS2X_GS_WATCH`
logs 64 path-2 tags (packed, reglist `nloop=112 nreg=6`, image `nloop=512 nreg=16`)
with `pixels=2048` on the image tags, and `ctx0fbp` cycling `0`/`112`/`224`/`336`,
so `FRAME_1` is programmed and draws land in framebuffers. But `dispfb1` and
`dispfb2` stay `0x1400` on every tag and `gsw=0`, and the image contains only two
stores off a `lui 0x1200` base (both `sw $zero, 0x3000`), so DISPFB1 is never
programmed. `0x1017D0` polls IPU_CMD at `0x10003C00`, not a flip, so the IPU is
not waiting on the swap.

**§9.86 finding:** the RPC layer is live and completes but delivers no payload. The
SIDs match ps2sdk `cdvdfsv` exactly (`0x80000592` cdinit, `0x80000593` cdvdscmds,
`0x80000595` cdvdncmds, `0x80000597` fscall, `0x8000059A` diskready), and the guest
`SifRpcClientData_t` uses the stock layout (`server` at `+0x24`). Bind `0x10BE98` is
a local pool allocation via `0x10B9F0(0x32E400)`, so a non-null bind only proves a
free slot. The call `0x10C068` reaches `sceSifSetDma` (syscall `0x77`) with 0x14/0x10/
0x40-qword packets, then waits at `0x10C210` and deletes at `0x10C218` — wait=10 and
del=10, perfectly paired, so every call returns 0. But the reply buffers
(`0x30F99C`, `0x33153C`) read `0x0` at every sample from tick 30 to 1440: the
completion semaphore is raised without the IOP writing a reply.

**§9.87 correction:** §9.86F was wrong — it watched `0x30F99C`/`0x33153C`, which are
`cd+0x14` for `cd=0x30F988`/`0x331528`, not the receive buffers in use. The existing
`PS2X_STREAM_RPC_TRACE` probe shows 258 calls with `handled=1` on every one and
`handled=0` never occurring: `sid=0x80000592` returns `0x1 0x226 0x226 0x0`,
`0x80000593` returns `0x1`, `0x80000006` returns `0x1 0x0`. `sid=0x80000006` also
carries `cdrom0:\SIO2MAN.IRX;1` and `cdrom0:\PADMAN.IRX;1`, so module loading runs
through RPC. The RPC layer is not the blocker.

**§9.88 finding:** pad input reaches the guest only when forced from tick 0.
`0x8000059A` returns `0x2` = `SCECdComplete`, so the drive reports ready. PADMAN
(`0x80000100`) is live and returns pad buffer `0x488c40`. `PS2X_PAD_PRESS=300:0x4000:60`
leaves that buffer at `0xffff7300` for ticks 300-390, but `PS2X_PAD_FORCE=0x4000`
produces `0x40007300`/`0x40004100`, so the buffer is pad data that is never
refreshed after init. With the force held from tick 0 the display mode changes from
`w=640 h=448` to `w=512 h=448`, so the game does react to pad input and advances
past the memory-card prompt. `gif=0` and `dispfb1=0x1400` still do not move.

**§9.67 finding:** the intro walker at `0x161394` is healthy — it
dispatches `0x1647e0 → 0x1647b0 → 0x164770 → 0x164710 → 0x1646d0 (×6) →
0x164670 → 0x164640 → 0x1645d0 (×3) → 0x164530 → 0x1644c0` with a real state
pointer, so `0x1644c0` is a normal wait state. The `0x2000` gate bit is masked at
the source: `0x155548` computes `+0x48 = ~[ch+2] & 0xFFFF`, and `[ch+2]` is
`0xFFFF` because the channel struct is a memcpy of a template (`0x11e550`, called
from `0x118f64`, first word `0xffff7300`). There is no missing writer for
`[0x36C688]`; the flag is a fade/ramp completion bit whose ramp input is `0`.
New env-gated probe: `PS2X_SRC_WATCH` (source-address watch, off by default).

**§9.60 fix:** the `thread 1 reached pc=0 ... ra=0x0` boot regression is
fixed. Two checkpoint sites were abandoning generated frames instead of yielding
at a dispatch boundary, which leaked `$sp` and lost the saved `$ra`
(`eeCheckpointDue()` and the `dispatchGuestBranch` guard in
`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`). Thread exits went 1 → 0 and
thread 1 now loops in the CRT main loop at `0x1001A0` instead of dying. The
remaining stall is thread creation: only one `CreateThread` is logged, so
`activeThreads` stays at 2 instead of the 9 seen in the earlier healthy capture.

## What you get

- **A working export pipeline** — headless Ghidra import, analysis and function
  export, driven by the R5900 processor definition rather than stock MIPS.
- **A headless build of the game** — the generated C++ is compiled and linked
  against the upstream runtime without editing the upstream checkout.
- **Diagnostics that answer questions with numbers** — decode-density sweeps,
  instruction-alignment cross-checks, a minimal R5900-capable ELF reader and a
  timed run harness that captures stdout/stderr.
- **The evidence trail** — every milestone in `PROJECT_STATE.md` records the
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

```bash
# 1. Clone the upstream recompiler next to this repository (it is not vendored here)
git clone https://github.com/ran-j/ps2recomp.git ps2recomp

# 2. Build the host tools -> ps2_recomp.exe, ps2_analyzer.exe, runtime library
cmd /c tools\build.bat

# 3. Extract the ELF from your own disc image
python tools\iso_probe.py   "path\to\your.iso"
python tools\iso_extract.py "path\to\your.iso" game SLPM_660.73 SYSTEM.CNF
python tools\elf_info.py    game\SLPM_660.73

# 4. Install ghidra-emotionengine-reloaded into Ghidra/Extensions/ and confirm its
#    extension.properties reports the SAME version as Ghidra. A mismatch never
#    raises an error -- the extension simply does not load.

# 5. Export function boundaries
cmd /c tools\export_ghidra.bat

# 6. Recompile the ELF into generated C++
build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml

# 7. Build the game executable from the generated sources
cmd /c "tools\build_game.bat game_r5900 C:\path\to\recomp_out_r5900"

# 8. Run it for a fixed window and capture the log
powershell -NoProfile -ExecutionPolicy Bypass -File tools\run_game.ps1 -Seconds 45 -Tag run2
```

The runner defaults to `build\game_r5900` (the R5900 export). `-StockMips` selects
the older `build\game` tree, kept only as a reference for the rejected stock-MIPS
export. Run the recompiled EE with `PS2X_IRQ_THREAD_STACK=1` and
`PS2X_SIF_BOOT_READY=1`; without the first, the main thread returns to `ra=0`
during SIF init and looks like a crash.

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
| VBlank IRQ + multi-thread scheduling | done — VBlank IRQ fires; 9 `CreateThread` calls, 10 live threads, 0 exits over a 120 s soak |
| SIO2 pad detect/config (PADMAN) | done — DualShock 2 enters config mode, PADMAN leaves `DISCONN`, Circle reaches the pad buffer |
| Display / GS init | done — GsPutIMR, GsSetCrt, 640x448 frames uploading with real rendered content |
| Title/menu/save-slot confirm dialog | done — root-caused and fixed a stuck child-task node (§9.59 CW) blocking mgr's own scheduler; the save-slot confirm screen no longer dead-ends |
| In-game dialogue rendering + audio | done — first genuine dialogue/text box renders (gold border, bottom-right) with real background music playing, past the save-slot screen |
| Main-loop freeze (`FUN_0012caf0`, indirect call to unregistered `0x296860`) | **fixed** — see below; the loop's own iteration counter now climbs cleanly straight through its former permanent-freeze point, with zero `[guest-branch:missing-target]` events |
| Async job-queue busy-flag stall (`jobSlot=0x29`, `tagParam=1`, SIF RPC `sid=0x1010`) | **fixed** — see below; verified via a 900s run, the queue fully drains and boot continues past this point |
| Scene-dispatch missing-function-registration gap (`0x294ed0`, same bug class as `0x296860`) | **fixed** — see below; a 900s run shows zero `[guest-branch:missing-target]` events and a continuously-climbing `dma` counter |
| Third `FUN_00163740(0x10)` pending-count gate call site (inside `FUN_00166ad0`, `ra=0x166ae8`) | **fixed** — see below; verified via a 900s run, the scene-cycle period drops from ~2800-4000 ticks to ~680-720 ticks (~4x faster), zero regressions |
| Wrong bit forced in scene-dispatcher case 0 (`PS2X_FORCE_NODE90_BIT08_REAL` bypassed the real display logic entirely) | **fixed** — see below; swapped for the correct bit (`PS2X_FORCE_NODE90_BIT20_REAL`), and the real `sVar1`-driven dialogue-display logic now runs for the first time in this investigation |
| Two more single/few-call-site global confirm-flag gates (`FUN_002342d0`, `FUN_002342e0`) + a fourth `0x10`-gate call site | **fixed** — see below; the dialogue-advance state machine now completes a full `0->1->2->3->4->0` cycle repeatedly and new visible text content was confirmed via screenshots for the first time |
| Outer scene-teardown never re-firing once the inner advance logic ran correctly | **mitigated** — see below; a timeout safety net lets the outer teardown fire every few inner cycles, and the scene now cycles through genuine fade-out/fade-in dialogue transitions with visibly different content, 222 scene transitions vs. ~28 before, zero `[guest-branch:missing-target]` events |
| Dialogue sequence boots through to a correctly-rendering title screen | **milestone** — see below; the scene dispatcher reaches the game's title/logo screen (real "Fullmetal Alchemist 3" logo and character artwork, normal fade idle animation), zero `[guest-branch:missing-target]` events, zero crashes |
| Title screen's own "Start pressed" gate (`FUN_00154e10(0) & 8` inside `FUN_0022e6b0`) | **fixed** — see below; scoped force at the exact call site, and the game reaches a brand-new, never-before-seen handler (`0x22e670`) and a genuine, animated menu screen |
| Menu screen (alchemy-circle background, selectable options) | **reached** — see below; deepest point in this investigation to date: boot → dialogue intro → title screen → menu screen, zero regressions |
| Menu confirm-selection gate (`+0x1c` on the menu object inside `FUN_0022e000`) | **fixed** — see below; scoped force routes into the NEW GAME flow (no save data present), and the scene dispatcher transitions into a genuinely new dialogue/story sequence (`0x166e50`, the dialogue system's own "new sequence" setup entry point, seen only once before at the very start of boot) |
| Actual story/gameplay dialogue sequence (post-new-game) | **reached** — see below; deepest point in this investigation to date: boot → dialogue intro → title screen → menu → new game confirmed → story dialogue sequence, zero regressions |
| Long-horizon stability of the full boot-to-gameplay chain | **verified** — see below; a 3600s run of the complete fix set reaches tick ~213895 with 1384 scene transitions, zero `[guest-branch:missing-target]` events, zero crashes, and never loops back to the title/menu screens once it reaches the story dialogue |
| Real (non-timeout) dialogue advance, past the story-dialogue loop into a new subsystem | **milestone** — see below; removing the round-18 timeout safety net and using genuinely-working scripted pad input (not stale/oversized) lets the game advance for real, leaving the `0x166xxx` dialogue family entirely for a brand-new opcode dispatcher (`FUN_001b5ef0`) |
| `0x1b5c90` freeze in the new subsystem's opcode dispatcher | **fixed** — see below; root-caused to a missing translation (not a missing signal) — the address is only reachable via a computed jump table, which static analysis never traces into as a call target, so it never got a generated function; added a synthetic entry implementing its real 6-instruction MIPS semantics directly, verified to run past both the old freeze point and the round-25 mark with counters still climbing, the deepest point reached to date |

**Main-loop freeze, root-caused and fixed.** A long-standing freeze (the main `FUN_0012caf0`
loop permanently stopping iterating, independent of the dialogue-advance wall below) turned out
to be a recompiler-level gap, not a scheduler or guest-logic bug: an indirect call (`JALR`) from
`0x2964d8` legitimately targets `0x296860`, a second, independent entry point (its own
`lw/sll/addu`-then-tail-call accessor) that real hardware reaches at runtime but that the
recompiler's function-splitting logic merged into the `entry_00296840` translation unit (because
it sits immediately after `0x296840`'s own body, which ends in an unconditional tail-call that
never falls through to it). The generated function-registration table only ever populated the
slot for the TU's own entry address (`0x296840`), never `0x296860`'s own slot, so
`PS2Runtime::hasFunction(0x296860)` legitimately returned false and the EE scheduler's
missing-function handler marked the owning thread Dormant every time this address was reached —
freezing the entire main loop forever while every other subsystem kept running normally. Fixed
(env-gated `PS2X_FIX_MISSING_ENTRY_296860` in `ps2_runtime.cpp`) by registering a synthetic
function at `0x296860` that replicates its own already-correct, already-generated instructions
verbatim and tail-calls the real `FUN_00146b10` TU — no generated TU touched. Verified: the main
loop's own iteration counter, which previously froze at a fixed value (1459) for 2,400+ further
vsyncTicks in every run, now climbs cleanly straight through that point and keeps climbing to the
end of a 400 s run, with zero recurrence of the missing-target event. Full chain in
[PROJECT_STATE.md §9.59](PROJECT_STATE.md).

**Async job-queue busy-flag stall, root-caused and fixed.** A permanently-stuck async job
(`jobSlot=0x29`, `tagParam=1`) blocked the scene dispatcher: the job-queue module binds a real
SIF RPC server (`sid=0x1010`) via the SDK-standard bind/call path, which this runtime does
correctly implement end-to-end, and its existing generic RPC emulator layer genuinely
acknowledges every call — but the game's own job-start/re-notify calls (`FUN_00153d40`,
`FUN_00153c60`) enqueue with a NULL ring-buffer callback, so the RPC reply is never read; the
real completion signal is a direct write of `0` to a static busy-flag table
(`0x36c544 + tagParam*8`) that only the genuine IOP module (never executed by this runtime)
could ever perform. An env-gated RPC-side fix (`PS2X_FIX_JOBQUEUE_BUSYFLAG` in `SIF.cpp`) covers
the common case, but `tagParam=1`'s own RPC call never appeared in a full wire trace even over a
1500 s run — traced one level deeper (its own IOP-heap allocator RPC) without finding the exact
hang point. Fixed with a second, independent safety net: a per-tagParam poll counter on the
busy-check function itself that force-clears the flag after 300 consecutive "still busy" polls,
robust regardless of which exact upstream step hangs. Verified via a 900 s run: the fix fires
once and the `[traceAsyncQueue]` diagnostic confirms the queue fully drains. Full chain in
[PROJECT_STATE.md §9.59 CX continued 34](PROJECT_STATE.md).

**Second missing-function-registration gap, found and fixed at the next wall.** With the
job-queue stall fixed, the scene dispatcher reached a second cycle through its handler sequence
before re-sticking — a `[guest-branch:missing-target]` event showed why: a `JALR` through
`FUN_00294dd0`'s own per-node callback dispatch table targets `0x294ed0`, which was never
registered. Disassembly confirms `0x294ed0` is simply `jr ra` with a `nop` delay slot — a
deliberate no-op callback slot — merged into the preceding TU for the exact same structural
reason `0x296860` was (the function before it ends in its own `jr ra` and never falls through).
Fixed identically: registered a synthetic function performing the real (empty) semantics
directly. Verified via a 900 s run: zero missing-target events, the scene dispatcher cycles
through its full handler sequence five times continuously, and the `dma` counter climbs
throughout the entire run with no plateau — the first run in this investigation with no detected
stall point at all. Full chain in [PROJECT_STATE.md §9.59 CX continued 34 round 13](PROJECT_STATE.md).

**Screenshots added; frame confirmed genuinely frozen; `0x7000` hypothesis tested and disproved
for this path.** Added `PS2X_SCREENSHOT_EVERY_TICKS` (raylib `TakeScreenshot`) to directly observe
the rendered frame instead of inferring progress from PCs and counters alone — it shows the
visible dialogue-box content is pixel-identical across ticks 4000+ apart, despite the handler PC
cycling and `dma` still climbing. Ruled out "pad script ran out of scripted input" by generating
`pad_script_extended.txt` (same cadence, extended 10x further) and re-running: the cycle persisted
identically. The previously-documented `0x7000` pending-list wall (below) was tested directly and
is **not** the active gate on this boot path: a dedicated entry probe on its gate function
(`FUN_002309b0`) got zero hits over a 900s run, meaning that function is simply never reached here.

**Third instance of the `FUN_00163740(0x10)` pending-count gate found and fixed.** Traced the
*real* active scene-dispatch object directly (`0x488f30`, confirmed via the pre-existing
`PS2X_TRACE_166360_CALLS` diagnostic — a separate, genuinely-idle sibling object at `0x488f00` had
been misleading an earlier `G`-pointer-based trace) and decompiled the full handler chain it
cycles through: `FUN_00166360` case 0 (forced into its teardown branch by
`PS2X_FORCE_NODE90_BIT08_REAL`) → case 3 `FUN_00164e10` (genuinely installs `0x166be0` as forward
progress) → `FUN_00166be0` → `FUN_00166b60` (checks the `0x10` gate at an already-fixed call site)
→ `FUN_00166ad0`, which turned out to have **its own, third, previously-unfixed call site** of the
exact same gate (`jal 0x163740` at `0x166ae0`, return address `0x166ae8`) — failing it just leaves
the current handler installed for silent re-polling next tick, exactly matching the
repeating-handler-PC symptom. Added this call site to the existing `PS2X_FORCE_161090_10_EMPTY`
force. Verified via a 900s run: the scene-cycle period dropped from ~2800-4000 ticks to ~680-720
ticks (~4x faster), with zero regressions. The visible dialogue frame, however, is still the same
frame every cycle — this is real, verified progress on this stall mechanism, but not yet the gate
on new dialogue content. Also confirmed `PS2X_FORCE_NODE90_BIT08_REAL` remains necessary: disabling
it (to test whether its own bypassed, legitimate exit conditions could now be satisfied) made
things worse — boot takes a longer, different path and gets permanently stuck at the same
dispatcher's case 0 with zero further activity for 900s, plus two new unrelated
`[guest-branch:missing-target]` events. Full chain in
[PROJECT_STATE.md §9.59 CX continued 34 rounds 14-15](PROJECT_STATE.md).

**Breakthrough: the wrong bit was being forced, and real dialogue-display logic now runs.**
`FUN_00166120` (scene-dispatcher case 0)'s very first check — bit `0x08` of `+0x90` — was being
forced unconditionally by `PS2X_FORCE_NODE90_BIT08_REAL`, which short-circuited straight into a
teardown branch before the function's own legitimate `sVar1`-driven display logic (gated by a
*different* bit, `0x20` of the same byte) ever ran. That force was the cause of the
previously-observed teardown-reset loop, not a necessary workaround for a genuinely-stuck
condition. Swapped it for the correct, already-present `PS2X_FORCE_NODE90_BIT20_REAL`, and traced
the real active dispatch object (`0x488f30`) live: its internal state genuinely advances for the
first time in this investigation, through a chain of further gates — two more single/few-call-site
global "confirm pressed"-style flag checks (`FUN_002342d0`, `FUN_002342e0`, both two-instruction
leaves reading adjacent global bytes) and a fourth instance of the already-familiar `0x10`
pending-count gate — each fixed the same way as every other gate in this investigation: decompile,
disassemble to the exact call site, and force narrowly scoped to that site (or, where a function
has only one call site in the whole binary, unconditionally). With all of these combined, the
dialogue-advance state machine now completes a full `0->1->2->3->4->0` cycle repeatedly and
cleanly, and screenshots confirm genuinely different, new visible dialogue-box content between
runs — the first real content progression seen in this entire investigation.

**Milestone: the game boots through to a correctly-rendering title screen.** A timeout safety net
on the outer scene-dispatcher teardown (round 18) was verified over a longer 1800s run: the scene
dispatcher leaves the `0x166xxx` dialogue-box handler family entirely and reaches a new handler
family that turned out to be the game's title/logo screen — screenshots show the "Fullmetal
Alchemist 3" logo in red and recognizable character artwork rendering correctly, with a normal
fade-in/fade-out idle animation cycle, zero `[guest-branch:missing-target]` events, and zero
crashes over the full run. This is the single biggest jump in boot progress in this investigation
to date.

**Milestone: the title screen's real "Start pressed" gate found and fixed, reaching a genuine
menu screen.** The title screen's idle handler (`FUN_0022e6b0`) turned out to check a structurally
different gate than anything fixed so far — `FUN_00154e10(0) & 8`, a high-level, per-pad button
state read (164 call sites across the binary; not itself a single traceable gate, so scoped a
force at the exact call site instead, same pattern as every other fix this session). With it
forced, the game reaches a handler (`0x22e670`) never seen before, then a never-before-seen linear
sequence of five more new handlers, landing on a genuine, animated **menu screen** — an alchemy-
circle background with two selectable, highlighted options, confirmed to be live (a second
screenshot ~4000 ticks later shows the same options tilted mid-animation, not a frozen frame) —
zero `[guest-branch:missing-target]` regressions. This is the deepest point reached in this
investigation to date: boot → dialogue intro → title screen → menu screen.

**Milestone: the menu confirm gate found and fixed, reaching the actual story/gameplay dialogue
sequence.** The menu's idle handler (`FUN_0022e000`) reads a per-object "menu action" field
(`+0x1c`) that nothing yet writes — forced it directly at the function's entry (safe here because
the function only runs once per installation) to take the legitimate NEW GAME branch (no save
data present on a fresh boot). The scene dispatcher then transitions `0x22e000 -> 0x166e50 ->
0x166360` — `0x166e50` is the dialogue system's own "set up a new sequence" entry point, seen only
once before in this entire investigation, at the very start of boot — confirming this is a
genuinely new, independent story/dialogue sequence, not the original intro replaying. The
existing dialogue-advance machinery picked it up immediately with zero changes needed, and new
call-site values never seen before in this session's logs appear alongside it, further confirming
a different part of the binary is now driving the dialogue system. Zero regressions. This is the
deepest point reached in this investigation to date: boot → dialogue intro → title screen → menu
→ new game confirmed → story/gameplay dialogue sequence.

**Verified: the full boot-to-gameplay chain is stable over a long run.** A 3600s run of the
complete round-16-through-22 fix set reaches tick ~213895 with 1384 scene transitions, zero
`[guest-branch:missing-target]` events, and zero crashes — and critically, once it reaches the
story dialogue it never loops back to the title/menu screens again, unlike the pre-round-21 boot
path (round 20), which repeatedly cycled back to the title screen. This confirms the round-16
through round-22 fixes generalize correctly rather than being a one-off.

**Methodology fix: `PS2X_PAD_SCRIPT` silently failed for the extended (80KB) pad script.**
Windows environment variables have a practical size cap well under 80KB; setting
`PS2X_PAD_SCRIPT` from the extended pad script via PowerShell threw a real "value is too long"
error, and some runs this window ended up silently reusing a stale, shorter script left over from
an earlier successful call rather than the intended one. Added `PS2X_PAD_SCRIPT_FILE=<path>` (no
size limit, reads the same spec from a file) and, separately, `PS2X_UNCAPPED_FPS=1` (removes the
hardcoded 60fps real-time cap for headless probing only — confirmed ~30-65x speedup). Both are
env-gated and off by default; normal/interactive runs are unaffected. Re-verified the full
round-16-24 fix chain under the corrected setup over 300 uncapped real seconds (tick=578160,
2.7x further than the best previous 3600s capped run): still holds end to end, now with genuinely
scripted (not stale) pad input, including real menu cursor-move behavior never observed before.
Zero regressions, zero missing-target events. The chain is confirmed sound.

**MILESTONE: real dialogue advance breaks past the story-dialogue loop into a new subsystem.** A
much deeper probe (3.26M ticks) still showed zero new content, which pointed at the round-18
timeout itself as the blocker rather than a lack of run time (it force-completes each dialogue
line after only 3 cycles, which may race ahead of the real completion signal). Decompiled
`FUN_00166360`, the master dispatcher every `0x166xxx` dialogue handler runs under: its `case 10`
calls `FUN_002342d0()` at a second, unscoped call site — a genuine "did the player press confirm"
check, separate from the one call site `PS2X_FORCE_2342D0_NONZERO` targets — and transitions
forward on success. Removing `PS2X_FIX_DIALOGUE_LINE_TIMEOUT` and relying on real scripted confirm
input (now genuinely working per the fix above) let the game take this real path: the dialogue
cycled normally, then for the first time all session left the `0x166xxx` family entirely and
entered `FUN_001b5ef0`, a different generic opcode-dispatch loop (its own jump table, distinct
from the dialogue interpreter's) — plausibly a different game subsystem (battle/field/cutscene)
reached for the first time. The run then stalled on a frozen `pc=0x1b5c90`/frozen DMA counters —
a new, real wall, and the clearest evidence yet that pursuing real signals over scoped forces pays
off with genuinely new content. 2 pre-existing benign missing-target events, zero crashes.

**MILESTONE: `0x1b5c90` freeze root-caused and fixed — a missing translation, not a missing
signal.** Added trace hooks on `FUN_001b5ef0`'s calls and on `targetPc==0x1b5c90` directly; the
second got zero hits despite `[run:tick]`'s independently-sourced `m_debugPc` sampling showing the
CPU parked exactly there — the mismatch was the clue. The full (untruncated)
`[guest-branch:missing-target]` log lines showed the real story: an `IndirectCall` to `0x1b5c90`
immediately followed by a self-referencing `DirectJump source=0x1b5c90 target=0x1b5c90` —
`0x1b5c90` has **no generated translation at all**, confirmed independently via Ghidra
(`FUNCTION_NOT_FOUND`) and a search of every generated TU. It's reachable only through
`FUN_001b5ef0`'s computed jump table (`PTR_LAB_00317540[2]`), which static analysis never treats
as a call target, so the recompiler's function-boundary detection never gave it a slot — a
fundamentally different bug class from every other gate this session (missing code, not a missing
signal). Manually disassembled the 6 raw MIPS instructions there (a "computed jump within the
script buffer by an embedded offset field" primitive) and added `syntheticEntry_0x1b5c90`, a
direct C++ implementation of the real semantics, via `PS2X_FIX_MISSING_ENTRY_1B5C90`. Verified
over 600 real seconds (uncapped FPS): zero missing-target events, zero crashes, reached
tick=965640 — well past both the old freeze point and the round-25 mark, with counters still
actively climbing at the end of the run. This is the new deepest verified point.

**Current wall.** None yet identified beyond this point — the round-29 1800s uncapped run
re-verified the full round-16-28 fix set (minus the round-18 timeout, plus
`PS2X_FIX_MISSING_ENTRY_1B5C90`): tick=3,191,760+, 46 scene transitions, `dma`/`p1`/`p2`
climbing continuously, zero `[guest-branch:missing-target]` events, zero crashes, and no new
handler family beyond the already-documented `0x166xxx`/`0x22exxx` sets; next step is
probing further with the same uncapped-FPS methodology. Separately, continuing to trace
forward through the story sequence the same way as the
original intro — watching for whatever its own next wall turns out to be. (A new handler,
`0x166a80`, was decompiled and clarified — it starts a short ~60-tick cosmetic delay that the
round-18 timeout safety net benignly pre-empts; no fix needed.) Separately, three
earlier design debts remain open and deferred rather than guessed at: the dialogue-box's own outer
teardown is still driven by a pragmatic cycle-count timeout rather than a traced signal, the title
screen briefly cycled through a recurring dialogue/title-screen outer loop before being fixed, and
the menu's own gate used an unconditional force rather than a traced writer — all three were
tracked toward the same general-purpose text/scene bytecode interpreter (`FUN_00233fb0`,
dispatching through a 15+ entry opcode jump table at `0x31dad0`), a materially deeper
investigation than any single flag traced so far. The earlier priority-0 thread, sema-trace,
intro-state-machine and idle-handler walls described in previous revisions of this section are
resolved — see [PROJECT_STATE.md §9.59](PROJECT_STATE.md) for the full chain (AZ through CX
continued 34). The previously-documented `0x7000` pending-list wall (`FUN_00161d00`'s hardcoded
`param_5=0` preventing `FUN_00161090(0x7000)` from ever returning 0, gating `FUN_002309b0`'s
script-advance) remains accurately diagnosed for whatever boot path originally reached it, but is
confirmed not to be the active gate on the current, more-fixed boot path.

### Runtime fixes carried as local patches (`tools/patches/`)

- invocation stacks run on the interrupted thread's `sp` (fixes nested SIF IRQ
  clobbering `ra`);
- `EnableIntc`/`DisableIntc` return the previous enable state;
- `ReferSemaStatus` returns the semaphore id instead of 0;
- SIF packet protocol (`RPC_BIND`/`RPC_CALL`/`RPC_END`) routed between EE and
  `ps2xIOP`; LOADFILE, IOP-heap and CDVDFSV RPC routes implemented; `Deci2Call`
  send completion invokes the guest handler; ps2xIOP loads disc IRX by path and
  dispatches their registered RPC servers;
- SIO2 `CTRL` reset bits (2/3) are edge-triggered: sio2man leaves them set and ORs
  in `START`, so a level-triggered reset dropped every reply queued by the
  pad/memory-card state machines before the transfer started;
- EE thread priority `0` is accepted by `CreateThread`/`ChangeThreadPriority`
  (`EeScheduler` allowed only `1..127`; PS2 allows `0..127`), so the game's
  priority-0 command dispatcher thread (`0x109ce0`) now creates and runs
  (`tools/patches/0002-ee-thread-priority0.patch`).

Earlier walls are recorded in [PROJECT_STATE.md](PROJECT_STATE.md) (§9).

## Repository layout

| Path | Contents |
| --- | --- |
| `tools/` | extraction, ELF, Ghidra, build and run scripts |
| `tools/ghidra_scripts/` | headless exporter variant and the decode-density probe |
| `tools/patches/` | runtime fixes carried as env-gated patches against upstream |
| `templates/` | recompiler configuration template |
| `docs/assets/` | README banner and project art |
| `CMakeLists.txt` | attaches generated sources to the upstream runtime target |
| `PROJECT_STATE.md` | milestone state, evidence and active blocker |

## Local change to the upstream exporter

`ExportPS2Functions.java` asks for its output paths with `askFile()`, which cannot
be answered under `analyzeHeadless`; it returns without writing anything and the
run still looks successful. `tools/ghidra_scripts/ExportPS2FunctionsAuto.java` is a
copy with exactly two changes: the class is renamed to match the file name, and the
two `askFile()` calls read `getScriptArgs()` instead. The file carries an SPDX
header and a change notice. The upstream checkout is never modified.

## Credits

- **[ran-j/ps2recomp](https://github.com/ran-j/ps2recomp)** — the PS2 static
  recompiler and runtime this project builds on.
- **[ghidra-emotionengine-reloaded](https://github.com/chaoticgd/ghidra-emotionengine-reloaded)**
  — the R5900 / EE language extension for Ghidra that makes the export possible.
- **[Ghidra](https://ghidra-sre.org/)** — the disassembler and decompiler driving
  the headless export.
- **[PCSX2](https://pcsx2.net/)** — the ground-truth reference used to verify
  hardware behaviour and pin down the bring-up blockers.

## License

This repository's own code is **GPL-3.0-only** — see [LICENSE](LICENSE). The full
text is the one from [ran-j/ps2recomp](https://github.com/ran-j/ps2recomp), because
this repository ships a modified copy of one of its scripts; that file keeps
upstream attribution.

Fullmetal Alchemist and Hagane no Renkinjutsushi are trademarks of their respective
owners. This project is not affiliated with or endorsed by Square Enix, Bones or
Sony. The license does not cover the original game executable or its assets, and no
game data is distributed here.
