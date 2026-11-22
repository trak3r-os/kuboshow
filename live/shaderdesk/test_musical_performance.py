import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from decks_texture import LiveDeck
from portable_show import _collect_clip_names
from show import Store


PAD = {"id": "intro", "name": "Intro", "clip": "intro.mp4", "beats": 16,
       "vin": .1, "vout": .9, "mode": "restart", "layer": None}


class MusicalPerformanceTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now, media=SimpleNamespace(resolve=lambda name: "/media/" + name))

    def configure(self, performance, **doc):
        self.store.configure({"duration": 60, "tempo": {"enabled": True, "bpm": 120},
                              "performance": performance, **doc})

    def queue(self, kind, payload, grid):
        return self.store.musical({"action": "queue", "kind": kind, "payload": payload, "grid": grid})

    def test_queue_meter_take_effect_and_clip(self):
        self.configure({"pads": [PAD], "meter": {"beats": 5, "unit": 8}})
        self.store.scene({"action": "save", "name": "Opening"})
        revision = self.store.scene({"action": "stage", "name": "Opening"})["scene"]["staged"]["revision"]
        self.now = .1
        self.assertEqual(self.queue("take", {"revision": revision}, "bar")["musical"]["pending"][0]["at"], 2.5)
        self.queue("clip", {"id": "intro"}, "bar")
        self.queue("effect", {"param": "bloom", "value": .8}, "bar")
        self.now = 1.24
        self.assertEqual(self.store.snapshot()["deckA"], "neon")
        self.now = 1.25
        snap = self.store.snapshot()
        self.assertEqual(snap["deckA"], "live")
        self.assertEqual(snap["_musical_clip"]["beat"], 0)
        self.assertEqual(snap["bloom"], .8)
        self.assertEqual(self.store.state()["scene"]["current"], "Opening")
        self.assertEqual(self.store.state()["musical"]["pending"], [])
        self.assertEqual(self.store.state()["tempo"]["bar"], 1)
        self.assertEqual(_collect_clip_names(self.store.state()["show"]), ["intro.mp4"])
        self.now = 1.4
        self.store.musical({"action": "stutter", "beats": .25})
        self.assertEqual(self.store.snapshot()["_musical_clip"]["stutter"]["beats"], .25)
        self.store.musical({"action": "stop_clip"})
        self.assertNotIn("_musical_clip", self.store.snapshot())

    def test_layer_controls_and_macro_use_the_existing_inputs(self):
        layers = [{"id": "dots", "name": "Dots", "source": "particles", "enabled": True,
                   "opacity": 1, "blend": "normal", "mask": None, "params": {}}]
        macros = [{"id": "hit", "name": "Hit", "targets": [
            {"param": "layers.dots.opacity", "low": 1, "high": 0},
            {"param": "hue", "low": 0, "high": 1}
        ]}]
        self.configure({"macros": macros}, layers=layers, bindings=[
            {"source": "midi.cc.1.1", "param": "macros.hit", "low": 0, "high": 1},
            {"source": "audio.bass", "param": "layers.dots.feedback", "low": 0, "high": 1},
        ])
        self.store.input({"source": "midi.cc.1.1", "value": .7})
        self.store.input({"source": "audio.bass", "value": .4})
        values = self.store.snapshot()
        self.assertAlmostEqual(values["_layers"][0]["opacity"], .3)
        self.assertEqual(values["hue"], .7)
        self.assertEqual(values["_layers"][0]["params"]["feedback"], .4)
        self.assertEqual(self.store.state()["activeLayers"], layers)

    def test_arrangement_reconstructs_a_seek_and_follows_midi(self):
        events = [{"id": "intro", "beat": 0, "effects": {"bloom": .2}},
                  {"id": "chorus", "beat": 8, "pad": "intro", "lyric": "Chorus",
                   "effects": {"feedback": .8}}]
        self.configure({"pads": [PAD], "events": events, "followMidi": True},
                       tempo={"enabled": True, "mode": "midi", "bpm": 120})
        self.assertEqual(self.store.snapshot()["bloom"], .2)
        self.now = .05
        self.store.midi_clock({"events": [{"kind": "position", "at": self.now, "port": "20:0", "value": 32}]})
        state = self.store.state()
        self.assertEqual(state["position"], 4)
        self.assertFalse(state["playing"])
        self.assertEqual(state["values"]["text"], "Chorus")
        self.assertEqual(state["values"]["feedback"], .8)
        self.assertEqual(self.store.snapshot()["_musical_clip"]["clip"], "intro.mp4")
        self.now = .1
        self.store.midi_clock({"events": [{"kind": "start", "at": self.now, "port": "20:0"}]})
        start = self.store.state()
        self.assertEqual(start["position"], 0)
        self.assertNotEqual(start["values"]["text"], "Chorus")
        self.assertEqual(start["values"]["feedback"], 0)
        self.assertNotIn("_musical_clip", self.store.snapshot())

    def test_loop_decoder_uses_beats_without_seeking_per_frame(self):
        deck = LiveDeck()
        deck._reiniciar_control()
        decoder = SimpleNamespace(duracion=8.0, fps=25, vivo=False, reposicionar=Mock())
        video = SimpleNamespace(dec=decoder, actualizar=Mock(), tiempo=0.0)
        pad = {**PAD, "revision": 1, "beat": 0, "stutter": None, "clockEnabled": True, "bpm": 120}
        ctx = SimpleNamespace(params={"_musical_clip": pad}, ahora=1.0)
        self.assertTrue(deck._play_musical(video, ctx))
        decoder.reposicionar.assert_called_once_with(.8, (.8, 7.2))
        pad.update(beat=8, bpm=90)
        deck._play_musical(video, ctx)
        decoder.reposicionar.assert_called_once()
        video.actualizar.assert_called_with(ctx.ahora, position=3.2)
        pad["stutter"] = {"start": 8, "beats": .5}
        deck._play_musical(video, ctx)
        self.assertEqual(decoder.reposicionar.call_count, 2)
        pad["beat"] = 9
        deck._play_musical(video, ctx)
        self.assertEqual(decoder.reposicionar.call_count, 2)


if __name__ == "__main__":
    unittest.main()
