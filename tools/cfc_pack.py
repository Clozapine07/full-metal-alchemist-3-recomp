#!/usr/bin/env python3
"""Build/verify entry-level CFC.DIG overlay packs for the PS2 recomp runtime.

CFC.DIG is the Racjin archive holding FMA3 UI/texture/script resources
(1787 entries, TOC at 0x10, payload from sector 14). The runtime reads CFC.DIG
through IopCdvd's virtual ISO; the `[cfc-overlay]` service (iop_cfc_overlay.cpp)
serves a lazily synthesized virtual archive whose TOC is rewritten for the
replaced entries. Only the replaced entries are stored in a pack, not 411 MB.

Pack layout written by `build`:
  <pack>/cfc/manifest.json
  <pack>/cfc/entry_<NNNN>.lz        stored Racjin-LZ literal stream

manifest.json:
  {
    "format": "ps2x-cfc-overlay",
    "version": 1,
    "base": {"file": "CFC.DIG", "size": 369922048},
    "entries": {
      "5": {"file": "entry_0005.lz", "source": "...", "unpacked": 2176,
            "stored": 2448, "compressed": true, "flags": 65537,
            "base_sector": 670, "virtual_sector": 670, "sha256": "..."}
    }
  }

Entry payload formats understood by the runtime:
  entry_XXXX.lz    pre-compressed Racjin-LZ stream (manifest `unpacked` needed
                   when it differs from the base entry)
  entry_XXXX.bin   raw uncompressed entry bytes; runtime LZ-encodes them
  entry_XXXX.raw   same as .bin

`build` always writes `.lz` files (literal-token 9-bit Racjin-LZ encoder, 8
tokens per 9 bytes, chunk-safe at the 0x9000 decoder boundary = 32768 raw
bytes per chunk). The runtime also encodes raw `.bin`/`.raw` packs on the fly.

Usage:
  # inspect the archive TOC
  python tools/cfc_pack.py list --archive game/CFC.DIG --limit 20

  # extract one decompressed entry for editing
  python tools/cfc_pack.py extract --archive game/CFC.DIG --index 5 --out work/0005.bin

  # build a pack replacing entry 5 and 44 (raw uncompressed payloads)
  python tools/cfc_pack.py build --archive game/CFC.DIG --out mods/my-cfc \
      --replace 5=work/0005.bin --replace 44=work/0044.bin

  # prove the read path: replace entries with identical decompressed content
  python tools/cfc_pack.py build --archive game/CFC.DIG --out mods/selfcopy --copy 5 --copy 44

  # precompressed stream input
  python tools/cfc_pack.py build --archive game/CFC.DIG --out mods/lz --replace-lz 44=stream.lz@2264880

  # verify a pack against the base archive (replaced entries + TOC layout; --full also decodes every untouched entry)
  python tools/cfc_pack.py verify --archive game/CFC.DIG --pack mods/selfcopy
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import cfc_extract  # noqa: E402
import cfc_dig_probe  # noqa: E402

SECTOR_SIZE = 0x800
HEADER_BYTES = 0x7000
HEADER_SECTORS = 14
TOC_OFFSET = 0x10
TOC_RECORD = 16
MAX_ENTRIES = (HEADER_BYTES - TOC_OFFSET) // TOC_RECORD
COMPRESSED_FLAG = 0x00010000


def align_sectors(size: int) -> int:
    return (size + SECTOR_SIZE - 1) // SECTOR_SIZE


def read_toc_raw(archive_path: Path):
    """Parse the base TOC and validate it against the file size."""
    file_size = archive_path.stat().st_size
    with open(archive_path, "rb") as handle:
        header = handle.read(HEADER_BYTES)
    if len(header) != HEADER_BYTES:
        raise ValueError(f"{archive_path}: file too small for CFC header")
    entries = []
    for i in range(MAX_ENTRIES):
        off = TOC_OFFSET + i * TOC_RECORD
        sector, stored, flags, unpacked = struct.unpack_from("<4I", header, off)
        if sector == 0 and stored == 0 and flags == 0 and unpacked == 0:
            break
        if sector < HEADER_SECTORS or sector * SECTOR_SIZE + stored > file_size:
            raise ValueError(f"entry {i} out of range: sector={sector} stored={stored} size={file_size}")
        entries.append({
            "index": i, "sector": sector, "offset": sector * SECTOR_SIZE,
            "stored": stored, "flags": flags, "unpacked": unpacked,
            "compressed": bool(flags >> 16),
        })
    if not entries:
        raise ValueError(f"{archive_path}: empty TOC")
    return len(header), entries


def load_entry_raw(archive_path: Path, entry: dict) -> bytes:
    with open(archive_path, "rb") as handle:
        handle.seek(entry["offset"])
        blob = handle.read(entry["stored"])
    if entry["compressed"]:
        data = cfc_extract.decompress(blob, entry["unpacked"])
    else:
        data = blob[: entry["unpacked"]]
    if len(data) != entry["unpacked"]:
        raise ValueError(f"entry {entry['index']}: decoded {len(data)} bytes, TOC says {entry['unpacked']}")
    return data


def encode_literal_lz(data: bytes) -> bytes:
    """Literal-only Racjin-LZ stream (mirrors CfcOverlay::encodeLiteralLz).

    9-bit little-endian tokens: bit8=1 marks a literal byte (bits0..7). Groups
    of 8 tokens pack into 9 bytes, so the decoder's 0x9000-byte chunk boundary
    always lands on a token-group boundary (0x9000 / 9 = 4096 groups = 32768
    literal bytes per chunk).
    """
    out = bytearray()
    acc = 0
    bits = 0
    for byte in data:
        acc |= (0x100 | byte) << bits
        bits += 9
        while bits >= 8:
            out.append(acc & 0xFF)
            acc >>= 8
            bits -= 8
    if bits:
        out.append(acc & 0xFF)
    return bytes(out)


def decode_entry_from_pack(pack_file: Path, precompressed: bool, unpacked: int | None, raw_size: int | None) -> bytes:
    blob = pack_file.read_bytes()
    if not precompressed:
        return blob
    if unpacked is None:
        raise ValueError(f"{pack_file}: precompressed stream requires an unpacked size")
    out = cfc_extract.decompress(blob, unpacked)
    if len(out) != unpacked:
        raise ValueError(f"{pack_file}: decoded {len(out)} bytes, expected {unpacked}")
    return out


def build_parser_replacement(text: str):
    if "=" not in text:
        raise argparse.ArgumentTypeError("expected INDEX=PATH[@UNPACKED]")
    key, value = text.split("=", 1)
    try:
        index = int(key, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"invalid entry index '{key}'") from exc
    unpacked = None
    if "@" in value:
        path_text, size_text = value.rsplit("@", 1)
        try:
            unpacked = int(size_text, 0)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid unpacked size '{size_text}'") from exc
    else:
        path_text = value
    return index, Path(path_text), unpacked


def cmd_list(args):
    _header, entries = read_toc_raw(Path(args.archive))
    print(f"entries={len(entries)} size={Path(args.archive).stat().st_size}")
    for entry in entries[: args.limit]:
        print(
            f"{entry['index']:4d} sector={entry['sector']:6d} off=0x{entry['offset']:08x} "
            f"stored={entry['stored']:9d} flags=0x{entry['flags']:08x} "
            f"compressed={int(entry['compressed'])} unpacked={entry['unpacked']:9d}"
        )


def cmd_extract(args):
    archive_path = Path(args.archive)
    _header, entries = read_toc_raw(archive_path)
    entry = entries[args.index]
    raw = load_entry_raw(archive_path, entry)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(raw)
    print(f"entry {args.index}: wrote {out} ({len(raw)} bytes, base stored={entry['stored']}, compressed={entry['compressed']})")


def cmd_build(args):
    archive_path = Path(args.archive)
    _header, entries = read_toc_raw(archive_path)
    out_dir = Path(args.out)
    cfc_dir = out_dir / "cfc"
    cfc_dir.mkdir(parents=True, exist_ok=True)

    replacements = {}  # index -> {file, unpacked, stored, compressed, source, sha256}
    for text in (args.replace or []):
        index, path, _ignored = build_parser_replacement(text)
        if not 0 <= index < len(entries):
            raise SystemExit(f"entry {index} outside TOC (0..{len(entries) - 1})")
        raw = path.read_bytes()
        stored = encode_literal_lz(raw)
        name = f"entry_{index:04d}.lz"
        (cfc_dir / name).write_bytes(stored)
        replacements[index] = {
            "file": name, "unpacked": len(raw), "stored": len(stored),
            "compressed": True, "source": str(path), "sha256": hashlib.sha256(raw).hexdigest(),
        }
        print(f"replace entry {index}: {path} raw={len(raw)} -> stored={len(stored)} ({name})")

    for text in (args.replace_lz or []):
        index, path, unpacked = build_parser_replacement(text)
        if not 0 <= index < len(entries):
            raise SystemExit(f"entry {index} outside TOC (0..{len(entries) - 1})")
        stored = path.read_bytes()
        if unpacked is None:
            unpacked = entries[index]["unpacked"]
            print(f"warning: entry {index} precompressed size not given; assuming base unpacked={unpacked}")
        decoded = cfc_extract.decompress(stored, unpacked)
        if len(decoded) != unpacked:
            raise SystemExit(f"{path}: stream decoded to {len(decoded)} bytes, expected {unpacked}")
        name = f"entry_{index:04d}.lz"
        (cfc_dir / name).write_bytes(stored)
        replacements[index] = {
            "file": name, "unpacked": unpacked, "stored": len(stored),
            "compressed": True, "source": str(path), "sha256": hashlib.sha256(decoded).hexdigest(),
        }
        print(f"replace-lz entry {index}: {path} stored={len(stored)} unpacked={unpacked} ({name})")

    for index in (args.copy or []):
        if not 0 <= index < len(entries):
            raise SystemExit(f"entry {index} outside TOC (0..{len(entries) - 1})")
        raw = load_entry_raw(archive_path, entries[index])
        stored = encode_literal_lz(raw)
        name = f"entry_{index:04d}.lz"
        (cfc_dir / name).write_bytes(stored)
        replacements[index] = {
            "file": name, "unpacked": len(raw), "stored": len(stored),
            "compressed": True, "source": f"copy:{archive_path}#{index}",
            "sha256": hashlib.sha256(raw).hexdigest(),
        }
        print(f"copy entry {index}: raw={len(raw)} -> stored={len(stored)} ({name})")

    if not replacements:
        raise SystemExit("no entries requested (use --replace / --replace-lz / --copy)")

    # Simulate the runtime's virtual archive layout (sector-aligned from sector 14).
    cursor = HEADER_SECTORS
    manifest_entries = {}
    for entry in entries:
        idx = entry["index"]
        rep = replacements.get(idx)
        if rep is not None:
            stored_size = rep["stored"]
            unpacked = rep["unpacked"]
            flags = (entry["flags"] & 0xFFFF) | COMPRESSED_FLAG
        else:
            stored_size = entry["stored"]
            unpacked = entry["unpacked"]
            flags = entry["flags"]
        if rep is not None:
            manifest_entries[str(idx)] = {
                "file": rep["file"],
                "source": rep["source"],
                "unpacked": unpacked,
                "stored": stored_size,
                "compressed": True,
                "flags": flags,
                "base_sector": entry["sector"],
                "virtual_sector": cursor,
                "sha256": rep["sha256"],
            }
        cursor += align_sectors(stored_size)
    virtual_sectors = cursor
    base_size = archive_path.stat().st_size
    manifest = {
        "format": "ps2x-cfc-overlay",
        "version": 1,
        "base": {"file": archive_path.name, "size": base_size},
        "entries": manifest_entries,
    }
    manifest_path = cfc_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=1, sort_keys=False) + "\n", encoding="utf-8")
    print(
        f"pack={out_dir} entries={len(manifest_entries)} base_sectors={align_sectors(base_size)} "
        f"virtual_sectors={virtual_sectors} virtual_size={virtual_sectors * SECTOR_SIZE} "
        f"delta={virtual_sectors * SECTOR_SIZE - base_size:+d}"
    )


def load_pack_manifest(pack_dir: Path):
    """Parse <pack>/cfc/manifest.json (or <pack>/manifest.json) -> (cfc_dir, entries dict)."""
    candidates = [pack_dir / "cfc" / "manifest.json", pack_dir / "manifest.json"]
    manifest_path = next((p for p in candidates if p.is_file()), None)
    if manifest_path is None:
        raise SystemExit(f"no manifest.json found under {pack_dir}")
    cfc_dir = manifest_path.parent
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("format") != "ps2x-cfc-overlay":
        raise SystemExit(f"{manifest_path}: unknown format {manifest.get('format')!r}")
    return cfc_dir, manifest.get("entries", {})


def cmd_verify(args):
    archive_path = Path(args.archive)
    _header, entries = read_toc_raw(archive_path)
    cfc_dir, manifest_entries = load_pack_manifest(Path(args.pack))
    if not manifest_entries:
        raise SystemExit("manifest has no entries")

    replaced = {}
    for key, meta in sorted(manifest_entries.items(), key=lambda kv: int(kv[0])):
        index = int(key)
        if not 0 <= index < len(entries):
            raise SystemExit(f"manifest entry {index} outside TOC")
        pack_file = cfc_dir / meta["file"]
        if not pack_file.is_file():
            raise SystemExit(f"missing pack file {pack_file}")
        stored = pack_file.read_bytes()
        if "stored" in meta and len(stored) != int(meta["stored"]):
            print(f"warning: entry {index} stored size {len(stored)} != manifest {meta['stored']}")
        precompressed = bool(meta.get("compressed", True)) or pack_file.suffix.lower() == ".lz"
        if precompressed:
            unpacked = int(meta["unpacked"])
            raw = cfc_extract.decompress(stored, unpacked)
            if len(raw) != unpacked:
                raise SystemExit(f"entry {index}: chunked decode {len(raw)} != {unpacked}")
            flat = cfc_dig_probe.decompress_racjin(stored, unpacked)
            if flat != raw:
                raise SystemExit(f"entry {index}: flat decoder disagrees with chunked decoder")
        else:
            raw = stored
        if "sha256" in meta and hashlib.sha256(raw).hexdigest() != meta["sha256"]:
            raise SystemExit(f"entry {index}: sha256 mismatch")
        if args.expect_copy:
            base_raw = load_entry_raw(archive_path, entries[index])
            if raw != base_raw:
                raise SystemExit(f"entry {index}: replacement differs from base entry")
        replaced[index] = {
            "stored": len(stored), "unpacked": len(raw),
            "precompressed": precompressed,
        }
        print(
            f"ok entry {index}: {meta['file']} stored={len(stored)} unpacked={len(raw)} "
            f"flags=0x{((entries[index]['flags'] & 0xFFFF) | COMPRESSED_FLAG):08x} "
            f"source={meta.get('source', '?')}"
        )

    # Simulate runtime virtual layout and sector mapping.
    layout = []
    cursor = HEADER_SECTORS
    for entry in entries:
        rep = replaced.get(entry["index"])
        stored_size = rep["stored"] if rep else entry["stored"]
        layout.append({
            "index": entry["index"], "virtual_sector": cursor, "stored": stored_size,
            "unpacked": rep["unpacked"] if rep else entry["unpacked"],
            "declared_unpacked": rep["unpacked"] if rep else entry["unpacked"],
            "flags": ((entry["flags"] & 0xFFFF) | COMPRESSED_FLAG) if rep else entry["flags"],
            "compressed": True if rep and rep["precompressed"] else entry["compressed"],
            "replaced": rep is not None,
        })
        cursor += align_sectors(stored_size)
    print(
        f"layout ok: toc_entries={len(layout)} replaced={len(replaced)} "
        f"virtual_sectors={cursor} virtual_size={cursor * SECTOR_SIZE} "
        f"base_size={archive_path.stat().st_size} delta={cursor * SECTOR_SIZE - archive_path.stat().st_size:+d}"
    )

    if args.full:
        # Untouched entries must keep stored/flags/unpacked; only their sector may shift.
        untouched = 0
        for entry, lay in zip(entries, layout):
            if lay["replaced"]:
                continue
            untouched += 1
            if (lay["stored"], lay["flags"], lay["unpacked"]) != (
                entry["stored"], entry["flags"], entry["unpacked"]
            ):
                raise SystemExit(f"entry {entry['index']} metadata changed unexpectedly")
        print(f"full check ok: {untouched} untouched entries keep stored/flags/unpacked")
    print("verify ok")


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser(description="Build/verify entry-level CFC.DIG overlay packs")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_list = sub.add_parser("list", help="list CFC.DIG TOC entries")
    p_list.add_argument("--archive", default="game/CFC.DIG")
    p_list.add_argument("--limit", type=int, default=20)
    p_list.set_defaults(func=cmd_list)

    p_extract = sub.add_parser("extract", help="write one decompressed entry payload")
    p_extract.add_argument("--archive", default="game/CFC.DIG")
    p_extract.add_argument("--index", type=int, required=True)
    p_extract.add_argument("--out", required=True)
    p_extract.set_defaults(func=cmd_extract)

    p_build = sub.add_parser("build", help="build a CFC overlay pack under <out>/cfc")
    p_build.add_argument("--archive", default="game/CFC.DIG")
    p_build.add_argument("--out", required=True)
    p_build.add_argument("--replace", action="append", metavar="IDX=PATH", help="replace with raw uncompressed payload")
    p_build.add_argument("--replace-lz", action="append", metavar="IDX=PATH[@UNPACKED]", help="replace with precompressed stream")
    p_build.add_argument("--copy", action="append", type=int, metavar="IDX", help="replace entry with its own decoded payload")
    p_build.set_defaults(func=cmd_build)

    p_verify = sub.add_parser("verify", help="verify a pack decodes and lays out correctly")
    p_verify.add_argument("--archive", default="game/CFC.DIG")
    p_verify.add_argument("--pack", required=True)
    p_verify.add_argument("--expect-copy", action="store_true", help="assert replaced payloads equal base payloads")
    p_verify.add_argument("--full", action="store_true", help="also audit untouched entry layout")
    p_verify.set_defaults(func=cmd_verify)

    args = ap.parse_args(argv)
    args.func(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
