import json
import os
import random
import tempfile
import unittest

import catalog
import instant
import launchpad
from instant import HIT_MAX, HIT_TAIL, LOOKS, LOOKS_PER_MOOD, MOOD_IDS, InstantPlayer
from model import PARAMS, checked
from recovery import Recovery
from rutas import RUTAS_POST
from show import Store

HERE = os.path.dirname(os.path.abspath(__file__))
SQUARE = [[.1, .1], [.5, .1], [.5, .5], [.1, .5]]


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


class Catalogue(unittest.TestCase):
    def test_every_mood_fills_a_launchpad_row(self):
        for mood in MOOD_IDS + (instant.WALLS[0],):
            self.assertEqual([look["id"] for look in LOOKS if look["mood"] == mood],
                             ["%s_%d" % (mood, n) for n in range(1, LOOKS_PER_MOOD + 1)])
        self.assertEqual(len({look["name"] for look in LOOKS}), len(LOOKS))
        self.assertEqual(len({look["shader"] for look in LOOKS}), len(LOOKS))
        for _, _, color in instant.MOODS + instant.HITS + instant.EXTRA_MOODS:
            self.assertIn(color, launchpad.COLORS)

    def test_looks_run_and_hold_the_frame_rate_on_the_pi(self):
        with open(os.path.join(HERE, "shaders", "drm_800x600.json")) as stream:
            measured = json.load(stream)["shaders"]
        for look in LOOKS:
            entry = catalog.find_entry(os.path.join(HERE, "shaders"), look["shader"])
            self.assertTrue(entry and catalog.runnable(entry), look["shader"])
            if look["mood"] not in (instant.WALLS[0], instant.TOUCH[0], instant.CAMERA[0]):    # measured off screen only, or new
                self.assertGreaterEqual(measured[look["shader"]]["fps_min"], 29, look["shader"])
            for key, value in look["base"].items():
                checked(key, value)

    def test_hits_use_values_the_desk_accepts(self):
        self.assertEqual(set(instant.HIT_VALUES), set(instant.HIT_IDS))
        for values in instant.HIT_VALUES.values():
            for key, value in values.items():
                checked(key, value)


