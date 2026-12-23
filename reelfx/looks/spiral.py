"""SPIRAL look: your own room stays as it is; you flicker in like a hologram, then 3D words land behind your head
with a flash while glowing 3D spiral lines wind round them, passing behind you and in front of you.

- intro: only YOU flicker (white-hot frames, colour-split ghosts, a jitter), the background stays still, then you settle
- hero words: big extruded 3D type (stacked depth layers, bright face, coloured glow) flies in from depth BEHIND your
  head and lands with a short flash (the face burns bright, a soft white flash on screen, then it settles and turns slowly)
- spiral lines: three glowing strands wind round the word like a helix and wave as they travel across the frame; the
  half of each turn that comes towards the camera is drawn in front of you, the half going away behind you
- clean captions, the spoken word lit in the accent colour
- needs the cutout (like Studio), so it renders slower than Float

Plan (editable): <work>/build/plan_spiral.json - "palette", "intro" (t0, t1), "heroes" (t0, t1, text, y = centre of the word
in px, or null to sit it on your head). Delete it or pass --replan to regenerate."""
import html, json, os
from .. import mine, project, sfx as SFX, brain
from ..util import log
from .common import clean, groups
from ..safezone import cap_box

PALETTES = {   # strand colours (3), accent for the lit caption word / glow, extrusion colour
    'ice':    dict(strands=('#7fe8ff', '#ffffff', '#5c8bff'), accent='#7fe8ff', depth='#0b3a5c'),
    'neon':   dict(strands=('#2ee6ff', '#ff4fd8', '#9b6bff'), accent='#ff7ae5', depth='#3a0f5c'),
    'gold':   dict(strands=('#ffd27a', '#ffffff', '#ff9a3d'), accent='#ffd27a', depth='#5c3a0b'),
    'lime':   dict(strands=('#b6ff5c', '#ffffff', '#1fd17a'), accent='#c8ff7a', depth='#1d4a0b'),
}
SOUNDS = {'glitch': ['glitch'], 'whoosh': ['swoosh', 'whoosh'], 'boom': ['cinematic impact', 'impact', 'boom']}
# the intro flicker: (time, state) - 'hot' white silhouette, 'c'/'m' colour-split ghost to one side, 'off' normal
FLICKER = [(0.00, 'hot'), (0.05, 'off'), (0.09, 'c'), (0.13, 'hot'), (0.16, 'm'), (0.21, 'off'), (0.30, 'hot'),
           (0.34, 'c'), (0.38, 'off'), (0.47, 'm'), (0.50, 'hot'), (0.55, 'off'), (0.66, 'c'), (0.69, 'off')]


def plan(tl, dur, words=None):
    ws = tl['words']
    if words:
        want = {clean(w).upper() for w in words}
        cand = [(w['t0'], clean(w['w']).upper()) for w in ws if clean(w['w']).upper() in want]
    else:
        cand = [(h['t'], h['word']) for h in (brain.analyze(ws, dur)['heroes'] if ws else [])]
    heroes = []
    for t, w in sorted(cand):
        if not w or t < 1.0 or t > dur - 1.4 or (heroes and t - heroes[-1]['t0'] < 3.2):
            continue
        heroes.append(dict(t0=round(t - 0.1, 3), t1=0, text=w, y=None))
    for i, h in enumerate(heroes):
        nxt = heroes[i + 1]['t0'] - 0.3 if i + 1 < len(heroes) else dur - 0.15
        h['t1'] = round(min(h['t0'] + 2.5, nxt), 3)
    heroes = [h for h in heroes if h['t1'] - h['t0'] > 1.0]
    for i, h in enumerate(heroes):                    # the spiral is the big moment: a few times, not on every word
        h['spiral'] = i % 2 == 0 and i // 2 < 3
    return dict(palette='ice', intro=dict(t0=0.0, t1=0.75), heroes=heroes)


def place(cut, h, fs, W, H, port, row):
    """-> (centre y of the word, in front?). Behind your head when enough of the word stays readable (at most a quarter
    covered), as close to the top of your head as that allows; otherwise in front of you, high up, clear of your face."""
    if h.get('y'):
        return h['y'], bool(h.get('front'))
    import numpy as np
    from ..prep import alpha_at
    a0, a1 = h['t0'] + 0.4, max(h['t1'] - 0.4, h['t0'] + 0.5)
    m, sc = None, 8
    for t in (a0, (a0 + a1) / 2, a1):
        al, sc = alpha_at(cut, t, W, H)
        m = al if m is None else np.maximum(m, al)
    tw = min(W * 0.92, max(len(h['text']), 2) * 0.52 * fs)
    x0, x1 = int((W - tw) / 2 / sc), int((W + tw) / 2 / sc)
    lo, hi = fs * 0.62 + H * (0.135 if port else 0.04), H * (0.6 if port else 0.6)
    best = None
    for cy in np.arange(lo, hi, H * 0.01):
        y0, y1 = int((cy - fs * 0.42) / sc), int((cy + fs * 0.42) / sc)
        cov = float(m[max(y0, 0):y1, x0:x1].mean()) if y1 > y0 else 1.0
        if cov <= 0.25:
            d = abs(cy - (row[2] + fs * 0.1))           # as near the top of the head as possible
            if best is None or d < best[0]:
                best = (d, float(cy))
    if best:
        return round(best[1], 1), False
    return round(lo, 1), True


