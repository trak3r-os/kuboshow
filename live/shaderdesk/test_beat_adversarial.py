"""Adversarial tests for the beat detector (hub.Beat) and the per-band tracker."""
import math
import random
import unittest

from audio_bands import BandTracker
from hub import Beat

BLOCK_S = 1024 / 22050.0  # one audio block, as in the hub


def kick_train(bpm, seconds, start=0.0, jitter=0.0, skip=(), seed=1, floor=0.04, noise=0.0):
    """Yield (t, bass) per block: a kick every beat, decaying like a drum, plus optional noise."""
    rnd = random.Random(seed)
    period = 60.0 / bpm
    beats = []
    k = 0
    while k * period < seconds:
        if k not in skip:
            beats.append(start + k * period + rnd.uniform(-jitter, jitter))
        k += 1
    t, i = start, 0
    n = int(seconds / BLOCK_S)
    for _ in range(n):
        level = floor
        for b in beats:
            dt = t - b
            if 0 <= dt < 0.4:
                level = max(level, 0.95 * math.exp(-dt / 0.08))
        level += rnd.uniform(0, noise)
        yield t, min(level, 1.0)
        t += BLOCK_S


def run(beat, signal):
    out = []
    for t, v in signal:
        out.append((t, *beat.feed(v, t)))
    return out


def onset_times(trace):
    return [t for t, env, _ in trace if env > 0.85]  # env is 1.0 decayed once in the same block


def bpm_of(norm):
    return norm * 120.0 + 60.0


class TempoTracking(unittest.TestCase):
    def check(self, bpm, tol=4.0, **kw):
        trace = run(Beat(), kick_train(bpm, 20.0, start=1.0, **kw))
        got = bpm_of(trace[-1][2])
        self.assertAlmostEqual(got, bpm, delta=tol, msg="bpm %s -> %s" % (bpm, got))
        return trace

    def test_90_bpm(self):
        self.check(90)

    def test_140_bpm(self):
        self.check(140)

    def test_90_with_jitter_and_noise(self):
        self.check(90, tol=6.0, jitter=0.02, noise=0.05)

    def test_140_with_jitter_and_noise(self):
        self.check(140, tol=8.0, jitter=0.02, noise=0.05)

    def test_missed_beats_do_not_halve_the_tempo_for_long(self):
        trace = run(Beat(), kick_train(140, 30.0, start=1.0, skip={10, 11}))
        got = bpm_of(trace[-1][2])
        self.assertAlmostEqual(got, 140, delta=6.0)

    def test_one_onset_per_beat_not_per_block(self):
        trace = run(Beat(), kick_train(90, 20.0, start=1.0))
        times = onset_times(trace)
        expected = 20.0 / (60 / 90.0)
        self.assertLessEqual(len(times), expected + 1)
        self.assertGreaterEqual(len(times), expected - 2)
        gaps = [b - a for a, b in zip(times, times[1:])]
        self.assertGreater(min(gaps), 0.25)

    def test_tempo_change_converges(self):
        beat = Beat()
        run(beat, kick_train(90, 15.0, start=1.0))
        trace = run(beat, kick_train(140, 25.0, start=20.0))
        got = bpm_of(trace[-1][2])
        self.assertAlmostEqual(got, 140, delta=8.0)

    def test_pause_then_resume_does_not_poison_bpm(self):
        """A long silence must not count as one huge beat interval."""
        beat = Beat()
        run(beat, kick_train(120, 10.0, start=1.0))
        trace = run(beat, kick_train(120, 15.0, start=60.0))  # 49 s of silence in between
        bpm_after_resume = [bpm_of(n) for t, _, n in trace if t > 70.0]
        self.assertAlmostEqual(bpm_after_resume[-1], 120, delta=6.0)
        # and it recovers within a few beats, not only once the old interval rotates out
        early = [bpm_of(n) for t, _, n in trace if 62.5 < t < 63.5]
        for v in early:
            self.assertAlmostEqual(v, 120, delta=12.0)


