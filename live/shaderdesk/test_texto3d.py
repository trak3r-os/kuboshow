"""Especificacion de texto3d.py (texto 3D extruido) como pruebas, sin GPU y sin fontTools.

API que exige este fichero (modulo texto3d):
    area_con_signo(contorno) -> float                  formula del area (>0 si va en sentido antihorario)
    triangular(contornos) -> (puntos, triangulos)      contornos: lista de listas de (x, y), cada una
        un contorno CERRADO sin repetir el primer punto. Orientacion libre: se decide que contorno es
        solido y cual es hueco por anidamiento (par = solido, impar = hueco). `puntos` es una lista
        de (x, y); `triangulos` una lista de (i, j, k) indices a `puntos`, todos antihorarios
        (area >= 0). La suma de sus areas es area(solidos) - area(huecos). Contornos degenerados
        (menos de 3 puntos o area ~0) se ignoran sin lanzar.
    Fuente(datos)                                      datos = {"unidades": int, "altura_mayuscula": int,
        "glifos": {caracter: {"avance": int, "contornos": [[[x, y], ...], ...]}}}.
        Fuente.cargar(ruta=None) lee assets/fonts/glyphs.json (mismo formato). ValueError si el
        formato es malo, FileNotFoundError si no existe.
    malla_texto(texto, fuente, profundidad=0.25, altura=1.0, max_caracteres=24) -> DatosMalla | None
        Texto extruido: cara frontal en z=+profundidad/2, trasera en z=-profundidad/2 y paredes.
        La altura de mayuscula de la fuente mide `altura` unidades de mundo. La malla queda centrada
        en x e y (caja de la geometria). Normales unitarias; el triangulo geometrico mira hacia
        donde indican sus normales. Estanca (cada arista, por posicion, en exactamente 2 triangulos).
        Se corta el texto a max_caracteres; un caracter ausente de la fuente, el salto de linea y
        el tabulador cuentan como espacio; sin geometria (vacio o solo espacios) -> None.
        La triangulacion se hace UNA VEZ por glifo y se reutiliza (se llama a la funcion global
        `triangular` como mucho una vez por glifo distinto y por fuente).
    CacheLRU(capacidad, al_expulsar=None)              .obtener(clave, fabrica) -> valor, .vaciar(),
        len(c), clave in c. Expulsa el menos reciente al exceder la capacidad y llama a
        al_expulsar(valor); si fabrica lanza, no se guarda nada.
"""
import math
import os
import time
import unittest

import texto3d as t3
from decks_object import DatosMalla


def cuadrado(x0, y0, x1, y1, horario=False):
    p = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return p[::-1] if horario else p


def circulo(cx, cy, r, n, horario=False):
    p = [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return p[::-1] if horario else p


def area_triangulos(puntos, tris):
    total = 0.0
    for i, j, k in tris:
        a, b, c = puntos[i], puntos[j], puntos[k]
        ar = 0.5 * ((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1]))
        assert ar >= -1e-9, "triangulo horario o invertido: %r" % ((a, b, c),)
        total += ar
    return total


def comprobar(test, contornos, esperada, tol=1e-6):
    puntos, tris = t3.triangular(contornos)
    test.assertTrue(all(0 <= i < len(puntos) for t in tris for i in t))
    test.assertAlmostEqual(area_triangulos(puntos, tris), esperada, delta=max(tol, abs(esperada) * 1e-9))
    return puntos, tris


