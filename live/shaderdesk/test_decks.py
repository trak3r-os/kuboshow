"""Pruebas de decks.py sin GPU: registro, que decks se dibujan segun mix, errores de
compilacion/render con fuentes falsas, cambio de shader sin salto y mezcla de referencia.
Ejecutar: python3 -m unittest -q test_decks   (en live/shaderdesk)."""
import os
import sys
import tempfile
import unittest

import decks
import show


class GLFalso:
    """Registra las llamadas GL; los shaders cuyo codigo contiene 'FALLA' no compilan."""

    def __init__(self):
        self.llamadas = []
        self._sig = 100
        self._fuentes = {}
        self.fb_enlazado = 7                    # FBO "de pantalla" que debe restaurarse
        self.viewport = [0, 0, 640, 360]

    def __getattr__(self, nombre):
        if nombre.startswith("GL_"):
            valor = 0xA000 + (abs(hash(nombre)) % 0x1000)
            setattr(self, nombre, valor)
            return valor
        if nombre.startswith("gl"):
            def llamar(*args, **kw):
                self.llamadas.append((nombre,) + args)
            return llamar
        raise AttributeError(nombre)

    def _nuevo(self):
        self._sig += 1
        return self._sig

    def contar(self, nombre):
        return sum(1 for c in self.llamadas if c[0] == nombre)

    # --- con valor de retorno ---
    def glCreateShader(self, tipo):
        sh = self._nuevo()
        self.llamadas.append(("glCreateShader", tipo))
        return sh

    def glShaderSource(self, sh, fuente):
        self._fuentes[sh] = fuente

    def glGetShaderiv(self, sh, pname):
        return 0 if "FALLA" in self._fuentes.get(sh, "") else 1

    def glGetShaderInfoLog(self, sh):
        return b"0:1(1): error: FALLA simulada"

    def glCreateProgram(self):
        self.llamadas.append(("glCreateProgram",))
        return self._nuevo()

    def glGetProgramiv(self, p, pname):
        return 1

    def glGetUniformLocation(self, p, nombre):
        return 3

    def glGenTextures(self, n):
        self.llamadas.append(("glGenTextures", n))
        return self._nuevo()

    def glGenFramebuffers(self, n):
        self.llamadas.append(("glGenFramebuffers", n))
        return self._nuevo()

    def glCheckFramebufferStatus(self, t):
        return self.GL_FRAMEBUFFER_COMPLETE

    def glGetIntegerv(self, pname):
        return list(self.viewport) if pname == self.GL_VIEWPORT else self.fb_enlazado

    def glBindFramebuffer(self, t, fbo):
        self.llamadas.append(("glBindFramebuffer", t, fbo))

    def glViewport(self, *a):
        self.llamadas.append(("glViewport",) + a)

    def glGenVertexArrays(self, n):
        return self._nuevo()


class FuenteFalsa(decks.DeckSource):
    """Fuente de pruebas: cuenta init/render/release y puede fallar a voluntad."""
    nombre = "falsa"
    falla_init = False
    falla_render = False

    def __init__(self):
        self.inits = 0
        self.renders = 0
        self.releases = 0
        self.ultimo_fbo = None

    def init(self, gl, w, h):
        if self.falla_init:
            raise RuntimeError("init roto")
        self.inits += 1

    def render(self, ctx):
        if self.falla_render:
            raise RuntimeError("render roto")
        self.renders += 1
        self.ultimo_fbo = ctx.fbo
        return None

    def release(self):
        self.releases += 1


def _registro(**clases):
    """Registro de pruebas: cada nombre -> subclase propia de FuenteFalsa (contadores aparte)."""
    reg, instancias = {}, {}
    for nombre, base in clases.items():
        def fabrica(base=base, nombre=nombre):
            inst = base()
            instancias.setdefault(nombre, []).append(inst)
            return inst
        reg[nombre] = fabrica
    return reg, instancias


def _params(**kw):
    p = {"deckA": "a", "deckB": "b", "mix": 0.0, "blend": "normal",
         "hue": 0.5, "level": 0.7, "speed": 1.0}
    p.update(kw)
    return p


