#!/usr/bin/env python3
"""Numeric checks of decks A/B with GLES REAL (Desk/EGL, no Pi GPU).

Usage (from live/shaderdesk):
    python3 tools/gldecks.py --antes RUTA_COPIA_ANTERIOR [--salida DIR] [--solo a,b,c,d,e]

  a  mix=0 is the same as the previous renderer (backup in --antes), for
     neon.glsl and shaders/*.glsl, with identity output, tonal adjustments (overlap, gamma, brightness,
     color correction) and geometry (crop, corners, region).
  b  deckB=grid with mix=1 is the grid alone, it is seen as a grid and reacts to hue/level/speed.
  c  mix=0.5 with add/screen/multiply (and normal) matches the expected calculation from A and B
     rendered separately; additionally, the number of drawing passes (efficiency) is counted.
  d  shader change without jump: no black frame, with fade, with broken shader, with broken startup.
  e  mix at the extremes does not draw the other deck and A==B is not duplicated (drawing passes).

Exits with code 0 if everything passes. Images are saved in --salida (default system
temporary directory)."""
import argparse
import glob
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

W, H = 640, 360
SALIDA = tempfile.gettempdir()
fallos = []


def informar(ok, texto):
    print(("  OK    " if ok else "  FALLO ") + texto)
    if not ok:
        fallos.append(texto)


def guardar(nombre, *imagenes):
    """Horizontally combines several images (arrays HxWx3 uint8/int) and saves them."""
    tiras = [np.clip(i, 0, 255).astype(np.uint8) for i in imagenes]
    sep = np.full((tiras[0].shape[0], 6, 3), 60, np.uint8)
    partes = []
    for k, t in enumerate(tiras):
        if k:
            partes.append(sep)
        partes.append(t)
    ruta = os.path.join(SALIDA, nombre)
    Image.fromarray(np.concatenate(partes, axis=1)).save(ruta)
    return ruta


# ---------------------------------------------------------------------------------------
# Assembly utilities
# ---------------------------------------------------------------------------------------
def fuente_glsl(ident):
    """As Neon._load: shaders/<id>.glsl and, if not, <raiz>/<id>.glsl (for the old renderer
    that only knew how to look in shaders/)."""
    if ident in SINTETICOS:
        return SINTETICOS[ident]
    for carpeta in (os.path.join(RAIZ, "shaders"), RAIZ):
        ruta = os.path.join(carpeta, ident + ".glsl")
        if os.path.isfile(ruta):
            with open(ruta) as f:
                return f.read()
    raise FileNotFoundError(ident)


def ids_shaders():
    ids = ["neon"]
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "shaders", "*.glsl"))):
        ids.append(os.path.splitext(os.path.basename(ruta))[0])
    return ids


def nuevo_store(**params):
    import show
    st = show.Store()
    base = {"text": "", "hue": 0.3, "level": 0.7, "speed": 1.0}
    base.update(params)
    shader = base.pop("shader", "neon")
    st.update(base)
    st.set_shader(shader)
    return st


def salida_base():
    import model
    o = model._default_output()
    o.pop("name")
    return o


def poner_salida(st, **cambios):
    parche = salida_base()
    parche.update(cambios)
    st.output({"action": "set", "index": 0, "patch": parche})


class Banco:
    """A renderer (new or old) over the real GL with a sequence of frames."""

    def __init__(self, gl, store, modulo=None, preparar=None):
        self.gl, self.st = gl, store
        self.r = glshim.crear_renderer(gl, store, 0, modulo, preparar)
        self.n = 0
        self.r.render(0, 0.0)                 # the first frame sets the origin of time

    def pintar(self, t, n=None):
        self.n = self.n + 1 if n is None else n
        self.gl.llamadas.clear()
        self.r.render(self.n, t)
        self.dibujos = self.gl.llamadas.count("draw")
        img = glshim.leer(self.gl)
        return np.asarray(img).astype(np.int16)

    def liberar(self):
        d = getattr(self.r, "_decks", None)
        if d is not None:
            d.liberar()


def estadisticas(a, b):
    d = np.abs(a - b)
    return int(d.max()), float(d.mean()), float((d > 2).mean())


# ---------------------------------------------------------------------------------------
# a) mix=0 == renderer anterior
# ---------------------------------------------------------------------------------------
# Synthetic soft shaders (not in shaders/): an analytical ramp that allows to require
# strict equality also with crop/corners/region, because the bilinear resampling of a
# linear function is exact.
SINTETICOS = {
    "gradiente_prueba": """
void mainImage(out vec4 c, in vec2 f) {
    vec2 uv = f / iResolution.xy;
    c = vec4(uv.x, uv.y, 0.5 + 0.4 * sin(uv.x * 3.0 + uv.y), 1.0);
}
""",
}

