"""shader_import: pasted Shadertoy, standalone GLSL and ISF sources become desk shaders (no GL).
tools/glcheck.py compiles SAMPLES, converted, with real GLES."""
import json
import tempfile
import unittest
from pathlib import Path

import catalog
import shader_import
from shader_import import ConvertError, convert, explain_log

SHADERTOY = """// a comment
void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    fragColor = vec4(uv, 0.5 + 0.5 * sin(iTime), 1.0);
}
"""
SHADERTOY_HARD = """precision mediump float;
uniform float iTime;
uniform vec2 u_resolution;
float speed = 2.0;
float level(vec2 p) { return p.x; }
void mainImage(out vec4 o, in vec2 c) {
    o = vec4(level(c / u_resolution), iTimeDelta * speed, iDate.w, 1.0);
}
void main() {
    mainImage(gl_FragColor, gl_FragCoord.xy);
}
"""
GLSL_ES3 = """#version 300 es
precision mediump float;
uniform float u_time;
uniform vec2 u_resolution;
uniform vec4 u_mouse;
uniform int u_frame;
uniform float speed;
in vec2 vUv;
layout(location = 0) out vec4 fragColor;

vec3 wave(float t) { return vec3(sin(t), cos(t), 0.5); }

void main(void) {
    vec2 st = gl_FragCoord.xy / u_resolution;
    fragColor = vec4(wave(u_time * speed + st.x + vUv.y + u_mouse.x + float(u_frame)), 1.0);
}
"""
GLSL_WEBGL1 = """#ifdef GL_ES
precision mediump float;
#endif
uniform float time;
uniform vec2 resolution;
varying vec2 v_uv;
#define OUT gl_FragColor
void main() {
    vec2 p = v_uv - gl_FragCoord.xy / resolution.y;
    if (p.x > 0.0) { OUT = vec4(p, abs(sin(time)), 1.0); return; }
    OUT = vec4(0.0, 0.0, 0.0, 1.0);
}
"""
ISF = """/*{
  "DESCRIPTION": "test",
  "CREDIT": "Somebody",
  "ISFVSN": "2",
  "CATEGORIES": ["Generator"],
  "INPUTS": [
    {"NAME": "speed", "TYPE": "float", "MIN": 0.0, "MAX": 4.0, "DEFAULT": 1.0, "LABEL": "Speed"},
    {"NAME": "level", "TYPE": "float"},
    {"NAME": "count", "TYPE": "long", "MIN": 1, "MAX": 9, "DEFAULT": 3},
    {"NAME": "zoom", "TYPE": "float", "MIN": 0.5, "MAX": 2.5, "DEFAULT": 0.5},
    {"NAME": "fifth", "TYPE": "float", "DEFAULT": 0.25},
    {"NAME": "invert", "TYPE": "bool", "DEFAULT": true},
    {"NAME": "mode", "TYPE": "long", "VALUES": [0, 1, 2], "LABELS": ["a", "b", "c"], "DEFAULT": 2},
    {"NAME": "tint", "TYPE": "color", "DEFAULT": [1.0, 0.5, 0.0, 1.0]},
    {"NAME": "centre", "TYPE": "point2D", "DEFAULT": [0.5, 0.5]}
  ]
}*/

float ring(vec2 p) { return fract(length(p - centre) * zoom * float(count) - TIME * speed); }

void main() {
    vec2 p = isf_FragNormCoord;
    float v = ring(p) * level + fifth + float(mode) + float(FRAMEINDEX) * 0.0 + TIMEDELTA + float(PASSINDEX) + DATE.w * 0.0;
    vec4 c = tint * v * (gl_FragCoord.x / RENDERSIZE.x);
    gl_FragColor = invert ? vec4(1.0 - c.rgb, 1.0) : c;
}
"""

SAMPLES = {"shadertoy": SHADERTOY, "shadertoy_adapted": SHADERTOY_HARD, "glsl_es3": GLSL_ES3,
           "glsl_webgl1": GLSL_WEBGL1, "isf": ISF}


def isf(inputs=(), body="void main() { gl_FragColor = vec4(1.0); }", **meta):
    return "/*" + json.dumps(dict(meta, INPUTS=list(inputs))) + "*/\n" + body


