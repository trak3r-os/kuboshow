import time

class MotionTracker:
    def __init__(self, grid_w=32, grid_h=18):
        self.grid_w = grid_w
        self.grid_h = grid_h
        self.size = (grid_w, grid_h)
        self.prev_luma = None
        self.last_time = None
        self.smoothed = 0.0
        self.mask = b'\x00' * (grid_w * grid_h)

    def _sample_luma(self, rgba, w, h):
        if not rgba or len(rgba) != w * h * 4:
            raise ValueError("Invalid RGBA data")
        grid = []
        for gy in range(self.grid_h):
            row = []
            y = int((gy + 0.5) * h / self.grid_h)
            for gx in range(self.grid_w):
                x = int((gx + 0.5) * w / self.grid_w)
                idx = (y * w + x) * 4
                r, g, b = rgba[idx], rgba[idx+1], rgba[idx+2]
                luma = (77*r + 150*g + 29*b) >> 8
                row.append(luma)
            grid.append(row)
        return grid

    def update(self, rgba, width, height, now=None):
        if now is None:
            now = time.monotonic()

        if self.prev_luma is None or (width, height) != (self._prev_w, self._prev_h):
            self.prev_luma = self._sample_luma(rgba, width, height)
            self._prev_w, self._prev_h = width, height
            self.last_time = now
            self.smoothed = 0.0
            return 0.0

        curr_luma = self._sample_luma(rgba, width, height)

        diffs = []
        for y in range(self.grid_h):
            for x in range(self.grid_w):
                diffs.append(curr_luma[y][x] - self.prev_luma[y][x])

        mean_diff = sum(diffs) / len(diffs)
        residuals = [abs(d - mean_diff) for d in diffs]

        noise_floor = 5.0
        active_cells = sum(1 for r in residuals if r > noise_floor)

        self.mask = bytes(255 if r > noise_floor else 0 for r in residuals)

        raw_score = active_cells / len(residuals)

        dt = now - self.last_time if self.last_time else 0.01
        alpha = min(1.0, dt * 10.0)
        self.smoothed = (1 - alpha) * self.smoothed + alpha * raw_score
        self.last_time = now

        self.prev_luma = curr_luma

        return max(0.0, min(1.0, self.smoothed))

    @property
    def mask(self):
        return self._mask

    @mask.setter
    def mask(self, value):
        self._mask = value
