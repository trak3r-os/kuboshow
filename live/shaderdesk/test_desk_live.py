"""Running a show: what counts as an edit, who holds the wall, what is missing, and editing a scene where it is."""
import json
import tempfile
import unittest
from pathlib import Path

from recovery import Recovery
from show import Store
from video_library import ClipLibrary


class LiveTest(unittest.TestCase):
    def setUp(self):
        self.now = 1.0
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = temp.name
        self.store = self.desk()
        for name, hue in (("A", .1), ("B", .9)):
            self.store.update({"hue": hue})
            self.store.scene({"action": "save", "name": name, "fade": 2})
        self.store.project({"action": "save", "name": "Gala"})

    def desk(self):
        return Store(data=self.data, clock=lambda: self.now, media=ClipLibrary(self.data))

    def unsaved(self):
        return self.store.session()[1]["unsaved"]

    def moved(self):
        return self.store.state()["moved"]

    def test_launching_a_scene_is_not_an_edit(self):
        self.store.scene({"action": "launch", "name": "A"})
        self.assertEqual(self.store.state()["values"]["hue"], .1)     # the wall and the document still follow
        self.assertEqual(self.store.state()["show"]["base"]["hue"], .1)
        self.assertEqual(self.moved(), {"hue": .9})
        self.assertFalse(self.unsaved())
        self.store.scene({"action": "next"})
        self.assertEqual(self.moved(), {})                              # back where the file was
        self.assertFalse(self.unsaved())

    def test_changing_a_control_after_launching_is_an_edit(self):
        self.store.scene({"action": "launch", "name": "A"})
        self.store.update({"hue": .4})
        self.assertNotIn("hue", self.moved())
        self.assertTrue(self.unsaved())
        self.store.scene({"action": "launch", "name": "B"})
        self.assertEqual(self.moved(), {"hue": .4})                     # the edit is still there to save
        self.assertTrue(self.unsaved())

    def test_saving_after_a_launch_and_a_restart_stay_saved(self):
        self.store.scene({"action": "launch", "name": "A"})
        recovery = Recovery(Path(self.data) / "recovery", self.store)
        recovery.tick(force=True)
        again = self.desk()
        again.restore_session(json.loads((Path(self.data) / "recovery" / "session.json").read_text()))
        self.assertFalse(again.session()[1]["unsaved"])
        self.assertEqual(again.state()["moved"], {"hue": .9})
        self.store.project({"action": "save", "name": "Gala"})
        self.assertEqual(self.moved(), {})
        self.assertFalse(self.unsaved())

    def test_a_scene_that_brings_a_text_is_not_an_edit_either(self):
        self.store.overlay({"text": {"text": "Hello", "shown": True}})
        self.store.scene({"action": "save", "name": "In", "fade": 0})
        self.store.overlay({"text": {"shown": False}})
        self.store.scene({"action": "save", "name": "Out", "fade": 0})
        self.store.project({"action": "save", "name": "Gala"})
        self.store.scene({"action": "launch", "name": "In"})
        self.assertTrue(self.store.state()["show"]["overlay"]["text"]["shown"])
        self.assertFalse(self.store.state()["movedOverlay"][0]["text"]["shown"])
        self.assertFalse(self.unsaved())
        recovery = Recovery(Path(self.data) / "recovery", self.store)
        recovery.tick(force=True)
        again = self.desk()
        again.restore_session(json.loads((Path(self.data) / "recovery" / "session.json").read_text()))
        self.assertFalse(again.session()[1]["unsaved"])
        self.store.scene({"action": "launch", "name": "Out"})
        self.assertIsNone(self.store.state()["movedOverlay"])            # back where the file was
        self.store.scene({"action": "launch", "name": "In"})
        self.store.overlay({"text": {"text": "Bye"}})
        self.assertIsNone(self.store.state()["movedOverlay"])
        self.assertTrue(self.unsaved())

    def test_a_look_chosen_by_hand_stops_auto_cycle_and_it_can_be_resumed(self):
        self.store.scene({"action": "auto", "on": True, "interval": 10})
        self.store.play({"action": "look", "id": "cosmos_3"})
        auto = self.store.state()["scene"]["auto"]
        self.assertEqual((auto["on"], auto["interrupted"]), (False, "look"))
        self.now += 60
        self.store.snapshot()
        self.assertEqual(self.store.state()["play"]["look"], "cosmos_3")
        self.store.scene({"action": "auto", "on": True, "interval": 10})
        auto = self.store.state()["scene"]["auto"]
        self.assertEqual((auto["on"], auto["interrupted"]), (True, None))

    def test_after_a_look_the_show_carries_on_from_where_it_was(self):
        self.store.scene({"action": "launch", "index": 0})
        self.store.play({"action": "look", "id": "cosmos_1"})
        self.store.play({"action": "look", "id": "cosmos_2"})
        scene = self.store.state()["scene"]
        self.assertEqual((scene["cue"], scene["left"]), (None, 0))
        self.assertEqual(self.store.scene({"action": "next"})["scene"]["current"], "B")
        self.store.play({"action": "look", "id": "cosmos_1"})
        self.assertEqual(self.store.scene({"action": "previous"})["scene"]["current"], "B")
        self.store.scene({"action": "launch", "index": 0})
        self.store.scene({"action": "auto", "on": True, "interval": 5})
        self.store.play({"action": "look", "id": "cosmos_1"})
        self.store.scene({"action": "auto", "on": True, "interval": 5})
        self.now += 6
        self.store.snapshot()
        self.assertEqual(self.store.state()["scene"]["current"], "B")

    def test_blackout_stops_auto_cycle_and_says_so_but_stopping_it_does_not(self):
        self.store.scene({"action": "auto", "on": True})
        self.store.update({"blackout": True})
        self.assertEqual(self.store.state()["scene"]["auto"]["interrupted"], "blackout")
        self.store.update({"blackout": False})
        self.store.scene({"action": "auto", "on": True})
        self.store.scene({"action": "auto", "on": False})
        self.assertIsNone(self.store.state()["scene"]["auto"]["interrupted"])

    def test_a_scene_launched_during_the_timeline_holds_it_until_resumed(self):
        show = self.store.state()["show"]
        show["tracks"] = [{"param": "hue", "keys": [{"t": 0, "value": .5, "curve": "hold"}]}]
        self.store.configure(show)
        self.store.transport({"action": "play"})
        self.assertIsNone(self.store.state()["held"])
        self.store.scene({"action": "launch", "name": "A"})
        state = self.store.state()
        self.assertEqual(state["held"], {"scene": "A", "params": ["hue"]})
        self.assertEqual(state["values"]["hue"], .1)
        self.store.transport({"action": "resume"})
        state = self.store.state()
        self.assertIsNone(state["held"])
        self.assertEqual(state["values"]["hue"], .5)
        self.assertTrue(state["playing"])
        self.store.scene({"action": "launch", "name": "A"})
        self.store.transport({"action": "pause"})
        self.store.transport({"action": "play"})                      # as before: play lets go by itself
        self.assertIsNone(self.store.state()["held"])

    def test_only_a_scene_launched_by_hand_holds_the_timed_lyrics(self):
        show = self.store.state()["show"]
        show["duration"] = 100
        show["performance"] = {"events": [{"id": "e1", "beat": 0, "scene": "A", "lyric": "Hello"}]}
        self.store.configure(show)
        self.store.transport({"action": "play"})
        self.store.snapshot()
        self.assertIsNone(self.store.state()["held"])
        self.store.scene({"action": "launch", "name": "B"})
        self.assertEqual(self.store.state()["held"], {"scene": "B", "params": ["text"]})

    def test_missing_files_are_named_on_their_scene(self):
        self.assertEqual(self.store.state()["missing"], {})
        self.store.update({"deckA": "live", "clip": "snow.mp4"})
        self.store.scene({"action": "save", "name": "Snow"})
        self.store.update({"deckA": "neon", "clip": ""})
        self.store.set_shader("user_gone")
        self.store.scene({"action": "save", "name": "Gone"})
        self.assertEqual(self.store.state()["missing"], {"Snow": ["snow.mp4"], "Gone": ["user_gone.glsl"]})
        self.store.update({"deckB": "live", "clip": "hidden.mp4", "mix": 0})       # deck B is not seen
        self.store.set_shader("neon")
        self.store.scene({"action": "save", "name": "Gone"})
        self.assertNotIn("Gone", self.store.state()["missing"])
        clip = self.store.media.media / "snow.mp4"
        clip.write_bytes(b"x")
        self.now += 5
        self.assertEqual(self.store.state()["missing"], {})

    def test_fade_of_several_scenes_at_once_is_one_undoable_change(self):
        self.store.scene({"action": "fade", "scenes": {"A": {"fade": 5, "transition": "iris"}, "B": {"fade": 0}}})
        scenes = self.store.state()["show"]["scenes"]
        self.assertEqual([(s["fade"], s.get("transition")) for s in scenes], [(5, "iris"), (0, None)])
        self.store.history({"action": "undo"})
        self.assertEqual([s["fade"] for s in self.store.state()["show"]["scenes"]], [2, 2])
        for wanted in ({}, {"C": {"fade": 1}}, {"A": {"fade": 99}}, {"A": {"fade": 1, "transition": "x"}}):
            with self.subTest(wanted=wanted), self.assertRaises(ValueError):
                self.store.scene({"action": "fade", "scenes": wanted})


if __name__ == "__main__":
    unittest.main()
