"""SVG logo to clean closed contours (stdlib only). The input is hostile until proven otherwise.

    parse(bytes) -> {"contours": [[[x, y], ...]], "width", "height", "notes", "source_points"}
    unite(shapes)            boundary of the union of filled shapes: [(rule, [contour, ...]), ...]
    simplify(contours, n)    Visvalingam point budget shared by all contours

Coordinates come out with y down (as in SVG), the drawing's box at the origin and its longest side = 1.
The contours never cross or touch and outer ones and holes run in opposite directions, so the even-odd
triangulator of texto3d fills them exactly. Nothing is ever fetched; text, images, filters and references
are reported in `notes` and ignored."""
import heapq
import math
import re
import xml.etree.ElementTree as ET

MAX_BYTES = 1024 * 1024
MAX_DEPTH = 32
MAX_ELEMENTS = 10000
MAX_CONTOURS = 200
MAX_RAW_POINTS = 20000
POINT_BUDGET = 500                   # the triangulator is slow on big polygons and the Pi is ~10x slower
MAX_CROSSINGS = 3000
GRID = 1_000_000                     # the union works on integer coordinates: longest side = GRID
SVG_NS = "http://www.w3.org/2000/svg"

_NUM = r"[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?"
_NUMBER = re.compile(_NUM)
_PLAIN_DOCTYPE = re.compile(r"<!DOCTYPE[^<>\[\]]*>", re.IGNORECASE)      # no internal subset
_LENGTH = re.compile(r"\s*(%s)\s*(px|pt|pc|mm|cm|in|em|ex|%%)?\s*" % _NUM)
_UNITS = {None: 1.0, "px": 1.0, "pt": 4 / 3, "pc": 16.0, "mm": 96 / 25.4, "cm": 96 / 2.54, "in": 96.0,
          "em": 16.0, "ex": 8.0}
_SEPARATOR = re.compile(r"[\s,]*")
_TRANSFORM = re.compile(r"\s*([a-zA-Z]+)\s*\(([^()]*)\)[\s,]*")
_PROPERTIES = ("fill", "fill-rule", "display", "visibility", "opacity", "fill-opacity", "stroke")
_IGNORED = {"text": "Text was ignored: convert it to paths.",
            "image": "Embedded images were ignored: only vector shapes are used.",
            "use": "Copies made with <use> were ignored: expand them in your editor.",
            "foreignObject": "Embedded content (foreignObject) was ignored."}
_SILENT = {"defs", "clipPath", "mask", "marker", "pattern", "symbol", "metadata", "title", "desc", "style",
           "script", "linearGradient", "radialGradient", "filter", "line"}
KAPPA = 0.5522847498307936           # cubic approximation of a quarter circle
IDENTITY = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


class SvgError(ValueError):
    pass


def _finite(value):
    if not math.isfinite(value) or abs(value) > 1e9:
        raise SvgError("The SVG has a number out of range.")
    return value


# ---------------------------------------------------------------------------
# Attributes: lengths, transforms, styles
# ---------------------------------------------------------------------------
def _length(element, name, default=0.0, relative=0.0):
    text = element.get(name)
    if text is None:
        return default
    match = _LENGTH.fullmatch(text) if len(text) < 64 else None
    if not match:
        return default
    number, unit = float(match.group(1)), match.group(2)
    return _finite(number * relative / 100 if unit == "%" else number * _UNITS[unit])


def _mul(a, b):
    """Matrix a * b (b is applied first), both as SVG (a b c d e f)."""
    return (a[0] * b[0] + a[2] * b[1], a[1] * b[0] + a[3] * b[1],
            a[0] * b[2] + a[2] * b[3], a[1] * b[2] + a[3] * b[3],
            a[0] * b[4] + a[2] * b[5] + a[4], a[1] * b[4] + a[3] * b[5] + a[5])


