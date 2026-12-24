"""Offline xref scanner for the retail ELF (no Ghidra project lock needed).

The Ghidra project is frequently held open by the interactive GUI, which makes
`ghidra_process.bat` fail with LockException. This tool answers the same
"who references address X" question straight from the ELF with Capstone.

  python tools\\xref_scan.py game\\SLPM_660.73 0x161240 0x271c10
  python tools\\xref_scan.py game\\SLPM_660.73 --range 0x270000 0x280000

Two reference forms are recovered:
  * direct `jal <target>` (opcode 0x03)
  * `lui r,hi` + `addiu/ori r,r,lo` materialising a 32-bit constant
Each hit is reported with the containing function from config\\fma3.csv.
"""
import csv
import os
import struct
import sys

from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32, CS_MODE_LITTLE_ENDIAN

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "config", "fma3.csv")


def load_segment(path):
    with open(path, "rb") as fh:
        data = fh.read()
    if data[:4] != b"\x7fELF":
        raise SystemExit("not an ELF: " + path)
    e_phoff = struct.unpack_from("<I", data, 0x1C)[0]
    e_phentsize = struct.unpack_from("<H", data, 0x2A)[0]
    e_phnum = struct.unpack_from("<H", data, 0x2C)[0]
    for i in range(e_phnum):
        off = e_phoff + i * e_phentsize
        p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz = struct.unpack_from(
            "<IIIIII", data, off)
        if p_type == 1 and p_filesz:
            return data[p_offset:p_offset + p_filesz], p_vaddr
    raise SystemExit("no PT_LOAD with file content")


def load_functions():
    spans = []
    with open(CSV_PATH, newline="") as fh:
        for row in csv.DictReader(fh):
            try:
                start = int(row["Start"], 16)
                end = int(row["End"], 16)
            except (KeyError, ValueError):
                continue
            spans.append((start, end, row["Name"]))
    spans.sort()
    return spans


def func_at(spans, addr):
    lo, hi = 0, len(spans) - 1
    best = None
    while lo <= hi:
        mid = (lo + hi) // 2
        start, end, name = spans[mid]
        if addr < start:
            hi = mid - 1
        elif addr >= end:
            lo = mid + 1
        else:
            return name, start
        if start <= addr:
            best = (name, start)
    return best if best else ("<none>", 0)


def resolve_delay(history):
    """a0 for a call whose delay slot is `history[-1]` (MIPS: arg set after jal)."""
    if not history:
        return None
    addr, mnem, ops = history[-1]
    parts = [p.strip() for p in ops.split(",")]
    if mnem not in ("addiu", "ori", "addi") or len(parts) != 3 or parts[0] != "a0":
        return None
    try:
        lo = int(parts[2], 16)
    except ValueError:
        return None
    if lo >= 0x8000 and mnem != "ori":
        lo -= 0x10000
    if parts[1] == "zero":
        return lo & 0xFFFFFFFF
    if parts[1] != "a0":
        return None
    for back in range(len(history) - 2, max(-1, len(history) - 6), -1):
        prev_addr, prev_mnem, prev_ops = history[back]
        prev_parts = [p.strip() for p in prev_ops.split(",")]
        if prev_mnem == "lui" and len(prev_parts) == 2 and prev_parts[0] == "a0":
            try:
                hi = int(prev_parts[1], 16) << 16
            except ValueError:
                return None
            return (hi + lo) & 0xFFFFFFFF
    return None


def scan(blob, base):
    md = Cs(CS_ARCH_MIPS, CS_MODE_MIPS32 | CS_MODE_LITTLE_ENDIAN)
    md.detail = False
    jal_hits = {}
    const_hits = {}
    arg_hits = {}
    pending = {}
    pending_jal = None
    history = []
    for offset in range(0, len(blob) - 3, 4):
        addr = base + offset
        decoded = list(md.disasm(blob[offset:offset + 4], addr))
        if not decoded:
            pending.clear()
            history = []
            continue
        insn = decoded[0]
        mnem = insn.mnemonic
        ops = insn.op_str
        history.append((addr, mnem, ops))
        if len(history) > 8:
            history.pop(0)
        if pending_jal is not None:
            call_pc, call_target = pending_jal
            arg_hits.setdefault(call_target, []).append(
                (call_pc, resolve_delay(history)))
            pending_jal = None
        if mnem == "jal":
            try:
                target = int(ops, 16)
            except ValueError:
                target = None
            if target is not None:
                jal_hits.setdefault(target, []).append(insn.address)
                pending_jal = (insn.address, target)
            pending.clear()
            continue
        if mnem == "lui":
            parts = [p.strip() for p in ops.split(",")]
            if len(parts) == 2:
                try:
                    pending[parts[0]] = (int(parts[1], 16) << 16, insn.address)
                except ValueError:
                    pending.pop(parts[0], None)
            continue
        if mnem in ("addiu", "ori", "addi"):
            parts = [p.strip() for p in ops.split(",")]
            if len(parts) == 3 and parts[1] in pending:
                hi, hi_pc = pending[parts[1]]
                try:
                    lo = int(parts[2], 16)
                except ValueError:
                    lo = None
                if lo is not None:
                    if lo >= 0x8000 and mnem != "ori":
                        lo -= 0x10000
                    value = (hi + lo) & 0xFFFFFFFF
                    const_hits.setdefault(value, []).append((hi_pc, insn.address))
            continue
    return jal_hits, const_hits, arg_hits


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    elf = argv[1]
    blob, base = load_segment(elf)
    spans = load_functions()
    jal_hits, const_hits, arg_hits = scan(blob, base)

    targets = []
    if argv[2] == "--range":
        lo = int(argv[3], 16)
        hi = int(argv[4], 16)
        targets = sorted(a for a in set(jal_hits) | set(const_hits) if lo <= a < hi)
    elif argv[2] == "--argcall":
        for raw in argv[3:]:
            target = int(raw, 16)
            print("=== CALLS TO 0x%06X WITH a0 ===" % target)
            for pc, a0 in arg_hits.get(target, []):
                name, start = func_at(spans, pc)
                print("  call from=0x%06X a0=%s func=%s entry=0x%06X"
                      % (pc, "?" if a0 is None else "0x%06X" % a0, name, start))
            if target not in arg_hits:
                print("  none")
        return
    elif argv[2] == "--ptr":
        for raw in argv[3:]:
            value = int(raw, 16)
            needle = struct.pack("<I", value)
            print("=== POINTER WORDS EQUAL TO 0x%06X ===" % value)
            found = 0
            pos = blob.find(needle)
            while pos != -1:
                if pos % 4 == 0:
                    name, start = func_at(spans, base + pos)
                    print("  data at=0x%06X func=%s entry=0x%06X"
                          % (base + pos, name, start))
                    found += 1
                pos = blob.find(needle, pos + 1)
            if not found:
                print("  none")
        return
    else:
        targets = [int(a, 16) for a in argv[2:]]

    for target in targets:
        print("=== XREFS TO 0x%06X ===" % target)
        for pc in jal_hits.get(target, []):
            name, start = func_at(spans, pc)
            print("  jal   from=0x%06X func=%s entry=0x%06X" % (pc, name, start))
        for hi_pc, lo_pc in const_hits.get(target, []):
            name, start = func_at(spans, lo_pc)
            print("  const from=0x%06X (lui 0x%06X) func=%s entry=0x%06X"
                  % (lo_pc, hi_pc, name, start))
        if target not in jal_hits and target not in const_hits:
            print("  none")


if __name__ == "__main__":
    main(sys.argv)