class PruebasRegistro(unittest.TestCase):

    def test_fuentes_incluidas(self):
        for nombre in ("neon", "grid", "texture", "object", "live"):
            self.assertIn(nombre, decks.SOURCES)
        self.assertFalse(decks.SOURCES["texture"].es_marcador)      # fuentes reales de decks_texture
        self.assertFalse(decks.SOURCES["live"].es_marcador)
        self.assertFalse(decks.SOURCES["object"].es_marcador)       # fuente real de decks_object
        self.assertFalse(decks.SOURCES["neon"].es_marcador)
        self.assertFalse(decks.SOURCES["grid"].es_marcador)

    def test_nombres_cubren_el_enum_del_modelo(self):
        import model
        for opcion in model.PARAMS["deckA"]["options"]:
            self.assertIn(opcion, decks.SOURCES)

    def test_lista_de_opcionales(self):
        self.assertEqual(decks.FUENTES_OPCIONALES, ["decks_texture", "decks_object", "decks_text", "decks_sprite"])

    def test_register_directo_y_decorador(self):
        previo = dict(decks.SOURCES)
        try:
            class X(decks.DeckSource):
                pass

            self.assertIs(decks.register("x_prueba", X), X)
            self.assertIs(decks.SOURCES["x_prueba"], X)

            @decks.register("y_prueba")
            class Y(decks.DeckSource):
                pass

            self.assertIs(decks.SOURCES["y_prueba"], Y)
        finally:
            decks.SOURCES.clear()
            decks.SOURCES.update(previo)

    def test_opcional_inexistente_se_ignora(self):
        self.assertEqual(decks.cargar_opcionales(["modulo_que_no_existe_jamas"]), [])

    def test_opcional_que_registra_una_fuente(self):
        previo = dict(decks.SOURCES)
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "decks_prueba_ext.py"), "w") as f:
                f.write("import decks\n"
                        "class E(decks.DeckSource):\n    pass\n"
                        "decks.register('ext_prueba', E)\n")
            sys.path.insert(0, d)
            try:
                self.assertEqual(decks.cargar_opcionales(["decks_prueba_ext"]), ["decks_prueba_ext"])
                self.assertIn("ext_prueba", decks.SOURCES)
            finally:
                sys.path.remove(d)
                sys.modules.pop("decks_prueba_ext", None)
                decks.SOURCES.clear()
                decks.SOURCES.update(previo)

    def test_opcional_roto_no_tumba_nada(self):
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "decks_prueba_roto.py"), "w") as f:
                f.write("raise ValueError('modulo roto')\n")
            with open(os.path.join(d, "decks_prueba_dep.py"), "w") as f:
                f.write("import dependencia_que_no_existe\n")
            sys.path.insert(0, d)
            try:
                self.assertEqual(decks.cargar_opcionales(["decks_prueba_roto", "decks_prueba_dep"]), [])
            finally:
                sys.path.remove(d)


class PruebasMezclaReferencia(unittest.TestCase):

    def test_extremos_son_a_y_b_con_cualquier_blend(self):
        for blend in decks.BLEND_INDICES:
            self.assertAlmostEqual(decks.componer_referencia(0.2, 0.7, 0.0, blend), 0.2)
            if blend not in decks.ALPHA_BLENDS:
                self.assertAlmostEqual(decks.componer_referencia(0.2, 0.7, 1.0, blend), 0.7)

    def test_over_usa_el_alfa_de_b(self):
        self.assertAlmostEqual(decks.componer_referencia(0.2, 0.8, 1.0, "over", ba=0.0), 0.2)
        self.assertAlmostEqual(decks.componer_referencia(0.2, 0.8, 1.0, "over", ba=1.0), 0.8)
        self.assertAlmostEqual(decks.componer_referencia(0.2, 0.8, 0.5, "over", ba=0.5), 0.35)

    def test_mask_recorta_a_con_b(self):
        self.assertAlmostEqual(decks.componer_referencia(0.6, 0.9, 1.0, "mask", ba=0.0), 0.0)
        self.assertAlmostEqual(decks.componer_referencia(0.6, 0.9, 1.0, "mask", ba=1.0), 0.6)
        self.assertAlmostEqual(decks.componer_referencia(0.6, 0.9, 0.5, "mask", ba=0.0), 0.3)
        self.assertAlmostEqual(decks.componer_referencia(0.6, 0.25, 1.0, "maskluma"), 0.15)

    def test_acepta_numpy(self):
        try:
            import numpy as np
        except ImportError:
            self.skipTest("sin numpy")
        a = np.array([0.1, 0.9]); b = np.array([0.5, 0.5])
        r = decks.componer_referencia(a, b, 0.5, "add")
        self.assertAlmostEqual(float(r[0]), 0.6)
        self.assertAlmostEqual(float(r[1]), 1.4)

    def test_glsl_y_python_usan_los_mismos_indices(self):
        self.assertEqual(decks.BLEND_INDICES, {"normal": 0, "add": 1, "screen": 2, "multiply": 3,
                                               "over": 4, "mask": 5, "maskluma": 6})
        for n in (4, 5, 6):
            self.assertIn("deckBlend == %d" % n, decks.GLSL_COMPOSICION)
        self.assertIn("deckBlend == 1", decks.GLSL_COMPOSICION)
        self.assertIn("deckBlend == 2", decks.GLSL_COMPOSICION)
        self.assertIn("deckBlend == 3", decks.GLSL_COMPOSICION)


