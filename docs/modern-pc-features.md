# Modern PC features — runtime anchors, feasibility, and first patch

Status: engineering plan plus implemented presentation upscaler (see "Implemented" section below;
patch 0001 now carries the `PS2X_UPSCALER` present path). Survey anchors reference
`ps2recomp/ps2xRuntime` (gitignored upstream clone) at main `2a51030`.
Target: Fullmetal Alchemist 3 (SLPM-66073), custom compatibility runtime with raylib/OpenGL window,
software GS rasterizer (`GSCpuBackend` / `GS` frontend), VU1 interpreter.

Priority order: **1) presentation-level 16:9 → 2) modern presentation/upscale → 3) cheap overrides
(texture filter, fullscreen/frame cap) → 4) true 3D widescreen (deferred, needs guest/VU1 RE) →
5) controller mapping, save states, fast-forward.**

## Implemented: `PS2X_UPSCALER` present-path upscaler

`ps2recomp/ps2xRuntime/src/lib/ps2_runtime.cpp` (lines ~695-790 shader, ~4850-4940 setup,
~7860-7960 present draw, ~8160 unload; line anchors shift with the rest of patch 0001):

- Env `PS2X_UPSCALER=nearest|linear|fsr|easu|integer` (unset = unchanged behaviour; invalid values
  log `[present] ignoring invalid PS2X_UPSCALER=...` and leave the current path alone).
- `nearest` / `linear`: set the frame-texture filter like `PS2X_FILTER` (still supported; an explicit
  `PS2X_UPSCALER=nearest|linear` wins if both are set).
- `easu`: GLSL 330 post-process compiled with `LoadShaderFromMemory(nullptr, ...)` (raylib 5.5,
  default vertex shader). 12-tap neighborhood around the source texel, directional-continuity
  weighting along H/V/2-diagonals keeps interpolation on the edge rather than across it.
- `fsr`: same shader with the RCAS branch enabled — contrast-adaptive sharpening around the 9-tap
  neighborhood, clamped to the local min/max 3x3 range to contain ringing.
- Shader samples exact texel centres inside the active `presentWidth x presentHeight` region
  (clamped at the border, point filter so taps are deterministic) and draws via
  `BeginShaderMode` + `DrawTexturePro` in place of the plain `DrawTexturePro`.
- `integer`: whole-number scale `floor(min(winW/srcW, winH/srcH))` (floor 1 when the window is
  smaller), centred with black bars. `PS2X_WINDOW`, `PS2X_FULLSCREEN`, `PS2X_ASPECT` remain
  functional; `PS2X_ASPECT=16:9|fill` stretches the non-integer paths as before.
- Compile failure logs `[present] upscaler=<mode> shader=compile_failed fallback=linear` and falls
  back to the plain bilinear `DrawTexturePro`.

Smoke (20 s, base env = `PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1 PS2X_SIF_IOP_STANDIN=1` +
round-30 FORCE set + pad script): baseline untouched (no `[present] upscaler` line), then
`PS2X_WINDOW=1280x896` with `fsr`, `easu`, `integer`, and `PS2X_WINDOW=2560x1440` with `fsr` — all
reached nine `loadfile` lines (SIO2MAN/PADMAN/MCMAN/MCSERV/LIBSD/MODMIDI/MODHSYN/MODMSIN/MUSDVD),
no crash; `fsr`/`easu` logged `shader=ok` and raylib logged the custom fragment shader/program
compiled (IDs 4/5 alongside the default 1/2/3). `tools/patches/0001-runtime-diagnostics.patch` is
regenerated raw UTF-8 with this present path included.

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

### 1b. True widescreen (widen the projection, not the presentation) — DEFERRED

What "true widescreen" needs: the 640x448 framebuffer must contain a **wider horizontal frustum**
(horizontally squeezed into 4:3), then the present stage stretches it back to 16:9, so circles stay
round and the player sees more scene while HUD stays proportionally correct (or is separately
compensated). This cannot be done by any post-projection vertex transform in the GS: by the time
vertices reach the GS they are already in screen space (12.4 fixed point converted to `GSVertex.x/y`
floats in guest pixel space, `include/runtime/gs/gs_types.h:103-118`), and the rasterizer subtracts
`xyoffset` and clamps to scissor/framebuffer stride 640 (`gs_cpu_backend.cpp:3391-3409`,
`3186-3215`; stride from `fbw * 64 * bpp` at `4139-4141`). Scaling X at the GS just zooms/crops;
it cannot add scene that the projection never produced.

Where the hook actually lives:

- **VU1 path**: `XGKICK` drains VU1 data memory into GIF packets
  (`vu/ps2_vu1_lower.cpp:667` handling opcode `0x6C`; `vu/ps2_vu1_core.cpp:845-926` packet copy +
  `processGIFPacket` / `submitGifPacket` at line 923-925; CLIP at `vu/ps2_vu1_upper.cpp:385`).
  A runtime-level FOV hack would intercept the VU1's transform constants or scale vertex X **before
  the perspective divide / clip** in the game's microcode, i.e., a per-title microcode patch — not a
  generic runtime knob.
- **EE/guest path**: the projection/viewport matrix (likely built by the EE render walker
  `FUN_001612C0` -> `FUN_00151790` per issue #1 discussion) is uploaded to VU1 via VIF1. Patching
  that matrix's X scale (or a game constant / GsSetDefDrawEnv hook) is the cleanest true-widescreen
  route but is game-specific reverse engineering. `sceGsSetDefDispEnv` (`Kernel/Stubs/GS.cpp:70-95`)
  builds DISPLAY from `g_gparam` mode only; it carries no aspect decision to override.
- **HUD**: UI in this game is drawn through the same GS path (sprites and/or triangles). A
  widescreen patch must decide per-primitive or per-object whether to counter-scale HUD; GS-side
  sprite detection (`GS_PRIM_SPRITE` in `GS::buildDrawBatch`, `gs_frontend.cpp:1741-1765`) is a
  possible heuristic later, but it cannot fix sprites drawn in 3D or triangle UI.

**Recommendation**: ship 1a now. Treat 1b as a dedicated RE task once the 3D render path is stable:
identify the projection matrix upload and patch its X term by `4/3`, present with 16:9 stretch,
then audit HUD primitives. Difficulty: **high**; compatibility risk: **medium-high** (per-title,
can break culling/clipping assumptions).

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
