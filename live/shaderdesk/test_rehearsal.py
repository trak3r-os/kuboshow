import unittest

from effects import active
from instant import HIT_VALUES
from post_gl import KEPT
from rehearsal import EVERY, Rehearsal, wanted
from show import Store


class Output:
    variant = False


class RehearsalTest(unittest.TestCase):
    def setUp(self):
        self.output, self.rehearsal, self.drawn = Output(), Rehearsal(), []
        self.picture = {"_look": True, "_hits": False, "blackout": False}

    def run_frame(self, frame, **changes):
        self.drawn.clear()
        self.rehearsal.run(self.output, {**self.picture, **changes}, frame, lambda s: self.drawn.append(active(s)))
        return list(self.drawn)

    def test_every_hit_is_ready_after_the_first_frame_with_and_without_music(self):
        drawn = self.run_frame(0)
        for values in HIT_VALUES.values():
            for fringe in (0.0, 0.3):
                self.assertIn(active({"aberration": fringe, **values}), drawn)
        self.assertEqual(len(drawn), len(set(drawn)))
        self.assertLess(2 * len(drawn), KEPT)       # two kinds of output fit without throwing any away
        self.assertEqual([self.run_frame(n) for n in range(1, 50)], [[]] * 49)

    def test_another_kind_of_output_is_rehearsed_one_at_a_time(self):
        total = len(self.run_frame(0)) - 1
        self.output.variant = "zones"
        counts = [len(self.run_frame(n)) for n in range(1, EVERY * (total + 2))]
        self.assertEqual((sum(counts), max(counts)), (total, 1))

    def test_it_waits_while_the_picture_is_busy_or_nobody_plays_looks(self):
        self.assertEqual(self.run_frame(0, blackout=True), [])
        self.run_frame(1)
        self.output.variant = "zones"
        for busy in ({"_hits": True}, {"blackout": True}, {"_look": False}, {"sceneTransition": {}}):
            self.assertEqual(self.run_frame(500, **busy), [])
        self.assertEqual(len(self.run_frame(500)), 1)

    def test_the_snapshot_of_the_show_says_when(self):
        store = Store()
        self.assertFalse({"_look", "_hits"} & set(store.snapshot()))
        store.play({"action": "look", "id": "party_1"})
        store.play({"action": "hit", "id": "flash", "on": True})
        self.assertEqual([store.snapshot()[key] for key in ("_look", "_hits")], [True, True])
        self.assertEqual(len(wanted(store.snapshot())), 2 * len(HIT_VALUES) - 1)


if __name__ == "__main__":
    unittest.main()
