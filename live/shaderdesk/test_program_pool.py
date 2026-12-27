"""Programs stay alive after their owner lets go of them, and come back like new."""
import unittest

import decks_gl
from program_pool import PooledGL


class FakeGL:
    GL_VERTEX_SHADER, GL_FRAGMENT_SHADER, GL_COMPILE_STATUS, GL_LINK_STATUS = 1, 2, 3, 4
    GL_CURRENT_PROGRAM, GL_ACTIVE_UNIFORMS = 5, 6
    GL_FLOAT, GL_FLOAT_VEC2, GL_FLOAT_VEC3, GL_FLOAT_VEC4 = 10, 11, 12, 13
    GL_FLOAT_MAT2, GL_FLOAT_MAT3, GL_FLOAT_MAT4 = 14, 15, 16
    GL_INT_VEC2, GL_INT_VEC3, GL_INT_VEC4, GL_BOOL_VEC2, GL_BOOL_VEC3, GL_BOOL_VEC4 = 17, 18, 19, 20, 21, 22
    GL_UNSIGNED_INT = 23

    def __init__(self):
        self.linked, self.deleted, self.set, self.next = [], [], [], 100

    def glCreateShader(self, kind):
        return 1

    def glShaderSource(self, *args):
        pass

    glCompileShader = glDeleteShader = glAttachShader = glShaderSource

    def glGetShaderiv(self, shader, what):
        return 1

    def glCreateProgram(self):
        self.next += 1
        return self.next

    def glLinkProgram(self, program):
        self.linked.append(program)

    def glDeleteProgram(self, program):
        self.deleted.append(program)

    def glGetProgramiv(self, program, what):
        return 2 if what == self.GL_ACTIVE_UNIFORMS else 1

    def glGetIntegerv(self, what):
        return 0

    def glUseProgram(self, program):
        pass

    def glGetActiveUniform(self, program, index):
        return [(b"hue", 1, self.GL_FLOAT), (b"list[0]", 2, 99)][index]

    def glGetUniformLocation(self, program, name):
        return {"hue": 1, "list[0]": 2, "list[1]": 3}[name]

    def glUniform1f(self, location, value):
        self.set.append((location, value))

    def glUniform1i(self, location, value):
        self.set.append((location, value))

    def __getattr__(self, name):            # the other setters are only looked up
        if name.startswith("glUniform"):
            return lambda *args: None
        raise AttributeError(name)


class ProgramPoolTest(unittest.TestCase):
    def setUp(self):
        self.real = FakeGL()
        self.gl = PooledGL(self.real, kept=2)

    def build(self, source):
        return decks_gl.compilar_programa(self.gl, "v", source)

    def test_a_deleted_program_comes_back_instead_of_being_built_again(self):
        first = self.build("a")
        self.gl.glDeleteProgram(first)
        self.assertEqual(self.real.deleted, [])
        self.assertEqual(self.build("a"), first)
        self.assertEqual((self.gl.program_pool.built, self.real.linked), (1, [first]))
        self.assertEqual(self.real.set, [(1, 0.0), (2, 0), (3, 0)])       # as after a link

    def test_two_owners_never_share_one(self):
        first = self.build("a")
        second = self.build("a")
        self.assertNotEqual(first, second)
        self.gl.glDeleteProgram(first)
        self.gl.glDeleteProgram(first)          # twice does not hand it out twice
        self.assertEqual(self.build("a"), first)
        self.assertNotEqual(self.build("a"), first)

    def test_the_oldest_parked_one_is_really_deleted(self):
        programs = [self.build(source) for source in "abc"]
        for program in programs:
            self.gl.glDeleteProgram(program)
        self.assertEqual(self.real.deleted, programs[:1])
        self.assertNotEqual(self.build("a"), programs[0])

    def test_other_programs_and_a_plain_gl_are_left_alone(self):
        self.gl.glDeleteProgram(7)
        self.assertEqual(self.real.deleted, [7])
        plain = FakeGL()
        decks_gl.compilar_programa(plain, "v", "a")
        decks_gl.compilar_programa(plain, "v", "a")
        self.assertEqual(len(plain.linked), 2)


if __name__ == "__main__":
    unittest.main()
