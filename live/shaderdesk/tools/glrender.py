#!/usr/bin/env python3
"""Measures the overlap sum between two projectors with the REAL Renderer (GLES Mesa/EGL).

Usage (from live/shaderdesk):
    python3 tools/glrender.py [SHADER.glsl] [OUTPUT.png]

  Without arguments uses a uniform white shader. Two Renderers (outputs 0 and 1 from Store)
  share the GL context: A covers x 0..0.55 with a gradient to the right, B covers 0.45..1 with
  a gradient to the left. It is measured, in the overlap, (A + B) divided by the same shader without
  masks (output 2), in all rows and channels with light: it should give ~1.0 with any shader, which is what maintains the brightness
  constant between the two projectors.
  With a second argument (path .png) the calibration card is activated, the image
  (A | B) is saved there and the sum is not validated. Additionally, <path>_crop_corners.png is saved with a test of
  crop and corners (without path: in the temporary directory).
Exits with 1 if the mean deviates from 1.0 by more than 0.005 or the percentiles 1 and 99 are outside 0.95..1.05
(only without calibration card). With a uniform shader the real dispersion is ~0.002 (the fine criterion)."""
import os
import sys
import tempfile

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402
from PIL import Image                   # noqa: E402

import glshim                           # noqa: E402

W, H = 400, 225
BLANCO = "void mainImage(out vec4 c, in vec2 f){ c = vec4(1.0); }\n"
ID = "prueba_glrender"
SOLAPE = 0.10            # width of the gradient in canvas coordinates
A_X0, A_W = 0.0, 0.55
B_X0, B_W = 0.45, 0.55


def configurar(store, carta):
    import model
    base = model._default_output()
    base.pop("name")
    a = dict(base, region={"x": A_X0, "y": 0.0, "w": A_W, "h": 1.0},
             blend={"l": 0.0, "r": SOLAPE / A_W, "t": 0.0, "b": 0.0}, testPattern=carta)
    b = dict(base, region={"x": B_X0, "y": 0.0, "w": B_W, "h": 1.0},
             blend={"l": SOLAPE / B_W, "r": 0.0, "t": 0.0, "b": 0.0}, testPattern=carta)
    store.output({"action": "set", "index": 0, "patch": a})
    store.output({"action": "add", "output": dict(b, name="B")})
    store.output({"action": "add", "output": dict(base, name="ref")})


def pintar(gl, renderer, frame, t):
    renderer.render(frame, t)
    return np.asarray(glshim.leer(gl)).astype(np.float64) / 255.0


def interpolar(img, x):
    """Linearly interpolates the columns (fractional pixel coordinate, 0 = center of the first one)."""
    x = np.clip(x, 0, img.shape[1] - 1)
    i0 = np.floor(x).astype(int)
    i1 = np.minimum(i0 + 1, img.shape[1] - 1)
    f = (x - i0)[None, :, None]
    return img[:, i0, :] * (1 - f) + img[:, i1, :] * f


def main():
    args = [a for a in sys.argv[1:] if a]
    ruta_shader = args[0] if args else None
    ruta_png = args[1] if len(args) > 1 else None
    carta = ruta_png is not None
    fuente = open(ruta_shader).read() if ruta_shader else BLANCO

    gl = glshim.abrir(W, H)
    print("GL:", gl.descripcion)
    glshim.instalar_shaderbang()
    import decks
    import show

    original = decks.Neon._cargar
    decks.Neon._cargar = lambda self, ident: fuente if ident == ID else original(self, ident)
    try:
        st = show.Store()
        st.update({"text": "", "hue": 0.5, "level": 0.7, "speed": 1.0, "deckA": "neon", "mix": 0.0})
        st.set_shader(ID)
        configurar(st, carta)
        rend = [glshim.crear_renderer(gl, st, i) for i in range(3)]
        t = 3.0
        for i, r in enumerate(rend):           # first frame: sets the time origin
            r.render(0, 0.0)
        # same instant for the three: each renderer's clock advances equally
        ia, ib, ref = (pintar(gl, r, 1, t) for r in rend)

        # It is sampled at the centers of pixel of A (exact) and B and the reference are interpolated
        # in the same canvas coordinate. All rows and lit channels are used.
        cols = np.arange(W)
        xa = (cols + 0.5) / W * A_W + A_X0
        enm = (xa >= 0.46) & (xa <= 0.54)
        xa = xa[enm]
        va = ia[:, cols[enm], :]
        vb = interpolar(ib, (xa - B_X0) / B_W * W - 0.5)
        vr = interpolar(ref, xa * W - 0.5)
        valido = vr > 0.1
        n = int(valido.sum())
        if n:
            s = ((va + vb)[valido]) / vr[valido]
            suma_min, suma_max, media = float(s.min()), float(s.max()), float(s.mean())
            p1, p99 = (float(v) for v in np.percentile(s, [1, 99]))
        else:
            suma_min = suma_max = media = p1 = p99 = 0.0
        print("suma en solape: min %.3f max %.3f media %.4f (p1 %.3f, p99 %.3f; ideal 1.0)  [%d muestras]"
              % (suma_min, suma_max, media, p1, p99, n))
        # with a uniform shader the dispersion is ~0.002; with hard edges the interpolation of the
        # own measure gives some local dispersion, but the mean must still be 1.0
        esta_bien = n > 0 and abs(media - 1) <= 0.005 and p1 >= 0.95 and p99 <= 1.05

        salida = ruta_png or os.path.join(tempfile.gettempdir(), "gl_blend.png")
        sep = np.full((H, 10, 3), 40 / 255.0)
        Image.fromarray((np.concatenate([ia, sep, ib], axis=1) * 255).astype(np.uint8)).save(salida)
        print("image A | B:", salida)

        # crop and corners on a single output
        st.output({"action": "set", "index": 2, "patch": {
            "crop": {"l": 0.1, "r": 0.1, "t": 0.2, "b": 0.2}, "testPattern": True,
            "corners": [[0.1, 0.05], [-0.1, 0.0], [0.0, 0.0], [0.0, -0.1]]}})
        im = pintar(gl, rend[2], 2, t)
        base, _ = os.path.splitext(salida)
        ruta_cc = base + "_crop_corners.png"
        Image.fromarray((im * 255).astype(np.uint8)).save(ruta_cc)
        print("crop and corners:", ruta_cc)
        if gl.glGetError():
            print("FAILURE: glGetError not equal to 0")
            sys.exit(1)
        for r in rend:
            r._decks.liberar()
        if carta:
            print("active fit card: the sum is not valid")
            return
        print("resultado:", "OK" if esta_bien else "FALLO")
        sys.exit(0 if esta_bien else 1)
    finally:
        decks.Neon._cargar = original


if __name__ == "__main__":
    main()