def _transform(text, matrix):
    if not text:
        return matrix
    if len(text) > 1000:
        raise SvgError("A transform in the SVG is too long.")
    position = 0
    while position < len(text.rstrip()):
        match = _TRANSFORM.match(text, position)
        if not match:
            raise SvgError("The SVG has a transform that cannot be read.")
        position = match.end()
        name = match.group(1)
        v = [_finite(float(n)) for n in _NUMBER.findall(match.group(2))]
        if name == "matrix" and len(v) == 6:
            step = tuple(v)
        elif name == "translate" and len(v) in (1, 2):
            step = (1, 0, 0, 1, v[0], v[1] if len(v) > 1 else 0)
        elif name == "scale" and len(v) in (1, 2):
            step = (v[0], 0, 0, v[-1], 0, 0)
        elif name == "rotate" and len(v) in (1, 3):
            c, s = math.cos(math.radians(v[0])), math.sin(math.radians(v[0]))
            step = (c, s, -s, c, 0, 0)
            if len(v) == 3:
                step = _mul(_mul((1, 0, 0, 1, v[1], v[2]), step), (1, 0, 0, 1, -v[1], -v[2]))
        elif name in ("skewX", "skewY") and len(v) == 1:
            t = math.tan(math.radians(v[0]))
            step = (1, 0, t, 1, 0, 0) if name == "skewX" else (1, t, 0, 1, 0, 0)
        else:
            raise SvgError("The SVG has a transform that cannot be read.")
        matrix = tuple(_finite(x) for x in _mul(matrix, step))
    return matrix


def _declarations(text):
    out = {}
    for item in text[:10000].split(";"):
        key, colon, value = item.partition(":")
        key = key.strip().lower()
        if colon and key in _PROPERTIES:
            out[key] = value.replace("!important", "").strip().lower()
    return out


def _stylesheet(root, notes):
    """{(tag or "", class or "", id or ""): declarations} from <style>: only simple selectors."""
    rules = []
    for element in root.iter():
        if element.tag.rpartition("}")[2] != "style" or not element.text:
            continue
        head, *commented = element.text.split("/*")         # linear, whatever the number of comments
        css = " ".join([head] + [part.partition("*/")[2] for part in commented])
        for block in css.split("}"):
            selectors, brace, body = block.partition("{")
            if not brace:
                continue
            declared = _declarations(body)
            if not declared:
                continue
            for selector in selectors.split(","):
                match = re.fullmatch(r"([A-Za-z]*)(?:\.([\w-]+))?(?:#([\w-]+))?", selector.strip()[:200])
                if match and any(match.groups()):
                    rules.append((tuple(g or "" for g in match.groups()), declared))
                else:
                    notes.add("Some CSS selectors were too complex and were ignored: check the preview.")
            if len(rules) > 500:
                raise SvgError("The SVG has too many style rules.")
    return sorted(rules, key=lambda rule: (bool(rule[0][2]), bool(rule[0][1])))    # specificity


def _style(element, tag, inherited, rules):
    own = {key: element.get(key).strip().lower() for key in _PROPERTIES if element.get(key) is not None}
    classes = (element.get("class") or "")[:1000].split()
    for (name, cls, ident), declared in rules:
        if (not name or name == tag) and (not cls or cls in classes) and (not ident or ident == element.get("id")):
            own.update(declared)
    own.update(_declarations(element.get("style") or ""))
    style = dict(inherited)
    style.update((key, value) for key, value in own.items() if value != "inherit")
    return style, own


def _zero(value):
    try:
        return float(str(value).rstrip("%")) <= 0
    except ValueError:
        return False


# ---------------------------------------------------------------------------
# Geometry of one element: subpaths of segments, a segment is (end,) or (control, control, end)
# ---------------------------------------------------------------------------
def _quad(p0, c, p):
    return ((p0[0] + 2 / 3 * (c[0] - p0[0]), p0[1] + 2 / 3 * (c[1] - p0[1])),
            (p[0] + 2 / 3 * (c[0] - p[0]), p[1] + 2 / 3 * (c[1] - p[1])), p)


