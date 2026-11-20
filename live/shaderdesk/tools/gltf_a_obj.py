#!/usr/bin/env python3
"""Convierte glTF 2.0 (.gltf o .glb) a OBJ usando solo la biblioteca estándar.

Uso: python3 gltf_a_obj.py ENTRADA.gltf|.glb SALIDA.obj

Soporta:
- .gltf con buffers externos (.bin relativos) o data: URIs base64.
- .glb con cabecera de 12 bytes y chunks JSON + BIN.
- Recorrido de la escena por defecto (scene, o 0, o todos los nodos raíz).
- Transformaciones por nodo: matrix (column-major) o TRS (translation, rotation xyzw, scale).
- Primitivas mode 4 (triángulos) o sin mode.
- POSITION obligatorio, NORMAL opcional.
- Índices 5121/5123/5125; si no hay índices, triángulos consecutivos.
- Normales transformadas con la inversa transpuesta de la 3x3 y renormalizadas.
- Si det(3x3) < 0, se invierte el orden de los vértices de cada triángulo.
"""

import argparse
import base64
import json
import math
import os
import struct
import sys


# ---------------------------------------------------------------------------
# Carga de glTF / glb
# ---------------------------------------------------------------------------

def _leer_glb(ruta):
    with open(ruta, "rb") as f:
        datos = f.read()
    if len(datos) < 12:
        raise ValueError("GLB demasiado corto")
    magic, version, length = struct.unpack("<III", datos[:12])
    if magic != 0x46546C67:  # 'glTF'
        raise ValueError("Cabecera GLB inválida")
    if version != 2:
        raise ValueError("Versión GLB no soportada: %d" % version)
    pos = 12
    json_chunk = None
    bin_chunk = None
    while pos < length:
        clen, ctype = struct.unpack("<II", datos[pos:pos + 8])
        pos += 8
        chunk = datos[pos:pos + clen]
        pos += clen
        if ctype == 0x4E4F534A:  # 'JSON'
            json_chunk = chunk
        elif ctype == 0x004E4942:  # 'BIN'
            bin_chunk = chunk
    if json_chunk is None:
        raise ValueError("GLB sin chunk JSON")
    gltf = json.loads(json_chunk.decode("utf-8"))
    buffers = []
    if bin_chunk is not None:
        buffers.append(bin_chunk)
    return gltf, buffers


def _leer_gltf(ruta):
    with open(ruta, "r", encoding="utf-8") as f:
        gltf = json.load(f)
    base_dir = os.path.dirname(os.path.abspath(ruta))
    buffers = []
    for b in gltf.get("buffers", []):
        uri = b.get("uri")
        if uri is None:
            buffers.append(b"")
            continue
        if uri.startswith("data:"):
            # data:application/octet-stream;base64,....
            idx = uri.find(",")
            payload = uri[idx + 1:] if idx >= 0 else ""
            buffers.append(base64.b64decode(payload))
        else:
            with open(os.path.join(base_dir, uri), "rb") as f:
                buffers.append(f.read())
    return gltf, buffers


def cargar(ruta):
    ext = os.path.splitext(ruta)[1].lower()
    if ext == ".glb":
        return _leer_glb(ruta)
    return _leer_gltf(ruta)


# ---------------------------------------------------------------------------
# Accessors
# ---------------------------------------------------------------------------

_COMPONENTES = {
    5120: ("b", 1),   # BYTE
    5121: ("B", 1),   # UNSIGNED_BYTE
    5122: ("h", 2),   # SHORT
    5123: ("H", 2),   # UNSIGNED_SHORT
    5125: ("I", 4),   # UNSIGNED_INT
    5126: ("f", 4),   # FLOAT
}

_NUM_COMPONENTES = {
    "SCALAR": 1,
    "VEC2": 2,
    "VEC3": 3,
    "VEC4": 4,
    "MAT2": 4,
    "MAT3": 9,
    "MAT4": 16,
}


