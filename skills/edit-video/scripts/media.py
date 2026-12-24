"""Reading clips: metadata, decoding to a steady frame rate in SDR BT.709, loudness, contact sheets."""
import json, os, re, subprocess, sys, tempfile
from fractions import Fraction
from pathlib import Path
import cv2
import numpy as np

HW = ["-hwaccel", "videotoolbox"] if sys.platform == "darwin" else []
HDR = {"arib-std-b67": "hlg", "smpte2084": "pq"}
MATRIX = {"bt2020nc": "bt2020", "bt2020c": "bt2020", "smpte170m": "bt601", "bt470bg": "bt601"}


def die(msg):
    sys.exit(f"error: {msg}")


def probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
                       capture_output=True, text=True)
    if r.returncode:
        die(f"cannot read {path}: {r.stderr.strip()}")
    d = json.loads(r.stdout)
    v = next((s for s in d["streams"] if s["codec_type"] == "video"
              and not s.get("disposition", {}).get("attached_pic")), None)
    if not v:
        die(f"{path} has no video")
    w, h = v["width"], v["height"]
    sar = v.get("sample_aspect_ratio", "1:1").split(":")
    if sar[0] not in ("0", "N/A") and sar[0] != sar[1]:
        w = round(w * int(sar[0]) / int(sar[1]))
    if round(next((s["rotation"] for s in v.get("side_data_list", []) if "rotation" in s), 0)) % 180:
        w, h = h, w
    tags = d["format"].get("tags", {})
    local, utc = tags.get("com.apple.quicktime.creationdate"), tags.get("creation_time")
    return {"duration": float(v.get("duration") or d["format"]["duration"]), "w": w, "h": h,
            "fps": round(float(Fraction(v["avg_frame_rate"])) if v["avg_frame_rate"] != "0/0" else 0, 2),
            "hdr": HDR.get(v.get("color_transfer")), "matrix": MATRIX.get(v.get("color_space"), "bt709"),
            "range": v.get("color_range", "tv"), "audio": any(s["codec_type"] == "audio" for s in d["streams"]),
            "recorded": f"{local} (camera, local time)" if local else
                        f"{utc} (creation_time, UTC; may be an export date)" if utc else "unknown"}


# ---------- HDR ----------

def hdr_cube(kind):
    """A 3D LUT from HLG or PQ BT.2020 to SDR BT.709. HDR reference white (203 nits) stays near SDR white, and brighter
    highlights roll off. ffmpeg's own tonemap filter needs zscale, which Homebrew's build lacks."""
    folder = Path(tempfile.gettempdir()) / f"video-taste-{os.getuid()}"
    folder.mkdir(exist_ok=True)
    path, n = folder / f"{kind}-1.cube", 65
    if path.exists():
        return path
    b, g, r = np.meshgrid(*[np.linspace(0, 1, n)] * 3, indexing="ij")
    e = np.stack([r, g, b], -1).reshape(-1, 3)
    if kind == "hlg":
        a, bb, c = .17883277, .28466892, .55991073
        scene = np.where(e <= .5, e ** 2 / 3, (np.exp((e - c) / a) + bb) / 12)
        y = scene @ [.2627, .6780, .0593]
        nits = 1000 * scene * np.maximum(y, 1e-6)[:, None] ** .2
    else:
        m1, m2, c1, c2, c3 = 2610 / 16384, 2523 / 32, 3424 / 4096, 2413 / 128, 2392 / 128
        p = e ** (1 / m2)
        nits = 10000 * (np.maximum(p - c1, 0) / (c2 - c3 * p)) ** (1 / m1)
    x = nits / 203 @ np.array([[1.6605, -.5876, -.0728], [-.1246, 1.1329, -.0083], [-.0182, -.1006, 1.1187]]).T
    x = np.maximum(x, 0)
    top, knee = np.maximum(x.max(1), 1e-6), .7
    over = np.maximum(top - knee, 0)
    rolled = np.where(top > knee, knee + (1 - knee) * over / (over + (1 - knee)), top)      # slope 1 at the knee
    out = np.clip(x * (rolled / top)[:, None], 0, 1) ** (1 / 2.4)
    tmp = path.with_suffix(f".{os.getpid()}")
    tmp.write_text(f"LUT_3D_SIZE {n}\n" + "\n".join("%.6f %.6f %.6f" % tuple(v) for v in out) + "\n")
    tmp.rename(path)
    return path


