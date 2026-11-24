"""End-to-end MIDI without hardware: simulator -> Midi Through -> aseqdump -> hub.py -> /api/input -> parameter.

It's the same path a real controller (UA-25) would follow, with ALSA port 14:0 as a cable.
Skipped if the system doesn't have ALSA sequencer or alsa-utils.
"""
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
import unittest
from http.server import ThreadingHTTPServer

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(AQUI, "tools"))

import midi_sim  # noqa: E402

PUERTO = "14:0"   # Midi Through


def _hay_alsa():
    if not all(shutil.which(c) for c in ("aseqdump", "aplaymidi")) or not os.path.exists("/dev/snd/seq"):
        return False
    try:
        return "Midi Through" in midi_sim.puertos_escritura()
    except Exception:
        return False


def espera(cond, limite=6.0):
    fin = time.time() + limite
    while time.time() < fin:
        if cond():
            return True
        time.sleep(0.05)
    return False


class FormatoSMFTest(unittest.TestCase):
    """No ALSA needed: checks that the generated .mid is valid."""

    def test_cabecera_y_mensajes(self):
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "a.mid")
            midi_sim.crear_mid([(0.5, midi_sim.evento_cc(1, 7, 127)), (0.0, midi_sim.evento_nota(10, 36, 90))], ruta)
            with open(ruta, "rb") as fh:
                datos = fh.read()
        self.assertEqual(datos[:4], b"MThd")
        self.assertIn(b"MTrk", datos)
        self.assertTrue(datos.endswith(b"\xff\x2f\x00"))
        self.assertIn(b"\x99\x24\x5a", datos)      # note on canal 10, nota 36, vel 90
        self.assertIn(b"\xb0\x07\x7f", datos)      # CC 7 = 127 on channel 1
        self.assertLess(datos.index(b"\x99\x24"), datos.index(b"\xb0\x07"))   # sorted by time

    def test_vlq(self):
        self.assertEqual(midi_sim._vlq(0), b"\x00")
        self.assertEqual(midi_sim._vlq(127), b"\x7f")
        self.assertEqual(midi_sim._vlq(128), b"\x81\x00")
        self.assertEqual(midi_sim._vlq(480), b"\x83\x60")

    def test_pitch_bend_centro(self):
        self.assertEqual(midi_sim.evento_pitch(1, 8192), b"\xe0\x00\x40")


@unittest.skipUnless(_hay_alsa(), "no ALSA sequencer / alsa-utils / Midi Through")
class MidiSimuladoTest(unittest.TestCase):
    def setUp(self):
        from operator_access import Access
        from desk import Handler
        from show import Store
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.store = Store()
        self.server.access = Access("t" * 30)
        self.server.store.configure({
            "duration": 1, "loop": False, "base": {"mix": 0.5, "hue": 0.5},
            "bindings": [
                {"source": "midi.cc.1.7", "param": "mix", "low": 0.0, "high": 1.0},
                {"source": "midi.note.10.36", "param": "hue", "low": 0.0, "high": 1.0},
            ]})
        threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
        self.hub = subprocess.Popen(
            [sys.executable, os.path.join(AQUI, "hub.py"), "--url", "http://127.0.0.1:%d" % self.server.server_port,
             "--midi", PUERTO],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            env=dict(os.environ, KUBOSHOW_OPERATOR_TOKEN="t" * 30), start_new_session=True)
        time.sleep(1.2)   # allows aseqdump to subscribe to the port

    def tearDown(self):
        try:
            os.killpg(self.hub.pid, signal.SIGKILL)   # the hub and its aseqdump child, to avoid leaving orphans
        except ProcessLookupError:
            pass
        self.hub.wait()
        self.server.shutdown()
        self.server.server_close()

    def valor(self, param):
        return self.server.store.state()["values"][param]

    def test_un_fader_mueve_su_parametro(self):
        self.assertAlmostEqual(self.valor("mix"), 0.5, places=2)
        midi_sim.reproducir([(0.0, midi_sim.evento_cc(1, 7, 127))], PUERTO)
        self.assertTrue(espera(lambda: abs(self.valor("mix") - 1.0) < 0.01), "CC 127 did not reach the parameter")
        midi_sim.reproducir([(0.0, midi_sim.evento_cc(1, 7, 0))], PUERTO)
        self.assertTrue(espera(lambda: self.valor("mix") < 0.01), "CC 0 did not reach the parameter")

    def test_un_pad_usa_la_velocidad(self):
        midi_sim.reproducir([(0.0, midi_sim.evento_nota(10, 36, 64)), (0.3, midi_sim.evento_nota(10, 36, 0, activa=False))], PUERTO)
        # after note off, the value returns to 0; during the note it was 64/127
        self.assertTrue(espera(lambda: "midi.note.10.36" in self.server.store._seen), "the note did not arrive")
        self.assertTrue(espera(lambda: self.valor("hue") < 0.01), "the note off did not release the pad")

    def test_canal_distinto_no_se_confunde(self):
        midi_sim.reproducir([(0.0, midi_sim.evento_cc(2, 7, 127))], PUERTO)   # channel 2, not the linked one
        self.assertTrue(espera(lambda: "midi.cc.2.7" in self.server.store._seen))
        self.assertAlmostEqual(self.valor("mix"), 0.5, places=2)

    def test_la_demo_completa_llega_sin_perdidas_graves(self):
        midi_sim.reproducir(midi_sim.demo(), PUERTO)
        vistos = set(self.server.store._seen)
        for fuente in ("midi.cc.1.7", "midi.cc.1.1", "midi.note.10.36", "midi.note.10.37", "midi.note.10.38", "midi.pitch.1"):
            self.assertIn(fuente, vistos, fuente + " did not arrive")
        self.assertGreater(self.valor("mix"), 0.9)   # the sweep of CC 7 ends up


if __name__ == "__main__":
    unittest.main()
