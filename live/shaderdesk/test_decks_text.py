"""Especificacion de decks_text.py (fuente de deck "text": texto 3D extruido) sin GPU.

Contrato (modulo decks_text):
    class Texto3D(decks.DeckSource)   nombre = "text"; se registra en decks.SOURCES["text"] al importar.
        fabricar_escena(gl, w, h) -> Escena3D (gancho: las pruebas lo sustituyen por una falsa)
        init(gl, w, h) / render(ctx) -> id de textura | None / release() / estado() -> dict
    cargar_fuente() -> texto3d.Fuente   cacheada por proceso (las pruebas la sustituyen).
    leer_parametros(params) -> dict     text, depth + los de decks_object (material, rotX/Y/Z, scale,
        posX/posY, spin, pulse, luz, hue, level) saneados y acotados.
Comportamiento:
  - Texto = param "text" (str; si no es str -> "KuboShow"), truncado a 24 caracteres. Se sube la malla
    (escena.subir_malla) solo cuando cambian (texto, profundidad redondeada a 3 decimales); la
    anterior se libera con .liberar(). release() libera malla y escena.
  - Un dibujo por fotograma (comenzar / dibujar_malla / terminar) y devuelve el id de textura.
  - Sin geometria (texto vacio o solo espacios) -> None y sin dibujar (la malla anterior se libera). Sin fuente o con fallo al
    construir la malla -> None, estado()["error"] con el mensaje, sin lanzar y SIN reintentar la misma
    malla en cada fotograma.
  - Autoajuste: la escala efectiva es scale * min(1, 4.4 / ancho_de_la_malla) (ancho = caja x de
    las posiciones de DatosMalla), para que 24 caracteres anchos quepan en pantalla.
  - pulse se pasa a dibujar_malla (ataque instantaneo, caida exponencial) como en Objeto3D.
  - estado() -> {"texto": mostrado, "triangulos": n, ["error": str]}.
"""
import math
import unittest

import decks
import decks_object as do
import decks_text as dt
import model
import texto3d as t3
from test_decks_object import EscenaFalsa, contexto, escala_de


class MallaFalsa:
    def __init__(self, datos):
        self.datos = datos
        self.triangulos = datos.triangulos
        self.liberada = False

    def liberar(self):
        self.liberada = True


class EscenaTexto(EscenaFalsa):
    def __init__(self):
        super().__init__()
        self.subidas = []

    def subir_malla(self, datos):
        m = MallaFalsa(datos)
        self.subidas.append(m)
        return m


class TextoConEscenaFalsa(dt.Texto3D):
    def fabricar_escena(self, gl, w, h):
        return EscenaTexto()


def fuente():
    g = {"H": {"avance": 600, "contornos": [[[0, 0], [500, 0], [500, 700], [0, 700]]]},
         "W": {"avance": 1200, "contornos": [[[0, 0], [1100, 0], [1100, 700], [0, 700]]]},
         " ": {"avance": 300, "contornos": []}}
    return t3.Fuente({"unidades": 1000, "altura_mayuscula": 700, "glifos": g})


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = dt.cargar_fuente
        dt.cargar_fuente = fuente
        self.src = TextoConEscenaFalsa()
        self.src.init(None, 640, 360)
        self.esc = self.src.escena

    def tearDown(self):
        dt.cargar_fuente = self._orig

    def frame(self, texto="H", t=0.0, **params):
        p = {"text": texto}
        p.update(params)
        return self.src.render(contexto(p, ahora=t))


