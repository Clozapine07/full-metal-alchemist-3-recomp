#!/usr/bin/env python3
"""Build sub_patch.bin from AGT FMAKamiData FMV soft-subtitle sources.

Inputs (under --agt-data, usually tools/ref/AGT/FMAKamiData):
  sub_font16.png          regular 16px-tall 1bpp-style glyph sheet (95 chars x 16 px)
  sub_font16_outline.png  RGBA outline font sheet (same layout, 4-bit intensity)
  subs/MVxx.ass           per-movie subtitle event lists (start/end/style/text)

This mirrors FMAKamiTranslation/format_sub.py exactly (FPS 30000/1001,
frame = round(seconds * FPS) + 2, 4-bit packed 16x8-byte rows, regular vs
outline advances, centered X = max(0, (512 - line_width) // 2)) and emits a
single binary consumed by ps2xRuntime/src/lib/ps2_fmv_sub.cpp.

Binary layout (all little-endian):
  char[8]  "PS2XSUB1"
  u32      version (1)
  u32      file_count
  u32      glyph_count (95)
  u32      reserved (0)
  u8[95*128] regular glyph bitmap (95 glyphs x 16 rows x 8 bytes, hi nibble = even col)
  u8[95]     regular VWF advances
  u8[95*128] outline glyph bitmap
  u8[95]     outline VWF advances
  file_count records:
    u32 name_len; char name[name_len]   (e.g. "MV01.DSI")
    u32 outline_flag
    u32 entry_count
    entry_count * { u32 start_frame; u32 end_frame; u32 pos_x; u32 text_len; char text[text_len] }
"""
from __future__ import annotations

import argparse
import codecs
import re
import struct
from pathlib import Path

from PIL import Image

SCREEN_WIDTH = 512
FPS = 30000 / 1001
SPACE_ADVANCE = 4
VISIBILITY_THRESHOLD = 48
OUTLINE_CORE_THRESHOLD = 128
OUTLINE_PADDING = 1
OUTLINE_FILES = {"MV13"}
GLYPH_COUNT = 95


def generate_font(fontin: Path, outline: bool) -> tuple[bytes, bytes]:
    img = Image.open(fontin)
    img = img.convert("RGBA" if outline else "L")
    glyphs = bytearray()
    vwf = bytearray()
    for char_idx in range(GLYPH_COUNT):
        rows: list[list[int]] = []
        leftmost = 16
        rightmost = -1
        core_left = 16
        core_right = -1
        for row in range(16):
            pix_row: list[int] = []
            for col in range(16):
                x = char_idx * 16 + col
                if outline:
                    r, _g, _b, a = img.getpixel((x, row))
                    if a > VISIBILITY_THRESHOLD:
                        pix_row.append(max(1, r >> 4))
                        if col < leftmost:
                            leftmost = col
                        if col > rightmost:
                            rightmost = col
                        if r > OUTLINE_CORE_THRESHOLD:
                            if col < core_left:
                                core_left = col
                            if col > core_right:
                                core_right = col
                    else:
                        pix_row.append(0)
                else:
                    pixel = img.getpixel((x, row))
                    if pixel > VISIBILITY_THRESHOLD:
                        pix_row.append(pixel >> 4)
                        if col < leftmost:
                            leftmost = col
                        if col > rightmost:
                            rightmost = col
                    else:
                        pix_row.append(0)
            rows.append(pix_row)
        if rightmost < 0:
            advance = SPACE_ADVANCE
            char_bytes = [0] * 128
        else:
            if outline and core_right >= 0:
                advance = (core_right - core_left + 1) + 2 * OUTLINE_PADDING
                shift = max(0, core_left - OUTLINE_PADDING)
            else:
                advance = (rightmost - leftmost + 1) + 1
                shift = leftmost
            char_bytes = []
            for r in rows:
                shifted = r[shift:] + [0] * shift
                for c in range(0, 16, 2):
                    hi = shifted[c] & 0xF
                    lo = shifted[c + 1] & 0xF
                    char_bytes.append((hi << 4) | lo)
        glyphs.extend(char_bytes)
        vwf.append(advance)
    return bytes(glyphs), bytes(vwf)


