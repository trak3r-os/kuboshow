from decks import VERTICE_PANTALLA, _BLIT_FS, _borrar, _entero, compilar_programa, crear_textura


class SceneFade:
    """Fade between the previous and the current scene on the same FBO."""

    def __init__(self, gl, w, h, vao):
        self.gl = gl
        self.w, self.h = w, h
        self.vao = vao
        self._tex_prev = None
        self._prog = None

    def freeze(self, draw_previous):
        """Draws the previous scene once and copies its result to a texture."""
        gl = self.gl
        draw_previous()

        fbo_draw = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        read_prev = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        tex_prev = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))

        try:
            if fbo_draw != read_prev:
                gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, fbo_draw)

            if self._tex_prev is None:
                self._tex_prev = crear_textura(gl, self.w, self.h)

            gl.glBindTexture(gl.GL_TEXTURE_2D, self._tex_prev)
            gl.glCopyTexSubImage2D(gl.GL_TEXTURE_2D, 0, 0, 0, 0, 0, self.w, self.h)
        finally:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, read_prev)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex_prev)

    def overlay(self, alpha):
        """Mixes the previous scene with the current one using alpha in [0,1]."""
        gl = self.gl

        if self._prog is None:
            self._prog = compilar_programa(gl, VERTICE_PANTALLA, _BLIT_FS)

        tex_prev = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        blend_enabled = gl.glIsEnabled(gl.GL_BLEND)
        factors = tuple(_entero(gl.glGetIntegerv(pname)) for pname in (
            gl.GL_BLEND_SRC_RGB, gl.GL_BLEND_DST_RGB, gl.GL_BLEND_SRC_ALPHA, gl.GL_BLEND_DST_ALPHA,
        ))

        try:
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._tex_prev)

            gl.glUseProgram(self._prog)
            gl.glUniform1f(gl.glGetUniformLocation(self._prog, "alfa"), float(alpha))
            gl.glUniform1i(gl.glGetUniformLocation(self._prog, "tex"), 0)

            gl.glBindVertexArray(self.vao)

            gl.glEnable(gl.GL_BLEND)
            gl.glBlendFuncSeparate(
                gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA,
                gl.GL_ZERO, gl.GL_ONE,
            )

            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        finally:
            if not blend_enabled:
                gl.glDisable(gl.GL_BLEND)
            gl.glBlendFuncSeparate(*factors)
            gl.glBindVertexArray(0)
            gl.glUseProgram(0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex_prev)

    def release(self):
        """Releases the previous texture; the program remains cached."""
        if self._tex_prev is not None:
            _borrar(self.gl, "Textures", self._tex_prev)
            self._tex_prev = None
