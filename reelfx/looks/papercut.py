"""PAPER CUT look: the video becomes a paper-craft collage.

The kit (all drawn in code, no third-party art):
  paper      craft-paper background with fibre grain (kraft / newsprint / pastel palettes)
  card       the clip printed on a cream paper card with torn edges and a soft paper shadow
  sticker    the speaker cut out with a thick white sticker border, standing on the paper
  full       the clip full frame between two torn paper bands
  scissors   a pair of scissors cuts along a dotted line, the frame splits into two paper halves that fall away
  stack      the next scene lands on top like a sheet being dropped (stop-motion)
  ransom     hero words as cut-out letters, each on its own scrap of paper (behind the head in sticker scenes)
  strips     captions typed on torn paper strips, the spoken word marked with a highlighter
  marks      hand-drawn circle / underline / arrow in marker ink, drawn on
  tape       masking-tape labels ("No. 01") for chapters
  boil       everything handmade jitters at 12 fps, like stop-motion
  sounds     scissor snips, paper rustle, letter stamps (synthesised in sfx.py)

Plan (editable, OUTPUT seconds): <work>/build/plan_papercut.json
  palette  kraft | newsprint | pastel
  beats    [{t0, t1, scene: card|sticker|full, in: cut|stack|scissors, tilt}]   (contiguous, cover 0..dur)
  words    [{text, t0, t1, place: behind|top}]     behind only works in sticker beats (falls back to top)
  marks    [{type: underline|circle|arrow, t0, t1, x, y, w, h, rot}]   x,y,w,h are fractions of the frame
  labels   [{text, t0, t1}]
  captions true/false
Edit it, then re-run without --replan. Delete it (or --replan) to regenerate."""
import html, json, math, os, random, subprocess
from ..safezone import safe_top
from .. import mine, project, sfx as SFX, brain
from ..util import log
from .common import clean, groups, letters, score, STOP

STICK = 0.86          # the sticker cutout is shown at this scale, standing on the bottom edge

PALETTES = {
    'kraft': dict(bg='#c9ad84', bg2='#b8986c', ink='#141414', accent='#d23a26', paper='#f6f0e3', tape='rgba(238,226,188,.9)',
                  marker='rgba(255,212,0,.9)', scraps=[('#f6f0e3', '#141414'), ('#141414', '#f6f0e3'), ('#d23a26', '#fff8ea'),
                                                      ('#e8d49a', '#141414'), ('#ffffff', '#d23a26'), ('#2e2a26', '#e8d49a')]),
    'newsprint': dict(bg='#e2dfd6', bg2='#cfcbc0', ink='#111111', accent='#2747d1', paper='#ffffff', tape='rgba(245,236,200,.9)',
                      marker='rgba(255,231,0,.9)', scraps=[('#ffffff', '#111'), ('#111', '#fff'), ('#2747d1', '#fff'),
                                                          ('#f3e7b5', '#111'), ('#e2dfd6', '#2747d1'), ('#ff5a36', '#111')]),
    'pastel': dict(bg='#f1cdc4', bg2='#e7b9ae', ink='#1d1d1d', accent='#1d1d1d', paper='#fffaf2', tape='rgba(255,247,214,.92)',
                   marker='rgba(140,214,255,.9)', scraps=[('#fffaf2', '#1d1d1d'), ('#1d1d1d', '#fffaf2'), ('#ffd23f', '#1d1d1d'),
                                                         ('#9ad7ff', '#1d1d1d'), ('#ffffff', '#e2483d'), ('#c9f2c7', '#1d1d1d')]),
}
FONTS = [('Anton', 400, 'normal', True), ('Montserrat', 900, 'normal', True), ('Playfair', 800, 'italic', False),
         ('JBMono', 800, 'normal', True), ('Unbounded', 800, 'normal', True)]
MARKS = {   # hand-drawn paths in a 100x100 box (pathLength=100 so they draw on with a dash)
    'underline': 'M2,62 C20,44 38,76 58,56 S86,44 98,52',
    'circle': 'M52,6 C86,5 99,32 96,54 C93,84 62,97 38,93 C10,88 2,62 5,40 C9,16 34,5 62,10',
    'arrow': 'M6,88 C26,80 58,58 86,16 M68,14 L88,13 L85,34',
}


# ---------------------------------------------------------------- props: paper cut-out puppets drawn in code

def zombie_svg(v=0):
    """A waist-up paper-cut zombie facing right with both arms reaching forward. Parts are separate groups
    (.arms, .head) so they can wobble like a stop-motion puppet. v picks a colour variant."""
    skin, skin2, shirt, shirt2, hair = [('#9cc47a', '#7aa25c', '#6b5a92', '#544673', '#2a2622'),
                                        ('#a9c98a', '#86a86a', '#8a4b3c', '#6c392d', '#3a2f26'),
                                        ('#8fb8a0', '#6f9a83', '#3f5f7f', '#2f4a63', '#1f1d1b')][v % 3]
    return f"""<svg viewBox="0 0 500 540" width="100%" height="100%" style="overflow:visible">
<g class="body">
  <path d="M70,300 C110,286 250,282 300,298 L322,540 L48,540 Z" fill="{shirt}"/>
  <path d="M48,540 L62,512 L80,536 L101,505 L118,538 L140,510 L158,540 Z" fill="{shirt2}"/>
  <path d="M120,330 L150,372 L132,392 Z M238,360 L262,410 L240,420 Z M90,430 L120,452 L96,470 Z" fill="{shirt2}"/>
  <path d="M168,300 L192,346 L214,300 Z" fill="#e9e2d0"/>
  <rect x="160" y="256" width="62" height="52" rx="8" fill="{skin2}"/>
</g>
<g class="arms" style="transform-origin:270px 330px">
  <path d="M230,352 L410,366 L412,400 L232,396 Z" fill="{shirt2}"/>
  <path d="M404,364 C430,356 452,360 458,372 L470,370 L466,382 L474,386 L462,394 L468,402 L452,404 C440,410 420,410 406,402 Z" fill="{skin2}"/>
  <path d="M250,318 L420,322 L424,356 L252,360 Z" fill="{shirt}"/>
  <path d="M414,320 C442,312 462,316 468,328 L482,326 L478,338 L488,342 L474,350 L480,358 L462,360 C450,366 430,366 416,358 Z" fill="{skin}"/>
  <path d="M300,326 L316,340 L304,352 Z M360,330 L372,346 L356,350 Z" fill="{shirt2}"/>
</g>
<g class="head" style="transform-origin:192px 260px">
  <path d="M118,120 C112,70 160,38 206,42 C258,46 284,86 280,134 C278,178 270,222 240,250 C214,272 166,274 140,252 C118,232 120,170 118,120 Z" fill="{skin}"/>
  <path d="M232,72 C262,92 276,130 268,176 C262,214 248,240 230,254 C252,214 258,150 232,72 Z" fill="{skin2}"/>
  <path d="M116,104 L124,58 L140,80 L150,34 L168,64 L184,28 L198,60 L218,30 L226,62 L250,40 L252,74 L276,66 L268,100 C230,78 170,76 116,104 Z" fill="{hair}"/>
  <path d="M150,132 L188,142 M216,140 L256,128" stroke="{hair}" stroke-width="9" stroke-linecap="round"/>
  <circle cx="172" cy="166" r="22" fill="#f4f0e2"/><circle cx="176" cy="170" r="7" fill="#1b1b1b"/>
  <circle cx="236" cy="162" r="27" fill="#f6e98a"/><circle cx="236" cy="162" r="27" fill="none" stroke="#c9402f" stroke-width="5"/><circle cx="242" cy="166" r="6" fill="#1b1b1b"/>
  <path d="M158,214 C180,204 222,204 246,210 L238,240 C216,248 184,248 164,238 Z" fill="#2a1414"/>
  <path d="M176,210 L182,226 L190,209 Z M206,208 L211,224 L218,208 Z M222,238 L228,226 L233,238 Z" fill="#f4f0e2"/>
  <path d="M128,196 L160,186 M134,184 L140,200 M146,180 L152,196" stroke="#3a2a22" stroke-width="4" stroke-linecap="round"/>
  <path d="M262,104 C266,112 262,120 256,122" stroke="{skin2}" stroke-width="6" fill="none" stroke-linecap="round"/>
</g>
</svg>"""


