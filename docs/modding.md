# Modding packs and the CFC.DIG entry-level overlay

The recompiled runtime supports data-driven mod packs: disc files and individual
`CFC.DIG` entries can be replaced from host folders without rebuilding the
executable or shipping a modified ISO.

## 1. Whole-file mod overlay (`PS2X_MOD_DIR` / `PS2X_MODS`)

Implemented in `ps2xIOP/src/iop_mod_overlay.cpp` (header
`include/ps2x/iop/iop_mod_overlay.h`), consumed by `ps2_vfs.cpp` (EE file I/O),
`iop_cdvd.cpp` (virtual ISO/ISO9660 directory merge) and module loading.

Activation (environment read once; inert when neither variable is set):

| Variable | Effect |
|---|---|
| `PS2X_MOD_DIR=<dir>[;<dir>...]` | Explicit pack roots, ascending priority (later entries win). `auto` enables auto-discovery only. |
| `PS2X_MODS=1` (or `auto`) | Auto-discovers `mods` folders next to the disc root (`game/`), its parent, the current directory and the executable directory. Each subdirectory of `mods/` is one pack, loaded alphabetically; `mods/enabled.txt` (one pack name per line, `#` comments) restricts and orders them. |

Pack layouts (first existing directory wins per pack):

```
<pack>/files/cdrom0/...   canonical
<pack>/files/CDROM0/...
<pack>/CDROM0/...
<pack>/cdrom0/...
<pack>/files/...
<pack>/...                flat (disc root mirrored directly)
```

Disc-relative paths ignore an ISO `;N` version suffix and match
case-insensitively. A pack can supply a whole `CFC.DIG` (this is how the
translation prototype currently ships a 411 MB archive under
`overlay_pack/CFC.DIG`; `PS2X_TEXT_PATCH` auto-enables that pack when present,
see `docs/english-translation.md`). `PS2X_MOD_TRACE=1` prints
`[mod] overlay file <guestName> -> <hostPath>` once per name.

## 2. CFC.DIG entry-level overlay (`[cfc-overlay]`)

`CFC.DIG` is the 369,922,048-byte Racjin archive with 1787 TOC entries
(16-byte records at `0x10`, payload from sector 14 = `0x7000`). Most entries
are LZ-compressed with the 9-bit-token Racjin codec (`FUN_00131180`).
The runtime `ps2EntryRunner` boots from the extracted `game/` directory:
`IopCdvd` builds a virtual ISO where `CFC.DIG` lands at LSN 5115, the game
reads the TOC through CDVD sector reads, and then reads each resource at
`LSN = 5115 + TOC.sector` (e.g. entry 44: sector `0x342D` -> LSN 18472) and
decompresses it with the guest codec.

The entry-level overlay replaces individual entries without copying the whole
archive. Implementation: `ps2xIOP/include/ps2x/iop/iop_cfc_overlay.h` and
`ps2xIOP/src/iop_cfc_overlay.cpp`; `IopCdvd::readSectorsBuffer` calls it before
the ordinary host-image/virtual-ISO read and lazily binds the base archive
from the virtual ISO's `CFC.DIG` node. Build helper: `tools/cfc_pack.py`.

### 2.1 Activation

Inert unless at least one pack contributes CFC entry replacements:

* `PS2X_CFC_OVERLAY=<dir>[;<dir>...]` - explicit pack folders (or direct `cfc/`
  folders). Later entries override earlier ones.
* Any active `PS2X_MOD_DIR` / `PS2X_MODS` pack that has a `cfc/` folder
  (`<pack>/cfc/`, or next to the canonical `files/cdrom0/` disc root).
  Explicit `PS2X_CFC_OVERLAY` folders load after mod packs and win per entry.

With neither set, or with packs that have no `cfc/` content, the overlay is
completely idle and the base 20 s smoke run is unchanged (no `[cfc-overlay]`
log lines).

### 2.2 Pack layout

```
<pack>/cfc/manifest.json
<pack>/cfc/entry_0005.lz
<pack>/cfc/entry_0044.lz
```

Per-entry payload forms understood by the runtime:

| File | Meaning |
|---|---|
| `entry_<NNNN>.lz` | Pre-compressed Racjin-LZ stream (stored bytes as they appear on disc). Manifest `unpacked` gives the decoded size; if omitted the base entry's `unpacked` is used. |
| `entry_<NNNN>.bin` / `.raw` | Raw uncompressed entry payload. The runtime LZ-encodes it on load with a literal-token Racjin-LZ encoder (`8` tokens = `9` bytes, chunk-safe for the `0x9000` decoder boundary = 32768 literal bytes/chunk, ~12.5% size overhead). |

