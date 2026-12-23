import math
import unittest

from projection_zones import validate_zones
from zone_morph import MAX_SHAPES, MOTIONS, RENDER_POINTS, contour_at, match, tour

SQUARE = [[.2, .2], [.6, .2], [.6, .6], [.2, .6]]
UNIT = ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))
TRIANGLE = [[.5, 0], [1, 1], [0, 1]]


def circle(count):
    return [[.5 + .5 * math.cos(i * math.tau / count), .5 + .5 * math.sin(i * math.tau / count)] for i in range(count)]


def morph(points=SQUARE, **settings):
    zone, = validate_zones([{"points": points, "morph": settings}])
    return zone["morph"]


def area(points):
    return abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, [*points[1:], points[0]]))) / 2


class ZoneMorphTest(unittest.TestCase):
    def assertContour(self, actual, expected):
        """The same corners, whatever the first one is."""
        self.assertEqual(sorted((round(x, 6), round(y, 6)) for x, y in actual),
                         sorted((round(x, 6), round(y, 6)) for x, y in expected))

    def test_validation_keeps_settings_and_older_zones(self):
        self.assertNotIn("morph", validate_zones([{"points": SQUARE}])[0])
        zone, = validate_zones([{"points": SQUARE, "morph": {"shapes": [{"name": " Star ", "points": TRIANGLE}]}}])
        self.assertEqual(zone["morph"]["shapes"][0]["name"], "Star")
        self.assertEqual((zone["morph"]["period"], zone["morph"]["motion"]), (8.0, "none"))
        self.assertEqual(validate_zones([zone]), [zone])

    def test_rejects_bad_settings(self):
        shape = {"name": "A", "points": TRIANGLE}
        for raw in ("circle", {"size": 1}, {"shapes": {}}, {"shapes": [shape] * (MAX_SHAPES + 1)},
                    {"shapes": [{"points": [[0, 0], [1, 1]]}]}, {"shapes": [{**shape, "name": ""}]},
                    {"shapes": [{"points": [[0, 0], [1, 1], [1, 0], [0, 1]]}]}, {"shapes": [{"points": circle(33)}]},
                    {"period": 0}, {"hold": 1}, {"amount": True}, {"motion": "fly"}, {"ease": 1}, {"react": 2}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                morph(**raw) if isinstance(raw, dict) else validate_zones([{"points": SQUARE, "morph": raw}])

    def test_tour_rests_travels_and_returns(self):
        shapes = [{"points": TRIANGLE}, {"points": circle(8)}]
        settings = morph(shapes=shapes, period=6, hold=.5, ease="linear")
        for position, state in ((0, (0, 1, 0)), (.9, (0, 1, 0)), (1.5, (0, 1, .5)), (2.5, (1, 2, 0)),
                                (5.5, (2, 0, .5)), (6.5, (0, 1, 0))):
            here, there, t = tour(settings, position)
            self.assertEqual((here, there), state[:2], position)
            self.assertAlmostEqual(t, state[2], msg=position)
        bounce = morph(shapes=shapes, period=8, hold=0, order="bounce")
        self.assertEqual([tour(bounce, position)[0] for position in (1, 3, 5, 7)], [0, 1, 2, 1])
        for ease in ("smooth", "linear", "snap", "elastic"):
            settings = morph(shapes=shapes, period=3, hold=0, ease=ease)
            self.assertAlmostEqual(tour(settings, 1 - 1e-7)[2], 1, places=4)
            self.assertAlmostEqual(tour(settings, 1e-7)[2], 0, places=4)

    def test_contour_goes_from_the_outline_to_the_shape_inside_its_box(self):
        settings = morph(shapes=[{"points": TRIANGLE}], period=4, hold=.5, ease="linear")
        self.assertIsNone(contour_at(SQUARE, settings, .5, 1.5))
        self.assertContour(contour_at(SQUARE, settings, 2.5, 1.5), [(.4, .2), (.6, .6), (.2, .6)])
        areas = [area(contour_at(SQUARE, settings, 1 + step / 10, 1.5)) for step in range(1, 10)]
        self.assertEqual(areas, sorted(areas, reverse=True))        # shrinks evenly: no twist on the way
        self.assertGreater(areas[-1], .079)

    def test_shapes_follow_the_perspective_of_a_quad(self):
        leaning = [[.2, .2], [.6, .3], [.6, .5], [.2, .6]]
        settings = morph(leaning, shapes=[{"points": [[.5, 0], [1, .5], [.5, 1], [0, .5]]}], period=2, hold=.9)
        contour = contour_at(leaning, settings, 1.2, 1)
        right, left = max(contour), min(contour)
        self.assertAlmostEqual(left[0], .2)
        self.assertAlmostEqual(right[0], .6)
        top = min(contour, key=lambda point: point[1])
        self.assertGreater(top[0], .42)                             # the middle of the wall looks nearer its far end

    def test_matching_keeps_every_corner_of_both(self):
        for other in (TRIANGLE, circle(12), circle(32)[::-1], [[.3, 0], [.7, 0], [.7, 1], [.3, 1]]):
            other = tuple(map(tuple, other))
            first, second = match(UNIT, other)
            self.assertEqual(len(first), len(second))
            self.assertLessEqual(len(first), RENDER_POINTS)
            for corner in UNIT:
                self.assertLess(min(math.dist(corner, point) for point in first), .01)
            for corner in other:
                self.assertLess(min(math.dist(corner, point) for point in second), .01)
        same = tuple(UNIT[2:] + UNIT[:2])                           # the same square from another corner stays put
        for a, b in zip(*match(UNIT, same)):
            self.assertLess(math.dist(a, b), 1e-6)

    def test_every_motion_moves_and_stays_drawable(self):
        for motion in MOTIONS[1:]:
            for points in (SQUARE, [[.5, .1], [.9, .9], [.1, .9]]):
                settings = morph(points, motion=motion, amount=1, speed=.7, count=5,
                                 shapes=[{"points": circle(32)}], period=2, hold=.2)
                seen = set()
                for step in range(40):
                    contour = contour_at(points, settings, step * .11, 16 / 9)
                    self.assertGreaterEqual(len(contour), 3)
                    self.assertLessEqual(len(contour), RENDER_POINTS)
                    self.assertTrue(all(-1 <= value <= 2 for point in contour for value in point))
                    self.assertGreater(min(math.dist(a, b) for a, b in zip(contour, [*contour[1:], contour[0]])), 0)
                    seen.add(tuple(map(tuple, contour)))
                self.assertGreater(len(seen), 30, motion)

    def test_bass_drives_the_motion(self):
        settings = morph(motion="breathe", amount=.5, speed=.5, react=1)
        still, loud = (contour_at(SQUARE, settings, 1, 1.5, energy) for energy in (0, 1))
        self.assertContour(still, SQUARE)
        self.assertLess(area(loud), .8 * area(SQUARE))

    def test_spin_keeps_its_proportions_on_a_wide_output(self):
        contour = contour_at(SQUARE, morph(motion="spin", speed=.25), 1, 2)     # a quarter turn of .8 x .4 heights
        xs, ys = zip(*contour)
        self.assertAlmostEqual((max(xs) - min(xs)) * 2, .4)
        self.assertAlmostEqual(max(ys) - min(ys), .8)


if __name__ == "__main__":
    unittest.main()
