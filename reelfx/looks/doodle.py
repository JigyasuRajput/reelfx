"""DOODLE look: the clip full screen with a moving camera, and white marker doodles drawn around the speaker.

The kit (all drawn in code):
  camera     a virtual camera on the full-frame clip: slow push-ins, punch-in zooms on hero words (centred on the face),
             whip pans with motion blur between topics, zoom jump-cuts, small shakes on loud words
  outline    a hand-drawn marker line traced around the speaker's body (from the cutout), drawn on, boiling at 8 fps
  doodles    single-stroke marker drawings placed around the head when their words are said: crown, sparkles,
             lightning, hearts, question marks, exclamation, dollar signs, light bulb, fire, skull, arrows, zzz, star
  words      big handwritten hero words, behind the head (outline beats) or beside it with an arrow, underlined
  captions   marker-style captions, words appear as they are spoken, the hero word gets a yellow highlighter swash
  sounds     marker scribbles, swooshes on whips, soft pops (from the asset library)

Plan (editable, OUTPUT seconds): <work>/build/plan_doodle.json
  beats    [{t0, t1, cam: push|wide|outline, in: cut|whip|zoomcut}]
  punches  [{t, t1, zoom}]        punch-in zooms on the face
  words    [{text, t0, t1, place: behind|side}]
  doodles  [{name, t0, t1}]       name from DOODLES
  captions true/false"""
import html, json, math, os, random, subprocess
from ..safezone import cap_box, safe_top
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups
from . import papercut

FONT = '"DoodleHand", cursive'
INK = '#ffffff'
ACCENT = '#ffd400'
# single-stroke marker drawings in a 100x100 box; anchor = where they sit around the head
DOODLES = {
    'crown': (['M14,72 L20,30 L36,52 L50,22 L64,52 L80,30 L86,72 Z', 'M16,84 L84,84'], 'top'),
    'halo': (['M10,50 C10,34 90,34 90,50 C90,66 10,66 10,50 Z'], 'top'),
    'sparkles': (['M50,8 C52,40 60,48 92,50 C60,52 52,60 50,92 C48,60 40,52 8,50 C40,48 48,40 50,8 Z'], 'sides'),
    'star': (['M50,6 L61,38 L95,38 L67,58 L78,92 L50,71 L22,92 L33,58 L5,38 L39,38 Z'], 'sides'),
    'lightning': (['M58,4 L26,54 L50,54 L38,96 L76,40 L52,40 L66,4 Z'], 'sides'),
    'heart': (['M50,88 C20,66 6,48 10,30 C14,12 40,10 50,30 C60,10 86,12 90,30 C94,48 80,66 50,88 Z'], 'sides'),
    'question': (['M28,32 C28,8 76,6 74,34 C72,54 50,52 50,70', 'M50,86 L50,90'], 'sides'),
    'exclaim': (['M50,8 L50,66', 'M50,84 L50,90'], 'sides'),
    'dollar': (['M70,24 C60,12 30,14 30,32 C30,52 72,46 72,68 C72,88 38,88 28,74', 'M50,4 L50,96'], 'sides'),
    'bulb': (['M36,62 C20,50 22,18 50,16 C78,18 80,50 64,62 L62,74 L38,74 Z', 'M40,84 L60,84', 'M44,92 L56,92', 'M50,4 L50,0', 'M18,14 L12,8', 'M82,14 L88,8'], 'top'),
    'fire': (['M50,94 C24,92 16,70 26,50 C32,62 40,62 40,52 C40,34 52,22 50,6 C70,20 86,44 80,68 C76,84 66,94 50,94 Z', 'M50,90 C40,86 40,74 48,64 C52,74 60,72 58,84'], 'sides'),
    'skull': (['M22,52 C16,22 84,22 78,52 C76,62 70,64 70,74 L30,74 C30,64 24,62 22,52 Z', 'M34,48 A6,6 0 1 0 34.1,48', 'M66,48 A6,6 0 1 0 66.1,48',
               'M40,74 L40,86 M50,74 L50,86 M60,74 L60,86'], 'sides'),
    'zzz': (['M20,30 L44,30 L20,54 L44,54', 'M54,14 L72,14 L54,32 L72,32', 'M78,2 L90,2 L78,14 L90,14'], 'top'),
    'arrows': (['M8,50 C30,46 52,48 78,50', 'M64,36 L80,50 L64,64'], 'point'),
    'eyes': (['M10,50 C30,26 70,26 90,50 C70,74 30,74 10,50 Z', 'M50,50 A10,10 0 1 0 50.1,50'], 'top'),
}
DOODLE_WORDS = {
    'crown': {'best', 'king', 'queen', 'win', 'winner', 'won', 'champion', 'greatest', 'goat', 'rich', 'boss', 'legend'},
    'sparkles': {'amazing', 'magic', 'beautiful', 'new', 'creative', 'perfect', 'wonderful', 'awesome', 'dope', 'cool', 'fascinating'},
    'lightning': {'crazy', 'insane', 'energy', 'fast', 'power', 'powerful', 'shock', 'shocking', 'wild', 'gnarly', 'electric'},
    'heart': {'love', 'loved', 'heart', 'cute', 'favorite', 'favourite'},
    'question': {'why', 'question', 'confused', 'wonder', 'how', 'what'},
    'exclaim': {'wow', 'whoa', 'omg', 'unbelievable', 'surprise', 'surprising'},
    'dollar': {'money', 'dollars', 'dollar', 'million', 'billion', 'cash', 'paid', 'expensive', 'price'},
    'bulb': {'idea', 'ideas', 'smart', 'think', 'brain', 'genius', 'realize', 'realized'},
    'fire': {'fire', 'hot', 'viral', 'burn', 'lit'},
    'skull': {'dead', 'kill', 'kills', 'killed', 'die', 'death', 'zombie', 'zombies', 'scary', 'scare', 'haunt'},
    'zzz': {'sleep', 'sleeping', 'boring', 'tired', 'bored'},
    'star': {'star', 'famous', 'celebrity', 'superstar'},
    'eyes': {'look', 'watch', 'see', 'eyes', 'notice'},
}
SOUNDS = {'draw': ['marker scribble', 'marker'], 'circle': ['marker circle', 'marker'], 'whip': ['swoosh'], 'pop': ['pop soft', 'pop']}


