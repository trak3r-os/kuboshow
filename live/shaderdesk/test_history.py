"""Undoable editing, coalescence, and blackout priority."""
import unittest

from show import Store


class HistoryTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.
        self.store = Store(clock=lambda: self.now)

    def test_fader_agrupado_y_blackout_no_se_deshace(self):
        self.store.update({"hue": .6})
        self.now += .1
        self.store.update({"hue": .7})
        self.store.update({"blackout": True})
        self.assertEqual(self.store.history({"action": "undo"})["values"]["hue"], .5)
        self.assertTrue(self.store.snapshot()["blackout"])
        self.assertEqual(self.store.history({"action": "redo"})["values"]["hue"], .7)

    def test_a_drag_is_one_step_however_long_it_takes(self):
        zone = {"name": "Door", "mode": "color", "points": [[.1, .1], [.5, .1], [.5, .5], [.1, .5]]}

        def move(x, **extra):
            points = [[a + x, b] for a, b in zone["points"]]
            self.now += 2
            return self.store.output({"action": "set", "index": 0, "patch": {"zones": [{**zone, "points": points}]}, **extra})

        def left():
            return self.store.state()["show"]["outputs"][0]["zones"][0]["points"][0][0]

        move(0)
        for x in (.1, .2, .3):
            move(x, gesture="a")
        move(.4, gesture="b")
        for expected in (.4, .1):
            self.store.history({"action": "undo"})
            self.assertAlmostEqual(left(), expected)

    def test_escenas_triggers_y_shader_en_historial(self):
        self.store.scene({"action": "save", "name": "A"})
        self.store.set_shader("cristal_de_fase")
        self.store.set_triggers([{
            "id": "a", "source": "audio.beat", "cond": {"type": "rise"},
            "action": {"type": "scene", "name": "A"},
        }])
        self.assertEqual(self.store.history({"action": "undo"})["show"]["triggers"], [])
        self.assertEqual(self.store.history({"action": "undo"})["shader"], "neon")
        self.assertEqual(self.store.history({"action": "undo"})["show"]["scenes"], [])
        self.assertEqual(len(self.store.history({"action": "redo"})["show"]["scenes"]), 1)
        self.store.update({"hue": .9})
        self.assertFalse(self.store.state()["history"]["redo"])

    def test_sin_ediciones_invalidas_o_por_entradas_en_historial(self):
        self.store.update({"blackout": True})
        self.store.input({"source": "audio.beat", "value": 1})
        with self.assertRaises(ValueError):
            self.store.update({"hue": "fallo"})
        self.assertEqual(self.store.state()["history"], {"undo": False, "redo": False})
