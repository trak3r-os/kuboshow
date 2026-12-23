"""The hub's side of a Launchpad with fake devices and processes: lights, hot-plug, inputs and raw MIDI."""
import json
import struct
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import feedback
import hub
import hubctl
import launchpad
import pad_link

AMIDI_MK3 = ("Dir Device    Name\n"
             "IO  hw:1,0,0  Launchpad Mini MK3 LPMiniMK3 DA\n"
             "IO  hw:1,0,1  Launchpad Mini MK3 LPMiniMK3 MI\n")
AMIDI_OTHER = "Dir Device    Name\nIO  hw:2,0,0  UM-ONE MIDI 1\n"
ASEQ = (" Port    Client name                      Port name\n"
        " 20:0    Launchpad Mini MK3               Launchpad Mini MK3 LPMiniMK3 DA\n"
        " 24:0    nanoKONTROL2                     nanoKONTROL2 nanoKONTROL2 _ CTR\n")
INIT = "F0 00 20 29 02 0D 0E 01 F7"


def wait(condition):
    for _ in range(300):
        if condition():
            return True
        time.sleep(0.01)
    return False


class FakeOut:
    opened = []

    def __init__(self, port):
        self.port, self.sent, self.failed, self.closed = port, [], False, False
        FakeOut.opened.append(self)

    def send(self, data):
        self.sent.append(data)

    def close(self):
        self.closed = True


class Rig:
    def __init__(self, out="auto"):
        FakeOut.opened = []
        self.listing, self.now, self.plugged, self.posted = AMIDI_MK3, 0.0, 1, []
        self.answer = {"leds": {"midi.note.1.81": 53, "midi.cc.1.91": 1}, "init": INIT, "custom": False}

        def post(body):
            self.posted.append(body)
            return self.answer

        self.link = pad_link.PadLink("http://desk", out=out, run=lambda *a, **k: SimpleNamespace(stdout=self.listing),
                                     midi_out=FakeOut, stamp=lambda port: self.plugged, clock=lambda: self.now,
                                     sleep=lambda s: None, post=post)

    def step(self, later=1.0):
        self.now += later
        return self.link.step()


class PadLinkTest(unittest.TestCase):
    def test_finds_the_launchpad_and_draws_every_pad(self):
        rig = Rig()
        rig.step()
        out = FakeOut.opened[0]
        self.assertEqual(out.port, "hw:1,0,1")
        self.assertEqual(rig.posted, [{"device": "mini_mk3", "name": "Launchpad Mini MK3"}])
        self.assertEqual(out.sent[0], bytes.fromhex(INIT))
        frame = out.sent[1]
        self.assertEqual(len(frame), 80 * 3)        # unmapped pads are switched off too
        self.assertIn(bytes([0x90, 81, 53]), frame)
        self.assertIn(bytes([0xB0, 91, 1]), frame)
        self.assertIn(bytes([0x80, 11, 0]), frame)
        rig.step()
        self.assertEqual(len(out.sent), 2)          # nothing changed, nothing sent
        rig.answer = dict(rig.answer, leds={"midi.note.3.81": 53, "midi.cc.1.91": 1})
        rig.step()
        self.assertEqual(out.sent[-1], bytes([0x90 - 0x10, 81, 0, 0x92, 81, 53]))

    def test_unplug_is_reported_and_replug_redraws(self):
        rig = Rig()
        rig.step()
        rig.listing = ""
        rig.step()
        self.assertEqual(rig.posted[-1], {"device": None, "name": ""})
        self.assertTrue(FakeOut.opened[0].closed)
        count = len(rig.posted)
        rig.step()
        self.assertEqual(len(rig.posted), count)    # nothing to say until it is back
        rig.listing = AMIDI_MK3
        rig.step()
        self.assertEqual(FakeOut.opened[1].sent[0], bytes.fromhex(INIT))
        self.assertEqual(len(FakeOut.opened[1].sent[1]), 240)

    def test_replug_between_two_looks_or_a_failed_write_also_redraws(self):
        rig = Rig()
        rig.step()
        rig.plugged = 2
        rig.step()
        self.assertEqual(len(FakeOut.opened), 2)
        FakeOut.opened[1].failed = True
        rig.step()
        self.assertEqual(len(FakeOut.opened), 3)
        self.assertEqual(FakeOut.opened[2].sent[0], bytes.fromhex(INIT))

    def test_off_reports_the_device_and_writes_nothing(self):
        rig = Rig("off")
        rig.step()
        self.assertEqual(rig.posted[0]["device"], "mini_mk3")
        self.assertEqual(FakeOut.opened, [])

    def test_another_controller_only_gets_a_map_made_for_it(self):
        rig = Rig("hw:2,0,0")
        rig.listing = AMIDI_OTHER
        rig.step()
        self.assertFalse(rig.link.is_launchpad())
        self.assertEqual(FakeOut.opened[0].sent, [])
        rig.answer = dict(rig.answer, custom=True, init="")
        rig.step()
        self.assertEqual(FakeOut.opened[0].sent, [bytes([0xB0, 91, 1, 0x90, 81, 53])])

    def test_close_darkens_the_pads_and_leaves_programmer_mode(self):
        rig = Rig()
        rig.step()
        rig.link.close()
        out = FakeOut.opened[0]
        self.assertEqual(out.sent[-1], bytes.fromhex("F0 00 20 29 02 0D 0E 00 F7"))
        self.assertEqual(len(out.sent[-2]), 240)
        self.assertTrue(out.closed)


