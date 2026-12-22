"""EXPORT: the new editor's timeline -> one MP4, with captions. ffmpeg only: no browser, no AI, nothing else to install.

What you see is what you get. The page plays the same timeline (footage.py): "Your video" pieces one after the other, B-roll over
them from its second `at`, each piece filling the frame or shown whole over a blurred copy of itself, muted or not.
  1. every piece is cut from your own file (never the light copy) into a frame-exact part of the right size
  2. one pass joins them, lays the B-roll on top, mixes the sound and draws the captions
Captions are the Studio ones: white Unbounded, a soft shadow, each word going from dim to white as it is said, a few words at a
time, kept clear of the app buttons on 9:16. They come from what is said in the pieces you hear (not muted ones, not B-roll).
The finished file goes to ~/.reelfx/edits/<id>/exports/. One export per edit at a time; it can be stopped."""
import json, math, os, re, shutil, subprocess, sys, tempfile, threading, time
from . import footage
from .util import log

FPS = 30
SIZES = {'9:16': (1080, 1920), '4:5': (1080, 1350), '1:1': (1080, 1080), '16:9': (1920, 1080)}
DRAFT = 0.5                                               # a quick draft is half the size
FONT = os.path.join(os.path.dirname(__file__), 'assets', 'fonts', 'Unbounded.ttf')
DIM = 0x9E                                                # a word not said yet: 38% white, like Studio
STATE, LOCK = {}, threading.Lock()


# ---------------------------------------------------------------- what is on the timeline

def shape_of(e, tl):
    """The shape you picked, or the one closest to the first clip (as the page does)."""
    if tl.get('shape') in SIZES:
        return tl['shape']
    c = next((c for c in e['clips'] if tl['main'] and c['id'] == tl['main'][0]['clip']), None)
    if not c:
        return '9:16'
    r = math.log(c['w'] / c['h'])
    return min(SIZES, key=lambda k: abs(math.log(SIZES[k][0] / SIZES[k][1]) - r))


def frames(p):
    return max(1, round((p['out'] - p['in']) * FPS))         # every piece is a whole number of frames, so sound and picture stay together


def starts(tl, exact=False):
    """Where each piece of your video starts in the finished video (seconds). exact: as the page plays it, not frame by frame."""
    out, t = [], 0
    for p in tl['main']:
        out.append(t if exact else t / FPS); t += (p['out'] - p['in']) if exact else frames(p)
    return out, t if exact else t / FPS


def words_of(eid, cid):
    return footage.words(eid, cid, captions=True)        # with the words you corrected


def said(eid, e, tl, exact=False):
    """What is heard, in the finished video's seconds: [{w, t0, t1}] from the pieces of your video that are not muted."""
    clips = {c['id']: c for c in e['clips']}
    at, _ = starts(tl, exact)
    cache, out = {}, []
    for k, (p, a) in enumerate(zip(tl['main'], at)):
        c = clips.get(p['clip'])
        if not c or c['kind'] != 'video' or p.get('mute') or not c.get('audio'):
            continue
        if p['clip'] not in cache:
            cache[p['clip']] = words_of(eid, p['clip'])
        end = p['out'] if exact else p['in'] + frames(p) / FPS
        for w in cache[p['clip']]:
            if not re.search(r'\w', w['w']) or not p['in'] <= (w['t0'] + w['t1']) / 2 < end:
                continue
            t0, t1 = max(w['t0'], p['in']), min(w['t1'], end)
            out.append(dict(w=w['w'].strip(), t0=round(a + t0 - p['in'], 3), t1=round(a + max(t1, t0 + 0.05) - p['in'], 3), piece=k, c=p['clip'], i=w['i']))
    return out


def captions(eid, e=None, tl=None, exact=False):
    """The caption lines of the timeline: [{t0, t1, words:[{w, t}]}], in the finished video's seconds. The page shows the same ones
    (exact: in its own seconds, which differ from the frame-exact export by a few hundredths at most)."""
    e = e or footage.load(eid)
    tl = tl or footage.clean(e, e.get('timeline'))
    if tl.get('captions') is False:
        return []
    ws = said(eid, e, tl, exact)
    _, total = starts(tl, exact)
    gs, g = [], []
    for w in ws:                                          # a few words at a time: a new line at every cut, full stop, comma, pause or long line
        if g and (len(g) >= 4 or w['piece'] != g[-1]['piece'] or w['t0'] - g[-1]['t1'] > 0.45 or g[-1]['w'][-1:] in '.,?!;:' or sum(len(x['w']) + 1 for x in g) + len(w['w']) > 22):
            gs.append(g); g = []
        g.append(w)
    if g:
        gs.append(g)
    out = []
    for i, g in enumerate(gs):
        t0 = max(g[0]['t0'] - 0.03, 0)
        t1 = min(g[-1]['t1'] + 0.3, gs[i + 1][0]['t0'] - 0.04) if i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, total)
        if t1 - t0 > 0.05:
            out.append(dict(t0=round(t0, 3), t1=round(t1, 3), words=[dict(w=w['w'], t=w['t0'], c=w['c'], i=w['i']) for w in g]))
    return out


