#!/usr/bin/env python3
"""Generate pad_script_extended4.txt from pad_script_extended3.txt.

IMPORTANT tick domain: Pad.cpp (PS2X_PAD_SCRIPT / PS2X_PAD_SCRIPT_FILE) indexes
entries against g_ps2CurrentVSyncTick -- the live EE VSync/vblank tick -- NOT the
host-loop monitor `tick=` printed by [run:tick]/[scene] logs. In uncapped runs the
host-loop counter advances thousands per second while the EE vblank tick advances
only a few hundred to ~1500 over a whole run. Windows written with host-loop tick
numbers therefore never activate. This generator emits pulses from guest tick 0
onward, so they fire regardless of when the title/menu handlers are reached.

Base pad_script_extended3.txt pulses Cross (0x4000) every 90 tick frames:
18 pressed, 72 released, starting at tick 300. Entries are active-HIGH pressed
masks (0x4000 = Cross, 0x0 = none); Pad.cpp inverts them for the active-low wire.

Injected pattern (period 20 tick frames, default):
  Circle 0x2000: ticks k..k+9            (10 on / 10 off)
  Start  0x0008: ticks k+10..k+13        (4 on / 16 off)
  Left   0x0080: with Circle for ticks < left_window (400) -- needed by the
                  title/two-option handler 0x163d80 which starts with selection 1
                  and only reaches 0x163d40 when Left (0x80) moves +0x2c to 0.
Masks are merged with the base timeline by OR; output is deterministic.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

CROSS = 0x4000
CIRCLE = 0x2000
START = 0x0008
LEFT = 0x0080

DEFAULT_BASE = "pad_script_extended3.txt"
DEFAULT_OUT = "pad_script_extended4.txt"
DEFAULT_PERIOD = 20
DEFAULT_CIRCLE_HOLD = 10
DEFAULT_START_HOLD = 4
DEFAULT_LEFT_WINDOW = 400
DEFAULT_WINDOW = 200000  # guest-vblank tick horizon; run reaches ~1000-1500


def parse_base(path: Path) -> tuple[dict[int, int], int]:
    raw = path.read_text(encoding="utf-8", errors="replace")
    events: dict[int, int] = {}
    skipped = 0
    for chunk in raw.strip().split(","):
        chunk = chunk.strip()
        if not chunk or ":" not in chunk:
            skipped += 1
            continue
        tick_s, mask_s = chunk.split(":", 1)
        try:
            tick = int(tick_s, 0)
            mask = int(mask_s, 0) & 0xFFFF
        except ValueError:
            skipped += 1
            continue
        if tick in events and events[tick] != mask:
            raise SystemExit(f"conflicting duplicate base entry at tick {tick}")
        events[tick] = mask
    if not events:
        raise SystemExit(f"no entries parsed from {path}")
    return events, skipped


def add_interval(changes: dict[int, list[tuple[str, int]]], start: int, end: int, mask: int) -> None:
    if end <= start:
        return
    changes.setdefault(start, []).append(("add", mask))
    changes.setdefault(end, []).append(("sub", mask))


def build_timeline(base_events: dict[int, int], changes: dict[int, list[tuple[str, int]]]) -> list[tuple[int, int]]:
    ticks = sorted(set(base_events) | set(changes))
    active: Counter[int] = Counter()
    base_mask = 0
    prev: int | None = None
    out: list[tuple[int, int]] = []
    for tick in ticks:
        if tick in base_events:
            base_mask = base_events[tick]
        for kind, mask in changes.get(tick, []):
            if kind == "add":
                active[mask] += 1
            else:
                active[mask] -= 1
                if active[mask] <= 0:
                    del active[mask]
        pressed = base_mask
        for mask in active:
            pressed |= mask
        if pressed != prev:
            out.append((tick, pressed))
            prev = pressed
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=None, help=f"base script (default: repo root {DEFAULT_BASE})")
    ap.add_argument("--out", default=None, help=f"output script (default: tools/pad_scripts/{DEFAULT_OUT})")
    ap.add_argument("--period", type=int, default=DEFAULT_PERIOD)
    ap.add_argument("--circle-hold", type=int, default=DEFAULT_CIRCLE_HOLD)
    ap.add_argument("--start-hold", type=int, default=DEFAULT_START_HOLD)
    ap.add_argument("--left-window", type=int, default=DEFAULT_LEFT_WINDOW)
    ap.add_argument("--window", type=int, default=DEFAULT_WINDOW, help="end tick for injected pulses")
    ap.add_argument("--no-left", action="store_true")
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--no-circle", action="store_true")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parent.parent.parent
    base_path = Path(args.base) if args.base else repo_root / DEFAULT_BASE
    out_path = Path(args.out) if args.out else repo_root / "tools" / "pad_scripts" / DEFAULT_OUT

    base_events, skipped = parse_base(base_path)
    changes: dict[int, list[tuple[str, int]]] = {}
    n_circle = n_start = n_left = 0
    for k in range(0, args.window, args.period):
        if not args.no_circle and args.circle_hold > 0:
            add_interval(changes, k, k + args.circle_hold, CIRCLE)
            n_circle += 1
            if not args.no_left and k < args.left_window:
                add_interval(changes, k, k + args.circle_hold, LEFT)
                n_left += 1
        if not args.no_start and args.start_hold > 0:
            s = k + args.circle_hold
            add_interval(changes, s, s + args.start_hold, START)
            n_start += 1

    timeline = build_timeline(base_events, changes)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(",".join(f"{t}:0x{m:X}" for t, m in timeline), encoding="utf-8")
    print(f"base={base_path} entries={len(base_events)} skipped={skipped}")
    print(f"injected guest-tick pulses: Circle={n_circle} Start={n_start} Left={n_left} period={args.period} window=0:{args.window}")
    print(f"out={out_path} entries={len(timeline)} ticks={timeline[0][0]}..{timeline[-1][0]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
