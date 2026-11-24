import math
import unittest

import recorder


def rampa(rec, param, n=101, t0=0.0, t1=10.0, v0=0.0, v1=1.0):
    for i in range(n):
        f = i / (n - 1)
        rec.capture(t0 + (t1 - t0) * f, param, v0 + (v1 - v0) * f)


class CapturaTest(unittest.TestCase):
    def test_vacio(self):
        self.assertEqual(recorder.Recorder().build(30.0), {})

    def test_una_rampa_se_reduce_a_dos_claves(self):
        r = recorder.Recorder()
        rampa(r, "hue")
        keys = r.build(30.0)["hue"]
        self.assertEqual([k["t"] for k in keys], [0.0, 10.0])
        self.assertEqual([k["value"] for k in keys], [0.0, 1.0])
        self.assertTrue(all(k["curve"] == "linear" for k in keys))

    def test_un_triangulo_conserva_el_vertice(self):
        r = recorder.Recorder()
        rampa(r, "hue", n=51, t0=0.0, t1=5.0, v0=0.0, v1=1.0)
        rampa(r, "hue", n=51, t0=5.0, t1=10.0, v0=1.0, v1=0.0)
        keys = r.build(30.0)["hue"]
        self.assertEqual([k["t"] for k in keys], [0.0, 5.0, 10.0])
        self.assertAlmostEqual(keys[1]["value"], 1.0)

    def test_el_error_de_la_simplificacion_respeta_eps(self):
        r = recorder.Recorder()
        for i in range(200):
            r.capture(i * 0.05, "hue", 0.5 + 0.4 * math.sin(i * 0.1))
        keys = r.build(30.0, eps=0.01)["hue"]
        self.assertLess(len(keys), 100)
        # interpolating the keys reproduces the signal with error <= eps
        def valor(t):
            for a, b in zip(keys, keys[1:]):
                if a["t"] <= t <= b["t"]:
                    f = (t - a["t"]) / (b["t"] - a["t"]) if b["t"] > a["t"] else 0.0
                    return a["value"] + (b["value"] - a["value"]) * f
            return keys[-1]["value"]
        for i in range(200):
            self.assertLessEqual(abs(valor(i * 0.05) - (0.5 + 0.4 * math.sin(i * 0.1))), 0.0101)

    def test_nunca_supera_el_maximo_de_claves(self):
        r = recorder.Recorder()
        for i in range(5000):
            r.capture(i * 0.005, "hue", (i * 7919 % 1000) / 1000.0)  # ruido
        keys = r.build(30.0, max_keys=256)["hue"]
        self.assertLessEqual(len(keys), 256)
        self.assertEqual(keys[0]["t"], 0.0)

    def test_curva_convexa_larga_no_agota_la_recursion(self):
        r = recorder.Recorder()
        for i in range(5000):
            r.capture(i * 0.005, "hue", math.exp(i * 0.002) / 22000.0)
        self.assertGreater(len(r.build(30.0, eps=1e-7)["hue"]), 2)

    def test_eps_cero_no_cuelga(self):
        r = recorder.Recorder()
        for i in range(3000):
            r.capture(i * 0.005, "hue", (i * 7919 % 1000) / 1000.0)
        self.assertLessEqual(len(r.build(30.0, eps=0, max_keys=256)["hue"]), 256)

    def test_max_keys_menor_que_dos_no_cuelga(self):
        for k in (0, 1, -5):
            r = recorder.Recorder()
            for t, v in ((0, 0), (1, 1), (2, .5), (3, .9)):
                r.capture(t, "p", v)
            self.assertEqual(len(r.build(3.0, max_keys=k)["p"]), 2, k)

    def test_varios_parametros_a_la_vez(self):
        r = recorder.Recorder()
        rampa(r, "hue")
        rampa(r, "speed", v1=3.0)
        self.assertEqual(sorted(r.build(30.0)), ["hue", "speed"])

    def test_valores_no_numericos_son_escalones(self):
        r = recorder.Recorder()
        for t, v in ((0.0, "weave"), (1.0, "weave"), (2.0, "cobre"), (3.0, "cobre"), (4.0, "weave")):
            r.capture(t, "material", v)
        keys = r.build(30.0)["material"]
        self.assertEqual([(k["t"], k["value"], k["curve"]) for k in keys],
                         [(0.0, "weave", "hold"), (2.0, "cobre", "hold"), (4.0, "weave", "hold")])

    def test_booleanos_son_escalones(self):
        r = recorder.Recorder()
        for t, v in ((0.0, False), (1.0, True), (2.0, True)):
            r.capture(t, "mirror", v)
        keys = r.build(30.0)["mirror"]
        self.assertEqual([(k["t"], k["value"]) for k in keys], [(0.0, False), (1.0, True)])

    def test_ignora_muestras_invalidas(self):
        r = recorder.Recorder()
        r.capture(float("nan"), "hue", 0.5)
        r.capture(1.0, "hue", float("inf"))
        r.capture(-1.0, "hue", 0.5)
        r.capture(2.0, "hue", 0.5)
        self.assertEqual([k["t"] for k in r.build(30.0)["hue"]], [2.0])

    def test_recorta_al_final_de_la_duracion(self):
        r = recorder.Recorder()
        rampa(r, "hue", t0=0.0, t1=40.0)
        keys = r.build(30.0)["hue"]
        self.assertLessEqual(keys[-1]["t"], 30.0)

    def test_limite_de_muestras_no_crece_sin_fin(self):
        r = recorder.Recorder(max_samples=1000)
        for i in range(5000):
            r.capture(i * 0.01, "hue", 0.5)
        self.assertLessEqual(r.count(), 1000)


