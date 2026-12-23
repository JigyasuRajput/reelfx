"""reelfx MCP server: lets any AI agent (Claude Code, Claude Desktop, Cursor, Windsurf...) edit videos with reelfx.

  reelfx mcp            (stdio)

Tools give the agent hands and eyes: analyze a clip, browse templates/effects, build a preview and SEE its frames,
read and fix the editable plan, render, check frames of the final video, search/fetch assets, compare colour grades.
Prompts are the editor loops (edit_video, podcast_to_shorts, review_edit). Resources hold the playbook and catalogues.
Work folders live in ~/.reelfx/mcp/<clip-id>/<template>/ so repeated previews and renders reuse every cached step."""
import hashlib, json, os, re, subprocess, threading, time, uuid
from mcp.server.mcpserver import MCPServer, Image

PKG = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(PKG)
from .util import SELF
HOME = os.path.expanduser('~/.reelfx/mcp')
JOBS = {}

INSTRUCTIONS = """reelfx edits talking-head videos (reels, shorts, podcasts) locally. Work like a human editor, in a loop:
0. Several clips? merge(videos) first, then edit the joined file.
1. analyze(video) - read the transcript, hero words, moments, suggested template and (for long videos) best clips.
   video may be a link (YouTube, a podcast, a talk): analyze downloads it and names the file to use after that.
2. Decide the template (templates()), hero words, format, grade, trim, and optional effects (effects()).
   If the template has a skill (templates() shows it), call skill(template) and follow its rules: it is the style guide.
3. preview(...) - builds the edit WITHOUT rendering and returns its frames as an image. LOOK at them.
4. Fix what is wrong: change arguments, or get_plan/set_plan to edit words, timings and positions. Preview again.
   Stop after 3 fix rounds, or as soon as the checklist passes (face clear, text readable and inside the frame,
   hero words spelled right, nothing important hidden, effects on the right words, on 9:16 no text in the red safe zones).
5. render(...) with the same arguments, then frames(output) to verify the final video. Report what you did and why.
Read the resource reelfx://playbook for when to cut, which sound or effect fits which moment, and when to stay quiet."""

mcp = MCPServer('reelfx', instructions=INSTRUCTIONS)


def _templates():
    from .app.server import TEMPLATES
    return TEMPLATES


def _clip_id(video):
    st = os.stat(video)
    return hashlib.sha1(f'{os.path.abspath(video)}|{st.st_size}|{st.st_mtime}'.encode()).hexdigest()[:12]


def _video(path):
    from . import fetch
    if fetch.is_url(path):                     # a link: downloaded once (yt-dlp), then the same file every call
        import contextlib, sys
        with contextlib.redirect_stdout(sys.stderr):
            try:
                return fetch.cached(path)
            except SystemExit as e:
                raise ValueError(str(e))
    p = os.path.abspath(os.path.expanduser(path))
    if not os.path.isfile(p):
        raise ValueError(f'video not found: {p}')
    return p


def _run(args, timeout=3600):
    r = subprocess.run(SELF + args, capture_output=True, text=True, timeout=timeout, cwd=ROOT)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout)[-1500:]
        err = next((l for l in reversed(tail.splitlines()) if 'reelfx:' in l or 'Error' in l), tail.splitlines()[-1] if tail else 'failed')
        raise RuntimeError(err[-400:])
    return r


def _sheet(path, width=1400):
    """Downscale an image so frames cost the agent few tokens; returns an Image."""
    out = os.path.splitext(path)[0] + f'_{width}.jpg'
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', path, '-vf', f'scale=min({width}\\,iw):-2', '-q:v', '4', out], check=True)
    return Image(path=out)


