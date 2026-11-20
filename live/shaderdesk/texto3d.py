"""Texto 3D extruido a partir de contornos de glifos (solo stdlib + DatosMalla).

API:
    area_con_signo(contorno) -> float
    triangular(contornos) -> (puntos, triangulos)     par/impar por anidamiento; orejas + puentes
    Fuente(datos) / Fuente.cargar(ruta=None)           glifos con contornos y avances (assets/fonts/glyphs.json)
    malla_texto(texto, fuente, profundidad=0.25, altura=1.0, max_caracteres=24) -> DatosMalla | None
    CacheLRU(capacidad, al_expulsar=None)

Los glifos se triangulan una vez por fuente (Fuente.triangulacion) y la malla extruida se arma con caras
frontal/trasera y paredes derivadas del borde de la triangulacion, de modo que es estanca por construccion.
"""
import json
import math
import os

from decks_object import DatosMalla


# ---------------------------------------------------------------------------
# Triangulacion de poligonos con agujeros (orejas + puentes). Orientacion libre en la entrada.
# ---------------------------------------------------------------------------
def area_con_signo(contorno):
    """Area con signo (formula del area): >0 si el contorno va en sentido antihorario."""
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
    """Quita puntos repetidos y el cierre duplicado; None si queda degenerado (<3 puntos o area ~ 0)."""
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
    """Par-impar (rayo hacia +x). Los puntos del borde pueden caer a cualquier lado."""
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
    """Cruce propio (estricto) de los segmentos ab y cd."""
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
    """Primer vertice de `v_candidatos` (ordenados por cercania) visible desde el vertice h."""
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
        # ningun otro vertice sobre el segmento (evitaria puentes degenerados)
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
    """Une cada agujero (indices a pts, horario) al exterior (antihorario) con un puente."""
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
        if v is None:                       # sin puente valido: se omite el agujero (no deberia pasar)
            continue
        iv = anillo.index(v)
        giro = hu[k:] + hu[:k] + [h]
        anillo = anillo[:iv + 1] + giro + [v] + anillo[iv + 1:]
    return anillo


def _orejas(pts, poli):
    """Ear clipping sobre un poligono simple (indices a pts, antihorario; puede tener vertices repetidos)."""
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
                estricta = False            # permite orejas degeneradas (puntos colineales)
                continue
            # atasco numerico: recorta el vertice mas convexo para garantizar terminacion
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
    """(puntos, triangulos) de un conjunto de contornos cerrados. Par = solido, impar = agujero
    (por anidamiento); orientacion libre. Triangulos antihorarios que indexan `puntos`."""
    limpios = [c for c in (_limpiar_contorno(c) for c in contornos) if c is not None]
    puntos, tris = [], []
    if not limpios:
        return puntos, tris
    n = len(limpios)
    abs_area = [abs(area_con_signo(c)) for c in limpios]
    padres = []                              # indice del contenedor mas pequeno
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
# Fuente
# ---------------------------------------------------------------------------
class Fuente:
    """Fuente de glifos con contornos y avances."""

    def __init__(self, datos):
        if not isinstance(datos, dict):
            raise ValueError("datos debe ser un dict")
        if "unidades" not in datos or "altura_mayuscula" not in datos or "glifos" not in datos:
            raise ValueError("faltan claves: unidades, altura_mayuscula, glifos")
        if not isinstance(datos["unidades"], int) or datos["unidades"] <= 0:
            raise ValueError("unidades debe ser un entero positivo")
        if not isinstance(datos["altura_mayuscula"], int) or datos["altura_mayuscula"] <= 0:
            raise ValueError("altura_mayuscula debe ser un entero positivo")
        if not isinstance(datos["glifos"], dict):
            raise ValueError("glifos debe ser un dict")

        self.unidades = datos["unidades"]
        self.altura_mayuscula = datos["altura_mayuscula"]
        self.glifos = {}

        for car, g in datos["glifos"].items():
            if not isinstance(car, str) or len(car) != 1:
                raise ValueError("clave de glifo debe ser un carácter")
            if not isinstance(g, dict):
                raise ValueError("glifo debe ser un dict")
            if "avance" not in g or "contornos" not in g:
                raise ValueError("glifo debe tener avance y contornos")
            if not isinstance(g["avance"], int) or g["avance"] < 0:
                raise ValueError("avance debe ser un entero no negativo")
            if not isinstance(g["contornos"], list):
                raise ValueError("contornos debe ser una lista")
            conts = []
            for c in g["contornos"]:
                if not isinstance(c, list):
                    raise ValueError("cada contorno debe ser una lista")
                pts = []
                for p in c:
                    if not isinstance(p, (list, tuple)) or len(p) != 2:
                        raise ValueError("punto debe ser [x, y]")
                    if not isinstance(p[0], (int, float)) or not isinstance(p[1], (int, float)):
                        raise ValueError("coordenadas deben ser números")
                    pts.append((float(p[0]), float(p[1])))
                conts.append(pts)
            self.glifos[car] = {"avance": g["avance"], "contornos": conts}

        # Caché de triangulación por glifo.
        self._cache_tri = {}

    @classmethod
    def cargar(cls, ruta=None):
        """Carga la fuente desde assets/fonts/glyphs.json (relativo al módulo)."""
        if ruta is None:
            base = os.path.dirname(os.path.abspath(__file__))
            ruta = os.path.join(base, "assets", "fonts", "glyphs.json")
        with open(ruta, "r", encoding="utf-8") as f:
            datos = json.load(f)
        return cls(datos)

    def triangulacion(self, car):
        """Devuelve (puntos, triangulos) para el glifo, cacheado."""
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
# Malla de texto extruido
# ---------------------------------------------------------------------------
COS_SUAVIZADO = math.cos(math.radians(40.0))      # aristas de pared con menos de 40 grados se suavizan


