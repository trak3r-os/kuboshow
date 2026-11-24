#!/usr/bin/env python3
"""Verifies with REAL GLES (Mesa/EGL) the projection geometry: corners, keystone, and deformation mesh.

Usage (from live/shaderdesk):
    python3 tools/glproyeccion.py [DIRECTORIO_PNG]

The REAL Renderer paints a shader that encodes the content coordinate in the color (R = u, G = v,
and downward) and is compared, pixel by pixel, with the mathematical reference in Python (proyeccion.py).
Tests:
  1. identity: without corners or mesh, the image is the same as always (R,G = screen coordinate).
  2. almost neutral mesh: the WARP variant of the shader gives the same as the simple one (error < 1 level).
  3. corners: the shader matches the reference homography and the image falls where it was dragged.
  4. keystone: same, with the documented sign semantics.
  5. mesh: the shader matches warp_inverso (and a displaced node makes the content land
     in its place, with the error measured in pixels).
  6. wall at 30 degrees + cylinder: corners + mesh leave a rectangular grid on the simulated wall.
  7. area: the illuminated surface is that of the quadrilateral (shoelace) and the color grade follows.
  8. overlap: the mix ramp is calculated in content coordinate (follows the deformed image).
  9. glGetError == 0 everywhere.
Exits with code 1 if any fail. With DIRECTORIO_PNG, saves images (grid in each case)."""
import math
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import numpy as np                      # noqa: E402

import glshim                           # noqa: E402