class RawMidiTest(unittest.TestCase):
    def open(self, port, got_subdevice=1, fail=None):
        calls, closed = [], []

        def open_(path, flags):
            if fail and path.endswith(fail):
                raise OSError("no")
            calls.append(path)
            return len(calls)

        def ioctl(fd, request, arg):
            calls.append((request, arg if isinstance(arg, bytes) else len(arg)))
            if not isinstance(arg, bytes):
                struct.pack_into("I", arg, 4, got_subdevice)

        fd = feedback.open_rawmidi(port, open_=open_, ioctl=ioctl, close=closed.append, blocking=lambda *a: None)
        return fd, calls, closed

    def test_subdevice_is_chosen_through_the_control_device_and_checked(self):
        fd, calls, closed = self.open("hw:1,0,1")
        self.assertEqual(calls[0], "/dev/snd/controlC1")
        self.assertEqual(calls[1], (0x40045542, struct.pack("i", 1)))
        self.assertEqual(calls[2], "/dev/snd/midiC1D0")
        self.assertEqual(calls[3], (0x810C5701, 268))
        self.assertIsNotNone(fd)
        self.assertEqual(closed, [1])               # only the control device

    def test_wrong_subdevice_or_missing_node_gives_up(self):
        fd, _, closed = self.open("hw:1,0,1", got_subdevice=0)
        self.assertIsNone(fd)
        self.assertEqual(len(closed), 2)
        self.assertIsNone(self.open("hw:1,0", fail="midiC1D0")[0])
        self.assertIsNone(feedback.open_rawmidi("virtual"))

    def test_midi_out_writes_in_full_and_reports_a_dead_device(self):
        written = []
        out = feedback.MidiOut("hw:1,0,0", opener=lambda port: 9,
                               write=lambda fd, data: written.append(bytes(data[:2])) or len(written[-1]),
                               close=lambda fd: None)
        out.send(b"abcde")
        self.assertEqual(b"".join(written), b"abcde")
        self.assertFalse(out.failed)

        def gone(fd, data):
            raise OSError(19, "No such device")

        out._write = gone
        out.send(b"x")
        self.assertTrue(out.failed)
        self.assertEqual(out.errors, 1)

    def test_falls_back_to_amidi(self):
        calls = []
        out = feedback.MidiOut("hw:1,0,0", opener=lambda port: None,
                               run=lambda cmd, **kw: calls.append(cmd) or SimpleNamespace(returncode=1))
        out.send(b"\x90\x01\x02")
        self.assertEqual(calls, [["amidi", "-p", "hw:1,0,0", "-S", "90 01 02"]])
        self.assertTrue(out.failed)


class _Collector(BaseHTTPRequestHandler):
    def do_POST(self):
        self.server.events += json.loads(self.rfile.read(int(self.headers["Content-Length"])))["events"]
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


class SenderTest(unittest.TestCase):
    def setUp(self):
        self.httpd = HTTPServer(("127.0.0.1", 0), _Collector)
        self.httpd.events = []
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.sender = hub.Sender("http://127.0.0.1:%d" % self.httpd.server_port)
        self.sender.lock = threading.RLock()
        time.sleep(0.05)            # the thread has moved on to the reentrant lock
        self.addCleanup(self.httpd.server_close)
        self.addCleanup(self.httpd.shutdown)
        self.addCleanup(setattr, self.sender, "stop", True)

    def push(self, *events, **kw):
        with self.sender.lock:      # hold the sender back so that all of it falls inside one cycle
            for source, value in events:
                self.sender.push(source, value, **kw)

    def got(self, count):
        self.assertTrue(wait(lambda: len(self.httpd.events) >= count), self.httpd.events)
        time.sleep(0.1)
        return [(e["source"], e["value"]) for e in self.httpd.events]

    def test_a_fast_tap_arrives_whole_and_in_order(self):
        note, cc = "midi.note.1.81", "midi.cc.1.91"
        tap = [(note, 1.0), (cc, 1.0), (note, 0.0), (cc, 0.0), (note, 1.0), (note, 0.0)]
        self.push(*tap)
        self.assertEqual(self.got(6), tap)

    def test_knobs_are_still_coalesced(self):
        self.push(*[("midi.cc.1.7", v / 127) for v in range(10, 60)])
        self.assertEqual(self.got(1), [("midi.cc.1.7", 59 / 127)])

    def test_a_knob_turned_to_the_end_and_back(self):
        self.push(*[("midi.cc.1.7", v) for v in (0.5, 0.9, 1.0, 1.0, 0.8)])
        self.assertEqual(self.got(2), [("midi.cc.1.7", 1.0), ("midi.cc.1.7", 0.8)])

    def test_other_controllers_are_marked(self):
        self.push(("midi.cc.1.19", 0.5), launchpad=False)
        self.push(("midi.note.1.81", 1.0))
        self.got(2)
        marks = {e["source"]: e.get("launchpad") for e in self.httpd.events}
        self.assertEqual(marks, {"midi.cc.1.19": False, "midi.note.1.81": None})


