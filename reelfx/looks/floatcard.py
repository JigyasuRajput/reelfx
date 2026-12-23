"""FLOAT look: your clip in a glass frame that floats and moves through colour, with 3D glass words.

- the clip plays in a rounded glass frame (thin bright edge, soft shadow) that floats in 3D: it drifts, tilts and slides
  to a new spot on every new chapter, with a light sheen sweeping across the glass when it moves
- behind it a living gradient: soft colour blobs drifting over a deep base, starting green; on each chapter
  (a sentence start ~5.5 s after the last change) a new colour wipes in from the frame (green -> ocean -> sunset -> violet)
- hero words: the frame steps back and the word flies in as 3D GLASS type in the free space (stacked layers with real
  depth, a clear gradient face, a light sweep, a coloured glow), turns slowly, then tips away
- clean captions under the frame, the spoken word lit in the scene colour
- no cutout, so it renders fast

Plan (editable): <work>/build/plan_float.json - "scenes" (t, look), "heroes" (t0, t1, text), "poses" (t, x, y, ry, rx, rz, s):
x/y are fractions of the frame size, ry/rx/rz degrees, s scale. Move the frame anywhere by editing a pose.
Delete it or pass --replan to regenerate."""
import html, json, os, subprocess
from .. import mine, project, sfx as SFX, brain
from ..util import log
from .common import clean, groups
from ..safezone import cap_box

LOOKS = {   # base gradient (top, bottom) + three drifting blobs + accent for words and the lit caption word
    'green': dict(base=('#03140c', '#0a3a22'), blobs=('#1fd17a', '#b6ff5c', '#0a9f7a'), accent='#b6ff5c'),
    'ocean': dict(base=('#040a1f', '#0a1f4d'), blobs=('#2e6bff', '#19d3ff', '#7a5cff'), accent='#7fe3ff'),
    'sunset': dict(base=('#1c0805', '#4a1406'), blobs=('#ff6a2b', '#ffc14d', '#ff3d7f'), accent='#ffd27a'),
    'violet': dict(base=('#0c0620', '#25104d'), blobs=('#9b5cff', '#ff5cf0', '#5c8bff'), accent='#e2b8ff'),
}
ORDER = ['green', 'ocean', 'sunset', 'violet']
SOUNDS = {'whoosh': ['swoosh', 'whoosh'], 'pop': ['pop', 'bubble']}
# chapter poses: where the frame floats to (x, y as a fraction of the frame size; degrees; scale)
POSES = [dict(x=0, y=0, ry=-6, rx=3, rz=-1.2, s=1), dict(x=-0.06, y=-0.02, ry=12, rx=2, rz=1.5, s=0.97),
         dict(x=0.06, y=0.01, ry=-13, rx=-2, rz=-1.8, s=0.98), dict(x=0, y=-0.03, ry=4, rx=6, rz=0.8, s=1.02)]


