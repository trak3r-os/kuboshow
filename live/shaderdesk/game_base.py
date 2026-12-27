"""What the wall games share: sparks, shake, big words and the digits of a countdown."""
import math

import game_font
from game_scene import WHITE, rgb

COLOURS = [("cyan", "#2ee6c5"), ("pink", "#ff4fa3"), ("yellow", "#ffd43b"),
           ("blue", "#5b9dff"), ("orange", "#ff9f43"), ("green", "#7cf25a")]
RGB = [rgb(value) for _, value in COLOURS]
GOLD = (1.0, .83, .42)


class Game:
    """One game. The host calls step() at a fixed rate and draw() once a picture.

    A player is game_host.Player: `value` is where their finger is (0..1, already smoothed), `group` what assign()
    gave them. In attract and while nobody is connected the game plays itself."""
    NAME = TITLE = ""
    AXIS = "x"          # what the phone sends: "x", "y" or "tap"

    def __init__(self, host):
        self.host = host
        self.rng = host.rng
        self.sparks = []        # [born, x, y, life, colour, seed, speed, gravity, count]
        self.clock = 0.0
        self.shaking = 0.0
        self.phase, self.since = "ready", 0.0
        self.attract = True

    @property
    def field(self):
        return self.host.field

    def enter(self, phase):
        self.phase, self.since = phase, 0.0

    def tick(self, dt):
        self.clock += dt
        self.since += dt
        self.shaking = max(0.0, self.shaking - dt * 3.5)
        if self.sparks and self.clock - self.sparks[0][0] > 3:
            self.sparks = [s for s in self.sparks if self.clock - s[0] < s[3]]
        self.step(dt)

    def boom(self, x, y, colour, life=.6, speed=.42, gravity=.9, count=24):
        self.sparks.append([self.clock, x, y, life, colour, self.rng.random() * 100, speed, gravity, count])
        del self.sparks[:-40]

    def fireworks(self, dt, colours, every=.22):
        """A volley somewhere over the wall, about every `every` seconds."""
        if self.rng.random() < dt / every:
            a = self.field.aspect
            self.boom(self.rng.uniform(.12, .88) * a, self.rng.uniform(.12, .6), self.rng.choice(colours),
                      life=self.rng.uniform(1.0, 1.6), speed=self.rng.uniform(.3, .5), gravity=.35, count=40)

    def draw_effects(self, scene):
        for born, x, y, life, colour, seed, speed, gravity, count in self.sparks[-24:]:
            scene.burst(x, y, self.clock - born, life, colour, seed, speed, gravity, count)
        if self.shaking > 0:
            amount = self.shaking ** 2 * .007
            scene.shake = (amount * math.sin(self.clock * 83), amount * math.cos(self.clock * 71))

    def announce(self, scene, words, colour=WHITE, size=.14, y=.5, age=None):
        """A big word that lands: it starts larger and settles."""
        age = self.since if age is None else age
        pop = 1 + .6 * max(0.0, 1 - age / .18)
        size = min(size, size * self.field.aspect * .9 / game_font.width(words, size))     # long words stay on the wall
        scene.text(words, self.field.aspect / 2, y, size * pop, colour, min(1.0, age / .08), glow=1.0)

    def countdown(self, scene, length, y=.66, go="GO!"):
        """3 2 1 spread over `length` seconds."""
        left = length - self.since
        if left <= 0:
            return
        part = length / 3
        number = min(3, int(left / part) + 1)
        self.announce(scene, str(number), size=.2, y=y, age=part - (left - (number - 1) * part))

    # ---- each game fills these in ----
    def reset(self):
        raise NotImplementedError

    def step(self, dt):
        raise NotImplementedError

    def draw(self, scene):
        raise NotImplementedError

    def assign(self, player, others):
        """Gives a player their place: sets `group`."""
        counts = [sum(o.group == g for o in others) for g in range(len(RGB))]
        player.group = counts.index(min(counts))

    def look(self, player):
        """(colour as "#rrggbb", side: "left" | "right" | "") of a player, for the phone."""
        return COLOURS[player.group][1], ""

    def scores(self):
        return []

    def shown_score(self, player):
        return 0

    def tap(self, player):
        pass

    def waiting(self, player):
        """True while this phone has nothing to do until the next round."""
        return False
