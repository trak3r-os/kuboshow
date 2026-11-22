import unittest

from hub import parse_midi_clock_line
from model import source_ok
from show import Store


class MidiClockTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now)
        self.store.configure({
            "tempo": {"enabled": True, "mode": "midi", "lfos": [{"id": 1, "wave": "ramp", "beats": 16}]},
            "bindings": [{"source": "clock.phase.4", "param": "feedback", "low": 0, "high": 1}],
        })

    def event(self, kind, value=None, port="20:0"):
        event = {"kind": kind, "at": self.now, "port": port}
        if value is not None:
            event["value"] = value
        return self.store.midi_clock({"events": [event]})

    def clocks(self, count):
        events = []
        for _ in range(count):
            self.now += 1 / 48
            events.append({"kind": "clock", "at": self.now, "port": "20:0"})
        self.store.midi_clock({"events": events})

    def test_alsa_clock_transport_and_song_position_parsing(self):
        self.assertEqual(parse_midi_clock_line(" 20:0   Clock   \n"), ("20:0", "clock", None))
        self.assertEqual(parse_midi_clock_line(" 20:0   Group  1, Timing clock"), ("20:0", "clock", None))
        self.assertEqual(parse_midi_clock_line(" 20:0   Song position pointer      value 123"),
                         ("20:0", "position", 123))
        for kind in ("Start", "Stop", "Continue"):
            self.assertEqual(parse_midi_clock_line(f" 20:0   {kind}"), ("20:0", kind.lower(), None))
        for invalid in ("20:0 Song position pointer value 16384", "20:0 Clock value 1", "20:0 Note on"):
            self.assertIsNone(parse_midi_clock_line(invalid))

    def test_clock_estimates_bpm_while_stopped_and_drives_phrase_inputs(self):
        self.clocks(6)
        state = self.store.state()
        self.assertAlmostEqual(state["tempo"]["bpm"], 120)
        self.assertFalse(state["tempo"]["running"])
        self.assertEqual(state["inputs"]["clock.running"], 0)
        self.assertFalse(state["playing"])
        self.now += .001
        self.event("start")
        self.clocks(49)
        state = self.store.state()
        self.assertTrue(state["tempo"]["running"])
        self.assertEqual(state["tempo"]["beat"], 2)
        for bars in (1, 2, 4, 8, 16):
            source = f"clock.phase.{bars}"
            self.assertTrue(source_ok(source))
            self.assertEqual(state["inputs"][source], round(2 / (4 * bars), 4))
        self.assertEqual(state["values"]["feedback"], .125)
        self.assertEqual(state["inputs"]["lfo.1"], .125)
        self.assertAlmostEqual(state["inputs"]["clock.bpm"], .4)
        self.assertFalse(source_ok("clock.phase.3"))

    def test_stop_hold_continue_seek_and_signal_loss(self):
        self.event("start")
        self.clocks(25)
        self.now += .001
        self.event("stop")
        self.clocks(24)
        state = self.store.state()
        self.assertEqual(state["tempo"]["beat"], 1)
        self.assertEqual(state["inputs"]["clock.phase.1"], .25)
        self.assertEqual(state["inputs"]["clock.beat"], 0)
        self.now += .001
        self.event("continue")
        self.clocks(25)
        self.assertEqual(self.store.state()["tempo"]["beat"], 2)
        self.now += .001
        self.event("position", 80)
        self.assertEqual(self.store.state()["tempo"]["beat"], 20)
        self.assertEqual(self.store.state()["inputs"]["clock.bar"], 0)
        self.clocks(1)
        self.assertEqual(self.store.state()["inputs"]["clock.phase.8"], .625)
        self.now += 2.5
        self.assertEqual(self.store.state()["tempo"]["lock"], "lost")
        self.assertEqual(self.store.state()["inputs"]["clock.phase.8"], .625)
        self.assertEqual(self.store.state()["inputs"]["clock.running"], 0)

    def test_batches_are_atomic_and_a_second_port_is_ignored_while_locked(self):
        self.event("start")
        self.clocks(25)
        self.now += .1
        self.assertEqual(self.event("start", port="22:0")["applied"], 0)
        self.assertEqual(self.store.state()["tempo"]["beat"], 1)
        with self.assertRaises(ValueError):
            self.store.midi_clock({"events": [
                {"kind": "start", "at": self.now, "port": "20:0"},
                {"kind": "position", "at": self.now, "port": "20:0", "value": 16384},
            ]})
        self.assertEqual(self.store.state()["tempo"]["beat"], 1)


if __name__ == "__main__":
    unittest.main()
