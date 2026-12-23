import struct
import unittest

import feedback


def estado(values, bindings, schema=None, output_values=None, output_schema=None):
    return {
        "schema": schema or {
            "hue": {"type": "number", "min": 0.0, "max": 1.0},
            "speed": {"type": "number", "min": 0.0, "max": 3.0},
            "mirror": {"type": "bool"},
            "mode": {"type": "enum", "options": ["a", "b", "c"]},
        },
        "outputSchema": output_schema or {},
        "values": values,
        "outputValues": output_values or {},
        "show": {"bindings": bindings},
    }


def ligadura(source, param, low=0.0, high=1.0):
    return {"source": source, "param": param, "low": low, "high": high}


class MidiTest(unittest.TestCase):
    def test_cc(self):
        self.assertEqual(feedback.encode_midi("midi.cc.1.7", 1.0), bytes([0xB0, 7, 127]))
        self.assertEqual(feedback.encode_midi("midi.cc.3.21", 0.0), bytes([0xB2, 21, 0]))
        self.assertEqual(feedback.encode_midi("midi.cc.16.1", 0.5), bytes([0xBF, 1, 64]))

    def test_nota(self):
        self.assertEqual(feedback.encode_midi("midi.note.1.60", 1.0), bytes([0x90, 60, 127]))
        self.assertEqual(feedback.encode_midi("midi.note.2.36", 0.5), bytes([0x91, 36, 64]))
        # speed 0 = turn off the LED: note off, not note with speed 0
        self.assertEqual(feedback.encode_midi("midi.note.1.60", 0.0), bytes([0x80, 60, 0]))

    def test_pitch(self):
        self.assertEqual(feedback.encode_midi("midi.pitch.1", 0.0), bytes([0xE0, 0, 0]))
        self.assertEqual(feedback.encode_midi("midi.pitch.2", 1.0), bytes([0xE1, 127, 127]))
        centro = feedback.encode_midi("midi.pitch.1", 8192 / 16383.0)
        self.assertEqual(centro, bytes([0xE0, 0, 64]))

    def test_recorta_fuera_de_rango(self):
        self.assertEqual(feedback.encode_midi("midi.cc.1.7", 7.0), bytes([0xB0, 7, 127]))
        self.assertEqual(feedback.encode_midi("midi.cc.1.7", -3.0), bytes([0xB0, 7, 0]))
        self.assertEqual(feedback.encode_midi("midi.cc.1.7", float("nan")), bytes([0xB0, 7, 0]))

    def test_fuentes_que_no_son_midi(self):
        for s in ("audio.bass", "osc.mix.bass", "gpio.17", "lfo.1", "clock.beat", "nada", "", None):
            self.assertIsNone(feedback.encode_midi(s, 0.5), s)

    def test_midi_mal_formado(self):
        for s in ("midi.cc.0.7", "midi.cc.17.7", "midi.cc.1.128", "midi.cc.1", "midi.xx.1.7"):
            self.assertIsNone(feedback.encode_midi(s, 0.5), s)


class OscTest(unittest.TestCase):
    def test_mensaje_flotante(self):
        msg = feedback.encode_osc("/kuboshow/hue", 0.5)
        self.assertEqual(msg, b"/kuboshow/hue\0\0\0" + b",f\0\0" + struct.pack(">f", 0.5))
        self.assertEqual(len(msg) % 4, 0)

    def test_relleno_a_multiplo_de_cuatro(self):
        for ruta in ("/a", "/ab", "/abc", "/abcd", "/abcde"):
            msg = feedback.encode_osc(ruta, 1.0)
            self.assertEqual(len(msg) % 4, 0, ruta)
            self.assertTrue(msg.startswith(ruta.encode() + b"\0"))

    def test_se_puede_leer_con_el_parser_de_hub(self):
        import hub
        msg = feedback.encode_osc("/mix/bass", 0.25)
        self.assertEqual(hub.parse_osc(msg), [("osc.mix.bass", 0.25)])

    def test_direccion_invalida(self):
        for ruta in ("", "sin/barra", "/con espacio", None):
            self.assertIsNone(feedback.encode_osc(ruta, 0.5), ruta)

    def test_recorta(self):
        self.assertEqual(feedback.encode_osc("/x", 9.0), feedback.encode_osc("/x", 1.0))
        self.assertEqual(feedback.encode_osc("/x", float("inf")), feedback.encode_osc("/x", 0.0))


