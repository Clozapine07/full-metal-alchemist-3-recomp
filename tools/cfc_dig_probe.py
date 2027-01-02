"""Read-only probe of CFC.DIG (Racjin archive) for the FMA3 PS2 disc.

Parses the 16-byte entry table and decompresses entries with the Racjin
codec (context-window LZ). Writes nothing to the repo; optional dump via
--out writes decompressed entries under a caller-chosen directory.

Usage:
  python cfc_dig_probe.py list [--limit N]
  python cfc_dig_probe.py head <idx> [idx...]
  python cfc_dig_probe.py dump <idx> <out_path>
  python cfc_dig_probe.py strings <idx> [--min 5]
"""
from __future__ import annotations

import argparse
import math
import re
import struct
import sys
from collections import Counter
from pathlib import Path

SECTOR_SIZE = 0x800
DEFAULT_ARCHIVE = Path(__file__).resolve().parent.parent / "game" / "CFC.DIG"


def decompress_racjin(buf: bytes, decompressed_size: int) -> bytes:
    index = 0
    dest_index = 0
    last_dec_byte = 0
    bit_shift = 0
    buf_len = len(buf)
    frequencies = bytearray(256)
    seq_indices = [0] * 8192
    output = bytearray(decompressed_size)
    while index < buf_len - 1 and dest_index < decompressed_size:
        next_code = (buf[index + 1] << 8) | buf[index]
        next_code >>= bit_shift
        bit_shift += 1
        index += 1
        if bit_shift == 8:
            bit_shift = 0
            index += 1
        seq_index = dest_index
        if next_code & 0x100:
            output[dest_index] = next_code & 0xFF
            dest_index += 1
        else:
            key = ((next_code >> 3) & 0x1F) + last_dec_byte * 32
            src_index = seq_indices[key]
            length = (next_code & 0x07) + 1
            for _ in range(length):
                if dest_index >= decompressed_size:
                    break
                output[dest_index] = output[src_index]
                dest_index += 1
                src_index += 1
        if dest_index >= decompressed_size:
            break
        key = frequencies[last_dec_byte] + last_dec_byte * 32
        seq_indices[key] = seq_index
        frequencies[last_dec_byte] = (frequencies[last_dec_byte] + 1) & 0x1F
        last_dec_byte = output[dest_index - 1]
    return bytes(output)


def read_entries(archive: bytes):
    entries = []
    pos = 0x10
    while pos + 16 <= len(archive):
        sector, comp_size, sec_flag, decomp_size = struct.unpack_from("<IIII", archive, pos)
        if sector == 0 and comp_size == 0 and sec_flag == 0 and decomp_size == 0:
            break
        sections = sec_flag & 0xFFFF
        flag = sec_flag >> 16
        entries.append({
            "idx": len(entries),
            "sector": sector,
            "offset": sector * SECTOR_SIZE,
            "comp_size": comp_size,
            "sections": sections,
            "flag": flag,
            "decomp_size": decomp_size,
        })
        pos += 16
    return entries


def load_entry(archive: bytes, entry: dict) -> bytes:
    raw = archive[entry["offset"]: entry["offset"] + entry["comp_size"]]
    if entry["comp_size"] != entry["decomp_size"] and entry["flag"] != 0:
        return decompress_racjin(raw, entry["decomp_size"])
    if entry["decomp_size"] < len(raw):
        return raw[: entry["decomp_size"]]
    return raw


def entropy(data: bytes) -> float:
    if not data:
        return 0.0
    c = Counter(data)
    n = len(data)
    return -sum((v / n) * math.log2(v / n) for v in c.values())


def cmd_list(entries, args):
    print(f"entries={len(entries)}")
    for e in entries[: args.limit]:
        print(f"{e['idx']:4d} sec={e['sector']:6d} off=0x{e['offset']:08x} "
              f"comp={e['comp_size']:9d} sections={e['sections']:3d} flag={e['flag']} "
              f"decomp={e['decomp_size']:9d}")


def cmd_head(archive, entries, args):
    for idx in args.idx:
        e = entries[idx]
        data = load_entry(archive, e)
        print(f"=== entry {idx}: need={e['decomp_size']} got={len(data)} ent={entropy(data):.2f} ===")
        for off in range(0, 128, 16):
            print(f"{off:04x} {data[off:off+16].hex(' ')}")
        asc = re.findall(rb"[\x20-\x7e]{4,}", data[:4096])
        print("ascii:", [s.decode() for s in asc[:12]])


def cmd_dump(archive, entries, args):
    idx, out = args.idx[0], Path(args.out)
    e = entries[idx]
    data = load_entry(archive, e)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)
    print(f"wrote {out} ({len(data)} bytes, entry {idx})")


def cmd_strings(archive, entries, args):
    idx = args.idx[0]
    e = entries[idx]
    data = load_entry(archive, e)
    ss = [(m.start(), m.group().decode("latin1")) for m in re.finditer(rb"[\x20-\x7e]{%d,}" % args.min, data)]
    print(f"entry {idx}: {len(ss)} strings >= {args.min}")
    for off, s in ss[: args.limit]:
        print(f"  {off:08x} {s[:160]}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["list", "head", "dump", "strings"])
    ap.add_argument("idx", nargs="*", type=int)
    ap.add_argument("--archive", default=str(DEFAULT_ARCHIVE))
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--min", type=int, default=5)
    ap.add_argument("--out")
    args = ap.parse_args()
    archive = Path(args.archive).read_bytes()
    entries = read_entries(archive)
    if args.cmd == "list":
        cmd_list(entries, args)
    elif args.cmd == "head":
        cmd_head(archive, entries, args)
    elif args.cmd == "strings":
        cmd_strings(archive, entries, args)
    elif args.cmd == "dump":
        cmd_dump(archive, entries, args)


if __name__ == "__main__":
    main()