CONFIGS_A = [
    ("identidad", {}),
    ("tonal", dict(blend={"l": 0.15, "r": 0.1, "t": 0.0, "b": 0.08}, blendGamma=2.2, blendPower=1.5,
                   gamma=1.4, brightness=0.8, testPattern=True)),
    # The corners are no longer bilinear but an exact homography: there is no "previous renderer" with which
    # compare them pixel by pixel; they are verified against the Python reference in tools/glproyeccion.py.
    ("geometria", dict(crop={"l": 0.05, "r": 0.1, "t": 0.04, "b": 0.06},
                       region={"x": 0.1, "y": 0.0, "w": 0.7, "h": 1.0})),
]
TIEMPOS = (2.0, 3.3, 4.6)
SATURADO = 250          # channel of the frame 'identity' from which the original could have been > 1


def fraccion_mayor(a, b, umbral=2):
    return float((np.abs(a - b) > umbral).mean())


def prueba_a(gl, antes, ids):
    import decks
    print("\n[a] mix=0 against the previous renderer (%s)" % antes)
    antiguo = glshim.cargar_modulo_antiguo(antes)

    def preparar(r):
        r._load_shader_source = fuente_glsl

    cargar_original = decks.Neon._cargar
    decks.Neon._cargar = lambda self, ident: (SINTETICOS[ident] if ident in SINTETICOS
                                              else cargar_original(self, ident))
    try:
        primero = True
        for ident in list(ids) + sorted(SINTETICOS):
            st = nuevo_store(shader=ident, deckA="neon", deckB="grid", mix=0.0)
            try:
                viejo = Banco(gl, st, antiguo, preparar)
            except Exception as e:
                print("  --    %-24s does not compile in the previous renderer (%s): it is omitted"
                      % (ident, str(e).splitlines()[0][:70]))
                continue
            nuevo = Banco(gl, st)
            sat = {}
            for nombre, cambios in CONFIGS_A:
                poner_salida(st, **cambios)
                maxs, medias, frac, nsat = 0, 0.0, 0.0, 0.0
                pares = []
                for k, t in enumerate(TIEMPOS):
                    ia, ib = viejo.pintar(t), nuevo.pintar(t)
                    pares.append((ia, ib))
                    if nombre == "identidad":
                        sat[k] = ib >= SATURADO
                    if nombre == "tonal":
                        # a channel that the shader left > 1 is cropped when saving the deck in RGBA8
                        # BEFORE gamma/brightness: only compared where there was no clipping
                        libre = ~sat[k]
                        d = np.abs(ia - ib)[libre]
                        nsat = max(nsat, 1.0 - float(libre.mean()))
                        mx, md, fr = int(d.max()), float(d.mean()), float((d > 2).mean())
                    else:
                        mx, md, _ = estadisticas(ia, ib)
                        fr = fraccion_mayor(ia, ib)
                    maxs, medias, frac = max(maxs, mx), max(medias, md), max(frac, fr)
                if nombre == "identidad":
                    ok, criterio = frac <= 0.0005 and medias <= 0.05, "px>2 niveles <=0.05%"
                elif nombre == "tonal":
                    ok, criterio = frac <= 0.0005 and medias <= 0.1, "no cropped: px>2 levels <=0.05%"
                elif ident in SINTETICOS:
                    ok, criterio = maxs <= 3, "max<=3"
                else:
                    ok, criterio = True, "informative: resampling changes fine detail"
                extra = " (channels clipped %.1f%%)" % (100 * nsat) if nombre == "tonal" else ""
                informar(ok, "%-24s %-10s dif. max %3d, media %.3f, px>2 niveles %.4f%%%s [%s]"
                         % (ident, nombre, maxs, medias, 100 * frac, extra, criterio))
                if primero and nombre != "identidad" or ident == "neon" or ident in SINTETICOS:
                    ia, ib = pares[0]
                    guardar("a_%s_%s.png" % (ident, nombre), ia, ib, np.abs(ia - ib) * 8)
            if gl.glGetError():
                informar(False, "%s: glGetError not equal to 0" % ident)
            primero = False
            viejo.liberar()
            nuevo.liberar()
    finally:
        decks.Neon._cargar = cargar_original


# ---------------------------------------------------------------------------------------
# b) deckB=grid with mix=1
# ---------------------------------------------------------------------------------------
def leer_fbo(gl, fbo):
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    datos = gl.glReadPixels(0, 0, W, H, gl.GL_RGBA, gl.GL_UNSIGNED_BYTE)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, 0)
    a = np.frombuffer(datos, np.uint8).reshape(H, W, 4)[::-1, :, :3]
    return a.astype(np.int16)


