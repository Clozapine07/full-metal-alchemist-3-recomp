"""Probe a PS2 disc image: report session/filesystem type and root children.

Usage: python iso_probe.py <image.iso>
Read-only. Does not extract anything.
"""
import sys

try:
    import pycdlib
except ImportError:
    print("E_DEPENDENCY: pycdlib not importable")
    raise SystemExit(3)


def describe(iso, root_kwargs):
    has_udf = bool(getattr(iso, "has_udf", lambda: False)())
    print("  has_udf       = %s" % has_udf)
    pvd = getattr(iso, "pvd", None)
    print("  has_iso9660   = %s" % (pvd is not None))
    if pvd is not None:
        print("  iso9660 volume_id  = %r" % pvd.volume_identifier.decode("ascii", "replace"))
        print("  iso9660 system_id  = %r" % pvd.system_identifier.decode("ascii", "replace"))


def list_root(iso, udf):
    rows = []
    if udf:
        for child in iso.list_children(udf_path="/"):
            name = child.file_identifier().decode("utf-8", "replace")
            if name in (".", ".."):
                continue
            rows.append((name, bool(child.is_dir()), child.get_data_length()))
    else:
        for child in iso.list_children(iso_path="/"):
            name = child.file_identifier().decode("utf-8", "replace")
            if name in (".", "..", ";1"):
                continue
            rows.append((name, bool(child.is_dir()), child.get_data_length()))
    for name, is_dir, size in rows:
        print("  %-40s %s %10d" % (name, "DIR " if is_dir else "FILE", size))


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 1
    path = sys.argv[1]
    iso = pycdlib.PyCdlib()
    try:
        iso.open(path, mode="rb")
    except Exception as exc:  # noqa: BLE001 - report the concrete failure
        print("OPEN_FAIL %s: %r" % (type(exc).__name__, exc))
        return 2

    print("OPENED %s" % path)
    describe(iso, {})
    print("ROOT_CHILDREN")
    try:
        list_root(iso, udf=iso.has_udf())
    except Exception as exc:  # noqa: BLE001
        print("LIST_FAIL %s: %r" % (type(exc).__name__, exc))
    finally:
        iso.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
