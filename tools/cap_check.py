"""Decode a byte range of the game ELF with Capstone MIPS32 (LE) at several
start offsets, to establish instruction alignment before blaming any tool.

Usage: python cap_check.py <elf> <vaddr_hex> <bytes>
"""
import struct
import sys

from capstone import CS_ARCH_MIPS, CS_MODE_32, CS_MODE_LITTLE_ENDIAN, Cs


def load_mapping(path):
    with open(path, "rb") as fh:
        head = fh.read(52)
        e_phoff, = struct.unpack("<I", head[28:32])
        e_phentsize, e_phnum = struct.unpack("<HH", head[42:46])
        fh.seek(e_phoff)
        for _ in range(e_phnum):
            ph = struct.unpack("<IIIIIIII", fh.read(e_phentsize)[:32])
            if ph[0] == 1:
                return ph[2], ph[1], ph[4]
    raise SystemExit("no PT_LOAD")


def main():
    path, vaddr, nbytes = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3])
    base_v, base_off, filesz = load_mapping(path)
    with open(path, "rb") as fh:
        for skew in (0, 4, -4):
            va = vaddr + skew
            off = base_off + (va - base_v)
            fh.seek(off)
            code = fh.read(nbytes)
            md = Cs(CS_ARCH_MIPS, CS_MODE_32 | CS_MODE_LITTLE_ENDIAN)
            md.detail = False
            print("=== start 0x%08X ===" % va)
            for ins in md.disasm(code, va):
                print("  0x%08X  %-8s %s" % (ins.address, ins.mnemonic, ins.op_str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
