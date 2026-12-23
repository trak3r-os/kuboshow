import unittest

from projection_zones import validate_zones
from zone_frame import MAX_TIMES, frame_state, validate_frame
from zone_outline import NEON_OUTLINE

SQUARE = [[.2, .2], [.8, .2], [.8, .8], [.2, .8]]


class ZoneFrameTest(unittest.TestCase):
    def test_defaults_are_a_neon_frame_that_is_always_lit(self):
        self.assertEqual(validate_frame({}), {"color": "#ffffff", "level": 1.0, "offset": 0.0,
                                              "outline": NEON_OUTLINE, "times": []})
        self.assertEqual(frame_state(validate_frame({}), 12.5), (12.5, 0.0, 1.0))

    def test_any_zone_takes_a_frame_and_keeps_it_through_validation(self):
        for mode in ("scene", "color", "mask", "outline"):
            zone, = validate_zones([{"points": SQUARE, "mode": mode, "frame": {"color": "#FF0000", "offset": -8}}])
            self.assertEqual((zone["frame"]["color"], zone["frame"]["offset"]), ("#ff0000", -8.0))
            self.assertEqual(validate_zones([zone]), [zone])
        self.assertNotIn("frame", validate_zones([{"points": SQUARE}])[0])

    def test_rejects_bad_settings(self):
        time = {"start": 1, "end": 3}
        for raw in ("neon", {"width": 3}, {"color": "red"}, {"level": 2}, {"offset": 65}, {"offset": True},
                    {"outline": {"style": "x"}}, {"times": {}}, {"times": [{"start": 1}]},
                    {"times": [{"start": 1, "end": 1.05}]}, {"times": [{**time, "fade": 1}]},
                    {"times": [{**time, "drawIn": 1.5, "drawOut": 1}]},
                    {"times": [time, {"start": 2, "end": 4}]},
                    {"times": [{"start": n, "end": n + 1} for n in range(MAX_TIMES + 1)]}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_frame(raw)
        with self.assertRaisesRegex(ValueError, "Projection zone 1: Frame distance"):
            validate_zones([{"points": SQUARE, "frame": {"offset": 99}}])

    def test_times_draw_hold_and_erase(self):
        frame = validate_frame({"times": [{"start": 20, "end": 21},
                                          {"start": 10, "end": 18, "drawIn": 2, "drawOut": 4}]})
        self.assertEqual([item["start"] for item in frame["times"]], [10, 20])
        for position, state in ((9.9, None), (10, (0, 0, 0)), (11, (1, 0, .5)), (13, (3, 0, 1)),
                                (16, (6, .5, 1)), (18, None), (20, (0, 0, 1)), (21, None)):
            with self.subTest(position=position):
                self.assertEqual(frame_state(frame, position), state)

    def test_dark_frame_is_not_drawn(self):
        self.assertIsNone(frame_state(validate_frame({"level": 0}), 0))


if __name__ == "__main__":
    unittest.main()
