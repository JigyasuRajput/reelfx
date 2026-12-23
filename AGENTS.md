# reelfx for AI agents

reelfx is a command-line video editor built for agents (Claude Code, Cursor, Codex, Gemini CLI, anything with a shell).
You are the editor's brain: you pick the clip, the style and the hero words, look at the snapshots, adjust the plan, and render.
reelfx is the hands: transcription, cuts, reframing, cutout, 3D effects, text, SFX, rendering.

## First, check the machine

```bash
reelfx doctor          # every dependency, with the exact fix for anything missing
reelfx doctor --fix    # also downloads a Whisper model if none is found
```

## Connect over MCP (recommended)

`reelfx mcp` is a stdio MCP server; this repo's `.mcp.json` registers it for Claude Code.
- Tools: `merge`, `analyze`, `templates`, `effects`, `preview` (returns frames you can see), `get_plan`/`set_plan`, `render`, `job`, `frames`, `assets_search`, `assets_fetch`, `grade_compare`.
- Prompts: `edit_video`, `podcast_to_shorts`, `review_edit`.

The loop is always:
1. analyze
2. decide
3. preview and look
4. fix (up to 3 rounds)
5. render
6. frames to verify
7. report

Without MCP, use the CLI below; it's the same engine.

## Think first: the editor brain

Before choosing anything, run `reelfx plan IN.mp4`: it tells you what to cut, how strong the hook is, the hero words, every SFX/VFX cue with a reason, and which look fits.
Then build with `--smart` to apply it. The full playbook (when to cut, which sound for which moment, when to stay quiet) is `skills/reelfx-editor/SKILL.md`. Read it.

## The loop

1. **Pick a style** (`reelfx styles` lists them; `reelfx styles show NAME` prints one, including `notes` written for you).
2. **Find the moment.** For a long video, transcribe once with `reelfx prep IN.mp4`, read `build/words_src.json`, and choose `--start/--end` seconds around one complete thought (8–40 s).
3. **Choose hero words**: 1–3 words that carry the idea (for `cinematic`, two contrasting words: warm side first).
4. **Build without rendering** and look at the snapshots:
   ```bash
   reelfx edit IN.mp4 --style cinematic --start 15.3 --end 24.6 --words "FAMILIAR,SURPRISING" --no-render
   ```
   Open `<work>/snapshots/*.png` (or `contact-sheet.jpg`). Check: is the face clear, is text readable and inside the frame, are hero words spelled right?
5. **Fix by editing the plan**, never the generated HTML: `<work>/build/plan_fx_<effect>.json` or `plan_clean.json`
   (word timings, hero words, colours, beats). Transcript mistakes: fix `build/words_src.json` (keep `t1 > t0`), then re-run with `--replan`.
6. **Render**: the same command without `--no-render` (add `--draft` for a fast preview). Everything is cached, so re-runs take seconds until the render.

## Commands

| Command | Use |
|---|---|
| `reelfx edit IN.mp4 --style NAME` | edit with a preset; any flag you pass (`--format`, `--sfx`, `--no-captions`, `--words`, `--theme`) wins over the preset |
| `reelfx fx EFFECT IN.mp4` | one 3D effect directly: `split` `timeline` `coil` `warp` `helix` (polished), `orbit` `holo` `comic` `impact` (experimental) |
| `reelfx signature IN.mp4 --words A,B,C` | red title cards style (picture band, Anton captions, red words) |
| `reelfx creator IN.mp4 --words A,B [--hook TEXT]` | outlined captions, white-box hero words, yellow keywords, emoji, hook title |
| `reelfx clean IN.mp4 --theme yellow` | giant word behind the head, bold karaoke captions, punch-ins |
| `reelfx halo IN.mp4 [--words A,B] [--accent volt]` | no subtitles: words pinned in the room, a camera that flies to them (needs a speaker who sits back; close up it uses moving words) |
| `reelfx prep IN.mp4` | transcript, cuts and cutout only; prints the work folder |
| `reelfx merge A.mp4 B.mp4 [C.mp4…] -o joined.mp4 [--crossfade 0.4]` | join several clips into one video first, then edit the joined file |
| `reelfx shorts URL [--template float] [--count 5] [--list]` | a link or long video -> its best clips, each rendered as a short with a template that suits it; every command also takes a link (yt-dlp) where it takes a file. Only clip videos the user owns or may clip |
| `reelfx export ["EDIT NAME"] [--shape 4:5] [--no-captions] [--draft]` | export a story cut from several clips in the app ("Cut into a story"): its pieces, B-roll and white word-by-word captions, as an MP4 |
| `reelfx styles new NAME --from cinematic` | make a personal style in `~/.config/reelfx/styles/NAME.json`, then edit its JSON |

Common flags: `--format 9:16|4:5|16:9|source`, `--start/--end` (source seconds), `--no-cut`, `--drop 3.2-4.5,10-12` (cut these parts out) and `--keep 6-7.5` (keep a pause), both in source seconds, `--lang auto|en|hinglish|hi` (caption language; auto writes Hindi speech as Hinglish), `--work DIR`, `--no-render`, `--draft`, `--replan`, `-o out.mp4`.

## Style files

```json
{
  "description": "what it looks like, one line",
  "look": "fx",            // fx, clean, signature or creator
  "effect": "split",       // for fx
  "theme": "yellow",       // for clean
  "format": "4:5",
  "captions": true,
  "sfx": 0.4,              // 0 mutes effect sounds
  "words": ["OPTIONAL", "DEFAULT", "HEROES"],
  "notes": "guidance for the agent using this style"
}
```

## Rules of thumb

- Keep the speaker's face clear: if a snapshot has text or 3D objects over the eyes, change the hero word timing or pick another style.
- 9:16: no text in the red safe zones (the app's top bar, the username/caption area, the buttons column). Each build lists any in `build/safezone.json` and paints them on `snapshots/safe-zones.jpg`; fix them before rendering.
- SFX stay under the voice (default 0.4). Don't raise them unless asked.
- Downloaded clips: only edit footage the user has the right to use.
- Rendering is CPU/GPU heavy (minutes). Run it in the background if your harness allows it.
