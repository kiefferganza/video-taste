---
name: setup-video-taste
description: Set up this folder for video editing. Works out your taste from a reference video, a finished edit or a few questions, shows you sample frames, and saves it for the edit-video skill. Run once per project, or again to start over. For smaller changes, use update-taste.
disable-model-invocation: true
---

# Set up a video taste

A **taste** is two files at the project root that `edit-video` follows for every edit:

- `TASTE.md`: the judgement, in plain words. What to pick, how to pace it, what never to do.
- `taste.json`: the exact values the renderer reads.

Explore, present what you found, settle one question at a time, get a **look approved from frames**, then write.

`V` below is `uv run --script <this skill's folder>/../edit-video/scripts/video.py`. `V --help` lists its commands. If `ffmpeg` or `uv` is
missing, give the user the install command and wait for a yes. Put working files in `edits/_setup/`. Source clips and
references are read only.

## 1. Explore

Look for `taste.json`, `TASTE.md`, clips (in `raw/` or loose), finished videos in `out/`, and music. An empty folder is normal.

If clips exist, run `V inspect CLIPS --out edits/_setup/look` and open the sheets. Know what kind of footage it is, its shape,
and whether people and speech are in it.

**If a taste already exists**, show it in a few lines and ask whether to change parts of it or start over. To change parts, use the
`update-taste` skill and stop here. To start over, go on, and copy both old files to `edits/_setup/previous/` before step 5 replaces them.

## 2. Find the starting point

Say what you found in two or three lines, then ask which to start from, recommending the first that fits:

- **A finished edit they like**, theirs or already in `out/`.
- **A reference video**, as a local file. If they only have a link, ask them to save a copy here.
- **A ready-made taste** from `tastes/` beside this file. `quiet-dark-film` is dark, still and quiet: hard cuts, small text, room sound.
- **A few questions**, starting from the plain defaults (`V taste` prints them).

For a video, run `V measure FILE --out edits/_setup/reference` and open its sheet. Read `references/from-a-reference.md` to turn the
numbers into a taste. Borrow **structure only**: footage, logos, watermarks, music and wording stay with their owner.

## 3. Ask what is left

One question per message, recommended answer first, so the user can reply in a word. Skip whatever the reference, the clips or
an earlier answer already settled.

1. **Shape and length.** Vertical 1080×1920, wide 1920×1080 or square, and roughly how long. When clips have another shape: fill the frame by cropping, or show them whole.
2. **On-screen text.** None, a small caption per scene, a title or date, subtitles for speech.
3. **Colour.** Natural, or a direction: darker, warmer, muted, punchy.
4. **Sound.** The clips' own sound, music they supply, or both, and which leads.
5. **Faces.** Leave them, blur the main person, or blur everyone. Blur needs macOS. Say that `edit-video` treats this as a promise.
6. **Pacing**, if nothing was measured. Quick cuts, or long takes.
7. **Never.** Anything they dislike in other people's edits.

Done when each row has an answer from the user, a measurement or an accepted default.

## 4. Approve the look from frames

Draft `edits/_setup/taste.json` (every field: `references/taste-files.md`). `V taste FILE` checks it. Then:

```
V sample edits/_setup/taste.json CLIP@SECONDS ... --out edits/_setup/samples --caption "Line one|Line two" --title "..."
```

Use three to six of the user's clips, including the darkest and the brightest. With no clips yet, leave them out and a stand-in scene is drawn;
tell the user it only shows text and colour. Open `samples.jpg` and one full-size sample yourself first and fix anything unreadable.
Then put them in front of the user with your draft of `TASTE.md`, and ask what to change.

Repeat until they approve. A yes to a description is not a yes to the look.

## 5. Write

- `taste.json` and `TASTE.md` at the root.
- `raw/` and `out/`, if missing.
- If the folder is a git repository, offer to ignore `raw/`, `out/` and `edits/*/work/`.

Finish by telling the user: put clips in `raw/<name>/`, then say "edit the clips in `raw/<name>`". To change the taste
later, they can just say so ("from now on, no dissolves"), or edit either file by hand.
