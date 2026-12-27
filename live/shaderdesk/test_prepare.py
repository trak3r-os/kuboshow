"""Get the show ready: where the walk goes, that it changes nothing, and the pictures of scenes."""
import copy
import json
import os
import tempfile
import unittest
from types import SimpleNamespace

import prepare
import rutas
from show import Store

# What the desk works out for itself and may move while a walk runs.
LIVE = ("prepare", "scenePictures", "recovery", "health", "render", "performance", "preview", "tempo", "musical")


class Amiga:
    def __init__(self):
        self.cues = []

    def cue(self, cue):
        self.cues.append(cue)

    def feed(self, *args):
        self.cues.append(args)


class PrepareTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.data = tempfile.TemporaryDirectory()
        self.addCleanup(self.data.cleanup)
        self.store = Store(data=self.data.name, clock=lambda: self.now)
        self.store.amiga = Amiga()
        self.store.update({"hue": .2})
        self.scene(action="save", name="A")
        self.store.update({"hue": .7, "bloom": .5})
        self.scene(action="save", name="B", fade=2)
        self.store.set_amiga({"scenes": {"A": {"effect": "plasma"}, "B": {"effect": "copper"}}, "links": []})
        self.scene(action="launch", name="A")
        self.store.amiga.cues.clear()
        self.store.frame_watch.begin(0.0, None)        # there is a renderer

    def scene(self, **cmd):
        return self.store.scene(cmd)

    def command(self, action):
        return self.store.prepare_command({"action": action})

    def settled(self):
        state = self.store.state()
        return json.dumps({k: v for k, v in state.items() if k not in LIVE}, sort_keys=True, default=str)

    def walk(self, frames=10 ** 4, jpeg=b"picture", errors=()):
        """Play the renderer: 25 frames a second until the walk is over."""
        seen = []
        for frame in range(frames):
            self.now += .04
            job = self.store.walk_frame(self.now)
            if job is None:
                return seen
            seen.append(job)
            self.store.walk_drawn(job, errors if job["final"] else (), jpeg if job["picture"] else None)
        return seen

    def test_it_draws_every_scene_and_changes_nothing(self):
        self.scene(action="launch", name="B")
        self.now += 5
        self.scene(action="launch", name="A")
        self.now += 5
        self.store.transport({"action": "seek", "position": 3})
        self.scene(action="auto", on=True, interval=60)
        self.store.amiga.cues.clear()
        before = self.settled()
        saved = self.store.session()
        self.command("start")
        self.assertTrue(self.store.state()["prepare"]["running"])
        jobs = self.walk()
        self.assertEqual({job["snapshot"]["hue"] for job in jobs}, {.2, .7})
        self.assertIn("sceneTransition", next(job["snapshot"] for job in jobs if job["snapshot"]["hue"] == .7))
        self.assertTrue(all(not job["snapshot"]["blackout"] for job in jobs))
        self.assertEqual(self.store.amiga.cues, [])
        after = self.settled()
        state = json.loads(after)
        self.assertEqual((state["scene"]["current"], state["scene"]["auto"]["on"]), ("A", True))
        again = self.store.session()
        self.assertEqual(again[0], saved[0])
        self.assertEqual({k: v for k, v in again[1].items() if k != "auto"},
                         {k: v for k, v in saved[1].items() if k != "auto"})
        self.assertEqual(json.loads(before)["show"], state["show"])
        self.assertEqual(json.loads(before)["values"], state["values"])
        self.assertTrue(self.store.state()["prepare"]["ready"])

    def test_the_timeline_stands_still_and_goes_on_from_the_same_place(self):
        doc = self.store.state()["show"]
        self.store.configure(dict(doc, duration=60))
        self.store.transport({"action": "seek", "position": 3})
        self.store.transport({"action": "play"})
        self.now += 1
        self.command("start")
        self.assertFalse(self.store.state()["playing"])
        self.walk()
        state = self.store.state()
        self.assertTrue(state["playing"])
        self.assertAlmostEqual(state["position"], 4, delta=.1)

    def test_anything_done_by_hand_stops_it_and_wins(self):
        server = SimpleNamespace(store=self.store)
        self.command("start")
        self.walk(5)
        code, _ = rutas.ejecutar(rutas.RUTAS_POST["/api/preview"], server, {"enabled": False})
        self.assertEqual((code, self.store.walk is not None), (200, True))
        rutas.ejecutar(rutas.RUTAS_POST["/api/scene"], server, {"action": "launch", "name": "B"})
        self.assertIsNone(self.store.walk)
        self.assertIsNone(self.store.walk_frame(self.now))
        self.assertEqual(self.store.state()["scene"]["current"], "B")
        report = self.store.prepare_report()["report"]
        self.assertFalse(report["complete"])
        self.assertFalse(self.store.state()["prepare"]["ready"])

    def test_a_controller_stops_it_and_a_sensor_does_not(self):
        self.command("start")
        self.store.input({"source": "audio.bass", "value": 1})
        self.assertIsNotNone(self.store.walk)
        self.store.input({"source": "midi.cc.1.7", "value": 1})
        self.assertIsNone(self.store.walk)

    def test_triggers_wait(self):
        self.command("start")
        self.store._run_action({"type": "scene", "name": "B", "rule": "r"})
        self.assertEqual(self.store.state()["scene"]["current"], "A")
        self.assertEqual(self.store.amiga.cues, [])

    def test_a_broken_stop_is_reported_and_the_walk_goes_on(self):
        self.command("start")
        jobs = self.walk(errors=["shader x: it does not compile\nmore"])
        self.assertEqual(len({job["index"] for job in jobs}), 2)
        report = self.store.prepare_report()["report"]
        self.assertEqual(report["problems"], [{"kind": "error", "text": "shader x: it does not compile",
                                               "scenes": ["A", "B"], "where": []}])
        self.assertEqual(self.store.state()["scenePictures"], {})

    def test_slow_scenes_are_listed(self):
        self.command("start")
        while self.store.walk is not None:
            self.now += .2
            job = self.store.walk_frame(self.now)
            if job:
                self.store.walk_drawn(job)
        texts = [p["text"] for p in self.store.prepare_report()["report"]["problems"]]
        self.assertEqual(texts, ["Runs slowly: 5 frames per second (A).", "Runs slowly: 5 frames per second (B)."])

    def test_pictures_follow_the_look_not_the_name(self):
        self.command("start")
        self.walk()
        pictures = self.store.state()["scenePictures"]
        self.assertEqual(sorted(pictures), ["A", "B"])
        show_id, key = pictures["A"].split("?")[0].removeprefix("/media/scene/").removesuffix(".jpg").split("/")
        self.assertEqual(self.store.pictures.read(show_id, key), b"picture")
        self.assertIsNone(self.store.pictures.read("..", "x"))
        self.scene(action="rename", name="A", new_name="C")
        self.now += 2
        self.assertEqual(self.store.state()["scenePictures"]["C"], pictures["A"])
        self.store.update({"hue": .9})
        self.scene(action="save", name="C")
        self.now += 2
        self.assertEqual(sorted(self.store.state()["scenePictures"]), ["B"])

    def test_a_launched_scene_gets_the_monitor_picture_once_it_has_settled(self):
        reads = []
        preview = self.store.preview
        preview.set_enabled(True)
        version = [1]
        preview.status = lambda: {"enabled": True, "version": version[0], "error": None}
        preview.jpeg = lambda: reads.append(1) or b"monitor"
        self.scene(action="launch", name="B")

        def poll():
            self.now += 1
            for _ in range(30):
                self.store.frame_watch.end()
            version[0] += 3
            return self.store.state()["scenePictures"]

        for _ in range(8):
            urls = poll()
        self.assertEqual((sorted(urls), len(reads)), (["B"], 1))
        self.store.update({"hue": .1})          # changed by hand: not the picture of the scene any more
        self.scene(action="launch", name="A")
        self.store.update({"hue": .95})
        for _ in range(8):
            poll()
        self.assertEqual(len(reads), 1)

    def test_after_a_restart_it_says_to_do_it_again(self):
        self.store.project({"action": "save", "name": "Gig"})
        self.command("start")
        self.walk()
        store = Store(data=self.data.name, clock=lambda: self.now)
        store.project({"action": "load", "name": "Gig"})
        status = store.state()["prepare"]
        self.assertEqual((status["again"], status["ready"], status["running"]), (True, False, False))
        self.assertTrue(store.prepare_report()["report"]["complete"])
        self.assertFalse(store.prepare_command({"action": "dismiss"})["prepare"]["again"])
        self.assertEqual(sorted(store.state()["projects"]), ["Gig"])

    def test_a_desk_without_a_renderer_says_so(self):
        store = Store(clock=lambda: self.now)
        self.assertFalse(store.state()["prepare"]["available"])
        with self.assertRaisesRegex(ValueError, "draws no picture"):
            store.prepare_command({"action": "start"})


    def test_a_launch_takes_nothing_of_the_old_scene_with_it(self):
        # The timeline launches after the LFOs of that frame have been worked out: without this the first
        # frame of B carries A's effect too, a program of its own that no walk would have built.
        for scene, param in zip(self.store._doc["scenes"], ("swirl", "mirror")):
            scene["bindings"] = [{"source": "clock.bpm", "param": param, "low": .5, "high": 1.0}]
        self.store.tempo({"action": "configure", "tempo": dict(self.store._doc["tempo"], enabled=True)})
        self.scene(action="launch", name="A")
        self.now += .1
        self.assertGreater(self.store.snapshot()["swirl"], 0)
        self.scene(action="launch", name="B")
        picture = self.store._picture_of(0.0)
        self.assertEqual(picture.get("swirl", 0), 0)
        self.assertGreater(picture["mirror"], 0)

