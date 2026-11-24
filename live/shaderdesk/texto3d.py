"""3D extruded text from glyph contours (stdlib + DatosMalla only).

API:
    area_con_signo(outline) -> float
    triangular(outlines) -> (points, triangles)     even/odd by nesting; ears + bridges
    Source(data) / Source.load(path=None)           glyphs with outlines and advances (assets/fonts/glyphs.json)
    text_mesh(text, source, depth=0.25, height=1.0, max_characters=24) -> DatosMalla | None
    CacheLRU(capacity, on_evict=None)

Glyphs are triangulated once per font (Source.triangulation) and the extruded mesh is assembled with
front/back faces and walls derived from the triangulation border, making it watertight by construction.
"""
import json
import math
import os

from decks_object import DatosMalla


# ---------------------------------------------------------------------------
# Triangulation of polygons with holes (ears + bridges). Free orientation in the input.
# ---------------------------------------------------------------------------
def area_con_signo(contorno):
    """Signed area (area formula): >0 if the contour goes counterclockwise."""
    n = len(contorno)
    if n < 3:
        return 0.0
    s = 0.0
    x0, y0 = contorno[-1][0], contorno[-1][1]
    for p in contorno:
        s += x0 * p[1] - p[0] * y0
        x0, y0 = p[0], p[1]
    return 0.5 * s


def _limpiar_contorno(c):
    """Removes duplicate points and the duplicated closure; None if it becomes degenerate (<3 points or area ~ 0)."""
    pts = []
    for p in c:
        q = (float(p[0]), float(p[1]))
        if not pts or q != pts[-1]:
            pts.append(q)
    while len(pts) > 1 and pts[0] == pts[-1]:
        pts.pop()
    if len(pts) < 3:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    ext = max(max(xs) - min(xs), max(ys) - min(ys))
    if abs(area_con_signo(pts)) <= 1e-9 * ext * ext:
        return None
    return pts


def _punto_en_poligono(px, py, poli):
    """Even-odd (ray towards +x). Border points may fall on either side."""
    dentro = False
    xj, yj = poli[-1]
    for xi, yi in poli:
        if (yi > py) != (yj > py) and px < (xj - xi) * (py - yi) / (yj - yi) + xi:
            dentro = not dentro
        xj, yj = xi, yi
    return dentro


