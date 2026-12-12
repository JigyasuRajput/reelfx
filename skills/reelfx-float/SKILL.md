---
name: reelfx-float
description: reelfx "Float" look - the clip plays in a rounded glass frame that floats and moves in 3D (drifts, tilts, slides to a new spot each chapter, a light sheen across the glass) over a living colour gradient that starts green and wipes to ocean, sunset and violet as the talk moves on; on key words the frame steps back and the word flies in as 3D GLASS type (stacked depth layers, clear gradient face, light sweep, coloured glow); clean captions with the spoken word lit. Fast: no cutout. Use when the user wants "floating frame", "glass", "3D text", "gradient background", "aesthetic / clean explainer", or names reelfx float.
---

# reelfx Float

```bash
reelfx float clip.mp4                                  # 9:16, words picked by the editor brain
reelfx float clip.mp4 --words "YEARS,AUDIENCE"         # your glass words (every place they're said)
reelfx float clip.mp4 --format 16:9                     # the frame slides to one side, the word takes the other
reelfx float clip.mp4 --no-render                       # build + snapshots, then edit build/plan_float.json
```

No cutout, so it builds and renders fast, and it works on any footage (busy rooms, screen recordings, B-roll).

## When to use it

- Explainers, tips, podcasts, "here's what I learned" talks: anything where the words carry it.
- Footage with a messy or dull room: the frame hides it and the gradient does the work.
- Not for footage where the speaker's surroundings matter (the frame crops to a 4:5 card round the speaker).

## Rules

- **Glass words:** 1 word, at most ~one every 3.5 s, 3-5 per 30 s. Pick nouns and numbers that carry the line
  (`YEARS`, `AUDIENCE`, `MONEY`), not verbs or fillers. Long words (10+ letters) shrink to fit; prefer shorter ones.
- **Colour changes** follow the talk: a new colour on a sentence start after ~5.5 s, or at a natural pause after ~6 s.
  Never more than one change every ~6 s.
- The frame never moves to a new spot while a glass word is up; it steps back for the word and takes its new spot after.

## The plan (`build/plan_float.json`)

- `scenes`: `[{t, look}]` with look `green | ocean | sunset | violet`. Change the order or the times.
- `heroes`: `[{t0, t1, text}]`, the glass words.
- `poses`: `[{t, x, y, ry, rx, rz, s, hero?}]`, where the frame floats to. `x`/`y` are fractions of the frame size,
  `ry`/`rx`/`rz` degrees of turn, `s` scale. Move the frame anywhere by editing these.

Edit, then re-run the same command (without `--replan`) to rebuild in seconds.
