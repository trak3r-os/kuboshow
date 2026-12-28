import subprocess, sys, os, numpy as np
fx, src, dst = sys.argv[1:4]; N = 320 * 256; R = N + 1024 + 1024 + 4
raw = np.memmap(src, np.uint8, "r"); n = len(raw) // R; assert n and len(raw) % R == 0
p = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "320x256", "-r", "25", "-i", "-", "-vf", "scale=640:480:flags=lanczos,setsar=1",
  "-c:v", "libx264", "-preset", "medium", "-crf", "17", "-pix_fmt", "yuv420p", "-g", "50", "-movflags", "+faststart", "-threads", "2", dst], stdin=subprocess.PIPE)
rgb = lambda b: np.frombuffer(bytes(b), ">u4").astype(np.uint32)
split = lambda v: np.stack([v >> 16 & 255, v >> 8 & 255, v & 255], -1).astype(np.uint8)
means = []
for i in range(n):
    f = raw[i * R:(i + 1) * R]; ix = np.asarray(f[:N]).reshape(256, 320); im = split(rgb(f[N:N + 1024]))[ix]
    if f[-1]:  # colour 0 comes from the copper list, line by line
        im = np.where((ix == 0)[..., None], split(rgb(f[N + 1024:N + 2048]))[:, None, :], im)
    means.append(im.mean()); p.stdin.write(im.tobytes())
p.stdin.close(); assert p.wait() == 0
d = np.abs(np.diff(means)); print(fx, "frames", n, "brightness %.0f..%.0f" % (min(means), max(means)), os.path.getsize(dst) // 1024, "KB")
