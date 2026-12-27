"""Touch, the wall games and the creatures on one desk: the last one put on the wall wins, and nothing is an edit."""
import unittest

import creatures
import game_api  # noqa: F401  (registers its route, as the desk does)
import rutas
from test_game import desk


class TogetherTest(unittest.TestCase):
    def setUp(self):
        self.store, self.game, clock = desk()
        self.store.creatures = self.tank = creatures.Tank(clock=clock)
        self.server = type("Server", (), {"store": self.store})()

    def post(self, path, **payload):
        status, reply = rutas.ejecutar(rutas.RUTAS_POST[path], self.server, payload)
        self.assertEqual(status, 200, reply)

    def on_the_wall(self):
        return self.game.on, self.tank.on

    def test_a_game_and_the_creatures_take_turns(self):
        for world in creatures.WORLDS:
            self.post("/api/creatures", action="start", world=world)
            self.assertEqual(self.on_the_wall(), (False, True))
            self.post("/api/game/control", action="start", game="pong")
            self.assertEqual(self.on_the_wall(), (True, False))
        self.post("/api/creatures", action="auto", on=True)     # only Start takes the wall
        self.assertEqual(self.on_the_wall(), (True, False))
        self.post("/api/creatures", action="start", world="night")
        self.assertIn("creatures", self.game.status()["ended"])

    def test_a_game_that_cannot_start_leaves_the_creatures(self):
        self.post("/api/creatures", action="start", world="aquarium")
        status, _ = rutas.ejecutar(rutas.RUTAS_POST["/api/game/control"], self.server, {"action": "start", "game": "chess"})
        self.assertEqual(status, 400)
        self.assertEqual(self.on_the_wall(), (False, True))

    def test_the_touch_page_knows_when_the_picture_is_hidden_and_its_looks_win(self):
        look = {"action": "look", "id": self.store.touch_info()["looks"][0]["id"]}
        self.post("/api/play", **look)
        self.assertTrue(self.store.touch_info()["answers"])
        for path, start, name in (("/api/game/control", {"game": "whack"}, "Games on the wall"),
                                  ("/api/creatures", {"world": "jungle"}, "Drawings")):
            self.post(path, action="start", **start)
            told = self.store.touch_info()
            self.assertEqual((told["answers"], told["look"], told["name"]), (False, None, name))
            self.assertTrue(told["looks"])
            self.post("/api/play", **look)              # the same look that is under it
            self.game.watch()
            self.assertEqual(self.on_the_wall(), (False, False), name)
            self.assertTrue(self.store.touch_info()["answers"])
        self.post("/api/creatures", action="start", world="top")
        self.assertTrue(self.store.touch_info()["answers"])     # they walk over the picture: it is still seen

    def test_none_of_them_is_an_edit(self):
        before = self.store.state()
        self.post("/api/creatures", action="start", world="top")
        self.post("/api/touch", who="ana", points=[{"id": 0, "x": .5, "y": .5, "down": True}])
        self.post("/api/game/control", action="start", game="breaker")
        after = self.store.state()
        for key in ("history", "show", "values", "shader"):
            self.assertEqual(before.get(key), after.get(key), key)


if __name__ == "__main__":
    unittest.main()