def _edit_args(video, template, work, words=None, format=None, grade=None, start=None, end=None, captions=True,
               smart=False, hook=None, card=None, palette=None, captions_style=None, segments=None, cut_silence=False, lang='auto'):
    T = {t['id']: t for t in _templates()}
    if template not in T:
        raise ValueError(f'unknown template {template!r}; call templates()')
    t = T[template]
    a = t['cmd'] + [video, '--work', work, '--lang', lang]
    if start is not None:
        a += ['--start', str(float(start))]
    if end is not None:
        a += ['--end', str(float(end))]
    if format:
        a += ['--format', format]
    if grade and grade != 'auto':
        a += ['--grade', grade]
    if smart:
        a.append('--smart')
    if template == 'custom':
        off = float(start or 0)
        edits = dict(captions=(captions_style or 'bold') if captions else 'none',
                     segments=[dict(s, t0=max(float(s['t0']) - off, 0), t1=max(float(s['t1']) - off, 0)) for s in (segments or [])])
        os.makedirs(work, exist_ok=True)
        ef = os.path.join(work, 'edits.json'); json.dump(edits, open(ef, 'w'), indent=1)
        a += ['--edits', ef] + (['--cut-silence'] if cut_silence else [])
    else:
        if segments is not None:                       # effects on top of the template
            from . import over
            bad = sorted({s['type'] for s in segments} - set(over.TOP))
            if bad:
                raise ValueError(f'{", ".join(bad)} only work with template="custom"; on top of {template} you can use {", ".join(over.TOP)}')
            off = float(start or 0)
            over.save(work, [dict(s, t0=max(float(s['t0']) - off, 0), t1=max(float(s['t1']) - off, 0)) for s in segments])
        if not captions:
            a.append('--no-captions')
        if words and 'words' in t['opts']:
            a += ['--words', ','.join(words), '--replan']
        if hook and 'hook' in t['opts']:
            a += ['--hook', hook]
        if card and 'card' in t['opts']:
            a += ['--card', card]
        if palette and 'palette' in t['opts']:
            a += ['--palette', palette]
    return a


# ------------------------------------------------------------------ tools
@mcp.tool(description='List the templates (whole-video edit styles) with what each is for and which options it takes.')
def templates() -> str:
    return json.dumps([dict(id=t['id'], name=t['name'], for_=t['desc'], options=t['opts'], default_format=t['fmt'], categories=t.get('cats', []),
                            **({'skill': True} if _skill_path(t['id']) else {}), **({'palettes': t['palettes']} if t.get('palettes') else {}))
                       for t in _templates()], indent=1)


def _skill_path(template):
    p = os.path.join(ROOT, 'skills', f'reelfx-{template}', 'SKILL.md')
    return p if os.path.exists(p) else None


@mcp.tool(description='The style guide (skill) for a template: its pieces, rules, plan format and frame checklist. Read it before editing in that style.')
def skill(template: str) -> str:
    p = _skill_path(template)
    if not p:
        return f'no skill for {template!r}; templates() lists the ones that have one'
    return open(p).read()


@mcp.tool(description='List the effects: glitch, flash, confetti, titles, overlays and motion go on top of any template; caption styles, glow, 3D and '
                      'shaders need template="custom". Each goes in segments=[{type, t0, t1, ...}] on preview/render.')
def effects() -> str:
    from .looks.textfx import STYLES
    from . import shaders
    return json.dumps({
        'caption_styles (captions_style for the whole video, or segment {type:"text", style})': STYLES,
        'glow_and_3d (segment type)': {'neon': 'neon outline round the body', 'aura': 'glow behind the person', 'echo': 'ghost trail copies',
                                       'focus': 'background blurs, person sharp', 'bgcolor': 'swap the room for a gradient', 'xray': 'glowing negative in a dark room',
                                       'helix': '3D light ribbons round the person (one 3D type per video)', 'coil': '3D spiral of the spoken words'},
        'shaders (segment {type, on: person|background|all, color})': {k: dict(look=v, on=shaders.ON[k], color=list(shaders.COLORS[k])) for k, v in {
            'outline': 'striped lines spread out from the body over the background', 'halftone': 'black ink dots like a pop-art print, on a flat colour',
            'thermal': 'heat-camera colours with a glow round the body', 'silver': 'the person turns to polished metal, light sliding over it',
            'paper': 'a photo cut out of paper: torn white edge, shadow, stop motion (on all: in front of a crumpled sheet)',
            'galaxy': 'the person is filled with deep space: nebula clouds and twinkling stars'}.items()},
        'any_template (segment type)': {'glitch': 'the whole picture tears into slices with red and blue split apart, with its sound; 0.6-1.8 s (style "soft" for less)',
                                        'flash': 'one white flash, 0.5 s', 'confetti': 'shot from both bottom corners, 3 s'},
        'overlays (any template, segment {type:"overlay", query})': ['light leak', 'speed lines', 'fire', 'explosion', 'any query matching the asset library'],
        'motion_and_look (any template, segment type)': {'zoom': 'punch-in', 'shake': 'impact shake', 'bw': 'black and white'},
        'title (any template, segment {type:"title", text})': 'big text on screen for the range; style "glitch" tears the letters in red and cyan. '
                                                              'A glitch hook = that title from 0 to 2.5 s + glitch from 0 to 1.5 s + shake',
    }, indent=1)


