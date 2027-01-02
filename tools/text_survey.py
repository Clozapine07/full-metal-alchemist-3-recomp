#!/usr/bin/env python3
"""Survey Shift-JIS text in a PS2 disc image or extracted file/directory.

Usage:
    python text_survey.py <iso|file|dir> [--min-len 4] [--out catalog.json]
                          [--samples 20] [--top 20] [--min-strong 1]
                          [--max-files N] [--include-weak] [--max-bytes N]

Scans bytes for runs of valid Shift-JIS double-byte characters (lead
0x81-0x9F / 0xE0-0xFC, trail 0x40-0x7E / 0x80-0xFC) plus embedded ASCII
printables.  Runs are classified:
  strong  - >= min-len SJIS chars and contains hiragana/katakana or
            full-width punctuation (0x8140-0x81AC)
  weak    - >= max(min-len, 6) SJIS chars, kanji only (flagged noise-prone)

Read-only.  For ISO input, files are streamed through pycdlib (UDF
preferred, ISO9660 fallback); large media files (CFC.DIG, XA.PAK, *.DSI)
can be skipped with --skip by name or scanned with --max-bytes.
"""
import argparse
import json
import os
import re
import sys

try:
    import pycdlib
except ImportError:  # pragma: no cover
    pycdlib = None

# SJIS double-byte unit: lead 0x81-0x9F / 0xE0-0xFC, trail 0x40-0x7E / 0x80-0xFC
SJIS_UNIT = rb"[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc]"
# Run of SJIS units; greedy, we trim from the ends afterwards.
SJIS_RUN_RE = re.compile(rb"(?:" + SJIS_UNIT + rb"){2,}")
ASCII_RE = re.compile(rb"[\x20-\x7e]")

DEFAULT_SKIP = {"cfc.dig", "xa.pak", "iopram.bin", "mc0.ps2"}
SKIP_EXTS = {".png", ".ppm", ".jpg", ".bmp", ".gif", ".jpg", ".zip", ".gz"}


def setup_stdout():
    """Avoid Windows cp1252 crashes when printing CJK text."""
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

HIRA_START, HIRA_END = 0x829F, 0x82F1
KATA_START, KATA_END = 0x8340, 0x8396
PUNCT_START, PUNCT_END = 0x8140, 0x81AC
FULLWIDTH_ALNUM_START, FULLWIDTH_ALNUM_END = 0x824F, 0x82B8  # includes digits/latin


def classify_code(code):
    if HIRA_START <= code <= HIRA_END:
        return "hira"
    if KATA_START <= code <= KATA_END:
        return "kata"
    if PUNCT_START <= code <= PUNCT_END:
        return "punct"
    if FULLWIDTH_ALNUM_START <= code <= FULLWIDTH_ALNUM_END:
        return "fw_alnum"
    if 0x889F <= code <= 0x9872:
        return "kanji_l1"
    if 0x989F <= code <= 0xEAA4:
        return "kanji_l2"
    if 0x8140 <= code <= 0x81AC:
        return "punct"
    return "other"


def parse_sjis_run(blob):
    """Split a raw SJIS-unit run into characters, returning (codes, text, stats)."""
    codes = []
    raw_chars = []
    i = 0
    n = len(blob)
    while i < n:
        b = blob[i]
        if b < 0x80:
            # stray ASCII inside; shouldn't appear from SJIS_RUN_RE
            i += 1
            continue
        if i + 1 >= n:
            break
        code = (b << 8) | blob[i + 1]
        codes.append(code)
        raw_chars.append(blob[i:i + 2])
        i += 2
    stats = {"hira": 0, "kata": 0, "punct": 0, "fw_alnum": 0,
             "kanji_l1": 0, "kanji_l2": 0, "other": 0}
    for c in codes:
        stats[classify_code(c)] += 1
    try:
        text = b"".join(raw_chars).decode("cp932")
    except UnicodeDecodeError:
        text = b"".join(raw_chars).decode("cp932", "replace")
    return codes, text, stats


