"""FOOTAGE: the clips behind "Cut into a story" in the app: each one copied, made light (proxy), listened to and looked at.

An edit is a folder in ~/.reelfx/edits/<id>/ with edit.json and one folder per clip:
  clips/<id>/source.mov   your file, copied as it is (the one you dropped is never touched or renamed)
             proxy.mp4    a light copy every browser can play and jump around in
             poster.jpg, strip.jpg (12 frames side by side, for looking through a clip by moving over it)
             film.jpg, wave.json   frames (10 in a row) and loudness (25 a second) for the timeline
             words_src.json, marks.json   what is said, and the parts worth knowing: best line, repeats, long pauses
             words_fix.json   words you corrected in the captions ({word number: text})
edit.json also holds the timeline, a short list of pieces (seconds of the clip's own time):
  main   [{id, clip, in, out}]        "Your video": one after the other, no gaps
  over   [{id, clip, in, out, at}]    "B-roll": covers the video from second `at`, silent unless mute is false
  shape  9:16 | 4:5 | 1:1 | 16:9, or none (the first clip's)    captions  false when turned off (export.py draws them)
  cap    {y, size}: captions moved or resized on the video      a piece may have pos [x, y] (0-1) and zoom: reframed on the video
One clip at a time is prepared in the background; the page reads edit.json as it fills in."""
import json, math, os, queue, re, shutil, subprocess, threading, time, uuid
from . import brain
from .util import probe, log

EDITS = os.path.expanduser(os.environ.get('REELFX_EDITS') or '~/.reelfx/edits')
VIDEO = ('.mp4', '.mov', '.m4v', '.webm', '.mkv', '.avi')
PICTURE = ('.jpg', '.jpeg', '.png', '.webp')
MOST = 40                                                 # clips in one edit
FRAMES = 12
LOCK = threading.RLock()
QUEUE, EARS, WAITING = queue.Queue(), queue.Queue(), set()      # pictures, then listening (each in its own thread)
NOW = lambda: round(time.time(), 1)


def folder(eid, cid=None):
    for x in (eid, cid):
        if x is not None and not re.fullmatch(r'[0-9a-f]{12}', str(x)):
            raise ValueError('no such edit')
    return os.path.join(EDITS, eid, *(['clips', cid] if cid else []))


def load(eid):
    try:
        return json.load(open(os.path.join(folder(eid), 'edit.json'), encoding='utf-8'))
    except (OSError, TypeError):                           # TypeError: no edit id at all
        raise ValueError('That edit is not on this computer any more.')


def save(e):
    f = os.path.join(folder(e['id']), 'edit.json')
    with open(f + '.part', 'w', encoding='utf-8') as fh:
        json.dump(e, fh, ensure_ascii=False, indent=1)
    os.replace(f + '.part', f)


def clip_of(e, cid):
    c = next((c for c in e['clips'] if c['id'] == cid), None)
    if not c:
        raise ValueError('That clip is not in this edit.')
    return c


def change(eid, cid, **kw):
    """Update one clip. A name you typed yourself is never replaced."""
    with LOCK:
        e = load(eid)
        c = next((c for c in e['clips'] if c['id'] == cid), None)
        if c:
            if 'name' in kw and c.get('named') == 'you' and kw.get('named') != 'you':
                kw.pop('name'); kw.pop('named', None)
            c.update(kw); save(e)
        return c


# ---------------------------------------------------------------- what the page does

def new():
    e = dict(id=uuid.uuid4().hex[:12], name='Untitled', created=NOW(), clips=[], timeline=dict(main=[], over=[]))
    os.makedirs(os.path.join(folder(e['id']), 'clips'))
    save(e)
    return e


def edits():
    out = []
    for eid in os.listdir(EDITS) if os.path.isdir(EDITS) else []:
        try:
            e = load(eid)
        except ValueError:
            continue
        cs = [c for c in e['clips'] if not c.get('removed')]
        if cs:
            out.append(dict(id=eid, name=e['name'], created=e['created'], clips=len(cs), cover=next((c['id'] for c in cs if c.get('poster')), None)))
    return sorted(out, key=lambda e: -e['created'])


