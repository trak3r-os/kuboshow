import random
import time
import unittest

import decks  # noqa: F401  (first: see brand_convert)
import svg_outline as svg
import texto3d


def doc(body, attrs='viewBox="0 0 100 100"'):
    return ('<svg xmlns="http://www.w3.org/2000/svg" %s>%s</svg>' % (attrs, body)).encode()


def net(result):
    """Filled area in units of the longest side squared (holes subtract)."""
    return sum(svg.area(c) for c in result["contours"])


def holes(result):
    return sum(svg.area(c) < 0 for c in result["contours"])


class Base(unittest.TestCase):
    def check(self, body, area, contours, cut=0, delta=.004, attrs='viewBox="0 0 100 100"'):
        """Parses, compares the filled area and the contours, and requires the triangulator to fill it exactly."""
        result = svg.parse(doc(body, attrs))
        self.assertEqual((len(result["contours"]), holes(result)), (contours, cut))
        self.assertAlmostEqual(net(result), area, delta=delta)
        points, triangles = texto3d.triangular(result["contours"])
        filled = sum(abs(texto3d.area_con_signo([points[i] for i in t])) for t in triangles)
        self.assertAlmostEqual(filled, net(result), delta=delta)
        return result


class Elements(Base):
    def test_rect_and_rounded_rect(self):
        r = self.check('<rect x="10" y="10" width="50" height="25"/>', .5, 1)
        self.assertEqual((r["width"], r["height"]), (1.0, .5))
        self.check('<rect width="10" height="10" rx="2"/>', 1 - (4 - 3.14159) * .04, 1)
        self.check('<rect width="10" height="10" ry="50"/>', 3.14159 / 4, 1)

    def test_circle_ellipse_polygon_polyline(self):
        self.check('<circle cx="50" cy="50" r="40"/>', 3.14159 / 4, 1)
        self.check('<ellipse cx="50" cy="50" rx="40" ry="20"/>', 3.14159 / 8, 1)
        self.check('<polygon points="0,0 10,0 10,10"/>', .5, 1)
        self.check('<polyline points="0 0 10 0 10 10 0 10"/>', 1, 1)

    def test_path_commands_absolute_and_relative(self):
        square = 'M0 0 H10 V10 H0 Z'
        for d in (square, 'm0,0 h10 v10 h-10 z', 'M0 0L10 0 10 10 0 10z', 'm0 0l10 0 0 10-10 0z'):
            self.check('<path d="%s"/>' % d, 1, 1)
        for d in ('M0 10C0-3.333 10-3.333 10 10Z', 'm0 10c0-13.333 10-13.333 10 0z',
                  'M0 10C0-3.333 5-0 5 0S10-3.333 10 10Z'):
            self.assertEqual(len(svg.parse(doc('<path d="%s"/>' % d))["contours"]), 1)
        for d in ('M0 10Q5 -10 10 10Z', 'm0 10q5-20 10 0z', 'M0 10Q2.5 0 5 10T10 10L10 20H0Z',
                  'm0 10q2.5-10 5 0t5 0v10h-10z'):
            self.assertGreater(net(svg.parse(doc('<path d="%s"/>' % d))), .3)

    def test_arcs(self):
        self.check('<path d="M10 50A40 40 0 0 1 90 50Z"/>', 3.14159 / 8, 1)
        self.check('<path d="M10 50a40 40 0 1180 0z"/>', 3.14159 / 8, 1)          # flags stuck together
        self.check('<path d="M10 50A1 1 0 0 1 90 50Z"/>', 3.14159 / 8, 1)          # radii too small: scaled up
        self.check('<path d="M50 10a40 40 0 1 1-.01 0zM50 30a20 20 0 1 0 .01 0z"/>',
                   3.14159 * (40 ** 2 - 20 ** 2) / 80 ** 2, 2, cut=1)

    def test_a_path_error_keeps_what_was_drawn(self):
        r = self.check('<path d="M0 0H10V10H0Z M20 20 L nonsense"/>', 1, 1)
        self.assertIn("A path had an error", " ".join(r["notes"]))


