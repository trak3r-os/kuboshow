#!/usr/bin/env python3
"""Contract of the LUT of the deformation mesh (block 2): checks a candidate module.

Usage:  python tools/glwarplut.py warplut

The module must define the class WarpLut(gl, width=64, height=36) with:
    .texture            GL name of a RG16F texture width x height, LINEAR, CLAMP_TO_EDGE
    .bake(cols, rows, points)   points = list of [dx, dy] (cols*rows, row-major)
    .destroy()
Content of the texel (i, j): (x, y) = (i/(width-1), j/(height-1));  (u, v) = warp_inverso(x, y)
with proyeccion.WARP_ITERACIONES iterations; the texel stores (u - x, v - y).
bake() does not leave a trace in the GL state (FBO, viewport, program, VAO, textures, blend).
"""
import ctypes as C
import math
import os
import random
import struct
import sys
import time
import importlib
from pathlib import Path

os.environ.setdefault("EGL_PLATFORM", "surfaceless")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import glshim
import proyeccion
from glproyeccion import malla_senoidal

W, H = 640, 360
LW, LH = 64, 36
TOL_TEXEL_PX = 0.15     # error en texeles (media precision): < 0,15 px a 640x360
TOL_BILINEAL_PX = 0.5   # error of interpolating the LUT at arbitrary points: < 0.5 px

fallos = []


SILENCIO = bool(os.environ.get("WARPLUT_SILENCIO"))   # only the failures, by stderr (for autofix)


def comprobar(cond, msg):
    if not cond:
        fallos.append(msg)
        print("FALLO  " + msg, file=sys.stderr if SILENCIO else sys.stdout)
    elif not SILENCIO:
        print("ok     " + msg)


def malla_nodo(cols, rows, i, j, dx, dy):
    pts = [[0.0, 0.0] for _ in range(cols * rows)]
    pts[j * cols + i] = [dx, dy]
    return {"cols": cols, "rows": rows, "points": pts}


def leer_lut(gl, tex, ancho, alto):
    """Reads the entire RG16F texture as a list of (r, g) floats per texel (row 0 first)."""
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
    estado = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
    assert estado == gl.GL_FRAMEBUFFER_COMPLETE, "Incomplete read FBO: 0x%x" % estado
    gl.g.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
    buf = (C.c_float * (ancho * alto * 4))()
    gl.g.glReadPixels(0, 0, ancho, alto, gl.GL_RGBA, gl.GL_FLOAT, buf)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    gl.glDeleteFramebuffers(1, [fbo])
    return [(buf[4 * k], buf[4 * k + 1]) for k in range(ancho * alto)]


def muestrear(datos, ancho, alto, x, y):
    """Bilinear reading with texel i <-> x = i/(width-1) (as the output shader will do)."""
    fx = min(max(x, 0.0), 1.0) * (ancho - 1)
    fy = min(max(y, 0.0), 1.0) * (alto - 1)
    i0 = min(int(fx), ancho - 2)
    j0 = min(int(fy), alto - 2)
    ax, ay = fx - i0, fy - j0
    res = [0.0, 0.0]
    for c in (0, 1):
        a = datos[j0 * ancho + i0][c] * (1 - ax) + datos[j0 * ancho + i0 + 1][c] * ax
        b = datos[(j0 + 1) * ancho + i0][c] * (1 - ax) + datos[(j0 + 1) * ancho + i0 + 1][c] * ax
        res[c] = a * (1 - ay) + b * ay
    return res


def error_px(a, b):
    return max(abs(a[0] - b[0]) * W, abs(a[1] - b[1]) * H)


def estado_gl(gl):
    s = {
        "fbo": gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING),
        "fbo_lectura": gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING),
        "viewport": tuple(gl.glGetIntegerv(gl.GL_VIEWPORT)),
        "programa": gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM),
        "vao": gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING),
        "unidad": gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE),
        "blend": gl.glGetIntegerv(gl.GL_BLEND),
    }
    for u in range(6):
        gl.glActiveTexture(gl.GL_TEXTURE0 + u)
        s["tex%d" % u] = gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)
    gl.glActiveTexture(s["unidad"])
    return s


def preparar_estado_ajeno(gl):
    """Leaves a recognizable state (own FBO, strange viewport, textures in each unit, VAO)."""
    tex = []
    for u in range(6):
        gl.glActiveTexture(gl.GL_TEXTURE0 + u)
        t = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, t)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, 4, 4, 0, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
        tex.append(t)
    gl.glActiveTexture(gl.GL_TEXTURE3)
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex[0], 0)
    vao = gl.glGenVertexArrays(1)
    gl.glBindVertexArray(vao)
    gl.glViewport(10, 20, 300, 200)
    return tex, fbo, vao


def liberar_estado_ajeno(gl, tex, fbo, vao):
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    gl.glBindVertexArray(0)
    gl.glDeleteFramebuffers(1, [fbo])
    gl.glDeleteTextures(len(tex), tex)