def rejilla_directa(gl, hue, level, speed, tiempo):
    """Draws decks.Grid by hand in its own FBO and returns its pixels (without renderer)."""
    import decks
    vao = gl.glGenVertexArrays(1)
    gl.glBindVertexArray(vao)
    g = decks.Grid()
    g.init(gl, W, H)
    ctx = decks.Contexto(gl, W, H)
    ctx.fbo, ctx.tex = decks.crear_fbo(gl, W, H)
    ctx.tiempo, ctx.ahora, ctx.frame, ctx.n = tiempo, tiempo, 1, 1
    ctx.params = {"hue": hue, "level": level, "speed": speed}
    ctx.hue, ctx.level, ctx.speed = hue, level, speed
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, ctx.fbo)
    gl.glViewport(0, 0, W, H)
    g.render(ctx)
    img = leer_fbo(gl, ctx.fbo)
    g.release()
    gl.glBindVertexArray(0)
    return img


def prueba_b(gl):
    print("\n[b] deckB=grid, mix=1")
    st = nuevo_store(shader="neon", deckA="neon", deckB="grid", mix=0.0, hue=0.3, level=0.7, speed=1.0)
    b = Banco(gl, st)
    ia = b.pintar(2.0, 1)
    d0 = b.dibujos
    st.update({"mix": 1.0})
    ib = b.pintar(2.0, 1)
    d1 = b.dibujos
    directo = rejilla_directa(gl, 0.3, 0.7, 1.0, 2.0)
    mx, md, _ = estadisticas(ib, directo)
    informar(mx <= 1, "mix=1 == rejilla sola (dif. max %d, media %.3f)" % (mx, md))
    mx2, md2, _ = estadisticas(ia, ib)
    informar(md2 > 15, "the grid is distinguishable from the neon (avg. diff %.1f)" % md2)
    informar(float(ib.std()) > 20, "the grid has content (std. dev %.1f)" % float(ib.std()))
    informar(d0 == 2 and d1 == 2, "mix=0 and mix=1 draw 1 deck + the final pass (passes %d and %d)" % (d0, d1))
    rs = st.state()["render"]
    informar(rs["decks"]["B"]["activa"] == "grid" and rs["decks"]["A"]["activa"] == "neon"
             and rs["decks"]["B"]["renderiza"] and not rs["decks"]["A"]["renderiza"],
             "/api/state: A=%s (renderiza=%s), B=%s (renderiza=%s)"
             % (rs["decks"]["A"]["activa"], rs["decks"]["A"]["renderiza"],
                rs["decks"]["B"]["activa"], rs["decks"]["B"]["renderiza"]))
    guardar("b_neon_vs_rejilla.png", ia, ib, directo)

    # reaccion a hue / level / speed
    st.update({"hue": 0.0})
    i_h0 = b.pintar(2.0, 1)
    st.update({"hue": 0.5})
    i_h5 = b.pintar(2.0, 1)
    m0, m5 = i_h0.reshape(-1, 3).mean(axis=0), i_h5.reshape(-1, 3).mean(axis=0)
    informar(float(np.abs(m0 - m5).max()) > 2, "hue changes the average color: %s -> %s" % (np.round(m0, 1), np.round(m5, 1)))
    st.update({"hue": 0.3, "level": 0.1})
    i_l1 = b.pintar(2.0, 1)
    st.update({"level": 1.0})
    i_l9 = b.pintar(2.0, 1)
    informar(abs(i_l9.mean() - i_l1.mean()) > 2, "level changes the average brightness: %.1f -> %.1f" % (i_l1.mean(), i_l9.mean()))
    st.update({"level": 0.7, "speed": 1.0})
    i_s_a = b.pintar(2.5, 1)
    i_s_b = b.pintar(3.5, 1)
    informar(estadisticas(i_s_a, i_s_b)[1] > 1, "speed=1 animates the grid (average diff between instances %.2f)" % estadisticas(i_s_a, i_s_b)[1])
    st.update({"speed": 0.0})
    i_q_a = b.pintar(4.5, 1)
    i_q_b = b.pintar(6.5, 1)
    informar(estadisticas(i_q_a, i_q_b)[0] <= 1, "speed=0 freezes it (max diff %d)" % estadisticas(i_q_a, i_q_b)[0])
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# c) mixes to intermediate mix against the expected calculation
# ---------------------------------------------------------------------------------------
def prueba_c(gl):
    import decks
    print("\n[c] intermediate mix with normal / add / screen / multiply")
    st = nuevo_store(shader="neon", deckA="neon", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    ia = b.pintar(2.0, 1)
    st.update({"mix": 1.0})
    ib = b.pintar(2.0, 1)
    a, bb = ia / 255.0, ib / 255.0
    casos = [("normal", 0.5), ("add", 0.5), ("screen", 0.5), ("multiply", 0.5),
             ("normal", 0.25), ("add", 0.25), ("screen", 0.75), ("multiply", 0.25)]
    for blend, mix in casos:
        st.update({"mix": mix, "blend": blend})
        real = b.pintar(2.0, 1)
        dib = b.dibujos
        esperado = np.clip(decks.componer_referencia(a, bb, mix, blend), 0.0, 1.0) * 255.0
        mx = float(np.abs(real - esperado).max())
        mr, me = real.reshape(-1, 3).mean(axis=0), esperado.reshape(-1, 3).mean(axis=0)
        informar(mx <= 2.0 and float(np.abs(mr - me).max()) <= 0.5 and dib == 3,
                 "%-8s mix=%.2f  actual mean %s  expected %s  max diff %.2f  passes %d"
                 % (blend, mix, np.round(mr, 2), np.round(me, 2), mx, dib))
        if mix == 0.5:
            guardar("c_%s.png" % blend, ia, ib, real, esperado)
    # extremes: with any blend, mix=0 is A and mix=1 is B
    for blend in ("add", "screen", "multiply"):
        st.update({"blend": blend, "mix": 0.0})
        r0 = b.pintar(2.0, 1)
        st.update({"mix": 1.0})
        r1 = b.pintar(2.0, 1)
        informar(estadisticas(r0, ia)[0] <= 1 and estadisticas(r1, ib)[0] <= 1,
                 "%-8s mix=0 == A and mix=1 == B (max diff %d and %d)" % (blend, estadisticas(r0, ia)[0], estadisticas(r1, ib)[0]))
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# e) efficiency: drawing passes
# ---------------------------------------------------------------------------------------
def prueba_e(gl):
    print("\n[e] efficiency: draw passes per frame")
    st = nuevo_store(shader="neon", deckA="neon", deckB="grid", mix=0.0)
    b = Banco(gl, st)
    b.pintar(1.0)
    casos = [("mix=0 (only A)", {"mix": 0.0}, 2), ("mix=1 (B only)", {"mix": 1.0}, 2),
             ("mix=0.5 (A and B)", {"mix": 0.5}, 3)]
    for nombre, parche, esperadas in casos:
        st.update(parche)
        b.pintar(1.1)
        informar(b.dibujos == esperadas, "%-18s %d pasadas (esperadas %d)" % (nombre, b.dibujos, esperadas))
    st.update({"deckA": "grid", "deckB": "grid", "mix": 0.5, "blend": "normal"})
    ia = b.pintar(1.2)
    informar(b.dibujos == 2, "grid in A and B with normal: %d passes (the source is drawn once)" % b.dibujos)
    st.update({"blend": "add"})
    ib = b.pintar(1.2)
    informar(b.dibujos == 2, "grid in A and B with add: %d passes (one shared texture)" % b.dibujos)
    esperado = np.clip(ia * 2.0, 0, 255)
    informar(np.abs(ib - esperado).max() <= 2, "grid+grid with add == 2*grid (max diff %.1f)" % float(np.abs(ib - esperado).max()))
    rs = st.state()["render"]
    vivas = sorted(b.r._decks._ent)
    informar(vivas == ["grid"], "the unused neon is released (live sources: %s)" % vivas)
    informar(gl.glGetError() == 0, "glGetError == 0")
    b.liberar()


# ---------------------------------------------------------------------------------------
# d) shader change without jump
# ---------------------------------------------------------------------------------------
def prueba_d(gl, otro):
    import decks
    print("\n[d] shader change without jump (neon -> %s)" % otro)
    st = nuevo_store(shader="neon", deckA="neon", deckB="grid", mix=0.0, speed=1.0)
    b = Banco(gl, st)
    t = 0.0
    previos = []
    for _ in range(12):
        t += 0.04
        previos.append(b.pintar(t))
    media_vieja = float(previos[-1].mean())

    st.set_shader(otro)
    t += 0.04
    primero = b.pintar(t)
    informar(estadisticas(primero, previos[-1])[1] < 1.0,
             "first frame after change == last of old shader (avg. diff. %.3f)" % estadisticas(primero, previos[-1])[1])
    medias = [float(primero.mean())]
    secuencia = [primero]
    for _ in range(14):                         # 0.56 s at 25 fps: the fade lasts 0.3 s
        t += 0.04
        img = b.pintar(t)
        secuencia.append(img)
        medias.append(float(img.mean()))
    media_nueva = medias[-1]
    saltos = [estadisticas(secuencia[i], secuencia[i + 1])[1] for i in range(len(secuencia) - 1)]
    informar(min(medias) > 0.3 * min(media_vieja, media_nueva),
             "no black frame: minimum average brightness %.1f (old %.1f, new %.1f)" % (min(medias), media_vieja, media_nueva))
    informar(estadisticas(secuencia[0], secuencia[-1])[1] > 5, "the new shader ends on screen (avg. diff. start-end %.1f)" % estadisticas(secuencia[0], secuencia[-1])[1])
    informar(max(saltos) < 2.5 * np.median(saltos) + 8,
             "smooth transition: maximum jump between frames %.1f (median %.1f)" % (max(saltos), float(np.median(saltos))))
    informar(st.state()["render"]["fuentes"]["neon"]["shader"] == otro, "state: active shader = %s" % otro)
    guardar("d_transicion.png", previos[-1], secuencia[0], secuencia[3], secuencia[6], secuencia[-1])

    # broken shader: the old one is kept, without black, with the error in the state
    original = decks.Neon._cargar
    decks.Neon._cargar = lambda s, ident: ("void mainImage(out vec4 c, in vec2 f){ c = vec4(1.0) + ; }"
                                           if ident == "roto_prueba" else original(s, ident))
    try:
        st.set_shader("roto_prueba")
        vistos = []
        for _ in range(8):
            t += 0.04
            vistos.append(b.pintar(t))
        e = st.state()["render"]["fuentes"]["neon"]
        informar(e["shader"] == otro and e["pedido"] == "roto_prueba" and e["error"], "broken shader: continues %s and the error remains in the state" % e["shader"])
        print("        logged error: %s" % str(e["error"]).replace("\n", " ")[:110])
        informar(st.state()["render"]["error"] is not None, "the error goes to render.error of /api/state")
        informar(min(float(v.mean()) for v in vistos) > 0.3 * media_nueva, "broken shader: no black frame (min brightness %.1f)" % min(float(v.mean()) for v in vistos))
        st.set_shader("neon")
        t += 0.04
        b.pintar(t)
        e = st.state()["render"]["fuentes"]["neon"]
        informar(e["shader"] == "neon" and not e["error"], "recovery: back to neon and the error is cleared")
        informar(gl.glGetError() == 0, "glGetError == 0")
    finally:
        decks.Neon._cargar = original
    b.liberar()

    # startup with broken shader: visible backup, not black
    decks.Neon._cargar = lambda s, ident: "void mainImage(out vec4 c, in vec2 f){ c = ; }"
    try:
        st2 = nuevo_store(shader="roto_prueba", deckA="neon", deckB="grid", mix=0.0)
        b2 = Banco(gl, st2)
        img = b2.pintar(0.5)
        e = st2.state()["render"]["fuentes"]["neon"]
        informar(e["shader"] == "(respaldo)" and float(img.mean()) > 5,
                 "startup with broken shader: backup on screen (average brightness %.1f, shader '%s')" % (float(img.mean()), e["shader"]))
        b2.liberar()
    finally:
        decks.Neon._cargar = original


def main():
    global SALIDA
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--antes", help="folder with previous renderer.py (for test a)")
    ap.add_argument("--salida", default=SALIDA, help="output images directory")
    ap.add_argument("--solo", default="a,b,c,d,e", help="tests to run, separated by commas")
    ap.add_argument("--shaders", default="", help="shader ids for test a (default neon and shaders/*.glsl)")
    ap.add_argument("--otro", default="ring_twister", help="shader that is changed in test d")
    args = ap.parse_args()
    SALIDA = args.salida
    os.makedirs(SALIDA, exist_ok=True)
    gl = glshim.abrir(W, H)
    print("GL:", gl.descripcion)
    glshim.instalar_shaderbang()
    quiero = set(args.solo.split(","))
    if "a" in quiero:
        if not args.antes:
            ap.error("the test a needs --antes")
        ids = [s for s in args.shaders.split(",") if s] or ids_shaders()
        prueba_a(gl, args.antes, ids)
    if "b" in quiero:
        prueba_b(gl)
    if "c" in quiero:
        prueba_c(gl)
    if "d" in quiero:
        prueba_d(gl, args.otro)
    if "e" in quiero:
        prueba_e(gl)
    print("\nImagenes en", SALIDA)
    if fallos:
        print("%d checks FAILED" % len(fallos))
        sys.exit(1)
    print("everything correct")


if __name__ == "__main__":
    main()
