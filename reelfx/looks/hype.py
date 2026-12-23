"""HYPE look: high-energy creator edit. The clip stays full frame; on the strongest lines the edit erupts.

The kit (all drawn in code):
  stack     a hype moment: the words before the hero slam onto the chest one by one in tall condensed colour type,
            then the hero word lands across the top in chrome letters, behind the head
  ribbon    a neon light ribbon swoops in from the side, behind the speaker, and out over the shoulder
  tunnel    the room vanishes: the speaker cut out over a neon light tunnel (rushing frames, light rays)
  glitch    colour-split slices of the clip on the opening and on every tunnel switch
  camera    a slow push on every line, a punch-in with a shake on each hero slam
  captions  bold sentence captions, the spoken word in the accent colour (hidden while a stack is on screen)
  sounds    impact on hero slams, swoosh on ribbons, glitch on tunnel switches (asset library)

Plan (editable, OUTPUT seconds): <work>/build/plan_hype.json
  palette   red | violet | acid
  moments   [{t0, t1, kind: ribbon|tunnel, hero: {text, t}, body: [{text, t}]}]
  captions  true/false"""
import html, json, os
from ..safezone import cap_box, safe_top
from .. import mine, project, sfx as SFX
from ..util import log
from .common import clean, groups
from . import papercut
from .common import STOP

PALETTES = {
    'red': dict(body='#ff2433', neon='255,42,61', c2='255,63,164', c3='122,60,255', core='#ffd6dc'),
    'violet': dict(body='#b65cff', neon='168,77,255', c2='255,79,216', c3='60,123,255', core='#efdcff'),
    'acid': dict(body='#c8ff2e', neon='182,255,31', c2='46,255,200', c3='46,139,255', core='#f2ffd0'),
}
SOUNDS = {'impact': ['cinematic impact', 'impact'], 'whoosh': ['swoosh', 'whoosh'], 'glitch': ['glitch']}
FILLER = set('''um uh like so and but yeah right okay well then also actually really literally basically just you know i mean'''.split())
INTENSE = set('''insane crazy wild unbelievable incredible amazing huge massive terrifying scary scare scared kill kills killed dead die
never best worst million millions billion billions epic genius impossible destroy destroyed broke rich free secret truth'''.split())


def phrase(ws, k, sent):
    """The spoken phrase that goes with the hero word ws[k], for the chest: up to 4 words right before it, never across
    a comma or full stop; if there are none, up to 5 words right after it (to the next comma). Leading fillers dropped."""
    hero, stop = ws[k], lambda w: w['w'].rstrip()[-1:] in ',.?!;:'
    item = lambda w: dict(text=(clean(w['w']) or w['w'].strip()).upper(), t=round(w['t0'], 3))
    before, prev = [], hero
    for j in range(k - 1, max(-1, k - 5), -1):
        w = ws[j]
        if stop(w) or sent.get(id(w)) != sent.get(id(hero)) or prev['t0'] - w['t1'] > 0.6 or hero['t0'] - w['t0'] > 1.8:
            break
        before.insert(0, w); prev = w
    while before and clean(before[0]['w']).lower() in FILLER:
        before.pop(0)
    if before:
        return [item(w) for w in before]
    after = []
    if not stop(hero):
        for j in range(k + 1, min(len(ws), k + 6)):
            w = ws[j]
            if sent.get(id(w)) != sent.get(id(hero)) or w['t0'] - (after[-1] if after else hero)['t1'] > 0.6 or w['t0'] - hero['t1'] > 1.6:
                break
            after.append(w)
            if stop(w):
                break
    while after and clean(after[0]['w']).lower() in FILLER:
        after.pop(0)
    return [item(w) for w in after if clean(w['w'])]


