"""edit.json: the shot list as data. Checked in full before anything renders."""
import json, re
from fractions import Fraction
from pathlib import Path
import numpy as np
import heads
from look import load_taste
from media import die, probe

TOP = {"taste", "override", "output", "clips", "shots", "sound", "music"}
CLIP = {"file", "grade", "exposure", "gain_db", "ignore", "srt"}
SHOT = {"clip", "start", "end", "zoom", "center", "fit", "text", "style", "delay", "subtitles", "blur", "face_radius", "dissolve",
        "color", "seconds"}
SOUND = {"clip", "start", "gain_db", "first", "last"}
MUSIC = {"file", "start", "level_db"}


def known(d, names, what):
    if extra := set(d) - names:
        die(f"{what}: unknown field {', '.join(sorted(extra))}; known: {', '.join(sorted(names))}")


def read_srt(path):
    sec = lambda t: sum(float(x) * m for x, m in zip(t.replace(",", ".").split(":"), (3600, 60, 1)))
    cues = []
    for block in re.split(r"\n\s*\n", Path(path).read_text(encoding="utf-8-sig").replace("\r", "")):
        lines = block.strip().split("\n")
        at = next((i for i, l in enumerate(lines) if "-->" in l), None)
        if at is not None and lines[at + 1:]:
            a, b = (sec(t.split()[0]) for t in lines[at].split("-->"))
            cues.append((a, b, [re.sub(r"<[^>]+>", "", " ".join(lines[at + 1:]))]))
    return cues


