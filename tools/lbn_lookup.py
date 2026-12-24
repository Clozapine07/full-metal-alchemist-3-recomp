"""Map ISO9660 extents to file names so a guest LBN can be named.

Reads the image read-only; prints the file whose extent contains each LBN.
  python tools\\lbn_lookup.py "disc.iso" 1565 1583 1907
"""

import sys

import pycdlib


def main(argv):
    if len(argv) < 3:
        print("usage: lbn_lookup.py <iso> <lbn> [lbn ...]")
        return 2
    iso = pycdlib.PyCdlib()
    iso.open(argv[1])
    try:
        extents = []
        for dirname, dirs, files in iso.walk(iso_path="/"):
            for name in files:
                path = (dirname.rstrip("/") + "/" + name) if dirname != "/" else "/" + name
                rec = iso.get_record(iso_path=path)
                if rec is None:
                    continue
                extents.append((rec.extent_location(), rec.get_data_length(), path))
        extents.sort()
        for arg in argv[2:]:
            lbn = int(arg, 0)
            hit = None
            for start, size, path in extents:
                sectors = (size + 2047) // 2048
                if start <= lbn < start + sectors:
                    hit = (path, start, sectors, size, lbn - start)
                    break
            if hit:
                path, start, sectors, size, off = hit
                print(f"lbn {lbn} -> {path} (extent {start}, {sectors} sectors, "
                      f"{size} bytes, offset {off * 2048})")
            else:
                print(f"lbn {lbn} -> no file")
    finally:
        iso.close()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