def _arc(p0, rx, ry, angle, large, sweep, p):
    """SVG elliptical arc as cubic segments (SVG 1.1 appendix F.6)."""
    rx, ry = abs(rx), abs(ry)
    if p0 == p:
        return []
    if rx < 1e-12 or ry < 1e-12:
        return [(p,)]
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    dx, dy = (p0[0] - p[0]) / 2, (p0[1] - p[1]) / 2
    x, y = c * dx + s * dy, -s * dx + c * dy
    scale = (x / rx) ** 2 + (y / ry) ** 2
    if scale > 1:
        rx, ry = rx * math.sqrt(scale), ry * math.sqrt(scale)
    den = (rx * y) ** 2 + (ry * x) ** 2
    k = math.sqrt(max(0.0, ((rx * ry) ** 2 - den) / den)) if den else 0.0
    if large == sweep:
        k = -k
    cx1, cy1 = k * rx * y / ry, -k * ry * x / rx
    cx = c * cx1 - s * cy1 + (p0[0] + p[0]) / 2
    cy = s * cx1 + c * cy1 + (p0[1] + p[1]) / 2
    start = math.atan2((y - cy1) / ry, (x - cx1) / rx)
    delta = math.atan2((-y - cy1) / ry, (-x - cx1) / rx) - start
    if sweep and delta < 0:
        delta += 2 * math.pi
    elif not sweep and delta > 0:
        delta -= 2 * math.pi
    pieces = max(1, math.ceil(abs(delta) / (math.pi / 2) - 1e-9))
    step = delta / pieces
    k = 4 / 3 * math.tan(step / 4)

    def point(a, b):                  # a, b in the unit circle of the ellipse
        return (cx + rx * a * c - ry * b * s, cy + rx * a * s + ry * b * c)

    out = []
    for i in range(pieces):
        a, b = start + i * step, start + (i + 1) * step
        out.append((point(math.cos(a) - k * math.sin(a), math.sin(a) + k * math.cos(a)),
                    point(math.cos(b) + k * math.sin(b), math.sin(b) - k * math.cos(b)),
                    p if i == pieces - 1 else point(math.cos(b), math.sin(b))))
    return out


def _path(d, notes):
    """Subpaths [(start, segments)]. As SVG asks, an error keeps what was drawn before it."""
    out = []
    position, size = 0, len(d)
    current = start = (0.0, 0.0)
    segments = None
    command, last_cubic, last_quad = "", None, None
    total = 0

    def skip():
        nonlocal position
        position = _SEPARATOR.match(d, position).end()

    def number():
        nonlocal position
        skip()
        match = _NUMBER.match(d, position)
        if not match:
            raise IndexError
        position = match.end()
        return _finite(float(match.group()))

    def flag():
        nonlocal position
        skip()
        if position >= size or d[position] not in "01":
            raise IndexError
        position += 1
        return d[position - 1] == "1"

    def pair(relative):
        x, y = number(), number()
        return (_finite(x + current[0]), _finite(y + current[1])) if relative else (x, y)

    try:
        while True:
            skip()
            if position >= size:
                break
            if d[position] in "MmZzLlHhVvCcSsQqTtAa":
                command = d[position]
                position += 1
            elif not command or command in "Zz":
                raise IndexError
            total += 1
            if total > MAX_RAW_POINTS:
                raise SvgError("The drawing has too many points: simplify the paths in your editor.")
            relative, op = command.islower(), command.upper()
            if op == "M":
                current = start = pair(relative)
                segments = None
                command = "l" if relative else "L"
                last_cubic = last_quad = None
                continue
            if op == "Z":
                current, segments = start, None
                last_cubic = last_quad = None
                continue
            if segments is None:
                if not out and total == 1:
                    raise IndexError          # a path must start with a move
                segments = []
                start = current
                out.append((current, segments))
            cubic = quad = None
            if op == "L":
                new = [(pair(relative),)]
            elif op == "H":
                x = number()
                new = [((x + current[0] if relative else x, current[1]),)]
            elif op == "V":
                y = number()
                new = [((current[0], y + current[1] if relative else y),)]
            elif op in "CS":
                if op == "C":
                    c1 = pair(relative)
                else:
                    c1 = (2 * current[0] - last_cubic[0], 2 * current[1] - last_cubic[1]) if last_cubic else current
                c2 = pair(relative)
                new = [(c1, c2, pair(relative))]
                cubic = c2
            elif op in "QT":
                if op == "Q":
                    c = pair(relative)
                else:
                    c = (2 * current[0] - last_quad[0], 2 * current[1] - last_quad[1]) if last_quad else current
                new = [_quad(current, c, pair(relative))]
                quad = c
            else:
                rx, ry, angle = number(), number(), number()
                large, sweep = flag(), flag()
                new = _arc(current, rx, ry, angle, large, sweep, pair(relative))
            segments.extend(new)
            if new:
                current = new[-1][-1]
            last_cubic, last_quad = cubic, quad
    except IndexError:
        notes.add("A path had an error and was cut at that point.")
    return out


def _ellipse(cx, cy, rx, ry):
    kx, ky = rx * KAPPA, ry * KAPPA
    return [((cx + rx, cy), [((cx + rx, cy + ky), (cx + kx, cy + ry), (cx, cy + ry)),
                             ((cx - kx, cy + ry), (cx - rx, cy + ky), (cx - rx, cy)),
                             ((cx - rx, cy - ky), (cx - kx, cy - ry), (cx, cy - ry)),
                             ((cx + kx, cy - ry), (cx + rx, cy - ky), (cx + rx, cy))])]


