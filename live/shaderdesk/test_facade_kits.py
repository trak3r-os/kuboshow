import json
import math
import os
import re
import unittest
from types import SimpleNamespace

import facade_kits
import rutas
from model import validate
from show import Store

SHADERS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
KIT_IDS = [kit["id"] for kit in facade_kits.KITS]


def rect(x, y, w, h):
    return [[x, y], [x + w, y], [x + w, y + h], [x, y + h]]


def oval(x, y, rx, ry, count=12):
    return [[round(x + rx * math.sin(i * math.tau / count), 4), round(y - ry * math.cos(i * math.tau / count), 4)]
            for i in range(count)]


ARCH = [[.42, .97], [.42, .69], [.44, .615], [.47, .565], [.5, .55], [.53, .565], [.56, .615], [.58, .69],
        [.58, .97]]

# [what it is, role, points]. The same table serves FacadeDetect.roleOf in JavaScript.
ROLE_TABLE = """[
["upright window", "window", [[0.2,0.2],[0.3,0.2],[0.3,0.4],[0.2,0.4]]],
["large square window", "window", [[0.2,0.1],[0.5,0.1],[0.5,0.4],[0.2,0.4]]],
["window ending above the door line", "window", [[0.2,0.5],[0.3,0.5],[0.3,0.7],[0.2,0.7]]],
["small but big enough", "window", [[0.2,0.2],[0.24,0.2],[0.24,0.24],[0.2,0.24]]],
["gable triangle", "window", [[0.3,0.4],[0.5,0.1],[0.7,0.4]]],
["square with eight points", "window", [[0.3,0.3],[0.4,0.3],[0.5,0.3],[0.5,0.4],[0.5,0.5],[0.4,0.5],[0.3,0.5],[0.3,0.4]]],
["hexagon has too few points to be round", "window", [[0.5,0.2],[0.587,0.25],[0.587,0.35],[0.5,0.4],[0.413,0.35],[0.413,0.25]]],
["tall oval is not round", "window", [[0.3,0.18],[0.325,0.196],[0.343,0.24],[0.35,0.3],[0.343,0.36],[0.325,0.404],[0.3,0.42],[0.275,0.404],[0.257,0.36],[0.25,0.3],[0.257,0.24],[0.275,0.196]]],
["low and nearly square, not upright", "window", [[0.3,0.65],[0.65,0.65],[0.65,0.95],[0.3,0.95]]],
["rectangle door", "door", [[0.45,0.6],[0.55,0.6],[0.55,0.95],[0.45,0.95]]],
["arched door", "door", [[0.42,0.97],[0.42,0.69],[0.44,0.615],[0.47,0.565],[0.5,0.55],[0.53,0.565],[0.56,0.615],[0.58,0.69],[0.58,0.97]]],
["twelve point circle", "round", [[0.5,0.2],[0.55,0.2134],[0.5866,0.25],[0.6,0.3],[0.5866,0.35],[0.55,0.3866],[0.5,0.4],[0.45,0.3866],[0.4134,0.35],[0.4,0.3],[0.4134,0.25],[0.45,0.2134]]],
["circle near the ground stays round", "round", [[0.5,0.72],[0.56,0.7361],[0.6039,0.78],[0.62,0.84],[0.6039,0.9],[0.56,0.9439],[0.5,0.96],[0.44,0.9439],[0.3961,0.9],[0.38,0.84],[0.3961,0.78],[0.44,0.7361]]],
["octagon", "round", [[0.5,0.22],[0.5566,0.2434],[0.58,0.3],[0.5566,0.3566],[0.5,0.38],[0.4434,0.3566],[0.42,0.3],[0.4434,0.2434]]],
["drain pipe down to the ground", "pillar", [[0.05,0.1],[0.09,0.1],[0.09,0.9],[0.05,0.9]]],
["column", "pillar", [[0.2,0.2],[0.25,0.2],[0.25,0.6],[0.2,0.6]]],
["cornice", "ledge", [[0.1,0.5],[0.9,0.5],[0.9,0.55],[0.1,0.55]]],
["step at the ground", "ledge", [[0.1,0.9],[0.9,0.9],[0.9,0.93],[0.1,0.93]]],
["shop sign", "sign", [[0.3,0.1],[0.7,0.1],[0.7,0.2],[0.3,0.2]]],
["wide oval", "sign", [[0.5,0.25],[0.6,0.2567],[0.6732,0.275],[0.7,0.3],[0.6732,0.325],[0.6,0.3433],[0.5,0.35],[0.4,0.3433],[0.3268,0.325],[0.3,0.3],[0.3268,0.275],[0.4,0.2567]]],
["low wide board", "sign", [[0.4,0.85],[0.6,0.85],[0.6,0.95],[0.4,0.95]]],
["whole shop front", "other", [[0.1,0.1],[0.9,0.1],[0.9,0.7],[0.1,0.7]]],
["garage door wider than tall", "other", [[0.2,0.65],[0.7,0.65],[0.7,0.95],[0.2,0.95]]],
["speck", "other", [[0.2,0.2],[0.228,0.2],[0.228,0.228],[0.2,0.228]]]
]"""


