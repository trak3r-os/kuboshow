"""Tests for audio_bands: a pure-Python (no numpy) octave filter bank + per-band tracker."""
import math
import random
import time
import unittest

import audio_bands as ab

SR, BLOCK = 22050, 1024


def tone(f, amp=0.5, n=BLOCK, start=0):
    return [amp * math.sin(2 * math.pi * f * (start + i) / SR) for i in range(n)]


def settle(bank, f, amp=0.5, blocks=6):
    out = None
    for b in range(blocks):
        out = bank.process(tone(f, amp, start=b * BLOCK))
    return out


class TestBank(unittest.TestCase):
    def test_edges_are_eight_octaves(self):
        self.assertEqual(len(ab.EDGES), 8)
        self.assertEqual(ab.EDGES[0][0], 40)
        for (lo, hi), (lo2, _) in zip(ab.EDGES, ab.EDGES[1:]):
            self.assertAlmostEqual(hi, 2 * lo)
            self.assertAlmostEqual(hi, lo2)

    def test_silence_is_zero(self):
        bank = ab.BandBank(SR)
        lv = bank.process([0.0] * BLOCK)
        self.assertEqual(len(lv), 8)
        self.assertTrue(all(v == 0.0 for v in lv))

    def test_tone_at_each_band_centre(self):
        for i, (lo, hi) in enumerate(ab.EDGES):
            f = math.sqrt(lo * hi)
            lv = settle(ab.BandBank(SR), f)
            self.assertGreater(lv[i], 0.38, (i, lv))
            self.assertLess(lv[i], 0.58, (i, lv))
            self.assertEqual(max(range(8), key=lambda j: lv[j]), i, (i, lv))
            for j in range(8):
                d = abs(i - j)
                if d == 2:
                    self.assertLess(lv[j], 0.25 * lv[i], (i, j, lv))
                elif d >= 3:
                    self.assertLess(lv[j], 0.12 * lv[i], (i, j, lv))

    def test_amplitude_is_linear(self):
        f = math.sqrt(ab.EDGES[3][0] * ab.EDGES[3][1])
        a = settle(ab.BandBank(SR), f, 0.1)[3]
        b = settle(ab.BandBank(SR), f, 0.4)[3]
        self.assertAlmostEqual(b / a, 4.0, delta=0.2)

    def test_state_carries_across_blocks(self):
        f = math.sqrt(ab.EDGES[4][0] * ab.EDGES[4][1])
        whole = ab.BandBank(SR)
        split = ab.BandBank(SR)
        x = tone(f, 0.5, n=2 * BLOCK)
        w = whole.process(x[:BLOCK])
        w = whole.process(x[BLOCK:])
        split.process(x[:BLOCK])
        s = split.process(x[BLOCK:])
        for u, v in zip(w, s):
            self.assertAlmostEqual(u, v, places=9)
        # a fresh bank fed only the second half differs (filter state matters)
        fresh = ab.BandBank(SR).process(x[BLOCK:])
        self.assertNotEqual(fresh, s)

    def test_white_noise_energy_grows_with_bandwidth(self):
        rnd = random.Random(1)
        bank = ab.BandBank(SR)
        lv = None
        for _ in range(8):
            lv = bank.process([rnd.uniform(-0.5, 0.5) for _ in range(BLOCK)])
        self.assertGreater(lv[7], 4 * lv[0])
        self.assertTrue(all(0.0 < v < 1.0 for v in lv), lv)

    def test_no_nan_on_extremes(self):
        bank = ab.BandBank(SR)
        for x in ([1.0] * BLOCK, [-1.0, 1.0] * (BLOCK // 2), [1e-30] * BLOCK):
            lv = bank.process(x)
            self.assertTrue(all(math.isfinite(v) and v >= 0.0 for v in lv), lv)

    def test_accepts_short_blocks_and_other_rates(self):
        lv = ab.BandBank(44100).process(tone(1000, 0.3, n=256))
        self.assertEqual(len(lv), 8)
        self.assertTrue(all(math.isfinite(v) for v in lv))

    def test_empty_block_and_bands_above_nyquist(self):
        self.assertEqual(ab.BandBank(SR).process([]), [0.0] * 8)
        lv = ab.BandBank(8000).process(tone(500, 0.5, n=BLOCK))
        self.assertEqual(len(lv), 8)
        self.assertEqual(lv[7], 0.0)  # 5120..10240 Hz does not exist at 8 kHz
        self.assertTrue(all(math.isfinite(v) for v in lv))

    def test_cost_per_block(self):
        bank = ab.BandBank(SR)
        x = tone(440, 0.5)
        bank.process(x)
        t0 = time.perf_counter()
        for _ in range(20):
            bank.process(x)
        per = (time.perf_counter() - t0) / 20
        self.assertLess(per, 0.006, "%.1f ms per block" % (per * 1000))


class TestTracker(unittest.TestCase):
    DT = BLOCK / SR

    def feed_const(self, tr, level, n, t0=0.0, band=None):
        out = None
        for k in range(n):
            lv = [level] * 8 if band is None else [0.0] * 8
            if band is not None:
                lv[band] = level
            out = tr.feed(lv, t0 + k * self.DT)
        return out

    def test_silence_stays_zero(self):
        tr = ab.BandTracker(8)
        vals, ons = self.feed_const(tr, 0.0, 50)
        self.assertEqual(vals, [0.0] * 8)
        self.assertEqual(ons, [0.0] * 8)

    def test_auto_gain_normalises_to_one(self):
        tr = ab.BandTracker(8)
        vals, _ = self.feed_const(tr, 0.2, 200)
        for v in vals:
            self.assertAlmostEqual(v, 1.0, delta=0.02)
        tr = ab.BandTracker(8)
        vals, _ = self.feed_const(tr, 0.8, 200)
        for v in vals:
            self.assertAlmostEqual(v, 1.0, delta=0.02)

    def test_bands_are_independent(self):
        tr = ab.BandTracker(8)
        vals, _ = self.feed_const(tr, 0.5, 100, band=2)
        self.assertGreater(vals[2], 0.95)
        for j in (0, 1, 3, 4, 5, 6, 7):
            self.assertEqual(vals[j], 0.0)

    def test_fast_attack_slow_release(self):
        tr = ab.BandTracker(8)
        self.feed_const(tr, 0.5, 100)
        up, _ = tr.feed([1.0] * 8, 100 * self.DT)
        self.assertGreater(up[0], 0.99)  # immediate attack
        now = 101 * self.DT
        prev = up[0]
        for _ in range(5):
            v, _ = tr.feed([0.0] * 8, now)
            now += self.DT
            self.assertLess(v[0], prev)
            self.assertGreater(v[0], 0.0)
            prev = v[0]
        self.assertAlmostEqual(prev, 0.8 ** 5, delta=0.05)

    def test_constant_signal_has_no_onsets_after_warmup(self):
        tr = ab.BandTracker(8)
        self.feed_const(tr, 0.5, 60)
        worst = 0.0
        for k in range(60, 200):
            _, ons = tr.feed([0.5] * 8, k * self.DT)
            worst = max(worst, max(ons))
        self.assertLess(worst, 0.05)

    def test_periodic_bursts_give_one_onset_each(self):
        tr = ab.BandTracker(8)
        starts = 0
        for k in range(23 * 14):
            phase = k % 23
            level = 1.0 if phase < 3 else 0.05
            _, ons = tr.feed([level] * 8, k * self.DT)
            if k >= 23 * 3 and ons[0] >= 0.99:
                starts += 1
                self.assertLess(phase, 3)
        self.assertEqual(starts, 11)

    def test_refractory_period(self):
        def count(refractory):
            tr = ab.BandTracker(8, refractory=refractory)
            hits = 0
            for k in range(300):
                level = 1.0 if k % 2 == 0 and k > 100 else 0.0
                _, ons = tr.feed([level] * 8, k * self.DT)
                hits += ons[0] >= 0.99
            return hits
        # 200 blocks (~9.3 s) of alternating bursts: a 0.2 s refractory allows at most ~47 onsets
        slow, fast = count(0.2), count(0.0)
        self.assertLessEqual(slow, 47)
        self.assertGreaterEqual(slow, 10)
        self.assertGreater(fast, slow)

    def test_onset_envelope_decays(self):
        tr = ab.BandTracker(8)
        self.feed_const(tr, 1.0, 5)            # establish the peak
        self.feed_const(tr, 0.05, 80, t0=5 * self.DT)
        _, ons = tr.feed([1.0] * 8, 85 * self.DT)
        self.assertGreaterEqual(ons[0], 0.99)
        prev = ons[0]
        for k in range(1, 6):
            _, ons = tr.feed([0.05] * 8, (85 + k) * self.DT)
            self.assertLess(ons[0], prev)
            prev = ons[0]

    def test_negative_level_is_clamped(self):
        vals, ons = ab.BandTracker(8).feed([-1.0] * 8, 0.0)
        self.assertEqual(vals, [0.0] * 8)

    def test_wrong_length_raises(self):
        with self.assertRaises(ValueError):
            ab.BandTracker(8).feed([0.1] * 7, 0.0)

    def test_nan_input_is_sanitised(self):
        tr = ab.BandTracker(8)
        vals, ons = tr.feed([float("nan")] * 8, 0.0)
        self.assertTrue(all(math.isfinite(v) for v in vals + ons))


if __name__ == "__main__":
    unittest.main()