class PruebasDecks(unittest.TestCase):

    def setUp(self):
        self.gl = GLFalso()
        self.reg, self.inst = _registro(a=FuenteFalsa, b=FuenteFalsa)
        self.d = decks.Decks(self.gl, 640, 360, registro=self.reg)

    def frame(self, **kw):
        return self.d.renderizar(_params(**kw), 1.0, 1.0, 1, vao=5)

    def total(self, nombre):
        return sum(i.renders for i in self.inst.get(nombre, []))

    def test_mix_0_solo_dibuja_a(self):
        r = self.frame(mix=0.0)
        self.assertEqual((self.total("a"), self.total("b")), (1, 0))
        self.assertEqual(r.modo, "A")
        self.assertNotIn("b", self.inst)                  # B ni siquiera se instancia

    def test_modos_alfa_mantienen_a_con_mix_uno(self):
        r = self.frame(mix=1.0, blend="mask")
        self.assertEqual(r.modo, "AB")
        self.assertEqual((self.total("a"), self.total("b")), (1, 1))
        r = self.frame(mix=1.0, blend="over")
        self.assertEqual(r.modo, "AB")

    def test_mix_1_solo_dibuja_b(self):
        r = self.frame(mix=1.0)
        self.assertEqual((self.total("a"), self.total("b")), (0, 1))
        self.assertEqual(r.modo, "B")
        self.assertNotIn("a", self.inst)

    def test_mix_intermedio_dibuja_los_dos(self):
        r = self.frame(mix=0.5)
        self.assertEqual((self.total("a"), self.total("b")), (1, 1))
        self.assertEqual(r.modo, "AB")
        self.assertNotEqual(r.tex_a, r.tex_b)
        self.assertEqual(r.mix, 0.5)

    def test_epsilon_en_los_extremos(self):
        self.assertEqual(self.frame(mix=0.0004).modo, "A")
        self.assertEqual(self.frame(mix=0.9996).modo, "B")
        self.assertEqual(self.frame(mix=0.01).modo, "AB")

    def test_mix_fuera_de_rango_o_basura(self):
        self.assertEqual(self.frame(mix=-3).modo, "A")
        self.assertEqual(self.frame(mix=7).modo, "B")
        self.assertEqual(self.frame(mix="x").modo, "A")

    def test_blend_indices(self):
        for nombre, idx in decks.BLEND_INDICES.items():
            self.assertEqual(self.frame(mix=0.5, blend=nombre).blend, idx)
        self.assertEqual(self.frame(mix=0.5, blend="raro").blend, 0)

    def test_misma_fuente_normal_se_dibuja_una_vez(self):
        r = self.frame(deckA="a", deckB="a", mix=0.5, blend="normal")
        self.assertEqual(self.total("a"), 1)
        self.assertEqual(r.modo, "A")
        self.assertEqual(len(self.inst["a"]), 1)

    def test_misma_fuente_con_blend_comparte_textura(self):
        r = self.frame(deckA="a", deckB="a", mix=0.5, blend="add")
        self.assertEqual(self.total("a"), 1)
        self.assertEqual(r.modo, "AB")
        self.assertEqual(r.tex_a, r.tex_b)

    def test_fbo_se_reutilizan(self):
        self.frame(mix=0.5)
        fbos, texs = self.gl.contar("glGenFramebuffers"), self.gl.contar("glGenTextures")
        for _ in range(5):
            self.frame(mix=0.5)
        self.assertEqual(self.gl.contar("glGenFramebuffers"), fbos)
        self.assertEqual(self.gl.contar("glGenTextures"), texs)
        self.assertEqual(fbos, 2)

    def test_fbo_perezosos(self):
        self.frame(mix=0.0)
        self.assertEqual(self.gl.contar("glGenFramebuffers"), 1)    # solo el de A

    def test_restaura_fbo_y_viewport(self):
        self.gl.viewport = [3, 4, 640, 360]
        self.frame(mix=0.5)
        enlaces = [c for c in self.gl.llamadas if c[0] == "glBindFramebuffer"]
        self.assertEqual(enlaces[-1][2], 7)
        vps = [c for c in self.gl.llamadas if c[0] == "glViewport"]
        self.assertEqual(vps[-1], ("glViewport", 3, 4, 640, 360))

    def test_pasa_parametros_al_contexto(self):
        visto = {}

        class Espia(FuenteFalsa):
            def render(self, ctx):
                visto.update(hue=ctx.hue, level=ctx.level, speed=ctx.speed, t=ctx.tiempo,
                             ahora=ctx.ahora, frame=ctx.frame, w=ctx.ancho, h=ctx.alto)
                return None

        d = decks.Decks(self.gl, 640, 360, registro={"a": Espia, "b": Espia})
        d.renderizar(_params(hue=0.25, level=0.5, speed=2.0), 3.5, 9.0, 42, vao=5)
        self.assertEqual(visto, dict(hue=0.25, level=0.5, speed=2.0, t=3.5, ahora=9.0, frame=42, w=640, h=360))

    def test_render_puede_devolver_una_textura_propia(self):
        class Propia(FuenteFalsa):
            def render(self, ctx):
                return 4242

        d = decks.Decks(self.gl, 640, 360, registro={"a": Propia, "b": Propia})
        self.assertEqual(d.renderizar(_params(mix=0.0), 0, 0, 0).tex_a, 4242)

    def test_se_libera_la_fuente_que_deja_de_usarse(self):
        self.frame(mix=0.5)
        a, b = self.inst["a"][0], self.inst["b"][0]
        self.frame(deckB="a", mix=0.5, blend="add")
        self.assertEqual(b.releases, 1)
        self.assertEqual(a.releases, 0)

    def test_liberar_todo(self):
        self.frame(mix=0.5)
        self.d.liberar()
        self.assertEqual(self.inst["a"][0].releases, 1)
        self.assertEqual(self.inst["b"][0].releases, 1)
        self.assertGreaterEqual(self.gl.contar("glDeleteFramebuffers"), 2)


