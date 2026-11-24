#!/usr/bin/env python3
"""Converts external OBJ meshes (CC0) into Shader Desk models.

Only standard library. Reads v and f (polygons as fans), simplifies by grouping vertices
on a grid until below --max triangles, rewrites v/vn/f with authorship and
license header, and saves it to assets/models/. With --plano each face carries its vertices and its normal
(polyhedrons). The app normalizes size and center on load.

Usage: python tools/importar_modelos.py SOURCE.obj NAME --autor "..." --licencia CC0 [--max 6000] [--plano]
"""
import argparse
import math
import os
import sys

DESTINO = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", "models")


def leer(ruta):
    v, tris = [], []
    with open(ruta, errors="ignore") as f:
        for linea in f:
            if linea.startswith("v "):
                v.append(tuple(float(x) for x in linea.split()[1:4]))
            elif linea.startswith("f "):
                idx = []
                for tok in linea.split()[1:]:
                    i = int(tok.split("/")[0])
                    idx.append(i - 1 if i > 0 else len(v) + i)
                for k in range(1, len(idx) - 1):
                    tris.append((idx[0], idx[k], idx[k + 1]))
    return v, tris


def agrupar(v, tris, n):
    """n x n x n grid over the box: each cell is a vertex (average of its own)."""
    lo = [min(p[i] for p in v) for i in range(3)]
    ext = max(max(p[i] for p in v) - lo[i] for i in range(3)) or 1.0
    celda, suma, cuenta = {}, [], []
    mapa = []
    for p in v:
        clave = tuple(min(n - 1, int((p[i] - lo[i]) / ext * n)) for i in range(3))
        j = celda.get(clave)
        if j is None:
            j = celda[clave] = len(suma)
            suma.append([0.0, 0.0, 0.0])
            cuenta.append(0)
        for i in range(3):
            suma[j][i] += p[i]
        cuenta[j] += 1
        mapa.append(j)
    nv = [tuple(s[i] / c for i in range(3)) for s, c in zip(suma, cuenta)]
    vistos, nt = set(), []
    for a, b, c in tris:
        a, b, c = mapa[a], mapa[b], mapa[c]
        if a == b or b == c or a == c:
            continue
        clave = tuple(sorted((a, b, c)))
        if clave in vistos:
            continue
        vistos.add(clave)
        nt.append((a, b, c))
    return nv, nt


def simplificar(v, tris, maximo):
    if len(tris) <= maximo:
        return v, tris
    lo, hi = 4, 256
    mejor = None
    while lo <= hi:                         # larger grid that still fits in the maximum
        n = (lo + hi) // 2
        r = agrupar(v, tris, n)
        if len(r[1]) <= maximo:
            mejor, lo = r, n + 1
        else:
            hi = n - 1
    return mejor or agrupar(v, tris, 4)


def normal_cara(a, b, c):
    u = [b[i] - a[i] for i in range(3)]
    w = [c[i] - a[i] for i in range(3)]
    n = (u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0])
    m = math.sqrt(sum(x * x for x in n)) or 1.0
    return tuple(x / m for x in n)


def escribir(ruta, nombre, v, tris, autor, licencia, origen, plano):
    with open(ruta, "w") as f:
        f.write("# %s - imported with tools/importar_modelos.py (%d triangles)\n" % (nombre, len(tris)))
        f.write("# Autor: %s\n# Licencia: %s\n# Origen: %s\n" % (autor, licencia, origen))
        f.write("o %s\n" % nombre)
        if plano:
            k = 0
            for a, b, c in tris:
                n = normal_cara(v[a], v[b], v[c])
                for i in (a, b, c):
                    f.write("v %.5f %.5f %.5f\n" % v[i])
                f.write("vn %.5f %.5f %.5f\n" % n)
            for k in range(len(tris)):
                f.write("f %d//%d %d//%d %d//%d\n" % (3 * k + 1, k + 1, 3 * k + 2, k + 1, 3 * k + 3, k + 1))
        else:
            for p in v:
                f.write("v %.5f %.5f %.5f\n" % p)
            for a, b, c in tris:
                f.write("f %d %d %d\n" % (a + 1, b + 1, c + 1))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("origen")
    ap.add_argument("nombre")
    ap.add_argument("--autor", required=True)
    ap.add_argument("--licencia", required=True)
    ap.add_argument("--url", default="")
    ap.add_argument("--max", type=int, default=6000)
    ap.add_argument("--plano", action="store_true")
    ap.add_argument("--zup", action="store_true", help="the origin has Z upwards: rotates to Y upwards")
    ap.add_argument("--inclinar", type=float, default=0.0, help="final rotation degrees over the X axis")
    a = ap.parse_args()
    v, tris = leer(a.origen)
    if a.zup:
        v = [(x, z, -y) for x, y, z in v]
    if a.inclinar:
        c, s_ = math.cos(math.radians(a.inclinar)), math.sin(math.radians(a.inclinar))
        v = [(x, y * c - z * s_, y * s_ + z * c) for x, y, z in v]
    nv, nt = simplificar(v, tris, a.max)
    ruta = os.path.join(DESTINO, a.nombre + ".obj")
    escribir(ruta, a.nombre, nv, nt, a.autor, a.licencia, a.url or os.path.basename(a.origen), a.plano)
    print("%-16s %6d -> %5d triangles  %s" % (a.nombre, len(tris), len(nt), ruta))


if __name__ == "__main__":
    sys.exit(main())
