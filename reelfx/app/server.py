"""reelfx app: a local, CapCut-style editor in the browser.

  reelfx app            -> http://127.0.0.1:8765  (drop a video, pick a template, tweak, export)

Everything runs on this machine. Projects live in ~/.reelfx/projects/<id>/. Each edit is the normal reelfx command
run as a background job; the page polls its progress. Template previews come from ~/.reelfx/previews/<id>.mp4, else the bundled reelfx/assets/previews/."""
import json, mimetypes, os, re, shutil, subprocess, sys, threading, time, uuid, webbrowser
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

PKG = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ROOT = os.path.dirname(PKG)
from ..util import SELF, WIN, probe, whisper_cli, whisper_program
HOME = os.path.expanduser('~/.reelfx')
PROJ = os.path.join(HOME, 'projects')
PREV = os.path.join(HOME, 'previews')                  # previews you rendered yourself (reelfx previews CLIP) win
PREV_BUNDLED = os.path.join(PKG, 'assets', 'previews')  # the ones that ship with reelfx, so a fresh install has them too


def prev_file(name, sub=''):
    """A preview clip: yours if you made one, else the bundled one (None if neither)."""
    for d in (PREV, PREV_BUNDLED):
        f = os.path.join(d, sub, os.path.basename(name))
        if os.path.exists(f):
            return f
    return None
STATIC = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'static')

# id, name, command, what it is for (Claude reads this too), options the panel shows, default format.
# FAST: 2D looks that never cut you out of the background, so they render in a fraction of the time.
FAST = {'custom', 'creator', 'signature', 'story', 'float', 'phonk', 'room'}
TEMPLATES = [
    dict(id='custom', name='Captions & Effects', cmd=['custom'], desc='Your full video with a caption style, plus any effects you drag onto parts of it: text styles, confetti, zoom, B&W, titles. No cuts unless you ask.', opts=[], fmt='9:16', tag='Custom', cats=['captions', 'party']),
    dict(id='keynote', name='Keynote', cmd=['keynote'], desc='Cinematic product-film edit: graded shots with letterbox and flares, big serif words behind the head, the speaker over live motion graphics, an orange 3D word spiral, name lower third, counting numbers. Founders, tech, interviews.', opts=['words', 'palette'], palettes=['ember', 'ion', 'mono'], fmt='9:16', tag='Skill', cats=['cinematic']),
    dict(id='hype', name='Hype', cmd=['hype'], desc='High-energy creator edit: on the strongest lines the words slam onto your chest in bold colour, the hero word lands in chrome behind your head, a neon light ribbon swoops behind you, the room turns into a neon light tunnel, glitch cuts and punch-ins. Podcasts, reactions, hot takes.', opts=['words', 'palette'], palettes=['red', 'violet', 'acid'], fmt='9:16', tag='Skill', cats=['viral']),
    dict(id='doodle', name='Doodle', cmd=['doodle'], desc='Full-screen clip with a moving camera (push-ins, punch zooms on the face, whip pans) and white marker doodles drawn around the speaker: body outline, crowns, sparkles, skulls, arrows, handwritten words and captions. Podcasts, talking heads, reactions.', opts=['words'], fmt='9:16', tag='Skill', cats=['viral', 'party']),
    dict(id='glass', name='Glass', cmd=['glass'], desc='Premium frosted glass: your clip in a floating glass pane over its blurred room, you in front of a glass slab, glass words behind your head, glass caption pills, numbers that count up, glass icon tiles, shatter transitions. Tech, AI, money, podcasts.', opts=['words', 'palette'], palettes=['aurora', 'clear', 'gold'], fmt='9:16', tag='Skill', cats=['cinematic', 'viral']),
    dict(id='papercut', name='Paper Cut', cmd=['papercut'], desc='Handmade paper collage: your clip on a torn paper card, you as a white-border sticker, scissors cut the frame on topic changes, hero words in cut-out letters behind your head, captions on paper strips. Skill: skills/reelfx-papercut.', opts=['words', 'palette'], palettes=['kraft', 'newsprint', 'pastel'], fmt='9:16', tag='Skill', cats=['story', 'viral']),
    dict(id='studio', name='Studio', cmd=['studio'], desc='Premium tech-creator edit: clean subtitles, giant words behind your head, red-bar lower thirds, question headings, natural colour. Reviews, tech, "what I use".', opts=['words', 'card'], fmt='9:16', tag='Premium', cats=['cinematic']),
    dict(id='grid', name='Grid', cmd=['grid'], desc='Every other line the room swaps to an animated grid set behind you (a dark grid wall with a red glow, or a perspective grid floor), big words behind your head, clean subtitles, lower thirds. Tech, explainers, podcasts.', opts=['words', 'card'], fmt='9:16', tag='Skill', cats=['cinematic', 'viral']),
    dict(id='scenes', name='Scenes', cmd=['scenes'], desc='You are moved into cinematic rooms that change on key words behind a 3D satin ribbon, paper silhouette scene, face-tracking HUD. Showpiece, boring or messy rooms.', opts=['words'], fmt='9:16', tag='Showpiece', cats=['cinematic', '3d']),
    dict(id='float', name='Float', cmd=['float'], desc='Your clip in a glass frame that floats and moves in 3D over a living gradient (green, then ocean, sunset, violet as you talk); key words fly in as 3D glass type while the frame steps back. Fast: no cutout. Explainers, podcasts, tips.', opts=['words'], fmt='9:16', tag='Fast', cats=['cinematic', 'viral']),
    dict(id='halo', name='Halo', cmd=['halo'], desc='No subtitles: your words hang in the room and the camera flies to them. It dives through your first line, key words stand huge behind you, short lines curve round your head, a list gets a place for every thing, and \"comment X\" fills the frame. No AI: the shots come from your words and your pauses. Sit 2-3 m back with wall above you; close up, the words move instead of the camera. Hooks, launches, marketing, personal brand.', opts=['words'], fmt='9:16', tag='New', cats=['viral', 'cinematic', 'captions']),
    dict(id='spiral', name='Spiral', cmd=['spiral'], desc='Your own room stays as it is: you flicker in like a hologram, then key words land behind your head as big 3D type with a flash, and on a few of them glowing 3D spiral lines wind round, passing behind you and in front of you. Hooks, launches, hype lines.', opts=['words', 'palette'], palettes=['ice', 'neon', 'gold', 'lime'], fmt='9:16', tag='New', cats=['cinematic', 'viral']),
    dict(id='gallery', name='Gallery', cmd=['gallery'], desc='Your own pictures, screenshots or clips stand up in 3D behind you, in your real room, and turn past as you talk; on wide clips the camera first pulls back to make room for them. Showing work, examples, products, memes, games, anime, places.', opts=['words', 'images'], fmt='9:16', tag='New', cats=['viral', '3d', 'story']),
    dict(id='room', name='Room', cmd=['room'], desc='On the key lines the camera pulls out of your video into a soft dark 3D room: your clip hangs there as a card, the line types itself in glowing letters, and 3D tiles (icons, numbers, or your pictures) light up as you say them; then it dives back into you. Fast: no cutout. Lists, tips, steps, explainers, stories with numbers.', opts=['words', 'images', 'palette', 'cards'], palettes=['white', 'ice', 'lime', 'amber'], fmt='9:16', tag='New', cats=['cinematic', '3d', 'viral']),
    dict(id='phonk', name='Phonk', cmd=['phonk'], desc='Hard fan edit: crushed, sharp picture, small glowing caps typed letter by letter, the screen flashes red on a shout, then a vertical blur snaps into a slow-motion reaction with the punchline and a skull as the beat drops. Reactions, debates, sports, streams.', opts=['words', 'hook', 'music'], fmt='9:16', tag='New', cats=['viral']),
    dict(id='story', name='Story', cmd=['story'], desc='Storytime: your clip in a floating card on a colour that shifts per chapter, receipts/screenshots slap on, typed captions. Stories with proof.', opts=['palette'], palettes=['royal', 'sunset', 'mint', 'mono'], fmt='9:16', tag='Storytime', cats=['story']),
    dict(id='creator', name='Creator', cmd=['creator'], desc='Energetic: hook title, outlined captions, white-box hero words beside you, yellow keywords, emoji. Fast opinions, explainers, Hinglish talk.', opts=['words', 'hook'], fmt='9:16', tag='Viral', cats=['viral']),
    dict(id='signature', name='Signature', cmd=['signature'], desc='Motivational: picture band, tall Anton captions, red words, full-screen red title cards on key words. Slow, reflective lines.', opts=['words'], fmt='9:16', tag='Motivational', cats=['cinematic', 'story']),
    dict(id='punchy', name='Punchy', cmd=['clean'], desc='Giant word behind your head, bold karaoke captions, punch-ins. Any talking head.', opts=[], fmt='9:16', tag='Classic', cats=['viral', 'captions']),
]
BY_ID = {t['id']: t for t in TEMPLATES}
JOBS = {}
STAGES = [('fetch: setting up the downloader', 'Setting up the downloader (first time only)', 2), ('fetch: looking', 'Looking up the link', 3), ('fetch: already', 'Already downloaded', 90), ('fetch: done', 'Downloaded', 96), ('merge: joining', 'Joining your clips', 20), ('merge: ', 'Joining your clips', 20), ('whisper', 'Listening to your voice', 15), ('smart cut', 'Cutting silences and fillers', 22), ('cutout_raw.webm', 'Cutting you out of the background', 35), ('probe.webm', 'Finding you in the frame', 25),
          ('speaker keyframes', 'Finding you in the frame', 30), ('generate', 'Generating the set', 40), ('scenes:', 'Building the edit', 55), ('studio:', 'Building the edit', 55), ('grid:', 'Building the edit', 55), ('float:', 'Building the edit', 55), ('spiral:', 'Building the edit', 55), ('phonk:', 'Building the edit', 55), ('gallery:', 'Building the edit', 55), ('room:', 'Building the edit', 55),
          ('story:', 'Building the edit', 55), ('creator:', 'Building the edit', 55), ('signature:', 'Building the edit', 55), ('cues:', 'Adding sound effects', 60),
          ('grade ', 'Colour grading', 62), ('snapshot', 'Making previews', 70), (' render ', 'Rendering the video', 80), ('rendered', 'Done', 100), ('export: ', 'Cutting your story', 50)]


