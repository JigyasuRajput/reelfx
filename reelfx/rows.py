"""What a finished edit does and when, for the app's timeline: cuts, words, camera moves and sounds of any template.

It reads what the template left in its work folder (build/timeline.json: the cuts; build/plan_*.json: its words and moves; index.html:
its sounds), so the rows are always the edit you see in the preview. A template that saves its plan with the usual names (t0, t1, text ...)
shows up here without any code of its own. Times are seconds of the source video, like the app's timeline."""
import glob, json, os, re
from .mine import norm as _norm, num, text_of, to_source, sound_blocks, words as with_mine

NAMES = {**{c: c.capitalize() + ' background' for c in ('green', 'ocean', 'sunset', 'violet')}, 'dive': 'Fly through', 'arc': 'Curve', 'side': 'Fly to the side', 'behind': 'Behind you', 'hero': 'Big word', 'zoomcut': 'Zoom cut', 'set': 'New set'}


def nice(s):
    s = NAMES.get(s, re.sub(r'[-_]+', ' ', re.sub(r'[-_]?\d+$', '', str(s)))).strip()
    return s[:1].upper() + s[1:]


def _text(x):
    """The words of one thing in a plan, or ''."""
    if isinstance(x.get('words'), list) and ('shot' in x or 'move' in x):      # Halo: a line at a time
        return ' '.join(str(w.get('w', '')) for w in x['words'])
    return text_of(x)


def _plan(p, ws, dur):
    """A plan -> (words, moves) in seconds of the edit. A word: (from, to, text, what you can do with it, its own place: from, to, text);
    what you can do: move = drag, change and take out; label = the same for a small one that may sit under a big word; word = a word of the captions; hook = the hook title; or nothing."""
    words, moves = [], []
    lit = lambda w: (w['t0'], max(w['t1'], w['t0'] + 0.3), w['w'], 'word', (w['t0'], w['t1'], w['w']))
    said = lambda t: next((w for w in ws if abs(w['t0'] - t) < 0.06), None)
    for key, v in p.items():
        if key in ('captions', 'blocks'):                                  # plain captions: they run all the time
            continue
        if key == 'hook' and isinstance(v, str) and num(p.get('hook_t1')):
            words.append((0, p['hook_t1'], v, 'hook', (0, p['hook_t1'], v)))
        elif key == 'colors' and isinstance(v, dict):                      # Phonk: words with a colour of their own
            words += [lit(w) for w in ws if _norm(w['w']) in v]
        elif key == 'end' and isinstance(v, dict) and num(v.get('at')):
            moves.append((v['at'], dur, 'Ending'))
        elif key == 'spiral' and isinstance(v, dict) and num(v.get('t0')):
            moves.append((v['t0'], v['t1'], 'Word spiral'))
        elif isinstance(v, list):
            for i, x in enumerate(v):
                if key in ('heroes', 'keys', 'red') and num(x):
                    w = said(x)
                    if w:
                        words.append(lit(w))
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
                        words.append((a, z, t, 'label' if key in ('labels', 'chips') else 'move', (x['_at'], x['_end'], x['_was'])) if '_was' in x else (a, z, t, '', (a, z, t)))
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
    for a, z, n, *more in sorted(xs, key=lambda x: (x[0], x[1] - x[0])):
        a, z, n = max(a, 0), min(z, dur), re.sub(r'\s+', ' ', str(n)).strip()
        if not n or z - a < 0.02:
            continue
        if any(_norm(o[2]) == _norm(n) and a < o[1] - 0.01 for o in out[-6:]):
            continue
        out.append([a, z, n, *more])
    return out


def read(work, start=0.0, length=None):
    """-> {cuts, words, moves, sounds}: lists of [from, to, name] (cuts: [from, to]; words and sounds also say what you can do with them
    and where the template put them, see _plan). `start`: where the edit's part begins in the whole
    video, `length`: how long the whole video is."""
    with open(f'{work}/build/timeline.json', encoding='utf-8') as f:
        tl = json.load(f)
    segs, dur = tl.get('segments') or [[0, tl['duration'], 0]], tl['duration']

    src = to_source(segs, start)
    words, moves = [], []
    for f in sorted(glob.glob(os.path.join(glob.escape(work), 'build', 'plan_*.json'))):
        with open(f, encoding='utf-8') as fh:
            w, m = _plan(with_mine(json.load(fh), work), tl.get('words') or [], dur)
        words += w; moves += m
    with open(f'{work}/index.html', encoding='utf-8') as f:
        blocks = sound_blocks(f.read(), to_source(segs))
    there = lambda xs: [[src(a), max(src(z, True), src(a) + 0.02), n, *more] for a, z, n, *more in _tidy(xs, dur)]
    words = [[a, z, n, can, [src(own[0]), src(min(own[1], dur), True), own[2]]] for a, z, n, can, own in there(words)]
    sounds = [[src(b['a']), round(src(b['a']) + max(b['z'] - b['a'], 0.05), 3), b['was'], 'move' if b['z'] - b['a'] < 8 else 'gone',
               [round(start + b['at'], 3), round(start + b['at'] + b['z'] - b['a'], 3), b['was']]] for b in blocks if b['a'] < dur]
    cuts, at = [], 0.0
    for a, b, _ in segs:
        if start + a - at > 0.04:
            cuts.append([round(at, 3), round(start + a, 3)])
        at = start + b
    if length and length - at > 0.04:
        cuts.append([round(at, 3), round(length, 3)])
    return dict(cuts=cuts, words=words, moves=there(moves), sounds=sounds,
                map=[[round(start + a, 3), round(start + b, 3), o] for a, b, o in segs])
