# The taste files

## taste.json

Only values that differ from the plain defaults are needed. `V taste` prints all defaults, and `V taste FILE` prints a file with them filled in. Unknown
names are errors. Sizes, margins and shadows are pixels on a frame whose short side is 1080, and scale with the canvas.

| Field | Meaning |
|---|---|
| `canvas.width`, `height`, `fps` | Output. `fps` is text: `"30000/1001"`, `"24000/1001"`, `"25"`, `"60"` |
| `canvas.fit` | For clips of another shape: `crop` fills the frame, `bars` shows the whole clip on black, `blur` shows it over a blurred copy |
| `grade.strength` | How far to go from neutral, 0 to about 1.5. Clips can override it |
| `grade.saturation` | 1 is unchanged, 0 is grey |
| `grade.gamma` | Above 1 darkens midtones, below 1 lifts them |
| `grade.brightness` | Scales everything. Below 1 holds highlights back |
| `grade.contrast` | 0 none, 0.5 punchy |
| `grade.fade` | Lifts black, 0 to about 0.1 |
| `grade.tint` | Red, green, blue multipliers. `[1.03, 0.985, 0.93]` is slightly warm. Not scaled by `strength` |
| `text.caption`, `title`, `subtitle` | Text styles. Add others by any name and use them as a shot's `style` |
| `dissolve` | Seconds of blend at each cut. 0 is a hard cut |
| `faces.blur` | `none`, `main` (the most prominent person) or `all` (everyone found) |
| `sound.clips` | Use the clips' own sound |
| `sound.crossfade`, `fade_in`, `fade_out` | Seconds |
| `sound.even_out` | Compress clip sound so quiet and loud parts sit together |
| `sound.lufs`, `peak_db` | Loudness and ceiling of the finished video |
| `sound.music_db` | Music level against clip sound when both play. -10 sits under speech, 0 is equal |
| `sound.duck` | Lower the music further while the clips are loud |

A text style:

| Field | Meaning |
|---|---|
| `font`, `font_index` | Font file, and the face inside a `.ttc`. `V fonts FILE` lists them |
| `size`, `line_height`, `color`, `uppercase` | |
| `align`, `margin` | `left`, `center` or `right`, and the distance from that edge |
| `y` | Baseline of the first line, as a fraction of frame height. With `"grow": "up"`, of the last line |
| `max_width` | Fraction of the frame before a line wraps |
| `delay` | Seconds into the first shot of a caption before it appears |
| `shadow` | `color`, `blur`, `dx`, `dy` |
| `outline` | `color`, `width` |
| `box` | `color`, `opacity` (0 is no box), `pad` |

Phone apps cover roughly the bottom fifth and right edge of vertical video with buttons. Mention it if text goes there.

## TASTE.md

What the numbers cannot say, for an editor who has never met the user. Exact values stay in `taste.json`. Keep to a page, with these headings, dropping any that has nothing to say:

- **The idea.** Two sentences, ending with the tie-breaker: when unsure, pick the option that…
- **Structure.** How it opens, the repeating pattern, pauses, how it ends, total length.
- **Pacing.** Typical shot length and range, when to hold, when to cut.
- **Choosing shots.** What to look for and what to skip.
- **Framing.** Wide against close, how far to crop in, movement.
- **Words on screen.** What gets a caption, wording, how dates and numbers are written, where facts come from.
- **Sound.** What leads, what stays under.
- **Faces.** What was promised.
- **Never.** The user's own list.
- **Corrections.** Empty at first. `update-taste` adds dated lines here.

`tastes/quiet-dark-film/TASTE.md` is an example.