class NormalizarTest(unittest.TestCase):
    def test_numero_inverso_de_la_ligadura(self):
        spec = {"type": "number", "min": 0.0, "max": 3.0}
        self.assertAlmostEqual(feedback.normalize(ligadura("midi.cc.1.1", "speed", 0.0, 3.0), spec, 1.5), 0.5)
        self.assertAlmostEqual(feedback.normalize(ligadura("midi.cc.1.1", "speed", 1.0, 2.0), spec, 1.25), 0.25)

    def test_rango_invertido(self):
        spec = {"type": "number", "min": 0.0, "max": 1.0}
        self.assertAlmostEqual(feedback.normalize(ligadura("midi.cc.1.1", "hue", 1.0, 0.0), spec, 0.25), 0.75)

    def test_fuera_del_rango_se_recorta(self):
        spec = {"type": "number", "min": 0.0, "max": 3.0}
        b = ligadura("midi.cc.1.1", "speed", 1.0, 2.0)
        self.assertEqual(feedback.normalize(b, spec, 3.0), 1.0)
        self.assertEqual(feedback.normalize(b, spec, 0.0), 0.0)

    def test_low_igual_high_no_divide_por_cero(self):
        spec = {"type": "number", "min": 0.0, "max": 1.0}
        self.assertEqual(feedback.normalize(ligadura("midi.cc.1.1", "hue", 0.4, 0.4), spec, 0.4), 0.0)

    def test_booleano(self):
        spec = {"type": "bool"}
        b = ligadura("midi.note.1.60", "mirror", False, True)
        self.assertEqual(feedback.normalize(b, spec, True), 1.0)
        self.assertEqual(feedback.normalize(b, spec, False), 0.0)

    def test_enumerado_vale_uno_si_es_el_valor_alto(self):
        spec = {"type": "enum", "options": ["a", "b", "c"]}
        b = ligadura("midi.note.1.60", "mode", "a", "c")
        self.assertEqual(feedback.normalize(b, spec, "c"), 1.0)
        self.assertEqual(feedback.normalize(b, spec, "a"), 0.0)
        self.assertEqual(feedback.normalize(b, spec, "b"), 0.0)

    def test_valor_no_numerico_da_cero(self):
        spec = {"type": "number", "min": 0.0, "max": 1.0}
        b = ligadura("midi.cc.1.1", "hue", 0.0, 1.0)
        self.assertEqual(feedback.normalize(b, spec, None), 0.0)
        self.assertEqual(feedback.normalize(b, spec, "x"), 0.0)


class TrackerTest(unittest.TestCase):
    def test_primera_lectura_emite_todo(self):
        t = feedback.Tracker()
        st = estado({"hue": 0.5, "speed": 1.5}, [ligadura("midi.cc.1.1", "hue"),
                                                 ligadura("midi.cc.1.2", "speed", 0.0, 3.0)])
        cambios = t.changes(st)
        self.assertEqual(sorted((c[0], c[1]) for c in cambios),
                         [("hue", "midi.cc.1.1"), ("speed", "midi.cc.1.2")])
        for param, source, valor in cambios:
            self.assertAlmostEqual(valor, 0.5)

    def test_sin_cambios_no_emite(self):
        t = feedback.Tracker()
        st = estado({"hue": 0.5}, [ligadura("midi.cc.1.1", "hue")])
        t.changes(st)
        self.assertEqual(t.changes(st), [])

    def test_cambio_pequeno_bajo_umbral_no_emite(self):
        t = feedback.Tracker(eps=0.01)
        b = [ligadura("midi.cc.1.1", "hue")]
        t.changes(estado({"hue": 0.500}, b))
        self.assertEqual(t.changes(estado({"hue": 0.505}, b)), [])
        self.assertEqual(len(t.changes(estado({"hue": 0.52}, b))), 1)

    def test_el_umbral_compara_con_lo_ultimo_enviado_no_con_lo_ultimo_visto(self):
        # deriva lenta: 0.500 -> 0.506 -> 0.512 acaba emitiendo
        t = feedback.Tracker(eps=0.01)
        b = [ligadura("midi.cc.1.1", "hue")]
        t.changes(estado({"hue": 0.500}, b))
        self.assertEqual(t.changes(estado({"hue": 0.506}, b)), [])
        self.assertEqual(len(t.changes(estado({"hue": 0.512}, b))), 1)

    def test_un_parametro_con_varias_ligaduras(self):
        t = feedback.Tracker()
        st = estado({"hue": 1.0}, [ligadura("midi.cc.1.1", "hue"), ligadura("osc.mix.bass", "hue")])
        self.assertEqual(sorted(c[1] for c in t.changes(st)), ["midi.cc.1.1", "osc.mix.bass"])

    def test_ignora_fuentes_que_no_son_de_salida(self):
        t = feedback.Tracker()
        st = estado({"hue": 1.0}, [ligadura("audio.bass", "hue"), ligadura("lfo.1", "hue"),
                                   ligadura("gpio.17", "hue")])
        self.assertEqual(t.changes(st), [])

    def test_ignora_parametro_inexistente_en_valores(self):
        t = feedback.Tracker()
        st = estado({}, [ligadura("midi.cc.1.1", "hue")])
        self.assertEqual(t.changes(st), [])

    def test_no_devuelve_lo_que_el_hub_acaba_de_recibir(self):
        # a motorized fader sends its position: it is not returned (avoids loops)
        t = feedback.Tracker(eps=0.004)
        b = [ligadura("midi.cc.1.1", "hue")]
        st = estado({"hue": 0.5}, b)
        self.assertEqual(t.changes(st, recent={"midi.cc.1.1": 0.5}), [])
        # if the received value truly differs from the current one, it is reflected
        st2 = estado({"hue": 0.9}, b)
        self.assertEqual(len(t.changes(st2, recent={"midi.cc.1.1": 0.5})), 1)

    def test_parametros_de_salida(self):
        t = feedback.Tracker()
        st = estado({}, [ligadura("midi.cc.1.9", "outputs.0.opacity", 0.0, 2.0)],
                    output_values={"outputs.0.opacity": 1.0},
                    output_schema={"outputs.0.opacity": {"type": "number", "min": 0.0, "max": 2.0}})
        cambios = t.changes(st)
        self.assertEqual(len(cambios), 1)
        self.assertAlmostEqual(cambios[0][2], 0.5)

    def test_estado_roto_no_lanza(self):
        t = feedback.Tracker()
        for st in (None, {}, {"show": None}, {"show": {"bindings": "x"}},
                   {"show": {"bindings": [None, 3, {"source": 1}]}, "values": {}, "schema": {}}):
            self.assertEqual(t.changes(st), [])

    def test_reset_vuelve_a_emitir(self):
        t = feedback.Tracker()
        st = estado({"hue": 0.5}, [ligadura("midi.cc.1.1", "hue")])
        t.changes(st)
        t.reset()
        self.assertEqual(len(t.changes(st)), 1)


