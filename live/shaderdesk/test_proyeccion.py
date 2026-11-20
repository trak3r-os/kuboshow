import math
import random
import unittest

import proyeccion as P

CUADRADO = [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
CEROS = [[0.0, 0.0]] * 4


def cercano(testcase, a, b, tol=1e-9):
    testcase.assertEqual(len(a), len(b))
    for x, y in zip(a, b):
        testcase.assertAlmostEqual(x, y, delta=tol)


def interseccion(p1, p2, p3, p4):
    """Punto de corte de las rectas p1-p2 y p3-p4."""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = p3
    x4, y4 = p4
    den = (x1 - x2) * (y3 - y4) - (y1 - y2) * (x3 - x4)
    px = ((x1 * y2 - y1 * x2) * (x3 - x4) - (x1 - x2) * (x3 * y4 - y3 * x4)) / den
    py = ((x1 * y2 - y1 * x2) * (y3 - y4) - (y1 - y2) * (x3 * y4 - y3 * x4)) / den
    return px, py


def malla_suave(cols, rows, amp=0.02, semilla=3):
    rnd = random.Random(semilla)
    return [[rnd.uniform(-amp, amp), rnd.uniform(-amp, amp)] for _ in range(cols * rows)]


class TestCuadrilatero(unittest.TestCase):
    def test_sin_desplazamiento_es_el_cuadrado_unidad(self):
        q = P.cuadrilatero(CEROS)
        cercano(self, [c for p in q for c in p], [c for p in CUADRADO for c in p])

    def test_esquinas_se_suman_a_cada_vertice(self):
        q = P.cuadrilatero([[0.1, 0.05], [-0.1, 0.0], [0.02, -0.03], [0.0, -0.1]])
        cercano(self, q[0], (0.1, 0.05))
        cercano(self, q[1], (0.9, 0.0))
        cercano(self, q[2], (1.02, 0.97))
        cercano(self, q[3], (0.0, 0.9))

    def test_keystone_positivo_estrecha_el_borde_superior(self):
        q = P.cuadrilatero(CEROS, 0.2)
        cercano(self, q[0], (0.1, 0.0))
        cercano(self, q[1], (0.9, 0.0))
        cercano(self, q[2], (1.0, 1.0))
        cercano(self, q[3], (0.0, 1.0))

    def test_keystone_negativo_estrecha_el_borde_inferior(self):
        q = P.cuadrilatero(CEROS, -0.2)
        cercano(self, q[0], (0.0, 0.0))
        cercano(self, q[1], (1.0, 0.0))
        cercano(self, q[2], (0.9, 1.0))
        cercano(self, q[3], (0.1, 1.0))

    def test_keystone_se_suma_a_las_esquinas(self):
        q = P.cuadrilatero([[0.05, 0.0], [0.0, 0.0], [0.0, 0.0], [0.0, 0.0]], 0.2)
        cercano(self, q[0], (0.15, 0.0))


class TestValidez(unittest.TestCase):
    def test_cuadrilatero_normal_es_valido(self):
        self.assertTrue(P.es_valido(CUADRADO))
        self.assertTrue(P.es_valido([(0.1, 0.05), (0.9, 0.0), (1.0, 1.0), (0.0, 0.9)]))

    def test_concavo_no_es_valido(self):
        self.assertFalse(P.es_valido([(0.0, 0.0), (1.0, 0.0), (0.3, 0.3), (0.0, 1.0)]))

    def test_corbata_no_es_valido(self):
        self.assertFalse(P.es_valido([(0.0, 0.0), (1.0, 1.0), (1.0, 0.0), (0.0, 1.0)]))

    def test_area_cero_no_es_valido(self):
        self.assertFalse(P.es_valido([(0.0, 0.0), (0.5, 0.0), (1.0, 0.0), (0.2, 0.0)]))

    def test_no_finitos_no_son_validos(self):
        self.assertFalse(P.es_valido([(0.0, 0.0), (1.0, 0.0), (float("nan"), 1.0), (0.0, 1.0)]))
        self.assertFalse(P.es_valido([(0.0, 0.0), (math.inf, 0.0), (1.0, 1.0), (0.0, 1.0)]))

    def test_orientacion_invertida_no_es_valida(self):
        self.assertFalse(P.es_valido(list(reversed(CUADRADO))))


class TestHomografia(unittest.TestCase):
    QUAD = [(0.1, 0.05), (0.9, 0.0), (1.0, 1.0), (0.0, 0.9)]

    def test_cuadrado_da_identidad(self):
        h = P.homografia(CUADRADO)
        for i in range(3):
            cercano(self, h[i], P.IDENTIDAD[i], 1e-12)

    def test_lleva_el_cuadrado_unidad_a_los_vertices(self):
        h = P.homografia(self.QUAD)
        for esquina, destino in zip(CUADRADO, self.QUAD):
            cercano(self, P.aplicar(h, *esquina), destino, 1e-9)

    def test_centro_va_al_corte_de_las_diagonales(self):
        q = self.QUAD
        h = P.homografia(q)
        cercano(self, P.aplicar(h, 0.5, 0.5), interseccion(q[0], q[2], q[1], q[3]), 1e-9)

    def test_paralelogramo_es_afin(self):
        q = [(0.1, 0.0), (1.1, 0.2), (1.0, 1.2), (0.0, 1.0)]
        h = P.homografia(q)
        cercano(self, [h[2][0], h[2][1]], [0.0, 0.0], 1e-9)
        cercano(self, P.aplicar(h, 0.5, 0.5), (0.55, 0.6), 1e-9)

    def test_las_rectas_siguen_siendo_rectas(self):
        h = P.homografia(self.QUAD)
        a = P.aplicar(h, 0.0, 0.2)
        b = P.aplicar(h, 0.5, 0.5)
        c = P.aplicar(h, 1.0, 0.8)
        cruz = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        self.assertAlmostEqual(cruz, 0.0, delta=1e-9)

    def test_inversa_deshace_la_directa(self):
        h = P.homografia(self.QUAD)
        hi = P.invertir(h)
        rnd = random.Random(7)
        for _ in range(50):
            x, y = rnd.random(), rnd.random()
            cercano(self, P.aplicar(hi, *P.aplicar(h, x, y)), (x, y), 1e-9)

    def test_invertir_normaliza_la_ultima_celda(self):
        hi = P.invertir(P.homografia(self.QUAD))
        self.assertAlmostEqual(hi[2][2], 1.0, delta=1e-12)

    def test_invertir_singular_devuelve_none(self):
        self.assertIsNone(P.invertir([[1, 2, 3], [2, 4, 6], [0, 0, 1]]))


class TestHomografiaInversa(unittest.TestCase):
    def test_neutra_es_exactamente_la_identidad(self):
        self.assertEqual(P.homografia_inversa(CEROS), P.IDENTIDAD)
        self.assertEqual(P.homografia_inversa(CEROS, 0.0), P.IDENTIDAD)

    def test_quad_invalido_vuelve_a_la_identidad(self):
        # esquinas y keystone al maximo se cruzan: arriba-izquierda queda a la derecha de arriba-derecha
        corners = [[0.3, 0.0], [-0.3, 0.0], [0.0, 0.0], [0.0, 0.0]]
        self.assertEqual(P.homografia_inversa(corners, 0.6), P.IDENTIDAD)

    def test_keystone_lleva_la_esquina_superior_de_la_pantalla_al_origen_del_contenido(self):
        hi = P.homografia_inversa(CEROS, 0.4)
        cercano(self, P.aplicar(hi, 0.2, 0.0), (0.0, 0.0), 1e-9)
        cercano(self, P.aplicar(hi, 0.8, 0.0), (1.0, 0.0), 1e-9)
        cercano(self, P.aplicar(hi, 0.0, 1.0), (0.0, 1.0), 1e-9)

    def test_esquina_arrastrada_aparece_donde_se_arrastro(self):
        corners = [[0.05, 0.03], [-0.04, 0.0], [0.0, 0.0], [0.0, -0.06]]
        hi = P.homografia_inversa(corners, 0.0)
        cercano(self, P.aplicar(hi, 0.05, 0.03), (0.0, 0.0), 1e-9)
        cercano(self, P.aplicar(hi, 0.96, 0.0), (1.0, 0.0), 1e-9)
        cercano(self, P.aplicar(hi, 0.0, 0.94), (0.0, 1.0), 1e-9)

    def test_corrige_un_muro_en_angulo(self):
        """Un proyector oblicuo deforma el cuadrado en un trapecio; si lo pre-deformamos
        con la homografia, el cuadrado visto en pared vuelve a ser rectangular."""
        # trapecio que produce el proyector oblicuo (TL, TR, BR, BL), en pantalla
        pared = [(0.0, 0.0), (1.0, 0.1), (1.0, 0.9), (0.0, 1.0)]
        # lo que queremos ver: el rectangulo (0.1,0.1)-(0.9,0.9) en la pared
        # homografia pared<-pantalla: lleva el cuadrado unidad al trapecio
        h_pared = P.homografia(pared)
        deseado = [(0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9)]
        # en pantalla, cada vertice deseado de la pared se obtiene con la inversa de la pared
        h_inv = P.invertir(h_pared)
        pantalla = [P.aplicar(h_inv, *p) for p in deseado]
        # la esquina de pantalla -> pared debe coincidir con los vertices deseados
        for p_pantalla, p_pared in zip(pantalla, deseado):
            cercano(self, P.aplicar(h_pared, *p_pantalla), p_pared, 1e-9)
        # y el cuadrilatero de pantalla es valido (se puede introducir como esquinas)
        self.assertTrue(P.es_valido(pantalla))


class TestWarp(unittest.TestCase):
    def test_malla_neutra_no_desplaza(self):
        for cols, rows in ((3, 3), (5, 4), (9, 9)):
            pts = P.nodos_neutros(cols, rows)
            self.assertEqual(len(pts), cols * rows)
            for u, v in ((0.0, 0.0), (0.3, 0.7), (1.0, 1.0), (0.5, 0.123)):
                self.assertEqual(P.warp_desplazamiento(cols, rows, pts, u, v), (0.0, 0.0))
                cercano(self, P.warp_inverso(cols, rows, pts, u, v), (u, v), 1e-15)

    def test_interpola_los_nodos(self):
        cols, rows = 4, 3
        pts = malla_suave(cols, rows, 0.05)
        for j in range(rows):
            for i in range(cols):
                d = P.warp_desplazamiento(cols, rows, pts, i / (cols - 1), j / (rows - 1))
                cercano(self, d, pts[j * cols + i], 1e-12)

    def test_campo_constante_es_constante_incluso_en_los_bordes(self):
        cols, rows = 5, 4
        pts = [[0.03, -0.02]] * (cols * rows)
        for u, v in ((0.0, 0.0), (1.0, 1.0), (0.37, 0.81), (0.0, 0.5)):
            cercano(self, P.warp_desplazamiento(cols, rows, pts, u, v), (0.03, -0.02), 1e-12)

    def test_campo_lineal_es_exacto_en_el_interior(self):
        cols, rows = 5, 5
        pts = []
        for j in range(rows):
            for i in range(cols):
                pts.append([0.1 * (i / (cols - 1)), -0.05 * (j / (rows - 1))])
        for u in (0.26, 0.4, 0.5, 0.74):
            for v in (0.26, 0.5, 0.74):
                cercano(self, P.warp_desplazamiento(cols, rows, pts, u, v), (0.1 * u, -0.05 * v), 1e-12)

    def test_continuo_entre_segmentos(self):
        cols, rows = 5, 5
        pts = malla_suave(cols, rows, 0.04)
        for k in range(1, cols - 1):
            u = k / (cols - 1)
            a = P.warp_desplazamiento(cols, rows, pts, u - 1e-9, 0.37)
            b = P.warp_desplazamiento(cols, rows, pts, u + 1e-9, 0.37)
            cercano(self, a, b, 1e-7)

    def test_inverso_converge_con_iteraciones(self):
        cols, rows = 5, 4
        pts = malla_suave(cols, rows, 0.02)
        rnd = random.Random(11)
        peor2 = 0.0
        for _ in range(60):
            x, y = rnd.random(), rnd.random()
            u, v = P.warp_inverso(cols, rows, pts, x, y)               # iteraciones por defecto
            dx, dy = P.warp_desplazamiento(cols, rows, pts, u, v)
            peor2 = max(peor2, abs(u + dx - x), abs(v + dy - y))
            u, v = P.warp_inverso(cols, rows, pts, x, y, 12)
            dx, dy = P.warp_desplazamiento(cols, rows, pts, u, v)
            self.assertAlmostEqual(u + dx, x, delta=1e-9)
            self.assertAlmostEqual(v + dy, y, delta=1e-9)
        self.assertEqual(P.WARP_ITERACIONES, 2)
        self.assertLess(peor2, 2e-3)

    def test_warp_activo(self):
        self.assertFalse(P.warp_activo(None))
        self.assertFalse(P.warp_activo({"cols": 3, "rows": 3, "points": P.nodos_neutros(3, 3)}))
        pts = P.nodos_neutros(3, 3)
        pts[4] = [0.0, 0.01]
        self.assertTrue(P.warp_activo({"cols": 3, "rows": 3, "points": pts}))

    def test_aplanar_para_el_uniform(self):
        pts = [[0.01 * k, -0.01 * k] for k in range(6)]          # 3x2 nodos
        plano = P.aplanar_warp({"cols": 3, "rows": 2, "points": pts})
        self.assertEqual(len(plano), P.WARP_MAX * P.WARP_MAX * 2)
        for k in range(6):
            self.assertAlmostEqual(plano[2 * k], 0.01 * k)
            self.assertAlmostEqual(plano[2 * k + 1], -0.01 * k)
        self.assertTrue(all(v == 0.0 for v in plano[12:]))


class TestValidarWarp(unittest.TestCase):
    def ok(self, cols=3, rows=3):
        return {"cols": cols, "rows": rows, "points": P.nodos_neutros(cols, rows)}

    def test_none_es_ausente(self):
        self.assertIsNone(P.validar_warp(None, 0))

    def test_valido_se_normaliza(self):
        w = self.ok(4, 5)
        w["points"][3] = [0.1, -0.1]
        r = P.validar_warp(w, 0)
        self.assertEqual(r["cols"], 4)
        self.assertEqual(r["rows"], 5)
        self.assertEqual(r["points"][3], [0.1, -0.1])
        self.assertEqual(set(r), {"cols", "rows", "points"})

    def test_rechaza_tamanos_fuera_de_rango_o_tipo(self):
        for cols, rows in ((2, 3), (3, 10), (3.0, 3), (True, 3), ("3", 3)):
            w = self.ok()
            w["cols"], w["rows"] = cols, rows
            with self.assertRaises(ValueError):
                P.validar_warp(w, 1)

    def test_rechaza_cantidad_de_puntos_incorrecta(self):
        w = self.ok(3, 3)
        w["points"] = w["points"][:-1]
        with self.assertRaises(ValueError):
            P.validar_warp(w, 0)

    def test_rechaza_no_finitos_y_fuera_de_rango(self):
        for malo in (float("nan"), float("inf"), 0.6, -0.6, "0.1", True, None):
            w = self.ok()
            w["points"][2] = [malo, 0.0]
            with self.assertRaises(ValueError):
                P.validar_warp(w, 0)

    def test_rechaza_forma_incorrecta(self):
        for malo in ([], "x", 3, {"cols": 3, "rows": 3}, {"cols": 3, "rows": 3, "points": "x", }):
            with self.assertRaises(ValueError):
                P.validar_warp(malo, 0)
        w = self.ok()
        w["extra"] = 1
        with self.assertRaises(ValueError):
            P.validar_warp(w, 0)
        w = self.ok()
        w["points"][0] = [0.0]
        with self.assertRaises(ValueError):
            P.validar_warp(w, 0)

    def test_no_comparte_la_lista_de_entrada(self):
        w = self.ok()
        r = P.validar_warp(w, 0)
        r["points"][0][0] = 0.2
        self.assertEqual(w["points"][0], [0.0, 0.0])


if __name__ == "__main__":
    unittest.main()