W, H = 640, 360                         # the real resolution of the Pi
PASO = 4                                # compares 1 of every STEP pixels on each axis
TOL = 0.02                              # color tolerance (0..1): 8-bit quantization + filtering
MARGEN = 0.012                          # band around the edge of the image that is not compared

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
    """A real Store and Renderer with a test shader; `pintar(patch, keystone)` returns the frame."""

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
        self.espejo = None          # another Mount that repeats each named capture (for the figures in the documentation)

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
    """For each sampled pixel: (xs, ys, wx, wy, margin) from the chain screen -> mesh -> homography."""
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
    """Compares the frame (shader UV) with the reference. Returns the maximum color error in the image."""
    xs, ys, wx, wy, margen = referencia(corners, keystone, warp)
    dentro = margen > MARGEN
    fuera = margen < -MARGEN
    muestra = img[np.ix_(ys, xs)]
    err = np.maximum(np.abs(muestra[..., 0] - wx), np.abs(muestra[..., 1] - wy))
    e_dentro = float(err[dentro].max()) if dentro.any() else 0.0
    e_fuera = float(muestra[fuera].max()) if fuera.any() else 0.0
    ok(e_dentro < tol and e_fuera < 0.02,
       "%s: max error inside %.4f (%.2f px of content), black outside %.3f  [%d + %d samples]"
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


HOJA = (("0_identidad", "No correction"), ("1_esquinas", "4 corners (exact homography)"),
        ("2_keystone_+0.3", "Keystone +0,30"), ("3_nodo", "5x4 mesh, one node moved"),
        ("4_pared30", "Wall at 30 degrees"), ("5_pared30_cilindro", "Wall at 30 degrees + cylinder"))


def hoja(carpeta):
    """Contact sheet 3x2 with the adjustment grid in each case (figure from the documentation)."""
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
    comparar(img, None, 0.0, None, "no corners or mesh")
    # The value at the center of each pixel is (x+0.5)/W: the image does not move even one pixel.
    ok(abs(img[H // 2, W // 4, 0] - (W // 4 + 0.5) / W) < 0.006, "R at x=W/4 is the screen coordinate")

    print("2. almost neutral mesh == no mesh (the WARP variant does not alter anything)")
    casi = proyeccion.nodos_neutros(5, 4)
    casi = {"cols": 5, "rows": 4, "points": [list(p) for p in casi["points"]] if isinstance(casi, dict)
            else [list(p) for p in casi]}
    casi["points"][7] = [1e-6, 0.0]
    ok(proyeccion.warp_activo(casi), "with a minimum displacement the mesh is considered active")
    img_w = uv.pintar(dict(warp=casi))
    dif = np.abs(img_w - img)
    ok(float(dif.max()) <= 1.0 / 255 + 1e-9, "max diff with the simple variant: %.1f levels" % (dif.max() * 255))

    print("3. corners (exact homography)")
    esq = [[0.06, 0.05], [-0.04, 0.02], [-0.07, -0.05], [0.03, -0.08]]
    img = uv.pintar(dict(corners=esq), nombre="1_esquinas")
    comparar(img, esq, 0.0, None, "4 dragged corners")
    # Drag TL to (0.06, 0.05): the content (0,0) should be visible at that pixel (error in screen px).
    q = proyeccion.cuadrilatero(esq)
    for nombre, (qx, qy), (cu, cv) in zip(("TL", "TR", "BR", "BL"), q, ((0, 0), (1, 0), (1, 1), (0, 1))):
        px, py = int(round(qx * W - 0.5)), int(round(qy * H - 0.5))
        px, py = min(max(px, 2), W - 3), min(max(py, 2), H - 3)
        # It searches, within a 3 px environment, the pixel within the image closest to the corner of the content.
        ventana = img[py - 2:py + 3, px - 2:px + 3]
        cerca = np.abs(ventana[..., 0] - cu) + np.abs(ventana[..., 1] - cv)
        ok(float(cerca.min()) < 0.04, "corner %s: the content (%d,%d) falls in (%d,%d) +-2 px" % (nombre, cu, cv, px, py))

    print("4. keystone")
    for k in (0.3, -0.3):
        img = uv.pintar(keystone=k, nombre="2_keystone_%+.1f" % k)
        comparar(img, None, k, None, "keystone %+.1f" % k)
    # k>0: narrows the top edge; with k<0 the bottom.
    sup = uv.pintar(keystone=0.3)
    def ancho(im, fila):
        return int((im[fila, :, :2].sum(axis=1) > 0.02).sum())
    ok(ancho(sup, 3) < ancho(sup, H - 4) * 0.95, "keystone +0.3: top (%d px) narrower than bottom (%d px)"
       % (ancho(sup, 3), ancho(sup, H - 4)))
    inf = uv.pintar(keystone=-0.3)
    ok(ancho(inf, H - 4) < ancho(inf, 3) * 0.95, "keystone -0.3: bottom (%d px) narrower than top (%d px)"
       % (ancho(inf, H - 4), ancho(inf, 3)))
    ext = uv.pintar(dict(corners=[[0.3, 0], [-0.3, 0], [0, 0], [0, 0]]), keystone=0.6)
    ok(float(np.abs(ext - uv.pintar()).max()) < 1e-9 + 1.0 / 255, "combination that crosses corners -> returns to identity")

    print("5. deformation mesh (Catmull-Rom bicubic)")
    for cols, rows in ((3, 3), (5, 4), (9, 9)):
        malla = malla_senoidal(cols, rows, 0.03)
        img = uv.pintar(dict(warp=malla), nombre="3_malla_%dx%d" % (cols, rows))
        comparar(img, None, 0.0, malla, "mesh %dx%d vs Python warp_inverso" % (cols, rows), tol=0.025)
    # The mesh goes through LUT 64x36 (output_gl.MODO_WARP). With amplitude 0.10 (the documented limit of the LUT:
    # bilinear error < 0.5 px, measured in tools/glwarplut.py) must continue to match with Python and with the
    # old variant of uniforms (same frame until 8-bit quantization + 0.5 px of the LUT).
    import output_gl
    ok(output_gl.MODO_WARP == "lut", "the mesh is drawn with the LUT (MODO_WARP = %r)" % (output_gl.MODO_WARP,))
    for cols, rows in ((5, 4), (9, 9)):
        malla = malla_senoidal(cols, rows, 0.10)
        img = uv.pintar(dict(warp=malla), nombre="3_malla_%dx%d_amp10" % (cols, rows))
        comparar(img, None, 0.0, malla, "mesh %dx%d amplitude 0.10 (LUT) vs warp_inverso Python" % (cols, rows), tol=0.025)
        modo, output_gl.MODO_WARP = output_gl.MODO_WARP, True
        try:
            antigua = uv.pintar(dict(warp=malla))
        finally:
            output_gl.MODO_WARP = modo
        dif = float(np.abs(img - antigua).max())
        ok(dif < 0.012, "mesh %dx%d amplitude 0.10: LUT vs old uniforms, max diff %.4f (%.1f px)" % (cols, rows, dif, dif * W))
    # A displaced central node: the center content lands where we drag it.
    pts = [[0.0, 0.0] for _ in range(25)]
    pts[12] = [0.06, -0.04]
    malla = {"cols": 5, "rows": 5, "points": pts}
    img = uv.pintar(dict(warp=malla), nombre="3_nodo")
    px, py = int(round((0.5 + 0.06) * W - 0.5)), int(round((0.5 - 0.04) * H - 0.5))
    err_px = math.hypot((img[py, px, 0] - 0.5) * W, (img[py, px, 1] - 0.5) * H)
    ok(err_px < 6.0, "central node displaced (+0.06,-0.04): the content (0.5,0.5) falls to %.1f px (2 iterations)" % err_px)
    malla_xy = {"cols": 5, "rows": 5, "points": [[0.0, 0.0]] * 25}
    ok(not proyeccion.warp_activo(malla_xy), "neutral mesh = no cost (simple variant)")

    print("6. wall at 30 degrees + cylinder (corners + mesh)")
    # Projector at 30 degrees from the normal: the image on the wall is a homography W; it is pre-compensated with
    # the corners that give W^-1 and the grid must come out rectangular ON THE WALL (not on the projector).
    c30, s30 = math.cos(math.radians(30)), math.sin(math.radians(30))
    def pared(x, y):
        """Projector pixel (0..1) -> position on the wall (0..1), projection with a 30-degree vertical rotation."""
        xc, yc = x - 0.5, y - 0.5
        d = 1.0 + 0.9 * s30 * xc / c30 * 0.55
        return (xc / d / (1.0 + 0.0) + 0.5, yc / d + 0.5)
    # Corners that satisfy wall(corner) = corner of the content (the inverse homography of the wall).
    en_pared = [pared(x, y) for x, y in ((0, 0), (1, 0), (1, 1), (0, 1))]
    # The largest inscribed rectangle in what the projector reaches, centered.
    x0 = max(en_pared[0][0], en_pared[3][0]); x1 = min(en_pared[1][0], en_pared[2][0])
    y0 = max(en_pared[0][1], en_pared[1][1]); y1 = min(en_pared[2][1], en_pared[3][1])
    # Inverse of `pared`: projector pixel for each corner of the wall rectangle.
    def inv_pared(px, py):
        xc, yc = px - 0.5, py - 0.5
        k = s30 / c30 * 0.9 * 0.55
        # px-0.5 = xc/d with d = 1 + k*xc -> xc = (px-.5)/(1-k*(px-.5)); yc = (py-.5)*d
        xp = xc / (1.0 - k * xc)
        d = 1.0 + k * xp
        return (xp + 0.5, yc * d + 0.5)
    esq30 = []
    for (cx, cy), (rx, ry) in zip(((0, 0), (1, 0), (1, 1), (0, 1)), ((x0, y0), (x1, y0), (x1, y1), (x0, y1))):
        sx, sy = inv_pared(rx, ry)
        esq30.append([sx - cx, sy - cy])
    mx = max(abs(v) for c in esq30 for v in c)
    ok(mx <= 0.3, "compensation corners within the UI range (max |d| = %.3f <= 0.3)" % mx)
    img = uv.pintar(dict(corners=esq30), nombre="4_pared30")
    comparar(img, esq30, 0.0, None, "30-degree wall: shader == reference homography")
    # Measurement on the WALL: for each pixel within the image, the wall point wall(p) must be
    # (x0 + u*(x1-x0), y0 + v*(y1-y0)). Error in wall pixels (same scale as the projector).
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
    ok(len(errores) > 500 and e_max < 3.0, "rectangular grid on the wall: avg. error %.2f px, max %.2f px [%d samples]"
       % (e_med, e_max, len(errores)))
    # Cylinder: the curved surface is corrected with the mesh (u' = u + a*sin(pi u)); exact Python reference.
    cil = {"cols": 9, "rows": 3, "points": [[0.045 * math.sin(math.pi * i / 8) * (1 if j == 1 else 0.6), 0.0]
                                             for j in range(3) for i in range(9)]}
    img = uv.pintar(dict(corners=esq30, warp=cil), nombre="5_pared30_cilindro")
    comparar(img, esq30, 0.0, cil, "30-degree wall + cylinder (corners + mesh)", tol=0.03)

    print("7. illuminated area and adjustment card")
    bl = Montaje(gl, "prueba_blanco")
    for etiqueta, parche, ks in (("esquinas", dict(corners=esq), 0.0), ("keystone", {}, 0.35),
                                 ("corners + keystone", dict(corners=esq), -0.2)):
        img = bl.pintar(parche, ks)
        luz = float((img[..., 0] > 0.5).mean())
        esperado = area_quad(parche.get("corners") or [[0, 0]] * 4, ks)
        ok(abs(luz - esperado) < 0.01, "%s: lit area %.4f vs quadrilateral %.4f" % (etiqueta, luz, esperado))
    plano = bl.pintar(dict(testPattern=True))
    carta = bl.pintar(dict(testPattern=True, corners=esq), nombre="6_carta")
    xs, ys, wx, wy, margen = referencia(esq, 0.0, None)
    fuera = margen < -MARGEN
    ok(float(carta[np.ix_(ys, xs)][fuera].max()) < 0.02, "the adjustment card is not painted outside the quadrilateral")
    ok(float(np.abs(carta - plano).max()) > 0.2, "the card follows the deformation (different from the flat)")

    print("8. overlap mask in content coordinates")
    mascara = dict(blend={"l": 0.25, "r": 0.0, "t": 0.0, "b": 0.0}, blendGamma=1.0, blendPower=1.0)
    img = bl.pintar(dict(mascara, corners=esq), nombre="7_mascara")
    xs, ys, wx, wy, margen = referencia(esq, 0.0, None)
    dentro = margen > MARGEN
    t = np.clip(wx / 0.25, 0.0, 1.0)
    esperado = t * t * (3 - 2 * t)
    err = np.abs(img[np.ix_(ys, xs)][..., 0] - esperado)[dentro].max()
    ok(float(err) < 0.03, "overlap ramp over the deformed image: max error %.4f" % err)

    print("8b. mesh + post-process (output variants with effects)")
    parche = dict(corners=esq30, warp=cil)
    base = uv.pintar(parche)
    uv.st.update({"vignette": 0.8})
    img = uv.pintar(parche)
    visible = base.sum(axis=2) > 0.15
    razon = img.sum(axis=2)[visible] / base.sum(axis=2)[visible]
    ok(float(razon.max()) <= 1.01 and float(razon.min()) >= 0.15, "the vignette only darkens (ratio %.2f..%.2f) and leaves the geometry"
       % (razon.min(), razon.max()))
    ok(float(razon.min()) < 0.8 and float(np.abs(img - base).max()) > 0.05, "the vignette is noticeable over the distorted image")
    ok(bool((img[~(base.sum(axis=2) > 0.02)].sum(axis=1) < 0.02).all()), "outside the quad remains black")
    uv.st.update({"vignette": 0.0, "feedback": 0.6})
    for _ in range(3):                                   # the trail uses the history texture of the variant with mesh
        img = uv.pintar(parche)
    ok(bool(np.isfinite(img).all()) and float(img.max()) > 0.3, "trail + mesh: valid frames")
    uv.st.update({"feedback": 0.0})
    vuelta = uv.pintar(parche)
    ok(float(np.abs(vuelta - base).max()) <= 1.0 / 255 + 1e-9, "without effects it becomes identical to the mesh variant")
    ok(float(np.abs(uv.pintar(dict(corners=esq30)) - uv.pintar(dict(corners=esq30, warp=None))).max()) == 0.0,
       "toggling with and without mesh does not leave state in uniforms")

    print("Q: margins and global crop")
    uv.st.update(dict(left=.1, right=.2, top=.3, bottom=.1, cropStart=.2, cropEnd=.9))
    crop = {"l": .1, "r": .2, "t": .1, "b": .05}
    img = uv.pintar(dict(crop=crop))
    xs = (np.arange(W) + .5) / W
    ys = (np.arange(H) + .5) / H
    x0, x1, y0, y1 = .268, .611, .355, .865
    inside = ((xs > x0) & (xs < x1))[None, :] & ((ys > y0) & (ys < y1))[:, None]
    ok(float(img[~inside].max()) == 0, "combined margins leave black outside")
    expected_x = np.broadcast_to((xs - x0) / (x1 - x0), (H, W))
    expected_y = np.broadcast_to(((ys - y0) / (y1 - y0))[:, None], (H, W))
    error = np.maximum(abs(img[..., 0] - expected_x), abs(img[..., 1] - expected_y))
    ok(float(error[inside].max()) < .01, "the content fills the combined crop rectangle")
    if dir_png:
        from PIL import Image
        Image.fromarray(np.rint(img * 255).astype(np.uint8)).save(os.path.join(dir_png, "proy_recorte_global.png"))

    # Pixel reference: the crop occurs before the mesh, homography, and region.
    region = {"x": .2, "y": .1, "w": .7, "h": .6}
    img = uv.pintar(dict(crop=crop, corners=esq30, warp=cil, region=region), keystone=.1)
    px, py = 280, 180
    u, v = (xs[px] - x0) / (x1 - x0), (ys[py] - y0) / (y1 - y0)
    u, v = proyeccion.warp_inverso(cil["cols"], cil["rows"], cil["points"], u, v)
    u, v = proyeccion.aplicar(proyeccion.homografia_inversa(esq30, .1), u, v)
    ref = (.2 + .7 * u, .1 + .6 * v)
    ok(float(np.abs(img[py, px, :2] - ref).max()) < .012,
       "crop before mesh, homography and region")

    uv.st.update(dict(left=0, right=0, top=0, bottom=0, cropStart=.499, cropEnd=.501))
    img = uv.pintar()
    expected = (xs[320] - .499) / .002
    ok(abs(img[H // 2, 320, 0] - expected) < .013,
       "a crop less than 1% maintains its scale")
    uv.st.update(dict(cropStart=.8, cropEnd=.2, feedback=.8))
    img = uv.pintar(dict(testPattern=True, warp=cil))
    ok(float(img.max()) == 0, "inverted interval turns off the image, including the card and the trail")
    uv.st.update(dict(cropStart=0, cropEnd=1, feedback=0))

    print("Q: black level and gamma calibration per channel")
    gris = Montaje(gl, "prueba_gris")
    rgb = {"r": 2.0, "g": 1.0, "b": .5}
    black = {"r": .1, "g": .05, "b": .15}
    esperados = np.array([.5 ** 3, .5 ** 1.5, .5 ** .75]) * .8
    img = gris.pintar(dict(gamma=1.5, gammaRGB=rgb, brightness=.8))
    ok(float(np.abs(img[H // 2, W // 2] - esperados).max()) < .01,
       "scalar gamma × RGB and brightness modify gray per channel")
    img = gris.pintar(dict(blackLevel=black))
    ok(float(np.abs(img[H // 2, W // 2] - [.55, .525, .575]).max()) < .01,
       "the black level adjustment also affects mid-tones")
    img = bl.pintar(dict(blackLevel=black))
    ok(float(img[H // 2, W // 2].min()) > .99, "the black level adjustment preserves white")

    crop = {"l": .1, "r": .1, "t": .1, "b": .1}
    blend = {"l": .25, "r": 0, "t": .2, "b": 0}
    ajustes = dict(blackLevel=black, calibrationPattern="black", crop=crop,
                   blend=blend, testPattern=True, warp=cil)
    img = gris.pintar(ajustes)
    ok(float(np.abs(img[H // 2, W // 2] - list(black.values())).max()) < .006,
       "the black card allows seeing the elevated level outside the overlap")
    ok(float(img[H // 2, W // 5].max()) == 0 and float(img[H // 5, W // 2].max()) == 0,
       "the digital level within the overlap remains black on both axes")
    ok(float(img[H // 2, 0].max()) == 0, "the compensation does not invade the margins")
    gris.st.update({"blackout": True})
    img = gris.pintar(ajustes)
    ok(float(img.max()) == 0, "the blackout also turns off the calibrated card")
    gris.st.update({"blackout": False})

    region = {"x": .4, "y": 0, "w": .4, "h": 1}
    img = gris.pintar(dict(calibrationPattern="gray", region=region, gammaRGB=rgb, testPattern=True))
    u = .4 + .4 * (W // 2 + .5) / W
    ok(float(np.abs(img[H // 2, W // 2] - [u ** 2, u, u ** .5]).max()) < .01,
       "the gray ramp shares canvas coordinates and gamma with the signal")
    img = gris.pintar(dict(calibrationPattern="rgb"))
    for row, channel in ((H // 6, 0), (H // 2, 1), (5 * H // 6, 2)):
        expected = np.zeros(3)
        expected[channel] = (W // 2 + .5) / W
        ok(float(np.abs(img[row, W // 2] - expected).max()) < .01,
           "the RGB card isolates channel %d" % channel)
    if dir_png:
        from PIL import Image
        Image.fromarray(np.rint(img * 255).astype(np.uint8)).save(os.path.join(dir_png, "proy_calibracion_rgb.png"))

    gris.st.update({"feedback": .95, "vignette": .8})
    gris.pintar(dict(calibrationPattern="gray"))
    img = gris.pintar(dict(calibrationPattern="black"))
    ok(float(img.max()) == 0, "the trail does not contaminate the calibration card")
    img = gris.pintar()
    ok(float(img[H // 2, W // 2].min()) > .45, "the card does not contaminate the show trail when exiting")

    print("9. errores GL")
    ok(gl.glGetError() == 0, "glGetError == 0")
    if dir_png:
        hoja(dir_png)
    print("everything correct" if not fallos else "FAILURES: %d" % len(fallos))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
