"""Extract named files from a PS2 disc image, preserving the ISO9660 path layout.

Usage: python iso_extract.py <image.iso> <out_dir> <name1> [name2 ...]

Names match case-insensitively against the base name, ignoring the ";1" version
suffix. Nothing is written unless a name matches. Traversal is bounded to the
image itself; no host path outside out_dir is touched.
"""
import os
import sys

import pycdlib


def find_targets(iso, wanted):
    """Return {lowercased_requested_name: iso_path} for the first match of each."""
    wanted = {w.lower(): w for w in wanted}
    hits = {}
    for dirpath, _dirnames, filenames in iso.walk(iso_path="/"):
        for fname in filenames:
            base = fname.split(";")[0]
            key = base.lower()
            if key in wanted and key not in hits:
                hits[key] = "%s/%s" % (dirpath.rstrip("/"), fname)
    return hits


def main():
    if len(sys.argv) < 4:
        print(__doc__)
        return 1
    image, out_dir = sys.argv[1], sys.argv[2]
    wanted = sys.argv[3:]

    iso = pycdlib.PyCdlib()
    iso.open(image, mode="rb")
    try:
        hits = find_targets(iso, wanted)
        os.makedirs(out_dir, exist_ok=True)
        missing = [w for w in wanted if w.lower() not in hits]
        for key, iso_path in sorted(hits.items()):
            local = os.path.join(out_dir, os.path.basename(iso_path).split(";")[0])
            iso.get_file_from_iso(local_path=local, iso_path=iso_path)
            print("EXTRACTED %-16s <- %-40s %d bytes" % (os.path.basename(local), iso_path,
                                                         os.path.getsize(local)))
        if missing:
            print("NOT_FOUND %s" % ", ".join(missing))
    finally:
        iso.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