def parse_ass_time(text: str) -> float:
    h, m, s = text.strip().split(":")
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_ass_events(path: Path) -> list[tuple[float, float, str]]:
    events: list[tuple[float, float, str]] = []
    with codecs.open(path, "r", "utf-8-sig") as f:
        in_events = False
        for raw in f:
            line = raw.strip()
            if line.startswith("[") and line.endswith("]"):
                in_events = line.lower() == "[events]"
                continue
            if not in_events or not line.startswith("Dialogue:"):
                continue
            body = line[len("Dialogue:"):].strip()
            parts = body.split(",", 9)
            if len(parts) < 10:
                continue
            start = parse_ass_time(parts[1])
            end = parse_ass_time(parts[2])
            text = parts[9].strip()
            # strip ASS override blocks {\...} if present
            text = re.sub(r"\{[^}]*\}", "", text).strip()
            text = text.replace("\u2014", "-")
            events.append((start, end, text))
    return events


def build(agt_data: Path) -> tuple[bytes, dict]:
    reg_glyphs, reg_vwf = generate_font(agt_data / "sub_font16.png", False)
    out_glyphs, out_vwf = generate_font(agt_data / "sub_font16_outline.png", True)
    subs_dir = agt_data / "subs"
    ass_files = sorted(subs_dir.glob("*.ass"))
    blob = bytearray()
    blob += b"PS2XSUB1"
    blob += struct.pack("<IIII", 1, len(ass_files), GLYPH_COUNT, 0)
    blob += reg_glyphs
    blob += reg_vwf
    blob += out_glyphs
    blob += out_vwf
    stats = {"files": len(ass_files), "entries": 0, "max_len": 0, "warnings": []}
    for ass_path in ass_files:
        base = ass_path.stem
        outline = base in OUTLINE_FILES
        vwf = out_vwf if outline else reg_vwf
        entries = []
        for start_s, end_s, text in parse_ass_events(ass_path):
            start_f = round(start_s * FPS) + 2
            end_f = round(end_s * FPS) + 2
            line_width = 0
            for ch in text:
                code = ord(ch)
                if 0x20 <= code <= 0x7E:
                    line_width += vwf[code - 0x20]
                else:
                    stats["warnings"].append(f"{base}: missing char {ch!r} in {text!r}")
                    line_width += 8
            pos = max(0, (SCREEN_WIDTH - line_width) // 2)
            if line_width > SCREEN_WIDTH:
                stats["warnings"].append(f"{base}: line too long ({line_width}px): {text}")
            raw = text.encode("ascii", errors="replace")
            stats["max_len"] = max(stats["max_len"], len(raw))
            entries.append((start_f, end_f, pos, raw))
        name = f"{base}.DSI".encode("ascii")
        blob += struct.pack("<I", len(name)) + name
        blob += struct.pack("<II", 1 if outline else 0, len(entries))
        for start_f, end_f, pos, raw in entries:
            blob += struct.pack("<IIII", start_f, end_f, pos, len(raw)) + raw
            stats["entries"] += 1
    return bytes(blob), stats


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--agt-data", required=True, help="AGT FMAKamiData directory")
    parser.add_argument("--out", default=None, help="output path (default: <agt-data>/sub_patch.bin)")
    args = parser.parse_args()
    agt = Path(args.agt_data)
    out = Path(args.out) if args.out else agt / "sub_patch.bin"
    blob, stats = build(agt)
    out.write_bytes(blob)
    print(f"wrote {out} ({len(blob)} bytes): {stats['files']} movie subtitle tables, "
          f"{stats['entries']} timed lines, max text len {stats['max_len']}")
    for w in stats["warnings"][:20]:
        print("  warn:", w)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
