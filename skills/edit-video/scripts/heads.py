"""Finding heads with Apple's Vision framework, following them, and blurring them. macOS only."""
import json, sys
import cv2
import numpy as np
from media import decode, die, fit_long, probe

HEAD = ("nose", "leye", "reye", "lear", "rear")
JOINTS = {"nose": "head_joint", "leye": "left_eye_joint", "reye": "right_eye_joint", "lear": "left_ear_joint",
          "rear": "right_ear_joint", "neck": "neck_1_joint", "lwr": "left_hand_joint", "rwr": "right_hand_joint"}


def cg_image(bgra):
    import Quartz
    from Foundation import NSData
    h, w = bgra.shape[:2]
    b = bgra.tobytes()
    data = Quartz.CGDataProviderCreateWithCFData(NSData.dataWithBytes_length_(b, len(b)))
    flags = Quartz.kCGImageAlphaNoneSkipFirst | Quartz.kCGBitmapByteOrder32Little
    return Quartz.CGImageCreate(w, h, 8, 32, w * 4, Quartz.CGColorSpaceCreateDeviceRGB(), flags, data, None, False,
                                Quartz.kCGRenderingIntentDefault)


def find(bgra):
    """Faces as x, y, w, h and bodies as named points, all as fractions of the frame from the top left."""
    import objc, Vision
    with objc.autorelease_pool():
        fq, pq = Vision.VNDetectFaceRectanglesRequest.alloc().init(), Vision.VNDetectHumanBodyPoseRequest.alloc().init()
        ok, err = Vision.VNImageRequestHandler.alloc().initWithCGImage_options_(cg_image(bgra), None).performRequests_error_([fq, pq], None)
        if not ok:
            raise RuntimeError(f"Vision failed: {err}")
        faces, poses = [], []
        for o in fq.results() or []:
            r = o.boundingBox()
            faces.append([round(v, 4) for v in (r.origin.x, 1 - r.origin.y - r.size.height, r.size.width, r.size.height)])
        for o in pq.results() or []:
            d = {}
            for name, joint in JOINTS.items():
                pt, _ = o.recognizedPointForJointName_error_(joint, None)
                if pt is not None and pt.confidence() > .05:
                    d[name] = [round(pt.x(), 4), round(1 - pt.y(), 4), round(pt.confidence(), 2)]
            poses.append(d)
        return {"f": faces, "p": poses}


def stamp(path, rate):
    st = path.stat()
    return f"1-{st.st_size}-{st.st_mtime_ns}-{rate}"


def detect(args):
    path, cache, rate = args
    i = probe(path)
    w, h = fit_long(i, 1280)
    frames = [find(f) for f in decode(path, i, w, h, rate, pix="bgra")]
    if not frames:
        raise RuntimeError(f"decoding {path} failed")
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps({"stamp": stamp(path, rate), "frames": frames}))
    return f"{path.name}: {len(frames)} frames, face seen on {sum(bool(f['f']) for f in frames)}, body on {sum(bool(f['p']) for f in frames)}"


def need_mac():
    if sys.platform != "darwin":
        die("face blur uses Apple's Vision framework and needs macOS")


# ---------- tracks: x and y in clip pixels, radius in clip pixels ----------

def candidates(fr, W, H, ignore, smallest):
    """Heads in one frame: from faces, and from bodies whose face was not found (turned away, masked, too dark)."""
    L = max(W, H)
    skip = lambda x, y: any(x0 <= x / W <= x1 and y0 <= y / H <= y1 for x0, y0, x1, y1 in ignore)
    bodies = []
    for p in fr["p"]:
        pts = [p[k] for k in HEAD if k in p and p[k][2] > .15]
        if pts and "neck" in p:
            c = np.average([[q[0] * W, q[1] * H] for q in pts], axis=0, weights=[q[2] for q in pts])
            d = float(np.hypot(c[0] - p["neck"][0] * W, c[1] - p["neck"][1] * H))
            if not skip(*c):
                bodies.append((c[0], c[1], d))
    faces = [((x + w / 2) * W, (y + h / 2) * H, h * H) for x, y, w, h in fr["f"] if h * H > smallest * L]
    return [f for f in faces if not skip(f[0], f[1])], bodies


def smooth(t, seen, r_med, r_sig):
    from scipy.ndimage import gaussian_filter1d, median_filter
    idx = np.arange(len(t))
    for c, (med, sig) in enumerate(((7, 1.5), (7, 1.5), (r_med, r_sig))):
        v = np.interp(idx, idx[seen], t[seen, c])
        t[:, c] = gaussian_filter1d(median_filter(v, med, mode="nearest"), sig, mode="nearest")
    return t


