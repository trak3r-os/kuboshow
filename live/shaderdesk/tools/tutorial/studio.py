"""Record a chapter: a throwaway desk, a real browser on a virtual screen, a pointer that can be followed and a voice.

A chapter calls say() and then does what the sentence talks about. say() waits for the previous sentence, so picture and
voice stay together; the voice is mixed in afterwards at the exact moments say() returned."""
import ast
import hashlib
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(ROOT)]
SCALE = 1.5
UI = (1280, 656)                                   # the desk, in CSS pixels
FRAME = (1920, 1080)                               # the video: the desk at SCALE and the caption strip under it
RATE = 22050                                       # of the voice
GAP = .28                                          # silence between two sentences
SPOKEN = (("KuboShow", "Koobo show"), ("MP4s", "M P 4 files"), ("MP4", "M P 4"), ("OSC", "O S C"), ("XY", "X Y"), ("BPM", "B P M"),
          ("QR", "Q R"), ("fps", "frames per second"), ("HDMI", "H D M I"), ("LFO", "L F O"), ("GPIO", "G P I O"),
          ("PIN", "pin"), ("DMX", "D M X"), ("Pi ", "pie "), ("Pi.", "pie."), ("Pi,", "pie,"), ("Ctrl", "Control"), ("3D", "3 D"),
          ("ISF", "I S F"), ("/touch", "slash touch"), ("/game", "slash game"), ("/draw", "slash draw"), ("/facade", "slash facade"))


def spoken(text):
    for written, said in SPOKEN:
        text = text.replace(written, said)
    return text


def sentences(source):
    """Every text a chapter passes to say(), read from its source so that the voice is ready before the recording."""
    return [node.args[0].value for node in ast.walk(ast.parse(source))
            if isinstance(node, ast.Call) and getattr(node.func, "attr", "") == "say"]


class Voice:
    """Piper speech, one WAV per sentence, kept between runs."""

    def __init__(self, piper, model, cache, pace=1.0):
        self.piper, self.model, self.cache, self.pace = piper, Path(model), Path(cache), pace
        self.cache.mkdir(parents=True, exist_ok=True)

    def path(self, text):
        key = f"{self.model.name}|{self.pace}|{spoken(text)}"
        return self.cache / (hashlib.sha1(key.encode()).hexdigest()[:16] + ".wav")

    def prepare(self, texts):
        for text in texts:
            if len(text) > 185:
                raise ValueError(f"Too long for two caption lines ({len(text)}): {text}")
        missing = [text for text in dict.fromkeys(texts) if not self.path(text).exists()]
        for first in range(0, len(missing), 12):               # loading the voice takes longer than a sentence: several per run
            some = missing[first:first + 12]
            with tempfile.TemporaryDirectory(dir=self.cache) as fresh:
                subprocess.run([self.piper, "-m", str(self.model), "-d", fresh, "--length-scale", str(self.pace)],
                               input="".join(spoken(text) + "\n" for text in some), text=True, check=True, capture_output=True)
                made = sorted(Path(fresh).glob("*.wav"), key=lambda path: int(path.stem))
                if len(made) != len(some):
                    raise RuntimeError(f"Piper wrote {len(made)} files for {len(some)} sentences")
                for text, path in zip(some, made):
                    path.rename(self.path(text))

    def samples(self, text):
        with wave.open(str(self.path(text))) as sound:
            assert sound.getframerate() == RATE, sound.getframerate()
            data = np.frombuffer(sound.readframes(sound.getnframes()), np.int16).astype(np.float32) / 32768
        loud = np.flatnonzero(np.abs(data) > .008)
        return data[max(0, loud[0] - 300):loud[-1] + 1200] if len(loud) else data


