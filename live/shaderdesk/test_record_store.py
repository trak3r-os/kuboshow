"""Grabación de movimientos de mandos en pistas de la línea de tiempo (Store.record)."""
import unittest

from show import Store
from rutas import RUTAS_POST, ejecutar


class GrabarTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.s = Store(clock=lambda: self.now)
        self.s.configure({"duration": 60, "tracks": [], "bindings": [
            {"source": "midi.cc.1.7", "param": "hue", "low": 0.0, "high": 1.0}]})

    def mueve(self, dt, valor, param="hue"):
        self.now += dt
        self.s.update({param: valor})

    def pista(self, param="hue"):
        for t in self.s.state()["show"]["tracks"]:
            if t["param"] == param:
                return t["keys"]
        return None

    def test_no_se_graba_en_pausa(self):
        with self.assertRaises(ValueError):
            self.s.record({"action": "start"})

    def test_grabar_un_mando_crea_la_pista(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.assertTrue(self.s.state()["recording"]["active"])
        for i in range(11):
            self.mueve(0.5, i / 10)
        self.s.record({"action": "stop"})
        keys = self.pista()
        self.assertEqual([k["t"] for k in keys], [0.5, 5.5])
        self.assertAlmostEqual(keys[0]["value"], 0.0)
        self.assertAlmostEqual(keys[-1]["value"], 1.0)
        self.assertFalse(self.s.state()["recording"]["active"])

    def test_graba_tambien_los_mandos_enlazados(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start", "params": ["hue"]})
        for i in range(5):
            self.now += 1.0
            self.s.input({"source": "midi.cc.1.7", "value": i / 4})
        self.s.record({"action": "stop"})
        self.assertEqual(len(self.pista()), 2)

    def test_solo_los_parametros_pedidos(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start", "params": ["hue"]})
        self.mueve(1.0, 0.2)
        self.mueve(1.0, 0.9)
        self.mueve(1.0, 0.5, "speed")
        self.s.record({"action": "stop"})
        self.assertIsNotNone(self.pista("hue"))
        self.assertIsNone(self.pista("speed"))

    def test_params_invalidos(self):
        self.s.transport({"action": "play"})
        for bad in ([], "hue", ["no_existe"], [3]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.s.record({"action": "start", "params": bad})

    def test_cuantiza_a_la_rejilla_del_tempo(self):
        self.s.tempo({"action": "configure", "tempo": {"enabled": True, "bpm": 120}})
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.mueve(0.52, 0.0)
        self.mueve(0.46, 1.0)
        self.s.record({"action": "stop", "grid": 1})
        self.assertEqual([k["t"] for k in self.pista()], [0.5, 1.0])

    def test_grid_invalido(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        for bad in (-1, 17, True, "1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.s.record({"action": "stop", "grid": bad})

    def test_parar_sin_grabar_y_accion_desconocida(self):
        for cmd in ({"action": "stop"}, {"action": "x"}, "stop"):
            with self.subTest(cmd=cmd), self.assertRaises(ValueError):
                self.s.record(cmd)

    def test_cancelar_no_toca_las_pistas(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.mueve(1.0, 0.1)
        self.mueve(1.0, 0.9)
        self.s.record({"action": "cancel"})
        self.assertIsNone(self.pista())
        self.assertFalse(self.s.state()["recording"]["active"])

    def test_sustituye_solo_el_tramo_grabado(self):
        self.s.configure({"duration": 60, "tracks": [{"param": "hue", "keys": [
            {"t": 0, "value": 0.0, "curve": "linear"}, {"t": 2, "value": 0.2, "curve": "linear"},
            {"t": 30, "value": 0.3, "curve": "linear"}, {"t": 50, "value": 0.9, "curve": "linear"}]}]})
        self.s.transport({"action": "seek", "position": 10.0})
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.mueve(1.0, 0.5)
        self.mueve(4.0, 0.7)
        self.s.record({"action": "stop"})
        self.assertEqual([k["t"] for k in self.pista()], [0.0, 2.0, 11.0, 15.0, 30.0, 50.0])

    def test_se_puede_deshacer(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.mueve(1.0, 0.1)
        self.mueve(1.0, 0.9)
        self.s.record({"action": "stop"})
        self.assertIsNotNone(self.pista())
        self.s.history({"action": "undo"})
        self.assertIsNone(self.pista())

    def test_pausar_mientras_graba_no_rompe(self):
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.mueve(1.0, 0.1)
        self.mueve(1.0, 0.9)
        self.s.transport({"action": "pause"})
        self.s.update({"hue": 0.3})       # en pausa no captura
        self.s.record({"action": "stop"})
        self.assertEqual(len(self.pista()), 2)

    def test_bucle_que_da_la_vuelta(self):
        self.s.configure({"duration": 10, "loop": True, "tracks": []})
        self.s.transport({"action": "seek", "position": 8.0})
        self.s.transport({"action": "play"})
        self.s.record({"action": "start"})
        self.mueve(1.0, 0.1)
        self.mueve(0.5, 0.9)
        self.now += 3.0                    # vuelta de bucle: la posición pasa a ~1.5
        self.s.update({"hue": 0.4})
        self.s.record({"action": "stop"})
        keys = self.pista()
        self.assertTrue(all(8.0 <= k["t"] <= 10.0 for k in keys), keys)

    def test_ruta(self):
        srv = type("S", (), {"store": self.s})()
        self.s.transport({"action": "play"})
        estado, cuerpo = ejecutar(RUTAS_POST["/api/record"], srv, {"action": "start"})
        self.assertEqual(estado, 200)
        self.assertTrue(cuerpo["recording"]["active"])
        self.assertEqual(ejecutar(RUTAS_POST["/api/record"], srv, {"action": "zzz"})[0], 400)


if __name__ == "__main__":
    unittest.main()
