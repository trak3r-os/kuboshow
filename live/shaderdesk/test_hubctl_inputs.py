"""Hub config for the extra inputs, first-boot defaults and auto audio device choice."""
import json
import os
import tempfile
import unittest

import hub
import hubctl

LISTING = """**** List of CAPTURE Hardware Devices ****
card 1: MS2109 [MS2109], device 0: USB Audio [USB Audio]
  Subdevices: 1/1
card 2: UA25 [UA-25], device 0: USB Audio [USB Audio]
  Subdevices: 1/1
"""


class ExtraInputsConfig(unittest.TestCase):
    def test_defaults_off_and_cmd_flags(self):
        cfg = hubctl.validate({})
        for k in ("joystick", "artnet", "sacn", "adc"):
            self.assertFalse(cfg[k]["enabled"])
        self.assertIsNone(hubctl.build_cmd(cfg, "hub.py", "http://x", "py"))

    def test_flags(self):
        cfg = hubctl.validate({
            "joystick": {"enabled": True, "path": "/dev/input/js1"},
            "artnet": {"enabled": True, "universe": 3},
            "sacn": {"enabled": True, "universe": 7},
            "adc": {"enabled": True, "bus": 1, "addr": 0x49},
        })
        cmd = hubctl.build_cmd(cfg, "hub.py", "http://x", "py")
        joined = " ".join(cmd)
        self.assertIn("--joystick /dev/input/js1", joined)
        self.assertIn("--artnet 3", joined)
        self.assertIn("--sacn 7", joined)
        self.assertIn("--adc 1:0x49", joined)

    def test_joystick_auto_has_no_path_arg(self):
        cfg = hubctl.validate({"joystick": {"enabled": True}})
        cmd = hubctl.build_cmd(cfg, "hub.py", "http://x", "py")
        self.assertIn("--joystick", cmd)
        self.assertNotIn("/dev/input", " ".join(cmd))

    def test_rejects_bad_values(self):
        bad = [
            {"joystick": {"path": "/etc/passwd"}},
            {"joystick": {"path": "/dev/input/js1; rm"}},
            {"joystick": {"enabled": "yes"}},
            {"artnet": {"universe": -1}},
            {"artnet": {"universe": 40000}},
            {"artnet": {"universe": True}},
            {"sacn": {"universe": 0}},
            {"sacn": {"universe": 64000}},
            {"sacn": []},
            {"adc": {"bus": 10}},
            {"adc": {"addr": 0x10}},
            {"adc": {"addr": 0x4C}},
            {"adc": {"bus": "1"}},
            {"adc": None},
        ]
        for cfg in bad:
            with self.subTest(cfg=cfg):
                with self.assertRaises(ValueError):
                    hubctl.validate(cfg)

    def test_old_saved_config_still_loads(self):
        old = {"simulate": False, "midi": {"enabled": True, "port": ""}}
        cfg = hubctl.validate(old)
        self.assertTrue(cfg["midi"]["enabled"])
        self.assertFalse(cfg["adc"]["enabled"])


class FirstRun(unittest.TestCase):
    def _mgr(self, d):
        return hubctl.HubManager(d, "http://127.0.0.1:1", "hub.py", "py", popen=lambda *a, **k: None)

    def test_first_boot_enables_inputs(self):
        with tempfile.TemporaryDirectory() as d:
            cfg = self._mgr(d).config
            for k in ("midi", "audio", "osc", "joystick"):
                self.assertTrue(cfg[k]["enabled"], k)
            self.assertEqual(cfg["audio"]["device"], "auto")
            self.assertFalse(cfg["adc"]["enabled"])
            self.assertFalse(cfg["simulate"])

    def test_first_boot_choice_is_written_to_disk(self):
        with tempfile.TemporaryDirectory() as d:
            first = self._mgr(d).config
            path = os.path.join(d, "hub.json")
            self.assertTrue(os.path.exists(path))
            with open(path) as f:
                self.assertEqual(json.load(f), first)
            self.assertEqual(self._mgr(d).config, first)

    def test_saved_choice_wins_over_first_boot(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "hub.json"), "w") as f:
                json.dump({"audio": {"enabled": False}}, f)
            cfg = self._mgr(d).config
            self.assertFalse(cfg["audio"]["enabled"])
            self.assertFalse(cfg["midi"]["enabled"])

    def test_corrupt_file_falls_back_to_defaults_not_crash(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "hub.json"), "w") as f:
                f.write("{not json")
            self._mgr(d).config


class AutoAudio(unittest.TestCase):
    def test_prefers_real_interface_over_capture_dongle(self):
        self.assertEqual(hub.choose_capture(LISTING), "plughw:2,0")

    def test_falls_back_to_first_card(self):
        only = "card 1: MS2109 [MS2109], device 0: USB Audio [USB Audio]\n"
        self.assertEqual(hub.choose_capture(only), "plughw:1,0")

    def test_none_when_no_capture_cards(self):
        self.assertIsNone(hub.choose_capture("**** List of CAPTURE Hardware Devices ****\n"))
        self.assertIsNone(hub.choose_capture(""))

    def test_detect_lists_joysticks_key(self):
        res = hubctl.detect(run=lambda *a, **k: (_ for _ in ()).throw(FileNotFoundError()))
        self.assertIn("joystick", res)


if __name__ == "__main__":
    unittest.main()
