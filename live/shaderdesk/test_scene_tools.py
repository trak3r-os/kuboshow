"""Transition styles, freeze output and auto-cycle (server side)."""
import tempfile
import unittest

from model import compact_show, PARAMS, validate
from projection_zones import output_region, surface_snapshot
from scenes import TRANSITIONS
from show import Store


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class Base(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.store = Store(clock=self.clock)

    def scene(self, **cmd):
        return self.store.scene(cmd)

    def save(self, *names, **extra):
        for name in names:
            self.scene(action="save", name=name, **extra)

    def current(self):
        return self.store.state()["scene"]["current"]


class TransitionTest(Base):
    def test_default_is_not_stored_and_other_styles_are(self):
        self.save("A", fade=1)
        self.save("B", fade=1, transition="crossfade")
        self.save("C", fade=1, transition="iris")
        saved = self.store.state()["show"]["scenes"]
        self.assertEqual([s.get("transition") for s in saved], [None, None, "iris"])
        self.assertNotIn("transition", saved[0])
        self.assertNotIn("transition", saved[1])
        doc = self.store.state()["show"]
        self.assertEqual(compact_show(validate(doc))["scenes"], doc["scenes"])

    def test_old_show_loads_unchanged(self):
        doc = {"scenes": [{"name": "A", "shader": "neon", "base": {}, "fade": 1}], "cues": ["A"]}
        self.assertNotIn("transition", validate(doc)["scenes"][0])
        self.assertNotIn("freeze", validate(doc)["base"])

    def test_unknown_style_is_rejected(self):
        for bad in ("spin", "", None, 3):
            with self.assertRaises(ValueError):
                self.scene(action="save", name="A", fade=1, transition=bad)
            with self.assertRaises(ValueError):
                validate({"scenes": [{"name": "A", "shader": "neon", "base": {}, "transition": bad}]})

    def test_snapshot_carries_the_style_of_the_incoming_scene(self):
        self.save("A", fade=2)
        self.save("B", fade=2, transition="wipe-up")
        self.scene(action="launch", name="B")
        self.assertEqual(self.store.snapshot()["sceneTransition"]["style"], "wipe-up")
        self.clock.now += 1
        self.scene(action="launch", name="A")
        transition = self.store.snapshot()["sceneTransition"]
        self.assertEqual(transition["style"], "crossfade")
        self.assertEqual(transition["interrupted"][1], .5)

    def test_overwrite_keeps_the_style_unless_told_otherwise(self):
        self.save("A", fade=1, transition="dip")
        self.save("A", fade=2)
        self.assertEqual(self.store.state()["show"]["scenes"][0]["transition"], "dip")
        self.save("A", fade=2, transition="crossfade")
        self.assertNotIn("transition", self.store.state()["show"]["scenes"][0])

    def test_stage_take_and_duplicate_keep_the_style(self):
        self.save("A", fade=1, transition="flash")
        staged = self.scene(action="stage", name="A")["scene"]["staged"]
        self.assertEqual(staged["transition"], "flash")
        self.scene(action="take", revision=staged["revision"])
        self.assertEqual(self.store.snapshot()["sceneTransition"]["style"], "flash")
        self.scene(action="duplicate", name="A", new_name="B")
        self.assertEqual(self.store.state()["show"]["scenes"][1]["transition"], "flash")

    def test_every_style_is_accepted(self):
        for style in TRANSITIONS:
            self.save(style, fade=1, transition=style)

    def test_surface_snapshot_lights_the_same_zones(self):
        zones = [{"level": 1, "enabled": True}, {"level": 0, "enabled": True}]
        outputs = [{"testPattern": True, "zones": zones, "region": {"x": .5, "y": 0, "w": .5, "h": 1}},
                   {"testPattern": False, "region": {"x": 0, "y": 0, "w": 1, "h": 1}}]
        flat = surface_snapshot({"outputs": outputs})["outputs"]
        self.assertEqual([o["calibrationPattern"] for o in flat], ["white", "white"])
        self.assertFalse(flat[0]["testPattern"])
        self.assertEqual([z["enabled"] for z in flat[0]["zones"]], [True, False])
        self.assertNotIn("zones", flat[1])
        self.assertNotIn("calibrationPattern", outputs[0])
        self.assertEqual(output_region(outputs, 0), (.5, 0.0, .5, 1.0))
        self.assertEqual(output_region(outputs, 7), (.5, 0.0, .5, 1.0))
        self.assertEqual(output_region([], 0), (0.0, 0.0, 1.0, 1.0))


class FreezeTest(Base):
    def frozen(self):
        return self.store.snapshot()["freeze"]

    def test_switch_and_blackout_are_independent(self):
        self.assertFalse(self.frozen())
        self.store.update({"freeze": True})
        self.store.update({"blackout": True, "hue": .1})
        snap = self.store.snapshot()
        self.assertTrue(snap["freeze"] and snap["blackout"])
        self.store.update({"blackout": False})
        self.assertTrue(self.frozen())
        with self.assertRaises(ValueError):
            self.store.update({"freeze": 1})

    def test_never_saved_in_show_or_scene_and_off_after_load(self):
        self.store.update({"freeze": True, "hue": .2})
        self.save("A")
        doc = self.store.state()["show"]
        self.assertNotIn("freeze", doc["base"])
        self.assertNotIn("freeze", doc["scenes"][0]["base"])
        self.store.project({"action": "save", "name": "show"})
        self.assertTrue(self.frozen())
        self.store.project({"action": "load", "name": "show"})
        self.assertFalse(self.frozen())
        self.assertNotIn("freeze", self.store.state()["show"]["base"])

    def test_saved_file_has_no_live_switch(self):
        with tempfile.TemporaryDirectory() as data:
            store = Store(data)
            store.update({"freeze": True})
            store.project({"action": "save", "name": "show"})
            with open(data + "/show.json", encoding="utf-8") as handle:
                self.assertNotIn("freeze", handle.read())

    def test_a_hand_edited_show_cannot_load_frozen(self):
        doc = validate({"base": {"freeze": True}, "scenes": [
            {"name": "A", "shader": "neon", "base": {"freeze": True}}], "cues": ["A"]})
        self.assertNotIn("freeze", doc["base"])
        self.assertNotIn("freeze", doc["scenes"][0]["base"])
        self.store.update({"freeze": True})
        self.store._load_show(doc)
        self.assertFalse(self.frozen())

    def test_editing_the_show_keeps_it_frozen(self):
        self.store.update({"freeze": True})
        doc = self.store.state()["show"]
        doc["loop"] = True
        self.store.configure(doc)
        self.assertTrue(self.frozen())

    def test_not_undoable_and_not_trackable(self):
        before = self.store.state()["history"]
        self.store.update({"freeze": True})
        self.assertEqual(self.store.state()["history"], before)
        with self.assertRaises(ValueError):
            validate({"tracks": [{"param": "freeze", "keys": []}]})
        self.assertTrue(PARAMS["freeze"]["live"])

    def test_bound_input_holds_while_pressed(self):
        doc = self.store.state()["show"]
        doc["bindings"] = [{"source": "midi.note.1.36", "param": "freeze", "low": False, "high": True}]
        self.store.configure(doc)
        self.store.input({"source": "midi.note.1.36", "value": 1})
        self.assertTrue(self.frozen())
        self.store.input({"source": "midi.note.1.36", "value": 0})
        self.assertFalse(self.frozen())

    def test_trigger_action_and_recording(self):
        self.store.transport({"action": "play"})
        self.store.record({"action": "start"})
        self.store._run_action({"type": "set", "param": "freeze", "value": True, "rule": "t"})
        self.assertTrue(self.frozen())
        self.store.update({"freeze": False})
        self.store.record({"action": "stop"})
        self.assertEqual(self.store.state()["show"]["tracks"], [])


class AutoCycleTest(Base):
    def setUp(self):
        super().setUp()
        self.save("A", "B", "C")

    def auto(self, on=True, unit="seconds", interval=10):
        return self.scene(action="auto", on=on, unit=unit, interval=interval)["scene"]["auto"]

    def wait(self, seconds):
        self.clock.now += seconds
        self.store.snapshot()
        return self.current()

    def test_launches_the_next_cue_and_wraps(self):
        self.scene(action="launch", index=0)
        self.assertTrue(self.auto()["on"])
        self.assertEqual(self.wait(9.9), "A")
        self.assertEqual([self.wait(.1), self.wait(10), self.wait(10)], ["B", "C", "A"])

    def test_without_a_live_cue_it_starts_at_the_top(self):
        self.auto()
        self.assertIsNone(self.current())
        self.assertEqual(self.wait(10), "A")

    def test_ticks_from_the_state_poll_too(self):
        self.auto()
        self.clock.now += 10
        self.assertEqual(self.store.state()["scene"]["current"], "A")

    def test_each_scene_keeps_its_own_fade(self):
        self.save("B", fade=3, transition="dissolve")
        self.scene(action="launch", index=0)
        self.auto()
        self.wait(10)
        transition = self.store.snapshot()["sceneTransition"]
        self.assertEqual(transition["style"], "dissolve")

    def test_manual_launch_restarts_the_interval(self):
        self.auto()
        self.wait(8)
        self.scene(action="launch", name="B")
        self.assertEqual(self.store.state()["scene"]["auto"]["remaining"], 10)
        self.assertEqual(self.wait(9), "B")
        self.assertEqual(self.wait(1), "C")

    def test_blackout_stops_it(self):
        self.auto()
        self.store.update({"blackout": True})
        self.store.update({"blackout": False})
        self.assertFalse(self.store.state()["scene"]["auto"]["on"])
        self.assertIsNone(self.wait(20))
        self.store.update({"blackout": True})
        with self.assertRaises(ValueError):
            self.auto()

    def test_trigger_blackout_stops_it(self):
        self.auto()
        self.store._run_action({"type": "set", "param": "blackout", "value": True, "rule": "t"})
        self.assertFalse(self.store.state()["scene"]["auto"]["on"])

    def test_loading_a_show_stops_it_and_it_is_not_saved(self):
        self.store.project({"action": "save", "name": "show"})
        self.auto()
        self.assertNotIn("auto", self.store.state()["show"])
        self.store.project({"action": "load", "name": "show"})
        self.assertFalse(self.store.state()["scene"]["auto"]["on"])

    def test_empty_cue_list(self):
        self.auto()
        self.scene(action="set_cues", cues=[])
        self.wait(20)
        self.assertFalse(self.store.state()["scene"]["auto"]["on"])
        with self.assertRaises(ValueError):
            self.auto()

    def test_interval_validation(self):
        for unit, interval in (("seconds", .5), ("seconds", 3601), ("seconds", True), ("seconds", None),
                               ("seconds", float("nan")), ("bars", 1.5), ("bars", 0), ("bars", 257),
                               ("beats", 4)):
            with self.assertRaises(ValueError, msg=(unit, interval)):
                self.auto(unit=unit, interval=interval)
        with self.assertRaises(ValueError):
            self.scene(action="auto", on="yes")
        self.assertFalse(self.store.state()["scene"]["auto"]["on"])

    def test_bars_wait_for_the_clock(self):
        state = self.auto(unit="bars", interval=2)
        self.assertTrue(state["waiting"])
        self.assertIsNone(self.wait(60))

    def test_bars_follow_the_musical_clock(self):
        self.store.tempo({"action": "configure", "tempo": {"enabled": True, "bpm": 120}})   # 2 s a bar
        self.auto(unit="bars", interval=2)
        seen = []
        for _ in range(100):               # 10 s in 0.1 s frames
            seen.append(self.wait(.1))
        changes = [(round((i + 1) * .1, 1), name) for i, name in enumerate(seen)
                   if i and name != seen[i - 1]]
        self.assertEqual(changes, [(4.0, "A"), (8.0, "B")])
        self.assertFalse(self.store.state()["scene"]["auto"]["waiting"])

    def test_a_launch_late_in_a_bar_waits_whole_bars(self):
        self.store.tempo({"action": "configure", "tempo": {"enabled": True, "bpm": 120}})
        self.wait(1.8)
        self.auto(unit="bars", interval=1)
        self.assertIsNone(self.wait(.25))          # the boundary 0.2 s later does not count
        self.assertEqual(self.wait(2.0), "A")


if __name__ == "__main__":
    unittest.main()
