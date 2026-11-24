import os
import tempfile
import unittest
from show import Store
from model import validate, checked, source_ok

class TestShow(unittest.TestCase):
    def test_timeline_and_playback(self):
        t = [0.0]
        s = Store(clock=lambda: t[0])
        doc = {
            "duration": 4,
            "loop": False,
            "base": {"hue": 0.1},
            "tracks": [{"param": "hue", "keys": [{"t": 1, "value": 0.2}, {"t": 3, "value": 0.8}]}]
        }
        s.configure(doc)
        s.transport({"action": "play"})

        t[0] = 0.5
        self.assertAlmostEqual(s.snapshot()["hue"], 0.1, places=7)
        t[0] = 1.0
        self.assertAlmostEqual(s.snapshot()["hue"], 0.2, places=7)
        t[0] = 2.0
        self.assertAlmostEqual(s.snapshot()["hue"], 0.5, places=7)
        t[0] = 3.0
        self.assertAlmostEqual(s.snapshot()["hue"], 0.8, places=7)
        t[0] = 5.0
        self.assertFalse(s.state()["playing"])
        self.assertAlmostEqual(s.state()["position"], 4.0, places=7)

        doc_loop = {
            "duration": 4,
            "loop": True,
            "base": {"hue": 0.1},
            "tracks": [{"param": "hue", "keys": [{"t": 1, "value": 0.2}, {"t": 3, "value": 0.8}]}]
        }
        s.configure(doc_loop)
        s.transport({"action": "play"})
        t[0] = 6.0
        self.assertAlmostEqual(s.snapshot()["hue"], 0.2, places=7)
        s.transport({"action": "seek", "position": 2.0})
        self.assertAlmostEqual(s.snapshot()["hue"], 0.5, places=7)

    def test_bindings_and_updates(self):
        t = [0.0]
        s = Store(clock=lambda: t[0])
        doc = {
            "duration": 1,
            "loop": False,
            "base": {"mix": 0.5},
            "bindings": [
                {"source": "midi.cc.1.7", "param": "mix", "low": 0.2, "high": 0.6}
            ]
        }
        s.configure(doc)
        s.input({"source": "midi.cc.1.7", "value": 0.5})
        self.assertAlmostEqual(s.snapshot()["mix"], 0.4, places=7)
        s.update({"mix": 0.9})
        self.assertAlmostEqual(s.snapshot()["mix"], 0.9, places=7)
        s.input({"source": "midi.cc.1.7", "value": 1.0})
        self.assertAlmostEqual(s.snapshot()["mix"], 0.6, places=7)

        doc_text = {
            "duration": 1,
            "loop": False,
            "base": {"material": "weave"},
            "bindings": [
                {"source": "midi.note.1.5", "param": "material", "low": "weave", "high": "cobre"}
            ]
        }
        s.configure(doc_text)
        s.input({"source": "midi.note.1.5", "value": 0.3})
        self.assertEqual(s.snapshot()["material"], "weave")
        s.input({"source": "midi.note.1.5", "value": 0.7})
        self.assertEqual(s.snapshot()["material"], "cobre")

        with self.assertRaises(ValueError):
            s.update({"mix": 0.5, "gamma": 0})
        snap = {k: v for k, v in s.snapshot().items() if not k.startswith(("iBand", "iOnset"))}
        self.assertEqual(snap, {**s.state()["values"], "shader": s.state()["shader"], "outputs": s.state()["show"]["outputs"]})

    def test_project_roundtrip_and_validation(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            s = Store(data=tmpdir)
            doc = {
                "duration": 2,
                "loop": False,
                "base": {"hue": 0.3, "blackout": False},
                "tracks": []
            }
            s.configure(doc)
            s.update({"blackout": True})
            s.project({"action": "save", "name": "Amber"})
            self.assertTrue(s.state()["values"]["blackout"])

            s2 = Store(data=tmpdir)
            s2.project({"action": "load", "name": "Amber"})
            # blackout is operator state: not persisted in the project
            self.assertFalse(s2.state()["values"]["blackout"])
            s2.update({"blackout": True})
            s2.transport({"action": "stop"})
            self.assertTrue(s2.state()["values"]["blackout"])

            self.assertEqual(s2.state()["show"]["name"], "Amber")

            with self.assertRaises(ValueError):
                s2.project({"action": "load", "name": "../etc/passwd"})
            with self.assertRaises(ValueError):
                s2.project({"action": "save", "name": "bad/name"})

            doc_invalid = {
                "duration": 1,
                "loop": False,
                "base": {},
                "tracks": [{"param": "blackout", "keys": []}]
            }
            with self.assertRaises(ValueError):
                validate(doc_invalid)

            self.assertTrue(source_ok("midi.cc.1.7"))
            self.assertFalse(source_ok("invalid..source"))
            self.assertEqual(checked("hue", 0.5), 0.5)
            with self.assertRaises(ValueError):
                checked("hue", 2.0)
            with self.assertRaises(ValueError):
                checked("gamma", -1.0)

            s3 = Store()
            s3.project({"action": "save", "name": "test"})
            self.assertIn("test", s3.state()["projects"])
            s3.project({"action": "load", "name": "test"})
            self.assertEqual(s3.state()["show"]["name"], "test")

            s4 = Store()
            s4.project({"action": "save", "name": "test2"})
            s4.project({"action": "load", "name": "test2"})
            self.assertEqual(s4.state()["show"]["name"], "test2")


class TestOutputs(unittest.TestCase):
    def test_default_output(self):
        s = Store()
        st = s.state()
        self.assertIn("outputs", st["show"])
        outs = st["show"]["outputs"]
        self.assertEqual(len(outs), 1)
        o = outs[0]
        self.assertEqual(o["name"], "main")
        self.assertTrue(o["enabled"])
        self.assertEqual(o["region"], {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0})
        self.assertEqual(o["crop"], {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0})
        self.assertEqual(o["blend"], {"l": 0.0, "r": 0.0, "t": 0.0, "b": 0.0})
        self.assertEqual(o["blendGamma"], 1.0)
        self.assertEqual(o["blendPower"], 1.0)
        self.assertEqual(o["gamma"], 1.0)
        self.assertEqual(o["brightness"], 1.0)
        self.assertEqual(o["corners"], [[0.0, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]])
        self.assertFalse(o["testPattern"])

    def test_set_patch(self):
        s = Store()
        s.output({"action": "set", "index": 0, "patch": {
            "name": "left",
            "region": {"x": 0.0, "y": 0.0, "w": 0.5, "h": 1.0},
            "crop": {"l": 0.05, "r": 0.05, "t": 0.0, "b": 0.0},
            "blend": {"l": 0.0, "r": 0.1, "t": 0.0, "b": 0.0},
            "blendGamma": 2.0,
            "blendPower": 2.5,
            "gamma": 1.5,
            "brightness": 1.2,
            "corners": [[0.1, 0.0], [-0.1, 0.0], [0.0, 0.0], [0.0, 0.0]],
            "testPattern": True,
        }})
        o = s.state()["show"]["outputs"][0]
        self.assertEqual(o["name"], "left")
        self.assertEqual(o["region"]["w"], 0.5)
        self.assertEqual(o["blend"]["r"], 0.1)
        self.assertEqual(o["blendGamma"], 2.0)
        self.assertEqual(o["blendPower"], 2.5)
        self.assertEqual(o["gamma"], 1.5)
        self.assertEqual(o["brightness"], 1.2)
        self.assertEqual(o["corners"][0], [0.1, 0.0])
        self.assertTrue(o["testPattern"])

    def test_add_remove_reset(self):
        s = Store()
        s.output({"action": "add", "output": {
            "name": "right",
            "region": {"x": 0.5, "y": 0.0, "w": 0.5, "h": 1.0},
        }})
        outs = s.state()["show"]["outputs"]
        self.assertEqual(len(outs), 2)
        self.assertEqual(outs[1]["name"], "right")
        self.assertEqual(outs[1]["region"]["x"], 0.5)

        s.output({"action": "remove", "index": 1})
        outs = s.state()["show"]["outputs"]
        self.assertEqual(len(outs), 1)

        s.output({"action": "add"})
        outs = s.state()["show"]["outputs"]
        self.assertEqual(len(outs), 2)
        self.assertEqual(outs[1]["name"], "out1")

        s.output({"action": "reset"})
        outs = s.state()["show"]["outputs"]
        self.assertEqual(len(outs), 1)
        self.assertEqual(outs[0]["name"], "main")

    def test_validation_errors(self):
        s = Store()
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"region": {"x": 0.0, "y": 0.0, "w": 0.0, "h": 1.0}}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"crop": {"l": 0.6, "r": 0.0, "t": 0.0, "b": 0.0}}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"blendGamma": 0.5}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"blendPower": 5.0}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"gamma": 3.0}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"brightness": 2.0}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"corners": [[0.5, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]]}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"name": "x" * 25}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"enabled": 1}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 0, "patch": {"testPattern": 1}})
        with self.assertRaises(ValueError):
            s.output({"action": "set", "index": 5, "patch": {}})
        with self.assertRaises(ValueError):
            s.output({"action": "remove", "index": 0})
        with self.assertRaises(ValueError):
            s.output({"action": "add", "output": {"name": "a"}})
            s.output({"action": "add", "output": {"name": "b"}})
            s.output({"action": "add", "output": {"name": "c"}})
            s.output({"action": "add", "output": {"name": "d"}})
            s.output({"action": "add", "output": {"name": "e"}})
        with self.assertRaises(ValueError):
            s.output({"action": "bogus"})

    def test_configure_with_outputs(self):
        s = Store()
        doc = {
            "duration": 1,
            "loop": False,
            "base": {},
            "tracks": [],
            "outputs": [
                {"name": "a", "region": {"x": 0.0, "y": 0.0, "w": 0.5, "h": 1.0}},
                {"name": "b", "region": {"x": 0.5, "y": 0.0, "w": 0.5, "h": 1.0}},
            ],
        }
        s.configure(doc)
        outs = s.state()["show"]["outputs"]
        self.assertEqual(len(outs), 2)
        self.assertEqual(outs[0]["name"], "a")
        self.assertEqual(outs[1]["name"], "b")

        with self.assertRaises(ValueError):
            s.configure({"duration": 1, "loop": False, "base": {}, "tracks": [], "outputs": []})
        with self.assertRaises(ValueError):
            s.configure({"duration": 1, "loop": False, "base": {}, "tracks": [], "outputs": [{"name": "a"}] * 5})