# ---------------------------------------------------------------- captions as a subtitle file (drawn by ffmpeg's libass)

def size_of(W, H):
    """Caption letters in CSS px (the page draws the same size): 56 px on a 1080-wide phone video, 48 on a 1080-high wide one."""
    return (48 if W > H else 56) * min(W, H) / 1080


EM = 1.548                                                # libass sizes a font by its whole line (Unbounded: 1.548 em), CSS by the em


def low(W, H, cap=None):
    """Where the captions' bottom edge sits (0-1 of the height): where you dragged them, else 76.5% on 9:16 (clear of the username,
    caption and buttons that Reels, TikTok and Shorts put on top, as in every reelfx template) and 92% on other shapes.
    On 9:16 a dragged place stays between the app's top bar and its username area. The page uses the same numbers."""
    from .safezone import applies
    y = (cap or {}).get('y')
    if applies(W, H):
        return min(0.765, max(0.2, y)) if y else 0.765
    return min(0.97, max(0.1, y)) if y else 0.92


def place(W, H, cap=None):
    """(left, right, bottom) margins in px: 11.5% sides on 9:16 (clear of the buttons column), 6% on other shapes."""
    from .safezone import applies
    side = 0.115 if applies(W, H) else 0.06
    return round(W * side), round(W * side), round(H * (1 - low(W, H, cap)))


def stamp(t):
    cs = max(0, round(t * 100))
    return f'{cs // 360000}:{cs // 6000 % 60:02d}:{cs // 100 % 60:02d}.{cs % 100:02d}'


def ass(lines, W, H, cap=None):
    """The caption lines as an ASS subtitle file: a blurred shadow layer under the words, each word fading from dim to white."""
    css, (l, r, b) = size_of(W, H) * (cap or {}).get('size', 1), place(W, H, cap)
    fs = round(css * EM)
    edge = round(css * 0.017, 2)                          # the font file has one weight: a thin white edge makes it Studio's Medium
    safe = lambda s: s.replace('\\', '/').replace('{', '(').replace('}', ')')
    head = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {W}
PlayResY: {H}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Unbounded,{fs},&H00FFFFFF,&H00FFFFFF,&H00FFFFFF,&H00000000,0,0,0,0,100,100,0,0,1,{edge},0,2,{l},{r},{b},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    drop = max(2, round(css * 0.04))
    for c in lines:
        text = ' '.join(safe(w['w']) for w in c['words'])
        ev.append(f"Dialogue: 0,{stamp(c['t0'])},{stamp(c['t1'])},Cap,,0,0,{b - drop},,{{\\1c&H000000&\\3c&H000000&\\1a&H70&\\3a&H70&\\blur{max(3, round(css * 0.2))}}}{text}")
        parts = []
        for w in c['words']:
            k = max(0, round((w['t'] - 0.02 - c['t0']) * 1000))
            parts.append(f"{{\\1a&H{DIM:02X}&\\3a&H{DIM:02X}&\\t({k},{k + 120},\\1a&H00&\\3a&H00&)}}{safe(w['w'])}")
        ev.append(f"Dialogue: 1,{stamp(c['t0'])},{stamp(c['t1'])},Cap,,0,0,0,,{' '.join(parts)}")
    return head + '\n'.join(ev) + '\n'


FULL = ['/opt/homebrew/opt/ffmpeg-full/bin/ffmpeg', '/usr/local/opt/ffmpeg-full/bin/ffmpeg']    # Homebrew's plain ffmpeg has no libass since 8.0
NO_TEXT = ('This ffmpeg cannot draw captions (it was built without libass). '
           + ('Run "brew install ffmpeg-full" in a terminal, then export again. ' if sys.platform == 'darwin' else 'Install an ffmpeg built with libass, then export again. ')
           + 'Or turn Captions off to export without them.')