def project_dir(pid):
    if not re.fullmatch(r'[a-f0-9]{8,32}', pid or ''):
        raise ValueError('bad project id')
    return os.path.join(PROJ, pid)


from ..util import HF as _HF
HF_VER = _HF.rsplit('@', 1)[-1]          # the pinned HyperFrames version: its player matches the pages it built
_HF_DIST = {}


def hf_dist(name):
    """A file from the HyperFrames package that npx already downloaded (the player and its runtime), or None."""
    if name in _HF_DIST:
        return _HF_DIST[name]
    import glob
    roots = [os.path.expanduser('~/.npm/_npx'), os.path.join(os.environ.get('LOCALAPPDATA', ''), 'npm-cache', '_npx')]
    try:
        from ..util import tool
        c = subprocess.run([tool('npm'), 'config', 'get', 'cache'], capture_output=True, text=True, timeout=15).stdout.strip()
        if c:
            roots.append(os.path.join(c, '_npx'))
    except Exception:
        pass
    found = None
    for r in roots:
        for pj in glob.glob(os.path.join(r, '*', 'node_modules', 'hyperframes', 'package.json')):
            try:
                if json.load(open(pj)).get('version') == HF_VER and os.path.exists(os.path.join(os.path.dirname(pj), 'dist', name)):
                    found = os.path.join(os.path.dirname(pj), 'dist', name); break
            except Exception:
                pass
        if found:
            break
    _HF_DIST[name] = found
    return found


def input_file(pid):
    d = project_dir(pid)
    meta = json.load(open(os.path.join(d, 'project.json')))
    return os.path.join(d, meta['file']), meta


def stop(j):
    """End a job with everything it started (ffmpeg, the renderer), not just the first process."""
    pid = j.get('pid')
    if not pid:
        return                                             # not started yet: run_job sees 'cancelled' and stops it
    try:
        if os.name == 'nt':
            subprocess.run(['taskkill', '/PID', str(pid), '/T', '/F'], capture_output=True)
        else:
            os.killpg(pid, 15)                             # the job leads its own process group
    except OSError:
        pass


def sweep(work, since):
    """After a cancelled job: remove what it was writing. A half-written video or sound would look finished to the next build."""
    for d, _, files in os.walk(work):
        for f in files:
            p = os.path.join(d, f)
            try:
                if os.path.getmtime(p) >= since:
                    os.remove(p)
            except OSError:
                pass


WORKING = {}                                               # work folder -> its lock: one job at a time writes there


FILM = threading.Lock()


def film(pid):
    """24 small pictures of the video in one row, made once. Long videos: from their key frames, or it would take minutes."""
    inp, meta = input_file(pid)
    out = os.path.join(project_dir(pid), 'film.jpg')
    with FILM:
        if not os.path.exists(out):
            n, dur = 24, max(meta['duration'], 0.1)
            part = out + '.part.jpg'
            subprocess.run(['ffmpeg', '-v', 'error', '-y', *(['-skip_frame', 'nokey'] if dur > 90 else []), '-i', inp, '-an', '-vf',
                            f'fps={n / dur:.6f},scale=80:72:force_original_aspect_ratio=increase,crop=80:72,tpad=stop_mode=clone:stop={n},tile={n}x1',
                            '-frames:v', '1', '-q:v', '5', '-update', '1', part], check=True, timeout=240, stdin=subprocess.DEVNULL)
            os.replace(part, out)
    return out


def run_job(jid, args, log, out=None, after=None, env=None, work=None, before=None):
    j = JOBS[jid]
    lock = WORKING.setdefault(work, threading.Lock()) if work else threading.Lock()
    with lock:                                             # (another tab, or the live preview, may be building in this folder)
        if j.get('cancelled'):
            return
        since = time.time() - 1
        try:
            if before:
                before()
        except Exception as e:
            j.update(status='error', error=str(e)); return
        _run(j, args, log, after, env)
        if j.get('cancelled') and work:
            sweep(work, since)


