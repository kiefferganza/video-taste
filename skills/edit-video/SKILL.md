---
name: edit-video
description: Edit the user's own video clips into a finished video that follows the project's saved taste (taste.json). Use for requests to edit, cut together or re-edit clips or footage of any kind, such as "edit the clips in raw/12-24", and for changes to an edit made this way.
compatibility: ffmpeg and uv. Face blur needs macOS.
---

# Edit video

You make the judgement calls: which moments, in what order, whether the result holds up. You write them as data in an `edit.json`. The
script draws it the same way every time, so change the data, never the renderer.

`V` below is `uv run --script <this skill's folder>/scripts/video.py`. `V --help` lists its commands. If `ffmpeg` or `uv` is missing, give the user the
install command and wait for a yes.

**Source clips are read only.** Never move, change or overwrite them. Everything stays on this computer.

## 1. Read the taste

Read `TASTE.md` and `taste.json` at the project root. If there is no `taste.json`, stop and ask the user to run `/setup-video-taste` first (they
have to type it; you cannot start it).

`TASTE.md` decides whatever this file leaves open. What the user says now beats both, for this edit only.

## 2. Look at the clips

`V inspect CLIPS --out edits/<name>/work/look`, and open every sheet. For each clip know what happens and when, the light, who is in it, and any sound worth keeping. Zoom into a stretch with
`--every 0.5` when a moment matters.

Read the one that applies:

- Gym footage: `references/gym.md` (captions from a workout log, counting reps).
- Someone talking to be understood: `references/speech.md` (cutting on sentences, subtitles).

**Facts on screen need a source.** Dates come from the `recorded:` line, never the folder name; an export date is not a recording date. Names, places and numbers come from the
user, a log or something legible in the clip. If sources disagree or one is missing, ask before rendering.

## 3. Write the shot list

`edits/<name>/edit.json`, in the format of `references/edit-json.md`, following the structure and pacing in `TASTE.md`. Choose an output name in `out/` that is not taken.

Done when each shot has a reason to be there and each scene the user named is in, or you can say why not.

## 4. Render

`V render edits/<name>/edit.json`. It finds heads first if blur is on. Only changed shots are drawn again, so iterate freely. For long edits run it in the background. Act on every `warning` and `note`.

## 5. Check your own frames

`V check edits/<name>/edit.json`, then open **every** sheet in `edits/<name>/work/check/`:

- `all`: order, rhythm, and clips that are brighter, darker or warmer than their neighbours. Fix with the clip's `grade` or `exposure`.
- `shots`: framing, spelling, and text against its background. If text sits on something of a similar colour, move the crop, not the caption.
- `heads`: only when faces are blurred. **Read `references/blur.md` first. One exposed frame is a failed edit.**

Fix, render, check again until a full pass finds nothing. The last line of `check` must say the file plays to the end at the planned length.

## 6. Report

- The file, its length, and where each fact on screen came from.
- That you checked sampled frames, not every frame, so they should watch it once before posting.
- That you measured the sound but did not hear it.
- If music may be playing in a clip, or they supplied some, that it can trigger a copyright claim.
- With blur on: who is blurred, who is not, and which shots have it off.

## When the user corrects something

Fix the edit. Then, if it would apply to the next video too, offer to save it to the taste. On a yes, change the value in `taste.json`, or the rule in `TASTE.md`, and add a dated line under
**Corrections**. Show the change. A one-off stays in `edit.json`, under `override` if it is a taste value.
