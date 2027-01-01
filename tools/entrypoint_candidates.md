# Jump-table entry point candidates - classification and recompiler test

Source scan: `python tools\jump_table_targets.py game\SLPM_660.73 config\fma3.csv config\fma3.toml`
(2027-01-01). The scanner found 89 jump tables and 70 unique unregistered targets.
30 targets fall inside the requested code range `0x100008..0x30DBEC` and are classified
below; the remaining 40 unique hits sit in the `0x31xxxx` data/table region outside the code
range and are not code candidates.

Method: ELF `PT_LOAD` at file offset `0x80`, vaddr `0x100000`; function intervals from
`config/fma3.csv`; instructions decoded with capstone 5.0.7 (MIPS32/MIPS64 little-endian).
Capstone has no R5900 mode, so R5900-only `sq`/`sd` words in prologues are shown in
R5900 form from the ELF words (confirmed by the recompiler's own decoder). Every candidate
is 4-byte aligned and lands on a valid instruction boundary; all decode as coherent code.
No table target in this range is a false positive.

| Verdict | Count |
| --- | ---: |
| likely real entry | 6 |
| interior label | 24 |
| false positive | 0 |

## Classification table

| Candidate | Table(s) referencing it | Inside registered fn? | First instructions | Verdict |
| --- | --- | --- | --- | --- |
| `0x00181490` | 0x00313860, 0x00313918 | no - gap between entry_00181468 and entry_00181510 | `lhu $v1,0xc($a0); lui $v0,0x31; lhu $a1,0x10c($a0); addiu $v0,$v0,0x3860; sra $v1,$v1,8; andi $v1,$v1,0xff` | likely real entry - 0x40-byte handler; near-duplicate of 0x1814D0 and the registered entry_00181510 family |
| `0x001814D0` | 0x00313860, 0x00313918 | no - gap between entry_00181468 and entry_00181510 | `lhu $v1,0xc($a0); lui $v0,0x31; lhu $a1,0x10c($a0); addiu $v0,$v0,0x3860; sra $v1,$v1,8; andi $v1,$v1,0xff` | likely real entry - 0x40-byte handler ending exactly at 0x181510 |
| `0x00194490` | 0x003141C0 | yes - entry_00194470 (0x194470..0x1944D0, +0x20) | `addiu $a1,$zero,0x4004; j 0x1944e0; addiu $a2,$zero,0xd; nop; addiu $a1,$zero,0x4003; j 0x1944e0` | interior label - switch case stub in entry_00194470 |
| `0x001944A0` | 0x003141C0 | yes - entry_00194470 (0x194470..0x1944D0, +0x30) | `addiu $a1,$zero,0x4003; j 0x1944e0; addiu $a2,$zero,0xc; nop; addiu $a1,$zero,0x4002; j 0x1944e0` | interior label - switch case stub in entry_00194470 |
| `0x001944B0` | 0x003141C0 | yes - entry_00194470 (0x194470..0x1944D0, +0x40) | `addiu $a1,$zero,0x4002; j 0x1944e0; addiu $a2,$zero,0xb; nop; addiu $a1,$zero,0x4001; j 0x1944e0` | interior label - switch case stub in entry_00194470 |
| `0x001944C0` | 0x003141C0 | yes - entry_00194470 (0x194470..0x1944D0, +0x50) | `addiu $a1,$zero,0x4001; j 0x1944e0; addiu $a2,$zero,0xa; nop; addiu $a1,$zero,0x4000; j 0x1944e0` | interior label - switch case stub in entry_00194470 |
| `0x001995C0` | 0x00315EF0 | yes - entry_001995a0 (0x1995A0..0x1997D0, +0x20) | `addiu $sp,$sp,-0xc0; sd $ra,0x30($sp); sq $s2,0x20($sp); sq $s1,0x10($sp); daddu $s2,$a0,$zero; jal 0x1ab230` | interior label - handler prologue after dispatcher in entry_001995a0 |
| `0x00199E30` | 0x00315EF0 | no - gap between entry_00199e10 and entry_00199e40 | `addiu $a1,$zero,0x4001; j 0x199e50; addiu $a2,$zero,0xa; nop; addiu $a1,$zero,0x4000; j 0x199e50` | likely real entry - 16-byte stub; sibling at 0x199E40 is registered entry_00199e40 |
| `0x001A45D0` | 0x003143F0, 0x00315E50, 0x0031A1D0, 0x0031A7C0 | yes - entry_001a45b0 (0x1A45B0..0x1A49F0, +0x20) | `j 0x1a45f0; addiu $a1,$zero,1; nop; nop; j 0x1a45f0; move $a1,$zero` | interior label - switch trampoline in entry_001a45b0 |
| `0x001A45E0` | 0x003139C0, 0x00313C80, 0x00314120, 0x00314280, 0x00314550, 0x003146B0, 0x00315CF0, 0x00319710, 0x00319960, 0x00319C10, 0x00319D80, 0x00319EE0, 0x0031A320, 0x0031A480, 0x0031AA70, 0x00321620, 0x00321790, 0x00321B90, 0x00321CF0, 0x00321F40, 0x00322100, 0x00322270, 0x003223E0, 0x003225B0, 0x00322F20, 0x00323B10 | yes - entry_001a45b0 (0x1A45B0..0x1A49F0, +0x30) | `j 0x1a45f0; move $a1,$zero; nop; nop; addiu $sp,$sp,-0x50; sd $ra,0x20($sp)` | interior label - switch trampoline in entry_001a45b0 |
| `0x001A47E0` | 0x003143F0, 0x00315E50, 0x0031A1D0, 0x0031A7C0 | yes - entry_001a45b0 (0x1A45B0..0x1A49F0, +0x230) | `j 0x1a4800; addiu $a1,$zero,1; nop; nop; j 0x1a4800; move $a1,$zero` | interior label - switch trampoline in entry_001a45b0 |
| `0x001A47F0` | 0x003139C0, 0x00313C80, 0x00313E00, 0x00314120, 0x00314280, 0x00314550, 0x003146B0, 0x00315CF0, 0x00319710, 0x00319960, 0x00319C10, 0x00319D80, 0x00319EE0, 0x0031A320, 0x0031A480, 0x0031A5F0, 0x0031AA70, 0x00321620, 0x00321790, 0x00321B90, 0x00321CF0, 0x00321F40, 0x00322100, 0x00322270, 0x003223E0, 0x003225B0, 0x00322F20, 0x00323B10 | yes - entry_001a45b0 (0x1A45B0..0x1A49F0, +0x240) | `j 0x1a4800; move $a1,$zero; nop; nop; addiu $sp,$sp,-0x50; sd $ra,0x20($sp)` | interior label - switch trampoline in entry_001a45b0 |
| `0x001A4B80` | 0x003143F0, 0x00315E50, 0x0031A1D0, 0x0031A7C0 | yes - entry_001a4b60 (0x1A4B60..0x1A4D10, +0x20) | `j 0x1a4ba0; addiu $a1,$zero,1; nop; nop; j 0x1a4ba0; move $a1,$zero` | interior label - switch trampoline in entry_001a4b60 |
| `0x001A4B90` | 0x003139C0, 0x00313C80, 0x00313E00, 0x00314120, 0x00314280, 0x00314550, 0x003146B0, 0x00315CF0, 0x00319710, 0x00319960, 0x00319C10, 0x00319D80, 0x00319EE0, 0x0031A320, 0x0031A480, 0x0031A5F0, 0x0031AA70, 0x00321620, 0x00321790, 0x00321B90, 0x00321CF0, 0x00321F40, 0x00322100, 0x00322270, 0x003223E0, 0x003225B0, 0x00322F20, 0x00323B10 | yes - entry_001a4b60 (0x1A4B60..0x1A4D10, +0x30) | `j 0x1a4ba0; move $a1,$zero; nop; nop; addiu $sp,$sp,-0x50; sd $ra,0x20($sp)` | interior label - switch trampoline in entry_001a4b60 |
| `0x001B5C90` | 0x00317540 | no - gap between entry_001b5c58 and entry_001b5cd0 | `lw $a1,8($a0); addiu $v0,$zero,1; lw $v1,4($a1); sll $v1,$v1,2; addu $v1,$a1,$v1; jr $ra` | likely real entry - confirmed missing entry; fixed at runtime by synthetic entry (9.59 CX round 28) |
| `0x001B5CB0` | 0x00317540 | no - gap between entry_001b5c58 and entry_001b5cd0 | `lw $a1,8($a0); move $v0,$zero; lbu $v1,2($a1); sll $v1,$v1,2; addu $v1,$a1,$v1; jr $ra` | likely real entry - 8-insn sibling of 0x1B5C90 in the same table 0x317540 |
| `0x001F3430` | 0x00319B60 | yes - entry_001f3410 (0x1F3410..0x1F3630, +0x20) | `addiu $sp,$sp,-0xc0; sd $ra,0x30($sp); sq $s2,0x20($sp); sq $s1,0x10($sp); sq $s0,0x0($sp); jal 0x1ab230` | interior label - handler prologue after dispatcher in entry_001f3410 |
| `0x001F3CD0` | 0x00319AC0 | yes - entry_001f3cb0 (0x1F3CB0..0x1F3E20, +0x20) | `addiu $sp,$sp,-0x40; sd $ra,0x10($sp); sq $s0,0x0($sp); jal 0x1a5220; daddu $s0,$a0,$zero` | interior label - handler prologue after dispatcher in entry_001f3cb0 |
| `0x001F5E60` | 0x00319FC0 | yes - entry_001f5e40 (0x1F5E40..0x1F6150, +0x20) | `addiu $sp,$sp,-0xb0; sd $ra,0x30($sp); sq $s2,0x20($sp); sq $s1,0x10($sp); sq $s0,0x0($sp); jal 0x1ab230` | interior label - handler prologue after dispatcher in entry_001f5e40 |
| `0x001F6D10` | 0x0031A120 | yes - entry_001f6cf0 (0x1F6CF0..0x1F6F00, +0x20) | `addiu $sp,$sp,-0x60; addiu $v0,$zero,1; sd $ra,0x10($sp); sq $s0,0x0($sp); lh $v1,0x10e($a0); beq $v1,$v0,0x1f6d78` | interior label - handler prologue after dispatcher in entry_001f6cf0 |
| `0x001F6EF0` | 0x0031A120 | yes - entry_001f6cf0 (0x1F6CF0..0x1F6F00, +0x200) | `j 0x1f6f10; addiu $a1,$zero,0x4001; nop; nop; j 0x1f6f10; addiu $a1,$zero,0x4000` | interior label - two 16-byte trampolines at tail of entry_001f6cf0; sibling at 0x1F6F00 is registered |
| `0x001F9600` | 0x0031A270 | yes - entry_001f95e0 (0x1F95E0..0x1F9620, +0x20) | `addiu $a1,$zero,0x4002; j 0x1f9630; addiu $a2,$zero,0xb; nop; addiu $a1,$zero,0x4001; j 0x1f9630` | interior label - switch case stub in entry_001f95e0 |
| `0x001F9610` | 0x0031A270 | yes - entry_001f95e0 (0x1F95E0..0x1F9620, +0x30) | `addiu $a1,$zero,0x4001; j 0x1f9630; addiu $a2,$zero,0xa; nop; addiu $a1,$zero,0x4000; j 0x1f9630` | interior label - switch case stub in entry_001f95e0 |
| `0x001FBE70` | 0x0031A5F0 | yes - entry_001fbe50 (0x1FBE50..0x1FBFC0, +0x20) | `addiu $sp,$sp,-0x40; sd $ra,0x10($sp); sq $s0,0x0($sp); jal 0x1a5220; daddu $s0,$a0,$zero` | interior label - handler prologue after dispatcher in entry_001fbe50 |
| `0x001FFE20` | 0x0031AB10 | yes - entry_001ffe00 (0x1FFE00..0x200260, +0x20) | `j 0x1ffe40; addiu $a1,$zero,1; nop; nop; j 0x1ffe40; move $a1,$zero` | interior label - switch trampoline in entry_001ffe00 |
| `0x001FFE30` | 0x0031AB10 | yes - entry_001ffe00 (0x1FFE00..0x200260, +0x30) | `j 0x1ffe40; move $a1,$zero; nop; nop; addiu $sp,$sp,-0xc0; sd $ra,0x40($sp)` | interior label - switch trampoline in entry_001ffe00 |
| `0x00200250` | 0x0031AB10 | yes - entry_001ffe00 (0x1FFE00..0x200260, +0x450) | `addiu $a1,$zero,0x4001; j 0x200270; addiu $a2,$zero,0xa; nop; addiu $a1,$zero,0x4000; j 0x200270` | interior label - stub at tail of entry_001ffe00; sibling at 0x200260 is registered entry_00200260 |
| `0x00206E00` | 0x0031AF20 | yes - entry_00206de0 (0x206DE0..0x207260, +0x20) | `addiu $sp,$sp,-0x30; sd $ra,0x10($sp); sq $s0,0x0($sp); jal 0x1a5220; daddu $s0,$a0,$zero` | interior label - handler prologue after dispatcher in entry_00206de0 |
| `0x00207430` | 0x0031AE80 | yes - entry_00207410 (0x207410..0x2076C0, +0x20) | `addiu $sp,$sp,-0x70; sd $ra,0x40($sp); sq $s2,0x30($sp); sq $s1,0x20($sp); daddu $s2,$a0,$zero; sq $s0,0x10($sp)` | interior label - handler prologue after dispatcher in entry_00207410 |
| `0x002A1C10` | 0x003206D0, 0x003206E0 | no - gap between entry_002a1bf8 and FUN_002a1c20 | `jr $ra; nop; nop; nop; addiu $sp,$sp,-0x20; addiu $v1,$zero,1` | likely real entry - 16-byte return thunk (jr ra; nops), ends at FUN_002a1c20 |

Highlights:

* Standalone gaps: `0x181490`/`0x1814D0` are two near-identical 0x40-byte handlers
  (only the final `lw` offset differs: `0x14` vs `0x0c`) ending at registered
  `entry_00181510`; `0x199E30` is a 16-byte stub immediately before registered sibling
  `entry_00199e40`; `0x1B5C90` and `0x1B5CB0` are the two missing entries of table
  `0x317540` (`[0x1B5CD0, 0x1B5CB0, 0x1B5C90]`); `0x2A1C10` is a 16-byte `jr ra` return
  thunk ending at `FUN_002a1c20`.
* The interior-label candidates are switch-case stubs/trampolines or handler bodies that
  start at `+0x20` after the 6-instruction dispatcher registered as the function start.
  They are valid targets but live inside the byte range of an already-registered function,
  so the recompiler treats them as resume entries of the owning TU rather than new standalone
  functions.

## Recompiler `entry_points` test

A copy of `config/fma3.toml` was written to
`C:\Users\lucky\AppData\Local\Temp\fma3_ep_test\fma3_ep_test.toml` with `output` redirected
to `C:\Users\lucky\AppData\Local\Temp\fma3_ep_test\recomp_ep_test` and all 30 verified
candidates added under `[general]`. The repository `config/fma3.toml` and `recomp_out_r5900`
were not modified.

Tested snippet:

```toml
[general]
input = "C:/Users/lucky/Downloads/Full Metal Alchemist 3 PS2 Recomp/game/SLPM_660.73"
output = "C:\\Users\\lucky\\AppData\\Local\\Temp\\fma3_ep_test\\recomp_ep_test"
ghidra_output = "C:\\Users\\lucky\\Downloads\\Full Metal Alchemist 3 PS2 Recomp\\config\\fma3.csv"
single_file_output = false
patch_syscalls = false
patch_cop0 = true
patch_cache = true
entry_points = [
  "0x00181490",
  "0x001814D0",
  "0x00194490",
  "0x001944A0",
  "0x001944B0",
  "0x001944C0",
  "0x001995C0",
  "0x00199E30",
  "0x001A45D0",
  "0x001A45E0",
  "0x001A47E0",
  "0x001A47F0",
  "0x001A4B80",
  "0x001A4B90",
  "0x001B5C90",
  "0x001B5CB0",
  "0x001F3430",
  "0x001F3CD0",
  "0x001F5E60",
  "0x001F6D10",
  "0x001F6EF0",
  "0x001F9600",
  "0x001F9610",
  "0x001FBE70",
  "0x001FFE20",
  "0x001FFE30",
  "0x00200250",
  "0x00206E00",
  "0x00207430",
  "0x002A1C10",
]
```

Command:

```
build\ps2x\ps2xRecomp\ps2_recomp.exe C:\Users\lucky\AppData\Local\Temp\fma3_ep_test\fma3_ep_test.toml
```

Result:

* Exit code: **0**; elapsed **63.41 s** (Windows wall clock, `Stopwatch`).
* Log: `Recompilation completed successfully`; `synthesized 6 standalone configured guest
  entry point(s)`; `collected 73973 resumable entry point(s) across 8897 owner function(s)`;
  `Functions processed: 43480, recompiled: 43429, stubs: 51, skipped: 0, decode failures: 0`;
  `Additional entrypoints: 73979`; `Warnings: 743, errors: 0`.
* Temp output: **43,489 files** (43,487 `.cpp` + 2 headers) vs baseline `recomp_out_r5900`
  **43,483 files** (43,481 `.cpp` + 2 headers): **+6 new `.cpp` TUs**, no baseline files
  missing, and all 6 new functions are declared in `ps2_recompiled_functions.h`.

New translation units created (one per standalone candidate; filenames are
`entry_<start>_0x<end>.cpp`):

| New TU | Address range |
| --- | --- |
| `entry_181490_0x1814d0.cpp` | `0x181490..0x1814D0` |
| `entry_1814d0_0x181510.cpp` | `0x1814D0..0x181510` |
| `entry_199e30_0x199e40.cpp` | `0x199E30..0x199E40` |
| `entry_1b5c90_0x1b5cb0.cpp` | `0x1B5C90..0x1B5CB0` |
| `entry_1b5cb0_0x1b5cd0.cpp` | `0x1B5CB0..0x1B5CD0` |
| `entry_2a1c10_0x2a1c20.cpp` | `0x2A1C10..0x2A1C20` |

Interior-label hints (24) were accepted with zero errors and became internal/resume targets
of their owning TUs; they produced no new `.cpp` files. All 24 addresses are present in the
temp owner TUs. Six of them produced visible code differences against baseline in two owner
TUs: `entry_001a45b0_0x1a45b0.cpp` gained switch cases/labels for `0x1A45D0`, `0x1A45E0`,
`0x1A47E0`, `0x1A47F0`, and `entry_001a4b60_0x1a4b60.cpp` gained cases/labels for `0x1A4B80`,
`0x1A4B90`. The other 18 owner TUs were byte-identical to baseline because those labels/resume
targets were already emitted.

No blockers encountered; nothing was merged.
