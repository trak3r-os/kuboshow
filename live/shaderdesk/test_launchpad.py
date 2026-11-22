import unittest

import launchpad
from launchpad import PadMap, validate_config

PARAMS = {
    "level": {"type": "number", "min": 0.0, "max": 1.0},
    "speed": {"type": "number", "min": -3.0, "max": 3.0},
    "blackout": {"type": "bool"},
    "model": {"type": "enum", "values": ["cube", "sphere"]},
}


def checked(key, value):
    if key not in PARAMS:
        raise ValueError("unknown parameter: %r" % (key,))
    spec = PARAMS[key]
    if spec["type"] == "number":
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not spec["min"] <= value <= spec["max"]:
            raise ValueError("bad number")
        return float(value)
    if spec["type"] == "bool":
        if not isinstance(value, bool):
            raise ValueError("bad bool")
        return value
    if value not in spec["values"]:
        raise ValueError("bad enum")
    return value


N = "midi.note.1.%d"


def pad(n, **kw):
    return dict({"source": N % n}, **kw)


class Harness:
    def __init__(self, cfg):
        self.actions, self.values, self.scene = [], {"level": 0.5, "speed": 0.0, "blackout": False}, None
        self.map = PadMap(self.actions.append, PARAMS, checked, lambda: self.values, lambda: self.scene)
        self.map.configure(cfg)

    def press(self, n, v=1.0):
        self.map.feed(N % n, v)
        return list(self.actions)


class ValidateTest(unittest.TestCase):
    def cfg(self, *pads, **kw):
        return dict({"model": "mini_mk3", "pads": list(pads), "sliders": []}, **kw)

    def test_defaults_and_empty(self):
        out = validate_config({}, PARAMS, checked)
        self.assertEqual(out, {"model": "mini_mk3", "pads": [], "sliders": []})
        self.assertEqual(launchpad.default_config(), out)

    def test_toggle_defaults_bool_and_number(self):
        out = validate_config(self.cfg(pad(11, mode="toggle", param="blackout"), pad(12, mode="toggle", param="level")), PARAMS, checked)
        a, b = out["pads"]
        self.assertEqual((a["on"], a["off"]), (True, False))
        self.assertEqual((b["on"], b["off"]), (1.0, 0.0))
        self.assertEqual(a["color"], "green")
        self.assertEqual(a["label"], "")

    def test_step_default_delta_and_explicit(self):
        out = validate_config(self.cfg(pad(11, mode="step", param="level"), pad(12, mode="step", param="speed", delta=-0.5)), PARAMS, checked)
        self.assertAlmostEqual(out["pads"][0]["delta"], 0.1)
        self.assertAlmostEqual(out["pads"][1]["delta"], -0.5)

    def test_rejects(self):
        bad = [
            pad(11, mode="nope", param="level"),
            pad(11, mode="toggle", param="ghost"),
            pad(11, mode="step", param="blackout"),
            pad(11, mode="step", param="level", delta=0),
            pad(11, mode="set", param="level"),
            pad(11, mode="set", param="level", value=7),
            pad(11, mode="scene"),
            pad(11, mode="scene", name=""),
            pad(11, mode="toggle", param="model"),
            {"source": "audio.bass", "mode": "toggle", "param": "blackout"},
            {"source": "midi.note.17.11", "mode": "toggle", "param": "blackout"},
            {"source": "midi.note.1.128", "mode": "toggle", "param": "blackout"},
            pad(11, mode="toggle", param="blackout", color="plaid"),
            pad(11, mode="toggle", param="blackout", label="x" * 25),
        ]
        for p in bad:
            with self.assertRaises(ValueError, msg=str(p)):
                validate_config(self.cfg(p), PARAMS, checked)
        with self.assertRaises(ValueError):
            validate_config(self.cfg(pad(11, mode="toggle", param="blackout"), pad(11, mode="scene", name="a")), PARAMS, checked)
        with self.assertRaises(ValueError):
            validate_config(self.cfg(model="launchpad_pro"), PARAMS, checked)
        with self.assertRaises(ValueError):
            validate_config("nope", PARAMS, checked)
        with self.assertRaises(ValueError):
            validate_config(self.cfg(*[pad(i % 100 + 1, mode="scene", name="a") for i in range(81)]), PARAMS, checked)

    def test_enum_set_ok(self):
        out = validate_config(self.cfg(pad(11, mode="set", param="model", value="cube")), PARAMS, checked)
        self.assertEqual(out["pads"][0]["value"], "cube")

    def test_sliders(self):
        ok = {"param": "level", "sources": [N % n for n in (11, 12, 13, 14)]}
        out = validate_config(self.cfg(sliders=[ok]), PARAMS, checked)
        self.assertEqual(out["sliders"][0]["color"], "green")
        for bad in ({"param": "blackout", "sources": [N % 11, N % 12]},
                    {"param": "level", "sources": [N % 11]},
                    {"param": "level", "sources": [N % n for n in range(1, 18)]},
                    {"param": "level", "sources": [N % 11, N % 11]}):
            with self.assertRaises(ValueError):
                validate_config(self.cfg(sliders=[bad]), PARAMS, checked)
        with self.assertRaises(ValueError):  # a source cannot be a pad and a slider cell
            validate_config(self.cfg(pad(11, mode="scene", name="a"), sliders=[ok]), PARAMS, checked)

    def test_idempotent(self):
        once = validate_config(self.cfg(pad(11, mode="toggle", param="blackout"), pad(12, mode="step", param="level")), PARAMS, checked)
        self.assertEqual(validate_config(once, PARAMS, checked), once)


