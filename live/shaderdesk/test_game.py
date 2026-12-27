"""The wall games: field, rules, players, and what they must never do to the show. No GL."""
import json
import random
import unittest

import game_api
import game_field
import game_host
from game_scene import MAX_ITEMS
from show import Store


def rect(x, y, w=.1, h=.1, **extra):
    return {"name": "w", "mode": "color", "points": [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], **extra}


FACADE = [rect(.1 + col * .22, .15 + row * .2) for row in range(3) for col in range(4)]


class Clock:
    t = 100.0

    def __call__(self):
        return self.t


def desk(zones=FACADE):
    clock = Clock()
    store = Store(clock=clock)
    if zones:
        import projection_zones
        store._doc["outputs"][0]["zones"] = projection_zones.validate_zones(zones)
    host = store.game = game_host.GameHost(game_api.StoreSource(store), 4 / 3, clock=clock, rng=random.Random(1))
    return store, host, clock


def run(host, clock, seconds, each=None):
    for _ in range(int(seconds * 30)):
        clock.t += 1 / 30
        if each:
            each()
        host.advance()


class FieldTest(unittest.TestCase):
    def test_the_windows_of_the_zones_are_the_bricks(self):
        field = game_field.from_zones(FACADE, 4 / 3)
        self.assertFalse(field.own)
        self.assertEqual(len(field.bricks), 12)
        self.assertAlmostEqual(field.windows[0].x0, .1 * 4 / 3)

    def test_without_windows_it_has_a_building_of_its_own(self):
        for zones in (None, [], [rect(0, 0, 1, 1)], [rect(.1, .1)]):
            field = game_field.from_zones(zones, 4 / 3)
            self.assertTrue(field.own)
            self.assertEqual(len(field.bricks), 15)

    def test_masks_walls_and_doors_are_not_bricks(self):
        zones = FACADE[:4] + [rect(.4, .3, mode="mask"), rect(.05, .1, .9, .3), rect(.45, .82, .1, .17)]
        field = game_field.from_zones(zones, 4 / 3)
        self.assertEqual(len(field.windows), 5)         # four windows and the door; the wall around them is left out
        self.assertEqual(len(field.bricks), 4)
        self.assertEqual(len(field.masks), 1)           # and the mask stays dark
        self.assertEqual(len(game_field.from_zones([rect(.4, .3, mode="mask")], 4 / 3).masks), 1)


class BreakerTest(unittest.TestCase):
    def test_a_ball_breaks_windows_and_the_next_level_is_faster(self):
        store, host, clock = desk()
        host.start("breaker")
        player = host.join(None)
        game = host.game

        def follow():
            if game.balls:
                host.input(player.pid, game.balls[0].x / host.aspect)

        run(host, clock, 30, follow)
        self.assertGreater(game.points, 0)
        self.assertLess(sum(game.hp), 24)
        first = game.speed()
        game.hp = [0] * len(game.hp)
        run(host, clock, 8, follow)
        self.assertEqual(game.level, 2)
        self.assertGreater(game.speed(), first)

    def test_the_ball_never_ends_up_inside_a_lit_window(self):
        store, host, clock = desk()
        host.start("breaker")
        game = host.game

        def look():
            for ball in game.balls:
                for i, window in enumerate(host.field.windows):
                    if game.hp[i] and game.phase == "play":
                        self.assertFalse(window.contains(ball.x, ball.y))

        run(host, clock, 60, look)

    def test_each_colour_has_its_paddle_and_more_phones_share_them(self):
        store, host, clock = desk()
        host.start("breaker")
        players = [host.join(None) for _ in range(20)]
        paddles = host.game.paddles()
        self.assertEqual(len(paddles), 6)
        self.assertEqual(sum(p[3] for p in paddles), 20)
        self.assertEqual(len({p.number for p in players}), 20)

    def test_the_paddle_goes_where_the_finger_is(self):
        store, host, clock = desk()
        host.start("breaker")
        player = host.join(None)
        host.input(player.pid, .9)
        clock.t += 1 / 30
        host.advance()
        self.assertGreater(player.value, .75)          # most of the way after one frame
        run(host, clock, .3, lambda: host.input(player.pid, .9))
        self.assertAlmostEqual(player.value, .9, delta=.01)


