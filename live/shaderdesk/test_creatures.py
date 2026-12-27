"""Creatures: the pictures the desk accepts, approval and limits, how they move, and the routes phones use."""
import base64
import http.client
import io
import json
import random
import struct
import tempfile
import threading
import unittest
import zlib
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from PIL import Image, ImageDraw, PngImagePlugin

import creatures
import creatures_http
from creatures import Refused, Tank, read_data_url, read_picture
from creatures_sim import CELLS, Sim
from desk import Handler
from operator_access import Access
from show import Store


def png(width=128, height=128, colour=(255, 80, 40, 255), **options):
    image = Image.new("RGBA", (width, height))
    ImageDraw.Draw(image).ellipse((width * .1, height * .2, width * .9, height * .8), fill=colour)
    out = io.BytesIO()
    image.save(out, "PNG", **options)
    return out.getvalue()


def url(raw=None):
    return "data:image/png;base64," + base64.b64encode(raw or png()).decode()


def bomb(width, height):
    """A PNG that claims to be huge in a few bytes."""
    def chunk(kind, data):
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(b"\0" * 1000)) + chunk(b"IEND", b""))


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class PictureTest(unittest.TestCase):
    def test_a_good_picture_is_written_again_without_its_extras(self):
        info = PngImagePlugin.PngInfo()
        info.add_text("Author", "somebody at home")
        pixels, glow, clean = read_picture(png(pnginfo=info))
        self.assertEqual(len(pixels), 128 * 128 * 4)
        self.assertEqual(len(glow), 64 * 64 * 4)
        self.assertNotIn(b"somebody", clean)
        image = Image.open(io.BytesIO(clean))
        self.assertEqual((image.format, image.size, image.mode), ("PNG", (128, 128), "RGBA"))

    def test_the_pixels_are_premultiplied(self):
        pixels, _, _ = read_picture(png(colour=(200, 100, 50, 128)))
        at = (64 * 128 + 64) * 4
        self.assertEqual(tuple(pixels[at:at + 4]), (100, 50, 25, 128))
        self.assertEqual(tuple(pixels[:4]), (0, 0, 0, 0))

    def test_a_smaller_picture_is_centred(self):
        _, _, clean = read_picture(png(64, 32))
        self.assertGreater(Image.open(io.BytesIO(clean)).getbbox()[0], 30)

    def test_what_is_not_a_small_png_is_refused(self):
        jpeg = io.BytesIO()
        Image.new("RGB", (64, 64), "red").save(jpeg, "JPEG")
        for raw in (b"", b"hello", jpeg.getvalue(), b"<svg xmlns='http://www.w3.org/2000/svg'><script/></svg>",
                    png(129, 128), png(128, 400), bomb(60000, 60000), bomb(128, 128)[:40], png()[:60], png(4, 4)):
            with self.subTest(raw=raw[:12]), self.assertRaises(Refused):
                read_picture(raw)

    def test_an_empty_drawing_is_refused(self):
        with self.assertRaises(Refused) as caught:
            read_picture(png(colour=(255, 0, 0, 0)))
        self.assertEqual(caught.exception.code, "empty")

    def test_the_data_url_is_checked_too(self):
        for value in (None, 5, "http://example.com/a.png", "data:image/svg+xml;base64,AAAA", "data:image/png;base64,***",
                      url() + "A" * creatures.MAX_PICTURE):
            with self.subTest(value=str(value)[:30]), self.assertRaises(Refused):
                read_data_url(value)