class PruebasErrores(unittest.TestCase):

    def setUp(self):
        self.gl = GLFalso()

    def test_fuente_desconocida_cae_a_marcador(self):
        d = decks.Decks(self.gl, 64, 36)
        r = d.renderizar(_params(deckA="no_existe", mix=0.0), 0, 0, 0)
        self.assertEqual(r.modo, "A")
        st = d.estado()
        self.assertEqual(st["decks"]["A"]["activa"], "marcador")
        self.assertIn("desconocida", st["decks"]["A"]["error"])
        self.assertIn("desconocida", st["error"])

    def test_init_roto_cae_a_marcador_y_el_otro_deck_sigue(self):
        class Rota(FuenteFalsa):
            falla_init = True

        reg, inst = _registro(a=Rota, b=FuenteFalsa)
        d = decks.Decks(self.gl, 64, 36, registro=reg)
        r = d.renderizar(_params(mix=0.5), 0, 0, 0)
        self.assertEqual(r.modo, "AB")
        st = d.estado()
        self.assertEqual(st["decks"]["A"]["activa"], "marcador")
        self.assertIn("init de a", st["decks"]["A"]["error"])
        self.assertIsNone(st["decks"]["B"]["error"])
        self.assertEqual(st["decks"]["B"]["activa"], "b")

    def test_render_roto_no_propaga_y_se_recupera(self):
        reg, inst = _registro(a=FuenteFalsa, b=FuenteFalsa)
        d = decks.Decks(self.gl, 64, 36, registro=reg)
        d.renderizar(_params(mix=0.0), 0, 0, 0)
        fuente = inst["a"][0]
        fuente.falla_render = True
        for _ in range(3):
            r = d.renderizar(_params(mix=0.0), 0, 0, 0)       # no lanza
            self.assertEqual(r.modo, "A")
        self.assertIn("render roto", d.estado()["decks"]["A"]["error"])
        fuente.falla_render = False
        d.renderizar(_params(mix=0.0), 0, 0, 0)
        self.assertIsNone(d.estado()["decks"]["A"]["error"])
        self.assertIsNone(d.estado()["error"])

    def test_fbo_y_viewport_se_restauran_aunque_falle_la_fuente(self):
        reg, inst = _registro(a=FuenteFalsa, b=FuenteFalsa)
        d = decks.Decks(self.gl, 64, 36, registro=reg)
        d.renderizar(_params(mix=0.0), 0, 0, 0)
        inst["a"][0].falla_render = True
        d.renderizar(_params(mix=0.0), 0, 0, 0)
        enlaces = [c for c in self.gl.llamadas if c[0] == "glBindFramebuffer"]
        self.assertEqual(enlaces[-1][2], 7)

    def test_estado_de_fuentes_registradas_sin_instanciar(self):
        # "texture" tiene ya fuente real (decks_texture): se prueba con un marcador de ese nombre
        registro = dict(decks.SOURCES, texture=decks._clase_marcador("texture"))
        d = decks.Decks(self.gl, 64, 36, registro=registro)
        d.renderizar(_params(deckA="neon", deckB="texture", mix=0.0), 0, 0, 0)
        st = d.estado()
        self.assertEqual(st["decks"]["A"]["activa"], "neon")
        self.assertTrue(st["decks"]["A"]["renderiza"])
        self.assertEqual(st["decks"]["B"]["activa"], "marcador")      # aun sin instanciar
        self.assertFalse(st["decks"]["B"]["renderiza"])
        self.assertEqual(st["modo"], "A")