class TestInputsAndDemos(unittest.TestCase):
    def test_recent_inputs_and_demo(self):
        t = [0.0]
        s = Store(clock=lambda: t[0])
        s.input({"source": "audio.bass", "value": 0.8})
        s.input({"source": "osc.fader.1", "value": 0.25})
        self.assertEqual(s.state()["inputs"], {"audio.bass": 0.8, "osc.fader.1": 0.25})
        t[0] = 11.0
        self.assertEqual(s.state()["inputs"], {})
        with self.assertRaises(ValueError):
            s.input({"source": "audio.nope", "value": 0.1})
        self.assertIn("audio_reactivo", s.state()["demos"])
        st = s.demo("audio_reactivo")
        self.assertEqual(st["show"]["bindings"][0]["source"], "audio.bass")
        with self.assertRaises(ValueError):
            s.demo("../model")
        for n in s.state()["demos"]:
            s.demo(n)


class TestSnapshotOutputs(unittest.TestCase):
    def test_snapshot_includes_outputs(self):
        st = Store()
        st.output({"action": "add"})
        snap = st.snapshot()
        self.assertEqual(len(snap["outputs"]), 2)
        snap["outputs"][0]["name"] = "mutado"          # copy: should not be filtered to the document
        self.assertNotEqual(st.state()["show"]["outputs"][0]["name"], "mutado")
