"""Shared OpenGL utilities for the Desk and decks."""

def _texto(log):
    if isinstance(log, bytes):
        return log.decode("utf-8", "replace")
    return str(log)


def compilar_shader(gl, fuente, tipo):
    """Compiles a shader; raises RuntimeError with the log if it fails."""
    shader = gl.glCreateShader(tipo)
    gl.glShaderSource(shader, fuente)
    gl.glCompileShader(shader)
    if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
        log = _texto(gl.glGetShaderInfoLog(shader))
        gl.glDeleteShader(shader)
        raise RuntimeError("shader compile failed: " + log)
    return shader


def compilar_programa(gl, fuente_vertice, fuente_fragmento):
    """Compiles and links a program; raises RuntimeError if something fails (without leaving GL garbage).
    With the renderer's gl (program_pool.PooledGL) a program that was let go of is handed out again."""
    pool = getattr(gl, "program_pool", None)
    if type(pool).__name__ != "ProgramPool":      # a plain or fake gl
        return _enlazar(gl, fuente_vertice, fuente_fragmento)
    key = (fuente_vertice, fuente_fragmento)
    programa = pool.take(key)
    if programa is None:
        pool.building = True
        try:
            programa = _enlazar(gl, fuente_vertice, fuente_fragmento)
        finally:
            pool.building = False
        pool.keep(programa, key)
    return programa


def _enlazar(gl, fuente_vertice, fuente_fragmento):
    vs = compilar_shader(gl, fuente_vertice, gl.GL_VERTEX_SHADER)
    try:
        fs = compilar_shader(gl, fuente_fragmento, gl.GL_FRAGMENT_SHADER)
    except Exception:
        gl.glDeleteShader(vs)
        raise
    programa = gl.glCreateProgram()
    gl.glAttachShader(programa, vs)
    gl.glAttachShader(programa, fs)
    gl.glLinkProgram(programa)
    ok = gl.glGetProgramiv(programa, gl.GL_LINK_STATUS)
    log = "" if ok else _texto(gl.glGetProgramInfoLog(programa))
    gl.glDeleteShader(vs)
    gl.glDeleteShader(fs)
    if not ok:
        gl.glDeleteProgram(programa)
        raise RuntimeError("program link failed: " + log)
    return programa


def _entero(valor):
    """glGetIntegerv returns a scalar or a 1-element array depending on the PyOpenGL version."""
    try:
        return int(valor[0])
    except (TypeError, IndexError):
        return int(valor)


def _borrar(gl, nombre, ident):
    """glDeleteTextures / glDeleteFramebuffers: PyOpenGL supports multiple signatures; both are tested."""
    fn = getattr(gl, "glDelete" + nombre, None)
    if fn is None or not ident:
        return
    try:
        fn([ident])
    except Exception:
        try:
            fn(1, [ident])
        except Exception:
            pass


def crear_textura(gl, ancho, alto):
    """RGBA8 texture width x height, linear filter, clamped edges (no data)."""
    tex = gl.glGenTextures(1)
    gl.glBindTexture(gl.GL_TEXTURE_2D, tex)
    gl.glTexImage2D(gl.GL_TEXTURE_2D, 0, gl.GL_RGBA8, ancho, alto, 0,
                    gl.GL_RGBA, gl.GL_UNSIGNED_BYTE, None)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_S, gl.GL_CLAMP_TO_EDGE)
    gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_WRAP_T, gl.GL_CLAMP_TO_EDGE)
    gl.glBindTexture(gl.GL_TEXTURE_2D, 0)
    return tex


def crear_fbo(gl, ancho, alto):
    """FBO with an RGBA8 texture as color. Returns (fbo, texture). Leaves the FBO bound."""
    tex = crear_textura(gl, ancho, alto)
    fbo = gl.glGenFramebuffers(1)
    gl.glBindFramebuffer(gl.GL_FRAMEBUFFER, fbo)
    gl.glFramebufferTexture2D(gl.GL_FRAMEBUFFER, gl.GL_COLOR_ATTACHMENT0, gl.GL_TEXTURE_2D, tex, 0)
    estado = gl.glCheckFramebufferStatus(gl.GL_FRAMEBUFFER)
    if estado != gl.GL_FRAMEBUFFER_COMPLETE:
        _borrar(gl, "Framebuffers", fbo)
        _borrar(gl, "Textures", tex)
        raise RuntimeError("FBO incompleto (0x%x)" % int(estado))
    return fbo, tex


def _fijar_viewport(gl, vp):
    gl.glViewport(int(vp[0]), int(vp[1]), int(vp[2]), int(vp[3]))
