---
name: reelfx-studio
description: reelfx "Studio" look - premium tech-creator editing (the polished YouTube/Instagram reviewer style) - wide geometric type (Unbounded), clean lowercase subtitles that brighten word by word, a giant word BEHIND the speaker's head with a small kicker line above it, red-bar lower thirds for specs and numbers, big centred question headings that blur in letter by letter, side callouts beside the head, an "Ask me a question" story sticker, natural colour (no grade), and jump-cut punch-ins (for grid sets behind the speaker, use the Grid template). Use when the user wants "professional / premium / cinematic creator editing", tech reviews, "here's what I use" videos, or names reelfx studio.
---

# reelfx studio

```bash
reelfx studio INPUT.mp4 -o OUT.mp4 [--words "MAC,MONITOR,COLOR"] [--card "Which monitor do you suggest for Mac?"] [--format 9:16|4:5|16:9] [--smart]
reelfx edit INPUT.mp4 --style studio --words "..."
```

How it decides (one designed element per hero moment, never two at once):
- **Short question** (2-7 words ending in "?"): a big centred heading blurs in letter by letter; the subtitle steps aside.
- **Number or spec** ("32 inch", "5 saal", "$2000"): a lower third with a red bar, the phrase in title case and the sentence as a small subtitle.
- **Hero words** alternate between:
  - a giant word behind the head (cutout in front) with a kicker made of the 1-2 words before it ("used my / MAC")
  - a two-line callout beside the head, on the side away from the face ("Color / Accuracy")
- **Story card:** `--card` (or a hook that is a question) pops an "Ask me a question" sticker beside the speaker at neck height.
- **Ink:** white by default; dark when the wall behind is bright (checked per element).
- **Punch-ins:** every sentence alternates wide/close framing (a two-camera feel).

Workflow:
1. Run with `--no-render` and read `snapshots/contact-sheet.jpg`.
2. Check that the giant words sit behind the head (not over the face), and that callouts and cards don't cover the face.
3. Tune `build/plan_studio.json`:
   - `elements[]`: type behind / callout / heading / label / card, plus `t0`, `t1`, `text`, `kicker`, `sub`, `side`
   - `zoom[]`: punch-in keyframes
   Re-run without `--words/--card` to keep your edits.
4. Add `--smart` for the editor brain's SFX. Keep VFX overlays rare in this look: it's a clean style.
