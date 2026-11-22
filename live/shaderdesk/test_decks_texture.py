"""Pruebas de decks_texture.py y de la parte de canales de catalog.py SIN GPU: sintaxis de
canales, cache de imagenes, encaje cover/contain, decodificacion de video (PyAV/ffmpeg si
estan), degradacion sin decodificador, Plan de pasadas con un GL falso y parametros ch0..ch3 del
modelo. La verificacion numerica con GLES real esta en tools/glchannels.py.
Ejecutar: python3 -m unittest -q test_decks_texture   (en live/shaderdesk)."""
import hashlib
import json
import os
import shutil
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path

import catalog
import decks
import decks_texture as dt
import model
from test_decks import GLFalso, _params

AQUI = os.path.dirname(os.path.abspath(__file__))
SHADERS = os.path.join(AQUI, "shaders")


def _png(ruta, ancho, alto, color):
    from PIL import Image
    Image.new("RGB", (ancho, alto), color).save(ruta)


# ---------------------------------------------------------------------------
# catalog.py: canales y cabeceras
# ---------------------------------------------------------------------------

try:
    import numpy  # noqa: F401
    _HAY_NUMPY = True
except ImportError:
    _HAY_NUMPY = False

class PruebasSintaxisCanales(unittest.TestCase):

    def test_parsear_tipos_y_defectos(self):
        s = catalog.parsear_canal("textura:circuitos")
        self.assertEqual((s["tipo"], s["nombre"], s["vflip"]), ("textura", "circuitos", True))
        c = catalog.parsear_canal("cubo:cielo")
        self.assertEqual((c["tipo"], c["vflip"]), ("cubo", False))        # Shadertoy: los cubos no se voltean
        b = catalog.parsear_canal("buffer:a")
        self.assertEqual((b["tipo"], b["nombre"], b["vflip"]), ("buffer", "A", False))
        self.assertIsNone(catalog.parsear_canal("ninguno")["nombre"])
        self.assertIsNone(catalog.parsear_canal("video")["nombre"])       # el primer video de assets/
        self.assertEqual(catalog.parsear_canal("video:orbita")["nombre"], "orbita")

    def test_parsear_opciones(self):
        s = catalog.parsear_canal("textura:marmol filtro=mipmap borde=repetir vflip=no")
        self.assertEqual((s["filtro"], s["borde"], s["vflip"]), ("mipmap", "repetir", False))
        s = catalog.parsear_canal("textura:marmol filtro=cercano")
        self.assertEqual(s["filtro"], "cercano")

    def test_parsear_invalidos(self):
        for malo in ("", "   ", "coche:x", "textura", "textura:", "buffer:E", "buffer",
                     "textura:a/b", "textura:../x", "textura:x filtro=raro", "textura:x borde=",
                     "textura:x vflip=quizas", "textura:x suelto"):
            with self.assertRaises(ValueError, msg=malo):
                catalog.parsear_canal(malo)

    def test_texto_canal_ida_y_vuelta(self):
        for t in ("textura:circuitos", "buffer:B", "video:orbita", "cubo:cielo"):
            self.assertEqual(catalog.texto_canal(catalog.parsear_canal(t)), t)
        self.assertEqual(catalog.texto_canal(None), "ninguno")
        self.assertEqual(catalog.texto_canal(catalog.parsear_canal("ninguno")), "ninguno")


class PruebasAnalisis(unittest.TestCase):
    MAIN = "void mainImage(out vec4 c, in vec2 f){ c = vec4(1.0); }\n"

    def test_shader_normal_no_usa_canales(self):
        d = catalog.analizar_fuente(self.MAIN)
        self.assertFalse(d["dirigido"] or d["usa_canales"])
        self.assertEqual(d["orden"], ["imagen"])
        self.assertEqual(d["errores"], [])

    def test_ichannel_en_comentarios_no_cuenta(self):
        d = catalog.analizar_fuente("// usa iChannel0 en la version web\n/* iChannel1 */\n" + self.MAIN)
        self.assertFalse(d["usa_canales"])

    def test_ichannel_en_codigo_cuenta(self):
        d = catalog.analizar_fuente("void mainImage(out vec4 c, in vec2 f){ c = texture(iChannel0, f); }")
        self.assertTrue(d["usa_canales"])
        self.assertFalse(d["dirigido"])

    def test_pasadas_y_orden(self):
        fuente = ("//! comun\nfloat k = 2.0;\n//! pasada B\n//! iChannel0 = buffer:A\n" + self.MAIN +
                  "//! pasada A\n//! iChannel0 = buffer:A\n" + self.MAIN +
                  "//! pasada imagen\n//! iChannel0 = buffer:B filtro=cercano\n" + self.MAIN)
        d = catalog.analizar_fuente(fuente)
        self.assertEqual(d["errores"], [])
        self.assertEqual(d["orden"], ["A", "B", "imagen"])           # siempre A..D y luego la imagen
        self.assertEqual(d["pasadas"]["imagen"]["canales"][0]["nombre"], "B")
        self.assertEqual(d["pasadas"]["imagen"]["canales"][0]["filtro"], "cercano")
        # las lineas ajenas quedan en blanco (mismos numeros de linea) y `comun` se conserva
        self.assertEqual(len(d["pasadas"]["A"]["codigo"].split("\n")), len(fuente.split("\n")))
        self.assertIn("float k", d["pasadas"]["A"]["codigo"])
        self.assertNotIn("buffer:", d["pasadas"]["A"]["codigo"])
        self.assertEqual(catalog.validar(d), [])

    def test_errores_de_sintaxis(self):
        for fuente, trozo in (
                ("//! pasada Z\n" + self.MAIN, "pasada desconocida"),
                ("//! cosa rara\n" + self.MAIN, "directiva desconocida"),
                ("//! iChannel0 = coche:x\n" + self.MAIN, "tipo de canal"),
                ("//! comun\n//! iChannel0 = buffer:A\n" + self.MAIN, "comun")):
            d = catalog.analizar_fuente(fuente)
            self.assertTrue(any(trozo in e for e in d["errores"]), (trozo, d["errores"]))
            self.assertTrue(catalog.validar(d))

    def test_validar_assets_buffers_y_main(self):
        d = catalog.analizar_fuente("//! iChannel0 = textura:no_existe_jamas\n" + self.MAIN)
        self.assertTrue(any("no existe" in p for p in catalog.validar(d)))
        d = catalog.analizar_fuente("//! iChannel0 = video:no_existe_jamas\n" + self.MAIN)
        self.assertTrue(any("video" in p for p in catalog.validar(d)))
        d = catalog.analizar_fuente("//! iChannel0 = buffer:C\n" + self.MAIN)       # C no tiene pasada
        self.assertTrue(any("buffer C" in p for p in catalog.validar(d)))
        d = catalog.analizar_fuente("//! pasada A\n" + self.MAIN + "//! pasada imagen\n")   # imagen sin main
        self.assertTrue(any("mainImage" in p for p in catalog.validar(d)))

    def test_validar_con_assets_de_otro_directorio(self):
        with tempfile.TemporaryDirectory() as tmp:
            _png(os.path.join(tmp, "foto.png"), 4, 4, (9, 9, 9))
            d = catalog.analizar_fuente("//! iChannel0 = textura:foto\n" + self.MAIN)
            self.assertEqual(catalog.validar(d, tmp), [])
            self.assertTrue(catalog.validar(d))                # en assets/ real no existe


class PruebasAssetsYOpciones(unittest.TestCase):

    def test_listar_assets_en_directorio_temporal(self):
        with tempfile.TemporaryDirectory() as tmp:
            _png(os.path.join(tmp, "uno.png"), 2, 2, (1, 2, 3))
            _png(os.path.join(tmp, "malo nombre.png"), 2, 2, (1, 2, 3))     # espacios: no valido
            open(os.path.join(tmp, "clip.mp4"), "wb").close()
            open(os.path.join(tmp, "modelo.obj"), "w").close()
            os.mkdir(os.path.join(tmp, "carpeta.png"))                          # un directorio no es una imagen
            a = catalog.listar_assets(tmp)
            self.assertEqual(list(a["imagenes"]), ["uno"])
            self.assertEqual(list(a["videos"]), ["clip"])
            self.assertIsNone(catalog.ruta_asset("imagenes", "../uno", tmp))
            self.assertTrue(catalog.ruta_asset("imagenes", "uno", tmp).endswith("uno.png"))
            self.assertEqual(catalog.opciones_canal(tmp)[:6],
                             ["auto", "ninguno", "buffer:A", "buffer:B", "buffer:C", "buffer:D"])
            self.assertIn("textura:uno", catalog.opciones_canal(tmp))
            self.assertIn("video:clip", catalog.opciones_canal(tmp))
        self.assertEqual(catalog.listar_assets("/no/existe/jamas"), {"imagenes": {}, "videos": {}})

    def test_assets_reales_incluyen_orbita_y_texturas(self):
        a = catalog.listar_assets()
        self.assertIn("orbita", a["videos"])
        for n in ("circuitos", "ruido_fbm_cobalto", "marmol"):
            self.assertIn(n, a["imagenes"])
        self.assertNotIn("torus", a["imagenes"])                  # los .obj no son imagenes


