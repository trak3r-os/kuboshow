"""Pruebas de la integracion de los disparadores por evento (triggers.py) en la mesa.

Cubren: validate() del documento (clave "triggers"), Store (set_triggers, input, snapshot/tick,
acciones y reversion, guardado y carga de proyectos) y la ruta HTTP POST /api/triggers de desk.py.
"""
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import desk
from model import validate
from show import Store


def regla(rid="r1", source="audio.beat", cond=None, action=None, **extra):
    r = {"id": rid, "source": source,
         "cond": cond or {"type": "rise"},
         "action": action or {"type": "set", "param": "hue", "value": 0.9}}
    r.update(extra)
    return r


def pulso(store, source="audio.beat"):
    store.input({"source": source, "value": 0.0})
    store.input({"source": source, "value": 1.0})


class TestValidate(unittest.TestCase):
    def test_por_defecto_lista_vacia(self):
        self.assertEqual(validate({})["triggers"], [])

    def test_se_normaliza(self):
        doc = validate({"triggers": [regla()]})
        r = doc["triggers"][0]
        self.assertEqual(r["id"], "r1")
        self.assertTrue(r["enabled"])
        self.assertEqual(r["cooldown"], 0.0)
        self.assertEqual(r["duration"], 0.0)
        self.assertEqual(r["cond"]["type"], "rise")

    def test_invalido(self):
        for malo in ("x", [regla(source="nada")], [regla(), regla()],
                     [regla(action={"type": "set", "param": "noexiste", "value": 1})]):
            with self.assertRaises(ValueError):
                validate({"triggers": malo})