# ---------- decoding ----------

def decode(path, info, w, h, rate, start=0, count=None, pix="bgr24"):
    """Yield frames start .. start+count on a steady `rate` grid, scaled to w x h."""
    fps, seek = float(Fraction(rate)), max(0, start - 60) if start > 300 else 0
    trim = f"trim=start_frame={start - seek}" + (f":end_frame={start - seek + count}" if count is not None else "")
    vf, cwd = f"fps={rate}:start_time=0,{trim},scale={w}:{h}:in_color_matrix={info['matrix']}:in_range={info['range']}", None
    if info["hdr"]:
        cube = hdr_cube(info["hdr"])
        cwd, vf = cube.parent, vf + f",format=gbrp10le,lut3d=file={cube.name}:interp=tetrahedral"
    p = subprocess.Popen(["ffmpeg", "-v", "error", *HW, *(["-ss", f"{seek / fps:.6f}"] if seek else []),
                          "-i", str(Path(path).resolve()), "-map", "0:v:0", "-an", "-vf", vf + f",format={pix}",
                          "-fps_mode", "passthrough", "-f", "rawvideo", "-"], stdout=subprocess.PIPE, cwd=cwd)
    ch = 4 if pix == "bgra" else 3
    try:
        while len(d := p.stdout.read(w * h * ch)) == w * h * ch:
            yield np.frombuffer(d, np.uint8).reshape(h, w, ch)
    finally:
        p.stdout.close()
        p.wait()


def fit_long(info, side):
    k = side / max(info["w"], info["h"])
    return max(2, round(info["w"] * k / 2) * 2), max(2, round(info["h"] * k / 2) * 2)


def loudness(path, start=None, dur=None):
    """Integrated LUFS and true peak dBFS, or None for silence."""
    cut = (["-ss", f"{start:.4f}"] if start else []) + (["-t", f"{dur:.4f}"] if dur else [])
    err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", *cut, "-i", str(path), "-map", "0:a:0", "-vn", "-af",
                          "ebur128=peak=true:framelog=quiet", "-f", "null", "-"], capture_output=True, text=True).stderr
    i, pk = re.findall(r"I:\s+(-?[\d.]+) LUFS", err), re.findall(r"Peak:\s+(-?[\d.]+) dBFS", err)
    return (float(i[-1]), float(pk[-1])) if i and pk and float(i[-1]) > -69 else None


# ---------- sheets ----------

def label(img, text):
    cv2.putText(img, text, (3, 13), 0, .42, (0, 0, 0), 3)
    cv2.putText(img, text, (3, 13), 0, .42, (0, 255, 255), 1)
    return img


def sheets(tiles, cols, rows, stem):
    done = []
    for n, k in enumerate(range(0, len(tiles), cols * rows)):
        t = tiles[k:k + cols * rows]
        t = t + [np.zeros_like(tiles[0])] * (-len(t) % cols)
        cv2.imwrite(p := f"{stem}-{n}.jpg", np.vstack([np.hstack(t[j:j + cols]) for j in range(0, len(t), cols)]))
        done.append(p)
    return done


def inspect(path, out, every):
    """Metadata, loudness and a timestamped contact sheet for one clip."""
    i = probe(path)
    lines = [f"{path}: {i['duration']:.1f}s {i['w']}x{i['h']} {i['fps']:g}fps {'HDR ' + i['hdr'] if i['hdr'] else 'SDR'}",
             f"  recorded: {i['recorded']}"]
    if i["audio"]:
        l = loudness(path)
        lines.append(f"  sound: {l[0]:.1f} LUFS, peak {l[1]:.1f} dBFS" if l else "  sound: track is silent")
    else:
        lines.append("  sound: none")
    every = every or max(1, i["duration"] / 72)
    w, h = fit_long(i, 284)
    tiles = [label(f.copy(), f"{k * every:.4g}s") for k, f in enumerate(decode(path, i, w, h, str(Fraction(1 / every).limit_denominator(1000))))]
    cols = 12 if w < h else 7
    return lines + ["  " + s for s in sheets(tiles, cols, 6, Path(out) / Path(path).stem)]