def _rect(x, y, w, h, rx, ry):
    rx, ry = min(rx, w / 2), min(ry, h / 2)
    r, b = x + w, y + h
    if rx <= 0 or ry <= 0:
        return [((x, y), [((r, y),), ((r, b),), ((x, b),)])]
    kx, ky = rx * KAPPA, ry * KAPPA
    return [((x + rx, y), [((r - rx, y),), ((r - rx + kx, y), (r, y + ry - ky), (r, y + ry)),
                           ((r, b - ry),), ((r, b - ry + ky), (r - rx + kx, b), (r - rx, b)),
                           ((x + rx, b),), ((x + rx - kx, b), (x, b - ry + ky), (x, b - ry)),
                           ((x, y + ry),), ((x, y + ry - ky), (x + rx - kx, y), (x + rx, y))])]


def _shape(tag, element, view, notes):
    vw, vh = view
    diagonal = math.hypot(vw, vh) / math.sqrt(2)
    if tag == "path":
        return _path(element.get("d") or "", notes)
    if tag == "rect":
        w, h = _length(element, "width", relative=vw), _length(element, "height", relative=vh)
        if w <= 0 or h <= 0:
            return []
        rx = _length(element, "rx", -1.0, vw)
        ry = _length(element, "ry", -1.0, vh)
        rx, ry = (ry if rx < 0 else rx), (rx if ry < 0 else ry)
        return _rect(_length(element, "x", relative=vw), _length(element, "y", relative=vh), w, h, rx, ry)
    if tag in ("circle", "ellipse"):
        if tag == "circle":
            rx = ry = _length(element, "r", relative=diagonal)
        else:
            rx, ry = _length(element, "rx", relative=vw), _length(element, "ry", relative=vh)
        if rx <= 0 or ry <= 0:
            return []
        return _ellipse(_length(element, "cx", relative=vw), _length(element, "cy", relative=vh), rx, ry)
    text = element.get("points") or ""
    values = [_finite(float(n)) for n in _NUMBER.findall(text)[:2 * MAX_RAW_POINTS]]
    points = list(zip(values[0::2], values[1::2]))
    return [(points[0], [(p,) for p in points[1:]])] if len(points) > 2 else []


# ---------------------------------------------------------------------------
# Document
# ---------------------------------------------------------------------------
def _read(data):
    if not isinstance(data, (bytes, bytearray)) or not data:
        raise SvgError("The file is empty.")
    if len(data) > MAX_BYTES:
        raise SvgError("The SVG is larger than 1 MB.")
    try:
        text = bytes(data).decode("utf-8-sig")
    except UnicodeDecodeError:
        raise SvgError("The SVG must be saved as UTF-8 text.")
    if "\0" in text:
        raise SvgError("The file is not an SVG.")
    # Editors write a plain DOCTYPE that only names the SVG standard: it is dropped, never fetched.
    text = _PLAIN_DOCTYPE.sub("", text, count=1)
    upper = text.upper()
    # The rest is refused before parsing: xml.etree expands internal entities ("billion laughs").
    if "<!DOCTYPE" in upper or "<!ENTITY" in upper:
        raise SvgError("This SVG declares entities in its DOCTYPE, which is not accepted: "
                       "export it as plain SVG or delete that declaration.")
    try:
        parser = ET.XMLParser(encoding="utf-8")        # overrides whatever the file declares
        parser.feed(text.encode("utf-8"))
        root = parser.close()
    except (ET.ParseError, LookupError, ValueError):
        raise SvgError("The file is not a well-formed SVG.")
    if root.tag not in ("svg", "{%s}svg" % SVG_NS):
        raise SvgError("The file is not an SVG.")
    return root


def _viewport(root):
    box = [float(n) for n in _NUMBER.findall((root.get("viewBox") or "")[:200])]
    if len(box) == 4 and box[2] > 0 and box[3] > 0 and all(math.isfinite(v) and abs(v) < 1e9 for v in box):
        return box
    w, h = _length(root, "width", 300.0, 300.0), _length(root, "height", 150.0, 150.0)
    return [0.0, 0.0, w if w > 0 else 300.0, h if h > 0 else 150.0]


