"""Measures the structure of a reference video: cuts, text, colour, sound. Keeps numbers, never footage."""
import json, sys
from pathlib import Path
import cv2
import numpy as np
from look import STATS, stats
from media import decode, fit_long, label, loudness, probe, sheets


def transitions(small, fps):
    """Hard cuts as single-frame jumps; dissolves as slow changes whose midpoint is the average of both ends."""
    f = small.astype(np.float32)
    jump = np.abs(np.diff(f, axis=0)).mean((1, 2, 3))
    cuts = []
    for i, d in enumerate(jump):
        near = np.delete(jump[max(0, i - 6):i + 7], min(i, 6))
        if d > 9 and d > 3 * np.median(near) and d > 1.7 * near.max(initial=0) and (not cuts or i + 1 - cuts[-1] > 3):
            cuts.append(i + 1)
    soft, i = [], 0
    for span in (round(fps * .8), round(fps * .4)):
        i = 0
        while i + span < len(f):
            a, b, m = f[i], f[i + span], f[i + span // 2]
            gap = np.abs(a - b).mean()
            clear = not any(i - 2 <= c <= i + span + 2 for c in cuts) and not any(x - span < i < y + span for x, y in soft)
            if gap > 16 and clear and np.abs(m - (a + b) / 2).mean() < .16 * gap and jump[i:i + span].max() < .45 * gap:
                on = np.where(jump[i:i + span] > .3 * jump[i:i + span].max())[0]
                soft.append((i + int(on[0]), i + int(on[-1]) + 1))
                i += span
            i += 2
    return cuts, sorted(soft)


def ocr(im):
    import Vision
    from heads import cg_image
    r = Vision.VNRecognizeTextRequest.alloc().init()
    Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image(cv2.cvtColor(im, cv2.COLOR_BGR2BGRA)), None).performRequests_error_([r], None)
    for o in r.results() or []:
        t, b = o.topCandidates_(1)[0], o.boundingBox()
        if t.confidence() >= .5 and len(t.string().strip()) > 1:
            yield t.string(), b.origin.x, 1 - b.origin.y - b.size.height, b.size.width, b.size.height


def ink(im, x, y, w, h):
    """The text colour: of the two main colours in the box, the one that is not at its edge."""
    H, W = im.shape[:2]
    p = im[int(max(0, y) * H):int((y + h) * H) + 1, int(max(0, x) * W):int((x + w) * W) + 1]
    if p.shape[0] < 4 or p.shape[1] < 4:
        return None
    _, lab, mid = cv2.kmeans(p.reshape(-1, 3).astype(np.float32), 2, None, (3, 20, 1), 2, cv2.KMEANS_PP_CENTERS)
    lab = lab.reshape(p.shape[:2])
    edge = np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]).mean() > .5
    px = p[lab == int(not edge)]
    lum = px.astype(np.float32).sum(1)
    core = px[lum >= np.percentile(lum, 70)] if mid[int(not edge)].sum() > mid[int(edge)].sum() else px[lum <= np.percentile(lum, 30)]
    b, g, r = np.median(core, axis=0).astype(int)
    return f"#{r:02X}{g:02X}{b:02X}"


