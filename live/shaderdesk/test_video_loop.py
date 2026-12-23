"""Loop modes of the deck clips and the loop point of short clips, on real 3 s clips
generated with ffmpeg: frame i is a flat grey that encodes i, so the order of the frames
can be read back. Run: python3 -m unittest -q test_video_loop   (in live/shaderdesk)."""
import os
import shutil
import subprocess
import tempfile
import time
import unittest

import decks
import decks_texture as dt
import model
import video_loop
from test_decks import GLFalso

try:
    import numpy as np
except ImportError:
    np = None

FRAMES, FPS = 75, 25
BACKENDS = [b for b in ("av", "ffmpeg") if dt.elegir_backend(b) == b]
STEP = 2 * 255 / 219                     # RGB levels between two consecutive frames


def number(frame):
    """Index (fractional) of a decoded frame."""
    return float(np.mean(np.frombuffer(frame, np.uint8)[0::4])) / STEP


@unittest.skipUnless(np is not None and shutil.which("ffmpeg") and BACKENDS, "needs numpy, ffmpeg and a decoder")
class LoopModes(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.path = os.path.join(tmp.name, "gs_test_01_ramp.mp4")
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i",
                        "color=black:s=640x360:r=%d,format=yuv420p,geq=lum='16+2*N':cb=128:cr=128" % FPS,
                        "-frames:v", str(FRAMES), "-c:v", "libx264", "-crf", "12", "-pix_fmt", "yuv420p",
                        cls.path], check=True)

    def decoder(self, backend, mode="loop", fade=0.4, region=None, origin=0.0):
        d = dt.DecodificadorVideo(self.path, backend=backend, cola=8)
        self.addCleanup(d.cerrar)
        d.set_modo(mode, fade)
        if mode != "loop" or region or origin:
            d.reposicionar(origin, region)
        return d.iniciar()

    def take(self, d, count):
        """The next `count` frames: ([pts], [frame index], [position reported])."""
        pts, seen, where = [], [], []
        while len(seen) < count:
            self.assertTrue(d.esperar(1, timeout=10), d.error or "no frames")
            t, frame = d.tomar_primero(d.epoca)
            pts.append(t)
            seen.append(number(frame))
            where.append(d.tiempo_medio(t) * FPS)
        return pts, seen, where

    def check(self, pts, seen, expected, delta=0.49):
        for i, (got, want) in enumerate(zip(seen, expected)):
            self.assertAlmostEqual(got, want, delta=delta, msg="frame %d" % i)
        for i, t in enumerate(pts):
            self.assertAlmostEqual(t, i / FPS, delta=1e-3, msg="pts of frame %d" % i)

    def test_loop_wraps_without_a_repeated_or_missing_frame(self):
        for backend in BACKENDS:
            with self.subTest(backend):
                pts, seen, where = self.take(self.decoder(backend), 2 * FRAMES + 10)
                expected = [i % FRAMES for i in range(2 * FRAMES + 10)]
                self.check(pts, seen, expected)
                np.testing.assert_allclose(where, expected, atol=.01)

    def test_pingpong_runs_backwards_without_repeating_the_ends(self):
        for backend in BACKENDS:
            with self.subTest(backend):
                d = self.decoder(backend, "pingpong")
                pts, seen, where = self.take(d, 2 * FRAMES + 20)
                expected = [video_loop.reflect(i, FRAMES) for i in range(2 * FRAMES + 20)]
                self.assertEqual(expected[72:78], [72, 73, 74, 73, 72, 71])
                self.check(pts, seen, expected)
                np.testing.assert_allclose(where, expected, atol=.01)
                self.assertIsNone(d.aviso_modo)

    def test_pingpong_of_a_region_and_a_jump(self):
        d = self.decoder(BACKENDS[0], "pingpong", region=(1.0, 2.0), origin=1.4)
        pts, seen, where = self.take(d, 60)
        expected = [25 + video_loop.reflect(10 + i, 25) for i in range(60)]
        self.check(pts, seen, expected)
        d.reposicionar(1.0, (1.0, 2.0))                  # restart: served from the kept frames
        pts, seen, _ = self.take(d, 30)
        self.check(pts, seen, [25 + video_loop.reflect(i, 25) for i in range(30)])

    def test_crossfade_dissolves_the_end_into_the_start(self):
        n = 10                                          # 0.4 s
        first = list(range(FRAMES - n))
        tail = [(FRAMES - n + k) * (1 - (k + 1) / (n + 1)) + k * (k + 1) / (n + 1) for k in range(n)]
        again = list(range(n, FRAMES - n)) + tail
        for backend in BACKENDS:
            with self.subTest(backend):
                expected = first + tail + again + [n, n + 1]
                d = self.decoder(backend, "crossfade")
                pts, seen, where = self.take(d, len(expected))
                self.check(pts, seen, expected, delta=0.8)
                self.assertAlmostEqual(where[FRAMES], n, delta=.01)

    def test_crossfade_after_a_jump_fetches_the_head_first(self):
        d = self.decoder(BACKENDS[0], "crossfade", origin=2.8)
        _, seen, _ = self.take(d, 7)                    # 70..74, then 10, 11
        self.assertAlmostEqual(seen[-2], 10, delta=.5)
        self.assertLess(seen[4], 70)                    # already mostly the start of the clip

    def test_pingpong_beyond_the_memory_cap_plays_as_a_loop(self):
        cap = video_loop.PINGPONG_CAP
        video_loop.PINGPONG_CAP = 1024 * 1024
        self.addCleanup(setattr, video_loop, "PINGPONG_CAP", cap)
        d = self.decoder(BACKENDS[0], "pingpong")
        pts, seen, _ = self.take(d, FRAMES + 5)
        self.check(pts, seen, [i % FRAMES for i in range(FRAMES + 5)])
        self.assertIn("Loop", d.aviso_modo)

    def test_pingpong_gives_back_its_memory(self):
        before = video_loop.BUDGET.used
        d = self.decoder(BACKENDS[0], "pingpong")
        self.take(d, 5)
        self.assertGreater(video_loop.BUDGET.used, before)
        d.set_modo("loop")
        d.reposicionar()
        self.take(d, 5)
        self.assertEqual(video_loop.BUDGET.used, before)
        d.set_modo("pingpong")
        d.reposicionar()
        self.take(d, 5)
        d.cerrar()
        self.assertEqual(video_loop.BUDGET.used, before)

    @unittest.skipUnless("ffmpeg" in BACKENDS, "needs the ffmpeg backend")
    def test_ffmpeg_starts_the_next_pass_before_the_current_one_ends(self):
        d = self.decoder("ffmpeg")
        self.take(d, FRAMES - 20)
        for _ in range(200):
            if d._previsto is not None:
                break
            time.sleep(.01)
        key, proc = d._previsto
        self.assertEqual(key, (0.0, None))
        self.take(d, 30)
        self.assertIsNot(d._previsto and d._previsto[1], proc)   # it became the current pass
        d.cerrar()
        self.assertIsNone(d._previsto)
        self.assertIsNotNone(proc.poll())

    def test_deck_applies_the_loop_mode_and_reports_the_cap(self):
        gl = GLFalso()
        deck = dt.LiveDeck.__new__(dt.LiveDeck)
        deck._reiniciar_control()
        deck._aviso = deck._error = None
        video = dt.VideoCanal(gl, ruta=self.path, nombre="ramp")
        self.addCleanup(video.cerrar)
        deck._video = video
        deck._controlar(video, {}, 1.0)
        epoch = video.dec.epoca
        deck._controlar(video, {"vmode": "loop", "vfade": .5}, 2.0)
        self.assertEqual(video.dec.epoca, epoch)        # the default costs nothing
        deck._controlar(video, {"vmode": "pingpong"}, 3.0)
        self.assertEqual((video.dec.modo, video.dec.epoca), ("pingpong", epoch + 1))
        deck._controlar(video, {"vmode": "pingpong", "vloop": False}, 4.0)
        self.assertEqual(video.dec.modo, "loop")        # a single pass is always forward
        deck._controlar(video, {"vmode": "crossfade", "vfade": 9}, 5.0)
        self.assertEqual((video.dec.modo, video.dec.fundido), ("crossfade", video_loop.FADE_MAX))
        video.dec.aviso_modo = "why it plays as a loop"
        self.assertEqual(deck.estado()["aviso"], "why it plays as a loop")


class LoopModel(unittest.TestCase):
    def test_new_parameters_stay_out_of_saved_shows_at_their_default(self):
        doc = model.validate({"name": "x", "scenes": [{"name": "s", "shader": "neon", "base": {}}]})
        saved = model.compact_show(doc)
        for base in (saved["base"], saved["scenes"][0]["base"]):
            self.assertNotIn("vmode", base)
            self.assertNotIn("vfade", base)
        doc = model.validate({"name": "x", "base": {"vmode": "pingpong", "vfade": 1.0}})
        self.assertEqual(model.compact_show(doc)["base"]["vmode"], "pingpong")
        self.assertEqual(model.validate(saved)["base"]["vmode"], "loop")

    def test_limits(self):
        self.assertEqual(int(video_loop.pingpong_limit(256, 144, 25) * 10), 68)
        self.assertEqual(video_loop.fade_frames(.5, 3.0, 25), 12)
        self.assertEqual(video_loop.fade_frames(1.5, 1.0, 25), 12)
        self.assertEqual([video_loop.reflect(i, 3) for i in range(6)], [0, 1, 2, 1, 0, 1])


if __name__ == "__main__":
    unittest.main()
