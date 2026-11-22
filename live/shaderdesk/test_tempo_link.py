"""Ableton Link as an opt-in tempo/phase source: Tempo-level and Store-level behavior with a fake clock.

Contract (milestone 8):
  * validate_tempo accepts mode "link"; it also accepts an optional "timecode" dict (see test_timecode.py).
  * Tempo.link(bpm, beat, peers=0) -> bool applies one authenticated Link sample; it is ignored (False) unless the
    clock is enabled and in "link" mode. bpm must be a finite number in 20..999 and beat a finite number, else ValueError.
  * Joining (first sample, or first sample after dropout) aligns the phase WITHOUT emitting beats, bars or a clock pulse.
  * Later samples correct the phase; corrections of more than one beat snap silently, smaller ones never repeat a beat.
  * No sample for Tempo.LINK_TIMEOUT seconds -> lock "lost", the clock falls back to the manual BPM and keeps running.
  * status() keeps its old keys and adds source ("manual"|"audio"|"link"), lock ("off"|"waiting"|"locked"|"lost"),
    phase (fraction of the current beat) and peers.
  * Store.link(sample) applies a sample without creating a project edit; it returns {"ok", "applied", "lock"}.
"""
import unittest

import rutas
from show import Store
from tempo import Tempo, validate_tempo