class FalseTriggers(unittest.TestCase):
    def test_silence_never_triggers(self):
        trace = run(Beat(), ((i * BLOCK_S, 0.0) for i in range(2000)))
        self.assertEqual(onset_times(trace), [])
        self.assertEqual(trace[-1][2], 0.0)

    def test_steady_loud_bass_only_triggers_during_warmup(self):
        trace = run(Beat(), ((i * BLOCK_S + 1.0, 0.8) for i in range(2000)))
        self.assertEqual([t for t in onset_times(trace) if t > 3.0], [])
        self.assertLessEqual(len(onset_times(trace)), 4)

    def test_low_noise_floor_does_not_trigger(self):
        rnd = random.Random(3)
        trace = run(Beat(), ((i * BLOCK_S + 1.0, rnd.uniform(0.0, 0.015)) for i in range(2000)))
        self.assertEqual(onset_times(trace), [])

    def test_random_noise_cannot_fake_a_stable_tempo_outside_range(self):
        rnd = random.Random(4)
        beat = Beat()
        trace = run(beat, ((i * BLOCK_S + 1.0, rnd.uniform(0.0, 1.0)) for i in range(3000)))
        for _, env, norm in trace:
            self.assertTrue(0.0 <= env <= 1.0)
            self.assertTrue(0.0 <= norm <= 1.0)

    def test_outputs_always_in_unit_range(self):
        for bpm in (30, 60, 90, 140, 200, 300):
            trace = run(Beat(), kick_train(bpm, 12.0, start=1.0))
            for _, env, norm in trace:
                self.assertTrue(0.0 <= env <= 1.0)
                self.assertTrue(0.0 <= norm <= 1.0)

    def test_first_beat_at_time_zero_is_still_counted(self):
        beat = Beat()
        run(beat, kick_train(120, 8.0, start=0.0))
        self.assertAlmostEqual(bpm_of(beat.feed(0.04, 8.0)[1]), 120, delta=6.0)

    def test_envelope_decays_between_beats(self):
        beat = Beat()
        beat.feed(0.9, 1.0)
        env = [beat.feed(0.0, 1.0 + (i + 1) * BLOCK_S)[0] for i in range(40)]
        self.assertTrue(all(b <= a for a, b in zip(env, env[1:])))
        self.assertLess(env[-1], 0.01)


class BandTrackerSmoothing(unittest.TestCase):
    def test_wrong_length_raises(self):
        with self.assertRaises(ValueError):
            BandTracker(8).feed([0.1] * 7, 0.0)

    def test_bad_values_are_treated_as_silence(self):
        tr = BandTracker(4)
        smoothed, onsets = tr.feed([float("nan"), float("inf"), -1.0, 0.0], 1.0)
        for v in smoothed + onsets:
            self.assertTrue(math.isfinite(v))
            self.assertTrue(0.0 <= v <= 1.0)

    def test_release_is_gradual_attack_is_instant(self):
        tr = BandTracker(1)
        s, _ = tr.feed([0.5], 1.0)
        self.assertAlmostEqual(s[0], 1.0, places=6)  # auto-gain: its own peak
        seq = [tr.feed([0.0], 1.0 + (i + 1) * BLOCK_S)[0][0] for i in range(30)]
        self.assertTrue(all(b < a for a, b in zip(seq, seq[1:])))
        self.assertGreater(seq[0], 0.5)  # no instant cliff
        self.assertLess(seq[-1], 0.01)

    def test_constant_level_gives_no_onsets_after_warmup(self):
        tr = BandTracker(2)
        late = 0
        for i in range(800):
            t = 1.0 + i * BLOCK_S
            _, on = tr.feed([0.3, 0.3], t)
            if t > 4.0:  # the average needs ~1 s to catch up with a sudden start
                late += sum(1 for v in on if v > 0.95)
        self.assertEqual(late, 0)

    def test_pulses_trigger_onsets_respecting_refractory(self):
        tr = BandTracker(1)
        hits = []
        for i in range(600):
            t = 1.0 + i * BLOCK_S
            level = 0.9 if i % 10 == 0 else 0.02
            _, on = tr.feed([level], t)
            if on[0] > 0.95:  # the tracker sets 1.0 after decaying
                hits.append(t)
        self.assertGreaterEqual(len(hits), 40)
        self.assertGreaterEqual(min(b - a for a, b in zip(hits, hits[1:])), 0.1)

    def test_bands_are_independent(self):
        tr = BandTracker(3)
        for i in range(100):
            level = 0.9 if i % 10 == 0 else 0.02
            sm, on = tr.feed([level, 0.0, 0.0], 1.0 + i * BLOCK_S)
        self.assertEqual(on[1], 0.0)
        self.assertEqual(on[2], 0.0)
        self.assertEqual(sm[1], 0.0)

    def test_quiet_noise_below_floor_stays_low_after_loud_part(self):
        tr = BandTracker(1)
        for i in range(50):
            tr.feed([1.0], 1.0 + i * BLOCK_S)
        sm, _ = tr.feed([0.001], 1.0 + 60 * BLOCK_S)
        self.assertLess(sm[0], 0.9)


if __name__ == "__main__":
    unittest.main()