def pasted(converted):
    """The part of the result that is the user's source (between `#line 1` and the generated tail)."""
    text = converted.source.split("\n#line 1\n", 1)[1]
    return text.split("\n#line %d\n" % shader_import.TAIL_LINE, 1)[0].rstrip("\n")


def entry(converted):
    with tempfile.TemporaryDirectory() as folder:
        (Path(folder) / (converted.id + ".glsl")).write_text(converted.source, encoding="utf-8")
        return catalog.scan(folder)[0]


class Formats(unittest.TestCase):
    def test_every_sample_keeps_its_line_numbers_and_is_runnable(self):
        for name, code in SAMPLES.items():
            with self.subTest(name):
                converted = convert(code, name)
                self.assertEqual(len(pasted(converted).split("\n")), converted.lines)
                self.assertTrue(catalog.runnable(entry(converted)))
                self.assertEqual(converted.id, "user_" + name)

    def test_detection(self):
        self.assertEqual({name: convert(code, "x").format for name, code in SAMPLES.items()}, {
            "shadertoy": "shadertoy", "shadertoy_adapted": "shadertoy", "glsl_es3": "glsl",
            "glsl_webgl1": "glsl", "isf": "isf"})

    def test_plain_shadertoy_is_stored_as_pasted(self):
        converted = convert(SHADERTOY, "Plain")
        self.assertEqual(pasted(converted), SHADERTOY.rstrip())
        self.assertEqual(converted.notes, [])

    def test_shadertoy_main_wrapper_redeclarations_and_stand_ins(self):
        source = convert(SHADERTOY_HARD, "x").source
        self.assertNotRegex(source, r"void main\s*\(\)\s*\{")
        self.assertNotIn("precision mediump", source)
        self.assertNotIn("uniform float iTime", source)
        self.assertIn("#define speed kubo_user_speed", source)
        self.assertIn("#define level kubo_user_level", source)
        self.assertIn("const float iTimeDelta", source)
        self.assertIn("u_resolution = iResolution.xy;", source)
        self.assertIn("void kubo_user_image(out vec4 o, in vec2 c)", source)

    def test_standalone_uniforms_output_and_varying(self):
        converted = convert(GLSL_ES3, "x")
        source = converted.source
        for line in ("u_time = iTime;", "u_resolution = iResolution.xy;", "u_mouse = iMouse;", "u_frame = iFrame;",
                     "vUv = gl_FragCoord.xy / iResolution.xy;", "kubo_main();", "kubo_color = kubo_user_fragColor;"):
            self.assertIn(line, source)
        self.assertNotIn("uniform", pasted(converted))
        self.assertNotIn("#version", source)
        self.assertNotIn("uniform float speed", source)          # the desk's Speed drives it
        self.assertTrue(any("speed" in note for note in converted.notes))

    def test_gl_frag_color_also_through_a_macro(self):
        source = convert(GLSL_WEBGL1, "x").source
        self.assertNotIn("gl_FragColor", source)
        self.assertIn("#define OUT kubo_gl_color", source)

    def test_vec3_output_and_unused_uniform(self):
        source = convert("uniform float u_unused;\nuniform sampler2D u_tex;\nout vec3 colour;\n"
                         "void main() { colour = vec3(1.0); }", "x").source
        self.assertIn("kubo_color = vec4(colour, 1.0);", source)
        self.assertNotIn("uniform", source)

    def test_reserved_names_inside_functions_are_left_alone(self):
        source = convert("float f(float speed) { float level = speed; return level; }\n"
                         "void main() { gl_FragColor = vec4(f(1.0)); }", "x").source
        self.assertNotIn("#define", source)


