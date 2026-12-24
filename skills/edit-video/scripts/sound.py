"""The soundtrack: runs of clip sound, optional music, then one overall level."""
import subprocess
from media import loudness, probe

EVEN = "acompressor=threshold=0.08:ratio=4:attack=30:release=600:knee=6,"
LEVEL = -17            # LUFS each clip is brought to before mixing; the compressor threshold is set for this
STEREO = "aresample=48000,aformat=channel_layouts=stereo"


def runs(e):
    """Shots in a row that continue one take share one run, so cuts inside it are silent. Plain colour shots borrow
    the sound of the take beside them, which lets a drop to black tail off."""
    out = []
    for i, s in enumerate(e.shots):
        if "clip" not in s:
            if out and out[-1]["last"] == i - 1:
                out[-1]["last"] = i
            continue
        if not e.info[s["clip"]]["audio"]:
            continue
        p = out[-1] if out else None
        if p and p["last"] == i - 1 and p["clip"] == s["clip"]:
            here = p["start"] + (e.at[i] - e.at[p["first"]]) / e.fps
            if abs(here - s["start"]) < 1.5 / e.fps:
                p["last"] = i
                continue
        first, start = i, s["start"]
        if not out:
            while first and "clip" not in e.shots[first - 1] and start - e.n[first - 1] / e.fps >= 0:
                first -= 1
                start -= e.n[first] / e.fps
        out.append({"clip": s["clip"], "start": start, "first": first, "last": i})
    return out


def mix(e):
    """work/mix.wav, exactly as long as the video."""
    t, total = e.taste["sound"], e.at[-1] / e.fps
    plan = e.sound if e.sound is not None else runs(e) if t["clips"] else []
    cmd, g, names, level = ["ffmpeg", "-v", "error", "-y"], "", [], {}
    for j, r in enumerate(plan):
        c, at = e.clips[r["clip"]], e.at[r["first"]] / e.fps
        dur = e.at[r["last"] + 1] / e.fps - at + t["crossfade"]          # runs overlap, which crossfades them
        dur = min(dur, e.info[r["clip"]]["duration"] - r["start"], total - at)
        if r["clip"] not in level:
            l = loudness(c["file"])
            level[r["clip"]] = max(-15, min(15, LEVEL - l[0])) if l else 0
        gain = r.get("gain_db", c.get("gain_db", level[r["clip"]]))
        head = t["fade_in"] if j == 0 else t["crossfade"]
        tail = t["fade_out"] if r["last"] == len(e.shots) - 1 or "color" in e.shots[r["last"]] else t["crossfade"]
        head, tail = max(.01, min(head, dur / 2)), max(.01, min(tail, dur / 2))
        cmd += ["-ss", f"{r['start']:.4f}", "-t", f"{dur:.4f}", "-i", str(c["file"])]
        g += (f"[{j}:a:0]{STEREO},volume={gain:.2f}dB,{EVEN if t['even_out'] else ''}afade=t=in:d={head:.3f},"
              f"afade=t=out:st={dur - tail:.4f}:d={tail:.3f},adelay={round(at * 1000)}:all=1[r{j}];")
        names.append(f"[r{j}]")
    if names:
        g += f"{''.join(names)}amix=inputs={len(names)}:normalize=0,apad,atrim=0:{total:.4f}[clips];"
    if e.music:
        m, l = e.music, loudness(e.music["file"])
        gain = (LEVEL - l[0] if l else 0) + (m.get("level_db", t["music_db"]) if names else 0)
        cmd += ["-stream_loop", "-1", "-ss", f"{m.get('start', 0):.4f}", "-t", f"{total:.4f}", "-i", str(m["file"])]
        g += (f"[{len(plan)}:a:0]{STEREO},volume={gain:.2f}dB,afade=t=in:d={max(.01, t['fade_in'])},"
              f"afade=t=out:st={max(0, total - t['fade_out']):.4f}:d={max(.01, t['fade_out'])},apad,atrim=0:{total:.4f}[music];")
        if names and t["duck"]:
            g += ("[clips]asplit[clips][key];[music][key]sidechaincompress=threshold=0.06:ratio=5:attack=40:release=600[low];"
                  "[clips][low]amix=inputs=2:normalize=0[all]")
        elif names:
            g += "[clips][music]amix=inputs=2:normalize=0[all]"
        else:
            g += "[music]anull[all]"
    elif names:
        g += "[clips]anull[all]"
    else:
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
        g += f"[0:a]atrim=0:{total:.4f}[all]"
    raw, out = e.work / "mix-raw.wav", e.work / "mix.wav"
    subprocess.run(cmd + ["-filter_complex", g, "-map", "[all]", "-ar", "48000", str(raw)], check=True)
    l = loudness(raw)
    gain = min(30, t["lufs"] - l[0]) if l else 0
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(raw), "-af", f"volume={gain:.2f}dB,"
                    f"alimiter=limit={10 ** (t['peak_db'] / 20):.4f}:level=0:attack=2:release=80", "-ar", "48000", str(out)], check=True)
    raw.unlink()
    return out