@mcp.tool(description='Join several clips into one video (in the order given) so any template can edit them as one: one frame size '
                      '(the first clip\'s shape, or format 9:16/16:9/4:5/1:1; other shapes sit over a blurred copy, no black bars), 30 fps, '
                      'one audio format (silence for clips without sound), straight cuts or crossfade seconds. Returns the joined file and '
                      'where each clip starts and ends in it. Then analyze/preview/render the joined file.')
def merge(videos: list[str], output: str | None = None, crossfade: float = 0.0, format: str | None = None) -> str:
    vs = [_video(v) for v in videos]
    if len(vs) < 2:
        raise ValueError('give two or more clips')
    out = os.path.abspath(os.path.expanduser(output)) if output else os.path.splitext(vs[0])[0] + '.merged.mp4'
    _run(['merge', *vs, '-o', out, '--crossfade', str(float(crossfade or 0))] + (['--format', format] if format else []))
    info = json.load(open(os.path.splitext(out)[0] + '.clips.json'))
    return json.dumps(dict(output=out, **info), indent=1)


@mcp.tool(description='Analyze a video: transcript with timings, smart cuts (fillers/retakes), hook score and advice, hero words, '
                      'moments (reveal, contrast, money, question...), suggested template, and best 20-60 s clips for long videos. '
                      'video can be a file path or an http(s) link (YouTube, a podcast, a talk: anything yt-dlp supports); a link is '
                      'downloaded once (best MP4 up to 1080p) and the result names the file to use with preview/render. '
                      'lang: the language of the captions: auto (Hindi speech is written as Hinglish), en, hinglish or hi (Hindi letters); '
                      'give preview and render the same one. Only edit videos the user owns or has permission to clip.')
def analyze(video: str, start: float | None = None, end: float | None = None, lang: str = 'auto') -> str:
    v = _video(video)
    work = os.path.join(HOME, _clip_id(v), 'plan')
    a = ['plan', v, '--work', work, '--format', '9:16', '--lang', lang] + (['--start', str(start)] if start is not None else []) + (['--end', str(end)] if end is not None else [])
    r = _run(a)
    ws = json.load(open(os.path.join(work, 'build', 'words_src.json')))
    timed = ' '.join(f'[{w["t0"]:.1f}] {w["w"].strip()}' if i % 10 == 0 else w['w'].strip() for i, w in enumerate(ws))
    head = f'VIDEO FILE (downloaded from the link; use this path from now on): {v}\n\n' if v != video else ''
    return f'{head}{r.stdout.strip()}\n\nTRANSCRIPT (source seconds in brackets)\n{timed}'


@mcp.tool(description='Build the edit WITHOUT rendering (fast) and return a contact sheet of its frames so you can look at it. '
                      'Same arguments as render. segments=[{type,t0,t1,...}] puts effects() on top; template="custom" also takes captions_style.')
def preview(video: str, template: str, words: list[str] | None = None, format: str | None = None, grade: str | None = None,
            start: float | None = None, end: float | None = None, captions: bool = True, smart: bool = False, hook: str | None = None,
            card: str | None = None, palette: str | None = None, captions_style: str | None = None, segments: list[dict] | None = None,
            cut_silence: bool = False, lang: str = 'auto') -> list:
    v = _video(video)
    work = os.path.join(HOME, _clip_id(v), template)
    a = _edit_args(v, template, work, words, format, grade, start, end, captions, smart, hook, card, palette, captions_style, segments, cut_silence, lang)
    _run(a + ['--no-render'])
    sheet = os.path.join(work, 'snapshots', 'contact-sheet.jpg')
    sz_sheet, sz_note = os.path.join(work, 'snapshots', 'safe-zones.jpg'), ''
    if os.path.exists(sz_sheet):                       # 9:16: the frames with the app overlays painted on
        sheet = sz_sheet
        try:
            from .safezone import summary
            found = json.load(open(os.path.join(work, 'build', 'safezone.json')))
            sz_note = ('\nSAFE ZONES (red = always covered by Reels/TikTok/Shorts buttons and bars, yellow = covered when a viewer '
                       'expands the caption): ' + ('all text is clear.' if not found['red'] else
                       'FIX these, move them out of the red with set_plan (positions) or other words:\n' + summary(found)))
        except Exception:
            pass
    plans = sorted(f for f in os.listdir(os.path.join(work, 'build')) if re.match(r'(plan_.*|edl|edits)\.json$', f)) if os.path.isdir(os.path.join(work, 'build')) else []
    note = f'preview built in {work}\nplan files you can read/edit with get_plan/set_plan: {", ".join(plans) or "-"}{sz_note}\nframes:'
    return [note, _sheet(sheet)] if os.path.exists(sheet) else [note + ' (no contact sheet)']


