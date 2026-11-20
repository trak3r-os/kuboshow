"""Pruebas de decks_object.py SIN GPU: parser OBJ, cache de mallas, saneado de parametros,
registro de la fuente "object" y que audio.bass -> scale llega a la matriz de modelo que se
dibuja (con una escena falsa y el Store real de show.py). La parte con GLES real esta en
tools/globject.py.
Ejecutar: python3 -m unittest -q test_decks_object   (en live/shaderdesk)."""
import math
import os
import unittest

import decks
import decks_object as do
import model
import show

CUBO = """# cubo con caras cuadradas
o cubo
v -1 -1 -1
v  1 -1 -1
v  1  1 -1
v -1  1 -1
v -1 -1  1
v  1 -1  1
v  1  1  1
v -1  1  1
f 1 2 3 4
f 5 8 7 6
f 1 5 6 2
f 2 6 7 3
f 3 7 8 4
f 5 1 4 8
"""

TRIANGULO = """v 0 0 0
v 2 0 0
v 0 2 0
vn 0 0 1
vt 0 0
vt 1 0
vt 0 1
f 1/1/1 2/2/1 3/3/1
"""


def norma(v):
    return math.sqrt(sum(x * x for x in v))


class AnalizadorObj(unittest.TestCase):
    def test_triangulo_con_v_vt_vn(self):
        m = do.analizar_obj(TRIANGULO, normalizar=False)
        self.assertEqual((m.n_vertices, m.triangulos), (3, 1))
        self.assertEqual(list(m.indices), [0, 1, 2])
        self.assertEqual(list(m.posiciones[3:6]), [2.0, 0.0, 0.0])
        self.assertEqual(list(m.normales[0:3]), [0.0, 0.0, 1.0])
        self.assertEqual(list(m.uvs[2:4]), [1.0, 0.0])

    def test_cuadrado_se_triangula_en_abanico(self):
        m = do.analizar_obj(CUBO)
        self.assertEqual(m.triangulos, 12)          # 6 caras x 2 triangulos
        # sin vn: un vertice de salida por posicion distinta -> las normales son suaves y unitarias
        self.assertEqual(m.n_vertices, 8)
        for i in range(m.n_vertices):
            self.assertAlmostEqual(norma(m.normales[3 * i:3 * i + 3]), 1.0, places=5)

    def test_normalizar_centra_y_ajusta_a_esfera_unidad(self):
        m = do.analizar_obj("v 10 10 10\nv 14 10 10\nv 10 16 10\nf 1 2 3\n")
        pos = [tuple(m.posiciones[3 * i:3 * i + 3]) for i in range(m.n_vertices)]
        centro = [(min(p[i] for p in pos) + max(p[i] for p in pos)) / 2 for i in range(3)]
        for c in centro:
            self.assertAlmostEqual(c, 0.0, places=5)
        self.assertAlmostEqual(max(norma([p[i] - centro[i] for i in range(3)]) for p in pos), 1.0, places=5)

    def test_sin_normalizar_conserva_coordenadas(self):
        m = do.analizar_obj("v 10 10 10\nv 14 10 10\nv 10 16 10\nf 1 2 3\n", normalizar=False)
        self.assertEqual(list(m.posiciones[0:3]), [10.0, 10.0, 10.0])

    def test_indices_negativos(self):
        m = do.analizar_obj("v 0 0 0\nv 1 0 0\nv 0 1 0\nf -3 -2 -1\n", normalizar=False)
        self.assertEqual(list(m.indices), [0, 1, 2])

    def test_forma_v_doble_barra_vn(self):
        m = do.analizar_obj("v 0 0 0\nv 1 0 0\nv 0 1 0\nvn 0 0 -1\nf 1//1 2//1 3//1\n", normalizar=False)
        self.assertEqual(list(m.normales[0:3]), [0.0, 0.0, -1.0])

    def test_uv_planar_si_faltan_vt(self):
        m = do.analizar_obj("v -1 -1 0\nv 1 -1 0\nv 0 1 0\nf 1 2 3\n")
        self.assertEqual(len(m.uvs), 2 * m.n_vertices)
        for u in m.uvs:
            self.assertTrue(0.0 <= u <= 1.0)

    def test_ignora_comentarios_y_directivas_desconocidas(self):
        m = do.analizar_obj("# hola\nmtllib x.mtl\ng grupo\ns off\nusemtl a\nv 0 0 0 # origen\n"
                            "v 1 0 0\nv 0 1 0\nl 1 2\nf 1 2 3 # cara\n", normalizar=False)
        self.assertEqual(m.triangulos, 1)

    def test_vertice_compartido_con_distinta_normal_se_duplica(self):
        texto = ("v 0 0 0\nv 1 0 0\nv 0 1 0\nv 0 0 1\nvn 0 0 1\nvn 0 1 0\n"
                 "f 1//1 2//1 3//1\nf 1//2 3//2 4//2\n")
        m = do.analizar_obj(texto, normalizar=False)
        self.assertEqual(m.n_vertices, 6)           # los vertices 1 y 3 aparecen con dos normales

    def test_errores_con_numero_de_linea(self):
        casos = {
            "vacio": "",
            "sin caras": "v 0 0 0\nv 1 0 0\nv 0 1 0\n",
            "indice 0": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 0 1 2\n",
            "fuera de rango": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 4\n",
            "negativo fuera": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf -4 -2 -1\n",
            "no numerico": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 x\n",
            "cara de 2": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2\n",
            "v corto": "v 0 0\n",
            "numero NaN": "v nan 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n",
            "numero inf": "v inf 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n",
            "demasiadas barras": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1/1/1/1 2 3\n",
            "vt inexistente": "v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1/1 2/1 3/1\n",
            "degenerado": "v 1 1 1\nv 1 1 1\nv 1 1 1\nf 1 2 3\n",
        }
        for nombre, texto in casos.items():
            with self.subTest(nombre):
                with self.assertRaises(ValueError):
                    do.analizar_obj(texto)

    def test_mensaje_de_error_indica_la_linea(self):
        with self.assertRaises(ValueError) as cm:
            do.analizar_obj("v 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 9\n")
        self.assertIn("linea 4", str(cm.exception))

    def test_indice_negativo_no_se_memoriza_entre_caras(self):
        # "-1" apunta al ultimo vertice EN ESE MOMENTO: dos caras separadas por mas datos
        # deben resolverse distinto (no puede reutilizarse el resultado de la primera).
        texto = ("v 0 0 0\nv 1 0 0\nv 0 1 0\nf -3 -2 -1\n"
                 "v 0 0 1\nv 1 0 1\nv 0 1 1\nf -3 -2 -1\n")
        m = do.analizar_obj(texto, normalizar=False)
        self.assertEqual(m.n_vertices, 6)
        self.assertEqual(list(m.indices), [0, 1, 2, 3, 4, 5])

    def test_limite_de_triangulos(self):
        texto = "v 0 0 0\nv 1 0 0\nv 0 1 0\n" + "f 1 2 3\n" * 11
        with self.assertRaises(ValueError) as cm:
            do.analizar_obj(texto, max_triangulos=10)
        self.assertIn("triangulos", str(cm.exception))
        self.assertEqual(do.analizar_obj(texto, max_triangulos=11).triangulos, 11)

    def test_fichero_demasiado_grande(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ruta = os.path.join(d, "grande.obj")
            with open(ruta, "w") as f:
                f.write("v 0 0 0\n" + "# " + "x" * do.MAX_BYTES_OBJ + "\n")
            with self.assertRaises(ValueError):
                do.cargar_obj(ruta)


class Alambre(unittest.TestCase):
    def _aristas(self, nombre):
        malla = object.__new__(do.MallaGL)
        malla._datos_cpu = do.cargar_obj(do.ruta_modelo(nombre))
        return malla._aristas()

    def test_cubo_con_caras_planas_no_duplica_aristas(self):
        # octaedro: 24 vertices (3 por cara, sin compartir) pero solo 12 aristas geometricas
        aristas = self._aristas("octaedro")
        self.assertEqual(len(aristas) // 2, 12)
        self.assertEqual(len(aristas) % 2, 0)

    def test_tetraedro_tiene_seis_aristas(self):
        self.assertEqual(len(self._aristas("tetraedro")) // 2, 6)

    def test_materiales_de_alambre(self):
        self.assertFalse(do.MATERIALES["alambre"]["transparente"])
        self.assertTrue(do.MATERIALES["rayosx"]["transparente"])
        for n in ("alambre", "rayosx"):
            self.assertIn(do.MATERIALES[n]["familia"], do.FS_FAMILIAS)


class ModelosIncluidos(unittest.TestCase):
    def test_hay_modelos_y_son_validos(self):
        nombres = do.modelos_disponibles()
        self.assertGreaterEqual(len(nombres), 5)
        for n in nombres:
            with self.subTest(n):
                m = do.cargar_obj(do.ruta_modelo(n))
                self.assertLessEqual(m.triangulos, do.MAX_TRIANGULOS)
                self.assertLessEqual(m.n_vertices, 65535)       # 16 bits de indice
                self.assertEqual(m.tipo_indice(), "H")
                self.assertLess(max(m.indices), m.n_vertices)
                radio = max(norma(m.posiciones[3 * i:3 * i + 3]) for i in range(m.n_vertices))
                self.assertAlmostEqual(radio, 1.0, places=4)    # esfera envolvente unidad
                for i in range(0, m.n_vertices, 7):
                    self.assertAlmostEqual(norma(m.normales[3 * i:3 * i + 3]), 1.0, places=4)

    def test_enum_de_model_py_coincide_con_la_carpeta(self):
        self.assertEqual(list(model.PARAMS["model"]["options"]), do.modelos_disponibles())
        self.assertIn(model.PARAMS["model"]["default"], do.modelos_disponibles())

    def test_enum_de_material_coincide_con_MATERIALES(self):
        self.assertEqual(sorted(model.PARAMS["material"]["options"]), sorted(do.MATERIALES))
        self.assertIn(do.MATERIAL_POR_DEFECTO, do.MATERIALES)

    def test_texturas_de_materiales_existen_y_se_leen(self):
        for nombre, mat in do.MATERIALES.items():
            fichero = mat.get("textura")
            if not fichero:
                continue
            with self.subTest(nombre):
                ruta = os.path.join(do.CARPETA_ASSETS, fichero)
                self.assertTrue(os.path.isfile(ruta), ruta)
                ancho, alto, datos = do.leer_ppm(ruta)[:3]
                self.assertGreater(ancho, 0)
                self.assertEqual(len(datos), ancho * alto * 3)

    def test_rutas_se_validan(self):
        for malo in ("../decks", "a/b", "..", "", None, 3, "x" * 100, "no_existe_este_modelo"):
            with self.subTest(malo):
                self.assertIsNone(do.ruta_modelo(malo))
        self.assertIsNotNone(do.ruta_modelo(do.modelos_disponibles()[0]))


class IndicesYDatos(unittest.TestCase):
    def test_tipo_de_indice(self):
        pequena = do.DatosMalla([0, 0, 0, 1, 0, 0, 0, 1, 0], [0, 0, 1] * 3, [0, 0] * 3, [0, 1, 2])
        self.assertEqual(pequena.tipo_indice(), "H")
        self.assertEqual(pequena.indices_gl().typecode, "H")
        n = 65536
        grande = do.DatosMalla([0.0] * 3 * n, [0.0, 0.0, 1.0] * n, [0.0] * 2 * n, [0, 1, n - 1])
        self.assertEqual(grande.tipo_indice(), "I")
        self.assertEqual(grande.indices_gl().typecode, "I")

    def test_entrelazado_32_bytes_por_vertice(self):
        m = do.analizar_obj(TRIANGULO, normalizar=False)
        v = m.entrelazado()
        self.assertEqual(len(v) * v.itemsize, 32 * m.n_vertices)
        self.assertEqual(list(v[8:16]), [2.0, 0.0, 0.0, 0.0, 0.0, 1.0, 1.0, 0.0])

    def test_validar_rechaza_incoherencias(self):
        with self.assertRaises(ValueError):
            do.DatosMalla([0, 0, 0], [0, 0, 1], [0, 0], [0, 0, 1])          # indice fuera de rango
        with self.assertRaises(ValueError):
            do.DatosMalla([0, 0, 0] * 3, [0, 0, 1] * 2, [0, 0] * 3, [0, 1, 2])  # faltan normales
        with self.assertRaises(ValueError):
            do.DatosMalla([0, 0, 0] * 3, [0, 0, 1] * 3, [0, 0] * 3, [0, 1])    # no es multiplo de 3


class Matematicas(unittest.TestCase):
    def test_matriz_modelo_aplica_escala_y_posicion(self):
        m = do.Escena3D.matriz_modelo((1.0, 2.0, 3.0), (0.0, 0.0, 0.0), 2.0)
        self.assertEqual(do.mat_punto(m, (1.0, 0.0, 0.0)), (3.0, 2.0, 3.0))

    def test_rotacion_y_90_lleva_x_a_menos_z(self):
        m = do.mat_rot_y(90.0)
        x, y, z = do.mat_punto(m, (1.0, 0.0, 0.0))
        self.assertAlmostEqual(x, 0.0, places=6)
        self.assertAlmostEqual(z, -1.0, places=6)

    def test_perspectiva_y_mirar_proyectan_el_origen_al_centro(self):
        cam = do.Camara()
        vp = do.mat_mul(cam.matriz_proyeccion(16 / 9.0), cam.matriz_vista())
        x, y, z = do.mat_punto(vp, (0.0, 0.0, 0.0))
        w = vp[15]                                      # mat_punto no divide: w esta en la ultima fila
        self.assertAlmostEqual(x, 0.0, places=6)
        self.assertAlmostEqual(y, 0.0, places=6)
        self.assertTrue(-1.0 < z / w < 1.0)

    def test_hsv_a_rgb(self):
        self.assertEqual(do.hsv_a_rgb(0.0, 1.0, 1.0), (1.0, 0.0, 0.0))
        r, g, b = do.hsv_a_rgb(0.5, 0.0, 0.8)
        self.assertAlmostEqual(r, 0.8)
        self.assertAlmostEqual(g, 0.8)
        self.assertAlmostEqual(b, 0.8)

    def test_luz_direccion_unitaria(self):
        luz = do.Luz()
        for az in (-180.0, 0.0, 35.0, 270.0):
            luz.acimut = az
            self.assertAlmostEqual(norma(luz.direccion()), 1.0, places=6)


class MallaFalsa:
    def __init__(self, triangulos):
        self.triangulos = triangulos
        self.liberada = False

    def liberar(self):
        self.liberada = True


class CacheDeMallas(unittest.TestCase):
    def test_hit_no_vuelve_a_fabricar(self):
        cache = do.CacheMallas(4, 1000)
        llamadas = []

        def fab():
            llamadas.append(1)
            return MallaFalsa(10)
        a = cache.obtener("a", fab)
        self.assertIs(cache.obtener("a", fab), a)
        self.assertEqual(len(llamadas), 1)

    def test_expulsa_la_menos_reciente_y_la_libera(self):
        cache = do.CacheMallas(2, 1000)
        a = cache.obtener("a", lambda: MallaFalsa(1))
        b = cache.obtener("b", lambda: MallaFalsa(1))
        cache.obtener("a", lambda: self.fail("a esta en cache"))       # a pasa a ser la mas reciente
        c = cache.obtener("c", lambda: MallaFalsa(1))
        self.assertEqual(cache.claves(), ["a", "c"])
        self.assertTrue(b.liberada)
        self.assertFalse(a.liberada or c.liberada)

    def test_tope_de_triangulos(self):
        cache = do.CacheMallas(10, 100)
        a = cache.obtener("a", lambda: MallaFalsa(60))
        b = cache.obtener("b", lambda: MallaFalsa(60))                # 120 > 100 -> sale a
        self.assertTrue(a.liberada)
        self.assertEqual(cache.claves(), ["b"])
        self.assertEqual(cache.triangulos, 60)
        self.assertFalse(b.liberada)

    def test_nunca_expulsa_la_recien_creada_aunque_exceda(self):
        cache = do.CacheMallas(10, 100)
        grande = cache.obtener("grande", lambda: MallaFalsa(500))
        self.assertFalse(grande.liberada)
        self.assertEqual(cache.claves(), ["grande"])

    def test_un_error_de_la_fabrica_no_se_guarda(self):
        cache = do.CacheMallas(2, 100)

        def mala():
            raise ValueError("roto")
        with self.assertRaises(ValueError):
            cache.obtener("x", mala)
        self.assertNotIn("x", cache)
        self.assertEqual(len(cache), 0)

    def test_vaciar_y_soltar_liberan(self):
        cache = do.CacheMallas(4, 100)
        a = cache.obtener("a", lambda: MallaFalsa(1))
        b = cache.obtener("b", lambda: MallaFalsa(1))
        cache.soltar("a")
        self.assertTrue(a.liberada)
        cache.vaciar()
        self.assertTrue(b.liberada)
        self.assertEqual(len(cache), 0)

    def test_liberar_que_falla_no_rompe_la_cache(self):
        class Rota(MallaFalsa):
            def liberar(self):
                raise RuntimeError("GL perdido")
        cache = do.CacheMallas(1, 100)
        cache.obtener("a", lambda: Rota(1))
        cache.obtener("b", lambda: MallaFalsa(1))                     # expulsa a: su error se traga
        self.assertEqual(cache.claves(), ["b"])


class Parametros(unittest.TestCase):
    def test_valores_por_defecto(self):
        p = do.leer_parametros({})
        self.assertEqual(p["model"], "torus")
        self.assertEqual(p["material"], do.MATERIAL_POR_DEFECTO)
        self.assertEqual(p["scale"], 1.0)
        self.assertEqual(p["spin"], 0.0)

    def test_acota_a_los_rangos(self):
        p = do.leer_parametros({"scale": 99, "spin": -50, "pulse": 7, "posX": -9, "posY": 9, "rotY": 5000})
        self.assertEqual(p["scale"], do.ESCALA_MAX)
        self.assertEqual(p["spin"], -2.0)
        self.assertEqual(p["pulse"], 1.0)
        self.assertEqual(p["posX"], -1.0)
        self.assertEqual(p["posY"], 1.0)
        self.assertEqual(p["rotY"], 720.0)
        self.assertEqual(do.leer_parametros({"scale": 0})["scale"], 0.05)

    def test_basura_numerica_cae_al_defecto(self):
        for basura in (float("nan"), float("inf"), -float("inf"), "3", None, True, [1], {}):
            with self.subTest(repr(basura)):
                p = do.leer_parametros({"scale": basura, "spin": basura, "luz": basura})
                self.assertEqual(p["scale"], 1.0)
                self.assertEqual(p["spin"], 0.0)
                self.assertEqual(p["luz"], 35.0)

    def test_material_desconocido_cae_al_defecto(self):
        self.assertEqual(do.leer_parametros({"material": "oro"})["material"], do.MATERIAL_POR_DEFECTO)
        self.assertEqual(do.leer_parametros({"material": 5})["material"], do.MATERIAL_POR_DEFECTO)
        self.assertEqual(do.leer_parametros({"material": "cian"})["material"], "cian")

    def test_el_store_tiene_los_parametros_nuevos(self):
        for clave in ("model", "spin", "pulse", "luz", "material", "rotX", "rotY", "rotZ", "scale",
                      "posX", "posY"):
            self.assertIn(clave, model.PARAMS, clave)
        lo, hi = model.PARAMS["spin"]["min"], model.PARAMS["spin"]["max"]
        self.assertEqual((lo, hi), (-2, 2))


class LuzFalsa:
    acimut = 0.0
    elevacion = 40.0
    intensidad = 1.0


class EscenaFalsa:
    """Escena sin GL: anota lo que se le pide dibujar."""

    muestras = 4

    def __init__(self):
        self.luz = LuzFalsa()
        self.errores = {}
        self.tex = 77
        self.llamadas_malla = []
        self.dibujos = []
        self.liberada = False
        self.mallas = {}
        self.estado = "fuera"

    def malla_obj(self, clave, ruta):
        self.llamadas_malla.append(clave)
        if clave not in self.mallas:
            self.mallas[clave] = MallaFalsa(do.cargar_obj(ruta).triangulos)
        return self.mallas[clave]

    def posicion_pantalla(self, x, y):
        return (x * 2.0, y * 1.0, 0.0)

    def comenzar(self, tiempo=0.0):
        assert self.estado == "fuera"
        self.estado = "dentro"

    def dibujar_malla(self, malla, modelo, material="weave", tinte=None, pulso=0.0):
        assert self.estado == "dentro"
        self.dibujos.append(dict(malla=malla, modelo=list(modelo), material=material, tinte=tinte, pulso=pulso))

    def terminar(self):
        assert self.estado == "dentro"
        self.estado = "fuera"
        return self.tex

    def liberar(self):
        self.liberada = True


class ObjetoConEscenaFalsa(do.Objeto3D):
    def fabricar_escena(self, gl, w, h):
        return EscenaFalsa()


def contexto(params, ahora=0.0, hue=0.5, level=0.7):
    ctx = decks.Contexto(None, 640, 360)
    ctx.params = dict(params)
    ctx.ahora = ahora
    ctx.tiempo = ahora
    ctx.hue = hue
    ctx.level = level
    return ctx


def escala_de(modelo):
    """Escala uniforme de una matriz 4x4 por columnas: norma de la primera columna (sin pose)."""
    return norma(modelo[0:3])


def angulo_y(modelo):
    return math.degrees(math.atan2(-modelo[2], modelo[0]))


class FuenteObject(unittest.TestCase):
    def setUp(self):
        self.src = ObjetoConEscenaFalsa()
        self.src.init(None, 640, 360)
        self.esc = self.src.escena

    def test_registro_en_decks(self):
        self.assertIs(decks.SOURCES["object"], do.Objeto3D)
        self.assertFalse(decks.SOURCES["object"].es_marcador)
        self.assertEqual(do.Objeto3D.nombre, "object")

    def test_devuelve_la_textura_de_la_escena_y_un_dibujo_por_fotograma(self):
        self.assertEqual(self.src.render(contexto({"model": "icosphere"})), 77)
        self.assertEqual(len(self.esc.dibujos), 1)
        self.src.render(contexto({"model": "icosphere"}, ahora=0.04))
        self.assertEqual(len(self.esc.dibujos), 2)

    def test_sin_escena_no_dibuja(self):
        self.src.release()
        self.assertTrue(self.esc.liberada)
        self.assertIsNone(self.src.render(contexto({})))

    def test_malla_se_pide_una_vez_por_modelo(self):
        for t in range(5):
            self.src.render(contexto({"model": "icosphere"}, ahora=t * 0.04))
        self.src.render(contexto({"model": "torus"}, ahora=0.3))
        self.src.render(contexto({"model": "icosphere"}, ahora=0.4))
        # volver a un modelo ya visto vuelve a pedirlo a la escena (que lo sirve de su cache)
        self.assertEqual(self.esc.llamadas_malla, ["icosphere", "torus", "icosphere"])
        self.assertEqual(self.src.estado()["modelo"], "icosphere")

    def test_modelo_desconocido_da_error_y_sigue_con_el_anterior(self):
        self.src.render(contexto({"model": "icosphere"}))
        self.src.render(contexto({"model": "no_existe"}, ahora=0.04))
        est = self.src.estado()
        self.assertEqual(est["modelo"], "icosphere")
        self.assertIn("no_existe", est["error"])
        n = len(self.esc.llamadas_malla)
        self.src.render(contexto({"model": "no_existe"}, ahora=0.08))
        self.assertEqual(len(self.esc.llamadas_malla), n)          # no se reintenta cada fotograma
        self.assertIs(self.esc.dibujos[-1]["malla"], self.esc.mallas["icosphere"])
        self.src.render(contexto({"model": "torus"}, ahora=0.12))
        self.assertNotIn("error", self.src.estado())

    def test_modelo_desconocido_al_empezar_usa_el_de_defecto(self):
        self.src.render(contexto({"model": "../etc/passwd"}))
        est = self.src.estado()
        self.assertEqual(est["modelo"], "torus")
        self.assertIn("error", est)
        self.assertEqual(len(self.esc.dibujos), 1)

    def test_estado_incluye_material_y_es_estable(self):
        self.assertIsNone(self.src.estado()["material"])
        self.src.render(contexto({"model": "prism", "material": "cian"}))
        est = self.src.estado()
        self.assertEqual((est["modelo"], est["material"]), ("prism", "cian"))
        self.assertEqual(est["muestras"], 4)
        self.assertGreater(est["triangulos"], 0)
        self.assertEqual(est, self.src.estado())
        self.assertNotIn("error", est)

    def test_tinte_solo_en_materiales_procedurales(self):
        for material, con_tinte in (("weave", False), ("cobre", False), ("cian", False),
                                    ("holograma", True), ("cromo", True)):
            with self.subTest(material):
                self.src.render(contexto({"material": material}, hue=0.25))
                d = self.esc.dibujos[-1]
                self.assertEqual(d["material"], material)
                self.assertEqual(d["tinte"] is not None, con_tinte)

    def test_hue_y_level_llegan_de_los_parametros(self):
        self.src.render(contexto({"material": "holograma", "hue": 0.0, "level": 1.0}))
        self.assertEqual(self.esc.dibujos[-1]["tinte"], do.hsv_a_rgb(0.0, 0.75, 1.0))
        self.assertAlmostEqual(self.esc.luz.intensidad, 0.45 + 0.9)
        self.src.render(contexto({"luz": 120.0, "level": 0.0}, ahora=0.04))
        self.assertAlmostEqual(self.esc.luz.intensidad, 0.45)
        self.assertEqual(self.esc.luz.acimut, 120.0)

    def test_error_de_dibujo_no_propaga_y_devuelve_la_ultima_textura(self):
        self.src.render(contexto({}))

        def revienta(*a, **k):
            raise RuntimeError("GL_OUT_OF_MEMORY")
        self.esc.dibujar_malla = revienta
        self.assertEqual(self.src.render(contexto({}, ahora=0.04)), 77)
        self.assertIn("GL_OUT_OF_MEMORY", self.src.estado()["error"])
        self.assertEqual(self.esc.estado, "fuera")                  # terminar() se llamo igualmente

    # --- escala, giro, pulso ---
    def test_scale_llega_a_la_matriz(self):
        self.src.render(contexto({"model": "icosphere", "scale": 1.0}))
        e1 = escala_de(self.esc.dibujos[-1]["modelo"])
        self.src.render(contexto({"model": "icosphere", "scale": 2.0}, ahora=0.04))
        e2 = escala_de(self.esc.dibujos[-1]["modelo"])
        self.assertAlmostEqual(e1, 1.0, places=5)
        self.assertAlmostEqual(e2 / e1, 2.0, places=5)

    def test_escala_efectiva_acotada(self):
        self.src.render(contexto({"model": "icosphere", "scale": 3.0, "pulse": 1.0}))
        self.assertLessEqual(escala_de(self.esc.dibujos[-1]["modelo"]), do.ESCALA_MAX + 1e-6)

    def test_posicion_va_a_la_columna_de_traslacion(self):
        self.src.render(contexto({"model": "icosphere", "posX": 0.5, "posY": -0.25}))
        m = self.esc.dibujos[-1]["modelo"]
        self.assertAlmostEqual(m[12], 1.0)                           # posicion_pantalla falsa: x*2
        self.assertAlmostEqual(m[13], -0.25)

    def test_spin_integra_con_el_reloj_real_y_se_suma_a_rotY(self):
        p = {"model": "icosphere", "spin": 1.0}                      # 36 grados/s
        self.src.render(contexto(p, ahora=10.0))
        a0 = angulo_y(self.esc.dibujos[-1]["modelo"])
        self.src.render(contexto(p, ahora=10.2))
        a1 = angulo_y(self.esc.dibujos[-1]["modelo"])
        self.assertAlmostEqual((a1 - a0) % 360.0, 7.2, places=3)        # 0.2 s x 36 grados/s
        # el giro manual rotY se SUMA al automatico
        self.src.render(contexto(dict(p, rotY=30.0), ahora=10.2))
        a2 = angulo_y(self.esc.dibujos[-1]["modelo"])
        self.assertAlmostEqual((a2 - a1) % 360.0, 30.0, places=3)

    def test_spin_cero_congela_y_negativo_gira_al_reves(self):
        p = {"model": "icosphere", "spin": 1.0}
        self.src.render(contexto(p, ahora=0.0))
        self.src.render(contexto(p, ahora=0.2))
        a = angulo_y(self.esc.dibujos[-1]["modelo"])
        self.src.render(contexto(dict(p, spin=0.0), ahora=0.4))
        self.assertAlmostEqual(angulo_y(self.esc.dibujos[-1]["modelo"]), a, places=3)
        self.src.render(contexto(dict(p, spin=-1.0), ahora=0.6))
        self.assertAlmostEqual((angulo_y(self.esc.dibujos[-1]["modelo"]) - a) % 360.0, 360.0 - 7.2, places=3)

    def test_dos_renders_en_el_mismo_instante_no_avanzan_el_giro(self):
        # decks A y B comparten la fuente: el segundo render del mismo `ahora` tiene dt = 0
        p = {"model": "icosphere", "spin": 2.0}
        self.src.render(contexto(p, ahora=5.0))
        self.src.render(contexto(p, ahora=5.1))
        a = angulo_y(self.esc.dibujos[-1]["modelo"])
        self.src.render(contexto(p, ahora=5.1))
        self.assertAlmostEqual(angulo_y(self.esc.dibujos[-1]["modelo"]), a, places=6)

    def test_un_salto_de_reloj_no_da_un_giro_gigante(self):
        p = {"model": "icosphere", "spin": 1.0}
        self.src.render(contexto(p, ahora=0.0))
        self.src.render(contexto(p, ahora=1000.0))
        a = angulo_y(self.esc.dibujos[-1]["modelo"])
        self.assertAlmostEqual(a % 360.0, do.DT_MAX * do.GRADOS_POR_SPIN, places=3)
        self.src.render(contexto(p, ahora=0.0))                     # reloj hacia atras: dt = 0
        self.assertAlmostEqual(angulo_y(self.esc.dibujos[-1]["modelo"]) % 360.0, a % 360.0, places=3)

    def test_pulse_golpea_y_decae(self):
        base = {"model": "icosphere"}
        self.src.render(contexto(base, ahora=0.0))
        e0 = escala_de(self.esc.dibujos[-1]["modelo"])
        self.src.render(contexto(dict(base, pulse=1.0), ahora=0.04))
        e1 = escala_de(self.esc.dibujos[-1]["modelo"])
        self.assertAlmostEqual(e1 / e0, 1.0 + do.PULSO_AMPLITUD, places=5)      # ataque instantaneo
        self.assertEqual(self.esc.dibujos[-1]["pulso"], 1.0)
        self.src.render(contexto(base, ahora=0.20))
        e2 = escala_de(self.esc.dibujos[-1]["modelo"])
        self.assertLess(e2, e1)
        self.assertGreater(e2, e0)
        self.src.render(contexto(base, ahora=0.45))
        self.src.render(contexto(base, ahora=0.70))
        self.src.render(contexto(base, ahora=0.95))
        self.assertAlmostEqual(escala_de(self.esc.dibujos[-1]["modelo"]) / e0, 1.0, delta=0.01)


class AudioBassAEscala(unittest.TestCase):
    """audio.bass enlazado a scale por el Store real debe llegar a la matriz de modelo."""

    def test_audio_bass_mueve_la_escala_dibujada(self):
        st = show.Store()
        st.configure({"duration": 1, "loop": False,
                      "base": {"mix": 1.0, "deckB": "object", "model": "icosphere", "material": "cobre",
                               "spin": 0.0, "scale": 1.0, "text": ""},
                      "bindings": [{"source": "audio.bass", "param": "scale", "low": 0.5, "high": 2.0}]})
        src = ObjetoConEscenaFalsa()
        src.init(None, 640, 360)
        escalas = {}
        for i, v in enumerate((0.0, 0.5, 1.0)):
            st.input({"source": "audio.bass", "value": v})
            snap = st.snapshot()
            src.render(contexto(snap, ahora=i * 0.04))
            escalas[v] = escala_de(src.escena.dibujos[-1]["modelo"])
        self.assertAlmostEqual(escalas[0.0], 0.5, places=5)
        self.assertAlmostEqual(escalas[0.5], 1.25, places=5)
        self.assertAlmostEqual(escalas[1.0], 2.0, places=5)

    def test_midi_a_rotacion_se_suma_al_giro_automatico(self):
        st = show.Store()
        st.configure({"duration": 1, "loop": False,
                      "base": {"mix": 1.0, "deckB": "object", "model": "icosphere", "spin": 1.0,
                               "rotY": 0.0, "text": ""},
                      "bindings": [{"source": "midi.cc.1.1", "param": "rotY", "low": 0.0, "high": 180.0}]})
        src = ObjetoConEscenaFalsa()
        src.init(None, 640, 360)
        src.render(contexto(st.snapshot(), ahora=0.0))
        a0 = angulo_y(src.escena.dibujos[-1]["modelo"])
        st.input({"source": "midi.cc.1.1", "value": 0.5})
        src.render(contexto(st.snapshot(), ahora=0.0))                  # mismo instante: solo rotY
        a1 = angulo_y(src.escena.dibujos[-1]["modelo"])
        self.assertAlmostEqual((a1 - a0) % 360.0, 90.0, places=3)

    def test_el_store_acepta_los_parametros_de_la_capa(self):
        st = show.Store()
        st.update({"model": "trefoil_knot", "material": "cromo", "spin": -1.5, "pulse": 0.4, "luz": -90})
        snap = st.snapshot()
        self.assertEqual(snap["model"], "trefoil_knot")
        self.assertEqual(snap["material"], "cromo")
        self.assertEqual(snap["spin"], -1.5)
        self.assertEqual(snap["luz"], -90)


if __name__ == "__main__":
    unittest.main()
