from collections import OrderedDict
from decks import VERTICE_PANTALLA, _borrar, _entero, compilar_programa, crear_textura
from effects import source, uses_frame, uses_history, HISTORY_KEYS

KEPT = 40       # programs: the hits take 16 for each kind of output (rehearsal.py)


class PostProcess:
    """Lazy GLSL programs and history texture while there is a trail."""

    def __init__(self, gl, base, width, height):
        self.gl = gl
        self.base = base
        self.width = width
        self.height = height
        self._programs = OrderedDict()
        self._feedback_texture = None
        self._feedback_ready = False

    def program(self, enabled, base=None, clave=None):
        """Program with the effects `enabled` applied to `base` (by default the source of
        the constructor). `clave` distinguishes variants of the same base (e.g. with/without mesh)."""
        key = (clave, enabled)
        if key in self._programs:
            self._programs.move_to_end(key)
            return self._programs[key]

        gl = self.gl
        prog = compilar_programa(gl, VERTICE_PANTALLA, source(self.base if base is None else base, enabled))
        uniforms = {}

        # [program, uniforms cache, last mesh uploaded]; the third one is used by the output pass.
        self._programs[key] = [prog, uniforms, None]
        while len(self._programs) > KEPT:
            _, old = self._programs.popitem(last=False)
            gl.glDeleteProgram(old[0])

        return self._programs[key]

    def bind(self, enabled, snapshot, frame, loc):
        gl = self.gl
        for name in enabled:
            value = snapshot[name] if name not in HISTORY_KEYS or self._feedback_ready else 0.
            gl.glUniform1f(loc("fx_" + name), float(value))
        if uses_frame(enabled):
            gl.glUniform1f(loc("fx_frame"), float(frame))
        if uses_history(enabled):
            gl.glActiveTexture(gl.GL_TEXTURE3)
            try:
                if self._feedback_texture is None:
                    self._feedback_texture = crear_textura(gl, self.width, self.height)
                gl.glBindTexture(gl.GL_TEXTURE_2D, self._feedback_texture)
                gl.glUniform1i(loc("fx_history"), 3)
            finally:
                gl.glActiveTexture(gl.GL_TEXTURE0)

    def capture(self):
        gl = self.gl
        if self._feedback_texture is None:
            return
        old_read = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        draw = _entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        gl.glActiveTexture(gl.GL_TEXTURE3)
        old_tex = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        try:
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, draw)
            gl.glBindTexture(gl.GL_TEXTURE_2D, self._feedback_texture)
            gl.glCopyTexSubImage2D(
                gl.GL_TEXTURE_2D, 0, 0, 0, 0, 0, self.width, self.height
            )
            self._feedback_ready = True
        finally:
            gl.glBindTexture(gl.GL_TEXTURE_2D, old_tex)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, old_read)

    def reset(self):
        gl = self.gl
        if self._feedback_texture is not None:
            _borrar(gl, "Textures", self._feedback_texture)
            self._feedback_texture = None
        self._feedback_ready = False

    def release(self):
        self.reset()
        for key, (program, _, _) in self._programs.items():
            self.gl.glDeleteProgram(program)
        self._programs.clear()
