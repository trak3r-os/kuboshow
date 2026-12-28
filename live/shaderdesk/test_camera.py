"""The camera of the desk without a camera: devices from a made-up sysfs, frames from a fake ffmpeg, and no GPU.
Run: python3 -m unittest -q test_camera   (in live/shaderdesk)."""
import io
import json
import os
import subprocess
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

import camera
import camera_devices
import camera_glsl
import catalog
import instant
import prepare
import rutas
from camera import AUTO, NONE, PRACTICE, CameraDesk
from camera_devices import MJPEG, YUYV
from camera_feed import Feed
from camera_motion import MotionTracker
from model import checked, source_ok
from show import Store

GREEN, SKIN = (30, 170, 60), (214, 160, 120)


class Clock:
    now = 100.0

    def __call__(self):
        return self.now


class Sysfs:
    """/sys/class/video4linux with what a test plugs into it."""

    def __init__(self, test):
        self.root = test.enterContext(tempfile.TemporaryDirectory())
        self.path = os.path.join(self.root, "class")
        os.makedirs(self.path)

    def plug(self, node, name, vendor=None, product="0001", serial="", port="1-1", index=0):
        folder = os.path.join(self.path, "video%d" % node)
        os.makedirs(folder)
        self._write(folder, name=name, index=index)
        if vendor:
            usb = os.path.join(self.root, "devices", port)
            os.makedirs(os.path.join(usb, "interface"), exist_ok=True)
            self._write(usb, idVendor=vendor, idProduct=product, serial=serial, product=name)
            os.symlink(os.path.join(usb, "interface"), os.path.join(folder, "device"))

    def unplug(self, node):
        folder = os.path.join(self.path, "video%d" % node)
        for name in os.listdir(folder):
            os.unlink(os.path.join(folder, name))
        os.rmdir(folder)

    @staticmethod
    def _write(folder, **files):
        for name, value in files.items():
            with open(os.path.join(folder, name), "w") as file:
                file.write("%s\n" % value)


