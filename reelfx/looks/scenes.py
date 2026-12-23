"""SCENES look: the speaker is lifted out of their real room and dropped into cinematic sets that change on the
hero words; a glossy ribbon sweeps through the frame (behind the head, in front of the body) and the set swaps
behind it. Between sets: a paper-silhouette scene (off-white paper, the speaker as a black silhouette, serif
headline). On top: a face-tracking HUD with mono readouts, the opening line flying in on an arc over the head,
and captions in bold sans with the hero word in serif italic.

Sets: the two rooms that ship with reelfx (assets/sets), your images (`--bg a.jpg,b.jpg`), or new ones generated
locally with FLUX when you pass `--prompt` (FLUX is never downloaded unless you ask for it).
Plan (editable): <work>/build/plan_scenes.json - "scenes" (t0, t1, kind set/paper, img), "ribbons" (times),
"hud" (t0, t1, stat), "arc" (t0, words), "paper_text" per paper scene."""
import html, json, os, re, shutil
from .. import mine, project, sfx as SFX, brain, grade
from ..util import log
from .common import clean, groups

SETS = [
    'a cinematic room corner with floor-to-ceiling warm amber linen curtains, a tall fiddle leaf fig plant at the right edge, warm tungsten light glowing through the curtains, dark moody interior',
    'a cozy dark lounge at night, a warm table lamp glowing on a vintage wooden cabinet with vinyl records and a turntable, a framed painting on a dark wood panel wall, plants, tungsten light',
    'a moody modern studio at night, warm practical lamps, dark walnut shelves with books and ceramics, soft haze, a window with city bokeh',
]
PAPER, INK, RIB = '#f1ede4', '#0d0d0d', ('#5a3417', '#b9824a', '#7d4c25')


def broll(cut, W, H, dur, step=0.5):
    """[(t0, t1)] windows where nobody is in frame (b-roll, screen recordings): those keep the real footage."""
    from ..prep import alpha_at
    import numpy as np
    empty, out, t = [], [], 0.0
    while t < dur:
        a, _ = alpha_at(cut, t, W, H, scale=16)
        empty.append((t, float(np.mean(a > 0.5)) < 0.12)); t += step
    for t, e in empty:
        if e and out and t - out[-1][1] <= step + 0.01:
            out[-1][1] = t + step
        elif e:
            out.append([t, t + step])
    return [(round(a, 2), round(min(b, dur), 2)) for a, b in out if b - a >= 0.9]


def plan(tl, dur, n_sets, words=None, rolls=()):
    ws = tl['words']
    edl = brain.analyze(ws, dur) if ws else dict(heroes=[], moments=[])
    want = {w.upper() for w in words} if words else None
    hero_t = sorted({round(w['t0'], 3) for w in ws if want and clean(w['w']).upper() in want}) if want else [h['t'] for h in edl['heroes']]
    hero_t = [t for i, t in enumerate(hero_t) if t > 0.8 and (i == 0 or t - hero_t[i - 1] > 1.8)]
    S = brain.sentences(ws) if ws else []
    # scene order: set 0 -> paper -> set 1 -> set 2 -> paper -> ...
    order, si = [], 0
    bounds0 = [0.0] + hero_t + [dur]
    in_roll = lambda a, b: sum(max(0, min(b, y) - max(a, x)) for x, y in rolls) > 0.4 * (b - a)
    for k in range(len(hero_t) + 1):
        if k % 3 == 1 and not in_roll(bounds0[k], bounds0[k + 1]):
            order.append(('paper', None))
        else:
            order.append(('set', si % n_sets)); si += 1
    bounds = [0.0] + hero_t + [dur]
    scenes = [dict(t0=round(bounds[i], 3), t1=round(bounds[i + 1], 3), kind=order[i][0], img=order[i][1]) for i in range(len(order))]
    for sc in scenes:                                  # the paper scene's headline: the words around its hero word
        if sc['kind'] == 'paper':
            k = min(range(len(ws)), key=lambda i: abs(ws[i]['t0'] - sc['t0']))
            lead = [clean(x['w']) for x in ws[max(0, k - 2):k] if clean(x['w'])]
            sc['lead'] = ' '.join(lead).lower()
            sc['hero'] = clean(ws[k]['w']).lower() + ('?' if ws[k]['w'].rstrip().endswith('?') else '')
    # HUD: in set scenes, on numbers (big mono stat) or on the first hero of a set scene
    hud = []
    for m in edl.get('moments', []):
        if m['type'] == 'number':
            sc = next((s for s in scenes if s['t0'] <= m['t'] < s['t1']), None)
            if sc and sc['kind'] == 'set':
                hud.append(dict(t0=m['t'], t1=round(min(m['t'] + 1.8, sc['t1'] - 0.05), 3), stat=m['word'].upper()))
    for sc in scenes:
        if sc['kind'] == 'set' and sc['t1'] - sc['t0'] > 2.4 and not any(sc['t0'] <= h['t0'] < sc['t1'] for h in hud):
            hud.append(dict(t0=round(sc['t0'] + 0.6, 3), t1=round(min(sc['t0'] + 2.2, sc['t1'] - 0.05), 3), stat=''))
    arc = dict(t0=S[0][0]['t0'], words=[clean(w['w']) for w in S[0]][:6]) if S else None
    keys = {round(w['t0'], 3) for w in ws if want and clean(w['w']).upper() in want} | {h['t'] for h in edl.get('heroes', [])}
    hud = [h for h in hud if not in_roll(h['t0'], h['t1'])]
    return dict(scenes=scenes, ribbons=hero_t, hud=sorted(hud, key=lambda h: h['t0']), arc=arc, keys=sorted(keys), broll=[list(x) for x in rolls])


