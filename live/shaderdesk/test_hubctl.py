import json
import os
import tempfile
import unittest
from unittest import mock

import hubctl


ASEQDUMP_SAMPLE = """ Port    Client name                      Port name
  0:0    System                           Timer
 14:0    Midi Through                     Midi Through Port-0
 20:0    nanoKONTROL2                     nanoKONTROL2 MIDI 1
"""

ARECORD_SAMPLE = """ **** List of CAPTURE Hardware Devices ****
 card 1: USB [USB Audio], device 0: USB Audio [USB Audio]
   Subdevices: 1/1
"""


# Above the largest pid Linux hands out: stop() signals the process group, and a small fake pid can be real.
NO_PID = 10_000_000


class FakeProc:
    def __init__(self, pid=NO_PID, lines=None, rc=None):
        self.pid = pid
        self._lines = lines or []
        self._rc = rc
        self.stderr = iter(self._lines)

    def poll(self):
        return self._rc

    def wait(self, timeout=None):
        return self._rc if self._rc is not None else 0


class TestParse(unittest.TestCase):
    def test_aseqdump(self):
        res = hubctl.parse_aseqdump_list(ASEQDUMP_SAMPLE)
        self.assertEqual(
            res,
            [{"port": "20:0", "name": "nanoKONTROL2 · nanoKONTROL2 MIDI 1"}],
        )

    def test_arecord(self):
        res = hubctl.parse_arecord_list(ARECORD_SAMPLE)
        self.assertEqual(
            res,
            [{"device": "plughw:1,0", "name": "USB Audio"}],
        )


class TestValidate(unittest.TestCase):
    def test_valid(self):
        cfg = {
            "simulate": True,
            "midi": {"enabled": True, "port": "20:0"},
            "audio": {"enabled": True, "device": "hw:1,0"},
            "osc": {"enabled": True, "port": 9000},
            "gpio": {"enabled": True, "pins": [17, 27]},
        }
        out = hubctl.validate(cfg)
        self.assertEqual(out["simulate"], True)
        self.assertEqual(out["midi"]["port"], "20:0")
        self.assertEqual(out["audio"]["device"], "hw:1,0")
        self.assertEqual(out["osc"]["port"], 9000)
        self.assertEqual(out["gpio"]["pins"], [17, 27])
        # does not mutate the input
        self.assertEqual(cfg["gpio"]["pins"], [17, 27])

    def test_defaults_fill(self):
        out = hubctl.validate({})
        self.assertEqual(out, hubctl.DEFAULT)

    def test_unknown_keys_discarded(self):
        out = hubctl.validate({"foo": 1, "midi": {"bar": 2}})
        self.assertNotIn("foo", out)
        self.assertNotIn("bar", out["midi"])

    def test_reject_midi_port_injection(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"midi": {"enabled": True, "port": "20:0; rm -rf /"}})

    def test_reject_audio_dash(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"audio": {"enabled": True, "device": "-x"}})

    def test_reject_osc_low(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"osc": {"enabled": True, "port": 80}})

    def test_reject_osc_bool(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"osc": {"enabled": True, "port": True}})

    def test_reject_gpio_low(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"gpio": {"enabled": True, "pins": [1]}})

    def test_reject_gpio_dup(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"gpio": {"enabled": True, "pins": [17, 17]}})

    def test_reject_gpio_too_many(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"gpio": {"enabled": True, "pins": list(range(2, 19))}})

    def test_reject_enabled_string(self):
        with self.assertRaises(ValueError):
            hubctl.validate({"midi": {"enabled": "yes"}})

    def test_gpio_string_normalized(self):
        out = hubctl.validate({"gpio": {"enabled": True, "pins": "17, 27"}})
        self.assertEqual(out["gpio"]["pins"], [17, 27])


class TestBuildCmd(unittest.TestCase):
    def test_all_enabled(self):
        cfg = hubctl.validate({
            "simulate": True,
            "midi": {"enabled": True, "port": "20:0"},
            "audio": {"enabled": True, "device": "hw:1,0"},
            "osc": {"enabled": True, "port": 9000},
            "gpio": {"enabled": True, "pins": [17, 27]},
        })
        cmd = hubctl.build_cmd(cfg, "/opt/hub.py", "http://localhost:8080", python="/usr/bin/python3")
        self.assertEqual(
            cmd,
            [
                "/usr/bin/python3",
                "/opt/hub.py",
                "--url",
                "http://localhost:8080",
                "--midi",
                "20:0",
                "--audio",
                "hw:1,0",
                "--osc",
                "9000",
                "--gpio",
                "17,27",
                "--simulate",
            ],
        )

    def test_none(self):
        cfg = hubctl.validate({})
        self.assertIsNone(hubctl.build_cmd(cfg, "/opt/hub.py", "http://x"))

    def test_midi_no_port(self):
        cfg = hubctl.validate({"midi": {"enabled": True, "port": ""}})
        cmd = hubctl.build_cmd(cfg, "/opt/hub.py", "http://x", python="py")
        self.assertEqual(cmd, ["py", "/opt/hub.py", "--url", "http://x", "--midi"])


