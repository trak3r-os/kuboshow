import tempfile
import types
import unittest

from projection_zones import MAX_SHADER_ZONES, validate_zones, zone_geometry
from proyeccion import aplicar
from show import Store
from zone_shaders import ZoneShaders, shader_names

TRIANGLE = [[.15, .4], [.5, .1], [.85, .4]]
CONCAVE = [[.1, .2], [.9, .2], [.9, .9], [.5, .55], [.1, .9]]


class ProjectionZonesTest(unittest.TestCase):
    def test_lit_polygons_support_concavity_and_either_winding(self):
        for points in (TRIANGLE, CONCAVE, CONCAVE[::-1]):
            with self.subTest(points=points):
                zone, = validate_zones([{"points": points, "mode": "gradient", "color": "#ABCDEF"}])
                self.assertEqual(zone["points"], points)
                self.assertIsNot(zone["points"][0], points[0])
                self.assertEqual(zone["color"], "#abcdef")
                bounds, inv = zone_geometry(zone)
                for actual in aplicar(inv, *bounds[:2]):
                    self.assertAlmostEqual(actual, 0.0)
                for actual in aplicar(inv, *bounds[2:]):
                    self.assertAlmostEqual(actual, 1.0)

    def test_convex_quad_maps_four_corners(self):
        original = [[.10, .16], [.85, .23], [.69, .82], [.23, .96]]
        for points in (original, [original[0], *reversed(original[1:])]):
            zone, = validate_zones([{"points": points}])
            _, inv = zone_geometry(zone)
            for (x, y), (u, v) in zip(original, [(0, 0), (1, 0), (1, 1), (0, 1)]):
                actual = aplicar(inv, x, y)
                self.assertAlmostEqual(actual[0], u)
                self.assertAlmostEqual(actual[1], v)

    def test_invalid_geometry_and_values(self):
        for patch in (
            {"points": [[0, 0], [1, 1], [0, 1], [1, 0]]},
            {"points": [[0, 0], [1, 0], [.5, 0], [.5, .5], [0, 1]]},
            {"points": [[0, 0], [1, 0], [.7, .7], [.5, 0], [0, 1]]},
            {"points": [[0, 0], [1, 0], [0, 0]]},
            {"points": [[0, 0], [1, 0], [.5, float("nan")]]},
            {"points": [[0, 0], [1, 0], [.5, 10 ** 1000]]},
            {"points": [[0, 0], [1, 0], [.5, 1.01]]},
            {"name": " "}, {"level": True}, {"mode": ["scene"]}, {"source": None},
            {"source": {"x": .4, "y": 0, "w": .7, "h": 1}},
            {"keys": [{"t": 1, "value": 1}, {"t": 1, "value": 0}]},
        ):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_zones([{"points": TRIANGLE, **patch}])

    def test_shader_zones(self):
        zone, = validate_zones([{"points": TRIANGLE, "mode": "shader", "shader": "plasma-1"}])
        self.assertEqual((zone["mode"], zone["shader"]), ("shader", "plasma-1"))
        self.assertEqual(validate_zones([{"points": TRIANGLE}])[0]["shader"], "")
        for patch in ({"mode": "shader"}, {"mode": "shader", "shader": "../x"}, {"mode": "shader", "shader": 3},
                      {"mode": "color", "shader": "plasma"}):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                validate_zones([{"points": TRIANGLE, **patch}])
        many = [{"points": TRIANGLE, "mode": "shader", "shader": f"s{i}"} for i in range(MAX_SHADER_ZONES + 1)]
        validate_zones(many[:-1])
        with self.assertRaises(ValueError):
            validate_zones(many)

    def test_zone_shader_renderer_reuses_and_releases(self):
        made = []

        class FakeDecks:
            def __init__(self, gl, width, height, msaa=None):
                self.size, self.params, self.freed = (width, height, msaa), [], False
                made.append(self)

            def renderizar(self, params, tiempo, ahora, frame, vao):
                self.params.append(params)
                return types.SimpleNamespace(tex_a=len(made) * 10 + len(self.params))

            def liberar(self):
                self.freed = True

        outputs = [{"enabled": True, "zones": validate_zones([
            {"points": TRIANGLE, "mode": "shader", "shader": "a"},
            {"points": TRIANGLE, "mode": "shader", "shader": "a"},
            {"points": TRIANGLE, "mode": "shader", "shader": "b", "enabled": False},
            {"points": TRIANGLE, "mode": "color"}])},
            {"enabled": False, "zones": validate_zones([{"points": TRIANGLE, "mode": "shader", "shader": "c"}])}]
        self.assertEqual(shader_names(outputs), ["a"])
        self.assertEqual(shader_names(None), [])
        zs = ZoneShaders(None, FakeDecks)
        snap = {"mando1": .3, "_layers": [1], "deckA": "object", "mix": .7}
        self.assertEqual(zs.render(["a"], snap, 64, 36, 0, 1.0, 2.0, 3, None), {"a": 11})
        call = made[0].params[0]
        self.assertEqual((call["shader"], call["deckA"], call["mix"], call["mando1"]), ("a", "neon", 0.0, .3))
        self.assertNotIn("_layers", call)
        zs.render(["a", "b"], snap, 64, 36, 0, 1.0, 2.0, 4, None)
        self.assertEqual(len(made), 2)                       # "a" reused, "b" new
        zs.render(["b"], snap, 64, 36, 0, 1.0, 2.0, 5, None)
        self.assertTrue(made[0].freed)
        zs.render(["b"], snap, 32, 18, 0, 1.0, 2.0, 6, None)  # resolution change rebuilds
        self.assertTrue(made[1].freed)
        self.assertEqual(len(made), 3)
        zs.release()
        self.assertTrue(made[2].freed)

    def test_output_edit_persistence_and_playhead(self):
        with tempfile.TemporaryDirectory() as data:
            store = Store(data)
            store.configure({"duration": 8})
            self.assertNotIn("zones", store.snapshot()["outputs"][0])
            store.output({"action": "set", "index": 0, "patch": {"zones": [
                {"points": TRIANGLE, "level": .1, "keys": [
                    {"t": 4, "value": 1, "curve": "hold"},
                    {"t": 2, "value": 0},
                    {"t": 6, "value": .5}]},
                {"points": CONCAVE, "mode": "mask"},
            ]}})
            store.project({"action": "save", "name": "facade"})
            resumed = Store(data)
            resumed.project({"action": "load", "name": "facade"})
            for position, brightness in ((0, .1), (2, 0), (3, .5), (5, 1), (6, .5)):
                resumed.transport({"action": "seek", "position": position})
                self.assertEqual(resumed.snapshot()["outputs"][0]["zones"][0]["level"], brightness)
            self.assertEqual(resumed.state()["show"]["outputs"][0]["zones"][0]["level"], .1)
            resumed.output({"action": "set", "index": 0, "patch": {"zones": []}})
            self.assertNotIn("zones", resumed.snapshot()["outputs"][0])


if __name__ == "__main__":
    unittest.main()