class Triangulacion(unittest.TestCase):
    def test_area_con_signo(self):
        self.assertAlmostEqual(t3.area_con_signo(cuadrado(0, 0, 2, 3)), 6.0)
        self.assertAlmostEqual(t3.area_con_signo(cuadrado(0, 0, 2, 3, horario=True)), -6.0)

    def test_cuadrado(self):
        _, tris = comprobar(self, [cuadrado(0, 0, 10, 10)], 100.0)
        self.assertEqual(len(tris), 2)

    def test_cuadrado_horario_da_lo_mismo(self):
        comprobar(self, [cuadrado(0, 0, 10, 10, horario=True)], 100.0)

    def test_forma_en_L_concava(self):
        L = [(0, 0), (6, 0), (6, 2), (2, 2), (2, 6), (0, 6)]
        comprobar(self, [L], 20.0)
        comprobar(self, [L[::-1]], 20.0)

    def test_cuadrado_con_agujero(self):
        for h_orient in (True, False):
            for o_orient in (True, False):
                comprobar(self, [cuadrado(0, 0, 10, 10, o_orient), cuadrado(3, 3, 7, 7, h_orient)], 84.0)

    def test_dos_solidos_separados(self):
        comprobar(self, [cuadrado(0, 0, 2, 2), cuadrado(5, 0, 8, 3)], 13.0)

    def test_isla_dentro_de_un_agujero_es_solida(self):
        comprobar(self, [cuadrado(0, 0, 10, 10), cuadrado(1, 1, 9, 9), cuadrado(4, 4, 6, 6)],
                  100.0 - 64.0 + 4.0)

    def test_dos_agujeros(self):
        comprobar(self, [cuadrado(0, 0, 20, 10), cuadrado(2, 2, 6, 8), cuadrado(12, 2, 18, 8)],
                  200.0 - 24.0 - 36.0)

    def test_L_con_agujero_en_el_brazo_ancho(self):
        L = [(0, 0), (12, 0), (12, 4), (4, 4), (4, 12), (0, 12)]
        area_L = 12 * 4 + 4 * 8
        comprobar(self, [L, cuadrado(1, 1, 3, 3)], area_L - 4.0)

    def test_circulo_con_agujero(self):
        ext, hue = circulo(0, 0, 10, 64), circulo(1, 0, 4, 32, horario=True)
        esperada = abs(t3.area_con_signo(ext)) - abs(t3.area_con_signo(hue))
        comprobar(self, [ext, hue], esperada)

    def test_agujero_pegado_al_vertice_concavo(self):
        L = [(0, 0), (10, 0), (10, 3), (3, 3), (3, 10), (0, 10)]
        comprobar(self, [L, cuadrado(3.5, 0.5, 9.5, 2.5)], 30 + 21 - 12.0)

    def test_contornos_degenerados_se_ignoran(self):
        puntos, tris = t3.triangular([[(0, 0), (1, 1)], [(0, 0), (1, 1), (2, 2)], []])
        self.assertEqual(tris, [])
        comprobar(self, [[(0, 0), (1, 1)], cuadrado(0, 0, 4, 4)], 16.0)

    def test_nada_que_triangular(self):
        self.assertEqual(t3.triangular([])[1], [])

    def test_punto_repetido_consecutivo_no_rompe(self):
        c = [(0, 0), (4, 0), (4, 0), (4, 4), (0, 4)]
        comprobar(self, [c], 16.0)

    def test_numero_de_triangulos_razonable(self):
        puntos, tris = t3.triangular([circulo(0, 0, 10, 100), circulo(0, 0, 4, 50, horario=True)])
        self.assertLessEqual(len(tris), 100 + 50 + 2 * 1 + 4)   # n + huecos*2 - 2 (+ puentes)


# --------------------------------------------------------------------------- fuente sintetica
def fuente_sintetica():
    g = {
        # rectangulo = mayuscula de altura 700
        "H": {"avance": 600, "contornos": [[[0, 0], [500, 0], [500, 700], [0, 700]]]},
        # O: cuadrado con agujero (agujero con la orientacion contraria; la fuente real mezcla ambas)
        "O": {"avance": 700, "contornos": [[[0, 0], [600, 0], [600, 700], [0, 700]],
                                           [[150, 150], [150, 550], [450, 550], [450, 150]]]},
        # L concava
        "L": {"avance": 500, "contornos": [[[0, 0], [400, 0], [400, 150], [150, 150], [150, 700], [0, 700]]]},
        # i: dos solidos
        "i": {"avance": 300, "contornos": [[[0, 0], [150, 0], [150, 400], [0, 400]],
                                           [[0, 500], [150, 500], [150, 650], [0, 650]]]},
        " ": {"avance": 300, "contornos": []},
        "x": {"avance": 400, "contornos": [[[0, 0], [1, 1]]]},        # degenerado
    }
    return t3.Fuente({"unidades": 1000, "altura_mayuscula": 700, "glifos": g})


