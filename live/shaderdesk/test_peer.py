"""peer.py (IMPROVEMENTS 2.8): current LeaderClock and Follower contract against a simulated HTTP master.

These tests fix what the module does today; they do not test that two Pis are synchronized
(that requires IMPROVEMENTS 2.8 design and measuring on two real Pis).
"""
import json
import threading
import time
import unittest
from unittest import mock
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import peer
from model import PARAMS
from show import Store


class Maestro:
    """Server /api/sync controllable from the test."""

    def __init__(self):
        self.respuesta = None   # (state, bytes) or None to use self.values/self.phase
        self.values = Store().state()["values"]
        self.phase = 12.5       # initial phase; advances with the clock, like a real master's
        self._t0 = time.monotonic()
        self.peticiones = 0
        maestro = self

        class H(BaseHTTPRequestHandler):
            def do_GET(self):
                maestro.peticiones += 1
                if self.path != "/api/sync":
                    self.send_response(404); self.end_headers(); return
                if maestro.respuesta is not None:
                    estado, cuerpo = maestro.respuesta
                else:
                    estado, cuerpo = 200, json.dumps({"values": maestro.values, "phase": maestro.phase + (time.monotonic() - maestro._t0)}).encode()
                self.send_response(estado)
                self.send_header("Content-Length", str(len(cuerpo)))
                self.end_headers()
                self.wfile.write(cuerpo)

            def log_message(self, *a):
                pass

        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()

    def cerrar(self):
        self.httpd.shutdown()
        self.httpd.server_close()


def esperar(cond, timeout=3.0):
    fin = time.monotonic() + timeout
    while time.monotonic() < fin:
        if cond():
            return True
        time.sleep(0.01)
    return False


class LeaderClockTest(unittest.TestCase):
    def test_la_fase_integra_la_velocidad(self):
        now = [100.0]
        store = Store()
        store.update({"speed": 2.0})
        lc = peer.LeaderClock(store, clock=lambda: now[0])
        now[0] += 1.5
        self.assertAlmostEqual(lc.sample()["phase"], 3.0)
        store.update({"speed": 0.5})
        now[0] += 2.0           # the new speed is applied from the next sample
        self.assertAlmostEqual(lc.sample()["phase"], 3.0 + 2.0 * 2.0)
        now[0] += 2.0
        self.assertAlmostEqual(lc.sample()["phase"], 7.0 + 2.0 * 0.5)

    def test_snapshot_anade_fase(self):
        now = [0.0]
        lc = peer.LeaderClock(Store(), clock=lambda: now[0])
        now[0] = 1.0
        snap = lc.snapshot()
        self.assertIn("_phase", snap)
        self.assertIn("hue", snap)


class FollowerTest(unittest.TestCase):
    def setUp(self):
        self.m = Maestro()
        self.local = Store()
        self.f = None

    def tearDown(self):
        if self.f:
            self.f.close()
        self.m.cerrar()

    def follower(self, url=None):
        self.f = peer.Follower(url or self.m.url, self.local)
        return self.f

    def test_arranca_en_negro_hasta_el_primer_sync(self):
        f = peer.Follower("http://127.0.0.1:9", self.local)   # nothing listening
        self.f = f
        self.assertTrue(f.snapshot()["blackout"])
        self.assertFalse(f.status()["online"])
        self.assertIsNone(f.status()["age"])

    def test_sincroniza_valores_y_fase(self):
        self.m.values = dict(self.m.values, hue=0.77)
        f = self.follower()
        self.assertTrue(esperar(lambda: f.status()["online"]))
        snap = f.snapshot()
        self.assertAlmostEqual(snap["hue"], 0.77)
        self.assertFalse(snap["blackout"])
        self.assertGreaterEqual(snap["_phase"], 12.5)

    def test_los_parametros_opticos_son_locales(self):
        self.m.values = dict(self.m.values, gamma=2.0)
        self.local.update({"gamma": 1.1})
        f = self.follower()
        self.assertTrue(esperar(lambda: f.status()["online"]))
        self.assertAlmostEqual(f.snapshot()["gamma"], 1.1)

    def test_blackout_local_o_del_maestro(self):
        f = self.follower()
        self.assertTrue(esperar(lambda: f.status()["online"]))
        self.assertFalse(f.snapshot()["blackout"])
        self.local.update({"blackout": True})
        self.assertTrue(f.snapshot()["blackout"])
        self.local.update({"blackout": False})
        self.m.values = dict(self.m.values, blackout=True)
        self.assertTrue(esperar(lambda: f.snapshot()["blackout"]))

    def test_la_fase_avanza_sin_red_entre_sync(self):
        f = self.follower()
        self.assertTrue(esperar(lambda: f.status()["online"]))
        a = f.snapshot()["_phase"]
        time.sleep(0.2)
        self.assertGreater(f.snapshot()["_phase"], a)

    def test_respuestas_invalidas_se_rechazan(self):
        base = dict(self.m.values)
        malas = [
            (200, b"no es json"),
            (200, json.dumps([1, 2]).encode()),
            (200, json.dumps({"values": base, "phase": True}).encode()),
            (200, json.dumps({"values": base, "phase": -1}).encode()),
            (200, json.dumps({"values": base, "phase": "1"}).encode()),
            (200, json.dumps({"values": {"hue": 0.5}, "phase": 1}).encode()),
            (200, json.dumps({"values": dict(base, hue=7), "phase": 1}).encode()),
            (200, b"x" * 20000),
            (500, b"{}"),
        ]
        for estado, cuerpo in malas:
            with self.subTest(cuerpo=cuerpo[:30], estado=estado):
                self.m.respuesta = (estado, cuerpo)
                f = peer.Follower(self.m.url, self.local)
                try:
                    self.assertTrue(esperar(lambda: self.m.peticiones > 0))
                    time.sleep(0.15)
                    self.assertFalse(f.status()["online"])
                    self.assertTrue(f.snapshot()["blackout"])
                finally:
                    f.close()
                self.m.peticiones = 0

    def test_pierde_el_maestro_y_se_apaga_por_antiguedad(self):
        f = self.follower()
        self.assertTrue(esperar(lambda: f.status()["online"]))
        self.m.cerrar()
        self.assertTrue(esperar(lambda: not f.status()["online"]))
        with f._lock:
            f._last_sync_mono = time.monotonic() - 3.0     # simulates 3 s without sync
        self.assertTrue(f.snapshot()["blackout"])
        self.m = Maestro()       # so that tearDown can close something

    def test_el_reintento_tiene_tope(self):
        with mock.patch.object(peer.Follower, "MAX_RETRY_DELAY", 0.3):
            f = peer.Follower("http://127.0.0.1:9", self.local)
            self.f = f
            self.assertTrue(esperar(lambda: f.status()["retry_delay"] >= 0.3, 5.0))
            time.sleep(0.4)
            self.assertLessEqual(f.status()["retry_delay"], 0.3)

    def test_close_para_el_hilo(self):
        f = self.follower()
        f.close()
        self.assertFalse(f._thread.is_alive())
        n = self.m.peticiones
        time.sleep(0.2)
        self.assertEqual(self.m.peticiones, n)


if __name__ == "__main__":
    unittest.main()
