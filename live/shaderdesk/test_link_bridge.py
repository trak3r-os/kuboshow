"""link_bridge.py: official Ableton Link C extension (abl_link) over ctypes, posted to the authenticated /api/link.

Contract:
  link_bridge.LinkUnavailable(RuntimeError)
  link_bridge.load_library(path=None) -> ctypes.CDLL; path, else $KUBOSHOW_LINK_LIB, else ctypes.util.find_library("abl_link");
      raises LinkUnavailable (clear message, nothing imported at module import time) when it cannot be loaded.
  link_bridge.AblLink(lib, bpm=120.0, quantum=4.0): lib is a loaded abl_link library or any object with the same
      abl_link_* functions; .open() enables Link, .sample() -> {"bpm", "beat", "peers"} captured from the app session
      state at abl_link_clock_micros, .close() disables and destroys everything (idempotent).
  link_bridge.Poster(url, token=None): callable(sample) -> bool; POST url + "/api/link" with
      "Authorization: Bearer <token>" when a token is given; never raises (False on any error).
  link_bridge.run(source, post, rate=20.0, stop=None, sleep=time.sleep): sample/post loop until stop() is true;
      a failing post never stops the loop.
  link_bridge.main(argv): --url --lib --quantum --rate; the token comes from $KUBOSHOW_OPERATOR_TOKEN (never argv).
"""
import ctypes
import json
import os
import threading
import time
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from types import SimpleNamespace

import link_bridge
from link_bridge import AblLink, LinkUnavailable, Poster, load_library, run


def fake_lib(log):
    def record(name, result=None):
        def function(*args):
            log.append((name,) + args)
            return result
        return function
    lib = SimpleNamespace(
        abl_link_create=record("create", "LINK"), abl_link_destroy=record("destroy"),
        abl_link_enable=record("enable"), abl_link_num_peers=record("peers", 2),
        abl_link_clock_micros=record("clock", 5_000_000), abl_link_create_session_state=record("new_state", "STATE"),
        abl_link_destroy_session_state=record("free_state"), abl_link_capture_app_session_state=record("capture"),
        abl_link_tempo=record("tempo", 128.0), abl_link_beat_at_time=record("beat", 12.5))
    return lib


class AblLinkTest(unittest.TestCase):
    def test_sample_uses_the_session_state_at_the_link_clock(self):
        log = []
        link = AblLink(fake_lib(log), bpm=100.0, quantum=4.0)
        link.open()
        self.assertEqual(link.sample(), {"bpm": 128.0, "beat": 12.5, "peers": 2})
        names = [entry[0] for entry in log]
        self.assertEqual(names[:3], ["create", "new_state", "enable"])
        self.assertEqual(log[0][1], 100.0)
        self.assertIn(("beat", "STATE", 5_000_000, 4.0), log)
        self.assertLess(names.index("capture"), names.index("beat"))
        self.assertTrue(any(entry[0] == "enable" and entry[-1] is True for entry in log))

    def test_close_is_idempotent_and_releases_everything(self):
        log = []
        link = AblLink(fake_lib(log))
        link.open()
        link.close()
        link.close()
        names = [entry[0] for entry in log]
        self.assertEqual(names.count("destroy"), 1)
        self.assertEqual(names.count("free_state"), 1)
        self.assertIn(("enable", "LINK", False), log)
        with self.assertRaises(RuntimeError):
            link.sample()

    def test_missing_library_is_a_clear_optional_dependency(self):
        with self.assertRaises(LinkUnavailable) as caught:
            load_library("/nonexistent/libabl_link.so")
        self.assertIn("abl_link", str(caught.exception))