class Isf(unittest.TestCase):
    def test_first_four_numbers_become_knobs(self):
        converted = convert(ISF, "Rings")
        self.assertEqual(entry(converted)["controls"],
                         {"mando1": "Speed", "mando2": "level", "mando3": "count", "mando4": "zoom"})
        source = converted.source
        self.assertIn("kubo_user_speed = (mando1 < 0.5 ? mix(0.0, 1.0, mando1 * 2.0) : "
                      "mix(1.0, 4.0, mando1 * 2.0 - 1.0));", source)       # 0.5 gives the DEFAULT
        self.assertIn("kubo_user_level = (mando2 < 0.5 ? mix(0.0, 0.5,", source)   # no range: 0..1, its middle
        self.assertIn("count = int(floor(", source)
        self.assertIn("zoom = mix(0.5, 2.5, mando4);", source)             # DEFAULT at the end: linear
        self.assertIn("#define speed kubo_user_speed", source)
        self.assertIn("#undef speed", source)
        self.assertIn("Knob 1 = Speed: 0 to 4, centre (0.5) = 1", converted.notes)
        self.assertIn("(the file's default is 0.5)", " ".join(converted.notes))

    def test_other_inputs_are_constants_at_their_default(self):
        source = convert(ISF, "x").source
        for line in ("float fifth;", "fifth = 0.25;", "invert = true;", "mode = int(2);",
                     "tint = vec4(1.0, 0.5, 0.0, 1.0);", "centre = vec2(0.5, 0.5);"):
            self.assertIn(line, source)

    def test_builtins_and_credit(self):
        converted = convert(ISF, "x")
        for line in ("TIME = iTime;", "RENDERSIZE = iResolution.xy;", "FRAMEINDEX = iFrame;",
                     "isf_FragNormCoord = gl_FragCoord.xy / iResolution.xy;"):
            self.assertIn(line, converted.source)
        self.assertEqual(entry(converted)["author"], "Somebody")
        self.assertEqual(entry(convert(ISF, "x", author="Me"))["author"], "Me")

    def test_single_pass_without_target_is_fine(self):
        self.assertEqual(convert(isf(PASSES=[{}]), "x").format, "isf")

    def test_refusals(self):
        cases = {
            "Multi-pass": [isf(PASSES=[{}, {}]), isf(PASSES=[{"TARGET": "buf"}]), isf(PERSISTENT_BUFFERS=["a"])],
            "imported images": [isf(IMPORTED={"a": {"PATH": "a.png"}})],
            "of type image": [isf([{"NAME": "inputImage", "TYPE": "image"}])],
            "of type audioFFT": [isf([{"NAME": "a", "TYPE": "audioFFT"}])],
            "reads an image": [isf(body="void main() { gl_FragColor = IMG_THIS_PIXEL(x); }")],
            "input name": [isf([{"NAME": "a; }", "TYPE": "float"}]), isf([{"NAME": "TIME", "TYPE": "float"}]),
                           isf([{"NAME": "a", "TYPE": "bool"}, {"NAME": "a", "TYPE": "bool"}])],
            "must be a number": [isf([{"NAME": "a", "TYPE": "float", "DEFAULT": "1) ; //"}]),
                                 isf([{"NAME": "a", "TYPE": "float", "MAX": float("nan")}])],
            "list of up to": [isf([{"NAME": "a", "TYPE": "color", "DEFAULT": "red"}])],
            "not valid JSON": ["/*{\n \"INPUTS\": [,]\n}*/\nvoid main() {}"],
        }
        for message, sources in cases.items():
            for code in sources:
                with self.subTest(code), self.assertRaisesRegex(ConvertError, message):
                    convert(code, "x")


