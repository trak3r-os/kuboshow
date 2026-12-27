"""How the creatures move. Pure Python, no drawing: the units are the height of the canvas (x to the right in
0..aspect, y down in 0..1). creatures_gl.py asks for one step a frame and draws what `bodies` and `sparks` say.

Fish bend and swim round the windows, birds and butterflies flap and perch on them, jellyfish pulse, monsters hop along
the lower edge and onto the sills, rockets fly loops. All of them keep a little apart and now and then gather."""
import math
import random

TAU = 2 * math.pi
CELLS = 40                      # places in the atlas: 32 guests and a few that are still leaving
MOTION = {"fish": 1, "butterfly": 2, "bird": 3, "jellyfish": 4, "monster": 5, "rocket": 6, "blank": 7}
ENTER = 2.6                     # seconds of an entrance
TRICK = 1.7                     # seconds of a trick
MAX_SPARKS = 140
DOT, BUBBLE, STAR = 0, 1, 2     # kinds of spark
# Where monsters stand in each world, and whether the water makes bubbles.
GROUND = {"aquarium": 0.93, "night": 0.945, "jungle": 0.925, "top": 0.985}
_PALETTE = ((1.0, .85, .3), (1.0, .45, .65), (.4, .95, 1.0), (.65, 1.0, .5), (.8, .6, 1.0), (1.0, 1.0, 1.0))


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def smooth(t):
    t = clamp(t, 0.0, 1.0)
    return t * t * (3 - 2 * t)


class Actor:
    def __init__(self, drawing, cell, rng, depth):
        self.drawing, self.cell, self.kind, self.uid = drawing, cell, drawing.kind, drawing.id
        self.rng = rng
        self.depth = depth              # 0 near .. 1 far
        self.x = self.y = 0.0
        self.vx = self.vy = 0.0
        self.face = self.want = 1.0     # x scale of the picture: passing through 0 is the turn
        self.angle = 0.0
        self.heading = rng.uniform(0, TAU)
        self.phase = rng.uniform(0, TAU)
        self.seed = rng.uniform(0, TAU)
        self.amp = 1.0
        self.squash = 0.0
        self.age = 0.0
        self.timer = rng.uniform(2, 8)  # until the next change of mind
        self.enter = None               # seconds into its entrance
        self.leaving = None             # seconds since it was told to go
        self.trick = None               # seconds into a trick
        self.tricks = drawing.tricks
        self.target = None
        self.perch = None               # window it sits on or circles
        self.rest = 0.0
        self.grounded = False
        self.floor = 1.0
        self.orbit = 0.0
        self.turns = 0.0                # radians of a loop still to fly
        self.spin = 0.0                 # extra angle of a trick
        self.hop_x = self.hop_y = 0.0   # offset of a trick that does not disturb where it is
        self.spark = 0.0
        self.pop = 1.0                  # size factor of the entrance


