#!/usr/bin/env python3
"""Read/extract files from CFC.DIG (Fullmetal Alchemist 3, SLPM-66073).

CFC.DIG layout:
  0x0000..0x000F  unused/zero
  0x0010..0x6FBF  1787 x 16-byte table entries (little-endian):
                    u32 start_sector   (byte offset = sector * 0x800)
                    u32 stored_size    (compressed bytes on disc)
                    u32 flags          (bits 16..31: 1 = compressed; low 16:
                                        opaque, likely chunk/level hint)
                    u32 unpacked_size
  0x6FC0..        zero padding to 0x7000 (sector 14)
  0x7000..end     file payloads, contiguous per table (sector math matches)

Compressed entries use a 9-bit-token LZ variant decoded by
FUN_00131180 (EE ELF vaddr 0x131180), fed in 0x9000-byte chunks:
  token bit8=1: literal byte (bits0..7)
  token bit8=0: length = (bits0..2)+1, backref position =
                table[prev_byte][bits3..7]; table[prev][slot] records
                output position of each token whose context byte was prev.
"""
import argparse
import json
import os
import struct
import sys

TOC_OFFSET = 0x10
TOC_COUNT = 1787
DATA_OFFSET = 0x7000
CHUNK = 0x9000


def read_toc(f):
    f.seek(0)
    head = f.read(DATA_OFFSET)
    entries = []
    for i in range(TOC_COUNT):
        off = TOC_OFFSET + i * 16
        sector, stored, flags, unpacked = struct.unpack("<4I", head[off:off + 16])
        if sector == 0 and stored == 0:
            break
        entries.append({
            "index": i,
            "sector": sector,
            "offset": sector * 0x800,
            "stored": stored,
            "flags": flags,
            "compressed": bool(flags >> 16),
            "unpacked": unpacked,
        })
    return entries


def decompress(blob, out_size):
    out = bytearray()
    counts = [0] * 256
    table = [[0] * 32 for _ in range(256)]
    prev = 0
    append = out.append
    for base in range(0, len(blob), CHUNK):
        chunk = blob[base:base + CHUNK]
        n = len(chunk)
        bitpos = 0
        pos = 0
        while len(out) < out_size:
            if pos >= n:
                break
            word = chunk[pos] | ((chunk[pos + 1] if pos + 1 < n else 0) << 8)
            tok = (word >> bitpos) & 0x1FF
            bitpos += 1
            if bitpos > 7:
                next_pos = pos + 2
                bitpos = 0
            else:
                next_pos = pos + 1
            start = len(out)
            if tok & 0x100:
                append(tok & 0xFF)
            else:
                length = (tok & 7) + 1
                ref = table[prev][(tok >> 3) & 0x1F]
                if ref + length <= len(out):
                    out += out[ref:ref + length]
                else:
                    for k in range(length):
                        append(out[ref + k] if ref + k < len(out) else 0)
            slot = counts[prev] & 0x1F
            table[prev][slot] = start
            counts[prev] = (slot + 1) & 0x1F
            prev = out[-1]
            pos = next_pos
            if len(out) >= out_size:
                break
    return bytes(out)


def read_entry(f, entry):
    f.seek(entry["offset"])
    blob = f.read(entry["stored"])
    if entry["compressed"]:
        data = decompress(blob, entry["unpacked"])
    else:
        data = blob[:entry["unpacked"]]
    return data


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("cfc", nargs="?", default=r"game\CFC.DIG")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--extract", type=int, nargs="*", help="entry indices")
    ap.add_argument("--out-dir", default=None)
    ap.add_argument("--json", default=None)
    args = ap.parse_args(argv)
    with open(args.cfc, "rb") as f:
        entries = read_toc(f)
        if args.list or args.json:
            rows = []
            for e in entries:
                f.seek(e["offset"])
                head = f.read(32)
                rows.append({**e, "head_hex": head[:16].hex()})
            if args.list:
                for r in rows[:40]:
                    print(r)
            if args.json:
                with open(args.json, "w") as jf:
                    json.dump(rows, jf, indent=1)
                print("wrote", len(rows), "entries")
        if args.extract is not None:
            os.makedirs(args.out_dir or ".", exist_ok=True)
            for idx in args.extract:
                e = entries[idx]
                data = read_entry(f, e)
                out = os.path.join(args.out_dir or ".", "cfc_%04d.bin" % idx)
                with open(out, "wb") as of:
                    of.write(data)
                print("entry %4d -> %s (%d bytes, comp=%s)" % (
                    idx, out, len(data), e["compressed"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