class Edit:
    """Relative paths are relative to the folder edit.json is in."""

    def __init__(self, path):
        self.path = Path(path).resolve()
        self.dir, self.work = self.path.parent, self.path.parent / "work"
        try:
            d = json.loads(self.path.read_text())
        except (OSError, json.JSONDecodeError) as x:
            die(f"cannot read {path}: {x}")
        known(d, TOP, "edit.json")
        self.taste = load_taste(self.dir / d.get("taste", "../../taste.json"), d.get("override"))
        c = self.taste["canvas"]
        self.W, self.H, self.rate, self.fps = c["width"], c["height"], c["fps"], float(Fraction(c["fps"]))
        self.out, self.clips, self.shots, self.music = (self.dir / d["output"]).resolve(), d["clips"], d["shots"], d.get("music")
        self.info = {}
        for name, k in self.clips.items():
            known(k, CLIP, f"clip {name}")
            k["file"] = (self.dir / k["file"]).resolve()
            self.info[name] = probe(k["file"])
            if k.get("srt"):
                k["cues"] = read_srt(self.dir / k["srt"])
        if self.music:
            known(self.music, MUSIC, "music")
            self.music["file"] = (self.dir / self.music["file"]).resolve()
            if not self.music["file"].exists():
                die(f"music not found: {self.music['file']}")
        if self.out in [k["file"] for k in self.clips.values()] + [self.music and self.music["file"]]:
            die("output would overwrite a source file")
        for i, s in enumerate(self.shots):
            self.check_shot(i, s)
        self.n = [self.length(s) for s in self.shots]
        self.at = np.concatenate([[0], np.cumsum(self.n)])
        for i in range(len(self.shots)):
            self.check_dissolve(i)
        self.sound = d.get("sound")
        for r in self.sound or []:
            known(r, SOUND, "sound")
            if r["clip"] not in self.clips or not self.info[r["clip"]]["audio"]:
                die(f"sound: {r['clip']} is not a clip with sound")
            if not 0 <= r["first"] <= r["last"] < len(self.shots):
                die(f"sound: shots {r['first']}-{r['last']} do not exist")

    def check_shot(self, i, s):
        known(s, SHOT, f"shot {i}")
        if s.get("style", "caption") not in self.taste["text"]:
            die(f"shot {i}: the taste has no text style '{s['style']}'")
        if "color" in s:
            if not s.get("seconds", 0) > 0:
                die(f"shot {i}: a plain colour shot needs seconds")
            return
        if s.get("clip") not in self.clips:
            die(f"shot {i}: unknown clip {s.get('clip')}")
        if not 0 <= s["start"] < s["end"] <= self.info[s["clip"]]["duration"] + .02:
            die(f"shot {i}: {s['start']}-{s['end']} is outside {s['clip']} ({self.info[s['clip']]['duration']:.2f}s)")
        if s.get("zoom", 1) < 1:
            die(f"shot {i}: zoom must be 1 or more; use fit to show the whole frame")
        if s.get("fit", "crop") not in ("crop", "bars", "blur"):
            die(f"shot {i}: fit must be crop, bars or blur")

    def check_dissolve(self, i):
        d, p = self.dissolve(i), self.shots[i - 1]
        if not d:
            return
        if d > self.n[i]:
            die(f"shot {i}: dissolve is longer than the shot")
        if "color" not in p and self.frame(p["end"]) + d > self.info[p["clip"]]["duration"] * self.fps:
            die(f"shot {i}: the dissolve needs {d / self.fps:.2f}s of {p['clip']} after shot {i - 1} ends; end that shot sooner")

    def frame(self, seconds):
        return round(seconds * self.fps)

    def length(self, s):
        return max(1, self.frame(s["seconds"]) if "color" in s else self.frame(s["end"]) - self.frame(s["start"]))

    def dissolve(self, i):
        """Frames at the head of shot i that blend from the shot before, which runs on under them."""
        return self.frame(self.shots[i].get("dissolve", self.taste["dissolve"])) if i else 0

    def blurred(self, i):
        s = self.shots[i]
        return "color" not in s and s.get("blur", self.taste["faces"]["blur"] != "none")

    # ---------- heads ----------

    def cache(self, clip):
        return self.work / "track" / f"{clip}.json"

    def missing_tracks(self, clips=None):
        clips = clips or sorted({self.shots[i]["clip"] for i in range(len(self.shots)) if self.blurred(i)})
        todo = []
        for c in clips:
            f, p = self.clips[c]["file"], self.cache(c)
            if not (p.exists() and json.loads(p.read_text()).get("stamp") == heads.stamp(f, self.rate)):
                todo.append((f, p, self.rate))
        return todo

    def tracks(self, i):
        """[(x, y, radius per clip frame, seen)] in clip pixels, for every head shot i should blur."""
        s = self.shots[i]
        c, info = self.clips[s["clip"]], self.info[s["clip"]]
        frames = json.loads(self.cache(s["clip"]).read_text())["frames"]
        one = self.taste["faces"]["blur"] != "all"
        out = (heads.main_track if one else heads.all_tracks)(frames, info["w"], info["h"], c.get("ignore", []))
        if s.get("face_radius"):
            r = s["face_radius"] * max(info["w"], info["h"])
            for t, _ in out:
                t[:, 2] = np.clip(t[:, 2], r * .95, r * 1.1)
        return out

    def seen(self, i, tracks):
        a = self.frame(self.shots[i]["start"])
        return np.any([s[a:a + self.n[i]] for _, s in tracks], axis=0) if tracks else np.zeros(self.n[i], bool)

    # ---------- framing ----------

    def place(self, i):
        """Size to decode at, the window to keep, and where it lands on the canvas. Decodes no larger than the canvas needs."""
        s, W, H = self.shots[i], self.W, self.H
        info, z, (cx, cy) = self.info[s["clip"]], s.get("zoom", 1), s.get("center", [.5, .5])
        crop = s.get("fit", self.taste["canvas"]["fit"]) == "crop"
        scale = (max if crop else min)(W / info["w"], H / info["h"]) * z
        k = min(1, scale)
        w, h = round(info["w"] * k / 2) * 2, round(info["h"] * k / 2) * 2
        if crop:
            fit = min(w / W, h / H)
            cw, ch, dest = round(W * fit / z), round(H * fit / z), (0, 0, W, H)
        else:
            cw, ch, fit = round(w / z), round(h / z), min(W / w, H / h)
            dw, dh = min(W, round(w * fit / 2) * 2), min(H, round(h * fit / 2) * 2)
            dest = ((W - dw) // 2, (H - dh) // 2, dw, dh)
        x0, y0 = int(np.clip(cx * w - cw / 2, 0, w - cw)), int(np.clip(cy * h - ch / 2, 0, h - ch))
        return w, h, (x0, y0, cw, ch), dest, scale
