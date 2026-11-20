# Uso: python3 tools/glrender.py SHADER.glsl  -> mide la suma del solape (con un shader uniforme debe dar ~1.0). Con un 2.o argumento (ruta .png) activa la carta de ajuste y guarda la imagen; en ese modo la suma no es valida.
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
surf = egl.eglCreatePbufferSurface(dpy, cfg, (C.c_int * 5)(0x3057, 64, 0x3056, 64) + (C.c_int * 0)() if False else (C.c_int * 6)(0x3057, 400, 0x3056, 225, 0x3038, 0))
assert egl.eglMakeCurrent(dpy, surf, surf, ctx), 'makeCurrent'
gles.glGetString.restype = C.c_char_p; print('GL:', gles.glGetString(0x1F02), gles.glGetString(0x1F01))

W,H=400,225
def prog():
    ids=[]
    for st,src in srcs:
        sh=gles.glCreateShader(0x8B31 if st==1 else 0x8B30); b=C.c_char_p(src.encode()); gles.glShaderSource(sh,1,C.byref(b),None); gles.glCompileShader(sh); ids.append(sh)
    p=gles.glCreateProgram(); [gles.glAttachShader(p,i) for i in ids]; gles.glLinkProgram(p); return p
P=prog(); gles.glUseProgram(P)
vao=C.c_uint(); gles.glGenVertexArrays(1,C.byref(vao)); gles.glBindVertexArray(vao)
gles.glGetUniformLocation.restype=C.c_int
def U(n): return gles.glGetUniformLocation(P,n.encode())
def f4(n,*v): gles.glUniform4f(U(n),*[C.c_float(x) for x in v]) if False else None
gles.glUniform4f.argtypes=[C.c_int]+[C.c_float]*4; gles.glUniform1f.argtypes=[C.c_int,C.c_float]; gles.glUniform3f.argtypes=[C.c_int]+[C.c_float]*3
def render(o):
    gles.glViewport(0,0,W,H)
    gles.glUniform3f(U('iResolution'),W,H,1)
    gles.glUniform4f(U('outRegion'),o['x'],o['y'],o['w'],o['h'])
    gles.glUniform4f(U('outCrop'),*o.get('crop',(0,0,0,0)))
    gles.glUniform4f(U('outBlend'),*o.get('blend',(0,0,0,0)))
    gles.glUniform1f(U('outBlendGamma'),o.get('bg',1)); gles.glUniform1f(U('outBlendPower'),o.get('bp',1))
    gles.glUniform1f(U('outGamma'),1); gles.glUniform1f(U('outBrightness'),1)
    c=o.get('corners',[(0,0)]*4)
    gles.glUniform4f(U('outCorners'),c[0][0],c[0][1],c[1][0],c[1][1]); gles.glUniform4f(U('outCorners2'),c[2][0],c[2][1],c[3][0],c[3][1])
    gles.glUniform1i(U('outTestPattern'),1 if o.get('tp') else 0)
    gles.glDrawArrays(4,0,3); buf=(C.c_ubyte*(W*H*4))(); gles.glReadPixels(0,0,W,H,0x1908,0x1401,buf)
    from PIL import Image
    return Image.frombytes('RGBA',(W,H),bytes(buf)).transpose(Image.FLIP_TOP_BOTTOM)
import sys
A=dict(x=0,y=0,w=.55,h=1,blend=(0,.1/.55,0,0),tp=len(sys.argv)>2); B=dict(x=.45,y=0,w=.55,h=1,blend=(.1/.55,0,0,0),tp=len(sys.argv)>2)
ia,ib=render(A),render(B)
row=H//2; mx=0; mn=9
for cx in range(int(.46*W),int(.54*W)):
    xa=cx/W; va=(ia.getpixel((int((xa)/.55*W) if xa<.55 else W-1,row))[0]/255) if xa<.55 else 0
    xb=(xa-.45)/.55; vb=(ib.getpixel((int(xb*W),row))[0]/255) if 0<=xb<1 else 0
    mx=max(mx,va+vb); mn=min(mn,va+vb)
print('suma en solape: min %.3f max %.3f (ideal 1.0)'%(mn,mx))
from PIL import Image
out=Image.new('RGB',(W*2+10,H),(40,40,40)); out.paste(ia.convert('RGB'),(0,0)); out.paste(ib.convert('RGB'),(W+10,0)); out.save(sys.argv[2] if len(sys.argv)>2 else '/tmp/gl_blend.png')
# recorte y esquinas
C1=dict(x=0,y=0,w=1,h=1,crop=(.1,.1,.2,.2),tp=True,corners=[(.1,.05),(-.1,.0),(0,0),(.0,-.1)])
render(C1).convert('RGB').save('/tmp/gl_crop_corners.png'); print('listo')
