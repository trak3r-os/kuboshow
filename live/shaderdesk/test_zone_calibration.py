import unittest

from show import Store
from zone_calibration_gl import MARKERS, MARKER_SIZE, chart_pixels, marker_pixels

FIRST = [[.1, .2], [.4, .2], [.4, .5], [.1, .5]]
SECOND = [[.6, .2], [.9, .2], [.9, .5], [.6, .5]]


def configure_store():
    store = Store()
    store.configure({"duration": 4, "outputs": [
        {"name": "Left output", "zones": [{"name": "Wall", "points": FIRST}, {"name": "Door", "points": SECOND}]},
        {"name": "Right output", "zones": [{"name": "Roof", "points": FIRST}]},
    ]})
    return store


class ZoneCalibrationTest(unittest.TestCase):
    def test_photo_frame_before_first_zone(self):
        store = Store()
        before = store.state()
        store.output({"action": "calibrate", "index": 0, "zone": "frame"})
        self.assertEqual(store.state()["show"], before["show"])
        self.assertEqual(store.state()["history"], before["history"])
        self.assertEqual(store.snapshot()["_zone_calibration"]["points"], [[0, 0], [1, 0], [1, 1], [0, 1]])
        store.output({"action": "calibrate", "zone": None})
        self.assertNotIn("_zone_calibration", store.snapshot())
        store.output({"action": "set", "index": 0, "patch": {"enabled": False}})
        with self.assertRaises(ValueError):
            store.output({"action": "calibrate", "index": 0, "zone": "frame"})

    def test_marker_chart_is_shown_and_cleared_like_the_frame(self):
        store = Store()
        before = store.state()
        store.output({"action": "calibrate", "index": 0, "zone": "markers"})
        state = store.state()
        self.assertEqual(state["zoneCalibration"], {"output": 0, "zone": "markers", "name": "Marker chart"})
        self.assertEqual(state["show"], before["show"])
        self.assertEqual(state["history"], before["history"])
        self.assertEqual(store.snapshot()["_zone_calibration"]["zone"], "markers")
        store.output({"action": "calibrate", "zone": None})
        self.assertNotIn("_zone_calibration", store.snapshot())
        store.output({"action": "set", "index": 0, "patch": {"enabled": False}})
        with self.assertRaises(ValueError):
            store.output({"action": "calibrate", "index": 0, "zone": "markers"})

    def test_marker_pixels_are_finder_patterns_on_white(self):
        for width, height in ((800, 600), (1280, 720)):
            data = marker_pixels(width, height)
            self.assertEqual(len(data), width * height * 4)
            module = MARKER_SIZE * height / 7

            def grey(x, y):
                return data[(int(y) * width + int(x)) * 4]

            self.assertEqual((grey(0, 0), grey(width / 2, height / 2)), (255, 255))
            for u, v in MARKERS:
                x, y = u * width, v * height
                # Outwards from the centre: black 3x3, white ring, black ring, quiet zone.
                for step, value in ((0, 0), (1, 0), (2, 255), (3, 0), (4, 255)):
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1)):
                        self.assertEqual(grey(x + dx * step * module, y + dy * step * module), value,
                                         (width, u, v, step, dx, dy))
        # The numbered chart is as before: black background.
        self.assertEqual(chart_pixels(FIRST, 320, 180)[:4], bytes((0, 0, 0, 255)))

    def test_chart_is_transient_and_tracks_vertex_edits(self):
        store = configure_store()
        before = store.state()
        store.output({"action": "calibrate", "index": 0, "zone": 1})
        state = store.state()
        self.assertEqual(state["zoneCalibration"], {"output": 0, "zone": 1, "name": "Door"})
        self.assertEqual(state["show"], before["show"])
        self.assertEqual(state["history"], before["history"])
        self.assertEqual(store.snapshot()["_zone_calibration"]["points"], SECOND)

        zones = state["show"]["outputs"][0]["zones"]
        zones[1]["points"][0][0] = .58
        store.output({"action": "set", "index": 0, "patch": {"zones": zones}})
        self.assertEqual(store.snapshot()["_zone_calibration"]["points"][0][0], .58)

    def test_chart_rejects_invalid_targets_and_exits_on_play_or_removed_output(self):
        store = configure_store()
        for selection in ({"index": True, "zone": 0}, {"index": 0, "zone": False},
                          {"index": 4, "zone": 0}, {"index": 0, "zone": 4}, {"index": 0}):
            with self.subTest(selection=selection), self.assertRaises(ValueError):
                store.output({"action": "calibrate", **selection})
        store.output({"action": "calibrate", "index": 1, "zone": 0})
        store.transport({"action": "play"})
        self.assertIsNone(store.state()["zoneCalibration"])
        store.output({"action": "calibrate", "index": 1, "zone": 0})
        store.output({"action": "remove", "index": 0})
        self.assertIsNone(store.state()["zoneCalibration"])
        store.output({"action": "set", "index": 0, "patch": {"enabled": False}})
        with self.assertRaises(ValueError):
            store.output({"action": "calibrate", "index": 0, "zone": 0})

    def test_loading_a_show_clears_the_chart_even_when_names_match(self):
        store = configure_store()
        store.project({"action": "save", "name": "rehearsal"})
        store.output({"action": "calibrate", "index": 0, "zone": 0})
        store.project({"action": "load", "name": "rehearsal"})
        self.assertIsNone(store.state()["zoneCalibration"])

    def test_neon_stage_combines_go_hold_calibration_and_direct_crossfade(self):
        now = [100.0]
        store = Store(clock=lambda: now[0])
        store.demo("neon_stage")
        store.output({"action": "calibrate", "index": 0, "zone": 0})
        store.zone_cue({"action": "go", "id": "trace"})
        self.assertIsNone(store.state()["zoneCalibration"])
        now[0] += 8
        state = store.state()
        self.assertTrue(state["zoneCues"]["holding"])
        self.assertGreater(state["position"], 5.99)
        self.assertLess(state["position"], 6)
        store.zone_cue({"action": "go", "id": "current"})
        now[0] += .3
        acts = [zone["_act"] for zone in store.snapshot()["outputs"][0]["zones"][:3]]
        for act in acts:
            self.assertIn("_previous", act)
            self.assertAlmostEqual(act["_crossfade_mix"], .5)


if __name__ == "__main__":
    unittest.main()
