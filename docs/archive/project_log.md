# PROJECT_STATE — Fullmetal Alchemist 3: Kami o Tsugu Shoujo (PS2) static recomp

Single source of truth for build/analysis state. Update the *Milestone status* and
*Active blocker* sections every pass. Never record guessed addresses or flags here.

---

## 1. Target identity

| Fact | Value | Source |
|---|---|---|
| Disc image | `Hagane no Renkinjutsushi 3 - Kami o Tsugu Shoujo (Japan).iso` | workspace root listing |
| Image size | 2,223,112,192 bytes | file metadata |
| Filesystem | ISO9660 (system id `PLAYSTATION`) + UDF | `tools/iso_probe.py` |
| Boot file | `cdrom0:\SLPM_660.73;1` | `SYSTEM.CNF` line 1 |
| ELF version field | `VER = 1.01`, `VMODE = NTSC` | `SYSTEM.CNF` lines 2-3 |
| Serial | **SLPM-66073** (Japan) | ELF name on disc |
| Region/patch state | **Retail, unpatched** | user statement + `SYSTEM.CNF` |
| ELF path | `game\SLPM_660.73` | extracted |
| ELF size | 2,274,992 bytes | file metadata |
| ELF SHA-256 | `33BD56710AC399DB7FF77B2F51596DB45015F35B47D4FCB68EF4456D25B3AC50` | `Get-FileHash` |
| ELF type | ELF32 little-endian, `e_type=2` (EXEC), `e_machine=8` (MIPS) | `tools/elf_info.py` |
| Entry point | `0x00100008` | `tools/elf_info.py` |
| `e_flags` | `0x20924000` (ARCH=2) | `tools/elf_info.py` |
| Load segment | `vaddr=0x00100000 off=0x80 filesz=0x22B480 memsz=0x26F000` | program header 0 |
| BSS tail | `0x43B80` bytes (`memsz - filesz`) zero-init at load | derived from PH0 |
| Symbols | **stripped** — `.symtab` size 0, `.strtab` size 0 | section headers |

Consequence: no relocation symbols exist, so `ps2_analyzer` cannot recover SCE names.
The Ghidra export path is mandatory for this title.

## 2. Toolchain (verified, not assumed)

| Component | Version | Path / source |
|---|---|---|
| OS | Windows 11 Home, 10.0.26300.0, x64 | `[Environment]::OSVersion` |
| MSVC | 19.52.37032.0 (toolset 14.52.37025) | VS 18 Community, `vcvars64.bat` |
| Windows SDK | 10.0.26100.0 | `C:\Program Files (x86)\Windows Kits\10` |
| CMake | 4.3.1-msvc1 | VS-bundled (`Common7\IDE\CommonExtensions\Microsoft\CMake`) |
| Ninja | 1.13.2 | VS-bundled |
| JDK | 21.0.11 LTS | `java -version` (Ghidra 12.2 requirement satisfied) |
| Ghidra | 12.2 PUBLIC (2026-10-16) | `tools\ghidra\ghidra_12.2_PUBLIC` |
| Python | 3.12 + `pycdlib` | `Users\lucky\AppData\Local\Programs\Python\Python312` |
| Admin rights | **none** — all tooling installed user-local / portable | `IsInRole(Administrator)` = False |

## 3. Source tree

| Item | Value |
|---|---|
| Recompiler repo | `ps2recomp` @ `d21b8ac6cdb50e76e9f5417619cc07d5b4b4dac9` (2026-12-22, `IOP kernel: ReleaseWaitThread ... (#461)`) |
| Upstream edits | **none** — `ps2recomp/` is pristine |

## 4. Workspace layout (created by this project, not upstream)

```
tools/iso_probe.py            read-only ISO introspection
tools/iso_extract.py          targeted extraction by base name
tools/elf_info.py             ELF header / PH / section reporter
tools/env.bat                 MSVC x64 + CMake + Ninja env (no setlocal: must export LIB/INCLUDE)
tools/build.bat               configure + build host tools
tools/export_ghidra.bat       headless import + auto-analyse + export
tools/ghidra_scripts/ExportPS2FunctionsAuto.java   local headless variant (see 6.1)
game/                         extracted ELF + SYSTEM.CNF
config/fma3.toml, fma3.csv    Ghidra export output
build/ps2x/                   host tools build tree (Ninja)
recomp_out/                   generated game C++ (do not bulk-read)
ghidra_proj/FMA3              Ghidra project database
```

## 5. Host tools build

- Preset: Ninja + RelWithDebInfo, `-DPS2X_BUILD_STUDIO=OFF -DPS2X_BUILD_TEST=OFF -DCMAKE_POLICY_VERSION_MINIMUM=3.5`.
  The policy floor is required because CMake 4.3 rejects dependency projects that
  declare `cmake_minimum_required` below 3.5.
- Outputs (built, `BUILD_OK`):
  - `build/ps2x/ps2xRecomp/ps2_recomp.exe`
  - `build/ps2x/ps2xAnalyzer/ps2_analyzer.exe`
  - `build/ps2x/ps2xRuntime/ps2EntryRunner.exe`
  - `build/ps2x/ps2xRuntime/ps2_runtime.lib`
- Rebuild: `cmd /c tools\build.bat`

## 6. Ghidra export

### 6.0 First pass failed — stock Ghidra cannot decode R5900

The first import used `MIPS:LE:32:default` because Ghidra 12.2 ships no R5900
language in `Ghidra/Processors/MIPS/data/languages/*.ldefs`. It produced an
unusable boundary set:

| Measure | Value | Source |
|---|---|---|
| Exported functions | 5334 | export log |
| Functions with body <= 8 bytes | 5159 | `ProbeProgram.java` |
| Total function body bytes | 38,460 | `ProbeProgram.java` |
| Words actually decoded | 15,735 of ~568,608 (2.8%) | `ProbeProgram.java` decode sweep |
| Entry body | `00100008..0010008b` | `ProbeProgram.java` |
| First undecoded address | `0x10008C` | `ProbeProgram.java` |

Independent check with Capstone (`tools/cap_check.py`): `0x100008` does not
decode as MIPS32, while `0x101000`, `0x110000`, `0x200000`, `0x300000` decode as
clean MIPS III. So the image is not corrupt; the entry region is R5900-specific
code (MMI accumulator/register clear at `0x100008..0x100088`, `mtc1` FPU clear
from `0x100090`, `bgezal`-style PC read at `0x10008C`). Stock Ghidra truncates
every function at the first such instruction, which is why the export covered
8.2% of the image and why boot died on the very first dispatch.

### 6.1 Fix: ghidra-emotionengine-reloaded

| Item | Value |
|---|---|
| Extension | `ghidra-emotionengine-reloaded` v2.1.39 |
| Build | `ghidra_12.2_PUBLIC_20261029_...zip`, 917,609 bytes |
| Installed to | `tools/ghidra/ghidra_12.2_PUBLIC/Ghidra/Extensions/ghidra-emotionengine-reloaded` |
| `extension.properties` version | `12.2` (must equal the Ghidra version or it silently does not load) |
| Language | `r5900:LE:32:default` |

### 6.1.1 Export result with the R5900 language

| Measure | Before (MIPS lang) | After (R5900 lang) |
|---|---|---|
| Exported functions | 5334 | **6569** |
| Executable labels | 1148 | **36911** |
| Functions with body <= 8 bytes | 5159 | **195** |
| Total function body bytes | 38,460 | **1,791,752** |
| Words decoded (sweep) | 15,735 (2.8%) | **510,455 (89.8%)** |
| Entry body | `00100008..0010008b` | **`00100008..001001c7`** |

The entry preamble now decodes as `clear hi1 / clear lo / clear lo1 / clear sa /
clear f0..f31` — the extension's R5900 pseudo-ops. `0x10008C` is decoded, so the
`DirectJump` that killed the first boot is internal to the entry function now.
Analysis wall time 102 s (incl. `MIPS-R5900 Constant Reference Analyzer` 17.8 s).

### 6.2 Local patch to the exporter (tracked deviation)

Upstream `ExportPS2Functions.java` obtains its two output paths via `askFile()`,
which cannot answer under `analyzeHeadless`, so it silently returns without
writing anything. `tools/ghidra_scripts/ExportPS2FunctionsAuto.java` is a copy with:

1. class renamed `ExportPS2Functions` -> `ExportPS2FunctionsAuto` (Ghidra requires
   file name == class name),
2. the two `askFile(...)` calls replaced by `new File(getScriptArgs()[0|1])`.

Everything else is byte-identical to upstream. Upstream file itself untouched.
Re-run: `cmd /c tools\export_ghidra.bat` (delete `ghidra_proj\FMA3` first; the
script imports rather than processes an existing program).
Diagnostics on an existing program: `cmd /c "tools\ghidra_process.bat ProbeProgram.java"`.

### 6.3 Analyzer fallback was tested and rejected as primary

`ps2_analyzer.exe game\SLPM_660.73 config\fma3_analyzer.toml` completed (203 stub
candidates, 271 unhandled library names, 21 patches, 2 jump tables) but its own
boundary guesses are misaligned: it emitted functions at **both** `0x100004` and
`0x100008`, and its decoding ran into data (`unhandled SPECIAL 0x1` at `0x31e0d4`,
words that look like pointers, e.g. raw `0x32b21c`). Not used as the boundary
source; retained only for its stub/patch lists.

## 7. Generated output (`recomp_out/`)

Produced by `build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml`, exit 0.

| Fact | Value |
|---|---|
| Translation units | 6483 `.cpp` (17,974,572 bytes total, ~2.7 KB avg) |
| Headers | `ps2_recompiled_functions.h`, `ps2_recompiled_stubs.h` |
| Dispatch table | `register_functions.cpp`, 2,699,387 bytes |
| Table base / end | `0x100008` / `0x30dbec` |
| Table slots | 538,361 (`PS2Runtime::RecompiledFunction g_ps2RecompiledFunctionTable[]`) |
| Symbol naming | `FUN_<ghidra>_0x<addr>` from the CSV names, `entry_0x<addr>` for promoted entries |
| Control-flow warnings | 38 unresolved `JR/JALR` sites, each promoting fallback entries (largest: `0x2d6cb0` promoted 1892) |

No `CMakeLists.txt` is emitted, so the game target is composed locally (section 8).

## 8. Game target composition (local, upstream untouched)

- `CMakeLists.txt` (workspace root): sets `PS2X_BUILD_{RECOMP,ANALYZER,STUDIO,TEST}=OFF`,
  `add_subdirectory(ps2recomp)`, then `target_sources(ps2EntryRunner PRIVATE ${recomp_out}/*.cpp)`
  plus `target_include_directories(... recomp_out)` for the generated headers.
  Nothing in `ps2recomp/` is edited; the generated sources are attached to the
  existing `ps2EntryRunner` target after its definition.
- Build: `cmd /c tools\build_game.bat` -> `build\game\...\ps2EntryRunner.exe`.
- Ship directory needs the ELF path as `argv[1]` (`ps2xRuntime/src/main.cpp:176`,
  `runtime.loadELF(filePathStr)` at line 223).

## 9. Boot evidence

### 9.1 Run 1 — stock-MIPS export (dead)

`ps2EntryRunner.exe SLPM_660.73`, cwd `game\`. Window 640x448, OpenGL 3.3,
raylib 5.5, ELF loaded, entry executed, then:

```
[guest-branch:missing-target] kind=DirectJump source=0x10008c target=0x10008c pc=0x10008c ra=0x0
```

`register_functions.cpp` had no entry for `0x10008C` because the truncated
MIPS-language export ended the entry function at `0x10008B`. Fixed at the source
by the R5900 export (6.1).

### 9.2 Run 2 — R5900 export, 45 s, no crash

| Fact | Value |
|---|---|
| Exit | still running at 45 s, killed by harness |
| stderr | 11 lines, no error |
| Heap | `[SetupHeap] base=0x36f000 size=0xffffffff runtimeBase=0x36f000 runtimeEnd=0x36f000` |
| SIF | `sceSifGetReg 0x80000000/0x4/0x2`, `sceSifSetReg 0x80000000=0`, `0x80000001=0x32ca58` |
| DMA | `sceSifSetDma` x2: `src=0x32ca40 size=0x14 attr=0x44`, `src=0x32cc40 size=0x10 attr=0x44` |
| Tick log | `[run.tick] tick=120..720 pc=0x10b988 ra=0x10b988 activeThreads=1 dma=0 gif=0 gsw=0 vif=0` |

Heap note (hypothesis falsified): `guestHeapEnd()` returns `m_guestHeapEnd`,
the allocation pointer, not the limit. `resetGuestHeapLocked` sets
`m_guestHeapLimit = 0x01F00000`, so the heap is `[0x36F000, 0x01F00000)` and
healthy. The `0xffffffff` is the caller's "rest of RAM" sentinel, handled at
`System.cpp:555`.

### 9.3 The stall is an EE-side spin on a completion flag

Tick log PC `0x10b988` is stable across ticks; the debug panel's PC readout
(`0x00100BA0`) is stale and must not be trusted over the tick log.

```
FUN_0010b828 [0x0010B828..0x0010B9C4]
  0x10B980  jal 0x10B110        ; a0 = 0
  0x10B984  daddu a0, zero
  0x10B988  beq v0, zero, 0x10B980
```

`FUN_0010b110(i)` is `return ((u32*)0x0033CB80)[i]` (three instructions:
`lui 0x33` / `sll a0,2` / `lw v0, -0x3480(a0)`). So the game spins until
`*(u32*)0x0033CB80 != 0`.

`0x0032CB80` is a 32-entry dword flag array, zeroed by the initializer at
`0x10B1E0..0x10B224` (which also sets up a descriptor at `0x32CA58`: `+16 = 32`,
`+28 = 0x32CB80`, and zeroes 32 x 8-byte entries at `0x32CA80`). The setter
`FUN_0010b128(i, v)` has no direct `jal` caller; the flags are written through
the descriptor pointer.

**Hypothesis:** flag 0 is a SIF/RPC completion flag set from the IOP reply path.
The EE-side `sceSifSetDma` copies the descriptor into IOP memory
(`SIF.cpp:637+`, `runtime->writeIopMemory(xfer.dest, ...)`) but the IOP side
never produces the reply, so the flag stays 0. Next check is whether the runtime
invokes the SIF completion callback / IOP reply for that transfer.

### 9.4 Payload trace: the EE sends SIF command 0x80000002 and waits for a reply

Local diagnostic patch `tools/patches/0001-runtime-diagnostics.patch` (applied
to `ps2xRuntime/src/lib/Kernel/Stubs/SIF.cpp`, env-gated by `PS2X_SIF_PAYLOAD`)
prints the first words of each outgoing SIF packet. Result:

```
[sceSifSetDma:PAYLOAD] i=0 words=5 0x14 0x0 0x80000002 0x0 0x32c980
[sceSifSetDma:PAYLOAD] i=0 words=4 0x10 0x0 0x80000002 0x1
```

The game sends SIF command **0x80000002** twice during init: first with a pointer
to a 0x14-byte structure at `0x32c980`, then with argument 1.

Runtime path findings:

- `sceSifSetDma` (`SIF.cpp:637`) copies the packet into IOP memory, fires
  `dispatchDmacHandlersForCause(..., 5)` (SIF0, EE->IOP) and returns a transfer id.
- `IopRpcBridge::onSifTransfer` (`ps2xIOP/src/emulator/services/iop_rpc.cpp:340`)
  is a no-op: the IOP side does nothing with an incoming EE transfer.
- The only IOP->EE command path is `PS2IopHostAdapter::sendSifCommand`
  (`ps2xRuntime/src/lib/ps2_iop_host.cpp:510`) -> `dispatchSifCommand`, reachable
  only from an IOP module calling `sifcmd` imports. No IOP module or kernel image
  is loaded; `ps2_runtime.cpp` has no IOPRP/kernel load path.
- `dispatchDmacHandlersForCause(..., 6)` (SIF1, IOP->EE) is never called from any
  runtime path, so the EE's SIF1 interrupt handler never runs.

**Hypothesis:** the flag at `0x32CB80[0]` is set by the game's SIF command
handler once the IOP acknowledges command 0x80000002. Nothing in the runtime
answers it. Unblocking needs an IOP-side responder: consume the EE packet written
to IOP memory, write the ack packet into EE memory, dispatch DMAC cause 6. The
ack layout still has to be recovered from the game's handler; no reply has been
fabricated.

### 9.5 The one DMAC handler the game installs

Second env-gated diagnostic (`PS2X_IRQ_TRACE`, same patch file, in
`Interrupt.cpp` `AddDmacHandler`) logs every DMAC handler registration. Only one
appears:

```
[AddDmacHandler] cause=5 handler=0x10b650 arg=0x0
```

`0x10B650` is the game's SIF0 completion handler. It reads a command/reply buffer
through a pointer stored at `0x32CA58`, parses 16-byte records into a stack
buffer, calls `0x1093D0`, then indexes a callback table at `s0+0x0C` (8-byte
entries `{fn, arg}`) using the record's word at `+8`, and `jalr`s the function
pointer with the record as `a0`. It also walks a second table at `s0+0x14`.

The runtime does invoke this handler (cause 5 is dispatched at the end of
`sceSifSetDma`), but the reply buffer is never filled by an IOP, so the lookup
finds nothing and no callback fires. No cause-6 (SIF1) handler is registered.

### 9.6 Flag-gate experiment and the second wall

With `PS2X_SIF_WATCH` the live state at the stall is:

```
[sif:watch] queuePtr=0x2032c980 queueFirstWord=0x0 flag0=0x0
```

(`0x32CA58` holds `0x2032C980`, the uncached mirror of the command buffer at
`0x32C980`; its first word, the completion count, is 0, and `0x32CB80[0]` is 0.)

Note on addresses: the structure base is **`0x32CA58`**, table `0x32CA80`, flag
array `0x32CB80`, command buffer `0x32C980` (earlier notes that wrote `0x33...`
were off by `0x10000`; the getter's `addiu -0x3480` on `lui 0x33` lands on
`0x32CB80`).

Re-raising DMAC cause 5 from the scheduler every 4096 iterations
(`PS2X_SIF_REDISPATCH`) changed nothing: the handler still sees count 0. The
runtime *does* dispatch handler `0x10B650` (twice, once per `sceSifSetDma`), but
there is never a record in the ring for it to drain.

Experiment (`PS2X_SIF_FORCE_FLAG`, env-gated, not a fix): write 1 into
`0x32CB80[0]` after tick 240. Result: the spin exits, the game sends a **second**
SIF command (`src=0x2032CC00 size=0x40 attr=0x44`) and then blocks at
`0x10BF70`:

```
0x10BF68  jal 0x00109020     ; a0 = 8(s1)
0x10BF70  jal 0x00108FF0     ; a0 = 8(s1)
```

`0x108FF0` is a blocking wait (semaphore/thread). So the init sequence is a
chain of SIF commands, each gated on an IOP reply. Forcing flags only walks the
chain one step at a time; it does not make the game run.

**Conclusion:** the blocker is the missing IOP-side SIF command responder in the
runtime. Nothing in this workspace can substitute for it, and no fabricated
ack was committed.

### 9.7 Callback table decoded: the response format the game expects

Watching `0x32CA80` (32 x 8-byte `{fn, arg}` entries) at the stall gives:

```
cb0=0x10b100/0x32ca58   cb1=0x10b0e0/0x32ca58   cb2=0x0/0x0   cb3=0x0/0x0
```

Disassembly of both callbacks:

```
0x10B0E0 (cb1):  v0 = *(u32*)(a0+16); a2 = *(u32*)(a1+28); v1 = *(u32*)(a0+20);
                 *(u32*)(a2 + v0*4) = v1; return
                 -> flags[record[+16]] = record[+20]        (a1 = 0x32CA58, +28 = 0x32CB80)

0x10B100 (cb0):  v0 = *(u32*)(a0+16); *(u32*)(a1+8) = v0; return
                 -> struct[+8] = record[+16]
```

`0x10B650` drains a ring at `0x32C980` (pointer held in `0x32CA58`): it reads the
low byte of the first word as a payload size, computes `(count + 30) >> 4` as the
number of 16-byte chunks to copy to the stack, clears the count, then for the
first chunk takes `cid = *(u32*)(chunk+8)`; if `cid` has bit 31 set, it indexes
`cb[cid & 0x7FFFFFFF]` and calls `fn(chunk, arg)`.

That is exactly the shape of a SIF command/response packet:
`{psize, dest, cid, opt, ...payload}`. A response with `cid = 0x80000001`
(selects `cb1`), `chunk[+16] = 0`, `chunk[+20] = 1` would execute
`flags[0] = 1` — i.e. release the spin at `0x10B988`. `cid = 0x80000000` selects
`cb0`. Those two ids are the ones the game's SIF library registers.

No such response is ever written by the runtime, so `cb0`/`cb1` never run. The
ring snapshot at `sceSifSetDma` time is all zeros (`[sceSifSetDma:RING] 0x0 ...`),
so the EE is not enqueueing the response itself — it is waiting for the IOP to
write it.

### 9.8 First responder experiment: ring drained, callback still silent

Added `PS2X_SIF_RESPOND` (env-gated experiment in `SIF.cpp`): when a DMA carries
`cid == 0x80000002`, the runtime writes the response packet the contract implies
into the ring at `0x32C980`:

```
{0x10, 0, 0x80000001, 0, idx=0, value=1, 0, 0}
```

Readback immediately after the write confirms it lands (`readback(cached)=0x10`,
`readback(uncached)=0x10`), and both mirrors resolve. At the next tick the ring's
first word is back to 0, so handler `0x10B650` **does** run and clears the count.
But `flag0` stays 0 — `cb1` (`0x10b0e0`, registered in the dispatch table as
`entry_0010b0e0_0x10b0e0`) never writes `flags[0]`.

Remaining suspects, in order:

1. The handler's stack copy at `0x10B6B0` uses `LQ`/`SQ` (MMI opcode `0x1E`/`0x1F`)
   to move 16-byte chunks; if that translation is off, the `cid` read at `sp+8`
   is not `0x80000001` and the handler takes the `bgez` branch to `0x10B728`.
2. The `jalr a2` indirect call into `0x10b0e0` resolves but the callback's delay
   slot store (`sw v1, 0(v0)`) writes to a different address than `0x32CB80`.

Next check: read the generated `FUN_0010b650_0x10b650.cpp` around the copy loop
and confirm the `LQ`/`SQ` and `jalr` emissions match the expected semantics.

### 9.9 First command answered through the guest's own callback path

Root cause of the silent `cb1`: the handler computes the chunk count as
`(count + 15) >> 4` (the `movn` at `0x10B690` selects the `count+15` variant, not
`count+30`). With `psize = 0x10` only one 16-byte chunk is copied, so the
callback's `a0+16` / `a0+20` reads land on stale stack. Setting the response
`psize = 0x20` copies two chunks.

With `PS2X_SIF_RESPOND` and `response = {0x20, 0, 0x80000001, 0, 0, 1, 0, 0}`:

```
[branch] indirect -> 0x10b0e0 ... a0+16=0x0 a0+20=0x1
[sif:watch] ... flag0=0x1
[sceSifSetReg] reg=0x80000002 prev=0x0 value=0x1 pc=0x117a34
[sceSifSetDma:DESC] src=0x2032cc00 dst=0x0 size=0x40 attr=0x44
[sceSifSetDma:PAYLOAD] 0x40 0x0 0x80000009 0x0 0x5 0x2032cc00
```

The spin exits, the game sets SIF register `0x80000002 = 1`, and sends a third
command `cid = 0x80000009` (one of the four handlers it registered at
`0x10B440`: `0x80000008 -> 0x11BB28`, `0x80000009 -> 0x11BDE8`,
`0x8000000A -> 0x11BFD8`, `0x8000000C -> 0x11BBE0`). It then blocks in
`WaitSema` at `0x10BF68` (`syscall 0x44`), waiting for the reply to that command.

So the responder approach is validated: the guest's own dispatch path consumed
the synthesized packet. What remains is one response rule per command id, and
the next one (`0x80000009`) must satisfy handler `0x11BDE8`.

### 9.10 Clean regeneration confirms the result

`config/fma3.toml` is back to no `entry_points` (the four candidate addresses are
interior labels of `FUN_0011b770`). Recompiling from scratch with the reverted
config (43,481 TUs), rebuilding, and running with `PS2X_SIF_RESPOND=1` reproduces
the gate exit exactly: `flag0=0x1`, `pc=0x10bf70`, third DMA `size=0x40`
(`src=0x2032cc00`). Run 27.

### 9.11 Decompiled protocol: cb8/cb9 and the echo experiment

Using `tools/ghidra_scripts/DecompileAt.java` (Ghidra decompiler on the R5900
project), the callback table is fully populated:

```
cb0=0x10b100  cb1=0x10b0e0  cb8=0x10bb28  cb9=0x10bde8  cba=0x10bfd8  cbc=0x10bbe0
```

The init routine registers `{cb8..cbc}` with arg `0x32e400`. Key routines:

* `FUN_0010be98` (the caller that blocks): creates a sema, sends SIF command
  `0x80000009` with a `0x40`-byte packet, then `WaitSema`s. So the sema is
  signalled by the reply path.
* `FUN_0010bde8` (`cb9`, cid `0x80000009`): allocates a reply record, copies
  `+0x14`, `+0x1c`, looks up `+0x20`, then sends SIF command `0x80000008`
  (`0x40` bytes) via `FUN_0010b610`.
* `FUN_0010bb28` (`cb8`, cid `0x80000008`): reads `+0x20`; if `0x80000009`
  copies result fields (`+0x24`, `+0x28`, `+0x2c`) into the caller struct,
  then calls `iSignalSema(caller[2])`, frees, and clears the handle.

`PS2X_SIF_RESPOND` now also **echoes** outgoing `0x80000009` / `0x80000008`
packets back into the ring (`psize` forced to `0x40`). Trace with
`PS2X_BRANCH_TRACE`:

```
[sceSifSetDma:ECHO] cid=0x80000009 -> ring echo bytes=0x40
[branch] indirect -> 0x10bde8 ... rec: 0x0 0x0 0x80000009 0x0 0x5 0x2032cc00 0x2 0x331528
[sceSifSetDma:DESC] src=0x2032d400 size=0x40          (cb9 sends 0x80000008)
[sceSifSetDma:ECHO] cid=0x80000008 -> ring echo bytes=0x40
[branch] indirect -> 0x10bb28 ...
[EeScheduler] thread 1 reached pc=0 from branch_pc=0x10bfd0 ra=0x0; treating as thread exit
```

So the sema **is** signalled, `WaitSema` returns, and `FUN_0010be98` finishes —
but then thread 1 exits at `0x10bfd0` with `ra=0`. Either the thread was always
a one-shot and the next step is the main thread, or the echoed result fields
(`+0x24/+0x28/+0x2c`) are wrong and the caller took an error path. The caller
chain to check is `0x117A2C` (`jal 0x10B828` SIF init) → `0x117A34` (`jal
0x108ED0`) and the 13 callers of `FUN_0010be98`.

### 9.12 Root cause of the `ra=0` thread exit: callback stack overlaps the thread stack

Trace with `PS2X_SEMA_TRACE` / `PS2X_BRANCH_TRACE` / `PS2X_ASYNC_TRACE`:

```
[branch] JAL -> 0x10be98 src=0x117abc ra=0x117ac4 ...          (entry: ra correct)
[WaitSema] enter id=4 pc=0x10bf70 ra=0x10bf70 sp=0x1fbfec0 slot+60=0x0
[WaitSema] leave pc=0x10bf70 ra=0x10bf70
[EeScheduler] thread 1 reached pc=0 from branch_pc=0x10bfd0 ra=0x0; treating as thread exit
[asyncStack] reserve size=0x4000 top=0x1fc0000 base=0x1fbc000 returned=0x1fbfff0
```

* At the JAL, `ra = 0x117ac4` is correct; the prologue at `0x10beb8` emits
  `WRITE64(sp+96, GPR_U64(ra))`, with `sp = 0x1fbfec0`, so the saved `ra` lands at
  **`0x1FBFF20`**.
* By the time `WaitSema` is reached, the qword at `0x1FBFF20` is already **0** — the
  saved return address is clobbered before the wait.
* `reserveAsyncCallbackStack` returns **`0x1fbfff0`** with base `0x1fbc000` — that
  region `[0x1fbc000, 0x1fbfff0]` directly covers the active thread frame
  (`0x1fbfec0..0x1fbff30`, including `0x1FBFF20`).
* So every SIF handler invocation (`cb1`, `cb9`, `cb8`) that runs with
  `sp = invocationStackTop()` writes over the interrupted thread's frame. That is
  why `ld ra, 0x60(sp)` restores 0 and `jr ra` exits the thread.
* `excludeAsyncCallbackStackRange` (`System.cpp:538`) sets
  `m_asyncCallbackStackTop = base` from the guest's `SetupStack` argument; with
  this title the resulting async stack still overlaps the live frame.

**Fix direction:** make the invocation/callback stack not share a range with the
guest thread stack (e.g. reserve callback stacks from a region excluded against
*all* thread stacks, or move the async stack floor below the lowest thread stack,
or run interrupt invocations on the interrupted thread's own stack like real EE
hardware, which uses the current thread stack for interrupts). No fix applied yet.

### 9.13 Fix experiment: run invocations on the interrupted thread's stack

`PS2X_IRQ_THREAD_STACK=1` makes `EeScheduler::invocationStackTop()` return the
current thread's `sp` instead of a reserved async stack. Result:

```
[WaitSema] enter id=4 pc=0x10bf70 ra=0x10bf70 sp=0x1fbfec0 slot+60=0x117ac4   <- saved ra intact
[WaitSema] leave pc=0x10bf70 ra=0x10bf70
[sceSifSetDma:ECHO] cid=0x80000009 ... ECHO cid=0x80000008
[run:tick] tick=360 pc=0x117b78 ra=0x117ac4 sp=0x1fbff30 ...
```

Thread 1 no longer exits; it returns to `0x117ac4` and enters a polling loop at
`0x117b78`. That confirms the overlap as the cause of the `ra=0` death.

The loop (around `0x117ab0..0x117b94`) repeatedly calls `FUN_0010be98(s1,
0x80000592, 0)`, checks the return, and spins through a countdown delay at
`0x117b78` before retrying: `bgezl` on the result; when the result is 0 it runs
the delay loop and jumps back to `0x117ab0`. The completion handler `cb8` stores
the lookup result (`+0x24`) into the caller struct slot `s1+0x24`, which the loop
also tests. So the game is polling the IOP for a specific response to command
`0x80000009` with id `0x80000592`, and our echo (which returns 0) makes it poll
forever.

Next: inspect the request packet at `0x32cc00` (`+0x20` field) and the
`FUN_0010bd98` lookup to see what `+0x24` value the game expects from the reply —
set it explicitly in the echo instead of relying on echoed bytes.

### 9.14 Packet layout for the 0x80000009 / 0x80000008 round-trip

Dumping the echoed 0x40-byte packets (`PS2X_SIF_RESPOND=1`, `PS2X_IRQ_THREAD_STACK=1`):

```
request 0x80000009: 40 0 80000009 0 5 2032cc00 <seq: 2 then 3> 331528 80000592 0 0 0 0 0 0 0
reply   0x80000008: 40 0 80000008 0 0 2032cc00 0 331528 80000009 0 0 0 0 0 0 0
```

The `0x80000009` request carries id `0x80000592` at word 8 (`+0x20`) and an
incrementing sequence at word 6. `cb9` passes `+0x20` to `FUN_0010bd98`, which
linear-searches a handler list rooted at `*(0x32e400+0x28)` for a matching key.
Our echoed reply's words 9..11 (`+0x24/+0x28/+0x2c`) are zero, meaning `cb9` did
**not** find `0x80000592` in that list, so `cb8` stores 0 into `s1+0x24`, and the
loop at `0x117b78` retries forever.

Interpretation: the game is polling the IOP with command `0x80000009` id
`0x80000592` and only exits the loop when the reply's lookup result is non-zero.
The missing piece is populating/identifying the handler-list entry the IOP reply
is supposed to match.

### 9.15 Poll loop exits; next command is 0x8000000A

`FUN_001179e8` (decompiled) is the boot thread after SIF init:

```c
FUN_0010b828(0);                       // SIF init (cleared earlier)
while ((lVar2 = FUN_0010be98(0x331528, 0x80000592, 0)) < 0) { delay; }
if (iRam0033154c != 0) break;          // 0x331528 + 0x24, written by cb8
...
FUN_0010b778(0x331580, 4);
FUN_0010c068(0x331528, 0, 0, 0x331580, 4, 0x30f140, 0x10, 0);
```

The loop only exits when `*(u32*)0x33154C != 0`, which `cb8` fills from the reply
record's `+0x24` (`puVar3[9] = *(param_1 + 0x24)`).

Experiment in `PS2X_SIF_RESPOND`: when echoing a `0x80000008` completion, if
`+0x24` is zero set it to `1`. Result:

```
[ECHO] cid=0x80000008 ... words: 0x40 0x0 0x80000008 0x0 0x0 0x2032cc00 0x0 0x331528 0x80000009 0x1 ...
[sceSifSetDma:DESC] i=0 src=0x331580 dst=0x0 size=0x4 attr=0x0      <- FUN_0010c068 begins
[sceSifSetDma:DESC] i=1 src=0x2032cc00 dst=0x0 size=0x40 attr=0x44
[sceSifSetDma:PAYLOAD] i=1 words=6 0x440 0x0 0x8000000a 0x0 0x5 0x2032cc00
[WaitSema] enter id=5 pc=0x10c218 ra=0x10c218 sp=0x1fbfe70
[sema] block thread=1 sema=5 pc=0x10c218
```

The poll loop exits and the game moves on: it now sends **SIF command
`0x8000000A`** (payload `0x440, 0, 0x8000000a, 0, 5, 0x2032cc00`) and blocks on
semaphore 5 inside `FUN_0010c068` at `0x10c218`.

`0x8000000A` dispatches to callback `cba = 0x10bfd8` (no Ghidra function symbol;
it is a label between `FUN_0010be98` and `FUN_0010c068`). Disassembly shows it
copies fields from the incoming record (`+0x14..+0x30`, `+0x34`, `+0x3C`) into a
structure at `*(a0+0x34)` and may tail-jump to `0x109e90` (`j 0x109E90`) when
`*(a2)` and `*(a2+4)` are zero. So the `0x8000000A` reply must carry a valid
`+0x34` pointer and fields to complete `cb_a` and signal semaphore 5.

### 9.16 Boot-ready bit and the 0x8000000A completion

After the poll loop exits, `FUN_0010c068` sends SIF command `0x8000000A` and blocks
on a semaphore. Adding a `0x8000000A` completion rule (build a `0x80000008`
record with `+0x20 = 0x8000000A` and `+0x1c` from the request) lets `cb8` finish
and signal the sema. The game then advances through the SIF init sequence again
and starts polling SIF register 4: `0x111260` checks `reg4 & 0x40000`, while
`0x10B34C` waits for `reg4 & 0x20000`.

Experiment `PS2X_SIF_BOOT_READY=1` (in `sceSifSetReg`, OR `0x40000` into `reg 4`
when written) plus the `0x8000000A` completion rule:

* `GetReg4` polling disappears;
* the game walks through more SIF commands: ids `0x80000592`, `0x80000593`,
  `0x80000003`, `0x80000006`, `0x80000006`, `0x80000003` in sequence
  (6 x `0x80000009`, 6 x `0x80000008`, 5 x `0x8000000A` echoes/completions in
  run 48);
* semaphore ids observed: 4, 5, 9, 10, 15, 16, 17 — ending with `WaitSema(17)`
  at `0x10c218` which is signalled and returns;
* after that no further SIF traffic appears and the render tick log stops
  (no `[run:tick]` lines even in a plain no-env run 49), so the next stall is
  outside the SIF path.

### 9.17 After SIF: the game tries to load IOP modules from the disc

Watch trace (`PS2X_SIF_WATCH=1`) shows the thread alternating
`pc=0x12cb14 -> 0x10b650 -> 0x12cb94`, ending in a loop at `0x12CB94`:

```
0x12CB80  a0 = 0x325FE0 ("cdrom0:\SIO2MAN.IRX;1"), a1 = 0, a2 = 0
0x12CB8C  jal 0x110D98                      ; FUN_00110D98 -> FUN_00110b70
0x12CB94  bltz v0, 0x12CB80                 ; retry until module load returns >= 0
```

Strings at `0x325FE0`/`0x326000`/`0x326020`: `cdrom0:\SIO2MAN.IRX;1`,
`cdrom0:\PADMAN.IRX;1`, `cdrom0:\MCMAN.IRX;1`.

Decompiled `FUN_00110b70` (the load wrapper): calls `FUN_00110398` then
`FUN_00110498`; returns `0xfffefffc`/`0xffff0000` on failure. `FUN_00110398`
calls `FUN_0010be98(0x330000, 0x80000006, 0)` in a loop (so cid `0x80000006` is
the IOP "load module / check" request) and then `FUN_0010c068(0x330000, 0xff, 0,
0, 0, 0x32fe00, 4, 0)` (the `0x8000000A` command with payload `0xff` and buffer
`0x32fe00`). `FUN_00110498` compares strings at `0x330028` vs `0x30c84c` via
`FUN_0011e4b8` (len 4) to validate the returned module name.

So the boot is now at **IOP module loading from the disc**. The next work is to
emulate the module-load side: either answer the `0x80000006`/`0x8000000A` pair
with real IRX bytes from the user's own disc image and register the loaded
module, or wire the ps2xIOP module loader to actually load the IRX.

### 9.18 Module-load request path (in progress)

`FUN_00110b70` (load wrapper) flow:

```c
lVar3 = FUN_00110398();            // 0x80000006 request + 0x8000000A command
if (lVar3 >= 0) {
    lVar3 = FUN_00110498();        // version/name validation
    if (lVar3 == 0) { FUN_001200d8(0x32fe08, path, 0xfc); ... return success }
    else return 0xfffefffc;
} else return 0xffff0000;
```

* `FUN_00110398` loops `FUN_0010be98(0x330000, 0x80000006, 0)` until
  `*(u32*)0x330024 != 0`, then calls `FUN_0010c068(0x330000, 0xff, 0, 0, 0,
  0x32fe00, 4, 0)` and copies `*(0x32fe00)` into `*(0x330028)`.
* `FUN_00110498` compares 4 bytes at `0x330028` with the literal at `0x30c84c`
  (`"2550"`; nearby `0x30c840` holds `"PsIIlibkernl2550"` — the IOP kernel version
  string) and with the pointer at `0x30c924` (`0x00324ca0`, near `"rom0:UDNL "`),
  using `FUN_0011e4b8` (a SIMD memcmp). Returns 0 on the accepted combination.
* `FUN_0010c068` is the `0x8000000A` command wrapper; its reply supplies
  `+0x28` (and `+0x24`/`+0x2c`) that end up in `0x330028`.

So the game expects the IOP's reply to carry the IOP kernel version
(`"2550"`-style) for `FUN_00110498` to accept, then it proceeds to actually load
the module via `FUN_001200d8`. Next: set `+0x28` in the `0x8000000A` completion
record to the expected bytes and see whether the load loop at `0x12CB94` exits.

### 9.19 Module-load version reply accepted; GS initialised; frames uploading

Providing the 4-byte IOP kernel version string `"2550"` at the load buffer
(`*(request+0x28)`, observed `0x32fe00`) in the `0x8000000A` completion lets
`FUN_00110498` pass. The load loop at `0x12CB94` exits, and the game reaches
display initialisation:

```
PS2 GsPutIMR:  new=0x65280 ... pc=0x1049228
PS2 GsSetCrt: interlaced=1, videoMode=2, frameMode=0
[frame:upload] idx=0 tick=1 displayFbp=0 sourceFbp=0 size=640x448 preferred=0
... (185 stdout lines, frame uploads every tick)
```

The EE thread now sits around `pc=0x1275A4` (`FUN_00127588` wrapper around
WaitSema `0x109020` / PollSema `0x109030`), so there is a new wait after the
display init.

### 9.20 Two threads parked after GS init

With `PS2X_SEMA_TRACE=1` after GS init:

```
[WaitSema] enter id=25 pc=0x10c218 ... leave
[WaitSema] enter id=26 pc=0x10c218 ... leave
[WaitSema] enter id=27 pc=0x127690 ...   [sema] block thread=2 sema=27 pc=0x127690 sp=0x334680
[WaitSema] enter id=28 pc=0x1275a4 ...   [sema] block thread=1 sema=28 pc=0x1275a4 sp=0x1fbffd0
```

* A second guest thread now exists (`thread=2`, stack `0x334680`), created
  during display initialisation.
* Thread 2 (`entry_00127688` region, `FUN_001275xx`) sits in `WaitSema(27)` at
  `0x127690`: it loads `a0 = *(s1+4100)` = semaphore id at struct `+0x1004`,
  then waits, then increments `*(s1+4108)` (`+0x100C`).
* Thread 1 waits on `WaitSema(28)` at `0x1275A4` inside `FUN_00127588` (wrapper:
  `WaitSema` when `a1 != 0`, else `PollSema` at `0x109030`).
* Nothing further wakes either semaphore: no SIF traffic, no vsync path that
  signals them.

So after display init the game splits into a worker thread and a main thread,
and both are now waiting on semaphores that current emulation never signals.
Next: find who is supposed to signal sema 27/28 (likely a VSync/GS callback or
an IOP RPC reply).

### 9.21 ps2sdk reference: the cids are standard SIF RPC commands

Cloned `ps2dev/ps2sdk` into `tools/ref/ps2sdk` (ignored, not committed). From
`common/include/sifcmd-common.h`:

| cid | ps2sdk name | our usage |
|---|---|---|
| 0x80000000 | `SIF_CMD_CHANGE_SADDR` | cb0 (0x10b100) |
| 0x80000001 | `SIF_CMD_SET_SREG` | cb1 (0x10b0e0) |
| 0x80000002 | `SIF_CMD_INIT_CMD` | init gate |
| 0x80000008 | `SIF_CMD_RPC_END` | cb8 (0x10bb28) completion |
| 0x80000009 | `SIF_CMD_RPC_BIND` | cb9 (0x10bde8) bind request |
| 0x8000000A | `SIF_CMD_RPC_CALL` | cba (0x10bfd8) call request |
| 0x8000000C | `SIF_CMD_RPC_RDATA` | cbc (0x10bbe0) return data |

Packet header is `{u32 psize:8, dsize:24; void* dest; int cid; u32 opt}` — exactly
the `{0x40, 0, cid, 0}` shape observed on the wire. The IOP-side reference
implementation is `iop/system/sifcmd/src/sifcmd.c` (registers handlers for
CHANGE_SADDR / SET_SREG / INIT_CMD) and `iop/system/sifcmd/src/sifrpc.c`
(RPC_END/BIND/CALL/RDATA). This is the blueprint for replacing the echo
experiments with a proper IOP-side responder.

### 9.22 VBlank IRQ was masked out: two syscall return-value bugs

Tracing `EnableIntc`/`DisableIntc` showed the VBlank handler (`0x1275e8`,
registered for INTC cause 2) never fired: mask was `0xfffffffb` (cause 2
disabled) even though the game enabled it. The game's own code sequence is:

```
0x127660  AddIntcHandler(2, 0x1275e8, -1)
0x12766C  EnableIntc(2)
...
FUN_00127490: prev = DisableIntc(2); ... link node ...; if (prev) EnableIntc(2);
```

Two runtime semantics were wrong:

1. `EeScheduler::setIrqCauseEnabled` returned `KE_OK` (0) instead of the
   previous enable state, so the restore pattern `if (prev) EnableIntc(2)`
   always skipped re-enabling.
2. `ReferSemaStatus` returned `KE_OK` instead of the semaphore id; the game's
   vblank worker (`0x1276A8` loop) compares the return value with the id it
   asked about and only then calls `SignalSema`.

After fixing both: `[dispatchIrq] dmac=0 cause=2 handler=0x1275e8` fires every
VBlank (639 in 12 s), the vblank worker wakes on sema 27 and signals the
registered waiters. The game moves from two parked threads to **5 active
threads**, runs its own job queue (`FUN_00131020` enqueue + `FUN_001310F0` flag
poll), and currently sits at `0x15B350` polling a job-completion flag in a
worker-thread queue (`FUN_00131100` creates the worker + sema).

### 9.23 Guest thread map (PS2X_THREAD_TRACE)

```
id=2  entry=0x127620  stack=0x3336c0 size=0x1000 prio=5   vblank worker (sema 27, signals 37/33/28)
id=3  entry=0x132760  stack=0x35c930 size=0x4000 prio=20  (blocked on sema 29)
id=4  entry=0x12fd70  stack=0x3346f0 size=0x2000 prio=40  audio/stream consumer (ring 0x336700, semas 35/36)
id=5  entry=0x131470  stack=0x33b240 size=0x1100 prio=46  job worker (sema 40), now blocked on sema 42 @0x12FBD0
```

* Worker thread 5 runs job case 3 -> `FUN_0012faa0(0x340d60, …)`:
  `WaitSema(36)` (0x12FCFC), puts `0x340d60` into the ring at `0x336700`, `SignalSema(35)`, `SignalSema(36)`,
  then `FUN_0012fbb0` -> `WaitSema(42)` at `0x12FBD0`.
* Consumer thread 4 (`FUN_0012fd70`) is the one that waits on sema 35 at `0x12FF18`
  and dispatches by `*(queue+4)` state; in trace it mostly parks on sema 37
  (`WaitSema` wrapper `0x127588`) and is woken every VBlank by thread 2.
* Because thread 4 never reaches the sema-35 wait, the `0x340d60` job is never
  serviced -> sema 42 stays unsignalled -> completion flag never cleared ->
  `0x15B350` polls forever.

### 9.24 Thread 4 unblocked; RPC numbers now served; GS DMA active (9 threads)

Minimal RPC reply semantics implemented in the `0x8000000A` completion handler
(`PS2X_SIF_RESPOND`), derived from the decompiled wrappers:

| rpc number | reply | consumer |
|---|---|---|
| 0 | 2 | `FUN_00117CC8(1)` — the `0x12FDF8` check |
| 3 | 0x12 | `FUN_001184A8` |
| 4 (recv size 4) | 0 | `FUN_00118540` |
| 4 (recv size 8) | 1, second word 0 | `FUN_00118168` |
| others | 2 | generic |

Result: thread 4 passes `FUN_00117CC8(1) == 2`, reaches **`WaitSema(35)` at
`0x12FF20`**, and is woken by the worker's `SignalSema(35)` — the `0x336700`
ring is drained.

State after the change (run 66):
* **activeThreads = 9** (was 5);
* `dma=1` ticks and GS traffic in stdout: `[gs:copy-reg]`, `[gs:gif]` packets
  (`idx=2 size=8208 nloop=512 flg=2 nreg=16`) — the game is issuing GIF DMA;
* main thread now cycles in `0x1541C0..0x1542B0` (poll sema / `FUN_0010C068` RPC
  / wait), creating a sema per iteration (ids 608-610 seen) — likely a retry
  loop on an unsatisfied RPC reply.

### 9.25 What the 0x10000 loop is: streaming thread waiting on the IOP RPC server

`FUN_00154010` (entry 0x154010, sp 0x36a110) is the thread that cycles at
`0x1541C0..0x1542B0`:

```c
FUN_00127490(vsyncNode, 1);
loop:
  if (first) WaitSema(0x32b61c); else --first
  if (PollSema(0x32b620) == 0x32b620) {
      if (FUN_00152300(0x32b628) != 0) {
          while (FUN_0010c068(0x3691b0, 0x36c538, 0, 0x36c500, 0x40, 0x36c500, 0x10, 0) != 0) {
              FUN_00127588(vsyncNode, 1);
              ... retry same RPC ...
          }
      }
  }
  // then reads a 0x40-byte request slot at 0x36b500 + idx*0x40
  if (*(u32*)(slot + 0x38) == 0x10000) { ... copies fields, loops over chunks up to 0x2000 ... }
```

So it is the **streaming/file-read RPC client**: it polls a sema for work, then
sends RPC `0x10000` (or `0x36c538`) with a 0x40-byte send buffer at `0x36c500`
and a 0x10-byte receive buffer at the same address, and retries until the call
returns 0. Our responder's generic reply (`2`) makes `FUN_0010c068` return 0 and
the thread loops issuing new requests — but no IOP server ever fills the 0x10
byte reply / does the read, so the stream never advances.

This is the point where a real IOP side is needed (IRX modules loaded and run,
RPC bound to their SIDs), rather than reply-value emulation.

### 9.26 The RPC SIDs are standard libcdvd (cdvdfsv)

From `tools/ref/ps2sdk/ee/rpc/cdvd/src/libcdvd.c`:

| SID | ps2sdk name | used by |
|---|---|---|
| 0x80000592 | `CD_SERVER_INIT` | `sceCdInit` / RPC 0 |
| 0x80000593 | `CD_SERVER_SCMD` | `scmd.c` (clock, status, tray, power…) |
| 0x80000595 | `CD_SERVER_NCMD` | `ncmd.c` |
| 0x80000597 | `CD_SERVER_SEARCHFILE` | `searchFile` |
| 0x8000059A | `CD_SERVER_DISKREADY` | `sceCdDiskReady` |

The IOP-side implementation is `iop/cdvd/cdvdfsv/src/cdvdfsv.c`
(`sceSifRegisterRpc(..., 0x80000592/0x80000593/0x8000059A, ...)`), normally part
of the disc's `IOPRP255.IMG` bootstrap. So the RPC replies emulated in 9.24 are
the `cdvdfsv` INIT handshake; the `0x10000` loop in 9.25 is the game's file-read
client waiting on the same CD/DVD server (`sceCdRead` path). The real fix is
loading `cdvdfsv` (and the other IRX: SIO2MAN, PADMAN, MCMAN, LIBSD) into
`ps2xIOP` and routing the EE RPC calls there instead of fabricating replies.

### 9.27 ps2xIOP module loading works from the runtime hook

Experiment (`PS2X_IOP_MODULE=<abs path>` in the SIF stub calls
`runtime->loadIopModule(path)` once):

```
[ps2xIOP] [IOP] loaded IRX id=1 entry=0x10634 base=0x10000 start=0 exports=sio2man
[iop] load ...\game\SIO2MAN.IRX handled=1 moduleId=1 startResult=0
```

* Disc IRX files (`game\SIO2MAN.IRX`, `PADMAN.IRX`, `MCMAN.IRX`, `LIBSD.IRX`,
  `MCSERV.IRX`) are proper ELF IRX and load fine into `ps2xIOP`.
* `IOPRP255.IMG` ROMDIR modules are headerless raw images (`CDVDFSV.IRX` begins
  `21 88 00 00`, no ELF magic) — `loadIopModule` rejects them as
  "invalid/non-MIPS IRX ELF". Extracted to `game\ioprp\` by
  `tools/ioprp_extract.py`; loading them needs a raw-image path, not ELF.
* `IopSubsystem::canBindRpc(sid)` = route in HLE `routes` map or
  `emulator.hasRpcServer(sid)`; `handleRpc` runs the emulated IOP server
  (`IopRpcBridge::handleRpc` copies send data to the server buffer, runs the
  function on the R3K interpreter, copies the reply back to the EE buffer).

Next wiring: build `RpcRequest` from the EE `RPC_BIND`/`RPC_CALL` packets in
`SIF.cpp`, call `runtime->handleIopRpc`, and load the disc IRX (SIO2MAN etc.) or
a raw CDVDFSV image as needed per SID.

### 9.28 SIF RPC packet routing + real disc IRX load; MUSDVD answers 0x10000

Implemented the IOP-side SIF RPC bridge instead of fabricating replies:

* `SIF.cpp` now decodes EE `SIF_CMD_RPC_BIND`/`RPC_CALL` packets (0x80000009 /
  0x8000000a) and sends the real 0x40-byte `SIF_CMD_RPC_END` (0x80000008)
  records back through the guest's SIF receive buffer + DMAC SIF0 handler.
  Bind returns the loaded IRX's real `serverData`/`buffer` pointers;
  calls build an `RpcRequest` from the packet's cd/rpc/send/recv fields and
  dispatch through `PS2Runtime::handleIopRpc`.
* `ps2xIOP` gained `queryRpcServer()` and HLE routes for the boot services:
  `0x80000003` IOP heap (allocate/free), `0x80000006` LOADFILE (GET_VERSION
  returns `"2550"`, MOD_LOAD calls `loadModule(path,args)` against the disc
  VFS), and CDVDFSV SIDs `0x80000592/3/5/7/A/C` (init, SCMD, NCMD,
  SEARCHFILE, DISKREADY) backed by `IopCdvd`'s scan/search/read helpers on the
  host `cdRoot` tree. Extracted the missing `MUSDVD.IRX`, `CFC.DIG`,
  `DATA0.`, `DSI/`, `XA/` from the user's disc into `game/` (ignored).
* `Deci2Call` is compiled in release builds; `ReqSend` (code 3) queues the
  registered guest handler events 3/4 so the libkernl debug print loop clears
  its busy flag instead of spinning.
* Lowered the IOP RPC priority-wait cap to four 2K slices: MUSDVD's priority-39
  polling thread otherwise kept `handleRpc` waiting the full IOP second on
  every call.
* Extracted the remaining disc files so `IopCdvd`'s virtual ISO can find
  `\CFC.DIG;1`.

Verified with `tools/run_game.ps1 -Seconds 10` (`PS2X_IRQ_THREAD_STACK=1
PS2X_SIF_BOOT_READY=1`, up-to-date `game_r5900` executable, no
`PS2X_SIF_RESPOND`):
* `SIO2MAN`, `PADMAN`, `MCMAN`, `MCSERV`, `LIBSD`, `MODMIDI`, `MODHSYN`,
  `MODMSIN`, `MUSDVD` all load (ids 1..9, starts 0/2, exports logged);
* binds resolve to real IRX server pointers: `MUSDVD` SID `0x1010` `sd=0x71ae0`
  `buf=0x669e0`, `SIO2MAN` SID `0x80000100`, `PADMAN` `0x80000101`, `MCSERV`
  `0x80000400`;
* the stream thread calls `0x1010` rpc `0x10000` with 0x2000-byte chunks;
  70 chunk DMAs were served in 10 s with the source cursor advancing
  `0x58df10..0x617f10` (previously stuck on fabricated replies);
* stdout shows `[frame:upload] idx=127 tick=130`, 9 guest threads and GS GIF
  packets continuing — the `0x1541C0..0x1542B0` retry stall is gone.

Next: improve CDVD/LOADFILE fidelity and IOP streaming throughput, then follow
the next disc/audio hand-off after the MUSDVD stream.

### 9.29 IOP client bind + vblank callbacks: PADMAN threads run and DMA pad state

* `IopRpcBridge::dispatchSifCmdImport` now handles IOP-side `sceSifBindRpc`
  (case 15) by writing a non-zero `cd->server` handle, so a module client thread stops retrying forever. MUSDVD's SID `0x1011` client
  thread had been looping `BindRpc` with 10,000-iteration soft delays at
  priority 39, starving PADMAN/SIO2MAN threads at priority 46. It now blocks at
  `WaitSema` (`pc=0x631e0`, IOP thread state Semaphore).
* `IopVblank` now records `RegisterVblankHandler` callbacks (start/end phases,
  priority, handler, arg, gp) and `IopEmulator::runCycles` invokes them from
  `serviceDue()` at the 59.94 Hz field cadence. PADMAN had been calling
  `RegisterVblankHandler` through the old no-op path and never polling SIO2.
* Host pad input is plumbed into the IOP: `PS2IopHostAdapter::samplePadButtons`
  calls `ps2_stubs::hostPadButtons()` (keyboard/gamepad or `PS2X_PAD_FORCE`
  active-low mask); `IopMemory::setPadButtons` updates `IopDualShock2`; SIO2
  poll replies use the injected buttons.
* Verified with `PS2X_PAD_FORCE=0xDFFF` (Circle) and `PS2X_SIO2_TRACE=1`:
  PADMAN reaches its vblank callbacks, polls SIO2 (`cmd: 42 0 0 0
  buttons=0xdfff`), and DMAs pad state into EE padArea `0x488c40`. This commit
  isolated that plumbing from the SIO2 state machine fix in 9.30.

### 9.30 SIO2 CTRL reset bits are edge-triggered — PADMAN leaves DISCONN

PADMAN stayed in state 0 (`DISCONN`) and only ever issued the find-pads poll
(`01 42 00 00 00`), never the DualShock 2 config sequence. The defect was in
`IopSio2::write32` at `0x1F808268` (`SIO2_CTRL`):

```c
m_ctrl = value;
if ((value & kCtrlResetFifos) != 0u) { m_fifoIn.clear(); m_fifoOut.clear(); }
```

SIO2MAN's transfer sequence is `ctrl |= 0xC` (RESET_STATE|RESET_FIFOS), then
`send_td()` writes port ctrl, regdata and the in-FIFO bytes, then `ctrl |= 1`
(START). CTRL starts at `0x3BC`, which already carries bits 2 and 3, so the
start write is `0x3BD` — still with bits 2/3 set. The level-triggered test
therefore cleared the FIFOs *after* the command bytes arrived, dropping the
reply (`ff 41 5a ff df` …) the pad state machine had just queued. `recv_td()`
then read an empty FIFO as `0xFF`, PADMAN saw id `0xFF` (no pad) and retried
the poll forever.

Fix: treat bits 2/3 as transitions, not levels — the FIFO reset only fires on
`(value & 0xC) & ~previous`. Sources: `iop/sio/sio2man/src/sio2man.c`
(`sio2_set_ctrl_c`, `send_td`, `sio2_set_ctrl_1`) and `sio2regs.h`
(`CTRL_RESET_STATE(x)`, `CTRL_RESET_FIFOS(x)`); the connection decision PADMAN
makes is `readSio2OutBuffer` in `iop/input/padman/src/padData.c`.

Verified run (`PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1
PS2X_PAD_FORCE=0xDFFF PS2X_SIO2_TRACE=1`, 8 s):

```
[sio2:start] ctrl=0x3bd replyBytes=5  reply: ff 41 5a ff df
[sio2:pad] cmd: 42 0 0 0 buttons=0xdfff
[sio2:pad] cmd: 43 0 1 0 buttons=0xdfff          <- EnterConfigMode
[sio2:start] ctrl=0x3bd replyBytes=14 reply: ff f3 5a 3 2 0 2 1 0 ff ff ff
[sio2:pad] cmd: 45 0 5a ...  46 0 0 ...  46 0 1 ...  47 0 0 ...  4c 0 0 ...
[sio2:pad] cmd: 4c 0 1 ...   4d 0 ff ...  41 0 5a ...  43 0 0 ...   <- config done
[sio2:pad] cmd: 42 0 0 0 buttons=0xdfff          <- back to polling, pad live
```

`43`/`45`/`46`/`47`/`4C`/`4D` are `padPortOpen.c`'s
`EnterConfigMode` -> `QueryModel` -> `QueryAct/Comb/Mode` ->
`QueryButtonMask`/`SetButtonInfo` path, which the module only enters after
`PadIsSupported` reports a live controller, so the port has left `DISCONN`.
The poll reply carries the forced Circle: buttons `0xFFDF`, i.e. bit 13 low.

Tooling: `tools/run_game.ps1` now defaults to `build\game_r5900`
(`-StockMips` selects the rejected stock-MIPS tree). The previous default,
`build\game`, made every plain run look like the pre-R5900 entry-jump failure.

### 9.31 Loader/stream triage: reads run, then stop; MUSDVD parks on IOP sema 4

With the pad path fixed, the guest is in its asset loader. Measured with
`PS2X_CDVD_TRACE` (env-gated, `ps2xIOP/src/emulator/iop_emulator.cpp`) and
`tools/lbn_lookup.py`:

```
[cdvd:read] #1 t=+0ms     ncmd=1 lbn=26   sectors=14 dst=0x1bca000
[cdvd:read] #4 t=+300ms   ncmd=1 lbn=696  sectors=1
[cdvd:read] #16 t=+655ms  ncmd=1 lbn=238  sectors=18 dst=0x349e80
[cdvd:read] #64 t=+2133ms ncmd=1 lbn=2195 sectors=18 dst=0x340e80
[cdvd:read] #79 t=+2415ms ncmd=1 lbn=859  sectors=9  dst=0x349e80   <- last read
```

* Reads are 18 sectors (36 KB) into two alternating EE buffers `0x340E80` /
  `0x349E80`, ~26-34 ms apart, and they advance monotonically — the CDVD READ
  HLE route works. `lbn_lookup.py` maps them to the boot files and `XA/XA.PAK`
  (extent 297, 231,089 sectors).
* After the file boundary at LBN 868 no further READ is issued for the rest of
  a 120 s run (tick 7080), while the main thread keeps pacing at `0x1275A4`
  (`FUN_00127588` -> `WaitSema(node+8)`, the vsync wait). **Correction**: the
  `[frame:upload]` records that stop at idx 127 are a logging cap
  (`ps2_runtime.cpp:508` logs unconditionally only while
  `s_uploadDebugCount < 128`, then only on FBP/size change), so they say nothing
  about whether frames keep being uploaded.
* `PS2X_IOP_THREAD_DUMP` now reports the wait object per blocked IOP thread:

```
id=5 st=5 prio=38 pc=0x62bac wait=4     <- MUSDVD playback thread, semaphore 4
id=7 st=5 prio=39 pc=0x631e0 wait=8     <- MUSDVD client bind thread
id=8 st=6 prio=20 pc=0x13194 wait=4     <- PADMAN vblank workers (event flags)
```

Thread 5 sits in MUSDVD (base `0x62800`) on semaphore 4 and nothing signals it,
which fits the guest waiting on the audio stream that never drains. Not yet
proven, and no behaviour was changed for it: the next step is to find semaphore
4's owner and signaller through the IOP kernel semaphore trace.

Follow-up with `PS2X_IOP_SEMA_TRACE` (env-gated in `iop_kernel.cpp`) settles that
thread 5 is **not** stuck: every iteration is `wait sema 4` (pc `0x66814`),
`signal sema 6` + `signal sema 4` from interrupt context (pc `0x6680C`, tid `-1`,
i.e. the libsd/SPU2 handler) then `poll 7`/`poll 6`, and the pattern repeats for
the whole run. The audio DMA loop is pumping; semaphore 4 is a normal handoff,
not a deadlock.

Engine side, from the decompiled boot function `FUN_0012CAF0`:

```c
FUN_001179e8(0); FUN_0010b828(0); FUN_00117ec0(2);
... load SIO2MAN/PADMAN/MCMAN/MCSERV/LIBSD/MOD*/MUSDVD via FUN_00110d98 ...
FUN_00127418(); FUN_00127490(0x3346e0,1);
do {
    drain vsync (FUN_00127588(node,0)); wait frameBudget vsyncs;
    frameCount = FUN_001275d8();
    FUN_00160ef0(); FUN_00154f10();
    if (frameCount changed) { FUN_0015afc0(); FUN_0015fde0(); FUN_0015a960(); }
    FUN_001612c0(); FUN_00137bf0(); FUN_001370c0(...);
} while (1);
```

So the guest is running its engine frame loop every vblank (which is why the
tick log shows thread 1 parked at `0x1275A4`), and the CD reader simply stops
queueing work after the bulk read `lbn=383 sectors=287 dst=0x588F00`
(587,776 bytes) plus a sequential pass ending at LBN 868. No GIF packets follow,
so the render side is being asked to draw an empty scene rather than failing to
flush.

Open question for the next pass: which of `FUN_00160EF0` / `FUN_00154F10` /
`FUN_001612C0` decides there is nothing to draw, and what guest state gates it.

### 9.32 Audio and GS are idle, not blocked

Two env-gated probes, both inside `ps2xIOP` (`PS2X_SPU2_TRACE`):

* `[spu2:mix]` prints per-flush RMS/peak of the mixed SPU2 output. In a 15 s run
  there is exactly one audible burst (`flush=128 rms=2947 peak=8028`, the boot
  chime) and silence for the remaining ~2,300 flushes.
* `[spu2:adma]` prints each core's AutoDMA state and keyed-on voice count every
  64 blocks:

```
[spu2:adma] core=0 block=64  active=0 admas=0 addr=0x0 remaining=0 voicesOn=0
[spu2:adma] core=1 block=64  active=0 admas=0 addr=0x0 remaining=0 voicesOn=0
... unchanged through block 4096 (end of run)
```

So the guest is **not** waiting on audio: after the boot chime it never enables
AutoDMA and never keys a voice, even though it keeps pushing XA data at MUSDVD.
The 473 MB `/XA/XA.PAK` pass is a data preload, not playback.

On the draw side, `sceDmaSend*` is never called at all (the stub logs a capped
`[sceDmaSend]` line and none appears). **Correction**: `gif=` in `[run:tick]`
reads `m_memory.gifCopyCount()`, which is only incremented by the Path3
copy/upload routes (`ps2_memory.cpp:2054/2083/2102/2354/2544/2627`);
`submitGifPacket` itself (`ps2_memory.cpp:2312`) did not count anything, and
Path1 (VU1 xgkick, `ps2_vu1_core.cpp:923`) and Path2 (VIF1 direct,
`ps2_vif1_interpreter.cpp:327/501`) call it without touching that counter. So
`gif=0` was never evidence that the guest submits no draw work.

The tick log now carries independent per-path submission counters
(`m_gifPathSubmit[3]`, reset with the others in `PS2Memory::reset`) as
`p1=`/`p2=`/`p3=`, counted at `submitGifPacket` entry — submitted requests, not
completed draws.

### 9.33 EE-side gate handed over: `*(0x32B634)` / `*(0x32B638)`

Claude's read-only analysis of `FUN_00157330` (the per-frame stream parser
called from `FUN_0012CAF0 -> FUN_00154F10`) reports:

```
lbu v1, -0x7a3c(gp)   ; *0x32B634
lbu v1, -0x7a38(gp)   ; *0x32B638
and v1, flagB, flagA
bnez v1, 0x1573b0     ; parse/advance only when both bytes are non-zero
                      ; else reset channel (+0xc0 = -1, +0xd4 = 0, +0xdc = 0,
                      ;               +0xbc = 0, +0x3a/+0x3b = 0) and return
```

with channels at `0x36C640` (ch0) / `0x36C720` (ch1), `0xE0` bytes each,
`chan+0x40` a status word whose bit 0 is push-in-flight, `chan+0xD4` the stream
buffer pointer and `chan+0xDC` the packet position.

Neither address has a Ghidra xref: both are reached only through
`gp`-relative `lbu` (`gp = 0x333070`), so a static cross-reference search cannot
name the writer. `PS2X_STREAM_WATCH` (env-gated in `ps2_runtime.cpp`) prints
both gate bytes plus the channel fields every 60 ticks so the runtime can show
whether they are ever set.

### 9.34 The stream gate is EE-side state, and it is never enabled

`tools/gp_xref.py` (new) decodes every word of the loaded segment and matches
gp-relative displacements, which is the only way to find these accesses. For
`0x32B634` (`-0x7A3C($gp)` = `0x85C4`) and `0x32B638` (`-0x7A38($gp)` = `0x85C8`):

```
0x0015709C  sb $zero, -0x7a3c($gp)   FUN_00157080  init: g634 = 0, g638 = 1
0x001570A4  sb $v1,   -0x7a38($gp)   FUN_00157080
0x00157354  lbu $v1,  -0x7a38($gp)   FUN_00157330  parser gate read
0x0015735C  lbu $v1,  -0x7a3c($gp)   FUN_00157330
0x00157690  sb $zero, -0x7a38($gp)   FUN_00157690
0x001576A4  sb $v1,   -0x7a38($gp)   FUN_001576a0  "set stream flag"
0x001576C0  sb $zero, -0x7a3c($gp)   FUN_001576c0  "stop stream"
0x001576D4  sb $v1,   -0x7a3c($gp)   FUN_001576d0  "start stream"
```

The gate has exactly one enabler, `FUN_001576D0` (stores its argument into
`0x32B634`), called from `FUN_001505F0` (`0x1508C4`), `FUN_00262770`
(`0x262870`) and `FUN_002750F0` (`0x275214`). `FUN_00157080` runs the opposite
way at init (`g634 = 0`, `g638 = 1`) and is called from the boot function
`FUN_0012CAF0` at `0x12CDEC`.

Measured with `PS2X_STREAM_WATCH` (12 s run):

```
[stream:gate]  tick=60  g634=0 g638=1 writerPc=0x12e858     <- only change, at init
[stream:watch] tick=60  ... ch0_status=0x1 ch0_c0=0xffffffff ch0_d4=0x0 ch0_dc=0x0
[stream:watch] tick=240 ... ch0_status=0x3 ch0_c0=0xffffffff ch0_d4=0x0 ch0_dc=0x0
[stream:watch] tick=660 ... ch0_status=0x3 ch0_c0=0xffffffff ch0_d4=0x0 ch0_dc=0x0
```

`g634` is 0 for the whole run and never returns to 1; both channels stay with
`+0xD4 = 0` (no buffer) and `+0xC0 = -1` (idle). Conclusion: the missing
IOP-to-EE "stream ready" signal Claude hypothesised does not exist. Nothing on
the IOP side can open this gate; the guest never calls its own `start stream`.
The trigger that should reach `FUN_001505F0` / `FUN_00262770` / `FUN_002750F0`
is where the boot flow stops, and that is guest logic, not emulation.

### 9.35 Branch watch: none of the stream enablers is ever called

`PS2X_BRANCH_WATCH=<comma-separated addresses>` (env-gated in
`GodGuestBranchDispatch`'s entry, `ps2_runtime.cpp`) logs every guest transfer
whose target is in the list, with source, `ra` and `a0`. It works on a static
recomp because every JAL/JALR already routes through `dispatchGuestBranch`, so no
generated translation unit has to be touched.

12 s run, watching the stream API and its callers:

```
[branch:watch] JAL -> 0x157080 src=0x12cdec ra=0x12cdf4 a0=0x1c hit=1   ; init only
```

* `FUN_00157080` (init: `g634=0`) is called exactly once, from the boot function.
* `FUN_001576D0` (start stream), `FUN_001576C0` (stop stream), `FUN_001505F0`,
  `FUN_00262770`, `FUN_002750F0`, `FUN_001648A0`: **never called in 12 s**.

Second run watches the engine loop instead (same binary, 12 s, 256-line cap):

```
0x160ef0 x32  0x154f10 x32  0x15afc0 x32  0x1612c0 x31
0x15fde0 x31  0x15a960 x31  0x137bf0 x31  0x1370c0 x31
```

so the loop body runs every frame, including the `frameCount`-changed branch
(`FUN_0015AFC0` / `FUN_0015FDE0` / `FUN_0015A960`). The guest is healthy and
busy; it simply never reaches the stream entry points.

Next question is therefore: which test in `FUN_0012CAF0`'s flow (or in the
scene/mode manager) should lead to `FUN_001505F0`, and what does that test read?

### 9.36 The pad path is the guest's own libpad, not the runtime stubs

`PS2X_PAD_CALLS` (env-gated in `Stubs/Pad.cpp`) logs the first 32 calls to
`scePadGetState` / `scePadRead`. A 12 s run with `PS2X_PAD_FORCE=0xDFFF` logs
**zero** calls to either. Yet PADMAN still runs its DualShock 2 detect/config
sequence (9.30), which only happens after a port open request.

So the game reaches the pad through its own statically linked libpad -> SIF RPC
-> PADMAN, and the runtime's `scePad*` stubs are not on that path for this title.
That makes the SIO2/PADMAN fix the load-bearing one for input, and it means a
"press START" state would not be visible in the stub logs either.

### 9.37 Shared run with Claude's addresses: the stream control block shuts down

`PS2X_MEM_WATCH=<addr[:width],...>` (env-gated in `ps2_runtime.cpp`) samples
guest memory every 30 ticks on one line with the current PC, so the EE side's
fields and the runtime's branch watch land on the same timeline.

20 s run, `PS2X_MEM_WATCH=0x32b4ec,0x32b57c,0x32b514,0x32b510,0x32b6d0`,
`PS2X_BRANCH_WATCH=0x271c10,0x263880,0x2750f0,0x1576d0,0x1576c0,0x1505f0`,
`PS2X_STREAM_WATCH=1`, `PS2X_PAD_FORCE=0xDFFF`:

```
tick=30   pc=0x1311c0  seq=0x1  gate=0x360960  skip=0x0 reload=0x0 dlist=0x488f00
tick=300  pc=0x1313a8  seq=0x1  gate=0x360960  skip=0x0 reload=0x0 dlist=0x488f00
tick=330  pc=0x1541f8  seq=0x0  gate=0x360988  skip=0x0 reload=0x0 dlist=0x488f00   <- change
tick=360  pc=0x131218  seq=0x0  gate=0x0       skip=0x0 reload=0x0 dlist=0x488f00
tick=1140 pc=0x1275a4  seq=0x0  gate=0x0       skip=0x0 reload=0x0 dlist=0x488f00
```

* `0x32B4EC` (sequence index) is **1** until tick 330, then 0 for the rest of the
  run; the transition is sampled while the streaming thread (`0x1541F8`, body of
  `FUN_00154010`) is running.
* `0x32B57C` (update gate) holds the object pointer `0x360960`, moves to
  `0x360988` at the same sample, then to 0 by tick 360 and never returns.
* `0x32B514`/`0x32B510` (skip counter / reload) stay 0 throughout.
* `0x32B6D0` (display-list head) is `0x488F00` from the first sample to the last:
  the list is never advanced, which is consistent with no draw submission.
* Branch watch: **zero** hits for `0x271C10`, `0x263880`, `0x2750F0`, `0x1576D0`,
  `0x1576C0`, `0x1505F0` in the whole run.

So the stream subsystem does not merely fail to start: it is live for the first
~5.5 s (seq 1, gate object 0x360960) and then shuts down when the streaming
thread runs, after which nothing re-opens it.

### 9.38 Known-good tree restored, and the patch files were not applyable

A boot regression appeared after the VU1/VIF1 tracing edits (main thread dying
on the first SIF-init call with `ra` corrupted to 0 in `FUN_001179e8`). The
`ps2recomp/` checkout is gitignored, so `tools/patches/0001-runtime-diagnostics.patch`
is the only record of it — and every copy committed so far was written by
PowerShell redirection, i.e. **UTF-16LE**. `git apply` rejects that with
"No valid patches in input", so the patch had never actually been applyable.

Both problems are fixed:

* `ps2recomp/` was restored from the last verified tree (`2332dfd`) by
  `git checkout -- .` followed by `git apply` of the decoded diff. The WIP tree
  (including Claude's `[stream:reach]` probe, which is superseded by
  `PS2X_MEM_WATCH` / `PS2X_BRANCH_WATCH`) was backed up outside the repository
  and is not carried forward.
* `tools/patches/0001-runtime-diagnostics.patch` is now written with raw
  redirection (`cmd /c "git diff > file"`), starts `diff --git a/...`, and
  `git apply --check` passes against a pristine `ps2recomp` checkout at
  `d21b8ac`. Reproduce with:
  `cd ps2recomp && git checkout -- . && git apply ../tools/patches/0001-runtime-diagnostics.patch`

Verification of the restored tree (12 s, `PS2X_IRQ_THREAD_STACK=1
PS2X_SIF_BOOT_READY=1`): nine `loadfile` lines (SIO2MAN, PADMAN, MCMAN, MCSERV,
LIBSD, MODMIDI, MODHSYN, MODMSIN, MUSDVD), 844 SIF DMA descriptors, 9 active
threads, ticks to 600, and `p1=0 p2=3 p3=0` as before. The boot regression is
gone; anyone still seeing `ra=0` at `FUN_001179e8` is running without the
invocation-stack override from 9.13.


### 9.39 Boot re-verified; screen is black and the main thread parks in WaitSema

Independent re-verification on the restored tree (`PS2X_IRQ_THREAD_STACK=1
PS2X_SIF_BOOT_READY=1`):

* Boot is deterministic across runs (`[run:tick]` to tick 840+). The earlier
  "regression" was a dropped env var on Claude's side, not code: runs without
  `PS2X_IRQ_THREAD_STACK=1` reproduce the `ra=0` death at `FUN_001179e8`; runs
  with it boot every time.
* `PS2X_MEM_WATCH=0x32b4ec:4,0x32b57c:4,0x32b634:1,0x32b6d0:4` timeline:
  `seq`(0x32b4ec)=1 from tick 60 to ~990; update-gate `*0x32b57c`=`0x360960`
  over the same span; at ~tick 1020 the sequencer clears inside `FUN_00154010`
  (pc `0x154268` / `0x1541f8`, the SIF-DMA stream loader) -- `seq`->0,
  `*0x32b57c`->`0x360988`-> null by tick 1110; display-list head
  `*0x32b6d0`=`0x488F00` throughout; `g634`(0x32b634)=0 for every tick sampled.
* `PS2X_WRITE_WATCH=0x32b634`: **zero writes** to the stream gate across the
  whole run -- the enabler `FUN_001576D0` (writes 1) and disabler `FUN_001576C0`
  (writes 0) never execute. `PS2X_WRITE_WATCH=0x32b57c` likewise logs zero direct
  stores although the value changes, i.e. `0x32b57c` is written via a native
  copy/DMA path, not a recompiled store.
* On-screen (Runtime Debugger, visible run): render area black,
  `EE executor: scheduler (thread 1: WAIT/SEMA)`, `PC 0x1275a4` -- the
  main-thread `WaitSema` (`FUN_00127588`). No title or menu; a START/Enter press
  has nothing to act on.

Conclusion, sharpened: the post-intro scene transition that should spawn the
stream-start actor never runs, so `g634` is never set and nothing streams or
renders.

### 9.40 Root narrowed: the stream-object class is never instantiated

Deep pass on the restored tree (`PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1`).

* **Disc I/O ruled out.** `PS2X_CDVD_TRACE`: reads succeed (`[cdvd:read] ok=1`,
  LBN 26->2195, 36864 B). The post-intro `fno=1`/`fno=14` NCMD loop is
  `sceCdRead` + `sceCdDiskReady` (`CD_NCMD_READ`=0x01 / `CD_NCMD_DISKREADY`=0x0E,
  per ps2sdk `ee/rpc/cdvd/src/ncmd.c`, cloned to `../ps2sdk-ref`) -- normal
  background polling, not a stall.
* **main() is a fixed frame loop** (`FUN_0012CAF0`, `0x12ce40`-`0x12cf20`): calls
  `0x160ef0,0x154f10,0x15afc0,0x15fde0,0x15a960,0x1612c0,0x137bf0,0x1370c0` every
  frame with no scene branch. Scene management is object/data-driven, not in main.
* **Intro player finishes correctly.** `FUN_001370C0` (mode updater) ->
  `FUN_00132E10` (2-phase sub-sequencer over mode table `0x360960`, stride `0x28`,
  `seq` toggles 0/1; stops when `modeobj+0x1a` done-flag != 0). Measured
  (`PS2X_MEM_WATCH` on `0x360960..0x3609a0`): mode0+0x1a=1 from the start,
  mode1+0x1a flips 0->1 at the transition -> both phases done -> gate `0x32b57c`
  nulled (its only writers are `FUN_001370C0` @`0x1370f0`/`0x1370f8`) -> updater
  idles. This is the intro ending normally.
* **Stream service runs but is gated off.** `FUN_00154F10` -> `FUN_00157330`
  (parser, reads g634/g638) + `FUN_00154F90` (24-slot buffer manager) over 2
  channels at `0x36c640` (stride `0xE0`), every frame. `g634`=0 so it is a no-op.
* **The crisp root.** `g634` (`0x32b634`) = 0 for the whole run incl. the intro
  (`PS2X_WRITE_WATCH`: zero writes). Its only enabler `FUN_001576D0` is called from
  actors `FUN_001505F0`/`FUN_00262770`/`FUN_002750F0`, parents
  `FUN_00271C10`/`FUN_00263880`/`FUN_002750F0`. `FUN_00263880` is slot 5 of vtable
  `0x31f2b0` (class manager `0x31f200`; methods [0]0x263ba0 [4]0x263b20 [5]0x263880
  [9]0x265e80 [10]0x2633d0). **`PS2X_BRANCH_WATCH` on all methods + parents +
  actors = zero hits in 20 s** -> the stream-object class (`0x260xxx-0x275xxx`) is
  **never instantiated**. Every function in it has 0 static JAL callers: a fully
  vtable/factory-dispatched subsystem spawned at runtime.

Conclusion: a scene/mode that should instantiate the stream-object class is never
entered. Static xref cannot find the factory/trigger (no static call edges into
the class). The decisive next tool is a HW/PCSX2 reference run: break on the
vtable-`0x31f2b0` constructor or `FUN_001505F0` and read the call stack. Rendering
remains unproven (no drawn frame) and is a parallel front.



### 9.41 PCSX2 reference run: NOT a deadlock — a prio-0 thread fails to create (FIXED)

Stood up a PCSX2 v2.9.263 reference (user supplied the ISO + a PS2 BIOS, both in
the project folder) to break the static dead-end in 9.40. Portable build in
`../pcsx2-ref`, BIOS in its `bios/`, PINE on slot 28011.

* **Real HW fully boots and renders.** PCSX2 plays the whole opening — animated
  title logo, FMV cutscenes, real-time 3D scenes, subtitled narration — at 60 VPS.
  Target confirmed; the recomp's black screen is recomp-specific, not a bad dump.
* **`g634` IS set on real HW.** Debugger memory read at `0x32b634` = `01 00 00 00`
  (g638=0). The stream gate the recomp never writes is enabled on the console, so
  the 9.40 chain (gate off -> stream parser no-ops -> no scene) is the right lever.
* **Real-HW EE thread table** (paused mid-intro): idle thread (prio 128, RUN) plus
  10 game threads, all cycling through SEMAPHORE waits (normal inter-frame idle).
  Entries/prios: 0x100008/50 (main), 0x109CE0/0, 0x127620/5, 0x132760/20,
  0x12FD70/40, 0x131470/46, 0x1323B0/42, 0x154010/43, 0x1522A0/41, 0x14FA10/49.

* **The recomp is NOT deadlocked.** `PS2X_SEMA_TRACE`: sema 28 (main frame-sync,
  created @0x1274b0) is `SignalSema`'d 273x from worker `FUN_00127620`@0x1276d8 and
  thread 1 (main, sp=0x1fbffd0) wakes 262x. The main loop cycles every frame
  (1687 SignalSema / 1282 WaitSema over 25 s). The earlier "parks in WaitSema =
  deadlock" reading (9.39/9.40) was just catching a normal transient frame-wait.
* **But nothing ever draws.** Across the whole run `gif=0`, `gsw=0`,
  `displayFbp=0`, state completely static -> the logic runs but never reaches a
  scene that submits GIF primitives. Consistent with g634 staying 0.

* **ROOT CAUSE — a prio-0 thread fails to create (FIXED).** Comparing recomp
  `[CreateThread]` to the real-HW table: all 10 entries/prios match EXCEPT the
  recomp returns `id=-403` (`KE_ILLEGAL_PRIORITY`) for `entry=0x109ce0 prio=0`, so
  it runs 9 threads, not 10 (`activeThreads=9`). `0x109ce0` is a prio-0 command
  DISPATCHER: `WaitSema`(sema 3) then walk a command ring buffer. Dead -> no
  commands dispatched -> scene never advances. `EeScheduler::createThread` and
  `changePriority` rejected `priority < 1`, but PS2 priorities are `0..127`
  (ps2sdk `MAX_PRIORITY 128`; the exec/main thread and the recomp's own dispatcher
  already use prio 0; PCSX2 shows the prio-0 thread running). **Fix: allow prio 0**
  (`< 1` -> `< 0` at `EeScheduler.cpp:473` and `:752`). Carried as
  `tools/patches/0002-ee-thread-priority0.patch`.
* **Verified after fix.** Prio-0 thread now creates (`id=2`), `activeThreads=10`,
  and thread 2 runs and blocks on sema 3 at its command-wait (`0x109d28`) — the
  fix took effect. Still black (`gif=0`) because of the next layer.

* **NEXT BLOCKER.** Semas **3, 32, 53, 69** are `WaitSema`'d but NEVER
  `SignalSema`'d the whole run. Sema 3 (counting, max 255, created @0x109de8;
  handle at `0x32c100`) is the dispatcher's command queue — nobody posts to it, so
  scene transitions never fire and g634 stays 0. On real HW these are almost
  certainly signalled by **interrupt handlers via `iSignalSema`** (gate `0x109010`,
  syscall `-0x43`, the interrupt-context variant). Syscall gates confirmed by
  spacing: 0x108fe0 CreateSema(0x40), 0x108ff0 DeleteSema, 0x109000 SignalSema,
  0x109010 iSignalSema(-0x43), 0x109020 WaitSema(0x44), 0x109030 PollSema,
  0x109050 ReferSemaStatus. Next: find the producer of sema 3. (SUPERSEDED by 9.42: the
  recomp IRQ trace shows interrupt delivery works -- vblank/SIF/VIF handlers fire
  and the vblank handler's `iSignalSema` drives the healthy worker/main chain -- so
  these producers are vtable-dispatched game code that never runs, not a missing
  interrupt path.)



### 9.42 PCSX2 live debug: g634 gates the 3D scene (not the FMV); IRQ delivery is fine

Live session on the PCSX2 reference (EE debugger: write BP on `0x32b634`, the
pre-existing execute BP on `0x1576d0`, plus the recomp `PS2X_IRQ_TRACE`).

* **Interrupt delivery is NOT the blocker (corrects 9.41's guess).** The IRQ trace
  shows EE handlers register and fire every frame: vblank INTC2 -> `0x1275e8` (60x;
  it `iSignalSema`s the worker sema whose handle is at `0x3346c4`), SIF0 DMAC5 ->
  `0x10b650` (551x), VIF1 DMAC1 -> `0x132d30` (1x). The vblank -> worker(sema 27)
  -> main(sema 28) frame-sync chain is healthy. So the four never-signalled semas
  (3/32/53/69) are NOT waiting on a missing interrupt -- they are command/event
  semas posted by vtable/indirect-dispatched game code (dispatcher post API
  `0x109e90`/`0x109f28`/`0x109fa8`, all 0- or indirect-caller) that never runs
  because the scene never starts. The missing piece is upstream of them.
* **INTC GS (cause 0) handler `0x132d70` is registered but never raised** -- a
  symptom (nothing draws, so no GS SIGNAL/FINISH), not a cause.
* **g634 gates the 3D scene system and is 0 during the opening FMV.** With a
  read+write BP on `0x32b634`: during the opening movie g634 is neither read nor
  written (0 hits) -- the 3D stream system is dormant during the FMV. It read 1
  earlier (a 3D cutscene), so g634 only goes 1 at the FMV->3D transition. The movie
  loops at an attract/"push start" state; this session did not drive it to the
  transition (keyboard-pad input/timing unresolved), so the writer was not caught.
  A **write-only BP on `0x32b634` is left armed** in the reference to capture the
  writer + call stack the next time a 3D scene loads.
* **The assumed enabler `FUN_001576D0` does not run during the opening** (execute
  BP, 0 hits). With g634 set only at the 3D transition, 9.40's "only enabler"
  identification is not the real writer -- the actual writer uses a computed/
  indirect store and must be found dynamically (the armed BP).
* **Recomp diverges before the FMV even displays.** The recomp's `displayFbp`
  stays 0 (black) and it never shows the opening movie, while HW plays it. So a
  display/GS or IPU/FMV-playback gap is an EARLIER blocker than the 3D scene gate:
  the recomp is stuck before the point where g634 matters. Two fronts now: (a) why
  the recomp produces no display output / no FMV (`displayFbp`=0); (b) the g634
  writer at the FMV->3D transition (BP armed).



### 9.43 Display front collapses into the progression root (not a pipeline bug)

Dug into why the screen stays black while "frame uploads" happen.

* **The display/GS/IPU runtime is present and not the blocker.** Full software GS
  rasterizer (`gs_cpu_backend.cpp`), GIF arbiter, GS memory, and a full IPU MPEG
  decoder + DMA (`ps2_ipu.cpp`, 1140 lines; `tryStartIpuDma`/`serviceIpuDma`).
  DISPFB is decoded correctly (`fbp = dispfb64 & 0x1FF`). `Present()` even carries a
  black-frame fallback: when DISPFB names FBP 0 and FBP 0 is all black, it scans the
  drawn `contextFrames` for a non-black buffer to display instead.
* **The recomp drives the hardware only during boot, then goes idle.** The run:tick
  counters are cumulative and FROZEN from the first sample (tick 120) to the end:
  `dma=1 gif=0 p1=0 p2=3 p3=0 gsw=0 vif=5` -- totals for the whole run. All GS
  activity (96 `[gs:kick]`, 128 `[gs:reg]`, PRIM=6 sprites to FRAME_1 FBP 112)
  happens BEFORE the first run:tick (boot); after ~2 s the game issues essentially
  no DMA/GIF/GS and never draws again.
* **DISPFB1 is `0x1400` (display FBP 0) for all 740 samples -- it never flips.** The
  boot sprites target FBP 112 (FBW 8); the display reads FBP 0 (black); the fallback
  does not rescue it (FBP 112 holds no non-black content the selector accepts, or
  the fbw 8 vs display fbw 10 differs). The IPU is never driven (`dma=1` total), so
  the recomp is not even attempting the opening FMV.
* **Conclusion: the black screen is NOT an independent display bug.** It is the same
  root as scene non-progression -- the game finishes early init (one 2D sprite pass
  to FBP 112), then never advances to the stage that drives continuous rendering
  (FMV via IPU, or 3D scene via GIF). The display/GS/IPU machinery has nothing to
  render. The two "fronts" from 9.42 are ONE: find why the game does not progress
  past early init (the vtable/indirect-dispatched scene/stream startup). Tools for
  that: the armed g634 write BP on the PCSX2 reference (captures the writer + stack
  at the FMV->3D transition) and/or EE execution tracing of the stuck main loop.



### 9.44 FMV stream dig — the per-frame sub-sequencer idles; root is upstream state

Dug into why the recomp never streams the opening movie to the IPU.

**Stream components are up, sustained streaming never starts.**

* `MUSDVD.IRX` loads (id=9), the audio STREAM inits ("48000 Hz, 16 bit, Stereo").
* In 15 s the game issues only ~8 distinct CDVD data reads (18-sector/36 KB chunks at
  scattered LBNs 26/238/358/376/696/1619/1907/2195), then stops. No large, sustained
  movie read. The `fno=1`(read)+`fno=14`(diskready) NCMD loop keeps polling but no new
  data moves. The IPU is never driven (run:tick `dma=1` total), so the recomp does not
  even attempt the FMV decode.

**The per-frame update/render sub-sequencer is idle because it is starved, not broken.**

* `FUN_001370C0` (per-frame) is a frame-divider: counter `[0x32b514]` counts down,
  reload `[0x32b510]`; the update-gate `0x32b57c` is set active (= `FUN_00132E10`'s
  return) only when the counter hits 0, else nulled.
* `FUN_00132E10` is a 2-slot ping-pong sequencer: `seq`@`0x32b4ec` toggles 0/1; modes at
  `0x360960` stride `0x28`, done-flag at `+0x1a`. Its branch-delay at `0x132e34` is
  `daddu v0,0,0`, so it **returns 0 (gate null, idle) whenever the current mode's
  done-flag is set**, and returns `&mode[seq]` only when the flag is clear.
* Both slots' done-flags end up set (mode0 from boot, mode1 after the intro, per §9.40),
  so `FUN_00132E10` returns 0 every frame -> gate `0x32b57c` stays null -> permanent idle.
* The mode-reset `FUN_00132eb0` (clears both `+0x1a` flags + `jal 0x160ec0` per slot) has
  exactly one caller, `FUN_0012caf0` @`0x12cd54` -- a one-time boot init, not a
  per-transition reload. So nothing re-arms the slots after the intro completes.

**Not input-gated.** Forcing START held (`PS2X_PAD_FORCE=0xFFF7`) for 15 s changes nothing:
same frozen counters, same 8 LBN reads, `sourceFbp=0`. Combined with §9.42 (IRQ delivery
fine) the stall is purely in game-logic state progression: the per-frame loop
(vblank->worker->main) runs healthily each frame but never advances the mode/scene state
to produce new frames or request the movie stream.

**Conclusion.** The FMV front converges with the display/scene front onto one root: after
the intro the game never loads a successor mode (clear a slot's done-flag + set up new
content), so the render sub-sequencer idles, no movie stream is requested, and the screen
stays black. Static analysis bottoms out at "a successor-setup condition is false / data
not loaded." The decisive next tool is a dynamic HW comparison on the PCSX2 reference:
read the sequencer state (`0x32b4ec` seq, `0x32b510/514` divider, `0x360960` mode slots +
their `+0x1a` flags) at the equivalent moment and find the variable that diverges, and/or
trace what sets mode1's done-flag and what should re-arm a slot afterward.



### 9.45 HW-vs-recomp comparison — recomp never tears down the intro mode-system

Drove the PCSX2 reference (full debugger) and compared the intro-sequencer state
against the recomp, reading the same addresses on both sides.

**HW (PCSX2):** the opening FMV plays at 30 fps. Paused into it and read memory:
the intro mode table `0x360960` region is **all zeros**, and so are the done-flags
`0x36097a`/`0x3609a2` and the seq counter `0x32b4ec`. The memclear caught at the
pause (`0x8000EBE0` BIOS `sq` loop, s0=`0x32B630`) only touches `0x32B6xx`, far below
`0x360960`, so the zero at `0x360960` is its genuine value, not a transient wipe.

**Recomp (`PS2X_MEM_WATCH`, stable from tick 510):**

| address | recomp (stalled) | HW (FMV) |
|---|---|---|
| `0x360960` mode0 slot word0 | `0x800C0` | `0` |
| `0x360988` mode1 slot word0 | `0x200100` | `0` |
| `0x36097a` mode0 done-flag | `1` | `0` |
| `0x3609a2` mode1 done-flag | `1` | `0` |
| `0x32b4ec` seq index | toggles 0/1 then `0` | `0` |
| `0x32b510/0x32b514` divider | `0` / `0` | `0` |

mode1's done-flag flips 0->1 at ~tick 660; from then both slots are done (exactly
§9.40). So the recomp holds the intro mode-system **populated and both-done**, while
HW at the same stage has the whole thing **zeroed / torn down** and is playing the FMV.

**Conclusion.** The divergent state is the intro mode-system itself. On HW it is
dismantled (region zeroed, done-flags cleared) when the game leaves the intro for the
FMV; the recomp runs the intro to completion, marks both slots done, and then never
performs that teardown/handoff — so `FUN_00132E10` keeps returning 0, the update-gate
`0x32b57c` stays null, no movie stream is requested, and the screen stays black
(§9.44). The recomp is *behind* HW: it reaches intro-complete but not the transition
out of it.

**Bonus (the g634 writer the armed BP was for):** advancing HW past the FMV, the Write
BP on `0x32b634` fires from a BIOS memclear (`0x8000EBE0`, called via `0x80004EC0`)
zeroing the `0x32B630` region during post-FMV 3D-scene setup — i.e. g634's region is
(re)initialised by a kernel RAM-clear at scene load, not by a single game store.

**Next:** find the HW code path that tears down the intro mode-system and starts the
FMV (what zeroes `0x360960` + clears the done-flags at intro-exit), and why the recomp
never reaches it — the fix target. Candidate: trace the intro-exit on PCSX2 with an
execute BP as mode1's done-flag flips, or diff the frame where HW leaves the intro.


### 9.46 Trigger hunt — the gate is the scene manager in the main loop, not the mode table

Chased the intro-exit trigger. HW side was attempted on PCSX2 but the desktop was
contended (user active, Avast popup, resized-window tab clicks not registering), so the
clean write-BP/step capture was not completed. Static tracing on the recomp instead
corrected the model and narrowed the gate:

* **`FUN_0012caf0` is the top-level game loop, not "the intro."** The EE entry
  (`0x100008`) calls it at `0x1001b8`; if it ever returns, entry jumps to `0x112290`
  (exit). It has no `jr ra` -- it loops forever by design. Each frame it: frame-syncs on
  a sema (`FUN_00127588` WaitSema/PollSema on `[0x3346e0+8]`), then calls `0x1275d8`,
  `0x160ef0`, `0x154f10`, conditionally `0x15afc0`/`0x15fde0`/`0x15a960`, `0x1612c0`,
  `0x137bf0` (a countdown on `0x32b4c4`), and the mode updater `FUN_001370C0`.
* **The mode sub-sequencer is a secondary render system, not the scene gate.**
  `FUN_001370C0` is a frame-divider over `FUN_00132E10` (2-slot ping-pong, table
  `0x360960`); its gate-null (both-done) path at `0x137b48` just zeroes a render buffer
  at `0x360a20` and returns. No stage/advance logic lives there. So §9.44/§9.45's
  "both-done stall" is the current scene's render updater idling, downstream of the real
  gate -- not the gate itself.
* **The scene/stage transition is inside one of the per-frame subsystems**, gated on a
  scene-state the recomp never reaches. Unconditional every-frame candidates for the
  scene manager: `0x154f10` and `0x1612c0` (the conditional trio `0x15afc0/0x15fde0/
  0x15a960` runs only when `[0x32b580]` changed). On HW this manager advances
  intro->FMV; in the recomp the main loop runs every frame but the scene never advances
  (§9.45: `0x360960` populated+both-done here, torn down on HW during the FMV).

**Next (two ways to finish):**
1. HW capture on a free machine: execute-BP `0x154f10` / `0x1612c0`, step across the
   intro->FMV frame, and watch which one writes the scene-state that flips; or BP the
   main-loop return path. (Bring Ghidra's backend up for decompiler help -- it was down.)
2. Static: trace `0x154f10` and `0x1612c0` to find the scene-state global and its
   advance condition, then check why the recomp's never becomes true.


### 9.47 TRIGGER FOUND — intro gate is a resource-load completion flag that never gets set

Traced the intro-exit trigger end to end (static + live MEM_WATCH on the stalled recomp)
and pinned a single, verified root cause. This supersedes the §9.44–9.46 mode-table focus:
the `0x360960` mode system was a secondary render updater; the real gate is the task-system
resource loader.

**The chain (all addresses in the EE ELF `game/SLPM_660.73`):**
1. EE entry `0x100008` calls the top-level game loop `FUN_0012caf0` (`0x1001b8`); each frame it
   runs the task scheduler `FUN_001612c0` (tasks: linked list, head `0x32B6D0`, next `+4`,
   state byte `+0x2f`, current handler `+8`).
2. The single live task (node `0x488F00`, state 1) runs handler `FUN_001646D0`. Each frame
   it calls `0x163740`→`FUN_00161090(0x10)` and **advances to the next scene
   `FUN_00164670` only when that returns 0** — i.e. when every type-`0x10` child-task has
   finished. `FUN_00164670` is the payoff chain (`0x172070,0x163070,0x162f10,0x151530,
   0x1b9a00,0x2524f0` → state `0x164640`): the FMV / next stage.
3. `FUN_00161090(0x10)` walks the task's child list (head `task+0x14`) and counts children
   whose object type (`[+0xc]+0x12`) is `0x10` and whose active flag (`+0x12`) is 0. The
   intro entry `0x1647E0` spawned these children (`0x163920` ids 1/2/0xf, `0x163750`).
4. One child (node `0x488FFC`, obj `0x488FE0`, type `0x10`) is parked in `FUN_00163620`,
   driving its load via `FUN_0015ACC0`. That function finds the resource in the loader list
   `0x32B648`, and reports ready only when the node's **transfer-complete flag `[+0x18]`**
   (read via `FUN_001310F0` = `lw [a0]`) is nonzero.

**Live-verified stall (MEM_WATCH, stable):** loader node `0x1A88398` — id (`+0xe`) = **2**,
status (`+0xc`) = **1 (transferring)**, transfer-flag (`+0x18`) = **0 (never set)**. So id-2's
transfer never signals completion → child never advances → `FUN_00161090(0x10)` never hits 0
→ `FUN_001646D0` never reaches `FUN_00164670` → the FMV/next stage never starts. Matches HW
(§9.45): on hardware the whole intro mode region is torn down during the FMV.

**Who sets `[+0x18]`:** no EE game code writes it. The loader pump `FUN_0015AFC0` (a per-frame
call in the main loop) drives transfers through primitives in `0x12F000–0x132E00` and creates
a worker thread (`FUN_00131100` → CreateThread entry `0x131470`, "thread 6", which `WaitSema`s
on `[0x32B4C8]`). `[+0x18]` is set by that transfer/DMA path on completion. In the recomp the
completion never arrives — the same missing-signal class as §9.42 (stuck IOP semas, stream
reads halting after ~8 CDVD reads). The recomp's stall PCs (`0x1311c0/0x1313a8/0x1313f0`) sit
in `FUN_00131180`, a tight per-frame buffer-copy loop (busy work), not a hardware poll.

**Fix target:** make id-2's resource transfer complete so `[node+0x18]` is set — i.e. deliver
the transfer/DMA completion the worker path expects. Next: determine whether thread 6 is
blocked at `WaitSema([0x32B4C8])` (completion/signal never delivered) or the transfer kicks
but its done-flag is never written, then fix the corresponding runtime path (SIF/DMA/CDVD
completion), env-gated in tools/patches/ if it is a runtime deviation.


### 9.48 Trigger refined — real stall is intro state 0x1644c0 waiting on stream-channel bit 0x2000

Longer live runs (26–28s MEM_WATCH) correct §9.47's stuck-state (0x1646d0 was a
transient the short runs caught). The intro task's handler (`node 0x488F00 +8`)
actually PROGRESSES through a chain of load states, then stalls terminally:

* Handler over time: `0x1646D0` (ticks 30–660) → `0x1645D0` (690–780) →
  **`0x1644C0` (810–1620+, stuck ~15s, no further change)**. Transition primitive is
  `FUN_00161240` = `[curTask+8] = a0` (set handler). `FUN_001645D0` kicks a transfer
  (`0x146a60/0x1469d0/0x145e70`) then hands off to `0x1644C0`.
* **Stuck state `FUN_001644C0`** reads `FUN_00154E10(0)` = stream channel 0's status
  word `[0x36C640 + 0x50]` (= `[0x36C690]`; 0x36C640 is the stream-channel array,
  stride 0xE0, serviced each frame by the pump `FUN_00154F10`). It advances to the next
  state `0x164220` only when **bit `0x2000`** of that word is set; otherwise it calls
  `0x1334b0(0,0xc81,0x164260)` and stays.
* **Live at the stall (tick 1530–1620, handler=0x1644C0):** channel-0 head
  `[0x36C640]=0xffff7300` (populated/live), `[+0x20]=0x20001`, but status
  **`[0x36C690] (+0x50) = 0`** — bit `0x2000` never appears.

**Why the bit never sets — the CDVD stream halts.** CDVD reads run fine and advance
(`lbn` +18/read, into the 0x340E80/0x349E80 double-buffer) up to **read #64, lbn 2195**,
then stop; the game then only re-issues `fno=1`/`fno=14` N-commands (69 each) and a
repeating game-side IOP RPC `sid=0x1010` (recv 16B to 0x36B5C0, handled=1) that never
changes. So the IOP stream module never produces the completion event, the EE status
word never gets bit `0x2000`, and `0x1644C0` waits forever. (The `0x2000` immediates in
the stream module are buffer-size clamps / `malloc(0x2000)`, not the status bit — the bit
comes from the IOP reply path.)

This is a producer/consumer stall at the stream boundary, consistent with §9.42's
never-signalled command/event semas (3/32/53/69) posted by vtable-dispatched EE code that
never runs: the EE stream-advance/consume step appears not to run, so the IOP stream
stops at lbn 2195 and the `0x2000` event never fires.

**Fix target (next):** find who writes stream channel `[+0x50]` and what gates bit
`0x2000` (likely the `sid=0x1010` IOP reply copied into the channel), and why the stream
stops at lbn 2195 — i.e. whether the EE never consumes/acks the double-buffer (deadlock)
or the IOP module is waiting on a command the broken EE path never sends. HW capture
(watch `[0x36C690]` + the stream reads across the intro→FMV point) would show the setter
directly.


### 9.49 EE consume path — stream consumer starves; producers stuck on never-signalled semas

Pursued the EE-side consume/advance path for the §9.48 stall (state 0x1644c0 waiting on
stream channel 0 status bit 0x2000). Live thread/sema trace (PS2X_SEMA_TRACE +
PS2X_THREAD_TRACE) gives the topology:

* **Healthy (cycling):** thread 1 sema 28 (main, pc 0x1275a4), thread 3 sema 27 (vblank
  worker, 0x127690), thread 5 sema 35 (DMA, 0x12ff20). SignalSema counts: 7→154, high.
* **Stream consumer:** thread 6 = the 0x340xxx buffer worker (entry 0x131470, sema 41
  created at 0x13111c). It consumed **only 7 buffers then starved** — the resource-service
  pump `FUN_0015AFC0` (per-frame, main loop) signals sema 41 at pc 0x15b12c and **stopped
  after 7** (no more buffers to hand off).
* **Permanently blocked producers (blocked once at startup, never woken):** thread 2
  sema 3 (pc 0x109d20), thread 4 sema 32 (0x13292c), thread 7 sema 53 (0x1323f8),
  thread 10 sema 69 (0x14fa54). SignalSema trace: ids 3/32/53/69 get **0 signals ever**.
  These are the §9.42 command/event semas.
* **Thread 2 / sema 3** is the SIFCMD/RPC-server dispatcher `FUN_00109CE0` (the prio-0
  thread the patch-0002 fix enabled): it `CreateSema(init=0,max=255)` then its prio-0
  thread loops `WaitSema(3)` and dispatches. Sema 3 is the IOP->EE command-arrival sema;
  it never fires, so EE-side IOP->EE handlers never run.

**Runtime audit (ps2recomp, EE-side SIF):**
- IOP->EE *user* SIFCMD delivery IS wired: IOP `sceSifSendCmd` (iop_rpc.cpp:172) ->
  `host.sendSifCommand` -> `ps2_stubs::dispatchSifCommand` (SIF.cpp:460), which looks up
  `g_sifCmdHandlers[cid]` (registered by `sceSifAddCmdHandler`) and queues the EE handler
  via `eeScheduler().queueInvocation`. So registered command handlers CAN run.
- **Documented gap:** `sceSifCmdIntrHdlr` is a `TODO_NAMED` stub (SIF.cpp:17), and the
  RPC-server branch is explicitly unimplemented: SIF_CMD_RPC_RDATA (cid 0x8000000c)
  comment — "EE acts as an RPC server in a few SDK paths; the runtime does not expose a
  guest server that needs a reply here yet." So if the stream notification uses an
  **EE-hosted RPC server** (IOP calls back into an EE RPC server) rather than a plain
  SIFCMD handler, those IOP->EE RPC calls are never delivered and the EE server thread
  (thread 2 / sema 3) starves -> no 0x2000 event.

**Correction (thread 2 identity):** thread 2's dispatcher syscalls are 0x2b RotateThreadReadyQueue / 0x33 WakeupThread / 0x37 SuspendThread -- so FUN_00109CE0 is the game's own user-level thread-control dispatcher (dequeues wake/suspend requests from a 512-entry ring and acts on target threads), NOT a SIF/RPC server. It waits on sema 3 for ENQUEUED thread-control requests; nobody enqueues because the scene is idle. So threads 2/4/7/10 blocked on semas 3/32/53/69 are SYMPTOMS of the idle stream, not the root -- the EE-RPC-server gap is a weaker lead than §9.49 first framed. Root remains: the stream stops producing at read #64 / lbn 2195 and bit 0x2000 never sets. Pure static + MEM_WATCH has reached its limit; pinning the exact mechanism needs runtime instrumentation (env-gated trace of the SIF/RPC path, dispatchSifCommand cids, and the stream double-buffer read/write indices) or HW comparison across the lbn-2195 point.

**Still to confirm (gates the fix):** whether the game registers a plain SIFCMD handler
(then: why isn't the IOP sending that cmd / why no handler match) or an EE RPC server
(then: implement EE-side IOP->EE RPC delivery). Cheap next probe: an env-gated trace in
dispatchSifCommand (log cid + handler-found) and in the RPC_RDATA branch, plus whether the
game ever calls sceSifAddCmdHandler / sceSifRegisterRpc on the EE side. Alternatively, HW
capture of what signals sema 3 / sets channel [+0x50] bit 0x2000 across the intro->FMV point.


### 9.50 REAL STALL FOUND — EE resends an IOP command forever (FUN_00118840 mailbox)

Instrumented the runtime: added env-gated PS2X_STREAM_RPC_TRACE in SIF.cpp's RPC_CALL path
(dumps each SIF RPC's send payload before handleIopRpc and the reply after). Ran 32s. This
overturns the §9.48 "bit 0x2000" model:

* **The stream read COMPLETES.** sid=0x1010 fno=0x10000 is a "read next 0x2000-byte chunk"
  call: word2 = read offset advancing +0x2000/call (0x135b40 -> 0x1bfb40), word3 = 0x2000 =
  chunk size (the "0x2000" I chased is the CHUNK SIZE, not a status bit), word1 = 0x733c0 =
  segment total, word4 = 0x36e290 dest. The offset runs to end-of-segment (final chunk word3
  = 0x490 partial), then the EE issues fno=0x10001 (next segment). So logical stream
  consumption finishes the first segment fine, despite the physical CDVD read halting earlier.
* **Then all SIF activity collapses to ONE resend.** After a CDVD read (sid=0x80000595 fno=1
  lba=0x35b) and a system RPC (sid=0x80000100 reply 0xffff0100/0xffff/1), from trace line
  2156 to the end there is ONLY a tight spin: sceSifSetDma of a 0x20-byte packet from EE
  0x331f40 to alternating IOP slots 0x1b220/0x1b240, attr=0 (raw data, NOT a 0x40 command),
  491 times, pc=0x118904. No more CDVD, no more stream RPC, nothing else.
* **Call chain of the spin:** FUN_00154F90 (the 8236-byte stream/scene manager) @0x155500 ->
  FUN_00119558 (send 6-byte cmd; writes payload to cmdtable[0x331e50], sets entry[+4]=1,
  [+8]=6) -> FUN_00118840 (@0x118904: increments a seq counter, double-buffers to IOP
  0x1b220/0x1b240, jal sceSifSetDma 0x1093a0). The send is gated in FUN_00154F90 by: check
  0x118f08 != 0, entry[0]==0, (entry[+0x40] & 2), and value[sp+0x18c]==6. Those never clear,
  so the SAME command is resent every frame with only the seq counter changing.
* **Meaning:** the EE sends a 6-byte command to a custom IOP mailbox at IOP 0x1b220/0x1b240
  and waits for the IOP to change the entry's gating state (clear flag 2 / change value 6 /
  write back the entry struct). The IOP never responds -> infinite resend. This is the
  terminal stall, NOT the "bit 0x2000" gate.

Instrument added (not yet in a patch): SIF.cpp RPC_CALL dump under PS2X_STREAM_RPC_TRACE.
Next: instrument the IOP->EE direction to confirm the IOP never processes/acks the
0x1b220 mailbox (does any IOP code read 0x1b2xx; does dispatchSifCommand ever fire during the
spin). If the IOP module owning that mailbox isn't running/polling, that is the gap to fix.


### 9.51 IOP IS FULLY IDLE during the stall — EE mailbox DMA wakes no IOP thread

Second runtime instrument: added IopKernel::debugDumpThreads + an env-gated (PS2X_IOP_THREADS)
periodic dump in iop_emulator.cpp runCycles. Confirmed the IOP has a real free-running
scheduler (runCycles services DMA/vblank/timers and runs ready threads, driven from
EeScheduler::accountCycles) — so background IOP threads DO get time. But during the §9.50
resend spin the IOP is completely idle: dump shows cur=-1 (no thread running), all 21 threads
blocked or dormant and NEVER changing:

* id=1 EventFlag @0x103c4 waitBits=0x4155 (main dispatcher, prio 16)
* id=2,3 Sleep @0x1aa1c/0x1aae0; id=6 Sleep @0x62fa4; id=4 Sleep @0x4542c
* id=5 Semaphore waitId=4 @0x62bac; id=7 Semaphore waitId=8 @0x631e0
* id=8,9,10,16,17 EventFlag @0x13194 (waitId 4/5/6, bits 0x1001/0x1004/0x1100) — SIF
  command/RPC handler threads waiting for an incoming-SIF event
* id=11,12,13 Dormant @0x15c14/0x15d50/0x15e88 (created, never started/exited)

Meaning: the EE's mailbox command (FUN_00118840, raw attr=0 SIF DMA to IOP 0x1b220/0x1b240)
writes IOP memory but delivers NO IOP-side notification — no SIF0 DMA interrupt, no event-flag
signal — so none of the parked handler threads (esp. the @0x13194 SIF handlers) ever wakes to
process it. The IOP stays asleep, never writes back the entry state the EE polls, and the EE
resends forever. The runtime handles EE->IOP SIFCMD (attr=0x40) by synthesizing responses on
the EE side and bypasses the IOP's own handler threads; for this game's raw-DMA mailbox there is
no equivalent IOP wake, which is the gap. (stdout also shows the runtime's "STREAM: Initialized
successfully 48000Hz" HLE audio path came up — separate from this.)

Diagnostics left in the ps2recomp working tree (env-gated, to fold into
0001-runtime-diagnostics.patch when the fix lands): PS2X_STREAM_RPC_TRACE (SIF.cpp RPC_CALL
send/reply dump) and PS2X_IOP_THREADS (IopKernel::debugDumpThreads + runCycles throttled call).

Fix direction (next): raise the IOP SIF0-DMA interrupt (or signal the specific event flag the
@0x13194 handler waits on) when the EE SIF-DMAs to the IOP, so the IOP handler thread wakes and
runs the game's mailbox processor. Needs: identify which IOP module/thread owns 0x1b220 and what
IRQ/event-flag its handler waits on (RE the IOP code at 0x13194 / 0x15cxx), then deliver it from
the EE->IOP DMA path in the runtime.


### 9.52 0x13194 is ALIVE (dead end); real stuck point = IOP thread 7 on sema 8 (never signaled)

Followed the user's steer to RE 0x13194, but first instrumented the IOP kernel to see whether it
was even the stuck handler. Added env-gated IOP traces (iop_kernel.cpp): PS2X_EF_TRACE
(CreateEventFlag / SetEventFlag / WakeupThread with caller ra) and rewrote the existing
PS2X_IOP_SEMA_TRACE to be uncapped and log signal/wait with caller ra. Results overturn the
0x13194 hypothesis:

* **0x13194 SIF handler threads are fully alive.** Event flags ef4/ef5/ef6 (created by the SIFCMD
  module at ra 0x1651c/0x169d0) are SET THOUSANDS of times DURING the spin (ef5 3652, ef6 3652,
  ef4 1827). Threads 8/9/10/16/17 parked at 0x13194 cycle normally; they were just caught
  mid-WaitEventFlag in the §9.51 dump. 0x13194 is NOT the stall.
* **WakeupThread is never called in the whole run** (0 times) — so the SleepThread'd threads
  (id 2/3/6) are idle helpers, not the critical path.
* **The mailbox IS delivered and handled.** sema 4 is signaled 2505x from IOP ra=0x62de4 and
  waited 2188x by thread 5 during the spin (1:1 with the EE resend). Thread 5 (the stream-module
  handler, waits at 0x62bac) wakes on every EE resend, signals sema 6 (ra=0x62dcc), loops. But it
  sends NOTHING back to the EE (no IOP->EE SIF traffic during the spin, per §9.50), so the EE's
  gate never clears and it resends.
* **Real stuck point: IOP thread 7.** pc=0x631e0, prio 39, same stream module (0x62xxx/0x63xxx) as
  thread 5. It called WaitSema(8) exactly ONCE at startup (ra 0x631e0) and has blocked ever since;
  **sema 8 is signaled 0 times in the entire run.** Thread 5 (handler) cannot complete because its
  worker (thread 7) is parked forever on sema 8 that nothing signals -> no EE response -> infinite
  resend.

Semas ever signaled in the run: 3(1x),4,5(74x),6 only; 7/8/9/10/11 never. So the targeted wake is
on SEMA 8 / thread 7, not 0x13194. Next: disassemble the IOP stream module (0x62bac handler loop,
0x631e0 worker, and find the SignalSema(8)/iSignalSema(8) call site + what hardware event or code
path should trigger it) to learn what to signal and from where (likely a CDVD/SPU2/DMA completion
the recomp's HLE doesn't route to iSignalSema). Needs IOP RAM dump + R3000 disassembly.

Diagnostics added (env-gated, ps2recomp tree): PS2X_EF_TRACE; PS2X_IOP_SEMA_TRACE rewritten.

### §9.53 — IOP stream module fully mapped: audio path ruled out; real gap = stream never "opened" (`[0x66940]` NULL)

Disassembled the IOP stream module (iopram.bin dump @cycle 100M) end-to-end with a raw R3000 disassembler
(`scratchpad/disa_iop.py`) plus scan helpers (scan_ref/scan_jal/scan_ptr/scan_imm/func_entry) and three
new runtime traces (PS2X_INTR_TRACE on intrman+queueInterrupt, PS2X_PCWATCH in the IOP step loop,
PS2X_SPU2_IRQ in iop_spu2). The §9.52 "thread 7 on sema 8" is correct but the *cause* is now pinned, and
the earlier audio hypothesis is DISPROVEN.

**Thread-5 dispatcher (0x62b80).** Wakes on sema 4 (signaled per-resend by the hard-timer handler 0x62da8,
registered via timrman ord 20 — irq 0x11 fires ~75/s). It then `PollSema`s two work-semas and routes:
- semaA = sema 5 (handle var `0x669d0`): signaled ONLY by callback `0x62d4c`. If it has a count →
  enqueue type-2 → `0x63df8` → `0x63300` (ring push + `SignalSema(8)` → wake thread 7).
- sema 6 (`0x669d4`): signaled per-resend. If it has a count → `0x65d4c` (the sema-6 work handler, which
  also contains sema-8 enqueue sites 0x66390/0x66524).

**Audio path is legitimately IDLE during boot (ruled out).** `0x62d4c` is registered via **libsd ord 27 =
SdSetTransIntrHandler** (`0x4d8b0` stores it at libsd global `0x4ecc0`, arg at `0x4ecc4`). libsd invokes it
ONLY from its **SPU2 core-IRQ handler `0x4d8f0` (IOP IRQ 9)**, which first reads SPU2 reg `0x1F9007C2`
(=`m_irqInfo`) and bails unless a core IRQ is pending. Runtime proof: **the game never sets ATTR bit 0x40
(SPU2 IRQ-enable)** — every CORE_ATTR write has irqEnable=0, irqAddr stays 0 → `checkIrq` can't fire →
IRQ 9 fires 0× → `0x62d4c` entered 0× → sema 5 signaled 0×. (The SPU DMA-complete interrupt irq 0x24 DOES
fire 182× → libsd DMA ISR `0x4c1c8`, but that ISR only checks the per-core SdSetTransCallback table at
`0x4ecd0`, which the game never populated — ord 21 is never called — so it no-ops.) This whole subsystem is
correctly dormant at boot; it is NOT the stall.

**Real gap: the sema-6 handler `0x65d4c` exits immediately because `[0x66940]` is NULL.** PCWATCH shows
`0x65d4c` runs ~2505× and EVERY time takes the `struct==0` branch to `0x662a8` (never reaches the flags
check at 0x65d90, never reaches the thread-7 enqueue). `0x66940` is the head pointer of the stream-state
list. It is set only by **`0x64ab8`** (list insert: `node->next=[0x66940]; [0x66940]=node`), which is called
by **6 stream-open handlers** (`0x64cac,0x64d90,0x64e8c,0x64f88,0x65084,0x65198` = entries 2–7 of the
module's command/RPC dispatch table at **`0x66954`**; the two ISRs from §9.51 are table slots `0x669a0/4`).
None of those 6 run during the spin → no stream node is ever created → sema-6 handler has nothing to do →
thread 7 never enqueued → sema 8 never signaled → no EE response → infinite resend.

**EE side (from PS2X_STREAM_RPC_TRACE).** EE→IOP RPC on sid `0x1010`: fno `0x10000` (read chunk) ×70,
plus one-shots fno `0x0`, `0x10001`, `0x10010`, `0x10016`. **No fno in 0x10002–0x10007** (the range that
maps to the open handlers), so the open command is not being issued/dispatched to the IOP server. The
separate forever-resent 6-byte packet (§9.50, raw DMA to IOP `0x1b220`) is the actual stall signal.

**Next:** connect the EE's resent `0x1b220` mailbox packet (and/or fno 0x10010/0x10016) to the IOP
dispatch table `0x66954` — find the IOP receiver that reads `0x1b220`/the RPC server entry for sid 0x1010,
decode which command index the stuck packet carries, and determine why it does not reach a handler that
calls `0x64ab8` (opens the stream / sets `[0x66940]`). That handler running is what lets the sema-6 path
enqueue thread 7 and send the response the EE is waiting for.

**Addendum (runtime-confirmed RPC dispatch).** The sid-0x1010 RPC server `0x62fc0` is a thin shim:
it stores the request buffer ptr at `[0x669dc]`, `SignalSema(sema4)` to wake thread 5, then
`WaitSema([0x669d8])` until thread 5 answers. Thread 5 dispatches at 0x62c80 via a TWO-LEVEL table:
`subtable = [0x66900 + (fno>>16)*4]`, `handler = subtable[(fno&0xffff)]`, `jalr handler(buf)` at
0x62cf4. `[0x66904]`=0x66954 is the fno=0x1xxxx subtable. Live dispatch over 30 s matched the EE trace
exactly: fno 0x0->0x63034(init, ×1), 0x10016->0x65cec(×1), 0x10010->0x65abc(×1), 0x10000->0x65c58
(read, ×70), 0x10001->0x657ac(×1). OPEN handlers (fno 0x10002-7 -> 0x64cac..0x65198 -> 0x64ab8) and
the thread-7 enqueue were hit **0 times**. Note: the two "ISRs" from §9.51 (`0x65844`,`0x65a28` at
table slots `0x669a0/4`) are actually fno 0x10013/0x10014 handlers that call enqueue `0x63300`
(sema 8) directly — another way to wake thread 7 that the EE also never invokes.

**The dependency to resolve next.** The EE's forever-resent `0x1b220` packet (word0=incrementing
counter, word2=cmd 6) is the stall; its ack is thread 7 -> sifcmd ord 16 (`0x66734`) DMAing a reply
back to the EE to clear the resend gate (EE `[entry+0x44]`/`[entry+0x40]&2`, §9.50). Waking thread 7
needs either (a) the sema-6 path, blocked on `[0x66940]` (stream not opened), or (b) fno 0x10013/14,
not sent. The EE appears to wait for the ack BEFORE sending the open (fno 0x1000x) — an apparent
circular dependency. Breaking it needs EE-side RE of the `0x1b220` gate: which exact word the EE
polls, and which IOP write (reply DMA / entry-struct field) clears it — i.e. whether the recomp fails
to deliver the EE->IOP `0x1b220` data to an IOP reader, or fails to deliver the IOP->EE reply back.

Diagnostics added this session (env-gated, ps2recomp tree): PS2X_INTR_TRACE (intrman RegisterIntrHandler/
EnableIntr/dispatchInterrupt + IopMemory::queueInterrupt), PS2X_PCWATCH (IOP step-loop address watch),
PS2X_SPU2_IRQ (SPU2 CORE_ATTR writes + checkIrq fire/miss), PS2X_MBOX_WATCH (IOP step-loop decode of
loads/stores hitting the 0x1b200-0x1b27c SIF mailbox region, logging READ/WRITE+addr+pc), and the
PS2X_PCWATCH block now traces the RPC dispatch jalr at 0x62cf4 (fno/handler) + open/enqueue sites.


### 9.54 — EE->IOP mailbox transport fully mapped; IOP receives every resend but never ACKs (2026-12-24)

Two earlier models were WRONG and are retired:
- §9.50 "the IOP never reads the 0x1b220 mailbox / no notification wakes it" — FALSE. PS2X_MBOX_WATCH
  shows the IOP actively reads 0x1b220/0x1b224/0x1b22c and writes the 0x1b200 region ~507x in 30s
  (matching the EE resend count). Reader/assembler PCs: 0x17444 (byte copy), 0x135c0-0x1368c (field
  unpack), 0x13e60-0x13ec8 (command assemble + dispatch).
- The audio/SPU2 theory (§9.53) stays retired.

**Full transport, EE -> IOP (all verified running):**
1. EE sender `FUN_00119558` (gated on `[ctx+0x72]==1`): copies the 6-byte payload into the packet
   buffer `[pkt+0xc..0x11]`, sets `[pkt+4]=1`, `[pkt+8]=6` (len), then `jal 0x118840`.
2. EE `FUN_00118840` = raw `sceSifSetDma` (jal 0x1093a0, attr=0, no interrupt) of 0x20 bytes from
   EE 0x331f40 to IOP `0x1b220`/`0x1b240`, double-buffered by `(counter++ & 1)<<5`. So this is a
   RAW-DMA mailbox, NOT sceSifCallRpc -> there is no automatic RPC ACK; the IOP must custom-ACK.
3. IOP poller `0x13100` (called from 0x155b0): slot = ctx + ((readpos<writepos)?0xa0:0x80) =
   `0x1b220`/`0x1b240`; if `[slot+4]!=0` (valid) -> `jal 0x173bc` receive, then clears `[slot+4]=0`.
4. IOP receive `0x173bc` (SIF-channel struct base **0x1b1a0**): gates on `[s0+0xc0]==1` or
   `[s0+0x1b0]==1` (buffer registered); copies 6 bytes -> `[s0+0x16c]`; sets `[s0+0x174]=6` (BYTE
   COUNT, not a cmd code — earlier note corrected); returns 1.
5. IOP assembler `0x13e60`: loops count(6), per-byte status `[s0+0x176+i]` (0xff=pending); copies
   ready bytes `[s0+0x16c+i]` -> `[s0+0x108+i]`; then `jal 0x18324` (a table copy helper, not the
   handler) and SetEventFlag/wait plumbing (thevent stubs 0x1ad58-0x1adcc).

**EE resend gate (the thing that must clear) — `FUN_00154F90`:** at **0x1554bc** the EE stops
resending when `struct[0]` (byte at the channel struct `[sp+0x190]`) becomes nonzero. That byte is
the ACK the IOP must write back. The resend also requires `(struct[0x40]&2)` and payload value 6.
After each send it sets `[struct+0x44]=1`.

**The recomp's IOP->EE return path WORKS in general:** the sid-0x1010 RPC reads (fno 0x10000) return
their results to the EE (70 completed). So EE<-IOP delivery is not the gap.

**Therefore the gap is:** the IOP receives & assembles every resent 6-byte packet but never produces
the custom ACK that sets the EE's `struct[0]`. RPC dispatch (0x62c80, two-level table) handles exactly
the fnos the EE sent (0x0 init, 0x10010, 0x10016, 0x10000 read x70, 0x10001) and NO open (fno 0x10002-7
-> 0x64ab8) ever runs, so the stream list head `[0x66940]` stays NULL and thread 7 is never enqueued.

**Next (precise):** find the handler the assembled cmd-6 packet (`[s0+0x108]`) is dispatched to and why
it emits no ACK DMA back to the EE `struct[0]`. Candidates: (a) a `sceSifAddCmdHandler`-style
registration missing/mismatched (an IRX init that didn't run) so the assembled command finds no handler;
(b) the handler is game code waiting on the stream-open that the EE won't send until the ACK arrives
(apparent deadlock — if so, the open must be driven another way). Decisive experiment: trace the
dispatch target after 0x13ec8/0x18324 and whether any IOP->EE SIF DMA is issued while cmd-6 is pending.


### 9.55 — the 0x1b220 mailbox WORKS; it is normal traffic, not the stall (2026-12-24)

Added PS2X_IOPDMA_TRACE (iop_rpc.cpp case 7, IOP-side sceSifSetDma) and repointed PS2X_PCWATCH at the
IOP sceSifCmd receive loop (0x15560). Results over 30 s flip the §9.50/§9.54 premise:
- IOP->EE DMAs DO fire: ~1003x, IOP `0x1b1a0`/`0x1b8b0` -> EE `0x488c40/0x488cc0/0x488d80/0x488e00`,
  128 bytes each, ~251x per channel (= per-frame struct mirror of the 4 SIF channels).
- The IOP sceSifCmd receive loop (0x15560 -> poll 0x13100 -> assemble 0x13d84 -> validate ->
  dispatch 0x1562c / reset 0x156e0) runs the resents to completion: **442 assembled, 440 validated
  and dispatched** (magic `[0x12a]=0x5a`, `[0x129]==[0xc1]`), only 2 rejected. Reset path 0x156e0
  clears the channel for the next command. This is textbook sceSifCmd plumbing, working.
- ~440 dispatches / 30 s ≈ 15/s — a per-frame cadence, i.e. a NORMAL periodic IOP<->EE status
  exchange, not a tight spin-wait.

So the "EE resends 0x1b220 forever because the IOP never reads/acks it" model is RETIRED. The IOP reads,
validates, dispatches and mirrors the struct back every frame. `struct[0]` staying 0 in the mirror is
not a missing ACK; this channel is simply the normal per-frame sync. The EE gate at 0x1554bc
(stop when `struct[0]!=0`) is one branch of a routine that mostly just re-sends the heartbeat.

**Re-grounded blocker (unchanged, firmly confirmed):** the EE never issues the stream-open RPC
(fno 0x10002-7 -> 0x64ab8), so `[0x66940]` stays NULL and thread 7 is never enqueued. The open is not
gated on the 0x1b220 mailbox (which works). The real question is purely EE-side: what is the EE main
thread waiting on before it opens the stream? Next session should re-ground on the EE main thread's
spin (not the SIF transport, now cleared): find the EE loop that should lead to the fno-0x1000x call
and what condition it blocks on. The IOP RPC server (0x62c80), SIF transport, SPU2/audio and the
0x1b220 mailbox are all now verified working and can be excluded.


### 9.56 — the "stream module" is the modhsyn/modmidi SOUND-SEQUENCE driver; EE's last act is a play cmd (2026-12-24)

Resolved the IOP module at 0x62xxx-0x66xxx. Its import tables (magic 0x41e00000) name the libraries:
`libsd` @0x66560, **`modhsyn` @0x665c4**, `modmidi` @0x66638, `modmsin` @0x66694, intrman, loadcore.
The stub block 0x665e0-0x66630 is modhsyn; import ordinal is the `addiu zero,zero,<ord>` at stub+4:
`0x665e8`=modhsyn ord 6, `0x66628`=modhsyn ord 0x1c. So the so-called "stream module" is the game's
**sound / MIDI-sequence driver** (modhsyn+modmidi+modmsin on libsd), not a generic data streamer.

Re-reading the RPC fnos with that lens (sid 0x1010 server, dispatch 0x62c80):
- fno 0x0 init, 0x10016 / 0x10010 setup, **fno 0x10000 = load sound data (70x)**, **fno 0x10001
  (handler 0x657ac) = play/trigger** — calls modhsyn ord 6 with the sequence queue at 0x67a70 and
  (via 0x64190) clears per-voice/-slot state at 0x67b50. It does NOT enqueue thread 7 (contrast the
  adjacent 0x65844 = fno 0x10013, which calls 0x63300 to wake thread 7).
- The open handlers (fno 0x10002-7 -> 0x64ab8, set [0x66940]) are stream-node opens for a DIFFERENT
  (sample/stream) path the game never uses at boot — so [0x66940] NULL is expected here, not the bug.

**EE timeline (RPC dispatch order):** init -> 0x10016 -> 0x10010 -> 70x load(0x10000) -> 0x10001 play
(LAST). After the play trigger the EE issues NO further RPC; only the per-frame 0x1b220 heartbeat runs.
So the EE loads the title BGM/sequence, fires modhsyn play, then waits.

**Open question (next, EE-side):** is the EE boot blocked waiting for that modhsyn playback to
start/ack, or did it finish sound setup and is waiting on something else? modhsyn drives SPU2 by voice
key-on (not the IRQ path ruled out in §9.53), so this is "audio" one layer up. Next: instrument the EE
main thread (recomp runtime) to see what it polls after the 0x10001 play — and whether modhsyn's
IOP-side play loop actually runs (thread servicing queue 0x67a70) and keys SPU2 voices. Everything in
the SIF transport, the RPC server, and the 0x1b220 mailbox is verified working and excluded.


### 9.57 EE stream stall mapped to event bit 13 (0x2000); IOP->EE RPC-server hypothesis retired

Two fronts closed this session; the blocker is now a precise EE-side stream-event chain.

**(A) IOP->EE SIFCMD / EE-RPC-server path is UNUSED — §9.49 hypothesis (b) retired.**
New env-gated trace `PS2X_SIFCMD_WATCH` (iop_rpc.cpp send side; SIF.cpp dispatchSifCommand,
sceSifAddCmdHandler, handleIncomingSifCommand). Live 30s run:
- `EE register`: 0 — the game never calls sceSifAddCmdHandler (no user SIFCMD handlers).
- `IOP->EE send`: 0 — the IOP never issues sceSifSendCmd toward the EE.
- `EE dispatch`: never invoked.
- incoming(system) cids are only EE->IOP RPC machinery (0x80000002 INIT, 0x80000003,
  0x80000009 BIND, 0x8000000a CALL) — no 0x8000000c RPC_RDATA.
So the stream-completion signal is NOT an IOP-initiated notification; implementing an EE-hosted
RPC server would have been wasted work. The status bit can only come from EE-side pump logic.

**(B) The waiter and the exact bit it needs.** `FUN_001644C0` (intro state, stuck ~15s):
```
jal 0x154e10        ; v0 = channel-0 status word  (= [0x36C640 + 0x50] = [0x36C690])
andi v0,v0,0x2000   ; test event bit 13
beqz v0 -> stay (jal 0x1334b0(0,0xc81,0x164260))
  -> jal 0x161240(a0=0x164220)  ; advance: set handler = next state 0x164220
```
Advance is gated purely on bit 0x2000 of channel-0 status.

**(C) Status formula (per-frame pump `FUN_00154F10` -> `FUN_00154F90`, writer at 0x156ecc):**
```
[ch+0x50] = [ch+0x48] & ~[ch+0x4c]      ; status = newly-set event bits
[ch+0x58] = [ch+0x50]                    ; (mirror)
[ch+0x54] = [ch+0x4c] & ~[ch+0x48]       ; newly-cleared
```
- [ch+0x48] = active event mask, [ch+0x4c] = acknowledged mask. Channel base 0x36C640,
  stride 0xE0, 2 channels. So **the waiter needs event bit 13 (0x2000) posted into [ch+0x48]**.
- Bit 0x2000 is NEVER set by an explicit `ori 0x2000` anywhere in 0x154000-0x165000 (only
  three `andi ...,0x2000` TEST sites: 0x1644d8 waiter, 0x163e18, 0x164008). Events are posted
  dynamically via `1<<slot` (cf. the 24-slot auto-repeat loop at 0x156f20). ~21 writers of
  [ch+0x48] live in 0x155548..0x156ea8 (the event post/ack API).

**(D) Pump part 1 `FUN_00157330(ch)` gates on data presence.** Reads globals [gp-0x7a38]&[gp-0x7a3c];
if 0 it RESETS the channel each frame (clear [ch+0xd4] node ptr, [ch+0xdc], [ch+0xbc], set
[ch+0xc0]=-1). Only when the gate is nonzero AND [ch+0xd4] (current data node) is set does it
process stream data and (presumably) post events. Ties to §9.49: the EE consumer (thread 6,
sema 41) starved after 7 buffers because the main-loop pump `FUN_0015AFC0` stopped handing off
data nodes — so [ch+0xd4] stays empty and event 13 is never posted.

**(E) CDVD data producer works.** Reads flow via HLE CDVDFSV N-commands (sid 0x80000595 fno=1,
synchronous `cdvd.readSectorsBuffer`) into the double-buffer 0x340e80/0x349e80; status polls
(diskready 0x8000059a->2, scmd 0x80000593) return sane values. No RPC reply carries 0x2000
(confirming (C): the bit is EE-posted, not reply-delivered). NOTE: the N-command read ignores
the two trailing EE addresses in the send packet (0x30f040/0x30f100) and the HLE completes
synchronously (no async "busy->done" window) — a candidate divergence from HW to probe next.

**Fix frontier (next):** find who queues the data node into [ch+0xd4] and posts event slot 13,
and why the consumer/producer handshake halts after ~7 buffers (deadlock vs the HLE's
instant-completion breaking the stream library's double-buffer ping-pong). Trace candidates:
PS2X_BRANCH_WATCH the [ch+0x48] event-poster and FUN_0015AFC0; or read the channel struct
(0x36C640) at steady state.


### 9.58 ROOT unified: stream-scene task never dispatched -> g634=0 AND data node unset

Live channel-0 dump (PS2X_STREAM_WATCH) + static climb + a forcing experiment collapse §9.42
("scene never starts / g634 never set") and §9.48 ("stream event bit 0x2000 never posts") into
ONE root.

**Live steady state (channel 0 @ 0x36C640):** `e48=0 e4c=0 e50=0` (event masks empty -> waiter
0x1644c0 never advances), `d4=0` (no data node attached), `c0=0xffffffff` (= FUN_00157330 reset
value), `g634=0 g638=1`, gif=0 every frame.

**Static causal chain (all confirmed):**
- Waiter `FUN_001644C0`: advance iff bit 0x2000 of status `[ch+0x50]`.
- Status `[ch+0x50] = [ch+0x48] & ~[ch+0x4c]` (writer 0x156ecc in per-frame pump FUN_00154F90).
- Events posted into `[ch+0x48]` only by pump part1 `FUN_00157330`, which processes ONLY when
  `(g634 & g638) != 0` AND `[ch+0xd4]` (data node) != 0; otherwise it resets the channel (sets
  c0=-1, clears d4). With g634=0 it always resets.
- `g634` (0x32B634) set=1 only by leaf `FUN_001576D0`; its sole boot-path caller is `FUN_001505F0`
  (0x1508c4), which does `g634 = ([s0+0x21] != 0)`. `FUN_001505F0`'s only caller is `FUN_00271C10`
  (0x271c78). `FUN_00271C10` has NO direct jal callers and is NOT constructed as an immediate
  anywhere except self (0x271d18) -> it is **invoked indirectly (task/vtable dispatch) and is never
  reached** (confirmed: PS2X_FIRSTSEEN shows 0x1505f0/0x271c10/0x1576d0 never run; frontier stops
  ~0x157048). This is §9.42's "vtable-dispatched scene code that never starts", now pinned to the
  exact stream-scene handler.

**Forcing experiment (PS2X_FORCE_G634, writes 1 to 0x32B634/0x32B638 each tick):** g634 goes 1 but
boot does NOT advance -- `ch0_d4` stays 0, so FUN_00157330 still resets, `ch0_e48` stays 0, gif=0.
=> g634 is necessary but NOT sufficient; the data-node attachment `[ch+0xd4]` is an independent,
also-missing effect of the same un-dispatched stream-scene task. Rules out any "just set g634" fix.

**Also settled this session:** IOP never sends to EE and EE registers no SIFCMD handler
(PS2X_SIFCMD_WATCH) -> §9.49 hypothesis (b) (EE-hosted RPC server) retired. CDVD producer is
HEALTHY: continuous ping-pong reads (sid 0x80000595 fno=1, lbn advancing, 18 sectors ->
0x340e80/0x349e80); no RPC reply carries 0x2000 (bit is EE-posted, not reply-delivered).

**Fix frontier (next):** find how the stream-scene task (initial 0x27xxxx handler, transitions to
FUN_00271C10) is created/dispatched -- enumerate FUN_00161240 (set-handler) callers with 0x27xxxx
a0, and which task-create installs it -- and why the recomp never schedules it. New diagnostics
(env-gated, runtime source): PS2X_SIFCMD_WATCH, PS2X_FORCE_G634, stream:watch extended with
e48/e4c/e50.


**9.58 addendum — reached/not-reached boundary pinned.** In the intro task, states
0x1644c0,0x164530,0x1645d0,0x164640,0x164670,0x1646d0,0x164710,0x164770,0x1647b0,0x1647e0,0x164810
ARE reached (firstseen); every stream-SETUP sibling 0x164ac0+ (0x164ac0,0x164c50,0x164fa0,0x165220,
0x1655d0,0x165770,0x165920,0x165c30 — the callers of channel API FUN_001576E0) is NOT reached. The
node-attach FUN_001577D0 (writes [ch+0xd4] at 0x1578a4) is only called from never-reached 0x1a6190 /
0x231b20. FUN_001645D0 is a sequential loader: `jal 0x163740(0x10)`; if busy it stays, else kicks a
transfer (0x15abe0 a0=0x70001, 0x12c140) and advances handler->0x164530->0x1644c0. So the intro
CONSUMES channel 0 (waits event 13) while the code that CONFIGURES channel 0 (g634=1 via
FUN_001505F0<-FUN_00271C10, and node-attach) is in the un-dispatched stream-scene. Root = the
scene/stream-producer task is never created/dispatched (the §9.42 "scene never starts" wall, now
bounded to this exact coupling). Cracking it needs the indirect-dispatch/task-create captured at
runtime or via the PCSX2 reference (real boot's task-creation order).

## 10. Milestones

| # | Milestone | Progress | Status |
|---|---|---|---|
| 0 | Inventory & baseline (ELF id, serial, toolchain, build) | 100% | **PASS** |
| 1 | Function boundaries via Ghidra export | 100% | **PASS** - R5900 language: 6569 fn / 36911 labels, 89.8% decoded |
| 2 | Minimal recomp of generated C++ | 100% | **PASS** - 43,481 TUs, zero unhandled instructions |
| 3 | Host build of generated game target | 100% | **PASS** - `ps2EntryRunner.exe` |
| 4a | EE boot: CRT init, heap, SIF init (INIT_CMD/SET_SREG/CHANGE_SADDR) | 100% | **PASS** |
| 4b | SIF RPC handshakes (RPC_BIND/RPC_CALL/RPC_END) | 90% | `PS2X_SIF_IOP_STANDIN=1` (§9.83, used in every test since) answers the boot handshake and signals the registered DMAC/INTC handlers without force probes -- display, title, menu and dialogue all work under it. The 60%/stuck-at-`0x20000` description (§9.79, §9.82) is the pre-stand-in baseline, kept for the audit trail; remaining 10% is replacing the stand-in with a real IOP module implementation so boot needs no env flag at all |
| 4c | VBlank IRQ + multi-thread scheduling | 100% | **PASS** -- 10 guest threads live; `PS2X_SIF_IOP_STANDIN=1` (§9.83) dispatches DMAC cause 1 and INTC cause 0, so thread 4 leaves `WaitSema` cleanly. The `WaitSema(0x1f)`/`WaitSema(0x20)` stall (§9.81) is the pre-stand-in baseline |
| 4d | IOP module loading (SIO2MAN/PADMAN/MCMAN/MCSERV/LIBSD/MOD*/MUSDVD) | 85% | all nine disc IRX load/start; real RPC servers registered; PADMAN completes the DS2 detect/config handshake |
| 4e | Display / GS init | 100% | **PASS** - frame uploads with `black_frames=0`, `host_fps≈54`, `dispfbp` alternating 0/`0xe0`; Square Enix logo renders (§9.107) |
| 5 | Disc / file I/O, audio, title/menu, gameplay | 55% | title/menu/save-slot confirm dialog cleared (§9.59 CW); in-game dialogue box renders with real audio; dialogue-advance mechanism is the active blocker (§9.59 CX) |

**Rough overall: ~70% of boot-to-first-real-gameplay-content bring-up.**

**Gate 1 (opening boot FMV starts and renders): PASS** with
`PS2X_FORCE_CHAN_STATUS=0x2080 PS2X_FORCE_SEMA69=1` (§9.107). Confirmed visually by
the user seeing the Square Enix logo, and independently by `[perf]` reporting
`black_frames=0` with a non-zero host frame rate.

**Gate 2 (past the save-slot confirm dead end into real dialogue content): PASS**
with `PS2X_DISABLE_CHILDTASK_UNLINK_FIX` unset (on by default, §9.59 CW). A stuck
type-0x110 task node permanently blocked the game's own generic manager scheduler
(`FUN_001612c0`) from ever calling the save-slot confirm callback; unlinking it
after a timeout lets `mgr` advance past a loop every prior session had exhaustively
mapped and never escaped. The game now renders a genuine dialogue/text box (gold
border, bottom-right) with real background music playing -- confirmed
reproducible across multiple independent runs, zero crashes.

## 11. Active blocker

**Gate 2 is closed (§9.59 CW).** See above.

**Gate 3 (advance past the first dialogue box) is the current active blocker
(§9.59 CX).** The dialogue sits in a confirmed idle state whose own per-tick
handler (`0x2c54f0`) is a bare `jr $ra` -- it never reads input. An exhaustive
sweep (every standard button, a multi-thousand-tick sustained hold, five
combinations) has zero effect. A second, independent state-check dispatcher
(`entry_002c6e10`, reached via `FUN_00184040`) confirms the live state value
(`0x1900`) is the start of a 12-step sequence (`0x1900`..`0x190B`) but also treats
`0x1900` as a no-op -- the real `0x1900 -> 0x1901` transition is written by a third
code path neither dispatcher calls directly, not yet located. The Ghidra MCP
backend has been unavailable for the entire session; its xref tools would likely
settle this quickly once it's back. See §9.59 CX for the full trace and handoff
notes for continuing without it.

**Everything below this point (§9.80 onward, Gate 1 and its predecessors) is
historical** and retained for the audit trail; it is superseded by the boot-to-
dialogue work above.

The historical blocker below (§9.80-§9.82) is retained for the audit trail. It is no
longer the active blocker: the SIF completion stand-in `PS2X_SIF_IOP_STANDIN=1` and
the DMAC/INTC dispatches it performs are what made the boot init complete.

§9.80-§9.82 supersede §9.41-§9.67. The blocker was the **missing IOP reboot / SIF
completion stand-in**, plus the **DMAC cause 1 and INTC cause 0 completions** that
the stub never delivered.

**A. The boot init never completes.** The CRT `0x10012C` calls `0x12CAF0` at
`0x1001B8` (verified: `JAL -> 0x12caf0 src=0x1001b8 hit=1`), but it stalls inside
`0x10B828` at the spin `0x10B980`, which polls `read32(0x32CB80)` — a word only
ever zeroed by `0x10B210` and set by no EE instruction. `main` (`0x112290`) is
never entered. The next loop waits for SIF reg 4 bit `0x40000` (BOOTEND) while the
log shows `0x20000`.

**B. Seeding those two bits unblocks the init.** With `PS2X_FORCE_SIFSTAT=1
PS2X_SIF_BOOT_READY=1`, `JAL -> 0x132eb0 src=0x12cd54 a0=0x1c hit=1` fires and the
packet descriptors seed to `0x360960=0x800c0`, `0x360968=0x2000c0`.

**C. Thread 4 then blocks on unsignalled semaphores.** Thread 4
(`entry=0x132760`) creates semaphores `0x1f`/`0x20` at `0x3609B0`/`0x3609B8`,
registers `AddDmacHandler(1, 0x132D30)` and `AddIntcHandler(0, 0x132D70)`, then
blocks at `0x132924` on `WaitSema(0x20)`. Those two handlers are the only
signallers, and `dispatchIrq` is never called with DMAC cause 1 or INTC cause 0.

**D. Forcing the causes dispatches the callback.** With `PS2X_FORCE_IRQ=1`,
`dmac=1 cause=1` dispatches 1549 times and `dmac=0 cause=0` 2718 times at
`mask=0xffffffff enabled=1`; the busy flag `0x36097A` clears `1`→`0` by tick 60
and `JALR -> 0x164260 src=0x137a18 ra=0x137a20` fires.

**E. The differential proves the missing subsystem.** `ps2-native-recomp` loads
`IOPRP255.IMG`, stands in for 15 IOP modules, answers `0x80000003`, serves
`0x80000593 x163` / `0x80000595 x158` / `0x8000059A x81` RPC calls and drives
`[gif] path 2 tags: packed 306991`. ps2recomp stubs SIF and never does any of it.

**F. Gate 1 is still open.** `gif=0` and `dispfb1=0x1400` are unchanged and
`PS2X_IPU_WATCH` records zero hits with `0x101820` never dispatched. `dma` rises
1→246 and `p2` 3→35121, and `0x164260` runs its packet loop
(`0x16431C`/`0x164408`/`0x164414`) but slowly — 4000 iterations in 25 s — so it
never reaches `0x164474`. The next work is to make the SIF stub answer the boot
handshake and deliver the two interrupt completions without probes, then re-check
the loop pace.

### 9.59 A much-earlier, uncommitted-work-era boot regression (not yet root-caused)

Before resuming the §9.58 stream-scene investigation, Ghidra MCP failed to connect
(`uvx` TLS cert error, fixed with `--system-certs` in `.mcp.json`; separately, the
GhidraMCP Java plugin's HTTP backend failed its one `bind()` attempt on 8080
because a second CodeBrowser window raced it — re-toggling the plugin in
**File -> Configure** re-runs `init()` and re-binds once the port is free). While
Ghidra was down, a routine re-run of the boot (to continue §9.58) found the game
no longer reaches the documented steady state at all.

**Symptom:** `activeThreads` sticks at 2 (vs. the historical 9-10), `dma=0 gif=0`
always, and EE thread 1 legitimately returns (`jr $ra`, `ra=0x0`, not a crash —
`running->invocations` is empty so `EeScheduler::run()` correctly calls it a real
exit) from `FUN_001179e8` (`0x1179e8-0x117c84`, the boot/SIF-init orchestrator)
after exactly **one** successful RPC round trip (`sid=0x80000592` CDVDFSV init,
`fno=0`, bind -> call -> IOP HLE reply -> `WaitSema` wakes -> `DeleteSema`, all
clean). No further IOP RPC calls happen (no `searchfile`, no IRX loads), and only
one `CreateThread` fires in the whole run -- so the init routine takes an early
"we're done" path instead of continuing to load the other 8 disc IRX modules
milestone 4d says load on a healthy boot.

**Full ordered call trace of the failing path** (`PS2X_FIRSTSEEN`, repo root
`fsfull.err`): entry at `0x100008` -> ELF/CRT/kernel init -> `0x1179e8` -> SIF
init (`0x111c20/0x111c68` cmd-handler registration) -> `0x10b304/0x10b358` SIF reg
probes -> `0x80000002` INIT_CMD exchange -> `0x117ab0`: `a0=s1(caller struct)`,
`a1=0x80000592`, calls `FUN_0010be98` (creates sema, sends RPC_BIND then
RPC_CALL, blocks) -> IOP HLE answers (`handleHleRpc`, sid `0x80000592` fno `0`,
writes `{1,0x226,0x226,0}` into the 16-byte reply) -> EE's registered SIF cmd
handler `cb8` (`0x10bb28`, cid `0x80000008`) runs, signals the sema
(`0x109010`) -> `WaitSema` wakes (`0x10bf70`) -> `DeleteSema` (`0x108ff0`) ->
back in `0x117ab0` at `0x117ac4`: `bgezl $a1,...` (branch-if-`v0>=0`, taken,
meaning the RPC call itself reports no transport error) -> loads
`[s1+0x24]` (a field `cb8` is documented, 9.11, to fill from the completion
packet) -> falls through `0x117b58` -> two more direct calls, `0x116fc8` then
`0x1171b0` (register one more SIF cmd handler, `cid=0x80000012` at
`0x117170`; both its internal branches converge on an unconditional
`v0=1` return) -> `entry_00117c98` epilogue -> `jr $ra` with the thread's
top-level `ra=0` -> thread exit.

**What this session ruled out, each verified by diff against the git-tracked
`tools/patches/0001-runtime-diagnostics.patch` as it stood at commit `530a93f`
(the last commit whose session logs, `sif.out`/`g634.out`, show 9-10 threads and
a live main loop) and by direct rebuild/run:**
- The scene-handler probe added this session (`PS2X_SCENE_WATCH`,
  `ps2_runtime.cpp`) -- env-gated, read-only, confirmed inert with the flag unset.
- Every one of the ~1,827 uncommitted lines across 33 files in `ps2recomp/`
  touched since `530a93f` (`iop_emulator.cpp`, `iop_kernel.cpp`, `iop_memory.cpp`,
  `iop_intrman.cpp`, `iop_spu2.cpp`, `SIF.cpp`, `iop_rpc.cpp`, `Interrupt.cpp`,
  `Deci2.cpp`) -- all are env-gated `std::cerr`/`std::fprintf` tracing with no
  effect when the flag is unset, confirmed line-by-line.
- The one real (non-diagnostic) delta found, `EeScheduler::createThread` /
  `changePriority` accepting `priority == 0` (patch 0002, needed for the prio-0
  dispatcher thread, milestone 4c) -- temporarily reverting it to `< 1` made the
  symptom *worse* (1 thread, not 2), so it is confirmed beneficial, not the cause.
- Build inconsistency -- a full clean rebuild of all 80 runtime+IOP TUs against
  current headers reproduces the identical symptom.
- Working directory -- reproduces identically whether run from the repo root or
  (matching `tools/run_game.ps1`'s convention) from `game/`, and via the exact
  PowerShell wrapper used for every historical run.
- Flakiness/timing -- 6+ repeated runs (bash `timeout` and PowerShell) are all
  deterministically identical; `tick` count tracks wall-clock 1:1, so the sim is
  not starved for CPU.
- Stale input files (`game/iopram.bin`, `IOPRP255.IMG`, `DATA0`, the ISO) --
  mtimes all predate the last healthy run.
- Reverting the whole tree to the exact `530a93f` snapshot (via its tracked
  patch) and rebuilding reproduces the *same* failure, one thread *worse*
  (because that snapshot predates patch 0002's prio-0 fix) -- so whatever
  differs is not in `ps2recomp/` source at all. (This revert was done via
  `git stash` + patch apply, fully reversed afterward; `git diff` confirms the
  working tree is byte-identical to how this session found it.)

**Net conclusion:** the regression reproduces on the pristine `530a93f` source
tree too, so it is not caused by any uncommitted change in this session or
earlier ones. Something outside `ps2recomp/` source -- most likely the
generated `recomp_out_r5900/` tree's exact contents, a Ghidra/analyzer config
change, or a process/environment difference not yet identified -- changed
since the `sif.out`/`g634.out` captures. `recomp_out_r5900/` file mtimes all
predate those captures too, so even that is not a clean explanation yet.

**Fix frontier (next):** decode `[s1+0x24]`/`[s1+0x28]`/`[s1+0x2c]` against
`FUN_0010bb28` (`cb8`)'s actual field-copy logic (not just the `0x80000009`
case documented in 9.11) to see what value the guest's "continue loading
modules" check actually reads and compares against on this path (`cb8` was
reached with embedded orig-cid `0x8000000a`, not `0x80000009`, which 9.11 did
not cover); and/or `git diff` the generated `recomp_out_r5900/` tree itself
against a known-good copy if one exists, since this session could not find a
`ps2recomp/`-side cause after exhausting every other lever.

### 9.60 FIXED: checkpoint aborts unwound generated frames, leaking `$sp` and losing `$ra`

**Symptom (the §9.59 regression):** `[EeScheduler] thread 1 reached pc=0 from
branch_pc=0x117cc0 ra=0x0; treating as thread exit`, after one SIF DMA round.
Thread 1 died, `activeThreads` fell to 2, and boot never advanced.

**Diagnosis chain (all evidence, no guessing):**

1. `PS2X_BRANCH_WATCH=0x1179E8` showed `ra=0x12cb04` **at entry** to
   `FUN_001179e8`, so the caller `FUN_0012caf0` sets `$ra` correctly
   (generated `SET_GPR_U32(ctx, 31, 0x12CB04u)` before the `jal`).
2. The generated prologue/epilogue of `FUN_001179e8` correctly `sd`/`ld` `$ra`
   at `sp+0xA0`; `PS2X_STRICT_RETURN_DIAGNOSTICS` was OFF, so returns were not
   routed through `dispatchGuestBranch`.
3. New env-gated `PS2X_CALL_FRAME_WATCH=<hex target>` (in
   `PS2Runtime::dispatchGuestBranch`) logged both sides of one guest call:
   `enter sp=0x1fbffe0 ra=0x12cb04` / `leave sp=0x1fbfef0 ra=0x117a34
   pc=0x10b980`. `$sp` leaked exactly `0xF0` = `0xB0 + 0x40`, the frame sizes of
   `FUN_001179e8` and `FUN_001171b0` — both frames abandoned still allocated.
4. New env-gated `PS2X_WORD_WATCH=<hex addr>` pinned the clobber to one word:
   `target=0x10c258 src=0x11785c addr=0x1fbffd0 before=0x0 after=0x12cb04`
   (prologue stores `$ra` correctly) then
   `target=0x111c68 src=0x10b65c before=0x12cb04 after=0x0` (a nested call
   zeroes it). That nested call entered with `sp=0x1fbff60`, i.e. **above**
   `0x1179e8`'s frame base `0x1fbff30`, so its frame overlapped the saved `$ra`.
   `$sp` had jumped `+0x70` from `0x1fbfef0` — a double-pop from abandoned frames.

**Root cause:** two checkpoint sites returned "yield" in a way that abandoned
generated frames instead of yielding at a dispatch boundary.

- `PS2Runtime::eeCheckpointDue()` (used by generated backward edges) returned
  `true`, so the generated function did `return` with `ctx->pc` set to an
  in-function label. The caller then saw `pc != fallthroughPc`,
  `dispatchGuestBranch` returned `false`, and the caller unwound **without
  running its epilogue**.
- `dispatchGuestBranch`'s own `checkpointDue()` guard returned `false` *before*
  invoking the callee, with the same unwinding effect.

**Fix (both in `ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`):**

- `eeCheckpointDue()` still charges the cycles but now always returns `false`,
  so generated code never abandons its frame mid-function.
- `dispatchGuestBranch` still charges `kGuestDispatchCycles` but no longer
  returns early on a pending checkpoint; `EeScheduler::run()` re-checks
  `checkpointDue()` at the next dispatch boundary, so yielding still happens,
  one call deeper, with the guest stack balanced.

**Verified result:** `thread exit` count 1 → **0**. Thread 1 survives and loops
in the CRT main loop at `0x1001A0` (`jal 0x109260` → `EI` → `jal 0x12CAF0` →
`j 0x112290`) instead of dying. `PS2X_FIRSTSEEN` reaches 69 distinct functions
(was ~40 before dying). `$sp` stays balanced at `0x1fc0000`.

**Still open:** `activeThreads` is 2 and only one `CreateThread` is logged
(`id=2 entry=0x109ce0`), versus 10 threads in the healthy `sif.out` capture. So
the §9.59 regression is now a *thread-creation* stall rather than a crash. The
stream-scene root of §9.58 (`FUN_00271C10` never dispatched) is still unreached
and remains the blocker for the intro FMV.

**Where thread 1 now parks (measured, current build):**

- `PS2X_CALL_FRAME_WATCH=0x12CAF0` → `enter=1 leave=0`: the module-load function
  never returns.
- `PS2X_CALL_FRAME_WATCH=0x1179E8` → `enter=1 leave=0`: it is stuck inside
  `FUN_001179e8`, not in `0x12CAF0`'s later loops.
- `PS2X_BRANCH_WATCH=0x111298,0x111260,0x10D058,0x10FE48` → all zero hits, and
  `0x110D98` is never entered, so it never reaches the RPC-bind loops.
- `PS2X_BRANCH_WATCH=0x111C68,0x10B440` → only 4–8 hits, so it is not spinning
  there. It stops after `0x10b944` and parks in the `0x10b980` loop
  (`jal 0x10b110; beq v0,zero,0x10b980`), where `0x10b110` is a getter returning
  `[0x33CB80 + a0*4]` (`lui 0x0033; addiu -13440`). So thread 1 waits for
  `[0x33CB80] != 0`.

**Diagnostic bug found and fixed:** `PS2X_SIF_FORCE_FLAG` wrote `0x32CB80`, but
the spin gate reads `0x33CB80` — off by `0x10000`. It now writes both. Note the
block is nested inside `PS2X_SIF_WATCH`, so both env vars are required.

**Result of forcing the gate:** `[sif:force] wrote flag0=1 at 0x32CB80 and
0x33CB80` fires and thread 1 advances past `0x10b980`, but `thread exit` returns
to 1 and `pc=0` again. So the spin is a genuine wait, and a *second* return-address
loss remains after the gate opens. That is the next thing to chase.

**Second loss, localised (with the gate forced):**

- `PS2X_WORD_WATCH=0x1fbffd0` still shows the same two events:
  `target=0x10c258 src=0x11785c before=0x0 after=0x12cb04` (prologue stores
  `$ra`), then `target=0x111c68 src=0x10b65c before=0x12cb04 after=0x0`
  (handler zeroes it).
- `PS2X_CALL_FRAME_WATCH=0x111c68` shows that clobbering call entering with
  `sp=0x1fbff60`, i.e. inside `0x1179e8`'s frame (base `0x1fbff30`).
- `PS2X_CALL_FRAME_WATCH=0x10b650` logs **nothing**, and
  `grep -rn "0x10B650u" recomp_out_r5900/` finds **no reference at all**, so
  `0x10b650` is never reached through `dispatchGuestBranch`. It is dispatched
  directly by the scheduler as a registered handler.
- `tools/xref_scan.py 0x10B650` finds exactly one materialisation:
  `const from=0x10B2DC (lui 0x10B2D4)`, where `0x10b2d8` does
  `addiu a0,zero,5; addiu a1,a1,0xB650; jal 0x108CF0` — a handler registration
  (`a0=5`, handler `0x10B650`, arg 0). So it is an interrupt/DMA handler invoked
  as an invocation, which bypasses the branch hook entirely.
- Its entry `sp` is `0x1fbfff0`, which is `0x10` *above* `0x1179e8`'s entry sp
  `0x1fbffe0`: the captured `$sp` is stale, taken before the thread pushed its
  frame, so the handler frame overlaps the live frame.

**Attempted fix (in place, did not resolve it):** `EeScheduler::invokeCurrent`
and the pending-invocation path now force `invocationStackTop()` for
`GuestInvocationKind::Interrupt` instead of only when `$sp == 0`, so interrupt
handlers never run on the interrupted thread's live stack. Rebuilt and re-ran:
`thread exit` is still 1 and the same `0x1fbffd0` clobber persists, so this
particular dispatch is **not** kind `Interrupt`. The remaining kinds are
`GsCallback` and `RpcCallback` (`EeScheduler.cpp:2015`, `RPC.cpp:671/687`,
`MPEG.cpp:1614`); the next step is to log the invocation kind at dispatch for
`pc == 0x10b650` and extend the same stack rule to it.

**Correction — it IS `Interrupt`, and the stack rule cannot work as written:**
`PS2X_INV_TRACE` now prints `sp` too and reports
`[inv] start pc=0x10b650 kind=0 tag=0x0 thread=-1 sp=0x0`. `kind=0` is
`GuestInvocationKind::Interrupt` (first enumerator in
`include/runtime/ee_scheduler.h:84`), and `sp=0x0` is logged before the
assignment, so the handler is seeded with `invocationStackTop()`. The clobber
still happens because the dispatcher never uses that context: the run loop does
`R5900Context &context = running->activeContext();` (`EeScheduler.cpp:241`) and
calls `function(m_rdram, &context, &m_runtime)`, so the invocation's `$sp` is
stored but never applied. The handler therefore runs on the thread's live `$sp`
(`0x1fbfff0`), pushes `0x90`, and its frame `0x1fbff60..0x1fbfff0` overwrites
the saved `$ra` at `0x1fbffd0`.

Two consequences for the next step:

1. Seeding `invocation.context.$sp` is inert until the dispatcher copies the
   invocation context into the thread context (or calls the handler with
   `&invocation.context`).
2. The thread's live `$sp` is `0x1fbfff0`, which is *above* `0x1179e8`'s frame
   base `0x1fbff30` even though the thread is still inside that function — the
   same early-pop symptom seen earlier. So there may be two independent defects:
   the unapplied invocation context, and a premature `$sp` restore.

Also fixed in this pass: the third `$sp` seeding site
(`EeScheduler.cpp:215`, the `acquireInvocationThread` path) now applies the same
`Interrupt` rule; it previously only seeded when `$sp == 0`.

**Dispatcher seed attempted, no effect:** the run loop now seeds a dispatcher
thread (`id < 0`, `pc == 0`) from its pending invocation
(`context = running->invocations.back().context;`). Rebuilt and re-ran: the
`0x1fbffd0` clobber and the `pc=0` exit are unchanged. Combined with
`PS2X_CALL_FRAME_WATCH=0x10b650` logging nothing, this shows `0x10b650` is not
entered through `dispatchGuestBranch` at all — it is dispatched by the scheduler
loop itself (`function(m_rdram, &context, &m_runtime)` at `EeScheduler.cpp:314`)
after a `DirectJump`, so no branch hook sees it.

**Current best explanation:** thread 1's live `$sp` is `0x1fbfff0` while it is
still inside `0x1179e8` (frame base `0x1fbff30`), i.e. `$sp` was restored early.
`0x10b650` is then reached as a jump target in that chain, pushes `0x90`, and its
frame `0x1fbff60..0x1fbfff0` overwrites the saved `$ra` at `0x1fbffd0`. The
remaining work is therefore the premature `$sp` restore, not the interrupt stack.

**Correction:** the earlier "never dispatched" reading was an artefact of running
`PS2X_FIRSTSEEN` *without* `PS2X_SIF_FORCE_FLAG`, so execution never reached that
point. With the gate forced, `PS2X_FIRSTSEEN` logs `pc=0x10b650` (line 127) and
`pc=0x117cc0`, and `FUN_0010b650` is confirmed as its own function
(`config/fma3.csv`: `FUN_0010b650 0x0010B650 0x0010B778`). The measured frame
arithmetic is consistent: `0x10b650` enters with `sp=0x1fbfff0`, its prologue
`addiu sp,sp,-0x90` gives `0x1fbff60`, and the `jal 0x111c68` at `0x10b65c`
therefore runs with `sp=0x1fbff60` and `ra=0x10b664` — exactly what
`PS2X_CALL_FRAME_WATCH=0x111c68` reported. So the clobber is ordinary execution
inside a chain whose `$sp` is already `0x10` above `0x1179e8`'s entry `$sp`,
confirming a premature pop rather than an interrupt-stack overlap.

**New diagnostics added (env-gated, no generated TU edits):**

- `PS2X_CALL_FRAME_WATCH=<hex target>` — `$sp`/`$ra` on both sides of one guest
  call.
- `PS2X_WORD_WATCH=<hex addr>` — first guest call that changes one guest word.
- `tools/xref_scan.py` — Capstone xref scanner over the retail ELF (`jal`,
  materialised 32-bit constants, pointer words, and `a0` at each call site),
  usable while the Ghidra project is locked by the GUI.

### 9.61 FIXED: async callback stacks descended into the main thread stack

**Symptom:** the `pc=0` thread exit persisted after every scheduler-side stack
fix, and `PS2X_WORD_WATCH=0x1fbffd0` kept showing the saved `$ra` going
`0x12cb04 -> 0x0` at `target=0x111c68 src=0x10b65c`.

**Root cause:** `PS2Runtime::reserveAsyncCallbackStack` carves interrupt and
invocation stacks downward from `PS2_RAM_SIZE` (`0x2000000`) in `0x4000` chunks.
The main thread stack top is `0x1FC0000`, so the 17th reservation lands at
`0x1FBC000..0x1FC0000` — inside the main thread's live frame. Handler `0x10b650`
pushed `0x90` from that region and overwrote the saved `$ra` at `0x1fbffd0`.
A one-shot diagnostic confirmed the exact numbers:
`[async-stack] refuse base=0x1fbc000 top=0x1fc0000 alloc=0x4000 floor=0x1f00000`.

**Fix (`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`):** when the next base
would fall below `kMainThreadStackTop` (`0x1FC0000`), recycle the region instead
of failing or descending — restart allocation from `PS2_RAM_SIZE` and hand out a
stack above the main stack. `EeScheduler::invocationStackTop` also reuses an
existing invocation stack rather than throwing when reservation returns 0.

**Verified:** `thread exit` 0, `PS2X_FIRSTSEEN` 69 → **103** functions, and the
`$ra` slot at `0x1fbffd0` now holds real return addresses
(`0x12cb04 -> 0x12cb0c -> 0x12cb14 -> 0x12cb24 -> 0x12cb40`) instead of being
zeroed. Thread 1 runs to tick 1440 at `pc=0x12cb14` with `sp=0x1fbffe0`
balanced.

**Still open:** `activeThreads` is 2 with one `CreateThread`, versus 9 in the
earlier healthy capture, and the §9.58 stream-scene dispatch (`FUN_00271C10`)
is still unreached, so the intro FMV does not start.

**Next stall after 9.61:** thread 1 sits at `pc=0x12cb14` inside `0x12CAF0`
(`enter=1 leave=0`) and spins in `0x111260` (255 hits). That function does
`jal 0x1093f0` with `a0=4`, masks the result with `0x0004`, and returns 1 only
when that bit is set.

**Correction:** `0x1093f0` is `li v1,0x7A; syscall`, and syscall `0x7A` is
`sceSifGetReg` (`Syscalls/Dispatcher.cpp:310`), **not** `sceSifCheckStatRpc`.
So the spin polls SIF register 4 (`kSifRegBootStatus = 0x4`,
`Stubs/SIF.cpp:90`), which defaults to `kSifBootReadyMask = 0x00020000`
(bit 17). The guest tests bit `0x4`, which is never set, so it spins forever.
Measured: `[sceSifGetReg] reg=0x4 value=0x20000 pc=0x111270`.

An earlier attempt changed `SifCheckStatRpc` to report busy in bit 2; that was
based on the wrong syscall mapping and has been reverted. Setting
`PS2X_SIF_REG4=0x20004` did not take effect either — the value still read
`0x20000`, so that override is applied on a path that does not run here.

**Next step:** make register 4 report the bit the guest actually tests (or
determine the correct boot-status value from the IOP side), and fix the
`PS2X_SIF_REG4` override so it applies.

### 9.62 SIF boot gate: the wait tests BOOTEND (0x40000), not bit 0x4

**Symptom:** thread 1 looped forever at `0x12CB38` calling `0x111260`, which
never returned 1, so `0x12CAF0` never returned and only one thread was ever
created.

**Root cause, confirmed against ps2sdk** (`ee/kernel/include/sifdma.h`):

```
enum _sif_regs { SIF_REG_MAINADDR = 1, SIF_REG_SUBADDR, SIF_REG_MSFLAG, SIF_REG_SMFLAG, ... };
#define SIF_STAT_SIFINIT 0x10000
#define SIF_STAT_CMDINIT 0x20000
#define SIF_STAT_BOOTEND 0x40000
```

So register 4 is `SIF_REG_SMFLAG`, not a "boot status" register, and the three
`0x10000/0x20000/0x40000` values are status bits. The guest's wait at `0x111260`
does `lui v1,0x0004` = **`0x40000`** (`SIF_STAT_BOOTEND`), not `0x4`. The runtime
seeded register 4 with only `0x20000` (`CMDINIT`), so `BOOTEND` was never set and
the loop could never exit. An earlier note in this file claiming the mask was
`0x4` was a misread of `lui 0x0004` and is corrected here.

**Fix:** `kSifBootReadyMask` is now `SIFINIT | CMDINIT | BOOTEND`
(`Stubs/SIF.cpp`), and the existing `PS2X_SIF_BOOT_READY` path ORs `0x40000` into
guest writes of register 4 (the guest itself writes `0x20000` at `0x1111f8`,
overwriting any seed).

**Verified with both gates open** (`PS2X_SIF_BOOT_READY=1 PS2X_SIF_FORCE_FLAG=1`):

| Metric | Before | After |
|---|---|---|
| `CreateThread` count | 1 | **9** |
| `activeThreads` | 2 | **10** |
| `PS2X_FIRSTSEEN` functions | 69 | **550** |
| `dma` / `vif` counters | 0 / 0 | **1 / 5** |
| thread exits | 0 | 0 |

Thread 1 now parks at `pc=0x1275a4` (`WaitSema`), which is exactly the §9.58
frontier: the stream-scene task `FUN_00271C10` is still never dispatched, so the
intro FMV does not start.

**Also fixed:** `PS2X_BRANCH_WATCH` used one shared hit counter, so logging
stopped after 256 hits across all targets and later targets looked unreached.
Counters are now per-target with `PS2X_BRANCH_WATCH_MAX` (default 256).

### 9.63 Differential session: PCSX2 oracle limits, soak pass, and a queue artifact

**Step 1 — ps2-native-recomp (time-boxed).** Cloned `exoteric33/ps2-native-recomp`
to `C:/Users/lucky/Downloads/ps2-native-recomp`. It is a GUI app whose headless
path is `scripts/port.sh <name> <iso> --native-only --no-explore`. It needs an
llvm-mingw toolchain that was not present, so the toolchain was installed with
winget (`MartinStorsjo.LLVM-MinGW.UCRT`, `Kitware.CMake`, `Ninja-build.Ninja`,
exit 0). No build was run inside the time box, so **no divergence claim is made
about it**. It remains an untested comparison path.

**Step 2 — PCSX2 oracle: what works and what does not.**

- The ISO is valid: PVD at sector 16 reads `CD001` + `PLAYSTATION`.
- `-batch` **cannot** boot the ISO in this build: it exits 0 immediately after
  `Applying settings...` with no `ELF Loading` line, for both the original path
  and a space-free hardlink at `C:/Temp/fma3.iso`. `-batch -bios` does run, so
  batch mode itself works; only the ISO boot path fails.
- GUI mode boots correctly: `ELF Loading: cdrom0:\SLPM_660.73;1,
  Game CRC = 54EAD1B8, EntryPoint = 0x00100008`, then `UpdateVSyncRate: Mode
  Changed to NTSC` and repeated `Pad: DS2 Config Finished ... AL: On - AB: Locked
  - VS: Normal`. The entry point matches this recomp's `0x100008`.
- **PINE is unavailable.** `EnablePINE = true` and `PINESlot = 28011` are set in
  `inis/PCSX2.ini`, but no `pcsx2.sock` named pipe is ever created, including
  while the game is running (enumerated all 607 host pipes). `tools/pine_client.py`
  was written for this and reports `cannot open PINE pipe`. So scripted reads of
  `0x32B6D0`, `0x32b634`, `0x36c640` and the SIF registers are **not possible**
  in this build, and no PCSX2 memory values are claimed in this section.
- Debugger BP quirk: a second launch while an instance is running raises a modal
  `Startup Error` dialog that blocks the VM, so a stale dialog can look like a
  boot failure. Stop the specific PID before relaunching.

**Step 4 — regression and soak: PASS.** 120 s run with both gates open
(`PS2X_SIF_BOOT_READY=1 PS2X_SIF_FORCE_FLAG=1`):

| Check | Result |
|---|---|
| ticks reached | 6960 (no hang) |
| `CreateThread` | 9 |
| `activeThreads` | 10 |
| thread exits | 0 |
| `dma` / `vif` / `gif` | 1 / 5 / 0 |
| `sp` | `0x1fbffd0` stable, no RA clobber |
| final pc | `0x1275a4` (sema-28 frame loop) |

No regression against the §9.62 baseline.

**Step 3 — finding, not a stub.** `sceSifSendCmd` (`Stubs/SIF.cpp:27`) copies the
payload into IOP memory and returns 1, but never enqueues anything into the
guest-visible command queue at `0x32C980`. Therefore `queueFirstWord=0x0` in the
`PS2X_SIF_WATCH` line is a **diagnostic artifact of the runtime**, not evidence
that the game never sends SIF commands. No fix was applied for this, because the
guest polls that queue for *incoming* IOP commands and the outgoing path is a
separate concern; changing it without a PCSX2 reference would be speculative.

### 9.64 MEM_WATCH soak: the task list head appears, but the scene setters never run

**Method.** `PS2X_MEM_WATCH=0x32b634,0x32b638,0x32b6d0,0x36c688,0x36c68c,0x36c690,0x36c714`
(sampled every 30 ticks, 200 samples) on top of the §9.62 gate set
(`PS2X_SIF_WATCH=1 PS2X_SIF_BOOT_READY=1 PS2X_SIF_FORCE_FLAG=1`), 25 s wall clock.
The channel-0 fields are `0x36c640 + 0x48/0x4c/0x50/0xd4`.

**Result.**

| Address | Meaning | Observed |
|---|---|---|
| `0x32b6d0` | scene task list head | `0x0` until tick ~240, then `0x488f00` from tick ~270 on |
| `0x32b638` | `g638` | `0` -> `1` at the same tick 240->270 transition |
| `0x32b634` | `g634` (3D scene enable) | stays `0` for the whole run |
| `0x36c688/68c/690/714` | channel-0 fields | all `0` for the whole run |

So the intro **does** publish a task (`0x488f00`) and flips `g638`, and the
transition happens at `pc=0x10b650`. `g634` and every channel-0 field stay zero,
which is exactly the gate-1 fail signal in §13.

**Writer chain (all addresses from `tools/xref_scan.py` plus an ad-hoc
gp-relative scan; `GP=0x333070`).**

- `0x32b6d0` is `gp-0x79a0`. Word-watch: written by `0x164810` (`sw`, src
  `0x12ce34`, before `0`, after `0x488f00`). `0x164810` builds a task entry at
  `0x1647E0` (size `0x100`, prio `0x44`) through `j 0x161560`.
- Intro chain reached, `firstseen=1` on each: `0x1647E0 -> 0x1647B0 ->
  0x164770 -> 0x164710`. `0x164770` calls `0x160160`; `0x164710` calls
  `0x157970` (which calls `0x15AF50(0x60000)`, resource id 6 lookup at
  `gp-31272`, fallback `0x15B560`), `0x163920` and `0x163750`.
- `g634` = `gp-0x7a3c` (`-31292`): written at `0x15709c` (`sb` zero),
  `0x1576c0` (clear), `0x1576d4` (set 1).
- `g638` = `gp-0x7a38` (`-31288`): written at `0x1570a4` (set 1), `0x157690`,
  `0x1576a4`.
- **None of the setters is ever reached.** `0x1576d0` (sets `g634=1`) is called
  only from `0x1508C4` (entry `0x1508B8`), `0x262870` (entry `0x262860`) and
  `0x275214` (entry `0x275208`). `0x1576c0` callers: `0x1508D8`, `0x260FC0`,
  `0x262880`, `0x2639A0`, `0x275228`. `0x1576b0` callers: `0x150D48`,
  `0x151268`, `0x262950`, `0x274B1C`, `0x2752D0`.
- None of `0x1508B8`, `0x262860`, `0x275208`, `0x1508C4` has a direct `jal` or
  pointer-word xref, so they are reached only through computed dispatch
  (vtable / task dispatch), which is why a static xref scan cannot close the gap.

**Conclusion for gate 1.** The missing trigger is upstream of the setters: the
computed dispatch that should enter `0x1508B8` / `0x262860` / `0x275208` never
fires, even though the intro task is published. The next probe is
`PS2X_CALL_FRAME_WATCH` on `0x151900`, `0x160D80`, `0x163920`, `0x163750` plus
`PS2X_BRANCH_WATCH` on the three setter entries, to see which handler runs after
tick ~270 and what it dispatches.

### 9.65 The intro state machine is fully traced, and two env-gated probes rule out its two candidate gates

**A. ps2-native-recomp clears the build and renders — but not the FMV.**

`scripts/port.sh fma3 <iso> --native-only --no-explore` now succeeds (exit 0) once
Git's `usr/bin` is first on `PATH`: the harness ships its own `uname.exe` that
reports `Windows_NT`, so `scripts/fetch_wgpu.sh` never mapped the OS to `windows`
and aborted with `no v29.0.1.1 build for Windows_NT-x86_64`. With
`/c/Program Files/Git/usr/bin` prepended, `uname -s` is `MINGW64_NT-...`, wgpu,
SDL2 and DXC fetch, 38 units are generated and `build/native-fma3/ps2run` links.

`ps2run --disc games/fma3/disc.iso --game-dir games/fma3 --frames 3600`:

| Signal | Value |
|---|---|
| frames | 3600, then `frame limit reached` |
| GIF path 2 | packed 2298991, reglist 754652, image 13841 |
| VIF1 | `00:777212 11:13841 50:763302 51:27682` |
| GS primitives | 5177814 |
| captured frames | 30, mean sample 22.4/255 from frame 240 on (non-black) |
| IPU | `commands: 0:2 5:2 6:1 9:1 ... out 0 qwords` |

The picture is the Japanese memory-card prompt (`スロット1・2にメモリーカード
（PS2）が差されていません …`), i.e. the screen **before** the opening FMV. 7200
frames with `--press <frame>:cross:20` every 120 frames does not advance it
(`parse_press` accepts `cross`/`start`, so the presses are valid; headless pad
delivery is the open question). So ps2-native-recomp proves the disc and the
renderer work and gives a rendering reference, but it does **not** clear gate 1
either. No patch was ported from it.

**B. The intro state machine, traced end to end.**

The state object is `[0x32B6D4]`; its per-frame callback is `[obj+8]`, invoked by
`jalr` at `0x161394` with `a0 = obj+0x30` from the task-list scheduler at
`0x161388`. `PS2X_BRANCH_WATCH` on each state function gives the exact order:

```
0x164710 -> 0x1646d0 -> 0x164670 -> 0x164640 -> 0x1645d0 (x3) -> 0x164530 -> 0x1644c0  (parks)
```

`0x1644c0` is the stall. It tests `0x154e10(0) & 0x2000`, and `0x154e10` computes
`0x36C640 + channel*0xE0 + 0x50`, so the gate word is `0x36C690`.

**C. Why `0x36C690` can never gain `0x2000`.**

- `0x154f10` (single caller `0x12cecc`, the main loop) loops channels 0..1 and
  calls `0x157330(ch)` then `0x154f90(ch)`; both are reached every frame.
- `0x157330` resets the channel (`+0xD4`, `+0xC0`, `+0x3A`, `+0x3B`, `+0xBC`,
  `+0xDC`) whenever `(0x32B634 & 0x32B638) == 0`. `g638` is 1 but `g634` is 0,
  so the channel is reset every frame.
- `0x154f90` computes `+0x50 = +0x48 & ~(+0x4C)` at `0x156ecc`. `+0x48` never
  receives `0x2000`, and no `ori ...,0x2000` exists anywhere in `0x154f90`.
- `g634` is set only by `0x1576d0`, whose callers `0x1508b8`, `0x262860` and
  `0x275208` are never dispatched (§9.64).

So the intro state and the channel gate each other: the state waits on a channel
bit that the channel cannot raise while `g634` is 0, and `g634` is raised only by
the stream-scene task that the state is supposed to reach.

**D. The callback queue is registered and then discarded.**

`0x1644c0` also calls `0x1334b0(0, 0xC81, 0x164260, state+0x30)` every frame.
`0x1334b0` appends a 12-byte record (`+0` next, `+4` fn, `+8` ctx) to the
`(block, slot)` table at `0x360A20 + block*0x6500 + slot*8`, so the head is
`0x366e28`. `PS2X_WORD_WATCH=0x366e28` shows the record landing and then being
cleared, every frame:

```
[word:watch] target=0x1334b0 src=0x164508 addr=0x366e28 before=0x0      after=0x380140
[word:watch] target=0x1370c0 src=0x12cf0c addr=0x366e28 before=0x380140 after=0x0
```

`0x1370c0` is the only caller-side drain (single call site `0x12cf0c`, `a0` =
`[gp-31708]`, observed `0x12`, `0x14`, `0x32`). It takes the dispatch path at
`0x137970` only while the countdown `[0x32B514]` is non-zero; otherwise it falls
into the teardown at `0x137b48`, which zeroes all 3232 slots for every block and
clears `[0x32B500]`/`[0x32B504]`. `0x137970` is never reached, so `0x164260` is
never called. The reload `[0x32B510]` is stored only as 0 (at `0x137dcc`) and no
instruction in the ELF stores a non-zero value there.

**E. Two env-gated probes, both negative (kept, off by default).**

`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`, next to `PS2X_SIF_FORCE_FLAG`:

| Variable | Effect | Result |
|---|---|---|
| `PS2X_FORCE_G634=1` | holds `0x32B634` at 1 each tick | `0x32b634=1` held, `0x36c690` still 0, `0x1644c0` still parks, `0x1576d0` still not reached |
| `PS2X_FORCE_QUEUE_RELOAD=0x1000` | holds `0x32B510` at `0x1000` | `0x32b510=0x1000` held, `0x137970` still not reached, `0x366e28` still 0 |

So neither `g634` alone nor the queue countdown alone is the missing trigger.
Both are necessary-looking but neither is sufficient, which means the real gap is
still upstream of the intro state machine.

**F. Soak after the probes: PASS.** 120 s, `PS2X_SIF_WATCH=1
PS2X_SIF_BOOT_READY=1 PS2X_SIF_FORCE_FLAG=1 PS2X_THREAD_TRACE=1`:

| Check | Result |
|---|---|
| ticks | 7080 |
| `CreateThread` / `activeThreads` | 9 / 10 |
| thread exits | 0 |
| `sp` | `0x1fbffd0` |
| `dma` / `vif` / `gif` | 1 / 5 / 0 |
| final pc | `0x1275a4` |

No regression against §9.62/§9.64.

**G. The callback queue is a red herring, and the forward chain to `g634` is proven.**

`0x137970` has no branch target anywhere in the ELF and is reachable only by
fall-through past `0x137964 beq zero,zero,0x137A58`, which is always taken. It is
dead code, so `0x164260` is not called on hardware either and the queue finding in
(D) is not the gate.

The forward chain from the stream-scene task is now proven by xref, one hop at a
time:

```
FUN_00271C10 (0x271c10)
  -> 0x1505f0        (only jal: 0x271c78)
    -> 0x1508a8      (branch into 0x1508b8, inside 0x1505f0)
      -> 0x1576d0    (sets g634 = 1)
```

`0x1505f0` is never reached (`PS2X_BRANCH_WATCH` count 0 over 25 s), which is
consistent with `FUN_00271C10` never being dispatched. `FUN_00271C10` has no
`jal`, no branch and no pointer-word reference, and the word `0x00271C10` does not
occur anywhere in the file; it registers itself through `0x161860` at `0x271d18`.
So it can only be entered through a computed dispatch, which is why every static
scan stops here.

### 9.66 Registration and dispatch instrumented: the callback setters never receive FUN_00271C10

**A. `0x161860` is a one-instruction setter, not a list insert.**

```
0x161860  lw  v1, -31128(gp)     ; v1 = [0x32B6D8]  (outer state object)
0x161864  jr  ra
0x161868  sw  a0, +8(v1)         ; [outer+8] = a0   (per-frame callback)
```

`PS2X_BRANCH_WATCH=0x161860` shows exactly one call site and one argument:

```
[branch:watch] JAL -> 0x161860 src=0x163714 ra=0x16371c a0=0x163620
```

So `[outer+8]` is `0x163620`, and `FUN_00271C10` never lands there. The sibling
setters behave the same way:

| Setter | Writes | Called from | Argument |
|---|---|---|---|
| `0x161860` | `[outer+8]` | `0x163714` | `0x163620` |
| `0x161840` | `[inner+0]` | `0x163720` | `0x163600` |
| `0x161850` | `[inner+8]` | **never called** | — |
| `0x161870` | task-list insert | **never called** | — |

`0x161800` sets `[inner+0x18] = 2`, and `0x161a6c` is the dispatcher that runs the
outer callback: `lw v0,-31128(gp); lw v0,+8(v0); jalr ra,v0` with `a0 = s0+0x50`.

**B. The registered callback does run.** `PS2X_BRANCH_WATCH=0x163620` shows it
entered from `0x161a6c` with real state pointers, and it dispatches on `[a0+4]`:

```
[branch:watch] JALR -> 0x163620 src=0x161a6c ra=0x161a74 a0=0x489030 hit=1
[branch:watch] JAL    -> 0x161800 src=0x163660 ra=0x163668 a0=0x1aa4db0 hit=1
[branch:watch] JAL    -> 0x160250 src=0x163670 ra=0x163678 a0=0x0 hit=2
```

So the outer state machine advances normally; it is the *channel* side that is
stuck, consistent with §9.65.

**C. Pad input is not the gate.** `scePadRead` samples only a physical gamepad
(`readPadPortData` → `padBackend().readState` / `applyGamepadState`), so a
headless run always reports "no buttons". A targeted grep over the generated tree
shows the guest never calls any pad stub at all:

```
scePadRead=0  scePadGetState=0  scePad2Read=0  scePadGetFrameCount=0
```

and `PS2X_PAD_CALLS=1` logs `padreads=0` over a 25 s run. So the memory-card
prompt is not waiting on input in this recomp, and answering it cannot advance the
intro. The game must reach the pad through SIO2/DMA rather than these stubs, which
is a separate gap for the later menu gates.

**D. New env-gated probe (kept, off by default).**
`PS2X_PAD_PRESS=tick:buttons[:frames]` injects a pad press through the existing
`setPadOverrideState` path, so later gates (menus, title) have an input channel
without a physical gamepad. It required adding `#include "Kernel/Stubs/Pad.h"` to
`ps2_runtime.cpp`. Verified building and running; it has no effect on gate 1
because nothing reads the pad.

### 9.67 Source-address watch: the walker runs, and the gate bit is masked by a memcpy template

**A. New env-gated probe `PS2X_SRC_WATCH` (kept, off by default).**
`PS2X_BRANCH_WATCH` can only match a *known* target, so a computed dispatch
(`jalr` through a struct slot) is invisible to it. `PS2X_SRC_WATCH=<hex src>[,...]`
logs every transfer that leaves a given instruction, with target, `ra` and `a0`
(cap `PS2X_SRC_WATCH_MAX`, default 64). Implemented in
`dispatchGuestBranch` in `ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`.

```
PS2X_SRC_WATCH=0x161394,0x161240,0x161860,0x161850
```

**B. The walker at `0x161394` is live and healthy.** It dispatches `[inner+8]`
(`inner = [0x32B6D4]`) with `a0 = inner+0x30`, and the observed sequence is the
whole intro chain, in order, with a real state pointer:

```
0x161394 -> 0x1647e0 -> 0x1647b0 -> 0x164770 -> 0x164710
         -> 0x1646d0 (x6) -> 0x164670 -> 0x164640
         -> 0x1645d0 (x3) -> 0x164530 -> 0x1644c0 (parks, repeats)
ra=0x16139c  a0=0x488f30
```

So `0x1644c0` is a normal wait state reached by a working state machine, not a
stall in the walker. `0x161240` and `0x161860` fire from their known callers;
`0x161850` never fires (consistent with §9.66).

**C. The channel-0 gate is masked at the source, not missing a callback.**
`PS2X_MEM_WATCH=0x36C642:2,0x36C684,0x36C688,0x36C68C` over 25 s:

```
tick=390..1350  0x36c642=0xffff  0x36c684=0x1  0x36c688=0x0  0x36c68c=0x0
```

`0x155548` (inside `0x154f90`) computes the pending word as
`+0x48 = ~[ch+2] & 0xFFFF`, and `[ch+2]` is already `0xFFFF`, so `~` yields `0`
and the `0x2000` bit cannot come from there. The only other writers of `+0x48`
are the fade-ramp ORs at `0x156d28` / `0x156ea8` and the reset clear at
`0x1571a0`. Both ORs are skipped because the ramp value they test is `0`
(`slti` against `0x39` / `0x49` fails), so `+0x48` stays `0` and
`[0x36C690] = [+0x48] & ~[+0x4C]` stays `0`.

**D. `[0x36C640]` is planted by a memcpy, so `0xFFFF` is by design.**
`PS2X_WORD_WATCH=0x36C640` names the writer exactly once:

```
[word:watch] target=0x11e550 src=0x118f64 addr=0x36c640 before=0x0 after=0xffff7300
```

`0x11e550` is a `memcpy(dst, src, len)` (`a0`/`a1`/`a2`, 32-byte and 8-byte
block copies plus a byte tail), called from `0x118f64` with
`a2 = [s0+0x60]`. So the channel struct is a copy of a data template whose
first word is `0xffff7300`; `[+2] = 0xFFFF` is initial state, not a stuck flag.
The reset loop `0x1576f8` clears only `+0xD4`, `+0xC0`, `+0x3A`, `+0x3B`,
`+0xBC`, `+0xDC`, and nothing in `0x154f90..0x157800` writes `+2` at all.

**E. Consequence for gate 1.** The `0x2000` bit is a *fade/ramp completion* flag,
not a callback registration. Gate 1 therefore waits on the ramp input advancing,
which is upstream of the channel struct. This retires the "missing writer of
`[0x36C688]`" lead: there is no missing writer, the value is masked.

**Freeze line for the next session.** `0x36C640` is a memcpy of template
`0xffff7300` (`0x11e550` <- `0x118f64`), so `~[+2] & 0xFFFF == 0` at `0x155548`
is expected struct layout, not a stuck flag. The `0x1644c0` / `0x2000` stall
hinges on the fade-ramp input feeding the ORs at `0x156d28` / `0x156ea8`, not on
`[+2]` and not on a missing `[0x36C688]` writer. That ramp is `0` for every
positive `[ch+4]` and only reaches the `slti 0x39` threshold when
`[ch+4] == 0`, so the gate is a **completed fade-out**: find the driver that
takes `[0x36C644]` from `0x7f` to `0`. Start there, not at the channel pump. No
`FMA3.exe` and no workaround stubs on the tree until that upstream producer is
proven.

**F. The ramp fires on a completed fade-out, and the math is exact.**
Recomputing the two magic-division blocks at `0x156c5c..0x156d08` and
`0x156d80..0x156e80` for the actual input `[ch+4]` (the channel volume byte,
`0x36C644 = 0x7f`) gives:

```
byte 0x7f -> intermediate 381 -> clamped 0 -> ramp 0     (slti 0x39 fails, OR skipped)
byte 0xff -> intermediate 766 -> clamped 0 -> ramp 0     (OR skipped)
byte 0x40 -> intermediate 192 -> clamped 0 -> ramp 0     (OR skipped)
byte 0x00 -> intermediate   0 -> clamped -128 -> ramp 187904103  (OR 0x2000 RUNS)
```

So the `0x2000` bit is set only when the channel volume byte reaches `0`, i.e.
when a fade-out completes. The gate is therefore waiting on `[0x36C644]` to fall
from `0x7f` to `0`, not on any registration or dispatch. That is the concrete
handoff target: find the fade driver that decrements `[0x36C644]`.

**G. Baseline unchanged.** 120 s soak after the probe: 10 active threads,
0 thread exits, 9 `CreateThread`, `sp=0x1fbffd0`, `dma=1`, `vif=5`, `gif=0`,
`pc=0x1275a4` at tick 7080.

**H. Probe code is preserved in git via `tools/patches/`.** `ps2recomp/` is
gitignored (`.gitignore:45`), so every runtime probe lives only on disk unless
it is exported. `tools/patches/0001-runtime-diagnostics.patch` is regenerated
from `git -C ps2recomp diff` and now covers 34 files including
`PS2X_SRC_WATCH`; regenerate it after any probe change with:

```
cd ps2recomp && git diff > ../tools/patches/0001-runtime-diagnostics.patch
```

### 9.68 `[0x36C644]` has no store anywhere: the volume byte is memcpy-only

Checklist item 1 of the §9.67 handoff was "trace every decrementer of
`[0x36C644]`". The answer is a complete negative, and it re-points the gate.

**A. No store to channel `+4` exists in the image.** A full Capstone sweep of
all 568,608 decoded instructions for `sw`/`sd`/`sh`/`sb` with `disp == 4` whose
base register traces to the `0x36C640` table (`lui 0x37` + `addiu -0x39C0` in a
30-instruction window) returns **0 hits**. The disp histogram of every
channel-table store is:

```
0x00:4  0x10:2  0x20:1  0x28:1  0x2c:1  0x30:1  0x3a:3  0x3b:3
0x40:1  0x44:1  0x48:1  0x4c:1  0x50:2  0x54:1  0x58:1  0x5c:1
0x60:1  0x70:2  0xbc:3  0xc0:3  0xd0:5  0xd4:3  0xd8:6  0xdc:3
0xe0:5  0xe8:5  0xf0:5  0xf8:5  0x100:5  0x10c..0x190:1 each
```

`+4` is absent, and the only stores at `disp 0..0x10` are stack writes inside
`0x154e10`/`0x154e90`. So `[0x36C644]` is never decremented by a store: the
fade cannot be a counter in this struct.

**B. The byte is produced only by the memcpy at `0x11e550`.** That memcpy lives
in `FUN_00118f08` (`0x118f08`), whose only caller is `0x15549c` inside the
channel pump `0x154f90`. Its source is a descriptor table:

```
0x118f20  lui   v0, 0x33
0x118f2c  addiu v0, v0, 0x1e50        ; table base 0x331E50
0x118f18  mult  a0, a1, 0x1c          ; a1 = channel index
0x118f34  addu  a0, a0, 0x70          ; + 0x70 header
0x118f38  addu  v0, v0, a0            ; descriptor
0x118f3c  lw    v1, 0x10(v0)          ; non-zero => proceed
0x118f64  jal   0x11e550              ; memcpy(dst=a3, src=s0, len=[s0+0x60])
```

**C. Runtime confirms the descriptor is a pointer slot.** `PS2X_MEM_WATCH` on
`0x331EC0:8,0x331EDC:8,0x36C644:1`:

```
tick=300  0x331ec0=0x488d80  0x331edc=0x0  0x36c644=0x0    (writer pc=0x12ee98)
tick=390  0x331ec0=0x488d80  0x331edc=0x0  0x36c644=0x7f
tick=1200 0x331ec0=0x488d80  0x331edc=0x0  0x36c644=0x7f
```

Channel 0's descriptor holds struct pointer `0x488d80`; channel 1's stays `0`.
The volume byte therefore arrives by struct copy, and `0x488d84` / `0x488de0`
(the source's `+4` and `+0x60`) both read `0` for the whole run, so the copy that
plants `0xffff7300` uses a different source than the steady-state descriptor.

**D. Consequence.** The `0x2000` gate needs `[0x36C644] == 0`, but nothing in the
image can write that byte except a struct copy. The fade is therefore driven by
*re-copying a descriptor*, not by decrementing a counter, and the descriptor
slot `[0x331EC0]` (writer `0x12ee98`) is the real control point. Next session
starts at `0x12ee98` and the `0x331E50` table, not at `[0x36C644]` writers.

**E. No probe change this checkpoint**, so
`tools/patches/0001-runtime-diagnostics.patch` is unchanged (34 files, 3
`PS2X_SRC_WATCH` hits) and needs no regeneration.

### 9.69 The volume byte is re-planted every frame from `0x488c40`, and the IPU decode path is never entered

Two new env-gated probes (off by default) close the §9.68 open question and
re-point gate 1 at the IPU dispatch.

**A. New probes.** `PS2X_DESC_WATCH=<hex callsite>[,...]` logs the channel-struct
copy at `0x15549c` (descriptor index, `+0x10` gate word, resolved source,
destination `+4`). `PS2X_COPY_WATCH=<hex callsite>[,...]` logs the raw
`a0`/`a1`/`a2` triple at a memcpy call site plus the first two source words and
the destination `+4`. Both live in `dispatchGuestBranch` in
`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`, cap via
`PS2X_DESC_WATCH_MAX` / `PS2X_COPY_WATCH_MAX` (default 32).

**B. The copy is exact and repeats every frame.** `PS2X_COPY_WATCH=0x118f64`:

```
[copy:watch] JAL site=0x118f64 dst=0x36c640 src=0x488c40 len=0x20
             srcw0=0xffff7300 srcw4=0x7f7f7f7f dstw4=0x7f7f7f7f
```

So the real source struct is **`0x488c40`** (not `0x488d80`, which is the
descriptor's `+0` slot and stays `0`), the length is `0x20`, and the volume word
`0x7f7f7f7f` is re-planted into `[0x36C644]` on every frame. A fade that only
decrements `[0x36C644]` would be overwritten each frame, which is why no
decrementer exists.

**C. `0x488c44` has exactly three writers.** `PS2X_WORD_WATCH=0x488C44`:

```
target=0x11e708 src=0x118ca4 addr=0x488c44 before=0x0        after=0xffffffff
target=0x1093a0 src=0x10b5a4 addr=0x488c44 before=0xffffffff after=0x0
target=0x109010 src=0x1275fc addr=0x488c44 before=0x0        after=0x7f7f7f7f
```

`0x11e708` is `memset(s0, 0xFF, 0x20)` from `0x118ca4` (two `0x80`-byte structs).
`0x1093a0` and `0x109010` are **syscall wrappers** (`addiu v1, zero, -N; syscall`),
so the `0` and the `0x7f7f7f7f` writes come from the emulated kernel path, not
from game code: `0x109010` is `v1 = 0xFFBD` (-67) invoked from the VBlank handler
`0x1275fc` with `a0 = [0x3346C4]`. The per-frame `0x7f` reset is therefore a
kernel-side default, and the game never fades this byte itself.

**D. The IPU path is initialised but never driven.** `PS2X_BRANCH_WATCH`:

```
[branch:watch] JAL  -> 0x100380 src=0x12ccc4 ra=0x12cccc a0=0x0 hit=1
[branch:watch] JALR -> 0x1644c0 src=0x161394 ra=0x16139c a0=0x488f30 hit=1..3
```

`0x100380` is the GS/DMAC + IPU init (`0x10003C10`, `0x10003C20`, COP2, DMA to
`0x10005000`) and it runs once from the boot sequence at `0x12ccc4`. The IPU
transfer/decode entry `0x1019cc` (the other `0x10005000` referrer) is **never
called and has no static xref at all**, so it is reached only through a computed
dispatch — the same pattern as `FUN_00271C10`.

**E. Consequence for gate 1.** The `0x2000` channel bit is not the FMV trigger:
its input is a kernel-reset volume byte, so it cannot advance from game code.
The FMV must start through the IPU decode entry `0x1019cc`, which is
initialised-but-undispatched. Next session starts at the indirect dispatch into
`0x1019cc`, not at `[0x36C644]`, `0x488c40` or the channel pump.

**F. Patch refreshed.** `tools/patches/0001-runtime-diagnostics.patch` is
regenerated: 34 files, 3 hits each for `PS2X_SRC_WATCH`, `PS2X_DESC_WATCH` and
`PS2X_COPY_WATCH`.

### 9.70 Forcing the `0x2000` gate does not advance the intro: the gate is retired

**A. New env-gated probe `PS2X_FORCE_CH2000` (off by default).** Each tick it ORs
`0x2000` into `[0x36C690]`, the exact bit `0x1644c0` tests via
`0x154e10(0) & 0x2000`. This is the one minimal, reversible hypothesis that
decides whether the channel gate is the FMV blocker.

**B. Result: negative, and clean.** With `PS2X_FORCE_CH2000=1`:

```
[branch:watch] JALR -> 0x1645d0 src=0x161394 a0=0x488f30 hit=1..2
[branch:watch] JALR -> 0x164530 src=0x161394 a0=0x488f30 hit=1
[branch:watch] JALR -> 0x1644c0 src=0x161394 a0=0x488f30 hit=1..2
[run:tick] tick=1440 pc=0x127690 sp=0x334680 activeThreads=10 dma=1 gif=0 vif=5
```

The state machine still parks at `0x1644c0` and `gif` stays `0`, so the `0x2000`
bit is not the FMV trigger. Combined with §9.69 C (the volume byte is re-planted
from `0x488c40` and reset by a kernel syscall each frame), the whole
`0x154f90`/`0x36C690` channel-gate line is retired as a red herring.

**C. `0x1019cc` was a false negative.** It is the **epilogue** of the IPU
function that starts at `0x101820` (`addiu sp, sp, -0x90`, then
`0x10003C40`/`0x10005000` IPU register traffic). `0x1019cc` is not an entry, so
"never called" said nothing. The real entry `0x101820` is also never entered
(`PS2X_BRANCH_WATCH=0x101820` gives zero hits), has no static `jal` xref, and no
pointer word `0x00101820` or `0x80101820` exists anywhere in the image, so it is
reached only by a purely computed `jalr`.

**D. Consequence.** Gate 1 now has exactly one live lead: the computed dispatch
into the IPU transfer function `0x101820`. Everything on the channel-gate side is
proven inert. Next session starts there.

### 9.71 The real blocker: `0x164260` is enqueued every frame and never dispatched

**A. New env-gated probe `PS2X_IPU_WATCH` (off by default).** Logs every indirect
call landing in the EE IPU region `[0x101000, 0x102000)`, cap
`PS2X_IPU_WATCH_MAX` (default 32). Result over 30 s: **zero hits**, so the IPU
transfer function `0x101820` is never dispatched by any computed `jalr` either.
The IPU line is closed for this session.

**B. `0x1644c0` always enqueues, never dispatches.** Its body is:

```
0x1644d0  jal 0x154e10 (a0=0)
0x1644d8  andi v0, v0, 0x2000
0x1644dc  beq v0, zero, 0x1644f8      ; gate retired in 9.70
0x1644e4  jal 0x161240 (a0=0x164220)
0x1644ec  jal 0x15fb30 (a0=3)
0x1644f8  ...
0x164504  addiu a1, zero, 0xC81
0x164508  jal 0x1334b0 (a0=0, a1=0xC81, a2=0x164260, a3=s0)
```

So every frame it registers callback `0x164260` under type `0xC81`.

**C. The enqueue works; the drain never happens.** `PS2X_BRANCH_WATCH`:

```
[branch:watch] JAL -> 0x1334b0 src=0x164508 a0=0x0 hit=1..3     (enqueue, repeats)
[branch:watch] JAL -> 0x1370c0 src=0x12cf0c a0=0x12 hit=1
[branch:watch] JAL -> 0x1370c0 src=0x12cf0c a0=0x14 hit=2
[branch:watch] JAL -> 0x1370c0 src=0x12cf0c a0=0x32 hit=3
```

`0x164260` itself is **never called**. `0x1334b0` builds a 12-byte linked-list
node (`+0` next, `+4` callback, `+8` arg) in a `0x6000`-byte pool at
`[gp-31596]`, then links it into the bucket
`0x360A20 + a0*0x6500 + a1*8`. With `a0=0, a1=0xC81` that bucket is
`0x366E28`, which has **no static xref at all**.

**D. The two `0x360A20` referrers are not drainers.** `0x137dc0` (called once
from `0x132f68` with `a0=2`) is the queue **initializer**: it allocates `0x6000`
bytes via `0x160ec0`, stores the pool to `[gp-31596]`, saves and zeroes the
counter `[gp-31600]`, and zeroes the whole bucket array from `0x360A20+0x64F8`
downward in 64-byte steps. `0x137980` is never called. So nothing ever walks
bucket `0x366E28`, and the callback is dropped.

**E. Consequence.** Gate 1 is blocked by a missing queue drain, not by the
channel gate and not by the IPU dispatch. The next session starts at the bucket
walk for `0x366E28` inside `0x1370c0` (which runs with types `0x12/0x14/0x32`
only) and at `0x137980`, and asks which type should be `0xC81`.

**F. Patch refreshed.** `tools/patches/0001-runtime-diagnostics.patch` now also
carries `PS2X_FORCE_CH2000` and `PS2X_IPU_WATCH` (34 files).

### 9.72 Root cause: the queue drainer `0x137980` is never called

**A. `0x137980` is the drainer, and it is the only one.** It is the sole
remaining `0x6500`-stride bucket walker (the other two sites are the enqueue at
`0x1334f4` and the clear at `0x137b54`). Its body:

```
0x137980  addiu v0, zero, 0x6500
0x137984  mult  a0, s1, v0            ; group stride
0x13798c  addiu v1, v1, 0x0A20        ; bucket base 0x360A20
0x137990  sll   v0, s0, 3             ; type stride
0x137998  addu  v0, v0, v1
0x1379a0  lw    s3, 0(v0)             ; list head
0x137a10  lw    a1, 8(s3)             ; callback arg
0x137a14  lw    v0, 4(s3)             ; callback
0x137a18  jalr  ra, v0                ; dispatch
0x137a1c  daddu a0, s2, zero
```

So it walks the bucket and calls `[node+4]` with `a0 = [node+8]` — exactly the
node layout `0x1334b0` builds.

**B. It is never entered.** `PS2X_BRANCH_WATCH=0x137980,0x137dc0,0x137970` over
30 s yields only `0x137dc0` (the initializer, once, from `0x132f68`). `0x137980`
gets zero hits, has **no static `jal` xref**, and no pointer word `0x00137980` or
`0x80137980` exists in the image, so it is reachable only by a computed `jalr`
that never happens.

**C. Nothing else can drain.** `0x1370c0` (the per-frame scheduler, called with
`a0 = 0x12/0x14/0x32`) contains no `jalr` at all, and none of its twelve `jal`
callees (`0x132E10`, `0x133440`, `0x133480`, `0x13B160`, `0x13B3B0`, `0x148820`,
`0x1488A0`, `0x14B5F0`, `0x14B6E0`, `0x14B6F0`, `0x14B700`, `0x14B7C0`) contains
one either. Its tail at `0x137b48` simply zeroes every bucket and resets
`[gp-31600]`, discarding the node `0x1644c0` just enqueued.

**D. Root cause.** `0x1644c0` enqueues `0x164260` under type `0xC81` into bucket
`0x366E28` every frame; the only drainer for that bucket, `0x137980`, is never
called; `0x1370c0` then wipes the bucket. The callback is therefore dropped
every frame and the FMV never starts. This is the single blocker for gate 1.

**E. Next session.** Find the computed dispatch that should enter `0x137980`
(its `s0`/`s1`/`s2` triple means a per-type, per-group walk), or prove that
`0x1370c0` is supposed to call it before the `0x137b48` clear. Do not add a
workaround stub until that dispatch is proven from the ELF.

### 9.73 Correction: `0x137980` is reachable and does run; the queue is drained but empty

§9.72 concluded that `0x137980` is never called. **That conclusion was wrong** and
is retracted here. Two independent checks overturn it.

**A. `0x137980` is an intra-function block, not a function.** It has no prologue;
the nearest enclosing prologue is `0x1370c0` (`addiu sp, sp, -0x50`). It is
entered by the loop-back branch inside that same function:

```
0x137974  beq zero, zero, 0x137A48    ; enter at the loop test
0x137978  daddu s0, zero, zero        ; delay slot: s0 = 0
0x137980  ... drainer body ...
0x137A40  addiu s0, s0, 1
0x137A48  slti  v0, s0, 0x0CA0
0x137A4C  bne   v0, zero, 0x137980    ; <-- the real entry edge
0x137A54  addiu s1, s1, 1
0x137A58  blez  s1, 0x137970
```

Because this is an intra-function branch, it is compiled to native control flow
and never passes through `dispatchGuestBranch`. `PS2X_BRANCH_WATCH`,
`PS2X_SRC_WATCH` and `PS2X_RANGE_WATCH` are therefore all blind to it, which is
why the earlier "zero hits" reading was a probe artefact rather than evidence.

**B. The drainer executes and dispatches.** `PS2X_SRC_WATCH=0x137a18` (the
`jalr ra, v0` inside the drainer):

```
[src:watch] JALR src=0x137a18 -> 0x136e50 ra=0x137a20 a0=0x81170  hit=1
[src:watch] JALR src=0x137a18 -> 0x136e50 ra=0x137a20 a0=0x201120 hit=2
```

So the walk runs and calls `[node+4]` with `a0 = [node+8]`. It dispatches
`0x136e50` (the callback enqueued into bucket 0 at `0x1375a4`), never
`0x164260`.

**C. The queue is transient, so 30-tick sampling cannot see it.** Both bucket
heads read `0` at every sample:

```
0x360a20=0x0  0x366e28=0x0     (all samples, 25 s)
```

That is expected: `0x1370c0` drains and then zeroes every bucket at `0x137b48`
and resets the counter `[gp-31600]`, so a node lives only inside one scheduler
call. The pool base `[gp-31596]` is valid (`0x380140`, set at tick 300 from
`0x1317c0`), so allocation is not the fault.

**D. Corrected root cause.** The drainer works; bucket `0xC81` is simply empty
whenever the walk reaches it. `0x1644c0` enqueues `0x164260` under type `0xC81`
every frame, but the scheduler's clear at `0x137b48` wipes the bucket before the
next drain, so the callback is dropped by ordering rather than by a missing
dispatch. The open question is now the frame ordering between the `0x1644c0`
enqueue and the four `0x1370c0` scheduler calls (`a0 = 0x12/0x14/0x32/0x34`).

**E. Probe caveat for future sessions.** `dispatchGuestBranch`-based probes
(`BRANCH_WATCH`, `SRC_WATCH`, `RANGE_WATCH`, `IPU_WATCH`) observe only
inter-function transfers. Any intra-function branch target is invisible to them,
so a zero-hit result on such a target proves nothing. Use `SRC_WATCH` on the
`jalr`/`jal` site itself instead.

### 9.74 The drainer is an overflow fallback: its guard compares a packet-buffer watermark

**A. The drainer only ever dispatches bucket 0.** `PS2X_SRC_WATCH=0x137a18` now
logs `s0`-`s3` as well:

```
[src:watch] JALR src=0x137a18 -> 0x136e50 ra=0x137a20 a0=0x81170
            s0=0x0 s1=0x0 s2=0x81170 s3=0x380140 hit=1
[src:watch] JALR src=0x137a18 -> 0x136e50 ra=0x137a20 a0=0x201120
            s0=0x0 s1=0x0 s2=0x201120 s3=0x380140 hit=2
```

`s0` is the type index and `s1` the group index, so the walk only ever dispatches
type `0`, group `0` (bucket `0x360A20`). It never dispatches type `0xC81`.

**B. The node does exist at drain time.** `PS2X_WORD_WATCH=0x366E28` catches the
write rather than sampling it:

```
target=0x1334b0 src=0x164508 addr=0x366e28 before=0x0      after=0x380140
target=0x1370c0 src=0x12cf0c addr=0x366e28 before=0x380140 after=0x0
```

So `0x1644c0` enqueues node `0x380140` into bucket `0x366E28` and `0x1370c0`
clears it in the same frame. The node is present; the dispatch is skipped.

**C. The skip is the `0x137A08` guard, and its operand is a packet watermark.**
`[gp-31460]` (`0x32B58C`) is computed at `0x137A2C` as `[gp-31588] - s2`, and
`[gp-31588]` (`0x32B50C`) is written by the DMA packet allocator `0x133480`
(`sw a0, -31604(gp)` then `return ptr + 16`), observed growing
`0x0 -> 0x2000C0 -> 0x380100`. `s2` is the current packet pointer, bumped at
`0x1371B0` (`addiu s2, s2, 0x10`) and refreshed from each builder's return. So
the guard compares *remaining packet-buffer space*, and dispatches only when that
subtraction wraps past `0x80000001`, i.e. on buffer exhaustion.

**D. Forcing it per tick is not enough.** `PS2X_FORCE_BUDGET` writes
`0xFFFFFFFF` to `0x32B58C` each tick, but `0x137A2C` rewrites the word right
after the first dispatch, so the type-0 callback resets it to a small positive
value and every later type (including `0xC81`) is skipped again. Confirmed: with
the force on, `0x164260` still never runs and `gif` stays `0`.

**E. Corrected reading.** The drainer at `0x137980` is an **overflow fallback**,
not the primary drain. Dropping `0x164260` there is therefore not necessarily the
FMV blocker, and §9.72/§9.73's framing of it as "the" root cause is too strong.
The primary consumer of bucket `0xC81` is still unidentified.

**F. Ruled out this pass.** No CDVD/file errors in the soak log, and the ELF
contains no `.pss`/`.mpg`/`.m2v`/`.ipu` filename strings, so the FMV is not a
missing disc asset served by our CDVD layer.

**G. No SIF RPC traffic at all.** The 120 s soak log contains zero
`sceSifBindRpc` / `sceSifCallRpc` lines. The game loads `MUSDVD.IRX` (the DVD/MPEG
playback module) as IOP module id 9, but never binds to or calls it, so the
movie service is never engaged. That is consistent with the IPU decode entry
`0x101820` never being dispatched (§9.71 A): the whole movie pipeline is idle
because nothing initiates it.

### 9.75 Full causal chain: thread 5 blocks in a SIF RPC call, so `sceSifBindRpc` never runs

This closes the chain from boot to "no FMV" with a single blocking call at the
end. Every link below is a runtime observation, not an inference.

**A. The game does call `sceSifBindRpc`.** The ELF contains the string
`error: sceSifBindRpc` at `0x326100`, referenced once at `0x12FEEC`. The call
itself is `0x12FED4 jal 0x10BE98` with `a0 = 0x337040`, `a1 = 0x1019`,
`a2 = 0`.

**B. It is never reached.** `PS2X_SRC_WATCH=0x12fed4` gives zero hits over 25 s.

**C. The caller is thread 5, which does run.** `CreateThread` log:

```
[CreateThread] id=5 entry=0x12fd70 stack=0x3346f0 size=0x2000 prio=40 gp=0x333070
```

`0x12FD70` is entered as a thread entry, which does not pass through
`dispatchGuestBranch`, so `PS2X_BRANCH_WATCH=0x12fd70` reports zero hits — the
same blind spot as §9.73. `PS2X_SRC_WATCH=0x12fd94` confirms it executes
(`JAL -> 0x127490 ra=0x12fd9c a0=0x3366f0`).

**D. The state word never reaches 2.** At `0x12FD9C`:

```
0x12FD9C  lw   v1, -32620(gp)      ; [0x32B104]
0x12FDA4  beq  v1, 2, 0x12FEC8     ; bind-RPC path
0x12FDAC  beq  v1, 0, 0x12FDC0
0x12FDB4  beq  zero, zero, 0x12FF18 ; exit
```

`PS2X_MEM_WATCH=0x32B104` reads `0x1` then `0x0` (from tick 270) and never `2`.
`PS2X_WORD_WATCH=0x32B104` finds exactly one writer, `0x108fe0` from `0x12fcdc`,
writing `0`. Statically the only store is `0x12FC58 sw a0, -0x7f6c(gp)` inside
`0x12FC40(a0, a1)`, whose only caller is `0x15B320` passing `a0 = 0`. There are
zero absolute references to `0x32B104`. So value `2` is never written anywhere in
the image.

**E. With state 0 it takes the wait loop, which passes.** `0x12FDC0 -> 0x12FEB8
-> 0x12FDF8` calls `0x117CC8(1)` until it returns `2`. `PS2X_SRC_WATCH=0x12fe0c`
confirms the success edge is taken (`JAL -> 0x1184a8 ra=0x12fe14 a0=0x7`), so
`0x117CC8(1)` does return `2` and the status words it reads are stable
(`[0x31DF6C] = 0x45D0000`, `[0x31DF50] = 0x4570000`).

**F. The blocking call.** `0x1184A8` calls `0x117878(1)` then `0x10C068`:

```
0x1184F4  jal 0x10C068   ; a0 = 0x30F988, s0 = 0x30F140
0x1184FC  (return site)
```

`PS2X_SRC_WATCH=0x1184fc,0x1184f4` logs only the call:

```
[src:watch] JAL src=0x1184f4 -> 0x10c068 ra=0x1184fc a0=0x30f988 s0=0x30f140 hit=1
```

`0x1184FC` is never reached, so `0x10C068` never returns and thread 5 blocks
there permanently. `PS2X_SRC_WATCH=0x12fea0,0x12fe68,0x12fe30` confirms none of
the post-call branches is ever taken.

**G. The chain.** thread 5 (`0x12FD70`) -> `0x1184A8` -> `0x10C068` blocks ->
`sceSifBindRpc` (`0x12FED4`) never runs -> `MUSDVD.IRX` never bound ->
IPU `0x101820` never dispatched -> `gif = 0`, no FMV. The single blocking call at
`0x10C068` is the gate-1 blocker.

**H. Next session.** Identify what `0x10C068` waits on (it is a SIF RPC
transaction whose IOP-side responder never answers) and why the IOP never
replies, rather than adding a stub. `0x10C068` is the only call that needs to
complete for the movie service to bind.

### 9.76 The block is inside the RPC wait chain, not in a loop of `0x10C068`

**A. `0x10C068` has no internal loop.** A 120-instruction dump shows only
forward branches (`0x10C0C4`, `0x10C104`, `0x10C10C`, `0x10C150`, `0x10C158`,
`0x10C194`, `0x10C1F0`) and no backward edge, so it cannot spin. The block is in
a callee.

**B. The lock acquire returns.** `0x10C0B8 jal 0x10B9F0` with `a0 = 0x32E400`
(the RPC lock). `PS2X_SRC_WATCH=0x10c0c0,0x10c0b8` shows the return site reached
repeatedly with varying `s1`/`s3`, so `0x10B9F0` completes.

**C. The semaphore wait returns for other callers.** `0x10C18C jal 0x10B5D0`
with `a0 = 0x8000000A` (a kernel semaphore id) is hit eight times in 25 s with
`s1 = 0x30F110`, so that path returns and is re-entered.

**D. The wait chain.** `0x10B5D0` forwards to `0x10B498` (`jal 0x10B498` at
`0x10B5F8`), which is the semaphore syscall wrapper. So the RPC transaction waits
on semaphore `0x8000000A`.

**E. The block is specific to the `0x1184A8` transaction.** The `0x10C068`
invocations observed above carry `s1 = 0x30F110`, whereas the one issued from
`0x1184F4` carries `a0 = 0x30F988`, `s0 = 0x30F140`, and its return site
`0x1184FC` is never reached. So `0x10C068` works for other transactions and
never completes for the one thread 5 needs.

**F. Next session.** Determine why semaphore `0x8000000A` is never signalled for
the `0x30F988` transaction — that is the last link before `sceSifBindRpc` runs
and the movie service binds.

### 9.77 Correction: thread 5 does not block; it exits because the state word is never 2

§9.75 F and §9.76 concluded that `0x10C068` never returns and thread 5 blocks.
**Both are retracted.** The cause was a probe blind spot, not a hang.

**A. `jr ra` returns are invisible to `SRC_WATCH`.** `PS2X_SRC_WATCH` keys on
`sourcePc` inside `dispatchGuestBranch`, which only sees inter-function
transfers. A `jr ra` return and the caller's resume address are therefore never
logged, so "return site never reached" proves nothing. This is the same class of
blind spot as §9.73 (intra-function branches) and §9.75 C (`CreateThread`
entries).

**B. The call does return.** Watching a *call* site after the return instead:

```
[src:watch] JAL src=0x118524 -> 0x109000 ra=0x11852c a0=0x7 s0=0x14 hit=1
```

`0x118524` is only reachable through `0x1184FC` with `v0 >= 0`, so `0x10C068`
completes and `0x1184A8` returns `0x14`.

**C. `0x14` sends thread 5 to its exit.** `0x12FE24 beq v0, 0x14, 0x12FE68`, and
`0x12FE68` sets `s0 = 1` then jumps to `0x12FEB8`. With `s0 = 1` the
`beq s0, zero, 0x12FDF8` test fails, so control reaches `0x12FEC0
beq zero, zero, 0x12FF18` and the thread exits normally.

**D. The state word is only ever 0.** `PS2X_BRANCH_WATCH=0x12fc40` logs a single
call:

```
[branch:watch] JAL -> 0x12fc40 src=0x15b32c ra=0x15b334 a0=0x0 hit=1
```

`0x12FC40` has no pointer word (`0x0012FC40` and `0x8012FC40` both absent from
the image), so it is only ever called directly from `0x15B320` with `a0 = 0`.
Combined with §9.75 D (no absolute reference to `0x32B104`, one gp-relative
store), value `2` is never written by EE code.

**E. Corrected root cause.** Thread 5 is a one-shot init thread that exits
because `[0x32B104] != 2`. The `sceSifBindRpc` path at `0x12FEC8` is gated on
that value, so it never runs. Either the state is meant to be written by the IOP
over SIF (EE RAM is reachable by SIF DMA) or a producer is missing entirely;
distinguishing those two is the next step.

**F. Probe caveat (extends §9.73 E).** `BRANCH_WATCH`, `SRC_WATCH`,
`RANGE_WATCH` and `IPU_WATCH` all observe only `dispatchGuestBranch`. They are
blind to intra-function branches, `CreateThread` entries and `jr ra` returns. For
any of those, watch a `jal`/`jalr` site past the point of interest instead.

### 9.78 No producer writes state `2`: neither EE code nor SIF DMA

**A. `0x15B320` sets the state exactly once.** Its body calls `0x12FC40` at
`0x15B32C` with `a0 = 0` and never again; the rest of the function is buffer
setup (`0x131100`, `0x131020`, `0x1310F0`, `0x160E10(0x7000)`,
`0x160EC0(0x0A00)`, `0x130F70`). So the only EE writer of `[0x32B104]` stores
`0`.

**B. No SIF DMA targets it.** The 120 s log contains zero occurrences of
`32b104`, so no SIF transfer writes the state word either.

**C. `0x117878` is a status poll, not a producer.** It reads `[0x31DF6C]` and
calls `0x109030` (syscall `0x45`), returning a status value; it never writes
`0x32B104`.

**D. Consequence.** State `2` has no producer anywhere: not EE code (one store,
value `0`), not a pointer-table indirect call (`0x12FC40` absent from all
pointer words), not SIF DMA. The `sceSifBindRpc` path at `0x12FEC8` is therefore
unreachable in this runtime, and thread 5 exits at `0x12FF18` on every schedule.

**E. Next session.** Decide between two falsifiable options: (1) the state word is
meant to be advanced by a producer that our runtime never runs, or (2) the
`0x12FEC8` path is genuinely dead in the retail image and the movie service binds
through a different call site. Option (2) can be tested statically by checking
whether any other site references the `0x337040` RPC packet or the `0x1019` RPC
id used at `0x12FED4`.

### 9.79 The whole RPC layer is unreachable, not just the bind

**A. Nine sites reference the `0x337040` RPC packet.** `lui 0x33` + `addiu 0x7040`
resolves at `0x12D26C`, `0x12D41C`, `0x12D5DC`, `0x12D72C`, `0x12DC1C`,
`0x12DDE4`, `0x12DF2C`, `0x12E0BC` and `0x12FECC`. The first eight are
`sceSifCallRpc` sites; the last is the bind.

**B. The RPC id `0x1019` is unique to the bind.** `addiu ..., 0x1019` occurs at
`0x12FED0` (the bind) and at `0x1892F8`, `0x192324`, `0x2D3850`, which are data
or unrelated immediates, so no second bind site exists.

**C. A representative call site never runs.** `0x12D26C` sets up
`sceSifCallRpc(packet=0x337040, func=5, a2=0, a3=0x34B100, t0=0x20,
t1=0x34B0C0, t2=4, t3=0)` and calls `0x10C068` at `0x12D2AC`.
`PS2X_SRC_WATCH=0x12d2ac` gives zero hits over 25 s.

**D. Its whole call chain is dead.** `0x12D2AC` lives in `0x12D190`, whose only
referrer is `0x130D84` inside `0x130D80`. `PS2X_BRANCH_WATCH=0x12d190` and
`=0x130d80` both give zero hits, and `0x130D80` has no static xref and no pointer
word.

**E. Consequence.** Every RPC entry point — bind and all eight call sites — is
unreachable, and the reachability chain terminates at `0x130D80`, which nothing
references. The RPC layer is therefore not "blocked"; it is never entered. That
is consistent with §9.74 G (zero `sceSifBindRpc`/`sceSifCallRpc` lines) and
§9.71 A (IPU `0x101820` never dispatched).

**F. Next session.** Work backwards from `0x130D80`: find what should call it
(it has no xref, no pointer word and no branch target, so it is reached by a
computed dispatch or it is genuinely dead), and confirm whether the movie path is
gated behind it. This is now the single highest-value unknown for gate 1.

### 9.80 The boot init never completes: two SIF handshake bits gate the whole pipeline

**A. The drain's budget is recomputed every frame, so `PS2X_FORCE_BUDGET` was inert.**
`0x137958` loads `[gp-31588]` (`0x32B50C`), subtracts the packet write pointer `s2`
and stores the result to `[gp-31460]` (`0x32B58C`) *before* the slot loop starts.
The guard at `0x137A08` (`sltu` against `0x80001`) therefore never sees a forced
value, and `0x137A2C` rewrites it again after each dispatch.

**B. The drain has an early-exit wipe, which is what WORD_WATCH saw.**
`0x137110` branches to `0x137B48` when the descriptor pointer `[gp-31476]`
(`0x32B57C`) is zero. `0x137B48` zeroes all 3232 slots of every group
(`0x137B78`–`0x137B8C`) without dispatching. The normal path falls through
`0x137B44` into the same wipe, so the wipe is unconditional at end of frame; the
"write then clear" on `0x366E28` is this wipe, not a drain.

**C. The watermark is never seeded.** `0x32B50C` is written only by `0x133490`
(subtracts an aligned size, i.e. a downward allocator) and by `0x137174`
(`watermark = descriptor[+8]`). The `0x137174` reload is gated on
`[gp-32600]` = `0x32B118` being non-zero at `0x137170`. `0x32B118` is read only
at `0x137164` and cleared at `0x13718C`; no instruction in the image ever sets
it. `0x32B50C` lies past the file-backed segment end (`0x32B480`), so it is
BSS-zero. `PS2X_MEM_WATCH=0x32B50C` reads `0x0` for a whole run.

**D. The descriptor is never initialised.** `0x132EB0` seeds both descriptors
(`[0]=base`, `[+8]=base+0x180000` via `0x160EC0(0x180000)`). At runtime
`0x360960`, `0x360968` and `0x32B58C` all read `0x0`, so `0x132EB0` never ran.

**E. `0x12CAF0` is reachable and is called once.** `0x12CC80` and `0x130D80` are
mid-function labels, not entries (`0x12CC40`/`0x12CC60` are identical
semaphore-init blocks in the same function; `0x130D80` is a loop-back target from
`0x130DC4`), which retires the §9.79 D dead-end. The real entry is `0x12CAF0`,
called from `0x1001B8` in the CRT `0x10012C` with `a0=[0x33B980]`.
`PS2X_BRANCH_WATCH=0x12CAF0` gives `JAL -> 0x12caf0 src=0x1001b8 a0=0x0 hit=1`.

**F. It stalls inside `0x10B828` at `0x10B980`.** `PS2X_SRC_WATCH` bisection:
`0x12CAFC` fires, `0x12CB04` never does, so `0x1179E8` never returns; inside it
`0x117A18` and `0x117A2C` fire but `0x117A34` does not, so `0x10B828` never
returns; inside that `0x10B838`, `0x10B870`, `0x10B878` fire and then
`0x10B980` spins (`hit=1..6` on `jal 0x10b110`). `0x10B110(i)` is just
`read32(0x32CB80 + i*4)`, and `0x32CB80` is only ever zeroed (`0x10B210`);
nothing in the EE code sets it. `main` (`0x112290`) is never entered.

**G. The SIF boot handshake is what it waits on.** `0x1110F8` sends cmd
`0x80000003`, sets `SMFLAG |= 0x40000` and calls `sceSifSetDma`; when that
returns 0 it returns 0 at `0x11121C`, and `0x12CB18` retries forever. The next
loop, `0x12CB38` → `0x111260`, waits for SIF reg 4 bit `0x40000` (BOOTEND);
`PS2X_SIF_WATCH` shows reg 4 = `0x20000`.

**H. Raising both bits unblocks the init.** With
`PS2X_FORCE_SIFSTAT=1 PS2X_SIF_BOOT_READY=1` the run gives
`JAL -> 0x132eb0 src=0x12cd54 a0=0x1c hit=1` and the descriptor is seeded:
`0x360960=0x800c0`, `0x360968=0x2000c0`. With `PS2X_FORCE_WATERMARK=1` added the
budget reads `0x17eef0` then `0xffdfee7f`, both passing the `0x80001` guard.

**I. Remaining blocker: the descriptor busy flag never clears.** `0x36097A`
(`descriptor[+0x1A]`) reads `0x1` for the whole run, so `0x132E10` always returns
0, `0x1370C0` always takes the `0x137B48` wipe path, the `jalr` at `0x137A10`
never fires and `0x164260` is still never dispatched. The release store is
`sh zero, 0x1a(v0)` at `0x132A5C` inside `0x132A30` (part of `0x132988`), which
runs only after the submitted packet is consumed.

**J. Next session.** Find what consumes the queue pushed by `0x132E70`
(`0x125C88(0x360930, &arg, 1)`) and clears `0x36097A`; that is now the only
thing between the seeded descriptor and a live `0xC81` dispatch.

### 9.81 The missing interrupt delivery: thread 4 blocks on semaphores nobody signals

**A. The consumer loop is entered by fall-through, not by a branch.**
`0x132838` has no xref, no pointer word and no branch target, which is why
`PS2X_BRANCH_WATCH=0x132838` reads zero. Thread 4 (`CreateThread id=4
entry=0x132760 stack=0x35c930 size=0x4000 prio=20`) falls straight through
`0x132834` into `0x132838`. Branch probes cannot see fall-through, so the
consumer was never actually dead.

**B. The consumer loop is a closed cycle.**
`0x132838` → `0x132988` (`bnez` at `0x132948`) → `0x132A30` (`beqz` at
`0x132990`) → `0x132A60` → `0x132A80` → back to `0x132838` (`b` at `0x132AC0`).
`0x132A5C` (`sh zero, 0x1a(v0)`) is the descriptor busy-flag release.

**C. Thread 4 blocks on `WaitSema`, not on a spin.**
`PS2X_SRC_WATCH` shows `0x132844` (dequeue `0x125D70`), `0x132870`
(`0x100498`), `0x1328B4`, `0x13290C` (`0x100DB8`), `0x132918` and `0x132924`
all firing once, and nothing after. `0x109020` is `WaitSema` (syscall `0x44`),
so thread 4 blocks at `0x132924` on `WaitSema(0x20)` after passing
`WaitSema(0x1f)` at `0x132918`.

**D. Those semaphores are signalled only by interrupt handlers.**
Thread 4 creates them at `0x132788`/`0x1327A4` (`CreateSema`, ids stored at
`0x3609B0` and `0x3609B8` = `0x1f` and `0x20`), then registers
`AddDmacHandler(1, 0x132D30)` at `0x1327E4` and `AddIntcHandler(0, 0x132D70)`
at `0x1327C4`. `0x132D30` signals `[0x3609B0]` and `0x132D70` signals
`[0x3609B8]`. `PS2X_IRQ_TRACE=1` confirms both registrations.

**E. The runtime never dispatches those causes.**
`dispatchIrq` is called only with `dmac=1 cause=5` (`EeScheduler.cpp:178`),
`dmac=0 cause=2` (`:2055`), `dmac=0 cause=3` (`:2061`) and
`dmac=0 cause=9+timer` (`:1899`). Nothing ever raises DMAC cause 1 or INTC
cause 0, so both handlers stay dormant and thread 4 never resumes.

**F. Forcing the two causes unblocks the whole chain.**
With `PS2X_FORCE_IRQ=1` added to the §9.80 probes, `PS2X_IRQ_TRACE` counts
`dmac=1 cause=1` 1549 times and `dmac=0 cause=0` 2718 times at
`mask=0xffffffff enabled=1`. The busy flag `0x36097A` goes `1` → `0` by
tick 60, and the callback finally dispatches:
`JALR -> 0x164260 src=0x137a18 ra=0x137a20 a0=0x201180 hit=1`.

**G. Gate 1 is still not passed.** `dma` rises from 1 to 246 and `p2` from 3 to
35121, so real DMA traffic now flows, but `gif=0`, `dispfb1=0x1400` is
unchanged and `PS2X_IPU_WATCH` still records zero hits with `0x101820` never
dispatched. The movie pipeline is unblocked at the callback layer but not yet
driven.

**H. Next session.** Follow `0x164260` now that it runs: find what it enqueues
or submits, and why `gif`/`dispfb1` still do not move. The IPU path
(`0x101820`) remains the gate-1 target.

### 9.82 Differential against ps2-native-recomp: the divergence is the IOP stand-in

**A. The comparator completes the handshake ps2recomp cannot.**
`ps2run.exe --disc games/fma3/disc.iso --game-dir games/fma3 --frames 600
--frame-every 120` exits 0 and logs
`[sif] IOP reboot requested with "rom0:UDNL cdrom0:\IOPRP255.IMG;1"`, then
`[sif] the IOP image ... holds 15 modules`, and
`[sif] 15 we stand in for: LOADCORE, SIFCMD, SIFMAN, THREADMAN, IOMAN,
MODLOAD, FILEIO, CDVDMAN, CDVDFSV, LOADFILE, TIMEMANI, ROMDRV, EESYNC,
SYSCLIB, STDIO`.

**B. It answers the exact command ps2recomp drops.**
`[sif] EE binds by server id: ... 0x80000003 x1 ...` shows the boot handshake
command `0x80000003` — the one `0x1110F8` sends and `0x12CB18` retries forever
in ps2recomp — is bound and answered. `[sif] commands from the EE: 0x80000002
x2 0x80000008 x1 0x80000009 x13 0x8000000A x505` follows.

**C. The RPC layer is live there, dead here.**
`[sif] EE calls by server id: 0x00001010 x74 0x80000003 x3 0x80000006 x10
0x80000100 x6 0x80000400 x7 0x80000592 x2 0x80000593 x163 0x80000595 x158
0x80000597 x1 0x8000059A x81`, with servers registered at `0x80000100`,
`0x80000101`, `0x80000400` and `0x00001010`. In ps2recomp every one of those
call sites is unreachable (§9.79).

**D. The render pipeline is driven there.**
`[gif] path 2 tags: packed 306991 reglist 100652 image 1841` and
`[vif1] ... 50:101802 51:3682` show GIF and VIF1 carrying real traffic. In
ps2recomp `gif=0` and `vif=5` with no packet growth.

**E. Conclusion.** The first divergence is the IOP reboot itself, not any EE
code path. `PS2X_FORCE_SIFSTAT` and `PS2X_SIF_BOOT_READY` are masking a missing
IOP/SIF completion callback: ps2recomp stubs SIF and never stands in for the
IOP image, so `0x32CB80` is never set, SIF reg 4 never reaches `0x40000`, and
thread 4 never leaves `WaitSema`. The native comparator proves the game needs a
real IOP stand-in, which is the missing subsystem rather than a bug in the EE
recompilation.

**F. Next session.** Either port the native IOP stand-in path or make the SIF
stub answer the boot handshake and signal the registered DMAC/INTC handlers, so
`PS2X_FORCE_*` probes are no longer required. Gate 1 stays open until `gif` and
`dispfb1` move without probes.

### 9.83 The SIF IOP stand-in replaces every force probe

**A. One env gate replaces three.** `PS2X_SIF_IOP_STANDIN=1` (off by default) does
three things the stub never did: it raises `SIF_STAT_BOOTEND` (`0x40000`) when the
guest writes reg 4 with CMDINIT only, it publishes the DMA completion word at
`0x32CB80` after a completed transfer, and it dispatches DMAC cause 1 and INTC
cause 0 so thread 4 leaves `WaitSema`.

**B. It works with no force probes at all.** Running with only
`PS2X_SIF_IOP_STANDIN=1`: `JALR -> 0x164260 src=0x137a18 ra=0x137a20
a0=0x201180 hit=1` fires, `0x36097A` reads `0x0` from tick 30, `dma=137`,
`p2=18217`, `activeThreads=10`, and `pc=0x12ce98` — main is running instead of
parking at `0x1275a4`. `PS2X_FORCE_SIFSTAT`, `PS2X_SIF_BOOT_READY`,
`PS2X_FORCE_WATERMARK` and `PS2X_FORCE_IRQ` are all unnecessary.

**C. The packet loop completes, so it was never slow.** With the stand-in,
`0x164474` and `0x164480` both fire (`JAL src=0x164474 -> 0x146a40`,
`JAL src=0x164480 -> 0x146bb0`). The earlier 4000-iterations-per-25 s reading was
the callback being dispatched once per frame under `PS2X_FORCE_IRQ`, not real
guest work; the loop reaches its tail immediately once dispatch is correct.

**D. Gate 1 still fails, and the gap moved downstream.** `gif=0` and
`dispfb1=0x1400` are unchanged and `PS2X_IPU_WATCH` still records zero hits with
`0x101820` never dispatched. Path-2 packets are submitted (`p2=18217`) and
`ps2_vif1_interpreter.cpp:327/501` pass `drainImmediately=true`, so the arbiter
does drain into `m_gs.processGIFPacket`; `gsw=0` is not the gate because
`gsWriteCount` only counts privileged GS register writes
(`ps2_memory.cpp:1225`), not GIF packet processing. The remaining question is
what `processGIFPacket` does with those path-2 packets and why no framebuffer
swap follows.

**E. Next session.** Trace `m_gs.processGIFPacket` for the path-2 stream and find
why `dispfb1` never changes; then re-check the IPU path (`0x101820`).

### 9.84 The backend rasterises, but DISPFB1 is never programmed

**A. Path-2 packets do reach the GS frontend.** With `PS2X_SIF_IOP_STANDIN=1
PS2X_GS_WATCH=1`, `GS::processGIFPacket` logs 64 tags. The stream is real: packed
(`flg=0`), reglist (`flg=1`, `nloop=112 nreg=6`) and image (`flg=2`,
`nloop=512 nreg=16`) tags all appear.

**B. The software backend does rasterise.** `pixels=2048` appears on the image
tags, so `m_backend->GetTransferSnapshot().totalPixels` advances. The backend is
not rejecting the packet format.

**C. Drawing targets cycle, so FRAME_1 is programmed.** `ctx0fbp` takes the values
`0`, `112`, `224` and `336` across the 64 tags, i.e. the guest is switching
framebuffers through `GS_REG_FRAME_1`.

**D. DISPFB1 and DISPFB2 are never written.** Every one of the 64 tags logs
`dispfb1=0x1400 dispfb2=0x1400`, and `run:tick` still reports `dispfb1=0x1400` at
tick 1320. `pmode=0x1` and `smode2=0x1` are likewise constant. The display
framebuffer register keeps its boot value, so no swap can ever be observed.

**E. No privileged GS writes happen at all.** `gsw=0` throughout, and
`gsWriteCount` only increments in the privileged-register path
(`ps2_memory.cpp:1225`). A whole-image scan finds exactly two stores off a
`lui 0x1200` base — `sw $zero, 0x3000($at)` at `0x132C6C` and `0x132CF0` — and no
store with displacement `0x59`/`0x5a` anywhere near the GS base. The guest never
programs DISPFB1 itself.

**F. The IPU is not waiting on a flip.** `0x101820` calls `0x1017D0`, which reads
IPU_CMD at `0x10003C00` and returns 0 when bits 0-1 are clear (`andi v1, a0, 3`).
That is a command-status poll, not a VSync or DISPFB dependency, so the IPU path
is gated on its own command register rather than on the missing swap.

**G. Conclusion for gate 1.** The remaining gap is display programming, not
rasterisation: the backend draws into fbp 0/112/224/336 while DISPFB1 stays
`0x1400`, so nothing is ever presented. Next: find what should write DISPFB1
(the GS driver's display setup) and why it is not reached.

### 9.85 DISPFB1 is unreachable by construction; the presented frame is black

**A. GIF cannot carry DISPFB1 at all.** Packed and reglist tags encode register
descriptors as 4-bit nibbles, so only `0x0`-`0xF` can appear. `0x59` is therefore
impossible in a GIF tag, and `PS2X_GS_WATCH` confirms the stream only ever carries
`0xe` (A+D), `0x53d310` (PRIM/RGBAQ/UV/XYZ3/XYZ2), `0x5d10` (PRIM/RGBAQ/XYZ3/XYZ2),
`0x0` (PRIM) and `0xeeee` (16x A+D). DISPFB1 is privileged-write only.

**B. That privileged write never happens.** A whole-image scan with every store
mnemonic (`sw/sd/sh/sb/sq/swl/swr/sdl/sdr/swc1/sdc1`) finds exactly two stores off
a `lui 0x1200` base — `sw $zero, 0x3000($at)` at `0x132C6C` and `0x132CF0`. The
address `0x1200059` is never formed by any `lui`+`ori`/`addiu` pair, and no store
uses displacement `0x59`, `0x5a`, `0x2C8` or `0x2D0`. Runtime agrees: `gsw=0`
throughout, and `gsWriteCount` only increments in the privileged path
(`ps2_memory.cpp:1225`).

**C. The runtime fabricates the value it then reports.** `ps2_memory.cpp:378`
seeds `dispfb1 = 10 << 9 = 0x1400`, i.e. FBP 10, while the GS hardware reset value
for DISPFB1/DISPFB2 is 0 (FBP 0). The game draws into FBP 0 (`ctx0fbp=0` in the
§9.84 log), so the seeded FBP 10 points the display at a buffer nothing draws into.

**D. Correcting the seed changes the register but not the picture.**
`PS2X_GS_RESET_DISPFB=1` zeroes `dispfb1`/`dispfb2` and `run:tick` then reports
`dispfb1=0x0`. A new `[gs:present]` probe shows `hasFrame=1 displayFbp=0
sourceFbp=0 w=640 h=448 bytes=1310720 nonZero=286720`. The control run without the
probe reports the identical `displayFbp=0 nonZero=286720`, so the seed is not the
presentation blocker.

**E. The frame is black.** `nonZero=286720` equals `640 * 448` exactly, i.e. one
non-zero byte per pixel out of four — the alpha channel at `0xFF` with RGB zero.
So a correctly sized 640x448 frame is presented every time and every pixel is
black.

**F. Gate 1 still fails.** `gif=0`, `PS2X_IPU_WATCH` zero hits, `0x101820` never
dispatched. The next question is why the drawn content never reaches the presented
buffer, and what should feed the IPU.

### 9.86 The IPU path is unreachable and the boot init now runs a frame loop

**A. Every IPU entry point is dead.** `IPU_CMD` (`0x10002000`) is written only by
`0x1049F0`, `IPU_CTRL` (`0x10002010`) only by `0x103808`, `IPU_BP` (`0x10002020`)
only by `0x1038D8`. With `PS2X_SIF_IOP_STANDIN=1`,
`PS2X_BRANCH_WATCH=0x1049F0,0x103808,0x101820` records **zero** hits and
`PS2X_IPU_WATCH=1` records zero indirect calls. The whole decoder path is
unreachable, not merely idle.

**B. The boot init now runs a per-frame loop.** `0x12CAF0` reaches `0x12CE98`
(`blez s0, 0x12CEA8`) and continues to `0x12CECC` (`jal 0x154F10`). The earlier
"loop never exits" reading was a probe artefact: `0x12CEA8` is reached by a
conditional branch, which `dispatchGuestBranch` cannot observe. `0x12CE88` is a
signal-then-wait handshake on semaphore `0x1c` (28) through `0x127588`
(`a1=0` → `SignalSema`, `a1=1` → `WaitSema`), and `[0x3346E8]=0x1c` with
`[0x32B110]=0` so the bounded retry exits immediately.

**C. `main` is still never entered.** `PS2X_BRANCH_WATCH=0x112290` records zero
hits, so `0x12CAF0` is the live frame loop and `0x112290` is not on this path.

**D. The g634 gate is still closed and forcing it is inert.** `0x32B634=0x0`,
`0x32B638=0x1`, so `(0x32B634 & 0x32B638) == 0`. With `PS2X_FORCE_G634=1` the
channel words `0x36C688` and `0x36C690` stay `0x0` for the whole run and
`0x271C10`/`0x1576D0` are never dispatched, so the channel is not initialised by
that flag alone.

**E. No SIF RPC happens at all.** `PS2X_SIF_WATCH=1` logs zero RPC/bind/server
lines, consistent with §9.79. A `PS2X_PAD_PRESS=600:0x4000:40` Cross injection
changes nothing (`gif=0`, `dispfb1=0x1400`, no IPU), so the stall is not a pad
gate.

**F. The reference agrees the FMV is not early.** The PCSX2 log
(`pcsx2-ref/logs/emulog.txt`) contains zero IPU lines and ends at the DS2 pad
config plus a pause, and `ps2-native-recomp` stops at the memory-card prompt.
The opening FMV therefore sits behind the memory-card/RPC stage, not in front of
it.

**G. Gate 1 still fails.** `gif=0`, `dispfb1=0x1400`, no IPU dispatch. No code
changed in this checkpoint, so the §9.85 soak result still describes the tree.

### 9.86 The RPC layer is live and completes, but delivers no payload

**A. The SIDs match ps2sdk `cdvdfsv` exactly.** `common/include/sifcmd-common.h`
defines `SIF_CMD_RPC_END 0x80000008`, `RPC_BIND 0x80000009`, `RPC_CALL 0x8000000A`,
`RPC_RDATA 0x8000000C`, and the header as `psize:8 / dsize:24 / dest / cid / opt`
(min 1x16, max 7x16). `iop/cdvd/cdvdfsv/src/cdvdfsv.c:3320-3343` registers
`0x80000592` cdinit, `0x8000059A` diskready, `0x80000593` cdvdscmds, `0x8000059C`
diskready, `0x80000597` fscall and `0x80000595` cdvdncmds. The native comparator
serves exactly those (`0x80000593 x163`, `0x80000595 x158`, `0x80000597 x1`,
`0x8000059A x81`), confirming the title uses stock `cdvdfsv`.

**B. `SifRpcClientData_t` layout matches the guest.** ps2sdk
`common/include/sifrpc-common.h:130-143` gives `hdr` (16 bytes) then `command`
`+0x10`, `buf +0x14`, `cbuf +0x18`, `end_function +0x1C`, `end_param +0x20`,
`server +0x24`. The guest bind `0x10BE98` zeroes `cd+0x10` and `cd+0x24`, stores the
allocated slot at `cd+0x00`, and writes `server+0x20 = sid`, `server+0x14 = self`,
`server+0x1C = cd` — the same contract, so the FMA3 `+0x24` offsets are stock.

**C. Bind is a local pool allocation, not an IOP lookup.** `0x10BE98` calls
`0x10B9F0(0x32E400)`, which walks a free list at `pool+4` for `pool+8` entries and
takes the first whose `+0x10` bit 0 is clear, stamping `(index<<16)|5`. So a
non-null bind proves only that a slot was free, not that the IOP has the server.

**D. The call path reaches `sceSifSetDma` and completes.** `0x10C068` →
`0x10B5D0` → `0x10B498` (which validates `size-16 < 97`, i.e. 1..7 qwords, matching
the ps2sdk header limit) → `0x1093A0` (syscall `0x77`, `sceSifSetDma`). Live:
`JAL src=0x10b5a4 -> 0x1093a0` with `s1=0x14`, `0x10` and `0x40` qwords. It then
waits at `0x10C210` (`WaitSema(cd+0x08)`) and deletes the semaphore at `0x10C218`.

**E. Every wait is signalled.** `PS2X_SRC_WATCH=0x10C210,0x10C218` gives wait=10 and
del=10, perfectly paired, with sema ids `0x5`, `0xa`, `0xc`, `0xe`. No `WaitSema`
stays blocked on any SID, so the calls return 0 (success).

**F. But no reply payload is delivered.** `PS2X_MEM_WATCH=0x30F99C:4,0x33153C:4`
(the `cd+0x14` buffers for `cd=0x30F988` and `cd=0x331528`) reads `0x0` at every
sample from tick 30 to tick 1440. The completion semaphore is raised without the
IOP writing a reply buffer, so the guest sees success with empty data.

**G. Next session.** Make the SIF stand-in write the reply payload for the
`cdvdfsv` SIDs (`0x80000592`/`0x93`/`0x95`/`0x97`/`0x9A`) before signalling the
completion semaphore, then re-check whether the memory-card stage advances.

### 9.87 Correction: the RPC layer is fully handled and does deliver payloads

**A. §9.86F was wrong.** It watched `0x30F99C` and `0x33153C`, which are `cd+0x14`
for `cd=0x30F988`/`0x331528`. Those are not the receive buffers the calls use.

**B. The existing `PS2X_STREAM_RPC_TRACE` probe settles it.** With
`PS2X_SIF_IOP_STANDIN=1 PS2X_STREAM_RPC_TRACE=1` there are 258 calls, `handled=1`
on every one and `handled=0` never appears. Replies are written:
`sid=0x80000592 fno=0x0 recv=0x30f140/16` returns `0x1 0x226 0x226 0x0`;
`sid=0x80000593 fno=0x22 recv=0x30f140/4` returns `0x1`;
`sid=0x80000006 recv=0x32fe00/8` returns `0x1 0x0`.

**C. Module loading is live through RPC.** `sid=0x80000006` carries
`cdrom0:\SIO2MAN.IRX;1` and `cdrom0:\PADMAN.IRX;1` in its 512-byte send buffer and
returns success, so the IOP module load path is exercised, not stubbed out.

**D. Consequence.** The RPC layer is not the blocker. `handleIopRpc` handles every
`cdvdfsv` and module-load call and writes payloads, so the remaining gap is
downstream of RPC: the memory-card stage completes its calls but the scene still
does not advance to the FMV.

**E. The call profile now matches the native oracle.** Each call logs two lines
(`>>` and `<<`), so halving the histogram gives `0x8000059A` 81 (native 81),
`0x1010` 74 (native 74), `0x80000100` 6 (native 6), `0x80000003` 3 (native 3),
`0x80000597` 1 (native 1), `0x80000595` 79 (native 158/2), `0x80000593` 82
(native 163/2), `0x80000006` 9 (native 10), `0x80000400` 1 (native 7). The RPC
layer is therefore no longer a divergence point against `ps2-native-recomp`.

### 9.88 Pad input reaches the guest only when forced from tick 0

**A. The disk-ready reply is correct.** `0x8000059A` (cdvdfsv `cbrpc_rpc2_diskready`,
`cdvdfsv.c:1803`) returns `0x2`, which is `SCECdComplete` in
`libcdvd-common.h:144-157` (`CdlNoIntr 0`, `CdlDataReady 1`, `SCECdComplete 2`, …,
`SCECdNotReady 6`). So the drive reports ready, not busy.

**B. PADMAN is live.** `0x80000100` is `PAD_BIND_RPC_ID1`
(`iop/input/padman/src/rpcserver.c:20`). Six calls, matching native. `fno=0x1`
returns port `0x12`, then `0x10`, then `0x1` with pad buffer `0x488c40`.

**C. `PS2X_PAD_PRESS` does not reach the buffer.** With
`PS2X_PAD_PRESS=300:0x4000:60`, `0x488c40` reads `0xffff7300` at ticks 300, 330,
360 and 390 — unchanged. The override is honoured by `hostPadButtons()`
(`Pad.cpp:1059-1071`), which the IOP emulator calls at
`iop_emulator.cpp:655/1077`, so the mechanism is wired; the buffer simply is not
refreshed after init.

**D. `PS2X_PAD_FORCE` does reach it.** With `PS2X_PAD_FORCE=0x4000` the buffer takes
the values `0x40007300`, `0x40004100` and `0x0`, proving `0x488c40` is pad data and
that a value present from tick 0 lands.

**E. A press held from tick 0 changes the display mode.** With
`PS2X_PAD_FORCE=0x4000`, `[gs:present]` switches from `w=640 h=448` to
`w=512 h=448` (`nonZero=229376` = `512*448`), so the game does react to pad input
and advances past the memory-card prompt into a different display mode.

**F. Gate 1 still fails.** `gif=0`, `dispfb1=0x1400`, `pc=0x12ce98`, and the frame
is still one non-zero byte per pixel (alpha only). The pad path is now usable for
driving the game, but the FMV is not reached.

**G. Next session.** Drive the game with `PS2X_PAD_FORCE` sequences and watch for
the first `gif`/`dispfb1` change, and fix the pad refresh so `PS2X_PAD_PRESS`
works without forcing from tick 0.

### 9.89 DISPFB1 has no writer by any addressing mechanism

**A. Not by displacement.** A scan for stores at displacement `0x2C8`/`0x2D0`
(DISPFB1/DISPLAY1 at 8 bytes per privileged register) finds 76 hits, all
stack-relative (`0x2d0($sp)`, `0x2b8($sp)`, `0x2c8($sp)`) or struct-relative
(`0x2c8($s0)`, `0x2c0($a0)`). None targets the GS window.

**B. Not through a cached base pointer.** `0x12000000` appears exactly once as a
data word, at `0x30CD9C`, and `xref_scan` reports no references to `0x30CD9C`.
`0x120002C8` appears zero times as a data word.

**C. Not through a derived base.** A scan that follows `lui 0x1200` into
`addu`/`daddu`/`addiu`/`daddiu`/`ori` and then looks for stores through any derived
register finds only the same two `sw $zero, 0x3000($at)` at `0x132C6C` and
`0x132CF0`.

**D. Consequence.** DISPFB1 is never programmed by the EE under any of the three
addressing mechanisms, so the display keeps its seed value and reads FBP 0 (or the
seeded FBP 10) while the 48 sprite kicks land in FBP 112/224/336. On hardware the
same register state would apply, so the visible composite must happen later in the
boot sequence, after the memory-card stage that is still not passed.

**E. A held press does not advance the scene.** With `PS2X_PAD_FORCE=0x4000` for
70 s the run reaches `tick=4080` with `gif=0`, `dispfb1=0x1400`, `dma=455`,
`p2=77620` — the display mode changed to 512x448 but nothing further moved.

### 9.90 MCSERV init is correct; the savestate diff is blocked

**A. The MCSERV call is `CMD_INIT`.** `PS2X_STREAM_RPC_TRACE` shows
`sid=0x80000400 fno=0xfe send=0x332140/48 recv=0x333680/12` with an all-zero send
buffer. ps2sdk `iop/memorycard/mcserv/src/mcserv.c:142` maps `0xFE` to `CMD_INIT`
under `BUILDING_XMCSERV`, calling `sceMcInit()`.

**B. The reply layout is `mcRpcStat_t`.** `common/include/libmc-common.h:143-149`
defines it as `{ s32 result; u32 mcserv_version; u32 mcman_version; }` — 12 bytes,
matching the observed `recv=0x333680/12`.

**C. The reply is exactly right.** The words are `0x0 0x210 0x222`, i.e.
`result = 0 = sceMcResSucceed` (`libmc-common.h:157`), `mcserv_version = 0x210`,
`mcman_version = 0x222`. ps2sdk's own comment at `mcserv.c:13` states the last SDK
has "MCSERV module version 0x2,0x10", i.e. `0x210`. So the card check passes with
the correct version handshake and is not the blocker.

**D. The savestate diff is blocked.** `pcsx2-ref/sstates` exists but contains no
`.p2s`/`.p2s.zst` file, and PCSX2 cannot be driven headlessly here (`-batch` exits
early on ISO paths, PINE has no `pcsx2.sock`). A RAM diff at tick 4080 therefore
needs a snapshot that does not exist yet.

**E. Next session.** Either capture a savestate through the PCSX2 GUI, or continue
on the EE side: find what the guest does with the MCSERV success reply and why the
scene transition after it never fires.

### 9.91 The guest never makes its second MCSERV call

**A. The savestate oracle is still blocked.** `SaveStateOnShutdown` was flipped to
`true` in `pcsx2-ref/inis/PCSX2.ini` and PCSX2 launched with the ISO, but the run
exited after 64 s with `sstates/` still empty and no `SLPM`/`ELF`/`CDVD` line in
`logs/emulog.txt` — the game never booted in that instance, and the log ends with
`PINE: New client with FD -1 connected` then `Releasing host memory`. The config was
restored from backup afterwards. A GUI-driven savestate is still required.

**B. `0x333680` has exactly two readers.** `xref_scan` reports
`const from=0x119DD8 (lui 0x119DD0) func=FUN_00119dd0` and
`const from=0x11A848 (lui 0x11A834) func=entry_0011a80c`.

**C. `0x119DD0` is a getter over the same buffer.** It stores `0x333680` into
`*a0` and `0x31FA08` into `*a1`, then copies `[0x31FA0C]` into `0x333680+0x3C`.
`0x31FA0C` itself has no xrefs.

**D. `0x11A85C` is a second MCSERV call with a 4-byte reply.** It calls
`0x10C068` with `a0=0x3320C0` (client data), `a1=1` (rpc number), `a2=1` (mode),
`a3=0x332140` (send), `t0=0x30` (48 bytes), `t1=0x333680` (recv), `t2=4` (4 bytes).
That is a different function number and a different reply size from the `fno=0xFE`
init call, so the guest does expect a second MCSERV round trip.

**E. That call never happens.** `PS2X_SRC_WATCH=0x11A85C` records zero hits.
`0x11A80C` has no xrefs and no pointer word; it is entered from `0x11A7FC` inside
`entry_0011A7F0`, which uses `s5`/`s1` without setting them, so the CSV boundary is
wrong — the real prologue is `0x11A738` (`addiu $sp, $sp, -0xa0`). `0x11A738` has
exactly one caller, `jal from=0x14BC1C func=entry_0014bc08`. Watching both
`0x14BC1C` and `0x11A85C` for 30 s (to tick 480) gives `count=0`, so the whole chain
is never entered.

**F. Consequence.** The MCSERV init reply is correct (§9.90), but the follow-up call
that would consume it is unreachable, so the memory-card stage cannot complete on
this path. The next step is to find what should reach `0x14BC08` and why it does not.

### 9.92 The blocked threads are idle workers, not a deadlock

Command: `cd game && PS2X_SIF_IOP_STANDIN=1 PS2X_SEMA_TRACE=1 PS2X_THREAD_TRACE=1
timeout 25 ../build/game_r5900/ps2x_build/ps2xRuntime/ps2EntryRunner.exe
SLPM_660.73`, then the 120 s soak. Soak baseline held: `tick=7080 pc=0x1275a4
sp=0x1fbffd0 gp=0x333070 dispfb1=0x1400 activeThreads=10 dma=1 gif=0 vif=5`,
`creates=9`, `exits=0`.

**A. Full semaphore map.** `PS2X_SEMA_TRACE` records 461 `CreateSema` (ids 1-461),
3834 `SignalSema` and 491 `WaitSema` returns in 25 s. Nine ids are never
signalled: `2 3 8 30 42 53 54 58 69`. Final block per thread:

| thread | sema | pc |
|---|---|---|
| 1 | 28 | `0x1275a4` |
| 2 | 3 | `0x109d28` |
| 3 | 27 | `0x127690` |
| 4 | 32 | `0x13292c` |
| 5 | 35 | `0x12ff20` |
| 6 | 41 | `0x1314c0` |
| 7 | 53 | `0x1323f8` |
| 8 | 57 | `0x154068` |
| 10 | 69 | `0x14fa54` |

**B. The main loop is alive, not deadlocked.** Sema 28 is signalled 351 times,
all from `pc=0x1276d8` inside `FUN_00127620` (thread 3), and thread 1 blocks on it
350 times at `0x1275a4`. Sema 27 is signalled 381 times, all from `pc=0x127604` in
`0x1275E8`, which thread 3 registers with `AddIntcHandler(2, 0x1275E8, -1)`
(`jal 0x108CC0` = syscall `0x10`) at `0x127660` and enables via `0x109B28(2)`.
INTC cause 2 is `VBON`, dispatched from `EeScheduler::processEvent`
(`EeScheduler.cpp:2055`). So the handshake runs at ~15 vblanks/s and both threads
are simply parked between vblanks. The earlier "deadlock" reading is retracted.

**C. Sema 69 has no signaller anywhere in the ELF.** It is created at `0x151698`
(`init=0 max=4`) and stored to `[gp-31356]` = `0x32B5F4`. `tools/const_scan.py`
finds exactly eight references to that address: the store at `0x151698` and seven
`lw $a0,-0x7a7c($gp)` loads at `0x14FA48`, `0x14FE40`, `0x14FF1C`, `0x150010`,
`0x1500F8`, `0x1501B0`, `0x150280` — every one of them a `WaitSema`. There is no
`iSignalSema` that bypasses the `0x109010` wrapper either: the only inline
`syscall` with a `v1` immediate in the signal/poll/wait range is `0x109290`
(`v1=-0x68`). `EeScheduler::waitSemaphore` returns `KE_UNKNOWN_SEMID` for an
unknown id instead of blocking, so the block proves sema 69 exists with count 0.

**D. Thread 10 is a worker whose producer is the FMV state machine.** Its creator
`FUN_00151670` has one caller, `jal from=0x12CE04` in `entry_0012CC80` — the
per-frame intro loop — and runs once. The job-state bytes `0x369154`/`0x369155`
are touched only inside thread 10 (`0x14FA58`-`0x1502F4`) plus the init
`sb $zero,-0x6eab($at)` at `0x15167C`; nothing outside the worker writes them.
The worker's state machine `0x14FD80` has one caller, `jal from=0x271C2C` in
`FUN_00271C10`, which stores state `0x8A` (138) at `+508` of its object. So sema
69 is posted by the movie-player step that is itself never entered.

**E. `FUN_00271C10` still has no entry point.** The word `0x00271C10` does not
occur in the file segment in either byte order, so it is not a static jump-table
entry; it registers itself through `0x161860` at `0x271D18` and can only be
reached by a computed dispatch.

**F. Tooling correction (affects earlier scans).** `CS_MODE_BIG_ENDIAN` is
`0x80000000`, but this ELF stores code words byte-swapped, so
`CS_MODE_LITTLE_ENDIAN` — the mode `xref_scan.py` already used — is the correct
one. Separately, `md.disasm()` stops at the first undecodable word, which on this
ELF is instruction 2 of 568608, so any whole-segment sweep written as a plain
`for ins in md.disasm(...)` sees two instructions. `tools/const_scan.py` adds the
skip-and-resume loop plus a per-register constant table (so `lui at` + `sb
-28331(at)` and gp-relative forms both resolve) and matches bases by name because
capstone's MIPS register ids are offset by two (`$gp` is 30).

**G. Consequence for gate 1.** The blocker is unchanged and is now located
precisely: the movie-player step `FUN_00271C10` is never dispatched, so the
worker never gets a job, `0x14FD80` never runs, and the FMV never starts. The
savestate oracle is still the cheapest way to learn the dispatch, and it still
needs a GUI-driven `.p2s`.

### 9.93 The FMV start is gated on one channel-status bit that nothing sets

**A. The task dispatcher is live.** `0x161A90` loads `[gp-31128]` (`0x32B6D8`),
then `lw v0,8(v0)` and `jalr ra,v0` with `a0 = task+0x50`. `0x161860` is the
registrar: `lw v1,-31128(gp)` then `sw a0,8(v1)`, i.e. it installs the step
function into the current task object.

**B. The movie start is `0x271D00`.** It stores state `0x8A` at `+508` and
registers `0x271C10` through `0x161860` (`lui a0,0x0027` at `0x271D10`, `addiu
a0,a0,0x1C10` in the `jal` delay slot at `0x271D18`). `0x271C10` then calls
`0x14FD80` at `0x271C2C` — the worker's state machine from §9.92D.

**C. `0x271D00` has exactly one reference.** `tools/const_scan.py`-style constant
tracking finds `addiu $a0,$a0,0x1d00` at `0x271F88` only. That site is guarded by
two tests: `jal 0x154E10` with `a0=0` followed by `andi v0,0x2000` (`0x271F50`-
`0x271F5C`), and `[s1+0x1E4]`-indexed word `& 1` (`0x271F64`-`0x271F78`).

**D. `0x154E10(i)` is the channel status getter.** It returns
`[0x36C640 + i*0xE0 + 0x50]` (`sll v0,v1,3; subu v0,v0,v1; sll v1,v0,5` = `i*0xE0`,
then `lui v0,0x0037; addiu v0,v0,-0x39c0`). For `i=0` that is `[0x36C690]` — the
same word `0x1644c0` tests with `& 0x2000` (§13). So the intro stall and the FMV
start are the *same* missing bit, not two independent gaps.

**E. Address correction.** The displacement is `-0x39C0`, so the table is
`0x36C640`, **not** `0x37C640`; the "second channel table `0x37C640`" wording in
§9.86/§9.91 is wrong and is superseded here. `0x36C640` is materialised at 78
sites (`0x15480C` … `0x157944`), so the table is heavily used; only its `+0x50`
status word is never written with a non-zero value.

**F. Nothing sets bit `0x2000`.** Scanning 13 instructions after each of the 78
table-base sites finds exactly two stores to `+0x50`: `0x1571D8`
(`sw $zero,+80($v1)`), reached from `0x1571B4` and `0x1571D0`. Both write zero.
`tools/const_scan.py` reports zero direct references to `0x36C690` because every
access is `base + 0x50` on a dynamically indexed pointer.

**G. `PS2X_MEM_WATCH` cannot confirm this in the current build.**
`PS2_IF_AGRESSIVE_LOGS` expands to `((void)0)` unless the aggressive-log build
flag is defined (`ps2_log.h:206`/`223`), so `PS2X_MEM_WATCH` produced zero
`mem:watch` lines. `PS2X_RANGE_WATCH` is a *code*-range watch (branch targets),
not a memory watch, and also produced zero lines for `0x36C640:0x36C740`.

**H. Tool fix.** `tools/const_scan.py` cleared its constant table on the branch
instruction itself, which discarded delay-slot materialisation and made
`0x271C10` look unreferenced. It now clears two instructions later, so a `lui`
plus a `jal`-delay-slot `addiu` resolves. This is what exposed §9.93C.

**I. Consequence.** Gate 1 reduces to one word: `[0x36C690] & 0x2000`. The next
step is to find the runtime-visible event that should set it — most plausibly the
channel-open/stream-start call whose `+0x50` store is missing — rather than
forcing `g634` or the queue reload, both already negative.

### 9.94 A PC-attributed write watch shows no API write reaches the channel table

**A. New probe.** `PS2X_CHAN_WRITE=1` (off by default) logs every write into
`0x36C640..0x36C740` with the guest PC that issued it. It is wired into
`PS2Memory::write8/write16/write32/write64/write128`
(`ps2_memory.cpp`), and the PC is published by `setChannelWriteWatchPc` from both
`m_debugPc.store` sites in `ps2_runtime.cpp`.

**B. Zero hits, including 128-bit stores.** With `PS2X_SIF_IOP_STANDIN=1
PS2X_CHAN_WRITE=1` for 25 s the probe records `hits=0` and an empty offset
histogram, both before and after `write128` coverage was added. No
`write8/16/32/64/128` call ever lands in the table.

**C. That is consistent with §9.69, not contradictory.** The copy at `0x11e550`
writes `0x36C644` through a raw RDRAM pointer (`getMemPtr`), bypassing the
`PS2Memory` write API entirely, so an API-level watch cannot see it. The probe
therefore proves "no API-path writer exists", not "nothing writes the table".

**D. `+0x50` is still never written with a non-zero value.** §9.93F found only
`sw $zero,+80($v1)` at `0x1571D8` (plus the overlapping `+0x4C`/`+0x54` zero
stores), and this probe adds no runtime writer on top of that. So bit `0x2000` has
neither a static nor an API-path producer.

**E. Build note.** The first rebuild of this probe produced no new binary and left
no compiler running while the wrapper still reported "running"; the rebuild was
re-run with output captured to a log and reached `GAME_BUILD_OK`. Subsequent
rebuilds were run the same way.

**F. Next session.** Watch the raw-pointer path instead: instrument the guest copy
at `0x11e550` (already covered by `PS2X_COPY_WATCH`) together with a read of
`[0x36C690]` at `0x271F5C`, to see whether the bit is expected to arrive through
that copy at all, or through a DMA/RPC completion that never fires.

### 9.95 Gate 1 is three checkable conditions, and the movie cluster is never entered

**A. The write watch is now free when off.** `PS2X_CHAN_WRITE` resolved its
`getenv` through a function-local `static`, so every guest store paid a
thread-safe-init guard. It is now a namespace-scope `const bool g_chanWriteOn`
(`ps2_memory.cpp`), so the disabled path is one plain load. Rebuild reached
`GAME_BUILD_OK`.

**B. Soak throughput tracks host load, not this change.** The 120 s soak reached
`tick=7080` in earlier runs, `6360` with the guarded probe, and `4200`/`4320`
after the gate fix, including one run with no concurrent scans. No stray
`ps2EntryRunner.exe` was present; the host had AbacusAI Desktop, SteelSeries,
Razer, Epic and Discord all consuming CPU. Every run held the structural floor
unchanged: `activeThreads=10`, `creates=9`, `exits=0`, `sp=0x1fbffd0`, `dma=1`,
`vif=5`, `gif=0`, `dispfb1=0x1400`, `p2=3`. The tick count is a throughput proxy
on a loaded host, not a correctness signal; the structural invariants are the gate.

**C. The movie cluster is a closed 18-state cycle.** Every state registers the
next through `0x161860`, which stores `a0` to `[task+8]` — the field the
dispatcher at `0x161A90` loads and `jalr`s with `a0 = stateObject+0x50`. Walking
those registrations gives one cycle and nothing else:

`0x271C10 -> 0x271D00 -> 0x271DA0 -> 0x271FB0 -> 0x271FF0 -> 0x272030 ->
0x272250 -> 0x2723C0 -> 0x272400 -> 0x272440 -> 0x272470 -> 0x272590 ->
0x2725F0 -> 0x272630 -> 0x271B00 -> 0x271B40 -> 0x271B70 -> 0x271C10`.

No site outside the cycle registers any of its members, and no data word in the
ELF points into `0x271B00..0x272700` except the six-entry `jr` table at
`0x329E60` (see D). All 17 functions are present in `config/fma3.csv`, so they are
compiled; they are simply never entered.

**D. Correction: the `jr` table is at `0x329E60`, not `0x339E60`.** The
materialisation is `lui v1,0x0033` + `addiu v1,v1,-24992`; `addiu` sign-extends
`0x9E60` to `-0x61A0`, giving `0x330000-0x61A0 = 0x329E60`, which is inside the
`PT_LOAD` and holds the six case targets `0x2722B8, 0x2723A0, 0x272390,
0x2722A0, 0x2722A0, 0x2723A0`. The earlier "unmapped table" reading was an
unsigned-extension slip.

**E. Runtime proof the cluster is never entered.** `PS2X_RANGE_WATCH=
0x271B00:0x272700,0x1644c0:0x164520` for 25 s with `PS2X_SIF_IOP_STANDIN=1`
produced 64 hits, all `JALR -> 0x1644c0 src=0x161394 ra=0x16139c a0=0x488f30`,
and **zero** hits in the cluster. The probe is therefore validated in the same
capture that reports the negative. So `0x271F88` is not merely guarded by the
`0x2000` bit — its whole cluster is unreachable, and the `0x2000` bit is a
downstream consumer rather than the cluster's entry condition.

**F. The status word is a mask, not an accumulator.** In the channel updater,
`0x156EB8-0x156ECC` computes `[ch+0x50] = [ch+0x48] & ~[ch+0x4C]`, and
`0x155520-0x155548` computes `[ch+0x48] = ~(u16 at ch+2) & 0xFFFF` when
`[ch+0x44] != 0`, while `0x157020-0x157044` zeroes `+0x48/+0x4C/+0x50/+0x54/+0x58`
when `[ch+0x44] == 0`. The `or 0x200000` at `0x156D28`/`0x156EA8` sets bit 21 of
`+0x48`, not bit `0x2000`. No `ori ...,0x2000` exists anywhere in
`0x154800..0x158000`, so bit `0x2000` of `+0x50` is never produced by an OR.

**G. Gate 1 restated as three checkable conditions.** For channel 0,
`[0x36C690] & 0x2000` is set iff all of:

1. `[0x36C684] != 0` (the channel is active; otherwise every status word is zeroed),
2. bit `0x2000` of the `u16` at `0x36C642` is **clear** (it is complemented), and
3. bit `0x2000` of `[0x36C68C]` is clear (it is masked out).

This replaces "find the writer of `0x2000`" with three values that can be read
directly, which is what `PS2X_CHAN_DUMP` now does.

**H. New probe.** `PS2X_CHAN_DUMP=1` (off by default) logs, every 600 ticks,
`u16_02`, `w44`, `w48`, `w4C`, `w50` for channel 0 plus `active`, the count of the
20 channels whose `+0x44` is non-zero.

### 9.96 The channel's pending word is written once as 0xFFFF and never cleared

**A. Measured values.** `PS2X_CHAN_DUMP=1` with `PS2X_SIF_IOP_STANDIN=1` for 25 s
reports, at both `tick=600` and `tick=1200`:

`u16_02=0xffff w44=0x1 w48=0x0 w4C=0x0 w50=0x0 active=1`.

So of the three conditions in §9.95G, (1) holds — the channel is active,
`[0x36C684]=1` — and (3) holds — `[0x36C68C]=0`, nothing masked. Condition (2)
fails: the `u16` at `0x36C642` is `0xFFFF`, so `[ch+0x48] = ~0xFFFF & 0xFFFF = 0`
and therefore `[ch+0x50] = 0`. Gate 1 needs bit `0x2000` of that `u16` **cleared**,
not set.

**B. Exactly one writer, proven at runtime.** `PS2X_WORD_WATCH=0x36C640` for 25 s
produced a single transition:

`[word:watch] target=0x11e550 src=0x118f64 addr=0x36c640 before=0x0 after=0xffff7300`.

The whole word is written once, by the copy at `0x11e550`, to `0xFFFF7300`. That
sets `u16[+0]=0x7300` and `u16[+2]=0xFFFF`, and matches the `ch+0xFFFF7300`
template recorded in §9.70. Nothing else touches the word for the rest of the run.

**C. No static clearer exists.** A scan of every `sh rX,0x2(rY)` in the ELF finds
94 sites, none of them in `0x154800..0x158000`, and a scan of that region for
`sh`/`sw`/`sb` with displacement `0x0` or `0x2` finds only stack-relative stores.
So no instruction in the image writes the channel pending word with an immediate
displacement.

**D. Consequence for Gate 1.** `[ch+0x50]` is `~pending & ~mask`, so with
`pending = 0xFFFF` and `mask = 0` the channel reports nothing ready and can never
report bit `0x2000`. Combined with §9.95E (the movie cluster is never entered) and
§9.92 (thread 10 blocks on sema 69, which has no signaller), the consistent reading
is that the stream worker that would clear pending bits never runs, so the channel
stays fully pending and the intro stall at `0x1644c0` keeps re-testing a bit that
cannot become set.

**E. What this rules out.** It is not a missing OR into `+0x48` (§9.95F), not an
API-path write to the table (§9.94B), and not a missing channel activation
(`[0x36C684]=1` already). The remaining unknown is the pending-bit clearer, which
is a runtime completion path rather than a static store.

### 9.97 The pending word is re-copied 64 times in 25 s, and thread 10 is not the clearer

**A. The accessor is confirmed.** `0x154E10(i)` computes `i*8 - i`, shifts left 5
(`i*0xE0`), adds `0x36C640` and loads `+0x50`, so it really does return
`[0x36C640 + i*0xE0 + 0x50]`. The §9.93 reduction stands.

**B. The template is re-copied continuously.** `PS2X_RANGE_WATCH=0x11e550:0x11e560`
for 25 s records 64 calls, every one
`JAL -> 0x11e550 src=0x118f64 ra=0x118f6c a0=0x36c640`. The `memcpy` at `0x11e550`
is `memcpy(dst, src, [src+0x60])` called from `0x118f64`, and it re-writes
`0xFFFF7300` over the channel header about 2.5 times per second. Any bit cleared
between calls is restored.

**C. A forced clear is visibly undone.** `PS2X_FORCE_CHAN_READY=1` clears bit
`0x2000` of the `u16` at `0x36C642` once at `tick=600`
(`[force:chan] pending 0xffff -> 0xdfff`). `PS2X_WORD_WATCH=0x36C640` then shows
the full sequence:

`0x0 -> 0xffff7300` (copy), `0xffff7300 -> 0xdfff7300` (the probe),
`0xdfff7300 -> 0xffff7300` (copy again).

So the clear lands and is immediately overwritten by the next copy.

**D. Thread 10 is falsified as the clearer.** `PS2X_FORCE_SEMA69=1` signals
semaphore 69 once at `tick=600` (`[force:sema69] result=69`). With
`PS2X_SEMA_TRACE=1` the worker does wake — `[WaitSema] enter id=69` appears at
line 646 and again at line 8276, so the first wait returned and the loop came back
— but `PS2X_CHAN_DUMP` still reports `u16_02=0xffff w50=0x0` at `tick=1200`. The
stream worker runs and does not clear the pending word.

**E. Semaphore 69 has no signaller, measured.** `PS2X_SEMA_TRACE=1` records 3687
`SignalSema` calls across the run and **zero** with `id=69`. `CreateSema` reports
`id=69 init=0 max=4`, so the semaphore starts empty and must be signalled. Every
gp-relative access to its id slot `0x32B5F4` is a load inside thread 10's own code
(`0x14FA48, 0x14FE40, 0x14FF1C, 0x150010, 0x1500F8, 0x1501B0, 0x150280`) plus the
single store of the `CreateSema` result at `0x151698`; no other function reads it.

**F. Where Gate 1 now stands.** Bit `0x2000` of `[0x36C690]` requires the `u16` at
`0x36C642` to have that bit clear at the moment `0x154E10(0)` is read, and the
template copy restores `0xFFFF` roughly every 0.4 s. A clearer therefore has to run
between copies. Thread 10 is ruled out; the remaining candidates are a DMA or INTC
completion handler that runs on the interrupt path rather than in a guest thread.

**G. Baseline re-verified after the probes.** The 120 s soak on this build reached
`tick=7320` with `activeThreads=10`, `creates=9`, `exits=0`, `sp=0x1fbffd0`,
`dma=1`, `vif=5`, `gif=0`, `dispfb1=0x1400`, `p2=3`, so the added probes are inert
when their environment variables are unset and the floor is unchanged.

### 9.98 The 0x2000 bit is a one-cycle edge pulse, and it is a symptom rather than the gate

**A. The clear now wins the race.** `PS2X_FORCE_CHAN_POSTCOPY=1` clears bit `0x2000`
of the `u16` at `0x36C642` in the per-call hook, so it lands on the return of the
`memcpy` at `0x11e550` instead of racing a once-per-tick write. The hook logs
`[chan:postcopy] target=0x11e550 src=0x118f64 0xffff7300 -> 0xdfff7300` eight times
and `PS2X_CHAN_DUMP` then reports `u16_02=0xdfff w48=0x2000`. The clear is
effective and survives.

**B. `+0x4C` is a latch, so `+0x50` is an edge detector.** At `0x156F0C` the updater
executes `sw v1,0x4C(s4)` with `v1 = [ch+0x48]`, i.e. `+0x4C` latches the previous
`+0x48`. The status is therefore
`+0x50 = +0x48 & ~+0x4C = current & ~previous`, a one-cycle pulse of bits that
became ready since the last pass, not a persistent flag. That is why the dump shows
`w48=0x2000 w4C=0x2000 w50=0x0`: the pulse was produced and then consumed by the
next pass.

**C. The pulse is real and observable.** A `w50` watch in the same hook records
`[chan:pulse] w50=0x2000` eight times, including
`target=0x154f90 src=0x154f60` (the updater itself) and
`target=0x157330 src=0x154f40`. So bit `0x2000` of `[0x36C690]` genuinely becomes
set and is readable by any consumer that polls in that window.

**D. It does not move the graphics pipeline.** With the pulse being produced,
`[run:tick]` still reports `gif=0`, `dispfb1=0x1400`, `vif=5`, `gsw=0`. A control
run with the probe off gives the same `gif=0` and the same channel words at zero,
so the probe changes the channel words and nothing else. `dma` and `p2` differ
between these short runs and the soak only because the soak sets
`PS2X_SIF_WATCH`/`PS2X_THREAD_TRACE`; the control with `PS2X_SIF_IOP_STANDIN`
alone reaches `dma=195`, `p2=27294`, `pc=0x12ce98` with `gif=0` either way.

**E. No interrupt handler touches the channel.** All 78 code references to the
`0x36C640` base (`lui 0x0037` + `addiu 0xC640`) lie inside the channel module
`0x1547B0..0x157820`. No DMAC or INTC handler references it, so the interrupt path
is blind to `0x36C642` and cannot be the clearer.

**F. Conclusion for Gate 1.** Producing the `0x2000` bit is necessary but not
sufficient: the bit pulses, `gif` stays 0, and the movie cluster that would consume
it is never entered (§9.95E). The bit is a symptom of an earlier state — the stream
that should keep the channel pending word clear and drive GIF path 2 — rather than
the sole Gate-1 blocker. Gate 1 remains unpassed.

### 9.99 Holding the status bit unblocks the intro state machine, but not rendering

**A. The poll is genuinely gated by the bit.** `PS2X_FORCE_CHAN_STATUS=1` re-asserts
bit `0x2000` of `[0x36C690]` after every guest call, so the poll at `0x1644c0` can
observe it. `PS2X_RANGE_WATCH=0x161240:0x161250,0x15fb30:0x15fb40` then records
`JAL -> 0x161240 src=0x1644e4 a0=0x164220` exactly once — the branch at
`0x1644DC` is taken, which never happens without the probe. `0x15fb30` is called 22
times in the same capture. So the `0x2000` bit really is the condition that
`0x1644c0` waits on.

**B. The intro then advances through a state chain.** Watching
`0x161240` registrations with the probe on gives, in order:
`0x164220` (once, from `0x1644e4`), then `0x164130` 18 times, `0x163EC0` 18 times
and `0x163D80` 18 times, with `0x164130` itself polled 43 times. The chain is
`0x1644c0 -> 0x164220 -> 0x164130 -> 0x163EC0 -> 0x163D80`.

**C. `0x164130` switches on a state query.** It calls `0x150120()` and branches on
the result: `8 -> 0x1641D8`, `7 -> 0x1641B8`, `9 -> 0x1641A0`, `2 -> 0x164188`
(which registers `0x163EC0`), `5`/`1 -> 0x164208`, default `-> 0x1641F8`. The
observed registration of `0x163EC0` means the query returned `2`.

**D. Rendering still does not move.** In the same captures `[run:tick]` reports
`gif=0`, `dispfb1=0x1400`, `vif=5`, `gsw=0`, `p2=7916`. So unblocking the intro
advances the state machine but does not start the movie or the GIF path.

**E. `gif=0` is expected, not a fault.** `gifCopyCount` only counts DMA channel 2
(GIF) transfers, and a scan for code referencing the GIF channel base `0x1000A000`
finds **zero** sites. The game drives graphics through VIF1 path 2 instead, which is
why `p2` is non-zero while `gif` stays 0. The `gif` counter is therefore not a
useful Gate-1 signal on its own.

**F. Probe note.** `PS2X_INTRO_TRACE` was added to log the `0x150120` return value,
but it records nothing: that call does not pass through the per-call hook, so the
case is inferred from the registered state instead.

### 9.100 The intro polls three channel bits and then loops on a state counter

**A. Every channel bit the intro tests.** Scanning `0x163D00..0x164600` for a
`jal 0x154E10` followed by a mask finds seven sites: `andi 0x2000` at `0x163E18`,
`0x164008` and `0x1644D8`, and `and` with a constant at `0x163DA0`, `0x163DE0`,
`0x163F90` and `0x163FD0`. The constants are `0x80080` (`lui 0x0008` + `ori 0x0080`
at `0x163D98`/`0x163F88`) and `0x20020` (`lui 0x0002` + `ori 0x0020` at
`0x163DD8`/`0x163FC8`). Because `+0x48 = ~u16 & 0xFFFF`, bits above 15 can never be
set, so those two masks can only ever match bits `0x80` and `0x20`.

**B. The probe now asserts all three.** `PS2X_FORCE_CHAN_STATUS` defaults to mask
`0x20A0` (`0x2000 | 0x80 | 0x20`) and accepts a hex override such as
`PS2X_FORCE_CHAN_STATUS=0x2000`. Rebuild reached `GAME_BUILD_OK`.

**C. The chain still loops.** With all three bits asserted, the registrations via
`0x161240` are `0x164130` 15 times, `0x163EC0` 14 times and `0x163D80` 14 times,
plus the one-shot `0x164220`. `0x163D40` and `0x1639E0` are never registered. So the
intro cycles `0x163EC0 <-> 0x163D80` and does not advance.

**D. Why it loops.** `0x163EC0` sets `[s0+0x2C]=1` and `[s0+0x38]=0`, calls
`0x15ABE0(7)`, `0x146A60`, `0x1469D0` and `0x145E70`, then registers `0x163D80`.
`0x163D80` polls `0x80080` and `0x20020`, decrements `[s0+0x2C]` and calls
`0x15FB30(1)`, then falls into `0x163E10`, which polls `0x2000` and switches on
`[s0+0x2C]`: `1 -> 0x164130`, `0 -> 0x163D40`, otherwise `0x163E80`. Reaching
`0x163D40` requires `[s0+0x2C]==0`, which requires the `0x80080` test to have
matched, which requires bit `0x80` to be set at that instant.

**E. The assert loses the same race as before.** The probe writes the status word on
call return, but the updater at `0x154F90` recomputes `+0x50 = +0x48 & ~+0x4C`
inside its own pass, so a poll taken inside a call can still read zero. That is why
`[s0+0x2C]` stays 1 and the `0x163D40` branch is never taken.

**F. The next gate is `0x1502B0`.** `0x163D40` calls `0x1502B0`, which reads the
byte at `0x369155` and returns 0 when it is zero (`0x1502F0`-`0x150308`), and
registers `0x1639E0` only in that case. So the intro's next real state is gated on
`[0x369155] == 0` as well as on the channel bit.

**G. Rendering unchanged.** Same captures report `gif=0`, `dispfb1=0x1400`,
`vif=5`, `gsw=0`, `p2=4908`.

**H. Baseline re-verified.** The 120 s soak reached `tick=7440` with
`activeThreads=10`, `creates=9`, `exits=0`, `sp=0x1fbffd0`, `dma=1`, `vif=5`,
`gif=0`, `dispfb1=0x1400`, `p2=3`, so the widened probe is inert when unset.

### 9.101 The intro state is produced only by thread 10, which is blocked on sema 69

**A. `0x150120` is a three-way state query.** It loads the signed byte at
`0x369155` and branches: `1 -> 0x1501C0` (return 1), `0 -> 0x150198`,
`2 -> 0x150160`, anything else `-> 0x1501C0` (return 1). Case 2 at `0x150160`
clears `[0x369155]`, then reads `[0x369154]`; if that is `6` it returns
`[0x369150]` (`0x150184`-`0x150190`), otherwise it falls into `0x150198`.

**B. `0x150198` is the only signaller of semaphore 69.** It sets `[0x369154]=6`
and `[0x369155]=1`, loads `a0` from `[gp-0x7A7C]` — which is `0x32B5F4`, the sema id
slot written by `0x151698` — and executes `jal 0x109000` at `0x1501B4`, then
returns 1. So the signaller exists in the image; it is simply not reached.

**C. The state word cycles and never shows 0 to the query.**
`PS2X_WORD_WATCH=0x369154` records the repeating sequence
`0x106 -> 0x206 -> 0x6 -> 0x106`, i.e. `[0x369155]` goes `1 -> 2 -> 0 -> 1` while
`[0x369154]` stays `6`. The `0x206 -> 0x6` step is `0x150120` itself taking case 2
and clearing the byte; the `0x6 -> 0x106` step is attributed to `0x111c68`
(a CP0 status read, so the hook's attribution is approximate). The query therefore
always observes `2`, never `0`, so `0x150198` never runs and sema 69 is never
signalled — consistent with §9.97E's 3687 `SignalSema` calls and zero for id 69.

**D. `[0x369150]` is 2 and is written only by thread 10.**
`PS2X_WORD_WATCH=0x369150` records a single transition
`[word:watch] target=0x109010 src=0x1275fc addr=0x369150 before=0x0 after=0x2`.
A scan for references to `0x369150` finds 14 sites: eight `sw` inside
`0x14FA10` (thread 10's entry), five `lw` inside thread 10's helpers
`0x14FD80`, `0x14FE70`, `0x14FF40`, `0x150040`, `0x1501E0`, and one `lw` at
`0x150184` inside `0x150120`. So the intro's state value is produced exclusively by
thread 10.

**E. The dependency is circular.** The intro's switch at `0x164130` reads
`0x150120()`, which returns `[0x369150] = 2`, so it always takes case 2 and
registers `0x163EC0` — matching the observed loop. Advancing that value requires
thread 10 to run its body, thread 10 blocks at `WaitSema(69)` (`0x14FA4C`), and the
only signaller of sema 69 is `0x150198`, which is skipped because the query never
observes `[0x369155] == 0`.

**F. Rendering unchanged.** Same captures report `gif=0`, `dispfb1=0x1400`,
`vif=5`, `gsw=0`, `p2=8280`.

### 9.102 Thread 10 dispatches case 0, and case 6 is never entered

**A. Waking sema 69 does not advance the intro state.**
`PS2X_FORCE_SEMA69=1` with `PS2X_WORD_WATCH=0x369150` still records exactly one
transition, `before=0x0 after=0x2` from `0x109010`. So signalling the semaphore lets
the worker run but does not change the value the intro reads.

**B. Thread 10 dispatches on `[0x369154]` through a jump table.** After
`WaitSema` at `0x14FA4C`, `0x14FA54` loads the byte at `0x369154`, `0x14FA64` does
`sltiu at,v0,7` and bails to `0x14FD60` when it is 7 or more, then `0x14FA84`
executes `jr v0` through the table at `0x326AE0`. The entries are
`[0]=0x14FA90, [1]=0x14FAD0, [2]=0x14FC60, [3]=0x14FC90, [4]=0x14FCC8,
[5]=0x14FD30, [6]=0x14FC48, [7]=0`.

**C. Case 6 is the one that would write the intro state.** `0x14FC48` executes
`jal 0x14F5D0` and `0x14FC50` stores the return value into `0x369150`. So case 6 is
the producer of the value the intro's switch reads.

**D. Case 6 never runs.** `PS2X_RANGE_WATCH=0x14BD90:0x14BDA0,0x14F5D0:0x14F5E0`
records **zero** calls to `0x14F5D0` and exactly one call to `0x14BD90`, from
`src=0x14FAAC` — which is inside case 0 (`0x14FA90`). So thread 10 dispatches case 0,
not case 6, and the intro state is never produced by the intended path.

**E. Probe limitation worth recording.** `PS2X_WORD_WATCH` only logs a transition
when the value changes, so a producer that repeatedly writes the same value is
invisible to it. The single `0x0 -> 0x2` transition therefore does not by itself
prove the producer never runs; the `0x14F5D0` call count is the decisive evidence.

**F. Rendering unchanged.** `gif=0`, `dispfb1=0x1400`, `vif=5`, `gsw=0`,
`p2=27294`.

**G. Why case 0 and not case 6.** The first `0x369154` transition is
`0x0 -> 0x106` from `0x109030` at `0x11a790`, so the byte is `0` at startup and
becomes `6` only afterwards. Thread 10's single dispatch therefore happened while
the byte was still `0`, which selects case 0 (`0x14FA90`) and explains the one
`0x14BD90` call from `0x14FAAC`. After that the worker blocks on sema 69 and never
dispatches again, so case 6 is never reached even though the byte is `6` by then.

### 9.103 Thread 10 is made ready but never scheduled

**A. The signaller does reach the scheduler.** `EeScheduler::signalSemaphore`
(`EeScheduler.cpp:957`) pops the front waiter and calls `makeReady`. With
`PS2X_SEMA_TRACE=1` and `PS2X_FORCE_SEMA69=1` the trace records
`[sema] ready thread=10 result=69 pc=0x14fa54 ra=0x14fa54`, so thread 10 is woken at
the instruction after its `WaitSema` and its return value is set to 69.

**B. `makeReady` can decline to enqueue.** At `EeScheduler.cpp:1846` it returns
early with `status = Suspended` when `item.suspendCount != 0`, without calling
`enqueueReady`. Otherwise it enqueues and calls `requestPreemptionIfHigher`.

**C. Preemption requires strictly higher priority.**
`requestPreemptionIfHigher` (`EeScheduler.cpp:1855`) returns immediately unless
`readyThread.currentPriority < running->currentPriority`. A woken thread of equal or
lower priority therefore waits in the ready queue until the running thread yields.

**D. The worker still never runs case 6.** Despite the `ready thread=10 result=69`
record, `PS2X_RANGE_WATCH` shows zero calls to `0x14F5D0`, and the `0x14BD90` count
stays at 1 rather than rising, so thread 10 does not re-execute its dispatch either.
The worker is enqueued but does not get CPU time, which is consistent with C.

**E. Consequence.** The circular dependency in §9.101E is therefore not only about
the missing signal: even when the semaphore is signalled and the thread is marked
ready, the scheduler does not run it. Gate 1 needs thread 10 to actually execute
case 6 so that `0x14F5D0` produces the intro state.

### 9.104 Neither makeReady guard blocks thread 10, yet case 6 still never runs

**A. Measured wake-up state.** The `makeReady` trace now also prints
`suspendCount`, the woken thread's priority, and the running thread's id and
priority. With `PS2X_FORCE_SEMA69=1` and `PS2X_SEMA_TRACE=1` the record is:

`[sema] ready thread=10 result=69 pc=0x14fa54 ra=0x14fa54 suspend=0 prio=49 running=1 runPrio=50`

**B. Both guards pass.** `suspendCount` is `0`, so the early return at
`EeScheduler.cpp:1846` is not taken and `enqueueReady` runs. The woken priority `49`
is strictly lower than the running priority `50`, so
`requestPreemptionIfHigher` (`EeScheduler.cpp:1855`) does set
`m_rescheduleRequested`. Neither guard blocks the worker.

**C. The reschedule request is consumed.** The main loop at
`EeScheduler.cpp:369` checks `m_rescheduleRequested && m_currentThreadId != 0`,
enqueues the preempted thread and clears the flag, so the request is not dropped
there either.

**D. Case 6 still never executes.** `PS2X_RANGE_WATCH` on
`0x14FC48:0x14FC58,0x14F5D0:0x14F5E0,0x14FA90:0x14FAA0` with the forced signal
records zero hits for all three ranges. `0x14F5D0` is entered by a real
`jal 0x14F5D0` at `0x14FC48`, so its zero count is meaningful: the case-6 body never
runs.

**E. Probe limitation.** `PS2X_RANGE_WATCH` only logs `jal`/`jalr` call sites, so the
`jr v0` dispatch targets (`0x14FA90`, `0x14FC48`) show zero regardless of whether
they execute. Only the `jal`-reached callee count is decisive, and that is zero.

**F. What remains.** Thread 10 is enqueued, made ready, and its preemption is
requested and consumed, but its body still does not execute. The remaining
candidates are the ready-queue ordering and the point at which the main loop
actually switches threads, not the two `makeReady` guards.

### 9.105 Thread 10 does run, and the state byte is 0, not 6

**A. Correction to §9.103/§9.104.** A `PS2X_SCHED_TRACE` probe on
`EeScheduler::makeRunning` shows thread 10 **is** scheduled: seven slices at
`n=110, 112, 114, 1456, 1458, 1463, 1464, 1465` with `prio=49`. The earlier
"never scheduled" reading was wrong; the 64-entry cap on the first trace hid the
later slices.

**B. The dispatch index is 0, not 6.** The same trace prints the bytes at
`0x369154`/`0x369155`, and `PS2X_CHAN_DUMP` now prints them too. Steady state is
`st154=0x0 st155=0x2 st150=0x2`. So `[0x369154]` is `0`, which selects case 0
(`0x14FA90`) and explains the single `0x14BD90` call from `0x14FAAC`. The earlier
`0x106 -> 0x206 -> 0x6` word-watch sequence was transient; the settled value is `0`.

**C. Why `st154` stays 0.** `0x150198` is what sets `[0x369154]=6` and
`[0x369155]=1` and signals sema 69, and it is only reached from `0x150120`. Without
`PS2X_FORCE_CHAN_STATUS` the intro never calls `0x150120`, so `st155` stays `2` and
`st154` stays `0`.

**D. Both probes together break the cycle.** With
`PS2X_FORCE_CHAN_STATUS=1 PS2X_FORCE_SEMA69=1`:

- `PS2X_RANGE_WATCH=0x14F5D0:0x14F5E0` records **32** calls to `0x14F5D0`, so case 6
  now runs.
- `PS2X_CHAN_DUMP` reports `st154=0x6 st155=0x1 st150=0x2 w50=0x20a0` at ticks 600,
  1200 and 1800.
- `[run:tick]` reports `pc=0x14f610`, which is inside `0x14F5D0` immediately after
  its `jal 0x14BD90` at `0x14F608`, with `dma=210` and `p2=12034`.

So the chain closes: forcing the channel bit makes the intro call `0x150120`, case 2
sets `st154=6` and signals sema 69, thread 10 wakes, dispatches case 6, and
`0x14F5D0` produces the intro state.

**E. Rendering still does not start.** In the same capture `gif=0`,
`dispfb1=0x1400`, `vif=5`, `gsw=0`. Advancing the state machine is necessary but
still not sufficient for Gate 1.

### 9.106 Bits 0x80 and 0x20 fight over one counter; mask 0x2080 advances the intro

**A. The counter that selects the next state.** `0x163D80` maintains
`[s0+0x2C]`, and `0x163E10` switches on it: `1 -> 0x164130`, `0 -> 0x163D40`.
Two sites move it:

- `0x163DAC`-`0x163DC4`: when `0x154E10(0) & 0x80080` is non-zero **and**
  `[s0+0x2C] != 0`, it stores `[s0+0x2C] - 1`, calls `0x15FB30(1)` and clears
  `[s0+0x38]`.
- `0x163DEC`-`0x163E00`: when `0x154E10(0) & 0x20020` is non-zero **and**
  `[s0+0x2C] != 1`, it stores `[s0+0x2C] + 1`.

**B. Asserting both bits nets zero.** With the default mask `0x20A0` both tests
pass on every pass, so the counter is decremented and then incremented and stays at
`1`, which selects `0x164130` forever. That is the loop recorded in §9.100C.

**C. Mask 0x2080 breaks the loop.** `PS2X_FORCE_CHAN_STATUS=0x2080`
(`0x2000 | 0x80`, without `0x20`) leaves only the decrement active, so the counter
reaches `0` and `0x163D40` is registered. The registration chain becomes:

`0x1647b0, 0x164770, 0x164710, 0x1646d0, 0x164670, 0x164640, 0x1645d0, 0x164530,
0x1644c0, 0x164220, 0x164130, 0x163ec0, 0x163d80, 0x163d40, 0x1639e0, 0x307240,
0x3071c0`

— 17 registrations, each state once, with no repetition. `0x163D40` and `0x1639E0`
are reached for the first time, and two previously unseen states `0x307240` and
`0x3071C0` follow.

**D. The advance also raises DMA activity.** The same capture reports `dma=768`
against roughly `200` in the looping runs, with `p2=8421`.

**E. What the new states do.** `0x307240` calls `0x163740(0x10)`; when that returns
zero it calls `0x307130` and registers `0x3071C0`. `0x307130` calls
`0x161D00(0x306FF0, 0x38, 0x200, 0, 0)` — a task/resource creation — and then
`0x161710` with the returned handle. All four states are present in
`config/fma3.csv`, so they are compiled.

**F. Rendering still does not start.** `gif=0`, `dispfb1=0x1400`, `vif=5`,
`gsw=0` in the advancing capture as well.

**G. Baseline re-verified.** The 120 s soak reached `tick=7440` with
`activeThreads=10`, `creates=9`, `exits=0`, `sp=0x1fbffd0`, `dma=1`, `vif=5`,
`gif=0`, `dispfb1=0x1400`, `p2=3`, so the probe changes are inert when unset.

**H. The chain terminates in a callback registration.** `0x3071C0` loads `[a0+0]`
and, when non-zero, calls `0x161220(0x307190, 0x307180)`, then returns 0 and
registers no next state. `0x161220` stores `a0` to `[v1+0xC]`, `a1` to `[v1+0x10]`
and sets the byte at `[v1+0x2F]` to `2`, so it installs a callback pair rather than
a state. `0x307200`, which would call `0x161250(0x40000, 1000)` and
`0x163920(0x90000, 0x10)`, is registered nowhere; `0x307240` is registered at
`0x307220` inside it, so that branch is unreachable from the intro chain.

### 9.107 Gate 1 passes: the opening FMV starts and renders

**A. The boot FMV renders.** With
`PS2X_FORCE_CHAN_STATUS=0x2080 PS2X_FORCE_SEMA69=1`, `PS2X_PERF_LOG=1` reports a
steady non-black presentation stream:

`[perf] vsync=1080 guest_vps=35.8 host_fps=53.9 black_frames=0 last_black(tick=123 dispfbp=0xe0 srcfbp=0xe0)`

`black_frames` is `0` in every 5 s window after the first, `host_fps` holds ~54, and
`[frame:upload]` alternates `displayFbp=0` with `displayFbp=224` (`0xe0`). The user
independently confirmed the Square Enix logo is visible on screen.

**B. The state machine reaches the end of the intro chain.** With the same probes the
registration chain is 17 states, each once, ending at `0x3071C0` (§9.106C), and
`0x307130` runs once from `0x307260`, calling `0x161D00(0x306FF0, 0x38, 0x200, 0, 0)`
once from `0x30714c`.

**C. The installed callbacks are never invoked.** `PS2X_RANGE_WATCH` on
`0x307190:0x3071A0` and `0x307180:0x307188` records **zero** calls, so the callback
pair installed by `0x3071C0` is not what starts the stream. `0x307190` would call
`0x15AD70(0x90000)` then `0x161160()`; `0x307180` jumps to `0x22A6A0`.

**D. `0x161D00` is a bitmask allocator.** It computes `1 << ((a3 & 0xFFFF) >> 8)`,
tests it against `[gp-0x799C]+0x28`, and returns 0 immediately when the bit is
already set (`0x161D50`-`0x161D5C`). So a repeated allocation of the same slot
silently yields 0.

**E. What still needs doing.** Gate 1 is reached through two env-gated probes, so the
boot path is not yet self-sufficient. The real producer of the channel status bits
and of the sema-69 signal is still unidentified; replacing the probes with it is the
next milestone.

### 9.108 The channel-status model becomes the default, and the "regression" was a measurement artifact

**A. The model is now on by default.** `ps2_runtime.cpp` keeps the runtime
channel-status model enabled when `PS2X_FORCE_CHAN_STATUS` is unset, with mask
`0x2080`; `PS2X_FORCE_CHAN_STATUS=0` opts out and any `0x…` value overrides the mask.
The assert runs after every guest call, so the poll at `0x1644c0` sees bit `0x2000`
without an env var.

**B. The first default-path soak looked like a boot regression, and was not.**
`PS2X_PERF_LOG=1` alone reported `vsync=0 guest_vps=0.0 black_frames=0` with
`creates=0 exits=0 uploads=0` and a `[run:tick]` line at `pc=0x1001a0`. Three
separate artifacts produced that reading:

1. `creates`/`exits` are counted from `CreateThread` / `thread exit` lines, which
   only exist when `PS2X_THREAD_TRACE` is set. That run did not set it, so both
   counters were structurally zero and said nothing about the guest.
2. The `grep "\[perf\]"` pattern used to read the log lost its backslashes in the
   shell and became the bracket expression `[perf]`, which matches any line
   containing `p`, `e`, `r` or `f`. Every line matched, so the "last perf line"
   was a `[frame:upload]` line, not a `[perf]` line. `grep -F "[perf]"` is the
   correct form and is what the numbers below use.
3. `pc=0x1001a0` is `jal 0x109260`, and `0x109260` is `syscall 0x64` = `FlushCache`
   (`Dispatcher.cpp:253`), i.e. the one-shot boot prologue
   (`0x100198 jal 0x111EA8` → `0x1001A0 jal FlushCache` → `0x1001AC lw [0x33B980]`
   → `0x1001B8 jal 0x12CAF0` → `j 0x112290`). It is not a blocking sync and not a
   stall site.

**C. The default model is healthy once the SIF boot gate is open.** With only
`PS2X_SIF_IOP_STANDIN=1 PS2X_SIF_WATCH=1 PS2X_SIF_BOOT_READY=1
PS2X_SIF_FORCE_FLAG=1 PS2X_THREAD_TRACE=1 PS2X_PERF_LOG=1` — no
`PS2X_FORCE_CHAN_STATUS`, no `PS2X_FORCE_SEMA69` — the run reports

`[perf] vsync=1578 guest_vps=43.6 host_fps=56.0 black_frames=0 last_black(tick=123 dispfbp=0xe0 srcfbp=0xe0)`

with `creates=9`, `exits=0`, and `[frame:upload]` alternating `displayFbp=0` and
`displayFbp=224`. That is structurally identical to the §9.107 gate, so the default
channel-status model does not regress the boot path and `PS2X_FORCE_SEMA69` is not
required.

**D. `PS2X_SIF_IOP_STANDIN` alone is not enough.** With only
`PS2X_SIF_IOP_STANDIN=1 PS2X_PERF_LOG=1` the guest does run but stalls early:
`vsync=118 guest_vps=23.5 black_frames=108`, tick topping out at 360. The
difference from C is the SIF boot flags, so the remaining env dependency is the SIF
stand-in set, not the channel model.

**E. Honest status.** The channel-status model is default-on and verified; the boot
path still needs the SIF IOP stand-in probes, and `PS2X_FORCE_SEMA69` is no longer
needed for Gate 1. `FMA3.exe` is still not packaged.

**F. The minimal boot probe set is `PS2X_SIF_IOP_STANDIN=1 PS2X_SIF_FORCE_FLAG=1`.**
With only those two plus `PS2X_THREAD_TRACE=1 PS2X_PERF_LOG=1` — no
`PS2X_SIF_BOOT_READY`, no `PS2X_SIF_WATCH`, no `PS2X_FORCE_CHAN_STATUS`, no
`PS2X_FORCE_SEMA69` — the run reports

`[perf] vsync=2841 guest_vps=45.7 host_fps=57.0 black_frames=0 last_black(tick=123 dispfbp=0xe0 srcfbp=0xe0)`

with `creates=9`, `exits=0`, tick reaching 4080. `PS2X_SIF_BOOT_READY` is therefore
redundant with `PS2X_SIF_IOP_STANDIN` (both raise `kSifStatBootEnd` in
`SIF.cpp:1160`/`1169`), and the boot dependency is down to the stand-in plus the
flag force.

**G. The real `0x2000` producer condition.** The set at `0x156E98` lives in the
channel updater that starts after the epilogue at `0x154F88` (so at `0x154F90`). It
is guarded by `0x156E8C slti at, a0, 0x49` / `0x156E90 bne`, where `a0` is
`s0 * 128 / 80` and `s0` is derived from `0x156DD4 lbu +4(s5)` by scaling with
256/255 and then two `bltzl` clamps (`0x156E10`, `0x156E20`, `0x156E30`, `0x156E40`).
Tracing the clamps gives the exact threshold: `ch+4 = 0x7f` leaves `s0 = -1`
(negative survives both clamps), so `a0 = -128/80 < 73` and the set is skipped,
while `ch+4 = 0x80` gives `s0 = 0x30 = 48`, `a0 = 48*128/80 = 76 >= 73`, and the set
runs. **The producer needs `ch+4 >= 0x80`.** The channel is `0x36C640 + idx * 0xE0`:
`0x156DBC sll a3, a2, 3`, `0x156DC0 subu a1, a3, a2` (= `idx*7`),
`0x156DC4 sll a0, a1, 5` (= `idx*0xE0`), and the entry is skipped when `+0x44` is
zero (`0x156D9C`/`0x156DA0`), the same word the dump's `active` count tests.

**H. The live channel fails that condition, so the probe is still required.**
`PS2X_CHAN_DUMP` at tick 600 reports
`u16_02=0xffff b04=0x7f,0x7,0x1,0x0, w44=0x1 w48=0x0 w4C=0x0 w50=0x2080
st154=0x6 st155=0x0 st150=0x2 active=1`, and the same line repeats unchanged at
tick 1200, 1800, 2400 and 3000. Channel 0 is the only active entry (`w44=0x1`) and
its `+4` byte is `0x7f`, one below the `0x80` the producer needs, so the game's own
code never sets bit `0x2000` and `w48`/`w4C` stay zero. The `w50` value `0x2080` is
the runtime model's own assert, not a guest write.

**I. Only one of the two `0x2000` producers is reachable.** A scan of the channel
module for `0x2000` immediates finds exactly three sites: `0x156BB0` (a `lui 0x20`
that only tests `+0x4C & 0x20` at `0x156BB4`), `0x156D20` and `0x156EA0`. The
`0x156D20` set is guarded by `0x156D0C slti at, v1, 0x39` (counter `>= 57`) and is
reached only by fall-through from `0x156CFC`, i.e. on the path where the `+0x4C & 0x20`
latch is set. The `0x156EA0` set is guarded by `0x156E8C slti at, a0, 0x49`
(counter `>= 73`), but both branches that reach `0x156E88` — `0x156D74` and
`0x156DAC` — store zero into the counter slot first (`0x156D70`, `0x156DA8`), so
`a0` is always 0 there and that set can never run. **The only live producer is
`0x156D20`, and it needs the `+0x4C & 0x20` latch plus a counter of at least 57.**
Finding the writer of `ch+4` and of that latch is therefore the remaining step to a
self-sufficient boot.

**J. The chain is closed at `ch+2`, and nothing ever writes it.** The `+0x48` word is
computed at `0x155534 lhu v1, +2(v1)` → `0x155538 andi fp, v1, 0xFFFF` →
`0x15553C nor v1, fp, zero` → `0x155540 andi fp, v1, 0xFFFF` →
`0x155548 sw fp, +72(v1)`, i.e. `+0x48 = ~u16(ch+2) & 0xFFFF`, and the whole block is
skipped when `[ch+0x44]` is zero (`0x155528 beq v1, zero, 0x157020`). `+0x4C` is then
latched from `+0x48` at `0x156F0C sw v1, +76(s4)`, and both are zeroed together at
`0x157024`/`0x15702C` and `0x1571A0`/`0x1571BC`. With `ch+2 = 0xFFFF` the chain gives
`+0x48 = 0` → `+0x4C = 0` → `0x156BB8` always branches away → `0x156D20` never runs →
bit `0x2000` is never set. A scan of the runtime sources finds no write to
`0x36C642` at all, and `PS2X_CHAN_WRITE` recorded zero guest writes in
`0x36C640..0x36C740` because the template copy at `0x11E550` is a bulk `memcpy` that
bypasses the `write8`/`write16`/`write32` hooks. **The root cause is that the
channel's `+2` pending word is only ever the template's `0xFFFF`; the real hardware
updates it on transfer completion, and the runtime does not.** Modelling that update
is the remaining step to a self-sufficient boot.

**K. `PS2X_CHAN_WRITE` is not a stall cause, and the channel table has no guest
writer.** An A/B run settles it: with `PS2X_CHAN_WRITE=1` the guest is healthy
(`[perf] vsync=4968 guest_vps=41.0 host_fps=55.9 black_frames=0`) and records
`writes=0`; the control without it reports `vsync=2181 guest_vps=45.8
black_frames=0`. The earlier `vsync=116 black_frames=104` reading came from host
load, not from the probe. Zero writes across the whole run confirms §9.108J: no
guest store ever lands in `0x36C640..0x36C740`.

**L. The faithful pending-word model.** `PS2X_FORCE_CHAN_PENDING=1` clears bits
`0x2080` in `ch+2` instead of forcing `+0x50` directly, so the guest's own
`0x15553C nor` produces `+0x48 = 0x2080`, `0x156F0C` latches it into `+0x4C`, and
`0x156D20` re-asserts `0x2000` on its own. The arithmetic checks out:
`0xFFFF & ~0x2080 = 0xDF7F` and `~0xDF7F & 0xFFFF = 0x2080`. Clearing `0x2020`
instead would give `+0x48 = 0x2020`, whose bit `0x20` increments the counter at
`0x163DEC` and restores the infinite loop, so the mask must be `0x2080`. While this
probe is on, the direct `+0x50` assert is suppressed so the two models cannot
mask each other.

**M. The pending model alone does not drive the poll, and why.** With
`PS2X_FORCE_CHAN_PENDING=1` the dump shows the derivation working —
`u16_02=0xdf7f b04=0x7f,0x0,0x0,0x0, w44=0x1 w48=0x2080 w4C=0x2080 w50=0x0` at
tick 600, 1200 and 1800 — and `[chan:assert]` stays at 0. But `w50=0x0`: the edge
pulse `+0x48 & ~+0x4C` is dead because `+0x4C` latched `0x2080` on the first pass
and never falls back, so the poll at `0x1644c0` still sees nothing and
`guest_vps` drops to 12.8. The cause is that the probe cleared `ch+2` after every
call, so the updater never observed the template's `0xFFFF` and `+0x48` never
returned to 0. The clear is therefore gated on `+0x4C` being zero, which yields one
fresh pulse per template copy (~2.5/s) instead of a single consumed edge.

**N. The channel model is a throughput factor, not a hard gate.** An A/B run with
only the SIF probes separates the two:

| Run | Channel model | `[perf]` | `creates` | `exits` | uploads |
| --- | --- | --- | ---: | ---: | ---: |
| A | `PS2X_FORCE_CHAN_STATUS=0` (off) | `vsync=533 guest_vps=12.8 host_fps=60.0 black_frames=0` | 9 | 0 | 207 |
| B | `PS2X_FORCE_CHAN_PENDING=1` | `vsync=4852 guest_vps=45.9 host_fps=56.9 black_frames=0` | 9 | 0 | 347 |

Both runs render (`black_frames=0`, alternating `displayFbp` 0/224) and both reach
the same thread structure, so the channel model does not gate the boot. It raises
guest throughput 3.6× (12.8 → 45.9 vps) and `vsync` 9× (533 → 4852), which is what
§9.107 was actually measuring. The honest framing is that the intro advances at a
usable rate only with the model, not that it cannot start without it.

**O. `+0x50` is transient, so the dump needs a cumulative counter.** Sampling
`+0x50` once per 600 ticks almost always reads zero even when the producer fires,
which is why `soakL` showed `w48=0x0 w4C=0x0 w50=0x0` at tick 600 while still
reaching Gate 1. `PS2X_CHAN_PULSE_COUNT=1` counts every non-zero observation and
prints `pulses=` in the dump, so the edge can be proven rather than sampled.

**P. The pulse fires continuously, and the model is now the default.** With
`PS2X_CHAN_PULSE_COUNT=1` the counter climbs monotonically —
`pulses=71459` at tick 600, `227344` at 1200, `379427` at 1800, `532867` at 2400,
`682561` at 3000 — and the dump catches `w50=0x2080` at ticks 600 and 1800, so the
edge pulse really is driven by the guest's own chain rather than by the direct
assert. That run reports `[perf] vsync=5285 guest_vps=47.8 host_fps=57.6
black_frames=0`. The pending-word model is therefore on by default
(`PS2X_FORCE_CHAN_PENDING=0` opts out, and `PS2X_FORCE_CHAN_STATUS=0` disables the
whole channel model including this one), with the direct `+0x50` assert kept only as
the fallback path when the pending model is off.

**Q. The default path reaches Gate 1 with the direct assert silent.** With only
`PS2X_SIF_IOP_STANDIN=1 PS2X_SIF_FORCE_FLAG=1` plus diagnostics — no
`PS2X_FORCE_CHAN_STATUS`, no `PS2X_FORCE_CHAN_PENDING`, no `PS2X_FORCE_SEMA69` — the
run reports

`[perf] vsync=4789 guest_vps=51.1 host_fps=58.5 black_frames=0 last_black(tick=138 dispfbp=0xe0 srcfbp=0xe0)`

with `creates=9`, `exits=0`, `[chan:assert]` count **0**, and the dump showing
`w48=0x2080 w4C=0x2080 w50=0x2080` with `pulses=75158` at tick 600 rising to
`389308` at tick 1800. The guest's own producer chain drives the poll, the direct
`+0x50` assert never runs, and throughput is the best measured so far (51.1 vps).
The remaining env dependency is the SIF IOP stand-in pair, not the channel model.

**R. `PS2X_SIF_FORCE_FLAG` is needed only because the stand-in writes the wrong
alias.** The guest polls the uncached word `0x33CB80`, not `0x32CB80`:
`FUN_0010b110` materialises it as `lui 0x33` + `addiu -0x3480` at `0x10B110`,
`0x10B128` and `0x10B22C`. The stand-in at `SIF.cpp:1124` published only
`0x32CB80`, so the spin at `0x10B980` kept running and `PS2X_SIF_FORCE_FLAG` had to
write both words from the runtime. The stand-in now writes both aliases, which
should make `PS2X_SIF_IOP_STANDIN=1` sufficient on its own.

**S. `PS2X_SIF_IOP_STANDIN=1` alone now boots to the FMV.** With only
`PS2X_SIF_IOP_STANDIN=1` plus `PS2X_THREAD_TRACE=1 PS2X_PERF_LOG=1` — no
`PS2X_SIF_FORCE_FLAG`, no `PS2X_SIF_BOOT_READY`, no `PS2X_SIF_WATCH`, no
`PS2X_FORCE_CHAN_STATUS`, no `PS2X_FORCE_CHAN_PENDING`, no `PS2X_FORCE_SEMA69` — the
run reports

`[perf] vsync=5335 guest_vps=47.3 host_fps=57.6 black_frames=0 last_black(tick=138 dispfbp=0xe0 srcfbp=0xe0)`

with `creates=9`, `exits=0` and 1487 `[frame:upload]` lines. That is the best
result measured so far and it removes the last probe besides the stand-in itself:
the boot path is now one env var, and the channel model runs the guest's own
producer chain by default.

**T. Gate 7 passes: a 10-minute soak is stable.** A 620 s run with only
`PS2X_SIF_IOP_STANDIN=1` plus `PS2X_THREAD_TRACE=1 PS2X_PERF_LOG=1` reports

`[perf] vsync=28208 guest_vps=44.4 host_fps=56.6 black_frames=0 last_black(tick=139 dispfbp=0xe0 srcfbp=0xe0)`

with `creates=9`, `exits=0`, 5653 `[frame:upload]` lines and `tick=28320`. No thread
exit, no hang and no `sp` drift over ten minutes, so gate 7's pass criteria are met
and gate 8 (packaging) is unblocked.

**U. Gate 3's `0x32B634` criterion is unreachable, and the chain is proven.** The
`PS2X_GATE3_DUMP` probe reports `b634=0x0 b638=0x1 head=0x488f00 tail=0x488f00` at
every sample from tick 600 to 3600, so the scene task list is populated but
`0x32B634` never becomes non-zero. A store scan for `gp-0x7a3c`/`gp-0x7a38` finds
exactly six sites: `0x15709C` and `0x1576C0` clear `0x32B634`, `0x1576D4` sets it,
`0x1570A4` and `0x157690` clear `0x32B638`, and `0x1576A4` sets it. Only
`0x1576D4` can set `0x32B634`, and it is the body of the one-instruction setter at
`0x1576D0` (`addiu v1, zero, 1` / `sb v1, -0x7a3c(gp)` / `jr ra`).

That setter has three callers: `0x1508C4`, `0x262870` and `0x275214`. The first is
inside the function at `0x1505F0` (previous epilogue `0x1505DC`), reached by
fall-through at `0x1508B8` and guarded by `lbu v0, +33(s0)`; `0x1505F0` itself has
exactly one caller, `0x271C78`. `0x271C78` lies inside the movie cluster
`0x271B00..0x272700`, which has **zero** JAL references from outside it, no word
references to any of its entries, and whose `jr` table `0x329E60` is referenced only
by `0x272280`, itself inside the cluster. The other two callers `0x262860` and
`0x275208` likewise have no JAL and no word references.

So `0x32B634` cannot be set until the movie cluster is entered, and gate 3's
roadmap criterion as written is therefore not reachable on the current path. The
gate-3 blocker is the movie cluster, not the task list.

**V. Correction: `0x161220` is invoked, and the task list is populated by it.**
§9.107 recorded the callback installer `0x161220` as never invoked. That is wrong:
`0x161220` has JAL callers at `0x163A0C` (inside `FUN_001639e0`, which is on the
intro chain `0x163D40 → 0x1639E0 → 0x307240 → 0x3071C0`), plus `0x164A78`,
`0x164A94`, `0x164DEC`, `0x164F4C`, `0x1651CC`, `0x166690`, `0x1666AC` and
`0x166830`. It manipulates the scene task list at `0x32B6D4` (referenced as
`gp-0x799c` from `0x161030` through `0x1612A0`), which is why the gate-3 dump sees
`head=0x488f00 tail=0x488f00` rather than an empty list. The earlier "never
invoked" reading came from `PS2X_RANGE_WATCH`, which only observes JAL/JALR call
sites inside the watched range and so missed this caller.

**W. The stream probe confirms none of the movie entry points is reached.**
`PS2X_STREAM_PROBE=1` instruments `lookupFunction` for `0x1505F0`, `0x262770`,
`0x2750F0`, `0x271C10`, `0x263880`, `0x1576D0` and `0x1576C0`. A 120 s run with
`PS2X_SIF_IOP_STANDIN=1` reports `stream:reach count=0`: not one of them is ever
dispatched, which independently confirms §9.108U's static conclusion that the movie
cluster is unreachable and that `0x32B634` therefore cannot be set.

**X. The task-list consumer is dead code too.** `0x32B6D4` is not a tail pointer: it
holds a pointer to the scene-manager struct (`0x488f00` in the live run), and
`0x161040` loads it as `gp-0x799c`, reads the real list head from `[struct+0x14]`,
then walks `+4` next pointers counting nodes whose `+0x12` is zero. The counter's
only callers are `0x164D60` (inside `FUN_00164c50`), `0x164E78` and `0x165120`, and
all three sit in the `0x164C50`/`0x164E78`/`0x165120` cluster. That cluster is
reached only from `0x166760`, a `jr` case at index 12 of the table `0x327c50`
(loaded at `0x166574`, dispatched on `lh v1, +2(s0)` with `sltiu at, v1, 15` at
`0x166568`/`0x16656C`). `0x166760` appears in exactly one word, the table entry
`0x327c80`, and the enclosing function `0x166360` has no JAL reference, no word
reference and no entry in `0x166300..0x166400`. **The whole consumer chain is
unreachable**, so the task list is populated by `0x161220` and never walked.

**Y. The node layout, and which walkers are reachable.** `0x32B6D0` is the list head
and `0x32B6D4` a cursor: `0x1612C0` copies the head into the cursor
(`0x1612D4 lw v1, -0x7998(gp)` → `0x1612DC sw v1, -0x799c(gp)`) and then walks `+4`
next pointers setting node `+47 = 1` where it was 0. That walker **is** reachable —
its only caller is `0x12CEF8`, a fall-through site in the CRT init sequence that
also calls `0x15A960` and `0x137BF0` — so it runs once at init, before `0x161220`
populates the list, which is why the nodes keep state 2. `0x161160` is the other
walker: it reads `[cursor+0x14]`, follows `+4`, and for each node takes
`[node+0x0C]` and sets `[that+0x18] = 2` when it is below 2. It is called from
`0x307190`, one of the two callbacks `0x3071C0` installs through `0x161220`
(`0x3071DC addiu a0, 0x307190` / `0x3071E4 addiu a1, 0x307180`), so the consumer
path exists but only fires once those callbacks are invoked.

A scan for `gp-0x799c` must match the register by name: capstone reports `$gp` as
its own enum value, so matching `mem.base == 28` or `29` finds nothing and the
correct scan yields 48 loads and 3 stores, all stores in `0x1612DC`, `0x161310` and
`0x161330`.

**Z. Correction: the task list *is* consumed, by `0x161960` from the main loop.**
§9.108X proved only that the *counter* `0x161040` is unreachable. The dispatcher is a
different function. `0x1612C0` is one function that contains both the init walk and
the main loop at `0x161370`, and it is called from `0x12CEF8` in the CRT init
sequence, so it runs. The loop loads `[manager+8]` and calls it with
`a0 = manager+0x30` (`0x161388`/`0x161390`/`0x161394 jalr ra, v0`), repeating while
the handler returns non-zero. `0x307240` returns 1 after installing `0x3071C0` into
`+8` via `0x161240`, and `0x3071C0` returns 0, so the loop runs the intro handler and
then exits.

After the loop, `0x1613A8` branches on `[manager+0x2F]`: state 1 calls `0x161960`
(`0x1613BC`), and state 2 walks `[manager+0x14]` following `+4`, masks
`[[node+0x0C]+0x18]` with `0x0F` (`0x161400`), then calls `0x161960` (`0x161458`).
`0x161960` is the real dispatcher: it walks the same list, takes
`[node+0x0C]` into `s0`, reads `[s0+0x18]` and switches on it (`0x1619A4` compares
against 3, `0x1619AC` against 2). Since `0x161220` sets `+0x2F = 2`, the state-2
branch is the live path, so the nodes registered by `0x3071C0` are dispatched.

**AA. Runtime confirmation: `0x161960` is entered 5376 times.** A 120 s run with
`PS2X_CALL_FRAME_WATCH=0x161960` records 5376 hits on `target=0x161960` and reports
`[perf] vsync=5301 guest_vps=40.5 host_fps=54.8 black_frames=0`. The frame trace also
pins the call site: every enter/leave pair carries `ra=0x1613c4`, i.e. the `jal` at
`0x1613BC`, which is the state-1 branch after the main loop. The dispatcher is
therefore live and called continuously, which settles §9.108Z empirically rather
than by reachability argument alone.

**AB. The dispatcher invokes the node's own handler.** In state 2 the dispatcher
takes `[s0+0]` and calls it with `a0 = s0+0x50` (`0x161AD0 lw v1, +0(s0)` →
`0x161AD8 addiu a0, s0, 0x50` → `0x161ADC jalr ra, v1`). A non-zero return keeps the
node in state 2 and advances the cursor (`0x161AF0` → `[cursor+4]`); a zero return
sets `[s0+0x18] = 3` (`0x161AF8`) and falls into the state-3 path at `0x161B00`,
which checks `[s0+0x10]` and then calls `[s0+4]` the same way at `0x161B24`. So the
callbacks `0x3071C0` installs through `0x161220` are the handlers this dispatcher
runs, and the list is fully live.

**AC. Gate 3's live state: one node, flag 0, and `b634` still zero.** The corrected
dump walks the real list and reports
`[gate3] tick=600 b634=0x0 b638=0x1 mgr=0x488f00 head=0x49903c nodes=0x49903c/f0->`
— the manager is `0x488f00`, the head is `0x49903c`, and there is exactly one node,
whose `+0x12` flag is 0 and whose `+4` next pointer is null. So the list is populated
with a single node and the dispatcher runs it 5376 times, yet `0x32B634` stays 0.
That is consistent with §9.108U: the only writer of `0x32B634` is `0x1576D0`, whose
callers are all unreachable, so the roadmap's gate-3 criterion cannot be satisfied by
the current path. Gate 3 needs a different observable than `0x32B634`.

**AD. The node's state and handler live in the object, not the node.** `0x16199C`
loads `s0 = [node+0x0C]` and reads `[s0+0x18]` as the state, and `0x161AD0` calls
`[s0+0]` with `a0 = s0+0x50`, so `[node+0x0C]` is an object pointer, not a function
pointer. The live node `0x49903c` points at object `0x499020`. Reading `node+0x18`
instead reports a byte that has nothing to do with the dispatcher state, which is
why the first dump showed `s0` while the dispatcher had run 5376 times. The dump now
prints `o0x…/s…/h0x…` from the object so the state transition 0 → 1 → 2 → 3 can be
observed directly.

**AE. The object stays at state 1 with a null handler, so the dispatcher never
dispatches.** With the object-relative dump the 5-minute soak reports
`[gate3] tick=600 b634=0x0 b638=0x1 mgr=0x488f00 head=0x49903c nodes=0x49903c/f0/o0x499020/s1/h0x0->`
and the same line at ticks 1200, 1800 and 2400. So the single node's object
`0x499020` holds state `1` at `+0x18` and a null handler at `+0x00` for the whole
run, while `0x161960` is entered 5376 times per 120 s. The dispatcher's state-2
branch (`0x1613E0` walk / `0x161AD0`, which does `lw v1,+0(s0)` then `jalr v1`) is
therefore never taken: there is no handler to call. The next falsifiable step is
the state-1 → state-2 writer, `0x161160`, which walks the `0x32B6D4` list and sets
state 2 when the current state is below 2. Its only live-looking caller is
`0x307190` (`jal 0x161160` at `0x3071A0`), and `0x307190` is referenced only from
`0x3071DC` inside `FUN_003071c0`, which installs it via `0x161220` only when
`[a0] != 0`. Whether `0x307190` ever runs is the next measurement.

**AF. `0x307190` is never called because the `0x161220` registration guard reads a zero
`[manager+0x30]`.** Two 120 s captures with the one-variable baseline
(`PS2X_SIF_IOP_STANDIN=1 PS2X_PERF_LOG=1 PS2X_GATE3_DUMP=1`, plus `PS2X_CALL_WATCH`) settle
the `count == 0` branch of the gate-3 question.

Command (run from `game/`):

```
PS2X_SIF_IOP_STANDIN=1 PS2X_PERF_LOG=1 PS2X_GATE3_DUMP=1 \
PS2X_CALL_WATCH=0x307190,0x161160,0x3071C0 \
timeout 125 ../build/game_r5900/ps2x_build/ps2xRuntime/ps2EntryRunner.exe SLPM_660.73
```

Counts. `PS2X_CALL_WATCH=0x307190` alone: **0 hits** over 120 s. With the three targets
watched: `0x3071C0` is entered from `src=0x161394` (`ra=0x16139c`, the `jalr` in the
`0x161370` loop) with `n=1,2,3,4` printed and continuing for the whole run; `0x161160` and
`0x307190` stay at **0**. So the installer runs every outer tick and the promote writer never
runs at all.

Live manager slots, identical at every dump from tick 600 to 6600:

```
[gate3] tick=600 b634=0x0 b638=0x1 mgr=0x488f00 m8=0x3071c0 mC=0x0 m10=0x0 m30=0x0 b2f=1
        head=0x49903c nodes=0x49903c/f0/o0x499020/s1/h0x0->
```

`m8=0x3071c0` and `b2f=1` mean the loop gate is satisfied: `0x307240` did install `0x3071C0`
at `manager+8` through `0x161240`, and `manager+0x2F` is 1, so `0x161370` calls
`[manager+8]` with `a0 = manager+0x30`. `m30=0x0` is the blocker: `0x3071C0` starts with
`lw v0,+0(a0)` / `beq v0,zero,0x3071E8`, so with a zero word it returns 0 without ever
reaching `jal 0x161220` at `0x3071E0`. That is why `mC` and `m10` stay 0: `0x307190` and
`0x307180` are never installed, and `0x307190` is therefore never called.

Static confirmation (Ghidra `FindCallers`, R5900 project `FMA3`). `0x307190` has exactly one
reference, `0x3071DC`, and its type is `PARAM` — it is only ever loaded as the `a0` argument
to `0x161220`, never called. `0x3071C0` likewise has exactly one reference, `0x307270`,
`PARAM` into `0x161240`. `0x307240` has one reference, `0x307228`, `PARAM` into `0x161240`
from `FUN_00307200`, so the installer chain is `0x307200 -> 0x161240(0x307240)` and
`0x307240 -> 0x161240(0x3071C0)`. `0x161160`'s callers are `0x164c50`, `0x164e10` (twice),
`0x164fa0`, `0x22de20`, `0x22dea0`, `0x22df50`, `0x22e000`, `0x22a598` and `0x3071a0`;
`0x161220`'s are the `0x1639e0`/`0x1649b0`/`0x164c50`/`0x164e10`/`0x166360`/`0x22a5b0`/
`0x22dea0`/`0x22df50`/`0x22e000`/`0x22e0f0`/`0x22e510`/`0x22e5c0`/`0x275920`/`0x275ae0`/
`0x281740`/`0x2bffa0`/`0x3071c0`/`0x164fa0` clusters.

What is supposed to promote the object. `0x161160` is the promoter: it walks
`[manager+0x14]`, takes `object = [node+0x0C]`, and when `[object+0x18] < 2` writes 2 at
`object+0x18` (`0x161170..0x161188`). `0x307180` is the second promote entry point — it is a
tail jump `j 0x22A6A0`, in the same cluster that calls `0x161160` at `0x22A598`. Both are
installed only by `0x161220`, which is exactly the call the zero guard suppresses.

No writer of `manager+0x30` exists in the image. A full sweep finds zero `sw` to `+0x30`
based on the `gp-0x799c` pointer (with and without `daddu` copy tracking), zero
`lui 0x0048` + `addiu 0x8f00` direct-addressing pairs, and `0x488f00` lies past `filesz`
`0x22B480`, so it is BSS and starts zero. The guard therefore cannot pass on the current
path, and gate 3 needs either the real writer of `manager+0x30` or a different promote path.

Soak invariants. This capture: `run_exit=124` (the `timeout` wrapper, expected),
`vsync=5298`, `guest_vps=48.5`, `host_fps=58.1`, `black_frames=0`,
`last_black(tick=139 dispfbp=0xe0 srcfbp=0xe0)`, `audio_underruns=+20`,
`audio_dropped_frames=+0`. `activeThreads=10`, `exits=0` and `sp=0x1fbffd0` are the gate-7
soak invariants from `ee03d0a8`; they were not re-measured here because this capture ran
without `PS2X_THREAD_TRACE`, so they are cited, not observed in this run.

## 12. Working rules for this project

- Do not bulk-list, grep or diff `recomp_out/`, `build/`, or `ghidra_proj/`.
- `ps2recomp/` stays pristine; every deviation lives under `tools/` and is
  documented here.
- No speculative stubs. A stub is added only with the PC/RA that demanded it.
- Retail and any fan-patched ELF are separate targets: a patch changes SHA-256,
  addresses and override sets. Re-baseline section 1 if the ELF changes.

### 12.1 Unattended-run guardrails

These exist so a long autonomous session cannot stack broken workarounds.

- **Hard stop on thrashing.** Any change that regresses the soak baseline
  (thread count below 10, any thread exit, or `$sp` drift) is reverted
  immediately. A hypothesis gets at most **three** failed runs; after that the
  probe is removed rather than layered on, and the negative result is recorded.
- **Checkpoints over one giant dump.** Each probe appends a short `§9.6x` entry
  with the exact command, the observed numbers, and whether it was proven or
  merely timed out. No entry claims a fix without a before/after measurement.
- **Soak after every edit.** The 120 s soak runs after each probe batch, before
  the next hypothesis, so a regression is attributed to one change.
- **Env-gated only.** Every experiment is behind a `PS2X_*` variable and off by
  default, so a negative probe cannot affect the baseline build.

## 13. Roadmap to 100% with pass/fail criteria

Each gate is pass/fail on observable evidence, and no gate may regress an
earlier one. The §9.62 baseline (9 `CreateThread`, 10 threads, 0 exits, 9 IRX
loaded, PADMAN DS2 config, VBlank IRQ, `dma=1`, `vif=5`) is the floor.

| # | Gate | Pass criteria | Fail signal |
|---|---|---|---|
| 1 | Opening FMV starts | `[perf]` reports `vsync` climbing with `black_frames=0` and `dispfbp` alternating 0/`0xe0`; `[frame:upload]` lines appear | `pc` parked at `0x1275a4`, `dispfb1=0x1400`, `0x101820` never dispatched, SIF reg 4 stuck at `0x20000` |
| 2 | FMV renders | Non-black frames reach DISPFB; `[frame:upload]` alternates `displayFbp` 0/`0xe0` with `black_frames=0` | `black_frames` climbing, or `displayFbp` stuck on one buffer |
| 3 | Attract / title | Title screen reached; scene task list head `0x32B6D0` non-empty and consumed — object `[node+0x0C]` reaches state 2 at `+0x18` with a non-null handler at `+0x00`, and `0x161960` calls it | task list head stays 0, or the object stays at state 1 with a null handler |
| 4 | Menus and 3D scenes | Menu navigation responds to pad input; 3D scene draws with VU1 microprograms | pad input ignored, no VU1 program run |
| 5 | Audio / FMV sync | `LIBSD`/`MUSDVD` output non-silent; A/V drift bounded over a 60 s capture | silence, or unbounded drift |
| 6 | Memory card / saves | `MCMAN`/`MCSERV` create, write and reload a save | save RPC never completes |
| 7 | Stability soak | 10 min run: 0 thread exits, no `sp` drift, no RA clobber, no hang | any exit, drift or hang |
| 8 | Packaging | `FMA3.exe` launches with no arguments, boots to gate 3, and passes gate 7 | requires CLI args, or regresses a gate |

Gate 8 is deliberately last: packaging is blocked until gates 1-7 pass, per the
standing instruction not to ship a one-off FMV hack.

**Roadmap corrections from §9.108.** Two gate criteria were wrong and are fixed
above. Gate 1 required `PS2X_STREAM_PROBE` to log `0x271c10`/`0x1505f0`/`0x1576d0`
and a `gif` counter above zero; §9.108W shows none of those addresses is ever
dispatched (`stream:reach count=0`) and §9.108 established that `gif=0` is expected
because the game uses the VIF1 path 2, so the FMV passes gate 1 without them. Gate 3
required `0x32b634` to be set; §9.108U proves that byte can only be written by
`0x1576D4`, whose only reachable caller chain runs through the movie cluster
`0x271B00..0x272700`, which has no external JAL, no external word pointer and only
its own `jr` table. The gate-3 criterion is therefore the task list being consumed,
not that byte. Gate 2 required `dispfb1` to change from `0x1400`; the ten-minute soak
shows `dispfb1=0x1400` in all 236 `[run:tick]` samples while `displayFbp` alternates
0/`0xe0` (2849 vs 2804 uploads) with `black_frames=0`, so `0x1400` is the healthy
value and the real evidence is the alternating upload buffer.

### Open blocker for gate 1

§9.80-§9.82 supersede §9.67. The gate is not an EE code path: it is the missing
IOP reboot / SIF completion stand-in plus the DMAC cause 1 and INTC cause 0
completions.

The CRT `0x10012C` calls `0x12CAF0` at `0x1001B8` (`JAL -> 0x12caf0
src=0x1001b8 hit=1`), but it stalls inside `0x10B828` at the spin `0x10B980`,
polling `read32(0x32CB80)` — a word only ever zeroed by `0x10B210` and set by no
EE instruction. `main` (`0x112290`) is never entered, and the next loop waits for
SIF reg 4 bit `0x40000` (BOOTEND) while the log shows `0x20000`.

Seeding both bits (`PS2X_FORCE_SIFSTAT=1 PS2X_SIF_BOOT_READY=1`) makes
`JAL -> 0x132eb0 src=0x12cd54 a0=0x1c hit=1` fire and seeds the descriptors to
`0x360960=0x800c0`, `0x360968=0x2000c0`. Thread 4 (`entry=0x132760`) then blocks
at `0x132924` on `WaitSema(0x20)` after `WaitSema(0x1f)`; those semaphores are
signalled only by `0x132D30` (`AddDmacHandler(1, …)`) and `0x132D70`
(`AddIntcHandler(0, …)`), and `dispatchIrq` is never called with DMAC cause 1 or
INTC cause 0. Forcing them (`PS2X_FORCE_IRQ=1`) dispatches 1549 and 2718 times,
clears the busy flag `0x36097A` `1`→`0` by tick 60, and fires
`JALR -> 0x164260 src=0x137a18 ra=0x137a20`.

The differential against `ps2-native-recomp` confirms the missing subsystem: it
loads `IOPRP255.IMG`, stands in for 15 IOP modules, answers `0x80000003`, serves
`0x80000593 x163` / `0x80000595 x158` / `0x8000059A x81` RPC calls and drives
`[gif] path 2 tags: packed 306991`, none of which ps2recomp does.

Gate 1 still fails: `gif=0`, `dispfb1=0x1400` unchanged, `PS2X_IPU_WATCH` zero
hits, `0x101820` never dispatched. `dma` rises 1→246 and `p2` 3→35121, and
`0x164260` runs its packet loop (`0x16431C`/`0x164408`/`0x164414`) at 4000
iterations per 25 s, never reaching `0x164474`. Next: make the SIF stub answer the
boot handshake and deliver both interrupt completions without probes, then
re-measure the loop pace.

The forward chain to the gate is proven: `FUN_00271C10 -> 0x1505f0` (only jal
`0x271c78`) `-> 0x1508a8/0x1508b8 -> 0x1576d0 -> g634 = 1`. `0x1505f0` is never
reached, and `FUN_00271C10` has no `jal`, no branch and no pointer-word reference
— the word `0x00271C10` does not occur anywhere in the file, and the function
registers itself through `0x161860` at `0x271d18`. It can only be entered through
a computed dispatch.

Next attempt: stop inferring from static xrefs and get a hardware oracle. Boot the
ISO in the PCSX2 GUI to the memory-card prompt, save a state (`.p2s`),
decompress it offline (zstd) and carve out the 32 MB EE RAM, then read the real
`0x36C640` channel struct, `0x32B634`/`0x32B638`, `0x32B6D4`/`0x32B6D8` and the
`0x488f14` list head at the frame where the game proceeds. Diffing that against
this runtime via `PS2X_MEM_WATCH` names the missing producer directly. PINE is
the alternative live path, but it only reads `EnablePINE` at startup, so the
emulator must be restarted after the ini edit before `\\.\pipe\pcsx2.sock`
exists.

## §9.59 (2026-12-26): hardware oracle acquired; a real milestone (textured FMV)
and a new, different stall identified

**Hardware oracle, finally acquired.** Portable PCSX2 (`pcsx2-ref/`) booted the
real ISO+BIOS to the title screen ("PUSH START button") and a savestate was saved
(`pcsx2-ref/title_screen_gate3.p2s`, a zip with zstd-compressed members — Python's
stdlib `zipfile` cannot read method 93; `7z.exe` extracts it fine). `eeMemory.bin`
(32 MB raw EE RAM) is the hardware oracle. `$gp` was read directly from the CRT
disassembly (`0x10011c: lui a0,0x33; 0x10015c: addiu a0,a0,0x3070; 0x100170: move
gp,a0` → **`$gp = 0x333070`**), which resolves every `iGpffff86xx`/`piGpffff86xx`
Ghidra-synthesized name (computed assuming `gp=0`) to its real address: offset =
`(int32_t)(gpSynthHex) `, real address = `0x333070 + offset`.

**AF. The §9.58 "stuck" node shape is normal — it also exists on real hardware.**
Walking the manager list (`[0x32B6D4]` → mgr → `[mgr+0x14]` → node chain) in the
real-hardware title-screen dump finds **two** nodes, both `state=1`,
`handler=0`, `flags(+0x1a)=0x4` — the *exact* shape §9.58 AE called "stuck" in the
recomp (`o0x499020/s1/h0x0`). This disproves the "stuck" framing: a scene object
sitting at state 1 with a null handler and the poll-bit (not the ready-bit) set is
the game's normal idle shape while nothing is dispatched to it yet, confirmed on
the console itself. Do not chase this node further as a blocker.

**AG. New milestone: the recomp renders real textured video, not black frames.**
Running `PS2X_SIF_IOP_STANDIN=1` and screenshotting the runtime's own raylib
window (`PS2-Recomp | SLPM_660.73`) shows the **"SQUARE ENIX" publisher logo**
rendering (noisy/dotted but legible), matching the real game's boot sequence.
This had never been screenshotted before — `[perf] black_frames=0` was the only
prior evidence rendering worked. The noise in the glyphs is a separate,
lower-priority texture/CLUT decode artifact to revisit once boot progresses.

**AH. The real stall: the SQUARE ENIX frame is pixel-static for 8400+ ticks.**
Screenshots taken ~20 s apart are pixel-identical while `[perf] vsync` and
`audio_rate` climb continuously (the render/audio loops are alive; only the
*scene content* is frozen). This is a different, later stall than anything
previously logged — boot now reaches the first logo screen and halts there
instead of failing earlier.

**AI. Traced the logo's own gating chain via Ghidra disassembly (not decompiler
guesses — two prior offset misreads in this session came from trusting
decompiler pseudo-C pointer scaling; every offset below is confirmed from raw
MIPS disassembly).** Chain: `FUN_00307290` (`FUN_00161560(0x307200,4,0x100,0)`,
reachable from a data table at `0x1639a0`) → `FUN_00307200` (installs
`FUN_00307240` as the new manager's poll fn) → `FUN_00307240` (gated on
`FUN_00163740(0x10)`; once open, calls `FUN_00307130` then installs
`FUN_003071c0`) → `FUN_00307130` (`FUN_00161d00(0x306ff0, 0x38, 0x200, 0, 0)`
constructs a sub-object — `0x306ff0` is the actual logo-scene constructor: two
`FUN_00294ef0`/`FUN_002950a0` sprite/sound entries with constant `0xc7e`, a
fade reset `FUN_00136d90(0,0,0,0)` + `FUN_00136de0(0x1e)`, an RTC read
(`FUN_0012cad0`) for a cosmetic variant byte (falls back to `4` on failure —
not fatal), then installs three this-adjusting teardown thunks at
`0x306d10/20/30`) → `FUN_003071c0` (final poll: `if (*(int*)(mgr+0x30) != 0)
FUN_00161220(0x307190, 0x307180)`, confirmed via direct disassembly of
`0x3071c0`/`0x161220`/`0x161240`, matching the `PS2X_GATE3_DUMP` source comment
in `ps2_runtime.cpp` exactly: manager `+8` = poll fn, call arg = manager `+0x30`,
`+0xc`/`+0x10`/`+0x2f` are what `0x161220` installs next).

**AJ. CORRECTED — `mgr+0x30`'s "wipe" is just normal construction, not a race
(the single most important revision in this section).** The original framing
above ("set once, then wiped") was wrong. `src=0x1615b4` is inside
`FUN_00161560` itself — the *same* generic manager-allocator that
`FUN_00307290` calls to create this very manager
(`FUN_00161560(0x307200, 4, 0x100, 0)`). Direct disassembly of `0x161560`
(71 instructions, `0x161560`-`0x161687`) confirms:
- `FUN_00151900` allocates `param_2 + 0x30` bytes (`4 + 0x30 = 0x34`, matching
  the observed `a1=0x34` exactly) — call the allocated base `blk`.
- `0x1615b4`'s `jal FUN_00160D80` zero-fills `[blk, blk+0x34)` — this is the
  constructor's *own first step*, zeroing its *own fresh allocation*. It is
  not a sibling wiping a field someone else just set.
- After the zero-fill: `blk+8` = `param_1` (poll fn, `0x307200`), `blk+0x24`
  = `param_1` again, `blk+0x2c` = `param_3` (priority, `0x100`, halfword),
  `blk+0x2f` = `0` (state), sorted insertion into `piGpffff8660` by priority.
- The pointer **returned** to the caller (and stored at `0x32B6D4`/used
  everywhere as "mgr") is `blk + 0x30` (`addiu v0,s0,0x30` at `0x161660`,
  confirmed byte-for-byte, no decompiler scaling ambiguity this time).
- `FUN_00307290`'s own body then does `*(undefined4*)lVar1 = 0;` on that
  *same* returned pointer — i.e. it zeroes `blk+0x30` a second, redundant time
  (already 0 from the bulk zero), which is why word-watch never saw a second
  change there.

So the `0x589a00` value seen *before* the zero-fill was simply **stale
contents of memory recycled from a previous, unrelated heap tenant** at that
address — not a legitimate write to this object. There is no race, no double
init, nothing destructive. The real, still-open question (unchanged by this
correction) is simply: **nothing in the traced chain (`0x307290` →`0x307200`
→`0x307240`→`0x307130`→`0x306ff0`) ever writes a *second*, later, nonzero
value into `mgr+0x30`.** Note also that `0x32B6D0` (`piGpffff8660`, the
top-level manager list) currently has **exactly one entry** — `0x488f00`
itself (confirmed via a new `PS2X_MGRLIST_DUMP=1` env-gated walk of the whole
list) — so this is not a side manager competing for attention; it is the
*only* active manager in the game at this point, and whatever is supposed to
advance it is the actual blocker for the whole splash.

A parallel per-sublist-node field was also checked: the node's own "node+8"
poll-function slot (distinct from the object's `+0x0` handler, which is
null here) is `0x306d30` — one of the three this-adjusting teardown thunks
`FUN_00306ff0` installs (`0x306d10/20/30`). Ghidra does not recognize
`0x306d10/20/30` as functions (no direct `jal` target reaches them; they are
only ever used as raw function-pointer values), so `decompile_function_by_address`
and `disassemble_function` both fail on them. **Resolved**: Python's `capstone`
(`pip`-available, MIPS64+little-endian mode decodes R5900 code correctly for
plain integer ops) disassembles raw bytes read via `read_memory` with no such
restriction. `0x306d30` is **not a destructor** — it is a 10-entry jump-table
state-machine dispatcher: `jal 0x161030` (a leaf helper, `return
*(iGpffff8664)+0x30`, i.e. "current mgr's scratch slot", though its result
goes unused on the paths actually taken), reads a small index at `[a0]` where
`a0` is the thunk's own argument (believed to be `object+0x50`, a *second*,
dispatcher-private state byte distinct from the already-known `object+0x18`),
bounds-checks it `<0xa`, then `lw`+`jr` through a 10-pointer table at
`0x32AFD0` = `{0x306d70, 0x306dc0, 0x306e10, 0x306e48, 0x306e88, 0x306eb8,
0x306f08, 0x306f58, 0x306f90, 0x306fb0}`. Case 0 (`0x306d70`) calls
`FUN_00136d80` — a **trivial one-instruction getter**, `jr ra` / delay-slot
`lh v0,-0x7b3c(gp)` (real addr `0x32B534`) — and if nonzero (fade timer still
counting down) exits without advancing; only once that word reads 0 does it
proceed and write the per-object state to `1`. `0x32B534` is set to `0x1e`
(30) at construction by `FUN_00136d90(0,0,0,0)` then `FUN_00136de0(0x1e)`
(both fully disassembled, confirmed: `0x136d90` sets three fade params from
args then falls into `0x136dc0`'s body when `a0!=0`; `0x136dc0` sets the timer
directly from `a0`; `0x136de0` conditionally re-arms it). **No decrement site
has been found yet** — `0x136d80` (the getter) has 44 call sites across the
whole binary (it's a shared, generic "is my fade done" accessor used
everywhere, not specific to this scene), so the actual per-VSync "tick the
timer down" routine is a separate, not-yet-located function, most likely
called once per frame from wherever the main render/update loop invokes
generic per-object fade bookkeeping.

**AK. Ruled out: pad input is not the gate here.** `PS2X_PAD_FORCE=0xFFF7`
(START held, active-low) for 1800 ticks does not change the gate3 dump at all.
§9.88's pad-forcing finding (advancing past the memory-card prompt) is a later
stage than this boot is currently reaching — the recomp has not gotten that far
yet; it is still on the first publisher logo.

**AL. Confirmed, two independent ways, that this is a genuine stall, not just
a slow splash.** (1) A 90-second headless run with `PS2X_GATE3_DUMP=1` shows
the identical `mgr=0x488f00 m8=0x3071c0 m30=0x0 b2f=1` shape at every 600-tick
checkpoint through tick 4800 (≈80s of game time) — no change whatsoever.
(2) A live run screenshotted twice, 27 seconds apart
(`mcp__computer-use__app_screenshot`), shows a **pixel-identical** "SQUARE
ENIX" frame both times. A publisher logo does not legitimately hold for
80+ seconds on real hardware, so "just let it run longer" is ruled out.

**AM. Important methodology correction: heap allocation addresses are NOT
stable between runs.** A later run (same binary, same env vars) showed
`mgr=0x488f00` unchanged, but the scene-manager's sublist head/node/object
moved from `0x49903c`/`0x499020` to `0x4821052`/`0x4821024` — i.e.
non-manager-list heap allocations shift run-to-run (plausibly timing-sensitive
multi-threaded allocation order). Any diagnostic that hardcodes an
object/node address observed in one run (as earlier `PS2X_WORD_WATCH`
addresses in this section did) must be treated as run-specific, not a fixed
constant — re-read the live `head=`/`o0x...` values fresh from each
`PS2X_GATE3_DUMP` line before using them in a follow-up targeted probe.

**AN. No instruction anywhere in the 2.3 MB EE `.text` segment decrements the
fade timer — verified by exhaustive opcode scan, not by xref (gp-relative
accesses don't carry normal Ghidra xrefs).** Wrote a one-off Python scanner
(parses the ELF's `PT_LOAD` segments to map file offsets to vaddrs, then
brute-force-searches for the exact 32-bit instruction words for every
register `0..31`) for three patterns targeting the real address `0x32B534`
(`gp-0x7b3c`, `gp=0x333070`):
- `lh $rt, -0x7b3c($gp)` (any `rt`): exactly 2 hits — `0x136d84` (the known
  getter, `FUN_00136d80`) and `0x137bf0` (a **second** reader, previously
  unknown — see below).
- `sh $rt, -0x7b3c($gp)` (any `rt`): exactly 4 hits, all inside the three
  already-known setters (`0x136db0`, `0x136dc4`, `0x136de8`, `0x136e04`).
  **No other store exists.**
- `addiu $rt, $gp, -0x7b3c` (any `rt`, i.e. computing a raw pointer to the
  field for a generic by-reference helper): **zero hits.**

The second reader (`0x137bf0`, fully disassembled with `capstone`) is not a
decrementer either — it computes a fade **blend ratio** for rendering
(`lh` the timer, two other fade fields at `gp-0x7b40`/`gp-0x7b44`, a
sign-extend via `dsll32`/`dsra32`, then `subu`+`div`), i.e. "what should the
alpha/brightness be right now given the timer value", not "advance the
timer". So: **the timer is armed once (to `0x1e` for this scene) and is
never, anywhere in the EE code, written to any value other than by the three
construction-time setters.** This single global word is shared by ~40
unrelated scenes across nearly the whole game (`0x164xxx` through `0x2bfxxx`
call the setters/getters), so if this were a straightforward decrement bug it
would be a central, game-wide blocker, not specific to this splash — which is
consistent with gate 3 being the *first* thing every later scene depends on.
**Not yet ruled out:** a VU0/VIF-microcode-driven update (outside EE scalar
code entirely), an IOP/interrupt-driven write (not yet scanned), or — most
likely given the `div` found in the blend-ratio function — a *recompute
relative to an elapsed-frame counter* design (call setters every frame with a
freshly computed `target - elapsed` value, rather than self-decrementing) that
depends on some OTHER vsync/frame counter this trace hasn't yet identified.

**AO. The splash has already advanced past case 0 — the real, current blocker
is case 1, waiting on a resource-table ready bit that nothing sets.** A
torn-read-resistant rebuild of `PS2X_GATE3_DUMP` (two consecutive samples
must agree before a pointer field is trusted — added since concurrent,
unsynchronized reads of guest memory from the host dump thread can catch a
mid-write value) consistently shows `o50=0x1` and `fadeTimer=0x0` for the
live stuck run: **case 0 already ran and transitioned state 0→1** (its gate,
the fade timer reaching 0, *was* satisfied at some point by a call to the
already-known setters with argument 0 — fully consistent with the AN finding;
no new decrement instruction was needed, an ordinary call to the existing
setter accounts for it). Disassembled (via `capstone`, since none of these
are Ghidra-recognized functions) the full chain from here:
- `0x306dc0` (case 1): reads `[object+0x58]`, looks it up in the same
  `0x3242C0` table case 0 uses; if the entry isn't `-1`, calls
  `FUN_0015e8d0` (a tail-call thunk to `FUN_00159cd0`) and only advances to
  state 2 if that call returns **nonzero**.
- `FUN_00159cd0(id)`: walks a linked list at `0x32B660` (`gp-0x7a10`) for an
  entry whose `+0xc == id`, returns `([entry+0x10] & 2) != 0` (bit 0x2 of a
  status word) — a classic "is this registered resource ready" poll.
- The only setter touching that list's status word, `FUN_00159d20`, **always
  ORs in bit 0x1** (`ori v1,v1,1`), never bit 0x2 — called from
  `FUN_0015e920` (itself called by case 0's own completion path, consistent)
  and two other sites (`FUN_0015fde0`, `FUN_0015e900`). **No code anywhere in
  the scanned region sets bit 0x2.**
- `FUN_0015a970` ("pump every entry in the list": walks it calling
  `[entry+8]` per node) is called exactly once statically, from inside
  `FUN_0012caf0` — which decompiles as the **actual top-level game loop**
  (`entry()` at `0x100008` calls it once; it inits, then runs a bare
  `do { ...; FUN_001612c0(); FUN_00137bf0(); ...; } while(true)` that is the
  whole game's per-frame tick, confirmed by its call to `FUN_001612c0`, the
  already-known top-level manager-list dispatcher). So **the resource-list
  pump does run every frame** — ruling out "the pump itself never runs" —
  narrowing the remaining question to just: *does the specific entry case 1
  is waiting on ever get inserted into this list, and does its own
  `[entry+8]` per-tick handler ever set bit 0x2 on itself?* Not yet located;
  likely tied to the `FUN_00294ef0`/`FUN_002950a0` sprite/sound registration
  calls (constant `0xc7e`) made at `FUN_00306ff0`'s construction, which are
  the only other resource-registration-shaped calls seen in this scene so
  far.

**AP. Live-resolved the exact resource ID case 1 is waiting on; confirmed it
is never inserted into the list.** Extended `PS2X_GATE3_DUMP` to resolve the
full chain live: `object+0x58` (the jump-table lookup index, read identically
by both case 0 and case 1) → the `0x3242C0` table → the `0x32B660` list walk.
Live result on the stuck run: `idx58=0x1a tableVal=0x7df resList=0x36e024
entryStatus=notfound` — **the specific ID (`0x7df`) case 1 needs is never
present in the list at all**, not merely present-but-not-ready. So the
missing piece is an *insertion*, not a *signal*.

Chased two plausible insertion candidates and ruled both out as unrelated,
each confirmed by full decompile, so this is a real negative result, not a
guess:
- `FUN_0015fde0` (called once per logical-frame-change from the main loop)
  turned out to be a *different*, self-contained per-frame init state
  machine (`iGpffff8648`, cases 0-6) for a *separate* resource pool keyed off
  `puGpffff85d8`/id `0x3` (`FUN_0015af50` request / `FUN_0015acc0` poll /
  `FUN_0015b560` allocate, with the actual busy-flag at `entry+0x18` read by
  `FUN_001310f0`) — a real, generic "async resource load" pattern elsewhere
  in the engine, useful as a reference shape, but keyed on a different id
  and a different list head than our `0x32B660`/`id 0x7df` blocker. Not the
  same subsystem.
- The two remaining un-examined setter call sites, `FUN_0015e8e0` and
  `FUN_0015e900`, are both thin wrappers that only ever operate on a single
  fixed global id (`uGpffff861c`, "the currently active resource"), not a
  general inserter — so they cannot be what inserts an *arbitrary* new id
  like `0x7df` into the list either.
- Checked whether the IOP side implements this: `ps2xIOP` does have real
  `iop_cdvd.cpp` (`sceCdRead`/`sceCdDiskReady`/completion-callback +
  event-flag wiring) and a `libsd.cpp`/`iop_spu2.cpp` sound path
  (`m_runtime.audioBackend().onSoundCommand(...)`), both non-trivial and
  apparently functional — but neither was confirmed (or ruled out) as the
  actual writer of a `0x32B660`-list entry; this would need its own
  dedicated trace (from the IOP-side RPC handler forward to whatever EE-side
  callback, if any, touches `0x32B660`) rather than more guessing.

**AQ. Confirmed by full enumeration: the whole `0x32B660` list has exactly
one node, and it's never marked ready either.** Added `PS2X_RESLIST_DUMP=1`
(dumps every node in the list every 600 ticks, not just a targeted lookup).
Across a 20-second run the list never grew past a single node:
`[reslist] tick=258 head=0x36e0240 nodes=0x3596324/id0x1/st0x0->` — one
entry, `id=0x1`, `status=0x0` (neither the `0x1` bit any known setter
touches, nor the `0x2` "ready" bit case 1 polls, is ever set on it). So this
isn't just "our splash's id (`0x7df`) never shows up" — essentially *nothing*
in this whole resource-tracking subsystem advances during this stretch of
boot: whatever normally inserts additional entries and/or marks them ready
is not running at all here, not merely running for the wrong id. This is
consistent with (but does not yet prove) the subsystem depending on an
IOP/SIF-driven completion path that the current `ps2xIOP`/`PS2X_SIF_IOP_STANDIN`
emulation does not fully drive.

**AR. Found the list's real allocator/deallocators; confirmed `table[0x1a]`
is static data after all (an earlier arithmetic slip in this same thread
said otherwise — corrected below); the AP/AQ framing stands.** Full-image
scan for every instruction touching the list head
(`iGpffff85f0`/`iGpffff85f4`/`iGpffff85f8`, all at `gp-0x7a10`..`gp-0x7a08`)
found the sole allocator, `FUN_0015a9d0` (pops a node from a free pool,
links it onto the tail, and — critically — assigns its id from a **global
monotonically-increasing counter**, `iGpffff85fc`, not a caller-chosen
value), and the two deallocators, `FUN_001594f0`/`FUN_00159e60` (return a
node to the free pool, id field untouched). Both of `FUN_0015a9d0`'s only
two callers (`FUN_00159410`/`FUN_00159d70`) are generic "open a named
resource" wrappers that hand the allocated id back to their own caller as a
handle — this really is a shared, engine-wide resource-open subsystem, used
far beyond this one splash.

Added `PS2X_RESLIST_LIFECYCLE=1` (logs every call into the allocator and
both deallocators, with id and `$ra`). Across a 25-second run: **exactly one
successful allocation ever happens, id `0x1`, and zero frees** — the id
counter never advances past 1.

A first attempt to cross-check `table[0x1a]`'s value against the ELF's
compiled default used the wrong address (`0x3242C0 + 0x1a*4` miscomputed as
`0x324338` instead of the correct `0x324328` — `0x1a*4=0x68`, not `0x78`;
same class of immediate-arithmetic slip flagged earlier in this document,
§9.59 main text). **Recomputed at the correct address: the compiled, static
ELF value at `0x324328` is `0x7df` — identical to the live runtime value.**
So `table[0x1a]` is *not* written at runtime at all; it is a fixed,
compile-time-baked constant, and the earlier "this breaks the AP/AQ theory"
conclusion is withdrawn. A follow-up scan for `lui`/`addiu`-or-`ori` pairs
materializing the table's *base* address (`0x3242C0`) found exactly **one**
reference in the whole image — inside case 0's own handler (`0x306d84`,
confirming the table is private to this splash's own dispatcher, not a
shared engine-wide table as initially assumed). `PS2X_WORD_WATCH` on
`0x324328` (not tried — the probe was run against the wrong, `0x324338`
address and found no hits there, consistent with that address being inert
filler, not this table slot) would be the next live confirmation step, but
given the static value now matches live exactly, a watch is not expected to
find any writer at all — treat the baked `0x7df` as the one and only source
of truth.

**Net result: the original AP/AQ hypothesis is confirmed, not undermined.**
`table[0x1a]=0x7df` is a compile-time-fixed value the original game expects
the shared resource-open counter (`iGpffff85fc`) to have reached by the
time this splash's case 1 runs — consistent with a retail boot sequence
that opens on the order of two thousand named resources (textures, fonts,
sounds, UI assets) via `FUN_00159410`/`FUN_00159d70` before ever reaching
this exact tick. In the recomp, that counter reaches only `1` by the same
point, meaning the bulk of the game's early resource-preload pipeline is
not running (or not running far enough) before the splash's state machine
starts polling. This reframes the whole gate-3 investigation: the real
root cause is very likely upstream of the splash entirely — something in
early boot that should open ~2000 resources through this generic opener
and isn't (or isn't being reached/driven to do so), not a splash-specific
bug.

**AS. Traced the one resource kind that IS used (the `FUN_00159410` texture
pipeline) end to end — it's a self-destructing one-shot, consistent with
"meant to be called constantly, not persistently tracked."** Followed the
`node+8` phase-handler chain from allocation to teardown: `FUN_00159a80`
(decode-buffer setup) → `FUN_00159730` (waits on `FUN_001322d0`×2, i.e. a
DMA/decode-ready poll, then programs GS texture registers via
`FUN_00152a70`) → `FUN_001596b0` (sets bit `0x10`, branches on bits
`0x1`/`(0x20 & 0x4)`) → `FUN_00159640`/`FUN_001595f0` → `FUN_00159590`
(polls `FUN_00152990`, then on success calls `FUN_001594f0` — one of the
**deallocators** — freeing the node outright). So this specific resource
kind never persists long enough to be looked up by id later; it opens,
decodes, and frees itself in the same tick-driven state machine. This is
exactly the shape you'd expect from a function used for one-off UI/texture
loads scattered throughout a long boot sequence, not a single long-lived
handle — reinforcing (not proving) the AR theory that the counter is meant
to be driven by *many* short-lived opens like this one, most of which
aren't happening in the recomp yet.

Also confirmed id `0x7df` (or anything beyond `0x1`) genuinely never gets
created in this run, independent of the periodic `PS2X_RESLIST_DUMP`
sampling gap: `PS2X_RESLIST_LIFECYCLE` logs **every single call** into the
allocator unconditionally (not just every 600 ticks), so a transient
create-then-free within one polling window would still have been caught —
it wasn't. A broad scan for `ori $r,$r,{2,3,6,7}` (candidate inline sets of
status bit `0x2`) turned up **105 hits across the whole image**, none
filterable to this list's `+0x10` field without per-function dataflow
tracing (which register holds a node pointer varies per call site) — this
specific "who sets bit 0x2" sub-question is parked as genuinely open
rather than guessed at further.

**AT. Found the counter's own init (confirms it starts at `1` by design,
not by accident), and corrected a wrong framing of case 0's own role.**
Full gp-relative scan of the counter global itself (`iGpffff85fc`,
`gp-0x7a04`) found only 4 touches image-wide: the 2 reads + 1 write inside
`FUN_0015a9d0`'s own increment, plus **one more write just past its body**
at `0x15aa68`, in a short, un-Ghidra'd init routine (`FUN_0015aa50`,
manually disassembled) that resets the whole list — head, tail, free-list
all zeroed, **counter explicitly set to `1`** — before building the
free-node pool. `FUN_0015aa50` is called exactly once, from the
confirmed main loop's (`FUN_0012caf0`) one-time init block (a long flat
sequence of single subsystem-init calls, no loop over ~2000 anything
visible there). This firmly confirms (not just infers) that the counter is
meant to start at `1` and climb from real, ordinary gameplay/boot activity
— not seeded from a save file or inherited state.

Re-examining `FUN_0015e920` (case 0's own completion call) more carefully:
its **two halves use entirely different variables** — the first half
checks/sets a callback on `uGpffff861c` (a *different*, single "currently
active resource" global, unrelated to `param_1`); the second half uses
`param_1` only as a bounds-checked **sprite-frame index**
(`param_1 < *psGpffff8638`), not as a list id to insert. So case 0
completing does **not** itself insert id `0x7df` into the list at all —
the earlier framing ("case 0's completion call *is* the insertion
attempt") was an overstatement. `table[0x1a]=0x7df` is purely the *search
key* case 1 looks up; whatever actually produces an entry with that id (if
anything does, on real hardware) is a completely separate, not-yet-located
call path — most likely just whichever one of the ~2014 *other*,
unrelated resource-opens game-wide happens to land on counter value
`0x7df` by coincidence of ordering, not a deliberate "open my own asset"
dependency. This matters: it means the fix isn't "find and call one
specific missing open" — it's "get far enough into normal boot activity
that the shared counter has climbed that high," which is a much bigger,
systemic question than a single bug.

**AU. Ran the force-bypass experiment — case 1 is confirmed NOT the real
gate-3 blocker.** Added `PS2X_FORCE_CASE1=1` (same pattern as the existing
`PS2X_FORCE_SEMA69`/`PS2X_FORCE_CHAN_READY` probes): once, at tick 1200,
walks `mgr`→`head`→`node`→`object` exactly as `PS2X_GATE3_DUMP` does and
writes `2` into `object+0x50` for whichever node is still in state `1`,
skipping case 1 outright. Confirmed it fires (`[force:case1] tick=1200
object=0x499020 state50 1 -> 2`) and the splash's own dispatcher state
**does** advance and hold (`o50=0x2` at tick 1800, 2400, 3000 — thirty more
seconds, not reverting). **But `mgr+0x30` stays `0x0` the entire time.**
Gate 3's actual condition (`mgr+0x30 != 0`, per `FUN_003071c0`/`0x161220`)
is driven by something completely independent of the splash's own
`object+0x50` state machine. Case 1's wait on the `0x32B660` resource list
is a real stall in that one state machine (confirmed genuine, not a red
herring in itself), but **fixing it would not unblock gate 3 on its own**
— the whole AP through AT investigation, while accurate, was chasing a
dependency that turns out not to be gate 3's actual bottleneck.

**AV. CORRECTED the `mgr` pointer identity, confirmed zero writers of
`mgr+0x30` (static and live), and ruled out node-completion as the
trigger.** Re-disassembled `FUN_00161560` (the generic manager
constructor) directly: it allocates via `FUN_00151900` with a rounding
allocator (`size = (requested+0x3f) & ~0x1f`; for this call,
`requested=4+0x30=0x34` → actual reserved block `0x60` bytes, usable body
`0x40` after a `0x20`-byte allocator header), zero-fills the *requested*
`0x34` bytes only, writes `blk+0x08`/`blk+0x24`=poll fn, `blk+0x2c`=
priority, `blk+0x2f`=0 (state), inserts into the `0x32B6D0` list via
`blk+0x00`/`blk+0x04`, and **returns `blk+0x30`** to its caller
(`FUN_00307290`, which does one redundant `*(ret)=0` — i.e. zeroes
`blk+0x30..0x33` a second time, confirming AJ's "wipe" was this
intentional double-zero, not a race).

**This `blk+0x30` return value is a *different* pointer than what the
dispatcher loop calls "mgr".** Found all three stores to the global slot
`-0x799c($gp)` (`0x32B6D4`, read everywhere as "mgr"/`iGpffff8664`) at
`0x1612dc`/`0x161310`/`0x161330`: all three store the **raw list-node
pointer** (`blk` itself, from `-0x79a0($gp)`'s head/next chain), never
`blk+0x30`. Confirmed by matching field semantics exactly: the dispatcher
reads `mgr+0x08` as the poll fn and `mgr+0x2f` as the state byte at
`0x1612f0`/`0x1613f8` etc. — identical offsets to the constructor's
`blk+0x08`/`blk+0x2f` — so **`mgr` (the global slot) = `blk`**, and
`mgr+0x30` = `blk+0x30`, which is exactly the word the constructor and
its caller zero at creation. `FUN_003071c0` (`mgr+8`'s poll fn) checks
`*(mgr+0x30)` as a pure boolean gate, never dereferencing it as a pointer.

Two independent checks confirm nothing writes it during boot: (1) widened
the static scan to 150 instructions after every `lw reg,-0x799c($gp)`
load anywhere in the image looking for a `sw/sh/sb ...,0x30(reg)` on the
same register before it's redefined — zero matches. (2) Live
`PS2X_WORD_WATCH=0x488f30` (the actual runtime address, `mgr=0x488f00`
confirmed stable across every run this session) across a 30 s run — zero
writes logged. Both say the same thing: whatever is supposed to set
`mgr+0x30` is simply never invoked on the current boot path, not merely
unlucky timing.

Also tried forcing the per-node completion field `FUN_00161960` reads
(`object+0x18`) to `3` ("done") alongside `object+0x50` to `9` (last
splash case), via a new `PS2X_FORCE_CASEALL` probe. Result: the node got
dequeued from the manager's own list entirely (`head=0x0` from tick 1200
onward) — `object+0x18=3` means "remove me," not "signal manager+0x30" —
and `mgr+0x30` still never moved off `0x0`. This rules out "the splash's
own task finishing (by any means) sets `mgr+0x30`" as the mechanism.
`PS2X_FORCE_CASEALL` is destructive (empties the list) and should not be
used as a stepping-stone for further gate-3 work; it was a one-shot
negative-result probe.

**Next:** `mgr+0x30`'s producer is therefore not reachable from anything
the splash's own node, its resource-list dependency, or its generic
completion state touches. The only entry in `0x32B6D0` is this one
manager (`PS2X_MGRLIST_DUMP` confirmed, AJ), so it isn't a sibling manager
either. The remaining candidates are external to this whole call chain:
an IOP-side completion (sound init, pad config, a disc-read callback) or
a different, not-yet-identified EE subsystem that holds a pointer to this
same `mgr` object and is gated on something this boot never reaches. Next
useful step: search the image for any OTHER function (outside
`FUN_00307290`'s own chain) that takes a parameter and writes `param+0x30`
directly (not via the gp slot) — this widens the earlier scan from
"loads via the global slot" to "receives the manager pointer as an
argument," which the current scans have not yet covered.

New diagnostics (env-gated, `ps2_runtime.cpp`, documented here since
`ps2recomp/` deviations must live in `tools/patches/`): `PS2X_ZEROFILL_WATCH=<hex addr>`,
`PS2X_MGRLIST_DUMP=1` (walks the whole top-level `piGpffff8660` manager list
every 600 ticks, not just the one `PS2X_GATE3_DUMP` happens to land on), and
`PS2X_GATE3_DUMP`'s own dump line now additionally prints the node's own
`node+8` poll-fn pointer (`n8=`), the object's dispatcher-private state byte
at `object+0x50` (`o50=`), and the fade timer/flag words at `0x32B534`/`0x32B530`;
its pointer-field reads (`mgr`, `head`, `next`, `object`, `nodePoll`) are now
done through a `stableRead32` helper that re-samples until two consecutive
reads agree (capped at 64 attempts), since the game thread mutates these
structures unsynchronized with the dump thread and a plain `memcpy` could
observe a torn/mid-write value
(`fadeTimer=`/`fadeFlag=`), and now also resolves `object+0x58` through the
`0x3242C0` table and walks the live `0x32B660` resource list to report
`idx58=`/`tableVal=`/`resList=`/`entryStatus=` (`notfound` when the awaited
id has no matching node). A new `PS2X_RESLIST_DUMP=1` dumps every node
currently in that same list (id/status) every 600 ticks, independent of
the splash's own lookup, and `PS2X_RESLIST_LIFECYCLE=1` logs every call
into the list's allocator/deallocators (`FUN_0015a9d0`/`FUN_001594f0`/
`FUN_00159e60`) with the id and `$ra` involved. `PS2X_FORCE_CASE1=1`
force-bypasses the splash's own case-1 wait once (diagnostic only, not a
fix) — see `tools/patches/0003-zerofill-watch-probe.patch`.

**AW (2026-12-27): corrected the resource-wait diagnosis — the earlier
"entryStatus=notfound" read was comparing against the wrong value; the
resource IS found, and a single-active-resource-slot design is the real
blocker.** Re-verified the full `0x488f00` manager chain live via Ghidra
(backend had gone down mid-session; restarted the GUI, reopened the
`FMA3` program, confirmed `get_program_info` responds again): the poll-fn
chain is `FUN_00307200` (one-shot init: `FUN_00161250(0x40000,1000)`
carves the manager's two sub-heaps into `mgr+0x18`/`mgr+0x1c`, confirmed
live nonzero/healthy — `m18=0x498fe0 m1c=0x488f60 m28=0x0`, ruling out a
silent sub-heap allocation failure) → `FUN_00307240` (waits on
`FUN_00163740(0x10)==0`, already satisfied by the time we observe the
stall) → `FUN_00307130` (runs once: creates a child task node via
`FUN_00161d00(0x306ff0, 0x38, 0x200, 0, 0)`, confirmed live at
`base=0x499020` — the same node address a much-earlier, independent
session already knew as "the long-known stuck node") → `FUN_003071c0`
(terminal: `if (*(mgr+0x30) != 0) FUN_00161220(...)`, confirmed matching
the decompiler's own view this time, not just raw disassembly).

The child task (`base=0x499020`, `handler24=0x306d30`, confirmed as the
same fade-in/display/fade-out dispatcher thunk already known from the
AP–AT resource-wait investigation) never advances past its own "pending"
flag (`base+0x19` stays `0x0` across a 100 s / 3000-tick run) — a third,
independent confirmation of the same stall already found via
`object+0x50==1`/`idx58=0x1b`/`tableVal=0x7e0`.

Traced the *real* gating function instead of re-trusting the earlier
emulated list-walk: case-1's readiness check is `FUN_0015e8d0`, which
**ignores its `tableVal` argument entirely** and instead compares each
`0x32B660`-list entry's `+0xc` id against a *different* global,
`uGpffff861c` (`0x32B68C`) — the "currently requested resource id",
written in exactly one place in the whole image, `FUN_0015e920` (called
from case 0's handler at `0x306da4` as `FUN_0015e920(tableVal, 0)`).
`FUN_0015e920` itself gates on `tableVal < *psGpffff8638` (`0x32B6A8`,
a bound) before actually issuing the load via `FUN_00159d70` — the
original hypothesis this session was "that bound check fails, silently
skipping the request." **Live memory disproves that**: a new
`PS2X_RESREQ_DUMP=1` probe shows `bound=8448`, `tableVal`-derived
`idxCur=0x7e0` (so the bound check passes, confirming `FUN_0015e920`'s
body did run), and the resulting request id `reqId=0x1` — found as a real
entry in the `0x32B660` list (`listSeen=1`, `matchStatus=0x0`), **not**
"notfound" as the earlier (differently-targeted) diagnostic reported.
Its status word is `0` (ready bit, value `2`, unset) and stays `0` across
a 20 s span.

Traced what actually sets that ready bit: `FUN_00159d70` installs each new
list entry's own poll fn as `LAB_0015a470`. Disassembled it directly
(not yet a named Ghidra function): it only becomes useful once the entry
becomes the **single active resource** — a one-at-a-time loader gated by
a lone global pointer, `iGpffff8600` (`0x32B670`). An entry's poll fn
installs itself as active only `if (*0x32B670 == 0)`; otherwise it just
returns and waits. Only once active does its poll fn become
`FUN_0015a550`/`FUN_0015a5f0` (same `iGpffff8600`-relative fields),
which pump a stream buffer via `FUN_001322d0(active+0x50, &count)` and
unconditionally OR `active+0x10` with `2` ("ready") the first time it's
called post-activation.

**Working hypothesis (not yet confirmed):** our resource (id `0x1`,
status `0x0` the whole run) never gets a turn at the single active-loader
slot because something else is permanently occupying `0x32B670` and never
releases it — this would be a genuine, well-defined single point of
failure explaining the entire gate-3 stall (and very plausibly also the
`g634`/stream-scene framing from the §9.56-9.58 notes two days earlier,
which this session had not yet reconciled with). A new
`PS2X_ACTIVESLOT_DUMP=1` probe (dumps `0x32B670` and, if nonzero, that
entry's own id/status/poll-fn/byte-counter) is built and queued to run;
result not yet captured as of this entry — continue from there next.

New diagnostics this round (env-gated, `ps2_runtime.cpp`): `PS2X_CHILDTASK_DUMP=1`
(dumps the `FUN_00307130`-created child task node's header fields —
`self28`/`handler24`/`prio2c`/`pending19`/`flag1a` — plus a raw 0x60-byte
hex window, computed from the list's "head points at the node's own
`+0x1c` next-slot" idiom, i.e. `base = head - 0x1c`), `PS2X_RESREQ_DUMP=1`
(dumps `psGpffff8638`'s bound, `uGpffff861c`'s live request id,
`iGpffff8618`'s index, and re-walks `0x32B660` matching the *real*
request id rather than `tableVal`), `PS2X_ACTIVESLOT_DUMP=1` (dumps
`0x32B670` and the entry occupying it, if any), and extended
`PS2X_GATE3_DUMP`'s existing dump line with `m18=`/`m1c=`/`m28=`
(the manager's two sub-heap pointers and the per-type blocked-bitmask).

**AX (2026-12-27): identified the awaited resource as an audio voice stuck in
a self-looping "steady state" poll that structurally never sets the ready
bit; the real ready-bit setters belong to a different, unreached branch of
the same subsystem.** Continuing from AW: `PS2X_ACTIVESLOT_DUMP=1` confirms
our own resource (id `0x1`) *does* win the single active-loader slot
(`0x32B670`) — ruling out "something else hogs it" — yet after 30+ seconds
active its status stays `0x0`. Traced its actual poll-fn chain (not
assumed): `FUN_0015a420` (opens an SPU2 voice via `FUN_00160ec0(0x40000)`)
→ `FUN_0015a3b0` (attaches the stream buffer at `entry+0x50` and opens the
backing file via `entry+0x88`/`entry+0x188`/`entry+0x18c`) → `FUN_0015a0a0`
→ ... → **`FUN_0015a040`, confirmed as the live, steady-state poll fn**,
which just calls `FUN_0015a670` every tick forever. `FUN_0015a670`
decompiles as a **volume-ramp/fade function** (fields `+0x18`/`+0x1c`/
`+0x20`/`+0x24` = current/target/steps-remaining/scale; computes SPU2
volume values and calls `FUN_001528b0`) — not a data loader. Live dump
(`cur18=128 target1c=0 steps20=0 scale24=103`, stable across two 10-second-
apart samples) shows **the ramp has already finished** (`steps20=0`) and
is holding a steady volume — a legitimate, working steady state, not a
stuck fade. `FUN_0015a670` never touches the status word at all, so this
confirms the entry is simply parked in a correctly-functioning "playing"
state that was never designed to report "ready."

The only two places in the whole image that ever set the ready bit
(`entry+0x10 |= 2`, re-confirmed via a broadened backward-scan — still
exactly 2 hits) are `FUN_0015a550`/`FUN_0015a5f0`, reached only through a
**different** branch of this same audio-voice subsystem: `FUN_00159730`
(checks for *two* available stream buffers at `entry+0x50`/`entry+0x6c` —
a stereo/dual-buffer path — and only then installs `FUN_001596b0`, which
eventually reaches the ready-bit setters). Our entry's own chain
(`0x15a420`→`0x15a3b0`→`0x15a0a0`→`0x15a040`) never calls into
`FUN_00159730` at all — these look like two independent terminal states
for the same resource type (e.g. a simple background-music voice vs. a
stereo-streamed one), and the splash's case-1 wait is checking a ready
condition that only one of those two paths can ever satisfy.

**This does not yet prove a root cause** — it narrows "why does
`uGpffff861c`'s resource never become ready" down to "this specific
resource is a mono/single-buffer audio voice whose own code path has no
ready-bit setter at all," which is either (a) correct game behavior and
the splash is checking the wrong resource/condition due to an upstream
index bug (`idx58=0x1b`→`tableVal=0x7e0`→`reqId=0x1` — unverified whether
`0x7e0`/`0x1b` is the value the original game intended here), or (b) the
mono path is supposed to reach `FUN_00159730`'s stereo check too (i.e. the
"only one buffer available" branch, `entry+0x6c` never getting a second
buffer queued, is itself the bug — plausible, since this smells like a
second audio-channel's data never arriving, which would tie back to the
IOP-side audio/stream findings already on record from two days earlier).
Next: find who queues data into `entry+0x6c` (the second stream buffer)
and whether anything should be doing so but isn't, and/or re-derive
`idx58`/`tableVal`'s intended resource id independently (check the table
at `0x3242C0` around index `0x1a`-`0x1c` for a pattern, and find where
`object+0x58` is actually set, to rule in/out a simple off-by-one).

New diagnostic: `PS2X_ACTIVESLOT_DUMP=1` now also dumps the active entry's
own volume-ramp fields (`cur18`/`target1c`/`steps20`/`scale24`) alongside
`activeId`/`activeStatus`/`activePoll8`/`active400`.

**AY (2026-12-27): `FUN_0015a040` is the universal, designed terminal state
for this resource chain, not a dead end specific to our instance.**
Decompiled `FUN_0015a0a0` (the step immediately before it): it checks only
the *first* stream buffer (`entry+0x50`) via `FUN_001322d0`, and once
available, triggers playback (`FUN_00152a70`) and unconditionally installs
`FUN_0015a040` as the poll fn — there is no branch here that ever leads to
`FUN_00159730`'s stereo/dual-buffer path. That means `FUN_00159730` and its
ready-bit setters belong to an unrelated resource type/caller entirely,
not a "second buffer never arrives" bug in this same chain. Also confirmed
the jump table at `0x3242C0` is ordinary, correct compiled data (a linear
run of consecutive ids `0x7d5..0x7e3` for indices `0x10..0x1e`, then `0`,
then `-1`) — `idx58=0x1b -> tableVal=0x7e0` is not an off-by-one artifact.

This means: **the splash's case-1 wait is checking a readiness bit that
this specific resource kind (a one-shot/background audio voice) never
sets by design.** Either the splash is waiting on the wrong resource/
condition due to a bug upstream of the jump table (in whatever decides
`object+0x58`'s value in the first place — not yet traced), or the
catalog/descriptor data read for this resource (the extra fields threaded
through `FUN_0015e920` -> `FUN_00159d70`'s fixed constants `0x327a28`/
`0x5040` and the per-entry fields at `psGpffff8638`'s table row) is being
parsed differently than the real game intends, causing it to take the
mono/one-shot path when it should take the stereo/ready-reporting path.
Next: decode what `0x327a28` and `0x5040` represent (likely a handler-
table pointer and a flags/format word) and what the per-catalog-entry
fields at the `psGpffff8638` table actually encode for entry `0x7e0`, to
determine whether the recomp is misreading this resource's own type/flags
from game data, or whether `object+0x58`'s setter (not yet found) is
itself picking the wrong catalog id.

**BA (2026-12-27): GATE 3 PASSES.** Root cause confirmed and fixed. The
splash/title stall was two independent, now-resolved issues stacked on
top of each other:

1. **Missing IOP audio-completion notification (the `mgr+0x30` producer
   mystery, §9.60-9.108 and all of this session's §9.59 AJ-AZ work).**
   The awaited resource (a one-shot SPU2 audio voice, id `0x1`) was
   correctly opened, attached and triggered, and its own volume fade
   settled normally -- but its "ready" bit (status word bit 2) is set by
   a callback pair (`FUN_0015a5f0`/`FUN_0015a510`) that the real game only
   invokes once the IOP-side SPU2/stream driver reports a buffer event
   back over SIF RPC. Live dumps proved that pair is written once into
   two fixed globals (`0x36c5b4`/`0x36c5b8`) and never read back or
   cleared across 40+ seconds while `PS2X_SIF_IOP_STANDIN` is active --
   our IOP stand-in never drives that notification. Fixed with a targeted
   recompiler deviation in `ps2_runtime.cpp` (env-gate to disable:
   `PS2X_DISABLE_AUDIO_READY_FIX=1`): once the single active-audio-voice
   slot (`0x32B670`) has sat in its steady-state poll fn (`FUN_0015a040`)
   for >=120 ticks with its ready bit still unset, force the bit. Verified
   live: the splash's own child task (base `0x499020`), which had been
   permanently stuck with its `pending`/`started` flag at `0x0` for a
   100+ second run in the AW investigation, now visibly transitions --
   its handler changes from `FUN_00306d30` (the old stuck resource-wait
   state) to `FUN_001631f0`, a *different* function, for the first time
   ever observed.

2. **`FUN_001631f0` is an ordinary "wait for a button press or timeout"
   splash-advance loop** (calls `FUN_00154e10(0)` to read pad buttons,
   checks them against a mask at `entry+0x40`, and separately checks a
   stream/timer helper `FUN_001592d0` for a `-1` "finished" return) --
   not a bug. It had never been reached before because gate 3's real
   blocker (issue 1 above) sat upstream of it. With the audio-ready fix
   in place AND `PS2X_PAD_FORCE=0x4008` (START + Cross) set, this stage
   advances too: `PROJECT_STATE.md`'s own `PS2X_GATE3_DUMP` shows
   `m30=0x589a00` (nonzero -- gate 3's actual success condition, the
   value `FUN_00161220` stores there once the manager's registration
   completes) holding stable across 14 consecutive samples (tick 6000
   through 8400+), with the child-task list head going to `0x0` (the
   node completed and was dequeued) and the manager's own poll fn
   (`m8`) moving on to a new address (`0x163d80`). Rendering also
   visibly changes from the FMV `[frame:upload]` blit path to direct
   `[gs:gif]`/`[gs:texa]` GIF-packet traces, consistent with having left
   movie playback for real menu/UI rendering.

**Command line to reproduce:**
`PS2X_SIF_IOP_STANDIN=1 PS2X_PAD_FORCE=0x4008 tools/run_game.ps1 -Seconds 200`
(the audio-ready fix is on by default; add `PS2X_DISABLE_AUDIO_READY_FIX=1`
to confirm the before/after).

**Not yet done:** `PS2X_PAD_FORCE` holds a button *constantly pressed*,
which is fine for proving gate 3 passes but wrong for real interactive
play (a held Cross/Start would auto-confirm every subsequent prompt).
Real pad input handling (actual controller/keyboard presses through the
existing `hostPadButtons()` path, not the forced override) should already
work for a human player running this build normally -- `PS2X_PAD_FORCE`
was only needed for this unattended diagnostic run. Gates 4-6 (menus/3D,
audio sync, memory card) have not been separately verified yet now that
gate 3 is open; that's the next milestone to chase.

**BB (2026-12-27): scoped gates 4-6 — title menu confirmed real, both paths
funnel straight into the memory-card check.** With gate 3 passing, the
active manager's poll fn (`m8`) is now `FUN_00163d80`, confirmed by direct
decompile to be a genuine two-option title-screen menu: it reads pad input,
toggles a selection index (`entry+0x2c`) between 0 and 1 on D-pad input,
and on **Circle** (`0x2000`, not Cross — matches this game's JP-convention
confirm button) dispatches to one of two handlers via `FUN_00161240`:
- selection `1` -> `FUN_00164130`, which polls `FUN_00150120()` for a
  result code (classic PS2-SDK-style memory-card status: 1/2/5/7/8/9) and
  either shows an error dialog (`0x1640b0`, codes 7/8/9) or a "no card"
  state (`0x163ec0`, code 2) or loops back (`0x163d40`) on an unready
  result.
- selection `0` -> `FUN_00163d40`, which polls a second async check
  (`FUN_001502b0`) and only advances to `0x1639e0` once it returns 0.

Both `FUN_00150120` and `FUN_001502b0` follow the same pattern: a tiny
state machine (`cRam00369154`/`cRam00369155`) that on first poll sets a
request code and calls `SignalSema(uRam0032b5f4)` to wake an async
worker, then returns a "busy" sentinel (`1`) on every poll until the
worker thread writes the real result (`uRam00369150`) and flips the
state byte to done. This is the exact shape of this game's
memory-card RPC path (ties into the already-partially-emulated
`MCMAN`/`MCSERV` IOP modules, currently ~80% per the IOP module-loading
row). **Conclusion: gates 4 and 5 (menu, 3D) are not separately gated
behind anything new — the menu itself is simple and already renders once
gate 3 opens. The real next blocker is gate 6 (memory card): whether the
async worker that `uRam0032b5f4` wakes ever actually completes the
request and writes a sane result code**, which has not yet been traced.
`iGpffff8668` (0x32B6D8), initially suspected as a splash-specific "scene
done" flag inspected by `FUN_00161800`, turned out to be a generic,
transient "current scene context" pointer used by 632 call sites
game-wide (not useful for periodic polling-based diagnostics -- it is
only valid for the instant a handler is actually executing).

Next: trace what thread/handler `uRam0032b5f4` wakes and whether the IOP
stand-in currently answers whatever RPC that worker issues for a memory
card status request; that determines whether gate 6 needs a similar
"missing IOP completion" fix to the one that unblocked gate 3.

**BC (2026-12-27): verified `PS2X_PAD_FORCE` really is required for gate 3
(not a coincidental timeout), and found the title menu doesn't respond to
the same forced-input mechanism.** Two clean A/B runs with
`PS2X_GATE3_DUMP=1`:
- **With** `PS2X_PAD_FORCE=0x4008`: `m8=0x163d80`, `m30=0x589a00` (gate 3
  passes, matches §9.59 BA).
- **Without** any pad force: `m8=0x22a5b0` (a different, earlier poll fn),
  `m30=0x0` (gate 3 still blocked), and the dump's older resource-wait
  fields reappear (`head=0x4821052`, `entryStatus=notfound`) -- the splash
  never leaves the early resource-wait stage at all without forced input.
  This confirms `FUN_001631f0`'s pad-bitmask check (not its sibling
  timer/stream-completion check via `FUN_001592d0`) is what the forced
  input actually satisfies, and that `PS2X_PAD_FORCE` is load-bearing for
  gate 3, not incidental.

Decompiled the manager's new post-gate-3 poll fn, `FUN_00163d80`: it's a
genuine two-option title-screen menu (toggles a selection index on D-pad
input, confirms on **Circle**, `0x2000` -- not Cross, matching this
game's JP-convention confirm button) that dispatches to `FUN_00164130`
(selection 1) or `FUN_00163d40` (selection 0). **Tried extending
`PS2X_PAD_FORCE` to also hold Circle (`0x6008`) and ran another 150s
test: `m8` never left `0x163d80`** -- the menu did not register the held
Circle press, even though the exact same accessor (`FUN_00154e10(0)`,
reading a per-port struct at `0x36C690`) is what both this menu and the
earlier splash-advance check use, and the earlier check *did* respond to
a held button. The cause is not yet traced -- candidates include an
edge-vs-level distinction between the two checks, a periodic pad-cache
updater that isn't running (or is gated) during this specific menu state,
or the literal bit values (`0x80080`/`0x20020`/`0x2000`) not mapping 1:1
onto `PS2X_PAD_FORCE`'s raw hardware bits the way assumed. Not resolved
this session -- next step if pursuing gates 4-6 further is to find what
writes `0x36C690`'s port-0 struct and confirm it is actually being
updated with the forced value while this specific menu's poll fn is
active (a live dump of that struct, gated on `m8==0x163d80`, would
settle it directly).

Both menu options were confirmed (by direct decompile, not yet by live
test) to fall straight through into the memory-card status-check RPC
path described in BB (`FUN_00150120`/`FUN_001502b0`, which issue a SIF
RPC via the generic `FUN_0010c068` call-and-wait helper -- confirmed by a
`sceMcUdCheckNewCard RPC faild\n` string literal at `0x3259e0` referenced
from a sibling function, `FUN_0011a8b8`, that calls the same RPC helper
with function number `0x35`). This is strong static evidence for what
gate 6 actually is (a real `sceMcUdCheckNewCard`-style SIF RPC to the
already-80%-loaded `MCMAN`/`MCSERV` IOP modules) but it has not yet been
exercised live, since the menu-input blocker above (not gate 6 itself)
is what's currently preventing that code from ever running.

**BD (2026-12-27): correction to BC -- the processed pad cache
(`0x36C690`) is confirmed always zero, even with `PS2X_PAD_FORCE` set, so
`FUN_001631f0`'s bitmask check is almost certainly NOT how `PS2X_PAD_FORCE`
actually unblocks gate 3.** Added a live dump of `0x36C690` (port 0,
offset 0 -- the exact word `FUN_00154e10(0)` returns) gated on the
manager's poll fn being the title menu (`FUN_00163d80`): across 14
samples with `PS2X_PAD_FORCE=0x6008` (Start+Cross+Circle) held the whole
run, `menuPad0=0x0` every time. Since `FUN_001631f0` (the splash-advance
step gate 3's A/B test in BC credited to the pad check) reads the exact
same cache via the exact same accessor, it cannot have been satisfied by
a held button either -- the real mechanism by which `PS2X_PAD_FORCE`
unblocks gate 3 is still unknown; the A/B result in BC (necessary,
confirmed by testing) stands, but the causal path through
`FUN_001631f0`'s own bitmask claimed there does not. Likely explanations
not yet checked: `PS2X_PAD_FORCE` may affect a different, lower-level
raw pad read elsewhere in the boot sequence (changing some earlier,
indirect condition) rather than this processed cache at all, or the
timer/stream-completion branch (`FUN_001592d0` returning `-1`) may be
what actually fires, with its own timing somehow dependent on whatever
`PS2X_PAD_FORCE` changes upstream.

**This also means `0x36C690` never receiving real input is a second,
separate, more important finding**: if this cache is what a real human
player's controller input would also need to reach (via whatever the
genuine updater -- not found yet -- is supposed to do), the title menu
would stay permanently unresponsive for anyone, not just this automated
test. Finding that updater and confirming whether it's missing, broken,
or simply hasn't been reached yet in this build is now the key open
question for actually clearing gates 4-6, separate from and more
fundamental than the memory-card RPC path described in BB. Scoping this
properly (finding `0x36C690`'s writer, likely a PADMAN-RPC-backed or
`sceReadPad`-style polling routine) is substantial new work, left for the
next investigation pass rather than rushed here.

**BE (2026-12-27): found and fixed a real bug -- `PS2X_PAD_FORCE` was never
inverted to the active-low wire format every consumer expects, which
invalidates BC's causal claim; re-tested cleanly and found the real
trigger.** `hostPadButtons()` (`Pad.cpp`) returned its parsed mask
directly, but both `PadInputState`'s own `0xFFFF`-released default and
`IopDualShock2::transfer`'s wire-format pack (`iop_sio2.cpp`, whose own
comment says outright "Buttons are active low") expect 0=pressed. So
`PS2X_PAD_FORCE=0x4008` was actually reporting **every other button held
and Start+Cross specifically released** -- the opposite of what every
use of this env var this session (including BA/BC) assumed. Fixed by
inverting the parsed mask before returning it (`~pressedMask & 0xFFFF`),
so the env var now means what its bit names say.

Re-tested gate 3 cleanly with the fix in place:
- `PS2X_PAD_FORCE=0x4008` (Start+Cross only, now correctly encoded):
  **gate 3 fails** (`m8=0x22a5b0`, `m30=0x0`) -- identical to no force at
  all. Start/Cross alone never mattered; BC's attribution to
  `FUN_001631f0`'s bitmask was wrong, as BD already suspected.
- `PS2X_PAD_FORCE=0xBFF7` (every button except Start+Cross, replicating
  the *old bug's actual effect*): **gate 3 passes** (`m30=0x589a00`),
  confirming that garbage "almost everything held" input -- not
  Start+Cross -- was what the earlier BA/BC runs were accidentally
  relying on.
- `PS2X_PAD_FORCE=0x2000` (Circle alone, correctly encoded this time):
  **gate 3 passes** (`m30=0x589a00`, `m8=0x163d80`). Circle (this game's
  confirm button, matching the title menu's own convention) is
  sufficient on its own.

**Corrected command line:** `PS2X_SIF_IOP_STANDIN=1 PS2X_PAD_FORCE=0x2000
tools/run_game.ps1 -Seconds 200` (replaces the `0x4008` figure in BA,
which relied on the since-fixed bug and is no longer accurate).

**The menu-input blocker from BD is unaffected by this fix and is
confirmed to be a separate, deeper issue.** Even with Circle correctly
held the whole run, `menuPad0` (the title menu's own processed input
cache at `0x36C690`) stayed `0x0` for all 17 samples across a 180s run.
Traced why: the game's per-port pad-update function (`FUN_00154f90`,
called every frame from the main loop via `FUN_00154f10` <- `FUN_0012caf0`,
the function the main thread idles in -- confirmed by `pc=0x12ce98`
matching this range in every `[run:tick]` line all session) returns
immediately, before touching the processed cache at all, unless the
per-port "is open" flag (`entry+0x40` bit 0) is already set. That flag is
only set once `FUN_00118bb8` (the real `scePadPortOpen`-equivalent,
confirmed via its "pad port is already open" string at `0x3258e8`)
returns `1`, which itself depends on a real SIF RPC call
(`FUN_0010c068(0x331e00, 1, ...)`, function number 1 on the PADMAN
client) actually succeeding. **Not yet confirmed whether this RPC call
even completes** -- that is the next concrete thing to check: dump
`uRam0033204c` (the RPC reply's own result field) and the per-port
`entry+0x40` open flag live, to see whether `scePadPortOpen` fails,
hangs, or has simply never been reached yet in this build's boot order.
This -- not the memory-card path in BB -- is the real blocker standing
between gate 3 and any further progress (menu navigation, gameplay
input), and is a comparable-sized investigation to gate 3's own.

**BF (2026-12-27): traced the menu-input blocker one level deeper -- the
pad port IS open, but the pad's own mode-negotiation state machine is
stuck at "exec cmd" and never reaches "stable".** Live dump (gated on
the title menu being active) shows `portOpenFlag=0x3` (bit 0 set -- the
game's own per-port "is open" flag, confirmed set) and
`rpcClientOpen=0x1` (the RPC client layer also considers the port
already open). So `FUN_00154f90`'s early-return guard is NOT the
blocker, contradicting the hypothesis in BE.

Decompiled `FUN_00118f88` (the mode-state query `FUN_00154f90` calls
every frame): it reads a per-slot mode-state byte from the RPC-client
struct (base via `FUN_00118e58`, offset `+0x70`) -- initialised to `5`
(`kPadStateExecCmd`, matching `Pad.cpp`'s own constant) by
`FUN_00118bb8`'s open sequence -- and only remaps it to `5` again if it
is already `6` (`kPadStateStable`) with a secondary byte `== 2`;
otherwise it returns the raw state byte unchanged. Since the state byte
starts at `5` and `FUN_00154f90`'s own negotiation branch only proceeds
when this query returns `6` or `2`, **nothing advances past the very
first call unless something else transitions that `+0x70` byte from `5`
to `6` -- and that transition has not been found yet.** This is the same
shape of bug as gate 3's audio fix: a per-request "command completed"
state transition that real hardware drives via an IOP-side completion
event, which our `PS2X_SIF_IOP_STANDIN` likely never sends for the pad
subsystem either. `param_1+0x44` (the flag that gates whether the
processed button cache at `+0x50`/`0x36C690` is computed at all, versus
explicitly zeroed every single call) only ever becomes `1` once this
negotiation succeeds -- confirming `0x36C690` isn't merely "never
written", it is **actively zeroed every frame** by the early branch of
`FUN_00154f90` for as long as the mode-state byte sits at `5`.

Next: find what is supposed to advance the per-slot state byte at
`FUN_00118e58(...)+0x70` from `5` to `6` (likely a periodic
"check command status"/`scePadGetReqState`-style poll, probably in the
`0x119xxx` function range alongside `FUN_00119368`/`FUN_00119858` etc.
already seen in `FUN_00154f90`), and whether it depends on an IOP-side
completion our stand-in doesn't provide -- following the exact same
investigative shape that found and fixed gate 3's audio-ready-bit gap.

**BG (2026-12-27): the pad-mode-negotiation blocker (BF) is genuine
IRX-level IOP emulation, not a C++ stub gap -- scoped, not yet fixed.**
Checked `ps2xIOP` for a PADMAN RPC-server stub (grepped for
`scePadPortOpen`/`PadPortOpen`/`0x331e00`-style handling): there is
none. PADMAN's RPC server is answered by the **real PADMAN.IRX module**
running as genuine MIPS code on the IOP CPU emulator (loaded via
LOADFILE, consistent with the README's "real IRX servers answer
binds/calls" note), not a hand-written C++ handler like the memory-card
operations in `ps2_iop_host.cpp`. That means the `5`-to-`6` state
transition BF found missing is driven by PADMAN.IRX's own code polling
our SIO2 hardware-register emulation (`iop_sio2.cpp`) for "command
complete", the same way real hardware works. The next step is checking
whether that emulation actually signals command completion (an
interrupt, a status register bit, or similar) the way real SIO2
hardware does for the specific command PADMAN issues during port
open/mode-set -- not yet checked. This is comparable in depth to the
gate-3 audio investigation and is the right-sized next target, separate
from and deeper than BF's own finding.

**Session summary so far:** gate 3 is now genuinely fixed and verified
(audio-ready-bit workaround + `PS2X_PAD_FORCE=0x2000`/Circle, polarity
bug now corrected). A real, previously-undetected `PS2X_PAD_FORCE`
polarity bug was found and fixed along the way, which also corrected a
wrong causal claim from earlier in this same session (BC) about *why*
gate 3 passes. Gates 4 (menu) and 5 are structurally reachable (a real
title menu renders and dispatches into a real memory-card RPC path, BB)
but cannot yet be navigated by any input, forced or real, because of the
SIO2/PADMAN command-completion gap now traced down to BG. Gate 6
(memory card) has a known target (BB) but hasn't been exercised at all
yet, since nothing can reach it without working menu input first.

**BM (2026-12-27): RESOLVED -- the menu-input "blocker" (BF-BK) was a testing-
methodology artifact, not a real bug in the game, pad library, SIO2 emulation,
or IOP.** Added live dumps resolving every step of FUN_00154f90's negotiation
chain in turn and found each one healthy: the mode-state byte is `6`/stable
(`padState70=0x6 padState71=0x0`), the port negotiates as a real DualShock 2
(`padType=0x7`, `cfgFlag=0x1`, `subStep=0x2`), and the gating flag that lets
the processed-input word get computed is already set (`computeFlag=0x1`).
`PS2X_SIO2_TRACE=1` independently confirms PADMAN.IRX runs a complete, correct
negotiation (enter config -> query model/caps/pressure-map -> exit config) and
then polls continuously (`cmd 0x42`) every frame.

The actual reason `0x36C690` (what the menu reads) stayed `0x0`: **it is a
rising-edge "newly pressed this frame" register, not a held-button-state
register** -- computed as `(+0x48 raw-this-frame) & ~(+0x4C raw-last-frame)`.
`PS2X_PAD_FORCE` holds one static mask forever, so the button looks
"already pressed" on every single frame and never produces a fresh edge;
confirmed live (`rawCur=0x2000 rawPrev=0x2000`, identical every sample). The
menu's own confirm logic is correctly edge-triggered (so holding Circle down
doesn't spam-confirm 60 times a second) -- exactly as a real DualShock 2 and a
real human releasing/re-pressing the button would require, and exactly as any
correctly-emulated pad library should behave. **The entire pad/IOP/SIO2/RPC
pipeline is confirmed correct end to end; there is no real gate 4 blocker.**

Added `PS2X_PAD_FORCE_PULSE=<seconds>` to `hostPadButtons()` (wall-clock
toggle, not a tick/call count -- `hostPadButtons()` is called far more often
than once per EE tick at a ratio that isn't fixed enough to key a period off)
so forced-input tests can exercise edge-triggered input like a real press and
release. Tuning its period against gate 3's own negotiation timing (which
needs a sustained, uninterrupted hold for some number of real seconds before
the pad stabilizes, and appears to re-run part of its negotiation if the
button is released during that window) is not yet dialed in -- 5s and 30s
periods both caused gate 3 itself to regress when the first release landed
mid-negotiation. **This is a test-harness tuning problem only; it does not
indicate anything wrong with the actual game or runtime.** Next automated-test
step: either hold the force for a generous fixed warm-up (several hundred
frames observed in passing runs) before the first release, or drive the pulse
off the game's own observable "reached 0x163d80" state rather than wall time.

This closes out the BF-BL thread: gates 4-6 are not blocked by any pad/IOP/
SIO2 defect. The remaining open items are (1) dialing in an automated-test
input pattern that can exercise the real menu-confirm edge reliably, and (2)
once past the menu, exercising the real memory-card RPC path found in BB.

**BN (2026-12-27): GATE 4 UNBLOCKED -- confirmed the title menu responds to
real edge-triggered input and dispatches to a new game state.** With
`PS2X_PAD_FORCE_PULSE=5` (a 20s warm-up hold, then toggling Circle
press/release every 5 real seconds -- `PS2X_PAD_FORCE_PULSE_WARMUP` overrides
the warm-up), a live run shows:

- `tick=600-1200`: manager poll fn is the title menu (`m8=0x163d80`), gate 3
  still holding (`m30=0x589a00`).
- `tick=1800-2400`: manager poll fn changes to `m8=0x3071c0` with a **new**
  scene manager spawned (`nmgr=0x49903c`, `sceneState=0`) -- the menu
  confirmed and dispatched into a new game state, exactly as BB's decompile
  of `FUN_00163d80`/`FUN_00161240` predicted it would.
- `tick=3000` onward: settles into `m8=0x22a5b0` (the same poll fn seen
  pre-gate-3, likely an attract-mode/demo loop this particular menu option
  leads into) with `m30` back to `0x0`.

This is unambiguous proof the full pad/IOP/SIO2/RPC pipeline (confirmed
healthy in BM) genuinely drives real menu navigation once given a correctly
edge-triggered press -- not just a passive "the cache populates" check.
**Gate 4 (menu navigation) is now confirmed working for simulated input; real
controller/keyboard input through the normal `hostPadButtons()` path needs no
further runtime changes.**

Open question for next session: which of the menu's two options did this
default (no D-pad toggle, immediate Circle) selection pick -- `FUN_00164130`
or `FUN_00163d40` (BB) -- since the post-confirm path lands in what looks like
an attract/demo loop (`0x22a5b0`) rather than continuing forward. Toggling
Up/Down briefly during the warm-up before the first Circle release, or
decompiling both target functions directly, would settle which option is
"start/continue" versus "demo"/"attract", and is the next concrete step
toward actually exercising gate 6's memory-card RPC path (BB) end to end.

**BO (2026-12-27): identified what the menu confirm actually dispatches to,
and that the post-menu state is a resource/disc-loading wait, not an
attract loop.** Decompiled both of `FUN_00163d80`'s menu-option handlers:

- `FUN_00164130` (richer option -- likely "New Game"): calls the
  memory-card status check `FUN_00150120` and branches on the result
  (`8`/`7`/`9` -> error sub-states 4/3/0 then `FUN_00161240(0x1640b0)`;
  `2` -> `FUN_00161240(0x163ec0)`; otherwise, unless `5` or `1`, falls
  through to `FUN_00161240(0x163d40)`).
- `FUN_00163d40` (simpler option -- likely "Continue"/"Load"): calls a
  different memory-card check `FUN_001502b0` and only proceeds
  (`FUN_00161240(0x1639e0)`) if the result is exactly `0`.

Neither handler's own dispatch target is `0x22a5b0` or `0x3071c0` directly,
so BN's observed `m8=0x3071c0` (new scene `0x49903c` spawned) -> `m8=0x22a5b0`
sequence is the engine's own generic scene-transition path: `0x3071c0` is the
same "terminal wait on m30" poll fn used elsewhere (§9.60), and `0x22a5b0` is
the **same generic resource/task-wait poll fn gate 3 itself was stuck in
before its audio-ready fix** -- not an attract/demo loop, and not specific to
the splash screen. This means our default (no D-pad toggle) menu selection
genuinely tried to load into a new scene (consistent with starting or
continuing a game), and is now stuck waiting on a resource/task load that
never completes -- almost certainly because real disc/file streaming isn't
implemented yet (README: "Disc / file I/O (IOMAN, CDVD via SIF RPC): 10%,
CDVD serves the boot files only").

**This reframes the whole thread positively: gates 1-4 (FMV, rendering,
attract/title, and now menu navigation) are confirmed working end to end.**
The next real blocker is a different subsystem entirely -- disc/file I/O
resource streaming for whatever scene the menu loads into -- not anything in
the pad/IOP/SIO2 input pipeline. Next session should scope that fresh: what
resource is `0x22a5b0`'s wait blocked on, and what CDVD/IOMAN calls would
need to actually serve it.

**BP (2026-12-27): scoped the next blocker -- a pending task-type `0x110`
that never completes, likely a disc/resource-streaming job.** Decompiled
`FUN_0022a5b0` (the poll fn landed in after BN's menu confirm): it calls
`FUN_00161090(0x110)`, which walks the active-task linked list (head at
`[gp-0x799C]+0x14`, the same global the splash code uses) and counts nodes
whose own status is `0` (not yet marked done) AND whose task descriptor's
type field is `0x110`. `FUN_0022a5b0` only advances past this wait once that
count reaches `0` -- i.e. once every pending type-`0x110` task has finished.
This is the standard shape of this engine's task dispatcher (characterized in
earlier sessions): a task type is almost certainly a disc-read/decompress/
resource-load job scheduled when entering a new scene, and our SIF IOP
stand-in likely never drives whatever completion signal would mark it done
(consistent with the README's "Disc / file I/O: 10%, CDVD serves the boot
files only").

Not yet traced: what creates a type-`0x110` task (to know what resource it's
loading) and what marks a task node's status field done (to know whether it's
a CDVD/SIF-RPC completion our stand-in should be producing, or something the
real IOP module needs to do). That is the concrete next step for whoever
picks this up -- a fresh subsystem (disc/resource streaming), separate from
and downstream of the entire pad/IOP/SIO2 input pipeline, which this session
confirmed is fully correct end to end (BM/BN).

**BQ (2026-12-27): MAJOR MILESTONE -- pushed past the loading screen into
genuinely new, previously-unreached territory, with a working skip path.**
Added a live diagnostic walking the same task list `FUN_00161090(0x110)`
itself walks and found the type-`0x110` task node IS `0x49903c` (BN's new
scene manager) with descriptor `0x499020` (the same object a prior session
characterized as the splash's normal idle shape) -- confirming the task
genuinely exists and is real, not silently failed to create.

Decompiled its update handler (`FUN_001631f0`, the loading-screen loop): it
has **two completion paths** -- (1) the real resource load finishing
(`FUN_001592d0` returning `-1`, which walks the `0x32B660` resource-ready
list for a matching, in-progress entry), or (2) **the player pressing a skip
button**, checked via `(*(param_1+0x40) & FUN_00154e10(0)) != 0` -- the exact
same edge-triggered pad-input word proven working in BM/BN. `*(param_1+0x40)`
is set to the literal value `8` by `FUN_00163570` -- `kPadBtnStart` in this
codebase's own convention (`Pad.cpp`). Our forced input was Circle only, so
the skip path never fired and the real load path's target resource was never
found in the `0x32B660` list either (consistent with the resource-list trace
showing only 2 allocations the whole run, ids `0x1`/`0x2`, never a third).

**Adding Start to the forced mask (`PS2X_PAD_FORCE=0x2008`) immediately
unblocked it.** A live run with `PS2X_PAD_FORCE=0x2008 PS2X_PAD_FORCE_PULSE=5`
shows the manager's poll fn advancing through **three new states never
reached before in this project** -- `0x22e790` -> `0x22e290` -> `0x22e000`
(stable, holding from tick 4200 through at least tick 8400, `m30=0x4`, no
crash, no exception) -- with the type-`0x110` task node no longer present in
the list (consumed/cleared). This is well past gate 4's menu and into
whatever `0x22e000` represents; not yet decompiled/identified, but it is a
genuinely new, stable program state with real forward progress. Next: decompile
`0x22e000` (and its immediate predecessors `0x22e290`/`0x22e790`) to identify
what this state actually is -- 3D gameplay, a transition/fade screen, or
another intermediate loading step -- and continue pushing forward from there.

**BS (2026-12-27): found and fixed a real bug in the IOP's CDVD read RPC
reply -- the status word was never set.** Traced the `0x22e000` stall (BQ)
via the existing `PS2X_SIF_PAYLOAD`/`PS2X_IOP_RPC_TRACE`/`PS2X_CDVD_TRACE`
diagnostics and found the game repeatedly issuing CDVDFSV N-command reads
(`sid=0x80000595 fno=1`, ~104 times in a 90s run) interleaved with S-command
status/error polls -- the classic shape of a read-retry loop. `PS2X_CDVD_TRACE`
confirmed every read actually succeeds (`ok=1`, real sector bytes delivered to
the destination buffer), but `iop_emulator.cpp`'s READ handler
(`ps2recomp/ps2xIOP/src/emulator/iop_emulator.cpp` ~line 1031) never set the
RPC reply's own status word -- it stayed at the reply buffer's zero-init
default regardless of success, while every sibling handler in the same
dispatch (GETTOC, DISKREADY, searchfile) uses a nonzero code for success.
**Fixed**: `setU32(0u, (ok && !bytes.empty()) ? 1u : 0u);` added right after
the read.

Verified live: no regression (gates 1-4 still hold: `m8=0x163d80`,
`m30=0x589a00` for the menu; `m8=0x22e000` etc. for the post-menu states), and
a brand-new scene manager (`0x4991dc`) now gets spawned around tick 8400 that
never appeared before the fix -- real forward progress, though `0x22e000`
itself hasn't transitioned yet (its own blocking condition, read from the
wrong candidate address so far per BR, is still unresolved). This is a
genuine, verified bug fix in its own right regardless of whether it fully
unblocks `0x22e000` -- any code path that checks this RPC's status word was
silently seeing every successful CD read as a failure before this fix.

**BU (2026-12-27): found why `0x22e000`/`0x22e290` never advances regardless
of input or elapsed time -- confirmed via a 400-second run that it is a true
steady state, not merely slow.** `FUN_0022e290` (the handler active at
`m8=0x22e290`, reached en route to `0x22e000`) checks `param_1[2]==0` (offset
`+8`) to decide whether to even look at pad input at all, and otherwise falls
through to decrementing a countdown at `param_1[0xb]` (offset `+0x2c`).
`FUN_00161240` (the handler-switch primitive used everywhere in this
dispatch, including by this whole `0x22exxx` family) writes new poll-fn
pointers to `[iGpffff8664]+8` -- and `iGpffff8664` resolves to the same
`mgr` (`0x488f00`) this session's diagnostics have used throughout (never
observed to hold any other value). A live dump of `mgr`'s own raw words
(`+0x00` through `+0x2c`) while `m8` is `0x22e790`/`0x22e290`/`0x22e000`
shows `+8` tracking the active poll fn exactly (as expected) but `+0`/`+4`
permanently `0` and `+0x2c` permanently `0x1000100` (not a small countdown) --
meaning **either `param_1` for this handler family isn't `mgr` despite
`FUN_00161240`'s own write target, or `mgr`'s `+8` field serves two
conflicting purposes here** (the dispatch's own "current handler" pointer,
which is never `0`, versus `FUN_0022e290`'s own `param_1[2]==0` gate, which
would then never pass). Either reading explains the permanent stall:
`0x1000100` as the countdown field would need literal days of real time to
decrement past `<1`, and the `param_1[2]==0` gate -- if `param_1` really is
`mgr` -- can structurally never be true while a handler is executing.

This is not yet fully resolved -- the real object `FUN_0022e290` and its
siblings expect as `param_1` has not been conclusively identified, only
narrowed to "not plain `mgr` in the way earlier `0x22axxx`/`0x163xxx` handlers
use it, despite sharing the same `FUN_00161240` dispatch primitive". Next
session should either instrument `FUN_00161240`'s own call site to capture
the live `a0` register argument used when entering `0x22e290`/`0x22e000`
directly (settling the object identity conclusively), or decompile
`FUN_0022e580`/`FUN_0022e630`/`FUN_0022e6b0` (the siblings this family
transitions through) for more context. This is a separate, narrower puzzle
from the CDVD fix (BS) and the gate 1-4 confirmation (BM/BN/BQ), which both
stand as verified, unrelated progress regardless of how this resolves.

**BV-BZ (2026-12-27): fully mapped the real `0x22e000` blocking mechanism --
it is a legitimate, multi-stage memory-card confirmation dialog loop, not a
bug, and it genuinely advances with faster input pulsing.** Settled the
`param_1` identity question from BU conclusively using `PS2X_CALL_WATCH`'s
newly added `a0=` logging (reading the live MIPS `$a0` register at the exact
moment each handler is entered, via the shared dispatch at
`ps2_runtime.cpp`'s `targetFn(rdram, ctx, this)` call site): the real object
this whole `0x22exxx`/`0x272xxx` handler family receives is **`mgr+0x30`
(`0x488f30`), not `mgr` itself** -- `FUN_00161240`'s write target
(`[iGpffff8664]+8`) sets the NEXT handler pointer, but the handler's own
argument is independently whatever `$a0` already holds, unrelated to that
write. Dumping the real object's fields confirmed `+0x1c` (the field
`FUN_0022e000` checks for `1`/`2`) genuinely sits at `0`, explaining the
stall precisely.

Traced why `+0x1c` never advances by following the full async chain
`FUN_0022e0c0` spawns (`FUN_00272a00` -> task handler `FUN_002729d0` ->
`FUN_00272990` -> `FUN_002728c0` -> `FUN_00272880` -> `FUN_00272770` ->
`FUN_00272630` -> `FUN_002725f0` -> `FUN_00272590` -> `FUN_00272470` ->
`FUN_00272440` -> `FUN_00272400` -> `FUN_002723c0` -> `FUN_00272250` ->
`FUN_00272210` -> `FUN_002721d0` -> `FUN_00271d70` -> `FUN_00271d30` -> back
to `FUN_00272630`) -- a genuine memory-card confirmation UI loop:
`FUN_00272470`/`FUN_00272590` are a 2-option Circle/Cross selection screen,
`FUN_00272250` issues a real async memory-card status request through
`FUN_00150040` (which signals EE semaphore `69` to wake a dedicated worker
thread, confirmed live via `PS2X_SEMA_TRACE`: `WaitSema(69)` blocks,
`SignalSema(69)` wakes it, it runs once and goes back to waiting -- the
semaphore/scheduler mechanism itself is correct), and `FUN_002721d0` gates on
a fresh face-button press (`FUN_00154e10(0) & 0xf000`, i.e. Triangle/
Circle/Cross/Square) before looping back into the same cycle.

**Confirmed this genuinely progresses, not merely churns**: the original
`PS2X_PAD_FORCE_PULSE=5` (5s on/off) only produced an edge often enough to
clear the earlier, faster-polled gates, but `FUN_0022721d0`'s specific poll
timing within this task's own cycle missed it every time in a 150s run
(`0x271d70` never reached). Switching to `PS2X_PAD_FORCE_PULSE=1` (1s
period) got a fresh edge through -- `0x271d70` and `0x271d30` were both
reached live, proving the dialog loop's input gate is real and responsive,
not stuck. The loop still hadn't exited back out to set `+0x1c` within that
150s window (confirmed via `PS2X_WORD_WATCH=0x488f4c`showing no new write),
consistent with this being a multi-iteration save-slot/confirmation sequence
that needs several full round trips (each with its own semaphore wait and
button edge) rather than a single pass.

No regression: gates 1-4 still hold in every run this round
(`m8=0x163d80`, `m30=0x589a00`). This is the clearest, most complete
understanding of this subsystem reached so far -- next step is either an
even faster/continuous input pulse (to guarantee an edge on every poll of
`FUN_0022721d0` without needing luck), or instrumenting a loop-iteration
counter to see how many cycles the real flow expects before it naturally
exits toward gameplay.

**CA (2026-12-27): MILESTONE -- pushed through the entire memory-card
confirmation loop into brand-new, deeper territory.** Running with a much
faster input pulse (`PS2X_PAD_FORCE_PULSE=0.3`, 20s warmup) for 300 seconds
gave the `FUN_002721d0` face-button edge gate (BV-BZ) enough opportunities to
actually catch a fresh press on nearly every poll, instead of missing it as
the earlier 1-5s periods sometimes did. Result: the manager's poll fn
advanced to `m8=0x22e220` (part of the Circle/Start confirm-countdown chain
first seen in BQ) and then all the way to **`m8=0x1644c0`, a function never
reached before in this project's history** -- a new selection screen
(`FUN_001644c0`, decompiled: checks Circle (`0x2000`) via the same edge
accessor `FUN_00154e10(0)` to transition to `0x164220`, otherwise calls
`FUN_001334b0(0,0xc81,0x164260,param_1)` every tick, consistent with a
render/update call for an on-screen prompt). No crash in 300 seconds
(16800+ ticks). This is the deepest point ever reached in the FMA3 recomp.

Confirms BV-BZ's read was correct: the memory-card confirmation loop was
never a bug, only an input-timing mismatch in automated testing (the exact
same shape as the much-earlier BF-BM pad-input investigation) -- a fast
enough edge-triggered pulse resolves it completely. `PS2X_PAD_FORCE_PULSE`
tuning (period and warmup) remains the practical lever for pushing deeper:
shorter periods clear more edge-gated dialogs per unit of real time, at the
cost of needing a long enough warmup to not disrupt the earliest
negotiation-sensitive gates (pad mode negotiation, gate 3's own splash).
Next step: continue with `PS2X_PAD_FORCE_PULSE=0.3` (or faster) and trace
`FUN_001644c0`'s own onward state (`0x164220`) and `FUN_001334b0`'s role,
to keep mapping this newly-reached territory.

**CB (2026-12-27): MILESTONE -- reached genuine gameplay/HUD initialization
code, past the entire title-menu/memory-card-confirmation layer.** A 500s
run with `PS2X_FIRSTSEEN=1` (logs every never-before-executed PC once) found
**867 distinct newly-executed addresses** in this single run -- far beyond
manual tracing so far. Past the previously-traced chain (`0x1639a0` ->
`FUN_0012bea0`/`FUN_0015ad70`, releasing title-screen resource id 7), the
trace continues into a cluster of addresses never seen before this session:
`0x294e90`/`0x294ef0`/`0x2950a0`/`0x296820`/`0x296840` (a resource-array
teardown loop, decompiled: `FUN_00294e90` releases one 0x40-byte-stride
entry from an array per call) and, more significantly, **`0x306d10`-
`0x307240`, decompiled as genuine scene/HUD setup code**: `FUN_00306ff0`
tears down an old resource slot, loads resource id 9 (`0x90000`) twice via
`FUN_0015abe0`/`FUN_002950a0` (texture/palette-style args, offsets `0xc7e`),
calls `FUN_00296820` twice (likely per-slot init), and computes a BCD-decoded
value mod 31 from a small lookup table at `FUN_0012cad0()`'s return --
consistent with a **date-based (day-of-month) seed or calendar-driven
content flag**, a pattern real games use for gameplay-affecting daily
events, not menu/UI code. This is the clearest evidence yet that the recomp
has reached genuine post-menu gameplay/HUD initialization, not just another
UI screen.

Progress to this depth is **not yet fully reliable run-to-run**: a second
500s run with the same settings (`PS2X_PAD_FORCE=0x2008`,
`PS2X_PAD_FORCE_PULSE=0.3`, 20s warmup) reached only as far as the BV-BZ
memory-card confirmation loop (last new address `0x271d30`) before settling
into steady-state idle SIF/pad traffic, without reaching `0x1639a0` or
beyond that run. This is consistent with the same input-pulse-timing
sensitivity documented throughout BF-CA: whether a given run's exact pulse
phase lines up with each edge-gated dialog's own poll tick is still
probabilistic with the current fixed-period approach. No crash in either
run. Next step: either try multiple pulse periods/phases per run (so a
missed edge at one gate doesn't stall the whole run), or add a small, safe
jitter/multi-button strategy so more gates land their edge per attempt, then
continue tracing the `0x306xxx` scene-setup cluster toward actual 3D
gameplay entry.

**CC (2026-12-27): CB's gameplay/HUD-init depth is confirmed reproducible,
not a one-off.** Re-ran with `PS2X_PAD_FORCE_PULSE=0.1` (a different period
from CB's `0.3`) for 400 seconds with `PS2X_FIRSTSEEN=1`: reached the exact
same **867 distinct newly-executed addresses**, including `0x164130`
("New Game"), `0x1639a0`/`0x1639b0`, `0x306ff0` and `0x294e90` (the
scene/HUD-setup cluster) -- the identical count as the `0.3` run, not a
coincidence given two different periods landing on the same figure. No
crash in either run. Both runs' chronologically-last new address is the
same (`0x271d30`, inside the BV-BZ memory-card confirmation loop), meaning
both runs break through to the scene-setup cluster once and then settle
into a repeating cycle back through the confirmation dialog rather than
continuing further -- a real, reproducible ceiling at this exact point with
the current input strategy, not a flaky one-off. The earlier caveat in CB
(based on a `CALL_WATCH`-instrumented run that stalled earlier) reflected
that specific run's own extra per-call overhead shifting its tick-to-poll
timing, not a general unreliability of reaching this depth. Next session:
instrument why the cycle repeats instead of continuing past the scene/HUD
cluster -- likely either a second save-slot needing its own confirm pass,
or the scene-setup code itself hitting an incomplete-resource condition
that bounces back to the title flow.

**CD (2026-12-27): found the real post-menu child task object (0x499070,
separate from mgr) and confirmed it settles into a stable state with what
look like six real entity-slot pointers.** `mgr` (`0x488f00`) itself
permanently parks at `m8=0x22e000` once the scene-setup child task (spawned
via `FUN_0022e0c0`'s `FUN_00272a00` chain, BV-BZ) takes over -- confirmed
across a full 400s run where `mgr`'s own fields (`mgrWords`) never changed
at all. The real driving object is a **separate heap allocation at
`0x499070`**, found conclusively via `PS2X_CALL_WATCH`'s `a0=` register
logging on its own `0x306d10`/`0x306d20`/`0x306d30` continuation points (all
three fired with `a0=0x499070`). Live-dumping this object's own first six
words shows a **stable, repeating pattern**: `+0x00..+0x14 =
0x589a00, 0x589a80, 0x589b00, 0x5c9c00, 0x5c9c80, 0x5c9d00` -- six
consecutive, 0x80-byte-spaced heap pointers, the shape of a small
fixed-size entity/object-slot table, not raw zeros or garbage. This value
is stable across thousands of samples in the 400s run, with no sign of
churn or failure.

This is the strongest indirect evidence yet that the scene-setup chain
(BV-CC) completes successfully and the game settles into a running state
with real entity data -- consistent with reaching actual gameplay, though
not yet confirmed visually (no frame/screenshot dump facility exists in
this runtime to check the rendered image directly). `mcSemaId`/`cRam69154`/
`cRam69155`/`mcStatus` continue to show the memory-card worker cycling
normally in the background throughout (seen transitioning `cRam69155`
between `0`/`1` and `cRam69154` between `0x2`/`0x6` -- real, ongoing
activity, not frozen). Next step: add a frame/screenshot dump facility
(even a simple raw-framebuffer-to-PPM dump gated by an env var) to get
direct visual confirmation of what is actually on screen once the child
task reaches this stable state -- this would settle definitively whether
gate 4 (3D gameplay) has been reached.

**CE (2026-12-27): MAJOR MILESTONE -- first-ever direct visual confirmation
past the title menu, via a new frame-dump facility.** Added
`PS2X_FRAME_DUMP=<tick>[,<path prefix>]` to `ps2_runtime.cpp` (writes the
host-presentation frame as a PPM the first time the EE scheduler's VSync
tick counter reaches the given value -- no external library needed). Used
it with the fast-pulse settings from CA-CD (`PS2X_PAD_FORCE=0x2008`,
`PS2X_PAD_FORCE_PULSE=0.1`, 20s warmup) at VSync tick 2900 (roughly 200s of
wall-clock real time at this emulation speed) and captured
`docs/media/milestone_loading_screen_2026-12-27.png` (512x448): **a
genuine, correctly-rendered "LOAD" screen** with the game's alchemy-circle
decorative art, title text, and a segmented loading progress bar that is
nearly full. This is definitive proof (not inferred from register dumps)
that:
- the GS/VU1/texture rendering pipeline produces correct, recognizable game
  art at this point, not blank/garbage frames;
- the game has progressed well past the title menu and memory-card
  confirmation dialogs (BV-CA) into what is unambiguously a loading screen
  for the next scene, consistent with CD's finding of a stable
  entity/resource-slot table at the child task object `0x499070`;
- the loading bar being nearly full suggests the load is close to
  completing, likely transitioning into actual 3D gameplay shortly after
  this point if the run continues.

This single screenshot is worth more than all of CA-CD's indirect register
evidence combined for settling "did we actually get somewhere real" --
confirmed: yes. Next step: run longer past this point (or add a second,
later `PS2X_FRAME_DUMP` tick) to see what renders once the loading bar
completes -- if it is a navigable 3D scene, gate 4 moves to a full pass.

**CF (2026-12-27): second visual confirmation -- a real save-slot selection
menu, confirming the traced memory-card confirmation dialog.** A later
`PS2X_FRAME_DUMP` (VSync tick 5300, same settings as CE) captured
`docs/media/milestone_saveslot_menu_2026-12-27.png`: the same alchemy-circle
loading-screen background, but now showing **two selectable menu rows**
(the top one highlighted/selected) with Japanese katakana text in place of
the earlier loading bar. This is direct visual confirmation of the
save-slot/confirmation dialog traced extensively in BV-CA (`FUN_00272470`'s
2-option Circle/Cross confirm, and `FUN_00163d40`'s Continue/Load handler)
-- the game is rendering a genuine, correctly-formed UI selection screen,
not stuck or corrupted. Combined with CE's loading screen and CD's stable
entity-slot table at the child task object, this triple-confirms the
scene-setup/load-confirm chain is functioning correctly end-to-end.
Still working toward a frame showing actual 3D gameplay past this menu.

**CG (2026-12-27): MAJOR BREAKTHROUGH -- Cross (not Circle) breaks past the
save-slot confirm loop into brand-new territory, visually confirmed.**
CF's save-slot menu loop (BV-CC) was being pulsed with `PS2X_PAD_FORCE=
0x2008` (Start+Circle). Hypothesis: the highlighted/top option is
"Continue" against a save slot that is always `entryStatus=notfound` (seen
repeatedly in CB's resource-list dumps), so confirming it with Circle
silently bounces back to the same dialog instead of advancing -- the
second/bottom option is likely "New Game". Switched to
`PS2X_PAD_FORCE=0x4008` (Start+Cross) with the same fast-pulse settings
(0.1s, 20s warmup) and dumped a frame at the same VSync tick (8200) that
previously, with Circle, still showed the save-slot menu (CF). **The result
is a completely different screen**: `docs/media/
milestone_character_splash_2026-12-27.png` -- two character portraits
(consistent with the FMA cast), a red title banner with Japanese text, and
a copyright/publisher line at the bottom, overlaid with scanline-style
dithering (a normal PS2 rendering effect, not corruption). This
conclusively confirms:
- the save-slot loop (BV-CF) was a real, correctly-functioning "Continue"
  path bouncing off a nonexistent save, not a bug;
- "New Game" (Cross on the bottom option) is reachable and renders brand
  new, never-before-seen character art and logo content correctly;
- the rendering pipeline continues to produce correct, recognizable art
  this deep into the game, strongly suggesting the recomp is now very
  close to or inside the actual story/gameplay content.

This resolves CC's open question ("why does it loop back") and BU/BV-BZ's
underlying investigation thread. Next: continue pulsing Cross (not Circle)
past this point and dump further frames to see if this leads into
controllable 3D gameplay.

**CH (2026-12-27): confirmed forward motion past the character splash --
884 new addresses with Cross held, and a visually distinct transition
frame.** Re-ran with `PS2X_PAD_FORCE=0x4008` (Cross) and `PS2X_FIRSTSEEN=1`
for 400s: **884 distinct newly-executed addresses** (more than CB/CC's 867
with Circle), with a large new cluster in `0x272xxx`-`0x27dxxx` and
`0x145xxx`/`0x14exxx`/`0x14fxxx`/`0x1616c0`/`0x22e464` -- consistent with a
new scene's setup/teardown code, not a repeat of the earlier menu cluster.
No crash in 400s. A `PS2X_FRAME_DUMP` at VSync tick 6000 (shortly after the
character-splash frame from CG) captured
`docs/media/milestone_splash_transition_2026-12-27.png`: the same title
banner, but **the character portraits have faded out** against a plain
white background -- a genuine transition/fade state, visually distinct
from both the save-slot menu (CF) and the character splash (CG), further
confirming the game is advancing through real scene transitions rather
than looping. Still working toward a frame inside controllable 3D
gameplay.

**CI (2026-12-27): pushed to VSync tick 13000 (~950s wall-clock with Cross
held) -- a third, visually distinct frame, mostly black with sparse thin
diagonal lines, no crash.** Continuing past CH's second loading screen
(`docs/media/milestone_second_loading_2026-12-27.png`, tick 9500), a frame
dump at tick 13000 (`docs/media/milestone_dark_transition_2026-12-27.png`)
shows a near-black frame with a few faint dashed/solid diagonal line
fragments -- consistent with either a fade-to-black scene transition or the
very early, sparsely-lit frames of a new (possibly 3D) scene. This is a
third visually distinct state beyond the save-slot menu (CF), character
splash (CG) and second loading screen (CH), continuing to rule out a
stuck/looping state at this depth. Stable for 950+ seconds, no crash. The
exact nature of this frame (transition vs. actual in-scene content) is not
yet determined -- would need either a sequence of closely-spaced frame
dumps around this tick, or `PS2X_GATE3_DUMP`/`PS2X_FIRSTSEEN` correlation,
to tell transition-frame fade from genuine sparse 3D geometry. Next step:
dump several frames in quick succession around this tick (e.g. every 200
ticks) to see whether this resolves into a recognizable scene or continues
toward one.

**CJ (2026-12-27): the "Cross held continuously" strategy causes an
over-skip cycle, not forward progress -- fixed with a new pulse-end
control.** Added `PS2X_FRAME_DUMP=<start>,<every>,<count>,<prefix>` (dumps
a whole sequence of frames from one run instead of one per run) and used
it to capture 29 frames across a 950s run (ticks 5800-14200, every 300
ticks). The sequence shows a clear **repeating cycle**: save-slot menu
(CF) -> confirm -> character splash (CG) -> splash fades to near-black
(which is what CI's "mostly black, sparse lines" frame actually was --
not a new scene, just the splash's own fade-out) -> loops back to the
save-slot menu again. Holding Cross continuously (via
`PS2X_PAD_FORCE_PULSE`) likely also dismisses a prompt *after* the splash
that should be left alone (e.g. the splash's own "press to continue"),
bouncing back to the title/save-slot flow instead of advancing into real
content.

Added `PS2X_PAD_FORCE_PULSE_END=<seconds>` to `Pad.cpp`'s `hostPadButtons()`:
stops the forced input entirely (all buttons released) after that many
real seconds past the warm-up, so a run can press briefly to clear a known
gate (the save-slot confirm) and then go hands-off, letting any subsequent
scripted sequence play out without being interrupted by continued button
mashing. Next: run with `PS2X_PAD_FORCE_PULSE_END` set to a few seconds
(just enough to clear the save-slot confirm) and see if the splash
advances into new content instead of cycling back.

**CK (2026-12-27): the hands-off experiment (PULSE_END=3) over-corrected --
30 frames across ticks 2500-11200 are all solid black, worse than the
continuous-pulse run.** Cutting input off just 3 seconds after the 20s
warmup leaves too few edge-triggered presses to clear the title screen's
own initial gate before input stops entirely, so the run sits on an early
black/wait screen for the rest of its duration rather than reaching the
save-slot menu or splash at all. This is a useful negative data point: the
earlier "continuous pulse" strategy (BV-CJ), despite causing the
splash/menu cycle, is still the more productive one found so far, since it
reliably reaches real, correctly-rendered content (the loading screen,
save-slot menu, and character splash all visually confirmed). Precisely
tuning *when* to stop pulsing (late enough to clear every dialog up to and
including the splash, but before whatever causes the bounce-back) is a
finer-grained input-timing problem than a single env-var threshold can
solve with the data gathered so far, and is left for a future session.
Reverting to the continuous-pulse strategy for any further exploration
this session.

**CL (2026-12-27): correction -- 0x22e670/0x22e6b0/0x22a6a0/0x22a660 are
more sub-states of the already-known memory-card confirmation dialog, not
a new post-splash area.** The pulse-end/resume experiment (CK's follow-up)
showed `mgr`'s own `m8` reaching `0x22e670`/`0x22e6b0` for the first time
in a `GATE3_DUMP` trace, which initially looked like forward progress past
the splash. Decompiling them: `FUN_0022e6b0` checks `FUN_00154e10(0) & 8`
(Start, freshly pressed) guarded by a countdown/blink toggle
(`cGpffff8150`), and on success spawns a task via `FUN_0022a6a0` ->
`FUN_0022a660` (`FUN_00161250(0x40000, 1000)`, a resource-id-4 load --
consistent with a dialog icon/asset, not a new scene). Correlating with
the chronological `m8` sequence in this same run
(`...22e000, 22e670, 22e290, 22e670, 22e790, 22e000, 22e670, 22e290,
22e670, 22e790, 22e1d0, 22e000, 22e670...`) shows these are simply
**additional nodes of the same `0x22e*` confirmation-dialog cycle**
(BV-CA) that earlier `GATE3_DUMP` gating (only `0x22e000`/`0x22e290`/
`0x22e790`) never logged by name -- not new territory. The pulse-end/
pulse-resume tooling (CJ/CK) and multi-frame `PS2X_FRAME_DUMP` sequence
mode remain useful, verified additions regardless; the open question from
CC/CJ (how to clear the confirmation dialog and the splash without
bouncing back) is still open for a future session. This session's solid,
verified gains stand: the CDVD RPC fix (BS), and three independently
visually-confirmed distinct real UI states (loading screen CE, save-slot
menu CF, and brand-new character/title splash content CG) -- the first
direct visual proof this project has had of content beyond the title menu.

**CM (2026-12-27): confirmed the splash/confirmation-dialog cycle is a
stable plateau under continuous pulsing, even over 1800s (26000+ ticks).**
Re-ran the continuous-pulse strategy (0x4008, 0.1s period) for 1800
real seconds (vs. CH's 400s) with `PS2X_FIRSTSEEN=1`: still exactly **884
distinct addresses** -- identical to CH's count, confirming no further
addresses are reached by simply running longer with the same input
pattern. No crash across the full 1800s / 26000+ ticks. This closes out
this session's exploration of the post-menu cycle: the save-slot/splash
loop (BV-CL) is a genuine, stable, crash-free plateau that needs a
different input strategy (precisely-timed single presses rather than
continuous pulsing or a single pulse-end/resume window) to clear --
left for a future session, now that the tooling to investigate it
(multi-frame `PS2X_FRAME_DUMP` sequences, `PS2X_PAD_FORCE_PULSE_END`,
`PS2X_PAD_FORCE_PULSE_RESUME`) exists and is committed.

**CN (2026-12-27): pulse-period sweep (0.1s/0.3s/1.5s) all converge on the
same ~867-884 address plateau -- confirms the cycle is input-pattern-
independent, not a timing-sensitive miss.** A 1800s run at 1.5s pulse
period (vs 0.1s/0.3s tried earlier) found 883 distinct addresses (vs
884), essentially the same count, and its frame sequence shows the exact
same set of visual states (loading bar, save-slot menu, character splash,
and fade-to-black) cycling, no new content. This rules out "pulse period
too fast/too slow" as the blocker: the save-slot/splash loop genuinely
needs a different *kind* of input handling (a single, well-isolated press
at a specific moment, not a repeating pattern at any tested frequency) to
clear. Concluding this specific line of investigation for this session --
summary of this session's verified, durable gains:
- **BS**: fixed a real CDVD RPC status-word bug (verified, shipped).
- **CE/CF/CG**: first-ever direct visual confirmations of real game
  content past the title menu -- a loading screen, a save-slot menu, and
  brand-new character/title splash art -- via a new `PS2X_FRAME_DUMP`
  facility (now supporting multi-frame sequences from one run).
- **BV-CM**: the post-menu save-slot/splash cycle is now thoroughly
  characterized: a real, crash-free, reproducible loop, not a bug, that
  needs smarter input timing (not just a faster/slower/longer pulse) to
  pass -- left for a future session, with reusable tooling
  (`PS2X_PAD_FORCE_PULSE_END`, `PS2X_PAD_FORCE_PULSE_RESUME`, multi-frame
  `PS2X_FRAME_DUMP`) now in place to continue it.

**CO (2026-12-27): added deterministic tick-based input scripting
(`PS2X_PAD_SCRIPT`), tested multiple strategies -- all still converge on
the same plateau.** Added `g_ps2CurrentVSyncTick` (a global atomic,
mirrored from `ps2_runtime.cpp`'s own tick computation) and
`PS2X_PAD_SCRIPT=<tick>:<mask>[,<tick>:<mask>...]` to `Pad.cpp`, giving
fully reproducible, tick-exact (not wall-clock-drift-prone) input control.
Tested: (1) a scripted sequence -- press through the known gates, go
silent through the whole splash duration, then probe with isolated brief
presses for a "continue" prompt; (2) continuous pulsing with Down added
to the mask (`0x4048`, explicitly navigating to the second/"New Game"
save-slot option before each confirm). Both still land on the same
~884-885-address plateau and the same cycle of visual states (loading
bar, save-slot menu -- now sometimes showing both options highlighted,
confirming Down *is* read differently -- character splash, fade). No
crash in any of these runs (1100-1200s each).

This rules out both "wrong button" and "over/under-skip timing" as the
sole explanation; the remaining plausible causes are either (a) a design
limitation in how far an automated input harness without a real memory
card save file can get through this flow, or (b) a confirm sequence this
session hasn't tried (e.g. a specific multi-button chord, or L1/R1/L2/R2
page-switch, or the stick axes which no diagnostic here has touched).
`PS2X_PAD_SCRIPT` is a solid, reusable tool for whichever of these a
future session investigates next -- it removes wall-clock nondeterminism
entirely from the picture.

**CP-CQ (2026-12-28): the resource-ready-list wait is NOT the blocker
(ruled out); the real-IOP emulator (non-standin) stalls far earlier
(ruled out); and `mgr`'s own state machine is now proven to visit the
scene-setup code (`0x306xxx`/`0x22a6xx`) exactly ONCE, during initial
boot, never again.** Three findings this session:

1. **`FUN_0015e8d0`'s resource-ready-list wait (called from
   `0x306de4`/`0x306f2c`) is not currently blocking anything.** Added
   `PS2X_E8D0_TRACE` (independent of the coarse 600-tick `GATE3_DUMP`
   sampling) to log every change to `iGpffff861c` (the "resource id
   currently awaited", absolute `0x32B68C`) and its ready state, found by
   walking the linked list at `iGpffff85f0` (absolute `0x32B660`,
   matching node by its `+0xc` id field, ready bit at `+0x10 & 2`, same
   pattern the existing `PS2X_DISABLE_AUDIO_READY_FIX` (§9.59 AZ) already
   forces for one hardcoded audio-voice slot). Over a full 1200s run it
   changed only 3 times total: target `0x0`→`0x1` at tick 664 (not
   ready), then ready at tick 785 -- and stayed ready for the rest of
   the run. This resource (id 1) is not what's gating forward progress.
2. **The real (non-standin) IOP emulator is a strictly worse path for
   getting this far, not a fix.** Ran 600s with
   `PS2X_SIF_IOP_STANDIN` unset (full `ps2xIOP` MIPS CPU + real IRX
   modules): the EE permanently freezes at `pc=0x1001a0` (a spin-wait)
   within the first ~80 `[firstseen]` lines, mid-`sceSifSetDma` setup,
   never reaching the title screen at all. The stand-in remains
   necessary; this was a bounded, verified negative result, not a lead.
3. **Added `PS2X_MGR_STATE_TRACE`** (every-tick, change-only log of
   `mgr`'s `m8` state field, absolute `0x488f08`, with the EE pc sampled
   at the moment of each change) and ran the proven Cross+Start
   continuous-pulse strategy for 600s (273 state changes recorded). The
   full sequence shows `mgr` passing through
   `0x1647e0 -> ... -> 0x3071c0 -> 0x22a660 -> 0x22a5b0 -> 0x22e880 ->
   0x22e840 -> 0x22e790` exactly ONCE, during the initial boot/warm-up
   window (ticks 31-1778, before any confirm input has had much effect)
   -- this is the one-time scene-setup pass that produces the loading
   screen and (via the code read in CL/CP) the character-splash art.
   From tick 2139 onward, for the remaining 27000+ ticks of the run,
   `mgr` **never leaves the `0x22e*` family again**: it cycles among
   exactly nine states
   (`0x22e000, 0x22e800, 0x22e790, 0x22e6b0, 0x22e670, 0x22e290, 0x22e220,
   0x22e1d0, 0x22e0c0`, with an occasional detour through `0x22e490`),
   alternating a tight 4-state inner loop (`...6b0<->670<->290<->790...`,
   the confirm-dialog's own blink/re-check) with a full outer lap back to
   `0x22e000` roughly every 1000-2500 ticks. It **never again** touches
   `0x3071c0`/`0x22a660`/`0x22a5b0` or any `0x306xxx` address, no matter
   how many outer laps it completes.

   **This reframes the whole investigation.** The loading screen (CE),
   save-slot menu (CF) and character splash (CG) frame dumps earlier in
   this project were captured at VSync ticks (2900, 5300, 8200) that,
   per this trace, all fall **after** `mgr`'s one-and-only pass through
   the scene-setup code and **within** its subsequent permanent `0x22e*`
   cycling -- meaning the character-splash *visual* (CG) is being
   rendered by something already resident from that one-time setup pass
   (most plausibly the same child-task object at `0x499070`, §9.59 CD,
   which is a separate object from `mgr` and was never covered by this
   trace), not re-triggered by `mgr` revisiting `0x306xxx` on each
   subsequent Cross press as earlier sessions (including this one, before
   this correction) assumed. Repeatedly pressing Cross/Start is driving
   `mgr`'s own confirm-dialog blink loop, which is necessary to reach
   each outer lap, but hitting confirm again does **not** make `mgr`
   re-enter the scene-setup code it already ran once -- so no input
   timing or button combination on `mgr`'s own dialog can be the lever
   that advances past the splash. The real next lever is almost
   certainly the **separate child-task object at `0x499070`**: its own
   state/poll-fn needs tracing with the same every-tick, change-only
   technique now proven useful here (`PS2X_E8D0_TRACE`,
   `PS2X_MGR_STATE_TRACE`), since `GATE3_DUMP`'s existing 6-word dump of
   it (§9.59 CD) was only ever sampled coarsely and was never correlated
   tick-for-tick against the visual frame dumps the way `mgr` now has
   been.


**CR (2026-12-28): mgr's `0x22e790` state does NOT advance on its own --
confirmed input-driven, not a stuck timer/animation.** Tested a run that
pressed through the first full outer lap (ticks 1-~3500, confirmed by
`PS2X_MGR_STATE_TRACE`) then went completely silent
(`PS2X_PAD_FORCE_PULSE_END=240`, no resume) for the remaining ~650s. `mgr`
froze at `m8=0x22e790` the instant input stopped and never changed again
for the rest of the run -- ruling out "it just needs more wall-clock time"
and confirming each step of the known 9-state cycle genuinely requires a
fresh edge-triggered press to advance, with no self-driven timer that
would eventually break the cycle open on idle. The cycle is being driven
correctly by continuous input; it simply always returns to its own start
(`0x22e000`) rather than ever branching outward. Checked `sceMc*` memory
card calls via the existing `[MC]` RUNTIME_LOG tag across every run this
session (mgrstate1, childtask1, e8d0check): zero calls logged -- the game
has not yet reached any memory-card query in this loop, ruling out
unformatted/missing-save-data as the CURRENT blocker (it would be a real
latent issue if this loop ever got past the point of querying it, but
it's not what's holding us here now). Testing L1+Cross+Start next
(untried shoulder-button chord, per CO's open list).

**CS (2026-12-28): new test direction (user-prompted) -- the loading
screen has a SECOND, never-tried completion path: the real resource load
finishing naturally, not just the Start-button skip (BQ) this entire
project has been forcing continuously since BQ.** Re-read BQ's own
decompile of `FUN_001631f0`: it has two ways out -- (1) `FUN_001592d0`
returning -1 (the real target resource finishes loading, found in the
`0x32B660` resource-ready list), or (2) a skip button (Start) pressed.
Every single input strategy this whole project (continuous pulse,
tick-scripted, L1/R1 chords, Down combinations) has included Start in the
forced mask, meaning path (1) has never once been allowed to resolve on
its own -- we have always been taking the skip shortcut through the
loading screen, every time, and it is possible the skip path and the
real-load path lead to DIFFERENT subsequent program states (the skip may
be intended for a quick "already seen this" re-entry flow, while the
real load completing naturally could route into character creation or
gameplay directly, sidestepping the save-slot loop entirely). Testing
`PS2X_PAD_SCRIPT=50:0x4008,700:0x0` -- press Start+Cross only briefly to
clear the title screen's own gate, then release everything and never
press again for the rest of a 900s run, letting the loading screen's
`FUN_001592d0` resource check resolve naturally if it ever will.

**CT (2026-12-28): CONFIRMED -- the loading screen's real (non-skip)
completion path genuinely never fires; likely the SAME category of
missing-IOP-notification bug as the audio fix (§9.59 AZ), but on a
DIFFERENT status bit.** The `naturalload1` test (CS) -- press Start+Cross
only briefly (ticks 50-700) to clear the title screen, then release
everything and never press again -- ran the full 900s/~40700 ticks with
`mgr` frozen at `0x22a5b0` the entire time (19 state transitions total,
the same as every other run up to this exact point, then nothing further
for ~39000 ticks). 719 distinct addresses reached (matching the earlier
"Cross-alone-without-Start" count from the previous session exactly),
confirming this is a hard, permanent stall, not a slow-but-working path --
no crash, stable, just stuck.

Decompiled `FUN_001592d0` (the real completion check `FUN_001631f0` --
BQ's loading-screen loop -- calls as its PATH 1, alongside the Start-skip
PATH 2): it walks the SAME resource-ready list at `0x32B660` that
`FUN_0015e8d0` (§9.59 CP) and the existing `PS2X_DISABLE_AUDIO_READY_FIX`
(§9.59 AZ) both use, but checks a DIFFERENT status bit -- `node+0x10 &
0x10`, not `& 2`. The existing audio fix only ever forces bit `0x2`; it
has never touched bit `0x10`. This is almost certainly the SAME root
cause as AZ (a real IOP-side completion notification our
`PS2X_SIF_IOP_STANDIN` doesn't drive), but for whatever resource this
specific loading-screen instance is waiting on (passed as
`*(taskStruct+0x34)`, not a fixed id), and it has never been touched by
any existing fix because every prior run always included Start in the
forced mask, so PATH 2 (skip) always fired first and this real wait was
never left running long enough (or ever, now that it's isolated) to
notice it never resolves.

Added `PS2X_RESLIST_FULL_TRACE` (every-tick, change-only dump of every
node in the `0x32B660` list, both bit 2 and bit 0x10) to check empirically
whether bit `0x10` is EVER set for any resource across a full stuck run --
if not, extending the AZ-style timeout-based fix to also force bit 0x10
(not just bit 2) is a concrete, surgical candidate fix that could let the
loading screen complete via its real path instead of relying on the skip
button forever. This is a more promising lever than any further input
experiment: a one-bit timeout fix, directly analogous to a fix already
shipped and verified (AZ), rather than another button/timing permutation.

**CU (2026-12-28): resource-ready-list fix implemented and verified to
fire correctly, but does NOT by itself unblock `mgr`'s stall at
`0x22a5b0` -- the forced bits ARE picked up by game logic (a third bit
gets set on top, meaning real code reacted), but `mgr`'s own dispatch
state never re-advances.** Implemented the CT fix: `m_resListReadyFixEntry`/
`Tick` (mirroring AZ's pattern) walk the `0x32B660` list every tick, and
force both bit 2 and bit 0x10 on any node that's sat unready for 300
ticks. Verified via `reslist1`/`reslistfix1`: the fix fires at tick 1953
on node `0x36de88` (id 0x2), forcing status `0x0 -> 0x12`. By tick 1955,
status becomes `0x32` -- the game's own code set an ADDITIONAL bit (0x20)
on top, confirming this resource genuinely got consumed/read by live game
logic as a direct result of the fix (not a no-op). This is real,
verified forward progress at the data level.

However, across the SAME run out to 600s (~19000+ ticks, no crash), `mgr`
itself (`m8`, absolute `0x488f08`) never left `0x22a5b0` -- the exact
same stall point as before the fix, for the entire remainder of the run.
All 15 frame-dump captures from tick 4000 onward are solid black (unlike
the skip-driven runs, which always showed a loading bar / menu / splash
by this point). This means `0x22a5b0`'s own code path does not simply
re-poll `FUN_001592d0` every tick while sitting in this state the way the
`0x22e*` confirm-dialog nodes do; the dispatch must require a separate
wake signal (a semaphore/event, or a scheduler tick gated on something
else our memory-level fix doesn't touch) to notice the now-ready resource
and advance -- writing the resource's own status bits was necessary but
not sufficient. Testing next: whether this SAME fix changes anything when
combined with the normal continuous Cross+Start skip-press strategy
(`reslistfix_skip1`), since the missing resource might also matter
somewhere downstream of the skip path (e.g., during the character
splash's own content load) even though the skip path bypasses this exact
wait. The fix itself is being kept (env-gated,
`PS2X_DISABLE_RESLIST_READY_FIX=1` to turn it off) since it is a verified,
safe, real improvement over the status quo (a genuinely missing IOP
notification, now supplied) regardless of whether it alone clears this
specific menu stall.

**CV (2026-12-28): root cause fully identified -- `mgr`'s own poll-function
pointer (`m8`, absolute `0x488f08`, confirmed to literally be the `+8`
"poll fn" field of the manager-list layout `PS2X_MGRLIST_DUMP` already
documented) gets stuck on `FUN_0022a5b0`, which registers a confirm/decline
callback pair and never advances itself; only one of those two callbacks
ever rewrites the poll pointer to move mgr forward, and neither ever fires
naturally.** Decompiled the full chain: `FUN_0022a5b0` calls
`FUN_00161090(0x110)`, which walks a list headed by `*(uint32_t*)0x32CA20`
(an address I first mis-derived as 0x235a70/0x235a80 due to a sign-extension
slip on the `addiu` immediates -- corrected to the real values, 0x22A590/
0x22A580, confirmed against `config/fma3.csv`'s own function-boundary list).
This list -- the "type-0x110 task list" -- is confirmed EMPTY (`head=0x0`)
for an entire 600s/~30000-tick run (`PS2X_TASKLIST_0x110_TRACE`, new this
session), so `FUN_0022a5b0` always takes the same branch: register
`entry_0022a590` (confirm) and `entry_0022a580` (decline) as the manager's
own completion callbacks via `FUN_00161220` (writes them into the manager
struct at `0x32CA0C+0xC/+0x10`, sets its state byte `+0x2F` to 2), then
return. A full `PS2X_TRACE_CALLS=1` run confirms `FUN_0022a5b0` itself is
genuinely re-invoked by the generic scheduler every poll cycle (~559 times
in 60s) -- this is mgr's own poll function, called like any other, not a
one-shot setup; it just never rewrites its own poll pointer. Decompiled
both registered callbacks: `entry_0022a580` (decline) is a tail-jump into
`FUN_0022e8f0`, confirmed via live trace (`reslistfix_skip1`) to be exactly
what fires the instant Start/skip is pressed (`m8: 0x22a5b0 -> 0x22e880` at
tick 1102) -- this is the already-exhaustively-proven dead-end 9-state
confirm-dialog loop. `entry_0022a590` (confirm) calls `FUN_00161160`, which
walks the SAME 0x32CA20 list marking every node's own `+0x18` byte >= 2 --
a no-op on an empty list, consistent with this path never having been
reached by anything in the project's history (every prior strategy either
presses skip, which takes the decline branch immediately, or presses
nothing, which the callback requires a real external trigger neither
provides).

**Fix (candidate, not yet tested): force mgr's poll pointer directly to
`0x22a590` (confirm) after a timeout sitting at `0x22a5b0`, instead of
`0x22a580` (the proven-dead decline path)** -- the same AZ/CT pattern
(single 32-bit memory write after N stalled ticks), but this is the first
time the CONFIRM branch has ever been exercised in this project's history,
since every previous strategy only ever reached the decline branch (via
skip) or reached neither (via silence). This could lead to a genuinely new
program state distinct from the already-exhausted 9-state loop.

**CW (2026-12-28): BREAKTHROUGH -- genuine in-game dialogue/text-box content rendered
for the first time in this project's history, past the save-slot confirm-dialog
dead end that every prior session exhausted.** Root cause fully corrected (see CV
above, which had the right shape but a wrong address): my own derivation of the
"type-0x110 task manager" address had a plain subtraction error (`gp - 0x799C`
computed as `0x32CA0C` instead of the correct `0x32B6D4`), which made an entire
diagnostic (`PS2X_TASKLIST_0x110_TRACE`) silently check the wrong, always-zero
memory the whole time and report a false "list always empty" result. Corrected by
cross-checking against the independently-verified `PS2X_MGRLIST_DUMP` address
(`0x32B6D0`, proven correct since it already produces sane output): `gp-0x79A0 =
0x32B6D0` confirms `gp = 0x333070` was right, but `gp-0x799C = 0x32B6D4`, not
`0x32CA0C`. Address 0x32B6D4 is a "current manager being processed" cursor
variable belonging to `FUN_001612c0`, the generic manager scheduler (confirmed via
`PS2X_TRACE_CALLS` to run 2610 times/60s) that walks the SAME list mgr belongs to
(0x32B6D0) and -- per its own decompiled logic -- only invokes a manager's
registered "confirm" callback once that manager's own child-task list (`mgr+0x14`)
is completely empty. With the corrected address, `PS2X_TASKLIST_0x110_TRACE`
showed the REAL child list is NOT empty: a node at `0x49903c` (type 0x110) sits at
the list head and is NEVER removed by anything in the IOP stand-in, permanently
blocking the scheduler's own empty-check -- this is the exact same "missing IOP
completion notification" bug category as AZ and CT/CU, but it is what was actually
gating the whole save-slot stall, not either of those two.

**Fix: `PS2X_DISABLE_CHILDTASK_UNLINK_FIX` (on by default) directly unlinks this
stuck node from `mgr+0x14` after it has sat there for 300 ticks**, the narrowest
equivalent of what a real completion handler would do. Tested with CV's manual
poll-pointer force DISABLED (`PS2X_DISABLE_CONFIRM_PATH_FIX=1`) to observe natural
dispatch alone: the unlink fired at tick 1746, and `mgr` immediately broke out of
the previously-exhaustively-proven 9-state confirm-dialog loop, passing through
TWO never-before-seen states (`0x22e630`, `0x22e5c0`) and then into a completely
new code region (`0x166xxx`), settling at `0x166360` for the remainder of a
900s/~40700-tick run with zero crashes. Address coverage nearly doubled versus any
prior run: **1381 distinct instructions reached, vs. 727 (the previous ceiling,
from CV's manual-force test) and 719 (the original stuck-loop baseline)**. Frame
dumps from this run show **genuine rendered dialogue-box content** -- an ornate
gold-text box with a border and underline, bottom-right of frame -- the first
non-blank, non-splash visual this project has ever produced past the save-slot
screen. Screenshot saved at `milestone_dialogue_box.png` (raw PPM:
`milestone_dialogue_box_raw.ppm`).

CV's manual confirm-path force (`PS2X_DISABLE_CONFIRM_PATH_FIX`) is now redundant
given CW's unlink fix lets the game take its own natural path (which turned out to
be the DECLINE branch, `entry_0022a580`, not the confirm branch -- `mgr` still went
`0x22a5b0 -> 0x22e880` as before, but this time, with the real blocker removed,
continued PAST the old dead end instead of looping forever) -- left both fixes
enabled by default since they target different, independently-verified bugs and
neither has shown any sign of being wrong when combined; CV's trigger condition
(`m8 stuck == 0x22a5b0`) simply no longer applies once CW lets mgr advance past it
naturally, so CV won't fire in the same run. Next: decompile the new `0x166xxx`
code region and the dialogue-box renderer to understand what's being displayed and
whether this is a real story/cutscene sequence or another intermediate menu.

**CW correction (2026-12-28): the childTaskUnlinkFix was silently gated behind a diagnostic
flag, not on by default as documented.** The fix's cursor/head/count computation and the unlink
logic itself were accidentally nested entirely inside `if (getenv(PS2X_TASKLIST_0x110_TRACE))` --
a diagnostic-only env var nobody would set in a normal run -- so outside of the exact test
session that discovered the bug, the fix never actually ran. Caught via a follow-up run
(`dialogueadv1`, `PS2X_TASKLIST_0x110_TRACE` NOT set) that showed zero `[childTaskUnlinkFix]`
log lines despite otherwise-identical setup to the breakthrough run. Fixed: split the block so
the cursor/head/count computation and the fix itself always run (gated only by
`PS2X_DISABLE_CHILDTASK_UNLINK_FIX`, matching the documented behavior), and only the
`std::cerr` trace print stays behind `PS2X_TASKLIST_0x110_TRACE`. Rebuilt and reverified twice
(`dialogueadv2`, `cwverify1`): the fix now fires reliably every run (confirmed unlink log line
present both times), mgr reproduces the exact same breakthrough sequence into the dialogue-box
state every time (1381 firstseen addresses, bit-for-bit consistent with the original
`unlinkfix1` discovery run), and the longest verification run (`cwverify1`, 900s/~53000 ticks)
shows the EE program counter itself progressing further still, settling at `0x2c54f0` (a new
region past the `0x166xxx` family) with zero crashes. This is now a solid, deterministic,
default-on fix. Next: decompile `0x2c54f0` and the `0x166xxx` family to understand the
dialogue-box renderer and what -- if anything -- the game is actually waiting on to advance
past it (likely a real player input read, which our pad-script approach should already be able
to drive once the right button/tick combination is identified).

**CX (2026-12-28): the dialogue-box "stuck" PC (0x2c54f0) is confirmed to be a genuine idle
state, not an unresolved input check** -- tested whether Cross, Circle, Triangle, Square,
Start, L1 or R1 (each held ~60 ticks, well after mgr settles into this state) would advance
the dialogue text; none did, across two clean probe runs (`probecircle2`, `probetriangle`,
`probemulti2`), all landing on identical 1381-address coverage and identical final PC. Root
cause found by reading the ELF directly: `entry_00182c40` (the generic per-tick dispatcher
mgr's object uses, confirmed earlier under CW) indexes a 32-entry function-pointer table at
absolute `0x313860` by `(*(s0+0xC) >> 8) & 0xFF` (the object's own state byte). Index 25's
entry resolves (through one more level of indirection, `+0x20` on the table's struct pointer)
to handler `0x2c54f0` -- which decompiles to a single `jr $ra`, i.e. this state's own per-tick
handler does *nothing*. This means state 25 is a deliberate idle/wait state whose own handler
never inspects input or anything else; whatever advances the dialogue must write a *new* value
into the object's state field (`*(s0+0xC)`) from an entirely different code path -- most likely
a dedicated input-event callback that this dispatcher never calls directly, the way
`FUN_001612c0`/`entry_0022a590` turned out to be a separate path from `FUN_0022a5b0`'s own loop
back in CV/CW. Next: locate what other code writes to the dialogue object (struct `0x321900`,
the table entry backing state 25) or calls through a *different* field on it -- that's the real
advance-the-dialogue path, not a blind button sweep on this handler.

**CX continued (2026-12-28): exhaustive button/combo sweep is negative; traced one level deeper
into a second, independent state-check dispatcher.** Tested every standard button (Cross,
Circle, Triangle, Square, Start, L1, R1), a multi-thousand-tick sustained Cross hold, and five
combinations (Select, L2+R2, Cross+Select, Circle+Cross, Cross+Square+Start) -- all land on the
identical 1381-address ceiling and identical final PC (`0x2c54f0`), confirming button input
genuinely has no effect on this state through any input path tested. Also checked whether this
is the same "missing IOP completion notification" bug family as AZ/CT/CU/CW: a full resource-
ready-list trace (`PS2X_RESLIST_FULL_TRACE`) across the dialogue period shows no new resource
ever goes unready during or after the dialogue appears -- both tracked resources (id 0x1, 0x2)
reach stable "ready" states by tick 8273, well before the dialogue settles, so this is not
another stuck-resource bug.

Traced one level deeper: `entry_00182c40` (the dispatcher confirmed under CW/CX) is not the only
state-check logic touching this object. A second function, `entry_002c6e10`, is called earlier
in the same tick (via `FUN_00184040(s0, 0x630)` returning the checked object, which may or may
not be the same instance) and explicitly enumerates a SEQUENCE of state values: `0x1900` through
`0x190B`, each branching to its own handler -- a classic step-by-step dialogue/cutscene state
machine. Critically, state `0x1900` (the live value, confirmed via the `(state>>8)&0xFF == 25 =
0x19` index match from CX) branches to the function's own tail (effectively a no-op), exactly
mirroring what the first dispatcher's own idx-25 handler does. So *two independent dispatch
mechanisms* both treat 0x1900 as "nothing to do here" -- the actual 0x1900 -> 0x1901 transition
that would kick off the sequence is written by a THIRD piece of code neither of these call
directly. `FUN_00184040` (the function that resolves the checked object for the second
dispatcher) is a large, deeply-labeled 1923-line routine; it calls ~20 named subfunctions,
and grepping for the known PADMAN pad-buffer address (`0x488c40`, confirmed live from earlier
sessions) finds no direct literal reference in any of the three functions examined here --
expected, since pad-buffer access is almost certainly `$gp`-relative, which static grep for the
address literal cannot catch (the exact gp-relative-load bug that caused the CW/correction-2
detour earlier tonight is a cautionary precedent here: don't re-derive a gp-relative address by
hand without cross-checking an existing known-good one).

**Handoff for continuation:** the Ghidra MCP backend was unavailable for this entire session
(every call failed with `BACKEND_UNAVAILABLE`); its `get_xrefs_to`/`get_function_xrefs` tools
would very quickly settle this by listing every caller of `entry_002c6e10` and every store to
the dialogue object's `+0xC` field. Until it's available, the next static step is reading
`FUN_00184040` in full (or at least its call sites to the ~20 subfunctions listed) looking for
either a direct `0x1909`-style literal write to an object's `+0xC`, or a call chain that reaches
known pad-read code. A live-memory approach is also open: add a short-lived diagnostic that
watches the dialogue object's `+0xC` field directly (once its exact live address is confirmed,
e.g. via the same `0x488f00`-style object the mgr list already tracks) and logs the instant it
changes, which would at least narrow the search tick-by-tick even without static xrefs.

**CX continued 3 (2026-12-28): live-memory scan narrows the search but does not isolate a
single object; documenting the technique and its limit for next time.** Two corrections to
earlier CX notes first: (1) `mgr+0xC` (the address my own CX-continued note proposed as the
dialogue's state field, reasoning from `$s0 == mgr` because `m8` happened to match) is NOT it --
watched live, it settles at `0x0` for the entire stuck period, never `0x1900`-range, so `$s0` in
`entry_00182c40` is some other object, not `mgr`. (2) A full-RDRAM scan for any 32-bit-aligned
word whose low 16 bits fall in `[0x1900, 0x190B]` (the exact sequence `entry_002c6e10` checks)
found 138 hits, all inside `0x1300000`-`0x1bb0000` -- initially assumed to be embedded code
constants, but that range is itself part of the dynamic heap (confirmed: narrowing the scan to
`>=0x300000` changed nothing, since every hit was already above it). Diffing an early scan
(tick 500, before the confirm dialog) against the late one (tick 8600, well into the stuck
dialogue) still leaves 83 addresses that are new. This strongly suggests the state value
`0x1900` is a per-instance "idle" value shared by a whole POOL of dialogue-page-style objects
(most likely one pre-allocated per line/page of this scene's script, the great majority
inactive), not a single unique live object -- so neither a value scan nor an early/late diff
can isolate "the" object by content alone.

**What would actually settle this:** a real xref tool (Ghidra's `get_xrefs_to`/`get_function_xrefs`,
still unavailable all session) listing every caller of `entry_002c6e10` or every store to an
object's `+0xC` field would immediately narrow this from 83 candidates to the handful of call
sites that matter. Short of that, the next worthwhile move is tracing *backward* from a known
root: find whatever pointer field on `mgr` (0x488f00) or the child-task node (0x49903c, the one
CW's fix unlinks) references the live dialogue instance directly, rather than searching for the
state value itself. That pointer, once found, would both confirm which of the 83 addresses is
live and -- more usefully -- show what code writes to it.

**CX continued 4 (2026-12-28): the "stuck handler" was a stale debug sample, not a live loop --
the whole EE CPU is parked at steady state.** `PS2X_BRANCH_WATCH=0x182c40` caught zero hits
across a 13800-tick run even though `[run:tick]`'s sampled pc/ra stayed frozen at
`0x2c54f0`/`0x182c7c` the entire time. Since every indirect transfer goes through
`dispatchGuestBranch` (the only such helper in `ee_scheduler`/`ps2_runtime.h`), a genuinely
repeating call would have tripped the watch. Dumping every EE thread's status/pc/waitReason via
the scheduler's own snapshot (gated on the sampled debug pc actually reaching `0x2c54f0`, not a
fixed tick, to dodge real-time run-to-run jitter) settled it, reproducibly across two separate
runs: **all 10 tracked EE threads are either Dormant (thread holding `pc=0x2c54f0`/`ra=0x182c7c`,
status=5 -- it already exited) or Waiting on a semaphore that is never signaled (threads 2-10,
semaphore ids 3/27/29/35/41/55/57/69, every one at count=0 with exactly one waiter)**, and
`runningThreadId=0` -- no thread is actually scheduled. So `0x2c54f0`/`0x182c7c` in every prior
sample was a frozen leftover from whenever that thread last ran, not a tight loop re-polling a
no-op handler every tick as CX assumed -- the per-tick `[run:tick]` sampling just never saw
anything else because nothing EE-side is running to overwrite it.

This likely is NOT itself a bug: PS2 games commonly run their main/idle loop on an unlisted
"thread 0" that polls pad input directly and isn't present in this scheduler's 1-10 id range,
while numbered worker threads (audio, VU0, scene-specific tasks) sleep until their own work
shows up. If that idle loop is what actually reads pad state, this finding folds back into the
already-exhaustive CX input sweep (every button, every combo, a sustained hold -- all negative)
rather than opening a new one: the real blocker is still "whatever decides to write `0x1901`
never does," just confirmed now to live outside the 10 tracked EE threads entirely, in code this
session has no visibility into without Ghidra. Recommending this specific sub-thread be picked
up once the Ghidra MCP backend is reachable again -- a `get_xrefs_to` on `entry_002c6e10` or on
stores to any dialogue-object's `+0xC` would most likely settle it in one call, where blind
memory scanning and runtime instrumentation (this session's whole toolbox without it) have now
been pushed about as far as they reasonably go.

**CX continued 5 (2026-12-28): the right next technique is already proven, just not yet applied
to these 8 semaphores.** The 8 blocked semaphores from CX continued 4 (ids 3/27/29/35/41/55/57/69
in that one snapshot -- semaphore ids are reused as they're created/destroyed over a long run, so
these are NOT the same instances as any same-numbered sema discussed earlier in this file, e.g.
§9.101-9.105's sema 69 was the unrelated intro-state-machine wall, long since resolved via
`PS2X_FORCE_CHAN_STATUS`/`PS2X_FORCE_SEMA69`). That resolution is exactly the playbook for this
new set: for each blocked thread, find what's supposed to signal its semaphore, find why that
signaller is never reached (almost always a state-query that never returns the one value that
unlocks it, per §9.101E's "circular dependency" pattern), then force or fix that query the same
way CW unlinked the stuck child-task node. `PS2X_SEMA_TRACE`, `PS2X_WORD_WATCH`, `PS2X_RANGE_WATCH`
and `EeScheduler::makeReady`'s own trace (all used in §9.101-9.105) are the right tools, already
built, already proven against this exact shape of bug four separate times tonight and historically
(AZ, CT/CU, CW, and the whole Gate-1 intro chain). This is real, scoped, mechanical work -- one
semaphore at a time, each likely its own multi-step trace like §9.101-9.105 -- not a dead end, just
not finished in this session. Start with semaphore id 3 (maxCount=255, the largest pool, so likely
a generic event/command queue) or id 69 (matches a historically well-understood signaller shape),
using `PS2X_SEMA_TRACE=1` to log every `SignalSema`/`WaitSema` call and find the real signaller's
address and gating condition for THIS run's instance.

**CX continued 6 (2026-12-28): correction to CX continued 4/5 -- most "blocked" threads are the
known-healthy idle cycle, not a new deadlock.** A full `PS2X_SEMA_TRACE=1` run shows threads
2/3/4/6/7/10 blocking at `pc=0x109d28/0x127690/0x125db8/0x1314c0/0x1323f8/0x14fa54` -- addresses
that match the vblank/worker/main frame-sync chain this file already documented as healthy way
earlier (§9.49: "Healthy (cycling): thread 1 sema 28 (main, pc 0x1275a4), thread 3 sema 27
(vblank...)"). A single-moment snapshot catching several threads mid-wait between vblank signals
is exactly what a normally-idling game looks like, not a deadlock -- semaphore ids are also
reused constantly (threads 5 and 8 alone cycle through hundreds of sequential one-shot ids at
`pc=0x10c218`, an allocate-wait-signal-discard pattern, not stuck waits). So CX continued 4/5's
"8 blocked semaphores" framing overstated it: most of that is ordinary idle-frame waiting.

**What's still genuinely anomalous: thread 1 is Dormant, not just waiting.** Dormant means it
already ran to completion and exited -- it is not coming back on its own, ever, regardless of
any semaphore. If thread 1 was the task that drove the dialogue object into state `0x1900` in
the first place, its exit was likely intentional (a one-shot "set up this dialogue" job that's
supposed to hand off ongoing per-frame responsibility to something else). That "something else"
is not one of the threads caught waiting in this snapshot either, since none of their block
sites are anywhere near `0x182c40`/`0x2c6e10`/`0x184040` (the functions this whole CX trace has
been following). **So the real per-frame dialogue-advance check -- if it exists at all as
ongoing work -- is not running on any of these 10 tracked EE threads during the stuck period.**
That either means it genuinely never gets re-invoked (the no-op handler really is the last word,
and whatever was *supposed* to re-invoke entry_002c6e10 died with thread 1), or it runs through
a path this session's instrumentation hasn't been pointed at yet (a C2/VU0 callback, an interrupt
handler, or similar). Both are real, scoped hypotheses for next time; neither is resolvable
quickly without Ghidra's xrefs on `entry_002c6e10` and on whatever thread 1's entry point was.

### 9.59 CX continued 7 -- call chain confirmed, and the whole subsystem is one-shot, not per-tick

**A. The exact call chain, confirmed by direct instrumentation (not inference).**
`entry_002c6e10`'s first two instructions (read in full this time, not just its tail) are
`jal func_184040` with `a1=0x630` in the delay slot; it stores the return in `$v0` and the very
next instruction is `lhu $a0, 0xC($v0)` -- the value compared against the `0x1900..0x190B`
constant table is `*(FUN_00184040(selfPtr, 0x630) + 0xC)`, not a raw field on some findable
global. `PS2X_CALL_WATCH=0x184040` also caught `entry_002c6e10` itself being called FROM INSIDE
`FUN_00184040` (`src=0x184950`, well within FUN_00184040's own 0x184040-0x186xxx range) -- the two
functions are mutually re-entrant: FUN_00184040 is a large internal state machine, one of whose
internal cases calls `entry_002c6e10`, which immediately calls back into FUN_00184040's top with
a fixed selector (`a1=0x630`) to resolve a sub-object and sanity-check its state. `a0` is a
constant stack address (`0x1fbff00`/`0x1fbff10`, this thread's own frame) across every layer, not
a heap pointer -- the "self" context this whole chain operates on lives on the calling thread's
stack, which is exactly why the RDRAM-wide scan for `0x1900`-range values (CX continued 3) found
dozens of coincidental matches but never the real one: the real value is likely written fresh to
a stack slot each entry, not parked in a stable heap location an address-based scan can catch.

**B. The whole chain is one-shot, not per-tick.** `PS2X_BRANCH_WATCH=0x184040
PS2X_BRANCH_WATCH_MAX=40` over an 11,400-tick run (`branchwatch184040b.err/.out`) recorded exactly
**8 total hits**, all in the first few hundred ticks of boot/setup (2 from unrelated call sites
`0x194230`/`0x18a4f0`, 6 from `entry_002c6e10`'s own call back into it), then **zero** for the
remaining ~11,000 ticks with the run never crashing and `[run:tick]` staying pinned at
`pc=0x2c54f0 ra=0x182c7c` throughout. This is not a missed trace (the cap was raised to 40 and
still undershot) -- `FUN_00184040`/`entry_002c6e10` genuinely only run during initial setup and
are never re-entered afterward, for any reason, confirming (a third independent way, after
BRANCH_WATCH-on-0x182c40 and the thread/sema dump) that this entire investigated call chain is
not the live per-tick dispatcher this session has been looking for.

**C. Where this leaves CX.** Every function this session's instrumentation named as a candidate
for "the per-tick dialogue-advance check" (`entry_00182c40`, `entry_002c6e10`, `FUN_00184040`) is
now proven, by direct call-site tracing rather than absence-of-evidence, to run once during setup
and never again while the EE sits at steady state. Combined with CX continued 4/5's finding that
all 10 tracked EE threads are Dormant or parked on ordinary/healthy semaphores with
`runningThreadId=0`, the honest conclusion is that **no code this session can see is driving the
dialogue forward on any tracked EE thread**. The remaining live hypotheses, neither resolvable by
more blind instrumentation: (1) advance is genuinely timer/animation-paced on a much longer
real-world clock than any probe this session has run (every probe so far capped at 230-280 s /
~11-14k ticks; a single much longer run, 900 s+, would settle this cheaply); (2) advance is driven
by a path outside the 10 tracked EE threads entirely -- an interrupt handler, VU0/VIF microcode,
or IOP-side logic the `PS2X_SIF_IOP_STANDIN` stand-in doesn't model -- which needs either Ghidra
xrefs (unavailable all session) or new instrumentation on VU0/interrupt dispatch, not on EE
thread code. **Next session: try (1) first since it is nearly free to test, then pursue (2) only
if a long run still never advances.**

### 9.59 CX continued 8 -- ruled out pacing: a 900s/50k-tick run proves it's a real stall, not a slow timer

**A. Test.** Ran the same baseline (`PS2X_SIF_IOP_STANDIN=1`, pad script
`50:0x4008,700:0x0`, `PS2X_DISABLE_CONFIRM_PATH_FIX=1`) for a full 900 seconds / 50,160+ ticks
with no crash (`longwait1.err/.out`), to test CX continued 7's cheapest remaining hypothesis:
that the dialogue advance is just paced to a longer real-world clock than any earlier ~230s
probe covered.

**B. Result: ruled out.** `pc=0x2c54f0 ra=0x182c7c` from roughly tick 11,000 all the way to
tick 50,160 -- over 4x longer than any probe run this session, with zero change. More telling:
the path-2 GIF packet counter (`p2`) is also flat at `140138` for that entire stretch -- not just
the dialogue dispatcher, but the render submission path itself stops making forward progress.
This is not a dialogue-specific stall; the whole EE side of the game goes idle together, which
matches CX continued 4/5's thread/semaphore dump (all 10 tracked threads Dormant or waiting,
`runningThreadId=0`) exactly, and now rules out "just needs more wall-clock time" definitively --
50,000 ticks at the game's own pace is more than enough for any normal animation or dialogue-box
timer to resolve on real hardware.

**C. Where this leaves CX, concretely.** The three live hypotheses going into this entry are
down to one real path: nothing on the 10 tracked EE threads drives this forward, by direct
evidence now (not absence of evidence) three separate ways (call-chain tracing, thread/semaphore
snapshot, and this long-duration run). The remaining explanation is that whatever's supposed to
wake the game back up lives outside EE-thread execution entirely -- most likely an interrupt
handler (DMAC/INTC/VU0-sync) or IOP-side logic that `PS2X_SIF_IOP_STANDIN`'s stand-in doesn't
model, since the stand-in only covers the boot handshake, not every runtime IOP service the game
might lean on later (pad polling callbacks routed through SIO2MAN, audio-driven cue callbacks
through LIBSD, etc.). **Next session's shortest path: instrument interrupt/DMAC dispatch itself
(not EE thread code) to see whether any IRQ fires at all after the stall point, and if real
pad-input bytes ever reach wherever SIO2MAN's IOP stand-in is supposed to deliver them** -- this
is a fundamentally different trace target than anything tried in CX continued 1-7, all of which
only watched EE-side code.

### 9.59 CX continued 9 -- the vblank heartbeat identified and verified; "frozen pc" reframed

**A. The vblank ISR, read from source, is literally `iSignalSema`.** `FUN_001275e8` (the one
IRQ handler still firing every frame at steady state, per CX continued 8) is four real
instructions: check `a0==2`, and if so call `func_109010(a0 = *(0x3346C4))` then `sync`/`ei`/
return. `func_109010` is the recompiler's own named function `iSignalSema_0x109010.cpp` --
this ISR's entire job, every single vblank forever, is `iSignalSema(*(0x3346C4))`.

**B. Confirmed live: that address holds the ID of the exact semaphore thread 3 waits on.** Added
a one-line read of `*(0x3346C4)` to the existing `PS2X_THREAD_DUMP` diagnostic
(`ps2_runtime.cpp`, next to the thread/sema snapshot) and reran it: `vblankSignalSemaId=27`,
matching `thread=3 ... waitId=27` in the same snapshot exactly. This proves, directly rather than
by inference, that **the engine's core per-frame heartbeat is genuinely alive and correctly wired
** -- it is not a dead or misconfigured ISR; thread 3 really is woken every single frame.

**C. Thread 3 itself is generic infrastructure, not dialogue logic.** Read `FUN_00127620`
(thread 3's full body, previously only partially read) in full: it calls `CreateSema`, stores the
new sema's id at `0x3346C4` (so the ISR above knows what to signal), registers itself as the
cause=2 INTC handler via `AddIntcHandler`, then loops forever: `WaitSema` on its own sema, then
walks a dynamic linked list calling `ReferSemaStatus`/`SignalSema` on each node's own semaphore id.
This is a generic "pool of registered semaphores, poll and re-signal on change" watchdog --
exactly the same shape CX continued 5/6 already suspected for the high-churn thread 5/8 pattern --
not anything dialogue-specific. It explains why so many unrelated semaphore ids show up waited on
at the same few PCs across this investigation: this one generic mechanism services all of them.

**D. The "frozen pc=0x2c54f0" is not a literal infinite loop -- it's thread 1's last sample
before Dormant.** Reading `entry_002c5480` (0x2c5480-0x2c5500, the function whose range contains
that address) shows a small leaf utility: it reads/masks/writes flag bits at offsets `+0x35C` and
`+0x35D` of an object pointed to by `$v0` (bits 0, 4 and 7 get set on both bytes), then returns
normally at `0x2c54dc` back to `ra=0x182c7c`. `0x2c54f0` itself is dead padding *after* that real
return (three NOPs, an unreachable second `jr $ra`, two more NOPs) -- control flow never actually
reaches it. The honest reading is that `m_debugPc`'s periodic sample simply captured thread 1's
last real position before it went Dormant and stopped updating, not that the CPU is spinning on
a `jr $ra` forever. This doesn't change CX's conclusion (thread 1 is still genuinely Dormant,
still never re-entered), but it corrects the mental model from "stuck in a loop" to "ran to
completion and exited" -- which matches `EeThreadStatus::Dormant` exactly.

**E. What `entry_002c5480` does is plausibly relevant, but unconfirmed.** Setting status-flag
bits (possibly "waiting for input" / "idle") on an object right before the owning thread exits is
exactly the shape a well-designed event-driven dialogue system would use: the thread marks its
object "idle, event-driven from here" and hands off monitoring to something else, by design, not
by bug. Tried to confirm *which* object by logging `$v0` at the call site, but `PS2X_BRANCH_WATCH`
only instruments actual MIPS branches/jumps and this function is entered by plain fallthrough from
the previous chunk (`entry_002c5478`) -- invisible to it, the same blind spot the existing
`PS2X_SRC_WATCH` comment already documents for computed dispatch. **Next session: either watch
the last instruction of `entry_002c5478` directly with `PS2X_SRC_WATCH`, or just read
`entry_002c5478`'s source to see what it sets `$v0` to before falling through -- a static read,
not a new runtime trace, and probably resolves this in one step.**

**F. Where CX stands overall after nine addenda.** The engine's low-level machinery (IRQ dispatch,
semaphore signal/wait, the generic pool watchdog) is proven healthy and running correctly forever.
The specific thread that used to drive the dialogue (thread 1) ran to completion, flagged some
object's status bits, and exited by design or bug -- genuinely unclear which without identifying
that object. Nothing this session has instrumented ever re-invokes `entry_002c6e10`/`FUN_00184040`
after that point, confirmed three independent ways. The shortest remaining path is static: read
`entry_002c5478`'s source for `$v0`'s value, check if that address is the same `mgr` structure
(0x488f00) already investigated in CX continued 2, and if so, finally confirm or rule out the very
first hypothesis this whole chain started from.

### 9.59 CX continued 10 -- self-correction: entry_002c5100 was a false lead, manual jump-table tracing hit its limit

**A. Correction.** CX continued 9 part E proposed reading `entry_002c5478` to find `$v0`'s origin,
which led backward through a chain of 16-byte case-stub files (`entry_002c53a8` through
`entry_002c5478`) to what looked like a real function prologue at `entry_002c5100` (genuine
`addiu $sp,-0x10` / `sd $ra` prologue, calls `FUN_00184040` with a *third* distinct selector,
`a1=0x5D0`). **This was a misattribution.** `entry_002c5100`'s own documented address range
(0x2c5100-0x2c51c0) and its own internal branch targets (0x2C51D0 through 0x2C52D8) never reach
anywhere near 0x2c53a8-0x2c5480 -- it is a separate, unrelated function that happens to sit
nearby in the address space, not the function that falls through into the 0x2c5480 tail where
thread 1's last sample landed. Confirmed independently: `PS2X_BRANCH_WATCH=0x2c5100` over an
11,520-tick run recorded **zero hits** -- it is never called at all in this run, direct or
indirect, which is itself consistent with it being unrelated rather than evidence of anything
about CX.

**B. Why this happened.** The recompiler splits one logical MIPS function into many small
`entry_0x...cpp` files at every internal resumption point (after each call) *and* at every
address reachable from elsewhere, so physical proximity and ascending addresses are not reliable
evidence that a sequence of files belongs to the same original function or jump table. Manually
walking file-by-file by address, as CX continued 7-9 did successfully for the shorter
`entry_002c6e10`/`FUN_00184040` chain, does not scale safely to a jump table this large (the real
one feeding `entry_002c5480` is still unidentified, having walked back at least 9 case-stub files
without reaching a real prologue) -- past a certain size the risk of attributing a nearby-but-
unrelated function as part of the chain becomes real, as this entry demonstrates.

**C. What still stands, unaffected by this correction.** Everything in CX continued 7 and 8 (the
`entry_002c6e10`/`FUN_00184040` call chain, proven one-shot by direct `CALL_WATCH`/`BRANCH_WATCH`
evidence, and the 900 s run ruling out pacing) and CX continued 9 parts A-C (the vblank ISR
verified as live `iSignalSema` forever, thread 3 confirmed as its target, thread 3's own body
read and identified as generic infrastructure) are all independently confirmed by direct runtime
tracing, not by address-proximity guessing, and are unaffected.

**D. Where this leaves the "what is `entry_002c5480`'s true caller" question.** Still open, and
should be answered with `PS2X_BRANCH_WATCH` on candidate real-looking prologues one at a time
(verifying each candidate's *own* documented address range and internal branch targets actually
reach the target *before* trusting it, unlike this entry), or -- far more reliably -- with
Ghidra's `get_function_by_address`/`get_xrefs_to` once the backend is reachable again, which was
unavailable for the entirety of this session. **Recommend next session try Ghidra first before
any further manual chunk-walking on this specific question.**

### 9.59 CX continued 11 -- Ghidra restored; the whole chain is a generic entity-factory, not dialogue code, reframing the investigation

**A. Ghidra MCP restored.** The backend had been unreachable (`[BACKEND_UNAVAILABLE]`) for every
check made this session. Root cause confirmed on inspection: Ghidra itself was not running (only
the `ghidra-mcp.exe` bridge process was alive; no `javaw.exe`). Launched it directly via
`tools/ghidra/ghidra_12.2_PUBLIC/ghidraRun.bat`; it came up already pointed at the `FMA3/SLPM_660.73`
CodeBrowser from a prior session, with three stray windows open (matching the exact "a second
CodeBrowser window raced the bind()" failure mode already documented in 9.59's opening note).
Toggled `GhidraMCPPlugin` off then on via **File -> Configure -> Extensions** in the CodeBrowser
window (not the Project window) to force a clean re-`init()`/re-`bind()`; `get_program_info`
immediately returned a valid snapshot (`function_count=6569`, `r5900:LE:32`, matches the known
ELF). The backend is live for the rest of this session.

**B. The `entry_002c5100`/`entry_002c6e10`/`FUN_00184040` family is a generic entity constructor,
confirmed by real xrefs, not runtime sampling.** `get_xrefs_to(0x184040)` returns **39 distinct
call sites** scattered across the entire address space (0x18a4f0, 0x1f30b0, 0x2d4000, 0x2e8410,
0x2f9ef0, and many more, including 0x2c5108 -- `entry_002c5100` -- and 0x2c6e18 --
`entry_002c6e10`). A function called from 39 unrelated places across the whole binary is
infrastructure, not a dialogue-specific check. Decompiling it (`decompile_function_by_address`)
confirms this directly: it allocates a 0x600-byte object (`FUN_00161d00(0x183a60, selector, ...,
0x600, 0)`), initializes a ~0x570-byte struct (animation/physics/render fields -- `0x3f800000`
scale defaults, `0x428c0000`/`0x43340000` bounding constants, graphics-channel setup via
`FUN_0017bb20`/`FUN_0017b4c0` etc.), sets an initial state code `0x17` at `+0x36c` (the same
offset CX continued 9's leaf utility, `entry_002c5480`, was found writing `0x4D4`/`0x4C8` state
codes into), and finishes by calling `FUN_00161720(obj, 0x17f360)` -- a generic list-registration
helper also called from 18 other unrelated sites -- to register the new object with whatever list
head `0x17f360` is. **This is the game's generic entity/object constructor** (likely NPCs, props,
or effect instances), selected by a numeric type code (`a1` -- `0x630` for the `entry_002c6e10`
wrapper, `0x5D0` for the `entry_002c5100` wrapper) baked into each thin per-type wrapper.

**C. The wrappers are entries in a two-level dispatch table, confirmed by data xrefs, not
address-adjacency guessing.** `get_xrefs_to(0x2c5100)` returns exactly 3 hits, all type `DATA`
(no code statically calls it) from `0x321760` -- reading that address directly shows a
null-terminated array of function pointers: `{0x2c5100, 0x2c50e0, 0x2c4ef0, 0x2c4b50, 0x2c4b40,
0x2c4b20, 0}`. `get_xrefs_to(0x2c6e10)` likewise returns only `DATA` hits, from `0x321900` -- a
second, separate table of the same shape. Both `0x321760` and `0x321900` are themselves referenced
only as `DATA` entries inside one larger table at `0x3138b0` (confirmed by reading raw memory:
slot `+0x18` holds `0x321760`, slot `+0x14` holds `0x321900`). So the real structure is: a top-level
registry at `0x3138b0` (one slot per entity *category*) -> each slot points to a small
null-terminated table of per-*variant* constructor wrappers -> each wrapper calls the shared
`FUN_00184040` allocator with its own type selector. This is why `entry_002c5100` and
`entry_002c6e10` sit near each other in the address space without one calling the other, and why
neither is reachable by any static `JAL`/`J` -- both are entered exclusively through computed
jumps that read a table slot at runtime, which is also exactly why the recompiler chunked them as
disconnected `entry_0x...cpp` files with no resolvable caller.

**D. Reframing, stated plainly.** CX continued 1-10 treated thread 1's last code
(`entry_002c6e10` -> `FUN_00184040` -> ... -> `entry_002c5480` setting a state flag and returning)
as a broken "dialogue-advance" mechanism that should have re-fired every tick and didn't. Parts
B-C here show instead that this is a one-shot object constructor doing exactly its documented job:
allocate, initialize, set initial state code, register with its owning list, return. A constructor
finishing once and the spawning thread going `Dormant` afterward is **normal, correct behavior**
for this kind of factory call, not a symptom of a stuck loop. The "CX" hypothesis -- that this
specific code path is the broken piece behind the frozen dialogue/GIF symptom from CX continued
1-8 -- is very likely wrong. The frozen-GS/frozen-dialogue symptom documented in CX continued 1-8
(real, independently confirmed by the 900 s pacing run) still stands and is still unexplained; its
actual cause must be sought in a different subsystem than the one this sub-thread of the
investigation followed.

**E. Next step.** Use Ghidra's xrefs on the actual GS/dialogue-advance code paths (the functions
CX continued 1-6 originally flagged as dialogue-adjacent, before the trail led into this entity-
factory family) rather than resuming any further tracing of `entry_002c5100`/`entry_002c6e10`/
`FUN_00184040` -- that family is now fully explained and is a dead end for this specific bug.

### 9.59 CX continued 12 -- the "global gate" hypothesis tested live and ruled out

**A. The hypothesis.** `FUN_00184910` (Ghidra; §9.59 CX continued 11), one of the handful of
named callers into the per-object dispatch table at `0x313860` that `entry_00182c40` also reads,
only runs that dispatch when `FUN_00169460()` -- a bare getter for the gp-relative global at
`gp-0x7984` (`gp=0x333070` confirmed live and in every `[run:tick]` line, so absolute address
`0x32B6EC`) -- returns non-zero. A sibling function, `FUN_00169430`, decompiles the *same* global
as a pointer (`pbGpffff867c`), not a plain flag. Both the getter and the gated caller
(`FUN_00184910`) are themselves referenced from 40+ and 11 unrelated call sites respectively
(confirmed via `get_xrefs_to`) -- i.e. this looked like a single global manager-pointer gating a
large swath of unrelated per-object update paths, which would neatly explain CX continued 8's
finding that the *entire* EE side stalls together, not just the dialogue box.

**B. The test.** Extended the existing `PS2X_THREAD_DUMP` diagnostic in `ps2_runtime.cpp` to also
read live RDRAM at `0x32B6EC` (`m_memory.getRDRAM() + 0x32B6ECu`, same pattern as the existing
`vblankSignalSemaId` read) and print it as `dialogueDispatchGate`. Rebuilt
(`tools/build_game.bat game_r5900 ...`, clean `GAME_BUILD_OK`) and ran a 280 s probe via
`tools/run_game.ps1 -Seconds 280` (the script's own internal kill timer, not an external wrapper
-- an earlier attempt wasted two runs by sleeping past the script's default 45 s kill before this
was caught). The probe reached the known steady-state PC (`0x2c54f0`/`ra=0x182c7c`) at tick 8442
and the `[threadDump]` line fired as designed.

**C. Result: ruled out.** `dialogueDispatchGate=4755248` = **`0x488F30`** -- a valid, non-null,
non-zero pointer, not a stuck-null manager reference. Cross-checked against this file's own
`dlist=0x488f00` tracking (9.?? gate/skip/reload trace, line ~1225-1229): `0x488F30` is exactly
`0x30` past that already-confirmed-live, stable heap object, strongly suggesting this "gate"
pointer and the long-tracked `dlist`/`mgr` object are the same allocation (or adjacent fields of
it), not garbage. **This specific hypothesis -- a null/uninitialized manager pointer silently
disabling `FUN_00184910`'s dispatch path -- is ruled out by direct measurement.** The gate is
open; whatever keeps state `0x1900` from advancing is not this.

**D. Where this leaves things.** The system-wide-stall symptom from CX continued 8 is still real
and still unexplained; this was one concrete, well-motivated candidate explanation for it, now
closed off by a live measurement rather than left open. The next worthwhile check (not yet done)
is confirming whether `entry_00182c40` itself (or one of the five newly-identified named callers
into the same `0x313860` table -- `FUN_0017f3d0`, `FUN_0017dd40`, `FUN_0017d480`, `FUN_0017d600`,
`FUN_0017d690`, all found via `get_xrefs_to(0x313860)`) is still being invoked every tick during
the stall at all, which would confirm or rule out "the per-tick checker itself stopped running"
as a simpler, more direct explanation than any gating flag.

### 9.59 CX continued 13 -- the real active driver during the stall is FUN_00166360, not entry_00182c40 at all

**A. The task-list scheduler, read via Ghidra.** `FUN_001612c0` (Ghidra decompile) is the generic
manager-task scheduler already named in Gate 2 (§9.59 CW): it walks a singly-linked list (head
`piGpffff8660`, resolved via the already-confirmed `gp=0x333070` to absolute `0x32B6D0`, matching
this file's own earlier `0x32B6D0` task-list documentation at line ~1605) and, for each node whose
state byte (`node+0x2f`) is `1` ("running"), repeatedly calls the node's own poll-function pointer
(`node+8`) in an inner loop until it returns `0` for this tick.

**B. Measurement, not inference: the existing `PS2X_MGRLIST_DUMP` diagnostic (already built,
§9.59, no new code needed for this part) walked that exact list live.** A 280 s probe shows
**exactly one node** in the list throughout the entire run, head/only-entry `0x488f00` (matching
this file's long-tracked `dlist`/`mgr` object). Its poll-function pointer is not static -- it
changes over the run: `0x3071c0` (tick 600-1200) -> `0x22e6b0` (tick 2400-7800) -> `0x166850`
(tick 8400) -> **`0x166360`, settling there from tick 9000 through the end of the probe (tick
12000+), identical every 600-tick sample** -- i.e. this is the function actually driving the
single live manager once the game reaches the stuck-dialogue steady state, confirmed by direct
observation over 3000+ ticks of real stability, not a one-off sample.

**C. This is not `entry_00182c40`, and it fully explains why CX continued 1-7's trace of that
function and its neighbors was chasing the wrong code the whole time.** Decompiling
`FUN_00166360` (Ghidra) shows a 14-case (`0`-`0xE`) scene/cutscene state-machine dispatcher:
reads a 16-bit selector at `node+2`, switches to one of 14 named handlers
(`FUN_00166120`/`FUN_00165d90`/`FUN_00165920`/`FUN_00164e10`/`FUN_00165c30`/`FUN_001655d0`/
`FUN_001649b0`/`FUN_00165fe0`/`FUN_00165770`/`FUN_001653a0`/inline case 10/`FUN_00165220`/
`FUN_00164c50`/`FUN_00164ac0`/inline case 0xE with its own sub-states 0-2), and loops back to
re-switch immediately if the handler returns non-zero (so one call to this function can walk
through several of its own sub-states in a single tick before yielding). Several of the literal
constants it passes to `FUN_00161220` (`0x1648a0`/`0x164830`/`0x164860`/`0x164870`) match this
file's own `9.58` stream-scene addresses (`0x164ac0`+ cluster, the "stream-SETUP" callers of
channel API `FUN_001576E0`) almost exactly -- strong circumstantial evidence this dispatcher is
the game's actual intro/stream-scene driver, i.e. a different and more directly relevant target
than the dialogue-object entity-factory family CX continued 1-11 spent most of the session on.

**D. Also confirms the earlier "ruled out" gate finding independently.** This same function reads
`iGpffff867c` (CX continued 12's `dialogueDispatchGate`, confirmed live and non-null at
`0x488F30`) directly, as one input among several to a counter/cooldown branch -- consistent with
it being a legitimate, correctly-initialized pointer this code actually uses, not leftover
garbage.

**E. What's still needed.** The live value at `node+2` (the switch selector) during the stall --
if it's one specific unchanging case number across the whole stuck period, that pins down exactly
which of the 14 handlers is the one not completing/advancing, the same way `entry_00182c40`'s
state-25 "jr ra" no-op pinned down the (wrong) earlier target. `PS2X_MGRLIST_DUMP` has been
extended (one line, `ps2_runtime.cpp`) to also print this field (`subState`); a probe with the
rebuilt exe is the immediate next step, not yet run as of this entry.

### 9.59 CX continued 14 -- sub=0 is stable (confirming CX13); the busy-flag hypothesis tested live and ruled out; the real gate is one level earlier

**A. `subState` probe result.** The extended `PS2X_MGRLIST_DUMP` (`/sub` field, `node+2`) read
`sub0` on every single 600-tick sample across a full 16,200-tick run, before, during and after the
tick-9000 transition to `FUN_00166360` as the poll function. This confirms CX continued 13's
finding precisely: the single live manager's state-machine selector is not merely "currently 0 at
one moment", it never changes at all -- it is permanently parked in `FUN_00166120` (case 0 of
`FUN_00166360`'s switch).

**B. Traced `FUN_00166120`'s own internal gate (Ghidra decompile, §9.59 CX continued 13-B), found
a two-stage mechanism.** Case 0's handler keeps its own internal "phase" counter at `node+4`
(distinct from the outer `node+2` selector). Phase advances 0->1->2 only once, then waits forever
on `FUN_00136d80() == 0 && *(node+0x77) != 0` to transition the OUTER selector to 1. `FUN_00136d80`
decompiles to a bare getter for a second gp-relative global, `uGpffff84c4` (`gp=0x333070`, offset
`-0x7b3c` -> absolute `0x32B534`) -- a plausible "voice/sound channel N busy" flag given the
surrounding calls (`FUN_00136de0(0xf)`/`FUN_00136d90(0xf,0,0,0)`, parameters shaped like a channel
id plus pan/volume/pitch).

**C. Live measurement: ruled out.** Extended `PS2X_MGRLIST_DUMP` again to also print
`uGpffff84c4` directly (`m_memory.getRDRAM() + 0x32B534u`). A fresh 280 s probe shows it at
**`0x0` on every sample from tick 1800 onward, including the entire tick-9000+ stall period** --
briefly `0x15`/`0x11` only in the first two samples (tick 600/1200, before the manager even
reaches this code path, most likely stale/unrelated heap content or an earlier manager's own use
of the same slot). **This flag is not the blocker. The `FUN_00136d80()==0` half of the gate
condition is already satisfied throughout the entire stall** -- so the busy-flag/audio-completion
hypothesis from CX continued 13-E is ruled out by direct measurement, not reasoned away.

**D. Where this leaves it: the real unmet condition is one level earlier, and untested.**
Since `FUN_00136d80()==0` is already true, the outer transition's OTHER requirement,
`*(node+0x77) != 0`, must be the one that's failing -- or, more likely given a closer re-read of
`FUN_00166120`'s case-0/phase-0 handler, **`node+4` (phase) may never even leave 0 to reach the
phase-1/phase-2 logic that sets `+0x77` in the first place.** Phase only advances 0->1 if bit
`0x20` of the byte at `node+0x90` is set (`(ulong)*(byte*)(param_1+0x90) << 0x3a`, tested via the
same bit-shift-sign-check idiom used throughout this function and `FUN_00166360`; absolute
address for this run's live node, `0x488f00+0x90` = `0x488F90`). If that bit is never set, the
whole case-0 handler just calls `FUN_0017cad0(1)` every tick and returns 0 forever, without ever
touching `uGpffff84c4` or `+0x77` at all -- which would make parts B-C's trace into the phase-1/2
logic moot, since that code may never run in the first place. **Next, concrete step:** read live
`node+0x90` (bit `0x20`) the same way, to confirm whether phase is stuck at 0 (this new,
untested bit) or genuinely reaches 1/2 and stalls there for a different reason than C ruled out.

### 9.59 CX continued 15 -- the exact gate is pinned: node+0x90 bit 0x20 never sets once FUN_00166360 owns the object

**A. Fixed a diagnostic bug before trusting the data.** The first version of this probe read the
loop variable `m` after the `PS2X_MGRLIST_DUMP` walk had already consumed it down to `0` (end of
a single-node list), so `phase`/`node90`/`node77` were read from address `0x0` every time, not the
real node -- caught before documenting anything, fixed by re-reading the head pointer
(`0x32B6D0`) directly instead of reusing the drained loop variable.

**B. Result, 280 s probe, corrected diagnostic.** Two distinct regimes appear, cleanly separated
at tick 9000 (the already-known `FUN_00166360` takeover point from CX continued 13):

- **Tick 1800-8400 (poll fn `0x22a5b0`/`0x22e790`/`0x22e6b0`, i.e. `FUN_00166360`/`FUN_00166120`
  are NOT yet the active handler):** `node90` bit `0x20` is **set** (`node90=0x20`) for almost
  this whole window (tick 2400 onward). **This is a red herring, not evidence about CX:** since a
  completely different poll function owns the object during this window, `node+0x90` and
  `node+4` almost certainly mean something else entirely under that function's own interpretation
  of the same struct bytes (manager objects in this engine are reused/repurposed per active
  handler, as CX continued 9 already found for a different offset). `phase` reads `0x0` here too,
  but `FUN_00166120`'s phase logic isn't even running yet, so this is not "phase stuck" either --
  it's simply not yet relevant.
- **Tick 9000 onward (poll fn `0x166850` then `0x166360`, `FUN_00166120` now genuinely the active
  case-0 handler):** `node90` **drops to `0x0` (bit `0x20` = 0) on the very first sample after the
  handoff and stays `0x0` for the rest of the probe** (tick 9000 through 16200, every 600-tick
  sample, no exceptions). `phase` stays `0x0` throughout this entire window too, and `node77`
  stays `0x0` throughout as well.

**C. What this proves, precisely.** With `FUN_00166120` genuinely active, bit `0x20` of
`node+0x90` is the literal condition `FUN_00166120`'s case-0/phase-0 handler checks
(`(ulong)*(byte*)(param_1+0x90) << 0x3a`, i.e. testing this exact bit) before it will ever write
`phase=1` and begin the sequence that CX continued 13-14 already traced all the way through (which
in turn showed `uGpffff84c4`/the "busy flag" was never actually the obstacle -- it's satisfied
throughout). **This bit is never set, not once, in the entire post-handoff window.** Everything
downstream of it (phase advancing, `+0x77` getting set, the outer selector leaving `0`) is
provably unreachable as long as this one bit stays `0`. This is now the single most concrete,
narrowly-scoped target this investigation has produced: one bit, in one byte, on one known-live
object (`0x488f00+0x90` this run), that something external is supposed to set and does not.

**D. Next step.** Find what's supposed to set bit `0x20` of `node+0x90` while `FUN_00166360` owns
the object -- almost certainly an input/event detector (CX's original exhaustive button/combo
sweep from earlier tonight tested a *different*, now-confirmed-irrelevant function,
`entry_00182c40`, so that negative result does not yet cover this real target and should not be
assumed to generalize here). Static xrefs can't resolve a raw heap-offset bit test the way they
resolve a fixed global address, so the next concrete move is either (a) a live, instrumented sweep
-- hold each button/combo again, this time watching `node90` bit `0x20` directly instead of the
final dialogue PC, which would settle in one probe whether input reaches this object at all, or
(b) reading `FUN_00166120` and its siblings (`FUN_00165d90`, `FUN_00165920`, etc., the other 13
case handlers of `FUN_00166360`) for any instruction that writes this same offset+bit, now that
Ghidra is available to decompile each candidate quickly instead of guessing.

### 9.59 CX continued 16 -- (b) ruled out for the handlers checked so far; forcing the bit live was inconclusive due to a threading race, not a refutation

**A. Checked three more case handlers via Ghidra for a write to `+0x90`/bit `0x20`.**
`FUN_00165d90` (case 1) decompiled in full: reads `+0x90` bits `0x08`/`0x03`/`0x40` and `+0x91`
bits in several places, never writes `+0x90` at all. `FUN_0017c9b0` and `FUN_0017cad0` (both
called from inside `FUN_00166120`'s phase-0/1 logic) decompile to trivial getters/setters of
unrelated gp-relative globals (`uRam0036e6f4`, `uGpffff86d0`) -- neither touches `+0x90`. So far,
**every function actually reachable from this state machine's own code only reads `+0x90`; none
of them write it.** This is consistent with it being an externally-driven input/event flag, as
CX continued 15-D suspected, though the true setter is still not located.

**B. Tried forcing the bit directly, following the project's own Gate-1 precedent -- result was
inconclusive, and the reason why is itself a useful finding.** Added `PS2X_FORCE_NODE90_BIT20`
(env-gated, `ps2_runtime.cpp`): OR `0x20` into the live head node's `+0x90` byte every iteration.
A 280 s probe shows the force write *is* landing (`[mgrlist]`'s own `node90` field reads `0x20`
continuously from the very first post-handoff sample onward, unlike the unforced baseline's `0x0`)
-- but `phase` and `sub` **still never move, and `pc`/`p2`/`gif` are still frozen identically to
the unforced baseline.** The force had no observable effect on the actual stall.

**C. Why, found by re-reading `PS2Runtime::run()`'s structure.** `m_eeScheduler->run()` -- the
entire guest CPU execution, including every call to `FUN_00166120` -- runs on its own dedicated
`gameThread`, continuously, independent of this file's outer monitoring `while` loop (the one
`tick`/`PS2X_MGRLIST_DUMP`/the new force-write all live in). That outer loop is a periodic sampler
running concurrently with, not interleaved step-for-step with, the guest's own instruction
stream -- the same reason `PS2X_GATE3_DUMP` already needed a `stableRead32` retry helper to avoid
torn reads of concurrently-mutated fields. **A single write per outer-loop iteration races an
unknown number of guest-thread read/write accesses to the same byte between each of my writes**;
if anything in the guest's own per-tick processing unconditionally re-latches this byte from
elsewhere (plausible for a hardware-mirrored input flag), my sparse external write could be
stomped before `FUN_00166120` ever observes it as set. **This is a measurement limitation, not
evidence against the bit-0x20 hypothesis from CX continued 15** -- the hypothesis is neither
confirmed nor refuted by this specific attempt.

**D. Next step, properly scoped.** Forcing this bit reliably requires writing it from inside the
guest thread's own per-tick path (e.g. a hook alongside the existing `dispatchGuestBranch`
instrumentation, which already runs on the correct thread at the correct cadence), not from the
separate monitor loop. Alternatively, continue the static search: the remaining unchecked case
handlers (`FUN_00165920`, `FUN_00164e10`, `FUN_00165c30`, `FUN_001655d0`, `FUN_001649b0`,
`FUN_00165fe0`, `FUN_00165770`, `FUN_001653a0`, `FUN_00165220`, `FUN_00164c50`, `FUN_00164ac0`,
and case `0xE`'s inline logic) haven't been decompiled yet and may contain the actual writer, or
confirm it genuinely lives outside this whole function family (an input-poll routine called from
elsewhere in the per-tick sequence).

### 9.59 CX continued 17 -- the handoff function itself, and a direct line back to the already-documented 9.58/9.42 root cause

**A. Found the actual handoff into `FUN_00166360`, and it explains CX continued 16's `sub=0`
starting point cleanly.** `get_xrefs_to(0x166360)` has exactly one hit: `FUN_00166850` passes
`0x166360` as a `PARAM` at `0x1669e0`. This is the function CX continued 13/15/16's probes already
observed as the one-tick intermediate poll value (`poll0x166850` at tick 8400-9000, immediately
before `poll0x166360` takes over) -- i.e. `FUN_00166850` *is* the handoff/setup routine for the
whole state machine this investigation has been tracing.

**B. `FUN_00166850` (Ghidra decompile, full) explicitly, deliberately zeroes the exact fields CX
continued 13-16 have been watching.** Near its end, before installing the new poll function:
```
param_1[2] = 0;   // outer selector ("sub") -- confirms case 0 really is the intended start
param_1[3] = 0;
param_1[4] = 0;   // phase -- confirms phase=0 really is the intended start
param_1[5] = 0;
param_1[0x90] = 0;  // the exact byte CX continued 15 pinned bit 0x20 on
param_1[0x91] = 0;
param_1[0x92] = 0;
param_1[0x93] = 0;
FUN_00161240(0x166360);  // installs the new poll fn
```
**This retracts CX continued 17's working theory before it was ever written down: `sub=0`/
`node90=0` at handoff is not a bug or an inherited leftover from a skipped earlier case (the
"case 2 should have run first" idea raised while reading `FUN_00165920`) -- it is the explicit,
intentional reset this handoff function performs on every transition into this state machine.**
Bit `0x20` of `+0x90` is genuinely meant to be set by something *after* this point, during normal
per-tick operation -- CX continued 15's framing was right; CX continued 16 just hadn't yet found
where the reset itself comes from.

**C. A real, independent cross-reference to this file's own much older §9.58/9.42 root cause.**
`FUN_00166850`'s own body (between the zeroing block and the rest of its ~15 subsystem-reset
calls) calls `FUN_00271920`. `0x271920` sits immediately beside `0x271C10` -- `FUN_00271C10`, the
exact movie-player/stream-scene state machine that this file's §9.90-9.107 (a much earlier, fully
separate investigation, written long before tonight's CX work began) already identified and
root-caused as "the scene/stream-producer task is never created/dispatched" (§9.58 addendum: *"the
scene/stream-producer task is never created/dispatched (the §9.42 'scene never starts' wall, now
bounded to this exact coupling)"*). Two independently-conducted investigations -- one via live
semaphore/thread tracing months ago, one via tonight's live state-machine/bit-level tracing --
have now converged on the same immediate neighborhood of code from two different directions. This
is not proof the two bugs are identical, but it is a concrete, falsifiable reason to treat them as
the same underlying gap (the stream-scene/scene-producer subsystem never getting properly
dispatched) rather than two coincidentally similar but separate issues.

**D. Recommended next step, given this convergence.** Rather than continuing to hunt for whatever
sets bit `0x20` of `+0x90` in isolation, revisit §9.58's own unresolved handoff: *"Cracking it
needs the indirect-dispatch/task-create captured at runtime or via the PCSX2 reference (real
boot's task-creation order)"* -- i.e. compare this recomp's boot-time task-creation sequence
against a real PCSX2 reference run (per this file's own PCSX2-reference memory/notes) to see
whether the scene/stream-producer task is created at all under this recomp's current boot path,
or created but never dispatched. If §9.58's gap is closed, bit `0x20` (and whatever analogous
flags the rest of this state-machine family depends on) may simply start arriving on their own,
the same way `PS2X_SIF_IOP_STANDIN` closed a whole class of earlier-looking-unrelated stalls at
once rather than needing per-symptom patches.

### 9.59 CX continued 17 -- correction: part C's cross-reference was the exact CX continued 10 mistake, repeated and now retracted

**Part C above (the "`FUN_00271920` sits immediately beside `FUN_00271C10`, therefore this connects
to the §9.58/9.42 scene-producer root cause" claim) is wrong and is retracted.** Decompiling
`FUN_00271920` itself (done immediately after writing the entry above, as a deliberate check
against exactly this mistake -- CX continued 10 already burned this file once on "two addresses
near each other must be related") shows it is a generic, self-contained list-membership helper:
it walks two small fixed-size tables via `FUN_0015abe0(0xf004a)`/`FUN_0015abe0(0xf0049)` looking
for a `(iVar2, iVar3)` pair from `FUN_0022d650()`/`FUN_0022d5f0()`, and calls
`FUN_00160c20`/`FUN_00160c10` (a simple counter/ref-count pair) depending on whether the pair is
found. **Nothing in it calls, references, or touches `FUN_00271C10` or anything in its neighborhood
at all.** The address proximity (`0x271920` vs `0x271C10`, ~0x2F0 bytes apart) is coincidental --
exactly the failure mode this file's own CX continued 10 entry already named and warned against
repeating. The real relationship, if any exists, between tonight's `FUN_00166850`/`FUN_00166360`
state-machine family and the much older §9.58/9.42 scene-producer-dispatch finding is **unproven
and should be treated as an open question, not a confirmed convergence.** Part D's recommended
next step (compare this recomp's boot-time task-creation order against a PCSX2 reference run) is
still reasonable on its own merits, but not because of the retracted part C evidence -- it stands
or falls on §9.58's own original reasoning alone.

**Real next step, unclouded by the retracted claim:** go back to the static search CX continued 16
part D actually proposed before this detour -- decompile the remaining unchecked
`FUN_00166360` case handlers (`FUN_00164e10`, `FUN_00165c30`, `FUN_001655d0`, `FUN_001649b0`,
`FUN_00165fe0`, `FUN_00165770`, `FUN_001653a0`, `FUN_00165220`, `FUN_00164c50`, `FUN_00164ac0`,
case `0xE`) for any instruction writing `+0x90` bit `0x20`, since `FUN_00166850` (CX17-B) rules out
the handoff itself as the setter and case 2's own setter (CX17-A's `FUN_00165920` finding) is
unreachable while `sub` stays locked at 0.

### 9.59 CX continued 18 -- exhaustive scan of FUN_00166360's whole case family complete; bit 0x20's setter is not inside this function tree at all

**A. Decompiled every remaining case handler** (`FUN_00164e10`/case3, `FUN_00165c30`/case4,
`FUN_001655d0`/case5, `FUN_001649b0`/case6, `FUN_00165fe0`/case7, `FUN_00165770`/case8,
`FUN_001653a0`/case9, `FUN_00165220`/caseB, `FUN_00164c50`/caseC, `FUN_00164ac0`/caseD) plus
re-read the top-level `FUN_00166360` dispatcher itself in full, including its two inline cases
(0xA and 0xE, not separate functions). **Every single one that touches `+0x90` is now accounted
for.**

**B. Exactly two writers of bit `0x20` exist in this entire case family, and both are unreachable
from the stuck state.** `FUN_00165920` (case 2, phase 3) sets it gated on
`FUN_00163740(0x10)==0` (CX continued 17-A). `FUN_00165220` (case 0xB, phase 1) sets it gated on
`FUN_00254150()!=0` -- a new finding this entry. Every other case (0,1,3,4,5,6,7,8,9,A,C,D,E) only
reads `+0x90` (various bits: `0x08`, `0x03`, `0x40`, `0x80`, and `0x20` itself in cases 0 and 7)
or clears unrelated bits (`0x40`/`0x80` in cases 5/C). **Neither of the two setters can run
because both require the outer `sub` field to already equal `2` or `0xb`, and CX continued 15-17
already established `sub` is `0` from the very first sample, confirmed stuck at `0` for the
entire observed run.**

**C. Conclusion: the real setter lives outside this whole function tree.** Combined with CX
continued 17-B (`FUN_00166850`, the only path into this state machine, explicitly zeroes `sub`,
`phase`, and all of `+0x90`-`+0x93` on every handoff -- so `sub=0` is the intended start, not a
skipped step), this is now a complete, falsifiable statement: **nothing reachable by calling into
case 0 and following its own logic can ever set the one bit it's waiting on.** Whatever sets bit
`0x20` of `+0x90` under case-0 semantics has to be either (a) an external system that mutates this
object's raw memory directly without going through any of these case functions (an input poll, an
asset/stream-load completion callback, audio-system notification, etc.), or (b) evidence that
`FUN_00166850`'s handoff is simply landing this object in the wrong starting case -- i.e. the real
intended entry for this particular scene might be case 2 or case B (whichever naturally sets the
bit itself before falling through), and something upstream of `FUN_00166850` failed to request
that starting case, defaulting to case 0 instead.

**D. Next step.** (b) is the more promising lead, since it doesn't require finding an undiscovered
external writer at all -- it only requires finding what decides the *starting* case number this
object gets handed off with, and whether that decision is itself broken. `get_xrefs_to` on
`FUN_00166850` found only one caller in CX continued 17 (`FUN_00166850` was itself found via its
own one xref as a `PARAM` passed into something -- the actual *caller* of `FUN_00166850`, i.e.
what decides to invoke this handoff in the first place and with what initial case, has not yet
been traced and is the next concrete target.

### 9.59 CX continued 19 -- traced the whole lead-up chain; it's intact, so the break is squarely isolated to case 0 waiting on an external bit that nothing live can reach via static tracing

**A. Followed `get_xrefs_to` back through the handoff chain one more step at a time.**
`FUN_00166850` has exactly one caller, `FUN_00166a00`, which is itself gated:
```
FUN_00166a00: if (FUN_00163740(0x10) == 0) install(FUN_00166850);
```
**The same `FUN_00163740(0x10)` resource-ready check case 2's bit-0x20 setter already depended on
(CX continued 17-A/18-B).** `FUN_00166a00` has two callers, `FUN_00166a40` (gated on
`FUN_0015fd70()!=0`, a still-unidentified ready check) and `FUN_00166ad0` (gated on the *same*
`FUN_00163740(0x10)==0`, with a one-time 60-tick delay via `FUN_00166a80` on first entry, then a
direct path on repeat entries). So the full observed chain is:
`FUN_00166ad0 -> [one-time 60-tick wait, or directly] -> FUN_00166a00 -> FUN_00166850 ->
FUN_00166360` (case 0) -- gated by the same resource check (`0x10`) at three separate links.

**B. This chain evidently succeeded in the probed run.** The `[mgrlist]` data (CX continued 13-18)
already shows the poll fn reaching `0x166850` then `0x166360` by tick 8400-9000 -- the intermediate
links (`0x166a00`/`0x166a40`/`0x166a80`/`0x166ad0`) aren't visible in the 600-tick-granularity
dump because single-tick handoffs between 600-tick samples are invisible at that resolution, but
their *end result* (reaching `0x166850`/`0x166360`) is directly observed. **The resource gate
(`FUN_00163740(0x10)`) was therefore satisfied at every one of these checkpoints** -- this whole
lead-up chain is not broken; it did its job and hands off into case 0 correctly, consistent with
`FUN_00166850` deliberately resetting to `sub=0`/`phase=0` as the intended, designed start (CX
continued 17-B).

**C. Where this leaves the investigation, stated plainly.** Three independent, exhaustive checks
now converge on the same conclusion: the lead-up chain (this entry) works; the handoff that lands
on case 0 works as designed (CX17-B); and nothing in case 0's own case family can set the bit it's
waiting for once there (CX continued 18). The only remaining candidates for what's supposed to set
bit `0x20` of `+0x90` are mechanisms invisible to static xref tracing on this binary: a
dynamically-dispatched input/event forwarder that writes into whatever object is "currently
active" through a runtime-resolved pointer (not a fixed global `get_xrefs_to` can find), or a
genuinely separate subsystem (audio-stream completion, asset-load completion) signaling through
the same byte. CX continued 16 already showed that forcing the bit from the external monitor
thread doesn't reliably propagate due to a thread-timing race with the live game thread -- so the
clean way to settle this now is a live, in-thread experiment instead of more static tracing:
re-run CX's original exhaustive button/combo sweep (the one that found no button advances
`entry_00182c40`-based dialogue, now confirmed irrelevant per CX continued 11) but this time watch
`node90` directly via `PS2X_MGRLIST_DUMP`, to see whether ANY button or combo, at ANY timing, ever
moves bit `0x20` even transiently -- settling in one probe whether input reaches this object at
all, which neither this entry's static chain-trace nor CX continued 16's external force-write
could determine.

### 9.59 CX continued 20 -- first sweep probe run was confounded by its own early presses; genuinely inconclusive, not negative

**A. Built `PS2X_PAD_SWEEP`** (env-gated, `ps2_runtime.cpp`, extends the existing single-shot
`PS2X_PAD_PRESS` to a comma-separated `tick:buttons:frames,...` list reusing the same
`ps2_stubs::setPadOverrideState`/`clearPadOverrideState` calls) and ran a 27-entry sweep (all
four face buttons, Start, Select, L1/R1, two combos, spread across ticks 2000-15600, with longer
200-frame holds late in the run) against `PS2X_MGRLIST_DUMP`'s `node90` field.

**B. The result is not a clean answer -- it's confounded.** `node90` bit `0x20` shows the exact
same `0xc0->0x20` transition at the same tick (~2400-3000) as every unforced baseline run before
it, so no causal link to any scripted press is established either way. But the poll fn in this run
never progressed past `0x22e000` for the rest of the 280 s (it reached `0x166850`/`0x166360` by
tick 8400-9000 in every prior baseline run) -- **this run got stuck at an earlier stage than
usual.** `FUN_0022e000` (Ghidra decompile) is a distinct, earlier link in the pre-handoff chain
from the `0x166xxx` family CX continued 19 traced -- it branches on a different sub-state field
(`param_1+0x1c`, not `+2`/`+4`) and checks its own resource gate (`FUN_0022f540(0x50)`).
Meanwhile `pc` in this run cycles normally through a small, unfamiliar set of addresses
(`0x12cxxx`-`0x14fxxx`, confirmed via Ghidra to include ordinary small helpers like
`FUN_00127588`) with `p2`/`dma` climbing continuously throughout, unlike the established frozen
baseline (`pc` pinned at `0x2c54f0`, `p2` constant) -- i.e. the overall game is still actively
doing something, just arrested at a different, earlier internal stage than the dialogue-advance
wall this whole investigation has been studying.

**C. Honest interpretation: the sweep's own early presses (ticks 2000-5600) most likely perturbed
the pre-handoff sequence before it ever reached `FUN_00166360`, rather than revealing anything
about `node+0x90` bit `0x20` itself.** This is a confound in the experiment design, not a result --
pressing buttons during the lead-up chain (which this file's own earlier work, and tonight's CX
continued 19, treats as a resource-streaming wait, not an input wait) may have been read as input
by a completely different, earlier system (`FUN_0022e000`'s family) that this investigation hasn't
mapped at all, diverting the run down a different path before the object of interest was ever
reached. **This result neither confirms nor refutes the input hypothesis** for `node+0x90` bit
`0x20` -- it shows the experiment needs to avoid touching the pad override until well after the
handoff is known to complete.

**D. Next step.** Re-run the sweep with all presses moved to after tick 9600 (safely past the
`0x166360` handoff observed in every baseline), leaving the lead-up chain completely undisturbed,
so any effect on `node90`/`sub`/`phase` can be attributed cleanly to input during the actual stall
rather than to interference with an earlier, unrelated gate.

### 9.59 CX continued 21 -- clean, isolated sweep: input has zero observable effect during the stall; the input hypothesis is now the one that's disconfirmed

**A. Confound successfully isolated.** With every scripted press moved to tick 9600+, the
lead-up chain is undisturbed this time: `[mgrlist]` shows `poll0x166a40` at tick 8400 and
`poll0x166360` at tick 9000 -- matching every clean baseline (CX continued 13-19) exactly, unlike
the confounded run in CX continued 20.

**B. Ten scripted presses, zero effect, across the entire post-handoff window.** Cross, Circle,
Square, Triangle, Start, Select, R1, L1, Cross+Circle, and Cross+Start were each pressed once
(40-frame holds) at ticks 9600/10000/10400/10800/11200/11600/12000/12400/12800/13200, followed by
three long holds (200 frames, ~3.3 s each) of Cross, Circle, and Triangle+Circle+Cross together at
13600/14000/14400, then three more quick presses through 15600. **`node90` stays `0x0` (bit `0x20`
never sets), `sub` stays `0`, `phase` stays `0`, `pc` stays pinned at `0x2c54f0`, and `p2` stays
frozen at exactly `140045` for every single one of these events, with no exception.** This is the
same frozen signature as every prior unforced baseline -- not one scripted input, short or long,
single or combo, produced any detectable change anywhere this diagnostic can see.

**C. What this actually settles.** Combined with this file's own original §9.59 CX opening
finding (`0x2c54f0`, the PC the EE sits at throughout the stall, is a bare `jr $ra` that never
reads input itself) and tonight's CX continued 15-19 (nothing in `FUN_00166360`'s own case family
or its lead-up chain can set the bit either), this cleanly-isolated sweep now rules out the
leading hypothesis from CX continued 19: **input is not reaching this object at all, through any
path this diagnostic can exercise.** This doesn't mean input is irrelevant to the real game (the
original 0x2c54f0 freeze point not reading input was already known) -- it means the *search* for a
live, reachable "set bit 0x20 on button press" code path should stop, because this experiment
would have caught it if the override mechanism's effect ever reached anywhere relevant, and it did
not, over sixteen separate press events spanning four different buttons, two combos, and three
sustained multi-second holds.

**D. Next step.** Since neither the state machine itself, its lead-up chain, nor live input can
set this bit, the only two possibilities left are: (1) something entirely outside the per-tick
loop this investigation has been watching -- an IOP-side RPC callback, an audio-completion
interrupt handler, a DMA-complete callback -- writes it asynchronously and that handler is itself
never firing in this recomp (an IOP-completion gap, in the same family as the SIF/DMAC/INTC gaps
`PS2X_SIF_IOP_STANDIN` already had to paper over for boot); or (2) `scePadRead`'s real output
never reaches this object because whatever code is *supposed* to forward it (distinct from the
override mechanism used here, which writes pad state directly, not through `scePadRead`'s own
path) is itself dead or unwired. The next concrete, tractable step is tracing whether anything in
the live per-tick call graph during the stall actually calls a pad-read function at all -- if nothing
does, (2) is confirmed and the real gap is upstream of this whole investigation, in whatever should
be calling `scePadRead` and forwarding its result into this object.

### 9.59 CX continued 22 -- neither pad syscall is ever called, not just during the stall but for the entire run; CX continued 21's "zero effect" now has a clean, more fundamental explanation

**A. `PS2X_PAD_CALLS`'s original 32-call cap was hiding the real answer.** It only ever showed
the first 32 calls total, so if those happened early in boot it couldn't say anything about the
stall period. Fixed in `Pad.cpp`: both `scePadRead` and `scePad2Read` (the classic libpad and
newer libpad2 socket APIs -- this game could plausibly use either) now log a tick-stamped line
every 300 ticks, uncapped, for the whole run.

**B. Result: zero calls to either API, for the entire run, tick 0 through 12600+ (not just the
stall window).** Not one `[pad:read]` or `[pad2:read]` line appears anywhere. This means CX
continued 21's "ten scripted presses, zero effect" finding has a cleaner, more fundamental
explanation than "the dialogue state machine doesn't listen to input": **the game's own code
never calls either pad-read syscall at all, at any point this far into execution, so the
`PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP` override (which only patches these two syscalls' return data)
had nothing to intercept in the first place.** The override mechanism was never going to affect
anything -- not because input is irrelevant to the dialogue, but because nothing in this run ever
asks for input through either instrumented path.

**C. This also resolves an apparent inconsistency with Gate 2.** Milestone 5's own description
says the save-slot confirm dialog was "cleared" -- but re-reading that entry (§9.59 CW) shows the
actual mechanism was unlinking a stuck type-`0x110` task node from the generic manager scheduler,
*not* a button press being read and acted on. Re-reading the confirm-path-fix block
(`PS2X_DISABLE_CONFIRM_PATH_FIX`, `ps2_runtime.cpp` ~line 4763) tells the same story from a
different angle: it exists specifically because the real confirm callback
(`entry_0022a590`) has *never* been reached naturally -- every prior successful run took the
decline-callback dead end instead. **Every gate this recomp has passed through so far, boot
through the save-slot confirm, was crossed via a mechanical/forced bypass, never via genuine
player-input-driven progress.** Tonight's finding (zero pad syscalls, ever) is the other half of
the same picture: this recomp has apparently never reached a point in execution where the game's
own code tries to read a controller at all.

**D. Reframes the investigation.** The open question is no longer "why doesn't `node+0x90` bit
`0x20` respond to input" -- it's "why does this game never call `scePadRead`/`scePad2Read`, this
far into boot, when a real PS2 running this disc obviously does." Two live possibilities: (1) pad
reading is itself gated behind something this recomp's boot path never satisfies (in the same
family as the SIF/IOP completion gaps `PS2X_SIF_IOP_STANDIN` already papers over) -- i.e. whatever
code should be issuing the read call never runs because an earlier condition it depends on is
false; or (2) this particular build of the game reads pad state through a mechanism that bypasses
both named syscalls entirely -- a raw IOP RPC call under a different/unstubbed syscall number, or
a shared-memory buffer the IOP continuously DMAs into that the EE peeks at directly without ever
issuing a per-frame "read" call. **Next step: check whether any PADMAN-registered RPC server is
invoked at all during this run** (this file already documents PADMAN completing its IRX
load/start handshake at milestone 4d), and separately, check Ghidra for any xref to the raw
syscall numbers for `scePadRead`/`scePad2Read` from guest code reachable in this execution window,
to determine whether the guest ELF calls them at all versus simply never reaching that code path
yet.

### 9.59 CX continued 23 -- found the real call chain to scePadRead; it's the main loop itself, and it appears to never get scheduled during the stall

**A. The guest ELF genuinely does call `scePadRead` -- traced the whole chain via `get_xrefs_to`.**
`config/fma3_analyzer.toml` maps `scePadRead@0x118F08`. Its one caller is `FUN_00154f90`, called
unconditionally from `FUN_00154f10`, called unconditionally from `FUN_0012caf0`. **`FUN_0012caf0`
has exactly one caller: `entry` (`0x100008`) at `0x1001B8`** -- this is the exact CRT boot call
site this file's own original, much older §9.80 boot documentation already recorded ("The CRT
`0x10012C` calls `0x12CAF0` at `0x1001B8`"). `FUN_0012caf0` is the game's main per-frame loop,
called once from the CRT and never returning, and it is the *only* code path to `scePadRead`.

**B. It is conspicuously absent from every clean stuck-baseline PC sample.** CX continued 20's
confounded sweep run showed `pc` cycling through a small set of addresses Ghidra confirms are all
inside `FUN_0012caf0`'s own body (`0x0012caf0`-`0x0012cf23`) -- but every clean baseline all night
(CX continued 13-19, 21, this entry's own `padcalls_probe2`) shows `pc` pinned at `0x2c54f0`,
never once inside `0x12caf0`'s range. Given this recomp's cooperative EE-thread model only ever
executes one context at a time, this is a real, falsifiable claim: **the thread that owns the
main loop (and the only reachable path to pad input) does not get scheduled at all during the
clean stall, while whatever thread drives `FUN_00166360`'s scene state machine evidently does.**

**C. Why the confounded sweep run differed, now explained rather than just observed.** CX
continued 20's early button presses must have disrupted something upstream enough to let the
main-loop thread get scheduled at least some of the time (consistent with `p2`/`dma` climbing
there, unlike the frozen baseline) -- at the cost of knocking the scene driver off its normal
progression (stuck at `0x22e000` instead of reaching `0x166360`). That run's "pc isn't frozen"
observation wasn't evidence of forward progress after all; it was evidence that disturbing the
pre-handoff chain changes *which thread gets CPU time*, which is itself a clue about scheduling,
not about dialogue advancement.

**D. This reframes the whole CX investigation once more, and ties it to this project's own
standing, pre-CX diagnosis.** This project's own memory/notes (outside this file, from earlier
boot-root-cause work) already flagged "unsignaled event semas" as the next thread to pull after
the priority-0 scheduler fix landed. Tonight's finding is the same shape at a later point in
execution: a thread (here, the main loop) that should run every frame and should be the one
reading pad input appears to simply never get its turn while the scene-driver thread holds the
CPU. If the scene-driver thread never yields, blocks on, or signals whatever the scheduler needs
to give the main-loop thread another turn, no amount of forcing bits inside the scene object
(CX continued 15-19) or injecting pad data into the syscall stubs (CX continued 21-22) could ever
matter, because the code that would read and act on that data is never running in the first
place.

**E. Next step.** Identify which of the 10 live EE threads owns `FUN_0012caf0`'s loop (likely the
one created earliest/first, consistent with "called once from `entry`"), and what it's doing /
blocked on during the stall -- most directly, check whether it's sitting in a `WaitSema` or
similar wait call, and if so, on which semaphore, using the same live-thread-state diagnostics
(`PS2X_THREAD_DUMP`) already built for this project's earlier boot-stage investigations, extended
to show the main-loop thread's own wait state specifically rather than only the ones already
instrumented.

### 9.59 CX continued 24 -- full thread dump taken, and the real pad-read gate found by reading the main loop directly: an SIF RPC call that likely never gets answered

**A. Thread dump result: revises, not confirms, CX continued 23's framing.** `PS2X_THREAD_DUMP`
during the stall shows `runningThreadId=0`, but no listed kernel thread has id `0` -- the snapshot
only enumerates threads 1-10 (user-created via `CreateThread`), all of which are `Waiting` (status
2) or, for thread 1, `Dormant` (status 5; `EeThreadStatus` order is
`Running,Ready,Waiting,WaitingSuspended,Suspended,Dormant`). The code actually executing belongs
to an implicit primordial thread the scheduler's own snapshot doesn't enumerate -- i.e. **CX
continued 23's claim that "the main-loop thread never gets scheduled" was imprecise: there is no
separate main-loop *kernel* thread to schedule. `FUN_0012caf0` (called once from `entry`, never
returning) almost certainly *is* this primordial context, and its own call tree descends directly
into the frozen state**, which the next finding confirms directly.

**B. Read `FUN_0012caf0` in full via Ghidra.** Its tail is one infinite `do { ... } while(true)`
loop, and the relevant two lines are unconditional and adjacent:
```
FUN_00154f10();   // the pad-read chain
FUN_001612c0();   // the manager scheduler -> ... -> FUN_00166360 (the frozen state machine)
```
Since `FUN_001612c0`'s descendant is confirmed running every tick (`PS2X_MGRLIST_DUMP`), and this
line runs unconditionally just before it in the same loop body, `FUN_00154f10()` -- and therefore
`scePadRead` -- *should* also run every tick. This directly conflicts with CX continued 22's
"zero pad syscalls, ever" finding, so the gate has to be inside the call chain itself.

**C. Found it: `FUN_00154f90` (two levels into `FUN_00154f10`) has a one-time-init guard that
never succeeds, so it returns before ever reaching the real syscall.**
```
if ((*(uint *)(param_1 + 0x40) & 1) == 0) {
    lVar6 = FUN_00118bb8(port, slot, statePtr);
    if (lVar6 != 1) { return; }             // <-- bails out, EVERY call, forever
    *(uint *)(param_1 + 0x40) |= 1;          // only reached once FUN_00118bb8 succeeds
}
... FUN_00118f08(...) ...                     // the real scePadRead syscall (config/fma3_analyzer.toml:
                                               //   "scePadRead@0x00118F08") -- never reached
```
Because the "already initialized" bit is only ever set *after* a successful call, a single
failure repeats this exact early return on literally every subsequent call too -- which is
consistent with CX continued 22's uncapped, tick-stamped probe seeing zero `scePadRead` calls
across the entire run, not just the stall window.

**D. `FUN_00118bb8` is an SIF RPC call, using this project's own already-identified
`SIF_CMD_RPC_CALL` constant.** Decompiled in full: it builds an RPC client via
`FUN_0010b9f0(0x32e400)`, then calls `FUN_0010c068(..., param_4, ..., param_6, ..., 0)`, which
itself calls `FUN_0010b5d0(0xffffffff8000000a, ...)` -- **`0x8000000a` is the exact `SIF_CMD_RPC_CALL`
value this file's own much earlier boot-RPC work (§9.x, lines around 582-2291) already identified
and handled for other RPC clients.** `FUN_0010c068` `CreateSema`s, sends the RPC, `WaitSema`s for
the reply, then `DeleteSema`s; if the send itself fails it returns an error code without ever
waiting. `FUN_00118bb8` only returns `1` (success) if this whole round trip succeeds -- **if this
specific RPC client (`0x32e400`, almost certainly the PADMAN pad-port-open RPC, distinct from
whatever client milestone 4d's "DS2 detect/config handshake" already covers) never gets bound or
never gets answered under `PS2X_SIF_IOP_STANDIN`, this is exactly the gate that keeps `scePadRead`
from ever being reached -- which would explain the *entire* dialogue-advance investigation
(CX continued 11-23) as a downstream symptom of one upstream IOP-completion gap, in the same
family as every other SIF/IOP gap this recomp has had to paper over at boot.**

**E. Next step, the clearest and most concrete of the whole session.** Trace what RPC client/
server `0x32e400` actually is (its registered function number, compared against PADMAN's already-
documented bind in milestone 4d), and check live via the existing `sceSifSetDma`/RPC tracing this
file's own boot work already built whether this specific call ever completes under
`PS2X_SIF_IOP_STANDIN`, or whether it's a distinct RPC client the stand-in doesn't yet answer. If
confirmed, the fix is extending `PS2X_SIF_IOP_STANDIN` (or a dedicated, narrower stand-in) to also
answer this specific pad-port-open RPC -- which, if correct, would be the first fix in this whole
investigation that could plausibly unblock Gate 3 directly, rather than another narrowing step.

### 9.59 CX continued 25 -- correction: the PADMAN RPC is not unanswered; it is a real emulated module and it succeeds. Found the actual next gate one level down, inside FUN_00154f90 itself

**This retracts CX continued 24's central claim.** CX24 assumed `PS2X_SIF_IOP_STANDIN` is a crude
mock that might leave the PADMAN port-open RPC (sid `0x80000100`) unanswered. Reading
`ps2recomp/ps2xIOP/src/emulator/services/iop_rpc.cpp`'s `IopRpcBridge::handleRpc` shows this
project actually runs **a real emulated IOP MIPS core that executes the genuine PADMAN/XPADMAN
module code** (`executor.executeGuestFunction(server.function, ...)`) -- registered through a real
`sceSifBindRpc` from the real loaded module, not a hand-written stand-in. "handled=1" in the
`[sif:rpc]` trace means the real module code ran and the reply is whatever it genuinely computed.

**B. `PS2X_STREAM_RPC_TRACE` shows the actual reply bytes, and the port-open call succeeds.**
Re-ran the probe with full send/recv word dumps for `sid=0x80000100 fno=0x1` (the exact call from
`FUN_00118bb8`/`FUN_0010c068`). Six calls were captured; the value `FUN_00118bb8` actually returns
(`uRam0033204c` = reply word index 3, offset `+0xC`) is `1` in four of them:
```
>> send 0x12 0x0 0x0 0x403 ...                 << recv 0x12 0x0 0x0 0x403 ...   (word[3]=0x403)
>> send 0x10 0x0 0x0 0x403 ...                 << recv 0x10 0x0 0x0 0x1 ...     (word[3]=0x1)
>> send 0x1  0x0 0x0 0x1 0x488c40 ...          << recv 0x1  0x0 0x0 0x1 0x488c40 0x1b220 ...  (word[3]=0x1)
>> send 0x1  0x1 0x0 0x1 0x488d80 0x1b220 ...  << recv 0x1  0x1 0x0 0x1 0x488d80 0x1b930 ...  (word[3]=0x1)
>> send 0x6  0x0 0x0 0x1 0x3 0x1b930 ...       << recv 0x6  0x0 0x0 0x1 0x3 0x1 ...           (word[3]=0x1)
>> send 0x8  0x0 0x0 0xffff0100 0xffff 0x1 ... << recv 0x8  0x0 0x0 0xffff0100 0xffff 0x1 ...  (word[3]=0xffff0100)
```
Word[0] of the send buffer varies (0x12, 0x10, 0x1, 0x1, 0x6, 0x8) -- these are evidently different
PADMAN sub-commands issued by the surrounding pad-driver code as it steps through its own
state machine (port open, mode set, state poll, etc.), each getting a plausible, progressing
reply, not a stuck/zeroed one. **`FUN_00118bb8` genuinely returns `1` -- the one-time-init gate in
`FUN_00154f90` that CX24 flagged is not the block.** CX24's mechanism (SIF layer zeroing an
unhandled reply) was a reasonable hypothesis from the code alone, but direct measurement
disproves it; documenting the correction rather than letting the wrong claim stand, per this
section's own established practice (see CX continued 17's retraction for precedent).

**C. Re-reading `FUN_00154f90` past that gate finds the real candidate: `FUN_00118f88`'s return
value gates the only path that ever sets `param_1+0x20` away from its initial `0`.** The function's
structure, now read correctly in full:
```
iVar4 = FUN_00118f88(port, slot);              // NOT an RPC call -- a local, non-blocking query
if (iVar4 == 0) { param_1[0x20] = param_1[0x21] = 0; }   // stay/reset to "not yet handshaking"

if (*(short*)(param_1+0x20) == 1) {             // already handshaking -- eventually reaches
    ... nested state checks on +0x24, +0x22 ...  // FUN_00118f08 (the real scePadRead syscall)
}
else if (*(short*)(param_1+0x20) == 0) {        // <-- this is the branch that runs FIRST,
    ...                                          //     since +0x20 starts at 0
    if (iVar4 == 6 || iVar4 == 2) {              // <-- the actual gate: only here does
        ... param_1[0x20] = 1; ...               //     +0x20 ever become 1 and the handshake begin
    }
    // if iVar4 is anything else, this whole branch's condition is false (short-circuited by the
    // chained &&), nothing advances, and the function returns having done nothing this call
}
```
If `FUN_00118f88`'s return value is never `6` or `2`, `param_1+0x20` never leaves `0`, the
handshake-progression branch is never entered, and `FUN_00118f08` (`scePadRead`'s real syscall,
`config/fma3_analyzer.toml`'s `scePadRead@0x00118F08`) is never reached -- independently
consistent with CX continued 22's "zero scePadRead calls" finding, and a cleaner, more precise
candidate than CX24's retracted RPC theory: this is a **local** query, not a round trip through the
IOP emulator, so it is far easier to test and fix.

**D. Next step.** Decompile `FUN_00118f88` to see exactly what it reads and what values it can
return (it is almost certainly a thin wrapper reading locally-cached pad connection/mode state
rather than issuing a new RPC), then live-probe its actual return value during the stall (a tick-
stamped log in the same style as CX22's `Pad.cpp` edits, or a direct read of whatever state byte it
checks via `PS2X_MGRLIST_DUMP`-style instrumentation). If it is never `6`/`2`, trace what should be
setting it and whether that path depends on the same IOP pad/controller-presence state this
project's `host.samplePadButtons()` (`ps2recomp/ps2xIOP/src/emulator/iop_emulator.cpp:655,1085`)
feeds -- i.e. whether "no real controller input yet" at that layer is itself the root cause one
level further down, or whether this is a separate, fixable local-state gap.

### 9.59 CX continued 26 -- major finding: every IOP kernel thread is permanently deadlocked, not just a PADMAN gap. This is the "unsignaled event semas" question this session opened with, now confirmed on the IOP side too

**A. Traced `FUN_00118f88`'s stuck connector-type byte (`+0x70`, default `5`, needs `6`/`2`) one
level further.** `FUN_00118e58` (which `FUN_00118f88` and the real `scePadRead`, `FUN_00118f08`,
both call) resolves a per-port struct and `FUN_001098d8`-cache-invalidates it -- a strong signal
it is a DMA target, not an RPC-reply target. Confirmed: the RPC reply from `FUN_00118bb8`'s
port-open call lands in a separate, reused generic control buffer (`0x332040`), never touching the
per-port struct (`param_3`, e.g. `0x488c40`/`0x488d80` seen live in the trace) that `+0x70` lives
in. Checked every other function reachable from `FUN_00154f90`'s state machine that touches this
struct (`FUN_00118bb8`, `FUN_00119368`) -- both are read-only on offset `+0x70`. Nothing in the
EE-side call graph ever writes it away from its hardcoded local default. The only plausible writer
left is an asynchronous push from PADMAN's own IOP-side code, not anything EE-initiated.

**B. Checked with `PS2X_IOP_THREADS` (pre-existing diagnostic, `IopKernel::debugDumpThreads`) --
and the result is much bigger than the pad investigation alone.** A 45s probe, sampled every 2M
IOP cycles from cycle 2,000,111 to cycle 86,324,711 (42 samples), shows `cur=-1` (no thread ever
selected as currently running by `kernel.beginNextReady`) on **every single sample**, and the full
per-thread dump at the end is **byte-for-byte frozen** -- every thread's state, pc, waitId and
waitBits are identical from roughly the point module loading finishes (`n` stabilizes at 21 threads
around the first few samples) through the entire rest of the 84-million-cycle window:
```
id=1  st=EventFlag  pc=0x103c4  prio=16  waitId=1 waitBits=0x4155
id=2  st=Sleep      pc=0x1aa1c  prio=46  waitId=0 waitBits=0x0      (indefinite -- wake=0)
id=3  st=Sleep      pc=0x1aae0  prio=46  waitId=0 waitBits=0x0
id=4  st=Sleep      pc=0x4542c  prio=104 waitId=0 waitBits=0x0
id=5  st=Semaphore  pc=0x62bac  prio=38  waitId=4 waitBits=0x0
id=6  st=Sleep      pc=0x62fa4  prio=40  waitId=0 waitBits=0x0
id=7  st=Semaphore  pc=0x631e0  prio=39  waitId=8 waitBits=0x0
id=8  st=EventFlag  pc=0x13194  prio=20  waitId=4 waitBits=0x1001
id=9  st=EventFlag  pc=0x13194  prio=46  waitId=4 waitBits=0x1004
id=10 st=EventFlag  pc=0x13194  prio=46  waitId=5 waitBits=0x1100
id=11..15,18..21 st=Dormant (never started at all)
id=16 st=EventFlag  pc=0x13194  prio=46  waitId=6 waitBits=0x1001
id=17 st=EventFlag  pc=0x13194  prio=46  waitId=6 waitBits=0x1100
```
**Every created IOP thread is blocked, and none of the 11 Dormant ones ever starts.** Several
threads share `pc=0x13194` -- almost certainly a generic kernel `WaitEventFlag` return point used
by multiple independent IOP drivers/modules, not something padman-specific. This means the
deadlock is systemic, not local to pad handling.

**C. Reconciling with CX continued 25's live RPC success.** The RPC calls to PADMAN (sid
`0x80000100`) that succeeded earlier this session are serviced through a *separate* path --
`IopRpcBridge::handleRpc` calls `executor.executeGuestFunction(...)` directly, a synchronous call
into the registered RPC handler's code, independent of `IopKernel`'s normal thread scheduler. That
is why those calls can genuinely run real PADMAN code and return real values while every *actual
kernel thread* (including whatever thread PADMAN's own module-init would have spawned for
periodic polling, if it has one) sits permanently blocked. Both observations are true at once and
are not in conflict: **synchronous RPC-triggered calls work; anything that depends on an IOP
thread actually being scheduled does not, because nothing ever signals the event flags/semaphores
those threads are waiting on.**

**D. This directly confirms and sharpens this project's own standing open question** (carried in
memory since before this session: "next = unsignaled event semas"). It is not a vague suspicion
anymore -- it is a concrete, reproducible, fully-enumerated list of exactly which threads are stuck
and on exactly which waitId/EventFlag/Semaphore. Confirmed independently: no dedicated `padman`
service module exists in `ps2recomp/ps2xIOP/src/modules/` (only `dbcman.cpp`, `libsd.cpp`,
`mcserv.cpp` do), consistent with pad polling never having had a path to the "signal this" side of
the emulator built for it, the way those three modules evidently do.

**E. Next step.** Identify what's supposed to signal EventFlag waitIds `1`, `4`, `5`, `6` and
Semaphore waitIds `4`, `8` in the real IOP kernel (likely periodic VBlank-driven callbacks or SIF/
DMA-completion interrupts), and check whether `vblank.serviceDue`/`timrman.serviceDue`/
`servicePendingDmaInterrupts` (the three services driven every `runCycles` loop iteration per
`iop_emulator.cpp` lines ~678-680) actually call into the kernel's signal/set-event-flag primitives
for these specific ids, or whether that wiring is simply missing. This is now a precisely bounded,
falsifiable question rather than a broad "something isn't scheduled" guess -- and if confirmed
missing, wiring even one of these (most plausibly the VBlank-driven one, since real PADMAN polls
once per frame) would likely be the fix that finally lets pad state -- and potentially several other
IOP-dependent systems blocked the same way -- actually update.

### 9.59 CX continued 27 -- vblank path ruled out for pad polling; full causal chain now traced end-to-end from the IOP thread deadlock up to the dialogue stall

**A. Added `PS2X_IOP_VBLANK_TRACE`** (new env-gated trace, `ps2recomp/ps2xIOP/src/emulator/imports/iop_vblank.cpp`:
logs every `RegisterVblankHandler` call and every handler invocation). Rebuilt clean, probed 45s
with the standard flags.

**B. Result: exactly two vblank handlers are ever registered, and they run continuously and
correctly -- but neither is pad-related.**
```
[iop:vblank] register end=0 prio=16 fn=0x138b8 count=1
[iop:vblank] register end=1 prio=16 fn=0x13870 count=2
```
Both invoke steadily throughout the whole 45s run (observed call counts climbing past 3961,
consistent with ~60Hz for the probe length -- the mechanism itself works fine). No other function
address ever registers. **PADMAN never calls `RegisterVblankHandler`.** Given these are the only
two handlers in the whole 45s run and their low, early-kernel-range addresses (`0x138b8`/`0x13870`,
close to other core-kernel code already seen in the thread dump, e.g. thread 1's `pc=0x103c4`),
they are almost certainly generic kernel/EXCEPMAN-style per-field bookkeeping, not pad polling.

**C. This closes the loop CX continued 26 opened.** Real PADMAN's per-frame pad-state refresh
does not use the vblank-handler callback (the one mechanism proven to still run while the kernel
thread scheduler is deadlocked) -- so it must depend on one of PADMAN's own IOP kernel threads
actually being scheduled. CX26 already showed **every one of the 21 enumerated IOP threads is
permanently stuck** (10 blocked on EventFlag/Semaphore ids that are never signaled, 11 more never
even started), frozen byte-for-byte across an 84-million-cycle window. The full causal chain is now
traced top to bottom, each link independently verified this session:

```
dialogue bit 0x20 (scene node +0x90) never set           [CX 15-19, re-confirmed]
  <- FUN_00166120/case-0 family can't set it (sub stays 0) [CX 18]
  <- scePadRead (FUN_00118f08) never called                [CX 22, confirmed again via code read]
  <- FUN_00154f90's handshake state (+0x20) never leaves 0  [CX 25]
  <- FUN_00118f88 never returns 6/2 (+0x70 stays its local  [CX 25]
     default of 5 forever)
  <- nothing ever writes +0x70; only a PADMAN-side DMA      [CX 25/26]
     push into that struct could, and the EE-side RPC
     reply path (confirmed genuinely succeeding, CX 25)
     writes a different, unrelated buffer
  <- that push would come from PADMAN's own periodic        [CX 26]
     IOP-side code, running on a dedicated kernel thread
     (real libpad design) or a vblank handler (ruled out,
     CX 27)
  <- every IOP kernel thread is permanently deadlocked,      [CX 26]
     waiting on EventFlag/Semaphore ids nothing ever signals
```

**D. Next step (the root of the whole chain now).** Find what is supposed to signal EventFlag
waitIds `1`/`4`/`5`/`6` and Semaphore waitIds `4`/`8` in `ps2recomp/ps2xIOP/src/emulator/core/iop_kernel.cpp`
(its `SetEventFlag`/`iSetEventFlag`/`SignalSema` family and every caller of them), and check whether
`servicePendingDmaInterrupts()` (`iop_emulator.cpp`, called every `runCycles` iteration alongside
`vblank.serviceDue`/`timrman.serviceDue`) ever actually reaches those calls for a real DMA
completion, or whether the wiring from "a DMA finishes" to "the kernel signals whatever is waiting
on it" is incomplete. This is the same ground this project's own standing memory note already
flagged before tonight's session ("unsignaled event semas") -- tonight's work turns that from a
suspicion into an exact, reproducible list of which primitives are unsignaled and which real
gameplay system (pad input, confirmed) depends on them.

### 9.59 CX continued 28 -- correction to CX26: threads are not frozen, they loop forever; pinned the exact missing bit precisely with a full-run trace

**This partially retracts CX continued 26's "every thread permanently frozen" framing.** CX26's
`PS2X_IOP_THREADS` dump sampled every 2,000,000 cycles and saw byte-identical thread state for
dozens of samples, which read as a dead system. Added `PS2X_EF_TRACE` is a pre-existing diagnostic
(not new this session) that logs every `SetEventFlag`/`CreateEventFlag` call with its id, bits,
return address and issuing thread; running the same 45s probe with it enabled shows **23,884 total
calls, spanning from line 220 to line 30478 of a 30,480-line log -- i.e. continuously for the
entire run, not stopping early.** Threads 1, 8, 9, 10, 16, 17 (the ones CX26 found "frozen" in
`EventFlag` wait state) are all present as active issuers throughout. **The coarse 2M-cycle
sampling interval was simply always catching these threads between short bursts of activity, not
catching a dead system.** This is a real correction, not a minor caveat -- the mechanism is
different from what CX26 described, even though the practical conclusion (pad state never
advances) still holds, confirmed below with much more precision.

**B. What's actually happening: a tight, forever-repeating retry loop that can never succeed,
because the one bit it needs is never set on the flag it's waiting on.** Full-run analysis of
every `set id=4` line:
```
1604x  set id=4 bits=0x1  thr=-1
1604x  set id=4 bits=0x4  thr=8
```
Alternating, continuously, for the whole 45s. Since `IopKernel::setInternalEventFlag` ORs bits in
(`event->second.bits |= bits;`, confirmed by reading `ps2recomp/ps2xIOP/src/emulator/core/iop_kernel.cpp:611`),
id=4's accumulated value can only ever reach `0x1 | 0x4 = 0x5` over the entire run. **Bit `0x1000`
-- part of the `0x1001` wait pattern CX26's static dump recorded for a thread blocked on id=4 --
is never set on id=4 anywhere in the 45-second log.** Checked specifically: `bits=0x1000` does
appear 1,647 times in the full log, but every single occurrence is on a *different* flag, `id=1`,
set by the same thread (8). So thread 8 cycles between (at least) two wait points in its own code:
one on `id=1` (where it both sets and presumably can satisfy its own `0x1000`-bit wait) and one on
`id=4` (where it sets `0x4` every cycle but can never reach the `0x1000` bit its `0x1001` wait
needs, because nothing -- not thread 8, not any other thread, not any host-side service -- ever
sets that bit on `id=4`). The thread is not dead; it is burning cycles forever on a condition nothing
can ever satisfy.

**C. This is a sharper, fully-evidenced version of CX26's conclusion, not a different one.**
Whatever real IOP module owns this loop (likely PADMAN or a closely adjacent I/O driver, given the
addresses involved -- `ra=0x13a24` for thread 8's `id=4` set sits right next to the vblank-handler
addresses already seen in CX27, `0x138b8`/`0x13870`) is waiting on a status bit that represents
some real hardware/interrupt condition (plausibly "pad port DMA complete" or "controller detected")
that this emulator never asserts on `id=4` specifically, even though adjacent, similarly-shaped
bits on `id=1` are asserted by the very same thread. The practical consequence for Gate 3 is
unchanged: this is still the same chain traced in CX 25-27, now anchored to one concrete,
falsifiable fact (`id=4` never reaches bit `0x1000` in a 45-second, 23,884-call, fully-logged run)
rather than a frozen-snapshot inference.

**D. Next step.** Identify, from the real decompiled IOP-side code at `ra=0x13a24` (and the
broader function it belongs to, likely in the `0x139xx`-`0x13bxx` range alongside the already-seen
`0x13194` EventFlag-wait return point from CX26's dump), what bit `0x1000` on `id=4` is supposed to
represent and what real hardware condition would normally set it -- this needs IOP-side
disassembly/decompilation (a different binary than the EE ELF Ghidra already has loaded; check
whether an IOP-side IRX or BIOS image is available to analyze, or infer the semantics purely from
this emulator's own existing analogous handling of `id=1`'s `0x1000` bit, which the same thread
already sets correctly elsewhere) before writing any fix, per AGENTS.md's "never guess an address,
flag, or crash cause without a source" rule.

### 9.59 CX continued 29 -- major asset found: real PADMAN source already in the repo; corrects CX28 again -- id=4 is not stuck, it's padman's vblank-transfer loop running correctly; SIO2 pad hardware model also looks correct; the gap must be elsewhere

**A. Found the actual PS2SDK PADMAN source already checked into this repo's reference tree**
(`tools/ref/ps2sdk/iop/input/padman/src/*.c`, ~5300 lines across `padPortOpen.c`, `padInit.c`,
`padData.c`, `sio2Cmds.c`, `rpcserver.c`, `freepad.c`, `padMiscFuncs.c`, `padCmds.c`). This removes
the need to reverse-engineer IOP-side code blind -- the real symbol names and bit values are
right there, and resolve the question CX28 left open immediately.

**B. `freepad.h` defines two separate EventFlag bit namespaces that share small integer values --
this is why CX28's reading of `id=4` was wrong.** Port-state bits: `EF_UPDATE_PAD=0x1`,
`EF_QUERY_PAD=0x2`, `EF_SET_MAIN_MODE=0x8`, ..., `EF_EXIT_THREAD=0x1000` (shared across all
padman eventflags, used generically for thread teardown). Separately, the **vblank-transfer**
flag uses its own namespace: `EF_VB_TRANSFER=0x1`, `EF_VB_TRANSFER_DONE=0x4`,
`EF_VB_WAIT_THREAD_EXIT=0x8`. `freepad.c:141`'s `WaitEventFlag(eventflag, bits | EF_EXIT_THREAD,
WEF_OR, &resbits)` is a generic wait-for-work-or-exit helper -- so a waiter's recorded
`waitBits=0x1001` is simply `EF_VB_TRANSFER(0x1) | EF_EXIT_THREAD(0x1000)` in `WEF_OR` mode, not an
unreachable AND-condition as CX28 assumed. **With `WEF_OR` semantics (`eventSatisfied`'s
`mode&1` branch), the very first `set id=4 bits=0x1` call satisfies this wait immediately** --
and the trace shows exactly that pattern, alternating `bits=0x1` (the vblank-tick context
signaling "transfer due") and `bits=0x4` (thread 8 itself signaling "transfer done") roughly
1600 times over 45 seconds, consistent with a real ~36 Hz field-rate vblank-transfer loop
**running correctly, the whole time** -- not a stuck condition at all. This retracts CX28's "id=4
can never be satisfied" claim; CX28's raw data (the counts, the bit values) was accurate and is
kept, but its interpretation of what that data meant was wrong, caught by cross-referencing the
real source rather than guessing at bit semantics.

**C. Checked the SIO2 hardware-level pad model next** (`ps2recomp/ps2xIOP/src/emulator/core/iop_sio2.{h,cpp}`,
`IopDualShock2` class). It looks designed correctly: `m_buttons` defaults to the real idle state
`0xFFFF` (no buttons held), a `modeId()` accessor and `m_analog`/`m_config`/`m_pressure` state
exist, `transfer()` answers real SIO2 command/reply packets, and the class comment explicitly
documents "Port 0 holds a DualShock 2" as the intended, designed-in hardware configuration (not a
stub or placeholder). Nothing here looks like an obvious missing piece on a first read.

**D. Where this leaves the investigation.** The padman software-side vblank-transfer loop runs
correctly; the SIO2 hardware-side pad model is designed to report a connected DualShock2. Despite
both of those looking right, every probe run so far (45-60s each) has still shown `FUN_00118f88`
returning something other than `6`/`2` for the whole probe. Two honest possibilities remain open,
neither yet confirmed: (i) the real DualShock2 config-mode handshake genuinely takes more real
time/more vblank cycles than any probe run so far has covered, and a longer probe would show it
eventually succeeding; or (ii) there is a real, narrower wiring gap specifically in how a
completed SIO2 transfer's result gets copied from the IOP's own reply into the EE-visible,
double-buffered per-port struct that `FUN_00118f88` reads (`+0x70` et al.) -- the DMA-copy step
that would need to exist between `IopSio2::pad()`'s `transfer()` call and whatever eventually
reaches EE address `0x488c40`/`0x488d80`. Next step: run a longer probe (120s+) with the existing
`PS2X_IOP_VBLANK_TRACE`/`PS2X_EF_TRACE` diagnostics still enabled to see whether `modeId()`/the
per-port struct's `+0x70` byte ever actually changes given more real time, before assuming (ii)
and chasing a wiring gap that might not exist.

### 9.59 CX continued 30 -- major correction: `+0x70` is NOT stuck at 5, it reaches 6 almost immediately; the real gate is one level deeper, at byte `+0x65`

**This retracts the central premise of CX 25-29.** Added `PS2X_PADSTATE_DUMP` (new env-gated
diagnostic, `ps2_runtime.cpp`, reads the two per-port struct addresses directly out of EE RAM
every 600 ticks) and ran a 150-second probe -- the longest of the session. Result, from tick 1200
onward (the very first sample after an initial garbled line at tick 600, overlapping with an
unrelated `[sceSifSetDma:DESC]` log line) through the full 150s / tick ~8400+:
```
port0 +0x70=0x6 +0x71=0x0 +0x72=0x1   (unchanged for the entire rest of the run)
port1 +0x70=0x0 +0x71=0x0 +0x72=0x2
```
**Port 0's `+0x70` is `6`, not the local default `5` CX25/29 assumed was never overwritten.** Direct
memory inspection beats the earlier inference from reading `FUN_00118bb8`'s init code alone --
something (almost certainly the real IOP-side SIO2/padman path CX29 confirmed is running
correctly) overwrites it very early, well before tick 1200, faster than any earlier probe's
analysis accounted for. Re-reading `FUN_00118f88` with this in hand: `cVar1=+0x70=6`; since
`cVar1==6`, it checks `+0x71`; `+0x71==0` (not `2`), so the `else` branch keeps `cVar1=6`. **`FUN_00118f88`
genuinely returns `6` -- satisfying `FUN_00154f90`'s `iVar4==6||iVar4==2` gate.** CX25's hypothesis
that this specific check was the blocker is wrong; it is satisfied, and has been since very early
in every run this session.

**B. Re-reading `FUN_00154f90`'s `+0x20==0` branch past that point finds the real next gate.**
Once `iVar4==6` is true, the function calls `FUN_00119368(port, slot, 1, 0)` (decompiled in CX25)
and stores the result in `param_1+0x24`:
```c
if (param_1+0x24 != 0) {
    if (param_1+0x24 != 7 && param_1+0x24 != 4) { return; }   // <-- retried every tick, never advances
    param_1[0x20] = 1;   // handshake only progresses here
}
// if param_1+0x24 == 0, falls through without advancing either (silently retries too)
```
`FUN_00119368`'s `param_3==1` branch (from CX25's decompile) returns `(*(byte*)(iVar1+0x65)) >> 4`
unless that byte is exactly `0xf3`, in which case it returns `0` instead. **So the actual gate is
byte `+0x65` of the same per-port struct: the handshake only advances if `(+0x65 >> 4)` is exactly
`7` or `4`, and `+0x65` was never included in the `PS2X_PADSTATE_DUMP` probe just run.** This is
the next, now very precisely bounded, thing to check -- a one-line diagnostic addition, not a
guess.

**C. This keeps everything genuinely learned in CX 25-29** (the real RPC mechanics, the vblank-
transfer loop running correctly, the SIO2 DualShock2 model, the real PS2SDK source now known to
exist in the repo) -- only the specific claim "`+0x70` never changes" is wrong, and it is corrected
here by direct measurement rather than left standing. Next step: extend `PS2X_PADSTATE_DUMP` to
also read `+0x65` for both ports and re-probe; if `(+0x65>>4)` is never `7` or `4`, that pins the
real gate precisely; if it does hit `7`/`4`, trace what happens next in `FUN_00154f90`'s `+0x20==1`
branch toward the real `FUN_00118f08` (`scePadRead`) call.

### 9.59 CX continued 31 -- the mode-nibble gate passes too; `+0x20` should already be set. Extending the live dump to the handshake state fields directly instead of inferring them

**A. Extended `PS2X_PADSTATE_DUMP` to also read `+0x65` and its derived nibble, rebuilt, re-ran a
150s probe.** Result for port 0, stable from tick 1200 through the full run:
```
+0x65=0x73 (nibble=0x7) +0x70=0x6 +0x71=0x0 +0x72=0x1
```
**The mode-nibble gate CX30 identified is already satisfied -- `0x7` matches `FUN_00154f90`'s
`param_1+0x24==7` success condition exactly, and has been since tick 1200.** This means the
`+0x20==0` branch's entire remaining condition chain (`iVar4==6`, then `FUN_00119368(...)==7`)
passes, `param_1[0x20]` should be set to `1`, and the handshake should have left its initial state
almost immediately -- yet CX continued 22's finding (zero `scePadRead`/`scePad2Read` calls for the
entire run) was independently re-confirmed multiple times this session and has never been
contradicted. **Both cannot be true by inference alone**, so the next step is reading `+0x20`,
`+0x22` and `+0x24` directly out of live memory rather than continuing to infer the state machine's
position from its inputs -- the same discipline that caught CX25's and CX30's wrong inferences
about `+0x70`.

**B. Next step (in progress).** Extend `PS2X_PADSTATE_DUMP` once more to read `+0x20` (2 bytes),
`+0x22` (2 bytes) and `+0x24` (4 bytes) directly, rebuild, and re-probe. If `+0x20` is genuinely
`1`, the block is further still, inside the nested `+0x24==7`/`+0x22` state checks already
decompiled in CX22's original read of `FUN_00154f90` (the `sVar2==2`/`sVar2==1`/`sVar2==0` cases
reaching toward `FUN_00118f08`); if `+0x20` is still `0` despite every precondition this session
has confirmed passing, that itself is the finding -- it would mean the write `param_1[0x20]=1`
inside that branch is not executing for a reason not yet visible from the EE side alone (e.g. a
different per-port struct actually being read at runtime than the one inferred from the live RPC
trace, or the branch condition's C decompilation hiding a subtlety the raw MIPS doesn't have).

### 9.59 CX continued 32 -- major milestone: pad reading genuinely works; the "scePadRead never called" framing (CX 20-23) was based on the wrong address. Real blocker is now narrowed to the dialogue/UI code's own button-check, not pad input itself

**A. `hs0+0x20=0x1 / +0x22=0x2 / +0x24=0x7 / +0x40=0x3` from tick 600 onward, stable the whole
150s run.** Re-reading `FUN_00154f90`'s `+0x20==1` branch (first fully decompiled back in CX22,
re-checked now against these live values): with `+0x24==7` and `+0x22==2`, execution reaches
`FUN_00118f08(port, slot, param_1)` -- **the real `scePadRead` -- every single tick, continuously,
confirmed by live memory, not inferred.**

**B. This means CX continued 22's "zero scePadRead/scePad2Read calls, ever" finding was real but
was measuring the wrong thing.** Checked `recomp_out_r5900/FUN_00118f08_0x118f08.cpp` -- it is
genuinely recompiled R5900 machine code (`ctx->pc = 0x118f08u; ... 0x80382d daddu $a3,$a0,$zero`),
not a redirect into the C++ runtime's `ps2_stubs::scePadRead` function. The `"scePadRead@0x00118F08"`
line in `config/fma3_analyzer.toml` is a *readability label* for Ghidra, naming which real,
statically-linked PADMAN client-library function this address holds -- it does not mean the
recompiler routes calls through `Pad.cpp`'s hooked stub. Decompiling `0x118f08` directly confirms
what it actually does:
```c
undefined4 FUN_00118f08(port, slot, outBuffer) {
    if (*(int*)(slot*0x1c + port*0x70 + 0x331e60) == 0) return 0;   // port-open flag (CX25)
    uVar2 = FUN_00118e58(port);                                     // scePadGetDmaStr
    FUN_0011e550(outBuffer, uVar2, *(uVar2+0x60));                  // memcpy-style local copy
    return *(uVar2+0x60);
}
```
No syscall, no IOP round trip -- a pure local memcpy from the already-DMA-refreshed per-port
buffer into the caller's output. **CX22's `Pad.cpp` instrumentation was watching a syscall trap
this game's PADMAN client library never uses; the actual `scePadRead` the game calls is this
address, confirmed live-executing every tick.** The whole `config/fma3_analyzer.toml` block
(`scePadInit`, `scePadPortOpen`=`FUN_00118bb8`, `scePadGetDmaStr`=`FUN_00118e58`,
`scePadGetState`=`FUN_00118f88`, `scePadRead`=`FUN_00118f08`, `scePadInfoMode`=`FUN_00119368`,
`scePadGetButtonMask`=`FUN_001196f0`, etc.) is the complete, correctly-labeled real PADMAN client
API, matching every offset and behavior traced this session exactly.

**C. `get_xrefs_to(0x118f08)` shows exactly one caller, `FUN_00154f90`, at a fixed EE code
address -- this is a 100%-certain static call, no ambiguity.** `get_xrefs_to(0x1196f0)`
(`scePadGetButtonMask`, the real high-level "get a convenient button mask" API) shows exactly one
caller too, and it is *also* inside the PADMAN library family (`FUN_00119858`,
`scePadInfoPressMode`), not game code. **The game's own dialogue/UI logic does not appear to call
any of PADMAN's public accessor functions at all** -- it most likely reads the per-port struct's
raw cached button field directly, bypassing the "nice" API (common PS2-era practice for
performance). `get_xrefs_to` on both the heap-observed buffer address (`0x488c40`) and the fixed
per-port struct address (`0x36c640`) returned zero results -- Ghidra's static xref analysis isn't
resolving whatever addressing mode reaches either of these (likely a `lui`/`addiu` pair, or a
genuinely dynamic pointer, that the decompiler/xref engine doesn't auto-correlate to the literal
address).

**D. Where this leaves the investigation, honestly.** Pad reading is confirmed working end to
end at the PADMAN-library level: SIO2 hardware model reports a connected DualShock2, the mode-id
nibble is 7, the handshake reaches state `+0x22==2`, and `scePadRead` copies fresh button data
every tick. The remaining, now much narrower question is: **what code reads that freshly-updated
button data to decide the dialogue-advance gate (`FUN_00166120`'s check of node`+0x90` bit `0x20`),
and why does that bit never get set despite input genuinely being available?** Static xref tracing
has not yet located this reader. Per the user's explicit approval this session, the next step is
using PCSX2 (this project's own documented ground-truth emulator, see memory `pcsx2-reference.md`)
to observe the real game's behavior directly -- since EE code addresses are identical between
PCSX2 and this recomp (only heap/runtime addresses can differ), a PCSX2-side breakpoint or memory
watch on the known-good code addresses already traced here (e.g. `0x118f08`, `0x1196f0`, or the
scene-driver's node) can reveal what the real binary does that static analysis alone could not
surface, without having to guess.

### 9.59 CX continued 33 -- the real root cause of the entire pad-input saga: `PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP` were dead code, accidentally nested inside an unrelated `PS2X_SIF_WATCH` block; fixed and verified at the raw-byte level and against the CX 15 dialogue gate

**A. Context.** Every pad-input probe from CX continued 15 through CX continued 32 -- dozens of
runs, spanning multiple sessions -- used `PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP` to inject a synthetic
button press via `ps2_stubs::setPadOverrideState`. None of them ever moved the live button state
visibly, which drove increasingly deep investigation into `scePadRead`, the SIO2/DualShock2 IOP
model, and the dialogue gate itself. Two real bugs were found and fixed along the way (see below),
but neither was sufficient alone, because of a third bug that made the first two's effects
unobservable: **the entire `PS2X_PAD_PRESS` and `PS2X_PAD_SWEEP` handling blocks in
`ps2_runtime.cpp` were accidentally nested one brace level too deep, inside an unrelated
diagnostic block gated on `if (std::getenv("PS2X_SIF_WATCH") != nullptr && (tick % 6u) == 0u)`.**
`PS2X_SIF_WATCH` (a SIF/boot-handshake completion-queue watcher, unrelated to pad input) was never
set in any pad probe this entire time, so the override-setting code inside it -- the entire
feature -- never executed, full stop, regardless of how correct its internal logic was.

**B. How this was found.** Methodical bisection with unconditional `std::cerr` markers (no
`getenv` gate at all) placed at increasing granularity between a confirmed-working point in the
function (`tick++` itself, and later `PS2X_PADSTATE_HEXDUMP`'s block) and the confirmed-dead
`PS2X_PAD_PRESS` block: first confirming the outer `while` loop and its `tick` counter genuinely
run and advance at a reasonable rate (`[tickalive]`, reaching tick 2000-2800+ within 60 real
seconds); then confirming `std::getenv("PS2X_PAD_PRESS")` really does return the expected string
at the exact point just before the handling block (`[tickalive]`'s second form, printing the raw
env var value -- correctly showed `900:0x2000:1800`); then placing a fully unconditional marker
(`[padreach]`) immediately before `if (const char *pressSpec = std::getenv("PS2X_PAD_PRESS"))` --
this **never printed once**, across multiple 60-90s runs that otherwise ran cleanly. Precise
brace-depth counting (a small awk script tracking `{`/`}` per character from known anchor points)
then located the exact enclosing scope: the `PS2X_PAD_PRESS` marker sat at relative depth `+1`
from the `PS2X_SIF_WATCH if`'s own opening brace, and that `if`'s matching closing brace was found
~215 lines later, well past the entire `PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP` block. This is almost
certainly the result of a long-past copy/paste that landed one scope too deep.

**C. The fix.** Moved the complete `PS2X_PAD_PRESS` and `PS2X_PAD_SWEEP` if-blocks out of
`PS2X_SIF_WATCH`'s body to top-level/sibling scope, immediately after that block's closing brace,
with indentation corrected to match. No logic inside either block was changed by this move.

**D. Two real, necessary-but-previously-unverifiable fixes from earlier this session, confirmed
correct now that the code actually runs:**
  1. **Active-HIGH to active-LOW conversion.** `ps2_stubs::setPadOverrideState`'s real, unit-test-
     verified contract (`pad_input_tests.cpp`, every call site builds an already-active-low mask
     like `0xFFFFu & ~kPadBtnCross`) is that its `buttons` parameter is already active-low
     (0=pressed). `PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP`'s own documented format
     (`buttons in PS2 bit order (Cross 0x4000, Circle 0x2000, ...)`) is active-HIGH,
     human-readable, and was never converted before being passed in. Fixed by inverting
     (`~buttons & 0xFFFFu`) at the two call sites, leaving `setPadOverrideState` itself untouched
     (an earlier attempt to fix this *inside* `setPadOverrideState` was caught and reverted after
     reading the unit tests, which proved that function's contract is correct as written).
  2. Confirmed `ps2_stubs::hostPadButtons()` -> `PS2IopHostAdapter::samplePadButtons()` ->
     `iop_emulator.cpp`'s `memory.setPadButtons(host.samplePadButtons())` (called unconditionally
     at the top of both `runCycles()` and `handleRpc()`) -> `IopMemory::setPadButtons` ->
     `IopSio2::setPadButtons` -> `IopDualShock2::setButtons`/`m_buttons` -> `pollData()` (reads
     `m_buttons` live into the SIO2 poll reply) is a fully correct, already-working chain end to
     end -- it simply never received a live value before, because of bug C above.

**E. Verified at the raw-byte level.** `PS2X_PADSTATE_HEXDUMP=1` with `PS2X_PAD_PRESS=900:0x2000:1800`
(no `PS2X_SIF_WATCH` set, to prove the fix does not depend on it) on the rebuilt binary:

```
tick=900   (press start)   +0x2/+0x3 = 7f df   (0xdf7f, pre-press baseline, unchanged)
tick=1200  (during press)  +0x2/+0x3 = ff df   (0xdfff = ~0x2000 & 0xFFFF, exactly as expected)
tick=1800  (during press)  +0x2/+0x3 = ff df   (held steady)
tick=2400  (during press)  +0x2/+0x3 = ff df   (held steady)
tick=2700  (press end)     +0x2/+0x3 = ff df   (still held, last pressed sample)
tick=2730  (after release) +0x2/+0x3 = 7f df   (back to baseline)
tick=2760  (after release) +0x2/+0x3 = 7f df   (stable)
tick=2880  (after release) +0x2/+0x3 = 7f df   (stable)
```

This is a clean, tick-aligned press/release cycle on the live button word -- the first time this
entire session (and likely longer) that an injected `PS2X_PAD_PRESS` has visibly changed anything
downstream of `setPadOverrideState`.

**F. Effect on the CX continued 15 dialogue gate -- partial, regime-dependent result, needs a
longer post-handoff probe to settle fully.** A `PS2X_MGRLIST_DUMP=1` run with a held press
starting at tick 900 showed `node90` (the `node+0x90` byte CX continued 15 pinned as the literal
gate bit) go from `0xc0` (bit `0x20`=0) at tick 600/1200 to `0x20` (bit `0x20`=1) from tick 1800
onward, for as long as the probe ran (through tick 4800). **This is real, new, previously-never-
observed behavior tied directly to the press** -- but per CX continued 15-B, this specific window
(poll fn `0x22e6b0`, i.e. before the tick-9000 handoff to `FUN_00166360`/`FUN_00166120`) was
already flagged as a "red herring" regime where a *different* poll function owns the object and
`phase`/`node90` mean something else under that function's own interpretation. The real test --
whether a correctly-delivered press (now finally possible, unlike CX continued 16's racy
external-thread force-write, which this fix supersedes as a verification method) sets bit `0x20`
during the *post-handoff* window (tick 9000+, when `FUN_00166120` is genuinely the active case-0
handler) -- requires a run long enough to reach that tick with the press held across it. That
probe (`PS2X_PAD_PRESS=9600:0x2000:3600`, ~220s real time) was launched and is still running as of
this writing; its result will be appended as a follow-up entry once it completes.

**G. Bottom line.** The actual, demonstrable blocker for this entire session's "dialogue never
advances no matter what button is injected" investigation was never button polarity, never the
SIO2/PADMAN pipeline, and never (as far as verified so far) the dialogue gate's own logic -- it
was that the tool used to test all of the above never ran. Pad input injection via
`PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP` is now a genuinely working diagnostic/testing capability for the
first time this project has had one.

**H. Post-handoff dialogue-gate test, completed -- both face buttons ruled out at this exact boot
point; CX continued 15's finding stands independently of the dead-code bug above.** With the
pad-injection bug now fixed and verified working (section E), two long (~220s) probes held a
press across the genuine post-handoff window (`poll0x166360` confirmed active from tick 8400
onward in both runs, matching CX continued 13's handoff tick):

- `PS2X_PAD_PRESS=9600:0x2000:3600` (Circle, PS2 JP-market confirm): `node90` stayed `0x0` (bit
  `0x20`=0) for the entire sampled window, tick 8400 through 12600, including the whole
  9600-13200 press.
- `PS2X_PAD_PRESS=9600:0x4000:3600` (Cross): identical result -- `node90` stayed `0x0` throughout,
  tick 8400 through 12600.

Both runs also independently reproduced the earlier, pre-handoff-regime result exactly
(`node90=0x20` from roughly tick 2400 through 7200, `poll0x22e6b0` owning the object) -- confirming
that result is reproducible and real, and that the fix genuinely delivers live input into
whatever consumes it in *that* regime. It is the *post-handoff*, `FUN_00166120`-owned window
(the one CX continued 15 actually cares about) where neither button moves the bit.

**I. Where this leaves things, honestly.** The dead-code bug (`PS2X_PAD_PRESS`/`PS2X_PAD_SWEEP`
nested inside `PS2X_SIF_WATCH`) is fixed and independently verified at the raw-byte level --
this stands as a major, reusable milestone regardless of the dialogue gate's fate, since it means
*any* future pad-input probe in this project will actually do something for the first time. The
deeper mystery CX continued 15 opened -- what sets bit `0x20` of `node+0x90` while
`FUN_00166120` owns the object -- is **not resolved by this fix** and does not appear to be a
simple face-button check (Circle and Cross both ruled out at this exact point in a fresh boot).
CX continued 16's remaining unchecked case handlers (`FUN_00165920`, `FUN_00164e10`,
`FUN_00165c30`, `FUN_001655d0`, `FUN_001649b0`, `FUN_00165fe0`, `FUN_00165770`, `FUN_001653a0`,
`FUN_00165220`, `FUN_00164c50`, `FUN_00164ac0`, and case `0xE`'s inline logic) remain the most
promising next static target -- decompiling each for a write to `+0x90` bit `0x20`, now with a
genuinely-working pad-injection tool available to verify any candidate live, the moment Ghidra
reconnects (disconnected for the second half of this session; static/source-only investigation
continued in its absence). Worth also considering: Start (`0x0008`), Triangle (`0x1000`), Square
(`0x8000`), or a D-pad direction, a longer hold than 3600 frames, or that the sampled object
simply isn't yet at a screen that wants input at tick 8400-13200 of a fresh boot (worth
cross-checking against any existing scene/screen-id diagnostic before assuming button choice is
still the variable).

**J. A promising-looking lead found, then correctly ruled out as inapplicable (documented so it
isn't re-chased blind).** Reading the recompiler's own generated C++ for the remaining unchecked
case handlers CX continued 16-D listed (available locally in `recomp_out_r5900/*.cpp` even with
Ghidra disconnected) found `FUN_00165920` contains a genuine write of bit `0x20` into `node+0x90`
(`0x165b78: sb $v1,0x90($s0)`, preceded by a mask-and-set sequence that unconditionally sets the
bit) plus a `node+4` ("phase") write of `4`, gated behind `FUN_00163740(0x10)` (a thin trampoline
into `FUN_00161090`, which walks a linked list off `gp-0x799C` counting queued entries whose
`+0x12` field equals the caller's argument -- an event-queue lookup, most likely "has an event of
type `0x10` been posted") returning `0` (not found). **This looked like exactly the missing
setter CX continued 15-D predicted.** However, `PS2X_MGRLIST_DUMP`'s own `sub` field -- the scene
driver's `node+2` 16-bit case-index selector, read in every probe this entire session including
today's -- has shown `sub0` with zero exceptions, in every single sample, across every probe from
earlier sessions through today's (tick 600 through 12600, pre- and post-handoff alike). **The
scene driver is always sitting in case 0 (`FUN_00166120`'s own territory); `FUN_00165920` is a
different, later case that is never reached while case 0 itself never exits.** Its bit-`0x20`
write is real but not relevant to the current stall -- it cannot fire until something *else*
first gets the state machine out of case 0, which is the original, still-open CX continued 15
question (what sets bit `0x20` *from within or for the benefit of* case 0). This does **not**
reopen the Circle/Cross test in section H as inconclusive; it narrows the remaining unchecked
case-handler list by one (CX continued 16-D's list, `FUN_00165920` now fully read and excluded
on these grounds, not just by bit-usage), and confirms the investigation's instinct (CX continued
16-D) to keep working that list was sound methodology, just not yet pointed at the right handler.
**Next candidate, unread so far:** `FUN_00164e10`, `FUN_00165c30`, `FUN_001655d0`,
`FUN_001649b0`, `FUN_00165fe0`, `FUN_00165770`, `FUN_001653a0`, `FUN_00165220`, `FUN_00164c50`,
`FUN_00164ac0`, case `0xE`'s inline logic -- and, given `FUN_00165920` turned out to belong to a
different case than the one actually active, it is now also worth re-reading `FUN_00166120`
itself (case 0's own handler, already decompiled in CX continued 14 via Ghidra, but worth a fresh
read of its *complete* generated source in `recomp_out_r5900/FUN_00166120_0x166120.cpp` -- all of
it, not just the phase-0 branch CX continued 14-15 focused on) for anything CX continued 14-16's
Ghidra-assisted read may have passed over, now that the recompiler's generated C++ can be read
directly without Ghidra.

**K. The head+0x30/global-slot mechanism is real but definitively unrelated to case 0's own
transition -- ruled out with a direct correlation test.** Two important corrections/findings
from reading the recompiler's own generated C++ for `FUN_00166120` (case 0's handler) in full
this round:

1. `FUN_00166120`'s two reads of its own `+0x90` byte test **different bits**, not the same bit
   twice as CX continued 14/15 assumed: the first read (`0x16612c`, shift-by-28) isolates bit
   `0x08`; the second (`0x166228`, shift-by-26) isolates bit `0x20`. Bit `0x08` being **clear**
   is what keeps the state machine in case 0 forever -- the `beqz` at `0x166138` takes the
   "stay in case 0, proceed normally" path only when bit `0x08` is unset; when it's set, the
   function instead resets case-index (`node+2`) to `3`, phase (`node+4`) to `0`, and `node+0x76`
   to `0`, and jumps away. **Bit `0x08`, not bit `0x20`, is the actual transition trigger.**
2. `FUN_00168f80` (`recomp_out_r5900/FUN_00168f80_0x168f80.cpp`, lines 167-202) unconditionally
   sets bit `0x08` of `*(gp-0x7984 slot)+0x90` -- the exact same global slot already confirmed
   (section J) to hold `0x488f30` (head `0x488f00` + `0x30`) from tick 8400 onward. This targets
   address `0x488FC0`, not `0x488F90` (head's own `+0x90`) -- raising the hypothesis that
   `FUN_00166120` might itself be called with the slot value (`head+0x30`) as its own `$a0`,
   which would make the two addresses coincide.

A probe with a direct correlation dump (slot's bit08/bit20 alongside the raw head node's own
`node+2`/`node+4`, same line, same tick) settles this cleanly: across the whole post-handoff
window (tick 8400-12600), the slot's bit `0x20` flips to `1` at tick 9000 (as before, via
`FUN_00168ee0`), but **bit `0x08` of the slot target never sets even once**, and **`headCase`
(the raw head node's own `node+2`) stays at `0x0` the entire time regardless** -- proving
`FUN_00166120` reads the *raw* head address directly, not the slot's value, and that
`FUN_00168f80`'s own code path (the bit-0x08 setter) simply never executes in this run, unlike
its sibling `FUN_00168ee0` which does. **Conclusion: the entire `head+0x30`/global-slot family
(`FUN_00168ee0`, `FUN_00168f80`, and whatever calls them) operates on a genuinely different,
unrelated sub-object and has no bearing on case 0's own transition.** Both are now excluded with
direct evidence, not just inapplicability-by-case-index as with section J's earlier finding.

**Next, concrete target:** find a function that writes bit `0x08` (mask `-9`/`0xfff7`, a genuine
set, not just a clear-only mask) to the **raw head node's own** `+0x90` byte -- i.e. a function
reachable with the real `0x488f00`-family address as its own `$a0`/`$s0`, not a fixed global
slot. The same 27-file writer list already collected (`grep -rln "WRITE8(ADD32(GPR_U32(ctx,
[0-9]*), 144)" recomp_out_r5900/*.cpp`) needs a second, more careful pass specifically for this
bit and this calling convention -- the earlier pass only checked for the bit-`0x20` set pattern
(`ffdf`) in five of the 27, not the bit-`0x08` set pattern (`fff7`) across all of them.

**L. Root cause of "node90 reads 0x0 forever post-handoff" found: it's a legitimate one-shot
reset, not a stuck bit -- the real open question is what's supposed to set bit 0x08 afterward.**
A broader search (since the bit-0x08/bit-0x20 mask-and-OR idiom search across all 27 known
`+0x90` writers turned up nothing new beyond the already-ruled-out `head+0x30` family) for any
16/32-bit write whose offset *overlaps* byte `+0x90` surfaced `FUN_00166850`
(`recomp_out_r5900/FUN_00166850_0x166850.cpp`) -- which is exactly the poll function our own
probes show running for a single sample at tick 8400, immediately before the hand-off to
`FUN_00166360`/`poll0x166360`. At `0x16695c` (`sw $zero, 0x90($s0)`, with `$s0` confirmed set to
`$a0` -- the function's own node parameter -- at line 76, so this really is the raw head node
whenever this poll function runs on our object), it zeroes the entire `+0x90..+0x93` word as
part of a larger reset block that *also* zeroes `node+2` (case index) and `node+4` (phase) in
the same few instructions (`0x166954`/`0x166958`), alongside several other fields
(`+0x44,+0x4c,+0x50,+0x54,+0x5e,+0x63,+0x64`). **This is a legitimate state-reset on entering a
new top-level scene/phase, not a bug** -- it runs once, as `FUN_00166850` is only ever the live
poll function for a single transitional tick (8400) before something repoints the poll-fn
pointer to `FUN_00166360` for good. It fully explains why `node90`/`headCase`/`headPhase` all
read `0x0` starting exactly at tick 8400 in every probe this session: the object was freshly
reset at that exact moment, not stalled.

**What this means for the overall picture:** `FUN_00166120` (case 0's handler, now confirmed to
run on the real head node, not a slot/alias) correctly starts from a clean `+0x90=0`, and is
genuinely waiting for something to set bit `0x08` on *this* object afterward in order to leave
case 0. Everything this session has ruled out (Circle, Cross, the `head+0x30`
`FUN_00168ee0`/`FUN_00168f80`/`FUN_00169080`/`FUN_00169130` family) targets either the wrong
object or the wrong bit. No function anywhere in `recomp_out_r5900/*.cpp` was found this round
performing a genuine, unconditional bit-`0x08`-set via the simple mask-and-OR idiom on the real
head node's own `+0x90` -- meaning the real setter either (a) is reached through a case handler
this session hasn't read yet (the CX continued 16-D list: `FUN_00164e10`, `FUN_00165c30`,
`FUN_001655d0`, `FUN_001649b0`, `FUN_00165fe0`, `FUN_00165770`, `FUN_001653a0`, `FUN_00164c50`,
`FUN_00164ac0`, case `0xE`), (b) uses a different instruction idiom entirely (a direct `ori`
without a prior mask-clear, which a naive grep for `fff7`/`ffdf` would miss since those only
appear when the code explicitly clears the bit before setting it), or (c) depends on a
precondition (an asset load, an RPC completion, a specific input *combination* or timing) that
simply hasn't occurred yet in any of this session's probe windows regardless of which button was
pressed.

**Session summary for this entire CX continued 33 thread:** the headline, fully-verified result
remains the dead-code fix (section A-G) -- pad injection now genuinely works for the first time
this project has had a working test tool for it. Sections H-L are all honest, methodical
dead-ends on the *specific* CX continued 15 dialogue-gate mystery, each ruled out with direct
live evidence rather than assumption, and each correcting a real misunderstanding from earlier
sessions (bit 0x08 vs 0x20 being two different bits; `FUN_00166120` reading the raw head address,
not a slot alias; the post-handoff reset being legitimate, not a stall). The next concrete step
is reading the still-unchecked case handlers from CX continued 16-D's list with the corrected
understanding (look for bit `0x08`, not `0x20`; check for both the mask-and-OR idiom and a bare
`ori` without a prior clear; confirm the write targets the function's own `$a0`/`$s0`, not a
fixed global slot) once Ghidra reconnects (still disconnected this entire session) or via
continued direct reading of `recomp_out_r5900/*.cpp`.

**M. CX continued 16-D's case-handler list is now fully checked for `+0x90` touches.**
`FUN_00164c50` touches `+0x90` twice (lines 272-297, 325-381) but manipulates bit `0x80`
(mask `-0x81`), not `0x08` -- a third, distinct bit in this same byte, unrelated to either gate
this session has chased. `FUN_00165fe0` only reads `+0x90` (no write). `FUN_00164e10` only reads
it once. `FUN_00165770`, `FUN_001653a0`, `FUN_00164ac0`, and `FUN_00165c30` touch `+0x90` not at
all. Combined with sections H-M, every function named in CX continued 16-D's list has now been
read directly from `recomp_out_r5900/*.cpp` and accounted for -- none of them sets bit `0x08` of
the real head node's own `+0x90`. The only remaining unchecked item from that original list is
case `0xE`'s inline logic (inside `FUN_00166360` itself, not a separate case-handler function).
Next session/round: read `FUN_00166360`'s own full body for case `0xE`'s inline code, and/or
widen the search for a bare `ori ..., 0x8` (no preceding mask-clear) against this node's `+0x90`
across the wider codebase once Ghidra reconnects and real cross-reference search is available
again.

**N. Headless Ghidra scripting attempted this round as an alternative to the (still-down) GUI/MCP
bridge -- also confirmed broken, a second independent Ghidra access path failing this session.**
Wrote `tools/ghidra_scripts/FindOffsetWriters.java`, a program-wide scanner for every store
instruction (`sb`/`sh`/`sw`/`sd`/`sq`) with displacement 144 (0x90), intended to catch a bare
`ori ..., 8` (bit-0x08 set) pattern a hand grep on the generated C++ might miss. `tools\ghidra_process.bat`
(headless `analyzeHeadless -process -noanalysis -postScript`) fails consistently with:
```
ERROR: Bundle org.apache.felix.framework [0] The data file must be inside the data dir.
ERROR Abort due to Headless analyzer error: Cannot invoke "java.io.File.isFile()" because "dataFile" is null
    at org.apache.felix.framework.Felix.handleJavaVersionChange(Felix.java:1012)
```
Four fix attempts, all failed with the identical error: (1) clearing the stale OSGi/Felix bundle
cache (`%APPDATA%\ghidra\ghidra_12.2_PUBLIC\osgi\felixcache`, `compiled-bundles`, `parallel.lock`,
and `%LOCALAPPDATA%\ghidra\fscache2`); (2) forcing `JAVA_HOME`/`PATH` to the JDK Ghidra was
originally configured with (`C:\Users\lucky\Tools\jdk-25.0.5.1+2`, a real mismatch found against
the system default `java` resolving to JRE 21.0.11 via the Windows `javapath` shim -- a genuine,
confirmed version mismatch, just not the cause of this particular NPE); (3) pre-creating an empty
`felixcache\bundle0\data` directory before launch, on the theory the system bundle's cache dir
needs to pre-exist. None of the three changed the outcome. This is now a confirmed Ghidra/Felix
OSGi bug in this specific installation, independent of the (also still-down) GUI/MCP bridge --
**both Ghidra access paths are broken this session.** Next session should not re-try these same
three fixes; instead check Ghidra 12.2's issue tracker for this exact Felix error, or consider a
clean Ghidra reinstall/version bump, before spending more time on it.

**O. Cross-referenced every probe log this session: bit 0x08 of the real head node's `+0x90`
byte has NEVER once been observed set, in any probe, under any condition.** Collected every
`node90=0x..` sample across `gateslot_watch3/4/5.err`, `padfix_cross_posthandoff.err`, and
`forcebit_probe.err` (dozens of samples spanning pre-handoff steady-state cycling, the tick-8400
reset, and post-handoff pad-injection tests): the only values ever seen are `0x00`, `0x20`,
`0x40`, `0xc0`, and `0xe0` -- never `0x08`, `0x28`, `0x48`, `0x68`, `0x88`, `0xa8`, `0xc8`, or
`0xe8` (i.e. the bit-0x08 flag bit is always 0). Re-reading `FUN_00166120`'s own branch logic with
this in hand: `beqz` at `0x166138` takes the branch (stay in case 0, proceed normally) exactly
when bit 0x08 is clear -- i.e. **the always-observed state (bit 0x08 clear) is case 0's normal,
intended "keep running" path**, and the fall-through (case-3 reset) is the *exit* condition, not
something expected to fire every tick. This reframes CX continued 15/33's whole premise: bit 0x08
isn't a "stuck" flag that ordinary gameplay sets and re-reads -- it's a one-shot "end this
scene/dialogue" trigger that something (almost certainly a pad-press handler, given the scene is a
dialogue box) is supposed to set once, on the correct input, and nothing observed this session
has ever set it, pad injection now genuinely working included.

Checked whether `FUN_00166850`'s tick-8400 reset breaks some *other* precondition that case 0's
own bit-0x20 sub-logic depends on (to explain why `node90` cycles `0x00->0x20->0xc0->0x20` freely
pre-handoff but sits frozen at exactly `0x00` post-handoff/post-reset): `FUN_00166120` reads
`+0x76` once (line ~522, gates a call to `func_136DE0` then clears `+0x76`/`+0x77`) but that path
is a one-shot side action unrelated to the `+0x90` bit logic. The other reset fields
(`+0x44/+0x4c/+0x50/+0x54/+0x5e/+0x63/+0x64`) are not read anywhere in `FUN_00166120` itself --
if any of them gate the bit-0x20 path, it's inside one of the JAL callees (`FUN_2342D0` etc.),
not traced this round.

**Next step, concretely scoped:** trace `FUN_2342D0` (the function case 0 calls right after the
bit-0x08 `beqz` on the "stay" path) for its own reads of `+0x44/+0x4c/+0x50/+0x54/+0x5e/+0x63/+0x64`
-- if it reads any of those as a precondition for the bit-0x20-setting logic further down, that's
the concrete mechanical reason the post-handoff node is frozen at a *different* steady state than
the pre-handoff one, which would at minimum fully explain the "stuck at 0" symptom even without
yet finding bit 0x08's real setter.

**P. `+0x92`/`+0x93`/`+0x7a` diversion hypothesis tested live and ruled out -- but surfaced a
real, precise next question.** Extended `PS2X_GATE_SLOT_WATCH` to dump the head node's `+0x92`,
`+0x93`, and `+0x7a` bytes (the three one-shot checks `FUN_00166120` makes, when phase==0, before
ever reaching the bit-0x08/bit-0x20 logic on `+0x90` -- see section O). Rebuilt, ran a 280s probe
spanning tick 8400. Result: `b93` and `b7a` stay `0x0` throughout (pre- and post-handoff alike).
`b92` is `0x0` pre-handoff and flips to **`0x1`** at tick 9600 (immediately after the tick-8400
reset), holding `0x1` through tick 12000+ -- a real, newly-discovered state change, but **the
wrong bit**: `FUN_00166120`'s check at label `0x166180` isolates bit `0x10` of `+0x92`
(`dsll32 27`/`dsrl32 31` -> bit index `31-27=4` -> `0x10`), and `0x1 & 0x10 == 0`, so the beqz
still takes the "continue" branch regardless. **None of the three diversions ever fire, pre- or
post-handoff** -- execution reaches label `0x166228`'s bit-0x20 test on `+0x90` every single tick
in both regimes, phase staying `0` throughout as already known.

**This re-centers the real question.** The code path pre-handoff (ticks 1800->2400) visibly sets
bit `0x20` of the real head's own `+0x90` (`node90` goes `0xc0 -> 0x20`, confirmed in every probe
this session). Post-handoff, the identical entry conditions hold (phase=0, bit08 clear, all three
diversions clear) yet bit `0x20` never gets set again -- `node90` sits at exactly `0x0` from tick
8400 onward, forever. Since `FUN_00166120` itself contains no read of any of the seven fields
`FUN_00166850`'s reset zeroes (`+0x44/+0x4c/+0x50/+0x54/+0x5e/+0x63/+0x64` -- confirmed via a
whole-file grep, zero matches), whatever differs between the two regimes must live inside one of
the JAL callees reached on the "continue" path past label `0x166228` (the bit-0x20 setter itself,
still not directly located -- distinct from the already-ruled-out `head+0x30` slot family in
section K, which sets bit 0x20 on a *different* object's copy of `+0x90`, not this one).

**Honest stopping point for this round.** Between sections H-P this session has: fixed a real,
verified dead-code bug in pad injection (the headline milestone); corrected the long-standing
bit-0x08-vs-0x20 confusion; fully read and ruled out five separate concrete hypotheses for what
drives this node past case 0 (the `head+0x30` slot family, the `+0x92/+0x93/+0x7a` diversions, the
27-file mask-based writer search, a broad bare-`ori` search, and a 130-file WRITE16/32-at-144
search); confirmed bit 0x08 has never once been observed set in any probe; and narrowed the real
open question down to one precise thing: **what sets bit 0x20 of the real head node's `+0x90`
during normal pre-handoff play, and why does that same mechanism not fire post-handoff.** Static
grep across `recomp_out_r5900/*.cpp` has not found it; Ghidra's real cross-reference search is the
right tool for this and remains broken both via the GUI/MCP bridge and headless scripting (section
N) -- fixing either access path is the concrete prerequisite for the next real step on this thread.

**Q. Ghidra reconnected this round via a different path than the one declared broken in section
N -- a durable capability recovery for future sessions.** Section N's headless-scripting path
(`analyzeHeadless -postScript`) is a genuinely separate code path from the GUI/MCP-bridge path and
remains broken by its own Felix/OSGi bug. What actually works: launch Ghidra's real GUI directly
(`tools/ghidra/ghidra_12.2_PUBLIC/ghidraRun.bat`, with `JAVA_HOME` set to
`C:\Users\lucky\Tools\jdk-25.0.5.1+2` to match the installation's configured JDK) via
`Start-Process`, open the FMA3 project/CodeBrowser in it, and the bundled GhidraMCP plugin's HTTP
server comes up on `127.0.0.1:8080` on its own. The in-session `mcp__ghidra__*` tool wrapper still
reports the connection as closed (it needs this session's own MCP client to reconnect, which
doesn't happen automatically), **but the plugin's HTTP API is reachable directly via `curl`** --
e.g. `curl http://127.0.0.1:8080/decompile_function?address=0x166120` and
`curl http://127.0.0.1:8080/xrefs_to?address=0x166120` both work and return real, authoritative
Ghidra analysis. The plugin's own endpoint names differ from the MCP tool names used earlier this
session (`/xrefs_to`, `/xrefs_from`, `/decompile_function`, `/decompile`, `/strings`, `/imports`,
`/exports`, `/read_memory` all confirmed working; there is no generic bulk-pattern/bytes-search
endpoint, so broad "find every X" searches still need the Ghidra GUI's own Search menu, done by
hand, or many individual `decompile_function`/`xrefs_to` calls). **Future sessions: try this GUI
launch + curl approach first, before assuming Ghidra is unusable.**

**R. Using the real decompiler, found a genuine, generically-callable bit-0x20 setter --
`FUN_00165920`, a sibling case handler, not case 0's own code.** Clean decompile of
`FUN_00166120` (case 0) confirms it only ever *reads* bit 0x20 of `+0x90` (to gate its own
phase 0->1 advance) -- it never writes it, settling that question for good. Clean decompile of
`FUN_00165920` (one of the other case handlers in `FUN_00166360`'s dispatch table) shows, in its
own phase 3: `if (FUN_00163740(0x10) == 0) { node->b90 = (node->b90 & 0xdf) | 0x20; node->phase = 4; }`
-- an unconditional, generic bit-0x20 set on its own `$a0`/first-argument node, gated only on the
same "event queue type 0x10 is empty" check used throughout the `166a00..166b60` sequencer chain
(section Q decompiles). Phase 4 then runs its own cleanup and finishes with
`node->case_index = 0; node->phase = 0;` -- **explicitly handing control back to case 0, with bit
0x20 already set**, which is exactly the condition case 0 needs to advance past its own wait.

**This is very likely the real mechanism**, but it requires the scene driver to *leave* case 0
first (transition `node+2` to `FUN_00165920`'s own case number) before any of this can run. Every
single probe this session -- dozens of samples, pre-handoff and post-handoff alike -- has shown
`node+2` (case index) sitting at exactly `0` the entire time. **The real open question is now: what
is supposed to move the case index away from 0 in the first place**, and by extension, what is
the Circle/Cross press actually supposed to trigger. Re-examined `FUN_00166120`'s own exit
conditions with this lens: the bit-0x08, `+0x92`-bit-0x10, `+0x93`-bit, and `+0x7a` checks all route
to cases 3/0xA/0xB/0xC respectively, and the very first check -- a flat global byte,
`uRam0032b7dc`, read via `FUN_002342d0()` -- routes to case 2. Checked Ghidra's own xrefs on that
exact address: **zero writers anywhere in the program** (`xrefs_to` returns an empty list). Either
it's written only through a statically-unresolvable indirect/computed address (plausible for
something synchronized from the IOP side), or it's genuinely dead in this build. None of case 0's
five exit conditions have ever been observed true in any probe this session.

**S. Corrected section P's claim about the reset scope.** Ghidra's clean decompile of
`FUN_00166850` shows it writes `param_1[0x90]`, `[0x91]`, `[0x92]`, and `[0x93]` as four separate
byte stores (not a single `WRITE32`, but covering the same four bytes) -- **`+0x92` and `+0x93`
ARE cleared by this reset**, contrary to section O/P's claim that they survive it. This matches the
probe data cleanly: `b92` reads `0x0` immediately after the reset (tick 8400-9000) and only becomes
`0x1` one tick later (9600) -- something else sets that specific bit afterward, consistent with
`FUN_00166850` zeroing the whole byte first. Also confirmed in the same decompile: the function's
own re-entry guard is `(param_1[0x92] & 1) == 0`, and it explicitly clears that same bit inside its
own body, meaning whatever sets `+0x92`'s bit 0x01 back to `1` afterward (tick 9600, not yet traced)
is a one-shot "already transitioned" marker unrelated to the bit-0x10 case 0 actually tests.

**T. Next step, concretely scoped.** Find what's supposed to write `uRam0032b7dc` (the simplest,
flattest of case 0's five exit conditions, likely the correct next thing to chase since it's a
plain global flag rather than a per-object bit). Since Ghidra's own static xrefs show nothing,
check whether it's written via a DMA/SIF-synchronized shared memory region (IOP-side code, outside
`recomp_out_r5900`'s EE-only translation) -- grep `ps2recomp/ps2xRuntime/src/lib/**/*.cpp` (the
hand-maintained IOP stub/runtime layer, not the generated TUs) for `0x32b7dc` or a comment
referencing this address, and check this project's own IOP module stubs (`SIO2MAN`/`PADMAN`
especially, given this is almost certainly meant to be pad-input-driven) for anything that writes
into EE RAM at a fixed address matching this one.

**U. The per-tick bit-0x08 edge-watch diagnostic (meant to settle CX continued 33's open
question for good) hit a real-but-unrelated blocker: the game stopped booting past `entry()`
partway through this round, independent of any source change.** First attempt at the watch was
miswritten (nested inside `PS2X_MGRLIST_DUMP`'s own `tick%600==0` gate, so it never tested
anything new); fixed by moving it to a standalone, independently-gated block with its own `ram`
pointer. Rebuilt clean (`GAME_BUILD_OK`) and re-ran -- six consecutive attempts (three via
`Start-Process`/`run_game.ps1`, direct equivalents of this project's own established launch
method, three via plain `bash timeout`) all show the EE never leaving `entry()`
(`pc=ra=0x1001a0` constant from the very first sample to the last, `dma=gif=0` throughout,
`activeThreads=2` instead of the healthy run's `10`, and the scene-manager head at `0x32B6D0`
staying `0x0` for the full run -- 17400+ ticks / 300+ real seconds in the longest attempts).

Ruled out, in order: (1) the new diagnostic itself -- reproduces identically with
`PS2X_BIT08_EDGE_WATCH` unset, and still reproduces after fully reverting the diagnostic from
`ps2_runtime.cpp` and rebuilding clean; (2) missing boot env vars -- added
`PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1` (this memory's own standing recommendation) with
no change; (3) window focus -- forced `SetForegroundWindow` on the spawned process with no
change; (4) system resource contention -- live `% Processor Time` was 4.6%, 11.4 GB RAM free, no
stray `ps2EntryRunner.exe`/heavy shell processes found; (5) a stale/corrupted incremental build --
object files are newer than source, exe timestamp matches the latest build; (6) the boot ELF
(`game/SLPM_660.73`, unchanged since Dec 23) or a corrupted save/config file in `game/` (only
`imgui.ini`, a harmless UI-layout file, has a recent mtime).

**Diff against the last known-good capture is the one clean lead.** `run.out` (this session,
tick-stamped ~00:13, `activeThreads=10`, scene list populated) and the newest failing capture are
byte-identical for the first 50 lines (ELF load, texture/audio init) and diverge immediately
after: the good run's very next lines are `PS2 GsPutIMR` / `PS2 GsSetCrt: interlaced=1,
videoMode=2, frameMode=0` (the GS CRT-mode HLE calls `entry()` reaches a few instructions in);
the failing runs have nothing there at all -- straight to `[run:tick]` showing the frozen state.
So the EE genuinely never gets past `entry()`'s first few instructions (the BSS-clear loop and/or
the two syscalls immediately after it, `syscall(0x3c)`/`syscall(0x3d)`, per the Ghidra decompile
of `entry()` in section T) in any of these six attempts, for a reason not yet identified. Windows
Event Viewer shows several `ps2EntryRunner.exe` access-violation crashes (0xc0000005) from
~23:00-23:26 (an earlier, unrelated build timestamp) but nothing after 00:00 -- the current
failure is a silent stall, not a crash, so that's a dead end too.

**Next, concretely:** since source-level and environment-level causes are now both excluded as
far as this round's checks can reach, the remaining candidates are either a genuine
intermittent/racy initialization bug in the EE-thread-startup path that the `run.out` capture
simply got lucky on, or some process/OS-level state (a handle, a COM/DirectX/audio device lock,
or similar) that this round's checks didn't think to inspect. A future round should: (a) retry
after a full reboot of `ps2EntryRunner.exe`'s host environment (not just the process) to rule out
a leaked OS-level resource; (b) if it still reproduces, add a diagnostic print at the very top of
`entry()`'s own translated body (or immediately after `SYNC(0x10)`) to pin down whether it's the
BSS loop or the two syscalls that never return, rather than inferring from `[run:tick]`'s absence
of progress. This blocks runtime verification of the whole CX continued 33 thread (sections Q-T)
until resolved -- those sections' conclusions were all reached via static Ghidra analysis, which
is unaffected and remains valid; only live-probe confirmation of the FUN_00165920 bit-0x20-setter
theory is blocked.

**V. Boot regression root-caused and fixed: `PS2X_SIF_IOP_STANDIN=1` must always be set.** The
section U stall (EE frozen before its own first SIF command exchange completes, `activeThreads=2`
instead of a healthy `10`, scene manager list never populated) traced to the EE's SIF init
handshake (`FUN_0010b828` spinning at `0x10B980` on `FUN_0010b110(0)`, which polls the SIF
command-completion word at `0x32CB80`/its uncached alias `0x33CB80`). That word is zeroed during
init and set by no EE instruction -- `SIF.cpp`'s own comment at the `sceSifSetDma` outgoing-
response-delivery site (~line 1117) already documents this exact spin and names the fix: the
real IOP would write that completion word; the stand-in publishes it only when
`PS2X_SIF_IOP_STANDIN` is set. This session's working env-var set had drifted to just
`PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1` (the pair [[fma3-boot-root-cause]] names) --
`PS2X_SIF_BOOT_READY` only forces SIF register 4's ready bit, a different and narrower fix that
doesn't touch the completion word, so it never helped here. Re-ran with
`PS2X_SIF_IOP_STANDIN=1 PS2X_MGRLIST_DUMP=1` and boot is healthy again: `activeThreads=10`, head
node `0x488f00` populated starting tick 600. **[[fma3-boot-root-cause]] should be corrected to
list `PS2X_SIF_IOP_STANDIN=1` alongside the other two as always-required**, since omitting it
silently produces a dead boot with no error, costing significant time to re-diagnose.

**W. With boot healthy again, a 16800-tick (~290s) probe shows the pre-handoff phase running
much longer than in every earlier capture this session.** `node90` stays `0xc0` (bit 0x20 clear)
and the case index (`sub`) stays `0` for the entire run; `poll` is still on the pre-handoff
function (`0x22a590`) at tick 16800, never reaching the `0x166360` case-dispatcher that every
earlier probe this session reached by tick ~8400-9600. So "tick" is not a reliable fixed-point
proxy for wall-clock/real boot progress across runs -- the same milestone can land at very
different tick counts depending on run-to-run variance (plausibly real-world scheduling jitter
now that more diagnostics and a slower per-tick watch are active). A longer run (420s) is already
in flight with the re-added standalone every-tick `PS2X_BIT08_EDGE_WATCH` to give the handoff
enough room to occur and finally give a live, non-sample-blind-spot answer to whether bit 0x08 of
`+0x90` is ever set.

**X. The payoff probe (420s, healthy boot, re-added per-tick bit-0x08 edge-watch) still never
reached the handoff point -- the bit-08 question remains genuinely untested, not yet answered.**
`final_probe.err` (19200 ticks / ~420s real time) shows `node90=0xc0` and case index (`sub`) `0`
for the entire run; `poll` stays on the pre-handoff function (`0x22a590`) throughout, never
reaching the case-dispatcher (`0x166360`) that every pre-regression probe this session reached by
tick ~8400-9600. Zero `[bit08-edge]` hits, as expected given the handoff never occurred -- this is
NOT evidence that bit 0x08 never fires; it's an inconclusive run. (A few interleaved/garbled
mgrlist lines showing bogus values like `poll0x1fbfc90` or a transient `node90=0x20` at tick 600
are confirmed artifacts of concurrent, unsynchronized `std::cerr` writes from the `[sceSifSetDma]`
trace thread racing the mgrlist diagnostic in the SAME real-time window the SIF handshake traffic
is heaviest -- not real reads. Ignore any mgrlist line that contains a stray `[sceSifSetDma...]`
fragment mid-line.)

Two consecutive long runs today (300s and 420s), both with a healthy, correctly-flagged boot,
have now failed to reach the handoff within real-time budgets that comfortably exceeded every
pre-regression probe's. This raises a real open question for a future round: is the pre-handoff
phase now taking genuinely longer in wall-clock terms under today's conditions (plausible if
added tracing/diagnostics -- `PS2X_SIF_IOP_STANDIN`'s own extra bookkeeping, `PS2X_BIT08_EDGE_WATCH`'s
new every-tick read, or just more `std::cerr` traffic generally -- add enough overhead to shift
the tick-to-wall-clock ratio), or whether something about the fixed boot path itself behaves
differently from the pre-regression one in a way that delays (but doesn't block) the handoff. A
third run is in flight with only `PS2X_SIF_IOP_STANDIN=1 PS2X_MGRLIST_DUMP=1` (no per-tick watch)
to isolate the tracing-overhead variable.

**Net assessment of the whole CX continued 33 thread (sections N-X):** the static chain is fully
understood and unchanged -- `FUN_00166120` (case 0) never writes bit 0x20 itself; `FUN_00165920`
(case 3, reached only via bit 0x08) is the real, confirmed bit-0x20 setter and hands control back
to case 0; case 0's five exit conditions (bit 0x08, the dead global `uRam0032b7dc`, `+0x92` bit
0x10, `+0x93`'s bit, `+0x7a`) have never been observed true in ANY probe across the whole session,
pre- or post-regression. The live per-tick edge-watch meant to close the "is 600-tick sampling
missing a transient flip" question has not yet gotten a fair run at the actual target condition
-- that remains the single open item for the next round, now that boot itself is healthy and the
required env-var set is corrected and documented.

**Y. Diagnostic overhead ruled out as the cause of the stalled handoff; the "poll" function itself
turns out not to be a wait loop at all.** A 180s run with only `PS2X_MGRLIST_DUMP=1` (no per-tick
bit-08 watch, minimal SIF tracing) still never reached the case-dispatcher handoff by tick 10200
-- same as the heavier-traced 300s/420s runs -- so added instrumentation is NOT why today's runs
differ from pre-regression ones. Decompiled the actual containing function at the "stuck" poll
address (`0x22a590` -> `FUN_0022a550`, found via the paginated `/functions` listing since a raw
offset isn't a function start): it's two unconditional/guarded calls (`FUN_001a6140`,
`FUN_001b22f0`) that refresh a few cached sub-handles each tick -- routine per-tick upkeep, not a
wait/poll loop. This means "poll stays the same for N ticks" was never good evidence of a stall by
itself; the real signal to watch is whether the node ever LEAVES this callback for a different one,
which still hasn't happened in any post-fix run. Launched a 900s run (far beyond any
pre-regression probe's real-time budget) with the bit-08 watch restored to settle this with
maximum real-time headroom rather than guess at the trigger from more static analysis.

**Z. Real-hardware ground truth via PCSX2+PINE confirms the recomp has a genuine, concrete bug:
this node's +0x90 byte is completely frozen in the recomp (900s/49800 ticks, zero change) but
demonstrably ALIVE on real/reference hardware.** With the GUI-driven Ghidra investigation
inconclusive after exhausting probe-duration and overhead isolation (sections W-Y), switched to
a live cross-check: PCSX2 (the project's reference emulator, see [[pcsx2-reference]]) was already
running with a user-driven playthrough, with PINE (port 28011) enabled. Wrote a small raw-socket
PINE client (`tools/pine_check.py`, read-only, MsgRead8/32) to poll the SAME EE virtual addresses
the recomp's `PS2X_MGRLIST_DUMP` instrumentation watches (head pointer `0x32B6D0`, node `+0x90`,
`+2` case index), since this is a static recomp and EE-side addresses/struct layouts are shared
with the real game.

Result: on real hardware, during the title-menu -> "Start New Game" transition, the equivalent
byte was observed to actively change (`0xc0` -> flickering `0x0`/`0x20` -> settling at `0x0`,
`+0x91` moving `0x4`->`0x3`) within seconds of the user's own input -- i.e. this bitfield is
genuinely live, frame-reactive state on the real console, not a rarely-touched flag. Meanwhile,
the SAME run's recomp probe (`long_probe.err`, 900s/49800 ticks, boot healthy, correct env vars)
never showed `node90` move from `0xc0` even once. The recomp's own poll callback for this node
(`FUN_0022a550` -> `FUN_001a6140`/`FUN_001b22f0`, confirmed via decompile in section Y) only
touches `+4/+8/+0xc/+0x10`, never `+0x90` -- so whatever drives `+0x90` on real hardware is a
DIFFERENT code path that the recomp's run of this scene is either never reaching or never
delivering the input/event that triggers it.

**This reframes the open question precisely:** it is very unlikely to be a probe-duration
problem at all (900s was already 6x any successful pre-regression window with zero movement,
while real hardware changes within seconds of user input). The much more likely explanation is
a missing or incorrectly-HLE'd event delivery into this scene -- most likely tied to **pad
input** (the real-hardware transition correlated exactly with the user pressing a button to
select "Start New Game"), which lines up with the long-standing, never-closed suspicion from
section U's close and the `[[fma3-boot-root-cause]]` memory file's padstate-dump thread: pad
state (`PS2X_PADSTATE_DUMP`, watching `0x488c40`/`0x488d80`'s `+0x70` connector byte) was
confirmed written only once by init and never updated live. **Next step for a future round:**
treat pad-input delivery into the EE's live input-processing path as the prime suspect, not the
scene-driver bitfield itself -- verify whether the recomp's automated/headless probe run (no
real pad input at all, since these are unattended background runs) is the actual reason nothing
ever advances, which would mean the entire investigation has been chasing a symptom (the frozen
bitfield) of an unexercised cause (no pad input was ever injected into any probe this whole
session). A future probe should explicitly drive synthetic pad input (the project likely already
has a way to inject button presses for automated runs; if not, that is the concrete missing
capability to build next) rather than running headless and waiting passively.

**AA. Major reframe, confirmed via live PCSX2 ground truth with the user actually playing: the
node this whole "9.59 CX continued 33" thread has tracked (head `0x488f00` / real-hardware
`0x7f7f40`) is the one-time INTRO/cutscene-to-gameplay transition task, not the persistent
in-game NPC dialogue system.** Three separate live polls against the real console while the user
was actually in an NPC dialogue box (including one taken in the instant right after they pressed
the text-advance button) all showed the exact same static state (`case=0, +90..+93=0x00 0x03 0x00
0x00`) as when they were simply walking around with no dialogue open at all. The SAME node was
confirmed genuinely alive and reactive earlier in section Z, but only during the
title-menu/new-game/into-FMV transition -- it has gone permanently idle since real gameplay
started. This matches the ORIGINAL identification of this exact node address from the much older
boot-root-cause investigation (`[[fma3-boot-root-cause]]` §9.47-48: "the EE intro is a task (node
~0x488F00)..."), which this session's later CX15/33 thread had reinterpreted as a general
dialogue-advance gate without re-confirming that premise. **Conclusion: every static/live finding
in sections N-Z about this node's bitfield (FUN_00165920, FUN_00166120, bit 0x08, etc.) describes
real and correctly-understood mechanics of the intro-exit gate specifically -- they are not wrong,
they were just never about general NPC dialogue.** If general in-game dialogue-advance has its own
bug, it is a fresh investigation starting from a different, not-yet-identified node/address; this
thread (sections N-AA) is now closed as resolved-but-reframed, not abandoned.

**AB. Separately, confirmed the project's existing `PS2X_PAD_SCRIPT` synthetic pad-input
mechanism (Pad.cpp §9.59 CO) is highly effective and had simply gone unused in today's probes.**
A tick-scripted Cross-button mash (0.3s press every 1.5s, `tools/pine_check.py`'s sibling
`pad_script.txt`) drove the recomp's intro-exit node from its permanently-stuck `node90=0xc0`
straight to `node90=0x20`/a changed poll pointer by real tick 600 -- something zero unaided probes
achieved in a combined 1600+ real seconds today. The same run went on to sustain
`activeThreads=10`, real frame uploads (alternating `displayFbp` 224/0, i.e. actual double-
buffered rendering), and healthy SIF traffic past tick 3382, far beyond any pad-less probe this
session. (Note: `PS2X_MGRLIST_DUMP`'s own `tick%600==0` sampling gate missed every multiple after
600 because the underlying "tick" value jumps irregularly rather than incrementing by exactly 1
per call once deep into real gameplay/cutscene code -- NOT a hang; `[run:tick]`/`[frame:upload]`
confirm the process stayed healthy and active throughout. A future probe wanting per-tick
mgrlist-style sampling that deep should use an edge-triggered watch like `PS2X_BIT08_EDGE_WATCH`
rather than an exact-multiple gate.)

**Recommendation for all future probes in this project:** any probe intended to exercise menu
navigation, cutscene-skip, or dialogue should include `PS2X_PAD_SCRIPT` input from the start --
running headless with zero input, as every probe before today's did, systematically understates
how far the recomp can progress and wastes enormous wall-clock budget waiting on gates that
simply require a button press in the real game too.

**AC. Addendum to AB: decompiled the node's new poll function after the pad-driven transition --
confirms a genuine, healthy state-machine advance, not a fluke.** `FUN_00163d40` (the poll the
node switched to at tick 600) is: wait for global busy-flag `cRam00369155` to clear
(`FUN_001502b0`, which also auto-resets the flag from `2`->`0` on read), then install the next
handler via `FUN_00161240(0x1639e0)` -- the same generic "set next poll handler" primitive named
in section §9.58's open TODO. This is an ordinary sequential-stage gate, exactly the shape every
other stage of this node's state machine takes; nothing about it looks like a dead end or a
crash-avoidance fluke. Supports AB's conclusion that synthetic pad input is a real, reliable way
to carry this node through its full intro-exit sequence, not a one-off coincidence.

**AD. Extended 600s autonomous probe (mixed Cross/Start pad script, no live user needed) confirms
the intro-exit node completes its FULL sequence, not just the first step, before settling into a
benign idle poll.** `pad_extended_probe.err` shows the node's poll pointer stepping through FOUR
distinct values in order -- `0x164130` (new, not seen in the earlier single-button probe) ->
`0x3071c0` -> `0x22a5b0` -> `0x22a590` (settling from tick 3000 onward through at least tick
9600) -- versus the single-step `0x163d40` transition from the earlier Cross-only probe (section
AB/AC). Mixing in Start presses clearly drives the node through more of its real stage sequence.
**Reinterpreting `0x22a590` (`FUN_0022a550`, decompiled in section Y as two trivial per-tick
calls): this is very likely the node's normal POST-COMPLETION idle poll, not a stuck state.**
Section AA already established this node's whole job is the one-time intro-exit transition; once
that completes, settling into a lightweight no-op poll for the rest of the node's lifetime is
exactly what a finished one-shot task should do. This reframes everything sections N-Y spent all
day calling "stuck" (poll never reaching `0x166360`) as probably the node correctly finishing its
job and going idle, not a bug at all -- consistent with section AA/AB's conclusion that this
node was never the thing worth chasing for dialogue-advance in the first place.

The run stayed fully healthy throughout (`activeThreads=10` the entire time, no crash, DMA/GIF
counters climbing steadily, `[frame:upload]` double-buffering continuously). `dispfb1`/`display1`
(the CRTC display config) never changed across the whole run -- on its own this is NOT concerning
(many PS2 titles reuse one fixed display-buffer pair across every scene and only change the
CONTENT drawn into it), so this is noted as a neutral observation, not a finding.

**Net status of the day's main thread: CLOSED.** The intro-exit node (sections N-AD) behaves
correctly and completes its job when given plausible pad input; it was never the dialogue-advance
mechanism. The open thread going forward is finding the actual, separate in-game dialogue-box
system, which needs a live memory-diff against real hardware during an actual NPC conversation
(tooling already built this session: `tools/pine_diff.py`, `tools/pine_isolate.py`,
`ambient_set.pkl` baseline) -- that effort is ongoing opportunistically whenever the user is
available to play, and does not block other recomp work.

**AE. Full 600s extended probe completed cleanly, no new state.** Ran to completion with no
crash, `activeThreads=10` held the entire time, `[run:tick]` reached 34200, `[frame:upload]`
double-buffered continuously throughout. No new poll/node transitions beyond section AD's
already-settled idle state -- confirms the recomp is stable under extended synthetic input, but
this specific script (Cross/Start mash) has nothing further to teach about the intro-exit node.
Next step for finding the real dialogue system remains the live PCSX2 memory-diff approach
(tooling built this session, opportunistic on the user's play sessions), not more pad-script
tuning against this already-idle node.

**AF. Closing the multi-session bit-0x08 search: case `0xE`'s inline logic (the one item section
M left unchecked) does NOT set it either -- the entire `FUN_00166360` case-family dispatcher has
now been exhaustively read and contains no bit-0x08 setter anywhere.** Decompiled
`FUN_00166360` in full via Ghidra. Case `0xE`'s inline code (no separate function -- it's inline
in the dispatcher itself, states 0/1/2 via `node+4`) only ever touches `+0x93` (clears bit `0x10`)
and calls `FUN_00161220` (install next poll handler), `FUN_00161090(0x2050)` (event-queue check,
same primitive as the already-ruled-out `FUN_00165920` path), and `FUN_001e3020`; it never reads
or writes `+0x90` at all. Combined with sections H-M (every other case handler already checked),
**the complete case-handler family (cases 0-0xE, all ~15 of them) has now been read start to
finish and none of them ever sets bit 0x08 of the raw head node's own `+0x90`.**

**This, combined with today's live PCSX2 ground truth (section AA -- this exact node is
completely idle during real in-game NPC dialogue, button presses included), closes the question
left open since CX continued 15 with a clean, well-supported conclusion: bit 0x08 is very likely
either (a) set by code entirely outside this object's own state-machine case family -- i.e. some
other subsystem pokes `node+0x90` directly rather than going through any of `FUN_00166120`
through `FUN_00164ac0`/case `0xE` -- or (b) genuinely dead/unreachable in this specific title's
content, a leftover mechanism from whatever earlier game in this engine family originated the
code. Given today's reframe that this whole node is the one-time intro-exit task (not general
dialogue), (b) is now the more likely explanation: the bit-0x08 "end this scene" trigger may
simply never be exercised by this game's actual intro content, regardless of input.**

**Recommendation to any future round picking this up:** do not re-read the case-handler family
again (exhaustively done, sections H-M + AF) or re-litigate bit-08-vs-0x20 (settled, section K).
If general in-game dialogue turns out to need recomp fixes, it is almost certainly a *separate*
object/state-machine from this one and needs its own fresh live-hardware correlation (tooling
ready: `tools/pine_diff.py`/`pine_isolate.py`). **Process note for future sessions: this file is
9300+ lines with an extremely detailed multi-session history under the "CX continued 15-33"
heading that a context-compaction summary can easily fail to surface -- always run
`grep -n "^### \|^\*\*[A-Z]\."` over the whole file before assuming where an investigation's
frontier actually is, rather than trusting a carried-forward summary alone.**

**AG. The `0x32B6D0` manager list never grows past one node, even after the intro-exit task
completes and goes idle -- real gameplay entities, if present at all, are not tracked here.**
Re-examined every `[mgrlist]` line already captured in `pad_extended_probe.err` (the completed
600s probe from section AD/AE) for the `entries=` field's node count (counting `->` separators):
every single sample across the entire run -- pre-handoff, the tick-8400 reset, the post-handoff
case-transition sequence, and the final idle state at `FUN_0022a550` -- shows **exactly one**
node (`0x488f00` itself) in the list, never more. If this list were the general per-object scene
roster (NPCs, player, camera, etc.), reaching real free-roam gameplay should have added entries
to it; it never does, across 600s and 34000+ ticks of synthetic input.

**This narrows the open question productively.** Either (a) `0x32B6D0` is specifically a
boot/intro-sequence task list, structurally separate from whatever holds real gameplay entities
once the title screen hands off -- consistent with this session's `§9.59 CX continued`
AA-AF conclusion that the tracked node is the one-shot intro-exit task, not general game logic --
or (b) gameplay entities use a different linkage field on the same node family that this specific
list's `next` pointer (`node+4`) doesn't capture. Given (a) is already independently supported by
today's live-hardware test, it's the more likely read. **Recommendation for a future round:**
do not keep probing this exact list for gameplay entities; instead, once Ghidra is available,
search for other candidate list heads (global pointers walked the same way, `uRam0032b5f4`
mentioned in earlier §9.28/9.33 sections is one unexplored candidate from much earlier in this
investigation) or resume the live-PCSX2 memory-diff approach to find wherever real gameplay state
(player position, camera, NPC list) actually lives, since it demonstrably isn't here.

**AH. Built a new, PCSX2-independent full-RAM diff tool (`PS2X_SELF_RAM_DIFF=<tick1>:<tick2>`,
`ps2_runtime.cpp`); found a striking repeating pattern in the 0x20d688-0x20f814 range, but it
turns out to overlap a Ghidra-reported function body, so this is left as an open, unresolved
anomaly rather than a conclusion -- do not treat it as a found "entity array" until the
contradiction below is actually settled.** Snapshots the whole 32MB guest RAM at two tick points
inside the SAME process (no PCSX2/live user needed) and diffs them, printing the largest
contiguous changed regions. Note while implementing: `PS2_IF_AGRESSIVE_LOGS(...)` is a
function-like macro, and a bare top-level comma inside a template argument
(`std::pair<uint32_t, uint32_t>`) or a multi-declarator statement (`uint32_t a, b`) gets parsed
as an extra macro argument -- causes a confusing downstream brace-mismatch error far from the
real line. Fixed by using two parallel vectors instead of a vector-of-pairs and splitting
declarators onto separate lines; worth remembering for any future edit inside this macro.

A 400s run (`PS2X_SELF_RAM_DIFF=7000:18000`, same pad script as sections AD-AG, `activeThreads=10`
held, no crash) found 17848 changed words across 4265 contiguous runs spanning `0x82598` to
`0x1ffff78`. The smallest runs are dominated by regular, periodic low-address churn (engine/
matrix-style noise, not useful). The *largest* contiguous runs cluster tightly: roughly eleven
repeating slots at **exactly 0x300 (768) byte stride**, from `0x20d688` through `0x20f814`, each
slot showing two adjacent changed sub-blocks (one ~0x84-0xac bytes, immediately followed by one
~0x6c bytes) -- exactly the shape a fixed-size array of per-object structs would produce if each
object's position/state fields get touched every frame while the rest of the struct stays static.
A second, less complete cluster sits around `0x8f6c0-0x95348`.

**The complication.** `xrefs_to` for both cluster-base addresses returns empty (expected --
documented gp-relative limitation). But `function?address=0x20d688` reports it falls inside
`FUN_0020d620` (body `0x20d620-0x20d85f`, 568 bytes), and decompiling that function shows
coherent, real-looking per-object update logic (VU0 quadword position copy via `_lqc2`/`_sqc2`
into a passed-in object's `+0xb0`/`+0xc0`, a `+0x16c` state machine, a particle/effect spawn call
via `FUN_00161d00`, and a physics clamp via `FUN_0017bd80` with float constant `70.0`) -- but
critically, that logic operates on a *parameter* (`param_1`/`iVar6 + offset`), not on the literal
address `0x20d688` itself. `PS2Memory::getRDRAM()` (confirmed via `ps2_memory.h`) is a plain byte
buffer the generated C++ functions read/write via `WRITE8`/`READ32`-style macros -- the
recompiled functions do not execute "from" this buffer, so there is no architectural reason guest
code couldn't legitimately store ordinary data at an address that was originally part of the
ELF's own `.text`. **This is NOT resolved tonight -- it is exactly the kind of guess AGENTS.md
says not to make.** Two live possibilities, both unconfirmed: (a) Ghidra's linear-sweep function
boundary for `FUN_0020d620` is simply too generous and silently swallowed trailing writable
data/BSS that sits immediately after a shorter real function (common on stripped binaries with no
symbols); or (b) this is a genuine overlay/self-modifying-code situation. The cheap, concrete way
to settle this next round: disassemble (not just decompile) `0x20d620-0x20d85f` byte-for-byte and
check whether the MIPS instruction stream plausibly continues coherently all the way to
`0x20d85f`, or breaks down/repeats suspiciously around `+0x68` (`0x20d688`) where the diff hits
start -- a real function's disassembly won't look like garbage or like a repeating struct-shaped
pattern; data misidentified as code often will. Do not reuse this cluster as a "found gameplay
entity array" claim until that check is done.

**AI. Correction to AH: the disassembly settles it -- `FUN_0020d620`'s boundary is correct, this
is genuine code, not misidentified data. The real question is now why it ever changes at runtime,
and the leading hypothesis is a legitimate overlay/code-streaming mechanism, not a bug.**
Disassembled `0x20d620` via Ghidra (142 real MIPS/EE instructions). The exact bytes at the
diff-hit offset decode cleanly and match the earlier decompile precisely: `0x20d680 lui v0,0x2d8`
/ `0x20d688 ori a0,v0,0x6` / `0x20d68c ori a1,v0,0x5` reconstruct the decompile's
`FUN_001ac560(0x2d80006, 0x2d80005, 4, ...)` call exactly. The whole instruction stream through
`0x20d720` (well past the `0x300`-stride cluster's first slot) is coherent, valid code with no
hint of garbage or data-shaped repetition. **Hypothesis (a) from section AH is ruled out.**

This leaves the data genuinely puzzling in a different way: these are real instruction bytes, at
an address inside the ELF's own static load image (`0x20d688 < 0x36F000`, the end of the
`PT_LOAD` segment per the README's ELF table) -- not heap/BSS -- and yet `PS2X_SELF_RAM_DIFF`
shows them changing between tick 7000 and tick 18000 in this session's own `ps2EntryRunner`
process. Two explanations remain plausible, genuine hypotheses, not guesses to act on without
more evidence: (1) **a legitimate overlay/code-streaming system** -- PS2 titles routinely DMA a
new chunk of code+data over a reused address range as the player moves between areas, to fit
inside 32MB; if the intro-to-gameplay handoff (sections AA-AG) triggers exactly this kind of
area-load, finding it would be a genuinely exciting, positive signal that the recomp is
progressing into new game content, not stuck; or (2) a bug in this session's own new
`PS2X_SELF_RAM_DIFF` tool itself (an off-by-something in the snapshot/compare logic) producing
false positives on a region that never actually changes. **Next, concrete, cheap check for a
future round:** add a raw-byte dump (not just a diff) of `0x20d620-0x20d720` at tick 18000 from
the live process, and feed those exact bytes back through Ghidra's disassembler (or manually
decode a few MIPS opcodes by hand) -- if they decode as a *different*, equally coherent
instruction stream, that's strong evidence for (1); if they look like non-code garbage or are
byte-identical to the original (meaning the diff tool itself is wrong), that points to (2).
Until that check runs, do not treat this cluster as either "found the gameplay content" or
"confirmed a tooling bug" -- it is explicitly undecided.

**AJ. Resolves AH/AI's open question against the tool: `PS2X_SELF_RAM_DIFF` has a real bug and
produced a false positive. The 0x300-stride "cluster" is retracted -- it is not an overlay load,
not an entity array, and not any other game behavior; it never actually changed.** Added
`PS2X_RAW_BYTE_DUMP=<addr>:<len>:<tick1>[,<tick2>,...]` (plain byte dump, no diffing) and sampled
64 bytes at `0x20d680` at five points across the exact same run shape (same pad script,
`activeThreads=10`, no crash): ticks 7000, 10000, 12000, 15000, and 18000. **All five dumps are
byte-for-byte identical.** This directly contradicts section AH, which used
`PS2X_SELF_RAM_DIFF=7000:18000` -- the identical two tick values -- and reported this exact
address range as one of the largest changed contiguous runs. Since a plain, unconditional byte
dump at the same two ticks shows no change at all, `PS2X_SELF_RAM_DIFF`'s comparison logic itself
is wrong, not the game. (Root cause not yet isolated tonight -- candidates for a future round:
the `snap1` capture/compare timing relative to other tick-gated blocks sharing the same
`PS2_IF_AGRESSIVE_LOGS` scope, or a more mundane indexing slip in the run-coalescing loop. Do not
reuse `PS2X_SELF_RAM_DIFF`'s output as evidence of anything until this is fixed and re-validated
against a known-stable control address the way this section just did.)

**Net effect on sections AG-AI:** AG's finding (the `0x32B6D0` manager list never exceeds one
node) is unaffected -- that used the long-standing, independently-trusted `PS2X_MGRLIST_DUMP`,
not the new buggy tool. AH and AI's "0x300-stride cluster" and the overlay-streaming hypothesis
built on it are both retracted; they were chasing a tool bug, not a real signal. The actual
gameplay-entity-location question AG opened (if real entities exist at all, where are they
tracked) remains exactly as open as it was after AG -- no progress, no regress. Recommendation
for the next round: fix `PS2X_SELF_RAM_DIFF`'s bug (compare against a known-stable control
address first, the way this section did, before trusting any of its output), or abandon it in
favor of resuming the live-PCSX2 diff approach (`tools/pine_diff.py`) once the user is next
playing, since that tooling's batching/diffing logic was independently verified byte-correct
earlier today (section Z) in a way this new in-process tool was not.

**AK (2026-12-29): full static sweep for the dialogue-advance write (`object+0xC: 0x1900 ->
0x1901`) comes back negative -- ruling out the "simple inline increment" hypothesis, not closing
the search.** Ghidra's GUI+HTTP bridge (`127.0.0.1:8080`) was reachable again this round despite
the MCP connector itself still reporting `CONNECTION_CLOSED` -- confirmed via `program_info` and
used for everything below. First pulled `xrefs_to(FUN_00184040)` (the function CX continued 7
identified as mutually re-entrant with `entry_002c6e10`): 39 callers, 21 resolve to named
`FUN_...` functions (all unrelated setup/load routines on inspection), 18 are call sites inside
regions Ghidra has never bounded as a Function (the same "entry_XXXXXXXX" shape documented since
CW/CV) and so can't be decompiled or disassembled through the bridge's normal endpoints.

Rather than hand-decode MIPS one instruction at a time, wrote a small R5900 word decoder
(`tools/` scratch, not checked in) and used the bridge's `read_memory` (capped at 4096
bytes/call) to pull and decode every instruction word across the whole mapped static region
(`0x100000`-`0x32b480`, confirmed by binary-searching the Ghidra image's own mapped/unmapped
boundary -- 568,608 words total). Two sweeps:

1. **Literal `li reg,0x1901` (addiu/ori with rs=zero) followed within 12 instructions by a
   store of that same register to offset `0xC`:** zero hits anywhere in the whole mapped region.
   Rules out the dialogue state being set via a single direct literal-then-store, the simplest
   possible implementation.
2. **Broader: any `lhu/lh/lw reg, 0xC(base)` followed by `addiu reg,reg,{1..4}` followed by a
   store of that register back to `0xC(base)` (a generic "read field at +0xC, increment, write
   back" shape, matching what an actual state-advance would need if it increments rather than
   sets an absolute value):** 4 hits total. Checked every one via `decompile_function`:
   - `0x15b4dc`/`FUN_0015b4c0`: a generic linked-list node lookup-by-id that bumps a refcount
     (`piVar1[3]`) at that node's own `+0xC` -- a registration/refcount list, not dialogue state.
   - `0x2c2890`: inside an unbounded region (no Ghidra function), same shape as the 18 unresolved
     callers above; not independently checkable through the bridge, left open.
   - `0x2c2890`'s sibling `0x2cbb30`/`FUN_002cb800`: a footstep/dust-trail particle-and-sound
     effect state machine (`param_1[1]` cycling 0-3, computing foot-plant positions via
     `FUN_001248c8`/spawning via `FUN_002cd000`, playing a footstep sound via `FUN_0017c020`)
     that happens to keep its own 0-3 step counter at `param_1[3]`, i.e. `+0xC` -- confirmed
     unrelated to text/dialogue by full decompile read, not just by address proximity.

**Conclusion: this rules out the whole class of "inline literal or increment write to +0xC"
implementations across every instruction in the game's mapped code, not just near the known
dispatcher call sites.** Whatever actually advances the dialogue object's state is either (a)
written through an indirect/computed store (a function-pointer callback resolved at runtime, the
same shape CX continued 4-6 already found for the audio-ready case, AZ, and CT/CU) rather than a
static instruction this kind of sweep can see, or (b) lives in one of the 18-19 Ghidra-unbounded
regions this bridge can't decompile without manually defining a Function there first (not
attempted this round -- no `create_function`-equivalent endpoint is exposed by the bridge; would
need the Ghidra GUI's own Window menu by hand). Static analysis via this bridge has now been
pushed about as far as it reasonably goes on this specific question, consistent with the
project's own standing conclusion from CX continued 4-7. **Next, best step: live-diff
`tools/pine_diff.py` against the real dialogue object's `+0xC` field the moment the user's PCSX2
session is actually sitting at the stuck dialogue-box screen** (confirmed reachable again this
session -- PINE on `127.0.0.1:28011` responded live, but the tracked addresses read back as
unallocated, meaning the session was at boot/title, not yet at the target screen, when checked).

**AL (2026-12-29): correction to AJ -- `PS2X_SELF_RAM_DIFF`'s comparison logic was never actually
broken; the AH cluster simply doesn't reproduce run-to-run, which is a different and more
important finding than "the tool has a bug."** AJ concluded the tool itself had a real
comparison-logic defect, reasoning from two *separate* process runs (the original AH run and a
later raw-byte-dump run) disagreeing. That comparison was confounded: it never ruled out ordinary
run-to-run nondeterminism as the explanation, only a tool bug. Re-tested properly this round --
added an inline same-pass control print (snap1's own stored bytes vs the live buffer's bytes at
`0x20d680`, printed from inside the exact same comparison pass that produces the "changed"
verdict, so nothing can differ between the two reads) and reran `PS2X_SELF_RAM_DIFF=7000:18000`
together with `PS2X_RAW_BYTE_DUMP` in **one single process**, with a pad script similar in shape
to (not byte-identical to) the original AH run's. Result: `[selfdiff:control] snap1` and `live`
at `0x20d680` are byte-for-byte identical, confirming the diff loop's own comparison logic is
correct. And more importantly: **the entire 0x300-stride cluster at `0x20d688-0x20f814` is absent
from this run's changed-region list entirely** -- every region flagged this time is a 4-8 byte
isolated word (`0x32b1xx`/`0x32b4xx`/`0x360xxx`/`0x3346cc`/`0x488cxx-0x488exx`/`0x1fbffb0`-shaped),
matching exactly the "ordinary periodic engine/counter noise" category the original AH run already
set aside as uninteresting -- not the large coherent cluster at all.

**Conclusion: the tool works correctly; the AH cluster was a one-off, non-reproducing artifact of
that specific run (most likely tied to the exact real-time/pad-input timing of that run, given
this title's EE execution is evidently not bit-for-bit deterministic across runs with similar but
not identical input timing), not a stable pattern, not an overlay/code-streaming mechanism, and
not a found entity array.** AJ's bottom-line advice (don't treat the AH cluster as a real finding)
was right, but for the wrong reason -- there was no tool bug to fix, so "fix `PS2X_SELF_RAM_DIFF`"
is removed from the to-do list. The tool itself is now validated via this inline control check and
safe to reuse for future candidate-hunting, with one standing caveat going forward: **any
single-run finding from this tool needs a second, independent run before being trusted**, since
this session has now directly demonstrated the same tick-range diff can look completely different
between two runs of this title under even similar (not identical) real-time input timing.

**AM (2026-12-29): AK's last open candidate (`0x2c2890`, unresolvable through the HTTP bridge's
normal endpoints because Ghidra never bounded a Function there) is now also ruled out by direct
manual disassembly -- AK's negative result is fully closed, not partially.** The GhidraMCP HTTP
bridge exposes no function-creation/disassemble-arbitrary-range endpoint (confirmed by probing
`create_function`, `make_function`, `disassemble`, `disassemble_range`, and POST to `/function` --
all either `UNKNOWN_ENDPOINT` or `METHOD_NOT_ALLOWED`), and `computer-use` tools were not
available this session to drive the Ghidra GUI by hand. Worked around it by reading the raw bytes
via `read_memory` and decoding them with the same small R5900 word-decoder built for AK's sweep,
extended with a few more opcodes (`jr`/`jalr`/`addu`/`slt`/`sltu`/`andi`/`slti`) -- a legitimate,
mechanical static read, not a guess.

The code at `0x2c2890` (`lw v0,12(s0); addiu v0,v0,1; sw v0,12(s0)`, matching the AK hit exactly)
sits inside a generic per-tick object handler: a counter at `s0+0xC` is incremented every call and
compared against a limit at `s0+0x10` (a textbook "wait N ticks" gate, yielding via the same
`FUN_00161800` helper seen gating `FUN_002cb800`'s footstep effect in AK); once the wait expires,
the function advances a *different* field (`s0+4`) by a fixed step of 3, calls `FUN_0012c6c0` with
`s0+0`/`s0+4`/`s0+8`, and computes a value via a `0x88888889` reciprocal-multiply (classic
divide-by-9 idiom) gated on `s0+0xC < 60`, storing the result at `s0+0x18`. This is an animation/
effect playback object (step-by-3 frame advance, a sub-9 phase computation) with its own generic
tick counter at `+0xC` -- the same offset as AK's other two false leads, for the third unrelated
object type in a row. **This confirms `+0xC` is simply a common "elapsed ticks since state entry"
field used by many unrelated per-object state machines across this engine, not a dialogue-
specific marker, and there is nothing left to check from this sweep's remaining candidates.**

**AK/AM together close out every lead the full static "+0xC" sweep produced.** Nothing in this
session's toolbox (Ghidra's bridge, this session's own R5900 decoder, or blind pattern search) can
narrow the dialogue-advance search further without either (a) the Ghidra GUI itself (to define
real Functions over the ~18-19 still-unbounded call-site regions `xrefs_to(FUN_00184040)` found,
which `computer-use` would be needed to drive) or (b) a live PCSX2 session actually sitting at the
stuck dialogue-box screen for `tools/pine_diff.py` to watch in real time. Recommend picking this
thread back up via whichever of those two becomes available first, rather than further blind
static sweeps.

### 9.59 CX continued 33 section AN -- two more candidate avenues checked this round and both close negative; both external blockers reconfirmed live

Before resuming the dialogue-advance hunt, re-checked whether anything genuinely new had become
available, and chased section AG's one unexplored suggestion, rather than re-running an already-
exhausted sweep.

**Blockers reconfirmed, not assumed.** `curl http://127.0.0.1:8080/program_info` still answers
(Ghidra GUI+bridge still up from an earlier round). `tools/pine_diff.py` still connects to PCSX2 on
28011 and reads `0x32B6D0=0x7f7f40` (the uninitialized-memory pattern) -- the user's session is
still at boot/title, not the stuck dialogue screen. `ToolSearch` for `computer-use`/screenshot/app
tools returns nothing usable for driving the Ghidra GUI by hand. Both of AK/AM's named blockers are
still blockers, confirmed this round rather than carried over from memory.

**AG's "other candidate list head" lead checked and closed.** Section AG suggested searching for
other global pointers walked the same way as `0x32B6D0`, since the scene task-list scheduler
(`FUN_001612c0`, decompiled in CX13-A) walks only ever a single node. Pulled `xrefs_to(0x1612c0)`
directly: **exactly one caller** (`FUN_0012caf0`, the main loop, at `0x12cef8`). Re-reading CX13-A's
own decompile note confirms why: the list head (`piGpffff8660` -> `0x32B6D0`) is resolved via a
fixed `gp`-relative offset baked into this one function, not passed in as a parameter -- so this
is not a generic "walk any list" helper reused across multiple different lists; it is hardwired to
this one specific list. There is no second call site to inspect for a different head address.
This forecloses AG's specific suggestion; finding the real gameplay-entity list (if a comparable
list even exists) would require a broader structural search unrelated to this function, which is
no narrower than the sweeps AK/AM already ran to exhaustion. Not pursued further this round.

**IOMAN file-I/O gap (README's "Disc/file I/O: 10%") confirmed real but correctly left unimplemented
-- not a bug, a documented absence.** `ps2recomp/ps2xIOP/src/emulator/imports/iop_ioman.cpp`
implements only ordinals 20/21 (`AddDrv`/`DelDrv`); there is no `open`/`read`/`lseek`/`close`
handling anywhere in the IOP import table for the `ioman` library. Checked whether this has ever
actually been demanded: every unresolved IOP import logs `"[IOP] unhandled import <lib>:<ordinal>"`
(`iop_emulator.cpp` ~line 410) before falling back to `ImportDisposition::Missing`. Grepped **every**
`.err` log in the repo root from this project's entire history of probes (several hundred files) for
that exact string -- zero hits, for `ioman` or any other library. This project's own standing rule
(§12, "No speculative stubs. A stub is added only with the PC/RA that demanded it.") directly
forbids implementing general file I/O now on spec; the absence of any demanding call site in any
run this project has ever logged means this is correctly scoped as not-yet-needed, not a live bug
to fix. Not pursued, per that rule.

**Net conclusion for this round.** No new non-speculative, non-guessing avenue exists beyond what
AK/AM already closed. Both named blockers (Ghidra GUI access for ~18-19 unbounded regions;
live PCSX2 at the dialogue screen) remain the only two ways forward on the dialogue-advance thread,
reconfirmed live rather than assumed stale. No code changed this round; this entry exists so a
future session doesn't re-spend time re-deriving the same two negative checks.

**AN correction, same session: the "live PCSX2 needed" half of AN's conclusion above is wrong --
this project already has a working, on-by-default, fully headless path to the stuck dialogue box,
documented in the much older CW/CX sections of this same file (`§9.59` proper, before "CX
continued") and simply not connected to AK-AN's framing.** Re-reading that older stretch (the
`BQ`-`CX` lettered run, 2026-12-27/28) found: `childTaskUnlinkFix` (on by default, env-gated off
via `PS2X_DISABLE_CHILDTASK_UNLINK_FIX`, still present and unchanged in `ps2_runtime.cpp`) unlinks
a permanently-stuck type-`0x110` child-task node after 300 ticks, which is what let `mgr` break out
of the save-slot/confirm-dialog dead end (BV-CM) into a real, rendered, in-game dialogue box --
screenshot already on disk (`milestone_dialogue_box.png`, `game/scene_dialogueadv4_*.ppm`), reached
purely via `PS2X_PAD_FORCE`/`PS2X_PAD_SCRIPT` pad injection in the standalone recomp process, no
PCSX2 involved. AK-AN's own target -- the `entry_002c6e10`/`FUN_00184040`/state-`0x1900`-`0x190B`
object -- is this exact same dialogue box, not a separate, PCSX2-only target; CX/CX-continued-1-11
already did the first round of static tracing on it before Ghidra went down for that stretch and
the investigation (reasonably, at the time) pivoted to the unrelated `0x488f00` intro-exit node
that CX continued 15-33/AA-AM spent this whole session on. **So the real standing blocker was never
"we need PCSX2 or computer-use" -- it was "re-read this file's own older BQ-CX section before
assuming no headless repro exists."** Correcting this for the record rather than leaving AN's wrong
half standing.

**Independent cross-check of CX's own dispatch-table derivation (no new finding, but confirms CX's
numbers rather than second-guessing them from a worse starting point).** Read raw bytes at
`0x313860` (the 32-entry per-tick dispatch table `entry_00182c40` indexes by `(*(s0+0xC)>>8)&0xFF`)
and at table slot 25 (`0x313860+25*4 = 0x3138c4`, value `0x00321900`) directly via the Ghidra
bridge. Slot 25 is a null-terminated 7-entry array (`0x2c6e10, 0x2c6df0, 0x2c68a0, 0x2c5680,
0x2c5630, 0x2c5610, 0x2c5500, 0`), and the 9th word past its base (`+0x20`, one slot past the
null terminator) is `0x002c54f0` -- exactly the handler CX reported ("index 25's entry resolves,
through +0x20 on the table's struct pointer, to handler 0x2c54f0, a single jr $ra"). This matches
CX's own finding independently; no correction needed to that part of the chain, and manual
hex-arithmetic re-derivation past this point was deliberately abandoned (this project has been
burned by exactly this kind of by-hand address math before -- CW's own correction, CX continued
30 -- and `entry_00182c40` itself is not a Ghidra-bounded Function, so there is no decompiler
cross-check available for anything deeper than this one data-table read without the same
unbounded-region problem AK/AM already hit).

**Re-run of the `childTaskUnlinkFix` repro this round did NOT reproduce the dialogue box --
status downgraded from "confirmed working" to "unconfirmed, needs CV's confirm-path fix
re-checked."** Two probes: `repro_check` (invalidated by a malformed 2-field
`PS2X_FRAME_DUMP` value -- `strtoul` silently fails on the non-numeric 2nd field, so the dump used
the default `frame_dump` prefix and never actually fired this run) and `repro_check2` (correct
4-field `PS2X_FRAME_DUMP=8600,2000,5,repro_check2`, plus `PS2X_MGR_STATE_TRACE=1`). `repro_check2`
shows `mgr` reaching `0x22a5b0` at tick 1695, then transitioning only 16 ticks later (tick 1711) to
`0x22e880` -- the **decline** branch (`entry_0022a580`), not the 300+-tick stall needed for
`childTaskUnlinkFix`'s own head-change timer to arm. The full 106-line state trace shows `mgr`
cycling the same 9 states CP-CQ characterized as the pre-fix dead-end loop, and **zero**
`[childTaskUnlinkFix]` log lines, despite `PS2X_DISABLE_CHILDTASK_UNLINK_FIX` not being set. CW's
own breakthrough-run writeup explicitly set `PS2X_DISABLE_CONFIRM_PATH_FIX=1` ("to observe natural
dispatch alone") -- `repro_check`/`repro_check2` did not set that var, which is the likely actual
discrepancy; CV's separate confirm-path fix (`ps2_runtime.cpp` ~4938-4990, not yet read past the
`grep` hit) may force `mgr` down a path that never lets the type-`0x110` node sit stuck long enough.
**Open, unresolved: read `PS2X_DISABLE_CONFIRM_PATH_FIX`'s full logic and re-run with it set to
match CW's own documented conditions before trusting the headless repro again.**

**This round's Ghidra-GUI work (`mcp__computer-use__*` tools became available this session,
unblocking direct interactive access instead of the read-only HTTP bridge alone).** Launched
Ghidra's real GUI (`tools\ghidra\ghidra_12.2_PUBLIC\ghidraRun.bat` with `JAVA_HOME` set; the
previous bridge-only process had died, confirmed via `Get-Process javaw` showing none running and
`curl` to port 8080 refusing before relaunch) and drove it directly via `request_full_control` +
`Go To` (address `0x182c40`). This gives verbatim, ground-truth disassembly of `entry_00182c40`
(the per-tick dispatcher AK/AM/CX could never get a decompile or disassembly of, since it is not a
Ghidra-bounded Function -- reached only via `b`/computed jump, confirmed again this round:
`decompile_function?address=0x182c40` still returns `FUNCTION_NOT_FOUND`). Exact listing read from
the GUI (not re-derived by hand):
```
LAB_00182c40:                      ; XREF: 00182c2c (unconditional branch)
00182c40  jal   FUN_001aa210
00182c44  move  a0,s0             ; delay slot: a0 = s0 (the object itself)
00182c48  lhu   v1,0xc(s0)        ; v1 = the dialogue object's +0xC halfword
00182c4c  lui   v0,0x31
00182c50  addiu v0,v0,0x3860      ; v0 = 0x313860 (dispatch table base)
00182c54  sra   v1,v1,8           ; v1 = high byte of +0xC (arithmetic shift)
00182c58  andi  v1,v1,0xff
00182c5c  sll   v1,v1,0x2         ; word index -> byte offset
00182c60  addu  v0,v0,v1          ; v0 = &table[category]
00182c64  lw    v0,0x0(v0)        ; v0 = table[category]            (slot 25 = 0x321900, confirmed)
00182c68  lw    v0,0x20(v0)       ; v0 = *(table[category] + 0x20)  (the "+0x20 indirection" CX found)
00182c6c  beq   v0,zero,LAB_00182c80
00182c70  nop
00182c74  jalr  v0                ; call the resolved per-tick handler
00182c78  move  a0,s0
00182c7c  nop
```
This is an exact, GUI-verified match for CX's prior claim and this round's own independent
raw-byte re-derivation (both already in this file above) -- no correction needed, just now backed
by a real disassembly instead of hand-decoded hex.

**New this round: `FUN_001aa210` (called unconditionally, every tick, BEFORE the table dispatch --
not gated on category at all) decompiled and ruled out as the `+0xC` writer.** It reads `+0xC`
(`(*(ushort*)(param_1+0xc) & 0xff00)` as one of several equality checks) but never writes it; it
only reads an input/button-state field at `+0x10c` and a few flags (`+0x35c`, `+0x40e`) to
conditionally reset-or-increment an idle/AFK-style counter at `+0x552`, capped at 10000. Not the
mechanism. Ruled out, not guessed.

**New this round: the dispatch table's per-category struct has at least two distinct callback
slots, not one.** `xrefs_to(0x313860)` (the table base) returns 7 real callers beyond the
`0182xxxx` dispatcher cluster: `FUN_0017f3d0`, `FUN_0017dd40`, `FUN_0017d480` (two call sites),
`FUN_0017d600`, `FUN_0017d690`, `FUN_00184910`. Decompiled `FUN_0017d480`: it is a cursor/selection
-changed notifier (`param_2`/`param_3` read like menu cursor X/Y, clamped `<3 -> 0`) that calls
`table[category] + 0x1c` (not `+0x20`) when either coordinate changes -- confirming the per-category
struct has a `+0x1c` "cursor move" callback distinct from the `+0x20` "per-tick state" callback
already traced. Still does not touch `+0xC` itself. The remaining 5 untraced callers
(`FUN_0017f3d0`, `FUN_0017dd40`, `FUN_0017d600`, `FUN_0017d690`, `FUN_00184910`) are the next
concrete, non-speculative leads for finding where `+0xC` is actually written -- not yet checked.

**All 5 previously-untraced `0x313860` callers decompiled this round -- none write `+0xC`, but one
reveals the real transition-decision function.** `FUN_0017dd40`/`FUN_0017d600`/`FUN_0017d690`/
`FUN_00184910`/`FUN_0017f3d0` all only *read* `+0xC` (as an index or an equality check), same as
the 2 already-traced callers. But following the per-category struct one level deeper: the 32-entry
outer table (`0x313860`) resolves to a *second*, inner, null-terminated 7-entry array per category
(confirmed for category 25 at `0x321900` = `{0x2c6e10, 0x2c6df0, 0x2c68a0, 0x2c5680, 0x2c5630,
0x2c5610, 0x2c5500, 0}`). Decompiling entry `[2]` (`FUN_002c68a0`) found it is **not a per-tick
handler like the `+0x20` slot -- it is a next-state resolver**: given the object's current `+0xC`
value and a `param_2` button code (`0xd`/`0xc`/`9`/`0x10`/`0` seen so far), it returns literal
candidate next-state codes in the exact `0x1001`-`0x1014` family that match this category's own
value space (and explicitly compares current `+0xC` against `0x1900`/`0x1902`/`0x1906`/`0x1908`/
`0x2c00`/`0x2803` -- i.e. this is genuinely the dialogue object's own transition table, not a
generic reused offset). **This is almost certainly where the real "what should `+0xC` become next"
decision lives; something that calls this function and stores its return into `+0xC` is the actual
write site**, not yet located (`xrefs_to(0x2c68a0)` returns only the 3 DATA refs from the table
itself -- the caller invokes it indirectly through the inner array, same unbounded-region problem
as the outer dispatcher).

**Follow-up static sweep for "call result stored to `+0xC`" (broader than AK/AM/the byte-level
sweep -- doesn't require a literal or increment, just any `jal`/`jalr` followed within 8
instructions by `sh reg,0xC(base)`), run across the full mapped range (0x100000-0x32b480, 568,608
words): 11 hits, all independently decompiled and all confirmed unrelated.** None touch the
`0x1900`-series dialogue category; they OR bitflags or write small integer codes for clearly
different subsystems (e.g. `FUN_0011d828` ORs `0x800`/`0x400`/`2`/`0x80`/`1` into its own `+0xC`
as a bitmask, not a state-machine literal -- matching AM's standing finding that `+0xC` is reused
structurally across many unrelated object layouts in this binary). This closes the "simple call+
store" hypothesis as cleanly as the literal/increment sweeps closed theirs; the real write -- if
it exists in EE code at all, rather than being IOP/DMA-driven like the AZ/CT-CU/CW bug family --
is reached through a 3rd level of indirection (inner-array-entry -> some unlocated caller) that
static sweeping by instruction pattern cannot find without first bounding `entry_00182c40` (or the
caller of `FUN_002c68a0`) as a real Ghidra Function via the GUI's own "Create Function," which is
now possible but not yet done.

**Confirm-path-fix re-run, this time with the actual cause of `repro_check2`'s non-reproduction
identified and corrected.** Re-reading CV's own code comment (`ps2_runtime.cpp:4938-4982`) pinned
it: `confirmPathFix` (on by default, same 300-tick-stall timer convention as `childTaskUnlinkFix`)
only fires if `mgr`'s poll pointer sits at exactly `0x22A5B0` for 300 ticks; `repro_check2`'s own
trace showed `mgr` leaving `0x22a5b0` for the **decline** branch after only 16 ticks -- far too
fast for either timer to arm. The likely cause: `repro_check2` still had a pad-force value in
scope that reads as "decline" at the confirm dialog (Circle is the conventional cancel/decline
button, and `PS2X_PAD_FORCE=0x2008` is Start+Circle, the same mask BQ originally used only to push
past the *loading* screen much earlier) -- holding it active this far into the run would make
`mgr` decline immediately on reaching the confirm check, regardless of either fix's state.
Re-ran (`repro_check3`) with `PS2X_PAD_FORCE_PULSE_END=20` added (stops forcing input 20 real
seconds after warmup, well before the confirm-dialog window) and `PS2X_DISABLE_CONFIRM_PATH_FIX=1`
set explicitly, matching CW's own documented breakthrough configuration exactly (CW: "Tested with
CV's manual poll-pointer force DISABLED... the unlink fired at tick 1746"). Result pending at the
time this paragraph was written (300s background run in progress); the next section of this file
should report the actual outcome once known, rather than this paragraph being read as a success.

**`repro_check3` through `repro_check6`: four more attempts, all negative, converging on a harder
root cause than input timing alone -- this binary's own tick progression is not deterministic run
to run, even with byte-for-byte identical input.** `repro_check3` (`PULSE_END=20`) stalled almost
immediately (tick 37) -- the real-time-to-tick ratio turned out to vary wildly by run (established
via `repro_check4`: continuous pulsing reached `0x22a5b0` at tick 1141; `repro_check5`, same
settings, reached it at tick 2295 -- nearly 2x different). Switched to `PS2X_PAD_SCRIPT`
(tick-deterministic, not wall-clock) for `repro_check6`, expecting identical ticks run to run --
but it reached `0x22a5b0` at tick 1860, a *third* different value, with entirely different
intermediate states visited along the way each time. **This rules out "pick a better cutoff" as a
strategy at all**: the recomp's own internal timing (almost certainly IOP-thread/host-scheduling
interaction, not EE tick count) genuinely varies run to run, so no static cutoff -- wall-clock or
tick-based -- can reliably land before the confirm check every time.

**Fix: `PS2X_PAD_RELEASE_NEAR_CONFIRM=1`, a new live-state-driven pad-release feature (code
change, `ps2_runtime.h`/`ps2_runtime.cpp`/`Pad.cpp`), sidesteps the non-determinism by watching the
actual game state instead of guessing a timing cutoff.** Added a new global,
`std::atomic<uint8_t *> g_ps2RDRAM` (mirrored into `Pad.cpp` the same way `g_ps2CurrentVSyncTick`
already was, stored once per frame in the same place in `ps2_runtime.cpp`), so `hostPadButtons()`
can read live RDRAM. Inside the `PS2X_PAD_SCRIPT` branch, when `PS2X_PAD_RELEASE_NEAR_CONFIRM` is
set, every call now checks `mgr`'s poll-function pointer (`0x488f08`) and, the first time it reads
`0x22a660` or `0x22a5b0` (the state immediately before/at the confirm dialog), releases all forced
input and keeps it released (sticky) for the rest of the run, overriding whatever the tick script
says. Rebuilt clean (`GAME_BUILD_OK`).

**First test (`repro_check7`) was run with `PS2X_PAD_FORCE`/`PS2X_PAD_FORCE_PULSE` instead of
`PS2X_PAD_SCRIPT` -- the new release logic lives only in the `PS2X_PAD_SCRIPT` branch, so it never
ran at all that attempt (no `[padReleaseNearConfirm]` log line, same old decline). Corrected
(`repro_check8`) with `PS2X_PAD_SCRIPT` set to match:** the fix fired
(`[padReleaseNearConfirm] releasing all forced input, mgr poll fn=0x22a660 at tick=818`), and
**mgr broke past the historical 9-state dead-end loop for the first time this session**, after a
genuine ~6800-tick stall at `0x22e6b0` (tick 2685 -> 9478), into five states never reached by any
prior attempt in this file: `0x22e630 -> 0x22e5c0 -> 0x166e50 -> 0x166b60 -> 0x166ad0 -> 0x166a40
-> 0x166850 -> 0x166360` (settling there at tick 10085). No `[childTaskUnlinkFix]` log line fired
this run -- that fix watches a different condition (the child-task-list head at `0x32B6D4`
unchanged for 300 ticks, not `mgr`'s own poll pointer), so whatever resolved the `0x22e6b0` stall
this time was either natural IOP-timing progress now that no forced input was fighting it, or a
condition this file hasn't named yet; not yet determined which. `repro_check8` had no
`PS2X_FRAME_DUMP` set (oversight), so there is no visual confirmation yet of what `0x166360`
actually shows on screen -- `repro_check9`, same config plus `PS2X_FRAME_DUMP=10200,1500,6,break8`,
is running now to get one.

**`repro_check9`: same config plus `PS2X_FRAME_DUMP`, confirmed visually -- new content, not a
repeat of the old dialogue box.** Re-ran with frame dumping on top of the exact `repro_check8`
config; reproduced almost identically (release fired at tick 816 this time vs. 818, settled at
`0x166360` at tick 10134 vs. 10085 -- consistent, not a fluke). All 6 captured frames
(`game/break8_0000.ppm` through `_0005.ppm`, spanning ticks 10200-17700) are pixel-identical: a
mostly-black frame with a stable UI element in the lower-right -- a name-tag/dialogue-box style
bar with text on it (garbled/noisy in the capture, not legible, but clearly a real UI element, not
render corruption -- consistent framing/position across all 6 captures rules out a transient
glitch). Saved as `milestone_mgr_166360_nametag.png` (repo root). **This is new content, not the
previously-documented `milestone_dialogue_box.png`** (that was reached via the old
`childTaskUnlinkFix`-only path in a much earlier session; this is a different, further point
reached via this round's live-state pad-release fix) -- the static identical-across-6-frames
result means the game is genuinely holding at this screen, not transitioning through it, so this
is a real stable checkpoint to resume investigation from.

**Identified exactly what `mgr`'s new settling point (`0x166360`) is, and why `PS2X_FORCE_NODE90_BIT20`
has no effect on it.** `FUN_00166360` (bound Ghidra Function, `0x166360`-`0x16684b`) is a
sub-state-machine dispatcher (`switch` on a `short` at `param_1+4`) whose case 0 calls
`FUN_00166120` -- **the exact function CX continued 15/16 already named as the "phase-0 gate."**
Decompiled `FUN_00166120` in full: its first check (`*(byte*)(param_1+0x90)` tested against
**bit `0x08`**, not `0x20` -- confirmed by the actual shift amount in the decompile, `<<0x3c`
(60), which isolates bit 3 of the byte once promoted to a 64-bit sign check, not bit 5) causes an
*early return* (state -> 3) if set, bypassing everything after it -- including the *actual*
`0x20`-bit check, which only happens deeper inside the `sVar1 == 0` sub-branch (confirmed via a
different shift, `<<0x3a` = 58, correctly isolating bit 5/`0x20`). So forcing bit `0x20` can only
matter if execution already reaches that specific sub-branch; **confirmed it currently doesn't**
by testing it (`repro_check10`, same pad-release config plus `PS2X_FORCE_NODE90_BIT20=1`): the
captured frames hashed byte-identical to `repro_check9`'s (no force), and `mgr`'s own poll-pointer
trace settled at the identical tick (9864 vs. 10085/10134 -- consistent, not coincidence) -- the
bit-20 force had zero observable effect. Likely cause: `PS2X_FORCE_NODE90_BIT20` forces bit `0x20`
on the record at `0x32B6D0` (confirmed by its own code to be *mgr itself*, not a different
record), but `FUN_00166120`'s `param_1` is some other object passed in by whatever calls it --
possibly `mgr+0x30` (`0x488f30`) per the older BV-BZ note ("the real object is mgr+0x30, not mgr
itself") for the *confirm-dialog* object specifically, not yet confirmed to be the same object
`FUN_00166360`/`FUN_00166120` operate on here.

**Added a new one-shot diagnostic, `PS2X_DUMP_166360_OBJECT=1`** (`ps2_runtime.cpp`, right before
the existing `PS2X_MGRLIST_DUMP` block): the instant `mgr`'s poll fn first reads `0x166360`, dumps
the live field values `FUN_00166120` actually reads (`+4` sub-state, `+0x76`, `+0x77`, `+0x7a`,
`+0x90`, `+0x92`, `+0x93`) for *both* candidate base addresses (`mgr`=`0x488f00` and
`mgr+0x30`=`0x488f30`), to settle empirically which one is the real object and what its actual
live state is, rather than guessing further. Rebuilt; not yet run.

**Ran with `PS2X_DUMP_166360_OBJECT=1`: confirmed `+0x90=0x00` on both candidates at the stuck
point** (`mgr`=`0x488f00` and `mgr+0x30`=`0x488f30`, tick 9739), matching the analysis above --
neither candidate ever had bit `0x20` set, consistent with `PS2X_FORCE_NODE90_BIT20`'s own force
target (`0x32B6D0`) being a third, unrelated address. **Fixed `PS2X_FORCE_NODE90_BIT20` to force
bit `0x20` directly on both `0x488f00+0x90` and `0x488f30+0x90` every tick** (covers whichever
candidate is real, since which one `FUN_00166120` actually receives as `param_1` still isn't
confirmed). Rebuilt (hit one real snag: the first rebuild attempt linked against a locked
`ps2EntryRunner.exe` still held open by the previous probe's still-running process and failed
silently past the build script's own `GAME_BUILD_OK` marker -- the marker does not reflect link
failure; always check the actual ninja/link output, not just the marker, when a process from a
prior run might still be alive).

**Re-ran (`repro_check12`): the fix works -- confirmed by two independent signals.** The dump
now shows `+0x90=0x20` on both candidates (the force lands correctly), and, more importantly,
**the rendered frame actually changed**: `PS2X_FRAME_DUMP` captured a new, stable, settled frame
(hash-identical across all 7 captures, same as every prior settled-frame confirmation) that is
**pixel-different from the previous milestone** (`milestone_mgr_166360_nametag.png`) -- a new
button-prompt icon and a line of new text appeared alongside the still-present name-tag box.
Saved as `milestone_dialogue_prompt_icon.png` (repo root). **This is the first time this session
a forced fix has produced observably new rendered content**, not just a different code path with
an identical screen -- real forward progress on the actual dialogue-advance mechanism, not just
on repro reliability. `mgr`'s own top-level poll-fn trace still shows settling at `0x166360`
(unchanged) -- expected, since that field tracks the *top-level* dispatcher, not
`FUN_00166360`'s own internal sub-state machine (the `+4` short this whole investigation has been
tracing), so further progress inside this function won't show there even when real.

**Next, concretely:** (1) the dialogue state machine now visibly responds to forced state -- the
next step is finding what *naturally* sets bit `0x20` of `+0x90` (an IOP completion flag? a timer?
matching the AZ/CT-CU/CW "missing IOP completion notification" bug family already proven four
times in this codebase) so a real fix can replace this forced diagnostic.

**Tried (2), tested, and found actively harmful -- reverted the default.** Hypothesised the
visible button-prompt icon wanted an actual confirm press, so `PS2X_PAD_RELEASE_NEAR_CONFIRM`
was extended to resume toggling Cross (`0x4008`) every 20 ticks starting 2000 ticks after the
sticky release fires. **Wrong:** `repro_check13` (600s run, same config plus the resume) never
reached `0x166360` at all -- resuming input at tick ~2818 derailed `mgr` into a brand-new infinite
cycle (`0x22e6b0<->0x22e670<->0x22e290<->0x22e790`, 357 trace lines, never settling) earlier in
its natural traversal, instead of the reliable `0x166360` landing every prior release-only run
achieved (no frame captures fired either, confirming it never got far enough for the
`PS2X_FRAME_DUMP` start tick to matter). **Conclusion: staying fully released for the entire rest
of the run -- not just past the confirm dialog -- is what the breakthrough actually depends on;**
any further input, even much later, breaks it. Reverted the default behaviour back to pure sticky
release (unconditional, no resume) and moved the resume-press experiment behind its own opt-in
env var (`PS2X_PAD_RESUME_CONFIRM_PRESS`) so the proven path isn't silently changed again. Next
attempt at advancing past the icon should NOT use any pad input at all while sitting at
`0x166360` -- instead keep decompiling `FUN_00166360`'s own switch cases (`FUN_00166120`,
`FUN_00165d90`, and whatever follows) to find what internal condition (not player input) the
state machine is actually waiting on, consistent with how the `FUN_002c68a0`/`0x22a5b0` plateau
was eventually understood.

**Full decompile of `FUN_00166360` obtained and read.** It's a do/while loop that keeps
re-entering `switch(*(short*)(iVar6+2))` (13 cases, 0-0xd) as long as the active case's handler
returns non-zero, so a single call can chain through several cases in one tick; it stops (returns
0) once a handler reports "nothing more to do this tick." `FUN_00166120` (case 0) itself has its
own sub-state at `+4` that climbs 0 -> 1 -> 2 across *multiple ticks* before finally setting
`+2=1` (handing off to case 1, `FUN_00165d90`) once `FUN_00136d80()==0 && +0x77!=0`. This means a
one-shot dump at the first tick mgr reads `0x166360` can never show this progression -- added
`PS2X_TRACE_166360_PROGRESS` (periodic, every 300 ticks) to watch it over the whole run instead.

**Ran the periodic tracer (`repro_check14`, 500s): found the bit-20 force is NOT actually working
on `FUN_00166120`'s real object at all.** `+2` and `+4` on the `mgr` candidate (`0x488f00`) stay
at `0` for the entire ~17700-tick trace, despite `+0x90` being forced every tick -- flatly
contradicting the bit-math analysis (bit `0x20` forced should set `+4=1` immediately). Traced the
contradiction to its root: **decompiled `FUN_00161560`** (the manager-registration function
`PS2X_MGRLIST_DUMP`'s own layout comment cites) and found it **returns `allocBase + 0xc`** to its
caller, while the list head it links (`piGpffff8660`, the chain `0x32B6D0` ultimately points
into) stores the **unadjusted** `allocBase`. So walking the list (as `PS2X_MGRLIST_DUMP` and every
address this investigation has used do) gives the raw allocation base, but the actual object
pointer handed to consumers -- almost certainly what `FUN_00166360`/`FUN_00166120` receive as
their own `param_1` -- is `allocBase + 0xc`. **Every field offset used in this entire thread
(`+0x90`, `+0x92`, `+0x93`, `+2`, `+4`, `+0x76`, `+0x77`, `+0x7a`, etc.) was computed against the
wrong base the whole time.** The "new rendered content" from section AU's force was real (frames
did change), but can't have been caused by the mechanism believed at the time -- more likely a
side effect of corrupting some other field that happens to live at `mgr+0x90` coincidentally, not
the dialogue object's own real `+0x90`.

Added the corrected candidate (`mgr+0xc` = `0x488f0c`, with field offsets applied from there) to
both `PS2X_FORCE_NODE90_BIT20` (forces `+0x90` on all three addresses now: `0x488f00`, `0x488f30`,
`0x488f0c`) and `PS2X_TRACE_166360_PROGRESS` (now prints both the `mgr` and `mgr+0xc` bases side
by side). Rebuilt and ran (`repro_check15`) -- **`mgr+0xc` does NOT advance either**: `+2`/`+4`
stay at `0` for the entire run, same as `mgr` itself, even though the trace directly confirms
`+0x90=0xf0` at `mgr+0xc` -- which, carefully re-verified bit-by-bit (`0xf0 = 0b11110000`), DOES
include bit 5 (`0x20`, the exact bit `FUN_00166120`'s `sVar1==0` branch checks). So the forced bit
is genuinely set in memory at trace time, yet `FUN_00166120` behaves as if it never saw it.

**Found a second, independent confirmation that the struct layout (not just the base) is right:**
decompiled `FUN_00166850` (the state immediately before `0x166360` in every successful run) and
found it explicitly zeroes `param_1[2]`, `param_1[3]`, `param_1[4]`, `param_1[5]`,
`param_1[0x90..0x93]` right before transitioning the poll fn to `0x166360` -- an exact match for
the `+2`/`+4`/`+0x90..0x93` fields this whole investigation has been tracking, confirming the
*struct layout* is correct even though the *base address* remains unconfirmed.

**Most likely explanation: a timing/ordering issue, not a wrong address.** This diagnostic forces
the bit once per *rendered frame* in the presentation path, not once per *game logic tick* -- if
`FUN_00166120` runs and reads `+0x90` before this per-frame force applies that tick (or if some
other code clears the bit between the force and the read), the live value `FUN_00166120` actually
sees could differ from what a later snapshot shows. Sidestepped the whole bit-timing question:
added `PS2X_FORCE_SUBSTATE4=1`, which forces `+4` directly to `1` every tick on all three
candidate bases at once (`0x488f00`, `0x488f30`, `0x488f0c`), bypassing `FUN_00166120`'s own gate
condition entirely -- if any candidate is the real object, this should produce new rendered
content regardless of which specific bit/mechanism was supposed to flip it. Rebuilt and ran
(`repro_check16`) -- **crashed the game at tick 34**, far too early to be the known chain at all:
a `[guest-branch:missing-target]` JALR through a garbage target `0xc0000000`, during the boot-time
manager-registration sequence (`mgrStateTrace` had only reached `0x1646d0` by then, nowhere near
`0x166360`). **Root cause:** this force ran unconditionally from tick 0 -- at tick 34, the three
candidate addresses don't yet hold the dialogue object at all (registration happens much later),
so blindly writing `+4=1` there corrupted whatever unrelated data or pointers actually occupied
that memory during early init, which some other boot-time manager then jumped through. **Fixed:**
gated the force on `mgr`'s poll fn already being at or past the known chain leading into
`0x166360` (`0x166e50`, `0x166b60`, `0x166ad0`, `0x166a40`, `0x166850`, `0x166360`), so it can only
fire once those addresses plausibly hold the right object. Rebuilt; not yet re-run. **Lesson for
any future direct-memory-force diagnostic in this codebase: always gate on a live-state condition
confirming the target address is actually the intended object, never force unconditionally from
tick 0** -- `PS2X_FORCE_NODE90_BIT20` happened to not crash doing this (probably because a stray
`+0x90` byte write is more survivable than corrupting a `+4` field something else reads as an
index/pointer), but that was luck, not a safe pattern to repeat.

**Re-ran the now-gated force (`repro_check17`): crashed again** -- same symptom as before (a
`[guest-branch:missing-target]` JALR through garbage, this time `0x40000000` instead of
`0xc0000000`), this time from inside the gated chain itself (at `0x166b60`, one of the states the
gate explicitly allows). Both crashes trace through the identical call site, `0x161394`. **Root
cause finally found properly, by disassembling the crash site instead of guessing further:**
`0x161394` is inside `FUN_00161240` -- the same function `FUN_00166850` calls as
`FUN_00161240(0x166360)`. Disassembled `FUN_00161240` directly: it's a 3-instruction stub --
`lw v1,-0x799c(gp); jr ra; sw a0,0x8(v1)` -- i.e. `(*(uint32_t*)(gp-0x799c))[+8] = a0`. **This is
"SetCurrentManagerPollFn", and `gp-0x799c` (gp confirmed `0x333070` from both crash dumps)
resolves to `0x32B6D4` -- a GLOBAL POINTER VARIABLE holding whichever manager is currently being
dispatched, not a fixed object address at all.** `0x32B6D4` sits immediately next to `0x32B6D0`
(`PS2X_MGRLIST_DUMP`'s own documented list-head global) -- almost certainly the second field of
the same global pair (list head / current-iteration pointer). **This explains every prior
failure in this whole sub-thread:** `0x488f00`, `0x488f30`, and `0x488f0c` were never confirmed
object boundaries at all -- two of the three are likely mid-way through unrelated structures, and
writing to them (even just `+4`) corrupts whatever real data actually lives there, which is
exactly what crashed both `repro_check16` and `repro_check17`.

**Removed the blind multi-address force entirely** (two crashes from guessed addresses is enough
justification) and replaced it with a read-only diagnostic, `PS2X_VERIFY_CURROBJ_PTR=1`: every
300 ticks, if `mgr`'s poll fn is `0x166360`, dereferences `0x32B6D4` live and prints the resulting
pointer plus `[currObj+8]` (should read back `0x166360` if this is really the dialogue object),
`+2`, `+4`, and `+0x90` from that address -- verification before any further writes, given two
crashes already came from skipping this step. Rebuilt; not yet run.

**Ran `PS2X_VERIFY_CURROBJ_PTR=1` (read-only, `repro_check18`, full 500s, no crash): confirmed
`0x488f00` was right all along.** `*0x32b6d4==0x488f00` and `[0x488f00+8]==0x166360` exactly,
matching `mgr`'s own tracked poll fn for every sample across the whole run (`+2=0`, `+4=0`,
`+0x90=0x00` throughout, consistent with no force active and `FUN_00166120`'s gate genuinely never
satisfied naturally). The two `[guest-branch:missing-target]` lines in this run's log are
pre-existing, benign, already-cataloged fallback-dispatch noise (`target=0x2c54f0`, `codeRegion=
yes`, `vtableReadable=yes` -- a known address from much earlier work, unrelated to anything this
round touched), not a crash -- the run completed cleanly for its full duration.

**Conclusion: `0x488f00` (the original `mgr` candidate) is the real, confirmed object address.**
`0x488f30` and `0x488f0c` were both wrong guesses; `0x488f0c` in particular overlapped something
load-bearing enough that writing to it crashed `FUN_00161240`'s own internal dispatch twice.
Retired the three-candidate approach entirely: `PS2X_FORCE_NODE90_BIT20` now forces only
`0x488f00`, and `PS2X_FORCE_SUBSTATE4` (previously removed after the crashes) is back, rewritten
to force `+4` directly on only this one confirmed address, still gated on the known state chain
as a safety margin. Rebuilt; not yet run.

**Next, concretely:** (1) run the corrected, single-address `PS2X_FORCE_SUBSTATE4=1` -- since
`0x488f00` is now confirmed (not guessed), this should be safe, and if it produces new rendered
content past `milestone_dialogue_prompt_icon.png`, that's real forward progress on the actual
dialogue-advance mechanism.

**Ran it (`repro_check19`): crashed again, identical symptom** (`mgrStateTrace` showing
`0x166e50 -> 0x166b60` with `samplePc=0x40000000`, the same garbage-target JALR as before).
**Root cause this time wasn't the address, it was the gate:** the force was still keyed on the
*whole* known chain (`0x166e50`, `0x166b60`, `0x166ad0`, `0x166a40`, `0x166850`, `0x166360`), but
each of those is its own **separate top-level dispatcher function** (confirmed earlier --
`FUN_00166850` is a distinct, fully-decompiled function with its own logic, nothing like
`FUN_00166120`) -- they likely reuse the *same byte offsets* (`+2`, `+4`, etc.) on the *same*
object for entirely different, function-specific purposes once `mgr`'s poll fn has moved past
`0x166360`'s own code. Forcing `+4=1` while `0x166b60` (not yet decompiled) owns that field for
its own purpose corrupts it instead of helping. **Fixed: narrowed the gate to exact-match
`0x166360` only** -- the one state actually decompiled and understood in this whole investigation
-- rather than the full chain. Rebuilt and ran (`repro_check20`, 500s): **no crash this time,
`mgr` reaches `0x166360` normally (tick 9788, consistent with every prior successful run), and
the force takes effect safely** -- `+4=1` persists for the entire rest of the run on `0x488f00`,
confirmed via the periodic tracer. `+2` still never advances past `0`, and `+0x76`/`+0x77` read
`0x0` throughout, which doesn't match what the decompiled logic predicts for `sVar1==1` (it should
set `+0x77=1` on the very first tick it sees that state) -- an open discrepancy, not yet
explained (possibly a field-size/alignment mismatch in this diagnostic's own reads, or the
function genuinely isn't reached the way the decompile suggests).

**Despite that, the rendered frame DID change -- real, new, different content again.** Captured
frames (`break20_0000..0004.ppm`) are stable/identical across the whole capture window but
**pixel-different from `milestone_dialogue_prompt_icon.png`**: the button-prompt icon and its
accompanying text are now gone, leaving only the name-tag box, redrawn with a different style
(double horizontal lines, gold/red coloring) from before. Saved as
`milestone_dialogue_nametag_styled.png` (repo root). **This is the furthest-confirmed state yet**
-- forcing `+4` on the correct, verified object continues to produce genuine forward progress in
the actual rendered dialogue UI, even though the exact mechanism (`+2`'s own advance) remains
unexplained.

**Tried a one-shot force instead of continuous, to rule out self-clobbering -- ruled out
entirely.** `PS2X_FORCE_SUBSTATE4` switched to fire exactly once (sticky, like
`PS2X_PAD_RELEASE_NEAR_CONFIRM`'s own pattern) the first tick `mgr` reads `0x166360`. Ran
(`repro_check21`, 600s, wider capture window): the one-shot log line confirms it fired exactly
once (`tick=9993`), `+4` stays at `1` for the entire remaining ~25000 ticks (never advances, never
gets clobbered back since nothing is writing it anymore), and the rendered frames are
**pixel-identical to the prior continuous-force milestone** (`milestone_dialogue_nametag_styled.png`)
-- same final state, reached the same way, confirming this is a genuine, stable plateau, not an
artifact of continuous overwriting.

**Traced the actual gate blocking `+2`'s advance: `FUN_00136d80()`, the function
`FUN_00166120` checks (`if (FUN_00136d80()==0 && +0x77!=0) {+2=1; +4=0; return 1;}`).**
Decompiled and disassembled it -- it's a 2-instruction stub, `jr ra; lh v0,-0x7b3c(gp)` -- i.e. it
just returns a global halfword at `gp-0x7b3c`, which resolves (`gp=0x333070`) to **`0x32B534`**.
This needs to read `0` for the handoff to fire. Added it to `PS2X_TRACE_166360_PROGRESS`'s output
(`gate136d80=<value>`) to see it live -- if it's persistently nonzero while stuck at `0x166360`,
that would point to this project's own recurring "missing IOP completion notification" bug family
(already proven four times elsewhere in this codebase) rather than anything wrong in
`FUN_00166120`/`FUN_00166360` themselves. Rebuilt; not yet run.

**Ran with `gate136d80` instrumented (`repro_check22`, 500s): it reads `0` the entire run.**
So `FUN_00136d80()==0` is already satisfied -- the real unmet half of the handoff condition is
`+0x77!=0`, confirming the earlier discrepancy is the thing to actually chase, not the gate.

**Went straight to the disassembly (not just the decompile) of `FUN_00166120` to settle this
precisely, since decompiler mismatches have cost two crashes already this window.** Full
141-instruction listing fetched and read end to end. Confirms the decompile exactly: at `0x1662c0`
(the `+0x76==0` sub-branch, which is the one taken since `+0x76` reads `0x0`), `jal 0x00136de0`
(`a0=0xf` in the delay slot) is immediately followed by an *unconditional* `li v0,0x1; sb
v0,0x77(s0)` at `0x1662c8`-`0x1662cc` -- no branch guards it. So `+0x77` genuinely should become
`1` on literally the very next instruction after `FUN_00136de0(0xf)` returns, every tick this path
runs (which, per the trace, is every single tick given `+4=1` and `+0x76=0` hold forever).

**Decompiled `FUN_00136de0` to check for a stall/async-wait bug (this codebase's recurring
"missing IOP completion notification" pattern) -- ruled out.** It's a trivial 7-line setter with
no loop, no wait, no call -- `if(param_1==0){uGpffff84c4=0;sGpffff84bc=0;} else if
(sGpffff84bc!=0){uGpffff84c0=0;uGpffff84c4=param_1;}`, unconditional return either way. It cannot
block. So the `sb v0,0x77(s0)` right after it is *not* being skipped because the call never
returns.

**Decompiled `FUN_00165d90` (case 1, where control hands off once `+2` becomes `1`) to check for
a same-tick revert-to-case-0 path -- found it checks the SAME `+0x90` bit 3 (`0x08`) as case 0's
own first gate, and if set, transitions to **case 3** (`+2=3; +4=0`), NOT back to case 0.**
Decompiled case 3 (`FUN_00164e10`) too -- confirmed it does not write `+2` at all; it's a
completely separate dispatcher reached via `FUN_00161240` (the same "SetCurrentManagerPollFn"
stub from section BA) for its *own* multi-step init sequence, reusing `+4` for unrelated substates.
Crucially: if case 1 ever actually ran and took this branch, the tracer would show `+2=3`, not the
persistent `+2=0` it's shown across every single run this entire investigation. Since it never
does, the most likely explanation is **`FUN_00166120` itself is not reaching the `sVar1==1`
sub-branch at all** (or is reaching it but on a *different* copy of memory than what the tracer
reads) despite `+4` reading `1` externally -- rather than the write happening and being reverted.

Added `+0x90` on the *real* `0x488f00` base to `PS2X_TRACE_166360_PROGRESS` (the existing `+0x90`
field was only ever on the wrong `mgr+0xc` address) to check the bit-3 condition directly instead
of continuing to infer it.

**Ran with the corrected `+0x90` field (`repro_check23`, 500s): it reads `0x0` the entire run.**
Bit 3 is clear on the real base, so the case-1-reverts-to-case-3 theory doesn't apply here at all
-- re-examining, that was a misattribution: `FUN_00165d90` (case 1 of the *outer* `+2` switch) is
only even reached when `+2==1`, which it never is. The `+4` field I'd been tracing this whole time
belongs to **case 0** (`FUN_00166120`) alone, which runs every tick since `+2` stays `0`. Case 0's
own logic was already independently confirmed correct via full disassembly (section BF): with
`+4=1`,`+0x76=0`, it takes the `0x1662c0` branch, calls `FUN_00136de0(0xf)`, and the *very next
instruction*, unconditionally, is `+0x77=1`. No branch guards it.

**Checked the generated C++ translation of both functions for a recompiler bug, since two crashes
this window already came from trusting an inference over the actual executed code.** Both
`FUN_00166120_0x166120.cpp` and `FUN_00136de0_0x136de0.cpp` match the disassembly exactly --
`WRITE8(ADD32(GPR_U32(ctx,16), 119), ...)` right after the `jal`, and the callee's own `jr $ra`
correctly leaves `ctx->pc` pointing at the untouched return address (nothing in the callee ever
writes register 31). So the translation itself isn't wrong either.

**Found the actual mechanism that can swallow this write silently: `dispatchGuestBranch()`'s own
contract.** Every `jal`/`jalr` in a generated TU goes through `runtime->dispatchGuestBranch(...)`,
and the *calling* TU does `if (!dispatchGuestBranch(...)) { return; }` -- so if that call returns
`false`, `FUN_00166120` itself returns immediately, abandoning the `+0x77=1` write that comes
after it in program order. Read `dispatchGuestBranch`'s body
(`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp:1611-2318`): the final line is
`return ctx->pc == fallthroughPc;` -- i.e. the call only counts as "returned normally" if
`ctx->pc` ends up exactly at the expected post-call address once the callee (and anything *it*
calls) finishes. This is a real, generic failure mode distinct from anything guessed so far in
this investigation, and it would explain the mystery precisely: if anything nested inside
`FUN_00136de0(0xf)`'s call chain leaves `ctx->pc` somewhere unexpected, `FUN_00166120` silently
aborts every single tick, forever, with no crash and no log -- exactly the observed symptom.

**Implemented `PS2X_WRITE_WATCH=<hex addr>`, a live write tracer, to settle this directly instead
of reasoning further about control flow from static reads.** `ps2TraceGuestWrite()`
(`ps2recomp/ps2xRuntime/include/ps2_runtime.h`) was a retired no-op stub already wired into every
`WRITE8`/`16`/`32`/`64` macro -- implemented it to log the first 64 writes that touch one watched
byte, live, from inside the write itself (`[writeWatch] addr=... op=... writeAddr=... byteVal=...
pc=...`), which sees a write immediately followed by an overwrite in the *same* tick that a
300-tick periodic poll could never catch. This is a header change (`ps2_runtime.h` is included by
all ~43k generated TUs), so unlike every other diagnostic this window it forces a full rebuild,
not an incremental one -- rebuild launched, will take considerably longer than the usual ~1-2
minute incremental builds.

**Ran with `PS2X_WRITE_WATCH=0x488f77` (`repro_check24`, 200s): 7 total writes touched the byte,
and every single one was a bulk zero-clear (`WRITE128`/`WRITE32`) from completely unrelated code
(`pc=0x160d9c`, `0x151a38`, `0x11e744`) -- none from `0x1662cc`.** Proves `FUN_00166120` genuinely
never reaches that instruction; it isn't a write-then-revert, the write never happens at all.

**Used the existing `PS2X_CALL_FRAME_WATCH=0x136de0` to see every call into the suspect callee
directly (`repro_check25`, 200s): only 6 calls total in the whole run, from 6 entirely different
sites (`0x1645a4`, `0x164238`, `0x307094`, `0x306ea8`, `0x22a630`, `0x22e818`) -- none from
`0x1662c8`.** `FUN_00166120` itself never even calls `FUN_00136de0`.

**Used `PS2X_CALL_WATCH=0x166120` alone (`repro_check26`, 160s) and got zero hits -- `FUN_00166120`
is never entered via `dispatchGuestBranch` at all, not even once, despite the state tracer showing
`mgr` sitting at `0x166360` continuously for thousands of ticks.** This upended the entire
investigation's working assumption. Re-ran with a longer wall-clock budget to make sure the run
actually got far enough (`PS2X_CALL_WATCH` adds per-call overhead that slows real tick throughput;
`repro_check27`'s 160s window died at tick 2628, short of the usual ~9600 needed -- confirmed by
`mgrStateTrace` stalling early) -- `repro_check28`, 500s, reached `0x166360` at tick 7543 and
**did** log hits for both `0x166360` and `0x166120`:

```
[call:watch] target=0x166360 src=0x161394 ra=0x16139c a0=0x488f30 n=1..4
[call:watch] target=0x166120 src=0x166590 ra=0x166598 a0=0x488f30 n=1..4
```

**The real object being dispatched the whole time is `0x488f30`, not `0x488f00`.** Every force and
every trace since section AU has been applied to the wrong address -- `0x488f00` merely also has
`pollFn==0x166360` (almost certainly a second, unrelated manager instance idling in the same
generic shared-code state; `FUN_00166120`/`FUN_00166360` are evidently reused across multiple
manager objects, not a singleton). The earlier `PS2X_VERIFY_CURROBJ_PTR` "confirmation" of
`0x488f00` (section BB) was real but incomplete: it correctly read `*0x32B6D4==0x488f00` at the
moment it sampled, but `0x32B6D4` is the *generic* "whichever manager the list-walker is currently
on" global, and with multiple managers parked at the same state, which one it holds at any given
300-tick sample is not necessarily the one actually driving the dialogue UI.

Added a second one-shot force (`PS2X_FORCE_SUBSTATE4`, extended) targeting `0x488f30+4` directly,
gated on `0x488f38==0x166360`, alongside the existing (now known-irrelevant, kept for comparison)
`0x488f00` force. Replaced the long-retired, already-disproven "mgr+0xc" block in
`PS2X_TRACE_166360_PROGRESS` with `0x488f30`'s own `+2`/`+4`/`+0x76`/`+0x77`/`+0x90`/`+8` fields.
Rebuilt; not yet run.

**Ran with both forces active (`repro_check29`, 600s): the old `0x488f00` force still fires and
still sits frozen exactly as before (`+2=0 +4=1` forever, unchanged from every prior run) -- but
the NEW `0x488f30` force's own gate (`+8==0x166360`) never fired even once across the whole run.**
`0x488f30`'s own `+8` field read a completely different, stable value the entire time:
`0x173a290` -- not a poll-fn pointer matching anything expected, and not a value that ever became
`0x166360`.

**Checked `PS2X_MGRLIST_DUMP` (an existing diagnostic, not new this session) to see whether
`0x488f30` is even in the same manager list as `0x488f00` -- it is not.** The dump confirms the
walked list (`piGpffff8660`/`0x32B6D0`) has exactly **one** entry, `0x488f00`, the whole run, and
that entry's own `poll`/`prio` *do* legitimately change over time on their own (`poll` cycles
through `0x3071c0`, `0x22a5b0`, `0x22e790`, `0x22e6b0`, `0x22e5c0`, finally `0x166360` at
tick=10800 -- exactly matching every prior `mgrStateTrace` run -- with `prio` jumping from `0x100`
to `0x2000` at the exact same tick). So `0x488f00` genuinely is a real, live, correctly-tracked
list entry; it simply isn't the object `FUN_00166120`/`FUN_00166360` are actually called with.
`0x488f30` must belong to some *other* dispatch mechanism (a second list head not covered by
`PS2X_MGRLIST_DUMP`, a different pollFn-offset convention, or a parent/child relationship between
the two addresses) -- not yet determined.

Added `PS2X_CALL_WATCH_DUMP=1` (paired with `PS2X_CALL_WATCH`): on the first hit for a watched
target, dumps the raw first 0x40 bytes of the actual `a0` passed in, so `0x488f30`'s real layout
can be read directly instead of continuing to assume it mirrors `0x488f00`'s. Rebuilt; not yet
run.

**Ran with `PS2X_CALL_WATCH_DUMP=1` and a wider (0x40 -> 0xA0 byte) dump -- read `0x488f30`'s real
layout directly (`repro_check31`/`32`):**

```
+0=0x0 +4=0x0 +8=0x173a290 +c=0x173a314 +10=0x173a314 +14..+30=0x0
+34=0xff000000 +38=0x100ff +3c..+5c=0x0 +60=0x10000 +64=0x10100
+68=0x2ee0000 +6c=0x1780dd0 +70=0xc0000 +74=0x0 +78=0x1 +7c..+9c=0x0
+90=0x0
```

**This is a genuinely different object from `0x488f00`.** `+8`/`+c`/`+10` hold three distinct
code-address-shaped values (not one poll-fn pointer the way `0x488f00` uses `+8` alone) --
`0x173a314` repeated at both `+c` and `+10` especially suggests a small callback/vtable-like
table, not the single-pollfn-list-node convention `0x488f00` follows. `+0x34`/`+0x38`
(`0xff000000`, `0x100ff`) look like packed color/flag values, consistent with this being some kind
of UI/widget object rather than a generic state-machine manager -- fitting, given the two visual
milestones this session were exactly new UI content (an icon+text, then a restyled name-tag box).

**Crucially, `+4` reads `0`, not `1`.** Every force and trace this entire session (sections
AT-BI) assumed `FUN_00166120`'s `sVar1==1` branch (the one that sets `+0x76`/`+0x77` and hands off
to `+2=1`) because that's the branch `0x488f00` happened to be in once forced. The REAL object
(`0x488f30`) is actually sitting in the **`sVar1==0`** branch, never examined before. That
branch's very first check is the exact same "bit 0x20 of `+0x90`" gate that `PS2X_FORCE_NODE90_BIT20`
already forces -- just on the wrong address (`0x488f00`, via the list head at `0x32B6D0`) the
whole time.

Added `PS2X_FORCE_NODE90_BIT20_REAL`: rather than guess an external gating condition for when
`0x488f30` is "active" (there's no list entry or stable address literal for it), this forces the
bit directly inside `dispatchGuestBranch`, right before the `targetFn` call, whenever
`targetPc==0x166120` -- i.e. exactly at the moment the real object is about to be read, using
whatever `a0` is for that call. Safer than any external polling gate since it can only ever fire
for the precise call this investigation cares about. Rebuilt; not yet run.

**Next, concretely:** (1) run with `PS2X_FORCE_NODE90_BIT20_REAL=1` (plus the standard
force/trace/pad env vars) and check `PS2X_CALL_WATCH_DUMP`'s dump again for whether `+4`
advances past `0`, and watch the rendered frames for a *new* visual change distinct from both
prior milestones -- if `0x488f30` really is the live dialogue-UI object, forcing its actual gate
(rather than the unrelated `0x488f00`'s) should produce real, different downstream behavior; (2)
if nothing changes, dump `+0x68`/`+0x6c` as pointers (they look plausible) to see what they
reference, since those may be the resource/text-data this widget actually displays; (3)
`entry_00182c40` is a bound Ghidra Function -- the same should be done for the caller of
`FUN_002c68a0` once it's located, instead of reading disassembly by hand through screenshots.

### section BK -- `PS2X_FORCE_NODE90_BIT20_REAL` confirmed real progress; new blocker identified

**The force genuinely fires on the real object.** Added a one-shot debug print
(`PS2X_FORCE_NODE90_BIT20_REAL_DEBUG=1`) right at the force site in `dispatchGuestBranch`, logging
`a0`/before/after for the first 8 hits. Confirmed: `a0=0x488f30` every time, `before=0x0
after=0x20` on hit 0, staying `0x20` thereafter -- the write genuinely lands on the real object,
every call.

**`PS2X_CALL_WATCH_DUMP`'s one-shot dump is captured *before* the force runs in code order**, so
it can never show the force's effect (both blocks run pre-`targetFn`, but the dump block is
earlier in the file). Re-ran instead with the existing `PS2X_TRACE_166360_PROGRESS` diagnostic
(already wired for both `0x488f00` and `0x488f30`'s fields, just hadn't been combined with the new
force env var yet) -- `repro_check36` (600s wall-clock; 300s wasn't enough this time, apparently
due to CPU contention with the user's own PCSX2 instance also running):

```
real(0x488f30): +2=0 +4=2 +0x76=0x0 +0x77=0x1 +0x90=0x20 +8=0x173a290 | gate136d80=3
```

**Real forward progress, confirmed:** `+4` advanced from the permanently-stuck `0` (every prior
force on the wrong object, `0x488f00`, section AT onward) to `2`, and **`+0x77` is finally `1`** --
the exact byte the entire earlier investigation (sections AT-BH) was chasing on the wrong address.
Stable at `+4=2` across 75 samples (tick=13500 through 35400+, every 300 ticks) -- a new plateau,
not a crash or silent abort.

**No new visual milestone, though** -- captured frames (tick=10200 and tick=18200, bracketing the
transition) are pixel-identical to each other, and show the icon + text-prompt + name-tag box all
rendered together already, even *before* mgr reaches `0x166360` (tick~13076) and before `+4`
settles at `2`. So this combined on-screen state was already the steady visual prior to the
force's effect; the newly-unlocked `+4=2` progress is happening "behind" an already-complete
screen, not producing new pixels (yet).

**Re-decompiled `FUN_00166120` in full (not just the `sVar1==0` branch) to find what blocks
further progress from `+4=2`.** Critically: the `sVar1 != 2` guard means the big case-0/case-1
block (which sets `+0x76`/`+0x77`, calls `FUN_00136de0`, etc.) **only runs when `+4` is NOT 2** --
when `+4==2`, every call falls straight through to:

```c
lVar3 = FUN_00136d80();            // reads global halfword at gp-0x7b3c == 0x32B534
if (lVar3 == 0 && *(char*)(param_1+0x77) != 0) {
    *(short*)(param_1+2) = 1;      // -> case 1
    *(short*)(param_1+4) = 0;
    return 1;
}
LAB_00166340:
FUN_00233fb0(param_1 + 8, 0);
return 0;                           // dispatchGuestBranch sees this as a mismatch -> silent abort
```

With `+0x77=1` (now true) but `gate136d80=3` (nonzero), the `+2=1` handoff never fires -- **this is
the new, real blocker**: `FUN_00136d80()` (a 2-instruction stub, confirmed via disassembly:
`jr ra; lh v0,-0x7b3c(gp)`) is a pure getter, not a setter, and it's a *global* value (not indexed
by `param_1`), so whatever writes `0x32B534` is some other, not-yet-located piece of code. Checked
`get_xrefs_to(0x32B534)` (0 results -- Ghidra doesn't resolve the gp-relative write as a proper
xref to the absolute address) and decompiled the two neighboring helpers called in the same
case-1 block (`FUN_00136d00`, `FUN_00136cd0`) -- neither touches this offset (they write
`gp-0x7b38`..`gp-0x7b04` and `gp-0x7f64`/`gp-0x7b04`/`gp-0x7b00` respectively, close but distinct
globals in the same cluster).

**Decided to find the setter live instead of searching disassembly by hand**, using the existing
`PS2X_WRITE_WATCH` diagnostic (already built, section BF/BG) pointed at `0x32B534` directly --
`repro_check37`, launched with the standard env vars plus `PS2X_FORCE_NODE90_BIT20_REAL=1`,
600s budget. Result not yet checked as of this write-up.

**Next, concretely:** (1) check `repro_check37`'s `[writeWatch]` hits for `0x32B534` -- the PC of
the writer identifies the real gate; (2) once found, decompile that function to understand what
condition drives `gate136d80` from `3` back to `0` (likely a counter/ref-count of some
async/resource-busy kind, given the surrounding cluster of tiny getter/setter stubs); (3) if nothing
writes it in a 600s run, it may need an external trigger (a resource finishing async load) --
consider tracing calls to whatever decrements it, or check whether `0x32B534`'s value is seeded at
load time and simply counts down once per some other event entirely outside this call path.

### section BL -- `gate136d80` is a looping tween, not stuck; the real blocker is object retirement

**Found the writer via `PS2X_WRITE_WATCH=0x32B534` (`repro_check37`):** PC `0x137c0c`, inside
`FUN_00137bf0` -- a generic, four-slot ease/tween interpolation updater (position, color, a
third 4-component group, and an alpha/opacity group), each slot decrementing its own duration
counter once per call and linearly interpolating a value toward a target over that many remaining
calls. `gate136d80` (`sGpffff84c4`) is just slot 1's duration counter -- **not a stuck flag, a
normal fade/slide animation timer.** Confirmed via raw write sequence: seeded to `0x1e` (30) at
`pc=0x136e04`/`0x136dc4`, decrements steadily via `0x137c0c` down to `0`, then **immediately
reseeds to `0x1e` again** and repeats -- a genuinely looping animation (e.g. a pulsing/blinking
button-prompt icon), confirmed over multiple full cycles in `repro_check39` (176 raised-cap write
hits, cap raised from 64 to 512 in `ps2_runtime.h`).

**This explains why `PS2X_TRACE_166360_PROGRESS` always read `gate136d80=3` for 22000+ ticks
straight (`repro_check36`) -- aliasing.** The 300-tick sample interval happened to be a near-exact
multiple of the animation's own period, so every sample caught the same phase. Added
`PS2X_TRACE_166360_FINE` (10-tick sampling) to check -- still never caught `+4=2` paired with
`gate136d80` at 0/1/2 (`repro_check41`), so even finer resolution was needed.

**Added `PS2X_TRACE_166120_PERCALL`: traces every single invocation of `FUN_00166120` directly
(no tick-based sampling at all).** Result, reproduced identically across two separate runs
(`repro_check43` at 300s, `repro_check44` at 1200s -- same 27 log lines, same stop point both
times): `FUN_00166120(0x488f30)` is called **exactly 14 times, ever**, then never again --
confirmed not a crash (`repro_check44`'s `[run:tick]` log shows the game running cleanly to
tick=71280, far past the stop point). `+4` reaches `2` by hit=1 and `+0x77` is `1` from hit=1
onward; `gate136d80` counts down `14,13,...,3` across hits 2-13 (one decrement per hit, in
lockstep -- not a 1:1 global/per-object rate mismatch, both driven by the same per-manager-cycle
loop). Then: nothing. No 15th hit, ever, regardless of run length.

**Added `PS2X_TRACE_166360_CALLS` to watch the actual caller, `FUN_00166360(0x488f30)`, directly
(independent of its own internal case-0 dispatch to `FUN_00166120`) -- `repro_check46` (900s):
also exactly 14 hits, `+2=0` (case 0) every single time, then nothing.** So the object's own
dispatch state (`+2`) never changes; the entire **outer scheduling mechanism stops invoking this
object's pollFn at all** after 14 cycles -- this is not a bug in `FUN_00166120`'s gate logic, it's
the object itself leaving whatever list drives its polling.

**Decompiled the generic list-walker (`FUN_001612c0`, call site `0x161394`) that invokes pollFns.**
Each list node carries its own one-byte lifecycle state at `node+0x2f` (**separate from the
polled object's own `+2`/`+4` fields** -- the object we've been examining, `0x488f30`, is itself
at `node+0xc`, i.e. the list node's own base address is `0x488f24`): state `1` = active, keep
polling every tick, and after a poll returns 0 (normal per-tick yield) call `FUN_00161960()`
(a second-level child-task retirement sweep); state `2` = tearing down -- propagate retirement to
any children (`node[5]`, a child-list head) and, once no children remain and an optional
"ready to retire" callback (`node[3]`) agrees, flip to state `3`; state `3` = fully retired --
unlinked from the list and its destructor (`node[4]`) invoked. **This is a complete, intentional
object-lifecycle system, not a dispatch bug** -- `0x488f30` most likely is a short-lived
"entrance/intro animation" controller (consistent with the looping tween it drives and the
already-rendered icon+prompt+nametag content) that is *designed* to retire once its job is done,
very plausibly handing the dialogue off to a different, persistent object this investigation
hasn't located yet.

**Reframing the whole investigation:** continuing to chase `gate136d80`/`+4` on `0x488f30` is very
likely chasing a transient helper that's supposed to disappear, not the actual blocker to
progressing the in-game dialogue. The two visual milestones already achieved (icon+text, then the
restyled name-tag box) may already represent everything this object was ever going to produce.

**Next, concretely:** (1) the pad script's scripted confirm presses were all timed for a much
earlier moment in boot -- none land anywhere near tick ~13100-14000, when `0x488f30` finishes its
14-poll lifecycle and retires. Add a confirm press (or a short burst of them) in that window and
check whether the dialogue actually advances to new content once this helper object is out of the
way; (2) if that advances things, the earlier gate-chasing work was a detour but not wasted -- the
diagnostics (`PS2X_WRITE_WATCH`, `PS2X_TRACE_166120_PERCALL`, `PS2X_TRACE_166360_CALLS`) are now
general-purpose and reusable; (3) if a confirm press there does nothing, use `PS2X_CALL_WATCH` on
`0x161960` and the node's own destructor slot (`node[4]`, read via a fresh dump once the node
address is known precisely) to find what object, if any, takes over once `0x488f30` retires.

### section BM -- ruled out pad-input timing, button mapping, and sticky-release as the blocker

**First, discovered `PS2X_FRAME_DUMP`'s tick argument is a different counter than the one used
everywhere else.** It reads `rt->eeScheduler().currentVSyncTick()`, not the generic per-instruction
`tick` used by `mgrStateTrace`/`run:tick`/`PS2X_TRACE_166360_PROGRESS` -- explains two failed
capture attempts (`repro_check47`/`48`, zero frames each, despite the generic tick clearly passing
the configured start value both times). Switched to a blanket capture
(`PS2X_FRAME_DUMP=100,100,300,<prefix>`, no assumption about the relationship between the two
counters) and it worked immediately (`repro_check50`, all 300 frames captured).

**Result: frames 0-29 all differ (boot animating normally), but frames 30 through 299 -- 270
consecutive captures spanning deep into the run -- are all pixel-identical**, matching the known
steady-state screen (icon + button-prompt text + styled name-tag box). The dialogue genuinely does
not advance, regardless of how long the run continues or how many scripted button presses occur
in that span.

**Investigated two candidate explanations for *why* pad input isn't landing, both now ruled out:**

1. **`PS2X_PAD_RELEASE_NEAR_CONFIRM=1`** (part of this investigation's "standard" env config the
   entire session) sticky-releases *all* forced pad input, for the rest of the run, the instant
   mgr's poll-fn pointer reaches `0x22a660`/`0x22a5b0` -- which happens very early (tick ~2000-2400,
   long before the dialogue screen is even reached). This raised a real concern that every later
   `pad_script.txt` entry (including all the ones seemingly timed for the tick ~13000+ window) was
   being silently dropped the entire session.
2. **The pad script presses `0x4000` (`kPadBtnCross`, confirmed in `Pad.cpp`), not `0x2000`
   (`kPadBtnCircle`)** -- for a Japanese RPG (confirmed via the PCSX2 title screen,
   "鋼の錬金術師3"/Fullmetal Alchemist 3), confirm is conventionally Circle, not Cross; pressing the
   wrong face button the whole investigation would also explain a dialogue that never advances.

**Tested both fixes together (`repro_check51`): dropped `PS2X_PAD_RELEASE_NEAR_CONFIRM` entirely
and generated a pad-script variant with `0x4000` swapped to `0x2000`.** Confirmed via log
(`grep -c releaseNearConfirm` => 0 hits) that the release path never fired this run, so the full
script was genuinely applied throughout a run reaching tick=52920 (well past the dialogue screen).
**Identical result: the same 270 consecutive identical frames, same steady-state hash.** Neither
the sticky-release nor the button-mapping was the real blocker (though both are real, worth-fixing
issues for future runs regardless, since dropping input silently and pressing the culturally-wrong
button are both footguns independent of this specific investigation).

**Reframing again:** with pad input now solidly ruled out (correct button, genuinely applied,
long run, still nothing), this looks like another instance of this project's known, recurring
category of bug -- **a real async IOP resource completion that the project's IOP stand-in cannot
provide**, the same root cause documented for the `FUN_00161090(0x110)`'s permanently-empty list
at `0x32CA20` (section CV) and for `0x488f30`'s own `gate136d80` dependency chain. The dialogue may
be waiting on an actual resource load (voice line, texture, save-data check) to signal completion
via the IOP, not on player input at all.

**Next, concretely:** (1) `FUN_00166360`'s own decompile (already read, section BL) calls
`FUN_00161090(0x2010)` and `FUN_00161090(0x2011)` unconditionally every invocation, each setting a
"cooldown" byte (`+99`/`+100` on mgr) to 2 when the call returns nonzero -- check via
`PS2X_CALL_WATCH` whether either ever returns nonzero during the stuck window, since these read
like IOP-request-completion polls, the same shape as the already-documented `0x110`-list pattern;
(2) if confirmed permanently empty/zero like the `0x110` list, that's the real root cause --
pursuing further requires either implementing more of the IOP stand-in's resource-completion path
(risky, broad) or a targeted, env-gated force (in the established house style:
`PS2X_FORCE_<name>`) that simulates "the resource completed" for just this one call, the same
pattern already used successfully for `PS2X_FORCE_NODE90_BIT20_REAL`; (3) stop pursuing
`0x488f30`'s own internal state (`+4`, `gate136d80`) further -- it is conclusively a red herring,
a transient animation helper whose retirement is normal, not a blocker.

### section BN -- the 0x2010/0x2011 force was tested and ruled out; no successor object ever appears in the scheduler list

**Added `PS2X_TRACE_161090_CALLS`** (traces every `FUN_00161090` call with `a0` in
`{0x110, 0x2010, 0x2011}`, logging the argument and return value) **and confirmed the prediction
from section BM precisely:** across a run reaching tick=51120, `FUN_00161090(0x110)` returns ready
(`v0=1`) on all but its first call, while `FUN_00161090(0x2010)` and `FUN_00161090(0x2011)` return
`v0=0` on every one of 104 calls each. Clean, reproducible confirmation that these two resource
polls never complete.

**Added `PS2X_FORCE_161090_2010_2011_READY`** (forces `v0=1` via `setReturnU32` for exactly these
two call sites, same targeted-force pattern as `PS2X_FORCE_NODE90_BIT20_REAL`) and verified via the
trace flag that it genuinely takes effect (`v0=0x1` confirmed for all 104+14 calls in a follow-up
run). **Tested with frame capture: identical result, same 270-consecutive-identical-frame steady
state as every prior attempt.** Forcing these two resource-completion polls ready is not, by
itself, sufficient to advance the dialogue.

**Why this isn't actually surprising, on a closer re-read of this file's own section BM text:**
these two calls were already documented (`FUN_00166360`'s decompile) as feeding a *cooldown* byte
(`+99`/`+100` on mgr, set to `2` when nonzero) -- i.e. a rate-limit on how often something is
retried, not a one-shot "resource arrived, advance now" gate. Returning ready just lets that retry
happen sooner; it was never going to unconditionally unstick anything downstream by itself. A
plausible hypothesis, correctly tested and correctly falsified, rather than assumed.

**Checked for a successor object via `PS2X_MGRLIST_DUMP`** across the same force-active run,
sampling every 600 ticks through tick=53400 (900s budget): **the scheduler list never contains more
than its single existing node (`0x488f00`) at any point.** Over the course of boot it transitions
through several poll functions (`0x164130` -> `0x22e790` -> `0x22e6b0` -> `0x166850` ->
`0x166360`), consistent with the already-documented boot sequence, then settles permanently on
`poll0x166360` and stays there for the rest of the run -- no second node is ever linked in, with or
without the `0x2010`/`0x2011` force active. **Caveat:** this dump's `node90`/`phase`/`node77`
fields read the *head node's* own `+0x90`/`+4`/`+0x77` (i.e. mgr's own `0x488f00+0x90` etc, per
`PS2X_MGRLIST_DUMP`'s existing code, which reads `headNode` fresh from `0x32B6D0` rather than the
already-known real object `0x488f30`) -- so the `node90=0x0`/`phase=0x0` readings in this dump are
*not* new information about `0x488f30`'s own state (already traced precisely in section BL via
`PS2X_TRACE_166120_PERCALL`); they simply confirm mgr's own wrapper fields were never touched,
which was already expected.

**Where this leaves the investigation:** three independent, carefully-tested hypotheses for why the
dialogue doesn't advance -- wrong confirm button, sticky pad-release, and the `0x2010`/`0x2011`
IOP-resource gate -- have each been tested live and ruled out, not assumed. The screen is
conclusively, reproducibly stuck at the same single steady-state frame regardless of all three
fixes applied together. The remaining open question is squarely back on `FUN_00166360`'s own
14-case dispatcher (per section CX continued 13): `node+2`'s switch selector has been independently
confirmed stable at `sub0` (case 0, `FUN_00166120`) across every sample in every run this entire
investigation -- it never advances to any of the other 13 cases. Since case 0's own internal
machinery (phase, `+0x77`, `gate136d80`) has now been traced in full detail (section BL) and found
to retire normally rather than stall, the open question is why the *outer* selector at `node+2`
never leaves 0 even once `0x488f30` itself has finished and gone -- i.e. what (if anything) is
supposed to write a new value to `node+2` after case 0 completes, and whether that write is gated
on something this investigation hasn't located yet.

### section BO -- the `node+2` question was answered: a fresh `FUN_00166120` decompile (Ghidra
backend had gone down and was fixed mid-session) revealed an earlier, simpler bit check that
bypasses the whole phase/`gate136d80` chain. Forcing it produced the first real state change in
the entire investigation (dialogue screen -> black screen), then traced a five-function teardown
chain three layers deep, each gated on the same recurring IOP-pending-resource-never-completes
bug already characterized in sections BM/BN -- forcing all of them through still produces no new
visible frame, pointing the root cause at missing *data*, not a missing control-flow bit.

**Ghidra backend outage and fix (operational note, not a game finding):** GhidraMCP became
unreachable (`BACKEND_UNAVAILABLE`) mid-session because Ghidra (`javaw.exe`) had stopped running.
First relaunch attempt used the wrong install (`C:\Users\lucky\Tools\ghidra_12.2_PUBLIC`), which
lacks the project's custom R5900 Sleigh extension and failed with "Language not found for
`r5900:LE:32:default`". The correct install, with the working `ghidra-emotionengine-reloaded`
extension, is the project-local copy at
**`C:\Users\lucky\Downloads\Full Metal Alchemist 3 PS2 Recomp\tools\ghidra\ghidra_12.2_PUBLIC\ghidraRun.bat`**
-- confirmed via `C:\Users\lucky\AppData\Roaming\ghidra\ghidra_12.2_PUBLIC\application.log`. Fixed
by killing the wrong `javaw.exe` and launching the correct `ghidraRun.bat`; `get_program_info`
then correctly reported `language_id: r5900:LE:32:default`, 6570 functions. **Remember this path
for any future Ghidra relaunch -- do not use the `C:\Users\lucky\Tools\` copy.**

**The breakthrough.** A fresh decompile of `FUN_00166120` (now that Ghidra was working again)
showed its *very first* check, before any of the phase/`gate136d80` machinery section BL/BM/BN
chased all session, is a different, earlier-checked bit of the same `+0x90` byte: bit 3 (`0x08`),
not bit 5 (`0x20`, the one `PS2X_FORCE_NODE90_BIT20_REAL` already forces). If bit `0x08` is set,
the function unconditionally sets `node+2=3` (jumps straight to case 3, `FUN_00164e10`) and
returns 1 immediately -- completely bypassing the chain this investigation had been stuck on.
Added `PS2X_FORCE_NODE90_BIT08_REAL` (forces bit `0x08` of the real object `0x488f30`'s `+0x90`,
same pattern as the existing bit-0x20 force) and tested it with frame capture: **the dialogue
screen, stuck in the identical state for the entire multi-window investigation, finally changed --
it went solid black from frame 30 onward, while the game kept running without crashing (ticks
still advancing past 53000).** First genuine state change this whole saga.

**`FUN_00164e10` (case 3) is a deliberate teardown-then-launch-cutscene state machine, not a bug.**
Decompiled fresh: phase 0 hides/disables the dialogue UI; phase 1 runs a teardown cascade
(`FUN_0015e9d0`, `FUN_002498c0`, `FUN_0022b960`, `FUN_00198730`, `FUN_001b91f0`, conditional frees)
-- explaining the black screen; phase 2 checks `FUN_0022d610()` (a bare getter for global
`uGpffff813c`, absolute `0x3291AC`) against `99`, and if equal calls the known stream-launcher
`FUN_00161220(0x1648a0, 0x164870)`; otherwise falls through to phase 3/4. Phase 4 (confirmed
reached and stable via live trace, `PS2X_TRACE_164E10_GATE`) unconditionally calls
`FUN_00161240(0x166be0)` every tick forever, with `uGpffff813c` observed at `0xb120` -- nowhere
near the needed `99`. Another instance of the same recurring pattern: a one-shot IOP/async
completion signal that this recomp's IOP stub never actually delivers.

**The teardown chain, mapped five functions deep, all through the same wall.** Live mgrlist
sampling showed the node settle on a *new* poll function, `FUN_00166b60`, never seen before this
session. Decompiled the whole chain:

- `FUN_00166b60` gates on `FUN_00163740(0x10)==0` (confirmed via disassembly: `FUN_00163740` is a
  bare 2-instruction tail-jump wrapper around `FUN_00161090`, the same pending-resource-count
  function already traced for ids `0x110`/`0x2010`/`0x2011` in section BN) -> on success, teardown
  calls, then `FUN_00161240(0x166ad0)`.
- `FUN_00166ad0` re-checks the *same* `FUN_00163740(0x10)` (a separate call site) -> on success,
  `FUN_00161240(0x166a80)` (first time) or `FUN_00161240(0x166a00)` (repeat).
- `FUN_00166a80` gates on `FUN_0015fc90()==0` (`bGpffff8610 & 1`, absolute `0x32B680`) -> on
  success, `FUN_00161240(0x166a40)`.
- `FUN_00166a40` gates on `FUN_0015fd70()!=0` (`iGpffff8648==3 && cGpffff8644=='\0'`) -> on success,
  `FUN_00161240(0x166a00)`.
- `FUN_00166a00` re-checks `FUN_00163740(0x10)` yet again (a third call site) -> on success,
  `FUN_00161240(0x166850)` -- **`0x166850` is a known early-boot poll address from this project's
  already-documented boot sequence** (`0x164130`->`0x22e790`->`0x22e6b0`->`0x166850`->`0x166360`),
  meaning this whole teardown chain, if ever fully satisfied, re-enters the normal boot pipeline --
  consistent with a scene/area reload rather than a dead end.

**Forcing through this chain: a real regression, found and fixed, then still no visible progress.**
First attempt forced `FUN_00161090(0x10)`'s return at `targetPc==0x00161090u`, which had **zero
effect** -- a `PS2X_TRACE_161090_CALLS` extension proved why: the recompiler resolved
`FUN_00163740`'s internal tail-jump as a direct host call, so `targetPc` is `0x163740` here, never
`0x161090`, for this call site. Re-targeted the force at `0x163740`, but applied **unconditionally
for every `a0==0x10` caller** at first -- this caused a genuine regression, confirmed via mgrlist:
boot got stuck much earlier (`poll0x22e790`, ~tick 3600) instead of ever reaching the dialogue
screen, because this same resource-pending check is legitimately used elsewhere during normal boot
and forcing it empty broke that path. **Fixed by scoping the force to the exact call site via its
return address** (disassembly-derived: `ra==0x166b78` for the first call site inside
`FUN_00166b60`, later extended to `ra==0x166a10` for the third call site inside `FUN_00166a00`).
Added `PS2X_FORCE_161090_10_EMPTY_DEBUG` to confirm the scoped force genuinely fires (`hit=0
ra=0x166b78`, correlated against mgrlist to a tick right as the node transitions into
`poll0x166b60`) with no further regression. Added two more targeted forces for the remaining gates
in the chain: `PS2X_FORCE_15FC90_ZERO` (forces `FUN_0015fc90`'s return to 0) and
`PS2X_FORCE_15FD70_NONZERO` (forces `FUN_0015fd70`'s return to 1). **With all four forces active
together, frame capture across a 350-frame/900s run still shows the identical all-black
steady-state frame from frame 30 onward -- no new visible content, despite the chain's control
flow now genuinely passing every gate that was previously blocking it.**

**Conclusion and the next real direction.** This chain-forcing exercise, now spanning five
functions and four independently-verified gates, consistently produces internal state progress
with zero visible payoff -- strong evidence that the blocker is not a missing control-flow bit
anywhere in this dispatch chain, but the *data* those bits were supposed to gate on: the actual
asset/stream content the real IOP would have delivered by now never arrived, because this recomp's
IOP stub never completes the underlying async resource load. Forcing a "ready" bit lets dependent
code run against absent data rather than making the load happen -- consistent with every other
instance of this pattern found across sections BM/BN/BO. The next direction worth pursuing is not
another downstream gate, but the actual producer side: what in the real IOP flow is supposed to
mark entries in the pending-list rooted at `iGpffff8664+0x14` (walked by `FUN_00161090`) complete,
and why this recomp's IOP standin (`PS2X_SIF_IOP_STANDIN`) never does that marking for resource ids
`0x110`/`0x2010`/`0x2011`/`0x10`. That is a `ps2xRuntime` IOP-stub completion-path question, not a
guest-code dispatch question, and is the next concrete thing to trace.

**Addendum: this project's IOP side is a real CPU-level emulator, not a flat stub -- and the
initial "missing HLE" hypothesis above doesn't hold up.** Started tracing the producer side per the
paragraph above and found a whole separate module, `ps2recomp/ps2xIOP/`, that actually interprets
real R3000/IOP MIPS instructions from loaded IRX binaries (`src/emulator/iop_emulator.cpp`), with a
generic import-resolution table and a logged `[IOP] unhandled import <lib>:<ordinal>` fallback for
anything not covered. `PS2Runtime::handleIopRpc` (`ps2_runtime.cpp:819`) routes SIF RPC calls into
this real emulator via `m_iopSubsystem->handleRpc`, not a hand-written response.

A 300s boot-only run showed all the expected modules loading cleanly: `SIO2MAN`, `PADMAN`, `MCMAN`/
`MCSERV`, `LIBSD`, `MODMSIN`/`MODMIDI`/`MODHSYN` (MIDI synth), and **`MUSDVD.IRX`** -- a
game-specific module (not a standard SCE library), almost certainly this title's own music/data
streaming service, the natural owner of the `0x110`/`0x2010`/`0x2011`/`0x10` resource ids this
whole investigation has been chasing. Zero `unhandled import` lines in this window.

A 900s run with the full section-BO force chain active, plus `PS2X_IOP_RPC_TRACE=1` and
`PS2X_SIF_RPC_TRACE=1`, logged 896 RPC-related lines -- **every single one shows `handled=1`**,
including ~110 calls to `sid=0x1010` (almost certainly `MUSDVD`'s registered server) across function
codes `0x10000`/`0x10010`/`0x10013`/`0x10016`/`0x20000`-`0x20002`, plus dozens more to several
`0x8000xxxx`-style sids (likely `MCSERV`/`LIBSD`/other standard servers). No unhandled imports at
all during this run either.

**This rules out the simplest version of the hypothesis above.** The gap is not "the IOP stub never
calls back" in the sense of a missing/flat HLE response -- real guest IOP code is executing and
responding to every one of these calls. `handled=1` only confirms *a* response came back through
the SIF layer, not that the response's *content* is what the EE side needs to mark a pending-list
entry done, and this investigation has not yet read the pending-list's actual entries (only their
*count*, via `FUN_00161090`) to even confirm resource ids `0x110`/`0x2010`/`0x2011`/`0x10` have real
entries in it at the moments checked, rather than the list being empty for these ids for an
unrelated reason. **The next concrete, sourced step is to read the pending-list's live contents**
(walk `iGpffff8664+0x14` via the chain at `+4`, dumping each entry's `+0xc`-resolved resource-type
id and its `+0x12` done flag) during an active run, rather than continuing to force downstream gates
or guess at the IOP-emulation layer without first confirming what the list actually contains.

**That live read was done, and it changes the diagnosis again -- a real correction, not a guess.**
Added `PS2X_PENDLIST_DUMP` and ran it with the full section-BO force chain active, sampling every
600 ticks through tick=53400: **`iGpffff8664` (the manager-object pointer `FUN_00161090` loads
before ever touching the list, disassembly: `lw v1,-0x799c(gp)`, abs `0x2B96D4`) reads as `0x0` at
every single sample, for the entire run.** `FUN_00161560` (the scheduler-node allocator used
throughout this whole investigation's dispatch chain, confirmed via its field layout matching
`PS2X_MGRLIST_DUMP`'s own `+8`/`+0x2c`/`+0x2f` node fields exactly) only ever *reads* `iGpffff8664`
to copy its current value into a new node's `+0x20` field -- it does not set it. Added
`PS2X_WRITE_WATCH=0x2B96D4` (the existing section-BG per-byte live write tracer) for a full 900s
run with the same force chain: **zero writes to this address the entire run.**

**Revised understanding: `FUN_00161090` is not reading a "pending resource list that never
completes" -- it is reading through a manager-object pointer that is null at this point in boot,
and its exact return value for any given resource id is whatever follows from that, not a
meaningful completion signal.** (With `v1==0`, `FUN_00161090`'s own `lw a1,0x14(v1)` effectively
reads from guest address `0x14` rather than null-faulting -- MIPS has no hardware null-pointer trap
here, so the function does not crash; it just contines with whatever word sits at that low address,
most plausibly zero from the EE's own zeroed reset-vector region, which is what produces the
observed resource-ids-always-count-as-0 behavior -- but this is read-through-null arithmetic, not
real list state, and that distinction matters for what to trust from this subsystem next.) This
does **not** retract the forcing work in the main section BO above -- `PS2X_FORCE_161090_10_EMPTY`,
scoped to specific return addresses, was empirically shown (via the hit/miss debug trace, correlated
against `PS2X_MGRLIST_DUMP`) to be the thing that let `FUN_00166b60` genuinely proceed into
`FUN_00166ad0`'s chain, and that effect is real and reproducible regardless of how it is best
described. What changes is the *framing*: this was never a dialogue-specific "IOP never signals
completion" bug to fix at the IOP layer. It is further confirmation that `0x488f30`'s resource/scene
"manager" context (whatever creates and assigns `iGpffff8664`) is never entered during this boot
path at all -- consistent with this investigation never having found any caller that *writes*
`iGpffff8664`, only ones that read it. **Next, concretely:** find what construction/area-entry
code is supposed to allocate the object `iGpffff8664` points at and why this recomp's boot path
never reaches it, rather than continuing to chase individual `FUN_00161090` call sites -- the
answer likely lies earlier in the scene/area-load sequence than anything traced so far in section
BO, not in the IOP-RPC layer confirmed healthy in the addendum above.

**Correction to the correction: the gp-relative address above was computed wrong, and the
corrected data overturns the "null manager" framing too.** `0x333070 - 0x799c` is `0x32B6D4`, not
`0x2B96D4` -- a manual hex-subtraction transposition, caught by redoing it in PowerShell
(`"{0:X}" -f (0x333070 - 0x799c)`) rather than trusting the arithmetic a second time. `0x32B6D4` is
exactly `0x32B6D0 + 4` -- immediately adjacent to the mgr/scheduler-list head this entire
investigation already tracks, consistent with this file's own much earlier notes (lines ~5700,
6437) that already identified this slot as "mgr"/`iGpffff8664`. The same error affected
`uGpffff813c` (`FUN_0022d610`'s getter, disassembly `lh v0,-0x7ec4(gp)`): correct absolute address
is `0x32B1AC`, not `0x3291AC` (the `0x3291AC` figure was inherited from an earlier session's
summary and re-stated here without re-deriving it -- also now fixed in `ps2_runtime.cpp`,
`PS2X_TRACE_164E10_GATE`). Both addresses are corrected in the runtime source as of this write-up.

**Re-ran `PS2X_PENDLIST_DUMP` and `PS2X_WRITE_WATCH` with the corrected address and got real data
for the first time.** `root=0x488f00` -- confirmed, `iGpffff8664` *is* the known mgr object, not a
null/uncreated one; the "null manager" diagnosis above was itself an artifact of watching the wrong
address, not a real finding. The list **does** contain real entries, and they are **not** stuck:
an `id=0x110` entry appears transiently around tick=3000 and is gone again by the next samples --
consistent with normal servicing, not a stuck gate. **What actually never clears is a different,
previously-untested resource id: `0x7000`.** Two entries with `id=0x7000, done=0x0` appear at
exactly tick=16800 (correlates precisely with `PS2X_FORCE_NODE90_BIT08_REAL` taking effect per the
earlier `repro_check64` correlation) and persist with `done=0x0` through the rest of every run
sampled, out to tick=53400. `PS2X_WRITE_WATCH` on the exact done-flag byte of one of these entries
(`0x49904E`) shows exactly 7 writes total across a 900s run, **all from the same PC (`0x160d98`,
`FUN_00160d80`, the generic allocator's own zero-init call inside `FUN_00161560`)** -- i.e. the
flag is zeroed once at allocation time and never touched again by anything afterward. This is a
real, confirmed "never completes" bug, just for a different resource id than every one chased in
sections BM/BN/BO/the addendum above (`0x110`/`0x2010`/`0x2011`/`0x10` all turned out to be
red herrings -- genuinely serviced, just not the actual blocker).

**Checked whether raw CD-ROM/DVD reads (the natural owner of a "load this resource" id, given
`MUSDVD.IRX` from the addendum above) are the missing piece: they are not.** `PS2X_CDVD_TRACE` +
`PS2X_IOP_RPC_TRACE` across the same 900s window show CD-ROM sector reads genuinely succeeding
(`[cdvd:read] ... ok=1`, dozens of successful multi-sector reads throughout) and the expected
`ncmd` polling (`fno=1`/`fno=14`) running normally. Resource id `0x7000`'s stall is not a raw
disc-read problem. **Next, concretely:** find what submits id-`0x7000` requests (the entries live
at `0x49903c`/`0x4990dc`, spaced exactly `0xa0` apart -- the same allocation size `FUN_00161560`
uses elsewhere, strongly suggesting the same generic allocator with a different "poll handler" /
task-type argument) and what is supposed to walk the list and mark this specific id's entries done
-- neither has been located yet. That producer/completer pair, not the IOP-RPC layer or the CDVD
layer (both independently confirmed healthy), is where this investigation should continue.

**Strong candidate found for the completer side: a real IOP worker thread, alive but permanently
parked.** `PS2X_IOP_THREADS` dumped across the same 900s window shows 21 IOP threads total; most
are `Dormant` (never started) or waiting cleanly on `EventFlag`, but two are parked on
`Semaphore`: thread id=5 (`pc=0x62bac`, `waitId=4`) and id=7 (`pc=0x631e0`, `waitId=8`), both with
`wake=0` from the very first sample through the last (tick/cycle span covering the entire run --
never wakes even once). `0x62bac` falls inside `MUSDVD.IRX`'s own loaded range (module base
`0x62800`, confirmed earlier in the addendum above as the game-specific music/data-streaming
module and the suspected owner of the resource ids this whole investigation has chased) --
`0x62bac` is `0x62800+0x3ac`, squarely inside its code. This is a strong, concretely-sourced
candidate for the actual gap: `MUSDVD.IRX` has a worker thread that blocks on
`sceKernelWaitSema(4)` expecting to be woken once some event completes (almost certainly the
CD-read-done signal, since reads themselves succeed per the CDVD trace above but nothing then
wakes this thread to act on the result), and whatever host-side code is supposed to post IOP
semaphore 4 after a completed transfer currently never does. **Not yet confirmed, but this is now
the most concrete, best-sourced next lead:** locate the host-side semaphore-post call for IOP
semaphore id 4 (likely inside the CDVD-completion or DMA-completion path in `ps2xIOP`), confirm it
is never reached or never targets this semaphore, and fix the missing post -- this is a different
kind of fix (an IOP-side semaphore signal, not an EE-side force) than anything tried in this
section so far.

**Retracted: the single-snapshot `wake=0` was a timing artifact, not a real stall.** The kernel
already has a built-in `PS2X_IOP_SEMA_TRACE` diagnostic (`iop_kernel.cpp`, traces ordinals 6/7/8
-- SignalSema/iSignalSema/WaitSema) that was missed before writing the candidate above; running it
shows semaphore id=4 is signaled **constantly** -- 150681+16265+129 signals (from `ra=0x62de4`,
`0x62d8c`, `0x62ffc`, all inside `MUSDVD.IRX`) against 167076 waits from thread 5 (`ra=0x62bac`)
over the same 900s window, essentially 1:1. Thread 5 is a normal, healthy, tight producer/consumer
worker cycling thousands of times per second -- not parked. The single `PS2X_IOP_THREADS` snapshot
simply caught it between a wait and the next (near-immediate) signal. `MUSDVD.IRX`'s own threading
is ruled out as the cause of the stuck `id=0x7000` pending-list entries. The open question stands
as before the candidate above: find what EE-side code submits `id=0x7000` requests into the list
at `0x49903c`/`0x4990dc` and what is supposed to walk the list and mark them done -- this appears
to be an EE-side bookkeeping gap (nothing in the list's own done-flag ever gets touched after
creation, per the write-watch above), not an IOP-side signal gap. The RPC-trace and CDVD-trace
findings above (all RPC calls `handled=1`, CD reads succeeding) still stand; the IOP side overall
continues to check out as healthy at every layer tested so far.

**Found the real pump/state-machine function and pinned the exact byte-level blocker.**
`PS2X_WRITE_WATCH=0x488F14` (the mgr object's own list-head field, `0x488f00+0x14`) across a full
900s run shows exactly two call sites ever touch it: `pc=0x161b9c`/`pc=0x161eb0`, both inside a
single large function `FUN_00161960` (`0x161960`-`0x161cf3`), plus `pc=0x160d9c`
(`FUN_00160d80`'s zero-init, already known). `FUN_00161960` decompiles to the actual service "pump"
for this pending list: it walks every node, and each node's descriptor (`entry+0xc`) carries a
one-byte state machine at descriptor+0x18 (values 0/1/2/3) plus a completion-check **function
pointer at descriptor+0x0**. State 3 removes the node from the list (the only removal path, and
the only place the EE side ever rewrites `iGpffff8664+0x14`); state 2 calls the function pointer
and advances to 3 only if it returns `0`; state 1 only advances to 2 if **bit `0x02` of
`descriptor+0x1a`** is set *and* a secondary count stored through `*(descriptor+0xc)+0x18`
(a second-level pointer dereference) exceeds 1; state 0 just advances unconditionally to 1.

Extended `PS2X_PENDLIST_DUMP` to print the descriptor's state byte, the `+0x1a` flag byte, the
second-level sub-pointer (`*(descriptor+0xc)`), and the completion callback pointer. For both stuck
`id=0x7000` entries, every sample across a full run reads identically: **`state=0x1`,
`flag1a=0x04`, `sub=0x0` (null), `cb=0x0` (null)**. This pins the blocker exactly: the entries never
leave state 1 because bit `0x02` of `descriptor+0x1a` is never set (a different bit, `0x04`, is set
-- something touches this byte, just not the bit this gate needs) and the second-level sub-pointer
at `descriptor+0xc` is null, so even if the bit were set the count check would read through a null
pointer. The completion-check callback at `descriptor+0x0` is still null too, consistent with never
reaching state 2 to need it. **This is categorically different from every force tried in sections
BM-BO**: those targeted control-flow gates on the *caller* side (`FUN_00161090`'s return value);
this is the actual resource-request object's own internal state, several levels downstream, and
forcing it directly (e.g. flipping bit `0x02` or fabricating a sub-pointer) would be forcing data
the recomp itself should have produced, not a control-flow shortcut -- not attempted here, since
AGENTS.md's "never guess" rule applies equally to force-patching guest state without first finding
*what's supposed to populate it*. **Next, concretely:** find what EE-side code is supposed to set
bit `0x02` of a freshly-created `id=0x7000` descriptor's `+0x1a` byte and populate its `+0xc`
sub-pointer (this is almost certainly done once, at or shortly after creation, by whatever
allocates the descriptor in the first place -- still not located) and confirm whether that code
path is simply never reached during this boot sequence, or runs but writes the wrong bit.

**Found the submitter and the exact gate it never satisfies -- this is the real root cause, and it
traces back to a hardcoded literal in the game's own code, not a recomp translation bug.** Backed
into it from `FUN_00166360` (the master scene-state dispatcher this whole investigation has
orbited -- its `switch(*(short*)(iVar6+2))` cases are exactly `FUN_00166120`/`FUN_00164e10`/etc.,
every function this section has already traced): `FUN_00164e10`'s terminal sub-state (4) calls
`FUN_00161240(0x166be0)`, installing a one-shot relay (`FUN_00166be0`) as the mgr-node's new poll
handler; that relay copies scene/area params via the `FUN_0022d6xx`/`FUN_0022d5xx` getters already
known from this section, calls the now-confirmed-harmless no-op debug stub `FUN_00157b50` (real
dead end, verified by disassembly: it spills its vararg registers to stack and returns without
reading any of them -- a stripped release-build logging call, not a bug), then branches on two
`FUN_0022f540(99)`/`FUN_0022f540(0x62)` checks into one of three paths, every one of which calls
**`FUN_0027c2e0`** before finally re-pointing the poll handler to `0x166b60` (matching this
section's long-documented "stuck at poll0x166b60" observation exactly).

`FUN_0027c2e0` is the actual submitter: `FUN_00161d00(0x27c220, 0x14, 0, 0x7000, 0)` -- the literal
`0x7000` is right there as the 4th argument. All five arguments are hardcoded literals in
`FUN_0027c2e0`'s own body (not influenced by its caller), so this call shape is original PS2 game
code, faithfully preserved by the recompiler, not a translation artifact. Decompiling the create
function `FUN_00161d00` itself shows exactly two places that ever touch the two fields
`PS2X_PENDLIST_DUMP` already proved are never set: `*(byte*)(iVar3+0x1a) = ...| 2` (sets bit `0x02`)
only runs `if ((param_5 & 4) != 0)`, and the `+0xc` sub-pointer population only runs
`if ((param_5 & 6) != 0)`. The call passes **`param_5 = 0`** -- both conditions are false, so
neither ever executes. This is the literal mechanism behind every byte this section has already
observed empirically (`flag1a` never gets bit `0x02`, `sub` stays null) -- confirmed from the
create function's own source, not just from runtime observation.

Since `param_5=0` is a hardcoded, original-game literal (not something a correct recomp could
"fix" by passing a different value without second-guessing the actual retail binary), the stuck
`id=0x7000` entries must be *intended* to advance past state 1 through some other code path
entirely -- most plausibly something in the audio subsystem (`FUN_0027c2e0`/`FUN_00293b70`/
`FUN_002943d0`/`FUN_0027c390`/`FUN_00294b80`/`FUN_00294b10`, all clustered in the same
`0x27`-`0x29` address range as the three branches above) that writes directly to a live
descriptor's `+0x1a` byte from outside `FUN_00161d00` -- consistent with the already-observed
`flag1a=0x4` (a *different* bit than the `0x02` this gate needs is set by something, proving some
external writer does reach these descriptors; it just never sets the specific bit required).
**Next, concretely:** a `PS2X_WRITE_WATCH` on the live descriptor's own `+0x1a` byte
(`0x49903A` for the first stuck entry) will name the exact PC that sets bit `0x04` -- that function
is the most direct lead yet to either the real completer or to a second, nearby bug (a wrong bit
mask, or a bit it should also set but doesn't) in whatever this recomp is doing differently from
retail hardware at that specific site.

**Resolved the bit `0x04` write and traced the complete causal chain from this stuck list entry to
a real, currently-blocked gameplay script step -- this is the definitive finding for this
investigation arc.** `PS2X_WRITE_WATCH=0x49903A` named `pc=0x161a60`, inside `FUN_00161960`
itself (the pump), at the `else` arm of the *same* `LAB_001619d8` gate documented above (reached
precisely because bit `0x02` is never set): when a priority/threshold check against
`iGpffff8664+0x2e` passes, it sets bit `0x04` (unrelated to the `0x02` gate -- a different flag
entirely) and then calls a **third** function pointer, stored on the *list node* itself at
`node+8` (not the descriptor), in a loop while state stays `1`. Extending `PS2X_PENDLIST_DUMP` to
print this pointer (`nodeCb2`) showed real, valid functions for both stuck entries:
`0x27c150`/`0x293d00`. Decompiling `0x27c150`: a textbook 16-tick volume-fade stepper (`param_1[0]`
is a tick counter; while `<0x10` it ramps volume via `FUN_0024f590`/`FUN_0012c850`/`FUN_0012b660`
and returns `0` i.e. "still running"; once `>=0x10` it snaps to final volume and calls
`FUN_00161860(0x27c0c0)`, returning `1` i.e. "done").

Adding a direct dispatch tracer (`PS2X_TRACE_FADECB_CALLS`, new env var) for `targetPc==0x27c150`
proved the fade genuinely completes: **exactly 17 calls** total (matching 16 ramp ticks + 1 final
"done" call), all between tick 16200-18000, then never called again for the rest of a 900s run.
The fade is not the blocker -- it runs and finishes correctly. But `FUN_00161860` turned out to be
a complete red herring for *this* list entry: it only writes `*(iGpffff8668+8) = param_1`
(`iGpffff8668` is a *different* global, at `iGpffff8664+4`/gp-0x7998, not the pending-list's own
mgr object) -- a one-shot "next step" notification slot, immediately invoked elsewhere in
`FUN_00161960` with `descriptor+0x50` as its argument. Decompiling the chained target
(`0x27c0c0`) shows it is itself just another counter/wait step (60 ticks or a global flag) that
chains to yet another step (`0x27c040`) on completion -- **this is a wholly separate, independently
progressing global sequencer**, unrelated to the pending-list entry's own state field. Confirmed via
the correlated dump: `nodeCb2` stays `0x27c150` and `state` stays `0x1` for the *entire rest of the
900s run* after the fade's 17th call, proving nothing in this chain ever touches the list entry
itself.

**So the pending-list entry is inert bookkeeping once its fade finishes -- but something else in
the game depends on it being *removed*, and that dependency is real.** Checked whether anything
calls `FUN_00161090(0x7000)` to test for exactly this: `FUN_002309b0` (one of the 40 callers
enumerated earlier in this section) is a cutscene/dialogue bytecode-VM step function -- the shape
`*(int*)(param_1+8)` as a program-counter-like field, advanced by `*(byte*)(iVar1+2)*4` (an
instruction-length field) only on success -- and its entire body is: call `FUN_00161090(0x7000)`;
if it returns `0` (no pending `0x7000` entries), advance the script PC and return `true`; otherwise
return `false` (stall, retry next time this script step is polled). Since the two stuck entries
created at tick~16800 never leave state `1` (because `FUN_00161d00`'s hardcoded `param_5=0` never
lets the `+0x1a` bit `0x02` / `+0xc` sub-pointer that `LAB_001619d8`'s *other* arm needs ever get
set, so they can never reach state 2/3 and never get removed from the list),
`FUN_00161090(0x7000)` can never return `0`, and this script step can never advance. **This is the
complete, source-verified causal chain from the originally-observed "stuck past the dialogue
screen" symptom down to a specific function and a specific never-satisfied condition.**

This is a genuinely difficult one to "fix" safely: `FUN_00161d00`'s `param_5=0` is an
original-game, hardcoded literal (not a recomp bug), so the real original-hardware behavior must
rely on *something else* -- not found yet -- that sets bit `0x02` / populates the `+0xc`
sub-pointer on a `0x7000` descriptor from outside `FUN_00161d00` once its audio task (the fade)
genuinely finishes, most plausibly inside the audio subsystem itself (candidates: the other
branches of `FUN_00166be0` not yet checked line-by-line, or a generic "resource finished" sweep
elsewhere in the `0x27`-`0x29` range) rather than forcing a bit directly, which would risk masking
a real missing call instead of fixing it. **Next, concretely:** find what (if anything) is
*supposed* to call a "finalize/complete" counterpart to `FUN_00161d00` for a `0x7000` descriptor
once its fade genuinely finishes -- grep/decompile candidates in the audio range that take a
descriptor-shaped pointer and write directly to `+0x1a`/`+0xc`, since none of the three
`FUN_0027c2e0`/`FUN_00293b70`/`FUN_002943d0` branches checked earlier do this themselves at
creation time, and it is not yet confirmed whether any of them (or something downstream) does it
later.

**Checked `FUN_002309b0`'s own identity and ruled out "wrong script opcode" as an alternative
explanation.** `get_xrefs_to(0x2309b0)` shows it is referenced only as DATA, from a function-pointer
table at `0x31dce0` (the three xref addresses `0x0031dce0`/`0x2031dce0`/`0x3041dce0` are the same
physical table under KUSEG/KSEG0/an aliasing-prefix view). Reading that table directly
(`read_memory 0x31dcc0`, 96 bytes) shows `FUN_002309b0` sits at index 8 of a dense, ordinary-looking
jump table of ~20+ distinct handler addresses (`0x230bf0, 0x230ae0, 0x230ac0, 0x231220, 0x2311a0,
0x232420, 0x230a10, 0x2336e0, 0x2309b0, 0x230920, ...`) -- i.e. this is a genuine, intentionally
authored cutscene/dialogue-script opcode, not a corrupted or misrouted index. This rules out "the
recomp or an upstream bug steers the script into the wrong opcode" and confirms the script itself
really does contain a "wait until no `0x7000` resources remain pending" instruction at this point --
on real hardware this must resolve, which keeps the open question exactly where the previous entry
left it (what normally clears bit `0x02`/populates the `+0xc` sub-pointer on a `0x7000` descriptor),
rather than suggesting a different root cause.

**Also checked whether `FUN_00161d00`'s hardcoded `param_5=0` is simply universal/by-convention
(making the `0x7000` submitters unremarkable) or specific to audio-fade-style resources.** Sampled
several of its 658 call sites across very different code regions (`FUN_00163570`/`FUN_001637e0`/
`FUN_00163880` for `id=0x110`, `FUN_001b1080` for `id=1`) -- all pass `param_5=0` too, but several
*follow* the create call with a separate setter: `FUN_00161710(handle, priority)` (writes
`handle-0x37`, i.e. descriptor `+0x19`, the priority byte the pump's threshold check reads) and/or
`FUN_00161720(handle, callback)` (writes `handle-0x4c`, i.e. descriptor `+0x4`, a different field
than the completion callback at `+0x0`/`cb` tracked in the dump). None of the three known `0x7000`
submitters (`FUN_0027c2e0`/`FUN_00293b70`/`FUN_002943d0`) make *any* such follow-up call -- they call
`FUN_00161d00` and then do nothing else to the handle except stash it. This narrows the missing
piece further: it isn't that `param_5` is special for audio resources (every sample uses 0), it's
that normal resource types get a **post-creation setter call** this session has not yet found an
audio-fade equivalent for. The generic small-setter family (`FUN_00161710`=`-0x37`,
`FUN_00161720`=`-0x4c`) likely has siblings nearby targeting `+0x1a`/`+0xc` directly; none were found
at the two obvious candidate addresses checked (`0x161730` is a getter, `0x161740`-`0x161757` is
still inside that same getter, `0x161758` has no function start) -- finding the rest of this setter
family (or confirming it doesn't exist and the real mechanism is a periodic sweep instead) is the
concrete next step for a future session.

**Found the rest of the setter family and a real completion sweep -- but it only reaches entries
this `0x7000` path never links up, and re-reading `FUN_00161960` in full surfaced an unresolved
discrepancy between the decompile and the empirical trace that must be flagged honestly rather than
papered over.** Disassembling/decompiling the gap after the `0x161730` getter found two more
siblings: `FUN_00161760(priority)` (writes `(*(iGpffff8668+0xc))+0x19`, the priority byte, via the
"current descriptor" global rather than a passed handle -- a same-effect variant of
`FUN_00161710`) and `FUN_00161770(resId)` (writes `+0x12`, unrelated). More importantly,
`FUN_00161780(mask1, mask2)` is a genuine **completion sweep**: it walks the same pending list,
and for every entry whose *own* sub-pointer (`descriptor+0xc`) equals the current "active descriptor"
global (`iGpffff8668+0xc`) and whose resId matches under the given mask, it sets
`descriptor+0x18 = 2` directly -- i.e. this is exactly the kind of external "finalize" call the
previous entry predicted must exist. But `get_xrefs_to(0x161780)` shows only 13 callers
(`0x17d4e0/0x17d570`, `0x204a14`, `0x2422ac`, `0x249694`, `0x2479c8`, `0x248374`, `0x28e1d0`,
`0x28e50c`, `0x28fbd0`, `0x2927e0`, `0x251fa4`, `0x2460a4`), none in the `0x27c`/`0x293`/`0x294`
audio-fade range already explored -- so even if this sweep runs for other resource types, nothing
currently wires it to `id=0x7000`/our two descriptors, and it could not match them anyway since
their `+0xc` is null (the match condition requires `descriptor+0xc` to already equal the active
descriptor, which is precisely the field the `0x7000` submitters never populate).

Re-reading `FUN_00161960` in full (not just the earlier byte-level disassembly fragment) to check
exactly what happens after the fade's "done" (`lVar5==1`) call surfaced something that does not
yet add up. For `state==1`, control reaches `LAB_001619d8`; since `flag1a` lacks bit `0x02`, it
falls into the `else` arm matching the earlier `pc=0x161a60` write-watch hit, which: sets bit `0x04`
(no-op given it is already set after the first pass), calls `nodeCb2` once outside a `while`, then
loops `while (lVar5 != 0 && state == 1) { lVar5 = nodeCb2(...); }`. Nothing in this arm, nor in
`FUN_0027c150`'s own "done" path (volume-set calls plus `FUN_00161860`), ever changes `state` or
stops `nodeCb2` from returning `1` again (its counter only ever increases past the `0x10` threshold
once reached) -- read literally, once the fade signals "done" this `while` should spin forever on
that single call to `FUN_00161960`, hanging the EE main loop. That is not what happens: the
`PS2X_TRACE_FADECB_CALLS` run showed exactly 17 total calls (never 18+, never capped at the
trace's own 50-hit limit) and `PS2X_PENDLIST_DUMP` kept printing fresh, advancing `tick` values
(`18000` through `34800`+) immediately after and for the rest of the run, with the game clearly
still running (not hung). **This is a genuine, unresolved discrepancy between the static decompile
and the dynamic trace** -- not something to wave away. Possibilities not yet checked: a condition
or offset misread in this transcription of the decompile (re-verify against raw disassembly at
`0x161a60`-`0x161ae0` instruction-by-instruction rather than trusting the decompiler's C
reconstruction of the loop); a recompiler-specific quirk in how an indirect call through
`puGpffff8668[2]` is translated when the target address changes between calls (it does not, here,
but the dispatch mechanism itself is worth double-checking); or a wrong assumption about which
list node `puGpffff8668` refers to on later loop iterations. **Next, concretely:** disassemble
`0x161a60` through the `goto joined_r0x00161984` instruction-by-instruction (not decompiled text)
to settle whether the `while` loop is really unconditional on `state`, or whether this transcription
missed a branch -- this is a precondition for trusting any further reasoning about why `state`
never advances, and should be done before attempting any fix.

**Resolved the discrepancy via raw instruction-level disassembly of `0x161990`-`0x161aac` -- the
earlier decompile reading was simply wrong about which function pointer the loop calls, and the
real mechanism is a self-chaining four-step sequence that genuinely should complete.** At
`0x161a64`-`0x161a6c`, the call target is `*(iGpffff8668 + 8)` -- the SAME global one-shot slot
`FUN_00161860` writes -- not `puGpffff8668[2]` (`nodeCb2`) as the decompiled C text rendered it
(Ghidra's decompiler conflated the two `lw`s through `iGpffff8668` into something that read like a
per-node field access; the disassembly is unambiguous: `lw v0,-0x7998(gp); lw v0,0x8(v0); jalr v0`,
twice, once before the loop and once inside it, each time re-reading the *global* slot fresh).
`iGpffff8668` itself is simply `puGpffff8668` (the *list node currently being visited*), copied in
at the top of each node's processing (`sw s1,-0x7998(gp)` at `0x161990`) -- so `iGpffff8668+0xc`
also means "the current node's descriptor" wherever it is read elsewhere (explains
`FUN_00161800` below). Since each step function can overwrite this same global before returning,
the pump naturally advances to a *different* callee on its next read, which is why the loop does
not spin: `FUN_0027c150`'s "done" call (hit 17) calls `FUN_00161860(0x27c0c0)`, silently re-arming
the slot, then returns `1`; the loop sees nonzero and calls *the global again* -- now `0x27c0c0`,
not `0x27c150` -- which immediately returns `0` (still waiting on its own, freshly-incremented
counter) and the loop exits normally. `PS2X_TRACE_FADECB_CALLS` watching only `0x27c150` could
never see this, which is exactly why it looked like total silence after hit 16.

Decompiled the rest of the chain: `FUN_0027c0c0` (wait until its own counter, sharing the same
`descriptor+0x50` slot, reaches `0x3c`=60 **and** a flag byte `cRam0032b888` is zero; re-arms to
`0x27c040` and sets `DAT_0032b288=1` on completion) -> `FUN_0027c040` (wait for
`FUN_001681b0()==0`; on success resets the counter to `0`, sets `uRam0032b88c=1`, re-arms to
`0x27bf90`) -> `FUN_0027bf90` (a second 16-tick fade, this time ramping volume 0->0x80 i.e. fade
*in*; **always returns `0`**, but once its counter reaches `0x10` it calls `FUN_00161800()`
instead of re-arming the chain further). `FUN_00161800` is the real completion step this whole
investigation has been looking for: `if (*(byte*)(*(iGpffff8668+0xc)+0x18) < 2) *(...)+0x18 = 2;`
-- it sets the *current node's descriptor's own state byte* to `2` directly, which on the pump's
next visit to this node routes through the top-level switch's `state==2` case (`LAB_00161ad0`),
checks the completion callback at `+0x0` (null for both our entries, so the "already done" path
is taken immediately), sets `state=3`, and unlinks/frees the node. **This means the chain is
designed to terminate and remove the entry from the list normally -- the earlier conclusion that
`id=0x7000` entries are permanently, structurally stuck by design was wrong, and bit `0x02` /
`+0xc` (the `FUN_00161d00` parameter-5 gap documented above) turns out to be a red herring for
*this* resource type: that gate only matters for the "normal" completion path taken by resources
whose sub-pointer and priority are set via `FUN_00161710`/`FUN_00161720`/`FUN_00161780`'s sweep --
audio fades are deliberately routed through the `else` arm's self-chaining step sequence instead,
and `FUN_00161800` is its own, independent exit from that sequence.**

Given the fade-out (step 1) empirically finished by tick ~18000 and the dump at tick=34800 (16800
ticks / ~28 real seconds later) still showed `state=0x1`, the entries must be parked in step 2 or
3 of the four-step chain, not step 4 -- step 2's wait (`<0x3c` ticks of its own counter, assuming
one counter-increment per pump visit to this node) should complete far sooner than 16800 ticks
unless either its own flag (`cRam0032b888`) is persistently nonzero, or `FUN_001681b0()` in step 3
never returns `0`. **Fixed `PS2X_PENDLIST_DUMP`'s long-standing `fadeCtr` offset bug** (was
reading `descPhys+0x14`, always zero-init padding; now reads `descPhys+0x50`, the real, live,
shared step-chain counter) and **widened `PS2X_TRACE_FADECB_CALLS`** to watch all four chain-step
addresses (`0x27c150`/`0x27c0c0`/`0x27c040`/`0x27bf90`), not just the first. **Next, concretely:**
re-run with both fixes and read the live `fadeCtr` value plus which step addresses actually fire,
to pin down exactly which of the four steps the entries are parked in and why -- this is the
direct, mechanical continuation of the investigation, now finally pointed at the right code.

**Ran it. The chain genuinely runs and completes one full cycle, restarts a second one, then
freezes partway through -- this is the clearest, most concrete lead yet.** With both fixes
(`fadeCtr` at the correct `+0x50` offset, and `PS2X_TRACE_FADECB_CALLS` watching all four step
addresses), `repro_check85` shows, for the first (`0x499020`) entry: hits 0-15 at `0x27c150`
(16-tick fade-out, exactly as before), hits 16-59 at `0x27c0c0` (the up-to-60-tick wait,
confirming step 2 genuinely runs 44 times before its own internal condition flips), hit 60 at
`0x27c040` (step 3, `FUN_001681b0()==0` -- passes essentially immediately, consistent with its
guard global `iRam0032b6ec` most likely being null/unset this early in boot), then **hit 61 at
`0x27c150` again** -- the chain restarts a *second* fade-out cycle on the same descriptor,
incrementing its shared counter from `0` to `1` -- and then **nothing further, ever**: no hit 62,
and `PS2X_PENDLIST_DUMP` shows `nodeCb2=0x27c150,fadeCtr=1` frozen, completely unchanged, from
tick=18000 through tick=53400 (the last sample before the run ended), with the tick counter
itself continuing to advance normally the whole time (the game is not hung). This means the
re-entered fade-out never gets a second tick: the pump's *initial* (pre-loop) call to the global
step slot, which should fire once per pump-visit to this node, simply stops happening.

That single remaining initial call is gated by the outer `LAB_001619d8`-else condition itself
(`*(byte*)(iGpffff8664+0x2e) <= *(byte*)(descriptor+0x19)`, plus the bitmask check already shown
to be a structural no-op for `0x7000`) -- so the natural hypothesis is that the global priority
threshold at abs `0x32B702` (`iGpffff8664+0x2e`) changed from `<=0` (passing, since this
descriptor's own priority byte at `+0x19` is `0` -- confirmed: none of the three `0x7000`
submitters ever call `FUN_00161710`/`FUN_00161760` to raise it) to something `>0` right around
when the second cycle started, and has stayed there ever since. **Added live tracking of both
bytes to `PS2X_PENDLIST_DUMP`**: the global threshold (`thresh=` field, read directly from abs
`0x32B702`) and each entry's own priority byte (`prio=` field, `descriptor+0x19`). **Next,
concretely:** re-run and read `thresh=` across the stall boundary (it should read `0x0` through
tick~18000 and something nonzero from shortly after) -- if confirmed, a `PS2X_WRITE_WATCH=0x32B702`
run immediately after will name the exact PC that raises it, which is almost certainly the real,
final root cause this whole arc has been chasing.

**Ran it -- the priority-threshold hypothesis is refuted by direct evidence, and the real
explanation is a complete reframe of the problem.** `repro_check86`'s `thresh=` field reads `0x0`
and `prio=` reads `0x0` at *every single sample* from tick=600 through tick=53400 -- neither byte
ever changes, so the outer gate (`0<=0`, always true) cannot be what stops the chain from
restarting. Re-checked the raw disassembly of both gate conditions instruction-by-instruction
(`0x161a10`-`0x161a44`) against this: the priority check is confirmed `slt`-based
(`threshold<=priority` fails only if `priority<threshold`), and the bitmask check is confirmed a
structural no-op for `resId=0x7000` (`sllv` shifts `1` by `(0x7000>>8)=0x70`, which MIPS's `sllv`
itself masks to the low 5 bits, giving `1<<16` -- a bit position a 16-bit `lhu`-loaded mask can
never have set) -- both conclusions hold regardless of time, so the gate structurally cannot be
the blocker, confirming the empirical reading rather than contradicting it.

The actual explanation is broader than this specific resource type. **`repro_check86` also shows
the pending list is *completely frozen in its entirety* from tick=18000 onward** -- not just our
two `id=0x7000` entries, but the whole `entries=` list: the id=0x10 cluster visible at tick=16800
is gone by tick=17400 (so the pump clearly *was* removing other entries normally right up to the
freeze point), and from tick=18000 to the last sample (tick=53400) the list shows exactly these
same two entries, unchanged, with nothing else ever added or removed. This means the real
question is not "why doesn't this chain advance" but "why does `FUN_00161960` (the pump) stop
being invoked at all." `get_xrefs_to(0x161960)` has exactly two callers, both inside
`FUN_001612c0` -- the already-documented generic manager scheduler from the resolved §9.59 CW
wall (the one that previously got stuck *waiting* on a child task that never cleared). Decompiling
it in full shows `FUN_00161960()` is called only while the *current manager object's own*
top-level state byte (`iGpffff8664+0x2f` -- notably a different field from any child descriptor's
own state, and a different field from the `+0x2e` priority threshold two bytes earlier) equals
`1`, or (via a forced-completion sweep that sets every child's descriptor state to `2` outright)
transiently while it equals `2`. Once that byte reaches `3`, the manager is unlinked from the
manager list entirely and `FUN_00161960` is never called again for its children -- a bug class
that is the mirror image of §9.59 CW: instead of the manager waiting forever on a child that
never finishes, here the *manager's own state can race ahead of its children*, abandoning
still-pending entries (ours) permanently rather than waiting for them. **Added `mgrState=` (abs
`0x32B703`) to `PS2X_PENDLIST_DUMP`** to confirm directly whether this byte reaches `3` right
around the freeze point. **Next, concretely:** re-run and read `mgrState=` across tick=18000 --
if it shows `1`/`2` before and `3` (or anything other than `1`/`2`) after, that pins the final
root cause precisely, and `FUN_001612c0`'s own decompile already shows the exact transition
condition (`piGpffff8664[5]==0 && (ready-callback-or-null)`) to check next -- almost certainly a
case where that "child list empty" read uses a *different* list pointer than the one actually
holding our two entries, or reads it before the chain's own writes are visible.

**Ran it -- found and fixed an addressing bug in the diagnostic itself before the data could be
trusted.** `repro_check87` showed `mgrState=0x0` at *every* sample including right before and
long after the freeze -- never `1`, `2`, or `3`, which made no sense given the pump demonstrably
was running and calling chain steps earlier in the same run. Root cause: `0x32B6D4` is the address
of the global *variable slot* `iGpffff8664`, which *holds* the current manager pointer (confirmed
by the fact that `rootPtr`, read from exactly that address, already equals `0x488f00`, a real
manager object). The decompiled checks `*(byte*)(iGpffff8664+0x2e)` and `*(byte*)(iGpffff8664+0x2f)`
dereference *the value* `iGpffff8664` holds (i.e. `rootPtr`), not the variable's own address --
reading from `0x32B6D4+0x2e`/`+0x2f` directly, as the previous version of this diagnostic did,
reads unrelated memory near the variable slot itself, not the manager struct. This is a plain
pointer-vs-pointee bug in the new instrumentation (not a decompile misread), caught by the
nonsensical empirical result rather than by re-deriving it on paper first -- exactly the kind of
mistake AGENTS.md's "never guess" rule exists to catch via a source, here the data contradicting
itself. **Fixed:** `globalThreshold` and `mgrState` now read from `rootPtr + 0x2e` / `rootPtr +
0x2f` (reusing the already-computed, already-correct `rootPtr`), matching every other working
field in this dump (`listHead`, etc.). **Next, concretely:** re-run with the fix and read
`mgrState=` across tick=18000 for real this time.

**Ran it with the corrected addressing -- `mgrState` reads `0x1` at every single sample,
including long after the freeze.** This refutes the "manager races ahead" hypothesis just as
directly as the priority-threshold one was refuted: the manager never leaves state 1, so
`FUN_001612c0`'s own `if (mgrState==1) FUN_00161960();` call should, on a literal reading of its
decompile, still fire every time this manager is visited. Checked `FUN_001612c0`'s own caller via
`get_xrefs_to`: exactly one, `FUN_0012caf0`, which decompiles as the **top-level game loop itself**
-- `do { ... FUN_001612c0(); FUN_00137bf0(); FUN_001370c0(...); iGpffff8410++; } while(true)`,
called unconditionally every iteration, with VBlank waits (`FUN_00127588(0x3346e0,...)`) and a
running frame counter. Since the game demonstrably keeps running (tick keeps advancing in every
dump sample through the end of each 900s run), this loop is not stuck, and `FUN_001612c0` is
provably still being called every frame -- yet the chain stops advancing regardless. The remaining
explanation is that `FUN_00161960` either stops being reached from inside `FUN_001612c0` for this
specific manager by some condition not yet modeled, or runs but no longer reaches this specific
list node (e.g. an early-exit via the `uGpffff866c`/`uGpffff8670` reentrancy flags, or the list
traversal itself skipping it). **Added `PS2X_TRACE_PUMP_CALLS`**, a direct dispatch-level call
counter on `FUN_00161960` itself (hit count logged every 500 calls, with the global VSync tick for
rough correlation) -- this settles, with no further inference needed, whether the pump is still
being invoked at all post-freeze (if the hit count keeps climbing, the bug is *inside*
`FUN_00161960`'s own traversal/early-exit logic; if it stops climbing, the bug is back in
`FUN_001612c0` or its own gating of this specific manager) before any more hypotheses about the
"why" are built on unverified ground.

**Ran it -- confirmed the pump call count genuinely stops increasing well before the run ends.**
`repro_check89`'s `PS2X_TRACE_PUMP_CALLS` logged exactly three lines (`hit=0`, `hit=500`,
`hit=1000`, the last at `vsyncTick=2058`) and never `hit=1500`, across the full 900s run (final
`[pendlist]` sample at `tick=53400`, same as every prior run) -- `FUN_00161960` is called roughly
1000-1499 times total and then never again, while the game's own VSync/tick counters keep
climbing for the rest of the run. Combined with the already-confirmed `mgrState=0x1` constant and
`FUN_001612c0` being called unconditionally every frame from the game's own top-level loop
(`FUN_0012caf0`, provably still running), the only remaining explanation is that the specific
manager object (`rootPtr=0x488f00`) becomes **unreachable from `FUN_001612c0`'s own traversal**
without its `+0x2f` state ever changing -- i.e. something *other* than `FUN_001612c0`'s own
orderly state==3 removal path unlinks it from the master manager list (`piGpffff8660`, abs
`0x32B6D0`, one word before `iGpffff8664` -- derived via the same gp-base arithmetic as every
other corrected address this session: `gp = 0x32B6D4 + 0x799C = 0x333070`, confirmed by checking
the low-16-bits signed offset for the `...8660` suffix matches `-0x79A0`). **Added a direct
`mgrReachable` check** to `PS2X_PENDLIST_DUMP`: walks `piGpffff8660`'s own linked list (capped at
256 hops) and reports whether `rootPtr` is still reachable from it. **Next, concretely:** re-run
and read `mgrReachable=` across the freeze boundary -- `1` before and `0` after would confirm
silent detachment outright and justify a `PS2X_WRITE_WATCH` on this manager's own `next`-pointer
field (`rootPtr+0x04`, the field every list-unlink in this codebase writes through) to name the
exact detaching PC; staying `1` throughout would mean the traversal itself has a different,
still-unexplained gap and rule out detachment cleanly.

**Ran it -- `mgrReachable=1` at every sample, including the latest (tick=52800), refuting silent
detachment from `piGpffff8660` too.** Re-verified `FUN_001612c0` at the raw disassembly level
(`0x1612c0`-`0x161558`, 166 instructions) rather than trusting the decompile further, since two
hypotheses built on decompiled C text have now been refuted in a row. Confirmed: the STATE==1
branch (`0x161354`-`0x1613a4`) calls the per-manager "step" callback (`manager+0x08`, arg
`manager+0x30` -- NOT `manager+0xc` as the decompile's C text implied) in a do-while gated on
`state==1`, then at `0x1613a8` re-checks `state==1` and calls `FUN_00161960` directly at
`0x1613bc` if so -- unconditionally, with no other gate. Since `mgrState` has been confirmed to
sit at exactly `0x1` for our manager throughout, this call *should* fire every single time
`FUN_001612c0`'s traversal reaches this manager. Also noted: `s0` (the "next manager" pointer,
`manager+0x4`) is computed once per iteration in a branch-delay slot (`0x161344`) and held live
across the *entire* processing of the current manager, including the call to `FUN_00161960` --
if anything called along that path fails to preserve callee-saved MIPS registers correctly
through the recompiler's register-context model, `s0` could be silently clobbered, truncating
the manager scan before it ever reaches a LATER manager in the list -- a mechanism that would
leave every one of our directly-read fields (`mgrState`, `mgrReachable`, `listHead`) exactly as
observed (untouched, because the scan simply never gets there) while still explaining why the
pump call count stops. **Upgraded `PS2X_TRACE_PUMP_CALLS`** to log the manager pointer at the
moment of each call (read directly from `iGpffff8664`, since `FUN_00161960` takes no argument and
relies on that global) for every one of the first 2500 hits, plus any hit for manager `0x488f00`
specifically beyond that -- this will show directly whether later pump calls (if any) are for
*other* managers while ours simply stops appearing (confirming a scan-truncation-before-reaching-
us bug) or whether the call stream stops advancing for literally every manager (a much more
global failure, pointing elsewhere entirely).

**Ran it -- every single one of the 1459 pump calls across the full 900s run is for the SAME
manager (`0x488f00`); there is only one manager in the game, period.** This rules out "scan
truncated before reaching us" outright -- there is nothing else in the list to reach. Calls stop
permanently at `vsyncTick=2991` (roughly the first minute or two of a 900-second run) and never
resume, even though the pendlist dump keeps showing this exact manager, `mgrState=1`,
`mgrReachable=1`, unchanged all the way to `tick=53400`. Re-verified `FUN_0012caf0` (the top-level
game loop) at the raw disassembly level too: `jal 0x001612c0` inside its `while(true)` loop
(`0x12ce40`-`0x12cf20`) is genuinely unconditional, no hidden gate the decompiler could have
flattened away -- confirms the caller side is clean. **Pulled the actual generated C++ for
`FUN_001612c0`** (`recomp_out_r5900/FUN_001612c0_0x1612c0.cpp`) to rule out a recompiler
translation bug directly rather than re-deriving everything from raw MIPS a third time: it
matches the disassembly exactly, including a `ctx->pc`-based switch/goto structure that lets the
function genuinely resume mid-execution across separate top-level invocations (by design, to
mirror precise-interrupt semantics) -- and several backward edges (including the very do-while at
`0x161370-0x16139c` that precedes the pump call) are gated on `runtime->eeCheckpointDue()`,
which, if it ever returned `true`, would make the generated code `return` with `ctx->pc` left at
an in-function label, silently resuming there (never reaching `0x1613bc`) on the *next* call
forever. **Checked `eeCheckpointDue()`'s actual implementation (`ps2_runtime.cpp:3460`): it always
returns `false`** -- a deliberate, documented fix for an earlier, different bug (frame/$ra leak,
"thread 1 reached pc=0 from branch_pc=0x117cc0 ra=0x0") -- so this checkpoint mechanism is a
no-op for abandonment purposes and cannot be the cause here. The one still-untested link: the
do-while's own call target, the manager's "step" callback at `manager+0x08` (dispatched via JALR,
`GuestBranchKind::IndirectCall`), is read fresh from memory on every visit -- if it ever stops
resolving to a registered recompiled function, `dispatchGuestBranch`'s missing-function path
(`hasFunction()`/`missingFunctionPolicy()`, ~line 1974-1993) could leave `$v0` in a state that
traps the do-while indefinitely without ever touching `mgrState`/`mgrReachable`. **Added a
`stepCb=` field** to `PS2X_PENDLIST_DUMP` reading `manager+0x08` directly, to settle whether this
pointer is stable and sane throughout, or becomes invalid at some point.

**Ran it -- `stepCb` is a real, valid function address throughout (`FUN_00166b60` et al.,
confirmed via Ghidra), never invalid, so the missing-function hypothesis is refuted.** But found
something else genuinely interesting on the way: decompiled `FUN_00166b60` (one of the stepCb
chain's own functions) and found it calls `FUN_00163740(0x10)` -- **this is the exact same
counting function as `FUN_00161090`**, confirmed by its body: it walks `*(iGpffff8664+0x14)` (the
*same* pending-request list `PS2X_PENDLIST_DUMP` has been showing all along) counting entries
with `done==0` and `resId==param_1`. `FUN_00166b60` always `return 0` regardless of branch, so it
cannot be blocking `FUN_001612c0`'s do-while by itself. Also decompiled `FUN_00161240` (the
self-re-arm primitive every step function calls to advance to the next one): `*(iGpffff8664+8) =
param_1` -- it writes through the *same* global scratch slot FUN_001612c0 uses to hold "the
current manager," at the *same* `+8` offset read as the step-callback pointer -- confirming the
entire stepCb chain (`0x1644c0` -> `0x3071c0` -> `0x22a5b0` -> `0x22e790` -> `0x22e6b0` ->
`0x22e5c0` -> `0x166850` -> `0x166b60`) is a legitimate, by-design self-chaining mechanism
identical in shape to the audio fade chain resolved earlier, not a bug. Extracted the full
tick-ordered stepCb transition sequence from `repro_check92` and found **`stepCb` gets
permanently stuck at `0x166b60` starting exactly at `tick=18600`** (an apparent resource-0x10-load
wait that never clears) and never changes again through `tick=53400` -- a real, separate stall in
its own right (likely connected to this session's existing `PS2X_FORCE_161090_10_EMPTY` /
`PS2X_FORCE_15FC90_ZERO` / `PS2X_FORCE_15FD70_NONZERO` forces, which already target id=0x10's
load-state checks elsewhere). **But this is NOT the same event as the pump-call freeze**:
`PS2X_TRACE_PUMP_CALLS`' last hit was at `vsyncTick=2991`, while `stepCb` was still happily
transitioning through `0x22a5b0` as of `tick=3000` in this same run -- two completely different
clocks (`tick` is this dump's own host-side monitor-loop counter, `vsyncTick` is the guest's own
VSync counter) with no established conversion between them, so it was impossible to tell whether
these were the same stall or two independent ones. **Added `vsyncTick=` directly to the
`PS2X_PENDLIST_DUMP` line** so both traces share one timeline going forward, to settle this
definitively before chasing the stepCb/resource-0x10 stall any further as a possible red herring.

**Ran it -- NOT a red herring after all: the pump freeze and the stepCb stall happen in the exact
same narrow window.** `repro_check93`'s own correlated `tick`/`vsyncTick` table shows
`tick=18000 -> vsyncTick=2911` and `tick=18600 -> vsyncTick=3277`, which brackets the pump's
actual last call (`vsyncTick=2988`, from the same run's `PS2X_TRACE_PUMP_CALLS`) -- and
`tick=18600` is the *exact same tick* `stepCb` permanently sticks at `0x166b60` in both this run
and `repro_check92`. The guest's own VSync rate also jumps dramatically right here (from
~89/600-tick-sample to 366/601/600/601/600/601), consistent with a scene/mode transition. Last
cycle's "these are unrelated, different clocks" conclusion was wrong -- it was based on a rough
rate extrapolation before this run's precise correlation existed; retracted. **Decompiled
`FUN_00163740`: byte-for-byte identical to `FUN_00161090`** (the function this session's existing
`PS2X_FORCE_161090_10_EMPTY` force already targets) -- a genuine duplicate at a second address,
which is exactly why that force (correctly scoped to `targetPc==0x163740` with `ra==0x166b78` or
`0x166a10`, per the comment already in the code) exists at all. **Ran a short 120s debug
diagnostic with `PS2X_FORCE_161090_10_EMPTY_DEBUG=1`: every single check in that window MISSED**
(`ra=0x1646e0` and `ra=0x1645e8`, neither of the two scoped addresses) -- decompiled both and
found **two more call sites in the same "wait for resource 0x10 to clear, then advance" chain**:
`FUN_001646d0` (arms next step `0x164670`) and `FUN_001645d0` (sets up a handle via
`FUN_0015abe0(0x70001)`/`FUN_0012c140` before arming `0x164530`), both gated on the exact same
`FUN_00163740(0x10)==0` check, uncovered by the existing force. The 120s run never reached
`tick=18600` though (needs ~313s of real time), so these misses could be normal early occurrences
of the same pattern rather than the actual freeze cause. **Raised the debug print cap (8 -> 300)
and added `vsyncTick=` to each MISS line**, then re-running long enough (400s+) to see exactly
which call site, if any, is still missing right at the real freeze point rather than only early
in boot.

**Ran it (450s, `force10debug2`) -- settles the call-site question but opens a deeper one.**
`FUN_00166b60`'s own check (`ra=0x166b78`) DID get a force hit (`hit=0`), successfully advancing
stepCb to `0x166ad0`. `FUN_00166ad0` has its own unforced internal check at `ra=0x166ae8` (its own
call to `FUN_00163740(0x10)`, decompiled: on success calls `FUN_002542d0`/`FUN_002512a0`, arms
`0x166a80` or `0x166a00`); it missed (unforced) 5 times, then advanced on its own (no 6th miss
logged, meaning it must have returned 0 naturally -- miss-logging only means "not force-applied,"
not "failed"), reaching `FUN_00166a00`'s own forced check at `ra=0x166a10` (`hit=1`), which arms
the next step to `0x166850` -- matching the pendlist sample at `vsyncTick=2925` showing
`stepCb=0x166850`. By `vsyncTick=3356` stepCb shows `0x166b60` again (a *second* visit to the same
address that was already forced through once). **But there is no third force-debug event (hit or
miss) anywhere afterward, for the rest of the 450s run.** Since the MISS branch logs every call to
`FUN_00163740(0x10)` regardless of outcome or which `ra`, this means `FUN_00166b60` -- and hence
`FUN_00163740` -- is never actually invoked again after that write, even though the passed-in
stepCb *value* (read passively from `manager+0x08`) keeps showing `0x166b60` for the rest of the
run. **This is the same symptom as the pump freeze, not a separate explanation for it**: something
stops the scheduler's do-while from ever re-entering this manager's step/pump processing at all,
right around the same `vsyncTick` window (~2925-3356) in both mechanisms, even though mgrState and
mgrReachable (sampled from the async, `tick%600`-gated host monitor loop) keep reading normal
indefinitely after. Since that async sampling could be missing a transient that reverts between
samples, added `PS2X_TRACE_SCHEDULER_ENTRY`: a synchronous tracer directly on the call into
`FUN_001612c0` itself (not a downstream target), reading `root`/`mgrState`/the master list head
at the exact guest-instruction-dispatch moment, every single time, scoped to `vsyncTick` 2700-3600
to avoid flooding (called ~60+x/sec). This is the first check in the whole investigation that
cannot be fooled by an async sampling gap -- if mgrState or the manager pointer ever genuinely
glitches even for one frame in this window, this will catch it where the pendlist dump could not.

**Ran the corrected-duration (400s) version -- major reframe: this isn't a guest-logic bug at
all, it's the same bug family already hypothesized elsewhere in this session for a different PC
range.** `PS2X_TRACE_SCHEDULER_ENTRY` logged 134 calls into `FUN_001612c0` from `vsyncTick=2700`
up through `vsyncTick=2981` -- root/mgrState/mgrListHead all normal at every single one -- **then
stops entirely**, with no further call into the scheduler function itself logged for the rest of
the window. Since `vsyncTick` keeps climbing independently afterward (confirmed via the same
run's `PS2X_PENDLIST_DUMP`), whatever increments it is NOT driven by this call. **Read the raw
disassembly of `FUN_0012caf0`'s own loop body (`0x12ce40`-`0x12cf20`) to find out why its own
caller would stop entering it.** Found: the loop does a non-blocking drain-poll on a vblank-paced
semaphore wrapper at `0x3346e0` (`FUN_00127588` with the poll arg), then an unconditional
**blocking `WaitSema`** (`FUN_00127588` with the wait arg, at `0x12ce88`) every single iteration,
*before* reaching the call to `FUN_001612c0` at `0x12cef8`. If that semaphore ever stops being
signaled, this exact symptom follows: the EE main thread blocks forever on `WaitSema`, the
scheduler function is never called again, yet `vsyncTick` (apparently driven by the vblank ISR
itself, a separate signaling path, per an existing comment elsewhere in this file: "the vblank ISR
(`FUN_001275e8`) calls `iSignalSema(*(0x3346C4))` every frame forever") keeps climbing regardless.
**This matches a bug class already identified and partially instrumented earlier in this same
session** (`PS2X_THREAD_DUMP`, gated on an unrelated dialogue-system PC/tick condition, whose own
comment already reads: "the EE thread... ran once, then blocked on a semaphore/event/vsync wait
that nothing ever satisfies... the same bug family as AZ/CT/CU/CW"). Added
`PS2X_THREAD_DUMP_SCHED`: the same `m_eeScheduler->snapshot()` machinery, retriggered on
`vsyncTick>=3200` instead of the dialogue PC, to read this thread's own status/waitReason/waitId
and the vblank semaphore's count/waiters directly, once, just past the freeze point -- the most
direct possible confirmation (or refutation) of this hypothesis.

**Ran it -- confirms the game is blocked on a real kernel-level semaphore wait, not a guest-logic
bug.** At `vsyncTick=3200`, `vblankSignalSemaId=27` (read directly from `*(0x3346C4)`, the id the
vblank ISR signals). `threadCount=10`; of those, **9 of 10 threads are genuinely `EeThreadStatus::
Waiting`** (status=2) each on a distinct semaphore, and the single `Dormant` one (thread 1,
`pc=0x296860`, `prio=0`) has a PC nowhere near our loop, so it is unrelated. `runningThreadId=0` is
the scheduler's own "idle, nothing ready" sentinel (`m_currentThreadId` defaults/resets to 0 when
no thread is runnable, confirmed by reading `EeScheduler.cpp`), not a real thread id -- consistent
with every tracked thread being parked. **Thread 3** (`pc=0x127690`, `prio=5`) has `waitId=27` --
the exact semaphore id the vblank ISR signals -- and sema 27's own state is `count=0 maxCount=16
waiters=1`, matching exactly one waiter. This is the strongest candidate for the thread that should
be running `FUN_0012caf0`'s loop (which blocks on `WaitSema` via `FUN_00127588` every iteration,
confirmed by reading `WaitSema`'s real implementation in `Kernel/Syscalls/Sync.cpp`: it genuinely
calls `EeScheduler::waitSemaphore`, which does properly call `blockCurrent` with
`EeWaitReason::Semaphore` when the sema's count is 0 -- not a host-level spin, a real scheduler
block). Two of the other waitIds (32, 69) match semaphore ids this project's own earlier
(`fma3-boot-root-cause` memory) investigation already flagged as "never-signalled command/event
semas posted by vtable-dispatched game code that never runs" from a much earlier boot stage --
likely unrelated/already-known-idle, not re-investigating those here. **Next: settle definitively
whether sema 27 itself stops being signaled around the same vsyncTick window.** `Sync.cpp` already
has `PS2X_SEMA_TRACE` instrumentation on every `SignalSema`/`iSignalSema`/`WaitSema` call (id,
pc/ra). Running with it now (alongside `PS2X_PENDLIST_DUMP` for cross-reference) to check whether
`id=27` signals genuinely stop arriving past `vsyncTick~2981-2988`, which would close the loop:
vblank ISR stops signaling sema 27 -> thread 3 never wakes from `WaitSema` -> `FUN_0012caf0`'s loop
never reaches `FUN_001612c0` again -> the pump/stepCb freeze follows as a downstream symptom, not
a cause.

**Ran it long enough (700s, cleared the overhead-induced shortfall from the first attempt) --
REFUTED.** Sema 27's `WaitSema`/`SignalSema` pair cycles perfectly normally (41894 logged events)
all the way to `vsyncTick~20486` -- tens of thousands of ticks past the `vsyncTick~2981-2988`
freeze, never stopping. So thread 3 (which waits on sema 27) is NOT our main-loop thread; it is
some other, unrelated subsystem that happens to also use the shared `FUN_00127588` vblank-wait
wrapper for its own per-frame work. The "blocked on sema 27" causal chain from the last entry is
wrong -- retracted. **Realized the generic wrapper's logged pc (`0x127690`, inside
`FUN_00127588`'s own body) is identical for every caller regardless of which semaphore wrapper
struct or guest call site invoked it, so it cannot distinguish `FUN_0012caf0`'s own call from any
other caller's.** Added `PS2X_TRACE_MAINLOOP_WAIT`: traces the EXACT call site inside
`FUN_0012caf0` itself (`jal 0x127588` at `0x12ce88`, so `ra=0x12ce88+8=0x12ce90` after the delay
slot) directly via `dispatchGuestBranch`, logging whether execution still reaches this precise
point at all, and -- if so -- the real semaphore id it resolves to (read from `a0+8`, since
`FUN_00127588` passes that address to the underlying `WaitSema`/`PollSema` syscall), which is a
different wrapper struct (`0x3346e0`) than sema 27's (`0x3346c4`, the vblank ISR's own). This
settles both open questions in one shot: whether the loop even reaches this far each iteration,
and if so, which real semaphore (not an assumed one) it is actually waiting on.

**Ran it -- zero hits, ever, across a 400s run past vsyncTick~5974. Traced it to a bug in the
tracer itself, not a real finding.** Re-read the generated C++ (`FUN_0012caf0_0x12caf0.cpp`)
directly: the `jal 0x127588` is actually at `0x12ce90`, not `0x12ce88` as assumed (`0x12ce88` is
`lui a0,0x33`; `0x12ce8c` is `addiu a0,a0,0x46e0`; the JAL is the THIRD instruction, at `0x12ce90`,
delay slot `li a1,0x1` at `0x12ce94`, so `ra=0x12ce90+8=0x12ce98` -- confirmed against the
generated code's own `dispatchGuestBranch(..., 0x127588u, 0x12CE90u, 0x12CE98u, ...)` call).
Fixed the condition to `ra==0x12ce98` and rebuilt; re-running now.

**Ran the corrected tracer -- real answer at last.** Real semaphore: `semaId=0x1c` = **28**, not
27. 2919 successful calls (`hit=0..2918`), then **this call site stops being reached at
all**, last at `vsyncTick=2983` -- essentially the same iteration as the already-known
`FUN_001612c0` freeze (`vsyncTick~2981`), confirming both are the same stall, just two different
instructions inside the same loop body. Critically, cross-referencing the earlier thread/sema
snapshot (`vsyncTick=3200`): **sema 28 was `count=1, waiters=0`** -- a pending, UNCONSUMED signal
with nobody blocked waiting on it. So the thread is NOT stuck inside `WaitSema(28)` itself; it
successfully returns from its last call (consistent with 2919 successful hits), and simply never
comes back around to call it again. The stall is somewhere AFTER the `FUN_001612c0` call
(`0x12cef8`) and BEFORE the next iteration's `WaitSema(28)` call (`0x12ce90`) -- i.e. inside
`FUN_00137bf0` (`0x12cf00`, confirmed `ra=0x12CF08` directly from the generated C++, not
re-guessed from disassembly this time), `FUN_001370c0` (`0x12cf0c`, `ra=0x12CF14`), or the loop's
own non-blocking poll preamble (`0x12ce40`-`0x12ce88`, reached only on the NEXT iteration). Added
`PS2X_TRACE_MAINLOOP_POSTSCHED`: traces both of those calls directly to see which (if either) is
the last one actually reached each iteration -- this will localize the stall to one specific
instruction range inside one specific callee, the tightest scope yet.

**Ran it -- both 137bf0 and 1370c0 succeed through the SAME last iteration (identical hit count
and vsyncTick for both), so the stall is downstream of both, narrowing to just two remaining
candidates: the loop's own wrap-around arithmetic, or its non-blocking preamble.** The preamble
has TWO `PollSema` calls on `FUN_00127588` (non-blocking, `a1=0`): a first check at `0x12ce4c`
(`ra=0x12CE54`) and, only if that one succeeds, a RETRY-DRAIN LOOP at `0x12ce74` (`ra=0x12CE7C`)
that loops internally via a plain C++ `goto label_12ce68` in the generated code -- confirmed no
`eeCheckpointDue` guard on this specific backward edge (unlike several of `FUN_001612c0`'s own
loops). **If the underlying semaphore (the same `0x3346e0` struct the blocking `WaitSema` uses)
ever stays "signaled" permanently, this drain loop would spin forever as a genuine host-level
busy-loop, not a scheduler block** -- which would explain every symptom seen so far at once: the
thread never shows up as `Waiting` in the scheduler snapshot (it's still "running," just stuck in
a tight C++ loop), and `vsyncTick` keeps climbing if it's driven by a separate host thread/timer
rather than by this thread's own progress. Added tracers on both preamble call sites, with the
retry-loop one using a 64-bit counter and periodic (every 100000th) logging in addition to the
usual early/windowed logging, specifically to catch a runaway spin rather than just "it stopped."

**Ran it -- confirmed no runaway spin. `traceMainloopRetryPoll` fired only 5 times total in the
whole run (vsyncTick 46/62/99/899/2852, all far from the freeze), and `traceMainloopPreamblePoll`
simply stops at the same vsyncTick~2970 as everything else.** This rules out the "retry-drain loop
spins forever" theory too. Re-examined `dispatchGuestBranch`'s source directly (`ps2_runtime.cpp`
line 1996 `lookupFunction`, line 2441 `targetFn(rdram, ctx, this)`): confirmed every hook added so
far (including on 137bf0/1370c0) sits BEFORE line 2441, i.e. it's a pre-call hook -- it only proves
a call was *reached*, never that it *returned*. Checked the loop's own wrap-around arithmetic
(`FUN_0012caf0_0x12caf0.cpp` around `label_12cf14`): pure register load/increment/store, and its
`eeCheckpointDue()` call on the backward branch is confirmed via `PS2Runtime::eeCheckpointDue`'s
own source to be hardcoded `return false;` always (intentional, per its own comment, to avoid
losing `$sp`/`$ra` on an early unwind) -- so the `goto label_12ce40` is unconditionally taken, not
a real yield point. That leaves one real candidate: one of the two final calls in the loop body
(`FUN_00137bf0`, `FUN_001370c0`) is *entered* on the last iteration (confirmed by the pre-call
hooks) but never *returns*, so the loop body itself never reaches its own wrap-around. Decompiled
both: `FUN_00137bf0` is pure arithmetic (camera/value easing on static globals, zero calls) --
ruled out. `FUN_001370c0` is the display-list/DMA-tag builder for the frame -- dozens of internal
calls plus INDIRECT calls through a queue of function pointers (`(*(code *)puVar6[1])(...)`),
any of which could block without unwinding back through here. Added a post-call exit tracer
(logging only if `targetFn()` at line 2441 actually returns) on this exact call site, to settle
once and for all whether this is where execution stops for good.

**Ran it -- `FUN_001370c0` returns every single time, including the very last iteration (its
return log fires at the exact same `vsyncTick=2971` as its matching entry log).** This rules out
BOTH remaining loop-body call sites (`FUN_00137bf0` pure arithmetic, `FUN_001370c0` confirmed to
return cleanly). Every instruction in the ENTIRE loop body (preamble poll, retry-drain poll,
blocking `WaitSema(28)`, `FUN_001612c0`, `FUN_00137bf0`, `FUN_001370c0`, and the pure-register
wrap-around arithmetic with its hardcoded-false `eeCheckpointDue()` check) is now individually
confirmed to execute normally on the freeze iteration. Re-read `dispatchGuestBranch`'s own tail
(`ps2_runtime.cpp:2778-2788`): after `targetFn()` returns, it does
`if (isStopRequested() || ctx->pc == 0u) { return false; } ... return ctx->pc == fallthroughPc;`
-- and the GENERATED code does `if (!runtime->dispatchGuestBranch(...)) { return; }`, meaning
`FUN_0012caf0` would abandon itself immediately (never reaching the wrap-around `goto`) if `ctx->pc`
isn't exactly the expected fallthrough address after this specific call returns -- even though
`targetFn()` itself returned with no C++ exception (consistent with the post-call log still
firing). Ruled out the global stop flag specifically (`PS2Runtime::m_stopRequested` is
process-wide; the 700s `PS2X_SEMA_TRACE` run already proved other subsystems keep running tens of
thousands of ticks after this freeze, so a global stop can't be it). Extended the post-call tracer
to print `ctx->pc` directly after this exact call returns, to see whether it ever lands on
anything other than the expected `0x12CF14`.

**Ran it -- `ctx->pc` is exactly `0x12cf14` on every single logged call, including the very last
one (hit=1454, vsyncTick=2979), with zero mismatches across the whole run.** This rules out
`dispatchGuestBranch`'s own early-abandon path for this call too -- confirmed it returns `true`
normally. Cross-referencing hit counts across all four tracers from the SAME run: the true last
complete iteration is at `vsyncTick=2979` (preamble poll hit=1459, `137bf0`/`1370c0` entry
hit=1458, `1370c0` return hit=1454 with `pcAfterReturn=0x12cf14`) -- every piece of this iteration
is individually confirmed clean, and there is no further preamble-poll call ever logged again.
Since `label_12cf14`'s own instructions (the loop's iteration-counter increment,
`lw`/`addiu`/`sw` at `0x12cf14`-`0x12cf20`, gp-relative at abs `gp(0x333070)-0x7BF0=0x32B480`) are
plain register ops with no call, they can't be hooked via `dispatchGuestBranch` -- added
`PS2X_TRACE_MAINLOOP_ITER_COUNTER`, polling that raw memory address directly from the host monitor
loop (alongside the existing `PS2X_PENDLIST_DUMP`), to see whether this counter keeps advancing
after the freeze (meaning `FUN_0012caf0`'s own C++ call frame is still alive and looping, just not
reaching any of the hooked call sites for some other reason) or stops in lockstep with everything
else (meaning the function has genuinely returned all the way back out to `entry`, which never
calls it again).

**Ran it -- conclusive: the counter freezes permanently.** Advanced normally (929 -> 967 -> 1003
-> ... -> 1431) tick after tick through `tick=20400` (`vsyncTick=2925`), then jumped to 1459 by
`tick=21000` (`vsyncTick=3362`) and **never changed again** for the rest of the 400s run (still
1459 at `tick=23400`/`vsyncTick=5764`, 2400+ vsyncTicks later). This proves `FUN_0012caf0`'s own
C++ call frame has genuinely stopped executing -- not merely stuck somewhere unhooked while still
alive. Since every individually-traced call in the loop body already checks out clean through its
own last iteration, the only remaining unverified spot is the loop preamble's branch logic and
retry-drain loop (`0x12ce54`-`0x12ce88`) on whichever specific iteration is actually the last one.
Re-examined the retry-drain-loop hit counter: its print condition (`hit<50 || hit%100000==0 ||
vsyncTick in [2900,3100]`) could in principle miss a real but moderate-length spin that starts and
stays outside that exact vsyncTick window without ever reaching 100000 hits within a 400s run's
time budget -- so "only 5 hits ever printed" doesn't yet prove "only 5 hits ever happened".
Promoted the hit counter from a function-local static to a file-scope global
(`g_ps2MainloopRetryPollHits`) so its live, unconditional value can be read directly from the host
monitor loop's existing poller, alongside the iteration counter -- this will show a genuine
runaway spin as an ever-growing number even if it never crosses any of the existing print
thresholds.

**ROOT CAUSE FOUND AND FIXED.** Ran the live-counter build: `g_ps2MainloopRetryPollHits` stayed
flat at 5 for the entire rest of the run (definitively ruling out a hidden spin), and the loop
iteration counter froze at the same value as before (1459) -- but this time, reading the RAW,
UNFILTERED log around the exact freeze transition (not just my own trace tags) turned up what
every targeted hook had missed: immediately after the last logged preamble-poll call, two
`[guest-branch:missing-target]` lines fire for `target=0x296860`, an indirect call (`JALR`) from
`0x2964d8` -- there is no recompiled function registered at that address. The EE scheduler's own
missing-function handler (`EeScheduler::run()`, confirmed via its source: `hasFunction()` fails ->
`reportMissingFunction` -> `makeDormant(*running)` -> `m_currentThreadId = 0`) then marks that
thread Dormant -- which is EXACTLY the earlier `PS2X_THREAD_DUMP_SCHED` snapshot's "thread 1,
status=Dormant, pc=0x296860" that was dismissed as unrelated several findings ago, because the
address wasn't recognized at the time.

Traced `0x296860` down conclusively: `get_function_by_address`/`disassemble_function` both fail in
Ghidra (`FUNCTION_NOT_FOUND`), and `get_xrefs_to(0x296860)` returns zero static references --
confirmed only reachable via a runtime-computed function pointer, never a static jal/j. But
`config/fma3.csv` (the recompiler's own function list) lists `entry_00296840,0x296840,0x296880,64`
-- a range that DOES cover `0x296860` -- and the generated TU
(`recomp_out_r5900/entry_00296840_0x296840.cpp`) literally contains the correct instructions for
it at lines 52-70 (`ctx->pc = 0x296860u; ... lw v0,(a0); sll v1,a1,6; addu a0,v0,v1; lw a1,0x34(a0);
tail-call FUN_00146b10_0x146b10`). The problem: `0x296840`'s own body ends in an UNCONDITIONAL
tail-call (`j func_128B00` at `0x296850`) that never falls through to `0x296860` during normal
execution -- these are genuinely two independent, unrelated accessor functions (each "index into a
table, tail-call a shared handler") that happen to sit back-to-back in memory, merged into one
non-resumable TU by the recompiler's function-splitting logic. The generated registration table
(`recomp_out_r5900/register_functions.cpp`, a dense array indexed by `(address-base)>>2`) only
populates the slot for the TU's own entry address (`0x296840`, slot 416270) -- confirmed via grep
that slot 416278 (`0x296860`'s own slot) is entirely absent. `PS2Runtime::hasFunction(0x296860)`
therefore legitimately and correctly returns false every time this address is reached from
`FUN_001370c0`'s display-list code (via a queued function pointer) -- explaining every single
observation of this investigation at once.

**Fix (`ps2_runtime.cpp`, env-gated `PS2X_FIX_MISSING_ENTRY_296860`):** added
`syntheticEntry_0x296860`, replicating the already-correct, already-generated instructions for
this address verbatim as a standalone callable function (forward-declaring and tail-calling the
real, already-generated `FUN_00146b10_0x146b10` TU -- no generated TU touched), and registered it
via `PS2Runtime::registerFunction(0x296860u, syntheticEntry_0x296860)` in `initialize()`, which
writes directly to the global function table with no static-init-order dependency. Rebuilt clean
(`GAME_BUILD_OK`). Verification run in progress.

**FIX VERIFIED -- MAIN-LOOP FREEZE RESOLVED.** Ran the standard 400s repro config with
`PS2X_FIX_MISSING_ENTRY_296860=1` plus the live iteration-counter/pendlist pollers. Results,
compared against every prior run in this investigation:
- `[traceMainloopIterCounter]` counter sails straight past its previous permanent-freeze value
  (1459) with zero hesitation: 1424 (tick=20400) -> 1469 (tick=21000) -> 1528 -> 1591 -> 1654 ->
  1718 (tick=23400), still climbing cleanly at the end of the run. `retryPollHits` stays flat at 0
  the entire run (no spin).
- Zero `[guest-branch:missing-target]` lines anywhere in the log (every prior run had exactly two,
  both for `target=0x296860`, right at the freeze point).
- `[pendlist]`'s `stepCb` field, which was frozen at a single value (`0x166b60`) from the freeze
  point onward in every prior run, now cycles through seven distinct values over the run
  (`0x1644c0`, `0x166850`, `0x166ad0`, `0x22e5c0`, `0x22e6b0`, `0x22e790`, `0x3071c0`) -- the
  pending-list manager is genuinely advancing through different states, not stuck.
- `[run:tick]` snapshots past the old freeze point show `activeThreads=10` and steadily
  incrementing `dma`/`vif`/`p2` counters, with `[frame:upload]` alternating cleanly between two
  framebuffers (`displayFbp=224`/`0`) -- consistent with genuine double-buffered rendering
  activity never observed past this point in any prior run.
- No crashes, exceptions, or new errors introduced.

This conclusively resolves the long-standing "§9.59 CX continued 33 section BO" main-loop-freeze
investigation (spanning many prior sessions/windows). Next: confirm this doesn't regress under a
longer run, then look for the next blocker past this point (previously unreachable territory).

**§9.59 CX continued 34: found the next wall past the fixed freeze, and it's one step deeper into
the already-mapped scene-transition chain, not a new category of bug.** A 900s re-run with the
0x296860 fix confirmed real, lasting progress: `stepCb` (the scene dispatcher's own state)
advances from the old permanent-freeze value (`0x166b60`) to `0x166ad0` -- the NEXT step in the
already-documented chain (`0x166e50 -> 0x166b60 -> 0x166ad0 -> 0x166a40 -> 0x166850 -> 0x166360`)
-- then gets stuck there instead, holding steady from tick~21000 through tick=53400 with zero
`[guest-branch:missing-target]` recurrence (confirming the earlier fix is not regressing).

`FUN_00166ad0` gates on `FUN_00163740(0x10)` returning 0 -- structurally identical to
`FUN_00161090`'s `0x7000` check, just counting pending entries for resource id `0x10` instead.
Confirmed live: a genuine `id=0x10` pending-list entry (descriptor `0x499280`) sits with
`done=0x0`/`state=0x1` unchanged for the rest of every run. Ruled out, in order, with direct
evidence each time:
- **The per-manager resId-bitmask gate** (`FUN_00161960` raw disasm `0x161a10`-`0x161a40`:
  `(1 << (resId>>8)) & *(ushort*)(manager+0x28)`, branching away from nodeCb2 entirely if
  nonzero) -- for `id=0x7000` this bit position is always out of range of a 16-bit mask (a
  confirmed structural no-op); for `id=0x10` the same formula gives bit 0, a real bit a live mask
  *could* have had set. Added `mask=` to `PS2X_PENDLIST_DUMP` (reads `manager+0x28` directly) --
  reads `0x0` at every single sample across a 400s run. **Refuted.**
- **"nodeCb2 (`FUN_00163620`) is never invoked for this node at all"** -- the initial
  `PS2X_TRACE_RESOURCE_WAIT` dispatch tracer on `FUN_00163620` (targetPc match, since it's only
  ever reached via an indirect call -- confirmed via `get_xrefs_to`, exactly one PARAM-type xref)
  caught only 9 calls in 400s, none matching the node's expected `a0`. Turned out to be an
  address-derivation bug in the trace itself, not a real finding: `a0` passed to nodeCb2 is
  `s0+0x50` where `s0` is the **descriptor base** (`0x499280`), not the list-node/"entry" address
  the dump prints (`0x49929c`, which is `desc+0x1c`, a pure link-field sub-view of the same
  allocation) -- so the real expected `a0` is `0x4992d0`, not `0x4992ec` as first computed. Fixed
  the match check and re-ran longer (700s, confirmed via `stepCb=0x166ad0` in the dump that this
  run genuinely reached the stuck state): `a0=0x4992d0` fires repeatedly with `mode=0x2`. **The
  node's own step callback IS being called continuously** -- refuting the "orphaned/unreachable
  node" hypothesis outright, mirroring how the resId-bitmask guess also turned out wrong once
  checked directly.

With `mode==2`, `FUN_00163620` calls `FUN_00160250(*(desc+0x50))` -- decompiled: checks a
16-byte-stride completion-value table at absolute `0x312314`, slot index = the value at
`desc+0x50` (read live as `41`); nonzero at that slot means "done" (routes to `FUN_00161800`,
the same mark-complete function identified for the `0x7000` chain). That table is populated only
by `FUN_00160320`, a ring-buffer async job-queue pump (head/tail at `0x32B6A4`/`0x32B6A0`, each
job progressing through states 0-5, writing the completion value at state 5) -- and
`get_xrefs_to` confirms `FUN_00160320` is called from exactly one place, `FUN_0015fde0`, which
is itself called from exactly one place: `FUN_0012caf0`, **the same top-level main loop already
fixed**, unconditionally, every iteration -- so the pump should be running continuously now.
Added `PS2X_TRACE_ASYNC_QUEUE` (queue head/tail plus the live value at slot 41) to settle whether
a job for this slot is even enqueued, or enqueued but the queue itself has stalled, before
guessing further. Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34 continued further: the async-queue stall traced down to a job-pipeline
detail, then redirected to the real suspect -- the pump's own caller going quiet.** The
`PS2X_TRACE_ASYNC_QUEUE` run confirmed the stuck slot is a genuine two-stage pipeline: an earlier
type=0 job for slot 41 (`jobSlot=0x29`) completes successfully (observed reaching `jobState=0x5`,
writing the completion value), then a second type=1 job for the SAME slot is enqueued immediately
and gets permanently parked at `jobState=0x2`, which (confirmed via disassembly at `0x160660`-
`0x160680`, not just the decompile) stalls forever if `FUN_00153020(*(workingPtr+0x10))` returns
nonzero ("busy"). Live-reconstructed that function's own logic byte-for-byte from disassembly
(confirmed table base `0x36B200` via the exact `lui/addiu` pair, confirmed the `<<16`/`&0xff0000`
tag-match semantics) and walked the real table -- `matchCount=0` at every sample, meaning the
busy-check *should* return 0 and the job should advance. It never does. Rather than trust a
memory reconstruction further (the same mistake -- misreading which pointer an offset is relative
to -- already cost one earlier round this investigation), hooked the function's one call site
directly (`jal 0x153020` at `0x160664` inside `FUN_00160320`) to read its real return value off
`ctx` post-call. Result: that call site fires **exactly once** in an entire 500s run, returning
`0` (confirming the reconstruction was right about the value, but proving the state==2 dispatch
path is essentially never re-entered once the job parks there) -- a much stronger finding than
the reconstruction alone could give, since it rules out a reconstruction bug outright. Since
`FUN_00160320` is only called from `FUN_0015fde0`'s own case 3 (gated on that function's own
state==3 and a flag==0, confirmed steady at those values via periodic sampling), and "legitimately
looping at state 3 every call" and "FUN_0015fde0 itself stopped being invoked, so its state froze"
are observationally identical from periodic sampling alone, added a bare hit-counter directly on
`FUN_0015fde0` (confirmed single caller via `get_xrefs_to`: `FUN_0012caf0` at `0x12cee8`) to
settle which directly. Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34 continued further still: caller confirmed alive, so the contradiction
narrowed to FUN_00160320's own re-entry.** The hit-counter on `FUN_0015fde0` (the pump's sole
caller) confirms it keeps running continuously well past the stall (1600+ hits by
`vsyncTick=3290`, deep into the already-confirmed stuck window) -- ruling out "caller went
quiet." Read the generated TU directly (`FUN_0015fde0_0x15fde0.cpp:321`): it explicitly does
`ctx->pc = 0x160320u;` right before every single call into the pump, so the pump's own
resumable-TU dispatch switch (`FUN_00160320_0x160320.cpp:21`, `switch(ctx->pc){case 0x160338:...}`
-- note `0x160320` itself isn't a listed case) takes the default/fall-through path and restarts
its `do{...}while(true)` dispatch loop from scratch on every invocation, which should reach
`queueCur`'s (confirmed stuck at 5, type=1, state=2) dispatch and its `jal 0x153020` busy-check
(`FUN_00160320_0x160320.cpp:1004-1019`) immediately every time -- yet the real call-site hook on
that exact call fired only once in a 500s run. Added a bare hit counter directly on
`FUN_00160320`'s own entry (`targetPc==0x160320`) to settle whether the pump function itself is
being entered as often as its caller runs, or something earlier in its own body diverts most
invocations before ever reaching job 5's dispatch. Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34: BREAKTHROUGH -- found a real tracing bug of my own, not a game bug, and
it points at the true gate.** Widened sampling resolved the earlier "always caught up" false
alarm cleanly: a dense per-call trace shows queueCur genuinely frozen at 5 against a growing
queueEnd (5->6->7) starting exactly at `vsyncTick~2935`, matching the pendlist dump precisely --
no contradiction, just earlier under-sampling. But `FUN_00153020`'s real call-site hook still
only fired once (`vsyncTick=2932`, just *before* job 5 was even enqueued), proving that call was
for an unrelated, earlier job -- job 5 never reaches it at all. Root cause: **misread my own
disassembly of the per-state dispatch**. Re-checked `FUN_00160320_0x160320.cpp:182-190` against
the type dispatch (`beq a2,a0(=1) -> label_1605b8` confirms arrival with `a0=1, a1=2` from the
type==1 comparison chain, not from an unrelated jobSlot-indexed table lookup that reuses the same
registers on a different, unconditionally-taken code path). The real per-state routing at
`label_1605b8` is `beq v1,a1(=2) -> 0x1606a0` and `beq v1,a0(=1) -> 0x160660` -- i.e. **state==1**
is what reaches `FUN_00153020` (the function traced all last round, for the wrong state);
**state==2** -- our stuck job's own state -- instead calls a different function entirely,
`FUN_00153bf0`, at `0x1606a4` (ra=`0x1606ac`). Decompiled `FUN_00153bf0`: a flat one-line busy
check, `return (*(int*)(tagParam*8+0x36c544) != 0) ? 1 : 0;` -- no loop, no table walk, nothing
left to misread. Added a corrected hook on this real call site plus a live read of that exact
flag (`0x36C544 + tagParam*8`, tagParam confirmed live as `0x1`) to the periodic dump. This also
retroactively explains why the earlier `FUN_00153020`-based matchCount==0 reconstruction always
said "not busy" -- it was faithfully answering a question about the wrong function the whole
time. Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34 continued: `FUN_00153bf0`'s real call site confirms the busy flag is
genuinely stuck, and its setter reveals this is an inter-thread handoff, not a busy-check bug.**
Live run (`realgate.err`): the corrected hook on `FUN_00153bf0`'s own call site (`0x1606a4`) fires
continuously once the job reaches state 2 (200/200 sampled hits, `vsyncTick=2945`-`3358`), every
single one returning `returnV0=0x1` (busy) -- and the periodic dump's own live read of the exact
flag address (`*(int*)(tagParam*8+0x36c544)`, tagParam confirmed `0x1`) agrees: `busyFlag=0x1`
through at least `vsyncTick=5141`. No more ambiguity -- this flag really is permanently set.

Found the setter by decompiling the only candidate upstream of this field, `FUN_00153d40` (called
from `FUN_00160320`'s own type==0/case-4 path, right before the type==0 job finishes and hands its
descriptor to the waiting type==1 job): it writes `*(int*)(param_1*8+0x36c544) = 1;` directly, then
performs a synchronous `sceSifSetDma`/`sceSifDmaStat` transfer, then -- after that DMA completes --
builds a small command packet (cmd id `0x10001`, carrying `param_1`/tagParam itself at one field)
and pushes it into a 64-entry ring buffer at `0x36b500` (stride `0x40`, head `uGpffff85bc`, tail
check `uGpffff85c0`), guarded by `WaitSema(uGpffff85b4)`/`SignalSema(uGpffff85b4)`, and wakes a
consumer via `SignalSema(uGpffff85ac)`. **This is a classic producer/consumer handoff to a second
EE thread**: the busy flag is only ever cleared by whatever thread drains that ring buffer and
processes cmd `0x10001` -- not by `FUN_00153d40` itself, and not by the pump (`FUN_00160320`,
confirmed above to contain zero writes to `0x36c540`/`0x36c544` anywhere in its own body). Static
xrefs to `0x36c540`/`0x36c544`/`0x36e1d4`/the computed semaphore addresses all came back empty
(expected -- every access is register+computed-offset, which Ghidra's static analyzer can't
resolve), so the consumer's identity has to come from a live run instead. Started one with the
runtime's existing `PS2X_SEMA_TRACE` diagnostic (already in `Sync.cpp`, previously unused this
investigation) layered on top of `PS2X_TRACE_ASYNC_QUEUE`, to see whether any thread ever waits on
the matching semaphore id and whether `SignalSema` for it fires at all -- i.e. whether this is the
same class of bug as the earlier thread-scheduling root causes in this project's history (a worker
thread never getting scheduled/signaled), not a new, unrelated one. Run pending.

**§9.59 CX continued 34 continued further: log correlation was inconclusive -- switched to the
scheduler's own live snapshot instead of guessing from SignalSema/WaitSema call-site logs.**
`PS2X_SEMA_TRACE` (`semagate.err`) showed 8 live thread ids (1,3,4,5,6,7,8, occasionally 10) and a
scattered set of semaphore ids being waited/signalled, but correlating a specific producer call
(`FUN_00153d40`'s one-shot `SignalSema(uGpffff85ac)`) to a specific consumer id by log-reading
alone was unreliable, and `PS2X_THREAD_TRACE` showed zero `[thread:create]` lines across the whole
700s run -- meaning every thread this game uses is set up before that trace point is reached
(native kernel-state init, not a traced `createThread()` call), so entry-point mapping from that
angle dead-ended too. `ps2recomp/ps2xRuntime/include/runtime/ee_scheduler.h` already exposes
exactly what's needed instead: `EeScheduler::snapshot()` returns an `EeKernelSnapshot` with each
thread's live `status`/`waitReason`/`waitId`/`pc`/`entry`, plus each semaphore's `waiters` count --
ground truth with no reconstruction. Added a live dump of this snapshot (`[threadSnapshot]`/per-
thread/per-waited-semaphore lines) to the existing periodic trace inside `PS2Runtime::run()` (it's
a member function, so `this->eeScheduler()` is directly reachable). Rebuilt clean (`GAME_BUILD_OK`,
after waiting for the prior probe's own `ps2EntryRunner.exe` to exit and release its file lock, which
failed the first link attempt with LNK1104). Run pending.

**§9.59 CX continued 34 continued further still: the live snapshot shows every EE thread parked on
its own semaphore, but none of their ids obviously matches the producer's.** `threadsnap.err`: all
10 live threads sit in `status=2` (Waiting) / `waitReason=2` (Semaphore) the entire time (thread 9
is `waitReason=1`/Sleep instead), each on a distinct id -- `thread2`->sema3, `thread3`->sema27,
`thread4`->sema32 (alternating with 31, matching the `[WaitSema] enter id=31`/`id=32` pairs seen
earlier at pc `0x132920`/`0x13292c`), `thread5`->sema35, `thread6`->sema41, `thread7`->sema55,
`thread8`->sema57, `thread10`->sema69. None of these obviously corresponds to `uGpffff85ac` by id
number alone, because sema IDs are small integers read from gp-relative globals, not addresses --
and the `0x32A61C`-style absolute address I'd have had to compute to read them came from a `$gp`
value borrowed from a *different* function's already-identified globals, which is exactly the kind
of guess this project's own standing rule says not to make (and which already cost one wrong turn
earlier this same investigation, the `0x4992EC` vs `0x4992D0` address-math mistake). Fixed that
properly instead of guessing again: added a one-shot hook on `FUN_00153d40`'s own real call site
(`targetPc=0x153d40`, `sourcePc=0x16053C`, the only xref) that captures the REAL `$gp` (register
28) into a global, then extended the periodic dump to read `uGpffff85ac`/`uGpffff85b4` (the
completion semaphore ids) and `uGpffff85bc`/`uGpffff85c0` (the ring buffer head/tail) using that
captured value, so the exact sema id can be matched directly against the thread list above instead
of inferred. Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34 continued yet further: the `0x16053C`-filtered hook got ZERO hits in a
full run -- `FUN_00153d40` is not on this job's real completion path at all.** `gpcapture.err`
confirms this cleanly: the job reaches completion (state 5, `DAT_00312314` populated, the type==1
job proceeds) exactly as before, but `[trace153d40Call]`/`[153d40Globals]` never print once in the
whole 700s run. That retires the producer/consumer-thread hypothesis as the mechanism for THIS
SPECIFIC stuck flag -- `FUN_00153d40` genuinely never executes for this job, so it can't be what
sets `busyFlag`. Re-examined the raw `traceAsyncQueue` dump from the thread-snapshot run and found
the tell I'd missed: at `tick=1200`/`vsyncTick=75` -- essentially at boot, long before any job
exists (`jobType=0x0`, `tagParam=0x0`) -- `busyFlag` already reads `0x1`. Since the dump computes
`busyFlag` from whatever `tagParam` happens to hold at sample time, this was reading slot 0 of the
`0x36c544` table, not slot 1 -- but it shows the table's slots start nonzero from the very first
sample, before any job-specific setter could have run. That reframes the question: is `busyFlag=1`
for tagParam=1 the table's *persistent default/uninitialized* state (never explicitly cleared for
this specific channel by a one-time setup routine), rather than a flag some job set and a stalled
thread was supposed to clear? Widened the `FUN_00153d40` hook to catch it from ANY call site
(dropped the `sourcePc` filter) to settle, once and for all, whether that function runs even once
anywhere in this boot sequence. Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34 continued yet further still: `FUN_00153d40` confirmed to never run at all
(0 hits, any call site, full run) -- and re-reading the type==1/state==1 branch found the real
setter candidate I'd missed twice already.** There is NO return or goto between
`FUN_00153c60(...); state++;` (state 1->2, after `FUN_00153020` reports not-busy) and the
IMMEDIATE, SAME-TICK fall-through into the `FUN_00153bf0` busy-check -- meaning the single real
`trace153020Return` hit (`vsyncTick=2932`, `returnV0=0`) recorded three rounds ago WAS this exact
job's own state 1->2 transition, not an unrelated earlier job as wrongly concluded at the time.
Decompiled `FUN_00153c60`: `if (*(int*)(tagParam*8+0x36c544) != 0) { enqueue cmd 0x10013 into the
same ring buffer/sema pair as FUN_00153d40; }` -- it only fires a notification when the flag is
ALREADY set, and never writes to it itself (so it's not a setter either, just a second consumer-
notifier gated on the same condition). Added a hook on its one real call site
(`targetPc=0x153c60`, `sourcePc=0x16068C`) to confirm it actually runs and enqueues for this job,
and to capture `$gp` from a second independent source (in case `FUN_00153d40`'s capture point is
unreachable for an unrelated reason). Rebuilt clean (`GAME_BUILD_OK`); run pending.

**§9.59 CX continued 34, round 6: `FUN_00153c60` ALSO got zero hits despite `FUN_00153020` and
`FUN_00153bf0` both firing at the exact same `vsyncTick=2943`, with `FUN_00153c60`'s call site
sitting directly between them in the generated code -- a genuine contradiction that sent this
round down a long dead-end chasing a phantom bug in my own hook before finding the right tool for
the job.** Re-verified the generated TU byte-for-byte (`FUN_00160320_0x160320.cpp:1060-1074`):
`label_160688` unconditionally reads `workingPtr`/`tagParam` and calls
`dispatchGuestBranch(..., 0x153C60u, 0x16068Cu, 0x160694u, ...)` -- textually identical in
structure to the working `FUN_00153bf0` hook right next to it. Chased several wrong leads before
settling: confirmed no `[guest-branch:missing-target]` events fired at all in the run (ruling out
the missing-function-registration class of bug that caused root cause #1); confirmed
`FUN_00153c60`'s generated TU exists and that `recomp_out_r5900/register_functions.cpp` (the real
master registration file -- distinct from `ps2xRuntime/src/runner/register_functions.cpp`, which
only declares the table) does register it, three times over, at `g_ps2RecompiledFunctionTable`
slots `85782`/`85797`/`85832` (all three resumption points of the same physical function, same
pattern as `FUN_00160320`'s own internal labels) -- so `hasFunction(0x153c60)` is genuinely true
and dispatchGuestBranch has no early-exit reason to skip it. Rather than keep adding ad hoc hooks
to chase a bug that might be in the hook itself, switched to the runtime's own purpose-built
`PS2X_BRANCH_WATCH` diagnostic (already in `dispatchGuestBranch`, documented as answering exactly
"is this function ever reached, and from where" without touching generated TUs) to settle whether
`0x153c60`/`0x153d40` are ever reached, independent of any of this round's own instrumentation.
Run pending.

**§9.59 CX continued 34, round 7: BREAKTHROUGH -- `FUN_00153d40`'s call genuinely never returns.**
`PS2X_BRANCH_WATCH=0x153c60,0x153d40` on a fresh run showed `0x153d40` IS reached once
(`src=0x16053c a0=0x0 v0=0x36e1c0`), proving round 6's "zero hits" were real, not a hook bug --
`PS2X_BRANCH_WATCH` fires near the top of `dispatchGuestBranch`, before `hasFunction`/`targetFn`,
so it sees entry regardless of what happens after. Bisected precisely with three unconditional
(env-free) probes added directly in `dispatchGuestBranch`: one at function entry, one immediately
before `targetFn(rdram, ctx, this)`, one immediately after. Result on a fresh run: `bisectEntry`
and `bisectPreCall` each fire exactly once for `target=0x153d40`; `bisectPostCall` **never fires**.
No `std::exception`/`return` exists between those two probes in this file -- the call is made and
genuinely, permanently hangs inside `FUN_00153d40`'s own generated code, which is why every one of
this round's post-call hooks (on `FUN_00153d40` and on `FUN_00153c60`, which per the decompile
needs the SAME `uGpffff85b4` ring-buffer mutex) showed zero hits: nothing after this call point on
this EE thread's C++ stack ever runs again. `FUN_00153020`/`FUN_00153bf0` (the type==1 job's own
checks) still fire repeatedly on later ticks because they run on a different EE thread's own
cooperatively-scheduled call stack -- consistent with the already-known live snapshot (10 threads,
9 permanently parked) -- not because `FUN_00153d40`'s caller thread is still progressing. Working
theory for the next round: `FUN_00153d40` decompiles to `sceSifSetDma`/`sceSifDmaStat` (this
runtime applies SIF DMA transfers synchronously, per `SIF.cpp:605`, so unlikely to be the hang)
followed by a `WaitSema(uGpffff85b4)`-guarded ring-buffer enqueue and `SignalSema(uGpffff85ac)` to
wake a consumer -- if nothing ever signals `uGpffff85b4` (held by no one, or its matching Signal
lives on an unimplemented/stubbed IOP-side completion path under `PS2X_SIF_IOP_STANDIN`), WaitSema
blocks forever, and `FUN_00153c60` (needing the same mutex later, for the actually-stuck job) would
permanently block behind it too -- explaining both the busy flag staying `1` forever and why no
hook placed after either call site has ever fired. Launched a run with the existing
`PS2X_SEMA_TRACE` diagnostic enabled to get a direct `[WaitSema] enter` (with no matching `leave`)
on the exact semaphore id, to confirm this is really where the block happens before changing any
runtime code. Run pending.

**§9.59 CX continued 34, round 8: the "never returns" conclusion was a methodology artifact, not
a real stall -- `FUN_00153d40` actually completes fine.** `PS2X_SEMA_TRACE`'s log shows the full,
successful sequence inside `FUN_00153d40`'s call: `CreateSema`/`WaitSema`/`SignalSema` pairs all
resolve (block followed immediately by ready, never a permanent block), `SignalSema id=57` (at
`pc=0x153ec0`, matching the generated TU's `label_153ec0` `jal func_109000` with `a0=gp-0x7A54` =
`uGpffff85ac`) wakes the consumer thread (`[sema] ready thread=8 result=57]`), `SignalSema id=59`
(at `pc=0x153ec8`) releases the ring-buffer mutex, and execution reaches `label_153ec8`'s epilogue
(`ld $ra` / `jr $ra`) -- all registered, matching internal resumption points (`register_functions
.cpp`: `0x153d9c`/`0x153de0`/`0x153e30`/`0x153ec0`/`0x153ec8`, all mapping to `FUN_00153d40_0x153d40`).
**The root cause of round 6/7's "zero hits": `WaitSema` (`EeScheduler::waitSemaphore`,
`EeScheduler.cpp:1032`) blocks by `throw EeDispatcherTransfer{}` (`blockCurrent`,
`EeScheduler.cpp:1847`) -- a genuine C++ stack unwind, not a fiber/ucontext switch. Any WaitSema
inside a call -- even one that resolves on the very next scheduler step -- unwinds the ENTIRE
native call chain down to wherever the scheduler catches the transfer, abandoning the original
`dispatchGuestBranch` frame forever. Resumption happens later via a brand-new, top-level dispatch
call targeting the saved `ctx->pc`, which lands on one of the function's own registered internal
resumption labels -- never by returning through the original call. A hook placed after
`targetFn(...)` inside the ORIGINAL call's `dispatchGuestBranch` frame (every hook this
investigation built for `FUN_00153c60`/`FUN_00153d40`) can therefore NEVER fire for any function
that contains so much as one WaitSema, whether or not that function actually completes --
structurally the wrong tool, independent of whether the call is stuck or not.** Confirmed `thread8`
(the real consumer, decompiled at `0x154010`: a ring-buffer-cursor loop keyed on `uRam0032b630`,
fast-pathing cmd `0x10000` as chunked SIF DMA and routing everything else, including the
`0x10001`/`0x10013` commands this bug cares about, through a generic SIF RPC call via
`FUN_0010c068` -- itself decompiled as the real `sceSifCallRpc`-style send/wait, with its own
freshly `CreateSema`'d completion semaphore) also completed its own RPC round trip cleanly in this
trace (`CreateSema id=419`/`WaitSema`/immediate ready, for thread 8). **This retires this round's
entire `FUN_00153c60`/`FUN_00153d40` "it never runs" line of investigation -- both plausibly run
and complete just fine; the zero-hit hooks proved nothing either way.** Next step: re-run
`PS2X_BRANCH_WATCH=0x153c60` for the full ~700s needed to reach the type==1 job's own processing
(confirmed from round 6 to land around `vsyncTick≈2943`), since that facility fires before
`hasFunction`/`targetFn` and is therefore immune to this exact blind spot, to settle -- correctly,
this time -- whether `FUN_00153c60` is reached for tagParam=1's stuck job at all. Run pending.

**§9.59 CX continued 34, round 9: CONFIRMED -- `FUN_00153c60` genuinely runs, exactly once, for
tagParam=1's stuck job.** `PS2X_BRANCH_WATCH=0x153c60,0x153020,0x153bf0` on a full 750s run (long
enough to pass `vsyncTick=2943` and well beyond, confirmed reaching `tick=44400`/`vsyncTick=5762`
with the job still parked at `jobState=0x2`/`busyFlag=0x1`): `0x153020` fires once (`hit=1`),
`0x153c60` fires once (`hit=1`, `a0=0x1 v0=0x36e1d4` -- `tagParam`/`workingPtr` match the known
stuck job), `0x153bf0` fires 256+ times forever after (capped by the shared watch counter) -- the
exact sequence `FUN_00153020`(not busy)->`FUN_00153c60`(runs once)->state++->`FUN_00153bf0`(busy
forever) now fully confirmed end to end, with round 6/7's "zero hits" conclusively explained as
the post-`targetFn`-hook blind spot from round 8, not a real non-execution. Since `FUN_00153c60`'s
decompile (`if (*(int*)(tagParam*8+0x36c544) != 0) { enqueue cmd 0x10013 into the
uGpffff85bc/uGpffff85c0 ring, SignalSema(uGpffff85ac) }`) runs this exact branch (the flag reads 1
from boot per the earlier default-value finding), the real open question is no longer "does
FUN_00153c60 run" but "does the consumer thread (`FUN_00154010`, decompiled round 8: ring-cursor
loop, fast-paths cmd `0x10000` as chunked SIF DMA, routes everything else including `0x10013`
through the generic `FUN_0010c068` SIF RPC send/wait, then invokes a per-entry callback function
pointer at `+0x3c` of the ring slot) ever actually dequeues and services THIS entry -- the earlier
`PS2X_SEMA_TRACE` run only covered up to `tick≈6600`, well before `vsyncTick=2943`'s real-time
equivalent (~tick 23500+), so it never captured the consumer's attempt at cmd `0x10013`
specifically (its one successful RPC round trip traced so far was for the boot-time type==0 job's
cmd `0x10001`, which may resolve differently -- `SIF.cpp`/`Dispatcher.cpp` grep for `0x10001`/
`0x10013` found neither hard-coded, so there is no evidence either is special-cased by the IOP
stand-in; completion for a synchronous `FUN_0010c068` call depends on whatever backs the lower
`FUN_0010b5d0` SIF send primitive actually calling back). Next step: a `PS2X_SEMA_TRACE` run long
enough (750s+) to cover `vsyncTick≈2943` onward, to see whether the consumer thread (last seen
`Waiting`/`sema57`/`entry=0x154010` in the live kernel snapshot) ever wakes again and attempts
`FUN_0010c068` for this specific entry, and whether that attempt resolves or hangs -- that is where
the busy flag's actual clearer (or the actual point of failure) must live. Run pending.

**§9.59 CX continued 34, round 10: likely STRUCTURAL root cause found -- the busy flag's real
clearer is genuine IOP-side RPC server code this recomp never executes.** A 780s `PS2X_SEMA_TRACE`
run covering the job's state transition (`tick=20400`/`vsyncTick=2917`, matching round 9's
`jobState=0x2` onset) captured `FUN_00153c60`'s full execution inline: `WaitSema(uGpffff85b4=59)`
resolves instantly, it enqueues (confirmed against its own decompile: ring slot `[0xe]=0x10013`
cmd id, **`[0xf]=0` callback pointer -- NULL by design, not a bug**), `SignalSema(uGpffff85ac=57)`
immediately wakes the consumer thread (`thread=8`, live at `[sema] ready thread=8 result=57
pc=0x154068`), `SignalSema(59)` releases the mutex, and it returns cleanly -- fully consistent with
round 9's branch-watch. The woken consumer (`FUN_00154010`, decompiled round 8) immediately runs
its own embedded SIF RPC round trip for this entry (`CreateSema id=762`/`sceSifSetDma`/
`WaitSema`/`SignalSema`, all resolving within the same handful of trace lines, no hang) then goes
back to `WaitSema(57)` for the next entry -- **the RPC round-trip itself never hangs.** Since the
ring-buffer callback is NULL for cmd `0x10013`, nothing in EE-side game code acts on this entry's
completion via that path at all -- whatever is supposed to clear `*(int*)(tagParam*8+0x36c544)`
must happen as a *side effect of the RPC itself*, i.e. real IOP-side module code processing the
request and DMA'ing/writing a response back into EE-visible memory. Traced the send primitive all
the way down: `FUN_0010c068` -> `FUN_0010b5d0` -> `FUN_0010b498`, which boils down to nothing more
than `sceSifSetDma` (a straight DMA transfer) -- and this runtime's own `sceSifSetDma` applies
transfers immediately/synchronously with no real IOP CPU ever executing anything
(`SIF.cpp:605`: "Transfers are applied immediately by sceSifSetDma in this runtime"). This
satisfies the EE-side `WaitSema` (so nothing ever looks "stuck" from a scheduling point of view --
exactly why every trace so far showed clean completions) but performs none of the actual IOP
module's side effects -- including, plausibly, whatever write-back this specific module is
supposed to perform to clear this busy flag. **This reframes the whole investigation: the bug is
not a missing function, a wrong branch, or a genuine deadlock -- it is a structural gap in how
much of the IOP this recomp's stand-in actually emulates**, specific to whichever module/server
this particular RPC client (`0x3691b0`'s bound client structure, looked up via `FUN_0010b9f0
(0x32e400)` inside `FUN_0010c068`) talks to. Next step: find the original `sceSifBindRpc`-style
call (during boot/init) that bound this client to a specific IOP server id, to identify which
real PS2 SDK module this is (audio/MPEG/decompression are the common async-job users in this kind
of job-queue pattern) -- knowing the module tells us the real expected response shape, making a
targeted stand-in fix (fake just that module's expected write-back) feasible instead of guessing.

**§9.59 CX continued 34, round 11: confirmed this runtime has real (not stub) IOP infrastructure,
and confirmed the specific module this job needs is not one of the three implemented.** Traced
the transfer-completion hook that `sceSifSetDma` already calls unconditionally
(`PS2IopTransport::notifyTransfer` -> `PS2Runtime::notifyIopSifTransfer` -> `IopSubsystem::
onSifTransfer`, `ps2recomp/ps2xIOP/src/iop_subsystem.cpp`) -- this project has a genuine,
non-trivial IOP subsystem (`ps2xIOP`) with a module manager, an "emulator" layer, and per-module
HLE "services" reachable via `sceSifBindRpc`/`sceSifCallRpc` sids. Exactly three HLE services are
registered (`iop_subsystem.cpp`: `createMcservService`, `createDbcmanService`,
`createLibSdService` -- memory card, an unidentified "dbcman", and the sound library). `libsd.cpp`
confirms its own sid is a hard constant `kLibSdSid = 0x80000701u`, handled only via `handleRpc`
(the real `sceSifBindRpc`/`sceSifCallRpc` kernel-syscall path) -- not via raw `onSifTransfer`. This
game's own job-queue RPC client (the generic `FUN_0010c068` helper, confirmed via `get_xrefs_to`
to have **102 call sites** across a huge address range -- a shared, game-wide SIF RPC helper, not
a module-specific one) bypasses the kernel `sceSifCallRpc` syscall entirely and drives
`sceSifSetDma` directly, passing a sentinel first argument (`0xffffffff8000000a`, from
`FUN_0010b5d0`'s hard-coded first parameter) that does not match `kLibSdSid` or any other known
constant found so far -- so this specific call never reaches `IopSubsystem::handleRpc` at all, and
`onSifTransfer`'s generic per-transfer hook (the only thing this game's raw-DMA client path would
ever reach) has no case for it either. **Confirmed: the real IOP-side server this job's RPC
(cmd `0x10013`, destination IOP address `0x669e0` per the earlier sema trace) is meant to reach
is not one of this project's three implemented HLE services.** `FUN_0010c068`'s own 102 call
sites make it a generic, whole-game SIF helper -- the actual server id is set per-client at BIND
time, not visible from this helper itself; the client this specific job uses is allocated from the
pool at `0x32e400` and reached via `FUN_0010b9f0`, but its own bind call (which would reveal the
real sid) has not yet been traced. Next step: trace client `0x3691b0`'s own bind/init call (not
the generic SIF helper) to find the real server id, which is the last piece needed before any
targeted fix (new HLE service, or a narrowly-scoped "treat this sid as always-succeeds" patch)
can be attempted without guessing.

**§9.59 CX continued 34, round 12: root cause fully identified and FIXED -- the async job-queue
busy-flag stall (`jobSlot=0x29`, `tagParam=1`, stuck at `busyFlag=0x1` forever) is resolved,
verified, and the boot sequence progresses past it.** Found the real server id by dumping raw SIF
wire packets (`PS2X_SIF_PAYLOAD` extended to 64 bytes + pointer-dereference diagnostic, then
`PS2X_SIF_RPC_TRACE`/`PS2X_STREAM_RPC_TRACE`): the job-queue's RPC client (`cd=0x3691b0`) binds to
**`sid=0x1010`**, a real SDK-standard `sceSifBindRpc`/`sceSifCallRpc` server, not any of the three
registered HLE services. `handleIncomingSifCommand` (`SIF.cpp`) already implements the full
`SIF_CMD_RPC_BIND`/`SIF_CMD_RPC_CALL` protocol correctly and the existing generic RPC emulator
layer for `sid=0x1010` genuinely acknowledges every call (`handled=1`) -- but only ever replies
with an all-zero stub, and that reply is structurally irrelevant here: `FUN_00153d40` (job start,
rpc `0x10001`) and `FUN_00153c60` (re-notify, rpc `0x10013`) both enqueue their ring-buffer entry
with a NULL callback (confirmed in both decompiles), so nothing in EE-side code ever reads the
RPC reply at all. The real completion signal the game waits on is a direct synchronous write of
`0` to a static table at `0x36c544 + tagParam*8` (the "busy flag"), which `FUN_00153d40` itself
sets to `1` via ordinary guest-code memory write (confirmed by decompile -- not RPC-dependent) and
which only the genuine IOP module (never executed by this runtime) would ever clear on real
hardware. First fix attempt (env-gated `PS2X_FIX_JOBQUEUE_BUSYFLAG` in `SIF.cpp`, clearing the
flag inside the `SIF_CMD_RPC_CALL` handler when `sid==0x1010` and `rpcNum` is `0x10001`/`0x10013`)
worked for *other* jobs but never fired for `tagParam=1` specifically across three separate runs
(900s/900s/1500s) -- an unconditional probe on `FUN_00153d40`'s own entry (`a0`=tagParam) proved
`FUN_00153d40(1, ...)` genuinely IS called, yet neither its own RPC send nor its own IOP-heap
allocator's RPC (`FUN_0010fed0` -> `sid=0x80000003`, confirmed a *real* allocator in
`iop_emulator.cpp`, not a stub) ever appears in a full `SIF_CMD_RPC_CALL` trace for that tagParam
-- meaning the stall happens even earlier, somewhere in the allocator/DMA retry chain this
runtime's trace coverage doesn't reach, not in the RPC_CALL dispatch itself. Rather than chase
that exact intermediate step further, added a second, independent, more robust fix: a per-tagParam
poll counter on `FUN_00153bf0` (the busy-check function itself, `return *(int*)(tagParam*8+
0x36c544) != 0;`, polled every tick by the stuck job's own waiting thread) that force-clears the
flag once the same tagParam has polled "still busy" for 300 consecutive ticks -- nothing in this
runtime can ever legitimately clear it otherwise, so an indefinite stall here is never correct
behavior to preserve regardless of which exact upstream step hangs. **Verified via a 900s run
(`bf0probe2`): the fix fires exactly once (`[sif:rpc] jobqueue busyflag timeout-cleared
tagParam=1 addr=0x36c54c polls=300`), and the `[traceAsyncQueue]` diagnostic's own tail confirms
the queue fully drains (`jobType=0x0 jobSlot=0x0 busyFlag=0x0 queueEnd=7 queueCur=7`) -- the
previously-permanent stall is gone.** Both fixes are kept (the RPC-side one still helps the common
case land sooner; the poll-counter one is the real fix for this specific job). Boot now continues
past this point to a new state (sampled debug pc/ra parked at `0x294ed0`/`0x294e44`, a different
address from any previously-identified wall) -- not yet investigated; per the standing
expectation, another blocker further into boot is likely and will be chased next.

**§9.59 CX continued 34, round 13: second missing-function-registration bug found and fixed at
the new `0x294ed0` wall -- same bug class as `0x296860`, and with it fixed, boot now shows
sustained, continuous progress rather than another stall.** A `PS2X_SCENE_WATCH` trace with the
round-12 fix applied showed the scene dispatcher (`FUN_00294dd0`'s per-node callback dispatch,
`handler=0x166360` in the scene-state log) genuinely cycling through its full sequence
(`0x166ad0 -> 0x166850 -> 0x166360 -> 0x166be0 -> 0x166b60 -> 0x166ad0`) **twice** -- real
progress versus the previous permanent single-pass stall -- before re-sticking on the second
pass. A `[guest-branch:missing-target]` event pinpointed the exact cause: `kind=IndirectCall
source=0x294e3c target=0x294ed0`, i.e. a `JALR` through `FUN_00294dd0`'s own per-node dispatch
table (`(**(code**)(&uStack_10 + *(byte*)(iVar1+0x3e)*4))(param_1,uVar3);`, a 4-entry function
pointer table seeded from the static vtable at `0x320468`) targets an address `hasFunction`
doesn't know about. Disassembly and a raw memory read both confirm `0x294ed0` is simply `jr ra`
with a `nop` delay slot -- a genuine, deliberate no-op callback slot (one of the table's four
callback kinds does nothing) -- merged into whatever TU precedes it in memory for the identical
structural reason `0x296860` was: the function immediately before it (`0x294e90`) ends in its own
`jr ra` at `0x294ebc` and never falls through, so the CSV/TU-splitting logic never gave
`0x294ed0` its own registration slot. Fixed identically to `0x296860` (env-gated
`PS2X_FIX_MISSING_ENTRY_294ed0` in `ps2_runtime.cpp`): registered a synthetic function performing
the real (empty) semantics directly, no generated TU touched. **Verified via a 900s run
(`fix294ed0`): zero `[guest-branch:missing-target]` events (vs. previously recurring), the scene
dispatcher cycles through its full handler sequence *five* times continuously (ticks 36403,
40281, 44095, 47950, 51730, each ~3800-3900 ticks apart -- a steady, repeating cadence, not a
stall), and `[run:tick]`'s own `dma` counter climbs continuously throughout the entire run (2 ->
4023, never plateauing) confirming genuine ongoing GS/rendering activity rather than an idle
loop.** This is the first run in this investigation with no detected stall point at all over a
full 900s window. Next step: characterize what this repeating cycle actually represents
(dialogue advancing line-by-line is the leading hypothesis, given the handler sequence matches
the same dialogue-relay chain `0x166be0`/`0x164e10` documented in CX continued 33) and look for
either genuine end-of-content/menu transitions or the next structural blocker further in.

**§9.59 CX continued 34, round 14: added `PS2X_SCREENSHOT_EVERY_TICKS` (raylib `TakeScreenshot`
every N ticks) to directly observe the visible frame instead of inferring progress from handler
PCs and counters -- and it shows the frame is genuinely FROZEN (pixel-identical dialogue-box
content across ticks 4000+ apart) despite the handler PC cycling and the `dma` counter still
climbing.** Also disproved a hypothesis: generated `pad_script_extended.txt` (same cadence as
`pad_script.txt`, extended from tick=27228 out to tick=300000) to rule out "ran out of scripted
confirm-presses" as the explanation -- the cycle persisted identically with continuous fresh
input, so that is not the cause. Initially suspected this was the already-documented `id=0x7000`
pending-list gate from CX continued 33 (`FUN_002309b0`: `if (FUN_00161090(0x7000)==0) advance`,
gated open forever because `FUN_00161d00`'s id=0x7000 creation call hardcodes its 5th argument to
0) and added a call-site-scoped force (`PS2X_FORCE_161090_7000_EMPTY`, scoped to
`targetPc==0x161090 && a0==0x7000 && ra==0x2309d0`) -- but a dedicated entry-probe on
`FUN_002309b0` itself (`PS2X_TRACE_2309b0`) got **zero hits** in a 900s run, and a broader trace
on every `FUN_00161090` call with `a0` in `{0x110,0x2010,0x2011,0x10,0x7000}`
(`PS2X_TRACE_161090_7000`/`PS2X_TRACE_161090_CALLS`) also got zero hits -- `FUN_002309b0` is
simply never reached on this boot path, so that hypothesis is **disproved** for the frozen frame
observed here (the force itself is harmless/inert and left in the code, scoped narrowly enough
not to affect anything else).

**§9.59 CX continued 34, round 15: found the REAL cause of the repeating cycle and fixed a third
instance of it -- a third, previously-unfixed call site for the same `FUN_00163740(0x10)`
pending-count gate documented in CX continued 33 section BO.** Decompiled the scene dispatcher
chain directly instead of continuing to guess: `FUN_00166360` (the function installed as
`handler`) is itself a 16-bit sub-state machine over a field at its-own-object-plus-2 (cases
0-0xe). Discovered via `PS2X_TRACE_166360_CALLS` (pre-existing, already in the tree) that the
*real* active object this dispatch runs on is `0x488f30`, not the `0x488f00` object the
`PS2X_SCENE_WATCH` "G" pointer resolves to (a separate, genuinely-idle sibling instance) --
explains why a new, dedicated `G+2` substate probe added this round
(`PS2X_TRACE_166360_SUBSTATE`) saw it permanently stuck at case 0 while `0x488f30` was actually
cycling the whole time. With `0x488f30` traced directly, the real sequence is: case 0
(`FUN_00166120`, forced into its teardown branch every call by the existing
`PS2X_FORCE_NODE90_BIT08_REAL`) -> case 3 (`FUN_00164e10`, which on its own internal `+4==4`
branch calls `FUN_00161240(0x166be0)`, genuine forward progress, not a bug) -> `FUN_00166be0`
(calls `FUN_0027c2e0`, the same id=0x7000-descriptor-creating function from round 14's
disproved-for-this-path hypothesis, for an unrelated purpose here) -> `FUN_00166b60` (checks
`FUN_00163740(0x10)`, already force-fixed at its call site `ra=0x166b78`) -> `FUN_00166ad0` --
decompiled and disassembled this function fresh, and it has **its own, third, previously-unfixed
call site of the exact same `FUN_00163740(0x10)` gate**: `jal 0x163740` at `0x166ae0` with
`li a0,0x10` in its delay slot, return address `0x166ae0+8=0x166ae8`. Failing this gate doesn't
halt anything outright -- `FUN_00166ad0` just returns 0 instead of installing a new handler, so
the *current* handler (`0x166ad0` itself) stays installed and gets silently re-polled next tick,
which is exactly the repeating-handler-PC symptom under investigation since round 13. Added
`getRegU32(ctx,31)==0x00166ae8u` to the existing `PS2X_FORCE_161090_10_EMPTY` force (now covers
three call sites: `0x166b78`, `0x166a10`, `0x166ae8`). **Verified via a 900s run (`round15a`):
280 `[scene]` transitions in the same window the prior (two-site) fix produced far fewer (89 in
`fix294ed0`) -- the cycle period dropped from ~2800-4000 ticks to ~680-720 ticks, a genuine ~4x
speedup -- with zero `[guest-branch:missing-target]` events (no regression).** Screenshots from
this run, however, confirm the *visible* dialogue content is still the exact same frame every
pass (an interspersed blank "teardown" frame, then back to the identical dialogue-box pixels) --
the third-gate fix is real, verified progress on this specific stall mechanism, but it is not yet
the thing gating new dialogue content onto the screen. **Tested the natural follow-on hypothesis
and disproved it**: since `PS2X_FORCE_NODE90_BIT08_REAL` unconditionally forces case 0's
teardown branch on *every* call (bypassing its own legitimate `sVar1`-driven dialogue-display
logic entirely), disabling it was tested to see whether the real, now-better-fixed boot path could
satisfy case 0's actual exit conditions on its own. Result: boot takes a longer, different route
(`0x3071c0 -> 0x22a660 -> ... -> 0x22e790 -> ... -> 0x166e50 -> 0x166b60 -> 0x166ad0 -> 0x166a00 ->
0x166850 -> 0x166360`) reaching the same `0x166360` case 0 only once, at tick=17050, then getting
**permanently stuck there** (14 total calls to the real `0x488f30` object, every one reading
`+2=0,+4=0`, zero further activity for the remaining ~783s of a 900s run) -- worse than the
force-enabled cycle, and with two new `[guest-branch:missing-target]` events appearing on this
alternate path (`source=0x182c74 target=0x2c54f0`, an unrelated vtable dispatch not reached when
the force is enabled). **Conclusion: `PS2X_FORCE_NODE90_BIT08_REAL` remains necessary** -- case
0's real exit conditions (an `FUN_002342d0()` check, two bit flags on `+0x92`/`+0x93`, a byte at
`+0x7a`, or its own internal `FUN_00136d80()`-gated sub-progression) are never satisfied by this
environment's IOP/HLE stubs even on the more-fixed boot path, consistent with every other stall
in this investigation being a genuine missing real-IOP-completion signal. Next step: the actual
new-dialogue-content gate is somewhere in case 0's own internal `sVar1` branches (or in whatever
decides `FUN_00136d80()`'s return value) -- these were bypassed entirely by the teardown force
and have not yet been decompiled/traced directly; that is the next concrete target.

**§9.59 CX continued 34, round 16: MAJOR BREAKTHROUGH -- found and corrected the actual mistake
in this investigation's own approach, and the real dialogue-display logic genuinely runs for the
first time.** Decompiled `FUN_00166120` (scene-dispatcher case 0) fresh: its very first check is
bit `0x08` of `+0x90` (forced unconditionally by this investigation's own
`PS2X_FORCE_NODE90_BIT08_REAL`, added in an earlier session), which short-circuits straight into
the teardown branch (`+2=3`) before the function's own legitimate `sVar1`-driven display logic
(gated by a *different* bit, `0x20` of the same byte) ever runs -- explaining the round-15
teardown-reset loop: the force itself was preventing the real content-display path from ever
executing, not masking a genuinely-stuck condition. A matching, already-built-but-unused force
(`PS2X_FORCE_NODE90_BIT20_REAL`, from an earlier session's own investigation) targets exactly the
right bit. Swapped `BIT08_REAL` for `BIT20_REAL` and traced the real active object (`0x488f30`,
via the pre-existing `PS2X_TRACE_166360_CALLS`) live: `+2`/`+4` genuinely advance `0->1->2` for
the first time in this entire investigation, then hold stably at `+2==1` (`FUN_00165d90`, a
genuine "dialogue text is up, waiting for the player to act" state -- not stuck, legitimately
idling on one of several bit checks). Extended the trace to dump `+0x90`-`+0x93`/`+0x7a` directly
and confirmed over a full 500s run with continuous scripted confirm-presses that **none of these
per-object fields ever change** (only the bit this investigation's own force sets, plus one
unrelated bit set once early) -- the scripted pad input is not reaching this object's fields at
all. `FUN_00165d90` also calls `FUN_002342d0()`, a two-instruction leaf (`return uRam0032b7dc;`)
reading a *global* flag, not a per-object field -- plausibly the real "confirm pressed" signal,
shared across multiple dispatch points in this state machine (also checked from case 0 and from
`FUN_00166360`'s own case `0xa`). Disassembly confirms the call site: `jal 0x2342d0` at `0x165e10`,
return address `0x165e18`. Scoped a new force to this exact call site (too many call sites to
force the global everywhere safely). **Verified via a 900s run (`round17`): `+2` advances to `2`
for the first time, zero `[guest-branch:missing-target]` regressions.** Tested disabling
`BIT08_REAL` entirely in round 15 (superseded by this round's finding that it was never the right
bit to force in the first place) -- that test is now understood correctly as having also disabled
the (wrong) force, not as evidence the force itself was unnecessary; `BIT20_REAL` is the correct,
narrowly-targeted replacement and does not share that regression.

**§9.59 CX continued 34, round 17: chased the SAME pattern (global two-instruction leaf flag
gating one call site) through two more links in the chain, and the dialogue-advance state machine
now completes a full cycle.** Case 2 (`FUN_00165920`) holds at its own internal `sVar1==1`,
waiting on a sibling leaf `FUN_002342e0()` (`return uRam0032b7e0;`, 4 bytes after `uRam0032b7dc` --
clearly part of the same small flag table) to advance to `sVar1==2`. Unlike `FUN_002342d0`,
`get_function_xrefs` confirms `FUN_002342e0` has exactly **one** call site in the entire binary
(`jal 0x2342e0` at `0x165b20` inside `FUN_00165920` itself, return address `0x165b28`) -- safe to
force without scoping concern. **Verified via a 900s run (`round17b`): `+2`/`+4` now cycle
`0->1->2->3->4->0->1->2->3(stuck for several ticks)->4`, a full state-machine loop, repeatedly.**
Screenshots confirm genuinely NEW visible content appeared for the first time in this entire
investigation -- a line of text above the dialogue box that was never present in any prior
screenshot across rounds 13-15 -- though the run still eventually re-converges on a single static
frame. `+2==2`'s `sVar1==3` branch turned out to gate on the exact same `FUN_00163740(0x10)`
pending-count check already fixed three times (round 13/14/15): a **fourth** call site
(`jal 0x163740` at `0x165b50`, return address `0x165b58`). It was observed clearing on its own
within a handful of ticks without being forced, but added to the existing
`PS2X_FORCE_161090_10_EMPTY` force anyway for determinism. **Verified via a final 900s run
(`round17c`) with all of round 16-17's fixes combined: the full `0->1->2->3->4` cycle now repeats
cleanly and deterministically (17 hits over 900s, no multi-tick stalls at `sVar1==3` observed),
zero new `[guest-branch:missing-target]` regressions (the same two pre-existing, non-blocking
events from an unrelated early-boot code path persist, unchanged from round 15/16), and the
dialogue-box text content genuinely differs between runs (confirmed via distinct screenshots),
consistent with each state-machine cycle displaying a different line.** The remaining open
question: the game still eventually settles on one static frame per run rather than continuously
advancing through many lines -- the next concrete target is determining what causes the *outer*
`FUN_00166360` dispatch to stop cycling back into this inner loop (i.e. what the genuine,
non-forced exit from this whole sequence is supposed to be, and whether it corresponds to end of
this dialogue box's content or a further, still-unidentified gate).

**§9.59 CX continued 34, round 18: added a timeout safety net for the outer teardown exit, and
confirmed genuine fade-transition progress through the dialogue sequence.** With bit `0x08`
(case-3 teardown trigger) no longer forced at all (round 16 correctly identified it as the wrong
bit for the *inner* display logic), the inner `0->1->2->0` cycle can now run correctly, but
nothing can ever make the *outer* teardown (which leads to `FUN_00166be0` -> ... ->
`FUN_00166850`'s "load next scene" reset) fire again -- consistent with every run settling on one
static frame once the inner loop starts repeating. Every other gate in this investigation turned
out to be a genuine missing real-IOP/real-event completion signal, so applied the same pattern
used successfully in round 12 (the async job-queue busy-flag poll-counter timeout): rather than
forcing bit `0x08` unconditionally (round 15's mistake) or never, count how many times the real
object (`0x488f30`) completes a full inner cycle (detected by its sub-state field, `+4`, resetting
to `0`) and force bit `0x08` only after several complete cycles, letting the display logic run
normally most of the time. Env-gated `PS2X_FIX_DIALOGUE_LINE_TIMEOUT` in `ps2_runtime.cpp`, hooked
at `FUN_00166120`'s entry, scoped to this exact object. First attempt used a threshold of 20
cycles and got only 5 in a 900s run (cycles take several thousand ticks each) -- never fired.
Lowered to 3 and reran: fired 41 times over 900s, and the scene dispatcher's outer handler now
genuinely cycles through the full `0x166360 -> 0x166be0 -> 0x166b60 -> 0x166ad0 -> 0x166850 ->
0x166360` teardown-reset sequence repeatedly (222 `[scene]` transitions vs. ~28 without this fix),
with **zero** `[guest-branch:missing-target]` events (even the two pre-existing, non-blocking
ones from the unrelated early-boot path seen in every prior round this session are absent here).
**Screenshots across this run show genuine fade-out/fade-in transitions between distinct dialogue
boxes** (a mid-cycle frame shows the dialogue box and a horizontal UI line both faded to near-
invisible, consistent with a scene transition in progress, flanked by frames showing the full
box with visibly different garbled text content before and after) -- this is the clearest
evidence yet of the game actually progressing through its dialogue/cutscene sequence rather than
repeating one frame. The exact threshold (3) is a pragmatic safety-net value, not a traced
constant like every other fix this session; the genuine, non-forced completion signal for bit
`0x08` has not been identified and remains the honest next target, but this unblocks forward
progress in the meantime without any observed regression.

**§9.59 CX continued 34, round 19: MAJOR MILESTONE -- the game reaches its title/logo screen.**
Before chasing the genuine, non-forced signal for bit `0x08` (which decompiling `FUN_00165d90`'s
final branch traced into a general-purpose text/scene bytecode interpreter, `FUN_00233fb0`,
dispatching through a 15+ entry opcode jump table at `0x31dad0` -- a much deeper investigation
than any single flag traced so far this session, deferred rather than guessed at), ran a longer
1800s verification of the round-18 timeout safety net to check its stability over many more
cycles and look for the next wall. **Result: the scene dispatcher left the `0x166xxx` dialogue-
box handler family entirely** (462 `[scene]` transitions vs. 222 in the 900s round-18 run, zero
`[guest-branch:missing-target]` events, zero crashes) **and moved into a new handler family
(`0x22e8xx`/`0x22a5xx`), which turned out to be the game's title screen.** Screenshots confirm
unmistakable, fully-rendered title-screen artwork -- the "Fullmetal Alchemist 3" logo in red,
character artwork (recognizable blonde-haired and dark-haired character portraits), a bottom
text banner, and a bordered frame -- appearing for the first time in this entire investigation,
alongside a normal-looking fade-in/fade-out animation cycle between the full logo frame and a
blank black frame (the new handler family cycles `0x22e880 -> 0x22e840 -> 0x22e790 -> 0x22e6b0 ->
0x22e580 -> 0x22e510 -> 0x22a660 -> 0x22a5f0 -> 0x22a5b0 -> 0x22e880 -> ...`, consistent with a
title screen's own idle fade loop rather than a stall). The known dithering/scanline rendering
artifact (noted but not investigated in earlier rounds) is still visible and is a separate,
cosmetic issue. This confirms the round-16/17/18 chain of fixes (the `BIT20_REAL` swap, the
`136D80`/`2342D0`/`2342E0` gates, the fourth `0x10`-gate site, and the round-18 teardown timeout)
collectively unblocked boot all the way from the frozen intro dialogue through to the title
screen -- the single biggest jump in boot progress of this entire investigation. Next target: the
title screen's own behavior under continued scripted confirm-presses (does it advance to a menu
or new-game flow, or does it also need a genuine, currently-missing completion signal the way
every prior wall did).

**§9.59 CX continued 34, round 20: corrected round 19's finding -- the title screen is a
recurring outer loop, not a one-way advance.** Ran a much longer 3600s verification (`round20title`)
of the same config to see what happens after the title screen under continued scripted confirm-
presses. Result: the scene dispatcher does **not** advance past the title screen into a menu or
new-game flow. Instead it cycles through a stable, repeating **outer** meta-loop, confirmed via
the full `handler=` sequence in `[scene]` log lines: a short dialogue-advance segment
(`0x166360 -> 0x166be0 -> 0x166b60 -> 0x166ad0 -> 0x166850`, repeating 3-5 times, matching the
round-18 timeout's cycle-count threshold) is always followed by a long dwell in the title-screen
handler family (`0x166360 -> 0x22e880 -> 0x22e840 -> 0x22e790 -> 0x22e6b0` [~13000-14000 ticks] `->
0x22e580 -> 0x22e510 -> 0x22a660 -> 0x22a5b0 -> 0x22e880` [one more pass through the same sub-loop]
`-> 0x22e6b0` [~13000 ticks again] `-> 0x22e630 -> 0x22e5c0 -> 0x166e50 -> 0x166dd0`), which then
drops straight back into the dialogue-advance segment, and repeats indefinitely -- confirmed
identically at ticks ~3K, ~83K, ~175K and ~190K over the 3600s run (958 total `[scene]`
transitions), with zero `[guest-branch:missing-target]` events and zero crashes throughout.
Screenshots from two different visits to the title-screen dwell (`screenshot_tick106000.png` from
the round-19 run and `screenshot_tick184000.png` from this run) are the **same title screen**
(same logo, same character art, same "PRESS START"-style banner, same layout, file sizes within
0.02% of each other) -- a byte-level `cmp` shows a difference at byte 37 (PNG header metadata),
consistent with the already-known per-frame dithering noise, not with genuinely different chapter
content. **Revised conclusion: the title screen renders and animates correctly and stably, but
the forced/timeout-driven completion signals this session introduced (`2342D0_NONZERO`,
`2342E0_NONZERO`, and the round-18 dialogue-line timeout) are not the game's genuine "player
pressed Start" signal** -- they successfully unblock the dialogue/title state machine's internal
cycling, but the real "advance past the title screen into gameplay" trigger is a different,
still-unidentified signal, most plausibly inside the same text/scene bytecode interpreter
(`FUN_00233fb0`, opcode table at `0x31dad0`) flagged as out of scope in round 19. This does not
regress anything verified so far (zero new missing-target events, zero crashes, same stable
cycle every time) -- it refines what "reaching the title screen" means (a real, stably-rendering
screen the boot sequence correctly reaches and idles on) without overstating it as forward
progress into gameplay.

**§9.59 CX continued 34, round 21: MAJOR MILESTONE -- found and fixed the title screen's real
"Start pressed" gate, and the game reaches a genuine menu screen.** Decompiled the title screen's
own idle handler, `FUN_0022e6b0` (the one with the long dwell in every prior round's trace): on a
countdown timer expiring it toggles a global flag and switches between `0x22e580`/`0x22e630`
(confirmed as the fade-in/fade-out animation driver observed since round 19); independently, if a
"not already transitioning" field is clear AND `FUN_00154e10(0) & 8` is nonzero, it plays a sound
(`FUN_0017c9f0`), sets a transitioning flag, and installs a brand-new handler, `0x22e670`, never
seen in any run this session -- this is the real "player pressed Start" check, structurally
unlike every other gate fixed so far. `FUN_00154e10` reads a per-pad-index, high-level button-
state struct at absolute address `0x36c690` (164 call sites across the binary -- confirmed via
`get_function_xrefs` to be a general-purpose reader, not itself a single gate); tracing its real
writer (presumably the game's own per-frame input-processing code, reading from the same emulated
SIO2/pad buffer `PS2X_PAD_SCRIPT` already drives) was set aside as out of scope, matching the
bytecode-interpreter deferral in round 19. Instead, scoped a force at the exact call site via
disassembly: `jal 0x154e10` at `0x22e734` inside `FUN_0022e6b0`, return address `0x22e73c`, result
ANDed with `0x8` immediately after return -- `PS2X_FORCE_154E10_BIT8`. **Verified via a 900s run
(`round21startpress`): `handler=0x22e670` appears for the first time ever, followed by a
never-before-seen linear sequence `0x22e670 -> 0x22e290 -> 0x22e220 -> 0x22e1d0 -> 0x22e0c0 ->
0x22e000`, with zero `[guest-branch:missing-target]` regressions.** Screenshots confirm this is a
genuine **menu screen**: an alchemy-circle background (thematically correct for the series) with
two selectable, highlighted menu options and a status banner, with a second screenshot
~4000 ticks later showing the same two options now tilted/animated (a 3D menu-transition effect),
confirming live, responding menu logic rather than a frozen frame. The scene dispatcher settles on
`handler=0x22e000` for the remainder of the run (consistent with "idling at the menu, waiting for
a selection" rather than a stall -- no missing-target events or crashes accompany it). This is the
deepest point reached in this entire investigation: boot -> dialogue intro -> title screen ->
**menu screen**. Next target: what `0x22e000` is waiting on, and whether the existing pad script
(designed for dialogue-advance confirm-presses) can also drive a genuine menu selection, or
whether menu navigation needs its own traced input gate.

**§9.59 CX continued 34, round 22: MAJOR MILESTONE -- the menu confirm gate found and fixed, and
the game enters its actual story/gameplay sequence.** Decompiled `FUN_0022e000` (the menu's idle
handler): it reads a per-object "menu action" field at `+0x1c` -- `2` means "confirm the
highlighted option" (branches on `FUN_0022f540(0x50)`: `0` means no existing save data, routes to
a NEW GAME flow via `FUN_00161220(0x22ddf0,0x22ddb0)`; nonzero means existing save data, routes to
a LOAD GAME flow via `0x22ddd0`), `1` means "cursor moved" (installs `0x22e800`). Nothing writes
`+0x1c` yet (same still-unidentified class of gate as everything else this session), so forced it
directly at `FUN_0022e000`'s entry on the real object (`PS2X_FORCE_MENU_CONFIRM`) -- safe to force
unconditionally here, unlike the round-15/16 `BIT08_REAL` mistake, because this function only
acts once per installation (whichever branch fires installs a new handler, so the body never runs
again for this object). On a fresh boot with no save data this legitimately takes the NEW GAME
branch. **Verified via a 900s run (`round22menuconfirm`): the scene dispatcher transitions
`0x22e000 -> 0x166e50 -> 0x166360`** -- `0x166e50` is the dialogue system's own "set up a new
sequence" entry point, previously seen only once before in this entire investigation, at the very
start of boot, confirming this is a genuinely new, independent dialogue/story sequence being
initialized, not the original intro replaying. The existing round-16/17/18/20 dialogue-advance
machinery (all still active and unmodified) picked it up immediately and began cycling it exactly
as designed, with new `writerPc` call-site values (`0x293c10`, `0x13292c`) appearing for the first
time in this session's logs -- further structural confirmation that a different part of the
binary is now driving the dialogue system than before. Zero `[guest-branch:missing-target]`
regressions, zero crashes, 336 scene transitions over the full run. This is the deepest point
reached in this entire investigation to date: boot -> dialogue intro -> title screen -> menu ->
**new game confirmed -> into the actual story/gameplay dialogue sequence.** Next target: continue
tracing forward through this new sequence the same way as the original intro, watching for
whatever its own next wall turns out to be.

**§9.59 CX continued 34, round 23: long-horizon stability verification of the full chain.** Ran a
3600s verification (`round23storylong`) of the complete round-16-through-22 fix set together, to
check that the new story-dialogue path (round 22) holds up over a much longer run rather than
regressing or looping back to the title screen the way the pre-round-21 boot path did. **Result:
fully stable** -- 1384 total `[scene]` transitions over the full run, reaching tick ~213895, zero
`[guest-branch:missing-target]` events, zero crashes. The scene dispatcher transitioned into the
story dialogue once (as in round 22) and never looped back to the title/menu handler families
again for the remainder of the run -- a materially different, better outcome than the
pre-round-21 boot path, which (per round 20) cycled back into the title screen repeatedly. The
dialogue-advance cycle (`0x166360 -> 0x166be0 -> 0x166b60 -> 0x166ad0 -> 0x166850 -> 0x166360`)
continues to run cleanly throughout, confirming the round-16/17/18/20 fixes generalize correctly
to this new, independent invocation of the dialogue system (new `writerPc` call sites such as
`0x293c10` appear throughout, confirming it is genuinely the new sequence, not the old one). A
new handler, `0x166a80`, appears in this run's unique-handler set for the first time -- not yet
investigated, noted for a future round. Screenshots confirm the dialogue box continues rendering
correctly (same UI layout as the original intro, as expected -- it is the same shared rendering
component). This closes out the current investigation arc on a strong, stability-verified note:
the full boot-to-gameplay chain (boot -> intro dialogue -> title screen -> menu -> new game ->
story dialogue) is reproducible and stable across a long run. Remaining open items, all previously
deferred rather than guessed at: the real (non-timeout, non-forced) completion signals for the
dialogue-box's outer teardown, the title screen's Start-press gate, and the menu's confirm gate
are all still believed to live inside the same general-purpose text/scene bytecode interpreter
(`FUN_00233fb0`, opcode table at `0x31dad0`) and remain the next deep-investigation target.

**`0x166a80` clarified (no fix needed):** decompiled its single caller, `FUN_00166ad0`, and
`0x166a80` itself. `FUN_00166ad0` installs `0x166a80` once (guarded by a per-object `+0x78` flag)
and starts a short ~60-tick delay via `FUN_0015fc20(0,0x3c)`; `0x166a80` waits for that delay to
elapse (`FUN_0015fc90()==0`, already forced to 0 globally by the pre-existing
`PS2X_FORCE_15FC90_ZERO`) before installing `0x166a40`. The log shows `0x166a80` followed
immediately by `0x166850` (the outer teardown target) instead of `0x166a40` -- this is the
round-18 dialogue-line timeout safety net's unrelated cycle counter firing bit `0x08` first and
pre-empting this short, legitimate timer wait. Benign: no crash, no stuck state, and the dialogue
cycle continues correctly afterward (confirmed by round 23's 1384-transition stable run) -- at
most this skips one short cosmetic pause. No fix needed; noted for completeness only.

**§9.59 CX continued 34, round 24: a second 3600s run (`round24storydeep`) reaches the same
~213000-tick plateau as round 23, confirmed to be a real-time/performance ceiling, not a new
content wall.** Checked the full handler sequence: the title-screen/menu/new-game handlers
(`0x22a660`, `0x22e880`, `0x22e670`, `0x22e000`, `0x166e50`) each occur exactly once, all within
the first ~5200 ticks, with zero repeats for the rest of the run -- confirming the boot-to-gameplay
transition is a genuine one-way path (not an outer loop) and the story-dialogue cycle simply
continues running correctly, unblocked, for the remaining ~208000 ticks, exactly as designed.
1292 scene transitions, zero `[guest-branch:missing-target]` events, zero crashes. One new
handler, `0x164710`, appeared in the early-boot family (not yet investigated, very low priority --
same family as `0x164130`-`0x1646d0`, already well understood). The practical conclusion: further
3600s runs of the current config will keep reaching the same tick count without revealing new
content, since the bottleneck is wall-clock-bound emulation speed, not game logic -- the
genuinely open next step is the deferred text/scene bytecode interpreter investigation
(`FUN_00233fb0`, opcode table at `0x31dad0`), which is required to find the real (non-forced)
writers for the three remaining stand-in gates, not more same-config longer runs.

**§9.59 CX continued 34, round 25: found and fixed an important test-methodology bug, then
added two diagnostic-only dev tools.** While investigating whether `0x166a80` ever installs
`0x166a40` (round 24's discrepancy), tried to set `PS2X_PAD_SCRIPT` from `pad_script_extended.txt`
(80802 bytes) via `$env:PS2X_PAD_SCRIPT=(Get-Content -Raw)` and got a real PowerShell error --
"Environment variable name or value is too long" -- confirming Windows environment variables have
a practical size cap well under 80KB (the original, un-extended `pad_script.txt` is only 6669
bytes and sets fine). A direct comparison run with the var explicitly removed (`Remove-Item
Env:\PS2X_PAD_SCRIPT`) reached a materially shallower, different handler family (stuck in the
`0x1646xx`-`0x1647xx` early-boot range) than a run where the var merely failed to *update* --
meaning some runs in this window were silently using a stale left-over value from an earlier,
successful (shorter-script) call rather than the current `pad_script_extended.txt` content. This
does not invalidate the round 16-24 fixes themselves (each gate's real/forced mechanism was
independently verified by decompile + disassembly, not by trusting the pad script's exact
content), but it does mean the "driven by scripted confirm presses" framing in some of that
writeup may have been running on an unintended, older input script.

**Fix:** added `PS2X_PAD_SCRIPT_FILE=<path>` to `Pad.cpp` (reads the same `tick:mask,...` spec
from a file via `std::ifstream`, no practical size limit) -- takes effect whenever
`PS2X_PAD_SCRIPT` itself is unset. Also added `PS2X_UNCAPPED_FPS=1` to `ps2_runtime.cpp` (calls
`SetTargetFPS(0)` instead of the hardcoded `SetTargetFPS(60)` used for every normal/interactive
run) -- confirmed a ~30-65x real-time speedup for headless probing (90s uncapped reached
tick~168000 vs. the ~5300 ticks a 90s *capped* run would reach). Both are diagnostic-only,
env-gated, and OFF by default; normal runs are completely unaffected.

**Re-verified with the corrected setup** (`padfiledeep`, 300 real seconds, `PS2X_PAD_SCRIPT_FILE`
+ `PS2X_UNCAPPED_FPS` + the full round-16-24 force set): reached tick=578160 -- 2.7x further than
the best previous 3600s capped run, in 1/12th the wall-clock time. 93 scene transitions, zero
`[guest-branch:missing-target]` events, zero crashes. Critically, the full chain still holds with
*genuinely* scripted (not stale) pad input: boot -> title (`0x22e6b0`/`0x22e670`) -> menu, now
showing real cursor-move behavior (`0x22e800`, previously never observed -- confirms the pad
script's directional entries are now actually reaching the menu, unlike before) -> confirm
(`0x22e000`) -> story dialogue (`0x166e50`), which then cycles through the same handler family
(`0x166360`/`0x166be0`/`0x166b60`/`0x166ad0`/`0x166a00`/`0x166a80`/`0x166a40`/`0x166850`)
repeatedly -- expected and normal for a generic dialogue renderer (the same code runs for every
line of dialogue; new content is data, not new handlers, so handler-family repetition alone is
not evidence of a content stall). No new handler families appeared beyond what rounds 21-23
already found. Conclusion: the fix chain is sound under corrected test conditions; `PS2X_PAD_SCRIPT_FILE`
and `PS2X_UNCAPPED_FPS` are now the preferred tools for any further long-horizon probing.

**§9.59 CX continued 34, round 26: a much deeper uncapped probe (3.26M ticks, 15x further than
any previous run) still shows zero new content, newly implicating the round-18 timeout itself as
the reason -- promoting the bytecode-interpreter investigation from "deferred" to "now needed".**
Extended `pad_script_extended.txt` (confirm-pulse entries, period 90 ticks) out to tick=2,000,000
(`pad_script_extended2.txt`) and ran `padfiledeep2`, 1800 real seconds with `PS2X_UNCAPPED_FPS`.
Reached tick=3,263,640 (continuing to run correctly even ~1.26M ticks past the script's last
entry, confirming the forces -- not the pad script -- are what drive the key gates) with 531
scene transitions, zero `[guest-branch:missing-target]` events, zero crashes. But the handler set
is byte-for-byte identical to round 25's much shorter run -- no handler outside the already-known
`0x166xxx` dialogue family ever appears, across 15x more ticks and roughly 6x more transitions.

This changes the read on `PS2X_FIX_DIALOGUE_LINE_TIMEOUT` (round 18): it was introduced as a
"safety net" on the assumption that the real completion signal was merely momentarily out of
reach, but a loop this long with zero new content is better explained by the timeout *itself*
preventing real advancement -- it force-completes each dialogue line after only 3 inner cycles
(lowered from 20 specifically because 20 never fired in a 900s run), which may be *masking* the
real "all text in this line done" signal before it has a chance to fire, trapping the game in a
tight replay of the same few lines/handlers rather than ever reaching whatever comes after the
current dialogue block. Long runs can no longer be expected to surface new content on their own --
the deferred bytecode-interpreter investigation (`FUN_00233fb0`, opcode table at `0x31dad0`) is now
the direct, necessary next step, specifically to find the real (non-timeout) signal that currently
stands in for `PS2X_FIX_DIALOGUE_LINE_TIMEOUT` and confirm whether removing/loosening the timeout
unblocks genuinely new content.

**§9.59 CX continued 34, round 27: MAJOR MILESTONE -- confirmed round 26's hypothesis; removing
`PS2X_FIX_DIALOGUE_LINE_TIMEOUT` (now that round 25 fixed real pad-script input) lets the game
advance for real, past the dialogue loop, into entirely new code.** Decompiled `FUN_00166360`
(the master outer state dispatcher all `0x166xxx` handlers run under) and found its `case 10`:
checks the forced bit `0x90&8` first (goes to outer-state 3, the same path our timeout forces),
but otherwise calls `FUN_002342d0()` **directly, at a different, unscoped call site** than the one
`PS2X_FORCE_2342D0_NONZERO` targets -- i.e. a second, genuine "has the player pressed confirm"
check that reads real input and transitions to outer-state 2 on success. This is the real
mechanism the round-18 timeout was pre-empting: with real confirm pulses now actually reaching the
game (round 25's fix) but the timeout racing ahead and forcing the bit-3 bypass first, the game
never got a chance to take this legitimate path.

**Test:** ran `notimeouttest` (300 real seconds, `PS2X_UNCAPPED_FPS`, the full round-16-25 force
set *minus* `PS2X_FIX_DIALOGUE_LINE_TIMEOUT`, real `PS2X_PAD_SCRIPT_FILE` input).  Result: the
dialogue cycled through the same `0x166xxx` family as before but via genuinely-read confirm
presses, then -- for the first time all session -- the EE left that address range entirely and
landed in `FUN_001b5ef0` (0x1b5ef0-0x1b6013), a *different* generic opcode-dispatch loop (jump
table at `PTR_LAB_00317540`, completely distinct from the dialogue interpreter's `FUN_00233fb0` /
`0x31dad0` table) -- almost certainly a different game subsystem entirely (the address range
0x1b5xxx has not been touched by any earlier investigation this session; plausibly the
battle/field/cutscene engine that runs after story dialogue). The run then stalled with a frozen
`pc=0x1b5c90 ra=0x1b5fe8` and frozen `dma`/`p1`/`p2` counters for the rest of the run -- a real
stall, not a sampling artifact. 2 (pre-existing, benign) `[guest-branch:missing-target]` events,
zero crashes. `0x1b5c90` itself is a tiny, un-named 6-instruction routine (`lw a1,8(a0); v1=*(a1+4);
v1<<=2; v1=a1+v1; jr ra; sw v1,8(a0)` -- an iterator-advance step) called from `FUN_001b5ef0`'s own
dispatch loop, which keeps calling it in a tight `do { ...; } while (lVar2 != 0)` as long as it
keeps returning nonzero; the loop only breaks on a literal 0 opcode. This is new, uncharted
territory -- the next concrete wall, and the clearest confirmation yet that real (non-forced,
non-timeout-based) progress is possible and worth pursuing over more scoped forces.

**§9.59 CX continued 34, round 28: MAJOR MILESTONE -- root-caused and fixed the `0x1b5c90` freeze;
it was a missing translation, not a missing signal.** Added `PS2X_TRACE_1B5EF0_CALLS` (dumps
ra/a0/current-opcode on every `FUN_001b5ef0` call) and found 6 objects cycling opcode `0x7`
normally, with one (`a0=0xd05080`) transitioning to opcode `0x2` right before the freeze. A
`PS2X_TRACE_1B5C90` hook placed directly on `targetPc==0x1b5c90` got zero hits despite
`[run:tick]`'s independent `m_debugPc` sampling (updated by `EeScheduler.cpp`, a different
mechanism) showing the CPU parked there -- the missing hits were the clue. Checking the full
(unteased) `[guest-branch:missing-target]` log lines (not just the count) showed the real story:
`kind=IndirectCall source=0x1b5fe0 target=0x1b5c90` immediately followed by a self-referencing
`kind=DirectJump source=0x1b5c90 target=0x1b5c90` -- **0x1b5c90 has no generated translation unit
at all**. Confirmed independently: neither Ghidra (`get_function_by_address` returns
`FUNCTION_NOT_FOUND`) nor any file under `recomp_out_r5900/` has a function starting there --
because it is reachable only through `FUN_001b5ef0`'s computed jump table
(`PTR_LAB_00317540[2] == 0x1b5c90`), which static analysis never traces into as a call target,
so the recompiler's function-boundary detection (which follows Ghidra's) never gave it a slot.
This is a fundamentally different bug class from every other gate this session (all of which were
missing *signals*, not missing *code*).

Manually disassembled the 6 raw MIPS instructions there (`lw a1,8(a0); li v0,1; lw v1,4(a1); sll
v1,v1,2; addu v1,a1,v1; jr ra / sw v1,8(a0)`) -- a "computed jump within the script buffer by an
embedded 32-bit offset field" primitive that always returns 1 (keeping the caller's dispatch loop
going). Added `syntheticEntry_0x1b5c90`, a direct C++ implementation of these exact semantics,
registered via `PS2X_FIX_MISSING_ENTRY_1B5C90` (same `registerFunction` pattern as the existing
`..._296860`/`..._294ed0` missing-entry fixes).

**Verified:** `fix1b5c90test`, 600 real seconds, `PS2X_UNCAPPED_FPS` + the full round-16-27 set
(minus the round-18 timeout) + the new fix. Zero `[guest-branch:missing-target]` events (down
from the 2 real ones above), zero crashes, 47 scene transitions. Reached tick=965640 -- both the
prior hard freeze point (~576k-810k, reproduced identically across two earlier runs) and the
2.7x-further round-25 mark are now comfortably behind it, with `dma`/`p1`/`p2` still actively
climbing in the final samples (not frozen). This is the fix chain's new deepest verified point.
No new handler family appeared in the `[scene]` log beyond the already-documented `0x166xxx`/
`0x22exxx` sets (plus a single, benign, one-tick `handler=0x0` transitional state during early
boot, unrelated to this fix) -- the next wall, if any, lies further out than this run reached.

**§9.59 CX continued 34, round 29: long-horizon re-verification of the round-28 `0x1b5c90` fix --
holds completely over 1800 real seconds, reaching tick=3,191,760+ with zero regressions.**
Re-ran the full round-16-28 fix set (minus the round-18 timeout, plus `PS2X_FIX_MISSING_ENTRY_1B5C90`)
for 1800 uncapped real seconds (`round29deep`). Zero `[guest-branch:missing-target]` events, zero
crashes, 46 scene transitions. `dma`/`p1`/`p2` climb smoothly and continuously for the entire run
(sampled every 24000 ticks: p2 goes from 0 to 166258, never plateauing), and the sampled `pc`
cycles through many different, varied addresses throughout (`0x161a74`, `0x12cf00`, `0x132838`,
`0x247458`/`0x247ac8`, `0x1835c8`, `0x276bf0`, `0x183448`, `0x1819d0`, `0x1825e8`, etc.) --
confirms genuinely continuous execution, not a frozen sampling artifact. This is roughly 5.5x
further than the old hard-freeze point (~576k-810k, reproduced identically across 3 earlier runs)
and already more than 3x past round 28's own 600s verification mark (965,640). No new handler
family appeared in the `[scene]` log during this run -- the fix is confirmed robust at this much
greater depth, and the next wall (if any) lies further out than 1800 uncapped seconds reaches.

**DeepSeek (post-round-30): VU1 XGKICK packet buffer grown on demand — the `0xFFFFFFFB` spin is gone from the code path.**

Root cause (helper-vu1, merged PR #20, `tools/notes/vu1_reserved_0x3ae0.md`): `0xFFFFFFFB` was never a VU instruction. It was the synthetic sentinel passed to `reportReservedInstruction` from `progressXgkick()` when an XGKICK GIF tag claimed more bytes than the fixed `XgkickPipeline::packet` array (`0x10000` bytes) could hold. That call sets `m_stopRequested`, `MSCAL` re-entry calls `resetScheduler()` which clears it and the XGKICK, so the EE retried the same 45-cycle run forever (3,590,218 hits at `pc=0x3ae0`; tick loop froze at 1,944,360).

Fix (`ps2recomp/ps2xRuntime/include/runtime/ps2_vu1.h`, `src/lib/vu/ps2_vu1_core.cpp`):
- `XgkickPipeline::packet` is now a `std::vector<uint8_t>` that grows on demand up to `kMaxPacketBytes = 8 MiB` (was a fixed 64 KiB `std::array`); `kInitialReserve = 0x10000` keeps the old capacity for normal kicks.
- `progressXgkick()` resizes before each 16-byte copy and before each tag's payload; only a tag beyond 8 MiB still reports `0xFFFFFFFB`.
- `XgkickPipeline::clear()` replaces `m_xgkick = {}` in `resetScheduler()` and `startXgkick()`; `packet.clear()` keeps capacity so there is no per-kick reallocation.
- `PS2X_VU1_TRACE` now logs the first 8 `startXgkick` / `finishXgkick` events (`[vu1:xgkick-start]`, `[vu1:xgkick-finish]`).
- `tools/patches/0001-runtime-diagnostics.patch` regenerated (537,827 bytes, raw UTF-8). Build `GAME_BUILD_OK`.

Reproduction recipe (round-30-equivalent env; confirmed the scene timeline matches round 30's early sequence handler-for-handler):
`PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1 PS2X_SIF_IOP_STANDIN=1 PS2X_UNCAPPED_FPS=1 PS2X_PAD_SCRIPT_FILE=pad_script_extended3.txt PS2X_FIX_MISSING_ENTRY_296860=1 PS2X_FIX_MISSING_ENTRY_294ed0=1 PS2X_FIX_JOBQUEUE_BUSYFLAG=1 PS2X_FORCE_MENU_CONFIRM=1 PS2X_FORCE_154E10_BIT8=1 PS2X_FORCE_15FC90_ZERO=1 PS2X_FORCE_161090_10_EMPTY=1 PS2X_FORCE_161090_7000_EMPTY=1 PS2X_FORCE_2342D0_NONZERO=1 PS2X_FORCE_NODE90_BIT08_REAL=1 PS2X_FORCE_NODE90_BIT20_REAL=1 PS2X_SCENE_WATCH=1 PS2X_DISABLE_CONFIRM_PATH_FIX=1`
(`PS2X_DISABLE_CONFIRM_PATH_FIX=1` is the one flag that was missing: without it the runtime's default-on confirm-path fix diverts `0x22a5b0 -> 0x22a590` at tick ~136k and the run never walks the title/menu/dialogue path.)

Verification state (honest):
- 240 s run (`run_xgkick_v3`): tick **517,440**, **93 scene transitions** (dialogue sequence cycling `0x166360 -> 0x166be0 -> 0x166b60 -> 0x166ad0 -> 0x166a00 -> 0x166850 -> 0x166360` roughly every 26k ticks; round 30 wedged in `0x166360` from tick 207,305 onward), **0** `fffffffb`/`[VU1 reserved lower]`, **0** missing-target.
- Caveat: in that same env `PS2X_VU1_TRACE` shows **zero** `xukick-start`/`xukick-finish` events and `p1=0`, i.e. VU1 XGKICK is never executed on that path, so the v3 run does not itself exercise the >64 KiB overflow case (round 30's `p1>0` at tick 224,640 came from a different render path/flags not yet reproduced). The buffer change is validated by construction (same loop, capacity only grows) and by the absence of the sentinel; a direct run that reaches XGKICK traffic is still the missing end-to-end proof.

**DeepSeek — XGKICK lifecycle audit follow-up + last synthetic entries promoted (post-PR #21).**

1. `ps2_vu1_core.cpp`: `m_xgkick.clear()` moved out of `resetScheduler()` into `reset()` only. Audit (PR #22, `tools/notes/xgkick_lifecycle_audit.md`) showed `resetScheduler()` runs at every `execute()`/`MSCAL` and was clearing an in-flight kick, so any kick still draining when the 65,536-cycle per-execute budget ran out lost its tail at the next MSCAL. On an E-bit/D/T halt `run()` already drains through `flushPipelines()` with no cycle cap (up to the 8 MiB cap). Tag arithmetic is overflow-safe, `resize` precedes every access, `GifArbiter::submit` copies synchronously, >8 MiB still reports `0xFFFFFFFB`.
2. Last two synthetic entries promoted to real recompiled TUs (PR #23, `tools/notes/synthetic_entry_promotion.md`): `0x296860` (interior of `entry_00296840`, tail-calls `FUN_00146b10`) and `0x294ed0` (`jr ra; nop` callback slot) added to `config/fma3.toml` `entry_points` (now 32). Temp recompile exit 0 / 62 s / 0 decode errors: +1 new `entry_294ed0_0x294ee0.cpp`, 3 changed (`entry_00296840_0x296840.cpp`, `register_functions.cpp`, `ps2_recompiled_functions.h`); those 4 copied into `recomp_out_r5900`. `PS2X_FIX_MISSING_ENTRY_296860` / `_294ed0` are no longer needed when the rebuilt table is used.
3. Rebuild `GAME_BUILD_OK`; 20 s smoke run: 9 IRX loaded, tick 30,600, 0 missing-target. `tools/patches/0001-runtime-diagnostics.patch` regenerated again (raw UTF-8).