class Fill(Base):
    O = '<path %s d="M0 0H10V10H0Z M2 2H8V8H2Z"/>'

    def test_fill_rules(self):
        self.check(self.O % 'fill-rule="evenodd"', .64, 2, cut=1)
        self.check(self.O % "", 1, 1)                                    # same direction, nonzero: solid
        self.check('<path d="M0 0H10V10H0Z M2 2V8H8V2Z"/>', .64, 2, cut=1)       # the letter O, either rule
        self.check('<g fill-rule="evenodd">%s</g>' % (self.O % ""), .64, 2, cut=1)
        self.check('<style>.a{fill-rule:evenodd}</style>' + self.O % 'class="a"', .64, 2, cut=1)

    def test_overlapping_and_touching_shapes_are_merged(self):
        self.check('<rect width="20" height="20"/><rect x="10" y="10" width="20" height="20"/>', 700 / 900, 1)
        self.check('<rect width="10" height="10"/><rect x="10" width="10" height="10"/>', .5, 1)      # shared edge
        self.check('<rect width="10" height="10"/><rect x="10" y="10" width="10" height="10"/>', .5, 2)  # corner
        self.check('<path d="M0 0L10 10H0L10 0Z"/>', .5, 2)                                 # self-crossing
        self.check('<path fill-rule="evenodd" d="M0 0H10V10H0Z M5 0L7 5L3 5Z"/>', .9, 1)   # hole touching
        self.assertEqual(len(svg.parse(doc('<polygon points="50,0 79,90 2,35 98,35 21,90"/>'))["contours"]), 1)

    def test_unfilled_and_hidden_shapes_are_ignored(self):
        square = '<rect width="10" height="10"/>'
        for hidden in ('fill="none"', 'style="fill: none"', 'display="none"', 'style="display:none"',
                       'visibility="hidden"', 'opacity="0"', 'fill="transparent"', 'class="st0"'):
            body = '<style>/* c */ .st0 { fill : none }</style>%s<rect x="50" width="5" height="5" %s/>'
            r = self.check(body % (square, hidden), 1, 1)
            self.assertEqual((r["width"], r["height"]), (1.0, 1.0), hidden)
        self.check('<defs><rect width="90" height="90"/></defs><clipPath><rect width="99" height="99"/></clipPath>'
                   + square, 1, 1)

    def test_a_full_page_background_is_left_out(self):
        r = self.check('<rect width="100%" height="100%" fill="white"/><circle cx="50" cy="50" r="10"/>',
                       3.14159 / 4, 1)
        self.assertIn("background", " ".join(r["notes"]))


class Union(unittest.TestCase):
    @staticmethod
    def shapes(seed):
        """Rectangles and polygons on a coarse grid: shared edges, shared corners and near-misses."""
        rand, out = random.Random(seed), []
        grid = rand.choice((3, 5, 10, 100))
        for _ in range(rand.randint(1, 6)):
            rule, contours = rand.choice(("nonzero", "evenodd")), []
            for _ in range(rand.randint(1, 3)):
                if rand.random() < .6:
                    x, y, w, h = rand.randrange(grid), rand.randrange(grid), rand.randint(1, grid), rand.randint(1, grid)
                    c = [(x, y), (x + w, y), (x + w, y + h), (x, y + h)][::rand.choice((1, -1))]
                else:
                    c = [(rand.randrange(grid + 1), rand.randrange(grid + 1)) for _ in range(rand.randint(3, 7))]
                contours.append(c)
            out.append((rule, contours))
        return out, grid, rand

    @staticmethod
    def winding(px, py, contour):
        total = 0
        for (x0, y0), (x1, y1) in zip(contour, contour[1:] + contour[:1]):
            if (y0 > py) != (y1 > py) and px < x0 + (x1 - x0) * (py - y0) / (y1 - y0):
                total += 1 if y1 > y0 else -1
        return total

    def test_random_touching_shapes_keep_their_area_and_triangulate(self):
        for seed in (31, 166, 305, 4894, *range(150)):
            shapes, grid, rand = self.shapes(seed)
            try:
                out = svg.unite(shapes)
            except svg.SvgError:
                continue
            wrong = 0
            for _ in range(200):
                px, py = rand.random() * 2 * grid, rand.random() * 2 * grid
                wanted = any(n % 2 if rule == "evenodd" else n for rule, n in
                             ((rule, sum(self.winding(px, py, c) for c in cs)) for rule, cs in shapes))
                wrong += bool(wanted) != bool(sum(self.winding(px, py, c) for c in out) % 2)
            self.assertLessEqual(wrong, 1, seed)
            points, triangles = texto3d.triangular(out)
            area = abs(sum(svg.area(c) for c in out))
            filled = sum(abs(texto3d.area_con_signo([points[i] for i in t])) for t in triangles)
            self.assertAlmostEqual(filled, area, delta=area * .001, msg=seed)


class Transforms(Base):
    def box(self, body):
        r = svg.parse(doc(body + '<rect width="1" height="1"/>'))
        xs = [p[0] for c in r["contours"] for p in c]
        ys = [p[1] for c in r["contours"] for p in c]
        return r, max(xs), max(ys)

    def test_every_transform_and_nesting(self):
        for transform in ("translate(9 4)", "matrix(1 0 0 1 9 4)", "translate(9) translate(0,4)",
                          "rotate(90) translate(4,-10)", "rotate(180 5 2.5)"):
            r, _, _ = self.box('<rect width="1" height="1" transform="%s"/>' % transform)
            self.assertEqual((r["width"], r["height"]), (1.0, .5), transform)
        r, _, _ = self.box('<g transform="scale(5)"><g transform="translate(1)"><rect width="1" height="1"/></g></g>')
        self.assertEqual((r["width"], r["height"]), (1.0, .5))
        for transform, size in (("skewX(45)", (1.0, .5)), ("skewY(45)", (.5, 1.0))):
            r = svg.parse(doc('<rect width="10" height="10" transform="%s"/>' % transform))
            self.assertEqual((r["width"], r["height"]), size)