def opened(eid):
    """The edit for the page. Picks up clips a closed app left half prepared, and clears ones removed more than a day ago."""
    with LOCK:
        e = load(eid)
        old = [c for c in e['clips'] if c.get('removed') and NOW() - c['removed'] > 86400]
        if old:
            e['clips'] = [c for c in e['clips'] if c not in old]; save(e)
            for c in old:
                shutil.rmtree(folder(eid, c['id']), ignore_errors=True)
        for c in e['clips']:
            if c['state'] in ('waiting', 'preparing', 'listening') and not c.get('removed'):
                prepare_soon(eid, c['id'])
            elif c.get('playable') and 'film' not in c and not c.get('removed'):      # added before there was a timeline
                prepare_soon(eid, c['id'])
    return dict(e, timeline=clean(e, e.get('timeline')), clips=[dict(c, marks=marks(eid, c['id'])) for c in e['clips'] if not c.get('removed')])


SHAPES = ('9:16', '4:5', '1:1', '16:9')
SHORTEST, PICTURE_MAX, PIECES = 0.1, 600, 600


def clean(e, tl):
    """A timeline that can be played: only clips that are here, and only seconds they have."""
    here = {c['id']: c for c in e['clips'] if not c.get('removed')}
    tl = tl if isinstance(tl, dict) else {}
    seen = set()

    def num(v):
        try:
            v = float(v)
        except ValueError:
            v = math.nan
        if not math.isfinite(v):
            raise ValueError('That timeline has a time that is not a number.')
        return v

    def row(name):
        out = []
        for p in (tl.get(name) or [])[:PIECES]:
            c = here.get(p.get('clip'))
            if not c:
                continue
            end = c['dur'] if c['kind'] == 'video' else PICTURE_MAX
            a, b = max(0.0, num(p['in'])), min(end, num(p['out']))
            if b - a < SHORTEST:
                continue
            i = str(p.get('id') or '')
            i = i if re.fullmatch(r'[0-9a-f]{12}', i) and i not in seen else uuid.uuid4().hex[:12]
            seen.add(i)
            q = dict(id=i, clip=c['id'], **{'in': round(a, 3), 'out': round(b, 3)})
            if name == 'over':
                q['at'] = round(max(0.0, num(p.get('at') or 0)), 3)
            if isinstance(p.get('mute'), bool):
                q['mute'] = p['mute']
            if p.get('fit') == 'whole':
                q['fit'] = 'whole'
            try:                                           # reframed on the video: which part stays in the frame, and how close
                z = min(4.0, max(1.0, float(p.get('zoom', 1))))
                x, y = (min(1.0, max(0.0, float(v))) for v in (p.get('pos') or (0.5, 0.5))[:2])
            except (TypeError, ValueError):
                z, x, y = 1.0, 0.5, 0.5
            if z > 1.001:
                q['zoom'] = round(z, 3)
            if abs(x - 0.5) > 1e-3 or abs(y - 0.5) > 1e-3:
                q['pos'] = [round(x, 4), round(y, 4)]
            out.append(q)
        return out
    out = dict(main=row('main'), over=sorted(row('over'), key=lambda p: p['at']), shape=tl.get('shape') if tl.get('shape') in SHAPES else None)
    if tl.get('captions') is False:                        # captions are on unless you turned them off
        out['captions'] = False
    cap = tl.get('cap') if isinstance(tl.get('cap'), dict) else {}
    try:                                                   # moved or resized on the video: y = where their bottom edge sits (0-1)
        c = {k: round(min(hi, max(lo, float(cap[k]))), 4) for k, lo, hi in (('y', 0.1, 0.97), ('size', 0.6, 1.8)) if k in cap}
    except (TypeError, ValueError):
        c = {}
    if c:
        out['cap'] = c
    return out


def arrange(eid, tl):
    """Save the timeline."""
    with LOCK:
        e = load(eid)
        if not isinstance(tl, dict):                       # never wipe a saved one by accident
            raise ValueError('That timeline is not complete.')
        try:
            e['timeline'] = clean(e, tl)
        except (TypeError, KeyError, AttributeError):
            raise ValueError('That timeline is not complete.')
        save(e)
        return e['timeline']


def rename(eid, name, cid=None):
    name = re.sub(r'\s+', ' ', str(name or '')).strip()[:80]
    if not name:
        raise ValueError('Type a name first.')
    if cid:
        with LOCK:
            clip_of(load(eid), cid)
            change(eid, cid, name=name, named='you')
    else:
        with LOCK:
            e = load(eid); e['name'] = name; save(e)


