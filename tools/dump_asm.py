"""Minimal MIPS III (R5900 core subset) disassembler for grounding PC-level questions.

Usage: python dump_asm.py <elf> <vaddr_hex> <word_count>

Reads the ELF's first PT_LOAD mapping to translate vaddr -> file offset. Prints
one line per instruction: address, raw word, opcode family, decoded operands.
MMI (SPECIAL2 / opcode 0x1C) and COP1 are named but not decoded.
"""
import struct
import sys

REGS = ["zero", "at", "v0", "v1", "a0", "a1", "a2", "a3",
        "t0", "t1", "t2", "t3", "t4", "t5", "t6", "t7",
        "s0", "s1", "s2", "s3", "s4", "s5", "s6", "s7",
        "t8", "t9", "k0", "k1", "gp", "sp", "fp", "ra"]

SPECIAL = {0x00: "sll", 0x02: "srl", 0x03: "sra", 0x04: "sllv", 0x06: "srlv", 0x07: "srav",
           0x08: "jr", 0x09: "jalr", 0x0C: "syscall", 0x0D: "break", 0x0F: "sync",
           0x10: "mfhi", 0x11: "mthi", 0x12: "mflo", 0x13: "mtlo", 0x18: "mult",
           0x19: "multu", 0x1A: "div", 0x1B: "divu", 0x20: "add", 0x21: "addu",
           0x22: "sub", 0x23: "subu", 0x24: "and", 0x25: "or", 0x26: "xor",
           0x27: "nor", 0x2A: "slt", 0x2B: "sltu", 0x2C: "dadd", 0x2D: "daddu"}

IMM = {0x01: ("bltz/gez", "REGIMM"), 0x02: ("j", "J"), 0x03: ("jal", "J"),
       0x04: ("beq", "I"), 0x05: ("bne", "I"), 0x06: ("blez", "I"), 0x07: ("bgtz", "I"),
       0x08: ("addi", "I"), 0x09: ("addiu", "I"), 0x0A: ("slti", "I"), 0x0B: ("sltiu", "I"),
       0x0C: ("andi", "I"), 0x0D: ("ori", "I"), 0x0E: ("xori", "I"), 0x0F: ("lui", "I"),
       0x10: ("cop0", "COP"), 0x11: ("cop1", "COP"), 0x12: ("cop2", "COP"),
       0x14: ("beql", "I"), 0x15: ("bnel", "I"), 0x18: ("daddi", "I"), 0x19: ("daddiu", "I"),
       0x1C: ("MMI/SPECIAL2", "MMI"), 0x1F: ("SPECIAL3", "S3"),
       0x20: ("lb", "M"), 0x21: ("lh", "M"), 0x23: ("lw", "M"), 0x24: ("lbu", "M"),
       0x25: ("lhu", "M"), 0x27: ("lwu", "M"), 0x28: ("sb", "M"), 0x29: ("sh", "M"),
       0x2B: ("sw", "M"), 0x2E: ("lwc2", "M"), 0x3F: ("sd", "M")}


def load_mapping(path):
    with open(path, "rb") as fh:
        data = fh.read(52)
        e_phoff, = struct.unpack("<I", data[28:32])
        e_phentsize, e_phnum = struct.unpack("<HH", data[42:46])
        fh.seek(e_phoff)
        for _ in range(e_phnum):
            ph = struct.unpack("<IIIIIIII", fh.read(e_phentsize)[:32])
            if ph[0] == 1:
                return ph[2], ph[1], ph[4]  # vaddr, offset, filesz
    raise SystemExit("no PT_LOAD")


def decode(pc, w):
    op = w >> 26
    rs, rt, rd = (w >> 21) & 31, (w >> 16) & 31, (w >> 11) & 31
    sa, fn = (w >> 6) & 31, w & 63
    imm = w & 0xFFFF
    simm = imm - 0x10000 if imm & 0x8000 else imm
    if op == 0:
        name = SPECIAL.get(fn)
        if name is None:
            return "special/0x%02X (undecoded)" % fn
        if fn in (0x08,):                       # jr
            return "jr %s" % REGS[rs]
        if fn == 0x09:
            return "jalr %s, %s" % (REGS[rd], REGS[rs])
        if fn in (0x00, 0x02, 0x03):
            return "%s %s, %s, %d" % (name, REGS[rd], REGS[rt], sa)
        return "%s %s, %s, %s" % (name, REGS[rd], REGS[rs], REGS[rt])
    if op in (0x02, 0x03):
        target = ((pc + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
        return "%s 0x%08X" % (IMM[op][0], target)
    if op == 0x01:
        return "regimm(rt=%d) %s, %+d" % (rt, REGS[rs], simm)
    looked = IMM.get(op)
    if looked is None:
        return "opcode 0x%02X (undecoded)" % op
    name, kind = looked
    if kind == "J":
        target = ((pc + 4) & 0xF0000000) | ((w & 0x03FFFFFF) << 2)
        return "%s 0x%08X" % (name, target)
    if kind == "I":
        if op == 0x0F:
            return "lui %s, 0x%04X" % (REGS[rt], imm)
        if op in (0x04, 0x05, 0x14, 0x15):
            target = pc + 4 + (simm << 2)
            return "%s %s, %s, 0x%08X" % (name, REGS[rs], REGS[rt], target)
        if op in (0x06, 0x07):
            return "%s %s, 0x%08X" % (name, REGS[rs], pc + 4 + (simm << 2))
        return "%s %s, %s, %+d (0x%04X)" % (name, REGS[rt], REGS[rs], simm, imm)
    if kind == "M":
        return "%s %s, %+d(%s)" % (name, REGS[rt], simm, REGS[rs])
    return "%s (op 0x%02X rt=%d rs=%d)" % (name, op, rt, rs)


def main():
    path, vaddr, count = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3])
    base_v, base_off, filesz = load_mapping(path)
    with open(path, "rb") as fh:
        for i in range(count):
            va = vaddr + i * 4
            off = base_off + (va - base_v)
            if off < 0 or off + 4 > base_off + filesz:
                print("0x%08X  <outside PT_LOAD>" % va)
                continue
            fh.seek(off)
            w, = struct.unpack("<I", fh.read(4))
            print("0x%08X  %08X  %s" % (va, w, decode(va, w)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
