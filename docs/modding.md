# Mod packs (data-driven file overlay)

The runtime can replace disc files (`cdrom0:\...`) with files from one or more **mod pack**
folders on the host, without editing the game dump, the recompiled code, or the extracted
`game/` tree. Every disc lookup goes through the overlay before the original file is opened:

- IOP CDVD virtual ISO (`sceCdSearchFile`, `sceCdRead`, `lookupFile` — path, size and LSN come
  from the replacement, sector reads come from the replacement's bytes);
- PS2 VFS (`cdrom0:` file IO, `stat`/`open`);
- IOP module loading (`cdrom0:\NAME.IRX;1` -> `translateGuestPath` -> replacement bytes).

## Enabling packs

The overlay is **off by default**. Enable it with either:

| Env var | Meaning |
|---|---|
| `PS2X_MOD_DIR=<dir>[;<dir>...]` | Explicit pack roots. Semicolon-separated; later entries override earlier ones. `PS2X_MOD_DIR=auto` is treated like `PS2X_MODS=1`. |
| `PS2X_MODS=1` | Auto-discover `mods/` folders next to the disc root (`game\mods`, `<root>\mods`), the working directory and the executable. Each subdirectory of `mods/` is one pack. |

`PS2X_MOD_TRACE=1` prints each overlaid name once:

```
[mod] pack root C:/.../mods/english/files/cdrom0
[mod] overlay file cdrom0:\SIO2MAN.IRX;1 -> C:/.../mods/english/files/cdrom0/SIO2MAN.IRX
```

## Pack layout

A pack mirrors the disc root. Inside a pack root the first existing directory below wins
(chosen once per pack):

```
<pack>/files/cdrom0/...   <- canonical
<pack>/files/CDROM0/...
<pack>/CDROM0/...
<pack>/cdrom0/...
<pack>/files/...
<pack>/...                <- flat: disc files/subfolders directly in the pack root
```

Disc paths are matched **case-insensitively** and ignore the ISO `;1` version suffix, so
`game/SLPM_660.73` can be replaced by `mods/english/files/cdrom0/SLPM_660.73` (or
`mods/english/CDROM0/slpm_660.73`, or flat `mods/english/SLPM_660.73`). Subdirectories work
the same way: `cdrom0:\DATA\TEX.BIN;1` <- `<pack>/files/cdrom0/DATA/TEX.BIN`.

Auto-discovered `mods/` (`PS2X_MODS=1`):

```
mods/
  enabled.txt          optional: one pack directory name per line, in load order
  english/             pack
    files/cdrom0/...
  hdtextures/          pack (loads after english -> its files win)
    CDROM0/...
```

Without `enabled.txt`, every subdirectory of `mods/` is loaded in alphabetical order. With
`enabled.txt`, only the listed pack directories load, in listed order (`#` comments allowed).
**Later packs override earlier ones.** Within one pack, `files/cdrom0` beats `CDROM0` beats
`files` beats the flat root.

## Example

```
set PS2X_MOD_DIR=C:\mods\english
set PS2X_MOD_TRACE=1
ps2EntryRunner.exe SLPM_660.73
```

To swap a texture/data file, copy the original file from `game\`, edit it, and place it at
`C:\mods\english\files\cdrom0\<same relative path>`. To test the plumbing without touching
game data, place a copy of an IRX (optionally with trailing bytes appended) under
`C:\mods\english\files\cdrom0\SIO2MAN.IRX`.

## What can be replaced

- Any regular file under the disc root (`game\`): ELF/IRX modules, data archives, textures,
  scripts, text, audio, movies — the overlay is byte-agnostic, any size.
- Files that do not exist in `game\` at all are added to the virtual disc tree and are
  visible to `sceCdSearchFile`/`sceCdRead` and `cdrom0:` file IO (subdirectories included).
- Replacing a whole directory merges with the base directory; files only in the pack are
  added, same-named files in the pack replace the base entry.

## Limitations

- Only the `cdrom0:`/`cdrom:` device is overlaid (`host:`, `mc0:` and `rom0:` are untouched).
- If `paths.cdImage` (a raw ISO image path) is configured, CDVD sector reads come straight
  from that image and **bypass** the virtual ISO + overlay; the default extracted-tree build
  has no `cdImage` set so the overlay applies. `PS2X_MOD_DIR`/`PS2X_MODS` are read once at
  startup.
- The virtual ISO is built once per IOP reset; changing pack contents requires a restart.
- Writes through `cdrom0:` file IO that resolve to an overlaid file would write the overlay
  file (the base `game/` file is never modified).
- Only files are overlaid; directory metadata, timestamps and permissions are inherited from
  the host file (CDVD reports a fixed synthetic date).
- Savestates capture CDVD node state (paths/sizes/LSNs) from the build that created them;
  keep the same enabled packs when resuming a savestate.
- No load-order priority UI yet: ordering is env / `enabled.txt` order only.
