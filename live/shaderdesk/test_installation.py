import unittest
from datetime import datetime

from installation import EventInstaller, validate_config

BASE = {"enabled": True, "startup": "start", "idle": "idle", "motion": "move",
        "lost": "lost", "enter": 0.6, "exit": 0.3, "idleAfter": 10, "lostAfter": 5}


def mk(**kw):
    cfg = dict(BASE); cfg.update(kw)
    return EventInstaller(validate_config(cfg))


T = datetime(2026, 11, 20, 12, 0)  # Friday


class InstallationTests(unittest.TestCase):
    def test_validation_rejects(self):
        for bad in ({"bogus": 1}, {"enter": 0.2, "exit": 0.5}, {"startup": ""},
                    {"schedule": {"days": [7], "start": "10:00", "end": "11:00"}},
                    {"schedule": {"days": [1], "start": "10:00", "end": "10:00"}},
                    {"enter": float("nan")}, "not json"):
            with self.assertRaises(ValueError, msg=str(bad)):
                validate_config(bad if isinstance(bad, str) else {**BASE, **bad})

    def test_disabled_does_nothing(self):
        self.assertIsNone(mk(enabled=False).step(T, 0, True, 1))

    def test_startup_once_then_idle_then_motion(self):
        i = mk()
        self.assertEqual(i.step(T, 0, True, 0.0), "start")
        self.assertIsNone(i.step(T, 1, True, 0.0))
        self.assertIsNone(i.step(T, 9.9, True, 0.0))
        self.assertEqual(i.step(T, 10.0, True, 0.0), "idle")
        self.assertIsNone(i.step(T, 11, True, 0.0))          # not repeated
        self.assertEqual(i.step(T, 12, True, 0.7), "move")
        self.assertIsNone(i.step(T, 13, True, 0.4))          # hysteresis band holds
        self.assertIsNone(i.step(T, 14, True, 0.65))

    def test_idle_timer_restarts_on_activity(self):
        i = mk(startup=None)
        self.assertIsNone(i.step(T, 0, True, 0.0))
        self.assertEqual(i.step(T, 4, True, 0.9), "move")
        self.assertIsNone(i.step(T, 5, True, 0.1))           # released at t=5
        self.assertIsNone(i.step(T, 14.9, True, 0.1))
        self.assertEqual(i.step(T, 15.0, True, 0.1), "idle")

    def test_source_lost_and_recovery(self):
        i = mk(startup=None)
        i.step(T, 0, True, 0.0)
        self.assertIsNone(i.step(T, 1, False, 0.0))
        self.assertIsNone(i.step(T, 5.9, False, 0.0))
        self.assertEqual(i.step(T, 6.0, False, 0.0), "lost")
        self.assertIsNone(i.step(T, 7, False, 0.0))
        self.assertEqual(i.step(T, 8, True, 0.9), "move")    # recovery

    def test_missing_scene_fallback_no_crash(self):
        i = mk(startup=None, idle=None, lost=None, motion=None)
        for t in range(0, 30, 3):
            self.assertIsNone(i.step(T, t, t % 2 == 0, 0.9 if t % 6 else 0))

    def test_overnight_window_belongs_to_start_day(self):
        sched = {"days": [4], "start": "22:00", "end": "02:00"}   # Friday
        i = mk(schedule=sched)
        fri_2300 = datetime(2026, 11, 20, 23, 0)
        sat_0100 = datetime(2026, 11, 21, 1, 0)
        sat_2300 = datetime(2026, 11, 21, 23, 0)
        fri_0100 = datetime(2026, 11, 20, 1, 0)
        self.assertEqual(i.step(fri_2300, 0, True, 0), "start")
        self.assertIsNone(i.step(sat_0100, 1, True, 0))
        self.assertTrue(i.state()["active"])
        self.assertIsNone(i.step(sat_2300, 2, True, 0.9))
        self.assertFalse(i.state()["active"])
        j = mk(schedule=sched)
        self.assertIsNone(j.step(fri_0100, 0, True, 0.9))

    def test_window_restart_retriggers_startup(self):
        i = mk(schedule={"days": [4], "start": "10:00", "end": "14:00"})
        self.assertEqual(i.step(T, 0, True, 0), "start")
        i.step(datetime(2026, 11, 20, 15, 0), 1, True, 0)
        self.assertEqual(i.step(T, 2, True, 0), "start")

    def test_bad_step_inputs(self):
        i = mk()
        with self.assertRaises(ValueError): i.step(T, float("inf"), True, 0)
        with self.assertRaises(ValueError): i.step(T, 0, True, True)
        with self.assertRaises(ValueError): i.step("now", 0, True, 0)
        i.step(T, 5, True, 0)
        with self.assertRaises(ValueError): i.step(T, 4, True, 0)


if __name__ == "__main__":
    unittest.main()
