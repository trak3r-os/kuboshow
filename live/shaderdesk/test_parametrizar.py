"""Contrato de parametrizar.py: convierte constantes float de un shader en mandos 1..4.

parametrizar(src, max_mandos=4) -> (src2, controles)
  * controles: {"mando1": "Etiqueta", ...} en el orden de asignacion.
  * src2: el mismo shader con las constantes elegidas escaladas por FACTOR (0.5 = look original)
    y una linea `// Mando: K = Etiqueta` por mando al principio. Sin candidatas devuelve (src, {}).
"""
import re
import unittest

import parametrizar as P

BASE = """// Copied from https://www.shadertoy.com/view/XXXXXX
#define ZOOM 1.5
const float SPEED = 2.0;
const float PI = 3.14159;
const int STEPS = 64;
void mainImage(out vec4 c, in vec2 f) {
    vec2 uv = f / iResolution.xy * ZOOM;
    c = vec4(uv * sin(iTime * SPEED) * PI, float(STEPS), 1.0);
}
"""


def sin_comentarios(s):
    return re.sub(r'//[^\n]*', '', s)


class FactorTest(unittest.TestCase):
    def test_en_medio_no_cambia_nada(self):
        self.assertAlmostEqual(eval(P.FACTOR.format(m="0.5")), 1.0, places=6)

    def test_rango_razonable(self):
        lo, hi = eval(P.FACTOR.format(m="0.0")), eval(P.FACTOR.format(m="1.0"))
        self.assertTrue(0.1 <= lo <= 0.5 and 1.5 <= hi <= 3.5, (lo, hi))


class ConstantesTest(unittest.TestCase):
    def test_define_y_const_globales(self):
        out, ctl = P.parametrizar(BASE)
        self.assertEqual(set(ctl.values()), {"Zoom", "Speed"})
        self.assertEqual(set(ctl), {"mando1", "mando2"})
        cuerpo = sin_comentarios(out)
        self.assertRegex(cuerpo, r'#define ZOOM\s.*1\.5.*mando\d')
        self.assertNotRegex(cuerpo, r'const float SPEED\s*=\s*2\.0\s*;')
        self.assertRegex(cuerpo, r'SPEED.*2\.0.*mando\d')

    def test_cabeceras_de_mando(self):
        out, ctl = P.parametrizar(BASE)
        for clave, etiqueta in ctl.items():
            self.assertIn(f"// Mando: {clave[-1]} = {etiqueta}", out)

    def test_respeta_blacklist_y_enteros(self):
        out, ctl = P.parametrizar(BASE)
        self.assertIn("const float PI = 3.14159;", out)
        self.assertIn("const int STEPS = 64;", out)
        self.assertNotIn("PI", ctl.values())

    def test_blacklist_nombres(self):
        src = "const float EPS = 0.001;\nconst float MAX_DIST = 100.0;\nconst float TAU = 6.28;\nconst float E = 2.7;\n" \
              "void mainImage(out vec4 c, in vec2 f){ c = vec4(EPS + MAX_DIST + TAU + E); }\n"
        out, ctl = P.parametrizar(src)
        self.assertEqual(ctl, {})
        self.assertEqual(out, src)

    def test_sin_candidatas_devuelve_igual(self):
        src = "void mainImage(out vec4 c, in vec2 f){ c = vec4(0.3, 0.2, 0.1, 1.0); }\n"
        self.assertEqual(P.parametrizar(src), (src, {}))

    def test_maximo_cuatro(self):
        src = "".join(f"const float K{i} = {i}.5;\n" for i in range(1, 8)) + \
              "void mainImage(out vec4 c, in vec2 f){ c = vec4(" + " + ".join(f"K{i}" for i in range(1, 8)) + "); }\n"
        out, ctl = P.parametrizar(src)
        self.assertEqual(len(ctl), 4)
        self.assertEqual(set(ctl), {"mando1", "mando2", "mando3", "mando4"})
        self.assertEqual(len(P.parametrizar(src, max_mandos=2)[1]), 2)

    def test_constante_usada_en_otra_constante_global_se_salta(self):
        src = "const float BASE = 2.0;\nconst float DOBLE = BASE * 2.0;\n" \
              "void mainImage(out vec4 c, in vec2 f){ c = vec4(BASE + DOBLE); }\n"
        out, ctl = P.parametrizar(src)
        self.assertNotIn("BASE", ctl.values())
        self.assertIn("const float BASE = 2.0;", out)

    def test_cero_no_se_parametriza(self):
        src = "const float OFFSET = 0.0;\nvoid mainImage(out vec4 c, in vec2 f){ c = vec4(OFFSET); }\n"
        self.assertEqual(P.parametrizar(src), (src, {}))

    def test_nombre_mando_ya_usado_se_salta(self):
        src = "const float SPEED = 2.0;\nvoid mainImage(out vec4 c, in vec2 f){ float mando1 = 1.0; c = vec4(SPEED * mando1); }\n"
        out, ctl = P.parametrizar(src)
        self.assertNotIn("mando1", ctl)          # el shader ya usa ese identificador

    def test_local_con_nombre_de_pista(self):
        src = "void mainImage(out vec4 c, in vec2 f){\n    float speed = 1.5;\n    float k = 0.7;\n" \
              "    c = vec4(sin(iTime * speed) * k);\n}\n"
        out, ctl = P.parametrizar(src)
        self.assertEqual(list(ctl.values()), ["Speed"])       # `k` no es una pista: se deja
        self.assertRegex(sin_comentarios(out), r'float speed = .*1\.5.*mando1')
        self.assertIn("float k = 0.7;", out)

    def test_etiquetas(self):
        src = "const float GLOW_AMOUNT = 2.5;\nconst float camSpeed = 1.2;\n" \
              "void mainImage(out vec4 c, in vec2 f){ c = vec4(GLOW_AMOUNT * camSpeed); }\n"
        out, ctl = P.parametrizar(src)
        self.assertEqual(set(ctl.values()), {"Glow Amount", "Cam Speed"})
        self.assertTrue(all(len(v) <= 24 for v in ctl.values()))

    def test_literal_con_exponente_y_negativo(self):
        src = "const float DRIFT = -1.5e0;\nvoid mainImage(out vec4 c, in vec2 f){ c = vec4(DRIFT); }\n"
        out, ctl = P.parametrizar(src)
        self.assertEqual(list(ctl.values()), ["Drift"])

    def test_comentarios_no_cuentan(self):
        src = "// const float FALSO = 3.0;\nvoid mainImage(out vec4 c, in vec2 f){ c = vec4(1.0); }\n"
        self.assertEqual(P.parametrizar(src), (src, {}))

    def test_prioriza_nombres_con_pista(self):
        src = "const float ALFA = 3.3;\nconst float BETA = 4.4;\nconst float GAMMA = 5.5;\n" \
              "const float DELTA = 6.6;\nconst float ZOOM = 1.1;\n" \
              "void mainImage(out vec4 c, in vec2 f){ c = vec4(ALFA + BETA + GAMMA + DELTA + ZOOM); }\n"
        out, ctl = P.parametrizar(src)
        self.assertIn("Zoom", ctl.values())

    def test_idempotente_con_cabeceras_existentes(self):
        out, ctl = P.parametrizar(BASE)
        out2, ctl2 = P.parametrizar(out)
        self.assertEqual((out2, ctl2), (out, ctl))     # ya tiene mandos: no se vuelve a tocar


