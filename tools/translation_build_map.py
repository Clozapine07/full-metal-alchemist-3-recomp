"""Build the runtime text-override map (text_patch.bin) from AGT FMAKamiData.

Inputs:
  --agt-data   directory containing script_input.txt, table_input.tbl,
               fontconfig.txt, kerning.txt, duplicates_input.txt
               (e.g. tools/ref/AGT/FMAKamiData)
  --archive    CFC.DIG (default: game/CFC.DIG)

Output:
  --out        binary map consumed by the runtime PS2X_TEXT_PATCH loader
               (default: <agt-data>/text_patch.bin)

The translation/repacking rules mirror AGTTeam/FMAKamiTranslation
(format_txt.py + game.py, MIT). Constants copied from its game.py are kept
below so the tool has no dependency on the AGT tool repo or hacktools.

Binary format (little endian):
  char[8]  magic "PS2XTXT1"
  u32      version (1)
  u32      entry_count
  u32      width_count
  u32      reserved (0)
  width_count * { u16 glyph_code, u8 advance_px, u8 pad }
  entry_count * { u64 table_hash, u32 string_index, u32 code_count, u64 content_hash, u16 codes[] }

Keys:
  table_hash = FNV-1a 64 over the canonical .txt table: u32 count LE followed
  by every string's u16 glyph words (including the 0x8000 terminator), each
  word fed low byte then high byte.  string_index is the string table index.
  content_hash = FNV-1a 64 over the original string's u16 words including the
  0x8000 terminator (secondary lookup for raw string-pointer callers such as
  the centering routine).
"""
from __future__ import annotations

import argparse
import io
import re
import struct
import sys
from pathlib import Path

# ---- constants copied from AGTTeam/FMAKamiTranslation/game.py (MIT) ----
WORDWRAP = 434
KERNING_FILES = {
    "0000_013.txt", "0000_014.txt", "0009_001.txt", "0014_071/001.txt",
    "0014_071/002.txt", "0014_069/001.txt", "0014_069/002.txt",
    "0015_010.txt", "0015_011.txt", "1211_003.txt", "1211_004.txt",
    "1211_005.txt",
}
CUSTOM_WORDWRAP = {
    "0000_014.txt": 640, "0006_000.txt": 0, "0007_000.txt": 0,
    "0007_001.txt": 0, "0009_001.txt": 640, "0014_068.txt": 640,
    "0014_069/002.txt": 640, "0014_070/002.txt": 640, "0221_025.txt": 0,
}
EXTRA_LINES = {
    "0217_003/004.txt": [49],
    "1694_000/004.txt": [49],
}

SECTOR_SIZE = 0x800
FNV_OFFSET = 1469598103934665603
FNV_PRIME = 1099511628211

# ---- minimal CFC.DIG reader (same codec as tools/cfc_dig_probe.py) ----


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


def read_dig_entries(archive: bytes):
    entries = []
    pos = 0x10
    while pos + 16 <= len(archive):
        sector, comp_size, sec_flag, decomp_size = struct.unpack_from("<IIII", archive, pos)
        if sector == 0 and comp_size == 0 and sec_flag == 0 and decomp_size == 0:
            break
        entries.append({
            "sector": sector, "comp_size": comp_size,
            "sections": sec_flag & 0xFFFF, "flag": sec_flag >> 16,
            "decomp_size": decomp_size,
        })
        pos += 16
    return entries


def load_dig_entry(archive: bytes, entry) -> bytes:
    off = entry["sector"] * SECTOR_SIZE
    raw = archive[off:off + entry["comp_size"]]
    if entry["comp_size"] != entry["decomp_size"] and entry["flag"] != 0:
        return decompress_racjin(raw, entry["decomp_size"])
    return raw[:entry["decomp_size"]] if entry["decomp_size"] < len(raw) else raw


def detect_extension(data: bytes, is_nested_name_0014_071: bool) -> str:
    size = len(data)
    if size >= 0x12:
        if struct.unpack_from("<H", data, 0x10)[0] == 0x8004:
            return "tex"
    if size >= 2 and not is_nested_name_0014_071:
        if struct.unpack_from("<H", data, size - 2)[0] == 0x8000:
            return "txt"
    if size >= 0x30:
        if struct.unpack_from("<I", data, 0)[0] == 0x8001:
            check = True
            for k in range(7):
                v = struct.unpack_from("<I", data, 0x14 + k * 4)[0]
                if v == 0 or v > size:
                    check = False
                    break
            if check:
                return "pos"
    if size >= 8:
        filenum = struct.unpack_from("<I", data, 0)[0]
        if 0 < filenum < 0x50 and size > filenum * 8 + 4:
            prevoff = 4 + filenum * 8
            fail = False
            totsize = 4 + 8 * filenum
            for k in range(filenum):
                off, sz = struct.unpack_from("<II", data, 4 + k * 8)
                totsize += sz
                if off > 0 and (off < prevoff or off + sz > size):
                    fail = True
                    break
                if off > 0:
                    totsize += off - prevoff
                    prevoff = off + sz
            if not fail and (prevoff > size or prevoff < size - 0x10):
                fail = True
            if not fail and (totsize > size or totsize < size - 0x10):
                fail = True
            if not fail:
                return "arc"
    return "bin"


