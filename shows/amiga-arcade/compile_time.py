"""Runs on the Pi, apart from the desk: compile_time.py <shader.glsl> ...: how long the wall would stand still the first
time each shader is drawn (link + first draw), and what a frame of it costs at the size the show uses. Mesa's disk
cache is left out. The wall is not touched, but the GPU is shared with it: the frame times are an upper limit."""
import os
import sys
import time

os.environ["MESA_SHADER_CACHE_DISABLE"] = "true"
os.environ.setdefault("EGL_PLATFORM", "surfaceless")
os.environ.setdefault("PYOPENGL_PLATFORM", "egl")
APP = os.path.expanduser(os.environ.get("KUBOSHOW_APP", "~/kuboshow/live/shaderdesk"))
sys.path[:0] = [APP, APP + "/tools"]
import glshim                                                                          # noqa: E402

W, H = 536, 402
gl = glshim.abrir(W, H)
print(gl.descripcion, flush=True)
glshim.instalar_shaderbang()
import catalog                                                                         # noqa: E402
import decks_texture                                                                   # noqa: E402

for path in sys.argv[1:]:
    declared = catalog.analizar_fuente(open(path).read())
    plan = decks_texture.Plan(gl, W, H, "time", declared)
    t0 = time.monotonic()
    program = plan.compilar()
    t1 = time.monotonic()
    gl.glUseProgram(program)
    gl.glViewport(0, 0, W, H)
    gl.glDrawArrays(0x0004, 0, 3)
    gl.glFinish()
    t2 = time.monotonic()
    cost = []
    for seconds, opening in ((10.0, 0.9), (10.0, 0.05)):        # inside a 36 s opening, and past a 2 s one
        for name, value in (("mando3", opening), ("hue", .1), ("level", 1.0), ("mando1", .5)):
            gl.glUniform1f(gl.glGetUniformLocation(program, name), value)
        gl.glUniform1i(gl.glGetUniformLocation(program, "iFrame"), int(seconds * 30))
        gl.glUniform3f(gl.glGetUniformLocation(program, "iResolution"), W, H, 1.0)
        gl.glFinish()
        t3 = time.monotonic()
        for _ in range(12):
            gl.glDrawArrays(0x0004, 0, 3)
            gl.glFinish()
        cost.append((time.monotonic() - t3) / 12 * 1000)
    print("%-24s link %6.2f s   first draw %6.2f s   a frame: opening %5.1f ms, after it %5.1f ms"
          % (os.path.basename(path), t1 - t0, t2 - t1, *cost), flush=True)
    plan.liberar()
