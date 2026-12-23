import collections
import io
import json
import os
import subprocess
import tempfile
import time
import unittest
import unittest.mock

import health
from health import Health, classify
from show import Store

Usage = collections.namedtuple("Usage", "total used free")


def levels(readings, previous=None):
    return {item["id"]: item["level"] for item in classify(readings, previous)["items"]}


class Limits(unittest.TestCase):
    def check(self, key, ident, cases):
        for value, expected in cases:
            with self.subTest(key=key, value=value):
                self.assertEqual(levels({key: value})[ident], expected)

    def test_numeric_limits(self):
        self.check("temp", "temp", [(69.9, "ok"), (70, "warn"), (79.9, "warn"), (80, "bad")])
        self.check("disk", "disk", [(1e9, "ok"), (999e6, "warn"), (200e6, "warn"), (199e6, "bad")])
        self.check("recordings", "recordings", [(2e9, "ok"), (1e8, "bad")])
        self.check("memory", "memory", [(120 << 20, "ok"), ((120 << 20) - 1, "warn"), ((60 << 20) - 1, "bad")])
        self.check("fps", "fps", [(25, "ok"), (22.5, "ok"), (22.4, "warn"), (15, "warn"), (14.9, "bad")])

    def test_throttle_flags(self):
        cases = [(0, "ok", "ok"), (0x1, "bad", "ok"), (0x2, "ok", "bad"), (0x4, "ok", "bad"), (0x8, "ok", "warn"),
                 (0x10000, "warn", "ok"), (0x20000, "ok", "warn"), (0x40000, "ok", "warn"), (0x80000, "ok", "warn"),
                 (0x50005, "bad", "bad")]
        for flags, power, speed in cases:
            with self.subTest(flags=hex(flags)):
                got = levels({"throttled": flags})
                self.assertEqual((got["power"], got["speed"]), (power, speed))
        past = classify({"throttled": 0x50000})
        self.assertTrue(all("earlier" in item["hint"] for item in past["items"]))

    def test_inputs(self):
        self.assertEqual(levels({"hub": True, "audio": True}), {"hub": "ok", "audio": "ok"})
        self.assertEqual(levels({"hub": False, "audio": False}), {"hub": "bad", "audio": "warn"})

    def test_overall_level_hints_and_missing_readings(self):
        self.assertEqual(classify({}), {"level": "ok", "items": []})
        result = classify({"temp": 50, "disk": 5e8, "hub": False})
        self.assertEqual(result["level"], "bad")
        for item in result["items"]:
            self.assertEqual(set(item), {"id", "level", "label", "value", "hint"})
            self.assertEqual(bool(item["hint"]), item["level"] != "ok")

    def test_hysteresis(self):
        def walk(key, values):
            previous, seen = {}, []
            for value in values:
                previous = levels({key: value}, previous)
                seen.append(previous[key])
            return seen

        self.assertEqual(walk("temp", [70, 69, 68.5, 68, 69]), ["warn", "warn", "warn", "ok", "ok"])
        self.assertEqual(walk("temp", [81, 79, 78, 69, 67]), ["bad", "bad", "warn", "warn", "ok"])
        self.assertEqual(walk("disk", [9.9e8, 1.05e9, 1.1e9]), ["warn", "warn", "ok"])
        self.assertEqual(walk("memory", [50 << 20, 65 << 20, 70 << 20, 125 << 20, 130 << 20]),
                         ["bad", "bad", "warn", "warn", "ok"])
        self.assertEqual(walk("fps", [22, 23, 24, 23]), ["warn", "warn", "ok", "ok"])


class Hub:
    def __init__(self, enabled=True, running=True, audio=True, pid=1):
        self.enabled, self.running, self.audio, self.pid = enabled, running, audio, pid

    def status(self):
        return {"enabled": self.enabled, "running": self.running, "pid": self.pid if self.running else None,
                "config": {"audio": {"enabled": self.audio}}}


class Signals:
    fps, age = None, None

    def health_signals(self):
        return self.fps, self.age