class PlanTest(unittest.TestCase):
    def doc(self, **extra):
        store = Store()
        for name, hue in (("A", .1), ("B", .2), ("C", .3)):
            store.update({"hue": hue})
            store.scene({"action": "save", "name": name})
        store.scene({"action": "set_cues", "cues": ["B", "A", "B"]})
        doc = copy.deepcopy(store._doc)
        doc.update(extra)
        return doc

    CURRENT = {"base": {}, "shader": "neon", "layers": None, "position": 0.0}

    def test_cue_order_then_the_rest(self):
        self.assertEqual([s["scene"] for s in prepare.plan(self.doc(), self.CURRENT)], ["B", "A", "C"])

    def test_timed_pictures_bound_effects_and_trigger_shaders_add_what_they_need(self):
        doc = self.doc(outputs=[{"zones": [{"name": "Left", "mode": "scene", "enabled": True, "acts": [
            {"content": "shader", "media": "plasma_clasico", "start": 10, "end": 20},
            {"content": "shader", "media": "plasma_clasico", "start": 30, "end": 40},
            {"content": "base", "media": "", "start": 50, "end": 60}]}]}],
            bindings=[{"source": "audio.bass", "param": "glitch", "low": 0, "high": .8}],
            triggers=[{"action": {"type": "shader", "id": "starfield_warp"}}])
        stops = prepare.plan(doc, self.CURRENT)
        self.assertEqual([s["label"] for s in stops], ["B", "A", "C", "Timed picture at 0:15",
                                                       "Trigger shader starfield_warp"])
        self.assertEqual(stops[0]["peaks"], [{"glitch": .8}, {"glitch": 0.0}])
        self.assertEqual((stops[3]["position"], stops[4]["shader"]), (15, "starfield_warp"))

    def test_a_show_without_scenes_walks_the_picture_on_the_wall(self):
        doc = self.doc(scenes=[], cues=[])
        self.assertEqual([s["label"] for s in prepare.plan(doc, self.CURRENT)], ["The picture on the wall"])


