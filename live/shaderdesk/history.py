from collections import deque
from functools import wraps


class Gesture(str):
    """A group that lasts as long as its drag on a canvas, however long the pauses."""


class EditHistory:
    """Undo/Redo history for a VJ Project."""

    def __init__(self, clock, limit=30):
        self._clock = clock
        self._undo = deque(maxlen=limit)
        self._redo = deque(maxlen=limit)
        self._last_group = None
        self._last_time = None

    def record(self, before, group=None):
        """Logs a real edit. Groups consecutive edits of the same group."""
        now = self._clock()
        same = group is not None and group == self._last_group and self._last_time is not None
        if not same or (now - self._last_time > .35 and not isinstance(group, Gesture)):
            self._undo.append(before)
        self._redo.clear()
        self._last_group, self._last_time = group, now

    def step(self, action, current):
        """Returns the previous or next revision, if it exists."""
        if action not in ("undo", "redo"):
            raise ValueError("Invalid history action")
        self._last_group = self._last_time = None
        source, dest = (self._undo, self._redo) if action == "undo" else (self._redo, self._undo)
        if not source:
            return None
        dest.append(current)
        return source.pop()

    def state(self):
        """Boolean state of the history."""
        return {"undo": bool(self._undo), "redo": bool(self._redo)}


def document_edit(group=None, skip=None):
    """Decorator that captures before/after and logs real edits."""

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
