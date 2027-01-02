# Audio — SPU2 output, content verification, and host controls

Status: 2027-01-02, audio lane. Changed files:
- `ps2recomp/ps2xRuntime/src/lib/ps2_audio_stream.cpp`
- `ps2recomp/ps2xIOP/src/emulator/iop_emulator.cpp`
- this document

Pre-edit backups: `%TEMP%\audiocontent_bak\`. No changes to mcserv, CDVD, FMV,
pad, GS, VU, rewind, postfx, or `tools/patches/0001`.

## Signal path

```
IOP SPU2 mix (48 kHz stereo int16)
  -> IopEmulator::flushSpu2Output() -> IopHost::audioOutput()
  -> Spu2AudioOutput::submit()   [WAV capture, PS2X_AUDIO_VOLUME / PS2X_AUDIO_MUTE]
  -> Spu2FrameRing (250 ms cap, 40 ms prebuffer, 100 ms target, +-5% resample)
  -> raylib AudioStream (LoadAudioStream(48000, 16, 2)) callback fillHostAudio()
  -> host device
```

`pumpWallClockAudio()` (`iop_emulator.cpp`) tops SPU2 mixing up to a steady-clock
48 kHz target on every `runEeCycles()`, so audio stays at real-time rate even when
the recompiled EE runs below 60 vblank/s (uncapped host FPS does not throttle or
disable it). A host gap longer than 0.5 s (window drag, breakpoint, process
suspend) now resyncs the mixer target to the present instead of mixing a stale
catch-up burst.

## Env controls

| Variable | Default | Effect |
| --- | --- | --- |
| `PS2X_AUDIO_VOLUME=0..100` | `100` | Scales SPU2 samples at submit (decimals accepted, clamped 0..100; invalid value falls back to 100). Applied before WAV capture and ring push. |
| `PS2X_AUDIO_MUTE=1` | off | Forces submitted samples to zero (`0`/unset = unmuted); overrides volume. |
| `PS2X_AUDIO_CAPTURE=<file.wav>` | off | Writes the submitted 48 kHz stereo 16-bit mix to a WAV file (header kept valid while running). Post-volume/mute. |
| `PS2X_AUDIO_TRACE=1` | off | Prints `[audio:dev] t=... callbacks=... frames=... dev_rate=... avail=... underruns=... drops=...` every 100 device callbacks (~1 s). |
| `PS2X_AUDIO_WALLCLOCK=0` | on | Disables the wall-clock SPU2 pump. |
| `PS2X_PERF_LOG=1` | off | Existing 5 s line with `audio_rate`, `audio_underruns=+N`, `audio_dropped_frames=+N`. |
| `PS2X_SPU2_TRACE=1` / `PS2X_SPU2_DIAG=1` | off | Existing `[spu2:mix]`, `[spu2:dma]`, `[spu2:voice]` traces. |

At the first submit the runtime prints one line: `[audio] volume=<n>% mute=<0|1>`.
Unset controls are bit-identical to the pre-change path (`gain == 1.0` pushes the
original samples untouched).

## Content verdict (clean recipe, 245.28 s capture)

Clean recipe: `PS2X_UNCAPPED_FPS=1`, `PS2X_PAD_SCRIPT_FILE=...pad_script_newgame.txt`,
no force flags. WAV: 48 kHz stereo, 11,773,440 frames = 245.280 s, RMS 136.01,
peak 15795, DC -0.14. Nonzero frames: 29,750 = 0.620 s (**0.25%** of the run).

| Span (s) | Dur | RMS / peak | Spectral character | Verdict |
| --- | --- | --- | --- | --- |
| 14.717–14.952 | 0.235 | 3120.6 / 14930 | centroid 1060 Hz, peaks 703.1 + 2085.9 Hz, flatness 0.0001, harmonic | **Chime SFX** (musical tone, not sustained BGM) |
| 23.538–23.578 | 0.040 | 6.7 / 72 | 2.7–2.8 kHz, -73 dBFS | tiny blip |
| 23.660–23.903, 23.984–24.025 | 0.284 | 992–1642 / 8099 | centroid 7.7–7.9 kHz, 80–91% energy >6 kHz, peaks 8.9/9.6 kHz | **Bright transient SFX** (cymbal/whoosh-like) |
| 152.398–152.601 | 0.203 | 3058.9 / 15795 | centroid 8.35 kHz, peaks 8.9/9.8 kHz | **Menu/NEW GAME confirm SFX** |

Everything else is digital silence: only ONE of 359 sampled `[spu2:mix]` lines is
nonzero, and zero sustained segments exist. **No music and no voice/speech are
produced or played in the 245 s clean-recipe run.** The 3 SFX families total
~0.76 s of spans.

### Comparison with the older 219.24 s run (`audio_final220.wav`)

- 14.375–14.610 chime is sample-identical (RMS 3120.6, peak 14930, 703.1 Hz) and
  replays at 107.580–107.815.
- 23.077–24.830 is a **1.753 s tonal/melodic phrase** (peaks walk 35 -> 445 ->
  1793 -> 1430 Hz, stereo L/R differ by up to 4085) — music-like title/boot
  jingle. In the clean recipe it is cut off after the first high-frequency
  transient (ends 24.025); this is a real content regression/difference to
  investigate on the game/stream side.
- 125.662–145.678 is a 20.016 s constant low-level buzz: samples only 0..66
  (RMS 37.5, peak 132 = -59 dBFS), spectrum 11.7 Hz + 22.05 kHz alias, zero
  energy in 150 Hz–6 kHz, flatness 0. Not music, speech, or ordinary noise —
  a looping DC-biased low-frequency artifact. It is absent in the clean recipe.

## Streaming / device checks

- **MUSDVD / SPU2**: clean run with `PS2X_SPU2_DIAG=1` shows core1 ring voices
  keyed/looping (start/loop 0x2820/0x2e20, pitch 0xeb3, vol 0x26ff, ADSR
  0xf/0x3). Only **6 dense 1024-byte ADPCM DMA chunks** were uploaded
  (`madr` 0x723c0/0x727c0/0x72bc0/0x72fc0) around block 4416–4480 (~23.9 s,
  matching the 23.5–24.0 s bursts). For the rest of the run the ring is fed
  silence blocks from `0x67270`/`0x67670` (`nz=64/512`, `raw0=0x200`, `raw1=0`,
  `maxS=0`) and the voices output zero.
- **RPC**: `[iop:rpc] bind sid=0x1011` and `[iop:rpc->ee] sid=0x1011 fn=0x0`
  (2 calls) then `fn=0x2` stream callbacks (all logged, submitted=1; trace is
  capped at 256 calls).
- **XA.PAK / CDVD**: trace on a 286.283 s run logged 9 sampled `[cdvd:read]`
  lines (#1–#80, every 16th; <=95 total reads) all mapped to `/XA/XA.PAK;1`
  (extent 297, 231,089 sectors): LBN 5115..7284 = byte offsets 9,867,264 ..
  14,309,376, last sampled at +15.7 s. No CDVD reads occur after the boot
  preload, i.e. no on-demand XA stream reads during title/dialogue.
- **Stream gate**: `PS2X_STREAM_WATCH=1` reports `g634=0 g638=1`,
  `ch*_d4=0`, `ch*_dc=0`, `c0=0xffffffff` for the whole run; the game never
  opens its stream parser (`FUN_001576d0` start-stream is never active).
- **Device callback**: `PS2X_AUDIO_TRACE=1` on the 286 s run shows 28,600
  callbacks / 13,728,000 frames at t=285 s (480 frames per callback, ~100
  callbacks/s = 48,000 frames/s; the logged cumulative `dev_rate=48,168`
  includes startup slack), ring avail 4,200–4,900 frames (~90–100 ms), 1
  startup underrun in the first second, 0 latency drops.
  `PS2X_PERF_LOG` over 57 five-second windows: pushed rate avg **47,999.5
  fps** (min 47,625, max 48,431), underruns total 1 (startup), dropped frames
  total **0**. The earlier clean 245 s run had 49 windows, all `underruns=+0`,
  `drops=+0`.

## Control verification

- `PS2X_AUDIO_VOLUME=50` (29.515 s clean recipe): log `volume=50% mute=0`;
  boot chime RMS 1560.3 / peak 7465 vs default 3120.6 / 14930 — exact **0.500x**,
  identical spectral peaks 703.1/679.7 Hz.
- `PS2X_AUDIO_MUTE=1` (29.227 s): log `volume=0% mute=1`; WAV has **0 nonzero
  samples**. (Short control runs ran alongside other lanes' jobs; a couple of
  startup underruns/latency drops appeared in those 30 s runs only. Long steady
  runs show 0 drops.)
- Suspend/resume: 2.01 s `NtSuspendProcess` during a 32 s uncapped run produced
  a 29.099 s WAV (no catch-up burst), chime shifted 15.4 -> 17.1 s, steady
  windows `audio_rate` 47,916–48,024, `underruns=+0`, `drops=+0`.
- Smoke: 15–20 s base-env run on the final shared exe: exited_early=False,
  **9 IRX**, **0 missing-target**, 0 crash/error lines, `[audio] volume=100% mute=0`.

## Remaining gaps

1. **No music or voice yet.** Title BGM, dialogue voice, and any sustained
   music are not produced by the game/stream path in the clean recipe: the
   stream gate stays closed (`g634=0`), XA.PAK is only preload-read at boot,
   and MUSDVD's ring is fed silence padding after the initial ~24 s burst.
   SPU2 mixing, host ring, and device playback are proven healthy; the missing
   producer is the EE/IOP stream subsystem (game-side, other lane).
2. Old-recipe title jingle (1.75 s tonal phrase at 23–25 s) is truncated in the
   clean recipe; old-recipe 20 s low-level 12 Hz buzz is gone (both need
   game-stream-side explanation, not mixer changes).
3. Long trace run on the 4:08 build stalled at handler `0x22a5b0` (scene tick
   139735) after other lanes' runtime changes landed; audio kept generating
   at 48 kHz through the freeze. The 245 s clean-recipe WAV numbers above are
   from the 3:49 build that reached `0x166360`.
4. One startup underrun can occur in the first second under heavy concurrent
   load; steady-state is 0 underruns / 0 latency drops. AutoDMA remains
   unexercised by this title.

---

## XA.PAK music/voice streaming investigation (2027-01-02, music lane)

Backup of edited source: `%TEMP%\music_bak\` (only `ps2_runtime.cpp` changed; all
changes are env-gated and off by default).

### 1. `g634` is not the audio gate

`g634` = byte at EE `0x32B634` (`-0x7A3C($gp)`, `gp=0x333070`); `g638` = `0x32B638`
(`-0x7A38($gp)`). Writers (gp-relative scan `tools/gp_xref.py 0x85C4 0x85C8`):
- `FUN_00157080` (init, called from boot `FUN_0012caf0` @`0x12cdec`): `g634=0, g638=1`.
- `FUN_001576d0`: `g634=1` (start stream); `FUN_001576c0`: `g634=0` (stop).
- `FUN_001576a0`/`FUN_00157690`: set/clear `g638` (resume/pause).
- `FUN_001505f0` (called only by `FUN_00271c10`, a vtable/task-dispatched scene
  object): validates a scene/save descriptor block and calls `FUN_001576d0()` iff
  `byte [block+0x21] != 0`, else `FUN_001576c0()`; also called from
  `FUN_00262770` (type 3 control) and `FUN_002750f0`.
- `FUN_00166e50` (story-dialogue sequence setup) calls `FUN_00157690()` (pauses the
  stream channel) — it is the 3D/event stream-cue channel system, not audio.

`FUN_00157330(ch)` gates on `(g634 & g638) != 0` and then parses per-channel track
data (`ch+0xD4` node, `ch+0xD8` track table, `ch+0xDC` packet index, output bytes
`ch+0x3A/0x3B`) for the two `0x36C640`/`0x36C720` channels; the per-frame pump
`FUN_00154f90` turns those into event masks (`ch+0x48/+0x4c/+0x50`, bit `0x2000`
etc.). It is the 3D/cutscene stream-cue parser (the intro waits on bit `0x2000`
at `0x1644c0`). It does **not** start or gate BGM/voice. The runtime already
advances `0x1644c0` via the event/key-on path; `g634` stayed 0 in every clean run
and does not need to be forced for audio.

### 2. Real audio architecture (EE + IOP)

- `MUSDVD.IRX` (SID `0x1010`, IOP base `0x62800`) is this title's sound/stream RPC
  server, built on `libsd` + `modhsyn`/`modmidi`/`modmsin` (imports at `0x66560+`).
  EE RPC server SID `0x1011` handler `FUN_00152190` receives its async callbacks;
  `FUN_00154010` is the EE command/stream worker (ring `0x36b500`, 64 slots) and
  `FUN_00154450` binds `0x1010`/`0x1011`.
- **XA.PAK track table** (resource `0x30001`, pointer `*(0x32B6A8)`; live snapshot
  from `savestate_3d_v2.bin`): `0x1bc2100`, signed count `0x7e9` = **2025 tracks**;
  entries at `+0x10`, stride `0x10`: `{u32 offset, u32 length}`. Offsets are
  contiguous from 0 and the last ends at `0x1c358800` = exact file size
  (473,270,272). Tracks **0..7** are 10–16 MB (BGM, pan=2); **8..2022** are
  1–400 KB voice/SE clips; 2023/2024 are 4.4 MB.
- **XA track open/stop/seek API** (device `\XA\XA.PAK;1` at `0x327a28`):
  `FUN_0015e920(track, volume)` opens a track: checks the 2025-entry list, calls
  `FUN_00159d70("\XA\XA.PAK;1", offset, length, params...)` which allocates an
  object (`FUN_0015a9d0`), sets source ring (`FUN_00131f50`, reader worker
  `FUN_001323b0` + file service thread `0x12fd70`) and state machine
  `FUN_00159a80 -> FUN_00159730 -> FUN_0015a0a0 -> FUN_0015a040`. Playback is
  driven through MUSDVD RPCs: `0x20000` (start stream, `FUN_00152a70`),
  `0x20002` (volume/pan, `FUN_001528b0`), `0x20003` (feed next buffer,
  `FUN_00152300`), with MUSDVD `0x1011` fn=2 callbacks waking `FUN_00154010`.
  `FUN_0015e900(track)` stops, `FUN_0015e8e0` seeks, `FUN_0015e8d0` polls playing.
- **Trigger layer**: script-VM opcode handlers `FUN_00231530` (play XA/BGM with
  volume), `FUN_002316b0` and `FUN_00231720` (play track id) call
  `FUN_0015e920`; scene/cutscene handlers `FUN_00240530`, `FUN_00241240`,
  `FUN_002bf650` (track 6) and the FMV task `0x306d30` (track `0x7c7` = 1991,
  length `0x16000`, ~1.64 s stereo at 48 kHz) also call it. One-shot UI/SE
  sounds use `FUN_0015fb30(soundId)` -> `FUN_00153280` -> MUSDVD `0x10003` (e.g.
  title/menu ids 1,2,3,4; `FUN_0015f3d0/0x15f810/0x15f9a0/0x15f280` are the
  sound-table SE/BGM wrappers).

### 3. What the clean run actually triggers

Clean recipe (`PS2X_UNCAPPED_FPS=1`, `PS2X_PAD_SCRIPT_FILE=%TEMP%\pad_script_newgame.txt`,
no force flags), 235 s run to story dialogue (`clean230`, 4:38 build):
- scene timeline: boot `0x164xxx` intro -> `0x3071c0` FMV wait -> (child-task fix
  at tick 135684) -> `0x22a660/0x22a5b0` -> title `0x22e880/0x22e840/0x22e800/0x22e790/0x22e6b0`
  -> `0x22e670 -> 0x22e490 -> 0x22e290` (title menu) -> `0x22e220/0x22e350` ->
  `0x166e50` story dialogue (`0x166dd0 -> 0x166be0 -> 0x166b60 -> 0x166ad0 ->
  0x166a80 -> 0x166a40 -> 0x166850 -> 0x166360`).
- Sound calls: `FUN_0015fb30(3)` at intro `0x1644ec` (boot chime) and again at
  title confirm `0x22e758`; `FUN_0015fb30(1)` cursor and `(2)` confirm at
  `0x22e290`; **one** XA track open: `FUN_0015e920(0x7c7)` at `0x306da4` (FMV
  jingle); `FUN_0015e900(4)` (stop BGM track 4) at `0x1657bc` during story
  setup. BGM/voice opcode handlers (`0x231530/0x2316b0/0x231720`) hit **0
  times** up to story start; no XA track 0..7 or 8..2022 was ever requested. The
  title/menu only use UI SE ids 1..4; the introduction's story path does not reach
  BGM/voice script opcodes before the dialogue stall.
- WAV (235 s): only chime 15.9–16.3 s and a 0.6 s transient 25.2–25.8 s (FMV
  jingle, cut short); title/menu SFX after the FMV produced **no audible
  output**, and the WAV is digital silence from 26 s to end.

### 4. Forced-XA diagnostics and root gap

New env-gated, default-off diagnostics in `ps2_runtime.cpp` (kept in the shared
tree; backup `%TEMP%\music_bak\ps2_runtime.cpp.orig`):
- `PS2X_FORCE_XA_TRACK=<track>[:<vol>][@<tick>]`: queues a guest invocation of
  `FUN_0015e920(track, vol)` at the given EE tick (default tick 8000). Logs
  `[xa:force]`.
- `PS2X_XA_BLOCK_TRACK=<id>[,<id>...]`: installs a `replaceFunction` filter on
  `0x15e920` that drops the listed track opens (used to suppress the FMV's
  `0x7c7` so a forced BGM track is not pre-empted). Logs `[xa:block]`.

Results:
- Forced track 0 (BGM) @tick 30000 with `PS2X_XA_BLOCK_TRACK=0x7c7`, default
  wall-clock audio: `FUN_0015e920(0)` -> `FUN_00159d70` -> `FUN_0015a0a0` ->
  `FUN_00152a70` -> `FUN_00152300` fed with `0x723c0/0x72bc0` buffers;
  WAV span 16.5–17.7 s (1.2 s, peak 5253) then **end callback
  `FUN_0015a510` fired from `0x1523bc`** (stream marked finished) and silence.
- Same forced track 0 with `PS2X_AUDIO_WALLCLOCK=0` (SPU2 mixed at guest pace):
  WAV 5.00 s captured in 38 s wall (~0.13x real time), continuous stereo music
  from 2.0 s to end of capture: RMS 880–1680 per 0.1 s, peak 4036–5231,
  spectral peaks ~380–600 Hz (melodic content) — the whole XA chain
  (track open -> XA file reader -> MUSDVD 0x20000/0x20003 -> SPU2 ring -> WAV)
  works when audio consumption matches guest time.
- FMV track 1991 without forcing: cut after 0.36–1.75 s depending on host load
  (full length 1.64 s), same `FUN_0015a510` end callback.
- `PS2X_PERF_LOG=1` (clean recipe): `guest_vps=5.2–9.4`, `host_fps` 1600–2500,
  `audio_rate=47.4–48.4 kHz` (wall-clock). The recompiled EE runs at ~0.09–0.15x
  of a real 60 Hz PS2 at this tree's current emulation speed, while the
  wall-clock SPU2 pump consumes audio at 1x wall time (~7–10x faster than the
  guest's XA feeder). Preloaded SE/chime data survives because it is already in
  guest RAM; **guest-fed XA streaming starves after the initially buffered
  ~1–2 s**, the EE buffer callback `FUN_0015a5f0` returns 0, and
  `FUN_00152300` treats that as end-of-stream (`0x15a510` sets object flag 4),
  permanently stopping the stream. The unfinished FMV track (never closed by
  `FUN_0015e900(0x7c7)`) is also why later title/menu SEs (ids 1–3) produced no
  WAV output in `clean230`.

### 5. Remaining gaps

1. **BGM/voice trigger**: game scripts never call `FUN_0015e920` for BGM tracks
   0..7 or voice tracks 8..2022 in the clean window up to story-dialogue entry
   (only the FMV jingle 1991 and UI SEs 1–4). Those opcodes (`0x231530` etc.)
   live in the event-script VM; they will only appear once the dialogue/scene VM
   advances (same stall tracked in PROJECT_STATE Gate 3).
2. **Guest/audio clock mismatch (the hard gap)**: even when a track is opened,
   the EE is ~10x slower than real time while SPU2 wall-clock playback is 1x, so
   guest-fed XA underruns and terminates after ~1–2 s. Full-speed music/voice
   needs either a ~10x faster EE/guest execution or runtime-assisted XA
   streaming (host reads XA.PAK, decodes/feeds MUSDVD/SPU2 at wall-clock rate
   independent of guest frame pacing). `PS2X_AUDIO_WALLCLOCK=0` is only a
   slow-motion diagnostic, not a user fix (pitch/speed ~0.13x).
3. The FMV/logo task opens XA track 1991 and never stops it on the current
   title-route; later UI SE playback is silent in WAV until the sound driver is
   reset (`FUN_0015e900`/`FUN_0015e9d0`) by the story setup.

Long clean confirmation (`clean300`, 310 s, 5:16 build with these diagnostics compiled
in): reached story-dialogue cycle `0x166360`; branch watch recorded ONLY
`FUN_0015e920(0x7c7)` at `0x306da4` and `FUN_0015e900(4)` at `0x1657bc`; zero hits on
`0x231530/0x2316b0/0x231720/0x240530/0x241240/0x2bf650` and
`0x15f3d0/0x15f810/0x15f9a0/0x15f280`. WAV 310.05 s: only 16.30–16.70 s chime and
25.60–26.10 s transient, digital silence after; title/menu UI SEs (ids 1,2,3) inaudible,
no BGM/voice.
