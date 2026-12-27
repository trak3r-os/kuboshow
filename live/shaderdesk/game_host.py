"""The host of the wall games: who is playing, a fixed step with its own clock, and the picture of the moment.

It has no thread. The renderer (and the phones, asking) call advance(), which catches the game up to now; with no
game on there is nothing to do. It lives beside the show and never writes to it. `source` (game_api.StoreSource)
says what the desk is doing: a launch, Blackout or another show ends the game, Freeze pauses it."""
import math
import random
import re
import secrets
import threading
import time

import game_field
import game_font
from game_breaker import Breaker
from game_pong import Pong
from game_scene import Scene
from game_whack import Whack

GAMES = {game.NAME: game for game in (Breaker, Pong, Whack)}
STEP = 1 / 120
SPEEDS = {"slow": .75, "normal": 1.0, "fast": 1.4}
MAX_PLAYERS = 24
AWAY = 5.0              # seconds without a word before a phone stops playing (it sleeps, or it left)
FORGET = 600.0          # and before its place is given away
ATTRACT_AFTER = 30.0    # with nobody, the wall goes back to showing how to join
_PID = re.compile(r"[A-Za-z0-9_-]{6,32}")


class Player:
    def __init__(self, pid, number, now):
        self.pid, self.number, self.group = pid, number, 0
        self.seen = self.at = now
        self.target = self.value = .5
        self.velocity = 0.0
        self.taps = 0
        self.buzz = self.points = 0
        self.locked = 0.0
        self.tokens = 40.0


