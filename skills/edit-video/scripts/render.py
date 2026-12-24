"""Draws the shots, joins them and lays the sound under them."""
import hashlib, json, os, subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import heads
from edit import Edit
from look import Text, grader, rgb
from media import decode, die
from sound import mix

VERSION = 1            # raise when drawing changes, so finished shots are drawn again
WORKERS = max(1, min(4, (os.cpu_count() or 4) // 2))


def captions(e, i, offset):
    """What text shows on frame `offset` onward of shot i: the shot's own caption and any subtitle."""
    s, made = e.shots[i], {}

    def layer(style, lines):
        key = (style, tuple(lines))
        if key not in made:
            made[key] = Text(e.taste["text"][style], lines, e.W, e.H)
        return made[key]
    style = s.get("style", "caption")
    fresh = i == 0 or e.shots[i - 1].get("text") != s.get("text")       # held captions do not blink at a cut
    wait = e.frame(s.get("delay", e.taste["text"][style]["delay"] if fresh else 0))
    cues = e.clips[s["clip"]].get("cues", []) if "clip" in s and s.get("subtitles", True) else []

    def at(k):
        if s.get("text") and k >= wait:
            yield layer(style, s["text"])
        for a, b, lines in cues:
            if a <= s["start"] + k / e.fps < b:
                yield layer("subtitle", lines)
                break
    return at


def shot_frames(e, i, offset, count):
    """Finished frames of shot i from `offset`, which may run past its end under a dissolve. Yields (frame, text clash)."""
    s, at = e.shots[i], captions(e, i, offset)

    def finish(im, k):
        texts = list(at(k))
        clash = max((t.clash(im) for t in texts), default=0) if k % 10 == 0 else 0
        for t in texts:
            t.draw(im)
        return im, clash
    if "color" in s:
        for k in range(offset, offset + count):
            yield finish(np.full((e.H, e.W, 3), rgb(s["color"])[::-1], np.uint8), k)
        return
    c, info = e.clips[s["clip"]], e.info[s["clip"]]
    w, h, (x0, y0, cw, ch), (dx, dy, dw, dh), _ = e.place(i)
    tracks = [t * w / info["w"] for t, _ in e.tracks(i)] if e.blurred(i) else []
    grade, fit = grader(e.taste["grade"], c.get("grade"), c.get("exposure", 0)), s.get("fit", e.taste["canvas"]["fit"])
    a, src, last = e.frame(s["start"]), None, None
    src = decode(c["file"], info, w, h, e.rate, a + offset, count)
    for k in range(offset, offset + count):
        d = next(src, None)
        if d is not None:
            last = d
        elif last is None or offset + count - k > 3:      # a cut at a clip's very end may run a frame or two past it
            raise RuntimeError(f"shot {i}: {s['clip']} ran out at frame {k} of {offset + count}")
        im = last.copy()
        for t in tracks:
            q = t[min(a + k, len(t) - 1)]
            if not np.isnan(q[0]):
                heads.blur(im, *q)
        win = im[y0:y0 + ch, x0:x0 + cw]
        if (cw, ch) != (dw, dh):
            win = cv2.resize(win, (dw, dh), interpolation=cv2.INTER_LANCZOS4 if dw > cw else cv2.INTER_AREA)
        if (dw, dh) != (e.W, e.H):
            full = np.zeros((e.H, e.W, 3), np.uint8)
            if fit == "blur":
                m = max(e.W / dw, e.H / dh)
                gw, gh = int(e.W / m), int(e.H / m)
                part = win[(dh - gh) // 2:(dh + gh) // 2, (dw - gw) // 2:(dw + gw) // 2]
                small = cv2.GaussianBlur(cv2.resize(part, (e.W // 8, e.H // 8), interpolation=cv2.INTER_AREA), (0, 0), 8)
                full = (cv2.resize(small, (e.W, e.H), interpolation=cv2.INTER_CUBIC) * .6).astype(np.uint8)
            full[dy:dy + dh, dx:dx + dw] = win
            win = full
        yield finish(np.ascontiguousarray(grade(win)), k)


def encoder(e, path):
    num, den = (int(v) for v in (e.rate + "/1").split("/")[:2])
    return subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{e.W}x{e.H}",
        "-r", e.rate, "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264",
        "-preset", "fast", "-crf", "18", "-threads", "3", "-colorspace", "bt709", "-color_primaries", "bt709",
        "-color_trc", "bt709", "-video_track_timescale", str(num if num > 1000 else num * 1000 // den), str(path)],
        stdin=subprocess.PIPE)


def shot_key(e, i):
    """Everything that decides how shot i looks. Unchanged key, unchanged shot."""
    used = [j for j in ((i - 1, i) if e.dissolve(i) else (i,))]
    parts = [VERSION, e.taste["canvas"], e.taste["grade"], e.taste["text"], e.taste["faces"], e.dissolve(i),
             e.shots[i - 1].get("text") if i else None]
    for j in used:
        s = e.shots[j]
        parts.append(s)
        if "clip" in s:
            c = e.clips[s["clip"]]
            parts += [{k: str(v) for k, v in c.items() if k != "gain_db"}, heads.stamp(c["file"], e.rate)]
    return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()


def render_shot(args):
    path, i = args
    cv2.setNumThreads(2)
    e = Edit(path)
    out, meta = e.work / "shots" / f"{i:03d}.mp4", e.work / "shots" / f"{i:03d}.json"
    key = shot_key(e, i)
    if out.exists() and meta.exists() and json.loads(meta.read_text())["key"] == key:
        return None
    meta.unlink(missing_ok=True)
    enc, d, worst = encoder(e, out), e.dissolve(i), 0
    under = shot_frames(e, i - 1, e.n[i - 1], d) if d else None
    for k, (im, clash) in enumerate(shot_frames(e, i, 0, e.n[i])):
        if k < d:
            a = (k + 1) / (d + 1)
            im = cv2.addWeighted(im, a, next(under)[0], 1 - a, 0)
        worst = max(worst, clash)
        enc.stdin.write(im.tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError(f"shot {i}: encoding failed")
    meta.write_text(json.dumps({"key": key, "clash": worst}))
    return f"shot {i}: {e.shots[i].get('clip', 'plain colour')} {e.n[i] / e.fps:.2f}s"


def find_heads(e, clips=None):
    todo = e.missing_tracks(clips)
    if todo:
        heads.need_mac()
        with ProcessPoolExecutor(WORKERS) as ex:
            for line in ex.map(heads.detect, todo):
                print(line, flush=True)


def faces_ready(e):
    """Stop when blur is on and no head was found: the shot either has no face, or has one the detector missed."""
    find_heads(e)
    blind = []
    for i in range(len(e.shots)):
        if e.blurred(i):
            share = e.seen(i, e.tracks(i)).mean()
            if not share:
                blind.append(i)
            elif share < .6:
                print(f"note: shot {i}: a head was found on only {share:.0%} of frames; look closely at it in the check sheets")
    if blind:
        die(f"shots {', '.join(map(str, blind))}: face blur is on, but no head was found. Look at the clip there. If no face shows, "
            "set \"blur\": false on the shot. If one does, use another moment.")


def warnings(e):
    for i, s in enumerate(e.shots):
        if json.loads((e.work / "shots" / f"{i:03d}.json").read_text())["clash"] > .3:
            print(f"warning: shot {i}: text sits on a background close to its own colour; move the crop")
        if "clip" in s and (scale := e.place(i)[4]) > 2:
            print(f"note: shot {i}: enlarged {scale:.1f}x from the clip, so it may look soft")


def render(path):
    e = Edit(path)
    parts, owner = e.work / "shots", e.work / "output.txt"
    if e.out.exists() and not (owner.exists() and owner.read_text() == str(e.out)):
        die(f"{e.out} already exists and was not made by this edit; choose another output name")
    faces_ready(e)
    parts.mkdir(parents=True, exist_ok=True)
    e.out.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(WORKERS) as ex:
        lines = list(ex.map(render_shot, [(str(e.path), i) for i in range(len(e.shots))]))
    print("\n".join(l for l in lines if l) or "no shot changed")
    warnings(e)
    (parts / "list.txt").write_text("".join(f"file '{i:03d}.mp4'\n" for i in range(len(e.shots))))
    wav, tmp = mix(e), e.out.with_name(f".{e.out.stem}.tmp.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-i", str(parts / "list.txt"), "-i", str(wav), "-map", "0:v",
                    "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(tmp)], check=True)
    tmp.rename(e.out)
    owner.write_text(str(e.out))
    print(f"{e.out}  {e.at[-1] / e.fps:.1f}s  {e.out.stat().st_size / 1e6:.0f} MB")
