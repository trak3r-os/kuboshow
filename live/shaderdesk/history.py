from collections import deque
from functools import wraps


class EditHistory:
    """Historial de deshacer/rehacer para un proyecto VJ."""

    def __init__(self, clock, limit=30):
        self._clock = clock
        self._undo = deque(maxlen=limit)
        self._redo = deque(maxlen=limit)
        self._last_group = None
        self._last_time = None

    def record(self, before, group=None):
        """Registra una edición real. Agrupa ediciones consecutivas del mismo grupo."""
        now = self._clock()
        same = group is not None and group == self._last_group and self._last_time is not None
        if not same or now - self._last_time > .35:
            self._undo.append(before)
        self._redo.clear()
        self._last_group, self._last_time = group, now

    def step(self, action, current):
        """Devuelve la revisión anterior o siguiente, si existe."""
        if action not in ("undo", "redo"):
            raise ValueError("Acción de historial no válida")
        self._last_group = self._last_time = None
        source, dest = (self._undo, self._redo) if action == "undo" else (self._redo, self._undo)
        if not source:
            return None
        dest.append(current)
        return source.pop()

    def state(self):
        """Estado booleano del historial."""
        return {"undo": bool(self._undo), "redo": bool(self._redo)}


def document_edit(group=None, skip=None):
    """Decorador que captura antes/después y registra ediciones reales."""

    def decorator(method):
        @wraps(method)
        def wrapper(self, *args, **kwargs):
            if skip is not None and skip(self, *args, **kwargs):
                return method(self, *args, **kwargs)
            with self._lock:
                before = self._edit_snapshot()
                result = method(self, *args, **kwargs)
                if self._edit_changed(before):
                    key = group(self, *args, **kwargs) if group is not None else None
                    self._history.record(before, key)
                if isinstance(result, dict) and "schema" in result:
                    result["history"] = self._history.state()
                return result
        return wrapper

    return decorator