def plan(tl, dur, words=None, port=True):
    ws = tl['words']
    S = brain.sentences(ws) if ws else []
    # a new colour on a sentence start ~5.5 s after the last change, or at a natural pause after ~6.5 s (run-on talkers)
    starts = {round(s[0]['t0'], 3) for s in S[1:]}
    pauses = {round(ws[i]['t0'], 3) for i in range(1, len(ws)) if ws[i]['t0'] - ws[i - 1]['t1'] > 0.22}
    scenes = [dict(t=0.0, look=ORDER[0])]
    every = {round(w['t0'], 3) for w in ws}
    for t in sorted(starts | pauses | every):
        gap = t - scenes[-1]['t']
        if t < dur - 2.5 and ((t in starts and gap > 5.5) or (t in pauses and gap > 6.0) or gap > 7.5):
            scenes.append(dict(t=round(t - 0.1, 3), look=ORDER[len(scenes) % len(ORDER)]))
    # hero words: yours (every place they're said) or the editor brain's, one every ~3.5 s at most
    if words:
        want = {clean(w).upper() for w in words}
        cand = [(w['t0'], clean(w['w']).upper()) for w in ws if clean(w['w']).upper() in want]
    else:
        cand = [(h['t'], h['word']) for h in (brain.analyze(ws, dur)['heroes'] if ws else [])]
    heroes = []
    for t, w in sorted(cand):
        if not w or t < 0.8 or t > dur - 1.6 or (heroes and t - heroes[-1]['t0'] < 3.5):
            continue
        heroes.append(dict(t0=round(t - 0.08, 3), t1=0, text=w))
    for i, h in enumerate(heroes):
        nxt = heroes[i + 1]['t0'] - 0.35 if i + 1 < len(heroes) else dur - 0.2
        h['t1'] = round(min(h['t0'] + 2.4, nxt), 3)
    heroes = [h for h in heroes if h['t1'] - h['t0'] > 1.0]
    # poses: a new spot on every chapter, and a step back (out of the word's way) on every hero word
    chap = [dict(t=0.0, **POSES[0])] + [dict(t=sc['t'], **POSES[i % len(POSES)]) for i, sc in enumerate(scenes[1:], 1)]
    # a chapter move never happens while a glass word is up: the frame takes that spot when the word leaves
    poses = [p for p in chap if not any(h['t0'] - 0.3 < p['t'] < h['t1'] for h in heroes)]
    for i, h in enumerate(heroes):
        base = max((p for p in chap if p['t'] <= h['t1']), key=lambda p: p['t'])
        side = 1 if i % 2 == 0 else -1
        step = dict(x=0, y=0.1, ry=-4 * side, rx=8, rz=side * 1.0, s=0.8) if port else dict(x=0.3 * side, y=0.02, ry=-16 * side, rx=2, rz=0, s=0.86)
        poses.append(dict(t=h['t0'] - 0.12, hero=True, **step))
        back = {k: base[k] for k in ('x', 'y', 'ry', 'rx', 'rz', 's')}
        poses.append(dict(t=h['t1'] - 0.1, **back))
    poses.sort(key=lambda p: p['t'])
    return dict(scenes=scenes, heroes=heroes, poses=poses)


