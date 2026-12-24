#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11,<3.14"
# dependencies = ["numpy", "scipy", "opencv-python-headless", "pillow",
#   "pyobjc-framework-Vision; sys_platform == 'darwin'", "pyobjc-framework-Quartz; sys_platform == 'darwin'"]
# ///
"""Video edits driven by two data files: taste.json (the look) and edit.json (the shots)."""
import argparse, json, shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def cmd_inspect(a):
    from media import inspect
    Path(a.out).mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as ex:
        for lines in ex.map(lambda v: inspect(v, a.out, a.every), a.videos):
            print("\n".join(lines))


def cmd_measure(a):
    from measure import measure
    measure(a.video, a.out)


def cmd_taste(a):
    from look import DEFAULTS, load_taste
    print(json.dumps(load_taste(a.taste) if a.taste else DEFAULTS, indent=1))


def cmd_fonts(a):
    from PIL import ImageFont
    for i in range(64):
        try:
            print(i, *ImageFont.truetype(a.font, 20, index=i).getname())
        except OSError:
            break


def cmd_sample(a):
    from checks import samples
    samples(a.taste, a.clips, a.out, a.caption, a.title, a.subtitle)


def cmd_motion(a):
    from edit import Edit
    from heads import motion
    from render import find_heads
    e = Edit(a.edit)
    if a.clip not in e.clips:
        raise SystemExit(f"error: unknown clip {a.clip}")
    find_heads(e, [a.clip])
    motion(json.loads(e.cache(a.clip).read_text())["frames"], e.fps)


def cmd_render(a):
    from render import render
    render(a.edit)


def cmd_check(a):
    from checks import check
    check(a.edit, a.every, [int(n) for n in a.shots.split(",")] if a.shots else None)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    sub = ap.add_subparsers(required=True)

    def command(name, go, text, *args):
        p = sub.add_parser(name, help=text, description=text)
        p.set_defaults(go=go)
        for names, kw in args:
            p.add_argument(*names.split(), **kw)
    command("inspect", cmd_inspect, "dates, sizes, loudness and timestamped contact sheets of clips",
            ("videos", dict(nargs="+")), ("--out", dict(required=True)), ("--every", dict(type=float, help="seconds between tiles")))
    command("measure", cmd_measure, "cut lengths, transitions, text, colour and loudness of a reference video or image",
            ("video", {}), ("--out", dict(required=True)))
    command("taste", cmd_taste, "check a taste.json and print it with every default filled in; with no file, print the defaults",
            ("taste", dict(nargs="?")))
    command("fonts", cmd_fonts, "the font_index of every face in a font file", ("font", {}))
    command("sample", cmd_sample, "sample frames in a taste, on clips or on a stand-in scene",
            ("taste", {}), ("clips", dict(nargs="*", metavar="CLIP[@SECONDS]")), ("--out", dict(required=True)),
            *((f"--{n}", dict(default="", help="text to show; | starts a new line")) for n in ("caption", "title", "subtitle")))
    command("motion", cmd_motion, "wrist positions over time, for counting repetitions", ("edit", {}), ("clip", {}))
    command("render", cmd_render, "build the video; only changed shots are drawn again", ("edit", {}))
    command("check", cmd_check, "contact sheets, brightened head close-ups, playback and loudness", ("edit", {}),
            ("--every", dict(type=int, default=10, help="frames between head close-ups")), ("--shots", dict(help="only these, such as 3,7")))
    a = ap.parse_args()
    for tool in ("ffmpeg", "ffprobe"):
        if not shutil.which(tool):
            raise SystemExit(f"error: {tool} is not installed")
    a.go(a)


if __name__ == "__main__":
    main()