def measure(path, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    if Path(path).suffix.lower() in (".jpg", ".jpeg", ".png"):
        print(f"{path}: " + ", ".join(f"{n} {v:.0f}" for n, v in zip(STATS, stats(cv2.imread(str(path))))))
        return
    info = probe(path)
    fps = min(30, info["fps"] or 30)
    w, h = fit_long(info, 160)
    small = np.stack(list(decode(path, info, w, h, f"{fps:g}")))
    cuts, soft = transitions(small, fps)
    lum = small.astype(np.float32) @ np.array([.0722, .7152, .2126], np.float32)
    live = (np.percentile(lum, 99, axis=(1, 2)) > 20)
    rows, cols = np.where(lum[live].max((0, 2)) > 24)[0], np.where(lum[live].max((0, 1)) > 24)[0]
    area = [cols.min() / w, rows.min() / h, (cols.max() + 1) / w, (rows.max() + 1) / h] if live.any() else [0, 0, 1, 1]
    edges = [0, *sorted(cuts + [(a + b) // 2 for a, b in soft]), len(small)]
    lens = np.diff(edges) / fps
    dark = [(a / fps, (b - a) / fps) for a, b in zip(edges, edges[1:]) if not live[a:b].any()]
    look = np.median([stats(f) for f in small[live][::max(1, live.sum() // 200)]], axis=0) if live.any() else np.zeros(5)
    r = {"file": Path(path).name, "seconds": round(info["duration"], 1), "size": f"{info['w']}x{info['h']}", "fps": info["fps"],
         "picture_area": [round(v, 3) for v in area],
         "shots": len(lens), "shot_seconds": {k: round(float(v), 2) for k, v in zip(("shortest", "quarter", "typical", "three_quarters", "longest"),
                                                                                np.percentile(lens, (0, 25, 50, 75, 100)))},
         "hard_cuts": len(cuts), "dissolves_or_fades": [{"at": round(a / fps, 1), "seconds": round((b - a) / fps, 1)} for a, b in soft],
         "plain_dark_screens": [{"at": round(a, 1), "seconds": round(b, 1)} for a, b in dark],
         "shot_list": [round(float(v), 2) for v in lens], "colour": {n: round(float(v)) for n, v in zip(STATS, look)}}
    l = loudness(path) if info["audio"] else None
    r["sound"] = {"lufs": l[0], "peak_db": l[1]} if l else "silent"
    W, H = fit_long(info, min(1280, max(info["w"], info["h"])))
    if sys.platform == "darwin":
        step, found = max(1, info["duration"] / 150), {}
        for k, im in enumerate(decode(path, info, W, H, f"{1 / step:.5f}")):
            for text, x, y, bw, bh in ocr(im):
                key = "".join(c for c in text.lower().replace("×", "x") if c.isalnum())
                t = found.setdefault(key, {"text": text, "times": [], "boxes": [], "colour": ink(im, x, y, bw, bh)})
                t["times"].append(round(k * step, 1))
                t["boxes"].append([x, y, bw, bh])
        total, texts = k + 1, []
        for t in sorted(sorted(found.values(), key=lambda t: -len(t["times"]))[:40], key=lambda t: t["times"][0]):
            x, y, bw, bh = (float(v) for v in np.median(t["boxes"], axis=0))
            texts.append({"text": t["text"], "first": t["times"][0], "last": t["times"][-1], "left": round(x, 3), "right": round(x + bw, 3),
                          "bottom": round(y + bh, 3), "size_guess": round(.93 * bh * H / min(W, H) * 1080), "colour": t["colour"],
                          "always_on": len(t["times"]) > .6 * total and len(lens) > 2})
        r["text"] = texts
        r["text_note"] = ("always_on text is probably a logo or watermark; signs filmed in the scene are listed too. "
                          "size_guess is the font size in taste.json units, give or take 10%; bottom is just under the baseline")
    else:
        r["text"] = "not measured: text finding needs macOS"
    (out / "measured.json").write_text(json.dumps(r, indent=1, ensure_ascii=False))
    tw, th = fit_long(info, 260)
    mids = sorted({round((a + b) / 2) for a, b in zip(edges, edges[1:])})
    tiles = [label(cv2.resize(small[m], (tw, th)), f"{m / fps:.1f}s") for m in mids[:130]]
    print(*(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in r.items() if k != "text"), sep="\n")
    print(*(json.dumps(t, ensure_ascii=False) for t in r["text"]) if isinstance(r["text"], list) else [r["text"]], sep="\n")
    print(*sheets(tiles, 13 if tw < th else 7, 9, out / "shots"), sep="\n")
