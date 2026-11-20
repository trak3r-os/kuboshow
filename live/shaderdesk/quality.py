from collections import namedtuple

Profile = namedtuple("Profile", ["scale", "msaa", "text_depth"])

VALID_SCALES = (1.0, 0.85, 0.67, 0.5)
VALID_MSAA = (None, 0, 2, 4)
AUTO_PROFILES = (
    Profile(1.0, None, 1.0),
    Profile(0.85, 2, 0.75),
    Profile(0.67, 0, 0.5),
    Profile(0.5, 0, 0.25),
)


def _is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def validate_quality(raw):
    if not isinstance(raw, dict):
        raise ValueError("La calidad debe ser un diccionario.")
    allowed = {"mode", "scale", "msaa", "textDepth"}
    unknown = set(raw) - allowed
    if unknown:
        raise ValueError("Campos no válidos en la calidad: %s" % ", ".join(sorted(unknown)))

    mode = raw.get("mode", "manual")
    if mode not in ("manual", "auto"):
        raise ValueError("El modo debe ser 'manual' o 'auto'.")

    scale = raw.get("scale", 1.0)
    if not _is_number(scale) or scale not in VALID_SCALES:
        raise ValueError("La escala debe ser uno de: 1, 0.85, 0.67, 0.5.")

    msaa = raw.get("msaa", None)
    if msaa is not None and (type(msaa) is not int or msaa not in VALID_MSAA):
        raise ValueError("MSAA debe ser predeterminado, 0, 2 o 4.")

    text_depth = raw.get("textDepth", 1.0)
    if not _is_number(text_depth) or not .25 <= text_depth <= 1:
        raise ValueError("La profundidad de texto debe estar entre 0.25 y 1.")

    return {"mode": mode, "scale": scale, "msaa": msaa, "textDepth": text_depth}


DEFAULT_QUALITY = validate_quality({})


class Governor:
    """Mide el intervalo real entre fotogramas y ajusta la calidad por ventanas."""

    def __init__(self, window=25, lower_windows=2, raise_windows=4):
        self.window = window
        self.lower_windows = lower_windows
        self.raise_windows = raise_windows
        self._raise_need = raise_windows
        self.config = DEFAULT_QUALITY
        self.profile = AUTO_PROFILES[0]
        self.stats = None
        self._last_start = None
        self._reset_window()

    def _reset_window(self):
        self._level = 0
        self._raise_need = self.raise_windows
        self._since_move = 0
        self._raised = False
        self._intervals = 0
        self._sum = 0.
        self._slow = self._fast = 0

    def configure(self, config):
        if config == self.config:
            return
        self.config = config
        self._reset_window()
        self.profile = (
            AUTO_PROFILES[0] if config["mode"] == "auto"
            else Profile(config["scale"], config["msaa"], config["textDepth"])
        )

    def record(self, start):
        previous, self._last_start = self._last_start, start
        if previous is None:
            return False
        elapsed = start - previous
        if not 0 < elapsed <= 2:
            self._intervals = self._slow = self._fast = 0
            self._sum = 0.
            return False
        self._intervals += 1
        self._sum += elapsed
        if self._intervals < self.window:
            return False
        fps = self.window / self._sum
        self.stats = {"fps": fps, "ms": 1000 / fps}
        self._sum = 0.
        self._intervals = 0
        if self.config["mode"] == "auto":
            self._adjust(fps)
        return True

    def _adjust(self, fps):
        """Baja pronto y sube con retroceso: si una subida falla enseguida, la siguiente espera el doble."""
        self._since_move += 1
        self._slow = self._slow + 1 if fps < 23 else 0
        self._fast = self._fast + 1 if fps >= 24.5 else 0
        if self._since_move >= 4 * self._raise_need:
            self._raise_need = self.raise_windows
        if self._slow >= self.lower_windows:
            if self._raised and self._since_move <= self.lower_windows + 2:
                self._raise_need = min(2 * self._raise_need, 16 * self.raise_windows)
            self._level = min(len(AUTO_PROFILES) - 1, self._level + 1)
            self._slow = self._since_move = 0
            self._raised = False
        elif self._fast >= self._raise_need and self._level:
            self._level -= 1
            self._fast = self._since_move = 0
            self._raised = True
        self.profile = AUTO_PROFILES[self._level]
