"""POST /api/shader: unknown or invalid ids should not give 500 nor change the state."""
import http.client
import json
import threading
import unittest
from http.server import ThreadingHTTPServer

import catalog
from desk import Handler, SHADERS_DIR
from operator_access import Access
from show import Store


class ApiShaderTest(unittest.TestCase):
    def setUp(self):
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.store = Store()
        self.server.access = Access(None)
        self.thread = threading.Thread(target=self.server.serve_forever, kwargs={"poll_interval": .01})
        self.thread.start()
        self.conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)

    def tearDown(self):
        self.conn.close()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def post(self, data):
        self.conn.request("POST", "/api/shader", json.dumps(data))
        res = self.conn.getresponse()
        return res.status, json.loads(res.read())

    def test_id_inexistente_da_404_con_mensaje_y_no_cambia_el_estado(self):
        antes = self.server.store.state()["shader"]
        status, body = self.post({"id": "no_existe_en_absoluto"})
        self.assertEqual(status, 404)
        self.assertIn("no_existe_en_absoluto", body["error"])
        self.assertEqual(self.server.store.state()["shader"], antes)

    def test_ids_mal_formados_dan_400_y_no_cambian_el_estado(self):
        antes = self.server.store.state()["shader"]
        for malo in ("../etc/passwd", "A B", "", 5, None, ["x"]):
            status, body = self.post({"id": malo})
            self.assertEqual(status, 400, malo)
            self.assertIn("error", body)
        status, _ = self.post({})
        self.assertEqual(status, 400)
        self.assertEqual(self.server.store.state()["shader"], antes)

    def test_id_del_catalogo_ejecutable_cambia_el_shader(self):
        entry = next(e for e in catalog.scan(SHADERS_DIR) if catalog.runnable(e))
        status, body = self.post({"id": entry["id"]})
        self.assertEqual(status, 200)
        self.assertEqual(body["shader"], entry["id"])

    def test_built_in_shader_can_be_chosen_again(self):
        entry = next(e for e in catalog.scan(SHADERS_DIR) if catalog.runnable(e))
        self.post({"id": entry["id"]})
        status, body = self.post({"id": "neon"})
        self.assertEqual((status, body["shader"]), (200, "neon"))


if __name__ == "__main__":
    unittest.main()