def _collect(root, notes):
    """[(rule, subpaths, fill, is_background_candidate)] in root coordinates."""
    rules = _stylesheet(root, notes)
    view = _viewport(root)
    shapes, colours, count, stroked = [], set(), 0, False
    stack = [(root, IDENTITY, {}, 0)]
    while stack:
        element, matrix, inherited, depth = stack.pop()
        count += 1
        if count > MAX_ELEMENTS:
            raise SvgError("The SVG has too many elements.")
        if not isinstance(element.tag, str):
            continue
        namespace, _, tag = element.tag.rpartition("}")
        if namespace not in ("", "{" + SVG_NS):
            continue
        if tag in _IGNORED:
            notes.add(_IGNORED[tag])
            continue
        if tag == "filter":
            notes.add("Filters were ignored.")
        if tag in _SILENT:
            continue
        if element.get("filter"):
            notes.add("Filters were ignored.")
        if element.get("clip-path") or element.get("mask"):
            notes.add("Clipping paths and masks were ignored: check the preview.")
        style, own = _style(element, tag, inherited, rules)
        if own.get("display") == "none" or _zero(own.get("opacity", 1)):
            continue
        matrix = _transform(element.get("transform"), matrix)
        if tag == "svg" and element is not root:
            matrix = _mul(matrix, (1, 0, 0, 1, _length(element, "x", relative=view[2]),
                                   _length(element, "y", relative=view[3])))
        if tag in ("svg", "g", "a", "switch"):
            if depth >= MAX_DEPTH:
                raise SvgError("The SVG is nested too deeply.")
            stack.extend((child, matrix, style, depth + 1) for child in reversed(element))
            continue
        if tag not in ("path", "rect", "circle", "ellipse", "polygon", "polyline"):
            continue
        fill = style.get("fill", "black")
        if style.get("visibility") in ("hidden", "collapse") or _zero(style.get("fill-opacity", 1)):
            continue
        if fill in ("none", "transparent"):
            stroked = stroked or style.get("stroke", "none") != "none"
            continue
        subpaths = _shape(tag, element, (view[2], view[3]), notes)
        if not subpaths:
            continue
        background = False
        if tag == "rect" and matrix == IDENTITY:
            xs = [p[-1][0] for p in subpaths[0][1]] + [subpaths[0][0][0]]
            ys = [p[-1][1] for p in subpaths[0][1]] + [subpaths[0][0][1]]
            background = max(xs) - min(xs) >= .98 * view[2] and max(ys) - min(ys) >= .98 * view[3]

        def apply(p, m=matrix):
            return (_finite(m[0] * p[0] + m[2] * p[1] + m[4]), _finite(m[1] * p[0] + m[3] * p[1] + m[5]))

        subpaths = [(apply(begin), [tuple(apply(p) for p in seg) for seg in segs]) for begin, segs in subpaths]
        colours.add(fill)
        shapes.append(("evenodd" if style.get("fill-rule") == "evenodd" else "nonzero", subpaths, fill, background))
    if stroked:
        notes.add("Lines without a fill were ignored: convert strokes to paths.")
    if len(shapes) > 1 and any(s[3] for s in shapes):
        shapes = [s for s in shapes if not s[3]]
        colours = {s[2] for s in shapes}
        notes.add("A full-size background rectangle was ignored.")
    if len(colours) > 1:
        notes.add("Colours are ignored and filled shapes are merged: to cut a light shape out of a dark one, "
                  "combine both into one compound path.")
    return shapes


def _flatten(shapes):
    ends = [p for _, subpaths, _, _ in shapes for begin, segs in subpaths for p in [begin, *[q for s in segs for q in s]]]
    if not ends:
        return []
    xs, ys = [p[0] for p in ends], [p[1] for p in ends]
    tolerance = max(max(xs) - min(xs), max(ys) - min(ys)) / 1500
    if tolerance <= 0:
        return []
    out, total = [], 0
    for rule, subpaths, _, _ in shapes:
        contours = []
        for begin, segments in subpaths:
            points = [begin]
            for segment in segments:
                if len(segment) == 1:
                    points.append(segment[0])
                    continue
                (x0, y0), (a, b), (c, d), (x, y) = points[-1], *segment
                bend = max(math.hypot(x0 - 2 * a + c, y0 - 2 * b + d), math.hypot(a - 2 * c + x, b - 2 * d + y))
                steps = max(1, min(48, math.ceil(math.sqrt(.75 * bend / tolerance))))
                for i in range(1, steps + 1):
                    t = i / steps
                    u = 1 - t
                    points.append((u ** 3 * x0 + 3 * u * u * t * a + 3 * u * t * t * c + t ** 3 * x,
                                   u ** 3 * y0 + 3 * u * u * t * b + 3 * u * t * t * d + t ** 3 * y))
            total += len(points)
            if total > MAX_RAW_POINTS:
                raise SvgError("The drawing has too many points: simplify the paths in your editor.")
            while len(points) > 1 and math.dist(points[0], points[-1]) <= tolerance * .1:
                points.pop()
            if len(points) > 2:
                contours.append(points)
        if contours:
            out.append((rule, contours))
    return out


