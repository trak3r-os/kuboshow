"""Draws the connection banner (the URLs that open the desk) over a finished frame."""
from banner_image import render_banner
from banner_qr import qr_matrix
from decks_gl import _borrar, _entero, compilar_programa, crear_textura
from decks_glsl import VERTICE_PANTALLA

_FS = """#version 300 es
precision highp float;
uniform highp sampler2D tex;
uniform ivec2 size;
out vec4 fragColor;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    fragColor = texelFetch(tex, ivec2(p.x, size.y - 1 - p.y), 0);  // the image is top-down
}
"""


class BannerPass:
    """Full-frame RGBA overlay; the text is rasterised with Pillow only when the lines change."""

    def __init__(self, gl, width, height, vao):
        self.gl, self.w, self.h, self.vao = gl, width, height, vao
        self._prog = None
        self._tex = None
        self._lines = None
        self._qr_url = None

    def _upload(self, lines, qr_url):
        gl = self.gl
        data = render_banner(list(lines), self.w, self.h, qr_matrix(qr_url))
        if self._tex is None:
            self._tex = crear_textura(gl, self.w, self.h)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self._tex)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, self.w, self.h, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, data)
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
        self._lines, self._qr_url = tuple(lines), qr_url

    def draw(self, lines, qr_url=None):
        """Blend the banner over the bound framebuffer; a no-op for empty text."""
        if not any(lines):
            return
        gl = self.gl
        if tuple(lines) != self._lines or qr_url != self._qr_url:
            self._upload(lines, qr_url)
        if self._prog is None:
            self._prog = compilar_programa(gl, VERTICE_PANTALLA, _FS)
        tex_prev = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        blend_on = bool(gl.glIsEnabled(gl.GL_BLEND))
        factors = tuple(_entero(gl.glGetIntegerv(p)) for p in (
            gl.GL_BLEND_SRC_RGB, gl.GL_BLEND_DST_RGB, gl.GL_BLEND_SRC_ALPHA, gl.GL_BLEND_DST_ALPHA))
        try:
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._tex)
            gl.glUseProgram(self._prog)
            gl.glUniform1i(gl.glGetUniformLocation(self._prog, "tex"), 0)
            gl.glUniform2i(gl.glGetUniformLocation(self._prog, "size"), self.w, self.h)
            gl.glBindVertexArray(self.vao)
            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFuncSeparate(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA, gl.GL_ZERO, gl.GL_ONE)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        finally:
            if not blend_on:
                gl.glDisable(gl.GL_BLEND)
            gl.glBlendFuncSeparate(*factors)
            gl.glUseProgram(0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex_prev)

    def release(self):
        if self._tex is not None:
            _borrar(self.gl, "Textures", self._tex)
            self._tex = None
            self._lines = None
