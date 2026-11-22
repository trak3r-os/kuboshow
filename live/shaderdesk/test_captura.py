"""Capturadora V4L2 como video (captura<N>): deteccion en sysfs, nombres y decodificador en
directo con un ffmpeg falso. Sin GPU ni hardware.
Ejecutar: python3 -m unittest -q test_captura   (en live/shaderdesk)."""
import os
import stat
import tempfile
import unittest
from unittest.mock import patch

import catalog
import decks_texture as dt


def _nodo(raiz, n, nombre, indice):
    d = os.path.join(raiz, "video%d" % n)
    os.makedirs(d)
    for fichero, valor in (("name", nombre), ("index", str(indice))):
        with open(os.path.join(d, fichero), "w") as f:
            f.write(valor + "\n")


class SharedCaptureTests(unittest.TestCase):
    def test_two_consumers_share_a_camera_and_receive_the_latest_frame(self):
        frame = (0.0, b"rgba")
        with patch.object(dt, "DecodificadorVideo") as decoder:
            reader = decoder.return_value
            reader.tomar.side_effect = [frame, None, None, None]
            first = dt._CaptureLease("v4l2:/dev/video0", 512, None).iniciar()
            second = dt._CaptureLease("v4l2:/dev/video0", 512, None).iniciar()
            self.addCleanup(first.cerrar)
            self.addCleanup(second.cerrar)
            self.assertIs(first.tomar(float("inf")), frame)
            self.assertIs(second.tomar(float("inf")), frame)
            self.assertIsNone(first.tomar(float("inf")))
            self.assertIsNone(second.tomar(float("inf")))
            decoder.assert_called_once()
            reader.iniciar.assert_called_once()
            first.cerrar()
            reader.cerrar.assert_not_called()
            second.cerrar()
            reader.cerrar.assert_called_once()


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
            _nodo(raiz, 1, "USB Video: USB Video", 1)         # nodo de metadatos
            _nodo(raiz, 10, "bcm2835-codec-decode", 0)
            _nodo(raiz, 13, "bcm2835-isp", 0)
            _nodo(raiz, 19, "rpi-hevc-dec", 0)
            self.assertEqual(catalog.listar_capturas(raiz), ["captura0"])
        self.assertEqual(catalog.listar_capturas("/no/existe"), [])

    def test_validar_no_exige_que_el_dispositivo_exista(self):
        spec = catalog.parsear_canal("video:captura0")
        self.assertEqual((spec["tipo"], spec["nombre"]), ("video", "captura0"))


class PruebasDecodificadorVivo(unittest.TestCase):
    def test_fotogramas_y_reintento(self):
        w, h = dt._ajustar_lado(dt.CAPTURA_W, dt.CAPTURA_H, dt.LADO_VIDEO)
        with tempfile.TemporaryDirectory() as d:
            falso = os.path.join(d, "ffmpeg")
            # 3 fotogramas de bytes 7 y sale; comprueba que se pide v4l2 y el dispositivo.
            with open(falso, "w") as f:
                f.write(
                "#!/bin/sh\n"
                "case \"$*\" in *'-f v4l2'*'/dev/video9'*) ;; *) exit 3;; esac\n"
                "python3 -c \"import sys; sys.stdout.buffer.write(bytes([7])*%d)\"\n" % (w * h * 4 * 3))
            os.chmod(falso, os.stat(falso).st_mode | stat.S_IXUSR)
            viejo = os.environ["PATH"]
            os.environ["PATH"] = d + os.pathsep + viejo
            self.addCleanup(os.environ.__setitem__, "PATH", viejo)
            dec = dt.DecodificadorVideo("v4l2:/dev/video9").iniciar()
            self.addCleanup(dec.cerrar)
            self.assertTrue(dec.vivo)
            self.assertEqual(dec.backend, "ffmpeg")
            self.assertIsNone(dec.duracion)
            self.assertTrue(dec.esperar(1, 5.0))
            fr = dec.tomar(float("inf"))
            self.assertIsNotNone(fr)
            self.assertEqual(len(fr[1]), w * h * 4)
            self.assertEqual(fr[1][0], 7)


if __name__ == "__main__":
    unittest.main()