def main():
    if len(sys.argv) != 2:
        print(__doc__)
        return 2
    modulo = importlib.import_module(sys.argv[1])
    gl = glshim.abrir(W, H)
    lut = modulo.WarpLut(gl)
    mallas = [
        ("5x4 senoidal 0.06", malla_senoidal(5, 4, 0.06)),
        ("9x9 senoidal 0.08", malla_senoidal(9, 9, 0.08)),
        ("3x3 un nodo 0.1", malla_nodo(3, 3, 1, 1, 0.1, -0.08)),
        ("7x5 senoidal 0.10", malla_senoidal(7, 5, 0.10)),
        ("5x4 nula", {"cols": 5, "rows": 4, "points": [[0.0, 0.0]] * 20}),
    ]
    rng = random.Random(7)
    for nombre, m in mallas:
        lut.bake(m["cols"], m["rows"], m["points"])
        comprobar(gl.glGetError() == 0, "%s: no GL error after bake" % nombre)
        datos = leer_lut(gl, lut.texture, LW, LH)
        peor_texel = 0.0
        for j in range(LH):
            for i in range(LW):
                x, y = i / (LW - 1), j / (LH - 1)
                u, v = proyeccion.warp_inverso(m["cols"], m["rows"], m["points"], x, y)
                peor_texel = max(peor_texel, error_px(datos[j * LW + i], (u - x, v - y)))
        comprobar(peor_texel < TOL_TEXEL_PX, "%s: error en texeles %.4f px < %.2f" % (nombre, peor_texel, TOL_TEXEL_PX))
        peor_bil = 0.0
        for _ in range(400):
            x, y = rng.random(), rng.random()
            u, v = proyeccion.warp_inverso(m["cols"], m["rows"], m["points"], x, y)
            d = muestrear(datos, LW, LH, x, y)
            peor_bil = max(peor_bil, error_px(d, (u - x, v - y)))
        comprobar(peor_bil < TOL_BILINEAL_PX, "%s: error bilineal %.4f px < %.2f" % (nombre, peor_bil, TOL_BILINEAL_PX))

    # the null mesh gives a zero LUT and changing the mesh changes the content
    lut.bake(5, 4, [[0.0, 0.0]] * 20)
    ceros = leer_lut(gl, lut.texture, LW, LH)
    comprobar(max(max(abs(a), abs(b)) for a, b in ceros) * W < 1e-3, "null mesh -> zero LUT")
    m = malla_senoidal(5, 4, 0.06)
    lut.bake(5, 4, m["points"])
    a = leer_lut(gl, lut.texture, LW, LH)
    lut.bake(5, 4, [[p[0] * 2, p[1] * 2] for p in m["points"]])
    b = leer_lut(gl, lut.texture, LW, LH)
    comprobar(a != b and a != ceros, "successive bake with different meshes changes the content")

    # the parameterization of the texture
    gl.glActiveTexture(gl.GL_TEXTURE4)
    gl.glBindTexture(gl.GL_TEXTURE_2D, lut.texture)
    pv = (C.c_int * 1)()
    for pname, esperado, que in ((gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR, "MIN LINEAR"),
                                 (gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR, "MAG LINEAR"),
                                 (gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE, "WRAP_S CLAMP"),
                                 (gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE, "WRAP_T CLAMP")):
        gl.g.glGetTexParameteriv(gl.GL_TEXTURE_2D, pname, pv)
        comprobar(pv[0] == esperado, "textura: %s" % que)
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    gl.glActiveTexture(gl.GL_TEXTURE0)

    # intact GL state, with blend off and on
    for blend in (False, True):
        tex, fbo, vao = preparar_estado_ajeno(gl)
        (gl.glEnable if blend else gl.glDisable)(gl.GL_BLEND)
        antes = estado_gl(gl)
        m = malla_senoidal(9, 9, 0.05 + 0.01 * blend)
        lut.bake(m["cols"], m["rows"], m["points"])
        despues = estado_gl(gl)
        comprobar(gl.glGetError() == 0, "status (blend=%s): no GL error" % blend)
        for k in antes:
            comprobar(antes[k] == despues[k], "status (blend=%s): %s restored (%s)" % (blend, k, despues[k]))
        liberar_estado_ajeno(gl, tex, fbo, vao)

    # time (informative; the limit only hunts atrocities)
    m = malla_senoidal(9, 9, 0.08)
    t0 = time.perf_counter()
    n = 20
    for k in range(n):
        pts = [[p[0] * (1 + 0.01 * k), p[1]] for p in m["points"]]
        lut.bake(9, 9, pts)
    gl.glFinish()
    ms = (time.perf_counter() - t0) / n * 1000
    print("time: %.2f ms per bake 9x9 (PC, Mesa software)" % ms)
    comprobar(ms < 120.0, "bake 9x9 < 120 ms on the PC (%.1f ms)" % ms)

    # destroy releases the texture
    tex = lut.texture
    lut.destroy()
    comprobar(not gl.g.glIsTexture(tex), "destroy() deletes the texture")
    comprobar(gl.glGetError() == 0, "destroy(): no GL error")
    print("%d fallos" % len(fallos), file=sys.stderr if fallos and SILENCIO else sys.stdout)
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