class PruebasNeon(unittest.TestCase):
    """Cambio de shader sin salto, con GL falso: el codigo fuente se inyecta, 'FALLA' no compila."""

    FUENTES = {
        "bueno": "void mainImage(out vec4 c, in vec2 f){ c = vec4(1.0); }",
        "otro": "void mainImage(out vec4 c, in vec2 f){ c = vec4(0.5); }",
        "roto": "void mainImage(out vec4 c, in vec2 f){ FALLA }",
    }

    def setUp(self):
        self.gl = GLFalso()
        self.d = decks.Decks(self.gl, 64, 36)
        self.n = 0
        self.t = 0.0
        # la fuente neon es una clase del registro: se parchea su carga de ficheros
        self._cargar = decks.Neon._cargar
        decks.Neon._cargar = lambda s, ident: self.FUENTES[ident]

    def tearDown(self):
        decks.Neon._cargar = self._cargar

    def frame(self, shader, dt=0.04, **kw):
        self.n += 1
        self.t += dt
        return self.d.renderizar(_params(deckA="neon", deckB="grid", shader=shader, **kw),
                                 self.t, self.t, self.n, vao=5)

    def neon(self):
        return self.d._ent["neon"].inst

    def programas_creados(self):
        return self.gl.contar("glCreateProgram")

    def test_arranque_normal(self):
        self.frame("bueno")
        e = self.d.estado()["fuentes"]["neon"]
        self.assertEqual((e["shader"], e["pedido"], e["error"]), ("bueno", "bueno", None))

    def test_arranque_con_shader_roto_no_deja_negro(self):
        self.frame("roto")
        e = self.d.estado()["fuentes"]["neon"]
        self.assertEqual(e["shader"], "(respaldo)")
        self.assertIn("FALLA", e["error"])
        self.assertIn("FALLA", self.d.estado()["error"])
        self.assertEqual(self.gl.contar("glDrawArrays"), 1)           # se dibujo algo

    def test_cambio_correcto_descarta_el_viejo_despues(self):
        self.frame("bueno")
        viejo = self.neon()._prog
        self.frame("otro")
        self.assertNotEqual(self.neon()._prog, viejo)
        self.assertEqual(self.neon().estado()["shader"], "otro")
        borrados = [c[1] for c in self.gl.llamadas if c[0] == "glDeleteProgram"]
        self.assertIn(viejo, borrados)

    def test_fallo_conserva_el_viejo_y_sigue_dibujando(self):
        self.frame("bueno")
        viejo = self.neon()._prog
        dibujos = self.gl.contar("glDrawArrays")
        self.frame("roto")
        self.assertEqual(self.neon()._prog, viejo)                    # el viejo sigue vivo
        self.assertNotIn(viejo, [c[1] for c in self.gl.llamadas if c[0] == "glDeleteProgram"])
        e = self.neon().estado()
        self.assertEqual(e["shader"], "bueno")
        self.assertEqual(e["pedido"], "roto")
        self.assertIn("roto", e["error"])
        self.assertGreater(self.gl.contar("glDrawArrays"), dibujos)   # y dibuja con el viejo

    def test_fallo_no_se_reintenta_cada_fotograma(self):
        self.frame("bueno")
        self.frame("roto")
        creados = self.programas_creados()
        for _ in range(10):
            self.frame("roto")
        self.assertEqual(self.programas_creados(), creados)

    def test_tras_fallo_se_puede_cambiar_a_otro_bueno(self):
        self.frame("bueno")
        self.frame("roto")
        self.frame("otro")
        e = self.neon().estado()
        self.assertEqual((e["shader"], e["error"]), ("otro", None))

    def test_volver_al_activo_limpia_el_error(self):
        self.frame("bueno")
        self.frame("roto")
        self.frame("bueno")
        self.assertIsNone(self.neon().estado()["error"])

    def test_fundido_se_activa_y_termina(self):
        self.frame("bueno")
        self.frame("otro")                                            # fotograma consecutivo: hay fundido
        self.assertGreaterEqual(self.gl.contar("glCopyTexSubImage2D"), 1)
        self.assertGreaterEqual(self.gl.contar("glEnable"), 1)        # GL_BLEND del fundido
        habilitados = self.gl.contar("glEnable")
        for _ in range(20):                                           # 20 * 0.04 s > 0.3 s
            self.frame("otro")
        habilitados2 = self.gl.contar("glEnable")
        for _ in range(3):
            self.frame("otro")
        self.assertEqual(self.gl.contar("glEnable"), habilitados2)    # ya no se funde
        self.assertGreater(habilitados2, 0)
        self.assertGreaterEqual(habilitados2, habilitados)

    def test_sin_fundido_si_el_fotograma_previo_no_se_dibujo(self):
        self.frame("bueno")
        self.frame("bueno", mix=1.0)           # solo B (grid): neon no se dibuja
        self.frame("bueno", mix=1.0)
        copias = self.gl.contar("glCopyTexSubImage2D")
        self.frame("otro", mix=0.0)            # neon vuelve con otro shader: su FBO esta rancio
        self.assertEqual(self.gl.contar("glCopyTexSubImage2D"), copias)

    def test_release_libera_programas(self):
        self.frame("bueno")
        self.frame("otro")
        self.d.liberar()
        self.assertGreaterEqual(self.gl.contar("glDeleteProgram"), 2)


class PruebaStore(unittest.TestCase):

    def test_estado_expone_el_render(self):
        s = show.Store()
        self.assertIsNone(s.state()["render"])
        s.set_render_status({"decks": {"A": {"activa": "neon"}}, "error": None})
        self.assertEqual(s.state()["render"]["decks"]["A"]["activa"], "neon")

    def test_snapshot_no_cambia(self):
        s = show.Store()
        s.set_render_status({"x": 1})
        self.assertNotIn("render", s.snapshot())


if __name__ == "__main__":
    unittest.main()