def plan(tl, dur, trk, W, H, palette='red', words=None, rolls=()):
    from .. import brain
    ws = tl['words']
    if not ws:
        return dict(palette=palette, captions=True, moments=[])
    P = papercut.plan(tl, dur, trk, W, H, 'kraft', words, rolls)
    sent = {}
    for si, sn in enumerate(brain.sentences(ws)):
        for w in sn:
            sent[id(w)] = si
    heroes = {}
    for h in P['words']:                                      # the editor brain's picks ...
        k = min(range(len(ws)), key=lambda i: abs(ws[i]['t0'] - h['t0'] - 0.08))
        heroes[k] = dict(text=h['text'].upper(), score=1)
    for k, w in enumerate(ws if not words else []):           # ... and the hype words, which win (unless you chose the words)
        if clean(w['w']).lower() in INTENSE:
            heroes[k] = dict(text=clean(w['w']).upper(), score=2)
    moments = []
    for k in sorted(heroes, key=lambda k: (-heroes[k]['score'], ws[k]['t0'])):
        hero = ws[k]
        h = heroes[k]
        if hero['t0'] < 1.2 or hero['t0'] > dur - 1.6:
            continue
        body = phrase(ws, k, sent)
        t0 = round(max(min([b['t'] for b in body] + [hero['t0']]) - 0.15, 0.1), 3)
        t1 = round(min(max(hero['t1'] + 1.1, max([b['t'] for b in body] + [0]) + 1.0, t0 + 1.8), dur - 0.15), 3)
        if any(t0 < m['t1'] + 1.5 and m['t0'] < t1 + 1.5 for m in moments):   # room to breathe between moments
            continue
        if len(moments) >= max(2, round(dur / 7)):
            break
        moments.append(dict(t0=t0, t1=t1, kind='ribbon', hero=dict(text=h['text'], t=round(hero['t0'], 3)), body=body))
    moments.sort(key=lambda m: m['t0'])
    # the tunnel: the moment(s) with the most words, never the first one
    n_tun = 1 if len(moments) < 4 else 2
    cand = sorted(range(1, len(moments)), key=lambda i: (-len(moments[i]['body']), moments[i]['t0']))[:n_tun]
    for i in cand:
        moments[i]['kind'] = 'tunnel'
        moments[i]['t1'] = round(min(moments[i]['t1'] + 0.6, dur - 0.15, moments[i + 1]['t0'] - 0.4 if i + 1 < len(moments) else dur), 3)
    return dict(palette=palette, captions=True, moments=moments)


TUNNEL_JS = r'''
(function(){
  const cv = document.getElementById("tun"); if (!cv) return;
  const g = cv.getContext("2d"), W = cv.width, H = cv.height, K = W / 1080;
  const C = TUN.c, on = TUN.on;
  function draw(t){
    if (!on.some(([a, z]) => t >= a - 0.1 && t <= z + 0.1)) return;
    const vx = W / 2, vy = H * TUN.vy;
    g.fillStyle = "#07000c"; g.fillRect(0, 0, W, H);
    let bg = g.createRadialGradient(vx, vy, 4, vx, vy, H * 0.75);
    bg.addColorStop(0, "rgba(255,235,245,0.95)"); bg.addColorStop(0.08, "rgba(" + C[1] + ",0.85)");
    bg.addColorStop(0.35, "rgba(" + C[2] + ",0.45)"); bg.addColorStop(1, "rgba(0,0,0,0)");
    g.fillStyle = bg; g.fillRect(0, 0, W, H);
    // light rays from the vanishing point, turning slowly
    g.save(); g.globalCompositeOperation = "screen"; g.translate(vx, vy); g.rotate(t * 0.08);
    for (let i = 0; i < 30; i++) {
      const a0 = i / 30 * 6.2832, w = 0.035 + 0.03 * Math.sin(i * 1.7);
      const al = 0.16 + 0.22 * Math.abs(Math.sin(t * 1.3 + i * 0.9));
      g.fillStyle = "rgba(" + C[i % 3] + "," + al.toFixed(3) + ")";
      g.beginPath(); g.moveTo(0, 0); g.arc(0, 0, H * 1.2, a0, a0 + w); g.closePath(); g.fill();
    }
    g.restore();
    // neon frames rushing toward the camera
    g.save(); g.globalCompositeOperation = "screen";
    const n = 14, sp = (t * 0.5) % 1;
    for (let j = n - 1; j >= 0; j--) {
      const z = (j + 1 - sp) / n, s = 0.06 / Math.pow(z, 1.6);
      const fw = W * s, fh = W * s * 1.5;
      if (fw > W * 3) continue;
      const a = Math.min(1, (1 - z) * 1.6) * 0.9;
      const col = C[j % 3];
      g.strokeStyle = "rgba(" + col + "," + (a * 0.35).toFixed(3) + ")"; g.lineWidth = Math.max(2, 22 * K * (1 - z));
      g.strokeRect(vx - fw / 2, vy - fh / 2, fw, fh);
      g.strokeStyle = "rgba(255,240,248," + (a * 0.9).toFixed(3) + ")"; g.lineWidth = Math.max(1, 4 * K * (1 - z));
      g.strokeRect(vx - fw / 2, vy - fh / 2, fw, fh);
    }
    g.restore();
    let vg = g.createRadialGradient(vx, H / 2, H * 0.3, vx, H / 2, H * 0.8);
    vg.addColorStop(0, "rgba(0,0,0,0)"); vg.addColorStop(1, "rgba(0,0,0,0.55)");
    g.fillStyle = vg; g.fillRect(0, 0, W, H);
  }
  draw(0);
  tl.to({}, {duration: TUN.dur, ease: "none", onUpdate: () => draw(tl.time())}, 0);
})();
'''


