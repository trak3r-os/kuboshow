"""Tests for amiga.py and its wiring (scenes, triggers, inputs, routes), against tools/fake_amiga.py."""
import json
import os
import stat
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "tools"))
import amiga
import desk
from amiga import AmigaLink, validate_config, validate_cue, validate_show
from fake_amiga import FakeAmiga
from model import source_ok, validate
from show import Store


def until(condition, seconds=4.0):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if condition():
            return True
        time.sleep(.005)
    return False


class Recorder:
    """What the Store asks of the link, without a network."""
    def __init__(self): self.cues, self.turns = [], []
    def cue(self, cue): self.cues.append(cue)
    def feed(self, links, source, value):
        self.turns += [(link["param"], value) for link in links if link["source"] == source]


class ValidationTest(unittest.TestCase):
    def test_cue(self):
        cue = {"effect": "plasma", "text": "  hi\nthere ", "speed": 50, "params": {"zoom": 3}}
        self.assertEqual(validate_cue(cue), dict(cue, text="hi there"))
        for bad in ({}, None, {"effect": "../x"}, {"effect": "a b"}, {"effect": "x\nquit"}, {"text": "x" * 128},
                    {"text": 3}, {"speed": 1001}, {"speed": True}, {"speed": 1.5}, {"params": {"a b": 1}},
                    {"params": {"zoom\nquit": 1}}, {"params": {"zoom": "3"}}, {"run": "x"}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_cue(bad)

    def test_text_can_never_carry_a_second_command(self):
        for text in ("a\nquit", "a\r\nquit", "a\x00quit", "a\u2028quit"):
            self.assertNotRegex(validate_cue({"text": text})["text"], r"[\x00-\x1f\u2028]")

    def test_connection(self):
        config = validate_config({"enabled": True, "host": " 192.168.1.9 ", "token": "abc"})
        self.assertEqual(config, {"enabled": True, "host": "192.168.1.9", "port": 6800, "token": "abc"})
        self.assertEqual(validate_config({"port": 7000}, config)["token"], "abc")
        self.assertEqual(validate_config({"token": ""}, config)["token"], "")
        for bad in ({"enabled": True}, {"host": "8.8.8.8"}, {"host": "a/b"}, {"host": "0.0.0.0"}, {"port": 0}, {"port": "80"},
                    {"token": "with space"}, {"token": "a\nb"}, {"enabled": 1}, []):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_config(bad)

    def test_names_must_lead_to_the_local_network(self):
        original = amiga.socket.gethostbyname
        try:
            amiga.socket.gethostbyname = lambda name: "93.184.216.34"
            with self.assertRaises(OSError):
                amiga.resolve("example.com")
            amiga.socket.gethostbyname = lambda name: "192.168.2.138"
            self.assertEqual(amiga.resolve("amiga.local"), "192.168.2.138")
        finally:
            amiga.socket.gethostbyname = original

    def test_show(self):
        good = {"scenes": {"Intro": {"effect": "boing"}},
                "links": [{"source": "audio.bass", "param": "zoom", "low": 0, "high": .5}]}
        self.assertEqual(validate_show(good, source_ok)["links"][0]["high"], .5)
        link = good["links"][0]
        for bad in ([], {"x": 1}, {"scenes": []}, {"scenes": {"": {"effect": "a"}}}, {"scenes": {"A": {}}},
                    {"links": [dict(link, source="nothing")]}, {"links": [link, link]}, {"links": [dict(link, low=-1)]},
                    {"links": [dict(link, param="a b")]}, {"links": [dict(link, more=1)]}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                validate_show(bad, source_ok)

    def test_document_keeps_it_and_old_shows_do_not_change(self):
        self.assertNotIn("amiga", validate({}))
        self.assertNotIn("amiga", validate({"amiga": {}}))
        doc = validate({"amiga": {"scenes": {"Intro": {"effect": "boing"}}}})
        self.assertEqual(validate(json.loads(json.dumps(doc)))["amiga"], {"scenes": {"Intro": {"effect": "boing"}}, "links": []})


class LinkTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeAmiga()
        self.addCleanup(lambda: self.fake.close())
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.path = os.path.join(self.folder.name, "amiga.json")
        self.link = AmigaLink(self.path, gap=.01, poll=.05, retry=(.05,))
        self.addCleanup(lambda: self.link.stop())

    def on(self, **extra):
        self.link.configure({"enabled": True, "host": "127.0.0.1", "port": self.fake.port, **extra})
        self.assertTrue(until(lambda: self.link.status()["online"] and self.link.status()["effects"]), self.link.status())

    def test_connects_and_reports(self):
        self.on()
        status = self.link.status()
        self.assertEqual(status["now"]["effect"], "plasma")
        self.assertIn("tunel", status["effects"])
        self.assertEqual([p["name"] for p in status["params"]], ["velocidad", "zoom", "colores"])
        self.assertEqual(len(self.fake.sockets), 1)

    def test_cue_is_delivered_in_order(self):
        self.on()
        self.link.cue({"effect": "boing", "text": "hola", "speed": 50, "params": {"giro": -5}})
        self.assertTrue(until(lambda: self.fake.values.get("giro") == -5))
        self.assertEqual(self.fake.log[-4:], ["text hola", "speed 50", "load boing", "set giro -5"])
        self.assertTrue(until(lambda: self.link.status()["now"]["effect"] == "boing" and not self.link.status()["waiting"]))

    def test_unknown_effect_is_reported_and_its_controls_skipped(self):
        self.on()
        self.link.cue({"effect": "nope", "params": {"zoom": 9}})
        self.assertTrue(until(lambda: "no existe" in self.link.status()["refused"]))
        self.assertTrue(self.link.status()["online"])
        self.assertEqual(self.fake.values["zoom"], 4)
        self.link.cue({"effect": "tunel"})
        self.assertTrue(until(lambda: self.fake.effect == "tunel" and self.link.status()["refused"] == ""))

    def test_knob_is_scaled_and_coalesced(self):
        self.on()
        self.link._gap = .05
        for step in range(2001):
            self.link.turn("zoom", step / 2000)
        self.assertTrue(until(lambda: self.fake.values["zoom"] == 12))
        self.assertLess(sum(line.startswith("set") for line in self.fake.log), 60)
        self.link.turn("missing", 1)
        self.link.turn("zoom", 5)
        time.sleep(.1)
        self.assertEqual(self.fake.values["zoom"], 12)
        self.assertNotIn("missing", " ".join(self.fake.log))

    def test_commands(self):
        self.on()
        for payload, check in (({"action": "pause"}, lambda: self.fake.paused), ({"action": "resume"}, lambda: not self.fake.paused),
                               ({"action": "next"}, lambda: self.fake.effect == "scroller"),
                               ({"action": "previous"}, lambda: self.fake.effect == "plasma"),
                               ({"action": "cycle", "seconds": 20}, lambda: self.fake.show == 20),
                               ({"action": "info", "on": False}, lambda: not self.fake.info)):
            self.link.command(payload)
            self.assertTrue(until(check), payload)
        for bad in ({"action": "quit"}, {"action": "run"}, {"action": "cycle", "seconds": -1}, {"action": "info"}, [], {}):
            with self.assertRaises(ValueError, msg=repr(bad)):
                self.link.command(bad)
        self.assertNotIn("quit", self.fake.log)

    def test_cue_waits_for_the_amiga_to_come_back(self):
        self.on()
        port = self.fake.port
        self.fake.close()
        self.assertTrue(until(lambda: not self.link.status()["online"]))
        self.assertTrue(self.link.status()["error"])
        self.link.turn("zoom", 1)
        self.link.cue({"effect": "boing", "params": {"giro": 7}})
        self.link.cue({"effect": "fuego"})
        self.assertTrue(self.link.status()["waiting"])
        self.fake = FakeAmiga(port)
        self.assertTrue(until(lambda: self.fake.effect == "fuego"), self.link.status())
        self.assertFalse([line for line in self.fake.log if line.startswith("set")])

    def test_frozen_amiga_never_blocks_the_desk(self):
        self.on()
        self.fake.silent = True
        started = time.monotonic()
        for step in range(200):
            self.link.turn("zoom", step / 200)
            self.link.cue({"effect": "tunel"})
            self.link.status()
        self.assertLess(time.monotonic() - started, .5)

    def test_password(self):
        self.fake.token = "secreto"
        self.link.configure({"enabled": True, "host": "127.0.0.1", "port": self.fake.port, "token": "bad"})
        self.assertTrue(until(lambda: "refused" in self.link.status()["error"]))
        self.on(token="secreto")
        self.assertNotIn("secreto", json.dumps(self.link.status()))
        self.assertTrue(self.link.status()["hasToken"])

    def test_something_else_on_the_port(self):
        answers = [b"HTTP/1.1 400 Bad\r\n", b"OK []\n", b"OK {\"params\": [1]}\n", b"OK nope\n"]
        for answer in answers:
            class Odd(FakeAmiga):
                def command(self, line): return answer.decode()
            odd = Odd()
            link = AmigaLink(gap=.01, poll=.05, retry=(.05,))
            link.configure({"enabled": True, "host": "127.0.0.1", "port": odd.port})
            self.assertTrue(until(lambda: "DemoConfig" in link.status()["error"]), (answer, link.status()))
            self.assertTrue(link._thread.is_alive())
            link.stop(), odd.close()

    def test_settings_survive_a_restart_and_are_private(self):
        self.on(token="")
        self.link.configure({"token": "abc"})
        self.assertEqual(stat.S_IMODE(os.stat(self.path).st_mode), 0o600)
        again = AmigaLink(self.path)
        self.assertEqual((again.status()["host"], again.status()["enabled"], again.status()["hasToken"]), ("127.0.0.1", True, True))
        with open(self.path, "w") as stream:
            stream.write("{broken")
        self.assertFalse(AmigaLink(self.path).status()["enabled"])

    def test_switched_off_does_nothing(self):
        self.link.cue({"effect": "boing"})
        self.link.turn("zoom", 1)
        self.assertFalse(self.link.status()["waiting"])
        self.assertIsNone(self.link._thread)
        with self.assertRaises(ValueError):
            self.link.command({"action": "pause"})
        self.on()
        self.link.configure({"enabled": False})
        self.assertTrue(until(lambda: not self.link.status()["online"]))
        self.link.cue({"effect": "boing"})
        time.sleep(.1)
        self.assertEqual(self.fake.effect, "plasma")

    def test_picture(self):
        self.assertIsNone(self.link.screen())
        self.on()
        image = self.link.screen()
        self.assertTrue(image.startswith(b"BM"))
        self.link.screen()
        self.assertEqual(self.fake.pictures, 1)             # the second one came from memory


class ShowTest(unittest.TestCase):
    def setUp(self):
        self.now = [100.0]
        self.store = Store(clock=lambda: self.now[0])
        self.store.amiga = self.link = Recorder()
        for name in ("Intro", "Drop"):
            self.store.scene({"action": "save", "name": name})
        self.store.set_amiga({"scenes": {"Intro": {"effect": "boing", "text": "hola"}, "Ghost": {"effect": "x"}},
                              "links": [{"source": "audio.bass", "param": "zoom", "low": 0, "high": 1}]})

    def amiga(self):
        return self.store.state()["show"].get("amiga")

    def test_scene_launch_sends_its_cue(self):
        self.assertNotIn("Ghost", self.amiga()["scenes"])
        self.store.scene({"action": "launch", "name": "Drop"})
        self.assertEqual(self.link.cues, [])
        self.store.scene({"action": "launch", "name": "Intro"})
        self.assertEqual(self.link.cues, [{"effect": "boing", "text": "hola"}])

    def test_stage_does_not_touch_the_amiga_until_take(self):
        self.store.scene({"action": "stage", "name": "Intro"})
        self.assertEqual(self.link.cues, [])
        self.store.scene({"action": "take", "revision": self.store.state()["scene"]["staged"]["revision"]})
        self.assertEqual(len(self.link.cues), 1)

    def test_inputs_reach_the_links(self):
        self.store.input({"source": "audio.bass", "value": .5})
        self.store.input({"source": "audio.mid", "value": .9})
        self.assertEqual(self.link.turns, [("zoom", .5)])

    def test_trigger(self):
        self.store.set_triggers([{"id": "r1", "source": "audio.beat", "cond": {"type": "rise"},
                                  "action": {"type": "amiga", "effect": "fuego"}}])
        self.store.input({"source": "audio.beat", "value": 1.0})
        self.assertEqual(self.link.cues, [{"effect": "fuego"}])
        with self.assertRaises(ValueError):
            self.store.set_triggers([{"id": "r1", "source": "audio.beat", "cond": {"type": "rise"},
                                      "action": {"type": "amiga", "effect": "no way"}}])

    def test_scene_edits_carry_the_cue(self):
        self.store.scene({"action": "rename", "name": "Intro", "new_name": "Start"})
        self.store.scene({"action": "duplicate", "name": "Start", "new_name": "Again"})
        self.assertEqual(set(self.amiga()["scenes"]), {"Start", "Again"})
        self.store.scene({"action": "save", "name": "Start"})
        self.assertIn("Start", self.amiga()["scenes"])
        self.store.scene({"action": "delete", "name": "Start"})
        self.assertEqual(set(self.amiga()["scenes"]), {"Again"})

    def test_undo_and_empty(self):
        self.store.set_amiga({})
        self.assertIsNone(self.amiga())
        self.store.history({"action": "undo"})
        self.assertIn("Intro", self.amiga()["scenes"])

    def test_works_without_a_link(self):
        self.store.amiga = None
        self.store.scene({"action": "launch", "name": "Intro"})
        self.store.input({"source": "audio.bass", "value": .5})


class RouteTest(unittest.TestCase):
    def setUp(self):
        self.fake = FakeAmiga()
        self.addCleanup(self.fake.close)
        store = Store()
        store.amiga = AmigaLink(gap=.01, poll=.05, retry=(.05,))
        self.addCleanup(store.amiga.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), desk.Handler)
        self.server.store, self.server.access = store, desk.Access()
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def ask(self, path, payload=None):
        request = urllib.request.Request("http://127.0.0.1:%d%s" % (self.server.server_port, path),
                                         None if payload is None else json.dumps(payload).encode(), {"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=5) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.read()

    def test_whole_path(self):
        self.assertFalse(json.loads(self.ask("/api/amiga")[1])["enabled"])
        self.assertEqual(self.ask("/api/amiga/screen.bmp")[0], 404)
        code, body = self.ask("/api/amiga", {"action": "connect", "enabled": True, "host": "127.0.0.1", "port": self.fake.port})
        self.assertEqual(code, 200, body)
        self.assertTrue(until(lambda: json.loads(self.ask("/api/amiga")[1])["online"]))
        self.assertEqual(self.ask("/api/amiga", {"action": "cue", "effect": "tunel"})[0], 200)
        self.assertTrue(until(lambda: self.fake.effect == "tunel"))
        self.assertTrue(self.ask("/api/amiga/screen.bmp?1")[1].startswith(b"BM"))
        self.assertEqual(self.ask("/api/amiga", {"action": "quit"})[0], 400)
        code, body = self.ask("/api/amiga", {"action": "show", "config": {"links": [{"source": "audio.bass", "param": "zoom"}]}})
        self.assertEqual((code, len(json.loads(body)["show"]["amiga"]["links"])), (200, 1))

    def test_operator_password_protects_it(self):
        self.server.access = desk.Access("x" * 32)
        self.assertEqual(self.ask("/api/amiga")[0], 401)
        self.assertEqual(self.ask("/api/amiga/screen.bmp")[0], 401)


if __name__ == "__main__":
    unittest.main()
