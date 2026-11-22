"""Opt-in timecode input: follower logic and Store integration with a fake clock.

Contract (milestone 8):
  timecode.validate_timecode(raw) -> {"enabled": False, "offset": 0.0}; unknown fields, bools and non-finite or
      out-of-range (|offset| > 3600) numbers raise ValueError. The same dict lives under tempo["timecode"] in the project.
  timecode.TimecodeFollower(clock): TIMEOUT = 2.0 s, TOLERANCE = 0.25 s
      .configure(cfg) .sample(seconds, running, position) -> None when disabled, else {"seek": float|None, "playing": bool|None}
      .status() -> {"enabled", "lock" ("off"|"waiting"|"locked"|"lost"), "seconds", "offset"}
  Joining (first sample or first after loss) seeks to seconds+offset and sets the play state. While locked the follower
  seeks only when the timeline drifts more than TOLERANCE while running, or when paused and misaligned, and
  reports "playing" only when the external running flag changes. On loss the timeline free-wheels.
  Store.timecode({"seconds", "running"?}) -> {"ok", "applied", "lock"}; it is never a project edit, never pauses the
  show on loss, and leaves direct scene GO and transport untouched when the option is off.
"""
import unittest

import rutas
from show import Store
from timecode import TimecodeFollower, validate_timecode


class FollowerTest(unittest.TestCase):
    def setUp(self):
        self.now = 0.0
        self.follower = TimecodeFollower(lambda: self.now)

    def enable(self, **values):
        self.follower.configure(validate_timecode({"enabled": True, **values}))

    def test_validation(self):
        self.assertEqual(validate_timecode({}), {"enabled": False, "offset": 0.0})
        for raw in ({"enabled": 1}, {"offset": True}, {"offset": float("nan")}, {"offset": 4000}, {"x": 1}, []):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                validate_timecode(raw)

    def test_disabled_ignores_samples(self):
        self.assertIsNone(self.follower.sample(5.0, True, 0.0))
        self.assertEqual(self.follower.status()["lock"], "off")

    def test_waiting_then_join(self):
        self.enable()
        self.assertEqual(self.follower.status()["lock"], "waiting")
        self.assertEqual(self.follower.sample(12.0, True, 0.0), {"seek": 12.0, "playing": True})
        self.assertEqual(self.follower.status()["lock"], "locked")
        self.assertEqual(self.follower.status()["seconds"], 12.0)

    def test_locked_samples_only_correct_real_drift(self):
        self.enable()
        self.follower.sample(12.0, True, 0.0)
        self.assertEqual(self.follower.sample(12.1, True, 12.05), {"seek": None, "playing": None})
        self.assertEqual(self.follower.sample(20.0, True, 12.5), {"seek": 20.0, "playing": None})

    def test_stop_and_resume_follow_the_running_flag(self):
        self.enable()
        self.follower.sample(20.0, True, 0.0)
        self.assertEqual(self.follower.sample(20.0, False, 19.0), {"seek": 20.0, "playing": False})
        self.assertEqual(self.follower.sample(20.0, False, 20.0), {"seek": None, "playing": None})
        self.assertEqual(self.follower.sample(20.0, True, 20.0), {"seek": None, "playing": True})

    def test_offset_and_clamp(self):
        self.enable(offset=2.0)
        self.assertEqual(self.follower.sample(5.0, True, 0.0)["seek"], 7.0)
        self.enable(offset=-10.0)
        self.assertEqual(self.follower.sample(5.0, True, 3.0)["seek"], 0.0)

    def test_loss_and_rejoin(self):
        self.enable()
        self.follower.sample(5.0, True, 0.0)
        self.now = 1.9
        self.assertEqual(self.follower.status()["lock"], "locked")
        self.now = 2.1
        self.assertEqual(self.follower.status()["lock"], "lost")
        self.assertEqual(self.follower.sample(30.0, True, 7.0), {"seek": 30.0, "playing": True})
        self.assertEqual(self.follower.status()["lock"], "locked")

    def test_invalid_samples(self):
        self.enable()
        for args in ((float("nan"), True, 0.0), (-1.0, True, 0.0), ("x", True, 0.0), (1.0, 1, 0.0), (True, True, 0.0)):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.follower.sample(*args)

    def test_disabling_resets_the_lock(self):
        self.enable()
        self.follower.sample(5.0, True, 0.0)
        self.follower.configure(validate_timecode({}))
        self.assertEqual(self.follower.status()["lock"], "off")


class StoreTimecodeTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.store = Store(clock=lambda: self.now)
        doc = self.store.state()["show"]
        doc["duration"] = 120.0
        self.store.configure(doc)

    def enable(self, **values):
        self.store.tempo({"action": "configure", "tempo": {"timecode": {"enabled": True, **values}}})

    def test_off_by_default_keeps_manual_transport(self):
        self.assertEqual(self.store.timecode({"seconds": 5}), {"ok": True, "applied": False, "lock": "off"})
        self.assertFalse(self.store.state()["playing"])
        self.store.transport({"action": "play"})
        self.assertTrue(self.store.state()["playing"])
        old = self.store.state()["show"]
        self.assertFalse(old["tempo"]["timecode"]["enabled"])

    def test_follows_external_timecode(self):
        self.enable()
        self.assertEqual(self.store.timecode({"seconds": 5.0, "running": True}), {"ok": True, "applied": True, "lock": "locked"})
        state = self.store.state()
        self.assertTrue(state["playing"])
        self.assertAlmostEqual(state["position"], 5.0)
        self.now += 1.0
        self.assertAlmostEqual(self.store.state()["position"], 6.0)
        self.store.timecode({"seconds": 6.1})
        self.assertAlmostEqual(self.store.state()["position"], 6.0)      # within tolerance: no seek
        self.store.timecode({"seconds": 40.0})
        self.assertAlmostEqual(self.store.state()["position"], 40.0)
        self.store.timecode({"seconds": 41.0, "running": False})
        state = self.store.state()
        self.assertFalse(state["playing"])
        self.assertAlmostEqual(state["position"], 41.0)

    def test_offset(self):
        self.enable(offset=2.0)
        self.store.timecode({"seconds": 5.0})
        self.assertAlmostEqual(self.store.state()["position"], 7.0)

    def test_beyond_duration_parks_at_the_end(self):
        self.enable()
        self.store.timecode({"seconds": 500.0})
        state = self.store.state()
        self.assertFalse(state["playing"])
        self.assertAlmostEqual(state["position"], 120.0)

    def test_loss_free_wheels_then_resumes_from_the_intended_position(self):
        self.enable()
        self.store.timecode({"seconds": 10.0})
        self.now += 3.0
        state = self.store.state()
        self.assertEqual(state["timecode"]["lock"], "lost")
        self.assertTrue(state["playing"])
        self.assertAlmostEqual(state["position"], 13.0)
        self.store.transport({"action": "pause"})                          # manual control stays available
        self.assertFalse(self.store.state()["playing"])
        self.store.timecode({"seconds": 20.0, "running": True})
        state = self.store.state()
        self.assertEqual(state["timecode"]["lock"], "locked")
        self.assertTrue(state["playing"])
        self.assertAlmostEqual(state["position"], 20.0)

    def test_samples_are_not_project_edits_and_validate(self):
        self.enable()
        before = self.store.state()["history"]
        self.store.timecode({"seconds": 3.0})
        self.assertEqual(self.store.state()["history"], before)
        for bad in (None, [], {}, {"seconds": "x"}, {"seconds": -1}, {"seconds": 1, "running": 1}, {"seconds": 1, "extra": 1}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.timecode(bad)

    def test_disabling_persists_in_the_project_and_old_projects_load(self):
        self.enable(offset=1.5)
        self.assertEqual(self.store.state()["show"]["tempo"]["timecode"], {"enabled": True, "offset": 1.5})
        doc = self.store.state()["show"]
        doc["tempo"].pop("timecode")                                       # a project saved before this milestone
        self.store.configure(doc)
        self.assertEqual(self.store.state()["show"]["tempo"]["timecode"], {"enabled": False, "offset": 0.0})
        self.assertEqual(self.store.state()["timecode"]["lock"], "off")

    def test_route(self):
        server = type("S", (), {"store": self.store})()
        self.enable()
        code, body = rutas.ejecutar(rutas.RUTAS_POST["/api/timecode"], server, {"seconds": 2.0})
        self.assertEqual((code, body), (200, {"ok": True, "applied": True, "lock": "locked"}))
        self.assertEqual(rutas.ejecutar(rutas.RUTAS_POST["/api/timecode"], server, {"seconds": -2.0})[0], 400)


if __name__ == "__main__":
    unittest.main()
