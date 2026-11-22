import unittest
import shutil
import wave
import struct
import tempfile
import os

from song_analysis import analyze_song


class TestAnalyzeSong(unittest.TestCase):

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_analyze_song_with_pulses(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = os.path.join(tmpdir, "test.wav")
            sample_rate = 8000
            duration = 1.0
            num_samples = int(sample_rate * duration)

            # Generate samples: two 20ms pulses at 0.1s and 0.5s with amplitude 30000
            samples = [0] * num_samples
            pulse_duration_samples = int(0.02 * sample_rate)  # 20ms in samples

            # First pulse at 0.1s
            start_idx_1 = int(0.1 * sample_rate)
            for i in range(pulse_duration_samples):
                if start_idx_1 + i < num_samples:
                    samples[start_idx_1 + i] = 30000

            # Second pulse at 0.5s
            start_idx_2 = int(0.5 * sample_rate)
            for i in range(pulse_duration_samples):
                if start_idx_2 + i < num_samples:
                    samples[start_idx_2 + i] = 30000

            # Write WAV file
            with wave.open(wav_path, 'w') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(sample_rate)
                for sample in samples:
                    wav_file.writeframes(struct.pack('<h', sample))

            # Call analyze_song with bins=32
            result = analyze_song(wav_path, bins=32)

            # Verify duration is 1 second
            self.assertAlmostEqual(result['duration'], 1.0, places=2)

            # Verify waveform length is 32
            self.assertEqual(len(result['waveform']), 32)

            # Verify peaks > 0.8
            self.assertGreater(max(result['waveform']), 0.8)

            # Verify first and last bin are zero
            self.assertEqual(result['waveform'][0], 0)
            self.assertEqual(result['waveform'][-1], 0)

            # Verify two beat timestamps near 0.1 and 0.5 with tolerance 0.06
            beats = result['beats']
            self.assertEqual(len(beats), 2)

            # Sort beats to ensure consistent ordering
            beats_sorted = sorted(beats)

            # Check first beat near 0.1
            self.assertAlmostEqual(beats_sorted[0], 0.1, delta=0.06)

            # Check second beat near 0.5
            self.assertAlmostEqual(beats_sorted[1], 0.5, delta=0.06)

    @unittest.skipUnless(shutil.which("ffmpeg"), "ffmpeg required")
    def test_analyze_song_silence_no_beats(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = os.path.join(tmpdir, "silence.wav")
            sample_rate = 8000
            duration = 1.0
            num_samples = int(sample_rate * duration)

            # Generate all zeros (silence)
            samples = [0] * num_samples

            # Write WAV file
            with wave.open(wav_path, 'w') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(sample_rate)
                for sample in samples:
                    wav_file.writeframes(struct.pack('<h', sample))

            # Call analyze_song with bins=32
            result = analyze_song(wav_path, bins=32)

            # Verify no beats detected
            self.assertEqual(len(result['beats']), 0)

    def test_analyze_song_invalid_bins(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            wav_path = os.path.join(tmpdir, "invalid_bins.wav")
            sample_rate = 8000
            duration = 1.0
            num_samples = int(sample_rate * duration)

            # Generate simple silence WAV (content doesn't matter for invalid bins test)
            samples = [0] * num_samples

            # Write WAV file
            with wave.open(wav_path, 'w') as wav_file:
                wav_file.setnchannels(1)
                wav_file.setsampwidth(2)  # 16-bit
                wav_file.setframerate(sample_rate)
                for sample in samples:
                    wav_file.writeframes(struct.pack('<h', sample))

            # Call analyze_song with invalid bins=31 (minimum valid is 32)
            with self.assertRaises((ValueError, Exception)):
                analyze_song(wav_path, bins=31)


if __name__ == '__main__':
    unittest.main()