def posiciones(m):
    p = m.posiciones
    return [(p[i], p[i + 1], p[i + 2]) for i in range(0, len(p), 3)]


def tris_de(m):
    ix, pos = m.indices, posiciones(m)
    return [(pos[ix[i]], pos[ix[i + 1]], pos[ix[i + 2]]) for i in range(0, len(ix), 3)]


def caja(m):
    pos = posiciones(m)
    return [(min(p[k] for p in pos), max(p[k] for p in pos)) for k in range(3)]


class MallaTexto(unittest.TestCase):
    def setUp(self):
        self.f = fuente_sintetica()

    def test_devuelve_datos_malla_validos(self):
        m = t3.malla_texto("H", self.f)
        self.assertIsInstance(m, DatosMalla)
        m.validar()
        self.assertGreater(m.triangulos, 0)

    def test_altura_de_mayuscula_es_altura(self):
        for alt in (1.0, 2.5):
            (_, _), (y0, y1), _ = caja(t3.malla_texto("H", self.f, altura=alt))
            self.assertAlmostEqual(y1 - y0, alt, places=5)

    def test_profundidad_y_centrado(self):
        (x0, x1), (y0, y1), (z0, z1) = caja(t3.malla_texto("HOL", self.f, profundidad=0.4))
        self.assertAlmostEqual(z0, -0.2, places=6)
        self.assertAlmostEqual(z1, 0.2, places=6)
        self.assertAlmostEqual(x0 + x1, 0.0, places=5)
        self.assertAlmostEqual(y0 + y1, 0.0, places=5)

    def test_ancho_sigue_los_avances(self):
        # "HH": segunda H empieza en avance 600 -> ancho = 600 + 500 = 1100 unidades = 1.1 * altura(700)->
        (x0, x1), _, _ = caja(t3.malla_texto("HH", self.f))
        self.assertAlmostEqual(x1 - x0, 1100 / 700.0, places=5)

    def test_cara_frontal_y_trasera_tienen_los_mismos_triangulos(self):
        m = t3.malla_texto("HOLi", self.f, profundidad=0.3)
        frente = [t for t in tris_de(m) if all(abs(p[2] - 0.15) < 1e-6 for p in t)]
        atras = [t for t in tris_de(m) if all(abs(p[2] + 0.15) < 1e-6 for p in t)]
        self.assertGreater(len(frente), 0)
        self.assertEqual(len(frente), len(atras))

    def test_area_de_la_cara_frontal(self):
        # O = 600x700 - 300x400 ; en unidades de mundo (1 unidad = 1/700 de altura)
        m = t3.malla_texto("O", self.f, profundidad=0.3)
        frente = [t for t in tris_de(m) if all(abs(p[2] - 0.15) < 1e-6 for p in t)]
        area = sum(0.5 * abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) for a, b, c in frente)
        self.assertAlmostEqual(area, (600 * 700 - 300 * 400) / 700.0 ** 2, places=5)

    def test_normales_unitarias_y_triangulos_coherentes(self):
        for texto in ("H", "O", "L", "i", "HOLi"):
            m = t3.malla_texto(texto, self.f)
            n = m.normales
            for i in range(0, len(n), 3):
                self.assertAlmostEqual(math.sqrt(n[i] ** 2 + n[i + 1] ** 2 + n[i + 2] ** 2), 1.0, places=5)
            for k in range(0, len(m.indices), 3):
                ia, ib, ic = m.indices[k:k + 3]
                a, b, c = (posiciones(m)[j] for j in (ia, ib, ic))
                u = (b[0] - a[0], b[1] - a[1], b[2] - a[2])
                v = (c[0] - a[0], c[1] - a[1], c[2] - a[2])
                geo = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
                nv = tuple(sum(m.normales[3 * j + d] for j in (ia, ib, ic)) / 3 for d in range(3))
                self.assertGreater(sum(g * q for g, q in zip(geo, nv)), 0, (texto, k))

    def test_estanca(self):
        def clave(p):
            return tuple(round(x * 1e5) for x in p)
        for texto in ("H", "O", "L", "i", "HOLi"):
            m = t3.malla_texto(texto, self.f)
            aristas = {}
            for a, b, c in tris_de(m):
                for p, q in ((a, b), (b, c), (c, a)):
                    k = tuple(sorted((clave(p), clave(q))))
                    aristas[k] = aristas.get(k, 0) + 1
            malas = {k: n for k, n in aristas.items() if n != 2}
            self.assertEqual(malas, {}, texto)

    def test_paredes_miran_hacia_fuera_en_los_agujeros(self):
        m = t3.malla_texto("O", self.f)
        # una pared del agujero (a unidades de mundo 150..450 de 600) debe mirar hacia el centro del agujero
        cx, cy = (300 - 300) / 700.0, 0.0
        hubo = False
        for k in range(0, len(m.indices), 3):
            ids = m.indices[k:k + 3]
            nz = [m.normales[3 * j + 2] for j in ids]
            if any(abs(z) > 0.5 for z in nz):
                continue                                   # frente/atras
            px = sum(posiciones(m)[j][0] for j in ids) / 3
            py = sum(posiciones(m)[j][1] for j in ids) / 3
            nx = sum(m.normales[3 * j] for j in ids) / 3
            ny = sum(m.normales[3 * j + 1] for j in ids) / 3
            if max(abs(px - cx), abs(py - cy)) < 0.35:      # paredes del agujero (las exteriores estan a >= 0.43)
                hubo = True
                self.assertLess(nx * (px - cx) + ny * (py - cy), 0, "pared del agujero mira hacia fuera del hueco")
        self.assertTrue(hubo)

    def test_limite_de_caracteres(self):
        a = t3.malla_texto("H" * 24, self.f)
        b = t3.malla_texto("H" * 40, self.f)
        self.assertEqual(a.triangulos, b.triangulos)
        c = t3.malla_texto("HHH", self.f, max_caracteres=2)
        d = t3.malla_texto("HH", self.f)
        self.assertEqual(c.triangulos, d.triangulos)

    def test_caracter_desconocido_salto_y_tab_son_espacio(self):
        base = t3.malla_texto("H H", self.f)
        for raro in ("H☃H", "H\nH", "H\tH"):
            m = t3.malla_texto(raro, self.f)
            self.assertEqual(m.triangulos, base.triangulos, repr(raro))
            self.assertEqual(caja(m), caja(base), repr(raro))

    def test_sin_geometria_es_none(self):
        for texto in ("", " ", "   ", "\n", "x", "☃"):
            self.assertIsNone(t3.malla_texto(texto, self.f), repr(texto))
        self.assertIsNone(t3.malla_texto(None, self.f))

    def test_espacios_en_los_bordes_no_descentran(self):
        (x0, x1), _, _ = caja(t3.malla_texto("  H  ", self.f))
        self.assertAlmostEqual(x0 + x1, 0.0, places=5)

    def test_glifo_degenerado_se_ignora(self):
        m = t3.malla_texto("HxH", self.f)
        n = t3.malla_texto("H H", self.f)
        self.assertEqual(m.triangulos, n.triangulos - 0)

    def test_parametros_invalidos(self):
        for kw in ({"profundidad": 0}, {"profundidad": -1}, {"altura": 0}, {"altura": -2}, {"max_caracteres": 0}):
            with self.assertRaises(ValueError, msg=str(kw)):
                t3.malla_texto("H", self.f, **kw)

    def test_triangula_una_vez_por_glifo(self):
        original, llamadas = t3.triangular, []

        def contador(contornos):
            llamadas.append(1)
            return original(contornos)
        t3.triangular = contador
        try:
            f = fuente_sintetica()
            t3.malla_texto("HHHHOOOO", f)
            t3.malla_texto("HHOO", f)
        finally:
            t3.triangular = original
        self.assertLessEqual(len(llamadas), 2)

    def test_uvs_en_rango(self):
        m = t3.malla_texto("HOL", self.f)
        self.assertEqual(len(m.uvs), 2 * m.n_vertices)
        self.assertTrue(all(-1e-6 <= u <= 1 + 1e-6 for u in m.uvs))


