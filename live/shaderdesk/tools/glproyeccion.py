#!/usr/bin/env python3
"""Verifica con GLES REAL (Mesa/EGL) la geometria de proyeccion: esquinas, keystone y malla de deformacion.

Uso (desde live/shaderdesk):
    python3 tools/glproyeccion.py [DIRECTORIO_PNG]

El Renderer REAL pinta un shader que codifica la coordenada de contenido en el color (R = u, G = v,
y hacia abajo) y se compara, pixel a pixel, con la referencia matematica en Python (proyeccion.py).
Pruebas:
  1. identidad: sin esquinas ni malla la imagen es la de siempre (R,G = coordenada de pantalla).
  2. malla casi neutra: la variante WARP del shader da lo mismo que la simple (error < 1 nivel).
  3. esquinas: el shader coincide con la homografia de referencia y la imagen cae donde se arrastro.
  4. keystone: igual, con la semantica de signos documentada.
  5. malla: el shader coincide con warp_inverso (y un nodo desplazado hace aterrizar el contenido en
     su sitio, con el error medido en pixeles).
  6. pared a 30 grados + cilindro: esquinas + malla dejan una rejilla rectangular en la pared simulada.
  7. area: la superficie iluminada es la del cuadrilatero (shoelace) y la carta de ajuste la sigue.
  8. solape: la rampa de mezcla se calcula en coordenada de contenido (sigue a la imagen deformada).
  9. glGetError == 0 en todo.
Sale con codigo 1 si falla alguna. Con DIRECTORIO_PNG guarda imagenes (rejilla en cada caso)."""
import math
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402

import glshim                           # noqa: E402

W, H = 640, 360                         # la resolucion real de la Pi
PASO = 4                                # se compara 1 de cada PASO pixeles en cada eje
TOL = 0.02                              # tolerancia de color (0..1): cuantizacion 8 bits + filtrado
MARGEN = 0.012                          # banda alrededor del borde de la imagen que no se compara

UV = ("void mainImage(out vec4 c, in vec2 f){ vec2 u = f / iResolution.xy; "
      "c = vec4(u.x, 1.0 - u.y, 0.0, 1.0); }\n")
BLANCO = "void mainImage(out vec4 c, in vec2 f){ c = vec4(1.0); }\n"
REJILLA = """void mainImage(out vec4 c, in vec2 f){
    vec2 u = vec2(f.x / iResolution.x, 1.0 - f.y / iResolution.y);
    vec2 g = abs(fract(u * 10.0 + 0.5) - 0.5) / fwidth(u * 10.0);
    float l = 1.0 - min(min(g.x, g.y), 1.0);
    float b = (u.x < 0.012 || u.x > 0.988 || u.y < 0.02 || u.y > 0.98) ? 1.0 : 0.0;
    c = vec4(mix(vec3(0.05, 0.08, 0.15), vec3(0.2, 1.0, 0.7), max(l, b)), 1.0);
    if (abs(u.x - u.y) < 0.004) c.rgb = vec3(1.0, 0.3, 0.2);
}
"""
GRIS = "void mainImage(out vec4 c, in vec2 f){ c = vec4(vec3(0.5), 1.0); }\n"
FUENTES = {"prueba_gris": GRIS, "prueba_uv": UV, "prueba_blanco": BLANCO, "prueba_rejilla": REJILLA}

fallos = []
dir_png = None


def ok(cond, texto):
    print("  %s    %s" % ("OK  " if cond else "FALLO", texto))
    if not cond:
        fallos.append(texto)


class Montaje:
    """Un Store y un Renderer reales con un shader de prueba; `pintar(patch, keystone)` devuelve el fotograma."""

    def __init__(self, gl, ident):
        import show
        self.gl = gl
        self.st = show.Store()
        self.st.update({"text": "", "hue": 0.5, "level": 0.7, "speed": 1.0, "deckA": "neon", "mix": 0.0,
                        "keystone": 0.0})
        self.st.set_shader(ident)
        self.rend = glshim.crear_renderer(gl, self.st, 0)
        self.rend.render(0, 0.0)
        self.frame = 1
        self.espejo = None          # otro Montaje que repite cada captura con nombre (para las figuras de la documentacion)

    def pintar(self, patch=None, keystone=0.0, nombre=None):
        import model
        base = model._default_output()
        base.pop("name")
        completo = dict(base, warp=None)
        completo.update(patch or {})
        self.st.output({"action": "set", "index": 0, "patch": completo})
        self.st.update({"keystone": keystone})
        self.rend.render(self.frame, 3.0 + 0.04 * self.frame)
        self.frame += 1
        img = glshim.leer(self.gl)
        if dir_png and nombre:
            img.save(os.path.join(dir_png, "proy_%s.png" % nombre))
            if self.espejo is not None:
                self.espejo.pintar(patch, keystone, "rej_" + nombre)
        return np.asarray(img).astype(np.float64) / 255.0


