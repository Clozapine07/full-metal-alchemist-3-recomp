"""Find code targets reached through jump tables that have no recompiled entry.

The 0x1b5c90 freeze (PROJECT_STATE 9.59 CX round 28) was a function that exists
in the ELF but is only reachable through a computed jump table, so Ghidra never
gave it a boundary and the recompiler never emitted a translation unit. This
scans the ELF text for the classic MIPS switch sequence

    lui   rT, hi(table)
    addiu rT, rT, lo(table)
    sll   rI, rIdx, 2
    addu  rT, rT, rI
    lw    rT, 0(rT)
    jr    rT

reads each table's words while they look like code pointers, and reports the
targets that are not registered function starts in config/fma3.csv (plus any
entry_points listed in config/fma3.toml).

  python tools\\jump_table_targets.py game\\SLPM_660.73 config\\fma3.csv [config\\fma3.toml]

Heuristic, not a proof: a printed candidate still needs a look at its
instructions, but a table the scanner misses is simply absent from the list.
"""

import re
import sys

import capstone

TEXT_START = 0x00100000
TEXT_END = 0x0032B480


def load_text(image):
    e_phoff = int.from_bytes(image[28:32], "little")
    e_phentsize = int.from_bytes(image[42:44], "little")
    e_phnum = int.from_bytes(image[44:46], "little")
    for index in range(e_phnum):
        base = e_phoff + index * e_phentsize
        if int.from_bytes(image[base:base + 4], "little") != 1:  # PT_LOAD
            continue
        p_offset = int.from_bytes(image[base + 4:base + 8], "little")
        p_vaddr = int.from_bytes(image[base + 8:base + 12], "little")
        p_filesz = int.from_bytes(image[base + 16:base + 20], "little")
        return p_offset, p_vaddr, p_filesz
    raise SystemExit("no PT_LOAD segment")


def registered_starts(csv_path, toml_path):
    starts = set()
    with open(csv_path, "r", encoding="utf-8", errors="replace") as handle:
        for line in handle:
            parts = line.strip().split(",")
            if len(parts) >= 2 and parts[1].lower().startswith("0x"):
                starts.add(int(parts[1], 16))
    if toml_path:
        text = open(toml_path, "r", encoding="utf-8", errors="replace").read()
        for match in re.finditer(r"0x([0-9a-fA-F]{4,8})", text):
            starts.add(int(match.group(1), 16))
    return starts


def main(argv):
    if len(argv) < 3:
        print("usage: jump_table_targets.py <elf> <fma3.csv> [fma3.toml]")
        return 2
    image = open(argv[1], "rb").read()
    p_offset, p_vaddr, p_filesz = load_text(image)
    code = image[p_offset:p_offset + p_filesz]
    starts = registered_starts(argv[2], argv[3] if len(argv) > 3 else None)

    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    # Decode the whole segment word by word; keep a flat instruction list for back-scans.
    insns = []
    for pos in range(0, len(code) - 3, 4):
        for insn in md.disasm(code[pos:pos + 4], p_vaddr + pos):
            insns.append(insn)

    def read_word(address):
        off = address - p_vaddr
        if 0 <= off <= len(code) - 4:
            return int.from_bytes(code[off:off + 4], "little")
        return None

    tables = {}
    for i, insn in enumerate(insns):
        # jr rs  -> SPECIAL(0) funct 0x08 ; jalr rd, rs -> funct 0x09 (the 0x1b5ef0 table uses jalr)
        if insn.id not in (capstone.mips.MIPS_INS_JR, capstone.mips.MIPS_INS_JALR) or not insn.operands:
            continue
        reg = insn.operands[-1].reg
        # Look back for: lw reg, 0(base) ; addu ... ; lui/addiu base
        base_reg = None
        table = None
        for j in range(i - 1, max(-1, i - 10), -1):
            prev = insns[j]
            op = prev.operands
            if op and op[0].type == capstone.mips.MIPS_OP_REG and op[0].reg == reg:
                if prev.id == capstone.mips.MIPS_INS_LW and len(op) > 1 and op[1].type == capstone.mips.MIPS_OP_MEM and op[1].mem.disp == 0:
                    base_reg = op[1].mem.base
                    break
        if base_reg is None:
            continue
        # find the base value: addiu base, X, lo preceded by lui X, hi ; or addu base, table, idx
        for j in range(i - 1, max(-1, i - 12), -1):
            prev = insns[j]
            op = prev.operands
            if not op or op[0].type != capstone.mips.MIPS_OP_REG or op[0].reg != base_reg:
                continue
            if prev.id == capstone.mips.MIPS_INS_ADDIU and len(op) > 2 and op[2].type == capstone.mips.MIPS_OP_IMM:
                src = op[1].reg
                hi = None
                for k in range(j - 1, max(-1, j - 6), -1):
                    q = insns[k]
                    if q.id == capstone.mips.MIPS_INS_LUI and q.operands and q.operands[0].reg == src:
                        hi = q.operands[1].imm & 0xFFFF
                        break
                if hi is not None:
                    lo = op[2].imm & 0xFFFF
                    if lo & 0x8000:
                        lo -= 0x10000
                    table = ((hi << 16) + lo) & 0xFFFFFFFF
                break
        if table is None or not (TEXT_START <= table < TEXT_END):
            continue
        entries = []
        address = table
        for _ in range(96):
            word = read_word(address)
            if word is None or not (TEXT_START <= word < TEXT_END) or (word & 3):
                break
            entries.append(word)
            address += 4
        if len(entries) >= 3:
            tables[table] = entries

    print(f"jump tables found: {len(tables)}")
    missing = []
    for table in sorted(tables):
        entries = tables[table]
        unregistered = [entry for entry in entries if entry not in starts]
        print(f"  table 0x{table:08X}: {len(entries)} entries, {len(unregistered)} unregistered")
        for entry in unregistered:
            print(f"      candidate 0x{entry:08X}")
            missing.append(entry)
    print(f"total unregistered jump-table targets: {len(missing)}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
