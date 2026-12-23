import math
import unittest
from pathlib import Path
from unittest.mock import patch

import catalog
import contour_field
from contour_field import lighter, moving_height, MAX_SEGMENTS, SAMPLE_FACADE, prepare, segments, uses_contours
from projection_zones import validate_zones
from zone_shaders import shader_names, zone_shader_key

FULL = [[0, 0], [1, 0], [1, 1], [0, 1]]
WINDOW = [[.2, .2], [.4, .2], [.4, .6], [.2, .6]]
WALL = {"mode": "shader", "shader": "facade_relief", "points": FULL}


def output(*zones, **settings):
    return {"enabled": True, "zones": validate_zones(list(zones)), "region": {"x": 0, "y": 0, "w": 1, "h": 1}, **settings}


class ContourFieldTest(unittest.TestCase):
    def test_only_shaders_that_declare_the_channel_follow_contours(self):
        self.assertTrue(uses_contours("facade_relief"))
        for ident in ("neon", "metaballs_2d", "missing_shader", None):
            self.assertFalse(uses_contours(ident), ident)

    def test_a_wall_sees_the_zones_on_it(self):
        out = output(WALL, {"points": WINDOW, "mode": "mask"}, {"points": WINDOW, "enabled": False})
        canvas, slots = prepare([out], 0, 1.5)
        window = tuple(map(tuple, WINDOW))
        self.assertEqual(slots, {(0, 0): ((window,), False)})
        self.assertEqual(canvas, ((window,), False))                # the wall itself is no contour

    def test_a_zone_on_its_own_sees_its_outline_from_inside(self):
        out = output({**WALL, "points": WINDOW}, {"points": [[.7, .1], [.9, .1], [.9, .3]]})
        (contours, inverted), = prepare([out], 0, 1.5)[1].values()
        self.assertTrue(inverted)
        self.assertEqual([[round(v, 6) for v in point] for point in contours[0]], FULL)

    def test_no_zones_means_the_sample_facade_and_regions_shift_the_canvas(self):
        self.assertEqual(prepare([{"zones": []}], 0, 1.5), (None, {}))
        self.assertGreater(len(SAMPLE_FACADE), 3)
        half = output({"points": WINDOW}, region={"x": .5, "y": 0, "w": .5, "h": 1})
        (contour,), _ = prepare([half], 0, 1.5)[0]
        self.assertAlmostEqual(contour[0][0], .6)

    def test_morphing_zones_are_followed(self):
        window = {"points": WINDOW, "morph": {"motion": "breathe", "amount": 1, "speed": .5}}
        out = output(WALL, window)
        still = prepare([out], 0, 1.5)[1][0, 0]
        moved = prepare([out], 1, 1.5)[1][0, 0]
        self.assertNotEqual(still, moved)
        self.assertIn("_shape", out["zones"][1])
        out["zones"][1]["morph"]["motion"] = "none"
        prepare([out], 1, 1.5)
        self.assertNotIn("_shape", out["zones"][1])

    def test_each_wall_has_its_own_picture_and_others_share(self):
        left = {**WALL, "points": [[0, 0], [.5, 0], [.5, 1], [0, 1]]}
        right = {**WALL, "points": [[.5, 0], [1, 0], [1, 1], [.5, 1]]}
        out = output(left, right)
        self.assertEqual(len(shader_names([out], 800, 600)), 1)
        prepare([out], 0, 1.5)
        self.assertEqual(shader_names([out], 800, 600),
                         [("facade_relief", 400, 600, (0, 0)), ("facade_relief", 400, 600, (0, 1))])
        plain = output({**WALL, "shader": "metaballs_2d"})
        prepare([plain], 0, 1.5)
        self.assertEqual(zone_shader_key(plain["zones"][0], 800, 600), ("metaballs_2d", 800, 600))

    def test_moving_contours_get_a_lighter_field(self):
        circle = tuple((.5 + .2 * math.cos(i * math.tau / 48), .5 + .2 * math.sin(i * math.tau / 48)) for i in range(48))
        light = lighter(circle)
        self.assertEqual(len(light), 24)
        for x, y in circle:                                    # what is left still follows the circle
            near = min(abs((x - ax) * (by - ay) - (y - ay) * (bx - ax)) / math.hypot(bx - ax, by - ay)
                       for (ax, ay), (bx, by) in zip(light, [*light[1:], light[0]])
                       if math.hypot(x - ax, y - ay) < .06)
            self.assertLess(near, .002)
        corners = tuple((x, y) for x, y in WINDOW)
        self.assertEqual(tuple(lighter(corners)), corners)
        heights = [moving_height([circle] * n) for n in (1, 2, 4, 8)]
        self.assertEqual(heights, [120, 96, 80, 64])

    def test_segments_carry_place_and_length(self):
        ends, places, bounds, ranges = segments(((tuple(map(tuple, WINDOW))),), 2)
        self.assertEqual(len(ends), 16)
        for actual, expected in zip(ends[:4], (.4, .2, .8, .2)):
            self.assertAlmostEqual(actual, expected, places=6)
        starts, lengths = places[0::4], places[1::4]
        self.assertAlmostEqual(sum(lengths), 1, places=6)
        self.assertEqual(list(starts), sorted(starts))
        self.assertAlmostEqual(places[3], 1.6, places=6)
        many = tuple(tuple((i * .01 + x * .001, y * .001 + j * .001) for j, (x, y) in enumerate(FULL)) for i in range(200))
        self.assertLessEqual(len(segments(many, 1)[0]) // 4, MAX_SEGMENTS)

    def test_declaration(self):
        source = "//! iChannel0 = contours\n//! iChannel1 = contornos\nvoid mainImage(out vec4 c, in vec2 p) {}"
        decl = catalog.analizar_fuente(source)
        self.assertEqual(decl["pasadas"]["imagen"]["canales"][0]["tipo"], "contornos")
        self.assertIn("twice", " ".join(catalog.validar(decl)))
        with self.assertRaises(ValueError):
            catalog.parsear_canal("contours wrong=1")

    def test_facade_shaders_are_documented_and_follow_contours(self):
        found = sorted(Path(catalog.RAIZ_DIR, "shaders").glob("facade_*.glsl"))
        self.assertGreaterEqual(len(found), 2)
        for path in found:
            with self.subTest(path.stem):
                source = path.read_text()
                entry, = catalog.scan(path.parent, shader_ids={path.stem})
                self.assertEqual((entry["problems"], entry["channel_types"][:1]), ([], sorted(entry["channel_types"])[:1]))
                self.assertIn("contornos", entry["channel_types"])
                self.assertEqual((entry["author"], entry["license_note"]), ("KuboShow Live team", "MIT"))
                self.assertEqual(len(entry["controls"]), 4)
                for number in range(1, 5):
                    self.assertGreaterEqual(source.count(f"mando{number}"), 1)
                self.assertTrue(source.isascii() or "Título" in source)

    def test_a_missing_half_float_target_is_reported(self):
        with patch.object(contour_field.ContourField, "_target", side_effect=RuntimeError("no half float")):
            field = contour_field.ContourField(object())
            with self.assertRaisesRegex(RuntimeError, "half float"):
                field.update(None, 1.5, lambda: None)


if __name__ == "__main__":
    unittest.main()
