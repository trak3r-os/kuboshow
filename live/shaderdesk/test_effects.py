"""The post-process is optional and each variant contains only its effects."""
import unittest

from effects import EFFECTS, active, source
from model import PARAMS, validate

BASE = """#version 300 es
precision highp float;
uniform vec3 iResolution;
vec3 componer(vec2 uv) {return vec3(uv,0.);}
out vec4 fragColor;
void main() {
    vec2 uv = gl_FragCoord.xy / iResolution.xy;
    vec2 guv = uv;
    bool blackout = false;
    vec4 color = vec4(0.);
    if (!blackout) { color.rgb = componer(guv); }
    // Test pattern overlay.
    fragColor = color;
}
"""


class EffectsTest(unittest.TestCase):
    def test_todos_apagados_por_defecto_y_sin_modificar_shader(self):
        self.assertEqual(active(validate({})["base"]), ())
        self.assertIs(source(BASE, ()), BASE)
        self.assertTrue(all(PARAMS[key]["group"] == "Post-processing" for key, _ in EFFECTS))

    def test_solo_los_uniformes_activos_y_el_reloj_necesario(self):
        grain = source(BASE, ("grain",))
        self.assertIn("fx_grain", grain)
        self.assertIn("fx_frame", grain)
        simple = source(BASE, ("vignette",))
        self.assertIn("fx_vignette", simple)
        self.assertNotIn("fx_frame", simple)
        self.assertNotIn("fx_bloom", simple)
        self.assertNotIn("fx_history", simple)

    def test_frame_clock_matches_the_fragments(self):
        for key, _ in EFFECTS:
            code = source(BASE, (key,))
            declared = "uniform float fx_frame;" in code
            used = "fx_frame" in code.replace("uniform float fx_frame;", "")
            if key not in ("feedback",):
                self.assertTrue(declared or not used, key)

    def test_every_effect_reads_its_amount(self):
        for key, _ in EFFECTS:
            if key != "feedback":
                self.assertGreater(source(BASE, (key,)).count("fx_" + key), 1, key)

    def test_enlazables_por_esquema(self):
        doc = validate({"bindings": [
            {"source": "lfo.1", "param": key, "low": 0, "high": 1}
            for key, _ in EFFECTS
        ]})
        self.assertEqual([binding["param"] for binding in doc["bindings"]],
                         [key for key, _ in EFFECTS])
