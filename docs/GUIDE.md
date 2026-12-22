# reelfx guide

Everything beyond the [README](../README.md): every template and effect, install details, AI agents, and how it works inside.

## Contents

- [The app (no terminal needed)](#the-app-no-terminal-needed)
- [Templates](#templates)
- [3D effects pack](#3d-effects-pack)
- [Install (macOS and Windows)](#install-macos-and-windows)
- [Edit with Claude or any AI agent (optional)](#edit-with-claude-or-any-ai-agent-optional)
- [Make your own template](#make-your-own-template)
- [How it works](#how-it-works)
- [The editor brain](#the-editor-brain)
- [Colour grading](#colour-grading)
- [Styles](#styles)
- [Usage](#usage)
- [Known limits](#known-limits)
- [Credits and licences](#credits-and-licences)

## The app (no terminal needed)

```bash
reelfx app
```

This opens a CapCut-style editor in your browser at `http://127.0.0.1:8765`.
1. Drop a video.
2. Analyze the speech. The transcript appears; tap words to make them hero words. If Whisper misheard a word, double-click it, type the right spelling and press Enter: every template's captions use your fix (it's saved next to the video, so it stays when you trim or switch templates).
3. Pick a template from the gallery.
4. Choose the format, colour grade, captions and smart SFX/VFX.
5. Export, and download the MP4.

**Live preview.** There's no preview render to wait for. Pick a template and the **Preview** tab builds the real edit in the background and plays it live (HyperFrames' own player). Change the words, colours, captions or effects and it updates a few seconds later. Sounds and VFX overlays you drop on the timeline play instantly on your video. The first build of a template takes longest (it listens to your voice, and the cutout templates cut you out once); after that it's cached. Export is the only render.

**Templates come in two kinds:**
- **⚡ Fast edits (2D):** Captions & Effects, Creator, Signature, Story, Float. They never cut you out of the background, so they export in a fraction of the time.
- **Pro edits (cutout & 3D):** Hype, Keynote, Doodle, Glass, Paper Cut, Studio, Grid, Scenes, Punchy. They cut you out for words behind your head and 3D scenes, so they take longer.

**Categories:** All · Captions · Cinematic · Viral · Party · Story.

**Templates and effects are different things.**
- A **template** (left panel) is the whole edit in one go: captions, cuts, sounds and the look.
- An **effect** (right panel, **Effects** tab) goes on one part of your video. Drag it onto the timeline where you want it, or click it to put it on the whole video (or the part you selected). It shows as a bar you can move, stretch or delete.

The effects:
- **Text styles:** bold karaoke, cinema, creator, studio, signature, story, boxed, highlight, pop pills, bounce
- **Background** (cuts you out, slower): focus blur, colour room
- **Overlays:** light leak, confetti, glitch, speed lines
- **Motion and look:** punch zoom, shake, black-and-white
- **Title:** your own text

**Shaders tab:** a look painted on you, on your background or on the whole picture, for a part of the timeline.

| Shader | What it does | Paints | Colours |
|---|---|---|---|
| **Outline Echo** | striped lines spread out from your body over the background | background | lime, white, orange, violet, sky |
| **Pop Halftone** | black ink dots like a pop-art print, on a flat colour that changes as you talk | you, background or everything | mix, blue, orange, yellow, green, pink |
| **Thermal** | heat-camera colours with a glow round you | you, background or everything | heat, ice, acid |
| **Silver** | you turn to polished metal, with light sliding over it | you or everything | silver, gold, rose, steel |
| **Paper Cutout** | a photo cut out of paper: torn white edge, shadow, moving like stop motion; on everything, the room becomes a crumpled sheet | you, background or everything | cream, kraft, blue, red, green |
| **Galaxy** | deep space inside you: nebula clouds and twinkling stars drift through, with a glow round you | you, background or everything | cosmic, blue, ember, aurora |

They are loud: 2 to 3 seconds on a hook or a strong word works best (20 seconds is the most for one). In `edits.json`: `{"type": "halftone", "on": "person", "color": "blue", "t0": 2, "t1": 4.5}`.

**Sounds and VFX tabs:** browse your own sound and overlay library (every folder you added with `reelfx library add`), listen or watch, then click to add one at the playhead or drag it onto the timeline.

These run on the **Captions & Effects** template: your full video, no cuts unless you switch them on. From the terminal: `reelfx custom clip.mp4 --captions-style neon` or `--edits edits.json`.

Everything runs on your machine. Projects live in `~/.reelfx/projects`, and template preview clips go in `~/.reelfx/previews/<template>.mp4`.

**AI mode and Manual mode.** The switch at the top changes the whole editor.
- **✦ AI:** the left panel becomes the AI editor. Type what you want, in your own words: *"make it hype, put AI and MONEY behind my head"*, *"clean captions only, cut the silences"*, *"confetti at the end"*. The AI reads your transcript and the editor brain's plan, then fills in the editor: template, hero words, format, grade, trim, captions and effects on the timeline, with a short reason for each choice. You can change anything, ask for follow-ups (*"remove the confetti"*, *"use Float instead"*), preview and export.
- **Manual:** the templates gallery and the effects; no AI anywhere.

**Connect an AI** (the button in AI mode). Use the one you have:

| Option | What you need |
|---|---|
| **Claude (your subscription)** | Press **Connect Claude** and log in with your Pro or Max plan on the page that opens. reelfx installs [Claude Code](https://claude.com/claude-code), Anthropic's free tool, first if it is missing. The login stays in Claude Code; reelfx never sees your password. No API key, nothing extra to pay. The Claude desktop app alone is not enough. By hand: `curl -fsSL https://claude.ai/install.sh \| bash` on macOS, `irm https://claude.ai/install.ps1 \| iex` on Windows, then `claude auth login` |
| **Claude API key** | a key from console.anthropic.com, or `ant auth login` once, or `ANTHROPIC_API_KEY` |
| **OpenAI** | a key from platform.openai.com (default model `gpt-5`, change it in the dialog) |
| **Google Gemini** | a key from aistudio.google.com (default `gemini-2.5-flash`) |
| **OpenRouter** | a key from openrouter.ai, any model it serves (default `openrouter/auto`) |

Keys are saved only on your computer (`~/.reelfx/config.json`, readable only by you) and sent only to the provider you pick. Without any AI, every template still works in Manual mode.

### Safe zones (Reels, TikTok, Shorts)

On a 9:16 video the apps cover parts of the picture with their own buttons and text. Every template keeps its text out of them: captions sit above the username and caption area and clear of the like / comment / share column, and big words stay below the top bar. Press **Safe zones** under the player to see them over your video (red: always covered, yellow: covered only when a viewer expands the caption). Every build checks the real position of every piece of text (HyperFrames' layout check) and lists anything in the red; the snapshots folder gets a `safe-zones.jpg` with the zones painted on, and agents get the same picture and list from `preview`.

### New editor (in progress)

Open http://127.0.0.1:8765/editor and drop all your clips at once: talking, screen recordings, random shots, pictures. Each one shows its real picture (move over it to look through it) and gets a name from the first words said in it; your own files are never renamed or changed. reelfx marks the line that would open a video best, words said twice and long pauses; press one to play it. Click a name to change it.

**The timeline** is at the bottom. Press **+** on a clip, drag it down, or press **Add all clips**.
- **Your video** plays one piece after the other and closes every gap by itself. Drag a piece to move it, drag its edges to trim it, press **Split** (or S) to cut it at the white line.
- **B-roll** covers your video while the voice keeps going. Drop a clip on that row; it stays on the same moment when you change what is before it.
- **Cut pauses and repeats** takes out the long silences and the words said twice. A round **+** on a cut brings back what was cut there.
- **Undo** takes back every change on the timeline. Nothing you cut is lost: your clips stay whole.

**The chat** is next to your clips. Connect your Claude once (or another AI in the main app), then type what you want: *"make a 30 second reel with a strong hook"*, *"cut the boring parts, keep my order"*.

- You see a **plan** first: every part with its words and length, what plays over it, and what is left out. Press a part to watch it. **Make it** puts the edit on the timeline; **Undo** takes all of it back.
- Keep talking to change it: *"shorter"*, *"start with the line about money"*, *"show the screen recording when I say ads"*. Small changes to an edit you already made go on the timeline right away, with Undo.
- **It uses few tokens.** The AI reads the words of your clips, and looks at each clip once, as one sheet of 12 small frames. It never gets the video. Every answer shows what it used; a plan that needs a second look costs about twice as much.
- **What is sent:** those words and small frames go to the AI you connected. Your video files stay on this computer.
- **First cut without AI** opens with your strongest line, cuts long pauses and repeats, and puts silent clips over the talking.
- **It checks its own work.** Before you see a plan, reelfx measures it with no AI: a warm-up instead of a hook, a sentence cut off at the end, the wrong length, B-roll over the hook or hiding the speaker, the same footage twice. When it finds something, or the edit has B-roll or zoom to look at, the AI watches frames of the edit as it will look and fixes what is really wrong. A fix is kept only if it measures no worse. **How I made it** under the answer lists each step; you see them as it works.
- It cuts, orders, adds B-roll, **punches in** on exact words (*"zoom in when I say 1.2 billion"*) and changes the **captions** (*"captions off"*, *"bigger captions, a bit higher"*). Text titles, music and effects are not in this editor yet.
- **Shape** is the shape of the finished video. A clip of another shape fills the frame, or press **Show it whole** to see all of it over a blurred copy.

**Captions** are on the video as you edit: white, in the Studio font, each word lighting up as it is said, a few words at a time and a new line at every cut. On 9:16 they stay clear of the app's username, caption and buttons. Only what you hear gets captions (not muted pieces, not B-roll). **Fix a word** by clicking it on the video, or open the **Captions** tab to read every line and click any word there; leave it empty to take the word out. A fix belongs to the clip, so it shows everywhere that clip is used, in the export and in what the AI reads, and the heard words are kept (`words_fix.json`), so Undo always works.

**On the video:** drag the picture to choose what stays in the frame, and scroll over it to zoom in (the piece is picked on the timeline; **Reset frame** puts it back). Drag the captions up or down, and scroll over them to make them bigger or smaller; on 9:16 they stop before the app's top bar and username area. A plain click still plays. Each drag or zoom is one Undo, and the export does exactly the same.

After you drop clips, a **What next?** box says the two ways on: tell the AI what to make, or put the clips on the timeline yourself.

**Export** (top right) makes the MP4 on this computer, from your original files, exactly as the timeline plays: pick the shape, captions on or off, **Full** (1080p) or **Quick draft** (half size, a few seconds). You can keep editing while it works, or press **Stop**. Then **Download** it or **Show in folder**; exports are kept in `~/.reelfx/edits/<id>/exports/`. A 37 s reel from 4K phone clips takes about 20 s on an M-series Mac. From a terminal: `reelfx export "Edit name" [--shape 4:5] [--no-captions] [--draft] [-o out.mp4]` (no name: the newest edit).

Keys: space plays, S splits, Delete removes, arrows move one frame (Shift: a second), Alt + arrows move the picked piece, Cmd/Ctrl + Z is undo, Cmd/Ctrl + scroll zooms. It is saved as you go.

### Several clips

Drop several clips at once (or pick them together) and the app lists them: put them in order, tick **Crossfade** if you want soft joins, and press **Join clips**. They become one video (one size, frame rate and sound; a clip of another shape sits whole over a blurred copy of itself, a clip with no sound gets silence), and you edit it like any other. The timeline marks where each clip starts.

From a terminal: `reelfx merge a.mp4 b.mp4 c.mp4 -o joined.mp4 [--crossfade 0.4] [--format 9:16]`. In Claude or any MCP agent: *"join these three clips and edit them with Float"* (the `merge` tool).

### Paste a link, get shorts

**Only use your own videos or videos you have permission to clip.**

Paste a YouTube link (or a podcast, talk or interview: any link [yt-dlp](https://github.com/yt-dlp/yt-dlp) supports) under the drop box and press **Get shorts**. reelfx downloads the best MP4 up to 1080p into the project, like a dropped file, and listens to it. A video longer than 75 seconds gets its **Best clips** under the player, with the times, the first words and why each was picked. How many depends on the length (about 5 for 10 minutes, 9 for half an hour, 12 for an hour, 20 at most), or choose a number yourself. Tick the ones you want, keep **Best for each clip** or pick one template for all, and press **Export shorts**: each clip renders as its own short (9:16; a 16:9 source is reframed to follow the speaker), ready to watch and download. **Edit this clip** trims to one clip instead, so you can change words and effects before exporting it. **Edit this clip** is also the place to fix a pick.

How clips are picked, with no AI: whole sentences, 8 to 60 seconds, scored on what viewers replayed most (YouTube's own graph, when the video has one), a strong first line, a question that gets its answer, and a shout or laugh near the end. It cannot follow a joke or a story the way a person does. With an AI connected, ask it for one clip at a time (*"find the funniest moment and make it Phonk"*): it reads the transcript and the same list, picks the part, the template and the words, and you export that edit. **Export shorts** always uses reelfx's own list. In Claude over MCP, the agent can do the whole batch, punchlines included.

There is nothing to install for this: reelfx brings its own downloader (yt-dlp, a few MB, in `~/.reelfx/yt-dlp`) and gets a newer one by itself when a site stops working with the old one.

From a terminal, every command takes a link wherever it takes a file (downloaded once into `~/.reelfx/downloads`, reused after that):

```bash
reelfx shorts https://youtu.be/…                       # the best clips, each with a template that suits it, in this folder
reelfx shorts https://youtu.be/… --template phonk --count 5
reelfx shorts https://youtu.be/… --list                # only list the clips and their times
reelfx creator https://youtu.be/… --start 62 --end 104 # one part, any template
reelfx fetch https://youtu.be/…                        # just download it; prints the file
```

In Claude or any MCP agent: *"make 3 shorts from https://youtu.be/…"*. `analyze` accepts a link and names the downloaded file to use after that.

## Templates

**Skills** are finished looks: code for the pieces plus a style guide (`skills/reelfx-<name>/SKILL.md`) that tells Claude where and when to use them. Over MCP, Claude reads it with `skill("papercut")`.

| Skill | What it does | Command |
|---|---|---|
| **Keynote** | Cinematic product-film editing: graded shots with letterbox, grain and anamorphic flares, an opening push-in, big serif words behind the head, the speaker cut out over live motion graphics (grid floor, hologram rings, waves, light, particles), an orange scene where the words turn on a 3D spiral beside the clip, a name lower third, counting numbers, light-leak transitions | `reelfx keynote clip.mp4 --name "Name" --title "Role" [--palette ember\|ion\|mono]` |
| **Hype** | High-energy creator editing: on the strongest lines the spoken words slam onto the speaker's chest in tall red type while the hero word lands in chrome letters behind the head, a neon light ribbon swoops in behind the speaker, the room turns into a neon light tunnel on the biggest line, colour-split glitch cuts, punch-ins with a shake, bold captions with the spoken word lit. Palettes red, violet, acid | `reelfx hype IN.mp4` |
| **Grid** | The Studio type system on a moving set: every other line the room swaps to an animated grid behind the speaker (a dark grid wall with a red glow behind the head, or a perspective grid floor with a red horizon), opened and closed with a circle wipe from the face; big words land behind the head on the grid, clean subtitles, lower thirds, question headings. B-roll is left alone | `reelfx grid clip.mp4 [--words "CGI,PROBLEM"]` |
| **Doodle** | The clip stays full screen with a moving camera (push-ins, punch-in zooms on the face on hero words, whip pans with motion blur, zoom jump-cuts, small shakes) while white marker doodles are drawn around the speaker: a hand-drawn outline traced around the body, crowns, sparkles, lightning, skulls, question marks, arrows, big handwritten words behind or beside the head, handwritten captions with a highlighter swash | `reelfx doodle clip.mp4 [--words "UNSCRIPTED,KILLS"]` |
| **Glass** | Premium frosted glass: the clip in a floating glass pane over its own blurred room with drifting colour light, the speaker cut out in front of a frosted slab, clear glass letters behind the head, frosted caption pills, numbers as glass stat cards that count up, glass icon tiles for what is said (💰 🤖 💡 🧟), a shatter transition (cracks, then flying shards) on topic changes, and a rail hook (a train of moments rushes up a rail, brakes, the clip zooms forward) | `reelfx glass clip.mp4 [--palette aurora\|clear\|gold] [--words "CREATIVE,AI"]` |
| **Paper Cut** | Handmade paper collage: the clip printed on a torn paper card, the speaker as a white-border sticker on kraft paper, scissors that cut the frame along a dotted line on topic changes (the halves fall away), hero words in cut-out ransom letters (behind the head in sticker scenes), captions on torn paper strips with a highlighter, marker underlines, tape labels, 12 fps stop-motion jitter, scissor and paper sounds. B-roll is detected and shown full frame | `reelfx papercut clip.mp4 [--palette kraft\|newsprint\|pastel] [--words "TWO,CREATIVE,AI"]` |

**Creator styles** (2D, no cutout, fast), ported from the author's own reels:

| Look | What it does | Command |
|---|---|---|
| **Float** | Your clip in a rounded glass frame that floats and moves in 3D (drifts, tilts, slides to a new spot each chapter, a sheen across the glass) over a living gradient that starts green and wipes to ocean, sunset and violet; on key words the frame steps back and the word flies in as 3D glass type. No cutout, so it's fast | `reelfx float clip.mp4 [--words "YEARS,AUDIENCE"]` |
| **Spiral** | Your own room stays as it is. At the start only you flicker in like a hologram (white-hot frames, colour-split ghosts) while the background stays still; on key words big 3D type lands behind your head with a short flash and on a few of them three glowing 3D spiral lines wind round it, passing in front of you and behind you. On tight framing the word goes in front, over your hair, never over your face. Palettes: ice, neon, gold, lime | `reelfx spiral clip.mp4 [--words "TAKEN,EVERYONE"] [--palette neon]` |
| **Phonk** | Hard fan edit for reactions, debates, sports and streams. Crushed, sharpened picture with a heavy vignette and a slow push-in; small glowing caps typed on letter by letter (key words red, green, cyan or yellow, each keeping its colour); the screen flashes red on a shout; then the frame smears up and down and snaps sharp on a slow-motion reaction with the punchline and 💀 as the beat drops. The beat is a plain one made from the bundled CC0 sounds; Add your own track in the app (**Music**) or with `reelfx music add track.mp3`: its drop is found and lined up with the ending, and it stays your default (`--music beat` or `none` for one video). Tracks stay on your computer; post only with music you may use. Fast, no cutout. Skill: `reelfx-phonk` | `reelfx phonk clip.mp4 --words "DHONI,VIRAT" --hook "who is the goat?" --punch "Dhoni won?"` |
| **Gallery** | Add your own pictures, screenshots or clips and they stand up in 3D behind you, in your real room, on a curved wall that turns one card at a time on your words. On wide clips the camera first pulls back inside your own footage to make room, and a second row turns the other way above. 6 to 12 pictures look best. `reelfx gallery clip.mp4 --images folder/` |
| **Room** | On the key lines the camera pulls out of your video into a soft dark 3D room: your clip hangs there as a card, the line types itself in glowing letters, and tiles light up as you say them (icons for people, money, time, video..., numbers like "15+", or your own pictures); then it swings across the tiles and dives back into you. With AI, the AI picks the tiles. No cutout, so it's fast. `reelfx room clip.mp4` |
| **Clone** | You, two or three times in the same shot. Film on a fixed camera: the main take where you stand and talk, then the other lines from other spots (left, right, closer). reelfx cuts the clones out of their takes and drops them into the main one. It opens zoomed in while only you glitch in over the empty room; each clone glitches in (red/cyan split, slices, blinks) with a punch zoom, a glitch sound and a camera click; white Studio-style captions follow every line; an end card holds your call to action. A small plan says which part is which: Claude writes it for you (skill `reelfx-clone`) | `reelfx clone takes.mov --plan plan.json` |
| **Signature** | Widescreen picture in a band, tall Anton captions rising in, red words, full-screen red title cards that wipe in on hero words and a white-then-black closing card | `reelfx signature clip.mp4 --words "FAILURE,CLOSER,GOAL"` |
| **Studio** | Premium tech-creator edit: wide geometric type, clean subtitles brightening word by word, giant words behind your head with a camera push, red-bar lower thirds, question headings, story-sticker card, natural colour, punch-ins | `reelfx studio clip.mp4 --words "MAC,MONITOR" --card "Which monitor for Mac?"` |
| **Scenes** | You're lifted into cinematic sets (two bundled rooms, your images, or local FLUX with `--prompt`) that change on hero words behind a glossy ribbon; paper-silhouette scene with serif headline; face-tracking HUD; arc text | `reelfx scenes clip.mp4 --words "SMART,AI"` |
| **Story** | Storytime format: your clip in a floating card on a colour that shifts per chapter, receipts that slap on, typed lowercase captions with a cursor | `reelfx story clip.mp4 --proof dm.png@6` |
| **Creator** | Hook title typed on, heavy outlined Montserrat captions, hero words in white boxes beside you with a flash and punch-in, yellow keywords, emoji pops | `reelfx creator clip.mp4 --words "SMART,CREATIVE"` |

Also in the repo (earlier work, still usable): `reelfx clean` (giant word behind the head + karaoke captions + punch-ins) and `reelfx worldswap` (portal into an AI-generated world).

## 3D effects pack

| Effect | What it does | Command |
|---|---|---|
| **Split World** | A glowing seam tears open behind your head: a warm golden world on one side, a glitchy neon world on the other; on each hero word its world floods the frame. Cinematic text: letterbox, thin wide-tracked titles that blur into focus, film subtitles | `reelfx fx split clip.mp4 --words "FAMILIAR,SURPRISING"` |
| **Chrome Timeline** | A big twisted silver pipe (wound with chrome cables) runs behind you and rolls as you talk (level in wide shots, a diagonal sash behind your head in close-ups); every word stands on it as a chrome milestone, and hero words fly out from behind you and slam in as chrome lettering (halo shockwave, sparks, soft clicks) | `reelfx fx timeline clip.mp4 --words "FAMILIAR,SURPRISING"` |
| **Word Coil** | A glowing 3D spiral made of your own words: each word lands at your collar as you say it, and everything said winds up around you and behind your head (neon rails, sparks, bloom) | `reelfx fx coil clip.mp4` |
| **Warp Tunnel** | Just before your first hero word the room flashes away and you hyper-jump through a tunnel of light; every hero word is another jump (shockwave ring, the tunnel shifts to its colour). Streaks rush past in front of you but never cross your face. Cinematic text | `reelfx fx warp clip.mp4 --words "FAMILIAR,SURPRISING"` |
| **DNA Helix** | Two ribbons of light twist around you over a soft nebula, behind your head and in front of your body (fading away over your face); hero words flare it in their colour and send a surge up the helix. Cinematic text | `reelfx fx helix clip.mp4 --words "FAMILIAR,SURPRISING"` |
| **Skeleton X-ray** | A scanner sweep turns the shot into an X-ray: dark room, glowing negative body, and a radiograph skeleton that follows your real pose (MediaPipe) | `reelfx fx xray clip.mp4 --words "SMART,CREATIVE"` |
| **Invisible** | You dissolve away on a hero word; only a refracting ghost with a glowing outline stays over the empty room (a clean plate rebuilt from the footage), then you come back | `reelfx fx invisible clip.mp4 --words "VANISH,BACK"` |

**Experimental** (older, not yet at the same quality bar):

| Effect | What it does | Command |
|---|---|---|
| **Orbit** | Tilted rings, planets with light trails, and the words you say flying in to circle your head | `reelfx fx orbit clip.mp4` |
| **Hologram Grid** | The room de-rezzes into a neon holodeck (grid floor, horizon, wireframes); you flicker into a hologram with laser scans | `reelfx fx holo clip.mp4` |
| **Comic Panels** | Your own key moments become inked comic panels that burst out from behind you and stack up in 3D | `reelfx fx comic clip.mp4` |
| **Impact Letters** | Heavy 3D chrome letters slam down behind your head on key words: sparks, dust, molten cracks, frame shake | `reelfx fx impact clip.mp4` |

Every effect also does word-by-word captions, silence cuts, a 9:16 reframe for 16:9 clips, and sound effects on the beats.

In Claude Code you just say it:

> clip 7:21 of this YouTube talk where he says "to sell something familiar…" and edit it like crazy with the chrome timeline

> put a glowing spiral of his words around him in ~/Downloads/podcast.mp4

> put a DNA helix around me in ~/Downloads/clip.mp4

> make my podcast clip go into a warp tunnel on "and that's when it hit me"

## Install (macOS and Windows)

All you need is a laptop. Everything below is free. The one-command way:

```bash
curl -fsSL https://raw.githubusercontent.com/igennova/reelfx/main/install.sh | sh
```

It clones reelfx to `~/reelfx`, installs ffmpeg, whisper-cpp and node with Homebrew if they're missing, sets everything up and downloads a Whisper model (~1.6 GB, once). By hand, it's the steps below.

**Windows**, in PowerShell:

```powershell
irm https://raw.githubusercontent.com/igennova/reelfx/main/install.ps1 | iex
```

It clones reelfx to `~\reelfx`, installs Git, Python, Node and FFmpeg with winget if they're missing, downloads whisper.cpp's Windows build into `~\.reelfx\whisper`, makes the Python venv, puts `reelfx` on your PATH (`~\.reelfx\bin`), links the agent skills and downloads a Whisper model. Open a new terminal afterwards so the PATH change applies. `reelfx`, the app and the MCP server work the same as on a Mac.

**Updates.** When there is a newer reelfx on GitHub, the app shows **Update available** at the top: it lists what is new, and **Update now** gets it, restarts the app and reloads the page. If the new version doesn't start, the old one is put back. Your projects and settings live in `~/.reelfx` and are not touched. In a terminal:

```bash
reelfx update
```

`reelfx update --check` only lists what is new. The app asks GitHub when it opens and every few hours; set `REELFX_NO_UPDATE_CHECK=1` to turn that off. Copies on your own branch are left alone. A copy from before this button needs the install command above once more.

Requirements: Python 3.10+, Node 18+ (for `npx`), ffmpeg, whisper.cpp with a model, and optionally mflux for world swap.

```bash
brew install ffmpeg whisper-cpp node
```

```bash
mkdir -p ~/.cache/whisper && curl -L -o ~/.cache/whisper/ggml-large-v3-turbo.bin https://huggingface.co/ggerganov/whisper.cpp/resolve/main/ggml-large-v3-turbo.bin
```

```bash
git clone https://github.com/igennova/reelfx.git && cd reelfx && ./install.sh
reelfx doctor --fix      # checks everything, downloads a Whisper model if you don't have one
```

`install.sh` creates a `.venv` (numpy), links `reelfx` into `~/.local/bin`, and links the skills into `~/.claude/skills/`.
FLUX is never installed or downloaded by default. Only world swap and `reelfx scenes --prompt` use it: install [mflux](https://github.com/filipstrand/mflux) (`pip install mflux` in its own venv), and the first run downloads FLUX.1-schnell (4-bit, several GB). Scenes uses its two bundled rooms otherwise, and world swap takes your own image with `--bg`.

Environment (all optional):

| Variable | What it does |
|---|---|
| `REELFX_WHISPER_MODEL` | path to a `ggml-*.bin` model (default: first one found in `~/.cache/reelfx`, `~/.cache/whisper`, `~/models`) |
| `REELFX_FLUX` | path to `mflux-generate` |
| `REELFX_FLUX_MODEL` | FLUX model id (default `mflux-community/flux-1-schnell-mflux-q4`) |
| `REELFX_LOCK` | a command prefix that holds a machine-wide lock around heavy steps (Whisper, background removal, FLUX, render) |
| `REELFX_SFX` | effect sound volume, 0 to 1 (default `0.4`, sits under the voice; `0` mutes SFX) |
| `REELFX_STYLES` | folder for your own styles (default `~/.config/reelfx/styles`) |
| `REELFX_HYPERFRAMES` | HyperFrames CLI version for npx (default `hyperframes@0.9.46`) |
| `REELFX_YTDLP` | use this `yt-dlp` instead of the one reelfx gets for itself |

## Edit with Claude or any AI agent (optional)

You don't need any AI subscription to use reelfx: the app and every template work on their own.
If you do use Claude Code, Cursor or another agent, it can drive reelfx like an editor: pick the moment, the template and the hero words, look at the frames, fix them, and render.

reelfx ships an MCP server, so any agent can edit with it: Claude Code, Claude Desktop, Cursor, Windsurf, or anything that speaks MCP.

```bash
reelfx mcp        # stdio server; your agent app starts it for you
```

| App | How to connect |
|---|---|
| Claude Code | **plugin (easiest):** `/plugin marketplace add igennova/reelfx`, then `/plugin install reelfx@reelfx`. You get the MCP server, all the template skills (`/reelfx:reelfx-spiral`…) and the `reelfx` command. Inside this repo it's also automatic (`.mcp.json`); or by hand: `claude mcp add reelfx -- /path/to/reelfx/bin/reelfx mcp` |
| Claude Desktop | Settings → Developer → Edit config, add `"reelfx": {"command": "/path/to/reelfx/bin/reelfx", "args": ["mcp"]}` under `mcpServers` |
| Cursor | `.cursor/mcp.json` (project) or `~/.cursor/mcp.json`, same entry as above |

**Tools:**

| Tool | What it does |
|---|---|
| `merge` | join several clips into one video before editing |
| `analyze` | transcript, cuts, hook score, hero words, moments, suggested template, best clips |
| `templates`, `effects` | the catalogues |
| `preview` | builds the edit and returns its frames as an image, so the agent sees its work; on 9:16 it also lists any text under the Reels/TikTok/Shorts buttons and bars |
| `get_plan`, `set_plan` | read and fix words, timings, positions |
| `render` | the final MP4, or as a background job polled with `job` |
| `frames` | verify the final video |
| `assets_search`, `assets_fetch` | find or download sounds and overlays |
| `grade_compare` | compare colour grades |

**Prompts (the loops):**
- `edit_video`: analyze, decide, preview, look, fix (up to 3 rounds), render, verify, report.
- `podcast_to_shorts`: finds the best clips of a long video and edits each one.
- `review_edit`: a strict editor checklist on a finished video.

**Resources:** `reelfx://playbook`, `reelfx://templates`, `reelfx://effects`.

In any connected agent, just say *"edit ~/Downloads/clip.mp4 for reels"* or run the `edit_video` prompt.

## Make your own template

reelfx is meant to grow with its users. There are two ways to add a look:

**1. A style (no code).** A style is one JSON file that bundles a template with your settings (format, captions, words, sound level, notes):

```bash
reelfx styles new mine --from cinematic     # -> ~/.config/reelfx/styles/mine.json
reelfx edit clip.mp4 --style mine
```

**2. A new template (code).** Each template is one Python file that writes a [HyperFrames](https://github.com/heygen-com/hyperframes) composition (HTML + GSAP), so if you can build it in a web page, you can make it a video look:
1. Copy a template such as `reelfx/looks/hype.py` to `reelfx/looks/<name>.py`. Its `build(r, ...)` gets the prepared clip (transcript, cutout, head tracking) and returns the times to snapshot.
2. Add a `<name>` command in `reelfx/cli.py`, next to the others.
3. Add it to the app's gallery in `reelfx/app/server.py` (`TEMPLATES`) and give it an icon in `reelfx/app/static/index.html`.
4. Write `skills/reelfx-<name>/SKILL.md`: the style guide that tells an AI agent when and how to use it.
5. Run it on a clip, look at `snapshots/contact-sheet.jpg`, render, and open a pull request with a short clip of the result.

## How it works

```
raw clip ─► Whisper (word timestamps) ─► cut silences / dead air ─► 9:16 reframe on the speaker (16:9 input)
        ─► person cutout (HyperFrames remove-background, aligned frame-by-frame to the cam)
        ─► look builder writes a HyperFrames composition (HTML + GSAP) ─► check ─► snapshots ─► render MP4
```

- 16:9 podcast clips are reframed to 9:16 around the speaker. Multi-camera footage is handled: camera cuts are detected and the crop follows the head inside each shot. Use `--format 16:9` or `--format source` to keep the shape, or `--format 4:5` (1080×1350) for the Instagram feed: full-size in the feed, still a Short on YouTube.
- Every step is cached in `<clip>.reelfx/<look>/`, so re-running after an edit takes seconds.
- Each look writes an editable plan (`build/plan_clean.json`, `build/plan_worldswap.json`) where you, or Claude, can change the giant words, punch-in times, caption spelling, reveal time or portal position, then re-run.
- `--no-render` builds the project and snapshots only (`snapshots/contact-sheet.jpg`); `--draft` renders fast.
- Sounds come from your own library folders first (Pixabay, Freesound…, indexed with `reelfx library add`). Anything missing comes from the 25 real CC0 sounds that ship with reelfx in [`reelfx/sounds`](../reelfx/sounds) (camera shutter, scissors, whooshes, pops, clicks, impacts, glitch, riser, paper, marker, glass break…), so a fresh install sounds right with no setup. Synthesised sounds are only a last resort (`REELFX_SYNTH_SFX=1` forces them).

## The editor brain

reelfx doesn't just apply effects, it decides like an editor:

```bash
reelfx plan clip.mp4                      # cuts (fillers, retakes), hook score, hero words, moments, SFX/VFX cues, best look, best clips
reelfx edit clip.mp4 --style creator --smart --words "A,B"   # apply: smart cut + every SFX/VFX cue on top of the look
```

- Moments map to sounds and overlays by meaning: money gets cha-ching, "wait, what?" gets a record scratch, AI gets keyboard typing plus a HUD, the big reveal gets a riser and the one cinematic boom, speed gets speed lines, a win gets confetti.
- The rules come from a real editor's library notes: rotate swooshes, at most one boom per video, no SFX on sincere lines.
- The plan is `build/edl.json`, which you or your agent can edit before rendering.
- **Asset library:** `reelfx library add ~/my-sfx` indexes your own SFX/VFX folders (their README tables become searchable meanings).
- `reelfx assets search "glass break"` finds the best match; `reelfx assets fetch "glass break" --kind sfx` downloads a CC0 sound from Freesound (`FREESOUND_API_KEY`) or a Pixabay overlay (`PIXABAY_API_KEY`), with the licence saved next to it.
- Media is never committed to this repo.
- The full editing playbook for agents is [skills/reelfx-editor](../skills/reelfx-editor/SKILL.md).

## Colour grading

`reelfx grade clip.mp4` renders the original frame next to every look.
Any command takes `--grade cinematic | clean | warm | moody | film | <HyperFrames preset>`.

How it works:
- It measures the clip (brightness, blown highlights, colour cast), corrects it, then applies the look: teal shadows with warm highlights, skin protected, highlight roll-off.
- When a person cutout exists, it grades the room slightly darker than the subject (a power window), so the speaker pops.
- It finishes with vignette and grain.
- `creator` defaults to `clean`; `keynote` and `hype` to `cinematic`; Studio and the rest stay ungraded unless you pass `--grade`.

## Styles

A style is one JSON file that bundles a whole edit: effect, format, captions, SFX level and notes for the agent.

```bash
reelfx styles                                   # cinematic, chrome, glow, hyperjump, punchy, signature, creator (+ yours)
reelfx edit clip.mp4 --style cinematic --words "FAMILIAR,SURPRISING"
reelfx styles new mine --from cinematic         # -> ~/.config/reelfx/styles/mine.json, edit it, then --style mine
```

| Style | Look | Format |
|---|---|---|
| `cinematic` | Split World, letterbox, film subtitles | 4:5 |
| `chrome` | Chrome Timeline, hero words slam in | 16:9 |
| `glow` | Word Coil | 9:16 |
| `hyperjump` | Warp Tunnel, a jump on every hero word | 9:16 |
| `punchy` | giant word + bold karaoke captions + punch-ins | 9:16 |
| `signature` | the author's motivational style: picture band, Anton captions, red words, full-screen red title cards | 9:16 |
| `studio` | premium tech-creator: wide type, words behind the head, red-bar lower thirds, question headings | 9:16 |
| `creator` | the author's energetic style: hook title, outlined captions, white-box hero words, yellow keywords, emoji | 9:16 |

Using Cursor, Codex or another agent instead of Claude Code? Point it at [AGENTS.md](../AGENTS.md).

## Usage

```bash
reelfx clean IN.mp4 -o out.mp4 --theme yellow          # yellow red lime cyan pink orange purple mono fire
reelfx clean podcast.mp4 --start 62 --end 118          # clip a section of a long episode
reelfx worldswap IN.mp4 --prompt "inside a colossal gold vault" --at 4.2
reelfx worldswap IN.mp4 --bg my-photo.jpg              # use your own background instead of FLUX
reelfx prep IN.mp4                                     # transcript + cut + cutout only
reelfx shorts https://youtu.be/… --template studio     # a link or long video -> its best clips as shorts
reelfx export "Money reel" --shape 9:16                # an edit from the new editor (/editor), with captions, as an MP4
```

```bash
reelfx fx helix IN.mp4 -o out.mp4                      # split | timeline | coil | helix | orbit | warp | holo | comic | impact
reelfx fx impact IN.mp4 --words "AI,TAKEOVER"          # choose the words yourself
reelfx fx orbit IN.mp4 --no-render                     # project + snapshots only, then tune build/plan_fx_orbit.json
```

Skills (one per effect): `skills/reelfx-split`, `reelfx-timeline`, `reelfx-coil`, `reelfx-helix`, `reelfx-orbit`, `reelfx-warp`, `reelfx-holo`, `reelfx-comic`, `reelfx-impact`, plus `reelfx-clean` and `reelfx-worldswap`.

## Known limits

- The cutout model (`u2net_human_seg`) is a human segmenter: artwork or posters of people right behind you can be picked up as "you". reelfx keeps only the matte connected to the bottom of the frame and mattes 16:9 sources at full width (much cleaner), but a plain background still gives the best result.
- When you lean right into the lens there's no room behind your head, so that beat's giant word moves in front of you automatically.
- **Impact Letters** renders with software WebGL (SwiftShader), because headless Chrome on macOS loses the hardware WebGL context on it. It's slower but identical; reelfx switches automatically.
- Built on an Apple Silicon Mac. Windows is supported and tested on every push (install, transcribe, render) on GitHub's Windows machines; the cutout runs on the CPU there, so Pro templates are slower than on a Mac. Linux should work with CPU background removal but isn't tested yet. World swap's FLUX generation (mflux) is Apple silicon only: on Windows pass your own images with `--bg`.

## Credits and licences

reelfx is MIT-licensed (see `LICENSE`). It calls these tools as separate programs or loads them at render time. None of them is copied into this repo except the two fonts.

| Dependency | Used for | Licence |
|---|---|---|
| [HyperFrames](https://github.com/heygen-com/hyperframes) CLI (`hyperframes@0.9.46`, run via npx) | HTML→video render, snapshots, checks, `remove-background` | Apache-2.0 |
| U-2-Net `u2net_human_seg` (downloaded by HyperFrames) | person matte | Apache-2.0 |
| [Three.js](https://threejs.org) 0.181 (loaded from jsDelivr in the composition) | 3D effects | MIT |
| [GSAP](https://gsap.com) 3.15 (loaded from jsDelivr in the composition) | animation timeline | GSAP "Standard No Charge" licence: free, including commercial use, but not OSI open source; not bundled here |
| [whisper.cpp](https://github.com/ggml-org/whisper.cpp) + OpenAI Whisper weights | word-level transcription | MIT / MIT |
| [mflux](https://github.com/filipstrand/mflux) + FLUX.1 [schnell] | world-swap backgrounds | MIT / Apache-2.0 |
| [FFmpeg](https://ffmpeg.org) | cutting, encoding | LGPL/GPL (invoked as an external program) |
| [NumPy](https://numpy.org) | matte alignment, SFX synthesis | BSD-3-Clause |
| [Freesound](https://freesound.org) | the bundled sounds in `reelfx/sounds` (each one's author and link in its README) | CC0 1.0 |
| Anton, Montserrat, Unbounded, Playfair Display, JetBrains Mono (Google Fonts, bundled in `reelfx/assets/fonts`) | giant words, captions, studio type, serif headlines, HUD | SIL OFL 1.1 (licence files included) |

The look and timing logic was ported from hand-built HyperFrames reels made by the author.

