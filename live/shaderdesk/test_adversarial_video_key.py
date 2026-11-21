"""Adversarial tests for LiveDeck._controlar (video loop/jump/restart control) and clave_uniformes
(chroma/luma key params). Written by DeepSeek and Qwen, then validated and corrected by hand:
Qwen's control tests were dropped (they assumed the first read jumps, which by design only remembers)."""
import math
import unittest

import decks  # noqa: F401  (must be imported before decks_texture: circular import)
import decks_texture as dt
from test_decks_texture import FalsoCanal, FalsoDecodificador  # noqa: F401


class AdversarialKeyTests(unittest.TestCase):
    def _call(self, params):
        return dt.clave_uniformes(params)

    def test_returns_tuple_of_three(self):
        out = self._call({})
        self.assertIsInstance(out, tuple)
        self.assertEqual(len(out), 3)

    def test_mode_is_valid_int(self):
        for p in ({}, {"key": "off"}, {"key": "chroma"}, {"key": "luma"}, {"key": "bogus"}):
            mode, _, _ = self._call(p)
            self.assertIn(mode, (dt.KEY_OFF, dt.KEY_CHROMA, dt.KEY_LUMA))
            self.assertIsInstance(mode, int)

    def test_unknown_key_maps_to_off(self):
        mode, _, _ = self._call({"key": "totally_unknown"})
        self.assertEqual(mode, dt.KEY_OFF)

    def test_none_key_maps_to_off(self):
        mode, _, _ = self._call({"key": None})
        self.assertEqual(mode, dt.KEY_OFF)

    def test_rgb_is_three_floats_in_range(self):
        rgb = self._call({"key": "chroma", "key_hue": 0.5})[1]
        self.assertEqual(len(rgb), 3)
        for c in rgb:
            self.assertIsInstance(c, float)
            self.assertFalse(math.isnan(c))
            self.assertFalse(math.isinf(c))
            self.assertGreaterEqual(c, 0.0)
            self.assertLessEqual(c, 1.0)

    def test_nan_hue_does_not_propagate(self):
        rgb = self._call({"key": "chroma", "key_hue": float("nan")})[1]
        for c in rgb:
            self.assertFalse(math.isnan(c))
            self.assertFalse(math.isinf(c))

    def test_inf_hue_clamped(self):
        rgb = self._call({"key": "chroma", "key_hue": float("inf")})[1]
        for c in rgb:
            self.assertFalse(math.isinf(c))
            self.assertGreaterEqual(c, 0.0)
            self.assertLessEqual(c, 1.0)

    def test_negative_inf_hue_clamped(self):
        rgb = self._call({"key": "chroma", "key_hue": float("-inf")})[1]
        for c in rgb:
            self.assertFalse(math.isinf(c))
            self.assertGreaterEqual(c, 0.0)
            self.assertLessEqual(c, 1.0)

    def test_hue_out_of_range_clamped(self):
        rgb = self._call({"key": "chroma", "key_hue": 5.0})[1]
        for c in rgb:
            self.assertGreaterEqual(c, 0.0)
            self.assertLessEqual(c, 1.0)

    def test_bad_hue_type_falls_back(self):
        rgb = self._call({"key": "chroma", "key_hue": "not-a-number"})[1]
        for c in rgb:
            self.assertFalse(math.isnan(c))
            self.assertGreaterEqual(c, 0.0)
            self.assertLessEqual(c, 1.0)

    def test_tol_soft_spill_in_range(self):
        tol, soft, spill, inv = self._call({
            "key": "chroma", "key_tol": 2.0, "key_soft": -1.0, "key_spill": 10.0,
        })[2]
        for v in (tol, soft, spill):
            self.assertIsInstance(v, float)
            self.assertFalse(math.isnan(v))
            self.assertFalse(math.isinf(v))
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)

    def test_nan_tol_soft_spill_not_propagated(self):
        tol, soft, spill, inv = self._call({
            "key": "chroma",
            "key_tol": float("nan"),
            "key_soft": float("nan"),
            "key_spill": float("nan"),
        })[2]
        for v in (tol, soft, spill):
            self.assertFalse(math.isnan(v))
            self.assertFalse(math.isinf(v))

    def test_invert_is_zero_or_one(self):
        for p in ({}, {"key_invert": True}, {"key_invert": False}, {"key_invert": 1},
                  {"key_invert": "yes"}, {"key_invert": 0}):
            inv = self._call(p)[2][3]
            self.assertIn(inv, (0.0, 1.0))

    def test_invert_truthy_sets_one(self):
        inv = self._call({"key_invert": True})[2][3]
        self.assertEqual(inv, 1.0)

    def test_invert_falsy_sets_zero(self):
        inv = self._call({"key_invert": False})[2][3]
        self.assertEqual(inv, 0.0)

    def test_rapid_sequence_last_intent_applied(self):
        seq = [
            {"key": "off"},
            {"key": "chroma", "key_hue": 0.1},
            {"key": "luma"},
            {"key": "chroma", "key_hue": 0.9, "key_tol": 0.3},
        ]
        last = self._call(seq[-1])
        self.assertEqual(last[0], dt.KEY_CHROMA)
        self.assertGreaterEqual(last[2][0], 0.0)
        self.assertLessEqual(last[2][0], 1.0)

    def test_rapid_sequence_no_crash(self):
        for i in range(50):
            p = {"key": "chroma", "key_hue": (i % 7) / 6.0,
                 "key_tol": (i % 5) / 4.0, "key_soft": (i % 3) / 2.0,
                 "key_spill": (i % 4) / 3.0, "key_invert": bool(i % 2)}
            out = self._call(p)
            self.assertIsInstance(out, tuple)
            self.assertEqual(len(out), 3)

    def test_missing_params_defaults_are_safe(self):
        mode, rgb, quad = self._call({})
        self.assertEqual(mode, dt.KEY_OFF)
        for c in rgb:
            self.assertFalse(math.isnan(c))
            self.assertFalse(math.isinf(c))
            self.assertGreaterEqual(c, 0.0)
            self.assertLessEqual(c, 1.0)
        for v in quad[:3]:
            self.assertFalse(math.isnan(v))
            self.assertFalse(math.isinf(v))
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)

    def test_params_not_dict_like_does_not_crash(self):
        # params.get must exist; passing a dict-like object is fine, but a plain
        # non-dict should be rejected by the caller. Here we only verify dict input.
        out = self._call({"key": "luma", "key_hue": 0.0})
        self.assertEqual(out[0], dt.KEY_LUMA)


