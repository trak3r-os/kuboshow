"""Acceso LAN con token, de invitado y sesión de operador."""
import http.client
import json
import stat
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from desk import Handler
from operator_access import Access, load_access
from show import Store

TOKEN = "prueba-" + "x" * 32


class AccessTest(unittest.TestCase):
    def test_access_is_off_by_default_even_on_the_lan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            access = load_access("0.0.0.0", root)
            self.assertFalse(access.enabled)
            self.assertTrue(access.authorized({}))
            self.assertFalse((root / ".operator-token").exists())

    def test_marker_file_turns_on_a_persistent_token_on_the_lan_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / ".operator-auth").touch()
            self.assertFalse(load_access("127.0.0.1", root).enabled)
            first = load_access("0.0.0.0", root)
            self.assertTrue(first.enabled)
            self.assertFalse(first.authorized({}))
            self.assertEqual(first.token, load_access("0.0.0.0", root).token)
            self.assertEqual(stat.S_IMODE((root / ".operator-token").stat().st_mode), 0o600)

    def test_token_file_turns_it_on_without_the_marker(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "token"
            self.assertTrue(load_access("0.0.0.0", tmp, path).enabled)
            self.assertTrue(load_access("127.0.0.1", tmp, path).enabled)

    def test_sesion_caduca_y_ratelimit(self):
        now = [0.]
        access = Access(TOKEN, clock=lambda: now[0], wall_clock=lambda: now[0])
        cookie = access.cookie().split(";", 1)[0]
        self.assertTrue(access.authorized({"Cookie": cookie}))
        self.assertFalse(access.authorized({"Cookie": cookie + "x"}))
        now[0] += 86400
        self.assertFalse(access.authorized({"Cookie": cookie}))
        for _ in range(8):
            self.assertTrue(access.allow("par", "login"))
        self.assertFalse(access.allow("par", "login"))
        now[0] += 61
        self.assertTrue(access.allow("par", "login"))

    def test_http_rol_invitado_y_escritura_con_token_o_cookie(self):
        with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
            server.store = Store()
            server.access = Access(TOKEN)
            thread = threading.Thread(target=server.serve_forever, kwargs={"poll_interval": .01})
            thread.start()
            try:
                conn = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=2)

                def request(method, path, data=None, headers=None):
                    conn.request(method, path, json.dumps(data) if data is not None else None, headers or {})
                    res = conn.getresponse()
                    return res.status, dict(res.getheaders()), json.loads(res.read())

                self.assertEqual(request("GET", "/api/state")[0], 200)
                for path in ("/api/input", "/api/update", "/api/hub", "/api/history", "/api/inexistente"):
                    self.assertEqual(request("POST", path, {})[0], 401)
                self.assertEqual(request("POST", "/api/login", {"token": "otro"})[0], 401)
                code, headers, _ = request("POST", "/api/login", {"token": TOKEN})
                self.assertEqual(code, 200)
                self.assertIn("HttpOnly", headers["Set-Cookie"])
                self.assertIn("SameSite=Strict", headers["Set-Cookie"])
                cookie = headers["Set-Cookie"].split(";", 1)[0]
                self.assertEqual(request("POST", "/api/update", {"hue": .75}, {"Cookie": cookie})[0], 200)
                bearer = {"Authorization": "Bearer " + TOKEN}
                self.assertEqual(request("POST", "/api/update", {"hue": .8}, bearer)[0], 200)
                self.assertEqual(request("POST", "/api/update", {"hue": .9},
                                         dict(bearer, Origin="https://ajeno.invalid"))[0], 403)
                self.assertEqual(server.store.snapshot()["hue"], .8)
                conn.close()
            finally:
                server.shutdown()
                thread.join()