class TankTest(unittest.TestCase):
    def setUp(self):
        self.clock = Clock()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.tank = Tank(self.temp.name, clock=self.clock)

    def send(self, phone="phone000a", address="10.0.0.1", kind="fish", wait=20):
        self.clock.now += wait
        return self.tank.submit(address, {"phone": phone, "kind": kind, "image": url()})

    def refusal(self, *args, **kwargs):
        with self.assertRaises(Refused) as caught:
            self.send(*args, **kwargs)
        return caught.exception

    def test_a_drawing_waits_until_the_operator_says_yes(self):
        self.assertFalse(self.tank.auto, "Show drawings at once is off by default")
        made = self.send()
        self.assertEqual(made["state"], "waiting")
        self.assertEqual(self.tank.summary()["waiting"], [{"id": made["id"], "kind": "fish"}])
        self.assertEqual(self.tank.status("10.0.0.1", "phone000a", made["id"])["state"], "waiting")
        self.assertTrue(self.tank.picture(made["id"]).startswith(b"\x89PNG"))
        self.tank.command({"action": "approve", "id": made["id"]})
        self.assertEqual(self.tank.status("10.0.0.1", "phone000a", made["id"])["state"], "wall")
        self.assertEqual(self.tank.summary()["wall"], 1)

    def test_no_means_no(self):
        made = self.send()
        self.tank.command({"action": "reject", "id": made["id"]})
        self.assertEqual(self.tank.status("10.0.0.1", "phone000a", made["id"])["state"], "no")
        with self.assertRaises(ValueError):
            self.tank.command({"action": "approve", "id": made["id"]})

    def test_show_at_once(self):
        self.send()
        self.tank.command({"action": "auto", "on": True})
        self.assertEqual(self.tank.summary()["wall"], 1, "what was waiting goes up")
        self.assertEqual(self.send(wait=20)["state"], "wall")

    def test_one_drawing_per_phone_every_15_seconds(self):
        self.send()
        error = self.refusal(wait=14)
        self.assertEqual((error.status, error.code), (429, "wait"))
        self.send(wait=1.5)

    def test_one_address_cannot_pose_as_a_crowd(self):
        self.send("phone000a", wait=20)
        self.assertEqual(self.refusal("phone000b", wait=1).code, "wait")
        for n in range(5):
            self.send("phone%04dx" % n, wait=4)
        self.assertEqual(self.refusal("phone999x", wait=4).code, "queue")
        self.assertEqual(self.send("phone999x", address="10.0.0.2")["state"], "waiting")

    def test_a_flood_from_one_address_opens_at_most_two_pictures_a_second(self):
        opened = []
        real = creatures.read_picture
        creatures.read_picture = lambda raw: opened.append(1) or real(raw)
        self.addCleanup(setattr, creatures, "read_picture", real)
        for n in range(200):                        # a second of it, every one a bad picture
            self.clock.now += .005
            with self.assertRaises(Refused):
                self.tank.submit("10.0.0.9", {"phone": "attacker%03d" % n, "kind": "fish",
                                              "image": url(b"\x89PNG\r\n\x1a\nrubbish")})
        self.assertLessEqual(len(opened), 3)

    def test_three_alive_per_phone_the_oldest_leaves(self):
        self.tank.command({"action": "auto", "on": True})
        ids = [self.send()["id"] for _ in range(4)]
        self.assertEqual(list(self.tank.wall), ids[1:])

    def test_the_wall_holds_32_and_the_oldest_leaves(self):
        self.tank.command({"action": "auto", "on": True})
        ids = [self.send("phone%04da" % n, "10.0.%d.%d" % (n // 200, n % 200))["id"] for n in range(40)]
        self.assertEqual(list(self.tank.wall), ids[-32:])

    def test_no_more_than_24_wait(self):
        for n in range(creatures.MAX_PENDING):
            self.send("phone%04da" % n, "10.0.0.%d" % n)
        self.assertEqual(self.refusal("phonelast", "10.0.1.1").code, "full")

    def test_bad_fields(self):
        for payload in ({"kind": "fish", "image": url()}, {"phone": "../../x", "kind": "fish", "image": url()},
                        {"phone": "phone000a", "kind": "dragon", "image": url()}, {"phone": "phone000a", "kind": "fish"}):
            self.clock.now += 20
            with self.subTest(payload=str(payload)[:60]), self.assertRaises(Refused):
                self.tank.submit("10.0.0.1", payload)
        self.assertFalse(self.tank.pending)

    def test_make_it_jump_is_for_your_own_creature_and_not_too_often(self):
        self.tank.command({"action": "auto", "on": True})
        made = self.send()
        for address, phone in (("10.0.0.2", "phone000a"), ("10.0.0.1", "phone000b")):
            with self.assertRaises(Refused):
                self.tank.trick(address, {"phone": phone, "id": made["id"]})
            self.assertEqual(self.tank.status(address, phone, made["id"])["state"], "gone")
        self.tank.trick("10.0.0.1", {"phone": "phone000a", "id": made["id"]})
        with self.assertRaises(Refused):
            self.tank.trick("10.0.0.1", {"phone": "phone000a", "id": made["id"]})
        self.clock.now += 2
        self.tank.trick("10.0.0.1", {"phone": "phone000a", "id": made["id"]})
        self.assertEqual(self.tank.wall[made["id"]].tricks, 2)

    def test_clear_and_bring_back(self):
        self.send()
        self.tank.command({"action": "approve", "id": list(self.tank.pending)[0]})
        self.send("phone000b", "10.0.0.2")
        self.tank.command({"action": "clear"})
        self.assertEqual((self.tank.summary()["wall"], self.tank.summary()["waiting"]), (0, []))
        self.assertTrue(self.tank.summary()["canRestore"])
        self.tank.command({"action": "restore"})
        self.assertEqual((self.tank.summary()["wall"], len(self.tank.summary()["waiting"])), (1, 1))

    def test_nothing_on_disk_unless_kept_and_nothing_personal_in_it(self):
        self.tank.command({"action": "auto", "on": True})
        self.send("secretphone1", "10.9.8.7", "monster")
        self.assertEqual(list(Path(self.temp.name).rglob("*")), [])
        with self.assertRaises(ValueError):
            Tank(None).command({"action": "keep"})
        self.tank.command({"action": "keep"})
        self.assertEqual(self.tank.summary()["kept"], 1)
        saved = b"".join(p.read_bytes() for p in Path(self.temp.name).rglob("*") if p.is_file())
        self.assertNotIn(b"secretphone1", saved)
        self.assertNotIn(b"10.9.8.7", saved)
        again = Tank(self.temp.name)
        self.assertEqual([d.kind for d in again.wall.values()], ["monster"])
        again.command({"action": "forget"})
        self.assertEqual(Tank(self.temp.name).summary()["wall"], 0)

    def test_our_own_keep_the_wall_company_while_few_have_drawn(self):
        own = self.tank.roster()
        self.assertEqual(len(own), creatures.OWN_SHOWN)
        self.assertGreaterEqual(len({d.kind for d in own}), 5)
        self.tank.command({"action": "auto", "on": True})
        for n in range(3):
            self.send("phone%04da" % n, "10.0.0.%d" % n)
        self.assertEqual(sum(d.guest for d in self.tank.roster()), 3)
        self.assertEqual(len(self.tank.roster()), creatures.OWN_SHOWN)

    def test_a_launch_stops_a_world_but_not_creatures_over_the_wall(self):
        for world, stays in (("aquarium", False), ("top", True)):
            self.tank.command({"action": "start", "world": world})
            self.tank.launched()
            self.assertEqual(self.tank.on, stays)
        with self.assertRaises(ValueError):
            self.tank.command({"action": "start", "world": "lava"})

    def test_what_counts_as_putting_something_on_the_wall(self):
        yes = (("scene", {"action": "launch"}), ("scene", None), ("play", {"action": "surprise"}),
               ("project", {"action": "load"}), ("demo", {}), ("shader", None))
        no = (("scene", {"action": "save"}), ("play", {"action": "hit", "on": True}),
              ("play", {"action": "autopilot", "on": False}), ("update", {}), ("project", {"action": "save"}))
        for kind, command in yes:
            self.assertTrue(creatures_http.launches(kind, command), (kind, command))
        for kind, command in no:
            self.assertFalse(creatures_http.launches(kind, command), (kind, command))


class SimTest(unittest.TestCase):
    def test_a_long_busy_night(self):
        """32 creatures of every kind, windows, all worlds, coming and going: they stay on the wall."""
        rng = random.Random(5)
        picture = read_picture(png())
        kinds = list(creatures.KINDS)
        roster = [creatures.Drawing("d%d" % n, kinds[n % len(kinds)], picture) for n in range(32)]
        sim = Sim(rng)
        sim.windows = [(.2, .2, .4, .55), (.8, .3, 1.05, .6)]
        sim.aspect = 4 / 3
        sim.sync(roster, start=True)
        self.assertEqual(len(sim.uploads()), 32)
        for frame in range(3600):
            if frame % 120 == 0:            # one leaves, one arrives, one jumps
                roster.pop(0)
                fresh = creatures.Drawing("n%d" % frame, rng.choice(kinds), picture)
                fresh.fresh = True
                roster.append(fresh)
                rng.choice(roster).tricks += 1
                sim.sync(roster)
            sim.step(1 / 30, ("aquarium", "night", "jungle", "top")[frame // 900])
            cells = [a.cell for a in sim.actors]
            self.assertEqual(len(cells), len(set(cells)))
            self.assertLessEqual(len(cells), CELLS)
            if frame % 10 == 0:
                for actor, x, y, half, angle, glow in sim.bodies():
                    self.assertTrue(-.6 < x < sim.aspect + .6 and -.6 < y < 1.4, (actor.kind, x, y))
                    self.assertTrue(.02 < half < .35)
        for _ in range(600):
            sim.step(1 / 30)
        staying = {d.id for d in roster}
        self.assertEqual({a.uid for a in sim.actors}, staying, "those told to go have gone")

    def test_frozen_time_moves_nobody(self):
        sim = Sim(random.Random(1))
        sim.sync(Tank(None).roster(), start=True)
        sim.step(.1)
        before = [(a.x, a.y, a.phase) for a in sim.actors]
        sim.step(0)
        self.assertEqual(before, [(a.x, a.y, a.phase) for a in sim.actors])


@contextmanager
def desk(access=None):
    with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        server.store = Store(data=temp)
        server.store.creatures = Tank(temp, url=lambda: creatures_http.guest_url(server.store))
        server.access = access or Access()
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()

        def call(path, body=None, headers=None, raw=None):
            data = raw if raw is not None else None if body is None else json.dumps(body).encode()
            request = Request("http://127.0.0.1:%d%s" % (server.server_port, path), data,
                              {"Content-Type": "application/json", **(headers or {})})
            try:
                with urlopen(request, timeout=10) as reply:
                    content = reply.read()
                    return reply.status, content if reply.headers["Content-Type"] != "application/json" else json.loads(content)
            except HTTPError as error:
                content = error.read()
                return error.code, json.loads(content) if content.startswith(b"{") else content
        call.port = server.server_port
        try:
            yield server.store, call
        finally:
            server.shutdown()
            thread.join()


class RoutesTest(unittest.TestCase):
    def test_a_guest_from_page_to_wall_leaves_the_show_alone(self):
        with desk() as (store, call):
            status, page = call("/draw")
            self.assertEqual(status, 200)
            self.assertIn(b"/ui/draw.js", page)
            for name in ("draw.css", "draw.js", "draw_logic.js", "draw_shapes.js", "creatures_card.js"):
                self.assertEqual(call("/ui/" + name)[0], 200, name)
            before = call("/api/state")[1]
            status, made = call("/api/draw/send", {"phone": "phone000a", "kind": "bird", "image": url()})
            self.assertEqual((status, made["state"]), (200, "waiting"))
            self.assertEqual(call("/api/creatures/picture/%s.png" % made["id"])[0], 200)
            status, summary = call("/api/creatures", {"action": "approve", "id": made["id"]})
            self.assertEqual((status, summary["wall"]), (200, 1))
            self.assertEqual(call("/api/draw/status?phone=phone000a&id=" + made["id"])[1]["state"], "wall")
            self.assertEqual(call("/api/draw/trick", {"phone": "phone000a", "id": made["id"]})[0], 200)
            after = call("/api/state")[1]
            self.assertEqual(after["show"], before["show"])
            self.assertEqual(after["history"], before["history"])
            self.assertEqual(after["creatures"]["wall"], 1)
            self.assertEqual(call("/api/creatures", {"action": "dance"})[0], 400)
            self.assertEqual(call("/api/creatures/picture/nothing.png")[0], 404)

    def test_launching_something_wins_over_a_world(self):
        with desk() as (store, call):
            call("/api/creatures", {"action": "start", "world": "night"})
            call("/api/play", {"action": "hit", "id": "flash", "on": True})
            self.assertTrue(store.creatures.on)
            self.assertEqual(call("/api/play", {"action": "look", "id": "party_1"})[0], 200)
            self.assertFalse(store.creatures.on)
            call("/api/creatures", {"action": "start", "world": "night"})
            store._run_action({"type": "scene", "name": "nothing", "rule": "a trigger"})
            self.assertTrue(store.creatures.on, "an automatic trigger does not end the show")
            store._run_action({"type": "play", "command": {"action": "look", "id": "party_2"}, "rule": "pad"})
            self.assertFalse(store.creatures.on, "a hand on a pad does")

    def test_hostile_requests(self):
        with desk() as (store, call):
            huge = http.client.HTTPConnection("127.0.0.1", call.port, timeout=5)
            huge.putrequest("POST", "/api/draw/send")
            huge.putheader("Content-Length", str(50 * 1024 * 1024))     # announced, never sent
            huge.endheaders()
            self.assertEqual(huge.getresponse().status, 413)
            huge.close()
            for body, raw in ((None, b"not json"), (None, b"[1,2]"), (None, b"[" * 50000)):
                self.assertEqual(call("/api/draw/send", body, raw=raw)[0], 400)
            self.assertEqual(call("/api/draw/other", {"phone": "phone000a"})[0], 404)
            self.assertEqual(call("/api/draw/send", {"phone": "phone000a", "kind": "fish", "image": "data:,"})[0], 400)
            self.assertEqual(call("/api/draw/send", {}, {"Origin": "http://elsewhere.example"})[0], 403)
            self.assertEqual(store.creatures.summary()["waiting"], [])

    def test_operator_access_covers_the_guests_in_one_place(self):
        with desk(Access("t" * 32)) as (store, call):
            self.assertEqual(call("/draw")[0], 200, "the page itself opens, to ask for the code")
            payload = {"phone": "phone000a", "kind": "fish", "image": url()}
            self.assertEqual(call("/api/draw/send", payload)[0], 401)
            self.assertEqual(call("/api/draw/status?phone=phone000a&id=x")[0], 401)
            self.assertEqual(call("/api/creatures", {"action": "start"})[0], 401)
            signed = {"Authorization": "Bearer " + "t" * 32}
            self.assertEqual(call("/api/draw/send", payload, signed)[0], 200)


if __name__ == "__main__":
    unittest.main()