class MensajesTest(unittest.TestCase):
    def test_midi_y_osc_a_partir_del_estado(self):
        t = feedback.Tracker()
        st = estado({"hue": 1.0, "speed": 0.0}, [ligadura("midi.cc.1.1", "hue"),
                                                 ligadura("midi.note.1.60", "mirror", False, True),
                                                 ligadura("osc.mix.bass", "speed", 0.0, 3.0)])
        st["values"]["mirror"] = True
        midi, osc = feedback.messages(t.changes(st), midi=True, osc=True)
        self.assertEqual(sorted(midi), sorted([bytes([0xB0, 1, 127]), bytes([0x90, 60, 127])]))
        self.assertEqual(sorted(osc), sorted([feedback.encode_osc("/kuboshow/hue", 1.0),
                                              feedback.encode_osc("/kuboshow/mirror", 1.0),
                                              feedback.encode_osc("/kuboshow/speed", 0.0)]))

    def test_banderas(self):
        t = feedback.Tracker()
        st = estado({"hue": 1.0}, [ligadura("midi.cc.1.1", "hue")])
        cambios = t.changes(st)
        self.assertEqual(feedback.messages(cambios, midi=False, osc=True)[0], [])
        self.assertEqual(feedback.messages(cambios, midi=True, osc=False)[1], [])

    def test_osc_nombra_por_parametro_con_barras(self):
        cambios = [("outputs.0.opacity", "midi.cc.1.9", 0.5)]
        _, osc = feedback.messages(cambios, midi=False, osc=True)
        self.assertEqual(osc, [feedback.encode_osc("/kuboshow/outputs/0/opacity", 0.5)])

    def test_osc_no_repite_un_parametro_con_varias_ligaduras(self):
        cambios = [("hue", "midi.cc.1.1", 0.5), ("hue", "osc.mix.bass", 0.5)]
        _, osc = feedback.messages(cambios, midi=False, osc=True)
        self.assertEqual(len(osc), 1)


class SalidaTest(unittest.TestCase):
    def test_osc_udp_inyectable(self):
        enviados = []

        class Socket:
            def sendto(self, data, addr):
                enviados.append((data, addr))

        out = feedback.OscOut("127.0.0.1", 9001, sock=Socket())
        out.send(b"x")
        self.assertEqual(enviados, [(b"x", ("127.0.0.1", 9001))])

    def test_midi_amidi_inyectable(self):
        llamadas = []
        out = feedback.MidiOut("hw:1,0,0", run=lambda cmd, **kw: llamadas.append(cmd), opener=None)
        out.send(bytes([0xB0, 7, 127]))
        self.assertEqual(llamadas, [["amidi", "-p", "hw:1,0,0", "-S", "B0 07 7F"]])

    def test_midi_sin_puerto_no_llama(self):
        llamadas = []
        out = feedback.MidiOut(None, run=lambda cmd, **kw: llamadas.append(cmd))
        out.send(bytes([0xB0, 7, 127]))
        self.assertEqual(llamadas, [])

    def test_midi_un_fallo_no_propaga(self):
        def run(cmd, **kw):
            raise OSError("no amidi")
        out = feedback.MidiOut("hw:1,0,0", run=run, opener=None)
        out.send(bytes([0xB0, 7, 127]))  # no lanza
        self.assertEqual(out.errors, 1)