class Studio:
    """The desk, the browser and the recorder of one chapter. Use it as a context manager."""

    def __init__(self, playwright, voice, work, view="basic", seed=None, simulate=True, rehearse=False):
        self.playwright, self.voice, self.work, self.view = playwright, voice, Path(work), view
        self.seed, self.simulate, self.rehearse = seed, simulate, rehearse
        self.spoken, self.free, self.began, self.children, self.errors = [], 0.0, None, [], []
        self.pos = (640, 330)
        self.block = "center"                      # where show() leaves a control it had to scroll to

    # ----------------------------------------------------------------------------------------------- life
    def __enter__(self):
        self.work.mkdir(parents=True, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory()
        try:
            self._desk()
            self._browser()
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_):
        if getattr(self, "context", None):
            self.context.close()
        for child in reversed(self.children):
            if child.poll() is None:
                child.terminate()
                try:
                    child.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    child.kill()
        self.temp.cleanup()

    def _desk(self):
        data = Path(self.temp.name, "desk")
        data.mkdir()
        if self.seed:
            self.seed(data)
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        self.url = f"http://127.0.0.1:{port}"
        log = open(self.work / "desk.log", "w")
        self.children.append(subprocess.Popen(
            [sys.executable, str(HERE / "quiet_desk.py"), "--mesa", "--mode", "640x360", "--port", str(port), "--data", str(data),
             *(["--simulate"] if self.simulate else [])],
            env=dict(os.environ, LIBGL_ALWAYS_SOFTWARE="1", LP_NUM_THREADS="4", PYTHONDONTWRITEBYTECODE="1"), stdout=log, stderr=log))
        for _ in range(200):
            try:
                urlopen(self.url + "/api/state", timeout=.5).close()
                return
            except (URLError, OSError):
                time.sleep(.1)
        raise RuntimeError("The desk did not start: " + str(self.work / "desk.log"))

    def _browser(self):
        read, write = os.pipe()
        width, height = round(UI[0] * SCALE), round(UI[1] * SCALE)
        self.children.append(subprocess.Popen(
            ["Xvfb", "-displayfd", str(write), "-screen", "0", f"{width}x{height}x24", "-nolisten", "tcp"],
            pass_fds=(write,), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
        os.close(write)
        with os.fdopen(read) as ready:
            self.display = ":" + ready.readline().strip()
        profile = Path(self.temp.name, "profile")
        (profile / "Default").mkdir(parents=True)
        # Under Playwright's flags autofill studies every field again on each refresh, slower each time, until the browser stalls.
        (profile / "Default" / "Preferences").write_text(json.dumps({"autofill": {
            "enabled": False, "profile_enabled": False, "credit_card_enabled": False}}))
        self.context = self.playwright.chromium.launch_persistent_context(
            str(profile), headless=False, no_viewport=True,
            ignore_default_args=["--enable-automation"],
            args=["--kiosk", "--window-position=0,0", f"--window-size={UI[0]},{UI[1]}", f"--force-device-scale-factor={SCALE}",
                  "--hide-scrollbars=false", "--disable-infobars", "--no-first-run", "--disable-features=Translate"],
            env=dict(os.environ, DISPLAY=self.display, LC_ALL="en_GB.UTF-8"), locale="en-GB")
        self.page = self.context.pages[0]
        self.page.set_default_timeout(6000 if self.rehearse else 15000)
        self.page.on("pageerror", lambda error: self.errors.append(str(error)))
        self.page.add_init_script("try { localStorage.setItem('desk.view', '%s') } catch (_) {}" % self.view)
        self.page.add_init_script(path=str(HERE / "overlay.js"))

    def open(self, path="/", ready="typeof App !== 'undefined' && App.panels.length && App.state"):
        self.page.goto(self.url + path)
        self.page.wait_for_function("window.Tut")
        if ready:
            self.page.wait_for_function(ready)
        size = self.page.evaluate("[innerWidth, innerHeight, devicePixelRatio]")
        assert size == [*UI, SCALE], f"the window is {size}"

    # ----------------------------------------------------------------------------------------------- recording
    def roll(self, over, title, lines):
        """Start recording, on the title card."""
        self.page.evaluate("([o, t, l]) => Tut.card(o, t, l, true)", [over, title, lines])
        if self.rehearse:
            for old in self.work.glob("r[0-9]*.jpg"):
                old.unlink()
            self.began = self.free = time.monotonic()
            return
        self.page.evaluate("Tut.mark(true)")
        self.raw = self.work / "raw.mkv"
        self.recorder = subprocess.Popen(
            ["ffmpeg", "-y", "-loglevel", "error", "-thread_queue_size", "512", "-f", "x11grab", "-draw_mouse", "0", "-framerate", "30",
             "-video_size", f"{round(UI[0] * SCALE)}x{round(UI[1] * SCALE)}", "-i", self.display,
             "-c:v", "libx264", "-preset", "ultrafast", "-crf", "10", "-pix_fmt", "yuv444p", str(self.raw)],
            stdin=subprocess.PIPE, stderr=open(self.work / "record.log", "w"))
        self.children.append(self.recorder)
        for _ in range(100):
            if self.raw.exists() and self.raw.stat().st_size > 20000:
                break
            time.sleep(.05)
        time.sleep(1.2)
        self.page.evaluate("Tut.mark(false)")
        self.began = time.monotonic()
        self.free = self.began + .5

    def now(self):
        return time.monotonic() - self.began

    def cut(self):
        """Stop recording after the last sentence."""
        if self.rehearse:
            return self._still()
        self.quiet(1.0)
        self.length = self.now()
        self.recorder.communicate(b"q", timeout=60)
        (self.work / "say.json").write_text(json.dumps({"length": self.length, "say": self.spoken}, indent=1))

    # ----------------------------------------------------------------------------------------------- voice
    def say(self, text):
        """Speak once the previous sentence has ended; the actions after it happen while it is heard."""
        if self.rehearse:
            self._still()
            self.spoken.append({"text": text})
            return 0.0
        self.wait(max(0, self.free - time.monotonic()))
        start = self.now()
        seconds = len(self.voice.samples(text)) / RATE
        self.spoken.append({"at": start, "for": seconds, "text": text})
        self.free = time.monotonic() + seconds + GAP
        return seconds

    def _still(self):
        self.page.wait_for_timeout(250)
        self.page.screenshot(path=self.work / f"r{len(self.spoken):02d}.jpg", type="jpeg", quality=70)

    def quiet(self, extra=0.0):
        """Wait for the end of the sentence and a little more, or until a little before it."""
        self.wait(max(0, self.free - time.monotonic()) + extra)

    def wait(self, seconds):
        if self.rehearse:
            seconds = min(seconds, .5)
        if seconds > 0:
            self.page.wait_for_timeout(seconds * 1000)

    # ----------------------------------------------------------------------------------------------- pointer
    def find(self, target, name=None, **kw):
        """A locator, a CSS selector, or a role and a name."""
        if name is not None:
            found = self.page.get_by_role(target, name=name, **kw)
        else:
            found = self.page.locator(target) if isinstance(target, str) else target
        return found.filter(visible=True).first

    def show(self, target, block=None):
        """Scroll a control into view smoothly, if it is not all in view already."""
        target = self.find(target)
        moved = target.evaluate("""(e, block) => {
            const phone = window !== window.top, r = e.getBoundingClientRect(), top = phone ? 0 : 64, low = innerHeight - (phone ? 0 : 12);
            let seen = r.top >= top && r.bottom <= low;
            for (let p = e.parentElement; p && seen; p = p.parentElement) {
              const o = getComputedStyle(p).overflowY; if (o !== 'auto' && o !== 'scroll') continue;
              const b = p.getBoundingClientRect(); seen = r.top >= b.top - 1 && r.bottom <= b.bottom + 1;
            }
            if (!seen) { e.style.scrollMarginBlock = '70px 16px'; e.scrollIntoView({ block, inline: 'nearest', behavior: 'smooth' }); }
            return !seen;
        }""", block or self.block)
        if moved:
            last = None
            for _ in range(40):
                box = target.bounding_box()
                if box == last:
                    break
                last = box
                self.page.wait_for_timeout(70)

    def glide(self, x, y, seconds=None):
        distance = ((x - self.pos[0]) ** 2 + (y - self.pos[1]) ** 2) ** .5
        seconds = .1 if self.rehearse else seconds if seconds is not None else min(.9, .28 + distance / 1600)
        self.page.evaluate("([x, y, ms]) => Tut.glide(x, y, ms)", [x, y, seconds * 1000])
        began, (fx, fy) = time.monotonic(), self.pos
        while True:
            p = min(1, (time.monotonic() - began) / max(.01, seconds))
            e = 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2
            self.page.mouse.move(fx + (x - fx) * e, fy + (y - fy) * e)
            if p >= 1:
                break
            self.page.wait_for_timeout(35)
        self.pos = (x, y)

    def over(self, target, name=None, at=(.5, .5), **kw):
        target = self.find(target, name, **kw)
        target.wait_for(state="visible")
        self.show(target)
        box = target.bounding_box()
        self.glide(box["x"] + box["width"] * at[0], box["y"] + box["height"] * at[1])
        return target

    def click(self, target, name=None, at=(.5, .5), after=.35, **kw):
        target = self.over(target, name, at, **kw)
        self.page.wait_for_timeout(90)
        self.page.evaluate("Tut.tap()")
        self.page.mouse.down()
        self.page.wait_for_timeout(60)
        self.page.mouse.up()
        self.wait(after)
        return target

    def press(self, target, name=None, seconds=1.0, **kw):
        """Hold a button down."""
        self.over(target, name, **kw)
        self.page.evaluate("Tut.tap()")
        self.page.mouse.down()
        self.wait(seconds)
        self.page.mouse.up()

    def drag(self, start, end, seconds=1.0, hold=.12, release=True):
        """Drag between two points of the window."""
        self.glide(*start)
        self.page.evaluate("Tut.tap()")
        self.page.mouse.down()
        self.wait(hold)
        began = time.monotonic()
        while True:
            p = min(1, (time.monotonic() - began) / seconds)
            e = p * p * (3 - 2 * p)
            x, y = start[0] + (end[0] - start[0]) * e, start[1] + (end[1] - start[1]) * e
            self.page.mouse.move(x, y)
            self.page.evaluate("([x, y]) => Tut.at(x, y)", [x, y])
            if p >= 1:
                break
            self.page.wait_for_timeout(25)
        self.pos = end
        if release:
            self.page.mouse.up()

    def slide(self, target, name=None, to=.8, seconds=1.1, **kw):
        """Move a slider from where it is to a fraction of its length."""
        target = self.find(target, name, **kw)
        self.show(target)
        box = target.bounding_box()
        here = target.evaluate("e => (e.value - (e.min || 0)) / ((e.max || 100) - (e.min || 0))")
        thumb = 16
        x = lambda part: box["x"] + thumb / 2 + (box["width"] - thumb) * part  # noqa: E731
        y = box["y"] + box["height"] / 2
        self.drag((x(here), y), (x(to), y), seconds)

    def ring(self, *targets, seconds=2.6):
        """Circle up to three controls, or fixed boxes of the window. The rings follow them and go away by themselves."""
        found = []
        for target in targets:
            if isinstance(target, dict):
                found.append(target)
                continue
            target = self.find(target)
            self.show(target)
            element = target.element_handle()
            found.append(element if element.owner_frame() == self.page.main_frame else target.bounding_box())
        self.page.evaluate("([t, ms]) => Tut.rings(t, ms)", [found, seconds * 1000])

    def wall(self, on=True, at=None):
        """Show the projector's picture in a column on the right, or at (x, y, width) over the panel."""
        x, y, width = at or (UI[0] - 280, 78, 266)
        self.page.evaluate("([x, y, w, c]) => Tut.wall(x, y, w, c)", [x, y, width if on else 0, at is None])
        self.wait(.5)

    def unring(self):
        self.page.evaluate("Tut.rings([], 0)")

    def type(self, text, each=.06):
        self.page.keyboard.type(text, delay=each * 1000)

    def keys(self, *names, press=None, seconds=1.6):
        """Show keys on screen and press them."""
        self.page.evaluate("([n, ms]) => Tut.keys(n, ms)", [list(names), seconds * 1000])
        self.wait(.25)
        self.page.keyboard.press(press or "+".join(names).replace("Ctrl", "Control"))

    def scroll(self, distance, seconds=1.0):
        """Turn the wheel where the pointer is."""
        steps = max(1, round(seconds / .03))
        for _ in range(steps):
            self.page.mouse.wheel(0, distance / steps)
            self.page.wait_for_timeout(30)

    def panel(self, name, after=.7):
        """Open a panel from the left bar, as a person would."""
        self.click(self.page.locator("#rail button", has_text=re.compile(rf"^\s*{re.escape(name)}\s*$", re.I)), after=after)

    def uncard(self):
        self.page.evaluate("Tut.uncard()")
        self.wait(.45)

    def card(self, over, title, lines=()):
        self.page.evaluate("([o, t, l]) => Tut.card(o, t, l, false)", [over, title, list(lines)])


# --------------------------------------------------------------------------------------------------- finishing
def first_frame(raw):
    """The time of the first frame after the magenta mark."""
    small = subprocess.run(["ffmpeg", "-loglevel", "error", "-t", "15", "-i", str(raw), "-vf", "scale=16:8", "-f", "rawvideo",
                            "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    frames = np.frombuffer(small, np.uint8).reshape(-1, 8, 16, 3).astype(int)
    marked = (frames[..., 0] > 180) & (frames[..., 1] < 90) & (frames[..., 2] > 180)
    whole = np.flatnonzero(marked.all(axis=(1, 2)))
    if not len(whole):
        raise RuntimeError("The recording has no start mark")
    return (whole[-1] + 1) / 30


def clock(seconds):
    return f"{int(seconds // 3600)}:{int(seconds // 60 % 60):02d}:{seconds % 60:05.2f}"


def captions(said, path):
    """Burnt-in captions, on the strip under the desk."""
    strip = FRAME[1] - round(UI[1] * SCALE)
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {FRAME[0]}
PlayResY: {FRAME[1]}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: C,Noto Sans,34,&H00F4F7FA,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,96,100,0,0,1,0,0,5,60,60,0,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    y = FRAME[1] - strip // 2
    rows = []
    for index, one in enumerate(said):
        end = one["at"] + one["for"] + .5
        if index + 1 < len(said):
            end = min(end, said[index + 1]["at"])
        rows.append(f"Dialogue: 0,{clock(one['at'])},{clock(end)},C,,0,0,0,,{{\\pos({FRAME[0] // 2},{y})}}{one['text']}")
    Path(path).write_text(head + "\n".join(rows) + "\n", encoding="utf-8")


def finish(work, voice, out, crf=27):
    """Cut the recording at its mark, add the voice and the captions."""
    work, notes = Path(work), json.loads(Path(work, "say.json").read_text())
    sound = np.zeros(int((notes["length"] + 1) * RATE), np.float32)
    for one in notes["say"]:
        data, at = voice.samples(one["text"]), int(one["at"] * RATE)
        sound[at:at + len(data)] += data[:len(sound) - at]
    with wave.open(str(work / "voice.wav"), "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(RATE)
        file.writeframes((np.clip(sound, -1, 1) * 32767).astype(np.int16).tobytes())
    captions(notes["say"], work / "captions.ass")
    part = Path(out).with_suffix(".part.mp4")
    subprocess.run(
        ["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{first_frame(work / 'raw.mkv'):.3f}", "-i", "raw.mkv", "-i", "voice.wav",
         "-t", f"{notes['length']:.2f}", "-map", "0:v", "-map", "1:a",
         "-vf", f"pad={FRAME[0]}:{FRAME[1]}:0:0:color=0x05070a,subtitles=captions.ass,format=yuv420p",
         "-af", "loudnorm=I=-17:TP=-2:LRA=9,aresample=48000", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
         "-g", "300", "-c:a", "aac", "-b:a", "72k", "-ac", "1", "-movflags", "+faststart", str(part.resolve())],
        cwd=work, check=True)
    part.rename(out)
    return notes["length"]
