"""Contour field: where the edges of the projection zones are, for shaders that react to them.

A shader that declares ``//! iChannel0 = contours`` gets a texture with, for each pixel, the way to the nearest edge
of the other zones (windows, doors, signs). With it rain can run around a window or fire climb out of it. Texels are:

    r  distance to the nearest contour in picture heights, negative inside a zone
    g  position along that contour (0..1), clockwise from its first corner
    b  a number (0..1) that tells one zone from another
    a  length of that contour, in picture heights

A zone that runs such a shader sees the other zones that lie over it. If there are none, it sees its own outline from
the inside. The main picture sees every zone, or a small sample facade while the output has none.
"""

from array import array
from functools import lru_cache
from math import hypot
import os
import re

import catalog
from decks_gl import _borrar, _entero, compilar_programa
from decks_glsl import VERTICE_PANTALLA
from zone_morph import contour_at

MAX_SEGMENTS = 512
MAX_CONTOURS = 128
STILL_HEIGHT = 240                          # rows of the texture; a distance is smooth, so few are enough
_MOVING_HEIGHTS = (60, 120), (120, 96), (200, 80)       # (edges up to, rows) while something moves; then 64
_FULL_COVER = .9                            # a zone over this share of the picture is the wall, not something on it
_DECLARED = re.compile(r"^\s*//!\s*iChannel[0-3]\s*=\s*(?:contours|contornos)\b", re.M | re.I)

_WINDOW, _GAP = (.13, .2), .19
SAMPLE_FACADE = tuple(
    ((x, y), (x + _WINDOW[0], y), (x + _WINDOW[0], y + _WINDOW[1]), (x, y + _WINDOW[1]))
    for y in (.14, .56) for x in (.12, .12 + _GAP, .12 + 3 * _GAP + .06) if (x, y) != (.12 + _GAP, .56)
) + (((.43, .95), (.43, .62), (.45, .55), (.5, .52), (.55, .55), (.57, .62), (.57, .95)),)

# Added to the shaders that declare the channel; %d is its number.
FIELD_GLSL = """
vec3 hueShift(vec3 color) {                                                // the Hue control: 0.5 leaves the colours alone
    float angle = (hue - 0.5) * 6.2831853;
    const vec3 grey = vec3(0.57735);
    return max(color * cos(angle) + cross(grey, color) * sin(angle) + grey * dot(grey, color) * (1.0 - cos(angle)), 0.0);
}
float contourDistance(vec2 uv) { return texture(iChannel%d, uv).r; }       // picture heights, negative inside
vec3 contourEdge(vec2 uv) {                                                // along (0..1), zone number, length
    ivec2 size = textureSize(iChannel%d, 0);
    return texelFetch(iChannel%d, clamp(ivec2(uv * vec2(size)), ivec2(0), size - 1), 0).gba;
}
vec2 contourNormal(vec2 uv) {                                              // unit vector away from the contour
    vec2 s = 1.5 / vec2(textureSize(iChannel%d, 0));
    vec2 g = vec2(contourDistance(uv + vec2(s.x, 0.0)) - contourDistance(uv - vec2(s.x, 0.0)),
                  contourDistance(uv + vec2(0.0, s.y)) - contourDistance(uv - vec2(0.0, s.y)));
    float l = length(g);
    return l > 1e-6 ? g / l : vec2(0.0, 1.0);
}
"""


def helpers(channel):
    return FIELD_GLSL.replace("%d", str(channel))


@lru_cache(maxsize=256)
def _declares(ident, _revision):
    folder = catalog.user_dir() if catalog.USER_ID_RE.fullmatch(ident) else None
    try:
        source = catalog.load_source(folder or os.path.join(catalog.RAIZ_DIR, "shaders"), ident)
        return bool(_DECLARED.search(source))
    except (OSError, ValueError):
        return False


def uses_contours(ident):
    return isinstance(ident, str) and _declares(ident, catalog.revision(ident))


# ---- which contours a picture sees ----

def _outline(zone):
    return zone.get("_shape") or zone["points"]


def _bounds(points):
    xs, ys = zip(*points)
    return min(xs), min(ys), max(xs), max(ys)


def _inside(contour, box):
    """The contour in coordinates of the box, or None if it lies outside it or covers nearly all of it."""
    left, top, right, bottom = box
    local = tuple(((x - left) / (right - left), (y - top) / (bottom - top)) for x, y in contour)
    x0, y0, x1, y1 = _bounds(local)
    width, height = min(x1, 1) - max(x0, 0), min(y1, 1) - max(y0, 0)
    return local if width > 0 and height > 0 and width * height < _FULL_COVER else None


