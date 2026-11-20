import unittest

from model import validate
from show import Store


MIDI = "midi.cc.1.12"
OSC = "osc.projector.gamma"


def binding(param, low, high, source=MIDI):
    return {"param": param, "low": low, "high": high, "source": source}


class OutputBindingTest(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.store = Store(clock=lambda: self.now)

    def configure(self, *bindings):
        return self.store.configure({"outputs": [{}, {"name": "fondo", "brightness": .8}],
                                     "bindings": list(bindings)})

    def feed(self, value, source=MIDI):
        self.store.input({"source": source, "value": value})

    def test_midi_and_osc_override_only_the_selected_output(self):
        self.configure(binding("outputs.1.brightness", 1.5, .5),
                       binding("outputs.0.gamma", .5, 2.5, OSC), binding("hue", 0, 1))
        self.feed(.25)
        self.feed(.5, OSC)
        state = self.store.state()
        snap = self.store.snapshot()
        self.assertEqual(snap["outputs"][0]["brightness"], 1)
        self.assertEqual(snap["outputs"][1]["brightness"], 1.25)
        self.assertEqual(snap["outputs"][0]["gamma"], 1.5)
        self.assertEqual(snap["outputs"][1]["gamma"], 1)
        self.assertEqual(snap["hue"], .25)
        self.assertEqual(state["outputValues"]["outputs.1.brightness"], 1.25)
        self.assertEqual(state["show"]["outputs"][1]["brightness"], .8)
        self.assertNotIn("outputs.1.brightness", state["values"])
        self.assertNotIn("outputs.1.brightness", snap)

    def test_output_schema_is_separate_and_tracks_current_names_and_count(self):
        state = self.configure()
        spec = state["outputSchema"]["outputs.1.brightness"]
        self.assertEqual((spec["type"], spec["min"], spec["max"]), ("number", 0, 1.5))
        self.assertIn("fondo", spec["label"])
        self.assertNotIn("outputs.1.brightness", state["schema"])
        self.assertNotIn("outputs.2.brightness", state["outputSchema"])
        state = self.store.output({"action": "set", "index": 1, "patch": {"name": "frente"}})
        self.assertIn("frente", state["outputSchema"]["outputs.1.brightness"]["label"])

    def test_nested_parameters_and_compound_geometry(self):
        self.configure(binding("outputs.0.region.x", 0, .2),
                       binding("outputs.0.region.w", 1, .7),
                       binding("outputs.0.crop.t", 0, .4),
                       binding("outputs.0.blend.l", 0, .5),
                       binding("outputs.0.blendGamma", 1, 3),
                       binding("outputs.0.blendPower", .5, 4),
                       binding("outputs.0.corners.3.1", -.2, .2))
        self.feed(.75)
        out = self.store.snapshot()["outputs"][0]
        self.assertAlmostEqual(out["region"]["x"], .15)
        self.assertAlmostEqual(out["region"]["w"], .775)
        self.assertAlmostEqual(out["crop"]["t"], .3)
        self.assertEqual(out["blend"]["l"], .375)
        self.assertEqual(out["blendGamma"], 2.5)
        self.assertEqual(out["blendPower"], 3.125)
        self.assertAlmostEqual(out["corners"][3][1], .1)

    def test_invalid_compound_span_keeps_saved_axis(self):
        self.configure(binding("outputs.0.region.x", 0, .25),
                       binding("outputs.0.region.h", .5, 1),
                       binding("outputs.0.crop.l", 0, .5),
                       binding("outputs.0.crop.r", 0, .5),
                       binding("outputs.0.crop.b", 0, .3),
                       binding("outputs.0.brightness", 0, .8))
        self.feed(1)
        out = self.store.snapshot()["outputs"][0]
        self.assertEqual(out["region"]["x"], 0)
        self.assertEqual(out["crop"], {"l": 0, "r": 0, "t": 0, "b": .3})
        self.assertEqual(out["brightness"], .8)
        self.store.output({"action": "set", "index": 0, "patch": {
            "region": {"x": 0, "y": 0, "w": .5, "h": 1},
        }})
        self.assertEqual(self.store.snapshot()["outputs"][0]["region"]["x"], .25)
        self.feed(.5)
        self.assertEqual(self.store.snapshot()["outputs"][0]["region"]["h"], .75)

    def test_lfo_modulates_and_reverts_when_disabled(self):
        self.configure(binding("outputs.1.brightness", 0, 1.5, "lfo.1"))
        self.store.tempo({"action": "configure", "tempo": {"enabled": True, "lfos": [
            {"id": 1, "wave": "ramp", "beats": 1},
        ]}})
        self.now = .125
        self.assertAlmostEqual(self.store.snapshot()["outputs"][1]["brightness"], .375)
        self.store.tempo({"action": "configure", "tempo": {"enabled": False}})
        self.assertEqual(self.store.snapshot()["outputs"][1]["brightness"], .8)

    def test_bindings_persist_but_live_values_do_not(self):
        self.configure(binding("outputs.1.brightness", 0, 1.5))
        self.feed(1)
        self.store.project({"action": "save", "name": "Proyectores"})
        self.store.output({"action": "reset"})
        state = self.store.project({"action": "load", "name": "Proyectores"})
        self.assertEqual(state["show"]["bindings"], [binding("outputs.1.brightness", 0, 1.5)])
        self.assertEqual(self.store.snapshot()["outputs"][1]["brightness"], .8)
        self.feed(1)
        self.assertEqual(self.store.snapshot()["outputs"][1]["brightness"], 1.5)

    def test_remove_reindexes_survivors_and_discards_deleted_binding(self):
        self.configure(binding("outputs.0.brightness", .2, .3),
                       binding("outputs.1.brightness", .4, .5), binding("hue", 0, 1))
        self.feed(1)
        state = self.store.output({"action": "remove", "index": 0})
        self.assertEqual(state["show"]["bindings"], [
            binding("outputs.0.brightness", .4, .5), binding("hue", 0, 1),
        ])
        self.assertEqual(self.store.snapshot()["outputs"][0]["brightness"], .5)
        self.assertEqual(self.store.snapshot()["hue"], 1)
        state = self.store.output({"action": "reset"})
        self.assertEqual(state["show"]["bindings"], [binding("hue", 0, 1)])
        self.assertEqual(self.store.snapshot()["outputs"][0]["brightness"], 1)

    def test_bad_target_or_endpoint_rejects_configuration(self):
        cases = [
            ("outputs.2.brightness", 0, 1), ("outputs.01.brightness", 0, 1),
            ("outputs.١.brightness", 0, 1), ("outputs.1.corners.4.0", 0, .1),
            ("outputs.1.corners.0.2", 0, .1), ("outputs.1.region", 0, 1),
            ("outputs.1.name", 0, 1), ("outputs.1.blend.l", 0, .51),
            ("outputs.0.brightness", False, 1), ("outputs.0.gamma", 1, float("nan")),
        ]
        for param, lo, hi in cases:
            with self.subTest(param=param, low=lo), self.assertRaises(ValueError):
                self.configure(binding(param, lo, hi))
        self.assertEqual(self.store.state()["show"]["bindings"], [])
        self.assertEqual(validate({"bindings": [binding("outputs.0.brightness", 0, 1)]})
                         ["bindings"][0]["param"], "outputs.0.brightness")
