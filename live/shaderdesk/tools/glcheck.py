#!/usr/bin/env python3
"""Compiles with REAL GLES (Mesa/EGL via ctypes) all the GLSL of the renderer and the decks.

Usage (from live/shaderdesk):
    python3 tools/glcheck.py                  # infrastructure + neon.glsl + shaders/*.glsl
    python3 tools/glcheck.py SHADER.glsl      # also (or only) a specific Shadertoy shader

Checks, with the SAME code used by the show (decks.compilar_programa):
  - the output fragment shader + A/B composition (output_gl.FRAGMENTO_SALIDA),
  - the own sources: grid, marker and the neon fade pass,
  - the sample imports of test_shader_import.py, converted by shader_import,
  - neon.glsl and shaders/*.glsl wrapped in the Shadertoy preamble of decks.py; those that use
    iChannel* or `//!` directives (textures, video, buffers) are compiled pass by pass with the
    preamble of channels from decks_texture.py (the same used by the show).
Exit code: 1 if the infrastructure fails or a shader requested by argument; shaders
from shaders/*.glsl that do not compile only give a warning (in the show they would fall back)."""
import glob
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
RAIZ = os.path.dirname(AQUI)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)

import glshim                           # noqa: E402


def main():
    gl = glshim.abrir(64, 64)
    print("GL:", gl.descripcion)
    glshim.instalar_shaderbang()
    import decks
    import output_gl
    import renderer
    import scene_gl
    import scenes

    fallos = 0

    def compilar(nombre, vs, fs, obligatorio=True):
        nonlocal fallos
        try:
            gl.glDeleteProgram(decks.compilar_programa(gl, vs, fs))
            print("  OK     %s" % nombre)
        except Exception as e:
            fallos += obligatorio
            print("  %s %s\n         %s" % ("FALLO " if obligatorio else "AVISO ", nombre, str(e).strip().replace("\n", "\n         ")[:600]))

    print("infraestructura")
    vs = decks.VERTICE_PANTALLA
    compilar("salida + composicion (output_gl.FRAGMENTO_SALIDA)", vs, output_gl.FRAGMENTO_SALIDA)
    compilar("output + composition + deformation mesh (FRAGMENTO_SALIDA_WARP)", vs, output_gl.FRAGMENTO_SALIDA_WARP)
    compilar("output + composition + mesh by LUT (FRAGMENTO_SALIDA_WARP_LUT)", vs, output_gl.FRAGMENTO_SALIDA_WARP_LUT)
    compilar("fuente grid", vs, decks._GRID_FS)
    compilar("marcador (texture/object/live)", vs, decks._MARCADOR_FS)
    compilar("neon fade (blit)", vs, decks._BLIT_FS)
    for style in scenes.TRANSITIONS[1:]:
        compilar("scene transition " + style, vs, scene_gl.transition_source(style))
    compilar("neon backup", vs, decks._PREAMBULO_SHADERTOY + decks._RESPALDO_MAIN + "\n")

    def compilar_canales(nombre, fuente, obligatorio):
        """Shader with channels/directives: one compilation per pass (buffers A..D + image)."""
        import catalog
        import decks_texture
        decl = catalog.analizar_fuente(fuente)
        problemas = catalog.validar(decl)
        if problemas:
            compilar(nombre, vs, "#error " + "; ".join(problemas), obligatorio)
            return
        plan = decks_texture.Plan(gl, 64, 64, "glcheck", decl)
        try:
            gl.glDeleteProgram(plan.compilar())
            print("  OK     %s  (passes: %s)" % (nombre, " ".join(decl["orden"])))
        except Exception as e:
            nonlocal fallos
            fallos += obligatorio
            print("  %s %s\n         %s" % ("FALLO " if obligatorio else "AVISO ", nombre,
                                          str(e).strip().replace("\n", "\n         ")[:600]))
        finally:
            plan.liberar()

    def revisar(ruta, obligatorio):
        import catalog
        with open(ruta) as f:
            fuente = f.read()
        nombre = os.path.relpath(ruta, RAIZ) if ruta.startswith(RAIZ) else ruta
        decl = catalog.analizar_fuente(fuente)
        if decl["dirigido"] or decl["usa_canales"]:
            compilar_canales(nombre, fuente, obligatorio)
        else:
            compilar(nombre, vs, decks._PREAMBULO_SHADERTOY + fuente + "\n", obligatorio)

    print("imported samples (shader_import)")
    import shader_import
    from test_shader_import import SAMPLES
    for nombre, fuente in SAMPLES.items():
        compilar("import " + nombre, vs, decks._PREAMBULO_SHADERTOY + shader_import.convert(fuente, nombre).source + "\n")

    print("shaders Shadertoy")
    pedidos = [a for a in sys.argv[1:] if not a.startswith("-")]
    if pedidos:
        for ruta in pedidos:
            revisar(ruta, True)
    else:
        rutas = [os.path.join(RAIZ, "neon.glsl")] + sorted(glob.glob(os.path.join(RAIZ, "shaders", "*.glsl")))
        for ruta in rutas:
            revisar(ruta, os.path.basename(ruta) == "neon.glsl")
    err = gl.glGetError()
    if err:
        print("  FAIL   glGetError = 0x%x" % err)
        fallos += 1
    print("resultado:", "FAIL (%d)" % fallos if fallos else "everything compiles")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
