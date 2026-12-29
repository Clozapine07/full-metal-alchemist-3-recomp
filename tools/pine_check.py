import socket, struct, sys

# PCSX2 PINE (ipc) protocol: length-prefixed batched messages.
# MsgRead8/16/32/64 = 0,1,2,3 ; opcode byte + address (4 bytes LE) -> returns value.
def make_read(addr, size_op):
    # body: opcode(1) + address(4)
    body = bytes([size_op]) + struct.pack('<I', addr)
    msg = struct.pack('<I', len(body) + 4) + body
    return msg

def read_mem(sock, addr, size_op):
    msg = make_read(addr, size_op)
    sock.sendall(msg)
    # response: length(4) + result byte(1) + data
    hdr = sock.recv(4)
    if len(hdr) < 4:
        raise RuntimeError("short header")
    total_len = struct.unpack('<I', hdr)[0]
    rest = b''
    while len(rest) < total_len - 4:
        chunk = sock.recv(total_len - 4 - len(rest))
        if not chunk:
            break
        rest += chunk
    return rest

def read32(sock, addr):
    data = read_mem(sock, addr, 2)
    # first byte is result code (0 = ok), then 4 bytes value
    if len(data) >= 5:
        return struct.unpack('<I', data[1:5])[0]
    return None

def read8(sock, addr):
    data = read_mem(sock, addr, 0)
    if len(data) >= 2:
        return data[1]
    return None

if __name__ == '__main__':
    s = socket.create_connection(('127.0.0.1', 28011), timeout=5)
    # head pointer at 0x32B6D0 (EE virtual addr, PINE wants physical-ish mapped addr same as recomp RDRAM offset)
    head = read32(s, 0x0032B6D0)
    print("head=0x%x" % (head if head is not None else -1))
    if head:
        nodePhys = head & 0x01FFFFFF
        b90 = read8(s, nodePhys + 0x90)
        print("node90=0x%x" % (b90 if b90 is not None else -1))
    s.close()
