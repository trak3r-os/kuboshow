#!/usr/bin/env python3
"""Converts glTF 2.0 (.gltf or .glb) to OBJ using only the standard library.

Usage: python3 gltf_a_obj.py INPUT.gltf|.glb OUTPUT.obj

Supports:
- .gltf with external buffers (.bin relative) or data: URIs base64.
- .glb with 12-byte header and JSON + BIN chunks.
- Default scene traversal (scene, or 0, or all root nodes).
- Node transformations: matrix (column-major) or TRS (translation, rotation xyzw, scale).
- Primitives mode 4 (triangles) or no mode.
- POSITION required, NORMAL optional.
- Indices 5121/5123/5125; if no indices, consecutive triangles.
- Normals transformed with the inverse transpose of the 3x3 and renormalized.
- If det(3x3) < 0, the order of the vertices of each triangle is reversed.
"""

import argparse
import base64
import json
import math
import os
import struct
import sys


# ---------------------------------------------------------------------------
# Load glTF / glb
# ---------------------------------------------------------------------------

def _leer_glb(ruta):
    with open(ruta, "rb") as f:
        datos = f.read()
    if len(datos) < 12:
        raise ValueError("GLB too short")
    magic, version, length = struct.unpack("<III", datos[:12])
    if magic != 0x46546C67:  # 'glTF'
        raise ValueError("Invalid GLB header")
    if version != 2:
        raise ValueError("Unsupported GLB version: %d" % version)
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
        raise ValueError("GLB without JSON chunk")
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
    """Returns a list of tuples (or scalars) with the values of the accessor."""
    acc = gltf["accessors"][idx]
    ct = acc["componentType"]
    tipo = acc["type"]
    count = acc["count"]
    ncomp = _NUM_COMPONENTES[tipo]
    fmt, size = _COMPONENTES[ct]

    if "bufferView" not in acc:
        # accessor without bufferView: default values (0)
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
    """Multiplies two 4x4 matrices (lists of lists)."""
    r = [[0.0] * 4 for _ in range(4)]
    for i in range(4):
        for j in range(4):
            s = 0.0
            for k in range(4):
                s += a[i][k] * b[k][j]
            r[i][j] = s
    return r


def matriz_nodo(nodo):
    """Builds the 4x4 matrix of the node (column-major if it comes in 'matrix')."""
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
    # Quaternion -> rotation matrix (column-major in glTF; row-major here)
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
    """Inverse transpose of the 3x3 submatrix (for normals)."""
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
# Conversion
# ---------------------------------------------------------------------------

def _recorrer_nodos(gltf, nodos, idx, matriz_padre, visitados):
    """Traverses a node and its children accumulating the transformation."""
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
    # Without scenes: all nodes that are not children of another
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
    normales = []   # (x, y, z) or None
    caras = []      # (a, b, c) 0-based indices within vertices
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

    # Write OBJ
    with open(salida, "w", encoding="utf-8") as f:
        f.write("# Converted with gltf_a_obj.py\n")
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

    sys.stderr.write("Vertices: %d\nTriangles: %d\n" % (len(vertices), len(caras)))


def main():
    ap = argparse.ArgumentParser(description="glTF 2.0 -> OBJ (stdlib only)")
    ap.add_argument("entrada", help=".gltf or .glb file")
    ap.add_argument("salida", help="output .obj file")
    args = ap.parse_args()
    convertir(args.entrada, args.salida)
    return 0


if __name__ == "__main__":
    sys.exit(main())