def _seen(zones, box, skip=None):
    contours = (_inside(_outline(zone), box) for index, zone in enumerate(zones)
                if index != skip and zone.get("enabled", True))
    return tuple(contour for contour in contours if contour)


def prepare(outputs, position, aspect, energy=0.0):
    """Morph the zones of the visible outputs for this frame and find what each shader sees.

    Returns (contours of the main picture, {slot: contours} of the zones). Contours are (tuple of contours, inverted).
    """
    canvas, slots = [], {}
    for number, output in enumerate(outputs):
        zones = output.get("zones") or ()
        for zone in zones:
            zone.pop("_shape", None)
            if zone.get("morph") and zone.get("enabled", True):
                shape = contour_at(zone["points"], zone["morph"], position, aspect, energy)
                if shape is not None:
                    zone["_shape"] = shape
        region = output.get("region", {"x": 0, "y": 0, "w": 1, "h": 1})
        canvas += (tuple((region["x"] + x * region["w"], region["y"] + y * region["h"]) for x, y in contour)
                   for contour in _seen(zones, (0, 0, 1, 1)))
        for index, zone in enumerate(zones):
            zone.pop("_slot", None)
            if zone.get("mode") != "shader" or not zone.get("enabled", True) or not uses_contours(zone.get("shader")):
                continue
            box = _bounds(zone["points"])
            seen = _seen(zones, box, index)
            zone["_slot"] = number, index
            slots[number, index] = (seen, False) if seen else ((_local(_outline(zone), box),), True)
    return (tuple(canvas), False) if canvas else None, slots


def _local(contour, box):
    left, top, right, bottom = box
    return tuple(((x - left) / (right - left), (y - top) / (bottom - top)) for x, y in contour)


def moving_height(contours):
    """Rows of the field while the contours move: every edge costs time in every pixel, 25 times a second."""
    edges = sum(map(len, contours))
    return next((rows for limit, rows in _MOVING_HEIGHTS if edges <= limit), 64)


def lighter(contour, tolerance=.0025):
    """The contour without the points that hardly bend it; never drops two in a row, so the error cannot add up."""
    if len(contour) < 12:
        return contour
    kept, dropped = [contour[0]], False
    for (x, y), (nx, ny) in zip(contour[1:], [*contour[2:], contour[0]]):
        px, py = kept[-1]
        dx, dy = nx - px, ny - py
        if not dropped and abs((x - px) * dy - (y - py) * dx) <= tolerance * hypot(dx, dy):
            dropped = True
        else:
            kept.append((x, y))
            dropped = False
    return kept


def segments(contours, aspect):
    """The rows of the segment texture, four numbers each. Per edge: its ends in picture heights; start and share along
    the contour, zone, length. Per contour: its bounds; its first edge and how many it has."""
    ends, places, bounds, ranges = array("f"), array("f"), array("f"), array("f")
    for number, contour in enumerate(contours):
        points = [(x * aspect, y) for x, y in contour]
        edges = [(a, b, hypot(b[0] - a[0], b[1] - a[1])) for a, b in zip(points, [*points[1:], points[0]])]
        length = sum(edge[2] for edge in edges)
        first = len(ends) // 4
        if length <= 0 or first + len(edges) > MAX_SEGMENTS or len(bounds) // 4 >= MAX_CONTOURS:
            continue
        bounds.extend(_bounds(points))
        ranges.extend((first, len(edges), 0, 0))
        at, name = 0.0, (number + 1) * .618034 % 1.0
        for a, b, size in edges:
            ends.extend((*a, *b))
            places.extend((at / length, size / length, name, length))
            at += size
    return ends, places, bounds, ranges


