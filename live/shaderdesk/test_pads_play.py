"""The Launchpad and the Play engine together, through the real Store: press a pad, see the picture and the light."""
import json
import tempfile
import unittest

import instant
import launchpad
from show import Store


class PadsPlay(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = Store(clock=lambda: self.now, data=self.folder.name)
        self.grid = launchpad.grid("mini_mk3")

    def feed(self, source, value=1.0, **extra):
        self.store.input({"source": source, "value": value, **extra})

    def tap(self, source, **extra):
        self.feed(source, **extra)
        self.feed(source, 0.0, **extra)

    def play(self):
        return self.store.state()["play"]

    def lit(self, source):
        return self.store.state()["launchpad"]["lit"][source]

    def test_every_look_pad_shows_its_look_and_lights_up(self):
        for row, (mood, _, _) in enumerate(instant.MOODS):
            looks = [look["id"] for look in instant.LOOKS if look["mood"] == mood]
            for source, ident in zip(self.grid["rows"][row], looks):
                self.tap(source)
                self.assertEqual(self.play()["look"], ident)
                self.assertTrue(self.lit(source)["pulse"])
                self.now += 5

    def test_every_effect_lasts_while_the_pad_is_held(self):
        for source, (hit, _, _) in zip(self.grid["rows"][5], instant.HITS):
            self.feed(source)
            self.assertEqual(self.play()["hits"], [hit])
            self.feed(source, 0.0)
            self.assertEqual(self.play()["hits"], [])
            self.now += 5

    def test_mood_buttons_run_the_autopilot(self):
        party, every = self.grid["side"][0], self.grid["side"][5]
        self.tap(party)
        auto = self.play()["autopilot"]
        self.assertEqual((auto["on"], auto["mood"]), (True, "party"))
        self.assertEqual(self.play()["mood"], "party")
        self.tap(every)
        auto = self.play()["autopilot"]
        self.assertEqual((auto["on"], auto["mood"]), (True, "all"))
        self.assertTrue(self.lit(every)["on"])
        self.tap(every)
        self.assertFalse(self.play()["autopilot"]["on"])

    def test_colour_speed_and_top_buttons(self):
        self.tap(self.grid["rows"][0][0])
        self.tap(self.grid["rows"][6][2])
        self.tap(self.grid["rows"][7][3])
        self.store.play({"action": "music", "on": False})
        base = self.store.snapshot()
        self.assertAlmostEqual(base["hue"], 0.25)
        self.assertAlmostEqual(base["speed"], 1.0)
        music = self.play()["music"]
        self.tap(self.grid["top"][5])
        self.assertNotEqual(self.play()["music"], music)
        self.tap(self.grid["top"][7])
        self.assertTrue(self.store.snapshot()["freeze"])
        self.tap(self.grid["top"][7])
        self.tap(self.grid["side"][7])
        self.assertTrue(self.store.snapshot()["blackout"])

    def test_the_show_is_not_edited(self):
        def show():     # tapping the beat sets the tempo, which is the show's
            doc = {key: value for key, value in self.store.state()["show"].items() if key != "tempo"}
            return json.dumps(doc, sort_keys=True)
        before = show()
        for source in launchpad.all_sources("mini_mk3"):
            self.tap(source)
        self.assertEqual(show(), before)

    def test_another_controller_does_not_set_off_the_default_map(self):
        self.tap(self.grid["rows"][0][0], launchpad=False)
        self.assertIsNone(self.play()["look"])

    def test_reset_removes_the_map_of_the_show(self):
        self.store.set_launchpad({"model": "mini_mk3", "pads": [], "sliders": []})
        self.tap(self.grid["rows"][0][0])
        self.assertIsNone(self.play()["look"])
        self.assertIn("launchpad", self.store.state()["show"])
        self.store.set_launchpad(None)
        self.assertNotIn("launchpad", self.store.state()["show"])
        self.tap(self.grid["rows"][0][0])
        self.assertEqual(self.play()["look"], "party_1")


if __name__ == "__main__":
    unittest.main()
