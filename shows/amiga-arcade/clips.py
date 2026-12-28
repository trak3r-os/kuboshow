"""Makes the short loops of Amiga Arcade from the recordings in clips-raw/ (800x600, already cut to the picture):

    python3 clips.py            clips/aa_<name>.mp4 (320x256, no sound) and the two 2x2 atlases of the monitor wall
    python3 clips.py mi1 talk   only those (and the atlases again)

Best part of each recording: start and seconds in CUTS, chosen by looking at the frames.
"""
import subprocess
import sys
from pathlib import Path

from programs import PROGRAMS

HERE = Path(__file__).resolve().parent
RAW, OUT = HERE / "clips-raw", HERE / "clips"
CUTS = {            # name: (start, seconds)
    "talk": (20, 14),           # the dir listing and "Shall we play?"
    "mi1": (27, 14),            # the island and the title
    "requiem": (15, 13),        # the face, the book, butterflies
    "bass": (30, 13),           # red city, then the street
    "settlers": (8, 14),        # sunrise over the forest, the rider
    "circle": (47, 13),         # The Black Lotus presents
    "worms": (12, 12),          # Team17 fire, the worm with the bazooka, the menu
    "arla": (28, 13),           # the stick man walks into the plasma
    "cyber": (43, 13),          # the earth, the ships
    "concrete": (37, 12),       # golden particles
}
# the monitor wall: two atlases of four; the black bands of each program are cut away (keeping 4:3)
WALL = (("mi1", "bass", "settlers", "worms"), ("requiem", "circle", "cyber", "arla"))
ENC = ["-an", "-c:v", "libx264", "-preset", "slow", "-pix_fmt", "yuv420p", "-r", "25", "-g", "50", "-movflags", "+faststart"]


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *map(str, args)], check=True)


def cut(name):
    start, seconds = CUTS[name]
    ffmpeg("-ss", start, "-i", RAW / (name + ".ts"), "-t", seconds, "-vf", "scale=320:256:flags=lanczos,setsar=1",
           *ENC, "-crf", "21", OUT / ("aa_%s.mp4" % name))


def atlas(tag, names, seconds=12):
    """names[0..3] = top left, top right, bottom left, bottom right."""
    bands = {p["key"]: (p["band_top"], p["band_bottom"]) for p in PROGRAMS}
    inputs, chain = [], []
    for i, n in enumerate(names):
        top, bottom = bands[n]
        keep = 1 - top - bottom
        inputs += ["-stream_loop", "-1", "-i", OUT / ("aa_%s.mp4" % n)]
        chain.append("[%d:v]setpts=PTS-STARTPTS,crop=iw*%.3f:ih*%.3f:iw*%.3f:ih*%.3f,scale=320:256:flags=lanczos,setsar=1[v%d]"
                     % (i, keep, keep, (1 - keep) / 2, top, i))
    chain.append("[v0][v1][v2][v3]xstack=inputs=4:layout=0_0|320_0|0_256|320_256[v]")
    ffmpeg(*inputs, "-filter_complex", ";".join(chain), "-map", "[v]", "-t", seconds, *ENC, "-crf", "22",
           OUT / ("aa_wall_%s.mp4" % tag))


def main(only):
    OUT.mkdir(exist_ok=True)
    for name in only or CUTS:
        if (RAW / (name + ".ts")).exists() and name in CUTS:
            cut(name)
            print("aa_%s.mp4" % name)
        else:
            print("no recording or no cut for", name)
    for tag, names in zip("ab", WALL):
        atlas(tag, names)
        print("wall", tag, names)


if __name__ == "__main__":
    main(sys.argv[1:])
