"""Build runtime font atlas images from AGT work_TEX PNG pages.

AGT's English patch edits the game's .tex pages (0000_005 = primary font atlas,
0000_006 = button-glyph strip) so the fullwidth Latin glyphs are left-aligned
and sized for the variable-width layout.  The recompiled game reads the
original CFC.DIG pages, so the runtime overlay copies a repacked .tex section
over the loaded font resource in guest memory when PS2X_TEXT_PATCH is enabled.

Usage:
  python tools/translation_build_font.py --agt-data tools/ref/AGT/FMAKamiData \
      --archive game/CFC.DIG --out-dir tools/ref/AGT/FMAKamiData

Outputs (same byte size as the original section payload):
  font_0000_005.tex   (CFC entry 0 section 5, 18 pages)
  font_0000_006.tex   (CFC entry 0 section 6, 1 page) if work_TEX has pages

Decoding/repacking mirrors AGTTeam/FMAKamiTranslation/format_tex.py (MIT):
4bpp P6T4 swizzle, 16-colour RGBA palette, palette-indexed pixels.
"""
from __future__ import annotations

import argparse
import math
import struct
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    print("Pillow is required (pip install pillow)", file=sys.stderr)
    raise


def load_dig_section(archive_path: Path, entry_idx: int, section_idx: int) -> bytes:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import translation_build_map as bm
    archive = archive_path.read_bytes()
    entries = bm.read_dig_entries(archive)
    data = bm.load_dig_entry(archive, entries[entry_idx])
    _idx, size, off, _const = struct.unpack_from("<IIII", data, section_idx * 16)
    return data[off:off + size]