def _borde_de_glifo(tris):
    """Aristas dirigidas (a, b) del borde de la cara frontal (interior a la izquierda).
    Las aristas internas aparecen en los dos sentidos y se cancelan."""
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
    """Texto extruido (ver especificacion del modulo). DatosMalla o None si no hay geometria."""
    for valor in (profundidad, altura):
        if not isinstance(valor, (int, float)) or isinstance(valor, bool) or not valor > 0 or math.isinf(valor):
            raise ValueError("profundidad y altura deben ser numeros > 0")
    if not isinstance(max_caracteres, int) or isinstance(max_caracteres, bool) or max_caracteres <= 0:
        raise ValueError("max_caracteres debe ser un entero > 0")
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
        # caras frontal (+z) y trasera (-z, con el orden invertido)
        frente = [vertice(x, y, h, (0.0, 0.0, 1.0)) for x, y in mundo]
        atras = [vertice(x, y, -h, (0.0, 0.0, -1.0)) for x, y in mundo]
        for a, b, c in tris:
            idx.extend((frente[a], frente[b], frente[c]))
            idx.extend((atras[a], atras[c], atras[b]))
        # paredes: normal = derecha de la arista (el relleno queda a la izquierda). Se suaviza entre aristas
        # contiguas casi alineadas (curvas) y se deja afilada en las esquinas.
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
    """Caché LRU simple con capacidad limitada."""

    def __init__(self, capacidad, al_expulsar=None):
        if not isinstance(capacidad, int) or capacidad <= 0:
            raise ValueError("capacidad debe ser un entero positivo")
        self.capacidad = capacidad
        self.al_expulsar = al_expulsar
        self._datos = {}
        self._orden = []

    def obtener(self, clave, fabrica):
        """Devuelve el valor cacheado o lo fabrica si no existe."""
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
        """Vacía la caché, avisando de cada valor expulsado."""
        if self.al_expulsar is not None:
            for v in self._datos.values():
                self.al_expulsar(v)
        self._datos.clear()
        self._orden.clear()

    def __len__(self):
        return len(self._datos)

    def __contains__(self, clave):
        return clave in self._datos
