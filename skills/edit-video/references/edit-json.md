# edit.json

Paths are relative to the folder holding `edit.json`. Times are seconds in the source clip. Unknown fields are errors.

```json
{
  "output": "../../out/night-market.mp4",
  "clips": {
    "street": { "file": "../../raw/12-24/IMG_0001.MOV" },
    "stall": { "file": "../../raw/12-24/IMG_0002.MOV", "grade": 0.85, "exposure": 0.3 }
  },
  "shots": [
    { "color": "#000000", "seconds": 0.6, "text": ["December 24, 2026"], "style": "title" },
    { "clip": "street", "start": 2.0, "end": 4.6, "text": ["December 24, 2026"], "style": "title" },
    { "clip": "stall", "start": 10.0, "end": 15.5, "text": ["Fried Noodles", "₱80"] },
    { "clip": "stall", "start": 15.5, "end": 19.0, "zoom": 1.7, "center": [0.4, 0.6], "text": ["Fried Noodles", "₱80"] }
  ]
}
```

| Top level | |
|---|---|
| `taste` | Path to the taste. Default `../../taste.json` |
| `override` | Taste values for this edit only, in the shape of `taste.json`, such as `{"canvas": {"width": 1920, "height": 1080}}` |
| `sound`, `music` | See below |

| Clip | |
|---|---|
| `grade` | Grade strength for this clip, to match its neighbours |
| `exposure` | Stops brighter or darker before the grade, for a clip shot too dark or bright |
| `gain_db` | Volume change, replacing the automatic levelling |
| `srt` | Subtitles timed to the clip. Shown in the `subtitle` style wherever the clip is used |
| `ignore` | Boxes `[x0, y0, x1, y1]`, as fractions of the clip, where a head is never blurred |

| Shot | |
|---|---|
| `color`, `seconds` | A plain screen instead of a clip. Neighbouring sound carries over it |
| `zoom`, `center` | Crop in from 1 up, around a point given as fractions of the clip. `center` also picks which part of a wide clip a tall frame keeps |
| `fit` | `crop`, `bars` or `blur`, replacing the taste's |
| `text`, `style`, `delay` | Lines, text style (default `caption`), seconds before they appear. Repeat the same `text` on following shots to hold it |
| `subtitles` | `false` hides the clip's subtitles in this shot |
| `dissolve` | Seconds of blend from the shot before. It uses footage after that shot's `end`, so the clip must run on that long |
| `blur`, `face_radius` | See `blur.md` |

## Sound

Left out, each shot plays its own sound, and shots that continue one take play as one run. Clips are levelled to match and the result is brought to the taste's loudness.

To lay one recording under several shots, list all runs yourself. Shots not covered are silent:

```json
"sound": [{ "clip": "street", "start": 1.4, "first": 0, "last": 3 }, { "clip": "stall", "start": 10.0, "first": 4, "last": 6, "gain_db": 2 }]
```

`first` and `last` are shot numbers from 0. `start` is where the clip's sound begins.

Music the user supplied: `"music": { "file": "../../raw/song.mp3", "start": 12.0, "level_db": -8 }`. It loops if short. `level_db` replaces the taste's `music_db`. To cut on its beat, choose shot lengths that match.

## Limits

No speed changes, animated text, moving crops, still photos or sound effects. HDR phone clips are converted to standard range. Output is H.264.