def _cruz(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


def _cruzan(a, b, c, d):
    """Proper (strict) intersection of segments ab and cd."""
    d1 = _cruz(c[0], c[1], d[0], d[1], a[0], a[1])
    d2 = _cruz(c[0], c[1], d[0], d[1], b[0], b[1])
    d3 = _cruz(a[0], a[1], b[0], b[1], c[0], c[1])
    d4 = _cruz(a[0], a[1], b[0], b[1], d[0], d[1])
    return ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 != 0 and d2 != 0 and d3 != 0 and d4 != 0


def _distancia_a_segmento2(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0.0 if l2 == 0 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    ex, ey = a[0] + t * dx - p[0], a[1] + t * dy - p[1]
    return ex * ex + ey * ey


def _puente_visible(pts, h, anillo, huecos_idx, v_candidatos, ext2):
    """First vertex of `v_candidatos` (ordered by proximity) visible from vertex h."""
    hp = pts[h]
    aristas = []
    for ring in [anillo] + huecos_idx:
        n = len(ring)
        for i in range(n):
            aristas.append((ring[i], ring[(i + 1) % n]))
    for v in v_candidatos:
        vp = pts[v]
        ok = True
        for a, b in aristas:
            if a in (h, v) or b in (h, v):
                continue
            if _cruzan(hp, vp, pts[a], pts[b]):
                ok = False
                break
        if not ok:
            continue
        # no other vertex on the segment (would avoid degenerate bridges)
        for ring in [anillo] + huecos_idx:
            for w in ring:
                if w in (h, v) or pts[w] == hp or pts[w] == vp:
                    continue
                if _distancia_a_segmento2(pts[w], hp, vp) <= 1e-18 * ext2:
                    ok = False
                    break
            if not ok:
                break
        if not ok:
            continue
        mx, my = (hp[0] + vp[0]) * 0.5, (hp[1] + vp[1]) * 0.5
        if not _punto_en_poligono(mx, my, [pts[i] for i in anillo]):
            continue
        if any(_punto_en_poligono(mx, my, [pts[i] for i in hu]) for hu in huecos_idx):
            continue
        return v
    return None


def _unir_agujeros(pts, exterior, huecos):
    """Connects each hole (indices to pts, clockwise) to the outside (counterclockwise) with a bridge."""
    ext2 = 1.0
    xs = [pts[i][0] for i in exterior]
    ys = [pts[i][1] for i in exterior]
    ext2 = max(max(xs) - min(xs), max(ys) - min(ys)) ** 2 or 1.0
    anillo = list(exterior)
    pendientes = sorted(huecos, key=lambda hu: max(pts[i][0] for i in hu), reverse=True)
    while pendientes:
        hu = pendientes.pop(0)
        k = max(range(len(hu)), key=lambda i: (pts[hu[i]][0], -pts[hu[i]][1]))
        h = hu[k]
        cuentas = {}
        for i in anillo:
            cuentas[pts[i]] = cuentas.get(pts[i], 0) + 1
        cands = [i for i in dict.fromkeys(anillo) if cuentas[pts[i]] == 1]
        hx, hy = pts[h]
        cands.sort(key=lambda i: (pts[i][0] - hx) ** 2 + (pts[i][1] - hy) ** 2)
        otros = [hu] + pendientes
        v = _puente_visible(pts, h, anillo, otros, cands, ext2)
        if v is None:                       # without a valid bridge: the hole is omitted (shouldn't happen)
            continue
        iv = anillo.index(v)
        giro = hu[k:] + hu[:k] + [h]
        anillo = anillo[:iv + 1] + giro + [v] + anillo[iv + 1:]
    return anillo


def _orejas(pts, poli):
    """Ear clipping on a simple polygon (indices to pts, counter-clockwise; may have repeated vertices)."""
    tris = []
    poli = list(poli)
    xs = [pts[i][0] for i in poli]
    ys = [pts[i][1] for i in poli]
    ext = max(max(xs) - min(xs), max(ys) - min(ys)) or 1.0
    eps = 1e-12 * ext * ext

    def es_oreja(i, estricta):
        n = len(poli)
        a, b, c = poli[i - 1], poli[i], poli[(i + 1) % n]
        pa, pb, pc = pts[a], pts[b], pts[c]
        cr = _cruz(pa[0], pa[1], pb[0], pb[1], pc[0], pc[1])
        if cr < (eps if estricta else 0.0) or (cr == 0 and estricta):
            return False
        for j in range(n):
            q = poli[j]
            pq = pts[q]
            if pq == pa or pq == pb or pq == pc:
                continue
            if (_cruz(pa[0], pa[1], pb[0], pb[1], pq[0], pq[1]) >= 0 and
                    _cruz(pb[0], pb[1], pc[0], pc[1], pq[0], pq[1]) >= 0 and
                    _cruz(pc[0], pc[1], pa[0], pa[1], pq[0], pq[1]) >= 0):
                return False
        return True

    estricta = True
    while len(poli) > 3:
        n = len(poli)
        for i in range(n):
            if es_oreja(i, estricta):
                tris.append((poli[i - 1], poli[i], poli[(i + 1) % n]))
                del poli[i]
                estricta = True
                break
        else:
            if estricta:
                estricta = False            # allows degenerate ears (colinear points)
                continue
            # numerical deadlock: cuts the most convex vertex to ensure termination
            mejor = max(range(n), key=lambda i: _cruz(*pts[poli[i - 1]], *pts[poli[i]], *pts[poli[(i + 1) % n]]))
            tris.append((poli[mejor - 1], poli[mejor], poli[(mejor + 1) % n]))
            del poli[mejor]
            estricta = True
    if len(poli) == 3:
        a, b, c = (pts[i] for i in poli)
        if _cruz(a[0], a[1], b[0], b[1], c[0], c[1]) >= 0:
            tris.append(tuple(poli))
        else:
            tris.append((poli[0], poli[2], poli[1]))
    return tris


def triangular(contornos):
    """(points, triangles) of a set of closed contours. Even = solid, odd = hole
    (by nesting); free orientation. Counterclockwise triangles that index `puntos`."""
    limpios = [c for c in (_limpiar_contorno(c) for c in contornos) if c is not None]
    puntos, tris = [], []
    if not limpios:
        return puntos, tris
    n = len(limpios)
    abs_area = [abs(area_con_signo(c)) for c in limpios]
    padres = []                              # index of the smallest container
    profundidad = []
    for i, c in enumerate(limpios):
        cont = [j for j in range(n) if j != i and _punto_en_poligono(c[0][0], c[0][1], limpios[j])
                and abs_area[j] > abs_area[i]]
        profundidad.append(len(cont))
        padres.append(min(cont, key=lambda j: abs_area[j]) if cont else None)
    base = []
    for c in limpios:
        base.append(len(puntos))
        puntos.extend(c)
    for i, c in enumerate(limpios):
        if profundidad[i] % 2:
            continue
        ext = list(range(base[i], base[i] + len(c)))
        if area_con_signo(c) < 0:
            ext.reverse()
        huecos = []
        for j, cj in enumerate(limpios):
            if profundidad[j] % 2 and padres[j] == i:
                hu = list(range(base[j], base[j] + len(cj)))
                if area_con_signo(cj) > 0:
                    hu.reverse()
                huecos.append(hu)
        poli = _unir_agujeros(puntos, ext, huecos) if huecos else ext
        tris.extend(_orejas(puntos, poli))
    return puntos, tris


# ---------------------------------------------------------------------------
# Source
# ---------------------------------------------------------------------------
class Fuente:
    """Source of glyphs with outlines and advances."""

    def __init__(self, datos):
        if not isinstance(datos, dict):
            raise ValueError("data must be a dict")
        if "unidades" not in datos or "altura_mayuscula" not in datos or "glifos" not in datos:
            raise ValueError("missing keys: unidades, altura_mayuscula, glifos")
        if not isinstance(datos["unidades"], int) or datos["unidades"] <= 0:
            raise ValueError("units must be a positive integer")
        if not isinstance(datos["altura_mayuscula"], int) or datos["altura_mayuscula"] <= 0:
            raise ValueError("altura_mayuscula must be a positive integer")
        if not isinstance(datos["glifos"], dict):
            raise ValueError("glyphs must be a dict")

        self.unidades = datos["unidades"]
        self.altura_mayuscula = datos["altura_mayuscula"]
        self.glifos = {}

        for car, g in datos["glifos"].items():
            if not isinstance(car, str) or len(car) != 1:
                raise ValueError("glyph key must be a character")
            if not isinstance(g, dict):
                raise ValueError("glyph must be a dict")
            if "avance" not in g or "contornos" not in g:
                raise ValueError("glyph must have advance and contours")
            if not isinstance(g["avance"], int) or g["avance"] < 0:
                raise ValueError("advance must be a non-negative integer")
            if not isinstance(g["contornos"], list):
                raise ValueError("contours must be a list")
            conts = []
            for c in g["contornos"]:
                if not isinstance(c, list):
                    raise ValueError("each outline must be a list")
                pts = []
                for p in c:
                    if not isinstance(p, (list, tuple)) or len(p) != 2:
                        raise ValueError("point must be [x, y]")
                    if not isinstance(p[0], (int, float)) or not isinstance(p[1], (int, float)):
                        raise ValueError("coordinates must be numbers")
                    pts.append((float(p[0]), float(p[1])))
                conts.append(pts)
            self.glifos[car] = {"avance": g["avance"], "contornos": conts}

        # Triangulation cache per glyph.
        self._cache_tri = {}

    @classmethod
    def cargar(cls, ruta=None):
        """Load the font from assets/fonts/glyphs.json (relative to the module)."""
        if ruta is None:
            base = os.path.dirname(os.path.abspath(__file__))
            ruta = os.path.join(base, "assets", "fonts", "glyphs.json")
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return cls(datos)

    def triangulacion(self, car):
        """Returns (points, triangles) for the glyph, cached."""
        if car in self._cache_tri:
            return self._cache_tri[car]
        g = self.glifos.get(car)
        if g is None:
            res = ([], [])
        else:
            res = triangular(g["contornos"])
        self._cache_tri[car] = res
        return res


# ---------------------------------------------------------------------------
# Extruded text mesh
# ---------------------------------------------------------------------------
COS_SUAVIZADO = math.cos(math.radians(40.0))      # wall edges with less than 40 degrees are smoothed


def _borde_de_glifo(tris):
    """Directed edges (a, b) of the front face border (interior to the left).
    Internal edges appear in both directions and cancel each other."""
    dirigidas = set()
    for a, b, c in tris:
        for e in ((a, b), (b, c), (c, a)):
            dirigidas.add(e)
    return sorted(e for e in dirigidas if (e[1], e[0]) not in dirigidas)


def _normal_arista(p, q):
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = math.hypot(dx, dy)
    return (dy / n, -dx / n) if n > 0 else (0.0, 0.0)


def malla_texto(texto, fuente, profundidad=0.25, altura=1.0, max_caracteres=24):
    """Extruded text (see module specification). MeshData or None if there is no geometry."""
    for valor in (profundidad, altura):
        if not isinstance(valor, (int, float)) or isinstance(valor, bool) or not valor > 0 or math.isinf(valor):
            raise ValueError("depth and height must be numbers > 0")
    if not isinstance(max_caracteres, int) or isinstance(max_caracteres, bool) or max_caracteres <= 0:
        raise ValueError("max_caracteres must be an integer > 0")
    if not isinstance(texto, str):
        return None
    esc = float(altura) / fuente.altura_mayuscula
    h = profundidad * 0.5
    espacio = fuente.glifos.get(" ")
    avance_espacio = espacio["avance"] if espacio else int(fuente.unidades * 0.3)

    colocados = []                  # (puntos, tris, borde, desplazamiento_x)
    pluma = 0
    for car in texto[:max_caracteres]:
        g = fuente.glifos.get(car) if car not in "\n\t\r" else None
        if g is None:
            pluma += avance_espacio
            continue
        puntos, tris = fuente.triangulacion(car)
        if tris:
            colocados.append((puntos, tris, _borde_de_glifo(tris), pluma))
        pluma += g["avance"]
    if not colocados:
        return None

    xs = [p[0] + dx for puntos, _, _, dx in colocados for p in puntos]
    ys = [p[1] for puntos, _, _, _ in colocados for p in puntos]
    x0, x1, y0, y1 = min(xs), max(xs), min(ys), max(ys)
    cx, cy = (x0 + x1) * 0.5, (y0 + y1) * 0.5
    ancho, alto = (x1 - x0) or 1.0, (y1 - y0) or 1.0

    pos, nor, uvs, idx = [], [], [], []

    def vertice(x, y, z, n):
        pos.extend((x, y, z))
        nor.extend(n)
        uvs.extend(((x / esc + cx - x0) / ancho, (y / esc + cy - y0) / alto))
        return len(pos) // 3 - 1

    for puntos, tris, borde, dx in colocados:
        mundo = [((p[0] + dx - cx) * esc, (p[1] - cy) * esc) for p in puntos]
        # front face (+z) and back face (-z, with the order reversed)
        frente = [vertice(x, y, h, (0.0, 0.0, 1.0)) for x, y in mundo]
        atras = [vertice(x, y, -h, (0.0, 0.0, -1.0)) for x, y in mundo]
        for a, b, c in tris:
            idx.extend((frente[a], frente[b], frente[c]))
            idx.extend((atras[a], atras[c], atras[b]))
        # walls: normal = right of the edge (the fill is on the left). Smooth between edges
        # contiguous almost aligned (curves) and leaves sharp at the corners.
        entra, sale = {}, {}
        for a, b in borde:
            entra.setdefault(b, []).append(a)
            sale.setdefault(a, []).append(b)
        for a, b in borde:
            na = _normal_arista(mundo[a], mundo[b])
            normales_extremo = []
            for v, vecino, antes in ((a, entra.get(a, []), True), (b, sale.get(b, []), False)):
                n = na
                if len(vecino) == 1:
                    otro = _normal_arista(mundo[vecino[0]], mundo[a]) if antes else _normal_arista(mundo[b], mundo[vecino[0]])
                    if na[0] * otro[0] + na[1] * otro[1] > COS_SUAVIZADO:
                        sx, sy = na[0] + otro[0], na[1] + otro[1]
                        l = math.hypot(sx, sy)
                        if l > 1e-9:
                            n = (sx / l, sy / l)
                normales_extremo.append((n[0], n[1], 0.0))
            (ax, ay), (bx, by) = mundo[a], mundo[b]
            va_f = vertice(ax, ay, h, normales_extremo[0])
            va_b = vertice(ax, ay, -h, normales_extremo[0])
            vb_b = vertice(bx, by, -h, normales_extremo[1])
            vb_f = vertice(bx, by, h, normales_extremo[1])
            idx.extend((va_f, va_b, vb_b, va_f, vb_b, vb_f))
    return DatosMalla(pos, nor, uvs, idx, nombre="texto")


# ---------------------------------------------------------------------------
# CacheLRU
# ---------------------------------------------------------------------------
class CacheLRU:
    """Simple LRU cache with limited capacity."""

    def __init__(self, capacidad, al_expulsar=None):
        if not isinstance(capacidad, int) or capacidad <= 0:
            raise ValueError("capacity must be a positive integer")
        self.capacidad = capacidad
        self.al_expulsar = al_expulsar
        self._datos = {}
        self._orden = []

    def obtener(self, clave, fabrica):
        """Returns the cached value or manufactures it if it does not exist."""
        if clave in self._datos:
            self._orden.remove(clave)
            self._orden.append(clave)
            return self._datos[clave]
        valor = fabrica()
        self._datos[clave] = valor
        self._orden.append(clave)
        if len(self._datos) > self.capacidad:
            expulsada = self._orden.pop(0)
            valor_expulsado = self._datos.pop(expulsada)
            if self.al_expulsar is not None:
                self.al_expulsar(valor_expulsado)
        return valor

    def vaciar(self):
        """Empties the cache, warning about each evicted value."""
        if self.al_expulsar is not None:
            for v in self._datos.values():
                self.al_expulsar(v)
        self._datos.clear()
        self._orden.clear()

    def __len__(self):
        return len(self._datos)

    def __contains__(self, clave):
        return clave in self._datos