class Sampling(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.now = 100.0
        self.calls = 0

    def write(self, name, text):
        path = os.path.join(self.dir.name, name)
        with open(path, "w") as handle:
            handle.write(text)
        return path

    def make(self, run=None, **kwargs):
        missing = os.path.join(self.dir.name, "missing")
        options = dict(thermal=missing, throttled=missing, meminfo=missing, clock=lambda: self.now,
                       run=run or self.no_vcgencmd)
        options.update(kwargs)
        return Health(**options)

    def no_vcgencmd(self, *args, **kwargs):
        self.calls += 1
        raise FileNotFoundError("vcgencmd")

    def test_a_machine_with_none_of_the_readings(self):
        self.assertEqual(self.make().sample(), {"level": "ok", "items": []})

    def test_files(self):
        sampler = self.make(thermal=self.write("temp", "71234\n"), throttled=self.write("flags", "50000\n"),
                            meminfo=self.write("mem", "MemTotal: 900000 kB\nMemAvailable:    307200 kB\n"),
                            data=self.dir.name, recordings=self.dir.name,
                            disk_usage=lambda _: Usage(0, 0, 32e9))
        self.assertEqual(sampler.read(), {"temp": 71.234, "throttled": 0x50000, "disk": 32e9, "memory": 300 << 20})
        self.assertEqual(self.calls, 0)          # sysfs is there: vcgencmd is not needed

    def test_garbage_and_unreadable_disks_are_left_out(self):
        def broken(_):
            raise OSError("gone")

        sampler = self.make(thermal=self.write("temp", "hot"), throttled=self.write("flags", ""),
                            meminfo=self.write("mem", "MemAvailable:\n"), data=self.dir.name, disk_usage=broken)
        self.assertEqual(sampler.read(), {})

    @unittest.skipUnless(os.path.isdir("/dev/shm"), "needs a second filesystem")
    def test_recordings_on_another_filesystem(self):
        if os.stat("/dev/shm").st_dev == os.stat(self.dir.name).st_dev:
            self.skipTest("same filesystem")
        sampler = self.make(data=self.dir.name, recordings="/dev/shm")
        self.assertEqual(set(sampler.read()), {"disk", "recordings"})

    def test_missing_vcgencmd_is_tried_once(self):
        sampler = self.make()
        for _ in range(3):
            self.assertNotIn("throttled", sampler.read())
        self.assertEqual(self.calls, 1)

    def test_slow_or_failing_vcgencmd_is_retried(self):
        answers = [subprocess.TimeoutExpired("vcgencmd", 2), PermissionError(),
                   subprocess.CompletedProcess([], 1, "VCHI initialization failed\n"),
                   subprocess.CompletedProcess([], 0, "throttled=0x50005\n")]

        def run(command, **kwargs):
            self.assertEqual(kwargs["timeout"], 2)
            answer = answers.pop(0)
            if isinstance(answer, Exception):
                raise answer
            return answer

        sampler = self.make(run=run)
        self.assertEqual([sampler.read().get("throttled") for _ in range(4)], [None, None, None, 0x50005])

    def test_a_short_under_voltage_stays_lit_for_a_few_samples(self):
        path = self.write("flags", "10001")
        sampler = self.make(throttled=path)
        sampler.read()
        self.write("flags", "10000")
        self.assertEqual([sampler.read()["throttled"] & 1 for _ in range(3)], [1, 1, 0])

    def test_fps_only_counts_when_sustained(self):
        signals = Signals()
        sampler = self.make(store=signals, fps_target=25)
        for fps, expected in [(10, None), (25, 25), (10, 25), (10, 10), (None, None), (10, None)]:
            signals.fps = fps
            self.assertEqual(sampler.read().get("fps"), expected)

    def test_hub_down_needs_two_samples_and_off_is_not_a_fault(self):
        hub = Hub(running=False)
        sampler = self.make(hub=hub)
        self.assertNotIn("hub", sampler.read())
        self.assertIs(sampler.read()["hub"], False)
        hub.running = True
        self.assertIs(sampler.read()["hub"], True)
        hub.enabled = hub.running = False
        for _ in range(3):
            self.assertEqual(sampler.read(), {})

    def test_audio_is_reported_after_ten_quiet_seconds(self):
        hub, signals = Hub(), Signals()
        sampler = self.make(hub=hub, store=signals)

        def step(seconds, age):
            self.now += seconds
            signals.age = age
            return sampler.read().get("audio")

        self.assertIsNone(step(0, None))        # just started
        self.assertIsNone(step(5, None))
        self.assertIs(step(5, None), False)     # nothing ever arrived
        self.assertIs(step(5, 1.0), True)
        self.assertIs(step(5, 6.0), True)       # 6 s since the last one
        self.assertIs(step(5, None), False)     # 11 s: the Store has forgotten it by now
        hub.pid = 2
        self.assertIsNone(step(5, 3.0))         # restarted hub: grace again, and old data does not count
        self.assertIs(step(5, 1.0), True)
        hub.audio = False
        self.assertIsNone(step(60, None))

    def test_thread_publishes_and_stops(self):
        sampler = self.make(thermal=self.write("temp", "45000"), period=0.01)
        sampler.start()
        deadline = time.monotonic() + 2
        while sampler.snapshot is None and time.monotonic() < deadline:
            time.sleep(0.005)
        sampler.stop()
        self.assertFalse(sampler._thread.is_alive())
        self.assertEqual(sampler.snapshot["items"][0]["value"], "45 °C")

    def test_a_failing_sample_does_not_leave_a_green_light(self):
        class Broken:
            def status(self):
                raise RuntimeError("boom")

        sampler = self.make(hub=Broken(), period=0.01)
        sampler.snapshot = {"level": "ok", "items": []}
        with unittest.mock.patch.object(health.sys, "stderr", io.StringIO()) as err:
            sampler.start()
            time.sleep(0.05)
            sampler.stop()
        self.assertIsNone(sampler.snapshot)
        self.assertEqual(err.getvalue().count("sampling failed"), 1)


class InState(unittest.TestCase):
    def test_none_without_a_sampler(self):
        self.assertIsNone(Store().state()["health"])

    def test_snapshot_shape_and_signals(self):
        now = [10.0]
        store = Store(clock=lambda: now[0])
        self.assertEqual(store.health_signals(), (None, None))
        store.set_performance({"fps": 12.0, "ms": 83.0})
        store.input({"source": "midi.cc.1.1", "value": 1})
        store.input({"source": "audio.rms", "value": 0})
        now[0] += 3
        self.assertEqual(store.health_signals(), (12.0, 3.0))
        sampler = Health(store, thermal=os.devnull, throttled=os.devnull, meminfo=os.devnull,
                         run=lambda *a, **k: subprocess.CompletedProcess([], 1, ""))
        sampler.sample()
        sampler.sample()
        store.health = sampler
        state = json.loads(json.dumps(store.state()))
        self.assertEqual(state["health"]["level"], "bad")
        self.assertEqual([item["id"] for item in state["health"]["items"]], ["fps"])
        self.assertNotIn("health", state["show"])


if __name__ == "__main__":
    unittest.main()
