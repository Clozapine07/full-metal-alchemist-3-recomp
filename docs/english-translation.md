# English translation prototype (AGT FMAKamiData)

This document covers the runtime English-text path for *Fullmetal Alchemist 3*
(`SLPM-66073`). It reuses the MIT-licensed AGT English patch data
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
| `work_TEX/` | Edited texture PNGs: `0000_005_00..17.png` are the 18 primary font pages (left-aligned Latin glyphs for VWF), `0000_006_00.png` the button strip, plus 100+ other UI textures. |
| `replace_DIG/` | Replacement `.pos`/`.tex`/`.arc` files (UI graphics/positions). |
| `FMAKamiTranslation/game.py` | Repack parameters: default `wordwrap=434`, `custom_wordwrap` overrides (`0006_000.txt=0` etc.), `kerning_files`, `extra_lines`. |
| `FMAKamiTranslation/format_txt.py` | Re-encodes each `.txt` section: lookup translation, optional kerning substitution, optional word wrap (inserts `|` = `0x8001`), then `game.writeString` (`<xxxx>`/`>>`/ASCII -> `table_input.tbl` glyph codes). |
| `FMAKamiTranslation/bin_patch.asm` | Assembly patch of the original ELF: VWF width table `fontdata.bin` at VA `0x3245a0` (3 bytes/entry `{u16 code, u8 width}`), `GET_CHAR_LEN`/`VWF_*` code at `0x324918/0x324758/0x3255f8`, hooks in the draw/measure/center/cursor routines (including a hardcoded 6 px space), FMV soft-subtitle font/renderer at `0x36f020+`, left-stick fix, English memory-card save titles. |

The official xdelta patch (`FmaKamiPatch.xdelta`, v1.1) targets `fma.iso`, i.e.
it replaces the whole ISO with a copy whose `SLPM_660.73` contains the
`bin_patch.asm` code and whose `CFC.DIG` contains the repacked `.txt` sections
and edited textures. The recompiled runtime does not execute the patched ELF
code, so the equivalent logic is implemented in the runtime and driven from
the AGT data files directly.

## 2. Runtime design

New runtime code: `ps2xRuntime/src/lib/ps2_text_patch.cpp` (+ header
`include/runtime/ps2_text_patch.h`, one source line in `CMakeLists.txt`, one
call in `PS2Runtime::initialize`). It is env-gated and inert unless
`PS2X_TEXT_PATCH` is set.

* Enabled with `PS2X_TEXT_PATCH=<dir>` where `<dir>` contains `text_patch.bin`
  (optional `font_0000_005.tex`, `font_0000_006.tex`). A direct path to a
  `.bin` file is also accepted.
* Overrides four guest functions through `PS2Runtime::replaceFunction`:

  | Guest VA | Role | Runtime replacement |
  |---|---|---|
  | `0x146bb0` | string draw `FUN_00146bb0(gfx, textObj)` | per-glyph calls into the original recompiled `FUN_00146bb0_0x146bb0` with VWF pen positions |
  | `0x145e70` | measure `FUN_00145e70(obj, &w, &h)` | VWF width/height layout |
  | `0x145770` | cursor/marker `FUN_00145770(obj, &x, &y)` | VWF cursor positions |
  | `0x147d20` | line centering `FUN_00147d20(strPtr, charWidth)` | VWF centering |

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
* Font atlas: AGT's `work_TEX/0000_005_*.png` pages are repacked into
  `font_0000_005.tex` (same layout/size as the original `.tex` section). On
  the first translated draw the runtime copies that blob over the loaded
  font resource in guest memory (`textObj[+4]`), so the game's own texture
  upload/CLUT path uses the VWF-aligned glyph cells.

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

# 2) edited font atlas pages -> font_0000_005.tex (needs Pillow)
python tools/translation_build_font.py `
  --agt-data tools/ref/AGT/FMAKamiData `
  --archive game/CFC.DIG `
  --out-dir tools/ref/AGT/FMAKamiData
```

