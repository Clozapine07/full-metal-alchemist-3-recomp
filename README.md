# PS2 static recompilation tooling — scripts and bring-up notes

Working scripts, a Ghidra export path and a bring-up log for statically
recompiling a PlayStation 2 retail game with
[ran-j/ps2recomp](https://github.com/ran-j/ps2recomp).

**This repository contains no game data.** No ISO, no ELF, no IOP modules, no
extracted disc files, no generated C++, no function dumps, no logs. You supply
your own disc and your own legally obtained ELF; everything here operates on
paths you point it at.

## What is in here

```
tools/iso_probe.py            read-only disc introspection (filesystem, root listing)
tools/iso_extract.py          targeted extraction of named files from your own image
tools/elf_info.py             ELF header / program header / section reporter
tools/dump_asm.py             minimal MIPS III decoder for PC-level questions
tools/cap_check.py            Capstone cross-check for instruction alignment
tools/env.bat                 MSVC x64 + bundled CMake/Ninja environment
tools/build.bat               build the ps2recomp host tools
tools/export_ghidra.bat       headless import + analysis + function export
tools/ghidra_process.bat      run a small script against an analysed project
tools/build_game.bat          build the game executable from generated C++
tools/run_game.ps1            run for N seconds, capture stdout/stderr, kill
tools/ghidra_scripts/ExportPS2FunctionsAuto.java   headless variant of the upstream exporter
tools/ghidra_scripts/ProbeProgram.java             decode-density / body-size diagnostic
templates/game.toml.example   recompiler config template
CMakeLists.txt                attaches generated TUs to the upstream ps2EntryRunner target
PROJECT_STATE.md              build/analysis state, evidence and active blocker
```

## Requirements

| Component | Version used | Note |
|---|---|---|
| Windows | 11 x64 | scripts are batch/PowerShell |
| MSVC | 19.52 (toolset 14.52) | via Visual Studio 18 Community `vcvars64.bat` |
| Windows SDK | 10.0.26100 | |
| CMake | 4.3.1 | the VS-bundled copy is fine; `CMP0169`/policy floor handled by `-DCMAKE_POLICY_VERSION_MINIMUM=3.5` |
| Ninja | 1.13 | also VS-bundled |
| JDK | 21+ | Ghidra 12.2 wants 21 |
| Ghidra | 12.2 PUBLIC | |
| Ghidra extension | `ghidra-emotionengine-reloaded` **v2.1.39**, build for Ghidra 12.2 | **mandatory**, see below |
| Python | 3.12 + `pycdlib`, `capstone` | only for the helper scripts |

## Why the R5900 Ghidra extension is not optional

Stock Ghidra has no R5900 language. Importing a PS2 EE executable as
`MIPS:LE:32:default` produces a plausible-looking but badly truncated analysis.
Measured on one retail title (`SLPM_660.73`) with Ghidra 12.2:

| Metric | stock MIPS language | `r5900:LE:32:default` |
|---|---|---|
| exported functions | 5,334 | **6,569** |
| executable labels | 1,148 | **36,911** |
| functions with body ≤ 8 bytes | 5,159 | **195** |
| total function body bytes | 38,460 | **1,791,752** |
| words decoded of ~568,608 | 15,735 (2.8%) | **510,455 (89.8%)** |
| entry function body | `0x100008..0x10008B` | **`0x100008..0x1001C7`** |

The entry preamble of an EE binary is MMI accumulator clears plus `mtc1` FPU
clears. Stock Ghidra stops decoding at the first instruction it cannot classify,
so nearly every function body ends after one instruction — and the recompiled
game then dies on its very first function dispatch with
`[guest-branch:missing-target] kind=DirectJump ... target=0x10008c`.

Install the extension into `Ghidra/Extensions/`, and check that
`extension.properties` reports the *same* version as Ghidra. A mismatch does not
raise an error; the extension simply never loads.

```
Ghidra/Extensions/ghidra-emotionengine-reloaded/extension.properties
  version=12.2
```

## Pipeline

```bash
# 0. upstream tools (never vendored in this repo)
git clone https://github.com/ran-j/ps2recomp.git ps2recomp
cmd /c tools\build.bat                 # ps2_recomp.exe, ps2_analyzer.exe, ps2EntryRunner.exe

# 1. your own disc image -> your own ELF
python tools\iso_probe.py    "path\to\your.iso"
python tools\iso_extract.py  "path\to\your.iso" game SLPM_660.73 SYSTEM.CNF

# 2. identify the target
python tools\elf_info.py game\SLPM_660.73
Get-FileHash game\SLPM_660.73 -Algorithm SHA256

# 3. Ghidra: import, analyse with the R5900 language, export TOML + CSV
cmd /c tools\export_ghidra.bat

# 4. recompile
build\ps2x\ps2xRecomp\ps2_recomp.exe config\fma3.toml

# 5. build the game executable against the generated sources
cmd /c "tools\build_game.bat game_r5900 C:\path\to\recomp_out_r5900"

# 6. run and capture
powershell -NoProfile -ExecutionPolicy Bypass -File tools\run_game.ps1 -Seconds 60 -Tag run2 ^
  -Exe build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe
```

`tools\export_ghidra.bat` runs `analyzeHeadless` with
`-processor "r5900:LE:32:default"` and then the local exporter. It verifies the
CSV exists before reporting success, because `analyzeHeadless` can exit 0 after a
failed import.

`templates/game.toml.example` is the recompiler config shape that matters:
`input`, `output`, `ghidra_output`, `single_file_output = false`,
`patch_syscalls = false` (instruction-driven syscall handling preferred),
`patch_cop0 = true`, `patch_cache = true`.

### Build flags used

```
cmake -S . -B build/game -G Ninja
      -DCMAKE_BUILD_TYPE=RelWithDebInfo
      -DCMAKE_POLICY_VERSION_MINIMUM=3.5
      -DFMA3_RECOMP_DIR=<abs path to generated C++>
      -DPS2X_RUNNER_UNITY_BUILD_BATCH_SIZE=64
```

The root `CMakeLists.txt` is composition only: it adds `ps2recomp/` with
`PS2X_BUILD_{RECOMP,ANALYZER,STUDIO,TEST}=OFF` and then attaches the generated
translation units to the existing `ps2EntryRunner` target. Nothing inside the
upstream checkout is edited.

## Local patch to the upstream exporter

`ExportPS2Functions.java` asks for its two output paths with `askFile()`, which
cannot be answered under `analyzeHeadless` — it returns without writing anything
and the run still looks successful. `tools/ghidra_scripts/ExportPS2FunctionsAuto.java`
is a copy with exactly two changes:

1. class renamed to match the file name (Ghidra requires this),
2. both `askFile(...)` calls replaced with `new File(getScriptArgs()[0|1])`.

Everything else is byte-identical to upstream, and the upstream file is never
modified.

## Bring-up status

| Milestone | Status |
|---|---|
| ELF identified (serial, SHA-256, load segment, entry) | done |
| Function boundaries via Ghidra + R5900 extension | done (6,569 functions / 36,911 labels) |
| Recompilation of generated C++ | done (43,481 TUs, no unhandled instructions) |
| Host build of the game target | in progress |
| Boot & IO triage | in progress |
| Title/menu, asset streaming, GS/SPU2 | not started |

Known wall so far: with the stock MIPS language the recompiled game dies during
CRT init at the first dispatch (`target=0x10008c`, `ra=0`), because the entry
function boundary was truncated at exactly that address. Re-exporting with the
R5900 language moves the entry body to `0x100008..0x1001C7` and removes that
failure's cause. See `PROJECT_STATE.md` for the evidence trail, and for the
reasoning on why `ps2_analyzer`'s own boundary guesses were rejected as the
primary source.

## License

**GPL-3.0** — see `LICENSE`. The full text is the one from
[ran-j/ps2recomp](https://github.com/ran-j/ps2recomp), since this repository
ships a modified copy of one of its scripts.

Attribution: `tools/ghidra_scripts/ExportPS2FunctionsAuto.java` is derived from
`ps2xRecomp/tools/ghidra/ExportPS2Functions.java` (GPL-3.0, ps2recomp authors).
The only changes are the class rename and replacing two `askFile()` calls with
`getScriptArgs()`; the file carries an SPDX header and a change notice. Upstream
`ps2recomp` itself is never vendored here — clone it separately.