class TestPersistence(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            mgr = hubctl.HubManager(d, "http://x", "/opt/hub.py")
            self.addCleanup(mgr.stop)
            cfg = {"osc": {"enabled": True, "port": 9001}}
            mgr.set_config(cfg)
            mgr2 = hubctl.HubManager(d, "http://x", "/opt/hub.py")
            self.assertEqual(mgr2.config["osc"]["port"], 9001)

    def test_corrupt_file(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "hub.json")
            with open(path, "w") as f:
                f.write("not json")
            mgr = hubctl.HubManager(d, "http://x", "/opt/hub.py")
            self.assertEqual(mgr.config, hubctl.DEFAULT)


class TestHubManager(unittest.TestCase):
    def test_set_config_starts(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []

            def fake_popen(cmd, **kw):
                calls.append(cmd)
                return FakeProc(pid=NO_PID + len(calls), lines=["ok"])

            mgr = hubctl.HubManager(d, "http://x", "/opt/hub.py", python="py", popen=fake_popen)
            st = mgr.set_config({"osc": {"enabled": True, "port": 9000}})
            self.assertTrue(st["running"])
            self.assertEqual(calls[0], ["py", "/opt/hub.py", "--url", "http://x", "--osc", "9000"])

            st2 = mgr.set_config({"midi": {"enabled": True, "port": "20:0"}})
            self.assertTrue(st2["running"])
            self.assertEqual(calls[1], ["py", "/opt/hub.py", "--url", "http://x", "--midi", "20:0"])

    def test_stop_kills_group(self):
        with tempfile.TemporaryDirectory() as d:
            proc = FakeProc(pid=5555, lines=[])

            def fake_popen(cmd, **kw):
                return proc

            mgr = hubctl.HubManager(d, "http://x", "/opt/hub.py", python="py", popen=fake_popen)
            mgr.set_config({"osc": {"enabled": True, "port": 9000}})

            with mock.patch("os.getpgid", return_value=5555) as gp, \
                 mock.patch("os.killpg") as kp:
                mgr.stop()
                gp.assert_called()
                kp.assert_called_with(5555, hubctl.signal.SIGTERM)

            self.assertFalse(mgr.status()["running"])

    def test_oserror_last_error(self):
        with tempfile.TemporaryDirectory() as d:
            def fake_popen(cmd, **kw):
                raise OSError("cannot launch")

            mgr = hubctl.HubManager(d, "http://x", "/opt/hub.py", python="py", popen=fake_popen)
            st = mgr.set_config({"osc": {"enabled": True, "port": 9000}})
            self.assertFalse(st["running"])
            self.assertEqual(st["last_error"], "cannot launch")


class TestDetect(unittest.TestCase):
    def test_missing_binary(self):
        def fake_run(cmd, **kw):
            raise FileNotFoundError(cmd[0])

        res = hubctl.detect(run=fake_run)
        self.assertEqual(res["midi"], [])
        self.assertEqual(res["audio"], [{"device": "default", "name": "By default (ALSA)"}])
        self.assertIn("aseqdump", res["missing"])
        self.assertIn("arecord", res["missing"])

    def test_success(self):
        class R:
            def __init__(self, out, rc=0):
                self.stdout = out
                self.returncode = rc

        def fake_run(cmd, **kw):
            if cmd[0] == "aseqdump":
                return R(ASEQDUMP_SAMPLE)
            return R(ARECORD_SAMPLE)

        res = hubctl.detect(run=fake_run)
        self.assertEqual(
            res["midi"],
            [{"port": "20:0", "name": "nanoKONTROL2 · nanoKONTROL2 MIDI 1"}],
        )
        self.assertIn({"device": "plughw:1,0", "name": "USB Audio"}, res["audio"])
        self.assertEqual(res["missing"], [])


if __name__ == "__main__":
    unittest.main()