# ---------------------------------------------------------------------------
# Areas and simplification
# ---------------------------------------------------------------------------
def area(contour):
    total = 0.0
    x0, y0 = contour[-1]
    for x, y in contour:
        total += x0 * y - x * y0
        x0, y0 = x, y
    return total / 2


def _extent(points):
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def simplify(contours, budget, floor=8):
    """Drops the least visible vertices (Visvalingam) until at most `budget` remain over all contours.
    Each contour keeps at least min(floor, its size) points; points that change nothing go anyway."""
    every = [p for c in contours for p in c]
    if not every:
        return []
    x0, y0, x1, y1 = _extent(every)
    negligible = (max(x1 - x0, y1 - y0) or 1.0) * 1e-5
    heap, links, left = [], [], []
    total = 0

    def weight(i, j):
        before, after, alive = links[i]
        a, b, c = contours[i][before[j]], contours[i][j], contours[i][after[j]]
        return abs((b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])) / 2 / size[i]

    size = []
    for i, contour in enumerate(contours):
        n = len(contour)
        bx0, by0, bx1, by1 = _extent(contour)
        size.append(math.hypot(bx1 - bx0, by1 - by0) or 1.0)
        links.append(([(j - 1) % n for j in range(n)], [(j + 1) % n for j in range(n)], [True] * n))
        left.append(n)
        total += n
        heap.extend((weight(i, j), i, j, links[i][0][j], links[i][1][j]) for j in range(n))
    heapq.heapify(heap)
    while heap:
        value, i, j, a, b = heapq.heappop(heap)
        before, after, alive = links[i]
        if not alive[j] or before[j] != a or after[j] != b:
            continue
        if value > negligible and total <= budget:
            break
        if left[i] <= (3 if value <= negligible else min(floor, len(contours[i]))):
            continue
        alive[j] = False
        left[i] -= 1
        total -= 1
        after[a], before[b] = b, a
        for k in (a, b):
            heapq.heappush(heap, (weight(i, k), i, k, before[k], after[k]))
    return [[p for p, keep in zip(c, links[i][2]) if keep] for i, c in enumerate(contours)]


# ---------------------------------------------------------------------------
# Union of filled shapes: split every edge at every crossing, keep the pieces with filled on one side only
# ---------------------------------------------------------------------------
def _crossings(edges):
    """{edge index: split points} for proper crossings and for vertices lying on another edge."""
    splits, found = {}, 0
    boxes = [(min(a[0], b[0]) - 2, max(a[0], b[0]) + 2, min(a[1], b[1]) - 2, max(a[1], b[1]) + 2)
             for a, b in edges]
    order = sorted(range(len(edges)), key=lambda i: boxes[i][0])
    active = []
    for i in order:
        x_low, _, y_low, y_high = boxes[i]
        active = [j for j in active if boxes[j][1] >= x_low]
        a, b = edges[i]
        for j in active:
            if boxes[j][3] < y_low or boxes[j][2] > y_high:
                continue
            c, d = edges[j]
            new = []
            for point, k, (p, q) in ((c, i, (a, b)), (d, i, (a, b)), (a, j, (c, d)), (b, j, (c, d))):
                if point == p or point == q:
                    continue
                dx, dy = q[0] - p[0], q[1] - p[1]
                length = dx * dx + dy * dy
                t = ((point[0] - p[0]) * dx + (point[1] - p[1]) * dy) / length
                if 0 < t < 1 and (dx * (point[1] - p[1]) - dy * (point[0] - p[0])) ** 2 <= 2.25 * length:
                    new.append((k, point))
            if not new:
                d1 = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
                d2 = (b[0] - a[0]) * (d[1] - a[1]) - (b[1] - a[1]) * (d[0] - a[0])
                d3 = (d[0] - c[0]) * (a[1] - c[1]) - (d[1] - c[1]) * (a[0] - c[0])
                d4 = (d[0] - c[0]) * (b[1] - c[1]) - (d[1] - c[1]) * (b[0] - c[0])
                if d1 * d2 < 0 and d3 * d4 < 0:
                    t = d3 / (d3 - d4)
                    point = (round(a[0] + t * (b[0] - a[0])), round(a[1] + t * (b[1] - a[1])))
                    new = [(k, point) for k, ends in ((i, edges[i]), (j, edges[j])) if point not in ends]
            for k, point in new:
                splits.setdefault(k, set()).add(point)
                found += 1
            if found > MAX_CROSSINGS:
                raise SvgError("The drawing has too many overlapping lines: merge the shapes in your editor.")
        active.append(i)
    return splits


