import unittest

import adc_ads1115 as adc


class TestAds1115(unittest.TestCase):
    def test_config_word_single_shot(self):
        w = adc.config_word(0)
        self.assertEqual(w >> 15, 1)                 # OS: start a conversion
        self.assertEqual((w >> 12) & 7, 4)           # MUX: AIN0 vs GND
        self.assertEqual((w >> 9) & 7, 1)            # PGA: +-4.096 V
        self.assertEqual((w >> 8) & 1, 1)            # MODE: single shot
        self.assertEqual((w >> 5) & 7, 4)            # DR: 128 SPS
        self.assertEqual(w & 3, 3)                   # comparator disabled

    def test_config_channels(self):
        self.assertEqual([(adc.config_word(c) >> 12) & 7 for c in range(4)], [4, 5, 6, 7])
        with self.assertRaises(ValueError):
            adc.config_word(4)
        with self.assertRaises(ValueError):
            adc.config_word(-1)

    def test_config_bytes(self):
        self.assertEqual(adc.config_bytes(1), bytes([0x01, adc.config_word(1) >> 8, adc.config_word(1) & 0xFF]))

    def test_raw_to_unit(self):
        self.assertEqual(adc.raw_to_unit(0), 0.0)
        self.assertEqual(adc.raw_to_unit(-50), 0.0)            # noise below ground
        self.assertAlmostEqual(adc.raw_to_unit(int(3.3 / 4.096 * 32767)), 1.0, places=3)
        self.assertEqual(adc.raw_to_unit(32767), 1.0)          # clamped above vref
        self.assertAlmostEqual(adc.raw_to_unit(int(1.65 / 4.096 * 32767)), 0.5, places=3)

    def test_decode_conversion(self):
        self.assertEqual(adc.decode_raw(bytes([0x7F, 0xFF])), 32767)
        self.assertEqual(adc.decode_raw(bytes([0x80, 0x00])), -32768)
        self.assertEqual(adc.decode_raw(bytes([0x01, 0x00])), 256)
        with self.assertRaises(ValueError):
            adc.decode_raw(b"\x00")


if __name__ == "__main__":
    unittest.main()