class LinkTempoTest(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.tempo = Tempo(lambda: self.now)
        self.tempo.configure(validate_tempo({"enabled": True, "mode": "link", "bpm": 100}))

    def beats_after(self, seconds):
        self.now += seconds
        return self.tempo.advance()

    def test_validation(self):
        self.assertEqual(validate_tempo({"mode": "link"})["mode"], "link")
        self.assertFalse(validate_tempo({})["timecode"]["enabled"])
        with self.assertRaises(ValueError):
            validate_tempo({"mode": "ableton"})
        for bpm, beat in ((0, 1), (True, 1), (float("nan"), 1), (5000, 1), (120, float("nan")), (120, "x"), (120, None)):
            with self.subTest(bpm=bpm, beat=beat), self.assertRaises(ValueError):
                self.tempo.link(bpm, beat)

    def test_waiting_until_first_sample(self):
        status = self.tempo.status()
        self.assertEqual((status["source"], status["lock"], status["bpm"]), ("manual", "waiting", 100))

    def test_join_does_not_burst_and_reports_session_beat(self):
        self.assertTrue(self.tempo.link(120, 1000.25, peers=2))
        beats, bars, sources = self.tempo.advance()
        self.assertEqual((beats, bars), (0, 0))
        status = self.tempo.status()
        self.assertEqual((status["source"], status["lock"], status["peers"]), ("link", "locked", 2))
        self.assertEqual((status["bpm"], status["beat"]), (120, 1000))
        self.assertAlmostEqual(status["phase"], .25, places=3)
        self.assertEqual(sources["clock.beat"], 0.0)

    def test_join_inside_the_pulse_window_stays_silent(self):
        self.tempo.link(120, 1000.05)
        _, _, sources = self.tempo.advance()
        self.assertEqual((sources["clock.beat"], sources["clock.bar"]), (0.0, 0.0))
        beats, _, _ = self.beats_after(.5)   # real beat 1001 at 120 BPM is still emitted exactly once
        self.assertEqual(beats, 1)

    def test_phase_follows_link_tempo_and_emits_each_beat_once(self):
        self.tempo.link(120, 1000.25)
        self.tempo.advance()
        self.assertEqual(self.beats_after(1.0)[0], 2)
        self.assertEqual(self.tempo.status()["beat"], 1002)

    def test_small_backward_correction_never_repeats_a_beat(self):
        self.tempo.link(120, 100.0)
        self.assertEqual(self.beats_after(.5)[0], 1)
        self.assertTrue(self.tempo.link(120, 100.97))
        self.assertEqual(self.tempo.advance()[0], 0)
        self.assertEqual(self.beats_after(.5)[0], 1)

    def test_small_forward_correction_is_applied(self):
        self.tempo.link(120, 100.0)
        self.beats_after(.5)
        self.tempo.link(120, 101.3)
        self.tempo.advance()
        self.assertAlmostEqual(self.tempo.status()["phase"], .3, places=3)

    def test_large_jumps_snap_without_beats(self):
        self.tempo.link(120, 100.0)
        self.beats_after(.5)
        self.tempo.link(120, 110.0)
        self.assertEqual(self.tempo.advance()[:2], (0, 0))
        self.assertEqual(self.tempo.status()["beat"], 110)
        self.tempo.link(120, 50.0)
        self.assertEqual(self.tempo.advance()[:2], (0, 0))
        self.assertEqual(self.tempo.status()["beat"], 50)
        self.assertEqual(self.beats_after(.5)[0], 1)

    def test_dropout_falls_back_to_manual_and_keeps_running(self):
        self.tempo.link(120, 1000.25)
        self.tempo.advance()
        self.now = 11.0
        self.tempo.link(120, 1002.25)
        self.now = 12.9
        self.assertEqual(self.tempo.status()["lock"], "locked")
        self.assertEqual(self.tempo.status()["bpm"], 120)
        self.now = 13.5                      # 2 s at 120 BPM after the last sample, then .5 s at the manual 100 BPM
        self.tempo.advance()
        status = self.tempo.status()
        self.assertEqual((status["lock"], status["source"], status["bpm"]), ("lost", "manual", 100))
        self.assertEqual(status["beat"], 1007)

    def test_rejoin_after_dropout_is_silent(self):
        self.tempo.link(120, 100.0)
        self.beats_after(30)
        self.assertEqual(self.tempo.status()["lock"], "lost")
        self.assertTrue(self.tempo.link(90, 2000.5))
        self.assertEqual(self.tempo.advance()[:2], (0, 0))
        status = self.tempo.status()
        self.assertEqual((status["lock"], status["bpm"], status["beat"]), ("locked", 90, 2000))

    def test_samples_are_ignored_unless_enabled_in_link_mode(self):
        for config in ({"enabled": True, "mode": "manual"}, {"enabled": False, "mode": "link"}):
            self.tempo.configure(validate_tempo(config))
            self.assertFalse(self.tempo.link(120, 4.0))
            self.assertEqual(self.tempo.status()["lock"], "off")

    def test_leaving_link_mode_resets_the_lock(self):
        self.tempo.link(120, 100.0)
        self.tempo.configure(validate_tempo({"enabled": True, "mode": "manual", "bpm": 90}))
        status = self.tempo.status()
        self.assertEqual((status["lock"], status["source"], status["bpm"]), ("off", "manual", 90))

    def test_reselecting_link_waits_for_a_new_sample(self):
        self.tempo.link(120, 100.0)
        self.tempo.configure(validate_tempo({"enabled": True, "mode": "manual"}))
        self.tempo.configure(validate_tempo({"enabled": True, "mode": "link"}))
        self.assertEqual(self.tempo.status()["lock"], "waiting")

    def test_tap_switches_to_manual_and_drops_the_lock(self):
        self.tempo.link(120, 100.0)
        self.tempo.tap()
        self.assertEqual(self.tempo.status()["lock"], "off")


class LinkStoreTest(unittest.TestCase):
    def setUp(self):
        self.now = 10.0
        self.store = Store(clock=lambda: self.now)

    def configure(self, **values):
        self.store.tempo({"action": "configure", "tempo": {"enabled": True, "mode": "link", "bpm": 100, **values}})

    def test_old_projects_and_defaults_are_unchanged(self):
        status = self.store.state()["tempo"]
        self.assertEqual((status["enabled"], status["mode"], status["lock"], status["source"]), (False, "manual", "off", "manual"))
        self.assertEqual(self.store.link({"bpm": 120, "beat": 1.0}), {"ok": True, "applied": False, "lock": "off"})

    def test_sample_is_not_a_project_edit_and_validates(self):
        self.configure()
        before = self.store.state()["history"]
        self.assertEqual(self.store.link({"bpm": 120, "beat": 40.25, "peers": 2}), {"ok": True, "applied": True, "lock": "locked"})
        self.assertEqual(self.store.state()["history"], before)
        status = self.store.state()["tempo"]
        self.assertEqual((status["source"], status["bpm"], status["peers"], status["beat"]), ("link", 120, 2, 40))
        for bad in (None, [], {"bpm": 120}, {"beat": 1}, {"bpm": "x", "beat": 1}, {"bpm": 120, "beat": 1, "peers": -1},
                    {"bpm": 120, "beat": 1, "peers": True}, {"bpm": 120, "beat": 1, "extra": 1}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.store.link(bad)

    def test_join_fires_no_trigger_and_beats_fire_once(self):
        self.configure()
        self.store.set_triggers([{"id": "pulse", "source": "clock.beat", "cond": {"type": "rise"},
                                  "action": {"type": "set", "param": "level", "value": 1}}])
        self.store.link({"bpm": 120, "beat": 40.05})
        self.assertEqual(self.store.state()["triggerState"][0]["count"], 0)
        self.now += .5
        self.store.link({"bpm": 120, "beat": 41.05})
        self.assertEqual(self.store.state()["triggerState"][0]["count"], 1)

    def test_dropout_is_visible_in_state_and_manual_bpm_returns(self):
        self.configure()
        self.store.link({"bpm": 120, "beat": 40.0})
        self.now += 5
        status = self.store.state()["tempo"]
        self.assertEqual((status["lock"], status["source"], status["bpm"]), ("lost", "manual", 100))

    def test_route_is_registered_and_returns_a_small_payload(self):
        server = type("S", (), {"store": self.store})()
        self.configure()
        code, body = rutas.ejecutar(rutas.RUTAS_POST["/api/link"], server, {"bpm": 120, "beat": 8.5, "peers": 1})
        self.assertEqual((code, body), (200, {"ok": True, "applied": True, "lock": "locked"}))
        self.assertEqual(rutas.ejecutar(rutas.RUTAS_POST["/api/link"], server, {"bpm": 0, "beat": 1})[0], 400)


if __name__ == "__main__":
    unittest.main()
