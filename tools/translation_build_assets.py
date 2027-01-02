"""Build an overlaid CFC.DIG (translation pack) from AGT FMAKamiData assets.

The runtime already serves disc files through the IOP mod-pack overlay
(PS2X_MOD_DIR=<pack>).  This tool repacks every AGT-edited texture
(work_TEX/*.png) and every replace_DIG file into a copy of CFC.DIG that keeps
unchanged entries byte-identical and re-encodes modified entries as valid
Racjin-LZ streams (literal tokens only, chunked at 0x9000 bytes / 32768
tokens) so the game's normal compressed-read worker loads them.  The result is
one file, <out-dir>/CFC.DIG, which the runtime overlays in place of the
original archive (PS2X_MOD_DIR=<out-dir>).

Asset mapping (mirrors AGTTeam/FMAKamiTranslation format_tex.py / format_dig.py):
  work_TEX/0000_005_00.png         -> CFC entry 0 section 5 (.tex) texture 0
  work_TEX/0009_000/001_06.png     -> CFC entry 9 section 0 (.arc) member 1
                                      (.tex) texture 6
  replace_DIG/0021_000/001.tex     -> CFC entry 21 section 0 (.arc) member 1
  replace_DIG/0217_003/003.arc     -> CFC entry 217 section 3 (.arc) member 3

Texture repacking supports 32bpp direct, 4bpp P6T4 and 8bpp P8T8/CSM1 CLUT
(the button strip 0000_006 is 8bpp).

Usage:
  python tools/translation_build_assets.py \
      --agt-data tools/ref/AGT/FMAKamiData \
      --archive game/CFC.DIG \
      --out-dir tools/ref/AGT/FMAKamiData/overlay_pack

Then run with:
  PS2X_MOD_DIR=<abs path to overlay_pack>
  PS2X_TEXT_PATCH=<abs path to FMAKamiData>   (for VWF text override)
"""
from __future__ import annotations

import argparse
import math
import mmap
import re
import struct
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:  # pragma: no cover
    print("Pillow is required (pip install pillow)", file=sys.stderr)
    raise

sys.path.insert(0, str(Path(__file__).resolve().parent))
import translation_build_map as bm  # noqa: E402

SECTOR_SIZE = 0x800
HEADER_SIZE = 0x7000

# ---- PS2 GS swizzle helpers (hacktools/ps2.py, MIT) ----

GS_BLOCK4 = [
    0, 2, 8, 10, 1, 3, 9, 11, 4, 6, 12, 14, 5, 7, 13, 15,
    16, 18, 24, 26, 17, 19, 25, 27, 20, 22, 28, 30, 21, 23, 29, 31,
]


def coord8(x: int, y: int, w: int, h: int) -> int:
    block_location = (y & ~0xF) * w + (x & ~0xF) * 2
    swap_selector = (((y + 2) >> 2) & 0x1) * 4
    position_y = (((y & ~3) >> 1) + (y & 1)) & 0x7
    column_location = position_y * w * 2 + ((x + swap_selector) & 0x7) * 4
    byte_number = ((y >> 1) & 1) + ((x >> 2) & 2)
    return block_location + column_location + byte_number