class FeedTest(unittest.TestCase):
    def test_toggle_flips_on_press_ignores_release(self):
        h = Harness({"pads": [pad(11, mode="toggle", param="blackout")]})
        self.assertEqual(h.press(11), [{"type": "set", "param": "blackout", "value": True, "rule": "pad"}])
        h.values["blackout"] = True
        h.actions.clear()
        h.press(11, 0.0)
        self.assertEqual(h.actions, [])
        h.press(11)
        self.assertEqual(h.actions, [{"type": "set", "param": "blackout", "value": False, "rule": "pad"}])

    def test_momentary_press_and_release(self):
        h = Harness({"pads": [pad(11, mode="momentary", param="level", on=1.0, off=0.2)]})
        h.press(11)
        h.press(11, 0.0)
        self.assertEqual([a["value"] for a in h.actions], [1.0, 0.2])

    def test_step_clamps(self):
        h = Harness({"pads": [pad(11, mode="step", param="level", delta=0.3), pad(12, mode="step", param="level", delta=-0.3)]})
        h.values["level"] = 0.9
        h.press(11)
        self.assertAlmostEqual(h.actions[-1]["value"], 1.0)
        h.values["level"] = 0.1
        h.press(12)
        self.assertAlmostEqual(h.actions[-1]["value"], 0.0)
        h.values["level"] = 0.5
        h.press(11)
        self.assertAlmostEqual(h.actions[-1]["value"], 0.8)

    def test_set_and_scene(self):
        h = Harness({"pads": [pad(11, mode="set", param="level", value=0.25), pad(12, mode="scene", name="Drop")]})
        h.press(11)
        h.press(12)
        self.assertEqual(h.actions[0], {"type": "set", "param": "level", "value": 0.25, "rule": "pad"})
        self.assertEqual(h.actions[1], {"type": "scene", "name": "Drop", "rule": "pad"})

    def test_unknown_source_and_zero_value_do_nothing(self):
        h = Harness({"pads": [pad(11, mode="scene", name="Drop")]})
        h.press(99)
        h.press(11, 0.0)
        self.assertEqual(h.actions, [])

    def test_slider_maps_position_to_value(self):
        h = Harness({"sliders": [{"param": "level", "sources": [N % n for n in (11, 12, 13, 14, 15)]}]})
        h.press(11)
        h.press(13)
        h.press(15)
        self.assertEqual([round(a["value"], 3) for a in h.actions], [0.0, 0.5, 1.0])
        h2 = Harness({"sliders": [{"param": "speed", "sources": [N % 11, N % 12, N % 13]}]})
        h2.press(11)
        h2.press(13)
        self.assertEqual([a["value"] for a in h2.actions], [-3.0, 3.0])

    def test_feed_survives_bad_input(self):
        h = Harness({"pads": [pad(11, mode="step", param="level")]})
        h.map.feed("midi.note.1.11", "x")
        h.map.feed(None, 1.0)
        h.values.pop("level")
        h.press(11)
        self.assertEqual(h.actions[-1]["param"], "level")  # missing current value falls back to the schema default span


class LedTest(unittest.TestCase):
    def test_toggle_lit_idle_colours_mk3(self):
        h = Harness({"model": "mini_mk3", "pads": [pad(11, mode="toggle", param="blackout", color="red")]})
        self.assertEqual(h.map.leds(), {N % 11: 6})
        h.values["blackout"] = True
        self.assertEqual(h.map.leds(), {N % 11: 5})
        self.assertEqual(h.map.lit()[N % 11], {"on": True, "color": "red"})

    def test_scene_pad_lit_when_current(self):
        h = Harness({"pads": [pad(11, mode="scene", name="Drop", color="blue")]})
        self.assertEqual(h.map.leds()[N % 11], 46)
        h.scene = "Drop"
        self.assertEqual(h.map.leds()[N % 11], 45)

    def test_set_pad_lit_when_equal(self):
        h = Harness({"pads": [pad(11, mode="set", param="level", value=0.25)]})
        h.values["level"] = 0.25
        self.assertTrue(h.map.lit()[N % 11]["on"])
        h.values["level"] = 0.5
        self.assertFalse(h.map.lit()[N % 11]["on"])

    def test_slider_bar(self):
        sources = [N % n for n in (11, 12, 13, 14, 15)]
        h = Harness({"sliders": [{"param": "level", "sources": sources, "color": "cyan"}]})
        h.values["level"] = 0.5
        on = [h.map.lit()[s]["on"] for s in sources]
        self.assertEqual(on, [True, True, True, False, False])
        self.assertEqual(h.map.leds()[sources[0]], 37)
        self.assertEqual(h.map.leds()[sources[4]], 38)

    def test_cc_source_uses_same_palette(self):
        h = Harness({"pads": [{"source": "midi.cc.1.91", "mode": "scene", "name": "A", "color": "green"}]})
        self.assertEqual(h.map.leds(), {"midi.cc.1.91": 22})

    def test_legacy_model_palette_and_init(self):
        h = Harness({"model": "mini_legacy", "pads": [pad(16, mode="toggle", param="blackout", color="green")]})
        h.values["blackout"] = True
        self.assertEqual(h.map.leds(), {N % 16: 60})
        self.assertEqual(h.map.init_hex(), "")

    def test_mk3_init_is_programmer_mode_sysex(self):
        h = Harness({"model": "mini_mk3"})
        self.assertEqual(h.map.init_hex(), "F0 00 20 29 02 0D 0E 01 F7")
        self.assertEqual(h.map.leds(), {})

    def test_no_pads_no_leds_and_bad_values_dont_crash(self):
        h = Harness({"pads": [pad(11, mode="toggle", param="level")]})
        h.values["level"] = "garbage"
        self.assertEqual(h.map.leds()[N % 11], 22)


if __name__ == "__main__":
    unittest.main()
