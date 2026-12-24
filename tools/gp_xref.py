"""Find R5900 memory accesses that use a gp-relative offset.

The retail ELF is stripped and game globals are reached as `lbu v1, -0x7a3c(gp)`,
so Ghidra's reference search finds nothing: the address is computed, never stored
as a literal. This decodes every word of the loaded segment with Capstone and
reports each instruction whose base register is gp and whose displacement matches
one of the offsets you pass.

  python tools\\gp_xref.py game\\SLPM_660.73 0x85C4 0x85C8

Offsets are the 16-bit signed immediate as encoded, so `-0x7A3C(gp)` is 0x85C4.

The sweep walks word by word on purpose: one undecodable word in a data island
must not truncate the rest of the segment, which is exactly what a single
`disasm()` over the whole segment does.
"""

import sys

import capstone


def load_segments(image):
    e_phoff = int.from_bytes(image[28:32], "little")
    e_phentsize = int.from_bytes(image[42:44], "little")
    e_phnum = int.from_bytes(image[44:46], "little")
    segments = []
    for index in range(e_phnum):
        base = e_phoff + index * e_phentsize
        if int.from_bytes(image[base:base + 4], "little") != 1:  # PT_LOAD
            continue
        p_offset = int.from_bytes(image[base + 4:base + 8], "little")
        p_vaddr = int.from_bytes(image[base + 8:base + 12], "little")
        p_filesz = int.from_bytes(image[base + 16:base + 20], "little")
        segments.append((p_offset, p_vaddr, p_filesz))
    return segments


def main(argv):
    if len(argv) < 3:
        print("usage: gp_xref.py <elf> <imm> [imm ...]  (imm is the encoded 16-bit value)")
        return 2
    path = argv[1]
    wanted = {int(value, 0) & 0xFFFF for value in argv[2:]}

    with open(path, "rb") as handle:
        image = handle.read()

    md = capstone.Cs(capstone.CS_ARCH_MIPS, capstone.CS_MODE_MIPS32 + capstone.CS_MODE_LITTLE_ENDIAN)
    md.detail = True

    hits = 0
    for p_offset, p_vaddr, p_filesz in load_segments(image):
        code = image[p_offset:p_offset + p_filesz]
        for pos in range(0, len(code) - 3, 4):
            for insn in md.disasm(code[pos:pos + 4], p_vaddr + pos):
                matched = False
                for operand in insn.operands:
                    if operand.type != capstone.mips.MIPS_OP_MEM:
                        continue
                    if operand.mem.base != capstone.mips.MIPS_REG_GP:
                        continue
                    if (operand.mem.disp & 0xFFFF) in wanted:
                        print(f"0x{insn.address:08X}  {insn.mnemonic} {insn.op_str}")
                        hits += 1
                        matched = True
                        break
                if matched:
                    break
    print(f"hits={hits}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
