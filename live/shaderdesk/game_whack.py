"""Whack the Window: a window lights in a team's colour and the first phone of that team that taps gets it.
Tapping with nothing lit locks the phone for a moment, so hammering the screen does not win."""
import math

from game_base import COLOURS, GOLD, RGB, Game
from game_scene import WHITE

ROUND = 45.0
LIFE = 2.6              # how long a window waits for its team, at normal speed
PENALTY = .8


class Whack(Game):
    NAME, TITLE, AXIS = "whack", "Whack the Window", "tap"

    def reset(self):
        self.points = [0] * len(RGB)
        self.targets = {}           # team -> [window, born, life]
        self.next = {}              # team -> when its next window lights
        self.seen = set()           # the teams that played this round
        self.think = {}             # the desk's own players: team -> when they tap
        self.sparks.clear()
        self.flash = [0.0] * len(self.field.windows)
        self.hue = [WHITE] * len(self.field.windows)
        self.winners = []
        self.enter("ready")

    def teams(self):
        groups = sorted({p.group for p in self.host.playing()})
        return groups or [0, 1, 2]          # in attract three colours play among themselves

    def look(self, player):
        return COLOURS[player.group][1], ""

    def scores(self):
        return list(self.points)

    def shown_score(self, player):
        return self.points[player.group]

    def waiting(self, player):
        return self.phase == "win"

    def step(self, dt):
        if len(self.flash) != len(self.field.windows):
            self.flash, self.hue = [0.0] * len(self.field.windows), [WHITE] * len(self.field.windows)
            self.targets.clear()
        self.flash = [max(0.0, f - dt * 2.4) for f in self.flash]
        if self.phase == "ready":
            if self.since > 2.4:
                self.next = {team: self.clock + self.rng.uniform(.1, .6) for team in self.teams()}
                self.enter("play")
        elif self.phase == "play":
            self._play()
            if self.since > ROUND and not self.attract:
                self.targets.clear()
                best = max(self.points)
                self.winners = [t for t in sorted(self.seen) if self.points[t] == best]
                self.enter("win")
        elif self.phase == "win":
            colours = [RGB[t] for t in self.winners] or [GOLD]
            self.fireworks(dt, colours + [GOLD, WHITE], .15)
            for i, window in enumerate(self.field.windows):
                if math.sin(self.clock * 4 - window.cx * 5 - window.cy * 3) > .2:
                    self.flash[i] = max(self.flash[i], .35)
                    self.hue[i] = colours[int(self.clock + i) % len(colours)]
            if self.since > 9:
                self.reset()

    def _play(self):
        teams = self.teams()
        self.seen.update(teams)
        for team in [t for t in self.targets if t not in teams]:
            del self.targets[team]
        for team in teams:
            target = self.targets.get(team)
            if target and self.clock - target[1] > target[2]:
                del self.targets[team]
                self.next[team] = self.clock + self.rng.uniform(.3, .9)
            elif target is None and self.clock >= self.next.setdefault(team, self.clock + .3):
                taken = {t[0] for t in self.targets.values()}
                free = [i for i in self.field.bricks if i not in taken and self.flash[i] < .2]
                if free:
                    self.targets[team] = [self.rng.choice(free), self.clock, LIFE / self.host.speed]
                    self.think[team] = self.clock + self.rng.uniform(.5, 1.8)
        if self.attract:
            for team in list(self.targets):
                if self.clock >= self.think.get(team, 0):
                    self._catch(team)

    def _catch(self, team):
        window = self.targets.pop(team)[0]
        self.points[team] += 1
        self.next[team] = self.clock + self.rng.uniform(.25, .8)
        self.flash[window], self.hue[window] = 1.3, RGB[team]
        w = self.field.windows[window]
        self.boom(w.cx, w.cy, RGB[team], life=.8, speed=.5, gravity=.8, count=40)
        self.shaking = .4

    def tap(self, player):
        if self.phase != "play" or self.clock < player.locked:
            return
        if player.group in self.targets:
            self._catch(player.group)
            player.points += 1
            player.buzz += 1
        else:
            player.locked = self.clock + PENALTY

    def draw(self, scene):
        field, a = self.field, self.field.aspect
        for i in range(len(field.windows)):
            flash = self.flash[i] if i < len(self.flash) else 0
            scene.colour[i] = self.hue[i] if flash > 0 else (.35, .5, .9)
            scene.lit[i] = max(.07, min(1.0, flash))
            scene.flash[i] = max(0.0, flash - .7)
            scene.edge[i] = (.22, .34, .6)
        for team, (i, born, life) in self.targets.items():
            age = self.clock - born
            left = max(0.0, 1 - age / life)
            pulse = .85 + .15 * math.sin(age * 12)
            w = field.windows[i]
            scene.colour[i], scene.edge[i] = RGB[team], RGB[team]
            scene.lit[i] = min(1.0, age * 7) * pulse
            scene.flash[i] = max(0.0, .8 - age * 5)
            half = (w.x1 - w.x0) / 2 * left
            scene.line(w.cx - half, w.y1 + .022, w.cx + half, w.y1 + .022, .006, RGB[team], glow=.025)
        self.draw_effects(scene)
        playing = sorted(self.seen) if self.phase != "ready" else self.teams()
        if not self.attract:
            for k, team in enumerate(playing):
                x = a / 2 + (k - (len(playing) - 1) / 2) * min(.2, a * .9 / max(1, len(playing)))
                scene.text(str(self.points[team]), x, .86, .09, RGB[team], glow=1.0)
                scene.line(x - .045, .928, x + .045, .928, .006, RGB[team], glow=.03)
        if self.phase == "play" and not self.attract:
            left = max(0.0, 1 - self.since / ROUND)
            colour = (1.0, .35, .3) if left * ROUND < 10 else (.55, .75, 1.0)
            scene.line(a / 2 - a * .4 * left, .045, a / 2 + a * .4 * left, .045, .008, colour, glow=.03)
            if 0 < left * ROUND <= 5:
                self.announce(scene, str(int(left * ROUND) + 1), WHITE, size=.1, y=.11,
                              age=1 - (left * ROUND) % 1)
        if self.phase == "ready":
            self.announce(scene, "TAP YOUR COLOUR" if not self.attract else "WHACK THE WINDOW",
                          GOLD, size=.072, y=.72 if not self.attract else .075)
            if not self.attract:
                self.countdown(scene, 2.4, y=.5)
        elif self.phase == "win":
            if len(self.winners) == 1:
                team = self.winners[0]
                self.announce(scene, "%s WINS!" % COLOURS[team][0].upper(), RGB[team], size=.18, y=.45)
            else:
                self.announce(scene, "IT'S A TIE!", GOLD, size=.16, y=.45)
