import unittest

from model import validate
from portable_show import _collect_clip_names
from show import Store


def layer(ident, source="neon", params=None, mask=None):
    return {"id": ident, "name": ident, "source": source, "enabled": True,
            "opacity": 1, "blend": "normal", "mask": mask, "params": params or {}}


class LiveCompositionTests(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now)

    def test_morph_interpolates_and_quantizes_latest_move(self):
        s = self.store
        s.morph({"action": "configure", "params": ["hue", "level", "speed"]})
        for i, (hue, level, speed) in enumerate(((.97, .2, -2), (.03, .4, 0),
                                                 (.97, .6, 0), (.03, .8, 2))):
            s.update({"hue": hue, "level": level, "speed": speed})
            s.morph({"action": "capture", "corner": i})
        s.morph({"action": "move", "x": .5, "y": .5})
        values = s.state()["values"]
        self.assertAlmostEqual(values["level"], .5)
        self.assertAlmostEqual(values["speed"], 0)
        self.assertLess(min(values["hue"], 1 - values["hue"]), 1e-7)

        s.tempo({"action": "configure", "tempo": {"enabled": True, "bpm": 120}})
        s.morph({"action": "configure", "quantize": "beat"})
        self.now = .1
        s.morph({"action": "move", "x": 1, "y": 1})
        pending = s.morph({"action": "move", "x": 0, "y": 0})
        self.assertEqual(pending["morph"]["pending"], {"x": 0, "y": 0})
        self.assertAlmostEqual(pending["values"]["level"], .5)
        self.now = .51
        self.assertEqual(s.snapshot()["speed"], -2)
        self.assertIsNone(s.state()["morph"]["pending"])
        self.assertEqual(s.morph({"action": "release"})["values"]["speed"], 2)

        s.project({"action": "save", "name": "Morph"})
        s.configure({})
        loaded = s.project({"action": "load", "name": "Morph"})
        self.assertEqual(loaded["show"]["morph"]["corners"][0]["values"]["speed"], -2)
        self.assertFalse(loaded["morph"]["active"])
        for bad in (True, float("nan"), 2):
            with self.assertRaises(ValueError):
                s.morph({"action": "move", "x": bad, "y": 0})

    def test_scene_stack_isolated_during_preview_and_restored_by_cue(self):
        s = self.store
        program = [layer("Program")]
        incoming = [layer("Clip", "live", {"clip": "Intro"}), layer("Title", "text",
                    {"text": "Welcome"}, {"layer": "Clip", "channel": "luma", "invert": True})]
        s.layers({"action": "apply", "layers": program})
        s.scene({"action": "save", "name": "First"})
        staged = s.layers({"action": "stage", "layers": incoming})
        revision, preview = s.staged_snapshot()
        self.assertEqual(preview["_layers"], incoming)
        self.assertEqual(staged["activeLayers"], program)
        s.scene({"action": "take", "revision": revision})
        self.assertEqual(s.snapshot()["_layers"], incoming)
        self.assertEqual(s.snapshot()["sceneTransition"]["from"]["_layers"], program)

        s.scene({"action": "save", "name": "Second"})
        self.assertEqual(_collect_clip_names(s.state()["show"]), ["Intro"])
        s.scene({"action": "launch", "name": "First"})
        self.assertEqual(s.snapshot()["_layers"], program)
        s.scene({"action": "launch", "name": "Second"})
        self.assertEqual(s.snapshot()["_layers"], incoming)
        s.layers({"action": "apply", "layers": []})
        self.assertEqual(s.snapshot()["_layers"], [])
        s.scene({"action": "launch", "name": "First"})
        self.assertEqual(s.snapshot()["_layers"], program)

    def test_invalid_mask_move_leaves_layers_unchanged(self):
        s = self.store
        valid = [layer("Mask"), layer("Top", mask={"layer": "Mask", "channel": "alpha", "invert": False})]
        s.layers({"action": "apply", "layers": valid})
        with self.assertRaises(ValueError):
            s.layers({"action": "apply", "layers": valid[::-1]})
        self.assertEqual(s.state()["activeLayers"], valid)
        self.assertNotIn("layers", validate({}))
        self.assertNotIn("morph", validate({}))


if __name__ == "__main__":
    unittest.main()