def remove(eid, cid, back=False):
    """Take a clip out of the edit (back=True: undo). Its copy stays for a day; your own file is never touched."""
    with LOCK:
        e = load(eid); c = clip_of(e, cid)
        if back:
            c.pop('removed', None)
        else:
            c['removed'] = NOW()
        save(e)


def add(eid, filename, read, size):
    """One dropped file -> a clip. read(n) gives its bytes, size of them."""
    ext = os.path.splitext(filename)[1].lower()
    kind = 'video' if ext in VIDEO else 'picture' if ext in PICTURE else None
    if not kind:
        raise ValueError(f'{filename}: add videos (MP4, MOV, WebM) or pictures (JPG, PNG, WebP).')
    with LOCK:
        if sum(not c.get('removed') for c in load(eid)['clips']) >= MOST:
            raise ValueError(f'That is the most clips one edit can hold ({MOST}).')
    if size > shutil.disk_usage(EDITS).free - 2e9:
        raise ValueError(f'{filename}: not enough free space on this computer.')
    cid = uuid.uuid4().hex[:12]; d = folder(eid, cid); os.makedirs(d)
    src = os.path.join(d, 'source' + ext)
    try:
        with open(src, 'wb') as f:
            while size > 0 and (b := read(min(1 << 20, size))):
                f.write(b); size -= len(b)
        if size > 0:
            raise ValueError(f'{filename}: the upload was cut off. Try again.')
        try:
            i = probe(src)
        except Exception:
            raise ValueError(f'{filename} is not a {kind} reelfx can read.')
        c = dict(id=cid, kind=kind, file='source' + ext, original=filename, name=tidy(filename), named='file', state='waiting', added=NOW(),
                 w=i['w'], h=i['h'], dur=round(i['dur'], 2) if kind == 'video' else 0, audio=i['audio'] if kind == 'video' else False)
        with LOCK:
            e = load(eid); e['clips'].append(c); save(e)
    except BaseException:
        shutil.rmtree(d, ignore_errors=True)
        raise
    prepare_soon(eid, cid)
    return dict(c, marks=[])


# ---------------------------------------------------------------- names

def tidy(filename):
    """A file name as words: 'Screen Recording 2026-12-12 at 12.14.mov' -> 'Screen Recording', 'IMG_4821.MOV' -> 'IMG 4821'."""
    s = re.sub(r'[_]+', ' ', os.path.splitext(filename)[0])
    t = re.sub(r'\s*(at\s+)?\b\d{4}-\d\d-\d\d\b.*$', '', s)
    s = t if len(t.strip()) > 2 else s
    return re.sub(r'\s+', ' ', s).strip()[:60] or 'Clip'


def spoken_name(words):
    """The first words said, as far as they fit: 'In 4 days, some people’s lives…'"""
    out = ''
    ws = [w['w'].strip() for w in words if brain._norm(w['w']) not in brain.FILLERS]
    for k, w in enumerate(ws):
        if len(out) + len(w) > 38:
            return out.rstrip(' ,.;:-') + '…'
        out = (out + ' ' + w).strip()
        if w[-1:] in '.?!' and len(out) > 14:
            return out.rstrip('.')
    return out.rstrip(' ,.;:-')


# ---------------------------------------------------------------- what is said, with your fixes