class PruebasScanYBiblioteca(unittest.TestCase):

    def test_biblioteca_drm_exige_cadencia_y_fuente_medida(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = ("// Título: Prueba rápida\n" + PruebasAnalisis.MAIN).encode()
            checksum = hashlib.sha256(source).hexdigest()
            for ident in ("rapido", "lento", "editado", "sin_medida", "solo_una_salida"):
                (root / (ident + ".glsl")).write_bytes(source)
            (root / "drm_720p60.json").write_text(json.dumps({
                "fps_minimo": 25,
                "dual_gpu": {"max_ms_p95": 35},
                "shaders": {
                    "rapido": {"fps_min": 25, "sha256": checksum, "dual_ms_p95": 34},
                    "lento": {"fps_min": 24.9, "sha256": checksum},
                    "editado": {"fps_min": 30, "sha256": "otra fuente"},
                    "solo_una_salida": {"fps_min": 30, "sha256": checksum, "dual_ms_p95": 39},
                },
            }))
            entries = catalog.biblioteca_drm(root)
            self.assertEqual([(e["id"], e["title"], e["drm_fps"]) for e in entries],
                             [("rapido", "Prueba rápida", 25), ("solo_una_salida", "Prueba rápida", 30)])
            entries = catalog.biblioteca_drm(root, dual=True)
            self.assertEqual([(e["id"], e["dual_gpu_ms"]) for e in entries], [("rapido", 34)])

    def test_biblioteca_drm_elige_informe_por_modo(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = ("// Título: Prueba\n" + PruebasAnalisis.MAIN).encode()
            checksum = hashlib.sha256(source).hexdigest()
            for ident in ("comun", "solo800"):
                (root / (ident + ".glsl")).write_bytes(source)

            def report(name, ids):
                (root / name).write_text(json.dumps({
                    "fps_minimo": 25, "dual_gpu": {"max_ms_p95": 35},
                    "shaders": {i: {"fps_min": 30, "sha256": checksum, "dual_ms_p95": 30} for i in ids}}))

            report("drm_720p60.json", ["comun"])
            report("drm_800x600.json", ["comun", "solo800"])
            ids = lambda **kw: [e["id"] for e in catalog.biblioteca_drm(root, **kw)]
            self.assertEqual(ids(), ["comun"])
            self.assertEqual(ids(mode="1280x720"), ["comun"])                  # sin informe propio: el de 720p
            self.assertEqual(ids(mode="800x600"), ["comun", "solo800"])
            self.assertEqual(ids(mode="800x600", dual=True), ["comun"])        # dual se midió a 720p
            self.assertEqual(ids(mode="../x"), ["comun"])

    def test_cabecera_autor_y_licencia(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "propio.glsl"), "w") as f:
                f.write("// Autor: Alguien\n// Licencia: MIT\n" + PruebasAnalisis.MAIN)
            with open(os.path.join(tmp, "ajeno.glsl"), "w") as f:
                f.write("// Copied from https://www.shadertoy.com/view/abc\n" + PruebasAnalisis.MAIN)
            e = {x["id"]: x for x in catalog.scan(tmp)}
            self.assertEqual((e["propio"]["author"], e["propio"]["license_note"]), ("Alguien", "MIT"))
            self.assertIsNone(e["ajeno"]["author"])
            self.assertIn("CC-BY-NC-SA", e["ajeno"]["license_note"])         # defecto de Shadertoy
            self.assertFalse(e["propio"]["uses_channels"])
            self.assertTrue(catalog.runnable(e["propio"]))

    def test_cabecera_mando_etiqueta_los_mandos(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "con.glsl"), "w") as f:
                f.write("// Mando: 1 = Zoom\n// Mando: 3 = Giro\n// Mando: 9 = Ignorado\n" + PruebasAnalisis.MAIN)
            with open(os.path.join(tmp, "sin.glsl"), "w") as f:
                f.write(PruebasAnalisis.MAIN)
            e = {x["id"]: x for x in catalog.scan(tmp)}
            self.assertEqual(e["con"]["controls"], {"mando1": "Zoom", "mando3": "Giro"})
            self.assertEqual(e["sin"]["controls"], {})

    def test_mandos_son_parametros_enlazables(self):
        import model
        for k in range(1, 5):
            p = model.PARAMS[f"mando{k}"]
            self.assertEqual((p["min"], p["max"]), (0.0, 1.0))
            self.assertTrue(p.get("live"))
            self.assertTrue(model.source_ok("lfo.1"))

    def test_scan_marca_canales_y_problemas(self):
        with tempfile.TemporaryDirectory() as tmp:
            with open(os.path.join(tmp, "bueno.glsl"), "w") as f:
                f.write("//! pasada A\n//! iChannel0 = buffer:A\n" + PruebasAnalisis.MAIN +
                        "//! pasada imagen\n//! iChannel0 = buffer:A\n" + PruebasAnalisis.MAIN)
            with open(os.path.join(tmp, "malo.glsl"), "w") as f:
                f.write("//! iChannel0 = textura:no_existe_jamas\n" + PruebasAnalisis.MAIN)
            with open(os.path.join(tmp, "sin_decl.glsl"), "w") as f:
                f.write("void mainImage(out vec4 c, in vec2 f){ c = texture(iChannel0, f); }")
            e = {x["id"]: x for x in catalog.scan(tmp)}
            self.assertTrue(e["bueno"]["multipass"])
            self.assertEqual(e["bueno"]["buffers"], ["A"])
            self.assertEqual(e["bueno"]["problems"], [])
            self.assertTrue(catalog.runnable(e["bueno"]))
            self.assertTrue(e["malo"]["problems"])
            self.assertFalse(catalog.runnable(e["malo"]))             # asset inexistente: no se ejecuta
            self.assertTrue(e["sin_decl"]["uses_channels"])           # usa iChannel0 sin declararlo: se ejecuta (negro)
            self.assertTrue(catalog.runnable(e["sin_decl"]))

    def test_sin_maquinaria_no_se_ejecuta(self):
        entrada = {"problems": [], "uses_channels": True, "channel_types": ["textura"]}
        original = catalog.soporte_canales
        catalog.soporte_canales = lambda tipos=(): False
        try:
            self.assertFalse(catalog.runnable(entrada))
            self.assertTrue(catalog.runnable({"problems": [], "uses_channels": False}))
        finally:
            catalog.soporte_canales = original

    def test_shaders_de_demostracion_del_repositorio(self):
        e = {x["id"]: x for x in catalog.scan(SHADERS)}
        for ident in ("refraccion_circuitos", "eco_cromatico"):
            self.assertIn(ident, e)
            self.assertEqual(e[ident]["problems"], [], ident)
            self.assertTrue(catalog.runnable(e[ident]), ident)
            self.assertTrue(e[ident]["author"], ident)
            self.assertNotIn("Shadertoy", e[ident]["license_note"], ident)     # obra propia, licencia declarada
        self.assertEqual(e["refraccion_circuitos"]["channels"]["imagen"][0], "textura:circuitos")
        self.assertTrue(e["eco_cromatico"]["multipass"])
        self.assertEqual(e["eco_cromatico"]["buffers"], ["A"])
        # los shaders de siempre (sin canales) siguen siendo normales
        self.assertFalse(e["ring_twister"]["uses_channels"])
        self.assertTrue(catalog.runnable(e["ring_twister"]))


# ---------------------------------------------------------------------------
# Encaje, decodificacion y cache de imagenes
# ---------------------------------------------------------------------------