def extract_txt_files(archive: bytes):
    """Yield (file_name, bytes) for every .txt resource AGT extraction sees."""
    result = []
    entries = read_dig_entries(archive)

    def visit_nested(data: bytes, folder: str, depth: int):
        if depth > 4 or len(data) < 4:
            return
        filenum = struct.unpack_from("<I", data, 0)[0]
        if filenum <= 0 or filenum >= 0x50:
            return
        for k in range(filenum):
            if 4 + k * 8 + 8 > len(data):
                break
            off, sz = struct.unpack_from("<II", data, 4 + k * 8)
            if sz == 0 or off + sz > len(data):
                continue
            sub = data[off:off + sz]
            ext = detect_extension(sub, folder.endswith("0014_071/"))
            name = f"{folder}{k:03d}.{ext}"
            if ext == "txt":
                result.append((name, sub))
            elif ext == "arc":
                visit_nested(sub, f"{folder}{k:03d}/", depth + 1)

    for i, entry in enumerate(entries):
        data = load_dig_entry(archive, entry)
        for j in range(entry["sections"]):
            if (j + 1) * 16 > len(data):
                break
            _idx, size, off, _const = struct.unpack_from("<IIII", data, j * 16)
            if off + size > len(data) or size == 0:
                continue
            sub = data[off:off + size]
            base = f"{i:04d}_{j:03d}"
            ext = detect_extension(sub, base == "0014_071")
            name = f"{base}.{ext}"
            if ext == "txt":
                result.append((name, sub))
            elif ext == "arc":
                visit_nested(sub, base + "/", 0)
    return result


# ---- AGT text tables / repacking rules ----


def parse_section_file(text: str, title: str):
    """Equivalent to hacktools.common.getSection(f, title) for script_input."""
    ret = {}
    found = title == ""
    for line in text.splitlines():
        line = line.rstrip("\r\n").replace("\ufeff", "")
        if found and line.startswith("!FILE:"):
            break
        if not found and line.startswith("!FILE:" + title):
            found = True
        elif found and line.find("=") > 0:
            left, right = line.split("=", 1)
            right = right.split("#")[0]
            ret.setdefault(left, []).append(right)
    return ret


def parse_all_sections(text: str):
    sections = {}
    current = None
    for line in text.splitlines():
        line = line.rstrip("\r\n").replace("\ufeff", "")
        if line.startswith("!FILE:"):
            current = line[len("!FILE:"):]
            sections[current] = {}
            continue
        if current is None or line.find("=") <= 0:
            continue
        left, right = line.split("=", 1)
        right = right.split("#")[0]
        sections[current].setdefault(left, []).append(right)
    return sections


def parse_table(path: Path):
    table_lines = io.open(path, "r", encoding="utf-8").read().splitlines()
    table = {}
    keys = {}
    for line in table_lines:
        line = line.rstrip("\r\n").replace("\ufeff", "")
        if line.find("=") <= 0:
            continue
        left, right = line.split("=", 1)
        right = right.split("#")[0]
        table[left] = [right]
        keys[left.lower()] = left
    return table


def parse_font_data(agt: Path, table):
    invtable = {table[c][0]: int(c, 16) for c in table}
    reptable = {}
    glyphs = {}
    config = io.open(agt / "fontconfig.txt", "r", encoding="utf-8").read().splitlines()
    for raw in config:
        line = raw.split("#")[0].strip("\n")
        if line == "":
            continue
        left, right = line.split("=", 1)
        left = left.replace("<3d>", "=")
        data = right.split(",")
        if data[0] not in invtable:
            continue
        reptable[left] = data[0]
        charlen = int(data[1])
        glyphs[data[0]] = charlen
        glyphs[left] = charlen
    return invtable, reptable, glyphs


def read_orig_string(data: bytes, index: int):
    count = struct.unpack_from("<I", data, 0)[0]
    off = struct.unpack_from("<I", data, 4 + index * 4)[0]
    out = []
    p = off
    while p + 2 <= len(data):
        v = struct.unpack_from("<H", data, p)[0]
        out.append(v)
        p += 2
        if v == 0x8000:
            break
    return out


def decode_string(codes, table, keys):
    out = []
    for c in codes:
        if c == 0x8000:
            break
        key = f"{c:04x}"
        if key in table:
            out.append(table[key][0])
        else:
            out.append(f"<{key}>")
    return "".join(out)


