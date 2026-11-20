import json
import unittest

from model import validate
from show import Store


GAMMA = {"r": 2.0, "g": 1.0, "b": .5}
BLACK = {"r": .1, "g": .05, "b": .15}


class OutputCalibrationTest(unittest.TestCase):
    def setUp(self):
        self.store = Store()

    def test_legacy_projects_have_neutral_calibration(self):
        output = validate({"outputs": [{"gamma": 1.3}]})["outputs"][0]
        self.assertEqual(output["gammaRGB"], dict.fromkeys("rgb", 1))
        self.assertEqual(output["blackLevel"], dict.fromkeys("rgb", 0))
        self.assertEqual(output["calibrationPattern"], "off")
        self.assertEqual(output["gamma"], 1.3)
        self.assertEqual(self.store.snapshot()["outputs"][0]["gammaRGB"], output["gammaRGB"])

    def test_calibration_is_per_output_and_round_trips(self):
        self.store.output({"action": "add", "output": {"name": "calibrado"}})
        self.store.output({"action": "set", "index": 1, "patch": {
            "gammaRGB": GAMMA.copy(), "blackLevel": BLACK.copy(), "calibrationPattern": "gray",
        }})
        state = self.store.state()
        doc = json.loads(json.dumps(state["show"]))
        self.store.output({"action": "reset"})
        result = self.store.configure(doc)["show"]["outputs"]
        self.assertEqual(result[0]["gammaRGB"], dict.fromkeys("rgb", 1))
        self.assertEqual(result[1]["gammaRGB"], GAMMA)
        self.assertEqual(result[1]["blackLevel"], BLACK)
        self.assertEqual(result[1]["calibrationPattern"], "gray")
        self.assertEqual(self.store.snapshot()["outputs"], result)

    def test_calibration_validates_rgb_and_pattern_atomically(self):
        before = self.store.state()["show"]
        for key, bad in (
            ("gammaRGB", {"r": 1, "g": 1}), ("gammaRGB", {"r": 3, "g": 1, "b": 1}),
            ("gammaRGB", {"r": True, "g": 1, "b": 1}),
            ("blackLevel", {"r": 0, "g": 0, "b": float("nan")}),
            ("blackLevel", {"r": .26, "g": 0, "b": 0}),
            ("blackLevel", {"r": -.01, "g": 0, "b": 0}),
            ("calibrationPattern", True), ("calibrationPattern", "otro"),
            ("calibrationPattern", []),
        ):
            with self.subTest(key=key, bad=bad), self.assertRaises(ValueError):
                self.store.output({"action": "set", "index": 0, "patch": {key: bad}})
        self.assertEqual(self.store.state()["show"], before)