class Player(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.player = InstantPlayer(self.clock, random.Random(1))

    def test_next_goes_round_inside_the_mood(self):
        self.assertEqual(self.player.following(), "party_1")
        self.player.pick("retro_%d" % LOOKS_PER_MOOD)
        self.assertEqual(self.player.following(), "retro_1")

    def test_random_looks_do_not_repeat_soon_and_skip_the_walls(self):
        seen = []
        for _ in range(60):
            look = self.player.random_look()
            self.assertNotIn(look, seen[-11:])
            self.assertFalse(look.startswith("walls"))
            self.player.pick(look)
            seen.append(look)

    def test_a_small_mood_never_repeats_the_look_on_screen(self):
        last = None
        for _ in range(40):
            look = self.player.random_look("chill")
            self.assertNotEqual(look, last)
            self.player.pick(look)
            last = look

    def test_autopilot_button_toggles_and_switches_mood(self):
        self.assertTrue(self.player.autopilot({"mood": "party"}))
        self.player.pick("party_1")
        self.assertTrue(self.player.autopilot({"mood": "chill"}))
        self.assertEqual((self.player.auto_on, self.player.auto_mood), (True, "chill"))
        self.player.autopilot({"mood": "chill"})
        self.assertFalse(self.player.auto_on)
        self.player.autopilot({})
        self.assertTrue(self.player.auto_on)

    def test_changing_the_time_does_not_start_it(self):
        self.player.autopilot({"on": False, "seconds": 60})
        self.assertFalse(self.player.auto_on)
        self.assertEqual(self.player.status()["autopilot"]["seconds"], 60)
        for bad in (4, 601, True, "9", None):
            with self.assertRaises(ValueError):
                self.player.autopilot({"seconds": bad})
        with self.assertRaises(ValueError):
            self.player.autopilot({"mood": "jazz"})

    def test_a_hit_fades_after_its_release_and_never_sticks(self):
        self.player.hit({"id": "swirl", "on": True})
        self.assertEqual(self.player.hit_values(), [("swirl", 1.0, 1.0)])
        self.player.hit({"id": "swirl", "on": False})
        self.clock.now += HIT_TAIL / 2
        self.assertAlmostEqual(self.player.hit_values()[0][2], .5)
        self.assertEqual(self.player.status()["hits"], [])
        self.clock.now += HIT_TAIL
        self.assertEqual(self.player.hit_values(), [])
        self.player.hit({"id": "swirl", "on": True})
        self.clock.now += HIT_MAX + HIT_TAIL + .1
        self.assertEqual(self.player.status()["hits"], [])
        self.assertEqual(self.player.hit_values(), [])

    def test_a_fast_finger_cannot_flash_more_than_three_times_a_second(self):
        flashes = 0
        for _ in range(40):
            self.player.hit({"id": "flash", "on": True})
            flashes += "flash" in self.player.status()["hits"]
            self.player.hit({"id": "flash", "on": False})
            self.clock.now += .05
        self.assertLessEqual(flashes, 6)


class InTheShow(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.store = Store(clock=self.clock)

    def play(self, action, **cmd):
        return self.store.play({"action": action, **cmd})

    def shader(self, look):
        return next(entry["shader"] for entry in LOOKS if entry["id"] == look)

    def test_a_look_fades_in_and_leaves_the_show_untouched(self):
        self.store.update({"bloom": .8, "text": "Hello"})
        show = self.store.state()["show"]
        history = self.store.state()["history"]
        state = self.play("look", id="cosmos_3")
        self.assertEqual(state["show"], show)
        self.assertEqual(state["history"], history)
        self.assertEqual((state["play"]["look"], state["play"]["mood"]), ("cosmos_3", "cosmos"))
        snap = self.store.snapshot()
        self.assertEqual(snap["shader"], self.shader("cosmos_3"))
        self.assertEqual((snap["bloom"], snap["text"]), (0.0, "Hello"))
        self.assertEqual(snap["sceneTransition"]["from"]["shader"], "neon")

    def test_back_returns_to_what_was_on_screen(self):
        self.store.update({"hue": .2, "swirl": .4})
        self.store.input({"source": "midi.cc.1.1", "value": .5})
        before = self.store.state()["values"]
        for look in ("party_1", "retro_2"):
            self.play("look", id=look)
        self.store.update({"hue": .9, "level": .3})
        state = self.play("back")
        self.assertEqual(state["values"], before)
        self.assertEqual(state["shader"], "neon")
        self.assertEqual((state["play"]["look"], state["play"]["canGoBack"]), (None, False))
        self.assertEqual(self.store.state()["show"]["base"]["hue"], .2)

    def test_the_placeholder_title_is_not_projected(self):
        self.play("look", id="party_1")
        self.assertEqual(self.store.snapshot()["text"], "")

    def test_editing_the_show_does_not_take_the_look_down(self):
        self.play("look", id="chill_2")
        doc = self.store.state()["show"]
        doc["bindings"] = [{"source": "midi.cc.1.1", "param": "hue", "low": 0, "high": 1}]
        self.store.configure(doc)
        self.assertEqual(self.store.snapshot()["text"], "")
        self.assertEqual(self.store.state()["play"]["look"], "chill_2")

    def test_scenes_projects_and_shaders_take_over(self):
        self.store.scene({"action": "save", "name": "Mine"})
        for take_over in (lambda: self.store.scene({"action": "launch", "name": "Mine"}),
                          lambda: self.store.set_shader("neon"),
                          lambda: self.store.demo("apertura")):
            self.play("autopilot", on=True)
            take_over()
            play = self.store.state()["play"]
            self.assertEqual((play["look"], play["autopilot"]["on"], play["canGoBack"]), (None, False, False))

    def test_a_look_fills_the_surfaces_but_not_the_masks(self):
        output = self.store.state()["show"]["outputs"][0]
        zones = [{"name": "Door", "points": SQUARE, "mode": "color", "color": "#ff0000"},
                 {"name": "Lamp", "points": SQUARE, "mode": "mask"}]
        doc = self.store.state()["show"]
        doc["outputs"] = [dict(output, zones=zones)]
        self.store.configure(doc)
        self.assertEqual([zone["mode"] for zone in self.store.snapshot()["outputs"][0]["zones"]], ["color", "mask"])
        self.play("look", id="party_1")
        self.assertEqual([zone["mode"] for zone in self.store.snapshot()["outputs"][0]["zones"]], ["scene", "mask"])
        self.play("back")
        self.assertEqual(self.store.snapshot()["outputs"][0]["zones"][0]["mode"], "color")

    def test_a_hit_answers_without_the_whole_state(self):
        self.assertEqual(set(self.play("hit", id="flash", on=True)), {"play"})

    def test_hits_only_touch_the_picture(self):
        self.play("hit", id="kaleido", on=True)
        self.assertEqual(self.store.snapshot()["kaleidoscope"], 1.0)
        self.assertEqual(self.store.state()["values"]["kaleidoscope"], 0.0)
        self.assertEqual(self.store.state()["play"]["hits"], ["kaleido"])
        self.play("hit", id="kaleido", on=False)
        self.clock.now += 1
        self.assertEqual(self.store.snapshot()["kaleidoscope"], 0.0)

    def test_autopilot_moves_on_its_own_and_waits_in_the_dark(self):
        self.play("autopilot", on=True, mood="retro", seconds=10)
        first = self.store.state()["play"]["look"]
        self.clock.now += 9
        self.store.snapshot()
        self.assertEqual(self.store.state()["play"]["look"], first)
        self.store.update({"blackout": True})
        self.clock.now += 60
        self.store.snapshot()
        self.assertEqual(self.store.state()["play"]["look"], first)
        self.store.update({"blackout": False})
        self.clock.now += 3
        self.store.snapshot()
        play = self.store.state()["play"]
        self.assertNotEqual(play["look"], first)
        self.assertEqual(play["mood"], "retro")

    def test_one_pilot_at_a_time(self):
        self.store.scene({"action": "save", "name": "Mine"})
        self.store.scene({"action": "auto", "on": True})
        self.play("autopilot", on=True)
        self.assertFalse(self.store.state()["scene"]["auto"]["on"])
        self.store.scene({"action": "auto", "on": True})
        self.assertFalse(self.store.state()["play"]["autopilot"]["on"])

    def hear(self, **values):
        for name, value in values.items():
            self.store.input({"source": "audio." + name, "value": value})

    def test_sound_moves_the_look_and_silence_leaves_it_alone(self):
        self.play("look", id="party_1")
        still = self.store.snapshot()
        self.hear(rms=0, bass=0, beat=0)
        self.assertEqual(self.store.snapshot()["level"], still["level"])
        self.assertIsNone(self.store.state()["play"]["beat"])
        self.hear(rms=.6, bass=1, mid=.5, beat=1)
        loud = self.store.snapshot()
        self.assertGreater(loud["speed"], still["speed"])
        self.assertGreater(loud["aberration"], .5)
        self.hear(bass=.05, beat=0)
        self.assertLess(self.store.snapshot()["level"], loud["level"])
        self.assertEqual(self.store.state()["play"]["beat"], "audio")
        self.play("music", on=False)
        self.assertEqual(self.store.snapshot()["level"], still["level"])

    def test_every_picture_value_stays_in_range(self):
        self.hear(rms=1, bass=1, mid=1, beat=1)
        for look in LOOKS:
            self.play("look", id=look["id"])
            self.store.update({"level": 1.0, "hue": 1.0})
            for hit in instant.HIT_IDS:
                self.play("hit", id=hit, on=True)
            snap = self.store.snapshot()
            for key, spec in PARAMS.items():
                if spec["type"] == "number":
                    self.assertTrue(spec["min"] <= snap[key] <= spec["max"], (key, snap[key]))

    def test_tapping_gives_a_beat_without_a_microphone(self):
        self.play("look", id="party_1")
        for _ in range(4):
            self.play("tap")
            self.clock.now += .5
        self.assertEqual(self.store.state()["play"]["beat"], "tap")
        self.assertGreater(self.store.snapshot()["aberration"], 0)

    def test_bad_commands(self):
        for cmd in (None, {}, {"action": "dance"}, {"action": "look"}, {"action": "look", "id": "party_99"},
                    {"action": "look", "id": ["party_1"]}, {"action": "hit", "id": "flash"},
                    {"action": "hit", "id": [], "on": True}, {"action": "music", "on": 1},
                    {"action": "startup", "mode": "later"}, {"action": "autopilot", "mood": []}):
            with self.assertRaises(ValueError, msg=cmd):
                self.store.play(cmd)
        self.assertIn("/api/play", RUTAS_POST)

    def test_a_controller_pad_can_play(self):
        self.store._run_action({"type": "play", "command": {"action": "look", "id": "retro_1"}, "rule": "pad"})
        self.assertEqual(self.store.state()["play"]["look"], "retro_1")


class PowerSwitch(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = folder.name

    def store(self):
        return Store(data=self.folder)

    def recovery(self, store):
        return Recovery(os.path.join(self.folder, "recovery"), store)

    def test_an_empty_desk_starts_playing(self):
        store = self.store()
        store.start_up()
        self.assertTrue(store.state()["play"]["autopilot"]["on"])
        self.assertIsNotNone(store.state()["play"]["look"])

    def test_values_that_change_nothing_do_not_make_a_desk_busy(self):
        store = self.store()
        store._overrides.update(clip="", deckA="neon")      # what a session of an untouched desk may hold
        store.start_up()
        self.assertTrue(store.state()["play"]["autopilot"]["on"])
        busy = self.store()
        busy._overrides["hue"] = .2
        busy.start_up()
        self.assertFalse(busy.state()["play"]["autopilot"]["on"])

    def test_a_show_is_carried_on_unless_the_operator_prefers_the_autopilot(self):
        store = self.store()
        store.demo("neon_stage")
        store.start_up()
        self.assertFalse(store.state()["play"]["autopilot"]["on"])
        store.play({"action": "startup", "mode": "autopilot"})
        again = self.store()
        again.demo("neon_stage")
        again.start_up()
        self.assertTrue(again.state()["play"]["autopilot"]["on"])
        self.assertTrue(again.state()["play"]["canGoBack"])

    def test_the_look_survives_a_restart_and_so_does_the_way_back(self):
        store = self.store()
        store.update({"hue": .2})
        before = store.state()["values"]
        store.play({"action": "autopilot", "on": True, "mood": "cosmos", "seconds": 45})
        values, play = store.state()["values"], store.state()["play"]
        self.recovery(store).tick(force=True)
        again = self.store()
        self.assertTrue(self.recovery(again).boot())
        again.start_up()
        self.assertEqual(again.state()["values"], values)
        for key in ("look", "mood", "canGoBack", "music"):
            self.assertEqual(again.state()["play"][key], play[key])
        self.assertEqual(again.state()["play"]["autopilot"]["seconds"], 45)
        again.play({"action": "back"})
        self.assertEqual(again.state()["values"], before)

    def test_a_damaged_session_is_not_trusted(self):
        for data in (None, [], {"look": "nope"}, {"look": ["x"]}, {"look": "party_1", "before": 3, "autopilot": {"on": 1}}):
            player = InstantPlayer(Clock())
            player.resume(data)
            self.assertFalse(player.auto_on)
            self.assertIsNone(player.before)


if __name__ == "__main__":
    unittest.main()
