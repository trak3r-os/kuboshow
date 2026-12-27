"""Touch the wall: the fingers of /api/touch, how they become iMouse and iTouch, and that they stay live only."""
import json
import unittest
from types import SimpleNamespace

import instant
import operator_access
import rutas
import touch
from show import Store
from touch import MAX_FINGERS, TouchBoard, TouchFrame


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


def point(x, y, down=True, ident=0):
    return {"id": ident, "x": x, "y": y, "down": down}


class BoardTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.board = TouchBoard(self.clock)

    def send(self, *points, who="ana", hue=.25, **more):
        return self.board.message({"who": who, "hue": hue, "points": list(points), **more})

    def frame(self, seconds=1 / 30):
        self.clock.now += seconds
        return self.board.frame()

    def test_nothing_until_somebody_presses(self):
        self.assertIsNone(self.frame())
        self.send(point(.5, .5, down=False))
        self.assertIsNone(self.frame())
        self.assertIsNone(self.board.quiet())

    def test_the_answer_is_tiny(self):
        self.assertEqual(self.send(point(.5, .5)), {"ok": True})

    def test_mouse_as_shadertoy_has_it(self):
        self.send(point(.25, .3))
        x, y, press_x, press_y = self.frame().mouse_pixels(400, 300)
        self.assertEqual((x, y, press_x, press_y), (100, 210, 100, 210))         # y from the bottom; click frame
        self.assertEqual(self.frame().mouse_pixels(400, 300)[2:], (100, -210))  # still down: w negative from now on
        self.send(point(.5, .5))
        frame = self.frame(.2)
        self.assertEqual(frame.mouse_pixels(400, 300), (200, 150, 100, -210))
        self.send(point(.75, .5, down=False))
        self.assertEqual(self.frame().mouse_pixels(400, 300), (300, 150, -100, -210))     # released: z negative
        self.assertEqual(self.frame(5).mouse_pixels(400, 300), (300, 150, -100, -210))    # and stays where it was

    def test_a_press_in_a_corner_keeps_its_signs(self):
        self.send(point(0, 1))
        self.assertEqual(self.frame().mouse_pixels(400, 300), (.5, .5, .5, .5))

    def test_mouse_follows_the_finger_down_longest(self):
        self.send(point(.2, .5))
        self.frame()
        self.send(point(.8, .5), who="ben")
        self.assertEqual(self.frame().mouse_pixels(100, 100)[0], 20)
        self.send(point(.2, .5, down=False))
        mouse = self.frame(.3).mouse_pixels(100, 100)
        self.assertEqual(mouse, (80, 50, 80, 50))       # the other finger takes over, as a new press

    def test_movement_is_spread_between_messages(self):
        self.send(point(0, .5))
        self.frame(0)
        self.clock.now += .06
        self.send(point(.6, .5))
        seen = [self.frame(.02).fingers[0][0] for _ in range(4)]
        for got, want in zip(seen, (.2, .4, .6, .6)):
            self.assertAlmostEqual(got, want)

    def test_each_frame_says_where_the_finger_was_on_the_one_before(self):
        self.send(point(.1, .5))
        first = self.frame().fingers[0]
        self.assertEqual(first[:2], first[2:4])
        self.send(point(.9, .5))
        second = self.frame(.5).fingers[0]
        self.assertEqual((second[0], second[2]), (.9, .1))

    def test_pressure_rises_and_falls_smoothly(self):
        self.send(point(.5, .5))
        rising = [self.frame().fingers[0][4] for _ in range(4)]
        self.assertEqual(rising, sorted(rising))
        self.assertTrue(0 < rising[0] < .5 and rising[-1] == 1)
        self.send(point(.5, .5, down=False))
        falling = [self.frame().fingers[0][4] for _ in range(14)]
        self.assertEqual(falling, sorted(falling, reverse=True))
        self.assertTrue(.5 < falling[0] < 1 and falling[-1] == 0)

    def test_a_tap_shorter_than_a_frame_is_seen(self):
        self.send(point(.5, .5))
        self.send(point(.5, .5, down=False))
        self.assertGreater(self.frame().fingers[0][4], 0)
        self.assertEqual(self.board.frame().mouse[4], True)

    def test_a_silent_finger_is_released_after_a_second(self):
        self.send(point(.5, .5))
        self.assertEqual(self.frame(.9).mouse[4], True)
        self.assertEqual(self.frame(.3).mouse[4], False)
        self.assertEqual(self.frame(1).fingers[0][4], 0)

    def test_eight_fingers_from_several_phones(self):
        self.send(*[point(.1 * i, .5, ident=i) for i in range(5)])
        self.send(*[point(.1 * i, .6, ident=i) for i in range(5)], who="ben", hue=.75)
        fingers = self.frame().fingers
        self.assertEqual(len(fingers), MAX_FINGERS)
        self.assertEqual([f[5] for f in fingers], [.25] * 5 + [.75] * 3)        # the ninth and tenth wait
        self.send(point(0, .5, down=False))
        self.frame(1)
        self.send(point(.9, .9, ident=4), who="ben")
        self.assertEqual(self.frame().fingers[0][:2], (.9, .9))                 # a freed place is taken again

    def test_clear_releases_everything_and_counts(self):
        self.send(point(.5, .5))
        self.frame()
        self.board.message({"clear": True})
        frame = self.frame()
        self.assertEqual((frame.wipe, frame.mouse_pixels(400, 300)), (1, (0, 0, 0, 0)))
        self.assertEqual(frame.fingers, ((0.0,) * 6,) * MAX_FINGERS)

    def test_positions_are_kept_inside_the_picture(self):
        self.send(point(-3, 7))
        self.assertEqual(self.frame().fingers[0][:2], (0.0, 1.0))

    def test_bad_messages_are_refused(self):
        for payload in ({"points": "no"}, {"points": [{}]}, {"points": [point(.5, .5)] * 9}, {"state": 1},
                        {"points": [point("a", .5)]}, {"points": [point(float("nan"), .5)]},
                        {"points": [{**point(.5, .5), "down": 1}]}, {"who": "a b"}, {"who": "x" * 33},
                        {"clear": 1}, {"hue": "red"}, {"points": [{**point(.5, .5), "id": -1}]}):
            with self.assertRaises(ValueError, msg=payload):
                self.board.message(payload)
        self.assertIsNone(self.frame())


