# FMA3 (SLPM-66073) — Disc, Text & Resource Survey

Date: 2027-01-01. Read-only survey (no rebuild, no runtime kill).
Tools created: `tools/text_survey.py`, `tools/cfc_extract.py`, `tools/cfc_dump.c`.

## 1. Bottom line

- **No raw Shift-JIS (or byte-swapped SJIS / UTF-16 / EUC-JP / JIS / UTF-8) dialogue or menu text exists on the disc** in any file we could scan: ELF, DATA0, IRX modules, or any of the **1,787 files** decoded out of `CFC.DIG` (593,251,680 bytes unpacked).
- All game content lives in **`CFC.DIG`** (369,922,048 bytes), a 1,787-entry archive compressed with a custom 9-bit-token LZ scheme (fully reversed and decoded here). `XA.PAK` (473,270,272 B) is streaming audio, `DSI\MV01..13.DSI` (10 files, 1,355,284,480 B) are CRI movie streams, `DATA0` (204,800 B) is all zeroes, IRX/IMG are PS2 SDK modules.
- The on-screen Japanese text (dialogue box, title banner, menus) is therefore stored in a **game-specific non-SJIS encoding** — almost certainly **glyph/font character IDs** embedded in script / message resources — and rendered by the game's own font code. The scripts themselves are in `CFC.DIG` (entries ~1309–1786 and others, e.g. entry 1320's 16-bit bytecode stream) and are executed by the bytecode interpreter `FUN_00233fb0` (opcode table `0x31dad0`, 129 handlers).
- Recommended translation path: **runtime hook at the text renderer / script text opcode** (extract and inject UTF-8/ASCII strings there, with an added bitmap font), not a static SJIS text replacement. Static extraction still needs one more RE step: identify the print-text opcode handler and the glyph table/font atlas.

## 2. Disc inventory (SLPM-66073)

ISO: `Hagane no Renkinjutsushi 3 - Kami o Tsugu Shoujo (Japan).iso`, 2,223,112,192 bytes (UDF + ISO9660).

| Item | Size (bytes) | Notes |
|---|---:|---|
| `CFC.DIG` | 369,922,048 | Game data archive, 1,787 entries, LZ-compressed |
| `XA\XA.PAK` | 473,270,272 | Streaming XA audio (entropy ~6.5, per-16B block headers) |
| `DSI\MV01,02,04,06,08,09,10,11,12,13.DSI` | 1,355,284,480 total | CRI Sofdec/DSI movie streams (10 files) |
| `SLPM_660.73` (EE ELF) | 2,274,992 | Code 0x100000..; rodata strings ~0x323f80..0x32b480 |
| `DATA0` | 204,800 | All zeros (scratch file) |
| `IOPRP255.IMG`, `*.IRX`, `ioprp\*.IRX` | ~1 MB | PS2 SDK IOP modules |
| `SYSTEM.CNF` | 57 | BOOT2 = cdrom0:\SLPM_660.73;1 |

Sum of files 2,200,751,792 B; remaining ~22 MB is filesystem/UDF metadata and padding.

## 3. `CFC.DIG` format (reversed, decoder verified)

### 3.1 Table of contents
- TOC is the only thing read at boot: `FUN_0015b320` (0x15b320) opens `\CFC.DIG;1` (string vaddr 0x326b00) and reads **0x7000 bytes** into a heap buffer stored at `gp-0x7A14` = **0x32B65C** (`gp=0x333070`).
- Header bytes 0x00–0x0F are zero. **1,787 entries of 16 bytes at 0x10..0x6FBF** (0x10 + 1787*16 = 0x6FC0), zero padding to 0x7000 (sector 14).
- Entry layout (little-endian):
  - `+0x00 u32 start_sector` — payload offset = sector * 0x800
  - `+0x04 u32 stored_size` — bytes on disc (compressed size)
  - `+0x08 u32 flags` — bits 16..31 nonzero (1) = compressed; 0 = raw/uncompressed copy. Low 16 bits opaque (mostly 1; likely chunk/level hint). The loader tests the u16 at entry+10 (`flags >> 16`) to pick raw vs compressed.
  - `+0x0C u32 unpacked_size`
- Entries are contiguous from sector 14 (0x7000) to sector 180625; file is exactly 180,626 * 2048 = 369,922,048 bytes. 1,507 compressed + 280 raw entries; stored payload sum 367,964,904 B, unpacked sum **593,251,680 B**.

