# Uso: python3 tools/glcheck.py  (compila renderer + shaders en GLES real, Mesa/EGL).
# Compila el fragment shader de renderer.py + un shader de shaders/*.glsl con GLES real via EGL (ctypes).
import sys, types, ctypes as C, glob, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sb = types.ModuleType('shaderbang'); sbl = types.ModuleType('shaderbang.lib'); sbi = types.ModuleType('shaderbang.input')
class Input:
    def __init__(self, *a, **k): pass
sbi.Input = Input; sb.lib = sbl; sb.input = sbi
sys.modules.update({'shaderbang': sb, 'shaderbang.lib': sbl, 'shaderbang.input': sbi})
import renderer
srcs = []
class FakeGL:
    GL_VERTEX_SHADER = 1; GL_FRAGMENT_SHADER = 2; GL_COMPILE_STATUS = 3; GL_LINK_STATUS = 4
    def glCreateShader(s, t): return t
    def glShaderSource(s, sh, src): srcs.append((sh, src))
    def glCompileShader(s, sh): pass
    def glGetShaderiv(s, sh, p): return 1
    def glCreateProgram(s): return 1
    def glAttachShader(s, *a): pass
    def glLinkProgram(s, *a): pass
    def glGetProgramiv(s, *a): return 1
    def glDeleteShader(s, *a): pass
r = renderer.Renderer.__new__(renderer.Renderer); r._gl = FakeGL()
shader_file = sys.argv[1] if len(sys.argv) > 1 else None
main_src = open(shader_file).read() if shader_file else 'void mainImage(out vec4 c, in vec2 f){ c = vec4(f/iResolution.xy,0.,1.); }'
r._build_program(main_src)
egl = C.CDLL('libEGL.so.1'); gles = C.CDLL('libGLESv2.so.2')
for f in ('eglGetDisplay','eglCreateContext','eglCreatePbufferSurface'): getattr(egl,f).restype = C.c_void_p
egl.eglInitialize.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p]; egl.eglChooseConfig.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_int,C.c_void_p]
egl.eglCreateContext.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p,C.c_void_p]; egl.eglCreatePbufferSurface.argtypes=[C.c_void_p,C.c_void_p,C.c_void_p]
egl.eglMakeCurrent.argtypes=[C.c_void_p]*4
dpy = egl.eglGetDisplay(None); mj, mn = C.c_int(), C.c_int(); assert egl.eglInitialize(dpy, C.byref(mj), C.byref(mn)), 'eglInitialize'
egl.eglBindAPI(0x30A0)
cfgattr = (C.c_int * 7)(0x3033, 1, 0x3040, 0x40, 0x3038, 0x3038, 0)  # PBUFFER, ES3
cfgattr = (C.c_int * 9)(0x3033, 1, 0x3040, 0x40, 0x3038)  # pbuffer + ES3 bit, terminated
cfg = C.c_void_p(); n = C.c_int()
egl.eglChooseConfig(dpy, cfgattr, C.byref(cfg), 1, C.byref(n)); assert n.value, 'no config'
ctx = egl.eglCreateContext(dpy, cfg, None, (C.c_int * 3)(0x3098, 3, 0x3038))
surf = egl.eglCreatePbufferSurface(dpy, cfg, (C.c_int * 5)(0x3057, 64, 0x3056, 64) + (C.c_int * 0)() if False else (C.c_int * 6)(0x3057, 64, 0x3056, 64, 0x3038, 0))
assert egl.eglMakeCurrent(dpy, surf, surf, ctx), 'makeCurrent'
gles.glGetString.restype = C.c_char_p; print('GL:', gles.glGetString(0x1F02), gles.glGetString(0x1F01))
ok = True
for st, src in srcs:
    sh = gles.glCreateShader(0x8B31 if st == 1 else 0x8B30)
    b = C.c_char_p(src.encode()); gles.glShaderSource(sh, 1, C.byref(b), None); gles.glCompileShader(sh)
    s = C.c_int(); gles.glGetShaderiv(sh, 0x8B81, C.byref(s))
    if not s.value:
        ln = C.c_int(); gles.glGetShaderiv(sh, 0x8B84, C.byref(ln)); buf = C.create_string_buffer(ln.value + 1)
        gles.glGetShaderInfoLog(sh, ln.value, None, buf); print('FAIL', 'VS' if st == 1 else 'FS', buf.value.decode()); ok = False
    else: print('OK', 'VS' if st == 1 else 'FS')
sys.exit(0 if ok else 1)