class Registro(unittest.TestCase):
    def test_registrada(self):
        self.assertIs(decks.SOURCES["text"], dt.Texto3D)
        self.assertEqual(dt.Texto3D.nombre, "text")
        self.assertFalse(dt.Texto3D.es_marcador)

    def test_modulo_en_fuentes_opcionales(self):
        self.assertIn("decks_text", decks.FUENTES_OPCIONALES)

    def test_parametros_en_el_store(self):
        self.assertIn("text", model.PARAMS["deckA"]["options"])
        self.assertIn("text", model.PARAMS["deckB"]["options"])
        d = model.PARAMS["depth"]
        self.assertEqual((d["type"], d["min"], d["max"]), ("number", 0.02, 1.0))
        self.assertAlmostEqual(d["default"], 0.25)

    def test_leer_parametros(self):
        p = dt.leer_parametros({})
        self.assertEqual(p["text"], "KuboShow")
        self.assertAlmostEqual(p["depth"], 0.25)
        self.assertEqual(dt.leer_parametros({"depth": 99})["depth"], 1.0)
        self.assertEqual(dt.leer_parametros({"depth": -1})["depth"], 0.02)
        self.assertAlmostEqual(dt.leer_parametros({"depth": float("nan")})["depth"], 0.25)
        self.assertEqual(dt.leer_parametros({"text": 5})["text"], "KuboShow")
        self.assertEqual(dt.leer_parametros({"scale": 1000})["scale"], do.ESCALA_MAX)


class Render(Base):
    def test_devuelve_textura_y_un_dibujo_por_fotograma(self):
        self.assertEqual(self.frame("H"), self.esc.tex)
        self.assertEqual(len(self.esc.dibujos), 1)
        self.frame("H", t=0.04)
        self.assertEqual(len(self.esc.dibujos), 2)

    def test_malla_se_sube_una_vez_por_texto(self):
        for i in range(5):
            self.frame("H", t=i * 0.04)
        self.assertEqual(len(self.esc.subidas), 1)

    def test_cambio_de_texto_sube_otra_y_libera_la_anterior(self):
        self.frame("H")
        primera = self.esc.subidas[0]
        self.frame("HH", t=0.1)
        self.assertEqual(len(self.esc.subidas), 2)
        self.assertTrue(primera.liberada)
        self.assertFalse(self.esc.subidas[1].liberada)

    def test_cambio_de_profundidad_reconstruye(self):
        self.frame("H", depth=0.25)
        self.frame("H", t=0.1, depth=0.5)
        self.assertEqual(len(self.esc.subidas), 2)
        z = self.esc.subidas[1].datos.posiciones
        self.assertAlmostEqual(max(z[2::3]) - min(z[2::3]), 0.5, places=5)

    def test_profundidad_casi_igual_no_reconstruye(self):
        self.frame("H", depth=0.25)
        self.frame("H", t=0.1, depth=0.25001)
        self.assertEqual(len(self.esc.subidas), 1)

    def test_release_libera_malla_y_escena(self):
        self.frame("H")
        self.src.release()
        self.assertTrue(self.esc.subidas[0].liberada)
        self.assertTrue(self.esc.liberada)
        self.assertIsNone(self.src.render(contexto({"text": "H"})))

    def test_texto_vacio_o_espacios_no_dibuja(self):
        for texto in ("", "   "):
            self.assertIsNone(self.frame(texto), repr(texto))
            self.assertEqual(self.src.estado()["texto"], texto)
        self.assertEqual(self.esc.dibujos, [])
        self.assertEqual(self.esc.subidas, [])

    def test_volver_de_vacio_a_texto_funciona(self):
        self.frame("H")
        self.assertIsNone(self.frame("", t=0.1))
        self.assertTrue(self.esc.subidas[0].liberada)
        self.assertEqual(self.frame("H", t=0.2), self.esc.tex)

    def test_truncado_a_24_caracteres(self):
        self.frame("H" * 40)
        self.assertEqual(len(self.src.estado()["texto"]), 24)

    def test_texto_no_str_no_rompe(self):
        self.src.render(contexto({"text": 12345}))       # usa "KuboShow"; la fuente de prueba solo tiene H, W
        self.assertEqual(self.src.estado()["texto"], "KuboShow")

    def test_estado(self):
        self.frame("HH")
        e = self.src.estado()
        self.assertEqual(e["texto"], "HH")
        self.assertEqual(e["triangulos"], self.esc.subidas[0].triangulos)
        self.assertNotIn("error", e)


