"""V4L2 capturer as video (capture<N>): detection in sysfs and names. How its picture arrives is in test_camera.py.
Run: python3 -m unittest -q test_captura   (in live/shaderdesk)."""
import os
import tempfile
import unittest

import catalog


def _nodo(raiz, n, nombre, indice):
    d = os.path.join(raiz, "video%d" % n)
    os.makedirs(d)
    for fichero, valor in (("name", nombre), ("index", str(indice))):
        with open(os.path.join(d, fichero), "w") as f:
            f.write(valor + "\n")


class PruebasNombres(unittest.TestCase):
    def test_nombres(self):
        self.assertTrue(catalog.es_captura("captura0"))
        self.assertTrue(catalog.es_captura("captura12"))
        self.assertFalse(catalog.es_captura("captura"))
        self.assertFalse(catalog.es_captura("captura123"))
        self.assertFalse(catalog.es_captura("../captura0"))
        self.assertEqual(catalog.dispositivo_captura("captura3"), "/dev/video3")
        self.assertIsNone(catalog.dispositivo_captura("orbita"))

    def test_deteccion_sysfs(self):
        with tempfile.TemporaryDirectory() as raiz:
            _nodo(raiz, 0, "USB Video: USB Video", 0)
            _nodo(raiz, 1, "USB Video: USB Video", 1)         # metadata node
            _nodo(raiz, 10, "bcm2835-codec-decode", 0)
            _nodo(raiz, 13, "bcm2835-isp", 0)
            _nodo(raiz, 19, "rpi-hevc-dec", 0)
            self.assertEqual(catalog.listar_capturas(raiz), ["captura0"])
        self.assertEqual(catalog.listar_capturas("/no/existe"), [])

    def test_validar_no_exige_que_el_dispositivo_exista(self):
        spec = catalog.parsear_canal("video:captura0")
        self.assertEqual((spec["tipo"], spec["nombre"]), ("video", "captura0"))


if __name__ == "__main__":
    unittest.main()
