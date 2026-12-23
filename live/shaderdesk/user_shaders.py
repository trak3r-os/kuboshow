"""Imported shaders on disk (<data>/user_shaders) and their compile check.

The GL context belongs to the render thread, so the HTTP thread only queues a source and waits; the
renderer calls `CompileQueue.service` between frames. Nothing here creates GL objects elsewhere."""
import os
import tempfile
import threading
from collections import deque

import catalog

_LOCK = threading.Lock()


def path_for(shader_id):
    """File of an imported shader. ValueError on a bad id, RuntimeError without a data directory."""
    if not isinstance(shader_id, str) or not catalog.USER_ID_RE.fullmatch(shader_id):
        raise ValueError('Invalid imported shader id')
    folder = catalog.user_dir()
    if folder is None:
        raise RuntimeError('This desk has no directory for imported shaders')
    return folder / (shader_id + '.glsl')


def exists(shader_id):
    return os.path.lexists(path_for(shader_id))


def save(shader_id, source, overwrite=False):
    """Writes atomically. FileExistsError unless `overwrite`."""
    path = path_for(shader_id)
    with _LOCK:
        if not overwrite and os.path.lexists(path):
            raise FileExistsError(shader_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        fd, temp = tempfile.mkstemp(dir=path.parent, suffix='.tmp')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8', newline='\n') as stream:
                stream.write(source)
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temp, path)            # replaces a symlink itself, never its target
        except BaseException:
            try:
                os.unlink(temp)
            except OSError:
                pass
            raise
        catalog.touch(shader_id)


def delete(shader_id):
    """False if there is no such imported shader."""
    path = path_for(shader_id)
    with _LOCK:
        try:
            path.unlink()
        except FileNotFoundError:
            return False
    return True


def compile_source(gl, source):
    """Compiles and links like decks.Neon does, then frees the programs. Raises RuntimeError with the log."""
    import decks

    decl = catalog.analizar_fuente(source)
    if decl['dirigido'] or decl['usa_canales']:
        import decks_texture
        plan = decks_texture.Plan(gl, 64, 64, 'import', decl)
        try:
            gl.glDeleteProgram(plan.compilar())
        finally:
            plan.liberar()
    else:
        gl.glDeleteProgram(decks.compilar_programa(gl, decks.VERTICE_PANTALLA,
                                                   decks._PREAMBULO_SHADERTOY + source + '\n'))


class _Job:
    def __init__(self, source):
        self.source = source
        self.done = threading.Event()
        self.error = None


class CompileQueue:
    """`check` from any thread, `service` from the thread that owns the GL context."""

    def __init__(self, compiler=compile_source):
        self._compiler = compiler
        self._lock = threading.Lock()
        self.pending = deque()

    def check(self, source, wait=5.0, compile_wait=30.0):
        """None if the renderer did not compile it in time, else (ok, log)."""
        job = _Job(source)
        with self._lock:
            self.pending.append(job)
        if not job.done.wait(wait):
            with self._lock:
                if job in self.pending:         # never started: nobody is waiting for it any more
                    self.pending.remove(job)
                    return None
            if not job.done.wait(compile_wait):
                return None
        return (job.error is None, job.error or '')

    def service(self, gl):
        """Compiles one queued source. Never raises: a broken shader must not stop the output."""
        with self._lock:
            if not self.pending:
                return
            job = self.pending.popleft()
        try:
            self._compiler(gl, job.source)
        except Exception as error:
            job.error = str(error) or error.__class__.__name__
        finally:
            job.done.set()
