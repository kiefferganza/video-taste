"""The taste file, and the parts of it that touch pixels: grade and text."""
import copy, json
from pathlib import Path
import cv2
import numpy as np
from media import die

STYLE = {"font": "/System/Library/Fonts/HelveticaNeue.ttc", "font_index": 10, "size": 42, "color": "#FFFFFF",
         "align": "center", "margin": 72, "y": .78, "line_height": 56, "grow": "down", "max_width": .86, "uppercase": False,
         "delay": 0, "shadow": {"color": "#000000", "blur": 6, "dx": 0, "dy": 1},
         "outline": {"color": "#000000", "width": 0}, "box": {"color": "#000000", "opacity": 0, "pad": 16}}
# A plain look with no grade. A taste.json only has to name what differs.
DEFAULTS = {
    "name": "plain",
    "canvas": {"width": 1080, "height": 1920, "fps": "30000/1001", "fit": "crop"},
    "grade": {"strength": 1, "saturation": 1, "gamma": 1, "brightness": 1, "contrast": 0, "fade": 0, "tint": [1, 1, 1]},
    "text": {"caption": STYLE, "title": {**STYLE, "y": .7}, "subtitle": {**STYLE, "y": .8, "grow": "up", "size": 48, "line_height": 60}},
    "dissolve": 0,
    "faces": {"blur": "none"},
    "sound": {"clips": True, "crossfade": .12, "fade_in": .3, "fade_out": .8, "even_out": True, "lufs": -15, "peak_db": -2.5,
              "music_db": -10, "duck": True},
}
CHOICES = {"canvas.fit": ("crop", "bars", "blur"), "faces.blur": ("none", "main", "all")}


def merge(base, over, at=""):
    """base with over laid on top. Unknown names and wrong types stop here, so a typo cannot silently turn a rule off."""
    out = copy.deepcopy(base)
    for k, v in over.items():
        name = f"{at}{k}"
        if k not in base:
            if at != "text.":
                die(f"taste: unknown setting '{name}'; known here: {', '.join(base)}")
            out[k] = merge(STYLE, v, name + ".")          # a text style the user added
            continue
        b, number = base[k], lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
        if isinstance(b, dict) and isinstance(v, dict):
            out[k] = merge(b, v, name + ".")
            continue
        if not (number(b) and number(v) or type(b) is type(v)):
            die(f"taste: '{name}' should look like {json.dumps(b)}")
        if name in CHOICES and v not in CHOICES[name]:
            die(f"taste: '{name}' must be one of {', '.join(CHOICES[name])}")
        out[k] = v
    return out


def load_taste(path, override=None):
    try:
        t = merge(DEFAULTS, json.loads(Path(path).read_text()))
    except FileNotFoundError:
        die(f"no taste at {path}; run setup-video-taste first")
    t = merge(t, override or {})
    if t["canvas"]["width"] % 2 or t["canvas"]["height"] % 2:
        die("taste: canvas sides must be even")
    for name, s in t["text"].items():
        if not Path(s["font"]).exists():
            die(f"taste: font for '{name}' not found: {s['font']}")
        if s["align"] not in ("left", "center", "right") or s["grow"] not in ("up", "down"):
            die(f"taste: text.{name} needs align left/center/right and grow up/down")
    return t


# ---------- grade ----------

def grader(g, strength=None, exposure=0):
    """Saturation, then curve, then tint. `strength` scales how far everything but the tint moves from neutral."""
    k = g["strength"] if strength is None else strength
    toward = lambda v: 1 + (v - 1) * k
    x = np.clip(np.linspace(0, 1, 256) * 2 ** (exposure / 2.2), 0, 1)
    y = np.clip(x ** toward(g["gamma"]) * toward(g["brightness"]), 0, 1)
    y = y + g["contrast"] * k * (y * y * (3 - 2 * y) - y)
    y = g["fade"] * k + y * (1 - g["fade"] * k)
    curve = (np.clip(y, 0, 1) * 255).round().astype(np.uint8)
    tint = np.stack([(np.clip(np.linspace(0, 1, 256) * c, 0, 1) * 255).round() for c in g["tint"][::-1]], 1).astype(np.uint8)
    lut, sat = tint[curve][None], toward(g["saturation"])
    mix = sat * np.eye(3) + (1 - sat) * np.tile([.0722, .7152, .2126], (3, 1))       # BT.709 luma, BGR order
    return lambda im: cv2.LUT(cv2.transform(im, mix), lut)


