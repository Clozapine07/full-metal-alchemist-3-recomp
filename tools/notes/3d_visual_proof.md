# 3D scene visual proof (minimal-recipe capture)

Run date: 2027-01-01. Runtime: `build/game_r5900/ps2x_build/ps2xRuntime/ps2EntryRunner.exe`
(build timestamp 2027-01-01 20:47), working directory `game/`, boot arg `SLPM_660.73`.
No rebuild was done for this capture.

## Environment (README "Minimal working 3D verification recipe")

```powershell
$env:PS2X_IRQ_THREAD_STACK=1
$env:PS2X_SIF_IOP_STANDIN=1
$env:PS2X_UNCAPPED_FPS=1
$env:PS2X_PAD_SCRIPT_FILE="C:\Users\lucky\Downloads\Full Metal Alchemist 3 PS2 Recomp\pad_script_extended3.txt"
$env:PS2X_FORCE_MENU_CONFIRM=1
$env:PS2X_FORCE_154E10_BIT8=1
$env:PS2X_DISABLE_CONFIRM_PATH_FIX=1
```

Started 21:24:36. Stopped ("force") at 227 s wall, tick 396,480. stdout `cap_run.out`
(4,323 lines), stderr `cap_run.err` (412,063 bytes; only SIF DMA / IOP trace lines, no
missing-target or crash lines). `PS2X_SCENE_WATCH` was not set, so stdout has no
`[scene]` lines; the correlation below uses the `[run:tick]` lines only.

## Capture method

The window is a single GLFW window (`PS2-Recomp | SLPM_660.73`, 656x487 including
title bar/borders; client area 640x448). Two things were needed for a clean frame:

1. **PrintWindow, not CopyFromScreen.** The runtime window was occluded by other
   windows on the desktop, so `CopyFromScreen` captured the occluding app. Capturing
   the process's `MainWindowHandle` with `PrintWindow(hwnd, hdc, 2)`
   (`PW_RENDERFULLCONTENT`) returned the rendered frame reliably, occluded or not.
2. **Hide the built-in debug overlay.** With `PS2X_ENABLE_DEBUG_UI` the runtime draws
   an ImGui "Runtime Debugger" panel (780x620, `imgui.ini`) over the left ~350 px of
   the frame. `PS2DebugPanel::draw` toggles it on `KEY_F1`
   (`ps2recomp/ps2xRuntime/src/lib/ps2_debug_panel.cpp`). At ~125 s a
   `WM_KEYDOWN`/`WM_KEYUP` for `VK_F1` (0x70) was posted to the window; from the next
   capture (132 s) onward the overlay is gone.

Full-window captures (656x487) are kept in the temporary capture folder; the files
committed to `docs/media/` are cropped to the 640x448 client area at offset (8,31).

## Capture timeline

| Wall (s) | Tick | p1 | p2 | Visible in the window | Kept |
| ---: | ---: | ---: | ---: | --- | --- |
| 88 | 100,680 | 0 | 15,660 | Debug overlay still visible; behind it, character artwork from the title/dialogue presentation (not used as proof of a clean frame) | no |
| 132 | 165,240 | 0 | 26,808 | Black screen, glowing "NOW LOADING" logo bottom-right | no |
| 145 | 196,680 | 18,098 | 29,140 | Black screen + "NOW LOADING" logo | no |
| 152 | 217,080 | 30,185 | 30,593 | Black screen + "NOW LOADING" logo | no |
| 162 | 242,280 | 45,089 | 32,628 | Black screen + "NOW LOADING" logo | no |
| 172 | 264,600 | 58,599 | 34,371 | 3D street scene fading in from black, "NOW LOADING" fading out at bottom-right | no |
| 182 | 288,360 | 72,087 | 36,114 | Full 3D battle scene, bright (see below) | `docs/media/milestone_3d_battle_tick288360.png` |
| 192 | 314,520 | 85,560 | 37,805 | Full 3D battle scene, later frame, HUD settled | `docs/media/milestone_3d_battle_tick314520.png` |
| 202 | 334,440 | 99,033 | 39,645 | Blurred transition frame (fade from battle toward map overlay) | no |
| 212 | 360,600 | 116,993 | 42,261 | Area map overlay with title banner, side pillars still drawing in | no |
| 220 | 379,680 | 130,463 | 44,223 | Complete area map overlay with title banner and pillars | `docs/media/milestone_3d_map_tick379680.png` |
| 227 (stop) | 396,480 | 143,933 | 46,185 | Run stopped | - |

At every sample the tick log reported `activeThreads=10`, `dispfb1=0x1400`,
`display1=0x1bf27f00000000`, `vif=5`.

## What the screenshots show

### `milestone_3d_battle_tick288360.png` and `milestone_3d_battle_tick314520.png`
(640x448 client-area crops; 343,461 and 389,869 bytes)

A complete 3D battle scene rendered through the software GS rasteriser from the
game's own VU1 microcode packets — not a menu, FMV or 2D panel:

- **Characters (3D models):** Edward Elric in the red coat, centre foreground, back to
  the camera; Alphonse in the grey armour, right foreground, slightly larger from
  the closer camera position; a third figure/enemy far down the street under a
  vertical green glow marker with a pale ring at its feet.
- **Environment:** a cobblestone street receding to a building facade, with a lit
  window, a doorway, wooden fence/railing on the right, a yellow-painted building
  wall on the left, and stone walls. All rendered with depth and texture, no missing
  polygons or garbage triangles in the frame.
- **HUD:** bottom-left "1P" panel with Edward's portrait, "100 / 100" and a
  yellow-orange health bar; bottom-right "CPU" panel with Alphonse's portrait,
  "120 / 120" and a blue health bar; a crossed emblem between them. In the 192 s
  frame the bars and the scene lighting are fully settled compared with 182 s.

### `milestone_3d_map_tick379680.png`
(640x448 client-area crop; 253,682 bytes)

The in-game area map overlay drawn on top of the dimmed street scene: a 2D
top-down grid map (L-shaped blue-grey corridor/room layout) behind a frame with
side pillars, a title banner at the top reading `ヴァルドラ・1番街` (Valdora 1st
Street), a green player-position marker, a character marker with a blue view cone
in the lower room, and red door/exit bars. This is a genuine in-game map screen,
newer than the battle frame (tick 379,680 vs 288,360-314,520).

## Honest caveats

- The 3D scene is procedurally driven by the scripted pad input
  (`pad_script_extended3.txt`) and the forced flags above; no human input was used.
- These frames prove rendering of the 3D battle scene and map screen in this run;
  they do not show a dialogue text box (the earlier milestone images cover text
  boxes), and the run was stopped at 227 s / tick 396,480, before the long-run
  1.5M-tick soak.
- The screenshots include the game's own 4:3 pillarbox bars inside the 640x448 frame.
