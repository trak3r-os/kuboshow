import copy
import json
import tempfile
import unittest
from pathlib import Path

from show import Store


UNIT = [[.1, .1], [.4, .1], [.4, .4], [.1, .4]]
SHIFTED = [[.3, .3], [.7, .3], [.7, .7], [.3, .7]]
ACT = {"name": "Light up", "start": 1, "end": 3, "content": "solid", "color": "#ff0000"}


def surface(name, points=UNIT, **fields):
    return {"name": name, "points": points, **fields}


class MappingTemplatesTest(unittest.TestCase):
    def test_persisted_template_preserves_creative_fields_and_is_undoable(self):
        with tempfile.TemporaryDirectory() as temp:
            store = Store(data=temp)
            store.configure({"duration": 5, "outputs": [
                {"name": "Rig", "brightness": .75, "testPattern": True, "zones": [
                    surface("Front", SHIFTED, mode="color", color="#0054ff", acts=[ACT]),
                    surface("Side", SHIFTED),
                    surface("Door", mode="mask", enabled=False),
                ]},
            ]})
            saved = store.venue({"action": "save-mapping", "name": "Main stage"})
            self.assertEqual(saved["mappingTemplates"], ["Main stage"])
            snapshot = json.loads((Path(temp) / "mappings" / "Main stage.json").read_text(encoding="utf-8"))
            calibrated, = snapshot["outputs"]
            self.assertNotIn("testPattern", calibrated)
            self.assertEqual(calibrated["zones"][0], {"name": "Front", "mode": "scene", "points": SHIFTED})

            store = Store(data=temp)
            store.configure({"duration": 12, "outputs": [
                {"name": "My show", "brightness": .3, "zones": [
                    surface("Extra corner"),
                    surface("front", mode="outline", color="#0099ff", outline={"style": "chase"},
                            keys=[{"t": 0, "value": .5}], acts=[ACT]),
                ]},
            ]})
            before = store.state()["show"]
            applied = store.venue({"action": "apply-mapping", "name": "Main stage"})
            updated, = applied["show"]["outputs"]
            self.assertEqual(applied["mappingResult"], {"outputs": 1, "matched": 1, "added": 2, "kept": 1})
            self.assertEqual(updated["name"], "My show")
            self.assertEqual(updated["brightness"], .75)
            self.assertFalse(updated["testPattern"])
            original_zones = before["outputs"][0]["zones"]
            self.assertEqual(updated["zones"][0], original_zones[0])
            self.assertEqual(updated["zones"][1], dict(original_zones[1], points=SHIFTED))
            self.assertFalse(updated["zones"][2]["enabled"])
            self.assertEqual(updated["zones"][3]["mode"], "mask")
            self.assertFalse(updated["zones"][3]["enabled"])
            self.assertEqual(applied["show"]["duration"], 12)
            self.assertEqual(store.history({"action": "undo"})["show"], before)

    def test_enable_switches_the_shapes_of_a_saved_facade_on(self):
        store = Store()
        full = [[0, 0], [1, 0], [1, 1], [0, 1]]
        store.configure({"outputs": [{"zones": [surface("Wall", full), surface("Window 1"),
                                                surface("Door", SHIFTED, mode="mask", enabled=False)]}]})
        store.venue({"action": "save-mapping", "name": "Facade"})
        store.configure({"outputs": [{"zones": []}]})
        plain = store.venue({"action": "apply-mapping", "name": "Facade"})["show"]["outputs"][0]["zones"]
        self.assertEqual([zone["enabled"] for zone in plain], [False, False, False])     # the panel leaves them off
        # Again from Create event: nothing was lit, so the matched shapes come on too; the mask stays as saved.
        lit = store.venue({"action": "apply-mapping", "name": "Facade", "enable": True})["show"]["outputs"][0]["zones"]
        self.assertEqual([zone["enabled"] for zone in lit], [True, True, False])
        # Over a show that is ready, the background goes underneath and a zone hidden on purpose stays hidden.
        store.configure({"outputs": [{"zones": [surface("Mine", SHIFTED), surface("Window 1", enabled=False)]}]})
        zones = store.venue({"action": "apply-mapping", "name": "Facade", "enable": True})["show"]["outputs"][0]["zones"]
        self.assertEqual([zone["name"] for zone in zones], ["Wall", "Mine", "Window 1", "Door"])
        self.assertEqual([zone["enabled"] for zone in zones], [True, True, False, False])

    def test_mapping_keeps_legacy_profiles_and_output_bindings(self):
        store = Store()
        store.configure({"duration": 5, "outputs": [{"zones": [surface("Wall", SHIFTED, acts=[ACT])]},
                                                     {"zones": [surface("Window", mode="mask")]}]})
        store.venue({"action": "save", "name": "Rig"})
        store.venue({"action": "save-mapping", "name": "Rig"})
        self.assertEqual(store.state()["venues"], ["Rig"])
        self.assertEqual(store.state()["mappingTemplates"], ["Rig"])
        store.configure({"bindings": [{"source": "audio.beat", "param": "outputs.0.brightness",
                                       "low": .1, "high": 1}]})
        original_bindings = store.state()["show"]["bindings"]
        outputs = store.venue({"action": "apply-mapping", "name": "Rig"})["show"]["outputs"]
        self.assertEqual(len(outputs), 2)
        self.assertNotIn("acts", outputs[0]["zones"][0])
        self.assertTrue(outputs[1]["zones"][0]["enabled"])
        self.assertEqual(store.state()["show"]["bindings"], original_bindings)
        self.assertEqual(store.venue({"action": "load", "name": "Rig"})["show"]["outputs"][0]["zones"][0]["acts"][0]["name"],
                         ACT["name"])

    def test_ambiguous_or_overflowing_merges_leave_show_unchanged(self):
        store = Store()
        store.configure({"outputs": [{"zones": [surface("Front", SHIFTED)]}]})
        store.venue({"action": "save-mapping", "name": "Rig"})
        for zones, error in (([surface("Front"), surface("front")], "multiple zones"),
                             ([surface(f"Zone {index}") for index in range(16)], "up to 16")):
            before = copy.deepcopy(store.configure({"outputs": [{"zones": zones}]})["show"])
            with self.subTest(error=error), self.assertRaisesRegex(ValueError, error):
                store.venue({"action": "apply-mapping", "name": "Rig"})
            self.assertEqual(store.state()["show"], before)

    def test_mapping_updates_active_chart_and_keeps_cues_and_live_binding_values(self):
        store = Store()
        store.configure({"outputs": [
            {"brightness": .75, "zones": [surface("Front", SHIFTED), surface("Rear")]},
        ]})
        store.venue({"action": "save-mapping", "name": "Rig"})
        store.configure({
            "duration": 5,
            "outputs": [{"name": "Show", "brightness": .3, "testPattern": True,
                         "warp": {"cols": 3, "rows": 3, "points": [[.1, .1]] * 9},
                         "zones": [surface("Extra"), surface("front", acts=[ACT])]}],
            "bindings": [{"source": "audio.rms", "param": "outputs.0.brightness", "low": 0, "high": 1}],
        })
        store.venue({"action": "save", "name": "Same names"})
        store.zone_cue({"action": "add", "name": "Start", "time": 1})
        store.output({"action": "calibrate", "index": 0, "zone": 1})
        store.input({"source": "audio.rms", "value": .42})
        before = store.state()
        self.assertEqual(store.snapshot()["_zone_calibration"]["points"], UNIT)

        state = store.venue({"action": "apply-mapping", "name": "Rig"})
        self.assertEqual(state["zoneCalibration"], before["zoneCalibration"])
        self.assertEqual(state["zoneCues"], before["zoneCues"])
        self.assertEqual(state["show"]["projectionCues"], before["show"]["projectionCues"])
        self.assertEqual(state["show"]["bindings"], before["show"]["bindings"])
        self.assertEqual(store.snapshot()["_zone_calibration"]["points"], SHIFTED)
        output = state["show"]["outputs"][0]
        self.assertTrue(output["testPattern"])
        self.assertNotIn("warp", output)
        self.assertEqual(output["brightness"], .75)
        self.assertAlmostEqual(state["outputValues"]["outputs.0.brightness"], .42)
        self.assertEqual(output["zones"][1]["acts"], before["show"]["outputs"][0]["zones"][1]["acts"])

        # A full venue load replaces the zone list and ends its transient chart.
        self.assertIsNone(store.venue({"action": "load", "name": "Same names"})["zoneCalibration"])


if __name__ == "__main__":
    unittest.main()