def swizzle8(pixels, w: int, h: int, default=0) -> list:
    out = [default] * len(pixels)
    length = len(pixels)
    for index in range(w * h):
        coord = coord8(index % w, index // w, w, h)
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


def coord4(x: int, y: int, w: int, h: int) -> int:
    page_x = x & ~0x7F
    page_y = y & ~0x7F
    pages_horz = (w + 127) // 128
    pages_vert = (h + 127) // 128
    page_number = (page_y // 128) * pages_horz + (page_x // 128)
    page32_y = (page_number // pages_vert) * 32
    page32_x = (page_number % pages_vert) * 64
    page_location = page32_y * h * 2 + page32_x * 4
    loc_x = x & 0x7F
    loc_y = y & 0x7F
    block_location = ((loc_x & ~0x1F) >> 1) * h + (loc_y & ~0xF) * 2
    swap_selector = (((y + 2) >> 2) & 0x1) * 4
    pos_y = (((y & ~3) >> 1) + (y & 1)) & 0x7
    column_location = pos_y * h * 2 + ((x + swap_selector) & 0x7) * 4
    byte_num = (x >> 3) & 3
    return page_location + block_location + column_location + byte_num


def swizzle_p6t4(pixels, w: int, h: int, size: int) -> bytearray:
    out = bytearray(size)
    for y in range(h):
        for x in range(w):
            coord = coord4(x, y, w, h)
            color = pixels[y * w + x]
            out[coord] |= ((color & 0xFF) & 0xF) << (((y >> 1) & 0x01) * 4)
    return out


def color_distance(c1, c2) -> float:
    return math.sqrt(sum((c1[k] - c2[k]) ** 2 for k in range(4)))


def palette_index(palette, color) -> int:
    if color[3] == 0:
        return 0
    zero_alpha = -1
    for i, p in enumerate(palette):
        if p[0] == color[0] and p[1] == color[1] and p[2] == color[2] and p[3] == color[3]:
            return i
        if p[3] == 0:
            zero_alpha = i
    if palette[0][0] == color[0] and palette[0][1] == color[1] and palette[0][2] == color[2] and palette[0][3] == color[3]:
        return 0
    if color[3] == 0 and zero_alpha != -1:
        return zero_alpha
    best_d = 0xFFFFFFFF
    best_i = 0
    for i in range(1, len(palette)):
        d = color_distance(color, palette[i])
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


def repack_tex(tex: bytes, pngs: dict[int, Path]) -> bytes:
    tex = bytearray(tex)
    headersize, textures, ptrs = read_tex(tex)
    repacked = 0
    for texi, png in sorted(pngs.items()):
        if texi >= len(textures):
            raise RuntimeError(f"texture index {texi} out of range ({len(textures)}) for {png}")
        texture = textures[texi]
        width = texture["width"]
        height = texture["height"]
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
                pal = unswizzle_palette(pal)
            if clutptr["bpp"] == 4:
                width = math.ceil(width / 0x80) * 0x80
                height = math.ceil(height / 0x80) * 0x80
            else:
                width = math.ceil(width / 8) * 8
                height = math.ceil(height / 8) * 8
        img = Image.open(png).convert("RGBA")
        if img.width < width or img.height < height:
            raise RuntimeError(f"{png}: image {img.width}x{img.height} smaller than {width}x{height}")
        px = img.load()
        start = headersize + texptr["offset"]
        if not pal:
            out = bytearray()
            for i in range(height):
                for j in range(width):
                    out += bytes(px[j, i])
            tex[start:start + len(out)] = out
        else:
            colors = [0] * (width * height)
            for i in range(height):
                for j in range(width):
                    colors[i * width + j] = palette_index(pal, px[j, i])
            if clutptr["bpp"] == 8:
                sw = swizzle8(colors, width, height)
                data = bytes(v & 0xFF for v in sw)
                if len(data) != width * height:
                    raise RuntimeError(f"{png}: 8bpp size mismatch {len(data)} != {width * height}")
                if len(data) > texptr["size"]:
                    raise RuntimeError(f"{png}: 8bpp data {len(data)} exceeds slot {texptr['size']}")
                tex[start:start + len(data)] = data
            else:
                data = swizzle_p6t4(colors, width, height, texptr["size"])
                tex[start:start + len(data)] = data
        repacked += 1
    return bytes(tex)


# ---- nested .arc / CFC entry repacking ----

def parse_arc(data: bytes):
    if len(data) < 4:
        raise RuntimeError("arc too small")
    filenum = struct.unpack_from("<I", data, 0)[0]
    if filenum <= 0 or filenum >= 0x50 or 4 + filenum * 8 > len(data):
        raise RuntimeError(f"bad arc header (filenum={filenum})")
    members = []
    for k in range(filenum):
        off, sz = struct.unpack_from("<II", data, 4 + k * 8)
        if off == 0 and sz == 0:
            members.append(None)
        elif sz == 0 or off + sz > len(data):
            members.append(b"")
        else:
            members.append(data[off:off + sz])
    return filenum, members


def repack_arc(orig: bytes, edits: dict) -> bytes:
    """edits maps member index -> replacement bytes or nested edit dict."""
    filenum, members = parse_arc(orig)
    out_members = []
    for k in range(filenum):
        orig_member = members[k]
        edit = edits.get(k)
        if edit is None:
            out_members.append(orig_member)
        elif isinstance(edit, dict):
            if orig_member is None:
                raise RuntimeError(f"arc member {k} missing for nested edit")
            out_members.append(repack_arc(orig_member, edit))
        elif isinstance(edit, tuple) and edit[0] == "tex":
            if orig_member is None:
                raise RuntimeError(f"arc member {k} missing for tex edit")
            out_members.append(repack_tex(orig_member, edit[1]))
        else:
            out_members.append(edit)
    out = bytearray()
    out += struct.pack("<I", filenum)
    table_off = 4
    header_end = 4 + filenum * 8
    out += b"\x00" * (filenum * 8)
    if len(out) % 0x10:
        out += b"\x00" * (0x10 - (len(out) % 0x10))
    for k in range(filenum):
        member = out_members[k]
        if member is None:
            struct.pack_into("<II", out, table_off + k * 8, 0, 0)
            continue
        if len(member) == 0:
            struct.pack_into("<II", out, table_off + k * 8, len(out), 0)
            continue
        offset = len(out)
        out += member
        struct.pack_into("<II", out, table_off + k * 8, offset, len(member))
        if len(out) % 0x10:
            out += b"\x00" * (0x10 - (len(out) % 0x10))
    return bytes(out)


def parse_cfc_entry(data: bytes, section_count: int):
    sections = []
    for j in range(section_count):
        if (j + 1) * 16 > len(data):
            raise RuntimeError("entry section table truncated")
        idx, size, off, const = struct.unpack_from("<IIII", data, j * 16)
        if off + size > len(data):
            raise RuntimeError(f"entry section {j} out of range")
        sections.append({"idx": idx, "const": const, "data": data[off:off + size]})
    return sections


def repack_cfc_entry(orig: bytes, section_count: int, edits: dict) -> bytes:
    """edits maps section index -> replacement bytes or nested dict / tex edit tuple."""
    sections = parse_cfc_entry(orig, section_count)
    out_sections = []
    for j, sec in enumerate(sections):
        edit = edits.get(j)
        if edit is None:
            out_sections.append((sec["idx"], sec["data"]))
        elif isinstance(edit, dict):
            out_sections.append((sec["idx"], repack_arc(sec["data"], edit)))
        elif isinstance(edit, tuple) and edit[0] == "tex":
            out_sections.append((sec["idx"], repack_tex(sec["data"], edit[1])))
        else:
            out_sections.append((sec["idx"], edit))
    header = bytearray(len(sections) * 16)
    out = bytearray()
    offset = len(header)
    for j, (idx, data) in enumerate(out_sections):
        struct.pack_into("<IIII", header, j * 16, idx, len(data), offset, 0)
        out += data
        if len(out) % 0x10:
            out += b"\x00" * (0x10 - (len(out) % 0x10))
        offset = len(header) + len(out)
    return bytes(header + out)


# ---- edit tree construction ----

def ensure_tree(root: dict, keys):
    node = root
    for key in keys[:-1]:
        child = node.get(key)
        if child is None:
            child = {}
            node[key] = child
        elif not isinstance(child, dict):
            raise RuntimeError(f"edit conflict at {keys}")
        node = child
    return node


def build_edits(agt_data: Path):
    work = agt_data / "work_TEX"
    replace = agt_data / "replace_DIG"
    # entry_edits[entry_idx][section_idx] = nested dict or ("tex", {texi: png})
    entry_edits: dict[int, dict] = {}
    work_files = 0
    replace_files = 0

    def add_tex_edit(entry_idx: int, sec_idx: int, texi: int, png: Path, nested: list[int]):
        e = entry_edits.setdefault(entry_idx, {})
        if nested:
            node = ensure_tree(e, [sec_idx] + nested)
            target = node.get(nested[-1])
            if target is None:
                target = ("tex", {})
                node[nested[-1]] = target
            if not (isinstance(target, tuple) and target[0] == "tex"):
                raise RuntimeError(f"tex edit conflicts with other edit for entry {entry_idx} section {sec_idx} {nested}")
            target[1][texi] = png
        else:
            target = e.get(sec_idx)
            if target is None:
                target = ("tex", {})
                e[sec_idx] = target
            if not (isinstance(target, tuple) and target[0] == "tex"):
                raise RuntimeError(f"tex edit conflicts for entry {entry_idx} section {sec_idx}")
            target[1][texi] = png

    # work_TEX: flat NNNN_SSS_TT.png or nested NNNN_SSS/KKK_TT.png (deeper dirs supported)
    if work.is_dir():
        for png in sorted(work.rglob("*.png")):
            rel = png.relative_to(work).as_posix()
            parts = rel.split("/")
            if len(parts) == 1:
                m = re.fullmatch(r"(\d{4})_(\d{3})_(\d{2})\.png", parts[0])
                if not m:
                    raise RuntimeError(f"unrecognized work_TEX file {rel}")
                entry_idx, sec_idx, texi = int(m.group(1)), int(m.group(2)), int(m.group(3))
                add_tex_edit(entry_idx, sec_idx, texi, png, [])
            else:
                top = parts[0]
                m = re.fullmatch(r"(\d{4})_(\d{3})", top)
                if not m:
                    raise RuntimeError(f"unrecognized work_TEX directory {rel}")
                entry_idx, sec_idx = int(m.group(1)), int(m.group(2))
                leaf = parts[-1]
                m2 = re.fullmatch(r"(\d{3})_(\d{2})\.png", leaf)
                if not m2:
                    raise RuntimeError(f"unrecognized work_TEX nested file {rel}")
                member_idx, texi = int(m2.group(1)), int(m2.group(2))
                nested = [int(d) for d in parts[1:-1]] + [member_idx]
                add_tex_edit(entry_idx, sec_idx, texi, png, nested)
            work_files += 1

    # replace_DIG: NNNN_SSS/KKK.ext (or deeper) full file replacements
    if replace.is_dir():
        for f in sorted(replace.rglob("*")):
            if not f.is_file():
                continue
            rel = f.relative_to(replace).as_posix()
            parts = rel.split("/")
            if len(parts) == 1:
                m = re.fullmatch(r"(\d{4})_(\d{3})\.\w+", parts[0])
                if not m:
                    raise RuntimeError(f"unrecognized replace_DIG file {rel}")
                entry_idx, sec_idx = int(m.group(1)), int(m.group(2))
                entry_edits.setdefault(entry_idx, {})[sec_idx] = f.read_bytes()
            else:
                m = re.fullmatch(r"(\d{4})_(\d{3})", parts[0])
                if not m:
                    raise RuntimeError(f"unrecognized replace_DIG path {rel}")
                entry_idx, sec_idx = int(m.group(1)), int(m.group(2))
                nested = []
                for comp in parts[1:]:
                    mm = re.fullmatch(r"(\d{3})(?:\.\w+)?", comp)
                    if not mm:
                        raise RuntimeError(f"unrecognized replace_DIG component {rel}")
                    nested.append(int(mm.group(1)))
                e = entry_edits.setdefault(entry_idx, {})
                if len(nested) == 1:
                    if sec_idx in e and isinstance(e[sec_idx], dict) and "tex" not in str(e[sec_idx]):
                        # leaf replacement under existing nested tree root
                        pass
                    # store leaf at section level as tree keyed by member idx
                    if not isinstance(e.get(sec_idx), dict):
                        e[sec_idx] = {}
                    e[sec_idx][nested[0]] = f.read_bytes()
                else:
                    node = ensure_tree(e, [sec_idx] + nested[:-1])
                    node[nested[-1]] = f.read_bytes()
            replace_files += 1
    return entry_edits, work_files, replace_files


def encode_racjin_literals(data: bytes) -> bytes:
    """Encode data as a valid Racjin-LZ stream using literal tokens only.

    The game's compressed-read worker feeds stored data in 0x9000-byte chunks
    and restarts the 9-bit bit position per chunk.  0x9000 bytes hold exactly
    32768 9-bit tokens (32768 * 9 / 8 = 0x9000), so each 32768-byte input
    chunk encodes independently: token = 0x100 | byte, LSB-first 9-bit packing.
    The decoder's literal path ignores the context table, so this round-trips
    any entry payload while keeping the original compressed-flag read path.
    """
    out = bytearray()
    chunk_size = 32768
    for base in range(0, len(data), chunk_size):
        chunk = data[base:base + chunk_size]
        buf = bytearray(0x9000)
        for k, value in enumerate(chunk):
            token = 0x100 | value
            bit = k * 9
            byte_index = bit >> 3
            shift = bit & 7
            packed = token << shift
            buf[byte_index] |= packed & 0xFF
            buf[byte_index + 1] |= (packed >> 8) & 0xFF
        out += buf
    return bytes(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agt-data", required=True, type=Path)
    ap.add_argument("--archive", default="game/CFC.DIG", type=Path)
    ap.add_argument("--out-dir", required=True, type=Path)
    args = ap.parse_args()

    entry_edits, work_files, replace_files = build_edits(args.agt_data)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_path = args.out_dir / "CFC.DIG"

    with open(args.archive, "rb") as f:
        archive = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        header = bytes(archive[:HEADER_SIZE])
        entries = bm.read_dig_entries(header)
        print(f"CFC.DIG: {len(entries)} entries; edits: {work_files} work_TEX png, "
              f"{replace_files} replace_DIG files across {len(entry_edits)} entries")
        header_out = bytearray(header)
        total_out = 0
        changed = 0
        with open(out_path, "wb") as out:
            out.write(header_out)
            offset = HEADER_SIZE
            for i, entry in enumerate(entries):
                orig_off = entry["sector"] * SECTOR_SIZE
                if i in entry_edits:
                    orig = bm.load_dig_entry(archive, entry)
                    try:
                        new_raw = repack_cfc_entry(orig, entry["sections"], entry_edits[i])
                    except Exception as exc:
                        raise RuntimeError(f"entry {i}: {exc}") from exc
                    payload = encode_racjin_literals(new_raw)
                    stored = len(payload)
                    unpacked = len(new_raw)
                    flags = (1 << 16) | entry["sections"]  # compressed flag + section count
                    changed += 1
                    out.write(payload)
                    if len(payload) % SECTOR_SIZE:
                        out.write(b"\x00" * (SECTOR_SIZE - (len(payload) % SECTOR_SIZE)))
                else:
                    payload = archive[orig_off:orig_off + entry["comp_size"]]
                    stored = entry["comp_size"]
                    unpacked = entry["decomp_size"]
                    flags = (entry["flag"] << 16) | entry["sections"]
                    out.write(payload)
                    if len(payload) % SECTOR_SIZE:
                        out.write(b"\x00" * (SECTOR_SIZE - (len(payload) % SECTOR_SIZE)))
                struct.pack_into("<IIII", header_out, 0x10 + i * 16,
                                 offset // SECTOR_SIZE, stored, flags, unpacked)
                offset = out.tell()
                total_out = offset
            out.seek(0)
            out.write(header_out)
        archive.close()
    print(f"wrote {out_path} ({total_out} bytes, {changed} modified entries, "
          f"{total_out - 0x7000} payload bytes)")


if __name__ == "__main__":
    main()