class FuenteDatos(unittest.TestCase):
    def test_formato_malo(self):
        for malo in ({}, {"unidades": 0, "altura_mayuscula": 1, "glifos": {}},
                     {"unidades": 1000, "altura_mayuscula": 0, "glifos": {}},
                     {"unidades": 1000, "altura_mayuscula": 700}, {"unidades": 1000, "altura_mayuscula": 700,
                                                                    "glifos": {"A": {"avance": "x"}}}):
            with self.assertRaises(ValueError, msg=str(malo)):
                t3.Fuente(malo)

    def test_cargar_fichero_que_no_existe(self):
        with self.assertRaises(FileNotFoundError):
            t3.Fuente.cargar("/no/existe/glyphs.json")


class CacheLRUPruebas(unittest.TestCase):
    def test_hit_no_vuelve_a_fabricar(self):
        c, n = t3.CacheLRU(2), []
        for _ in range(3):
            self.assertEqual(c.obtener("a", lambda: n.append(1) or "A"), "A")
        self.assertEqual(len(n), 1)

    def test_expulsa_el_menos_reciente_y_avisa(self):
        fuera = []
        c = t3.CacheLRU(2, al_expulsar=fuera.append)
        c.obtener("a", lambda: "A"); c.obtener("b", lambda: "B"); c.obtener("a", lambda: "A2")
        c.obtener("c", lambda: "C")
        self.assertEqual(fuera, ["B"])
        self.assertIn("a", c); self.assertIn("c", c); self.assertNotIn("b", c)
        self.assertEqual(len(c), 2)

    def test_error_de_la_fabrica_no_se_guarda(self):
        c = t3.CacheLRU(2)

        def mal():
            raise RuntimeError("x")
        with self.assertRaises(RuntimeError):
            c.obtener("a", mal)
        self.assertNotIn("a", c)
        self.assertEqual(c.obtener("a", lambda: 1), 1)

    def test_vaciar_avisa_de_todo(self):
        fuera = []
        c = t3.CacheLRU(3, al_expulsar=fuera.append)
        c.obtener(1, lambda: "x"); c.obtener(2, lambda: "y")
        c.vaciar()
        self.assertEqual(sorted(fuera), ["x", "y"])
        self.assertEqual(len(c), 0)


