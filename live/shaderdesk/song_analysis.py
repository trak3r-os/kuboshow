import subprocess
import struct
import tempfile

def analyze_song(path, bins=512):
    if type(bins) is not int or not (32 <= bins <= 2048):
        raise ValueError("Invalid bins")
    try:
        with tempfile.TemporaryFile() as buffer:
            subprocess.run(
                ["ffmpeg", "-nostdin", "-v", "error", "-i", str(path), "-t", "2700", "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", "pipe:1"],
                stdout=buffer, stderr=subprocess.DEVNULL, timeout=120, check=True
            )
            n = buffer.tell() // 2
            if n <= 0:
                raise ValueError("No data")
            buffer.seek(0)
            waveform = [0.0] * bins
            beats = []
            offset = 0
            prev_peak = 0.0
            last_beat_time = -1.0
            while True:
                data = buffer.read(320)
                if not data: break
                samples = list(struct.iter_unpack("<h", data))
                block_peak = 0.0
                for i, (s,) in enumerate(samples):
                    val = abs(s) / 32768.0
                    if val > block_peak: block_peak = val
                    idx = (offset + i) * bins // n
                    if idx < bins and val > waveform[idx]: waveform[idx] = val
                offset += len(data) // 2
                if block_peak > 0.12 and block_peak > prev_peak * 1.5:
                    t = offset / 8000.0
                    if t - last_beat_time >= 0.22 and len(beats) < 2048:
                        beats.append(t)
                        last_beat_time = t
                prev_peak = block_peak * 0.9 + prev_peak * 0.1
            beats.sort()
            return {"duration": n / 8000.0, "waveform": waveform, "beats": beats}
    except (OSError, subprocess.SubprocessError) as e:
        raise ValueError(str(e))
