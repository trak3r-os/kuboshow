"""Imported shaders (storage, routes, listing, compile queue) and the unmeasured shaders of the library."""
import hashlib
import http.client
import json
import os
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

import catalog
import decks
import desk
import rutas
import user_shaders
from desk import Handler
from operator_access import Access
from show import Store

CODE = "void mainImage(out vec4 c, in vec2 p) { c = vec4(1.0); }\n"


class Folder(unittest.TestCase):
    """A temporary data directory for the imports."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name) / "user_shaders"
        previous = catalog.user_dir()
        self.addCleanup(catalog.set_user_dir, previous)
        catalog.set_user_dir(self.folder)


class Storage(Folder):
    def test_save_never_overwrites_by_itself(self):
        user_shaders.save("user_a", CODE)
        with self.assertRaises(FileExistsError):
            user_shaders.save("user_a", "other")
        before = catalog.revision("user_a")
        user_shaders.save("user_a", CODE + "// new\n", overwrite=True)
        self.assertEqual(catalog.revision("user_a"), before + 1)
        self.assertEqual([p.name for p in self.folder.iterdir()], ["user_a.glsl"])

    def test_only_imported_ids_reach_the_disk(self):
        for bad in ("neon", "user_", "user_../x", "user_A", "../user_a", "user_a/b", "user_" + "a" * 60, None, 5):
            with self.subTest(bad), self.assertRaises(ValueError):
                user_shaders.delete(bad)

    def test_delete(self):
        user_shaders.save("user_a", CODE)
        self.assertTrue(user_shaders.delete("user_a"))
        self.assertFalse(user_shaders.delete("user_a"))

    def test_library_skips_links_junk_and_foreign_names(self):
        self.folder.mkdir()
        (self.folder / "user_ok.glsl").write_text("// Título: Fine\n" + CODE, encoding="utf-8")
        (self.folder / "user_binary.glsl").write_bytes(b"\xff\xfe")
        (self.folder / "other.glsl").write_text(CODE)
        os.symlink(self.folder / "user_ok.glsl", self.folder / "user_link.glsl")
        with mock.patch("builtins.print"):
            found = catalog.user_library()
        self.assertEqual([(e["id"], e["title"], e["measured"], e["user"]) for e in found],
                         [("user_ok", "Fine", False, True)])
        self.assertIsNone(catalog.find_entry(desk.SHADERS_DIR, "user_link"))

    def test_no_data_directory(self):
        catalog.set_user_dir(None)
        self.assertEqual(catalog.user_library(), [])
        with self.assertRaises(RuntimeError):
            user_shaders.path_for("user_a")


class Unmeasured(Folder):
    def build(self, listed, report):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        source = CODE.encode()
        sha = hashlib.sha256(source).hexdigest()
        for ident in ("new", "measured", "failed", "edited"):
            (root / (ident + ".glsl")).write_bytes(source)
        (root / "drm_720p60.json").write_text(json.dumps({"fps_minimo": 25, "shaders": {
            ident: {"fps_min": fps, "sha256": sha} for ident, fps in report.items()}}))
        if listed is not None:
            (root / "unmeasured.json").write_text(json.dumps({"shaders": {
                ident: {"sha256": sha if ident != "edited" else "old", **info} for ident, info in listed.items()}}))
        return root

    def test_listed_shaders_without_any_measurement(self):
        root = self.build({"new": {"gpu_ms": 34, "note": "GPU test"}, "measured": {"gpu_ms": 1}, "failed": {},
                           "edited": {}, "missing": {}}, {"measured": 30, "failed": 3})
        report = (root / "drm_720p60.json").read_bytes()
        found = catalog.unmeasured(root)
        self.assertEqual([(e["id"], e["drm_fps"], e["measured"], e["gpu_ms"], e["note"]) for e in found],
                         [("new", None, False, 34, "GPU test")])
        self.assertEqual([e["id"] for e in catalog.biblioteca_drm(root)], ["measured"])   # a failed one stays out
        self.assertEqual((root / "drm_720p60.json").read_bytes(), report)                  # never written

    def test_gpu_ms_is_optional_and_checked(self):
        for value in (None, "34", -1, float("inf"), True):
            root = self.build({"new": {"gpu_ms": value}}, {})
            self.assertIsNone(catalog.unmeasured(root)[0]["gpu_ms"], value)

    def test_missing_or_broken_file_lists_nothing(self):
        self.assertEqual(catalog.unmeasured(self.build(None, {})), [])
        root = self.build(None, {})
        for text in ("{", "[]", '{"shaders": 4}', "{}"):
            (root / "unmeasured.json").write_text(text)
            with mock.patch("builtins.print"):
                self.assertEqual(catalog.unmeasured(root), [], text)


class Desk(Folder):
    def setUp(self):
        super().setUp()
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.store = Store()
        self.server.access = Access(None)
        thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01})
        thread.start()
        self.addCleanup(thread.join)
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def request(self, method, path, data=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=10)
        self.addCleanup(conn.close)
        conn.request(method, path, None if data is None else json.dumps(data), headers or {})
        response = conn.getresponse()
        return response.status, json.loads(response.read())

    def load(self, **extra):
        return self.request("POST", "/api/shader/import", {"code": CODE, "title": "My one", **extra})

    def test_headless_import_list_use_and_delete(self):
        status, body = self.load(author="Me", license="MIT")
        self.assertEqual((status, body["id"], body["compiled"]), (200, "user_my_one", False))
        self.assertIn("--headless", body["message"])
        listed = self.request("GET", "/api/shaders")[1]
        row = next(s for s in listed["shaders"] if s["id"] == "user_my_one")
        self.assertEqual((row["user"], row["measured"], row["drm_fps"], row["thumbnail"], row["runnable"]),
                         (True, False, None, None, True))
        self.assertTrue(all(s["measured"] for s in listed["shaders"] if not s.get("user")))
        self.assertTrue(all(row["measured"] is False for row in listed["unmeasured"]))
        status, state = self.request("POST", "/api/shader", {"id": "user_my_one"})
        self.assertEqual((status, state["shader"]), (200, "user_my_one"))
        status, reply = self.request("POST", "/api/agent/list_shaders", {"query": "My one"})
        self.assertEqual(reply["result"]["shaders"][0]["id"], "user_my_one")
        self.assertEqual(self.request("POST", "/api/shader/delete", {"id": "user_my_one"}),
                         (200, {"deleted": "user_my_one"}))
        self.assertEqual(self.request("POST", "/api/shader/delete", {"id": "user_my_one"})[0], 404)
        self.assertEqual(self.request("POST", "/api/shader", {"id": "user_my_one"})[0], 404)

    def test_overwrite_needs_confirmation(self):
        self.load()
        status, body = self.load()
        self.assertEqual(status, 409)
        self.assertIn("user_my_one", body["error"])
        self.assertEqual(self.load(overwrite=True)[0], 200)
        self.assertEqual(self.load(overwrite="yes")[0], 400)

    def test_dual_output_lists_no_unmeasured(self):
        self.server.dual_drm = True
        self.assertNotIn("unmeasured", self.request("GET", "/api/shaders")[1])

    def test_bad_requests(self):
        for payload in ({"title": "x"}, {"code": CODE}, {"code": "float a;", "title": "x"},
                        {"code": CODE, "title": "x", "path": "/etc"}, {"code": 4, "title": "x"}):
            status, body = self.request("POST", "/api/shader/import", payload)
            self.assertEqual(status, 400, payload)
            self.assertIn("error", body)
        for payload in ({}, {"id": "../x"}, {"id": "neon"}):
            self.assertEqual(self.request("POST", "/api/shader/delete", payload)[0], 400, payload)
        self.assertFalse(self.folder.exists())

    def test_operator_access_and_origin(self):
        for path in ("/api/shader/import", "/api/shader/delete"):
            status, _ = self.request("POST", path, {"id": "user_a"}, {"Origin": "http://evil.example"})
            self.assertEqual(status, 403, path)
        self.server.access = Access("t" * 30)
        for path in ("/api/shader/import", "/api/shader/delete"):
            self.assertEqual(self.request("POST", path, {"code": CODE, "title": "x"})[0], 401, path)
        self.assertFalse(self.folder.exists())

    def test_compile_errors_carry_the_pasted_line_and_save_nothing(self):
        def compiler(gl, source):
            raise RuntimeError("shader compile failed: 0:2(3): error: `b' undeclared")

        self.server.store.shader_compiler = queue = user_shaders.CompileQueue(compiler)
        stop = threading.Event()

        def renderer():
            while not stop.wait(.005):
                if queue.pending:
                    queue.service(None)

        thread = threading.Thread(target=renderer)
        thread.start()
        try:
            status, body = self.request("POST", "/api/shader/import",
                                        {"code": "void main() {\n gl_FragColor = vec4(b);\n}", "title": "x"})
            self.assertEqual(status, 400)
            self.assertIn("line 2: `b' undeclared", body["error"])
            self.assertFalse(self.folder.exists())
            queue._compiler = lambda gl, source: None
            status, body = self.load()
            self.assertEqual((status, body["compiled"], body["message"]), (200, True, "Saved and compiled."))
        finally:
            stop.set()
            thread.join()


class Queue(unittest.TestCase):
    def test_a_job_nobody_serves_is_withdrawn(self):
        queue = user_shaders.CompileQueue()
        self.assertIsNone(queue.check("x", wait=.01))
        self.assertFalse(queue.pending)
        queue.service(None)                     # nothing to do

    def test_a_crashing_compiler_does_not_reach_the_render_loop(self):
        def compiler(gl, source):
            raise KeyError()

        queue = user_shaders.CompileQueue(compiler)
        result = []
        thread = threading.Thread(target=lambda: result.append(queue.check("x", wait=5)))
        thread.start()
        while not queue.pending:
            thread.join(.001)
        queue.service(None)
        thread.join()
        self.assertEqual(result, [(False, "KeyError")])


class Deck(Folder):
    def test_the_deck_finds_imports_and_recompiles_a_replaced_one(self):
        user_shaders.save("user_a", CODE)
        neon = decks.Neon()
        self.assertEqual(neon._cargar("user_a"), CODE)
        built = []
        neon.gl = mock.MagicMock()
        neon._construir = lambda source: built.append(source) or len(built)
        neon._plan_nuevo = lambda ident, source: (None, neon._construir(source))
        neon._subir = lambda *a, **k: None
        ctx = mock.MagicMock(params={"shader": "user_a"}, n=0, fbo=1, ahora=0.0)

        def frame():
            ctx.n += 2                          # not consecutive: no crossfade
            neon.render(ctx)

        frame(), frame()
        self.assertEqual(len(built), 1)
        user_shaders.save("user_a", CODE + "// v2\n", overwrite=True)
        frame(), frame()
        self.assertEqual(built, [CODE, CODE + "// v2\n"])
        user_shaders.delete("user_a")
        frame()
        self.assertEqual(len(built), 2)          # keeps what is on screen


if __name__ == "__main__":
    unittest.main()
