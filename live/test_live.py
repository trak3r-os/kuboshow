import io, shutil, struct, tempfile, unittest
import server
from server import App

def mp4(n):
    h = struct.pack(">I", 16) + b"ftyp" + b"isom" + b"\x00\x00\x02\x00"
    return h + bytes((i * 7 + 3) % 256 for i in range(n - 16))

class LiveTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = App(self.tmp.name, "headless", None)
        self.mpv = shutil.which("mpv") is not None

    def tearDown(self):
        with self.app.lock:
            if self.app.stage is not None:
                try:
                    self.app.stage.close()
                except Exception:
                    pass
        self.tmp.cleanup()

    def test_upload(self):
        data = mp4(160_000)
        self.app._upload("a.mp4", io.BytesIO(data), len(data))
        self.assertEqual((self.app.media_dir / "a.mp4").read_bytes(), data)
        with self.assertRaises(FileExistsError):
            self.app._upload("a.mp4", io.BytesIO(data), len(data))
        with self.assertRaises(ValueError):
            self.app._upload("b.mp4", io.BytesIO(data[:100]), len(data))
        with self.assertRaises(ValueError):
            self.app._upload("c.mp4", io.BytesIO(b"X" * 40), 40)
        for f in ("b.mp4", "c.mp4"):
            self.assertFalse((self.app.media_dir / f).exists())
        self.assertEqual(len(list(self.app.media_dir.glob("*.tmp"))), 0)

    def test_live(self):
        if not self.mpv:
            self.skipTest("mpv no disponible")
        self.app._go("demo", 0)
        self.assertEqual(self.app.live["index"], 0)
        self.app._write_project("demo", {
            "id": "demo", "name": "Demo",
            "cues": [{"name": "Tunnel", "kind": "scene", "source": "tunnel",
                      "speed": 1.0, "hue": 200}],
            "output": {"zoom": 1.0, "x": 0.0, "y": 0.0}})
        self.app._step(1)
        self.assertEqual(self.app.live["index"], 1)
        self.app._blackout(True)
        self.assertTrue(self.app.live["blackout"])
        self.app._step(1)
        self.app._blackout(False)
        self.assertFalse(self.app.live["blackout"])
        self.app._stop()
        self.assertIsNone(self.app.live["project"])
        self.assertIsNone(self.app.live["index"])
        self.assertIsNone(self.app.live["cue"])

    def test_keystone(self):
        for v in (0.6, -0.6):
            p = server._demo_project()
            p["output"]["keystone"] = v
            server._validate_project(p)
        for v in (0.61, -0.61, float("nan"), True):
            p = server._demo_project()
            p["output"]["keystone"] = v
            with self.assertRaises(ValueError):
                server._validate_project(p)

if __name__ == "__main__":
    unittest.main()
