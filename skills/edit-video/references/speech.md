# Talking clips

Words decide the cuts. Get a transcript with times before choosing moments.

1. **Transcript.** Use an SRT the user has, or a transcriber already on this computer (`mlx_whisper`, `whisper`, `whisper-cli`). For example
   `mlx_whisper CLIP --output-format srt --output-dir edits/<name>/work`. If none is there, or a model must be downloaded, say what and how big, and ask first. Clips are not uploaded to a transcription service.
2. **Cut on sentences.** Start about 0.1 s before the first word and end about 0.2 s after the last. Drop false starts and long pauses, and keep the meaning: never join halves of different sentences into something they did not say.
3. **Hide jump cuts.** Between two pieces of one take, change `zoom` by at least 1.2×, or cover the join with another clip while the talk runs on under it. That needs a `sound` list (`edit-json.md`).
4. **Subtitles.** If the taste wants them, correct names and misheard words in the SRT, then set it as the clip's `srt`. Long cues wrap; split any over two lines. Show uncertain names to the user.
5. **Level.** Speech leads. Keep `music_db` at -10 or lower and `duck` on.
