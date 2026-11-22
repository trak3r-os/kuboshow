import ctypes
from OpenGL.raw.GL.VERSION.GL_1_0 import glReadPixels

from decks import Decks, _borrar, _entero, crear_fbo
from output_gl import OutputPass


class _GLState:
    def __init__(self, gl):
        self._gl = gl

    def __enter__(self):
        gl = self._gl
        self._draw_fbo = _entero(gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING))
        self._read_fbo = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        vp = gl.glGetIntegerv(gl.GL_VIEWPORT)
        self._viewport = (int(vp[0]), int(vp[1]), int(vp[2]), int(vp[3]))
        self._vao = _entero(gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING))
        self._program = _entero(gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM))
        self._active_texture = _entero(gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE))

        units = [int(gl.GL_TEXTURE0) + n for n in range(5)]
        if self._active_texture not in units:
            units.append(self._active_texture)

        self._textures = {}
        for unit in units:
            gl.glActiveTexture(unit)
            self._textures[unit] = (
                _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)),
                _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_CUBE_MAP)),
            )

        gl.glActiveTexture(self._active_texture)
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        gl = self._gl
        gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, self._draw_fbo)
        gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, self._read_fbo)
        gl.glViewport(*self._viewport)
        gl.glBindVertexArray(self._vao)
        gl.glUseProgram(self._program)

        for unit, (tex_2d, tex_cube) in self._textures.items():
            gl.glActiveTexture(unit)
            gl.glBindTexture(gl.GL_TEXTURE_2D, tex_2d)
            gl.glBindTexture(gl.GL_TEXTURE_CUBE_MAP, tex_cube)

        gl.glActiveTexture(self._active_texture)
        return False


class StagePreviewGL:
    def __init__(self, gl, canvas_width, canvas_height):
        self.gl = gl
        self._max_w = 320
        self._max_h = 180
        cw, ch = canvas_width, canvas_height
        if cw <= 0 or ch <= 0:
            self._w, self._h = 1, 1
        else:
            scale = min(self._max_w / cw, self._max_h / ch)
            self._w = max(1, int(cw * scale))
            self._h = max(1, int(ch * scale))
        self._fbo = None
        self._tex = None
        self._vao = None
        self._decks = None
        self._output = None
        self._frame = 0
        self._t0 = None

    def _ensure(self):
        gl = self.gl
        if self._fbo is None:
            self._fbo, self._tex = crear_fbo(gl, self._w, self._h)
        if self._vao is None:
            arr = gl.glGenVertexArrays(1)
            self._vao = int(arr[0]) if isinstance(arr, (list, tuple)) else int(arr)
        if self._decks is None:
            self._decks = Decks(gl, self._w, self._h)
        if self._output is None:
            self._output = OutputPass(gl, self._w, self._h, self._vao)

    def read(self, snapshot, time):
        gl = self.gl
        if self._t0 is None:
            self._t0 = time
        elapsed = time - self._t0

        with _GLState(gl):
            self._ensure()
            gl.glBindFramebuffer(0x8D40, self._fbo)
            gl.glViewport(0, 0, self._w, self._h)

            result = self._decks.renderizar(snapshot, elapsed, time, self._frame, vao=self._vao)
            err = self._decks.estado().get("error", "")
            if err:
                raise RuntimeError(err)

            modo = {"A": 0, "B": 1, "AB": 2}[result.modo]
            self._output.draw(snapshot, result, modo, self._frame, 0)
            self._output.finish(snapshot)

            buf = ctypes.create_string_buffer(self._w * self._h * 4)
            glReadPixels(0, 0, self._w, self._h, 0x1908, 0x1401, buf)
            data = buf.raw

        self._frame += 1
        return self._w, self._h, data

    def release(self):
        gl = self.gl
        if self._output is not None:
            try:
                self._output.release()
            except Exception:
                pass
            self._output = None
        if self._decks is not None:
            try:
                self._decks.liberar()
            except Exception:
                pass
            self._decks = None
        if self._vao is not None:
            _borrar(gl, "VertexArrays", self._vao)
            self._vao = None
        if self._fbo is not None:
            _borrar(gl, "Framebuffers", self._fbo)
            self._fbo = None
        if self._tex is not None:
            _borrar(gl, "Textures", self._tex)
            self._tex = None