class RunTest(unittest.TestCase):
    def test_loop_posts_each_sample_and_survives_failures(self):
        calls, delays = [], []

        class Source:
            def sample(self):
                return {"bpm": 120.0, "beat": float(len(calls)), "peers": 1}

        def post(sample):
            calls.append(sample)
            if len(calls) == 2:
                raise OSError("down")
            return True

        run(Source(), post, rate=20.0, stop=lambda: len(calls) >= 4, sleep=delays.append)
        self.assertEqual([c["beat"] for c in calls], [0.0, 1.0, 2.0, 3.0])
        self.assertTrue(all(abs(d - .05) < 1e-9 for d in delays))


class PosterTest(unittest.TestCase):
    def test_authenticated_post(self):
        seen = []

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                seen.append((self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
                body = b'{"ok": true}'
                self.send_response(200 if self.headers.get("Authorization") == "Bearer s3cret" else 401)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):
                pass

        server = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        url = "http://127.0.0.1:%d" % server.server_port
        sample = {"bpm": 120.0, "beat": 4.5, "peers": 1}
        self.assertTrue(Poster(url, token="s3cret")(sample))
        self.assertFalse(Poster(url, token="wrong")(sample))
        self.assertFalse(Poster("http://127.0.0.1:1")(sample))
        self.assertEqual(seen[0], ("/api/link", "Bearer s3cret", sample))


@unittest.skipUnless(os.environ.get("KUBOSHOW_LINK_LIB") and os.path.exists(os.environ.get("KUBOSHOW_LINK_LIB", "")),
                     "set KUBOSHOW_LINK_LIB to a built libabl_link.so to test against the real Link library")
class RealLinkTest(unittest.TestCase):
    """Two real Link peers on this host (multicast discovery); the bridge reads the session tempo set by the other one."""

    def test_bridge_reads_a_real_peer_session(self):
        lib = ctypes.CDLL(os.environ["KUBOSHOW_LINK_LIB"])    # the other peer; the bridge loads its own prototypes

        class Handle(ctypes.Structure):
            _fields_ = [("impl", ctypes.c_void_p)]

        lib.abl_link_create.restype = Handle
        lib.abl_link_create.argtypes = [ctypes.c_double]
        lib.abl_link_create_session_state.restype = Handle
        lib.abl_link_enable.argtypes = [Handle, ctypes.c_bool]
        lib.abl_link_clock_micros.restype = ctypes.c_int64
        lib.abl_link_clock_micros.argtypes = [Handle]
        lib.abl_link_capture_app_session_state.argtypes = [Handle, Handle]
        lib.abl_link_commit_app_session_state.argtypes = [Handle, Handle]
        lib.abl_link_set_tempo.argtypes = [Handle, ctypes.c_double, ctypes.c_int64]
        other = lib.abl_link_create(133.0)
        state = lib.abl_link_create_session_state()
        lib.abl_link_enable(other, True)
        bridge = AblLink(load_library(os.environ["KUBOSHOW_LINK_LIB"]), bpm=90.0, quantum=4.0)
        bridge.open()
        self.addCleanup(bridge.close)
        discovery = time.time() + 8
        while bridge.sample()["peers"] < 1 and time.time() < discovery:    # merge sessions before changing the tempo
            time.sleep(.1)
        lib.abl_link_capture_app_session_state(other, state)
        lib.abl_link_set_tempo(state, 133.0, lib.abl_link_clock_micros(other))
        lib.abl_link_commit_app_session_state(other, state)
        deadline, sample = time.time() + 8, None
        while time.time() < deadline:
            sample = bridge.sample()
            if sample["peers"] >= 1 and abs(sample["bpm"] - 133.0) < .01:
                break
            time.sleep(.1)
        self.addCleanup(lib.abl_link_destroy, other)
        self.addCleanup(lib.abl_link_enable, other, False)
        self.assertGreaterEqual(sample["peers"], 1)
        self.assertAlmostEqual(sample["bpm"], 133.0, places=1)
        first = sample["beat"]
        time.sleep(.5)
        self.assertAlmostEqual(bridge.sample()["beat"] - first, .5 * 133.0 / 60, delta=.15)


if __name__ == "__main__":
    unittest.main()
