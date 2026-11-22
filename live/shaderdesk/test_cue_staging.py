import unittest
from show import Store


class TestCueStaging(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now)
        self.store.scene({"action": "save", "name": "A", "fade": 0})
        self.store.scene({"action": "save", "name": "B", "fade": 2})
        self.store.scene({"action": "set_cues", "cues": ["A", "B", "B"]})
        self.store.scene({"action": "launch", "index": 0})

    def test_stage_invariance(self):
        status_before = self.store.state()
        snapshot_before = self.store.snapshot()

        resp = self.store.scene({"action": "stage", "index": 2})
        staged = resp["scene"]["staged"]
        self.assertEqual(staged, {"name": "B", "cue": 2, "shader": "neon", "fade": 2.0, "revision": 1})

        status_after = self.store.state()
        snapshot_after = self.store.snapshot()

        self.assertEqual(status_after["show"], status_before["show"])
        self.assertEqual(status_after["shader"], status_before["shader"])
        self.assertEqual(status_after["scene"]["current"], status_before["scene"]["current"])

        self.assertEqual(snapshot_after, snapshot_before)

    def test_stale_revision_rejection(self):
        resp1 = self.store.scene({"action": "stage", "index": 2})
        rev1 = resp1["scene"]["staged"]["revision"]

        resp2 = self.store.scene({"action": "stage", "index": 2})
        rev2 = resp2["scene"]["staged"]["revision"]
        self.assertGreater(rev2, rev1)

        with self.assertRaises(ValueError):
            self.store.scene({"action": "take", "revision": rev1})

        with self.assertRaises(ValueError):
            self.store.scene({"action": "clear_stage", "revision": rev1})

        with self.assertRaises(ValueError):
            self.store.scene({"action": "take"})

        with self.assertRaises(ValueError):
            self.store.scene({"action": "take", "revision": True})

        state = self.store.state()
        self.assertEqual(state["scene"]["staged"]["revision"], rev2)
        self.assertEqual(state["scene"]["cue"], 0)

    def test_correct_take_and_blackout(self):
        self.store.update({"blackout": True})

        resp = self.store.scene({"action": "stage", "index": 2})
        staged = resp["scene"]["staged"]
        rev = staged["revision"]

        history_len_before = len(self.store._history._undo)

        self.store.scene({"action": "take", "revision": rev})

        snapshot = self.store.snapshot()
        self.assertEqual(snapshot["sceneTransition"]["progress"], 0)

        status = self.store.state()
        self.assertTrue(status["values"]["blackout"])
        self.assertIsNone(status["scene"]["staged"])
        self.assertEqual(status["scene"]["cue"], 2)
        self.assertEqual(status["scene"]["current"], "B")

        history_len_after = len(self.store._history._undo)
        self.assertEqual(history_len_before, history_len_after)

    def test_clear_and_project_reload(self):
        resp = self.store.scene({"action": "stage", "index": 2})
        rev = resp["scene"]["staged"]["revision"]

        self.store.scene({"action": "clear_stage", "revision": rev})
        status = self.store.state()
        self.assertIsNone(status["scene"]["staged"])

        self.store.project({"action": "save", "name": "Test"})

        resp2 = self.store.scene({"action": "stage", "index": 1})
        rev2 = resp2["scene"]["staged"]["revision"]

        self.store.project({"action": "load", "name": "Test"})

        status_after_load = self.store.state()
        self.assertIsNone(status_after_load["scene"]["staged"])
        self.assertNotIn("staged", status_after_load["show"])

        resp3 = self.store.scene({"action": "stage", "index": 0})
        rev3 = resp3["scene"]["staged"]["revision"]
        self.assertGreater(rev3, rev2)


if __name__ == "__main__":
    unittest.main()
