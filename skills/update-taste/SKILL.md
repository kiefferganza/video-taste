---
name: update-taste
description: Change the project's saved video taste (TASTE.md and taste.json) from what the user says. Use when they state a lasting editing preference, such as "from now on no dissolves", "captions should always be smaller" or "remember I like longer shots", when they accept an offer to save a correction, or to tidy the taste's corrections. Not for a change to one video only.
compatibility: ffmpeg and uv, for changes to the look.
---

# Update the taste

The taste is two files at the project root that `edit-video` follows for every edit: `TASTE.md`, the judgement in plain words, and
`taste.json`, the exact values. Change what the user asked for and nothing else.

`V` below is `uv run --script <this skill's folder>/../edit-video/scripts/video.py`. If `ffmpeg` or `uv` is missing, give the user the
install command and wait for a yes. Working files go in `edits/_update/`.

**The user's words are the only source.** Do not infer a preference from past edits.

## 1. Read both files

If neither exists, stop and ask the user to run `/setup-video-taste` (they have to type it; you cannot start it). The same goes for starting over
or copying the look of a new reference video. If only one exists, say so and offer to write the other to match before going on.

If they named no change, show the taste in a few lines and ask what should be different.

## 2. Pin down the change

- **Lasting or one-off?** "Always", "never" and "from now on" are lasting. "Make this one darker" belongs in that video's `edit.json`, not here. If you
  cannot tell, ask.
- **Which file?** A value the renderer reads goes in `taste.json`; every field is in `../setup-video-taste/references/taste-files.md`. Judgement, such as
  what to pick or when to cut, goes in `TASTE.md`, under the heading that file gives it. Many changes touch both: "no dissolves" is `dissolve: 0` and a line under **Never**.
- **What does it contradict?** Search all of `TASTE.md`, not just the matching heading. Replace a rule the user has clearly overruled. If they may
  not realise the two clash, quote the old rule and ask which wins. Never leave both.
- **Can it be done?** The renderer has no animated text, zoom moves, speed changes or sound effects. Say so and agree on a plainer stand-in instead
  of saving a rule that cannot be followed.

Ask only what you cannot settle, one question per message, recommended answer first. For "smaller" or "darker", pick a modest step and let the samples settle it.

**Face blur is a promise.** Before turning it off or narrowing it, say who will be recognisable from now on and get a clear yes.

## 3. Show changes to the look

For `canvas`, `grade` or `text`, get a yes from frames before saving. Copy `taste.json` to `edits/_update/taste.json`, make the change there, and run
both with the same clips and words:

```
V sample taste.json CLIP@SECONDS ... --out edits/_update/before --caption "Line one|Line two"
V sample edits/_update/taste.json CLIP@SECONDS ... --out edits/_update/after --caption "Line one|Line two"
```

Use two to four clips, including the darkest and the brightest. Pass `--title` or `--subtitle` when that style is what changed. With no clips, leave them out and a stand-in scene is
drawn; tell the user it only shows text and colour. Open both `samples.jpg` files yourself first, then show them to the user. Adjust until they approve.

Skip this for anything a still frame cannot show, such as sound, pacing or dissolves.

## 4. Save

- Edit the lines and values that change. Keep the rest word for word, and leave out values that equal the plain defaults unless they are already there.
- Add a dated line under **Corrections** in `TASTE.md`, adding the heading at the end if it is missing: `- 2026-01-31: No dissolves; hard cuts only. Was 0.4 s.`
- Run `V taste taste.json`. It must print the taste without an error.

Corrections record what changed and why. The rule itself lives under its own heading or in `taste.json`.

## 5. Report

Show each changed line, before and after. Say that finished videos stay as they are, but rendering an old edit again uses the new taste. If an edit is
in progress, offer to render it again.

## Tidying corrections

When **Corrections** passes about ten lines, or the user asks, offer to tidy it. For each line, make sure its rule is in the main text or
`taste.json`; where two disagree, the later date wins. Show the result, and remove the old lines only on a yes.
