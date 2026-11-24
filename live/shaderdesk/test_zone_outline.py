import unittest

from projection_zones import validate_zones
from zone_outline import DEFAULT_OUTLINE, NEON_OUTLINE, STYLES, outline_arc, upload_outline, validate_outline
from zone_timeline import active_act, validate_acts

SQUARE = [[.2, .2], [.8, .2], [.8, .8], [.2, .8]]


class ZoneOutlineTest(unittest.TestCase):
    def test_defaults_fill_every_setting(self):
        self.assertEqual(validate_outline({}), DEFAULT_OUTLINE)
        self.assertEqual(validate_outline({"style": "chase", "width": 5})["width"], 5.0)

    def test_every_style_is_accepted(self):
        for style in STYLES:
            self.assertEqual(validate_outline({"style": style})["style"], style)

    def test_hold_is_bounded_and_pen_styles_send_it_as_their_span(self):
        self.assertEqual(validate_outline({"style": "trace", "hold": .5})["hold"], .5)
        for hold in (-.1, .95, "1"):
            with self.subTest(hold=hold), self.assertRaises(ValueError):
                validate_outline({"hold": hold})
        sent = []

        class Gl:
            def glUniform4f(self, location, *values):
                sent.append((location, values))

            def glUniform1i(self, *args):
                pass

        for style, span in (("draw", .3), ("trace", .3), ("chase", .18)):
            sent.clear()
            upload_outline(Gl(), lambda name: name, dict(DEFAULT_OUTLINE, style=style, hold=.3, speed=-1), .25)
            motion = dict(sent)["outlineMotion"]
            self.assertEqual(motion[1], span)
            self.assertEqual(motion[3], -1.0)

    def test_rejects_bad_settings(self):
        for raw in ("chase", {"style": "neon"}, {"width": 0}, {"width": 99}, {"speed": 9}, {"count": 0},
                    {"halo": "3"}, {"halo": True}, {"unknown": 1}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_outline(raw)

    def test_outline_field_belongs_to_outline_zones(self):
        zone, = validate_zones([{"points": SQUARE, "mode": "outline", "outline": {"style": "draw"}}])
        self.assertEqual(zone["outline"]["style"], "draw")
        self.assertEqual(validate_zones([{"points": SQUARE, "mode": "outline"}])[0]["outline"], DEFAULT_OUTLINE)
        self.assertNotIn("outline", validate_zones([{"points": SQUARE, "mode": "color"}])[0])
        with self.assertRaises(ValueError):
            validate_zones([{"points": SQUARE, "mode": "color", "outline": {}}])
        with self.assertRaises(ValueError):
            validate_zones([{"points": SQUARE, "mode": "outline", "outline": {"style": "x"}}])

    def test_arc_covers_the_perimeter_once(self):
        arc = outline_arc(SQUARE, 800, 600)
        starts, fractions = arc[0::2], arc[1::2]
        self.assertEqual(len(arc), 8)
        self.assertAlmostEqual(sum(fractions), 1.0)
        self.assertEqual(starts[0], 0.0)
        for i in range(3):
            self.assertAlmostEqual(starts[i] + fractions[i], starts[i + 1])
        self.assertGreater(fractions[0], fractions[1])  # the top edge is wider than the side

    def test_outline_acts_default_to_chase_and_accept_independent_styles(self):
        acts = validate_acts([
            {"start": 0, "end": 1, "content": "outline"},
            {"start": 2, "end": 3, "content": "outline", "outline": {"style": "dashes", "speed": -.5}},
        ])
        self.assertEqual(acts[0]["outline"], NEON_OUTLINE)
        self.assertEqual(active_act(acts, 2.5)["local"], .5)
        self.assertEqual(acts[1]["outline"]["style"], "dashes")
        self.assertEqual(acts[1]["outline"]["speed"], -.5)


if __name__ == "__main__":
    unittest.main()
