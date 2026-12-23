import unittest

from output_gl import _line_only, fan_centre
from projection_zones import validate_zones
from zone_outline import (DEFAULT_OUTLINE, NEON_OUTLINE, STYLES, outline_arc, outline_band, outline_bands,
                          outline_perimeter, outline_reach, upload_outline, validate_outline)
from zone_timeline import active_act, validate_acts

SQUARE = [[.2, .2], [.8, .2], [.8, .8], [.2, .8]]


class FanTest(unittest.TestCase):
    def test_a_centre_sees_every_corner_or_there_is_none(self):
        star = [(.5, .1), (.6, .4), (.9, .4), (.65, .6), (.75, .9), (.5, .7), (.25, .9), (.35, .6), (.1, .4), (.4, .4)]
        slanted = [(.1, .2), (.8, .1), (.9, .7), (.2, .9)]
        for shape in (star, slanted, star[::-1], slanted[::-1]):
            x, y = fan_centre(shape)
            turns = {(ax - x) * (by - y) - (ay - y) * (bx - x) > 0
                     for (ax, ay), (bx, by) in zip(shape, [*shape[1:], shape[0]])}
            self.assertEqual(len(turns), 1)
        u_shape = [(.1, .1), (.3, .1), (.3, .7), (.7, .7), (.7, .1), (.9, .1), (.9, .9), (.1, .9)]
        self.assertIsNone(fan_centre(u_shape))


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

    def test_echo_rings_reach_inwards_and_other_styles_both_ways(self):
        echo = dict(DEFAULT_OUTLINE, style="echo", width=2, halo=30, count=4)
        self.assertEqual(outline_bands(echo), (2.5, 120.5))
        self.assertEqual(outline_bands(dict(echo, pulse=0)), (outline_reach(echo),) * 2)
        for style in STYLES:
            if style != "echo":
                settings = dict(DEFAULT_OUTLINE, style=style, halo=9)
                self.assertEqual(outline_bands(settings), (outline_reach(settings),) * 2)

    def test_band_covers_less_than_the_box_of_a_large_shape_only(self):
        self.assertAlmostEqual(outline_perimeter(SQUARE, 800, 600), 1680)
        winding, area = outline_band(SQUARE, 800, 600, 10, 10)
        self.assertEqual(winding, 1.0)
        self.assertEqual(outline_band(SQUARE[::-1], 800, 600, 10, 10)[0], -1.0)
        self.assertLess(area, (480 + 20) * (360 + 20) / 4)
        self.assertGreater(outline_band(SQUARE, 800, 600, 3, 400)[1], 800 * 600)

    def test_an_outline_zone_is_a_stroke_only_while_it_shows_nothing_but_lines(self):
        zone = {"mode": "outline", "color": "#ffffff"}
        line = (DEFAULT_OUTLINE, "#ffffff", 7)
        self.assertEqual(_line_only(zone, 7), (line, None, 0.0))
        self.assertIsNone(_line_only({"mode": "color", "color": "#ffffff"}, 7))
        act = {"content": "outline", "outline": NEON_OUTLINE, "color": "#ff0000", "local": 1,
               "envelope": 1.0, "transform": (.5, .5, 1, 0, 1.0)}
        over = (NEON_OUTLINE, "#ff0000", 1)
        self.assertEqual(_line_only({**zone, "_act": act}, 7), (over, None, 0.0))
        self.assertEqual(_line_only({**zone, "_act": dict(act, envelope=.25)}, 7), (line, over, .25))
        self.assertEqual(_line_only({**zone, "_act": dict(act, envelope=0)}, 7), (line, None, 0.0))
        self.assertIsNone(_line_only({**zone, "_act": dict(act, content="solid")}, 7))
        self.assertIsNone(_line_only({**zone, "_act": dict(act, _previous=act)}, 7))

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