RUTA_FUENTE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "fonts", "glyphs.json")


@unittest.skipUnless(os.path.exists(RUTA_FUENTE), "falta assets/fonts/glyphs.json (make_font.py)")
class FuenteReal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.f = t3.Fuente.cargar()

    def test_tiene_ascii_y_acentos_del_espanol(self):
        for c in "AZaz09 .,;:!?¡¿-+*/@#%&()[]{}\"'ñÑáéíóúÁÉÍÓÚüÜ€":
            self.assertIn(c, self.f.glifos, repr(c))

    def test_kuboshow(self):
        m = t3.malla_texto("KuboShow", self.f)
        self.assertIsNotNone(m)
        m.validar()
        (x0, x1), (y0, y1), _ = caja(m)
        self.assertGreater(x1 - x0, 3.0)
        self.assertGreater(y1 - y0, 0.9)          # al menos la altura de mayuscula (con 'b', 'S'...)

    def test_peor_caso_cabe_en_el_presupuesto(self):
        t0 = time.time()
        m = t3.malla_texto("MWÑ@%&" * 4, self.f)
        self.assertLessEqual(m.triangulos, 20000)
        self.assertLess(time.time() - t0, 5.0)

    def test_acentos_y_enie_tienen_mas_geometria_que_la_base(self):
        self.assertGreater(t3.malla_texto("ñ", self.f).triangulos, t3.malla_texto("n", self.f).triangulos)
        self.assertGreater(t3.malla_texto("é", self.f).triangulos, t3.malla_texto("e", self.f).triangulos)

    def test_estanca_con_glifos_reales(self):
        def clave(p):
            return tuple(round(x * 1e4) for x in p)
        for texto in ("O", "g", "&", "ñ", "8", "Q"):
            m = t3.malla_texto(texto, self.f)
            aristas = {}
            for a, b, c in tris_de(m):
                for p, q in ((a, b), (b, c), (c, a)):
                    k = tuple(sorted((clave(p), clave(q))))
                    aristas[k] = aristas.get(k, 0) + 1
            malas = [k for k, n in aristas.items() if n % 2]
            self.assertEqual(malas, [], texto)


if __name__ == "__main__":
    unittest.main()
