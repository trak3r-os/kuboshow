"""How much moves in front of the camera and around where, from a coarse grid of its brightness (pure Python)."""
import time

NOISE = 5.0             # difference of brightness (0..255) a camera makes by itself


class MotionTracker:
    def __init__(self, grid_w=32, grid_h=18):
        self.grid_w = grid_w
        self.grid_h = grid_h
        self.size = (grid_w, grid_h)
        self.smoothed = 0.0
        self.centre = (0.5, 0.5)            # x, y of the first row downwards: it stays where the last movement was
        self.mask = b'\x00' * (grid_w * grid_h)
        self._before = None
        self._shape = None
        self._at = None

    def _grid(self, data, width, height, channels):
        if not data or len(data) < width * height * channels:
            raise ValueError("Invalid picture")
        columns = [int((x + 0.5) * width / self.grid_w) * channels for x in range(self.grid_w)]
        rows = [int((y + 0.5) * height / self.grid_h) * width * channels for y in range(self.grid_h)]
        if channels == 1:
            return [data[row + column] for row in rows for column in columns]
        return [(77 * data[at] + 150 * data[at + 1] + 29 * data[at + 2]) >> 8
                for row in rows for column in columns for at in (row + column,)]

    def update(self, data, width, height, now=None, channels=4):
        """Smoothed share of the picture that moves, 0..1. `channels`: 4 for RGBA, 1 for a plane of brightness."""
        now = time.monotonic() if now is None else now
        grid = self._grid(data, width, height, channels)
        before, shape = self._before, self._shape
        elapsed = now - self._at if self._at is not None else 0.0
        self._before, self._shape, self._at = grid, (width, height, channels), now
        if before is None or shape != self._shape:
            self.smoothed = 0.0
            return 0.0
        changes = [a - b for a, b in zip(grid, before)]
        whole = sorted(changes)[len(changes) // 2]      # the light of the room changing is not movement
        self.mask = bytes(255 if abs(change - whole) > NOISE else 0 for change in changes)
        moving = [index for index, value in enumerate(self.mask) if value]
        share = min(1.0, max(0.01, elapsed) * 10.0)
        self.smoothed += (len(moving) / len(grid) - self.smoothed) * share
        if len(moving) >= 3:
            x = (sum(index % self.grid_w for index in moving) / len(moving) + 0.5) / self.grid_w
            y = (sum(index // self.grid_w for index in moving) / len(moving) + 0.5) / self.grid_h
            self.centre = tuple(old + (new - old) * share for old, new in zip(self.centre, (x, y)))
        return max(0.0, min(1.0, self.smoothed))
