# reelfx

**A free video editor that runs on your laptop.** Drop in a talking-head clip, pick a template, and get a finished reel: captions, cuts, words behind your head, 3D effects, sound effects.

Edit with AI or without it. If you have Claude or another AI agent, it does the whole edit for you. If you don't, the app does it. No subscription, no token limit, no upload, no watermark.

> 🚧 **Building in public.** reelfx works today and gets better every day. Try it, break it, open an issue, or add your own template.

## Watch the launch video

https://github.com/user-attachments/assets/9f226822-6abb-4426-ab24-d3e97cd168fc

<sub>Made with reelfx and HyperFrames. Voice: ElevenLabs. Music: "Product Launch" by Viacheslav Starostin (Pixabay).</sub>

## Showcase

Raw podcast clip in, finished vertical edit out. Every clip below was made by reelfx on a laptop, with one command each.

<p align="center"><img src="docs/showcase/before-after.webp" width="720" alt="Before: the raw 16:9 podcast clip. After: the same moment edited with the Hype template"><br><sub><b>Before → After</b> (Hype template)</sub></p>

<table>
<tr>
<td align="center"><img src="docs/showcase/float-mkbhd.webp" width="240" alt="Float template"><br><b>Float</b><br><sub>glass frame over a moving gradient, 3D glass words</sub></td>
<td align="center"><img src="docs/showcase/keynote.webp" width="240" alt="Keynote template"><br><b>Keynote</b><br><sub>product-film edit, 3D word spiral</sub></td>
<td align="center"><img src="docs/showcase/doodle.webp" width="240" alt="Doodle template"><br><b>Doodle</b><br><sub>marker doodles, moving camera</sub></td>
</tr>
<tr>
<td align="center"><img src="docs/showcase/glass.webp" width="240" alt="Glass template"><br><b>Glass</b><br><sub>frosted glass, shatter transition</sub></td>
<td align="center"><img src="docs/showcase/papercut.webp" width="240" alt="Paper Cut template"><br><b>Paper Cut</b><br><sub>paper collage, scissor cuts</sub></td>
<td align="center"><img src="docs/showcase/grid-mkbhd.webp" width="240" alt="Grid template"><br><b>Grid</b><br><sub>the room swaps to animated grid sets</sub></td>
</tr>
<tr>
<td align="center" colspan="3"><img src="docs/showcase/studio-mkbhd.webp" width="720" alt="Studio template in 16:9"><br><b>Studio</b> (16:9: every template also exports 16:9 and 4:5)<br><sub>giant words behind the head with a camera push, clean subtitles, lower thirds</sub></td>
</tr>
</table>

<sub>Showcase clips use short excerpts of public videos (The Joe Rogan Experience, Mark Zuckerberg, Marques Brownlee) to demonstrate the editing styles. All rights to the original footage belong to their owners.</sub>

## Install: one command

**macOS**, in Terminal:

```bash
curl -fsSL https://raw.githubusercontent.com/igennova/reelfx/main/install.sh | sh
```