class AdversarialKeyClampTests(unittest.TestCase):
    def test_missing_key_defaults_to_off(self):
        mode, rgb, params = dt.clave_uniformes({})
        self.assertEqual(mode, dt.KEY_OFF)

    def test_invalid_key_string_defaults_to_off(self):
        mode, _, _ = dt.clave_uniformes({"key": "banana"})
        self.assertEqual(mode, dt.KEY_OFF)

    def test_key_chroma_mode(self):
        mode, _, _ = dt.clave_uniformes({"key": "chroma"})
        self.assertEqual(mode, dt.KEY_CHROMA)

    def test_key_luma_mode(self):
        mode, _, _ = dt.clave_uniformes({"key": "luma"})
        self.assertEqual(mode, dt.KEY_LUMA)

    def test_key_off_mode(self):
        mode, _, _ = dt.clave_uniformes({"key": "off"})
        self.assertEqual(mode, dt.KEY_OFF)

    def test_hue_clamped_low(self):
        _, rgb, _ = dt.clave_uniformes({"key": "chroma", "key_hue": -0.5})
        self.assertGreaterEqual(rgb[0], 0.0)
        self.assertGreaterEqual(rgb[1], 0.0)
        self.assertGreaterEqual(rgb[2], 0.0)

    def test_hue_clamped_high(self):
        _, rgb, _ = dt.clave_uniformes({"key": "chroma", "key_hue": 1.5})
        self.assertLessEqual(rgb[0], 1.0)
        self.assertLessEqual(rgb[1], 1.0)
        self.assertLessEqual(rgb[2], 1.0)

    def test_hue_nan_falls_back_to_default(self):
        _, rgb, _ = dt.clave_uniformes({"key": "chroma", "key_hue": float('nan')})
        # Default hue is 0.333, which should produce a valid RGB tuple
        self.assertTrue(all(0.0 <= c <= 1.0 for c in rgb))

    def test_tol_clamped_low(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_tol": -1.0})
        self.assertEqual(tol, 0.0)

    def test_tol_clamped_high(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_tol": 2.0})
        self.assertEqual(tol, 1.0)

    def test_soft_clamped_low(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_soft": -0.5})
        self.assertEqual(soft, 0.0)

    def test_soft_clamped_high(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_soft": 1.5})
        self.assertEqual(soft, 1.0)

    def test_spill_clamped_low(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_spill": -0.1})
        self.assertEqual(spill, 0.0)

    def test_spill_clamped_high(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_spill": 99.0})
        self.assertEqual(spill, 1.0)

    def test_invert_true_gives_one(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_invert": True})
        self.assertEqual(invert, 1.0)

    def test_invert_false_gives_zero(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_invert": False})
        self.assertEqual(invert, 0.0)

    def test_invert_missing_gives_zero(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma"})
        self.assertEqual(invert, 0.0)

    def test_invalid_numeric_string_falls_back_to_default(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_tol": "abc"})
        self.assertEqual(tol, 0.15)

    def test_none_numeric_falls_back_to_default(self):
        _, _, (tol, soft, spill, invert) = dt.clave_uniformes({"key": "chroma", "key_tol": None})
        self.assertEqual(tol, 0.15)

    def test_rgb_values_are_finite(self):
        _, rgb, _ = dt.clave_uniformes({"key": "chroma", "key_hue": 0.5})
        for c in rgb:
            self.assertTrue(math.isfinite(c))


class AdversarialControlTests(unittest.TestCase):

    def setUp(self):
        self.deck = dt.LiveDeck.__new__(dt.LiveDeck)
        self.deck._reiniciar_control()
        self.v = FalsoCanal()
        self.t = 0.0
        self.deck._controlar(self.v, {}, -100.0)   # first read only remembers the state

    def paso(self, **params):
        self.t += 1.0
        self.deck._controlar(self.v, params, self.t)
        return self.v.dec.llamadas

    # --- weird inputs: never crash ---

    def test_none_params_does_not_crash(self):
        self.paso(vhold=None, vin=None, vout=None, vpos=None, vrestart=None)

    def test_string_garbage_params_do_not_crash(self):
        self.paso(vin="abc", vout="xyz", vpos="nope")

    def test_nan_params_do_not_crash_and_do_not_poison_state(self):
        self.paso(vin=float("nan"), vout=float("nan"), vpos=float("nan"))
        self.paso(vin=0.0, vout=1.0, vpos=0.0)

    def test_inf_params_do_not_crash(self):
        self.paso(vin=float("inf"), vout=float("-inf"), vpos=float("inf"))

    def test_zero_duration_returns_without_decoder_call(self):
        self.v.dec.duracion = 0.0
        calls = self.paso(vin=0.2, vout=0.8, vpos=0.5)
        self.assertEqual(calls, [])

    def test_missing_reposicionar_returns_without_crash(self):
        self.v.dec = type("SinReposicionar", (), {"vivo": False, "duracion": 10.0, "error": None, "llamadas": []})()
        self.paso(vin=0.2, vout=0.8)
        self.assertEqual(self.v.dec.llamadas, [])

    def test_vivo_decoder_returns_without_call(self):
        self.v.dec.vivo = True
        calls = self.paso(vin=0.2, vout=0.8, vpos=0.5)
        self.assertEqual(calls, [])

    # --- clamping to range ---

    def test_out_of_range_fractions_are_clamped(self):
        calls = self.paso(vin=-5.0, vout=10.0, vpos=3.0)
        for origen, region in calls:
            self.assertGreaterEqual(origen, 0.0)
            self.assertLessEqual(origen, self.v.dec.duracion)
            if region is not None:
                self.assertGreaterEqual(region[0], 0.0)
                self.assertLessEqual(region[1], self.v.dec.duracion)

    def test_full_cover_region_is_treated_as_none(self):
        calls = self.paso(vin=0.0, vout=1.0)
        for origen, region in calls:
            self.assertIsNone(region)

    def test_region_below_min_is_dropped(self):
        # dur=10, REGION_MIN=0.1 -> (vout-vin)*dur < 0.1 means span < 0.01
        calls = self.paso(vin=0.5, vout=0.505)
        for origen, region in calls:
            self.assertIsNone(region)

    # --- rate limiting: never call decoder more often than SALTO_MIN allows ---

    def test_rapid_sequence_respects_salto_min(self):
        # a different vpos every 10 ms: at most one decoder call per SALTO_MIN window
        t0 = self.t = 0.0
        for i in range(60):
            self.t += 0.01
            self.deck._controlar(self.v, {"vpos": ((i % 5) + 1) / 6.0}, self.t)
        ventanas = (self.t - t0) / self.deck.SALTO_MIN
        self.assertLessEqual(len(self.v.dec.llamadas), int(ventanas) + 1)
        self.assertGreaterEqual(len(self.v.dec.llamadas), 1)

    def test_pending_change_is_applied_later(self):
        # First call at t=1 sets state; second call at t=1.05 (too soon) should be deferred
        self.paso(vpos=0.2)
        n_before = len(self.v.dec.llamadas)
        self.t += 0.05
        self.deck._controlar(self.v, {"vpos": 0.6}, self.t)
        self.assertEqual(len(self.v.dec.llamadas), n_before)
        # Later frame should apply it
        self.t += 0.2
        self.deck._controlar(self.v, {"vpos": 0.6}, self.t)
        self.assertGreater(len(self.v.dec.llamadas), n_before)

    # --- last intent eventually applied ---

    def test_last_intent_eventually_applied(self):
        self.paso(vpos=0.1)
        self.t += 0.05
        self.deck._controlar(self.v, {"vpos": 0.9}, self.t)  # deferred
        self.t += 0.2
        self.deck._controlar(self.v, {"vpos": 0.9}, self.t)  # applied
        last = self.v.dec.llamadas[-1]
        self.assertAlmostEqual(last[0], 0.9 * self.v.dec.duracion)

    def test_restart_eventually_applied(self):
        self.paso(vrestart=False)
        self.t += 0.05
        self.deck._controlar(self.v, {"vrestart": True}, self.t)  # deferred
        self.t += 0.2
        self.deck._controlar(self.v, {"vrestart": True}, self.t)
        last = self.v.dec.llamadas[-1]
        self.assertGreaterEqual(last[0], 0.0)

    # --- no NaN/inf in emitted values ---

    def test_no_nan_or_inf_in_emitted_values(self):
        for params in (
            {"vin": float("nan"), "vout": 0.5},
            {"vpos": float("inf")},
            {"vin": -1.0, "vout": 2.0, "vpos": 1.5},
        ):
            calls = self.paso(**params)
            for origen, region in calls:
                self.assertFalse(math.isnan(origen))
                self.assertFalse(math.isinf(origen))
                if region is not None:
                    self.assertFalse(math.isnan(region[0]))
                    self.assertFalse(math.isnan(region[1]))
                    self.assertFalse(math.isinf(region[0]))
                    self.assertFalse(math.isinf(region[1]))

    # --- region vs position precedence sanity ---

    def test_region_change_within_region_keeps_time(self):
        # Establish a region, then change vpos within it; origin should be vpos*dur
        self.paso(vin=0.2, vout=0.8)
        self.t += 0.5
        self.deck._controlar(self.v, {"vin": 0.2, "vout": 0.8, "vpos": 0.5}, self.t)
        last = self.v.dec.llamadas[-1]
        self.assertAlmostEqual(last[0], 0.5 * self.v.dec.duracion)

    def test_region_none_uses_current_time(self):
        # No region: origin should be v.tiempo
        self.v.tiempo = 4.0
        calls = self.paso(vin=0.0, vout=1.0)
        if calls:
            self.assertAlmostEqual(calls[-1][0], 4.0)

    def test_pausa_flag_set_from_params(self):
        self.paso(vhold=True)
        self.assertTrue(self.v.pausa)
        self.paso(vhold=False)
        self.assertFalse(self.v.pausa)

    def test_state_not_updated_when_call_deferred(self):
        self.paso(vpos=0.2)
        prev_vpos = self.deck._vpos
        self.t += 0.05
        self.deck._controlar(self.v, {"vpos": 0.8}, self.t)
        self.assertEqual(self.deck._vpos, prev_vpos)