def scan_buffer(data, min_len=4, include_weak=False):
    """Yield (offset, text, kind, stats) for text runs in data."""
    out = []
    for m in SJIS_RUN_RE.finditer(data):
        blob = m.group(0)
        # Trim leading/trailing garbage: decode char-by-char from both ends by
        # trimming pairs whose code is 'other' (rare/invalid JIS cells).
        codes, text, stats = parse_sjis_run(blob)
        jp = len(codes)
        if jp < min_len:
            continue
        bad = stats["other"]
        # Reject runs with too many invalid/odd cells (binary noise).
        if bad > max(1, jp // 6):
            continue
        signal = stats["hira"] + stats["kata"] + stats["punct"]
        if signal >= 1:
            if jp < min_len:
                continue
            kind = "strong"
        else:
            if jp < max(min_len, 6):
                continue
            if not include_weak:
                continue
            kind = "weak"
        # Reject strings that are mostly full-width alnum noise with no kana.
        if stats["hira"] + stats["kata"] == 0 and stats["kanji_l1"] + stats["kanji_l2"] == 0:
            continue
        out.append((m.start(), text, kind, stats))
    return out


def guess_text_quality(text, stats):
    """0..1 heuristic; higher = more likely real dialogue/menu text."""
    jp = sum(stats.values())
    if jp == 0:
        return 0.0
    kana = stats["hira"] + stats["kata"]
    q = 0.4 * (kana / jp) + 0.3 * (stats["punct"] / jp) + 0.3 * min(1.0, jp / 12.0)
    if stats["other"]:
        q *= 0.7
    return round(q, 3)


def _udf_display_name(raw):
    """UDF file identifiers in pycdlib are raw bytes: either compressed
    (leading 0x08 + latin1) or UTF-16BE.  Return a readable str."""
    if isinstance(raw, bytes):
        if raw[:1] == b"\x08":
            return raw[1:].decode("latin-1", "replace")
        try:
            return raw.decode("utf-16-be")
        except Exception:
            return raw.decode("utf-8", "replace").strip("\x00")
    return str(raw)


def iter_iso_files(iso, skip_names, max_files=None):
    """Yield (display_name, lookup_path, size, lbn). Uses UDF when present.
    pycdlib UDF paths are bytes; ISO9660 paths are str."""
    use_udf = iso.has_udf()
    count = 0

    def walk(path, display, depth=0):
        nonlocal count
        kwargs = {"udf_path": path} if use_udf else {"iso_path": path}
        try:
            children = list(iso.list_children(**kwargs))
        except Exception:
            return
        for child in children:
            raw_name = child.file_identifier()
            if use_udf:
                name_disp = _udf_display_name(raw_name)
            else:
                name_disp = raw_name.decode("utf-8", "replace").strip("\x00")
            child_path = path.rstrip("/") + "/" + name_disp
            if name_disp in (".", ".."):
                continue
            disp_full = (display.rstrip("/") + "/" + name_disp) if display != "/" else "/" + name_disp
            if child.is_dir():
                if depth < 4:
                    yield from walk(child_path, disp_full, depth + 1)
                continue
            base = name_disp.lower()
            if base in skip_names or (base.endswith(";1") and base[:-2] in skip_names):
                continue
            size = child.get_data_length()
            lbn = None
            try:
                lbn = child.extent_location()
            except Exception:
                pass
            yield (disp_full, child_path, size, lbn)
            count += 1
            if max_files and count >= max_files:
                return

    yield from walk("/", "/")


def scan_fileobj(fobj, name, min_len, include_weak, max_bytes=None):
    data = fobj.read(max_bytes) if max_bytes else fobj.read()
    rows = []
    for off, text, kind, stats in scan_buffer(data, min_len=min_len,
                                              include_weak=include_weak):
        rows.append({
            "source": name,
            "offset": off,
            "offset_hex": "0x%X" % off,
            "kind": kind,
            "text": text,
            "chars": sum(stats.values()),
            "quality": guess_text_quality(text, stats),
            "stats": stats,
        })
    return rows


def scan_top_level_files(path, args):
    rows = []
    names = sorted(os.listdir(path))
    scanned = 0
    for name in names:
        full = os.path.join(path, name)
        if not os.path.isfile(full):
            continue
        if os.path.splitext(name)[1].lower() in SKIP_EXTS:
            continue
        if name.lower() in args.skip:
            print("  skip ", name, "(skip list)")
            continue
        if args.max_files and scanned >= args.max_files:
            break
        size = os.path.getsize(full)
        limit = args.max_bytes if args.max_bytes else None
        if limit and size > limit:
            with open(full, "rb") as f:
                data = f.read(limit)
            rows.extend(scan_fileobj(io_bytes(data), name, args.min_len,
                                     args.include_weak, None))
            print("  scan  %-24s %10d bytes (capped %d)" % (name, size, limit))
        else:
            with open(full, "rb") as f:
                rows.extend(scan_fileobj(f, name, args.min_len,
                                         args.include_weak))
            print("  scan  %-24s %10d bytes" % (name, size))
        scanned += 1
    return rows


class io_bytes:
    """Minimal file-like wrapper for already-read bytes."""
    def __init__(self, data):
        self._data = data

    def read(self, n=-1):
        if n is None or n < 0:
            return self._data
        return self._data[:n]


def scan_iso(path, args):
    if pycdlib is None:
        print("E_DEPENDENCY: pycdlib not importable")
        return None
    iso = pycdlib.PyCdlib()
    iso.open(path, mode="rb")
    rows = []
    try:
        for full, lookup, size, lbn in iter_iso_files(iso, args.skip, args.max_files):
            if args.skip_dirs and any(d in full.lower() for d in args.skip_dirs):
                continue
            limit = args.max_bytes if args.max_bytes else None
            read_len = limit if (limit and size > limit) else size
            kwargs = {"udf_path": lookup} if iso.has_udf() else {"iso_path": lookup}
            try:
                with iso.open_file_from_iso(**kwargs) as f:
                    data = f.read(read_len)
            except Exception as exc:  # noqa: BLE001
                print("  FAIL  %-32s %r" % (full, exc))
                continue
            before = len(rows)
            for off, text, kind, stats in scan_buffer(data, min_len=args.min_len,
                                                      include_weak=args.include_weak):
                rows.append({
                    "source": full,
                    "offset": off,
                    "offset_hex": "0x%X" % off,
                    "lbn": lbn,
                    "kind": kind,
                    "text": text,
                    "chars": sum(stats.values()),
                    "quality": guess_text_quality(text, stats),
                    "stats": stats,
                })
            print("  scan  %-32s %10d bytes  -> %d strings%s" % (
                full, size, len(rows) - before,
                " (capped)" if limit and size > limit else ""))
    finally:
        iso.close()
    return rows


def summarize(rows, args):
    by_source = {}
    for r in rows:
        s = by_source.setdefault(r["source"], {"strong": 0, "weak": 0,
                                               "chars": 0, "texts": 0,
                                               "quality_sum": 0.0})
        s[r["kind"]] += 1
        s["chars"] += r["chars"]
        s["texts"] += 1
        s["quality_sum"] += r["quality"]
    strong = [r for r in rows if r["kind"] == "strong"]
    print("\n== SUMMARY ==")
    print("total strings: %d (strong %d, weak %d)" % (
        len(rows), len(strong), len(rows) - len(strong)))
    print("total SJIS chars: %d" % sum(r["chars"] for r in rows))
    print("\nfiles by strong string count:")
    for src, s in sorted(by_source.items(), key=lambda kv: -kv[1]["strong"])[:args.top]:
        if s["strong"] == 0 and s["weak"] == 0:
            continue
        print("  %-36s strong=%-6d weak=%-6d chars=%-8d" % (
            src, s["strong"], s["weak"], s["chars"]))
    return by_source


def main(argv=None):
    setup_stdout()
    ap = argparse.ArgumentParser()
    ap.add_argument("target")
    ap.add_argument("--min-len", type=int, default=4)
    ap.add_argument("--out", default=None)
    ap.add_argument("--samples", type=int, default=20)
    ap.add_argument("--top", type=int, default=20)
    ap.add_argument("--include-weak", action="store_true")
    ap.add_argument("--max-files", type=int, default=None)
    ap.add_argument("--max-bytes", type=int, default=None)
    ap.add_argument("--skip", action="append", default=None)
    ap.add_argument("--skip-dirs", action="append", default=None,
                    help="substrings of ISO paths to skip (e.g. dsi, xa)")
    args = ap.parse_args(argv)
    if args.skip is None:
        args.skip = sorted(DEFAULT_SKIP)
    else:
        args.skip = [s.lower() for s in args.skip]
    if args.skip_dirs is None:
        args.skip_dirs = []

    target = args.target
    print("TARGET:", target)
    if os.path.isdir(target):
        rows = scan_top_level_files(target, args)
    elif os.path.isfile(target):
        if target.lower().endswith(".iso"):
            rows = scan_iso(target, args)
            if rows is None:
                return 2
        else:
            name = os.path.basename(target)
            with open(target, "rb") as f:
                rows = scan_fileobj(f, name, args.min_len, args.include_weak,
                                    args.max_bytes)
            print("  scan  %-32s %10d bytes -> %d strings" % (
                name, os.path.getsize(target), len(rows)))
    else:
        print("target not found")
        return 1

    summarize(rows, args)

    strong = [r for r in rows if r["kind"] == "strong"]
    sample = sorted(strong, key=lambda r: (-r["chars"], r["source"], r["offset"]))
    if args.samples:
        print("\n== SAMPLE (longest strong strings) ==")
        for r in sample[:args.samples]:
            t = r["text"].replace("\n", "\\n")
            if len(t) > 90:
                t = t[:87] + "..."
            print("  %s@%s (%dch): %s" % (r["source"].strip(), r["offset_hex"],
                                          r["chars"], t))

    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        print("\nwrote %d records -> %s" % (len(rows), args.out))
    return 0


if __name__ == "__main__":
    sys.exit(main())