# ---------------------------------------------------------------- the body outline (traced from the cutout matte)

def _masks(cut, W, H, dur, fps=8, scale=10):
    w, h = W // scale, H // scale
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-c:v', 'libvpx-vp9', '-i', cut, '-vf', f'fps={fps},scale={w}:{h},format=rgba',
                          '-f', 'rawvideo', '-'], capture_output=True).stdout
    import numpy as np
    n = len(raw) // (w * h * 4)
    a = np.frombuffer(raw[:n * w * h * 4], np.uint8).reshape(n, h, w, 4)[..., 3] > 127
    return a, scale


def _trace(m):
    """Moore-neighbour tracing of the largest blob's outer boundary -> [(x, y)] in mask pixels."""
    import numpy as np
    h, w = m.shape
    pad = np.zeros((h + 2, w + 2), bool); pad[1:-1, 1:-1] = m
    ys, xs = np.nonzero(pad)
    if len(xs) < 30:
        return []
    k = np.argmin(ys * (w + 2) + xs); start = (xs[k], ys[k])
    nb = [(-1, 0), (-1, -1), (0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1)]
    pts, cur, back = [start], start, 0
    for _ in range(8 * (w + h) * 4):
        found = False
        for i in range(8):
            d = (back + i) % 8
            nx, ny = cur[0] + nb[d][0], cur[1] + nb[d][1]
            if pad[ny, nx]:
                back = (d + 5) % 8; cur = (nx, ny); found = True
                break
        if not found or cur == start:
            break
        pts.append(cur)
    return [(x - 1, y - 1) for x, y in pts]