class PongTest(unittest.TestCase):
    def test_the_paddle_of_a_team_is_the_average_of_its_phones(self):
        store, host, clock = desk()
        host.start("pong")
        players = [host.join(None) for _ in range(4)]
        self.assertEqual([p.group for p in players], [0, 1, 0, 1])
        values = (1.0, .5, 0.0, .5)
        run(host, clock, 1, lambda: [host.input(p.pid, v) for p, v in zip(players, values)])
        self.assertAlmostEqual(host.game.y[0], .5, delta=.01)
        self.assertAlmostEqual(host.game.y[1], .5, delta=.01)

    def test_a_match_is_won_at_seven_and_starts_again(self):
        store, host, clock = desk()
        host.start("pong")
        phases = set()
        run(host, clock, 200, lambda: phases.add((host.game.phase, max(host.game.goals))))
        self.assertIn(("win", 7), phases)
        self.assertIn(("point", 1), phases)
        self.assertLess(max(host.game.goals), 7)


class WhackTest(unittest.TestCase):
    def test_the_first_tap_of_the_team_gets_the_window_and_hammering_does_not_pay(self):
        store, host, clock = desk()
        host.start("whack")
        one, other = host.join(None), host.join(None)
        game = host.game
        self.assertNotEqual(one.group, other.group)
        run(host, clock, 2.6)
        while one.group not in game.targets:
            run(host, clock, .1)
        host.input(one.pid, taps=1)
        self.assertEqual((game.points[one.group], game.points[other.group]), (1, 0))
        host.input(one.pid, taps=2)                     # nothing lit: locked for a moment
        self.assertGreater(one.locked, game.clock)
        while one.group not in game.targets:
            run(host, clock, .05)
        if game.clock < one.locked:
            host.input(one.pid, taps=3)
            self.assertEqual(game.points[one.group], 1)

    def test_a_round_ends_with_a_winner_and_a_new_one_starts(self):
        store, host, clock = desk()
        host.start("whack")
        player = host.join(None)
        count, phases = [0], set()

        def play():
            count[0] += 1
            host.input(player.pid, taps=count[0] // 30)
            phases.add(host.game.phase)

        run(host, clock, 60, play)
        self.assertEqual(phases, {"ready", "play", "win"})
        self.assertLess(host.game.since, 20)
        self.assertGreater(player.points, 0)


class DoorTest(unittest.TestCase):
    """The HTTP door of the phones, through the desk's real handler."""

    def test_guests_play_and_the_operator_access_applies_to_them_too(self):
        import http.client
        import threading
        from http.server import ThreadingHTTPServer
        import desk as desk_module
        from operator_access import Access
        store, host, clock = desk()
        host.start("breaker")
        server = ThreadingHTTPServer(("127.0.0.1", 0), desk_module.Handler)
        server.store = store
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            link = http.client.HTTPConnection("127.0.0.1", server.server_port, timeout=5)

            def call(path, body, **headers):
                link.request("POST", path, body, {"Content-Type": "application/json", **headers})
                reply = link.getresponse()
                return reply.status, json.loads(reply.read())

            status, me = call("/api/game/join", "{}")
            self.assertEqual((status, me["on"]), (200, True))
            self.assertEqual(call("/api/game/input", json.dumps({"id": me["id"], "p": .2}))[0], 200)
            self.assertEqual(call("/api/game/input", "x" * 300)[0], 400)
            self.assertEqual(call("/api/game/join", "{}", Origin="http://elsewhere.example")[0], 403)
            self.assertEqual(call("/api/game/nothing", "{}")[0], 404)
            server.access = Access("a" * 32)
            self.assertEqual(call("/api/game/join", "{}")[0], 401)
            self.assertEqual(call("/api/game/control", '{"action": "stop"}')[0], 401)
            self.assertTrue(host.on)
        finally:
            server.shutdown()
            server.server_close()


class HostTest(unittest.TestCase):
    def test_nothing_runs_and_nothing_is_drawn_without_a_game(self):
        store, host, clock = desk()
        self.assertIsNone(host.picture())
        self.assertFalse(host.status()["on"])

    def test_alone_it_plays_itself_and_returns_to_that_after_the_last_player(self):
        store, host, clock = desk()
        host.start("breaker")
        self.assertTrue(host.game.attract)
        player = host.join(None)
        self.assertFalse(host.game.attract)
        run(host, clock, 20)                            # the phone says nothing more: it has gone
        self.assertFalse(host.game.attract)
        run(host, clock, 20)
        self.assertTrue(host.game.attract)
        again = host.join(player.pid)                   # it wakes: the same place
        self.assertEqual(again.number, player.number)
        self.assertFalse(host.game.attract)

    def test_blackout_a_scene_and_another_effect_end_the_game(self):
        for act in (lambda s: s.update({"blackout": True}),
                    lambda s: s.scene({"action": "launch", "name": "a"}),
                    lambda s: s.set_shader("neon" if s._shader != "neon" else "plasma"),
                    lambda s: s.play({"action": "surprise"})):
            store, host, clock = desk()
            store.scene({"action": "save", "name": "a", "fade": 1})
            host.start("breaker")
            run(host, clock, 1)
            self.assertTrue(host.on)
            act(store)
            run(host, clock, .1)
            self.assertFalse(host.on, host.reason)

    def test_hold_pauses_and_blackout_refuses_a_start(self):
        store, host, clock = desk()
        host.start("breaker")
        run(host, clock, 4)
        store.update({"freeze": True})
        run(host, clock, .1)
        where = [(b.x, b.y) for b in host.game.balls]
        run(host, clock, 2)
        self.assertEqual([(b.x, b.y) for b in host.game.balls], where)
        store.update({"freeze": False, "blackout": True})
        host.stop()
        with self.assertRaises(ValueError):
            host.start("breaker")

    def test_the_autopilots_wait_for_the_game(self):
        store, host, clock = desk()
        store.play({"action": "autopilot", "on": True, "seconds": 20})
        host.start("breaker")
        for _ in range(60 * 10):
            clock.t += .1
            store.snapshot()
        self.assertTrue(host.on, host.reason)

    def test_stopping_gives_the_autopilot_its_whole_time_again(self):
        store, host, clock = desk()
        store.play({"action": "autopilot", "on": True, "seconds": 20})
        store.snapshot()
        look = store.state()["play"]["look"]
        host.start("pong")
        for _ in range(300):
            clock.t += .1
            store.snapshot()
        host.stop()
        for _ in range(150):
            clock.t += .1
            store.snapshot()
        self.assertEqual(store.state()["play"]["look"], look)

    def test_phones_leave_no_trace_in_the_show(self):
        store, host, clock = desk()
        before = json.dumps(store.state()["show"], sort_keys=True), store.state()["history"]
        host.start("breaker")
        _, reply = game_api.handle(host, "/api/game/join", {})
        for i in range(40):
            clock.t += .05
            game_api.handle(host, "/api/game/input", {"id": reply["id"], "p": i / 40, "t": i})
        state = store.state()
        self.assertEqual((json.dumps(state["show"], sort_keys=True), state["history"]), before)
        self.assertEqual(state["game"]["players"], 1)

    def test_guest_calls_are_small_and_limited(self):
        store, host, clock = desk()
        host.start("breaker")
        self.assertEqual(game_api.handle(host, "/api/game/input", {"id": "nobody-here", "p": .5})[0], 404)
        for bad in ({"id": 5}, {"id": "abcdefgh", "p": 2}, {"id": "abcdefgh", "p": "x"}):
            with self.assertRaises(ValueError):
                game_api.handle(host, "/api/game/input", bad)
        players = [game_api.handle(host, "/api/game/join", {})[0] for _ in range(30)]
        self.assertEqual(players.count(200), game_host.MAX_PLAYERS)
        self.assertEqual(players.count(409), 30 - game_host.MAX_PLAYERS)
        _, reply = game_api.handle(host, "/api/game/join", {"id": next(iter(host.players))})
        self.assertLess(len(json.dumps(reply)), 300)

    def test_a_crowd_fits_in_one_picture(self):
        store, host, clock = desk()
        for name in game_host.GAMES:
            host.start(name)
            for _ in range(24):
                host.join(None)
            run(host, clock, 8)
            scene = host.picture()
            self.assertLess(len(scene.items), MAX_ITEMS - 40, name)


if __name__ == "__main__":
    unittest.main()