class TestStore(unittest.TestCase):
    def setUp(self):
        self.t = [100.0]
        self.s = Store(clock=lambda: self.t[0])

    def valores(self):
        return self.s.snapshot()

    def test_set_triggers_devuelve_estado(self):
        st = self.s.set_triggers([regla()])
        self.assertEqual(st["show"]["triggers"][0]["id"], "r1")
        self.assertEqual(st["triggerState"], [{"id": "r1", "count": 0, "last": None, "ago": None}])

    def test_set_triggers_invalido_conserva_las_anteriores(self):
        self.s.set_triggers([regla()])
        with self.assertRaises(ValueError):
            self.s.set_triggers([regla(source="nada")])
        self.assertEqual(self.s.state()["show"]["triggers"][0]["id"], "r1")

    def test_set_param(self):
        self.s.set_triggers([regla()])
        self.assertNotEqual(self.valores()["hue"], 0.9)
        pulso(self.s)
        self.assertEqual(self.valores()["hue"], 0.9)
        self.assertEqual(self.s.state()["triggerState"][0]["count"], 1)

    def test_ago_cuenta_segundos_desde_el_ultimo_disparo(self):
        self.s.set_triggers([regla()])
        pulso(self.s)
        self.t[0] += 3.0
        ago = self.s.state()["triggerState"][0]["ago"]
        self.assertAlmostEqual(ago, 3.0, places=3)

    def test_accion_image_cambia_la_imagen_del_deck(self):
        self.s.set_triggers([regla(action={"type": "image", "name": "cobre"})])
        pulso(self.s)
        self.assertEqual(self.valores()["image"], "cobre")

    def test_solo_actua_con_su_fuente(self):
        self.s.set_triggers([regla()])
        pulso(self.s, "audio.bass")
        self.assertNotEqual(self.valores()["hue"], 0.9)

    def test_accion_shader(self):
        self.s.set_triggers([regla(action={"type": "shader", "id": "plasma"})])
        pulso(self.s)
        self.assertEqual(self.s.state()["shader"], "plasma")
        self.assertEqual(self.s.snapshot()["shader"], "plasma")

    def test_accion_layer(self):
        casos = [("deckA", True, 0.0), ("deckB", True, 1.0), ("deckA", False, 1.0), ("deckB", False, 0.0)]
        for capa, show, mix in casos:
            s = Store(clock=lambda: self.t[0])
            s.set_triggers([regla(action={"type": "layer", "layer": capa, "show": show})])
            pulso(s)
            self.assertEqual(s.snapshot()["mix"], mix, (capa, show))

    def test_accion_object_y_text(self):
        self.s.set_triggers([
            regla("o", "audio.beat", action={"type": "object", "name": "torus"}),
            regla("t", "audio.beat", action={"type": "text", "value": "Hola"}),
        ])
        pulso(self.s)
        v = self.valores()
        self.assertEqual(v["model"], "torus")
        self.assertEqual(v["text"], "Hola")

    def test_object_desconocido_no_rompe_input(self):
        self.s.set_triggers([regla(action={"type": "object", "name": "no_existe_xyz"})])
        pulso(self.s)   # no debe lanzar
        self.assertNotEqual(self.valores()["model"], "no_existe_xyz")

    def test_duracion_revierte_al_valor_anterior(self):
        self.s.update({"hue": 0.2})
        self.s.set_triggers([regla(duration=2.0)])
        pulso(self.s)
        self.assertEqual(self.valores()["hue"], 0.9)
        self.t[0] += 1.0
        self.assertEqual(self.valores()["hue"], 0.9)
        self.t[0] += 2.0
        self.assertEqual(self.valores()["hue"], 0.2)

    def test_reversion_sin_override_previo_vuelve_a_la_base(self):
        base = self.valores()["hue"]
        self.s.set_triggers([regla(duration=1.0)])
        pulso(self.s)
        self.t[0] += 5.0
        self.assertEqual(self.valores()["hue"], base)

    def test_reversion_de_shader(self):
        antes = self.s.state()["shader"]
        self.s.set_triggers([regla(action={"type": "shader", "id": "plasma"}, duration=1.0)])
        pulso(self.s)
        self.assertEqual(self.s.snapshot()["shader"], "plasma")
        self.t[0] += 3.0
        self.assertEqual(self.s.snapshot()["shader"], antes)

    def test_dos_disparos_seguidos_revierten_al_original(self):
        base = self.valores()["hue"]
        self.s.set_triggers([regla(duration=5.0)])
        pulso(self.s)
        pulso(self.s)
        self.t[0] += 10.0
        self.assertEqual(self.valores()["hue"], base)

    def test_configure_y_proyecto_conservan_triggers(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(data=d, clock=lambda: self.t[0])
            s.configure({"triggers": [regla("a"), regla("b", source="midi.note.1.36")]})
            self.assertEqual([r["id"] for r in s.state()["show"]["triggers"]], ["a", "b"])
            s.project({"action": "save", "name": "demo_trig"})
            s.set_triggers([])
            s.project({"action": "load", "name": "demo_trig"})
            self.assertEqual([r["id"] for r in s.state()["show"]["triggers"]], ["a", "b"])
            pulso(s)   # tras cargar, el motor esta activo
            self.assertEqual(s.snapshot()["hue"], 0.9)

    def test_configure_sustituye_el_motor(self):
        self.s.set_triggers([regla()])
        self.s.configure({"triggers": []})
        pulso(self.s)
        self.assertNotEqual(self.valores()["hue"], 0.9)
        self.assertEqual(self.s.state()["triggerState"], [])


class TestHttp(unittest.TestCase):
    def setUp(self):
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), desk.Handler)
        self.httpd.store = Store()
        self.th = threading.Thread(target=self.httpd.serve_forever, daemon=True)
        self.th.start()
        self.base = "http://127.0.0.1:%d" % self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def post(self, ruta, cuerpo):
        req = urllib.request.Request(self.base + ruta, data=json.dumps(cuerpo).encode(),
                                     headers={"Content-Type": "application/json"}, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=5) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read())

    def test_post_triggers(self):
        code, body = self.post("/api/triggers", {"rules": [regla()]})
        self.assertEqual(code, 200)
        self.assertEqual(body["show"]["triggers"][0]["id"], "r1")
        self.post("/api/input", {"source": "audio.beat", "value": 0})
        self.post("/api/input", {"source": "audio.beat", "value": 1})
        with urllib.request.urlopen(self.base + "/api/state", timeout=5) as r:
            st = json.loads(r.read())
        self.assertEqual(st["values"]["hue"], 0.9)
        self.assertEqual(st["triggerState"][0]["count"], 1)

    def test_post_triggers_invalido(self):
        code, body = self.post("/api/triggers", {"rules": [regla(source="nada")]})
        self.assertEqual(code, 400)
        self.assertIn("error", body)
        code, _ = self.post("/api/triggers", {"sin_reglas": 1})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