class CanvasTest(unittest.TestCase):
    def test_margins_and_regions_move_the_fingers_to_the_canvas(self):
        frame = TouchFrame((.5, .5, .2, .5, True, True), ((.5, .5, .5, .5, 1.0, .1),) + ((0.0,) * 6,) * 7)
        self.assertIs(frame.through((0, 0, 0, 0), (0, 0, 1, 1)), frame)
        cropped = frame.through((.2, .2, 0, 0), (.5, 0, .5, 1))
        self.assertEqual(cropped.mouse[:4], (.75, .5, .5, .5))
        self.assertEqual(cropped.fingers[0][:2], (.75, .5))
        self.assertEqual(cropped.fingers[1], (0.0,) * 6)

    def test_an_unused_slot_uploads_zeros(self):
        now, before = TouchFrame().touch_pixels(400, 300)
        self.assertEqual((now, before), ([0.0] * 32, [0.0] * 16))


class Uploads(unittest.TestCase):
    """Only the uniforms a shader declares are set, and nothing at all for one without any."""

    def gl(self, *declared):
        calls = []
        gl = SimpleNamespace(**{name: lambda *a, name=name: calls.append((name, a[0]))
                                for name in ("glUniform4f", "glUniform4fv", "glUniform2fv")})
        touch.upload(gl, lambda name: declared.index(name) if name in declared else -1, TouchFrame(), 400, 300)
        return calls

    def test_uploads(self):
        self.assertEqual(self.gl(), [])
        self.assertEqual(self.gl("iMouse"), [("glUniform4f", 0)])
        self.assertEqual(self.gl("iTouch[0]", "iTouchFrom[0]"), [("glUniform4fv", 0), ("glUniform2fv", 1)])