PROPS = {'zombie': zombie_svg}
PROP_WORDS = {'zombie': {'zombie', 'zombies', 'undead', 'walker', 'walkers'}}   # words that call a prop in


# ---------------------------------------------------------------- geometry (shared by the planner and the builder)

def layout(W, H):
    port = H > W
    if port:
        card = dict(x=W * 0.08, y=H * 0.085, w=W * 0.84, h=H * 0.56)
    else:
        card = dict(x=W * 0.22, y=H * 0.07, w=W * 0.56, h=H * 0.72)
    return dict(port=port, k=W / 1080 if port else H / 1080, card=card, cap_y=H * (0.705 if port else 0.86))


def word_box(text, place, L, W, H, head_top=None):
    """-> (font size, top y) of a ransom word."""
    n = max(len(text), 1)
    if place == 'behind':
        fs = min(H * (0.12 if L['port'] else 0.19), W * 0.88 / (n * 0.92))
        top = (head_top if head_top is not None else H * 0.25) - fs * 0.38
        return fs, safe_top(W, H, max(top, H * 0.025))
    fs = min(H * (0.09 if L['port'] else 0.15), W * 0.86 / (n * 0.92))
    return fs, safe_top(W, H, max(L['card']['y'] - fs * 0.62, H * 0.012))