def _split(edges, owners):
    for _ in range(4):               # rounding a crossing to the grid can create new, tiny ones
        splits = _crossings(edges)
        if not splits:
            break
        new_edges, new_owners = [], []
        for i, (a, b) in enumerate(edges):
            points = splits.get(i)
            if points:
                dx, dy = b[0] - a[0], b[1] - a[1]
                chain = [a, *sorted(points, key=lambda p: (p[0] - a[0]) * dx + (p[1] - a[1]) * dy), b]
            else:
                chain = (a, b)
            for p, q in zip(chain, chain[1:]):
                if p != q:
                    new_edges.append((p, q))
                    new_owners.append(owners[i])
        edges, owners = new_edges, new_owners
    return edges, owners


def _boundary(edges, owners, rules):
    """Directed edges (filled on the left, y up) that separate filled from empty."""
    net = {}                         # undirected edge -> {shape: winding of p->q}
    for (a, b), shape in zip(edges, owners):
        key, sign = ((a, b), 1) if a < b else ((b, a), -1)
        winding = net.setdefault(key, {})
        winding[shape] = winding.get(shape, 0) + sign
    keys = list(net)
    low = min(min(a[0], a[1], b[0], b[1]) for a, b in keys)
    high = max(max(a[0], a[1], b[0], b[1]) for a, b in keys)
    band = (high - low) / 64 or 1.0
    # a ray towards +x (axis 0) or +y (axis 1) only meets the edges of its band
    bands = ([[] for _ in range(65)], [[] for _ in range(65)])
    for key in keys:
        a, b = key
        for axis in (0, 1):
            u, v = sorted((a[1 - axis], b[1 - axis]))
            if u != v:
                for n in range(int((u - low) / band), int((v - low) / band) + 1):
                    bands[axis][n].append(key)

    def filled(winding):
        return any(w % 2 if rules[s] == "evenodd" else w for s, w in winding.items())

    out = []
    for key in keys:
        a, b = key
        axis = 1 if a[1] == b[1] else 0              # a horizontal edge is probed vertically
        along, across = axis, 1 - axis
        mx, my = (a[along] + b[along]) / 2, (a[across] + b[across]) / 2
        winding = {}
        for other in bands[axis][int((my - low) / band)]:
            if other == key:
                continue
            p, q = other
            y0, y1 = p[across], q[across]
            if (y0 > my) != (y1 > my) and p[along] + (q[along] - p[along]) * (my - y0) / (y1 - y0) > mx:
                step = 1 if y1 > y0 else -1
                for shape, w in net[other].items():
                    winding[shape] = winding.get(shape, 0) + step * w
        upwards = b[across] > a[across]
        below = dict(winding)                        # the side towards smaller `along`
        for shape, w in net[key].items():
            below[shape] = below.get(shape, 0) + (w if upwards else -w)
        inside_low, inside_high = filled(below), filled(winding)
        if inside_low == inside_high:
            continue
        # With y up, the smaller-x side of an upward edge is its left. Swapping the axes mirrors that.
        low_is_left = upwards if axis == 0 else not upwards
        out.append((a, b) if inside_low == low_is_left else (b, a))
    return out


def _loops(edges):
    """Chains directed edges into closed contours, turning as far left as possible at shared points. Each
    incoming edge then has one successor, whatever the walk starts at."""
    leaving = {}
    for a, b in edges:
        leaving.setdefault(a, []).append(b)

    def successor(previous, current):
        dx, dy = current[0] - previous[0], current[1] - previous[1]

        def turn(n):
            ex, ey = n[0] - current[0], n[1] - current[1]
            return math.atan2(dx * ey - dy * ex, dx * ex + dy * ey)

        choices = leaving.get(current)
        return (current, max(choices, key=turn)) if choices else None

    used, loops = set(), []
    for edge in edges:
        loop = []
        while edge and edge not in used:
            used.add(edge)
            loop.append(edge[0])
            edge = successor(*edge)
        if len(loop) > 2:
            loops.append(loop)
    return loops


