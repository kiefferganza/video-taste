"""Pictures and numbers for judging a finished edit, and sample frames for judging a taste."""
import json, subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import cv2
import numpy as np
import heads
from edit import Edit
from look import STATS, Text, grader, load_taste, stats
from media import decode, die, label, loudness, probe, sheets

BRIGHT = (np.linspace(0, 1, 256) ** .6 * 255).astype(np.uint8)


def grab(cap):
    while True:
        ok, im = cap.read()
        if not ok:
            return
        yield im


def head_tiles(e, i, every):
    """The head in shot i as rendered, brightened, because dark footage hides a missed blur."""
    s = e.shots[i]
    want = [i] if "clip" in s else []
    if e.dissolve(i) and "clip" in e.shots[i - 1]:
        want.insert(0, i - 1)          # the shot before runs on under the dissolve
    if not want or not any(e.blurred(j) for j in want):
        return []
    follow = []
    for j in want:
        info = e.info[e.shots[j]["clip"]]
        w, h, (x0, y0, cw, ch), (dx, dy, dw, dh), _ = e.place(j)
        k, z = w / info["w"], dw / cw
        for t, _ in e.tracks(j) if e.blurred(j) else []:
            t = (t * k - [x0, y0, 0]) * z + [dx, dy, 0]
            first, until = (e.frame(e.shots[j]["start"]), e.n[i]) if j == i else (e.frame(e.shots[j]["end"]), e.dissolve(i))
            follow.append((t, first, until))
    tiles = []
    for k, im in enumerate(grab(cv2.VideoCapture(str(e.work / f"shots/{i:03d}.mp4")))):
        if k % every:
            continue
        for t, first, until in follow:
            x, y, r = t[min(first + k, len(t) - 1)]
            if k >= until or np.isnan(x):
                continue
            h = int(max(2.2 * r, 90))
            if -h / 2 < x < e.W + h / 2 and -h / 2 < y < e.H + h / 2:
                x, y = int(np.clip(x, 0, e.W)), int(np.clip(y, 0, e.H))
                p = cv2.copyMakeBorder(im, h, h, h, h, cv2.BORDER_CONSTANT)[y:y + 2 * h, x:x + 2 * h]
                p = cv2.LUT(cv2.resize(p, (170, 170), interpolation=cv2.INTER_AREA), BRIGHT)
                tiles.append(label(p, f"{i}:{k / e.fps:.1f}"))
    return tiles


def check(path, every, only):
    e = Edit(path)
    if not e.out.exists() or not all((e.work / f"shots/{i:03d}.mp4").exists() for i in range(len(e.shots))):
        die("nothing rendered yet")
    dest, pick = e.work / "check", only if only is not None else range(len(e.shots))
    dest.mkdir(parents=True, exist_ok=True)
    for old in dest.glob("*.jpg"):
        old.unlink()
    small = 260 / max(e.W, e.H)

    def whole():
        gap, tiles = max(1, round(max(1, e.at[-1] / e.fps / 110) * e.fps)), []
        for k, im in enumerate(grab(cv2.VideoCapture(str(e.out)))):
            if k % gap == 0:
                tiles.append(label(cv2.resize(im, None, fx=small, fy=small, interpolation=cv2.INTER_AREA), f"{k / e.fps:.0f}s"))
        return sheets(tiles, 13 if e.W < e.H else 7, 9, dest / "all")

    def frame_of(i):
        """One larger frame per shot, and three where blur was turned off by hand. Labels say which."""
        s, off = e.shots[i], e.taste["faces"]["blur"] != "none" and not e.blurred(i) and "clip" in e.shots[i]
        if "clip" not in s and not s.get("text"):
            return []
        want, tiles = {int(e.n[i] * f) for f in ((.05, .5, .95) if off else (.6,))}, []
        for k, im in enumerate(grab(cv2.VideoCapture(str(e.work / f"shots/{i:03d}.mp4")))):
            if k in want:
                t = cv2.resize(im, None, fx=small * 1.9, fy=small * 1.9, interpolation=cv2.INTER_AREA)
                tiles.append(label(cv2.LUT(t, BRIGHT) if off else t, f"{i}:{k / e.fps:.1f}{' BLUR OFF' if off else ''}"))
        return tiles
    with ThreadPoolExecutor(4) as ex:
        over = ex.submit(whole)
        frames = sum(ex.map(frame_of, pick), [])
        faces = sum(ex.map(lambda i: head_tiles(e, i, every), pick), [])
        print("labels are shot:seconds into the shot; heads and BLUR OFF frames are brightened")
        print(*over.result(), *sheets(frames, 6 if e.W < e.H else 4, 3, dest / "shots"),
              *(sheets(faces, 11, 10, dest / "heads") if faces else []), sep="\n")
    for i in pick:
        if e.blurred(i):
            a, tr = e.frame(e.shots[i]["start"]), e.tracks(i)
            r = np.concatenate([t[a:a + e.n[i], 2] for t, _ in tr]) / max(e.info[e.shots[i]["clip"]]["w"], e.info[e.shots[i]["clip"]]["h"])
            print(f"shot {i}: {len(tr) if e.taste['faces']['blur'] == 'all' else 1} head(s), found on {e.seen(i, tr).mean():.0%} of frames, "
                  f"face_radius {np.nanmin(r):.3f}-{np.nanmax(r):.3f}, typical {np.nanmedian(r):.3f}")
    bad = subprocess.run(["ffmpeg", "-v", "error", "-xerror", "-i", str(e.out), "-f", "null", "-"], capture_output=True, text=True)
    i, l, plan = probe(e.out), loudness(e.out), e.at[-1] / e.fps
    print(f"output: {'plays to the end' if not bad.returncode and not bad.stderr else 'DECODE ERRORS ' + bad.stderr[:200]}, "
          f"{i['duration']:.2f}s (planned {plan:.2f}s), {i['w']}x{i['h']} {i['fps']:g}fps, "
          + (f"{l[0]:.1f} LUFS, peak {l[1]:.1f} dBFS" if l else "silent"))