def leer_accessor(gltf, buffers, idx):
    """Devuelve una lista de tuplas (o escalares) con los valores del accessor."""
    acc = gltf["accessors"][idx]
    ct = acc["componentType"]
    tipo = acc["type"]
    count = acc["count"]
    ncomp = _NUM_COMPONENTES[tipo]
    fmt, size = _COMPONENTES[ct]

    if "bufferView" not in acc:
        # accessor sin bufferView: valores por defecto (0)
        return [tuple([0] * ncomp) if ncomp > 1 else 0 for _ in range(count)]

    bv = gltf["bufferViews"][acc["bufferView"]]
    buf = buffers[bv.get("buffer", 0)]
    base = bv.get("byteOffset", 0) + acc.get("byteOffset", 0)
    stride = bv.get("byteStride") or (size * ncomp)

    out = []
    for i in range(count):
        off = base + i * stride
        vals = struct.unpack_from("<" + fmt * ncomp, buf, off)
        out.append(vals if ncomp > 1 else vals[0])
    return out


# ---------------------------------------------------------------------------
# Matrices
# ---------------------------------------------------------------------------

def _identidad():
    return [
        [1.0, 0.0, 0.0, 0.0],
        [0.0, 1.0, 0.0, 0.0],
        [0.0, 0.0, 1.0, 0.0],
        [0.0, 0.0, 0.0, 1.0],
    ]


def mult4(a, b):
    """Multiplica dos matrices 4x4 (listas de listas)."""
    r = [[0.0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            s = 0.0
            for k in range(4):
                s += a[i][k] * b[k][j]
            r[i][j] = s
    return r


def matriz_nodo(nodo):
    """Construye la matriz 4x4 del nodo (column-major si viene en 'matrix')."""
    if "matrix" in nodo:
        m = nodo["matrix"]
        # glTF: column-major, 16 floats
        return [
            [m[0], m[4], m[8],  m[12]],
            [m[1], m[5], m[9],  m[13]],
            [m[2], m[6], m[10], m[14]],
            [m[3], m[7], m[11], m[15]],
        ]

    t = nodo.get("translation", [0.0, 0.0, 0.0])
    q = nodo.get("rotation", [0.0, 0.0, 0.0, 1.0])  # xyzw
    s = nodo.get("scale", [1.0, 1.0, 1.0])

    x, y, z, w = q
    # Quaternion -> matriz de rotación (column-major en glTF; aquí fila-major)
    xx, yy, zz = x * x, y * y, z * z
    xy, xz, yz = x * y, x * z, y * z
    wx, wy, wz = w * x, w * y, w * z
    rot = [
        [1 - 2 * (yy + zz), 2 * (xy - wz),     2 * (xz + wy)],
        [2 * (xy + wz),     1 - 2 * (xx + zz), 2 * (yz - wx)],
        [2 * (xz - wy),     2 * (yz + wx),     1 - 2 * (xx + yy)],
    ]

    m = _identidad()
    for i in range(3):
        for j in range(3):
            m[i][j] = rot[i][j] * s[j]
        m[i][3] = t[i]
    return m


def _det3(m):
    return (
        m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1])
        - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
        + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0])
    )


def _inv_transpuesta3(m):
    """Inversa transpuesta de la submatriz 3x3 (para normales)."""
    a, b, c = m[0][0], m[0][1], m[0][2]
    d, e, f = m[1][0], m[1][1], m[1][2]
    g, h, i = m[2][0], m[2][1], m[2][2]
    det = a * (e * i - f * h) - b * (d * i - f * g) + c * (d * h - e * g)
    if abs(det) < 1e-12:
        return _identidad()[:3]
    inv = [
        [(e * i - f * h) / det, -(b * i - c * h) / det, (b * f - c * e) / det],
        [-(d * i - f * g) / det, (a * i - c * g) / det, -(a * f - c * d) / det],
        [(d * h - e * g) / det, -(a * h - b * g) / det, (a * e - b * d) / det],
    ]
    # transpuesta
    return [
        [inv[0][0], inv[1][0], inv[2][0]],
        [inv[0][1], inv[1][1], inv[2][1]],
        [inv[0][2], inv[1][2], inv[2][2]],
    ]


def _aplicar_pos(m, p):
    x, y, z = p
    return (
        m[0][0] * x + m[0][1] * y + m[0][2] * z + m[0][3],
        m[1][0] * x + m[1][1] * y + m[1][2] * z + m[1][3],
        m[2][0] * x + m[2][1] * y + m[2][2] * z + m[2][3],
    )


