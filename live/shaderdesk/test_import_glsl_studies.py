import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools"))
import import_glsl_studies as studies  # noqa: E402

STUDY = """#version 300 es
precision highp float;
uniform vec2 uResolution;
uniform float uTime, uOpen;
uniform int uCamMode,uLightMode;
uniform vec3 uEye;
out vec4 fragColor;
struct Paint{float hue;};
vec3 render(vec2 p){Paint a;a.hue=uOpen;return vec3(p/uResolution,a.hue+uTime+uEye.x);}
void main(){
    vec3 c=vec3(0);
    for(int i=0;i<4;i++){
        c+=.25*render(gl_FragCoord.xy+float(i));
    }
    if(uLightMode==1&&uCamMode==0)c=c.rrr;
    fragColor=vec4(c,1);
}
"""


class ImportStudiesTest(unittest.TestCase):
    def convert(self, **kw):
        return studies.convert_study(STUDY, "Title", "https://example.org/a.glsl", {}, **kw)

    def test_wraps_main_and_maps_controls(self):
        text, lite = self.convert()
        self.assertTrue(lite)
        self.assertNotIn("#version", text)
        self.assertNotRegex(text, r"(?m)^\s*uniform")
        self.assertIn("void st_main()", text)
        self.assertIn("void mainImage(", text)
        self.assertIn("const vec3 uEye=vec3(0.);", text)
        self.assertIn("// Licencia: MIT", text)
        for number in (1, 2, 3, 4):
            self.assertIn(f"// Mando: {number} =", text)

    def test_reserved_names_are_renamed_everywhere(self):
        text, _ = self.convert()
        self.assertIn("float st_hue;", text)
        self.assertEqual(text.count("a.st_hue"), 2)

    def test_single_sample_keeps_the_weight(self):
        text, _ = self.convert()
        self.assertIn("i<1", text)
        self.assertIn("c*=4.;", text)

    def test_full_keeps_every_sample(self):
        text, lite = self.convert(full=True)
        self.assertFalse(lite)
        self.assertIn("i<4", text)

    def test_pair_average_becomes_one_call(self):
        main = "void main(){vec3 c=.5*(draw(gl_FragCoord.xy+vec2(.2,.2))+draw(gl_FragCoord.xy-vec2(.2,.2)));}"
        text, changed = studies.single_sample(main)
        self.assertTrue(changed)
        self.assertEqual(text.count("draw("), 1)

    def test_unrelated_loops_stay(self):
        main = "void main(){float s=0.;for(int i=0;i<4;i++){s+=float(i);}o=vec4(s)*gl_FragCoord.x;}"
        self.assertEqual(studies.single_sample(main), (main, False))


if __name__ == "__main__":
    unittest.main()
