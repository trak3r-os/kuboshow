"""timecode_bridge.py: OSC (UDP) timecode receiver that forwards to the authenticated /api/timecode.

Documented alternatives that need no bridge: any controller can POST {"seconds": 12.5, "running": true} to /api/timecode
with the operator token (timestamp over HTTP).

Contract:
  timecode_bridge.parse_timecode_osc(data: bytes) -> list[{"seconds": float, "running": bool}]
      message "/kuboshow/timecode" with args (seconds) or (seconds, running); seconds may be OSC f, d, i or h;
      running may be T, F, i or f (non-zero = true) and defaults to true; bundles are walked recursively;
      anything else (other addresses, negative or non-finite seconds, truncated data) yields nothing and never raises.
  timecode_bridge.TimecodeReceiver(post, host="127.0.0.1", port=0): .port, .start(), .stop(); each valid
      datagram calls post(sample); a failing post never kills the receiver.
  timecode_bridge.main(argv): --url --host --port (default 9100); token only from $KUBOSHOW_OPERATOR_TOKEN.
"""
import math
import socket
import struct
import threading
import unittest

from timecode_bridge import TimecodeReceiver, parse_timecode_osc


def pad(raw):
    return raw + b"\0" * (4 - len(raw) % 4)


def message(address, tags, *args):
    body = pad(address.encode()) + pad(("," + tags).encode())
    for tag, value in zip([t for t in tags if t not in "TF"], args):
        body += {"f": lambda v: struct.pack(">f", v), "d": lambda v: struct.pack(">d", v),
                 "i": lambda v: struct.pack(">i", v), "h": lambda v: struct.pack(">q", v)}[tag](value)
    return body


class ParseTest(unittest.TestCase):
    def test_seconds_and_running(self):
        self.assertEqual(parse_timecode_osc(message("/kuboshow/timecode", "f", 12.5)), [{"seconds": 12.5, "running": True}])
        self.assertEqual(parse_timecode_osc(message("/kuboshow/timecode", "dF", 3.25)), [{"seconds": 3.25, "running": False}])
        self.assertEqual(parse_timecode_osc(message("/kuboshow/timecode", "iT", 7)), [{"seconds": 7.0, "running": True}])
        self.assertEqual(parse_timecode_osc(message("/kuboshow/timecode", "hi", 9, 0)), [{"seconds": 9.0, "running": False}])
        self.assertEqual(parse_timecode_osc(message("/kuboshow/timecode", "ff", 1.0, 0.0)), [{"seconds": 1.0, "running": False}])

    def test_bundle(self):
        first, second = message("/kuboshow/timecode", "f", 1.0), message("/kuboshow/timecode", "f", 2.0)
        bundle = b"#bundle\0" + b"\0" * 8 + struct.pack(">i", len(first)) + first + struct.pack(">i", len(second)) + second
        self.assertEqual([s["seconds"] for s in parse_timecode_osc(bundle)], [1.0, 2.0])

    def test_rejects_everything_else(self):
        for data in (message("/other", "f", 1.0), message("/kuboshow/timecode", "f", -1.0),
                     message("/kuboshow/timecode", "f", math.nan), message("/kuboshow/timecode", "d", math.inf),
                     message("/kuboshow/timecode", "", ), b"", b"garbage", message("/kuboshow/timecode", "f", 1.0)[:-2],
                     message("/kuboshow/timecode", "T")):
            with self.subTest(data=data):
                self.assertEqual(parse_timecode_osc(data), [])


class ReceiverTest(unittest.TestCase):
    def test_forwards_valid_datagrams_and_survives_failures(self):
        got, done = [], threading.Event()

        def post(sample):
            got.append(sample)
            if len(got) == 1:
                raise OSError("desk down")
            done.set()

        receiver = TimecodeReceiver(post)
        receiver.start()
        self.addCleanup(receiver.stop)
        sender = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.addCleanup(sender.close)
        for seconds in (1.0, 2.0):
            sender.sendto(message("/kuboshow/timecode", "f", seconds), ("127.0.0.1", receiver.port))
        sender.sendto(b"junk", ("127.0.0.1", receiver.port))
        self.assertTrue(done.wait(3))
        self.assertEqual([s["seconds"] for s in got], [1.0, 2.0])


if __name__ == "__main__":
    unittest.main()
