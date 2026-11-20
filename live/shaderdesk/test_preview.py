"""Contrato del monitor de salida y de su API."""
import http.client
import io
import json
import threading
import time
import unittest
from http.server import ThreadingHTTPServer
from unittest.mock import patch

from PIL import Image

from desk import Handler
from preview import Preview
from show import Store


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self.monitor = Preview()
        self.addCleanup(self.monitor.close)

    def esperar(self, predicate):
        end = time.monotonic() + 2
        while time.monotonic() < end:
            if value := predicate():
                return value
            time.sleep(.005)
        self.fail("el monitor no publicó el fotograma")

    def test_cadencia_y_jpeg_vertical(self):
        llamadas = []

        def rgba():
            llamadas.append(True)
            return 32, 32, bytes((0, 0, 255, 255)) * 512 + bytes((255, 0, 0, 255)) * 512

        self.assertEqual(self.monitor.status(), {"enabled": False, "version": 0, "error": None})
        self.monitor.capture(0, rgba)
        self.monitor.set_enabled(True)
        self.monitor.capture(1, rgba)
        self.assertFalse(llamadas)
        self.monitor.capture(5, rgba)
        result = self.esperar(self.monitor.jpeg)
        self.monitor.capture(6, rgba)
        self.assertEqual(len(llamadas), 1)
        self.assertGreater(self.monitor.status()["version"], 0)
        with Image.open(io.BytesIO(result)) as image:
            self.assertEqual(image.format, "JPEG")
            self.assertGreater(image.getpixel((10, 6))[0], 230)
            self.assertGreater(image.getpixel((10, 25))[2], 230)
        self.monitor.set_enabled(False)
        self.assertIsNone(self.monitor.jpeg())
        self.monitor.capture(10, rgba)
        self.assertEqual(len(llamadas), 1)

    def test_no_acumula_trabajo_ni_republica_una_captura_antigua(self):
        started, finish = threading.Event(), threading.Event()
        self.addCleanup(finish.set)

        def encode(*args):
            started.set()
            if not finish.wait(2):
                raise RuntimeError("espera agotada")
            return b"antiguo"

        def frame():
            return 1, 1, b"\x00\x00\x00\xff"

        with patch("preview._jpeg", side_effect=encode):
            self.monitor.set_enabled(True)
            self.monitor.capture(0, frame)
            self.assertTrue(started.wait(2))
            self.monitor.capture(5, lambda: self.fail("lectura mientras hay trabajo pendiente"))
            self.monitor.set_enabled(False)
            self.monitor.set_enabled(True)
            finish.set()
        self.esperar(lambda: self._capturar_limpio(frame))
        self.assertTrue(self.monitor.jpeg().startswith(b"\xff\xd8"))

    def _capturar_limpio(self, frame):
        self.monitor.capture(10, frame)
        return self.monitor.jpeg()

    def test_fallo_de_lectura_se_recupera(self):
        def broken():
            raise RuntimeError("lectura fallida")

        self.monitor.set_enabled(True)
        self.monitor.capture(0, broken)
        self.assertIsNotNone(self.monitor.status()["error"])
        self.monitor.capture(5, lambda: (1, 1, b"\x00\x00\x00\xff"))
        self.esperar(self.monitor.jpeg)
        self.assertIsNone(self.monitor.status()["error"])


class PreviewHttpTest(unittest.TestCase):
    def setUp(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.addCleanup(server.server_close)
        server.store = Store()
        self.addCleanup(server.store.preview.close)
        self.store = server.store
        thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(server.shutdown)
        self.conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)
        self.addCleanup(self.conn.close)

    def request(self, method, path, body=None):
        self.conn.request(method, path, json.dumps(body) if body is not None else None)
        response = self.conn.getresponse()
        return response.status, dict(response.getheaders()), response.read()

    def test_estado_toggle_jpeg_y_cache(self):
        self.assertFalse(json.loads(self.request("GET", "/api/state")[2])["preview"]["enabled"])
        self.assertEqual(self.request("GET", "/preview.jpg")[0], 404)
        self.assertEqual(self.request("POST", "/api/preview", {"enabled": "true"})[0], 400)
        status, _, body = self.request("POST", "/api/preview", {"enabled": True})
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["preview"]["enabled"])
        self.store.preview.capture(0, lambda: (1, 1, b"\x00\x00\x00\xff"))
        deadline = time.monotonic() + 2
        while not self.store.preview.jpeg() and time.monotonic() < deadline:
            time.sleep(.005)
        status, headers, body = self.request("GET", "/preview.jpg")
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "image/jpeg")
        self.assertIn("no-store", headers["Cache-Control"])
        self.assertTrue(body.startswith(b"\xff\xd8"))
        self.assertEqual(self.request("POST", "/api/preview", {"enabled": False})[0], 200)
        self.assertEqual(self.request("GET", "/preview.jpg")[0], 404)
