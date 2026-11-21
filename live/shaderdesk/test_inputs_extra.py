import struct
import unittest

import inputs_extra as ix
from model import source_ok


def js(value, typ, num, t=0):
    return struct.pack("<IhBB", t, value, typ, num)


def artnet(universe, data, opcode=0x5000):
    return (b"Art-Net\x00" + struct.pack("<H", opcode) + struct.pack(">H", 14) + bytes([0, 0])
            + struct.pack("<H", universe) + struct.pack(">H", len(data)) + bytes(data))


def sacn(universe, data, start=0):
    root = b"\x00\x10\x00\x00" + b"ASC-E1.17\x00\x00\x00" + b"\x00\x00" + struct.pack(">I", 4) + b"\x00" * 16
    root += b"\x00" * (38 - len(root))
    framing = struct.pack(">I", 2) + b"\x00" * 64 + b"\x64\x00\x00\x00\x00" + struct.pack(">H", universe)
    framing = (b"\x00" * 0) + framing
    pkt = bytearray(125) + bytes([start]) + bytes(data)
    pkt[0:4] = b"\x00\x10\x00\x00"
    pkt[4:16] = b"ASC-E1.17\x00\x00\x00"
    pkt[18:22] = struct.pack(">I", 4)
    pkt[40:44] = struct.pack(">I", 2)
    pkt[113:115] = struct.pack(">H", universe)
    pkt[123:125] = struct.pack(">H", len(data) + 1)
    return bytes(pkt)


class TestJoystick(unittest.TestCase):
    def test_axis_normalised(self):
        self.assertEqual(ix.parse_js_event(js(-32768, 2, 3)), ("a", 3, 0.0))
        self.assertEqual(ix.parse_js_event(js(32767, 2, 0)), ("a", 0, 1.0))
        k, n, v = ix.parse_js_event(js(0, 2, 1))
        self.assertAlmostEqual(v, 0.5, places=3)

    def test_button_and_init_flag(self):
        self.assertEqual(ix.parse_js_event(js(1, 1, 4)), ("b", 4, 1.0))
        self.assertEqual(ix.parse_js_event(js(0, 1, 4)), ("b", 4, 0.0))
        self.assertEqual(ix.parse_js_event(js(1, 0x81, 2)), ("b", 2, 1.0))  # JS_EVENT_INIT | BUTTON

    def test_garbage(self):
        self.assertIsNone(ix.parse_js_event(b""))
        self.assertIsNone(ix.parse_js_event(b"\x00" * 7))
        self.assertIsNone(ix.parse_js_event(js(1, 9, 0)))

    def test_sources_valid(self):
        self.assertTrue(source_ok("pad.a.0") and source_ok("pad.a.15") and source_ok("pad.b.31"))
        self.assertFalse(source_ok("pad.a.16") or source_ok("pad.b.32") or source_ok("pad.x.1") or source_ok("pad.a"))


class TestDmx(unittest.TestCase):
    def test_artnet(self):
        self.assertEqual(ix.parse_artnet(artnet(3, [1, 2, 255])), (3, bytes([1, 2, 255])))

    def test_artnet_rejects(self):
        self.assertIsNone(ix.parse_artnet(artnet(0, [1], opcode=0x2000)))
        self.assertIsNone(ix.parse_artnet(b"Art-Net"))
        self.assertIsNone(ix.parse_artnet(b"Bogus\x00\x00\x00" + b"\x00" * 30))
        self.assertIsNone(ix.parse_artnet(artnet(0, [1, 2, 3])[:-1]))  # declared length > payload

    def test_sacn(self):
        self.assertEqual(ix.parse_sacn(sacn(7, [9, 8, 7])), (7, bytes([9, 8, 7])))

    def test_sacn_rejects(self):
        self.assertIsNone(ix.parse_sacn(sacn(1, [1], start=1)))
        self.assertIsNone(ix.parse_sacn(b"\x00" * 50))
        self.assertIsNone(ix.parse_sacn(b""))

    def test_dmx_events_only_changes(self):
        last = {}
        ev = ix.dmx_events(bytes([0, 255, 51]), last)
        self.assertEqual([(s, round(v, 3)) for s, v in ev], [("dmx.1", 0.0), ("dmx.2", 1.0), ("dmx.3", 0.2)])
        self.assertEqual(ix.dmx_events(bytes([0, 255, 51]), last), [])
        self.assertEqual(ix.dmx_events(bytes([0, 0, 51]), last), [("dmx.2", 0.0)])

    def test_dmx_events_capped_at_512(self):
        ev = ix.dmx_events(bytes(600), {})
        self.assertEqual(len(ev), 512)
        self.assertTrue(all(source_ok(s) for s, _ in ev))

    def test_sources_valid(self):
        self.assertTrue(source_ok("dmx.1") and source_ok("dmx.512"))
        self.assertFalse(source_ok("dmx.0") or source_ok("dmx.513") or source_ok("dmx"))
        self.assertTrue(source_ok("adc.0") and source_ok("adc.7"))
        self.assertFalse(source_ok("adc.8") or source_ok("adc") or source_ok("adc.-1"))


if __name__ == "__main__":
    unittest.main()
