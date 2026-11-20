import unittest
from triggers import Triggers


def mk(rules):
    clock = [0.0]
    got = []
    tr = Triggers(apply=got.append, clock=lambda: clock[0])
    tr.configure(rules)
    return tr, got, clock


def rule(**kw):
    r = {"id": "r1", "source": "midi.note.1.36",
         "cond": {"type": "rise", "level": 0.5},
         "action": {"type": "set", "param": "level", "value": 0.9}}
    r.update(kw)
    return r


class TestTriggers(unittest.TestCase):
    def test_rise_fires_once_per_crossing(self):
        tr, got, _ = mk([rule()])
        self.assertEqual(tr.feed("midi.note.1.36", 0.2), [])
        self.assertEqual(len(tr.feed("midi.note.1.36", 0.8)), 1)
        self.assertEqual(tr.feed("midi.note.1.36", 0.9), [])
        tr.feed("midi.note.1.36", 0.1)
        self.assertEqual(len(tr.feed("midi.note.1.36", 0.7)), 1)
        self.assertEqual(len(got), 2)
        self.assertEqual(got[0]["type"], "set")
        self.assertEqual(got[0]["param"], "level")
        self.assertEqual(got[0]["rule"], "r1")

    def test_fall(self):
        tr, got, _ = mk([rule(cond={"type": "fall", "level": 0.5})])
        tr.feed("midi.note.1.36", 0.9)
        self.assertEqual(got, [])
        self.assertEqual(len(tr.feed("midi.note.1.36", 0.2)), 1)

    def test_above_with_cooldown(self):
        tr, got, clock = mk([rule(cond={"type": "above", "level": 0.5}, cooldown=1.0)])
        self.assertEqual(len(tr.feed("midi.note.1.36", 0.8)), 1)
        clock[0] = 0.5
        self.assertEqual(tr.feed("midi.note.1.36", 0.8), [])
        clock[0] = 1.2
        self.assertEqual(len(tr.feed("midi.note.1.36", 0.8)), 1)
        self.assertEqual(len(got), 2)

    def test_below(self):
        tr, got, _ = mk([rule(cond={"type": "below", "level": 0.3})])
        self.assertEqual(len(tr.feed("midi.note.1.36", 0.1)), 1)
        self.assertEqual(tr.feed("midi.note.1.36", 0.6), [])

    def test_every_n_beats(self):
        tr, got, _ = mk([rule(source="audio.beat", cond={"type": "every", "n": 4})])
        fired = []
        for i in range(8):
            fired.append(len(tr.feed("audio.beat", 1.0)))
            tr.feed("audio.beat", 0.0)
        self.assertEqual(fired, [0, 0, 0, 1, 0, 0, 0, 1])

    def test_disabled_and_other_source(self):
        tr, got, _ = mk([rule(enabled=False)])
        self.assertEqual(tr.feed("midi.note.1.36", 0.9), [])
        tr, got, _ = mk([rule()])
        self.assertEqual(tr.feed("midi.note.1.99", 0.9), [])
        self.assertEqual(got, [])

    def test_duration_reverts_on_tick(self):
        tr, got, clock = mk([rule(duration=2.0)])
        tr.feed("midi.note.1.36", 0.9)
        clock[0] = 1.0
        self.assertEqual(tr.tick(), [])
        clock[0] = 2.1
        out = tr.tick()
        self.assertEqual(len(out), 1)
        self.assertEqual(out[0]["type"], "revert")
        self.assertEqual(out[0]["rule"], "r1")
        self.assertEqual(got[-1]["type"], "revert")
        self.assertEqual(tr.tick(), [])

    def test_rules_normalized_and_state(self):
        tr, _, _ = mk([rule()])
        r = tr.rules()[0]
        self.assertTrue(r["enabled"])
        self.assertEqual(r["cooldown"], 0.0)
        self.assertEqual(r["duration"], 0.0)
        tr.feed("midi.note.1.36", 0.9)
        st = {s["id"]: s for s in tr.state()}
        self.assertEqual(st["r1"]["count"], 1)

    def test_valid_action_types(self):
        acts = [{"type": "shader", "id": "neon"},
                {"type": "layer", "layer": "deckB", "show": True},
                {"type": "object", "name": "cube"},
                {"type": "image", "name": "logo"},
                {"type": "text", "value": "HOLA"}]
        tr, got, _ = mk([rule(id="a%d" % i, action=a) for i, a in enumerate(acts)])
        out = tr.feed("midi.note.1.36", 0.9)
        self.assertEqual([o["type"] for o in out], ["shader", "layer", "object", "image", "text"])

    def test_validation_errors(self):
        bad = [
            rule(cond={"type": "nope"}),
            rule(cond={"type": "rise", "level": 2}),
            rule(cond={"type": "every", "n": 0}),
            rule(source="a b"),
            rule(action={"type": "set", "param": "noexiste", "value": 1}),
            rule(action={"type": "set", "param": "level", "value": 99999}),
            rule(action={"type": "wat"}),
            rule(cooldown=-1),
            rule(duration=1000),
        ]
        for b in bad:
            with self.assertRaises(ValueError, msg=str(b)):
                Triggers(apply=lambda a: None).configure([b])
        with self.assertRaises(ValueError):
            Triggers(apply=lambda a: None).configure([rule(), rule()])
        with self.assertRaises(ValueError):
            Triggers(apply=lambda a: None).configure([rule(id="r%d" % i) for i in range(65)])
        with self.assertRaises(ValueError):
            Triggers(apply=lambda a: None).configure("no es lista")


if __name__ == "__main__":
    unittest.main()