@mcp.tool(description='Render the final MP4 (minutes). Same arguments as preview. background=True returns a job id at once; poll job(id).')
def render(video: str, template: str, output: str | None = None, words: list[str] | None = None, format: str | None = None,
           grade: str | None = None, start: float | None = None, end: float | None = None, captions: bool = True, smart: bool = False,
           hook: str | None = None, card: str | None = None, palette: str | None = None, captions_style: str | None = None,
           segments: list[dict] | None = None, cut_silence: bool = False, lang: str = 'auto', background: bool = False) -> str:
    v = _video(video)
    work = os.path.join(HOME, _clip_id(v), template)
    out = os.path.abspath(os.path.expanduser(output)) if output else os.path.splitext(v)[0] + f'.{template}.mp4'
    a = _edit_args(v, template, work, words, format, grade, start, end, captions, smart, hook, card, palette, captions_style, segments, cut_silence, lang) + ['-o', out]
    if not background:
        _run(a)
        return f'rendered {out}'
    jid = uuid.uuid4().hex[:10]
    JOBS[jid] = dict(status='running', output=out, started=time.time())
    def go():
        try:
            _run(a); JOBS[jid]['status'] = 'done'
        except Exception as e:
            JOBS[jid].update(status='error', error=str(e))
    threading.Thread(target=go, daemon=True).start()
    return json.dumps(dict(job=jid, output=out, status='running'))


@mcp.tool(description='Status of a background render job.')
def job(job_id: str) -> str:
    j = JOBS.get(job_id)
    if not j:
        return 'no such job'
    return json.dumps(dict(j, elapsed=round(time.time() - j['started'])))


@mcp.tool(description='Grab frames from any video (usually the rendered output) at the given seconds, as one image, to verify the result.')
def frames(video: str, times: list[float]) -> list:
    v = _video(video)
    d = os.path.join(HOME, 'frames', uuid.uuid4().hex[:8]); os.makedirs(d, exist_ok=True)
    paths = []
    for i, t in enumerate(times[:8]):
        p = os.path.join(d, f'f{i}.jpg')
        subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', f'{float(t):.2f}', '-i', v, '-frames:v', '1', '-vf', 'scale=-2:540',
                        '-q:v', '4', p], check=True)
        paths.append(p)
    sheet = os.path.join(d, 'sheet.jpg')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *sum([['-i', p] for p in paths], []), '-filter_complex', f'hstack=inputs={len(paths)}' if len(paths) > 1 else 'null',
                    sheet], check=True)
    return [f'frames at {", ".join(f"{float(t):.2f}s" for t in times[:8])}', Image(path=sheet)]


@mcp.tool(description='Read the editable plan files of a preview/render (work folder from preview). Returns {file: json}.')
def get_plan(video: str, template: str) -> str:
    b = os.path.join(HOME, _clip_id(_video(video)), template, 'build')
    if not os.path.isdir(b):
        return 'no plan yet: run preview first'
    out = {f: json.load(open(os.path.join(b, f))) for f in sorted(os.listdir(b)) if re.match(r'(plan_.*|edl)\.json$', f)}
    w = os.path.join(b, 'words_src.json')
    if os.path.exists(w):
        out['words_src.json (transcript; fix misheard words here, keep t1 > t0)'] = json.load(open(w))[:400]
    return json.dumps(out, indent=1)[:60000]


@mcp.tool(description='Overwrite one plan file (plan_*.json, edl.json or words_src.json) with corrected JSON, then preview again. '
                      'After editing words_src.json, pass the same words to preview so the plan is rebuilt.')
def set_plan(video: str, template: str, file: str, content: str) -> str:
    if not re.fullmatch(r'(plan_[a-z_]+|edl|words_src)\.json', file):
        raise ValueError('file must be plan_*.json, edl.json or words_src.json')
    b = os.path.join(HOME, _clip_id(_video(video)), template, 'build')
    if not os.path.isdir(b):
        raise ValueError('no plan yet: run preview first')
    data = json.loads(content)
    json.dump(data, open(os.path.join(b, file), 'w'), indent=1, ensure_ascii=False)
    return f'saved {file}'


@mcp.tool(description='Search the local SFX/VFX library by meaning (e.g. "cash register", "light leak").')
def assets_search(query: str, kind: str | None = None) -> str:
    from . import library
    return json.dumps([dict(id=a['id'], kind=a['kind'], desc=a['desc'][:120], blend=a.get('blend')) for a in library.search(query, kind, n=10)], indent=1)


@mcp.tool(description='Download a new asset: SFX from Freesound (CC0 only, needs FREESOUND_API_KEY) or a VFX overlay from Pixabay (needs PIXABAY_API_KEY).')
def assets_fetch(query: str, kind: str = 'sfx') -> str:
    from . import library
    return json.dumps(library.fetch(query, kind))


