# English translation (AGT FMAKamiData) — runtime pack

This document covers the runtime English-translation path for *Fullmetal
Alchemist 3* (`SLPM-66073`). It reuses the MIT-licensed AGT English patch data
([AGTTeam/FMAKamiTranslation](https://github.com/AGTTeam/FMAKamiTranslation),
[AGTTeam/FMAKamiData](https://github.com/AGTTeam/FMAKamiData), patch v1.1) and
applies it in the recompiled runtime instead of patching the disc image.

## 1. What the AGT data contains

| File | Meaning |
|---|---|
| `script_input.txt` | `!FILE:<NNNN>_<SSS>.txt` sections; each line is `<original glyph text>=<English text>`. `<NNNN>_<SSS>` is the CFC.DIG entry and section (nested `.arc` entries appear as `NNNN_SSS/KKK.txt`). Repeats of the same original string are separate lines in order. `|` is the newline control glyph, `<801d>` is the `>>` marker, `<8031>` fullwidth space, `<smalltext>/<normal>/<bigtext>` are size controls (`8005/8006/8007`), `<square>...<R2b>` are button glyphs (`0x1000+`), `<red>` etc. are colour codes. `#` starts a comment. |
| `duplicates_input.txt` | `duplicate_file=canonical_file`: files whose string lists are identical reuse the canonical file's section. |
| `table_input.tbl` | `glyph_code=unicode_char` (1854 codes, plus text names such as `<smalltext>`). Text strings in the game are `u16` glyph codes terminated by `0x8000`; there is no ASCII range. |
| `fontconfig.txt` | `ASCII_or_symbol=glyph,advance_px` (e.g. `A=Ａ,16`, `i=ｉ,4`, ` = ,6`). `glyph` is looked up through `table_input.tbl` to a `u16` code. Greek letters `α β γ ...` are thin spacing glyphs inserted by kerning. |
| `kerning.txt` | ASCII pair -> replacement with spacing glyphs (`ab=aβb`), applied only to files listed in AGT `game.py` `kerning_files`, unless the line starts with `>>`. |
| `work_TEX/` | Edited texture PNGs: `0000_005_00..17.png` are the 18 primary font pages (left-aligned Latin glyphs for VWF), `0000_006_00.png` is the 8bpp/CSM1 button strip, plus 148 nested PNGs in 108 `NNNN_SSS/` folders (`NNNN_SSS/KKK_TT.png` = `.tex` subfile `KKK` inside CFC entry `NNNN` section `SSS`, texture `TT`). |
| `replace_DIG/` | Replacement `.tex`/`.pos`/`.arc` files (6 files across CFC entries 21, 22, 217, 1694): UI graphics/positions such as the English title logo. |
| `FMAKamiTranslation/game.py` | Repack parameters: default `wordwrap=434`, `custom_wordwrap` overrides (`0006_000.txt=0` etc.), `kerning_files`, `extra_lines`. |
| `FMAKamiTranslation/format_tex.py` | Texture repack: 4bpp P6T4 swizzle, 8bpp P8T8 swizzle + CSM1 256-colour palette unswizzle, 32bpp direct RGBA. |
| `FMAKamiTranslation/format_dig.py` | `CFC.DIG` repack rules (entry/subfile layout, nested `.arc` repack). |
| `FMAKamiTranslation/format_txt.py` | Re-encodes each `.txt` section: lookup translation, optional kerning substitution, optional word wrap (inserts `|` = `0x8001`), then `game.writeString`. |
| `FMAKamiTranslation/bin_patch.asm` | Assembly patch of the original ELF: VWF width table `fontdata.bin` at VA `0x3245a0` (3 bytes/entry `{u16 code, u8 width}`), `GET_CHAR_LEN`/`VWF_*` code at `0x324918/0x324758/0x3255f8`, hooks in the draw/measure/center/cursor routines (including a hardcoded 6 px space), FMV soft-subtitle font/renderer at `0x36f020+`, left-stick fix at `0x1ab750/0x1ab754`, English memory-card save titles at `0x14b7e0` (`buf+0xC0` title, `buf+6` line-break offset = 18) and pointer table `0x312290`. |

The official xdelta patch (`FmaKamiPatch.xdelta`, v1.1) targets `fma.iso`, i.e.
it replaces the whole ISO with a copy whose `SLPM_660.73` contains the
`bin_patch.asm` code and whose `CFC.DIG` contains the repacked `.txt` sections
and edited textures. The recompiled runtime does not execute the patched ELF
code, so the equivalent logic is implemented in the runtime and driven from
the AGT data files directly.

## 2. Runtime design

New runtime code: `ps2xRuntime/src/lib/ps2_text_patch.cpp` (+ header
`include/runtime/ps2_text_patch.h`, one source line in `CMakeLists.txt`, one
call in `PS2Runtime::initialize`), plus the FMV subtitle companion
`ps2xRuntime/src/lib/ps2_fmv_sub.cpp` (+ `include/runtime/ps2_fmv_sub.h`,
one source line in `CMakeLists.txt`, one call after the text patch install),
described in section 5. Both are env-gated and inert unless
`PS2X_TEXT_PATCH` is set. The runtime parts are carried in
`tools/patches/0001-runtime-diagnostics.patch`.

* Enabled with `PS2X_TEXT_PATCH=<dir>` where `<dir>` contains `text_patch.bin`
  (optional `font_0000_005.tex`, `font_0000_006.tex`, `sub_patch.bin` for FMV
  subtitles, and optional `overlay_pack/CFC.DIG`). A direct path to a `.bin` file
  is also accepted.
* Overrides six guest functions through `PS2Runtime::replaceFunction`:

  | Guest VA | Role | Runtime replacement |
  |---|---|---|
  | `0x146bb0` | string draw `FUN_00146bb0(gfx, textObj)` | per-glyph calls into the original recompiled `FUN_00146bb0_0x146bb0` with VWF pen positions |
  | `0x145e70` | measure `FUN_00145e70(obj, &w, &h)` | VWF width/height layout |
  | `0x145770` | cursor/marker `FUN_00145770(obj, &x, &y)` | VWF cursor positions |
  | `0x147d20` | line centering `FUN_00147d20(strPtr, charWidth)` | VWF centering |
  | `0x14b7e0` | save-card `icon.sys` builder `FUN_0014b7e0(buf, slot)` | calls original, then replaces `buf+0xC0` with AGT's fullwidth SJIS title (`ＦｕｌｌｍｅｔａｌＡｌｃｈｅｍｉｓｔ３ＦＩＬＥ０１..２０`) and writes `u16 18` to `buf+6` (line-break byte offset), matching `bin_patch.asm` `0x14b868`/`0x312290`/`0x378000` |
  | `0x1ab750` | pad mask writer leaf (`*a0=t3; *a1=t2; return`) | ORs `(mask & 0xf0) << 12` into bits 16..19 (left-stick) of both masks, matching `bin_patch.asm` `0x1ab754` -> `PADMASK_EXTEND_STICK` |

* Text identity: the map is keyed by `(FNV-1a64 of the whole .txt string table,
  string index)`. The runtime computes the same hash from guest memory, so no
  resource-ID hooking is needed and it works for top-level and nested `.arc`
  `.txt` resources alike. A secondary content-hash index handles raw
  string-pointer calls such as external `FUN_00147d20` calls.
* Layout: glyph advance = `fontconfig_width(code) * obj[+0x26] / 20`, scaled
  `8/10` (small `0x8005`) or `15/10` (big `0x8007`), matching AGT's
  `GET_CHAR_LEN`/`VWF_MULTIPLY` hooks. `0x0000` (space) advances without
  drawing; `0x8031`/`0x8037` use half/third of the base char width; `0x8001`
  advances by `obj[+0x18]`; `0x8038..0x8047` placeholder tables are expanded
  from `obj[+0x0c]`; bold state follows `0x8032..0x8036` and the object flag
  bits.
* Draw path: for each drawable glyph the wrapper temporarily replaces the
  original string slot with `[glyphCode, 0x8000]`, sets the object's pen X/Y,
  scaled glyph draw size, bold flag and clears the centre flag, then calls the
  original recompiled `FUN_00146bb0` directly. The original routine computes
  UVs, page selection (`FUN_00149040`), colour and GS packets, so all engine
  text effects stay in the game's renderer. Object fields and the string slot
  are restored afterwards.
* Font atlas: AGT's `work_TEX/0000_005_*.png` pages (18 pages, 4bpp P6T4,
  16-colour CLUT) are repacked into `font_0000_005.tex` (592,064 bytes) and the
  8bpp `0000_006_00.png` button strip (240x48 P8T8, 256-colour CSM1 palette
  unswizzled/swizzled) into `font_0000_006.tex` (12,736 bytes). On the first
  translated draw the runtime copies the blobs over the loaded font resources
  in guest memory (`textObj[+4]` and `textObj[+8]`), so the game's own texture
  upload/CLUT path uses the VWF-aligned glyph cells and English button strip.
* Asset overlay pack: `PS2X_MOD_DIR` already lets the IOP CDVD virtual ISO and
  PS2Vfs overlay whole disc files. `tools/translation_build_assets.py` builds
  `overlay_pack/CFC.DIG`, a copy of the original 1,787-entry archive where
  1,726 entries are byte-identical and the 61 entries touched by AGT assets are
  repacked with:
  * all 167 `work_TEX/*.png` textures (4bpp P6T4, 8bpp P8T8/CSM1, 32bpp
    direct) applied to top-level or nested `.arc` `.tex` subfiles;
  * all 6 `replace_DIG` files (`.pos`/`.tex`/nested `.arc`) applied verbatim.

  Modified entries are re-encoded as valid Racjin-LZ streams using literal
  tokens only, chunked at `0x9000` bytes (32768 9-bit tokens per chunk), and
  keep the compressed flag + original section count in the TOC. This matters:
  storing large modified entries uncompressed made the game's compressed-read
  worker path fail on the 3.16 MB entry 14 during the loading transition (the
  caption resource `0014_091.txt` never drew); the chunk-aligned literal stream
  loads through the normal compressed worker and the caption draws again.
  When `PS2X_TEXT_PATCH=<dir>` finds `<dir>/overlay_pack/CFC.DIG` and
  `PS2X_MOD_DIR` is unset, the module sets `PS2X_MOD_DIR` itself before the
  CDVD/VFS overlay initialises, so one env var enables text + fonts + all UI
  textures.
* `PS2X_TEXT_TRACE=1` logs each distinct translated draw key
  (`[text-patch] draw table=0x... idx=... len=...`) and save-title writes.

## 3. Building the runtime data files

```powershell
# read-only reference clone (tools/ref is gitignored)
git clone --depth 1 https://github.com/AGTTeam/FMAKamiTranslation tools/ref/AGT/FMAKamiTranslation
git clone --depth 1 https://github.com/AGTTeam/FMAKamiData tools/ref/AGT/FMAKamiData

# 1) text map: all translated .txt entries -> text_patch.bin
python tools/translation_build_map.py `
  --agt-data tools/ref/AGT/FMAKamiData `
  --archive game/CFC.DIG `
  --out tools/ref/AGT/FMAKamiData/text_patch.bin

# 2) edited font atlas pages -> font_0000_005.tex + font_0000_006.tex (needs Pillow)
python tools/translation_build_font.py `
  --agt-data tools/ref/AGT/FMAKamiData `
  --archive game/CFC.DIG `
  --out-dir tools/ref/AGT/FMAKamiData

# 3) asset overlay pack -> overlay_pack/CFC.DIG (needs Pillow; ~110 s, ~411 MB)
python tools/translation_build_assets.py `
  --agt-data tools/ref/AGT/FMAKamiData `
  --archive game/CFC.DIG `
  --out-dir tools/ref/AGT/FMAKamiData/overlay_pack
```

`translation_build_map.py` is self-contained: it parses `CFC.DIG` with the
Racjin codec, extracts every `.txt` resource (including nested archives),
applies the AGT constants copied from `game.py` (`wordwrap=434`, overrides,
kerning files, extra lines) and emits:

* `width_count` entries `{u16 code, u8 advance_px}` (from `fontconfig.txt`),
* `entry_count` entries `{u64 table_hash, u32 string_index, u32 code_count,
  u64 content_hash, u16 codes[]}` (encoded English glyph codes, no terminator).

Current data set: 348 `.txt` resources scanned, 5,231 unique translated string
keys, 118 width entries, 629,962-byte map. 36 duplicate-line conflicts inside
the same key were overwritten by the last file occurrence; the 61 untranslated
entries (e.g. blank/unchanged lines) fall through to the original renderer.

`translation_build_font.py` builds `font_0000_005.tex` (18 pages, 592,064 bytes,
identical hash to AGT's repacked atlas) and `font_0000_006.tex` (8bpp button
strip, 12,736 bytes). `translation_build_assets.py` reports:
`CFC.DIG: 1787 entries; edits: 167 work_TEX png, 6 replace_DIG files across 61
entries`, output 411,230,208 bytes.

Enable in a run (the overlay pack under `overlay_pack/` is picked up
automatically if present, otherwise set `PS2X_MOD_DIR` explicitly):

```powershell
$env:PS2X_TEXT_PATCH = "C:\Users\lucky\Downloads\Full Metal Alchemist 3 PS2 Recomp\tools\ref\AGT\FMAKamiData"
```

The runtime prints `[text-patch] asset overlay pack ... (PS2X_MOD_DIR)`,
`[text-patch] loaded ... (draw/measure/cursor/center/save-title/pad-mask
hooked)` at boot, `[mod] overlay file cdrom0:/CFC.DIG;1 -> ...` when the pack is
used, and `[text-patch] overlaid AGT font 0000_005.tex ...` / `0000_006.tex`
on the first translated draw.

## 4. Verification status

Verified with a separate worktree build (`build/game_r5900`, `GAME_BUILD_OK`,
`ps2recomp` runtime at PR #39 base + this change):

* **20 s base-env smoke** (round-30 recipe flags, no `PS2X_TEXT_PATCH`):
  9 IRX `loadfile` lines, tick 25,800, zero `[text-patch]`/`[mod]` lines, no
  crash — hooks are inert.
* **Recipe run with `PS2X_TEXT_PATCH=<runtime dir>`** (runtime dir has
  `text_patch.bin`, `font_0000_005.tex`, `font_0000_006.tex`,
  `overlay_pack/CFC.DIG`): boot log shows 5,231 entries / 118 widths /
  fonts=592064/12736 / all six hooks registered; after title menu:
  `[text-patch] overlaid AGT font 0000_005.tex` and `0000_006.tex`; trace:
  * title menu table `0x663eebb11a391b5f` idx 1/2 drawn,
  * loading caption table `0x390cae0a8aab0c4d` idx 0 (`Valdolla: 1st District`)
    drawn.
  Screenshots captured with `PS2X_SCREENSHOT_EVERY_TICKS`:
  * `docs/media/english_translation_ui.png` — title screen with AGT's English
    `FULLMETAL ALCHEMIST 3` logo (`replace_DIG`) and translated title menu
    labels (`NEW GAME / LOAD GAME / TAG BATTLE / GALLERY / OPTION`), tick
    164,000.
  * `docs/media/english_translation_caption_full.png` — loading caption
    `Valdolla: 1st District` drawn with VWF font overlay, tick 225,000.
  * `docs/media/english_translation_caption.png` — earlier prototype capture of
    the same caption (kept for reference).
* **Savestate check**: `PS2X_LOAD_STATE=savestate_3d_t200k.bin` restores at
  tick 1160 (`handler=0x166360`) into a 3D overworld/battle scene with no text
  box; 55 s of scripted pad input produced zero translated text draws and no
  scene transitions, so it is not a path to a story dialogue box.

---

## 5. FMV soft-subtitles (AGT `bin_softsubs.asm` port)

### 5.1 What AGT does

`FMAKamiTranslation/bin_softsubs.asm` is a real-time GS packet overlay hooked
into the game's movie player:

* `0x1633c0` inside `play_movie` (`FUN_00163360`, `0x163360`) originally loads
  the movie filename pointer from the catalog at `0x00313410 + idx*16`
  (`idx` = `movieCtx+0x38`); AGT's `HOOK_LOAD_FILENAME` intercepts that load,
  strips the `\DSI\` prefix and selects the per-movie subtitle table
  (`sub_data.asm`, format `.dw table :: .dw outline_flag :: .asciiz "MVxx.DSI"`).
  Each timed entry is 12 bytes: `u16 start_frame, u16 end_frame, u16 pos_x,
  u16 0, u32 str_ptr` (0 terminator). `format_sub.py` builds the frames from
  `subs/MVxx.ass` with `FPS = 30000/1001`, `frame = round(seconds*FPS)+2`,
  centered `pos = max(0,(512 - line_width)//2)`, 16-px glyphs packed as
  16 rows x 8 bytes (4-bit nibbles, hi nibble = even column); `MV13` uses the
  outline font (`sub_font16_outline.png`), all others `sub_font16.png`.
* `0x1631a4` inside `movie_loop_drawing` (`FUN_00163170`, `0x163170`) is
  replaced with a `jal SOFTSUB_DRAW` (delay slot `sw v0,0x10(a1)` untouched):
  it calls the original frame enqueue `0x1450c0` (`DRAWQ_ENQUEUE(0,0xc7e,
  0x1450e0,ctx)`), reads frame counter `movieCtx+0x4c`, finds the matching
  `[start,end)` entry, stores string/x position, and enqueues `OVERLAY_CB` in
  the same priority bucket (`category 0, priority 0xc7e`).
* `OVERLAY_CB` builds GS packets through the game's packet manager:
  `PACKET_BEGIN` (`0x133480`, skips a 16-byte DMA tag), one state GIFtag
  (`NLOOP=1,EOP=1,NREG=5,PACKED,REGS=0xeeeee`: five A+D writes `TEST_1=
  0x00030000`, `XYOFFSET_1=0`, `SCISSOR_1=0x07ff0000/0x07ff0000`,
  `PRMODECONT=1`, `RGBAQ=0x80ffffff`), one draw GIFtag (`NLOOP=#pixels,
  EOP=1,NREG=3,PRIM=6(Sprite),PRE=1,PACKED,REGS=0x551` = RGBAQ + XYZ2 + XYZ2),
  then one 1x1 sprite per non-zero 4-bit font pixel: packed `RGBAQ` words
  `i,i,i,0x80` (`i = n|n<<4`) and two packed `XYZ2` vertices at
  `(px<<4, (418+row)<<4)` and `+(0x10,0x10)`, then `PACKET_COMMIT` (`0x133440`)
  and returns the new DMA chain head in `v0`. `SUB_Y = 418`; X advances by
  the per-glyph VWF advance (outline glyphs scan full 8 bytes/row, regular
  scan `ceil(advance/2)` bytes).

### 5.2 Runtime port

`tools/translation_build_subs.py` mirrors `format_sub.py` with only Pillow
(no `ass` module needed) and writes `sub_patch.bin` next to `text_patch.bin`
(current data: 33,870 bytes, 10 movie tables, 238 timed lines, max line 57
chars). Runtime `ps2xRuntime/src/lib/ps2_fmv_sub.cpp` (+ header
`include/runtime/ps2_fmv_sub.h`) is installed from `PS2Runtime::initialize`
after the text patch:

* Inert unless `PS2X_TEXT_PATCH` is set. It loads `sub_patch.bin` from the
  same directory as `text_patch.bin` (or `PS2X_FMV_SUB=<path>`); missing file
  logs `[fmv-sub] no sub_patch.bin ... (FMV subtitles disabled)` and returns.
* `0x163360` (`wrapper_play_movie`): reads `movieCtx+0x38` and
  `[0x00313410+idx*16]` -> filename string (same load as AGT's
  `HOOK_LOAD_FILENAME`), selects the matching `MVxx.DSI` table, logs
  `[fmv-sub] play_movie ctx=... name="\DSI\MVxx.DSI;1" table=... lines=...
  outline=...`, then calls the original `play_movie`.
* `0x163170` (`wrapper_movie_frame`): calls the original per-frame enqueue,
  mirrors its gate (`movieCtx+0x2c >= 0`, `movieCtx+0x44 == 0`), reads
  `movieCtx+0x4c`, and on a matching subtitle line stores text/pos/outline and
  enqueues `wrapper_overlay` via `DRAWQ_ENQUEUE` (`0x1334b0`, category 0,
  priority `0xc7e`, userdata `movieCtx`), exactly like AGT.
* `0x163568` (unused dense function-table slot between `FUN_00163360` [ends
  0x163568) and `FUN_00163570` [0x163570..)) is registered as the overlay
  callback (`wrapper_overlay`). It uses `PACKET_BEGIN`/`PACKET_COMMIT`
  (`0x133480`/`0x133440`) and emits the AGT state/draw GIFtags and per-pixel
  sprites byte-for-byte in the layout the runtime's `gs_frontend`
  `writeRegisterPacked` expects (`RGBAQ`: lo&0xff=R, lo>>32=G, hi&0xff=B,
  hi>>32=A; `XYZ2`: lo&0xffff=x, lo>>32=y, hi&0xffffffff=z, bit47=ADK; A+D:
  PACKED reg 0x0e, addr=hi&0xff, value=lo). It returns the new head in `v0`.
* Diagnostics: without extra env the only logs are `[fmv-sub] loaded ...`,
  `play_movie ...` and one line per newly active subtitle
  (`[fmv-sub] frame=N movie=MVxx.DSI line=K x=POS draw="..."`).
  `PS2X_FMV_SUB_VERBOSE=1` adds 0x1631f0 movie-tick, 0x1592d0 stream-poll,
  0x15a960 stream-node list, 0x161090 task-query and overlay-detail logs.
  `PS2X_FMV_SUB_TEST=1` is a renderer self-test: on the first movie frame-call
  it forces the line `SUBTITLE TEST 0123456789` at x=100 even while the DSI
  decoder has produced no frame (`state=-1`) and re-enqueues the overlay for
  several thousand frames.

### 5.3 FMV playback audit (current runtime, 2026-01-02)

* FMA3 movies are custom DSI streams under `game/DSI/MV01..13.DSI`
  (`0x200x0x1c0` config in the catalog at `0x00313410`; `XA/XA.PAK` is the
  separate audio archive); playback uses the game's own DSI stream/decoder
  library at `0x159000`, driven by the EE IPU (`0x10002000`/`0x10007010`).
  The runtime's FFmpeg `sceMpeg*` stubs and `Ps2Ipu` exist but the movie
  player does not call the `sceMpeg*` stubs.
* Player chain: `FUN_00163570` (`0x163570`) schedules task `0x163360` via
  `0x161D00(func=0x163360, a1=0x54, a2=0x1f4, a3=0x110)`; `0x163360` opens the
  stream via `0x159410` (returns stream id 2 for `MV11`), sets scene task
  update `0x1631f0` via `0x161860`, body draw `0x163170` via `0x161850` and
  body cleanup `0x1630f0` via `0x161840`. `0x1631f0` calls
  `0x1592d0(streamId, frameBuf)` each tick; `0x1592d0` walks the stream list
  at `gp-0x7a10` and requires node flags bit `0x10`, then calls `0x151ff0`
  (IPU decode via `0x1072f8`/`0x1098d8`/`0x1071e0`); `0x151ff0` returns `-1`
  unless global `0x32b5f8` is non-zero, which is set only by decoder init
  `0x152080` (called from stream state handler `0x159730`). `0x15a960` runs
  every main-loop iteration and invokes each stream node's `node+8` state
  function (`0x159b20` -> `0x159a80` -> `0x159730`); `0x159b20` only advances
  when global `gp-0x7a00` is 0.
* Pad-script note: `PS2X_PAD_SCRIPT`/`PS2X_PAD_SCRIPT_FILE` ticks are
  `g_ps2CurrentVSyncTick` (guest VBlank count; measured `vsync=750` at the
  title-to-movie transition for this recipe). The provided
  `%TEMP%\pad4\pad_script_extended4.txt` injects Start at tick 95010 and
  Circle at 125006, so a 120-180 s run presses neither: it stalls at the boot
  prompt handler `0x1644c0` (`FUN_00154e10(0) & 0x2000` Circle gate) with
  scene tick > 300k. Using `PS2X_PAD_SCRIPT="0:0x6008,3600:0x0,99999999:0"`
  (hold Cross+Start+Circle through boot) advances
  `0x1644c0 -> 0x164220 -> 0x164130 -> 0x163d40 -> 0x1639e0 -> 0x307200 ->
  0x307240 -> 0x3071c0` (Square Enix logo + title art) and at scene tick
  ~158k the title transition `0x22a660 -> 0x22a5f0 -> 0x22a5b0` calls
  `play_movie("\DSI\MV11.DSI;1")` (vsync=750). The same run reaches the
  `PUSH START BUTTON` title idle handler `0x22e6b0` and stays there.
* Observed FMV result: `play_movie` returns `completed=1 stream=2 state=-1
  fin=0 frame=0`. The movie task update `0x1631f0` is invoked only twice
  (poll `0x1592d0` returns 0; stream node id=2 sits at `fn=0x159b20
  flags=0x12 prog=0` while node id=1 `fn=0x15a040 flags=0x12 prog=16384`
  occupies `gp-0x7a00`; decode flag `0x32b5f8` stays 0 so `0x152080` never
  runs). `0x22a5f0` returns 0 and the scene task list `G(0x488f00)+0x14` is
  empty when `0x22a5b0` calls `0x161090(0x110)` (`task-query want=0x110 ret=0
  head=0x0`), so `0x22a5b0` does not enter the movie-wait callback pair and
  the scene falls through `0x22e880 -> 0x22e840 -> 0x22e800 -> 0x22e790 ->
  0x22e6b0`. `ctx+0x2c` never becomes >= 0 and `ctx+0x4c` never increments,
  so the original `0x1450e0` IPU-sprite frame callback is never enqueued and
  normal subtitle lines stay dormant.
* Renderer self-test proof: loading a savestate saved at vsync tick 700
  (`PS2X_SAVE_STATE_AT_TICK=700`, `PS2X_LOAD_STATE=premovie.bin`,
  `PS2X_TEXT_PATCH=tools/ref/AGT/FMAKamiData`,
  `PS2X_MOD_DIR=%TEMP%\opencode\overlay_pack`, `PS2X_FMV_SUB_TEST=1`) reaches
  `play_movie` in ~10 s and the game draw-queue dispatcher calls the enqueued
  overlay callback: `[fmv-sub] self-test overlay frame=0 ctx=0x499070`,
  `[fmv-sub] overlay draw #1 sprites=1192 bytes=0xdff0 x=100 outline=0
  text="SUBTITLE TEST 0123456789"`, repeated through #16+; this proves the
  filename capture, frame-call detection, draw-queue enqueue and GS packet
  writing path are live (the frame itself is still black because no movie
  frame was decoded). Normal non-test mode from the same savestate logs only
  `[fmv-sub] loaded ...` and `[fmv-sub] play_movie ...` and reaches the title.
* Base 20 s smoke (final build, no `PS2X_TEXT_PATCH`, no extra env):
  9 IRX loaded (`SIO2MAN..MUSDVD`), 0 `[text-patch]`/`[fmv-sub]` lines,
  0 `missing-target`, no crash, tick 42,840.

### 5.4 Files touched for FMV subtitles

* `tools/translation_build_subs.py` (new) -> `tools/ref/AGT/FMAKamiData/sub_patch.bin`
  (data file, gitignored reference tree).
* `ps2recomp/ps2xRuntime/include/runtime/ps2_fmv_sub.h` (new).
* `ps2recomp/ps2xRuntime/src/lib/ps2_fmv_sub.cpp` (new).
* `ps2recomp/ps2xRuntime/CMakeLists.txt`: added `src/lib/ps2_fmv_sub.cpp`.
* `ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`: include +
  `ps2x_fmv_sub_install(*this)` right after `ps2x_text_patch_install(*this)`.
* This document. Originals backed up under `%TEMP%\fmv_bak\`.

---

## 6. Coverage and remaining work

1. **Text**: `script_input.txt` is the full script; `text_patch.bin` contains
   all 5,231 translated entries AGT repacks today. Any untranslated line left in
   Japanese falls back to the original renderer. Title menu and loading
   caption are verified on-screen; dialogue boxes use the same draw/measure/
   cursor/center hooks and translated `.txt` tables, but a story dialogue box
   has not yet been reached in a run (see below).
2. **Fonts**: `font_0000_005.tex` covers the 18 primary atlas pages;
   `font_0000_006.tex` covers the 8bpp P8T8/CSM1 button strip and is overlaid
   on `textObj[+8]` when present.
3. **Other AGT assets**: all 167 `work_TEX` PNGs and all 6 `replace_DIG` files
   are in `overlay_pack/CFC.DIG` (61 CFC entries repacked, 1,726 preserved
   byte-identical); verified on-screen by the English title logo. Menus,
   save/load UI graphics and HUD textures are covered by the same pack as soon
   as the game reaches those screens.
4. **FMV subtitles**: runtime port implemented in `ps2_fmv_sub.cpp` with
   `tools/translation_build_subs.py` producing `sub_patch.bin` (10 movie tables,
   238 timed lines). The movie-name hook, per-frame subtitle enqueue and GS
   packet emitter are live and verified with `PS2X_FMV_SUB_TEST=1`
   (`docs/media/fmv_mv11_subtitle_playback.png`); normal FMV playback does not yet
   decode frames in this runtime, so subtitle lines stay dormant until the DSI
   stream/decoder path produces frames. Details and the playback audit are in
   section 5.
5. **Save titles**: implemented in the `0x14b7e0` wrapper (writes fullwidth
   SJIS `ＦｕｌｌｍｅｔａｌＡｌｃｈｅｍｉｓｔ３ＦＩＬＥ01..20` and line-break
   offset 18 directly into the `icon.sys` buffer). Hook registration is
   verified; an actual memory-card save screen was not reached in testing, so
   end-to-end save-browser text is untested.
6. **Left-stick pad fix**: implemented in the `0x1ab750` wrapper (or D-pad
   `0xf0` bits shifted into left-stick bits 16..19 of both masks). Registered;
   not separately exercised/asserted in the verification run.
7. **Story dialogue box**: the scripted recipe reaches title/menu and the
   loading transition (`0x166e50` at tick ~174k, then the `0x166xxx` handler
   family), but the visible frame remains the `Now Loading` screen; no story
   dialogue box is shown. The existing `savestate_3d_t200k.bin` is a 3D scene,
   not a dialogue state. Reaching a dialogue box needs a runtime/loader fix for
   the post-caption load stall; the text/font/asset path itself is in place.
8. **Updating AGT data**: replace/update the clone under
   `tools/ref/AGT/FMAKamiData` (or pass another `--agt-data`), re-run all three
   tools, and update the constants in `translation_build_map.py` if
   `FMAKamiTranslation/game.py` changes `wordwrap`, `custom_wordwrap`,
   `kerning_files` or `extra_lines`.