def _aplicar_normal(nm, n):
    x, y, z = n
    nx = nm[0][0] * x + nm[0][1] * y + nm[0][2] * z
    ny = nm[1][0] * x + nm[1][1] * y + nm[1][2] * z
    nz = nm[2][0] * x + nm[2][1] * y + nm[2][2] * z
    l = math.sqrt(nx * nx + ny * ny + nz * nz)
    if l < 1e-12:
        return (0.0, 0.0, 0.0)
    return (nx / l, ny / l, nz / l)


# ---------------------------------------------------------------------------
# Conversión
# ---------------------------------------------------------------------------

def _recorrer_nodos(gltf, nodos, idx, matriz_padre, visitados):
    """Recorre un nodo y sus hijos acumulando la transformación."""
    if idx in visitados:
        return
    visitados.add(idx)
    nodo = nodos[idx]
    m = mult4(matriz_padre, matriz_nodo(nodo))
    yield nodo, m
    for hijo in nodo.get("children", []):
        yield from _recorrer_nodos(gltf, nodos, hijo, m, visitados)


def _raices(gltf):
    nodos = gltf.get("nodes", [])
    escenas = gltf.get("scenes", [])
    if escenas:
        s_idx = gltf.get("scene", 0)
        if s_idx >= len(escenas):
            s_idx = 0
        return escenas[s_idx].get("nodes", [])
    # Sin escenas: todos los nodos que no son hijos de otro
    hijos = set()
    for n in nodos:
        for c in n.get("children", []):
            hijos.add(c)
    return [i for i in range(len(nodos)) if i not in hijos]


def convertir(entrada, salida):
    gltf, buffers = cargar(entrada)
    nodos = gltf.get("nodes", [])
    meshes = gltf.get("meshes", [])

    vertices = []   # (x, y, z)
    normales = []   # (x, y, z) o None
    caras = []      # (a, b, c) índices 0-based dentro de vertices
    hay_normales = True

    visitados = set()
    for raiz in _raices(gltf):
        for nodo, m in _recorrer_nodos(gltf, nodos, raiz, _identidad(), visitados):
            if "mesh" not in nodo:
                continue
            mesh = meshes[nodo["mesh"]]
            nm = _inv_transpuesta3(m)
            det = _det3(m)
            invertir = det < 0

            for prim in mesh.get("primitives", []):
                mode = prim.get("mode", 4)
                if mode != 4:
                    continue
                attrs = prim.get("attributes", {})
                if "POSITION" not in attrs:
                    continue

                pos = leer_accessor(gltf, buffers, attrs["POSITION"])
                norm = None
                if "NORMAL" in attrs:
                    norm = leer_accessor(gltf, buffers, attrs["NORMAL"])
                else:
                    hay_normales = False

                base = len(vertices)
                for p in pos:
                    vertices.append(_aplicar_pos(m, p))
                if norm is not None:
                    for n in norm:
                        normales.append(_aplicar_normal(nm, n))
                else:
                    normales.extend([None] * len(pos))

                if "indices" in prim:
                    idxs = leer_accessor(gltf, buffers, prim["indices"])
                else:
                    idxs = list(range(len(pos)))

                for k in range(0, len(idxs) - 2, 3):
                    a = base + idxs[k]
                    b = base + idxs[k + 1]
                    c = base + idxs[k + 2]
                    if invertir:
                        a, b, c = a, c, b
                    caras.append((a, b, c))

    # Escribir OBJ
    with open(salida, "w", encoding="utf-8") as f:
        f.write("# Convertido con gltf_a_obj.py\n")
        for v in vertices:
            f.write("v %.6f %.6f %.6f\n" % v)
        if hay_normales:
            for n in normales:
                if n is None:
                    n = (0.0, 0.0, 0.0)
                f.write("vn %.6f %.6f %.6f\n" % n)
        for a, b, c in caras:
            if hay_normales:
                f.write("f %d//%d %d//%d %d//%d\n" % (a + 1, a + 1, b + 1, b + 1, c + 1, c + 1))
            else:
                f.write("f %d %d %d\n" % (a + 1, b + 1, c + 1))

    sys.stderr.write("Vértices: %d\nTriángulos: %d\n" % (len(vertices), len(caras)))


def main():
    ap = argparse.ArgumentParser(description="glTF 2.0 -> OBJ (solo stdlib)")
    ap.add_argument("entrada", help="archivo .gltf o .glb")
    ap.add_argument("salida", help="archivo .obj de salida")
    args = ap.parse_args()
    convertir(args.entrada, args.salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
