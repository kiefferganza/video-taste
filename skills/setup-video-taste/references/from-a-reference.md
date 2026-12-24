# From a reference to a taste

`V measure` prints numbers and saves `measured.json` and a sheet with one frame per shot. Every number is a clue to check
against the sheet.

| Measured | Goes to |
|---|---|
| `size`, `picture_area` | `canvas`. A picture area smaller than the frame means bars, so consider `fit: "bars"` |
| `shot_seconds`, `shot_list` | Pacing in `TASTE.md`: the typical length, the range, and where long or short shots fall |
| `dissolves_or_fades` against `hard_cuts` | `dissolve`: 0 if hard cuts rule, else the usual length. A few fades beside many cuts belong in `TASTE.md` as moments, not as the default |
| `plain_dark_screens` | Structure in `TASTE.md`: opening, pause or ending |
| `text` | `text` styles. `size_guess` is `size`, `colour` is `color`, `bottom` is about `y`. Near-equal `right` values mean right-aligned, near-equal centres mean centred |
| `sound.lufs` | `sound.lufs`, kept between -20 and -13 |

**Text.** Tell overlay text from signs in the scene by looking: overlays keep one size and place while the picture changes. Leave out
anything marked `always_on` until you have seen it, since it is usually a logo. The font cannot be measured. Compare the letter shapes with fonts on this
computer (`/System/Library/Fonts`, `/Library/Fonts`, `~/Library/Fonts`), name your closest match and let the samples settle it. `V fonts FILE` lists weights.

**Colour.** A grade cannot be read back from a graded video, only aimed at. `dark`, `mid` and `bright` are luma percentiles, `colour` is
saturation, and `warmth` is red minus blue. `V sample` prints the same five numbers before and after, so adjust `grade` until the user's clips land near the
reference. Stop at close. Different footage should not be forced to equal numbers, and skin must still look like skin.

**Not measurable.** Whether sound is music, speech or room, why a shot was picked, camera movement, animated text and speed changes. Look at the
sheet for what you can and ask the user for the rest. The renderer has no animated text, zoom moves or speed changes. If the reference relies on them,
say so and agree on a plainer stand-in.