class Refusals(unittest.TestCase):
    def refused(self, code, message):
        with self.assertRaisesRegex(ConvertError, message):
            convert(code, "x")

    def test_unsupplied_inputs(self):
        main = "void mainImage(out vec4 c, in vec2 p) { c = texture(iChannel0, p); }"
        self.refused(main, "nothing supplies iChannel0")
        self.refused("void mainImage(out vec4 c, in vec2 p) { c = vec4(iChannelResolution[0], 1.0); }",
                     "iChannelResolution")
        self.refused("uniform sampler2D u_tex;\nvoid main() { gl_FragColor = texture2D(u_tex, vec2(0)); }",
                     "line 1: .*texture")
        self.refused("\nuniform vec3 u_color;\nvoid main() { gl_FragColor = vec4(u_color, 1.0); }",
                     'line 2: nothing supplies the uniform "vec3 u_color"')
        self.refused("in vec3 vNormal;\nvoid main() { gl_FragColor = vec4(vNormal, 1.0); }", "vertex shader")

    def test_multipass_shadertoy(self):
        image = "void mainImage(out vec4 c, in vec2 p) { c = vec4(0); }\n"
        self.refused("//! pasada A\n" + image + "//! pasada imagen\n" + image, "Multi-pass")
        self.refused("//! iChannel0 = video\n" + image, "Only textures")

    def test_a_supplied_texture_is_accepted(self):
        converted = convert("//! iChannel0 = textura:circuitos\n"
                            "void mainImage(out vec4 c, in vec2 p) { c = texture(iChannel0, p); }", "x")
        self.assertEqual(entry(converted)["channels"], {"imagen": {0: "textura:circuitos"}})

    def test_directives_mean_nothing_outside_shadertoy(self):
        converted = convert("//! a doc comment\nvoid main() { gl_FragColor = vec4(1); }", "x")
        self.assertEqual(entry(converted)["problems"], [])

    def test_no_entry_point_outputs_and_bad_text(self):
        self.refused("float f() { return 1.0; }", "No mainImage")
        self.refused("void main() { }", "writes no colour")
        self.refused("out vec4 a;\nout vec4 b;\nvoid main() {}", "Only one colour output")
        self.refused("out float a;\nvoid main() {}", "vec4 or vec3")
        self.refused('#include "x.glsl"\nvoid main() {}', "#include")
        self.refused("/* open\nvoid main() {}", "unterminated comment")
        self.refused("void main() {\x00}", "control characters")
        self.refused("", "no code")
        self.refused("void main() {}\n" + "/" * shader_import.MAX_SOURCE_BYTES, "128 KB")
        self.refused(None, "must be text")
        self.refused("\ud800", "Unicode")
        with self.assertRaisesRegex(ConvertError, "title"):
            convert(SHADERTOY, "  \n ")


class Metadata(unittest.TestCase):
    def test_ids_are_safe(self):
        self.assertEqual(shader_import.shader_id("Néon ../Waves #2!"), "user_neon_waves_2")
        for title in ("../../etc/passwd", "x" * 200, "日本", "___"):
            self.assertRegex(shader_import.shader_id(title), catalog.USER_ID_RE)
        self.assertNotEqual(shader_import.shader_id("日本"), shader_import.shader_id("中文"))

    def test_header_fields_cannot_inject_code(self):
        converted = convert(SHADERTOY, "T\nvoid x(); \\", author="A\r\n#error", license="L\u2028#error \\")
        self.assertNotRegex(converted.source, r"(?m)^\s*(void x|#error)")
        self.assertNotRegex(converted.source, r"(?m)\\$")

    def test_title_author_licence(self):
        found = entry(convert("// Título: Theirs\n// Autor: Them\n// Licencia: MIT\n" + SHADERTOY, "Mine"))
        self.assertEqual((found["title"], found["author"], found["license_note"]), ("Mine", "Them", "MIT"))
        found = entry(convert(SHADERTOY, "Mine", author="Me", license="CC0"))
        self.assertEqual((found["author"], found["license_note"]), ("Me", "CC0"))
        self.assertEqual(entry(convert(SHADERTOY, "Mine"))["license_note"], "Not stated")

    def test_compiler_log_lines(self):
        log = ("shader compile failed: 0:4(9): error: `b' undeclared\n"
               "0:4(2): warning: unused\n"
               "0:%d(1): error: syntax error\n0:%d(3): error: bad" % (
                   shader_import.TAIL_LINE + 2, shader_import.HEAD_LINE + 1))
        self.assertEqual(explain_log(log, 10), "line 4: `b' undeclared\nafter the last line: syntax error\n"
                                               "generated declarations: bad")
        self.assertEqual(explain_log("program link failed: too many uniforms", 10),
                         "program link failed: too many uniforms")
        self.assertIn("(2 more)", explain_log("\n".join("0:1(1): error: e" for _ in range(10)), 5))


if __name__ == "__main__":
    unittest.main()
