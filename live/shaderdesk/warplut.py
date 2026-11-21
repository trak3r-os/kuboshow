"""LUT de la malla de deformacion horneada con una mini pasada de GPU (RG16F)."""

import proyeccion
import decks_gl
import decks_glsl


_PREAMBULO = """#version 300 es
precision highp float;
#define WARP_ITER %d
""" % int(proyeccion.WARP_ITERACIONES)


def _fuente_fragmento(ancho, alto):
    # Reutiliza EXACTAMENTE el GLSL de la malla del shader de salida.
    try:
        import output_gl
        malla = output_gl._SALIDA_WARP
    except Exception:
        malla = """
uniform vec2 outWarp[81];
uniform ivec2 outWarpN;

vec2 warpNodo(int i, int j) {
    return outWarp[clamp(j, 0, outWarpN.y - 1) * outWarpN.x + clamp(i, 0, outWarpN.x - 1)];
}

vec2 warpCR(vec2 p0, vec2 p1, vec2 p2, vec2 p3, float t) {
    return 0.5 * ((2.0 * p1) + (-p0 + p2) * t + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * t * t
                  + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * t * t * t);
}

vec2 warpDesp(vec2 p) {
    vec2 q = clamp(p, 0.0, 1.0) * vec2(outWarpN - 1);
    ivec2 i0 = min(ivec2(q), outWarpN - 2);
    vec2 t = q - vec2(i0);
    vec2 f[4];
    for (int k = 0; k < 4; k++) {
        int j = i0.y + k - 1;
        f[k] = warpCR(warpNodo(i0.x - 1, j), warpNodo(i0.x, j),
                      warpNodo(i0.x + 1, j), warpNodo(i0.x + 2, j), t.x);
    }
    return warpCR(f[0], f[1], f[2], f[3], t.y);
}

vec2 warpInverso(vec2 s) {
    vec2 u = s;
    for (int k = 0; k < WARP_ITER; k++) u = s - warpDesp(u);
    return u;
}
"""
    cuerpo = """
out vec4 fragColor;

void main() {
    float x = (gl_FragCoord.x - 0.5) / %d.0;
    float y = (gl_FragCoord.y - 0.5) / %d.0;
    fragColor = vec4(warpInverso(vec2(x, y)) - vec2(x, y), 0.0, 1.0);
}
""" % (ancho - 1, alto - 1)
    return _PREAMBULO + malla + cuerpo


class WarpLut:
    def __init__(self, gl, ancho=64, alto=36):
        self.gl = gl
        self.ancho = int(ancho)
        self.alto = int(alto)

        prev_texture = decks_gl._entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))
        prev_draw = decks_gl._entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        prev_read = decks_gl._entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        tex = gl.glGenTextures(1)
        tex = int(tex)
        gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
        gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RG16F, self.ancho, self.alto, 0,
                        gl.GL_RG, gl.GL_FLOAT, None)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
        gl.glBindTexture(gl.GL_TEXTURE_2D, prev_texture)
        self.texture = tex

        fbo = gl.glGenFramebuffers(1)
        fbo = int(fbo)
        gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
        gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0,
                                  gl.GL_TEXTURE_2D, tex, 0)
        estado = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
        gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, prev_draw)
        gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, prev_read)
        if estado != gl.GL_FRAMEBUFFER_COMPLETE:
            decks_gl._borrar(gl, "Framebuffers", fbo)
            decks_gl._borrar(gl, "Textures", tex)
            raise RuntimeError("FBO incompleto (0x%x)" % int(estado))
        self.fbo = fbo

        self.programa = None
        self._loc_warp = None
        self._loc_n = None

    def _programa(self):
        if self.programa is None:
            vs = decks_glsl.VERTICE_PANTALLA
            fs = _fuente_fragmento(self.ancho, self.alto)
            prog = decks_gl.compilar_programa(self.gl, vs, fs)
            self.programa = int(prog)
            self._loc_warp = self.gl.glGetUniformLocation(self.programa, "outWarp")
            self._loc_n = self.gl.glGetUniformLocation(self.programa, "outWarpN")
        return self.programa

    def bake(self, cols, rows, puntos):
        gl = self.gl
        cols = int(cols)
        rows = int(rows)

        # Aplanar la malla (fila-mayor), rellena con ceros hasta 81 nodos.
        plano = [0.0] * (81 * 2)
        for j in range(rows):
            for i in range(cols):
                k = j * cols + i
                idx = 2 * k
                if idx + 1 < len(plano):
                    plano[idx] = float(puntos[k][0])
                    plano[idx + 1] = float(puntos[k][1])

        # Estado GL actual. GL_DRAW_FRAMEBUFFER_BINDING no existe en el shim:
        # el FBO de dibujo es el mismo que GL_FRAMEBUFFER_BINDING.
        fbo_draw = decks_gl._entero(gl.glGetIntegerv(gl.GL_FRAMEBUFFER_BINDING))
        fbo_read = decks_gl._entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        vp = gl.glGetIntegerv(gl.GL_VIEWPORT)
        vp = (int(vp[0]), int(vp[1]), int(vp[2]), int(vp[3]))
        prog_actual = decks_gl._entero(gl.glGetIntegerv(gl.GL_CURRENT_PROGRAM))
        vao = decks_gl._entero(gl.glGetIntegerv(gl.GL_VERTEX_ARRAY_BINDING))
        unidad = decks_gl._entero(gl.glGetIntegerv(gl.GL_ACTIVE_TEXTURE))
        blend = decks_gl._entero(gl.glGetIntegerv(gl.GL_BLEND))

        tex_enlazadas = []
        for u in range(6):
            gl.glActiveTexture(gl.GL_TEXTURE0 + u)
            tex_enlazadas.append(decks_gl._entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D)))
        gl.glActiveTexture(unidad)

        try:
            prog = self._programa()
            gl.glUseProgram(prog)
            gl.glUniform2fv(self._loc_warp, 81, plano)
            gl.glUniform2i(self._loc_n, cols, rows)

            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self.fbo)
            gl.glViewport(0, 0, self.ancho, self.alto)
            gl.glDisable(gl.GL_BLEND)
            gl.glBindVertexArray(0)
            gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
        finally:
            # Restaurar estado GL.
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, fbo_draw)
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, fbo_read)
            gl.glViewport(vp[0], vp[1], vp[2], vp[3])
            gl.glUseProgram(prog_actual)
            gl.glBindVertexArray(vao)
            for u in range(6):
                gl.glActiveTexture(gl.GL_TEXTURE0 + u)
                gl.glBindTexture(gl.GL_TEXTURE_2D, tex_enlazadas[u])
            gl.glActiveTexture(unidad)
            if blend:
                gl.glEnable(gl.GL_BLEND)
            else:
                gl.glDisable(gl.GL_BLEND)

    def destroy(self):
        gl = self.gl
        if self.programa is not None:
            gl.glDeleteProgram(self.programa)
            self.programa = None
        decks_gl._borrar(gl, "Framebuffers", self.fbo)
        decks_gl._borrar(gl, "Textures", self.texture)
        self.fbo = 0
        self.texture = 0