class IntegracionTest(unittest.TestCase):
    """Real Store -> Tracker -> hub.feedback_step -> fake outputs."""

    def setUp(self):
        from show import Store
        self.store = Store()
        self.store.configure({"duration": 1, "loop": False, "base": {"mix": 0.5, "material": "weave"},
                              "bindings": [{"source": "midi.cc.1.7", "param": "mix", "low": 0.2, "high": 0.6},
                                           {"source": "midi.note.1.5", "param": "material",
                                            "low": "weave", "high": "cobre"}]})
        self.tracker = feedback.Tracker()
        self.midi, self.osc, self.sent = [], [], {}

        class Out:
            def __init__(self, lista):
                self.lista = lista

            def send(self, data):
                self.lista.append(data)

        self.m, self.o = Out(self.midi), Out(self.osc)

    def paso(self):
        import hub
        return hub.feedback_step(self.tracker, self.store.state(), self.sent, self.m, self.o)

    def test_primer_paso_lleva_el_estado_al_controlador(self):
        self.paso()
        self.assertEqual(self.midi, [bytes([0xB0, 7, 95]) + bytes([0x80, 5, 0])])
        self.assertEqual(sorted(self.osc), sorted([feedback.encode_osc("/kuboshow/mix", 0.75),
                                                   feedback.encode_osc("/kuboshow/material", 0.0)]))

    def test_cambio_desde_la_interfaz_llega_al_led(self):
        self.paso()
        del self.midi[:], self.osc[:]
        self.store.update({"mix": 0.6, "material": "cobre"})
        self.paso()
        self.assertEqual(self.midi, [bytes([0xB0, 7, 127]) + bytes([0x90, 5, 127])])
        self.paso()  # no changes: silence
        self.assertEqual(len(self.midi), 1)

    def test_lo_que_manda_el_controlador_no_rebota(self):
        self.paso()
        del self.midi[:], self.osc[:]
        self.store.input({"source": "midi.cc.1.7", "value": 1.0})
        self.sent["midi.cc.1.7"] = 1.0  # what the hub's Sender records
        self.paso()
        self.assertEqual(self.midi, [])

    def test_volver_al_valor_anterior_si_la_interfaz_movio_el_fader(self):
        self.sent["midi.cc.1.7"] = 0.25  # the controller was at 0.25 (mix=0.3)
        self.store.update({"mix": 0.3})
        self.paso()
        self.store.update({"mix": 0.6})
        self.paso()  # the motorized fader goes to 1.0
        del self.midi[:]
        self.store.update({"mix": 0.3})  # and returns to the value that the hub received at the beginning
        self.paso()
        self.assertEqual(self.midi, [bytes([0xB0, 7, 32])])


class HubRealTest(unittest.TestCase):
    """hub.py as a process, against the real HTTP server with a Store, and a UDP receiver."""

    def test_osc_out_de_extremo_a_extremo(self):
        import os
        import socket
        import subprocess
        import sys
        import threading
        import time
        from http.server import ThreadingHTTPServer
        from operator_access import Access
        from desk import Handler
        from show import Store

        aqui = os.path.dirname(os.path.abspath(__file__))
        rx = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        rx.bind(("127.0.0.1", 0))
        rx.settimeout(0.2)
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.store = Store()
            server.access = Access("t" * 30)
            server.store.configure({"duration": 1, "loop": False, "base": {"mix": 0.5},
                                    "bindings": [{"source": "midi.cc.1.7", "param": "mix", "low": 0.0, "high": 1.0}]})
            threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01}, daemon=True).start()
            hub = subprocess.Popen(
                [sys.executable, os.path.join(aqui, "hub.py"), "--url", "http://127.0.0.1:%d" % server.server_port,
                 "--osc-out", "127.0.0.1:%d" % rx.getsockname()[1]],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            try:
                def recibe(valor_esperado):
                    fin = time.time() + 5
                    while time.time() < fin:
                        try:
                            data, _ = rx.recvfrom(512)
                        except socket.timeout:
                            continue
                        if data == feedback.encode_osc("/kuboshow/mix", valor_esperado):
                            return True
                    return False

                self.assertTrue(recibe(0.5), "the initial state did not arrive")
                server.store.update({"mix": 0.9})
                self.assertTrue(recibe(0.9), "the change made from the interface did not arrive")
            finally:
                hub.kill()
                hub.wait()
                server.shutdown()
                rx.close()


if __name__ == "__main__":
    unittest.main()
