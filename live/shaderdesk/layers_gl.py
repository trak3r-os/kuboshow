"""Composites independent RGBA sources through the common deck renderer."""

from decks import Decks, VERTICE_PANTALLA
from decks_gl import crear_fbo, compilar_programa, _entero, _borrar, _fijar_viewport
from effects import active, uses_history
from post_gl import PostProcess
from layer_shaders import BLEND_SHADER, FX_SHADER


class LayerCompositor:
    def __init__(self, gl, width, height, msaa=None, registro=None):
        self.gl = gl
        self.width = int(width)
        self.height = int(height)
        self.msaa = msaa
        self.registro = registro

        self._decks = {}
        self._fbo_a = None
        self._tex_a = None
        self._fbo_b = None
        self._tex_b = None
        self._blend_prog = None
        self._blend_loc = {}
        self._vao = None

        self._fx = {}
        self._sources = {}
        self._times = {}

    def _deck(self, layer_id):
        d = self._decks.get(layer_id)
        if d is None:
            d = Decks(self.gl, self.width, self.height, registro=self.registro, msaa=self.msaa)
            self._decks[layer_id] = d
        return d

    def _loc(self, prog, name):
        loc = self._blend_loc.get(name)
        if loc is None:
            loc = self.gl.glGetUniformLocation(prog, name)
            self._blend_loc[name] = loc
        return loc

    def _ensure_blend(self):
        gl = self.gl
        if self._blend_prog is not None:
            return
        old_draw = _entero(gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING))
        old_read = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        old_vp = gl.glGetIntegerv(gl.GL_VIEWPORT)
        try:
            self._fbo_a, self._tex_a = crear_fbo(gl, self.width, self.height)
            self._fbo_b, self._tex_b = crear_fbo(gl, self.width, self.height)
            self._blend_prog = compilar_programa(gl, VERTICE_PANTALLA, BLEND_SHADER)
        finally:
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, old_draw)
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, old_read)
            _fijar_viewport(gl, old_vp)

    def _ensure_vao(self, vao):
        if vao is not None:
            return vao
        if self._vao is None:
            self._vao = self.gl.glGenVertexArrays(1)
        return self._vao

    def _fx_for(self, layer_id, enabled):
        if not enabled:
            self._release_fx(layer_id)
            return None
        entry = self._fx.get(layer_id)
        if entry is None:
            fbo, tex = crear_fbo(self.gl, self.width, self.height)
            post = PostProcess(self.gl, FX_SHADER, self.width, self.height)
            entry = (fbo, tex, post)
            self._fx[layer_id] = entry
        return entry

    def _release_fx(self, layer_id):
        entry = self._fx.pop(layer_id, None)
        if entry is None:
            return
        fbo, tex, post = entry
        _borrar(self.gl, "Framebuffers", fbo)
        _borrar(self.gl, "Textures", tex)
        post.release()

    def render(self, params, tiempo, ahora, frame, vao=None):
        gl = self.gl
        layers = params.get("_layers") or []
        base_params = dict(params)
        base_params.pop("_layers", None)
        base_params.pop("_clip_path", None)
        base_params.pop("_musical_clip", None)

        self._ensure_blend()
        vao_id = self._ensure_vao(vao)

        old_draw = _entero(gl.glGetIntegerv(gl.GL_DRAW_FRAMEBUFFER_BINDING))
        old_read = _entero(gl.glGetIntegerv(gl.GL_READ_FRAMEBUFFER_BINDING))
        old_vp = gl.glGetIntegerv(gl.GL_VIEWPORT)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        old_tex0 = _entero(gl.glGetIntegerv(gl.GL_TEXTURE_BINDING_2D))

        masks = {}
        try:
            gl.glBindVertexArray(vao_id)
            _fijar_viewport(gl, (0, 0, self.width, self.height))

            # ping-pong accumulation
            gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, self._fbo_a)
            gl.glClearBufferfv(gl.GL_COLOR, 0, [0.0, 0.0, 0.0, 0.0])
            cur_fbo, cur_tex = self._fbo_b, self._tex_b
            prev_fbo, prev_tex = self._fbo_a, self._tex_a

            remaining = {layer["id"] for layer in layers if layer["enabled"]}
            for lid in self._decks.keys() - remaining:
                self._decks.pop(lid).liberar()
                self._release_fx(lid)
                self._sources.pop(lid, None)
                self._times.pop(lid, None)

            for layer in layers:
                if not layer["enabled"]:
                    continue
                lid = layer["id"]
                opacity = float(layer.get("opacity", 1.0))
                blend = str(layer.get("blend", "normal"))
                mask = layer.get("mask")

                deck = self._deck(lid)
                lp = dict(base_params)
                lp.update(layer.get("params", {}))
                if "_clip_path" in layer:
                    lp["_clip_path"] = layer["_clip_path"]
                if "_musical_clip" in layer:
                    lp["_musical_clip"] = layer["_musical_clip"]
                if layer.get("source") == "particles":
                    lp["deckA"] = "neon"
                    lp["shader"] = "layer_particles"
                else:
                    lp["deckA"] = layer.get("source", "neon")
                    if layer.get("shader"):
                        lp["shader"] = layer["shader"]
                lp["mix"] = 0.0
                lp["deckB"] = "object"
                lp["blend"] = "normal"

                source = (lp["deckA"], lp.get("shader") if lp["deckA"] == "neon" else None,
                          lp.get("_clip_path") if lp["deckA"] == "live" else None)
                if source != self._sources.get(lid):
                    self._release_fx(lid)
                    self._sources[lid] = source

                clock = tiempo
                if "speed" in layer["params"]:
                    last, clock = self._times.get(lid, (ahora, tiempo))
                    clock += lp["speed"] * max(0.0, ahora - last)
                    self._times[lid] = (ahora, clock)
                else:
                    self._times.pop(lid, None)
                gl.glActiveTexture(gl.GL_TEXTURE0)
                res = deck.renderizar(lp, clock, ahora, frame, vao_id)
                src_tex = res.tex_a

                enabled_fx = active(layer["params"])
                fx_entry = self._fx_for(lid, enabled_fx)
                if fx_entry is not None:
                    fbo, tex, post = fx_entry
                    prog, uniforms, _ = post.program(enabled_fx)

                    def loc(name):
                        if name not in uniforms:
                            uniforms[name] = gl.glGetUniformLocation(prog, name)
                        return uniforms[name]

                    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
                    gl.glUseProgram(prog)
                    gl.glBindVertexArray(vao_id)
                    gl.glActiveTexture(gl.GL_TEXTURE0)
                    gl.glBindTexture(gl.GL_TEXTURE_2D, src_tex)
                    gl.glUniform1i(loc("deckA"), 0)
                    gl.glUniform3f(loc("iResolution"), self.width, self.height, 1.0)
                    post.bind(enabled_fx, layer["params"], frame, loc)
                    gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)
                    if uses_history(enabled_fx):
                        post.capture()
                    src_tex = tex

                masks[lid] = src_tex

                if opacity <= 0.0:
                    continue

                mask_tex = None
                invert = False
                mask_mode = 0
                if mask:
                    mid = mask.get("layer")
                    invert = bool(mask.get("invert", False))
                    ch = mask.get("channel", "alpha")
                    mask_mode = 1 if ch == "alpha" else 2
                    mask_tex = masks.get(mid)
                    if mask_tex is None:
                        if invert:
                            mask_tex = None
                            mask_mode = 0
                            invert = False
                        else:
                            continue

                blend_idx = {"normal": 0, "add": 1, "screen": 2, "multiply": 3}.get(blend, 0)

                gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, cur_fbo)
                gl.glUseProgram(self._blend_prog)
                gl.glBindVertexArray(vao_id)
                gl.glActiveTexture(gl.GL_TEXTURE0)
                gl.glBindTexture(gl.GL_TEXTURE_2D, prev_tex)
                gl.glUniform1i(self._loc(self._blend_prog, "backdrop"), 0)
                gl.glActiveTexture(gl.GL_TEXTURE1)
                gl.glBindTexture(gl.GL_TEXTURE_2D, src_tex)
                gl.glUniform1i(self._loc(self._blend_prog, "foreground"), 1)
                gl.glActiveTexture(gl.GL_TEXTURE2)
                if mask_tex is not None:
                    gl.glBindTexture(gl.GL_TEXTURE_2D, mask_tex)
                else:
                    gl.glBindTexture(gl.GL_TEXTURE_2D, src_tex)
                gl.glUniform1i(self._loc(self._blend_prog, "maskSource"), 2)
                gl.glUniform1f(self._loc(self._blend_prog, "opacity"), opacity)
                gl.glUniform1i(self._loc(self._blend_prog, "blendMode"), blend_idx)
                gl.glUniform1i(self._loc(self._blend_prog, "maskMode"), mask_mode)
                gl.glUniform1i(self._loc(self._blend_prog, "invertMask"), 1 if invert else 0)
                gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

                prev_fbo, prev_tex = cur_fbo, cur_tex
                cur_fbo, cur_tex = (self._fbo_b, self._tex_b) if cur_fbo == self._fbo_a else (self._fbo_a, self._tex_a)

            return prev_tex
        finally:
            gl.glBindFramebuffer(gl.GL_DRAW_FRAMEBUFFER, old_draw)
            gl.glBindFramebuffer(gl.GL_READ_FRAMEBUFFER, old_read)
            _fijar_viewport(gl, old_vp)
            gl.glActiveTexture(gl.GL_TEXTURE0)
            gl.glBindTexture(gl.GL_TEXTURE_2D, old_tex0)

    def reset_history(self):
        for _, _, post in self._fx.values():
            post.reset()

    def release(self):
        for lid in list(self._fx):
            self._release_fx(lid)
        for d in self._decks.values():
            d.liberar()
        self._decks.clear()
        self._sources.clear()
        self._times.clear()
        self._blend_loc.clear()
        if self._blend_prog is not None:
            self.gl.glDeleteProgram(self._blend_prog)
            self._blend_prog = None
        _borrar(self.gl, "Framebuffers", self._fbo_a)
        _borrar(self.gl, "Framebuffers", self._fbo_b)
        _borrar(self.gl, "Textures", self._tex_a)
        _borrar(self.gl, "Textures", self._tex_b)
        self._fbo_a = self._fbo_b = self._tex_a = self._tex_b = None
        if self._vao is not None:
            self.gl.glDeleteVertexArrays(1, [self._vao])
            self._vao = None

    def estado(self):
        decks = {}
        fuentes = {}
        errores = []
        for lid, d in self._decks.items():
            st = d.estado()
            row = st["decks"]["A"]
            decks[lid] = dict(row, activa=lid, source=row["activa"])
            fuentes[lid] = st["fuentes"].get(row["activa"], {})
            if st.get("error"):
                errores.append(st["error"])
        return {
            "decks": decks,
            "fuentes": fuentes,
            "modo": "layers",
            "mix": 0.0,
            "blend": "normal",
            "error": errores[0] if errores else None,
        }