class PeaksTest(unittest.TestCase):
    def test_layer_effects_bound_to_an_input_are_drawn_on_and_off(self):
        scene = {"bindings": [{"param": "layers.cl1.swirl", "low": 0, "high": .5},
                              {"param": "layers.cl1.kaleidoscope", "low": .3, "high": 1},
                              {"param": "layers.cl1.posY", "low": -1, "high": 1}]}
        self.assertEqual(prepare._peaks({}, scene, {}), [
            {"layers.cl1.swirl": .5, "layers.cl1.kaleidoscope": 1},
            {"layers.cl1.swirl": 0.0, "layers.cl1.kaleidoscope": 1}])


class FilesTest(unittest.TestCase):
    def test_missing_files_and_inputs_name_their_scenes(self):
        store = Store()
        store.update({"deckA": "live", "clip": "nope.mp4"})
        store.scene({"action": "save", "name": "Clip"})
        store.update({"deckA": "texture", "image": "upload_gone_00000000", "clip": ""})
        store.scene({"action": "save", "name": "Picture"})
        store.update({"deckA": "neon", "image": "circuitos"})
        store.set_shader("user_gone")
        store.scene({"action": "save", "name": "Effect"})
        doc = store._doc
        doc["bindings"] = [{"source": "midi.cc.1.1", "param": "hue", "low": 0, "high": 1}]
        found = prepare.check_files(doc, None, {"midi": {"enabled": False}}).list()
        self.assertEqual([(p["kind"], p["scenes"]) for p in found],
                         [("missing", ["Clip"]), ("missing", ["Picture"]), ("missing", ["Effect"]), ("input", [])])
        self.assertIn("MIDI is off", found[-1]["text"])


if __name__ == "__main__":
    unittest.main()