def ribbon_path(W, H, row, flip):
    _, cx, ht, sw, nk = row
    hy = ht + 0.25 * (nk - ht)                                 # passes behind the head, a quarter of the way down
    pts = [(-0.06 * W, 0.98 * H), (0.02 * W, 0.7 * H), (cx - sw * 0.75, hy + 0.12 * H), (cx - sw * 0.15, hy),
           (cx + sw * 0.9, hy - 0.16 * H), (1.08 * W, max(ht - 0.2 * H, 0.02 * H))]
    if flip:
        pts = [(W - x, y) for x, y in pts]
    p = [f'{x:.0f} {y:.0f}' for x, y in pts]
    return f'M {p[0]} C {p[1]}, {p[2]}, {p[3]} S {p[4]}, {p[5]}'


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
    pf = f'{b}/plan_hype.json'
    if replan or words or palette or not os.path.exists(pf):
        json.dump(plan(tl, dur, trk, W, H, palette or 'red', words, rolls), open(pf, 'w'), indent=1, ensure_ascii=False)
    P = mine.words(json.load(open(pf)), work)
    pal = PALETTES.get(P.get('palette'), PALETTES['red'])
    port = H > W; k = W / 1080 if port else H / 1080
    snd = papercut.library_sounds(A, SFX.write_all(A), SOUNDS, 'hype')
    cue = lambda nm, i, length, vol: papercut.cue(snd, nm, i, length, vol) if nm in snd else None
    head = lambda t: min(trk, key=lambda row: abs(row[0] - t))
    moms = sorted(P.get('moments', []), key=lambda m: m['t0'])
    tun = [(m['t0'], m['t1']) for m in moms if m.get('kind') == 'tunnel']
    css = f'''      @font-face {{ font-family:"Unbounded"; src:url("assets/fonts/Unbounded.ttf"); font-weight:200 900; }}
      .layer {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #camwrap {{ overflow:hidden; }}
      #cam, #cutf, #tun {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; }}
      #cam {{ object-fit:cover; }}
      .hl {{ position:absolute; left:0; width:{W}px; text-align:center; white-space:nowrap; }}
      .hl .t {{ display:inline-block; font-family:"Unbounded", sans-serif; font-weight:900; line-height:1; letter-spacing:-0.01em;
               background:linear-gradient(180deg, #ffffff 0%, #e4efff 30%, #8fb6ff 48%, #2e5fd0 53%, #b9d2ff 70%, #ffffff 100%);
               -webkit-background-clip:text; background-clip:text; -webkit-text-fill-color:transparent;
               -webkit-text-stroke:{max(1, round(2 * k))}px rgba(10,24,70,.55);
               filter:drop-shadow(0 {round(6 * k)}px {round(16 * k)}px rgba(0,10,40,.55)); }}
      .bd {{ position:absolute; left:{round(W * 0.115) if H > W * 1.5 else 0}px; width:{round(W * 0.77) if H > W * 1.5 else W}px; text-align:center; }}
      .bd .ln {{ display:block; }}
      .bd .w {{ display:inline-block; margin:0 0.1em; font-family:"Anton", sans-serif; line-height:0.92; color:{pal["body"]}; letter-spacing:0.01em;
               text-shadow:0 0 {round(18 * k)}px rgba({pal["neon"]},.55), 0 {round(5 * k)}px {round(14 * k)}px rgba(0,0,0,.5); }}
      .rb {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:visible; }}
      .rb path {{ fill:none; stroke-linecap:round; }}
      .gl {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; overflow:hidden; pointer-events:none; }}
      .gl video {{ position:absolute; left:0; top:0; width:{W}px; height:{H}px; object-fit:cover; mix-blend-mode:screen; }}
      .gl .r {{ filter:sepia(1) saturate(8) hue-rotate(-50deg); }}
      .gl .c {{ filter:sepia(1) saturate(8) hue-rotate(150deg); }}
      .flash {{ background:#fff; mix-blend-mode:overlay; pointer-events:none; }}
      #vig {{ background:radial-gradient(ellipse at 50% 42%, rgba(0,0,0,0) 55%, rgba(0,0,0,.45) 100%); pointer-events:none; }}
      .cap {{ position:absolute; {cap_box(W, H, H * 0.82)} text-align:center;
              font-family:"Montserrat", sans-serif; font-weight:800; font-size:{round((66 if port else 50) * k)}px; line-height:1.12; color:#fff;
              text-shadow:0 {round(3 * k)}px 0 rgba(0,0,0,.9), 0 0 {round(16 * k)}px rgba(0,0,0,.75); }}
      .cap .w {{ display:inline-block; }}'''
    body, js, late, sounds = [], [], [], []
    inner = [f'<video id="cam" class="clip" src="assets/cam.mp4" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="2" data-has-audio="true"></video>',
             f'<canvas id="tun" width="{W}" height="{H}" style="opacity:0"></canvas>']
    front = []
    js.append('tl.set("#cutf", {opacity:0}, 0);')
    for i, m in enumerate(moms):
        a, z = m['t0'], m['t1']
        ht_t = m['hero']['t']
        row = head(ht_t)
        tunnel = m.get('kind') == 'tunnel'
        # headline (chrome, behind the head)
        txt = m['hero']['text']
        fs = min(H * (0.115 if port else 0.17), W * 0.94 / max(len(txt) * 0.86, 1))
        top = safe_top(W, H, max(row[2] - fs * 0.5, H * 0.035))
        inner.append(f'<div id="hl{i}" class="hl" style="top:{top:.0f}px;opacity:0"><span class="t" style="font-size:{fs:.0f}px">{html.escape(txt)}</span></div>')
        js += [f'tl.set("#hl{i}", {{opacity:1}}, {ht_t - 0.04:.3f});',
               f'tl.fromTo("#hl{i} .t", {{scale:1.6, y:{round(-30 * k)}, opacity:0}}, {{scale:1, y:0, opacity:1, duration:0.28, ease:"back.out(2.2)"}}, {ht_t - 0.04:.3f});',
               f'tl.to("#hl{i}", {{opacity:0, y:{round(-20 * k)}, duration:0.3, ease:"power2.in"}}, {z - 0.3:.3f});']
        # body words (in front of the speaker, on the chest)
        if m.get('body'):
            rows, cur = [], []
            for j, x in enumerate(m['body']):
                if cur and (len(' '.join(m['body'][q]['text'] for q in cur)) + 1 + len(x['text']) > 9 or len(cur) == 2):
                    rows.append(cur); cur = []
                cur.append(j)
            rows.append(cur)
            longest = max(len(' '.join(m['body'][q]['text'] for q in r_)) for r_ in rows)
            bfs = min(H * (0.095 if port else 0.13) * (1 if len(rows) < 3 else 0.82), W * (0.75 if H > W * 1.5 else 0.9) / max(longest * 0.5, 1))
            btop = min(max(row[4] + H * 0.01, row[2] + (row[4] - row[2]) * 0.9), (H * 0.745 - bfs * 1.3 * len(rows) if H > W * 1.5 else H * (0.9 if port else 0.88) - bfs * 0.92 * len(rows)))
            lines = ''.join('<span class="ln">' + ' '.join(f'<span class="w" id="bw{i}_{j}" style="font-size:{bfs:.0f}px">{html.escape(m["body"][j]["text"])}</span>'
                                                           for j in r_) + '</span>' for r_ in rows)
            front.append(f'<div id="bd{i}" class="bd" style="top:{btop:.0f}px;opacity:0">{lines}</div>')
            js.append(f'tl.set("#bd{i}", {{opacity:1}}, {a:.3f});')
            for j, x in enumerate(m['body']):
                t = max(x['t'] - 0.04, a)
                js += [f'tl.set("#bw{i}_{j}", {{opacity:0}}, {a:.3f});',
                       f'tl.fromTo("#bw{i}_{j}", {{scale:1.9, opacity:0}}, {{scale:1, opacity:1, duration:0.18, ease:"power4.out", immediateRender:false}}, {t:.3f});']
            js.append(f'tl.to("#bd{i}", {{opacity:0, scale:0.92, duration:0.28, ease:"power2.in"}}, {z - 0.28:.3f});')
        # the cut-out speaker over the room for the length of the moment (text behind the head)
        js += [f'tl.set("#cutf", {{opacity:1}}, {a:.3f});', f'tl.set("#cutf", {{opacity:0}}, {z:.3f});']
        if not tunnel:                                         # neon ribbon behind the speaker
            d = ribbon_path(W, H, row, i % 2 == 1)
            inner.append(f'<svg id="rb{i}" class="rb" viewBox="0 0 {W} {H}" style="opacity:0"><defs><filter id="rbf{i}" x="-20%" y="-20%" width="140%" height="140%">'
                         f'<feGaussianBlur stdDeviation="{round(28 * k)}"/></filter></defs>'
                         f'<path d="{d}" pathLength="1" stroke="rgb({pal["neon"]})" stroke-width="{round(120 * k)}" opacity=".7" filter="url(#rbf{i})"/>'
                         f'<path d="{d}" pathLength="1" stroke="rgb({pal["neon"]})" stroke-width="{round(38 * k)}" opacity=".95"/>'
                         f'<path d="{d}" pathLength="1" stroke="{pal["core"]}" stroke-width="{round(13 * k)}"/></svg>')
            rt = max(a - 0.05, 0)
            js += [f'tl.set("#rb{i}", {{opacity:1}}, {rt:.3f});',
                   f'tl.set("#rb{i} path", {{attr:{{"stroke-dasharray":"1 1", "stroke-dashoffset":1}}}}, 0);',
                   f'tl.to("#rb{i} path", {{attr:{{"stroke-dashoffset":0}}, duration:0.55, ease:"power3.out"}}, {rt:.3f});',
                   f'tl.to("#rb{i} path", {{attr:{{"stroke-dashoffset":-1}}, duration:0.6, ease:"power2.in"}}, {z - 0.6:.3f});',
                   f'tl.set("#rb{i}", {{opacity:0}}, {z:.3f});']
            c = cue('whoosh', i, 1.0, 0.3)
            if c:
                sounds.append((rt, *c))
        else:                                                  # the room vanishes into a neon tunnel
            js += [f'tl.set("#tun", {{opacity:1}}, {a:.3f});', f'tl.set("#tun", {{opacity:0}}, {z:.3f});']
            for g_t in (a, z):
                late.append(g_t)
        # punch-in + shake on the hero slam
        fx, fy = row[1], (row[2] + row[4]) / 2
        js += [f'tl.set("#camwrap", {{transformOrigin:"{fx:.0f}px {fy:.0f}px"}}, {ht_t - 0.05:.3f});',
               f'tl.fromTo("#camwrap", {{scale:1.0}}, {{scale:1.13, duration:0.12, ease:"power3.out", immediateRender:false}}, {ht_t - 0.04:.3f});',
               f'tl.to("#camwrap", {{scale:1.05, duration:0.7, ease:"power2.out"}}, {ht_t + 0.08:.3f});',
               f'tl.to("#camwrap", {{keyframes:[{{x:{round(14 * k)}, y:{round(-8 * k)}}}, {{x:{round(-10 * k)}, y:{round(6 * k)}}}, {{x:{round(6 * k)}, y:{round(-3 * k)}}}, {{x:0, y:0}}], duration:0.24, ease:"none"}}, {ht_t - 0.02:.3f});',
               f'tl.to("#camwrap", {{scale:1.0, duration:0.5, ease:"power2.inOut"}}, {z - 0.1:.3f});']
        c = cue('impact', i, 1.4, 0.35)
        if c:
            sounds.append((ht_t - 0.04, *c))
    inner.append(f'<video id="cutf" class="clip" src="assets/cutout.webm" data-start="0" data-media-start="0" data-duration="{dur:.3f}" data-track-index="3" muted data-layout-allow-occlusion></video>')
    inner += front
    body.append(f'      <div id="camwrap" class="layer" data-layout-allow-overflow data-layout-allow-overlap>{"".join(inner)}</div>')
    # slow pushes between moments
    edges = [0.0] + [x for m in moms for x in (m['t0'], m['t1'])] + [dur]
    for s0, s1 in zip(edges[0::2], edges[1::2]):
        if s1 - s0 > 1.2:
            js.append(f'tl.fromTo("#camwrap", {{scale:1.0, transformOrigin:"50% 40%"}}, {{scale:1.05, duration:{s1 - s0:.3f}, ease:"sine.inOut", immediateRender:false}}, {s0:.3f});')
    # glitch: colour-split slices of the clip on the opening and on every tunnel switch
    for gi, g_t in enumerate([0.0] + late):
        g0 = max(g_t - 0.12, 0)
        gl_d = 0.4
        late_html = ''.join(f'<video class="clip {cl}" src="assets/cam.mp4" data-start="{g0:.3f}" data-media-start="{g0:.3f}" data-duration="{gl_d}" '
                            f'data-track-index="{30 + gi * 2 + n}" muted></video>' for n, cl in enumerate(('r', 'c')))
        body.append(f'      <div id="gl{gi}" class="gl" style="opacity:0">{late_html}</div>')
        body.append(f'      <div id="fl{gi}" class="clip layer flash" data-start="{g0:.3f}" data-duration="{gl_d}" data-track-index="{60 + gi % 2}" style="opacity:0"></div>')
        js += [f'tl.set("#gl{gi}", {{opacity:1}}, {g0:.3f});',
               f'tl.fromTo("#gl{gi} .r", {{x:{round(-26 * k)}, clipPath:"inset(10% 0 62% 0)"}}, {{keyframes:[{{x:{round(30 * k)}, clipPath:"inset(48% 0 30% 0)"}}, {{x:{round(-14 * k)}, clipPath:"inset(70% 0 8% 0)"}}, {{x:{round(8 * k)}, clipPath:"inset(22% 0 55% 0)"}}], duration:{gl_d}, ease:"none"}}, {g0:.3f});',
               f'tl.fromTo("#gl{gi} .c", {{x:{round(24 * k)}, clipPath:"inset(55% 0 25% 0)"}}, {{keyframes:[{{x:{round(-30 * k)}, clipPath:"inset(15% 0 70% 0)"}}, {{x:{round(16 * k)}, clipPath:"inset(35% 0 40% 0)"}}, {{x:{round(-8 * k)}, clipPath:"inset(80% 0 4% 0)"}}], duration:{gl_d}, ease:"none"}}, {g0:.3f});',
               f'tl.set("#gl{gi}", {{opacity:0}}, {g0 + gl_d:.3f});',
               f'tl.fromTo("#fl{gi}", {{opacity:0.7}}, {{opacity:0, duration:0.3, ease:"power2.out"}}, {g_t:.3f});']
        c = cue('glitch', gi, 0.8, 0.3)
        if c:
            sounds.append((g0, *c))
    js += [f'tl.fromTo("#camwrap", {{scale:1.18, filter:"blur({round(12 * k)}px)"}}, {{scale:1.0, filter:"blur(0px)", duration:0.45, ease:"power3.out", immediateRender:false}}, 0);',
           'tl.set("#camwrap", {filter:"none"}, 0.46);']
    body.append(f'      <div id="vig" class="clip layer" data-start="0" data-duration="{dur:.3f}" data-track-index="20"></div>')
    # captions, hidden while a stack is on screen
    if P.get('captions', True) and captions and tl['words']:
        busy = lambda t: any(m['t0'] - 0.1 <= t < m['t1'] for m in moms)
        gs = groups(tl['words'], max_words=4, max_chars=22)
        for g_i, g in enumerate(gs):
            t0 = g[0]['t0']
            t1 = min(g[-1]['t1'] + 0.3, gs[g_i + 1][0]['t0'] - 0.03) if g_i + 1 < len(gs) else min(g[-1]['t1'] + 0.5, dur)
            if t1 - t0 < 0.08 or busy(t0) or busy((t0 + t1) / 2):
                continue
            spans = ' '.join(f'<span class="w" data-t="{w["t0"]:.3f}">{html.escape(w["w"].strip())}</span>' for w in g)
            body.append(f'      <div id="cp{g_i}" class="clip cap" data-start="{max(t0 - 0.03, 0):.3f}" data-duration="{t1 - t0:.3f}" data-track-index="{40 + g_i % 2}">{spans}</div>')
            js.append(f'tl.fromTo("#cp{g_i}", {{opacity:0, scale:0.9}}, {{opacity:1, scale:1, duration:0.16, ease:"back.out(2)"}}, {max(t0 - 0.03, 0):.3f});')
        js.append(f'document.querySelectorAll(".cap .w").forEach((w) => {{ const t = Math.max(+w.dataset.t - 0.02, 0); '
                  f'tl.set(w, {{color:"#fff"}}, 0); tl.to(w, {{color:"{pal["body"]}", duration:0.06}}, t); tl.to(w, {{color:"#fff", duration:0.1}}, t + 0.45); }});')
    body.append('      ' + project.audio_tags(sounds, dur))
    tj = f'const TUN = {{c:["{pal["neon"]}","{pal["c2"]}","{pal["c3"]}"], on:{json.dumps(tun)}, vy:{0.34 if port else 0.4}, dur:{dur:.3f}}};' + TUNNEL_JS
    project.write(work, project.page(W, H, dur, css, '\n'.join(body), js + [tj]), 'reelfx-hype')
    log(f'hype: palette {P.get("palette")}, {len(moms)} moments ({", ".join(m.get("kind", "ribbon") + ":" + m["hero"]["text"] for m in moms)})')
    times = [0.1, 0.6] + [x for m in moms for x in ((m['body'][-1]['t'] + 0.15) if m.get('body') else m['t0'] + 0.2, m['hero']['t'] + 0.35, m['t1'] - 0.5)] + [dur - 0.4]
    return sorted({round(min(max(t, 0.05), dur - 0.1), 2) for t in times})
