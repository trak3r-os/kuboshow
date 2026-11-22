"""The hub re-sends a still-reporting source now and then so a quiet input stays visible on the desk."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import hub


class _Collector(BaseHTTPRequestHandler):
    got = []

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        type(self).got.extend((e["source"], e["value"]) for e in body["events"])
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *a):
        pass


class Keepalive(unittest.TestCase):
    def setUp(self):
        _Collector.got = []
        self.httpd = HTTPServer(("127.0.0.1", 0), _Collector)
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.url = "http://127.0.0.1:%d" % self.httpd.server_address[1]

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def _count(self, sender, source, seconds):
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            sender.push(source, 0.0)
            time.sleep(0.01)
        return sum(1 for k, _ in _Collector.got if k == source)

    def test_unchanged_value_is_resent_after_keepalive(self):
        s = hub.Sender(self.url)
        s.keepalive = 0.3
        try:
            n = self._count(s, "audio.b1", 1.0)
        finally:
            s.stop = True
        self.assertGreaterEqual(n, 3)
        self.assertLessEqual(n, 5)

    def test_default_keepalive_does_not_flood(self):
        s = hub.Sender(self.url)
        try:
            n = self._count(s, "audio.b2", 0.6)
        finally:
            s.stop = True
        self.assertEqual(n, 1)

    def test_source_that_stopped_reporting_is_not_resent(self):
        s = hub.Sender(self.url)
        s.keepalive = 0.2
        try:
            self._count(s, "audio.b3", 0.1)
            before = sum(1 for k, _ in _Collector.got if k == "audio.b3")
            time.sleep(0.8)
        finally:
            s.stop = True
        self.assertEqual(sum(1 for k, _ in _Collector.got if k == "audio.b3"), before)


if __name__ == "__main__":
    unittest.main()
