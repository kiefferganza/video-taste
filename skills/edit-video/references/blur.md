# Face blur

When the taste blurs faces it is a **privacy promise**. The detector misses faces in the dark, in profile and at the frame edge, so what the check sheets show is the proof, not the detector's numbers.

The `heads` sheet shows each head up close, brightened, about three times a second. Look for eyes, nose or mouth outside the blur, and for a blur sitting on the wrong person or on nothing. The risky moments are walking in or out, turning, and
the last second of a shot. Look again at doubtful shots with `V check edit.json --shots 3,7 --every 3`.

A face the detector never saw is not in `heads` at all. Scan `shots` and `all` for those, and for reflections, screens and photos.

| What you see | Change |
|---|---|
| Face exposed walking in, out or turning | Move `start` or `end` to drop the moment, or crop past it |
| Blur too small | Set or raise the shot's `face_radius` |
| Blur pulses, or smears over the surroundings | Set `face_radius` to the typical value `check` prints, the same for all shots of one take. Leave it out where the person walks toward or away from the camera |
| Blur on the wrong person, with `faces.blur` set to `main` | An `ignore` box over that person, never where the main person's head goes |
| `no head was found` | See below |

`face_radius` is a fraction of the clip's longer side.

**Turning blur off.** `"blur": false` on a shot is only for shots where no face shows: scenery, hands, the back of a head. Look at the shot up close, start to end, before you set it. `check` then shows it brightened and marked `BLUR OFF`; look again there. Re-check after changing its times or crop.

`main` follows one person per clip and leaves everyone else visible, so tell the user. `all` blurs everyone the detector finds, and small or distant faces can still slip through.
