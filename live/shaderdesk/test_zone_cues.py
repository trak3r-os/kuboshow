import tempfile
import unittest

from model import validate
from show import Store


def cue(ident, time):
    return {"id": ident, "name": ident.title(), "time": time}


def room(ident, start):
    return {"zones": [{
        "name": ident,
        "mode": "color",
        "points": [[.2, .2], [.8, .2], [.8, .8], [.2, .8]],
        "keys": [{"t": start - 1, "value": 0, "curve": "hold"},
                 {"t": start, "value": 1, "curve": "hold"}],
    }]}


class ProjectionCuesTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now)
        self.store.configure({
            "duration": 12,
            "outputs": [room("First projector", 2), room("Second projector", 2)],
            "projectionCues": [cue("middle", 6), cue("opening", 2), cue("ending", 9)],
        })

    def cue_command(self, action, **values):
        return self.store.zone_cue({"action": action, **values})

    def test_one_go_plays_all_outputs_and_arms_the_next_cue(self):
        self.assertEqual(self.store.state()["zoneCues"]["armed"], "opening")
        state = self.cue_command("go", id="opening")
        self.assertEqual(state["position"], 2)
        self.assertTrue(state["playing"])
        self.assertEqual(state["zoneCues"], {"armed": "middle", "last": "opening", "blocked": None, "holding": False})
        levels = [output["zones"][0]["level"] for output in self.store.snapshot()["outputs"]]
        self.assertEqual(levels, [1, 1])
        self.now += .5
        self.assertEqual(self.store.state()["position"], 2.5)
        self.assertEqual(self.cue_command("go", id="middle")["position"], 6)
        self.assertEqual(self.cue_command("go", id="ending")["zoneCues"]["armed"], None)

    def test_arm_does_not_seek_and_stale_go_cannot_skip_a_cue(self):
        undo_before = self.store.state()["history"]
        state = self.cue_command("arm", id="middle")
        self.assertEqual(state["position"], 0)
        self.assertFalse(state["playing"])
        with self.assertRaisesRegex(ValueError, "armed cue changed"):
            self.cue_command("go", id="opening")
        self.cue_command("go", id="middle")
        with self.assertRaisesRegex(ValueError, "armed cue changed"):
            self.cue_command("go", id="middle")
        state = self.store.state()
        self.assertEqual(state["zoneCues"]["armed"], "ending")
        self.assertEqual(state["history"], undo_before)

    def test_go_holds_before_the_next_gate_and_manual_play_can_pass_it(self):
        self.cue_command("go", id="opening")
        self.now = 5
        state = self.store.state()
        self.assertFalse(state["playing"])
        self.assertTrue(state["zoneCues"]["holding"])
        self.assertLess(state["position"], 6)
        self.assertAlmostEqual(state["position"], 6)
        self.store.transport({"action": "play"})
        self.now += 1
        self.assertAlmostEqual(self.store.state()["position"], 7)
        self.assertFalse(self.store.state()["zoneCues"]["holding"])

    def test_hold_can_be_disabled_and_last_go_never_wraps_while_it_is_enabled(self):
        state = self.cue_command("hold", enabled=False)
        self.assertIs(state["show"]["projectionCueHold"], False)
        self.cue_command("go", id="opening")
        self.now = 5
        self.assertEqual(self.store.state()["position"], 7)
        self.cue_command("hold", enabled=True)
        show = self.store.state()["show"]
        self.store.configure({**show, "loop": True})
        self.cue_command("arm", id="ending")
        self.cue_command("go", id="ending")
        self.now += 4
        state = self.store.state()
        self.assertFalse(state["playing"])
        self.assertAlmostEqual(state["position"], 12)
        self.assertLess(state["position"], 12)

    def test_edit_at_playhead_remove_and_undo(self):
        self.store.transport({"action": "seek", "position": 4.25})
        state = self.cue_command("add", name="  Stage reveal  ")
        added = state["show"]["projectionCues"][1]
        self.assertEqual((added["name"], added["time"]), ("Stage reveal", 4.25))
        self.cue_command("arm", id=added["id"])
        edited = self.cue_command("edit", id=added["id"], time=5)["show"]["projectionCues"][1]
        self.assertEqual((edited["id"], edited["time"]), (added["id"], 5))
        removed = self.cue_command("remove", id=added["id"])
        self.assertEqual(removed["zoneCues"]["armed"], "middle")
        restored = self.store.history({"action": "undo"})
        self.assertEqual(restored["show"]["projectionCues"][1], edited)

    def test_projection_cues_persist_and_rearm_when_a_project_is_loaded(self):
        with tempfile.TemporaryDirectory() as directory:
            store = Store(data=directory, clock=lambda: self.now)
            store.configure({"duration": 12, "projectionCues": [cue("last", 10), cue("first", .5)]})
            store.zone_cue({"action": "go", "id": "first"})
            store.project({"action": "save", "name": "stage"})
            receipt = Store(data=directory).project({"action": "load", "name": "stage"})
            self.assertEqual(receipt["show"]["projectionCues"], [cue("first", .5), cue("last", 10)])
            self.assertEqual(receipt["zoneCues"]["armed"], "first")
            self.assertIsNone(receipt["zoneCues"]["last"])

    def test_legacy_shows_and_invalid_cues(self):
        self.assertNotIn("projectionCues", validate({}))
        for invalid in ([cue("at-end", 12)], [cue("infinity", float("inf"))], [cue("bool", True)],
                        [cue("same", 1), cue("same", 2)], [{"id": "bad", "name": "", "time": 1}]):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                validate({"duration": 12, "projectionCues": invalid})
        with self.assertRaises(ValueError):
            self.cue_command("go", id=[])
        with self.assertRaisesRegex(ValueError, "Invalid projection cue command"):
            self.store.zone_cue({"action": []})

    def test_locked_external_timecode_blocks_go(self):
        self.store.configure({
            "duration": 12,
            "tempo": {"timecode": {"enabled": True}},
            "projectionCues": [cue("opening", 2)],
        })
        self.store.timecode({"seconds": 1.25, "running": False})
        with self.assertRaisesRegex(ValueError, "external timecode"):
            self.cue_command("go", id="opening")
        self.assertEqual(self.store.state()["position"], 1.25)
        self.now += 3
        self.assertTrue(self.cue_command("go", id="opening")["playing"])


if __name__ == "__main__":
    unittest.main()