### 3.2 Compression (9-bit token LZ)
- Decoder: `FUN_00131180` (0x131180). Worker: `FUN_00131470` (0x131470) case 7.
- Request flow:
  - Load request queue base 0x33c340, 64 slots x 0x124 bytes; type at +0x10; consumer `FUN_00131470` waits on semaphore and dispatches 9 request types.
  - Type 7 (compressed read): `FUN_00130ec0` enqueues {dest, dest_size, stored_size, unpacked_size}; worker reads stored data in **0x9000-byte chunks** (double buffers at 0x340e80) and calls `FUN_00131180(buf, chunk_len)` for each chunk, then `FUN_001098d8(dest, dest+out-1)` (cache writeback/flush).
  - Raw path uses `FUN_00130f70` (CD read straight into buffer, size rounded up to 0x800).
  - Resource lookup: `FUN_0015afc0` (0x15afc0) walks load requests and does `entry = 0x32B65C + (u16 at req+0x0A)*16`; resource API `FUN_0015abe0` (0x15abe0) takes a 32-bit id `(cfc_entry << 16) | sub_index`: high 16 bits match the CFC TOC index; low 16 bits index the loaded file's sub-resource offset table (`data + *(u32*)(data + sub*0x10 + 8)`).
- Bitstream: one 9-bit token per step, LSB-first. Read `u16le` at current byte pointer, shift right by bitpos (0..7). Each token consumes 9 bits: bitpos++, pointer += 1 byte, except when bitpos wraps past 7 → pointer += 2 and bitpos = 0.
  - token bit8 = 1 → literal: output byte = token & 0xFF.
  - token bit8 = 0 → back-reference: `len = (token & 7) + 1` (1..8); `ref = table[prev_byte][(token >> 3) & 0x1F]`; copy `len` bytes from already-decoded output at `ref` (whole decoded buffer is the window).
  - After every token, for the context `prev_byte` (the last output byte before the token): `table[prev_byte][counts[prev_byte] & 31] = token_start_output_pos; counts[prev_byte]++`; then `prev_byte = last output byte`.
  - State (`counts[256]`, `table[256][32]`, prev byte, output pointer) is reset per file but persists across the 0x9000-byte input chunks of a file; each chunk restarts bitpos=0 at its first byte.
- Decoder validated on all 1,787 entries: every decoded output starts with the expected container header and the sum of unpacked sizes matches the TOC exactly.

