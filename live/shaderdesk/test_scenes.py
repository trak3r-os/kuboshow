"""Persistent scenes, cues and MIDI triggering."""
import tempfile
import unittest

from model import validate
from show import Store


class SceneTest(unittest.TestCase):
    def setUp(self):
        self.now = 1.0
        self.store = Store(clock=lambda: self.now)

    def escena(self, **cmd):
        return self.store.scene(cmd)

    def guardar(self, name, fade=0):
        return self.escena(action="save", name=name, fade=fade)

    def test_guarda_valores_efectivos_y_shader_con_blackout_independiente(self):
        a = dict(deckA="object", deckB="texture", model="icosphere", image="circuitos",
                 text="Hello", mix=.7, hue=.8)
        self.store.update(a)
        self.store.set_shader("eco_cromatico")
        self.guardar("Input")
        self.store.update({"deckA": "neon", "text": "Other", "mix": .1, "blackout": True})
        self.store.set_shader("neon")
        self.escena(action="launch", name="Input")
        snap = self.store.snapshot()
        self.assertEqual({k: snap[k] for k in a}, a)
        self.assertEqual(snap["shader"], "eco_cromatico")
        self.assertTrue(snap["blackout"])
        self.assertNotIn("blackout", self.store.state()["show"]["scenes"][0]["base"])

    def test_cues_ordenados_y_repetidos_persisten(self):
        with tempfile.TemporaryDirectory() as data:
            self.store = Store(data=data)
            self.guardar("A")
            self.guardar("B")
            self.escena(action="set_cues", cues=["B", "A", "B"])
            self.store.project({"action": "save", "name": "Test"})
            self.store = Store(data=data)
            self.store.project({"action": "load", "name": "Test"})
            self.assertEqual(self.store.state()["show"]["cues"], ["B", "A", "B"])
            for index in (0, 1, 2, 2):
                self.assertEqual(self.escena(action="next")["scene"]["cue"], index)
            self.assertEqual(self.escena(action="previous")["scene"]["current"], "A")
            self.escena(action="delete", name="A")
            self.assertEqual(self.store.state()["show"]["cues"], ["B", "B"])

    def test_fundido_monotono_y_renovacion(self):
        self.store.update({"hue": .1})
        self.guardar("A")
        self.store.update({"hue": .9})
        self.guardar("B", fade=2)
        self.escena(action="launch", name="A")
        self.escena(action="launch", name="B")
        first = self.store.snapshot()["sceneTransition"]
        self.assertEqual(first["from"]["hue"], .1)
        self.assertEqual(first["progress"], 0)
        self.now += 1
        self.assertEqual(self.store.snapshot()["sceneTransition"]["progress"], .5)
        self.now += 1
        self.assertNotIn("sceneTransition", self.store.snapshot())

    def test_pad_midi_lanza_escena(self):
        self.store.update({"text": "MIDI input"})
        self.guardar("MIDI")
        self.store.update({"text": "Other"})
        self.store.set_triggers([{
            "id": "cue", "source": "midi.note.1.36", "cond": {"type": "rise"},
            "action": {"type": "scene", "name": "MIDI"},
        }])
        self.store.input({"source": "midi.note.1.36", "value": 1})
        self.assertEqual(self.store.snapshot()["text"], "MIDI input")
        self.assertEqual(self.store.state()["scene"]["current"], "MIDI")

    def test_validacion_atomica_y_compatibilidad(self):
        self.assertEqual(validate({})["scenes"], [])
        self.assertEqual(validate({})["cues"], [])
        self.guardar("A")
        for cmd in (
            {"action": "save", "name": "", "fade": 0},
            {"action": "save", "name": "B", "fade": float("nan")},
            {"action": "set_cues", "cues": ["no_existe"]},
            {"action": "launch", "name": "no_existe"},
        ):
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                self.store.scene(cmd)
        self.assertEqual(self.store.state()["show"]["cues"], ["A"])


class SceneRenameDuplicateTest(unittest.TestCase):
    def setUp(self):
        self.store = Store(clock=lambda: 1.0)
        for name in ("A", "B"):
            self.store.scene({"action": "save", "name": name, "fade": 2})

    def test_duplicate_copies_look_and_appends_cue(self):
        self.store.scene({"action": "duplicate", "name": "A", "new_name": "A copy"})
        show = self.store.state()["show"]
        self.assertEqual(show["cues"], ["A", "A copy", "B"])        # right after the original
        self.assertEqual([s["name"] for s in show["scenes"]][:2], ["A", "A copy"])
        copy_ = next(s for s in show["scenes"] if s["name"] == "A copy")
        original = next(s for s in show["scenes"] if s["name"] == "A")
        self.assertEqual({**copy_, "name": "A"}, original)

    def test_rename_updates_cues_current_and_references(self):
        self.store.scene({"action": "launch", "name": "A"})
        self.store.set_triggers([{"id": "t1", "name": "go", "source": "audio.beat", "cond": {"type": "rise", "level": 0.5}, "action": {"type": "scene", "name": "A"}}])
        self.store.scene({"action": "rename", "name": "A", "new_name": "Intro"})
        state = self.store.state()
        self.assertEqual(state["show"]["cues"], ["Intro", "B"])
        self.assertEqual(state["scene"]["current"], "Intro")
        self.assertEqual(state["scene"]["cue"], 0)
        self.assertEqual(state["show"]["triggers"][0]["action"]["name"], "Intro")

    def test_rename_and_duplicate_reject_bad_names(self):
        for cmd in (
            {"action": "rename", "name": "A", "new_name": "B"},
            {"action": "rename", "name": "missing", "new_name": "C"},
            {"action": "duplicate", "name": "A", "new_name": "B"},
            {"action": "duplicate", "name": "A", "new_name": ""},
        ):
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                self.store.scene(cmd)
        self.assertEqual(self.store.state()["show"]["cues"], ["A", "B"])