class PruebasEncajar(unittest.TestCase):

    def test_cover_llena_y_recorta(self):
        w, h = dt.encajar(100, 100, 640, 360, "cover")         # cuadrada en pantalla 16:9
        self.assertEqual((round(w), round(h)), (640, 640))
        w, h = dt.encajar(1920, 1080, 640, 360, "cover")
        self.assertEqual((round(w), round(h)), (640, 360))
        w, h = dt.encajar(100, 400, 640, 360, "cover")
        self.assertEqual((round(w), round(h)), (640, 2560))

    def test_contain_deja_entera(self):
        w, h = dt.encajar(100, 100, 640, 360, "contain")
        self.assertEqual((round(w), round(h)), (360, 360))
        w, h = dt.encajar(400, 100, 640, 360, "contain")
        self.assertEqual((round(w), round(h)), (640, 160))

    def test_defecto_cover_y_degenerados(self):
        self.assertEqual(dt.encajar(50, 50, 640, 360), dt.encajar(50, 50, 640, 360, "cover"))
        self.assertEqual(dt.encajar(0, 10, 640, 360), (640.0, 360.0))
        self.assertEqual(dt.encajar(10, -1, 640, 360), (640.0, 360.0))


class PruebasDecodificacion(unittest.TestCase):

    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_vflip_y_canal_alfa(self):
        from PIL import Image
        im = Image.new("RGB", (2, 2))
        im.putpixel((0, 0), (255, 0, 0))        # arriba-izquierda
        im.putpixel((1, 1), (0, 0, 255))        # abajo-derecha
        ruta = os.path.join(self.tmp, "p.png")
        im.save(ruta)
        datos, w, h = dt.decodificar_imagen(ruta, vflip=True)
        self.assertEqual((w, h, len(datos)), (2, 2, 16))
        # con vflip la fila 0 de los datos es la ultima de la imagen: abajo-izq negro, abajo-der azul
        self.assertEqual(tuple(datos[4:8]), (0, 0, 255, 255))
        self.assertEqual(tuple(datos[8:12]), (255, 0, 0, 255))      # fila 1 = arriba: izq rojo
        datos, _, _ = dt.decodificar_imagen(ruta, vflip=False)
        self.assertEqual(tuple(datos[0:4]), (255, 0, 0, 255))

    def test_reduce_a_maxlado_conservando_proporcion(self):
        ruta = os.path.join(self.tmp, "g.png")
        _png(ruta, 400, 200, (10, 20, 30))
        datos, w, h = dt.decodificar_imagen(ruta, maxlado=100)
        self.assertEqual((w, h, len(datos)), (100, 50, 100 * 50 * 4))
        datos, w, h = dt.decodificar_imagen(ruta, maxlado=1024)         # no se amplia
        self.assertEqual((w, h), (400, 200))

    def test_ppm_y_jpg(self):
        from PIL import Image
        for ext in ("ppm", "jpg"):
            ruta = os.path.join(self.tmp, "x." + ext)
            Image.new("RGB", (8, 4), (200, 100, 50)).save(ruta)
            datos, w, h = dt.decodificar_imagen(ruta)
            self.assertEqual((w, h), (8, 4), ext)

    def test_fichero_corrupto_lanza(self):
        ruta = os.path.join(self.tmp, "roto.png")
        with open(ruta, "wb") as f:
            f.write(b"no soy un png")
        with self.assertRaises(Exception):
            dt.decodificar_imagen(ruta)

    @unittest.skipUnless(_HAY_NUMPY, "decodificar_cubo necesita numpy (no está en la Pi)")
    def test_cubo_por_proporcion(self):
        from PIL import Image
        # tira 6:1: cada cara de un color distinto
        tira = Image.new("RGB", (48, 8))
        for i in range(6):
            tira.paste((20 * i + 10, 0, 0), (8 * i, 0, 8 * i + 8, 8))
        ruta = os.path.join(self.tmp, "tira.png")
        tira.save(ruta)
        caras, lado = dt.decodificar_cubo(ruta)
        self.assertEqual((len(caras), lado), (6, 8))
        self.assertEqual([c[0] for c in caras], [20 * i + 10 for i in range(6)])
        # 2:1 equirectangular: caras de min(512, alto); cara unica: el centro repetido
        _png(os.path.join(self.tmp, "eq.png"), 64, 32, (90, 90, 90))
        caras, lado = dt.decodificar_cubo(os.path.join(self.tmp, "eq.png"))
        self.assertEqual((len(caras), lado), (6, 32))
        self.assertTrue(all(len(c) == 32 * 32 * 4 for c in caras))
        _png(os.path.join(self.tmp, "una.png"), 20, 12, (1, 2, 3))
        caras, lado = dt.decodificar_cubo(os.path.join(self.tmp, "una.png"))
        self.assertEqual((len(caras), lado), (6, 12))


class GLGrabador(GLFalso):
    """GLFalso que ademas apunta los ids de textura borrados."""

    def __init__(self):
        super().__init__()
        self.borradas = []

    def glDeleteTextures(self, *args):
        self.llamadas.append(("glDeleteTextures",) + args)
        self.borradas.append(args[-1][0] if isinstance(args[-1], (list, tuple)) else args[-1])


