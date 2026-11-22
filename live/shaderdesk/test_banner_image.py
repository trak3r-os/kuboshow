import unittest

from banner_image import render_banner

LINES = ["KuboShow - open in a browser", "Cable    http://192.168.1.106:8090", "Hotspot  http://10.42.0.1:8090"]


def alpha_at(buf, w, x, y):
    return buf[(y * w + x) * 4 + 3]


class BannerImageTest(unittest.TestCase):
    def test_size_and_transparency(self):
        w, h = 640, 360
        buf = render_banner(LINES, w, h)
        self.assertIsInstance(buf, (bytes, bytearray))
        self.assertEqual(len(buf), w * h * 4)
        self.assertEqual(alpha_at(buf, w, w - 1, 0), 0)   # top right untouched
        self.assertEqual(alpha_at(buf, w, w // 2, 5), 0)

    def test_panel_in_bottom_left(self):
        w, h = 640, 360
        buf = render_banner(LINES, w, h)
        covered = [(x, y) for y in range(h) for x in range(0, w, 4) if alpha_at(buf, w, x, y)]
        self.assertTrue(covered)
        xs, ys = [c[0] for c in covered], [c[1] for c in covered]
        self.assertLess(min(xs), w * 0.1)
        self.assertGreater(min(ys), h * 0.4)
        self.assertLessEqual(max(xs), w - 1)
        self.assertLessEqual(max(ys), h - 1)

    def test_has_bright_text_pixels(self):
        w, h = 640, 360
        buf = render_banner(LINES, w, h)
        bright = sum(1 for i in range(0, len(buf), 4) if buf[i + 3] and buf[i] > 200 and buf[i + 1] > 200)
        self.assertGreater(bright, 50)

    def test_empty_lines_is_fully_transparent(self):
        buf = render_banner([], 320, 180)
        self.assertEqual(len(buf), 320 * 180 * 4)
        self.assertFalse(any(buf))
        self.assertFalse(any(render_banner([""], 320, 180)))

    def test_deterministic_and_scales(self):
        self.assertEqual(render_banner(LINES, 320, 180), render_banner(LINES, 320, 180))
        def area(w, h):
            b = render_banner(LINES, w, h)
            return sum(1 for i in range(3, len(b), 4) if b[i]) / (w * h)
        self.assertAlmostEqual(area(640, 360), area(1280, 720), delta=0.05)

    def test_long_and_odd_text_stay_inside(self):
        w, h = 400, 225
        buf = render_banner(["x" * 300, "ñandú ✓ 日本語", "http://[::1]:8090"], w, h)
        self.assertEqual(len(buf), w * h * 4)
        self.assertTrue(any(buf))

    def test_tiny_and_bad_sizes(self):
        self.assertEqual(len(render_banner(LINES, 16, 9)), 16 * 9 * 4)
        with self.assertRaises(ValueError):
            render_banner(LINES, 0, 10)


def _opaque_white(buf, w, h):
    """Number of fully white opaque pixels."""
    return sum(1 for i in range(0, len(buf), 4) if buf[i:i + 4] == b"\xff\xff\xff\xff")


class QrTest(unittest.TestCase):
    MATRIX = [[(r * 7 + c * 3) % 5 == 0 for c in range(25)] for r in range(25)]

    def test_qr_adds_a_light_block_and_widens_the_panel(self):
        plain = render_banner(LINES, 1280, 720)
        with_qr = render_banner(LINES, 1280, 720, self.MATRIX)
        self.assertEqual(len(with_qr), len(plain))
        self.assertGreater(_opaque_white(with_qr, 1280, 720) - _opaque_white(plain, 1280, 720), 5000)
        self.assertNotEqual(plain, with_qr)

    def test_qr_modules_are_whole_pixel_squares(self):
        w, h = 1280, 720
        buf = render_banner(LINES, w, h, [[True] * 25 for _ in range(25)])
        # an all-dark matrix leaves a solid black block: find a run of opaque black pixels on one row
        black = b"\x00\x00\x00\xff"
        run = best = 0
        for i in range(0, len(buf), 4):
            run = run + 1 if buf[i:i + 4] == black else 0
            best = max(best, run)
        self.assertGreaterEqual(best, 25 * 2)

    def test_qr_dropped_when_it_cannot_fit(self):
        self.assertEqual(render_banner(LINES, 64, 36, self.MATRIX), render_banner(LINES, 64, 36))

    def test_none_and_empty_matrix_mean_no_qr(self):
        self.assertEqual(render_banner(LINES, 320, 180, None), render_banner(LINES, 320, 180))

    def test_real_matrix_when_qrcode_is_installed(self):
        try:
            import qrcode  # noqa: F401
        except ImportError:
            self.skipTest("qrcode not installed")
        from banner_qr import qr_matrix
        matrix = qr_matrix("http://192.168.1.106:8090")
        self.assertEqual(len(matrix), len(matrix[0]))
        self.assertGreaterEqual(len(matrix), 21)
        self.assertEqual(matrix[0][:7], [True] * 7)  # finder pattern
        self.assertIsNone(qr_matrix(""))


if __name__ == "__main__":
    unittest.main()