def fixes(eid, cid):
    """Words you corrected in a clip: {word number: text}; '' takes a word out of the captions. Kept apart, so the heard words stay."""
    try:
        return json.load(open(os.path.join(folder(eid, cid), 'words_fix.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return {}


def words(eid, cid, captions=False):
    """What is said in a clip ([{w, t0, t1, i}], i = word number), with your fixes. captions: also leave out the words you took out."""
    try:
        raw = json.load(open(os.path.join(folder(eid, cid), 'words_src.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return []
    fx, out = fixes(eid, cid), []
    for i, w in enumerate(raw):
        t = fx.get(str(i))
        if t == '' and captions:
            continue
        out.append(dict(w, i=i, **({'w': t} if t else {})))
    return out


def fix_word(eid, cid, i, text):
    """Correct one word (text '' takes it out of the captions; its own text again undoes the fix). -> the text it had before."""
    text = re.sub(r'\s+', ' ', str(text if text is not None else '')).strip()[:60]
    with LOCK:
        clip_of(load(eid), cid)
        raw = words(eid, cid)
        if not isinstance(i, int) or not 0 <= i < len(raw):
            raise ValueError('That word is not in the clip any more.')
        heard = json.load(open(os.path.join(folder(eid, cid), 'words_src.json'), encoding='utf-8'))[i]['w'].strip()
        fx = fixes(eid, cid)
        old = fx.get(str(i), heard)
        if text == heard:
            fx.pop(str(i), None)
        else:
            fx[str(i)] = text
        f = os.path.join(folder(eid, cid), 'words_fix.json')
        with open(f + '.part', 'w', encoding='utf-8') as fh:
            json.dump(fx, fh, ensure_ascii=False)
        os.replace(f + '.part', f)
        return dict(old=old, text=text, heard=heard)


# ---------------------------------------------------------------- getting a clip ready

def marks(eid, cid):
    try:
        return json.load(open(os.path.join(folder(eid, cid), 'marks.json'), encoding='utf-8'))
    except (OSError, ValueError):
        return []


def find_marks(words):
    """The parts worth knowing: [{type: best | retake | pause, t0, t1, text}] in the clip's own seconds."""
    out, kept = [], words
    if words:
        kept, cuts = brain.smart_cut(words)
        for c in cuts:
            if not c['why'].startswith('retake'):
                continue
            if out and c['t0'] - out[-1]['t1'] < 0.3:      # said three times: one repeat, not two
                out[-1]['t1'] = c['t1']
            else:
                out.append(dict(type='retake', t0=c['t0'], t1=c['t1']))
        for m in out:
            m['text'] = '“' + ' '.join(w['w'].strip() for w in words if m['t0'] <= w['t0'] < m['t1']) + '” is said again right after'
    lines = [s for s in brain.sentences(kept, most=8) if 4 <= len(s) <= 24]
    if lines:
        best = max(lines, key=lambda s: brain.hook_score(s)[0])
        if brain.hook_score(best)[0] >= 4:
            out.append(dict(type='best', t0=best[0]['t0'], t1=best[-1]['t1'], text=' '.join(w['w'].strip() for w in best)))
    out += [dict(type='pause', t0=a['t1'], t1=b['t0'], text=f'{b["t0"] - a["t1"]:.1f} s of silence') for a, b in zip(words, words[1:]) if b['t0'] - a['t1'] > 1.2]
    return sorted(out, key=lambda m: m['t0'])


def ff(*args):
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *map(str, args)], check=True, capture_output=True)


def pictures(d, c, src):
    """poster.jpg, and for a video the light copy and the strip of frames."""
    even = lambda v: max(int(v) // 2 * 2, 2)
    s = min(1.0, 960 / max(c['w'], c['h'])); W, H = even(c['w'] * s), even(c['h'] * s)
    ff(*(['-ss', f'{min(c["dur"] * 0.1, 2):.2f}'] if c['kind'] == 'video' else []), '-i', src, '-frames:v', 1, '-vf', f'scale={W}:{H}', '-q:v', 4, '-update', 1, f'{d}/poster.jpg')
    yield dict(poster=True)
    if c['kind'] == 'video':
        ff('-i', src, '-map', '0:v:0', '-map', '0:a:0?', '-vf', f'scale={W}:{H},fps=30', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', 25, '-g', 15,
           '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-ac', 2, '-b:a', '128k', '-movflags', '+faststart', f'{d}/proxy.part.mp4')
        os.replace(f'{d}/proxy.part.mp4', f'{d}/proxy.mp4')
        dur = probe(f'{d}/proxy.mp4')['dur']
        ff('-i', f'{d}/proxy.mp4', '-frames:v', 1, '-vf', f'fps={FRAMES / max(dur, 0.1):.5f},scale=-2:220,tpad=stop_mode=clone:stop={FRAMES},tile={FRAMES}x1', '-q:v', 5, '-update', 1, f'{d}/strip.jpg')
        yield dict(strip=True, playable=True)


def film(d, c):
    """What the timeline draws: film.jpg (a frame a second, 120 at most, 10 in a row) and wave.json (0-100, 25 a second)."""
    import numpy as np
    dur = max(probe(f'{d}/proxy.mp4')['dur'], 0.1)
    n = min(120, max(1, math.ceil(dur)))
    ff('-i', f'{d}/proxy.mp4', '-an', '-frames:v', 1, '-vf', f'fps={n / dur:.5f},scale=-2:120,tpad=stop_mode=clone:stop=10,tile=10x{math.ceil(n / 10)}', '-q:v', 5, '-update', 1, f'{d}/film.jpg')
    wave = []
    if c['audio']:
        raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', f'{d}/proxy.mp4', '-vn', '-ac', '1', '-ar', '8000', '-f', 's16le', '-'], capture_output=True, check=True).stdout
        a = np.abs(np.frombuffer(raw[:len(raw) // 2 * 2], np.int16).astype(np.float32)) / 32768
        a = a[:len(a) // 320 * 320].reshape(-1, 320).max(axis=1) if len(a) >= 320 else a[:0]
        wave = [int(v) for v in np.minimum(a ** 0.6 * 100, 100)]
    with open(f'{d}/wave.json', 'w') as f:
        json.dump(wave, f, separators=(',', ':'))
    return n


def draw_film(eid, cid, d, c):
    try:
        n = film(d, c)
    except Exception as x:                                 # the timeline shows the cover picture instead
        log('footage:', x); n = 0
    change(eid, cid, film=n)


def listen(d, c):
    """What is said in the clip -> words ([] for silence, music or noise)."""
    from . import prep
    if not c['audio']:
        return []
    ff('-i', f'{d}/proxy.mp4', '-vn', '-ac', 1, '-ar', 16000, f'{d}/level.wav')
    db = sorted(prep.loudness(f'{d}/level.wav')); os.remove(f'{d}/level.wav')
    if not db or db[int(len(db) * 0.95)] < -50:            # nothing to hear: whisper would make words up
        return []
    ws = prep.transcribe(f'{d}/proxy.mp4', d)
    said = [w for w in ws if re.search(r'\w', w['w'])]
    return ws if len(said) >= 3 and len({brain._norm(w['w']) for w in said}) > 1 else []


def prepare_soon(eid, cid):
    with LOCK:
        if (eid, cid) in WAITING:
            return
        WAITING.add((eid, cid)); QUEUE.put((eid, cid))
        if not any(t.name == 'footage' for t in threading.enumerate()):
            threading.Thread(target=work, name='footage', daemon=True).start()


def work():
    while True:
        eid, cid = QUEUE.get()
        try:
            if prepare(eid, cid):                          # pictures done: listening runs beside the next clip's pictures
                EARS.put((eid, cid))
                if not any(t.name == 'ears' for t in threading.enumerate()):
                    threading.Thread(target=hear, name='ears', daemon=True).start()
                continue
        except Exception as x:                             # the edit or the clip went away: nothing to tell anyone
            log('footage:', x)
        with LOCK:
            WAITING.discard((eid, cid))


def hear():
    while True:
        eid, cid = EARS.get()
        try:
            listened(eid, cid)
        except Exception as x:
            log('footage:', x)
        finally:
            with LOCK:
                WAITING.discard((eid, cid))


def prepare(eid, cid):
    c, d = clip_of(load(eid), cid), folder(eid, cid)
    if c.get('removed'):
        return
    if c['state'] == 'ready':                              # only its pictures for the timeline are missing
        return draw_film(eid, cid, d, c)
    change(eid, cid, state='preparing')
    try:
        for done in pictures(d, c, os.path.join(d, c['file'])):
            change(eid, cid, **done)
    except subprocess.CalledProcessError as x:
        log('footage:', (x.stderr or b'').decode(errors='replace')[-300:])
        return change(eid, cid, state='error', error='reelfx could not read this file.')
    if c['kind'] == 'picture':
        return change(eid, cid, state='ready')
    draw_film(eid, cid, d, c)
    change(eid, cid, state='listening')
    return True


def listened(eid, cid):
    c, d = clip_of(load(eid), cid), folder(eid, cid)
    if c.get('removed'):
        return
    try:
        ws = listen(d, c)
    except (SystemExit, Exception) as x:                   # no speech program, or it failed: the clip still works, without words
        log('footage:', x)
        return change(eid, cid, state='ready', speech=None, note=str(x).replace('reelfx: ', '', 1).capitalize() if 'speech model' in str(x) else
                      'Could not listen to this clip. Run "reelfx doctor" in a terminal to see why.')
    with open(f'{d}/marks.json', 'w', encoding='utf-8') as f:
        json.dump(find_marks(ws), f, ensure_ascii=False)
    kw = dict(state='ready', speech=bool(ws), text=' '.join(w['w'].strip() for w in ws)[:4000])
    if ws:
        n = spoken_name(ws) or c['name']
        kw.update(name=n[:1].upper() + n[1:], named='speech')
    change(eid, cid, **kw)
