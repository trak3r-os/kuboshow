"""Loop modes of the deck clips (ping-pong and crossfade): limits, memory budget and
frame blending used by the decoder thread of decks_texture."""
import threading

try:
    import numpy as np
except ImportError:          # the ffmpeg backend works without numpy; only the crossfade needs it
    np = None

MODES = ("loop", "pingpong", "crossfade")
FADE_MIN, FADE_MAX, FADE_DEFAULT = 0.1, 1.5, 0.5

# Ping-pong keeps every decoded frame of the loop region in memory.
PINGPONG_CAP = 24 * 1024 * 1024          # per decoder: 170 frames of 256x144, 6.8 s at 25 fps
PINGPONG_TOTAL = 48 * 1024 * 1024        # for all the decoders of the process


class _Budget:
    def __init__(self):
        self.used = 0
        self._lock = threading.Lock()

    def reserve(self, nbytes):
        with self._lock:
            if self.used + nbytes > PINGPONG_TOTAL:
                return False
            self.used += nbytes
            return True

    def release(self, nbytes):
        with self._lock:
            self.used -= nbytes


BUDGET = _Budget()


def pingpong_limit(width, height, fps):
    """Longest loop region (seconds) that ping-pong can hold at that frame size."""
    return (PINGPONG_CAP // (width * height * 4)) / fps


def fade_frames(fade, span, fps):
    """Frames of the dissolve: never more than half of the loop region."""
    fade = min(max(fade, FADE_MIN), FADE_MAX)
    return min(int(round(fade * fps)), int(round(span * fps)) // 2)


def can_blend():
    return np is not None


def blend(end, start, weight):
    """A new RGBA frame: `end` dissolved into `start` (weight 0 = end, 1 = start)."""
    w = int(round(weight * 256))
    a = np.frombuffer(end, np.uint8).astype(np.uint16)
    a *= 256 - w
    b = np.frombuffer(start, np.uint8).astype(np.uint16)
    b *= w
    a += b
    a >>= 8
    return a.astype(np.uint8)


def reflect(index, count):
    """Frame shown at `index` of an endless forward/backward run over `count` frames
    (the two end frames are not repeated)."""
    if count < 2:
        return 0
    index %= 2 * count - 2
    return index if index < count else 2 * count - 2 - index
