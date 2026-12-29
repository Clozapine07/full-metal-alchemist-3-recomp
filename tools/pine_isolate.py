import sys, time
sys.path.insert(0, 'tools')
import pine_diff as pd

def changed_set(sock, start, end, label):
    print(f"[{label}] snapshot A...", flush=True)
    a = pd.snapshot(sock, start, end)
    input(f"[{label}] press Enter here right when ready, snapshot B follows immediately: ")
    b = pd.snapshot(sock, start, end)
    diffs = {addr: (a[addr], b[addr]) for addr in a if a[addr] != b[addr]}
    print(f"[{label}] {len(diffs)} addresses changed", flush=True)
    return diffs

if __name__ == '__main__':
    start = int(sys.argv[1], 0)
    end = int(sys.argv[2], 0)
    s = pd.connect()
    control = changed_set(s, start, end, "CONTROL (no input)")
    action = changed_set(s, start, end, "ACTION (press dialogue-advance)")
    unique = {a: v for a, v in action.items() if a not in control}
    print(f"\n=== {len(unique)} addresses changed in ACTION but not CONTROL ===")
    for a, (old, new) in sorted(unique.items()):
        print(f"  0x{a:x}: 0x{old:x} -> 0x{new:x}")
    s.close()