class Sim:
    def __init__(self, rng=None):
        self.rng = rng or random.Random()
        self.actors = []                # alive and leaving
        self.sparks = []                # [x, y, vx, vy, age, life, size, kind, r, g, b, gravity]
        self.aspect = 4 / 3
        self.windows = []               # (x0, y0, x1, y1)
        self.world = "aquarium"
        self.time = 0.0
        self._free = list(range(CELLS))
        self._uploads = []
        self._gather = None             # (x, y, seconds left)
        self._gather_in = 14.0
        self._ranks = 0
        self._frame = 0
        self._push = {}

    # ----- who is there -----
    def sync(self, roster, start=False):
        """Makes the actors match the drawings. `start`: the show has just begun, everybody is already there."""
        wanted = {d.id: d for d in roster}
        for actor in self.actors:
            if actor.leaving is None:
                drawing = wanted.pop(actor.uid, None)
                if drawing is None:
                    actor.leaving, actor.perch, actor.rest, actor.trick = 0.0, None, 0.0, None
                elif drawing.tricks != actor.tricks:
                    actor.tricks = drawing.tricks
                    self._start_trick(actor)
            elif actor.uid in wanted and actor.drawing is wanted[actor.uid]:
                actor.leaving = None            # it was brought back before it got out
                del wanted[actor.uid]
        for drawing in wanted.values():
            self._add(drawing, start)

    def uploads(self):
        """[(cell, pixels, glow)] of the pictures that are new since the last call."""
        out, self._uploads = self._uploads, []
        return out

    def _add(self, drawing, start):
        if not self._free:                      # the one that has been leaving longest makes room
            leaving = [a for a in self.actors if a.leaving is not None]
            if not leaving:
                return
            self._remove(max(leaving, key=lambda a: a.leaving))
        cell = self._free.pop(0)
        self._uploads.append((cell, drawing.pixels, drawing.glow))
        self._ranks += 1
        depth = (self._ranks * 0.618034) % 1.0  # spread evenly from near to far
        actor = Actor(drawing, cell, self.rng, depth)
        rng, w = self.rng, self.aspect
        half = self.size(actor)
        actor.x, actor.y = rng.uniform(.12, .88) * w, rng.uniform(.18, .75)
        actor.face = actor.want = rng.choice((-1.0, 1.0))
        if actor.kind == "monster":
            actor.floor = self._ground(actor)
            actor.y, actor.grounded = actor.floor - half * .8, True
        if actor.kind == "butterfly" or actor.kind == "bird":
            actor.face = actor.want = 1.0
        if drawing.fresh and not start:
            actor.enter, actor.depth = 0.0, min(depth, 0.25)
            actor.x, actor.y = rng.uniform(.28, .72) * w, -half * 1.5
            actor.vx, actor.vy = 0.0, 0.9
            actor.grounded = False
            actor.floor = self._ground(actor)
        drawing.fresh = False
        self.actors.append(actor)

    def _remove(self, actor):
        self.actors.remove(actor)
        self._free.append(actor.cell)

    # ----- the place -----
    def size(self, actor):
        """Half the side of the square the creature is drawn in."""
        count = max(8, len(self.actors))
        base = 0.140 * clamp((9.0 / count) ** 0.34, 0.66, 1.0)
        if self.aspect < 1.1:
            base *= 0.85
        return base * (1.0 - 0.40 * actor.depth)

    def _ground(self, actor):
        return GROUND.get(self.world, .95) - 0.075 * actor.depth

    # ----- time -----
    def step(self, dt, world="aquarium", aspect=None, windows=None):
        self.world = world
        if aspect:
            self.aspect = aspect
        if windows is not None:
            self.windows = windows
        if dt <= 0:
            return
        dt = min(dt, 0.1)
        self.time += dt
        self._frame += 1
        self._social(dt)
        for actor in list(self.actors):
            actor.age += dt
            self._behave(actor, dt)
            if actor.leaving is not None:
                actor.leaving += dt
                half = self.size(actor)
                if actor.x < -half * 1.6 or actor.x > self.aspect + half * 1.6 or actor.y < -half * 1.8 or actor.leaving > 14:
                    self._remove(actor)
        self._step_sparks(dt)

    def _social(self, dt):
        """Keeping apart (worked out every third frame) and, now and then, a meeting."""
        if self._gather is not None:
            x, y, left = self._gather
            self._gather = (x, y, left - dt) if left > dt else None
        else:
            self._gather_in -= dt
            if self._gather_in <= 0:
                self._gather = (self.rng.uniform(.3, .7) * self.aspect, self.rng.uniform(.25, .6), 6.0)
                self._gather_in = self.rng.uniform(16, 32)
        if self._frame % 3:
            return
        push = {}
        sized = [(a, self.size(a)) for a in self.actors if a.leaving is None and a.enter is None]
        for i, (a, ra) in enumerate(sized):
            for b, rb in sized[i + 1:]:
                dx, dy = a.x - b.x, a.y - b.y
                reach = (ra + rb) * 0.95
                if dx > reach or dx < -reach or dy > reach or dy < -reach:
                    continue
                d = math.hypot(dx, dy)
                if d >= reach:
                    continue
                if d < 1e-4:
                    dx, dy, d = 0.01, 0.0, 0.01
                force = (1 - d / reach) * (1.0 - min(0.8, abs(a.depth - b.depth) * 1.6))
                for who, sign in ((a, 1), (b, -1)):
                    px, py = push.get(who.uid, (0.0, 0.0))
                    push[who.uid] = px + sign * dx / d * force, py + sign * dy / d * force
        self._push = push

    def _steer(self, a, tx, ty, dt, gain=1.6):
        """Turns the velocity towards (tx, ty)."""
        k = min(1.0, gain * dt)
        a.vx += (tx - a.vx) * k
        a.vy += (ty - a.vy) * k

    def _avoid_windows(self, a, half, dt, strength=1.1):
        for x0, y0, x1, y1 in self.windows:
            if a.perch is not None and (x0, y0, x1, y1) == a.perch:
                continue
            m = half * 0.7
            if x0 - m < a.x < x1 + m and y0 - m < a.y < y1 + m:
                cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
                dx, dy = (a.x - cx) / ((x1 - x0) / 2 + m), (a.y - cy) / ((y1 - y0) / 2 + m)
                d = math.hypot(dx, dy) or 1.0
                a.vx += dx / d * strength * dt
                a.vy += dy / d * strength * dt

    def _keep_in(self, a, half, dt, top=0.0, bottom=0.86):
        w = self.aspect
        low, high = top + half * .7, bottom - half * .5
        if a.x < half * 1.1:
            a.vx += (half * 1.1 - a.x) * 6 * dt
            a.want = 1.0 if a.kind in ("fish", "blank") else a.want
        if a.x > w - half * 1.1:
            a.vx -= (a.x - w + half * 1.1) * 6 * dt
            a.want = -1.0 if a.kind in ("fish", "blank") else a.want
        if a.y < low:
            a.vy += (low - a.y) * 7 * dt
        if a.y > high:
            a.vy -= (a.y - high) * 7 * dt

    def _behave(self, a, dt):
        half = self.size(a)
        if a.enter is not None:
            self._entering(a, half, dt)
        elif a.leaving is not None:
            self._leaving(a, half, dt)
        else:
            a.timer -= dt
            a.depth += (((self._ranks_depth(a)) - a.depth) * min(1.0, dt * .06)) if a.age > 14 else 0.0
            {"fish": self._fish, "butterfly": self._flyer, "bird": self._flyer, "jellyfish": self._jelly,
             "monster": self._monster, "rocket": self._rocket, "blank": self._blank}[a.kind](a, half, dt)
            px, py = self._push.get(a.uid, (0.0, 0.0))
            if a.kind == "monster":
                a.x += px * dt * .12
            else:
                a.vx += px * dt * .55
                a.vy += py * dt * .55
                if self._gather and a.kind != "rocket" and a.perch is None:
                    gx, gy, _ = self._gather
                    a.vx += clamp(gx - a.x, -.3, .3) * dt * .35
                    a.vy += clamp(gy - a.y, -.3, .3) * dt * .35
        self._trick(a, half, dt)
        a.x += a.vx * dt
        a.y += a.vy * dt
        a.face += clamp(a.want - a.face, -3.6 * dt, 3.6 * dt)

    def _ranks_depth(self, a):
        return (a.cell * 0.618034 + .15) % 1.0

    def _speed(self, a, base):
        return base * (1.0 - 0.35 * a.depth)

    def _fish(self, a, half, dt):
        speed = self._speed(a, 0.13)
        a.phase += dt * (6.5 if a.trick is None else 14) * (1.0 - .25 * a.depth)
        a.amp = 1.0
        if a.perch is None and a.timer <= 0:
            a.timer = self.rng.uniform(6, 14)
            if self.windows and self.rng.random() < .55:
                a.perch = self.rng.choice(self.windows)
                x0, y0, x1, y1 = a.perch
                a.orbit = math.atan2((a.y - (y0 + y1) / 2) / max(y1 - y0, .01), (a.x - (x0 + x1) / 2) / max(x1 - x0, .01))
                a.turns = self.rng.choice((-1, 1))
                a.rest = self.rng.uniform(8, 15)
            elif self.rng.random() < .5:
                a.want = -a.want
        if a.perch is not None:                 # swims round a window
            x0, y0, x1, y1 = a.perch
            rx, ry = (x1 - x0) / 2 + half * 1.25, (y1 - y0) / 2 + half * 1.15
            a.orbit += a.turns * speed / max(rx, ry) * dt
            tx = (x0 + x1) / 2 + math.cos(a.orbit) * rx
            ty = (y0 + y1) / 2 + math.sin(a.orbit) * ry
            self._steer(a, clamp((tx - a.x) * 2.2, -speed * 1.6, speed * 1.6),
                        clamp((ty - a.y) * 2.2, -speed, speed), dt, 2.5)
            a.rest -= dt
            if a.rest <= 0 or a.perch not in self.windows:
                a.perch, a.timer = None, self.rng.uniform(4, 9)
            if abs(a.vx) > .025:
                a.want = 1.0 if a.vx > 0 else -1.0
        else:
            self._steer(a, a.want * speed, math.sin(self.time * .6 + a.seed) * speed * .35, dt, 1.2)
            self._avoid_windows(a, half, dt)
        self._keep_in(a, half, dt)
        a.angle = clamp(a.vy / max(speed, .01) * .28, -.45, .45) * (1.0 if a.face >= 0 else -1.0)
        if self.world == "aquarium" and self.rng.random() < dt * .22:
            self._spark(a.x + a.face * half * .7, a.y, 0, -.09, 3.0, .008 + .006 * (1 - a.depth), BUBBLE, (.8, .95, 1.0))

    def _flyer(self, a, half, dt):
        bird = a.kind == "bird"
        a.want = 1.0
        if a.rest > 0:                          # sitting on a sill
            a.rest -= dt
            a.phase += dt * 1.6
            a.amp = .18 if bird else .55
            a.vx = a.vy = 0.0
            a.angle *= .9
            if a.perch in self.windows:
                x0, y0, x1, y1 = a.perch
                a.x += (clamp(a.x, x0 + half * .3, x1 - half * .3) - a.x) * min(1, dt * 4)
                a.y += (y0 - half * .52 - a.y) * min(1, dt * 6)
            if a.rest <= 0 or a.perch not in self.windows:
                a.rest, a.perch, a.target = 0.0, None, None
                a.vy, a.timer = -.16, 2.0
            return
        a.amp = 1.0
        glide = bird and math.sin(self.time * .45 + a.seed) > .72
        a.phase += dt * (0.8 if glide else 9.5 if bird else 11.0)
        if glide:
            a.amp = .35
        if a.target is None or a.timer <= 0:
            a.timer, a.perch = self.rng.uniform(2.5, 6), None
            if self.windows and self.rng.random() < .4:
                a.perch = self.rng.choice(self.windows)
                x0, y0, x1, _ = a.perch
                a.target = (self.rng.uniform(x0 + (x1 - x0) * .2, x1 - (x1 - x0) * .2), y0 - half * .52)
                a.timer = 9.0
            else:
                a.target = (self.rng.uniform(.1, .9) * self.aspect, self.rng.uniform(.12, .7))
        tx, ty = a.target
        dx, dy = tx - a.x, ty - a.y
        d = math.hypot(dx, dy) or 1e-4
        speed = self._speed(a, .17 if bird else .12)
        if a.perch is not None and d < half * .6:
            a.rest = self.rng.uniform(4, 9)
            return
        slow = min(1.0, d / .18)
        wobble = 0.0 if bird else math.sin(self.time * 5 + a.seed) * .06
        self._steer(a, dx / d * speed * (.35 + .65 * slow) + wobble,
                    dy / d * speed * (.35 + .65 * slow) + math.sin(self.time * (2.2 if bird else 4.4) + a.seed) * .05, dt, 1.8)
        if d < .05:
            a.timer = 0
        if a.perch is None:
            self._avoid_windows(a, half, dt, .8)
        self._keep_in(a, half, dt)
        a.angle = clamp(a.vx * 1.6, -.35, .35)

    def _jelly(self, a, half, dt):
        a.phase += dt * (3.0 if a.trick is None else 10.0) * (1.0 - .2 * a.depth)
        a.amp = 1.0
        stroke = max(0.0, math.sin(a.phase))
        deep = clamp((a.y - .2) / .55, 0.0, 1.0)            # pushes harder the lower it is
        a.vy += (0.045 - stroke * (0.05 + 0.20 * deep)) * dt
        a.vy *= 1.0 - .9 * dt
        a.vx += (math.sin(self.time * .23 + a.seed) * .04 - a.vx) * min(1.0, dt * .6)
        a.face = a.want = 1.0
        self._avoid_windows(a, half, dt, .7)
        self._keep_in(a, half, dt, 0.0, .9)
        a.angle = clamp(a.vx * 3.0, -.4, .4)

    def _monster(self, a, half, dt):
        stand = half * .80                      # from the centre down to the feet
        a.amp = 1.0
        a.phase += dt * 5
        a.squash += (0.0 - a.squash) * min(1.0, dt * 9)
        if a.grounded:
            a.vx = a.vy = 0.0
            on_sill = a.perch is not None
            if on_sill and a.perch not in self.windows:
                a.perch, a.grounded = None, False
                return
            a.y = a.floor - stand
            a.amp = .25
            a.angle *= .85
            if a.timer <= 0:
                self._hop(a, half, stand)
        else:
            a.vy += 1.9 * dt
            a.angle = clamp(a.vx * .7, -.3, .3)
            a.amp = 1.6
            a.squash += (clamp(-a.vy * .12, -.1, .0) - a.squash) * min(1.0, dt * 6)
            if a.vy > 0:
                floor = self._ground(a)
                if a.perch is not None:
                    x0, y0, x1, _ = a.perch
                    if x0 - half * .2 < a.x < x1 + half * .2 and a.y + stand <= y0 + a.vy * dt + .02:
                        floor = y0
                    elif a.y + stand > y0 + .05:
                        a.perch = None
                if a.y + stand >= floor:
                    a.y, a.floor, a.grounded = floor - stand, floor, True
                    a.vx = a.vy = 0.0
                    a.squash = .3
                    a.timer = self.rng.uniform(.25, .9) if self.rng.random() < .7 else self.rng.uniform(1.6, 3.5)
                    for side in (-1, 1):
                        self._spark(a.x + side * half * .5, floor, side * .08, -.03, .6, .006, DOT, (1, .95, .8), .1)
        if a.x < half and a.vx < 0 or a.x > self.aspect - half and a.vx > 0:
            a.vx, a.want = -a.vx, -a.want
        a.x = clamp(a.x, half * .9, self.aspect - half * .9) if a.age > 1 else a.x

    def _hop(self, a, half, stand):
        floor = self._ground(a)
        if a.perch is not None:                 # along the sill, or down again
            x0, y0, x1, _ = a.perch
            if self.rng.random() < .65:
                if not x0 + half * .4 < a.x + a.want * half < x1 - half * .4:
                    a.want = -a.want
                a.vy, a.vx = -.42, a.want * min(.16, (x1 - x0) * .4)
            else:
                a.perch = None
                a.vy, a.vx = -.5, a.want * .22
        else:
            sills = [w for w in self.windows if .12 < floor - w[1] < .52 and abs((w[0] + w[2]) / 2 - a.x) < .5
                     and w[1] - 2 * stand > 0]
            if sills and self.rng.random() < .3:
                a.perch = self.rng.choice(sills)
                x0, y0, x1, _ = a.perch
                tx = self.rng.uniform(x0 + (x1 - x0) * .25, x1 - (x1 - x0) * .25)
                rise = floor - y0 + .08
                a.vy = -math.sqrt(2 * 1.9 * rise)
                fly = -a.vy / 1.9 + math.sqrt(2 * .08 / 1.9)
                a.vx = (tx - a.x) / fly
                a.want = 1.0 if a.vx > 0 else -1.0
            else:
                if self.rng.random() < .25 or a.x < half * 2 and a.want < 0 or a.x > self.aspect - half * 2 and a.want > 0:
                    a.want = -a.want
                a.vy = -self.rng.uniform(.38, .66)
                a.vx = a.want * self._speed(a, self.rng.uniform(.08, .2))
        a.grounded = False
        a.squash = -.14

    def _rocket(self, a, half, dt):
        speed = self._speed(a, .20 if a.trick is None else .34)
        if a.turns:                             # a loop
            step = math.copysign(min(abs(a.turns), 4.6 * dt), a.turns)
            a.heading += step
            a.turns -= step
        else:
            if a.target is None or a.timer <= 0 or math.hypot(a.target[0] - a.x, a.target[1] - a.y) < .14:
                a.target = (self.rng.uniform(.12, .88) * self.aspect, self.rng.uniform(.14, .68))
                a.timer = self.rng.uniform(3, 7)
                if self.rng.random() < .35:
                    a.turns = self.rng.choice((-1, 1)) * TAU
            want = math.atan2(a.target[1] - a.y, a.target[0] - a.x)
            diff = (want - a.heading + math.pi) % TAU - math.pi
            a.heading += clamp(diff, -2.2 * dt, 2.2 * dt)
        a.vx, a.vy = math.cos(a.heading) * speed, math.sin(a.heading) * speed
        self._avoid_windows(a, half, dt, .5)
        low, high, w = half * .9, .86 - half * .5, self.aspect
        if a.x < low or a.x > w - low or a.y < low or a.y > high:
            want = math.atan2(.4 - a.y, w / 2 - a.x)
            diff = (want - a.heading + math.pi) % TAU - math.pi
            a.heading += clamp(diff, -3.5 * dt, 3.5 * dt)
            a.turns = 0.0
        a.face = a.want = 1.0
        a.angle = a.heading + math.pi / 2       # the picture points up
        a.phase += dt * 20
        a.spark += dt
        if a.spark > .05:
            a.spark = 0.0
            tx, ty = a.x - math.cos(a.heading) * half * .82, a.y - math.sin(a.heading) * half * .82
            self._spark(tx + self.rng.uniform(-.006, .006), ty + self.rng.uniform(-.006, .006), -a.vx * .3, -a.vy * .3,
                        .75, half * .13, DOT, self.rng.choice(((1.0, .8, .25), (1.0, .5, .15), (1.0, .95, .6))))

    def _blank(self, a, half, dt):
        a.phase += dt * 2.4
        a.amp = 1.0
        if a.target is None or a.timer <= 0:
            a.timer = self.rng.uniform(5, 10)
            a.target = (self.rng.uniform(.14, .86) * self.aspect, self.rng.uniform(.18, .66))
        dx, dy = a.target[0] - a.x, a.target[1] - a.y
        d = math.hypot(dx, dy) or 1e-4
        speed = self._speed(a, .075)
        self._steer(a, dx / d * speed, dy / d * speed + math.sin(self.time * 1.5 + a.seed) * .045, dt, .9)
        self._avoid_windows(a, half, dt, .7)
        self._keep_in(a, half, dt)
        if abs(a.vx) > .02:
            a.want = 1.0 if a.vx > 0 else -1.0
        a.angle = math.sin(self.time * 1.1 + a.seed) * .14

    # ----- coming, going and tricks -----
    def _entering(self, a, half, dt):
        t = a.enter
        a.enter = t + dt
        a.phase += dt * 7
        a.amp = 1.0
        a.pop = 1.0 + 0.85 * (1.0 - smooth((t - 1.2) / (ENTER - 1.2))) if t < ENTER else 1.0
        a.face = a.want
        if a.kind == "monster":                 # falls and bounces on the ground
            floor = self._ground(a)
            a.vy += 2.0 * dt
            stand = half * .8
            if a.y + stand >= floor and a.vy > 0:
                a.y = floor - stand
                a.vy = -a.vy * .45
                a.squash = .34
                if a.vy > -.2:
                    a.vy, a.grounded, a.floor = 0.0, True, floor
            a.squash *= max(0.0, 1.0 - dt * 6)
            if t > ENTER:
                a.enter, a.pop = None, 1.0
                a.timer = .3
        else:
            goal = .42
            a.vy += ((goal - a.y) * 4.0 - a.vy * 2.6) * dt
            a.angle = math.sin(t * 9) * .2 * max(0.0, 1.0 - t / ENTER)
            if a.kind == "rocket":
                a.angle = math.pi * (1.0 - smooth(t / 1.4))     # dives in and turns up
                a.heading = -math.pi / 2
            if t > ENTER:
                a.enter, a.pop = None, 1.0
                a.vx, a.vy = a.want * .06, 0.0
                a.timer = self.rng.uniform(1, 3)
        if t < .9 <= t + dt:
            self.burst(a.x, a.y, half * a.pop, 26)

    def _leaving(self, a, half, dt):
        side = -1.0 if a.x < self.aspect / 2 else 1.0
        a.pop += (1.0 - a.pop) * min(1.0, dt * 3)
        a.phase += dt * 9
        a.amp = 1.0
        a.spin *= .9
        if a.kind == "monster":
            if a.grounded:
                a.vx, a.vy, a.grounded = side * .34, -.5, False
                a.want = side
            a.vy += 1.9 * dt
            floor = self._ground(a)
            if a.y + half * .8 >= floor and a.vy > 0:
                a.y, a.grounded, a.squash = floor - half * .8, True, .25
            a.squash *= max(0.0, 1.0 - dt * 7)
        elif a.kind == "rocket":
            self._steer(a, side * .2, -.55, dt, 1.5)
            a.angle = math.atan2(a.vy, a.vx) + math.pi / 2
        else:
            self._steer(a, side * .34, -.03 if a.kind == "jellyfish" else 0.0, dt, 1.4)
            if a.kind in ("fish", "blank"):
                a.want = side
            a.angle *= .92

    def _start_trick(self, a):
        a.trick = 0.0
        a.perch, a.rest = None, 0.0
        if a.kind == "monster":
            a.perch, a.grounded = None, False
            a.vy, a.vx = -.95, 0.0
        elif a.kind == "rocket":
            a.turns = math.copysign(2 * TAU, a.face)
        self.burst(a.x, a.y, self.size(a), 22)

    def _trick(self, a, half, dt):
        a.spin = a.hop_x = a.hop_y = 0.0
        if a.trick is None:
            return
        t = a.trick = a.trick + dt
        u = clamp(t / TRICK, 0.0, 1.0)
        e = smooth(u)
        turn = TAU * e
        if a.kind in ("fish", "bird", "butterfly", "blank"):
            side = 1.0 if a.want >= 0 else -1.0
            reach = min(half * 1.3, max(.02, a.y - half))
            a.hop_x = math.sin(turn) * reach * side
            a.hop_y = -(1 - math.cos(turn)) * reach * .75
            a.spin = -turn * side
            if a.kind == "blank":
                a.spin = turn * 2
        elif a.kind == "monster":
            a.spin = turn * (1.0 if a.want >= 0 else -1.0)
        elif a.kind == "jellyfish":
            a.hop_y = -math.sin(math.pi * u) * half * 1.6
        if self.rng.random() < dt * 22:
            self._spark(a.x + a.hop_x, a.y + a.hop_y, self.rng.uniform(-.06, .06), self.rng.uniform(-.06, .06), .8,
                        half * .2, STAR, self.rng.choice(_PALETTE))
        if u >= 1.0:
            a.trick = None

    # ----- sparks -----
    def _spark(self, x, y, vx, vy, life, size, kind, colour, gravity=0.0):
        if len(self.sparks) < MAX_SPARKS:
            self.sparks.append([x, y, vx, vy, 0.0, life, size, kind, colour[0], colour[1], colour[2], gravity])

    def burst(self, x, y, half, count):
        for i in range(count):
            angle, speed = i * TAU / count + self.rng.uniform(-.2, .2), self.rng.uniform(.18, .42)
            self._spark(x + math.cos(angle) * half * .5, y + math.sin(angle) * half * .5, math.cos(angle) * speed,
                        math.sin(angle) * speed, self.rng.uniform(.7, 1.3), self.rng.uniform(.012, .026), STAR,
                        self.rng.choice(_PALETTE), .15)

    def _step_sparks(self, dt):
        keep = []
        for s in self.sparks:
            s[4] += dt
            if s[4] >= s[5]:
                continue
            if s[7] == BUBBLE:
                s[0] += math.sin(s[4] * 6 + s[1] * 40) * .012 * dt
            else:
                s[2] *= 1.0 - 1.6 * dt
                s[3] = s[3] * (1.0 - 1.6 * dt) + s[11] * dt
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            keep.append(s)
        self.sparks = keep

    # ----- for the drawing -----
    def bodies(self):
        """[(actor, x, y, half, angle, highlight 0..1)], the farthest first."""
        out = []
        for a in sorted(self.actors, key=lambda a: (a.enter is None, a.trick is None, -a.depth, a.uid)):
            glow = 0.0
            if a.enter is not None:
                glow = 1.0
            elif a.drawing.guest and a.age < 7:
                glow = 1.0 - smooth((a.age - ENTER) / 4.0)
            if a.trick is not None:
                glow = max(glow, math.sin(math.pi * min(1.0, a.trick / TRICK)))
            out.append((a, a.x + a.hop_x, a.y + a.hop_y, self.size(a) * a.pop, a.angle + a.spin, glow))
        return out