Without `manifest.json`, the runtime scans `<pack>/cfc/` for
`entry_<digits>.{lz,bin,raw}` (later packs win; `.lz` without a manifest falls
back to the base entry's `unpacked` size, with a warning). The entry index is
the CFC.DIG TOC index (0..1786), not a nested section index: replacing an
entry replaces its whole decoded payload (for a nested `.arc` entry, unpack,
edit, repack the nested archive and supply the new entry payload).

`manifest.json` (written by `tools/cfc_pack.py build`):

```json
{
 "format": "ps2x-cfc-overlay",
 "version": 1,
 "base": {"file": "CFC.DIG", "size": 369922048},
 "entries": {
  "5": {
   "file": "entry_0005.lz",
   "source": "work/0005.bin",
   "unpacked": 2176,
   "stored": 2448,
   "compressed": true,
   "flags": 65537,
   "base_sector": 670,
   "virtual_sector": 670,
   "sha256": "..."
  }
 }
}
```

Runtime fields read from each `entries[<index>]`: `file` (relative to
`cfc/`), `compressed` (defaults to true for `.lz`, false for `.bin`/`.raw`),
`unpacked` (required for pre-compressed streams when it differs from the base
entry), optional `flags` (informational; low 16 bits of the base entry's flags
are always preserved and bit 16 is set for stored-LZ entries). `source`,
`base_sector`, `virtual_sector`, `sha256` are informational for tooling.

### 2.3 How reads are served

At the first CDVD read after activation the overlay binds the virtual ISO's
`CFC.DIG` node (LSN, host path, base size) and builds a virtual archive layout
in memory (no 411 MB copy):

1. Reads the base header (`0x7000` bytes) and parses all TOC records.
2. For each entry in original order: replacement stored bytes (pre-compressed
   `.lz`, or runtime-encoded `.bin`/`.raw`), otherwise the base entry's
   `stored` bytes; assigns `virtual_sector` sequentially from sector 14 with
   2048-byte alignment. Unchanged entries keep their `stored`/`flags`/
   `unpacked`; only sectors shift when an earlier replacement has a different
   stored size.
3. Rewrites the 16-byte TOC records in the synthesized header with the new
   `sector`, `stored`, `flags`, `unpacked`; replaced entries get
   `flags = (base_flags & 0xFFFF) | 0x10000` (compressed marker, base section
   hint preserved).
4. On CDVD reads inside the CFC LSN range: header sectors come from the
   synthesized TOC; replaced entries come from memory; untouched entries are
   read in place from the base `CFC.DIG` at the original offset; gaps and the
   area past the virtual image are zero-filled.

The virtual ISO node path/size for `CFC.DIG` stays the base file's size, so
savestate node serialization is unchanged; the overlay is rebuilt lazily after
`IopCdvd::reset`/savestate restore. Replacement sizes may be smaller or larger
than the originals (repacking shifts subsequent virtual sectors regardless).
The virtual CFC image may grow past the base file's sector count; reads past
the base image end are still served by the overlay while the bound LSN range
is active. Requirements/limits:

* The base archive must be the extracted `game/CFC.DIG` served through the
  virtual ISO (the `ps2EntryRunner` path). A configured CD-image (`CdImage`)
  read path is not intercepted.
* A whole-file `CFC.DIG` supplied by a mod pack is still honored: the virtual
  ISO resolves the node to that file and the entry overlay layers on top of it.
* Compression is literal-only (no back-references), so `.bin`/`.raw` entries
  are stored about 12.5% larger than their decoded size. Use `.lz` if a smaller
  pack is desired. Pre-compressed streams must match the guest Racjin-LZ
  codec (`tools/cfc_pack.py verify` checks both the chunked and flat decoders).

### 2.4 Logging

With an overlay active, boot prints once at bind time:

```
[cfc-overlay] pack <cfc-dir> (manifest.json)
[cfc-overlay] active: replaced=2 entries, base=<path> lsn=5115 base_size=369922048 base_sectors=180626 virtual_sectors=181264 virtual_size=371228672
[cfc-overlay] entry 5: file=entry_0005.lz stored=2448 unpacked=2176 flags=0x10001 sector=670 base_sector=670
[cfc-overlay] entry 44: file=entry_0044.lz stored=2547990 unpacked=2264880 flags=0x10006 sector=13358 base_sector=13357
```

and once per replaced entry on its first served sector:

```
[cfc-overlay] read entry 44 lsn=18473 stored=2547990 unpacked=2264880 file=entry_0044.lz
```

`PS2X_CFC_TRACE=1` additionally logs `[cfc-overlay] trace entry <idx> ...` the
first time any untouched entry is read (useful to find which entry a screen
uses). Without overlay envs none of these lines appear.

### 2.5 `tools/cfc_pack.py`

```powershell
# inspect TOC
python tools/cfc_pack.py list --archive game/CFC.DIG --limit 20

# extract one decoded entry payload for editing
python tools/cfc_pack.py extract --archive game/CFC.DIG --index 5 --out work/0005.bin

# build a pack from raw (decoded) entry payloads; compresses with literal Racjin-LZ
python tools/cfc_pack.py build --archive game/CFC.DIG --out mods/my-cfc `
    --replace 5=work/0005.bin --replace 44=work/0044.bin

# copy an entry onto itself (proves the read path, changes stored size -> shifts sectors)
python tools/cfc_pack.py build --archive game/CFC.DIG --out mods/selfcopy --copy 5 --copy 44

# pre-compressed stream input (stream.lz decodes to 2264880 bytes)
python tools/cfc_pack.py build --archive game/CFC.DIG --out mods/lz --replace-lz 44=stream.lz@2264880

# verify: decode pack payloads with both decoder variants, check sha256, simulate virtual layout
python tools/cfc_pack.py verify --archive game/CFC.DIG --pack mods/my-cfc --full
```

Run with `PS2X_CFC_OVERLAY=<abs pack dir>` (or put the pack under a
`PS2X_MOD_DIR` pack root as `<pack>/cfc/`). `verify --expect-copy` asserts
replaced payloads equal the base payloads (for self-copy packs).

### 2.6 Verification (2027-01-02, shared `build/game_r5900` exe)

* **Standalone virtual-image check** (`CfcOverlay` linked standalone, base
  `game/CFC.DIG`, pack with `--copy 5 --copy 44`): synthesized 14-sector header
  TOC matched the Python layout for all 1787 entries (`virtual_sectors=181264`
  vs base `180626`, `virtual_size=371228672`, delta +1,306,624 bytes); virtual
  stored bytes for entries 5 and 44 decoded with both the chunked
  (`cfc_extract.decompress`) and flat (`cfc_dig_probe.decompress_racjin`)
  decoders to exactly the base payloads; untouched entries 0, 6, 45 served
  bytes identical to the base file; raw `entry_0005.bin` (runtime literal
  encoding, no manifest) and `PS2X_MOD_DIR=<pack>` discovery also verified.
* **Base 20 s smoke, shared exe, no envs:** 9 IRX loaded, 0 `missing-target`,
  0 `[cfc-overlay]`/`[text-patch]` lines, no crash, guest tick 1080.
* **Overlay 20 s smoke, shared exe, `PS2X_CFC_OVERLAY=<self-copy pack>`:**
  `[cfc-overlay] active: replaced=2 entries, base=.../game/CFC.DIG lsn=5115
  base_size=369922048 base_sectors=180626 virtual_sectors=181264 ...`;
  entry 5 (`stored=2448 unpacked=2176`, base stored 816) logged
  `[cfc-overlay] read entry 5 lsn=5785 stored=2448 unpacked=2176
  file=entry_0005.lz`; 9 IRX loaded, 0 `missing-target`, no crash. A trace run
  (`PS2X_CFC_TRACE=1`) additionally showed the guest reading entry 6 at LSN
  5787 = 5115 + 672 (base sector 671, shifted +1 by entry 5's larger stored
  size), proving the guest TOC read came from the synthesized header.
* **Observable rendering effect:** pack replacing entry 0 with its base payload
  whose section 5 (`0000_005.tex`, 592064 bytes) was swapped for the AGT font
  atlas (`tools/ref/AGT/FMAKamiData/font_0000_005.tex`). Whole entry raw
  1,075,920 -> literal stored 1,210,410 -> `virtual_sectors=180910` (+581,632
  bytes vs base), log `[cfc-overlay] read entry 0 lsn=5129 stored=1210410
  unpacked=1075920 file=entry_0000.lz`. 20 s uncapped captures
  (`%TEMP%\opencode\base_uncapped.png` vs
  `%TEMP%\opencode\shared_overlay_fontmod.png`) show the Analog Controller
  dialog text now rendered with halfwidth ASCII parentheses/period instead of
  the original fullwidth punctuation: 5686 changed pixels in the dialog text
  region (bbox 175,84..437,228 in the cropped 450x235 dialog).

## 3. Translation notes

`docs/english-translation.md` section 4 describes the remaining English UI
assets: `work_TEX/*.png` (font pages, button strip, UI textures) and
`replace_DIG/*` map to CFC.DIG entries/sections. With the CFC entry overlay a
translation pack no longer needs a 411 MB whole `CFC.DIG`: build entry payloads
(raw decoded entry bytes, e.g. entry 0 for the font/UI bundle or individual
texture entries) and ship only those under `<pack>/cfc/`. The current
`tools/translation_build_font.py` output `font_0000_005.tex` is a section of
entry 0; replace the whole entry 0 payload (or keep using `PS2X_TEXT_PATCH`
for fonts and use the CFC overlay for the other textures/scripts).