def build(r, replan=False, captions=True, words=None):
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    port = H >= W
    pf = f'{b}/plan_float.json'
    if replan or words or not os.path.exists(pf):
        json.dump(plan(tl, dur, words, port), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = json.load(open(pf))
    if 'focus' not in P:                               # where the speaker sits in a wide clip (the frame crops round them)
        P['focus'] = 0.5
        try:
            from ..prep import speaker_x
            from ..util import probe
            if probe(r['src'])['w'] > probe(r['src'])['h']:
                keys = speaker_x(r['src'], b, probe(r['src']))
                if keys:
                    P['focus'] = round(sorted(x for _, x, _ in keys)[len(keys) // 2], 3)
        except Exception:
            pass
        json.dump(P, open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(P, work)
    k = min(W, H) / 1080
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'float')
    # the frame: a 4:5 glass card in portrait, as big as leaves room for captions; centred a little high
    fh = H * (0.5 if port else 0.78); fw = fh * 0.8
    if fw > W * 0.82:
        fw = W * 0.82; fh = fw / 0.8
    fx, fy = (W - fw) / 2, H * (0.415 if port else 0.47) - fh / 2
    rad = round(44 * k)
    cap_top = round(fy + fh + H * 0.045) if port else round(H * 0.86)
    css = [f'''      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}
      .scene {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; }}
      .blob {{ position:absolute; border-radius:50%; }}
      #persp {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; perspective:{round(1800 * k)}px; z-index:10; }}
      #card {{ position:absolute; left:{fx:.0f}px; top:{fy:.0f}px; width:{fw:.0f}px; height:{fh:.0f}px; border-radius:{rad}px; overflow:hidden;
               box-shadow:0 {round(40 * k)}px {round(110 * k)}px rgba(0,0,0,.55), 0 0 0 {max(2, round(3 * k))}px rgba(255,255,255,.55),
                          inset 0 0 0 {max(1, round(2 * k))}px rgba(255,255,255,.25); transform-origin:50% 50%; }}
      #cam {{ position:absolute; left:0; top:0; width:100%; height:100%; object-fit:cover; object-position:{P.get("focus", 0.5) * 100:.0f}% 35%; }}
      #edge {{ position:absolute; inset:0; border-radius:{rad}px; pointer-events:none;
               background:linear-gradient(160deg, rgba(255,255,255,.22), rgba(255,255,255,0) 26%, rgba(255,255,255,0) 74%, rgba(255,255,255,.12)); }}
      #sheen {{ position:absolute; top:-20%; left:0; width:45%; height:140%; pointer-events:none; opacity:0;
                background:linear-gradient(100deg, rgba(255,255,255,0), rgba(255,255,255,.38) 50%, rgba(255,255,255,0)); }}
      .gw {{ position:absolute; left:0; width:{W}px; text-align:center; z-index:{14 if port else 8}; perspective:{round(1400 * k)}px; }}
      .gw .stack {{ position:relative; display:inline-block; transform-style:preserve-3d; }}
      .gw .ly {{ position:absolute; left:0; top:0; white-space:nowrap; font-family:"Unbounded", sans-serif; font-weight:900; line-height:1; letter-spacing:-0.02em; }}
      .gw .face {{ position:relative; white-space:nowrap; font-family:"Unbounded", sans-serif; font-weight:900; line-height:1; letter-spacing:-0.02em;
                   background:linear-gradient(115deg, rgba(255,255,255,.95) 0%, rgba(255,255,255,.35) 32%, rgba(255,255,255,.9) 46%, rgba(255,255,255,.28) 62%, rgba(255,255,255,.75) 100%);
                   background-size:260% 100%; background-position:100% 0; -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent; }}
      .cap {{ position:absolute; {cap_box(W, H, cap_top)} text-align:center; z-index:20;
              font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round(58 * k)}px; line-height:1.12; color:rgba(255,255,255,.55);
              text-shadow:0 {round(3 * k)}px {round(18 * k)}px rgba(0,0,0,.55); }}
      .cap .w {{ display:inline-block; margin:0 0.12em; }}
      #grain {{ position:absolute; inset:-50%; opacity:0.06; mix-blend-mode:overlay; pointer-events:none; z-index:30;
        background:url("data:image/svg+xml,%3Csvg viewBox='0 0 256 256' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E"); }}''']
    body, js, sounds = [], [], []
    # ---- the living gradient, one scene per chapter (each wipes in from the frame)
    ox, oy = (fx + fw / 2) / W * 100, (fy + fh / 2) / H * 100
    for i, sc in enumerate(P['scenes']):
        L = LOOKS.get(sc['look'], LOOKS['green'])
        a = sc['t']; d = dur - a
        blobs = ''
        for j, c in enumerate(L['blobs']):
            sz = round(W * (1.05, 0.85, 0.95)[j])
            bx, by = (-0.25, 0.55, 0.1)[j] * W, (-0.1, 0.25, 0.62)[j] * H
            blobs += (f'<div class="blob" id="s{i}b{j}" style="left:{bx:.0f}px;top:{by:.0f}px;width:{sz}px;height:{sz}px;'
                      f'background:radial-gradient(circle, {c}cc 0%, {c}55 38%, {c}00 70%)"></div>')
            dx, dy = ((0.22, 0.12), (-0.25, 0.18), (0.2, -0.2))[j]
            js.append(f'tl.fromTo("#s{i}b{j}", {{x:0, y:0, scale:1}}, {{x:{dx * W:.0f}, y:{dy * H:.0f}, scale:{(1.25, 0.85, 1.15)[j]}, duration:{max(d, 0.5):.3f}, ease:"sine.inOut"}}, {a:.3f});')
        body.append(f'      <div id="sc{i}" class="clip scene" data-start="{a:.3f}" data-duration="{d:.3f}" data-track-index="{1 + i}" '
                    f'style="background:linear-gradient(180deg, {L["base"][0]}, {L["base"][1]})">{blobs}</div>')
        if i:
            js.append(f'tl.fromTo("#sc{i}", {{clipPath:"circle(0% at {ox:.0f}% {oy:.0f}%)"}}, {{clipPath:"circle(150% at {ox:.0f}% {oy:.0f}%)", duration:0.9, ease:"power3.inOut", immediateRender:false}}, {a:.3f});')
            sounds.append((max(a - 0.05, 0),) + cue(lib, 'whoosh', i, 0.8, 0.3))
    # ---- the floating glass frame
    body.append(f'      <div id="persp"><div id="card">'
                f'<video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="10" data-has-audio="true"></video>'
                f'<div id="edge"></div><div id="sheen"></div></div></div>')
    p0 = P['poses'][0]
    js.append(f'tl.fromTo("#card", {{x:0, y:{fh * 0.25:.0f}, rotationY:-28, rotationX:18, rotation:-4, scale:0.6, opacity:0}}, '
              f'{{x:{p0["x"] * fw:.0f}, y:{p0["y"] * fh:.0f}, rotationY:{p0["ry"]}, rotationX:{p0["rx"]}, rotation:{p0["rz"]}, scale:{p0["s"]}, opacity:1, duration:0.9, ease:"power3.out"}}, 0);')
    sounds.append((0.0,) + cue(lib, 'whoosh', 0, 0.8, 0.3))
    for i, p in enumerate(P['poses'][1:], 1):
        nxt = P['poses'][i + 1]['t'] if i + 1 < len(P['poses']) else dur
        mv = 0.55 if p.get('hero') else 0.8
        js.append(f'tl.to("#card", {{x:{p["x"] * fw:.0f}, y:{p["y"] * fh:.0f}, rotationY:{p["ry"]}, rotationX:{p["rx"]}, rotation:{p["rz"]}, scale:{p["s"]}, duration:{mv}, ease:"power3.inOut"}}, {p["t"]:.3f});')
        js.append(f'tl.fromTo("#sheen", {{x:{-0.6 * fw:.0f}, opacity:0.9}}, {{x:{1.6 * fw:.0f}, opacity:0.9, duration:{mv + 0.2:.2f}, ease:"power2.inOut", immediateRender:false}}, {p["t"]:.3f});')
        js.append(f'tl.set("#sheen", {{opacity:0}}, {p["t"] + mv + 0.2:.3f});')
        hold = nxt - p['t'] - mv
        if hold > 1.2 and not p.get('hero'):         # while it holds, the frame keeps floating: a slow drift and turn
            js.append(f'tl.to("#card", {{y:"-={round(14 * k)}", rotationY:"+={2.5 if i % 2 else -2.5}", duration:{hold:.3f}, ease:"sine.inOut"}}, {p["t"] + mv:.3f});')
    # ---- 3D glass words
    for i, h in enumerate(P['heroes']):
        a, z = h['t0'], h['t1']
        L = LOOKS.get(max((s for s in P['scenes'] if s['t'] <= a), key=lambda s: s['t'])['look'], LOOKS['green'])
        txt = html.escape(h['text'])
        avail = W * (0.86 if port else 0.42)
        fs = round(min(H * (0.105 if port else 0.15), avail / (max(len(h['text']), 2) * 0.98)))
        if port:
            top = round(max(H * 0.125, fy + fh * 0.1 - fs * 1.15 + H * 0.02))
            left_style = ''
        else:
            side = 1 if i % 2 == 0 else -1           # the frame slides to one side, the word takes the other
            top = round(H * 0.42 - fs / 2)
            left_style = f'left:{0 if side > 0 else W // 2}px;width:{W // 2}px;'
        layers = ''.join(f'<span class="ly" style="color:{L["accent"]}{max(0x10, 0x48 - j * 8):02x};transform:translateZ({-(j + 1) * max(2, round(3.2 * k))}px)">{txt}</span>'
                         for j in range(7))
        glow = f'<span class="ly" style="color:{L["accent"]};opacity:.55;filter:blur({round(26 * k)}px);transform:translateZ({-round(30 * k)}px)">{txt}</span>'
        body.append(f'      <div id="g{i}" class="clip gw" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{40 + i % 2}" style="top:{top}px;{left_style}">'
                    f'<div class="stack" style="font-size:{fs}px">{glow}{layers}<span class="face" style="filter:drop-shadow(0 0 {max(1, round(2 * k))}px rgba(255,255,255,.55)) '
                    f'drop-shadow(0 {round(10 * k)}px {round(24 * k)}px rgba(0,0,0,.35))">{txt}</span></div></div>')
        js += [f'tl.fromTo("#g{i} .stack", {{rotationX:-78, rotationY:{-30 if i % 2 else 30}, z:{-round(500 * k)}, y:{round(60 * k)}, opacity:0}}, '
               f'{{rotationX:-8, rotationY:{-6 if i % 2 else 6}, z:0, y:0, opacity:1, duration:0.7, ease:"back.out(1.4)"}}, {a + 0.05:.3f});',
               f'tl.to("#g{i} .stack", {{rotationY:{6 if i % 2 else -6}, rotationX:6, duration:{max(z - a - 1.05, 0.3):.3f}, ease:"sine.inOut"}}, {a + 0.75:.3f});',
               f'tl.fromTo("#g{i} .face", {{backgroundPosition:"100% 0"}}, {{backgroundPosition:"0% 0", duration:1.1, ease:"power2.inOut"}}, {a + 0.35:.3f});',
               f'tl.to("#g{i} .stack", {{rotationX:70, z:{-round(300 * k)}, opacity:0, duration:0.35, ease:"power2.in"}}, {z - 0.35:.3f});']
        sounds.append((max(a - 0.04, 0),) + cue(lib, 'whoosh', i + 3, 0.7, 0.28))
        sounds.append((a + 0.5,) + cue(lib, 'pop', i, 0.4, 0.18))
    # the word sizes above are estimates (Unbounded is wide): once the font is in, shrink any word wider than its space
    js.append(f'document.fonts.ready.then(() => document.querySelectorAll(".gw .stack").forEach((s) => {{ const f = s.querySelector(".face"); '
              f'const w = f.scrollWidth, max = {W * (0.9 if port else 0.46):.0f}; if (w > max) s.style.fontSize = Math.floor(parseFloat(s.style.fontSize) * max / w) + "px"; }}));')
    # ---- captions: the spoken word lights up in the scene colour
    if captions:
        gs = groups(tl['words'], max_words=4, max_chars=22)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
            acc = LOOKS.get(max((s for s in P['scenes'] if s['t'] <= t0), key=lambda s: s['t'])['look'], LOOKS['green'])['accent']
            spans = ''.join(f'<span class="w" id="c{g_i}w{j}">{html.escape(w["w"].strip())}</span>' for j, w in enumerate(g))
            body.append(f'      <div id="c{g_i}" class="clip cap" data-start="{max(t0 - 0.05, 0):.3f}" data-duration="{max(t1 - t0 + 0.05, 0.1):.3f}" data-track-index="{50 + g_i % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#c{g_i}", {{y:{round(18 * k)}, opacity:0}}, {{y:0, opacity:1, duration:0.18, ease:"power2.out"}}, {max(t0 - 0.05, 0):.3f});')
            for j, w in enumerate(g):
                js.append(f'tl.to("#c{g_i}w{j}", {{color:"{acc}", duration:0.06}}, {w["t0"]:.3f});')
                js.append(f'tl.to("#c{g_i}w{j}", {{color:"#ffffff", duration:0.12}}, {max(w["t1"], w["t0"] + 0.12):.3f});')
    body.append(f'      <div id="grain" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="60"></div>')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, '\n'.join(css), '\n'.join(body), js), 'reelfx-float')
    log(f'float: {len(P["scenes"])} colour scenes ({", ".join(s["look"] for s in P["scenes"])}), {len(P["heroes"])} glass words '
        f'({", ".join(h["text"] for h in P["heroes"])}), {len(P["poses"])} frame moves')
    times = [1.0] + [h['t0'] + 0.9 for h in P['heroes'][:5]] + [s['t'] + 1.0 for s in P['scenes'][1:4]] + [dur - 0.4]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