def ribbon_path(W, H, cx, ny):
    """A swooping S: from the top, round behind the head/neck, then a band across the body to the side."""
    dx = cx - W / 2
    p = lambda x, y: f'{x * W + dx:.0f},{y * H:.0f}'
    return (f'M {p(0.38, -0.06)} C {p(0.02, 0.14)} {p(0.04, 0.34)} {p(0.5, ny / H)} '
            f'C {p(0.96, ny / H + 0.08)} {p(1.05, 0.62)} {p(0.42, 0.70)} C {p(0.05, 0.75)} {p(-0.1, 0.80)} {p(-0.25, 0.86)}')


def build(r, replan=False, captions=True, words=None, bgs=None, prompts=None):
    from .fx3d import track
    from .worldswap import generate
    W, H, dur, work, A, b = r['W'], r['H'], r['dur'], r['work'], r['assets'], r['build']
    tl = json.load(open(f'{b}/timeline.json'))
    os.makedirs(f'{A}/sets', exist_ok=True)
    imgs = []
    if bgs:
        for i, p in enumerate(bgs):
            ext = os.path.splitext(p)[1] or '.png'
            shutil.copy(os.path.expanduser(p), f'{A}/sets/set{i}{ext}'); imgs.append(f'assets/sets/set{i}{ext}')
    elif prompts:                                 # FLUX only when asked for: it is a multi-GB download on first use
        for i, pr in enumerate(prompts):
            generate(pr, 11 + i, W, H, f'{A}/sets/set{i}.png', b); imgs.append(f'assets/sets/set{i}.png')
    else:                                         # the bundled rooms (made once with FLUX from SETS[0] and SETS[1])
        d = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'assets', 'sets')
        for i, f in enumerate(sorted(os.listdir(d))):
            shutil.copy(os.path.join(d, f), f'{A}/sets/set{i}.jpg'); imgs.append(f'assets/sets/set{i}.jpg')
    trk_f = f'{b}/track.json'
    if not os.path.exists(trk_f) or os.path.getmtime(trk_f) < os.path.getmtime(f'{A}/cutout.webm') or len(json.load(open(trk_f))[0]) < 5:
        json.dump(track(f'{A}/cutout.webm', W, H, dur), open(trk_f, 'w'))
    trk = json.load(open(trk_f))
    at = lambda t: min(trk, key=lambda q: abs(q[0] - t))
    pf = f'{b}/plan_scenes.json'
    if replan or words or not os.path.exists(pf):
        json.dump(plan(tl, dur, len(imgs), words, broll(f'{A}/cutout.webm', W, H, dur)), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    k = min(W, H) / 1080
    snd = SFX.write_all(A)
    subj = grade.payload('cinematic', grade.measure(f'{A}/cam.mp4'), subject=True)[1]
    subj['adjust']['temperature'] = round(subj['adjust'].get('temperature', 0) + 0.12, 3)   # match the tungsten sets
    gattr = " data-color-grading='" + json.dumps(subj, separators=(',', ':')) + "'"
    css = f'''      @font-face {{ font-family:"Playfair"; src:url("assets/fonts/PlayfairDisplay-Italic.ttf"); font-style:italic; font-weight:400 900; }}
      @font-face {{ font-family:"JBMono"; src:url("assets/fonts/JetBrainsMono.ttf"); font-weight:100 800; }}
      .bg {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; }}
      .paper {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; background:radial-gradient(ellipse at 50% 40%, #f7f4ec, {PAPER} 70%, #e4dfd3); }}
      .rib {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:visible; pointer-events:none; }}
      #sil {{ filter:grayscale(1) contrast(2.1) brightness(0.5); }}
      canvas.fx {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; pointer-events:none; }}
      .hero-b {{ position:absolute; left:0; width:{W}px; text-align:center; color:{INK}; font-family:"Playfair", serif; font-style:italic; font-weight:800; line-height:0.9; white-space:nowrap; }}
      #shade {{ background:linear-gradient(180deg, rgba(0,0,0,.25), rgba(0,0,0,0) 30%, rgba(0,0,0,0) 62%, rgba(0,0,0,.55)); }}
      .hl {{ position:absolute; left:{round(W * 0.06)}px; right:{round(W * 0.06)}px; top:{round(H * 0.1)}px; text-align:center; color:{INK}; z-index:20; }}
      .hl .lead {{ font-family:"Playfair", serif; font-style:italic; font-weight:600; font-size:{round(70 * k)}px; line-height:1; }}
      .hl .hero {{ font-family:"Playfair", serif; font-style:italic; font-weight:800; line-height:0.95; }}
      .cap {{ position:absolute; left:{round(W * 0.07)}px; right:{round(W * 0.07)}px; top:{round(H * 0.6)}px; text-align:center; z-index:22; color:#fff;
              font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round(54 * k)}px; line-height:1.05; text-shadow:0 3px 16px rgba(0,0,0,.6); }}
      .cap .w {{ display:inline-block; margin:0 0.1em; opacity:0; }}
      .cap .w.key {{ font-family:"Playfair", serif; font-style:italic; font-weight:700; font-size:1.3em; }}
      .arcw {{ position:absolute; z-index:21; color:#fff; font-family:"Montserrat", sans-serif; font-weight:800; white-space:nowrap; text-shadow:0 4px 18px rgba(0,0,0,.5); }}
      .arcw.it {{ font-family:"Playfair", serif; font-style:italic; font-weight:700; }}
      .hud {{ position:absolute; z-index:23; }}
      .hud i {{ position:absolute; width:22%; height:22%; border-color:#f5c518; border-style:solid; border-width:0; }}
      .hud i.a {{ left:0; top:0; border-left-width:{max(3, round(5 * k))}px; border-top-width:{max(3, round(5 * k))}px; }}
      .hud i.b {{ right:0; top:0; border-right-width:{max(3, round(5 * k))}px; border-top-width:{max(3, round(5 * k))}px; }}
      .hud i.c {{ left:0; bottom:0; border-left-width:{max(3, round(5 * k))}px; border-bottom-width:{max(3, round(5 * k))}px; }}
      .hud i.d {{ right:0; bottom:0; border-right-width:{max(3, round(5 * k))}px; border-bottom-width:{max(3, round(5 * k))}px; }}
      .hud .lab {{ position:absolute; right:104%; top:-2%; font-family:"JBMono", monospace; font-weight:600; font-size:{round(22 * k)}px; color:#f5c518; line-height:1.3; text-align:right; white-space:nowrap; }}
      .stat {{ position:absolute; z-index:23; font-family:"JBMono", monospace; font-weight:700; color:#f5c518; text-shadow:0 0 24px rgba(245,197,24,.35); white-space:nowrap; }}'''
    body, js, sounds = [], [], []
    # 1. sets / paper, one clip per scene, each with a slow push
    for i, sc in enumerate(P['scenes']):
        d = sc['t1'] - sc['t0']
        if sc['kind'] == 'set':
            body.append(f'      <img id="s{i}" class="clip bg" src="{imgs[sc["img"] % len(imgs)]}" data-start="{sc["t0"]:.3f}" data-duration="{d:.3f}" data-track-index="{1 + i % 2}">')
        else:
            body.append(f'      <div id="s{i}" class="clip paper" data-start="{sc["t0"]:.3f}" data-duration="{d:.3f}" data-track-index="{1 + i % 2}"></div>')
        js.append(f'tl.fromTo("#s{i}", {{scale:1.0}}, {{scale:1.06, duration:{d:.3f}, ease:"none"}}, {sc["t0"]:.3f});')
    body.append(f'      <video id="cam" class="clip full" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="3" data-has-audio="true" style="opacity:0"></video>')
    # 2. ribbons (behind layer), 3. the speaker (graded to the sets) + silhouette twin, 4. ribbons (front band)
    rib_cfg, paper_at = [], [[sc['t0'], sc['t1']] for sc in P['scenes'] if sc['kind'] == 'paper']
    for n, t in enumerate(P['ribbons']):
        if any(x - 0.3 <= t <= y for x, y in P.get('broll', [])):
            continue                                    # the set change is hidden by b-roll anyway: no ribbon over it
        nxt = next((x for x in P['scenes'] if x['t0'] >= t - 0.01), None)
        stay = bool(nxt and nxt['kind'] == 'paper')
        rib_cfg.append(dict(t=t, end=(nxt['t1'] if stay else t + 1.4), stay=stay))
        sounds.append((max(t - 0.45, 0), snd['whoosh'], 0.6, 0.35))
    body.append(f'      <canvas id="back" class="fx" width="{W}" height="{H}" data-layout-allow-overlap></canvas>')
    front = [f'      <canvas id="front" class="fx" width="{W}" height="{H}" data-layout-allow-overlap></canvas>']
    os.makedirs(f'{A}/fx', exist_ok=True)
    from ..util import PKG
    for f in ('core.js', 'ribbon.js'):
        shutil.copy(f'{PKG}/fx/{f}', f'{A}/fx/{f}')
    hero_behind = []
    for i, sc in enumerate(P['scenes']):                # the paper scene's giant word sits BEHIND the head
        if sc['kind'] != 'paper':
            continue
        row = at(sc['t0'] + 0.4)
        fs = round(min(260 * k, W * 0.92 / max(len(sc.get('hero', '')) * 0.48, 1)))
        hero_behind.append(f'      <div id="hb{i}" class="clip hero-b" data-start="{sc["t0"]:.3f}" data-duration="{sc["t1"] - sc["t0"]:.3f}" data-track-index="7" '
                           f'style="top:{max(round(row[2] - fs * 0.55), round(H * 0.12))}px;font-size:{fs}px">{html.escape(sc.get("hero", ""))}</div>')
        js.append(f'tl.fromTo("#hb{i}", {{opacity:0, scale:1.25, filter:"blur(12px)"}}, {{opacity:1, scale:1, filter:"blur(0px)", duration:0.5, ease:"power3.out"}}, {sc["t0"] + 0.3:.3f});')
    body += hero_behind
    body.append(f'      <video id="cut" class="clip full" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="8" muted data-layout-allow-occlusion{gattr}></video>')
    body.append(f'      <video id="sil" class="clip full" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="9" muted data-layout-allow-occlusion style="opacity:0"></video>')
    js.append('tl.set("#sil", {opacity:0}, 0); tl.set("#cam", {opacity:0}, 0);')
    for a0, a1 in P.get('broll', []):                    # nobody in frame: the real shot plays (screen, whiteboard, b-roll)
        js += [f'tl.set("#cam", {{opacity:1}}, {a0:.3f});', f'tl.set("#cam", {{opacity:0}}, {a1:.3f});']
    for i, sc in enumerate(P['scenes']):
        if sc['kind'] == 'paper':
            js += [f'tl.set("#sil", {{opacity:1}}, {sc["t0"]:.3f});', f'tl.set("#sil", {{opacity:0}}, {sc["t1"]:.3f});']
    body.append(f'      <div id="shade" class="clip full" data-start="0" data-duration="{dur:.3f}" data-track-index="10"></div>')
    for i, sc in enumerate(P['scenes']):                  # no dark shade over the paper scenes
        if sc['kind'] == 'paper':
            js += [f'tl.set("#shade", {{opacity:0}}, {sc["t0"]:.3f});', f'tl.set("#shade", {{opacity:1}}, {sc["t1"]:.3f});']
    body += front
    # paper headlines ("behind my / head?")
    paper_t = [(sc['t0'], sc['t1']) for sc in P['scenes'] if sc['kind'] == 'paper']
    for i, sc in enumerate(P['scenes']):
        if sc['kind'] != 'paper':
            continue
        fs = round(min(230 * k, W * 0.88 / max(len(sc.get('hero', '')) * 0.5, 1)))
        body.append(f'      <div id="h{i}" class="clip hl" data-start="{sc["t0"]:.3f}" data-duration="{sc["t1"] - sc["t0"]:.3f}" data-track-index="14">'
                    f'<div class="lead">{html.escape(sc.get("lead", ""))}</div></div>')
        js += [f'tl.fromTo("#h{i} .lead", {{opacity:0, y:20}}, {{opacity:1, y:0, duration:0.35, ease:"power3.out"}}, {sc["t0"] + 0.05:.3f});',
               ]
    # face HUD + mono stat: the box comes from pose landmarks (nose/eyes/ears) when the pose tracker is set up
    face = None
    if P['hud']:
        try:
            from .fx3d import pose_track
            pt = pose_track(f'{A}/cam.mp4', b)
            def face(t):
                fs, i0 = pt['frames'], min(int(t * pt['fps']), len(pt['frames']) - 1)
                near = [i for i in range(max(0, i0 - 15), min(len(fs), i0 + 16)) if fs[i]]   # nearest tracked frame (within 1 s)
                fr = fs[min(near, key=lambda i: abs(i - i0))] if near else None
                if not fr:
                    return None
                pts = [fr[i] for i in (0, 2, 5, 7, 8)]
                fx = sum(p[0] for p in pts) / 5 * W; fy = sum(p[1] for p in pts) / 5 * H
                size = max(abs(fr[7][0] - fr[8][0]) * W * 1.7, W * 0.16)
                return fx, fy, size
        except SystemExit:
            face = None
    for j, h in enumerate(P['hud']):
        row = at(h['t0'] + 0.3)
        hh = (row[4] - row[2]) if len(row) > 4 else H * 0.12
        bw = round(hh * 0.85)
        x, y = round(row[1] - bw / 2), round(row[2] + hh * 0.62 - bw / 2)      # centred on the face, not the hair
        f0 = face(h['t0'] + 0.1) if face else None
        if f0:
            bw = round(f0[2]); x, y = round(f0[0] - bw / 2), round(f0[1] - bw / 2)
        lab = f'FACE 0.9{(j * 37) % 9 + 1}<br>X {round(row[1]):04d}  Y {round(row[2] + hh / 2):04d}'
        body.append(f'      <div id="hud{j}" class="clip hud" data-start="{h["t0"]:.3f}" data-duration="{h["t1"] - h["t0"]:.3f}" data-track-index="{16 + j % 2}" '
                    f'style="left:{x}px;top:{y}px;width:{bw}px;height:{bw}px"><i class="a"></i><i class="b"></i><i class="c"></i><i class="d"></i><div class="lab">{lab}</div></div>')
        kf = []
        tt = h['t0']
        while tt <= h['t1'] and face:                   # brackets ride the face: an exact position every 1/15 s
            f = face(tt)
            if f:
                js.append(f'tl.set("#hud{j}", {{left:{round(f[0] - bw / 2)}, top:{round(f[1] - bw / 2)}}}, {tt:.3f});')
                kf.append(1)
            tt += 1 / 15
        for q in [] if kf else [q for q in trk if h['t0'] <= q[0] <= h['t1']]:
            qh = (q[4] - q[2]) if len(q) > 4 else hh
            kf.append(f'{{left:{round(q[1] - bw / 2)}, top:{round(q[2] + qh * 0.62 - bw / 2)}, duration:0.25}}')
        if kf and not isinstance(kf[0], int):           # matte fallback: glide with the head
            js.append(f'tl.to("#hud{j}", {{keyframes:[{",".join(kf)}], ease:"none"}}, {h["t0"]:.3f});')
        js += [f'tl.fromTo("#hud{j}", {{opacity:0, scale:1.7}}, {{opacity:1, scale:1, duration:0.28, ease:"power3.out"}}, {h["t0"]:.3f});',
               f'tl.to("#hud{j}", {{opacity:0, duration:0.2}}, {h["t1"] - 0.2:.3f});']
        sounds.append((h['t0'], snd['click'], 0.3, 0.4))
        if h.get('stat'):
            fs = round(150 * k)
            body.append(f'      <div id="st{j}" class="clip stat" data-start="{h["t0"]:.3f}" data-duration="{h["t1"] - h["t0"]:.3f}" data-track-index="{18 + j % 2}" '
                        f'style="left:{x + bw // 2}px;top:{max(y - fs - round(20 * k), round(H * 0.04))}px;font-size:{fs}px;transform:translateX(-50%)">{html.escape(h["stat"])}</div>')
            js.append(f'tl.fromTo("#st{j}", {{opacity:0, y:30}}, {{opacity:1, y:0, duration:0.3, ease:"power3.out"}}, {h["t0"] + 0.08:.3f});')
    # opening line on an arc over the head
    arc_end = 0
    if P.get('arc') and P['arc']['words']:
        row = at(P['arc']['t0'] + 0.4)
        cx, top = row[1], row[2]
        ws = P['arc']['words'][:5]; n = len(ws)
        import math
        widths = [len(w) * ((64 if q in (0, n - 1) else 52) * k) * 0.62 + 24 * k for q, w in enumerate(ws)]
        R = min(max(sum(widths) / math.radians(140) / 0.8, W * 0.3), W * 0.46)
        acc = 0.0
        tl_words = tl['words']
        arc_end = min(tl_words[min(n, len(tl_words)) - 1]['t1'] + 0.6 if tl_words else 2.0, dur)
        for q, wd in enumerate(ws):
            ang = 200 + math.degrees((acc + widths[q] / 2) / (R * 0.8)); acc += widths[q]   # by word width along the arc
            import math
            px = cx + R * math.cos(math.radians(ang)); py = top + H * 0.02 + R * 0.55 * math.sin(math.radians(ang))
            rot = (ang - 270) * 0.55
            t = tl_words[q]['t0'] if q < len(tl_words) else P['arc']['t0'] + q * 0.25
            it = ' it' if q == 0 or q == n - 1 else ''
            body.append(f'      <div id="aw{q}" class="clip arcw{it}" data-start="{max(t - 0.05, 0):.3f}" data-duration="{max(arc_end - t, 0.3):.3f}" data-track-index="{20 + q % 2}" '
                        f'style="left:{px:.0f}px;top:{py:.0f}px;font-size:{round((64 if it else 52) * k)}px;transform:translate(-50%,-50%) rotate({rot:.1f}deg)">{html.escape(wd)}</div>')
            js.append(f'tl.fromTo("#aw{q}", {{opacity:0, filter:"blur(8px)", y:-30}}, {{opacity:1, filter:"blur(0px)", y:0, duration:0.3, ease:"power2.out"}}, {max(t - 0.05, 0):.3f});')
            js.append(f'tl.to("#aw{q}", {{opacity:0, duration:0.2}}, {arc_end - 0.2:.3f});')
    # captions: bold sans, the hero word in serif italic; hidden during paper headlines and the arc
    if captions:
        keys = P.get('keys', [])
        gs = groups(tl['words'], max_words=3, max_chars=20)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.04) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, dur)
            if t0 < arc_end or any(a - 0.05 <= t0 < z for a, z in paper_t):
                continue
            spans = ''.join(f'<span class="w{" key" if any(abs(w["t0"] - kk) < 0.02 for kk in keys) else ""}" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())}</span>' for w in g)
            body.append(f'      <div id="c{g_i}" class="clip cap" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{max(t1 - t0, 0.1):.3f}" data-track-index="{24 + g_i % 2}">{spans}</div>')
        js.append('document.querySelectorAll(".cap .w").forEach((w) => tl.fromTo(w, {opacity:0, y:14}, {opacity:1, y:0, duration:0.18, ease:"power2.out"}, Math.max(+w.dataset.t - 0.03, 0)));')
    body.append('      ' + project.audio_tags(sounds, dur))
    cfg = dict(effect='ribbon', W=W, H=H, dur=dur, blend='normal', colors=list(RIB[:2]), beats=[], words=[], intro=0, track=trk, ribbons=rib_cfg, paperAt=paper_at)
    body.append(f'      <script>window.FX = {json.dumps(cfg)};</script>\n      <script type="module" src="assets/fx/ribbon.js"></script>')
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js), 'reelfx-scenes')
    log(f'scenes: {len(P["scenes"])} scenes ({sum(s["kind"] == "paper" for s in P["scenes"])} paper), {len(P["ribbons"])} ribbon swaps, {len(P["hud"])} HUD locks')
    times = [0.6] + [s['t0'] + 0.5 for s in P['scenes'][1:]] + [h['t0'] + 0.4 for h in P['hud'][:2]] + [dur - 0.3]
    return sorted({round(min(max(t, 0.1), dur - 0.1), 2) for t in times})
