"""The playing field of the wall games: the windows of the facade, or a building of its own.

World coordinates are the projector screen with y downwards, x stretched by the aspect ratio: x in [0, aspect],
y in [0, 1]. A projection zone's points are already screen coordinates, so a ball drawn on a window of the field
lands on that window of the wall."""
import math

MAX_WINDOWS = 16
BRICK_FLOOR = .86       # a zone that reaches lower (a door) is scenery: it would sit in the paddle's way
_MIN_AREA, _MAX_AREA = .0006, .3    # of the screen: smaller is a lamp or a letter, larger is the whole wall


class Window:
    __slots__ = ("points", "x0", "y0", "x1", "y1", "cx", "cy", "brick")

    def __init__(self, points, brick=True):
        self.points = points
        xs, ys = zip(*points)
        self.x0, self.y0, self.x1, self.y1 = min(xs), min(ys), max(xs), max(ys)
        self.cx, self.cy = (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2
        self.brick = brick

    def contains(self, x, y):
        inside = False
        ax, ay = self.points[-1]
        for bx, by in self.points:
            if (ay > y) != (by > y) and x < ax + (bx - ax) * (y - ay) / (by - ay):
                inside = not inside
            ax, ay = bx, by
        return inside

    def nearest(self, x, y):
        """(distance, qx, qy): the closest point of the outline."""
        best = (1e9, x, y)
        ax, ay = self.points[-1]
        for bx, by in self.points:
            dx, dy = bx - ax, by - ay
            length = dx * dx + dy * dy
            t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length)) if length else 0.0
            qx, qy = ax + dx * t, ay + dy * t
            d = math.hypot(x - qx, y - qy)
            if d < best[0]:
                best = (d, qx, qy)
            ax, ay = bx, by
        return best

    def distance(self, x, y):
        """Distance to the window, 0 inside it (bounding box only: for glows)."""
        return math.hypot(max(self.x0 - x, 0.0, x - self.x1), max(self.y0 - y, 0.0, y - self.y1))


class Field:
    def __init__(self, aspect, windows, own, masks=()):
        self.aspect, self.windows, self.own = aspect, windows, own
        self.masks = list(masks)        # outlines that stay dark: the game draws nothing there
        self.bricks = [i for i, w in enumerate(windows) if w.brick]
        self.key = (aspect, tuple(tuple(w.points) for w in windows), tuple(tuple(m) for m in self.masks))


def _area(points):
    ax, ay = points[-1]
    total = 0.0
    for bx, by in points:
        total += ax * by - bx * ay
        ax, ay = bx, by
    return abs(total) / 2


def own_building(aspect, masks=()):
    """Fifteen windows in three floors, the top ones arched: what a show without zones plays on."""
    windows = []
    for row in range(3):
        for column in range(5):
            cx = aspect * (.5 + (column - 2) * .165)
            top = .14 + row * .165
            half, height = aspect * .052, .112
            if row:
                points = [(cx - half, top), (cx + half, top), (cx + half, top + height), (cx - half, top + height)]
            else:
                points = [(cx - half, top + height), (cx - half, top + .035)]
                points += [(cx - half * math.cos(math.pi * k / 6), top + .035 - .035 * math.sin(math.pi * k / 6))
                           for k in range(1, 6)]
                points += [(cx + half, top + .035), (cx + half, top + height)]
            windows.append(Window(points))
    return Field(aspect, windows, True, masks)


def from_zones(zones, aspect):
    """The field of a show's projection zones; its own building when they do not make one."""
    shapes, masks = [], []
    for zone in zones or ():
        if not zone.get("enabled", True):
            continue
        points = [(float(x), float(y)) for x, y in zone["points"]]
        if zone.get("mode") == "mask":
            masks.append([(x * aspect, y) for x, y in points])
        elif _MIN_AREA <= _area(points) <= _MAX_AREA:
            shapes.append(Window([(x * aspect, y) for x, y in points]))
    # A zone around other zones is the wall they are on, not a window.
    shapes = [w for w in shapes
              if sum(o is not w and w.contains(o.cx, o.cy) for o in shapes) < 2][:MAX_WINDOWS]
    for window in shapes:
        window.brick = window.y1 <= BRICK_FLOOR
    if sum(w.brick for w in shapes) < 3:
        return own_building(aspect, masks)
    return Field(aspect, shapes, False, masks)