def _run(j, args, log, after, env):
    with open(log, 'w') as lf:
        p = subprocess.Popen(SELF + args, stdout=lf, stderr=subprocess.STDOUT, cwd=ROOT, env=dict(os.environ, **(env or {})),
                             start_new_session=os.name != 'nt')
        j['pid'] = p.pid
        if j.get('cancelled'):
            stop(j)
        while p.poll() is None:
            time.sleep(0.6)
            update(j, log)
        update(j, log)
    j['code'] = p.returncode
    if j.get('cancelled'):
        j.update(status='error', error='Cancelled')
    elif p.returncode == 0:
        try:
            if after:
                res = after()
                if isinstance(res, dict) and skipped(log):
                    res['skipped'] = skipped(log)
                j['result'] = res                          # before 'done': the page reads the result as soon as it sees that
            j.update(status='done', progress=100, stage='Done')
        except Exception as e:
            j.update(status='error', error=str(e))
    else:
        tail = open(log, errors='ignore').read()[-1500:]
        err = next((l for l in reversed(tail.splitlines()) if 'reelfx:' in l or 'Error' in l), tail.splitlines()[-1] if tail else 'failed')
        j.update(status='error', error=err[-300:])


def skipped(log):
    """The overlays a finished build left out because the library has none (over.from_library logs them): ['glitch', ...]."""
    with open(log, encoding='utf-8', errors='ignore') as f:
        return list(dict.fromkeys(re.findall(r"effects: no overlay for (?:'|\")(.+?)(?:'|\") in the library", f.read())))


def ffprobe_broken():
    """Why ffprobe cannot run at all (missing, or it stops at once, like after a Homebrew update of a library it needs), or None."""
    try:
        r = subprocess.run(['ffprobe', '-version'], capture_output=True, text=True, errors='replace')
    except OSError:
        return 'ffmpeg is not installed, or reelfx cannot find it. Install it, then try again.'
    if r.returncode:
        return 'ffmpeg does not start on this computer, so no video can be read. ' + (
            'Run: brew upgrade ffmpeg (or brew reinstall ffmpeg), then try again.' if sys.platform == 'darwin' else 'Reinstall ffmpeg, then try again.')
    return None