_FF = []


def _draws(ff):
    try:
        return ' subtitles ' in subprocess.run([ff, '-hide_banner', '-filters'], capture_output=True, text=True, timeout=20).stdout
    except (OSError, subprocess.SubprocessError):
        return False


def ffmpeg():
    """The ffmpeg to export with: the one on PATH, or Homebrew's ffmpeg-full when only that one can draw captions."""
    if not _FF:
        _FF.append(next((f for f in ['ffmpeg', *FULL] if (f == 'ffmpeg' or os.path.isfile(f)) and _draws(f)), 'ffmpeg'))
    return _FF[0]


def can_draw_text():
    return _draws(ffmpeg())


# ---------------------------------------------------------------- the video

def picture(W, H, whole, pos=None, zoom=1):
    """ffmpeg filter for one piece: fill the frame (cut the edges), or show it whole over a dark blurred copy of itself.
    pos/zoom (reframed on the video): which part stays in the frame and how close, as the page's object-position + scale."""
    if not whole:
        x, y = pos or (0.5, 0.5)
        return (f'scale={round(W * zoom)}:{round(H * zoom)}:force_original_aspect_ratio=increase,'
                f'crop={W}:{H}:(iw-{W})*{x:.4f}:(ih-{H})*{y:.4f},setsar=1')
    w4, h4 = max(2, W // 8 * 2), max(2, H // 8 * 2)
    return (f'split[bg][fg];[bg]scale={w4}:{h4}:force_original_aspect_ratio=increase,crop={w4}:{h4},scale={round(w4 * 1.16)}:{round(h4 * 1.16)},'
            f'crop={w4}:{h4},gblur=sigma={max(2, round(w4 * 0.055))},colorchannelmixer=rr=.55:gg=.55:bb=.55,scale={W}:{H},setsar=1[b];'
            f'[fg]scale={W}:{H}:force_original_aspect_ratio=decrease,setsar=1[f];[b][f]overlay=(W-w)/2:(H-h)/2')


def cut(eid, c, p, W, H, out, sound, fast):
    """One piece -> out (.mkv: H.264 + plain sound, so the parts join without gaps)."""
    src = os.path.join(footage.folder(eid, c['id']), c['file'])
    n = frames(p); d = n / FPS
    a = ['-ss', f'{p["in"]:.3f}', '-t', f'{d + 0.5:.3f}', '-i', src] if c['kind'] == 'video' else ['-loop', '1', '-framerate', str(FPS), '-t', f'{d + 0.5:.3f}', '-i', src]
    hear = sound and c['kind'] == 'video' and c.get('audio')
    if not hear:
        a += ['-f', 'lavfi', '-t', f'{d:.3f}', '-i', 'anullsrc=r=48000:cl=stereo']
    fade = min(0.008, d / 4)
    au = (f'[0:a:0]aresample=48000,aformat=sample_fmts=fltp:channel_layouts=stereo,apad,atrim=0:{d:.4f},'
          f'afade=t=in:d={fade:.4f},afade=t=out:st={d - fade:.4f}:d={fade:.4f}[a]') if hear else '[1:a]atrim=0:{:.4f}[a]'.format(d)
    fc = f'[0:v]fps={FPS},{picture(W, H, p.get("fit") == "whole", p.get("pos"), p.get("zoom", 1))},format=yuv420p,tpad=stop_mode=clone:stop_duration={d:.3f},trim=end_frame={n},setpts=PTS-STARTPTS[v];{au}'
    return [ffmpeg(), '-v', 'error', '-y', *a, '-filter_complex', fc, '-map', '[v]', '-map', '[a]', '-frames:v', str(n),
            '-c:v', 'libx264', '-preset', 'ultrafast' if fast else 'veryfast', '-crf', '20' if fast else '14', '-g', str(FPS),
            '-c:a', 'pcm_s16le', out]


def plan(eid, shape=None, with_captions=None, fast=False):
    """Everything the export needs, checked: (edit, timeline, W, H, caption lines)."""
    e = footage.load(eid)
    tl = footage.clean(e, e.get('timeline'))
    if not tl['main']:
        raise ValueError('Put a clip on the timeline first.')
    clips = {c['id']: c for c in e['clips']}
    for p in tl['main'] + tl['over']:
        c = clips[p['clip']]
        if c['state'] in ('waiting', 'preparing') or (c['kind'] == 'video' and not c.get('playable')):
            raise ValueError(f'“{c["name"]}” is still getting ready. Export when it is.')
    if shape in SIZES:
        tl['shape'] = shape
    W, H = SIZES[shape_of(e, tl)]
    if fast:
        W, H = round(W * DRAFT) // 2 * 2, round(H * DRAFT) // 2 * 2
    if with_captions is not None:
        tl['captions'] = bool(with_captions)
    lines = captions(eid, e, tl)
    if lines and not can_draw_text():
        raise ValueError(NO_TEXT)
    return e, tl, W, H, lines


def name_for(e, shape):
    base = re.sub(r'[^\w\- ]+', '', e.get('name') or '').strip()[:50] or 'reelfx'
    return f'{base} {shape.replace(":", "x")} {time.strftime("%Y-%m-%d %H.%M")}.mp4'


def run(eid, shape=None, with_captions=None, fast=False, out=None, said_=print, stop=None):
    """Export the edit. said_(progress 0-100, what is happening) tells how far it is. -> the finished file's path."""
    e, tl, W, H, lines = plan(eid, shape, with_captions, fast)
    shp = shape_of(e, tl)
    clips = {c['id']: c for c in e['clips']}
    at, total = starts(tl)
    over = [o for o in tl['over'] if o['at'] < total - 0.05]
    tmp = tempfile.mkdtemp(prefix='reelfx-export-')
    proc = {}

    def go(cmd, weight=None, base=0, length=1):
        if stop and stop.is_set():
            raise InterruptedError

        def watch(p):                                     # Stop pressed: end ffmpeg now, not when this part is done
            while p.poll() is None:
                if stop and stop.is_set():
                    p.kill()
                time.sleep(0.2)
        if weight is None:
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=tmp)
            proc['p'] = p
            threading.Thread(target=watch, args=(p,), daemon=True).start()
            err = p.communicate()[1]
        else:                                             # the long last pass: ffmpeg's own clock tells how far it is
            p = subprocess.Popen(cmd[:1] + ['-progress', 'pipe:1', '-nostats'] + cmd[1:], stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=tmp, text=True)
            proc['p'] = p
            threading.Thread(target=watch, args=(p,), daemon=True).start()
            errs = []
            threading.Thread(target=lambda: errs.append(p.stderr.read()), daemon=True).start()
            for line in p.stdout:
                if line.startswith('out_time_us=') and line[12:].strip().isdigit():
                    said_(min(99, base + weight * int(line[12:]) / 1e6 / max(length, 0.1)), 'Putting it together')
            p.wait()
            err = ''.join(errs)
        if stop and stop.is_set():
            raise InterruptedError
        if p.returncode:
            msg = (err.decode(errors='replace') if isinstance(err, bytes) else err or '').strip().splitlines()
            raise RuntimeError('ffmpeg: ' + (msg[-1] if msg else 'failed'))

    try:
        parts = []
        n = len(tl['main']) + len(over)
        for i, p in enumerate(tl['main']):
            said_(2 + 60 * i / n, f'Cutting piece {i + 1} of {len(tl["main"])}')
            f = f'm{i:03d}.mkv'
            go(cut(eid, clips[p['clip']], p, W, H, f, not p.get('mute'), fast))
            parts.append(f)
        with open(os.path.join(tmp, 'list.txt'), 'w') as fh:
            fh.write(''.join(f"file '{f}'\n" for f in parts))
        ins, fc, mix = ['-f', 'concat', '-safe', '0', '-i', 'list.txt'], [], ['[0:a]']
        top = '[0:v]'
        for k, o in enumerate(over):
            said_(2 + 60 * (len(tl['main']) + k) / n, f'Cutting B-roll {k + 1} of {len(over)}')
            o = dict(o, out=o['in'] + min(o['out'] - o['in'], total - o['at']))
            f = f'o{k:03d}.mkv'
            go(cut(eid, clips[o['clip']], o, W, H, f, o.get('mute') is False, fast))
            ins += ['-i', f]
        # the first B-roll in the list wins where two overlap (as in the page): lay the later ones down first
        for k in sorted(range(len(over)), key=lambda k: -over[k]['at']):
            o, j = over[k], k + 1
            fc.append(f'[{j}:v]setpts=PTS-STARTPTS+{o["at"]:.3f}/TB[ov{k}]')
            nxt = f'[v{k}]'
            fc.append(f'{top}[ov{k}]overlay=eof_action=pass:enable=\'gte(t,{o["at"]:.3f})\'{nxt}')
            top = nxt
            if o.get('mute') is False:
                ms = round(o['at'] * 1000)
                fc.append(f'[{j}:a]adelay={ms}|{ms}[oa{k}]'); mix.append(f'[oa{k}]')
        if lines:
            with open(os.path.join(tmp, 'captions.ass'), 'w', encoding='utf-8') as fh:
                fh.write(ass(lines, W, H, tl.get('cap')))
            os.makedirs(os.path.join(tmp, 'fonts'))
            shutil.copy(FONT, os.path.join(tmp, 'fonts'))
            fc.append(f'{top}subtitles=captions.ass:fontsdir=fonts[vc]'); top = '[vc]'
        fc.append(f'{top}format=yuv420p[vo]')
        # B-roll you hear plays over your voice at full level, as in the page; a limiter keeps the two together from crackling
        fc.append(f'{"".join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first,alimiter=limit=0.89:level=false[ao]' if len(mix) > 1 else '[0:a]anull[ao]')
        d = os.path.join(footage.folder(eid), 'exports'); os.makedirs(d, exist_ok=True)
        final = out or os.path.join(d, name_for(e, shp))
        part = os.path.join(tmp, 'out.mp4')
        go([ffmpeg(), '-v', 'error', '-y', *ins, '-filter_complex', ';'.join(fc), '-map', '[vo]', '-map', '[ao]', '-t', f'{total:.3f}', '-r', str(FPS),
            '-c:v', 'libx264', '-preset', 'veryfast' if fast else 'medium', '-crf', '24' if fast else '18', '-pix_fmt', 'yuv420p',
            '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart', part], weight=36, base=63, length=total)
        os.makedirs(os.path.dirname(os.path.abspath(final)), exist_ok=True)
        shutil.move(part, final)
        said_(100, 'Done')
        return final
    finally:
        p = proc.get('p')
        if p and p.poll() is None:
            p.kill()
        shutil.rmtree(tmp, ignore_errors=True)