def stats(im):
    """Numbers for comparing two looks: luma percentiles, colourfulness and warmth, all 0-100."""
    f = im.reshape(-1, 3).astype(np.float32) / 2.55
    luma = f @ [.0722, .7152, .2126]
    return np.array([*np.percentile(luma, (5, 50, 95)), (f.max(1) - f.min(1)).mean(), (f[:, 2] - f[:, 0]).mean()])


STATS = ("dark", "mid", "bright", "colour", "warmth")


# ---------- text ----------

def rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


class Text:
    """Text lines laid out in one style, ready to lay over a W x H frame."""

    def __init__(self, s, lines, W, H):
        from PIL import Image, ImageDraw, ImageFilter, ImageFont
        k = min(W, H) / 1080
        f = ImageFont.truetype(s["font"], round(s["size"] * k), index=s["font_index"] if s["font"].endswith((".ttc", ".otc")) else 0)
        rows = []
        for line in lines:
            row = ""
            for word in (line.upper() if s["uppercase"] else line).split():
                if row and f.getlength(f"{row} {word}") > s["max_width"] * W:
                    rows, row = rows + [row], word
                else:
                    row = f"{row} {word}".strip()
            rows.append(row)
        x = {"left": s["margin"] * k, "center": W / 2, "right": W - s["margin"] * k}[s["align"]]
        y = round(s["y"] * H) - (len(rows) - 1) * s["line_height"] * k * (s["grow"] == "up")
        at, sh, ol, box = s["align"][0].replace("c", "m") + "s", s["shadow"], s["outline"], s["box"]
        spots = [((x, y + i * s["line_height"] * k), r) for i, r in enumerate(rows)]
        text, under = Image.new("RGBA", (W, H)), Image.new("RGBA", (W, H))
        for (px, py), r in spots:
            ImageDraw.Draw(under).text((px + sh["dx"] * k, py + sh["dy"] * k), r, font=f, fill=(*rgb(sh["color"]), 255), anchor=at,
                                       stroke_width=round(ol["width"] * k))
            ImageDraw.Draw(text).text((px, py), r, font=f, fill=s["color"], anchor=at, stroke_width=round(ol["width"] * k),
                                      stroke_fill=ol["color"])
        ext = [ImageDraw.Draw(text).textbbox(p, r, font=f, anchor=at) for p, r in spots]
        self.box = [min(b[0] for b in ext), min(b[1] for b in ext), max(b[2] for b in ext), max(b[3] for b in ext)]
        if self.box[0] < 0 or self.box[1] < 0 or self.box[2] > W or self.box[3] > H:
            die(f"text does not fit the frame: {' / '.join(rows)}")
        im = Image.alpha_composite(under.filter(ImageFilter.GaussianBlur(sh["blur"] * k)), text)
        self.framed = box["opacity"] > 0 or ol["width"] > 0          # carries its own background
        if box["opacity"]:
            back, p = Image.new("RGBA", (W, H)), box["pad"] * k
            ImageDraw.Draw(back).rounded_rectangle([self.box[0] - p, self.box[1] - p, self.box[2] + p, self.box[3] + p], p / 2,
                                                   fill=(*rgb(box["color"]), round(box["opacity"] * 255)))
            im = Image.alpha_composite(back, im)
        a, solid = np.asarray(im).astype(np.float32), np.asarray(text)[:, :, 3] > 128
        ys, xs = np.where(a[:, :, 3] > 0)
        self.at = np.s_[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        a = a[self.at]
        self.color, self.alpha = a[:, :, 2::-1], a[:, :, 3:] / 255
        self.near = cv2.dilate(solid[self.at].astype(np.uint8), np.ones((9, 9))) > 0
        self.ink = luminance(np.array(rgb(s["color"])[::-1], np.uint8)[None])[0]

    def draw(self, im):
        im[self.at] = (im[self.at] * (1 - self.alpha) + self.color * self.alpha).astype(np.uint8)

    def clash(self, im):
        """Share of the ground right behind the letters that is too close to the text colour to read against."""
        if self.framed:
            return 0.
        y = luminance(im[self.at][self.near])
        return float(np.mean((np.maximum(y, self.ink) + .05) / (np.minimum(y, self.ink) + .05) < 3))


def luminance(bgr):
    return (bgr.astype(np.float32) / 255) ** 2.2 @ [.0722, .7152, .2126]
