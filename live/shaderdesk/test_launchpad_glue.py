import unittest

import feedback
import hub
import hubctl
from rutas import RUTAS_POST, HttpError
from show import Store

SRC = "midi.note.1.%d"


def pads(leds, init=""):
    return {"launchpad": {"leds": leds, "lit": {}, "init": init}}


class LedTrackerTest(unittest.TestCase):
    def test_sends_only_changes_and_init_once(self):
        t = feedback.LedTracker()
        first = t.messages(pads({SRC % 11: 22, SRC % 12: 6}, "F0 00 20 29 02 0D 0E 01 F7"))
        self.assertEqual(first[0], bytes.fromhex("F000202902 0D0E01F7".replace(" ", "")))
        self.assertEqual(first[1:], [bytes([0x90, 11, 22]), bytes([0x90, 12, 6])])
        self.assertEqual(t.messages(pads({SRC % 11: 22, SRC % 12: 6}, "F0 00 20 29 02 0D 0E 01 F7")), [])
        self.assertEqual(t.messages(pads({SRC % 11: 22, SRC % 12: 5}, "F0 00 20 29 02 0D 0E 01 F7")), [bytes([0x90, 12, 5])])

    def test_removed_pad_is_switched_off_and_cc_works(self):
        t = feedback.LedTracker()
        t.messages(pads({SRC % 11: 22, "midi.cc.1.91": 5}))
        out = t.messages(pads({SRC % 11: 22}))
        self.assertEqual(out, [bytes([0xB0, 91, 0])])

    def test_model_change_reinitialises_and_resends(self):
        t = feedback.LedTracker()
        t.messages(pads({SRC % 11: 22}, "F0 7D F7"))
        out = t.messages(pads({SRC % 11: 22}, ""))
        self.assertEqual(out, [bytes([0x90, 11, 22])])

    def test_ignores_garbage(self):
        t = feedback.LedTracker()
        for state in (None, {}, {"launchpad": 3}, {"launchpad": {"leds": []}}, pads({SRC % 11: "x", "bad": 5, SRC % 12: 999})):
            self.assertEqual(t.messages(state), [])

    def test_reset_resends_everything(self):
        t = feedback.LedTracker()
        t.messages(pads({SRC % 11: 22}))
        t.reset()
        self.assertEqual(t.messages(pads({SRC % 11: 22})), [bytes([0x90, 11, 22])])


class LedStepTest(unittest.TestCase):
    def test_sends_one_burst(self):
        sent = []
        out = type("O", (), {"send": lambda self, b: sent.append(b)})()
        hub.led_step(feedback.LedTracker(), pads({SRC % 11: 22, SRC % 12: 6}), out)
        self.assertEqual(sent, [bytes([0x90, 11, 22, 0x90, 12, 6])])

    def test_no_output_device_is_fine(self):
        self.assertEqual(len(hub.led_step(feedback.LedTracker(), pads({SRC % 11: 22}), None)), 1)


class HubctlMidiOutTest(unittest.TestCase):
    def test_default_and_validation(self):
        self.assertEqual(hubctl.validate({})["midi"]["out"], "")
        self.assertEqual(hubctl.validate({"midi": {"out": "hw:1,0,0"}})["midi"]["out"], "hw:1,0,0")
        for bad in ("hw:1,0,0; rm -rf /", "$(x)", "-h"):
            with self.assertRaises(ValueError):
                hubctl.validate({"midi": {"out": bad}})

    def test_build_cmd_emits_flag_without_midi_in(self):
        cfg = hubctl.validate({"midi": {"out": "hw:1,0,0"}})
        self.assertEqual(hubctl.build_cmd(cfg, "/h.py", "http://x", python="py"), ["py", "/h.py", "--url", "http://x", "--midi-out", "hw:1,0,0"])

    def test_parse_amidi_list(self):
        text = ("Dir Device    Name\n"
                "IO  hw:1,0,0  Launchpad Mini MIDI 1\n"
                "IO  hw:1,0,1  Launchpad Mini MIDI 2\n"
                "I   hw:2,0,0  Input only\n")
        self.assertEqual(hubctl.parse_amidi_list(text), [{"port": "hw:1,0,0", "name": "Launchpad Mini MIDI 1"},
                                                          {"port": "hw:1,0,1", "name": "Launchpad Mini MIDI 2"}])
        self.assertEqual(hubctl.parse_amidi_list(""), [])


class StoreLaunchpadTest(unittest.TestCase):
    def test_set_state_and_undo(self):
        s = Store()
        self.assertEqual(s.state()["launchpad"]["leds"], {})
        cfg = {"model": "mini_mk3", "pads": [{"source": SRC % 11, "mode": "toggle", "param": "blackout"}], "sliders": []}
        state = s.set_launchpad(cfg)
        self.assertEqual(state["show"]["launchpad"]["pads"][0]["source"], SRC % 11)
        self.assertIn(SRC % 11, state["launchpad"]["leds"])
        self.assertTrue(state["launchpad"]["init"].startswith("F0 00 20 29"))
        with self.assertRaises(ValueError):
            s.set_launchpad({"model": "nope"})

    def test_pad_press_runs_action_through_input(self):
        s = Store()
        s.set_launchpad({"pads": [{"source": SRC % 11, "mode": "toggle", "param": "blackout"}]})
        before = s.state()["values"]["blackout"]
        s.input({"source": SRC % 11, "value": 1.0})
        self.assertNotEqual(s.state()["values"]["blackout"], before)
        self.assertEqual(s.state()["launchpad"]["lit"][SRC % 11]["on"], not before)

    def test_route(self):
        from types import SimpleNamespace
        server = SimpleNamespace(store=Store())
        with self.assertRaises(HttpError) as c:
            RUTAS_POST["/api/launchpad"](server, {})
        self.assertEqual(c.exception.status, 400)
        out = RUTAS_POST["/api/launchpad"](server, {"config": {"model": "mini_legacy"}})
        self.assertEqual(out["show"]["launchpad"]["model"], "mini_legacy")


if __name__ == "__main__":
    unittest.main()