def coord4(x: int, y: int, w: int, h: int) -> int:
    page_x = x & (~0x7F)
    page_y = y & (~0x7F)
    pages_horz = (w + 127) // 128
    pages_vert = (h + 127) // 128
    page_number = (page_y // 128) * pages_horz + (page_x // 128)
    page32_y = (page_number // pages_vert) * 32
    page32_x = (page_number % pages_vert) * 64
    page_location = page32_y * h * 2 + page32_x * 4
    loc_x = x & 0x7F
    loc_y = y & 0x7F
    block_location = ((loc_x & (~0x1F)) >> 1) * h + (loc_y & (~0xF)) * 2
    swap_selector = (((y + 2) >> 2) & 0x1) * 4
    pos_y = (((y & (~3)) >> 1) + (y & 1)) & 0x7
    column_location = pos_y * h * 2 + ((x + swap_selector) & 0x7) * 4
    byte_num = (x >> 3) & 3
    return page_location + block_location + column_location + byte_num


def swizzle_p6t4(pixels, w: int, h: int, size: int) -> bytearray:
    out = bytearray(size)
    for y in range(h):
        for x in range(w):
            index = y * w + x
            coord = coord4(x, y, w, h)
            color = pixels[index]
            out[coord] |= ((color & 0xFF) & 0xF) << (((y >> 1) & 0x01) * 4)
    return out


def swizzle8(pixels, w: int, h: int, default=0) -> list:
    out = [default] * len(pixels)
    length = len(pixels)
    for index in range(w * h):
        x = index % w
        y = index // w
        block_location = (y & ~0xF) * w + (x & ~0xF) * 2
        swap_selector = (((y + 2) >> 2) & 0x1) * 4
        position_y = (((y & ~3) >> 1) + (y & 1)) & 0x7
        column_location = position_y * w * 2 + ((x + swap_selector) & 0x7) * 4
        byte_number = ((y >> 1) & 1) + ((x >> 2) & 2)
        coord = block_location + column_location + byte_number
        if coord < length:
            out[coord] = pixels[index]
    return out


def unswizzle_palette(swizzled) -> list:
    out = [0] * 256
    j = 0
    for i in range(0, 256, 32):
        out[i:i + 8] = swizzled[j:j + 8]
        out[i + 16:i + 24] = swizzled[j + 8:j + 16]
        out[i + 8:i + 16] = swizzled[j + 16:j + 24]
        out[i + 24:i + 32] = swizzled[j + 24:j + 32]
        j += 32
    return out


def color_distance(c1, c2, checkalpha: bool) -> float:
    s = (c1[0] - c2[0]) ** 2 + (c1[1] - c2[1]) ** 2 + (c1[2] - c2[2]) ** 2
    if checkalpha:
        s += (c1[3] - c2[3]) ** 2
    return math.sqrt(s)


def palette_index(palette, color, checkalpha: bool = True) -> int:
    if color[3] == 0:
        return 0
    zero_alpha = -1
    for i, p in enumerate(palette):
        if p[0] == color[0] and p[1] == color[1] and p[2] == color[2] and (not checkalpha or p[3] == color[3]):
            return i
        if checkalpha and p[3] == 0:
            zero_alpha = i
    if palette[0][0] == color[0] and palette[0][1] == color[1] and palette[0][2] == color[2] and (not checkalpha or palette[0][3] == color[3]):
        return 0
    if checkalpha and color[3] == 0 and zero_alpha != -1:
        return zero_alpha
    best_d = 0xFFFFFFFF
    best_i = 0
    for i in range(1, len(palette)):
        d = color_distance(color, palette[i], checkalpha)
        if d < best_d:
            best_d = d
            best_i = i
    return best_i


def read_tex(tex: bytes):
    texnum, pointernum = struct.unpack_from("<II", tex, 0)
    headersize = 0x10 + texnum * 0x50 + texnum * 0x14
    base = 0x10 + texnum * 0x50
    totsize = len(tex)
    textures = []
    for i in range(texnum):
        rec = struct.unpack_from("<HHHHHBBHHHH", tex, base + i * 0x14)
        textures.append({
            "data": rec[0], "clut": rec[4], "width": rec[9], "height": rec[10],
        })
    ptrs = []
    for i in range(pointernum):
        _unk1, off, w, h, h2, _unk2 = struct.unpack_from("<IIHHHH", tex, headersize + i * 0x10)
        ptrs.append({"offset": off + i * 0x10, "width": w, "height": h, "height2": h2})
    for i, p in enumerate(ptrs):
        if i == pointernum - 1:
            p["size"] = totsize - headersize - p["offset"]
        else:
            p["size"] = ptrs[i + 1]["offset"] - p["offset"]
        p["bpp"] = 4 if p["size"] <= 64 else (8 if p["size"] <= 1024 else 0)
    return headersize, textures, ptrs


def build_font_tex(archive_path: Path, entry_idx: int, section_idx: int,
                   work_folder: Path, base_name: str):
    tex = bytearray(load_dig_section(archive_path, entry_idx, section_idx))
    headersize, textures, ptrs = read_tex(tex)
    pages = 0
    for texi, texture in enumerate(textures):
        png = work_folder / f"{base_name}_{texi:02d}.png"
        if not png.is_file():
            continue
        texptr = ptrs[texture["data"]]
        pal = []
        clutptr = None
        if texture["clut"] != 0xFFFF:
            clutptr = ptrs[texture["clut"]]
            start = headersize + clutptr["offset"]
            for k in range(clutptr["size"] // 4):
                r, g, b, a = tex[start + k * 4:start + k * 4 + 4]
                if a <= 128:
                    a = min(255, int((a * 255) / 128))
                pal.append((r, g, b, a))
            if len(pal) == 256:
                # 8bpp CSM1 palette swizzle: swap the middle 8 colours of each 32-colour block.
                pal = unswizzle_palette(pal)
            if clutptr["bpp"] == 4:
                width = math.ceil(texture["width"] / 0x80) * 0x80
                height = math.ceil(texture["height"] / 0x80) * 0x80
            else:
                width = math.ceil(texture["width"] / 8) * 8
                height = math.ceil(texture["height"] / 8) * 8
        else:
            width = math.ceil(texture["width"] / 0x80) * 0x80
            height = math.ceil(texture["height"] / 0x80) * 0x80
        if not pal:
            # 32-bit direct texture: copy RGBA bytes
            img = Image.open(png).convert("RGBA")
            out = bytearray()
            for i in range(height):
                for j in range(width):
                    out += bytes(img.getpixel((j, i)))
            start = headersize + texptr["offset"]
            tex[start:start + len(out)] = out
            pages += 1
            continue
        img = Image.open(png).convert("RGBA")
        px = img.load()
        colors = [0] * (width * height)
        x = 0
        for i in range(height):
            for j in range(width):
                colors[x] = palette_index(pal, px[j, i], checkalpha=True)
                x += 1
        if clutptr["bpp"] == 8:
            swizzled = swizzle8(colors, width, height)
            data = bytes(v & 0xFF for v in swizzled)
            if len(data) > texptr["size"]:
                raise RuntimeError(f"{png}: 8bpp data {len(data)} exceeds slot {texptr['size']}")
            start = headersize + texptr["offset"]
            tex[start:start + len(data)] = data
            pages += 1
            continue
        data = swizzle_p6t4(colors, width, height, texptr["size"])
        start = headersize + texptr["offset"]
        tex[start:start + len(data)] = data
        pages += 1
    return bytes(tex), pages


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agt-data", required=True, type=Path)
    ap.add_argument("--archive", default="game/CFC.DIG", type=Path)
    ap.add_argument("--out-dir", type=Path, default=None)
    args = ap.parse_args()
    work = args.agt_data / "work_TEX"
    out_dir = args.out_dir or args.agt_data
    out_dir.mkdir(parents=True, exist_ok=True)
    for base, entry_idx, sec_idx in (("0000_005", 0, 5), ("0000_006", 0, 6)):
        if not any(work.glob(f"{base}_*.png")):
            continue
        try:
            data, pages = build_font_tex(args.archive, entry_idx, sec_idx, work, base)
        except RuntimeError as exc:
            print(f"skipping {base}: {exc}")
            continue
        out = out_dir / f"font_{base}.tex"
        out.write_bytes(data)
        print(f"wrote {out} ({len(data)} bytes, {pages} pages)")


if __name__ == "__main__":
    main()