class CuantizacionTest(unittest.TestCase):
    def test_ajusta_a_la_rejilla(self):
        r = recorder.Recorder()
        r.capture(0.02, "hue", 0.0)
        r.capture(0.52, "hue", 0.5)
        r.capture(0.98, "hue", 0.2)
        keys = r.build(30.0, bpm=120.0, grid=1.0, eps=0.0001)["hue"]
        # a 120 bpm un pulso = 0,5 s
        self.assertEqual([k["t"] for k in keys], [0.0, 0.5, 1.0])

    def test_rejilla_de_semicorchea(self):
        r = recorder.Recorder()
        r.capture(0.13, "hue", 0.0)
        r.capture(0.30, "hue", 1.0)
        keys = r.build(30.0, bpm=120.0, grid=0.25, eps=0.0001)["hue"]
        # semicorchea a 120 bpm = 0,125 s
        self.assertEqual([k["t"] for k in keys], [0.125, 0.25])

    def test_dos_claves_en_la_misma_casilla_se_quedan_con_la_ultima(self):
        r = recorder.Recorder()
        r.capture(0.45, "hue", 0.1)
        r.capture(0.55, "hue", 0.9)
        r.capture(2.0, "hue", 0.3)
        keys = r.build(30.0, bpm=120.0, grid=1.0, eps=0.0001)["hue"]
        ts = [k["t"] for k in keys]
        self.assertEqual(len(ts), len(set(ts)))
        self.assertEqual(keys[0]["t"], 0.5)
        self.assertAlmostEqual(keys[0]["value"], 0.9)

    def test_sin_bpm_o_con_rejilla_cero_no_cuantiza(self):
        for kwargs in ({"bpm": None, "grid": 1.0}, {"bpm": 120.0, "grid": 0}, {"bpm": 0, "grid": 1.0}):
            r = recorder.Recorder()
            r.capture(0.13, "hue", 0.0)
            r.capture(0.37, "hue", 1.0)
            self.assertEqual([k["t"] for k in r.build(30.0, **kwargs)["hue"]], [0.13, 0.37], kwargs)

    def test_la_rejilla_no_se_sale_de_la_duracion(self):
        r = recorder.Recorder()
        r.capture(0.0, "hue", 0.0)
        r.capture(9.9, "hue", 1.0)
        keys = r.build(9.9, bpm=60.0, grid=1.0, eps=0.0001)["hue"]
        self.assertLessEqual(keys[-1]["t"], 9.9)


class FusionTest(unittest.TestCase):
    def claves(self, *pares):
        return [{"t": float(t), "value": v, "curve": "linear"} for t, v in pares]

    def test_param_nuevo_se_anade(self):
        out = recorder.merge([], {"hue": self.claves((1, 0.1), (2, 0.2))}, 1.0, 2.0)
        self.assertEqual(out, [{"param": "hue", "keys": self.claves((1, 0.1), (2, 0.2))}])

    def test_sustituye_solo_dentro_del_tramo_grabado(self):
        antes = [{"param": "hue", "keys": self.claves((0, 0.0), (1, 0.1), (3, 0.3), (5, 0.5), (9, 0.9))}]
        out = recorder.merge(antes, {"hue": self.claves((2, 0.7), (4, 0.8))}, 2.0, 4.0)
        self.assertEqual([k["t"] for k in out[0]["keys"]], [0.0, 1.0, 2.0, 4.0, 5.0, 9.0])
        self.assertEqual([k["value"] for k in out[0]["keys"]], [0.0, 0.1, 0.7, 0.8, 0.5, 0.9])

    def test_no_toca_otras_pistas_ni_muta_la_entrada(self):
        antes = [{"param": "speed", "keys": self.claves((0, 1.0))},
                 {"param": "hue", "keys": self.claves((0, 0.0))}]
        copia = [{"param": p["param"], "keys": [dict(k) for k in p["keys"]]} for p in antes]
        out = recorder.merge(antes, {"hue": self.claves((1, 0.5))}, 1.0, 2.0)
        self.assertEqual(antes, copia)
        self.assertEqual(out[0], antes[0])
        self.assertEqual(len(out), 2)

    def test_claves_ordenadas_y_sin_tiempos_repetidos(self):
        antes = [{"param": "hue", "keys": self.claves((2, 0.2))}]
        out = recorder.merge(antes, {"hue": self.claves((0, 0.0), (2, 0.9))}, 0.0, 2.0)
        ts = [k["t"] for k in out[0]["keys"]]
        self.assertEqual(ts, sorted(set(ts)))
        self.assertEqual(out[0]["keys"][-1]["value"], 0.9)

    def test_demasiadas_claves_es_valueerror(self):
        antes = [{"param": "hue", "keys": self.claves(*[(i, 0.0) for i in range(200)])}]
        nuevas = self.claves(*[(300 + i, 0.5) for i in range(100)])
        with self.assertRaises(ValueError):
            recorder.merge(antes, {"hue": nuevas}, 300.0, 400.0, max_keys=256)


if __name__ == "__main__":
    unittest.main()
