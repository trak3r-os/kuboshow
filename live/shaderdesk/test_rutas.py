import unittest
from types import SimpleNamespace
import game_api  # noqa: F401  (registers its route, as the desk does)
import rutas
from rutas import HttpError, RUTAS_POST, ejecutar, ruta_post

class Store:
    def __init__(self): self.calls = []; self.preview = SimpleNamespace(set_enabled=lambda v: self.calls.append(("preview", v)))
    def state(self): return {"estado": len(self.calls)}
    def _c(self, n, p):
        self.calls.append((n, p))
        if p == "valor": raise ValueError("v")
        return {"r": n}
    def update(self, p): self._c("update", p)
    def transport(self, p): self._c("transport", p)
    def configure(self, p): self._c("configure", p)
    def project(self, p): self._c("project", p)
    def output(self, p): self._c("output", p)
    def zone_cue(self, p): return self._c("zone-cue", p)
    def input(self, p): return self._c("input", p)
    def demo(self, n): return self._c("demo", n)
    def audio_preset(self, ident): return self._c("audio-preset", ident)
    def set_triggers(self, r): return self._c("triggers", r)
    def import_video_project(self, i): return self._c("escaletas", i)
    def history(self, p): return self._c("history", p)
    def quality(self, p): return self._c("quality", p)
    def tempo(self, p): return self._c("tempo", p)
    def scene(self, p): return self._c("scene", p)
    def set_shader(self, s): self._c("shader", s)

class Hub:
    def __init__(self): self.log = []
    def status(self): return {"s": 1}
    def start(self): self.log.append("start")
    def stop(self): self.log.append("stop")
    def restart(self): self.log.append("restart")
    def set_config(self, c): self.log.append(c); return {"c": c}

def srv(hub=None): return SimpleNamespace(store=Store(), **({"hubctl": hub} if hub else {}))

class Pruebas(unittest.TestCase):
    def test_rutas_registradas(self):
        esperadas = {"/api/update", "/api/transport", "/api/input", "/api/configure", "/api/project", "/api/shader",
                     "/api/output", "/api/demo", "/api/hub", "/api/triggers", "/api/launchpad", "/api/banner", "/api/escaletas", "/api/overlay", "/api/history",
                     "/api/zone-cue",
                     "/api/quality", "/api/recovery", "/api/tempo", "/api/scene", "/api/morph", "/api/layers", "/api/preview", "/api/record", "/api/audio-preset",
                     "/api/av-output", "/api/venue", "/api/link", "/api/midi-clock", "/api/performance", "/api/timecode", "/api/exports", "/api/demo-stage",
                     "/api/shader/import", "/api/shader/delete", "/api/brand/zones", "/api/brand/delete",
                     "/api/images/delete", "/api/play", "/api/pads", "/api/amiga", "/api/facade", "/api/prepare", "/api/touch",
                     "/api/game/control", "/api/creatures", "/api/camera"}
        self.assertEqual(set(RUTAS_POST), esperadas)

    def test_ejecutar(self):
        self.assertEqual(ejecutar(lambda s, p: {"a": 1}, None, {}), (200, {"a": 1}))
        def v(s, p): raise ValueError("mal")
        self.assertEqual(ejecutar(v, None, {}), (400, {"error": "mal"}))
        def h(s, p): raise HttpError(404, "nada")
        self.assertEqual(ejecutar(h, None, {}), (404, {"error": "nada"}))
        def x(s, p): raise RuntimeError("secreto")
        self.assertEqual(ejecutar(x, None, {}), (500, {"error": "internal error"}))

    def test_decorador(self):
        antes = dict(RUTAS_POST)
        try:
            @ruta_post("/api/zzz")
            def f(s, p): return 1
            self.assertIs(RUTAS_POST["/api/zzz"], f)
            self.assertEqual(f(None, {}), 1)
        finally:
            RUTAS_POST.clear(); RUTAS_POST.update(antes)

    def test_rutas_con_estado(self):
        for ruta, nombre in (("update", "update"), ("transport", "transport"), ("configure", "configure"),
                             ("project", "project"), ("output", "output")):
            s = srv()
            self.assertEqual(RUTAS_POST["/api/" + ruta](s, {"k": 1}), {"estado": 1})
            self.assertEqual(s.store.calls, [(nombre, {"k": 1})])

    def test_rutas_directas(self):
        for ruta in ("input", "history", "quality", "tempo", "scene", "zone-cue"):
            s = srv()
            self.assertEqual(RUTAS_POST["/api/" + ruta](s, {"k": 1}), {"r": ruta})
        s = srv()
        self.assertEqual(RUTAS_POST["/api/demo"](s, {"name": "x"}), {"r": "demo"}); self.assertEqual(s.store.calls, [("demo", "x")])
        self.assertEqual(RUTAS_POST["/api/escaletas"](s, {"id": "i"}), {"r": "escaletas"})
        self.assertEqual(RUTAS_POST["/api/audio-preset"](s, {"id": "aurora"}), {"r": "audio-preset"})
        self.assertEqual(s.store.calls[-1], ("audio-preset", "aurora"))

    def test_triggers(self):
        s = srv()
        with self.assertRaises(HttpError) as c: RUTAS_POST["/api/triggers"](s, {})
        self.assertEqual((c.exception.status, c.exception.mensaje), (400, "missing rules"))
        self.assertEqual(RUTAS_POST["/api/triggers"](s, {"rules": [1]}), {"r": "triggers"})

    def test_preview(self):
        s = srv()
        for malo in ({}, {"enabled": 1}, {"enabled": "x"}):
            with self.assertRaises(HttpError) as c: RUTAS_POST["/api/preview"](s, malo)
            self.assertEqual((c.exception.status, c.exception.mensaje), (400, "enabled must be a boolean"))
        self.assertEqual(s.store.calls, [])
        RUTAS_POST["/api/preview"](s, {"enabled": False}); self.assertEqual(s.store.calls, [("preview", False)])

    def test_hub(self):
        f = RUTAS_POST["/api/hub"]
        with self.assertRaises(HttpError) as c: f(srv(), {"action": "start"})
        self.assertEqual(c.exception.status, 503)
        h = Hub(); s = srv(h)
        self.assertEqual(f(s, {"config": {"a": 1}}), {"c": {"a": 1}})
        for a in ("start", "stop", "restart"): self.assertEqual(f(s, {"action": a}), {"s": 1})
        self.assertEqual(h.log, [{"a": 1}, "start", "stop", "restart"])
        with self.assertRaises(HttpError) as c: f(s, {"action": "x"})
        self.assertEqual(c.exception.status, 400)

    def test_shader(self):
        f = RUTAS_POST["/api/shader"]; s = srv()
        with self.assertRaises(HttpError) as c: f(s, {})
        self.assertEqual((c.exception.status, c.exception.mensaje), (400, "missing id"))
        for malo in (5, "../x", "Neon", ""):
            self.assertEqual(ejecutar(f, s, {"id": malo})[0], 400)
        code, body = ejecutar(f, s, {"id": "no_existe_zz"})
        self.assertEqual(code, 404); self.assertIn("no_existe_zz", body["error"])
        self.assertEqual(s.store.calls, [])
        import catalog
        ident = next(e["id"] for e in catalog.scan(rutas.SHADERS_DIR) if catalog.runnable(e))
        self.assertEqual(f(s, {"id": ident}), {"estado": 1}); self.assertEqual(s.store.calls, [("shader", ident)])

if __name__ == "__main__": unittest.main()
