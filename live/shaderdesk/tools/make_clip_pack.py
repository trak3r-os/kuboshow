#!/usr/bin/env python3
"""Gather baked clips into a pack for the clip gallery.

Usage: python3 -I tools/make_clip_pack.py BAKED SHADERS OUT --pack ID --name NAME [--author A] [--license L] [--url U]

BAKED is an output folder of render_loop_clips.py, or a folder of them. SHADERS holds the sources, whose
header gives each title and link. OUT gets the MP4s, posters/<stem>.jpg and packs/<ID>.json, the layout of
the Desk's media folder. Clips that are dark, do not move or jump at the seam stay out and are listed."""
import argparse
import json
import os
import re
import shutil
from pathlib import Path

DARK, STILL, JUMP = 0.02, 0.0002, 1.5


def reject(row):
    """Why a clip stays out, or an empty string."""
    if "error" in row:
        return row["error"]
    if row["mean"] < DARK:
        return "dark"
    if row["motion"] < STILL:
        return "does not move"
    if row["seam"] > JUMP:
        return "jumps at the seam"
    return ""


def header(source):
    title = re.search(r"^// (.+)$", source, re.M)
    url = re.search(r"https?://\S+", source.split("precision", 1)[0])
    return (title.group(1).strip() if title else "", url.group(0) if url else "")


def collection(ident):
    match = re.match(r"gs_(.+?)_\d+_", ident)
    return match.group(1).replace("_", " ").capitalize() if match else "Showcase"


def gather(baked, shaders, out, pack, info):
    clips, left_out = {}, []
    (out / "posters").mkdir(parents=True, exist_ok=True)
    (out / "packs").mkdir(exist_ok=True)
    for report in sorted(baked.rglob("report.jsonl")):
        for line in report.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            ident, why = row["id"], reject(row)
            if why:
                left_out.append((ident, why))
                continue
            for source, target in ((report.parent / f"{ident}.mp4", out / f"{ident}.mp4"),
                                   (report.parent / "posters" / f"{ident}.jpg", out / "posters" / f"{ident}.jpg")):
                if not target.exists() or target.stat().st_size != source.stat().st_size:
                    target.unlink(missing_ok=True)
                    try:
                        os.link(source, target)
                    except OSError:
                        shutil.copyfile(source, target)
            title, url = header((shaders / f"{ident}.glsl").read_text(encoding="utf-8"))
            clips[f"{ident}.mp4"] = {"title": title, "collection": collection(ident), "url": url}
    document = {**{k: v for k, v in info.items() if v}, "clips": clips}
    (out / "packs" / f"{pack}.json").write_text(json.dumps(document, ensure_ascii=False, indent=1) + "\n",
                                                encoding="utf-8")
    return clips, left_out


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("baked", type=Path)
    parser.add_argument("shaders", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--pack", required=True)
    parser.add_argument("--name", required=True)
    for key in ("author", "license", "url"):
        parser.add_argument("--" + key, default="")
    args = parser.parse_args()
    clips, left_out = gather(args.baked, args.shaders, args.out, args.pack,
                             {k: getattr(args, k) for k in ("name", "author", "license", "url")})
    for ident, why in left_out:
        print(f"left out {ident}: {why}")
    print(f"{len(clips)} clips, {len(left_out)} left out")


if __name__ == "__main__":
    main()