### 3.3 Decoded resource kinds (1,787 files, 593 MB)
- Outer header of every decoded file: `u32 0`, `u32 total_size`, `u32 hdr_size` (0x10/0x20/0x30/0x40/0x50/0x70/0x80/0x90/0xa0...), `u32 0`; then a sub-resource table (e.g. `{id, offset, size, 0}` 16-byte records) or format-specific header.
- **367 IECS packages** (magic `IECSsreV` = "SCEI"/"Vers" fourccs, subchunks `Head/Vagi/Smpl/Sset/Prog` for 307 sound banks, `Sequ/Midi` for 60 MIDI sequences). Raw entries (280) are mostly these sound packages.
- **Textures / 2D**: entries such as 1172–1282 and 1283–1308, each unpacked 267,104 or 400,592 bytes, header 0x10 at +8, sub-table at +0x10, 0x30-byte image descriptor (`01 80 00 00 ...`, color tables with 0x7fff) — 512x256-class sprites/textures.
- **3D/model/animation/motion** resources: entries 0–~1308 with multiple sub-blocks, float matrices, keyframe tables (e.g. entry 1320's 0x6f0+ block is motion keyframes; entry 33/34 are large 1.8–2 MB geometry/map packages).
- **Script bytecode**: entries with header `+0x10 = 0x13` (e.g. 1309, 1314, 1316, 1318, 1320, 1322, 1324, 1600, 1702, 1786) contain 16-bit opcode streams after 0x100 (`04 00 02 00 ...`, `10 00 02 00 14 00 00 00 ...`). The 16-bit opcode word is dispatched by `FUN_00233fb0` (0x233fb0) through the 129-entry handler table at `0x31dad0` (handlers 0x230010–0x233f50); op is low nibble 0..0xFFF. High-nibble opcodes (0x1000+) dispatch through a per-script extension table at ctx+0x24.
- Scene/script registry: `PTR_DAT_0031d8d0` (0x31d8d0) = 9 groups of `{ptr, count, 1}`; each record is 0x14 bytes with 32-bit resource IDs `(cfc_entry<<16)|sub` (e.g. group 1 record 0: entry 0x21=33 subs 0,2,3 and entry 0x528=1320 sub 0). Script loading: `FUN_0022b610` → `FUN_0015abe0` → `FUN_0012cf30/60` extracts sub-part 3; context init `FUN_00234140` sets PC.
- Dialogue/scene state machine: `FUN_00166120` / `FUN_00166360` (0x166XXX family), operating on object `0x488f30` in RAM; calls `FUN_00233fb0(node+8)` each tick. Script PC is stored at node+0x10 (observed live value 0x173a314 in heap). Its on-screen text box renders through the UI handlers; several opcode handlers call UI/dialogue-object helpers (e.g. `FUN_00169460` returns dialogue object ptr `iGpffff867c`, `FUN_0022d5xx` are UI state setters).

## 4. Text survey results (Shift-JIS scan)

`tools/text_survey.py` scans raw bytes for valid Shift-JIS double-byte runs (lead 0x81–0x9F/0xE0–0xFC, trail 0x40–0x7E/0x80–0xFC), min 4 chars, and classifies strong (contains hiragana/katakana/full-width punctuation) vs weak (kanji-only).

### 4.1 ISO (excluding CFC.DIG / XA.PAK / DSI via --skip-dirs)
- 13 files scanned (IRX, IMG, ELF, CNF, DATA0): **40 strong strings, 373 SJIS chars**.
  - `/SLPM_660.73`: 39 strings, 360 chars — almost all the save-file menu labels at ELF file offsets 0x226630..0x226890 (vaddr 0x3265B0..0x326810): `鋼の錬金術師３ＦＩＬＥ０１` … `FILE２０` (13 chars each).
  - `/libsd.irx`: 1 false positive (13-char binary noise).
  - A few 6-char noise runs in the ELF at 0x372DC.. (same 6 bytes repeated 4x).
- No dialogue/menu text in ELF beyond those save names.

### 4.2 Raw archive scans
- `XA.PAK` (473 MB): 6 heuristic noise strings (≤7 chars, random kanji/kana), no real text; entropy 6.5/byte.
- `DSI/*.DSI` (1.35 GB): thousands of "strong" hits only because MPEG video bitstream bytes randomly match SJIS ranges (samples like `鴟禪煖綿閲譏`), repeated filler; zero coherent Japanese.
- `game\` directory (excluding images/CFC): 40 strong (same ELF save names + LIBSD noise). `DATA0` = 0 bytes nonzero.

### 4.3 Decoded CFC.DIG scan (all 1,787 files, 593 MB)
`tools/cfc_dump.c` decodes in C (~0.5 s/file, 3.9 s for the whole archive) and scans every unpacked byte stream (plain and byte-swapped SJIS):
- Raw heuristic scan reports ~214k weak/strong runs, but **all are binary noise** (texture gradients, geometry, keyframe data): whole-corpus occurrence of common hiragana is near zero (の×14, に×12, を×5, て×6, と×3 across 593 MB), and zero occurrences of coherent words (`です`, `ます`, `ない`, `よう`, `こと`, `エド`, `アル`, `錬金` = 0). Repeated patterns like `ャャャャ…` dominate; top "hits" are 267,104-byte texture entries.
- Conclusion: **CFC.DIG holds no raw SJIS text**. Text must be encoded as glyph IDs / game character codes inside script or message sub-resources, or transformed before display.

### 4.4 Catalog summary
- `text_survey.py` JSON catalog (ISO non-archive files): 40 records written to `%TEMP%\opencode\survey_iso.json`.
- Full CFC decoded string catalog (heuristic, includes noise): `%TEMP%\opencode\cfc_strings2.tsv` (214,939 rows, 4 columns entry/offset/kind/chars/text).
- Decoded CFC files cached at `%TEMP%\opencode\cfc_test\cfc_0000.bin .. cfc_1786.bin` (593 MB).

## 5. How the game reads & draws text (what is known)

- Boot: `FUN_0015b320` opens `\CFC.DIG;1`, reads 0x7000-byte TOC to 0x32B65C, initializes load-request rings.
- File read: `FUN_0015afc0` / `FUN_00131470` worker handle raw (type 4) and compressed (type 7) reads; compressed streams are decoded by `FUN_00131180`.
- Resource API: `FUN_0015abe0(id)` returns pointer to sub-resource `(entry<<16)|sub`; scripts are loaded via `FUN_0022b610` from tables at 0x31d8d0 (territory/scene indices) and set up by `FUN_00234140` / `FUN_00234100`.
- Bytecode VM: `FUN_00233fb0(ctx, param2)` reads u16 opcode from `*(u16**)ctx->pc` (ctx+8), dispatches `op<0x1000` via table `0x31dad0[op]` and `op>=0x1000` via `ctx->ext_table[op&0xFFF]` (ctx+0x24); opcode 0 terminates a block; logging string `SCRIPT:` at vaddr 0x329400; `EmyGenerator Set Not Script Data!!!` at 0x328d20.
- Dialogue state machine `0x166360` (14 cases) drives `0x166120`, which calls `FUN_00233fb0` on object 0x488f30 (script PC at node+0x10 = 0x173a314 in observed runs). Text windows/UI are created via `FUN_00161d00` tasks in 0x240000–0x241000; dialogue object pointer global `iGpffff867c` (=0x32B6EC, live 0x488F30).
- Font: custom; no PS2 SDK `Fnt*` strings, no SJIS conversion immediates (0x8140/0x9FFC/0xE040) in EE code. No sorted SJIS→glyph table and no UTF-16/UTF-8/EUC/JIS text found in decompressed data. Glyph codes are model-specific IDs (likely 1- or 2-byte indices into a font atlas resource, yet to be pinned).

## 6. Recommended extraction / translation / reinsertion approach

### Immediate next RE steps (static, target 1–2 turns)
1. **Pin the text opcode**: inspect the 129 handlers' operands in script entries (1320/1322 style) and find which handler reads a string/buffer argument and calls the UI text routine (candidates: handlers around op 0x10/0x11 at 0x2330d0/0x233040, or `FUN_0022d5xx` UI-setters; look for code that advances script PC by character count and copies into a dialogue buffer).
2. **Locate the font atlas + glyph table** in CFC entries (look at 2D sprite entries with 0x30-byte descriptors; likely a small fixed-size bitmap with 16x16 or 12x12 cells). Dump the dialogue object's text buffer in RAM at the display state (0x488f30 fields / heap around 0x173a290, or the buffer passed to the print handler) and correlate codes to glyph bitmap cells. That yields the encoding (glyph ID ↔ character).
3. Once the code→glyph map is known, decode all script/message sub-resources statically.

### Extraction / translation
- If glyph IDs map back to SJIS kana/kanji, build a catalog {resource_id=(cfc_entry<<16)|sub, offset, length, original glyph codes, Japanese text} and a translation table keyed by resource+offset.
- If mapping is incomplete, hook the print handler in the recomp at runtime to log (code, glyph) pairs while walking the opening dialogue and menus, then build the map from that.

### Reinsertion
- **Runtime hook (recommended)**: patch the text-rendering/print path in the recomp (`text opcode handler` or glyph draw routine) to substitute English strings from an external JSON/table keyed by resource id + offset (or script PC). This bypasses the custom encoding entirely: draw English with a replacement 8x16 bitmap font (ASCII + punctuation) or map ASCII onto the existing full-width Latin glyphs (SJIS 0x824F–0x82B8 block) already in the font. Long-term safest for varying line widths because English text length differs from fixed Japanese grids.
- **Static disc patch**: CFC.DIG entries are individually LZ-compressed; the TOC stores start_sector/stored_size/flags/unpacked_size. Because the decoded text (if converted to the same glyph-code alphabet) may change size, in-place patching only works when recompressed length ≤ original stored_size; otherwise rebuild CFC.DIG by recompressing all entries and rewriting the TOC `start_sector` fields (payloads are contiguous sectors starting at 14; file size must remain sector-aligned, no per-entry checksum observed). The repo runtime reads the extracted `game\CFC.DIG` directly, so no ISO write is needed for testing; for an ISO release, rebuild the ISO with pycdlib or copy the modified CFC.DIG at its extent (LBN 231386 on ISO9660 view, start byte = 231386*2048).
- Font: English needs ASCII/Latin glyphs. Either add a new 8x16/12x16 bitmap font resource and patch the glyph lookup to select it when codes are ASCII, or restrict English output to characters available in the game's existing full-width alnum glyph set (slower/larger). A runtime-hook renderer with its own font is cleanest and avoids touching the original compressed archive at all.

## 7. Tool usage
```
# Shift-JIS survey tool (ISO / file / directory)
python tools/text_survey.py <iso|file|dir> [--out catalog.json] [--samples 20]
                            [--skip-dirs dsi --skip-dirs xa] [--max-bytes N]

# CFC.DIG reader/extractor (Python, pure)
python tools/cfc_extract.py game\CFC.DIG --list
python tools/cfc_extract.py game\CFC.DIG --extract 0 33 1320 --out-dir out

# Fast C decoder + SJIS scanner for all 1,787 entries
gcc -O2 -o cfc_dump.exe tools/cfc_dump.c
cfc_dump.exe game\CFC.DIG --tsv cfc_strings.tsv --quiet
cfc_dump.exe game\CFC.DIG --dump-entry 1320 --dump-dir out
```
