import struct
import io
import unittest
from gp_refs import scan, map_function_ranges


def instruction(op, offset, base=28):
    return (op << 26) | (base << 21) | (2 << 16) | (offset & 0xffff)


def elf(words, endian='<', flags=5):
    ident = b'\x7fELF' + bytes([1, 1 if endian == '<' else 2, 1]) + b'\0' * 9
    data = struct.pack(endian + str(len(words)) + 'I', *words)
    hdr = struct.pack(endian + '16sHHIIIIIHHHHHH', ident, 2, 8, 1, 0x1000, 52, 0, 0, 52, 32, 1, 0, 0, 0)
    ph = struct.pack(endian + '8I', 1, 84, 0x1000, 0, len(data), len(data), flags, 4)
    return hdr + ph + data


class GpRefsTests(unittest.TestCase):
    def test_signed_and_width_overlap(self):
        code = elf([instruction(0x24,-4), instruction(0x2b,-4), instruction(0x28,-3), instruction(0x28,-3,base=27)])
        rows = list(scan(code, 0x8000, [0x7ffd]))
        self.assertEqual([(r['pc'],r['opcode'],r['offset']) for r in rows], [(0x1004,'SW',-4),(0x1008,'SB',-3)])
        self.assertEqual([r['opcode'] for r in scan(code,0x8000,[0x7ffd],exact=True)], ['SB'])
        self.assertEqual([r['opcode'] for r in scan(code,0x8000,[0x7ffc],kind='load')], ['LBU'])

    def test_big_endian_and_positive_offset(self):
        self.assertEqual(list(scan(elf([instruction(0x28,4)],'>'),0x8000,[0x8004]))[0]['address'],0x8004)

    def test_function_interval_mapping(self):
        rows = [{'pc':0x1000}, {'pc':0x1004}, {'pc':0x1008}]
        csv = io.StringIO('Name,Start,End\nwhole,0x1000,0x1008\nentry,0x1004,0x1008\n')
        mapped = map_function_ranges(rows, csv)
        self.assertEqual([r['function_range_status'] for r in mapped], ['single','overlapping','unmapped'])
        self.assertEqual([r['name'] for r in mapped[1]['function_ranges']], ['whole','entry'])
        with self.assertRaises(ValueError):
            map_function_ranges(rows, io.StringIO('Name,Start,End\nbad,0x1008,0x1000\n'))

    def test_invalid_and_non_executable(self):
        for blob in [b'bad', elf([instruction(0x28,0)],flags=4), elf([instruction(0x28,0)])[:-1]]:
            with self.assertRaises(ValueError):
                list(scan(blob,0x8000,[0x8000]))


if __name__ == '__main__':
    unittest.main()