def update(j, log):
    try:
        txt = open(log, errors='ignore').read()
    except Exception:
        return
    for key, label, pct in STAGES:
        if key in txt and pct >= j.get('progress', 0):
            j['progress'], j['stage'] = pct, label
    if (j.get('stage') or '').startswith('Listening to your voice'):   # a long video: whisper's own percentage
        heard = re.findall(r'progress =\s*(\d+)%', txt[max(txt.rfind('-np -pp'), 0):])
        if heard:
            j['stage'] = f'Listening to your voice · {heard[-1]}%'
            j['progress'] = max(j['progress'], 15 + int(heard[-1]) * 6 // 100)
    dl = re.findall(r'fetch: downloading (\d+)% of ([^\n]+)', txt)
    if dl and 'fetch: done' not in txt:          # a link: the download's own percentage (picture first, then the sound)
        pct, size = int(dl[-1][0]), dl[-1][1].strip()
        snd = size.endswith('(sound)')
        j['progress'] = round(80 + pct * 0.12) if snd else round(5 + pct * 0.75)
        j['stage'] = f'Downloading the {"sound" if snd else "video"} · {pct}% of {size.replace("(sound)", "").strip()}'
    sm = re.findall(r'speech model: (\d+)% of ([\d.]+ GB)', txt)
    if txt.rstrip().endswith('speech program: downloading it (9 MB, only this once)'):
        j['stage'] = 'Getting the speech program, only this once'
    if sm and 'whisper' not in txt.rsplit('speech model: ', 1)[-1]:      # the first video on this computer
        if 'speech model: ready' in txt or int(sm[-1][0]) >= 100:
            j['stage'] = 'Checking the speech model'
        else:
            j['progress'] = max(j['progress'], 2 + int(sm[-1][0]) * 12 // 100)
            j['stage'] = f'Getting the speech model, only this once · {sm[-1][0]}% of {sm[-1][1]}'
    j['tail'] = txt[-600:]


def new_job(kind, pid, args, out=None, after=None, env=None, work=None, before=None):
    from .. import update as updates                       # (`update` here is the job's progress)
    if updates.busy():
        raise ValueError('reelfx is updating. Try again in a moment.')
    jid = uuid.uuid4().hex[:12]
    log = os.path.join(project_dir(pid), f'job_{jid}.log')
    JOBS[jid] = dict(id=jid, kind=kind, project=pid, status='running', progress=2, stage='Starting', out=out)
    threading.Thread(target=run_job, args=(jid, args, log, out, after, env, work, before), daemon=True).start()
    return jid


def carry(old, new, moved):
    """What you made in project `old` goes on in `new`, the same video with clips added, moved or removed: your pictures, and the
    words you corrected at their new times. moved: [((from, to) in the old video or None, where it starts now), ...]."""
    if os.path.isdir(images_dir(old)):
        shutil.copytree(images_dir(old), images_dir(new), dirs_exist_ok=True)
    f = input_file(old)[0] + '.fixes.json'
    if os.path.exists(f):
        fixes = [dict(x, t0=round(x['t0'] - was[0] + at, 3), t1=round(x['t1'] - was[0] + at, 3))
                 for x in json.load(open(f)) for was, at in moved if was and was[0] <= (x['t0'] + x['t1']) / 2 < was[1]]
        if fixes:
            json.dump(sorted(fixes, key=lambda x: x['t0']), open(os.path.join(project_dir(new), 'joined.mp4.fixes.json'), 'w'), indent=1, ensure_ascii=False)


def images_dir(pid):
    return os.path.join(project_dir(pid), 'images')


def images(pid):
    """The pictures and clips the user added to this project, in the order they came: [{name, url, clip}]."""
    from ..looks.gallery import IMG, VID
    d = images_dir(pid)
    return [dict(name=f, url=f'/files/{pid}/images/{f}', clip=f.lower().endswith(VID))
            for f in sorted(os.listdir(d)) if f.lower().endswith(IMG + VID)] if os.path.isdir(d) else []


def heard_in(pid):
    """The language the project's transcript is in: en, hinglish, hi..."""
    from .. import prep
    return prep.written(os.path.join(project_dir(pid), 'plan', 'build'))['lang']


def lang_args(o):
    from .. import prep
    return ['--lang', o['lang']] if o.get('lang') in prep.LANGS else []


def common_args(o, inp, work):
    a = [inp, '--work', work]
    for k in ('start', 'end'):
        if o.get(k) not in (None, ''):
            a += [f'--{k}', str(float(o[k]))]
    for k in ('drop', 'keep'):                              # what you cut out or brought back on the timeline
        if o.get(k):
            a += [f'--{k}', ','.join(f'{max(float(x), 0):.3f}-{float(y):.3f}' for x, y in o[k])]
    if o.get('format'):
        a += ['--format', o['format']]
    a += lang_args(o)
    if o.get('grade') and o['grade'] != 'auto':
        a += ['--grade', o['grade']]
    if o.get('smart'):
        a.append('--smart')
    if o.get('captions') is False:
        a.append('--no-captions')
    return a


def best_clips(pid, n=None, fresh=False):
    """The whole video's best clips, or [] before a whole-video analysis. The plan folder may hold a trimmed part by now, so what the
    picker needs (the words and the loud moments, in the video's own seconds) is kept apart when the whole video is analyzed (fresh)."""
    from .. import clips
    d = project_dir(pid); f = os.path.join(d, 'whole.json'); b = os.path.join(d, 'plan', 'build')
    if fresh:
        ws = json.load(open(os.path.join(b, 'words_src.json')))
        with open(f + '.part', 'w') as fh:
            json.dump(dict(words=ws, loud=clips.reactions(clips.loudness(os.path.join(b, 'src.wav')))), fh)
        os.replace(f + '.part', f)
    try:
        w = json.load(open(f))
    except (OSError, ValueError):
        return []
    return clips.find(w['words'], input_file(pid)[0], n=n, loud=w['loud']) if w['words'] and w['words'][-1]['t1'] > 75 else []


def clips_for(pid, ws):
    """Clips for the transcript ws that goes with them (to the AI): the whole video's list only when ws really is the whole video, else
    the clips of that part, in its own seconds (the replay graph is the whole video's, so it is left out)."""
    from .. import clips
    when = lambda words: [(w['t0'], w['t1']) for w in words]
    try:
        whole = json.load(open(os.path.join(project_dir(pid), 'whole.json')))['words']
    except (OSError, ValueError, KeyError):
        whole = []
    return best_clips(pid) if when(whole) == when(ws) else clips.find(ws)


def plan_summary(pid, clips=False):
    d = project_dir(pid)
    edl_f, tl_f, ws_f = (os.path.join(d, 'plan', 'build', x) for x in ('edl.json', 'timeline.json', 'words_src.json'))
    edl = json.load(open(edl_f))
    ws = json.load(open(ws_f)) if os.path.exists(ws_f) else []
    best = best_clips(pid, fresh=True) if clips else []    # the whole video was analyzed: its best clips, for shorts
    return dict(edl=edl, lang=heard_in(pid), clips=best, transcript=' '.join(w['w'].strip() for w in ws), words=[w['w'].strip() for w in ws][:2000],
                timed=[dict(w=w['w'].strip(), t0=round(w['t0'], 2), t1=round(w['t1'], 2)) for w in ws][:60000],
                duration=round(ws[-1]['t1'], 1) if ws else 0)


class H(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def send_json(self, obj, code=200):
        b = json.dumps(obj).encode()
        self.send_response(code); self.send_header('Content-Type', 'application/json'); self.send_header('Content-Length', str(len(b)))
        self.end_headers(); self.wfile.write(b)

    def body(self):
        n = int(self.headers.get('Content-Length') or 0)
        return json.loads(self.rfile.read(n) or b'{}') if n else {}

    def send_file(self, path):
        if not os.path.isfile(path):
            return self.send_json({'error': 'not found'}, 404)
        size = os.path.getsize(path)
        ctype = mimetypes.guess_type(path)[0] or 'application/octet-stream'
        rng = self.headers.get('Range')
        start, end = 0, size - 1
        if rng and rng.startswith('bytes='):                     # video seeking needs byte ranges
            a, _, b = rng[6:].partition('-')
            start = int(a) if a else 0
            end = min(int(b), size - 1) if b else size - 1
            self.send_response(206); self.send_header('Content-Range', f'bytes {start}-{end}/{size}')
        else:
            self.send_response(200)
        self.send_header('Content-Type', ctype); self.send_header('Accept-Ranges', 'bytes')
        self.send_header('Content-Length', str(end - start + 1)); self.end_headers()
        with open(path, 'rb') as f:
            f.seek(start); left = end - start + 1
            while left > 0:
                chunk = f.read(min(1 << 20, left))
                if not chunk:
                    break
                try:
                    self.wfile.write(chunk)
                except (BrokenPipeError, ConnectionResetError):
                    return
                left -= len(chunk)

    def do_GET(self):
        u = urlparse(self.path)
        p = u.path
        try:
            if p in ('/', '/index.html'):
                return self.send_file(os.path.join(STATIC, 'index.html'))
            if p == '/editor':                                  # one app now: the clip-cutting brain lives in the AI chat of /
                self.send_response(302); self.send_header('Location', '/'); self.end_headers(); return
            if p == '/api/speech':                              # can the speech model here write Hinglish, or is there one to download first?
                from .. import model
                return self.send_json(dict(hindi=not model.find() or bool(model.find(model.HINDI)), size=model.GB))
            if p == '/api/edits':
                from .. import footage
                return self.send_json(footage.edits())
            if p == '/api/edit':
                from .. import footage
                return self.send_json(footage.opened(parse_qs(u.query).get('id', [''])[0]))
            if p in ('/api/edit/captions', '/api/edit/export'):     # the captions the timeline will get; how its export is going
                from .. import export
                eid = parse_qs(u.query).get('id', [''])[0]
                return self.send_json(export.captions(eid, exact=True) if p.endswith('captions') else export.state(eid))
            if p.startswith('/export/'):                        # a finished export: /export/<edit>/<file>.mp4
                from .. import export
                eid, _, name = unquote(p[len('/export/'):]).partition('/')
                try:
                    return self.send_file(export.file(eid, name))
                except ValueError as x:
                    return self.send_json({'error': str(x)}, 404)
            if p == '/api/edit/chat':
                from .. import director
                return self.send_json(director.chat(parse_qs(u.query).get('id', [''])[0]))
            if p.startswith('/clip/'):                          # /clip/<edit>/<clip>/proxy.mp4 | poster.jpg | ...
                from .. import footage
                eid, cid, name = (p[len('/clip/'):].split('/') + ['', ''])[:3]
                if name not in ('proxy.mp4', 'poster.jpg', 'strip.jpg', 'film.jpg', 'wave.json'):
                    return self.send_json({'error': 'not found'}, 404)
                return self.send_file(os.path.join(footage.folder(eid, cid), name))
            if p.startswith('/static/'):
                return self.send_file(os.path.join(STATIC, os.path.basename(p)))
            if p.startswith('/api/film/'):                      # the timeline's strip of pictures
                return self.send_file(film(p.rsplit('/', 1)[1]))
            if p == '/api/templates':
                return self.send_json([dict(id=t['id'], name=t['name'], desc=t['desc'], opts=t['opts'], fmt=t['fmt'], tag=t['tag'], cats=t.get('cats', []), palettes=t.get('palettes'),
                                            speed='fast' if t['id'] in FAST else 'pro',
                                            preview=f'/preview/{t["id"]}.mp4' if prev_file(t['id'] + '.mp4') else None) for t in TEMPLATES])
            if p.startswith('/fonts/'):
                return self.send_file(os.path.join(PKG, 'assets', 'fonts', os.path.basename(unquote(p))))
            if p.startswith('/preview/fx/'):
                return self.send_file(prev_file(unquote(p), 'fx') or os.path.join(PREV, 'fx', os.path.basename(unquote(p))))
            if p.startswith('/preview/'):
                return self.send_file(prev_file(unquote(p)) or os.path.join(PREV, os.path.basename(unquote(p))))
            if p == '/api/library':                             # your SFX / VFX folders, for the Sounds and VFX tabs
                from .. import library
                kind = parse_qs(u.query).get('kind', ['sfx'])[0]
                items = [x for x in library.index() if x['kind'] == kind and x.get('path')]
                name = lambda x: re.sub(r'[-_]+', ' ', os.path.splitext(os.path.basename(x['path']))[0].replace('.norm', '')).strip()
                return self.send_json([dict(key=library.key(x), name=name(x), folder=os.path.basename(os.path.dirname(x['path'])),
                                            blend=x.get('blend'), license=x.get('license'), url=f'/lib/{library.key(x)}') for x in items])
            if p.startswith('/lib/'):                           # only files that are in the library index
                from .. import library
                it = library.by_key().get(os.path.basename(p))
                return self.send_file(it['path']) if it else self.send_json({'error': 'not in the library'}, 404)
            if p == '/api/fxpreviews':
                ds = [os.path.join(d, 'fx') for d in (PREV, PREV_BUNDLED)]
                return self.send_json(sorted({f[:-4] for d in ds if os.path.isdir(d) for f in os.listdir(d) if f.endswith('.mp4')}))
            if p in ('/player/player.js', '/player/runtime.js'):   # HyperFrames' own player, from this computer (CDN if not found)
                f = hf_dist('hyperframes-player.global.js' if p.endswith('player.js') else 'hyperframe.runtime.iife.js')
                if f:
                    return self.send_file(f)
                self.send_response(302)
                self.send_header('Location', 'https://cdn.jsdelivr.net/npm/' + ('hyperframes@' + HF_VER + '/dist/hyperframes-player.global.js' if p.endswith('player.js')
                                                                                   else '@hyperframes/core@' + HF_VER + '/dist/hyperframe.runtime.iife.js'))
                self.end_headers(); return
            if p.startswith('/files/'):
                parts = unquote(p[len('/files/'):]).split('/')
                d = project_dir(parts[0])
                path = os.path.realpath(os.path.join(d, *parts[1:]))
                if not path.startswith(os.path.realpath(d) + os.sep):
                    return self.send_json({'error': 'forbidden'}, 403)
                if path.endswith('index.html') and 'live' in parse_qs(u.query) and os.path.isfile(path):
                    # live preview: load HyperFrames' runtime in the page, so the player shows every clip (captions, overlays,
                    # video) at its own time and plays the sound, exactly as the render does
                    page = open(path, encoding='utf-8').read().replace('<head>', '<head>\n    <script src="/player/runtime.js"></script>', 1)
                    b = page.encode('utf-8')
                    self.send_response(200); self.send_header('Content-Type', 'text/html; charset=utf-8'); self.send_header('Cache-Control', 'no-store')
                    self.send_header('Content-Length', str(len(b))); self.end_headers(); self.wfile.write(b); return
                return self.send_file(path)
            if p.startswith('/api/job/'):
                j = JOBS.get(p.rsplit('/', 1)[1])
                return self.send_json(j or {'error': 'no such job'}, 200 if j else 404)
            if p == '/api/music':                               # your tracks (~/.reelfx/music)
                from .. import music
                return self.send_json(dict(tracks=music.tracks(), default=music.default()))
            if p == '/api/settings':
                from .. import ai_editor
                return self.send_json(ai_editor.status())
            if p == '/api/models':                              # what the model menu shows
                from .. import ai_editor
                return self.send_json(ai_editor.models(parse_qs(u.query).get('provider', [None])[0]))
            if p == '/api/claude-connect':
                from .. import claude_connect
                return self.send_json(claude_connect.state())
            if p == '/api/update':                              # is there a newer reelfx? (looks in the background)
                from .. import update as updates
                return self.send_json(updates.state())
            return self.send_json({'error': 'not found'}, 404)
        except ValueError as e:
            return self.send_json({'error': str(e)}, 400)

    def ours(self):
        """Only reelfx's own page (or a script on this computer) may change things, not some other site open in the browser."""
        host = self.headers.get('Host') or ''
        origin = self.headers.get('Origin')
        return host.rsplit(':', 1)[0] in ('127.0.0.1', 'localhost', '[::1]') and (not origin or urlparse(origin).netloc == host)

    def do_POST(self):
        u = urlparse(self.path)
        p = u.path
        if not self.ours():
            return self.send_json({'error': 'Only the reelfx page can do that.'}, 403)
        try:
            if p == '/api/update':                                  # the Update button
                from .. import update as updates
                try:
                    return self.send_json(updates.start(restart, lambda: any(j['status'] == 'running' for j in JOBS.values())))
                except ValueError as e:
                    return self.send_json({'error': str(e)}, 400)
            if p == '/api/upload':                                  # raw body = the video file
                name = re.sub(r'[^\w.\-]+', '_', parse_qs(u.query).get('name', ['clip.mp4'])[0])[-80:] or 'clip.mp4'
                pid = uuid.uuid4().hex[:12]
                d = project_dir(pid); os.makedirs(d, exist_ok=True)
                n, left = int(self.headers.get('Content-Length') or 0), None
                left = n
                with open(os.path.join(d, name), 'wb') as f:
                    while left > 0:
                        chunk = self.rfile.read(min(1 << 20, left))
                        if not chunk:
                            break
                        f.write(chunk); left -= len(chunk)
                try:
                    info = subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width,height:format=duration',
                                           '-of', 'json', os.path.join(d, name)], capture_output=True, text=True).stdout
                    pj = json.loads(info); w, h = pj['streams'][0]['width'], pj['streams'][0]['height']; dur = float(pj['format']['duration'])
                except Exception:
                    shutil.rmtree(d, ignore_errors=True)
                    why = ffprobe_broken()                 # not the file's fault
                    return self.send_json({'error': why or 'That file is not a video ffmpeg can read.'}, 500 if why else 400)
                meta = dict(id=pid, file=name, w=w, h=h, duration=dur, created=time.time())
                json.dump(meta, open(os.path.join(d, 'project.json'), 'w'))
                return self.send_json(dict(meta, url=f'/files/{pid}/{name}'))
            if p == '/api/edit/clip':                               # raw body = one dropped file
                from .. import footage
                q = parse_qs(u.query)
                name = os.path.basename(q.get('name', [''])[0].replace('\\', '/'))[-120:]
                return self.send_json(footage.add(q.get('id', [''])[0], name, self.rfile.read, int(self.headers.get('Content-Length') or 0)))
            if p.startswith('/api/edit/'):
                from .. import footage
                o = self.body(); do = p.rsplit('/', 1)[1]
                if do == 'new':
                    return self.send_json(footage.new())
                if do == 'timeline':
                    return self.send_json(footage.arrange(o['id'], o.get('timeline')))
                if do in ('ask', 'rough', 'stop', 'plan'):              # the chat: say what you want, see the plan, make it
                    from .. import director
                    return self.send_json({'ask': lambda: director.ask(o['id'], o.get('text'), o.get('timeline')), 'rough': lambda: director.rough(o['id']),
                                           'stop': lambda: director.stop(o['id']), 'plan': lambda: director.mark(o['id'], o.get('message'), o.get('state'))}[do]())
                if do == 'word':                                         # fix a word of the captions
                    return self.send_json(footage.fix_word(o['id'], o.get('clip'), o.get('i'), o.get('text')))
                if do in ('export', 'halt', 'reveal'):                   # export the timeline as an MP4, stop it, show it in its folder
                    from .. import export
                    if do == 'export':
                        return self.send_json(export.start(o['id'], o.get('shape'), o.get('captions'), bool(o.get('fast'))))
                    if do == 'halt':
                        return self.send_json(export.stop(o['id']))
                    return self.send_json(dict(ok=export.reveal(o['id'], str(o.get('file') or ''))))
                if do == 'rename':
                    footage.rename(o['id'], o.get('name'), o.get('clip'))
                elif do in ('remove', 'restore'):
                    footage.remove(o['id'], o['clip'], back=do == 'restore')
                else:
                    return self.send_json({'error': 'not found'}, 404)
                return self.send_json(footage.opened(o['id']))
            if p == '/api/fetch':                                   # a link (YouTube, a podcast...) -> a new project, like an upload
                from .. import fetch
                url = str(self.body().get('url') or '').strip()
                if not fetch.is_url(url) or len(url) > 2000:
                    return self.send_json({'error': 'Paste a link that starts with http:// or https://'}, 400)
                pid = uuid.uuid4().hex[:12]
                d = project_dir(pid); os.makedirs(d, exist_ok=True)

                def got():
                    sj = json.load(open(os.path.join(d, 'source.json')))
                    meta = dict(id=pid, file=sj['file'], w=sj['w'], h=sj['h'], duration=sj['duration'], created=time.time(), source=url, title=sj['title'])
                    json.dump(meta, open(os.path.join(d, 'project.json'), 'w'))
                    return dict(meta, url=f'/files/{pid}/{sj["file"]}')
                return self.send_json({'job': new_job('fetch', pid, ['fetch', url, '-o', d], after=got)})
            if p == '/api/clips':                                   # the same video's best clips again, another number of them
                o = self.body(); pid = o['id']
                return self.send_json(dict(clips=best_clips(pid, n=max(1, min(int(o['n']), 30)) if o.get('n') else None)))
            if p == '/api/image':                                   # raw body = a picture or a clip for this project (Gallery, Room)
                from ..looks.gallery import IMG, VID
                q = parse_qs(u.query)
                pid, name = q.get('id', [''])[0], re.sub(r'[^\w.\-]+', '_', q.get('name', [''])[0])[-60:]
                d = images_dir(pid)
                if not os.path.isdir(project_dir(pid)):
                    return self.send_json({'error': 'Drop a video first.'}, 400)
                if not name.lower().endswith(IMG + VID):
                    return self.send_json({'error': 'Add pictures (JPG, PNG, WebP, GIF) or clips (MP4, MOV).'}, 400)
                if len(images(pid)) >= 24:
                    return self.send_json({'error': 'That is the most pictures one video can show (24).'}, 400)
                os.makedirs(d, exist_ok=True)
                f, left = os.path.join(d, f'{int(time.time() * 1000)}_{name}'), int(self.headers.get('Content-Length') or 0)
                part = f + '.part'                               # not a picture until it is whole and checked
                try:
                    with open(part, 'wb') as out:
                        while left > 0 and (chunk := self.rfile.read(min(1 << 20, left))):
                            out.write(chunk); left -= len(chunk)
                    if left > 0:
                        raise ValueError('the upload was cut off; try again')
                    if not subprocess.run(['ffprobe', '-v', 'error', '-select_streams', 'v:0', '-show_entries', 'stream=width', '-of', 'csv=p=0', part],
                                          capture_output=True, text=True).stdout.strip():
                        raise ValueError(f'{name} is not a picture reelfx can read')
                    os.replace(part, f)
                finally:
                    if os.path.exists(part):
                        os.remove(part)
                return self.send_json(dict(images=images(pid)))
            if p == '/api/image/remove':
                o = self.body()
                f = os.path.join(images_dir(o['id']), os.path.basename(str(o.get('name') or '')))
                if os.path.isfile(f):
                    os.remove(f)
                return self.send_json(dict(images=images(o['id'])))
            if p == '/api/music':                                   # raw body = a music file; it becomes the default track
                from .. import music
                name = music.safe_name(parse_qs(u.query).get('name', [''])[0])
                left = int(self.headers.get('Content-Length') or 0)
                os.makedirs(music.DIR, exist_ok=True)
                part = os.path.join(music.DIR, f'{uuid.uuid4().hex}.part')           # not a track until it is whole and checked
                try:
                    with open(part, 'wb') as f:
                        while left > 0 and (chunk := self.rfile.read(min(1 << 20, left))):
                            f.write(chunk); left -= len(chunk)
                    if left > 0:
                        raise ValueError('the upload was cut off; try again')
                    music.keep(part, name)
                finally:
                    if os.path.exists(part):
                        os.remove(part)
                return self.send_json(dict(tracks=music.tracks(), default=music.default()))
            if p == '/api/music/use':
                from .. import music
                music.use(str(self.body().get('name') or 'beat'))
                return self.send_json(dict(tracks=music.tracks(), default=music.default()))
            if p == '/api/story':                                   # several uploaded clips -> the AI (or reelfx alone) cuts them into one story
                from .. import footage, director
                o = self.body(); ids = [i for i in o.get('ids') or [] if isinstance(i, str) and re.fullmatch(r'[0-9a-f]{12}', i)]
                if not ids:
                    return self.send_json({'error': 'Add your clips first.'}, 400)
                names = o.get('names') if isinstance(o.get('names'), list) else []
                e = footage.new()
                for k, i in enumerate(ids):
                    inp, meta = input_file(i); name = os.path.basename(str(names[k] if k < len(names) and names[k] else meta['file']))[-120:]
                    if os.path.splitext(name)[1].lower() != os.path.splitext(inp)[1].lower():
                        name += os.path.splitext(inp)[1]
                    with open(inp, 'rb') as f:
                        footage.add(e['id'], name, f.read, os.path.getsize(inp))
                if o.get('rough'):
                    return self.send_json(dict(id=e['id']))         # the page asks for the cut when the clips are ready
                return self.send_json(dict(director.ask(e['id'], o.get('prompt') or 'Cut these clips into one video. Open with the strongest line.', None), id=e['id']))
            if p == '/api/story/make':                              # the plan you chose -> one new project with that video
                from .. import footage, director
                o = self.body(); eid = o.get('id')
                m = next((m for m in director.messages(eid) if m['id'] == o.get('message') and m.get('plan')), None)
                if not m:
                    return self.send_json({'error': 'That plan is not there any more.'}, 400)
                footage.arrange(eid, m['plan']['timeline']); director.mark(eid, m['id'], 'made')
                pid = uuid.uuid4().hex[:12]; d = project_dir(pid); os.makedirs(d, exist_ok=True); out = os.path.join(d, 'story.mp4')

                def made():
                    pi = probe(out)
                    meta = dict(id=pid, file='story.mp4', w=pi['w'], h=pi['h'], duration=pi['dur'], created=time.time(), story=eid)
                    json.dump(meta, open(os.path.join(d, 'project.json'), 'w'))
                    return dict(meta, url=f'/files/{pid}/story.mp4')
                return self.send_json({'job': new_job('story', pid, ['export', eid, '--no-captions', '-o', out], after=made, env={'REELFX_EDITS': footage.EDITS})})
            if p == '/api/merge':                                   # clips -> one new project with the joined video, always made from the clips themselves
                o = self.body()                                     # parts: [{id, name, a, b, was}] (a-b: the seconds used; was: where that sat in the project `keep`)
                parts = o.get('parts') or [dict(id=i) for i in o.get('ids') or []]
                if len(parts) < (1 if o.get('keep') else 2):
                    return self.send_json({'error': 'Pick two or more clips to join.'}, 400)
                inputs = []
                for x in parts:
                    try:
                        f, m = input_file(x['id'])
                    except OSError:
                        f, m = '', {}
                    if not os.path.exists(f):
                        return self.send_json({'error': f'{x.get("name") or "One of the clips"} is no longer on this computer. Remove it from the clips, or add it again.'}, 400)
                    inputs.append(f)
                    x['a'], x['b'] = max(0.0, float(x.get('a') or 0)), min(float(x.get('b') or m['duration']), m['duration'])
                    x['name'] = str(x.get('name') or m['file'])
                pid = uuid.uuid4().hex[:12]
                d = project_dir(pid); os.makedirs(d, exist_ok=True)
                out = os.path.join(d, 'joined.mp4')
                xf = max(0.0, min(float(o.get('crossfade') or 0), 1.5))
                args = ['merge', *inputs, '-o', out, '--crossfade', str(xf), '--cuts', ','.join(f'{x["a"]:.3f}-{x["b"]:.3f}' for x in parts)]

                def done():
                    pi = probe(out)
                    clips = json.load(open(os.path.join(d, 'joined.clips.json')))['clips']
                    meta = dict(id=pid, file='joined.mp4', w=pi['w'], h=pi['h'], duration=pi['dur'], created=time.time(), clips=clips, crossfade=xf,
                                parts=[dict(id=x['id'], name=x['name'], a=x['a'], b=x['b']) for x in parts])
                    if o.get('keep'):
                        carry(o['keep'], pid, [(x.get('was'), c['start']) for x, c in zip(parts, clips)])
                    json.dump(meta, open(os.path.join(d, 'project.json'), 'w'))
                    return dict(meta, url=f'/files/{pid}/joined.mp4', images=images(pid))
                return self.send_json({'job': new_job('merge', pid, args, after=done)})
            if p == '/api/analyze':                                 # transcript + the editor brain's plan
                o = self.body(); pid = o['id']
                inp, meta = input_file(pid)
                args = ['plan', inp, '--work', os.path.join(project_dir(pid), 'plan'), '--format', '9:16'] + lang_args(o)
                for k in ('start', 'end'):
                    if o.get(k) not in (None, ''):
                        args += [f'--{k}', str(float(o[k]))]
                os.makedirs(os.path.join(project_dir(pid), 'plan'), exist_ok=True)   # where the transcript starts, for word fixes
                json.dump({'start': float(o['start']) if o.get('start') not in (None, '') else 0.0},
                          open(os.path.join(project_dir(pid), 'plan', 'trim.json'), 'w'))
                whole = o.get('start') in (None, '') and o.get('end') in (None, '')
                return self.send_json({'job': new_job('analyze', pid, args, work=os.path.join(project_dir(pid), 'plan'), after=lambda: plan_summary(pid, clips=whole))})
            if p == '/api/word':                                    # fix a word whisper misheard; every template's captions use it
                o = self.body(); pid = o['id']
                w = re.sub(r'\s+', ' ', str(o.get('w') or '')).strip()
                if not w or len(w) > 60:
                    return self.send_json({'error': 'Type the word (up to 60 characters).'}, 400)
                d = project_dir(pid); inp, meta = input_file(pid)
                ws_f = os.path.join(d, 'plan', 'build', 'words_src.json')
                if not os.path.exists(ws_f):
                    return self.send_json({'error': 'Analyze the video first.'}, 400)
                ws = json.load(open(ws_f)); i = int(o.get('i', -1))
                if not 0 <= i < len(ws):
                    return self.send_json({'error': 'No such word.'}, 400)
                tf = os.path.join(d, 'plan', 'trim.json')
                off = float(json.load(open(tf)).get('start') or 0) if os.path.exists(tf) else 0.0
                t0, t1 = round(ws[i]['t0'] + off, 3), round(ws[i]['t1'] + off, 3)
                ff = inp + '.fixes.json'
                fixes = json.load(open(ff)) if os.path.exists(ff) else []
                old = ws[i]['w']
                same = [x for x in fixes if x.get('lang', 'en') == heard_in(pid) and min(t1, x['t1']) - max(t0, x['t0']) > 0.5 * min(t1 - t0, x['t1'] - x['t0'])]
                frm = same[0].get('from', old.strip()) if same else old.strip()       # keep what whisper first heard
                fixes = [x for x in fixes if x not in same] + [dict(t0=t0, t1=t1, w=w, lang=heard_in(pid), **{'from': frm})]
                json.dump(sorted(fixes, key=lambda x: x['t0']), open(ff, 'w'), indent=1, ensure_ascii=False)
                ws[i]['w'] = old[:len(old) - len(old.lstrip())] + w
                json.dump(ws, open(ws_f, 'w'), indent=0)
                return self.send_json({'ok': True, 'w': w})
            if p == '/api/render':
                o = self.body(); pid = o['id']; t = BY_ID[o['template']]
                if t['id'] == 'custom' and o.get('captions') is False:
                    o['captions_style'], o['captions'] = 'none', True      # custom has no --no-captions: the style is 'none'
                inp, meta = input_file(pid)
                n = len([f for f in os.listdir(project_dir(pid)) if f.startswith('edit_') and f.endswith('.mp4')]) + 1
                out = os.path.join(project_dir(pid), f'preview_{t["id"]}_{int(time.time())}.mp4' if o.get('preview') else f'edit_{n:02d}_{t["id"]}.mp4')
                work = os.path.join(project_dir(pid), 'work_' + t['id'])
                if o.get('clip') not in (None, '') and not o.get('preview') and not o.get('live'):   # one of the best clips, as its own short
                    at = lambda s: f'{int(s) // 60}m{int(s) % 60:02d}s'          # named by its place in the video: its number can change
                    part = f'{at(float(o["start"]))}-{at(float(o["end"]))}'
                    out = os.path.join(project_dir(pid), f'short_{part}_{t["id"]}.mp4')
                    work = os.path.join(project_dir(pid), f'work_{t["id"]}_short_{part}')
                live = bool(o.get('live'))                     # live preview: build the edit page only; the app plays it
                args = t['cmd'] + common_args(o, inp, work) + (['--no-render'] if live else ['-o', out] + (['--draft'] if o.get('preview') else []))
                if o.get('preview') and not live:
                    shutil.rmtree(os.path.join(work, 'snapshots'), ignore_errors=True)   # only this preview's frames
                if t['id'] == 'custom':
                    off = float(o.get('start') or 0)
                    edits = dict(captions=o.get('captions_style') or 'bold',
                                 segments=[dict(sg, t0=max(float(sg['t0']) - off, 0), t1=max(float(sg['t1']) - off, 0)) for sg in o.get('segments', [])])
                    os.makedirs(work, exist_ok=True)
                    ef = os.path.join(work, 'edits.json'); json.dump(edits, open(ef, 'w'), indent=1)
                    args += ['--edits', ef]
                    if o.get('cut'):
                        args.append('--cut-silence')
                if o.get('words') and 'words' in t['opts']:
                    args += ['--words', ','.join(w.strip() for w in o['words'] if w.strip())]
                if o.get('hook') and 'hook' in t['opts']:
                    args += ['--hook', o['hook']]
                if o.get('card') and 'card' in t['opts']:
                    args += ['--card', o['card']]
                if o.get('palette') and 'palette' in t['opts']:
                    args += ['--palette', o['palette']]
                if o.get('music') and 'music' in t['opts']:
                    from .. import music
                    if o['music'] not in ['beat', 'none'] + music.tracks():
                        return self.send_json({'error': 'No such track.'}, 400)
                    args += ['--music', o['music']]
                pics = [x['name'] for x in images(pid)] if 'images' in t['opts'] else []
                if pics:
                    args += ['--images', images_dir(pid)]
                cards = o.get('cards') if 'cards' in t['opts'] else None
                if cards:
                    args += ['--cards', json.dumps(cards, ensure_ascii=False)]
                from .. import project
                what = [inp, os.path.getmtime(inp)] + [o.get(x) for x in ('start', 'end', 'format', 'words', 'hook', 'card', 'palette', 'smart')] + [pics, cards] + [o[x] for x in ('drop', 'keep') if o.get(x)]
                from .. import mine as own_changes, over, rows
                off = float(o.get('start') or 0)               # your effects on top of a template (Captions & Effects has its own way)
                mine = [] if t['id'] == 'custom' else [dict(sg, t0=max(float(sg['t0']) - off, 0), t1=max(float(sg['t1']) - off, 0))
                                                       for sg in o.get('segments') or [] if sg.get('type') in over.TOP]
                def before():
                    project.made_from(work, what); over.save(work, mine); own_changes.save(work, o.get('mine') if t['id'] != 'custom' else None, off)
                def timeline():                                # what the app's timeline shows: nothing is worth failing the edit for
                    try:
                        r, end = rows.read(work, off, meta['duration']), float(o.get('end') or meta['duration'])
                        r['mine'] = [*(o.get('drop') or []), [0, off], [end, meta['duration']]]      # which of its cuts are yours
                        return r
                    except Exception as x:
                        print('rows:', type(x).__name__, x, flush=True); return None
                own = dict(work=work, before=before)
                if o.get('words') or o.get('card') or o.get('hook') or cards or os.path.exists(inp + '.fixes.json'):
                    args.append('--replan')                    # (word fixes: the captions are re-planned from the fixed transcript)
                rel = os.path.relpath(out, project_dir(pid))
                if live:
                    wrel = os.path.relpath(work, project_dir(pid)).replace(os.sep, '/')
                    return self.send_json({'job': new_job('live', pid, args, env={'REELFX_LIVE': '1'}, **own,
                                                          after=lambda: dict(page=f'/files/{pid}/{wrel}/index.html?live=1&v={int(time.time() * 1000)}', live=True, rows=timeline()))})
                def after(work=work):
                    snaps = sorted(f for f in os.listdir(os.path.join(work, 'snapshots')) if f.endswith('.png')) if os.path.isdir(os.path.join(work, 'snapshots')) else []
                    return dict(video=f'/files/{pid}/{rel}', rows=timeline(), preview=bool(o.get('preview')), snapshots=[f'/files/{pid}/{os.path.relpath(work, project_dir(pid))}/snapshots/{s}' for s in snaps])
                return self.send_json({'job': new_job('preview' if o.get('preview') else 'render', pid, args, out=out, after=after, **own,
                                                      env={'REELFX_RENDER_FPS': '15'} if o.get('preview') else None)})
            if p in ('/api/ai', '/api/claude'):                     # the AI editor: your prompt -> template, words, settings, effects
                from .. import ai_editor
                o = self.body(); pid = o['id']
                d = project_dir(pid)
                edl_f = os.path.join(d, 'plan', 'build', 'edl.json')
                if not os.path.exists(edl_f):
                    return self.send_json({'error': 'Analyze the video first.'}, 400)
                edl = json.load(open(edl_f))
                ws = json.load(open(os.path.join(d, 'plan', 'build', 'words_src.json')))
                dur = ws[-1]['t1'] if ws else 0
                clips = clips_for(pid, ws) if dur > 75 else None
                try:
                    s = ai_editor.suggest([dict(id=t['id'], name=t['name'], description=t['desc']) for t in TEMPLATES], ws, edl, dur, clips,
                                          prompt=o.get('prompt'), current=o.get('current'), history=o.get('history'), pictures=len(images(pid)))
                except Exception as e:
                    return self.send_json({'error': str(e)}, 502)
                return self.send_json(s)
            if p == '/api/settings':
                from .. import ai_editor
                o = self.body()
                if 'anthropic_api_key' in o:
                    ai_editor.save_key(o['anthropic_api_key'] or '')
                if o.get('provider') or 'key' in o or 'model' in o:
                    ai_editor.save(o.get('provider'), o.get('key'), o.get('model'))
                return self.send_json(ai_editor.status())
            if p == '/api/claude-connect':                          # install Claude Code if needed, then its login, without a terminal
                from .. import claude_connect
                o = self.body()
                act = {'start': claude_connect.start, 'cancel': claude_connect.cancel, 'code': lambda: claude_connect.code(o.get('code'))}[o['action']]
                try:
                    return self.send_json(act())
                except ValueError as e:
                    return self.send_json({'error': str(e)}, 400)
            if p.startswith('/api/job/') and p.endswith('/cancel'):
                j = JOBS.get(p.split('/')[3])
                if j and j['status'] == 'running':
                    j['cancelled'] = True
                    stop(j)
                    j.update(status='error', error='Cancelled')
                return self.send_json(j or {})
            return self.send_json({'error': 'not found'}, 404)
        except (ValueError, KeyError, FileNotFoundError) as e:
            return self.send_json({'error': str(e) if p.startswith('/api/edit/') and isinstance(e, ValueError) else f'{type(e).__name__}: {e}'}, 400)


SERVER = {}


def restart():
    """Stop serving; main() then starts the app again on the same port, with the new code."""
    SERVER['again'] = True
    SERVER['srv'].shutdown()


def early_model():
    from .. import model
    for get in ([whisper_program] if WIN else []) + [model.get]:
        try:
            get()
        except SystemExit as e:                            # the first job that needs it tries again and says so on the page
            print(e, flush=True)


def taken(port):
    """Who answers on this port: 'reelfx', 'other', or None. (Asked first: Windows lets two programs open the same port.)"""
    import http.client, socket
    try:
        socket.create_connection(('127.0.0.1', port), timeout=1).close()
    except OSError:
        return None
    c = http.client.HTTPConnection('127.0.0.1', port, timeout=4)
    try:
        c.request('GET', '/api/update')
        return 'reelfx' if 'boot' in json.loads(c.getresponse().read()) else 'other'
    except (OSError, ValueError, TypeError, http.client.HTTPException):
        return 'other'
    finally:
        c.close()


def main(port=8765, open_browser=True):
    os.makedirs(PROJ, exist_ok=True); os.makedirs(PREV, exist_ok=True)
    who = taken(port)
    if who == 'reelfx':                                    # typed `reelfx app` twice: show them the one that is open
        url = f'http://127.0.0.1:{port}'
        print(f'reelfx is already running at {url}', flush=True)
        if open_browser:
            webbrowser.open(url)
        return
    if who:                                                # another program lives here: the next free one
        port = next((p for p in range(port + 1, port + 40) if not taken(p)), port)
    srv = SERVER['srv'] = ThreadingHTTPServer(('127.0.0.1', port), H)
    url = f'http://127.0.0.1:{port}'
    print(f'reelfx app running at {url}  (Ctrl+C to stop)', flush=True)
    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(url)).start()
    from .. import model
    if not model.find() or WIN and not whisper_cli():      # the installer's download was cut short: get it while they look around
        threading.Thread(target=early_model, daemon=True).start()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for j in JOBS.values():                            # jobs run in their own process groups: end them with the app
            if j['status'] == 'running':
                stop(j)
    if SERVER.get('again'):
        srv.server_close()
        print('reelfx: updated, starting again', flush=True)
        cmd = SELF + ['app', '--port', str(port), '--no-browser']
        if os.name != 'nt':
            os.execv(cmd[0], cmd)
        try:                                               # Windows can't swap a program in place: this one waits for the new one
            sys.exit(subprocess.call(cmd))
        except KeyboardInterrupt:
            pass
