import json
import os
import signal
import socket
import subprocess
import sys
import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.request import Request, urlopen

import recovery
from recovery import MAX_ATTEMPTS, PLAYING_INTERVAL, STABLE, Recovery
from show import Store


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self):
        return self.now


class RecoveryCase(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.data = Path(temp.name)
        self.folder = self.data / "recovery"

    def desk(self, project=None, fallback=False):
        """A desk that has just started: (store, recovery, clock, whether the session was restored)."""
        clock = Clock()
        store = Store(str(self.data), clock)
        store.recovery = Recovery(self.folder, store, clock=clock, wall=lambda: 1_700_000_000.0)
        restored = store.recovery.boot(project, fallback)
        if project and not restored:
            store.project({"action": "load", "name": project})
        return store, store.recovery, clock, restored

    def stored(self, name="session.json"):
        return json.loads((self.folder / name).read_text(encoding="utf-8"))

    @staticmethod
    def with_scenes(store):
        store.update({"hue": .1})
        store.scene({"action": "save", "name": "Intro", "fade": 2})
        store.set_shader("plasma")
        store.update({"hue": .8})
        store.scene({"action": "save", "name": "Drop"})


class RestoreTests(RecoveryCase):
    def test_unsaved_edits_survive_a_power_cut(self):
        store, rec, _, restored = self.desk()
        self.assertFalse(restored)
        self.with_scenes(store)
        store.update({"text": "Gala ñ €", "level": .37})
        self.assertTrue(rec.tick())                 # and then the power goes: no close()
        before = store.state()
        store, rec, _, restored = self.desk()
        self.assertTrue(restored)
        after = store.state()
        for key in ("show", "shader", "values", "scene"):
            self.assertEqual(after[key], before[key], key)
        self.assertEqual(after["recovery"]["restored"],
                         {"name": "Untitled", "scene": None, "savedAt": 1_700_000_000.0, "unsaved": True})
        self.assertTrue(after["recovery"]["unsaved"])

    def test_the_scene_on_air_comes_back_without_a_new_fade(self):
        store, rec, _, _ = self.desk()
        self.with_scenes(store)
        store.scene({"action": "launch", "index": 0})
        store.update({"hue": .25})                  # tweak over the scene
        rec.tick()
        store, _, _, _ = self.desk()
        state = store.state()
        self.assertEqual((state["scene"]["current"], state["scene"]["cue"], state["shader"]), ("Intro", 0, "neon"))
        self.assertEqual(state["values"]["hue"], .25)
        self.assertNotIn("sceneTransition", store.snapshot())
        store.scene({"action": "next"})
        self.assertEqual(store.state()["scene"]["current"], "Drop")

    def test_transport_and_auto_cycle_come_back(self):
        store, rec, clock, _ = self.desk()
        store.configure(dict(store.state()["show"], duration=60))
        self.with_scenes(store)
        store.scene({"action": "launch", "index": 1})
        store.scene({"action": "auto", "on": True, "unit": "seconds", "interval": 20})
        store.transport({"action": "seek", "position": 3})
        store.transport({"action": "play"})
        clock.now += 2
        rec.tick()
        store, _, clock, _ = self.desk()
        state = store.state()
        self.assertTrue(state["playing"])
        self.assertAlmostEqual(state["position"], 5)
        self.assertEqual({k: state["scene"]["auto"][k] for k in ("on", "unit", "interval")},
                         {"on": True, "unit": "seconds", "interval": 20})
        clock.now += 1
        self.assertAlmostEqual(store.state()["position"], 6)

    def test_scene_layers_come_back(self):
        store, rec, _, _ = self.desk()
        layer = {"id": "one", "name": "One", "source": "neon", "enabled": True, "opacity": 1.0, "blend": "normal",
                 "mask": None, "params": {}}
        self.with_scenes(store)
        store.scene({"action": "launch", "index": 0})
        store.layers({"action": "apply", "layers": [layer]})
        rec.tick()
        expected = store.state()["activeLayers"]
        self.assertEqual(len(expected), 1)
        self.assertEqual(self.desk()[0].state()["activeLayers"], expected)

    def test_never_restored_dark_or_frozen(self):
        store, rec, _, _ = self.desk()
        store.update({"hue": .3, "blackout": True, "freeze": True})
        rec.tick()
        values = self.desk()[0].state()["values"]
        self.assertEqual((values["blackout"], values["freeze"], values["hue"]), (False, False, .3))

    def test_an_untouched_desk_restores_silently(self):
        _, rec, _, _ = self.desk()
        rec.tick()
        _, rec, _, restored = self.desk()
        self.assertTrue(restored)
        self.assertIsNone(rec.status()["restored"])

    def test_saved_project_with_later_edits(self):
        store, rec, _, _ = self.desk()
        store.update({"hue": .2})
        store.project({"action": "save", "name": "Friday"})
        rec.tick()
        self.assertFalse(rec.status()["unsaved"])
        store.update({"hue": .9})
        rec.tick()
        self.assertTrue(rec.status()["unsaved"])
        store, rec, _, _ = self.desk()
        self.assertEqual(store.state()["values"]["hue"], .9)
        saved = json.loads((self.data / "Friday.json").read_text())
        self.assertEqual(saved["base"]["hue"], .2)          # the project file is the operator's
        rec.command({"action": "discard"})
        state = store.state()
        self.assertEqual((state["values"]["hue"], state["recovery"]["restored"]), (.2, None))
        store.history({"action": "undo"})                   # discarding is an edit like any other
        self.assertEqual(store.state()["values"]["hue"], .9)

    def test_discard_without_a_saved_project_opens_an_empty_show(self):
        store, rec, _, _ = self.desk()
        self.with_scenes(store)
        rec.tick()
        store, rec, _, _ = self.desk()
        state = rec.command({"action": "discard"})
        self.assertEqual((state["show"]["scenes"], state["shader"]), ([], "neon"))
        rec.tick()
        self.assertFalse(rec.status()["unsaved"])

    def test_keep_and_save_clear_the_notice(self):
        for clear in (lambda s, r: r.command({"action": "keep"}),
                      lambda s, r: s.project({"action": "save", "name": "Kept"}),
                      lambda s, r: s.demo("neon_stage")):
            store, rec, _, _ = self.desk()
            store.update({"hue": .61})
            rec.tick()
            store, rec, _, _ = self.desk()
            self.assertIsNotNone(rec.status()["restored"])
            clear(store, rec)
            self.assertIsNone(rec.status()["restored"])

    def test_every_demo_round_trips(self):
        for name in Store()._demo_names():
            with self.subTest(name):
                store, rec, _, _ = self.desk()
                store.demo(name)
                rec.tick()
                before = store.state()
                after = self.desk()[0].state()
                for key in ("show", "shader", "values", "activeLayers"):
                    self.assertEqual(after[key], before[key], key)


class StartRulesTests(RecoveryCase):
    def saved_shows(self):
        store, rec, _, _ = self.desk()
        for name, hue in (("Friday", .2), ("Lobby", .4)):
            store.update({"hue": hue})
            store.project({"action": "save", "name": name})
        return store, rec

    def test_same_project_asked_for_keeps_the_newer_edits(self):
        store, rec = self.saved_shows()
        store.update({"hue": .9})
        rec.tick()
        store, _, _, restored = self.desk(project="Lobby")
        self.assertTrue(restored)
        self.assertEqual(store.state()["values"]["hue"], .9)

    def test_another_project_asked_for_wins_and_the_session_is_offered(self):
        store, rec = self.saved_shows()
        store.update({"hue": .9})
        rec.tick()
        store, rec, _, restored = self.desk(project="Friday")
        self.assertFalse(restored)
        self.assertEqual(store.state()["values"]["hue"], .2)
        self.assertEqual((rec.status()["offer"]["name"], rec.status()["offer"]["reason"]), ("Lobby", "other"))
        rec.tick()                                          # the new session does not overwrite the offer
        store, rec, _, _ = self.desk(project="Friday")
        self.assertEqual(rec.status()["offer"]["name"], "Lobby")
        rec.command({"action": "restore-offer"})
        self.assertEqual(store.state()["values"]["hue"], .9)
        self.assertIsNone(rec.status()["offer"])
        self.assertFalse((self.folder / "offer.json").exists())

    def test_a_session_without_edits_is_not_offered(self):
        _, rec = self.saved_shows()
        rec.tick()
        _, rec, _, _ = self.desk(project="Friday")
        self.assertIsNone(rec.status()["offer"])

    def test_offer_can_be_dropped(self):
        store, rec = self.saved_shows()
        store.update({"hue": .9})
        rec.tick()
        _, rec, _, _ = self.desk(project="Friday")
        rec.command({"action": "drop-offer"})
        self.assertIsNone(self.desk(project="Friday")[1].status()["offer"])
        with self.assertRaises(ValueError):
            rec.command({"action": "restore-offer"})

    def test_rig_restart_prefers_the_session_over_the_last_saved_show(self):
        store, rec = self.saved_shows()
        store.demo("neon_stage")                            # not a saved project: the rig still names "Lobby"
        rec.tick()
        store, _, _, restored = self.desk(project="Lobby", fallback=True)
        self.assertTrue(restored)
        self.assertEqual(store.state()["show"]["name"], store.demo("neon_stage")["show"]["name"])

    def test_a_show_that_brings_the_desk_down_is_not_restored_for_ever(self):
        store, rec, _, _ = self.desk()
        store.update({"hue": .77})
        rec.tick()
        for _ in range(MAX_ATTEMPTS):
            _, rec, _, restored = self.desk()               # each start dies before STABLE seconds
            self.assertTrue(restored)
        store, rec, _, restored = self.desk()
        self.assertFalse(restored)
        self.assertEqual(rec.status()["offer"]["reason"], "crash")
        self.assertNotEqual(store.state()["values"]["hue"], .77)
        self.assertEqual(self.stored("offer.json")["show"]["base"]["hue"], .77)

    def test_a_stable_or_clean_run_resets_the_count(self):
        store, rec, _, _ = self.desk()
        store.update({"hue": .5})
        rec.tick()
        for turn in range(MAX_ATTEMPTS * 2):
            _, rec, clock, restored = self.desk()
            self.assertTrue(restored)
            if turn % 2:
                clock.now += STABLE
                rec.tick()
            else:
                rec.close()
            self.assertFalse((self.folder / "boot.json").exists())

    def test_damaged_files_are_set_aside(self):
        good = {"format": 1, "show": {}, "shader": "neon"}
        for text in ("", "{", "[]", '{"format":2,"show":{}}', json.dumps(dict(good, show={"base": {"nope": 1}})),
                     json.dumps(dict(good, shader=3)), json.dumps(dict(good, overrides=[1])),
                     json.dumps(dict(good, position="x")), json.dumps(dict(good, layers=[{}])),
                     json.dumps({"format": 1, "show": {}})):
            with self.subTest(text):
                self.folder.mkdir(exist_ok=True)
                (self.folder / "session.json").write_text(text)
                store, _, _, restored = self.desk()
                self.assertFalse(restored)
                self.assertEqual(store.state()["show"]["name"], "Untitled")
                self.assertEqual((self.folder / "session.json.bad").read_text(), text)

    def test_unknown_scene_or_cue_is_ignored(self):
        self.folder.mkdir()
        (self.folder / "session.json").write_text(json.dumps(
            {"format": 1, "show": {}, "shader": "neon", "scene": "Gone", "cue": 7, "auto": {"on": True}}))
        store, _, _, restored = self.desk()
        self.assertTrue(restored)
        scene = store.state()["scene"]
        self.assertEqual((scene["current"], scene["cue"], scene["auto"]["on"]), (None, None, False))


class AutosaveTests(RecoveryCase):
    def test_writes_only_when_something_changed(self):
        store, rec, clock, _ = self.desk()
        self.assertTrue(rec.tick())
        for _ in range(5):
            clock.now += 60
            self.assertFalse(rec.tick())
        store.update({"hue": .4})
        self.assertTrue(rec.tick())
        store.transport({"action": "seek", "position": 4})
        self.assertTrue(rec.tick())

    def test_playing_refreshes_the_position_now_and_then(self):
        store, rec, clock, _ = self.desk()
        store.transport({"action": "play"})
        self.assertTrue(rec.tick())
        clock.now += 2
        self.assertFalse(rec.tick())
        clock.now += PLAYING_INTERVAL
        self.assertTrue(rec.tick())

    def test_a_full_disk_is_reported_and_retried(self):
        store, rec, _, _ = self.desk()
        real, rec._write = rec._write, lambda *a: (_ for _ in ()).throw(OSError(28, "No space left on device"))
        store.update({"hue": .4})
        self.assertFalse(rec.tick())
        self.assertEqual(store.state()["recovery"]["error"], "No space left on device")
        rec._write = real
        self.assertTrue(rec.tick())
        self.assertIsNone(store.state()["recovery"]["error"])
        self.assertEqual(self.stored()["show"]["base"]["hue"], .4)

    def test_a_failed_write_keeps_the_previous_file(self):
        store, rec, _, _ = self.desk()
        store.update({"hue": .4})
        rec.tick()
        original = os.replace
        recovery.os.replace = lambda *a: (_ for _ in ()).throw(OSError(5, "Input/output error"))
        try:
            store.update({"hue": .6})
            self.assertFalse(rec.tick())
        finally:
            recovery.os.replace = original
        self.assertEqual(self.stored()["show"]["base"]["hue"], .4)
        self.assertEqual(sorted(os.listdir(self.folder)), ["session.json"])

    def test_the_recovery_folder_is_not_a_project(self):
        store, rec, _, _ = self.desk()
        rec.tick()
        self.assertEqual(store.state()["projects"], [])

    def test_a_store_without_recovery_says_so(self):
        self.assertIsNone(Store().state()["recovery"])


class DeskProcessTests(unittest.TestCase):
    """The real desk: killed with SIGKILL (a power cut) and stopped with SIGTERM (the rig)."""

    def run_desk(self, data, *extra):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        process = subprocess.Popen(
            [sys.executable, str(Path(__file__).with_name("desk.py")), "--headless", "--no-auth", "--port", str(port),
             "--data", data, *extra], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.addCleanup(lambda: (process.poll() is None and process.kill(), process.wait()))
        url = "http://127.0.0.1:%d" % port
        for _ in range(200):
            try:
                urlopen(url + "/api/state", timeout=1).close()
                return process, url
            except OSError:
                time.sleep(.05)
        self.fail("the desk did not start")

    @staticmethod
    def call(url, path, payload=None):
        body = None if payload is None else json.dumps(payload).encode()
        with urlopen(Request(url + path, body, {"Content-Type": "application/json"}), timeout=5) as reply:
            return json.load(reply)

    def test_kill_and_terminate(self):
        with TemporaryDirectory() as data:
            process, url = self.run_desk(data)
            self.call(url, "/api/update", {"hue": .123, "text": "Before the cut"})
            stored = Path(data) / "recovery" / "session.json"
            deadline = time.time() + 8          # the file, not the "unsaved" of the state, which is told just before it
            while not (stored.exists() and "Before the cut" in stored.read_text()) and time.time() < deadline:
                time.sleep(.05)
            self.assertTrue(self.call(url, "/api/state")["recovery"]["unsaved"])
            process.kill()
            process.wait()
            process, url = self.run_desk(data)
            state = self.call(url, "/api/state")
            self.assertEqual((state["values"]["hue"], state["values"]["text"]), (.123, "Before the cut"))
            self.assertTrue(state["recovery"]["restored"]["unsaved"])
            self.call(url, "/api/update", {"hue": .456})     # stopped at once: the last write happens on the way out
            process.send_signal(signal.SIGTERM)
            process.wait(10)
            process, url = self.run_desk(data)
            self.assertEqual(self.call(url, "/api/state")["values"]["hue"], .456)
            self.assertIsNone(self.call(url, "/api/recovery", {"action": "keep"})["recovery"]["restored"])
            process.terminate()
            process.wait(10)
            process, url = self.run_desk(data, "--no-recovery")
            state = self.call(url, "/api/state")
            self.assertIsNone(state["recovery"])
            self.assertNotEqual(state["values"]["hue"], .456)


if __name__ == "__main__":
    unittest.main()
