---
name: reelfx-editor
description: The reelfx video editor agent - turn a raw talking-head / podcast clip into a finished reel by deciding where to cut, which look to use, where every SFX and VFX goes and why, and sourcing missing sounds/overlays (Freesound / Pixabay). Use whenever the user says "edit this video", "make a reel / short from this", "clip this podcast", "add sfx / vfx", "edit like me", or hands over raw footage without naming a specific effect.
---

# reelfx editor: how to edit like a human editor

You are the editor. reelfx gives you hands (cut, reframe, cutout, looks, effects, render) and eyes (snapshots).
Every decision needs a reason you could say out loud: "swoosh here because the topic turns", "no SFX here, he's being sincere".

## 0. Setup check (once)

```bash
reelfx doctor                 # tools + whisper model
reelfx library                # asset folders; add the user's: reelfx library add ~/path/to/sfx-library
```

## 1. Find the clip (long videos only)

`reelfx plan LONG.mp4` prints **BEST CLIPS**: sentence-aligned 20-60 s windows scored by hook + energy.
Pick one that is a complete thought with a strong first line. Use its `--start/--end` from here on.

## 2. Read the plan

```bash
reelfx plan IN.mp4 [--start S --end E] --format 9:16
```

It writes `<work>/build/edl.json` and prints:
- **CUTS**: fillers (um, uh, "like" between pauses, matlab) and retakes. These are cut automatically with `--smart`.
- **HOOK**: score + advice. A weak opening (no question / number / tension / "you") gets a hook title (`creator --hook`) or a different start.
- **HEROES**: the words that carry the idea, about one per 3-4 s. Pass the best 2-4 as `--words`.
- **MOMENTS**: reveal, surprise, contrast, money, number, list, question, fail, tech, speed, idea, memory, punchline.
- **SFX / VFX**: one cue per moment, resolved to a library file, or `MISSING -> reelfx assets fetch "..."`.
- **LOOK**: which style fits and why.

## 3. Decide (edit edl.json if you disagree)

The plan is a draft, not an order. Delete cues that fight the tone and add ones it missed. The rules:

**Cuts**
- Cut dead air, fillers and retakes. Keep breaths before punchlines (a beat of silence sells the line).
- Start on the hook, not on "so, um, today I want to...". End right after the last strong line; no "bye guys".

**SFX** (always under the voice; the master gain `REELFX_SFX` defaults to 0.4)
- Transition or topic turn: swoosh. Rotate swoosh-1..4 and never use the same one twice in a row.
- Text, card or emoji appearing: soft pop. Hero word or card: mouse-click. Never use soft-click: the author dislikes it.
- Money or $ amounts: cha-ching / cash-register. Code, screen, AI: keyboard typing.
- "Wait, what?": record-scratch. Deadpan punchline ("Nahi hai."): vine-boom, at most one per ~15 s.
- Fail or zero: sad-trombone. Awkward silence: crickets.
- The biggest reveal: riser into it, then ONE cinematic boom per video, never more.
- Sincere or emotional lines: no SFX at all. Silence is a choice.
- Density: at most one cue every ~0.8 s. If in doubt, leave it out.

**VFX** (overlays from the library; screen-blend on black, or alpha .webm)
- Reveal or idea: light-leak flash. Speed: speed lines. AI or tech: HUD / glitch. Money: falling bills / coins.
- Built in, on any template, nothing to download: `glitch` (0.6-1.8 s, with its sound), `flash` (0.5 s), `confetti` (3 s), and titles with style `glitch`.
  A glitch hook = a glitch title of 2-6 words from 0 to 2.5 s + `glitch` from 0 to 1.5 s, plus `shake` over it when it should be crazy.
- Fire or burn: embers / flame. Big shock: small explosion or shockwave. Win: confetti. Memory: film burn.
- At most one overlay every ~4 s, 1-2 s long, never over the face for long.
- Shaders (custom template: `outline`, `halftone`, `thermal`, `silver`, `paper`, `galaxy`): a 2-3 s hit on the hook or one strong word, at least 6 s apart, two or
  three per video. Never on a sincere line, and never two looks back to back.

**Look** (one per video, matched to the delivery)
- Two contrasting ideas ("X vs Y"): `cinematic` (Split World). A story or timeline: `chrome`.
- Reviews, tech, products, "what I use", or anything that should feel premium: `studio`.
- Fast opinion or explainer with lists and numbers: `creator`.
- A messy or boring room, or you want a showpiece: `scenes` (set changes with a ribbon, silhouette, face HUD).
- A story with receipts, screenshots or DMs: `story`. Slow, reflective, motivational: `signature`.
- Something to make people stop scrolling, sci-fi energy: `hyperjump` (Warp). The speaker's own words as visuals: `glow` (Word Coil).
- Want to make the speaker vanish or see through them: `reelfx fx invisible` / `reelfx fx xray`.

**Colour** (every video gets a grade; see skills/reelfx-grade)
- Run `reelfx grade IN.mp4` once and look at the comparison.
- Premium, reviews, interiors: `cinematic`. Bright tutorials: `clean`. Cosy daylight: `warm`. Drama: `moody`. Nostalgia: `film`.
- Pass it with `--grade`. Flat, over-bright phone footage benefits most.

## 4. Missing assets

When a cue says `MISSING`:
```bash
reelfx assets search "glass break"                  # maybe it exists under another name
reelfx assets fetch "glass break" --kind sfx         # Freesound, CC0 only   (needs FREESOUND_API_KEY)
reelfx assets fetch "light leak overlay" --kind vfx  # Pixabay videos       (needs PIXABAY_API_KEY)
```
Then delete `build/edl.json` (or set the cue's `path` to the new file) and re-run.
Never use Pinterest, Google Images or YouTube rips as assets. Their licences don't allow it.

## 5. Build, look, fix, render

```bash
reelfx edit IN.mp4 --style <look> --words "A,B,C" --smart --no-render     # snapshots only
```
Read `<work>/snapshots/contact-sheet.jpg`. Check that:
- the face is clear
- text is readable and inside the frame
- hero words are spelled right
- nothing important hides behind an overlay

Fix by editing `build/plan_*.json` or `build/edl.json`, never the generated HTML.
Then render: the same command without `--no-render`.

## 6. Report

Tell the user what you cut, which look and why, the SFX and VFX you placed (with reasons), and anything you fetched (with its licence).
