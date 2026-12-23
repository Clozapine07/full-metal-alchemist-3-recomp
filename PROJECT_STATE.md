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

## 9. Boot evidence (first run, MIPS-language export)

Command: `ps2EntryRunner.exe SLPM_660.73` with working directory `game\`.

| Fact | Value |
|---|---|
| Window | 640x448, OpenGL 3.3, NVIDIA RTX 5070, raylib 5.5 |
| ELF load | `Loading segment: 0x100000 - 0x36f000 (filesz 0x22b480, memsz 0x26f000)` |
| Code region registered | `100000 - 32b480` |
| Dispatch failure | `[guest-branch:missing-target] kind=DirectJump source=0x10008c target=0x10008c pc=0x10008c ra=0x0` |
| `ra=0`, `sp=0` | failure occurs during entry/CRT init, before any call was made |

Root cause is **not** the recompiler: `register_functions.cpp` has no entry for
`0x10008C` because the truncated MIPS-language export ended the entry function at
`0x10008B` (see 6.0). Fixing the boundary source (6.1) is the prerequisite for
any further boot progress; adding a one-off `entry_points = ["0x10008C"]` would
only move the wall 100 instructions to the right.

## 10. Milestones

| # | Milestone | Status |
|---|---|---|
| 0 | Inventory & baseline (ELF id, serial, toolchain, build) | **PASS** |
| 1 | Function boundaries via Ghidra export | **PASS** with R5900 language (6569 fn / 36911 labels, 89.8% decoded); failed pass with stock MIPS language kept as evidence in 6.0 |
| 2 | Minimal recomp of generated C++ | **PASS** (MIPS-language set); R5900 set regenerating |
| 3 | Host build of generated game target | **PASS** (`ps2EntryRunner.exe`, 6483 TUs + runtime) |
| 4 | Boot & IO triage | **IN PROGRESS** — reaches entry, dies at first missing boundary (see 9) |
| 5 | Loop & stabilise (title/menu, asset streaming, GS/SPU2) | pending |

## 11. Active blocker

Boot stops during CRT init because the boundary source was truncated. Fixed at
the source (6.1); the R5900 export is regenerating into `recomp_out_r5900`, which
must then be built with `-DFMA3_RECOMP_DIR=<abs path>/recomp_out_r5900` and booted
again. Expect the next wall to be a syscall/IOP/file-open question, not another
boundary question.

## 12. Working rules for this project

- Do not bulk-list, grep or diff `recomp_out/`, `build/`, or `ghidra_proj/`.
- `ps2recomp/` stays pristine; every deviation lives under `tools/` and is
  documented here.
- No speculative stubs. A stub is added only with the PC/RA that demanded it.
- Retail and any fan-patched ELF are separate targets: a patch changes SHA-256,
  addresses and override sets. Re-baseline section 1 if the ELF changes.