def surfaces(count):
    """A facade with `count` surfaces: rows of windows, then a door, a round window and a sign."""
    extras = [{"role": "door", "points": ARCH}, {"role": "round", "points": oval(.5, .2, .07, .1, 16)},
              {"role": "sign", "points": rect(.35, .42, .3, .06)}]
    if count < 3:
        return [{"role": "window", "points": rect(.2, .2, .2, .3)}][:count]
    windows = [{"role": "window", "points": rect(.03 + .14 * (i % 7), .55 + .2 * (i // 7), .08, .15)}
               for i in range(count - 3)]
    return windows + extras


class KitTest(unittest.TestCase):
    def test_catalogue(self):
        kits = facade_kits.catalogue()
        self.assertGreaterEqual(len(kits), 8)
        self.assertEqual(len({kit["id"] for kit in kits}), len(kits))
        for kit in kits:
            self.assertEqual(set(kit), {"id", "name", "description", "colors"})
            self.assertEqual(len(kit["colors"]), 4)
            for color in kit["colors"]:
                self.assertRegex(color, r"^#[0-9a-f]{6}$")
        self.assertTrue({"christmas", "warm_white", "party"} <= {kit["id"] for kit in kits})

    def test_every_kit_on_every_size_of_facade_is_a_valid_show(self):
        for ident in KIT_IDS:
            for count in (0, 1, 7, 14, 15):
                with self.subTest(kit=ident, surfaces=count):
                    zones, scenes = facade_kits.build(ident, surfaces(count))
                    show = validate(facade_kits.new_show(validate({}), 0, zones, scenes))
                    zones = show["outputs"][0]["zones"]
                    self.assertEqual(len(zones), count + 1)
                    self.assertLessEqual(len(zones), 16)
                    self.assertLessEqual(sum(zone["mode"] == "shader" for zone in zones), 4)
                    self.assertEqual((zones[0]["name"], zones[0]["mode"]), ("Wall", "scene"))
                    self.assertEqual(zones[0]["points"], [list(p) for p in facade_kits.FULL])
                    self.assertEqual(len({zone["name"] for zone in zones}), len(zones))
                    self.assertEqual(show["cues"], [scene["name"] for scene in show["scenes"]])
                    self.assertTrue(6 <= len(show["scenes"]) <= 8)

    def test_scenes_use_facade_shaders_that_exist_and_nothing_flashes(self):
        for ident in KIT_IDS:
            zones, scenes = facade_kits.build(ident, surfaces(14))
            self.assertGreaterEqual(len({scene["shader"] for scene in scenes}), 4, ident)
            for scene in scenes:
                self.assertTrue(os.path.isfile(os.path.join(SHADERS, scene["shader"] + ".glsl")), scene["shader"])
                self.assertTrue(scene["shader"].startswith("facade_"))
                self.assertNotEqual(scene["shader"], "facade_cracks")       # its cells flash
                self.assertNotIn("strobe", scene["base"])
                self.assertNotIn("flash", scene["base"])
                self.assertEqual(scene["base"]["text"], "")
                self.assertLessEqual(scene["base"]["speed"], 1.0)
                self.assertNotIn(scene.get("transition"), ("flash", "glitch"))
            for zone in zones[1:]:
                lines = [zone.get("outline"), zone.get("frame", {}).get("outline")]
                self.assertEqual(zone.get("frame", {}).get("offset", 0), 0)
                for line in filter(None, lines):
                    self.assertNotIn(line["style"], ("lightning", "sparkle", "echo"))
                    loops = line["speed"] * facade_kits.DURATION
                    self.assertAlmostEqual(loops, round(loops), 6)          # no jump when the show loops
                if zone["mode"] == "pulse":
                    self.assertGreaterEqual(zone["period"], 5)
                    self.assertEqual(facade_kits.DURATION % zone["period"], 0)

    def test_names_pairs_and_rhythm_come_from_the_position(self):
        four = [{"role": "window", "points": rect(x, y, .1, .2)} for x in (.75, .15) for y in (.55, .15)]
        four.append({"role": "door", "points": ARCH})
        zones, _ = facade_kits.build("party", four)
        by_name = {zone["name"]: zone for zone in zones}
        self.assertEqual(sorted(by_name), ["Door", "Wall", "Window 1", "Window 2", "Window 3", "Window 4"])
        corners = [by_name["Window %d" % n]["points"][0] for n in range(1, 5)]
        self.assertEqual(corners, [[.15, .15], [.15, .55], [.75, .15], [.75, .55]])     # left to right, then down
        self.assertEqual([by_name["Window %d" % n]["phase"] for n in range(1, 5)], [0, .25, .5, .75])
        self.assertEqual(by_name["Window 1"]["color"], by_name["Window 3"]["color"])    # mirrored pair
        self.assertEqual(by_name["Window 2"]["color"], by_name["Window 4"]["color"])
        self.assertNotEqual(by_name["Window 1"]["color"], by_name["Window 2"]["color"])
        self.assertEqual(by_name["Door"]["color"], facade_kits.KITS[2]["colors"][2])

    def test_only_a_few_shapes_glow(self):
        many = [{"role": "round", "points": oval(.1 + .2 * i, .3, .07, .09, 16)} for i in range(5)]
        for ident in KIT_IDS:
            zones, _ = facade_kits.build(ident, many)
            glowing = [zone for zone in zones[1:] if zone["frame"]["outline"]["halo"]]
            self.assertEqual(len(glowing), 3, ident)
            self.assertEqual([zone["name"] for zone in zones[1:3]], ["Round window", "Round window 2"])

    def test_odd_facades(self):
        for case in ([{"role": "door", "points": ARCH}], [{"role": "window", "points": rect(0, 0, 1, 1)}],
                     [{"role": "window", "points": rect(.2, .2, .5, .5)},
                      {"role": "sign", "points": rect(.3, .3, .5, .2)}], [{"points": ARCH}]):
            for ident in KIT_IDS:
                zones, _ = facade_kits.build(ident, case)
                self.assertEqual(len(zones), len(case) + 1)
        self.assertEqual(facade_kits.build("party", [{"points": ARCH}])[0][1]["name"], "Door")

    def test_role_of_agrees_with_the_table(self):
        table = json.loads(ROLE_TABLE)
        self.assertGreaterEqual(len(table), 20)
        self.assertEqual({role for _, role, _ in table}, set(facade_kits.ROLES))
        for what, role, points in table:
            with self.subTest(what):
                self.assertEqual(facade_kits.role_of(points), role)
                self.assertEqual(facade_kits.role_of(points[::-1]), role)

    def test_a_true_circle_is_round_on_a_wide_picture(self):
        circle = [[.5 + .1 * math.cos(a * math.tau / 16) * 9 / 16, .4 + .1 * math.sin(a * math.tau / 16)]
                  for a in range(16)]
        self.assertEqual(facade_kits.role_of(circle), "window")
        self.assertEqual(facade_kits.role_of(circle, 16 / 9), "round")
        self.assertEqual(facade_kits.build("neon", [{"points": circle}], 16 / 9)[0][1]["name"], "Round window")

    def test_bad_surfaces_are_explained(self):
        cases = {None: "list", 3: "list", "x" * 3: "list"}
        for raw, message in cases.items():
            with self.assertRaisesRegex(ValueError, message):
                facade_kits.build("party", raw)
        for raw, message in (([1], "Surface 1"), ([{"points": [[0, 0], [1, 1]]}], "Surface 1: Contour needs"),
                             ([{"points": rect(.9, .1, .3, .2)}], "Surface 1"),
                             ([{"role": "chimney", "points": ARCH}], "role must be"),
                             (surfaces(14) + surfaces(3), "up to 15")):
            with self.assertRaisesRegex(ValueError, message):
                facade_kits.build("party", raw)
        for ident in ("nope", None, ["party"]):
            with self.assertRaisesRegex(ValueError, "no facade look"):
                facade_kits.build(ident, [])


class StoreTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now)

    def facade(self, action, **values):
        return self.store.facade({"action": action, **values})

    def apply(self, ident="embers", count=7):
        return self.facade("apply", index=0, kit=ident, surfaces=surfaces(count))

    def zones(self):
        return self.store.state()["show"]["outputs"][0]["zones"]

    def assertSameShapes(self, a, b):
        self.assertEqual([zone["name"] for zone in a], [zone["name"] for zone in b])
        for one, other in zip(a, b):
            self.assertEqual(len(one["points"]), len(other["points"]))
            for p, q in zip(one["points"], other["points"]):
                self.assertLess(math.dist(p, q), 1e-6, one["name"])

    def test_apply_launches_the_first_cue_and_cycles(self):
        result = self.apply()
        self.assertEqual(result["zones"], 8)
        self.assertEqual(result["scenes"], result["cues"])
        state = self.store.state()
        self.assertTrue(state["playing"])
        self.assertEqual(state["scene"]["current"], result["cues"][0])
        self.assertEqual((state["scene"]["auto"]["on"], state["scene"]["auto"]["interval"]), (True, 20))
        self.assertEqual(state["shader"], "facade_fire")
        self.now += 20.1
        self.store.snapshot()
        self.assertEqual(self.store.state()["scene"]["current"], result["cues"][1])

    def test_apply_is_one_undo_step_and_undo_restores_the_show(self):
        self.store.configure({
            "duration": 500, "tracks": [{"param": "gamma", "keys": [{"t": 400, "value": 1.2}]}],
            "projectionCues": [{"id": "late", "name": "Late", "time": 300}],
            "scenes": [{"name": "Old", "shader": "neon", "base": {}}], "cues": ["Old"],
            "installation": {"startup": "Old"},
            "outputs": [{"name": "Front", "zones": [{"name": "Mine", "mode": "color", "points": rect(.1, .1, .3, .3)}]},
                        {"name": "Side", "zones": [{"name": "Other", "mode": "color",
                                                    "points": rect(.1, .1, .3, .3)}]}],
        })
        before, shader = self.store.state()["show"], self.store.state()["shader"]
        self.apply("christmas", 14)
        applied = self.store.state()["show"]
        self.assertEqual(applied["outputs"][1], before["outputs"][1])
        self.assertNotIn("Old", applied["cues"])
        self.store.history({"action": "undo"})
        after = self.store.state()
        self.assertEqual(after["show"], before)
        self.assertEqual(after["shader"], shader)

    def test_apply_with_no_surfaces_and_during_a_blackout(self):
        self.store.update({"blackout": True})
        self.assertEqual(self.apply(count=0)["zones"], 1)
        state = self.store.state()
        self.assertFalse(state["values"]["blackout"])
        self.assertTrue(state["scene"]["auto"]["on"])

    def test_a_move_and_its_opposite_return_the_start(self):
        self.apply()
        start = self.zones()
        offsets = [[.02, .01], [-.03, 0], [0, -.02], [.01, -.01]]
        opposite = [[-x, -y] for x, y in offsets]
        moves = (({"dx": .013}, {"dx": -.013}), ({"dy": -.02}, {"dy": .02}),
                 ({"scale": .93}, {"scale": 1 / .93}), ({"rotate": 2.5}, {"rotate": -2.5}),
                 ({"corners": offsets}, {"corners": opposite}))
        for move, back in moves:
            with self.subTest(move=move):
                self.facade("adjust", index=0, **move)
                moved = self.zones()
                self.assertEqual(moved[0], start[0])                    # the wall stays
                self.assertNotEqual(moved[1:], start[1:])
                self.facade("adjust", index=0, **back)
                self.assertSameShapes(self.zones(), start)
        # The same with the picture already pinned.
        self.facade("adjust", index=0, corners=offsets)
        pinned = self.zones()
        nudge = [[.005, 0], [0, 0], [0, .005], [0, 0]]
        self.facade("adjust", index=0, corners=nudge)
        self.facade("adjust", index=0, corners=[[-x, -y] for x, y in nudge])
        self.assertSameShapes(self.zones(), pinned)

    def test_undo_brings_back_the_corner_pin_too(self):
        self.apply()
        step = [[.1, .1], [0, 0], [0, 0], [0, 0]]
        self.facade("adjust", index=0, corners=step)
        once = self.zones()
        self.facade("adjust", index=0, corners=step)
        twice = self.zones()
        self.store.history({"action": "undo"})
        self.assertEqual(self.zones(), once)
        self.facade("adjust", index=0, corners=step)            # from one step, not from two
        self.assertSameShapes(self.zones(), twice)
        self.facade("adjust", index=0, corners=step)            # the third reaches the limit of .3
        with self.assertRaisesRegex(ValueError, "cannot be pinned"):
            self.facade("adjust", index=0, corners=step)

    def test_moves_go_where_they_say(self):
        self.apply(count=1)
        self.store.set_performance({"projectionWidth": 800, "projectionHeight": 600})
        self.facade("adjust", index=0, dx=.1, dy=-.05)
        self.assertAlmostEqual(self.zones()[1]["points"][0][0], .3)
        self.assertAlmostEqual(self.zones()[1]["points"][0][1], .15)
        before = self.zones()[1]["points"]
        self.facade("adjust", index=0, rotate=90)      # clockwise on screen, without skewing
        a, b = self.zones()[1]["points"][:2]
        self.assertAlmostEqual(a[0], b[0])
        self.assertAlmostEqual((b[1] - a[1]) * 600, (before[1][0] - before[0][0]) * 800)
        self.facade("adjust", index=0, rotate=-90)
        self.facade("adjust", index=0, corners=[[.05, .05], [0, 0], [0, 0], [0, 0]])
        self.assertGreater(self.zones()[1]["points"][0][0], before[0][0])

    def test_adjust_takes_the_morph_shapes_along(self):
        square = [[.2, .2], [.4, .2], [.4, .4], [.2, .4]]
        zones = [{"name": "Window", "points": square,
                  "morph": {"shapes": [{"name": "Star", "points": [[.3, .2], [.4, .4], [.2, .4]]}]}}]
        moved, _ = facade_kits.adjust(zones, {"dx": .1})
        self.assertAlmostEqual(moved[0]["morph"]["shapes"][0]["points"][0][0], .4)
        self.assertEqual(zones[0]["morph"]["shapes"][0]["points"][0], [.3, .2])

    def test_adjust_clamps_and_refuses(self):
        self.apply(count=7)
        start = self.zones()
        self.facade("adjust", index=0, dx=-.05)         # the first window touches the edge
        self.assertEqual(min(x for zone in self.zones()[1:] for x, _ in zone["points"]), 0)
        self.store.history({"action": "undo"})
        self.assertEqual(self.zones(), start)
        with self.assertRaisesRegex(ValueError, "squash Window 1"):
            self.facade("adjust", index=0, dx=-.5)
        for bad in ({"dx": 2}, {"dy": "1"}, {"dx": True}, {"scale": 0}, {"scale": 11}, {"rotate": float("nan")},
                    {"corners": [[0, 0]]}, {"corners": "x"}, {"corners": [[0, 0], [0, 0], [0, 0], [0, .4]]},
                    {"zoom": 2}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.facade("adjust", index=0, **bad)
        for index in (1, -1, "0", None, True):
            with self.assertRaisesRegex(ValueError, "valid output"):
                self.facade("adjust", index=index, dx=0)
        self.assertEqual(self.zones(), start)

    def test_corners_stop_at_their_limit(self):
        self.apply(count=1)
        step = [[.1, .1], [0, 0], [0, 0], [0, 0]]
        for _ in range(3):
            self.facade("adjust", index=0, corners=step)
        with self.assertRaisesRegex(ValueError, "any further"):
            self.facade("adjust", index=0, corners=step)

    def test_one_gesture_is_one_undo_step(self):
        self.apply()
        start = self.zones()
        for _ in range(40):                             # more than the whole history holds
            self.facade("adjust", index=0, dy=-.001, gesture="hold-1")
            self.now += 1
        self.store.history({"action": "undo"})
        self.assertEqual(self.zones(), start)

    def test_save_keeps_a_mapping_by_name(self):
        self.apply()
        self.assertEqual(self.facade("save", name=" Town hall "), {"saved": "Town hall", "mappings": ["Town hall"]})
        for name in ("", None, "a/b"):
            with self.assertRaises(ValueError):
                self.facade("save", name=name)


class RouteTest(unittest.TestCase):
    def post(self, payload):
        return rutas.ejecutar(rutas.RUTAS_POST["/api/facade"], self.server, payload)

    def setUp(self):
        self.server = SimpleNamespace(store=Store(clock=lambda: 0.0))

    def test_kits_and_apply(self):
        status, body = self.post({"action": "kits"})
        self.assertEqual((status, [kit["id"] for kit in body["kits"]]), (200, KIT_IDS))
        status, body = self.post({"action": "apply", "index": 0, "kit": "tide", "surfaces": surfaces(3)})
        self.assertEqual((status, body["zones"]), (200, 4))
        json.dumps(body)

    def test_bad_input_is_a_400_with_a_message(self):
        for payload in ([], "apply", {}, {"action": []}, {"action": "explode"}, {"action": "apply", "index": 9},
                        {"action": "apply", "index": 0, "kit": {}, "surfaces": []},
                        {"action": "apply", "index": 0, "kit": "party", "surfaces": {}},
                        {"action": "apply", "index": 0, "kit": "party", "surfaces": [{"points": [["a", 0]] * 3}]},
                        {"action": "apply", "index": 0, "kit": "party", "surfaces": [{"role": [], "points": ARCH}]},
                        {"action": "adjust", "index": 0, "dx": "left"}, {"action": "save"}):
            with self.subTest(payload=payload):
                status, body = self.post(payload)
                self.assertEqual(status, 400, body)
                self.assertTrue(re.search(r"[A-Za-z]{3}", body["error"]))
                self.assertNotEqual(body["error"], "internal error")


if __name__ == "__main__":
    unittest.main()