def encode_string(s: str, invtable, reptable):
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "<":
            strcode = s[i:].split(">")[0] + ">"
            i += len(strcode)
            if strcode not in invtable:
                try:
                    out.append(int(strcode.replace("<", "").replace(">", ""), 16))
                except ValueError:
                    pass
            else:
                out.append(invtable[strcode])
        elif c == ">" and i + 1 < len(s) and s[i + 1] == ">":
            i += 2
            out.append(0x801D)
        else:
            i += 1
            if c in reptable:
                c = reptable[c]
            if c in invtable:
                out.append(invtable[c])
    out.append(0x8000)
    return out


def detect_text_code(s: str, i: int = 0) -> int:
    if s[i] == "<":
        return len(s[i:].split(">", 1)[0]) + 1
    return 0


def wordwrap(text: str, glyphs, width: int, codefunc=None, default: int = 6,
             linebreak: str = "|", sectionsep: str = ">>", strip: bool = True) -> str:
    lines = []
    if sectionsep != "" and text.count(sectionsep) > 0:
        parts = text.split(sectionsep)
        for k in range(len(parts)):
            parts[k] = wordwrap(parts[k], glyphs, width, codefunc, default,
                                linebreak, sectionsep)
        return sectionsep.join(parts)
    if linebreak != "\n":
        text = text.replace(linebreak, "\n")
    pattern = re.compile(r"(\s+)")
    lookup = {c: (glyphs[c] if c in glyphs else default) for c in set(text)}
    for line in text.splitlines():
        tokens = pattern.split(line)
        tokens.append("")
        widths = []
        for token in tokens:
            tokenwidth = 0
            i = 0
            while i < len(token):
                if codefunc is not None:
                    skip = codefunc(token, i)
                    if skip > 0:
                        i += skip
                        continue
                tokenwidth += lookup[token[i]]
                i += 1
            widths.append(tokenwidth)
        start, total = 0, 0
        for index in range(0, len(tokens), 2):
            if total + widths[index] > width:
                end = index + 2 if index == start else index
                lines.append("".join(tokens[start:end]))
                start, total = end, 0
                if end == index + 2:
                    continue
            total += widths[index] + widths[index + 1]
        if start < len(tokens):
            lines.append("".join(tokens[start:]))
    if strip:
        lines = [line.strip() for line in lines]
    else:
        for i in range(len(lines)):
            if lines[i].startswith(" "):
                lines[i] = lines[i][1:]
            if lines[i].endswith(" "):
                lines[i] = lines[i][:-1]
    return linebreak.join(lines)


def fnv_u16(h: int, value: int) -> int:
    h ^= value & 0xFF
    h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    h ^= (value >> 8) & 0xFF
    h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    return h


