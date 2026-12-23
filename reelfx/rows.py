"""What a finished edit does and when, for the app's timeline: cuts, words, camera moves and sounds of any template.

It reads what the template left in its work folder (build/timeline.json: the cuts; build/plan_*.json: its words and moves; index.html:
its sounds), so the rows are always the edit you see in the preview. A template that saves its plan with the usual names (t0, t1, text ...)
shows up here without any code of its own. Times are seconds of the source video, like the app's timeline."""
import glob, json, os, re

NAMES = {**{c: c.capitalize() + ' background' for c in ('green', 'ocean', 'sunset', 'violet')}, 'dive': 'Fly through', 'arc': 'Curve', 'side': 'Fly to the side', 'behind': 'Behind you', 'hero': 'Big word', 'zoomcut': 'Zoom cut', 'set': 'New set'}


def nice(s):
    s = NAMES.get(s, re.sub(r'[-_]+', ' ', re.sub(r'[-_]?\d+$', '', str(s)))).strip()
    return s[:1].upper() + s[1:]


def _norm(w):
    return re.sub(r"[^\w\u0900-\u0dff']", '', w).upper()


def _text(x):
    """The words of one thing in a plan, or ''."""
    if isinstance(x.get('lines'), list):
        return ' '.join(map(str, x['lines']))
    if isinstance(x.get('hero'), dict):
        return str(x['hero'].get('text') or '')
    if x.get('text') or x.get('word'):
        return str(x.get('text') or x['word'])
    if isinstance(x.get('words'), list) and ('shot' in x or 'move' in x):      # Halo: a line at a time
        return ' '.join(str(w.get('w', '')) for w in x['words'])
    return ''


def _plan(p, ws, dur):
    """A plan -> (words, moves) in seconds of the edit."""
    words, moves = [], []
    num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    said = lambda t: next((w for w in ws if abs(w['t0'] - t) < 0.06), None)
    for key, v in p.items():
        if key in ('captions', 'blocks'):                                  # plain captions: they run all the time
            continue
        if key == 'hook' and isinstance(v, str) and num(p.get('hook_t1')):
            words.append((0, p['hook_t1'], v))
        elif key == 'colors' and isinstance(v, dict):                      # Phonk: words with a colour of their own
            words += [(w['t0'], w['t1'], w['w']) for w in ws if _norm(w['w']) in v]
        elif key == 'end' and isinstance(v, dict) and num(v.get('at')):
            moves.append((v['at'], dur, 'Ending'))
        elif key == 'spiral' and isinstance(v, dict) and num(v.get('t0')):
            moves.append((v['t0'], v['t1'], 'Word spiral'))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                if key in ('heroes', 'keys', 'red') and num(x):
                    w = said(x)
                    if w:
                        words.append((w['t0'], max(w['t1'], w['t0'] + 0.3), w['w']))
                elif key == 'punches' and num(x):
                    moves.append((x, x + 0.5, 'Punch in'))
                elif key in ('zoom', 'push') and isinstance(x, list) and len(x) == 2 and num(x[0]):
                    if x[0] > 0.05:
                        moves.append((x[0], x[0] + 0.5, 'Zoom'))
                elif isinstance(x, dict):
                    a = next((x[k] for k in ('t0', 't') if num(x.get(k))), None)
                    if a is None:
                        continue
                    z = x['t1'] if num(x.get('t1')) else None
                    t = _text(x)
                    if t and z is not None:
                        words.append((a, z, t))
                    if key == 'walls':
                        moves.append((a, z or a + 1, 'Picture wall'))
                    elif key == 'tilts':
                        moves.append((a, a + 0.5, 'Tilt'))
                    elif key == 'punches':
                        moves.append((a, z or a + 0.5, 'Punch in'))
                    elif key == 'poses':
                        if i and not x.get('hero'):
                            moves.append((a, a + 0.8, 'Frame moves'))
                    else:
                        n = next((x[k] for k in ('scene', 'shot', 'move', 'look', 'kind', 'cam') if isinstance(x.get(k), str)), None)
                        if n:
                            nxt = next((y.get('t0', y.get('t')) for y in v[i + 1:] if isinstance(y, dict)), dur)
                            moves.append((a, z if z is not None else nxt, nice(n)))
                        elif key in ('chapters', 'scenes'):
                            moves.append((a, z or a + 0.6, 'New scene'))
    return words, moves


def _tidy(xs, dur):
    """In order, inside the video, without the same thing twice at the same time."""
    out = []
    for a, z, n in sorted(xs, key=lambda x: (x[0], x[1] - x[0])):
        a, z, n = max(a, 0), min(z, dur), re.sub(r'\s+', ' ', str(n)).strip()
        if not n or z - a < 0.02:
            continue
        if any(_norm(o[2]) == _norm(n) and a < o[1] - 0.01 for o in out[-6:]):
            continue
        out.append([a, z, n])
    return out


def _sounds(page):
    out = []
    for tag in re.findall(r'<audio\b[^>]*>', page):
        at = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        if re.search(r'/(cam|voice|src|cutout)\.', at.get('src', '/cam.')) or at.get('id', '').startswith('over'):
            continue                                                       # (the voice; your own sounds are blocks of their own)
        try:
            a, d = float(at['data-start']), float(at['data-duration'])
        except (KeyError, ValueError):
            continue
        out.append((a, a + d, nice(os.path.splitext(os.path.basename(at['src']))[0])))
    return out


def read(work, start=0.0, length=None):
    """-> {cuts, words, moves, sounds}: lists of [from, to, name] (cuts: [from, to]). `start`: where the edit's part begins in the whole
    video, `length`: how long the whole video is."""
    with open(f'{work}/build/timeline.json', encoding='utf-8') as f:
        tl = json.load(f)
    segs, dur = tl.get('segments') or [[0, tl['duration'], 0]], tl['duration']

    def src(t, end=False):
        """A moment of the edit in the source video. At a cut, an end belongs to the part before it and a start to the part after."""
        for a, b, o in segs if end else reversed(segs):
            if (t <= o + b - a + 1e-6) if end else (t >= o - 1e-6):
                return round(start + min(max(a + t - o, a), b), 3)
        return round(start + (segs[-1][1] if end else segs[0][0]), 3)

    words, moves = [], []
    for f in sorted(glob.glob(os.path.join(glob.escape(work), 'build', 'plan_*.json'))):
        with open(f, encoding='utf-8') as fh:
            w, m = _plan(json.load(fh), tl.get('words') or [], dur)
        words += w; moves += m
    with open(f'{work}/index.html', encoding='utf-8') as f:
        sounds = _sounds(f.read())
    there = lambda xs: [[src(a), max(src(z, True), src(a) + 0.02), n] for a, z, n in _tidy(xs, dur)]
    cuts, at = [], 0.0
    for a, b, _ in segs:
        if start + a - at > 0.04:
            cuts.append([round(at, 3), round(start + a, 3)])
        at = start + b
    if length and length - at > 0.04:
        cuts.append([round(at, 3), round(length, 3)])
    return dict(cuts=cuts, words=there(words), moves=there(moves), sounds=there(sounds),
                map=[[round(start + a, 3), round(start + b, 3), o] for a, b, o in segs])