_FIELD_FS = """#version 300 es
precision highp float;
precision highp int;
uniform highp sampler2D segments;
uniform int contourCount;
uniform vec3 view;          // texture width and height, picture aspect
uniform float side;         // -1 = seen from the inside
out vec4 fragColor;

void main() {
    vec2 p = vec2(gl_FragCoord.x / view.x * view.z, 1.0 - gl_FragCoord.y / view.y);
    float best = 1e6;
    int nearest = 0;
    float at = 0.0;
    bool inside = false;
    for (int c = 0; c < contourCount; c++) {
        // A contour whose bounds are further away than an edge already found cannot matter: most are skipped.
        vec4 bounds = texelFetch(segments, ivec2(c, 2), 0);
        vec2 off = max(max(bounds.xy - p, p - bounds.zw), 0.0);
        if (dot(off, off) >= best) continue;
        ivec2 range = ivec2(texelFetch(segments, ivec2(c, 3), 0).xy);
        bool odd = false;
        for (int i = range.x; i < range.x + range.y; i++) {
            vec4 e = texelFetch(segments, ivec2(i, 0), 0);
            vec2 a = e.xy - p, along = e.zw - e.xy;
            float t = clamp(-dot(a, along) / max(dot(along, along), 1e-12), 0.0, 1.0);
            vec2 to = a + t * along;
            float d = dot(to, to);
            if (d < best) {
                best = d;
                nearest = i;
                at = t;
            }
            if ((e.y > p.y) != (e.w > p.y) && p.x < e.x + along.x * (p.y - e.y) / along.y) odd = !odd;
        }
        inside = inside || odd;
    }
    vec4 m = texelFetch(segments, ivec2(nearest, 1), 0);
    vec3 place = contourCount > 0 ? vec3(m.x + m.y * at, m.zw) : vec3(0.0);
    float distance_ = contourCount > 0 ? sqrt(best) : 10.0;
    fragColor = vec4(side * (inside ? -distance_ : distance_), place);
}
"""


class ContourField:
    """The texture of one shader, drawn again only when the contours change."""

    def __init__(self, gl):
        self._gl = gl
        self._program = None
        self._segments = None
        self._targets = {}          # {(width, height): (fbo, texture)}
        self._key = None
        self._previous = None
        self.texture = self.width = self.height = 0

    def _target(self, width, height):
        if (width, height) not in self._targets:
            gl = self._gl
            texture = _entero(gl.glGenTextures(1))
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA16F, width, height, 0, gl.GL_RGBA, gl.GL_HALF_FLOAT, None)
            self._sampling(gl.GL_LINEAR)
            fbo = _entero(gl.glGenFramebuffers(1))
            self._targets[width, height] = fbo, texture
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
            gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, texture, 0)
            if gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER) != gl.GL_FRAMEBUFFER_COMPLETE:
                raise RuntimeError("this context cannot draw the contour field (half float)")
        return self._targets[width, height]

    def _sampling(self, kind):
        gl = self._gl
        for name, value in ((gl.GL_TEXTURE_MIN_FILTER, kind), (gl.GL_TEXTURE_MAG_FILTER, kind),
                            (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE), (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, name, value)

    def update(self, seen, aspect, draw):
        """`seen` as in prepare (None = the sample facade). Leaves its own framebuffer bound if it draws."""
        contours, inverted = seen or (SAMPLE_FACADE, False)
        wanted = contours, inverted, round(aspect, 4)
        # While something moves a coarse field is enough; the fine one is drawn once it stops.
        moving = self._previous is not None and wanted != self._previous
        self._previous = wanted
        rows = moving_height(contours) if moving else STILL_HEIGHT
        if self._key == (wanted, rows):
            return False
        gl = self._gl
        width = max(16, min(2 * rows, round(rows * aspect)))
        fbo, texture = self._target(width, rows)
        if self._program is None:
            self._program = compilar_programa(gl, VERTICE_PANTALLA, _FIELD_FS)
            self._segments = _entero(gl.glGenTextures(1))
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._segments)
            gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA32F, MAX_SEGMENTS, 4, 0, gl.GL_RGBA, gl.GL_FLOAT, None)
            self._sampling(gl.GL_NEAREST)
        rows_of_data = segments([lighter(contour) for contour in contours] if moving else contours, aspect)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._segments)
        for row, values in enumerate(rows_of_data):
            if values:
                gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, row, len(values) // 4, 1, gl.GL_RGBA, gl.GL_FLOAT, values.tobytes())
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
        gl.glViewport(0, 0, width, rows)
        gl.glUseProgram(self._program)
        gl.glUniform1i(gl.glGetUniformLocation(self._program, "segments"), 0)
        gl.glUniform1i(gl.glGetUniformLocation(self._program, "contourCount"), len(rows_of_data[2]) // 4)
        gl.glUniform3f(gl.glGetUniformLocation(self._program, "view"), float(width), float(rows), float(aspect))
        gl.glUniform1f(gl.glGetUniformLocation(self._program, "side"), -1.0 if inverted else 1.0)
        draw()
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        self.texture, self.width, self.height = texture, width, rows
        self._key = wanted, rows
        return True

    def release(self):
        gl = self._gl
        for fbo, texture in self._targets.values():
            _borrar(gl, "Framebuffers", fbo)
            _borrar(gl, "Textures", texture)
        self._targets.clear()
        _borrar(gl, "Textures", self._segments)
        if self._program is not None:
            gl.glDeleteProgram(self._program)
        self._program = self._segments = self._key = self._previous = None
        self.texture = 0