def referencia(corners, keystone, warp=None):
    """Para cada pixel muestreado: (xs, ys, wx, wy, margen) de la cadena pantalla -> malla -> homografia."""
    import proyeccion
    m = proyeccion.homografia_inversa(corners or [[0.0, 0.0]] * 4, keystone)
    activo = proyeccion.warp_activo(warp)
    xs = np.arange(PASO // 2, W, PASO)
    ys = np.arange(PASO // 2, H, PASO)
    wx = np.zeros((len(ys), len(xs)))
    wy = np.zeros_like(wx)
    valido = np.ones_like(wx, dtype=bool)
    for j, y in enumerate(ys):
        for i, x in enumerate(xs):
            cx, cy = (x + 0.5) / W, (y + 0.5) / H
            if activo:
                cx, cy = proyeccion.warp_inverso(warp["cols"], warp["rows"], warp["points"], cx, cy)
            den = m[2][0] * cx + m[2][1] * cy + m[2][2]
            if den <= 1e-4:
                valido[j, i] = False
                continue
            wx[j, i], wy[j, i] = proyeccion.aplicar(m, cx, cy)
    margen = np.minimum(np.minimum(wx, 1 - wx), np.minimum(wy, 1 - wy))
    margen[~valido] = -1.0
    return xs, ys, wx, wy, margen


def comparar(img, corners, keystone, warp, texto, tol=TOL):
    """Compara el fotograma (shader UV) con la referencia. Devuelve el error maximo de color en la imagen."""
    xs, ys, wx, wy, margen = referencia(corners, keystone, warp)
    dentro = margen > MARGEN
    fuera = margen < -MARGEN
    muestra = img[np.ix_(ys, xs)]
    err = np.maximum(np.abs(muestra[..., 0] - wx), np.abs(muestra[..., 1] - wy))
    e_dentro = float(err[dentro].max()) if dentro.any() else 0.0
    e_fuera = float(muestra[fuera].max()) if fuera.any() else 0.0
    ok(e_dentro < tol and e_fuera < 0.02,
       "%s: error max dentro %.4f (%.2f px de contenido), negro fuera %.3f  [%d + %d muestras]"
       % (texto, e_dentro, e_dentro * W, e_fuera, int(dentro.sum()), int(fuera.sum())))
    return e_dentro


def malla_senoidal(cols, rows, amp):
    pts = []
    for j in range(rows):
        for i in range(cols):
            pts.append([amp * math.sin(2 * math.pi * i / (cols - 1)) * math.cos(math.pi * j / (rows - 1)),
                        amp * 0.6 * math.sin(2 * math.pi * j / (rows - 1) + 0.7)])
    return {"cols": cols, "rows": rows, "points": pts}


def area_quad(corners, keystone):
    import proyeccion
    q = proyeccion.cuadrilatero(corners, keystone)
    s = 0.0
    for k in range(4):
        x0, y0 = q[k]
        x1, y1 = q[(k + 1) % 4]
        s += x0 * y1 - x1 * y0
    return abs(s) / 2.0


HOJA = (("0_identidad", "Sin correccion"), ("1_esquinas", "4 esquinas (homografia exacta)"),
        ("2_keystone_+0.3", "Keystone +0,30"), ("3_nodo", "Malla 5x4, un nodo movido"),
        ("4_pared30", "Pared a 30 grados"), ("5_pared30_cilindro", "Pared a 30 grados + cilindro"))


def hoja(carpeta):
    """Hoja de contacto 3x2 con la rejilla de ajuste en cada caso (figura de la documentacion)."""
    from PIL import Image, ImageDraw, ImageFont
    ims = [(Image.open(os.path.join(carpeta, "proy_rej_%s.png" % n)).convert("RGB"), t) for n, t in HOJA]
    w, h = ims[0][0].size
    pad, rot, cols = 14, 26, 3
    filas = (len(ims) + cols - 1) // cols
    lienzo = Image.new("RGB", (cols * w + (cols + 1) * pad, filas * (h + rot + pad) + pad), (11, 14, 20))
    d = ImageDraw.Draw(lienzo)
    try:
        fuente = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except OSError:
        fuente = ImageFont.load_default()
    for i, (im, t) in enumerate(ims):
        x, y = pad + (i % cols) * (w + pad), pad + (i // cols) * (h + rot + pad)
        d.text((x, y + 3), t, fill=(46, 230, 197), font=fuente)
        lienzo.paste(im, (x, y + rot))
    lienzo.save(os.path.join(carpeta, "proy_hoja.png"))


def main():
    global dir_png
    if len(sys.argv) > 1:
        dir_png = sys.argv[1]
        os.makedirs(dir_png, exist_ok=True)
    gl = glshim.abrir(W, H)
    print("GL:", gl.descripcion)
    glshim.instalar_shaderbang()
    import decks
    import proyeccion

    original = decks.Neon._cargar
    decks.Neon._cargar = lambda self, ident: FUENTES[ident] if ident in FUENTES else original(self, ident)
    uv = Montaje(gl, "prueba_uv")
    if dir_png:
        uv.espejo = Montaje(gl, "prueba_rejilla")

    print("1. identidad")
    img = uv.pintar(nombre="0_identidad")
    comparar(img, None, 0.0, None, "sin esquinas ni malla")
    # El valor en el centro de cada pixel es (x+0.5)/W: la imagen no se mueve ni un pixel.
    ok(abs(img[H // 2, W // 4, 0] - (W // 4 + 0.5) / W) < 0.006, "R en x=W/4 es la coordenada de pantalla")

    print("2. malla casi neutra == sin malla (la variante WARP no altera nada)")
    casi = proyeccion.nodos_neutros(5, 4)
    casi = {"cols": 5, "rows": 4, "points": [list(p) for p in casi["points"]] if isinstance(casi, dict)
            else [list(p) for p in casi]}
    casi["points"][7] = [1e-6, 0.0]
    ok(proyeccion.warp_activo(casi), "con un desplazamiento minimo la malla se considera activa")
    img_w = uv.pintar(dict(warp=casi))
    dif = np.abs(img_w - img)
    ok(float(dif.max()) <= 1.0 / 255 + 1e-9, "dif. max con la variante simple: %.1f niveles" % (dif.max() * 255))

    print("3. esquinas (homografia exacta)")
    esq = [[0.06, 0.05], [-0.04, 0.02], [-0.07, -0.05], [0.03, -0.08]]
    img = uv.pintar(dict(corners=esq), nombre="1_esquinas")
    comparar(img, esq, 0.0, None, "4 esquinas arrastradas")
    # Arrastrar TL a (0.06, 0.05): el contenido (0,0) debe verse en ese pixel (error en px de pantalla).
    q = proyeccion.cuadrilatero(esq)
    for nombre, (qx, qy), (cu, cv) in zip(("TL", "TR", "BR", "BL"), q, ((0, 0), (1, 0), (1, 1), (0, 1))):
        px, py = int(round(qx * W - 0.5)), int(round(qy * H - 0.5))
        px, py = min(max(px, 2), W - 3), min(max(py, 2), H - 3)
        # Se busca, en un entorno de 3 px, el pixel dentro de la imagen mas cercano a la esquina del contenido.
        ventana = img[py - 2:py + 3, px - 2:px + 3]
        cerca = np.abs(ventana[..., 0] - cu) + np.abs(ventana[..., 1] - cv)
        ok(float(cerca.min()) < 0.04, "esquina %s: el contenido (%d,%d) cae en (%d,%d) +-2 px" % (nombre, cu, cv, px, py))

    print("4. keystone")
    for k in (0.3, -0.3):
        img = uv.pintar(keystone=k, nombre="2_keystone_%+.1f" % k)
        comparar(img, None, k, None, "keystone %+.1f" % k)
    # k>0: se estrecha el borde superior; con k<0 el inferior.
    sup = uv.pintar(keystone=0.3)
    def ancho(im, fila):
        return int((im[fila, :, :2].sum(axis=1) > 0.02).sum())
    ok(ancho(sup, 3) < ancho(sup, H - 4) * 0.95, "keystone +0.3: arriba (%d px) mas estrecho que abajo (%d px)"
       % (ancho(sup, 3), ancho(sup, H - 4)))
    inf = uv.pintar(keystone=-0.3)
    ok(ancho(inf, H - 4) < ancho(inf, 3) * 0.95, "keystone -0.3: abajo (%d px) mas estrecho que arriba (%d px)"
       % (ancho(inf, H - 4), ancho(inf, 3)))
    ext = uv.pintar(dict(corners=[[0.3, 0], [-0.3, 0], [0, 0], [0, 0]]), keystone=0.6)
    ok(float(np.abs(ext - uv.pintar()).max()) < 1e-9 + 1.0 / 255, "combinacion que cruza esquinas -> vuelve a identidad")

    print("5. malla de deformacion (Catmull-Rom bicubica)")
    for cols, rows in ((3, 3), (5, 4), (9, 9)):
        malla = malla_senoidal(cols, rows, 0.03)
        img = uv.pintar(dict(warp=malla), nombre="3_malla_%dx%d" % (cols, rows))
        comparar(img, None, 0.0, malla, "malla %dx%d vs warp_inverso Python" % (cols, rows), tol=0.025)
    # La malla va por LUT 64x36 (output_gl.MODO_WARP). Con amplitud 0.10 (el limite documentado de la LUT:
    # error bilineal < 0,5 px, medido en tools/glwarplut.py) debe seguir coincidiendo con el Python y con la
    # variante antigua de uniforms (mismo fotograma hasta cuantizacion de 8 bits + 0,5 px de la LUT).
    import output_gl
    ok(output_gl.MODO_WARP == "lut", "la malla se dibuja con la LUT (MODO_WARP = %r)" % (output_gl.MODO_WARP,))
    for cols, rows in ((5, 4), (9, 9)):
        malla = malla_senoidal(cols, rows, 0.10)
        img = uv.pintar(dict(warp=malla), nombre="3_malla_%dx%d_amp10" % (cols, rows))
        comparar(img, None, 0.0, malla, "malla %dx%d amplitud 0.10 (LUT) vs warp_inverso Python" % (cols, rows), tol=0.025)
        modo, output_gl.MODO_WARP = output_gl.MODO_WARP, True
        try:
            antigua = uv.pintar(dict(warp=malla))
        finally:
            output_gl.MODO_WARP = modo
        dif = float(np.abs(img - antigua).max())
        ok(dif < 0.012, "malla %dx%d amplitud 0.10: LUT vs uniforms antiguos, dif. max %.4f (%.1f px)" % (cols, rows, dif, dif * W))
    # Un nodo central desplazado: el contenido del centro aterriza donde lo arrastramos.
    pts = [[0.0, 0.0] for _ in range(25)]
    pts[12] = [0.06, -0.04]
    malla = {"cols": 5, "rows": 5, "points": pts}
    img = uv.pintar(dict(warp=malla), nombre="3_nodo")
    px, py = int(round((0.5 + 0.06) * W - 0.5)), int(round((0.5 - 0.04) * H - 0.5))
    err_px = math.hypot((img[py, px, 0] - 0.5) * W, (img[py, px, 1] - 0.5) * H)
    ok(err_px < 6.0, "nodo central desplazado (+0.06,-0.04): el contenido (0.5,0.5) cae a %.1f px (2 iteraciones)" % err_px)
    malla_xy = {"cols": 5, "rows": 5, "points": [[0.0, 0.0]] * 25}
    ok(not proyeccion.warp_activo(malla_xy), "malla neutra = sin coste (variante simple)")

    print("6. pared a 30 grados + cilindro (esquinas + malla)")
    # Proyector a 30 grados de la normal: la imagen en la pared es una homografia W; se precompensa con
    # las esquinas que dan W^-1 y la rejilla debe salir rectangular EN LA PARED (no en el proyector).
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    def pared(x, y):
        """Pixel de proyector (0..1) -> posicion en la pared (0..1), proyeccion con giro de 30 grados en vertical."""
        xc, yc = x - 0.5, y - 0.5
        d = 1.0 + 0.9 * s30 * xc / c30 * 0.55
        return (xc / d / (1.0 + 0.0) + 0.5, yc / d + 0.5)
    # Esquinas que cumplen pared(esquina) = esquina del contenido (la homografia inversa de la pared).
    en_pared = [pared(x, y) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    # El rectangulo mas grande inscrito en lo que alcanza el proyector, centrado.
    x0 = max(en_pared[0][0], en_pared[3][0]); x1 = min(en_pared[1][0], en_pared[2][0])
    y0 = max(en_pared[0][1], en_pared[1][1]); y1 = min(en_pared[2][1], en_pared[3][1])
    # Inversa de `pared`: pixel de proyector para cada esquina del rectangulo de pared.
    def inv_pared(px, py):
        xc, yc = px - 0.5, py - 0.5
        k = s30 / c30 * 0.9 * 0.55
        # px-0.5 = xc/d con d = 1 + k*xc -> xc = (px-.5)/(1-k*(px-.5)); yc = (py-.5)*d
        xp = xc / (1.0 - k * xc)
        d = 1.0 + k * xp
        return (xp + 0.5, yc * d + 0.5)
    esq30 = []
    for (cx, cy), (rx, ry) in zip(((0, 0), (1, 0), (1, 1), (0, 1)), ((x0, y0), (x1, y0), (x1, y1), (x0, y1))):
        sx, sy = inv_pared(rx, ry)
        esq30.append([sx - cx, sy - cy])
    mx = max(abs(v) for c in esq30 for v in c)
    ok(mx <= 0.3, "esquinas de compensacion dentro del rango de la UI (max |d| = %.3f <= 0.3)" % mx)
    img = uv.pintar(dict(corners=esq30), nombre="4_pared30")
    comparar(img, esq30, 0.0, None, "pared 30 grados: shader == homografia de referencia")
    # Medida en la PARED: para cada pixel dentro de la imagen, el punto de pared pared(p) debe ser
    # (x0 + u*(x1-x0), y0 + v*(y1-y0)). Error en pixeles de pared (misma escala que el proyector).
    xs = np.arange(8, W, 8); ys = np.arange(8, H, 8)
    errores = []
    for y in ys:
        for x in xs:
            r, g, b = img[y, x]
            if r + g < 0.02:
                continue
            pwx, pwy = pared((x + 0.5) / W, (y + 0.5) / H)
            errores.append(math.hypot((pwx - (x0 + r * (x1 - x0))) * W, (pwy - (y0 + g * (y1 - y0))) * H))
    e_max = max(errores) if errores else 1e9
    e_med = sum(errores) / max(len(errores), 1)
    ok(len(errores) > 500 and e_max < 3.0, "rejilla rectangular en la pared: error medio %.2f px, max %.2f px  [%d muestras]"
       % (e_med, e_max, len(errores)))
    # Cilindro: la superficie curva se corrige con la malla (u' = u + a*sin(pi u)); referencia Python exacta.
    cil = {"cols": 9, "rows": 3, "points": [[0.045 * math.sin(math.pi * i / 8) * (1 if j == 1 else 0.6), 0.0]
                                             for j in range(3) for i in range(9)]}
    img = uv.pintar(dict(corners=esq30, warp=cil), nombre="5_pared30_cilindro")
    comparar(img, esq30, 0.0, cil, "pared 30 grados + cilindro (esquinas + malla)", tol=0.03)

    print("7. area iluminada y carta de ajuste")
    bl = Montaje(gl, "prueba_blanco")
    for etiqueta, parche, ks in (("esquinas", dict(corners=esq), 0.0), ("keystone", {}, 0.35),
                                 ("esquinas + keystone", dict(corners=esq), -0.2)):
        img = bl.pintar(parche, ks)
        luz = float((img[..., 0] > 0.5).mean())
        esperado = area_quad(parche.get("corners") or [[0, 0]] * 4, ks)
        ok(abs(luz - esperado) < 0.01, "%s: area iluminada %.4f vs cuadrilatero %.4f" % (etiqueta, luz, esperado))
    plano = bl.pintar(dict(testPattern=True))
    carta = bl.pintar(dict(testPattern=True, corners=esq), nombre="6_carta")
    xs, ys, wx, wy, margen = referencia(esq, 0.0, None)
    fuera = margen < -MARGEN
    ok(float(carta[np.ix_(ys, xs)][fuera].max()) < 0.02, "la carta de ajuste no se pinta fuera del cuadrilatero")
    ok(float(np.abs(carta - plano).max()) > 0.2, "la carta sigue a la deformacion (distinta de la plana)")

    print("8. mascara de solape en coordenada de contenido")
    mascara = dict(blend={"l": 0.25, "r": 0.0, "t": 0.0, "b": 0.0}, blendGamma=1.0, blendPower=1.0)
    img = bl.pintar(dict(mascara, corners=esq), nombre="7_mascara")
    xs, ys, wx, wy, margen = referencia(esq, 0.0, None)
    dentro = margen > MARGEN
    t = np.clip(wx / 0.25, 0.0, 1.0)
    esperado = t * t * (3 - 2 * t)
    err = np.abs(img[np.ix_(ys, xs)][..., 0] - esperado)[dentro].max()
    ok(float(err) < 0.03, "rampa de solape sobre la imagen deformada: error max %.4f" % err)

    print("8b. malla + posproceso (variantes de salida con efectos)")
    parche = dict(corners=esq30, warp=cil)
    base = uv.pintar(parche)
    uv.st.update({"vignette": 0.8})
    img = uv.pintar(parche)
    visible = base.sum(axis=2) > 0.15
    razon = img.sum(axis=2)[visible] / base.sum(axis=2)[visible]
    ok(float(razon.max()) <= 1.01 and float(razon.min()) >= 0.15, "la viñeta solo oscurece (razon %.2f..%.2f) y deja la geometria"
       % (razon.min(), razon.max()))
    ok(float(razon.min()) < 0.8 and float(np.abs(img - base).max()) > 0.05, "la viñeta se nota sobre la imagen deformada")
    ok(bool((img[~(base.sum(axis=2) > 0.02)].sum(axis=1) < 0.02).all()), "fuera del cuadrilatero sigue negro")
    uv.st.update({"vignette": 0.0, "feedback": 0.6})
    for _ in range(3):                                   # la estela usa la textura de historia de la variante con malla
        img = uv.pintar(parche)
    ok(bool(np.isfinite(img).all()) and float(img.max()) > 0.3, "estela + malla: fotogramas validos")
    uv.st.update({"feedback": 0.0})
    vuelta = uv.pintar(parche)
    ok(float(np.abs(vuelta - base).max()) <= 1.0 / 255 + 1e-9, "sin efectos vuelve a ser identica a la variante de malla")
    ok(float(np.abs(uv.pintar(dict(corners=esq30)) - uv.pintar(dict(corners=esq30, warp=None))).max()) == 0.0,
       "alternar con y sin malla no deja estado en los uniforms")

    print("Q: márgenes y recorte global")
    uv.st.update(dict(left=.1, right=.2, top=.3, bottom=.1, cropStart=.2, cropEnd=.9))
    crop = {"l": .1, "r": .2, "t": .1, "b": .05}
    img = uv.pintar(dict(crop=crop))
    xs = (np.arange(W) + .5) / W
    ys = (np.arange(H) + .5) / H
    x0, x1, y0, y1 = .268, .611, .355, .865
    inside = ((xs > x0) & (xs < x1))[None, :] & ((ys > y0) & (ys < y1))[:, None]
    ok(float(img[~inside].max()) == 0, "márgenes combinados dejan negro fuera")
    expected_x = np.broadcast_to((xs - x0) / (x1 - x0), (H, W))
    expected_y = np.broadcast_to(((ys - y0) / (y1 - y0))[:, None], (H, W))
    error = np.maximum(abs(img[..., 0] - expected_x), abs(img[..., 1] - expected_y))
    ok(float(error[inside].max()) < .01, "el contenido llena el rectángulo de recorte combinado")
    if dir_png:
        from PIL import Image
        Image.fromarray(np.rint(img * 255).astype(np.uint8)).save(os.path.join(dir_png, "proy_recorte_global.png"))

    # Referencia de un píxel: el recorte ocurre antes de la malla, la homografía y la región.
    region = {"x": .2, "y": .1, "w": .7, "h": .6}
    img = uv.pintar(dict(crop=crop, corners=esq30, warp=cil, region=region), keystone=.1)
    px, py = 280, 180
    u, v = (xs[px] - x0) / (x1 - x0), (ys[py] - y0) / (y1 - y0)
    u, v = proyeccion.warp_inverso(cil["cols"], cil["rows"], cil["points"], u, v)
    u, v = proyeccion.aplicar(proyeccion.homografia_inversa(esq30, .1), u, v)
    ref = (.2 + .7 * u, .1 + .6 * v)
    ok(float(np.abs(img[py, px, :2] - ref).max()) < .012,
       "recorte antes de la malla, homografía y región")

    uv.st.update(dict(left=0, right=0, top=0, bottom=0, cropStart=.499, cropEnd=.501))
    img = uv.pintar()
    expected = (xs[320] - .499) / .002
    ok(abs(img[H // 2, 320, 0] - expected) < .013,
       "un recorte inferior al 1 % mantiene su escala")
    uv.st.update(dict(cropStart=.8, cropEnd=.2, feedback=.8))
    img = uv.pintar(dict(testPattern=True, warp=cil))
    ok(float(img.max()) == 0, "intervalo invertido apaga la imagen, incluida la carta y la estela")
    uv.st.update(dict(cropStart=0, cropEnd=1, feedback=0))

    print("Q: calibración de negro y gamma por canal")
    gris = Montaje(gl, "prueba_gris")
    rgb = {"r": 2.0, "g": 1.0, "b": .5}
    black = {"r": .1, "g": .05, "b": .15}
    esperados = np.array([.5 ** 3, .5 ** 1.5, .5 ** .75]) * .8
    img = gris.pintar(dict(gamma=1.5, gammaRGB=rgb, brightness=.8))
    ok(float(np.abs(img[H // 2, W // 2] - esperados).max()) < .01,
       "gamma escalar × RGB y brillo modifican el gris por canal")
    img = gris.pintar(dict(blackLevel=black))
    ok(float(np.abs(img[H // 2, W // 2] - [.55, .525, .575]).max()) < .01,
       "el ajuste de negro también alcanza los medios tonos")
    img = bl.pintar(dict(blackLevel=black))
    ok(float(img[H // 2, W // 2].min()) > .99, "el ajuste de negro conserva el blanco")

    crop = {"l": .1, "r": .1, "t": .1, "b": .1}
    blend = {"l": .25, "r": 0, "t": .2, "b": 0}
    ajustes = dict(blackLevel=black, calibrationPattern="black", crop=crop,
                   blend=blend, testPattern=True, warp=cil)
    img = gris.pintar(ajustes)
    ok(float(np.abs(img[H // 2, W // 2] - list(black.values())).max()) < .006,
       "la carta negra permite ver el nivel elevado fuera del solape")
    ok(float(img[H // 2, W // 5].max()) == 0 and float(img[H // 5, W // 2].max()) == 0,
       "el nivel digital dentro del solape permanece negro en ambos ejes")
    ok(float(img[H // 2, 0].max()) == 0, "la compensación no invade los márgenes")
    gris.st.update({"blackout": True})
    img = gris.pintar(ajustes)
    ok(float(img.max()) == 0, "el blackout también apaga la carta calibrada")
    gris.st.update({"blackout": False})

    region = {"x": .4, "y": 0, "w": .4, "h": 1}
    img = gris.pintar(dict(calibrationPattern="gray", region=region, gammaRGB=rgb, testPattern=True))
    u = .4 + .4 * (W // 2 + .5) / W
    ok(float(np.abs(img[H // 2, W // 2] - [u ** 2, u, u ** .5]).max()) < .01,
       "la rampa gris comparte coordenada del lienzo y gamma con la señal")
    img = gris.pintar(dict(calibrationPattern="rgb"))
    for row, channel in ((H // 6, 0), (H // 2, 1), (5 * H // 6, 2)):
        expected = np.zeros(3)
        expected[channel] = (W // 2 + .5) / W
        ok(float(np.abs(img[row, W // 2] - expected).max()) < .01,
           "la carta RGB aísla el canal %d" % channel)
    if dir_png:
        from PIL import Image
        Image.fromarray(np.rint(img * 255).astype(np.uint8)).save(os.path.join(dir_png, "proy_calibracion_rgb.png"))

    gris.st.update({"feedback": .95, "vignette": .8})
    gris.pintar(dict(calibrationPattern="gray"))
    img = gris.pintar(dict(calibrationPattern="black"))
    ok(float(img.max()) == 0, "la estela no contamina la carta de calibración")
    img = gris.pintar()
    ok(float(img[H // 2, W // 2].min()) > .45, "la carta no contamina la estela del show al salir")

    print("9. errores GL")
    ok(gl.glGetError() == 0, "glGetError == 0")
    if dir_png:
        hoja(dir_png)
    print("todo correcto" if not fallos else "FALLOS: %d" % len(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