def placeholder(W, H):
    """A stand-in scene for a project with no clips yet: light sky, mid ground, skin and strong colours."""
    im = np.zeros((H, W, 3), np.uint8)
    im[:] = np.linspace((225, 205, 180), (90, 100, 110), H)[:, None]
    im[H * 2 // 3:] = np.linspace((70, 85, 95), (25, 30, 35), H - H * 2 // 3)[:, None]
    r = min(W, H) // 7
    for k, c in enumerate(((120, 160, 215), (60, 90, 150), (40, 40, 190), (70, 150, 60))):
        cv2.circle(im, (W * (2 * k + 1) // 8, H * 5 // 9), r // (1 if k < 2 else 2) * 3 // 4, c, -1, cv2.LINE_AA)
    return im


def samples(taste, clips, out, caption, title, subtitle):
    """Before and after frames in the taste, at full size, so a look can be approved by eye."""
    t, out = load_taste(taste), Path(out)
    W, H, mode = t["canvas"]["width"], t["canvas"]["height"], t["faces"]["blur"]
    out.mkdir(parents=True, exist_ok=True)
    shots = []
    for c in clips:
        path, _, at = c.rpartition("@") if "@" in c else (c, "", "")
        i = probe(path)
        k = max(1, max(W / i["w"], H / i["h"]))
        s = min(1, max(W / i["w"], H / i["h"]))
        w, h = round(i["w"] * s / 2) * 2, round(i["h"] * s / 2) * 2
        im = next(decode(path, i, w, h, "30", round((float(at) if at else i["duration"] / 2) * 30), 1), None)
        if im is None:
            die(f"{path} has no frame at {at}s")
        im = im.copy()
        if mode != "none":
            heads.need_mac()
            q = 1280 / max(w, h)
            fr = heads.find(cv2.cvtColor(cv2.resize(im, None, fx=q, fy=q), cv2.COLOR_BGR2BGRA))
            tr = (heads.main_track if mode == "main" else heads.all_tracks)([fr], w, h, [])
            if not tr:
                print(f"{Path(path).stem}: no head found in this one frame, so nothing is blurred here")
            for p, _ in tr:
                heads.blur(im, *p[0])
        im = cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_LANCZOS4) if k > 1 else im
        y, x = max(0, (im.shape[0] - H) // 2), max(0, (im.shape[1] - W) // 2)
        im = im[y:y + H, x:x + W]
        shots.append((Path(path).stem, cv2.resize(im, (W, H)) if im.shape[:2] != (H, W) else im))
    grade = grader(t["grade"])
    words = [("title", title), ("caption", caption), ("subtitle", subtitle)]
    words = [(s, w.split("|")) for s, w in words if w] or [(None, None)]
    before, after = [], []
    for n, (name, im) in enumerate(shots or [("placeholder", placeholder(W, H))] * len(words)):
        g, (style, lines) = np.ascontiguousarray(grade(im)), words[n % len(words)]
        print(f"{name}: " + ", ".join(f"{s} {a:.0f} to {b:.0f}" for s, a, b in zip(STATS, stats(im), stats(g))))
        if style:
            layer = Text(t["text"][style], lines, W, H)
            if layer.clash(g) > .3:
                print(f"  {style} sits on a background close to its own colour here")
            layer.draw(g)
        cv2.imwrite(str(out / f"sample-{n}-{name}.png"), g)
        before.append(im)
        after.append(g)
    k = 560 / max(W, H)
    row = lambda v: np.hstack([cv2.resize(im, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) for im in v[:6]])
    cv2.imwrite(str(out / "samples.jpg"), np.vstack([row(before), row(after)]))
    print(out / "samples.jpg", "(top: as shot, bottom: with the taste)")
