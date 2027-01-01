"""Run PS2Recomp on a synthetic ELF32/MIPS GP-relative load/store fixture.

No original game media or generated game files are read. Temporary output is
isolated and automatically cleaned. This checks generated code patterns,
not guest execution, full ABI correctness, or hardware timing.
"""
import argparse
import json
import re
import struct
import subprocess
import tempfile
from pathlib import Path

ENTRY = 0x00100000


def iword(op, rs, rt, immediate):
    return (op << 26) | (rs << 21) | (rt << 16) | (immediate & 0xffff)


def fixture_elf(words=None):
    # Original synthetic operations using unrelated test offsets and registers.
    # SB r4,-16(gp); LBU r5,-16(gp); LB r6,-16(gp); SH r7,8(gp);
    # LHU r8,8(gp); SW r9,-32(gp); LW r10,-32(gp); JR ra; NOP.
    default_words = [iword(0x28,28,4,-16), iword(0x24,28,5,-16), iword(0x20,28,6,-16),
             iword(0x29,28,7,8), iword(0x25,28,8,8), iword(0x2b,28,9,-32),
             iword(0x23,28,10,-32), 0x03e00008, 0]
    words = default_words if words is None else words
    code = struct.pack('<' + 'I'*len(words), *words)
    names = b'\0.text\0.shstrtab\0'
    offset = 0x100
    namesoff = offset + len(code)
    shoff = (namesoff + len(names) + 3) & ~3
    ident = b'\x7fELF' + bytes([1,1,1]) + b'\0'*9
    header = struct.pack('<16sHHIIIIIHHHHHH', ident, 2, 8, 1, ENTRY, 52, shoff, 0x20000000, 52, 32, 1, 40, 3, 2)
    phdr = struct.pack('<8I', 1, offset, ENTRY, ENTRY, len(code), len(code), 5, 0x100)
    text = struct.pack('<10I',1,1,6,ENTRY,offset,len(code),0,0,4,0)
    shstr = struct.pack('<10I',7,3,0,0,namesoff,len(names),0,0,1,0)
    blob = (header + phdr).ljust(offset,b'\0') + code + names
    return blob.ljust(shoff,b'\0') + b'\0'*40 + text + shstr, len(code)


def check_translation(source):
    # Accept either a signed literal or its zero-padded/uint32 equivalent.
    compact = re.sub(r'\s+', '', source)
    checks = [
        ('SB negative effective address and width', r'WRITE8\(ADD32\(GPR_U32\(ctx,28\),(?:-16|4294967280)[uU]?\),\(uint8_t\)GPR_U32\(ctx,4\)\)'),
        ('LBU zero extension', r'SET_GPR_ZE32\(ctx,5,\(uint8_t\)READ8\(ADD32\(GPR_U32\(ctx,28\),(?:-16|4294967280)[uU]?\)\)\)'),
        ('LB sign extension', r'SET_GPR_S32\(ctx,6,\(int8_t\)READ8\(ADD32\(GPR_U32\(ctx,28\),(?:-16|4294967280)[uU]?\)\)\)'),
        ('SH positive effective address and width', r'WRITE16\(ADD32\(GPR_U32\(ctx,28\),8[uU]?\),\(uint16_t\)GPR_U32\(ctx,7\)\)'),
        ('LHU zero extension', r'SET_GPR_ZE32\(ctx,8,\(uint16_t\)READ16\(ADD32\(GPR_U32\(ctx,28\),8[uU]?\)\)\)'),
        ('SW negative effective address and width', r'WRITE32\(ADD32\(GPR_U32\(ctx,28\),(?:-32|4294967264)[uU]?\),GPR_U32\(ctx,9\)\)'),
        ('LW sign extension', r'SET_GPR_S32\(ctx,10,\(int32_t\)READ32\(ADD32\(GPR_U32\(ctx,28\),(?:-32|4294967264)[uU]?\)\)\)'),
    ]
    errors = []
    for label, pattern in checks:
        if not re.search(pattern, compact):
            errors.append(label)
        print(f"{'FAIL' if label in errors else 'PASS'}: {label}")
    if errors:
        raise AssertionError('GP fixture translation mismatch: ' + ', '.join(errors))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compiler', type=Path, required=True)
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()
    compiler = args.compiler.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ps2recomp-gp-') as directory:
        root = Path(directory)
        elf, size = fixture_elf()
        (root/'fixture.elf').write_bytes(elf)
        (root/'functions.csv').write_text(f'Name,Start,End,Size\nfixture_gp,0x{ENTRY:x},0x{ENTRY+size:x},{size}\n',encoding='ascii')
        config = '\n'.join(['[general]', f'input = {json.dumps((root/"fixture.elf").as_posix())}',
            f'output = {json.dumps((root/"generated").as_posix())}', f'ghidra_output = {json.dumps((root/"functions.csv").as_posix())}',
            'single_file_output = false','output_worker_threads = 1','patch_syscalls = false','patch_cache = false','patch_cop0 = false','stubs = []','skip = []',''])
        (root/'fixture.toml').write_text(config,encoding='utf-8')
        result = subprocess.run([str(compiler),str(root/'fixture.toml')],cwd=root,capture_output=True,text=True,errors='replace',timeout=30)
        print(result.stdout)
        print(result.stderr)
        if result.returncode != 0:
            raise SystemExit(result.returncode)
        sources = list((root/'generated').glob('fixture_gp*.cpp'))
        if len(sources) != 1:
            raise SystemExit(f'expected one fixture C++ TU, found {len(sources)}')
        source = sources[0].read_text(encoding='utf-8')
        if args.verbose:
            print(source)
        if not re.search(r'Unhandled instructions:\s*0\b', result.stdout + result.stderr):
            raise SystemExit('Could not verify zero unhandled instructions in compiler report')
        check_translation(source)
        print('GP_RELATIVE_TRANSLATION_PASS')


if __name__ == '__main__':
    main()