class DeskTest(unittest.TestCase):
    def setUp(self):
        self.store = Store()
        self.server = SimpleNamespace(store=self.store)

    def post(self, payload):
        return rutas.ejecutar(rutas.RUTAS_POST["/api/touch"], self.server, payload)

    def test_route(self):
        self.assertEqual(self.post({"who": "ana", "points": [point(.5, .5)]}), (200, {"ok": True}))
        self.assertEqual(self.post({"points": 3})[0], 400)
        self.assertLess(len(json.dumps(self.post({})[1])), 20)

    def test_a_touch_is_not_an_edit_and_is_not_saved(self):
        before = self.store.state()
        self.post({"who": "ana", "points": [point(.5, .5)]})
        after = self.store.state()
        for key in ("history", "show", "values", "shader"):
            self.assertEqual(before.get(key), after.get(key), key)
        self.assertNotIn("_touch", self.store.snapshot())

    def test_it_does_not_stop_getting_the_show_ready(self):
        stopped = []
        self.store.walk, self.store.walk_stop = object(), stopped.append
        self.post({"who": "ana", "points": [point(.5, .5)]})
        self.assertEqual(stopped, [])

    def test_phones_may_send_as_fast_as_other_inputs(self):
        kinds = []
        access = SimpleNamespace(enabled=True, authorized=lambda headers: True,
                                 allow=lambda peer, kind: kinds.append(kind) or True)
        handler = operator_access.OperatorMixin()
        handler.server = SimpleNamespace(access=access)
        handler.headers, handler.client_address, handler.command = {}, ("10.0.0.2", 5), "POST"
        self.assertTrue(handler._permit_write("/api/touch"))
        self.assertEqual(kinds, ["input"])


class PageTest(unittest.TestCase):
    """What the /touch page is told about the wall."""

    def setUp(self):
        self.store = Store()

    def test_it_says_whether_the_wall_answers_and_offers_looks_that_do(self):
        self.store.set_shader("plasma_clasico")
        told = self.store.touch_info()
        self.assertFalse(told["answers"])
        self.assertEqual([row["name"] for row in told["looks"]][:3], ["Light Paint", "Splash", "Sparkler"])
        for row in told["looks"]:
            self.store.play({"action": "look", "id": row["id"]})
            told = self.store.touch_info()
            self.assertEqual((told["answers"], told["look"], told["name"]), (True, row["id"], row["name"]))
        self.assertLess(len(json.dumps(told)), 700)

    def test_a_zone_with_its_own_shader_counts(self):
        self.store.set_shader("plasma_clasico")
        half = [[0, 0], [.5, 0], [.5, 1], [0, 1]]
        self.store.output({"action": "set", "index": 0, "patch": {"zones": [
            {"mode": "shader", "shader": "splash", "points": half}]}})
        self.assertTrue(self.store.touch_info()["answers"])
        self.store.output({"action": "set", "index": 0, "patch": {"zones": [{"mode": "color", "points": half}]}})
        self.store.set_shader("splash")
        self.assertFalse(self.store.touch_info()["answers"])       # nothing on the wall draws it

    def test_blackout_and_layers(self):
        self.store.set_shader("plasma_clasico")
        self.store.layers({"action": "apply", "layers": [
            {"id": "top", "name": "Top", "source": "neon", "enabled": True, "opacity": 1, "blend": "normal",
             "mask": None, "params": {}, "shader": "splash"}]})
        self.assertTrue(self.store.touch_info()["answers"])
        self.store.update({"blackout": True})
        self.assertTrue(self.store.touch_info()["dark"])

    def test_the_touch_looks_stay_out_of_the_moods(self):
        self.assertNotIn(instant.TOUCH[0], [mood["id"] for mood in instant.catalogue()["moods"]])
        for _ in range(60):
            self.store.play({"action": "surprise"})
            self.assertNotEqual(self.store.state()["play"]["mood"], instant.TOUCH[0])


class AnswersTest(unittest.TestCase):
    def test_which_shaders_answer_to_touch(self):
        self.assertTrue(touch.shader_answers("concentric_wobble_mouse"))     # reads iMouse
        self.assertTrue(touch.shader_answers("light_paint"))
        self.assertFalse(touch.shader_answers("plasma_clasico"))
        self.assertFalse(touch.shader_answers("no_such_shader"))


if __name__ == "__main__":
    unittest.main()
