---
name: reelfx-spiral
description: reelfx "Spiral" look - the speaker's own room stays as it is; at the start ONLY the speaker flickers in like a hologram (white-hot frames, cyan/magenta colour-split ghosts, a jitter) while the background stays still; on key words big extruded 3D type lands behind the head with a short flash (the face burns bright, a soft white bloom) while three glowing 3D spiral lines wind round the word like a helix and wave across the frame, the near half of each turn passing in front of the speaker and the far half behind; clean captions with the spoken word lit. Uses the cutout. Use when the user wants "3D text", "spiral lines", "helix", "flash", "glow", "hologram / flicker intro", "keep my background", or names reelfx spiral.
---

# reelfx Spiral

```bash
reelfx spiral clip.mp4                                 # 9:16, words picked by the editor brain, ice colours
reelfx spiral clip.mp4 --words "TAKEN,EVERYONE"        # your 3D words (every place they're said)
reelfx spiral clip.mp4 --palette neon                  # ice | neon | gold | lime
reelfx spiral clip.mp4 --no-render                     # build + snapshots, then edit build/plan_spiral.json
```

It cuts the speaker out (like Studio), so the first run takes longer; re-runs reuse the cutout.

## When to use it

- Hooks, launches, hype lines, "this changed everything" moments: short clips where a few words should hit hard.
- When the speaker's own room should stay (no new background, no frame).
- Not for slow, reflective talk (the flash and lines are loud), and not for screen recordings (no person to cut out).

## Rules

- **3D words:** 1 word, at most one every ~3.2 s, 2-4 per 30 s. Short punchy nouns or verbs (`TAKEN`, `FREE`, `MONEY`).
- **Placement is automatic:** the word sits behind the head when at most a quarter of it is hidden; on tight framing
  (head near the top) it goes in front, high up over the hair, never over the face. Check the snapshots.
- The intro flicker is ~0.75 s. Keep it short: longer reads as a broken video.
- **Spiral lines are the big moment, so they come only a few times:** on the first word, then every other word, at most 3 per
  video. The other words still land in 3D with the flash. The intro is the flicker alone. Lines run through the word, never across the face.

## The plan (`build/plan_spiral.json`)

- `palette`: `ice | neon | gold | lime`.
- `intro`: `{t0, t1}` of the flicker; delete the key to start without it.
- `heroes`: `[{t0, t1, text, y, front, spiral}]`. `spiral` true/false picks which words get the lines. `y` (px, centre of the word) and `front` (true/false) are filled in by the
  placement; set `y` yourself to move a word, `front: true` to put it in front of the speaker.

Edit, then re-run the same command (without `--replan`) to rebuild in seconds.
