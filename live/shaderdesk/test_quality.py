"""Gobernador de calidad con mediciones simuladas."""
import unittest

from model import validate
from quality import Governor, validate_quality
from show import Store


class GovernorTest(unittest.TestCase):
    def setUp(self):
        self.gov = Governor(window=5, lower_windows=2, raise_windows=3)
        self.now = 0.
        self.gov.record(self.now)

    def samples(self, number, period):
        for _ in range(number):
            self.now += period
            self.gov.record(self.now)

    def test_histeresis_y_modo_manual(self):
        self.gov.configure(validate_quality({"mode": "auto"}))
        self.samples(5, .060)
        self.assertEqual(self.gov.profile.scale, 1)
        self.samples(5, .060)
        self.assertLess(self.gov.profile.scale, 1)
        reduced = self.gov.profile.scale
        self.samples(5, .040)
        self.assertEqual(self.gov.profile.scale, reduced)
        self.samples(10, .040)
        self.assertEqual(self.gov.profile.scale, 1)
        self.gov.configure(validate_quality({"scale": .67, "msaa": 0, "textDepth": .5}))
        self.samples(25, .1)
        self.assertEqual(tuple(self.gov.profile), (.67, 0, .5))

    def test_mediciones_y_ventana_desde_el_segundo_frame(self):
        self.samples(5, .04)
        self.assertAlmostEqual(self.gov.stats["fps"], 25)
        self.assertAlmostEqual(self.gov.stats["ms"], 40)

    def test_documento_manual_y_rechazo_de_perfiles_no_validos(self):
        self.assertEqual(validate({})["quality"]["mode"], "manual")
        store = Store()
        store.quality({"mode": "manual", "scale": .5, "msaa": 0, "textDepth": .25})
        self.assertEqual(store.state()["show"]["quality"]["scale"], .5)
        for cfg in ({"scale": .01}, {"scale": True}, {"msaa": False}, {"msaa": 8}, {"textDepth": 0}):
            with self.subTest(cfg=cfg), self.assertRaises(ValueError):
                store.quality(cfg)
        self.assertEqual(store.state()["show"]["quality"]["msaa"], 0)
