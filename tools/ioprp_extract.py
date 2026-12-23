"""List and extract the modules embedded in a PS2 IOPRP image (ROMDIR container).

Usage: python ioprp_extract.py <IOPRP.img> <out_dir> [name ...]

ROMDIR records are 16 bytes: name[10], u16 extInfoSize, u32 size. File data
follows the directory, 16-byte aligned; EXTINFO entries carry per-module info.
"""
import os
import sys


def parse_romdir(data):
    entries = []
    off = 0
    while off + 16 <= len(data):
        raw = data[off:off + 16]
        name = raw[:10].split(b"\0")[0]
        if not name or any(c < 32 or c > 126 for c in name):
            break
        ext, size = int.from_bytes(raw[10:12], "little"), int.from_bytes(raw[12:16], "little")
        entries.append((name.decode("ascii"), ext, size))
        off += 16
        if entries[-1][0] == "RESET" and ext == 0 and size == 0:
            break
    return entries


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    image, out_dir = sys.argv[1], sys.argv[2]
    wanted = [w.lower() for w in sys.argv[3:]]
    data = open(image, "rb").read()
    entries = parse_romdir(data)
    dir_end = len(entries) * 16
    pos = (dir_end + 15) & ~15
    os.makedirs(out_dir, exist_ok=True)
    for name, ext, size in entries:
        start = pos
        end = pos + size
        pos = (end + 15) & ~15
        if name in ("RESET", "ROMDIR", "EXTINFO"):
            continue
        print("%-12s off=0x%06X size=%d ext=%d" % (name, start, size, ext))
        if wanted and name.lower() not in wanted:
            continue
        if size == 0:
            continue
        out = os.path.join(out_dir, name + ".IRX")
        open(out, "wb").write(data[start:end])
        print("  ->", out)


if __name__ == "__main__":
    raise SystemExit(main())
