import socket, struct, time, sys

HOST, PORT = '127.0.0.1', 28011

def connect():
    return socket.create_connection((HOST, PORT), timeout=10)

def read_batch(sock, addrs):
    bodies = [bytes([2]) + struct.pack('<I', a) for a in addrs]
    batch_body = b''.join(bodies)
    msg = struct.pack('<I', len(batch_body) + 4) + batch_body
    sock.sendall(msg)
    hdr = b''
    while len(hdr) < 4:
        hdr += sock.recv(4 - len(hdr))
    total_len = struct.unpack('<I', hdr)[0]
    rest = b''
    while len(rest) < total_len - 4:
        chunk = sock.recv(total_len - 4 - len(rest))
        if not chunk:
            break
        rest += chunk
    # rest[0] = overall status, then 4 bytes per value
    vals = []
    for i in range(len(addrs)):
        off = 1 + i * 4
        vals.append(struct.unpack('<I', rest[off:off+4])[0])
    return vals

def snapshot(sock, start, end, chunk_words=800):
    addrs = list(range(start, end, 4))
    out = {}
    for i in range(0, len(addrs), chunk_words):
        batch = addrs[i:i+chunk_words]
        vals = read_batch(sock, batch)
        for a, v in zip(batch, vals):
            out[a] = v
    return out

if __name__ == '__main__':
    start = int(sys.argv[1], 0)
    end = int(sys.argv[2], 0)
    interval = float(sys.argv[3]) if len(sys.argv) > 3 else 1.0
    rounds = int(sys.argv[4]) if len(sys.argv) > 4 else 20

    s = connect()
    prev = snapshot(s, start, end)
    print(f"baseline captured: {len(prev)} words over 0x{start:x}-0x{end:x}", flush=True)
    for r in range(rounds):
        time.sleep(interval)
        cur = snapshot(s, start, end)
        diffs = [(a, prev[a], cur[a]) for a in prev if prev[a] != cur[a]]
        if diffs:
            print(f"--- round {r} ({len(diffs)} changes) ---", flush=True)
            for a, old, new in diffs:
                print(f"  0x{a:x}: 0x{old:x} -> 0x{new:x}", flush=True)
        prev = cur
    s.close()