`translation_build_map.py` is self-contained: it parses `CFC.DIG` with the
Racjin codec, extracts every `.txt` resource (including nested archives),
applies the AGT constants copied from `game.py` (`wordwrap=434`, overrides,
kerning files, extra lines) and emits:

* `width_count` entries `{u16 code, u8 advance_px}` (from `fontconfig.txt`),
* `entry_count` entries `{u64 table_hash, u32 string_index, u32 code_count,
  u64 content_hash, u16 codes[]}` (encoded English glyph codes, no terminator).

Current data set: 348 `.txt` resources scanned, 5231 unique translated string
keys, 118 width entries, 629,962-byte map. 36 duplicate-line conflicts inside
the same key were overwritten by the last file occurrence; the 61 untranslated
entries (e.g. blank/unchanged lines) fall through to the original renderer.

Enable in a run:

```powershell
$env:PS2X_TEXT_PATCH = "C:\Users\lucky\Downloads\Full Metal Alchemist 3 PS2 Recomp\tools\ref\AGT\FMAKamiData"
```

The runtime prints `[text-patch] loaded ...` at boot and
`[text-patch] overlaid AGT font 0000_005.tex ...` on the first translated draw.

## 4. Completing the full translation

1. **Text**: `script_input.txt` is the full script; `text_patch.bin` already
   contains every translated entry that AGT repacks today. Any untranslated
   line left in Japanese simply falls back to the original renderer.
2. **Fonts**: `font_0000_005.tex` covers the primary 18-page atlas. The
   secondary `0000_006.tex` button strip is 8bpp-CLUT (`work_TEX/0000_006_00.png`)
   and is not repacked by `translation_build_font.py` yet; its buttons
   currently keep the original atlas (widths already come from `fontconfig`).
3. **Other AGT textures**: `work_TEX/` has ~167 edited PNGs across 108
   resources (menus, HUD, title/UI graphics) and `replace_DIG/` has 6 files.
   These are normal `.tex`/`.pos`/`.arc` CFC.DIG sections; load/overlay them
   the same way as the font atlas (or via the IOP `PS2X_MOD_DIR` VFS overlay
   once it can patch CFC.DIG sections) for a fully English UI.
4. **FMV subtitles / pad fix / save titles**: provided by `bin_patch.asm`
   (`bin_softsubs.asm` + `sub_font16.png`). Not implemented in the runtime;
   subtitles would need a separate overlay renderer, while the save-title
   strings and left-stick fix are independent of the text hook.
5. **Updating AGT data**: replace/update the clone under
   `tools/ref/AGT/FMAKamiData` (or pass another `--agt-data`), re-run both
   tools, and update the constants in `translation_build_map.py` if
   `FMAKamiTranslation/game.py` changed `wordwrap`, `custom_wordwrap`,
   `kerning_files` or `extra_lines`.
6. **Verification**: run the round-30-equivalent env recipe (see
   `PROJECT_STATE.md`) with `PS2X_TEXT_PATCH` set, or run a short boot with
   `PS2X_UNCAPPED_FPS=1`, and capture with PrintWindow. The first visible
   translated line is the loading-location caption `Valdolla: 1st District`
   (original `&Valdolla: 1st District` line in `0009_000.txt`), which renders
   left-aligned with VWF advances and correct centering on top of the AGT font
   atlas. Verified screenshot: `docs/media/english_translation_caption.png`
   (run: `PS2X_TEXT_PATCH=tools/ref/AGT/FMAKamiData`, round-30-equivalent env,
   PrintWindow capture at t=160 s). Runtime log lines:
   `[text-patch] loaded 5231 entries, 118 glyph widths ... fonts=592064/0`
   and `[text-patch] overlaid AGT font 0000_005.tex at guest 0x1aa78a0`.
   The same build's 20 s base-env smoke run loads the 9 IRX modules with no
   crash, and glyph pixels are clean (the older `milestone_dialogue_box.png`
   garble is not present in this GS runtime).
