# video-taste

Three Claude skills for editing your own clips, of any kind, in a style you set once.

- **`/setup-video-taste`** works out your taste from a reference video, a finished edit you like, or a few questions. It shows sample frames for you to approve, then writes `TASTE.md` (the rules in plain words) and `taste.json` (the exact values). Run it once per project. It works in an empty folder, and you can rerun it to start over.
- **`edit-video`** edits clips to that taste. Say "edit the clips in `raw/12-24`". It picks moments, writes the shot list, renders, checks its own frames and reports. When you correct it, it offers to remember.
- **`update-taste`** changes the taste when you say so: "from now on, no dissolves". It keeps both files in step, points out rules that clash, and shows before and after frames when the look changes.

## Install

You need `ffmpeg` and [`uv`](https://docs.astral.sh/uv/). Python packages are fetched on first use.

As personal skills, from this folder. Link all three, since they use each other's files:

```bash
ln -s "$PWD/skills/setup-video-taste" "$PWD/skills/edit-video" "$PWD/skills/update-taste" ~/.claude/skills/
```

Or as a Claude Code plugin, from this folder. Then type `/video-taste:setup-video-taste`:

```bash
claude plugin marketplace add "$PWD" && claude plugin install video-taste@video-taste
```

## Use

1. Open Claude Code in a new or existing folder and type `/setup-video-taste`.
2. Put clips in `raw/<name>/`.
3. Say "edit the clips in `raw/<name>`".
4. When your taste changes, say so, or type `/update-taste`.

```
my-videos/
  TASTE.md  taste.json      your taste
  raw/12-24/                your clips, never changed
  edits/12-24/edit.json     the shot list
  out/                      finished videos
```

One ready-made taste is included: `quiet-dark-film`, a dark, still look with hard cuts, small captions, room sound and the main person's face blurred.

## What it handles

Portrait and landscape clips, mixed frame rates, HDR (HLG and PQ), clips with no sound or no people, music you supply, subtitles from an SRT file, and hard cuts or dissolves.

It does not do speed changes, animated text, moving crops, still photos or sound effects.

## Good to know

- **Face blur needs macOS**, because it uses Apple's Vision framework. So does reading text from a reference video. The rest does not depend on it but has only been run on a Mac, and the default font is a Mac font, so elsewhere set `font` in `taste.json`.
- **Watch the video once before posting.** Checks look at sampled frames, and sound is measured, not heard.
- **Clips are processed on your computer.** Claude looks at still frames from them while editing.
- Music in a clip, or music you add, can trigger a copyright claim.