def table_hash(data: bytes, count: int):
    h = FNV_OFFSET
    for b in struct.pack("<I", count):
        h ^= b
        h = (h * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
    for i in range(count):
        off = struct.unpack_from("<I", data, 4 + i * 4)[0]
        p = off
        while p + 2 <= len(data):
            v = struct.unpack_from("<H", data, p)[0]
            p += 2
            h = fnv_u16(h, v)
            if v == 0x8000:
                break
    return h


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agt-data", required=True, type=Path)
    ap.add_argument("--archive", default="game/CFC.DIG", type=Path)
    ap.add_argument("--out", type=Path, default=None)
    ap.add_argument("--cache", type=Path, default=None,
                    help="optional pickle cache of extracted .txt resources")
    ap.add_argument("--refresh-cache", action="store_true")
    ap.add_argument("--quiet", action="store_true")
    args = ap.parse_args()

    agt: Path = args.agt_data
    out_path = args.out or (agt / "text_patch.bin")

    script_text = io.open(agt / "script_input.txt", "r", encoding="utf-8").read()
    sections = parse_all_sections(script_text)
    dupes_text = io.open(agt / "duplicates_input.txt", "r", encoding="utf-8").read()
    dupes = {}
    for line in dupes_text.splitlines():
        line = line.rstrip("\r\n").replace("\ufeff", "")
        if line.find("=") > 0:
            k, v = line.split("=", 1)
            dupes[k] = v.split("#")[0]
    kerning = []
    kf = agt / "kerning.txt"
    if kf.is_file():
        for kline in io.open(kf, "r", encoding="utf-8").read().splitlines():
            if "=" in kline:
                k, v = kline.split("=", 1)
                kerning.append((k, v))

    table = parse_table(agt / "table_input.tbl")
    keys = {k.lower(): k for k in table}
    invtable, reptable, glyphs = parse_font_data(agt, table)

    archive = args.archive.read_bytes()
    txt_files = None
    if args.cache and args.cache.is_file() and not args.refresh_cache:
        import pickle
        with open(args.cache, "rb") as cf:
            txt_files = pickle.load(cf)
    if txt_files is None:
        txt_files = extract_txt_files(archive)
        if args.cache:
            import pickle
            with open(args.cache, "wb") as cf:
                pickle.dump(txt_files, cf, protocol=4)

    entries = {}          # (table_hash, index) -> codes tuple
    stats = {"txt": len(txt_files), "translated": 0, "kept": 0, "conflicts": 0}
    multi = {}

    for file_name, data in txt_files:
        if len(data) < 4:
            continue
        count = struct.unpack_from("<I", data, 0)[0]
        if count == 0 or 4 + count * 4 > len(data):
            continue
        section_key = None
        if file_name in dupes:
            section_key = dupes[file_name]
        elif file_name in sections:
            section_key = file_name
        if section_key is not None and section_key not in sections:
            section_key = None
        section = sections[section_key] if section_key else None
        th = table_hash(data, count)

        # fast skip: files with no translation section and no duplicates mapping
        if section is None:
            continue

        linecount = {}
        for i in range(count):
            orig_codes = read_orig_string(data, i)
            currstr = decode_string(orig_codes, table, keys)
            if currstr == "":
                continue
            addend = ""
            if currstr.endswith(">>"):
                currstr = currstr[:-2]
                addend = ">>"
            newstr = currstr
            if currstr in section and section[currstr][0] != "":
                n = linecount.get(currstr, 0)
                if n >= len(section[currstr]):
                    newstr = section[currstr][0]
                else:
                    newstr = section[currstr][n]
                applykerning = file_name in KERNING_FILES
                if newstr.startswith(">>"):
                    newstr = newstr[2:]
                    applykerning = not applykerning
                if applykerning:
                    def kapply(m):
                        s = m.group(0)
                        for k, v in kerning:
                            s = s.replace(k, v)
                        return s
                    newstr = re.sub(r"[^<>]+|<[^>]*>",
                                    lambda m: kapply(m) if not m.group(0).startswith("<") else m.group(0),
                                    newstr)
                if "<bigtext>" not in newstr and "<smalltext>" not in newstr and "<???>" not in newstr:
                    usewordwrap = CUSTOM_WORDWRAP.get(file_name, WORDWRAP)
                    if usewordwrap != 0:
                        newstr = wordwrap(newstr, glyphs, usewordwrap, detect_text_code,
                                          strip=False)
                linecount[currstr] = n + 1
                currstr = newstr
            currstr += addend
            encoded = encode_string(currstr, invtable, reptable)
            if encoded != orig_codes + [0x8000] and encoded != orig_codes:
                # encoded already ends with 0x8000; orig_codes also ends with 0x8000
                pass
            if encoded != orig_codes:
                key = (th, i)
                codes = tuple(encoded[:-1])
                ch = FNV_OFFSET
                for word in orig_codes:
                    ch ^= word & 0xFF
                    ch = (ch * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
                    ch ^= (word >> 8) & 0xFF
                    ch = (ch * FNV_PRIME) & 0xFFFFFFFFFFFFFFFF
                if key in entries and entries[key][0] != codes:
                    stats["conflicts"] += 1
                entries[key] = (codes, ch)
                stats["translated"] += 1
            else:
                stats["kept"] += 1

    # width table from fontconfig: unicode glyph -> code -> advance px
    widths = {}
    for raw in io.open(agt / "fontconfig.txt", "r", encoding="utf-8").read().splitlines():
        line = raw.split("#")[0].strip("\n")
        if not line or "=" not in line:
            continue
        left, right = line.split("=", 1)
        parts = right.split(",")
        if len(parts) < 2 or parts[0] not in invtable:
            continue
        try:
            width = int(parts[1])
        except ValueError:
            continue
        widths[invtable[parts[0]]] = max(0, min(255, width))

    out = bytearray()
    out += b"PS2XTXT1"
    out += struct.pack("<IIII", 1, len(entries), len(widths), 0)
    for code in sorted(widths):
        out += struct.pack("<HBB", code, widths[code], 0)
    for (th, idx) in sorted(entries):
        codes, content_hash = entries[(th, idx)]
        out += struct.pack("<QIIQ", th, idx, len(codes), content_hash)
        out += struct.pack(f"<{len(codes)}H", *codes)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_bytes(bytes(out))
    if not args.quiet:
        print(f"txt resources scanned: {stats['txt']}")
        print(f"translated entries: {stats['translated']}  kept-original: {stats['kept']}  conflicts: {stats['conflicts']}")
        print(f"width table glyphs: {len(widths)}")
        print(f"wrote {out_path} ({len(out)} bytes)")


if __name__ == "__main__":
    main()
