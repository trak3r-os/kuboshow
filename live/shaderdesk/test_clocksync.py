"""Contract of clocksync.py (IMPROVEMENTS 2.8, synchronization between several Pis). Tests written before the code.

Design: the slave sends a ping to the master and records four instants, all in seconds:
    t1 = its local clock when sending        t2 = master's clock when receiving
    t3 = master's clock when responding  t4 = its local clock when receiving the response
    sample offset = ((t2 - t1) + (t3 - t4)) / 2     (master - local)
    sample rtt    = (t4 - t1) - (t3 - t2)
ClockSync stores the last `window` samples, discards those with high RTT (the asymmetry of the
network is the dominant error: the offset error is bounded by rtt/2) and estimates the offset
and relative drift of both clocks with the samples of lower RTT. Only stdlib.

API fixed by these tests:
    ClockSync(window=16, max_age=30.0)
    .add_sample(t1, t2, t3, t4)   -> bool   (False if the sample is discarded as invalid)
    .offset(local_t=None)         -> float | None   offset to local_t (by default the last accepted sample
                                                    corrected by drift; None without samples
    .rtt()                        -> float | None   smallest RTT of the window
    .drift_ppm()                  -> float          0.0 with fewer than 4 useful samples
    .to_leader(local_t)           -> float | None   local_t + offset(local_t)
    .quality()                    -> dict           {"samples": n, "rtt": ..., "error_bound": rtt/2}
    .reset()
"""
import importlib.util
import random
import unittest

HAY_MODULO = importlib.util.find_spec("clocksync") is not None
if HAY_MODULO:
    from clocksync import ClockSync


class Red:
    """Two clocks with known offset and drift and a network with asymmetric delay and jitter."""

    def __init__(self, offset=5.0, drift_ppm=0.0, ida=0.002, vuelta=0.002, jitter=0.0, seed=1):
        self.offset, self.drift, self.ida, self.vuelta, self.jitter = offset, drift_ppm * 1e-6, ida, vuelta, jitter
        self.rng = random.Random(seed)

    def maestro(self, local_t):
        """Master clock at local_t instant (derives from the local clock)."""
        return local_t * (1 + self.drift) + self.offset

    def ping(self, local_t, ida=None, vuelta=None, proceso=0.0002):
        ida = self.ida + abs(self.rng.gauss(0, self.jitter)) if ida is None else ida
        vuelta = self.vuelta + abs(self.rng.gauss(0, self.jitter)) if vuelta is None else vuelta
        t1 = local_t
        t2 = self.maestro(t1 + ida)
        t3 = t2 + proceso
        t4 = t1 + ida + proceso + vuelta
        return t1, t2, t3, t4


