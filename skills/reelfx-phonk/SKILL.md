---
name: reelfx-phonk
description: reelfx "Phonk" look - the hard fan-edit style for reactions, debates, sports and stream moments. Crushed, sharpened picture with a vignette and slow push-ins; small glowing caps typed on letter by letter (key words red/green/cyan/yellow); the screen flashes red on a shout; the ending smears in a vertical blur and snaps sharp on a slow-motion or frozen reaction with a two-colour punchline and a skull as the beat drops. Fast: no cutout. Use when the user wants a "phonk edit", "fan edit", "skull edit", "red flash", "blur transition at the end", "beat drop ending", or names reelfx phonk.
---

# reelfx Phonk

```bash
reelfx phonk clip.mp4                                              # everything picked for you
reelfx phonk clip.mp4 --words "DHONI,VIRAT" --hook "who is the goat?" --punch "Dhoni won?"
reelfx music add track.mp3                                         # your track, the default from now on: its drop lands on the ending
reelfx phonk clip.mp4 --music beat                                 # this time the plain built-in beat (or none, or a file)
reelfx phonk clip.mp4 --no-render                                  # build + snapshots, then edit build/plan_phonk.json
```

## Pick the moment

8-16 seconds, one exchange: a question, an answer, a reaction. Cut the start to the first useful word and the end right after
the strongest reaction. The ending is added on top (2.2 s), so do not leave a pause before it.

## The plan (`build/plan_phonk.json`, times in output seconds)

- `label`: narrator line typed in orange at the top, shown for `label_t1` seconds. Short, or empty.
- `colors`: `{"DHONI": "red"}`. At most one or two per caption; names and the word that stings, never filler. Pick colours that
  read on the clothes behind them (no cyan on a blue shirt).
- `hits`: red flashes. One or two per clip, only on a real shout.
- `cap_y`: top edge of the captions (0.68). Use about 0.55 when the chest is in frame; never on the mouth.
- The face scan already follows one person and cuts to the other; use `shots` only when it picks the wrong one.
- `shots`: `[{t0, x, cut}]` when two people are in a wide picture. `x` is the face's place in the SOURCE frame, 0 left to 1 right.
  It glides between entries and jumps when `cut` is true: cut to whoever answers, then back for the reaction.
- `end`: the most important part. `at` = the moment replayed: the biggest facial expression, not the loudest word. `speed` 0.45 for a
  moving shot; for a face that passes quickly use `speed` 0.2 and `hold` 0.2 (the default after a shout), which slows into it and freezes. Left alone, it looks for the biggest head
  that is whole and still around the last shout; it cannot judge expressions, so check it. `zoom`, `x`, `y` frame
  it (source fractions, centre of the crop): face in the upper half. `text_y` keeps the punchline under the chin.
- `text`: 1-3 words, best as a question ("DHONI WON?").

Edit, then run the same command without `--replan`, `--words`, `--hook`, `--punch` or `--handle` (those write a new plan).

## Check the frames

Face clear of text; whoever speaks is in frame; the freeze is the best face in the clip; punchline spelled right.
Swear words are masked in the captions (F*CK) but the voice is not bleeped. Music the user does not own should be added inside
Instagram / YouTube when posting, not baked in with `--music`.