# ---------------------------------------------------------------- for the page

def start(eid, shape=None, with_captions=None, fast=False):
    plan(eid, shape, with_captions, fast)                 # say what is wrong now, not after the click
    with LOCK:
        s = STATE.get(eid)
        if s and s['status'] == 'running':
            raise ValueError('This edit is exporting already.')
        s = STATE[eid] = dict(status='running', progress=1, stage='Starting', file=None, error=None, started=time.time(), stop=threading.Event(), fast=bool(fast))

    def said_(pct, what):
        s['progress'], s['stage'] = round(max(s['progress'], pct), 1), what

    def work():
        try:
            f = run(eid, shape, with_captions, fast, said_=said_, stop=s['stop'])
            s.update(status='done', progress=100, stage='Done', file=os.path.basename(f), took=round(time.time() - s['started'], 1))
        except InterruptedError:
            s.update(status='stopped', stage='Stopped')
        except Exception as x:
            log('export:', x)
            s.update(status='error', error=str(x) if isinstance(x, ValueError) else f'The export failed. {x}'[:400])
    threading.Thread(target=work, name='export', daemon=True).start()
    return state(eid)


def state(eid):
    footage.folder(eid)
    s = STATE.get(eid)
    if not s:
        return dict(status='idle')
    out = {k: v for k, v in s.items() if k != 'stop'}
    if s.get('file'):
        out['url'] = f'/export/{eid}/{s["file"]}'
    return out


def stop(eid):
    s = STATE.get(eid)
    if s and s['status'] == 'running':
        s['stop'].set()
    return state(eid)


def file(eid, name):
    """The path of a finished export (only files in that edit's exports folder)."""
    d = os.path.join(footage.folder(eid), 'exports')
    f = os.path.join(d, os.path.basename(name))
    if not name.endswith('.mp4') or not os.path.isfile(f):
        raise ValueError('That export is not here any more.')
    return f


def reveal(eid, name):
    """Show a finished export in Finder / Explorer / the file manager."""
    f = file(eid, name)
    if sys.platform == 'darwin':
        cmd = ['open', '-R', f]
    elif os.name == 'nt':
        cmd = ['explorer', '/select,', f]
    else:
        cmd = ['xdg-open', os.path.dirname(f)]
    try:
        subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True
    except OSError:
        return False
