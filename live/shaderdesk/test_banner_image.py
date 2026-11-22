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


if __name__ == "__main__":
    unittest.main()
