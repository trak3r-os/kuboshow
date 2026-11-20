"""Reloj musical, modulaciones y disparadores cuantizados con reloj simulado."""
import unittest

from model import validate
from show import Store
from tempo import Tempo, validate_tempo


class TempoTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.store = Store(clock=lambda: self.now)

    def tempo(self, **values):
        self.store.tempo({"action": "configure", "tempo": {"enabled": True, **values}})

    def test_compatibilidad_defaults_y_validacion(self):
        self.assertFalse(validate({})["tempo"]["enabled"])
        for raw in ({"bpm": True}, {"bpm": 500}, {"lfos": [{"id": 1, "wave": "otra", "beats": 1}]},
                    {"lfos": [{"id": 2, "wave": "ramp", "beats": float("nan")}]}, {"enabled": 1}):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_tempo(raw)
        self.assertEqual(self.store.state()["inputs"], {})

    def test_tap_y_audio_cambio_de_tempo(self):
        self.store.tempo({"action": "tap"})
        for t in (.6, 1.2, 1.8):
            self.now = t
            self.store.tempo({"action": "tap"})
        self.assertAlmostEqual(self.store.state()["tempo"]["bpm"], 100)
        self.tempo(bpm=112, mode="audio")
        self.store.input({"source": "audio.bpm", "value": .5})
        self.assertEqual(self.store.state()["tempo"]["bpm"], 120)
        self.now += 3
        self.assertEqual(self.store.state()["tempo"]["bpm"], 112)

    def test_lfo_vinculado_y_enumeraciones(self):
        self.tempo(lfos=[{"id": 1, "wave": "ramp", "beats": 1}])
        doc = self.store.state()["show"]
        doc["bindings"] = [
            {"source": "lfo.1", "param": "hue", "low": 0, "high": 1},
            {"source": "clock.bar", "param": "deckA", "low": "neon", "high": "grid"},
        ]
        self.store.configure(doc)
        self.now = .125
        self.assertAlmostEqual(self.store.snapshot()["hue"], .25)
        self.now = 2.0
        self.assertEqual(self.store.snapshot()["deckA"], "grid")
        self.now += .1
        self.assertEqual(self.store.snapshot()["deckA"], "neon")

    def test_las_cuatro_formas_son_deterministas(self):
        oscillator = Tempo(lambda: self.now)
        config = validate_tempo({"enabled": True, "lfos": [
            {"id": i + 1, "wave": w, "beats": 1}
            for i, w in enumerate(("sine", "triangle", "ramp", "random"))
        ]})
        oscillator.configure(config)
        self.now = .125
        _, _, sources = oscillator.advance()
        self.assertAlmostEqual(sources["lfo.1"], 1)
        self.assertAlmostEqual(sources["lfo.2"], .5)
        self.assertAlmostEqual(sources["lfo.3"], .25)
        held = sources["lfo.4"]
        self.now = .2
        self.assertEqual(oscillator.advance()[2]["lfo.4"], held)
        self.now = .5
        self.assertNotEqual(oscillator.advance()[2]["lfo.4"], held)

    def test_cuantizado_espera_pulso_y_mide_duracion_desde_disparo(self):
        self.tempo()
        self.store.set_triggers([{
            "id": "golpe", "source": "midi.note.1.36", "cond": {"type": "rise"},
            "action": {"type": "set", "param": "level", "value": 1},
            "quantize": "beat", "duration": .2,
        }])
        self.now = .1
        self.store.input({"source": "midi.note.1.36", "value": 1})
        self.assertEqual(self.store.snapshot()["level"], .7)
        self.now = .49
        self.assertEqual(self.store.snapshot()["level"], .7)
        self.now = .5
        self.assertEqual(self.store.snapshot()["level"], 1)
        self.assertEqual(self.store.state()["triggerState"][0]["count"], 1)
        self.now = .71
        self.assertEqual(self.store.snapshot()["level"], .7)


if __name__ == "__main__":
    unittest.main()