class FakeProcess:
    def __init__(self, cmd, lines):
        self.cmd, self.lines, self.ended = cmd, list(lines), threading.Event()
        self.stdout = self.read()

    def read(self):
        yield from self.lines
        self.ended.wait(5)

    def poll(self):
        return 0 if self.ended.is_set() else None

    def terminate(self):
        self.ended.set()

    def wait(self, timeout=None):
        return 0


class MidiInputsTest(unittest.TestCase):
    def setUp(self):
        self.pushed, self.processes, self.listing, self.lines = [], [], ASEQ, {}
        sender = SimpleNamespace(push=lambda *a: self.pushed.append(a), push_clock=lambda *a: None)

        def popen(cmd, **kw):
            self.processes.append(FakeProcess(cmd, self.lines.get(cmd[-1], [])))
            return self.processes[-1]

        self.inputs = hub.MidiInputs(sender, run=lambda *a, **k: SimpleNamespace(stdout=self.listing), popen=popen)
        self.addCleanup(lambda: [p.terminate() for p in self.processes])

    def test_one_reader_per_port_as_devices_come_and_go(self):
        self.listing = ""
        self.inputs.scan()
        self.assertEqual(self.processes, [])
        self.listing = ASEQ
        self.inputs.scan()
        self.inputs.scan()
        self.assertEqual([p.cmd for p in self.processes], [["aseqdump", "-p", "20:0"], ["aseqdump", "-p", "24:0"]])
        self.listing = ASEQ.replace(" 24:0", " 28:0")
        self.inputs.scan()
        self.assertTrue(self.processes[1].ended.is_set())
        self.assertFalse(self.processes[0].ended.is_set())      # the Launchpad is not disturbed
        self.assertEqual(sorted(self.inputs.readers), ["20:0", "28:0"])

    def test_held_pads_are_released_when_the_cable_is_pulled(self):
        self.lines = {"20:0": [" 20:0   Note on                 0, note 31, velocity 127\n",
                               " 20:0   Control change          0, controller 91, value 127\n",
                               "  0:1   Port unsubscribed       20:0 -> 128:0\n"],
                      "24:0": [" 24:0   Control change          0, controller 19, value 127\n"]}
        self.inputs.scan()
        self.assertTrue(wait(lambda: len(self.pushed) >= 5))
        launchpad_events = [e for e in self.pushed if e[2]]
        self.assertEqual(launchpad_events, [("midi.note.1.31", 1.0, True), ("midi.cc.1.91", 1.0, True),
                                            ("midi.cc.1.91", 0.0, True), ("midi.note.1.31", 0.0, True)])
        self.assertEqual([e for e in self.pushed if not e[2]], [("midi.cc.1.19", 1.0, False)])
        self.assertTrue(wait(lambda: not self.inputs.readers["20:0"].alive()))
        self.lines = {}
        self.inputs.scan()                                      # still listed (replugged): listened to again
        self.assertEqual(len(self.processes), 3)


class HubctlTest(unittest.TestCase):
    def test_off_and_detection(self):
        def cmd(midi):
            return hubctl.build_cmd(hubctl.validate({"midi": midi}), "/h.py", "http://x", python="py")
        self.assertEqual(cmd({"enabled": True, "out": "off"})[-3:], ["--midi", "--midi-out", "off"])
        self.assertIsNone(cmd({"enabled": False, "out": "off"}))
        self.assertEqual(cmd({"enabled": True, "out": ""})[-1], "--midi")

        def run(command, **kw):
            return SimpleNamespace(returncode=0, stdout=AMIDI_MK3 if command[0] == "amidi" else "")

        self.assertEqual(hubctl.detect(run=run)["launchpad"],
                         {"port": "hw:1,0,1", "kind": "mini_mk3", "name": "Launchpad Mini MK3"})


if __name__ == "__main__":
    unittest.main()