class Notes(Base):
    def test_unsupported_content_is_reported(self):
        r = svg.parse(doc('<rect width="9" height="9"/><text>Hi</text><image href="http://example.invalid/a.png"/>'
                          '<use href="#x"/><path fill="none" stroke="red" d="M0 0L9 9"/>'
                          '<rect width="3" height="3" filter="url(#f)"/>'))
        notes = " ".join(r["notes"])
        for word in ("Text was ignored: convert it to paths.", "images", "<use>", "strokes", "Filters"):
            self.assertIn(word, notes)


class Hostile(unittest.TestCase):
    def refused(self, data, part):
        with self.assertRaisesRegex(svg.SvgError, part):
            svg.parse(data)

    def test_entities_and_doctype_are_refused_before_parsing(self):
        bomb = (b'<?xml version="1.0"?><!DOCTYPE s [<!ENTITY a "aaaaaaaaaa"><!ENTITY b "&a;&a;&a;&a;&a;">]>'
                b'<svg xmlns="http://www.w3.org/2000/svg">&b;</svg>')
        self.refused(bomb, "DOCTYPE")
        self.refused(b'<!DOCTYPE svg []><svg/>', "DOCTYPE")
        self.refused(b'<!DOCTYPE svg><!DOCTYPE svg><svg/>', "DOCTYPE")
        self.refused(b'<!DOC<!DOCTYPE svg>TYPE svg [<!ENTITY a "a">]><svg>&a;</svg>', "DOCTYPE")
        self.refused(b'<!DOCTYPE svg><svg>&a;</svg>', "well-formed")
        self.refused(bomb.decode().encode("utf-16"), "UTF-8")
        self.refused(b'<?xml version="1.0" encoding="utf-7"?><svg>+ADw-+ACE-</svg>', "no filled shapes")

    def test_a_plain_doctype_is_dropped(self):
        shape = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><path d="M1 1H9V9H1z"/></svg>'
        plain = svg.parse(shape)
        for doctype in (b"<!DOCTYPE svg>", b'<!doctype svg SYSTEM "http://example.invalid/x.dtd">',
                        b'<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN"\n  "http://www.w3.org/Graphics/SVG/1.1/DTD/svg11.dtd">'):
            self.assertEqual(svg.parse(b'<?xml version="1.0" encoding="utf-8"?>\n' + doctype + shape), plain)

    def test_sizes_and_garbage(self):
        self.refused(b"", "empty")
        self.refused(b" " * (svg.MAX_BYTES + 1), "1 MB")
        self.refused(b"<svg", "well-formed")
        self.refused(b"<html/>", "not an SVG")
        self.refused(b"\x89PNG\r\n\x1a\n\0\0\0", "UTF-8|SVG")
        self.refused(doc("<g>" * 40 + '<rect width="1" height="1"/>' + "</g>" * 40), "deeply")
        self.refused(doc('<rect width="1e999" height="1"/>'), "out of range")
        self.refused(doc('<path d="M0 0L1e400 1L1 1Z"/>'), "out of range")
        self.refused(doc('<rect width="1" height="1" transform="scale(1e9) scale(1e9)"/>'), "out of range")
        self.refused(doc('<path d="M0 0%sZ"/>' % ("L1 1" * 30000)), "too many points")
        self.refused(doc('<g/>' * 20000), "too many elements")
        self.refused(doc('<line x1="0" y1="0" x2="9" y2="9"/>'), "no filled shapes")

    def test_long_attributes_do_not_stall(self):
        start = time.monotonic()
        svg.parse(doc('<rect width="1" height="1" rx="%s"/><rect class="%s" width="%s" height="1"/>'
                      % ("1" * 200000, "a " * 100000, "9" * 100000)))
        self.refused(doc('<rect width="1" height="1" transform="%s"/>' % ("a" * 200000)), "too long")
        self.assertLess(time.monotonic() - start, 3)

    def test_the_point_budget_bounds_the_work(self):
        import random
        rnd = random.Random(1)
        scribble = " ".join("%f,%f" % (rnd.random() * 100, rnd.random() * 100) for _ in range(2000))
        self.refused(doc('<polygon points="%s"/>' % scribble), "overlapping")
        dots = "".join('<circle cx="%d" cy="%d" r="2"/>' % (x * 5 + 3, y * 5 + 3)
                       for x in range(19) for y in range(19))
        result = svg.parse(doc(dots))
        self.assertEqual(len(result["contours"]), svg.MAX_CONTOURS)
        self.assertLessEqual(sum(map(len, result["contours"])), 3 * svg.POINT_BUDGET)
        self.assertIn("largest shapes", " ".join(result["notes"]))
        wave = "M0 0" + "".join("Q%f %f %f %f" % (i + .5, 9, i + 1, 0) for i in range(400)) + "L400 50H0Z"
        self.assertLessEqual(sum(map(len, svg.parse(doc('<path d="%s"/>' % wave))["contours"])), 1500)


if __name__ == "__main__":
    unittest.main()