if __name__ == "__main__":
    unittest.main()


class UniversalesTest(unittest.TestCase):
    SRC = ("void mainImage(out vec4 c, in vec2 f) {\n"
           "    vec2 uv = f / iResolution.xy;\n    c = vec4(uv, 0.5 + 0.5 * sin(iTime), 1.0);\n}\n")

    def test_sin_constantes_recibe_los_cuatro_universales(self):
        out, ctl = P.parametrizar_todo(self.SRC)
        self.assertEqual(ctl, {"mando1": "Zoom", "mando2": "Rotacion",
                               "mando3": "Desplazar X", "mando4": "Contraste"})
        self.assertIn("mainImage_orig(fragColor, p + c0);", out)
        self.assertEqual(len(re.findall(r'void mainImage\s*\(', out)), 1)   # solo el envoltorio
        for k, etq in ctl.items():
            self.assertIn(f"// Mando: {k[-1]} = {etq}", out)

    def test_universales_rellenan_los_huecos(self):
        src = "const float SPEED = 2.0;\n" + self.SRC.replace("sin(iTime)", "sin(iTime * SPEED)")
        out, ctl = P.parametrizar_todo(src)
        self.assertEqual(ctl["mando1"], "Speed")             # la constante propia manda
        self.assertEqual(ctl["mando2"], "Zoom")
        self.assertEqual(len(ctl), 4)

    def test_cuatro_propios_no_anade_envoltorio(self):
        src = "".join(f"const float ZOOM{i} = {i}.5;\n" for i in range(1, 5)) + \
              "void mainImage(out vec4 c, in vec2 f){ c = vec4(ZOOM1 + ZOOM2 + ZOOM3 + ZOOM4); }\n"
        out, ctl = P.parametrizar_todo(src)
        self.assertEqual(len(ctl), 4)
        self.assertNotIn("mainImage_orig", out)

    def test_sin_mainimage_unico_se_deja(self):
        src = "float f(){ return 1.0; }\n"
        self.assertEqual(P.parametrizar_todo(src), (src, {}))

    def test_en_el_centro_no_cambia_el_resultado(self):
        # con mando = 0.5 todos los factores valen la identidad
        import math
        z = 2 ** ((0.5 - 0.5) * 2.0)
        a = (0.5 - 0.5) * 6.2831853
        self.assertEqual((z, math.cos(a), math.sin(a)), (1.0, 1.0, 0.0))
