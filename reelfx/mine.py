"""Your changes to what a template added: its big words and its sounds, moved, changed or taken out on the app's timeline.

<work>/mine.json: {"words": [{"at", "was", "t0", "t1", "text", "gone"}], "sounds": [{"at", "was", "t0", "gone"}]}, in seconds of the source
video (from where the edit's part starts). "at" and "was" say which one: where the template put it and what it read. The template's own
plan stays as it is, so taking a change back gives you exactly what was there. A change whose word or sound is not in the edit any more
(another hero word, a cut) does nothing."""
import json, os, re

SPOKEN = ('heroes', 'keys', 'red')                         # plans that list the times of words lit up in the captions
SKIP = ('captions', 'blocks', 'beats_raw')
VOICE = re.compile(r'/(cam|voice|src|cutout)\.')


def norm(w):
    return re.sub(r"[^\w\u0900-\u0dff']", '', str(w)).upper()


def num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def text_of(x):
    """The words of one thing in a plan, or ''."""
    if isinstance(x.get('lines'), list):
        return ' '.join(map(str, x['lines']))
    if isinstance(x.get('hero'), dict):
        return str(x['hero'].get('text') or '')
    return str(x.get('text') or x.get('word') or '')


def _set_text(x, new):
    if text_of(x).isupper():
        new = new.upper()
    if isinstance(x.get('lines'), list):
        ws = new.split(); n = -(-len(ws) // 3)             # at most three lines
        x['lines'] = [' '.join(ws[i:i + n]) for i in range(0, len(ws), n)]
    elif isinstance(x.get('hero'), dict):
        x['hero']['text'] = new
    else:
        x['text' if x.get('text') else 'word'] = new


def to_source(segs, start=0.0):
    """-> f(t, end=False): a moment of the edit in the source video. At a cut, an end belongs to the part before it, a start to the one after."""
    def src(t, end=False):
        for a, b, o in segs if end else reversed(segs):
            if (t <= o + b - a + 1e-6) if end else (t >= o - 1e-6):
                return round(start + min(max(a + t - o, a), b), 3)
        return round(start + (segs[-1][1] if end else segs[0][0]), 3)
    return src


def save(work, changes, off=0.0):
    """Write the changes for the next build of `work` (none: takes the file away). off: where the edit's part starts in the video."""
    f, out = os.path.join(work, 'mine.json'), {}
    for k in ('words', 'sounds'):
        for e in (changes or {}).get(k) or []:
            c = dict(at=float(e['at']) - off, was=str(e['was'])[:200])
            for t in ('t0', 't1'):
                if num(e.get(t)):
                    c[t] = max(float(e[t]) - off, 0.0)
            if e.get('text'):
                c['text'] = re.sub(r'\s+', ' ', str(e['text'])).strip()[:60]
            if e.get('gone'):
                c['gone'] = True
            out.setdefault(k, []).append(c)
    if out:
        os.makedirs(work, exist_ok=True)
        with open(f, 'w', encoding='utf-8') as fh:
            json.dump(out, fh, indent=1, ensure_ascii=False)
    elif os.path.exists(f):
        os.remove(f)


def _load(work, kind):
    try:
        with open(os.path.join(work, 'mine.json'), encoding='utf-8') as f:
            got = json.load(f).get(kind) or []
    except (OSError, ValueError):
        got = []
    with open(os.path.join(work, 'build', 'timeline.json'), encoding='utf-8') as f:
        tl = json.load(f)
    return got, tl, tl.get('segments') or [[0, tl['duration'], 0]]


def _find(edits, at, was):
    near = [e for e in edits if abs(e['at'] - at) < 0.12 and norm(e['was']) == norm(was)]
    return min(near, key=lambda e: abs(e['at'] - at)) if near else None


def words(P, work):
    """The template's plan with your changes to its words. What belongs to a word (the frame that steps back for it, its underline, its
    camera push) goes with it."""
    from .prep import to_cut
    edits, tl, segs = _load(work, 'words')
    dur, src, ws = tl['duration'], to_source(segs), tl.get('words') or []
    for key, v in list(P.items()):
        if key == 'colors' and isinstance(v, dict):        # Phonk: the caption words with a colour of their own
            for w in ws:
                e = _find(edits, src(w['t0']), w['w'])
                if e and e.get('gone'):
                    for c in [c for c in v if norm(c) == norm(w['w'])]:
                        del v[c]
        if key in SKIP or not isinstance(v, list):
            continue
        for x in list(v):
            if key in SPOKEN and num(x):
                w = next((w for w in ws if abs(w['t0'] - x) < 0.06), None)
                e = w and _find(edits, src(w['t0']), w['w'])
                if e and e.get('gone'):
                    v.remove(x)
            elif isinstance(x, dict) and num(x.get('t0')) and num(x.get('t1')) and text_of(x):
                x['_at'], x['_end'], x['_was'] = x['t0'], x['t1'], text_of(x)
                e = _find(edits, src(x['t0']), text_of(x))
                if e:
                    _change(P, key, x, e, lambda t: to_cut(t, segs, dur), dur)
    return P


def _change(P, key, x, e, cut, dur):
    v, a, z = P[key], x['t0'], x['t1']
    na = cut(e['t0']) if 't0' in e else a
    nz = cut(e['t1']) if 't1' in e else z + na - a
    if z > dur and nz >= dur - 0.1:                        # a closing card runs on past the last word
        nz = z
    if e.get('gone') or nz - na < 0.2:                     # (or the part it was on is cut out)
        i = v.index(x); v.remove(x)
        if key == 'beats' and v:                           # words that follow each other without a gap: the one before stays longer
            if i:
                v[i - 1]['t1'] = z
            else:
                v[0]['t0'] = a
        for k in ('poses', 'marks'):
            P[k] = [m for m in P[k] if not _goes_with(k, m, a, z, True)] if k in P else None
            if P[k] is None:
                del P[k]
        return
    if e.get('text'):
        _set_text(x, e['text'])
    if (na, nz) == (a, z):
        return
    x['t0'], x['t1'] = round(na, 3), round(nz, 3)
    if isinstance(x.get('hero'), dict):                    # Hype: the words said around the big one
        for w in [x['hero'], *(x.get('body') or [])]:
            if num(w.get('t')):
                w['t'] = round(min(w['t'] + na - a, nz - 0.1), 3)
    for k in ('poses', 'marks', 'punches', 'push'):
        for i, m in enumerate(P.get(k) or []):
            t = m.get('t0', m.get('t')) if isinstance(m, dict) else m[0] if isinstance(m, list) else m
            if k == 'poses':
                if _goes_with(k, m, a, z):
                    m['t'] = round(m['t'] + na - a, 3)
                elif abs(t - (z - 0.1)) < 0.02:
                    m['t'] = round(nz - 0.1, 3)
                elif t and na - 0.3 < t < nz:              # a move of the frame never happens under a big word
                    m['t'] = round(nz, 3)
            elif k == 'marks' and _goes_with(k, m, a, z):
                m['t0'], m['t1'] = round(min(m['t0'] + na - a, nz - 0.2), 3), round(nz, 3)
            elif k == 'push' and (abs(t - a) < 0.002 or abs(t - z) < 0.002):
                m[0] = round(na if abs(t - a) < 0.002 else nz, 3)
            elif k == 'punches' and abs(t - a) < 0.15:
                if isinstance(m, dict):
                    for tk in ('t', 't0', 't1'):
                        if num(m.get(tk)):
                            m[tk] = round(m[tk] + na - a, 3)
                else:
                    P[k][i] = round(max(m + na - a, 0), 3)
        if P.get(k):
            P[k].sort(key=lambda m: m.get('t0', m.get('t')) if isinstance(m, dict) else m[0] if isinstance(m, list) else m)
    if key != 'moments':
        v.sort(key=lambda y: y.get('t0', 0))


def _goes_with(k, m, a, z, gone=False):
    if k == 'poses':                                       # Float: the frame steps back just before the word
        return bool(m.get('hero')) and abs(m['t'] - (a - 0.12)) < 0.02
    return num(m.get('t0')) and num(m.get('t1')) and a - 0.05 <= m['t0'] < z and abs(m['t1'] - z) < 0.1      # an underline


# ---------------------------------------------------------------- sounds
def sound_blocks(page, src):
    """The sounds of a built page as the timeline shows them: one block for the same sound again and again without a break ->
    [{at, was, a, z, tags: [(tag, start, length)]}] in seconds of the edit; at in the source video."""
    from .rows import nice
    out = []
    for tag in re.findall(r'<audio\b[^>]*>', page):
        t = dict(re.findall(r'([\w-]+)="([^"]*)"', tag))
        if VOICE.search(t.get('src', '/cam.')) or t.get('id', '').startswith('over'):
            continue                                       # (the voice; your own sounds are blocks of their own)
        try:
            a, d = float(t['data-start']), float(t['data-duration'])
        except (KeyError, ValueError):
            continue
        out.append((a, d, nice(os.path.splitext(os.path.basename(t['src']))[0]), t.get('data-was'), tag))
    blocks = []
    for a, d, name, was, tag in sorted(out, key=lambda x: x[0]):
        b = next((b for b in blocks if (b['mark'] == was if was else not b['mark'] and norm(b['was']) == norm(name) and a < b['z'] - 0.01)), None)
        if b:
            b['z'] = max(b['z'], a + d); b['tags'].append((tag, a, d)); continue
        at = float(was.split('|')[0]) if was else src(a)
        blocks.append(dict(at=at, was=name, a=a, z=a + d, mark=was, tags=[(tag, a, d)]))
    return blocks


def sounds(work):
    """Your changes to the sounds, put into the page the template just built. Called for every template, right after its build."""
    from .prep import to_cut
    if not os.path.exists(os.path.join(work, 'mine.json')):
        return
    edits, tl, segs = _load(work, 'sounds')
    f = os.path.join(work, 'index.html')
    with open(f, encoding='utf-8') as fh:
        page = fh.read()
    if not edits or 'data-was=' in page:
        return
    end = max([tl['duration']] + [float(x) for x in re.findall(r'<div id="root"[^>]*data-duration="([\d.]+)"', page)])
    n = 0
    for b in sound_blocks(page, to_source(segs)):
        e = _find(edits, b['at'], b['was'])
        if not e:
            continue
        by = to_cut(e['t0'], segs, tl['duration']) - b['a'] if 't0' in e else 0
        for tag, a, d in b['tags']:
            if e.get('gone') or a + by >= end - 0.05:
                page = page.replace(tag + '</audio>', '', 1); continue
            new = re.sub(r'data-start="[^"]*"', f'data-start="{max(a + by, 0):.3f}"', tag)
            new = re.sub(r'data-duration="[^"]*"', f'data-duration="{min(d, end - max(a + by, 0)):.3f}"', new)
            new = re.sub(r'data-track-index="[^"]*"', f'data-track-index="{140 + n}"', new)      # a track of its own: it may land on another sound
            page = page.replace(tag, f'{new[:-1]} data-was="{b["at"]:.3f}|{len(b["tags"])}{b["was"]}">', 1); n += 1
    with open(f, 'w', encoding='utf-8') as fh:
        fh.write(page)