@unittest.skipUnless(HAY_MODULO, "pending: clocksync.py does not exist yet (contract in this file)")
class ClockSyncTest(unittest.TestCase):
    def llena(self, red, n=20, paso=0.1, t0=100.0, **kw):
        cs = ClockSync(**kw)
        for i in range(n):
            self.assertTrue(cs.add_sample(*red.ping(t0 + i * paso)))
        return cs

    def test_sin_muestras(self):
        cs = ClockSync()
        self.assertIsNone(cs.offset())
        self.assertIsNone(cs.rtt())
        self.assertIsNone(cs.to_leader(10.0))
        self.assertEqual(cs.drift_ppm(), 0.0)
        self.assertEqual(cs.quality()["samples"], 0)

    def test_red_simetrica_da_el_offset_exacto(self):
        cs = self.llena(Red(offset=5.0))
        self.assertAlmostEqual(cs.offset(), 5.0, places=6)
        self.assertAlmostEqual(cs.rtt(), 0.004, places=6)

    def test_offset_negativo_y_grande(self):
        for off in (-3600.5, 1e6):
            cs = self.llena(Red(offset=off))
            self.assertAlmostEqual(cs.offset(), off, places=5)

    def test_con_asimetria_el_error_esta_acotado_por_medio_rtt(self):
        red = Red(offset=2.0, ida=0.010, vuelta=0.002)
        cs = self.llena(red)
        self.assertLessEqual(abs(cs.offset() - 2.0), cs.rtt() / 2 + 1e-9)
        self.assertAlmostEqual(cs.quality()["error_bound"], cs.rtt() / 2, places=9)

    def test_con_jitter_se_queda_con_las_muestras_de_menor_rtt(self):
        red = Red(offset=1.0, jitter=0.020, seed=7)
        cs = self.llena(red, n=64, window=64)
        self.assertLess(abs(cs.offset() - 1.0), 0.006)

    def test_un_pico_de_latencia_no_mueve_el_offset(self):
        red = Red(offset=1.0)
        cs = self.llena(red, n=15)
        antes = cs.offset()
        cs.add_sample(*red.ping(110.0, ida=0.5, vuelta=0.001))   # an asymmetrical sample
        self.assertAlmostEqual(cs.offset(), antes, places=4)

    def test_estima_la_deriva(self):
        red = Red(offset=0.0, drift_ppm=100.0)
        cs = ClockSync(window=64, max_age=1e9)
        for i in range(60):
            cs.add_sample(*red.ping(1000.0 + i * 1.0))
        self.assertAlmostEqual(cs.drift_ppm(), 100.0, delta=5.0)

    def test_offset_se_extrapola_con_la_deriva(self):
        red = Red(offset=3.0, drift_ppm=200.0)
        cs = ClockSync(window=64, max_age=1e9)
        for i in range(60):
            cs.add_sample(*red.ping(500.0 + i * 0.5))
        t = 500.0 + 29.5 + 10.0        # 10 s after the last sample
        real = red.maestro(t) - t
        self.assertAlmostEqual(cs.offset(t), real, delta=0.0005)
        self.assertAlmostEqual(cs.to_leader(t), red.maestro(t), delta=0.0005)

    def test_menos_de_cuatro_muestras_no_estima_deriva(self):
        red = Red(offset=1.0, drift_ppm=500.0)
        cs = ClockSync()
        for i in range(3):
            cs.add_sample(*red.ping(10.0 + i))
        self.assertEqual(cs.drift_ppm(), 0.0)
        self.assertIsNotNone(cs.offset())

    def test_rechaza_muestras_invalidas(self):
        cs = ClockSync()
        malas = [
            (1.0, 2.0, 2.0, 0.5),                       # t4 < t1
            (1.0, 2.0, 1.5, 3.0),                       # t3 < t2
            (1.0, 2.0, 2.1, 1.0 + 0.05 - 0.2),          # rtt negativo
            (float("nan"), 2.0, 2.1, 3.0),
            (1.0, float("inf"), 2.1, 3.0),
            (1.0, 2.0, 2.1, None),
            ("1", 2.0, 2.1, 3.0),
            (True, 2.0, 2.1, 3.0),
            (1.0, 2.0, 2.1, 1e12),                      # rtt absurdo (> 10 s)
        ]
        for m in malas:
            with self.subTest(m=m):
                self.assertFalse(cs.add_sample(*m))
        self.assertIsNone(cs.offset())
        self.assertEqual(cs.quality()["samples"], 0)

    def test_la_ventana_no_crece_sin_fin(self):
        red = Red()
        cs = ClockSync(window=8)
        for i in range(500):
            cs.add_sample(*red.ping(i * 0.1))
        self.assertLessEqual(cs.quality()["samples"], 8)

    def test_las_muestras_viejas_caducan(self):
        red = Red(offset=1.0)
        cs = ClockSync(window=64, max_age=5.0)
        for i in range(20):
            cs.add_sample(*red.ping(100.0 + i * 0.1))
        red.offset = 9.0                                  # the master reset its clock
        for i in range(20):
            cs.add_sample(*red.ping(200.0 + i * 0.1))
        self.assertAlmostEqual(cs.offset(), 9.0, places=4)

    def test_reset(self):
        cs = self.llena(Red())
        cs.reset()
        self.assertIsNone(cs.offset())
        self.assertEqual(cs.quality()["samples"], 0)

    def test_sin_dependencias_pesadas(self):
        import sys
        fuente = open(sys.modules["clocksync"].__file__, encoding="utf-8").read()
        self.assertNotIn("import numpy", fuente)


if __name__ == "__main__":
    unittest.main()
