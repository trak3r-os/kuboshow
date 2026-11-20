#!/usr/bin/env python3
"""Convierte un modelo glTF/GLB (p. ej. Poly Haven, CC0) en un OBJ del Shader Desk.

Herramienta de desarrollo (en el PC, no en la Pi): necesita numpy y fast-simplification
(`pip install numpy fast-simplification`, licencia MIT). Pasos:
  1. gltf_a_obj.convertir: glTF -> OBJ con las transformaciones de los nodos aplicadas.
  2. Soldado de vértices por posición (el glTF duplica vértices en las costuras de UV y la
     decimación necesita una malla conexa) y descarte de triángulos degenerados.
  3. Decimación por colapso de aristas con métrica de error cuádrica hasta --max triángulos.
  4. Orientación (--zup, --inclinar) y escritura con cabecera de autoría y licencia en
     assets/models/ (mismo formato que tools/importar_modelos.py).

Uso: python tools/importar_gltf.py ENTRADA.gltf NOMBRE --autor "..." --licencia CC0-1.0 --url URL [--max 5000]
"""
import argparse
import math
import os
import sys
import tempfile

import numpy as np

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import gltf_a_obj          # noqa: E402
import importar_modelos    # noqa: E402


def leer_obj(ruta):
    v, f = [], []
    with open(ruta) as fh:
        for linea in fh:
            if linea.startswith("v "):
                v.append([float(x) for x in linea.split()[1:4]])
            elif linea.startswith("f "):
                idx = [int(t.split("/")[0]) - 1 for t in linea.split()[1:]]
                for k in range(1, len(idx) - 1):
                    f.append((idx[0], idx[k], idx[k + 1]))
    return np.array(v, dtype=np.float64), np.array(f, dtype=np.int64)


def soldar(v, f, decimales=6):
    """Une los vértices coincidentes y quita triángulos degenerados o repetidos."""
    redondeado = np.round(v, decimales)
    _, primero, inverso = np.unique(redondeado, axis=0, return_index=True, return_inverse=True)
    v2 = v[primero]
    f2 = inverso.reshape(-1)[f]
    ok = (f2[:, 0] != f2[:, 1]) & (f2[:, 1] != f2[:, 2]) & (f2[:, 0] != f2[:, 2])
    f2 = f2[ok]
    _, unicos = np.unique(np.sort(f2, axis=1), axis=0, return_index=True)
    return v2, f2[np.sort(unicos)]


def decimar(v, f, maximo):
    if len(f) <= maximo:
        return v, f
    import fast_simplification
    objetivo = 1.0 - maximo / len(f)
    v2, f2 = fast_simplification.simplify(v.astype(np.float32), f.astype(np.int32),
                                          target_reduction=min(0.995, objetivo), agg=7)
    return v2.astype(np.float64), f2.astype(np.int64)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("origen")
    ap.add_argument("nombre")
    ap.add_argument("--autor", required=True)
    ap.add_argument("--licencia", required=True)
    ap.add_argument("--url", default="")
    ap.add_argument("--max", type=int, default=5000)
    ap.add_argument("--zup", action="store_true", help="el origen tiene Z hacia arriba: gira a Y arriba")
    ap.add_argument("--inclinar", type=float, default=0.0, help="grados de giro final sobre el eje X")
    ap.add_argument("--destino", default=importar_modelos.DESTINO)
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        obj = os.path.join(tmp, "m.obj")
        gltf_a_obj.convertir(a.origen, obj)
        v, f = leer_obj(obj)
    n0 = len(f)
    v, f = soldar(v, f)
    v, f = decimar(v, f, a.max)
    v = [tuple(p) for p in v]
    if a.zup:
        v = [(x, z, -y) for x, y, z in v]
    if a.inclinar:
        c, s = math.cos(math.radians(a.inclinar)), math.sin(math.radians(a.inclinar))
        v = [(x, y * c - z * s, y * s + z * c) for x, y, z in v]
    tris = [tuple(int(i) for i in t) for t in f]
    ruta = os.path.join(a.destino, a.nombre + ".obj")
    importar_modelos.escribir(ruta, a.nombre, v, tris, a.autor, a.licencia, a.url or os.path.basename(a.origen), False)
    print("%-24s %6d -> %5d triangulos  %s" % (a.nombre, n0, len(tris), ruta))


if __name__ == "__main__":
    sys.exit(main())