def main_track(frames, W, H, ignore):
    """One head per frame, the most prominent person. Gaps are bridged, because not found is not the same as not visible."""
    L = max(W, H)
    t, seen = np.full((len(frames), 3), np.nan), np.zeros(len(frames), bool)
    for i, fr in enumerate(frames):
        faces, bodies = candidates(fr, W, H, ignore, .026)
        best = max(bodies, key=lambda b: b[2], default=None)
        if best:
            faces = [f for f in faces if np.hypot(f[0] - best[0], f[1] - best[1]) < 1.6 * best[2]]
        if faces:
            f = max(faces, key=lambda f: f[2])
            t[i], seen[i] = (f[0], f[1], f[2] * .8), True
        elif best and best[2] > .013 * L:
            t[i], seen[i] = (best[0], best[1], best[2] * .95), True
    return [(smooth(t, seen, 31, 8), seen)] if seen.any() else []


def all_tracks(frames, W, H, ignore, bridge=30, hold=12):
    """Every head found, linked from frame to frame. Each is held a little before and after it was seen."""
    live, done = [], []
    for i, fr in enumerate(frames):
        faces, bodies = candidates(fr, W, H, ignore, .01)
        heads = [(x, y, h * .8) for x, y, h in faces]
        heads += [(x, y, d * .95) for x, y, d in bodies if all(np.hypot(x - q[0], y - q[1]) > 1.5 * q[2] for q in heads)]
        done += [t for t in live if i - max(t) > bridge]
        live = [t for t in live if i - max(t) <= bridge]
        free = list(live)
        for hd in sorted(heads, key=lambda q: -q[2]):
            near = min(free, key=lambda t: np.hypot(*np.subtract(t[max(t)][:2], hd[:2])), default=None)
            if near and np.hypot(*np.subtract(near[max(near)][:2], hd[:2])) < 2 * max(hd[2], near[max(near)][2]):
                near[i] = hd
                free = [t for t in free if t is not near]
            else:
                live.append({i: hd})
    out = []
    for tr in done + live:
        a, b = min(tr), max(tr)
        t, seen = np.full((b - a + 1, 3), np.nan), np.zeros(b - a + 1, bool)
        for i, hd in tr.items():
            t[i - a], seen[i - a] = hd, True
        t = smooth(t, seen, 15, 4)
        full, s = np.full((len(frames), 3), np.nan), np.zeros(len(frames), bool)
        lo, hi = max(0, a - hold), min(len(frames), b + 1 + hold)
        full[lo:hi] = np.pad(t, ((a - lo, hi - b - 1), (0, 0)), mode="edge")
        s[a:b + 1] = seen
        out.append((full, s))
    return out


def blur(img, x, y, r):
    """Averages the head down to a few blocks before smoothing, so the detail is gone, not just softened."""
    H, W = img.shape[:2]
    rx, ry, m = r * 1.12, r * 1.4, 1.3
    x0, x1 = int(max(0, x - rx * m)), int(min(W, x + rx * m))
    y0, y1 = int(max(0, y - ry * m)), int(min(H, y + ry * m))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return
    roi, k = img[y0:y1, x0:x1], max(6, int(r / 3.2))
    small = cv2.resize(roi, (max(2, (x1 - x0) // k), max(2, (y1 - y0) // k)), interpolation=cv2.INTER_AREA)
    soft = cv2.GaussianBlur(cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_CUBIC), (0, 0), k * .6)
    yy, xx = np.ogrid[y0:y1, x0:x1]
    a = np.clip((1.22 - np.sqrt(((xx - x) / rx) ** 2 + ((yy - y) / ry) ** 2)) / .22, 0, 1)[..., None].astype(np.float32)
    img[y0:y1, x0:x1] = (roi * (1 - a) + soft * a).astype(np.uint8)


def motion(frames, fps):
    """Wrist positions twice a second, for counting repetitions."""
    print("wrist x,y in % of frame (y grows downward), one value per half second; -- = not seen")
    step = round(fps / 2)
    for joint, name in (("lwr", "left wrist"), ("rwr", "right wrist")):
        vals = []
        for i in range(0, len(frames), step):
            v = sorted((q for f in frames[i:i + step] if f["p"] and (q := max(f["p"], key=len).get(joint)) and q[2] > .2),
                       key=lambda q: q[1])
            vals.append(f"{v[len(v) // 2][0] * 100:02.0f},{v[len(v) // 2][1] * 100:02.0f}" if v else "--")
        print(name)
        for i in range(0, len(vals), 20):
            print(f"{i * step / fps:6.1f}s", " ".join(vals[i:i + 20]))
