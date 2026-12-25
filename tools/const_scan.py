"""Constant-tracking memory-reference scanner for the retail ELF.

`xref_scan.py` only recovers `jal` targets and `lui`+`addiu` constant
materialisation. That misses the two forms this game actually uses for its
globals: `lui at,0x0037` + `sb $v0,-28331(at)` (base register, not a
materialised constant) and `sw $v0,-31356($gp)` (gp-relative). This tool walks
the text linearly, tracks a per-register constant table, and reports every
load/store whose effective address is one of the requested targets.

  python tools\\const_scan.py 0x369154:switchbyte 0x32B5F4:sema69

Two capstone pitfalls are handled here and are worth remembering:

  * The ELF stores its code words byte-swapped, so the correct capstone mode is
    CS_MODE_LITTLE_ENDIAN (the same mode `xref_scan.py` uses). CS_MODE_BIG_ENDIAN
    decodes every word reversed.
  * `md.disasm()` stops at the first undecodable word. On this ELF that is
    instruction 2 of 568608, so a plain `for ins in md.disasm(...)` sweep sees
    almost nothing. The loop below resumes four bytes later and keeps going.
  * Capstone's MIPS register ids are offset by two from the architectural
    numbers ($gp is 30, not 28), so bases are matched by name.
"""
import sys

import capstone

import xref_scan as X

GP = 0x333070
MEM_OPS = ("lb", "lbu", "lh", "lhu", "lw", "lwu", "ld",
           "sb", "sh", "sw", "sd", "lwc1", "swc1", "lq", "sq")
# Instructions whose first operand is written but which must not clear a
# tracked constant that they derive from (compare-only or shift forms).
KEEP = ("sll", "srl", "sra", "slt", "sltu", "slti", "sltiu", "andi", "xori")
BRANCHES = ("j", "jal", "jr", "jalr", "beq", "bne", "beqz", "bnez")


def scan(elf, targets):
    data, vaddr = X.load_segment(elf)
    md = capstone.Cs(capstone.CS_ARCH_MIPS,
                     capstone.CS_MODE_MIPS32 | capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True
    hits = []
    pos = 0
    while pos < len(data):
        decoded = False
        const = {30: GP}  # capstone id for $gp
        reset_next = False
        for ins in md.disasm(data[pos:], vaddr + pos):
            decoded = True
            mnemonic = ins.mnemonic
            ops = ins.operands
            # A branch's delay slot still belongs to the block that set up its
            # registers, so the constant table is cleared only afterwards.
            if reset_next:
                reset_next -= 1
                if reset_next == 0:
                    const = {30: GP}
            if mnemonic == "lui" and len(ops) == 2 and ops[0].type == capstone.CS_OP_REG:
                const[ops[0].reg] = (ops[1].imm << 16) & 0xFFFFFFFF
            elif (mnemonic in ("addiu", "daddiu", "addi", "ori") and len(ops) == 3
                  and ops[1].type == capstone.CS_OP_REG and ops[1].reg in const):
                base = const[ops[1].reg]
                if mnemonic == "ori":
                    const[ops[0].reg] = (base | (ops[2].imm & 0xFFFF)) & 0xFFFFFFFF
                else:
                    const[ops[0].reg] = (base + ops[2].imm) & 0xFFFFFFFF
            elif (mnemonic in MEM_OPS and len(ops) >= 2
                  and ops[1].type == capstone.CS_OP_MEM):
                mem = ops[1].mem
                ea = None
                if mem.base in const:
                    ea = (const[mem.base] + mem.disp) & 0xFFFFFFFF
                elif mem.base == 0:
                    ea = mem.disp & 0xFFFFFFFF
                if ea in targets:
                    hits.append((ins.address, mnemonic, ins.op_str, targets[ea]))
            elif (ops and ops[0].type == capstone.CS_OP_REG
                  and mnemonic not in KEEP):
                const.pop(ops[0].reg, None)
            if mnemonic in BRANCHES or mnemonic.startswith("b"):
                reset_next = 2
            pos = ins.address - vaddr + ins.size
        if not decoded:
            pos += 4
    return hits


def main(argv):
    if len(argv) < 3:
        raise SystemExit(__doc__)
    targets = {}
    for spec in argv[2:]:
        addr, _, name = spec.partition(":")
        targets[int(addr, 16)] = name or addr
    hits = scan(argv[1], targets)
    for addr, mnemonic, text, name in sorted(hits):
        print("0x%08X  %-5s %-26s %s" % (addr, mnemonic, text, name))
    print("total", len(hits))


if __name__ == "__main__":
    main(sys.argv)
