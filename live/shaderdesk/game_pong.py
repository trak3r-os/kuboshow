"""Building Pong: left against right, and the crowd plays together - a team's paddle is where its phones are on
average. The ball lights the windows it flies past; the windows of the side that scores answer in its colour."""
import math

from game_base import RGB, Game
from game_scene import WHITE

GOALS = 7
BALL = .022
TRAIL = 18
_HALF = .125                        # half height of a paddle
_PADDLE = (.045, .955)              # where they stand, of the width
_TOP, _BOTTOM = .03, .97
SIDES = ("left", "right")
NAMES = ("CYAN", "PINK")
_COLOUR = (RGB[0], RGB[1])


class Pong(Game):
    NAME, TITLE, AXIS = "pong", "Building Pong", "y"

    def reset(self):
        self.goals = [0, 0]
        self.y = [.5, .5]           # the paddles
        self.aim = [0.0, 0.0]       # where the desk's own player misses by
        self.sparks.clear()
        self.glow = [0.0] * len(self.field.windows)
        self.hue = [WHITE] * len(self.field.windows)
        self.rally, self.winner, self.towards = 0, None, self.rng.choice((-1, 1))
        self.ball = None
        self.enter("ready")

    def assign(self, player, others):
        left = sum(o.group == 0 for o in others)
        player.group = 0 if left <= len(others) - left else 1

    def look(self, player):
        return ("#2ee6c5", "left") if player.group == 0 else ("#ff4fa3", "right")

    def scores(self):
        return list(self.goals)

    def shown_score(self, player):
        return self.goals[player.group]

    def team(self, side):
        return [p for p in self.host.playing() if p.group == side]

    # ---- the step ----
    def serve(self):
        a = self.field.aspect
        angle = self.rng.uniform(-.5, .5)
        speed = .62 * self.host.speed
        self.ball = [a / 2, self.rng.uniform(.3, .7), self.towards * speed * math.cos(angle), speed * math.sin(angle)]
        self.trail, self.count, self.rally = [], 0, 0

    def _paddles(self, dt):
        for side in (0, 1):
            team = self.team(side)
            if team:
                target = _HALF + _TOP + sum(p.value for p in team) / len(team) * (_BOTTOM - _TOP - 2 * _HALF)
                self.y[side] += (target - self.y[side]) * min(1.0, dt * 40)
            else:                   # the desk plays the empty side, well but not perfectly
                ball = self.ball
                coming = ball and (ball[2] < 0) == (side == 0)
                target = ball[1] + self.aim[side] if coming else .5
                limit = .52 * self.host.speed * dt
                self.y[side] += max(-limit, min(limit, target - self.y[side]))
            self.y[side] = max(_TOP + _HALF, min(_BOTTOM - _HALF, self.y[side]))

    def step(self, dt):
        windows = self.field.windows
        if len(self.glow) != len(windows):
            self.glow, self.hue = [0.0] * len(windows), [WHITE] * len(windows)
        fade = math.exp(-dt * 2.2)
        self.glow = [g * fade for g in self.glow]
        self._paddles(dt)
        if self.phase in ("ready", "point"):
            if self.since > (2.4 if self.phase == "ready" else 1.6):
                self.serve()
                self.enter("play")
        elif self.phase == "play":
            self._fly(dt)
        elif self.phase == "win":
            colour = _COLOUR[self.winner]
            for i, window in enumerate(windows):        # a wave across the building, in the winner's colour
                wave = math.sin(self.clock * 5 - (window.cx if self.winner == 0 else -window.cx) * 6)
                self.glow[i], self.hue[i] = max(self.glow[i], .35 + .65 * max(0.0, wave)), colour
            self.fireworks(dt, [colour, colour, WHITE, (1.0, .83, .42)], .13)
            if self.since > 8:
                self.reset()

    def _fly(self, dt):
        a, ball = self.field.aspect, self.ball
        ball[0] += ball[2] * dt
        ball[1] += ball[3] * dt
        self.count += 1
        if self.count % 2 == 0:
            self.trail.append((ball[0], ball[1]))
            del self.trail[:-TRAIL]
        x, y, vx, vy = ball
        if (y < _TOP + BALL and vy < 0) or (y > _BOTTOM - BALL and vy > 0):
            ball[3] = -vy
            self.boom(x, y, WHITE, life=.3, speed=.2, count=7)
        side = 0 if vx < 0 else 1
        face = _PADDLE[side] * a + (BALL + .012 if side == 0 else -BALL - .012)
        if (x <= face if side == 0 else x >= face) and abs(x - face) < .03 and abs(y - self.y[side]) <= _HALF + BALL:
            offset = max(-1.0, min(1.0, (y - self.y[side]) / _HALF))
            self.rally += 1
            speed = min(1.45 + max(0, self.rally - 20) * .02, .62 * (1 + .065 * self.rally)) * self.host.speed
            angle = offset * .95
            ball[0] = face
            ball[2] = (1 if side == 0 else -1) * speed * math.cos(angle)
            ball[3] = speed * math.sin(angle)
            self.aim[1 - side] = self.rng.uniform(-.17, .17)
            self.boom(face, y, _COLOUR[side], life=.5, speed=.45, count=26)
            self.shaking = min(.6, .2 + self.rally * .03)
            for player in self.team(side):
                player.buzz += 1
                player.points += 1
        for i, window in enumerate(self.field.windows):
            near = 1 - window.distance(ball[0], ball[1]) / .11
            if near > self.glow[i]:
                self.glow[i] = near
                self.hue[i] = _COLOUR[1 if ball[2] < 0 else 0] if self.rally else (.9, .95, 1.0)
        if ball[0] < -BALL or ball[0] > a + BALL:
            self._goal(1 if ball[0] < 0 else 0)

    def _goal(self, side):
        a = self.field.aspect
        self.goals[side] += 1
        y = self.ball[1]
        x = a - .01 if side == 0 else .01       # the far side from the scorers
        for k in range(3):
            self.boom(x, y + (k - 1) * .08, _COLOUR[side], life=1.0, speed=.7, gravity=.3, count=40)
        self.shaking = 1.0
        self.towards = 1 if side == 0 else -1   # towards whoever conceded
        for i, window in enumerate(self.field.windows):
            if (window.cx < a / 2) == (side == 0):
                self.glow[i], self.hue[i] = 1.5, _COLOUR[side]
        for player in self.team(side):
            player.buzz += 1
        self.ball, self.trail = None, []
        if self.goals[side] >= GOALS:
            self.winner = side
            self.enter("win")
        else:
            self.enter("point")

    # ---- picture ----
    def draw(self, scene):
        a = self.field.aspect
        for i, window in enumerate(self.field.windows):
            glow = min(1.0, self.glow[i]) if i < len(self.glow) else 0
            scene.colour[i] = self.hue[i]
            scene.lit[i] = glow * .9
            scene.flash[i] = max(0.0, (self.glow[i] if i < len(self.glow) else 0) - 1.0)
            scene.edge[i] = (.22, .34, .6)
        for k in range(14):                     # the net
            y = .06 + k * .066
            scene.line(a / 2, y, a / 2, y + .028, .004, (.45, .6, .85), alpha=.4, solid=0.0)
        big = self.phase in ("point", "ready") and self.since < 2
        height = .2 if big else .17
        for side in (0, 1):
            x = a * (.34 if side == 0 else .66)
            scene.text(str(self.goals[side]), x, .14, height, _COLOUR[side], alpha=.95 if big else .8, glow=1.0)
            team = len(self.team(side))
            if team:
                scene.text("%d PLAYING" % team if team > 1 else "1 PLAYING", x, .262, .022, _COLOUR[side], alpha=.75)
        if self.ball:
            colour = _COLOUR[1 if self.ball[2] < 0 else 0] if self.rally else WHITE
            trail = self.trail + [(self.ball[0], self.ball[1])]
            for k in range(len(trail) - 1):
                strength = (k + 1) / len(trail)
                scene.line(*trail[k], *trail[k + 1], BALL * .9 * strength, colour, alpha=.6 * strength, solid=0.0)
            scene.dot(self.ball[0], self.ball[1], BALL, colour, glow=.1)
            scene.dot(self.ball[0], self.ball[1], BALL * .65, WHITE)
        for side in (0, 1):
            x = a * _PADDLE[side]
            top, bottom = self.y[side] - _HALF + .014, self.y[side] + _HALF - .014
            scene.line(x, top, x, bottom, .017, _COLOUR[side], glow=.075)
            scene.line(x, top, x, bottom, .005, WHITE, alpha=.8)
        self.draw_effects(scene)
        if self.phase == "ready" and not self.attract:
            self.announce(scene, "%s  vs  %s" % NAMES, size=.085, y=.45)
            self.countdown(scene, 2.4, y=.62)
        elif self.phase == "ready":
            self.announce(scene, "BUILDING PONG", size=.085, y=.45)
        elif self.phase == "play" and self.rally >= 6:
            self.announce(scene, "RALLY %d" % self.rally, (1.0, .83, .42), size=.055, y=.36, age=1)
        elif self.phase == "win":
            colour = _COLOUR[self.winner]
            self.announce(scene, "%s WINS!" % NAMES[self.winner], colour, size=.2, y=.5)
            self.announce(scene, "%d - %d" % tuple(self.goals), WHITE, size=.09, y=.7, age=max(0, self.since - .6))