class FakeFeed:
    made = []

    def __init__(self, source, mode, file=False):
        self.source, self.mode, self.file = source, mode, file
        self.width, self.height = 32, 18
        self.number, self.error, self.fps, self.age, self.running, self.closed = 1, None, 25.0, 0.0, True, False
        self.data = bytes([120]) * (32 * 18 * 3 // 2)
        FakeFeed.made.append(self)

    def newest(self, after=0):
        return (self.number, self.data) if self.number > after else None

    def close(self):
        self.closed = True


class DevicesTest(unittest.TestCase):
    def setUp(self):
        self.sysfs = Sysfs(self)

    def list(self):
        return camera_devices.listing(self.sysfs.path)

    def test_webcams_and_capture_sticks_are_told_apart(self):
        self.sysfs.plug(0, "USB Video", "534d", "2109", port="1-1")
        self.sysfs.plug(1, "USB Video", "534d", "2109", port="1-1", index=1)        # its metadata
        self.sysfs.plug(2, "HD Webcam C270", "046d", "0825", serial="AB12", port="1-2")
        self.sysfs.plug(10, "bcm2835-codec-decode")
        self.assertEqual(self.list(), [
            {"id": "534d:2109", "node": "video0", "name": "HDMI input", "kind": "hdmi"},
            {"id": "046d:0825:AB12", "node": "video2", "name": "HD Webcam C270", "kind": "usb"}])

    def test_two_equal_cameras_are_told_apart_by_their_port(self):
        self.sysfs.plug(0, "Cam", "046d", port="1-1")
        self.sysfs.plug(2, "Cam", "046d", port="1-2")
        self.assertEqual([device["id"] for device in self.list()], ["046d:0001@1-1", "046d:0001@1-2"])

    def test_no_sysfs_is_no_camera(self):
        self.assertEqual(camera_devices.listing("/does/not/exist"), [])

    def test_the_mode_is_light_and_fluid(self):
        choose = camera_devices.choose_mode
        self.assertEqual(choose([]), (MJPEG, 640, 480, 30.0))
        webcam = [(YUYV, 640, 480, 30.0), (YUYV, 1280, 720, 10.0), (MJPEG, 640, 480, 30.0), (MJPEG, 848, 480, 30.0),
                  (MJPEG, 1280, 720, 30.0), (MJPEG, 1920, 1080, 30.0)]
        self.assertEqual(choose(webcam, wide=True), (MJPEG, 848, 480, 30.0))
        self.assertEqual(choose(webcam, 720, wide=True), (MJPEG, 1280, 720, 30.0))
        stick = [(MJPEG, 1920, 1080, 30.0), (MJPEG, 1280, 720, 60.0), (MJPEG, 1280, 720, 25.0), (MJPEG, 720, 480, 25.0), (MJPEG, 640, 480, 25.0)]
        self.assertEqual(choose(stick, rate=25), (MJPEG, 640, 480, 25.0))
        self.assertEqual(choose([(YUYV, 640, 480, 30.0)]), (YUYV, 640, 480, 30.0))


class DeskTest(unittest.TestCase):
    def setUp(self):
        self.sysfs, self.clock, self.held = Sysfs(self), Clock(), []
        self.folder = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ))
        os.environ.pop(camera.FILE_ENV, None)
        FakeFeed.made = []
        self.desk = self.make()

    def make(self):
        def hold(path, held):
            self.held.append((path, held))
            return True
        desk = CameraDesk(self.folder, sysfs=self.sysfs.path, clock=self.clock, feed=FakeFeed, modes=lambda path: [], hold_light=hold)
        desk.start = lambda: None           # no watcher thread: the tests scan
        desk.picture_wait = 0
        self.addCleanup(desk.close)
        return desk

    def plug_both(self):
        self.sysfs.plug(0, "USB Video", "534d", "2109", port="1-1")
        self.sysfs.plug(2, "Webcam", "046d", port="1-2")
        self.desk.scan()

    def paint(self, color, at=lambda x, y: True, other=SKIN):
        """What the browser's view of the picture holds: rows from the bottom."""
        width, height = 80, 60
        data = b"".join(bytes((*(color if at(x / width, 1 - y / height) else other), 255)) for y in range(height) for x in range(width))
        self.desk.show("picture", width, height, data)

    def test_automatic_takes_a_webcam_before_the_hdmi_input_and_falls_back(self):
        self.assertIsNone(self.desk.device())
        self.plug_both()
        self.assertEqual(self.desk.device()["kind"], "usb")
        self.sysfs.unplug(2)
        self.desk.scan()
        self.assertEqual(self.desk.device()["kind"], "hdmi")
        self.assertTrue(self.desk.summary()["present"])

    def test_a_camera_can_be_taken_away_and_come_back(self):
        self.plug_both()
        self.desk.command({"action": "select", "id": "046d:0001"})
        feed = self.desk.frame()[0]
        self.sysfs.unplug(2)
        self.desk.scan()
        self.assertTrue(feed.closed)
        self.assertIsNone(self.desk.device())           # the other one is not taken by surprise
        self.assertIsNone(self.desk.frame())
        self.assertFalse(self.desk.summary()["present"])
        self.sysfs.plug(4, "Webcam", "046d", port="1-2")            # another node: the same camera
        self.desk.scan()
        self.assertEqual(self.desk.device()["node"], "video4")
        self.assertIsNot(self.desk.frame()[0], feed)

    def test_no_camera_lets_go_of_the_device_and_practice_needs_none(self):
        self.plug_both()
        self.assertEqual(self.desk.command({"action": "select", "id": NONE})["using"], None)
        self.assertIsNone(self.desk.frame())
        status = self.desk.command({"action": "select", "id": PRACTICE})
        self.assertEqual((status["using"]["id"], status["live"], status["settings"]["key"]), (PRACTICE, True, "color"))
        self.assertEqual(FakeFeed.made, [])
        with self.assertRaises(ValueError):
            self.desk.command({"action": "select", "id": "dead:beef"})

    def test_the_wall_and_the_hdmi_video_share_one_process(self):
        self.sysfs.plug(0, "USB Video", "534d", "2109")
        self.desk.scan()
        camera_feed, number, data = self.desk.frame()
        raw_feed, _, _ = self.desk.raw("video0")
        self.assertIs(camera_feed, raw_feed)
        self.assertEqual((number, len(data), len(FakeFeed.made)), (1, 32 * 18 * 3 // 2, 1))
        self.assertIsNone(self.desk.frame(after=1)[2])              # nothing newer
        self.assertIsNone(self.desk.raw("video7"))

    def test_settings_belong_to_each_device_and_survive_a_restart(self):
        self.plug_both()
        self.desk.command({"action": "set", "values": {"brightness": .2, "turn": 90}})
        self.desk.command({"action": "select", "id": "534d:2109"})
        self.assertEqual(self.desk.settings()["brightness"], 0.0)
        self.assertFalse(self.desk.settings()["mirror"])            # nobody looks at an HDMI input as at a mirror
        again = self.make()
        again.scan()
        self.assertEqual(again.device()["id"], "534d:2109")
        again.command({"action": "select", "id": AUTO})
        self.assertEqual((again.settings()["brightness"], again.settings()["turn"], again.settings()["mirror"]), (.2, 90, True))
        again.command({"action": "reset"})
        self.assertEqual(again.settings()["brightness"], 0.0)

    def test_a_broken_file_is_no_reason_not_to_start(self):
        with open(os.path.join(self.folder, "camera.json"), "w") as file:
            file.write("{nonsense")
        self.assertIsNone(self.make().device())

    def test_nonsense_is_refused(self):
        self.plug_both()
        for bad in ({"brightness": 9}, {"key": "magic"}, {"turn": 45}, {"crop": [0, 0]}, {"color": [0, 0, 7]}, {"mirror": 1},
                    {"tolerance": float("nan")}, {"tolerance": True}, {"what": 1}, None):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.desk.command({"action": "set", "values": bad})
        for bad in ({}, None, {"action": "fly"}, {"action": "pick", "x": 2, "y": 0}, {"action": "learn", "seconds": 99},
                    {"action": "light", "held": 1}, {"action": "select", "id": "../etc"}):
            with self.subTest(bad), self.assertRaises(ValueError):
                self.desk.command(bad)

    def test_the_cloth_is_found_behind_the_person(self):
        self.plug_both()
        with self.assertRaisesRegex(ValueError, "no picture"):
            self.desk.command({"action": "green"})
        self.paint(GREEN, lambda x, y: abs(x - .5) > .2)            # somebody who fills the middle
        found = self.desk.command({"action": "green"})["settings"]
        self.assertEqual(found["key"], "color")
        for value, wanted in zip(found["color"], GREEN):
            self.assertAlmostEqual(value, wanted / 255, delta=.01)
        self.paint(SKIN)
        with self.assertRaisesRegex(ValueError, "Tap its colour"):
            self.desk.command({"action": "green"})

    def test_a_tap_picks_the_colour_the_camera_sees_whatever_the_brightness(self):
        self.plug_both()
        self.desk.command({"action": "set", "values": {"brightness": .1, "contrast": 1.25, "saturation": .5}})
        raw = [value / 255 for value in GREEN]
        c = [(value - .5) * 1.25 + .5 + .1 for value in raw]
        luma = .299 * c[0] + .587 * c[1] + .114 * c[2]
        self.paint(tuple(round((luma + (value - luma) * .5) * 255) for value in c), lambda x, y: y < .5)
        picked = self.desk.command({"action": "pick", "x": .5, "y": .2})["settings"]["color"]
        for value, wanted in zip(picked, raw):
            self.assertAlmostEqual(value, wanted, delta=.02)

    def test_a_colour_is_looked_for_in_a_new_picture(self):
        self.plug_both()
        self.paint(SKIN)                    # what somebody saw a while ago
        self.desk.picture_wait = 3

        def renderer():
            while "picture" not in self.desk.views():
                time.sleep(.01)
            self.paint(GREEN)
        thread = threading.Thread(target=renderer)
        thread.start()
        self.assertEqual(self.desk.command({"action": "green"})["settings"]["key"], "color")
        thread.join()

    def test_the_background_is_learnt_after_the_countdown_and_kept(self):
        self.plug_both()
        self.assertEqual(self.desk.command({"action": "learn", "seconds": 5})["learning"], {"phase": "wait", "remaining": 5.0})
        self.clock.now += 5.1
        self.assertEqual(self.desk.learning(), "collect")
        self.desk.learnt(4, 2, bytes(range(32)))
        status = self.desk.status()
        self.assertEqual((status["learning"], status["plate"], status["settings"]["key"]), (None, True, "background"))
        path = os.path.join(self.folder, "camera-046d_0001.png")
        for _ in range(100):
            if os.path.exists(path):
                break
            time.sleep(.02)
        again = self.make()
        again.scan()
        self.assertEqual(again.plate(), (4, 2, bytes(range(32))))
        again.command({"action": "forget"})
        self.assertFalse(os.path.exists(path))
        self.assertEqual((again.plate(), again.settings()["key"]), (None, "none"))

    def test_moving_the_picture_forgets_the_background_but_its_colours_do_not(self):
        self.plug_both()
        self.desk.learnt(4, 2, bytes(32))
        self.desk.command({"action": "set", "values": {"brightness": .1, "mirror": True}})      # it was mirrored already
        self.assertIsNotNone(self.desk.plate())
        self.desk.command({"action": "set", "values": {"crop": [.1, 0, 0, 0]}})
        self.assertIsNone(self.desk.plate())

    def test_the_light_is_held_again_when_the_camera_comes_back(self):
        self.plug_both()
        self.desk.command({"action": "light", "held": True})
        self.assertEqual(self.held, [("/dev/video2", True)])
        self.sysfs.unplug(2)
        self.desk.scan()
        self.sysfs.plug(2, "Webcam", "046d", port="1-2")
        self.desk.scan()
        self.desk.frame()
        self.desk.scan()
        self.assertEqual(len(self.held), 1)             # its automatic light has not settled yet
        FakeFeed.made[-1].number = 61
        self.desk.scan()
        self.assertEqual(len(self.held), 2)
        self.desk.command({"action": "reset"})
        self.assertEqual(self.held[-1], ("/dev/video2", False))

    def test_views_are_drawn_only_while_somebody_looks(self):
        self.assertEqual(self.desk.views(), [])
        self.assertIsNone(self.desk.look("cut"))
        self.assertEqual(self.desk.views(), ["cut"])
        self.desk.show("cut", 16, 16, bytes(1024))
        self.assertEqual(self.desk.look("cut")[:2], b"\xff\xd8")
        self.clock.now += 10
        self.assertEqual(self.desk.views(), [])
        with self.assertRaises(ValueError):
            self.desk.look("x-ray")

    def test_movement_is_measured_once_per_frame_and_mirrored_like_the_picture(self):
        self.plug_both()
        feed = self.desk.frame()[0]
        for n in range(2, 8):                   # something flickers at the top left of the frame
            self.clock.now += .1
            feed.number, luma = n, bytearray(feed.data)
            for row in range(5):
                luma[row * 32:row * 32 + 8] = bytes([40 if n % 2 else 220]) * 8
            feed.data = bytes(luma)
            self.desk.frame(n - 1)
        amount, x, y = self.desk.movement
        self.assertGreater(amount, .02)
        self.assertGreater(x, .6)
        self.assertGreater(y, .6)

    def test_an_export_never_takes_the_camera_from_the_wall(self):
        self.plug_both()
        self.desk.disable()
        self.assertIsNone(self.desk.frame())
        self.assertIsNone(self.desk.raw("video0"))
        self.assertEqual(FakeFeed.made, [])


class FakeProcess:
    """ffmpeg that sends `frames` and ends, or stays silent until it is killed."""

    def __init__(self, data, said=b"", hang=False):
        self.stdout, self.stderr = io.BytesIO(data), io.BytesIO(said)
        self._dead = threading.Event()
        if hang:
            self.stdout = self
        else:
            self._dead.set()

    def read(self, _):
        self._dead.wait()
        return b""

    def close(self):
        pass

    def poll(self):
        return 0 if self._dead.is_set() else None

    def kill(self):
        self._dead.set()

    def wait(self, timeout=None):
        if not self._dead.wait(timeout):
            raise subprocess.TimeoutExpired("ffmpeg", timeout)


class FeedTest(unittest.TestCase):
    MODE = (MJPEG, 32, 16, 25.0)
    SIZE = 32 * 16 * 3 // 2

    def feed(self, *processes, mode=MODE, **options):
        self.commands, waiting = [], list(processes)

        def popen(command, **_):
            self.commands.append(command)
            if not waiting:
                return FakeProcess(b"", hang=True)
            process = waiting.pop(0)
            if isinstance(process, Exception):
                raise process
            return process
        feed = Feed("/dev/video9", mode, popen=popen, **options)
        self.addCleanup(feed.close)
        return feed

    def wait(self, condition):
        for _ in range(250):
            if condition():
                return
            time.sleep(.02)
        self.fail("nothing happened")

    def test_the_newest_frame_wins_and_the_device_is_asked_for_its_mode(self):
        feed = self.feed(FakeProcess(bytes([1]) * self.SIZE + bytes([2]) * self.SIZE))
        self.assertIsNone(feed.newest())
        self.wait(lambda: feed.number == 2)
        self.assertEqual(feed.newest(1), (2, bytes([2]) * self.SIZE))
        self.assertIsNone(feed.newest(2))
        command = " ".join(self.commands[0])
        for part in ("-f v4l2 -input_format mjpeg -video_size 32x16 -framerate 25 -i /dev/video9", "yuv420p"):
            self.assertIn(part, command)

    def test_it_starts_again_when_the_camera_stops_and_says_why_meanwhile(self):
        feed = self.feed(FakeProcess(b"", b"/dev/video9: Device or resource busy"), FakeProcess(bytes(self.SIZE)))
        feed.newest()
        self.wait(lambda: feed.error)
        self.assertEqual(feed.error, "Another program is using the camera.")
        self.wait(lambda: feed.newest() is not None)
        self.assertGreaterEqual(len(self.commands), 2)

    def test_without_ffmpeg_it_says_so(self):
        feed = self.feed(OSError("no ffmpeg"))
        feed.newest()
        self.wait(lambda: feed.error)
        self.assertIn("ffmpeg", feed.error)

    def test_a_silent_camera_does_not_hold_the_desk_when_it_closes(self):
        feed = self.feed(FakeProcess(b"", hang=True))
        feed.newest()
        self.wait(lambda: self.commands)
        started = time.monotonic()
        feed.close()
        self.assertLess(time.monotonic() - started, 2)
        self.assertFalse(feed.running)


class MotionTest(unittest.TestCase):
    def test_noise_and_a_light_switched_on_are_not_movement(self):
        tracker = MotionTracker()
        for n, level in enumerate((100, 103, 100, 160, 163)):
            tracker.update(bytes([level]) * (64 * 36), 64, 36, n / 10, channels=1)
        self.assertEqual(tracker.smoothed, 0.0)


class CatalogueTest(unittest.TestCase):
    def test_a_shader_says_which_parts_of_the_camera_it_wants(self):
        self.assertEqual([catalog.parsear_canal(text)["nombre"] for text in ("camera", "camera:flow", "video:camera")],
                         ["picture", "flow", "picture"])
        with self.assertRaises(ValueError):
            catalog.parsear_canal("camera:smell")
        self.assertIn("video:camera", catalog.opciones_canal())
        code = camera_glsl.helpers({"picture": 0, "flow": 2})
        self.assertIn("vec4 camera(vec2 uv)", code)
        self.assertIn("iChannel2", code)
        self.assertNotIn("cameraPast(", code)

    def test_every_camera_shader_runs_and_every_look_exists(self):
        folder = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shaders")
        entries = {entry["id"]: entry for entry in catalog.scan(folder) if entry["id"].startswith("cam_")}
        for ident, entry in entries.items():
            with self.subTest(ident):
                self.assertEqual(entry["problems"], [])
                self.assertIn("camera", entry["channel_types"])
                self.assertTrue(catalog.runnable(entry))
        looks = [look for look in instant.LOOKS if look["mood"] == instant.CAMERA[0]]
        self.assertTrue(looks)
        self.assertLessEqual({look["shader"] for look in looks}, set(entries))
        with open(os.path.join(folder, "unmeasured.json")) as file:
            listed = json.load(file)["shaders"]
        self.assertLessEqual(set(entries), set(listed))


class ShowTest(unittest.TestCase):
    def setUp(self):
        before = camera._current
        self.addCleanup(lambda: setattr(camera, "_current", before))
        camera._current = None
        self.desk = camera.install(CameraDesk(sysfs="/does/not/exist", feed=FakeFeed))
        self.desk.start = lambda: None

    def test_the_state_says_whether_there_is_a_camera(self):
        store = Store()
        self.assertEqual(store.state()["camera"], {"present": False, "name": None, "kind": None})
        self.desk.command({"action": "select", "id": PRACTICE})
        self.assertTrue(store.state()["camera"]["present"])

    def test_the_autopilot_uses_camera_looks_only_when_asked(self):
        store = Store()
        self.assertFalse([look for _ in range(60) for look in [store._player.random_look()] if instant.uses_camera(look)])
        store.play({"action": "autopilot", "on": True, "mood": "camera"})
        self.assertTrue(instant.uses_camera(store.state()["play"]["look"]))

    def test_the_parameters_of_the_camera(self):
        self.assertEqual(checked("video", "camera"), "camera")
        self.assertEqual(checked("video", "captura0"), "captura0")
        self.assertEqual(checked("cam_zoom", 2), 2)
        for source in ("camera.motion", "camera.x", "camera.y"):
            self.assertTrue(source_ok(source))

    def test_prepare_says_that_the_camera_is_missing(self):
        store = Store()
        for use in ({"shader": "cam_plain"}, {"deckB": "live", "video": "camera", "mix": 1.0}):
            with self.subTest(use):
                shader, values = use.get("shader"), {k: v for k, v in use.items() if k != "shader"}
                if shader:
                    store.set_shader(shader)
                store.update(values)
                store.scene({"action": "save", "name": "Me", "fade": 0})
                self.desk.command({"action": "select", "id": NONE})
                texts = [item["text"] for item in prepare.check_files(store.state()["show"], None).list()]
                self.assertTrue([text for text in texts if "camera" in text], texts)
                self.desk.command({"action": "select", "id": PRACTICE})
                texts = [item["text"] for item in prepare.check_files(store.state()["show"], None).list()]
                self.assertFalse([text for text in texts if "camera" in text], texts)
                store = Store()

    def test_the_route_only_takes_commands_of_the_camera(self):
        self.assertIn("/api/camera", rutas.RUTAS_POST)
        status = rutas.camera_command(None, {"action": "select", "id": PRACTICE})
        self.assertEqual(status["using"]["id"], PRACTICE)


if __name__ == "__main__":
    unittest.main()
