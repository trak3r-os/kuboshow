import ctypes
from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels

from decks import _borrar, _entero, crear_fbo


class PreviewCapture:
    """Captura de vista previa con OpenGL ES 3 o escritorio. No usa numpy."""
    def __init__(self, gl):
        self.gl = gl
        self.fbo = self.tex = None
        self.w, self.h = 0, 0
        self._buffer = None

    def read(self, width, height, size=None):
        """Devuelve (w,h,bottom_up_RGBA_bytes) desde el framebuffer actual."""
        gl = self.gl
        if size is None:
            scale = min(1, 320 / width, 180 / height)
            size = (max(1, int(width * scale)), max(1, int(height * scale)))
        w, h = size
        draw_fbo = _entero(gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING))
        read_fbo = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        texture = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))

        try:
            if self.fbo is None or self.w != w or self.h != h:
                self.release()
                self.fbo, self.tex = crear_fbo(gl, w, h)
                self.w, self.h = w, h
                self._buffer = ctypes.create_string_buffer(w * h * 4)

            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, draw_fbo)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self.fbo)
            gl.glBlitFramebuffer(0, 0, width, height, 0, 0, w, h,
                                gl.GL_COLOR_BUFFER_BIT, gl.GL_LINEAR)

            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self.fbo)
            glReadPixels(0, 0, w, h, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, self._buffer)
            return w, h, self._buffer.raw
        finally:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, read_fbo)
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, draw_fbo)
            gl.glBindTexture(gl.GL_TEXTURE_2D, texture)

    def release(self):
        """Libera recursos."""
        if self.fbo:
            _borrar(self.gl, "Framebuffers", self.fbo)
            self.fbo = None
        if self.tex:
            _borrar(self.gl, "Textures", self.tex)
            self.tex = None
        self._buffer = None