def _separate(loops):
    """Drops the points left in the middle of merged edges, then cuts off the convex corners that sit on a
    shared point, so that no contour touches another or itself (at most one corner there is not convex)."""
    uses = {}
    for loop in loops:
        for p in loop:
            uses[p] = uses.get(p, 0) + 1
    out = []
    for loop in loops:
        kept, i = list(loop), 0
        while i < len(kept) > 3:     # one at a time: neighbours a few units apart must not all vanish
            a, p, b = kept[i - 1], kept[i], kept[(i + 1) % len(kept)]
            dx, dy = b[0] - a[0], b[1] - a[1]
            length = dx * dx + dy * dy
            between = 0 < (p[0] - a[0]) * dx + (p[1] - a[1]) * dy < length
            if uses[p] == 1 and between and (dx * (p[1] - a[1]) - dy * (p[0] - a[0])) ** 2 <= 4 * length:
                del kept[i]
            else:
                i += 1
        cut = []
        for i, p in enumerate(kept):
            a, b = kept[i - 1], kept[(i + 1) % len(kept)]
            if uses[p] < 2 or (p[0] - a[0]) * (b[1] - p[1]) - (p[1] - a[1]) * (b[0] - p[0]) <= 0:
                cut.append(p)
                continue
            for q in (a, b):
                distance = math.dist(p, q)
                t = min(8.0, distance / 4) / distance
                cut.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        out.append(cut)
    return out


def unite(shapes):
    """Boundary of the union of [(fill rule, contours)]: simple, disjoint contours; with y up, outer ones run
    counterclockwise and holes clockwise. Coordinates keep the input's units."""
    every = [p for _, contours in shapes for c in contours for p in c]
    if not every:
        return []
    x0, y0, x1, y1 = _extent(every)
    scale = GRID / (max(x1 - x0, y1 - y0) or 1.0)
    edges, owners, rules = [], [], []
    for index, (rule, contours) in enumerate(shapes):
        rules.append(rule)
        for contour in contours:
            points = [(round((x - x0) * scale), round((y - y0) * scale)) for x, y in contour]
            for a, b in zip(points, points[1:] + points[:1]):
                if a != b:
                    edges.append((a, b))
                    owners.append(index)
    if not edges:
        return []
    edges, owners = _split(edges, owners)
    boundary = _boundary(edges, owners, rules)
    loops = _separate(_loops(boundary)) if boundary else []
    return [[(x / scale + x0, y / scale + y0) for x, y in loop]
            for loop in loops if abs(area(loop)) > GRID * GRID * 2e-6]


def parse(data, budget=POINT_BUDGET):
    notes = set()
    shapes = _flatten(_collect(_read(data), notes))
    every = [(n, c) for n, (_, contours) in enumerate(shapes) for c in contours]
    if not every:
        raise SvgError(" ".join(["The SVG has no filled shapes."] + sorted(notes)))
    source = sum(len(c) for _, c in every)
    if len(every) > MAX_CONTOURS:
        every.sort(key=lambda item: -abs(area(item[1])))
        notes.add("Only the %d largest shapes were kept (%d smaller ones left out)."
                  % (MAX_CONTOURS, len(every) - MAX_CONTOURS))
        del every[MAX_CONTOURS:]
    thinned = simplify([c for _, c in every], budget, floor=8)
    grouped = {}
    for (n, _), contour in zip(every, thinned):
        grouped.setdefault(n, []).append(contour)
    contours = unite([(shapes[n][0], grouped[n]) for n in sorted(grouped)])
    if sum(map(len, contours)) > 2 * budget:
        contours = simplify(contours, budget, floor=4)
        contours = unite([("evenodd", contours)])
    if not contours:
        raise SvgError("The filled shapes of this SVG are too small or cancel each other out.")
    if sum(map(len, contours)) > 3 * budget:
        raise SvgError("The drawing is too complex: simplify it in your editor.")
    x0, y0, x1, y1 = _extent([p for c in contours for p in c])
    size = max(x1 - x0, y1 - y0)
    return {"contours": [[[round((x - x0) / size, 6), round((y - y0) / size, 6)] for x, y in c] for c in contours],
            "width": round((x1 - x0) / size, 6), "height": round((y1 - y0) / size, 6),
            "notes": sorted(notes), "source_points": source}
