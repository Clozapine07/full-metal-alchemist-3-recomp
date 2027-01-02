# Internal render scaling (`PS2X_RENDER_SCALE`)

`PS2X_RENDER_SCALE=2|3|4` supersamples the software GS rasterizer's presented frame on the host.
The default (`1` / unset) is completely inert and byte-identical to the previous path.

## How it works

- **Shadow targets.** When scaling is enabled, `GSCpuBackend` lazily allocates up to four linear
  host buffers (RGBA32 colour + 32-bit depth stride) for framebuffers that participate in the
  presented scene: the offscreen 512x448 render target(s) the game draws 3D into and the tiled
  display-copy targets that are blitted to `DISPFB`. Candidates come from the vblank display
  registers plus full-width textured sprites blitting a framebuffer into a display buffer.
- **Second raster pass.** `DrawPrimitiveRows` runs a shadow pass before the native pass for any
  primitive targeting an active shadow. Vertices are scaled by N, `XYOFFSET` raw is scaled by N,
  and scissor becomes `x0*N..x1*N+N-1`; UV/colour/Z interpolation is unchanged. `PixelPipeline`
  carries optional linear target bases/strides so `WritePixelFor`/`WriteSpanFor` address the
  shadow buffers instead of swizzled VRAM (undo logging is disabled for the shadow pass).
- **Framebuffer-as-texture.** Tile copies that sample an active shadow target from a display-copy
  sprite use `ApplyShadowTextureSampler` to sample the N-scaled linear shadow (with scaled wrap
  and clamp regions) instead of native VRAM, so layered/tiled compositions stay sharp.
- **Seeding / invalidation.** Shadow colour/depth are seeded from the native target when allocated;
  `ClearFramebufferNow` mirrors clears; non-draw writes (`UploadImageNow`, local-to-local transfer,
  `WriteVramNow`) invalidate overlapping shadows, which then fall back to native and re-seed.
- **Presentation.** `CaptureFrameNow` snapshots the shadow of the vblank display target alongside
  `m_capturedVram`. When the selected presentation frame matches a shadow snapshot,
  `PresentFromLocalMemory` box-downsamples the N×N buffer into the 640x512 RGBA frame instead of
  `CopyFrameToHostRgba`; dual-CRT, mismatched or missing shadows fall back to native.
- **Log.** Once a shadow target is created the backend prints
  `[rs] render scale=N target=fbp=... fbw=... psm=... size=WxH`.

## Files

- `ps2xRuntime/include/runtime/gs/gs_cpu_backend.h`
- `ps2xRuntime/src/lib/gs/gs_cpu_backend.cpp`
- Patch: `tools/patches/0009-render-scale.patch` (applies on top of the committed
  `0001-runtime-diagnostics.patch` baseline; verified with `git apply --check`).

## Verification

Minimal 3D recipe, `PS2X_RENDER_SCALE=2`:
`PS2X_IRQ_THREAD_STACK=1 PS2X_SIF_BOOT_READY=1 PS2X_SIF_IOP_STANDIN=1 PS2X_UNCAPPED_FPS=1
PS2X_PAD_SCRIPT_FILE=pad_script_extended3.txt PS2X_FORCE_MENU_CONFIRM=1 PS2X_FORCE_154E10_BIT8=1
PS2X_DISABLE_CONFIRM_PATH_FIX=1`.

- `[rs] render scale=2 target=fbp=0 fbw=8 psm=0x0 size=512x512` logged at startup.
- Title, NOW LOADING, fade transitions and the 3D battle scene render correctly. Same-binary A/B at
  p1=85,560 (`PS2X_RENDER_SCALE=2` vs `=1`, screenshots in `docs/media/`): colours and HUD match
  (mean channel delta < 0.5/255), geometry edges are antialiased by the 2× supersample; the 3D
  battle is fill-bound and reached ~25% later in wall time at scale 2. No black frames or crashes.
- Default scale=1 20 s smoke (`IRQ_THREAD_STACK=1 SIF_BOOT_READY=1 SIF_IOP_STANDIN=1
  UNCAPPED_FPS=1`) is clean with no `[rs]` log (tick 36,360); scale=2 smoke is also clean and
  logs `[rs] render scale=2 ...` once.