class Errores(Base):
    def test_sin_fuente_da_error_y_no_lanza(self):
        def mal():
            raise FileNotFoundError("falta glyphs.json")
        dt.cargar_fuente = mal
        self.assertIsNone(self.frame("H"))
        self.assertIn("glyphs.json", self.src.estado()["error"])
        self.assertEqual(self.esc.dibujos, [])

    def test_fallo_al_construir_no_se_reintenta_cada_fotograma(self):
        llamadas = []
        original = t3.malla_texto

        def mala(*a, **k):
            llamadas.append(1)
            raise ValueError("malla rota")
        t3.malla_texto = mala
        try:
            for i in range(5):
                self.assertIsNone(self.frame("H", t=i * 0.04))
        finally:
            t3.malla_texto = original
        self.assertEqual(len(llamadas), 1)
        self.assertIn("malla rota", self.src.estado()["error"])

    def test_se_recupera_al_cambiar_el_texto(self):
        original = t3.malla_texto
        t3.malla_texto = lambda *a, **k: (_ for _ in ()).throw(ValueError("rota"))
        try:
            self.assertIsNone(self.frame("H"))
        finally:
            t3.malla_texto = original
        self.assertEqual(self.frame("HH", t=0.1), self.esc.tex)
        self.assertNotIn("error", self.src.estado())


class Colocacion(Base):
    def modelo(self):
        return self.esc.dibujos[-1]["modelo"]

    def test_texto_corto_no_se_reduce(self):
        self.frame("H", scale=1.0)
        self.assertAlmostEqual(escala_de(self.modelo()), 1.0, places=5)
        self.frame("H", t=0.1, scale=2.0)
        self.assertAlmostEqual(escala_de(self.modelo()), 2.0, places=5)

    def test_texto_ancho_se_autoajusta_a_la_pantalla(self):
        self.frame("W" * 24, scale=1.0)
        datos = self.esc.subidas[-1].datos
        xs = datos.posiciones[0::3]
        ancho = max(xs) - min(xs)
        self.assertGreater(ancho, 4.4)
        self.assertAlmostEqual(escala_de(self.modelo()) * ancho, 4.4, places=4)

    def test_autoajuste_respeta_la_escala_del_usuario(self):
        self.frame("W" * 24, scale=0.5)
        datos = self.esc.subidas[-1].datos
        xs = datos.posiciones[0::3]
        self.assertAlmostEqual(escala_de(self.modelo()) * (max(xs) - min(xs)), 4.4 * 0.5, places=4)

    def test_pulso_ataque_instantaneo_y_caida(self):
        self.frame("H", pulse=1.0)
        self.assertGreater(self.esc.dibujos[-1]["pulso"], 0.9)
        for t in (0.25, 0.5, 0.75, 1.0):                  # el dt se acota a DT_MAX = 0.25 s por fotograma
            self.frame("H", t=t, pulse=0.0)
        self.assertLess(self.esc.dibujos[-1]["pulso"], 0.1)

    def test_material_llega_a_la_escena(self):
        self.frame("H", material="cromo")
        self.assertEqual(self.esc.dibujos[-1]["material"], "cromo")

    def test_posicion_va_a_la_matriz(self):
        self.frame("H", posX=0.5, posY=-0.5)
        m = self.modelo()
        # la traslacion (columna 4) coincide con posicion_pantalla de la escena (falsa: x*2, y*1)
        self.assertAlmostEqual(m[12], 1.0, places=5)
        self.assertAlmostEqual(m[13], -0.5, places=5)

    def test_giro_automatico_acumula(self):
        self.frame("H", t=0.0, spin=1.0)
        a0 = math.degrees(math.atan2(-self.modelo()[2], self.modelo()[0]))
        for t in (0.25, 0.5, 0.75, 1.0):
            self.frame("H", t=t, spin=1.0)
        a1 = math.degrees(math.atan2(-self.modelo()[2], self.modelo()[0]))
        self.assertAlmostEqual((a1 - a0) % 360, do.GRADOS_POR_SPIN, delta=0.5)


if __name__ == "__main__":
    unittest.main()
