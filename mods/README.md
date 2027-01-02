# mods/ — mod pack folder

Drop mod packs here to replace disc files without touching `game/`. The overlay is off unless
enabled with `PS2X_MODS=1` (auto-discover this folder) or `PS2X_MOD_DIR=<pack dir>`.
Add `PS2X_MOD_TRACE=1` to log every replaced file name.

## Layout

```
mods/
  enabled.txt              optional; one pack folder name per line, in load order
  example/                 one pack
    files/cdrom0/          canonical mirror of the disc root
      SLPM_660.73          replaces cdrom0:\SLPM_660.73;1
      SIO2MAN.IRX          replaces cdrom0:\SIO2MAN.IRX;1
      DATA/TEX.BIN         replaces cdrom0:\DATA\TEX.BIN;1
```

A pack may also use `CDROM0/`, `cdrom0/`, `files/`, or put the disc files directly in the pack
folder (`mods/example/SIO2MAN.IRX`). The first existing directory among
`files/cdrom0`, `CDROM0`, `files` is the pack's disc root; otherwise the pack folder itself is.

Matching is case-insensitive and ignores the ISO `;1` suffix. Without `enabled.txt` every
pack subdirectory loads in alphabetical order, and later packs override earlier ones. With
`enabled.txt` only the listed packs load, in the listed order:

```
# enabled.txt
english
hdtextures
```

## Test without game data

```
set PS2X_MOD_DIR=C:\path\to\mods\example
set PS2X_MOD_TRACE=1
build\game_r5900\ps2x_build\ps2xRuntime\ps2EntryRunner.exe SLPM_660.73
```

With a copy of a small IRX under `CDROM0\` the trace prints
`[mod] overlay file cdrom0:\<NAME>.IRX;1 -> ...` and the IOP loader loads the copy (same
size and bytes as the host file; append a few bytes to see the new length take effect).

See `docs/modding.md` for the full contract and limitations. Do not commit game files here —
`.gitignore` already excludes `*.IRX`, `*.elf`, `*.iso` and friends.