def build(r, replan=False, captions=True, words=None, palette=None):
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    pf = f'{b}/plan_spiral.json'
    if replan or words or not os.path.exists(pf):
        json.dump(plan(tl, dur, words), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    if palette:
        P['palette'] = palette
    C = PALETTES.get(P.get('palette'), PALETTES['ice'])
    k = min(W, H) / 1080
    port = H >= W
    # where the head is (from the cutout), so the words sit just behind it
    from .fx3d import track
    trk_f = f'{b}/track_spiral.json'
    if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm'):
        json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
    trk = json.load(open(trk_f))
    head = lambda t: min(trk, key=lambda row: abs(row[0] - t))
    from .papercut import library_sounds, cue
    lib = library_sounds(A, SFX.write_all(A), SOUNDS, 'spiral')

    css = [f'''      .layer {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; pointer-events:none; }}
      #cutwrap {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; z-index:30; }}
      #cut {{ will-change:filter, transform; }}
      canvas.sp {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; pointer-events:none;
                   filter:drop-shadow(0 0 {round(9 * k)}px {C["accent"]}) drop-shadow(0 0 {round(22 * k)}px {C["accent"]}88); }}
      #spb {{ z-index:22; }} #spf {{ z-index:34; }}
      .hw {{ position:absolute; left:0; width:{W}px; text-align:center; z-index:24; perspective:{round(1300 * k)}px; }}
      .hw .stack {{ position:relative; display:inline-block; transform-style:preserve-3d; }}
      .hw .ly, .hw .face {{ white-space:nowrap; font-family:"Anton", sans-serif; line-height:1; letter-spacing:0.01em; text-transform:uppercase; }}
      .hw .ly {{ position:absolute; left:0; top:0; }}
      .hw .face {{ position:relative; color:#fff;
                   background:linear-gradient(180deg, #ffffff 0%, #ffffff 45%, {C["accent"]} 100%); -webkit-background-clip:text; background-clip:text;
                   -webkit-text-fill-color:transparent; }}
      #flash {{ position:absolute; inset:0; background:radial-gradient(circle at 50% 30%, #ffffff, {C["accent"]}66 55%, transparent 80%);
                opacity:0; z-index:40; mix-blend-mode:screen; pointer-events:none; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.82)} text-align:center; z-index:50;
              font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round((60 if port else 52) * k)}px; line-height:1.12; color:#fff;
              text-shadow:0 {round(3 * k)}px {round(16 * k)}px rgba(0,0,0,.7), 0 0 {round(2 * k)}px rgba(0,0,0,.9); }}
      .cap .w {{ display:inline-block; margin:0 0.12em; }}''']
    body, js, sounds = [], [], []
    # ---- your own footage, untouched
    body.append(f'      <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="1" data-has-audio="true"></video>')
    # ---- spiral strands behind you (the far half of every turn)
    body.append(f'      <canvas id="spb" class="clip sp" width="{W}" height="{H}" data-start="0" data-duration="{dur:.3f}" data-track-index="20"></canvas>')
    # ---- 3D words behind your head
    spirals = []
    for i, h in enumerate(P['heroes']):
        a, z = h['t0'], h['t1']
        txt = html.escape(h['text'])
        fs = round(min(H * (0.15 if port else 0.2), W * 0.9 / (max(len(h['text']), 2) * 0.52)))
        cy, front = place(f'{A}/cutout.webm', h, fs, W, H, port, head(a + 0.5))
        h['front'] = front
        top = round(cy - fs * 0.62)
        layers = ''.join(f'<span class="ly" style="color:{C["depth"]};filter:brightness({1 + j * 0.08:.2f});transform:translateZ({-(j + 1) * max(2, round(3.4 * k))}px)">{txt}</span>'
                         for j in range(9, -1, -1))
        glow = f'<span class="ly glow" style="color:{C["accent"]};opacity:.6;filter:blur({round(28 * k)}px);transform:translateZ({-round(40 * k)}px)">{txt}</span>'
        body.append(f'      <div id="h{i}" class="clip hw" data-start="{a:.3f}" data-duration="{z - a:.3f}" data-track-index="{24 + i % 2}" style="top:{top}px;{"z-index:33;" if front else ""}">'
                    f'<div class="stack" style="font-size:{fs}px">{glow}{layers}<span class="face">{txt}</span></div></div>')
        land = a + 0.42
        js += [f'tl.fromTo("#h{i} .stack", {{z:{-round(900 * k)}, rotationX:-50, rotationY:{-34 if i % 2 else 34}, opacity:0}}, '
               f'{{z:0, rotationX:-6, rotationY:{-8 if i % 2 else 8}, opacity:1, duration:0.42, ease:"power4.out"}}, {a:.3f});',
               # the flash: the face burns bright and the glow blooms, then both settle
               f'tl.fromTo("#h{i} .face", {{filter:"brightness(3.2) drop-shadow(0 0 {round(30 * k)}px #fff)"}}, '
               f'{{filter:"brightness(1) drop-shadow(0 0 {round(3 * k)}px rgba(255,255,255,.6))", duration:0.5, ease:"power2.out", immediateRender:false}}, {land:.3f});',
               f'tl.fromTo("#h{i} .glow", {{opacity:1, scale:1.25}}, {{opacity:0.55, scale:1, duration:0.6, ease:"power2.out", immediateRender:false}}, {land:.3f});',
               f'tl.to("#h{i} .stack", {{rotationY:{8 if i % 2 else -8}, rotationX:4, duration:{max(z - land - 0.4, 0.3):.3f}, ease:"sine.inOut"}}, {land:.3f});',
               f'tl.to("#h{i} .stack", {{z:{-round(500 * k)}, y:{-round(40 * k)}, opacity:0, filter:"blur({round(10 * k)}px)", duration:0.35, ease:"power2.in"}}, {z - 0.35:.3f});',
               f'tl.fromTo("#flash", {{opacity:0}}, {{opacity:0.38, duration:0.06, ease:"none", immediateRender:false}}, {land - 0.02:.3f});',
               f'tl.to("#flash", {{opacity:0, duration:0.3, ease:"power2.out"}}, {land + 0.04:.3f});']
        if h.get('spiral', True):
            spirals.append(dict(a=round(a + 0.1, 3), z=round(z, 3), cy=round(cy, 1), R=round(fs * 0.8, 1), seed=i))
            sounds.append((max(a - 0.05, 0),) + cue(lib, 'whoosh', i, 0.8, 0.3))
        sounds.append((land - 0.03,) + cue(lib, 'boom', i, 0.9, 0.16))
    # ---- you (the cutout), on top of the far strands and the words
    body.append(f'      <div id="cutwrap"><video id="cut" class="clip full" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="10" muted data-layout-allow-occlusion></video></div>')
    # ---- spiral strands in front of you (the near half of every turn)
    body.append(f'      <canvas id="spf" class="clip sp" width="{W}" height="{H}" data-start="0" data-duration="{dur:.3f}" data-track-index="21"></canvas>')
    body.append(f'      <div id="flash" class="clip" data-start="0" data-duration="{dur:.3f}" data-track-index="30"></div>')

    # ---- intro: only you flicker in
    I = P.get('intro') or {}
    if I:
        i0, i1 = I.get('t0', 0.0), I.get('t1', 0.75)
        sc = (i1 - i0) / 0.75
        off = round(16 * k)
        states = {'hot': f'filter:"brightness(3.4) saturate(0) contrast(1.3) drop-shadow(0 0 {round(24 * k)}px {C["accent"]})", x:0',
                  'c': f'filter:"sepia(1) hue-rotate(150deg) saturate(4) brightness(1.5)", x:{off}',
                  'm': f'filter:"sepia(1) hue-rotate(260deg) saturate(4) brightness(1.4)", x:{-off}',
                  'off': 'filter:"none", x:0'}
        js.append(f'tl.set("#cut", {{filter:"none", x:0}}, 0);')
        for t, s in FLICKER:
            js.append(f'tl.set("#cut", {{{states[s]}}}, {i0 + t * sc:.3f});')
        js.append(f'tl.set("#cut", {{filter:"none", x:0}}, {i1:.3f});')
        sounds.append((i0,) + cue(lib, 'glitch', 0, 0.8, 0.3))

    # ---- the spiral: three strands on a helix along a tilted axis, waving as they travel; drawn from the timeline
    #      (seek-safe: a proxy tween's onUpdate redraws both canvases for the current time)
    spirals = [s for s in spirals if s['z'] - s['a'] > 0.6]
    js.append(f'const SP = {json.dumps(spirals)}, SC = {json.dumps(list(C["strands"]))}, W = {W}, H = {H}, K = {k:.4f};')
    js.append('const cb = document.getElementById("spb").getContext("2d"), cf = document.getElementById("spf").getContext("2d");')
    js.append('const ease = (x) => 1 - Math.pow(1 - Math.min(Math.max(x, 0), 1), 3);')
    js.append('function drawSpiral(t) { cb.clearRect(0, 0, W, H); cf.clearRect(0, 0, W, H); cb.lineCap = cf.lineCap = "round";'
              ' for (const e of SP) { if (t < e.a || t > e.z) continue; const lt = t - e.a, span = e.z - e.a;'
              ' const hd = ease(lt / 0.8), tl0 = ease((lt - (span - 0.55)) / 0.55), N = 170, tilt = (e.seed % 2 ? -1 : 1) * 0.06;'
              ' for (let s = 0; s < 3; s++) { let p = null; const ph = s * 2.094 + e.seed * 1.3 + lt * 2.4;'
              '  for (let i = 0; i <= N; i++) { const u = i / N; if (u > hd || u < tl0) { p = null; continue; }'
              '   const x = -0.12 * W + u * 1.24 * W, th = u * Math.PI * 2 * 1.35 + ph;'
              '   const wave = Math.sin((u * 1.4 - lt * 0.55) * Math.PI * 2) * e.R * 0.12;'
              '   const zz = Math.cos(th), y0 = e.cy + Math.sin(th) * e.R * 0.7 + wave + (x - W / 2) * tilt;'
              '   const sc = 1 / (1 - zz * 0.22), px = W / 2 + (x - W / 2) * sc, py = e.cy + (y0 - e.cy) * sc;'
              '   if (p) { const c = (zz + p.z) / 2 >= 0 ? cf : cb, d = ((zz + p.z) / 2 + 1) / 2;'
              '    c.globalAlpha = 0.35 + 0.65 * d; c.strokeStyle = SC[s]; c.lineWidth = K * (3 + 7 * d);'
              '    c.beginPath(); c.moveTo(p.x, p.y); c.lineTo(px, py); c.stroke(); }'
              '   p = { x: px, y: py, z: zz }; }'
              '  if (p && hd < 1) { const c = p.z >= 0 ? cf : cb; c.globalAlpha = 1; c.fillStyle = "#fff"; c.beginPath(); c.arc(p.x, p.y, K * 7, 0, 6.283); c.fill(); }'
              ' } } cb.globalAlpha = cf.globalAlpha = 1; }')
    js.append(f'const spT = {{ t: 0 }}; drawSpiral(0);')
    js.append(f'tl.to(spT, {{ t: {dur:.3f}, duration: {dur:.3f}, ease: "none", onUpdate: () => drawSpiral(spT.t) }}, 0);')
    # the word sizes above are estimates: once the font is in, shrink any word wider than the frame
    js.append(f'document.fonts.ready.then(() => document.querySelectorAll(".hw .stack").forEach((s) => {{ const f = s.querySelector(".face"); '
              f'const w = f.scrollWidth, max = {W * 0.92:.0f}; if (w > max) s.style.fontSize = Math.floor(parseFloat(s.style.fontSize) * max / w) + "px"; }}));')

    # ---- captions: the spoken word lights up in the accent colour
    if captions:
        gs = groups(tl['words'], max_words=4, max_chars=22)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.6, dur)
            spans = ''.join(f'<span class="w" id="c{g_i}w{j}">{html.escape(w["w"].strip())}</span>' for j, w in enumerate(g))
            body.append(f'      <div id="c{g_i}" class="clip cap" data-start="{max(t0 - 0.05, 0):.3f}" data-duration="{max(t1 - t0 + 0.05, 0.1):.3f}" data-track-index="{50 + g_i % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#c{g_i}", {{y:{round(16 * k)}, opacity:0}}, {{y:0, opacity:1, duration:0.16, ease:"power2.out"}}, {max(t0 - 0.05, 0):.3f});')
            for j, w in enumerate(g):
                js.append(f'tl.to("#c{g_i}w{j}", {{color:"{C["accent"]}", duration:0.06}}, {w["t0"]:.3f});')
                js.append(f'tl.to("#c{g_i}w{j}", {{color:"#ffffff", duration:0.12}}, {max(w["t1"], w["t0"] + 0.12):.3f});')
    body.append('      ' + project.audio_tags(sounds, dur))
    project.write(work, project.page(W, H, dur, '\n'.join(css), '\n'.join(body), js), 'reelfx-spiral')
    log(f'spiral: palette {P.get("palette", "ice")}, intro flicker {"on" if I else "off"}, {len(P["heroes"])} 3D words '
        f'({", ".join(h["text"] for h in P["heroes"])}), {len(spirals)} spirals')
    times = [0.1, 0.35, 1.2] + [h['t0'] + d for h in P['heroes'][:4] for d in (0.47, 1.4)] + [dur - 0.4]
    return sorted({round(min(max(t, 0.05), dur - 0.1), 2) for t in times})