def outline_paths(cut, W, H, dur, fps=8, offset=2, seed=3):
    """One SVG path per 1/fps s: the speaker's silhouette, pushed out a little, smoothed, with marker wobble."""
    import numpy as np
    masks, sc = _masks(cut, W, H, dur, fps)
    rr = random.Random(seed)
    out = []
    for m in masks:
        if m.mean() < 0.04:
            out.append(''); continue
        d = m.copy()
        for _ in range(offset):                              # grow the matte (no wrap-around) so the line sits just outside the body
            g = d.copy()
            g[1:] |= d[:-1]; g[:-1] |= d[1:]; g[:, 1:] |= d[:, :-1]; g[:, :-1] |= d[:, 1:]
            d = g
        pts = _trace(d)
        if len(pts) < 20:
            out.append(''); continue
        p = np.array(pts[::2], float)
        ker = np.ones(5) / 5                                 # smooth (wrap around)
        p = np.stack([np.convolve(np.r_[p[-2:, j], p[:, j], p[:2, j]], ker, 'valid') for j in (0, 1)], 1)
        p = p * sc + sc / 2
        p += np.array([[rr.uniform(-2, 2), rr.uniform(-2, 2)] for _ in range(len(p))])
        e = sc * 1.5                                         # never draw along the edges of the frame
        keep = (p[:, 1] < H - e) & (p[:, 1] > e) & (p[:, 0] > e) & (p[:, 0] < W - e)
        segs, cur = [], []
        for q, kp in zip(p, keep):
            if kp:
                cur.append(q)
            elif cur:
                segs.append(cur); cur = []
        if cur:
            segs.append(cur)
        dd = ' '.join('M' + ' L'.join(f'{x:.0f},{y:.0f}' for x, y in s) for s in segs if len(s) > 3)
        out.append(dd)
    return out


def head_boxes(cut, W, H, dur, fps=8):
    """Per 1/fps s: (centre x, head top, head left, head right, chin) in frame pixels, measured on the matte, or None."""
    import numpy as np
    masks, sc = _masks(cut, W, H, dur, fps)
    out = []
    for m in masks:
        h, w = m.shape
        rows = np.where(m.sum(1) > 2)[0]
        if m.mean() < 0.04 or not len(rows):
            out.append(None); continue
        top = rows[0]
        band = m[top + int(h * 0.03):top + int(h * 0.10)]
        cols = np.where(band.any(0))[0] if band.size else np.array([])
        if not len(cols):
            out.append(None); continue
        widths = band.sum(1); hw = float(np.median(widths[widths > 0])) if (widths > 0).any() else w * 0.2
        cx = float(cols.mean())
        x0, x1 = cx - hw / 2, cx + hw / 2
        out.append([round(cx * sc), round(top * sc), round(x0 * sc), round(x1 * sc), round((top + hw * 1.35) * sc)])
    return out


# ---------------------------------------------------------------- planner: the Paper Cut editor brain mapped to camera moves and doodles

def plan(tl, dur, trk, W, H, words=None, rolls=()):
    P = papercut.plan(tl, dur, trk, W, H, 'kraft', words, rolls)
    in_roll = lambda b: sum(max(0, min(b['t1'], z) - max(b['t0'], a)) for a, z in rolls) > (b['t1'] - b['t0']) * 0.5
    cam = {'card': 'push', 'sticker': 'outline', 'full': 'push'}
    trans = {'scissors': 'whip', 'stack': 'zoomcut', 'cut': 'cut'}
    beats = [dict(t0=b['t0'], t1=b['t1'], cam='wide' if in_roll(b) else cam[b['scene']], **{'in': trans.get(b.get('in'), 'cut')}) for b in P['beats']]
    ws = tl['words']
    hero_t = [w['t0'] for w in P['words']]
    punches = [dict(t=round(t - 0.05, 3), t1=round(min(t + 1.2, dur - 0.1), 3), zoom=1.28) for t in hero_t]
    out_words = [dict(text=w['text'], t0=w['t0'], t1=w['t1'], place='behind' if w['place'] == 'behind' else 'side') for w in P['words']]
    doodles, last = [], -9.0
    busy = [(w['t0'] - 0.2, w['t1']) for w in out_words if w['place'] == 'side']
    for w in ws:
        lc = clean(w['w']).lower()
        name = next((n for n, keys in DOODLE_WORDS.items() if lc in keys), None)
        if not name or w['t0'] - last < 2.6 or w['t0'] > dur - 0.8 or any(a <= w['t0'] <= z for a, z in busy):
            continue
        if any(a - 0.1 <= w['t0'] <= z for a, z in rolls):
            continue
        doodles.append(dict(name=name, t0=round(max(w['t0'] - 0.05, 0), 3), t1=round(min(w['t0'] + 1.9, dur - 0.05), 3)))
        last = w['t0']
    return dict(captions=True, beats=beats, punches=punches, words=out_words, doodles=doodles)


# ---------------------------------------------------------------- builder