class GameHost:
    def __init__(self, source, aspect=4 / 3, clock=time.monotonic, rng=None):
        self.source, self.aspect, self.clock = source, aspect, clock
        self.rng = rng or random.Random()
        self.lock = threading.RLock()
        self.on = False
        self.game = None
        self.speed_name, self.speed = "normal", 1.0
        self.players = {}
        self.field = game_field.own_building(aspect)
        self.reason = None          # why the last game ended, for the desk
        self._key = None
        self._time = self._idle_since = 0.0
        self._paused = False
        self._field_checked = 0.0

    # ---- the operator ----
    def start(self, name, speed=None):
        if name not in GAMES:
            raise ValueError("Unknown game.")
        state = self.source.state()
        if state["blackout"] or state["freeze"]:
            raise ValueError("Turn Blackout off first." if state["blackout"] else "Turn Hold off first.")
        zones = self.source.zones()
        game_font.atlas()           # the letters and the QR are made here, by the request, not while a frame waits
        url = self.source.url()
        if url:
            self.source.qr(url)
        with self.lock:
            if speed is not None:
                self.set_speed(speed)
            self.on, self.reason, self._key, self._paused = True, None, state["key"], False
            self.field = game_field.from_zones(zones, self.aspect)
            self._time = self._field_checked = self.clock()
            self.game = GAMES[name](self)
            self._idle_since = None
            placed = []
            for player in sorted(self.players.values(), key=lambda p: p.number):
                player.points = 0
                self.game.assign(player, placed)
                if self.clock() - player.seen < AWAY:
                    placed.append(player)
            self.game.attract = not self.playing()
            self.game.reset()
        return self.status()

    def stop(self, reason=None):
        with self.lock:
            if self.on:
                self.on, self.game, self.reason = False, None, reason
        return self.status()

    def set_speed(self, name):
        if name not in SPEEDS:
            raise ValueError("The speed is slow, normal or fast.")
        with self.lock:
            self.speed_name, self.speed = name, SPEEDS[name]

    def status(self):
        with self.lock:
            return {"on": self.on, "game": self.game.NAME if self.on else None, "speed": self.speed_name,
                    "players": len(self.playing()), "ownBuilding": self.on and self.field.own, "ended": self.reason}

    def watch(self):
        """What the desk is doing decides first: call it without holding self.lock (the store has its own)."""
        if not self.on:
            return
        state = self.source.state()
        if state["blackout"]:
            self.stop("Blackout")
        elif state["key"] != self._key:
            self.stop("Something else was put on the wall")
        else:
            self._paused = state["freeze"]

    # ---- phones ----
    def playing(self):
        now = self.clock()
        return [p for p in self.players.values() if now - p.seen < AWAY]

    def _place(self, player):
        if self.game is not None:
            self.game.assign(player, [p for p in self.playing() if p is not player])

    def join(self, pid=None):
        """The player of this phone, made if need be. Raises ValueError when the wall is full."""
        now = self.clock()
        with self.lock:
            player = self.players.get(pid) if isinstance(pid, str) else None
            if player is None:
                self.players = {k: p for k, p in self.players.items() if now - p.seen < FORGET}
                if len(self.playing()) >= MAX_PLAYERS:
                    raise ValueError("The wall is full.")
                if len(self.players) >= MAX_PLAYERS:
                    del self.players[min(self.players.values(), key=lambda p: p.seen).pid]
                if not (isinstance(pid, str) and _PID.fullmatch(pid)):
                    pid = secrets.token_urlsafe(9)
                numbers = {p.number for p in self.players.values()}
                player = self.players[pid] = Player(pid, next(n for n in range(1, 99) if n not in numbers), now)
                player.seen = now - AWAY
                self._place(player)
            elif now - player.seen >= AWAY:
                self._place(player)         # back from sleep: the sides may have changed meanwhile
            player.seen, player.taps = now, 0
            self._arrive()
            return player

    def _arrive(self):
        """The first phone ends the demonstration: a fresh game."""
        if self.on and self.game.attract and self.playing():
            self.game.attract = False
            for player in self.players.values():
                player.points = 0
            self.game.reset()
        self._idle_since = None

    def leave(self, pid):
        with self.lock:
            self.players.pop(pid, None)

    def input(self, pid, value=None, taps=None):
        """One message of a phone: where the finger is (0..1) and how many times it has tapped."""
        now = self.clock()
        with self.lock:
            player = self.players.get(pid)
            if player is None:
                return None
            player.tokens = min(60.0, player.tokens + (now - player.seen) * 30)
            if player.tokens < 1:
                return player
            player.tokens -= 1
            if now - player.seen >= AWAY:
                self._place(player)
            player.seen = now
            self._arrive()
            if value is not None:
                value = max(0.0, min(1.0, float(value)))
                dt = now - player.at
                player.velocity = max(-3.0, min(3.0, (value - player.target) / dt)) if .005 < dt < .25 else 0.0
                player.target, player.at = value, now
            if taps is not None:
                if taps > player.taps and self.on:
                    self.game.tap(player)
                player.taps = taps
            return player

    # ---- the step ----
    def advance(self):
        """Catches the game up with the clock, in steps of STEP."""
        self.watch()
        zones = None
        now = self.clock()
        if self.on and now - self._field_checked > 1.0:      # zones moved while playing
            self._field_checked = now
            zones = self.source.zones()
        with self.lock:
            if not self.on:
                return
            if zones is not None:
                field = game_field.from_zones(zones, self.aspect)
                if field.key != self.field.key:
                    self.field = field
            if self._paused or now - self._time > .5:
                self._time = now - STEP
            active = self.playing()
            if not self.game.attract and not active:
                if self._idle_since is None:
                    self._idle_since = now
                elif now - self._idle_since > ATTRACT_AFTER:
                    self.game.attract = True
                    self.game.reset()
            if self._paused:
                return
            while self._time + STEP <= now:
                self._time += STEP
                for player in active:
                    age = min(.1, max(0.0, self._time - player.at))
                    goal = max(0.0, min(1.0, player.target + player.velocity * age))
                    player.value += (goal - player.value) * (1 - math.exp(-STEP / .022))
                self.game.tick(STEP)

    def picture(self):
        """The Scene of this moment, or None when no game is on."""
        self.advance()
        with self.lock:
            if not self.on:
                return None
            scene = Scene(self.field)
            self.game.draw(scene)
            scene.halos()
            if self.game.attract:
                self._invite(scene)
            elif self.game.phase not in ("clear", "over", "win"):
                url = self.source.url()
                if url:
                    scene.text(url.split("//")[-1], self.aspect / 2, .982, .017, (.6, .72, .9), alpha=.7, glow=.3)
            return scene

    def _invite(self, scene):
        """How to join: the address and its QR code, in a card under the windows where there is room for one."""
        url = self.source.url()
        if not url:
            return
        a = self.aspect
        address = url.split("//")[-1]
        code = self.source.qr(url)
        side = .195 if code else 0.0
        words = min(a * .42, .62)
        width = side + words + .055
        lowest = max((w.y1 for w in self.field.windows if w.brick), default=0.0)
        y0 = min(.69, max(.66, lowest + .014))
        y1 = y0 + .222
        x0 = (a - width) / 2 if lowest + .014 <= .69 and self.game.AXIS != "y" else a - width - .02
        x1 = x0 + width
        scene.panel(x0, y0, x1, y1, .028, alpha=.93)
        scene.line(x0 + .03, y0, x1 - .03, y0, .002, (.18, .9, .77), glow=.02, solid=0.0)
        if code:
            scene.qr_code(x0 + .014, y0 + .014, x0 + .014 + side, y0 + .014 + side, url)
        cx = x0 + side + .028 + words / 2
        pulse = .92 + .08 * math.sin(self.game.clock * 3)
        size = min(.05, .05 * words * .94 / game_font.width("SCAN TO PLAY", .05))
        scene.text("SCAN TO PLAY", cx, y0 + .064, size, alpha=pulse, glow=1.0)
        scene.text(self.game.TITLE.upper(), cx, y0 + .117, size * .56, (.18, .9, .77), glow=.4)
        small = min(.026, .026 * words * .96 / game_font.width(address, .026))
        scene.text(address, cx, y0 + .173, small, (.8, .9, 1.0), glow=.3)
