"""Minimal PINE client for PCSX2, used as a reference oracle for this recomp.

PCSX2's PINE IPC lets a script read/write guest memory and query status while the
emulator runs, which is what the differential captures need (task-list head,
stream gate words, SIF registers) without a GUI debugger.

  python tools/pine_client.py --read 0x32B6D0,0x32b634,0x36c640
  python tools/pine_client.py --status
  python tools/pine_client.py --read 0x32B6D0 --repeat 5 --interval 2

Protocol (PCSX2 pcsx2/PINE.cpp): each message is a little-endian uint32 payload
size followed by a uint32 opcode and the payload. On Windows the transport is the
named pipe \\\\.\\pipe\\pcsx2.sock; on Linux a unix socket in the data dir.
"""
import argparse
import struct
import sys
import time

MSG_READ8, MSG_READ16, MSG_READ32, MSG_READ64 = 0, 1, 2, 3
MSG_WRITE8, MSG_WRITE16, MSG_WRITE32, MSG_WRITE64 = 4, 5, 6, 7
MSG_VERSION, MSG_SAVESTATE, MSG_LOADSTATE = 8, 9, 10
MSG_TITLE, MSG_ID, MSG_UUID, MSG_GAMEVERSION = 11, 12, 13, 14
MSG_STATUS, MSG_RESET = 15, 16

PIPE_NAME = r"\\.\pipe\pcsx2.sock"


class PineError(RuntimeError):
    pass


class Pine:
    def __init__(self, pipe=PIPE_NAME, timeout=5.0):
        self._pipe = pipe
        self._timeout = timeout
        self._fh = None

    def __enter__(self):
        self.open()
        return self

    def __exit__(self, *exc):
        self.close()
        return False

    def open(self):
        try:
            self._fh = open(self._pipe, "r+b", buffering=0)
        except OSError as exc:
            raise PineError("cannot open PINE pipe %s: %s" % (self._pipe, exc))
        return self

    def close(self):
        if self._fh is not None:
            try:
                self._fh.close()
            finally:
                self._fh = None

    def _send(self, opcode, payload=b""):
        self._fh.write(struct.pack("<II", len(payload), opcode) + payload)

    def _recv(self, size):
        buf = b""
        while len(buf) < size:
            chunk = self._fh.read(size - len(buf))
            if not chunk:
                raise PineError("PINE pipe closed while reading %d bytes" % size)
            buf += chunk
        return buf

    def _reply(self):
        (length,) = struct.unpack("<I", self._recv(4))
        if length == 0 or length > 4096:
            raise PineError("bad PINE reply length %d" % length)
        body = self._recv(length)
        return body

    def read32(self, address):
        self._send(MSG_READ32, struct.pack("<I", address))
        body = self._reply()
        if len(body) < 8:
            raise PineError("short read32 reply (%d bytes)" % len(body))
        return struct.unpack("<I", body[4:8])[0]

    def write32(self, address, value):
        self._send(MSG_WRITE32, struct.pack("<II", address, value))
        return self._reply()

    def status(self):
        self._send(MSG_STATUS)
        body = self._reply()
        if len(body) < 8:
            raise PineError("short status reply (%d bytes)" % len(body))
        return struct.unpack("<I", body[4:8])[0]

    def title(self):
        self._send(MSG_TITLE)
        return self._reply()[4:].decode("utf-8", "replace").rstrip("\x00")

    def version(self):
        self._send(MSG_VERSION)
        body = self._reply()
        if len(body) < 8:
            raise PineError("short version reply")
        return struct.unpack("<I", body[4:8])[0]


def parse_addresses(spec):
    out = []
    for part in spec.split(","):
        part = part.strip()
        if part:
            out.append(int(part, 0))
    return out


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pipe", default=PIPE_NAME)
    ap.add_argument("--read", help="comma-separated hex addresses to read as u32")
    ap.add_argument("--write", help="ADDR=VALUE (hex) to write as u32")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--title", action="store_true")
    ap.add_argument("--version", action="store_true")
    ap.add_argument("--repeat", type=int, default=1)
    ap.add_argument("--interval", type=float, default=1.0)
    args = ap.parse_args(argv[1:])

    addresses = parse_addresses(args.read) if args.read else []
    writes = []
    if args.write:
        for item in args.write.split(","):
            addr, _, value = item.partition("=")
            writes.append((int(addr, 0), int(value, 0)))

    with Pine(args.pipe) as pine:
        if args.version:
            print("pine_version=%d" % pine.version())
        if args.title:
            print("title=%s" % pine.title())
        for round_index in range(args.repeat):
            if args.repeat > 1:
                print("--- sample %d ---" % (round_index + 1))
            if args.status:
                print("status=%d" % pine.status())
            for address in addresses:
                print("0x%08X=0x%08X" % (address, pine.read32(address)))
            for address, value in writes:
                pine.write32(address, value)
                print("wrote 0x%08X=0x%08X" % (address, value))
            if round_index + 1 < args.repeat:
                time.sleep(args.interval)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