def build(r, replan=False, captions=True, words=None, palette=None):
    from .fx3d import track
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    trk_f = f'{b}/track.json'
    if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm') or len(json.load(open(trk_f))[0]) < 5:
        json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
    trk = json.load(open(trk_f))
    rf = f'{b}/broll.json'
    if not os.path.exists(rf) or os.path.getmtime(rf) < os.path.getmtime(f'{A}/cutout.webm'):
        json.dump(papercut.rolls_from(f'{A}/cutout.webm', W, H, dur), open(rf, 'w'))
    rolls = json.load(open(rf))
    pf = f'{b}/plan_doodle.json'
    if replan or words or not os.path.exists(pf):
        json.dump(plan(tl, dur, trk, W, H, words, rolls), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    port = H > W; k = W / 1080 if port else H / 1080
    snd = papercut.library_sounds(A, SFX.write_all(A), SOUNDS, 'doodle')
    cue = lambda name, i, length, vol: papercut.cue(snd, name, i, length, vol) if name in snd else None
    beats = sorted(P['beats'], key=lambda x: x['t0'])
    head = lambda t: min(trk, key=lambda row: abs(row[0] - t))
    face = lambda t: (head(t)[1], (head(t)[2] + head(t)[4]) / 2)          # face centre (x, y) in frame pixels
    sw = max(4, round(11 * k))
    fnt = hand_font(A)
    css = (f'      @font-face {{ font-family:"DoodleHand"; src:url("{fnt}"); }}\n' if fnt else '') + f'''      .layer {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #camera {{ transform-origin:0 0; }}
      #whip {{ transform-origin:50% 45%; }}
      #cam, #cut {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; }}
      .ink {{ fill:none; stroke:{INK}; stroke-width:{sw}px; stroke-linecap:round; stroke-linejoin:round;
              filter:drop-shadow(0 {round(3 * k)}px {round(6 * k)}px rgba(0,0,0,.45)); }}
      .ink.acc {{ stroke:{ACCENT}; }}
      .ink.dd {{ stroke-width:inherit; }}
      .hand {{ position:absolute; font-family:{FONT}; color:{INK}; line-height:1; white-space:nowrap;
               text-shadow:0 {round(4 * k)}px {round(14 * k)}px rgba(0,0,0,.5); }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.86)} text-align:center;
              font-family:{FONT}; font-size:{round((84 if port else 64) * k)}px; line-height:1.15; color:#fff;
              text-shadow:0 {round(3 * k)}px 0 rgba(0,0,0,.55), 0 {round(6 * k)}px {round(18 * k)}px rgba(0,0,0,.5); }}
      .cap .w {{ display:inline-block; opacity:0; margin:0 0.08em; position:relative; }}
      .cap .w.k:before {{ content:""; position:absolute; left:-6%; right:-6%; bottom:6%; height:42%; background:{ACCENT}; opacity:.85; z-index:-1;
                          border-radius:40% 60% 50% 45%; transform:rotate(-2deg) scaleX(var(--s, 0)); transform-origin:0 50%; }}
      .cap .w.k {{ color:#141414; text-shadow:none; }}'''
    body = ['      <div id="whip" class="layer" data-layout-allow-overflow data-layout-allow-overlap>',
            '      <div id="camera" class="layer" data-layout-allow-overflow data-layout-allow-overlap>',
            f'      <video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>']
    js, late, sounds = ['tl.set("#camera", {transformOrigin:"0 0", scale:1, x:0, y:0}, 0);'], [], []

    # --- the camera
    def cam_to(t, s, fx, fy, d, ease='power2.inOut'):
        x = min(0, max(W * (1 - s), fx * (1 - s) + (W / 2 - fx) * (s - 1) * 0.5))
        y = min(0, max(H * (1 - s), fy * (1 - s) + (H * 0.42 - fy) * (s - 1) * 0.5))
        if d <= 0:
            return f'tl.set("#camera", {{scale:{s:.3f}, x:{x:.0f}, y:{y:.0f}}}, {t:.3f});'
        return f'tl.to("#camera", {{scale:{s:.3f}, x:{x:.0f}, y:{y:.0f}, duration:{d:.3f}, ease:"{ease}"}}, {t:.3f});'

    base = {}
    for i, bt in enumerate(beats):
        a, z = bt['t0'], bt['t1']
        fx, fy = face(a + 0.3)
        s0 = {'wide': 1.0, 'push': 1.0 if i % 2 == 0 else 1.12, 'outline': 1.0}[bt['cam']]
        if bt.get('in') == 'zoomcut' and bt['cam'] != 'wide':
            s0 = 1.18 if i % 2 else 1.06
        base[i] = s0
        js.append(cam_to(a, s0, fx, fy, 0))
        if bt['cam'] in ('push', 'outline') and z - a > 1.2:        # a slow push-in across the beat
            fx2, fy2 = face((a + z) / 2)
            js.append(cam_to(a + 0.02, s0 + 0.07, fx2, fy2, z - a - 0.05, 'sine.inOut'))
        if bt.get('in') == 'whip' and i > 0:                         # whip pan: the old shot flies out, the new one flies in
            js += [f'tl.fromTo("#whip", {{x:0, filter:"blur(0px)"}}, {{x:{-W * 0.4:.0f}, filter:"blur({round(24 * k)}px)", duration:0.12, ease:"power2.in", immediateRender:false}}, {a - 0.12:.3f});',
                   f'tl.fromTo("#whip", {{x:{W * 0.4:.0f}, filter:"blur({round(24 * k)}px)"}}, {{x:0, filter:"blur(0px)", duration:0.2, ease:"power3.out", immediateRender:false}}, {a:.3f});']
            c = cue('whip', i, 0.8, 0.4)
            if c:
                sounds.append((a - 0.14, *c))
    # punch-ins on hero words (snap in, hold, ease out), plus a tiny shake on the hit
    for i, p in enumerate(P.get('punches', [])):
        fx, fy = face(p['t'] + 0.1)
        bi = next((j for j, bt in enumerate(beats) if bt['t0'] <= p['t'] < bt['t1']), 0)
        s1 = base.get(bi, 1.0) + (p.get('zoom', 1.28) - 1)
        js += [cam_to(p['t'], s1, fx, fy, 0.14, 'power3.out'),
               f'tl.fromTo("#whip", {{rotation:0}}, {{rotation:0.8, duration:0.05, yoyo:true, repeat:3, ease:"sine.inOut", immediateRender:false}}, {p["t"] + 0.12:.3f});',
               f'tl.set("#whip", {{rotation:0}}, {p["t"] + 0.34:.3f});',
               cam_to(p['t1'], base.get(bi, 1.0) + 0.04, fx, fy, 0.4, 'power2.inOut')]

    # --- handwritten hero words (behind the head between clip and cutout, or beside the head with an arrow)
    for i, wd in enumerate(P.get('words', [])):
        a, z = wd['t0'], wd['t1']
        n = max(len(wd['text']), 1)
        _, hx, ht, _, hn = head(a + 0.3)
        if wd.get('place') == 'behind':
            fs = min(H * (0.15 if port else 0.24), W * 0.92 / (n * 0.74))
            top = safe_top(W, H, max(ht - fs * 0.55, H * 0.02))
            body.append(f'      <div id="hw{i}" class="clip hand" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{3 + i % 2}" '
                        f'style="left:0;width:{W}px;text-align:center;top:{top:.0f}px;font-size:{fs:.0f}px">{html.escape(wd["text"])}</div>')
            js += [f'tl.fromTo("#hw{i}", {{clipPath:"inset(0 100% 0 0)", rotation:-3}}, {{clipPath:"inset(0 0% 0 0)", rotation:-3, duration:0.4, ease:"power1.out"}}, {a:.3f});']
        else:
            fs = min((96 if port else 84) * k, W * 0.5 / (n * 0.55))
            side = 'L' if hx > W / 2 else 'R'
            x = W * 0.05 if side == 'L' else W * 0.95 - n * fs * 0.58
            y = safe_top(W, H, max(ht - fs * 0.2, H * 0.06))
            ax0, ax1 = (x + n * fs * 0.5, hx - W * 0.12) if side == 'L' else (x + n * fs * 0.08, hx + W * 0.12)
            late.append(f'      <div id="hw{i}" class="clip hand" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{30 + i % 2}" '
                        f'style="left:{x:.0f}px;top:{y:.0f}px;font-size:{fs:.0f}px;transform:rotate({-5 if side == "L" else 5}deg)">{html.escape(wd["text"])}</div>')
            ux0, ux1, uy = x, x + n * fs * 0.56, y + fs * 1.08
            late.append(f'      <svg id="hu{i}" class="clip" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{32 + i % 2}" width="{W}" height="{H}" '
                        f'style="position:absolute;left:0;top:0;overflow:visible">'
                        f'<path class="ink acc" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" d="M{ux0:.0f},{uy:.0f} C{(ux0 + ux1) / 2:.0f},{uy - fs * 0.16:.0f} {(ux0 + ux1) / 2:.0f},{uy + fs * 0.14:.0f} {ux1:.0f},{uy - fs * 0.05:.0f}"/>'
                        f'<path class="ink" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" d="M{ax0:.0f},{y + fs * 1.3:.0f} Q{(ax0 + ax1) / 2:.0f},{y + fs * 2.1:.0f} {ax1:.0f},{y + fs * 1.6:.0f} '
                        f'M{ax1 + (-1 if side == "L" else 1) * fs * 0.28:.0f},{y + fs * 1.35:.0f} L{ax1:.0f},{y + fs * 1.6:.0f} L{ax1 + (-1 if side == "L" else 1) * fs * 0.32:.0f},{y + fs * 1.86:.0f}"/></svg>')
            js += [f'tl.fromTo("#hw{i}", {{clipPath:"inset(0 100% 0 0)"}}, {{clipPath:"inset(0 0% 0 0)", duration:0.35, ease:"power1.out"}}, {a:.3f});',
                   f'tl.to("#hu{i} path", {{strokeDashoffset:0, duration:0.3, stagger:0.12, ease:"power1.out"}}, {a + 0.3:.3f});']
        if z < dur - 0.05:
            js.append(f'tl.to("#hw{i}{", #hu" + str(i) if wd.get("place") != "behind" else ""}", {{opacity:0, duration:0.15}}, {max(z - 0.15, a + 0.5):.3f});')
        js.append(f'boil("#hw{i}", {a + 0.4:.3f}, {z:.3f}, 1.2, {2 * k:.1f}, {21 + i});')
        c = cue('draw', i, 0.8, 0.35)
        if c:
            sounds.append((a, *c))
    body.append(f'      <video id="cut" class="clip" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="10" muted data-layout-allow-occlusion></video>')
    js.append('tl.set("#cut", {opacity:0}, 0);')
    for wd in P.get('words', []):
        if wd.get('place') == 'behind':
            js += [f'tl.set("#cut", {{opacity:1}}, {wd["t0"]:.3f});', f'tl.set("#cut", {{opacity:0}}, {wd["t1"]:.3f});']

    # --- the body outline on outline beats (traced from the cutout, 8 fps, drawn on)
    obeats = [bt for bt in beats if bt['cam'] == 'outline']
    if obeats:
        of = f'{b}/outline.json'
        if not os.path.exists(of) or os.path.getmtime(of) < os.path.getmtime(f'{A}/cutout.webm'):
            json.dump(outline_paths(f'{A}/cutout.webm', W, H, dur), open(of, 'w'))
        paths = json.load(open(of))
        for i, bt in enumerate(obeats):
            a, z = bt['t0'], bt['t1']
            f0 = int(a * 8)
            body.append(f'      <svg id="ol{i}" class="clip" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{12 + i % 2}" width="{W}" height="{H}" '
                        f'viewBox="0 0 {W} {H}" style="position:absolute;left:0;top:0;overflow:visible"><path class="ink" pathLength="100" stroke-dasharray="100" '
                        f'stroke-dashoffset="100" d="{paths[min(f0, len(paths) - 1)] if paths else ""}"/></svg>')
            js.append(f'tl.to("#ol{i} path", {{strokeDashoffset:0, duration:0.6, ease:"power1.inOut"}}, {a + 0.05:.3f});')
            for f in range(f0 + 1, min(int(z * 8), len(paths))):
                js.append(f'tl.set("#ol{i} path", {{attr:{{d:{json.dumps(paths[f])}}}}}, {f / 8:.3f});')
            c = cue('circle', i, 1.0, 0.3)
            if c:
                sounds.append((a + 0.05, *c))

    # --- doodles around the head (in camera space, so they zoom with the shot)
    hb_f = f'{b}/heads.json'
    if P.get('doodles') and (not os.path.exists(hb_f) or os.path.getmtime(hb_f) < os.path.getmtime(f'{A}/cutout.webm')):
        json.dump(head_boxes(f'{A}/cutout.webm', W, H, dur), open(hb_f, 'w'))
    hbox = json.load(open(hb_f)) if os.path.exists(hb_f) else []
    def headbox(t):
        f = min(int(t * 8), len(hbox) - 1) if hbox else -1
        if f >= 0 and hbox[f]:
            return hbox[f]
        _, hx, ht, _, hn = head(t)
        return [hx, ht, hx - W * 0.14, hx + W * 0.14, ht + W * 0.36]
    for i, dd in enumerate(P.get('doodles', [])):
        if dd['name'] not in DOODLES:
            continue
        strokes, anchor = DOODLES[dd['name']]
        a, z = dd['t0'], dd['t1']
        cx, top, x0, x1, chin = headbox(a + 0.2)
        hwid = x1 - x0
        size = min(max(W * 0.2, hwid * 0.5), W * 0.3)
        fits = lambda x, y: x >= W * 0.01 and x + size <= W * 0.99 and y >= H * 0.01
        cand = {'top': [(cx - size / 2, top - size * 1.02)],
                'sides': [(x0 - size * 1.05, top + hwid * 0.15), (x1 + size * 0.05, top - hwid * 0.05)],
                'point': [(x1 + size * 0.05, top + hwid * 0.45)] if cx < W / 2 else [(x0 - size * 1.05, top + hwid * 0.45)]}[anchor]
        spots = [(x, y) for x, y in cand if fits(x, y)]
        if not spots:                                       # no room where it belongs: the emptier side, high up
            spots = [(W * 0.04, max(top - size * 0.3, H * 0.03))] if cx > W / 2 else [(W * 0.96 - size, max(top - size * 0.3, H * 0.03))]
        for j, (x, y) in enumerate(spots):
            flip = ' transform="translate(100,0) scale(-1,1)"' if anchor == 'point' and hx >= W / 2 else ''
            rot = random.Random(i * 7 + j).uniform(-12, 12)
            cls = 'ink dd acc' if dd['name'] in ('crown', 'halo', 'bulb', 'star', 'dollar', 'lightning') else 'ink dd'
            body.append(f'      <svg id="dd{i}_{j}" class="clip" data-start="{a + j * 0.12:.3f}" data-duration="{z - a - j * 0.12:.3f}" data-track-index="{14 + (i * 2 + j) % 4}" '
                        f'viewBox="0 0 100 100" style="position:absolute;left:{x:.0f}px;top:{y:.0f}px;width:{size:.0f}px;height:{size:.0f}px;overflow:visible;'
                        f'transform:rotate({rot:.0f}deg);stroke-width:{sw * 100 / size:.2f}px">'
                        f'<g{flip}>' + ''.join(f'<path class="{cls}" pathLength="100" stroke-dasharray="100" stroke-dashoffset="100" d="{d}"/>' for d in strokes) + '</g></svg>')
            js += [f'tl.to("#dd{i}_{j} path", {{strokeDashoffset:0, duration:0.32, stagger:0.08, ease:"power1.out"}}, {a + j * 0.12:.3f});',
                   f'boil("#dd{i}_{j}", {a + j * 0.12 + 0.35:.3f}, {z:.3f}, 4, {3 * k:.1f}, {40 + i * 3 + j});',
                   f'tl.to("#dd{i}_{j}", {{opacity:0, scale:0.8, duration:0.15}}, {z - 0.15:.3f});']
        c = cue('draw', i + 1, 0.7, 0.3)
        if c:
            sounds.append((a, *c))
    body.append('      </div>')
    body.append('      </div>')

    # --- marker captions (screen space)
    if P.get('captions', True) and captions and tl['words']:
        keys = {w['text'] for w in P.get('words', [])}
        gs = groups(tl['words'], max_words=3, max_chars=18)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.03) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, dur)
            if t1 - t0 < 0.08:
                continue
            spans = ' '.join(f'<span class="w{" k" if clean(w["w"]).upper() in keys else ""}" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())}</span>' for w in g)
            late.append(f'      <div id="cp{g_i}" class="clip cap" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{40 + g_i % 2}">{spans}</div>')
        js.append('document.querySelectorAll(".cap .w").forEach((w) => { const t = Math.max(+w.dataset.t - 0.03, 0);'
                  ' tl.fromTo(w, {opacity:0, y:12, scale:0.8}, {opacity:1, y:0, scale:1, duration:0.12, ease:"back.out(3)", immediateRender:false}, t);'
                  ' if (w.classList.contains("k")) tl.fromTo(w, {"--s":0}, {"--s":1, duration:0.25, ease:"power2.out", immediateRender:false}, t + 0.05); });')
        js.insert(0, 'document.querySelectorAll(".cap .w").forEach((w) => tl.set(w, {opacity:0}, 0));')
    body += late
    body.append('      ' + project.audio_tags(sounds, dur))
    helpers = ['function rnd(s){return function(){s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};}',
               'function boil(sel,t0,t1,deg,px,seed){const r=rnd(seed);for(let t=t0;t<t1;t+=1/8){tl.set(sel,{x:(r()-0.5)*2*px,y:(r()-0.5)*2*px},t);}}']
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), helpers + js), 'reelfx-doodle')
    log(f'doodle: {len(beats)} beats ({", ".join(bt["cam"] for bt in beats)}), {sum(1 for bt in beats if bt.get("in") == "whip")} whips, '
        f'{len(P.get("punches", []))} punch-ins, {len(P.get("words", []))} words, {len(P.get("doodles", []))} doodles')
    times = [0.5] + [bt['t0'] + 0.7 for bt in beats] + [bt['t0'] - 0.05 for bt in beats if bt.get('in') == 'whip'] \
            + [w['t0'] + 0.7 for w in P.get('words', [])] + [d['t0'] + 0.6 for d in P.get('doodles', [])] + [dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})


