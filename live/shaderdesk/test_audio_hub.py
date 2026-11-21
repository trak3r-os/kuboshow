"""Audio band sources (audio.b1..b8) and the batched /api/input path used by the hub."""
import json
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

import hub
import rutas
from model import source_ok
from show import Store


class Srv:
    def __init__(self, store, allow_batch=True):
        self.store = store
        self.allow_batch = allow_batch


class TestSources(unittest.TestCase):
    def test_band_sources(self):
        for i in range(1, 9):
            self.assertTrue(source_ok("audio.b%d" % i))
        for bad in ("audio.b0", "audio.b9", "audio.b", "audio.b01", "audio.b1.x", "audio.B1"):
            self.assertFalse(source_ok(bad), bad)

    def test_band_binds_to_a_parameter(self):
        s = Store(clock=time.monotonic)
        doc = s.state()["show"]
        doc["bindings"] = [{"source": "audio.b3", "param": "mando1", "low": 0.0, "high": 1.0}]
        s.configure(doc)
        s.input({"source": "audio.b3", "value": 0.75})
        self.assertAlmostEqual(s.state()["values"]["mando1"], 0.75, places=3)


class TestAudioPresets(unittest.TestCase):
    def test_band_presets_exist(self):
        import audio_presets
        for ident in ("warp_drive", "twister_bands", "bob_pulse"):
            self.assertIn(ident, audio_presets.PRESETS)


class TestBandUniforms(unittest.TestCase):
    def test_sources_o1_o8(self):
        for i in range(1, 9):
            self.assertTrue(source_ok("audio.o%d" % i))
        for bad in ("audio.o0", "audio.o9", "audio.o01"):
            self.assertFalse(source_ok(bad))

    def test_snapshot_exposes_bands_and_onsets_and_they_expire(self):
        now = [100.0]
        s = Store(clock=lambda: now[0])
        snap = s.snapshot()
        self.assertEqual([snap["iBand%d" % i] for i in range(1, 9)], [0.0] * 8)
        s.input({"source": "audio.b3", "value": 0.6})
        s.input({"source": "audio.o5", "value": 0.9})
        snap = s.snapshot()
        self.assertAlmostEqual(snap["iBand3"], 0.6)
        self.assertAlmostEqual(snap["iOnset5"], 0.9)
        self.assertEqual(snap["iBand1"], 0.0)
        now[0] += s.BAND_WINDOW + 0.1
        snap = s.snapshot()
        self.assertEqual(snap["iBand3"], 0.0)
        self.assertEqual(snap["iOnset5"], 0.0)


class TestBatchRoute(unittest.TestCase):
    def setUp(self):
        self.srv = Srv(Store(clock=time.monotonic))

    def post(self, payload):
        return rutas.ejecutar(rutas.RUTAS_POST["/api/input"], self.srv, payload)

    def test_single_event_still_works(self):
        self.assertEqual(self.post({"source": "audio.bass", "value": 0.4}), (200, {"ok": True}))

    def test_batch_applies_all(self):
        ev = [{"source": "audio.b%d" % i, "value": i / 10} for i in range(1, 9)]
        code, body = self.post({"events": ev})
        self.assertEqual((code, body["applied"], body["rejected"]), (200, 8, 0))
        self.assertEqual(self.srv.store.state()["inputs"]["audio.b4"], 0.4)

    def test_bad_events_do_not_block_the_rest(self):
        ev = [{"source": "audio.nope", "value": 0.1}, {"source": "audio.b1", "value": 2},
              "junk", {"source": "audio.b2", "value": 0.5}]
        code, body = self.post({"events": ev})
        self.assertEqual((code, body["applied"], body["rejected"]), (200, 1, 3))

    def test_all_bad_or_wrong_shape_is_400(self):
        for payload in ({"events": []}, {"events": "x"}, {"events": [{"source": "x", "value": 0}]},
                        {"events": [{"source": "audio.b1", "value": 0.1}] * (rutas.MAX_BATCH + 1)}):
            self.assertEqual(self.post(payload)[0], 400, payload)


class _Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        srv = self.server
        srv.requests.append(body)
        if "events" in body and not srv.allow_batch:
            self.send_response(400)
            self.end_headers()
            self.wfile.write(b'{"error": "invalid source"}')
            return
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"ok": true}')


class TestSenderBatching(unittest.TestCase):
    def serve(self, allow_batch):
        httpd = HTTPServer(("127.0.0.1", 0), _Handler)
        httpd.requests, httpd.allow_batch = [], allow_batch
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.server_close)
        self.addCleanup(httpd.shutdown)
        return httpd

    def wait(self, cond):
        for _ in range(200):
            if cond():
                return True
            time.sleep(0.01)
        return False

    def test_many_sources_travel_in_one_request(self):
        httpd = self.serve(True)
        snd = hub.Sender("http://127.0.0.1:%d" % httpd.server_port)
        self.addCleanup(setattr, snd, "stop", True)
        with snd.lock:  # queue everything atomically so one cycle sees them all
            for i in range(1, 9):
                snd.pending["audio.b%d" % i] = i / 10
            for k in ("audio.bass", "audio.mid", "audio.high", "audio.rms", "audio.beat"):
                snd.pending[k] = 0.5
        self.assertTrue(self.wait(lambda: len(snd.sent) == 13))
        self.assertEqual(len(httpd.requests), 1)
        self.assertEqual(len(httpd.requests[0]["events"]), 13)

    def test_falls_back_to_single_events_on_an_older_desk(self):
        httpd = self.serve(False)
        snd = hub.Sender("http://127.0.0.1:%d" % httpd.server_port)
        self.addCleanup(setattr, snd, "stop", True)
        with snd.lock:
            snd.pending.update({"audio.bass": 0.3, "audio.mid": 0.6})
        self.assertTrue(self.wait(lambda: len(snd.sent) == 2))
        self.assertFalse(snd.batch)
        self.assertEqual(snd.sent["audio.mid"], 0.6)
        self.assertTrue(any("source" in r for r in httpd.requests))

    def test_unchanged_values_are_not_resent(self):
        httpd = self.serve(True)
        snd = hub.Sender("http://127.0.0.1:%d" % httpd.server_port)
        self.addCleanup(setattr, snd, "stop", True)
        snd.push("audio.b1", 0.5)
        self.assertTrue(self.wait(lambda: "audio.b1" in snd.sent))
        n = len(httpd.requests)
        snd.push("audio.b1", 0.5001)
        time.sleep(0.15)
        self.assertEqual(len(httpd.requests), n)


if __name__ == "__main__":
    unittest.main()
