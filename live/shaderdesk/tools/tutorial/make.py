#!/usr/bin/env python3
"""Record the video tutorial of the web interface: docs/video/*.mp4.

    python3 tools/tutorial/make.py --voice ~/voices/en_US-ljspeech-high.onnx            # every chapter
    python3 tools/tutorial/make.py --voice … --only 4,6 --out /tmp/try                    # two of them

Each chapter starts its own desk (Mesa, simulated inputs, empty data folder), drives the real interface in Chromium on a
virtual screen and records it. Needs Playwright with Chromium, NumPy, Xvfb, ffmpeg with libass, the Noto Sans font and
Piper (https://github.com/OHF-Voice/piper1-gpl) with a voice; the published videos use "ljspeech" (public domain).
A chapter is a file cNN_name.py with TITLE, LINES (for its title card) and play(studio); see studio.py."""
import argparse
import importlib
import shutil
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.dont_write_bytecode = True

CHAPTERS = sorted(path.stem for path in HERE.glob("c[0-9][0-9]_*.py"))


def record(name, voice, work, out, crf, rehearse=False):
    from playwright.sync_api import sync_playwright
    chapter = importlib.import_module(name)
    number = int(name[1:3])
    texts = studio.sentences(Path(HERE, name + ".py").read_text(encoding="utf-8"))
    if not rehearse:
        voice.prepare(texts)
    with sync_playwright() as playwright:
        with studio.Studio(playwright, voice, work, view=getattr(chapter, "VIEW", "basic"), seed=getattr(chapter, "seed", None),
                           simulate=getattr(chapter, "SIMULATE", True), rehearse=rehearse) as desk:
            if hasattr(chapter, "before"):
                chapter.before(desk)
            if desk.page.url == "about:blank":
                desk.open()
            desk.wait(1.5)
            desk.roll(f"KuboShow Live tutorial · {number} of {len(CHAPTERS)}", chapter.TITLE, chapter.LINES)
            try:
                chapter.play(desk)
            except Exception:
                desk.page.screenshot(path=Path(work, "failed.png"))
                raise
            desk.quiet(.4)
            following = [other for other in CHAPTERS if other > name]
            if following:
                desk.card("Next chapter", importlib.import_module(following[0]).TITLE)
                desk.wait(2.2)
            desk.cut()
        if desk.errors:
            print(name, "page errors:", *desk.errors, sep="\n  ")
    if rehearse:
        print(name, "rehearsed:", len(desk.spoken), "sentences, stills in", work)
        return
    seconds = studio.finish(work, voice, out, crf)
    print(f"{out.name}: {seconds // 60:.0f}:{seconds % 60:02.0f}, {out.stat().st_size / 1e6:.1f} MB", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--voice", required=True, help="Piper voice (.onnx, with its .json beside it)")
    parser.add_argument("--piper", default=shutil.which("piper") or "piper")
    parser.add_argument("--out", type=Path, default=HERE.parents[3] / "docs" / "video")
    parser.add_argument("--only", default="", help="chapter numbers, separated by commas")
    parser.add_argument("--work", type=Path, default=Path(tempfile.gettempdir(), "kuboshow-tutorial"), help="recordings and voice cache")
    parser.add_argument("--crf", type=int, default=27)
    parser.add_argument("--voice-only", action="store_true", help="only synthesise the sentences that are missing")
    parser.add_argument("--rehearse", action="store_true", help="run the clicks without voice or video; one still per sentence")
    args = parser.parse_args()
    global studio                                              # here, so that --help works without its packages
    import studio
    args.out.mkdir(parents=True, exist_ok=True)
    wanted = {int(number) for number in args.only.split(",") if number}
    voice = studio.Voice(args.piper, args.voice, args.work / "voice")
    chosen = [name for name in CHAPTERS if not wanted or int(name[1:3]) in wanted]
    if args.voice_only:
        voice.prepare([text for name in chosen for text in studio.sentences(Path(HERE, name + ".py").read_text(encoding="utf-8"))])
        return
    for name in chosen:
        began = time.time()
        record(name, voice, args.work / name, args.out / (name[1:].replace("_", "-") + ".mp4"), args.crf, args.rehearse)
        print(f"  ({time.time() - began:.0f} s to make)", flush=True)


if __name__ == "__main__":
    main()
