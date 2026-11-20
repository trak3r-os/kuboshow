"""Genera los modelos OBJ de la capa de objetos (decks_object.py) en assets/models/.

Nueve mallas procedurales, todas cerradas salvo `terrain`, con normales suaves, uv utiles
(las texturas weave/cobre/cian se repiten con REPEAT) y devanado antihorario (caras hacia fuera).
Cada modelo se centra y se escala para caber en una esfera de radio 1: con scale = 1 el objeto
ocupa lo mismo sea cual sea. Presupuesto: de 36 a ~3300 triangulos (limite de la capa: 30 000).

Uso (en live/shaderdesk):  python3 make_models.py          escribe assets/models/*.obj
                           python3 make_models.py --lista  solo muestra el recuento de triangulos
"""
import math
import os
import sys

DESTINO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "models")

# ---------------------------------------------------------------------------
# Pequena algebra vectorial (tuplas)
# ---------------------------------------------------------------------------


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cruz(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _punto(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _norm(a):
    n = math.sqrt(_punto(a, a))
    return (a[0] / n, a[1] / n, a[2] / n) if n > 1e-12 else (0.0, 1.0, 0.0)


# ---------------------------------------------------------------------------
# Malla: vertices unicos con (posicion, normal, uv) y triangulos de 3 indices
# ---------------------------------------------------------------------------


class Malla:
    def __init__(self):
        self.p, self.n, self.t, self.tri = [], [], [], []

    def vertice(self, pos, nor, uv):
        self.p.append(pos)
        self.n.append(nor)
        self.t.append(uv)
        return len(self.p) - 1

    def triangulo(self, a, b, c):
        self.tri.append((a, b, c))

    def quad(self, a, b, c, d):
        """Cuadrilatero a-b-c-d (antihorario) como dos triangulos."""
        self.tri.append((a, b, c))
        self.tri.append((a, c, d))

    def normalizar(self):
        """Centra la caja envolvente en el origen y escala a esfera de radio 1."""
        xs = [p[0] for p in self.p]
        ys = [p[1] for p in self.p]
        zs = [p[2] for p in self.p]
        c = ((min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2, (min(zs) + max(zs)) / 2)
        r = max(math.sqrt(_punto(_sub(p, c), _sub(p, c))) for p in self.p)
        self.p = [((p[0] - c[0]) / r, (p[1] - c[1]) / r, (p[2] - c[2]) / r) for p in self.p]

    def orientar(self, cerrada=True):
        """Comprueba que el devanado concuerda con las normales; si salio al reves, lo invierte.
        Lanza ValueError si hay caras incoherentes (mezcla de sentidos)."""
        buenas = malas = 0
        for a, b, c in self.tri:
            nc = _cruz(_sub(self.p[b], self.p[a]), _sub(self.p[c], self.p[a]))
            if _punto(nc, nc) < 1e-18:
                continue                                 # triangulo degenerado (polos)
            nv = (self.n[a][0] + self.n[b][0] + self.n[c][0],
                  self.n[a][1] + self.n[b][1] + self.n[c][1],
                  self.n[a][2] + self.n[b][2] + self.n[c][2])
            if _punto(nc, nv) >= 0:
                buenas += 1
            else:
                malas += 1
        if malas > buenas:
            self.tri = [(a, c, b) for a, b, c in self.tri]
            buenas, malas = malas, buenas
        if malas > 0.02 * (buenas + malas):
            raise ValueError("devanado incoherente: %d de %d triangulos" % (malas, buenas + malas))

    def escribir(self, ruta, nombre):
        os.makedirs(os.path.dirname(ruta), exist_ok=True)
        with open(ruta, "w") as f:
            f.write("# %s - generado por make_models.py (%d vertices, %d triangulos)\n"
                    % (nombre, len(self.p), len(self.tri)))
            if nombre in ("bipiramide", "doble_anillo"):
                f.write("# Autor: Equipo de KuboShow Live\n# Licencia: MIT\n")
            f.write("o %s\n" % nombre)
            for p in self.p:
                f.write("v %.5f %.5f %.5f\n" % p)
            for t in self.t:
                f.write("vt %.5f %.5f\n" % t)
            for n in self.n:
                f.write("vn %.5f %.5f %.5f\n" % n)
            for a, b, c in self.tri:
                a, b, c = a + 1, b + 1, c + 1
                f.write("f %d/%d/%d %d/%d/%d %d/%d/%d\n" % (a, a, a, b, b, b, c, c, c))


def superficie(fn, nu, nv, escala_uv=(1.0, 1.0), cierre_u=True, eps=1e-3):
    """Rejilla parametrica fn(u, v) -> (x, y, z) con u, v en [0, 1].
    Las normales salen de las derivadas parciales (en las costuras y los polos se evaluan
    ligeramente desplazadas) y la costura se duplica para poder tener uv continuas."""
    m = Malla()
    for j in range(nv + 1):
        v = j / nv
        for i in range(nu + 1):
            u = i / nu
            ve = min(max(v, eps), 1.0 - eps)
            du = _sub(fn(u + eps, ve), fn(u - eps, ve))
            dv = _sub(fn(u, ve + eps), fn(u, ve - eps))
            nor = _norm(_cruz(du, dv))
            m.vertice(fn(u, v), nor, (u * escala_uv[0], v * escala_uv[1]))
    for j in range(nv):
        for i in range(nu):
            a = j * (nu + 1) + i
            b = a + 1
            c = a + nu + 1
            d = c + 1
            m.triangulo(a, b, d)
            m.triangulo(a, d, c)
    return m


# ---------------------------------------------------------------------------
# Modelos
# ---------------------------------------------------------------------------

def torus():
    """Toro con el eje del agujero hacia la camara (z) para verlo de frente al girar en Y."""
    R, r = 1.0, 0.42

    def f(u, v):
        a, b = 2 * math.pi * u, 2 * math.pi * v
        x = (R + r * math.cos(b)) * math.cos(a)
        y = (R + r * math.cos(b)) * math.sin(a)
        z = r * math.sin(b)
        return (x, y, z)
    return superficie(f, 56, 24, escala_uv=(4.0, 2.0))


def icosphere():
    """Icosfera de 3 subdivisiones (1280 triangulos): geodesica de verdad, normal = posicion."""
    t = (1 + math.sqrt(5)) / 2
    v = [(-1, t, 0), (1, t, 0), (-1, -t, 0), (1, -t, 0), (0, -1, t), (0, 1, t), (0, -1, -t),
         (0, 1, -t), (t, 0, -1), (t, 0, 1), (-t, 0, -1), (-t, 0, 1)]
    v = [_norm(p) for p in v]
    caras = [(0, 11, 5), (0, 5, 1), (0, 1, 7), (0, 7, 10), (0, 10, 11), (1, 5, 9), (5, 11, 4),
             (11, 10, 2), (10, 7, 6), (7, 1, 8), (3, 9, 4), (3, 4, 2), (3, 2, 6), (3, 6, 8),
             (3, 8, 9), (4, 9, 5), (2, 4, 11), (6, 2, 10), (8, 6, 7), (9, 8, 1)]
    medio = {}

    def punto_medio(a, b):
        k = (min(a, b), max(a, b))
        if k not in medio:
            m = _norm(((v[a][0] + v[b][0]) / 2, (v[a][1] + v[b][1]) / 2, (v[a][2] + v[b][2]) / 2))
            v.append(m)
            medio[k] = len(v) - 1
        return medio[k]

    for _ in range(3):
        nuevas = []
        for a, b, c in caras:
            ab, bc, ca = punto_medio(a, b), punto_medio(b, c), punto_medio(c, a)
            nuevas += [(a, ab, ca), (b, bc, ab), (c, ca, bc), (ab, bc, ca)]
        caras = nuevas
    m = Malla()
    # un vertice por (posicion): el uv esferico tendria costura; se resuelve por triangulo
    cache = {}
    for a, b, c in caras:
        ids = []
        us = [0.5 + math.atan2(v[i][2], v[i][0]) / (2 * math.pi) for i in (a, b, c)]
        if max(us) - min(us) > 0.5:                 # el triangulo cruza la costura de uv
            us = [u + 1.0 if u < 0.5 else u for u in us]
        for i, u in zip((a, b, c), us):
            k = (i, round(u, 4))
            if k not in cache:
                vv = 0.5 - math.asin(max(-1.0, min(1.0, v[i][1]))) / math.pi
                cache[k] = m.vertice(v[i], v[i], (u * 4.0, vv * 2.0))
            ids.append(cache[k])
        m.triangulo(*ids)
    return m


def beveled_cube():
    """Cubo de aristas redondeadas: caras planas y bisel de 90 grados repartido en 6 pasos."""
    r = 0.26
    pasos = 6
    k = 1.0 - r
    # coordenadas de rejilla: bisel (tan uniforme en angulo) - plano - bisel
    eje = [-k - r * math.tan(math.radians(45.0 * s / pasos)) for s in range(pasos, 0, -1)]
    eje += [-k, k]
    eje += [k + r * math.tan(math.radians(45.0 * s / pasos)) for s in range(1, pasos + 1)]
    n = len(eje)
    m = Malla()
    # (eje normal, signo, ejes de u y de v): cada cara con devanado hacia fuera
    caras = [((2, 1), (0, 1)), ((2, -1), (1, 0)), ((0, 1), (1, 2)), ((0, -1), (2, 1)),
             ((1, 1), (2, 0)), ((1, -1), (0, 2))]
    for (ax, sg), (au, av) in caras:
        base = len(m.p)
        for j in range(n):
            for i in range(n):
                p = [0.0, 0.0, 0.0]
                p[ax], p[au], p[av] = float(sg), eje[i], eje[j]
                q = tuple(max(-k, min(k, c)) for c in p)
                d = _sub(tuple(p), q)
                nor = _norm(d)
                pos = (q[0] + r * nor[0], q[1] + r * nor[1], q[2] + r * nor[2])
                m.vertice(pos, nor, ((eje[i] + 1) / 2 * 1.0, (eje[j] + 1) / 2 * 1.0))
        for j in range(n - 1):
            for i in range(n - 1):
                a = base + j * n + i
                m.triangulo(a, a + 1, a + n + 1)
                m.triangulo(a, a + n + 1, a + n)
    m.orientar()
    return m


def prism():
    """Cristal hexagonal de doble punta: prisma de 6 lados con pirámide en cada extremo.
    Sombreado plano (una normal por cara) para que se vea facetado."""
    lados = 6
    R, alto, punta = 0.62, 0.9, 0.9
    m = Malla()
    anillo = [(R * math.cos(2 * math.pi * i / lados), R * math.sin(2 * math.pi * i / lados))
              for i in range(lados)]
    sup, inf = alto / 2, -alto / 2

    def plano(pts, uvs):
        n = _norm(_cruz(_sub(pts[1], pts[0]), _sub(pts[2], pts[0])))
        ids = [m.vertice(p, n, uv) for p, uv in zip(pts, uvs)]
        for k in range(1, len(ids) - 1):
            m.triangulo(ids[0], ids[k], ids[k + 1])

    for i in range(lados):
        (x0, y0), (x1, y1) = anillo[i], anillo[(i + 1) % lados]
        u0, u1 = i / lados, (i + 1) / lados
        # cara lateral (x, y es el plano del anillo; el eje del cristal es z)
        plano([(x0, y0, inf), (x1, y1, inf), (x1, y1, sup), (x0, y0, sup)],
              [(u0, 0.0), (u1, 0.0), (u1, 0.5), (u0, 0.5)])
        # pirámide superior e inferior
        plano([(x0, y0, sup), (x1, y1, sup), (0.0, 0.0, sup + punta)],
              [(u0, 0.5), (u1, 0.5), ((u0 + u1) / 2, 1.0)])
        plano([(x1, y1, inf), (x0, y0, inf), (0.0, 0.0, inf - punta)],
              [(u1, 0.5), (u0, 0.5), ((u0 + u1) / 2, 0.0)])
    # que el eje largo quede vertical (y) para girarlo sobre si mismo con spin
    m.p = [(p[0], p[2], -p[1]) for p in m.p]
    m.n = [(n[0], n[2], -n[1]) for n in m.n]
    m.orientar()
    return m


def _superformula(ang, mm, n1, n2, n3):
    t1 = abs(math.cos(mm * ang / 4)) ** n2
    t2 = abs(math.sin(mm * ang / 4)) ** n3
    return (t1 + t2) ** (-1.0 / n1)


def supershape():
    """Supershape de Gielis (flor/estrella tridimensional): producto de dos superformulas."""
    def f(u, v):
        th = (u - 0.5) * 2 * math.pi
        ph = (v - 0.5) * math.pi
        r1 = _superformula(th, 6, 1.0, 1.0, 1.0)
        r2 = _superformula(ph, 4, 1.4, 0.9, 1.2)
        return (r1 * math.cos(th) * r2 * math.cos(ph),
                r1 * math.sin(th) * r2 * math.cos(ph),
                r2 * math.sin(ph))
    m = superficie(f, 64, 32, escala_uv=(4.0, 2.0))
    m.normalizar()
    # eje de la figura vertical
    m.p = [(p[0], p[2], -p[1]) for p in m.p]
    m.n = [(n[0], n[2], -n[1]) for n in m.n]
    m.orientar()
    return m


def trefoil_knot():
    """Nudo de trebol: tubo de seccion circular siguiendo la curva con el marco de Frenet."""
    def curva(t):
        return (math.sin(t) + 2 * math.sin(2 * t), math.cos(t) - 2 * math.cos(2 * t), -math.sin(3 * t))

    nt, nc, radio = 150, 16, 0.55
    m = Malla()
    h = 1e-4
    for i in range(nt + 1):
        t = 2 * math.pi * i / nt
        c0, c1, c2 = curva(t - h), curva(t), curva(t + h)
        tang = _norm(_sub(c2, c0))
        acel = _sub(_sub(c2, (2 * c1[0], 2 * c1[1], 2 * c1[2])), (-c0[0], -c0[1], -c0[2]))
        nor = _sub(acel, tuple(_punto(acel, tang) * x for x in tang))
        nor = _norm(nor)
        bin_ = _cruz(tang, nor)
        for j in range(nc + 1):
            a = 2 * math.pi * j / nc
            d = (nor[0] * math.cos(a) + bin_[0] * math.sin(a),
                 nor[1] * math.cos(a) + bin_[1] * math.sin(a),
                 nor[2] * math.cos(a) + bin_[2] * math.sin(a))
            pos = (c1[0] + radio * d[0], c1[1] + radio * d[1], c1[2] + radio * d[2])
            m.vertice(pos, d, (i / nt * 12.0, j / nc * 1.0))
    for i in range(nt):
        for j in range(nc):
            a = i * (nc + 1) + j
            m.triangulo(a, a + 1, a + nc + 2)
            m.triangulo(a, a + nc + 2, a + nc + 1)
    m.normalizar()
    m.orientar()
    return m


def _ruido(x, y, semilla):
    """Ruido de valor suave, determinista (sin random ni numpy)."""
    def h(i, j):
        n = (i * 374761393 + j * 668265263 + semilla * 2147483647) & 0xFFFFFFFF
        n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
        return ((n ^ (n >> 16)) & 0xFFFF) / 65535.0
    xi, yi = math.floor(x), math.floor(y)
    fx, fy = x - xi, y - yi
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = h(xi, yi), h(xi + 1, yi)
    c, d = h(xi, yi + 1), h(xi + 1, yi + 1)
    return (a + (b - a) * sx) + ((c + (d - c) * sx) - (a + (b - a) * sx)) * sy


def terrain():
    """Relieve en forma de isla circular (rejilla cuadrada proyectada a disco), fBm de 4 octavas.
    Superficie abierta: el sombreado la trata de doble cara."""
    n = 48

    def altura(x, y):
        s, amp, fr = 0.0, 0.5, 1.6
        for o in range(4):
            s += amp * _ruido(x * fr + 7.3, y * fr - 3.1, o + 1)
            amp *= 0.5
            fr *= 2.0
        r = math.hypot(x, y)
        caida = 1.0 - min(1.0, r) ** 3                     # bordes bajos: silueta de isla
        return (s - 0.35) * 1.15 * (0.25 + 0.75 * caida)

    def punto(i, j):
        a, b = 2.0 * i / n - 1.0, 2.0 * j / n - 1.0
        x = a * math.sqrt(1.0 - b * b / 2.0)               # cuadrado -> disco
        y = b * math.sqrt(1.0 - a * a / 2.0)
        return (x, altura(x, y), y)

    m = Malla()
    e = 1.0 / n
    for j in range(n + 1):
        for i in range(n + 1):
            p = punto(i, j)
            dx = _sub(punto(min(i + 1, n), j), punto(max(i - 1, 0), j))
            dz = _sub(punto(i, min(j + 1, n)), punto(i, max(j - 1, 0)))
            nor = _norm(_cruz(dz, dx))
            if nor[1] < 0:
                nor = (-nor[0], -nor[1], -nor[2])
            m.vertice(p, nor, (i / n * 3.0, j / n * 3.0))
    for j in range(n):
        for i in range(n):
            a = j * (n + 1) + i
            m.triangulo(a, a + n + 1, a + n + 2)
            m.triangulo(a, a + n + 2, a + 1)
    m.normalizar()
    m.orientar(cerrada=False)
    return m


def doble_anillo():
    """
    Dos toros que se cruzan (uno horizontal, otro vertical) fusionados en una sola malla.
    Normales suaves calculadas analíticamente. <= 1400 triángulos.
    """
    R = 0.9      # radio mayor del toro
    r = 0.22     # radio del tubo
    nu = 24      # segmentos alrededor del toro
    nv = 12      # segmentos alrededor del tubo

    def toro_horizontal(u, v):
        a = u * 2.0 * math.pi
        b = v * 2.0 * math.pi
        cx = (R + r * math.cos(b)) * math.cos(a) - 0.27
        cy = (R + r * math.cos(b)) * math.sin(a)
        cz = r * math.sin(b)
        # normal analítica del toro
        nx = math.cos(b) * math.cos(a)
        ny = math.cos(b) * math.sin(a)
        nz = math.sin(b)
        return (cx, cy, cz), (nx, ny, nz)

    def toro_vertical(u, v):
        a = u * 2.0 * math.pi
        b = v * 2.0 * math.pi
        # toro en plano XZ (girado 90° respecto al horizontal)
        cx = (R + r * math.cos(b)) * math.cos(a) + 0.27
        cy = -r * math.sin(b)
        cz = (R + r * math.cos(b)) * math.sin(a)
        nx = math.cos(b) * math.cos(a)
        ny = -math.sin(b)
        nz = math.cos(b) * math.sin(a)
        return (cx, cy, cz), (nx, ny, nz)

    m = Malla()

    def anadir_toro(fn):
        idx = [[0] * nv for _ in range(nu)]
        for i in range(nu):
            u = i / nu
            for j in range(nv):
                v = j / nv
                p, n = fn(u, v)
                uv = (u, v)
                idx[i][j] = m.vertice(p, _norm(n), uv)
        for i in range(nu):
            i2 = (i + 1) % nu
            for j in range(nv):
                j2 = (j + 1) % nv
                a = idx[i][j]
                b = idx[i2][j]
                c = idx[i2][j2]
                d = idx[i][j2]
                m.quad(a, b, c, d)

    anadir_toro(toro_horizontal)
    anadir_toro(toro_vertical)

    m.normalizar()
    m.orientar()
    return m


def bipiramide():
    """Cristal hexagonal con doce caras planas."""
    m = Malla()
    base = [(math.cos(k * math.tau / 6), 0., -math.sin(k * math.tau / 6)) for k in range(6)]
    top, bottom = (0., 1.25, 0.), (0., -.84, 0.)
    for i, a in enumerate(base):
        b = base[(i + 1) % len(base)]
        for x, y, tip in ((a, b, top), (b, a, bottom)):
            normal = _norm(_cruz(_sub(y, x), _sub(tip, x)))
            m.triangulo(m.vertice(x, normal, (0., 0.)), m.vertice(y, normal, (1., 0.)),
                        m.vertice(tip, normal, (.5, 1.)))
    m.orientar()
    return m


MODELOS = {
    "bipiramide": bipiramide,
    "doble_anillo": doble_anillo,
    "beveled_cube": beveled_cube,
    "icosphere": icosphere,
    "prism": prism,
    "supershape": supershape,
    "terrain": terrain,
    "torus": torus,
    "trefoil_knot": trefoil_knot,
}


def generar(destino=DESTINO, escribir=True):
    """Genera todos los modelos; devuelve {nombre: (vertices, triangulos)}."""
    resumen = {}
    for nombre, fabrica in MODELOS.items():
        m = fabrica()
        m.normalizar()
        if escribir:
            m.escribir(os.path.join(destino, nombre + ".obj"), nombre)
        resumen[nombre] = (len(m.p), len(m.tri))
    return resumen


if __name__ == "__main__":
    solo_lista = "--lista" in sys.argv
    for nombre, (nv, nt) in generar(escribir=not solo_lista).items():
        print("%-14s %5d vertices %5d triangulos" % (nombre, nv, nt))
    if not solo_lista:
        print("escritos en", DESTINO)
