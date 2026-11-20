import math

class MidiText:
    def __init__(self, text="GO"):
        self.text = text
        self.status = None
        self.pending = []

    def feed(self, data: bytes) -> dict:
        result = {}
        for b in data:
            if b >= 248:
                continue
            if 240 <= b <= 247:
                self.status = None
                self.pending = []
                continue
            if 128 <= b <= 239:
                self.status = b
                self.pending = []
                continue
            if self.status is None:
                continue
            self.pending.append(b)
            expected = 1 if (self.status & 0xF0) in (0xC0, 0xD0) else 2
            if len(self.pending) >= expected:
                status = self.status
                vals = self.pending[:expected]
                self.pending = []
                if 0xB0 <= status <= 0xBF:
                    if vals[0] == 1:
                        result["hue"] = vals[1] / 127.0
                    elif vals[0] == 2:
                        result["speed"] = 3 * vals[1] / 127.0
                elif 0x90 <= status <= 0x9F:
                    if vals[0] == 60 and vals[1] > 0:
                        result["text"] = self.text
        return result


def pcm_level(samples, gain):
    if not samples:
        return {}
    mean_sq = sum(x * x for x in samples) / len(samples)
    return {"level": min(1, math.sqrt(mean_sq) / 32768 * gain)}
