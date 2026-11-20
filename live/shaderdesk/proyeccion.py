"""Proyeccion y warp bicubico usando solo la biblioteca estandar."""

import math

IDENTIDAD = [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
WARP_MIN = 3
WARP_MAX = 9
WARP_ITERACIONES = 2
WARP_LUT_W = 64       # resolucion de la LUT con la inversa de la malla (warplut_*.py)
WARP_LUT_H = 36


def cuadrilatero(corners, keystone=0.0):
    """Construye el cuadrilatero TL,TR,BR,BL sumando desplazamientos y keystone."""
    c0x, c0y = corners[0]
    c1x, c1y = corners[1]
    c2x, c2y = corners[2]
    c3x, c3y = corners[3]
    tl = (0.0 + c0x, 0.0 + c0y)
    tr = (1.0 + c1x, 0.0 + c1y)
    br = (1.0 + c2x, 1.0 + c2y)
    bl = (0.0 + c3x, 1.0 + c3y)
    if keystone > 0.0:
        tl = (tl[0] + keystone / 2.0, tl[1])
        tr = (tr[0] - keystone / 2.0, tr[1])
    elif keystone < 0.0:
        k = -keystone
        bl = (bl[0] + k / 2.0, bl[1])
        br = (br[0] - k / 2.0, br[1])
    return [tl, tr, br, bl]


def es_valido(quad):
    """Cuadrilatero estricto, convexo y con orientacion TL,TR,BR,BL."""
    if len(quad) != 4:
        return False
    pts = []
    for p in quad:
        if len(p) != 2:
            return False
        x, y = p
        if not (isinstance(x, (int, float)) and isinstance(y, (int, float))):
            return False
        if not math.isfinite(x) or not math.isfinite(y):
            return False
        pts.append((float(x), float(y)))
    for i in range(4):
        a = pts[i]
        b = pts[(i + 1) % 4]
        c = pts[(i + 2) % 4]
        v1x, v1y = b[0] - a[0], b[1] - a[1]
        v2x, v2y = c[0] - b[0], c[1] - b[1]
        cross = v1x * v2y - v1y * v2x
        if cross <= 1e-9:
            return False
    return True


def homografia(quad):
    """Homografia cuadrado unidad -> quad (Heckbert)."""
    x0, y0 = quad[0]
    x1, y1 = quad[1]
    x2, y2 = quad[2]
    x3, y3 = quad[3]

    dx1 = x1 - x2
    dx2 = x3 - x2
    dy1 = y1 - y2
    dy2 = y3 - y2
    sx = x0 - x1 + x2 - x3
    sy = y0 - y1 + y2 - y3

    den = dx1 * dy2 - dx2 * dy1
    if abs(den) < 1e-15:
        return [row[:] for row in IDENTIDAD]

    g = (sx * dy2 - dx2 * sy) / den
    h = (dx1 * sy - sx * dy1) / den

    a = x1 - x0 + g * x1
    b = x3 - x0 + h * x3
    c = x0
    d = y1 - y0 + g * y1
    e = y3 - y0 + h * y3
    f = y0

    m = [[a, b, c], [d, e, f], [g, h, 1.0]]
    if abs(m[2][2]) > 1e-15:
        z = m[2][2]
        m = [[m[i][j] / z for j in range(3)] for i in range(3)]
    return m


def invertir(m):
    """Inversa por adjunta, normalizada con m[2][2]=1."""
    a, b, c = m[0]
    d, e, f = m[1]
    g, h, i = m[2]

    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-12:
        return None

    inv = [
        [(e * i - f * h) / det, (c * h - b * i) / det, (b * f - c * e) / det],
        [(f * g - d * i) / det, (a * i - c * g) / det, (c * d - a * f) / det],
        [(d * h - e * g) / det, (b * g - a * h) / det, (a * e - b * d) / det],
    ]
    z = inv[2][2]
    if abs(z) < 1e-12:
        return None
    inv = [[inv[r][col] / z for col in range(3)] for r in range(3)]
    return inv


def aplicar(m, x, y):
    """Aplica la homografia con division proyectiva."""
    w = m[2][0] * x + m[2][1] * y + m[2][2]
    if abs(w) < 1e-15:
        return (0.0, 0.0)
    nx = (m[0][0] * x + m[0][1] * y + m[0][2]) / w
    ny = (m[1][0] * x + m[1][1] * y + m[1][2]) / w
    return (nx, ny)


def homografia_inversa(corners, keystone=0.0):
    """Pantalla -> contenido. Identidad si neutro o invalido."""
    if keystone == 0.0 and all(c[0] == 0.0 and c[1] == 0.0 for c in corners):
        return [row[:] for row in IDENTIDAD]
    quad = cuadrilatero(corners, keystone)
    if not es_valido(quad):
        return [row[:] for row in IDENTIDAD]
    h = homografia(quad)
    inv = invertir(h)
    if inv is None:
        return [row[:] for row in IDENTIDAD]
    return inv


def nodos_neutros(cols, rows):
    """Malla de desplazamientos nulos."""
    return [[0.0, 0.0] for _ in range(cols * rows)]


def _catmull_rom(p0, p1, p2, p3, t):
    return 0.5 * (
        2.0 * p1
        + (-p0 + p2) * t
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t * t * t
    )


def _interp_1d(cols, rows, puntos, u, v):
    """Interpolacion tensorial Catmull-Rom uniforme."""
    if cols == 1:
        iu = 0
        tu = 0.0
    else:
        u = max(0.0, min(1.0, u))
        if u >= 1.0:
            iu = cols - 2
            tu = 1.0
        else:
            pos = u * (cols - 1)
            iu = int(math.floor(pos))
            if iu > cols - 2:
                iu = cols - 2
            tu = pos - iu

    if rows == 1:
        jv = 0
        tv = 0.0
    else:
        v = max(0.0, min(1.0, v))
        if v >= 1.0:
            jv = rows - 2
            tv = 1.0
        else:
            pos = v * (rows - 1)
            jv = int(math.floor(pos))
            if jv > rows - 2:
                jv = rows - 2
            tv = pos - jv

    def get(i, j):
        i = max(0, min(cols - 1, i))
        j = max(0, min(rows - 1, j))
        return puntos[j * cols + i]

    def interp_u(j):
        p0 = get(iu - 1, j)[0]
        p1 = get(iu, j)[0]
        p2 = get(iu + 1, j)[0]
        p3 = get(iu + 2, j)[0]
        return _catmull_rom(p0, p1, p2, p3, tu)

    def interp_v(j):
        p0 = get(iu - 1, j)[1]
        p1 = get(iu, j)[1]
        p2 = get(iu + 1, j)[1]
        p3 = get(iu + 2, j)[1]
        return _catmull_rom(p0, p1, p2, p3, tu)

    # Interpolar en u para cada fila jv-1..jv+2, luego en v
    vals_x = [interp_u(j) for j in (jv - 1, jv, jv + 1, jv + 2)]
    vals_y = [interp_v(j) for j in (jv - 1, jv, jv + 1, jv + 2)]
    dx = _catmull_rom(vals_x[0], vals_x[1], vals_x[2], vals_x[3], tv)
    dy = _catmull_rom(vals_y[0], vals_y[1], vals_y[2], vals_y[3], tv)
    return dx, dy


def warp_desplazamiento(cols, rows, puntos, u, v):
    """Desplazamiento bicubico Catmull-Rom en (u,v)."""
    if all(p[0] == 0.0 and p[1] == 0.0 for p in puntos):
        return (0.0, 0.0)
    return _interp_1d(cols, rows, puntos, u, v)


def warp_inverso(cols, rows, puntos, x, y, iteraciones=WARP_ITERACIONES):
    """Punto fijo: u = (x,y) - warp_desplazamiento(u)."""
    u = (x, y)
    for _ in range(iteraciones):
        dx, dy = warp_desplazamiento(cols, rows, puntos, u[0], u[1])
        u = (x - dx, y - dy)
    return u


def warp_activo(warp):
    """True si hay algun desplazamiento no nulo."""
    if warp is None:
        return False
    pts = warp.get("points")
    if not pts:
        return False
    for p in pts:
        if p[0] != 0.0 or p[1] != 0.0:
            return True
    return False


def aplanar_warp(warp):
    """Lista plana de floats (dx,dy por nodo, fila-mayor), rellena con ceros."""
    total = WARP_MAX * WARP_MAX * 2
    plano = [0.0] * total
    if warp is None:
        return plano
    cols = warp["cols"]
    rows = warp["rows"]
    pts = warp["points"]
    for j in range(rows):
        for i in range(cols):
            k = j * cols + i
            idx = 2 * k
            if idx + 1 < total:
                plano[idx] = float(pts[k][0])
                plano[idx + 1] = float(pts[k][1])
    return plano


def validar_warp(raw, indice):
    """Valida y copia un warp; ValueError en ingles si es invalido."""
    if raw is None:
        return None
    if not isinstance(raw, dict):
        raise ValueError("output %d warp must be a dict" % indice)
    if set(raw.keys()) != {"cols", "rows", "points"}:
        raise ValueError("output %d warp must have keys cols, rows, points" % indice)

    cols = raw["cols"]
    rows = raw["rows"]
    if isinstance(cols, bool) or not isinstance(cols, int):
        raise ValueError("output %d warp cols must be an int" % indice)
    if isinstance(rows, bool) or not isinstance(rows, int):
        raise ValueError("output %d warp rows must be an int" % indice)
    if cols < WARP_MIN or cols > WARP_MAX:
        raise ValueError("output %d warp cols out of range" % indice)
    if rows < WARP_MIN or rows > WARP_MAX:
        raise ValueError("output %d warp rows out of range" % indice)

    points = raw["points"]
    if not isinstance(points, list):
        raise ValueError("output %d warp points must be a list" % indice)
    if len(points) != cols * rows:
        raise ValueError("output %d warp points must have cols*rows entries" % indice)

    copia = []
    for p in points:
        if not isinstance(p, list) or len(p) != 2:
            raise ValueError("output %d warp points must be [dx,dy] pairs" % indice)
        dx, dy = p
        for val in (dx, dy):
            if isinstance(val, bool) or not isinstance(val, (int, float)):
                raise ValueError("output %d warp values must be real numbers" % indice)
            if not math.isfinite(val):
                raise ValueError("output %d warp values must be finite" % indice)
            if abs(val) > 0.5:
                raise ValueError("output %d warp values out of range" % indice)
        copia.append([float(dx), float(dy)])

    return {"cols": cols, "rows": rows, "points": copia}
