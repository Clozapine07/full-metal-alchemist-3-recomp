"""Find candidate direct GP-relative memory references in ELF32 MIPS executables.

Linear scan of file-backed executable PT_LOAD segments, not a disassembler or
proof of reachability. Data embedded in executable segments can match by chance.
Indirect accesses, register changes, and left/right unaligned operations are omitted.
"""
import argparse
import csv
import json
import struct
from pathlib import Path

# Fixed-width integer memory opcodes, including R5900 LQ/SQ.
OPS = {
    0x1E: ('LQ', 'load', 16), 0x1F: ('SQ', 'store', 16),
    0x20: ('LB', 'load', 1), 0x21: ('LH', 'load', 2),
    0x23: ('LW', 'load', 4), 0x24: ('LBU', 'load', 1),
    0x25: ('LHU', 'load', 2), 0x27: ('LWU', 'load', 4),
    0x28: ('SB', 'store', 1), 0x29: ('SH', 'store', 2),
    0x2B: ('SW', 'store', 4), 0x37: ('LD', 'load', 8), 0x3F: ('SD', 'store', 8),
}
MASK32 = 0xffffffff


def read_segments(blob):
    if len(blob) < 52 or blob[:4] != b'\x7fELF' or blob[4] != 1 or blob[5] not in (1, 2):
        raise ValueError('Expected a valid ELF32 file')
    endian = '<' if blob[5] == 1 else '>'
    hdr = struct.unpack_from(endian + '16sHHIIIIIHHHHHH', blob)
    if hdr[2] != 8:
        raise ValueError('ELF machine is not MIPS')
    phoff, phentsize, phnum = hdr[5], hdr[9], hdr[10]
    if phentsize < 32 or phoff + phnum * phentsize > len(blob):
        raise ValueError('Invalid ELF program header table')
    segments = []
    for i in range(phnum):
        fields = struct.unpack_from(endian + '8I', blob, phoff + i * phentsize)
        kind, offset, vaddr, _, filesz, memsz, flags, _ = fields
        if kind != 1 or not flags & 1:
            continue
        if filesz > memsz or offset + filesz > len(blob) or vaddr + filesz > 2**32:
            raise ValueError('Invalid executable PT_LOAD segment range')
        segments.append((offset, vaddr, filesz))
    if not segments:
        raise ValueError('No file-backed executable PT_LOAD segments')
    return endian, segments


def scan(blob, gp, targets, kind='all', exact=False):
    endian, segments = read_segments(blob)
    decode = struct.Struct(endian + 'I').unpack_from
    targets = sorted(set(targets))
    seen = set()
    for offset, vaddr, size in segments:
        start = (-vaddr) & 3
        for delta in range(start, size - 3, 4):
            pc = vaddr + delta
            word, = decode(blob, offset + delta)
            op = OPS.get(word >> 26)
            if op is None or (word >> 21) & 31 != 28:
                continue
            name, access, width = op
            if kind != 'all' and access != kind:
                continue
            immediate = word & 0xffff
            if immediate & 0x8000:
                immediate -= 0x10000
            address = (gp + immediate) & MASK32
            matched = [target for target in targets if (target == address if exact else ((target-address) & MASK32) < width)]
            if matched and pc not in seen:
                seen.add(pc)
                yield dict(pc=pc, opcode=name, access=access, address=address,
                           offset=immediate, nominal_width=width, targets=matched)


def map_function_ranges(candidates, stream):
    reader = csv.DictReader(stream)
    if not {'Name', 'Start', 'End'}.issubset(reader.fieldnames or []):
        raise ValueError('Expected CSV columns Name, Start, End (end exclusive)')
    ranges = []
    for row in reader:
        try:
            start, end = int(row['Start'], 0), int(row['End'], 0)
            if not 0 <= start < end <= 2**32:
                raise ValueError('invalid range')
        except (ValueError, TypeError) as exc:
            raise ValueError(f'Invalid function interval on CSV line {reader.line_num}') from exc
        ranges.append(dict(name=row['Name'], start=start, end=end))
    ranges.sort(key=lambda row: (row['start'], row['end'], row['name']))
    for candidate in candidates:
        pc = candidate['pc']
        owners = [row for row in ranges if row['start'] <= pc < row['end']]
        candidate['function_ranges'] = owners
        candidate['function_range_status'] = 'unmapped' if not owners else ('overlapping' if len(owners) > 1 else 'single')
    return candidates


def addr(value):
    try:
        number = int(value, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(str(exc)) from exc
    if not 0 <= number <= MASK32:
        raise argparse.ArgumentTypeError('Address must be unsigned 32-bit')
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('elf', type=Path)
    parser.add_argument('--gp', required=True, type=addr)
    parser.add_argument('--target', required=True, type=addr, action='append')
    parser.add_argument('--kind', choices=('all', 'load', 'store'), default='all')
    parser.add_argument('--exact', action='store_true', help='Match base effective address only, rather than nominal span')
    parser.add_argument('--functions', type=Path, help='Optional Ghidra export CSV (Name,Start,End; end exclusive)')
    parser.add_argument('--json', action='store_true')
    args = parser.parse_args()
    try:
        results = list(scan(args.elf.read_bytes(), args.gp, args.target, args.kind, args.exact))
        if args.functions:
            with args.functions.open(encoding='utf-8-sig', newline='') as stream:
                map_function_ranges(results, stream)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps({'candidate_count': len(results), 'candidates': results}, indent=2))
    else:
        print('PC          opcode   access  effective address  signed offset   nominal bytes')
        for row in results:
            print(f"0x{row['pc']:08x}  {row['opcode']:<7}  {row['access']:<6}  0x{row['address']:08x}         {row['offset']:+7}         {row['nominal_width']}")
            if args.functions:
                owners = ', '.join(f"{r['name']} [0x{r['start']:x},0x{r['end']:x})" for r in row['function_ranges'])
                print(f"            ranges: {row['function_range_status']} {owners}")
        print(f'{len(results)} candidates; verify reachability and GP value in disassembly.')


if __name__ == '__main__':
    main()

