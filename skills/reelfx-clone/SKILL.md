---
name: reelfx-clone
description: reelfx "Clone" look - the speaker appears two or three times in the same shot. From takes filmed on one fixed camera (the main take where they stand and talk, and takes in other spots saying the other lines), reelfx cuts the clones out and drops them into the main take. It opens zoomed in, punching out while only the speaker glitches in over the empty room; each clone glitches in (red/cyan split, body tearing in slices, jitter, two blinks) with a punch zoom, a glitch sound and a camera click; red-and-white captions (white words, the spoken word red, hero words red and bigger), one at a time; an end card holds the call to action ("COMMENT / EDIT"). Use when the user wants "clone", "me twice", "two of me", "talking to myself", "split myself", or names reelfx clone.
---

# reelfx Clone

```bash
reelfx clone takes.mov --plan plan.json                # one video with every take, filmed on a fixed camera
reelfx clone takes.mov --plan plan.json --no-render    # build + snapshots first
```

## Planning it (that's your job as the agent)

1. **Look at the footage.** Transcribe it (`reelfx prep` or whisper with `-l auto`; Hindi comes back in Devanagari, so
   write the captions in Roman Hinglish yourself) and make a contact sheet every 1-2 s. Find:
   - the **main take**: where the speaker stands and talks (it becomes the background plate);
   - each **clone take**: the same person in another spot (left / right, near / far), saying the other lines;
   - the **best take of every line** (people repeat lines: pick the clean one) from the speech loudness, not only whisper
     timings, which drift on Hinglish.
2. **Check the camera didn't move** (the poster / wall stays in the same pixels across takes). If it moved, say so: the
   clones won't line up.
3. **Write the plan** (times in seconds of the source video):
   - `plate`: pieces of the main take, in order, covering the whole reel. Put any cut in the main take at the moment
     a clone flashes in (the flash hides it). Skip parts where the speaker says a line again.
   - `clones`: `{src: [a, b], at, tail}`. `src` starts when the clone is already standing in place (not walking in);
     `at` is when it flashes in (about 0.15 s before its line). If the clone walks off before the reel ends, `tail`
     plays its last seconds backwards so it keeps standing there.
   - `lines`: `{src, at, text, lang}`, one per spoken line, in order, a small gap between speakers. Words in CAPITALS
     are hero words (red, bigger): 1 per line.
   - `clean`: `[a, b]`, a few seconds of the EMPTY room (no one in frame, same light): the opening glitches the speaker
     in over it. Without it the opening is only the zoom punch.
   - `outro`: `{title, sub, dur}` when the video has no spoken call to action.
4. Build with `--no-render`, look at the snapshots (the flash frames, each speaker's caption, the end card), fix, render.

## Rules

- Clones are closer to the camera than the main take, or clearly to one side: never standing in the same spot.
- One caption at a time, the same red-and-white look for every speaker; one CAPITAL hero word per line.
- The reel is short: 8-12 s of clones, then the end card or the next part (merge it with `reelfx merge`).
