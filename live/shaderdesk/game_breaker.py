"""Window Breaker: a breakout whose bricks are the windows of the facade."""
import math

from game_base import COLOURS, GOLD, RGB, Game
from game_scene import WHITE

PADDLE_Y = .93
BALL = .017
TRAIL = 14
LIVES = 5
_HALF = [.125, .1, .082, .07, .062, .056]        # half width of a paddle, by how many there are


class Ball:
    __slots__ = ("x", "y", "vx", "vy", "colour", "owner", "trail", "count")

    def __init__(self, x, y, vx, vy):
        self.x, self.y, self.vx, self.vy = x, y, vx, vy
        self.colour, self.owner, self.trail, self.count = WHITE, None, [], 0


class Breaker(Game):
    NAME, TITLE, AXIS = "breaker", "Window Breaker", "x"

    def reset(self):
        self.level, self.points, self.lives = 1, 0, LIVES
        self.ai_x, self.ai_miss = .5, 0.0
        self.sparks.clear()
        self.build()

    def build(self):
        """A new round: every window lights up again."""
        field = self.field
        self.key = field.key
        n = len(field.bricks)
        self.hits_needed = 3 if n <= 6 else 2 if n <= 13 else 1
        self.hp = [self.hits_needed if w.brick else 0 for w in field.windows]
        self.flash = [0.0] * len(field.windows)
        order = sorted(range(len(field.windows)), key=lambda i: (round(field.windows[i].cy, 1), field.windows[i].cx))
        self.order = {window: position / max(1, len(order)) for position, window in enumerate(order)}
        self.balls, self.lit_up = [], set()
        self.enter("ready")

    # ---- paddles ----
    def paddles(self):
        """[(x, half width, group or None, how many phones)]"""
        a = self.field.aspect
        groups = {}
        for player in self.host.playing():
            groups.setdefault(player.group, []).append(player.value)
        if not groups:
            return [(self.ai_x * a, _HALF[0] * a / 1.333, None, 0)]
        half = _HALF[min(len(groups), len(_HALF)) - 1] * a / 1.333
        return [(half + sum(v) / len(v) * (a - 2 * half), half, g, len(v)) for g, v in sorted(groups.items())]

    def _think(self, dt):
        a = self.field.aspect
        low = max(self.balls, key=lambda b: b.y if b.vy > 0 else b.y - 2, default=None)
        target = (low.x / a + self.ai_miss) if low else .5 + .2 * math.sin(self.clock * .9)
        step = max(-.85 * dt, min(.85 * dt, target - self.ai_x))
        self.ai_x = max(0.0, min(1.0, self.ai_x + step))

    # ---- balls ----
    def speed(self):
        return min(1.15, .56 * (1 + .12 * (self.level - 1))) * self.host.speed

    def serve(self):
        a = self.field.aspect
        want = 2 if len({p.group for p in self.host.playing()}) >= 4 else 1
        while len(self.balls) < want:
            angle = self.rng.uniform(-.6, .6) + (.35 if len(self.balls) else 0)
            speed = self.speed()
            x = a / 2 + (len(self.balls) * .25 - .1) * a * .5
            self.balls.append(Ball(x, PADDLE_Y - .06, speed * math.sin(angle), -speed * math.cos(angle)))

    def step(self, dt):
        if self.field.key != self.key:
            self.build()
        self.flash = [max(0.0, f - dt * 2.6) for f in self.flash]
        self._think(dt)
        if self.phase == "ready":
            for window, at in self.order.items():
                if window not in self.lit_up and self.since > at * 1.4:
                    self.lit_up.add(window)
                    self.flash[window] = .7
            if self.since > 2.4:
                self.serve()
                self.enter("play")
        elif self.phase == "play":
            paddles = self.paddles()
            for ball in list(self.balls):
                self._fly(ball, dt, paddles)
            if not self.balls:
                if not self.attract:
                    self.lives -= 1
                self.enter("over" if self.lives <= 0 else "miss")
            elif not any(self.hp):
                self.points += 100
                self.balls.clear()
                self.enter("clear")
        elif self.phase == "miss":
            if self.since > 1.3:
                self.serve()
                self.enter("play")
        elif self.phase == "clear":
            for window, at in self.order.items():        # the building turns on again
                if self.since > .5 + at * 1.6 and not self.hp[window] and self.field.windows[window].brick:
                    self.hp[window] = self.hits_needed
                    self.flash[window] = .8
                    w = self.field.windows[window]
                    self.boom(w.cx, w.cy, GOLD, count=14, speed=.25)
            self.fireworks(dt, RGB, .25)
            if self.since > 3.6:
                self.level += 1
                self.build()
        elif self.phase == "over" and self.since > 6:
            self.reset()

    def _fly(self, ball, dt, paddles):
        a = self.field.aspect
        ball.x += ball.vx * dt
        ball.y += ball.vy * dt
        ball.count += 1
        if ball.count % 2 == 0:
            ball.trail.append((ball.x, ball.y))
            del ball.trail[:-TRAIL]
        if ball.x < BALL and ball.vx < 0:
            ball.x, ball.vx = BALL, -ball.vx
        elif ball.x > a - BALL and ball.vx > 0:
            ball.x, ball.vx = a - BALL, -ball.vx
        if ball.y < BALL and ball.vy < 0:
            ball.y, ball.vy = BALL, -ball.vy
        # the paddles: the place on the paddle chooses the way back
        if ball.vy > 0 and PADDLE_Y - BALL - .012 <= ball.y <= PADDLE_Y + .012:
            near = [(abs(ball.x - x) / half, x, half, group) for x, half, group, _ in paddles
                    if abs(ball.x - x) <= half + BALL]
            if near:
                _, x, half, group = min(near, key=lambda p: p[0])
                offset = max(-1.0, min(1.0, (ball.x - x) / half))
                angle = offset * 1.05 + self.rng.uniform(-.07, .07)
                speed = self.speed()
                ball.vx, ball.vy = speed * math.sin(angle), -speed * math.cos(angle)
                ball.colour = RGB[group] if group is not None else WHITE
                ball.owner = group
                self.boom(ball.x, PADDLE_Y - .01, ball.colour, life=.35, speed=.3, count=10)
                self.ai_miss = self.rng.uniform(-.09, .09)
                for player in self.host.playing():
                    if player.group == group:
                        player.buzz += 1
        if ball.y > 1 + BALL:
            self.balls.remove(ball)
            self.boom(ball.x, .99, (1.0, .25, .2), life=.9, speed=.5, gravity=1.4, count=36)
            self.shaking = .7
            return
        self._hit_windows(ball)

    def _hit_windows(self, ball):
        for index, window in enumerate(self.field.windows):
            if not self.hp[index] or not (window.x0 - BALL < ball.x < window.x1 + BALL
                                          and window.y0 - BALL < ball.y < window.y1 + BALL):
                continue
            d, qx, qy = window.nearest(ball.x, ball.y)
            inside = window.contains(ball.x, ball.y)
            if (d >= BALL and not inside) or d < 1e-9:
                continue
            nx, ny = ((qx - ball.x) / d, (qy - ball.y) / d) if inside else ((ball.x - qx) / d, (ball.y - qy) / d)
            ball.x, ball.y = qx + nx * BALL, qy + ny * BALL
            towards = ball.vx * nx + ball.vy * ny
            if towards >= 0:
                continue
            ball.vx -= 2 * towards * nx
            ball.vy -= 2 * towards * ny
            speed = self.speed()
            if abs(ball.vy) < .34 * speed:      # never a flat ball going from wall to wall
                ball.vy = math.copysign(.34 * speed, ball.vy or 1)
            scale = speed / math.hypot(ball.vx, ball.vy)
            ball.vx, ball.vy = ball.vx * scale, ball.vy * scale
            self.hit(index, qx, qy, ball)
            return

    def hit(self, index, x, y, ball):
        self.hp[index] -= 1
        self.flash[index] = 1.0
        broken = not self.hp[index]
        self.points += 50 if broken else 10
        self.boom(x, y, GOLD, count=18, speed=.36)
        if broken:
            window = self.field.windows[index]
            self.boom(window.cx, window.cy, ball.colour if ball.owner is not None else GOLD,
                      life=.9, speed=.45, gravity=1.1, count=40)
            self.shaking = .55
        for player in self.host.playing():
            if player.group == ball.owner:
                player.buzz += 1
                player.points += 5 if broken else 1

    # ---- picture ----
    def draw(self, scene):
        field, a = self.field, self.field.aspect
        for index, window in enumerate(field.windows):
            if not window.brick:
                scene.lit[index] = .16
                continue
            left = self.hp[index] / self.hits_needed if index < len(self.hp) else 0
            scene.lit[index] = 0 if not left else .5 + .5 * left
            scene.crack[index] = 1 - left
            scene.flash[index] = self.flash[index]
            if self.phase == "ready" and index not in self.lit_up:
                scene.lit[index] = 0
                scene.crack[index] = 0
        for ball in self.balls:
            trail = ball.trail + [(ball.x, ball.y)]
            for k in range(len(trail) - 1):
                strength = (k + 1) / len(trail)
                scene.line(*trail[k], *trail[k + 1], BALL * .85 * strength, ball.colour,
                           alpha=.55 * strength, solid=0.0)
            scene.dot(ball.x, ball.y, BALL, ball.colour, glow=.075, solid=1)
            scene.dot(ball.x, ball.y, BALL * .62, WHITE)
        if self.phase != "over":
            for x, half, group, phones in self.paddles():
                colour = RGB[group] if group is not None else (.8, .86, .95)
                scene.line(x - half + .012, PADDLE_Y + .008, x + half - .012, PADDLE_Y + .008, .013, colour,
                           glow=.05, solid=.9)
                scene.line(x - half + .016, PADDLE_Y + .004, x + half - .016, PADDLE_Y + .004, .0035, WHITE, alpha=.8)
                if phones > 1:
                    scene.text(str(phones), x, PADDLE_Y - .032, .022, colour, glow=.3)
        self.draw_effects(scene)
        if not self.attract:
            scene.text(str(self.points), .028, .058, .062, WHITE, align="left")
            for k in range(LIVES):
                scene.dot(a - .034 - k * .036, .055, .011, GOLD, alpha=1.0 if k < self.lives else .16, glow=.02)
        if self.phase == "ready":
            self.announce(scene, "LEVEL %d" % self.level if not self.attract else "WINDOW BREAKER",
                          GOLD, size=.075 if not self.attract else .06, y=.82 if not self.attract else .06)
            if not self.attract:
                self.countdown(scene, 2.4, y=.62)
        elif self.phase == "miss" and not self.attract:
            self.announce(scene, "%d LEFT" % self.lives, (1.0, .4, .35), size=.1, y=.7)
        elif self.phase == "clear":
            self.announce(scene, "LIGHTS ON!", GOLD, size=.16, y=.72)
        elif self.phase == "over":
            self.announce(scene, "GAME OVER", (1.0, .35, .4), size=.15, y=.62)
            self.announce(scene, "%d POINTS" % self.points, WHITE, size=.08, y=.78, age=max(0, self.since - .5))

    def scores(self):
        return [self.points]

    def shown_score(self, player):
        return self.points