def ttc_extract(ttc, index, out):
    """Pull one font out of a TrueType collection (.ttc) into a standalone .ttf (the browser can't load .ttc)."""
    import struct
    data = open(ttc, 'rb').read()
    if data[:4] != b'ttcf':
        open(out, 'wb').write(data); return out
    n = struct.unpack('>I', data[8:12])[0]
    off = struct.unpack('>I', data[12 + 4 * min(index, n - 1):16 + 4 * min(index, n - 1)])[0]
    sfnt, num = data[off:off + 4], struct.unpack('>H', data[off + 4:off + 6])[0]
    recs = [struct.unpack('>4sIII', data[off + 12 + 16 * i:off + 28 + 16 * i]) for i in range(num)]
    head = bytearray(data[off:off + 12])
    body, pos = bytearray(), 12 + 16 * num
    table_dir = bytearray()
    for tag, chk, o, ln in recs:
        table_dir += struct.pack('>4sIII', tag, chk, pos + len(body), ln)
        body += data[o:o + ln] + b'\0' * ((4 - ln % 4) % 4)
    open(out, 'wb').write(bytes(head + table_dir + body))
    return out


def font_names(ttc):
    """Full names of the fonts in a collection, in order (from each 'name' table, name id 4)."""
    import struct
    data = open(ttc, 'rb').read()
    offs = [0] if data[:4] != b'ttcf' else [struct.unpack('>I', data[12 + 4 * i:16 + 4 * i])[0] for i in range(struct.unpack('>I', data[8:12])[0])]
    out = []
    for off in offs:
        num = struct.unpack('>H', data[off + 4:off + 6])[0]
        name = ''
        for i in range(num):
            tag, _, o, ln = struct.unpack('>4sIII', data[off + 12 + 16 * i:off + 28 + 16 * i])
            if tag == b'name':
                cnt, so = struct.unpack('>HH', data[o + 2:o + 6])
                for r in range(cnt):
                    pid, eid, lid, nid, l, no = struct.unpack('>HHHHHH', data[o + 6 + 12 * r:o + 18 + 12 * r])
                    if nid == 4:
                        raw = data[o + so + no:o + so + no + l]
                        name = raw.decode('utf-16-be', 'ignore') if pid in (0, 3) else raw.decode('latin-1', 'ignore')
                        if pid == 3:
                            break
        out.append(name)
    return out


def hand_font(A):
    """Copy a handwriting font into the project (macOS Marker Felt Wide; falls back to Chalkboard / Noteworthy / Bradley Hand)."""
    os.makedirs(f'{A}/fonts', exist_ok=True)
    dst = f'{A}/fonts/DoodleHand.ttf'
    if os.path.exists(dst):
        return 'assets/fonts/DoodleHand.ttf'
    for f, want in (('/System/Library/Fonts/Supplemental/MarkerFelt.ttc', 'Wide'), ('/System/Library/Fonts/MarkerFelt.ttc', 'Wide'),
                    ('/System/Library/Fonts/Supplemental/ChalkboardSE.ttc', 'Bold'), ('/System/Library/Fonts/Noteworthy.ttc', 'Bold'),
                    ('/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf', '')):
        if os.path.exists(f):
            names = font_names(f)
            idx = next((i for i, n in enumerate(names) if want in n), 0)
            ttc_extract(f, idx, dst)
            log(f'doodle: handwriting font {names[idx] if names else os.path.basename(f)}')
            return 'assets/fonts/DoodleHand.ttf'
    return None
