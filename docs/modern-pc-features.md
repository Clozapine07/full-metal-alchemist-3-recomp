# Modern PC features — runtime anchors, feasibility, and implementation status

Status: sections 0-4 are the original engineering plan, kept as the survey of
`ps2recomp/ps2xRuntime` (gitignored upstream clone, line anchors as of main `2a51030`); §1b and
sections 5-7 document the implemented runtime features.
The **Implementation status** section at the top reflects the consolidated runtime merge on `main`
(2027-01-02).
Target: Fullmetal Alchemist 3 (SLPM-66073), custom compatibility runtime with raylib/OpenGL window,
software GS rasterizer (`GSCpuBackend` / `GS` frontend), VU1 interpreter.

Priority order: **1) presentation-level 16:9 → 2) modern presentation/upscale → 3) cheap overrides
(texture filter, fullscreen/frame cap) → 4) true 3D widescreen (implemented: `PS2X_ASPECT_WIDE`) →
5) controller mapping, save states, fast-forward.**

---

## Implementation status (2027-01-02)

| Feature | Env / key | State | Where |
| --- | --- | --- | --- |
| Window size, fullscreen, F11 toggle | `PS2X_WINDOW`, `PS2X_FULLSCREEN=1`, F11 | **Merged** | `tools/patches/0001` (presentation) |
| Present filter | `PS2X_FILTER=nearest\|linear` | **Merged** | `tools/patches/0001` |
| Presentation aspect | `PS2X_ASPECT=4:3\|16:9` | **Merged** | `tools/patches/0001` |
| Texture filter override | `PS2X_TEX_FILTER=ps2\|linear\|nearest` | **Merged** | `tools/patches/0001` |
| Render scale (software GS supersampling) | `PS2X_RENDER_SCALE=2..4` | **Merged** (PR #43) | `tools/patches/0009-render-scale.patch`, [`tools/notes/render_scale.md`](../tools/notes/render_scale.md) |
| Present upscaler shader | `PS2X_UPSCALER=nearest\|linear\|fsr\|easu\|integer` | **Merged** (consolidated runtime PR; launcher exposes it, PR #42) | `tools/patches/0001` |
| True 16:9 widescreen (projection X scale, not stretch) + HUD/UI aspect | `PS2X_ASPECT_WIDE=1`, `PS2X_HUD_ASPECT=1` (+ `PS2X_ASPECT=16:9`) | **Merged** (consolidated runtime PR; verified on-screen) | `tools/patches/0001` |
| English translation (text + fonts + asset overlay + save title + left-stick hook) | `PS2X_TEXT_PATCH=<AGT dir>` | **Merged** (PR #45) | [`docs/english-translation.md`](english-translation.md), `tools/translation_build_*.py` |
| Input remap (keyboard / gamepad / analog) | `PS2X_INPUT_MAP=<ini>` | **Merged** (PR #33) | `tools/patches/0001`, `config/input.example.ini` |
| Pad fixes (real PADMAN→SIO2 delivery, channel model default-off, MCSERV handshake) | `PS2X_PAD_SCRIPT_FILE` | **Merged** (consolidated runtime PR) | `tools/patches/0001`, `tools/pad_scripts/` |
| Audio (real-time wall-clock SPU2 pump, 48 kHz, 0 underruns; volume/mute/capture; IOP→EE RPC bridge) | `PS2X_AUDIO_WALLCLOCK`, `PS2X_AUDIO_VOLUME`, `PS2X_AUDIO_MUTE`, `PS2X_SPU2_DIAG` | **Merged** (consolidated runtime PR) | `tools/patches/0001`, [`docs/audio.md`](audio.md) |
| Savestate (blob v2) + quicksave / quick-load + HUD | `PS2X_SAVE_STATE_*`, `PS2X_LOAD_STATE`, `PS2X_QUICKSAVE_PATH` (F5/F9), `PS2X_HUD=1` (F2) | **Merged** (consolidated runtime PR) | `tools/patches/0001` |
| pnach patches | `PS2X_PATCH_FILE` (auto `game\patches.pnach`), `PS2X_PATCH_VERIFY=1` | **Merged** (consolidated runtime PR; launcher exposes it) | `tools/patches/0001`, `config/patches.example.pnach` |
| Mod overlay packs + CFC.DIG entry overlay | `PS2X_MODS=1`, `PS2X_MOD_DIR=<dir>[;...]`, `PS2X_CFC_OVERLAY=<dir>[;...]` | **Merged** (consolidated runtime PR; `PS2X_MOD_DIR` overlay merged via PR #45) | `tools/patches/0001`, [`docs/modding.md`](modding.md), `tools/cfc_pack.py` |
| Fast-forward / turbo, pause, rewind | `PS2X_TURBO_SPEED`, F4/Tab, P, `PS2X_REWIND=1` (Backspace) | **Merged** (consolidated runtime PR) | §5, `tools/patches/0001` |
| Post-processing presets, screenshot (F12), perf overlay (F3) | `PS2X_SHADER`, `PS2X_PERF_OVERLAY=1` | **Merged** (consolidated runtime PR) | §6, `tools/patches/0001` |
| FOV, frame pacing/vsync, gamma/brightness | `PS2X_FOV`, `PS2X_FOV_Y`, `PS2X_FOV_X`, `PS2X_FPS_LIMIT`, `PS2X_VSYNC`, `PS2X_GAMMA`, `PS2X_BRIGHTNESS` | **Merged** (consolidated runtime PR) | §7, `tools/patches/0001` |
| FMV playback + soft subtitles | `PS2X_TEXT_PATCH` (`sub_patch.bin`), `PS2X_FMV_SUB`, `PS2X_FMV_SUB_TEST` | **Merged** (consolidated runtime PR) | [`docs/english-translation.md`](english-translation.md) §5, `tools/translation_build_subs.py` |
| Internal VRAM-resolution scaling | — | **Superseded** by shadow render scale (`PS2X_RENDER_SCALE`) | §2, `tools/notes/render_scale.md` |

---

## 0. How a frame reaches the window today

Source anchors (`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp` unless noted):

| Stage | Anchor |
| --- | --- |
| Native frame format | `FB_WIDTH = 640`, `FB_HEIGHT = 512`, `DEFAULT_DISPLAY_HEIGHT = 448` (`ps2_runtime.cpp:65-67`) |
| Window init | 640x448, `FLAG_WINDOW_RESIZABLE`, `InitWindow` (`ps2_runtime.cpp:74-75, 1095-1096`) |
| Frame cap | `SetTargetFPS(60)`, `PS2X_UNCAPPED_FPS` → `SetTargetFPS(0)` (`ps2_runtime.cpp:1105-1112`) |
| Frame texture | `GenImageColor(FB_WIDTH, FB_HEIGHT, BLANK)` → `LoadTextureFromImage` (`ps2_runtime.cpp:4530-4531`); no `SetTextureFilter` call anywhere in the runtime (raylib default `TEXTURE_FILTER_POINT`) |
| Guest frame latch | `GS::latchHostPresentationFrame()` (`gs_frontend.cpp:527-605`), pulled once per new guest vsync tick (`ps2_runtime.cpp:516-522`); backend `GSCpuBackend::Present` / `PresentFromLocalMemory` (`gs_cpu_backend.cpp:4201-4247`) |
| Display size decode | `decodeDisplaySize(display1/display2)` reads DISPLAY.DW/MAGH/DH, clamps to 640x512 (`gs_cpu_backend.cpp:573-588`); `decodeDisplayFrame` reads DISPFB (`gs_cpu_backend.cpp:590-597`) |
| Display registers | GS privileged writes `0x59 dispfb1, 0x5a display1, 0x5b dispfb2, 0x5c display2, 0x5f bgcolor` (`gs_frontend.cpp:1564-1583`); struct `GSRegisters` (`include/runtime/ps2_memory.h:202-225`); CRT syscall `GsSetCrt` (`Kernel/Syscalls/System.cpp:6-33`) |
| Host copy | `GS::copyLatchedHostPresentationFrame` packs rows from 640-strided host buffer (`gs_frontend.cpp:607-668`) |
| Upload | `static void UploadFrame(Texture2D&, PS2Runtime*, uint32_t& outWidth, uint32_t& outHeight)` (`ps2_runtime.cpp:452-699`): copies guest frame into 640x512 `s_uploadBuffer` (lines 674-693), `UpdateTexture(tex, s_uploadBuffer.data())` (line 695), returns guest `width`/`height` (normally 640x448) |
| Present | `DrawTexturePro(frameTex, {0,0,srcW,srcH}, dstRect, 0, WHITE)` with `scale = min(screenW/srcW, screenH/srcH)` → letterboxed, nearest-filtered (`ps2_runtime.cpp:7467-7491`) |

So the pipeline is: guest GS renders at native resolution into emulated VRAM (typically 640x448
progressive / 640x448 field-doubled), a pixel copy produces a 640x448 RGBA frame, it is uploaded as a
single raylib texture, and `DrawTexturePro` stretches it letterboxed into whatever window size the
user resized to. Presentation scaling is already resolution-independent; only the sampling filter
is fixed to nearest and the window defaults to 640x448.

Guest tick pacing is separate from present pacing: `EeScheduler` schedules VBlank from a real-time
deadline at `16667 us` period / `500 us` duration (`Kernel/EeScheduler.cpp:35-36`, scheduling at
`151-153`, re-anchoring at `2017-2030`). `SetTargetFPS` only throttles the host present loop.

---

## 1. Native 16:9 widescreen output

### 1a. Presentation-level stretch with aspect modes — RECOMMENDED FIRST PATCH

**What**: choose the destination rectangle in the present loop independently of the 4:3 source
aspect: `4:3` (letterbox, today's behavior), `16:9` / `fill` (stretch to the full window — HUD and
3D both stretch horizontally by 4/3), or `auto` (honor DISPLAY register's native aspect when the game
sets it). Combined with `SetTextureFilter`, a 1280x720/1920x1080 window and F11 fullscreen this is a
complete, low-risk modern presentation with zero effect on guest rendering, VRAM layout, or game logic.

- Difficulty: **low** (single function + init window code).
- Compatibility risk: **none** to guest emulation; visual only (HUD/2D distortion in `fill`).
- Minimal first patch sketch (env-gated, one file, `ps2_runtime.cpp`):

```cpp
// ps2_runtime.cpp — after the frame texture is created (line ~4531)
const char *filterEnv = std::getenv("PS2X_FILTER");          // "nearest" (default) | "linear"
if (filterEnv && std::strcmp(filterEnv, "linear") == 0)
    SetTextureFilter(frameTex, TEXTURE_FILTER_BILINEAR);

// in run(), during init (line ~1095): window presets
int winW = HOST_WINDOW_WIDTH, winH = HOST_WINDOW_HEIGHT;
if (const char *w = std::getenv("PS2X_WINDOW")) {            // e.g. "1280x720" / "1920x1080"
    unsigned a = 0, b = 0;
    if (std::sscanf(w, "%ux%u", &a, &b) == 2 && a >= 320 && b >= 240) { winW = (int)a; winH = (int)b; }
}
unsigned flags = FLAG_WINDOW_RESIZABLE;
if (std::getenv("PS2X_FULLSCREEN")) flags |= FLAG_FULLSCREEN_MODE;
SetConfigFlags(flags);
InitWindow(winW, winH, title);

// in the present path (line ~7473), replacing the fixed letterbox math:
// PS2X_ASPECT: "4:3" (default, current behavior) | "16:9" (fill window, stretch) | "auto"
const char *aspectEnv = std::getenv("PS2X_ASPECT");
const bool stretch = aspectEnv && (std::strcmp(aspectEnv, "16:9") == 0 || std::strcmp(aspectEnv, "fill") == 0);
float dstX, dstY, dstW, dstH;
if (stretch) {
    dstX = 0.0f; dstY = 0.0f; dstW = screenWidth; dstH = screenHeight;
} else {
    const float scale = std::min(screenWidth / srcWidth, screenHeight / srcHeight);
    dstW = srcWidth * scale; dstH = srcHeight * scale;
    dstX = (screenWidth - dstW) * 0.5f; dstY = (screenHeight - dstH) * 0.5f;
}
const Rectangle dstRect{dstX, dstY, dstW, dstH};
```

Optional F11 toggle (`if (IsKeyPressed(KEY_F11)) ToggleFullscreen();`) in the main loop. Because the
window is already resizable and `DrawTexturePro` is resolution-independent, a 16:9 stretch to a
1920x1080 window is the cheapest visible "modern" win: one click-to-fullscreen, crisp linear upscale,
full-width image. HUD distortion is the accepted tradeoff for option (a).

### 1b. True widescreen (widen the projection, not the presentation) — IMPLEMENTED (`PS2X_ASPECT_WIDE`)

Status: implemented in `tools/patches/0001-runtime-diagnostics.patch` (VU1 palette load hook),
verified on the battle scene at deterministic EE VSync tick 1160 (savestate resume) and in live
1280x720 windows. Default off: unset or `0` has zero effect.

What "true widescreen" needs: the guest frame (here 512x448, presented letterboxed inside 640x448)
must contain a **wider horizontal frustum** (horizontally compressed into 4:3), then the present
stage stretches the frame back to 16:9 so world shapes keep their original proportions while the
player sees more scene. This cannot be done by a post-projection transform in the GS: vertices
arrive in screen space (`GSVertex.x/y`, `include/runtime/gs/gs_types.h:103-118`) after the VU1
viewport transform; scaling X there only zooms/crops.

**How the game's 3D projection works (RE summary):**

- The EE composes each complete 4x4 model-view-projection matrix per object/bone and uploads it
  through VIF1. VU1 microcode copies the matrices into the VU data matrix palette at qaddr
  `682..849` (4 qwords = 16 floats per row-vector matrix: stored rows `r0..r3`, output component
  `j = dot(v, column j)`).
- qaddr `682` is a fixed viewport/framebuffer matrix
  `[256,0,0,0 / 0,224,0,0 / 0,0,8388500,17000 / 2048,2048,8388500,17000]` (maps NDC to the
  512x448 12.4-fixed-point screen coordinates).
- Palette slots from qaddr `686` are per-object clip-space matrices. Example captured at tick
  1160: `r0=[0.14672,0.61587,0.95489,-0.95375]`, `r1=[0,2.0534,-0.28867,0.28832]`,
  `r2=[1.6447,-0.054939,-0.085182,0.08508]`, `r3=[266.28,-60.844,-129.29,135.13]` — column 3 is the
  perspective w row (unit view direction + camera distance), so the projection is already baked in
  by the EE. Affine world/skinning matrices keep w column `[0,0,0,1]` and do not match.
- VU1 loads the matrix rows with `LQ vf24..27, 682(vi1)` and multiplies input vertices into clip
  space (VU PC `0x03b8..0x0488`), then clips in clip space (VU PC `0x1928..0x1d50`) and applies the
  viewport transform (`0x0a68`, `0x1c88`). The 3D scene is entirely VU1; the 2D HUD is EE GIF
  (Path2/Path3) and never touches these matrices.

**Hook (runtime):**

- `vu1ApplyWidescreenPaletteLoad()` in `ps2xRuntime/src/lib/vu/ps2_vu1_core.cpp`, called from the
  VU1 lower-unit `LQ`/`LQI`/`LQD` paths (`ps2x_vu1_lower.cpp`, declared in `ps2_vu1_detail.h`).
- When `PS2X_ASPECT_WIDE` is set, every palette row load whose 4-row block passes the perspective
  test (all three upper rows have a non-zero w column, sane homogeneous row 3) has its clip-space
  X coefficient (lane 0 = column 0 of the row-vector matrix) multiplied by **3/4**. That widens the
  horizontal tangent range by 4/3 inside the same 512x448 frame. The palette memory itself is not
  modified; only the value loaded into the VF register is scaled, and with the env unset the helper
  returns on its first branch.
- Combine with the present stretch from 1a (`PS2X_ASPECT=16:9`): stretching 512x448 to 16:9 gives
  pixel aspect 1.5556; with the 3/4 clip X the 3D shapes return to their original 4:3 proportions
  and the extra frustum remains visible at the left/right edges.
- Values: unset or `0` = off; `1` = 3/4 (16:9); a numeric value in `(0.25, 1)` overrides the
  clip-space X multiplier directly (e.g. `0.5625` for wider targets).

**2D HUD/UI aspect refinement — IMPLEMENTED (`PS2X_HUD_ASPECT`, default off):**

- Problem: the projection hook widens 3D inside the 512x448 guest frame, but the 2D HUD stays at
  fixed guest coordinates; the 16:9 present then stretches those 2D pixels horizontally by 4/3
  relative to the 4:3 presentation.
- Hook: the GS frontend now tags each draw with the GIF path that produced it (`processGIFPacket`
  gained a path-aware overload; `GifArbiter` has an optional path callback; the native packed GIF
  DMA fast path is tagged Path3). In `GS::buildDrawBatch` (`gs_frontend.cpp`), when
  `PS2X_HUD_ASPECT` is enabled and `PS2X_ASPECT` is `16:9` or `fill`, 2D primitives on Path2/Path3
  that sit on the top 2D layer (`z >= 0x7FE00000`), lie in the bottom HUD band (`y 320..456`), and
  are small (`width <= 256`, `height <= 128` guest px) have their screen-space X counter-scaled by
  **3/4**. Each primitive is anchored to the edge it sits against: entirely left of centre ->
  scaled about `x=0`; entirely right of centre -> scaled about `x=512`; straddling the centre line
  -> scaled about `x=256`. Full-screen backdrops, gradients and tiled 2D layers (64x32 tiles at
  z 0..65535) are untouched, so 3D scene composition and menu backgrounds do not move. VU1 Path1
  3D draws are never touched.
- Values: unset/`0` = off; `1`/`edge` = 3/4; `center` = scale every eligible HUD primitive about the
  frame centre; numeric in `(0.4, 1)` overrides the X multiplier. No effect unless `PS2X_ASPECT` is
  `16:9`/`fill`; default-off and 4:3 runs are bit-identical.
- `PS2X_HUD_TRACE=1` logs the eligible HUD draws (path/prim/bbox/z) to stderr for auditing.
- Verification (2027-01-02, converted v2 battle state at tick 1160; see `tools/patches/0001`
  regeneration by the coordinator):
  - default 4:3: old build vs new build frames at ticks 1160..1164 bit-identical (SHA-256
    `ae471181aa32` / `76cdd2d645a6` / `732018effa85`, maxdiff 0).
  - 16:9 + `PS2X_ASPECT_WIDE=1`: feature off vs on — rows above the bottom HUD band are
    bit-identical (maxdiff 0, wide 3D frustum preserved); rendered frame difference is confined to
    the HUD band (7825 px, bbox x 328..497 y 361..440).
  - actual battle HUD draw trace (66 right-panel quads at tick 1160): every quad maps to an exact
    width ratio **0.750**; max HUD quad width 200 guest px -> 150 guest px. At 1280x720 that is
    4:3 baseline 200 * 960/512 = **375 px**, 16:9 before fix 200 * 1280/512 = **500 px**, 16:9 with
    fix 150 * 1280/512 = **375 px** (ratio to 4:3 baseline **1.000**).
  - menu state with the flag on: only 12 small bottom-band UI pieces change (bbox x 9..502,
    y 371..436); menu backgrounds/title/buttons/3D regions unchanged.
  - stability: 25 s uncapped run from the battle state with `PS2X_ASPECT=16:9 PS2X_ASPECT_WIDE=1
    PS2X_HUD_ASPECT=1`, alive at kill, 0 missing-target / error lines.
  - artifacts: `docs/media/widescreen_hud_fix_pair.png` (16:9 stretch before fix vs 4:3 reference),
    `docs/media/widescreen_hud_fix_runtime_diff.png` (actual runtime frame diff confined to HUD).
- Limitations:
  - HUD eligibility and the 512x448 frame size are per-title (bottom band, top-2D z layer, small
    primitive bounds derived from `SLPM_660.73`'s EE GIF HUD quads). Other scenes with HUD
    elements outside the bottom band or with sprite-type (prim6) top-layer HUD need the bounds
    widened/re-derived; menus intentionally leave their full-screen backgrounds alone.
  - Because the counter-scale is applied per primitive, a HUD primitive that crosses the centre
    line with part of a left/right-anchored group uses the centre anchor; the captured battle HUD
    panels do not cross the boundary (left panel ends left of 256, right panel starts right of it,
    centre emblem straddles it).

**Exact usage (env-gated; HUD refinement optional):**

```powershell
$env:PS2X_ASPECT_WIDE = "1"     # widen the 3D frustum in the guest frame (VU1 palette hook)
$env:PS2X_ASPECT      = "16:9"  # present-time stretch of the guest frame
$env:PS2X_HUD_ASPECT  = "1"     # optional: keep 2D HUD/UI 4:3 pixel proportions (default off)
$env:PS2X_WINDOW      = "1280x720"   # or 1920x1080 / $env:PS2X_FULLSCREEN = "1"
```

`PS2X_ASPECT_WIDE=1` alone renders the wider 3D frustum squeezed into the 4:3 frame (useful as a
diagnostic); add `PS2X_ASPECT=16:9` for the final 16:9 output.

**Verification (2027-01-01, savestate `savestate_3d_t200k.bin` + minimal recipe env):**

- `docs/media/widescreen_native_raw_pair_tick1160.png` — deterministic guest frames (512x448) at EE
  VSync tick 1160: left baseline, right `PS2X_ASPECT_WIDE=1`. Vertical geometry is identical, the
  wider frustum shows more of the street on both sides, and the HUD 1P/CPU panels keep exactly the
  same frame pixels/positions (2D EE path untouched).
- `docs/media/widescreen_native_16x9_pair_tick1160.png` — same two frames through the present 16:9
  stretch (512x448 -> 1280x720): top is plain 16:9 stretch (fat 3D, stretched HUD), bottom is
  wide + 16:9 (natural 3D proportions, more scene; HUD panels stay anchored at the bottom corners).
- `docs/media/widescreen_native_window_base_16x9.png` / `widescreen_native_window_wide_16x9.png` —
  real 1280x720 `PrintWindow` captures of the runtime window (baseline 16:9 vs wide + 16:9, later
  battle animation frame where the HUD panels have faded).
- Stability: 55 s wall run from the savestate (uncapped) with the feature on — no crash, no
  missing-target, stable scene through the battle animation; baseline frame at tick 1160 is
  bit-identical with the feature off (off = zero effect).

**Limitations:**

- The palette base/range (qaddr `686..849`) and the perspective test come from this title's VU1
  microcode (`SLPM_660.73`); this is per-title runtime RE, not a universal PS2 rule. A rebuilt
  microcode with a different palette layout needs the range re-derived.
- HUD draws stay at fixed frame coordinates for the projection hook; the 16:9 present stretch is
  compensated by the optional `PS2X_HUD_ASPECT=1` GS-frontend counter-scale above (default off;
  full-screen 2D layers stay unstretched and are still stretched 4/3 by present).
- Any EE-side culling using the unscaled matrix could clip objects newly visible at the far sides;
  none observed in the battle-scene frames captured.

---

---

## 2. Resolution upscaling / modern presentation

Findings:

- **Internal resolution scaling in `GSCpuBackend` is not a cheap change.** The software rasterizer
  renders directly into emulated 4 MB GS VRAM in guest coordinates: fixed host frame 640x512
  (`gs_cpu_backend.cpp:560-563`), shared VRAM is addressed by guest page/block base (`fbp`), stride
  `fbw * 64 * bpp` (`4137-4141`), framebuffer writes at guest pixel coordinates via
  `m_vram`/`writeTarget` (`2669-2673`), scissor clamps 0..639/0..447 default (`gs_frontend.cpp:187-189`).
  Rendering at 2x would require a virtual-resolution layer for every framebuffer/page/texture
  address (textures and render targets alias the same VRAM), plus ~4x rasterization cost on CPU
  (already multithreaded bands, `gs_cpu_backend.cpp:874-882`). Difficulty: **very high**; risk:
  **high**. Not recommended during bring-up.
- **Cheap wins at presentation stage** (recommended, all in `ps2_runtime.cpp` + rendering):
  1. **Window defaults**: 1280x720 or 1920x1080 window (currently 640x448, `ps2_runtime.cpp:74-75`)
     plus borderless/fullscreen toggle — see patch 1a.
  2. **Linear filtering** on the 640x448 frame texture: one `SetTextureFilter(frameTex,
     TEXTURE_FILTER_BILINEAR)` (no existing call; raylib default is point). Cheap, softens the
     3x nearest blow-up. Slight softening of pixel art vs crisp nearest — make it env-gated
     (`PS2X_FILTER=nearest|linear`).
  3. **FSR / CAS-style shader** at the present stage is feasible in principle (raylib 5.5 + rlgl is
     already linked, `CMakeLists.txt:78-84`; runtime currently loads no shaders anywhere). But a
     shader pass on a 640x448 source gives limited gain over bilinear; deprioritize until 3D
     rendering is heavy.
  4. **Frame pacing**: currently double-throttled (raylib `SetTargetFPS(60)` and scheduler
     real-time VBlank at 16667 us). `PS2X_UNCAPPED_FPS` only uncaps the present loop, not guest
     speed. A cleaner option is `FLAG_VSYNC_HINT` with `SetTargetFPS(0)` and leaving the scheduler
     as the sole clock; low risk, small gain. `UploadFrame` already skips re-upload when the guest
     tick didn't change (`ps2_runtime.cpp:516-528`), so host present rate above guest rate costs
     little.

---

## 3. Other modern-fix candidates (from existing code)

### 3a. Texture filtering override — easy, high value

The PS2 TEX1 MMAG/MMIN bits are decoded once in `GS::buildDrawBatch`:

- `gs_frontend.cpp:1761-1764`: `mmag = (tex1>>5)&1`, `mmin = (tex1>>6)&7`,
  `batch.state.linearFilter = mmag || mmin==1 || (mmin&4)`.
- Consumed by the software sampler: `MakeTextureSampler` sets `sampler.linear = state.linearFilter`
  (`gs_cpu_backend.cpp:3020`); `PrepareTextureAxis` / `SampleTextureAxes` implement nearest vs
  bilinear (`3090-3177`).

Minimal patch: env override in `buildDrawBatch` (or a backend flag):
`PS2X_TEX_FILTER=ps2|linear|nearest` → force `batch.state.linearFilter = true/false`.
Difficulty: **trivial**; risk: **none** (env-gated; forcing linear on everything matches PCSX2's
"force bilinear" toggle and changes only texture appearance, not geometry/VRAM).

### 3b. Frame cap / uncap / fast-forward

- Present cap: `ps2_runtime.cpp:1105-1112` (`PS2X_UNCAPPED_FPS`).
- Guest speed is locked to wall clock in `EeScheduler`: `kVBlankPeriod = 16667us`,
  `kVBlankDuration = 500us` (`EeScheduler.cpp:35-36`); VBlank reschedules against
  `steady_clock` deadlines and re-anchors when late (`2017-2030`), alarm/timer deadlines also use
  real-time host deadlines (`1159-1178`, `2206`).
- **Fast-forward** therefore needs a speed multiplier on the scheduler's host deadlines (scale
  `kVBlankPeriod`/`kVBlankDuration` and alarm host durations, and audit audio push rate vs.
  resampling). Medium difficulty, medium risk (audio pitch/underrun, game frame-skip logic tied to
  vblank counter is already guest-side and will simply advance faster). `PS2X_UNCAPPED_FPS` today
  is useful only as a diagnostic (matches the comment at `ps2_runtime.cpp:1100-1104`); it does not
  make the game run faster.

### 3c. Save states — absent, hard

No save-state implementation exists anywhere in the runtime (`grep -i "save.?state|SaveState|LoadState"`
over `ps2recomp/ps2xRuntime/src` → zero matches). Only VRAM snapshot helpers exist for
presentation (`SnapshotVram`, `gs_cpu_backend.cpp:58,4205-4244`). A full save state would need:
RDRAM (32 MB) + EE CPU context per thread + `EeScheduler` queues/waits/alarms/vblank position +
GS VRAM + `GSCpuBackend` queue/undo/cache state + IOP subsystem + audio ring + memory card state,
restored atomically against running worker threads (`GSCpuBackend::RasterWorkers`, async queue).
Difficulty: **high**; risk: **high**; defer. A lower-ambition first step is a debug pause + RDRAM
dump for diagnostics, not user-facing states.

### 3d. Controller mapping — small, visible improvement

`ps2_pad.cpp:28-125` (`PSPadBackend::readState`):

- Gamepad path (`IsGamepadAvailable(0)`): fixed raylib button map (lines 48-79), analog axes without
  deadzone (`85-88`), no analog L2/R2 pressure, no per-user remap. Keyboard fallback (lines 92-119)
  is a fixed map (arrows/WASD, X/C/Z/V, Q/E, Shift, Enter, Tab).
- No config file/env mapping; no controller hotplug re-query beyond each poll; only pad port 0.
- Note from issue #1: this title's own statically linked libpad talks to PADMAN over SIF for
  pad detection, so the runtime `scePad*` stubs are not on the title's input path; verify which
  backend actually feeds gameplay input before investing in mapping UI. Low difficulty, low risk.

---

## 4. Recommended first implementation (concrete)

**Patch A — "Modern presentation" (single file, `ps2_runtime.cpp`, env-gated, ~40 lines):**

1. `PS2X_WINDOW=WxH` and `PS2X_FULLSCREEN=1` → `InitWindow` presets (1280x720 default for the
   modern mode; keep 640x448 when unset).
2. `PS2X_FILTER=linear|nearest` → `SetTextureFilter(frameTex, TEXTURE_FILTER_BILINEAR)` after
   `LoadTextureFromImage` (`ps2_runtime.cpp:4531`).
3. `PS2X_ASPECT=4:3|16:9` → present-time destination rectangle (stretch vs letterbox) in
   `ps2_runtime.cpp:7473-7486`.
4. F11 `ToggleFullscreen()` in the main loop; `FLAG_VSYNC_HINT` optional instead of
   `SetTargetFPS(60)`.

All four are presentation-only: guest state, GS emulation, VRAM and timing are untouched, so
compatibility risk is zero and each can be turned off individually.

**Patch B — force-bilinear texture filter (2 lines, `gs_frontend.cpp:1764`):**
`PS2X_TEX_FILTER=linear|nearest` overriding `batch.state.linearFilter`.

**Patch C (after 3D gameplay is stable) — true widescreen:** identify the game's projection matrix
upload (EE `FUN_001612C0` draw walker → VIF1/VU1 path; VU1 `XGKICK` at
`vu/ps2_vu1_core.cpp:845-926`) and scale its X term by 4/3, then present with `PS2X_ASPECT=16:9`.
Requires per-title RE and HUD audit; do not block 1/2 on it.

**Verification**: run with `PS2X_PERF_LOG=1` (existing perf line, `ps2_runtime.cpp:394-439, 468-513`)
to confirm `guest_vps`/`host_fps` unchanged after the present changes, and `PS2X_FRAME_DUMP` to
inspect letterbox vs stretch frames offscreen.

---

## 5. Modern PC hotkeys: rewind, turbo, pause (`PS2X_REWIND`, `PS2X_HOTKEYS`)

Status: implemented (2027-01-02) in the shared runtime tree.

Files:
- `ps2recomp/ps2xRuntime/include/runtime/ps2_rewind.h` and `src/lib/ps2_rewind.cpp` (new):
  rewind config parsing and the in-memory savestate-v2 ring buffer (slot/memory caps, eviction,
  safe disable on allocation/size failure). Added to `ps2_runtime` in
  `ps2recomp/ps2xRuntime/CMakeLists.txt`.
- `ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp`: localized hooks only (keyboard handling at the
  existing F2/F5/F9 block, rewind capture/restore boundary handlers next to quick save/load, one
  GS present-latch reset after restore).
- `ps2recomp/ps2xRuntime/include/runtime/ee_scheduler.h` and `src/lib/Kernel/EeScheduler.cpp`:
  pause gate at VBlank and fast-forward host-deadline scaling. The savestate v2 blob layout is
  unchanged (the transient pause/speed atomics are not serialized).

### 5a. Env vars and hotkeys

| Setting | Default | Meaning |
| --- | --- | --- |
| `PS2X_REWIND=1` | off | Enable the in-memory rewind ring. Unset/`0`: no captures, no `[rewind]` log lines. |
| `PS2X_REWIND_KEY` | `backspace` | Hold to rewind. Accepts `backspace`, `tab`, `space`, `enter`, `escape`, `insert`, `delete`, `home`, `end`, `pageup`, `pagedown`, `up/down/left/right`, `f1..f12`, single letter/digit, punctuation names (`grave`, `minus`, `equal`, `left_bracket`, `right_bracket`, `semicolon`, `apostrophe`, `comma`, `period`, `slash`, `backslash`). |
| `PS2X_REWIND_SECONDS` | `30` | Desired history window in guest seconds (60 VSync ticks/s). Converted to a slot target with the interval. |
| `PS2X_REWIND_INTERVAL_TICKS` | `30` | Guest VSync ticks between snapshots (30 = 0.5 s at 60 Hz). Clamped 1..600. |
| `PS2X_REWIND_SLOTS` | derived | Explicit slot cap override (1..512). Still bounded by the memory cap at capture time. |
| `PS2X_REWIND_MAX_MB` | `500` | Memory cap for the ring in MiB (1..16384). Oldest snapshots are evicted first; a single snapshot larger than the cap disables rewind safely. |
| `PS2X_REWIND_STEP_MS` | `200` | While the key is held, minimum real-time interval between restore steps (30..2000 ms). |
| `PS2X_TURBO_SPEED` | `300` | Fast-forward speed percent (125..1000) applied to guest VBlank/alarm/timer host deadlines while turbo is active. |
| `PS2X_HOTKEYS=0` | hotkeys on | Disables every keyboard hotkey: F2 HUD, F3 perf overlay, F4/Tab turbo, F5/F9 quick save/load, F11 fullscreen, F12 screenshot, P pause, and the rewind key. With `PS2X_REWIND=1` this also leaves background capture inactive (logged). |

Default hotkeys (all active unless `PS2X_HOTKEYS=0`):
- **Hold Backspace** (or `PS2X_REWIND_KEY`) while playing: step backward through the ring, then
  release to resume from the restored snapshot.
- **P**: pause/resume emulation (freezes the EeScheduler at the next VBlank; the window keeps
  presenting the last frame and stays responsive).
- **F4**: toggle turbo; **hold Tab**: turbo while held (released back to the F4 state / normal).
- Existing keys unchanged: **F2** HUD, **F3** perf overlay, **F5** quick save, **F9** quick load,
  **F11** fullscreen, **F12** screenshot.

### 5b. Rewind mechanics

- While `PS2X_REWIND=1`, the host loop requests a state stop at the next VBlank once
  `currentVSyncTick() >= nextCaptureTick` (first snapshot at the first VBlank after startup/load,
  then every `PS2X_REWIND_INTERVAL_TICKS` guest ticks). At the VBlank boundary the game thread is
  joined, `captureSavestateBlob()` runs in memory (~12-18 ms for the ~48.8 MB battle blob), the
  blob is stored in the ring, and the same state continues in a fresh game thread
  (`attachExecutorThread`, the quick-save continuation path).
- Ring sizing: one v2 blob is ~48.8 MB (battle state) to ~57.4 MB (early boot). With the default
  `PS2X_REWIND_SECONDS=30` and interval 30 the desired count is 60 slots, but the default 500 MiB
  cap bounds the live ring to **10 snapshots = 465.5 MiB** (evicting the oldest on each new
  capture). `PS2X_REWIND_SECONDS=5` (10 slots) or `PS2X_REWIND_SLOTS` + `PS2X_REWIND_MAX_MB`
  adjust the tradeoff directly.
- Fail-safe: if a capture fails, a snapshot alone exceeds the cap, or the deque/vector allocation
  throws `std::bad_alloc`, the controller logs `[rewind] disabled: ... (ring cleared, emulation
  continues)`, drops the ring, and the game keeps running without rewind.
- Rewind press: a rewind key press is latched even while a periodic capture stop is pending and
  overrides it. At the stop boundary the newest snapshot strictly older than the live tick is
  restored (`restoreSavestateBlob`), then the host enters a small present loop that draws the
  restored frame with a `REWIND n/N tick T (release to resume)` overlay. While the key stays down,
  every `PS2X_REWIND_STEP_MS` the next older snapshot is restored (ticks strictly decrease; at
  slot 0 it keeps showing the oldest snapshot). On release the newer snapshots are dropped
  (`keepUpTo`, the resumed timeline diverges), the next capture is scheduled at
  `restored_tick + interval`, and normal execution resumes from that state.
- Restore safety: after each restore the same host-side cleanup as quick load runs
  (`resetMpegStubState`, `m_audioBackend.stopAll()`), and a forced GS host-presentation re-latch
  makes the restored VRAM frame upload immediately even if the restored tick equals the last
  presented tick. No restore crashed across multi-step hold loops; `missing-target` stayed 0.
- During the rewind hold loop the normal postfx/upscaler path is bypassed in favor of a minimal
  aspect-aware `DrawTexturePro` + overlay; the regular present path resumes on release.

### 5c. Turbo and pause mechanics

- **Turbo**: `F4` toggles `turboToggle`; `Tab` is checked with `IsKeyDown`. When the effective
  state changes, the runtime calls `SetTargetFPS(0)` (turbo on) or restores the base cap
  (`SetTargetFPS(60)`, or `0` when `PS2X_UNCAPPED_FPS` is set) and calls
  `EeScheduler::setSpeedPercent(PS2X_TURBO_SPEED)` (100 when off). The scheduler scales the host
  deadlines of VBlank start/end scheduling, EE alarm scheduling, the timer deadline wait, and
  restored-deadline rebuilds by `100/percent`; guest cycle deadlines stay unchanged, so guest
  semantics are identical, only wall-clock pacing shrinks. State is logged on every transition:
  `[turbo] on target_fps=0 speed_percent=300 guest_vps=180`.
- **Pause**: `P` calls `EeScheduler::requestPauseAtNextVSync()`. At the next VBlank, after the
  VBlank event is processed (tick increments, vsync flag/callback/IRQ as usual), the scheduler sets
  `m_paused`; `run()` blocks in `waitWhilePaused()` on the existing event condition variable
  before running guest threads. A same-tick state stop wins over pause. The host loop never
  stops: it keeps polling hotkeys and presenting the cached frame (no new latch because the guest
  tick is frozen). `P` again calls `resumeFromPause()`, which clears the flag and notifies; the
  next VBlank deadline re-anchors to now. Logs: `[pause] requested tick=...`,
  `[pause] paused tick=...`, `[pause] resumed tick=...`.

### 5d. Verification (2027-01-02, `build/game_r5900`)

- Base smoke 20 s, clean env (all lane envs unset): alive at kill, `loadfile=9`, `missing=0`,
  `[rewind]` lines `0`.
- Rewind (loaded `%TEMP%\opencode\savestate_3d_v2.bin`, tick 1095; `PS2X_REWIND=1`,
  `PS2X_REWIND_INTERVAL_TICKS=3`, `PS2X_REWIND_STEP_MS=200`, Backspace posted via `PostMessage`
  WM_KEYDOWN/WM_KEYUP, held 0.9-1.2 s): 13 captures logged (ring capped at
  `slot=9/10`, `ring_bytes=488088810`, `mem_mb=465.478`), `[rewind] step=1..5` walked ticks
  `1128 -> 1124 -> 1120 -> 1116 -> 1112 -> 1108` (restore_ms 7.4-10.3), then
  `[rewind] release at slot=3/7`, `[rewind] resumed slot=3/3 tick=1108 snapshots=4`, followed by
  new captures at ticks 1112, 1116, ...; alive, `missing=0`. Default interval 30 run also
  captured at tick 1096 and rewound `1124 -> 1096` and resumed.
- Memory cap fail-safe (`PS2X_REWIND_MAX_MB=16`): `[rewind] disabled: snapshot 48808881 bytes
  exceeds cap 16777216 (ring cleared, emulation continues)`, alive, `missing=0`.
- Slot cap (`PS2X_REWIND_SLOTS=2`): ring evicted to 2 entries (`slot=1/2`, ~93.1 MiB), 2-step
  rewind `1113 -> 1112 -> 1108`, resumed and captured again; `missing=0`.
- `PS2X_HOTKEYS=0` with `PS2X_REWIND=1`: Backspace/P/F4/F5 posted, 0 captures, 0 rewind/pause/
  turbo/quick events, alive, `missing=0`.
- Pause/turbo (loaded v2 state, `PS2X_PERF_LOG=1`): `[pause] requested tick=1119`,
  `[pause] paused tick=1120`; perf line 3 s later still `vsync=1120 guest_vps=5.0 host_fps=57.7`
  (tick frozen); `[pause] resumed tick=1120`. `[turbo] toggle=on (F4)` ->
  `[turbo] on target_fps=0 speed_percent=300 guest_vps=180`; perf `host_fps=1240.4` vs 57.7
  before; `[turbo] off target_fps=60 speed_percent=100 guest_vps=60`; Tab hold produced
  `[turbo] on ... (Tab)` / `[turbo] off`; `missing=0`, alive at kill.

### 5e. Caveats

- This shared build is guest-tick CPU-bound around ~7-10 guest ticks/s in the measured boot and
  v2 battle state (perf `guest_vps` flattens near 7-10 even with `PS2X_UNCAPPED_FPS`). Turbo
  therefore reliably uncaps the host present loop (`host_fps` 57 -> 850-1470) and scales the
  scheduler's host deadlines, but `guest_vps` only rises above baseline when the guest is not
  CPU-bound; the `guest_vps=180` value in the `[turbo] on` log is the target rate at 60 Hz x 300%,
  not a measurement. On a host that reaches 60 guest vps the same scaling targets 180 vps at the
  default 300%.
- Periodic capture joins/restarts the game thread every interval and spends ~12-18 ms capturing
  in memory, so with `PS2X_REWIND=1` expect a small host hitch at each capture boundary (default
  every 30 guest ticks). Rewind is in-memory only; ring contents do not survive process exit.
- Tab is also in the fixed keyboard pad fallback map (R2); use `PS2X_HOTKEYS=0` or avoid Tab for
  turbo when playing by keyboard without a gamepad.
- Turbo can raise audio push rate relative to device consumption; the existing audio ring drops
  latency frames rather than blocking (observed `audio_dropped_frames=+0`, occasional underruns).
- `PS2X_REWIND_KEY` custom names other than the listed aliases fall back to Backspace. Rewind
  hotkey/capture is disabled while `PS2X_HOTKEYS=0`, while paused, and during quick save/load.
- The `[pause]`/`[turbo]`/`[rewind]` lines go to stderr and can interleave with the game thread's
  own stderr diagnostics at byte granularity.

---

## 6. Presentation post-processing presets, F12 screenshots, and F3 performance overlay

Status: implemented 2027-01-02 in new files
`ps2recomp/ps2xRuntime/include/runtime/ps2_postfx.h` and
`ps2recomp/ps2xRuntime/src/lib/ps2_postfx.cpp`, with minimal hooks in `ps2_runtime.cpp` (init after
the upscaler/gamma setup, capture/present around the existing present draw, post-`EndDrawing`
screenshot save, F3/F12 inside the shared hotkey block) and one source entry in
`ps2recomp/ps2xRuntime/CMakeLists.txt`. All features are off by default: with `PS2X_SHADER`,
`PS2X_PERF_OVERLAY`, `PS2X_SCREENSHOT_DIR` and `PS2X_SCREENSHOT_AT_TICK` unset there is no
shader, no render target, no extra pass, and no new log lines.

### 6a. Post-processing shader presets (`PS2X_SHADER`)

```powershell
$env:PS2X_SHADER = "crt"       # none (default) | crt | scanlines | fxaa | sharpen | bloom
$env:PS2X_UPSCALER = "fsr"     # optional; composes with every upscaler mode
$env:PS2X_WINDOW = "1280x720"
```

- **Env name**: `PS2X_SHADER` (one clear variable; aliases accepted: `off`/`0`/`none` = off,
  `scanline` = `scanlines`, `aa` = `fxaa`, `rcas` = `sharpen`; values are case-insensitive).
  Unknown values log `[postfx] ignoring invalid PS2X_SHADER=<v> (valid: none,crt,scanlines,fxaa,sharpen,bloom)`
  and leave post-processing off.
- **Pipeline position**: after upscaling/present. When a preset is active, the existing present
  code (nearest/linear/integer, FSR/EASU shader, gamma/brightness shader or tint) draws into a
  window-sized off-screen `RenderTexture2D` instead of the window; after that draw the capture
  target is presented full-screen through one inline GLSL 330 fragment shader (`u_mode` selects
  the pass). The render target is recreated automatically on window resize and F11/fullscreen
  toggles. Present result is therefore: guest frame -> upscaler (+ gamma) -> postfx -> HUD/toast/
  perf overlay -> window. Overlay and HUD are not processed by CRT/FXAA.
- **Presets** (all operate in output/window pixels, sampling the upscaled frame 1:1):
  - `crt` — barrel curvature (`k = 0.045` in normalized coords; outside samples return black),
    2-px-period scanlines (30% depth), RGB phosphor triad mask (3-px column phase, blended 42%),
    vignette (`smoothstep(1.25, 0.35, r)` scaling to 0.55 at the corners).
  - `scanlines` — 2-px-period scanlines (sin, 32% depth), no curvature/mask/vignette.
  - `fxaa` — edge-directed luma FXAA (3.11-style neighborhood direction, reduced-direction clamp
    and `rgbA`/`rgbB` luma validation) at window resolution.
  - `sharpen` — RCAS-like contrast-adaptive sharpening: 9-tap neighborhood, local luma contrast
    drives amplitude (1.15 max), result clamped to the local 3x3 min/max.
  - `bloom` — bright pass (luma > 0.55 soft knee) from 17 taps (center + 8 directions x two
    radii 1.5 px / 3.5 px), additive glow (`* 1.35`) on the base image, clamped.
- **Logs / fallback**: success logs `[postfx] preset=<name> shader=ok`; explicit
  `PS2X_SHADER=none` logs `[postfx] preset=none`. Shader compile failure logs
  `[postfx] preset=<name> shader=compile_failed fallback=direct` and the normal direct present
  path continues unchanged (same pattern as the upscaler). A render-target creation failure logs
  `[postfx] render_target=failed size=WxH fallback=direct` and skips the postfx pass for the rest
  of the run.
- **Composition**: verified with default present, `PS2X_UPSCALER=fsr` (`fxaa`), and
  `PS2X_UPSCALER=easu` (`sharpen`); the postfx FBO captures whichever path the present block
  took. `PS2X_ASPECT`/`PS2X_ASPECT_WIDE`/`PS2X_HUD_ASPECT`/`PS2X_GAMMA`/`PS2X_BRIGHTNESS` are
  unchanged and compose before the postfx pass.

### 6b. Performance overlay (`PS2X_PERF_OVERLAY=1`, F3)

- `PS2X_PERF_OVERLAY=1` (also `on`/`true`/`yes`) starts with the overlay enabled and logs
  `[perf] overlay=1 source=env`. F3 toggles it at runtime and logs
  `[perf] overlay=1 (F3)` / `[perf] overlay=0 (F3)`.
- Small semi-transparent (`Color{0,0,0,150}`) top-left box drawn with raylib `DrawRectangle` +
  `DrawText` (default bitmap font 14 px), three lines:
  1. `FPS <GetFPS()>  frame <GetFrameTime()*1000> ms`
  2. `tick <guest VBlank tick>  scale <dstRect.width/srcWidth>x  <active src WxH>`
  3. `upscaler <PS2X_UPSCALER or none>  shader <PS2X_SHADER or none>`
- First draw after enabling logs one line: `[perf] draw fps=... frame_ms=... tick=... scale=...
  source=640x448 upscaler=none shader=crt`. No draw logs when disabled.
- The overlay is drawn after the postfx pass and before toast/debug UI; it may overlap the F2 HUD
  (both top-left).

### 6c. Screenshot hotkey (F12) and test hook

- F12 saves the current presented window framebuffer (postfx, HUD, overlay included) to
  `<exe dir>/screenshots/fma3_YYYYMMDD_HHMMSS.png` (local time; `_1`, `_2` suffix if a file with
  the same second already exists). `PS2X_SCREENSHOT_DIR=<dir>` overrides the directory (created
  recursively if missing; relative paths resolve against the process working directory, `game\`).
- Implementation: after `EndDrawing()`, `LoadImageFromScreen()` (raylib `rlReadScreenPixels`,
  uses actual render size incl. HighDPI scale) + `ExportImage(path, ".png")`; does not use
  raylib's `TakeScreenshot()` because that strips directories to the file name. Works in
  windowed and borderless fullscreen (`PS2X_FULLSCREEN=1`) modes.
- Success log is one atomic `fwrite` line: `[screenshot] saved path=<abs path> size=<W>x<H>
  bytes=<N>`; failures log `[screenshot] failed ... reason={read_failed|write_failed}` (or
  `dir=... error=...`). `PS2X_SCREENSHOT_DIR` itself is not logged.
- Test hook: `PS2X_SCREENSHOT_AT_TICK=<guestTick>` logs `[screenshot] auto tick=<N>` at startup
  and captures once, after `EndDrawing()`, on the first frame where the live guest VSync tick is
  `>= N` (same directory resolution and log line as F12). Useful for deterministic savestate
  captures; unset by default.
- Hotkeys F3 and F12 are checked inside the existing central `if (hotkeysEnabled)` block in
  `ps2_runtime.cpp` (so both respect `PS2X_HOTKEYS=0`), with a single `IsKeyPressed` per key; F12
  only sets a per-frame flag and the save runs after `EndDrawing()`. No double-trigger path.

### 6d. Env / hotkey summary

| Name | Values | Default | Effect |
| --- | --- | --- | --- |
| `PS2X_SHADER` | `none,crt,scanlines,fxaa,sharpen,bloom` | unset = none | postfx preset at present (after upscaler) |
| `PS2X_PERF_OVERLAY` | `1`/`on`/`true`/`yes` or `0` | off | start with F3 perf overlay enabled |
| `PS2X_SCREENSHOT_DIR` | directory path | `<exe dir>/screenshots` | F12 / auto-tick PNG destination |
| `PS2X_SCREENSHOT_AT_TICK` | guest VSync tick `N` | unset | one-shot screenshot when guest tick `>= N` |
| F3 | hotkey | off | toggle performance overlay (disabled by `PS2X_HOTKEYS=0`) |
| F12 | hotkey | — | save PNG screenshot (disabled by `PS2X_HOTKEYS=0`) |

### 6e. Verification (2027-01-02, `build/game_r5900`, `ps2EntryRunner.exe SLPM_660.73`, cwd `game\`)

- Base smoke 20 s, clean env (all lane envs unset): alive at kill, `loadfile=9`, `missing=0`,
  `[postfx]`/`[perf]`/`[screenshot]` lines `0`, stderr 1493 lines / stdout 576 lines.
- Each preset, fresh boot, `PS2X_WINDOW=1280x720`, 15 s: `crt` -> `[postfx] preset=crt shader=ok`;
  `scanlines` -> `... scanlines shader=ok`; `fxaa` + `PS2X_UPSCALER=fsr` ->
  `[present] upscaler=fsr shader=ok` + `[postfx] preset=fxaa shader=ok`; `sharpen` +
  `PS2X_UPSCALER=easu` -> `[present] upscaler=easu shader=ok` + `[postfx] preset=sharpen shader=ok`;
  `bloom` -> `... bloom shader=ok`. All runs alive at kill (~1485-1497 stderr lines), no
  `compile_failed`, no error/exception lines.
- Overlay + postfx screenshot (loaded `%TEMP%\opencode\savestate_3d_v2.bin`, restored tick 1095;
  window 1280x720; `PS2X_SHADER=crt`; `PS2X_PERF_OVERLAY=1`; `PS2X_SCREENSHOT_AT_TICK=1170`):
  `[postfx] preset=crt shader=ok`, `[perf] overlay=1 source=env`,
  `[perf] draw fps=0 frame_ms=0 tick=1095 scale=1.60714 source=512x448 upscaler=none shader=crt`,
  `[screenshot] saved path=...\fma3_20270102_041345.png size=1280x720 bytes=85338`; captured PNG
  shows curved CRT frame, scanline/mask/vignette and the three-line overlay top-left
  (`FPS 59 frame 16.7 ms`, `tick 1161 scale 1.61x 512x448`, `upscaler none shader crt`).
- F12 hotkey (loaded v2 state, window 1280x720, `PS2X_SHADER=scanlines`,
  `PS2X_SCREENSHOT_DIR=%TEMP%\postfx_test\shots_f12`): WM_KEYDOWN/WM_KEYUP F12 posted to the
  GLFW window (`PS2-Recomp | SLPM_660.73`) at t=4 s ->
  `[screenshot] saved path=...\fma3_20270102_041548.png size=1280x720 bytes=74730` (non-empty
  PNG, 1280x720).
- F3 hotkey (loaded v2 state, window 1280x720, no overlay env; F3 posted twice, 1 s apart):
  `[perf] overlay=1 (F3)` -> `[perf] draw fps=1800 frame_ms=16.6668 tick=1121 scale=1.60714
  source=512x448 upscaler=none shader=none` -> `[perf] overlay=0 (F3)`.
- Fullscreen + default directory (`PS2X_FULLSCREEN=1`; window `2560x1421 fullscreen=1`;
  `PS2X_SHADER=scanlines`; v2 state; `PS2X_SCREENSHOT_AT_TICK=1105`; `PS2X_SCREENSHOT_DIR`
  unset): saved `<exe dir>\screenshots\fma3_20270102_042252.png`, 2560x1421, 156,649 bytes.

### 6f. Caveats

- Postfx adds one window-sized offscreen render target and one extra fullscreen textured quad
  only while a preset is active. The bloom pass is 17 texture taps at window resolution; CRT and
  scanlines are 1 tap; FXAA uses up to 8 taps plus 5 samples when the edge threshold passes.
- Scanlines and the phosphor mask are generated in output pixels, not guest scanlines; their
  apparent density changes with window resolution (2-px scanline period, 3-px RGB mask period)
  and CRT's curvature samples the FBO bilinearly while other presets sample 1:1 texel-aligned.
- `PS2X_SCREENSHOT_AT_TICK` compares against the live guest VSync tick; on CPU-bound runs guest
  ticks advance slowly (~7-10/s observed), so a target far above the restored tick can take
  seconds or never arrive within a short smoke run. It is one-shot per process.
- Screenshot capture reads the window framebuffer after `EndDrawing()`, so it includes the F2 HUD,
  F3 overlay, toast, and any debug UI visible at that instant. At HighDPI scale the PNG size
  follows `GetWindowScaleDPI`.
- Overlay numbers (`GetFPS()`, `GetFrameTime()`) are host present-loop values; the guest tick is
  the live EE VSync tick, which can stay flat while the guest is CPU-bound or paused.

---

## 7. Modern display options: FOV scaling, frame pacing/vsync, gamma/brightness

Status: implemented 2027-01-02 in the shared `ps2recomp/ps2xRuntime` tree (built with
`tools\build_game.bat game_r5900`). All features are env-gated and default-off: with the new
env vars unset, no new log lines are emitted and 4:3 frames are bit-identical to the
pre-change build.

New module: `ps2xRuntime/src/lib/ps2_display_opt.{h,cpp}` — lazy one-shot env parsing for FOV,
pacing, and gamma/brightness, plus the shared `[display]` log values. Added to the
`ps2_runtime` target in `ps2xRuntime/CMakeLists.txt`.

### 7a. Vertical / horizontal FOV (`PS2X_FOV`, `PS2X_FOV_Y`, `PS2X_FOV_X`, `PS2X_FOV_REF`)

Hook: `vu1ApplyWidescreenPaletteLoad()` (`src/lib/vu/ps2_vu1_core.cpp`) now scales the
clip-space **Y** coefficient in addition to clip-space **X** on the same perspective palette
rows (qaddr `686..849`, same perspective test as §1b): `words[0]` (lane 0 = column 0 = clip X)
is multiplied by the `PS2X_ASPECT_WIDE` factor and the `PS2X_FOV_X` clip multiplier;
`words[1]` (lane 1 = column 1 = clip Y) is multiplied by the vertical clip multiplier. Both
compose multiplicatively. Only the value loaded into the VF register is scaled; VU1 data
memory is not modified. When no wide/FOV env is set the helper returns on its first branch
(bit-identical default). `w` (column 3) and depth are untouched, so only the projection tangent
range changes and the VU1 clip-space `|x|<=w` / `|y|<=w` clipping still bounds the 448-line
frame. HUD/2D is EE GIF Path2/Path3 and never passes through VU1.

Mapping (`clip_y_multiplier = k_user / k_default`, `k = 1/tan(fov/2)`):

| Env | Meaning | Clip multiplier applied |
| --- | --- | --- |
| `PS2X_FOV=<factor>` (0.25..4.0; numeric `< 5`) | vertical FOV factor vs. title default (`1.25` = 25% wider; `0.8` = narrower) | `1 / factor` |
| `PS2X_FOV=<deg>d` / `<deg>deg` / numeric `>= 5` (10..150) | absolute vertical FOV in degrees against `PS2X_FOV_REF` (default 60 deg) | `tan(ref/2) / tan(fov/2)` |
| `PS2X_FOV_Y=<factor>` (0.25..4.0) | same factor mode as `PS2X_FOV`; overrides `PS2X_FOV` if both set | `1 / factor` |
| `PS2X_FOV_X=<factor>` (0.25..4.0) | horizontal FOV factor; composes with `PS2X_ASPECT_WIDE` (0.75) | `1 / factor` |
| `PS2X_FOV_REF=<deg>` (10..150) | reference default vertical FOV used only for degree mode | — |

A larger factor / degree value widens the FOV (multiplier `< 1` moves vertices toward the
frame centre about viewport centre (256,224), revealing more scene at the edges); `< 1`
narrows (zoom in); `1.0` is an exact no-op. Invalid/out-of-range values are ignored, logged
(`[display] ignoring ...`), and leave multiplier 1.0. One log line when any FOV env is present:
`[display] fov_y_clip_mult=<f> fov_x_clip_mult=<f> (1.0=default, <1 widens)`.
The title's baked vertical FOV constant is not read by the runtime, so degree mode is relative
to `PS2X_FOV_REF` (default 60 deg); factor mode (`PS2X_FOV=1.25` / `PS2X_FOV_Y=1.25`) is exact
and reference-independent.

**FOV verification (2027-01-02, v2 battle state `%TEMP%\opencode\hud169\battle_real_v2.bin`,
tick 1160, p1~35,600, 3D active; frame dumps 512x448):**
- `PS2X_FOV=1.25` -> `[display] fov_y_clip_mult=0.8 fov_x_clip_mult=1`: wider vertical frustum
  (blue sky above the building, extra foreground below, characters smaller vertically),
  geometry sane, no clipping artefacts.
- `PS2X_FOV=75d` -> `fov_y_clip_mult=0.752417` (`tan 30 / tan 37.5`): wider than `1.25`
  (top-60-row sky pixels ~9,600 vs ~2,100 at `1.25`; base frame 0).
- `PS2X_FOV_X=1.2` -> `fov_x_clip_mult=0.833333`: horizontal frustum widens only (extra wall
  and light visible on the left, characters shift toward centre, vertical framing unchanged).
- `PS2X_ASPECT_WIDE=1 PS2X_ASPECT=16:9 PS2X_FOV_Y=1.2` ->
  `fov_y_clip_mult=0.833333 fov_x_clip_mult=1`: both hooks active simultaneously (clip X
  * 0.75 from wide plus clip Y * 0.833 from FOV); combined wider scene, geometry sane.
- Default 4:3 check: `%TEMP%\opencode\savestate_3d_v2.bin` frames ticks 1158..1164 are 7/7
  SHA-256 identical to the pre-change build (e.g. tick 1158 `E7739625...`); on
  `battle_real_v2.bin` the default frames match the old `build/wide_priv` 4:3 frames
  (`732018ef`, `3576f4e6`, `e1140e3c` at corresponding ticks).
- Savestate note: `%TEMP%\opencode\savestate_3d_v2.bin` on the current shared-tree build runs
  with `p1=0` in `[run:tick]` and dumps ~94.7% black frames, so it was used only for the
  default 4:3 bit-identical check; live 3D geometry was verified on `battle_real_v2.bin`.
- HUD note: in the battle v2 state on the current shared tree the 2D HUD layer is present only
  in the savestate-queued tick-1160 frame and is not redrawn for later ticks in any run (base
  or feature), so HUD-pixel equality across FOV frames could not be asserted from this state;
  the default tick-1160 frame containing the HUD is bit-identical with FOV envs unset. The
  hook only touches VU1 palette loads (Path1 3D), never EE GIF Path2/Path3 (§1b).

### 7b. Frame pacing and vsync (`PS2X_FPS_LIMIT`, `PS2X_VSYNC`; legacy `PS2X_UNCAPPED_FPS`)

Hook: `PS2Runtime::initialize()` (`ps2_runtime.cpp`) adds `FLAG_VSYNC_HINT` before
`SetConfigFlags`/`InitWindow` when `PS2X_VSYNC=1`, and always calls `SetTargetFPS(fps_limit)`
replacing the old hardcoded 60 / `PS2X_UNCAPPED_FPS` branch. Resolution order:
1. `PS2X_FPS_LIMIT=<n>` (integer 0..1000; `0` = uncapped) when valid;
2. else legacy `PS2X_UNCAPPED_FPS` present (any value) -> 0 (old behavior preserved);
3. else `PS2X_VSYNC=1` -> 0 (vsync drives the present loop, no double cap);
4. else 60.

`PS2X_VSYNC=0|1` toggles `FLAG_VSYNC_HINT`; invalid values are logged and treated as 0.
`SetTargetFPS` only throttles the host present loop; guest EE VBlank pacing (`EeScheduler`,
16667 us) is unchanged. When `PS2X_FPS_LIMIT` or `PS2X_VSYNC` is present, one line is logged:
`[display] fps_limit=<n> vsync=<0|1>`; legacy `PS2X_UNCAPPED_FPS` alone emits no `[display]`
line.

**Pacing verification (fresh boot, `PS2X_PERF_LOG=1`, host_fps from the 5 s `[perf]` lines):**

| Envs | `[display]` log | measured host_fps |
| --- | --- | --- |
| none | (none) | 58.5 / 57.6 |
| `PS2X_FPS_LIMIT=30` | `fps_limit=30 vsync=0` | 29.7 / 30.0 |
| `PS2X_FPS_LIMIT=0` | `fps_limit=0 vsync=0` | 2534.6 |
| `PS2X_VSYNC=1` | `fps_limit=0 vsync=1` | 58.5 |
| `PS2X_VSYNC=1 PS2X_FPS_LIMIT=45` | `fps_limit=45 vsync=1` | 43.9 / 44.6 |
| `PS2X_UNCAPPED_FPS=1` | (none) | 1722.5 |
| `PS2X_FPS_LIMIT=abc PS2X_VSYNC=2` | invalid logs + `fps_limit=60 vsync=0` | 58.3 |

Guest tick rate (`guest_vps`) in the same boot windows was unchanged by host pacing
(~9.4 at 30 fps vs ~9.4 at 60 fps), confirming pacing only throttles presentation.

### 7c. Gamma and brightness (`PS2X_GAMMA`, `PS2X_BRIGHTNESS`)

Hook: present pass in `ps2_runtime.cpp`. `PS2X_GAMMA` in 0.5..2.0 (default 1.0; output
`pow(clamp(rgb * brightness, 0, 1), 1 / gamma)`, values `> 1` brighten midtones) and
`PS2X_BRIGHTNESS` in 0.5..1.5 (default 1.0, applied before gamma). Identity values skip
shader work (`shader=identity`).
- When `PS2X_UPSCALER=fsr|easu` compiled its shader, the upscale fragment shader gained
  uniforms `u_postOn`, `u_gamma`, `u_brightness`; the post block is guarded by
  `if (u_postOn > 0.5)` so streaming `u_postOn = 0` leaves the default output path unchanged.
  Log: `[display] gamma=<g> brightness=<b> shader=upscaler_post`.
- Otherwise a minimal standalone fragment shader (`kPresentGammaFragmentShader`) is compiled
  and used for the present `DrawTexturePro`. Log: `... shader=gamma ok`.
- If the gamma shader fails to compile, the present falls back to `DrawTexturePro` color tint
  `Color{round(clamp(brightness,0,1)*255), ..., 255}` (brightness <= 1 only, gamma ignored) and
  logs `shader=gamma compile_failed fallback=tint gamma_ignored=1 brightness_max=1.0`.
- Composition with postfx (`PS2X_SHADER`, §6): the gamma pass runs inside `ps2x_postfx`'s
  capture region (between `begin_capture()` and `end_capture_and_present()`), so postfx
  presets apply on top of the gamma-corrected frame; with postfx off the result is presented
  directly.

**Gamma verification (fresh boot):**
- `PS2X_GAMMA=1.4 PS2X_BRIGHTNESS=1.1` -> `[display] gamma=1.4 brightness=1.1 shader=gamma ok`,
  no crash, host_fps 58.7.
- `PS2X_UPSCALER=fsr PS2X_GAMMA=1.4 PS2X_BRIGHTNESS=1.1` -> `[present] upscaler=fsr
  shader=ok` + `[display] gamma=1.4 brightness=1.1 shader=upscaler_post`, host_fps 58.4.
- `PS2X_GAMMA=5 PS2X_BRIGHTNESS=0.1` -> both rejected as out-of-range,
  `[display] gamma=1 brightness=1 shader=identity`, host_fps 58.2.
- The tint fallback path was not triggered on this GL driver (both shaders compiled); it
  remains as a compile-failure safety net.

### 7d. Files changed and verification summary

- `ps2xRuntime/src/lib/ps2_display_opt.h`, `ps2xRuntime/src/lib/ps2_display_opt.cpp` (new):
  env parsing and log values for FOV, pacing, gamma/brightness.
- `ps2xRuntime/src/lib/vu/ps2_vu1_core.cpp`: `vu1ApplyWidescreenPaletteLoad()` scales lane 1
  by the vertical clip multiplier and lane 0 by `PS2X_FOV_X` x `PS2X_ASPECT_WIDE`; early return
  when all default.
- `ps2xRuntime/src/lib/ps2_runtime.cpp`: pacing/vsync in `initialize()`; gamma shader and
  post uniforms in present setup/draw; one-shot `[display]` logs gated on envs.
- `ps2xRuntime/CMakeLists.txt`: added `src/lib/ps2_display_opt.cpp` to `ps2_runtime`.
- `docs/modern-pc-features.md`: this section.
- Backups of edited files: `%TEMP%\displayopt_bak\`.
- Build: `tools\build_game.bat game_r5900 "...\recomp_out_r5900"` -> `GAME_BUILD_OK`.
- 20 s base smoke, all envs unset: 9 IRX loaded, 0 missing-target lines, no crash,
  0 `[display]` log lines.

### 7e. Caveats

- FOV factors scale clip-space X/Y of every palette matrix passing the perspective test (same
  per-title palette range qaddr 686..849 as `PS2X_ASPECT_WIDE`). EE-side culling using the
  unscaled matrix could clip objects newly visible at the top/bottom (or sides) at larger FOV
  factors; none observed at `1.25` / `75d` in the battle frame.
- Degree mode is relative to `PS2X_FOV_REF` (default 60 deg); the title's true baked vertical
  FOV was not measured. Use factor mode for exact relative scaling.
- `PS2X_ASPECT_WIDE` still governs the widescreen X factor (0.75 or custom) and is not repeated
  in the `[display]` line; `PS2X_FOV_X` multiplies on top of it.
- `FLAG_VSYNC_HINT` pacing depends on the desktop compositor/driver honoring swap interval
  (host_fps 58.5 measured at `PS2X_VSYNC=1` without an explicit limit).
- Gamma/brightness operate on the 8-bit guest frame in the present shader and clamp to [0,1]
  before gamma; the tint fallback cannot brighten above 1.0 or apply gamma.
- During verification other agents' concurrent runs/builds in the shared tree caused large
  process-start latency and CPU contention; pacing numbers are from the `[perf]` 5 s lines and
  repeat consistently (`PS2X_FPS_LIMIT=30` measured 29.7/30.0).