**Windows**, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/igennova/reelfx/main/install.ps1 | iex
```

Then start the editor (on Windows, in a new terminal):

```bash
reelfx app
```

<sub>It installs what's missing (FFmpeg, whisper.cpp, Node; on Windows also Git and Python) with Homebrew or winget, and downloads a Whisper model once (~1.1 GB). When a new version is out, the app shows **Update available**: one click gets it. Windows support is new: tell us what breaks. Details: [install by hand](docs/GUIDE.md#install-macos-and-windows).</sub>

## Three ways to edit

**1. In the app.** `reelfx app` opens the editor in your browser. Two modes, one switch at the top:
- **✦ AI:** type what you want (*"make it hype, AI and MONEY behind my head, confetti at the end"*). The AI fills in the editor; change anything, then export. Use your own Claude subscription (through Claude Code), or a Claude, OpenAI, Gemini or OpenRouter key.
- **Manual:** pick a template on the left, drag effects from the right onto the timeline, and export. No AI needed.
- **Live preview:** what you pick plays live in the Preview tab and updates as you change things; Export is the only render.
- **Several clips?** Drop them together, put them in order, press **Join clips**, then edit them as one video.
- **Paste a link, get shorts:** paste a YouTube, podcast or talk link. reelfx downloads it on your computer, finds the best clips (what viewers replayed most, strong first lines, questions with their answer, big reactions) and exports each one as its own 9:16 short, framed on the speaker, with a template that suits it. About 5 shorts from 10 minutes, 12 from an hour. With or without AI. Only use your own videos or videos you have permission to clip.

**2. One command.**

```bash
reelfx hype my-clip.mp4        # or studio, grid, float, keynote, doodle, glass, papercut, creator…
reelfx shorts https://youtu.be/…    # a link or long video -> its best clips, each edited as a short
```

**3. With your AI agent.** In Claude Code, Cursor or any agent that speaks MCP, just say:

> edit ~/Downloads/clip.mp4 for reels

The agent reads the transcript, picks the template and the words, looks at the frames, fixes them and renders. In Claude Code, add reelfx as a plugin (after the install above):

```
/plugin marketplace add igennova/reelfx
/plugin install reelfx@reelfx
```

[Other agents and Claude Desktop](docs/GUIDE.md#edit-with-claude-or-any-ai-agent-optional).

## Templates

A template is the whole edit in one go. Effects (glitch, flash, confetti, glitch titles, text styles, overlays, zooms, and shaders that turn you into ink dots, heat colours, silver, a paper cutout, a galaxy or echo lines) go on top, on any part you choose.

| Template | Look | Speed |
|---|---|---|
| **Hype** | phrase slams, neon tunnel, glitch cuts | Pro |
| **Studio** | giant words behind your head, camera push, lower thirds, question headings | Pro |
| **Grid** | the room swaps to animated grid sets behind you | Pro |
| **Keynote** | product-film edit, 3D word spiral, letterbox | Pro |
| **Doodle** | marker doodles drawn around you, moving camera | Pro |
| **Glass** | frosted glass panes, shatter transition | Pro |
| **Paper Cut** | paper collage, scissor cuts, ransom letters | Pro |
| **Float** | your clip in a glass frame floating over a moving gradient, 3D glass words | ⚡ Fast |
| **Halo** | no subtitles: words hang in your room and the camera flies to them, dives through your first line, big words stand behind you | New |
| **Spiral** | your own room stays; you flicker in like a hologram, 3D words land behind your head with a flash, glowing spiral lines wind round a few of them | New |
| **Phonk** | hard fan edit: crushed picture, glowing typed caps, red flash on shouts, a blur that snaps into a slow-motion reaction with the punchline on the beat drop | ⚡ Fast, new |
| **Gallery** | your own pictures, screenshots or clips stand up in 3D behind you, in your real room, and turn past as you talk | New |
| **Room** | the camera pulls out of your video into a dark 3D room: the line types itself in glowing letters, 3D tiles light up as you say them | ⚡ Fast, new |
| **Clone** | you two or three times in the same shot: clones from your other takes glitch in, Studio-style captions, a call-to-action end card | Claude / CLI |
| **Creator** | outlined captions, white-box hero words, emoji | ⚡ Fast |
| **Signature** | Anton captions, red title cards | ⚡ Fast |
| **Story** | floating card, typed captions, receipts | ⚡ Fast |
| **Captions & Effects** | your full video plus the effects you pick | ⚡ Fast |

**⚡ Fast** templates never cut you out of the background, so they export in a fraction of the time. **Pro** ones cut you out for words behind your head and 3D scenes.
Every template exports 9:16, 4:5 and 16:9. All of them, with every option: [the guide](docs/GUIDE.md#templates).

## Make your own template

Each template is one Python file that writes HTML + GSAP, rendered with [HyperFrames](https://github.com/heygen-com/hyperframes). If you can build it in a web page, you can make it a video look. Or ask your AI agent to write one. [How](docs/GUIDE.md#make-your-own-template).

## Contributing

Issues and pull requests are welcome: new templates, bug reports with the clip that broke it, Windows and Linux fixes, faster renders. Please only share footage you have the right to use.

**Next up:** Linux, faster 3D renders, more templates.

## More

- [The guide](docs/GUIDE.md): the app in detail, every template and 3D effect, AI agents and MCP, the editor brain, colour grading, how it works, known limits.
- [AGENTS.md](AGENTS.md): instructions for AI agents.
- MIT licence. reelfx runs HyperFrames, whisper.cpp, FFmpeg, GSAP and Three.js as separate tools: [credits and licences](docs/GUIDE.md#credits-and-licences).
