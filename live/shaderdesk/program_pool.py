"""Linked programs that are kept when their owner lets go of them.

A Pi 4 freezes the picture for seconds the first time a program is used after the desk starts, and the sources
delete theirs as soon as another shader takes over. The renderer wraps its `gl` in PooledGL: a delete then only
parks the program, and the next build of the same two sources gets it back, with its uniforms at zero as a fresh
link would leave them. Each program still has one owner at a time. decks_gl.compilar_programa uses the pool.
"""
from collections import OrderedDict

from decks_gl import _entero

# Programs nobody is using that stay alive (the oldest is deleted first). A show of 57 scenes with timed
# pictures uses well under this.
KEPT = 128


class ProgramPool:
    def __init__(self, gl, kept=KEPT):
        self.gl = gl
        self.kept = kept
        self.built = 0              # programs compiled and linked since the renderer started
        self.building = False
        self._keys = {}             # program -> (vertex source, fragment source)
        self._parked = OrderedDict()        # program -> key, oldest first
        self._by_key = {}           # key -> [parked programs]

    def take(self, key):
        """A parked program of these sources, or None."""
        while self._by_key.get(key):
            program = self._by_key[key].pop()
            del self._parked[program]
            try:
                _zero_uniforms(self.gl, program)
                return program
            except Exception:
                self._delete(program)       # build it again instead
        return None

    def keep(self, program, key):
        """A program that has just been linked."""
        self.built += 1
        self._keys[program] = key

    def park(self, program):
        """True if the program stays alive and must not be deleted now."""
        key = self._keys.get(program)
        if key is None:
            return False
        if program not in self._parked:
            self._parked[program] = key
            self._by_key.setdefault(key, []).append(program)
            while len(self._parked) > self.kept:
                oldest, old_key = self._parked.popitem(last=False)
                self._by_key[old_key].remove(oldest)
                self._delete(oldest)
        return True

    def _delete(self, program):
        self._keys.pop(program, None)
        self.gl.glDeleteProgram(program)


def _zero_uniforms(gl, program):
    """Every uniform back to zero. GLSL ES has no initialisers, so this is the state after a link."""
    previous = _entero(gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM))
    gl.glUseProgram(program)
    try:
        floats = {gl.GL_FLOAT: gl.glUniform1f, gl.GL_FLOAT_VEC2: gl.glUniform2f,
                  gl.GL_FLOAT_VEC3: gl.glUniform3f, gl.GL_FLOAT_VEC4: gl.glUniform4f}
        sizes = {gl.GL_FLOAT: 1, gl.GL_FLOAT_VEC2: 2, gl.GL_FLOAT_VEC3: 3, gl.GL_FLOAT_VEC4: 4}
        matrices = {gl.GL_FLOAT_MAT2: (gl.glUniformMatrix2fv, 4), gl.GL_FLOAT_MAT3: (gl.glUniformMatrix3fv, 9),
                    gl.GL_FLOAT_MAT4: (gl.glUniformMatrix4fv, 16)}
        ints = {gl.GL_INT_VEC2: (gl.glUniform2i, 2), gl.GL_INT_VEC3: (gl.glUniform3i, 3),
                gl.GL_INT_VEC4: (gl.glUniform4i, 4), gl.GL_BOOL_VEC2: (gl.glUniform2i, 2),
                gl.GL_BOOL_VEC3: (gl.glUniform3i, 3), gl.GL_BOOL_VEC4: (gl.glUniform4i, 4)}
        for index in range(int(gl.glGetProgramiv(program, gl.GL_ACTIVE_UNIFORMS))):
            name, count, kind = gl.glGetActiveUniform(program, index)[:3]
            name = name.decode() if isinstance(name, bytes) else str(getattr(name, "value", name))
            name = name.split("\0")[0]
            array = name.endswith("[0]")
            for item in range(int(count)):
                location = gl.glGetUniformLocation(program, "%s[%d]" % (name[:-3], item) if array else name)
                if location < 0:
                    continue
                kind = int(kind)
                if kind in floats:
                    floats[kind](location, *([0.0] * sizes[kind]))
                elif kind in matrices:
                    call, length = matrices[kind]
                    call(location, 1, False, [0.0] * length)
                elif kind in ints:
                    call, length = ints[kind]
                    call(location, *([0] * length))
                elif kind in (gl.GL_UNSIGNED_INT,):
                    gl.glUniform1ui(location, 0)
                else:                   # int, bool and every sampler
                    gl.glUniform1i(location, 0)
    finally:
        gl.glUseProgram(previous)


class PooledGL:
    """The `gl` module with deletes of pooled programs turned into parking."""

    def __init__(self, gl, kept=KEPT):
        self._real = gl
        self.program_pool = ProgramPool(gl, kept)

    def __getattr__(self, name):
        value = getattr(self._real, name)
        setattr(self, name, value)          # only the first lookup of a name goes through here
        return value

    def glDeleteProgram(self, program):
        if not self.program_pool.park(program):
            self._real.glDeleteProgram(program)
