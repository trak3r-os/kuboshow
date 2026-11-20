#!/usr/bin/env python3
"""Mide la suma del solape entre dos proyectores con el Renderer REAL (GLES Mesa/EGL).

Uso (desde live/shaderdesk):
    python3 tools/glrender.py [SHADER.glsl] [SALIDA.png]

  Sin argumentos usa un shader uniforme blanco. Dos Renderer (salidas 0 y 1 del Store)
  comparten el contexto GL: A cubre x 0..0.55 con degradado a la derecha, B cubre 0.45..1 con
  degradado a la izquierda. Se mide, en el solape, (A + B) dividido por el mismo shader sin
  mascaras (salida 2), en todas las filas y canales con luz: debe dar ~1.0 con cualquier shader, que es lo que mantiene el brillo
  constante entre los dos proyectores.
  Con un segundo argumento (ruta .png) se activa la carta de ajuste, se guarda la imagen
  (A | B) ahi y la suma no se valida. Ademas se guarda <ruta>_crop_corners.png con una prueba de
  recorte y esquinas (sin ruta: en el directorio temporal).
Sale con 1 si la media se aleja de 1.0 mas de 0.005 o los percentiles 1 y 99 salen de 0.95..1.05
(solo sin carta de ajuste). Con un shader uniforme la dispersion real es ~0.002 (el criterio fino)."""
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
SOLAPE = 0.10            # ancho del degradado en coordenadas de lienzo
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
    """Interpola linealmente las columnas (coordenada fraccionaria de pixel, 0 = centro del primero)."""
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
        for i, r in enumerate(rend):           # primer fotograma: fija el origen del tiempo
            r.render(0, 0.0)
        # mismo instante para los tres: el reloj de cada renderer avanza igual
        ia, ib, ref = (pintar(gl, r, 1, t) for r in rend)

        # Se muestrea en los centros de pixel de A (exactos) y se interpola B y la referencia
        # en la misma coordenada de lienzo. Se usan todas las filas y los canales con luz.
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
        # con un shader uniforme la dispersion es ~0.002; con bordes duros la interpolacion de la
        # propia medida da algo de dispersion local, pero la media debe seguir siendo 1.0
        esta_bien = n > 0 and abs(media - 1) <= 0.005 and p1 >= 0.95 and p99 <= 1.05

        salida = ruta_png or os.path.join(tempfile.gettempdir(), "gl_blend.png")
        sep = np.full((H, 10, 3), 40 / 255.0)
        Image.fromarray((np.concatenate([ia, sep, ib], axis=1) * 255).astype(np.uint8)).save(salida)
        print("imagen A | B:", salida)

        # recorte y esquinas sobre una sola salida
        st.output({"action": "set", "index": 2, "patch": {
            "crop": {"l": 0.1, "r": 0.1, "t": 0.2, "b": 0.2}, "testPattern": True,
            "corners": [[0.1, 0.05], [-0.1, 0.0], [0.0, 0.0], [0.0, -0.1]]}})
        im = pintar(gl, rend[2], 2, t)
        base, _ = os.path.splitext(salida)
        ruta_cc = base + "_crop_corners.png"
        Image.fromarray((im * 255).astype(np.uint8)).save(ruta_cc)
        print("recorte y esquinas:", ruta_cc)
        if gl.glGetError():
            print("FALLO: glGetError distinto de 0")
            sys.exit(1)
        for r in rend:
            r._decks.liberar()
        if carta:
            print("carta de ajuste activa: la suma no es valida")
            return
        print("resultado:", "OK" if esta_bien else "FALLO")
        sys.exit(0 if esta_bien else 1)
    finally:
        decks.Neon._cargar = original


if __name__ == "__main__":
    main()
