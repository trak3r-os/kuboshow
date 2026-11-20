#!/usr/bin/env python3
"""Compila con GLES REAL (Mesa/EGL por ctypes) todo el GLSL del renderer y de los decks.

Uso (desde live/shaderdesk):
    python3 tools/glcheck.py                  # infraestructura + neon.glsl + shaders/*.glsl
    python3 tools/glcheck.py SHADER.glsl      # ademas (o solo) un shader Shadertoy concreto

Comprueba, con el MISMO codigo que usa el show (decks.compilar_programa):
  - el fragment shader de salida + composicion A/B (output_gl.FRAGMENTO_SALIDA),
  - las fuentes propias: rejilla (grid), marcador y la pasada de fundido de neon,
  - neon.glsl y shaders/*.glsl envueltos en el preambulo Shadertoy de decks.py; los que usan
    iChannel* o directivas `//!` (texturas, video, buffers) se compilan pasada a pasada con el
    preambulo de canales de decks_texture.py (el mismo que usa el show).
Codigo de salida: 1 si falla la infraestructura o un shader pedido por argumento; los shaders
de shaders/*.glsl que no compilan solo dan aviso (en el show caerian al respaldo)."""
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
    compilar("salida + composicion + malla de deformacion (FRAGMENTO_SALIDA_WARP)", vs, output_gl.FRAGMENTO_SALIDA_WARP)
    compilar("salida + composicion + malla por LUT (FRAGMENTO_SALIDA_WARP_LUT)", vs, output_gl.FRAGMENTO_SALIDA_WARP_LUT)
    compilar("fuente grid", vs, decks._GRID_FS)
    compilar("marcador (texture/object/live)", vs, decks._MARCADOR_FS)
    compilar("fundido de neon (blit)", vs, decks._BLIT_FS)
    compilar("respaldo de neon", vs, decks._PREAMBULO_SHADERTOY + decks._RESPALDO_MAIN + "\n")

    def compilar_canales(nombre, fuente, obligatorio):
        """Shader con canales/directivas: una compilacion por pasada (buffers A..D + imagen)."""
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
            print("  OK     %s  (pasadas: %s)" % (nombre, " ".join(decl["orden"])))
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
        print("  FALLO  glGetError = 0x%x" % err)
        fallos += 1
    print("resultado:", "FALLO (%d)" % fallos if fallos else "todo compila")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
