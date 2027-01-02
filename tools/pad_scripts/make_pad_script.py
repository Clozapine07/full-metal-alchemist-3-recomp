#!/usr/bin/env python3
"""Generate guest-tick pad scripts for Fullmetal Alchemist 3 (SLPM-66073).

Two modes:

extended4 (default)
    Reads pad_script_extended3.txt (Cross 0x4000 pulse train) and emits
    tools/pad_scripts/pad_script_extended4.txt with non-overlapping
    Circle (0x2000) and Start (0x0008) pulses plus Left (0x0080) during the
    early window. General title/menu exploration script (~2.9 MB).

newgame
    Emits tools/pad_scripts/pad_script_newgame.txt, the verified clean-recipe
    script that drives the title menu to NEW GAME with real pad input and no
    PS2X_FORCE_* flags (~567 bytes, decimal masks). Timeline:
      - ticks 0..890: the verified guesttick_left prefix (alternating Start
        0x0008 and Circle|Left 0x2080 every 20 ticks, plus the base Cross
        pulses folded in from tick 300; Cross exits the save dialog);
      - ticks 950..957: UP held (0x0010), moving the title menu selection at
        0x22e290 from default index 1 (card/load dialog) to index 0 (direct
        NEW GAME); UP/DOWN are read through the edge+repeat register 0x36c698
        (UP 0x10, DOWN 0x40);
      - Circle (0x2000) pulses held 8 ticks at ticks 1015, 1060, 1100, 1150,
        1200, 1300, 1400 to confirm NEW GAME and keep the confirm chain fed.
    Verified with PS2X_UNCAPPED_FPS=1 PS2X_PAD_SCRIPT_FILE=<script>
    PS2X_SCENE_WATCH=1: 0x22e290 -> 0x22e220 -> 0x22e1d0 -> 0x22e0f0 ->
    0x166e50 -> 0x166850 -> 0x166360 at host tick 331686 (~205 s), 0
    missing-target, 10 active threads, 0 crashes. Needs the real MCSERV HLE
    (empty card: GetDir returns no entries for BISLPM-66073sv01..20,
    GetEntSpace returns 1024).

IMPORTANT tick domain: Pad.cpp (PS2X_PAD_SCRIPT / PS2X_PAD_SCRIPT_FILE) indexes
entries against g_ps2CurrentVSyncTick -- the live EE VSync/vblank tick -- NOT the
host-loop monitor `tick=` printed by [run:tick]/[scene] logs. In uncapped runs the
host-loop counter advances thousands per second while the EE vblank tick advances
only a few hundred to ~1500 over a whole run. Windows written with host-loop tick
numbers therefore never activate. This generator emits pulses from guest tick 0
onward, so they fire regardless of when the title/menu handlers are reached.

Entries are active-HIGH pressed masks (0x4000 = Cross, 0x2000 = Circle,
0x0010 = UP, 0x0080 = Left, 0x0008 = Start, 0x0 = none); Pad.cpp inverts them
for the active-low wire. Both outputs are deterministic.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path

CROSS = 0x4000
CIRCLE = 0x2000
UP = 0x0010
START = 0x0008
LEFT = 0x0080

DEFAULT_MODE = "extended4"
DEFAULT_BASE = "pad_script_extended3.txt"
DEFAULT_OUT = "pad_script_extended4.txt"
NEWGAME_OUT = "pad_script_newgame.txt"
DEFAULT_PERIOD = 20
DEFAULT_CIRCLE_HOLD = 10
DEFAULT_START_HOLD = 4
DEFAULT_LEFT_WINDOW = 400
DEFAULT_WINDOW = 200000  # guest-vblank tick horizon; run reaches ~1000-1500

# Verified guesttick_left prefix (ticks 0..890), matching pad_script_newgame.txt.
# Alternating Start / Circle|Left blocks up to tick 400, then Circle/Start with
# the extended3 Cross pulses folded in (Cross exits the save dialog).
NEWGAME_PREFIX: tuple[tuple[int, int], ...] = (
    (0, 0x0008), (20, 0x2080), (40, 0x0008), (60, 0x2080),
    (80, 0x0008), (100, 0x2080), (120, 0x0008), (140, 0x2080),
    (160, 0x0008), (180, 0x2080), (200, 0x0008), (220, 0x2080),
    (240, 0x0008), (260, 0x2080), (280, 0x0008), (300, 0x6000),
    (318, 0x2000), (320, 0x0008), (340, 0x2000), (360, 0x0008),
    (380, 0x2000), (390, 0x6000), (400, 0x4008), (408, 0x0008),
    (420, 0x2000), (440, 0x0008), (460, 0x2000), (480, 0x4008),
    (498, 0x0008), (500, 0x2000), (520, 0x0008), (540, 0x2000),
    (560, 0x0008), (570, 0x4008), (580, 0x6000), (588, 0x2000),
    (600, 0x0008), (620, 0x2000), (640, 0x0008), (660, 0x6000),
    (678, 0x2000), (680, 0x0008), (700, 0x2000), (720, 0x0008),
    (740, 0x2000), (750, 0x6000), (760, 0x4008), (768, 0x0008),
    (780, 0x2000), (800, 0x0008), (820, 0x2000), (840, 0x4008),
    (858, 0x0008), (860, 0x2000), (880, 0x0008), (890, 0x0000),
)
NEWGAME_UP_TICK = 950
NEWGAME_UP_HOLD = 8
NEWGAME_CIRCLE_HOLD = 8
NEWGAME_CIRCLE_TICKS = (1015, 1060, 1100, 1150, 1200, 1300, 1400)


def parse_tick_list(spec: str) -> tuple[int, ...]:
    ticks: list[int] = []
    for chunk in spec.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        try:
            tick = int(chunk, 0)
        except ValueError as exc:
            raise argparse.ArgumentTypeError(f"invalid tick {chunk!r}") from exc
        if tick < 0:
            raise argparse.ArgumentTypeError(f"tick must be non-negative: {chunk!r}")
        ticks.append(tick)
    if not ticks:
        raise argparse.ArgumentTypeError("empty tick list")
    return tuple(ticks)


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


def build_newgame_timeline(
    up_tick: int,
    up_hold: int,
    circle_ticks: tuple[int, ...],
    circle_hold: int,
    use_up: bool,
    use_circle: bool,
) -> list[tuple[int, int]]:
    base_events = dict(NEWGAME_PREFIX)
    changes: dict[int, list[tuple[str, int]]] = {}
    if use_up and up_hold > 0:
        add_interval(changes, up_tick, up_tick + up_hold, UP)
    if use_circle and circle_hold > 0:
        for tick in circle_ticks:
            add_interval(changes, tick, tick + circle_hold, CIRCLE)
    return build_timeline(base_events, changes)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--mode", choices=("extended4", "newgame"), default=DEFAULT_MODE,
                    help=f"script to generate (default: {DEFAULT_MODE})")
    ap.add_argument("--base", default=None, help=f"base script (default: repo root {DEFAULT_BASE})")
    ap.add_argument("--out", default=None,
                    help=f"output script (default: tools/pad_scripts/{DEFAULT_OUT} or {NEWGAME_OUT} for newgame)")
    ap.add_argument("--period", type=int, default=DEFAULT_PERIOD)
    ap.add_argument("--circle-hold", type=int, default=None,
                    help=f"ticks each Circle press is held (default: {DEFAULT_CIRCLE_HOLD} extended4, {NEWGAME_CIRCLE_HOLD} newgame)")
    ap.add_argument("--start-hold", type=int, default=DEFAULT_START_HOLD)
    ap.add_argument("--left-window", type=int, default=DEFAULT_LEFT_WINDOW)
    ap.add_argument("--window", type=int, default=DEFAULT_WINDOW, help="end tick for injected pulses")
    ap.add_argument("--no-left", action="store_true")
    ap.add_argument("--no-start", action="store_true")
    ap.add_argument("--no-circle", action="store_true")
    ap.add_argument("--up-tick", type=int, default=NEWGAME_UP_TICK, help="newgame: UP press tick")
    ap.add_argument("--up-hold", type=int, default=NEWGAME_UP_HOLD, help="newgame: ticks UP is held")
    ap.add_argument("--no-up", action="store_true", help="newgame: omit the UP pulse")
    ap.add_argument("--circle-ticks", type=parse_tick_list, default=NEWGAME_CIRCLE_TICKS,
                    help="newgame: comma-separated Circle press ticks")
    args = ap.parse_args()

    repo_root = Path(__file__).resolve().parent.parent.parent
    out_dir = repo_root / "tools" / "pad_scripts"

    if args.mode == "newgame":
        out_path = Path(args.out) if args.out else out_dir / NEWGAME_OUT
        circle_hold = NEWGAME_CIRCLE_HOLD if args.circle_hold is None else args.circle_hold
        timeline = build_newgame_timeline(
            up_tick=args.up_tick,
            up_hold=args.up_hold,
            circle_ticks=args.circle_ticks,
            circle_hold=circle_hold,
            use_up=not args.no_up,
            use_circle=not args.no_circle,
        )
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(",".join(f"{t}:{m}" for t, m in timeline), encoding="utf-8")
        print(f"out={out_path} entries={len(timeline)} ticks={timeline[0][0]}..{timeline[-1][0]}")
        print(f"newgame: prefix={len(NEWGAME_PREFIX)} UP=({args.up_tick}..{args.up_tick + args.up_hold}) "
              f"Circle_ticks={list(args.circle_ticks)} hold={circle_hold}")
        return 0

    base_path = Path(args.base) if args.base else repo_root / DEFAULT_BASE
    out_path = Path(args.out) if args.out else out_dir / DEFAULT_OUT
    circle_hold = DEFAULT_CIRCLE_HOLD if args.circle_hold is None else args.circle_hold

    base_events, skipped = parse_base(base_path)
    changes: dict[int, list[tuple[str, int]]] = {}
    n_circle = n_start = n_left = 0
    for k in range(0, args.window, args.period):
        if not args.no_circle and circle_hold > 0:
            add_interval(changes, k, k + circle_hold, CIRCLE)
            n_circle += 1
            if not args.no_left and k < args.left_window:
                add_interval(changes, k, k + circle_hold, LEFT)
                n_left += 1
        if not args.no_start and args.start_hold > 0:
            s = k + circle_hold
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