class PruebasCache(unittest.TestCase):
    """CacheImagenes con GL falso y assets propios (catalog.ASSETS_DIR apunta a un temporal)."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for n, c in (("a", (255, 0, 0)), ("b", (0, 255, 0)), ("c", (0, 0, 255)), ("d", (9, 9, 9))):
            _png(os.path.join(self.tmp, n + ".png"), 16, 16, c)
        self.assets = catalog.ASSETS_DIR
        catalog.ASSETS_DIR = self.tmp
        self.protegida = dt.PROTEGIDA_S
        dt.PROTEGIDA_S = 0.0                 # las pruebas de presupuesto no esperan medio segundo
        self.gl = GLGrabador()

    def tearDown(self):
        catalog.ASSETS_DIR = self.assets
        dt.PROTEGIDA_S = self.protegida
        shutil.rmtree(self.tmp, ignore_errors=True)
        dt.reiniciar_cache()
        dt.usar_gl(None)

    IMG = 16 * 16 * 4

    def test_misma_peticion_no_decodifica_dos_veces(self):
        c = dt.CacheImagenes()
        i1 = c.obtener(self.gl, "a")
        i2 = c.obtener(self.gl, "a")
        self.assertIs(i1, i2)
        self.assertEqual((i1.ancho, i1.alto), (16, 16))
        self.assertEqual(c.decodificadas, 1)
        self.assertEqual(c.bytes_usados, self.IMG)

    def test_filtro_borde_y_vflip_son_parte_de_la_clave(self):
        c = dt.CacheImagenes()
        base = c.obtener(self.gl, "a")
        for kw in ({"filtro": "cercano"}, {"borde": "repetir"}, {"vflip": False}):
            self.assertNotEqual(c.obtener(self.gl, "a", **kw).tex, base.tex, kw)
        self.assertEqual(c.decodificadas, 4)
        mip = c.obtener(self.gl, "b", filtro="mipmap")
        self.assertEqual(self.gl.contar("glGenerateMipmap"), 1)
        self.assertIsNotNone(mip)
        self.assertGreater(c.bytes_usados, 5 * self.IMG)          # el mipmap cuenta 4/3

    def test_extension_en_el_nombre_se_acepta(self):
        c = dt.CacheImagenes()
        self.assertEqual(c.obtener(self.gl, "a.png").tex, c.obtener(self.gl, "a.png").tex)

    def test_limite_de_memoria_descarta_la_menos_usada(self):
        c = dt.CacheImagenes(presupuesto=2 * self.IMG)
        a = c.obtener(self.gl, "a")
        b = c.obtener(self.gl, "b")
        c.obtener(self.gl, "a")                    # a vuelve a ser la mas reciente: b es la candidata
        c.obtener(self.gl, "c")
        self.assertEqual(sorted(c.nombres()), ["a", "c"])
        self.assertIn(b.tex, self.gl.borradas)       # se libero en GL
        self.assertNotIn(a.tex, self.gl.borradas)
        self.assertLessEqual(c.bytes_usados, 2 * self.IMG)

    def test_presupuesto_diminuto_deja_solo_la_ultima(self):
        c = dt.CacheImagenes(presupuesto=1)
        for n in ("a", "b", "c", "d"):
            c.obtener(self.gl, n)
        self.assertEqual(c.nombres(), ["d"])         # la recien pedida nunca se descarta
        self.assertEqual(len(self.gl.borradas), 3)

    def test_proteccion_de_las_recien_usadas(self):
        dt.PROTEGIDA_S = 60.0
        c = dt.CacheImagenes(presupuesto=1)
        for n in ("a", "b", "c"):
            c.obtener(self.gl, n)
        self.assertEqual(sorted(c.nombres()), ["a", "b", "c"])   # todas son recientes: ninguna se descarta
        self.assertEqual(self.gl.borradas, [])

    def test_liberar_por_nombre_y_todo(self):
        c = dt.CacheImagenes()
        for n in ("a", "b"):
            c.obtener(self.gl, n)
        c.obtener(self.gl, "a", filtro="cercano")
        c.liberar("a")
        self.assertEqual(c.nombres(), ["b"])
        c.liberar()
        self.assertEqual(c.nombres(), [])
        self.assertEqual(c.bytes_usados, 0)

    def test_fallo_recordado_y_reintento_tras_el_plazo(self):
        c = dt.CacheImagenes()
        with self.assertRaises(RuntimeError) as cm:
            c.obtener(self.gl, "no_existe")
        self.assertIn("no_existe", str(cm.exception))
        vistas = []
        original = c._cargar
        c._cargar = lambda *a, **k: vistas.append(1) or original(*a, **k)
        with self.assertRaises(RuntimeError):
            c.obtener(self.gl, "no_existe")
        self.assertEqual(vistas, [])                       # no reintenta en cada fotograma
        c._fallos[next(iter(c._fallos))] = (time.monotonic() - 10.0, "viejo")
        with self.assertRaises(RuntimeError):
            c.obtener(self.gl, "no_existe")
        self.assertEqual(len(vistas), 1)                   # pasado el plazo vuelve a intentarlo

    def test_otro_contexto_gl_olvida_las_texturas(self):
        c = dt.CacheImagenes()
        c.obtener(self.gl, "a")
        otro = GLGrabador()
        c.obtener(otro, "a")
        self.assertEqual(c.decodificadas, 2)

    def test_cargar_imagen_publica(self):
        dt.reiniciar_cache()
        dt.usar_gl(None)
        with self.assertRaises(RuntimeError):
            dt.cargar_imagen("a")                           # sin contexto GL
        img = dt.cargar_imagen("a", self.gl)
        self.assertEqual((img.ancho, img.alto), (16, 16))
        self.assertIsInstance(img.tex, int)
        dt.usar_gl(self.gl)
        self.assertEqual(dt.cargar_imagen("a").tex, img.tex)     # con usar_gl no hace falta pasar gl
        self.assertEqual(dt.cargar_imagen("a", filtro="cercano").ancho, 16)
        with self.assertRaises(RuntimeError):
            dt.cargar_imagen("no_existe")
        dt.liberar_imagenes("a")
        self.assertEqual(dt._cache.nombres(), [])

    @unittest.skipUnless(_HAY_NUMPY, "decodificar_cubo necesita numpy (no está en la Pi)")
    def test_cargar_cubo_y_su_tamano(self):
        tira = os.path.join(self.tmp, "tira.png")
        _png(tira, 48, 8, (5, 5, 5))
        dt.reiniciar_cache()
        img = dt.cargar_cubo("tira", self.gl)
        self.assertEqual((img.ancho, img.alto), (8, 8))
        self.assertEqual(self.gl.contar("glTexImage2D"), 6)
        # el cubo y la imagen plana del mismo fichero son entradas distintas
        plana = dt.cargar_imagen("tira", self.gl)
        self.assertEqual((plana.ancho, plana.alto), (48, 8))
        self.assertNotEqual(plana.tex, img.tex)


# ---------------------------------------------------------------------------
# Video: decodificador en hilo, degradacion
# ---------------------------------------------------------------------------

def _ruta_video():
    return next(iter(catalog.listar_assets()["videos"].values()), None)


def _hilos_video():
    return [t for t in threading.enumerate() if t.name.startswith("video-")]


@unittest.skipUnless(dt.elegir_backend() and _ruta_video(), "sin PyAV/ffmpeg o sin video en assets/")
class PruebasVideo(unittest.TestCase):

    def setUp(self):
        self.ruta = _ruta_video()
        self.abiertos = []
        self._log_orig = decks._log
        decks._log = lambda msg: None

    def tearDown(self):
        for d in self.abiertos:
            d.cerrar()
        decks._log = self._log_orig
        self.assertEqual(_hilos_video(), [], "queda un hilo de video vivo")

    def abrir(self, **kw):
        d = dt.DecodificadorVideo(self.ruta, **kw)
        self.abiertos.append(d)
        return d

    def test_medidas_pares_y_dentro_de_limites(self):
        d = self.abrir(lado=160)
        self.assertLessEqual(max(d.ancho, d.alto), 160)
        self.assertEqual((d.ancho % 2, d.alto % 2), (0, 0))
        d2 = self.abrir(lado=9999)                          # se acota a 320
        self.assertLessEqual(max(d2.ancho, d2.alto), dt.LADO_VIDEO_MAX)
        self.assertGreater(d.fps, 1.0)

    def test_cola_acotada_y_sin_bloquear(self):
        d = self.abrir(lado=160).iniciar()
        self.assertTrue(d.esperar(2, timeout=10.0))
        time.sleep(0.3)                                     # el hilo productor esta esperando: no crece
        self.assertLessEqual(len(d._cola), dt.COLA_VIDEO)
        self.assertEqual(d.cola_max, 2)
        t0 = time.monotonic()
        self.assertIsNone(d.tomar(-1.0))                     # aun no toca ningun fotograma: devuelve None ya
        pts, datos = d.tomar(0.0)
        self.assertEqual(pts, 0.0)
        self.assertEqual(len(datos), d.ancho * d.alto * 4)
        self.assertLess(time.monotonic() - t0, 0.5)
        self.assertTrue(d._hilo.daemon)

    def test_tomar_descarta_los_atrasados_y_devuelve_el_ultimo(self):
        d = self.abrir(lado=160, cola=2).iniciar()
        d.esperar(2, timeout=10.0)
        pts, _ = d.tomar(100.0)                              # la cola entera esta "pasada": el ultimo
        self.assertAlmostEqual(pts, 1.0 / d.fps, places=3)   # cola de 2 = fotogramas 0 y 1

    def test_bucle_acumula_vueltas(self):
        d = self.abrir(lado=160).iniciar()
        pos, limite = 0.0, time.monotonic() + 20.0
        vistos = []
        while d.vueltas < 1 and time.monotonic() < limite:
            fr = d.tomar(pos)
            if fr is not None:
                vistos.append(fr[0])
            pos += 0.04
            time.sleep(0.0005)
        self.assertGreaterEqual(d.vueltas, 1)
        self.assertTrue(d.duracion and 1.0 < d.duracion < 30.0)
        self.assertEqual(vistos, sorted(vistos))              # los pts no retroceden entre vueltas
        d.esperar(1, timeout=5.0)
        pts, _ = d.tomar(pos + 100.0)
        self.assertGreaterEqual(pts, d.duracion - 0.1)        # tras la vuelta 1 el tiempo sigue creciendo

    def test_sin_bucle_termina(self):
        d = self.abrir(lado=160, bucle=False).iniciar()
        pos, limite = 0.0, time.monotonic() + 20.0
        while not d.terminado and time.monotonic() < limite:
            d.tomar(pos)
            pos += 0.04
            time.sleep(0.0005)
        self.assertTrue(d.terminado)
        self.assertIsNone(d.error)
        self.assertEqual(d.vueltas, 1)
        self.assertGreater(d.decodificados, 10)

    def _drenar(self, d, epoca, n=3, timeout=10.0):
        """Los primeros `n` fotogramas (pts) de la epoca `epoca`."""
        out, limite = [], time.monotonic() + timeout
        while len(out) < n and time.monotonic() < limite:
            fr = d.tomar_primero(epoca) if not out else d.tomar(1e9)
            if fr is not None:
                out.append(fr[0])
            else:
                time.sleep(0.005)
        return out

    def test_reposicionar_salta_y_reinicia_los_pts(self):
        d = self.abrir(lado=160).iniciar()
        d.esperar(1, timeout=10.0)
        dur = d.duracion or 2.0
        d.reposicionar(origen=0.5, region=None)
        self.assertEqual(d.epoca, 1)
        pts = self._drenar(d, 1)
        self.assertTrue(pts, "no llegaron fotogramas tras el salto")
        self.assertLess(pts[0], 0.2)                          # los pts de la epoca nueva empiezan en 0
        self.assertAlmostEqual(d.tiempo_medio(pts[0]), 0.5, delta=0.15)
        self.assertGreater(dur, 0.5)

    def test_region_hace_bucle_dentro_de_a_b(self):
        d = self.abrir(lado=160).iniciar()
        d.esperar(1, timeout=10.0)
        d.reposicionar(origen=0.4, region=(0.4, 0.8))
        vistos, limite = [], time.monotonic() + 15.0
        pos = 0.0
        while d.vueltas < 2 and time.monotonic() < limite:
            fr = d.tomar_primero(d.epoca) if not vistos else d.tomar(pos)
            if fr is not None:
                vistos.append(fr[0])
                pos = fr[0] + 0.05
            time.sleep(0.0005)
        self.assertGreaterEqual(d.vueltas, 2)
        for pts in vistos:
            t = d.tiempo_medio(pts)
            self.assertGreaterEqual(t, 0.4 - 0.05)
            self.assertLess(t, 0.8 + 0.05)
        self.assertEqual(vistos, sorted(vistos))

    def test_origen_fuera_de_la_region_o_al_final_no_mata_el_video(self):
        d = self.abrir(lado=160).iniciar()
        d.esperar(1, timeout=10.0)
        dur = d.duracion or 2.0
        d.reposicionar(origen=dur * 0.9, region=(0.1, 0.4))   # past the region end: used to find 0 frames
        self.assertAlmostEqual(d.origen, 0.1)
        self.assertTrue(self._drenar(d, d.epoca), "no llegaron fotogramas")
        self.assertIsNone(d.error)
        d.reposicionar(origen=dur, region=None)               # vpos = 1.0
        self.assertEqual(d.origen, 0.0)
        self.assertTrue(self._drenar(d, d.epoca), "no llegaron fotogramas")
        self.assertIsNone(d.error)

    def test_tiempo_medio_con_origen_antes_de_la_region(self):
        d = self.abrir(lado=160)
        d.region, d.origen = (0.5, 2.0), 0.1
        self.assertAlmostEqual(d.tiempo_medio(0.0), 0.1)
        self.assertAlmostEqual(d.tiempo_medio(2.0), 0.6)      # 0.1 + 2.0 wraps past 2.0 to 0.5 + 0.1

    def test_reposicionar_descarta_la_cola_vieja(self):
        d = self.abrir(lado=160, cola=4).iniciar()
        d.esperar(4, timeout=10.0)
        d.reposicionar(origen=0.0, region=None)
        self.assertTrue(d.cola_vacia() or d.epoca == 1)
        self.assertIsNone(d.tomar_primero(0))                # la epoca vieja ya no se sirve

    def test_cerrar_para_el_hilo(self):
        d = self.abrir(lado=160).iniciar()
        d.esperar(1, timeout=10.0)
        self.assertEqual(len(_hilos_video()), 1)
        d.cerrar()
        self.assertEqual(_hilos_video(), [])
        d.cerrar()                                            # idempotente

    def test_video_corrupto_falla_al_abrir_sin_colgarse(self):
        with tempfile.TemporaryDirectory() as tmp:
            ruta = os.path.join(tmp, "roto.mp4")
            with open(ruta, "wb") as f:
                f.write(b"esto no es un video" * 50)
            t0 = time.monotonic()
            with self.assertRaises(Exception):
                dt.DecodificadorVideo(ruta)
            self.assertLess(time.monotonic() - t0, 10.0)

    def test_video_canal_estado_estable_y_textura(self):
        gl = GLGrabador()
        v = dt.VideoCanal(gl, None, lado=160)
        try:
            self.assertEqual(v.nombre, next(iter(catalog.listar_assets()["videos"])))
            self.assertTrue(v.dec.esperar(1, timeout=10.0))
            antes = v.estado()
            self.assertTrue(v.actualizar(0.0))                 # primer fotograma: sube la textura
            self.assertEqual(gl.contar("glTexSubImage2D"), 1)
            for k in range(1, 8):
                v.actualizar(k * 0.04)
                time.sleep(0.005)
            self.assertEqual(v.estado(), antes)               # el estado no cambia fotograma a fotograma
            self.assertNotIn("posicion", antes)
            self.assertIn("posicion", v.estado(detalle=True))
            self.assertEqual((antes["ancho"], antes["alto"]), (v.ancho, v.alto))
        finally:
            v.cerrar()
        self.assertGreaterEqual(gl.contar("glDeleteTextures"), 1)        # cerrar libera la textura del canal

    def test_video_canal_inexistente(self):
        with self.assertRaises(FileNotFoundError):
            dt.VideoCanal(GLFalso(), "video_que_no_existe")

    def test_reloj_en_pausa_si_el_decodificador_va_por_detras(self):
        class SinFotogramas:                                 # nadie produce: la cola esta vacia
            duracion, terminado = 4.0, False

            def tomar(self, pos):
                return None

            def cola_vacia(self):
                return True

            def cerrar(self):
                pass

        v = dt.VideoCanal(GLFalso(), None, lado=160)
        try:
            v.dec.cerrar()
            v.dec = SinFotogramas()
            for ahora in (10.0, 11.0, 12.0):
                self.assertFalse(v.actualizar(ahora))
            self.assertEqual(v._t0, 12.0)                    # el reloj no avanzo: posicion 0 al volver
            self.assertEqual(v.mostrados, 0)
        finally:
            v.cerrar()

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe") and dt._hay_modulo("av"),
                         "se compara ffmpeg con PyAV: faltan los dos")
    def test_los_dos_backends_dan_el_mismo_primer_fotograma(self):
        import numpy as np
        res = {}
        for b in ("av", "ffmpeg"):
            d = dt.DecodificadorVideo(self.ruta, lado=160, backend=b)
            self.abiertos.append(d)
            d.iniciar()
            self.assertTrue(d.esperar(1, timeout=10.0), b)
            res[b] = d.tomar(0.0)
            d.cerrar()
        self.assertEqual(len(res["av"][1]), len(res["ffmpeg"][1]))
        a = np.frombuffer(res["av"][1], np.uint8).astype(int)
        f = np.frombuffer(res["ffmpeg"][1], np.uint8).astype(int)
        self.assertLess(np.abs(a - f).mean(), 3.0)


class PruebasVideoSinDecodificador(unittest.TestCase):
    """Sin PyAV ni ffmpeg (forzado con SHADERDESK_VIDEO=ninguno): aviso, no caida."""

    def setUp(self):
        self._env = os.environ.get("SHADERDESK_VIDEO")
        os.environ["SHADERDESK_VIDEO"] = "ninguno"
        self._log_orig = decks._log
        decks._log = lambda msg: None

    def tearDown(self):
        decks._log = self._log_orig
        if self._env is None:
            os.environ.pop("SHADERDESK_VIDEO", None)
        else:
            os.environ["SHADERDESK_VIDEO"] = self._env
        dt.reiniciar_cache()

    def test_backend_ninguno(self):
        self.assertIsNone(dt.elegir_backend())
        self.assertIsNone(dt.elegir_backend("ninguno"))
        self.assertTrue(issubclass(dt.SinDecodificador, RuntimeError))

    def test_decodificador_y_canal_lanzan_el_aviso(self):
        ruta = _ruta_video() or "/no/importa.mp4"
        with self.assertRaises(dt.SinDecodificador) as cm:
            dt.DecodificadorVideo(ruta)
        self.assertIn("PyAV", str(cm.exception))
        if _ruta_video():
            with self.assertRaises(dt.SinDecodificador):
                dt.VideoCanal(GLFalso())
        self.assertEqual(_hilos_video(), [])

    @unittest.skipUnless(_ruta_video(), "sin video en assets/")
    def test_deck_live_marcador_y_aviso(self):
        gl = GLFalso()
        d = decks.Decks(gl, 64, 36)
        for n in range(1, 6):
            d.renderizar(_params(deckA="live", deckB="grid"), n * 0.04, n * 0.04, n, vao=5)
        e = d.estado()
        self.assertEqual(e["decks"]["A"]["activa"], "live")
        self.assertIsNone(e["decks"]["A"]["error"])           # el deck no cae
        self.assertIn("PyAV", e["fuentes"]["live"]["aviso"])
        self.assertGreaterEqual(gl.contar("glDrawArrays"), 5)    # y dibuja (el marcador)
        self.assertEqual(_hilos_video(), [])
        d.liberar()

    @unittest.skipUnless(_ruta_video(), "sin video en assets/")
    def test_canal_de_video_queda_negro_con_aviso_sin_error(self):
        nombre = next(iter(catalog.listar_assets()["videos"]))
        fuente = ("//! iChannel0 = video:%s\nvoid mainImage(out vec4 c, in vec2 f){ "
                  "c = texture(iChannel0, f / iResolution.xy); }\n" % nombre)
        gl = GLFalso()
        d = decks.Decks(gl, 64, 36)
        original = decks.Neon._cargar
        decks.Neon._cargar = lambda s, ident: fuente
        try:
            for n in range(1, 6):
                d.renderizar(_params(deckA="neon", deckB="grid", shader="con_video"), n * 0.04, n * 0.04, n, vao=5)
            e = d.estado()
            info = e["fuentes"]["neon"]
            self.assertIsNone(e["error"])
            self.assertIsNone(info["error"])
            self.assertIn("PyAV", info["aviso"])
            self.assertEqual(info["shader"], "con_video")
        finally:
            decks.Neon._cargar = original
            d.liberar()


class PruebasAyudasDeVideo(unittest.TestCase):

    def test_ajustar_lado(self):
        self.assertEqual(dt._ajustar_lado(480, 270, 256), (256, 144))
        self.assertEqual(dt._ajustar_lado(480, 270, 100), (160, 90))        # minimo 160
        self.assertEqual(dt._ajustar_lado(1920, 1080, 9999), (320, 180))    # maximo 320
        self.assertEqual(dt._ajustar_lado(100, 50, 256), (100, 50))          # nunca se amplia
        w, h = dt._ajustar_lado(333, 211, 200)
        self.assertEqual((w % 2, h % 2), (0, 0))

    def test_fps(self):
        self.assertEqual(dt._fps("25/1"), 25.0)
        self.assertAlmostEqual(dt._fps("30000/1001"), 29.97, places=2)
        self.assertEqual(dt._fps(30), 30.0)
        for malo in ("0/0", "x", None, "0", "100000"):
            self.assertEqual(dt._fps(malo), 25.0, malo)

    def test_hay_modulo(self):
        self.assertTrue(dt._hay_modulo("os"))
        self.assertFalse(dt._hay_modulo("modulo_que_no_existe_jamas"))

    def test_elegir_backend_forzado(self):
        self.assertIsNone(dt.elegir_backend("ninguno"))
        b = dt.elegir_backend("ffmpeg")
        self.assertIn(b, ("ffmpeg", None))
        self.assertEqual(b == "ffmpeg", bool(shutil.which("ffmpeg") and shutil.which("ffprobe")))


# ---------------------------------------------------------------------------
# Fabrica, Plan y fuentes con GL falso
# ---------------------------------------------------------------------------

MAIN = PruebasAnalisis.MAIN
FEEDBACK = ("//! pasada A\n//! iChannel0 = buffer:A\n"
            "void mainImage(out vec4 c, in vec2 f){ c = texture(iChannel0, f / iResolution.xy) * 0.9; }\n"
            "//! pasada imagen\n//! iChannel0 = buffer:A\n"
            "void mainImage(out vec4 c, in vec2 f){ c = texture(iChannel0, f / iResolution.xy); }\n")
CON_TEXTURA = ("//! iChannel0 = textura:circuitos filtro=mipmap borde=repetir\n"
               "void mainImage(out vec4 c, in vec2 f){ c = texture(iChannel0, f / iResolution.xy); }\n")


def _neon_falso(gl, w=64, h=36):
    return types.SimpleNamespace(gl=gl, ancho=w, alto=h)


class PruebasFabricaYPlan(unittest.TestCase):

    def setUp(self):
        self._log_orig = decks._log
        decks._log = lambda msg: None
        self.gl = GLFalso()

    def tearDown(self):
        decks._log = self._log_orig
        dt.reiniciar_cache()
        dt.usar_gl(None)

    def test_gancho_registrado(self):
        self.assertIs(decks.FABRICA_CANALES, dt.fabrica)

    def test_shader_normal_no_pasa_por_el_plan(self):
        self.assertIsNone(dt.fabrica(_neon_falso(self.gl), "x", MAIN))
        self.assertEqual(self.gl.llamadas, [])                 # ni una llamada GL: el camino de siempre

    def test_declaracion_invalida_lanza_y_no_deja_basura(self):
        for fuente, trozo in (("//! iChannel0 = textura:no_existe_jamas\n" + MAIN, "no existe"),
                              ("//! pasada Q\n" + MAIN, "pasada desconocida"),
                              ("//! iChannel0 = buffer:D\n" + MAIN, "buffer D")):
            with self.assertRaises(RuntimeError) as cm:
                dt.fabrica(_neon_falso(self.gl), "x", fuente)
            self.assertIn(trozo, str(cm.exception))
        self.assertEqual(self.gl.contar("glCreateProgram"), 0)

    def test_error_de_compilacion_libera_los_programas(self):
        fuente = FEEDBACK.replace("c = texture(iChannel0, f / iResolution.xy);", "FALLA", 1)   # falla la imagen? la A
        with self.assertRaises(RuntimeError):
            dt.fabrica(_neon_falso(self.gl), "roto", fuente)
        self.assertEqual(self.gl.contar("glCreateProgram"), self.gl.contar("glDeleteProgram"))

    def test_plan_multipaso_estado_y_recursos(self):
        neon = decks.Neon()
        neon.init(self.gl, 64, 36)
        plan, prog = dt.fabrica(neon, "eco", FEEDBACK)
        self.assertEqual(self.gl.contar("glCreateProgram"), 2)          # buffer A + imagen
        e0 = plan.estado()
        self.assertEqual(e0["pasadas"], ["A", "imagen"])
        self.assertIsNone(e0["formato_buffers"])                        # los buffers se crean al primer fotograma
        self.assertEqual(e0["canales"]["A"], {"0": "buffer:A"})
        ctx = decks.Contexto(self.gl, 64, 36)
        ctx.fbo, ctx.params = 7, {}
        plan.pasadas(ctx, neon)
        self.assertEqual(self.gl.contar("glGenFramebuffers"), 2)        # ping-pong: dos FBO por buffer
        self.assertEqual(plan.estado()["formato_buffers"], "RGBA16F")
        self.assertEqual(plan.iframe, 0)
        self.assertEqual(self.gl.contar("glDrawArrays"), 1)             # una pasada de buffer
        plan.pasadas(ctx, neon)
        self.assertEqual(plan.iframe, 1)
        self.assertEqual(self.gl.contar("glDrawArrays"), 2)
        self.assertEqual(self.gl.contar("glGenFramebuffers"), 2)        # no se crean mas
        # al terminar la pasada de buffer se restauran FBO y viewport del llamador
        binds = [c for c in self.gl.llamadas if c[0] == "glBindFramebuffer"]
        self.assertEqual(binds[-1][2], 7)
        self.assertEqual([c for c in self.gl.llamadas if c[0] == "glViewport"][-1][1:], (0, 0, 64, 36))
        plan.liberar()
        self.assertEqual(self.gl.contar("glDeleteFramebuffers"), 2)     # un buffer = 2 FBO (ping-pong)
        self.assertGreaterEqual(self.gl.contar("glDeleteTextures"), 2)  # y sus 2 texturas
        self.assertIsNone(plan.estado()["formato_buffers"])
        plan.liberar()                                                 # idempotente
        self.gl.glDeleteProgram(prog)

    def test_ichannel_sin_declaracion_se_ejecuta_negro(self):
        fuente = "void mainImage(out vec4 c, in vec2 f){ c = texture(iChannel0, f / iResolution.xy); }\n"
        neon = decks.Neon()
        neon.init(self.gl, 64, 36)
        plan, prog = dt.fabrica(neon, "sin_decl", fuente)
        self.assertEqual(plan.estado()["pasadas"], ["imagen"])
        self.assertNotIn("aviso", plan.estado())
        plan.liberar()

    def test_preambulo_de_canales(self):
        pre = dt.preambulo_canales(["sampler2D", "samplerCube", "sampler2D", "sampler2D"])
        for trozo in ("uniform sampler2D iChannel0;", "uniform samplerCube iChannel1;",
                      "uniform vec3 iChannelResolution[4];", "uniform float iChannelTime[4];",
                      "uniform float iTimeDelta;", "uniform vec4 iDate;", "precision highp samplerCube;"):
            self.assertIn(trozo, pre)
        self.assertIn(decks._PREAMBULO_SHADERTOY.split("\n")[0], pre)       # conserva el preambulo base


class PruebasNeonConCanales(unittest.TestCase):
    """Neon + Plan a traves de Decks.renderizar (el camino real), con GL falso."""

    FUENTES = {"plano": MAIN, "eco": FEEDBACK, "tex": CON_TEXTURA}

    def setUp(self):
        self._log_orig = decks._log
        decks._log = lambda msg: None
        self.gl = GLFalso()
        self.d = decks.Decks(self.gl, 64, 36)
        self.n, self.t = 0, 0.0
        self._cargar = decks.Neon._cargar
        decks.Neon._cargar = lambda s, ident: self.FUENTES[ident]

    def tearDown(self):
        decks.Neon._cargar = self._cargar
        decks._log = self._log_orig
        dt.reiniciar_cache()
        dt.usar_gl(None)

    def frame(self, shader, dt_=0.04, **kw):
        self.n += 1
        self.t += dt_
        return self.d.renderizar(_params(deckA="neon", deckB="grid", shader=shader, **kw),
                                 self.t, self.t, self.n, vao=5)

    def neon(self):
        return self.d._ent["neon"].inst

    def info(self):
        return self.d.estado()["fuentes"]["neon"]

    def test_feedback_en_estado_y_sin_error(self):
        self.frame("eco")
        i = self.info()
        self.assertEqual((i["shader"], i["error"]), ("eco", None))
        self.assertEqual(i["canales"]["pasadas"], ["A", "imagen"])
        self.assertEqual(i["canales"]["formato_buffers"], "RGBA16F")
        self.assertIsNone(self.d.estado()["error"])

    def test_estado_estable_entre_fotogramas(self):
        self.frame("eco")
        antes = self.d.estado()
        for _ in range(5):
            self.frame("eco")
        self.assertEqual(self.d.estado(), antes)             # el Renderer publica solo cuando cambia

    def test_iframe_cuenta_desde_cero_y_reinicia_al_cambiar_de_shader(self):
        self.frame("eco")
        self.frame("eco")
        self.frame("eco")
        self.assertEqual(self.neon()._plan.iframe, 2)
        self.frame("plano")
        self.frame("eco")                                    # plan nuevo: de nuevo desde 0
        self.assertEqual(self.neon()._plan.iframe, 0)

    def test_se_restauran_fbo_y_viewport_de_pantalla(self):
        self.frame("eco")
        binds = [c for c in self.gl.llamadas if c[0] == "glBindFramebuffer"]
        self.assertEqual(binds[-1][2], self.gl.fb_enlazado)
        self.assertEqual([c for c in self.gl.llamadas if c[0] == "glViewport"][-1][1:], (0, 0, 640, 360))

    def test_cambiar_a_shader_normal_suelta_el_plan(self):
        self.frame("eco")
        plan = self.neon()._plan
        self.assertIsNotNone(plan)
        fbos = [f for b in plan.buffers.values() for f in b.fbo]
        self.frame("plano")
        self.assertIsNone(self.neon()._plan)
        self.assertNotIn("canales", self.info())
        borrados = [x for c in self.gl.llamadas if c[0] == "glDeleteFramebuffers" for x in c[-1]]
        for f in fbos:
            self.assertIn(f, borrados)

    def test_shader_normal_sigue_igual_que_antes(self):
        """Sin canales no hay Plan ni llamadas extra de texturas por fotograma."""
        self.frame("plano")
        self.assertIsNone(self.neon()._plan)
        self.gl.llamadas.clear()
        self.frame("plano")
        nombres = {c[0] for c in self.gl.llamadas}
        self.assertNotIn("glTexSubImage2D", nombres)
        self.assertNotIn("glGenTextures", nombres)

    def test_textura_declarada_se_carga_una_vez(self):
        self.frame("tex")
        self.assertEqual(self.info()["canales"]["canales"]["imagen"], {"0": "textura:circuitos"})
        self.assertIsNone(self.info()["error"])
        cargadas = dt._cache.decodificadas
        for _ in range(5):
            self.frame("tex")
        self.assertEqual(dt._cache.decodificadas, cargadas)
        self.assertEqual(dt._cache.nombres(), ["circuitos"])

    def test_ch_invalido_o_inexistente_avisa_sin_error_ni_recompilar(self):
        self.frame("tex")
        programas = self.gl.contar("glCreateProgram")
        self.frame("tex", ch0="loquesea")
        self.assertIn("tipo de canal desconocido", self.info()["canales"]["aviso"])
        self.frame("tex", ch0="textura:no_existe_jamas")
        self.assertIn("no_existe_jamas", self.info()["canales"]["aviso"])
        self.frame("tex", ch0="ninguno")
        self.frame("tex", ch0="auto")
        self.assertIsNone(self.info()["error"])
        self.assertIsNone(self.d.estado()["error"])
        self.assertEqual(self.gl.contar("glCreateProgram"), programas)      # cambiar canal no recompila

    def test_ch_sustituye_la_textura(self):
        self.frame("tex")
        base = dt.cargar_imagen("circuitos", self.gl, "mipmap", "repetir", True).tex
        otro = dt.cargar_imagen("marmol", self.gl, "mipmap", "repetir", True).tex   # el muestreo por defecto de catalog
        self.gl.llamadas.clear()
        self.frame("tex", ch0="textura:marmol")
        enlazadas = [c[2] for c in self.gl.llamadas if c[0] == "glBindTexture" and c[2]]
        self.assertIn(otro, enlazadas)
        self.assertNotIn(base, enlazadas)

    def test_asset_inexistente_en_el_shader_cae_al_anterior(self):
        self.FUENTES["malo"] = "//! iChannel0 = textura:no_existe_jamas\n" + MAIN
        self.frame("plano")
        self.frame("malo")
        i = self.info()
        self.assertEqual(i["shader"], "plano")               # el anterior sigue en pantalla
        self.assertIn("no existe", i["error"])
        self.assertGreaterEqual(self.gl.contar("glDrawArrays"), 2)


@unittest.skipUnless(catalog.listar_assets()["imagenes"], "sin imagenes en assets/")
class PruebasDecksImagen(unittest.TestCase):

    def setUp(self):
        self._log_orig = decks._log
        decks._log = lambda msg: None
        self.gl = GLFalso()
        self.d = decks.Decks(self.gl, 64, 36)

    def tearDown(self):
        decks._log = self._log_orig
        dt.reiniciar_cache()
        dt.usar_gl(None)

    def frame(self, n=1, **kw):
        return self.d.renderizar(_params(deckA="texture", deckB="grid", **kw), n * 0.04, n * 0.04, n, vao=5)

    def test_registro(self):
        self.assertIs(decks.SOURCES["texture"], dt.TextureDeck)
        self.assertIs(decks.SOURCES["live"], dt.LiveDeck)
        self.assertFalse(dt.TextureDeck.es_marcador)

    def test_muestra_la_imagen_pedida(self):
        self.frame(image="marmol")
        i = self.d.estado()["fuentes"]["texture"]
        self.assertEqual((i["imagen"], i["error"]), ("marmol", None))
        self.assertGreater(i["ancho"], 0)
        self.assertGreater(i["cache_bytes"], 0)
        self.assertIsNone(self.d.estado()["error"])

    def test_imagen_desconocida_cae_a_la_primera(self):
        self.frame(image="no_existe_jamas")
        i = self.d.estado()["fuentes"]["texture"]
        self.assertEqual(i["imagen"], catalog.nombres_imagen()[0])
        self.assertIsNone(i["error"])

    def test_sin_imagenes_marcador_y_error(self):
        original = catalog.nombres_imagen
        catalog.nombres_imagen = lambda *a, **k: []
        try:
            self.frame(image="marmol")
            e = self.d.estado()
            self.assertIn("no hay imagenes", e["fuentes"]["texture"]["error"])
            self.assertGreaterEqual(self.gl.contar("glDrawArrays"), 1)      # el marcador se dibuja
        finally:
            catalog.nombres_imagen = original

    def test_cover_y_contain(self):
        for fit, comprobar in (("cover", lambda tw, th: tw >= 64 - 1e-6 and th >= 36 - 1e-6),
                               ("contain", lambda tw, th: tw <= 64 + 1e-6 and th <= 36 + 1e-6)):
            self.gl.llamadas.clear()
            self.frame(image="marmol", fit=fit)
            tams = [c[2:] for c in self.gl.llamadas if c[0] == "glUniform2f"]
            self.assertTrue(tams and comprobar(*tams[-1]), (fit, tams))
        # y coincide con encajar() para la imagen real
        i = self.d.estado()["fuentes"]["texture"]
        self.assertEqual(tuple(round(v, 3) for v in tams[-1]),
                         tuple(round(v, 3) for v in dt.encajar(i["ancho"], i["alto"], 64, 36, "contain")))

    def test_cargar_imagen_para_otros_modulos(self):
        self.frame(image="circuitos")
        img = dt.cargar_imagen("circuitos")                  # ya hay contexto: lo fijo el deck al iniciarse
        self.assertTrue(img.tex and img.ancho > 0 and img.alto > 0)
        self.assertEqual(dt.cargar_imagen("circuitos").tex, img.tex)


# ---------------------------------------------------------------------------
# Parametros del modelo
# ---------------------------------------------------------------------------

class PruebasModeloCanales(unittest.TestCase):

    def test_ch0_a_ch3_salen_de_los_assets_reales(self):
        esperadas = catalog.opciones_canal()
        for i in range(4):
            spec = model.PARAMS["ch%d" % i]
            self.assertEqual(spec["type"], "enum")
            self.assertEqual(spec["default"], "auto")
            self.assertEqual(spec["options"], esperadas)
            self.assertEqual(spec["group"], "Canales")
        for n in catalog.nombres_imagen():
            self.assertIn("textura:" + n, esperadas)
        for n in catalog.nombres_video():
            self.assertIn("video:" + n, esperadas)
        for b in "ABCD":
            self.assertIn("buffer:" + b, esperadas)
        self.assertIn("ninguno", esperadas)

    def test_todas_las_opciones_son_validas_para_el_parser(self):
        for o in catalog.opciones_canal():
            if o != "auto":
                catalog.parsear_canal(o)

    def test_validacion_de_valores(self):
        self.assertEqual(model.checked("ch0", "auto"), "auto")
        self.assertEqual(model.checked("ch2", "buffer:B"), "buffer:B")
        self.assertEqual(model.checked("ch1", "textura:circuitos"), "textura:circuitos")
        for malo in ("textura:no_existe_jamas", "video:no_existe_jamas", "buffer:E", "", "cubo:x", 3, None):
            with self.assertRaises(ValueError, msg=repr(malo)):
                model.checked("ch0", malo)
        with self.assertRaises(ValueError):
            model.checked("ch4", "auto")

    def test_image_video_fit(self):
        self.assertEqual(model.checked("image", model.PARAMS["image"]["default"]), model.PARAMS["image"]["default"])
        self.assertEqual(model.PARAMS["image"]["options"], catalog.nombres_imagen())
        self.assertEqual(model.PARAMS["video"]["options"], catalog.nombres_video())
        for p, malo in (("image", "no_existe_jamas"), ("video", "no_existe_jamas"), ("fit", "stretch")):
            with self.assertRaises(ValueError, msg=p):
                model.checked(p, malo)
        self.assertEqual(model.checked("fit", "contain"), "contain")
        self.assertEqual(model.PARAMS["fit"]["default"], "cover")

    def test_deck_a_texture_y_live_son_fuentes_validas(self):
        self.assertEqual(model.checked("deckA", "texture"), "texture")
        self.assertEqual(model.checked("deckB", "live"), "live")


class FalsoDecodificador:
    """Lo justo de DecodificadorVideo para probar LiveDeck._controlar."""
    vivo = False

    def __init__(self, duracion=10.0):
        self.duracion = duracion
        self.error = None
        self.llamadas = []

    def reposicionar(self, origen=0.0, region=None):
        self.llamadas.append((origen, region))


class FalsoCanal:
    def __init__(self, duracion=10.0, tiempo=3.0):
        self.dec = FalsoDecodificador(duracion)
        self.tiempo = tiempo
        self.pausa = False


class PruebasControlVideo(unittest.TestCase):

    def setUp(self):
        self.deck = dt.LiveDeck.__new__(dt.LiveDeck)
        self.deck._reiniciar_control()
        self.v = FalsoCanal()
        self.t = 0.0

    def paso(self, **params):
        self.t += 1.0                                         # siempre fuera del limite de ritmo
        self.deck._controlar(self.v, params, self.t)
        return self.v.dec.llamadas

    def test_por_defecto_no_toca_el_decodificador(self):
        self.assertEqual(self.paso(), [])
        self.assertEqual(self.paso(vin=0.0, vout=1.0, vpos=0.0), [])

    def test_vpos_salta_a_la_fraccion_de_la_duracion(self):
        self.paso(vpos=0.0)                                   # primera lectura: solo se recuerda
        self.assertEqual(self.paso(vpos=0.25), [(2.5, None)])
        self.assertEqual(self.paso(vpos=0.25), [(2.5, None)])  # sin cambios: no repite

    def test_region_y_origen(self):
        self.paso()
        llam = self.paso(vin=0.2, vout=0.6)
        self.assertEqual(len(llam), 1)
        origen, region = llam[0]
        self.assertAlmostEqual(region[0], 2.0)
        self.assertAlmostEqual(region[1], 6.0)
        self.assertAlmostEqual(origen, 3.0)                   # estaba dentro (3.0 s): sigue donde estaba

    def test_region_fuera_empieza_en_in(self):
        self.v.tiempo = 8.0
        self.paso()
        origen, region = self.paso(vin=0.2, vout=0.6)[0]
        self.assertAlmostEqual(origen, 2.0)

    def test_quitar_la_region_sigue_desde_donde_estaba(self):
        self.paso()
        self.paso(vin=0.2, vout=0.6)
        self.v.tiempo = 4.0
        origen, region = self.paso(vin=0.0, vout=1.0)[-1]
        self.assertIsNone(region)
        self.assertEqual(origen, 4.0)

    def test_region_demasiado_corta_se_ignora(self):
        self.paso()
        self.assertEqual(self.paso(vin=0.5, vout=0.505), [])   # 0.05 s < REGION_MIN

    def test_nan_y_basura_no_provocan_saltos(self):
        nan = float("nan")
        for i in range(5):
            self.paso(vpos=nan, vin=nan, vout="x", vhold=None)
        self.assertEqual(self.v.dec.llamadas, [])             # NaN != NaN used to jump every 0.12 s

    def test_clave_con_nan_usa_los_defectos(self):
        nan = float("nan")
        modo, col, kp = dt.clave_uniformes({"key": "chroma", "key_hue": nan, "key_tol": nan,
                                            "key_soft": nan, "key_spill": nan})
        self.assertEqual(modo, dt.KEY_CHROMA)
        self.assertEqual(kp[:3], (0.15, 0.1, 0.5))
        self.assertTrue(all(c == c for c in col))             # NaN hue used to raise in int()

    def test_vrestart_vuelve_al_inicio_de_la_region(self):
        self.paso()
        self.paso(vin=0.2, vout=0.6)
        n = len(self.v.dec.llamadas)
        llam = self.paso(vin=0.2, vout=0.6, vrestart=True)
        self.assertEqual(len(llam), n + 1)
        self.assertAlmostEqual(llam[-1][0], 2.0)
        self.assertEqual(len(self.paso(vin=0.2, vout=0.6, vrestart=True)), n + 1)   # flanco, no nivel

    def test_limite_de_ritmo_difiere_el_salto(self):
        self.paso()
        self.deck._salto = self.t                             # acaba de saltar
        self.deck._controlar(self.v, {"vpos": 0.5}, self.t + 0.01)
        self.assertEqual(self.v.dec.llamadas, [])             # demasiado pronto
        self.deck._controlar(self.v, {"vpos": 0.5}, self.t + 0.5)
        self.assertEqual(self.v.dec.llamadas, [(5.0, None)])  # se aplica luego, no se pierde

    def test_vhold_pausa_el_canal(self):
        self.paso(vhold=True)
        self.assertTrue(self.v.pausa)
        self.paso(vhold=False)
        self.assertFalse(self.v.pausa)

    def test_sin_duracion_o_en_directo_no_hace_nada(self):
        self.v.dec.duracion = 0.0
        self.assertEqual(self.paso(vpos=0.0), [])
        self.assertEqual(self.paso(vpos=0.7), [])
        self.v.dec.duracion, self.v.dec.vivo = 10.0, True
        self.assertEqual(self.paso(vpos=0.9), [])

    def test_los_parametros_estan_en_el_modelo(self):
        import model
        for k in ("vin", "vout", "vpos", "vrestart", "vhold"):
            self.assertIn(k, model.PARAMS)
        self.assertEqual(model.PARAMS["vout"]["default"], 1.0)


class PruebasClaveUniformes(unittest.TestCase):
    def test_defaults_are_off_and_opaque(self):
        modo, col, p = dt.clave_uniformes({})
        self.assertEqual(modo, dt.KEY_OFF)
        self.assertEqual(p, (0.15, 0.1, 0.5, 0.0))

    def test_modes_and_invert(self):
        self.assertEqual(dt.clave_uniformes({"key": "chroma"})[0], dt.KEY_CHROMA)
        self.assertEqual(dt.clave_uniformes({"key": "luma"})[0], dt.KEY_LUMA)
        self.assertEqual(dt.clave_uniformes({"key": "bogus"})[0], dt.KEY_OFF)
        self.assertEqual(dt.clave_uniformes({"key": "luma", "key_invert": True})[2][3], 1.0)

    def test_values_are_clamped_and_bad_input_falls_back(self):
        _, _, p = dt.clave_uniformes({"key_tol": 5, "key_soft": -1, "key_spill": "x"})
        self.assertEqual(p[:3], (1.0, 0.0, 0.5))

    def test_hue_picks_the_key_colour(self):
        green = dt.clave_uniformes({"key_hue": 0.333})[1]
        self.assertGreater(green[1], max(green[0], green[2]))
        blue = dt.clave_uniformes({"key_hue": 0.667})[1]
        self.assertGreater(blue[2], max(blue[0], blue[1]))


if __name__ == "__main__":
    unittest.main()
