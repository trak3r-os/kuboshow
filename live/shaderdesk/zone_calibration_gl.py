"""Project one contour with numbered vertices and the first-edge direction, or the
four-marker chart that the facade setup finds again in a phone photo."""

from math import hypot

from PIL import Image, ImageDraw

from banner_image import _font
from decks_gl import _borrar, compilar_programa, crear_textura
from decks_glsl import VERTICE_PANTALLA

_CONTOUR = (82, 226, 255, 255)
_FIRST = (255, 174, 81, 255)
_BLACK = (0, 0, 0, 255)
_WHITE = (255, 255, 255, 255)

# Same geometry as FacadeDetect.MARKERS in ui/facade_detect.js: centres TL TR BR BL.
MARKERS = ((.1, .13), (.9, .13), (.9, .87), (.1, .87))
MARKER_SIZE = .16   # of the picture height

_FRAGMENT = """#version 300 es
precision highp float;
uniform highp sampler2D chart;
uniform ivec2 size;
uniform vec4 crop;
out vec4 fragColor;
void main() {
    ivec2 pixel = ivec2(gl_FragCoord.xy);
    ivec2 topDown = ivec2(pixel.x, size.y - 1 - pixel.y);
    vec2 uv = (vec2(topDown) + 0.5) / vec2(size);
    if (uv.x < crop.x || uv.x > 1.0 - crop.y || uv.y < crop.z || uv.y > 1.0 - crop.w) {
        fragColor = vec4(0.0, 0.0, 0.0, 1.0);
    } else {
        fragColor = texelFetch(chart, topDown, 0);
    }
}
"""


def chart_pixels(points, width, height):
    image = Image.new("RGBA", (width, height), _BLACK)
    draw = ImageDraw.Draw(image)
    vertices = [(round(x * (width - 1)), round(y * (height - 1))) for x, y in points]
    line = max(2, round(min(width, height) / 235))
    radius = max(9, round(min(width, height) / 46))
    font = _font(max(12, round(radius * 1.35)))
    draw.polygon(vertices, fill=(15, 40, 48, 255))
    draw.line([*vertices, vertices[0]], fill=_CONTOUR, width=line, joint="curve")

    # A chevron on the first edge makes the direction legible independently of the digits.
    (ax, ay), (bx, by) = vertices[:2]
    length = hypot(bx - ax, by - ay)
    if length > radius * 2.8:
        dx, dy = (bx - ax) / length, (by - ay) / length
        x, y = ax + (bx - ax) * .52, ay + (by - ay) * .52
        back = min(radius, length * .17)
        wing = back * .65
        draw.line([(x - dx * back + dy * wing, y - dy * back - dx * wing), (x, y),
                   (x - dx * back - dy * wing, y - dy * back + dx * wing)],
                  fill=_FIRST, width=line + 1, joint="curve")

    for index, (x, y) in reversed(list(enumerate(vertices, 1))):
        cx = min(max(x, radius + 1), max(radius + 1, width - radius - 2))
        cy = min(max(y, radius + 1), max(radius + 1, height - radius - 2))
        marker = _FIRST if index == 1 else _CONTOUR
        if (cx, cy) != (x, y):
            draw.line(((x, y), (cx, cy)), fill=marker, width=line)
        draw.ellipse((cx - radius, cy - radius, cx + radius, cy + radius),
                     fill=marker, outline=_BLACK, width=1)
        label = str(index)
        left, top, right, bottom = draw.textbbox((0, 0), label, font=font)
        draw.text((cx - (left + right) / 2, cy - (top + bottom) / 2),
                  label, font=font, fill=_BLACK)
    return image.tobytes()


def marker_pixels(width, height):
    """A white, evenly lit field with a QR-style finder pattern (1:1:3:1:1) near each corner."""
    image = Image.new("RGBA", (width, height), _WHITE)
    draw = ImageDraw.Draw(image)
    side = MARKER_SIZE * height
    for u, v in MARKERS:
        left, top = u * width - side / 2, v * height - side / 2
        for inset, colour in ((0, _BLACK), (1, _WHITE), (2, _BLACK)):
            first, last = inset * side / 7, (7 - inset) * side / 7
            draw.rectangle((round(left + first), round(top + first),
                            round(left + last) - 1, round(top + last) - 1), fill=colour)
    return image.tobytes()


class ZoneCalibrationPass:
    def __init__(self, gl, width, height, vao):
        self.gl = gl
        self.width = width
        self.height = height
        self.vao = vao
        self.program = compilar_programa(gl, VERTICE_PANTALLA, _FRAGMENT)
        self.uniforms = {name: gl.glGetUniformLocation(self.program, name)
                         for name in ("chart", "size", "crop")}
        self.texture = crear_textura(gl, width, height)
        self.points = None

    def draw(self, points, crop, markers=False):
        gl = self.gl
        key = "markers" if markers else tuple(map(tuple, points))
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        try:
            if key != self.points:
                data = (marker_pixels(self.width, self.height) if markers
                        else chart_pixels(points, self.width, self.height))
                gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, self.width, self.height,
                                   gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
                self.points = key
            gl.glUseProgram(self.program)
            gl.glUniform1i(self.uniforms["chart"], 0)
            gl.glUniform2i(self.uniforms["size"], self.width, self.height)
            gl.glUniform4f(self.uniforms["crop"], *crop)
            gl.glBindVertexArray(self.vao)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        finally:
            gl.glBindVertexArray(0)
            gl.glUseProgram(0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

    def release(self):
        _borrar(self.gl, "Textures", self.texture)
        self.gl.glDeleteProgram(self.program)