@mcp.tool(description='Compare colour grades (cinematic, clean, warm, moody, film) on one frame of a video; returns one image.')
def grade_compare(video: str, at: float | None = None) -> list:
    from . import grade
    v = _video(video)
    out = os.path.join(HOME, _clip_id(v), 'grades.png'); os.makedirs(os.path.dirname(out), exist_ok=True)
    grade.compare(v, out, at)
    return ['original + each look:', _sheet(out)]


# ------------------------------------------------------------------ prompts (the editor loops)
@mcp.prompt(description='Edit one video like a human editor: analyze, decide, preview, look, fix (max 3 rounds), render, verify, report.')
def edit_video(video: str, goal: str = '', platform: str = 'instagram reels') -> str:
    return f"""Edit this video for {platform}: {video}
{('Goal from the creator: ' + goal) if goal else ''}

Work in this loop and do not skip steps:
1. analyze("{video}"). Read the hook advice, hero words, moments and the suggested template. If the video is longer than ~75 s,
   pick ONE best clip (start/end) that is a complete thought with a strong first line.
2. Decide and say in one line each: template (check templates()), 2-4 hero words copied exactly from the transcript,
   format (9:16 reels/shorts/tiktok, 4:5 instagram feed, 16:9 youtube), colour grade, and any effects.
   Rules: one look per video; effects only where the words earn them; never cover the face; sincere lines get no SFX.
   If the template has a skill, call skill(template) first and follow it.
3. preview(...) and LOOK at the frames. Check: face clear; every text readable and inside the frame; hero words spelled right;
   effects land on the right words; nothing important hidden behind overlays; the first second already hooks.
4. If anything fails, fix it (change arguments, or get_plan + set_plan for words/timings/positions) and preview again.
   At most 3 fix rounds. If it still fails, choose a simpler template and say why.
5. render(...) with the final arguments, then frames(output, [3-5 times including the hook and each hero word]) to verify.
6. Report: the output path, what you cut, the template and why, each effect and why, and anything you could not fix."""


@mcp.prompt(description='Turn a long podcast/interview into several shorts: find the best clips, edit each, verify, report.')
def podcast_to_shorts(video: str, count: int = 3, format: str = '9:16') -> str:
    return f"""Make {count} shorts ({format}) from this long video: {video}
(A link works too: analyze downloads it and names the file to use after that. Only clip videos the user owns or may clip.)

1. analyze("{video}") and read BEST CLIPS plus the transcript. Choose {count} non-overlapping 20-60 s clips. Each must be a complete
   thought, open on a strong line (question, number, tension, "you"), and end on a punchline or a resolved idea.
2. For each clip, pick the template that fits its delivery (fast opinion: creator; premium or tech: studio; contrast "X vs Y": cinematic;
   reflective: signature; story with proof: story) and 2-4 hero words.
3. For each: preview with start/end, look, fix (max 2 rounds), then render with output="<video name>_short<N>.mp4".
4. Verify each with frames(), then report a table: clip times, opening line, template, hero words, output path."""


@mcp.prompt(description='Review an existing edit strictly and list concrete fixes.')
def review_edit(output_video: str) -> str:
    return f"""Review this edited video like a strict senior editor: {output_video}

Call frames("{output_video}", [0.5, and 4-6 evenly spaced times]) and judge each frame against:
- the hook: does the first second make someone stop scrolling?
- face: never covered by text, stickers or overlays for long
- text: readable size, high contrast, inside the safe area (not under the platform UI at the bottom/right)
- hero words: right words emphasised, spelled right, not too many
- effects and sounds: motivated by what is said, not random; at most one big hit per video
- colour: skin natural, not orange; highlights not blown
List every problem with the timestamp and the exact fix (which argument or plan field to change), most important first."""


# ------------------------------------------------------------------ resources
@mcp.resource('reelfx://playbook', name='Editing playbook', description='When to cut, which SFX/VFX fits which moment, look selection, review checklist.', mime_type='text/markdown')
def playbook() -> str:
    return open(os.path.join(ROOT, 'skills', 'reelfx-editor', 'SKILL.md')).read()


@mcp.resource('reelfx://templates', name='Template catalogue', mime_type='application/json')
def templates_res() -> str:
    return templates()


@mcp.resource('reelfx://effects', name='Effects catalogue', mime_type='application/json')
def effects_res() -> str:
    return effects()


def main():
    os.makedirs(HOME, exist_ok=True)
    mcp.run('stdio')