def torn(seed, amp=1.1, n=30, ends=None):
    """clip-path polygon of a torn-paper rectangle (percent units). ends=(amp_x, amp_y) for strips torn at the ends only."""
    r = random.Random(seed)
    ax, ay = ends if ends else (amp, amp)
    pts = [(i * 100 / n, r.uniform(0, ay)) for i in range(n + 1)]
    pts += [(100 - r.uniform(0, ax), i * 100 / (n // 3)) for i in range(1, n // 3)]
    pts += [(100 - i * 100 / n, 100 - r.uniform(0, ay)) for i in range(n + 1)]
    pts += [(r.uniform(0, ax), 100 - i * 100 / (n // 3)) for i in range(1, n // 3)]
    return 'polygon(' + ','.join(f'{x:.2f}% {y:.2f}%' for x, y in pts) + ')'


def scrap(seed):
    r = random.Random(seed)
    j = lambda: r.uniform(0, 9)
    return f'polygon({j():.1f}% {j():.1f}%, {100 - j():.1f}% {j():.1f}%, {100 - j():.1f}% {100 - j():.1f}%, {j():.1f}% {100 - j():.1f}%)'


# ---------------------------------------------------------------- planner (what a human editor / Claude would decide)

def plan(tl, dur, trk, W, H, palette='kraft', words=None, rolls=()):
    ws = tl['words']
    L = layout(W, H)
    S = brain.sentences(ws) if ws else []
    # beats: whole sentences, ~3-6 s each
    cuts = [0.0]
    for s in S[1:]:
        if s[0]['t0'] - cuts[-1] >= 3.2 and dur - s[0]['t0'] >= 1.6:
            cuts.append(round(s[0]['t0'] - 0.04, 3))
    if len(cuts) == 1 and dur > 7:                    # no sentence breaks: split evenly
        cuts = [round(dur * i / max(2, int(dur // 4.5)), 3) for i in range(max(2, int(dur // 4.5)))]
    bounds = cuts + [round(dur, 3)]
    k = 0
    while k < len(bounds) - 1:                        # beats over 6 s split at the biggest pause near their middle
        a, z = bounds[k], bounds[k + 1]
        if z - a > 6.0 and ws:
            inner = [(ws[j + 1]['t0'] - ws[j]['t1'], ws[j + 1]['t0']) for j in range(len(ws) - 1)
                     if a + (z - a) * 0.3 < ws[j + 1]['t0'] < a + (z - a) * 0.7]
            if inner:
                bounds.insert(k + 1, round(max(inner)[1] - 0.04, 3)); continue
        k += 1
    for a, z in rolls:                               # b-roll gets its own beat (shown full frame)
        for t in (a, z):
            if 0.6 < t < dur - 0.12 and all(abs(t - x) > (0.25 if t > dur - 1 else 0.6) for x in bounds):
                bounds.append(round(t, 3))
    bounds.sort()
    order = ['card', 'sticker', 'card', 'full', 'sticker']
    beats = [dict(t0=bounds[i], t1=bounds[i + 1], scene=order[i % len(order)], tilt=(-1.6, 1.3, -0.9, 1.8)[i % 4], **{'in': 'stack'})
             for i in range(len(bounds) - 1)]
    # scissors on the two biggest topic changes (the longest pauses before a beat), not back to back
    gap = lambda b: next((b['t0'] - w['t1'] for w in reversed(ws) if w['t1'] <= b['t0'] + 0.05), 0) if ws else 0
    cand = sorted(range(1, len(beats)), key=lambda i: -gap(beats[i]))
    chosen = []
    for i in cand:
        if beats[i - 1]['t1'] - beats[i - 1]['t0'] >= 1.6 and beats[i]['t1'] - beats[i]['t0'] >= 1.5 and all(abs(i - c) > 1 for c in chosen):
            chosen.append(i)
        if len(chosen) == 2:
            break
    in_roll = lambda b: sum(max(0, min(b['t1'], z) - max(b['t0'], a)) for a, z in rolls) > (b['t1'] - b['t0']) * 0.5
    for i in range(1, len(beats)):
        beats[i]['in'] = 'scissors' if i in chosen else ('cut' if in_roll(beats[i]) or i % 2 == 0 else 'stack')
    # one ransom word per beat (the strongest), behind the head in sticker beats
    want = {w.upper() for w in words} if words else None
    med = sorted(w.get('db', -20) for w in ws)[len(ws) // 2] if ws else -20
    NUM = {'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine', 'ten', 'hundred', 'thousand', 'million', 'billion', 'zero', 'half', 'double'}
    MODAL = {'must', 'should', 'could', 'would', 'might', 'will', 'can', 'shall', 'may', 'also', 'one', 'ones'} - NUM
    VERBS = {'hire', 'hired', 'happens', 'happen', 'happened', 'covering', 'cover', 'goes', 'going', 'went', 'thinks', 'think', 'trying', 'try',
             'coming', 'come', 'came', 'telling', 'tell', 'told', 'getting', 'gets', 'doing', 'done', 'makes', 'making', 'made', 'saying', 'says',
             'wanted', 'wanting', 'looking', 'look', 'looks', 'seeing', 'seen', 'saw', 'gives', 'giving', 'gave', 'takes', 'taking', 'took',
             'while', 'kind', 'something', 'anything', 'everything', 'someone', 'somebody', 'people', 'person', 'guys', 'stuff', 'okay', 'yeah'}
    from collections import Counter
    freq = Counter(clean(w['w']).lower() for w in ws)
    last = id(ws[-1]) if ws else None
    used = set()

    def pick(b):
        best = None
        for w in ws:
            c = clean(w['w']); u = c.upper()
            tail = (0.2 if id(w) == last else 0.45) if b['t1'] >= dur - 0.05 else 0.75   # long enough to read (the closing word may be short)
            if not (b['t0'] - (0.15 if b['t1'] - b['t0'] < 1 else -0.2) <= w['t0'] <= b['t1'] - tail) or not c or len(c) > 12:
                continue
            if want is not None:
                if u in want:
                    return dict(t=round(w['t0'], 3), word=u, score=50)
                continue
            lc = c.lower().replace("'", '')
            if lc not in NUM and (lc in STOP | brain.WEAK | MODAL | VERBS or (len(c) < 3 and not c.isupper() and not any(ch.isdigit() for ch in c))):
                continue
            sc = (min(len(c), 7) + 8 + (w.get('db', med) - med) * 0.35
                  + (7 if lc in NUM or any(ch.isdigit() for ch in c) else 0)       # numbers carry the structure
                  + (4 if freq[lc] == 2 else 0)                                    # said twice: a contrast / the topic pair
                  + (10 if id(w) == last else 0) + (5 if c.isupper() and len(c) > 1 else 0)   # the punchline, acronyms
                  - (9 if u in used else 0)
                  - (5 if any(lc in keys for keys in PROP_WORDS.values()) else 0))      # a puppet already shows it
            if best is None or sc > best[0]:
                best = (sc, dict(t=round(w['t0'], 3), word=u, score=sc))
        return best[1] if best else None

    picks = []
    for b in beats:
        h = pick(b)
        if h:
            used.add(h['word'])
        picks.append(h)
    has_roll = lambda b: any(min(b['t1'], z) - max(b['t0'], a) > 0.15 for a, z in rolls)   # nobody in frame: no sticker
    keep, n_max = set(), max(2, round(dur / 6))      # only the strongest words, ~one every 6 s and never closer than 4 s
    for i in sorted((i for i in range(len(picks)) if picks[i]), key=lambda i: -picks[i]['score']):
        if len(keep) < n_max and all(abs(picks[i]['t'] - picks[j]['t']) >= 4 for j in keep):
            keep.add(i)
    picks = [h if i in keep else None for i, h in enumerate(picks)]
    ranked = sorted((i for i in range(1, len(beats)) if picks[i] and 4 <= len(picks[i]['word']) <= 9 and not has_roll(beats[i])),
                    key=lambda i: -picks[i]['score'])
    stick = set(ranked[:max(1, len(beats) // 2)])
    for i, b in enumerate(beats):                     # strongest words get the sticker scene; the rest alternate card / full
        prev = beats[i - 1]['scene'] if i else None
        b['scene'] = ('full' if in_roll(b) else 'sticker' if i in stick else 'card' if i == 0 or prev != 'card' else 'full')
        b['tilt'] = (-1.6, 1.3, -0.9, 1.8)[i % 4] if b['scene'] == 'card' else 0
    out_words, marks = [], []
    for b, h in zip(beats, picks):
        if not h:
            continue
        t0, t1 = round(h['t'] - 0.08, 3), round(min(h['t'] + 1.9, b['t1'] - (0.02 if b['t1'] >= dur - 0.05 else 0.08)), 3)
        place = 'behind' if b['scene'] == 'sticker' and len(h['word']) >= 4 else 'top'
        out_words.append(dict(text=h['word'], t0=t0, t1=t1, place=place))
        if place == 'top':                            # underline it in marker
            fs, top = word_box(h['word'], 'top', L, W, H)
            wd = min(len(h['word']) * fs * 0.72, W * 0.9)
            marks.append(dict(type='underline', t0=round(t0 + 0.45, 3), t1=t1, x=round(0.5 - wd / W / 2, 3), y=round((top + fs * 1.36) / H, 3),
                              w=round(wd / W, 3), h=round(fs * 0.22 / H, 3), rot=-1.5))
    labels = [dict(text='No. 01', t0=0.15, t1=round(min(2.6, beats[0]['t1']), 3))]
    n = 1
    for i in sorted(chosen):
        n += 1
        labels.append(dict(text=f'No. {n:02d}', t0=round(beats[i]['t0'] + 0.8, 3), t1=round(min(beats[i]['t0'] + 2.9, beats[i]['t1']), 3)))
    props, last_t = [], -9.0
    hits = [(w['t0'], name) for w in ws for name, keys in PROP_WORDS.items() if clean(w['w']).lower() in keys]
    for t, name in hits:                              # a puppet pops in when its word is said (not more than every 3.5 s)
        if t - last_t < 3.5 or t > dur - 1.0:
            continue
        hx = min(trk, key=lambda r: abs(r[0] - t))[1] / W if trk else 0.5
        props.append(dict(name=name, t0=round(max(t - 0.15, 0), 3), t1=round(min(t + 2.4, dur - 0.05), 3), side='L' if hx > 0.5 else 'R',
                          size=0.34, y=1.08, variant=len(props) % 3))
        last_t = t
    if len(props) >= 2:
        props[-1]['side'] = 'both'                    # the last call is the biggest: they come from both sides
    return dict(palette=palette, captions=True, beats=beats, words=out_words, marks=marks, labels=labels, props=props)


def rolls_from(cut, W, H, dur, step=0.2):
    """[(t0, t1)] where the speaker is (mostly) gone: b-roll, screens, hands. Found by the person's share of the frame
    dropping well below its usual size, so an arm or a hand in a cutaway still counts as b-roll."""
    import numpy as np
    from ..prep import alpha_at
    ts = list(np.arange(0.0, max(dur - 0.05, 0.1), step))
    area = [float(np.mean(alpha_at(cut, float(t), W, H, scale=16)[0] > 0.5)) for t in ts]
    med = float(np.median(area)) if area else 0
    out = []
    for t, a in zip(ts, area):
        gone = a < max(0.12, min(0.2, med * 0.65))      # a far-away speaker may also count: then they just stay full frame
        if gone and out and t - out[-1][1] <= step + 0.01:
            out[-1][1] = t + step
        elif gone:
            out.append([t, t + step])
    out = [w for w in out if w[1] - w[0] >= 0.3 or w[1] >= dur - 0.25]          # a short cutaway can close the clip
    lim = max(0.12, min(0.2, med * 0.65))
    for w in out:                                                                 # find where it really starts (0.05 s)
        t = w[0]
        while t - 0.05 > 0 and float(np.mean(alpha_at(cut, t - 0.05, W, H, scale=16)[0] > 0.5)) < lim:
            t -= 0.05
        if t == w[0] and w[0] > 0:
            for tt in (w[0] - 0.15, w[0] - 0.1, w[0] - 0.05):
                if float(np.mean(alpha_at(cut, tt, W, H, scale=16)[0] > 0.5)) < lim:
                    t = tt; break
        w[0] = t
    return [(round(a, 2), round(min(b, dur), 2)) for a, b in out]


# ---------------------------------------------------------------- sounds: real recordings from the asset library first

SOUNDS = {   # cue -> library searches, in order of preference
    'snip': ['scissors', 'scissor', 'snip', 'shears'],
    'paper': ['paper slide', 'paper flip', 'paper'],
    'stamp': ['pop soft', 'soft click', 'pop'],
    'tape': ['soft click', 'click'],
    'circle': ['marker circle', 'marker'],
    'underline': ['marker scribble', 'marker'],
    'arrow': ['marker scribble', 'marker'],
    'zombie': ['zombie growl', 'zombie', 'growl'],
}


def library_sounds(A, built, sounds=None, look='papercut'):
    """-> {cue: [(rel path, seconds)]} copied into the project. Library first (your Pixabay / Freesound folders);
    for scissors, a CC0 sound is fetched from Freesound when FREESOUND_API_KEY is set; the synthesised sound is the last resort."""
    import shutil
    from .. import library
    items = library.index()
    os.makedirs(f'{A}/sfx/lib', exist_ok=True)
    dur = lambda f: float(subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', f],
                                         capture_output=True, text=True).stdout.strip() or 0.5)
    out = {}
    for cue, qs in (sounds or SOUNDS).items():
        files = []
        for q in qs:
            files = [x['path'] for x in library.search(q, 'sfx', n=3, items=items) if not x.get('builtin') and x.get('path')
                     and q.split()[0] in x['id'].lower()]                 # the file itself must be named for it
            if files:
                break
        if not files and cue == 'snip' and os.environ.get('FREESOUND_API_KEY'):
            try:
                files = library.fetch('scissors cut', 'sfx', n=2)
            except (SystemExit, Exception) as e:
                log(f'papercut: could not fetch a scissors sound ({e})')
        if files:
            got = []
            for f in files[:3]:
                name = os.path.basename(f)
                dst = f'{A}/sfx/lib/{name}'
                if not os.path.exists(dst) or os.path.getsize(dst) != os.path.getsize(f):   # same name, different sound: replace it
                    shutil.copy(f, dst)
                got.append((f'assets/sfx/lib/{name}', dur(f)))
            out[cue] = got
        else:
            if cue == 'zombie' or cue not in built and cue not in ('tape', 'circle', 'underline', 'arrow'):
                continue                                  # nothing in the library and no built-in fallback: stay silent                                  # no growl in the library: the puppets stay silent apart from paper
            fb = {'tape': 'stamp', 'circle': 'stamp', 'underline': 'stamp', 'arrow': 'stamp'}.get(cue, cue)
            out[cue] = [(built[fb], None)]
            log(f'{look}: no {cue!r} sound in your library, using the built-in one '
                f'(add one: put a file named like "{qs[0]}.mp3" in a library folder, or set FREESOUND_API_KEY)')
    return out


def cue(lib, name, k=0, length=None, vol=0.5):
    """One sound for an audio_tags entry: (path, length, volume), rotating through the library matches."""
    f, d = lib[name][k % len(lib[name])]
    return f, min(d or length or 0.5, length or d or 0.5, 2.5), vol


# ---------------------------------------------------------------- builder

def still(src, t, out, alpha=False):
    a = ['ffmpeg', '-v', 'error', '-y'] + (['-c:v', 'libvpx-vp9'] if alpha else []) + ['-ss', f'{max(t, 0):.3f}', '-i', src, '-frames:v', '1']
    subprocess.run(a + ([] if alpha else ['-q:v', '3']) + [out], check=True)


def build(r, replan=False, captions=True, words=None, palette=None):
    from .fx3d import track
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    trk_f = f'{b}/track.json'
    if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm') or len(json.load(open(trk_f))[0]) < 5:
        json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
    trk = json.load(open(trk_f))
    pf = f'{b}/plan_papercut.json'
    rf = f'{b}/broll.json'
    if not os.path.exists(rf) or os.path.getmtime(rf) < os.path.getmtime(f'{A}/cutout.webm'):
        json.dump(rolls_from(f'{A}/cutout.webm', W, H, dur), open(rf, 'w'))
    rolls = json.load(open(rf))
    if replan or words or palette or not os.path.exists(pf):
        json.dump(plan(tl, dur, trk, W, H, palette or 'kraft', words, rolls), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    pal = PALETTES.get(P.get('palette'), PALETTES['kraft'])
    L = layout(W, H); k = L['k']; C = L['card']
    snd = library_sounds(A, SFX.write_all(A))
    os.makedirs(f'{A}/pc', exist_ok=True)
    beats = sorted(P['beats'], key=lambda x: x['t0'])
    scene_at = lambda t: next((bt['scene'] for bt in beats if bt['t0'] <= t < bt['t1']), beats[-1]['scene'])
    head = lambda t: min(trk, key=lambda row: abs(row[0] - t))
    card_clip, band_top, band_bot = torn(3, 1.0), torn(8, ends=(0, 18)), torn(9, ends=(0, 18))
    stick_css = f'position:absolute;left:0;top:0;width:{W}px;height:{H}px;transform:scale({STICK});transform-origin:50% 100%'
    o = round(max(4, 7 * k))
    sticker_f = (f'drop-shadow({o}px 0 0 #fff) drop-shadow(-{o}px 0 0 #fff) drop-shadow(0 {o}px 0 #fff) drop-shadow(0 -{o}px 0 #fff) '
                 f'drop-shadow(0 {round(18 * k)}px {round(22 * k)}px rgba(0,0,0,.32))')
    grain = ("url(\"data:image/svg+xml,%3Csvg viewBox='0 0 400 400' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' "
             "baseFrequency='0.75' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 0.25 0 0 0 0 0.2 0 0 0 0 0.12 0 0 0 0.55 0'/%3E%3C/filter%3E"
             "%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E\")")
    fibre = ("url(\"data:image/svg+xml,%3Csvg viewBox='0 0 600 600' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='f'%3E%3CfeTurbulence type='fractalNoise' "
             "baseFrequency='0.012 0.09' numOctaves='2' seed='4'/%3E%3CfeColorMatrix values='0 0 0 0 0.3 0 0 0 0 0.22 0 0 0 0 0.12 0 0 0 0.35 0'/%3E%3C/filter%3E"
             "%3Crect width='100%25' height='100%25' filter='url(%23f)'/%3E%3C/svg%3E\")")
    css = f'''      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}
      @font-face {{ font-family:"JBMono"; src:url("assets/fonts/JetBrainsMono.ttf"); font-weight:100 800; }}
      @font-face {{ font-family:"Playfair"; src:url("assets/fonts/PlayfairDisplay-Italic.ttf"); font-style:italic; font-weight:400 900; }}
      .paper {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:radial-gradient(ellipse at 50% 40%, {pal["bg"]} 55%, {pal["bg2"]} 100%); }}
      .paper:before, .paper:after {{ content:""; position:absolute; inset:0; background:{grain}; background-size:{round(400 * k)}px; mix-blend-mode:multiply; }}
      .paper:after {{ background:{fibre}; background-size:{round(600 * k)}px; opacity:.9; }}
      .layer {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      .cardpos {{ position:absolute; left:{C["x"]:.0f}px; top:{C["y"]:.0f}px; width:{C["w"]:.0f}px; height:{C["h"]:.0f}px;
                  filter:drop-shadow(0 {round(14 * k)}px {round(16 * k)}px rgba(40,25,10,.38)) drop-shadow(0 {round(2 * k)}px {round(2 * k)}px rgba(40,25,10,.3)); }}
      .card {{ position:absolute; inset:0; background:{pal["paper"]}; padding:{round(22 * k)}px; clip-path:{card_clip}; }}
      .card video, .card img {{ display:block; width:100%; height:100%; object-fit:cover; object-position:50% 28%; }}
      .band {{ position:absolute; left:-2%; width:104%; height:{round(H * 0.075)}px; background:{pal["paper"]}; filter:drop-shadow(0 {round(6 * k)}px {round(8 * k)}px rgba(40,25,10,.35)); }}
      .band i {{ position:absolute; inset:0; background:inherit; }}
      .sticker {{ filter:{sticker_f}; }}
      .ransom {{ position:absolute; left:0; width:{W}px; text-align:center; white-space:nowrap; line-height:1;
                 filter:drop-shadow(0 {round(5 * k)}px {round(5 * k)}px rgba(30,20,10,.35)); }}
      .ransom .lw {{ display:inline-block; vertical-align:middle; }}
      .ransom .l {{ display:inline-block; padding:0.06em 0.12em 0.02em; margin:0 0.015em; vertical-align:middle; }}
      .strip {{ position:absolute; left:0; width:{W}px; text-align:center; top:{L["cap_y"]:.0f}px; }}
      .strip .s {{ display:inline-block; max-width:{round(W * 0.86)}px; background:{pal["paper"]}; color:{pal["ink"]}; padding:{round(14 * k)}px {round(30 * k)}px {round(12 * k)}px;
                   font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round((56 if L["port"] else 46) * k)}px; line-height:1.12; letter-spacing:-0.01em;
                   filter:drop-shadow(0 {round(6 * k)}px {round(6 * k)}px rgba(30,20,10,.3)); }}
      .strip .w {{ background:linear-gradient({pal["marker"]}, {pal["marker"]}) no-repeat 0 88% / 0% 46%; padding:0 0.05em; }}
      .tape {{ position:absolute; left:{round(W * 0.06)}px; top:{round(safe_top(W, H, H * 0.022))}px; background:{pal["tape"]}; color:{pal["ink"]};
               font-family:"JBMono", monospace; font-weight:800; font-size:{round(30 * k)}px; letter-spacing:0.08em; padding:{round(10 * k)}px {round(26 * k)}px;
               clip-path:{torn(21, ends=(5, 0))}; transform:rotate(-3deg); }}
      .mark {{ position:absolute; overflow:visible; }}
      .mark path {{ fill:none; stroke:{pal["accent"]}; stroke-width:{round(9 * k)}px; stroke-linecap:round; stroke-linejoin:round; vector-effect:non-scaling-stroke; }}
      .cutline {{ position:absolute; left:0; top:0; overflow:visible; }}
      .sheet {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; filter:drop-shadow(0 {round(20 * k)}px {round(24 * k)}px rgba(30,20,10,.45)); }}
      .sheet .in {{ position:absolute; inset:0; }}
      .grainall {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:{grain}; background-size:{round(400 * k)}px; mix-blend-mode:multiply; opacity:.35; pointer-events:none; }}'''

    def card_html(media, extra=''):
        return f'<div class="cardpos"{extra}><div class="card">{media}</div></div>'

    def bands_html():
        return (f'<div class="band" style="top:-{round(H * 0.012)}px;clip-path:{band_top}"></div>'
                f'<div class="band" style="top:{round(H * 0.937)}px;clip-path:{band_bot}"></div>')

    body = [f'      <div id="stage" class="layer" data-layout-allow-overflow data-layout-allow-overlap>',
            f'      <div id="paper" class="clip paper" data-start="0" data-duration="{dur:.3f}" data-track-index="1"></div>']
    js, late, sounds = [], [], []
    # ransom words (behind ones sit under the sticker cutout)
    for i, wd in enumerate(P.get('words', [])):
        place = wd.get('place', 'top')
        if place == 'behind' and (scene_at(wd['t0'] + 0.05) != 'sticker' or any(a - 0.2 < wd['t0'] < z for a, z in rolls)):
            place = 'top'
        row = head(wd['t0'] + 0.3)
        fs, top = word_box(wd['text'], place, L, W, H, H - (H - row[2]) * STICK)
        rr = random.Random(i * 31 + 7)
        scraps = []
        for j, ch in enumerate(letters(wd['text'])):
            if ch == ' ':
                scraps.append('<span class="lw" style="width:0.3em"></span>'); continue
            bg, fg = rr.choice(pal['scraps']); fam, wt, sty, up = rr.choice(FONTS)
            c = ch.upper() if up else ch.lower()
            sz = fs * rr.uniform(0.86, 1.08) * (0.8 if fam == 'Anton' else 0.72 if fam == 'Unbounded' else 1)
            scraps.append(f'<span class="lw"><span class="l" style="background:{bg};color:{fg};font-family:{fam};font-weight:{wt};font-style:{sty};font-size:{sz:.0f}px;'
                           f'transform:rotate({rr.uniform(-9, 9):.1f}deg) translateY({rr.uniform(-0.06, 0.06) * fs:.0f}px);clip-path:{scrap(i * 100 + j)}">{html.escape(c)}</span></span>')
        el = (f'      <div id="rw{i}" class="clip ransom" data-start="{wd["t0"]:.3f}" data-duration="{wd["t1"] - wd["t0"]:.3f}" data-track-index="{3 + i % 2 if place == "behind" else 30 + i % 2}" '
              f'style="top:{top:.0f}px"><div class="boil">{"".join(scraps)}</div></div>')
        (body if place == 'behind' else late).append(el)
        n = sum(1 for ch in letters(wd['text']) if ch != ' ')
        js += [f'tl.fromTo("#rw{i} .lw", {{scale:1.7, opacity:0}}, {{scale:1, opacity:1, duration:0.06, ease:"steps(2)", stagger:{min(0.07, 0.5 / max(n, 1)):.3f}}}, {wd["t0"]:.3f});',
               f'boil("#rw{i} .boil", {wd["t0"]:.3f}, {wd["t1"]:.3f}, 1.2, {2 * k:.1f}, {11 + i});',
               *([] if wd['t1'] >= dur - 0.05 else   # the closing word stays to the end
                 [f'tl.to("#rw{i} .lw", {{y:-{round(30 * k)}, opacity:0, duration:0.05, ease:"steps(2)", stagger:0.03}}, {max(wd["t1"] - 0.25, wd["t0"] + 0.5):.3f});'])]
        for j in range(min(n, 4)):
            sounds.append((wd['t0'] + j * min(0.07, 0.5 / max(n, 1)) * max(1, n // 4), *cue(snd, 'stamp', j, 0.4, 0.4)))
    # the live scenes: one cam (in the card or full frame), one cutout (sticker scenes)
    body.append(f'      <div id="cardbox" class="layer"><div id="cardboil" class="layer">'
                + card_html(f'<video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="7" data-has-audio="true"></video>', ' id="cpos"')
                + f'<div id="bands">{bands_html()}</div></div></div>')
    body.append(f'      <div id="stickbox" class="layer"><div id="stickboil" class="layer sticker">'
                f'<video id="cut" class="clip" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="10" muted '
                f'style="{stick_css}" data-layout-allow-occlusion></video></div></div>')
    body.append('      </div>')
    card_set = f'{{left:{C["x"]:.0f}, top:{C["y"]:.0f}, width:{C["w"]:.0f}, height:{C["h"]:.0f}}}'
    full_set = f'{{left:0, top:0, width:{W}, height:{H}}}'
    for i, bt in enumerate(beats):
        a, z, sc = bt['t0'], bt['t1'], bt['scene']
        tilt = bt.get('tilt', 0) if sc == 'card' else 0
        js += [f'tl.set("#cardbox", {{opacity:{0 if sc == "sticker" else 1}, rotation:{tilt}, x:0, y:0, scale:1}}, {a:.3f});',
               f'tl.set("#stickbox", {{opacity:{1 if sc == "sticker" else 0}, x:0, y:0, scale:1, rotation:0}}, {a:.3f});',
               f'tl.set("#cpos", {card_set if sc == "card" else full_set}, {a:.3f});',
               f'tl.set("#cpos .card", {{padding:{round(22 * k) if sc == "card" else 0}, clipPath:"{card_clip if sc == "card" else "none"}"}}, {a:.3f});',
               f'tl.set("#bands", {{opacity:{1 if sc == "full" else 0}}}, {a:.3f});']
        tgt = '#stickbox' if sc == 'sticker' else '#cardbox'
        if bt.get('in') == 'stack' or (i == 0 and bt.get('in') != 'cut'):
            js.append(f'tl.fromTo("{tgt}", {{y:{-round(H * 0.06)}, rotation:{tilt + 6}, scale:1.08, opacity:0.2}}, {{y:0, rotation:{tilt}, scale:1, opacity:1, duration:0.26, ease:"steps(4)", immediateRender:false}}, {a:.3f});')
            sounds.append((max(a - 0.05, 0), *cue(snd, 'paper', i, 1.0, 0.45)))
        js.append(f'boil("{"#stickboil" if sc == "sticker" else "#cardboil"}", {a + 0.3:.3f}, {z:.3f}, {0.35 if sc != "full" else 0.12}, {1.5 * k:.1f}, {i + 1});')
        if bt.get('in') == 'scissors' and i > 0:
            prev = beats[i - 1]
            js_s, html_s, snd_s = scissors(i, prev, a, W, H, L, pal, card_html, bands_html, A, k, snd, card_clip)
            js += js_s; late += html_s; sounds += snd_s
    # paper puppets / image stickers popping in from the frame edge
    for i, pr in enumerate(P.get('props', [])):
        sides = ['L', 'R'] if pr.get('side') == 'both' else [pr.get('side', 'L')]
        hgt = H * pr.get('size', 0.36); wid = hgt * 500 / 540
        if pr.get('img'):
            src = os.path.expanduser(pr['img'])
            if not os.path.exists(src):
                log(f'papercut: prop image not found, skipped: {src}'); continue
            import shutil
            name = f'prop{i}{os.path.splitext(src)[1]}'; shutil.copy(src, f'{A}/pc/{name}')
            art = lambda v: f'<img src="assets/pc/{name}" style="width:100%;height:100%;object-fit:contain;object-position:50% 100%">'
        else:
            draw = PROPS.get(pr.get('name'), zombie_svg)
            art = lambda v: draw(v)
        for j, sd in enumerate(sides):
            pid = f'pp{i}{sd}'
            x = -wid * 0.16 if sd == 'L' else W - wid * 0.84
            flip = 'transform:scaleX(-1);' if sd == 'R' else ''
            late.append(f'      <div id="{pid}" class="clip sticker" data-start="{pr["t0"]:.3f}" data-duration="{pr["t1"] - pr["t0"]:.3f}" data-track-index="{26 + (i * 2 + j) % 4}" '
                        f'style="position:absolute;left:{x:.0f}px;top:{H * pr.get("y", 1.0) - hgt:.0f}px;width:{wid:.0f}px;height:{hgt:.0f}px">'
                        f'<div style="width:100%;height:100%;{flip}">{art(pr.get("variant", i) + j)}</div></div>')
            dx = -wid if sd == 'L' else wid
            a0 = pr['t0'] + j * 0.18
            js += [f'tl.fromTo("#{pid}", {{x:{dx:.0f}, rotation:{-8 if sd == "L" else 8}}}, {{x:0, rotation:0, duration:0.34, ease:"steps(5)", immediateRender:false}}, {a0:.3f});',
                   f'puppet("#{pid}", {a0 + 0.34:.3f}, {pr["t1"] - 0.3:.3f}, {31 + i * 7 + j});',
                   f'tl.to("#{pid}", {{x:{dx * 1.05:.0f}, rotation:{-6 if sd == "L" else 6}, duration:0.28, ease:"steps(4)"}}, {pr["t1"] - 0.3:.3f});']
            sounds.append((a0, *cue(snd, 'paper', i + j, 1.0, 0.35)))
        if pr.get('sound') and pr.get('name') in snd:        # creature sounds only on request, and very quiet
            sounds.append((pr['t0'] + 0.1, *cue(snd, pr['name'], i, 1.4, 0.1)))
    # hand-drawn marks
    for i, m in enumerate(P.get('marks', [])):
        d = MARKS.get(m.get('type'), MARKS['underline'])
        x, y, w, h = m['x'] * W, m['y'] * H, m['w'] * W, m.get('h', 0.06) * H
        late.append(f'      <svg id="mk{i}" class="clip mark" data-start="{m["t0"]:.3f}" data-duration="{m["t1"] - m["t0"]:.3f}" data-track-index="{34 + i % 2}" '
                    f'viewBox="0 0 100 100" preserveAspectRatio="none" style="left:{x:.0f}px;top:{y:.0f}px;width:{w:.0f}px;height:{h:.0f}px;transform:rotate({m.get("rot", 0)}deg)">'
                    f'<path d="{d}" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100"/></svg>')
        sounds.append((m['t0'], *cue(snd, m.get('type') if m.get('type') in SOUNDS else 'underline', i, 0.6, 0.35)))
        js += [f'tl.to("#mk{i} path", {{strokeDashoffset:0, duration:0.36, ease:"power2.out"}}, {m["t0"]:.3f});',
               f'tl.to("#mk{i}", {{opacity:0, duration:0.05, ease:"steps(1)"}}, {m["t1"] - 0.2:.3f});']
    # tape labels
    for i, lb in enumerate(P.get('labels', [])):
        late.append(f'      <div id="lb{i}" class="clip tape" data-start="{lb["t0"]:.3f}" data-duration="{lb["t1"] - lb["t0"]:.3f}" data-track-index="{36 + i % 2}">{html.escape(lb["text"])}</div>')
        js += [f'tl.fromTo("#lb{i}", {{scale:1.4, opacity:0, rotation:-9}}, {{scale:1, opacity:1, rotation:-3, duration:0.15, ease:"steps(3)"}}, {lb["t0"]:.3f});',
               f'tl.to("#lb{i}", {{opacity:0, y:-{round(20 * k)}, duration:0.12, ease:"steps(2)"}}, {lb["t1"] - 0.15:.3f});']
        sounds.append((lb['t0'], *cue(snd, 'tape', i, 0.4, 0.4)))
    # captions on torn paper strips; the spoken word gets a highlighter stroke
    if P.get('captions', True) and captions and tl['words']:
        gs = groups(tl['words'], max_words=4, max_chars=22)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.03) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, dur)
            if t1 - t0 < 0.08:
                continue
            spans = ' '.join(f'<span class="w" data-t="{w["t0"]:.3f}" data-e="{w["t1"]:.3f}">{html.escape(w["w"].strip())}</span>' for w in g)
            rot = (-1.6, 1.2, -0.7, 1.7)[g_i % 4]
            late.append(f'      <div id="st{g_i}" class="clip strip" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{40 + g_i % 2}">'
                        f'<div class="s" style="transform:rotate({rot}deg);clip-path:{torn(50 + g_i, ends=(2.2, 0))}">{spans}</div></div>')
            js.append(f'tl.fromTo("#st{g_i} .s", {{scale:1.12, opacity:0.3}}, {{scale:1, opacity:1, duration:0.1, ease:"steps(2)"}}, {max(t0 - 0.03, 0):.3f});')
        js.append('document.querySelectorAll(".strip .w").forEach((w) => { tl.to(w, {backgroundSize:"100% 46%", duration:0.1, ease:"steps(2)"}, Math.max(+w.dataset.t - 0.02, 0));'
                  ' tl.to(w, {backgroundSize:"0% 46%", duration:0.01}, +w.dataset.e + 0.04); });')
    body += late
    body.append(f'      <div id="grainall" class="clip grainall" data-start="0" data-duration="{dur:.3f}" data-track-index="60"></div>')
    body.append('      ' + project.audio_tags(sounds, dur))
    helpers = ['function rnd(s){return function(){s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};}',
               'function puppet(sel,t0,t1,seed){const r=rnd(seed);let k=0;for(let t=t0;t<t1;t+=1/8,k++){const s=k%2?1:-1;'
               'tl.set(sel,{rotation:s*(1+r()*1.5),y:(r()-0.5)*8},t);'
               'tl.set(sel+" .head",{rotation:s*(3+r()*4),svgOrigin:"192 262"},t);tl.set(sel+" .arms",{rotation:-s*(2+r()*4),svgOrigin:"250 340"},t);}}',
               'function boil(sel,t0,t1,deg,px,seed){const r=rnd(seed);for(let t=t0;t<t1;t+=1/12){tl.set(sel,{rotation:(r()-0.5)*2*deg,x:(r()-0.5)*2*px,y:(r()-0.5)*2*px},t);}}']
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), helpers + js), 'reelfx-papercut')
    n_sc = sum(1 for bt in beats if bt.get('in') == 'scissors')
    log(f'papercut: palette {P.get("palette")}, {len(beats)} beats ({", ".join(bt["scene"] for bt in beats)}), {n_sc} scissors cuts, '
        f'{len(P.get("words", []))} cut-out words, {len(P.get("marks", []))} marks, {len(P.get("props", []))} props')
    times = [0.5] + [bt['t0'] + 0.6 for bt in beats] + [bt['t0'] - 0.35 for bt in beats if bt.get('in') == 'scissors'] \
            + [bt['t0'] + 0.2 for bt in beats if bt.get('in') == 'scissors'] + [w['t0'] + 0.8 for w in P.get('words', [])] + [p['t0'] + 0.9 for p in P.get('props', [])] + [dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})


def scissors(i, prev, T, W, H, L, pal, card_html, bands_html, A, k, snd, card_clip):
    """The previous scene is cut along a dotted line by a pair of scissors, then falls apart in two paper halves."""
    sc = prev['scene']; C = L['card']
    # the sheet: a still of the outgoing scene at the cut, laid out exactly like the live scene
    if sc == 'sticker':
        still(f'{A}/cutout.webm', T - 0.04, f'{A}/pc/cut{i}.png', alpha=True)
        inner = f'<div class="paper"></div><div class="layer sticker"><img src="assets/pc/cut{i}.png" style="position:absolute;left:0;top:0;width:{W}px;height:{H}px;transform:scale({STICK});transform-origin:50% 100%"></div>'
        yc = H * 0.7
    else:
        still(f'{A}/cam.mp4', T - 0.04, f'{A}/pc/cam{i}.jpg')
        img = f'<img src="assets/pc/cam{i}.jpg">'
        if sc == 'card':
            inner = f'<div class="paper"></div><div class="layer" style="transform:rotate({prev.get("tilt", 0)}deg)">{card_html(img)}</div>'
            yc = C['y'] + C['h'] * 0.76
        else:
            inner = f'<div class="layer"><div class="cardpos" style="left:0;top:0;width:{W}px;height:{H}px;filter:none"><div class="card" style="padding:0;clip-path:none">{img}</div></div>{bands_html()}</div>'
            yc = H * 0.64
    y1, y2 = yc - H * 0.035, yc + H * 0.035                    # a slightly slanted cut line, left to right
    up = f'polygon(0 0, 100% 0, 100% {y2 / H * 100:.2f}%, 0 {y1 / H * 100:.2f}%)'
    dn = f'polygon(0 {y1 / H * 100:.2f}%, 100% {y2 / H * 100:.2f}%, 100% 100%, 0 100%)'
    fall = 0.7
    html_s = [f'      <div id="sha{i}" class="clip sheet" data-start="{T:.3f}" data-duration="{fall:.3f}" data-track-index="50"><div class="in" style="clip-path:{up}">{inner}</div></div>',
              f'      <div id="shb{i}" class="clip sheet" data-start="{T:.3f}" data-duration="{fall:.3f}" data-track-index="51"><div class="in" style="clip-path:{dn}">{inner}</div></div>']
    t_line, t_cut = T - 1.0, T - 0.82
    ang = math.degrees(math.atan2(y2 - y1, W))
    html_s.append(f'      <svg id="cl{i}" class="clip cutline" data-start="{t_line:.3f}" data-duration="{T - t_line:.3f}" data-track-index="52" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
                  f'<line class="dots" x1="0" y1="{y1:.0f}" x2="{W}" y2="{y2:.0f}" stroke="{pal["ink"]}" stroke-opacity=".75" stroke-width="{max(3, round(5 * k))}" '
                  f'stroke-dasharray="{round(14 * k)} {round(12 * k)}" stroke-linecap="round"/>'
                  f'<line class="slit" x1="0" y1="{y1:.0f}" x2="{W}" y2="{y2:.0f}" stroke="#fffdf6" stroke-width="{max(3, round(6 * k))}" pathLength="100" '
                  f'stroke-dasharray="100" stroke-dashoffset="100"/></svg>')
    sw = W * (0.5 if L['port'] else 0.28)
    html_s.append(f'      <div id="sc{i}" class="clip" data-start="{t_cut:.3f}" data-duration="{T - t_cut:.3f}" data-track-index="53" '
                  f'style="position:absolute;left:0;top:0;width:{sw:.0f}px;height:{sw * 0.62:.0f}px;margin-top:-{sw * 0.31:.0f}px">{scissors_svg(i)}</div>')
    js = [f'tl.fromTo("#cl{i} .dots", {{clipPath:"inset(0 100% 0 0)"}}, {{clipPath:"inset(0 0% 0 0)", duration:0.18, ease:"steps(4)"}}, {t_line:.3f});',
          f'tl.fromTo("#sc{i}", {{x:{-sw * 0.85:.0f}, y:{y1:.0f}, rotation:{ang:.2f}}}, {{x:{W - sw * 0.35:.0f}, y:{y2:.0f}, rotation:{ang:.2f}, duration:{T - t_cut - 0.04:.3f}, ease:"none"}}, {t_cut:.3f});',
          f'tl.fromTo("#cl{i} .slit", {{strokeDashoffset:100}}, {{strokeDashoffset:{-4}, duration:{T - t_cut - 0.04:.3f}, ease:"none"}}, {t_cut + 0.06:.3f});']
    snd_s, n = [], 0
    t = t_cut
    while t < T - 0.1:                                       # blades snap shut every 0.16 s (stop-motion snips)
        js += [f'tl.set("#sc{i} .ba", {{rotation:-16}}, {t:.3f});', f'tl.set("#sc{i} .bb", {{rotation:16}}, {t:.3f});',
               f'tl.set("#sc{i} .ba", {{rotation:-2}}, {t + 0.09:.3f});', f'tl.set("#sc{i} .bb", {{rotation:2}}, {t + 0.09:.3f});']
        if n % 2 == 0:
            snd_s.append((t + 0.03, *cue(snd, 'snip', n // 2, 0.35, 0.6)))
        t += 0.16; n += 1
    js += [f'tl.to("#sha{i}", {{y:{-H * 0.55:.0f}, x:{-W * 0.08:.0f}, rotation:-9, duration:{fall:.3f}, ease:"power2.in"}}, {T + 0.03:.3f});',
           f'tl.to("#shb{i}", {{y:{H * 0.62:.0f}, x:{W * 0.1:.0f}, rotation:8, duration:{fall:.3f}, ease:"power2.in"}}, {T + 0.03:.3f});']
    snd_s.append((T - 0.02, *cue(snd, 'paper', i + 1, 1.0, 0.6)))
    return js, html_s, snd_s


def scissors_svg(i):
    """Drawn scissors facing right; the two halves (.ba/.bb) pivot on the screw so the blades can snap."""
    blade = ('<path d="M0,-9 C70,-14 170,-12 262,-3 C270,-1 270,3 262,4 C170,8 70,12 0,12 Z" fill="url(#steel{i})" stroke="#4a4f57" stroke-width="2.5"/>'
             '<path d="M10,-3 C90,-6 180,-5 250,-1" stroke="#ffffff" stroke-opacity=".7" stroke-width="2.5" fill="none"/>')
    handle = ('<path d="M-6,6 C-30,14 -46,24 -60,34" stroke="#c7322a" stroke-width="20" stroke-linecap="round" fill="none"/>'
              '<ellipse cx="-104" cy="46" rx="50" ry="31" fill="none" stroke="#c7322a" stroke-width="19"/>'
              '<ellipse cx="-104" cy="46" rx="50" ry="31" fill="none" stroke="#000" stroke-opacity=".18" stroke-width="3" transform="translate(0,6)"/>')
    handle_b = (handle.replace('cy="46"', 'cy="-46"').replace('C-30,14 -46,24 -60,34', 'C-30,-14 -46,-24 -60,-34')
                .replace('translate(0,6)', 'translate(0,-6)'))
    return (f'<svg viewBox="-170 -110 450 220" width="100%" height="100%" style="overflow:visible;filter:drop-shadow(0 10px 10px rgba(30,20,10,.4))">'
            f'<defs><linearGradient id="steel{i}" x1="0" y1="-1" x2="0" y2="1"><stop offset="0" stop-color="#f4f6f8"/><stop offset=".5" stop-color="#b8bec6"/>'
            f'<stop offset="1" stop-color="#7d848d"/></linearGradient></defs>'
            f'<g class="bb" style="transform-origin:0 0">{handle_b}'
            f'<g transform="scale(1,-1)">{blade}</g></g>'
            f'<g class="ba" style="transform-origin:0 0">{handle}{blade}</g>'
            f'<circle r="11" fill="#8b9199" stroke="#3a3f46" stroke-width="3"/><circle r="3.5" fill="#3a3f46"/></svg>').replace('{i}', str(i))
