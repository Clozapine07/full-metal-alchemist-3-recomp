"""Print the load-relevant header facts of a 32-bit little-endian ELF.

Usage: python elf_info.py <file.elf>
Read-only. Reports e_entry, machine/flags, program headers and section names
that matter to a PS2 static recompiler.
"""
import struct
import sys

PT_NAMES = {1: "LOAD", 2: "DYNAMIC", 3: "INTERP", 4: "NOTE", 6: "PHDR", 7: "TLS"}
SHT_NAMES = {2: "SYMTAB", 3: "STRTAB", 4: "RELA", 8: "NOBITS", 9: "REL"}


def main():
    path = sys.argv[1]
    with open(path, "rb") as fh:
        data = fh.read(52)
        if data[:4] != b"\x7fELF":
            print("NOT_ELF")
            return 2
        (e_type, e_machine, e_version, e_entry, e_phoff, e_shoff, e_flags,
         e_ehsize, e_phentsize, e_phnum, e_shentsize, e_shnum,
         e_shstrndx) = struct.unpack("<HHIIIIIHHHHHH", data[16:52])

        print("ELF32 little-endian")
        print("  e_type      = %d  (%s)" % (e_type, "EXEC" if e_type == 2 else "DYN/other"))
        print("  e_machine   = %d  (%s)" % (e_machine, "MIPS" if e_machine == 8 else "?"))
        print("  e_entry     = 0x%08X" % e_entry)
        print("  e_flags     = 0x%08X  (ARCH=%d)" % (e_flags, (e_flags >> 28) & 0xF))
        print("  e_phoff     = 0x%X  e_phnum=%d  entsize=%d" % (e_phoff, e_phnum, e_phentsize))
        print("  e_shoff     = 0x%X  e_shnum=%d  entsize=%d  shstrndx=%d"
              % (e_shoff, e_shnum, e_shentsize, e_shstrndx))

        if e_phoff and e_phnum:
            print("PROGRAM_HEADERS")
            fh.seek(e_phoff)
            for i in range(e_phnum):
                raw = fh.read(e_phentsize)
                p_type, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_flags, p_align = \
                    struct.unpack("<IIIIIIII", raw[:32])
                print("  [%d] %-8s off=0x%08X vaddr=0x%08X paddr=0x%08X filesz=0x%08X memsz=0x%08X "
                      "flags=%d align=0x%X" % (i, PT_NAMES.get(p_type, str(p_type)), p_offset,
                                               p_vaddr, p_paddr, p_filesz, p_memsz, p_flags,
                                               p_align))

        if e_shoff and e_shnum:
            fh.seek(e_shoff)
            sections = [struct.unpack("<IIIIIIIIII", fh.read(40)) for _ in range(e_shnum)]
            fh.seek(sections[e_shstrndx][4])
            strtab = fh.read(sections[e_shstrndx][5])
            print("SECTIONS")
            interesting = {"SYMTAB", "STRTAB", "RELA", "REL", "NOBITS", ".debug"}
            for idx, sh in enumerate(sections):
                name_off, sh_type, flags, addr, off, size = sh[0], sh[1], sh[2], sh[3], sh[4], sh[5]
                name = strtab[name_off:strtab.find(b"\0", name_off)].decode("ascii", "replace")
                if sh_type in SHT_NAMES or name.startswith(".debug") or name in (".text", ".data", ".bss", ".reginfo"):
                    print("  [%2d] %-16s type=%-8s addr=0x%08X off=0x%08X size=0x%X"
                          % (idx, name, SHT_NAMES.get(sh_type, str(sh_type)), addr, off, size))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
