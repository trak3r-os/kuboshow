"""Quality governor with simulated measurements."""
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

    def test_no_oscila_con_un_shader_que_solo_cumple_en_baja_resolucion(self):
        """Measured on the Pi with truchet_trip: at 1.0 gives 20 fps and at 0.85 is limited to 25; without fallback it went up and down every ~8 s."""
        self.gov.configure(validate_quality({"mode": "auto"}))
        cambios, esperas, anterior = [], [], self.gov.profile
        for ventana in range(400):
            self.samples(5, .050 if self.gov.profile.scale == 1 else .040)
            if self.gov.profile != anterior:
                cambios.append((ventana, self.gov.profile.scale)); anterior = self.gov.profile
        subidas = [v for v, escala in cambios if escala == 1]
        esperas = [b - a for a, b in zip(subidas, subidas[1:])]
        self.assertGreater(len(subidas), 2)
        self.assertEqual(esperas, sorted(esperas))
        self.assertGreater(esperas[-1], 4 * esperas[0])
        self.assertLessEqual(len(cambios), 24)  # without backtracking would be ~160

    def test_el_retroceso_se_olvida_tras_estabilizarse(self):
        self.gov.configure(validate_quality({"mode": "auto"}))
        for _ in range(30):  # rises, fails and falls several times: the backtracking grows
            self.samples(5, .050 if self.gov.profile.scale == 1 else .040)
        self.assertGreater(self.gov._raise_need, self.gov.raise_windows)
        self.samples(5 * 200, .040)  # light load: stays up for a long time
        self.assertEqual(self.gov.profile.scale, 1)
        self.assertEqual(self.gov._raise_need, self.gov.raise_windows)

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
