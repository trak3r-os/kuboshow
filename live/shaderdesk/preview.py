import io
import threading
from concurrent.futures import ThreadPoolExecutor

def _jpeg(width, height, pixels):
    from PIL import Image

    image = Image.frombytes("RGBA", (width, height), pixels)
    image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM).convert("RGB")
    buffer = io.BytesIO()
    image.save(buffer, format="JPEG", quality=70)
    return buffer.getvalue()


class Preview:
    """Programa una lectura de salida y codifica cada JPEG fuera del hilo GL."""

    def __init__(self, cadence=5):
        self._cadence = cadence
        self._lock = threading.Lock()
        self._enabled = False
        self._version = 0
        self._sequence = 0
        self._error = None
        self._jpeg = None
        self._generation = 0
        self._pending = False
        self._executor = None
        self._closed = False

    @property
    def enabled(self):
        return self._enabled

    def status(self):
        with self._lock:
            return {"enabled": self._enabled, "version": self._version, "error": self._error}

    def jpeg(self):
        with self._lock:
            return self._jpeg

    def set_enabled(self, enabled):
        if not isinstance(enabled, bool):
            raise TypeError("enabled debe ser bool")
        with self._lock:
            if self._closed or enabled == self._enabled:
                return
            self._enabled = enabled
            self._generation += 1
            self._version = 0
            self._error = None
            self._jpeg = None
            if enabled and self._executor is None:
                self._executor = ThreadPoolExecutor(max_workers=1)

    def capture(self, frame, read_pixels):
        with self._lock:
            if not self._enabled or frame % self._cadence != 0 or self._pending:
                return
            self._pending = True
            generation = self._generation
            executor = self._executor

        try:
            width, height, pixels = read_pixels()
        except Exception as exc:
            with self._lock:
                if generation == self._generation:
                    self._error = str(exc)
                self._pending = False
            return

        def work():
            try:
                data = _jpeg(width, height, pixels)
            except Exception as exc:
                with self._lock:
                    if generation == self._generation:
                        self._error = str(exc)
                    self._pending = False
                return
            with self._lock:
                if generation == self._generation and self._enabled:
                    self._jpeg = data
                    self._sequence += 1
                    self._version = self._sequence
                    self._error = None
                self._pending = False

        with self._lock:
            if generation != self._generation:
                self._pending = False
                return
            executor.submit(work)

    def close(self):
        with self._lock:
            self._closed = True
            self._generation += 1
            self._enabled = False
            self._version = 0
            self._error = None
            self._jpeg = None
            executor = self._executor
            self._executor = None
        if executor is not None:
            executor.shutdown(wait=True)
